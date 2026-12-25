---
name: ucg-resolve
description: Decide-surface for a blocked or escalated ultracode-goal run. Reconstructs every pending decision from on-disk artifacts alone - the typed escalation sidecars, the single preflight RED sidecar, the deferred-work ledger's decision rows, and the pending stops at the limit on failed rounds - walks them in one guided pass, records each answer, applies what a close resolves, and hands control back to the existing resume. Use when an operator returns to a run that stopped, asks what is pending or what still needs deciding, wants to answer a preflight RED so it does not re-fire at the next preflight, or runs `/ucg-resolve`.
---

# UCG Resolve

## Overview

`/ucg-resolve` is where an operator answers what a stopped run is waiting on. It
reconstructs the pending decisions from artifacts alone, walks them in **one** guided
pass, writes the answers down, applies what an answer resolves, and then hands control
back to the resume the module already has.

The loop only counts as closed if an answer given here is not asked for again. So a
decision resolved at this surface is consumed by the next preflight's semantic
intervention scan and does not re-fire. That consumption lives in
`{ucg-root}/references/preflight.md`, step 3, and it is the half that makes this skill
more than a note-taker.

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

- This skill ships no `scripts/` or `customize.toml` of its own: the scripts,
  `customize.toml`, and `references/` all live in the **parent `ultracode-goal`
  module**. `{ucg-root}` names that module directory.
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
  run reads and writes).
- The decision log is canonical memory: record each answer and the disposition applied to
  it as you go. It lives in the run's own folder,
  `{project-root}/_bmad-output/ultracode-goal/<run folder>/.decision-log.md`: the module's
  default runs root, which no `customize.toml` scalar carries. Write to the folder whose
  Epic the enumerated artifacts belong to; ask the operator when more than one could be it,
  and when none exists append nothing rather than create a stray log. Append to it with
  Write/Edit, never a Bash heredoc, as section 3 says, which also covers a log too large to
  Read.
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

## First step: end the run in its own window

In a run's own window, the session that launched a run, the first step is the run-end
call, made before any pending decision is read and before any answer is asked for, taken
or recorded:

```
<start path> -I -S -B {ucg-root}/scripts/run_launch.py --end
```

Where this session has no open run the call changes nothing and exits 0, so make it
wherever you cannot tell whether this window is a run's own. Make it from inside the
project's checkout. It prints one JSON object: show the operator its `way_out` line as
printed, and do not follow it at the hand-back, whose resume is a new launch (section 4).
When it is refused or exits non-zero, make it once more, a refusal under
`G-kernel-form-04` waited out first; when that fails too, take no answer in a run's own
window: show the operator what the call printed, and ask for the pass in a new Claude
Code session. In a session that launched no run, say what it printed and go on.

One state is the exception. Where no segment folder holds a readable segment record with a
start path, UCG's guard refuses every kernel call but preflight and `resolve_write.py`, the
run-end call among them, and its refusal says so. There, make no run-end call, or no second
one, and go at once to the step the refusal that sent the operator here names: the
broken-state ruling on a pin pair that reads as broken, the pin-break ruling where a pinned
file changed on a sound one. Where the guard refuses that step's call because a story of this
window's own run is open, answer from a new Claude Code session.

## On Activation

`/ucg-resolve` normally runs **cold**: the operator arrives at a run that stopped, in a
session that never saw it start. That is the whole point of this surface, so resolve the
scalars before reading any artifact. Run `uv run --no-project
{project-root}/_bmad/scripts/resolve_customization.py --skill {ucg-root} --key workflow`
(on failure, merge `{ucg-root}/customize.toml` →
`{project-root}/_bmad/custom/ultracode-goal.toml` →
`{project-root}/_bmad/custom/ultracode-goal.user.toml`, scalars override / arrays append).

That block also carries the module's three universal defaults, and this entry point takes
**one of them**: load `{workflow.persistent_facts}` (read-only context, and a cold session
is the one that most needs it). Do **not** execute `{workflow.activation_steps_prepend}` or
`{workflow.activation_steps_append}`: those are operator-configured actions belonging to the
autonomous run, and a standalone decide-surface stays side-effect-free apart from the answers
it is here to record. `ucg-formalize` and `ucg-status` state the same split, so the three
sub-skills agree on what the shared override file reaches.

If a scalar cannot be resolved, do not pass an unresolved `{…}` token to a path: say
which scalar failed and stop. A decision surface rooted at a path nobody resolved would
enumerate some other run's pending work, or none at all, while looking exactly like a
real answer.

## A step whose answer `resolve_write.py` records

`{ucg-root}/scripts/resolve_write.py` is the one writer of the step log and of the records
an attended step writes. It writes a step's records, then the step-log entry that names
them, and a record no entry names counts for nothing. Each step this script records names
its kind, and eight have a kind so far, the pin break, the boundary declaration, the
broken-state ruling, the tip ruling, a preflight RED's close, the grant of more rounds, the
amendment close and the planning-change close below: the answers of the pending decisions go
where section 3 says. For a step that has a kind:

1. Write the operator's answer word for word, with the Write tool, to
   `.resolve-answer.txt` in the run's own folder, or in
   `{workflow.implementation_artifacts}` where there is no run folder. Where a refused call
   left that file there, read it first, then write the new answer over it: the Write tool
   refuses a file this session has not read.
2. Make this call, alone:

```
<start path> -I -S -B {ucg-root}/scripts/resolve_write.py --kind <the step's kind> --answer-file <that file>
```

Make the call only in the kernel start form, never in the first-launch form Conventions
gives, and only from an interactive session, the one the operator answers in: never
through a subagent, never through a headless call (`claude -p`), and never by keys sent to
a terminal pane. The answer reaches the script in that file alone, never on its standard
input and never as an argument: the guard lets through no kernel call that holds a
redirection, a pipe, a heredoc or a line break.

Make it from inside the project's checkout. On a repository a launch pinned, UCG's guard
refuses this call from an agent and from a headless run's session: an attended session
answers then, and makes the call itself. It refuses it too while this session's own run is
in the middle of a story: make the call of the first step above, which ends the run and puts
the story's outcome on record, then this one again, or answer from a new Claude Code
session.

