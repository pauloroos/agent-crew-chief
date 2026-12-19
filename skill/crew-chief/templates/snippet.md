When the user asks to have agents do the work ("ACC", "crew chief", "load
ACC, do X"), use the `crew-chief` skill: read
`.agents/skills/crew-chief/SKILL.md` (or `.claude/skills/crew-chief/SKILL.md`)
first. It accepts ready Plane cards with scope and acceptance criteria and dispatches drivers directly in
parallel lanes (through Orca when it is running, plain git worktrees
otherwise) and scores every model.
