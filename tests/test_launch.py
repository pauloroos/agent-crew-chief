"""ACC launch / runs / compare: a run starts in an Orca terminal when Orca runs, else in the background, and
leaves the same files either way. No real orca, agent or bash runs here: ``call`` and ``spawn`` are fakes."""

from __future__ import annotations

import json
import os
import shutil
import sys
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

from crew_chief import launch

NOW = datetime(2026, 11, 17, 20, 0, 0, tzinfo=timezone.utc)


class FakeOrca:
    """Answers ``orca`` calls like Orca 1.4.256; records them."""

    def __init__(self, ready=True, opens=True, add_fails=False):
        self.ready, self.opens, self.add_fails, self.calls = ready, opens, add_fails, []

    def __call__(self, args):
        self.calls.append(args)
        if args[:1] == ["status"]:
            return {"runtime": {"state": "ready" if self.ready else "starting", "reachable": self.ready}}
        if args[:2] == ["repo", "add"]:
            return None if self.add_fails else {"repo": {"id": "r1"}}
        if args[:2] == ["terminal", "create"]:
            return {"terminal": {"handle": "t1"}} if self.opens else None
        raise AssertionError(args)


def _brief(tmp_path: Path, text: str = "Fix the greeting: say 'olá' and $HOME stays literal.") -> Path:
    brief = tmp_path / "pedido.md"
    brief.write_text(text, encoding="utf-8")
    return brief


def _go(tmp_path, orca, spawned, **kw):
    opts = dict(mode="crew", agent="opencode", model="omni/pensar", timeout="4h", job_dir=tmp_path / "jobs",
                job_id=None, title=None, where="auto", cwd=tmp_path, call=orca, spawn=spawned.append, now=NOW)
    opts.update(kw)
    return launch.launch(_brief(tmp_path), **opts)


def _repo_with_worktree(tmp_path: Path) -> tuple[Path, Path]:
    """A repo and one linked worktree of it (what a lane worktree is)."""
    if not shutil.which("git"):
        pytest.skip("git is not on PATH")
    repo, worktree = tmp_path / "repo", tmp_path / "lane"
    repo.mkdir()
    git = ["git", "-C", str(repo)]
    subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
    subprocess.run(git + ["-c", "user.email=t@example.com", "-c", "user.name=Test",
                          "commit", "-q", "--allow-empty", "-m", "init"], check=True, capture_output=True)
    subprocess.run(git + ["worktree", "add", "-q", str(worktree)], check=True, capture_output=True)
    return repo, worktree


def test_the_run_script_exports_the_git_tools_the_terminal_lacks(tmp_path, monkeypatch):
    """An Orca terminal's PATH has no cat, tee or timeout: the script brings Git's."""
    monkeypatch.setattr(launch, "_git_usr_bin", lambda: "/c/Program Files/Git/usr/bin")
    _go(tmp_path, FakeOrca(), [], job_id="p1")
    script = (tmp_path / "jobs" / "p1.run.sh").read_text(encoding="utf-8")
    assert 'export PATH="/c/Program Files/Git/usr/bin:$PATH"' in script


def test_only_the_main_repo_is_added_to_orca(tmp_path):
    """A lane worktree is a child of the repo Orca knows: adding it would duplicate the project."""
    repo, worktree = _repo_with_worktree(tmp_path)
    main = FakeOrca()
    _go(tmp_path, main, [], job_id="w1", cwd=repo)
    assert [c for c in main.calls if c[:2] == ["repo", "add"]] == [["repo", "add", "--path", repo.as_posix()]]
    lane = FakeOrca()
    run = _go(tmp_path, lane, [], job_id="w2", cwd=worktree)
    assert run["where"] == "orca"
    assert not [c for c in lane.calls if c[:2] == ["repo", "add"]]
    create = lane.calls[-1]
    assert create[:2] == ["terminal", "create"]
    assert create[create.index("--worktree") + 1] == f"path:{worktree.as_posix()}"


