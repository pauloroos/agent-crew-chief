"""Tests for declared models (models.toml): written first, alongside T001-T003."""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from crew_chief import ledger, models
from crew_chief.cli import main


def _write_global(ledger_home: Path, text: str) -> Path:
    path = ledger_home / "models.toml"
    path.write_text(text, encoding="utf-8")
    return path


def _repo(tmp_path: Path, monkeypatch, name: str = "shop") -> Path:
    repo = tmp_path / name
    (repo / ".crew-chief").mkdir(parents=True)
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*git, "init", "-q"], cwd=repo, check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "start"], cwd=repo, check=True)
    monkeypatch.chdir(repo)
    return repo


def _write_project(repo: Path, text: str) -> Path:
    path = repo / ".crew-chief" / "models.toml"
    path.write_text(text, encoding="utf-8")
    return path


def _grade(model: str, value: int, kind: str = "code", cost: str = "free", n: int = 1,
           agent: str = "opencode", **extra) -> None:
    now = datetime.now(timezone.utc)
    for i in range(n):
        # FR-003: read() dedupes byte-identical entries, so each simulated
        # grade needs its own timestamp to count as its own grading event.
        at = (now + timedelta(seconds=i)).isoformat(timespec="seconds")
        ledger.append({"at": at, "kind": kind, "agent": agent, "model": model, "cost": cost,
                       "outcome": "pass" if value >= 60 else "fail",
                       "score": value, "project": "shop", **extra})


FREE_A = """\
[[model]]
agent = "opencode"
model = "provider/model-a"
cost = "free"
"""

PAID_B = """\
[[model]]
agent = "opencode"
model = "provider/model-b"
cost = "paid"
"""


