"""Tests for ``ACC board``: the command, the automatic update, the local server, the page and its arithmetic.

The arithmetic lives in the page, so it is run with Node: the ``board-calc`` block is cut out of a generated page.
"""

from __future__ import annotations

import ast
import errno
import http.client
import json
import os
import queue
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import webbrowser
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from fractions import Fraction
from html.parser import HTMLParser
from itertools import count
from math import comb
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname

import pytest

from crew_chief import ledger
from crew_chief.cli import _parser, main

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skill" / "crew-chief" / "scripts"
ENTRY = SCRIPTS / "crew-chief.py"
TEMPLATE = ROOT / "skill" / "crew-chief" / "templates" / "board.html"
NO_JOBS = "no graded jobs yet: grade one with ACC record"
TITLES = count()


@pytest.fixture(autouse=True)
def outside_git(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.fixture(autouse=True)
def no_browser(monkeypatch) -> list[str]:
    """No test opens a real browser; what would have been opened is listed."""
    opened: list[str] = []
    monkeypatch.setattr(webbrowser, "open", lambda url, *a, **k: opened.append(str(url)) or True)
    return opened


# helpers

def _record(*extra: str, model: str = "x/model-a", project: str = "shop", outcome: str = "pass",
            kind: str = "code", agent: str = "opencode", cost: str = "free", score: int = 80) -> int:
    # a title of its own: two identical lines written in the same second count as one grade
    return main(["record", "--kind", kind, "--agent", agent, "--model", model, "--cost", cost,
                 "--outcome", outcome, "--score", str(score), "--project", project,
                 "--job", f"job-{next(TITLES)}", *extra])


def _raw(*lines: dict) -> None:
    """Lines written as they are: ACC itself never writes some of these."""
    path = ledger.ledger_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        for line in lines:
            handle.write(json.dumps(line, ensure_ascii=False) + "\n")


def _line(**fields) -> dict:
    return {"at": "2026-03-02T10:00:00+00:00", "project": "shop", "kind": "code", "agent": "opencode",
            "model": "x/model-a", "cost": "free", "outcome": "pass", "score": 80, **fields}


def _board(capsys, *args: str) -> list[str]:
    capsys.readouterr()
    assert main(["board", *args]) == 0
    captured = capsys.readouterr()
    lines = captured.out.splitlines()
    assert len(lines) == 2, captured.out
    return lines


def _block(page: str, opening: str) -> str:
    assert page.count(opening) == 1, opening
    return page.split(opening, 1)[1].split("</script>", 1)[0]


def _data_text(page: str) -> str:
    return _block(page, '<script type="application/json" id="board-data">')


def _strict(text: str):
    def refuse(constant: str):
        raise AssertionError(f"{constant} is not JSON")

    return json.loads(text, parse_constant=refuse)


def _page(home: Path, name: str = "board.html") -> str:
    return (home / name).read_text(encoding="utf-8")


def _data(home: Path, name: str = "board.html") -> dict:
    return _strict(_data_text(_page(home, name)))


def _summary(jobs: int, delivered: int, first: int, known: int, returns: int, free: int) -> str:
    """The line of section 2.1, for the cases where the counts are worked out by hand."""
    if not jobs:
        return NO_JOBS
    if not known:
        return f"{delivered} delivered, returns not recorded yet (ACC record --returns), {free} by a free model"
    percent = (200 * first + known) // (2 * known)
    per_job = ((20 * returns + known) // (2 * known)) / 10
    return (f"{delivered} delivered, {percent}% ready the first time ({first} of {known}), "
            f"{per_job:.1f} returns per job, {free} by a free model")


def _env() -> dict[str, str]:
    return dict(os.environ)  # CREW_CHIEF_HOME and HOME are already the throwaway ones


RUNNER = """
const fs = require("fs");
const vm = require("vm");
const [calcFile] = process.argv.slice(2);
const input = JSON.parse(fs.readFileSync(0, "utf8"));
process.env.TZ = input.tz;
const context = vm.createContext({});
for (const name of ["document", "window"]) {
  Object.defineProperty(context, name, {get() { throw new Error("board-calc touched " + name); }});
}
vm.runInContext(fs.readFileSync(calcFile, "utf8"), context);
const notFunctions = Object.keys(context).filter((name) => typeof context[name] !== "function");
context.raw = JSON.stringify(input.calls);
const results = vm.runInContext(
  "JSON.stringify(JSON.parse(raw).map(([name, ...args]) => globalThis[name](...args)))", context);
const offset = new Date(2026, 0, 15).getTimezoneOffset();
process.stdout.write(JSON.stringify({results: JSON.parse(results), notFunctions, offset}));
"""
OFFSETS = {"UTC": 0, "America/La_Paz": 240, "America/New_York": 300}


@pytest.fixture
def calc(tmp_path: Path, ledger_home: Path, capsys):
    """``calc(tz, [[function, *args], ...])`` runs the page's own functions in one Node process."""
    node = shutil.which("node")
    if node is None:
        if os.environ.get("CI"):
            pytest.fail("node is required in CI")
        pytest.skip("node is not installed")

    def run(tz: str, calls: list) -> list:
        if not (ledger_home / "board.html").is_file():
            _board(capsys)
        source = tmp_path / "board-calc.js"
        source.write_text(_block(_page(ledger_home), '<script id="board-calc">'), encoding="utf-8")
        runner = tmp_path / "runner.js"
        runner.write_text(RUNNER, encoding="utf-8")
        done = subprocess.run([node, str(runner), str(source)], input=json.dumps({"tz": tz, "calls": calls}),
                              capture_output=True, text=True, encoding="utf-8", env={**_env(), "TZ": tz},
                              timeout=60)
        assert done.returncode == 0, done.stderr
        out = json.loads(done.stdout)
        assert out["offset"] == OFFSETS[tz], f"node did not take TZ={tz}"
        assert out["notFunctions"] == [], "board-calc declares functions only"
        return out["results"]

    return run


def _job(at: str, ok: bool = True, returns: int | None = None, causes: tuple = (), cost: str = "free",
         model: str = "model-a", project: str = "shop", kind: str = "code", minutes: float | None = None,
         score: float = 80) -> dict:
    """One job as the page's data block holds it."""
    return {"at": at if "T" in at else f"{at}T12:00:00+00:00", "project": project, "kind": kind, "model": model,
            "cost": cost, "ok": ok, "returns": returns, "causes": list(causes), "minutes": minutes, "score": score}


def _fisher(a: int, n: int, b: int, m: int) -> float:
    """Two-sided Fisher exact test in exact fractions: every table no more likely than the one seen."""
    hits = a + b

    def chance(x: int) -> Fraction:
        return Fraction(comb(n, x) * comb(m, hits - x), comb(n + m, hits))

    seen = chance(a)
    every = (chance(x) for x in range(max(0, hits - m), min(hits, n) + 1))
    return float(sum(p for p in every if p <= seen))


def _starts(periods: list[dict]) -> list[str]:
    return [p["start"] for p in periods]


def _days(first: str, count: int, step: int = 1) -> list[str]:
    start = datetime.fromisoformat(first)
    return [(start + timedelta(days=step * i)).strftime("%Y-%m-%d") for i in range(count)]


def _counts(periods: list[dict]) -> dict[str, tuple[int, int, int]]:
    """The periods that have something: start -> (first, back, unknown)."""
    return {p["start"]: (p["first"], p["back"], p["unknown"]) for p in periods
            if p["first"] or p["back"] or p["unknown"]}


# the command

def test_board_is_the_fifteenth_command():
    commands = set(_parser()._subparsers._group_actions[0].choices)
    assert "board" in commands and len(commands) == 15


def test_board_writes_the_page_and_says_two_lines(ledger_home: Path, capsys, no_browser):
    assert _record("--returns", "0") == 0
    before = ledger.ledger_path().read_bytes()
    page_line, summary = _board(capsys)
    assert page_line.startswith("page: ")
    path = Path(page_line.removeprefix("page: "))
    assert path.is_absolute() and path.resolve() == (ledger_home / "board.html").resolve()
    assert summary == _summary(1, 1, 1, 1, 0, 1)
    assert ledger.ledger_path().read_bytes() == before
    assert no_browser == []


def test_board_without_any_job(tmp_path: Path, monkeypatch, capsys):
    home = tmp_path / "not-yet"
    monkeypatch.setenv("CREW_CHIEF_HOME", str(home))
    assert _board(capsys)[1] == NO_JOBS
    assert _data(home)["jobs"] == [] and not (home / "ledger.jsonl").exists()
    # reviews and coordination are not jobs
    _raw(_line(kind="review"), _line(kind="coordinate"))
    assert _board(capsys)[1] == NO_JOBS


def test_the_summary_rounds_halves_up_and_counts_delivered_jobs(capsys):
    # 1 of 8 ready the first time is 12.5%, 10 returns over 8 jobs is 1.25: both go up
    for returns, cost in zip((0, 1, 1, 1, 1, 2, 2, 2), ("free",) * 3 + ("paid",) * 5):
        assert _record("--returns", str(returns), cost=cost) == 0
    assert _record(cost="free") == 0  # delivered, returns not noted
    assert _record("--returns", "5", outcome="fail", score=20) == 0  # not delivered: counts for nothing
    assert _record("--returns", "0", kind="review") == 0
    assert _board(capsys)[1] == ("9 delivered, 13% ready the first time (1 of 8), 1.3 returns per job, "
                                 "4 by a free model")


def test_the_summary_without_any_return_noted_on_a_delivered_job(capsys):
    assert _record() == 0
    assert _record(cost="paid") == 0
    assert _record("--returns", "2", outcome="fail", score=20) == 0
    assert _board(capsys)[1] == "2 delivered, returns not recorded yet (ACC record --returns), 1 by a free model"


def test_the_summary_when_nothing_was_delivered(capsys):
    assert _record(outcome="fail", score=20) == 0
    assert _board(capsys)[1] == "0 delivered, returns not recorded yet (ACC record --returns), 0 by a free model"


@pytest.mark.parametrize("answer", [True, False, webbrowser.Error])
def test_open_opens_the_page_and_does_without_a_browser(ledger_home: Path, monkeypatch, capsys, answer):
    opened: list[str] = []

    def browser(url, *args, **kwargs):
        opened.append(str(url))
        if answer is webbrowser.Error:
            raise webbrowser.Error("no browser")
        return answer

    monkeypatch.setattr(webbrowser, "open", browser)
    for flags, name in ((("--open",), "board.html"), (("--demo", "--open"), "board-demo.html")):
        opened.clear()
        _board(capsys, *flags)
        (url,) = opened
        path = url2pathname(urlsplit(url).path) if url.startswith("file:") else url
        assert Path(path).resolve() == (ledger_home / name).resolve()


def test_a_page_that_cannot_be_written_is_one_line_and_exit_2(ledger_home: Path, capsys):
    assert _record() == 0
    (ledger_home / "board.html").mkdir()
    capsys.readouterr()
    assert main(["board"]) == 2
    assert len(capsys.readouterr().err.splitlines()) == 1


def test_the_board_code_uses_the_standard_library_only():
    assert TEMPLATE.is_file()
    tree = ast.parse((SCRIPTS / "crew_chief" / "board.py").read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and not node.level:
            names.add(node.module)
    assert {name.split(".")[0] for name in names} - {"crew_chief"} <= set(sys.stdlib_module_names)


# the data in the page

def test_the_data_block_has_the_jobs_oldest_first_with_these_fields_only(ledger_home: Path, capsys):
    secret = {"job": "zz-title-marker", "note": "zz-note-marker", "lane": "zz-lane-marker",
              "machine": "zz-machine-marker", "agent": "zzagentq", "ref": "zz-ref-marker"}
    _raw(
        _line(**{**secret, "at": "2026-03-05T09:30:00.250000+00:00", "model": "zzagentq:omni/x/Hy4-Flash",
                 "effort": "high", "returns": 2, "causes": ["brief", "rule"], "minutes": 12.5, "score": 71}),
        _line(**{**secret, "at": "2026-03-04T23:00:00-04:00", "project": "api", "kind": "tests",
                 "model": "omni/x/Model-B", "cost": "paid", "outcome": "fail", "score": 20, "returns": 0,
                 "minutes": 0}),
        _line(**{**secret, "at": "2026-03-01T08:00:00", "cost": "cheap"}),  # no time zone: UTC
        _line(**{**secret, "at": "2026-03-02T08:00:00Z", "cost": "included"}),
    )
    _board(capsys)
    data = _data(ledger_home)
    assert set(data) == {"v", "demo", "generated", "jobs"}
    assert (data["v"], data["demo"]) == (1, False)
    generated = datetime.fromisoformat(data["generated"].replace("Z", "+00:00"))
    assert generated.utcoffset() == timedelta(0)
    assert abs(datetime.now(timezone.utc) - generated) < timedelta(minutes=5)
    assert data["jobs"] == [
        _job("2026-03-01T08:00:00+00:00", cost="cheap"),
        _job("2026-03-02T08:00:00+00:00", cost="included"),
        _job("2026-03-05T03:00:00+00:00", ok=False, returns=0, cost="paid", model="model-b", project="api",
             kind="tests", minutes=0, score=20),
        _job("2026-03-05T09:30:00+00:00", returns=2, causes=("brief", "rule"), model="hy4-flash (high)",
             minutes=12.5, score=71),
    ]
    page = _page(ledger_home)
    for name, marker in secret.items():
        assert marker not in page, name


def test_what_is_not_a_graded_job_is_left_out(ledger_home: Path, capsys):
    no_date = _line(project="out-6")
    del no_date["at"]
    _raw(_line(project="in"), _line(project="out-1", kind="review"), _line(project="out-2", kind="coordinate"),
         _line(project="out-3", score="80"), _line(project="out-4", score=None),
         _line(project="out-5", at="yesterday"), no_date, _line(project="out-7", at=20260302))
    _board(capsys)
    assert [j["project"] for j in _data(ledger_home)["jobs"]] == ["in"]


def test_strange_lines_neither_break_the_command_nor_the_json(ledger_home: Path, capsys):
    bare = {"at": "2026-03-01T00:00:00+00:00", "score": 50}
    odd = [
        _line(returns=-1, minutes=-3, causes="brief", cost="gratis", outcome="passed"),
        _line(returns=1.5, minutes="12", causes=["brief", 3], cost=["free"], outcome=True),
        _line(returns="2", minutes=float("nan"), causes={"brief": 1}, cost=None, outcome="fail"),
        _line(returns=True, minutes=float("inf"), causes=None, cost=4, outcome=None),
    ]
    _raw(bare, *odd, _line(project={"a": 1}, kind=7, model=5, effort=["high"]),
         _line(score=float("nan"), project="nan-score"), _line(score=float("inf"), project="inf-score"))
    _board(capsys)
    jobs = _data(ledger_home)["jobs"]  # strict JSON: no NaN and no Infinity
    first = jobs[0]
    assert (first["project"], first["kind"], first["cost"], first["ok"]) == ("?", "?", "?", False)
    assert (first["returns"], first["causes"], first["minutes"]) == (None, [], None)
    strange = [j for j in jobs if j["cost"] == "?" and j["project"] == "shop"]
    assert len(strange) == 4
    for job in strange:
        assert (job["returns"], job["causes"], job["minutes"], job["ok"]) == (None, [], None, False), job
    for job in jobs:
        assert all(isinstance(job[key], str) for key in ("project", "kind", "model")), job


def test_a_name_cannot_leave_the_data_block(ledger_home: Path, capsys):
    names = ["</script><script>alert(1)</script>", "<!--shop", "a<b"]
    _raw(*(_line(project=name, at=f"2026-03-0{i}T00:00:00+00:00") for i, name in enumerate(names, 1)))
    _board(capsys)
    text = _data_text(_page(ledger_home))
    assert "<" not in text and "\\u003c" in text
    assert [j["project"] for j in _strict(text)["jobs"]] == names
    assert "<script>alert(1)" not in _page(ledger_home)


# the page itself

class _Tags(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tags: list[tuple[str, dict]] = []
        self.scripts: list[tuple[dict, str]] = []
        self._script: dict | None = None
        self._text = ""

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, {key: value or "" for key, value in attrs}))
        if tag == "script":
            self._script, self._text = self.tags[-1][1], ""

    def handle_data(self, data):
        if self._script is not None:
            self._text += data

    def handle_endtag(self, tag):
        if tag == "script" and self._script is not None:
            self.scripts.append((self._script, self._text))
            self._script = None


def test_the_page_is_one_file_with_no_network_and_a_strict_policy(ledger_home: Path, capsys):
    assert _record("--returns", "1", "--cause", "brief") == 0
    _board(capsys)
    page = _page(ledger_home)
    assert "http://" not in page and "https://" not in page
    for opening in ('<script type="application/json" id="board-data">',
                    '<script type="application/json" id="board-text">', '<script id="board-calc">'):
        assert page.count(opening) == 1, opening
    parsed = _Tags()
    parsed.feed(page)
    for tag, attrs in parsed.tags:
        assert not (tag == "script" and "src" in attrs), attrs
        for name in ("src", "href"):
            if name in attrs:
                assert attrs[name].startswith(("data:", "#")), (tag, attrs)
    assert "@import" not in page

    (policy,) = [attrs["content"] for tag, attrs in parsed.tags
                 if tag == "meta" and attrs.get("http-equiv", "").lower() == "content-security-policy"]
    rules = {words[0]: words[1:] for words in (part.split() for part in policy.split(";")) if words}
    for name in ("default-src", "base-uri", "form-action"):
        assert rules.get(name) == ["'none'"], name
    embedded = re.compile(r"'unsafe-inline'|'(sha256|sha384|sha512|nonce)-[^']+'")
    for name, values in rules.items():
        if name.startswith(("script-src", "style-src")):
            assert all(v == "'none'" or embedded.fullmatch(v) for v in values), (name, values)
        elif name.startswith("img-src"):
            assert values in (["data:"], ["'none'"]), values
        else:
            assert values == ["'none'"], (name, values)
    assert "script-src" in rules and "style-src" in rules

    code = [text for attrs, text in parsed.scripts if attrs.get("type") != "application/json"]
    handlers = [value for _, attrs in parsed.tags for name, value in attrs.items() if name.startswith("on")]
    for source in code + handlers:
        for word in ("innerHTML", "insertAdjacentHTML", r"document\s*\.\s*write", "eval", "fetch",
                     "XMLHttpRequest", "localStorage"):
            assert not re.search(rf"\b{word}\b", source), word
    assert any("textContent" in source for source in code)


def test_every_script_of_the_page_is_valid_javascript(ledger_home: Path, tmp_path: Path, capsys, calc):
    calc("UTC", [])  # writes the page, and skips without Node
    parsed = _Tags()
    parsed.feed(_page(ledger_home))
    code = [text for attrs, text in parsed.scripts if attrs.get("type") != "application/json"]
    checker = tmp_path / "check.js"
    checker.write_text("for (const s of JSON.parse(require('fs').readFileSync(0, 'utf8'))) new Function(s);",
                       encoding="utf-8")
    done = subprocess.run([shutil.which("node"), str(checker)], input=json.dumps(code), capture_output=True,
                          text=True, encoding="utf-8", timeout=60)
    assert done.returncode == 0, done.stderr


def _leaves(value, path: str = "") -> dict[str, str]:
    if isinstance(value, dict):
        return {k: v for key, item in value.items() for k, v in _leaves(item, f"{path}.{key}").items()}
    if isinstance(value, list):
        return {k: v for i, item in enumerate(value) for k, v in _leaves(item, f"{path}.{i}").items()}
    return {path: value}


def test_the_texts_are_in_english_and_portuguese_with_the_same_keys(ledger_home: Path, capsys):
    _board(capsys)
    texts = json.loads(_block(_page(ledger_home), '<script type="application/json" id="board-text">'))
    assert set(texts) == {"en", "pt"}
    english, portuguese = _leaves(texts["en"]), _leaves(texts["pt"])
    assert set(english) == set(portuguese) and english != portuguese
    for key, text in english.items():
        other = portuguese[key]
        assert isinstance(text, str) and isinstance(other, str) and text.strip() and other.strip(), key
        assert sorted(re.findall(r"\{\w+\}", text)) == sorted(re.findall(r"\{\w+\}", other)), key
    for language in texts.values():
        assert set(ledger.CAUSES) <= set(language["causes"])
        assert set(ledger.KINDS) - {"review", "coordinate"} <= set(language["kinds"])


# the example data

def test_demo_writes_its_own_page_and_touches_nothing_else(ledger_home: Path, capsys):
    page_line, summary = _board(capsys, "--demo")
    assert Path(page_line.removeprefix("page: ")).resolve() == (ledger_home / "board-demo.html").resolve()
    assert not (ledger_home / "ledger.jsonl").exists() and not (ledger_home / "board.html").exists()
    assert summary.startswith("sample data: ")

    assert _record("--returns", "0", project="zz-real-project") == 0
    _board(capsys)
    before = ledger.ledger_path().read_bytes(), (ledger_home / "board.html").read_bytes()
    _board(capsys, "--demo")
    assert (ledger.ledger_path().read_bytes(), (ledger_home / "board.html").read_bytes()) == before
    assert "zz-real-project" not in _page(ledger_home, "board-demo.html")


def test_demo_data_is_varied_recent_and_the_same_all_day(ledger_home: Path, capsys):
    summary = _board(capsys, "--demo")[1]
    data = _data(ledger_home, "board-demo.html")
    jobs = data["jobs"]
    assert data["v"] == 1 and data["demo"] is True
    assert len(jobs) >= 60
    assert all(set(j) == set(_job("2026-01-01")) for j in jobs)
    assert [j["at"] for j in jobs] == sorted(j["at"] for j in jobs)
    now = datetime.now(timezone.utc)
    for job in jobs:
        assert now - timedelta(days=31) <= datetime.fromisoformat(job["at"]) <= now + timedelta(days=1), job["at"]
        assert job["kind"] not in ("review", "coordinate")
    models = {j["model"] for j in jobs}
    assert len({j["project"] for j in jobs}) >= 3 and len(models) >= 4
    brands = r"claude|gpt|codex|opus|sonnet|haiku|gemini|llama|mistral|qwen|deepseek|grok|kimi|glm"
    assert not re.search(rf"(?<![a-z])(?:{brands})(?![a-z])", " ".join(models))
    assert {j["cost"] for j in jobs} == set(ledger.COSTS)
    assert any(not j["ok"] for j in jobs)
    noted = {j["returns"] for j in jobs if j["returns"] is not None}
    assert noted <= {0, 1, 2} and {0, 2} <= noted
    assert len({cause for j in jobs for cause in j["causes"]}) >= 5

    done = [j for j in jobs if j["ok"]]
    known = [j for j in done if j["returns"] is not None]
    assert summary == "sample data: " + _summary(
        len(jobs), len(done), sum(j["returns"] == 0 for j in known), len(known),
        sum(j["returns"] for j in known), sum(j["cost"] == "free" for j in done))

    # another process (another hash seed) on the same day: the same numbers
    again = subprocess.run([sys.executable, "-I", str(ENTRY), "board", "--demo"], env=_env(), capture_output=True,
                           text=True, encoding="utf-8", timeout=60)
    assert again.returncode == 0, again.stderr
    assert again.stdout.splitlines()[1] == summary

    def numbers(rows):
        return [{key: value for key, value in row.items() if key != "at"} for row in rows]

    assert numbers(_data(ledger_home, "board-demo.html")["jobs"]) == numbers(jobs)


# the automatic update

def _projects(home: Path) -> list[str]:
    return sorted(j["project"] for j in _data(home)["jobs"])


def test_record_rewrites_an_existing_page_in_silence(ledger_home: Path, capsys):
    assert _record(project="shop") == 0
    assert not (ledger_home / "board.html").exists()
    _board(capsys, "--demo")
    demo = (ledger_home / "board-demo.html").read_bytes()
    assert _record(project="shop", outcome="fail", score=20) == 0
    assert not (ledger_home / "board.html").exists()
    _board(capsys)
    capsys.readouterr()
    assert _record(project="api") == 0
    captured = capsys.readouterr()
    assert (captured.out, captured.err) == ("recorded opencode:x/model-a code pass 80\n", "")
    assert _projects(ledger_home) == ["api", "shop", "shop"]
    assert (ledger_home / "board-demo.html").read_bytes() == demo


def test_the_update_does_not_bring_the_warning_about_a_broken_line(ledger_home: Path, capsys):
    assert _record() == 0
    with ledger.ledger_path().open("ab") as handle:
        handle.write(b'{"cut short\n')
    ledger_bytes = ledger.ledger_path().read_bytes()
    (ledger_home / "board.html").write_text("old", encoding="utf-8")
    capsys.readouterr()
    assert _record(project="api") == 0
    assert capsys.readouterr().err == ""
    assert _projects(ledger_home) == ["api", "shop"]
    assert ledger.ledger_path().read_bytes().startswith(ledger_bytes)


def test_merge_and_import_rewrite_an_existing_page(ledger_home: Path, tmp_path: Path, capsys):
    other = tmp_path / "other.jsonl"
    other.write_text(json.dumps(_line(project="merged")) + "\n", encoding="utf-8")
    old = tmp_path / "imported"
    folder = old / "docs" / "crew-chief" / "jobs"
    folder.mkdir(parents=True)
    (folder / "j.json").write_text(json.dumps({"id": "j", "created": "2026-03-01T00:00:00+00:00", "pieces": [
        {"n": 1, "type": "code", "grade": {"executor": "codex:m", "score": 90}}]}), encoding="utf-8")

    # without a page, neither creates one
    empty = tmp_path / "empty"
    (empty / "docs" / "crew-chief" / "jobs").mkdir(parents=True)
    assert _record(project="shop") == 0
    assert main(["merge", str(tmp_path / "other.jsonl")]) == 0
    assert main(["import", str(empty)]) == 0
    assert not (ledger_home / "board.html").exists()
    ledger.ledger_path().unlink()

    assert _record(project="shop") == 0
    _board(capsys)
    capsys.readouterr()
    assert main(["merge", str(other)]) == 0
    captured = capsys.readouterr()
    assert (captured.out, captured.err) == (f"merged 1 new grades from {other} (0 already here)\n", "")
    assert _projects(ledger_home) == ["merged", "shop"]

    assert main(["import", str(old)]) == 0
    captured = capsys.readouterr()
    assert captured.out == f"imported 1 grades from imported into {ledger.ledger_path()}\n" and captured.err == ""
    assert _projects(ledger_home) == ["imported", "merged", "shop"]


def test_sync_rewrites_an_existing_page_with_what_came_in(tmp_path: Path, monkeypatch, capsys):
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    one, two = tmp_path / "one", tmp_path / "two"
    monkeypatch.setenv("CREW_CHIEF_HOME", str(one))
    assert _record(project="from-one") == 0
    assert main(["sync", "--init", str(remote)]) == 0
    assert not (one / "board.html").exists()

    monkeypatch.setenv("CREW_CHIEF_HOME", str(two))
    assert _record(project="from-two") == 0
    _board(capsys)
    capsys.readouterr()
    assert main(["sync", "--init", str(remote)]) == 0
    captured = capsys.readouterr()
    assert (captured.out, captured.err) == ("synced 2 grades\n", "")
    assert _projects(two) == ["from-one", "from-two"]


@pytest.mark.parametrize("problem", [RuntimeError("boom"), OSError(errno.ENOSPC, "No space left on device")])
def test_a_failed_update_is_one_line_and_loses_nothing(ledger_home: Path, monkeypatch, capsys, problem):
    assert _record(project="shop") == 0
    _board(capsys)
    old = (ledger_home / "board.html").read_bytes()
    files = sorted(os.listdir(ledger_home))
    replace = os.replace

    def fail(source, target, *args, **kwargs):
        if Path(target).name == "board.html":
            raise problem
        return replace(source, target, *args, **kwargs)

    monkeypatch.setattr(os, "replace", fail)
    capsys.readouterr()
    assert _record(project="api") == 0
    captured = capsys.readouterr()
    assert captured.out == "recorded opencode:x/model-a code pass 80\n"
    assert len(captured.err.splitlines()) == 1
    assert [e["project"] for e in ledger.read()] == ["shop", "api"]
    assert (ledger_home / "board.html").read_bytes() == old
    assert sorted(os.listdir(ledger_home)) == files  # no temporary file and no lock left


def test_the_page_is_read_and_replaced_under_the_ledger_lock(ledger_home: Path, monkeypatch, capsys):
    """A grade written by someone else just before the update takes the lock must be in the page."""
    assert _record() == 0
    _board(capsys)
    lock = ledger_home / ".lock"
    opened, replaced, late = os.open, os.replace, []

    def open_and_write(path, flags, *args, **kwargs):
        handle = opened(path, flags, *args, **kwargs)
        if (not late and Path(path).name == ".lock"
                and b'"mine"' in ledger.ledger_path().read_bytes()):  # our grade is in: this is the update
            late.append(True)
            _raw(_line(project="late"))
        return handle

    def checked(source, target, *args, **kwargs):
        if Path(target).name == "board.html":
            assert lock.exists(), "board.html replaced outside ledger.locked()"
            replaced_pages.append(target)
        return replaced(source, target, *args, **kwargs)

    replaced_pages: list = []
    monkeypatch.setattr(os, "open", open_and_write)
    monkeypatch.setattr(os, "replace", checked)
    capsys.readouterr()
    assert _record(project="mine") == 0
    assert capsys.readouterr().err == ""
    assert replaced_pages, "the page is swapped in with os.replace"
    if late:  # not the case when one lock covers the grade and the page: then nobody can write in between
        assert "late" in _projects(ledger_home)


def test_grades_written_at_the_same_time_are_all_in_the_page(ledger_home: Path, capsys):
    _board(capsys)
    running = [subprocess.Popen(
        [sys.executable, "-I", str(ENTRY), "record", "--kind", "code", "--agent", "opencode", "--model", "x/model-a",
         "--outcome", "pass", "--score", "80", "--project", f"p{i}"],
        env=_env(), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding="utf-8")
        for i in range(8)]
    for process in running:
        err = process.communicate(timeout=60)[1]
        assert (process.returncode, err) == (0, "")
    assert _projects(ledger_home) == [f"p{i}" for i in range(8)]


# the server

def _default_interrupt() -> None:
    # a test run started in the background ignores SIGINT, and the child would inherit that
    signal.signal(signal.SIGINT, signal.SIG_DFL)


@contextmanager
def _running(command: list[str]):
    """Yield ``(process, next_line)``; the process is always ended."""
    process = subprocess.Popen(command, env=_env(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                               encoding="utf-8", preexec_fn=_default_interrupt if os.name == "posix" else None)
    lines: queue.Queue[str] = queue.Queue()

    def pump() -> None:
        for line in process.stdout:
            lines.put(line.rstrip("\n"))
        lines.put("")

    reader = threading.Thread(target=pump, daemon=True)
    reader.start()

    def next_line() -> str:
        try:
            line = lines.get(timeout=20)
        except queue.Empty:
            raise AssertionError("no output from the server: is the line flushed?") from None
        if not line:
            process.wait(timeout=20)
            raise AssertionError(f"the server ended ({process.returncode}): {process.stderr.read()}")
        return line

    try:
        yield process, next_line
    finally:
        if process.poll() is None:
            process.kill()
        process.wait(timeout=20)
        reader.join(timeout=20)
        process.stdout.close()
        process.stderr.close()


def _serve(*args: str):
    return _running([sys.executable, "-I", str(ENTRY), "board", "--serve", *args])


def _port(next_line) -> tuple[list[str], int]:
    lines = [next_line(), next_line(), next_line()]
    found = re.fullmatch(r"serving http://127\.0\.0\.1:(\d+)/", lines[2])
    assert found, lines
    return lines, int(found.group(1))


def _get(port: int, path: str, host: str | None = None):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        connection.putrequest("GET", path, skip_host=True)
        connection.putheader("Host", f"127.0.0.1:{port}" if host is None else host)
        connection.endheaders()
        response = connection.getresponse()
        return response.status, response.headers, response.read()
    finally:
        connection.close()


def test_serve_shows_the_page_and_nothing_else_to_this_computer_only(ledger_home: Path, capsys):
    assert _record("--returns", "0", "--job", "zz-title-marker") == 0
    (ledger_home / "models.toml").write_text("", encoding="utf-8")
    _board(capsys, "--demo")
    with _serve("0") as (_, next_line):
        lines, port = _port(next_line)
        assert port > 0
        assert lines[0].startswith("page: ") and lines[1] == _summary(1, 1, 1, 1, 0, 1)
        for path in ("/", "/board.html"):
            status, headers, body = _get(port, path)
            assert status == 200, path
            assert body == (ledger_home / "board.html").read_bytes()
            assert headers["Content-Type"].lower() == "text/html; charset=utf-8"
            assert headers["Cache-Control"] == "no-store"
        for path in ("/ledger.jsonl", "/models.toml", "/board-demo.html", "/index.html", "/board.html/",
                     "//ledger.jsonl", "/../ledger.jsonl", "/%2e%2e/ledger.jsonl", "/.lock"):
            status, _, body = _get(port, path)
            assert status == 404, path
            assert b"zz-title-marker" not in body and b"board-data" not in body
        for host in ("127.0.0.1", "localhost", f"localhost:{port}"):
            assert _get(port, "/", host)[0] == 200, host
        for host in ("evil.example", f"evil.example:{port}", "127.0.0.1.evil.example",
                     f"localhost.evil.example:{port}"):
            for path in ("/", "/board.html"):
                status, _, body = _get(port, path, host)
                assert status == 403 and b"board-data" not in body, (host, path)
        # read from disk at every request
        assert _record(project="added-while-serving") == 0
        assert b"added-while-serving" in _get(port, "/")[2]
        # 127.0.0.2 is this machine too: only a server bound to more than 127.0.0.1 would answer there
        with socket.socket() as other:
            other.settimeout(2)
            with pytest.raises(OSError):
                other.connect(("127.0.0.2", port))


@pytest.mark.skipif(os.name != "posix", reason="Ctrl+C cannot be sent to one child process on Windows")
def test_serve_ends_quietly_on_ctrl_c():
    with _serve("0") as (process, next_line):
        _, port = _port(next_line)
        assert _get(port, "/")[0] == 200
        process.send_signal(signal.SIGINT)
        assert process.wait(timeout=20) == 0
        assert "Traceback" not in process.stderr.read()


def test_serve_on_a_port_in_use_is_one_line_and_exit_2():
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        _refused_port(taken.getsockname()[1])
    # also when the port is held by another ACC board
    with _serve("0") as (_, next_line):
        _refused_port(_port(next_line)[1])


def _refused_port(port: int) -> None:
    done = subprocess.run([sys.executable, "-I", str(ENTRY), "board", "--serve", str(port)],
                          env=_env(), capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert done.returncode == 2, done.stderr
    assert len(done.stderr.splitlines()) == 1 and "Traceback" not in done.stderr


def test_serve_without_a_port_takes_8765():
    with socket.socket() as probe:
        if os.name == "posix":
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind(("127.0.0.1", 8765))
        except OSError:
            pytest.skip("port 8765 is in use on this machine")
    with _serve() as (_, next_line):
        assert _port(next_line)[1] == 8765


def test_serve_with_open_opens_the_address():
    script = ("import sys, webbrowser\n"
              "webbrowser.open = lambda url, *a, **k: print('opened', url, flush=True) or True\n"
              f"sys.path.insert(0, {str(SCRIPTS)!r})\n"
              "sys.dont_write_bytecode = True\n"
              "from crew_chief.cli import main\n"
              "raise SystemExit(main(['board', '--serve', '0', '--open']))\n")
    with _running([sys.executable, "-I", "-c", script]) as (_, next_line):
        lines = [next_line() for _ in range(4)]
    (address,) = [line.removeprefix("serving ") for line in lines if line.startswith("serving ")]
    assert f"opened {address}" in lines, lines


# the arithmetic of the page

def test_percent_returns_per_job_and_fisher(calc):
    percents = [(1, 8), (1, 3), (2, 3), (0, 5), (5, 5), (1, 200), (0, 0)]
    per_job = [(1, 4), (10, 8), (9, 4), (1, 3), (0, 3), (0, 0)]
    chances = [(8, 10, 1, 6), (1, 10, 11, 14), (3, 6, 3, 6), (0, 5, 0, 5), (1, 6, 8, 10), (7, 9, 2, 11),
               (150, 200, 120, 200)]
    # small tables are full of equally likely ones, where rounding decides what "no more likely" keeps
    chances += [(a, n, b, m) for n, m in ((6, 6), (10, 10), (12, 12), (3, 9), (8, 4))
                for a in range(n + 1) for b in range(m + 1)]
    results = calc("UTC", [["boardPercent", *args] for args in percents]
                   + [["boardPerJob", *args] for args in per_job]
                   + [["boardChance", *args] for args in chances])
    assert results[:7] == [13, 33, 67, 0, 100, 1, None]
    assert results[7:13] == [0.3, 1.3, 2.3, 0.3, 0, None]
    got = results[13:]
    assert got[0] == pytest.approx(0.034965, abs=1e-6)
    assert got[1] == pytest.approx(0.002759, abs=1e-6)
    for value, args in zip(got, chances):
        assert value == pytest.approx(_fisher(*args), rel=1e-6), args


JOBS = [
    _job("2026-03-01", returns=0, causes=("brief",), minutes=10, score=90),
    _job("2026-03-01", ok=False, returns=3, causes=("provider",), model="model-b", cost="paid", minutes=50, score=20),
    _job("2026-03-03", returns=1, causes=("missed", "brief", "missed"), cost="included", minutes=20),
    _job("2026-03-03", causes=("screen",), model="model-b", cost="cheap", project="api", score=70),
    _job("2026-03-05", returns=2, causes=("missed", "bloat"), cost="cheap", kind="tests", minutes=40, score=60),
    _job("2026-03-05", returns=0, model="model-c", project="api", kind="tests", minutes=5, score=100),
    _job("2026-03-05", ok=False, model="model-d", cost="?"),
]
MODEL_FIELDS = ("model", "jobs", "delivered", "undelivered", "known", "first", "returns", "minutes", "score", "cost")
COUNT_FIELDS = ("jobs", "delivered", "undelivered", "known", "first", "back", "returns", "free")


def _totals(stats: dict) -> tuple:
    return tuple(stats[key] for key in COUNT_FIELDS)


def _models(stats: dict) -> list[tuple]:
    return [tuple(row[key] for key in MODEL_FIELDS) for row in stats["models"]]


def _reasons(stats: dict) -> list[tuple]:
    return [(r["cause"], r["n"]) for r in stats["reasons"]]


def test_the_counts_reasons_periods_and_models(calc):
    everything, empty_filters, nothing = calc("UTC", [
        ["boardStats", JOBS, {}, ""],
        ["boardStats", JOBS, {"project": "", "kind": "", "cost": ""}, ""],
        ["boardStats", [], {}, ""],
    ])
    assert everything == empty_filters
    assert _totals(everything) == (7, 5, 2, 4, 2, 2, 3, 2)
    assert _reasons(everything) == [("missed", 2), ("bloat", 1), ("brief", 1)]
    assert everything["step"] == "day" and everything["compare"] is None
    assert _starts(everything["periods"]) == _days("2026-03-01", 5)
    assert _counts(everything["periods"]) == {"2026-03-01": (1, 0, 0), "2026-03-03": (0, 1, 1),
                                              "2026-03-05": (1, 1, 0)}
    assert _models(everything) == [
        ("model-a", 3, 3, 0, 3, 1, 3, 20, pytest.approx(230 / 3), "cheap"),
        ("model-b", 2, 1, 1, 0, 0, 0, None, 70, "cheap"),
        ("model-c", 1, 1, 0, 1, 1, 0, 5, 100, "free"),
        ("model-d", 1, 0, 1, 0, 0, 0, None, None, "?"),
    ]
    assert _totals(nothing) == (0,) * 8
    assert (nothing["reasons"], nothing["periods"], nothing["models"], nothing["step"]) == ([], [], [], "day")
    assert nothing["compare"] is None


def test_filters_match_exactly_and_never_move_the_axis(calc):
    api, tests, free, combined, partial = calc("UTC", [
        ["boardStats", JOBS, {"project": "api"}, ""],
        ["boardStats", JOBS, {"kind": "tests"}, ""],
        ["boardStats", JOBS, {"cost": "free"}, ""],
        ["boardStats", JOBS, {"project": "shop", "kind": "", "cost": "paid"}, ""],
        ["boardStats", JOBS, {"project": "sho"}, ""],
    ])
    assert _totals(api) == (2, 2, 0, 1, 1, 0, 0, 1)
    assert _totals(tests) == (2, 2, 0, 2, 1, 1, 2, 1)
    assert _totals(free) == (2, 2, 0, 2, 2, 0, 0, 2)
    assert _totals(combined) == (1, 0, 1, 0, 0, 0, 0, 0)
    assert _totals(partial) == (0,) * 8
    assert _reasons(tests) == [("bloat", 1), ("missed", 1)]
    for stats in (api, tests, free, combined, partial):
        assert _starts(stats["periods"]) == _days("2026-03-01", 5) and stats["step"] == "day"
    assert _counts(api["periods"]) == {"2026-03-03": (0, 0, 1), "2026-03-05": (1, 0, 0)}


def test_the_step_follows_the_whole_span(calc):
    ends = {"2026-01-31": "day", "2026-02-01": "week", "2026-07-01": "week", "2026-07-02": "month"}
    spans = [["boardStats", [_job("2026-01-01", project="api"), _job(end)], {"project": "api"}, ""] for end in ends]
    median = [_job("2026-01-01", minutes=30), _job("2026-01-01", minutes=None), _job("2026-01-01", minutes=10),
              _job("2026-01-01", ok=False, minutes=1000, score=0)]
    *results, stats = calc("UTC", spans + [["boardStats", median, {}, ""]])
    assert [r["step"] for r in results] == list(ends.values())
    day, week, _, month = results
    assert _starts(day["periods"]) == _days("2026-01-01", 31)
    assert _starts(week["periods"]) == _days("2025-12-29", 5, step=7)  # Mondays
    assert _starts(month["periods"]) == [f"2026-0{m}-01" for m in range(1, 8)]
    assert _counts(month["periods"]) == {"2026-01-01": (0, 0, 1)}
    (row,) = stats["models"]
    assert (row["minutes"], row["score"]) == (20, 80)


def test_a_day_is_the_readers_day_west_of_utc(calc):
    # UTC-4: 02:00 UTC on Monday the 2nd is still Sunday evening, the 1st
    near = [_job("2026-03-02T02:00:00+00:00", returns=0), _job("2026-03-02T04:30:00+00:00", returns=1),
            _job("2026-03-04T03:59:59+00:00")]
    weeks = near + [_job("2026-04-10")]
    months = [_job("2025-09-01T02:00:00+00:00", returns=0), _job("2026-04-01T02:00:00+00:00", returns=0)]
    days, by_week, by_month = calc("America/La_Paz", [
        ["boardStats", near, {}, "2026-03-02"],
        ["boardStats", weeks, {}, ""],
        ["boardStats", months, {}, ""],
    ])
    assert _starts(days["periods"]) == ["2026-03-01", "2026-03-02", "2026-03-03"]
    assert _counts(days["periods"]) == {"2026-03-01": (1, 0, 0), "2026-03-02": (0, 1, 0), "2026-03-03": (0, 0, 1)}
    assert (days["compare"]["before"], days["compare"]["after"]) == ({"first": 1, "known": 1},
                                                                     {"first": 0, "known": 1})
    assert by_week["step"] == "week"
    assert _starts(by_week["periods"]) == _days("2026-02-23", 7, step=7)
    assert _counts(by_week["periods"])["2026-02-23"] == (1, 0, 0)
    assert by_month["step"] == "month"
    assert _starts(by_month["periods"])[0] == "2025-08-01" and _starts(by_month["periods"])[-1] == "2026-03-01"
    assert len(by_month["periods"]) == 8


def test_days_are_counted_on_the_calendar_across_daylight_saving(calc):
    spring = [_job("2026-03-08T04:30:00+00:00", returns=0),  # the 7th, 23:30
              _job("2026-03-09T04:30:00+00:00", returns=1),  # the 9th, 00:30
              _job("2026-03-11T03:30:00+00:00")]  # the 10th, 23:30
    fall = [_job("2026-10-31"), _job("2026-11-03")]
    spans = [("2026-03-01", "2026-03-31", "day"), ("2026-03-01", "2026-04-01", "week"),
             ("2026-01-01", "2026-07-01", "week"), ("2026-01-01", "2026-07-02", "month"),
             ("2026-02-25", "2026-04-02", "week"), ("2026-10-25", "2026-12-10", "week")]
    results = calc("America/New_York",
                   [["boardStats", spring, {}, "2026-03-09"], ["boardStats", fall, {}, ""]]
                   + [["boardStats", [_job(a), _job(b)], {}, ""] for a, b, _ in spans])
    short, autumn, *long = results
    assert _starts(short["periods"]) == _days("2026-03-07", 4)
    assert _counts(short["periods"]) == {"2026-03-07": (1, 0, 0), "2026-03-09": (0, 1, 0), "2026-03-10": (0, 0, 1)}
    assert (short["compare"]["before"], short["compare"]["after"]) == ({"first": 1, "known": 1},
                                                                       {"first": 0, "known": 1})
    assert _starts(autumn["periods"]) == _days("2026-10-31", 4)
    assert [r["step"] for r in long] == [step for _, _, step in spans]
    assert _starts(long[0]["periods"]) == _days("2026-03-01", 31)
    assert _starts(long[4]["periods"]) == _days("2026-02-23", 6, step=7)
    assert _starts(long[5]["periods"]) == _days("2026-10-19", 8, step=7)


def test_before_and_after_a_day(calc):
    before = [_job("2026-03-01", returns=0 if i < 8 else 1) for i in range(10)]
    after = [_job("2026-03-10", returns=0 if i < 1 else 2) for i in range(6)]
    noise = [_job("2026-03-01"), _job("2026-03-10", ok=False, returns=0), _job("2026-03-10", returns=0, project="api")]
    split, one_sided = calc("UTC", [
        ["boardStats", before + after + noise, {"project": "shop"}, "2026-03-10"],
        ["boardStats", before + after, {}, "2026-03-01"],
    ])
    compare = split["compare"]
    assert (compare["before"], compare["after"]) == ({"first": 8, "known": 10}, {"first": 1, "known": 6})
    assert compare["chance"] == pytest.approx(0.034965, abs=1e-6)
    compare = one_sided["compare"]
    assert (compare["before"], compare["after"]) == ({"first": 0, "known": 0}, {"first": 9, "known": 16})
    assert compare["chance"] is None


def test_the_command_and_the_page_give_the_same_summary(ledger_home: Path, capsys, calc):
    for i, (returns, cost) in enumerate([(0, "free"), (1, "paid"), (2, "free"), (1, "cheap"), (1, "included"),
                                         (2, "free"), (2, "paid"), (1, "free")]):
        assert _record("--returns", str(returns), cost=cost, project=f"p{i % 3}") == 0
    assert _record(cost="free") == 0
    assert _record("--returns", "4", outcome="fail", score=10) == 0
    line = _board(capsys)[1]
    jobs = _data(ledger_home)["jobs"]
    (stats,) = calc("UTC", [["boardStats", jobs, {}, ""]])
    percent, per_job = calc("UTC", [["boardPercent", stats["first"], stats["known"]],
                                    ["boardPerJob", stats["returns"], stats["known"]]])
    assert line == (f"{stats['delivered']} delivered, {percent}% ready the first time "
                    f"({stats['first']} of {stats['known']}), {per_job:.1f} returns per job, "
                    f"{stats['free']} by a free model")
    assert line == "9 delivered, 13% ready the first time (1 of 8), 1.3 returns per job, 5 by a free model"
