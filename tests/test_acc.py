"""Tests for the ledger, the scores and the CLI."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from crew_chief import ledger, score
from crew_chief.cli import main

NOW = datetime(2026, 10, 31, tzinfo=timezone.utc)


def _entry(model: str, value: int, kind: str = "code", cost: str = "free", days: int = 0, **extra) -> dict:
    at = (NOW - timedelta(days=days)).isoformat()
    return {"at": at, "kind": kind, "agent": "opencode", "model": model, "cost": cost,
            "outcome": "pass" if value >= 60 else "fail", "score": value, **extra}


def test_append_and_read_skip_a_broken_line(ledger_home: Path):
    ledger.append({"kind": "code", "agent": "codex", "model": "m", "score": 80, "note": None})
    with ledger.ledger_path().open("a", encoding="utf-8") as handle:
        handle.write('{"cut short')
    ledger.append({"kind": "code", "agent": "codex", "model": "m", "score": 70})
    entries = ledger.read()
    assert [e["score"] for e in entries] == [80, 70]
    assert entries[0]["at"] and "note" not in entries[0]
    assert ledger.ledger_path().parent == ledger_home


def test_one_perfect_grade_is_not_a_perfect_score():
    rows = score.table([_entry("a", 100, days=0)], now=NOW)
    assert rows[0]["score"] == 75.0  # pulled toward the prior of 50


def test_old_grades_weigh_less():
    rows = score.table([_entry("a", 100, days=60), _entry("a", 0, days=0)], now=NOW)
    # weights 0.25 and 1, prior 50 x 1: (25 + 0 + 50) / 2.25
    assert rows[0]["score"] == 33.3
    assert rows[0]["n"] == 2 and rows[0]["pass_rate"] == 0.5


def test_rows_split_by_kind_and_effort_and_filter_by_project():
    entries = [
        _entry("a", 90, project="x"),
        _entry("a", 90, kind="tests", project="y"),
        _entry("a", 90, effort="high", project="x"),
    ]
    rows = score.table(entries, now=NOW)
    assert [(r["kind"], r["executor"]) for r in rows] == [
        ("code", "opencode:a"), ("code", "opencode:a (high)"), ("tests", "opencode:a")
    ]
    assert len(score.table(entries, project="x", now=NOW)) == 2
    assert len(score.table(entries, kind="tests", now=NOW)) == 1


def test_suggest_takes_the_cheapest_proven_model():
    entries = [
        *[_entry("paid-best", 100, cost="paid") for _ in range(3)],
        *[_entry("free-good", 85, cost="free") for _ in range(2)],
        _entry("free-lucky", 100, cost="free"),
    ]
    rows = score.table(entries, now=NOW)
    assert score.suggest(rows)["model"] == "free-good"
    assert score.suggest(rows, max_cost="free")["model"] == "free-good"
    # nothing proven: the best score so far, even with one job
    assert score.suggest(score.table([_entry("x", 40), _entry("y", 65)], now=NOW))["model"] == "y"
    # a tie goes to the cheaper model
    tie = score.table([_entry("paid", 90, cost="paid"), _entry("free", 90, cost="free")], now=NOW)
    assert score.suggest(tie)["model"] == "free"
    assert score.suggest([]) is None


def test_render_lists_each_kind():
    text = score.render(score.table([_entry("a", 90, minutes=12), _entry("b", 50, kind="docs")], now=NOW))
    assert "## code" in text and "## docs" in text
    assert "| opencode:a | 70.0 | 1 | 100% | 12.0 | free |" in text
    assert score.render([]) == "No graded jobs yet."


def _v06_project(tmp_path: Path) -> Path:
    project = tmp_path / "shop"
    jobs = project / "docs" / "crew-chief" / "jobs"
    jobs.mkdir(parents=True)
    job = {"id": "20261030-x", "created": "2026-10-30T01:00:00+00:00", "pieces": [{
        "n": 1, "title": "login", "type": "tests",
        "attempts": [{"executor": "opencode:m", "cost": "free"}],
        "grades": {"opencode:m": {"score": 55, "graded_at": "2026-10-30T02:00:00+00:00"},
                   "claude:opus": {"score": None}},
    }, {
        "n": 2, "title": "old", "type": "code", "attempts": [],
        "grade": {"executor": "codex:m", "score": 90, "graded_at": "2026-10-29T00:00:00+00:00"},
    }]}
    (jobs / "20261030-x.json").write_text(json.dumps(job), encoding="utf-8")
    return project


def test_import_v06_copies_grades_once(tmp_path: Path):
    project = _v06_project(tmp_path)
    assert ledger.import_v06(project) == 2
    assert ledger.import_v06(project) == 0
    entry, legacy = ledger.read()
    assert (legacy["agent"], legacy["score"], legacy["job"]) == ("codex", 90, "old")
    assert entry["at"] == "2026-10-30T02:00:00+00:00"
    assert (entry["project"], entry["kind"], entry["agent"], entry["model"]) == ("shop", "tests", "opencode", "m")
    assert (entry["cost"], entry["outcome"], entry["score"], entry["job"]) == ("free", "fail", 55, "login")


def test_cli_record_pick_and_score(capsys):
    def record(value: int) -> None:
        assert main(["record", "--kind", "code", "--agent", "codex", "--model", "m", "--effort", "high",
                     "--cost", "included", "--outcome", "pass", "--score", str(value),
                     "--minutes", "9", "--project", "shop"]) == 0

    record(90)
    assert "recorded codex:m (high) code pass 90" in capsys.readouterr().out
    assert main(["pick", "--kind", "code"]) == 0
    assert capsys.readouterr().out.startswith("pick code: codex:m (high) (score 70.0, n 1, included) - not proven")

    record(80)
    capsys.readouterr()
    assert main(["pick", "--kind", "code"]) == 0
    assert capsys.readouterr().out.startswith("pick code: codex:m (high) (score 73.3, n 2, included)\n")

    assert main(["pick", "--kind", "code", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["pick"]["model"] == "m"

    assert main(["pick", "--kind", "docs"]) == 0
    assert "no graded docs jobs yet" in capsys.readouterr().out

    assert main(["score", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["n"] == 2


def test_cli_record_refuses_a_score_out_of_range(capsys):
    with pytest.raises(SystemExit):
        main(["record", "--kind", "code", "--agent", "a", "--model", "m", "--outcome", "pass", "--score", "101"])
    assert "0 to 100" in capsys.readouterr().err
    assert ledger.read() == []


def _record(*extra: str, model: str = "x/y") -> int:
    return main(["record", "--kind", "code", "--agent", "opencode", "--model", model, *extra])


def test_record_refuses_a_pass_below_40(capsys):
    # a grade on a 0 to 10 scale (8 for 80) went in without a word and pulled the model's mean down
    assert _record("--project", "shop", "--outcome", "pass", "--score", "8") == 2
    captured = capsys.readouterr()
    assert "0 to 100" in captured.err and captured.out == ""
    assert not ledger.ledger_path().exists()
    assert _record("--project", "shop", "--outcome", "pass", "--score", "39") == 2
    assert _record("--project", "shop", "--outcome", "pass", "--score", "40") == 0
    assert _record("--project", "shop", "--outcome", "fail", "--score", "8") == 0
    assert [(e["outcome"], e["score"]) for e in ledger.read()] == [("pass", 40), ("fail", 8)]


def test_record_outside_git_asks_for_the_project(tmp_path: Path, monkeypatch, capsys):
    # the folder's name used to become the project
    monkeypatch.chdir(tmp_path)
    assert _record("--outcome", "pass", "--score", "80") == 2
    assert "--project" in capsys.readouterr().err
    assert not ledger.ledger_path().exists()
    assert _record("--outcome", "pass", "--score", "80", "--project", "shop") == 0
    assert [e["project"] for e in ledger.read()] == ["shop"]


def test_record_inside_git_takes_the_repository_name(tmp_path: Path, monkeypatch):
    import subprocess

    repo = tmp_path / "shop"
    (repo / "src").mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    monkeypatch.chdir(repo / "src")
    assert _record("--outcome", "pass", "--score", "80") == 0
    assert [e["project"] for e in ledger.read()] == ["shop"]


def test_record_warns_about_a_model_that_is_not_listed(ledger_home: Path, tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    grade = ("--project", "shop", "--outcome", "pass", "--score", "80")
    assert _record(*grade) == 0
    assert capsys.readouterr().err == ""  # no models.toml, nothing to compare with
    (ledger_home / "models.toml").write_text(
        '[[model]]\nagent = "opencode"\nmodel = "x/listed"\ncost = "free"\neffort = "high"\n'
        '[[model]]\nagent = "opencode"\nmodel = "x/off"\ncost = "free"\nenabled = false\n', encoding="utf-8")
    for model in ("x/y", "x/off"):
        assert _record(*grade, model=model) == 0
        captured = capsys.readouterr()
        assert f"recorded opencode:{model}" in captured.out
        assert f"opencode:{model}" in captured.err and len(captured.err.splitlines()) == 1
    assert _record(*grade, model="opencode:x/listed") == 0
    assert capsys.readouterr().err == ""
    assert len(ledger.ledger_path().read_text(encoding="utf-8").splitlines()) == 4


def _ledger_with_two_bad_lines(*models: str) -> bytes:
    """Three good grades, a line that is not an object and one that is not UTF-8; returns the file's bytes."""
    for value, model in zip((90, 80, 70), models or ("m", "m", "m")):
        ledger.append({"kind": "code", "agent": "opencode", "model": model, "cost": "free", "outcome": "pass",
                       "score": value, "project": "shop"})
    with ledger.ledger_path().open("ab") as handle:
        handle.write(b'42\n{"kind": "code", "note": "caf\xe9"}\n')
    return ledger.ledger_path().read_bytes()


