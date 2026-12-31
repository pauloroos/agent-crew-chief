"""Checks that the docs keep up with the CLI: commands, size, version, changelog."""

from __future__ import annotations

from pathlib import Path

from crew_chief import __version__, ledger
from crew_chief.cli import _parser

ROOT = Path(__file__).resolve().parents[1]
SKILL_MD = ROOT / "skill" / "crew-chief" / "SKILL.md"
README = ROOT / "README.md"
README_PT = ROOT / "README.pt-BR.md"
CHANGELOG = ROOT / "CHANGELOG.md"
SPEC_FIRST, WITHOUT_ORCA, LAUNCHER = (SKILL_MD.parent / f"{n}.md" for n in ("spec-first", "without-orca", "launcher"))
TUTORIALS = (ROOT / "docs" / "tutorial.md", ROOT / "docs" / "tutorial.pt-BR.md")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_skill_md_stays_short():
    assert len(_read(SKILL_MD).splitlines()) <= 180


def test_the_skill_says_who_verifies_the_chief_and_how_to_run_acc():
    skill = " ".join(_read(SKILL_MD).split())
    # only the launcher's script can check the chief's model; a chat cannot check itself
    assert "Only `ACC launch --crew` verifies the chief" in skill and "chief.toml" in skill
    assert "Before any decision at start or resume" not in skill
    # many Linux machines have no `python`, and the skill is often installed for the whole machine
    for phrase in ("`python3 -I", "Windows: `python -I`", "`.agents/skills/crew-chief`", "`~/.agents/skills/crew-chief`",
                   "`.claude`"):
        assert phrase in skill, phrase


def test_skill_covers_spec_kit_skills_and_plain_mode():
    for path, phrases in (
        (SPEC_FIRST, ("specs/", "tasks.md")),
        (SKILL_MD, ("test-driven-development", "systematic-debugging", "verification-before-completion", "ponytail")),
        (WITHOUT_ORCA, ("git worktree add", "taskkill", "kill --")),
    ):
        for phrase in phrases:
            assert phrase in _read(path), (path.name, phrase)
    for name in ("spec", "plan", "tasks"):
        assert (SKILL_MD.parent / "templates" / "spec" / f"{name}.md").is_file(), name


def test_skill_md_says_when_to_open_each_file_that_left_it():
    """A chief that follows the skill must see, in SKILL.md itself, the sign that sends it to the file."""
    lines = " ".join(_read(SKILL_MD).split()).split(" - ")
    for path, signs in (
        (SPEC_FIRST, ("`spec-aprovada.md`", "`Spec: <file>`", "`Anexo: <file>`", "no ready Plane card")),
        (WITHOUT_ORCA, ("`orca status --json`", "without Orca", "sem Orca", "background mode")),
        (LAUNCHER, ("`CREW_CHIEF_JOB_ID`", "`ACC launch`", "`ACC runs`", "race engineer")),
    ):
        assert path.is_file(), path.name
        (line,) = [text for text in lines if text.startswith(f"`{path.name}`")]
        for sign in signs:
            assert sign in line, (path.name, sign)


def test_version_is_current_and_changelog_has_its_section():
    assert __version__ == "0.20.0"
    text = _read(CHANGELOG)
    current_section = text.split(f"## [{__version__}]", 1)[1].split("\n## [", 1)[0]
    assert current_section.strip()


def test_branch_and_base_from_the_request_replace_the_acc_branch():
    skill = " ".join(_read(SKILL_MD).split())  # line breaks do not matter
    for phrase in ("`Branch: <name>`", "`Base: <branch>`", "never pushed", "`origin/<Base>` (`git fetch` first", "`<feature>-<lane>`"):
        assert phrase in skill, phrase
    # acc/<slug> is only the default, named once, in the Branches paragraph
    assert skill.count("acc/<slug>") == 1
    assert "Branch:" in _read(SKILL_MD.parent / "pit-wall.md")


def test_readmes_and_tutorials_pin_the_current_release():
    for path in (README, README_PT, *TUTORIALS):
        assert f"v{__version__}" in _read(path), path.name