Exit 0 prints the step-log entry: log it to the decision log and delete the answer file.
Where it exits 0 with a line on stderr that says that the bytes after the step log's last
whole entry decide nothing, show the operator that line too: a decision they added there by
hand is not on record.
Any other exit recorded no decision, unless the line on stderr says that the entry was
written: show the operator that line, keep the answer file, and make the same call again
once what it names is cleared. Where the line says the entry was written, the entry
stands in the step log: never make that call again, which would record the decision twice.

### The segment's one pin break: `pin-break-ruling`

This step is for an operator who asks for it: a pinned input changed inside a segment, and
they want the change now, under the same segment. A segment takes one pin break, at a story
boundary (the guard refuses the call in mid-story), and for two classes only:

- `integrity-defect`: a defect that lets an unchecked tree reach the Epic branch, lets a
  judge input be forged or skipped, moves the Epic branch or a protected branch outside a
  guarded commit or a landing, or lets a P0 criterion defer.
- `stops-every-story`: a defect that stops every story of the segment.

A changed address of the remote the launch recorded is of the class `stops-every-story`: every
story start after a protected branch went forward stops on it until a re-pin records the new
address.

Ask the operator for three things, and choose or word none of them yourself: the class, the
story boundary (the key of the story the break stands after, or their own words where no
story of the segment has closed), and their ruling, on as many lines as they give it. The
answer file holds the three in this form:

```
class: <class>
boundary: <story boundary>
<the operator's ruling>
```

Then make the call above with the kind `pin-break-ruling`. It writes the step-log entry and
no other record: the next UCG run's preflight writes the new pin under the same segment. It
opens a new segment instead where the launch of this one never completed, or where a boundary
declaration or a broken-state ruling waits beside the pin break: that segment's pin covers
every change, so the pin history gets no entry of the pin break, and the ruling stays in the
step log, whose entries since the last pin that launch prints.

Exit 2 names the form and the two classes: ask the operator for what is missing, write the
answer in that form and call again. Where the line on stderr says that the segment has had
its one pin break, that its pin breaks cannot be counted, or that the step log holds a
pin-break ruling no launch has consumed, do not make the same call
again: show the operator that line, which names the way out.

### The end of the segment: `boundary-declaration`

This step is for an operator who asks for it: they want the current segment to end here, at
a story boundary, and the next run to go on in a new one. Before you ask for their words,
tell them what it does:

- It records the boundary summary as it reads now, the sprint status's rows, a closing entry
  and how many stories of the segment are gated, and then the step-log entry.
- The next UCG run's preflight launches the new segment, which pins the files as they stand
  then. A pin-break ruling that no launch has consumed yet is consumed with the declaration,
  and the pin history gets no entry of it.
- A segment with fewer gated stories than its UCG release asks for is marked `short`. It
  ends all the same.

Ask the operator to declare the boundary, and word nothing yourself: the answer file holds
their words as given, in no set form. Then make the call above with the kind
`boundary-declaration`. Exit 0 prints the `boundary` entry beside the step-log entry: tell
the operator the two counts it holds, and whether it is marked `short`.

The script refuses the declaration while the run of another open session is in the middle of
a story, the session you left for a new one included, and its line on stderr names that run.
It refuses too while an integrity incident of a branch is open, which the operator accepts
through the tip ruling below first, and while the latest story start could not judge a move of
a branch, or judged no branch at all: its line names the way out, and the run makes that story
start again before the declaration. Where the line says that a declaration stands already, or that a launch is due,
do not make the same call again: show the operator that line, which names the way out.

### A broken pin: `broken-state-ruling`

This step is for an operator a refusal sent here for it, where the pin library reads the pin
as broken: two pin copies or two pin-history copies differ, one is absent or does not read, or
pin copy 1 names the folder's old place, after a move or a copy of the repository folder.
First write `stands:` alone to the answer file and make the call above with the kind
`broken-state-ruling`. It records nothing, exits 2, and prints what each of the four files of
the pin holds, the copy names it takes and, after a move or a copy, the old state root with
the kinds of records left there and the runs still open there. Show the operator that text as
printed and ask which pin-history copy's opt-in set stands; choose none yourself. The answer
file then holds their choice, and their own words where they give some:

```
stands: <copy>
<the operator's words>
```

Then make the call again. It writes the step-log entry and changes no file of the pin. The
next UCG run's preflight opens a new segment, writes a new pin, keeps each old pin-history
copy it would write over under a dated name and starts both afresh from that set; what the
old state root holds
stays there, and the new segment reads none of it. No second ruling is appended by hand after
a launch of the first one stopped part-way: the next launch takes the last ruling, and records
the old pin-history copies as they stand by then, not as the first ruling found them. Where
the line on stderr says that the pin
reads as sound, that a stopped launch left the pair so, or that a ruling waits already, do not
make the same call again: show the operator that line, which names the way out.

In a moved folder whose hook commands name a skill folder that moved with it, the operator
types `rearm.py` in that folder first, in a terminal outside the session, then you answer from
a new Claude Code session opened there. In a copied folder UCG's hook commands name the
original's skill folder until that launch, which arms the skill copy that lies in the folder,
where it holds one: `{ucg-root}` is the original's until then, as Conventions says.

### A branch that moved with nothing to explain it: `tip-ruling`

This step is for an operator a story start sent here for it, with a reason that starts with
`unexplained-tip-move`: an Epic branch the segment's records name, whichever is checked out, a
protected branch, or the copy the last fetch left of one of them on the remote, moved in a way
nothing explains. The start recorded that move as one integrity incident of the segment, and
every later start is RED for it until the operator accepts where the branch stands. First write
`accept:` alone to the answer file and make the call above with the kind `tip-ruling`. It
records nothing, exits 2, and prints each open incident (the ref, the commit it moved from and
the one it moved to, and why nothing explains the move) and the one line the call takes for each
ref.

A reason with that start which says itself that it is no integrity incident is not for this
step: it names its own way out (a `git fetch`, a login, an address put back or a re-pin), and no
ruling clears it. Show the operator that way out, and have the story start made again after it.

