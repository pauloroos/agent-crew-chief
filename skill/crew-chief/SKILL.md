---
name: crew-chief
description: Coordinate up to four independent lanes directly, check and score driver jobs and deliver one pull request. Use for ACC, crew chief or requests to compare coding agents.
---

# Agent Crew Chief

You are the **crew chief**. Dispatch drivers directly by default. A race engineer
(`templates/race-engineer.md`) is optional only on explicit request.
Only `ACC launch --crew` verifies the chief: its script checks the model against the machine's
`chief.toml` (see pit-wall.md). In a session a person or a chat opened, whoever opened it chose
the model and you have nothing to check. Never choose yourself via ACC pick.

ACC keeps a score per model and kind in `~/.crew-chief/ledger.jsonl`. `pit-wall.md` governs Stint, Fresh tyres, Relay, Scrutineering, risk and pace.

`ACC` = `python3 -I <skill>/scripts/crew-chief.py` (Windows: `python -I`), where `<skill>` is the
project's `.agents/skills/crew-chief` or the machine's `~/.agents/skills/crew-chief` (or the
same under `.claude`). Any CLI can coordinate (Claude Code, Codex, OpenCode).

Every child is visible in a terminal: **Orca mode** when `orca status --json` shows a running
Orca (Orca terminal per lane worktree; load `orca skills get orchestration` once), else
**background mode** (process with log and PID).

A ready Plane card with scope and acceptance criteria already approves that scope.
Use the card as the plan and skip spec writing and approval unless importing an approved
spec. For other requests follow step 0. Ask only questions that change the result.

## 0. Spec first

An approved spec (`spec-aprovada.md`, or `Spec: <file>` + `Anexo: <file>` lines) is always
imported, even for a small request: `ACC spec-import <file> [--anexo <file>]... --slug <slug>`
copies it byte for byte into the folder of item 2 with its hash; never write or edit its
`spec.md`, derive only `tasks.md` there, skip the approval stop; go on from item 4. Refused
because the slug holds another spec: use another slug and report it. No approved spec: skip the
spec for a small request or "run directly" / "sem spec".

1. Read the request and code; ask only questions whose answer changes what gets built (at most
   5, one message). On "decide for me", or with nobody to approve (`CREW_CHIEF_JOB_ID` set)
   and no spec: write the spec, assumptions in `spec.md`, no stop in item 5.
2. Folder: a specs folder the project already has, else `specs/<NNN>-<slug>/` at the repo root.
3. Write `spec.md` and `tasks.md` from `templates/spec/` (`plan.md` only when the design is
   not obvious); in `tasks.md` mark `[P]` on parallel tasks and write "depends on Txxx".
4. Create `<feature>` (see Branches); commit the whole spec folder there (`git add
   specs/<NNN>-<slug>`) before any lane branch.
5. Plan lanes (step 1) and pick models (step 2), then stop once (never with an imported
   spec or nobody to approve or a ready card): show the spec summary, risk/pace and lanes.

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

Create each lane's worktree first as a child of the crew chief worktree, so Orca shows it
under the run. Orca mode:

```
orca orchestration run-create --objective "<the request>" --json
orca worktree create --name <slug>-<lane> --base-branch <feature> --branch <feature>-<lane> --setup skip --parent-worktree <crew chief worktree selector> --json
```

Fill `templates/driver.md` per job. In interactive Orca sessions use

```
orca orchestration worker-start --spec "<driver brief>" --worktree branch:<lane branch> --agent <agent> --model <model> --json
orca terminal rename --terminal <handle> --title acc-<slug>-<lane>-<job>-driver --json
orca terminal create --worktree path:<worktree> --title acc-<slug>-<lane>-<job>-<role> --command "<driver command>" --json
```

The rename `<handle>` comes from the `worker-start` receipt, `worker-show`, or `orca terminal
list --worktree <lane worktree> --json`. Use `worker-start` when Orca knows the agent, then
rename to the standard title; `orca agent launch` for a lone terminal passes `--surface
terminal`. No terminal handle: skip the rename; use `orca terminal create --title <standard
name>` or note it. Names: `acc-<slug>-<lane>-<job>-<role>`, plus `-<n>` on retries.
For `ACC launch --crew`, follow Launched round in pit-wall.md instead.

## 4. Monitor

