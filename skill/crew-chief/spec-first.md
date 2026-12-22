# Spec first

For a request that needs a spec or brings an approved one. Steps 1 and 2 and the
Branches paragraph are in SKILL.md; "item" means the list below.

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

At delivery `ACC summary` exits 1 with `spec_divergente` when the committed `spec.md`
is not the approved one: report it.