Show the operator that text as printed, and tell them what a ruling does and does not do:

- The incident stays counted in the segment's record, whatever they answer.
- The ruling closes no escalation. Where the stopped story has an escalation sidecar, it stays
  open after the ruling, and the next resume still stops at `decision-pending`: that sidecar is
  an item of its own in this pass (section 1), closed as section 3 says.
- The ruling accepts each ref they name at the commit printed for it, the one the latest story
  start found there, and accepts no later move: a branch that moves again is a new incident.
- A ref they do not name keeps its RED.
- They can put a branch back first, by hand, and then have the story start made again. That way
  back is a move too, so the start records it, and the ruling then accepts the commit the
  branch is back at.

Ask which of the refs they accept, and for their own words on it. Choose no ref and no commit
for them, and word none of their answer. The answer file holds one `accept:` line for each ref
they accept, as the call printed it, with `none` in the place of the commit for a ref that is
gone, and their words below:

```
accept: <ref> <commit>
<the operator's words>
```

Then make the call again. Exit 0 prints the ruling's record beside the step-log entry, and the
next story start is not RED for those refs. Exit 2 prints the same list, and last what the
answer lacks: ask the operator for that. Where it says that the latest story start found the
branch at another commit, change no commit to make the answer fit: have the story start made
again first, which records where the branch stands, and show the operator the new list. Where
the line on stderr says that the segment holds no open incident, do not make the same call
again: show the operator that line.

The same step answers a story start whose reason starts with `lost-tip-record`: the segment's
tip record, which holds where each branch stood and which stories started, is gone, does not
read, or no longer opens with the entry the segment's launch wrote. Every story start is RED
for that until a ruling writes the record anew. Make the same first call, with `accept:` alone.
It records nothing, exits 2, and prints why the record is lost and one line for each ref, with
the commit it stands at now: the Epic branch the segment was launched for, each protected
branch, each other Epic branch that is there of a run launched in the segment, the branch
checked out where it is an Epic branch, and the copy the last fetch left of each. Show the
operator that text as printed, and tell them what this ruling does and does not do:

- It accepts whatever those branches did while no record could tell. A branch they want put
  back goes back first, by hand: then make the first call again, for the new list.
- It takes a line for every ref, as printed. One left out, or a branch that moved since the
  list was printed, has the answer refused, with the new list.
- Nothing is taken over from the lost record. Its story starts count nothing, neither for a
  story's failed rounds nor for the segment's gated stories, and the open incidents and the
  remediation commits it held are told nowhere any more.
- What stands in its place is moved aside in the same folder and never deleted: `kept`, in what
  the call prints, is the name it has then.

Ask them whether they accept the whole list, and for their own words on it. The answer file
holds every line as printed, and their words below. Exit 0 prints the new record's entry beside
the step-log entry, and the next story start goes on, with one line that says that the story
starts of the lost record count nothing. While the record does not read, the guard refuses this
call from a session whose own run is open, whatever story it is on: answer from a new Claude
Code session then. Where the line on stderr says that the launch of the segment did not
complete, do not make the same call again: show the operator that line, which names the launch
that is due.

### A preflight RED's close: `red-close`

This step records the `close` of a preflight RED (section 3): preflight drops a RED only
where a RED close in the step log names its `id`, never on a `close` in `.decisions.json`.
Read the `id` off the RED's entry in `.preflight-reds.json`, as section 1 says, and ask the
operator for their answer to it; word none of it yourself. The answer file holds the two in
this form:

```
red: <the RED's id>
<the operator's answer>
```

Then make the call above with the kind `red-close`. It writes the step-log entry, which
names the RED under `red_id`, and no other record, and changes no file under
`{workflow.implementation_artifacts}`. Then re-apply the override, as section 3 says, with
`red_ids.py --from-sidecar`: it drops the RED from `.preflight-reds.json`, and the next
preflight's scan does not raise it again.

