"""Tests for ``ACC record``: --returns, --cause, the cost of a listed model and --project with a path."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from crew_chief import ledger
from crew_chief.cli import main

CAUSES = ("brief", "missed", "screen", "polish", "real-data", "regression", "bloat", "rule", "after-merge",
          "stopped", "provider", "tooling", "external")
RECORDED = "recorded opencode:x/y code pass 80\n"


@pytest.fixture(autouse=True)
def outside_git(tmp_path: Path, monkeypatch) -> Path:
    """Never read the models.toml of the repository the tests run from."""
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _record(*extra: str, model: str = "x/y", project: str | None = "shop") -> int:
    named = [] if project is None else ["--project", project]
    return main(["record", "--kind", "code", "--agent", "opencode", "--model", model,
                 "--outcome", "pass", "--score", "80", *named, *extra])


def _last() -> dict:
    return ledger.read()[-1]


def _refused(*extra: str) -> None:
    with pytest.raises(SystemExit) as error:
        _record(*extra)
    assert error.value.code == 2, extra
    assert not ledger.ledger_path().exists(), extra


def test_returns_is_written_even_when_zero_and_only_when_passed(capsys):
    for value in (0, 3):
        assert _record("--returns", str(value)) == 0
        captured = capsys.readouterr()
        assert (captured.out, captured.err) == (RECORDED, "")
        assert _last()["returns"] == value and type(_last()["returns"]) is int
    assert _record("--cost", "free") == 0
    assert set(_last()) == {"at", "project", "kind", "agent", "model", "cost", "outcome", "score", "machine"}


@pytest.mark.parametrize("value", ["-1", "1.5", "two"])
def test_returns_must_be_a_whole_number_from_zero(value: str):
    assert _record("--returns", "0") == 0  # the option exists: the refusal below is about the value
    ledger.ledger_path().unlink()
    _refused(f"--returns={value}")


def test_causes_are_cleaned_and_listed_once_in_order(capsys):
    assert _record("--returns", "2", "--cause", " Brief , polish,brief ,none,, NONE ,brief") == 0
    assert _last()["causes"] == ["brief", "polish"]
    assert capsys.readouterr().out == RECORDED


def test_causes_go_with_zero_returns_and_without_returns(capsys):
    assert _record("--returns", "0", "--cause", "provider") == 0
    assert (_last()["returns"], _last()["causes"]) == (0, ["provider"])
    assert _record("--cause", "tooling,external") == 0
    assert _last()["causes"] == ["tooling", "external"] and "returns" not in _last()
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize("value", ["", "none", " , ,None"])
def test_no_cause_left_writes_no_field(value: str):
    assert _record("--cause", value) == 0
    assert "causes" not in _last()


def test_a_cause_outside_the_known_list_is_accepted_without_a_word(capsys):
    longest = "a" * 40
    assert _record("--cause", f"flaky-ci,x2,{longest}") == 0
    assert _last()["causes"] == ["flaky-ci", "x2", longest]
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize("value", ["real_data", "9lives", "-x", "a" * 41, "naïve", "brief,bad!"])
def test_a_badly_written_cause_is_refused_and_nothing_is_written(value: str):
    assert _record("--cause", "brief") == 0
    ledger.ledger_path().unlink()
    _refused(f"--cause={value}")


def test_the_known_causes_are_listed_in_order_and_shown_by_help(monkeypatch, capsys):
    assert tuple(ledger.CAUSES) == CAUSES
    monkeypatch.setenv("COLUMNS", "1000")  # argparse would break `after-merge` at its hyphen
    with pytest.raises(SystemExit) as stop:
        main(["record", "--help"])
    assert stop.value.code == 0
    text = capsys.readouterr().out
    assert "--returns" in text and "--cause" in text
    for cause in CAUSES:
        assert cause in text, cause


def test_append_redacts_secrets_inside_lists():
    token = "ghp_" + "A1b2C3d4E5" * 3  # made up, assembled so that no scanner takes it for one
    ledger.append({"kind": "code", "causes": ["brief", token], "score": 80})
    assert _last()["causes"] == ["brief", "[redacted]"]
    assert token not in ledger.ledger_path().read_text(encoding="utf-8")


def test_a_secret_passed_as_a_cause_is_not_written():
    key = "sk-" + "a1" * 10  # fits the cause pattern and looks like a key
    assert _record("--cause", key) == 0
    assert key not in ledger.ledger_path().read_text(encoding="utf-8")
    assert _last()["causes"] == ["[redacted]"]


# the cost of a listed model

def _listed(folder: Path, text: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "models.toml").write_text(text, encoding="utf-8")


MODELS = ('[[model]]\nagent = "opencode"\nmodel = "x/listed"\ncost = "free"\neffort = "high"\n'
          '[[model]]\nagent = "opencode"\nmodel = "x/off"\ncost = "free"\nenabled = false\n')


def test_the_listed_cost_wins_and_one_line_says_so(ledger_home: Path, capsys):
    _listed(ledger_home, MODELS)
    assert _record("--cost", "paid", model="opencode:x/listed") == 0
    captured = capsys.readouterr()
    assert _last()["cost"] == "free"
    assert captured.out == "recorded opencode:x/listed code pass 80\n"
    (line,) = captured.err.splitlines()
    assert "free" in line and "paid" in line and "models.toml" in line
    # no --cost, or the same one: the listed cost, without a word
    for cost in ([], ["--cost", "free"]):
        assert _record(*cost, model="x/listed") == 0
        assert _last()["cost"] == "free"
        assert capsys.readouterr().err == ""


@pytest.mark.parametrize("model", ["x/other", "x/off"])
def test_an_unlisted_model_keeps_the_given_cost_and_todays_warning(ledger_home: Path, capsys, model: str):
    _listed(ledger_home, MODELS + '[[model]]\nagent = "codex"\nmodel = "x/other"\ncost = "free"\n')
    assert _record("--cost", "paid", model=model) == 0
    assert _last()["cost"] == "paid"
    (line,) = capsys.readouterr().err.splitlines()
    assert f"opencode:{model}" in line
    # the same list does apply to the model it has
    assert _record("--cost", "paid", model="x/listed") == 0
    assert _last()["cost"] == "free"


def test_a_broken_list_keeps_the_given_cost(ledger_home: Path, capsys):
    _listed(ledger_home, MODELS)
    assert _record("--cost", "paid", model="x/listed") == 0
    assert _last()["cost"] == "free"
    _listed(ledger_home, "[[model]\n")
    capsys.readouterr()
    assert _record("--cost", "cheap", model="x/listed") == 0
    assert _last()["cost"] == "cheap"
    assert capsys.readouterr().err == ""


def test_the_effective_list_includes_the_projects_file(ledger_home: Path, outside_git: Path, monkeypatch):
    _listed(ledger_home, MODELS)
    repo = outside_git / "shop"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    _listed(repo / ".crew-chief", '[[model]]\nagent = "opencode"\nmodel = "x/listed"\ncost = "cheap"\n')
    monkeypatch.chdir(repo)
    assert _record("--cost", "paid", model="x/listed") == 0
    assert _last()["cost"] == "cheap"


# --project with a path

@pytest.mark.parametrize("given, written", [
    ("/home/me/shop/", "shop"),
    ("C:\\work\\shop", "shop"),
    ("owner/shop", "shop"),
    ("C:\\work/shop\\", "shop"),
    ("owner/shop//", "shop"),
])
def test_a_project_path_becomes_its_last_part(given: str, written: str):
    assert _record(project=given) == 0
    assert _last()["project"] == written
    for name in ("my shop.v2", "..shop"):  # no slash: as it is
        assert _record(project=name) == 0
        assert _last()["project"] == name


@pytest.mark.parametrize("given", ["/", "\\", ".", "..", "a/..", "a/.", "C:\\work\\.."])
def test_a_project_that_names_nothing_is_as_if_not_passed(outside_git: Path, monkeypatch, capsys, given: str):
    assert _record(project=given) == 2  # outside git: today's refusal
    assert "--project" in capsys.readouterr().err
    assert not ledger.ledger_path().exists()
    repo = outside_git / "market"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    monkeypatch.chdir(repo)
    assert _record(project=given) == 0
    assert json.loads(ledger.ledger_path().read_text(encoding="utf-8"))["project"] == "market"