def test_a_strange_line_is_skipped_with_a_warning_and_kept_in_the_file(tmp_path: Path, monkeypatch, capsys):
    # a number left by a hand edit, or one byte that is not UTF-8, used to break score, pick and summary
    monkeypatch.chdir(tmp_path)
    before = _ledger_with_two_bad_lines()
    for command in (["score", "--json"], ["pick", "--kind", "code", "--json"]):
        assert main(command) == 0, command
        captured = capsys.readouterr()
        assert len(captured.err.splitlines()) == 1 and "skipped 2 lines" in captured.err, command
        if command[0] == "score":
            assert [r["n"] for r in json.loads(captured.out)] == [3]
        else:
            assert json.loads(captured.out)["pick"]["n"] == 3
        assert ledger.ledger_path().read_bytes() == before
    assert _record("--project", "shop", "--outcome", "pass", "--score", "60") == 0
    after = ledger.ledger_path().read_bytes()
    assert after.startswith(before) and len(after.splitlines()) == 6
    assert [e["score"] for e in ledger.read()] == [90, 80, 70, 60]


def test_summary_counts_the_grades_around_strange_lines(ledger_home: Path, monkeypatch, capsys):
    monkeypatch.setenv("CREW_CHIEF_JOB_ID", "20261101-000000-abc123")  # the run started before the grades
    before = _ledger_with_two_bad_lines("a", "b", "c")
    assert main(["summary", "--job", "x", "--project", "shop"]) == 0
    assert "skipped 2 lines" in capsys.readouterr().err
    (written,) = (ledger_home / "jobs").glob("*/*.jsonl")
    assert json.loads(written.read_text(encoding="utf-8"))["modelos_usados"] == ["opencode:a", "opencode:b", "opencode:c"]
    assert ledger.ledger_path().read_bytes() == before