No close drops an integrity RED, a finding of a story start of one of these kinds, each with
what ends it: `pin-mismatch` (the input restored as it was, or a re-pin), `damaged-pin` (the
pin's files restored as they were, or a broken-state ruling and the launch after it),
`hook-silencer` (what keeps UCG's hooks from running taken away), `unexplained-tip-move` (a
tip ruling, or a readable code host), `changed-run-record` (a run launched from a new Claude
Code session) and `lost-tip-record` (a tip ruling, or the segment launch that is due). The
call refuses a close of one, exit 2, and names what ends it, which you tell the operator;
preflight ignores such a close all the same. Exit 2 also names the form, where the first
line names no RED id or no answer follows it: ask the operator for what is missing, write
the answer in that form and call again. Where the line on stderr says that the step log
closes that RED already, do not make the same call again: re-apply the override, which drops
it.

On a repository no segment launch has pinned, UCG's guard writes no handoff slot for this
call, so the script refuses it: a RED raised there, by a preflight whose segment launch a
mechanical blocker held, can be closed only once a later preflight's segment launch has
pinned the repository.

### More rounds for a story at the limit: `failed-round-grant`

This step answers a pending limit stop, which section 1 lists: a story that stopped at
`max_failed_rounds` failed checks in a row. One grant answers one stop, and a stop of another
reason takes none: the line its start printed names its ways out. Tell the operator what a
grant does: the story's next start counts its failed rounds from 0, so a grant allows as many
more failed checks in a row as the limit, three with the limit at 3, the last of which stops
the story again. The choice is theirs, between the grant and the choices an escalation has:
pick none for them and word none of their answer. A stop they do not grant stays pending,
whatever becomes of its sidecar, and with the sidecar gone the story's next start stops at the
limit again, unless something else restarted its count.

Take the story's key and the stop's `stop_sha256` from the listing. The answer file holds the
three in this form:

```
story: <story key>
stop: <the stop's sha256>
<the operator's answer>
```

Then make the call above with the kind `failed-round-grant`. It writes the step-log entry,
which names the story under `story` and the stop under `stop_sha256`, and no other record.
Once the call has written the grant's entry, and only then, close the sidecar the stop was
shown with, where it has one: record its `close` in `.decisions.json` under the sidecar's own
`id`, which the id layer prints from the sidecar's own fields (section 1), then delete that
sidecar. Where the call wrote no entry, do neither. A grant closes its item, whether or
not the stop has a sidecar.

Exit 2 names the form: ask the operator for what is missing, write the answer in that form and
call again. Where the line on stderr says that the stop is not one that is pending, do not
make the same call again: show the operator that line, and make the listing of section 1 again.

### The closes that restart a story's count: `ac-amendment-close`, `planning-change-close`

This step is part of the `close` of an escalation, in the order section 3 gives:
`ac-amendment-close`
for one of the kind `ac-amendment-needed`, `planning-change-close` for one of the kind
`planning-change-needed`. Its entry restarts the story's count of failed rounds, so the story
has the whole limit again. Word none of the operator's answer. The answer file holds it below
the story's key, the `<story_id>` of the sidecar's file name:

```
story: <story key>
<the operator's answer>
```

Make the call above with that kind: the script refuses the entry unless the story's sidecar is
there, reads, is open and holds the kind that close answers. The call writes the step-log
entry, which names the story under `story`, and no other record, and leaves the sidecar where
it is.

Exit 2 names the form: ask the operator for what is missing, write the answer in that form and
call again. Where the line on stderr says that there is no such sidecar, that it holds another
kind or that it is closed already, do not make the same call again: show the operator that line.

On a repository no segment launch has pinned, UCG's guard writes no handoff slot for this
call, so the script refuses it: an escalation an earlier release left there can be closed only
once a segment launch has pinned the repository. That pin comes from resuming the run: the
resume's preflight check launches and pins, then the resume stops at `decision-pending`, and
this close can be made.

## 1. Enumerate the pending decisions

This surface applies answers and clears artifacts, so it is for a run that has **stopped**.
An operator who only wants to know what is pending gets that from the read-only
`/ucg-status`, but for a limit stop with no sidecar, which only the listing below shows; begin
this pass only when they are here to decide.

Three sources, all on disk, and the listing of the pending limit stops below them. Read these
and nothing else. The run's transcript is gone, and anything not written down is not a pending
decision this surface can honor.

1. **The typed escalation sidecars**: `{workflow.implementation_artifacts}/escalation-<story_id>.json`,
   one per escalating story, each a single object with the four string fields `source`,
   `kind`, `decision_needed`, and `evidence`. A sidecar left pending by an earlier run is
   genuinely still pending: the arming step deliberately does not purge `escalation-*.json`,
   so a decision an operator chose to leave open survives to this pass.
2. **The preflight RED sidecar**: `{workflow.implementation_artifacts}/.preflight-reds.json`,
   shape `{"reds": [...]}`. **One** file holds the REDs the last preflight left pending, from
   whichever Epic ran it (section 2 says what that means for an entry no RED carries). There
   is no second RED sidecar and no per-story one: a per-story or per-run RED file would carry
   an id that changed between scans, and an id that changes cannot carry an answer forward.
3. **The deferred-work ledger**: `{workflow.deferred_work_path}`, restricted to its
   `decision:` rows. Those are the rows whose `source` column reads `decision` (as opposed
   to `gate` or `code-review`) **and** whose `status` is still `open`; a row already marked
   `resolved` is not a pending decision. The ledger is a markdown table per Epic: read
   **every** table, not just the first (earlier runs' parked work sits under the earlier
   headings), locate columns by header **name** rather than by position, and let a malformed
   or bullet-list ledger yield no rows here rather than a crash: the same three properties
   the in-repo reader has (`{ucg-root}/scripts/status_render.py`, `ledger_rows()`).

**The pending limit stops** are listed by one more call, made alone and from the same session
and checkout as a call that records an answer:

```
<start path> -I -S -B {ucg-root}/scripts/resolve_write.py --pending-limit-stops
```

It records nothing, and prints one JSON object whose `pending_limit_stops` holds each story's
latest stop at the limit on failed rounds that no grant names, that no counted fix round
followed and after which the story's count did not restart, read from the records of the
story starts: its `story`, its `stop_sha256`, the
`count` of failed rounds, the `limit`, the `loop` that sent the story back (null where its
start named none), the `segment` and the time. Each stop it prints is a pending item, with a
sidecar or without one: offer the operator the grant for it, the step above
(`failed-round-grant`). A stop and the story's sidecar whose `decision_needed` holds that
stop's `stop_sha256` are one item: show it once, as that stop, beside what the sidecar holds.
A stop with no such sidecar is an item of its own, and its grant has no sidecar to close. A
sidecar of the kind `failed-round-limit` whose `decision_needed` holds the `stop_sha256` of no
stop it prints is an item like any other sidecar, and no grant is offered for it.

A stop is pending while this call prints it, whatever `.decisions.json` holds. One of the two
closes above restarts its story's count, so the call prints that story's stop no more. Where
it exits 0 with a line on stderr that names a segment it passed over, show the operator that
line too: which stops of that segment are pending is not known. Where the call
is refused or exits non-zero, show the operator the line it printed and say that the pending
limit stops are not known: that is never an empty list. On a repository no segment launch has
pinned, the script refuses this call too, and no stop is pending there, since a story start
records none before that launch.

**A branch that moved, or a lost tip record, is pending too** where a story start stopped on
one: the decision log, or the stopped story's sidecar, holds a reason that starts with
`unexplained-tip-move` or `lost-tip-record`. No artifact of the three above lists the open
incidents. The first call of the step `tip-ruling` above does, with `accept:` alone in the
answer file: it records nothing and prints each one, or says that the segment holds none. Make
it wherever a story start stopped on such a reason, and present what it prints as one item, with
the ruling as its answer. A sidecar of that story is an item beside it.

**Every pending item is keyed by a stable `id`**, but a limit stop with no sidecar, which its
`stop_sha256` names, and a branch that moved, which its ref and its two commits name.

**For a preflight RED, read the `id` off the sidecar entry, never re-derive it.** Each
entry in `.preflight-reds.json` carries its own minted `id`, written there by the preflight
that found it (`{ucg-root}/references/preflight.md`, step 3). The id is a pure function of
the decision (its `kind`, the bare artifact path, and a digest of the wording) so a RED a
later scan restates unchanged **inherits its existing id**, and the value on the entry is
the same one the next preflight derives for that finding; a reworded decision derives a new
id and is asked again. Re-deriving your own by hand would be guesswork against a recipe run
by a different session: the moment your version and the derived one diverge, the `close` you
record names an id no scan ever produces, the RED stands, and the run blocks forever on a
question the operator already answered.

**For a typed escalation sidecar, ask the id layer for the id**. That file is hard-capped
at four fields and cannot carry one, so its id is derived rather than read:

```
<start path> -I -S -B {ucg-root}/scripts/red_ids.py --mint-one <kind> <artifact path> <decision_needed>
```

For a sidecar the three arguments are its own `kind`, `source` and `decision_needed`
fields, each passed verbatim: `<artifact path>` is the sidecar's `source` field, its
`:line` suffix and all (the id layer strips it), never the path of the sidecar file
itself. Pass `<decision_needed>` as one shell word, with each run of whitespace in it,
line breaks included, written as one space: the guard refuses a kernel call that holds
a line break, even inside quotes, and the id layer folds each such run to one space
before it digests, so the id is the same. The resume also reads a close keyed by the sidecar file's own path as closed,
since earlier passes keyed some that way, but never key an answer by an id minted from
that path: section 2 mints those ids only to recognize an entry already recorded.

It prints the id and touches nothing. **A ledger `decision:` row is keyed by the same
call** (kind `decision`, the ledger path, and the row's reason, its whitespace written
as for `<decision_needed>`) because the row's own
`id` column is unique only within its Epic heading, so `d1` under one Epic and `d1` under
another would key to a single entry in a project-wide `.decisions.json` and one answer
would silently suppress a decision the operator was never shown.

**Never derive an id by hand at any of these surfaces.** The id is the join key between
this session and a preflight that ran days ago or will run days from now, and a value two
model invocations have to agree on by hand is a value they will eventually disagree on. One
implementation mints it; every surface reads it.

Every minted form keeps **line numbers excluded**: the scan reports `source` as
`<artifact path:line>`, and the id layer strips that `:line` suffix before deriving
anything, so an id is never minted from the raw `source` value. Why the recipe is shaped
that way, including the digest that keeps two findings of the same `kind` in one artifact
apart, lives in `{ucg-root}/references/preflight.md`, step 3, and in
`{ucg-root}/scripts/red_ids.py`.

## 2. Walk them in one guided pass

Present the enumerated decisions **once**, in one ordered pass, and take an answer for
each. For every item show its `kind`, the artifact it came from, and the exact decision
needed: the same three facts the artifact already carries, so the operator is reading the
run's own record rather than a summary of it.

Do not re-open an item whose `.decisions.json` entry carries an `action` of `close`.
Re-asking a question the operator already **resolved** is the exact failure this surface
exists to remove. That rule is for an escalation sidecar and a ledger `decision:` row. A
preflight RED is pending while `.preflight-reds.json` carries it, whatever `.decisions.json`
holds for its `id`, a `close` an earlier release recorded there included: preflight drops a
RED only on a RED close in the step log, so a RED closed in `.decisions.json` alone is raised
again, and this pass asks it again.

An entry recorded with `action` `defer` is the opposite case: it is a parked question, not
an answered one. Present it again while an item this pass enumerated carries its `id`, and
replace its entry in place when the operator decides it, carrying its answer forward
(section 3). Suppressing a deferred item would deadlock the run outright: `defer` clears
nothing, so the next preflight still blocks on that RED
(`{ucg-root}/references/preflight.md`, step 3, drops only the REDs a RED close in the step
log names), while this surface, the only one that can answer it, would never ask again. The
scan blocks forever on a question the operator is no longer offered.

An entry with no `action`, or with an `action` that is neither `close` nor `defer`, is
pending as well while an item this pass enumerated carries its `id`. An earlier version of
this surface wrote some entries that way, and preflight drops none of their ids, so that
item's question stays open. Present it again, as you present a deferred one.

**An item carries an entry's `id` only on an exact match, as written.** A RED carries the
`id` on its `reds` entry, and a ledger `decision:` row the id the id layer printed for it.
An escalation sidecar carries the id the id layer printed from its own fields, and one
more for each spelling of the sidecar file's own path the resume reads a close by
(`_sidecar_ids` in `{ucg-root}/scripts/preflight_check.py`): its path relative to
`{project-root}`, its absolute path, that absolute path with its folder's symlinks
resolved, and the resolved path relative to `{project-root}`, each written with forward
slashes and, on Windows, with backslashes too. Ask the id layer for each of those with the
sidecar's own `kind` and `decision_needed`, its whitespace written as section 1 says. Mint them only to recognize an entry already
recorded, never to key an answer: an entry keyed by any of them belongs to that sidecar's
item.

When an item you present already has an entry, show its `answer`, and each earlier answer
its `history` holds (section 3), beside the decision needed. Such an answer can hold the
operator's whole ruling: they decide on the record as it stands, and may find it already
answers the question.

**An entry no enumerated item carries is orphaned, not pending.** That is an entry whose
`action` is anything but `close` and whose `id` no item of this pass carries: none of the
three sources holds its question at this pass, so there is no item to present it with.
List the orphaned entries after the pending items, apart from them, each with its `id`,
its `answer` and each earlier answer its `history` holds, and ask nothing about them; the
record keeps each one as it stands. Say beside that list that a later preflight can raise
an orphaned entry again and block on it. `.preflight-reds.json` is one project-wide file
that each preflight replaces, so it holds only the REDs of the last preflight, from
whichever Epic ran it: a RED one Epic's preflight raised can be gone from it after another
Epic's preflight, while that first Epic's next preflight can raise it again. An orphaned
entry whose `id` a later RED, sidecar or ledger row carries is pending again at that pass,
which asks it.

**When a source could not be read in full, call nothing orphaned.** That is an unreadable
`.preflight-reds.json`, an escalation sidecar that cannot be read or whose fields no id can
be minted from, or a ledger on disk that cannot be read, or is malformed or a bullet list,
so it yields no rows here. In that case present every entry that is not a `close` as
pending, with its `id`, its `answer` and its `history`, since an id that source would carry
cannot be ruled out.

## 3. Record the answer, then apply its disposition

Every answer lands in `{workflow.implementation_artifacts}/.decisions.json` but a preflight
RED's `close`, which the RED-close step above records in the step log, and the answer to a
limit stop with no sidecar: its grant stands in the step log, and any other answer in the
decision log alone. The grant of a stop with a sidecar, and the `close` of an
`ac-amendment-needed` or a `planning-change-needed` escalation, stand in both. The file's
shape:

```json
{"decisions": [{"id": "<the pending item's stable id>",
                "answer": "<what the operator decided, one line>",
                "action": "close|defer",
                "history": [{"answer": "<an answer this entry replaced, verbatim>",
                             "action": "<that answer's action, when it had one>"}]}]}
```

**Write the file read-modify-write, keyed by `id`.** Read any existing `.decisions.json`
first, merge this pass's answers into its `decisions[]` (a new answer for an `id` already
present replaces that entry and carries its answer forward, as the next paragraph says;
every other entry is preserved untouched), and write the whole
array back. The fence above is the shape of the *document*, not a licence to emit only this
pass's answers: a plain overwrite would discard every answer recorded by an earlier pass,
including the `close` entries the resume reads to keep answered escalations closed. Those
decisions would silently return as pending and re-block a run the operator already
unblocked.