def test_no_file_pick_matches_08(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert models.load() == ([], [])
    _grade("provider/model-a", 90, n=2)
    assert main(["pick", "--kind", "code"]) == 0
    assert capsys.readouterr().out.startswith(
        "pick code: opencode:provider/model-a (score 76.7, n 2, free)\n")
    assert main(["pick", "--kind", "docs"]) == 0
    assert "no graded docs jobs yet" in capsys.readouterr().out
    assert main(["score"]) == 0
    assert "not tried yet" not in capsys.readouterr().out


def test_no_file_models_message(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["models"]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0] == "No models.toml found: ACC pick uses the scoreboard only."
    assert str(models.global_path()) in out


def test_only_global(ledger_home: Path, tmp_path: Path, monkeypatch, capsys):
    global_path = _write_global(ledger_home, FREE_A + PAID_B.replace(
        'cost = "paid"', 'cost = "paid"\nkinds = ["tests"]'))
    monkeypatch.chdir(tmp_path)
    assert main(["models"]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0] == f"models from: {global_path}"
    assert "| model | from | cost | kinds | scores | note |" in out
    assert "| opencode:provider/model-a | global | free | all | not tried yet |  |" in out
    assert main(["models", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["files"] == [str(global_path)]
    assert [(m["model"], m["source"], m["kinds"]) for m in payload["models"]] == [
        ("provider/model-a", "global", None), ("provider/model-b", "global", ["tests"])]
    # only model-a takes code work
    assert main(["pick", "--kind", "code"]) == 0
    assert capsys.readouterr().out.startswith(
        "pick code: opencode:provider/model-a (not tried yet, free) - record its score")


def test_only_project(tmp_path: Path, monkeypatch, capsys):
    repo = _repo(tmp_path, monkeypatch)
    project_path = _write_project(repo, FREE_A)
    assert main(["models"]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0] == f"models from: {project_path}"
    assert "| opencode:provider/model-a | project | free | all | not tried yet |  |" in out


def test_project_overrides_one_field(ledger_home: Path, tmp_path: Path, monkeypatch, capsys):
    _write_global(ledger_home, FREE_A.replace('cost = "free"', 'cost = "cheap"\nnote = "global note"'))
    repo = _repo(tmp_path, monkeypatch)
    _write_project(repo, """\
[[model]]
agent = "opencode"
model = "provider/model-a"
note = "project note"
""")
    assert main(["models", "--json"]) == 0
    (entry,) = json.loads(capsys.readouterr().out)["models"]
    assert (entry["cost"], entry["note"], entry["source"]) == ("cheap", "project note", "project")


def test_project_enabled_false_switches_off_global(ledger_home: Path, tmp_path: Path,
                                                   monkeypatch, capsys):
    _write_global(ledger_home, FREE_A + PAID_B)
    repo = _repo(tmp_path, monkeypatch)
    _write_project(repo, """\
[[model]]
agent = "opencode"
model = "provider/model-a"
enabled = false
""")
    assert main(["models", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert [m["model"] for m in payload["models"]] == ["provider/model-b"]


def test_inherit_false(ledger_home: Path, tmp_path: Path, monkeypatch, capsys):
    _write_global(ledger_home, FREE_A)
    repo = _repo(tmp_path, monkeypatch)
    _write_project(repo, "inherit = false\n" + PAID_B)
    assert main(["models", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert [(m["model"], m["source"]) for m in payload["models"]] == [("provider/model-b", "project")]


def test_kinds_filter_excludes_everything(ledger_home: Path, tmp_path: Path, monkeypatch, capsys):
    _write_global(ledger_home, FREE_A.replace('cost = "free"', 'cost = "free"\nkinds = ["tests"]'))
    monkeypatch.chdir(tmp_path)
    assert main(["pick", "--kind", "code"]) == 0
    assert capsys.readouterr().out == (
        "no model in your models.toml takes code work: add one or widen --max-cost\n")


def test_max_cost(ledger_home: Path, tmp_path: Path, monkeypatch, capsys):
    _write_global(ledger_home, FREE_A.replace('cost = "free"', 'cost = "cheap"') + PAID_B)
    _grade("provider/model-b", 100, cost="paid", n=2)
    monkeypatch.chdir(tmp_path)
    assert main(["pick", "--kind", "code", "--max-cost", "cheap"]) == 0
    assert capsys.readouterr().out.startswith(
        "pick code: opencode:provider/model-a (not tried yet, cheap) - record its score")
    assert main(["pick", "--kind", "code", "--max-cost", "free"]) == 0
    assert capsys.readouterr().out == (
        "no model in your models.toml takes code work within free: add one or widen --max-cost\n")


def test_untried_cheapest_tier_before_not_proven(ledger_home: Path, tmp_path: Path,
                                                monkeypatch, capsys):
    _write_global(ledger_home, FREE_A + PAID_B)
    _grade("provider/model-b", 100, cost="paid")  # one great grade: not proven yet
    monkeypatch.chdir(tmp_path)
    assert main(["pick", "--kind", "code"]) == 0
    assert capsys.readouterr().out.startswith(
        "pick code: opencode:provider/model-a (not tried yet, free) - record its score")


def test_proven_wins_over_untried(ledger_home: Path, tmp_path: Path, monkeypatch, capsys):
    _write_global(ledger_home, FREE_A + PAID_B)
    _grade("provider/model-b", 100, cost="paid", n=2)
    monkeypatch.chdir(tmp_path)
    assert main(["pick", "--kind", "code"]) == 0
    assert capsys.readouterr().out.startswith(
        "pick code: opencode:provider/model-b (score 83.3, n 2, paid)\n")


def test_graded_model_outside_the_list_is_never_picked(ledger_home: Path, tmp_path: Path,
                                                      monkeypatch, capsys):
    _write_global(ledger_home, FREE_A)
    _grade("provider/outsider", 100, n=3)
    monkeypatch.chdir(tmp_path)
    assert main(["pick", "--kind", "code"]) == 0
    assert capsys.readouterr().out.startswith(
        "pick code: opencode:provider/model-a (not tried yet, free) - record its score")
    assert main(["pick", "--kind", "code", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["pick"]["model"] == "provider/model-a"
    assert all(r["model"] != "provider/outsider" for r in payload["rows"])


def test_score_kind_collapses_untried_rows(ledger_home: Path, tmp_path: Path, monkeypatch, capsys):
    _write_global(ledger_home, FREE_A + PAID_B + """\
[[model]]
agent = "opencode"
model = "provider/model-c"
cost = "free"
""")
    _grade("provider/model-a", 90, n=2)
    monkeypatch.chdir(tmp_path)
    assert main(["score", "--kind", "code"]) == 0
    out = capsys.readouterr().out
    assert "| opencode:provider/model-a |" in out
    assert "| - | 0 |" not in out
    assert "not tried yet (2): opencode:provider/model-b, opencode:provider/model-c" in out


def test_score_kind_adds_n0_rows(ledger_home: Path, tmp_path: Path, monkeypatch, capsys):
    _write_global(ledger_home, FREE_A + PAID_B)
    _grade("provider/model-a", 90, n=2)
    monkeypatch.chdir(tmp_path)
    assert main(["score", "--kind", "code"]) == 0
    out = capsys.readouterr().out
    assert "| opencode:provider/model-b |" not in out
    assert "not tried yet (1): opencode:provider/model-b" in out
    assert main(["score", "--kind", "code", "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert [(r["model"], r["n"]) for r in rows] == [("provider/model-a", 2), ("provider/model-b", 0)]


def test_pick_text_keeps_untried_rows(ledger_home: Path, tmp_path: Path, monkeypatch, capsys):
    _write_global(ledger_home, FREE_A + PAID_B)
    _grade("provider/model-a", 90, n=2)
    monkeypatch.chdir(tmp_path)
    assert main(["pick", "--kind", "code"]) == 0
    out = capsys.readouterr().out
    assert "| opencode:provider/model-b | - | 0 | - |" in out


def test_models_graded_but_not_listed(ledger_home: Path, tmp_path: Path, monkeypatch, capsys):
    _write_global(ledger_home, FREE_A)
    _grade("model-x", 80, kind="coordinate", agent="claude")
    monkeypatch.chdir(tmp_path)
    assert main(["models"]) == 0
    out = capsys.readouterr().out
    assert "graded but not listed: claude:model-x (coordinate 65.0, n 1)" in out
    assert main(["models", "--json"]) == 0
    assert "graded but not listed" not in capsys.readouterr().out


def test_models_graded_but_not_listed_several_kinds(ledger_home: Path, tmp_path: Path,
                                                    monkeypatch, capsys):
    _write_global(ledger_home, FREE_A)
    _grade("model-x", 90, kind="code", agent="claude", n=2)
    _grade("model-x", 60, kind="review", agent="claude")
    monkeypatch.chdir(tmp_path)
    assert main(["models"]) == 0
    out = capsys.readouterr().out
    assert "graded but not listed: claude:model-x (code 76.7, n 2; review 55.0, n 1)" in out


def test_models_no_hint_when_all_graded_are_listed(ledger_home: Path, tmp_path: Path,
                                                   monkeypatch, capsys):
    _write_global(ledger_home, FREE_A)
    _grade("provider/model-a", 90, n=2)
    monkeypatch.chdir(tmp_path)
    assert main(["models"]) == 0
    assert "graded but not listed" not in capsys.readouterr().out


def test_score_without_kind_lists_not_tried_yet(ledger_home: Path, tmp_path: Path,
                                                monkeypatch, capsys):
    _write_global(ledger_home, FREE_A + PAID_B)
    _grade("provider/model-a", 90, n=2)
    monkeypatch.chdir(tmp_path)
    assert main(["score"]) == 0
    out = capsys.readouterr().out
    section = out.split("## not tried yet", 1)[1]
    assert "opencode:provider/model-b" in section
    assert "provider/model-a" not in section


def test_effort_matches_only_same_effort_grades(ledger_home: Path, tmp_path: Path,
                                                monkeypatch, capsys):
    _write_global(ledger_home, FREE_A.replace('cost = "free"', 'cost = "free"\neffort = "high"'))
    _grade("provider/model-a", 90, n=2)
    _grade("provider/model-a", 40, n=2, effort="high")
    monkeypatch.chdir(tmp_path)
    assert main(["models", "--json"]) == 0
    (entry,) = json.loads(capsys.readouterr().out)["models"]
    assert [(s["kind"], s["n"]) for s in entry["scores"]] == [("code", 2)]
    assert main(["models"]) == 0
    assert "| opencode:provider/model-a (high) | global | free | all | code " in capsys.readouterr().out


INVALID_GLOBAL = {
    "broken TOML": "[[model\nagent = ",
    "bad cost": FREE_A.replace('cost = "free"', 'cost = "luxury"'),
    "missing agent": '[[model]]\nmodel = "provider/model-a"\ncost = "free"\n',
    "unknown model key": FREE_A + 'foo = 1\n',
    "unknown top key": 'oops = true\n' + FREE_A,
    "inherit in global": "inherit = false\n" + FREE_A,
    "missing cost": '[[model]]\nagent = "opencode"\nmodel = "provider/model-a"\n',
    "duplicate": FREE_A + FREE_A,
    "bad kinds": FREE_A.replace('cost = "free"', 'cost = "free"\nkinds = ["poetry"]'),
}


@pytest.mark.parametrize("content", INVALID_GLOBAL.values(), ids=list(INVALID_GLOBAL))
def test_invalid_global_file_exits_2(ledger_home: Path, tmp_path: Path, monkeypatch,
                                     capsys, content: str):
    global_path = _write_global(ledger_home, content)
    monkeypatch.chdir(tmp_path)
    for command in (["models"], ["pick", "--kind", "code"], ["score"]):
        assert main(command) == 2
        err = capsys.readouterr().err
        assert str(global_path) in err


def test_project_inherit_must_be_bool(tmp_path: Path, monkeypatch, capsys):
    repo = _repo(tmp_path, monkeypatch)
    project_path = _write_project(repo, 'inherit = "yes"\n' + FREE_A)
    assert main(["models"]) == 2
    assert str(project_path) in capsys.readouterr().err


def test_record_ignores_an_invalid_file(ledger_home: Path, tmp_path: Path, monkeypatch, capsys):
    _write_global(ledger_home, INVALID_GLOBAL["broken TOML"])
    monkeypatch.chdir(tmp_path)
    assert main(["record", "--kind", "code", "--agent", "opencode", "--model", "provider/model-a",
                 "--cost", "free", "--outcome", "pass", "--score", "80", "--project", "shop"]) == 0
    assert len(ledger.read()) == 1


def test_worktree_reads_the_main_repo_file(tmp_path: Path, monkeypatch, capsys):
    repo = _repo(tmp_path, monkeypatch, name="shop")
    project_path = _write_project(repo, FREE_A)
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*git, "worktree", "add", "-q", "-b", "lane", str(tmp_path / "shop-lane")],
                   cwd=repo, check=True)
    monkeypatch.chdir(tmp_path / "shop-lane")
    assert models.project_path() == project_path
    assert main(["models"]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0] == f"models from: {project_path}"
    assert "| opencode:provider/model-a | project |" in out


def test_pick_exclude_best_gets_next(ledger_home: Path, tmp_path: Path, monkeypatch, capsys):
    _write_global(ledger_home, FREE_A + PAID_B)
    _grade("provider/model-a", 80, n=2)
    _grade("provider/model-b", 90, cost="paid", n=2)
    monkeypatch.chdir(tmp_path)
    assert main(["pick", "--kind", "code", "--exclude", "opencode:provider/model-b"]) == 0
    out = capsys.readouterr().out
    assert "opencode:provider/model-a" in out.splitlines()[0]
    assert "opencode:provider/model-b" not in out


def test_pick_exclude_twice(ledger_home: Path, tmp_path: Path, monkeypatch, capsys):
    _write_global(ledger_home, FREE_A + PAID_B + """\
[[model]]
agent = "opencode"
model = "provider/model-c"
cost = "free"
""")
    monkeypatch.chdir(tmp_path)
    assert main(["pick", "--kind", "code", "--exclude", "opencode:provider/model-a",
                 "--exclude", "opencode:provider/model-b"]) == 0
    out = capsys.readouterr().out
    assert "opencode:provider/model-c" in out.splitlines()[0]
    assert "opencode:provider/model-a" not in out
    assert "opencode:provider/model-b" not in out


def test_pick_exclude_effort(ledger_home: Path, tmp_path: Path, monkeypatch, capsys):
    _write_global(ledger_home, """\
[[model]]
agent = "opencode"
model = "provider/model-a"
cost = "free"
effort = "high"
[[model]]
agent = "opencode"
model = "provider/model-b"
cost = "free"
""")
    _grade("provider/model-a", 90, n=2, effort="high")
    monkeypatch.chdir(tmp_path)
    # spelled with effort drops only that row
    assert main(["pick", "--kind", "code",
                 "--exclude", "opencode:provider/model-a (high)"]) == 0
    out = capsys.readouterr().out
    assert "opencode:provider/model-b" in out.splitlines()[0]
    assert "opencode:provider/model-a (high)" not in out
    # bare agent:model drops every effort of it
    assert main(["pick", "--kind", "code", "--exclude", "opencode:provider/model-a",
                 "--exclude", "opencode:provider/model-b"]) == 0
    assert "no model in your models.toml takes code work" in capsys.readouterr().out


def test_pick_exclude_everything_says_nothing(ledger_home: Path, tmp_path: Path,
                                              monkeypatch, capsys):
    _write_global(ledger_home, FREE_A)
    monkeypatch.chdir(tmp_path)
    assert main(["pick", "--kind", "code", "--exclude", "opencode:provider/model-a"]) == 0
    assert "no model in your models.toml takes code work" in capsys.readouterr().out


def test_max_cost_from_env(ledger_home: Path, tmp_path: Path, monkeypatch, capsys):
    _write_global(ledger_home, FREE_A.replace('cost = "free"', 'cost = "included"') + PAID_B)
    _grade("provider/model-b", 100, cost="paid", n=2)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CREW_CHIEF_MAX_COST", "included")
    assert main(["pick", "--kind", "code"]) == 0
    assert capsys.readouterr().out.startswith("pick code: opencode:provider/model-a (not tried yet, included)")
    assert main(["pick", "--kind", "code", "--max-cost", "paid"]) == 0  # cannot raise the ceiling
    assert capsys.readouterr().out.startswith("pick code: opencode:provider/model-a")
    monkeypatch.setenv("CREW_CHIEF_MAX_COST", "caro")
    assert main(["pick", "--kind", "code"]) == 2


def test_draws_among_proven_of_the_cheapest_tier(ledger_home: Path, tmp_path: Path, monkeypatch, capsys):
    third = FREE_A.replace("provider/model-a", "provider/model-c")
    _write_global(ledger_home, FREE_A + third + PAID_B)
    for m in ("provider/model-a", "provider/model-c"):
        _grade(m, 90, n=2)
    _grade("provider/model-b", 100, cost="paid", n=2)
    monkeypatch.chdir(tmp_path)
    seen = set()
    for _ in range(40):
        assert main(["pick", "--kind", "code"]) == 0
        out = capsys.readouterr().out.splitlines()[0]
        assert out.endswith("- drawn among 2 proven"), out
        seen.add(out.split()[2])
    assert seen == {"opencode:provider/model-a", "opencode:provider/model-c"}  # paid model-b never drawn


def test_launch_model_with_agent_prefix_becomes_the_declared_name(ledger_home: Path, monkeypatch, tmp_path: Path):
    # 21/11 on the Orca: 21 runs died at start on opencode/opencode-go/beam-free and opencode/kpa/claude-opus-5-5
    from crew_chief import cli
    monkeypatch.chdir(tmp_path)
    _write_global(ledger_home, '[[model]]\nagent = "opencode"\nmodel = "opencode-go/beam-free"\ncost = "free"\n\n'
                  '[[model]]\nagent = "opencode"\nmodel = "omni/kpa/claude-opus-5-5"\ncost = "free"\n')
    assert cli._resolve_model("opencode", "opencode/opencode-go/beam-free") == "opencode-go/beam-free"
    assert cli._resolve_model("opencode", "opencode/kpa/claude-opus-5-5") == "omni/kpa/claude-opus-5-5"
    assert cli._resolve_model("opencode", "omni/kpa/claude-opus-5-5") == "omni/kpa/claude-opus-5-5"
    assert cli._resolve_model("opencode", "opencode/beam-free") == "opencode/beam-free"  # OpenCode's own provider
    assert cli._resolve_model("opencode", "opencode/nada/x") == "opencode/nada/x"  # no declared match: as written
    assert cli._resolve_model("opencode", None) is None


@pytest.mark.parametrize("project", ["inherit=false", FREE_A + "enabled=false"])
def test_empty_policy_blocks_history(ledger_home, tmp_path, monkeypatch, capsys, project):
    _write_global(ledger_home, FREE_A)
    _write_project(_repo(tmp_path, monkeypatch), project)
    _grade("provider/model-a", 100, n=2)
    assert main(["pick", "--kind", "code", "--json"]) == 1
    assert json.loads(capsys.readouterr().out) == {
        "pick": None, "rows": [], "error": "no eligible model for code"}


def test_relay_does_not_raise_cap_or_reuse_failure(ledger_home, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CREW_CHIEF_MAX_COST", "included")
    _write_global(ledger_home, FREE_A + PAID_B)
    assert main(["pick", "--kind", "code", "--max-cost", "paid", "--exclude",
                 "opencode:provider/model-a", "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["pick"] is None


def test_no_files_models_json(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["models", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == {"files": [], "models": []}