def test_pick_warns_once_when_every_model_is_benched(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CREW_CHIEF_JOB_DIR", str(tmp_path / "jobs"))
    _ledger_with_two_bad_lines()
    _failed_run(tmp_path / "jobs", "r1", "m", "Error: Model unavailable: x\n")
    assert main(["pick", "--kind", "code"]) == 0
    assert len(capsys.readouterr().err.splitlines()) == 1


def test_blank_lines_are_not_reported(capsys):
    ledger.append({"kind": "code", "agent": "a", "model": "m", "score": 80})
    with ledger.ledger_path().open("ab") as handle:
        handle.write(b"\n  \n")
    assert len(ledger.read()) == 1
    assert capsys.readouterr().err == ""


def test_cli_import(tmp_path: Path, capsys):
    assert main(["import", str(_v06_project(tmp_path))]) == 0
    assert "imported 2 grades from shop" in capsys.readouterr().out
    assert main(["import", str(tmp_path / "nothing")]) == 2


def _grade_code(model: str, value: int, n: int = 2, **extra) -> None:
    for _ in range(n):
        ledger.append({"kind": "code", "agent": "opencode", "model": model,
                       "cost": "free", "outcome": "pass" if value >= 60 else "fail",
                       "score": value, "project": "shop", **extra})


def test_pick_exclude_best_gets_next(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    _grade_code("provider/best", 90)
    _grade_code("provider/next", 80)
    assert main(["pick", "--kind", "code", "--exclude", "opencode:provider/best"]) == 0
    out = capsys.readouterr().out
    assert "opencode:provider/next" in out.splitlines()[0]
    assert "opencode:provider/best" not in out


def test_pick_exclude_twice(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    _grade_code("provider/a", 90)
    _grade_code("provider/b", 80)
    _grade_code("provider/c", 70)
    assert main(["pick", "--kind", "code", "--exclude", "opencode:provider/a",
                 "--exclude", "opencode:provider/b"]) == 0
    out = capsys.readouterr().out
    assert "opencode:provider/c" in out.splitlines()[0]
    assert "opencode:provider/a" not in out
    assert "opencode:provider/b" not in out


def test_pick_exclude_effort(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    _grade_code("provider/m", 90, effort="high")
    _grade_code("provider/m", 80)
    # spelled with effort drops only that row
    assert main(["pick", "--kind", "code", "--exclude", "opencode:provider/m (high)"]) == 0
    out = capsys.readouterr().out
    assert "pick code: opencode:provider/m (score" in out
    assert "(high)" not in out
    # bare agent:model drops every effort of it
    assert main(["pick", "--kind", "code", "--exclude", "opencode:provider/m"]) == 0
    assert "no graded code jobs yet" in capsys.readouterr().out


def test_pick_exclude_everything_says_nothing(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    _grade_code("provider/a", 90)
    assert main(["pick", "--kind", "code", "--exclude", "opencode:provider/a"]) == 0
    assert "no graded code jobs yet" in capsys.readouterr().out


def test_project_name_is_the_repository_seen_from_a_worktree(tmp_path: Path, monkeypatch):
    import subprocess

    from crew_chief.cli import _project_name

    repo = tmp_path / "shop"
    repo.mkdir()
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*git, "init", "-q"], cwd=repo, check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "start"], cwd=repo, check=True)
    subprocess.run([*git, "worktree", "add", "-q", "-b", "lane", str(tmp_path / "shop-lane")], cwd=repo, check=True)
    monkeypatch.chdir(tmp_path / "shop-lane")
    assert _project_name() == "shop"
    monkeypatch.chdir(tmp_path)
    assert _project_name() == tmp_path.name


def test_coordinate_is_a_kind(capsys):
    """Race engineers are graded as coordinate work."""
    from crew_chief.cli import main

    assert main(["record", "--kind", "coordinate", "--agent", "claude", "--model", "m",
                 "--outcome", "pass", "--score", "80", "--project", "p"]) == 0
    assert main(["pick", "--kind", "coordinate"]) == 0
    assert "claude:m" in capsys.readouterr().out


def test_record_drops_a_repeated_agent_prefix(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["record", "--kind", "code", "--agent", "opencode", "--model", "opencode:opencode:opencode-go/x",
                 "--outcome", "pass", "--score", "80", "--project", "shop"]) == 0
    assert ledger.read()[-1]["model"] == "opencode-go/x"
    assert "recorded opencode:opencode-go/x" in capsys.readouterr().out


def test_scores_read_an_old_prefixed_model_as_the_clean_one():
    rows = score.table([_entry("opencode:x", 90), _entry("x", 70)], now=NOW)
    assert [(r["executor"], r["n"]) for r in rows] == [("opencode:x", 2)]


def _failed_run(jobs: Path, run_id: str, model: str, log: str, hours_ago: float = 1.0) -> None:
    from datetime import datetime, timedelta, timezone
    jobs.mkdir(parents=True, exist_ok=True)
    start = (datetime.now(timezone.utc) - timedelta(hours=hours_ago)).isoformat()
    (jobs / f"{run_id}.meta.json").write_text(json.dumps(
        {"id": run_id, "agent": "opencode", "model": model, "start": start}), encoding="utf-8")
    (jobs / f"{run_id}.rc").write_text("1", encoding="utf-8")
    (jobs / f"{run_id}.log").write_text(log, encoding="utf-8")


def test_pick_benches_a_model_that_failed_on_its_provider(tmp_path: Path, monkeypatch, capsys):
    # 21/11: a free model out of its daily quota kept being picked on its old score
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CREW_CHIEF_JOB_DIR", str(tmp_path / "jobs"))
    _grade_code("provider/best", 90)
    _grade_code("provider/next", 80)
    _failed_run(tmp_path / "jobs", "r1", "provider/best", "Error: Model unavailable: provider-2/any-model\n")
    assert main(["pick", "--kind", "code"]) == 0
    assert "opencode:provider/next" in capsys.readouterr().out.splitlines()[0]


def test_pick_ignores_old_or_ordinary_failures(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CREW_CHIEF_JOB_DIR", str(tmp_path / "jobs"))
    _grade_code("provider/best", 90)
    _grade_code("provider/next", 80)
    _failed_run(tmp_path / "jobs", "old", "provider/best", "429 rate limit\n", hours_ago=7)
    _failed_run(tmp_path / "jobs", "bug", "provider/best", "AssertionError: tests failed\n")
    assert main(["pick", "--kind", "code"]) == 0
    assert "opencode:provider/best" in capsys.readouterr().out.splitlines()[0]


def test_pick_with_everyone_benched_picks_as_before(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CREW_CHIEF_JOB_DIR", str(tmp_path / "jobs"))
    _grade_code("provider/only", 90)
    _failed_run(tmp_path / "jobs", "r1", "provider/only",
                "! retrying (attempt 2): All credentials for model x are cooling down\n")
    assert main(["pick", "--kind", "code"]) == 0
    assert "opencode:provider/only" in capsys.readouterr().out.splitlines()[0]


def test_pick_does_not_bench_on_the_models_own_text(tmp_path: Path, monkeypatch, capsys):
    # review of 0.17.4: 15 of 249 good runs on the Orca had "503", "quota" or "Model unavailable" in their own text
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CREW_CHIEF_JOB_DIR", str(tmp_path / "jobs"))
    _grade_code("provider/best", 90)
    _grade_code("provider/next", 80)
    _failed_run(tmp_path / "jobs", "t1", "provider/best",
                "2 files changed, 503 insertions(+)\n/healthz returning 200 and 503\n"
                "the drivers all failed with 'Model unavailable'\ntimeout: 4h\n")
    assert main(["pick", "--kind", "code"]) == 0
    assert "opencode:provider/best" in capsys.readouterr().out.splitlines()[0]


def test_pick_bench_never_empties_a_cost_ceiling(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CREW_CHIEF_JOB_DIR", str(tmp_path / "jobs"))
    _grade_code("provider/free", 90)
    for _ in range(2):
        ledger.append({"kind": "code", "agent": "opencode", "model": "provider/paid", "cost": "paid",
                       "outcome": "pass", "score": 95, "project": "shop"})
    _failed_run(tmp_path / "jobs", "r1", "provider/free", "Error: Model unavailable: x\n")
    assert main(["pick", "--kind", "code", "--max-cost", "free"]) == 0
    assert "opencode:provider/free" in capsys.readouterr().out.splitlines()[0]
