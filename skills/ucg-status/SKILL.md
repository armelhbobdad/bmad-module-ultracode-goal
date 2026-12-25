---
name: ucg-status
description: Read-only status view over an ultracode-goal run, rendered from the files that run already wrote - the heartbeat snapshot, the decision-log tail, the deferred-work ledger, the escalation sidecars, and an index of known run folders - and the boundary summary, which lists what UCG's own records hold of the repository's current segment and which allow rules changed in the local settings file since its launch. Launches nothing, attaches to nothing, writes nothing. Use when an operator asks "what is this run doing", wants to check on a long or headless run, asks which runs exist or whether one is still live, or runs `/ucg-status`.
---

# UCG Status

## Overview

`/ucg-status` answers **"what is this run doing"** from artifacts alone. It is the read
side over what the spine already produces: it starts no run, attaches to no session,
resumes nothing, and writes nothing. Everything it shows was on disk before it ran.
Beside the run it shows the **boundary summary**: what UCG's own records hold of the
repository's current segment, and which allow rules changed in the local settings file
since its launch, whether a run has started or not.

That read-only property is the whole point, not a limitation. A status view is most
useful against a run that is currently going, and a reader that touched the run's
artifacts would be changing the thing it claims to describe. So this skill has exactly
one move: run the renderer and show what came back.

## Native Windows

A session on native Windows calls no tool, prints the refusal below and stops. WSL reads
as Linux and is not refused.

> UltraCode-Goal: UCG 9.0.0 does not run on native Windows yet, because nobody could
> try it there. Ways out: stay on the last 8.x release, or install it with
> `npx bmad-module-ultracode-goal@8 install`, which on native Windows needs Git for
> Windows by Claude Code's documentation and was not tried there either; or work in WSL,
> where Claude Code runs its Linux build, not tried either. To say that native Windows
> is needed, open an issue at
> <https://github.com/armelhbobdad/bmad-module-ultracode-goal/issues>.

Where every tool call is refused, UCG's hook entries in the local settings file cannot
start on this machine: remove them by hand outside the session, as `SECURITY.md`
describes ("How to remove them"), or install Git for Windows and start a new session;
installing 8.x again does not remove them. This text is not what stops a run: the kernel
scripts hold the stop.

## Conventions

- This skill ships no `scripts/` or `customize.toml` of its own: the renderer
  (`status_render.py`), `customize.toml`, and `references/` all live in the **parent
  `ultracode-goal` module**. `{ucg-root}` names that module directory.
  Where UCG's guard hook command in `{project-root}/.claude/settings.local.json` (the
  `command` that names `guard_pretooluse.py`) is in the kernel start form (a start path,
  then `-I -S -B`), `{ucg-root}` is the folder whose `scripts/hooks/guard_pretooluse.py`
  that command names, its single quotes removed as a shell splits words: the armed guard
  lets a kernel call run from that copy alone, and an installed project holds two.
  In a linked worktree whose own file holds no such command, that is the command in the
  main checkout's file. Where neither file holds one in that form, it is `{project-root}/_bmad/ucg/ultracode-goal` in an installed project, or
  `{project-root}/skills/ultracode-goal` in a source checkout of the module itself, the
  first of those two that exists. Resolve it once and qualify every script path with
  it, so `{ucg-root}/scripts/…` and `{ucg-root}/customize.toml` resolve from any cwd.
  It is deliberately **not** `{skill-root}`: this is a top-level skill, so `{skill-root}`
  would resolve to this skill's own directory, which holds none of those files.
- `{project-root}`-prefixed paths resolve from the project working directory.
- `{workflow.implementation_artifacts}` and `{workflow.deferred_work_path}` resolve from
  the parent module's `customize.toml` workflow block (the same scalars the autonomous
  run reads).
- Of the `[workflow]` block's three universal defaults, this skill loads
  `{workflow.persistent_facts}` (read-only context, and this skill runs cold) and executes
  **neither** `{workflow.activation_steps_prepend}` nor `{workflow.activation_steps_append}`.
  Those are operator-configured actions, and running one here would break the promise
  below. `ucg-formalize` and `ucg-resolve` state the same split.
- This skill writes nothing, including no decision-log entry. A status read is not an
  event in the run's history, and recording every glance at a run would bury the
  decisions the log exists to carry.