def test_the_engineer_of_a_launched_round_starts_its_drivers_with_acc_launch():
    """A one-shot engineer must not leave its drivers as Orca workers: they never get the brief."""
    template = _read(SKILL_MD.parent / "templates" / "race-engineer.md")
    for phrase in ("ACC launch --direct", "--title", "ACC runs <id>", "lane worktree",
                   "end your turn", "lane report", "Ask anything"):
        assert phrase in template, phrase
    for path, phrases in ((LAUNCHER, ("ACC launch --direct", "ACC runs <id>")),
                          (SKILL_MD.parent / "pit-wall.md", ("ends the lane",))):
        for phrase in phrases:
            assert phrase in _read(path), (path.name, phrase)


def test_the_command_list_of_each_readme_has_every_subcommand():
    """The skill no longer lists them all, so the README does: in its list, not just somewhere in the text."""
    commands = set(_parser()._subparsers._group_actions[0].choices)
    for path in (README, README_PT):
        listed = _read(path).split("```text\nACC models", 1)[1].split("```", 1)[0]
        names = {"models"} | {line.split()[1] for line in listed.splitlines() if line.startswith("ACC ")}
        assert names == commands, path.name


def test_tutorials_use_the_example_project():
    for path in TUTORIALS:
        assert "examples/hello-crew" in _read(path), path.name
    assert (ROOT / "examples" / "hello-crew" / "src" / "hello_crew" / "greet.py").is_file()


def test_pit_wall_method_is_documented():
    skill_text = _read(SKILL_MD)
    readme_text = _read(README)
    readme_pt_text = _read(README_PT)
    pit_wall = SKILL_MD.parent / "pit-wall.md"
    scrutineer = SKILL_MD.parent / "templates" / "scrutineer.md"
    assert pit_wall.is_file(), "pit-wall.md missing"
    assert scrutineer.is_file(), "templates/scrutineer.md missing"
    pw_text = _read(pit_wall)
    sc_text = _read(scrutineer)
    for term in ("Stint", "Relay", "Scrutineering", "pace", "pit-wall.md"):
        assert term in skill_text, f"SKILL.md missing {term}"
    for term in ("Stint", "Relay", "Scrutineering", "pace", "Pit Wall"):
        assert term in readme_text, f"README.md missing {term}"
        assert term in readme_pt_text, f"README.pt-BR.md missing {term}"
    assert "reset --hard" in pw_text, "pit-wall.md missing reset --hard"
    assert "clean -fd" in pw_text, "pit-wall.md missing clean -fd"
    assert "VERDICT" in sc_text, "scrutineer.md missing VERDICT"


def test_race_engineer_template_and_team_docs():
    skill_text = _read(SKILL_MD)
    readme_text = _read(README)
    readme_pt_text = _read(README_PT)
    race_engineer = SKILL_MD.parent / "templates" / "race-engineer.md"
    assert race_engineer.is_file(), "templates/race-engineer.md missing"
    assert "race engineer" in skill_text, "SKILL.md missing race engineer"
    assert "race engineer" in readme_text, "README.md missing race engineer"
    assert "engenheiro de corrida" in readme_pt_text, (
        "README.pt-BR.md missing engenheiro de corrida"
    )


def test_no_invisible_bom_characters_in_sources():
    """A literal U+FEFF in code is invisible in review; spell it as an escape."""
    offenders = [
        path.relative_to(ROOT).as_posix()
        for folder in (ROOT / "skill", ROOT / "tests")
        for path in folder.rglob("*.py")
        if chr(0xFEFF) in path.read_text(encoding="utf-8")
    ]
    assert offenders == []


def test_skill_regra_spec_aprovada():
    skill = " ".join(_read(SPEC_FIRST).split())
    for phrase in ("`spec-aprovada.md`", "`Spec: <file>`", "`ACC spec-import <file> [--anexo <file>]... --slug <slug>`",
                   "never write or edit its `spec.md`", "derive only `tasks.md`", "skip the approval stop",
                   "nobody to approve", "assumptions in `spec.md`", "`spec_divergente`",
                   "always imported, even for a small request", "`CREW_CHIEF_JOB_ID` set",
                   "`git add specs/<NNN>-<slug>`", "use another slug and report it",
                   "never with an imported spec or nobody to approve"):
        assert phrase in skill, phrase


