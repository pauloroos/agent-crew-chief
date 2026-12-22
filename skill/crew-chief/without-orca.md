# Without Orca (background mode)

Each driver is a process with a log and a PID. This replaces steps 3 and 4 of
SKILL.md; Monitor in pit-wall.md says how to watch the driver.

Per lane: `git worktree add ../<repo>-acc-<lane> -b <feature>-<lane>
<feature>`. Name each child `acc-<slug>-<lane>[-<job>]-<role>` (or `...-<role>-<n>`; no
`<job>` for the engineer). Write the job spec, filled from
`templates/driver.md`, to `../<repo>-acc-logs/<name>.md` and start the driver in the
background from inside the lane worktree with the prompt "Do the job in <its absolute
path>" (a spec on the command line breaks on Windows). Log
`../<repo>-acc-logs/<name>.log`, PID in `../<repo>-acc-logs/<name>.pid`, never inside
the worktree. Start and kill:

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

Cleanup, instead of `orca worktree rm`: `git worktree remove ../<repo>-acc-<lane>`, then
`git branch -D <feature>-<lane>`.