- `<start path>` begins every kernel call, in the kernel start form
  `<start path> -I -S -B {ucg-root}/scripts/<name>.py`. Before your first kernel call,
  read it from the first word of UCG's guard hook command in
  `{project-root}/.claude/settings.local.json` (the `command` that names
  `guard_pretooluse.py`), its single quotes removed as a shell splits words, and write it
  in every kernel call exactly as preflight prints the quoted form (`start_path_quoted`):
  bare when `shlex.quote` leaves it bare, else in single quotes, with an empty quote pair
  (`''`) between a character past ASCII and an ASCII digit right after it (`第''3`), as
  UCG's hook commands spell it too. In a linked worktree whose own file holds no such
  command, read it from the main checkout's; and in every checkout the `{ucg-root}` of
  every kernel call is the folder whose scripts that command names, since the guard lets
  through only the scripts of its own copy. When that command is
  absent or in 8.0.0's form (`uv run` and the script, after any `KEY='value'` words), use
  the first-launch form, `uv run {ucg-root}/scripts/<name>.py`. Where a script refuses the
  first-launch form because a launch pinned the repository, take the start path from the
  command its refusal prints and use the kernel start form; UCG's hooks are then not
  armed, and `rearm.py`, typed by the operator in a terminal outside the session, puts
  them back from the copy it chooses: the copy UCG's hook commands name, where any left
  names one, else the copy the last arming recorded, which is the copy the launch ran
  from unless a later re-arm ran from another. After a launch that is
  `uv run --no-config {project-root}/.claude/skills/ultracode-goal/scripts/rearm.py` in
  an installed project, whose launch arms the hooks from that copy, or
  `uv run --no-config {ucg-root}/scripts/rearm.py` in a source checkout. Typed from
  another copy, `rearm.py` refuses and names the command of the copy it chose: type that
  one. In a moved folder whose hook commands name a skill folder that is gone, it re-arms from
  the copy it is typed from instead.

## On Activation

`/ucg-status` normally runs **cold** - outside the session that owns the run, which is
exactly the situation where nobody can see the transcript any more. Resolve the scalars
the renderer needs before calling it, against the **parent** module, so they are the same
paths the autonomous run wrote to. Run `uv run --no-project
{project-root}/_bmad/scripts/resolve_customization.py --skill {ucg-root} --key workflow`
(on failure, merge `{ucg-root}/customize.toml` →
`{project-root}/_bmad/custom/ultracode-goal.toml` →
`{project-root}/_bmad/custom/ultracode-goal.user.toml`, scalars override / arrays append).

If a scalar cannot be resolved, do not pass an unresolved `{…}` token to the renderer:
say which scalar failed and stop. A render rooted at a path nobody resolved would describe
some other run, or no run, while looking exactly like a real answer.

## 1. Run the renderer

```
<start path> -I -S -B {ucg-root}/scripts/status_render.py --impl-artifacts {workflow.implementation_artifacts} --deferred-work {workflow.deferred_work_path} --runs-root {project-root}/_bmad-output/ultracode-goal --repo {project-root}
```

`--deferred-work` carries the scalar Conventions told you to resolve. The two paths are
independent in the parent `customize.toml`, and the renderer defaults the ledger to
`deferred-work.md` *inside* `--impl-artifacts` when the flag is absent, so omitting it on
a project that moved the ledger renders `n/a`, or a different checkout's ledger, while
looking exactly like a clean read. Pass it and the render reads the same ledger the gate writes,
the same way `{ucg-root}/references/finalize.md` threads that scalar to `mem_observation.py`.

`--run-dir <the run folder>` is what makes the decision-log tail render at all, so the
invocation above - which omits it - always renders that row `n/a`. Do not ship that as the
normal answer:

- **When the operator named a run**, pass it. The runs index in the render lists the
  folders available to name.
- **When the operator named none**, resolve it: pass the run folder whose Epic matches the
  heartbeat's `epic` row, so the default read carries the log of the run it is describing.
  If no folder matches, or more than one does, leave the flag off **and say the tail is
  unscoped** - otherwise `n/a` reads as "this run has an empty log" when it means "nobody
  told the renderer which log to read".

The two halves can disagree, and the render does not say so. The heartbeat is a single
project-level file that whichever run ran last overwrote, while run folders are per-Epic
siblings; naming a run other than the one the heartbeat describes yields a header, stories,
escalations and ledger belonging to the **latest** run above a decision-log tail belonging
to the **named** one. When they differ, say which is which above the render, because
nothing in the render itself distinguishes them.

Pass `--runs-root <dir>` when the operator named a different runs root - runs kept under
a non-default output root, or another checkout's runs read from here. The invocation
above spells out the module's default, and no `customize.toml` scalar carries it, so this
flag is where an operator whose runs live elsewhere says so. Only the runs index moves.

`--impl-artifacts` is required and the renderer refuses to run without it (exit 2, nothing
rendered). Every **source** it reads is optional: an absent, empty or unparseable file
of the run renders `n/a` and the render continues, as it does where a record of the
boundary summary does not read, which that summary says in its own words (see below). That
split is deliberate and matches the rest of the module; `status_render.py` carries the
reasoning behind it.