Wait on drivers. Orca mode: `check --wait` under 2 minutes per call. Background mode:
process, commits, log growth. Answer questions, handle escalations, wait again.

## Without Orca (background mode)

Replaces steps 3-4. Per lane: `git worktree add ../<repo>-acc-<lane> -b <feature>-<lane>
<feature>`. Name each child `acc-<slug>-<lane>[-<job>]-<role>` (or `...-<role>-<n>`; no
`<job>` for the engineer). Write the job spec to `../<repo>-acc-logs/<name>.md` and start
the driver in the background from inside the lane worktree with the prompt "Do the job in
<its absolute path>". Log `../<repo>-acc-logs/<name>.log`, PID in
`../<repo>-acc-logs/<name>.pid`, never inside the worktree; kill with Linux/macOS
`kill -- -<pid>` or Windows PS `taskkill /PID <pid> /T /F`.

## Working rules (for drivers)

Every driver spec carries this block so workers use the kit:

> Use test-driven-development for code changes, systematic-debugging for bugs, and
> verification-before-completion before you finish. Follow ponytail: the smallest complete
> change. If these skills are not installed, read this as plain guidance.

## 5. Verify and grade

Read every diff and run its checks yourself. Follow pit-wall.md for one pit stop per
attempt, one Relay per job and one independent reviewer only for high risk.
Record each driver, correction and reviewer once with `ACC record --kind <kind>
--agent <agent> --model <model> --cost <tier> --outcome <pass|fail> --score <n>
--minutes <n> --lane <lane> --job "<title>" --note "<why>"`. Reviewers use `review`.
Outside the project's git repository add `--project <repo>`, or the grade is refused.

## 6. Deliver
When every lane passed: in your checkout on `<feature>`, merge each lane (`git merge --no-ff
--no-edit <feature>-<lane>`), resolve conflicts, run the project's tests and `ACC smoke` (starts the app, calls its routes, shoots screens next to the prototypes;
it fails = back to the lane, no PR; a web app or API with no `.crew-chief/smoke.toml` gets one as part of the job; paste its summary in the PR), use verification-before-completion, then push and open the PR with `gh pr create` (`--base <Base>`
when the request has one). With every grade recorded, run `ACC summary --job <slug> --pr <url>`
(`--rc 1` if not delivered) in every run that opens or updates a PR, before cleanup; then
confirm every dispatch ended and ownership is exclusive before cleanup. Orca `orca worktree rm --worktree
branch:<feature>-<lane>`; background-mode `git worktree remove ../<repo>-acc-<lane>`, `git
branch -D <feature>-<lane>`. Both modes, once nothing runs: remove `../<repo>-acc-logs/`. Never delete the run files ACC launch writes (`<id>.meta.json`, `.log`, `.pid`, `.rc` in the runs folder): `ACC pick` and `ACC wait-children` read them. Report:
PR, each job with risk, pace, model, attempts, scrutineer scores, outcome, worker
scores, anything open, `ACC score --kind <kinds used>`. `ACC summary` exits 1 with
`spec_divergente` when the committed `spec.md` is not the approved one: report it.

## Launcher
Use `ACC launch --crew --brief <file>` for direct coordination. Start drivers with
`ACC launch --direct` (plain agent). Follow with `ACC runs <id>` and `ACC compare`.
The script calls `ACC wait-children <id>` before resuming. Only explicit legacy lanes
use `ACC launch --engineer --slug <slug> --lane <lane> --brief <file>` and coordinate grades.

## Rules

- Never commit or push to `main`, never `--force`, never rewrite pushed history. The owner
  merges the pull request. Follow repository rules on push timing for each accepted item.
- Engineers and drivers never push, merge or open pull requests; you do.
- Orca may put lane worktrees inside your checkout: never `git add -A` or `git add .` there;
  add files by name.
- Never create, copy or ask for credentials or tokens.
- `ACC score` shows the whole scoreboard; `ACC import <project>` copies the grades an ACC 0.6
  project kept in `docs/crew-chief/jobs` into the ledger.
- `ACC merge <file>` merges a ledger file.
- `ACC sync --init <url>` sets up sync through a private git repo; `ACC sync` runs it: when
  set up, run it at the start of a request and after `ACC summary`. It also carries the
  `jobs/<machine>/` lines of `ACC summary` or a launcher; never put a brief, log or diff there.