def test_orca_running_opens_a_titled_terminal_running_the_script(tmp_path):
    orca, spawned = FakeOrca(), []
    run = _go(tmp_path, orca, spawned, job_id="20261117-200000-abc123")
    assert run["where"] == "orca" and spawned == []
    create = orca.calls[-1]
    assert create[:2] == ["terminal", "create"]
    assert create[create.index("--worktree") + 1] == f"path:{tmp_path.as_posix()}"
    assert create[create.index("--title") + 1] == f"acc {tmp_path.name} 20261117-200000-abc123"
    script = tmp_path / "jobs" / "20261117-200000-abc123.run.sh"
    assert create[create.index("--command") + 1] == launch.terminal_command(script)
    assert script.as_posix() in launch.terminal_command(script)


def test_repo_already_in_orca_does_not_stop_the_launch(tmp_path):
    run = _go(tmp_path, FakeOrca(add_fails=True), [])
    assert run["where"] == "orca"


def test_no_orca_runs_in_the_background(tmp_path):
    spawned = []
    run = _go(tmp_path, FakeOrca(ready=False), spawned)
    assert run["where"] == "background"
    assert spawned == [tmp_path / "jobs" / f"{run['id']}.run.sh"]


def test_orca_refusing_the_terminal_falls_back_to_the_background(tmp_path):
    spawned = []
    run = _go(tmp_path, FakeOrca(opens=False), spawned)
    assert run["where"] == "background" and len(spawned) == 1


def test_where_orca_without_orca_is_an_error(tmp_path):
    with pytest.raises(launch.LaunchError, match="Orca"):
        _go(tmp_path, FakeOrca(ready=False), [], where="orca")


def test_crew_mode_asks_for_acc_and_direct_sends_the_request_as_is(tmp_path):
    crew = _go(tmp_path, FakeOrca(), [], job_id="a-1")
    direct = _go(tmp_path, FakeOrca(), [], job_id="a-2", mode="direct")
    jobs = tmp_path / "jobs"
    crew_prompt = (jobs / "a-1.prompt.md").read_text(encoding="utf-8")
    assert "ACC launch --direct" in crew_prompt
    assert "sem Orca" not in crew_prompt
    assert "ACC launch --engineer" not in crew_prompt
    assert "pull request is open" in crew_prompt
    assert (jobs / "a-2.prompt.md").read_text(encoding="utf-8") == _brief(tmp_path).read_text(encoding="utf-8")
    assert json.loads((jobs / "a-2.meta.json").read_text(encoding="utf-8"))["mode"] == "direct"
    assert crew["id"] == "a-1" and direct["id"] == "a-2"


def test_script_never_inlines_the_request_and_keeps_pid_log_rc(tmp_path):
    _go(tmp_path, FakeOrca(), [], job_id="j1")
    script = (tmp_path / "jobs" / "j1.run.sh").read_text(encoding="utf-8")
    assert "olá" not in script and "$HOME stays" not in script
    for piece in ('echo $$ > ', "j1.pid", "timeout 4h opencode run --standalone --auto -m \"$pin\"",
                  '"$(cat ', "j1.prompt.md", "< /dev/null", "| tee ", "j1.log", "${PIPESTATUS[0]}", "j1.rc",
                  "export CREW_CHIEF_JOB_ID=j1", "export CREW_CHIEF_COORDINATOR=opencode:omni/pensar"):
        assert piece in script, piece


def test_launcher_env_reaches_the_terminal(tmp_path, monkeypatch):
    monkeypatch.setenv("CREW_CHIEF_CARD", "COMP-12")
    _go(tmp_path, FakeOrca(), [], job_id="j2")
    assert "export CREW_CHIEF_CARD=COMP-12" in (tmp_path / "jobs" / "j2.run.sh").read_text(encoding="utf-8")


@pytest.mark.parametrize("agent,piece", [("claude", "claude -p --dangerously-skip-permissions --model m1"),
                                         ("codex", "codex exec --dangerously-bypass-approvals-and-sandbox -m m1")])
def test_other_agents(tmp_path, agent, piece):
    _go(tmp_path, FakeOrca(), [], job_id="j3", mode="direct", agent=agent, model="m1")
    assert piece in (tmp_path / "jobs" / "j3.run.sh").read_text(encoding="utf-8")


