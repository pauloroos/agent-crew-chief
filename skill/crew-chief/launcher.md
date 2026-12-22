# Launcher (`ACC launch`)

Use `ACC launch --crew --brief <file>` for direct coordination. Start drivers with
`ACC launch --direct` (plain agent). Follow with `ACC runs <id>` and `ACC compare`.
The script calls `ACC wait-children <id>` before resuming. Only explicit legacy lanes
use `ACC launch --engineer --slug <slug> --lane <lane> --brief <file>` and coordinate grades.

Never delete the run files ACC launch writes (`<id>.meta.json`, `.log`, `.pid`, `.rc` in the
runs folder): `ACC pick` and `ACC wait-children` read them.

## Launched round

Create the lane worktree and write the brief as in step 3 of SKILL.md (without Orca, as in
`without-orca.md`): only starting and waiting for the driver change.

In a one-shot run the chief (or optional engineer) starts each driver and reviewer with
`ACC launch --direct --agent <agent> --model <model> --title <standard name> --brief <file>` inside the
lane worktree, and waits for it with `ACC runs <id>` in short checks (the state
`finished` or `failed` ends the wait). The standard name is in pit-wall.md.
Wait for delivery and ACC summary before ending the chief turn.

In a launched round, and only there, do not start an OpenCode worker of Orca for a
driver: it stays at "Ask anything" without receiving the brief (lab, 17/11). In a
chief session opened by a person or a chat, `worker-start --agent opencode` works.

## Chief verification

For `ACC launch --crew` only. The launcher's script does all of it, at start and
at every resume; the chief has no step to follow. It asks the probe configured in
the machine owner's `chief.toml` for the named combo and agent, then pins a
verified non-free ID from the owner's list, without fallback. If verification
fails it keeps the brief and session, writes the next retry time
(`<id>.retry.json`), alerts once and retries after 60 seconds, doubling to 15
minutes. It never sends the request to a default model or an opaque combo.
