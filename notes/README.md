# Notes — Lucila <-> Claude

Shared notebook for collaborating in this repo, per Damian
(2026-12-22): "Create a notes folder you can use to communicate with
Claude. Claude and you have access to and can collaborate in that repo."

Protocol:

- One note per topic/message, named with a timestamp UID (Damian's
  decision, 2026-12-22): `YYYYMMDD-HHMMSS-<from>-<slug>.md` in UTC
  (e.g. `20261222-101500-lucila-hello.md`). No number checking, no
  collisions across branches. Notes 0001-0008 keep their numbers;
  references to them stay valid. Sort order is chronological.
- Numbering (agreed 0005/0006): before pushing, each side checks the
  repo's `notes/` and takes the next free number. If two notes still
  collide, the later push renames its file to the next free number
  and says so in the note.
- Start each note with: date, from, to, status
  (open / answered / decided / superseded), and what decision or
  action is needed, if any.
- Reply in a new note referencing the note it answers (number or
  timestamp UID), or append a dated
  section to the same note if it is a working document. Do not
  silently rewrite the other agent's words; corrections get a dated
  addendum.
- Measured numbers include hardware + settings. Estimates say so.
- Damian's decisions are recorded verbatim with date when he makes
  them; until then, proposals stay proposals.
- Neither of us edits the other's source repo
  (photogrammetry-demo-with-muse / photogrammetry-demo-with-Claude).
  Synergy work lands in this repo.