def test_dispatch_in_orca_is_written_the_way_it_works():
    skill, wall = _read(SKILL_MD), " ".join(_read(SKILL_MD.parent / "pit-wall.md").split())
    step = skill.split("## 3. Dispatch", 1)[1].split("\n## 4.", 1)[0]
    assert "--spec-file" in step and "--no-parent" in step and "--parent-worktree active" in step
    assert "run-create" not in skill and "terminal rename" not in skill  # neither is a required step
    assert "creates the Run on the first `worker-start`" in wall
    # a lane on another paired server
    assert "### Paired server" in _read(SKILL_MD.parent / "pit-wall.md") and "Paired server" in step
    assert "`--environment <server>`" in wall and "worker-start --on <server>" in wall
    # the OpenCode warning is about launched runs only
    assert "In a chief session opened by a person or a chat, `worker-start --agent opencode` works" in " ".join(_read(LAUNCHER).split())


def test_every_way_to_start_a_driver_keeps_the_worktree_and_the_brief():
    """Launched round once replaced the whole of step 3, the only place that creates the lane worktree."""
    for path in (SKILL_MD, LAUNCHER):
        assert "only starting and waiting for the driver change" in " ".join(_read(path).split()), path.name
    step = _read(SKILL_MD).split("## 3. Dispatch", 1)[1].split("\n## 4.", 1)[0]
    for path, text in ((SKILL_MD, step), (WITHOUT_ORCA, _read(WITHOUT_ORCA))):
        assert "`templates/driver.md`" in text and "worktree" in text, path.name
    assert "as in step 3 of SKILL.md (without Orca, as in `without-orca.md`)" in " ".join(_read(LAUNCHER).split())


def test_a_lane_on_another_machine_has_no_parent_and_cleanup_deletes_the_branch():
    paired = _read(SKILL_MD.parent / "pit-wall.md").split("### Paired server", 1)[1].split("\n### ", 1)[0]
    assert "`--no-parent`" in paired
    assert "--delete-branch" in _read(SKILL_MD).split("## 6. Deliver", 1)[1]


def test_summary_only_runs_when_it_has_something_to_say():
    skill = " ".join(_read(SKILL_MD).split())
    assert "Only when `CREW_CHIEF_JOB_ID` is set (a launched run) or `../<repo>-acc-logs/` exists" in skill


def test_direct_driver_contract_and_safe_relay():
    skill = _read(SKILL_MD)
    wall = " ".join(_read(SKILL_MD.parent / "pit-wall.md").split())
    assert "Dispatch drivers directly by default" in skill
    assert "ready Plane card with scope and acceptance criteria" in skill
    assert "shared migrations and dependencies" in skill
    brief = _read(SKILL_MD.parent / "templates/driver.md")
    assert "worker_done" in brief and "base SHA" in brief
    reset = wall.index("reset --hard")
    for condition in ("dispatch is terminal", "belongs exclusively", "branch and base"):
        assert wall.index(condition) < reset
    assert "one Relay per job" in wall and "one pit stop per attempt" in wall


def _flat(path: Path) -> str:
    """The text with its line breaks and indentation as single spaces."""
    return " ".join(_read(path).split())


def _section(path: Path, heading: str) -> str:
    return " ".join(_read(path).split(f"\n{heading}", 1)[1].split("\n## ", 1)[0].split())


INTERVIEW = (
    "Read the request and the code, and look up every fact yourself: a file, a field, a rule, the shape of the "
    "real data. Ask the person only for decisions that change what gets built, in **rounds**: up to 5 questions "
    "per round, up to 3 rounds. A round holds only what can be answered now; a question that hangs on another "
    "answer waits for the next round. Give each question the answer you recommend and why, worded so that "
    '"yes" accepts it. Stop as soon as nothing still open would change the result; what you assumed goes in '
    '`spec.md`, under Assumptions. On "decide for me", or with nobody to approve (`CREW_CHIEF_JOB_ID` set) and '
    "no spec: ask nothing, write the assumptions in `spec.md`, no stop in item 5."
)