Pass `--impl-artifacts <dir>` yourself when the operator names an **isolated-track** run,
taking the dir that run recorded in its `.decision-log.md`
(`{ucg-root}/references/ingest-and-scope.md`, the cross-file/colliding-epic rule). The
configured scalar is the shared track's: rooted there, the render reads the shared track's
heartbeat, escalations and baselines and presents them as the answer about a different run.

## 2. Show what came back

Print the render. Do not re-derive, re-order, or re-judge any row: the renderer read the
files, and a second opinion formed here would be a second, later reading of artifacts that
may have moved on since.

Three things are worth saying out loud alongside it:

- **The `[machine-derived]` suffix is exclusive.** Only two rendered fields carry it: the
  gate's own reason strings, copied across unedited from the gate result the spine last
  read, and the turn counter the Stop hook maintains. The other rows about a run are copied
  from artifacts a model wrote - except the runs index's `live` / `terminal` word, which the
  renderer derives from the files on disk, not from anything a model maintained. The lines
  of the boundary summary come from no such artifact: each names, in brackets, the record
  it was read from, which UCG's scripts write, and the operator too where it is the step log.
  Those on the approvals saved since the launch name the local settings file beside it, which
  Claude Code writes.
- **`no run:` means no heartbeat file, not a broken read.** The boundary summary and the
  runs index still render below it, so a reader who is simply pointed at the wrong artifacts
  directory can see which runs do exist.
- **`live` means no run report is on disk yet, not that a process is attached.** A run
  whose session died mid-flight renders `live` for good. The one recency signal is the
  heartbeat's `Updated` row, and it belongs to the run that wrote the heartbeat rather
  than to every row of the index - so when the operator asked whether a run is still
  going, quote that timestamp (with `Phase`) alongside the index row instead of reading
  `live` as the answer.

## What the render carries