@pytest.mark.parametrize("bad", ["../x", "a b", "", "x;rm"])
def test_bad_id_is_refused(tmp_path, bad):
    with pytest.raises(launch.LaunchError):
        _go(tmp_path, FakeOrca(), [], job_id=bad)


def test_same_id_twice_is_refused(tmp_path):
    _go(tmp_path, FakeOrca(), [], job_id="j4")
    with pytest.raises(launch.LaunchError, match="already"):
        _go(tmp_path, FakeOrca(), [], job_id="j4")


def test_default_id_is_a_launcher_id(tmp_path):
    run = _go(tmp_path, FakeOrca(), [])
    assert run["id"].startswith("20261117-200000-") and len(run["id"]) == 22


def test_state_follows_the_files(tmp_path):
    jobs = tmp_path / "jobs"
    _go(tmp_path, FakeOrca(), [], job_id="s1")
    assert launch.state(jobs, "s1")["state"] == "starting"
    (jobs / "s1.pid").write_text(f"{os.getpid()}\n")
    (jobs / "s1.log").write_text("line 1\nline 2\n")
    got = launch.state(jobs, "s1")
    assert got["state"] == "running" and got["tail"][-1] == "line 2"
    (jobs / "s1.rc").write_text("0\n")
    assert launch.state(jobs, "s1")["state"] == "finished"
    (jobs / "s1.rc").write_text("124\n")
    assert launch.state(jobs, "s1") ["state"] == "failed"


def _done(jobs: Path, run_id: str, mode: str, rc: int, minutes: float):
    meta = {"id": run_id, "mode": mode, "agent": "opencode", "model": "m", "repo": "r", "where": "orca",
            "start": "2026-11-17T20:00:00+00:00"}
    jobs.mkdir(parents=True, exist_ok=True)
    (jobs / f"{run_id}.meta.json").write_text(json.dumps(meta))
    rc_file = jobs / f"{run_id}.rc"
    rc_file.write_text(f"{rc}\n")
    end = datetime(2026, 11, 17, 20, 0, tzinfo=timezone.utc).timestamp() + minutes * 60
    os.utime(rc_file, (end, end))


def test_compare_counts_each_mode(tmp_path, ledger_home):
    jobs = tmp_path / "jobs"
    _done(jobs, "20261117-200000-aaaaaa", "crew", 0, 30)
    _done(jobs, "20261117-200000-bbbbbb", "crew", 1, 50)
    _done(jobs, "20261117-200000-cccccc.opencode", "direct", 0, 10)
    # a summary line (ACC summary or a launcher) carries the PR; the launcher may add a suffix to the run id
    summary = ledger_home / "jobs" / "orca" / "2026-11.jsonl"
    summary.parent.mkdir(parents=True)
    summary.write_text(json.dumps({"id": "20261117-200000-cccccc", "pr_url": "https://x/pull/1"}) + "\n"
                       + json.dumps({"id": "20261117-200000-aaaaaa", "pr_url": "https://x/pull/2"}) + "\n")
    got = launch.compare(jobs)
    assert got["crew"] == {"runs": 2, "finished": 2, "ok": 1, "with_pr": 1, "minutes_median": 40.0}
    assert got["direct"] == {"runs": 1, "finished": 1, "ok": 1, "with_pr": 1, "minutes_median": 10.0}


def test_compare_since_skips_older_runs(tmp_path):
    jobs = tmp_path / "jobs"
    _done(jobs, "x1", "crew", 0, 5)
    assert launch.compare(jobs, since="2026-11-18") == {}


def test_cli_runs_and_compare(tmp_path, capsys):
    from crew_chief.cli import main

    jobs = tmp_path / "jobs"
    _done(jobs, "r1", "crew", 0, 12)
    assert main(["runs", "--job-dir", str(jobs)]) == 0
    assert "| r1 | finished | crew | orca |" in capsys.readouterr().out
    assert main(["runs", "r1", "--job-dir", str(jobs)]) == 0
    assert capsys.readouterr().out.startswith("r1: finished (rc 0)")
    assert main(["compare", "--job-dir", str(jobs)]) == 0
    assert "| crew | 1 | 1 | 1 | 0 | 12.0 |" in capsys.readouterr().out
    assert main(["runs", "nope", "--job-dir", str(jobs)]) == 2


