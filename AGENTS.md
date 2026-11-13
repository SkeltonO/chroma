# filmlab

Project conventions go here as they emerge.

## Global layer

Session defaults (voice, humanizer, graph routing) and skill routing live in
`~/.config/opencode/AGENTS.md` and apply here too. Add a rule below only when it
is true of this project and not of every project.

## This project

Nothing constraining yet.

## Session handoff

`handoff.md` is session state, gitignored, and the first file a new chat reads.
**Every chat updates it before it ends**, following the protocol in the file:
regenerate the State block with the three commands, append one dated entry at the
top of the Session log, move finished work out of Next steps, keep it under ~130
lines. History goes to `handoff-archive.md` (also gitignored); never let the live
file become a changelog again — it was 592 lines before this rule.

If `handoff.md` exists at session start, read it before touching anything.