| row | what it is |
|---|---|
| epic / story / position / phase | where the spine is, from the heartbeat snapshot |
| last verdict | the gate's most recent verdict word |
| last reason(s) | the gate's reason strings, verbatim `[machine-derived]` |
| budget used | turns recorded for the story, beside `max_turns_per_story`, which limits nothing `[machine-derived]` |
| re-loops this run | how many times this run re-entered a story, from the heartbeat |
| profile | the profile the run is on, from the heartbeat |
| updated | when the heartbeat was last written: this with `phase` is how a reader judges liveness |
| stories | one row per story the heartbeat lists (the stories the run invocation that last wrote it reached, and the Epic's other stories whose entries the heartbeat held when that invocation began, less an earlier invocation's entry for a story whose split is recorded, which that invocation's first heartbeat write drops): phase, verdict, attempts, re-loops; a story that still owes its gate evidence commit or a re-gate says so (see below) |
| escalations | one block per escalation on disk (see below) |
| deferred work | every row of the ledger, across every run it has accumulated |
| decision log tail | the run's own account of itself, last lines - only when `--run-dir` was passed (§1) |
| boundary summary | what UCG's records hold of the current segment of the repository `--repo` names: the pin, the launch, the pin history, the step log since the last pin, the pin breaks and re-arms, the changed interpreter, `git` and `gh`, the approvals saved since the launch (told against the local settings files, which Claude Code writes), the remediation commits, and how long the pass over the boundary before the segment took (see below) |
| runs index | every known run folder, `terminal` once it holds a run report, else `live` |

**The boundary summary describes the repository, not the run.** The view reads it from the
records each time, starts nothing for it and stores nothing. Three words stand for a line
with nothing to show, and they mean different things:

- `n/a`: the record the line is read from first ships in a later UCG release than the one
  the pin names. Nothing is wrong.
- `unreadable`: a record the pinned release writes is missing, does not read, or holds less
  than another record shows, or a place where a record that would change the line could
  stand does not read, so what the line would say is not known. The line names the file or
  folder and the reason: report it, since the summary may then leave something out.
- `none`: there is nothing to list, or no earlier launch to compare with, and every record
  the line names read. The step log is absent until the first decision: its line reads
  `none` only where every place a record that would show it held an entry could stand
  reads.

Where the segment's tip record was lost and a tip ruling wrote it anew, a line of the segment
and one of the remediation commits say so, with the time: which git keys the story starts
before it found, and which commits the lost record held, is not known, and neither line
reads `none` for it.

Print a value as it stands: a text an operator typed is shown as JSON, its line ends
escaped, so it cannot pass for a line of the render. Where no segment launch has pinned the
repository, or `--repo` lies in no git repository or is not there, one line says so.

Some losses leave no trace, so the summary cannot show them: a step log that lost its first
line can hide a later entry, a tip record that lost its last line reads as if that line had
never been written, and with pin copy 1 and the state root both gone the view says that no
segment launch has pinned the repository.

**Escalations render from the typed sidecar where one exists.** Where no readable one does,
the block carries one of two lines, and they mean different things:

- `escalation (unpromoted: no gate verdict yet, or the session ended before Execute
  promoted it)`: only a raw marker is on disk, for a story that has not advanced. An
  earlier release's Stop hook wrote it, and this release's writes none. The marker
  records that the story's turns reached `max_turns_per_story`, and that is all: it
  stops nothing, and no gate, resume or story start acts on it, whatever the line's own
  words say. Say that nothing is pending for it, and leave the
  marker alone.
- `escalation (typed record present but unreadable)` - the `escalation-<story>.json` named
  on the `- source:` line was written and then would not parse, which is the half-written
  file a session killed mid-write leaves. "Never promoted" would be the opposite of what
  happened: report it as a typed record that needs repair, because `/ucg-resolve` reads
  that same file to reconstruct the pending decision and cannot parse it either.

A raw marker for a story the gate advanced is the same record of a count, and no
escalation. A story counts as
advanced when its heartbeat entry's verdict is `advance` or `defer`, or when its
`sprint-status.yaml` row reads `done` (the heartbeat does not list a story the gate
advanced in an 8.x invocation before the last one, or before another Epic's run last
wrote the heartbeat). It renders under stories as `turn ceiling reached in an earlier
release; the story advanced at its gate, so this records a count and nothing is
pending`, on that story's row, or on a line of its own when the heartbeat no longer
lists it, and not under escalations.

A marker and an unreadable sidecar can both be on disk for one story, and the marker wins
the render, so an `unpromoted` block is worth one directory check before you say that
nothing is pending for the story.

**A story that still owes its gate evidence commit says so on its row.** When a repo commit
hook rejects the gate's evidence commit in a way the gate may not answer, the gate
escalates the story as `evidence-commit-rejected` and writes `.evidence-owed-<story_id>`
beside the sidecar, listing the paths it left staged. `/ucg-resolve` deletes the sidecar
when it closes that escalation and leaves the marker, which a resume removes once it has
made the commit, or once it finds the listed paths committed already, by the operator or
by a run that stopped between its commit and that removal. The story renders under
stories as `gate evidence commit owed when its marker was written, after a commit hook
rejected it: a resume makes the commit, or removes the marker when it finds the paths
committed already`, with the marker's name and its paths, on that story's row, or on a
line of its own when the heartbeat no longer lists it. Report the story as advanced at its
gate with its evidence commit owed when the marker was written: while its
`evidence-commit-rejected` block still renders under escalations, `/ucg-resolve` closes it
first, and once the block is gone one resume of the run makes the commit, or finds it made
and removes the marker without one. The render does not read git, so it does not say
whether the paths are still staged. While this line renders the Epic is not finished, even
when every story reads `done` and escalations read `n/a`: it is the state in which
`drive_epic.py` stops `evidence-owed` rather than `all-done`.

**A story that owes a re-gate says so on its row too.** When `/ucg-resolve` closes an
`operator-evidence-owed` escalation, it deletes the sidecar and writes
`.regate-<story_id>`, holding `sha=` the assessed commit and `decision=` the closed id, and
the gate deletes that marker once the story's next verdict is logged. Until then nothing
renders under escalations for the story, and a row the heartbeat still lists keeps the
verdict that escalated it, so the story renders under stories as `re-gate owed: its
operator-evidence-owed escalation was closed, and no gate verdict was logged since`, with
the marker's name, its `sha=` and its `decision=`, on that story's row, or on a line of its
own when the heartbeat no longer lists it. Report the story as waiting on a gate the next
resume of the run runs: while the `sha=` commit is still `HEAD`, the resume re-gates that
commit against the operator's records, and once a later commit has moved `HEAD` past it
those records are stale and the resume routes the story as if the marker were absent. The
render does not read `HEAD`, so it does not say which of the two holds.

## Optional diff-viewer affordance

When `hunk` is on PATH, each story that recorded a baseline commit gains copy-paste
`hunk show <commit>` lines, so a reader can go straight from a story row to its diff:
one line per commit in the story's range (its implementation commit, the gate's test
backfill commit when automate made one, and the gate's evidence commit) when the
repository is readable, else one line for the story's
recorded end commit, or for its baseline when no end commit was recorded. When it is not on PATH, nothing about it is rendered and the render is otherwise
unchanged.

It is an affordance, never a dependency, and it is confined to stdout. The probe's result
never reaches an artifact: the run's gate artifacts and its headless envelope are
byte-identical whether or not the viewer is installed.