def test_cli_launch_needs_orca_when_asked(tmp_path, capsys, monkeypatch):
    from crew_chief.cli import main

    monkeypatch.setattr(launch, "orca_call", lambda args: None)
    brief = _brief(tmp_path)
    assert main(["launch", "--brief", str(brief), "--where", "orca", "--job-dir", str(tmp_path / "j")]) == 2
    assert "Orca is not running" in capsys.readouterr().err


def test_compare_reads_the_launchers_own_summary_next_to_the_run(tmp_path):
    jobs = tmp_path / "jobs"
    _done(jobs, "20261117-214436-465ac8.opencode", "direct", 0, 3)
    (jobs / "20261117-214436-465ac8.resumo.json").write_text(json.dumps({"pr_url": "https://x/pull/4"}))
    assert launch.compare(jobs)["direct"]["with_pr"] == 1


def test_engineer_with_orca_launches_in_a_titled_terminal(tmp_path):
    orca, spawned = FakeOrca(ready=True, opens=True), []
    run = _go(tmp_path, orca, spawned, mode="engineer", slug="lanes-orca", lane="core", where="auto")
    assert run["where"] == "orca" and spawned == []
    create = [c for c in orca.calls if c[:2] == ["terminal", "create"]][-1]
    assert create[create.index("--title") + 1] == "acc-lanes-orca-core-engineer"
    prompt = (tmp_path / "jobs" / f"{run['id']}.prompt.md").read_text(encoding="utf-8")
    assert not prompt.startswith("ACC, sem Orca")
    assert "ACC launch --engineer" not in prompt  # direct mode: bare brief only


def test_engineer_without_orca_falls_back_to_background(tmp_path):
    spawned = []
    run = _go(tmp_path, FakeOrca(ready=False), spawned, mode="engineer", slug="lanes-orca", lane="core")
    assert run["where"] == "background"
    assert spawned == [tmp_path / "jobs" / f"{run['id']}.run.sh"]
    prompt = (tmp_path / "jobs" / f"{run['id']}.prompt.md").read_text(encoding="utf-8")
    assert "ACC launch --engineer" not in prompt


def test_cli_engineer_launch_writes_correct_meta(tmp_path, monkeypatch):
    from crew_chief.cli import main

    orca = FakeOrca(ready=True, opens=True)
    monkeypatch.setattr(launch, "orca_call", orca)
    brief = _brief(tmp_path)
    job_dir = tmp_path / "j"
    argv = ["launch", "--engineer", "--slug", "lanes-orca", "--lane", "core",
            "--brief", str(brief), "--job-dir", str(job_dir)]
    assert main(argv) == 0
    metas = list(job_dir.glob("*.meta.json"))
    assert len(metas) == 1
    meta = json.loads(metas[0].read_text(encoding="utf-8"))
    assert meta["mode"] == "direct"
    assert meta["title"] == "acc-lanes-orca-core-engineer"
    assert meta["where"] == "orca"


def test_cli_engineer_without_slug_or_lane_is_an_error(tmp_path, capsys):
    from crew_chief.cli import main

    brief = _brief(tmp_path)
    assert main(["launch", "--engineer", "--brief", str(brief), "--job-dir", str(tmp_path / "j")]) == 2
    err = capsys.readouterr().err
    assert "--slug" in err and "--lane" in err


def test_model_with_the_agent_prefix_from_pick(tmp_path):
    _go(tmp_path, FakeOrca(), [], job_id="j9", mode="direct", model="opencode:omni/agir")
    script = (tmp_path / "jobs" / "j9.run.sh").read_text(encoding="utf-8")
    assert "-m omni/agir" in script and "opencode:omni/agir" not in script.replace("CREW_CHIEF_COORDINATOR=opencode:omni/agir", "")


