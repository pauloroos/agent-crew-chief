<div align="center">

<img src="assets/logo.svg" alt="agent-crew-chief logo" width="128" height="128">

# agent-crew-chief

**One chief, independent drivers and a score for every job.**

Give your agent a request or a ready Plane card. It dispatches drivers directly in isolated worktrees with [Orca](https://github.com/stablyai/orca) or plain Git, checks each job and delivers one pull request.

[![CI](https://github.com/pauloroos/agent-crew-chief/actions/workflows/ci.yml/badge.svg)](https://github.com/pauloroos/agent-crew-chief/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/pauloroos/agent-crew-chief?color=f59e0b)](https://github.com/pauloroos/agent-crew-chief/releases/latest)
[![Python](https://img.shields.io/badge/python-3.11%2B-0f766e)](#install)
[![Dependencies](https://img.shields.io/badge/dependencies-none-0f766e)](#install)
[![License: MIT](https://img.shields.io/badge/license-MIT-1e1b4b)](LICENSE)

**English** · [Português](README.pt-BR.md)

</div>

---

## What ACC is

Two things, both installed into your project:

- **A skill** (`crew-chief`) for the coding agent you already use: Claude
  Code, Codex, OpenCode, Gemini CLI or Cursor. The agent you talk to becomes
  the crew chief; other agents, in their own worktrees, are the drivers.
- **A model scoreboard**, a small Python CLI with no dependencies. Every job
  gets a grade from 0 to 100, and the next pick uses those grades.

New here? Run the [tutorial](docs/tutorial.md) on a tiny example project
that ships with ACC.

## The Pit Wall method

The crew chief dispatches drivers directly. A race engineer is optional with
`ACC launch --engineer`. One card gets one integration branch and one pull request.

1. A ready Plane card with scope and acceptance criteria approves that scope.
   An approved spec goes through `ACC spec-import` unchanged with its SHA-256 in
   `approved.json`. Otherwise a substantial request gets a spec and one approval
   stop. The chief looks up the facts itself and asks you only what changes the result,
   in up to 3 rounds of up to 5 questions, each with the answer it recommends ("yes"
   accepts it). What it assumed is in `spec.md`, under Assumptions, and is shown at the
   stop. Unattended runs record assumptions and proceed.
2. Plan up to four independent lanes. Serialize shared files, changing contracts,
   shared migrations and dependencies, even across cards.
3. Pick with `ACC pick --kind code --json --max-cost included`. The pace sets the
   default ceiling (eco free, race and push included). Free drivers require an
   authorized low-risk job with an objective test. Paid work needs authorization.
   Exclude unsuitable models. The lower of the flag and `CREW_CHIEF_MAX_COST` wins.
   Only absent model files allow history alone. An empty list or no eligible
   candidate returns exit 1 and a JSON error with a null pick. Do not dispatch.
4. Each **Stint** runs in a lane worktree with `templates/driver.md`. The chief
   checks the facts of the brief before dispatch and writes in it what it assumes, then
   checks the diff, reruns the test and logs one grade per job with `ACC record`. A
   correction is the same job: it goes in `--returns` and `--cause`.
   Allow one pit stop per attempt on the existing work and one **Relay** per job
   at the same ceiling. Repeat `--exclude agent:model` for every failed model.
   Fresh tyres requires a stopped dispatch, verified base and exclusive worktree
   before reset or cleanup. Preserve uncertain work.
5. **Scrutineering** applies only to high risk (auth, money, data, concurrency).
   Use a strong driver and one strong read-only reviewer from another family.
   If unavailable, keep review pending. Verify findings and grade as `review`.
6. Integrate lanes, run the full tests and `ACC smoke`, push the feature branch
   per repository rules and open the PR for the owner.

### Authorize the chief

Before `ACC launch --crew` (default), put approved strong IDs in priority order in
`~/.crew-chief/chief.toml` (or `$CREW_CHIEF_HOME/chief.toml`). Example placeholders:

```toml
combo = "crew-chief"
models = ["provider/strong-a", "provider/strong-b"]
probe = ["/opt/team/check-route"]
```

Supply a trusted local executable. ACC appends the combo and agent to its arguments.
It must return a JSON array of currently available, authorized concrete routes, e.g.
`[{"model":"provider/strong-a","cost":"included","fallback":false}]`.
The provider must guarantee pinned routing without substitution. ACC accepts only
included, cheap or paid routes in the list. An explicit `--model` narrows it.
At startup and each resume ACC verifies the route and passes the concrete ID.
If verification fails, including missing configuration, the launcher keeps the
brief and session, logs one alert per outage and writes the next Unix retry time
to `<id>.retry.json`. It retries while running after 60 seconds, doubling up to
15 minutes. This is for `ACC launch --crew` only: when you open the crew chief
yourself, in a terminal or a chat, you chose its model and nothing is checked.

## Two modes

The crew chief chooses at the start of every run:

| | Orca mode | Background mode |
| --- | --- | --- |
| When | `orca status --json` shows a running Orca | otherwise, or when you ask for it |
| Where you run the crew chief | an Orca terminal of the project | any terminal, VS Code, any CLI |
| Lanes | Orca worktrees (`orca worktree create`), shown under the crew chief's own when it runs in a worktree of the project | `git worktree add ../<repo>-acc-<lane>` |
| Drivers | `orca orchestration worker-start --spec-file <brief>` or `orca terminal create` | `claude -p`, `codex exec` or `opencode run` in the background |
| Watching | Orca panel, `check --wait`, driver questions | process alive, new commits, changed files, `../<repo>-acc-logs/*.log` |

In Orca mode a lane can also run on another machine whose Orca is paired with this
one (`orca environment list`): its worktree is created there with `--environment
<server>` and its driver started with `worker-start --on <server>`.

Background drivers need self-contained briefs. Investigate inactivity using
process status, commits and logs before considering a stop.

## Following a run

In Orca, each lane is a worktree `<slug>-<lane>` with its driver inside. Without
Orca, look for `acc-<slug>-<lane>-<job>-<role>[-<n>]` under `../<repo>-acc-logs/`
(brief, log, PID and review findings). The driver reports
SHA, test command, result and outstanding issue in one worker_done or final log.
The chief reports risk, pace, attempts, grades and the PR, then cleans up.

## The skills kit

The installer also copies five skills next to `crew-chief`, and every job spec
tells drivers to use them:

| Skill | From | Used for |
| --- | --- | --- |
| `test-driven-development` | superpowers | code changes: test first |
| `systematic-debugging` | superpowers | bugs: find the cause before fixing |
| `verification-before-completion` | superpowers | run the check before saying "done" (the crew chief too, before the PR) |
| `ponytail` | ponytail | the smallest complete change |
| `ponytail-review` | ponytail | a quality review of a change |

Each copy carries an `.installed-by-agent-crew-chief` marker file. A folder
with the same name but no marker is yours and is never touched. Skip a kit with
`--no-superpowers` or `--no-ponytail` (copies already there are left as they
are). A driver without the skills reads the rule as plain guidance.

## The scoreboard

Grades live in `~/.crew-chief/ledger.jsonl` (or `$CREW_CHIEF_HOME`), outside
every repository: nothing shows up in your pull requests, and a model graded in
one project helps the pick in the next.

```text

## code

| model | score | n | pass | minutes | cost | last |
| --- | --- | --- | --- | --- | --- | --- |
| opencode:<model> | 81.4 | 6 | 83% | 9.5 | free | 2026-10-30 |
| codex:<model> (high) | 78.2 | 3 | 100% | 14.0 | included | 2026-10-31 |
```

- **score**: a weighted mean of the grades. A grade weighs half after 30 days,
  a quarter after 60, so a model that changed upstream recovers; one
  imaginary grade of 50 is always added, so a single lucky 100 shows as 75.
- **n**: graded jobs. **pass**: share of jobs with outcome `pass`.
  **minutes**: mean minutes per job. **last**: date of the latest grade.
- **cost**: the tier of the last job: `free`, `included` (a plan you already
  pay for), `cheap`, `paid`. A model with no recorded cost counts as the dearest.

`ACC record` refuses two sure mistakes: a `pass` with a score below 40 (the
scale is 0 to 100, so 8 out of 10 is 80) and, outside a git repository, a grade
without `--project`. A model that is not in your `models.toml` is recorded, with
a warning. When the model is in that list, the cost written there is recorded, even with
another `--cost`, and a line on stderr says so. `--project` takes a path or `owner/repo` too and
keeps the last part. Commands that read the ledger skip a line they cannot read as a
grade and say how many on stderr; the line stays in the file.

**How `pick` chooses:** among the models with score ≥ 70 over ≥ 2 jobs, it
draws one at random from the cheapest tier, so that no single quota runs dry. If
none qualifies yet, it names a model from your `models.toml` that has no grade for
that kind of work, the cheapest tier first. Only when all of them have been tried
does it name the best score so far (a tie goes to the cheaper) and say "not proven
yet". `--max-cost` drops every model above that tier first.

### Returns and causes

The score says how good the work was in the end. Two more options of `ACC record` say
what it took to get there:

- `--returns <n>`: how many times the chief sent the job back after the driver said it was
  done. 0 means it was ready the first time. What the chief fixed itself does not count.
- `--cause <a,b>`: what was wrong, separated by commas. It also goes with `--returns 0`,
  when the chief fixed a detail or the provider went down.

| Cause | What it means |
| --- | --- |
| `brief` | the request was incomplete or wrong |
| `missed` | part of the request was not done |
| `screen` | the look of the screen was wrong |
| `polish` | the finishing was missing: text, spacing, small details |
| `real-data` | it failed only with real data |
| `regression` | it broke something that worked |
| `bloat` | there was too much code for the job |
| `rule` | it broke a rule of the project |
| `after-merge` | the problem showed up after the merge |
| `stopped` | the driver stopped halfway |
| `provider` | the model's provider went down or refused the call |
| `tooling` | the machine or a tool got in the way |
| `external` | it waited for someone outside the crew |

Another word (letters, digits and hyphens, 40 at most) is accepted and shown as written.
Grades without these fields still count for `score` and `pick`, which do not read them.

### The scoreboard as a page

`ACC board` writes `~/.crew-chief/board.html` (next to the ledger) and prints its path and a
one-line summary:

```text
page: /home/you/.crew-chief/board.html
77 delivered, 56% ready the first time (40 of 72), 0.5 returns per job, 31 by a free model
```

![The scoreboard page with sample data](assets/board.png)

The page has filters by project, kind and cost, the deliveries per day, week or month, why
jobs came back, a before and after for a day you choose, and the models. It is in English or
Portuguese, following your browser, with a button to switch. Reviews and coordination are not
counted.

- **Once it exists, it stays up to date:** `ACC record`, `merge`, `import` and `sync` rewrite
  it. Delete the file to stop that.
- `ACC board --demo` writes `board-demo.html` with sample data, to see it before you have grades.
- `ACC board --open` opens it in the browser.
- `ACC board --serve [port]` shows it at `http://127.0.0.1:8765/`, to this computer only, until
  Ctrl+C. Port 0 picks a free one.

It is one file, with no network access and no model involved. It holds project names, kinds,
models, costs, dates and numbers, never the title or the note of a job, and `ACC sync` does not
send it.

## Scores on several machines

The ledger (`~/.crew-chief/ledger.jsonl`) is per machine. Two optional ways
to bring grades together; without setup, nothing changes.

- **Merge a file.** Copy `ledger.jsonl` from another machine and run
  `ACC merge <file>`. New grades are appended, duplicates are skipped, and
  running it again adds 0.
- **Sync through a private git repo.** On each machine, once:
  `ACC sync --init git@github.com:<you>/crew-chief-ledger.git`. After that,
  `ACC sync` pulls, deduplicates and pushes. Only `ledger.jsonl` is shared
  (`models.toml` stays per machine because machines reach different models).
  Git's union merge (`.gitattributes`: `ledger.jsonl merge=union`) makes
  concurrent appends safe. It uses the git access you already have; no token
  is asked for, stored or created. The repository must be private.
- **One repository for everything.** `ACC sync` also carries
  `jobs/<machine>/<YYYY-MM>.jsonl`: one summary line per run that ACC launched
  or that left a logs folder. The crew chief writes it with `ACC summary` at
  delivery, before that folder goes:
  `id`, `maquina`, `repo`, `inicio`, `fim`, `minutos`, `rc`, `modelos_usados`
  (this machine's grades for the repo during the run), `vereditos_fiscal`
  (the last `VERDICT:` of each scrutineer), `erros` (lines in the `.log`
  files that report quota, 429, timeout or `outside_write`), `pr_url`, `card`
  (`$CREW_CHIEF_CARD`, the launcher's card id), `spec_sha256` (the approved
  spec of `ACC spec-import` in this run, or `--spec <folder>`) and
  `spec_divergente` (true, and exit 1, when the `spec.md` committed at HEAD,
  `approved.json`, the import note in the logs folder and a launcher's
  `$CREW_CHIEF_SPEC_SHA256` do not all match; that variable set with no spec
  imported counts as a lost spec).
  Any other run has no times or models to summarize, so it writes none. Only
  grades recorded before it count, so the crew chief grades first. When a
  launcher sets `CREW_CHIEF_JOB_ID`, files older than its start (a folder left
  by an earlier run) are skipped; `--project owner/repo` also matches grades
  of `repo`.
  Never a brief, a log line or a diff, and the secret filter runs on it. A
  launcher (a scheduler, a bridge, CI) can write lines there too: setting
  `CREW_CHIEF_JOB_ID` (its own id, `YYYYMMDD-HHMMSS-xxxxxx` in UTC also gives
  the start) and `CREW_CHIEF_COORDINATOR` (`agent:model`) for the crew chief
  makes `ACC summary` use them, and a second line with the same id is never
  written, so the launcher can skip ids already there. An older setup gets the
  `jobs/` lines added to `.gitignore` and `.gitattributes` on its next sync.

Every grade carries `machine`: `$CREW_CHIEF_MACHINE`, else the host name (set
the variable in containers, whose host name changes). Free text in a grade
goes through a secret filter first: GitHub, OpenAI-style, Slack and AWS
tokens, JWTs, private keys, `password=...` pairs and long runs that mix
letters and digits become `[redacted]`. Sync never runs by itself: schedule
`ACC sync` (cron, systemd timer, Task Scheduler) if you want it hands-off.
Grades, summaries and sync share a lock file (`~/.crew-chief/.lock`), so a
grade written during a sync waits for it instead of being lost; a lock older
than 5 minutes is taken as left by a killed process and broken.

## Launch a whole run

`ACC launch` starts a run on a request file and leaves you free: the agent works in an
[Orca](https://github.com/stablyai/orca) terminal you can watch from the desktop or the phone
when Orca runs on that machine, else in the background. Either way the job folder
(`--job-dir`, else `$CREW_CHIEF_JOB_DIR`, else `~/.crew-chief/runs`; `ACC runs` and
`ACC compare` read the same default) gets `<id>.prompt.md`, `.run.sh`, `.meta.json`, `.pid`,
`.log` and `.rc`.

```bash
ACC launch --brief request.md                   # --crew (default): the agent runs the ACC method
ACC launch --brief request.md --direct          # the same request with no ACC, to compare
ACC launch --brief request.md --agent claude --model opus --timeout 2h --where background
ACC launch --engineer --slug <slug> --lane <lane> --brief <file>  # start a lane engineer: Orca tab when Orca runs, background otherwise
ACC runs                                        # every run and its state
ACC runs <id>                                   # one run and its log tail
ACC compare --since 2026-11-01                  # crew vs direct: finished, ok, with a PR, minutes
```

A launched chief starts drivers with `ACC launch --direct` and monitors `ACC runs <id>`.
Only an explicitly requested engineer uses `ACC pick --kind coordinate`.

A launched crew chief that ends its turn with rc 0 before `ACC summary` wrote its job line
(it said "I will wait" and stopped) is resumed in its own session with a message to wait for
the drivers, open the pull request and run `ACC summary`: up to 3 times (`opencode run
--session`, `claude --resume`). Still nothing: the run ends with rc 5 and the log says
`coordenador encerrou sem entrega 3x`. Codex is not resumed, only gets rc 5.

`--agent` is `opencode` (default), `claude` or `codex`. A launcher (a scheduler, a bot bridge)
passes `--id` and `--job-dir` to keep the files where it reads them; `CREW_CHIEF_CARD`,
`CREW_CHIEF_SPEC_SHA256` and `CREW_CHIEF_MACHINE` in its environment reach the run, and the run
gets `CREW_CHIEF_JOB_ID`, so `ACC summary` writes its line under the same id that `ACC compare`
reads for the pull request. On Windows the run needs Git Bash.

## Your models

Tell ACC which models you have. Two optional files, read with Python's
`tomllib`:

- **global:** `~/.crew-chief/models.toml` (or `$CREW_CHIEF_HOME/models.toml`);
- **project:** `.crew-chief/models.toml` at the repository root. Every worktree
  reads the main checkout's file. Commit it to share it with the team, or put
  it in `.gitignore`.

```toml
[[model]]
agent  = "opencode"          # CLI / Orca agent: opencode, claude, codex, gemini, cursor, ...
model  = "provider/model-a"  # the exact --model value
cost   = "free"              # free | included | cheap | paid
kinds  = ["code", "tests"]   # optional; absent = every kind
note   = "everyday work"     # optional; shown to the crew chief
```

Global and project lists merge. A project entry with the same `agent` and
`model` changes only the fields it sets (`enabled = false` switches that model
off here); `inherit = false` in the project file ignores the global list.
`ACC models` prints the effective list: where each model came from, its
scores and notes. After the table it prints
`graded but not listed: <agent:model> (<kind> <score>, n <n>)` for executors
that have grades but are not in `models.toml`, so you can add them. With a
list, `ACC pick` and the crew chief choose only among those models; a model
with no score yet gets tried, and the score you record settles it. Without
any file, nothing changes. A broken file stops the command with
`<path>: <problem>`. A copyable example is in
[`examples/models.toml`](examples/models.toml).

The file holds names only. Never put keys or tokens in it; ACC reads no
secret field.

## Using it

Talk to your agent; start with "ACC". Example prompts:

- Small fix (skips the spec): *"ACC, fix the off-by-one in `paginate()` in
  `src/api/list.py` and add a test."*
- Feature (spec, one approval stop): *"ACC, add CSV export to the reports page:
  a button, an endpoint and tests."*
- How it is going: *"ACC, how are the models doing?"* The answer is the last line of
  `ACC board` and the path of the page.
- Research or review: *"ACC, review the auth module for security issues and
  compare two models on it."* / *"ACC, research how we could cache the search
  results; no code changes."*

Steering a run:

- **Skip the spec:** say "run directly" (or "sem spec").
- **Force background mode:** say "without Orca" (or "background mode").
- **Limit cost:** say "free models only" or "nothing above included"; the
  crew chief passes `--max-cost free|included|cheap|paid` to `ACC pick`.

The fifteen commands. `ACC` is `python3 -I .agents/skills/crew-chief/scripts/crew-chief.py`
(or `.claude/skills/...`) in a project where the skill is installed, and the same
path under `~/` when it is installed for the whole machine. On Windows it is
`python -I`:

```text
ACC models [--json]            # your declared models, with their scores
ACC pick --kind code [--max-cost free|included|cheap|paid] [--json]
ACC record --kind code --agent opencode --model <model> --cost free --outcome pass --score 85 --minutes 12 [--returns <n>] [--cause <a,b>] [--effort <e>] [--lane <lane>] [--job "<title>"] [--note "<why>"] [--project <name>]
ACC score [--kind code] [--project <name>] [--json]
ACC board [--demo] [--open] [--serve [<port>]]  # the scoreboard as a page, board.html next to the ledger
ACC import /path/to/project     # grades kept by ACC 0.6 in docs/crew-chief/jobs
ACC summary --job <slug> [--pr <url>] [--rc 1] [--logs <dir>] [--spec <folder>]  # one line about this run, before the logs go
ACC merge <file>                # merge a ledger file copied from another machine
ACC spec-import <file> [--anexo <file>]... --slug <slug>  # an approved spec, byte for byte, into specs/<NNN>-<slug>/
ACC sync [--init <url>]         # sync ledger.jsonl through a private git repo
ACC launch --brief <file> [--crew|--direct] [--agent opencode|claude|codex] [--model <m>]  # start a whole run
ACC runs [<id>]                 # launched runs, or one run with its log tail
ACC compare [--since YYYY-MM-DD]  # crew vs direct runs
ACC wait-children <id> [--max 4h]  # wait while a run's drivers work (the run script calls it before a resume)
ACC smoke [--repo .] [--no-preview]  # start the app, call routes, shoot screens next to the prototypes
```

Kinds: `code`, `tests`, `refactor`, `design`, `docs`, `research`,
`diagnosis`, `data`, `review`, `coordinate`.

## Install

You need Python 3.11+, git, and at least one agent CLI (`claude`, `codex` or
`opencode`). [Orca](https://github.com/stablyai/orca) is optional. On Windows, type `python` where
the commands below say `python3`.

```bash
git clone --branch v0.20.0 https://github.com/pauloroos/agent-crew-chief
python3 agent-crew-chief/install.py /path/to/project
```

No git? Download `agent-crew-chief-v0.20.0.zip` from the
[releases](https://github.com/pauloroos/agent-crew-chief/releases/tag/v0.20.0),
unzip it and run `python3 install.py /path/to/project` from the unzipped folder.

`install.py` copies the skill and the kit into `.claude/skills/`,
`.agents/skills/` and `.gemini/skills/`, and adds a short snippet between
`<!-- BEGIN:agent-crew-chief -->` and `<!-- END:agent-crew-chief -->` to
`AGENTS.md` and `CLAUDE.md`, to `GEMINI.md` (only if it exists) and to
`.cursor/rules/agent-crew-chief.mdc` (only if `.cursor/` exists). A
`CLAUDE.md` that only contains `@AGENTS.md` is left alone; `--force-snippet`
puts back a snippet whose markers you removed. Commit the installed files, so
every lane worktree has the skills too.

The chief always reads `SKILL.md`. The other files of the skill are opened when they
apply: `pit-wall.md` (the method in detail), `spec-first.md` (a request that needs a
spec or brings an approved one), `without-orca.md` (background mode) and `launcher.md`
(`ACC launch`).

For every repository on the machine at once (into `~/.claude`, `~/.agents`,
`~/.gemini`; same `--no-superpowers` / `--no-ponytail` flags, plus `--dry-run`):

```bash
python3 -I agent-crew-chief/skill/crew-chief/scripts/install_machine_wide.py
```

Then tell your agent "ACC, do X".

## Update

```bash
git -C agent-crew-chief fetch --tags
git -C agent-crew-chief checkout v0.20.0
python3 agent-crew-chief/install.py /path/to/project
```

The installer replaces its own copies and its snippet; files that differ only
in line endings are kept. The ledger in `~/.crew-chief/` is never touched.

## Coming from 0.6 or 0.7

- **From 0.7:** run the installer again. You get the spec stage, the kit and
  background mode; the scoreboard is the same file.
- **From 0.6:** the maestro, dispatch engine, slots and per-project
  preferences are gone for good. Kit copies 0.6 installed carry the same
  marker and are updated in place. Bring the old grades into the scoreboard
  once with `ACC import <project>`; then the old `docs/crew-chief/` folder can
  be deleted.

## Credits

The kit is vendored under its own MIT licenses (versions in each `VERSION` file):

- [superpowers](https://github.com/obra/superpowers) v7.0.1 by Jesse Vincent:
  see [vendor/superpowers/LICENSE](vendor/superpowers/LICENSE).
- [ponytail](https://github.com/DietrichGebert/ponytail) v5.3.2 by
  DietrichGebert: see [vendor/ponytail/LICENSE](vendor/ponytail/LICENSE).

The interview in rounds, with a recommended answer for each question, follows the idea of
`grilling`, from [mattpocock/skills](https://github.com/mattpocock/skills) (MIT). Nothing of it is copied here.

## Smoke test before the pull request

`ACC smoke` starts the app the crew built, calls its routes and shoots its screens next to the prototypes, so a
missing library, a route the screen calls that does not exist or a broken screen shows up before the merge. The
project says how in `.crew-chief/smoke.toml`:

```toml
start = "uv run uvicorn app.main:app --port {port}"   # {port}: a free port ACC picks
ready = "/healthz"                                    # polled until it answers below 500
env = { APP_ENV = "test" }
routes = ["/", "/api/v1/items"]                        # each must answer below 400, or 401/403
preview = "ssh host deploy preview {repo} {branch}"    # optional: prints the preview URL last
preview_teardown = "ssh host deploy remove {repo} {branch}"
preview_headers = { "CF-Access-Client-Id" = "$CF_ACCESS_CLIENT_ID" }

[[screen]]
path = "/"
prototype = "docs/prototype/index.html"
widths = [390, 1440]
```

The local stage always runs; the preview stage (a real environment the project deploys) runs when `preview` is
set. `{repo}` and `{branch}` go into a shell command, so a folder or branch name with anything but unaccented
letters, digits and `. _ / + @ -`, or starting with `-`, fails that stage and no preview command runs.
Screens use a Chromium-family browser's `--headless --screenshot` (`CREW_CHIEF_BROWSER`, else one found);
without one they are skipped, not failed. The report (`smoke.html` with prototype and app side by side,
`smoke.json`) goes to the runs folder. No `smoke.toml`: exit 0 and "not configured".

## License

MIT. See [LICENSE](LICENSE) and [CHANGELOG.md](CHANGELOG.md).
