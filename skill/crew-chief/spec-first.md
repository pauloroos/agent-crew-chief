# Spec first

For a request that needs a spec or brings an approved one. Steps 1 and 2 and the
Branches paragraph are in SKILL.md; "item" means the list below.

An approved spec (`spec-aprovada.md`, or `Spec: <file>` + `Anexo: <file>` lines) is always
imported, even for a small request: `ACC spec-import <file> [--anexo <file>]... --slug <slug>`
copies it byte for byte into the folder of item 2 with its hash; never write or edit its
`spec.md`, derive only `tasks.md` there, skip the approval stop; go on from item 4. Refused
because the slug holds another spec: use another slug and report it. No approved spec: skip the
spec for a small request or "run directly" / "sem spec".

1. Read the request and the code, and look up every fact yourself: a file, a field, a rule, the
   shape of the real data. Ask the person only for decisions that change what gets built, in
   **rounds**: up to 5 questions per round, up to 3 rounds. A round holds only what can be
   answered now; a question that hangs on another answer waits for the next round. Give each
   question the answer you recommend and why, worded so that "yes" accepts it. Stop as soon as
   nothing still open would change the result; what you assumed goes in `spec.md`, under
   Assumptions. On "decide for me", or with nobody to approve (`CREW_CHIEF_JOB_ID` set) and no
   spec: ask nothing, write the assumptions in `spec.md`, no stop in item 5.
2. Folder: a specs folder the project already has, else `specs/<NNN>-<slug>/` at the repo root.
3. Write `spec.md` and `tasks.md` from `templates/spec/` (`plan.md` only when the design is
   not obvious); in `tasks.md` mark `[P]` on parallel tasks and write "depends on Txxx".
4. Create `<feature>` (see Branches); commit the whole spec folder there (`git add
   specs/<NNN>-<slug>`) before any lane branch.
5. Plan lanes (step 1) and pick models (step 2), then stop once (never with an imported
   spec or nobody to approve or a ready card): show the spec summary, the assumptions,
   risk/pace and lanes.

At delivery `ACC summary` exits 1 with `spec_divergente` when the committed `spec.md`
is not the approved one: report it.