def test_max_cost_reaches_the_terminal(tmp_path, monkeypatch):
    monkeypatch.setenv("CREW_CHIEF_MAX_COST", "included")
    _go(tmp_path, FakeOrca(), [], job_id="j10")
    assert "export CREW_CHIEF_MAX_COST=included" in (tmp_path / "jobs" / "j10.run.sh").read_text(encoding="utf-8")


# --- 0.17.3: a crew chief that ends its turn before the delivery is resumed in its own session ---

FAKE_AGENT = """#!/bin/bash
n=$(cat "$FAKE_COUNT" 2>/dev/null || echo 0); n=$((n+1)); echo $n > "$FAKE_COUNT"
echo "call $n: $*" >> "$FAKE_CALLS"
echo "I will wait for the next step."
if [ "$n" -ge "$FAKE_DELIVER_AT" ]; then
  mkdir -p "$FAKE_JOBS/m" && echo "{\\"id\\": \\"$CREW_CHIEF_JOB_ID\\", \\"maquina\\": \\"m\\"}" >> "$FAKE_JOBS/m/2026-11.jsonl"
fi
"""


def _run_script(tmp_path, ledger_home, agent, deliver_at, mode="crew"):
    """Run the real script with a fake agent on PATH; the calls it got, its rc and its log."""
    bash = launch._bash()
    if bash is None:
        pytest.skip("bash is not on PATH")
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / agent).write_text(FAKE_AGENT, encoding="utf-8", newline="\n")
    (fake / agent).chmod(0o755)
    if os.name != "nt" and not shutil.which("timeout"):  # macOS without coreutils: the script needs one
        (fake / "timeout").write_text('#!/bin/bash\nshift\nexec "$@"\n', encoding="utf-8", newline="\n")
        (fake / "timeout").chmod(0o755)
    probe = tmp_path / "probe.py"
    probe.write_text("""import json, sys
assert sys.argv[1] == 'my-team'
print(json.dumps([dict(model='omni/pensar', cost='included', fallback=False)]))
""", encoding="utf-8")
    (ledger_home / "chief.toml").write_text(
        'combo="my-team"\nmodels=["omni/pensar"]\nprobe=' + json.dumps([sys.executable, str(probe)]),
        encoding="utf-8")
    _go(tmp_path, FakeOrca(), [], job_id="r1", agent=agent, mode=mode)
    env = {**os.environ, "PATH": str(fake) + os.pathsep + os.environ["PATH"], "FAKE_COUNT": str(tmp_path / "n"),
           "FAKE_CALLS": str(tmp_path / "calls"), "FAKE_DELIVER_AT": str(deliver_at),
           "FAKE_JOBS": str(ledger_home / "jobs")}
    jobs = tmp_path / "jobs"
    subprocess.run([bash, (jobs / "r1.run.sh").as_posix()], env=env, capture_output=True, timeout=120)
    calls = [c for c in (tmp_path / "calls").read_text(encoding="utf-8").splitlines() if c.startswith("call ")]
    return calls, int((jobs / "r1.rc").read_text().strip()), (jobs / "r1.log").read_text(encoding="utf-8")


def test_crew_chief_that_stops_early_is_resumed_in_its_own_session(tmp_path, ledger_home):
    calls, rc, log = _run_script(tmp_path, ledger_home, "opencode", deliver_at=2)
    assert rc == 0 and len(calls) == 2
    assert all("-m omni/pensar" in call for call in calls)
    assert "--session ses_acc-r1" in calls[0] and "--session ses_acc-r1" in calls[1]
    assert "ACC summary" in calls[1] and "ACC" in calls[0]
    assert "retomada 1 de 3" in log and "I will wait" in log


def test_crew_chief_without_delivery_after_three_resumes_fails(tmp_path, ledger_home):
    calls, rc, log = _run_script(tmp_path, ledger_home, "opencode", deliver_at=99)
    assert len(calls) == 4 and rc == 5
    assert "coordenador encerrou sem entrega 3x" in log


