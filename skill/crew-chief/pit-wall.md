# The Pit Wall method

The crew chief runs each lane directly unless an engineer was explicitly requested.

## Chief verification

For `ACC launch --crew` only. The launcher's script does all of it, at start and
at every resume; the chief has no step to follow. It asks the probe configured in
the machine owner's `chief.toml` for the named combo and agent, then pins a
verified non-free ID from the owner's list, without fallback. If verification
fails it keeps the brief and session, writes the next retry time
(`<id>.retry.json`), alerts once and retries after 60 seconds, doubling to 15
minutes. It never sends the request to a default model or an opaque combo.

## Stint

One driver does one job in its lane worktree; that run is a **Stint**. Before
it, record `<start>` (see Fresh tyres) and write the job spec. A job spec is
self-contained and names:

- **Target** - the files or area in scope; with a spec, its folder and task ids.
- **Change** - the result to produce.
- **Constraints** - what must not change; no secrets, `.env` or private data.
- **Acceptance** - the check that must pass.
- **Working rules** - the block from SKILL.md, word for word.
- **Finish** - commit the work on the current branch with a clear message; do
  not push, merge or open a pull request; never run `git config`; send
  `worker_done` (without Orca: exit). When commits need a set author, start the
  driver with `GIT_AUTHOR_NAME`, `GIT_AUTHOR_EMAIL`, `GIT_COMMITTER_NAME` and
  `GIT_COMMITTER_EMAIL` in its environment: some CLIs refuse `git -c ...`.
- When the job changes the CLI and docs are another lane's job, say in the
  spec which docs tests may fail until the lanes merge.

When the driver is done (Orca: `worker_done`; without Orca: its background
process ended):

1. Read its commits (`git -C <worktree> log -p <start>..HEAD`) and run the
   job's check yourself. Do not trust the driver's summary; the exit code
   does not decide the outcome, the commits and the check do.
2. Score it 0-100: 90+ done and clean; 70-89 done with small fixes; 40-69
   partly done or needed real fixes; below 40 wrong, broken or nothing, never
   a pass (`ACC record` refuses it). Score what it delivered, even when you fix
   it afterwards.
3. Record it, always, pass or fail (`ACC record`, see the brief).
4. Pass (and Scrutineering passed, when it applies): the lane's next job
   starts in the same worktree. Fail: Relay.

## Fresh tyres

Record the clean starting SHA, branch, worktree path and dispatch before work.
Before discarding a failed attempt verify the dispatch is terminal with worker-show
(or confirm the entire process tree exited), the branch and base still match,
and the worktree belongs exclusively to that driver. Inspect status and untracked
files for unrelated work. Silence, a timeout or a stop request proves nothing.
If uncertain preserve the tree and use a separate branch/worktree from the saved
base after resolving the old dispatch. Only after all checks pass may you run

```text
git -C <worktree> rev-parse HEAD   # record as <start> before the first attempt
git -C <worktree> reset --hard <start>
git -C <worktree> clean -fd
```

The next driver never inherits a failed attempt's edits or untracked files.

## Relay

Allow at most one Relay per job. Repeat `ACC pick --kind <kind> --json --max-cost <cap>`
with the original ceiling and one `--exclude <agent:model>` per failed model across
all efforts. Exclude aliases of the same effective model. No candidate or second
failure ends the lane until the chief diagnoses and fixes it or reports the blocker.
Use Fresh tyres for a failed approach. Never automatically escalate cost.

For usable work with a confirmed gap allow one pit stop per attempt. Send the
finding to the same model in a new session on top of its work, without resetting.
Record a separate grade ("pit stop 1"), inspect the diff and repeat the check.

## Scrutineering

Only high risk requires one independent strong read-only reviewer from another
model family. Use `ACC pick --kind review --json --max-cost <cap> --exclude <driver>`.
Exclude same or unknown families and ineligible models, repeating as needed.
If unavailable, keep review pending and retry an eligible reviewer before acceptance.

Fill `templates/scrutineer.md` for `<start>..HEAD`. Store the returned worker_done
findings and final VERDICT in `../<repo>-acc-logs/<name>.md`. For an unsupervised
review use `<name>-prompt.md` there and require the same output file. Verify findings
yourself, fix confirmed issues and have the reviewer check changed risky paths.
Grade as `review` for confirmed findings, misses and false alarms. Check docs against
code, CLI help and translations yourself.

## Starting and watching drivers

A driver runs in the lane worktree on the lane branch. Its prompt is the job
spec, written to a file first: long text on a command line breaks on quotes.
The standard name is `acc-<slug>-<lane>-<job>-<role>` for the first attempt and
`acc-<slug>-<lane>-<job>-<role>-<n>` for the n-th, where `<slug>` comes from
the feature branch (`acc/<slug>`, or the description of the requested `Branch:`), `<job>` is a short slug of the job title, and
`<role>` is `driver` or `scrutineer`. Use it for the brief, the log and the
findings file. Without Orca it is required: the files are found by it.