def test_the_interview_runs_in_rounds_and_keeps_its_assumptions():
    text = _flat(SPEC_FIRST)
    assert f"1. {INTERVIEW} 2. " in text
    assert "show the spec summary, the assumptions, risk/pace and lanes" in text
    assert "\n## Assumptions\n" in _read(SKILL_MD.parent / "templates" / "spec" / "spec.md")


def test_the_chief_checks_the_brief_and_writes_what_it_assumes():
    step = _section(SKILL_MD, "## 3. Dispatch")
    sentence = ("Before you dispatch, check in the code every fact the brief states (a file, a field, a rule, the "
                "shape of the real data) and write in it what you are assuming.")
    assert sentence in step.split("`templates/driver.md`", 1)[1]
    assert "Assumptions" in _read(SKILL_MD.parent / "templates" / "driver.md")
    stint = _read(SKILL_MD.parent / "pit-wall.md").split("\n## Stint", 1)[1].split("\n## ", 1)[0]
    assert "\n- **Assumptions**" in stint


def test_one_grade_per_job_with_returns_and_cause():
    step = _section(SKILL_MD, "## 5. Verify and grade")
    assert "--returns <n> --cause <a,b>" in step
    assert ("Record each driver and reviewer once, when you accept the job or give up on it. `--returns` is how "
            "many times you sent the job back after the driver said it was done (0 = never; what you fixed "
            "yourself does not count) and `--cause` is what was wrong, from the list in `ACC record --help`.") in step
    assert "correction and reviewer once" not in step
    wall = _flat(SKILL_MD.parent / "pit-wall.md")
    assert ("It is the same job: inspect the diff, repeat the check and only then record one grade, with "
            "`--returns 1 --cause <why>`.") in wall
    assert "Record a separate grade" not in wall and "pit stop 1" not in wall
    grades = _section(SKILL_MD.parent / "templates" / "race-engineer.md", "## Recording grades")
    command = grades.split("```", 2)[1]
    assert "--returns" in command and "--cause" in command


def test_the_skill_ends_the_report_with_the_board_and_answers_with_it():
    step = _section(SKILL_MD, "## 6. Deliver")
    assert "end it with the last line of `ACC board`" in step and "page" in step
    rules = _read(SKILL_MD).split("\n## Rules", 1)[1].split("\n- ")
    (rule,) = [" ".join(item.split()) for item in rules if "ACC board" in item]
    for phrase in ("`ACC board`", "last line", "--open", "--serve", "never"):
        assert phrase in rule, phrase
    description = _read(SKILL_MD).split("\ndescription: ", 1)[1].split("\n", 1)[0]
    assert description.endswith("Use for ACC, crew chief, the model scoreboard or requests to compare coding agents.")


def test_readmes_describe_the_board_the_new_options_and_the_causes():
    for path, count in ((README, "The fifteen commands"), (README_PT, "Os quinze comandos")):
        text = _read(path)
        for phrase in (count, "ACC board", "--demo", "--open", "--serve", "--returns", "--cause", "grilling",
                       "mattpocock/skills", "assets/board.png", *(f"`{cause}`" for cause in ledger.CAUSES)):
            assert phrase in text, (path.name, phrase)
        credit = [part for part in text.split("\n\n") if "mattpocock/skills" in part]
        assert any("grilling" in part and "MIT" in part for part in credit), path.name


def test_the_picture_of_the_board_is_a_small_png():
    picture = ROOT / "assets" / "board.png"
    assert picture.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert picture.stat().st_size <= 250 * 1024


def test_tutorials_show_the_board():
    for path in TUTORIALS:
        assert "ACC board" in _read(path), path.name
    assert "ACC board" in _read(CHANGELOG)