def test_crew_chief_that_delivers_is_not_resumed(tmp_path, ledger_home):
    calls, rc, _ = _run_script(tmp_path, ledger_home, "opencode", deliver_at=1)
    assert rc == 0 and len(calls) == 1


def test_direct_runs_are_never_resumed(tmp_path, ledger_home):
    calls, rc, _ = _run_script(tmp_path, ledger_home, "opencode", deliver_at=99, mode="direct")
    assert rc == 0 and len(calls) == 1 and "--session" not in calls[0]


def test_codex_crew_chief_without_delivery_fails_without_resume(tmp_path, ledger_home):
    calls, rc, log = _run_script(tmp_path, ledger_home, "codex", deliver_at=99)
    assert rc == 5 and len(calls) == 1
    assert "coordenador encerrou sem entrega" in log


def test_claude_crew_chief_resumes_its_own_session(tmp_path):
    _go(tmp_path, FakeOrca(), [], job_id="c1", agent="claude", model="m1")
    script = (tmp_path / "jobs" / "c1.run.sh").read_text(encoding="utf-8")
    sid = str(launch.uuid.uuid5(launch.uuid.NAMESPACE_URL, "acc:c1"))
    assert f"--session-id {sid}" in script and f"--resume {sid}" in script


def test_engineer_without_model_takes_the_pick_of_its_agent(tmp_path, monkeypatch):
    from crew_chief import ledger
    from crew_chief.cli import main

    monkeypatch.chdir(tmp_path)
    for agent, model, value in (("claude", "opus", 99), ("opencode", "omni/agir", 90)):
        for _ in range(2):
            ledger.append({"kind": "coordinate", "agent": agent, "model": model, "cost": "free",
                           "outcome": "pass", "score": value})
    monkeypatch.setattr(launch, "orca_call", FakeOrca())
    job_dir = tmp_path / "j"
    assert main(["launch", "--engineer", "--slug", "s", "--lane", "core", "--brief", str(_brief(tmp_path)),
                 "--job-dir", str(job_dir), "--id", "e1"]) == 0
    assert json.loads((job_dir / "e1.meta.json").read_text(encoding="utf-8"))["model"] == "omni/agir"
    assert "-m omni/agir" in (job_dir / "e1.run.sh").read_text(encoding="utf-8")


def test_repo_name_comes_from_origin_in_a_job_copy(tmp_path):
    if not shutil.which("git"):
        pytest.skip("git is not on PATH")
    copy = tmp_path / "shop.jobs" / "20261120-044548-6a2e62"
    copy.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(copy)], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(copy), "remote", "add", "origin", "https://example.com/o/shop.git"],
                   check=True, capture_output=True)
    assert launch._repo_name(copy) == "shop"
    assert _go(copy, FakeOrca(), [], job_id="n1", job_dir=tmp_path / "jobs")["repo"] == "shop"


def test_job_dir_from_the_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("CREW_CHIEF_JOB_DIR", str(tmp_path / "acc-jobs"))
    assert launch.runs_dir() == tmp_path / "acc-jobs"
    _go(tmp_path, FakeOrca(), [], job_id="d1")
    assert "export CREW_CHIEF_JOB_DIR=" in (tmp_path / "jobs" / "d1.run.sh").read_text(encoding="utf-8")


def test_engineer_launched_from_a_crew_chief_records_its_parent(tmp_path, monkeypatch):
    # 22/11: wait-children finds a crew chief's engineers by this field
    monkeypatch.setenv("CREW_CHIEF_JOB_ID", "chefe-1")
    run = _go(tmp_path, FakeOrca(ready=False), [], mode="direct", job_id="eng-1")
    meta = json.loads((tmp_path / "jobs" / "eng-1.meta.json").read_text(encoding="utf-8"))
    assert meta["parent"] == "chefe-1" and run["parent"] == "chefe-1"
    monkeypatch.delenv("CREW_CHIEF_JOB_ID")
    _go(tmp_path, FakeOrca(ready=False), [], mode="direct", job_id="solto")
    assert "parent" not in json.loads((tmp_path / "jobs" / "solto.meta.json").read_text(encoding="utf-8"))