### Launched round

In a one-shot run the chief (or optional engineer) starts each driver and reviewer with
`ACC launch --direct --agent <agent> --model <model> --title <standard name> --brief <file>` inside the
lane worktree, and waits for it with `ACC runs <id>` in short checks (the state
`finished` or `failed` ends the wait). In a launched
round only, do not start an OpenCode worker of Orca for a driver: it stays at
"Ask anything" without receiving the brief (lab, 17/11). In a chief session you
opened yourself `worker-start --agent opencode` works.
Wait for delivery and ACC summary before ending the chief turn.

### Orca mode

SKILL.md step 3 has the commands. Orca creates the Run on the first `worker-start`
with a brief, so `orca orchestration run-create` is only for naming it yourself.
`--spec "<text>"` instead of `--spec-file` is for a brief of a line or two;
`--effort <level>` goes with `--model`. When Orca does not know the agent, use
`orca agent launch --surface terminal`, or `orca terminal create --worktree
path:<worktree> --title <standard name> --command "<driver command>" --json`.

Titling the tab with the standard name is optional: `orca terminal rename
--terminal <handle> --title <standard name> --json`, with the handle from the
`worker-start` receipt, `worker-show` or `orca terminal list --worktree <selector>
--json`. A worker with no terminal handle has nothing to rename; follow it with
`worker-read`.

```text
orca orchestration check --wait --types "worker_done,escalation,question" --timeout-ms 100000 --json
```

Keep each wait under 2 minutes: CLIs
kill longer commands. An empty result only means wait again. Answer questions,
handle every worker_done (check acknowledges automatically), then release the worker.
Inspect `worker-read --dispatch <id> --source auto` for missing activity. Resolve
ambiguous requests with request-show before retrying. Never duplicate a live worker.

### Paired server

A lane can run on another machine whose Orca is paired with this one (`orca
environment list` shows them). Create its worktree there, by adding
`--environment <server>` and a `--repo <selector>` of that server to `orca worktree
create`, and start the driver from here with `worker-start --on <server>
--worktree <selector>`, the exact `id:` or `path:` of that worktree. `current`
does not work with `--on`. The Run stays here: `check`, `worker-show` and
`worker-read` need no extra option.

That machine has its own clone. The base commit must exist there before the
worktree does, the job's check runs there, and the lane's commits must be in your
checkout before you merge. `orca worktree rm` also takes `--environment <server>`.

### Background mode

Without Orca, write the job spec to `../<repo>-acc-logs/<name>.md` and start
the driver in the background from inside the lane worktree with the prompt "Do
the job in <its absolute path>" (a spec on the command line breaks on Windows).
Log `../<repo>-acc-logs/<name>.log`, PID in `../<repo>-acc-logs/<name>.pid`,
never inside the worktree:

```text
claude -p "<prompt>" --model <model> --dangerously-skip-permissions   # refused as root
codex exec -C <worktree> -s workspace-write -m <model> "<prompt>" < /dev/null
opencode run --standalone --auto -m <model> "<prompt>"
# Linux/macOS: start (job control off, so $! is the driver), then kill its group
set +m; setsid nohup <cmd> > "<log>" 2>&1 & echo $! > "<pidfile>"
kill -- -<pid>
# Windows (PowerShell): start, then kill the whole tree
$p = Start-Process cmd -ArgumentList '/c <cmd>' -WorkingDirectory <worktree> -PassThru -WindowStyle Hidden -RedirectStandardOutput "<log>" -RedirectStandardError "<log>.err"; Set-Content "<pidfile>" $p.Id -Encoding ascii
taskkill /PID <pid> /T /F
```

**Monitor.** Each wait stays under 2 minutes (a harness that blocks long sleeps
takes a background wait that ends when the driver exits). The progress signals
work in both modes: Orca `orca orchestration worker-read --dispatch <id>
--source auto --json`; background growth of the log and its `.err`, where
opencode writes its progress (`claude -p` prints only at the end). In every
mode also watch new commits (`git -C <worktree> log --oneline <start>..`) and
changed files (`git -C <worktree> status --porcelain`, newest mtime). Process
gone means verify termination and review the work. Investigate inactivity before
stopping anything. A background driver cannot ask questions. Keep specs self-contained.

## Risk

Set per job in the plan. Shown at the approval stop and in the report.

| Level | Examples |
| --- | --- |
| `low` | docs, typos, comments, pure refactor with tests |
| `normal` | features, bug fixes, new tests |
| `high` | authentication, authorization, money, data, migrations, concurrency, secrets and trust boundaries |

## Pace

Use `free` for eco and `included` for race (default) or push unless explicitly
authorized otherwise. Respect the stricter environment and request ceiling.
Free drivers require low risk, authorization and an objective test. Exclude
ineligible candidates before dispatch. High risk requires a strong driver.
Pace never adds reviewers.
