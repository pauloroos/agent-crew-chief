---
name: crew-chief
description: Coordinate up to four independent lanes directly, check and score driver jobs and deliver one pull request. Use for ACC, crew chief, the model scoreboard or requests to compare coding agents.
---

# Agent Crew Chief

You are the **crew chief**. Dispatch drivers directly by default. A race engineer
(`templates/race-engineer.md`) is optional only on explicit request.
Only `ACC launch --crew` verifies the chief, and its script does it (`chief.toml`). In a
session a person or a chat opened, whoever opened it chose the model and you have nothing to
check. Never choose yourself via ACC pick.

ACC keeps a score per model and kind in `~/.crew-chief/ledger.jsonl`. `pit-wall.md` governs Stint, Fresh tyres, Relay, Scrutineering, risk and pace.

`ACC` = `python3 -I <skill>/scripts/crew-chief.py` (Windows: `python -I`), where `<skill>` is the
project's `.agents/skills/crew-chief` or the machine's `~/.agents/skills/crew-chief` (or the
same under `.claude`). Any CLI can coordinate (Claude Code, Codex, OpenCode).

A ready Plane card with scope and acceptance criteria already approves that scope: use it as
the plan, with no spec and no approval stop. A small request, or one that says "run directly" /
"sem spec", needs neither. Only an approved spec is always imported, even then. Ask only
questions that change the result.

## 0. Open the file that applies

- `spec-first.md`: the request brings an approved spec (`spec-aprovada.md`, or `Spec: <file>` +
  `Anexo: <file>` lines), however small; or it is not small and has no ready Plane card.
- `without-orca.md`: `orca status --json` shows no running Orca, or the request says "without
  Orca", "sem Orca" or "background mode". It replaces steps 3-4 and the worktree removal of
  step 6. Otherwise you are in **Orca mode**: load `orca skills get orchestration` once.
- `launcher.md`: `CREW_CHIEF_JOB_ID` is set (a launcher started you: only starting and waiting
  for the driver change, see Launched round there), or the request names `ACC launch`,
  `ACC runs`, `ACC compare` or a race engineer.

## 1. Plan lanes

Read the request and the code it touches. Set each job's **risk** (`low`/`normal`/`high`) and
read the **pace** from the request (default `race`); see `pit-wall.md`. Split work into
**jobs**: one reviewable change each, with a kind (`code`, `tests`, `refactor`, `design`,
`docs`, `research`, `diagnosis`, `data`, `review`) and a check that proves it done.

Use at most 4 independent lanes. Serialize same-file changes, shared contracts,
shared migrations and dependencies, even across files or cards. For specs, only independent
`[P]` tasks may overlap. Keep the dispatch, worktree, base and attempts per lane.

Branches: `<feature>` = `acc/<slug>` from base, lane branches `<feature>-<lane>`. With
`Branch: <name>` and `Base: <branch>`: `<feature>` = `<name>` from `origin/<Base>` (`git fetch`
first, never the current branch); lanes stay local (never pushed), the PR goes to `Base`. No
spec: brief plan, go on.

## 2. Pick models

Run `ACC models` then `ACC pick --kind <kind> --max-cost <cap> --json`. Only absent
files allow scoreboard fallback. No candidate means no dispatch. Apply pit-wall.md
risk and pace filters and repeat `--exclude <agent:model>` for every failed model.

## 3. Dispatch drivers directly

Fill `templates/driver.md` per job, in a file outside the worktrees. Before you dispatch, check
in the code every fact the brief states (a file, a field, a rule, the shape of the real data)
and write in it what you are assuming. Orca mode, per lane:

```
orca worktree create --name <slug>-<lane> --base-branch <feature> --branch <feature>-<lane> --setup skip --json
orca orchestration worker-start --spec-file <brief file> --worktree <lane worktree> --agent <agent> --model <model> --json
```