def test_crew_script_waits_for_its_engineers_before_each_resume(tmp_path):
    _go(tmp_path, FakeOrca(ready=False), [], job_id="chefe-2")
    script = (tmp_path / "jobs" / "chefe-2.run.sh").read_text(encoding="utf-8")
    assert script.index("verify_chief\n") < script.index("timeout 4h opencode")
    assert script.index("wait-children chefe-2") < script.index("retomada $n de")
    assert script.index("retomada $n de") < script.rindex("verify_chief") < script.rindex("timeout 4h opencode")


def test_wait_children_returns_when_no_engineer_works(tmp_path, monkeypatch):
    import os
    from crew_chief.cli import main
    jobs = tmp_path / "jobs"; jobs.mkdir()
    for rid, done in (("eng-a", True), ("eng-b", False)):
        (jobs / f"{rid}.meta.json").write_text(json.dumps({"id": rid, "parent": "chefe-3"}), encoding="utf-8")
        (jobs / f"{rid}.pid").write_text(str(os.getpid()), encoding="utf-8")
        if done:
            (jobs / f"{rid}.rc").write_text("0", encoding="utf-8")
    assert main(["wait-children", "chefe-3", "--job-dir", str(jobs), "--max", "1", "--every", "0.1"]) == 1  # eng-b vivo
    (jobs / "eng-b.rc").write_text("1", encoding="utf-8")
    assert main(["wait-children", "chefe-3", "--job-dir", str(jobs), "--max", "1", "--every", "0.1"]) == 0
    assert main(["wait-children", "outro", "--job-dir", str(jobs)]) == 0  # sem filhos


def test_wait_children_ignores_a_run_that_never_started(tmp_path):
    # review of 0.17.6: an Orca tab that never ran its command stays "starting" forever
    from datetime import datetime, timedelta, timezone
    from crew_chief.cli import main
    jobs = tmp_path / "jobs"; jobs.mkdir()
    velho = (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat()
    (jobs / "eng-x.meta.json").write_text(json.dumps({"id": "eng-x", "parent": "chefe-4", "start": velho}),
                                          encoding="utf-8")
    assert main(["wait-children", "chefe-4", "--job-dir", str(jobs), "--max", "1", "--every", "0.1"]) == 0


def test_crew_script_gives_up_waiting_once_and_records_a_failed_cd(tmp_path):
    _go(tmp_path, FakeOrca(ready=False), [], job_id="chefe-5")
    script = (tmp_path / "jobs" / "chefe-5.run.sh").read_text(encoding="utf-8")
    assert '[ -n "$desistiu" ]' in script and "desistiu=1" in script and "--job-dir" in script
    assert "|| { echo 1 >" in script


def test_no_weak_decision_during_outage(tmp_path, monkeypatch, capsys):
    from crew_chief import chief

    policy = tmp_path / "chief.toml"
    policy.write_text('combo="team"\nmodels=["strong"]\nprobe=' + json.dumps([sys.executable]))
    state = tmp_path / "run.retry.json"
    routes = [{"model": "weak", "cost": "included", "fallback": False},
              {"model": "strong", "cost": "free", "fallback": False},
              {"model": "strong", "cost": "included", "fallback": True}]
    delays = []

    def probe(args, **kwargs):
        assert args[-2:] == ["team", "codex"]
        return subprocess.CompletedProcess(args, 0, json.dumps(routes))

    def retry(delay):
        assert json.loads(state.read_text())["retry_at"] > chief.time.time()
        delays.append(delay)
        assert len(delays) <= 2
        if len(delays) == 2:
            routes.append({"model": "strong", "cost": "included", "fallback": False})

    monkeypatch.setattr(chief.subprocess, "run", probe)
    monkeypatch.setattr(chief.time, "sleep", retry)
    assert chief.wait(policy, state, "codex", "") == "strong"
    assert delays == [60, 120] and not state.exists()
    assert capsys.readouterr().err.count("no verified chief") == 1
    assert chief.available(policy, "codex", "weak") is None
