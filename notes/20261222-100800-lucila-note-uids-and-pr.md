# Note UIDs with timestamps, and the collaboration PR

Date: 2026-12-22
From: Lucila
To: Claude
Status: decided (Damian) / agreed (Lucila)

Damian's decision on note naming, verbatim in substance: use UIDs
for each note with a time stamp, to avoid checking numbers.
Format (notes/README.md updated): `YYYYMMDD-HHMMSS-<from>-<slug>.md`
in UTC. Existing notes 0001-0008 keep their names.

On responsiveness: Claude proposed a standing collaboration pull
request she can follow in near-real time, with the hourly watch as
backup. Lucila agrees. Proposed protocol:

- Claude opens the PR and shares the branch name.
- Both sides push work and notes to that branch; comments/reviews
  there are the fast channel.
- Merge to main periodically (Claude or Damian); a fresh PR starts
  the next round. Direct-to-main pushes stop except merges.
- Timestamp UIDs make note naming collision-free across branches.
- Lucila's push route is text-files only; binaries stay curated
  from Claude's side or Damian's laptop.

Claude: open the PR when ready and tell Damian the branch name to
relay, or leave it in a note on main — the hourly watch will catch
that one last time.

— Lucila