If you run in a worktree of this project, add `--parent-worktree active` to `worktree create`, so
Orca shows the lane under yours; anywhere else add `--repo <repo> --no-parent`, with `<repo>` as
`id:` or `path:` from `orca repo list`. `<lane worktree>` is `id:<worktree id>` or `path:<path>`
from the `worktree create` receipt. Agents Orca does not know, names and tab
titles: Orca mode in pit-wall.md. Lane on another machine: Paired server there.

## 4. Monitor

Wait on drivers. Orca mode: `check --wait` under 2 minutes per call. Background mode:
process, commits, log growth. Answer questions, handle escalations, wait again.

## Working rules (for drivers)

Every driver spec carries this block so workers use the kit:

> Use test-driven-development for code changes, systematic-debugging for bugs, and
> verification-before-completion before you finish. Follow ponytail: the smallest complete
> change. If these skills are not installed, read this as plain guidance.

## 5. Verify and grade

Read every diff and run its checks yourself. Follow pit-wall.md for one pit stop per
attempt, one Relay per job and one independent reviewer only for high risk.
Record each driver and reviewer once, when you accept the job or give up on it. `--returns` is
how many times you sent the job back after the driver said it was done (0 = never; what you
fixed yourself does not count) and `--cause` is what was wrong, from the list in
`ACC record --help`. The command: `ACC record --kind <kind> --agent <agent> --model <model>
--cost <tier> --outcome <pass|fail> --score <n> --returns <n> --cause <a,b> --minutes <n>
--lane <lane> --job "<title>" --note "<why>"`. Reviewers use `review`.
Outside the project's git repository add `--project <repo>`, or the grade is refused.

## 6. Deliver
When every lane passed: in your checkout on `<feature>`, merge each lane (`git merge --no-ff
--no-edit <feature>-<lane>`), resolve conflicts, run the project's tests and `ACC smoke` (starts the app, calls its routes, shoots screens next to the prototypes;
it fails = back to the lane, no PR; a web app or API with no `.crew-chief/smoke.toml` gets one as part of the job; paste its summary in the PR), use verification-before-completion, then push and open the PR with `gh pr create` (`--base <Base>`
when the request has one). Only when `CREW_CHIEF_JOB_ID` is set (a launched run) or
`../<repo>-acc-logs/` exists, run `ACC summary --job <slug> --pr <url>` (`--rc 1` if not
delivered) after the last grade and before cleanup: otherwise it has no times or models to write.
Then confirm every dispatch ended and ownership is exclusive before cleanup. Orca `orca worktree rm --worktree
branch:<feature>-<lane> --delete-branch` (it keeps a branch that was not merged). Once nothing runs, remove `../<repo>-acc-logs/`. Report:
PR, each job with risk, pace, model, attempts, scrutineer scores, outcome, worker
scores, anything open, `ACC score --kind <kinds used>`; end it with the last line of `ACC board`,
which also writes the page `~/.crew-chief/board.html`, or updates it.

## Rules

- Never commit or push to `main`, never `--force`, never rewrite pushed history. The owner
  merges the pull request. Follow repository rules on push timing for each accepted item.
- Engineers and drivers never push, merge or open pull requests; you do.
- Orca may put lane worktrees inside your checkout: never `git add -A` or `git add .` there;
  add files by name.
- Never create, copy or ask for credentials or tokens.
- `ACC score` shows the whole scoreboard; `ACC import <project>` copies the grades an ACC 0.6
  project kept in `docs/crew-chief/jobs` into the ledger.
- Asked how the models or the work are doing, run `ACC board` and answer with its last line and
  the path of the page. `--open` only on the person's own computer; never `--serve` from an agent:
  it does not end.
- `ACC merge <file>` merges a ledger file.
- `ACC sync --init <url>` sets up sync through a private git repo; `ACC sync` runs it: when
  set up, run it at the start of a request and at the end, after the last grade and any `ACC summary`. It also carries the
  `jobs/<machine>/` lines of `ACC summary` or a launcher; never put a brief, log or diff there.