**A replacement never drops an earlier answer.** When a new answer replaces the entry for
its `id`, the new entry carries that entry forward in `history`: copy the replaced entry's
`history` list as it stands, then append the replaced entry itself, with every field but
`id` and `history` copied verbatim (its `answer`, and its `action` when it had one). When
the file holds more than one entry for that `id`, carry each forward, in file order, and
write one entry in their place. Leave `history` off an entry that replaced nothing. A pass
that only parks an item records one line, while the entry it replaces can hold the
operator's whole ruling: a plain replacement would erase that ruling, and nothing in the
pass would report the loss. Every reader of the file but one keys on `id` and `action` alone
(`{ucg-root}/scripts/red_ids.py`, which preflight and the resume read it through), so
`history` changes no suppression. The one is the gate's re-read of rulings at the start of
each cycle (`{ucg-root}/references/gate.md`, "An owned `gate-gap:` line is not this
story's to close"), which reads the `answer` and the `history` of each `close` entry and
applies only the latest ruling for each line or AC: a later return or reassignment
replaces an earlier one.

**If an existing `.decisions.json` is unreadable, unparseable, or parsed but missing a
list-valued `decisions`, stop: do not overwrite it.** Say which file failed and why. This
is the fail-closed twin of the rule the resume already applies to the same file (an
unparseable record closes nothing): here the file is the operator's
accumulated answers, so writing over one we could not read would destroy the record rather
than merely ignore it.

Name the way out in the same breath, because this stop otherwise blocks the only surface
that can unblock the run: the **operator** repairs the file, or moves it aside (to
`.decisions.json.corrupt-<timestamp>`, say), and a fresh pass then starts a new record.
Say plainly that moving it aside discards every answer it held, so an escalation sidecar
left on disk that one of its `close` entries closed reads as pending again, and blocks again. This surface never repairs,
moves, or deletes the file itself: recovering a corrupt record is a judgment call about
which answers are still trustworthy, and that belongs to the person who gave them.

The two dispositions are genuinely different things, not two names for one:

- **`close`**: the decision is made. Apply it immediately, record the entry, and clear
  the artifact that carried it. For a preflight RED, record the close through the RED-close
  step above (`red-close`), never as a `.decisions.json` entry: it takes effect only through
  the step log. Then re-apply the override through the id layer with `<start path> -I -S -B {ucg-root}/scripts/red_ids.py --from-sidecar
  --impl-artifacts {workflow.implementation_artifacts}`, which removes it and records the
  closed id in the sidecar's `resolved` audit list. Where the RED already has an entry in
  `.decisions.json`, a `defer` say, replace that entry in place with one whose `action` is
  `close` and whose `history` carries the earlier answers: no reader honours it for a RED, and
  no later pass lists it. For the other two sources, delete the
  answered typed escalation sidecar, or mark the ledger row resolved. Clearing the RED sidecar is
  **entry-level removal, never deleting the file**: it holds the REDs nobody has answered
  yet, and deleting it would discard every one of them. Let the script do that removal
  rather than editing the file by hand: it is the component that owns these ids, and a
  second writer hand-editing the registry is how the id an answer is keyed to goes missing. Leave the raw
  `.escalation-<story_id>.md` marker alone: it is an earlier release's Stop hook's
  record that a story's turns reached `max_turns_per_story`, not an escalation, and no close answers it.
  **Closing a `budget-overrun` escalation leaves that story's turn counter alone.** No run
  writes that kind now: only a sidecar an 8.x release left open carries it. Record the
  operator's answer, delete only the sidecar, and leave
  `{workflow.implementation_artifacts}/.budget-<story_id>.json` as it is: the count is a
  record, and no story start, resume or gate reads it to decide anything.
  **Closing an `operator-evidence-owed` escalation needs the evidence on disk.** Read the
  live results file its `decision_needed` names and confirm a `status` `pass` record for
  every AC it lists, made at the commit it names. Those are the story's
  `**Gate-ability:** operator-evidence` ACs; a plain `operator` tag is work the dev agent
  builds, never evidence this close waits on. If one is missing, say which and record
  `defer`. An AC the operator moves out of the story in writing needs no record, and the
  close waits for the move instead: the story file must carry it in the moved-AC form
  (`{ucg-root}/references/gate.md`, "A moved AC leaves the story's list"), its number
  starting no item under `## Acceptance Criteria` and a note under an H2 heading of its own
  after that section naming that number, the owner and the ruling. Until it does, record
  `defer`. When it does, write `{workflow.implementation_artifacts}/.moved-<story_id>`,
  one line per AC it moves, opened by its `AC-<n>`, `AC-<n> to <owner> per <ruling>`,
  adding to any lines already there, and an `oracle=<absolute path>` line for each oracle
  source the operator edited with the move (a relative one resolved against
  `{project-root}`, and only a path inside the work tree `git rev-parse --show-toplevel`
  prints); log each open `gate-gap:` line on the moved AC again, under the story's key,
  with `owned-by` the same owner per the same ruling; and log the move in the story's
  `.decision-log.md` entry as a `moved:` line, which records it for a reader and which no
  step reads. A written return of a moved AC to the story is applied here too, as
  `{ucg-root}/references/gate.md`, "A moved AC leaves the story's list", says: its line
  leaves the record, and the record goes once no AC line is left. A decomposed child's AC
  is not moved this way: it lives in its parent's story file, which is never edited and
  which every sibling reads; record `defer` and propose a re-plan of the split instead. An
  escalation whose `decision_needed` opens with "The moved-AC check refused (exit 1)"
  closes, its moved ACs owing no record, only once the operator states in writing that
  each source it names no longer lists the AC for this story and you have added each
  source they edited inside the work tree to `.moved-<story_id>` as an `oracle=<absolute
  path>` line, or once they return the AC in writing; until then record `defer`. One that
  opens with "The moved-AC check refused (exit 2)" closes at once when it is the story's
  first exit-2 refusal at that commit; when it says one came before at that commit, it
  closes only once the operator confirms in writing that trace can write its files there,
  and until then record `defer`. One that opens with "The operator-evidence check could not
  read trace's coverage matrix" lists no AC and waits on no record: it closes at once when
  it is the story's first such escalation at that commit, and the re-gate it owes runs
  trace again, since the gate moved that cycle's trace files aside; when it says one came
  before at that commit, it closes only once the operator confirms in writing that trace
  can leave a coverage matrix the check can read there, with what its `evidence` names
  fixed, and until then record `defer`.
  An AC the escalation names as partly recorded, with the
  ids of the records TEA
  already counted for it, closes only on a `pass` record at that commit whose `id` is not
  among the ones the escalation names, or on the operator's written narrowing or move of
  the AC: the records already counted are not enough, since re-gating them changes
  nothing. This surface never writes a record itself: the operator is its producer
  (`{ucg-root}/references/gate.md`, "Operator evidence is a recorded live result"). A
  ruling that narrows or moves the AC is the operator's story edit: record it, naming each
  AC a move retires, then close.
  **That close also writes the story's re-gate marker.** Write
  `{workflow.implementation_artifacts}/.regate-<story_id>` as two lines, `sha=` the
  assessed commit the sidecar names (in full, as `git rev-parse` prints it) and
  `decision=` the id you closed, then delete the sidecar as for any close.
  The marker is the re-gate entry. While its `sha=`
  names `HEAD`, the resume's `--assert-armed` call routes the story `gate-owed`, so it
  re-enters at Stage 5 to re-gate that commit, and is never re-driven from step 0, where
  a commit past the assessed one would make the records stale (`{ucg-root}/references/execute.md`, the resume rule). The gate
  deletes the marker once the re-gate's verdict is logged.
  **Closing an `evidence-commit-rejected` escalation makes no commit.** Record the
  operator's answer (the hook fixed or reconfigured, or the file it named changed by them),
  then delete only the sidecar. Leave the staged evidence and
  `{workflow.implementation_artifacts}/.evidence-owed-<story_id>` alone, even when the
  answer is to commit as it stands: the resume makes that commit under the gate's hook rule
  and removes the marker (`{ucg-root}/references/gate.md`, "Commit the gate's evidence
  before the next story starts"), on the Epic's last story too, where every row already
  reads `done` and the resume re-enters only for that commit before Finalize.
  **Closing a `coupled-stories` escalation records a proposed move, and the resumed run
  makes it; a re-plan is the operator's own edit.**
  The sidecar proposes moving clauses the earlier story owes to the later story it
  names, which narrows the earlier story's AC, or it proposes only a re-plan, where no
  move fits: the later story is outside the run's scope, the two stories are a pair no
  move applies to (a decomposed child beside a story that has a file, or children of two
  parents), or an AC between two decomposed children holds a clause no run measured
  (`{ucg-root}/references/execute.md`, "Two stories green only together"). When the
  operator approves a proposed move, as proposed or
  reworded, write the sidecar's `decision_needed` verbatim into this answer's
  `.decision-log.md` entry, under both story keys it names, beside the operator's answer
  and the id you closed, before you delete the sidecar: once the sidecar is gone, that
  entry is the only copy of the move the resumed run writes into both story files, or for
  two decomposed children into every record of their split (the split record, both child
  rows in `sprint-status.yaml`, the earlier child's ATDD checklist and the later child's
  when it has one). This
  surface edits neither story file and moves no test case: the ruling is the operator's,
  and the resumed run applies it before the earlier story's next commit. An answer that
  re-plans the rows instead (one story in place of the two, or another order) is the
  operator's own edit of `sprint-status.yaml` and the story files: record `defer` until
  they have made it, then `close`. A sidecar that proposes only a re-plan has no move for
  this surface to record or for the resumed run to apply, so whatever the operator rules
  for it is their own edit of those files: record `defer` until they have made it, then
  `close`.
  **Closing a `planning-change-needed` escalation needs the planning change made.** The
  change its `decision_needed` proposes is the operator's own to make, through
  `bmad-correct-course` run attended or by hand, before the close: until it is made, record
  `defer`. This surface makes none of it. That close writes its step-log entry first, by the
  step above (`planning-change-close`): once the entry is written, and only then, record the
  close in `.decisions.json` and delete the sidecar.
  **Closing an `ac-amendment-needed` escalation needs the amended AC in the story file.**
  The gate wrote it because a production signal failed on findings the story's own AC
  prescribes, and the gate has no waiver for a failed production signal
  (`{ucg-root}/references/gate.md`, "A downgrade the story's own AC prescribes is not a
  re-loop"). The amendment is the operator's own story edit: once the story file states the
  amended text of each AC the escalation names, record the ruling and close, and the
  resumed run drives the story again. While an AC it names still reads
  as `decision_needed` quotes it, say which and record `defer`: a resume would drive the
  story to the same downgrade. An operator's written ruling that the finding such an AC
  forces is not prescribed closes it too, in place of the amendment, and the next gate
  re-loops on that finding. Log either ruling in `.decision-log.md` under the story's key,
  where every later gate cycle of the story reads it. A decomposed child's AC lives in its
  parent's story file, which the run never edits and which every sibling reads, so for a
  child the close waits on the parent's story file stating the amended text, the operator's
  own edit of that file. That close writes its step-log entry first, by the step above
  (`ac-amendment-close`): once the entry is written, and only then, record the close in
  `.decisions.json` and delete the sidecar. An amendment keeps the AC's number and its claim, so, unlike a
  move, it retires nothing a sibling reads. This surface never edits an AC itself.
- **`defer`**: the decision is not made yet. Record the entry **without clearing
  anything**. The artifact stays exactly where it is, the item stays pending, and the next
  preflight still blocks on it.

Record each answer and its disposition in `.decision-log.md` as you apply it, with
Write/Edit and never a Bash heredoc. A heredoc puts decision prose (commit and push verbs,
backticked names, apostrophes) into a Bash command string, and the PreToolUse guard's git
gates read that string as commands (`{ucg-root}/references/execute.md`, step 4, gives the
reason). Once the log is too large to Read affordably, do not Read it, since both file
tools refuse a file this session has not Read. Write the entry instead to a new file beside
the log, `{project-root}/_bmad-output/ultracode-goal/<run folder>/dlog-slice-resolve-<n>.md`,
with `<n>` one past the highest number a `dlog-slice-resolve-*.md` in that folder already
carries (`1` when there is none): the name has to be new for every append, or Write finds
the file on disk and asks for the Read again. Then append it in one Bash call, with both
paths in full:
`cat "{project-root}/_bmad-output/ultracode-goal/<run folder>/dlog-slice-resolve-<n>.md" >> "{project-root}/_bmad-output/ultracode-goal/<run folder>/.decision-log.md"`.
Keep the slice rather than deleting it: it is the only copy of the entry if the append is
interrupted. This holds for every entry the pass writes, the coupled-stories entry above
included.

## 4. Hand control back to the existing resume

`/ucg-resolve` defines no resume of its own. Close the pass by stating what closed, what is
still pending, and that anything still pending blocks the run again: at the next preflight,
or, for a limit stop, at the story's next start. A pin-break ruling, a boundary declaration or
a broken-state ruling this pass recorded counts as a closed item, whatever the enumeration
held: hand back, since the resume's preflight check consumes it, and never say of such a pass
that the run stopped for a non-decision reason. Name every
entry this pass replaced, by `id`, with the earlier answer it carried into `history`, so
the operator sees what the record held before this pass. List the orphaned entries apart
from both, by `id`, and say that a later preflight can raise any of them again and block
on it, and that the pass after that preflight asks it. **Hand back
only when the pass closed at least one item, or when the operator asks for the resume**: a
pass that deferred everything hands into a run blocked on the identical items, and an empty
enumeration means the run stopped for a non-decision reason: say so, point at the read-only
`/ucg-status`, and hand nothing back. A pass that found only orphaned entries is not an
empty enumeration, so do not say the run stopped for a non-decision reason: the run can
have stopped on a RED that another Epic's preflight has since dropped from
`.preflight-reds.json`, and its next preflight raises that RED again. Such a pass closed
nothing, so point at the read-only `/ucg-status`, as for an empty enumeration, and hand
back only when the operator asks for the resume.

Otherwise hand back to the resume the module already has, which **routes by the last stage
the blocked run reached**, not by story. Which branch applies is not a detail this surface
may skip, because the two arrive from different places:

- **Blocked at Stage 1 or Stage 2**: epic unresolved, or a preflight RED, which is the
  arrival this skill's own trigger advertises. Re-run **from that stage**, so the hard
  preflight gate is never skipped and the answered RED is consumed by the scan that
  applies the override. Such a run blocked before any story, so it carries no gate
  verdicts and there is no story to re-enter at.
- **The log carries gate verdicts**: re-enter Execute at the first story whose last
  verdict is not advance; advanced stories are not re-run. Within that branch there is
  no other re-entry point: it is not the first story of the Epic, and not the story the
  answered decision happened to name, either of which would re-run stories that already
  advanced, which is precisely what the shipped resume rule exists to prevent. When every
  story advanced and a story's `.evidence-owed-<story_id>` is on disk, the resume drives no
  story: it makes that story's owed evidence commit and goes to Finalize.

After a pass that ended the run in its own window, that resume is a new launch, and no step
of this skill continues a story under the ended run: where the hand-back goes into Execute,
`{ucg-root}/references/execute.md`'s resume rule runs preflight's normal-mode check, then
`run_launch.py`, then the re-assertion sweep.

Either branch **re-asserts**, never rebuilds, the Epic branch, both hooks, the
allowlist, the `.mem-state.json` recall latch, and the in-flight story's baseline marker.
The latch belongs on that list here more than anywhere: this skill is reached from a
blocked run, which removed its latch at its last exit (Stage 6, or preflight step 4's
STOP) with `mem_recall.py unlatch`, so the resume writes a fresh one under its own run
id, never the blocked run's. The baseline marker splits on whether
`.baseline-<story_id>` exists: mid-story it is **re-read, never regenerated** (the story
may already carry commits, and a regenerated baseline silently re-anchors its evidence
range to a mid-story HEAD) while at a story boundary there is none to re-read and one is
written fresh at `HEAD`, which is the half the Execute reference owns.

What this section pins is the routing branch and the re-assert set, nothing further. The
rule itself already lives in `{ucg-root}/references/execute.md`'s resume paragraph and in
the parent skill's Resume paragraph, which are loaded at hand-back time and carry the
current script call and both halves of that split. Where those two and this one ever
disagree, they are the owners and this is the stale copy.

## Scope

This is a decide-surface, not a runner. It launches nothing itself: it reads artifacts,
records answers, applies what a `close` resolves, and hands off. Like the read-only status
view, it targets the **sequential spine**, which is the only execution path.
