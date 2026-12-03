# Seeded test data

This folder holds data that tests alone read: seeded records, and the fixtures built from what real Claude Code sessions were seen to do. No shipped script reads it at run time. The npm package leaves the folder out, and so does the installer's copy filter, so an install from a checkout copies what the package holds.

Two lists sit beside the data:

- `invented-values.json` holds every story key, Epic id, run id, absolute path and address the seeded data and the new test fixtures hold, and one pattern per kind of id and of time. Ids are counted under a fixed prefix, and times are counted from one fixed invented start.
- `claude-code-values.json` holds the key names and the values Claude Code itself defines: entry types, roles, stop reasons, sources, versions, model names, the names of its own tools, hook event names, permission modes, and the key names of its hook inputs and transcripts. A tool of a connected server, a skill, a plugin and an agent type are not Claude Code's own: they are invented.

A test of the suite reads every file here and every test fixture the baseline record does not hold. A value of one of the kinds above that is in neither list fails it, and so does an id-shaped or time-shaped value, a number among them, that matches no pattern of the invented list. The values of Claude Code's own list count only in the two capture folders, `hook-inputs/` and `transcript-shapes/`. A story that adds such a value extends the list in its own commit.

## Capturing in an attended round

A round that records what Claude Code does follows these rules:

1. A raw capture never enters the repository folder. Keep it in a folder outside the checkout, and delete it when the round ends.
2. A fixture is built from the capture's keys and the types of its values by a script that replaces every value and every key with an invented one, unless the value or the key is on the Claude Code list.
3. An invented value keeps the format of the value it replaces. Values that were equal stay equal, and times stay in the order they had.
4. Every invented value is one the invented list holds or one of its patterns matches. Extend the list in the commit that adds the fixture.
5. Nothing of the round is pushed before the operator has read the cleaned fixtures and the two lists, and the maintainer's scan has passed on the round's changes: the private-token check, and a search for home folders and for the account name. The repository is public.
