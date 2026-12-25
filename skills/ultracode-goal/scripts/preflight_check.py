#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""Mechanical preflight for an UltraCode-Goal epic run.

Plumbing ONLY. This script parses tool versions, inspects git state, checks
file/directory existence, and reads TEA config flags. It reports mechanical
facts plus a `budget` count of mechanical blockers. It does NOT decide whether
to intervene, remediate, or block on semantic grounds — that judgment lives in
references/preflight.md (the LLM). The "auto-remediation then hard-gate"
posture is the LLM's to run; this script only tells it what is
mechanically true right now.

What counts as a mechanical blocker (each adds 1 to `budget`):
  - another Claude Code session that is still open runs another Epic in this
    checkout (`live_run`): the run's launch would refuse beside it, and the
    detail holds the words of that refusal, the ways on among them. It stands
    first, and the two blockers of the tree and the branch below are left out
    while it stands, though `checks` still holds what git said of both: they
    are that run's, and not this one's to clear. It is asked only where this
    call took its handoff slot and knows its `claude` process; elsewhere
    nothing is said of it, and the launch decides. One line on stderr names
    each open run no reading decides, which adds no blocker,
  - the run-history chain does not read (`run_history`), so whether such a
    session is there is not known: the detail names the chain and the way
    out, and the two blockers of the tree and the branch are left out as
    above. A chain that is absent or empty reads as one that names no run,
  - the Claude Code primitives needed for an unattended run are below the
    minimum versions the run depends on (`/goal`, dynamic workflows, auto memory,
    and the hook setting `"onFailure": "block"` that makes a guard which cannot
    run refuse the tool call),
  - no test framework is detected (no playwright/cypress/jest/vitest config,
    no pytest config/conftest.py, and no real package.json `test` script),
  - a story skill the run delegates story creation or implementation to
    (`ucg-create-story`, `ucg-dev-story`, which UCG ships) is not installed
    where Claude Code loads skills,
  - a TEA skill the run's profile (`--profile`, production by default)
    delegates to is not installed there: UCG calls TEA 1.27.x, the release
    BMAD Method 6.12.2 and later install, by its `bmad-testarch-*` names,
  - HEAD has no commit yet (a fresh `git init`, or an orphan branch): the
    operator commits a baseline on the base branch first, because the run never
    makes the commit its Epic branch would start from,
  - the working tree is dirty (a per-green-story commit needs a clean base),
  - the current branch is a protected branch (the epic must run on its own
    branch; an unborn HEAD's branch is read from its symbolic ref).

Reported, never a blocker: `impl_artifacts_tracked`, whether git would track a
file the run newly writes under the impl-artifacts dir (`false` on a project
that gitignores its BMAD output, or keeps that dir outside the repository or
behind a symlink; `null` only when there is no repository). The run's
undo and its acceptance criteria depend on it; its readiness does not.
Nor does it depend on `leftover_gh_rules`, the allow rules of the four `gh`
commands release 8.0.0 asked for that a local settings file still holds: one
member for each such file Claude Code reads here, two in a linked worktree
(`path`, `rules`, and under `unread` why its allow list does not read, `rules`
null then). The report lists them and removes none: that is the operator's to
do, by hand.

`green` is true iff `budget == 0`. A green preflight means there is nothing
MECHANICAL left to clear; the LLM still owns the true-RED hard gate
(undecided architecture/product, unresolvable secrets), which this script
cannot and does not evaluate.

Severity is advisory metadata for the LLM, not a gate. `remediable` flags
blockers the remediation pass can plausibly auto-clear (e.g. scaffold the
framework, branch off, commit/stash) vs. ones that need a human (the Claude
Code version, a broken git repo, an unborn HEAD, a missing UCG story skill,
a missing TEA skill, a live run of another Epic; true-RED items never reach
this script).

Version gates (from the grounded constraints in .decision-log.md):
  /goal >= 2.1.139, dynamic workflows >= 2.1.154, auto memory >= 2.1.59,
  hook onFailure >= 2.1.295 (older versions ignore the key, so a guard that
  crashes, cannot start or times out lets the call through there).

Output: JSON to stdout. Exit 0 whenever a payload is produced (a non-green
preflight is a valid result, not an error). Exit 2 is reserved for invocation
errors where no useful payload can be produced.

The start path: on every run of the default mode, once the launch step has
run, the JSON holds `start_path`, the interpreter start path the current
segment's record holds for the repository `--project-root` lies in, when that
repository holds a pin witness, and `start_path_quoted`, the same path as
`shlex.quote` writes it, with an empty quote pair (`''`) between each
character past ASCII and an ASCII digit right after it
(`start_check.quoted`): the path a kernel-script call names in the kernel
start form. Both are null where no start path is recorded: a project root in
no repository, or in one no launch has pinned, a launch that waits included.
A launch that writes a segment, where its project root, the skill root it
arms from or the start path holds an ASCII digit right after a character
past ASCII, prints one line on stderr naming each such path and the spelling
a kernel call must give it: the guard refuses a kernel call holding such a
pair written together, which bash in a GB18030 locale may read as the start
of one character, and lets the spelled word through.
Where no file stands at the recorded start path any more, the start-time
self-check lets preflight start in the kernel form on the interpreter it
runs on (`lib/start_check.py`): a due segment launch then records a new
start path, and where none is due, or with `--rollup` or `--assert-armed`,
preflight refuses in one line on stderr naming `rearm.py` as the next step,
exit 1.

The segment launch: once `build_report` has returned, the default mode runs
the launch on the repository `--project-root` lies in, never on the one of
the working folder, when that repository holds no pin witness (its first
launch) or its step log holds a boundary declaration, a pin-break ruling or a
broken-state ruling that no launch has consumed, and prints what it returns
under the key `launch`, beside `checks`, every line it prints standing there
or on stderr. It runs only on a report whose blockers are none or only
`git_branch` and `git_clean`; on any other report it writes nothing,
consumes no entry, and prints `{"waits_on": [<the other blockers' ids>]}`
under the key. Over a pin the pin library reads as broken
(`pin_common.opt_in_state`), it runs for a pending broken-state ruling alone,
or to complete the pin a launch or a pin break stopped while it wrote
(`launch_steps.due_launch_over`): with neither, it refuses in one line on
stderr naming the files at fault and the ways out, writes no record and exits
1, and each pin-break ruling and boundary declaration the step log holds waits
for the launch such a ruling lets through. A project root in no git repository runs no launch step, and
neither does `--rollup` or `--assert-armed`.
  - A first launch, or one consuming a boundary declaration or a
    broken-state ruling, opens a new segment: it writes the end plan-row
    record of the latest segment before it (after a launch that stopped, the
    one it left half-made) when none stands there (`_end_record_stands`,
    step 2), its rows read from the checkout and the folder that segment's
    record names (`end_plan_rows`), with the path and the reason beside them
    where the sprint status is absent, does not read or holds no row; makes
    the state root, chooses the interpreter and takes the `git` and `gh`
    paths (step 3, `lib/launch_steps.py`), keeping what the previous
    segment's record holds: the chooser gets its interpreter, and each `git`
    and `gh` path it holds is kept while a program can still start there, a
    tool with none, one recorded as absent and one whose path is gone or
    cannot start (a folder, a file that cannot run) looked for on PATH;
    arms UCG's two hooks in the kernel
    start form, the recorded start path then `-I -S -B`, the hook and the
    common dir as its one argument, in place of every UCG hook entry an
    earlier arming left, 8.0.0's included, and the allow rule of that form,
    and in the same write the allow rule of each command the run values it records hold
    under `allowlist_commands`, `Bash(<entry>:*)`,
    in the local settings file, in a linked worktree the main checkout's or both
    where that one holds UCG's hooks (step 4, `lib/launch_steps.py`); writes the new
    segment's launch plan-row record, the story rows of `--epic` in `sprint-status.yaml`
    (step 5); hashes the manifest (step 6); writes the segment record (step
    7): the interpreter, the `git` and `gh` paths and the `--workflow-values`
    object when given, its folders resolved against the project root, else the run values the current segment's record holds
    (each key from the latest entry that holds it, as the guard reads them, a
    folder of the project at its place in the checkout this launch is made in),
    carried forward where it holds any, written first of all the new segment's folder holds
    (before step 5), so a launch cut off at any later write leaves a latest
    segment folder whose record names the start path and the run values,
    then the launch entry with its time, the pin digest,
    the remote's address and `git ls-remote --get-url` value without their
    userinfo, the BMAD release, the `permissions.allow` list as step 4 left
    it, the minimum length in gated stories that `lib/metrics_sources.py`
    gives for this UCG release, the limit on failed rounds of each story
    (`max_failed_rounds`, from the run values the record holds, read by
    `lib/ucg_records.py`, read_limit), the step-log listing's digest and
    the hashes of the step-log entries it consumes and of the pin-history
    entries it is about to append; writes the tip record's segment-open entry with the tips
    of the Epic branch and of every branch the guard protects, read from the
    new segment's record as the guard reads it
    (`pin_common.recorded_protected_branches`: the text names of the list
    the run values it recorded carry under `protected_branches`, stripped, else
    `main` and `master`), never from `--protected-branch`, and, under
    `remote_tracking`, by the full name of the ref, those of the copy of each that
    the last fetch of the remote it records left here, none where it found no
    remote (step 8); writes both pin
    copies, then appends the pin-history entry of class `launch`, reason
    `first-launch` or `boundary-re-pin` (step 9), after, for a broken-state
    ruling, keeping each old pin-history copy under a dated name and
    appending an `opt-in` entry with the ruling's entries, each old copy's
    sha256 and the ruling's step-log entry (`step_log_entry`: its hash, and
    its time, session and named copy where it holds them); and prints the
    step-log entries since the last pin, which it stores in the segment's
    folder (step 10). In a moved or a copied folder the second old copy lies
    below the state root pin copy 1 still names: it is hashed there and left
    there under its own name, and nothing else of that root is copied or
    changed. Before it writes anything such a launch refuses where something
    that is no regular file stands at a pin-history copy's place, or a folder
    at a pin copy's, naming it; its `pin-write` entry holds the old copies'
    hashes and the ruling's hash, so a launch of the same ruling that stopped
    after it, and runs again once they were moved, records the same hashes.
  - Before the new segment's record, and once the hooks are armed, that launch
    writes two things more, where a launch completed before it. Where it
    consumes a boundary declaration, it writes the closing and the run-end
    entries of each open run, of whatever segment, whose process cannot be told
    live from gone, as `run_launch.py` writes them of a run whose process is
    gone, with a line on stderr naming each; a run-history chain that does not
    read refuses that launch, with nothing written. And where the segment that
    ended, the one of the last completed launch and never a half-made one, is
    short of its minimum and no declaration counted its stories, it writes a
    `short-segment` entry with the count to that segment's record (`mark_short`
    in `lib/boundary.py`). It prints every pin break and re-arm of the segment
    that ended under `breaks_and_rearms`, an item that says so where there is
    none, or where no launch completed before.
  - One consuming a pin-break ruling and nothing else keeps the segment: it
    runs steps 3, 4, 6, 9 and 10, its step 3 keeping what the current
    segment's record holds, appends one `pin-break` entry to the segment
    record in the place of step 7, which holds the remote as a launch entry
    does, its name and its address as git gives them by then, and appends a
    pin-history entry of class `ruling`, reason `pin-break`, with the old and
    the new pin digest and, from the latest pending ruling that holds a
    written ruling, as `resolve_write.py` records one, that ruling, its class
    and the story boundary; where none does, it leaves those three keys out.
  - Each launch prints the limit on failed rounds of its segment under
    `max_failed_rounds`: a segment launch the one its launch entry records,
    the `max_failed_rounds` run value where it is a whole number from 1 up
    (an int, never true or false), else 3; a pin break the one the
    segment's latest launch entry holds, which it keeps. Where that limit
    reads as 3 for want of a value (no `max_failed_rounds`, or one of
    another type, or below 1), `max_failed_rounds_fallback` beside it holds
    one line naming what stood where, and that it reads as 3; that line goes
    in the printed JSON, never on stderr. A preflight that launches no
    segment prints the same keys at the top of its report, from the current
    segment's record, where the repository has one. A new value takes effect
    at the next segment launch.
  - A run value that holds a lone surrogate, and an entry of
    `allowlist_commands` that is empty or blank or holds a `*`, is refused in
    one line with exit 1 before anything is written, launch due or not
    (launch_steps.refused_value); so is a segment launch over a local
    settings file whose `permissions.allow` list, which its record repeats,
    holds a lone surrogate, in a line that names the file.
  - Each launch prints under `entry_rules` the allow rule of each entry of
    `allowlist_commands`, which its arming wrote into each file that did not
    hold it.
  - Each launch whose run values give no commands to write an allow rule for
    (no `allowlist_commands`, or one that is no list of texts) writes the
    kernel's own allow rule alone, and prints one line under
    `allowlist_commands_fallback` that names what stood where, in the printed
    JSON and never on stderr; an empty list is a list of texts, and prints
    none. A pin break takes them from its own option where that holds the
    key, else from the segment's record.
  - Each launch prints, under `changes`, every change of the interpreter's
    start path, real path or version, and of a `git` or `gh` path or real
    path, with the old and the new value, against what the last completed
    launch recorded (the latest segment whose record holds a launch entry,
    never one a cut or refused launch left half-made; at a pin break the
    current segment's), each field taken from the latest entry that names
    it, a null included, so a tool recorded as absent is printed once as
    gone and once as found again (`lib/launch_steps.py`); a first launch,
    one after a refused first launch included, prints none. Its step-log
    listing starts after the latest listing of that segment whose pin
    completed too (`launch_steps.completed_listings`).
  - A launch holds an exclusive lock on `launch.lock` under the state root
    from its first reading of the segment folders to its last write
    (`launch_steps.launch_lock`), so two preflights started together launch one after
    the other, the second reading what the first wrote; a first launch
    refused before it writes removes the state root it made, the lock file
    included. Under the lock, before it writes anything, every launch (a
    first launch, a boundary re-pin, a pin break and one on an unfinished
    segment) reads both pin copies and both pin-history copies with the
    schema check (`pin_common.refuse_newer_records`): a record a newer UCG
    release wrote ends preflight in one line on stderr naming the file, that
    release and the way out, exit 1, with nothing written.
  - With no interpreter inside the tested range, step 3 removes the folders
    it made, prints the refusal on stderr and nothing on stdout, and exits 1.
  - A state root that cannot be placed (a relative `ULTRACODE_STATE_ROOT`, an
    account with no home), one step 3 cannot make, and a manifest input that
    cannot be read each end the launch the same way: one line on stderr
    naming the variable, the folder or the path and the way out, nothing on
    stdout, exit 1. A manifest input is read before the launch writes
    anything, so that refusal leaves nothing written. Any other file under the
    state root the launch cannot read or write past its making (a segments
    folder this account cannot read or write, say) ends it the same way, in
    one line naming the file, also a launch that only waits on a blocker,
    which reads the pin witness and the step log there to tell whether a
    launch is due; what it wrote before stays written. Where the state root
    cannot be placed, a launch that waits reads nothing under it, and the
    report still prints, its `launch` key naming what the launch waits on.
  - A local settings file step 4 cannot rewrite (no JSON object, or a hooks
    or allow list of another type than Claude Code reads) is refused before
    the launch writes anything: the refusal names the file and the way out
    on stderr, nothing goes to stdout, and preflight exits 1.

Rollup mode (`--rollup`): a separate, cheaper read used by Stage 1
(references/ingest-and-scope.md, "Resolve the Epic and its artifacts" step 1).
It parses ONLY sprint-status.yaml and emits a compact per-Epic story-status
summary so the LLM selects the target Epic from a small structured summary
instead of parsing raw YAML. None of the mechanical preflight checks run in
this mode; `--epic`, `--tea-config`, and `--protected-branch` are not required.
Absence of sprint-status.yaml is a reportable fact (sprint_status_present:
false, epics: []), not an error — rollup still exits 0.

  uv run preflight_check.py --rollup --project-root <path> --impl-artifacts <path>

Resume-manifest mode (`--assert-armed`): the one deterministic read a resumed
run makes in place of the tool-action-per-fact environment sweep the resume
rule otherwise costs (references/execute.md, resume). It asserts the epic
branch, both hooks with the all-tools PreToolUse matcher, `"onFailure":
"block"` on every guard item (an arming made by UCG 3.x or earlier has none,
and its resume re-arms the hooks through the launch it owes, before this call,
unless a reason that is the operator's to fix holds that launch and stands
beside that one here (the story skills, or the Claude Code version):
the resume escalates it first, and those reasons come first in `reasons`;
references/execute.md), each UCG hook command splitting, the way the shell
splits it, into `<env> uv run <script>` (an unquoted path with a space, or an
assignment quoted with its name, does not, and that hook never starts; a
shell operator, redirection or expansion fails it too), or, on a repository
that holds a pin witness, into the kernel start form the segment launch
arms and into no other (the start path of the latest segment-record entry that
holds one, `-I -S -B`, the hook and the repository's common dir, and nothing
else), the five injected hook env vars
(accepted from the hook command strings OR the inherited process env, both
of which preflight step 5 permits; none is asked on a repository that holds a
pin witness, where the hooks read their values from the segment record), the UCG
story skills (a manual deletion between spawns, or an interrupted UCG install
or update, can remove them), the Claude Code version against the
minimums step 1 enforces (`checks.cc_version`: below 2.1.295 Claude Code
ignores the guard's "onFailure", and a version `claude --version` cannot
give is reported with `read: false` and fails nothing), whether anything can
keep UCG's hooks from running in this session (`checks.hook_silencers`, below),
and, on a repository
that holds a pin witness, the pin (`checks.pin`, below), whether the pin
library reads it as broken (`checks.damaged_pin`, below), the record of the
run the session belongs to (`checks.run_record`, below), the mods folder of
the session while that run is open (`checks.session_mods`, below) and whether a
branch moved with nothing to explain it (`checks.branch_tips`, below), lists there the
approvals saved in the segment (`checks.saved_approvals`, below), reports the
recall latch WITHOUT
certifying it (re-latching stays a model-owned Stage 1 step on every resume;
a present latch also reports its `latch_version` and a derived `store_ok`
colour, red for anything but a green latch v2),
reports `impl_artifacts_tracked` as step 1 does (a resumed session has no
step-1 report to read it from), and, given --story, derives the story's resume route from artifacts alone:
decision-pending (an open escalation-<story>.json, which outranks the rest),
story-boundary (no baseline), gate-owed (committed, green, un-gated, which
requires --trace-output evidence and never fires without it; or a re-gate owed,
a .regate-<story> marker naming HEAD), or mid-story.
Exit 0 iff branch+hooks+env+skills are armed, the Claude Code version is
not below a minimum, the pin check passes, the pin library does not read the pin as broken, the
record of the session's run is the one its launch wrote, nothing is found that
can keep UCG's hooks from running, a mod in the session's own mods folder among
it, the segment's tip record is not lost and holds no open incident, what moved since
can be told, and no story start below sets `armed` false (one the limit
on failed rounds stops, or one at that limit with its escalation sidecar open);
the latch, the tracked fact and
the rest of the story block never move the exit code, because they inform model-owned actions rather
than certify them. `armed` certifies what `.claude/settings.local.json` holds, not that
the running Claude Code session loaded those hooks, which no script can see:
preflight step 5's last bullet proves that with a `git commit --dry-run` the
guard must refuse (references/preflight.md). In a linked worktree Claude Code reads
two files of that name, the main checkout's and the worktree's own, and so does
this check (`settings_layers.local_files`).
The pin check works the manifest out again (lib/pin_common.py, manifest) and
compares it with the pin, and reads the pin itself against what the segment
records say was written. It fails on an input whose hash is not the pinned one;
on a pin copy that is gone, does not read or is not the pin the records name; on
an opt-in entry the two pin-history copies do not both hold or the records do
not bear out; and on an input that does not read. Each of its reasons starts
with the RED kind `pin-mismatch` and names the files by their paths (the folder,
where the pin holds one hash for a folder) and the ways out that work as things
stand: restore the input, or re-pin at a story boundary; put a pin file back, or
the broken-state ruling where the pin library reads the pin as broken; make the
input readable again. They stand after the reasons on the story skills and the
Claude Code version, and before the one on a hook command in another form, which
names `rearm.py`: each is the operator's to fix, and says that the story about to
be driven is escalated first. A failed start changes nothing the next one
compares with, and no option, environment variable or step-log entry clears the
check while the difference stands. It sees no change undone between two story
starts, and none made alike in both pin copies to what they hold on no record,
the time and the UCG version. Only a repository that holds no pin witness and
a folder in no repository read as not pinned, where the check passes with `asked`
false: where which of them it is cannot be told, the check fails, and so do the
hooks.
The check of a damaged pin reads the opt-in state (lib/pin_common.py,
read_state), and fails while that state is broken: `faults` then lists each file
of the pin at fault, and one reason of its own, which starts with the RED kind
`damaged-pin`, stands right after those of the pin check. That reason names the
files, says that a moved or a copied folder reads so too, and gives the ways out
that work as things stand: those files put back as they were, or the
broken-state ruling in `/ucg-resolve` and the new segment its launch opens; or
the launch that is due alone, where it writes a new pin with nothing more to
decide. No close clears it. It looks at the pin alone, so a changed input fails
the pin check and not this one. Where the state cannot be read, it fails with
`state` null: the pin check's reason says why, and where that check has none,
this one gives its own.
The check of the run record finds the run the session belongs to
(lib/ucg_records.py, session_run) and compares its record with what its launch
left in the run-history chain: the fields the launch entry repeats
(LAUNCH_FIELDS). It fails where one differs, and where the record is gone or does
not read: every reader of a run takes such a record as a lost one, so the session
would go on in an older run of its own, or in none. It fails too where the chain
holds no launch entry of that run, since nothing says then what its launch wrote.
`differences` holds each field with the value the launch wrote and the one the
record holds, and `unread` what else is wrong. Its reason starts with the RED
kind `changed-run-record`, stands right after that of a damaged pin, and gives
the way out of a lost record: the Claude Code session closed, and a run launched
from a new one. No close clears it. A run of another session whose record was
changed fails nothing here: `others` holds one line for each such open run, and
its own next story start fails. Where the chain does not read, whether the record
changed cannot be told, and the check fails with the way out of the chain. It
sees no change of a field the launch entry does not repeat, and none made alike
in the record and in the chain.
The check of the hook silencers looks for what can keep UCG's hooks from running
(lib/settings_layers.py, silencers): `disableAllHooks` or `allowManagedHooksOnly`
as JSON true in the managed, the user, the project or the local settings, or in
the file or the JSON text a `--settings` option gives this session's `claude`
process; a `--setting-sources` list of that process that leaves out `local`; and
bare mode and safe mode, by the option of that process that starts one (`--bare`,
`--safe-mode`) or by the variable that stands for it in the environment of this
call (CLAUDE_CODE_SIMPLE, CLAUDE_CODE_SAFE_MODE). It is asked at each call of this
mode, on a repository with no pin witness, in no repository and with no handoff
slot to take too, since a guard that does not run writes none. `found` holds each
one, and each gives a reason of its own, which starts with the RED kind
`hook-silencer`, says where it was found and gives its way out: the setting
removed from that file, which for a managed one is an administrator's to do, or
the session started again without the option. These reasons stand right after that
of the run record. A setting is found in each layer that holds it, whatever a
layer that comes before that one says, so a reason says that it can keep the hooks
from running, not that it does. No close clears it while it stands. `unread` holds
one line for each settings file that is there and was not read, and one on the
options where they were not read; they fail nothing. The JSON text of a
`--settings` option can hold a secret: no part of it is printed or recorded, nor is
another word of that command line but the names of the four options and the path of
the file, and that only where it cannot be taken for such a text.
The check of the session's mods looks into the folder Claude Code loads the mods of
one session from, `dev-mods/<session id>` in `$CLAUDE_CONFIG_DIR`, else in
`~/.claude` (lib/settings_layers.py, session_mods): for the session id the record
of the open run the session belongs to holds, and for the one of this call, which
differ once the session was cleared. Anything in it, a hidden file or an empty
folder too, fails the check, and so does a folder that is there and cannot be
listed, and a run that cannot be told; an absent folder holds nothing. `run_id` is
that run, null where the session belongs to none that is open, and then no folder
is looked at. Its reasons start with the same kind and stand right after those of
the silencers: each names the folder, or what keeps it or the run from being told,
and says to empty it, or to move that away, by hand from a terminal.
No close clears it while the folder holds a mod. The mods of another session fail
nothing here: the story starts of that session's own run find them.
The check of the tip record tells whether the current segment's tip record, which the
check after it and the start below both read, is lost (lib/launch_steps.py,
tip_record): nothing stands at its path, it does not read, it holds no opening entry
as a segment launch writes one, or a tip ruling wrote it anew and no entry of the step
log names it. `record` is its path, and `unread` why it is lost. Its reason starts
with the RED kind `lost-tip-record`, stands right after those of the session's mods,
says that what the branches did since the launch and which story starts the record held
is not known, and gives the way out: the step `tip-ruling` of `/ucg-resolve`, by which
the operator accepts the commits the branches stand at now and which writes the record
anew; or, where the launch of the segment did not complete, the launch that is due. No
close clears it. A last line an append cut off is left out and loses nothing. Nor is a
record lost in which a newer UCG release wrote an entry: a call that starts no story
passes then, and a start stops as `failed_round_stop` below says. A start that finds
the record lost leaves no entry, so nothing counts how many did.
The check of the branch tips compares where each branch stands with where the
segment's tip record says it stood. It judges the protected branches the segment
launch recorded, the branch checked out where the check of the branch passes, and
every Epic branch that record gives a commit for, whatever is checked out: the one
the launch named, one `run_launch.py` created, one that took a remediation commit,
one an earlier story start was about and one a tip ruling that wrote the record anew
found there. Of each it reads the local ref and the
copy the last fetch left of the remote the segment's record names; `tips` holds
what it read, from one listing. A ref is judged from the last commit that record
gave for it, by the segment-open entry, a story start, the entry of a branch's
creation, that of a remediation commit or a tip ruling, so the story starts of two
runs can take turns. An Epic branch may gain plain commits on top of that one; one
no entry ever gave a commit for is seen for the first time, and that is no move.
Three things explain more. A remediation commit explains its own step and nothing
beside it, on its branch and on the remote's copy of that branch, which a push
moves across it: that step can hold a merge commit. What the branch did before it
is judged by itself. The entry of a creation explains that the branch stands where
it was made. Where the record last showed that branch there, the entry shows too
that it was deleted since, which is a move, even where it was made again at the
same commit; where a story start had found it gone, the creation adds nothing to
that. And a close of its Epic explains any move of an Epic branch or of its copy,
a deletion among them: a close the Epic-close log holds with a time in a later
second than the latest entry of four kinds that gave a commit for that ref: the
segment-open entry, a creation, a remediation commit, or the start of a story of
that same Epic, which takes the Epic up again. The start of another Epic's story
gives a commit to judge from, as a tip ruling does, and neither keeps an earlier
close from explaining what comes after it; but where such a start is the first
entry to give a commit for that ref, a close must come after it too. A tip ruling that
wrote a lost record anew opens it as a launch does, with a segment-open entry: a close
explains what comes after that entry only where it comes after it too. An Epic's
branch is the one the prefix the segment's record holds and the Epic's id name, and
the Epic of a story is the number its key starts with. The log of the closes is
read only where a move depends on it. A creation or a remediation entry in another
shape than its script writes, or of a protected branch, explains nothing and gives
no commit.
Every other move is a RED and one integrity incident: an Epic branch that no longer
holds that commit or that gained a merge commit; one that is gone, or that a
creation shows was deleted, whose reason says that a deletion does not stop a run
and that Ctrl-C does; and any move of a protected branch that the code host does not
explain, one that is gone among them, since no close speaks for it. A local branch and
its remote's copy that both moved are two moves. Nothing shows a branch deleted and
made again by hand between two starts where it comes back at the commit it stood at
or on plain commits on top of it.
The code host explains one move of a protected branch, or of the remote's copy of one:
that it went forward to the commit the host has that branch at, or to one that commit
holds. The host is that of the remote whose name and address the latest entry of the
segment's record that names one holds, the launch's or a pin break's. A start asks
it where a protected ref went forward, unless that move is an open incident already,
and once for all of them; it asks nothing for an Epic branch, for a move that is no
fast-forward, or with no remote on record, where a protected branch that went forward
is an incident. `git ls-remote --get-url <name>` comes first: only where it gives the
address on record, each without its userinfo part, does `git ls-remote <name>` read the
host, by the name, since the record holds no user to log in as. Both are reads of
`lib/git_call.py`, with no `GIT_*` variable of the environment, and no `gh` is started.
The host's branch at a commit that does not hold the one the ref went to is an
incident. What the host does not settle is none: `code_host` then holds one line on it,
which fails the check and gives a reason of its own after those of the incidents, with
the same RED kind, both commits of each ref and its own way out, and the next start
judges the move from the same commit. One line names every ref that went forward where
the address is not the one on record, or is missing on either side, where the remote's
name starts with `-`, which git reads as an option, and where the host cannot be read
within the limit each call of git has here; one line for each branch says that the host
lists no such branch, or has it at a commit this repository does not hold. What git
prints on its stderr is not shown, since it can hold a login. A start does not see that
the user part of the address alone changed, since the record holds none, nor, where no
protected branch went forward, that the address did: the first start that finds one
forward tells of it.
`found` holds each open incident: the `branch`, the `ref`, the commit it moved `from`
and `to`, null for none, the sha256 of the entry or the ruling that gave the first
(`from_sha256`) and `why` nothing explains it. An incident stays open at every later start, wherever the
branch stands by then, until the operator accepts it by the step `tip-ruling` of
`/ucg-resolve` (resolve_write.py); no other close clears it, and the ruling
accepts no later move. It stays counted then too. Each gives a reason of its own,
which starts with the RED kind `unexplained-tip-move`, names the branch, the ref,
both commits and that way out, and stands right after those of the session's mods and
of the tip record.
`unread` holds one line for each other thing that could not be told: refs git cannot
list, two commits it cannot compare, the host's among them, an Epic-close log that
does not read where a move depends on it, while the record holds an incident, a
log of the rulings or a step log that does not read, which leaves every incident
open, and a step log that does not read where a tip ruling wrote the record anew,
since only an entry there says that this ruling counts: no branch is judged then. Each
fails the check with one reason that names no ruling, and adds no incident; what moved
is judged by the next start that can, from the same commit, and so is what an entry
written meanwhile leaves to judge.
Three cases add no RED: where the check of the branch fails too, refs git cannot
list, an open incident then told by the next start again; a tip record that is lost,
which is the RED of the check before this one, so that `unread` says that no branch was
judged; and a tip record in which a newer UCG release wrote an entry, or no segment
record that reads, at which a start stops as it does without this check.
The approvals saved in the segment are the entries of `permissions.allow` in the
local settings files (`paths`; two in a linked worktree, their lists taken
together) added since the launch of the current segment, with those
removed, each as it stands (`added`, `removed`), but for the allow rules UCG's own
arming wrote, which no person approved, told by the start paths and the entries the
segment records hold (`launch_steps.arming_rules`); no pin break and no re-arm after
that launch moves what they are told against. The pin leaves that one list out,
since Claude Code writes an approval there in the middle of a story, so they fail
nothing. Where they cannot be told, both are null and `unread` says why.
In a moved or a copied folder, whose pin copy 1 records another common dir, it
takes its handoff slot, the recorded start path and the `git` path from below
the state root pin copy 1 names, as the guard armed there reads them, and writes
every record under the current common dir's own state root. A refusal whose way
out is a step-log entry names the step of `/ucg-resolve` that writes it, with the
line the operator appends only where no armed guard of UCG's can write that
step's slot (launch_steps.way_to_entry); where a folder, or a link that leads
nowhere, stands at the launch lock's place, or a file at the state root's, the
refusal names it and says to move it away (launch_steps.in_the_way).
On a repository that holds a pin witness, it first takes the handoff slot UCG's
guard wrote for this very call (lib/ucg_records.py, take_handoff) and reports
under `handoff` the `session_id`, `tool_use_id` and `agent_id` the guard read
from the hook input. With no fresh slot to take it exits 1 and writes no file:
the manifest it prints has no `handoff`, `armed` is false, and the first of the
`reasons`, on stderr too, names the key it looked for and the ways out; what
the checks read, and their reasons, stand after it. It never reads
CLAUDE_CODE_SESSION_ID, and takes no session id as an argument. Elsewhere it
asks for no slot and prints no `handoff`. The other modes take the slot of
their call too where there is one, so the guard lets the same call through
again, and go on without one.
With `--story`, on such a repository, the call is that story's start, unless
`--no-start` is given, which prints the same and records nothing: once the
checks are read, and whatever they read but a tip record that is lost, it appends one
story-start entry to the current segment's tip record, `tip/<segment id>.jsonl` under
the state root. Where that record is lost, the start prints the manifest with the RED
of that check, on the route the story's artifacts give, and appends nothing anywhere:
it begins no record afresh, and counts no failed round. The entry holds:
  - the id of the run the session belongs to (lib/ucg_records.py, run_of), null
    where it belongs to none, and the story;
  - the pid and the start time of the `claude` process that made the call, as a
    launch entry holds them, both null where it cannot be told: a session resumed
    in a new process goes on there, so its run is judged by the latest of them
    (lib/ucg_records.py, latest_process);
  - the pin digest, null where the pin cannot be read;
  - under `tips`, a part of what the check of the branch tips read, and no second
    reading: the commit each protected branch, the branch checked out and the
    start's own Epic branch points at, by its name, and each one's copy of the
    remote the segment's record names, by the full name of the ref, null for one
    that does not exist. The start's own Epic branch is the one checked out where
    the check of the branch passes, else the one the segment launch named. Of
    another Epic's branch the entry holds a ref only where this start is the first
    to tell of a move of it, or finds it there after a start that told of one and
    gave no commit to judge from, since it was gone or another ref could not be
    judged: the next start then judges from here. The entry leaves any other out,
    since the run of that Epic may still write its latest commit again. It holds
    nothing where the check could not list the refs;
  - under `reds`, each RED, a check that keeps `armed` false, with what that check
    read; the check of the branch tips has one for each open incident, which holds
    that incident, and one that holds the whole check where something could not be
    told;
  - the keys of the repository's own git configuration whose value is a program
    (lib/vocab.py, GIT_PROGRAM_KEYS), null where git cannot read it. The boundary
    summary (lib/segment_summary.py) lists the ones new since the start before;
  - the real path and the version of the interpreter the script runs on;
  - the outcome of the latest other story the run started, unless a closing
    entry of the run carries it: the verdict `gate_eval.py` gives now on that
    story's gate files, under the run record's gate profile, in the trace
    output folder, the folder its sweep left its marker in
    (implementation_artifacts) and, in production, TEA's test-artifacts
    folder, each as the segment record holds it, at its place in the checkout
    the run was launched in; `unreadable`, with its
    reasons, where that verdict cannot be had; and, for a verdict that lets the
    story through, the number of the story's gate-start entries then on record,
    `gate_starts`, unless that record does not read;
  - under `failed_rounds`, what the start found of the story's count of failed
    rounds (lib/ucg_records.py, failed_rounds, which gives the rules), from the
    tip records, the gate-start record and the step log alone: `fix_round`, the
    loop `--fix-round` names, `gate` or `review`, null for a plain start; `count`,
    the count after the start; `counted` and `repeat`, whether the start counted
    one and whether it was that round's own call made again; and `gate_starts`
    and `resets`, the numbers of the story's gate-start entries and of its resets
    it found; null where a record the count reads does not read;
  - under `failed_rounds_carried`, what the next start compares besides, carried
    on from the story's starts before this one, so that it reads no tip record
    behind this entry's: `counted_gate_starts` and `counted_tip`, the number of
    gate-start entries the story's latest counted start found and the commit the
    Epic branch pointed at then, both null where none counted;
    `most_gate_starts`, the most of them a start of the story found; and
    `step_resets`, the number of the story's step-log entries that restart the
    count; null where `failed_rounds` is;
  - under `failed_round_stop`, the stop the start makes, null where it makes
    none: its `reason`, the `limit` the segment's launch entry recorded
    (`max_failed_rounds`, 3 where it holds none), and the `record` the stop
    names, null where it names none. The first reason that holds is taken:
    `unreadable-record`, a record the count reads does not read (one this account
    cannot read, and a story-start entry of the story whose `failed_rounds` or
    `failed_rounds_carried` this release does not read, included), that record
    named, with null under both of those keys and under the outcome;
    `shrunk-record`, the gate-start record holds fewer gate-start entries of the
    story than an earlier start of it found there, or is gone, that record named;
    `no-gate-cycle`, a start that names the gate loop finds no gate cycle of the
    story after its latest counted fix round, is no repeat of that round's own and
    names no gate cycle older than that record; and `limit`, the count after the
    start stands at the limit or above it, a plain start's and a repeat's too.
A start that stops prints the manifest with `armed` false and the story block's
`route` set to `failed-round-limit`, and exits 1: one line, on stderr and as the
last of the `reasons`, names the story, what stopped it, the sha256 of the
story-start entry it appended and its ways out. Where the record that does not
read is the current segment's tip record itself, which then holds an entry a newer
release wrote, or one of the story's starts whose count this release does not read,
that line says no entry is recorded, and none is. Where another session's launch
closed the run of this one as gone (`session-gone`), the start stops before any of
these and records nothing: it opens no run again, and exits 1 with `armed` false and
one line, on stderr and in `reasons`, that names the run and the launch to make again
in this session. An open escalation sidecar outranks every other stop: that
start records none, and where its count stands at the limit or above it, it
exits 1 with `armed` false and one line, on stderr and in `reasons`, naming the
count, the limit and that open escalation as the decision to make; a record the
count reads that does not read refuses that start, as below.
`--fix-round` is the option of a start that opens a fix round, the loop that sent
the story back named. It goes with a story start alone: beside `--no-start`, or
without `--assert-armed` or `--story`, it is refused with exit 2 and nothing is
recorded. It starts no segment action, and on a repository with no pin witness
it records nothing, as no start is recorded there.
A session in no run, a key of the git configuration and an unreadable outcome
turn nothing RED, and the printed manifest shows none of the entry. Where the
entry cannot be written (no segment record that reads, a record the count does
not read that this account cannot read, one it cannot write, a tip record lost since
the check of it, a record the count
reads that does not read while the story's escalation sidecar is open, a pin a
newer release wrote), the script names the cause and the way out on stderr, with
each reason the start would not be armed for on a line of its own below, and
exits 1, with nothing on stdout and no entry. A start that finds a new reset of its story's count in a
grant entry of the step log prints, on stderr, one line for each such entry: its
time, its session, and the loop the story-start entry it names recorded, or that
that entry recorded none, or that no story-start entry of the story has the
sha256 it names. The first start recorded in a tip record that a tip ruling wrote anew
prints one line on stderr, and in no `reasons`: when the ruling wrote it, and that the
story starts of the lost record count nothing. A call with no `--story` starts no story
and appends nothing.

  uv run preflight_check.py --assert-armed --project-root <path> \
      --impl-artifacts <path> [--story <id> [--no-start] [--fix-round gate|review]] \
      [--run-id <rid>] [--trace-output <dir>] [--protected-branch <name>]...
"""

from __future__ import annotations

import sys

# On native Windows the script refuses before anything else runs. Its own
# folder goes first on sys.path, from __file__ alone (left where it is when it
# is first already), so that `lib` is the kernel's own package wherever the
# script is started or loaded from.
if sys.path[:1] != [__file__.rpartition("\\" if __file__.rfind("\\") > __file__.rfind("/") else "/")[0]]:
    sys.path.insert(0, __file__.rpartition("\\" if __file__.rfind("\\") > __file__.rfind("/") else "/")[0])
from lib import native_windows

native_windows.refuse(1, launch=True)

# Then it refuses on a Python outside the tested range and, on a repository
# a launch pinned, any start but the kernel start form (lib/start_check.py).
from lib import start_check

start_check.version(1, __file__)
start_check.self_check(1, __file__)

import argparse
import contextlib
import fnmatch
import json
import os
import platform
import re
import shlex
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.git_call import git_call, read_the_old_root  # noqa: E402  (the scripts folder, set above)
from lib import boundary, ids, launch_steps, metrics_sources, pin_common, record_io, segment_summary, settings_layers, ucg_records  # noqa: E402  (the scripts folder, set above)
from lib.escalations import HANDOFF_KINDS as _HANDOFF_KINDS, escalation_of as _escalation_of, sidecar_ids as _sidecar_ids  # noqa: E402, F401  (the scripts folder, set above)
from lib.launch_steps import resolved_path as _resolve  # noqa: E402  (the scripts folder, set above)
from lib.vocab import ESCALATION_KINDS, GIT_PROGRAM_KEYS, RED_KINDS  # noqa: E402  (the scripts folder, set above)

# Minimum Claude Code versions the unattended run depends on.
MIN_GOAL = (2, 1, 139)
MIN_WORKFLOWS = (2, 1, 154)
MIN_AUTOMEMORY = (2, 1, 59)
# `"onFailure": "block"` on a command hook: a guard that cannot start, exits
# with a code other than 0 or 2, or times out refuses the call (2.1.295 added
# it; older versions drop the key silently and let such a call through).
MIN_HOOK_ONFAILURE = (2, 1, 295)
# Each minimum by the name the cc_version blocker and the resume manifest give
# it, in the order they list them.
_CC_MINIMUMS = (
    ("/goal", MIN_GOAL),
    ("workflows", MIN_WORKFLOWS),
    ("auto-memory", MIN_AUTOMEMORY),
    ("hook-onFailure", MIN_HOOK_ONFAILURE),
)

# Root-level config filenames that signal a scaffolded JS/browser test framework
# (playwright / cypress / jest / vitest). Pytest and npm-driven harnesses are
# detected separately in _detect_framework — a config file is only one of the
# shapes a real test framework takes.
FRAMEWORK_MARKERS = (
    "playwright.config.ts",
    "playwright.config.js",
    "playwright.config.mjs",
    "cypress.config.ts",
    "cypress.config.js",
    "cypress.config.mjs",
    "cypress.json",
    "jest.config.ts",
    "jest.config.js",
    "vitest.config.ts",
    "vitest.config.js",
)

# TEA test-artifact subdirectories the gates write into (relative to test_artifacts root).
TEA_ARTIFACT_DIRS = ("test-design", "test-reviews", "traceability")

# TEA config flags worth surfacing to the LLM verbatim (mechanical read, no interpretation).
TEA_FLAG_KEYS = (
    "test_execution_mode",
    "tea_execution_mode",
    "test_framework",
    "test_stack_type",
    "ci_platform",
    "risk_threshold",
    "tea_browser_automation",
    "tea_capability_probe",
    "test_artifacts",
)

# Default protected branches when the caller doesn't override (mirrors customize.toml).
DEFAULT_PROTECTED = ("main", "master")

# The story-status vocabulary BMad's sprint-planning writes into
# sprint-status.yaml (see its sprint-status-template.yaml STATUS DEFINITIONS).
# Order here is the order counts are reported in the rollup; "done" first so the
# in-scope decision (not-yet-done) reads off the leading count.
STORY_STATUSES = ("done", "in-progress", "ready-for-dev", "review", "backlog")

# The story skills the run delegates story creation (Stage 2 remediation, Stage 3)
# and implementation (Stage 4) to. UCG ships both, adapted from BMAD Method's
# bmad-create-story and bmad-dev-story, which 6.12 made deprecated shims (a fresh
# install leaves them out unless asked for) and v7 removes. UCG's installer copies
# them beside the ultracode-goal skill, so a missing one means a partial or older
# UCG install. The BMAD toolbox the run uses installs without shims, so no BMAD
# skill is probed.
# (bmad-generate-project-context is a shim too: from 6.12 it forwards to
# bmad-project-context, which writes a block into AGENTS.md rather than a
# project-context.md. The project-context count is advisory and never blocks.)
STORY_SKILLS = ("ucg-create-story", "ucg-dev-story")

# The TEA skills each run profile can delegate to, by the names TEA 1.27.x
# installs. Production can call all eight: framework (preflight step 2, when no
# test framework is found), ci (preflight step 2, production only), test-design
# (Stage 3, once per Epic), atdd (Stage 3, per story), test-review (Execute, per
# story) and automate, nfr and trace (the Stage 5 gate). --light skips ci,
# atdd, automate, test-review and nfr, and keeps framework, test-design and
# trace. TEA 2.0 moved to BMAD 7's module format and TEA 3.0 renamed every
# bmad-testarch-* skill to bmad-tea-*, so UCG supports TEA 1.27.x only, the
# release BMAD Method 6.12.2 and later install. The check reads skill names,
# not a TEA version: TEA 2.x keeps the bmad-testarch-* names and passes it.
# TEA's own agent and teaching skills (bmad-tea, bmad-teach-me-testing) are
# never delegated to, so they are not probed.
TEA_SKILLS = {
    "production": (
        "bmad-testarch-framework",
        "bmad-testarch-ci",
        "bmad-testarch-test-design",
        "bmad-testarch-atdd",
        "bmad-testarch-automate",
        "bmad-testarch-test-review",
        "bmad-testarch-nfr",
        "bmad-testarch-trace",
    ),
    "light": (
        "bmad-testarch-framework",
        "bmad-testarch-test-design",
        "bmad-testarch-trace",
    ),
}
PROFILES = tuple(TEA_SKILLS)

# The prefix TEA 3.0 and later publish those skills under. The trailing hyphen
# keeps TEA 1.27.x's own bmad-tea and bmad-teach-me-testing out of the match.
TEA_RENAMED_PREFIX = "bmad-tea-"


def _run(cmd: list[str], cwd: Path | None = None) -> tuple[int, str, str]:
    """Run a command, returning (returncode, stdout, stderr). 127 if it cannot
    be started (not found, no execute bit, no program) or times out."""
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            timeout=30,
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, "", str(exc)


def _parse_semver(text: str) -> tuple[int, int, int] | None:
    """Extract the first dotted three-part version from text."""
    match = re.search(r"(\d+)\.(\d+)\.(\d+)", text or "")
    if not match:
        return None
    return tuple(int(g) for g in match.groups())  # type: ignore[return-value]


def _cc_version() -> tuple[str | None, tuple[int, int, int] | None]:
    """Best-effort read of the installed Claude Code version."""
    code, out, _ = _run(["claude", "--version"])
    if code != 0:
        return None, None
    return out, _parse_semver(out)


def _meets(version: tuple[int, int, int] | None, minimum: tuple[int, int, int]) -> bool:
    return version is not None and version >= minimum


def _below_minimums(version: tuple[int, int, int] | None) -> list[str]:
    """Each minimum the version does not meet, as `<name>>=<minimum>`."""
    return ["%s>=%d.%d.%d" % (name, *minimum) for name, minimum in _CC_MINIMUMS if not _meets(version, minimum)]


def _cc_version_detail(cc_raw: str | None, below: list[str]) -> str:
    """The cc_version blocker's words, which the resume manifest's reason opens with."""
    return "Claude Code %s is below the minimum for: %s" % (cc_raw or "(version unreadable)", ", ".join(below))


# How long a call of git may take, a read of the code host among them.
_GIT_SECONDS = 30


def _git(args: list[str], project_root: Path) -> tuple[int, str]:
    """git's (returncode, stripped stdout) in project_root, a read; 127 when
    it cannot start or times out."""
    try:
        proc = git_call(
            ["git", *args],
            cwd=str(project_root) if project_root else None,
            write=False,
            text=True,
            timeout=_GIT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired):
        return 127, ""
    return proc.returncode, proc.stdout.strip()


def _git_branch(project_root: Path) -> str | None:
    code, out = _git(["rev-parse", "--abbrev-ref", "HEAD"], project_root)
    if code != 0 or not out:
        return None
    return out


def _git_unborn(project_root: Path) -> bool:
    """True when HEAD names a branch with no commit yet (a fresh `git init`).

    `rev-parse --verify -q HEAD` exits 1 on an unborn HEAD and 128 outside a
    repository, so only the 1 reads as unborn: a missing or broken repository
    is the `git_repo` blocker's to report, not this one's.
    """
    code, _ = _git(["rev-parse", "--verify", "-q", "HEAD"], project_root)
    return code == 1


def _git_unborn_branch(project_root: Path) -> str | None:
    """The branch an unborn HEAD names, read from the symbolic ref.

    `_git_branch` needs HEAD to resolve to a commit, so on an unborn HEAD it
    returns None, and that None used to hide the protected-branch blocker on a
    repository with nothing committed. `_git_branch` itself keeps returning None
    there so `--assert-armed` still fails closed on an unborn Epic branch.
    """
    code, out = _git(["symbolic-ref", "--short", "-q", "HEAD"], project_root)
    if code != 0 or not out:
        return None
    return out


def _git_clean(project_root: Path) -> bool | None:
    code, out = _git(["status", "--porcelain"], project_root)
    if code != 0:
        return None
    return out == ""


def _impl_artifacts_tracked(project_root: Path, impl_artifacts: Path) -> bool | None:
    """Whether git would track a file the run newly writes under impl_artifacts.

    `git check-ignore` on a probe name that does not exist: exit 0 means an
    ignore rule covers it (False), exit 1 means none does (True). git refuses a
    path outside the work tree or beyond a symlink, and such a tree is not in
    git at all, the same hazard as an ignored one (False). Only with no
    repository to ask is the answer unknown (None). The probe is a plain
    story-like name, since story files are what the run writes there most.
    The probe goes to git in `/` form: exit 128 reads as untracked too, so a
    Windows path git could not read would pass for an ignored tree unseen.
    """
    probe = impl_artifacts / "ucg-tracked-probe.md"
    code, _ = _git(["check-ignore", "-q", "--", probe.as_posix()], project_root)
    if code == 0:
        return False
    if code == 1:
        return True
    inside, out = _git(["rev-parse", "--is-inside-work-tree"], project_root)
    return False if inside == 0 and out == "true" else None


def _read_toml_or_yaml_flags(tea_config: Path, keys: tuple[str, ...] = TEA_FLAG_KEYS) -> dict:
    """Read flat key: value scalars from the TEA config.

    The TEA config is YAML in practice. To stay stdlib-only we parse the flat
    `key: value` scalar lines we care about ourselves (no nesting is needed for
    these flags). If `tomllib` ever applies (a .toml config) we try that first.
    `keys` names the scalars read: TEA's flags by default, and `test_artifacts`
    and `trace_output` when formalize_check.py reads TEA's test-artifacts root
    and the folders its leak check exempts.
    """
    if not tea_config.is_file():
        return {}
    text = tea_config.read_text(encoding="utf-8", errors="replace")

    if tea_config.suffix.lower() == ".toml":
        try:
            import tomllib

            data = tomllib.loads(text)
            return {k: data[k] for k in keys if k in data}
        except Exception:
            pass

    flags: dict = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, _, value = line.partition(":")
        key = key.strip()
        if key not in keys:
            continue
        value = _strip_inline_comment(value).strip().strip('"').strip("'")
        if value.lower() in ("true", "false"):
            flags[key] = value.lower() == "true"
        else:
            flags[key] = value
    return flags


def _strip_inline_comment(value: str) -> str:
    """Drop a YAML inline comment from a scalar, respecting a quoted value.

    The sibling `_parse_development_status` already does this, because a
    hand-written config routinely annotates its keys. This reader did not, so
    `test_artifacts: <path>  # where TEA writes` resolved to a directory whose
    name literally carried "  # where TEA writes". `ULTRACODE_TEST_ARTIFACTS`
    then pointed nowhere, the guard's un-skip proof found no
    `atdd-checklist-<story>.md` to read, and it enforced nothing — while
    preflight still reported green. An inert control, not a cosmetic parse bug.
    Every other annotated key, `tea_execution_mode` among them, carried its
    comment into the value reported in `tea_flags` the same way.

    Whitespace-preceded rather than a bare `split("#")`, which is what YAML
    actually specifies, so a `#` inside a value survives. A `#` that opens the
    stripped value is a comment too: the strip took the whitespace before it,
    so `test_artifacts:  # set by TEA` once read `# set by TEA` as its value
    rather than none, and the root became a folder named after the comment.
    """
    value = value.strip()
    if value[:1] in ('"', "'"):
        quote = value[0]
        end = value.find(quote, 1)
        if end != -1:
            return value[: end + 1]
        return value
    return re.sub(r"(?:^|\s+)#.*$", "", value)


def _tea_artifacts_root(project_root: Path, tea_flags: dict) -> Path:
    """Resolve the test_artifacts root, honoring a tea-config override if present."""
    configured = tea_flags.get("test_artifacts")
    if isinstance(configured, str) and configured:
        resolved = configured.replace("{project-root}", str(project_root))
        path = Path(resolved)
        return path if path.is_absolute() else (project_root / path)
    return project_root / "_bmad-output" / "test-artifacts"


# The npm-init placeholder `test` script ("...no test specified..."); not a real harness.
_NPM_TEST_PLACEHOLDER = "no test specified"


def _safe_read_text(path: Path) -> str:
    """Read a file as UTF-8, returning "" on any OS error (missing, unreadable)."""
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def _pytest_present(project_root: Path) -> bool:
    """True when the project root carries a pytest config, conftest, or [pytest] table."""
    if (project_root / "pytest.ini").is_file():
        return True
    if (project_root / "conftest.py").is_file():
        return True
    tox = project_root / "tox.ini"
    if tox.is_file() and "[pytest]" in _safe_read_text(tox):
        return True
    setup_cfg = project_root / "setup.cfg"
    if setup_cfg.is_file() and "[tool:pytest]" in _safe_read_text(setup_cfg):
        return True
    pyproject = project_root / "pyproject.toml"
    if pyproject.is_file() and "[tool.pytest" in _safe_read_text(pyproject):
        return True
    return False


def _npm_test_script(project_root: Path) -> bool:
    """True when package.json has a real `test` script (not the npm-init placeholder)."""
    pkg = project_root / "package.json"
    if not pkg.is_file():
        return False
    try:
        data = json.loads(pkg.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return False
    if not isinstance(data, dict):
        return False
    scripts = data.get("scripts")
    script = scripts.get("test") if isinstance(scripts, dict) else None
    if not isinstance(script, str) or not script.strip():
        return False
    return _NPM_TEST_PLACEHOLDER not in script


def _detect_framework(project_root: Path) -> str | None:
    """Identify the project's test harness, returning its kind or None.

    Returns "js-config" (a scaffolded playwright/cypress/jest/vitest config),
    "pytest" (a pytest config or root conftest), or "npm-test" (a package.json
    with a real `test` script) — whichever is found first, in that order — and
    None when no harness is recognized.

    Detection is deliberately broad. The gate asks "does this project have a
    test framework the unattended run can target?", and a pytest or npm-driven
    harness answers yes just as a browser-E2E config does. A pure-Python or
    CLI/markdown module has no playwright.config, so flagging it
    "framework absent" was a false-positive no remediation could honestly
    clear — the blocker could only be satisfied by scaffolding an
    inappropriate browser harness. (Note: this answers *presence*, not
    *fitness* — TEA's ATDD/automate flow still assumes a browser/E2E stack;
    that fitness gap is tracked separately.)
    """
    for marker in FRAMEWORK_MARKERS:
        if (project_root / marker).is_file():
            return "js-config"
    if _pytest_present(project_root):
        return "pytest"
    if _npm_test_script(project_root):
        return "npm-test"
    return None


def _test_artifacts_dirs(artifacts_root: Path) -> dict:
    """Map each TEA artifact subdir to whether it exists."""
    return {name: (artifacts_root / name).is_dir() for name in TEA_ARTIFACT_DIRS}


def _locate_sprint_status(project_root: Path, impl_artifacts: Path) -> Path | None:
    """Return the path to sprint-status.yaml, or None if it is not found.

    BMad writes it under the output tree; search the common locations rather
    than hardcoding one path that may drift between installs.
    """
    candidates = [
        impl_artifacts / "sprint-status.yaml",
        project_root / "_bmad-output" / "sprint-status.yaml",
    ]
    for path in candidates:
        if path.is_file():
            return path
    # Fall back to a bounded glob under the output tree.
    output = project_root / "_bmad-output"
    if output.is_dir():
        for hit in output.rglob("sprint-status.yaml"):
            if hit.is_file():
                return hit
    return None


def _sprint_status_present(project_root: Path, impl_artifacts: Path) -> bool:
    """sprint-status.yaml controls test-design's System/Epic prompt (must exist to auto-run)."""
    return _locate_sprint_status(project_root, impl_artifacts) is not None


def _parse_development_status(text: str) -> dict[str, str]:
    """Hand-parse the flat `key: status` scalars under `development_status:`.

    Mirrors how this script already reads YAML (flat scalar lines, stdlib-only).
    sprint-status.yaml is a single `development_status:` map of one-key-per-line
    `name: status` entries (story keys like `1-1-foo`, epic rows like `epic-1`,
    retrospective and BUG rows). Trailing `# ...` comments and surrounding
    quotes are stripped. Returns the map in file order.
    """
    entries: dict[str, str] = {}
    in_block = False
    block_indent = 0
    for raw in text.splitlines():
        # The map is one top-level key; detect entering/leaving its body by
        # indentation rather than tracking nesting (the file is flat).
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" \t"))
        if not in_block:
            if stripped.rstrip().rstrip(":") == "development_status" and stripped.endswith(":"):
                in_block = True
                block_indent = indent
            continue
        # Inside the block: any line indented at or below the key's own
        # indentation ends it. Ending only at column 0 let a sibling map that
        # followed a nested development_status: get swallowed into the story
        # set, and a duplicate key there overwrote a real row last-wins.
        if indent <= block_indent:
            break
        if ":" not in stripped:
            continue
        key, _, value = stripped.partition(":")
        key = key.strip().strip('"').strip("'")
        # Drop trailing inline comment, then quotes/whitespace.
        value = value.split("#", 1)[0].strip().strip('"').strip("'")
        if key and value:
            entries[key] = value
    return entries


def _epic_id_of(story_key: str) -> str | None:
    """Epic id = the number prefix before the first separator (`-` or `.`).

    `1-1-user-authentication` -> "1", `2.3` -> "2". Non-story rows that carry no
    leading number (none in practice) map to None and are skipped by the caller.
    """
    match = re.match(r"^(\d+)", story_key)
    return match.group(1) if match else None


def _is_story_key(key: str) -> bool:
    """True for per-story rows; False for epic/retrospective/bug bookkeeping rows.

    Story keys begin with the epic number prefix (`1-1-...`, `2.3`). The
    `epic-N`, `epic-N-retrospective`, and `BUG-...` rows are not stories and must
    not be counted toward an Epic's story totals.
    """
    return _epic_id_of(key) is not None


def build_rollup(project_root: Path, impl_artifacts: Path) -> dict:
    """Compact per-Epic story-status summary parsed from sprint-status.yaml.

    Stage 1 selects the target Epic from this summary and computes in-scope as
    the stories whose status is not `done`. Absence of the file is reported, not
    raised.
    """
    sprint_status = _locate_sprint_status(project_root, impl_artifacts)
    if sprint_status is None:
        return {"sprint_status_present": False, "epics": []}

    text = sprint_status.read_text(encoding="utf-8", errors="replace")
    entries = _parse_development_status(text)

    # Group story rows by epic prefix, preserving first-seen epic order.
    epics: dict[str, list[dict]] = {}
    for key, status in entries.items():
        if not _is_story_key(key):
            continue
        epic_id = _epic_id_of(key)
        assert epic_id is not None  # _is_story_key guarantees this
        epics.setdefault(epic_id, []).append({"id": key, "status": status})

    rollup_epics: list[dict] = []
    for epic_id, stories in epics.items():
        counts = {name: 0 for name in STORY_STATUSES}
        for story in stories:
            if story["status"] in counts:
                counts[story["status"]] += 1
        rollup_epics.append(
            {
                "epic": epic_id,
                "story_count": len(stories),
                "counts": counts,
                "stories": stories,
                "all_done": all(s["status"] == "done" for s in stories),
            }
        )

    return {"sprint_status_present": True, "epics": rollup_epics}


def _project_context_count(project_root: Path) -> int:
    """Count project-context.md files (the persistent-facts source)."""
    return sum(1 for _ in project_root.rglob("project-context.md"))


def _skill_roots(project_root: Path) -> tuple[Path, ...]:
    """Where Claude Code loads a skill that a bare-name invocation reaches: the
    project's .claude/skills (where the UCG and BMAD installers copy skills)
    and the personal skills dir, under $CLAUDE_CONFIG_DIR when that relocates
    Claude Code's home-directory files, else ~/.claude."""
    roots = [project_root / ".claude" / "skills"]
    # The pin's manifest hashes each pinned skill's folder in this same
    # personal folder. $CLAUDE_CONFIG_DIR is taken as given, the way Claude
    # Code takes it: no ~ expansion, which would also raise on a ~user this
    # machine does not have. With no resolvable home directory, the project
    # root is the only place. A personal folder this account cannot search (a
    # file, a dangling link, a folder with no search permission) holds no
    # skill _skill_file_present finds, and the manifest records each personal
    # copy there as absent.
    personal = pin_common.personal_skills_folder()
    if personal is not None:
        roots.append(personal)
    return tuple(roots)


def _skill_file_present(path: Path) -> bool:
    try:
        return path.is_file()
    except OSError:
        # A root this process cannot traverse holds no skill it can confirm;
        # reporting the skill missing beats crashing without a payload.
        return False


def _skills_installed(project_root: Path, skill_ids: tuple[str, ...]) -> dict[str, bool]:
    """Per skill, whether a SKILL.md exists under any skill root.

    The skill directory is the evidence, not an install manifest: a manifest
    row does not prove Claude Code can load the skill, and a skill directory
    without its SKILL.md is not a skill Claude Code loads.
    """
    roots = _skill_roots(project_root)
    return {
        skill_id: any(_skill_file_present(root / skill_id / "SKILL.md") for root in roots)
        for skill_id in skill_ids
    }


def _story_skills_installed(project_root: Path) -> dict[str, bool]:
    """Per story skill, whether Claude Code can load it."""
    return _skills_installed(project_root, STORY_SKILLS)


def _tea_skills_installed(project_root: Path, profile: str) -> dict[str, bool]:
    """Per TEA skill the profile delegates to, whether Claude Code can load it."""
    return _skills_installed(project_root, TEA_SKILLS[profile])


def _renamed_tea_skills(project_root: Path) -> list[str]:
    """The `bmad-tea-*` skills under any skill root, sorted.

    Read only to word the blocker: TEA 3.0 publishes the skills UCG calls under
    these names, so finding them where a `bmad-testarch-*` skill is missing
    says which TEA the project has. A root that cannot be listed holds none.
    """
    found: set[str] = set()
    for root in _skill_roots(project_root):
        try:
            entries = list(root.iterdir())
        except OSError:
            continue
        for entry in entries:
            if entry.name.startswith(TEA_RENAMED_PREFIX) and _skill_file_present(
                entry / "SKILL.md"
            ):
                found.add(entry.name)
    return sorted(found)


def _story_skills_detail(project_root: Path, missing: list[str]) -> str:
    """One line (the headless `reason` flattens a blocker to one): what is
    missing, why the run cannot proceed without it, and the fix."""
    return (
        "UCG story skill(s) not installed: %s. The run delegates story creation "
        "to ucg-create-story and implementation to ucg-dev-story, which UCG's "
        "installer copies beside the ultracode-goal skill, and has no substitute "
        "for either (looked for <skill>/SKILL.md under %s). Operator fix (the run "
        "never installs them itself), from the project root: "
        "`npx bmad-module-ultracode-goal update`, or `install` where UCG was never "
        "installed in the project (a plugin-marketplace install ships only the "
        "ultracode-goal skill), so both land in .claude/skills. BMAD's deprecated "
        "bmad-create-story and bmad-dev-story shims are not a stand-in."
        % (", ".join(missing), " and ".join(str(r) for r in _skill_roots(project_root)))
    )


def _tea_skills_detail(
    project_root: Path, profile: str, missing: list[str], renamed: list[str]
) -> str:
    """One line, as the story-skills detail is: what is missing, the TEA
    release UCG supports, and the operator's fix. When `bmad-tea-*` skills
    are installed, it says which TEA that looks like."""
    found = (
        " Found %s instead: that looks like TEA 3.0 or later, which renamed "
        "these skills and which UCG does not support yet." % ", ".join(renamed)
        if renamed
        else ""
    )
    return (
        "TEA skill(s) the %s profile delegates to not installed: %s.%s UCG "
        "supports BMAD 6 with TEA 1.27.x, calls these skills by their "
        "bmad-testarch-* names, and has no substitute for them (looked for "
        "<skill>/SKILL.md under %s). Operator fix (the run never installs TEA "
        "itself), from the project root: install TEA 1.27.x with BMAD Method "
        "6.12.2 or later (`npx bmad-method install`, module `tea`), which "
        "installs TEA 1.27.2 into .claude/skills (an older BMAD 6 installer can "
        "pick a later TEA)."
        % (
            profile,
            ", ".join(missing),
            found,
            " and ".join(str(r) for r in _skill_roots(project_root)),
        )
    )


# A rule that lets a shell run one of the four gh commands release 8.0.0 asked for a rule for: the command word for word,
# then the end, or whatever follows white space, a colon or a star.
_LEFTOVER_GH_RULE = re.compile(r"Bash\((?:gh auth status|gh issue list|gh label create|gh issue create)(?:[\s:*].*)?\)", re.DOTALL)


def _arming_rules_here(project_root: Path) -> frozenset[str]:
    """The allow rules UCG's arming wrote for the repository of `project_root` (launch_steps.arming_rules); none where no
    repository or no state root is found, whose records nothing tells then."""
    try:
        return launch_steps.arming_rules(ucg_records.find_common_dir(project_root))
    except (ucg_records.GitLayoutError, ucg_records.StateRootError, OSError):
        return frozenset()


def _leftover_gh_rules(project_root: Path) -> list[dict]:
    """The gh allow rules of release 8.0.0 the local settings files of `project_root` still hold, one member for each file
    Claude Code reads there (settings_layers.local_files), since each rule is taken out of its own by hand: the `path` of
    the file; under `rules` each entry of its `permissions.allow` that lets one of the four commands run, as it stands and
    in its order, but for those UCG's own arming wrote for the allowlist (launch_steps.arming_rules), which the next one
    would write again, none where the file is absent; and, under `unread`, the path and why that list does not read, `rules`
    null then."""
    listed, own = [], _arming_rules_here(project_root)
    for path in settings_layers.local_files(project_root).files:
        found: dict = {"path": str(path), "rules": [], "unread": None}
        try:
            found["rules"] = [rule for rule in settings_layers.allow_list(path) if _LEFTOVER_GH_RULE.fullmatch(rule) and rule not in own]
        except FileNotFoundError:
            pass
        except (OSError, record_io.RecordError) as error:
            found.update(rules=None, unread=f"{path}: {segment_summary._why(error, path)}")
        listed.append(found)
    return listed


def build_report(
    project_root: Path,
    epic: str,
    tea_config: Path,
    impl_artifacts: Path,
    protected_branches: tuple[str, ...],
    profile: str = "production",
    live_run: str | None = None,
    unread_history: str | None = None,
) -> dict:
    """The report of the default mode, but for what its launch step adds. `live_run` is what the launch would say of a live
    run of another Epic in this checkout, and `unread_history` why that cannot be told (_live_run_words), each None for
    none."""
    cc_raw, cc_ver = _cc_version()
    goal_ok = _meets(cc_ver, MIN_GOAL)
    workflows_ok = _meets(cc_ver, MIN_WORKFLOWS)
    automemory_ok = _meets(cc_ver, MIN_AUTOMEMORY)
    hook_onfailure_ok = _meets(cc_ver, MIN_HOOK_ONFAILURE)

    git_unborn = _git_unborn(project_root)
    git_branch = _git_branch(project_root)
    if git_branch is None and git_unborn:
        git_branch = _git_unborn_branch(project_root)
    git_clean = _git_clean(project_root)

    tea_flags = _read_toml_or_yaml_flags(tea_config)
    artifacts_root = _tea_artifacts_root(project_root, tea_flags)

    framework_kind = _detect_framework(project_root)
    framework_present = framework_kind is not None
    test_artifacts_dirs = _test_artifacts_dirs(artifacts_root)
    sprint_status_present = _sprint_status_present(project_root, impl_artifacts)
    project_context_count = _project_context_count(project_root)
    story_skills = _story_skills_installed(project_root)
    tea_skills = _tea_skills_installed(project_root, profile)
    impl_artifacts_tracked = _impl_artifacts_tracked(project_root, impl_artifacts)

    checks = {
        "cc_version": cc_raw,
        "goal_ok": goal_ok,
        "workflows_ok": workflows_ok,
        "automemory_ok": automemory_ok,
        "hook_onfailure_ok": hook_onfailure_ok,
        "git_branch": git_branch,
        "git_clean": git_clean,
        "git_unborn": git_unborn,
        "framework_present": framework_present,
        "framework_kind": framework_kind,
        "test_artifacts_dirs": test_artifacts_dirs,
        "sprint_status_present": sprint_status_present,
        "project_context_count": project_context_count,
        "tea_flags": tea_flags,
        "story_skills": story_skills,
        "tea_skills": tea_skills,
        "impl_artifacts_tracked": impl_artifacts_tracked,
        "leftover_gh_rules": _leftover_gh_rules(project_root),
    }

    blockers: list[dict] = []

    # --- Mechanical blockers (each counts toward the budget) ---

    # They head the list: nothing below is this run's to clear in a tree another run works in, or may.
    anothers = live_run is not None or unread_history is not None
    for found, detail in (("live_run", live_run), ("run_history", unread_history)):
        if detail is not None:
            # The other session ends its run, or this Epic goes to a folder of its own, or the chain is mended: each is the
            # operator's.
            blockers.append({"id": found, "kind": "git", "severity": "high", "detail": detail, "remediable": False})

    # Primitive versions: any one being below minimum blocks the unattended run.
    if not (goal_ok and workflows_ok and automemory_ok and hook_onfailure_ok):
        detail = _cc_version_detail(cc_raw, _below_minimums(cc_ver))
        blockers.append(
            {
                "id": "cc_version",
                "kind": "version",
                "severity": "high",
                "detail": detail,
                # The script can't upgrade the host; the LLM prompts the user.
                "remediable": False,
            }
        )

    missing_skills = [s for s, present in story_skills.items() if not present]
    if missing_skills:
        blockers.append(
            {
                "id": "story_skills",
                "kind": "dependency",
                "severity": "high",
                "detail": _story_skills_detail(project_root, missing_skills),
                # Re-running UCG's installer is the operator's call; the
                # remediation pass neither installs the skills nor works
                # around their absence.
                "remediable": False,
            }
        )

    missing_tea = [s for s, present in tea_skills.items() if not present]
    if missing_tea:
        blockers.append(
            {
                "id": "tea_skills",
                "kind": "dependency",
                "severity": "high",
                "detail": _tea_skills_detail(
                    project_root, profile, missing_tea, _renamed_tea_skills(project_root)
                ),
                # The run cannot install TEA: BMAD's installer does, and which
                # TEA release a project runs is the operator's call. Nor can it
                # work around a missing one: no other skill writes the
                # artifacts Stage 3 and the gate read.
                "remediable": False,
            }
        )

    if not framework_present:
        blockers.append(
            {
                "id": "framework_present",
                "kind": "framework",
                "severity": "medium",
                "detail": "No test framework detected at project root "
                "(looked for a playwright/cypress/jest/vitest config, a pytest "
                "config or conftest.py, or a package.json `test` script). "
                "ATDD halts without one.",
                # Remediation pass scaffolds via bmad-testarch-framework.
                "remediable": True,
            }
        )

    if git_unborn:
        baseline = "a baseline of the project (its BMAD install, planning artifacts and skeleton)"
        if git_branch in protected_branches:
            where = "Commit %s on '%s' yourself, then re-run." % (baseline, git_branch)
        else:
            # A baseline committed on an unborn Epic branch would be that
            # branch's root, with no protected base under it: deleting the
            # branch, the run's only undo, would delete the pre-run tree too.
            base = protected_branches[0] if protected_branches else "main"
            where = (
                "Point HEAD at your base branch first (`git symbolic-ref HEAD "
                "refs/heads/%s`), commit %s there yourself, then re-run; never "
                "commit the baseline on an Epic branch." % (base, baseline)
            )
        blockers.append(
            {
                "id": "git_unborn",
                "kind": "git",
                "severity": "high",
                "detail": "HEAD on '%s' has no commit yet (a fresh `git init`, or an "
                "orphan branch). %s The run never makes the commit its Epic branch "
                "would start from: that commit would sit outside its only rollback, "
                "the Epic branch." % (git_branch or "HEAD", where),
                # What the baseline holds is the operator's call. A remediation
                # commit here would become the root commit, on the protected
                # branch or on an Epic branch with nothing under it.
                "remediable": False,
            }
        )

    if git_clean is False and not anothers:
        blockers.append(
            {
                "id": "git_clean",
                "kind": "git",
                "severity": "medium",
                "detail": "Working tree is dirty; a per-green-story commit needs a clean base.",
                "remediable": True,
            }
        )
    elif git_clean is None:
        blockers.append(
            {
                "id": "git_repo",
                "kind": "git",
                "severity": "high",
                "detail": "git status failed; project-root may not be a git repository.",
                "remediable": False,
            }
        )

    if git_branch is not None and git_branch in protected_branches and not anothers:
        blockers.append(
            {
                "id": "git_branch",
                "kind": "git",
                "severity": "medium",
                "detail": "On protected branch '%s'; the epic must run on its own branch."
                % git_branch,
                "remediable": True,
            }
        )

    budget = len(blockers)
    return {
        "green": budget == 0,
        "budget": budget,
        "blockers": blockers,
        "checks": checks,
    }


# --- Resume manifest (--assert-armed) ----------------------------------------
# One deterministic read of the environment a resume must re-assert, replacing
# the tool-action-per-fact sweep the resume rule otherwise spends turns on.
# The script ASSERTS; it never acts: the two model-owned writes on a resume
# (re-latching from this run's own measurement, and writing a boundary story's
# fresh baseline) stay with the conductor, and exit 0 certifies neither.

# The five env vars preflight step 5 injects so the hooks enforce the resolved
# config rather than their hardcoded fallbacks. A var may live either in the
# hook command string in settings.local.json or in the process env the hooks
# inherit (preflight.md permits both); this checker accepts both, because
# fail-closing on a legitimate arming would teach operators to skip the check.
HOOK_ENV_VARS = (
    "ULTRACODE_PROTECTED_BRANCHES",
    "ULTRACODE_IMPL_ARTIFACTS",
    "ULTRACODE_MAX_TURNS",
    "ULTRACODE_EPIC_BRANCH_PREFIX",
    "ULTRACODE_TEST_ARTIFACTS",
)

_GUARD_SCRIPT = "guard_pretooluse.py"
_BUDGET_SCRIPT = "budget_stop.py"


def _hook_entries(settings: dict) -> list[tuple[str, str | None, dict]]:
    """Every (event, matcher, inner item) nested under hooks.<Event>[].hooks[]
    whose item carries a string `command`.

    The entries are nested, not top-level (preflight.md's stale-hook bullet
    documents the shape); a malformed layer contributes nothing rather than
    raising, because an unreadable arming must read as NOT armed, never crash.
    The EVENT is part of the identity on purpose: a guard command sitting under
    hooks.Stop is never invoked before a tool call, so an event-blind read would
    certify an arming that enforces nothing.
    """
    out: list[tuple[str, str | None, dict]] = []
    hooks = settings.get("hooks")
    if not isinstance(hooks, dict):
        return out
    for event, groups in hooks.items():
        if not isinstance(event, str) or not isinstance(groups, list):
            continue
        for group in groups:
            if not isinstance(group, dict):
                continue
            matcher = group.get("matcher")
            inner = group.get("hooks")
            if not isinstance(inner, list):
                continue
            for entry in inner:
                if isinstance(entry, dict) and isinstance(entry.get("command"), str):
                    out.append((event, matcher if isinstance(matcher, str) else None, entry))
    return out


def _hook_commands(settings: dict) -> list[tuple[str, str | None, str]]:
    """Every (event, matcher, command) triple nested under hooks.<Event>[].hooks[]."""
    return [(e, m, entry["command"]) for e, m, entry in _hook_entries(settings)]


# A leading `NAME=value` word: an assignment the shell applies to the command
# that follows it, not a command of its own. It is read on the word as written:
# the shell takes a word for one only when its name and its "=" are unquoted
# (`KEY='a b'` is one; `'KEY=a b'`, `"KEY=a b"`, `KEY"=v"` and `\KEY=v` are
# the command dash and bash run, and exit 127 for).
_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
# The operators a shell reads outside quotes, longest first: those that end a
# command or join it to another (POSIX sh's, a newline, and bash's `|&`), and
# those that redirect its input or output (POSIX sh's, and bash's `&>`, `&>>`
# and `<<<`). Claude Code runs a hook command through a shell, so any of them
# makes the hook more than `<env> uv run <script>`.
_CONTROL_OPERATORS = frozenset({"&&", "||", ";;", "|&", ";", "&", "|", "(", ")", "\n"})
_SHELL_OPERATORS = tuple(
    sorted(
        _CONTROL_OPERATORS | {"<<<", "<<-", "&>>", "<<", ">>", "<&", ">&", "<>", ">|", "&>", "<", ">"},
        key=len,
        reverse=True,
    )
)


def _last_path_part(word: str) -> str:
    return re.split(r"[/\\]", word)[-1]


# A `$` the shell expands before it runs the command: a parameter (`$HOME`,
# `$1`, `$@`), `${...}`, `$(...)`, `$((...))` or bash's `$[...]`, in double
# quotes or outside them, and outside them bash's `$'...'` and `$"..."` too,
# which dash reads as a `$` and a quoted word (`$'25'` is `25` in bash, `$25`
# in dash). A `$` before anything else (a space, the end of the word) stays a
# `$`. A backtick starts a command substitution in double quotes or outside
# them; outside them a `*`, `?` or `[` makes a word a pattern the shell
# matches against file names, and a `{` may start bash's brace expansion
# (`{a,b}`).
_EXPANDS_IN_DOUBLE_QUOTES = re.compile(r"\$[A-Za-z0-9_{(\[@*#?$!-]|`")
_EXPANDS = re.compile(r"\$[A-Za-z0-9_{(\[@*#?$!'\"-]|[`*?[{]")
_PARAMETER = re.compile(r"\$(?:[A-Za-z_][A-Za-z0-9_]*|[0-9@*#?$!-])")
_BRACKET = re.compile(r"\[[^\]\s]*\]?")


def _expansion_end(command: str, index: int) -> int:
    """Where the expansion that starts at `index` (`_EXPANDS`) ends, to show
    it in a problem: past its closing backtick, quote, parenthesis, brace or
    bracket, nested parentheses and braces counted and quotes not read, or at
    the end of the command where none closes it."""
    opener = command[index : index + 2]
    if opener[0] == "{" or opener in ("$(", "${"):
        bracket = "(" if opener == "$(" else "{"
        depth = 0
        for cursor in range(index, len(command)):
            if command[cursor] == bracket:
                depth += 1
            elif command[cursor] == (")" if bracket == "(" else "}"):
                depth -= 1
                if depth == 0:
                    return cursor + 1
        return len(command)
    if opener[0] == "`" or opener in ("$'", '$"'):
        quote = opener[-1] if opener[0] == "$" else "`"
        close = command.find(quote, index + (2 if opener[0] == "$" else 1))
        return len(command) if close < 0 else close + 1
    if opener == "$[":
        match = _BRACKET.match(command, index + 1)
    else:
        match = (_BRACKET if opener[0] == "[" else _PARAMETER).match(command, index)
    return match.end() if match is not None else index + 1


def _substitutes_a_command(expansion: str) -> bool:
    """Is this expansion a command substitution, which runs a command that
    reads the stdin the script would read (`$(cat)`, a backtick), rather
    than arithmetic (`$((1+1))`) or a parameter?"""
    return expansion.startswith("`") or (expansion.startswith("$(") and not expansion.startswith("$(("))


def _shell_tokens(command: str) -> list[tuple[str, str, str, int, int]] | None:
    """The command's tokens as a POSIX shell reads them, or None when its
    quoting does not parse (a quote left open).

    Each is (kind, text, raw, start, end): kind "word", with its text the word
    once its quotes and escapes are removed and raw the word as written, or
    "control" or "redirect" for an operator, with a redirection's file
    descriptor (`2>`) in it, or "expansion" for what the shell expands
    (`_EXPANDS`), with its text as far as `_expansion_end` reads it,
    right after the word that holds it. start and end place the token in
    `command`. Single quotes keep everything to the next one; in double quotes
    a backslash escapes only `$`, a backtick, `"`, `\\` and a newline; outside
    them it escapes the next character, and a backslash before a newline joins
    the two lines. A `#` that starts a word starts a comment, to the end of
    the line. Nothing is expanded: a word holds `$NAME` as written, beside the
    expansion token that names it.
    """
    tokens: list[tuple[str, str, str, int, int]] = []
    expansions: list[tuple[str, str, str, int, int]] = []  # in the word under way
    text: list[str] = []
    raw: list[str] = []
    start = -1  # where the word under way starts; -1 while there is none
    index, size = 0, len(command)

    def flush(end: int) -> None:
        nonlocal start
        if start >= 0:
            tokens.append(("word", "".join(text), "".join(raw), start, end))
            tokens.extend(expansions)
            expansions.clear()
            text.clear()
            raw.clear()
            start = -1

    def expansion(at: int) -> None:
        end = _expansion_end(command, at)
        expansions.append(("expansion", command[at:end], command[at:end], at, end))

    while index < size:
        char = command[index]
        if start < 0 and char == "#":
            newline = command.find("\n", index)
            index = size if newline < 0 else newline
            continue
        if char in " \t":
            flush(index)
            index += 1
            continue
        if char == "\\" and command.startswith("\\\n", index):
            index += 2
            continue
        operator = next((o for o in _SHELL_OPERATORS if command.startswith(o, index)), None)
        if operator is not None:
            begin = index
            # A redirection's file descriptor: digits alone, right before it.
            if operator not in _CONTROL_OPERATORS and start >= 0 and re.fullmatch(r"[0-9]+", "".join(raw)):
                begin, start = start, -1
                text.clear()
                raw.clear()
            flush(index)
            kind = "control" if operator in _CONTROL_OPERATORS else "redirect"
            tokens.append((kind, command[begin : index + len(operator)], operator, begin, index + len(operator)))
            index += len(operator)
            continue
        if start < 0:
            start = index
        if char == "\\":
            escaped = command[index + 1 : index + 2]
            text.append(escaped or "\\")  # a backslash that ends the command stays
            raw.append(command[index : index + 2])
            index += 2
        elif char == "'":
            close = command.find("'", index + 1)
            if close < 0:
                return None
            text.append(command[index + 1 : close])
            raw.append(command[index : close + 1])
            index = close + 1
        elif char == '"':
            cursor = index + 1
            while cursor < size and command[cursor] != '"':
                if command[cursor] == "\\" and command[cursor + 1 : cursor + 2] in ("$", "`", '"', "\\", "\n"):
                    if command[cursor + 1] != "\n":
                        text.append(command[cursor + 1])
                    cursor += 2
                    continue
                if _EXPANDS_IN_DOUBLE_QUOTES.match(command, cursor):
                    expansion(cursor)
                text.append(command[cursor])
                cursor += 1
            if cursor >= size:
                return None
            raw.append(command[index : cursor + 1])
            index = cursor + 1
        else:
            if _EXPANDS.match(command, index):
                expansion(index)
            text.append(char)
            raw.append(char)
            index += 1
    flush(size)
    return tokens


# How uv reads the options of a hook command, as uv 0.12.15 defines them (the
# global ones, and those of `uv run` and of each argument group it reads, the
# ones `--help` hides too), each tried against that binary. Before `run` uv
# takes its global options alone (`uv --python 3.12 run` exits 2), after it
# those and `uv run`'s own. A flag takes no value (`--offline=true` exits 2);
# an option that takes one takes it glued (`--python=3.12`, `-p3.12`) or in
# the next word, which must not start with "-" (`--python -q` exits 2). Read
# as flags, values took the script's place, and read as uv's, an option uv
# refuses there passed. An option a later uv adds reads as one uv does not
# take, which fails safe: the re-merge rewrites the command as preflight does.
_UV_GLOBAL_FLAGS = frozenset(
    {
        "--allow-python-downloads", "--isolated", "--managed-python", "-n", "--native-tls", "--no-cache",
        "--no-cache-dir", "--no-color", "--no-config", "--no-installer-metadata", "--no-managed-python",
        "--no-native-tls", "--no-offline", "--no-preview", "--no-progress", "--no-python-downloads",
        "--no-system-certs", "--offline", "--preview", "-q", "--quiet", "--system-certs", "-v", "--verbose",
    }
)
_UV_GLOBAL_VALUES = frozenset(
    {
        "--allow-insecure-host", "--cache-dir", "--color", "--config-file", "--directory", "--preview-feature",
        "--preview-features", "--project", "--python-fetch", "--python-preference", "--trusted-host",
    }
)
_UV_RUN_FLAGS = frozenset(
    {
        "--active", "--all-extras", "--all-groups", "--all-packages", "--binary", "--build", "--build-isolation",
        "--compile", "--compile-bytecode", "--dev", "--editable", "--exact", "--force-reinstall", "--frozen",
        "--gui-script", "--inexact", "--locked", "--no-active", "--no-all-extras", "--no-binary", "--no-build",
        "--no-build-isolation", "--no-compile", "--no-compile-bytecode", "--no-default-groups", "--no-dev",
        "--no-editable", "--no-env-file", "--no-exact", "--no-frozen", "--no-index", "--no-locked", "--no-project",
        "--no-refresh", "--no-reinstall", "--no-sources", "--no-sync", "--no-upgrade", "--no_workspace",
        "--only-dev", "--pre", "--refresh", "--reinstall", "-s", "--script", "--show-resolution", "-U", "--upgrade",
    }
)
_UV_RUN_VALUES = frozenset(
    {
        "-C", "--config-setting", "--config-settings", "--config-settings-package", "--default-index", "--env-file",
        "--exclude-newer", "--exclude-newer-package", "--extra", "--extra-index-url", "-f", "--find-links",
        "--fork-strategy", "--group", "-i", "--index", "--index-strategy", "--index-url", "--keyring-provider",
        "--link-mode", "--max-recursion-depth", "--no-binary-package", "--no-build-isolation-package",
        "--no-build-package", "--no-editable-package", "--no-extra", "--no-group", "--no-sources-package",
        "--only-group", "-P", "-p", "--package", "--prerelease", "--prerelease-package", "--python",
        "--python-platform", "--refresh-package", "--reinstall-package", "--resolution", "--upgrade-group",
        "--upgrade-package", "-w", "--with", "--with-editable", "--with-requirements",
    }
)
# The spellings of an option uv names another way in its errors.
_UV_ALIASES = {
    "--trusted-host": "--allow-insecure-host", "--compile": "--compile-bytecode",
    "--config-settings": "--config-setting", "-C": "--config-setting", "-f": "--find-links", "-i": "--index-url",
    "--no-exact": "--inexact", "--no-cache-dir": "--no-cache", "-n": "--no-cache",
    "--no-compile": "--no-compile-bytecode", "--no_workspace": "--no-project",
    "--preview-feature": "--preview-features", "-p": "--python", "-q": "--quiet",
    "--force-reinstall": "--reinstall", "-s": "--script", "-U": "--upgrade", "-P": "--upgrade-package",
    "-v": "--verbose", "-w": "--with",
}
# The options uv takes twice in one place. It refuses any other given twice
# there (`--offline --offline` exits 2), though once before `run` and once
# after it is fine.
_UV_REPEATABLE = frozenset(
    {
        "--allow-insecure-host", "--config-setting", "--config-settings-package", "--env-file",
        "--exclude-newer-package", "--extra", "--extra-index-url", "--find-links", "--group", "--index",
        "--no-binary-package", "--no-build-isolation-package", "--no-build-package", "--no-editable-package",
        "--no-extra", "--no-group", "--no-sources-package", "--only-group", "--prerelease-package",
        "--preview-features", "--quiet", "--refresh-package", "--reinstall-package", "--upgrade-group",
        "--upgrade-package", "--verbose", "--with", "--with-editable", "--with-requirements",
    }
)
# The pairs of options uv 0.12.15 refuses together, by the names uv gives
# them, measured by running every pair of its options through `sh -c`, each
# with a value it takes alone: those it refuses in one place, on either side
# of `run` ("cannot be used with", exit 2), and those it refuses with one
# before `run` and the other after it. The two lists differ. clap's own pairs
# hold in one place only (`uv -q run -v` runs the script), and uv's own
# (`--offline` with `--refresh`, `--managed-python` with
# `--python-preference`) in both. A flag beside its negation uv reads
# last-wins in one place (`uv run --offline --no-offline` runs the script),
# but for `--allow-python-downloads`, and refuses across `run` ("Boolean
# flags on different levels are currently not supported").
_UV_CONFLICTS = frozenset(
    frozenset(pair)
    for pair in (
        ("--all-extras", "--extra"),
        ("--all-extras", "--only-group"),
        ("--all-groups", "--only-dev"),
        ("--all-groups", "--only-group"),
        ("--all-packages", "--package"),
        ("--allow-python-downloads", "--no-python-downloads"),
        ("--color", "--no-color"),
        ("--dev", "--only-group"),
        ("--extra", "--only-group"),
        ("--frozen", "--locked"),
        ("--frozen", "--no-sources"),
        ("--frozen", "--upgrade"),
        ("--group", "--only-dev"),
        ("--group", "--only-group"),
        ("--gui-script", "--script"),
        ("--locked", "--upgrade"),
        ("--managed-python", "--python-preference"),
        ("--no-dev", "--only-dev"),
        ("--no-managed-python", "--python-preference"),
        ("--no-project", "--package"),
        ("--offline", "--refresh"),
        ("--offline", "--refresh-package"),
        ("--quiet", "--verbose"),
    )
)
_UV_ACROSS_CONFLICTS = frozenset(
    frozenset(pair)
    for pair in (
        ("--allow-python-downloads", "--no-python-downloads"),
        ("--managed-python", "--python-preference"),
        ("--native-tls", "--no-native-tls"),
        ("--no-managed-python", "--python-preference"),
        ("--offline", "--no-offline"),
        ("--offline", "--refresh"),
        ("--offline", "--refresh-package"),
        ("--preview", "--no-preview"),
        ("--system-certs", "--no-system-certs"),
    )
)
# The options that end a command line without running the script, as the
# predicate the problem names. Each prints and exits 0, so a guard handed to
# one never runs and Claude Code reads its exit as no objection: uv's version
# and help before `run`, its help after it, and `--show-settings` in either
# place. `uv run -m <name>` runs a module, not a script file.
_PRINTS_VERSION = "print its version and exit, not run a script"
_PRINTS_HELP = "print its help and exit, not run a script"
_PRINTS_SETTINGS = "print its settings and exit, not run a script"
_UV_STOPS = {
    "-V": _PRINTS_VERSION, "--version": _PRINTS_VERSION, "-h": _PRINTS_HELP, "--help": _PRINTS_HELP,
    "--show-settings": _PRINTS_SETTINGS,
}
_UV_RUN_STOPS = {
    "-m": "run a module, not a script", "--module": "run a module, not a script",
    "-h": _PRINTS_HELP, "--help": _PRINTS_HELP, "--show-settings": _PRINTS_SETTINGS,
}
# The values uv 0.12.15 takes for each option whose value is one of a set:
# clap's names and aliases, hidden ones included, read from uv's sources, and
# each run against the binary in both spellings (`--color never`,
# `--color=never`) and, for a global one, on both sides of `run`. Case
# counts. Any other value is a usage error, exit 2, before uv runs anything.
_MANYLINUX = ["manylinux2014"] + ["manylinux_2_%d" % minor for minor in (17, 28, *range(31, 41))]
_UV_CHOICES = {
    "--color": frozenset({"auto", "always", "never"}),
    "--fork-strategy": frozenset({"fewest", "requires-python"}),
    "--index-strategy": frozenset(
        {"first-index", "first-match", "unsafe-first-match", "unsafe-any-match", "unsafe-best-match"}
    ),
    "--keyring-provider": frozenset({"disabled", "subprocess"}),
    "--link-mode": frozenset({"clone", "reflink", "copy", "hardlink", "symlink"}),
    "--prerelease": frozenset({"disallow", "allow", "if-necessary", "explicit", "if-necessary-or-explicit"}),
    "--python-fetch": frozenset({"automatic", "manual", "never"}),
    "--python-preference": frozenset({"only-managed", "managed", "system", "only-system"}),
    "--resolution": frozenset({"highest", "lowest", "lowest-direct"}),
    "--python-platform": frozenset(
        [
            "windows", "linux", "macos", "x86_64-pc-windows-msvc", "aarch64-pc-windows-msvc", "i686-pc-windows-msvc",
            "x86_64-unknown-linux-gnu", "aarch64-unknown-linux-gnu", "x86_64-unknown-linux-musl",
            "aarch64-unknown-linux-musl", "s390x-unknown-linux-gnu", "powerpc64le-unknown-linux-gnu",
            "loongarch64-unknown-linux-gnu", "riscv64-unknown-linux", "x86_64-apple-darwin", "aarch64-apple-darwin",
            "x86_64-linux-android", "aarch64-linux-android", "wasm32-pyodide2024", "wasm32-pyodide2025",
            "arm64-apple-ios", "arm64-apple-ios-simulator", "x86_64-apple-ios-simulator",
        ]
        + ["%s-%s" % (arch, tag) for arch in ("x86_64", "aarch64", "ppc64le", "s390x") for tag in _MANYLINUX]
        + ["%s_%s" % (tag, arch) for arch in ("x86_64", "aarch64", "ppc64le", "s390x") for tag in _MANYLINUX]
        + ["loongarch64-manylinux_2_%d" % minor for minor in range(36, 41)]
        + ["manylinux_2_%d_loongarch64" % minor for minor in range(36, 41)]
    ),
}
# The options whose value is a whole number, with the largest uv takes. clap
# reads it as a signed number before it checks the range, so `+5`, `007` and a
# glued `=-0` pass, while `5.0`, `1_000` and ` 5` exit 2.
_UV_NUMBERS = {"--max-recursion-depth": 4294967295}
_WHOLE_NUMBER = re.compile(r"[+-]?[0-9]+")
# The value options uv 0.12.15 takes an empty value for, in its own word
# (`--with ''`) or glued (`--with=`), by the name uv gives each. Each of the
# others, given one, exits 2 before uv runs anything ("a value is required",
# or "invalid value ''"). An empty `--python` asks for no Python, so the
# script's header chooses it.
_UV_EMPTY_OK = frozenset(
    {
        "--allow-insecure-host", "--default-index", "--env-file", "--extra-index-url", "--find-links", "--index",
        "--index-url", "--python", "--with", "--with-editable", "--with-requirements",
    }
)
# The options that make `uv run` read the script's lockfile (`<script>.lock`
# beside it), which preflight never writes and the skill does not ship: uv
# 0.12.15 exits 2 on either, "Unable to find lockfile for Python script".
_UV_LOCKFILE_FLAGS = ("--frozen", "--locked")
# The lowest Python both hooks' headers allow (`requires-python =
# ">=3.11,<3.16"`), as (major, minor). Given `--python`, uv runs the script
# on the Python that request selects, the newest installed one it admits,
# with only a warning when the header does not allow it: uv 0.12.15 ran
# `--python 3.10` on 3.10.21 and `--python '<=3.11'` on 3.10.21 where no
# 3.11.0 was installed, and on 3.9 the guard crashes at import (exit 1).
# Which Python a request selects depends on what the machine has installed,
# so the minimum holds everywhere only for a request whose every Python
# meets it.
_SCRIPT_PYTHON_MINIMUM = (3, 11)
# How uv reads a `--python` request as a version, in any case, trimmed: an
# optional implementation name, joined by nothing, "@" or "-", then a version
# (`3.10`, `v3.10.21`, `310`, with a suffix such as `t`, `+gil`, `rc1` or a
# platform) or a set of specifiers (`>=3.11,<3.13`). uv 0.12.15 reads
# whitespace after the name or its "@" or "-" as nothing (`cpython 3.10`,
# `cpython@ 3.10` and `cpython- 3.10` ran 3.10), and none before them
# (`cpython @3.10` named no Python it found). It joins a name to a set of
# specifiers as it joins one to a version (`cpython-<3.11` and
# `cpython@<3.11` ran 3.10). A name alone, `any` or
# `default` asks for any version. A path or a program name names none.
_PY_IMPLEMENTATION = r"(?:cpython|cp|python|pypy|pp|graalpy|gp|pyodide)"
_PY_ANY_VERSION = re.compile(r"%s@?|any|default" % _PY_IMPLEMENTATION, re.IGNORECASE | re.ASCII)
_PY_VERSION = re.compile(
    r"(?:%s[@-]?\s*)?v?(?P<version>[0-9]+(?:\.[0-9]+){0,2})[a-z0-9_+.-]*" % _PY_IMPLEMENTATION,
    re.IGNORECASE | re.ASCII,
)
_PY_SPECIFIERS = re.compile(
    r"(?:%s[@-]?\s*)?(?P<specifiers>[<>=!~].*)" % _PY_IMPLEMENTATION, re.IGNORECASE | re.ASCII
)
_PY_SPECIFIER = re.compile(
    r"\s*(?P<operator>===|==|!=|~=|<=|>=|<|>)\s*v?(?P<version>[0-9]+(?:\.[0-9]+)*)(?:\.\*)?\s*", re.ASCII
)
# A word that names a Python, by name or by path. `uv run` reads the script's
# inline metadata (its `# /// script` header) only when it runs the script
# itself. Handed to `python`, or to any other program, the script runs as that
# program's argument, so the header's Python minimum does not hold, and the
# script is no longer isolated from the project it runs in. uv 0.12.15, given
# `uv run python <script>`, ran Python 3.10 where a `.python-version` named it,
# created a project's `.venv` and `uv.lock`, and exited 1 without running the
# script when that project failed to build; and it found no `python3.12` to
# spawn, with a 3.12 it manages installed, whenever it selected another Python.
_PYTHON = re.compile(r"^python(?:\d+(?:\.\d+)?)?w?(?:\.exe)?$", re.IGNORECASE)


def _number(digits: str) -> int:
    """A run of ASCII digits as a number, one too long for int() to read
    from a string (past 4300 digits) read as the largest a version holds."""
    digits = digits.lstrip("0") or "0"
    return int(digits) if len(digits) <= 9 else 999_999_999


def _release(version: str) -> tuple[int, int]:
    """(major, minor) of a version uv reads, `0` for a minor it leaves out.
    Without a dot uv reads the first digit as the major (`310` is 3.10,
    `0312` 3.12). A specifier's version is read the same way, which can only
    lower its bound (`>=310` reads as 3.10, never as 310)."""
    if "." not in version:
        version = version.lstrip("0") or "0"
        version = version[0] + ("." + version[1:] if len(version) > 1 else "")
    parts = [_number(part) for part in version.split(".")]
    return parts[0], parts[1] if len(parts) > 1 else 0


def _python_admits_older(request: str) -> bool:
    """Does this `--python` request admit a Python below the hooks' minimum?

    True for a version below it, a set of specifiers whose lower bound is
    below it (`<3.12`, `>=3.9`, `!=3.12` set none above it), and a request
    for any version. False for an empty request, which leaves the choice to
    the script's header, and for one this cannot read as a version (a path,
    a program name), which is not judged.
    """
    request = request.strip()
    if not request:
        return False
    if _PY_ANY_VERSION.fullmatch(request):
        return True
    plain = _PY_VERSION.fullmatch(request)
    if plain is not None:
        return _release(plain.group("version")) < _SCRIPT_PYTHON_MINIMUM
    specified = _PY_SPECIFIERS.fullmatch(request)
    if specified is None:
        return False
    lowest = (0, 0)
    for specifier in specified.group("specifiers").split(","):
        clause = _PY_SPECIFIER.fullmatch(specifier)
        if clause is None:
            return False
        if clause.group("operator") not in ("<", "<=", "!="):
            lowest = max(lowest, _release(clause.group("version")))
    return lowest < _SCRIPT_PYTHON_MINIMUM


def _uv_options(words: list[str], index: int, after_run: bool) -> tuple[int, str | None, list[str]]:
    """(index of the first word past uv's options, why uv would not run the
    script as its header asks or None, each option read by the name uv gives
    it).

    Before `run` the options are uv's global ones, and `--` there leaves uv no
    command; after it `uv run`'s own join them, and `--` ends them. A short
    cluster (`-qp`) reads letter by letter: a letter that takes a value takes
    the rest of the word, or the next word when it is the last. A value is
    judged where uv's parser judges it, against a fixed set, as a number or
    as empty (`_UV_CHOICES`, `_UV_NUMBERS`, `_UV_EMPTY_OK`), and a Python
    request against the minimum the hooks' headers set
    (`_SCRIPT_PYTHON_MINIMUM`).
    """
    who = "uv run" if after_run else "uv"
    flags = _UV_GLOBAL_FLAGS | _UV_RUN_FLAGS if after_run else _UV_GLOBAL_FLAGS
    values = _UV_GLOBAL_VALUES | _UV_RUN_VALUES if after_run else _UV_GLOBAL_VALUES
    stops = _UV_RUN_STOPS if after_run else _UV_STOPS
    read: list[str] = []

    def refuse(what: str) -> str:
        return "%s would %s, and run no script" % (who, what)

    def unknown(name: str) -> str:
        if not after_run and (name in _UV_RUN_FLAGS or name in _UV_RUN_VALUES or name in _UV_RUN_STOPS):
            return refuse('refuse "%s", an option it takes only after run' % name)
        return refuse('refuse "%s", an option it does not take' % name)

    def note(name: str) -> str | None:
        option = _UV_ALIASES.get(name, name)
        if option in read and option not in _UV_REPEATABLE:
            return refuse('refuse "%s" twice' % option)
        for earlier in read:
            if frozenset((earlier, option)) in _UV_CONFLICTS:
                return refuse('refuse "%s" beside "%s"' % (earlier, option))
        read.append(option)
        return None

    def value_problem(name: str, value: str | None, separate: bool) -> str | None:
        """Why uv would not take `value`, glued on or the next word (None when
        the command ends first, which leaves no script to find)."""
        if value is None:
            return None
        bad = refuse('not take "%s" as the value of "%s"' % (value, name))
        if separate and value.startswith("-") and value != "-":
            return bad  # uv reads the word as an option
        option = _UV_ALIASES.get(name, name)
        if value == "" and option not in _UV_EMPTY_OK:
            return bad
        if option == "--python" and _python_admits_older(value):
            return (
                'uv run would let "%s %s" select a Python below the %d.%d minimum the script\'s header sets, and '
                "uv runs the script on one with only a warning, so that minimum would not hold"
                % ((name, value.strip()) + _SCRIPT_PYTHON_MINIMUM)
            )
        if name in _UV_CHOICES:
            return None if value in _UV_CHOICES[name] else bad
        if name in _UV_NUMBERS:
            # Its digits past the sign and leading zeros, so no word is too
            # long for int() to read.
            digits = value.lstrip("+-").lstrip("0") or "0"
            whole = _WHOLE_NUMBER.fullmatch(value) is not None and (digits == "0" or not value.startswith("-"))
            return None if whole and len(digits) <= 10 and int(digits) <= _UV_NUMBERS[name] else bad
        return None

    while index < len(words):
        word = words[index]
        if word == "--":
            if after_run:
                return index + 1, None, read
            return index, 'uv would take no command after "--", and run no script', read
        if not word.startswith("-") or word == "-":
            return index, None, read
        index += 1
        if word.startswith("--"):
            name, glued, value = word.partition("=")
            if name in stops:
                return index - 1, "%s would %s" % (who, stops[name]), read
            if name in values:
                if glued:
                    problem = value_problem(name, value, separate=False)
                else:
                    problem = value_problem(name, words[index] if index < len(words) else None, separate=True)
                    index += 1  # its value is the next word
            elif name in flags:
                problem = refuse('refuse "%s", a value for an option that takes none' % word) if glued else None
            else:
                problem = unknown(name)
            problem = problem or note(name)
            if problem is not None:
                return index - 1, problem, read
            continue
        for position, letter in enumerate(word[1:], start=1):
            name = "-" + letter
            if name in stops:
                return index - 1, "%s would %s" % (who, stops[name]), read
            if name not in values and name not in flags:
                return index - 1, unknown(name), read
            problem = None
            if name in values:
                if position < len(word) - 1:
                    # clap takes `-p=3.12` as `-p3.12`: one "=" after the
                    # letter is no part of the value (`-C=` gives an empty one).
                    glued = word[position + 1 :]
                    problem = value_problem(name, glued[1:] if glued.startswith("=") else glued, separate=False)
                else:
                    problem = value_problem(name, words[index] if index < len(words) else None, separate=True)
                    index += 1  # its value is the next word
            problem = problem or note(name)
            if problem is not None:
                return index - 1, problem, read
            if name in values:
                break
    return index, None, read


def _command_problem(command: str, script: str) -> str | None:
    """Why `script` would not run from this hook command as preflight writes
    it, or None.

    Preflight writes each UCG hook as `<env> uv run '<path to the script>'`:
    leading NAME=value words, then `uv run` and the script path, with each
    injected value and the path in single quotes. Claude Code hands the string
    to a shell, which splits it at every unquoted space, so an unquoted value
    or path that holds one (a project under `~/My Projects`) makes the rest of
    it the command the shell runs (exit 127), or the file `uv run` is given
    (uv exits 2, or 1 where the project it syncs first fails to build or its
    requirements cannot be satisfied, though 2 where the network fails), and
    the hook never starts. Under the guard's `"onFailure": "block"` each
    refuses every tool call. On Stop, exit 127 and exit 1 are non-blocking
    errors, so each stop goes through uncounted, and exit 2 sends each stop
    back, up to eight times in a row. The command is read as a POSIX shell
    reads it (`_shell_tokens`) and never run, so the script path is not
    opened: a moved skill is not this check's to find.

    A leading word is an assignment only as the shell takes one, with its
    name and "=" unquoted: `'KEY=a b'` is the command the shell runs. A
    control operator (`;`, `&`, `&&`, `||`, `|`, a newline, a parenthesis)
    or a redirection (`<`, `>`, `2>&1`) outside quotes fails the command,
    before or after the script: preflight writes none, and with one the
    script may read no hook event (`< /dev/null`, or `&`, which hands it an
    empty stdin), its verdict or reason may not reach Claude Code (`>
    /dev/null`, `2>&1`), or its exit code may be another command's (`||
    true`, `; true`). Even a harmless one (`&& true`) is read as a problem,
    since the re-merge that answers it costs nothing. A comment that starts a
    word ends the command there, as it does in the shell.

    So does an expansion (`_EXPANDS`): a `$` that starts one outside single
    quotes (`$HOME`, `${A}`, `"$(cat)"`, `$((1))`, bash's `$'...'`), a
    backtick outside single quotes, or outside any quotes a `*`, `?`, `[` or
    `{`. The shell replaces it before uv starts, so the words uv and the
    script get are not the ones read here: a command substitution can read
    the hook event first (`"$(cat)"` leaves the guard an empty stdin, and the
    guard then allows the call), `KEY=${A:- uv run <script> }` is one
    assignment, so the shell runs nothing, `-p $X` with X unset hands `-p`
    the script, and `--with *` hands uv a file in the hook's folder as the
    script. Preflight writes none outside single quotes, so even one the
    shell leaves as written (`KEY=a*`) is read as a problem. A leading `~`,
    which the shell turns into the home folder, is read as written: it
    moves no word and runs nothing.

    uv's options are read as uv reads them (`uv run --python 3.12 <script>`
    starts the script; `_uv_options`). A command uv would refuse, or one where
    it prints a version, help or settings and exits (`uv --version`, `uv run
    --help`), starts nothing: under the guard's key the first refuses every
    call, and the second's exit 0 reads as no objection. So does one with
    `--frozen` or `--locked`, which makes uv look for a lockfile beside the
    script that preflight never writes (`_UV_LOCKFILE_FLAGS`), and one with a
    pair of options uv refuses together, in one place or across `run`
    (`_UV_CONFLICTS`, `_UV_ACROSS_CONFLICTS`). A command that
    hands the script to a Python (`uv run python <script>`) fails too, since
    the script then runs without its inline metadata (`_PYTHON`), and so does
    a Python request that admits one below the minimum the script's header
    sets (`--python 3.10`, `-p 3`, `--python '<3.12'`), since uv runs the
    script on the Python a request selects with only a warning.

    A value is judged where uv's parser judges it before it runs anything:
    against a fixed set (`--color`, `--link-mode`, the others in
    `_UV_CHOICES`), as a whole number (`--max-recursion-depth`), or as empty
    (refused for every option but those in `_UV_EMPTY_OK`). The values of the
    other options take forms this check does not enumerate (a path, a URL, a
    host, a requirement, a package, extra or group name, a date or a span of
    time, a `KEY=VALUE` setting, a Python named by a path or a program name),
    so one uv's parser refuses (an `--extra` name with a space in it, `-w-x`)
    passes here, as does one uv refuses only when it runs (a `--python 3.99`
    it cannot find, `-p-3`). The values of the leading NAME=value words are
    not read either: what a variable does to uv or Python (`PATH`,
    `UV_PYTHON`, `UV_FROZEN`, `PYTHONINSPECT`) is theirs to find when the hook
    runs.
    """
    tokens = _shell_tokens(command)
    if tokens is None:
        return "its quoting does not parse"
    for position, (kind, shown, _, _, _) in enumerate(tokens):
        if kind == "expansion":
            reads_stdin = (
                ", and the command it runs for it can read the hook event Claude Code sends before the script does"
                if _substitutes_a_command(shown)
                else ""
            )
            return (
                "the shell would expand %s before uv starts, so the words uv and the script get need not be the "
                "ones written here%s" % (json.dumps(shown), reads_stdin)
            )
        if kind == "control":
            return (
                "the shell would read %s as a control operator, so the command would be more than <env> uv run "
                "<script>, and the exit code and output Claude Code reads need not be the script's" % json.dumps(shown)
            )
        if kind == "redirect":
            target = tokens[position + 1] if position + 1 < len(tokens) else None
            if target is not None and target[0] == "word":
                shown = command[tokens[position][3] : target[4]]
            return (
                "the shell would read %s as a redirection, so the script would not read the hook event Claude "
                "Code sends, or what it writes would not reach Claude Code where it reads it" % json.dumps(shown)
            )
    index = 0
    while index < len(tokens) and _ASSIGNMENT.match(tokens[index][2]):
        index += 1
    words = [word for _, word, _, _, _ in tokens[index:]]
    if words and _ASSIGNMENT.match(words[0]):
        return (
            'the shell would run %s as the command, not uv, since a word whose name or "=" is quoted is no '
            "assignment" % json.dumps(words[0])
        )
    if not words or _last_path_part(words[0]) not in ("uv", "uv.exe"):
        return "the shell would run %s as the command, not uv" % (json.dumps(words[0]) if words else "nothing")
    index, problem, before = _uv_options(words, 1, after_run=False)
    if problem is not None:
        return problem
    if index >= len(words) or words[index] != "run":
        return "uv is given %s, not run" % (json.dumps(words[index]) if index < len(words) else "nothing")
    index, problem, read = _uv_options(words, index + 1, after_run=True)
    if problem is not None:
        return problem
    for later in read:
        for earlier in before:
            if frozenset((earlier, later)) in _UV_ACROSS_CONFLICTS:
                return 'uv would refuse "%s" before run beside "%s" after it, and run no script' % (earlier, later)
    for flag in _UV_LOCKFILE_FLAGS:
        if flag in read:
            return (
                'uv run would find no lockfile for the script, which "%s" needs and preflight never writes, '
                "and run no script" % flag
            )
    # `uv run --script` (or `-s`, or `--gui-script`) runs the word after its
    # options as the script, even when that word is `python`.
    if (
        index < len(words)
        and "--script" not in read
        and "--gui-script" not in read
        and _PYTHON.match(_last_path_part(words[index]))
    ):
        return (
            "uv run would hand the script to %s without reading its inline metadata, so the Python minimum "
            "its header sets would not hold, and the script would run in the project's environment, where "
            "there is one, not an isolated one" % json.dumps(words[index])
        )
    if index >= len(words) or _last_path_part(words[index]) != script:
        return "uv run would be given %s as the script, not a path ending in %s" % (
            json.dumps(words[index]) if index < len(words) else "nothing",
            script,
        )
    return None


# The kernel start form's options, which a hook command armed in that form passes after the start path.
_KERNEL_FLAGS = list(start_check.KERNEL_FLAGS)


class _Place(NamedTuple):
    """What a call knows of the pin of a project root's repository: the git common dir of one that holds a pin witness,
    None on a repository that holds none, in a folder that lies in no repository, and where it cannot be told; the start
    path the pinned one's segment record names (start_check.start_in_use), None where it names none; and why it cannot be
    told, None where it can."""

    common_dir: Path | None
    start: str | None = None
    untold: str | None = None


def _place(project_root: Path) -> _Place:
    """Whether the repository of `project_root` is pinned, and where. Only a repository whose git common dir is found and
    that holds no pin witness (pin_common.has_pin), and a folder with no `.git` at or above it, read as not pinned: an
    error on the way, a `.git` layout UCG does not know or a state root it cannot place among them, says neither."""
    folder = Path(os.path.realpath(project_root))
    if not any(os.path.lexists(each / ".git") for each in (folder, *folder.parents)):
        return _Place(None)
    try:
        common_dir = ucg_records.find_common_dir(folder)
        if not pin_common.has_pin(common_dir):
            return _Place(None)
        return _Place(common_dir, start_check.start_in_use(common_dir, old=True))
    except (ucg_records.GitLayoutError, ucg_records.StateRootError, OSError, ValueError) as error:
        return _Place(None, untold=_unusable(error, project_root) if isinstance(error, OSError) else str(error))


class _Call(NamedTuple):
    """This call on a repository that holds a pin witness: the repository's common dir, the session, tool call and
    agent UCG's guard read from the hook input of this very call, and the session's `claude` process."""

    common_dir: Path
    handoff: ucg_records.Handoff
    claude: ucg_records.Process | None


def _this_call(project_root: Path) -> _Call | None:
    """This call, its handoff slot taken; None on a repository with no pin witness, in no repository, and where which of
    them it is cannot be told (_place), where no slot is asked for. Raises ucg_records.HandoffMissing when there is none to
    take."""
    common_dir = _place(project_root).common_dir
    if common_dir is None:
        return None
    walk = ucg_records.walk_to_claude()
    return _Call(common_dir, ucg_records.take_handoff(common_dir, walk, old=True), walk.ancestor)


def _live_run_words(call: _Call | None, project_root: Path, epic: str) -> tuple[str | None, str | None]:
    """What the launch of `epic` would say of a live run of another Epic in the checkout of `project_root`
    (ucg_records.find_live_run), None where there is none, and where this call has no handoff slot or no `claude` process to
    tell its own run from another: the launch asks again, and decides. And why that is not known where the run-history chain
    does not read, else None. Where the chain reads and no such run is live, one line on stderr names each open run the
    reading does not decide."""
    if call is None:
        return None, None
    chain_file = ucg_records.record_path("run-history", call.common_dir)
    try:
        chain = launch_steps.read_log(chain_file, ucg_records._RUN_SCHEMA)
    except (OSError, ValueError) as error:  # a RecordError is a ValueError
        said = _unusable(error, project_root) if isinstance(error, OSError) else error
        return None, (
            f"Preflight cannot tell whether another Epic is being run in this checkout, since the run-history chain does not "
            f"read: {said}. What the working tree holds may be that run's work, so nothing in it is this pass's to commit or "
            "to move to another branch, and the launch of a run refuses until the chain reads again."
        )
    if call.claude is None:
        return None, None
    live, undecided = ucg_records.find_live_run(call.common_dir, chain, epic, launch_steps.top_level(project_root), call.claude)
    if live is not None:
        return ucg_records.live_run_words(call.common_dir, live, epic, None), None
    for line in undecided:
        print(line, file=sys.stderr)
    return None, None


def _kernel_command_problem(command: str, script: str, start: str | None, common_dir: Path) -> str | None:
    """Why `script` would not start from this hook command as the segment launch arms it, in the kernel start form,
    or None: read as the shell splits it, it must be six words, the recorded start path `start`, `-I`, `-S`, `-B`, a
    path to `script` under a skill root's `scripts/hooks/`, and the repository's common dir `common_dir`, with no
    operator, redirection or expansion."""
    tokens = _shell_tokens(command)
    if tokens is None:
        return "its quoting does not parse"
    for kind, shown, _, _, _ in tokens:
        if kind != "word":
            return "the shell would read %s, so the command would be more than the kernel start form" % json.dumps(shown)
    words = [word for _, word, _, _, _ in tokens]
    if start is None:
        return "no segment record of this repository holds a start path, so the kernel start form has none to name"
    if words[:4] != [start, *_KERNEL_FLAGS]:
        return "the shell would start %s, not the recorded start path %s with %s" % (
            json.dumps(" ".join(words[:4])),
            json.dumps(start),
            " ".join(_KERNEL_FLAGS),
        )
    if len(words) != 6:
        return "the shell would hand the hook %d words after %s, not its path and the common dir" % (len(words) - 4, " ".join(_KERNEL_FLAGS))
    if not words[4].replace("\\", "/").endswith("/scripts/hooks/" + script):
        return "%s is no path to %s under a skill root's scripts/hooks/" % (json.dumps(words[4]), script)
    if not ucg_records.same_common_dir(words[5], common_dir):
        return "the hook would be handed %s, not this repository's common dir %s" % (json.dumps(words[5]), json.dumps(str(common_dir)))
    return None


def _local_settings(files: settings_layers.LocalFiles) -> dict | None:
    """The object the file of `files` that the arming checks read holds; None where that file is absent, does not read (a
    pipe or a device in its place among them, which no read may wait on) or holds none."""
    try:
        settings = json.loads(pin_common.file_bytes(files.read).decode("utf-8"))
    except (OSError, ValueError, RecursionError):  # RecursionError: JSON nested too deep
        return None
    return settings if isinstance(settings, dict) else None


def _assert_hooks(project_root: Path, place: _Place | None = None) -> dict:
    """Are both UCG hooks armed, with the PreToolUse matcher in all-tools form,
    `"onFailure": "block"` on every guard item, and every UCG hook command one
    the shell splits into `<env> uv run <script>`, or, on a repository that
    holds a pin witness, into the kernel start form the segment launch arms?

    Matcher assertion mirrors preflight step 5: `*` or an absent matcher key both
    select every tool; anything narrower (the observed `Bash`-only arming) leaves
    the Cross-Session Recall invariant enforcing nothing. The failure policy is
    compared exactly: without the key (every arming UCG 3.x or earlier made) a
    guard that crashes, cannot start or times out lets the call through, and a
    value other than "continue" or "block" (`"Block"`) makes Claude Code drop
    the whole item, so the guard does not run at all. The Stop budget hook's
    item is not read for it: Claude Code ignores the key on Stop. Each UCG
    command, the budget hook's too, is read the way the shell splits it
    (`_command_problem`). On a repository that holds a pin witness (`place`,
    read here when it is None), every UCG command is read as the kernel start
    form the launch arms, naming the recorded start path and the repository's
    common dir (`_kernel_command_problem`), so one in 8.0.0's form is not armed
    there; `kernel_form` is true when both hooks are present and are read so.
    Fail-closed: a settings file that is missing, does not parse or holds no
    object (`_local_settings`) is NOT armed, and neither is any hook where it
    cannot be told whether the repository holds a pin witness, since the form
    to read it in cannot be told then.

    In a linked worktree Claude Code runs the hooks of the main checkout's local
    settings file and of the worktree's own (settings_layers.local_files): the
    commands are read in the one that holds UCG's, `settings_file`, the main
    checkout's where both do. `settings_files` names each of them, there or not.
    `differing_file` is the worktree's own where it holds other UCG commands
    than the main checkout's, so that two guards run, and null else.
    `unread_files` names each one that is there and does not read, and why.
    Either of the two states is not `ok`, whatever the file that was read holds.
    """
    place = _place(project_root) if place is None else place
    files = settings_layers.local_files(project_root)
    settings = _local_settings(files)
    told = {
        "settings_file": str(files.read),
        "settings_files": [str(path) for path in files.files],
        "differing_file": str(files.files[-1]) if files.state == settings_layers.DIFFERENT else None,
        "unread_files": [{"path": str(path), "reason": why} for path, why in files.unread],
    }
    if settings is None:
        return {
            **told,
            "settings_readable": False,
            "guard_present": False,
            "budget_present": False,
            "matcher_all_tools": False,
            "guard_on_failure_block": False,
            "guard_on_failure": [],
            "commands_start_scripts": False,
            "command_problems": [],
            "kernel_form": False,
            "ok": False,
        }
    entries = _hook_entries(settings)
    guard = [(m, entry) for e, m, entry in entries if _GUARD_SCRIPT in entry["command"] and e == "PreToolUse"]
    budget = [entry for e, _, entry in entries if _BUDGET_SCRIPT in entry["command"] and e == "Stop"]
    matcher_ok = bool(guard) and all(m is None or m == "*" for m, _ in guard)
    # One value per guard item, in file order: None where the key is absent.
    on_failure = [entry.get("onFailure") for _, entry in guard]
    on_failure_ok = bool(guard) and all(v == "block" for v in on_failure)
    # One line per UCG item, in file order, whose command would not start its
    # script; empty when every one would (or when there is none to read).
    problems: list[str] = []
    for event, script, entry in [("PreToolUse", _GUARD_SCRIPT, e) for _, e in guard] + [
        ("Stop", _BUDGET_SCRIPT, e) for e in budget
    ]:
        if place.untold is not None:
            break
        if place.common_dir is not None:
            problem = _kernel_command_problem(entry["command"], script, place.start, place.common_dir)
        else:
            problem = _command_problem(entry["command"], script)
        if problem is not None:
            problems.append("%s under %s: %s" % (script, event, problem))
    one_guard = files.state not in (settings_layers.DIFFERENT, settings_layers.UNTOLD)
    return {
        **told,
        "settings_readable": True,
        "guard_present": bool(guard),
        "budget_present": bool(budget),
        "matcher_all_tools": matcher_ok,
        "guard_on_failure_block": on_failure_ok,
        "guard_on_failure": on_failure,
        "commands_start_scripts": not problems and place.untold is None,
        "command_problems": problems,
        "kernel_form": bool(guard) and bool(budget) and place.common_dir is not None,
        "ok": one_guard and bool(guard) and bool(budget) and matcher_ok and on_failure_ok and not problems and place.untold is None,
    }


# How a reason that is the operator's to fix (the story skills, the Claude
# Code version, the pin, a hook command on a pinned repository) ends on a
# resume, and how a hooks reason defers to one: the
# re-assertion sweep in references/execute.md escalates it before it fixes
# any other, since the run stops on it either way and a hooks re-merge writes
# a protected file that a headless session may be refused.
_ESCALATE_FIRST = (
    "Escalate the story about to be driven before fixing any other reason this "
    "assertion names, as execute.md's re-assertion sweep says: a hooks re-merge "
    "waits for the resume after the operator's fix"
)
_RE_MERGE_WAITS = (
    "unless a reason that is the operator's to fix (story skills not installed, "
    "or a Claude Code below the minimum) stands beside this one: that one is "
    "escalated first, and the resume after the operator's fix re-arms the hooks "
    "through the launch it owes"
)


def _on_failure_reason(values: list) -> str:
    """The named reason for a guard item without `"onFailure": "block"`."""
    shown = ", ".join("missing" if v is None else json.dumps(v) for v in values)
    return (
        'PreToolUse guard is not armed with "onFailure": "block" on every item '
        "(found: %s): without it a guard that crashes, cannot start or times out "
        "lets the tool call run unchecked, and a value other than \"continue\" or "
        '"block" makes Claude Code drop the item, so the guard does not run at '
        "all. Re-merge the hooks as preflight.md step 5's Hooks bullet says "
        "(replace, never append; on a resume purge nothing, as execute.md's "
        "re-assertion sweep says), then assert again, %s" % (shown, _RE_MERGE_WAITS)
    )


def _command_reason(problems: list[str]) -> str:
    """The named reason for a UCG hook command that would not run its script
    as preflight writes it. Each problem says what uv or the shell would do
    instead; the reason says what that costs under each hook's event."""
    return (
        "UCG hook command would not run its script as preflight writes it (%s). "
        "Claude Code runs a hook command through a shell, which splits it at "
        "every unquoted space, so a value or path left unquoted becomes the "
        "command the shell runs, or the script uv is given. A guard command "
        "that does not start the guard refuses every tool call under its "
        "\"onFailure\": \"block\", and one that prints and exits 0 lets every "
        "call through unchecked. A budget command the shell cannot start lets "
        "each stop through uncounted, and one uv refuses sends each stop back "
        "with uv's error, up to eight times in a row, unless the project uv "
        "syncs first fails to build, or its requirements cannot be satisfied, "
        "when uv exits 1 and each stop goes through uncounted too; a network "
        "failure in that sync exits 2, and sends each stop back. Re-merge the hooks as "
        "preflight.md step 5's Hooks bullet says, each injected value and the "
        "script path in single quotes (KEY='value' uv run '<path>'; replace, "
        "never append; on a resume purge nothing, as execute.md's re-assertion "
        "sweep says), then assert again, %s" % ("; ".join(problems), _RE_MERGE_WAITS)
    )


def _rearm_command() -> str:
    """The recovery command as the operator types it, in a terminal outside any session, from this skill copy."""
    return f"uv run --no-config {start_check.quoted(launch_steps.SKILL_ROOT)}/scripts/{start_check.REARM}"


def _form_reason(problems: list[str]) -> str:
    """The named reason for a UCG hook command on a pinned repository that is not the one the segment launch arms, each
    problem saying what the shell would start instead. No session merges a hook there: rearm.py arms both again."""
    return (
        f"UCG hook command is not in the kernel start form that a segment launch arms on a pinned repository ({'; '.join(problems)}). "
        "UCG's hooks run there on the interpreter the segment record names alone, isolated: started another way, the guard "
        "refuses every tool call, or lets calls through unchecked, and the Stop hook counts no turn. The way out: type "
        f"`{_rearm_command()}` in this checkout, in a terminal outside any Claude Code session, which arms both hooks again in "
        f"that form. {_ESCALATE_FIRST}"
    )


def _settings_files_reason(project_root: Path) -> str | None:
    """The named reason where the local settings files of a linked worktree do not come to one guard: its own holds other UCG
    hook commands than the main checkout's (settings_layers.two_guards), or whether one of the two holds any cannot be told.
    None in every other state, and where there is one file, whose own reasons tell what is wrong with it. Only the operator
    can write either file."""
    files = settings_layers.local_files(project_root)
    if len(files.files) == 1 or files.state not in (settings_layers.DIFFERENT, settings_layers.UNTOLD):
        return None
    if files.state == settings_layers.DIFFERENT:
        return f"{settings_layers.two_guards(files)} {_ESCALATE_FIRST}"
    unread = "; ".join(f"{path}: {why}" for path, why in files.unread)
    return (
        "In a linked worktree Claude Code runs the hooks of both local settings files, the main checkout's and the worktree's "
        f"own, and whether it holds UCG hook commands cannot be told of one that does not read: {unread}. The way out: mend "
        f"the file by hand, or move it aside, in a terminal, then make the same call again. {_ESCALATE_FIRST}"
    )


def _assert_hook_env(project_root: Path, asked: bool = True) -> dict:
    """Where each injected hook var lives: the hook command string, the process
    env, or nowhere. `ok` is all-five-present — a missing var is an invariant
    silently enforcing nothing, which is the exact state this mode exists to
    surface. With `asked` false, as on a pinned repository, none is asked and
    nothing is missing: the hooks there read their values from the segment
    record, and one armed in 8.0.0's form, whose command would inject them, is
    not armed at all (`_assert_hooks`)."""
    if not asked:
        return {"asked": False, "sources": {}, "missing": [], "ok": True}
    commands = [c for _, _, c in _hook_commands(_local_settings(settings_layers.local_files(project_root)) or {})]
    sources: dict[str, str] = {}
    for var in HOOK_ENV_VARS:
        # Boundary-anchored per command: `X_ULTRACODE_MAX_TURNS=1` must not
        # certify ULTRACODE_MAX_TURNS as injected.
        pattern = re.compile(r"(^|[\s;\"'`])" + re.escape(var) + "=")
        if any(pattern.search(c) for c in commands):
            sources[var] = "settings"
        elif var in os.environ:
            sources[var] = "process"
        else:
            sources[var] = "absent"
    missing = [v for v, s in sources.items() if s == "absent"]
    return {"asked": True, "sources": sources, "missing": missing, "ok": not missing}


def _assert_story_skills(project_root: Path) -> dict:
    """The story skills a resumed spawn will delegate to, still installed. A
    manual deletion between spawns, or a UCG install or update interrupted
    between removing the UCG skills and copying them back, can leave a run
    that passed preflight without them."""
    installed = _story_skills_installed(project_root)
    missing = [s for s, present in installed.items() if not present]
    return {"installed": installed, "missing": missing, "ok": not missing}


def _assert_cc_version() -> dict:
    """The Claude Code version a resume runs on, against the minimums a fresh
    preflight's cc_version blocker enforces.

    Below 2.1.295 Claude Code ignores the guard's `"onFailure": "block"`, so a
    run in flight that re-arms on an older one passes every hook check while a
    guard that cannot run lets the call through. A version `claude --version`
    cannot give is reported with `read: false` and fails nothing: the fresh
    preflight read one at launch, and a spawn that `drive_epic.py
    --claude-bin` started can lack `claude` on its PATH.

    Like the fresh preflight, it runs the `claude` first on PATH, not the
    binary that runs the session (nothing documented names that one): with
    two installs, or a `--claude-bin` that names another, it reads the one on
    PATH. docs/troubleshooting.md says so where the floor is explained.
    """
    cc_raw, cc_ver = _cc_version()
    below = _below_minimums(cc_ver) if cc_ver is not None else []
    return {
        "version": cc_raw,
        "read": cc_ver is not None,
        "minimum": "%d.%d.%d" % max(minimum for _, minimum in _CC_MINIMUMS),
        "below": below,
        "ok": not below,
    }


def _cc_version_reason(version: dict) -> str:
    """The named reason for a Claude Code below the minimums."""
    return (
        "%s. Claude Code before %s ignores the guard's \"onFailure\": \"block\", "
        "so a guard that cannot start, crashes or times out lets the tool call "
        "run unchecked, and a fresh preflight refuses to launch below it. A "
        "resume does not fix this: updating Claude Code (claude update) is the "
        "operator's call, and a session keeps the version it started with. %s"
        % (_cc_version_detail(version["version"], version["below"]), version["minimum"], _ESCALATE_FIRST)
    )


# The key the pin check holds the words of what it could not read under.
_UNREAD = "unread"
# The two files of each pair of the pin, by their kinds (pin_common.WITNESS_KINDS).
_PIN_COPIES, _HISTORIES = pin_common.WITNESS_KINDS[:2], pin_common.WITNESS_KINDS[2:]
# What a differing input is now, and how a reason says so of its path: a folder, a file, gone, or no input this release lists.
_FOLDER, _FILE, _GONE, _UNLISTED = "folder", "file", "gone", "unlisted"
_FOUND = {_FOLDER: " (a folder)", _FILE: "", _GONE: " (it is gone)", _UNLISTED: " (this release of UCG hashes no such input)"}


def _carried(entry: dict) -> list[str]:
    """The hashes of the pin-history entries a segment-record entry carries."""
    held = entry.get(pin_common.CARRIED_KEY)
    return [value for value in held if isinstance(value, str)] if isinstance(held, list) else []


def _latest_pins(records: list[tuple[str, list[dict]]], lines: set[str]) -> set[str]:
    """The digests a pin copy may hold, by the segment records `records`, the latest first: that of the last pin written
    whole, which is the latest whose pin-history entries, by the hashes its segment-record entry carries, all stand among
    `lines`; and that of each write after it, which stopped before it was whole, and may have written the pin or not."""
    found: set[str] = set()
    for _segment, entries in records:
        for entry in reversed(entries):
            digest = entry.get(pin_common.PIN_DIGEST_KEY)
            if isinstance(digest, str):
                found.add(digest)
                if lines.issuperset(_carried(entry)):
                    return found
    return found


def _written_pin(common_dir: Path, item: dict, latest: set[str]) -> tuple[dict | None, str | None, Path]:
    """The pin that the pin copy `item` (pin_common.witnesses) holds, where it is one UCG's records say was written, else
    None; what is wrong, None where nothing is; and the file that is wrong, the copy itself or the record of the segment it
    names, where that is there and does not read. That pin serves this repository, its digest is that of the manifest it
    holds, the record of the segment it names holds a pin of that digest, and no later pin was written (`latest`,
    _latest_pins). The time and the UCG version a pin copy holds are on no record: a change of either alone, made alike in
    both copies, is not told."""
    path = Path(item["path"])
    if item["state"] == pin_common.ABSENT:
        return None, "it is absent", path
    if item["state"] == pin_common.UNREADABLE:
        return None, f"it cannot be read: {item['reason']}", path
    pin = json.loads(pin_common.file_bytes(path))
    if not ucg_records.same_common_dir(pin["common_dir"], common_dir):
        return None, pin_common.serves_elsewhere(pin["common_dir"], common_dir), path
    manifest, digest, segment = pin.get("manifest"), pin.get(pin_common.PIN_DIGEST_KEY), pin.get("segment")
    if not isinstance(manifest, dict):
        return None, "it holds no manifest", path
    if digest != record_io.canonical_hash(manifest):
        return None, "its pin digest is not the digest of the manifest it holds", path
    if not isinstance(segment, str) or not ids.SEGMENT_ID.fullmatch(segment):
        return None, "it names no segment", path
    record = ucg_records.record_path("segment-record", common_dir, segment_id=segment, name=pin_common.SEGMENT_RECORD)
    entries = pin_common.segment_entries(common_dir, segment)
    if entries is None and os.path.lexists(record):
        return None, "it does not read, and it is the record of the segment this pin copy names, so nothing says that this pin was written", record
    if digest not in [entry.get(pin_common.PIN_DIGEST_KEY) for entry in entries or ()]:
        return None, f"the record of the segment it names, {record}, {'is absent' if entries is None else 'holds no pin of its digest'}", path
    if digest not in latest:
        return None, "a later pin was written since, as the segment records say", path
    return pin, None, path


def _opt_in_faults(records: list[tuple[str, list[dict]]], lines: dict[str, list[bytes] | None]) -> dict[str, list[str]]:
    """What is wrong with the opt-in record, by the pin-history copy it is wrong in. `lines` is what each copy holds, None
    for one that is absent or does not read, which holds no opt-in entry; `records` the segment records, the latest first.
    A copy is at fault for an entry of class `opt-in` whose hash no segment record carries, which was added or edited there;
    for one it lacks that a segment record carries and the other copy holds; and, where both copies read, both are for an
    entry neither holds that a segment record says was written since the two were last started afresh, as the launch that
    consumes a broken-state ruling starts them. A record carries an entry's hash alone, so which class such an entry was of
    cannot be told. Where neither copy holds an opt-in entry and one of them is absent or does not read, there is no
    opt-in record to compare: that pair is the pin library's to read (pin_common.opt_in_state)."""
    on_record = {digest for _segment, entries in records for entry in entries for digest in _carried(entry)}
    opted = {
        kind: [line for line in held or () if json.loads(line).get(pin_common.CLASS_KEY) == pin_common.OPT_IN_CLASS]
        for kind, held in lines.items()
    }

    def shown(line: bytes) -> str:
        return f"the opt-in entry of {json.dumps(json.loads(line).get(pin_common.ENTRIES_KEY))}, whose hash is {pin_common.line_hash(line)}"

    faults: dict[str, list[str]] = {kind: [] for kind in lines}
    for kind, other in (_HISTORIES, _HISTORIES[::-1]):
        faults[kind] += [f"it holds {shown(line)}, which no segment record carries" for line in opted[kind] if pin_common.line_hash(line) not in on_record]
        faults[kind] += [
            f"it lacks {shown(line)}, which the other copy holds"
            for line in opted[other]
            if line not in opted[kind] and pin_common.line_hash(line) in on_record
        ]
        if set(opted[kind]) == set(opted[other]) and opted[kind] != opted[other]:
            faults[kind].append("it holds the opt-in entries of the other copy in another order or number")
    if None in lines.values():
        return faults
    held = {pin_common.line_hash(line) for copy in lines.values() for line in copy or ()}
    # The entries a write appends before it writes the pin and the pin history: the write may have stopped in between.
    announced = (PIN_BREAK, pin_common.PIN_WRITE_ENTRY, segment_summary.REARM_ENTRY)
    for segment, entries in records:
        for digest in dict.fromkeys(digest for entry in entries if entry.get("entry") not in announced for digest in _carried(entry)):
            if digest not in held:
                for kind in lines:
                    faults[kind].append(f"it no longer holds the entry whose hash is {digest}, which the record of the segment {segment} carries")
        if any(entry.get("entry") == pin_common.PIN_WRITE_ENTRY and _RULING_ENTRY in entry for entry in entries):
            break
    return faults


def _pin_faults(common_dir: Path) -> tuple[list[dict], dict | None]:
    """What is wrong with the pin itself, each fault as the `witness` it is told of (pin_common.WITNESS_KINDS), the `path` of
    the file at fault, which is that witness or the segment record that does not read, and the `fault`, in words: the two
    pin copies, read against the segment records and against each other, and the opt-in record of the two pin-history
    copies; and the pin the inputs are compared with, the one of pin copy 1, else of pin copy 2, that is not at fault on its
    own (_written_pin), None where neither is. In a moved or a copied folder the segment records are the ones below the state
    root pin copy 1 still names. Raises record_io.NewerSchemaError, naming the file, where a newer release wrote one of the
    four."""
    copies = pin_common.witnesses(common_dir)
    root = ucg_records.old_root(common_dir)
    records = [(segment, pin_common.segment_entries(common_dir, segment, root) or []) for segment in pin_common.segments_latest_first(common_dir, root)]
    lines: dict[str, list[bytes] | None] = {}
    for item in copies[2:]:
        try:
            lines[item["witness"]] = record_io.log_lines(pin_common.file_bytes(item["path"]))
        except (OSError, record_io.RecordError):
            lines[item["witness"]] = None
    latest = _latest_pins(records, {pin_common.line_hash(line) for held in lines.values() for line in held or ()})
    faults: dict[str, list[str]] = {}
    paths = {item["witness"]: item["path"] for item in copies}
    pins = []
    for item in copies[:2]:
        pin, fault, wrong = _written_pin(common_dir, item, latest)
        faults[item["witness"]] = [] if fault is None else [fault]
        paths[item["witness"]] = str(wrong)
        pins += [] if pin is None else [pin]
    if len(pins) == 2 and copies[0]["differs_from_pair"]:
        for kind in _PIN_COPIES:
            faults[kind].append("the two pin copies differ, though they hold the same bytes when UCG writes them")
    faults.update(_opt_in_faults(records, lines))
    found = [{"witness": kind, "path": paths[kind], "fault": "; ".join(faults[kind])} for kind in pin_common.WITNESS_KINDS if faults[kind]]
    return found, pins[0] if pins else None


def _found_as(difference: dict, current: dict) -> str:
    """What the input of `difference` is in the manifest `current` (_FOUND)."""
    if difference["current"] is None:
        return _UNLISTED
    kinds = [kind for relative, kind, _value in current["inputs"][difference["input"]]["entries"] if relative == "."]
    return _FOLDER if "dir" in kinds else _GONE if "absent" in kinds else _FILE


def _assert_pin(project_root: Path, place: _Place) -> dict:
    """The pin check every story start runs on a pinned repository: the manifest worked out again (pin_common.manifest),
    compared with the pin, and the pin itself read against what UCG's records say was written.

    It holds the `kind` of its RED; whether it was `asked`, false on a repository with no pin witness and in no repository,
    where it is ok; the `segment` and the `pin_digest` of the pin the inputs were compared with, null where none could be;
    the `differences` (pin_common.differences), each input by its name, its `path` on disk, what is `found` there now, the
    hash `pinned` and the hash now, `current`; the `faults` of the pin itself (_pin_faults); and, under `unread`, the words
    of what it could not read, which ended it there. Fail-closed: any of the last three turns `ok` false.

    The plan-row record compared is that of the segment the pin names, the one it was written for: where a later segment's
    launch stopped before it wrote its pin, the pin still names the earlier segment, and stays compared with that one's
    record, which every reader of the pin takes too, until the launch that is due writes a new pin."""
    check: dict = {
        "kind": pin_common.PIN_MISMATCH,
        "asked": place.common_dir is not None or place.untold is not None,
        "segment": None,
        "pin_digest": None,
        "differences": [],
        "faults": [],
        _UNREAD: place.untold,
        "ok": place.untold is None,
    }
    if place.common_dir is None:
        return check
    try:
        faults, pinned = _pin_faults(place.common_dir)
    except (OSError, ValueError) as error:  # a pin a newer release wrote is a ValueError
        return {**check, _UNREAD: _unusable(error, project_root) if isinstance(error, OSError) else str(error), "ok": False}
    check.update(faults=faults, ok=not faults)
    if pinned is None:
        return check
    segment = pinned["segment"]
    check.update(segment=segment, pin_digest=pinned[pin_common.PIN_DIGEST_KEY])
    try:
        current = pin_common.manifest(project_root, segment)
    except pin_common.ManifestError as unread:
        return {**check, _UNREAD: str(unread), "ok": False}
    differences = [
        {
            "input": difference["input"],
            "path": str(pin_common.input_path(project_root, difference["input"], segment)),
            "found": _found_as(difference, current),
            "pinned": difference["pinned"],
            "current": difference["current"],
        }
        for difference in pin_common.differences(pinned["manifest"], current)
    ]
    return {**check, "differences": differences, "ok": check["ok"] and not differences}


def _assert_state(project_root: Path, place: _Place) -> dict:
    """The check of a damaged pin every story start runs on a pinned repository: the opt-in state, read by the pin library
    (pin_common.read_state), which fails it where it reads as broken.

    It holds the `kind` of its RED; whether it was `asked`, false on a repository with no pin witness and in no repository,
    where it is ok; the `state` read, null where none could be; under `faults`, where that state is broken, each file of
    the pin at fault, by its `witness`, its `path` and the `fault`; and, under `unread`, the words of what could not be
    read, which fails it too."""
    check: dict = {
        "kind": pin_common.DAMAGED_PIN,
        "asked": place.common_dir is not None or place.untold is not None,
        "state": None,
        "faults": [],
        _UNREAD: place.untold,
        "ok": place.untold is None,
    }
    if place.common_dir is None:
        return check
    try:
        (state, _entries), faults = pin_common.read_state(place.common_dir)
    except (OSError, ValueError) as error:  # a pin a newer release wrote is a ValueError
        return {**check, _UNREAD: _unusable(error, project_root) if isinstance(error, OSError) else str(error), "ok": False}
    return {**check, "state": state, "faults": faults, "ok": state != pin_common.BROKEN}


def _state_reasons(project_root: Path, place: _Place, damage: dict, pin: dict) -> list[str]:
    """The named reason of the check of a damaged pin `damage` (_assert_state), with the ways out and the operator's to fix
    (launch_steps.damaged_pin). Where the state could not be read, the pin check `pin` beside it says why, and a reason is
    given here only where that one read the pin all the same."""
    if damage["ok"] or (damage[_UNREAD] is not None and pin[_UNREAD] is not None):
        return []
    if damage[_UNREAD] is not None:
        said = f"it cannot be told whether this repository's pin is damaged: {damage[_UNREAD]}"
    else:
        said = launch_steps.damaged_pin(place.common_dir, damage["faults"], [project_root])
    return [f"{damage['kind']}: {said}. {_ESCALATE_FIRST}"]


# The kind of the RED of a run record that is not the one its launch wrote: the one RED kind of lib/vocab.py's on it.
[_CHANGED_RUN_RECORD] = [kind for kind in RED_KINDS if kind.endswith("-run-record")]


def _what_differs(fault: ucg_records.RecordFault) -> str:
    """The words for `fault`: each field the record and its launch entry differ in, with the two values, then what else is
    wrong with the record. They are JSON text and stand on one line."""
    told = []
    for difference in fault.differences:
        field, launched, recorded = difference["field"], difference["launched"], difference["recorded"]
        told.append(
            (f"it holds no {field}" if recorded is None else f"{field} is {recorded}")
            + ", and "
            + ("its launch entry holds none" if launched is None else f"the launch wrote {launched}")
        )
    return "; ".join([*told, *([] if fault.unread is None else [fault.unread])])


def _other_runs(common_dir: Path, launches: list[dict]) -> list[str]:
    """One line for each run of the launch entries `launches`, the other open ones, whose record is not the one its launch
    wrote (ucg_records.record_fault)."""
    lines = []
    for launch in launches:
        fault = ucg_records.record_fault(common_dir, launch)
        if fault is not None:
            # An id no record is kept under is told as JSON text: it may hold anything.
            named = f"{json.dumps(launch.get('run_id'))}, another open run," if fault.path is None else f"{launch['run_id']}, another open run, {fault.path},"
            lines.append(
                f"the record of the run {named} does not match what its launch left in the run-history chain: {_what_differs(fault)}. "
                "It turns nothing RED here, since any story start of that run itself raises it"
            )
    return lines


def _assert_run_record(project_root: Path, call: _Call | None) -> dict:
    """The run-record check every story start runs on a pinned repository: the record of the run the session of `call`
    belongs to (ucg_records.session_run), compared with what its launch left in the run-history chain
    (ucg_records.record_fault).

    It holds the `kind` of its RED; whether it was `asked`, false where `call` is None, on a repository with no pin witness
    and for a call with no handoff slot, whose session is not known; the `run_id` and the `path` of the record of that run,
    null for a session that belongs to none, where it is ok; the `differences`, each `field` the launch entry repeats that
    differs, with the value `launched` and the one `recorded` as JSON text; under `unread` the words of what else is wrong
    with the record, a record that is gone among them, or, with no `run_id`, of a chain nothing could be compared with; and
    under `others` one line for each other open run whose record is not the one its launch wrote, which fails nothing here.
    Fail-closed: a difference and anything unread turn `ok` false."""
    check: dict = {
        "kind": _CHANGED_RUN_RECORD,
        "asked": call is not None,
        "run_id": None,
        "path": None,
        "differences": [],
        _UNREAD: None,
        "others": [],
        "ok": True,
    }
    if call is None:
        return check
    with _loading_scripts():
        import run_launch  # noqa: PLC0415  (sibling script, path set above; run_launch.py loads this one too)

    chain_file = ucg_records.record_path("run-history", call.common_dir)
    try:
        if os.path.lexists(chain_file) and not os.path.isfile(chain_file):
            raise record_io.RecordError(f"{chain_file}: it is no regular file; move it aside and {launch_steps.LOG_WAY_OUT}")
        chain = launch_steps.read_log(chain_file, run_launch._CHAIN_SCHEMA)
        session = {"session_id": call.handoff.session_id}
        run_id, launched = ucg_records.session_run(call.common_dir, chain, session, call.claude)
    except (OSError, ValueError) as error:  # a RecordError is a ValueError
        return {**check, _UNREAD: _unusable(error, project_root) if isinstance(error, OSError) else str(error), "ok": False}
    check["others"] = _other_runs(call.common_dir, [launch for launch in run_launch._open_runs(chain) if launch is not launched])
    if run_id is None and launched is None:
        return check
    if launched is None:
        path = ucg_records.record_path("run-record", call.common_dir, run_id=run_id)
        fault = ucg_records.RecordFault(path, [], "the chain holds no launch entry of that run")
    else:
        fault = ucg_records.record_fault(call.common_dir, launched)
    if fault is None:
        return {**check, "run_id": run_id, "path": str(ucg_records.record_path("run-record", call.common_dir, run_id=run_id))}
    if fault.path is None:
        return {**check, _UNREAD: f"{chain_file}: {fault.unread}; {launch_steps.LOG_WAY_OUT}", "ok": False}
    return {**check, "run_id": run_id, "path": str(fault.path), "differences": fault.differences, _UNREAD: fault.unread, "ok": False}


def _run_record_reasons(call: _Call | None, record: dict) -> list[str]:
    """The named reason of the run-record check `record` (_assert_run_record), with its way out and the operator's to fix:
    the record of the session's run is not the one its launch wrote, or the chain that would say so does not read."""
    if record["ok"]:
        return []
    if record["path"] is None:
        return [
            f"{record['kind']}: whether the record of this session's run is the one its launch wrote cannot be told: "
            f"{record[_UNREAD]}. Then make the same call again. {_ESCALATE_FIRST}"
        ]
    fault = ucg_records.RecordFault(Path(record["path"]), record["differences"], record[_UNREAD])
    return [
        f"{record['kind']}: the record of the run {record['run_id']}, which this session belongs to, {record['path']}, does not "
        f"match what its launch left in the run-history chain {ucg_records.record_path('run-history', call.common_dir)}: "
        f"{_what_differs(fault)}. A changed run record reads as a lost one, and its way out is that of a lost one: close this "
        f"Claude Code session, then launch a run from a new one. {_ESCALATE_FIRST}"
    ]


# The kind of the REDs of what can keep UCG's hooks from running, a mod of the session's own among it: the one RED kind of
# lib/vocab.py's on it.
[_HOOK_SILENCER] = [kind for kind in RED_KINDS if kind.startswith("hook-")]


def _assert_hook_silencers(project_root: Path) -> dict:
    """What can keep UCG's hooks from running, which every story start looks for: the settings that switch hooks off, in
    each settings layer Claude Code reads for a session at `project_root`, and the options of this session's `claude`
    process (lib/settings_layers.py, silencers). It asks for no handoff slot, which a guard that is silenced writes none
    of, and for no pin.

    It holds the `kind` of its REDs; under `found` each setting and each option it found; and under `unread` one line for
    each settings file that is there and was not read, and one on the options where they were not read, which fail
    nothing. A finding turns `ok` false."""
    found, unread = settings_layers.silencers(project_root, ucg_records.walk_to_claude().ancestor)
    return {"kind": _HOOK_SILENCER, "found": found, _UNREAD: unread, "ok": not found}


def _open_run_of(call: _Call) -> tuple[dict | None, str | None]:
    """The record of the open run the session of `call` belongs to (ucg_records.run_of), None where it belongs to none that
    is open; and why that cannot be told, None where it can. A run is open while the run-history chain does not say that
    it ended for this session (ucg_records.run_ended): where the chain does not read, it says no such thing.

    run_of takes records that cannot be listed, and one where a pipe or a device stands, as lost ones, so both are looked at
    before."""
    folder = ucg_records.record_path("run-record", call.common_dir, run_id="any").parent
    try:
        records = [folder / f"{name}.json" for name in ucg_records._run_ids(call.common_dir)]
    except OSError as error:
        return None, f"{folder}: it cannot be read ({type(error).__name__})"
    for path in (ucg_records.record_path("run-history", call.common_dir), *records):
        if os.path.exists(path) and not os.path.isfile(path) and not os.path.isdir(path):
            return None, f"{path}: it is no regular file"
    session = {"session_id": call.handoff.session_id}
    run = ucg_records.run_of(call.common_dir, session, call.claude)
    chain = ucg_records._run_log("run-history", call.common_dir)
    ended = run is not None and chain is not None and ucg_records.run_ended(chain, run, session)
    return None if ended else run, None


def _assert_session_mods(call: _Call | None) -> dict:
    """The mods of this session's own, which every story start of an open run looks for: what the mods folder of the
    session holds, both under the session id the run's record holds and under the one of `call`, which differ once the
    session was cleared (lib/settings_layers.py, session_mods).

    It holds the `kind` of its RED; whether it was `asked`, false where `call` is None, on a repository with no pin witness
    and for a call with no handoff slot, whose session is not known; the `run_id` of the open run the session belongs to,
    null where it belongs to none, and then no folder is looked at; under `found` each folder that holds anything; and
    under `unread` one line for each that cannot be listed, or for what keeps the run from being told. Fail-closed: either
    turns `ok` false."""
    check: dict = {"kind": _HOOK_SILENCER, "asked": call is not None, "run_id": None, "found": [], _UNREAD: [], "ok": True}
    if call is None:
        return check
    run, untold = _open_run_of(call)
    if untold is not None:
        return {**check, _UNREAD: [untold], "ok": False}
    if run is None:
        return check
    sessions = list(dict.fromkeys([run["session_id"], call.handoff.session_id]))
    found, unread = settings_layers.session_mods(sessions)
    return {**check, "run_id": run["run_id"], "found": found, _UNREAD: unread, "ok": not found and not unread}


_BY_ITS_PROCESS = "of this session's `claude` process"
_START_AGAIN = "close this Claude Code session and start it again without"


def _setting_told(finding: dict) -> tuple[str, str]:
    """What a finding of a setting (settings_layers.silencers) is told as, and the way out of it."""
    setting, layer, path = f"`{finding['setting']}`", finding["layer"], finding["path"]
    if layer == settings_layers.OPTION_TEXT:
        what = f"{setting} is true in the JSON text that the option `--settings` {_BY_ITS_PROCESS} gives, which is not shown"
        return what, f"{_START_AGAIN} `--settings`, or with {setting} taken out of that text"
    if layer == settings_layers.OPTION_FILE:
        where = "whose path is not shown" if path is None else path
        what = f"{setting} is true in the file that the option `--settings` {_BY_ITS_PROCESS} names, {where}"
        return what, f"{_START_AGAIN} `--settings`, or with {setting} taken out of that file"
    what = f"{setting} is true in the {layer} settings, {path}"
    if layer != settings_layers.MANAGED_LAYER:
        return what, f"remove {setting} from that file"
    held = "the managed settings of the server that file is a copy from" if settings_layers.is_server_copy(path) else "that file"
    return what, f"have an administrator remove {setting} from {held}"


def _option_told(finding: dict) -> tuple[str, str]:
    """What a finding of an option (settings_layers.silencers) is told as, and the way out of it."""
    option, way = finding["option"], f"{_START_AGAIN} `{finding['option']}`"
    if option == settings_layers.SOURCES_OPTION:
        return f"the option `{option}` {_BY_ITS_PROCESS} leaves out `{settings_layers.LOCAL_LAYER}`, the settings UCG's hooks stand in", way
    seen = ["the option stands on the command line of its `claude` process"] if option in finding["seen"] else []
    for variable in finding["seen"]:
        if variable != option:
            seen.append(f"the variable `{variable}` is set in the environment of this call")
            way += f", and without the variable `{variable}` set"
    mode = f"{option.removeprefix('--').removesuffix('-mode')} mode"
    return f"{mode}, which the option `{option}` starts, is on for this session: {' and '.join(seen)}", way


def _silencer_reasons(silencers: dict) -> list[str]:
    """One named reason for each finding of the check `silencers` (_assert_hook_silencers), with its way out and the
    operator's to fix."""
    told = [_setting_told(finding) if "setting" in finding else _option_told(finding) for finding in silencers["found"]]
    return [
        f"{silencers['kind']}: {what}. That can keep UCG's hooks from running. Way out: {way}, then make the same call again. "
        f"{_ESCALATE_FIRST}"
        for what, way in told
    ]


def _mods_reasons(mods: dict) -> list[str]:
    """One named reason for each folder and each line of the check `mods` (_assert_session_mods), with its way out and the
    operator's to fix."""
    whose = "this session" if mods["run_id"] is None else f"this session's open run {mods['run_id']}"
    can, hand = "A session mod can keep UCG's hooks from running", "by hand from a terminal, since a tool call into it is denied"
    again = f"then make the same call again. {_ESCALATE_FIRST}"
    return [
        *(
            f"{mods['kind']}: the session mods folder {folder} of {whose} is not empty. {can}. Way out: empty that folder {hand}, {again}"
            for folder in mods["found"]
        ),
        *(
            f"{mods['kind']}: whether {whose} has a session mod cannot be told: {line}. {can}. Way out: move what stands there "
            f"away, or make it readable and empty it, {hand}, {again}"
            for line in mods[_UNREAD]
        ),
    ]


# The kind of the REDs of a branch that moved with nothing to explain it: the one RED kind of lib/vocab.py's on it.
[_TIP_MOVE] = [kind for kind in RED_KINDS if kind.endswith("-tip-move")]
# The check that raises them, by its name among the manifest's `checks` and in the REDs of a story-start entry.
_TIPS_CHECK = "branch_tips"
# The kind of the RED of a segment's tip record that is lost, the one RED kind of lib/vocab.py's on it, and the check that
# raises it, by its name among the manifest's `checks`.
[_LOST_TIP_RECORD] = [kind for kind in RED_KINDS if kind.endswith("-tip-record")]
_TIP_RECORD_CHECK = "tip_record"
# The end of a way out that leads back to the call.
_CALL_AGAIN = "then make the same call again"
# What the check of the branch tips says beside that RED.
_NOT_JUDGED = f"no branch was judged, since the tip record of the segment is lost, as the check `{_TIP_RECORD_CHECK}` tells"
# Where git keeps a local branch, whose name comes after it, and what the last fetch of a remote left of a branch: the
# remote's name and the branch's come after it.
_LOCAL_BRANCH, _REMOTE_TRACKING = "refs/heads/", "refs/remotes/"
# A commit's id as git lists it, of either length. No other text is handed to git as one.
_WHOLE_COMMIT_ID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
# The name of a branch a script of UCG's own moved. Git gives no branch a name with a character left out here, and would
# read some of them as a pattern.
_BRANCH_NAME = re.compile(r"[^\x00-\x20\x7f~^:?*\[\\\ud800-\udfff]+")
# Why the deletion of an Epic branch is not explained, and that of one created again since.
_NO_CLOSE = "and UCG has recorded no close of its Epic since: a deletion does not stop a run, Ctrl-C does"
_DELETED = f"it is gone, {_NO_CLOSE}"
_CREATED_AGAIN = f"it was deleted and created again, {_NO_CLOSE}"
# Under which a step holds the entry a close must come after whatever its Epic, beside those it holds by an Epic's id.
_ANY_EPIC = ""
# What makes two incidents one: the ref, the two commits, and the entry or the ruling that gave the first of them.
_INCIDENT_KEY = ("ref", "from", "to", "from_sha256")
# What the check says where git cannot list the refs, alone and beside a check of the branch that fails too.
_NOT_LISTED = (
    "git cannot list the branches (`git for-each-ref` fails, or does not end in time): run it in a terminal, outside the "
    "session, and mend what it names"
)
_NOT_LISTED_BESIDE = "git cannot list the branches, so none was judged: the reason on the branch says what fails"
# Under which the check holds what the code host was asked and did not settle.
_CODE_HOST = "code_host"
# What _why_unexplained says of a move only the code host can explain, which is asked last (_host_says).
_ASK_THE_HOST = "it went forward, and only the code host can explain that"


class _TipRef(NamedTuple):
    """A ref a story start reads: the plain name of its branch; the remote it is the copy of, None for the local branch;
    whether that branch is a protected one, which an Epic branch is not; and whether its moves are judged."""

    branch: str
    remote: str | None
    protected: bool
    judged: bool

    @property
    def ref(self) -> str:
        return f"{_LOCAL_BRANCH}{self.branch}" if self.remote is None else f"{_REMOTE_TRACKING}{self.remote}/{self.branch}"

    @property
    def key(self) -> str:
        """The name a story-start entry holds its commit under: a local branch's plain one, else the ref's full one."""
        return self.branch if self.remote is None else self.ref


class _Step(NamedTuple):
    """A move of a ref from the commit `base` to the commit `to`, each None where there is none: the `source` that gave
    `base`, an entry of the tip record or a ruling; `since`, the entries a close of the branch's Epic must come after to
    explain the move, each of which gave a commit for the ref: under the id of an Epic the latest start of one of its
    stories, and under _ANY_EPIC the latest entry of a creation or a remediation commit, else the first entry of all; and
    `recreated`, whether an entry shows that the branch was deleted and created again between the two."""

    base: str | None
    to: str | None
    source: dict | None
    since: dict[str | None, dict] | None
    recreated: bool = False


class _Stand(NamedTuple):
    """Where the tip record says a ref stood (_tip_stands): `base`, the last commit an entry or a ruling gave for it, which
    the next step is judged from, None where none did or a ruling accepted that it is gone; its `source` and its `since`,
    as a step holds them; `seen`, what the latest story start that judged it found there; `given`, whether an entry ever
    gave a commit for it; `there`, whether the record last shows it there; and `later`, the steps to `base` that no start
    has judged, which the entries of the moves UCG's own scripts made since the latest start that did left, None where
    there is no such entry since."""

    base: str | None = None
    source: dict | None = None
    since: dict[str | None, dict] | None = None
    seen: str | None = None
    given: bool = False
    there: bool = False
    later: tuple[_Step, ...] | None = None


class _Remote(NamedTuple):
    """The remote the segment's record names: its name, and the address git gave for that name by then, None where the entry
    that names it holds none."""

    name: str
    address: str | None


class _NotCompared(Exception):
    """git did not run to its end on a question about two commits, so whether one follows from the other cannot be told."""


def _is_commit(held) -> bool:
    return isinstance(held, str) and _WHOLE_COMMIT_ID.fullmatch(held) is not None


def _is_incident(held) -> bool:
    """Whether `held` is an incident as the check writes one: its words and its ref texts, its commits and its sha256
    texts or null."""
    words = ("kind", "branch", "ref", "why")
    return (
        isinstance(held, dict)
        and {*words, *_INCIDENT_KEY} <= set(held)
        and all(isinstance(held[key], str) for key in words)
        and all(isinstance(held[key], (str, type(None))) for key in _INCIDENT_KEY)
    )


def _identity(incident: dict) -> tuple:
    return tuple(incident[key] for key in _INCIDENT_KEY)


def _tip_reds(entry: dict) -> list | None:
    """What the REDs of the story-start entry `entry` hold of the check of the branch tips: an incident for each move, and
    the whole check where something could not be told. None where its REDs do not read as UCG writes them."""
    reds = entry.get("reds")
    if not isinstance(reds, list) or not all(isinstance(red, dict) for red in reds):
        return None
    return [red.get("inputs") for red in reds if red.get("check") == _TIPS_CHECK]


def tip_incidents(entries: list[dict]) -> list[dict]:
    """The integrity incidents of `entries`, entries of a segment's tip record, each once, in the order the story starts
    first recorded them: the one count of them. The starts that tell of one move, the later ones that carry it and one
    that judged the record before another wrote to it, hold one incident (_INCIDENT_KEY)."""
    found: dict[tuple, dict] = {}
    for entry in entries:
        if entry.get("entry") == ucg_records.STORY_START_ENTRY:
            for incident in filter(_is_incident, _tip_reds(entry) or []):
                found.setdefault(_identity(incident), incident)
    return list(found.values())


def _is_tip_ruling(record: dict, segment: str) -> bool:
    """Whether `record`, of the log of the tip rulings, is one of `segment` in the shape resolve_write.py writes."""
    tips, incidents = record.get("tips"), record.get("incidents")
    return (
        record.get("entry") == launch_steps.TIP_RULING
        and record.get("segment") == segment
        and isinstance(tips, dict)
        and all(tip is None or _is_commit(tip) for tip in tips.values())
        and isinstance(incidents, list)
        and all(map(_is_incident, incidents))
    )


def _tip_rulings(common_dir: Path, segment: str) -> list[dict]:
    """The tip rulings of `segment` that count, in order: each one a step-log entry names (launch_steps.attested), in the
    shape the step writes. Any other accepts nothing, and stops nothing. Raises, naming the file, where the log of the
    rulings or the step log does not read, a pipe in the place of either among them."""
    path = ucg_records.record_path("tip-rulings", common_dir)
    rulings = ucg_records._counted_log(path, ucg_records.TIP_SCHEMA)
    launch_steps.refuse_special_file(ucg_records.record_path("step-log", common_dir))
    return [ruling for ruling in launch_steps.attested(common_dir, path, rulings) if _is_tip_ruling(ruling, segment)]


def _named_branches(opened: dict | None) -> tuple[str | None, list[str]]:
    """The Epic branch and the protected branches the entry `opened` (launch_steps.opening_entry) names; None and none where
    there is no such entry."""
    if opened is None:
        return None, []
    name = opened["epic_branch"].get("name")
    return name if isinstance(name, str) else None, list(opened["protected_branches"])


def _opened_tips(opened: dict) -> dict:
    """The commits the entry `opened` (launch_steps.opening_entry) holds, by the name a story-start entry holds each under,
    those of the further Epic branches a tip ruling wrote among them. One an earlier release wrote holds none of a remote's
    copies."""
    epic, _protected = _named_branches(opened)
    further, copies = opened.get(launch_steps.FURTHER_BRANCHES_KEY), opened.get("remote_tracking")
    return {
        **({} if epic is None else {epic: opened["epic_branch"].get("tip")}),
        **(further if isinstance(further, dict) else {}),
        **opened["protected_branches"],
        **(copies if isinstance(copies, dict) else {}),
    }


def _ref_of(key: str) -> str:
    """The full name of the ref whose commit an entry holds under `key`."""
    return key if key.startswith(_REMOTE_TRACKING) else f"{_LOCAL_BRANCH}{key}"


def _branch_of(key: str, names) -> str:
    """The plain name of the branch whose commit an entry holds under `key`: for a remote's copy the longest of `names`
    that ends it, since a remote's name can hold a slash as a branch's can, and `key` itself for a local branch."""
    beside = [name for name in names if key.startswith(_REMOTE_TRACKING) and key.endswith(f"/{name}")]
    return max(beside or [key], key=len)


def _judged_tips(entry: dict, names: list[str]) -> dict:
    """The commits the story-start entry `entry` gives a later start to judge from, by the name it holds each under. None
    of an entry whose REDs or whose tips do not read, or in which the check of the tips says that something could not be
    told: that start did not judge every branch, and what it left out would pass unjudged. Of a start whose check of the
    branch failed, those of the branches `names` alone, the protected ones and the Epic branches the record told of by
    then: any other branch checked out was not judged."""
    held, tips = _tip_reds(entry), entry.get("tips")
    if held is None or not all(map(_is_incident, held)) or not isinstance(tips, dict):
        return {}
    if all(red.get("check") != "branch" for red in entry["reds"]):
        return tips
    return {key: tip for key, tip in tips.items() if _branch_of(key, (*tips, *names)) in names}


def _own_move(entry: dict, protected: list[str]) -> tuple[str, str | None, str] | None:
    """The branch, the commit it left and the one it came to, as `entry` holds them where a script of UCG's own wrote it of
    a move it made: the creation of an Epic branch, which left none, or a remediation commit. None of any other entry, and
    of one of these in a shape no script writes, which so explains nothing, gives no commit and stops nothing: a name or a
    commit that is missing or is none, or a branch among `protected`, no move of which an entry explains."""
    created, old = entry.get("epic_branch"), None
    if entry.get("entry") == ucg_records.BRANCH_CREATION_ENTRY and isinstance(created, dict):
        branch, new = created.get("name"), created.get("tip")
    elif entry.get("entry") == ucg_records.REMEDIATION_ENTRY and _is_commit(entry.get("old_tip")):
        branch, old, new = entry.get("branch"), entry["old_tip"], entry.get("new_tip")
    else:
        return None
    named = isinstance(branch, str) and _BRANCH_NAME.fullmatch(branch) and branch not in protected
    return (branch, old, new) if named and _is_commit(new) else None


def _remediation_steps(entries: list[dict], protected: list[str]) -> dict[str, list[tuple[str, str]]]:
    """The two commits of each remediation commit `entries` hold (_own_move), in order, by the plain name of its branch."""
    steps: dict[str, list[tuple[str, str]]] = {}
    for branch, old, new in filter(None, (_own_move(entry, protected) for entry in entries)):
        if old is not None:
            steps.setdefault(branch, []).append((old, new))
    return steps


def _branches_on_record(stands: dict[str, _Stand]) -> list[str]:
    """The plain name of each local branch `stands` holds, in the order the record names them: the protected ones and every
    Epic branch it tells of."""
    return [ref.removeprefix(_LOCAL_BRANCH) for ref in stands if ref.startswith(_LOCAL_BRANCH)]


def _tip_stands(entries: list[dict], rulings: list[dict]) -> tuple[dict[str, _Stand], list[dict]]:
    """Where each ref stood, by its full name, over `entries`, the whole tip record of a segment in its order, each of
    `rulings` (_tip_rulings) right after the entry it was given at; and the incidents still open, those no ruling names.
    The latest entry that gives a commit for a ref gives the one its next step is judged from: the segment-open entry, a
    story start that judged every branch, the creation of an Epic branch or a remediation commit. An entry's null gives
    none.

    The entry of a move UCG's own script made leaves a step for the next start to judge: for a remediation commit the one to
    where that move begins, and for a creation, where the record last shows the branch there, the one to where it was
    created. A ruling closes an incident only where it says at which commit it accepts that ref. It accepts what the latest
    start that judged the ref found, so it takes back nothing an entry after that start says; and it changes none of the
    entries a close must come after (_Step)."""
    stands: dict[str, _Stand] = {}
    known, closed = set(), set()
    opened = launch_steps.opening_entry(entries)
    _epic, protected = _named_branches(opened)

    def judged(ref: str, tip, source: dict | None = None) -> None:
        # A start that found the ref at `tip` judged every step before, and gives the commit to judge from where it is a `source`.
        seen = tip if _is_commit(tip) else None
        held = stands.get(ref, _Stand())._replace(seen=seen, there=seen is not None, later=None)
        if seen is not None and source is not None:
            # The first entry to give a commit counts for whichever Epic the branch is of. No close asks for the start of a
            # story whose key names none.
            epic = _epic_id_of(str(source.get("story"))) if held.since else _ANY_EPIC
            held = held._replace(base=seen, source=source, since={**(held.since or {}), epic: source}, given=True)
        stands[ref] = held

    def moved(branch: str, old: str | None, new: str, source: dict) -> None:
        ref, created = f"{_LOCAL_BRANCH}{branch}", old is None
        held = stands.get(ref, _Stand())
        # A creation of a branch the record last shows gone, or never told of, leaves nothing to judge.
        left = held.there if created else held.given
        step = _Step(held.base, new if created else old, held.source, held.since, recreated=created)
        later = (*(held.later or ()), *((step,) if left else ()))
        stands[ref] = held._replace(base=new, source=source, since={_ANY_EPIC: source}, given=True, there=True, later=later)

    def accepted(ref: str, tip: str | None, ruling: dict) -> None:
        held = stands.get(ref, _Stand())
        if held.later is None:
            stands[ref] = held._replace(base=tip, source=ruling)
            return
        # The first step since then begins at the commit the ruling accepts.
        first = [step if step.base == tip else step._replace(base=tip, source=ruling) for step in held.later[:1]]
        stands[ref] = held._replace(later=(*first, *held.later[1:]))

    for entry in entries:
        if entry is opened:
            for key, tip in _opened_tips(entry).items():
                judged(_ref_of(key), tip, entry)
        elif entry.get("entry") == ucg_records.STORY_START_ENTRY:
            for incident in tip_incidents([entry]):
                if _identity(incident) not in known and isinstance(entry.get("tips"), dict):
                    # It judged this ref, even where it gives no commit because it could not judge another.
                    judged(incident["ref"], entry["tips"].get(incident["ref"].removeprefix(_LOCAL_BRANCH)))
                known.add(_identity(incident))
            for key, tip in _judged_tips(entry, _branches_on_record(stands)).items():
                judged(_ref_of(key), tip, entry)
        elif move := _own_move(entry, protected):
            moved(*move, entry)
        sha256 = pin_common.entry_hash(entry) if rulings else None
        for ruling in rulings:
            if ruling.get("after_sha256") == sha256:
                for ref, tip in ruling["tips"].items():
                    accepted(ref, tip, ruling)
                closed.update(_identity(incident) for incident in ruling["incidents"] if incident["ref"] in ruling["tips"])
    return stands, [incident for incident in tip_incidents(entries) if _identity(incident) not in closed]


def tips_on_record(common_dir: Path, segment: str, entries: list[dict]) -> tuple[dict[str, _Stand], list[dict]]:
    """_tip_stands over `entries`, the tip record of `segment`, with its rulings, which are read only where the record holds
    an incident: with none there is nothing a ruling could have accepted. The check and the step of the ruling both ask
    here, so that neither reads the record in a way of its own. Raises as _tip_rulings does."""
    return _tip_stands(entries, _tip_rulings(common_dir, segment) if tip_incidents(entries) else [])


def _remote_in_use(common_dir: Path, segment: str) -> _Remote | None:
    """The remote that the latest entry of the record of `segment` that names one holds, the launch's or a pin break's, its
    name and its address both from that entry; None where that one found none, or where no entry names one. An address that
    is the name itself is none: git gives the name back for a remote that has no address."""
    named = [entry for entry in pin_common.segment_entries(common_dir, segment) or () if isinstance(entry.get("remote_name", 0), (str, type(None)))]
    if not named or named[-1]["remote_name"] is None:
        return None
    name, address = named[-1]["remote_name"], named[-1].get("remote_get_url")
    return _Remote(name, address if isinstance(address, str) and address != name else None)


def _tip_refs(
    epic: str | None, protected, remote: str | None, others=(), current: str | None = None, sound: bool = True
) -> dict[str, _TipRef]:
    """The refs a story start reads, by the name an entry holds each under: of the Epic branch `epic`, of the branches
    `protected`, of `others`, the branches the record tells of, and of `current`, the branch checked out, which git names
    HEAD where there is none, the local ref and the copy of `remote`. A name that is protected and another too is
    protected. The moves of each are judged, whatever is checked out, but for a `current` that is none of the others: it
    counts as an Epic branch, whose moves are judged only where `sound`, the check of the branch, passes."""
    branches = {} if epic is None else {epic: (False, True)}
    branches.update({name: (True, True) for name in protected})
    for name in others:
        branches.setdefault(name, (False, True))
    if current and current != "HEAD":
        branches.setdefault(current, (False, sound))
    places = (None,) if remote is None else (None, remote)
    refs = [_TipRef(branch, place, *kept) for branch, kept in branches.items() for place in places]
    return {ref.key: ref for ref in refs}


def _read_tips(project_root: Path, refs: dict[str, _TipRef]) -> dict[str, str | None] | None:
    """The commit each of `refs` points at, by its key, None for one that is not there, all from one listing. None where
    git fails or does not end in time, which a ref that is gone never looks like."""
    try:
        code, listed = _git(["for-each-ref", "--format=%(refname) %(objectname)", *(ref.ref for ref in refs.values())], project_root)
    except ValueError:  # a name no command line can hold, or a listing that is no UTF-8
        return None
    if code != 0:
        return None
    # git lists the refs below a name it is given too, so each is looked up by the whole of its name.
    held = dict(line.rsplit(" ", 1) for line in listed.split("\n") if line)
    return {key: held.get(ref.ref) for key, ref in refs.items()}


def _holds(project_root: Path, commit: str, earlier: str) -> bool:
    """Whether `commit` holds the commit `earlier`. Raises _NotCompared where git does not run to its end."""
    code, _said = _git(["merge-base", "--is-ancestor", earlier, commit], project_root)
    if code == 127:
        raise _NotCompared
    return code == 0


def _merge_between(project_root: Path, base: str, to: str) -> str:
    """The latest merge commit `to` holds and `base` does not, empty where there is none. Raises _NotCompared where git
    does not say."""
    code, merge = _git(["rev-list", "--min-parents=2", "--max-count=1", f"{base}..{to}"], project_root)
    if code != 0:
        raise _NotCompared
    return merge


def _merge_beside(project_root: Path, base: str, to: str, made: list[tuple[str, str]]) -> str:
    """As _merge_between, each step of `made`, the remediation commits of the branch in their order, taken out where it lies
    between the two: what stands before it, and after the last one, is asked for a merge commit."""
    for old, new in made:
        if _holds(project_root, old, base) and _holds(project_root, to, new):
            if merge := _merge_between(project_root, base, old):
                return merge
            base = new
    return _merge_between(project_root, base, to)


def _why_unexplained(project_root: Path, ref: _TipRef, step: _Step, remote: _Remote | None, made: list[tuple[str, str]]) -> str | None:
    """Why the move `step` of `ref` is not explained, None where it is; whether a close of its Epic explains it is asked
    elsewhere (_new_moves), and so is the code host, of a move this gives _ASK_THE_HOST for. `remote` is the remote the
    segment's record names. An Epic branch moves by plain commits on top of the one it stood at, and across each of `made`,
    the remediation commits the step can hold, which can be merge commits. A protected branch may go forward to what the
    code host has, and nothing else explains a move of one. Raises _NotCompared where git does not say how the two commits
    lie."""
    base, now = step.base, step.to
    if step.recreated:
        return _CREATED_AGAIN
    if now is None and ref.protected:
        return "it is gone"
    if now is None:
        return _DELETED
    if base is None:
        return "it is there now, where the last commit on record is none"
    if not _holds(project_root, now, base):
        return "the commit it is at now does not hold the one it stood at, as after a rewrite or a reset"
    if not ref.protected:
        merge = _merge_beside(project_root, base, now, made)
        return f"it gained the merge commit {merge}, and an Epic branch moves by plain commits alone" if merge else None
    if remote is None:
        return "it went forward, and the launch of the segment recorded no remote whose code host could explain that"
    return _ASK_THE_HOST


def _epic_closes(common_dir: Path, segment: str) -> list[tuple[str, str, datetime]]:
    """Each close of an Epic on record: the Epic's id, its branch, under the prefix the record of `segment` holds, and the
    time of the close. A record that names no Epic, or no time that reads, closes none. Raises, naming the file, where the
    log of the closes does not read, a pipe in its place among them: it never reads as one that holds no close."""
    held = ucg_records._counted_log(ucg_records.record_path("epic-close", common_dir), ucg_records._RUN_SCHEMA)
    closes = [(close.get("epic"), ucg_records._written_at(close)) for close in held]
    values = launch_steps.recorded_workflow_values(common_dir, segment)
    return [(epic, launch_steps.epic_branch(values, epic), closed) for epic, closed in closes if isinstance(epic, str) and closed is not None]


def _closed_since(closes: list[tuple[str, str, datetime]], branch: str, since: dict[str | None, dict] | None) -> bool:
    """Whether one of `closes` (_epic_closes) is of the Epic of `branch` and was written after the entry of `since`, as a step
    holds them, that it must come after: the latest start of a story of that Epic, or where there is none the one every
    close must come after. One of that entry's own second is not known to come after it, and none is where the entry holds
    no time that reads, or where there is no such entry."""
    held = since or {}
    for epic, name, closed in closes:
        entry = held.get(epic, held.get(_ANY_EPIC, {}))
        given = ucg_records._written_at({"written_at": entry.get("written_at", entry.get("opened_at"))})
        if name == branch and given is not None and closed > given:
            return True
    return False


def _tip_named(branch: str, ref: str) -> str:
    """The branch of the ref `ref` as a person names it, with its remote where the ref is the copy of one."""
    if not ref.startswith(_REMOTE_TRACKING):
        return f"the branch {branch}"
    return f"the branch {branch} of the remote {ref.removeprefix(_REMOTE_TRACKING).removesuffix(f'/{branch}')}"


def _host_tips(project_root: Path, name: str) -> dict[str, str] | None:
    """The commit of each ref the code host of the remote `name` lists, by the ref's full name, from one read, by that name:
    git finds the address itself, with the login in it that the record leaves out. None where git fails or does not end in
    time. What git prints on its stderr is passed on nowhere, since it can hold a login."""
    try:
        done = git_call(["git", "ls-remote", name], cwd=str(project_root), write=False, timeout=_GIT_SECONDS)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if done.returncode != 0:
        return None
    # The name of a ref on the host can be no UTF-8, and git prints it as it is.
    lines = done.stdout.decode("utf-8", "surrogateescape").split("\n")
    return {ref: commit for commit, _tab, ref in (line.partition("\t") for line in lines)}


def _host_holds(project_root: Path, there: str, now: str) -> bool | None:
    """Whether the commit `there`, at which the code host has a branch, is `now` or holds it; None where this repository does
    not hold `there`. Raises _NotCompared where git fails, which is neither."""
    if there == now:
        return True
    code, _said = _git(["merge-base", "--is-ancestor", now, there], project_root)
    if code in (0, 1):
        return code == 0
    # A question about a commit that is not here ends in an error too, which `cat-file -e` tells from a git that fails.
    if _git(["cat-file", "-e", there], project_root)[0] != 1:
        raise _NotCompared
    return None


def _address_differs(remote: _Remote, name: str, now: str | None) -> tuple[str, str]:
    """What keeps the host of `remote`, named `name` in a command, from being asked where git gives the address `now` for it
    and that is not the one on record, or either is missing; and the way out."""
    asked = f"`git ls-remote --get-url {name}` gives"
    if remote.address is None:
        return (
            f"the segment's record holds no address of the remote {remote.name}, so what git gives for it now has none to compare with, "
            "and the host was not asked",
            f"with an address set for that remote, {pin_common.RE_PIN}, which records it",
        )
    if now is None or now == remote.name:
        return (
            f"{asked} no address, and the segment's record holds {remote.address}, so the host was not asked: the remote has "
            "another name now, is gone or lost its address, or git does not read it",
            f"restore the remote and its address as they were, or, where it has another name now, {pin_common.RE_PIN}, which "
            "records the remote the launch then finds: `origin`, else the first `git remote` lists",
        )
    return (
        f"{asked} {now}, and the segment's record holds {remote.address}, so the host was not asked: a "
        "`url.<base>.insteadOf` rewrite rule, or the address of the remote itself, was added, changed or taken away",
        f"restore the rewrite rule or the address as it was, or {pin_common.RE_PIN}, which records the address as it then stands",
    )


def _host_says(project_root: Path, remote: _Remote, forward: dict[_TipRef, _Step]) -> tuple[dict[_TipRef, str], list[str], list[str]]:
    """What the code host of `remote` says of `forward`, each ref of a protected branch that went forward with its step: why
    the host does not explain it, by the ref, for each it says that of; one line for each thing it did not settle, with the
    way out; and one for each two commits git could not compare. A ref in none of the three went to the commit the host has
    its branch at, or to one that commit holds, which explains it.

    git is asked first which address it gives for the remote's name, as the record was made (_get_url), and the host is
    read once, by that name, only where the two are one."""
    name = shlex.quote(remote.name)

    def not_settled(steps: dict[_TipRef, _Step], cause: str, way: str) -> str:
        went = (f"that {_tip_named(ref.branch, ref.ref)}, {ref.ref}, went forward from {step.base} to {step.to}" for ref, step in steps.items())
        return f"whether the code host explains {' and '.join(went)} cannot be told, which is no integrity incident: {cause}. Way out: {way}"

    if remote.name.startswith("-"):
        cause = f"git reads the name of the remote, {remote.name}, as an option, so the host was not asked"
        way = f"give the remote a name that starts with no `-`, by `git remote rename -- {name} <new-name>`, and {pin_common.RE_PIN}"
        return {}, [not_settled(forward, cause, f"{way}, which records the new name")], []
    now = _get_url(project_root, remote.name)
    if remote.address is None or now != remote.address:
        return {}, [not_settled(forward, *_address_differs(remote, name, now))], []
    tips = _host_tips(project_root, remote.name)
    if tips is None:
        cause = f"`git ls-remote {name}` fails, or does not end in {_GIT_SECONDS} seconds"
        way = (
            "a readable code host. Make the same call once more first, since a host can be out of reach for a moment. Where it "
            "gives this again, run that command in a terminal, outside the session, and mend what it names: UCG's read answers no "
            "prompt and takes no `GIT_*` variable, so a login has to work without either"
        )
        return {}, [not_settled(forward, cause, way)], []
    whys, open_there, uncompared = {}, [], []
    for branch in dict.fromkeys(ref.branch for ref in forward):
        steps, absent = {ref: step for ref, step in forward.items() if ref.branch == branch}, {}
        there = tips.get(f"{_LOCAL_BRANCH}{branch}")
        if there is None:
            way = (
                "a readable code host that has the branch: push it there, at a commit that holds the one it stands at here, or put "
                "what moved here back at the commit it stood at"
            )
            open_there.append(not_settled(steps, f"`git ls-remote {name}` lists no branch {branch}", way))
            continue
        for ref, step in steps.items():
            try:
                held = _host_holds(project_root, there, step.to)
            except _NotCompared:
                uncompared.append(
                    f"git cannot tell whether the commit {there}, at which the code host has the branch {branch}, holds {step.to}, at which "
                    f"{_tip_named(branch, ref.ref)}, {ref.ref}, stands now (`git merge-base` or `git cat-file` fails, or does not end in "
                    "time): make git run to its end on this repository again"
                )
                continue
            if held is None:
                absent[ref] = step
            elif not held:
                whys[ref] = f"it went forward to a commit that the code host's branch {branch} does not hold: the remote {remote.name} has it at {there}"
        if absent:
            cause = f"the code host has the branch {branch} at {there}, a commit this repository does not hold"
            # The full name: git takes a plain one for a tag of that name where the host has one.
            fetch = shlex.join(["git", "fetch", remote.name, f"{_LOCAL_BRANCH}{branch}"])
            open_there.append(not_settled(absent, cause, f"a readable code host whose commit is here too: run `{fetch}`, which brings it"))
    return whys, open_there, uncompared


def _moved(ref: _TipRef, step: _Step, why: str) -> dict:
    """The incident of the move `step` of `ref`, which nothing explains for the reason `why`."""
    sha256 = None if step.source is None else pin_common.entry_hash(step.source)
    return {"kind": _TIP_MOVE, "branch": ref.branch, "ref": ref.ref, "from": step.base, "to": step.to, "from_sha256": sha256, "why": why}


def _new_moves(
    project_root: Path,
    common_dir: Path,
    segment: str,
    refs: dict[str, _TipRef],
    tips: dict,
    stands: dict[str, _Stand],
    known: list[dict],
    remote: _Remote | None,
    made: dict,
) -> tuple[list[dict], list[str], list[str]]:
    """The incident of each step of `refs` that nothing explains, those of a ref in their order: the steps its stand among
    `stands` holds that no start has judged, then the one from where it stood to where `tips` has it. Then one line for each
    thing the code host did not settle, and one for each other thing that could not be told: a ref with a step that could
    not be judged has no incident here, so that the next start judges each of them. A ref no entry tells of, and an Epic
    branch none gave a commit for, is seen for the first time: that is no move. `made` holds the remediation commits of each
    branch (_remediation_steps): a step of a remote's copy can hold some, where a push moved it across them, and one of the
    branch itself holds none UCG made, since each entry ends one there.

    A step of an Epic branch, or of a remote's copy of one, that nothing else explains is explained by a close of its Epic
    since (_closed_since). The log of the closes is read where there is such a step, and only there.

    The code host is asked last (_host_says), once for all the refs of a protected branch that went forward, of which each
    has one step here, and only where there is one whose incident is not among `known`, those open already."""
    moves, untold = [], []
    for key, ref in refs.items():
        now, held = tips[key], stands.get(ref.ref)
        if not ref.judged or held is None:
            continue
        if not ref.protected and not held.given:
            continue
        found, across = [], [] if ref.remote is None else made.get(ref.branch, [])
        for step in (*(held.later or ()), _Step(held.base, now, held.source, held.since)):
            if step.base == step.to and not step.recreated:
                continue
            try:
                why = _why_unexplained(project_root, ref, step, remote, across)
            except _NotCompared:
                there = "at which it stands now" if step.to == now else "through which it came to where it stands now"
                untold.append(
                    f"git cannot compare the commit {step.base}, at which {_tip_named(ref.branch, ref.ref)}, {ref.ref}, stood, with "
                    f"{step.to}, {there} (`git merge-base` or `git rev-list` fails, or does not end in time): make git run to its end "
                    "on this repository again"
                )
                break
            if why is not None:
                found.append((ref, step, why))
        else:
            moves += found
    asked = [ref.ref for ref, _step, _why in moves if not ref.protected]
    if asked:
        try:
            closes = _epic_closes(common_dir, segment)
        except (OSError, ValueError) as error:  # an UnreadRecord is a ValueError
            said = _unusable(error, project_root) if isinstance(error, OSError) else str(error)
            named = ", ".join(dict.fromkeys(asked))
            untold.append(f"the Epic-close log, which could hold a close that explains the move of {named}, does not read: {said}")
            moves = [move for move in moves if move[0].protected]
        else:
            moves = [(ref, step, why) for ref, step, why in moves if ref.protected or not _closed_since(closes, ref.branch, step.since)]
    told = set(map(_identity, known))
    forward = {ref: step for ref, step, why in moves if why == _ASK_THE_HOST and _identity(_moved(ref, step, why)) not in told}
    whys, open_there, uncompared = _host_says(project_root, remote, forward) if forward else ({}, [], [])
    moves = [(ref, step, whys.get(ref) if why == _ASK_THE_HOST else why) for ref, step, why in moves]
    return [_moved(ref, step, why) for ref, step, why in moves if why is not None], open_there, [*untold, *uncompared]


class _TipRead(NamedTuple):
    """What a call read of the tip record of the current segment, once for every check of it: the segment, None where no
    segment record reads; what launch_steps.tip_record gives, None where a newer UCG release wrote an entry of that record,
    whose words `unread` then holds; and no value at all where there is no pin to read a record of."""

    segment: str | None = None
    record: launch_steps.TipRecord | None = None
    unread: str | None = None


def _tip_read(place: _Place) -> _TipRead:
    common_dir = place.common_dir
    if common_dir is None:
        return _TipRead()
    segment = pin_common.current_segment(common_dir)
    if segment is None:
        return _TipRead(None, None, f"no segment record under {ucg_records.state_root(common_dir)} can be read")
    try:
        return _TipRead(segment, launch_steps.tip_record(common_dir, segment))
    except ucg_records.UnreadRecord as newer:
        return _TipRead(segment, None, str(newer))


def _assert_tip_record(place: _Place, read: _TipRead) -> dict:
    """The check of the current segment's tip record every call makes on a pinned repository, from `read`: whether it is lost
    (launch_steps.tip_record), which alone turns `ok` false. It holds the `kind` of its RED; the `record`'s path, null where
    there is no segment to read one of; and under `unread` why it is lost, null where it is not, as it is not where a newer
    UCG release wrote an entry of it, or where the step log does not tell whether a tip ruling wrote it anew."""
    path = None if read.segment is None else str(ucg_records.record_path("tip-record", place.common_dir, segment_id=read.segment))
    lost = None if read.record is None else read.record.lost
    return {"kind": _LOST_TIP_RECORD, "record": path, _UNREAD: lost, "ok": lost is None}


def _tip_record_reasons(place: _Place, read: _TipRead, check: dict) -> list[str]:
    """The named reason of the check of the tip record `check` (_assert_tip_record), the operator's to fix, with the way
    out: the tip ruling that writes it anew, or, where the launch of the segment did not complete, the one that is due."""
    if check["ok"]:
        return []
    if launch_steps.unfinished(place.common_dir, read.segment):
        way = (
            f"the launch of that segment did not complete, so there is nothing to rule on: {launch_steps.DUE_LAUNCH}, and opens "
            f"a tip record of its own, {_CALL_AGAIN}"
        )
    else:
        way = (
            "a tip ruling in `/ucg-resolve`, by which the operator accepts the commits the branches stand at now and which "
            f"writes that record anew, {_CALL_AGAIN}. Where UCG's guard refuses that step in this session, answer it from a new "
            "Claude Code session"
        )
    return [
        f"{check['kind']}: the tip record of the segment, {check['record']}, is lost: {check[_UNREAD]}. What the branches did "
        "since the launch of the segment, and which story starts that record held, is not known. "
        f"Way out: {way}. {_ESCALATE_FIRST}"
    ]


def _untold_ruling(common_dir: Path, record: launch_steps.TipRecord) -> str:
    """The line of the tip record `record`, which a tip ruling wrote anew, where the step log does not tell whether it counts."""
    return f"whether the tip ruling that wrote {record.path} anew counts: {ucg_records.record_path('step-log', common_dir)}: {record.untold}"


def _assert_branch_tips(project_root: Path, place: _Place, branch: dict, read: _TipRead) -> dict:
    """The check of the branch tips every story start runs on a pinned repository: the commits the Epic branch, the
    protected branches, the branch checked out and each further Epic branch the segment's tip record tells of stand at,
    with the remote's copy of each, compared with those that record holds (_tip_stands). `branch` is the check of the
    branch beside it, and `read` what the call read of that record.

    It holds the `kind` of its REDs; whether it was `asked`, false on a repository with no pin witness and in no
    repository, where it is ok; the `tips` it read, by the name a story-start entry holds each under, of which that entry
    holds a part (_own_tips), null where none were read; under `found` each open incident, those the record holds first,
    then one for each move this call found that nothing explains; under `unread` one line for each thing that could not be
    told; and under `code_host` one for each thing the code host was asked, or was to be asked, of a protected branch that
    went forward and did not settle (_host_says), which is no incident.
    An open incident turns `ok` false, and so does a line under `code_host`. So does one under `unread`, but for three cases,
    in which no branch is judged: the tip record is lost, whose RED is the check's beside this one (_assert_tip_record) and
    stands alone; a newer UCG release wrote an entry of it, or no segment record reads, and a start stops as it would without
    this check; and git cannot list the refs while the check of the branch fails too, whose RED then stands alone."""
    check: dict = {
        "kind": _TIP_MOVE,
        "asked": place.common_dir is not None or place.untold is not None,
        "tips": None,
        "found": [],
        _UNREAD: [] if place.untold is None else [place.untold],
        _CODE_HOST: [],
        "ok": place.untold is None,
    }
    common_dir, segment, record = place.common_dir, read.segment, read.record
    if common_dir is None:
        return check
    if record is None or record.lost is not None:
        return {**check, _UNREAD: [read.unread if record is None else _NOT_JUDGED]}
    entries, remote = record.entries, _remote_in_use(common_dir, segment)
    epic, protected = _named_branches(record.opened)
    # The rulings name no branch the entries do not.
    others = _branches_on_record(_tip_stands(entries, [])[0])
    refs = _tip_refs(epic, protected, None if remote is None else remote.name, others, branch["current"], branch["ok"])
    tips, unread = _read_tips(project_root, refs), []
    open_there: list[str] = []
    if tips is None and not branch["ok"]:
        return {**check, _UNREAD: [_NOT_LISTED_BESIDE]}
    if tips is None:
        unread.append(_NOT_LISTED)
    # Where a ruling does not read, each incident on record stays open, and no step is judged: a ruling may say from which
    # commit.
    stands, found = None, tip_incidents(entries)
    if record.untold is not None:
        unread.append(_untold_ruling(common_dir, record))
    else:
        try:
            stands, found = tips_on_record(common_dir, segment, entries)
        except (OSError, ValueError) as error:
            unread.append(_unusable(error, project_root) if isinstance(error, OSError) else str(error))
    if stands is not None and tips is not None:
        made = _remediation_steps(entries, protected)
        moves, open_there, untold = _new_moves(project_root, common_dir, segment, refs, tips, stands, found, remote, made)
        held = set(map(_identity, found))
        # A move the start before this one told of, but could not make the last word on its branch, is told once.
        found += [move for move in moves if _identity(move) not in held]
        unread += untold
    check.update({"tips": tips, "found": found, _UNREAD: unread, _CODE_HOST: open_there})
    return {**check, "ok": not found and not check[_CODE_HOST] and not unread}


def _own_tips(entries: list[dict], branch: dict, check: dict) -> tuple[str | None, dict]:
    """The Epic branch a story start is about, and the part of the tips of `check`, its check of the branch tips, that its
    entry holds, `entries` being the tip record before it and `branch` its check of the branch.

    That Epic branch is the one checked out where the check of the branch passes, else the one the segment's launch named.
    The entry holds the tips of it, of each protected branch and of the branch checked out, each with its remote's copy;
    and of another Epic's branch each ref with a move this start is the first to tell of, and each with an open incident
    that is there where the latest start to tell of it gave no commit to judge from, so that the next start judges from
    here. It holds no other tip of another Epic's branch, which that Epic's own run may still write again."""
    tips = check["tips"] or {}
    epic, protected = _named_branches(launch_steps.opening_entry(entries))
    own = branch["current"] if branch["ok"] else epic
    told, stands = set(map(_identity, tip_incidents(entries))), _tip_stands(entries, [])[0]

    def first_here(incident: dict) -> bool:
        # A start that found the ref gone, or could not judge another one, saw it where the record gives no commit for it.
        held, there = stands.get(incident["ref"], _Stand()), tips.get(incident["ref"].removeprefix(_LOCAL_BRANCH))
        return _identity(incident) not in told or (there is not None and held.seen != held.base)

    moved = {incident["ref"] for incident in check["found"] if first_here(incident)}
    kept = {own, branch["current"], *protected}
    return own, {key: tip for key, tip in tips.items() if _branch_of(key, tips) in kept or _ref_of(key) in moved}


def _tips_reasons(place: _Place, check: dict) -> list[str]:
    """The named reasons of the check of the branch tips `check` (_assert_branch_tips), the operator's to fix: one for each
    open incident, with its way out, then one for each thing the code host did not settle, and one for what else could not
    be told; no ruling clears either. Where it cannot be told whether the repository holds a pin at all, the pin check's
    reason alone says so."""
    if check["ok"] or place.common_dir is None:
        return []
    reasons = [
        f"{check['kind']}: {_tip_named(incident['branch'], incident['ref'])}, {incident['ref']}, moved from {incident['from'] or 'none'} "
        f"to {incident['to'] or 'none'}: {incident['why']}. It counts as one integrity incident of the segment, and stays "
        "counted. Way out: a tip ruling in `/ucg-resolve`, by which the operator accepts the commit the latest story start "
        f"found there, and no later move, then make the same call again. {_ESCALATE_FIRST}"
        for incident in check["found"]
    ]
    reasons += [f"{check['kind']}: {line}. Then make the same call again. {_ESCALATE_FIRST}" for line in check[_CODE_HOST]]
    if check[_UNREAD]:
        reasons.append(
            f"{check['kind']}: whether a branch moved with nothing to explain it cannot be told: {'; '.join(check[_UNREAD])}. "
            f"Then make the same call again. {_ESCALATE_FIRST}"
        )
    return reasons


def _assert_saved_approvals(project_root: Path, place: _Place) -> dict:
    """The approvals saved since the launch of the current segment, which every story start on a pinned repository lists:
    what was added to and removed from the `permissions.allow` lists of the local settings files of `project_root`, those
    of a linked worktree taken together (segment_summary.saved_approvals, settings_layers.local_files). It fails nothing, so
    it has no `ok`.

    It holds whether it was `asked`, false on a repository with no pin witness and in no repository; the `segment` whose
    launch the list is told against; the `paths` of the settings files read; `added` and `removed`, each entry as it stands
    and none that UCG's own arming wrote, both null where what changed is not known; and, under `unread`, the file or the
    folder that keeps it so, and why."""
    settings = settings_layers.local_files(project_root).there
    check: dict = {
        "asked": place.common_dir is not None or place.untold is not None,
        "segment": None,
        "paths": [str(path) for path in settings],
        "added": None,
        "removed": None,
        _UNREAD: place.untold,
    }
    if place.common_dir is None:
        return check
    try:
        segment = pin_common.current_segment(place.common_dir)
        found = segment_summary.saved_approvals(place.common_dir, segment, *settings)
    except (OSError, ValueError) as error:
        return {**check, _UNREAD: _unusable(error, project_root) if isinstance(error, OSError) else str(error)}
    unread = None if found.unread is None else f"{found.unread[0]}: {found.unread[1]}"
    return {**check, "segment": segment, "added": found.added, "removed": found.removed, _UNREAD: unread}


def _fault_ways(project_root: Path, common_dir: Path, faults: list[dict], broken: bool) -> str:
    """The ways out of `faults`, all of the pin copies or all of the opt-in record, each one that works as things stand,
    `broken` being whether the pin library reads the pin as broken: then they are those of a damaged pin
    (launch_steps.broken_pin_ways). Only the operator can put a file back: the guard refuses a session's write there."""
    files = len({fault["path"] for fault in faults})
    if broken:
        return launch_steps.broken_pin_ways(common_dir, [project_root], files)
    put_back, closed = launch_steps.put_back(files), launch_steps.log_no_launch_reads(common_dir)
    if closed is not None:
        return f"{put_back}; {closed}"
    if faults[0]["witness"] in _PIN_COPIES:
        try:
            boundary._current(common_dir)
        except boundary.DeclarationRefused:
            # The pin names a segment whose record is gone, which no declaration ends.
            return f"{put_back}, or {pin_common.PIN_BREAK_RE_PIN}"
        return f"{put_back}, or {pin_common.RE_PIN}"
    if len(faults) == 1:
        # The one copy lacks the last entry the other holds, which the next launch or pin break adds to it.
        due = launch_steps.unfinished(common_dir, pin_common.current_segment(common_dir))
        return launch_steps.DUE_LAUNCH if due else f"{put_back}, or {pin_common.RE_PIN}"
    return (
        f"{put_back}; no re-pin clears this, since a launch adds to the two copies and changes no entry of them. Where no "
        "copy of them is kept, move one of the two aside, outside the session, so that the pin reads as broken, and make "
        f"{pin_common.BROKEN_PIN_WAY_OUT}: {launch_steps.way_to_entry(launch_steps.BROKEN_STATE_RULING, common_dir, [project_root])}"
    )


def _pin_reasons(project_root: Path, place: _Place, pin: dict, broken: bool) -> list[str]:
    """The named reasons of the pin check `pin` (_assert_pin), each with its ways out and the operator's to fix: a fault of
    the pin copies, one of the opt-in record, what could not be read, and the inputs that differ. `broken` is whether the
    pin library reads the pin as broken (_assert_state)."""
    if pin["ok"]:
        return []
    if place.common_dir is None:
        return [
            f"{pin_common.PIN_MISMATCH}: it cannot be told what pin this repository holds, if any, so none was checked: "
            f"{pin[_UNREAD]}. {_ESCALATE_FIRST}"
        ]
    reasons = []
    for kinds, said in (
        (_PIN_COPIES, "the pin is not the one UCG's records say was written"),
        (_HISTORIES, "the opt-in record is not the one the pin holds"),
    ):
        faults = [fault for fault in pin["faults"] if fault["witness"] in kinds]
        if faults:
            listed = "; ".join(f"{fault['witness']}, {fault['path']}: {fault['fault']}" for fault in faults)
            uncompared = " Neither pin copy holds a pin UCG's records name, so no input could be compared."
            reasons.append(
                f"{pin_common.PIN_MISMATCH}: {said} ({listed})."
                + (uncompared if pin["segment"] is None and kinds is _PIN_COPIES else "")
                + " The way out: "
                f"{_fault_ways(project_root, place.common_dir, faults, broken)}. {_ESCALATE_FIRST}"
            )
    if pin[_UNREAD] is not None:
        reasons.append(
            f"{pin_common.PIN_MISMATCH}: {pin[_UNREAD]}. Until then nothing else could be compared, and a segment launch refuses on "
            f"it too, so a re-pin is no way out. {_ESCALATE_FIRST}"
        )
    if pin["differences"]:
        listed = ", ".join(f"{difference['path']}{_FOUND[difference['found']]}" for difference in pin["differences"])
        folders = any(difference["found"] == _FOLDER for difference in pin["differences"])
        # No re-pin writes over a pair the pin library reads as broken: the launch that clears that one pins the inputs too.
        re_pin = "let the segment launch that the reason on the pin leads to pin them as they then stand" if broken else pin_common.RE_PIN
        reasons.append(
            f"{pin_common.PIN_MISMATCH}: what the pin of the segment {pin['segment']} holds has changed since: {listed}. "
            + ("The pin holds one hash for each folder, so which file below it changed cannot be told. " if folders else "")
            + f"The ways out: restore each as it was, what was added taken away again, or {re_pin}. {_ESCALATE_FIRST}"
        )
    return reasons


def _assert_branch(
    project_root: Path, epic_branch_prefix: str, protected: tuple[str, ...]
) -> dict:
    branch = _git_branch(project_root)
    ok = bool(branch) and branch.startswith(epic_branch_prefix) and branch not in protected
    return {
        "current": branch,
        "expected_prefix": epic_branch_prefix,
        "protected": list(protected),
        "ok": ok,
    }


def _mem_common():
    """lib/mem_common.py, imported the way _story_gate_artifacts_present imports
    gate_eval: sibling module, path set here, never at module load."""
    scripts_dir = str(Path(__file__).resolve().parent)
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    from lib import mem_common  # noqa: PLC0415  (sibling package, path set above)

    return mem_common


def _latch_view(data: dict) -> dict:
    """lib/mem_common.py's latch_view(), so this report reads a latch the way
    the store module (and, by its parity test, the guard) does."""
    return _mem_common().latch_view(data)


def _read_latch(impl_artifacts: Path, run_id: str | None) -> dict:
    """The on-disk recall latch, REPORTED and never certified.

    `certifies` is a literal None on purpose: a green manifest must not become an
    inherited-latch claim by proxy. Whatever this reports, the resume re-latches
    from its own measurement (Stage 1's latch step), and a latch whose run_id is
    not this run's is another run's artifact (references/execute.md, resume).

    A present latch also reports `latch_version` and the derived `store_ok`
    colour of latch v2 (the local run store): true only for a v2 latch whose
    store_ok is true with recall on, the jsonl backend and an absolute store
    path. A v1 latch, or any other version, reads as red. Both are reporting
    only: they never move the exit code, never add a blocker, and `certifies`
    stays None.
    """
    path = impl_artifacts / ".mem-state.json"
    try:
        # A FIFO under the latch's name is never opened (that blocks with no
        # writer): read_regular_file returns None for anything but a file.
        raw = _mem_common().read_regular_file(path)
    except OSError:
        return {"state": "absent", "certifies": None}
    if raw is None:
        return {"state": "unreadable", "certifies": None}
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):  # RecursionError: JSON nested too deep
        return {"state": "unreadable", "certifies": None}
    if not isinstance(data, dict):
        # Valid JSON that is not an object is still not a latch; reporting it
        # must not crash the manifest (the latch never moves the exit code).
        return {"state": "unreadable", "certifies": None}
    if _mem_common().nested_too_deep(data):
        # Past the depth bound mem_common.read_state() and the guard refuse, on
        # every Python: the same latch must not read as present here.
        return {"state": "unreadable", "certifies": None}
    latch_run = data.get("run_id")
    out: dict = {
        "state": "present",
        "claude_mem": data.get("claude_mem"),
        "recall": data.get("recall"),
        "run_id": latch_run,
        "certifies": None,
    }
    if run_id is not None:
        out["owned_by_this_run"] = latch_run == run_id
    view = _latch_view(data)
    out["latch_version"] = view["latch_version"]
    out["store_ok"] = view["store_ok"]
    return out


def _marker_line(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8").strip() or None
    except (OSError, UnicodeDecodeError):
        return None


def _tests_ran_baseline(path: Path) -> str | None:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    match = re.search(r"^baseline=(.*)$", text, re.MULTILINE)
    return match.group(1).strip() if match else None


def _commits_past(project_root: Path, baseline_sha: str) -> int | None:
    code, out = _git(["rev-list", "--count", f"{baseline_sha}..HEAD"], project_root)
    if code != 0:
        return None
    try:
        return int(out.strip())
    except ValueError:
        return None


def _story_gate_artifacts_present(trace_output: Path, story: str) -> bool | None:
    """Does a trace/gate-decision artifact resolve for this story? None = unknown.

    Resolution identity is imported from gate_eval rather than re-implemented,
    so the manifest and the gate cannot disagree about what names a story:
    a story-named artifact matches by gate_eval's own stem rule, and in a
    directory gate_eval would treat as NOT per-story-named (TEA's untouched
    generic output), the generic artifacts count as this story's, exactly as
    gate_eval's documented unscoped fallback reads them. An unreadable or
    nonexistent directory returns None: unverifiable is never verified-absent.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import gate_eval  # noqa: PLC0415  (sibling script, path set above)

    if not trace_output.is_dir():
        return None
    generic_stems = {"-".join(prefix) for prefix in gate_eval._ARTIFACT_PREFIXES}
    saw_generic = False
    for path in trace_output.iterdir():
        if not path.is_file():
            continue
        stem = path.stem
        if stem.startswith(("trace-", "gate-decision-")) and gate_eval._stem_matches_story(
            stem, story
        ):
            return True
        if stem in generic_stems:
            saw_generic = True
    if saw_generic and not gate_eval._is_per_story_named(trace_output):
        return True
    return False


# A legitimate re-gate marker is two short lines.
_REGATE_MAX_BYTES = 4 * 1024
# A commit id as git prints one, never a ref name: `sha=HEAD` must not match.
_COMMIT_ID = re.compile(r"[0-9a-f]{7,64}")


def _regate_of(project_root: Path, impl_artifacts: Path, story: str) -> dict | None:
    """The story's `.regate-<story>` marker, which /ucg-resolve writes when it
    closes an `operator-evidence-owed` escalation (skills/ucg-resolve/SKILL.md).

    It holds `sha=<the assessed commit>` and `decision=<the closed id>`. None
    when absent. Otherwise `state` is:
      - `fresh`: `sha=` resolves to HEAD, the commit the operator's records were
        made at, so the story owes a re-gate of that commit and nothing else.
      - `stale`: anything else. A later commit makes the records stale
        (references/gate.md), and a marker that cannot be read, or names no
        commit id, says nothing about HEAD: the route is then what it would be
        without the marker.
    """
    path = impl_artifacts / f".regate-{story}"
    try:
        raw = _mem_common().read_regular_file(path, limit=_REGATE_MAX_BYTES + 1)
    except FileNotFoundError:
        if not path.is_symlink():
            return None
        raw = None  # a dangling link under the marker's name
    except OSError:
        raw = None
    out: dict = {"path": str(path), "state": "stale", "sha": None, "decision": None}
    text = None
    if raw is not None and len(raw) <= _REGATE_MAX_BYTES:
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = None
    if text is None:
        return out
    for key in ("sha", "decision"):
        match = re.search(r"^%s=(.*)$" % key, text, re.MULTILINE)
        if match and match.group(1).strip():
            out[key] = match.group(1).strip()
    sha = (out["sha"] or "").lower()
    if not _COMMIT_ID.fullmatch(sha):
        return out
    code, named = _git(["rev-parse", "--verify", "-q", sha + "^{commit}"], project_root)
    head_code, head = _git(["rev-parse", "--verify", "-q", "HEAD"], project_root)
    if code == 0 and head_code == 0 and named and named == head:
        out["state"] = "fresh"
    return out


def _assert_story(
    project_root: Path,
    impl_artifacts: Path,
    story: str,
    trace_output: Path | None,
) -> dict:
    """Classify the resume story by artifacts, never by prose.

    Routes mirror the artifact-derived cases of references/execute.md's resume
    rule. Its fifth case (a gate stopped between automate and trace) is read
    from the story's .decision-log.md, which this script never reads, so it is
    the conductor's call: such a story is reported here as gate-owed or
    mid-story, and execute.md takes the fifth case instead of either.
      - `decision-pending`: the story's escalation-<story>.json is open (see
        _escalation_of); it outranks the three below, because driving or
        gating the story would act on a decision nobody closed.
      - `story-boundary`: no baseline marker — the normal `--max-stories` case;
        step 0 writes the baseline fresh.
      - `gate-owed`: committed, green and un-gated (commits past the baseline,
        a tests-ran marker still matching it, and NO per-story gate artifact) —
        enter at step 5. This route REQUIRES --trace-output: with no artifact
        evidence the discriminator cannot hold in full, and skipping steps 1-4
        on a guess is the fail-open this mode must not introduce. A baselined
        story whose `.regate-<story>` is `fresh` (see _regate_of) takes it
        too, with or without --trace-output, since the marker and HEAD are its
        evidence: /ucg-resolve closed its `operator-evidence-owed` escalation, its
        FAIL gate's artifacts are on disk, and it owes a re-gate of HEAD, never
        a re-drive that could commit past the operator's records.
      - `mid-story`: everything else — re-read the baseline, run the ordinary
        loop from step 0.
    """
    baseline_path = impl_artifacts / f".baseline-{story}"
    marker_path = impl_artifacts / f".tests-ran-{story}"
    baseline = _marker_line(baseline_path)
    marker_baseline = _tests_ran_baseline(marker_path)
    out: dict = {
        "id": story,
        "baseline": "present" if baseline else "absent",
        "tests_ran": "present" if marker_path.is_file() else "absent",
        "tests_ran_fresh": bool(baseline) and marker_baseline == baseline,
    }
    commits = _commits_past(project_root, baseline) if baseline else None
    out["commits_past_baseline"] = commits
    if trace_output is not None and baseline:
        gated = _story_gate_artifacts_present(trace_output, story)
        if gated is None:
            out["gate_artifacts"] = "unknown"
        else:
            out["gate_artifacts"] = "present" if gated else "absent"
    else:
        out["gate_artifacts"] = "unknown"
    escalation = _escalation_of(impl_artifacts, story, project_root)
    out["escalation"] = escalation
    regate = _regate_of(project_root, impl_artifacts, story)
    out["regate"] = regate
    if escalation is not None and escalation["state"] == "open":
        out["route"] = "decision-pending"
    elif baseline and regate is not None and regate["state"] == "fresh":
        out["route"] = "gate-owed"
    elif not baseline:
        out["route"] = "story-boundary"
    elif (
        out["gate_artifacts"] == "absent"
        and out["tests_ran_fresh"]
        and (commits or 0) > 0
    ):
        out["route"] = "gate-owed"
    else:
        out["route"] = "mid-story"
    return out


# The checks of --assert-armed whose `ok` decides `armed`, by their names in `checks`: one that is not `ok` is a RED.
_ARMING_CHECKS = (
    "branch",
    "hooks",
    "hook_env",
    "skills",
    "cc_version",
    "pin",
    "damaged_pin",
    "run_record",
    "hook_silencers",
    "session_mods",
    _TIP_RECORD_CHECK,
    _TIPS_CHECK,
)


def _reds(checks: dict) -> list[dict]:
    """Each RED among the manifest's `checks`, with its inputs: what its check read. The check of the branch tips gives one
    for each open incident, whose inputs are that incident, and one for the whole check where it fails and something
    could not be told, by the code host or at all."""
    reds = []
    for name in _ARMING_CHECKS:
        check = checks[name]
        if check["ok"]:
            continue
        each = [check] if name != _TIPS_CHECK else [*check["found"], *([check] if check[_UNREAD] or check[_CODE_HOST] else [])]
        reds += [{"check": name, "inputs": inputs} for inputs in each]
    return reds


def build_assert_armed(
    *,
    project_root: Path,
    impl_artifacts: Path,
    epic_branch_prefix: str,
    protected: tuple[str, ...],
    story: str | None,
    run_id: str | None,
    trace_output: Path | None,
    call: _Call | None = None,
) -> dict:
    branch = _assert_branch(project_root, epic_branch_prefix, protected)
    place = _place(project_root)
    hooks = _assert_hooks(project_root, place)
    hook_env = _assert_hook_env(project_root, asked=place == _Place(None))
    skills = _assert_story_skills(project_root)
    cc_version = _assert_cc_version()
    pin, damage = _assert_pin(project_root, place), _assert_state(project_root, place)
    run_record = _assert_run_record(project_root, call)
    silencers, mods = _assert_hook_silencers(project_root), _assert_session_mods(call)
    read = _tip_read(place)
    record, tips = _assert_tip_record(place, read), _assert_branch_tips(project_root, place, branch, read)
    checks: dict = {
        "branch": branch,
        "hooks": hooks,
        "hook_env": hook_env,
        "skills": skills,
        "cc_version": cc_version,
        "pin": pin,
        "damaged_pin": damage,
        "run_record": run_record,
        "hook_silencers": silencers,
        "session_mods": mods,
        _TIP_RECORD_CHECK: record,
        _TIPS_CHECK: tips,
        # Listed, never a reason to fail: the pin leaves this one list out,
        # since Claude Code writes an approval there in the middle of a story.
        "saved_approvals": _assert_saved_approvals(project_root, place),
        "latch": _read_latch(impl_artifacts, run_id),
        # Reported, never a reason to fail: a resumed session has no step-1
        # report, and execute.md's ignored-tree rule keys on this fact.
        "impl_artifacts_tracked": _impl_artifacts_tracked(project_root, impl_artifacts),
    }
    if story:
        checks["story"] = _assert_story(project_root, impl_artifacts, story, trace_output)
    # The reasons that are the operator's to fix come first: the sweep
    # escalates them before it fixes any other, and a conductor reads the
    # first reason first.
    reasons: list[str] = []
    if not skills["ok"]:
        reasons.append(
            "%s On a resume, installing them is the operator's call. %s"
            % (_story_skills_detail(project_root, skills["missing"]), _ESCALATE_FIRST)
        )
    if not cc_version["ok"]:
        reasons.append(_cc_version_reason(cc_version))
    reasons += _pin_reasons(project_root, place, pin, damage["state"] == pin_common.BROKEN)
    reasons += _state_reasons(project_root, place, damage, pin)
    reasons += _run_record_reasons(call, run_record)
    reasons += _silencer_reasons(silencers)
    reasons += _mods_reasons(mods)
    reasons += _tip_record_reasons(place, read, record)
    reasons += _tips_reasons(place, tips)
    if place.untold is not None:
        reasons.append(
            "the form of UCG's hook commands cannot be told, so they read as not armed: the form to read them in is another "
            f"on a pinned repository, and the reason on the pin says why that cannot be told. {_ESCALATE_FIRST}"
        )
    elif place.common_dir is not None and hooks["command_problems"]:
        reasons.append(_form_reason(hooks["command_problems"]))
    guards = _settings_files_reason(project_root)
    if guards is not None:
        reasons.append(guards)
    if not branch["ok"]:
        reasons.append(
            "branch %r is not an epic branch under prefix %r (or is protected)"
            % (branch["current"], epic_branch_prefix)
        )
    if not hooks["ok"]:
        if not hooks["settings_readable"]:
            reasons.append("settings.local.json is missing or unreadable; hooks NOT armed")
        if not hooks["guard_present"]:
            reasons.append("PreToolUse guard (guard_pretooluse.py) not armed")
        if not hooks["budget_present"]:
            reasons.append("Stop budget hook (budget_stop.py) not armed")
        if hooks["guard_present"] and not hooks["matcher_all_tools"]:
            reasons.append(
                "PreToolUse matcher is not the all-tools form; the recall "
                "invariant enforces nothing (preflight.md step 5)"
            )
        if hooks["guard_present"] and not hooks["guard_on_failure_block"]:
            reasons.append(_on_failure_reason(hooks["guard_on_failure"]))
        if hooks["command_problems"] and place.common_dir is None:
            reasons.append(_command_reason(hooks["command_problems"]))
    if not hook_env["ok"]:
        reasons.append(
            "hook env not fully injected; enforcing hardcoded fallbacks for: %s"
            % ", ".join(hook_env["missing"])
        )
    return {"armed": not _reds(checks), "checks": checks, "reasons": reasons}


# The blockers a segment launch runs beside: the Epic branch to create and the tree to commit, which the run clears
# after the launch without changing a pinned input.
LAUNCH_BLOCKERS = ("git_branch", "git_clean")
# The end plan-row record's name in its segment's folder.
END_PLAN_ROWS = "plan-rows-end"
# The folder the shipped run values name for `implementation_artifacts`: an end plan-row record is read from there where
# neither the segment's record nor the launch names one.
_IMPL_ARTIFACTS = "{project-root}/_bmad-output/implementation-artifacts"
# The two launches a pin-history entry of class `launch` names by its reason, and the reason of a pin break's entry.
FIRST_LAUNCH = "first-launch"
BOUNDARY_RE_PIN = "boundary-re-pin"
PIN_BREAK = pin_common.PIN_BREAK_ENTRY
# The segment-record entry a pin break appends last, carrying the hashes of the step-log entries it consumed.
PIN_BREAK_CONSUMED = pin_common.PIN_BREAK_CLOSING
# UCG's own root, three folders above this script's: a checkout's or a plugin's root, or for the installed copy under
# `.claude/skills/`, the project's.
_UCG_ROOT = Path(__file__).resolve().parents[3]
_UCG_PACKAGE = "bmad-module-ultracode-goal"


def _json_file(path: Path):
    """The JSON value in `path`; None when it is absent, unreadable or no JSON."""
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None


def _ucg_version(project_root: Path) -> str:
    """UCG's release: the version of its root's package.json when that file is UCG's, else `_bmad/ucg/VERSION`, which
    UCG's installer writes beside the copy it installs; empty when neither gives one."""
    package = _json_file(_UCG_ROOT / "package.json")
    if isinstance(package, dict) and package.get("name") == _UCG_PACKAGE:
        return package.get("version")
    return _safe_read_text(project_root / "_bmad" / "ucg" / "VERSION").strip()


def _bmad_release(project_root: Path) -> str | None:
    """The `version` under `installation:` in BMAD's `_bmad/_config/manifest.yaml`; None when it names none."""
    inside = False
    for line in _safe_read_text(project_root / "_bmad" / "_config" / "manifest.yaml").splitlines():
        if line[:1].strip():
            inside = line.rstrip() == "installation:"
        elif inside and line.strip().partition(":")[0] == "version":
            return line.partition(":")[2].strip()
    return None


def _permissions_allow(project_root: Path) -> list[str]:
    """The entries of the `permissions.allow` lists of the local settings files as they stand (settings_layers.local_files),
    each once, the main checkout's first; a file that is absent, or whose list does not read, adds none."""
    entries: list[str] = []
    for path in settings_layers.local_files(project_root).files:
        with contextlib.suppress(OSError, record_io.RecordError):
            entries += settings_layers.allow_list(path)
    return list(dict.fromkeys(entries))


def _refuse_a_rule_no_record_can_hold(project_root: Path) -> None:
    """Refuse a segment launch where a rule of the lists _permissions_allow gives holds a lone surrogate, before anything is
    written: its launch entry repeats them."""
    for path in settings_layers.local_files(project_root).files:
        with contextlib.suppress(OSError, record_io.RecordError):
            for rule in filter(launch_steps.lone_surrogate_in, settings_layers.allow_list(path)):
                raise LaunchRefused(
                    f"UCG could not launch the segment and wrote nothing: the permissions.allow list of {path} holds the rule "
                    f"{json.dumps(rule)}, with {launch_steps.LONE_SURROGATE}, and the launch's record, which repeats that list, "
                    "can hold none. The way on: take that rule out of the file by hand, outside the session, then run preflight again."
                )


def without_userinfo(address: str) -> str:
    """`address` without its userinfo part, the user name, password or token before the host, in the URL form and in
    the scp-like form `[user@]host:path`; a local path, which holds a slash before any colon, as it is."""
    scheme, separator, rest = address.partition("://")
    if separator:
        authority, slash, path = rest.partition("/")
        return f"{scheme}://{authority.rpartition('@')[2]}{slash}{path}"
    head, colon, path = address.partition(":")
    if "/" in head:
        return address
    return head.rpartition("@")[2] + colon + path


def _address(project_root: Path, args: list[str]) -> str | None:
    """The address git prints when asked with `args`, without its userinfo part; None where it prints none, or none that is
    UTF-8, which no record can hold."""
    try:
        return without_userinfo(_git(args, project_root)[1]) or None
    except ValueError:
        return None


def _get_url(project_root: Path, name: str) -> str | None:
    """The address git gives for the remote `name` once the rewrite rules of its configuration are applied (_address), as the
    record holds it and as a story start compares it. git gives the name back for a remote that has none."""
    return _address(project_root, ["ls-remote", "--get-url", name])


def _remote(project_root: Path) -> dict:
    """The remote a launch and a pin break record (`origin`, else the first listed): its address and the value `git ls-remote
    --get-url` gives for it, each without its userinfo part; None for each where there is none."""
    _code, listed = _git(["remote"], project_root)
    names = listed.splitlines()
    name = "origin" if "origin" in names else (names[0] if names else None)
    if name is None:
        return {"remote_name": None, "remote_address": None, "remote_get_url": None}
    address = _address(project_root, ["config", "--get", f"remote.{name}.url"])
    return {"remote_name": name, "remote_address": address, "remote_get_url": _get_url(project_root, name)}


def _plan_rows(project_root: Path, impl_artifacts: Path, epic: str) -> list[dict]:
    """The story rows of the Epic `epic`, as `sprint-status.yaml` holds them, in its order; none where it is absent or does
    not read, one that is not UTF-8 among them."""
    path = _locate_sprint_status(project_root, impl_artifacts)
    try:
        rows = _parse_development_status(_safe_read_text(path)) if path is not None else {}
    except UnicodeDecodeError:
        rows = {}
    return [{"story": key, "status": value} for key, value in rows.items() if _epic_id_of(key) == epic]


def _plan_row_record(segment: str, point: str, epic: str, rows: list[dict]) -> dict:
    """A plan-row record, but for its time: the Epic's story rows at the segment's launch (`point` launch) or at its end."""
    return {"schema": 1, "entry": "plan-rows", "point": point, "epic": epic, "segment": segment, "rows": rows}


def _write_plan_rows(common_dir: Path, segment: str, name: str, point: str, epic: str, rows: list[dict]) -> None:
    """Append a plan-row record (_plan_row_record) to the log `name` in the segment's folder."""
    path = ucg_records.record_path("segment-record", common_dir, segment_id=segment, name=name)
    path.parent.mkdir(parents=True, exist_ok=True)
    record_io.append(path, dict(_plan_row_record(segment, point, epic, rows), written_at=record_io.utc_time()))


def end_plan_rows(common_dir: Path, segment: str, epic: str, project_root: Path, impl_artifacts: Path | None = None) -> dict:
    """The end plan-row record of `segment` but for its time, which launch step 2 and a boundary declaration
    (lib/boundary.py) both write: the rows of the Epic `epic` in the sprint status of the checkout that Epic's latest run was
    launched in, as its run record names it (ucg_records.epic_checkout), looked for first under the
    `implementation_artifacts` folder the segment's record holds, at its place there (_locate_sprint_status). It is read
    there alone: another checkout may hold other rows for the same Epic, so none is asked where that one is gone.

    Where no run of the Epic is on record, it is the sprint status of the checkout the segment's hooks were last armed in,
    and where that one is not recorded, or is no folder any more, the one of `project_root`. Where no folder is recorded, it
    is the one in `impl_artifacts`, or in the shipped default folder where that is None. Where it is absent, cannot be read
    or holds no row of any kind, `sprint_status_unread` names its path and says which, so that `rows` left empty never reads
    as an Epic with no stories."""
    launched_in = ucg_records.epic_checkout(common_dir, epic)
    if launched_in is not None:
        root = launch_steps.project_root_of(common_dir, segment, launched_in)
    else:
        armed = [entry.get(launch_steps.ARMED_CHECKOUT_KEY) for entry in pin_common.segment_entries(common_dir, segment) or ()]
        checkout = [folder for folder in armed if isinstance(folder, str)][-1:]
        root = Path(checkout[0]) if checkout and os.path.isdir(checkout[0]) else project_root
    folder = launch_steps.recorded_workflow_values(common_dir, segment, launched_in).get("implementation_artifacts")
    if isinstance(folder, str) and folder.strip():
        impl_artifacts = _resolve(folder, root)
    elif impl_artifacts is None:
        impl_artifacts = _resolve(_IMPL_ARTIFACTS, root)
    path, unread = _locate_sprint_status(root, impl_artifacts), None
    if path is None:
        path = impl_artifacts / "sprint-status.yaml"
        unread = "it is no regular file" if os.path.exists(path) else "it is absent"
    else:
        try:
            if not _parse_development_status(path.read_text(encoding="utf-8")):
                unread = "it holds no row under development_status"
        except OSError as error:
            unread = f"it cannot be read: {error.strerror}"
        except UnicodeDecodeError:
            unread = "it is no UTF-8 text"
    record = _plan_row_record(segment, "end", epic, [] if unread else _plan_rows(root, impl_artifacts, epic))
    return record if unread is None else {**record, "sprint_status_unread": {"path": str(path), "reason": unread}}


def _end_record_stands(common_dir: Path, segment: str) -> bool:
    """Whether `segment` has an end plan-row record launch step 2 leaves as it is: one with no mark of a declaration, which
    a launch wrote; one of a declaration that a step-log entry names (launch_steps.attested), where one a declaration cut
    off left counts for nothing; and one that does not read, or is no regular file."""
    log = ucg_records.record_path("segment-record", common_dir, segment_id=segment, name=END_PLAN_ROWS)
    try:
        launch_steps.refuse_special_file(log)
        held = launch_steps.read_log(log, 1)
        return any(boundary.WRITTEN_BY not in entry for entry in held) or bool(launch_steps.attested(common_dir, log, held))
    except (OSError, record_io.RecordError):
        return True


def _write_missing_end_record(project_root: Path, common_dir: Path, previous: str, impl_artifacts: Path, epic: str) -> None:
    """Launch step 2: the end plan-row record (end_plan_rows) of `previous`, the latest segment before the new one, half-made
    or not, where none stands (_end_record_stands), with the rows of the Epic its launch record names (the current Epic
    when that record cannot be read, or names none)."""
    if _end_record_stands(common_dir, previous):
        return
    path = ucg_records.record_path("segment-record", common_dir, segment_id=previous, name=pin_common.LAUNCH_PLAN_ROWS)
    try:
        launched = launch_steps.read_log(path, 1)
    except (OSError, record_io.RecordError) as error:
        print(f"UCG could not read {path} ({error}); the launch reads it as holding no entry", file=sys.stderr)
        launched = []
    named = launched[-1].get("epic") if launched else None
    epic = named if isinstance(named, str) and named else epic
    record = end_plan_rows(common_dir, previous, epic, project_root, impl_artifacts)
    log = ucg_records.record_path("segment-record", common_dir, segment_id=previous, name=END_PLAN_ROWS)
    record_io.append(log, dict(record, written_at=record_io.utc_time()))


def segment_open(segment: str, epic_branch: str, protected, refs: dict[str, _TipRef], tips: dict) -> dict:
    """The segment-open entry of the tip record of `segment`, as its launch writes it and a tip ruling that writes the record
    anew: the commits of `tips`, by the keys of `refs`, of the Epic branch and of every branch of `protected`, and, by the
    full name of the ref, those of the remote's copies among `refs`."""
    return {
        "schema": ucg_records.TIP_SCHEMA,
        "entry": ucg_records.SEGMENT_OPEN_ENTRY,
        "segment": segment,
        "opened_at": record_io.utc_time(),
        "epic_branch": {"name": epic_branch, "tip": tips[epic_branch]},
        "protected_branches": {name: tips[name] for name in protected},
        "remote_tracking": {key: tips[key] for key, ref in refs.items() if ref.remote is not None},
    }


def _write_segment_open(project_root: Path, common_dir: Path, segment: str, epic_branch: str, protected: tuple, remote: str | None) -> None:
    """Launch step 8: the tip record's segment-open entry, with the commits the Epic branch and every protected branch
    stand at, and, by the full name of the ref, those of the copy of each that the last fetch of `remote`, the remote the
    launch records, left here: none where there is no remote. A ref that does not exist is written with none."""
    path = ucg_records.record_path("tip-record", common_dir, segment_id=segment)
    path.parent.mkdir(parents=True, exist_ok=True)
    refs = _tip_refs(epic_branch, protected, remote)
    tips = _read_tips(project_root, refs) or dict.fromkeys(refs)
    record_io.append(path, segment_open(segment, epic_branch, protected, refs, tips))


def _program_valued_git_keys(project_root: Path) -> list[str] | None:
    """The keys of the repository's own git configuration whose value is a program (GIT_PROGRAM_KEYS), each once, as
    git prints them, with a byte that is no UTF-8 escaped; None where git cannot read that configuration."""
    # Ended by a NUL each, and read as bytes: a key's middle part may hold any character a text's lines end at but a line
    # feed.
    asked = ["git", "config", "--local", "--name-only", "--list", "-z"]
    try:
        done = git_call(asked, cwd=str(project_root), write=False, timeout=_GIT_SECONDS)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if done.returncode != 0:
        return None
    # git prints the section and the name of a key in lower case, as the patterns hold them.
    keys = set(done.stdout.decode("utf-8", "backslashreplace").split("\0"))
    return sorted(key for key in keys if any(fnmatch.fnmatchcase(key, pattern) for pattern in GIT_PROGRAM_KEYS))


def story_outcome(project_root: Path, common_dir: Path, segment: str, run: dict, story: str) -> dict:
    """The outcome of `story`, as an entry of the tip record holds it: the verdict gate_eval.py gives now on the story's
    gate files, with its reasons, under the gate profile of the run record `run`. The files are the story's gate
    decision in the trace output folder, the marker of its sweep, `.tests-ran-<story>`, in the implementation-artifacts
    folder and, in production, its `nfr-assessment-<story>.md` and `test-review-<story>.md` in TEA's test-artifacts
    folder. Each folder is the one the record of the segment `segment` holds, at its place in the checkout the run record
    names (launch_steps.recorded_workflow_values), there or not, and as recorded where that names none; `project_root`,
    the project in that checkout, is what a folder named from the project root and a relative one are resolved against.
    A marker that is missing or names no scope counts as in the gate's own call.

    The outcome is `unreadable`, its reasons saying why, where there is no such verdict: a gate profile UCG does not
    know, a folder the segment record does not hold, an assessment that is not there, or a gate decision that is
    missing, that gate_eval.py cannot read or whose status it does not know. That the gate's own call was one of a
    partial cycle is not read again: it leaves nothing on disk. One that passed holds the number of the story's
    gate-start entries on record too (ucg_records.passed_outcome)."""

    def told(outcome: str, reasons: list[str]) -> dict:
        return {"story": story, "outcome": outcome, "reasons": reasons}

    profile = run.get("gate_profile")
    if profile not in PROFILES:
        return told(ucg_records.UNREADABLE, [f"the run record holds no gate profile UCG knows: {profile!r}"])
    values = launch_steps.recorded_workflow_values(common_dir, segment, run.get("checkout"))
    needed = ("trace_output_dir", "implementation_artifacts", *(("test_artifacts",) if profile == "production" else ()))
    missing = [name for name in needed if not isinstance(values.get(name), str) or not values[name]]
    if missing:
        return told(ucg_records.UNREADABLE, [f"the segment record holds no folder under {name}" for name in missing])
    signals = []
    if profile == "production":
        folder = _resolve(values["test_artifacts"], project_root)
        signals = [folder / f"nfr-assessment-{story}.md", folder / f"test-review-{story}.md"]
        absent = [path for path in signals if not path.is_file()]
        if absent:
            return told(ucg_records.UNREADABLE, [f"no file at {path}" for path in absent])
    import gate_eval  # noqa: PLC0415  (sibling script, in the scripts folder set above)

    nfr, review = signals or (None, None)
    trace = _resolve(values["trace_output_dir"], project_root)
    swept = _resolve(values["implementation_artifacts"], project_root) / f".tests-ran-{story}"
    asked = argparse.Namespace(trace_output=trace, profile=profile, story=story, nfr=nfr, test_review=review, tests_ran=swept)
    try:
        found = gate_eval.evaluate(asked)
    except Exception as error:  # noqa: BLE001  (whatever a gate file holds, the story start goes on)
        return told(ucg_records.UNREADABLE, [f"gate_eval.py could not read the gate files: {type(error).__name__}: {error}"])
    gated = found["verdict"] in ucg_records.GATED_OUTCOMES
    outcome = told(found["verdict"] if gated else ucg_records.UNREADABLE, found["reasons"])
    return ucg_records.passed_outcome(common_dir, story, outcome) if outcome["outcome"] in ucg_records.PASSED_OUTCOMES else outcome


class _Started(NamedTuple):
    """What a story start found and prints: what it found of its story's count of failed rounds, None where a record
    the count reads does not read; whether it stops; the one line it prints on stderr and in the manifest's `reasons`
    where it stops, or stands at the limit with its escalation sidecar open, None where it does neither; and the one it
    prints on stderr alone where it is the first in a tip record a tip ruling wrote anew, None where it is not."""

    rounds: ucg_records.FailedRounds | None
    stopped: bool
    line: str | None
    anew: str | None = None


# The route a start the limit on failed rounds stops takes, in the manifest it prints: the escalation kind of
# lib/vocab.py's ESCALATION_KINDS whose last word is that stop's reason.
[_LIMIT_ROUTE] = [kind for kind in ESCALATION_KINDS if kind.rsplit("-", 1)[-1] == ucg_records.LIMIT_STOP]


def _stop_of(rounds: ucg_records.FailedRounds, limit: int, route: str) -> str | None:
    """The reason a start that found `rounds` of its story's count of failed rounds stops for, under the limit `limit`
    and on the route `route`; None where it stops for none. An open escalation sidecar (DECISION_PENDING) outranks every
    stop. Then, fail-closed, a gate-start record that shrank and a gate round with no gate cycle behind it, neither of
    which counts; then the limit, which the count after the start reaches or passes, a plain start's and a repeat's too."""
    if route == ucg_records.DECISION_PENDING:
        return None
    if rounds.shrank:
        return ucg_records.SHRUNK_STOP
    if rounds.no_gate_cycle:
        return ucg_records.NO_GATE_CYCLE_STOP
    if rounds.count >= limit:
        return ucg_records.LIMIT_STOP
    return None


# The restore of a record a stop names, which only the operator can make.
_RESTORE = f"put it back as it was, from where you keep a copy of it (UCG keeps none), {_CALL_AGAIN}"


def _stop_line(
    story: str, stop: dict, rounds: ucg_records.FailedRounds | None, sha: str | None, unread: ucg_records.UnreadRecord | None = None
) -> str:
    """The line a start of `story` that stops prints: `stop`, what its entry holds under FAILED_ROUND_STOP; `rounds`,
    what it found of the count, None where a record did not read; `sha`, the sha256 of its story-start entry, None where
    it appended none; and `unread`, the refusal of a record that did not read. The way out of a fault in one line of
    that record comes first and its restore second; that of a read the system refused is the only one, as a restore
    clears no such refusal; any other record a stop names has its restore."""
    reason, limit, record = stop["reason"], stop["limit"], stop["record"]
    head = f"UltraCode-Goal: the story {story} stops"
    recorded = "no story-start entry is recorded, as that record is the one it would go to" if sha is None else f"its story-start entry has the sha256 {sha}"
    if reason == ucg_records.LIMIT_STOP:
        return (
            f"{head} at failed round {rounds.count} of {ucg_records.LIMIT_KEY} = {limit}; {recorded}. Ways out: grant it "
            "more rounds in /ucg-resolve, or take one of the choices an escalation already has."
        )
    if reason == ucg_records.NO_GATE_CYCLE_STOP:
        return (
            f"{head}: it names the gate loop, and no gate cycle of the story is recorded after its latest counted fix "
            f"round (none at all where it has none), while the call is no repeat of that round's own; {recorded}. Ways "
            "out: open a gate cycle through gate_worktree.py add, then make the same call again; make a plain start, "
            "with no --fix-round, when no fix round is being opened; or close the stop in /ucg-resolve, then make a "
            "plain start to resume."
        )
    if reason == ucg_records.SHRUNK_STOP and os.path.lexists(record):
        said = (
            f"the gate-start record {record} holds fewer gate-start entries of the story ({rounds.gate_starts}) than an "
            f"earlier start of it found there ({rounds.most_gate_starts})"
        )
    elif reason == ucg_records.SHRUNK_STOP:
        said = f"the gate-start record {record} is gone, though an earlier start of the story found gate-start entries of it there ({rounds.most_gate_starts})"
    else:
        said = f"a record its count of failed rounds reads does not read ({unread.fault})"
    restore = f"restore {record}: {_RESTORE}"
    if unread is None or unread.way_out is None:
        ways = f"Way out: {restore}"
    elif unread.way_out == ucg_records.READABLE_WAY_OUT:
        ways = f"Way out: {unread.way_out}, {_CALL_AGAIN}"
    else:
        ways = f"Ways out: {unread.way_out}; or {restore}"
    return f"{head}: {said}; {recorded}. {ways}."


# The options of the launch that opens a run in place of a closed one, each with the field of the run record it repeats.
_LAUNCH_OPTIONS = (("--epic", "epic"), ("--profile", "gate_profile"), ("--mode", "mode"))


def _tip_record_here(common_dir: Path, segment: str) -> launch_steps.TipRecord:
    """The tip record of `segment` a story start reads and writes to, past a check that found it there. Raises where it is
    lost by now, so that no start begins one afresh."""
    record = launch_steps.tip_record(common_dir, segment)
    if record.lost is not None:
        raise record_io.RecordError(f"the tip record of the segment, {record.path}, is lost: {record.lost}")
    return record


def _anew_line(segment: str, opened: dict) -> str:
    """The line the first start in the tip record of `segment` prints where a tip ruling wrote that record, `opened` its
    first entry."""
    return (
        f"UltraCode-Goal: a tip ruling wrote the tip record of the segment {segment} anew at {opened.get('opened_at')}, the one "
        "before it being lost: the story starts of the lost record count nothing."
    )


def _closed_run_line(call: _Call, story: str) -> str | None:
    """The line a start of `story` prints where another session's launch closed the run of this session as one whose process
    was gone or could not be told (ucg_records.SESSION_GONE); None where none did, and where the run-history chain does not
    read, which the check of the run record tells. A start opens no run again: the run stays ended in the chain, and beside
    a run read as ended a launch of another Epic goes through."""
    run = ucg_records.run_of(call.common_dir, {"session_id": call.handoff.session_id}, call.claude)
    chain = ucg_records._run_log("run-history", call.common_dir) or []
    ends = [entry for entry in chain if entry.get("entry") == ucg_records.RUN_END_ENTRY and entry.get("reason") == ucg_records.SESSION_GONE]
    if run is None or run["run_id"] not in [entry.get("run_id") for entry in ends]:
        return None
    launch = start_check.printed_command(str(Path(__file__).with_name("run_launch.py")), "run_launch.py")
    options = " ".join(f"{option} {start_check.quoted(str(run.get(name)))}" for option, name in _LAUNCH_OPTIONS)
    return (
        f"UltraCode-Goal: the run {run['run_id']} of this session was closed by a later launch, which found its process gone or "
        f"could not tell whether it runs, so the story {story} is not started in it, and no start is recorded. The way out: launch "
        f"the run again in this session, `{launch} {options}`, then make the same call again: its stories go on in the new run."
    )


def _record_story_start(project_root: Path, call: _Call, story: str, checks: dict, fix_round: str | None) -> _Started:
    """Append the story-start entry of `story` to the current segment's tip record, from this call, the manifest's
    `checks` and `fix_round`, the loop --fix-round names (the module docstring says what it holds and when the start
    stops), and return what the start found and prints. Where another session's launch closed the run of this session, the
    start stops and nothing is appended (_closed_run_line). Where the check of the tip record found it lost, that RED is all
    there is to say, and nothing is appended. That record is read first, once for all the start takes from it: where a
    newer UCG release wrote an entry of it, or a story-start entry of the story there holds a count this release does not
    read, the start stops and nothing is appended. Raises, with nothing appended, where the record is lost since the check
    read it, up to the append; where a record the start reads, or the entry itself, cannot be read or written otherwise;
    and where a record the count reads does not read and the story's escalation sidecar is open."""
    common_dir = call.common_dir
    segment, pin = pin_common.current_segment(common_dir), pin_common.read_pin(common_dir)
    if segment is None:
        raise record_io.RecordError(
            f"no segment record under {ucg_records.state_root(common_dir)} can be read: run preflight_check.py with the "
            "run's own options, whose segment launch writes one"
        )
    run_closed = _closed_run_line(call, story)
    if run_closed is not None:
        return _Started(None, False, run_closed)
    if not checks[_TIP_RECORD_CHECK]["ok"]:
        return _Started(None, False, None)
    route, limit = checks["story"]["route"], ucg_records.recorded_limit(common_dir, segment).value

    def unread_stop(unread: ucg_records.UnreadRecord) -> dict:
        if route == ucg_records.DECISION_PENDING:
            raise unread
        return {"reason": ucg_records.UNREADABLE_STOP, "limit": limit, "record": str(unread.path)}

    try:
        path, held, opened, *_told = _tip_record_here(common_dir, segment)
    except ucg_records.UnreadRecord as unread:
        return _Started(None, True, _stop_line(story, unread_stop(unread), None, None, unread))
    run = ucg_records.run_of(common_dir, {"session_id": call.handoff.session_id}, call.claude)
    # The tips the check judged, and no second reading: a move between the two would be recorded as one that was judged.
    epic_branch, tips = _own_tips(held, checks["branch"], checks[_TIPS_CHECK])
    try:
        rounds = ucg_records.failed_rounds(
            common_dir, segment, story, fix_round=fix_round, route=route, epic_tip=tips.get(epic_branch), tip_record=held
        )
    except ucg_records.UnreadRecord as error:
        stop, unread = unread_stop(error), error
        if unread.path == path:
            return _Started(None, True, _stop_line(story, stop, None, None, unread))
        # The start stopped before it could count: it reads no other tip record, and records no outcome, which a later
        # start records.
        rounds, outcome = None, None
    else:
        before = None if run is None else ucg_records.previous_story(ucg_records.run_entries(common_dir, run), story)
        outcome = None if before is None else story_outcome(project_root, common_dir, segment, run, before)
        reason = _stop_of(rounds, limit, route)
        shrunk = str(ucg_records.record_path("gate-worktrees", common_dir)) if reason == ucg_records.SHRUNK_STOP else None
        stop, unread = (None if reason is None else {"reason": reason, "limit": limit, "record": shrunk}), None
    entry = {
        "schema": ucg_records.TIP_SCHEMA,
        "entry": ucg_records.STORY_START_ENTRY,
        "segment": segment,
        "run_id": None if run is None else run["run_id"],
        "story": story,
        "pid": None if call.claude is None else call.claude.pid,
        "start_time": None if call.claude is None else call.claude.start_time,
        "written_at": record_io.utc_time(),
        pin_common.PIN_DIGEST_KEY: None if pin is None else pin.get(pin_common.PIN_DIGEST_KEY),
        "tips": tips,
        "reds": _reds(checks),
        ucg_records.PROGRAM_KEYS: _program_valued_git_keys(project_root),
        "interpreter": {"real_path": os.path.realpath(sys.executable), "version": platform.python_version()},
        ucg_records.STORY_OUTCOME: outcome,
        ucg_records.FAILED_ROUNDS: None if rounds is None else rounds.recorded(),
        ucg_records.FAILED_ROUNDS_CARRIED: None if rounds is None else rounds.carried(),
        ucg_records.FAILED_ROUND_STOP: stop,
    }
    _tip_record_here(common_dir, segment)
    record_io.append(path, entry)
    if stop is not None:
        line = _stop_line(story, stop, rounds, pin_common.entry_hash(entry), unread)
    else:
        line = _pending_line(story, rounds, limit) if route == ucg_records.DECISION_PENDING and rounds.count >= limit else None
    first = launch_steps.TIP_RULING_KEY in (opened or {}) and all(one.get("entry") != ucg_records.STORY_START_ENTRY for one in held)
    return _Started(rounds, stop is not None, line, _anew_line(segment, opened) if first else None)


def _pending_line(story: str, rounds: ucg_records.FailedRounds, limit: int) -> str:
    """The line a start of `story` prints whose escalation sidecar is open while the count after it, in `rounds`, stands
    at or above the limit `limit`: it records no stop, and exits 1."""
    return (
        f"UltraCode-Goal: the story {story} stands at failed round {rounds.count} of {ucg_records.LIMIT_KEY} = {limit}, and "
        "its escalation sidecar is open: that open escalation is the decision to make."
    )


def _grant_line(story: str, grant: ucg_records.Grant) -> str:
    """The line a start prints on stderr for `grant`, a grant entry of the step log it found as a new reset of the count
    of failed rounds of `story`."""
    entry = grant.entry
    said = (
        f"UltraCode-Goal: the story {story} counts its failed rounds from 0 again after the {entry.get('entry')} entry of "
        f"the step log written at {entry.get('written_at')} in the session {entry.get('session_id')}; "
    )
    if not grant.named:
        sha = entry.get(ucg_records.GRANT_STOP_KEY)
        return said + f"no story-start entry of the story has the sha256 it names ({sha}), so the fix-round loop that entry recorded is not known."
    if grant.loop is None:
        return said + "the story-start entry it names recorded no fix-round loop."
    return said + f"the story-start entry it names recorded the fix-round loop {grant.loop}."


def new_segment_id(previous: str | None) -> str:
    """The id of a segment starting now, a second after `previous` when now is not later than it."""
    segment = ids.segment_id()
    if previous is not None and segment <= previous:
        stamp = datetime.strptime(previous[len(ids.SEGMENT_PREFIX) :], ids.STAMP_FORMAT).replace(tzinfo=timezone.utc)
        segment = ids.segment_id(stamp + timedelta(seconds=1))
    return segment


def _followed(segment: str) -> bool:
    """Whether the segment id `segment` reads as a time a second later than which a segment id can still name."""
    try:
        new_segment_id(segment)
    except (ValueError, OverflowError):
        return False
    return True


def _segment_record(common_dir: Path, segment: str) -> list[dict]:
    path = ucg_records.record_path("segment-record", common_dir, segment_id=segment, name=pin_common.SEGMENT_RECORD)
    return launch_steps.read_log(path, pin_common.SEGMENT_SCHEMA)


def _refuse_a_value(values: dict | None, source: str) -> None:
    """Refuse the run values `values` (None for none), read from `source`, where one of them may not be recorded or armed
    with (launch_steps.refused_value), before anything is written and whether or not a launch is due."""
    found = launch_steps.refused_value(values or {}, source)
    if found is not None:
        raise LaunchRefused(f"UCG refuses the run values and wrote nothing: {found}, then run preflight again.")


def _launch_options(
    epic: str, impl_artifacts: Path, prefix: str, workflow_values: dict | None, project_root: Path, source: str
) -> argparse.Namespace:
    """The options of a segment launch for the Epic `epic`, the run values `workflow_values` (None for none), read from
    `source`, each folder of them (ucg_records.FOLDER_VALUES) resolved against `project_root` as a run's end reads it
    (launch_steps.resolved_path): the guard and the Stop hook take a folder from the segment record as an absolute path
    alone. A folder left empty, and a value of another kind, stays as it is. Raises LaunchRefused for a value that may not
    be recorded (_refuse_a_value). The Epic branch's prefix: the one the workflow values carry, else `prefix`
    (--epic-branch-prefix). The protected branches the launch records the tips of: the ones the guard protects, which it
    reads from the new segment's record, where these workflow values are the only ones; --protected-branch, which only the
    report's check reads, never."""
    _refuse_a_value(workflow_values, source)
    values = workflow_values or {}
    folders = {name: values.get(name) for name in ucg_records.FOLDER_VALUES}
    given = {name: folder for name, folder in folders.items() if isinstance(folder, str) and folder.strip()}
    if given:
        workflow_values = {**values, **{name: str(launch_steps.resolved_path(folder, project_root)) for name, folder in given.items()}}
    return argparse.Namespace(
        epic=epic,
        impl_artifacts=impl_artifacts,
        epic_branch_prefix=prefix,
        protected=tuple(pin_common.recorded_protected_branches(values)),
        epic_branch=f"{values.get('epic_branch_prefix', prefix)}{epic}",
        workflow_values=workflow_values,
    )


# The key of the line a report prints beside the limit on failed rounds where no value could be taken for it.
LIMIT_FALLBACK = f"{ucg_records.LIMIT_KEY}_fallback"


def _limit_shown(limit: ucg_records.Limit, source: str) -> dict:
    """What a report prints of the limit on failed rounds `limit`, read from `source`: the limit under LIMIT_KEY and,
    where no value could be taken there, the line that says what stood there, under LIMIT_FALLBACK: the line is printed
    in the report's JSON, never on stderr."""
    shown: dict = {ucg_records.LIMIT_KEY: limit.value}
    if limit.found is not None:
        shown[LIMIT_FALLBACK] = (
            f"UltraCode-Goal: {limit.found} in {source}, so {ucg_records.LIMIT_KEY} reads as {ucg_records.DEFAULT_LIMIT}, its "
            "default: it takes a whole number from 1 up."
        )
    return shown


def _recorded_limit_shown(project_root: Path) -> dict:
    """What a preflight that launches no segment prints of the limit on failed rounds: the one the current segment's
    launch recorded (ucg_records.recorded_limit), whatever its --workflow-values holds, with the line where it reads as
    the default; nothing where the repository has no segment, or its state root cannot be read."""
    try:
        common_dir = ucg_records.find_common_dir(project_root)
        segment = pin_common.current_segment(common_dir)
    except (ucg_records.GitLayoutError, ucg_records.StateRootError, OSError):
        return {}
    if segment is None:
        return {}
    return _limit_shown(ucg_records.recorded_limit(common_dir, segment), f"the record of {segment}")


def _allowlist_shown(values: dict | None, source: str, armed: dict) -> dict:
    """What a launch or a pin break prints of the commands its arming, which gave `armed` (launch_steps.arm), wrote an allow
    rule for: each rule under `entry_rules`, as `rearm.py` prints them; and, where the run values `values` (None for none),
    read from `source`, give no list of texts, the line that says why there are none, under launch_steps.ALLOWLIST_FALLBACK.
    Both stand in the report's JSON and never on stderr."""
    line = launch_steps.no_allowlist(values or {}, source)
    return {"entry_rules": armed["entry_rules"], **({} if line is None else {launch_steps.ALLOWLIST_FALLBACK: line})}


def _segment_fields(project_root: Path, found: dict, workflow_values: dict | None, skill_root: str) -> list[dict]:
    """The segment-record entries of step 3's result, the first naming the checkout step 4 armed and the skill root
    its hook commands name, and of the `--workflow-values` option."""
    entries = [
        {"entry": "interpreter", **found["interpreter"], **launch_steps.armed_fields(project_root, skill_root)},
        {"entry": "tool-paths", **found["tool_paths"]},
    ]
    if workflow_values is not None:
        entries.append({"entry": "workflow-values", "workflow_values": workflow_values})
    return entries


# Each pin-history copy's kind, and the kind of its dated old copy.
_HISTORY_COPIES = (("pin-history-copy", "old-pin-history-copy"), ("pin-history", "old-pin-history"))


# The key a pin-history entry of class `opt-in`, and the `pin-write` entry of the launch that writes it, hold the hashes of
# the old pin-history copies under, and the key they hold the ruling's step-log entry under.
_OLD_COPY_HASHES = "old_copy_hashes"
_RULING_ENTRY = "step_log_entry"
# What such an entry takes from the ruling's step-log entry beside its hash.
_RULING_FIELDS = ("written_at", "session_id", "standing")


def _old_histories(common_dir: Path) -> dict[str, Path]:
    """Where each of the two pin-history copies a broken-state ruling was made over lies, by its kind: in a moved or a
    copied folder the second one below the state root pin copy 1 still names (ucg_records.old_root)."""
    return {
        "pin-history-copy": ucg_records.record_path("pin-history-copy", common_dir),
        "pin-history": ucg_records.path_below(ucg_records.old_root(common_dir), "pin-history", common_dir),
    }


def _refuse_what_cannot_be_kept(common_dir: Path) -> None:
    """Before a launch that consumes a broken-state ruling writes anything: raise record_io.RecordError where what stands at
    the place of a pin-history copy is no regular file, which it can neither hash nor keep under a dated name, or a folder
    stands at the place of a pin copy, which it cannot write over."""
    kept = [*_old_histories(common_dir).values(), *(ucg_records.record_path(kind, common_dir) for kind, _dated in _HISTORY_COPIES)]
    written = [ucg_records.record_path(kind, common_dir) for kind in ("pin-copy-1", "pin-copy-2")]
    for path in [*(path for path in kept if os.path.lexists(path) and not path.is_file()), *(path for path in written if path.is_dir())]:
        raise record_io.RecordError(
            f"{path}: it is no regular file, so the launch can neither keep what stands there nor write a new file in its "
            "place; move it away, outside the session"
        )


def _old_history_hashes(common_dir: Path, ruling: str) -> dict:
    """The sha256 of each pin-history copy the broken-state ruling whose step-log entry has the hash `ruling` was made over
    (_old_histories), by its kind, None for one that is absent. A launch of that ruling that stopped once pin copy 1 was
    its own may have moved them, or left pin copy 1 naming no old state root: the hashes are then the ones its `pin-write`
    entry holds."""
    pinned = pin_common.read_pin(common_dir) or {}
    for segment in pin_common.half_made_since_launch(common_dir):
        if (pinned.get("segment"), pinned.get(pin_common.PIN_DIGEST_KEY)) != (segment, pin_common.pin_written(common_dir, segment)):
            continue
        for entry in pin_common.segment_entries(common_dir, segment) or ():
            if entry.get("entry") == pin_common.PIN_WRITE_ENTRY and entry.get(_RULING_ENTRY) == ruling:
                return entry[_OLD_COPY_HASHES]
    return {kind: record_io.file_hash(path) if os.path.lexists(path) else None for kind, path in _old_histories(common_dir).items()}


def _keep_old_histories(common_dir: Path, segment: str) -> None:
    """Keep each pin-history copy present under its dated name, the stamp of the segment `segment`, so the next
    append starts it afresh. The one below the state root a moved or a copied folder left behind stays where it is, under
    its own name."""
    date = segment[len(ids.SEGMENT_PREFIX) :]
    for kind, dated in _HISTORY_COPIES:
        old = ucg_records.record_path(kind, common_dir)
        if os.path.lexists(old):
            os.link(old, ucg_records.record_path(dated, common_dir, date=date))
            os.unlink(old)


def _pin_write(reason: str, now: str, digest: str, carried: list[str]) -> dict:
    """The segment-record entry a launch or a pin break appends before it writes the pin: the pin's digest and the
    hashes of the pin-history entries it appends, carried before either is written."""
    return {"entry": pin_common.PIN_WRITE_ENTRY, "reason": reason, "written_at": now, "pin_digest": digest, pin_common.CARRIED_KEY: carried}


@contextlib.contextmanager
def _loading_scripts():
    """Load other kernel scripts as modules in this process: each runs the start-time self-check as it is loaded, which
    this process passed when it started. Where no file stands at the recorded start path that check refuses every script
    but this one (lib/start_check.py), and would end the launch that is about to record a new start path."""
    checked, start_check.self_check = start_check.self_check, lambda status, script: None
    try:
        yield
    finally:
        start_check.self_check = checked


def _undecidable_runs(common_dir: Path, pending: list) -> list:
    """The open runs whose process cannot be told live from gone (undecidable_runs in run_launch.py), which a launch that
    consumes a boundary declaration ends; none where `pending` holds no declaration."""
    if all(entry["entry"] != launch_steps.BOUNDARY_DECLARATION for entry, _ in pending):
        return []
    with _loading_scripts():
        import run_launch  # noqa: PLC0415  (sibling script, path set above; run_launch.py loads this one too)

        return run_launch.undecidable_runs(common_dir)


def _end_segment(common_dir: Path, ended: str | None, undecidable: list) -> list[dict]:
    """What a launch that opens a new segment writes once the hooks are armed, and what it prints of `ended`, the segment of
    the last completed launch. It writes the end of each run of `undecidable`, of whatever segment, and the `short-segment`
    entry of `ended` where that one is short and no declaration counted it (boundary.mark_short); it prints the pin breaks
    and re-arms of `ended`. Where `ended` is None, since no launch completed, it writes nothing."""
    if ended is None:
        return [{"segment": None, "none": "no launch completed before this one, so no segment ended"}]
    with _loading_scripts():
        if undecidable:
            import run_launch  # noqa: PLC0415  (sibling script, path set above; run_launch.py loads this one too)

            run_launch.end_undecidable_runs(common_dir, undecidable)
        boundary.mark_short(common_dir, ended)
    return segment_summary.break_and_rearm_listing(common_dir, [ended])


def _refuse_a_worktrees_copy(project_root: Path, settings: launch_steps.ArmedFrom, skill_root: str) -> None:
    """Before a launch or a pin break made in a linked worktree writes anything: raise LaunchRefused where it would arm the
    main checkout's local settings file with the hook scripts of `skill_root`, a skill copy inside that worktree. Claude Code
    refuses each call whose guard cannot start, so such a file would stop every call of the main checkout once the worktree is
    removed. The way on is a copy of the main checkout: the one its hook commands name, else the one at the same place there,
    where it holds both hook scripts and this one; the refusal says so where there is none."""
    mains, top = settings.files.files[0], Path(launch_steps.top_level(project_root))
    if len(settings.files.files) == 1 or mains not in settings.held:
        return
    within = [ucg_records._parts_below(path, top) for path in (skill_root, os.path.realpath(skill_root))]
    place = next((parts for parts in within if parts is not None), None)
    if place is None:
        return
    main = Path(launch_steps.top_level(settings.files.root))
    scripts = [f"hooks/{launch_steps.GUARD_HOOK}", f"hooks/{launch_steps.STOP_HOOK}", os.path.basename(__file__)]
    copies = [
        root
        for root in [*launch_steps.hook_roots(settings.held[mains]), os.path.join(main, *place)]
        if ucg_records._parts_below(os.path.realpath(root), top) is None
        and all(launch_steps._readable_file(os.path.join(root, "scripts", script)) for script in scripts)
    ]
    if copies:
        way = f"make the same call from the main checkout's copy, with {start_check.quoted(copies[0])} in the place of {start_check.quoted(launch_steps.SKILL_ROOT)}"
    else:
        way = f"the main checkout, {main}, holds no copy of the skill to launch from: install UCG there, then make the same call from that copy"
    raise LaunchRefused(
        f"UCG could not launch the segment: made in the linked worktree {top}, this launch would arm {mains}, the main checkout's "
        f"local settings file, with the hook scripts of {skill_root}, a skill copy inside that worktree. Once the worktree is "
        "removed, that guard could not start, and Claude Code would refuse every call of the main checkout. It wrote nothing. "
        f"The way on: {way}."
    )


def _launch_segment(project_root: Path, common_dir: Path, reason: str, pending: list, options: argparse.Namespace) -> dict:
    """A launch that opens a new segment: steps 2 to 10, the local settings files read for step 4 before step 2, and
    the segment record's entries of step 3's result written before anything else lands in the new segment's folder:
    every reader takes the latest segment folder that holds a record that reads as the current segment and its record
    as the source of the start path and the run values. Given no `--workflow-values`, it carries forward the run
    values the current segment's record holds (launch_steps.recorded_workflow_values) into the new one's, each folder of
    the project moved to its place in the checkout this launch is made in, which it arms, so that a run of any checkout
    finds its own from there; the tips it records, the Epic branch's prefix, the limit on failed rounds and the commands its
    arming writes an allow rule for (launch_steps.allowlist_entries) are read from them, and where they give no such
    commands it prints the line that says why (_allowlist_shown). Its `launch` entry records that
    limit (ucg_records.read_limit), and it prints it, with the line that says where it read as the default and why
    (_limit_shown). Its step 3 keeps what the current segment's record holds,
    the one the hooks were last armed from, in a moved or a copied folder the one below the state root pin copy 1 still
    names (launch_steps.kept_fields); its changes and its step-log listing are told against the last completed
    launch (pin_common.last_launch_segment), never against a segment a cut or refused launch left half-made, and a
    first launch tells no change. Every manifest input it does not write itself is read before it writes anything, so
    one it cannot read refuses it with nothing written, and so does a run-history chain that does not read where it
    consumes a boundary declaration after a completed launch, or one that would arm the main checkout's file from a skill
    copy of a linked worktree (_refuse_a_worktrees_copy); a pin-history pair an earlier append left one line apart is
    brought level before the new segment's record, while the segment whose record carries that line is current.

    What it writes of earlier segments comes before the new segment's record. The end plan-row record is the current
    segment's, where none stands (_write_missing_end_record): after a launch that stopped, that is the segment it left
    half-made. The rest follows once the hooks are armed, where a launch completed before this one (_end_segment): the ends
    of the open runs, and the `short-segment` entry of the segment that ended, the one of the last completed launch. A
    launch stopped after any of them runs again whole, and finds the ones it wrote: it writes a closing entry again only
    where the run-end entry after it was not reached.

    Its other writes, in order: the segment record's first entries, the launch plan-row record, the step-log listing, the
    `pin-write` entry (the pin's digest and the hashes of the pin-history entries it appends), the tip record's
    segment-open entry, pin copy 1, pin copy 2, the pin-history entries, and last the `launch` entry, which carries the
    hashes of the step-log entries it consumes. A launch stopped after any write leaves a segment with no `launch`
    entry and every trigger it consumes still pending, so the next preflight launches again (_segment_launch); one
    stopped between its two pin copies leaves pin copy 1 naming its segment and the digest its `pin-write` entry
    holds, which tells that pin pair apart from one broken any other way (pin_common.half_written_by).

    A launch that consumes a broken-state ruling refuses first where it could not keep the old pin-history copies
    (_refuse_what_cannot_be_kept), and arms from the folder's own skill copy (launch_steps.own_skill_root). Its `opt-in`
    entry holds the set of the last ruling it consumes, the sha256 of each old copy where it lies (_old_histories), and
    that ruling's step-log entry; its `pin-write` entry holds the same hashes and the ruling's hash, which a launch of
    the same ruling that stopped after it reads back (_old_history_hashes)."""
    settings = launch_steps.read_settings(project_root)
    _refuse_a_rule_no_record_can_hold(project_root)
    pin_common.read_inputs(project_root)
    previous = pin_common.current_segment(common_dir)
    source = "the --workflow-values object of this segment launch"
    if options.workflow_values is None:
        # Given no --workflow-values, as a launch run by hand from a refusal's next step is, it carries forward the run
        # values the current segment's record holds, so the new segment keeps the protection the run was given. Its
        # folders are those of the checkout armed then: they go to their place in the one this launch arms.
        carried = launch_steps.recorded_workflow_values(common_dir, previous, launch_steps.top_level(project_root))
        source = "the run values of this segment launch, which was given no --workflow-values and found none to carry forward"
        if carried:
            source = f"the run values this segment launch carries forward from the record of {previous}"
            options = _launch_options(options.epic, options.impl_artifacts, options.epic_branch_prefix, carried, project_root, source)
    # The limit on failed rounds, read from the run values the launch records, carried ones included.
    limit = ucg_records.read_limit(options.workflow_values)
    rulings = [(entry, digest) for entry, digest in pending if entry["entry"] == launch_steps.BROKEN_STATE_RULING]
    if rulings:
        _refuse_what_cannot_be_kept(common_dir)
    skill_root = launch_steps.own_skill_root(project_root, common_dir) if rulings else launch_steps.SKILL_ROOT
    _refuse_a_worktrees_copy(project_root, settings, skill_root)
    # What the last completed launch recorded, a null included: the changes are told against it, and the step-log
    # entries since its listing are the ones since the last pin. None at a first launch, even one a refused first
    # launch left a record before.
    launched = None if reason == FIRST_LAUNCH else pin_common.last_launch_segment(common_dir)
    rows = _plan_rows(project_root, options.impl_artifacts, options.epic)
    undecidable = [] if launched is None else _undecidable_runs(common_dir, pending)
    if previous is not None:
        _write_missing_end_record(project_root, common_dir, previous, options.impl_artifacts, options.epic)
    recorded = launch_steps.kept_fields(common_dir, previous)
    last = {} if launched is None else launch_steps.recorded_fields(common_dir, launched, nulls=True)
    found = launch_steps.interpreter_and_tool_paths(project_root, common_dir, recorded)
    entries = launch_steps.allowlist_entries(options.workflow_values)
    armed = launch_steps.arm(project_root, common_dir, found["interpreter"]["start_path"], settings, skill_root, entries=entries)
    pin_common.level_histories(common_dir)
    breaks_and_rearms = _end_segment(common_dir, launched, undecidable)
    # Past every segment folder, not only the current segment: a folder a stopped launch left, whose record does not
    # read, is no segment's, and a new segment never writes into it. A folder whose name reads as no time, or as one
    # no second follows (seg-99991231T235959Z), no launch made, and it is passed over.
    folders = [name for name in pin_common.segments_latest_first(common_dir) if _followed(name)]
    segment = new_segment_id(folders[0] if folders else None)
    launch_steps.write_segment_record(common_dir, segment, _segment_fields(project_root, found, options.workflow_values, skill_root))
    _write_plan_rows(common_dir, segment, pin_common.LAUNCH_PLAN_ROWS, "launch", options.epic, rows)
    manifest = pin_common.manifest(project_root, segment)
    listing, listing_digest = launch_steps.list_step_log(common_dir, segment, since=launched)
    version, now = _ucg_version(project_root), record_io.utc_time()
    history, kept = [], {}
    if rulings:
        ruling, digest = rulings[-1]
        names, hashes = ruling.get(pin_common.ENTRIES_KEY), _old_history_hashes(common_dir, digest)
        history.append(
            {
                "schema": pin_common.HISTORY_SCHEMA,
                "class": pin_common.OPT_IN_CLASS,
                "reason": launch_steps.BROKEN_STATE_RULING,
                pin_common.ENTRIES_KEY: names if isinstance(names, list) else [],
                _OLD_COPY_HASHES: hashes,
                _RULING_ENTRY: {"sha256": digest, **{key: ruling[key] for key in _RULING_FIELDS if ruling.get(key) is not None}},
                "segment": segment,
                "written_at": now,
            }
        )
        kept = {_OLD_COPY_HASHES: hashes, _RULING_ENTRY: digest}
    history.append(
        {
            "schema": pin_common.HISTORY_SCHEMA,
            "class": "launch",
            "reason": reason,
            "segment": segment,
            "ucg_version": version,
            "pin_digest": manifest["digest"],
            "written_at": now,
        }
    )
    consumed = [digest for _, digest in pending]
    carried = [pin_common.entry_hash(entry) for entry in history]
    launch_steps.write_segment_record(common_dir, segment, [{**_pin_write(reason, now, manifest["digest"], carried), **kept}])
    remote = _remote(project_root)
    _write_segment_open(project_root, common_dir, segment, options.epic_branch, options.protected, remote["remote_name"])
    pin_common.write_pin(common_dir, manifest, segment_id=segment, ucg_version=version)
    if rulings:
        _keep_old_histories(common_dir, segment)
    for entry in history:
        pin_common.append_history(common_dir, entry)
    launch = {
        "entry": pin_common.LAUNCH_ENTRY,
        "reason": reason,
        "launched_at": now,
        "pin_digest": manifest["digest"],
        **remote,
        "bmad_release": _bmad_release(project_root),
        "permissions_allow": _permissions_allow(project_root),
        "minimum_gated_stories": metrics_sources.minimum_gated_stories(version),
        ucg_records.LIMIT_KEY: limit.value,
        launch_steps.LISTING_DIGEST_KEY: listing_digest,
        launch_steps.CONSUMED_KEY: consumed,
        pin_common.CARRIED_KEY: carried,
    }
    launch_steps.write_segment_record(common_dir, segment, [launch])
    return {
        **found,
        "changes": launch_steps.changed_fields(last, found),
        "segment": segment,
        "reason": reason,
        "pin_digest": manifest["digest"],
        "consumed": consumed,
        "step_log_listing": listing,
        "breaks_and_rearms": breaks_and_rearms,
        **_limit_shown(limit, source),
        **_allowlist_shown(options.workflow_values, source, armed),
    }


def _written_ruling(pending: list) -> dict:
    """What the pin-history entry of a pin break takes from `pending`, the rulings it consumes: the written ruling, its
    class and the story boundary of the latest one that holds a written ruling, text that is not blank, each value as it
    stands. A ruling the operator added by hand may hold none of the three, or not all: a key that ruling leaves out, or
    holds null under, is left out here, and nothing is taken from an earlier one in its place."""
    for entry, _ in reversed(pending):
        if isinstance(entry.get("ruling"), str) and entry["ruling"].strip():
            return {key: entry[key] for key in ("ruling", "ruling_class", "boundary") if entry.get(key) is not None}
    return {}


def _pin_break(project_root: Path, common_dir: Path, segment: str, pending: list, options: argparse.Namespace) -> dict:
    """A launch that consumes a pin-break ruling: steps 3, 4, 6, 9 and 10 under the current segment, its entries
    appended to its record in the place of step 7. Every manifest input, the launch plan-row record this segment's
    launch wrote included, is read before it writes anything, so one it cannot read refuses it with nothing written, and so
    does a skill copy of a linked worktree it would arm the main checkout's file from (_refuse_a_worktrees_copy).
    Its writes, in order: the `pin-break` entry (what it armed, the remote as git gives it by then, its listing's digest
    and the pin's), the `pin-write` entry, pin copy 1, pin copy 2, the pin-history entry, which holds what the operator's
    ruling says (_written_ruling), and last the `pin-break-consumed` entry, which carries the hashes of the step-log
    entries it consumes: a pin break stopped after any write leaves the ruling pending, and the next preflight runs it
    again. It prints the limit on failed rounds the segment's launch recorded, which it keeps whatever its options hold.

    Its arming writes an allow rule for each command of the run values the segment record holds once its own entry stands
    there: its option's where that holds the key, else the recorded ones, so that no record names commands whose rules were
    not written. Where they give none it prints the line that says why (_allowlist_shown)."""
    settings = launch_steps.read_settings(project_root)
    _refuse_a_worktrees_copy(project_root, settings, launch_steps.SKILL_ROOT)
    pin_common.read_inputs(project_root, segment)
    given, key = options.workflow_values, launch_steps.ALLOWLIST_KEY
    values = {**launch_steps.recorded_workflow_values(common_dir, segment), **(given or {})}
    option, record = "the --workflow-values object of this pin break", f"the record of {segment}"
    source = option if key in (given or {}) else record if given is None or key in values else f"{option} or in {record}"
    _refuse_a_value(values, source)
    recorded = launch_steps.recorded_fields(common_dir, segment)
    # What the last launch recorded, a null included, read before this one's entry: the changes are told against it.
    last = launch_steps.recorded_fields(common_dir, segment, nulls=True)
    found, remote = launch_steps.interpreter_and_tool_paths(project_root, common_dir, recorded), _remote(project_root)
    entries = launch_steps.allowlist_entries(values)
    armed = launch_steps.arm(project_root, common_dir, found["interpreter"]["start_path"], settings, entries=entries)
    manifest = pin_common.manifest(project_root, segment)
    listing, listing_digest = launch_steps.list_step_log(common_dir, segment, since=segment)
    pinned = _completed_pins(_segment_record(common_dir, segment))
    version, now = _ucg_version(project_root), record_io.utc_time()
    ruling = {
        "schema": pin_common.HISTORY_SCHEMA,
        "class": "ruling",
        "reason": PIN_BREAK,
        "segment": segment,
        "ucg_version": version,
        "old_pin_digest": pinned[-1] if pinned else None,
        "new_pin_digest": manifest["digest"],
        "written_at": now,
        **_written_ruling(pending),
    }
    consumed = [digest for _, digest in pending]
    carried = [pin_common.entry_hash(ruling)]
    entry = {
        "entry": PIN_BREAK,
        "written_at": now,
        "pin_digest": manifest["digest"],
        **found["interpreter"],
        **found["tool_paths"],
        **launch_steps.armed_fields(project_root),
        **remote,
        launch_steps.LISTING_DIGEST_KEY: listing_digest,
        pin_common.CARRIED_KEY: carried,
    }
    if options.workflow_values is not None:
        entry["workflow_values"] = options.workflow_values
    launch_steps.write_segment_record(common_dir, segment, [entry, _pin_write(PIN_BREAK, now, manifest["digest"], carried)])
    pin_common.write_pin(common_dir, manifest, segment_id=segment, ucg_version=version)
    pin_common.append_history(common_dir, ruling)
    closing = {"entry": PIN_BREAK_CONSUMED, "written_at": now, launch_steps.CONSUMED_KEY: consumed, pin_common.CARRIED_KEY: carried}
    launch_steps.write_segment_record(common_dir, segment, [closing])
    return {
        **found,
        "changes": launch_steps.changed_fields(last, found),
        "segment": segment,
        "reason": PIN_BREAK,
        "pin_digest": manifest["digest"],
        "consumed": consumed,
        "step_log_listing": listing,
        # The limit the segment's launch recorded, which a pin break keeps: it reads none from its option.
        **_limit_shown(ucg_records.recorded_limit(common_dir, segment), record),
        **_allowlist_shown(values, source, armed),
    }


def _completed_pins(entries: list[dict]) -> list:
    """The pin digests of the writes the segment record `entries` shows completed, in order: its `launch` entry's, and
    each pin break's whose `pin-break-consumed` entry follows its `pin-write` entry. A pin break stopped before that
    entry wrote a pin it runs again, and that pin is no earlier one."""
    completed, written = [], None
    for entry in entries:
        if entry.get("entry") == pin_common.LAUNCH_ENTRY and pin_common.PIN_DIGEST_KEY in entry:
            completed.append(entry[pin_common.PIN_DIGEST_KEY])
        elif entry.get("entry") == pin_common.PIN_WRITE_ENTRY:
            written = entry.get(pin_common.PIN_DIGEST_KEY)
        elif entry.get("entry") == PIN_BREAK_CONSUMED and written is not None:
            completed.append(written)
            written = None
    return completed


class LaunchRefused(Exception):
    """A launch that is due and may not run as things stand: its words name what stops it and the way out."""


def _rearmed_hashes(project_root: Path, common_dir: Path) -> frozenset[str]:
    """The hashes the local settings file the pin reads for `project_root` takes armed again on each start path and from
    each skill copy an arming may have pinned it with (launch_steps.rearmed_hashes); none where the arming cannot read it."""
    try:
        return launch_steps.rearmed_hashes(launch_steps.read_settings(project_root).settings, common_dir)
    except launch_steps.ArmingError:
        return frozenset()


def _no_new_pin_over_damage(project_root: Path, common_dir: Path, pending: list) -> None:
    """Before a launch over a pinned repository writes anything: raise LaunchRefused where the pin library reads the pin
    as broken, since a new pin would hide that, unless the launch may write one over it
    (launch_steps.due_launch_over): a broken-state ruling waits for it, or it completes the pin a launch or a pin break
    stopped while it wrote. No other entry of `pending`, those the launch would consume, lets it, and each stays pending."""
    (state, _entries), faults = pin_common.read_state(common_dir)
    if state != pin_common.BROKEN or launch_steps.due_launch_over(common_dir) is not None:
        return
    waiting = (
        "; no pin-break ruling and no boundary declaration lets a launch write over a broken pin, and each one the step "
        "log holds waits for that launch too"
    )
    raise LaunchRefused(
        "UCG could not launch the segment: "
        + launch_steps.damaged_pin(common_dir, faults, [project_root], ", and a new pin would hide that")
        + (waiting if pending else "")
        + "."
    )


def _baseline_kept(project_root: Path, common_dir: Path) -> None:
    """Before a launch with no step-log entry to consume opens a new segment on a pinned repository whose latest segment
    holds no completed launch, over a pin _no_new_pin_over_damage lets it write over: raise LaunchRefused unless the
    files the pin hashes still hash to a digest the repository holds, the one pin copy 1 or pin copy 2 holds for the
    segment it names, or the one the `pin-write` entry of a half-made launch since the last completed one
    (pin_common.half_made_since_launch) holds for its own segment, so no changed input becomes the new baseline without a
    step-log entry that accepts it. The local settings file is read there with UCG's hook commands left out, as
    `rearm.py` reads it: one that differs from the pinned one only in those commands, which an arming since rewrote (a
    stopped launch's on another interpreter, or a re-arm's) and this launch rewrites again, keeps the baseline
    (launch_steps.rearmed_hashes). A pending ruling or declaration is such an entry, and a launch that consumes one
    writes its pin as a pin break does."""
    held: list[tuple[str, str]] = []
    for kind in ("pin-copy-1", "pin-copy-2"):
        try:
            pin = pin_common.pin_held(ucg_records.record_path(kind, common_dir).read_bytes(), common_dir)
        except OSError:
            pin = None
        if pin is not None and isinstance(pin.get("segment"), str) and isinstance(pin.get("pin_digest"), str):
            held.append((pin["segment"], pin["pin_digest"]))
    for segment in pin_common.half_made_since_launch(common_dir):
        written = pin_common.pin_written(common_dir, segment)
        if written is not None:
            held.append((segment, written))
    manifests: dict[str, dict] = {}
    for segment, digest in held:
        if not ids.SEGMENT_ID.fullmatch(segment):
            continue
        if segment not in manifests:
            manifests[segment] = pin_common.manifest(project_root, segment)
        if manifests[segment]["digest"] == digest:
            return
    rearmed = _rearmed_hashes(project_root, common_dir)
    for segment, digest in held:
        if segment in manifests and any(
            pin_common.digest_with(manifests[segment], pin_common.LOCAL_SETTINGS, settings) == digest for settings in rearmed
        ):
            return
    pinned = pin_common.read_pin(common_dir)
    named = ""
    if pinned is not None and isinstance(pinned.get("segment"), str) and ids.SEGMENT_ID.fullmatch(pinned["segment"]):
        current_manifest = manifests.get(pinned["segment"]) or pin_common.manifest(project_root, pinned["segment"])
        changed = [
            difference["input"]
            for difference in pin_common.differences(pinned["manifest"], current_manifest)
            if not (difference["input"] == pin_common.LOCAL_SETTINGS and difference["pinned"] in rearmed)
        ]
        named = f" ({', '.join(f'`{name}`' for name in changed)})" if changed else ""
    raise LaunchRefused(
        "UCG could not launch the segment: this repository's latest segment holds no completed launch, so a launch is "
        f"due, but files the pin hashes{named} no longer hash to the digest the pin holds, and a launch takes changed "
        "files as its baseline only where a step-log entry accepts them. The way out: a pin-break ruling in the step "
        "log, which the next segment launch consumes: "
        f"{launch_steps.way_to_entry(launch_steps.PIN_BREAK_RULING, common_dir, [project_root])}; "
        "or the files put back as the pin hashed them; then run preflight again."
    )


def _segment_launch(project_root: Path, report: dict, options: argparse.Namespace) -> dict | None:
    """The segment launch on the repository at `project_root`, once `report` is built: what it prints under its key.

    None when `project_root` lies in no git repository, or when its repository holds a pin witness, its step log no
    entry a launch consumes that no launch has consumed, and its latest segment a completed launch. On a report
    holding a blocker other than `git_branch` and `git_clean`, it writes nothing and names those blockers under
    `waits_on`, also where the state root cannot be placed, where it reads no pin witness or step log; where it can,
    it reads them to tell whether a launch is due. Where the latest segment holds no completed launch (launch_steps.unfinished),
    a launch is due with or without a trigger: it opens a new segment, consuming a pending trigger, and with none
    keeps the baseline (_baseline_kept). Over a pin the pin library reads as broken it launches for a broken-state ruling
    alone, or to complete a pin a stopped write left so (_no_new_pin_over_damage). Raises launch_steps.NoInterpreter, launch_steps.ArmingError,
    launch_steps.StateRootUnmade, ucg_records.StateRootError, pin_common.ManifestError, record_io.RecordError (a
    record a newer UCG release wrote among them, and a step log or segment record that does not read as a log) and
    LaunchRefused, each a refusal whose words name the way out, and the OSError of a file under the state root it
    cannot read or write, a launch that only waits included, which main ends in one line too. The step log and every
    segment record are read so before the launch lock, to tell whether a launch is due, and again under it, with the
    step-log listings a launch reads, before anything is written (launch_steps.refuse_unreadable_logs)."""
    try:
        common_dir = ucg_records.find_common_dir(project_root)
    except ucg_records.GitLayoutError:
        return None
    waits_on = [blocker["id"] for blocker in report["blockers"] if blocker["id"] not in LAUNCH_BLOCKERS]
    try:
        witness = pin_common.has_pin(common_dir)
        pending = launch_steps.pending_entries(common_dir)
    except ucg_records.StateRootError:
        if waits_on:
            return {"waits_on": waits_on}
        raise
    current = pin_common.current_segment(common_dir) if witness else None
    unfinished = witness and launch_steps.unfinished(common_dir, current)
    if witness and not pending and not unfinished:
        return None
    if waits_on:
        return {"waits_on": waits_on}
    with _launch_lock(common_dir):
        # A pin copy or a pin-history line a newer release wrote ends every launch before it writes anything, and so
        # does a step log, a segment record or a step-log listing the launch reads that cannot be read or holds an entry
        # a newer release wrote: read as holding no entry, it would set what a launch consumed pending again.
        pin_common.refuse_newer_records(common_dir)
        # The listings read are the last completed launch's, which a new segment's launch and a pin break list from.
        launch_steps.refuse_unreadable_logs(common_dir, pin_common.last_launch_segment(common_dir))
        # Read again under the lock: a launch another preflight ran meanwhile may have done what was due.
        witness = pin_common.has_pin(common_dir)
        pending = launch_steps.pending_entries(common_dir)
        current = pin_common.current_segment(common_dir) if witness else None
        unfinished = witness and launch_steps.unfinished(common_dir, current)
        if witness and not pending and not unfinished:
            return None
        kinds = {entry["entry"] for entry, _ in pending}
        if not witness:
            return _launch_segment(project_root, common_dir, FIRST_LAUNCH, pending, options)
        _no_new_pin_over_damage(project_root, common_dir, pending)
        if kinds & {launch_steps.BOUNDARY_DECLARATION, launch_steps.BROKEN_STATE_RULING}:
            return _launch_segment(project_root, common_dir, BOUNDARY_RE_PIN, pending, options)
        if unfinished:
            # No completed launch to re-pin under: a new segment, a first launch where none ever completed.
            reason = FIRST_LAUNCH if pin_common.last_launch_segment(common_dir) is None else BOUNDARY_RE_PIN
            if not pending:
                _baseline_kept(project_root, common_dir)
            return _launch_segment(project_root, common_dir, reason, pending, options)
        return _pin_break(project_root, common_dir, current, pending, options)


@contextlib.contextmanager
def _launch_lock(common_dir: Path):
    """Hold the launch lock of the repository whose git common dir is `common_dir` (launch_steps.launch_lock)."""
    with launch_steps.launch_lock(common_dir):
        yield


def _unusable(error: OSError, project_root: Path) -> str:
    """The words of a launch refusal for `error`, an OSError on a file the launch reads or writes past the state
    root's making: what stands in the way at the launch lock's or the state root's place (launch_steps.in_the_way), else
    the file and the system's reason; and the way out, on one line."""
    obstacle = launch_steps.in_the_way(error, project_root)
    if obstacle is not None:
        return obstacle.replace("\n", " ")
    path = error.filename if error.filename is not None else "a file under the state root"
    reason = error.strerror or type(error).__name__
    return f"{path} cannot be read or written ({reason}); make it readable and writable for this account again".replace("\n", " ")


def json_object(text: str) -> dict:
    """The `--workflow-values` option: a JSON object; argparse refuses anything else, naming this type."""
    values = json.loads(text)
    if not isinstance(values, dict):
        raise ValueError(text)
    return values


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Mechanical preflight for an UltraCode-Goal epic run "
        "(use --rollup for the Stage 1 per-Epic story-status summary)."
    )
    parser.add_argument("--project-root", required=True)
    parser.add_argument(
        "--rollup",
        action="store_true",
        help="Emit only the per-Epic story-status summary parsed from "
        "sprint-status.yaml (Stage 1 scope selection). When set, --epic, "
        "--tea-config, and --protected-branch are not required and the "
        "mechanical preflight checks do not run.",
    )
    # Required only in the normal (non-rollup) mode; validated manually below so
    # rollup mode can omit them. --impl-artifacts is required in both modes.
    parser.add_argument("--epic")
    parser.add_argument("--tea-config")
    parser.add_argument("--impl-artifacts", required=True)
    parser.add_argument(
        "--protected-branch",
        action="append",
        default=None,
        help="Protected branch name; repeatable. Defaults to main, master.",
    )
    parser.add_argument(
        "--profile",
        choices=PROFILES,
        default="production",
        help="Normal mode only: the run profile, which picks the TEA skills "
        "the check requires (production needs all eight bmad-testarch-* "
        "skills UCG can call, light needs framework, test-design and trace). "
        "Defaults to production.",
    )
    parser.add_argument(
        "--assert-armed",
        action="store_true",
        help="Emit only the resume manifest: branch, hooks (incl. the all-tools "
        "matcher, the guard's \"onFailure\": \"block\", and each hook command "
        "splitting into <env> uv run <script>, or on a pinned repository into "
        "the kernel start form alone), injected hook env (none asked on a "
        "pinned repository), "
        "the UCG story "
        "skills (ucg-create-story, ucg-dev-story), the Claude Code version "
        "(claude --version, against the minimums the cc_version blocker "
        "enforces), the pin (on a pinned repository: every pinned input "
        "against the pin, and the pin against the segment records), whether "
        "the pin library reads that pin as broken, whether the record of "
        "the session's run is the one its launch wrote, what can keep UCG's "
        "hooks from running (a setting that switches hooks off in any "
        "settings layer or in what --settings gives this session's claude "
        "process, that process started with --setting-sources without local, "
        "with --bare or with --safe-mode, and a mod in the mods folder of a "
        "session whose run is open), whether the segment's tip record is "
        "lost, whether an Epic branch or a protected "
        "branch, or the remote's copy of one, moved with nothing to explain "
        "it since the tip record's last word on it, or an earlier such move "
        "waits for a tip ruling, where a protected branch went forward the "
        "code host being asked with git ls-remote, the approvals saved "
        "in the segment (listed, never a reason to fail), the "
        "recall latch (reported, never certified), and, with --story, the story's "
        "artifact-derived resume route. Exit 0 iff branch+hooks+env+skills are "
        "armed, the version is not below a minimum (one it cannot read "
        "fails nothing), the pin check passes, the pin does not read as "
        "broken, that run record is unchanged, nothing is found that can "
        "keep UCG's hooks from running, the tip record is not lost and no "
        "such move of a branch is open "
        "or could not be told. On a pinned repository it first takes the handoff "
        "slot UCG's guard wrote for this call, and exits 1, not armed, with "
        "the refusal as the first of the reasons, where there is none; with "
        "--story it then appends the story's start to the segment's tip "
        "record, unless that record is lost, and exits 1 with nothing on stdout where it cannot, each "
        "reason it is not armed for on stderr; a start "
        "the limit on failed rounds stops (max_failed_rounds) exits 1, not "
        "armed, on the route failed-round-limit, with the stop as the last "
        "of the reasons. When "
        "set, --epic, --tea-config, and the "
        "other mechanical preflight checks do not run.",
    )
    parser.add_argument(
        "--story",
        help="assert-armed only: the story that starts, whose start a pinned "
        "repository records; adds the "
        "artifact-derived route (decision-pending / story-boundary / mid-story / "
        "gate-owed), the story's escalation sidecar state and its re-gate "
        "marker state.",
    )
    parser.add_argument(
        "--no-start",
        action="store_true",
        help="assert-armed only: --story names a story this call reads and "
        "does not start. The manifest is the same, and no start is recorded.",
    )
    parser.add_argument(
        "--fix-round",
        choices=ucg_records.FIX_ROUND_LOOPS,
        help="assert-armed with --story only, and never with --no-start: the "
        "start opens a fix round of the story, and names the loop that sent it "
        "back, the gate or the code review. Where the start is recorded, its "
        "story-start entry records it, with the story's count of failed rounds "
        "after the start; it starts no segment action, and the manifest is the "
        "same.",
    )
    parser.add_argument(
        "--run-id",
        help="assert-armed only: this run's id, for reporting whether the "
        "on-disk latch is owned by this run (reported, never certified).",
    )
    parser.add_argument(
        "--trace-output",
        help="assert-armed only: the per-story trace artifacts dir; required "
        "evidence for the gate-owed route (without it that route never fires).",
    )
    parser.add_argument(
        "--workflow-values",
        type=json_object,
        default=None,
        help="Normal mode only: a JSON object of the resolved [workflow] values a segment launch records in the "
        "segment record (the values hooks read, the trace output folder, TEA's test-artifacts root, and "
        f"{launch_steps.ALLOWLIST_KEY}, the commands its arming writes an allow rule for, among them). Left out, the launch "
        "records those the current segment's record holds, and none where it holds none.",
    )
    parser.add_argument(
        "--epic-branch-prefix",
        default=os.environ.get("ULTRACODE_EPIC_BRANCH_PREFIX", "ultracode/epic-"),
        help="The resolved epic branch prefix: the branch --assert-armed asserts, and the Epic branch whose tip a "
        "segment launch records when --workflow-values carries no epic_branch_prefix. Defaults to "
        "$ULTRACODE_EPIC_BRANCH_PREFIX, then the shipped default.",
    )
    args = parser.parse_args(argv)

    if args.fix_round is not None and not (args.assert_armed and args.story and not args.no_start):
        parser.error("--fix-round goes with a story start alone: --assert-armed with --story, and no --no-start")

    # Preserve the normal-mode contract: --epic and --tea-config are required
    # unless --rollup is in effect. parser.error() reproduces argparse's usage
    # line + "error:" message and exits 2, exactly as required=True did.
    if not args.rollup and not args.assert_armed:
        missing = [
            name
            for name, value in (("--epic", args.epic), ("--tea-config", args.tea_config))
            if value is None
        ]
        if missing:
            parser.error(
                "the following arguments are required: %s" % ", ".join(missing)
            )
    if args.no_start and not args.assert_armed:
        parser.error("--no-start goes with --assert-armed alone")

    # The self-check let preflight start on the interpreter it runs on, the recorded start path being gone: only a due
    # segment launch records a new one.
    read_the_old_root()
    gone = start_check.gone_start_path(old=True)
    if gone is not None and (args.rollup or args.assert_armed or not _launch_due_here()):
        print(_gone_refusal(gone), file=sys.stderr)
        return 1

    project_root = Path(args.project_root).expanduser()
    if not project_root.is_dir():
        print(
            json.dumps({"error": "project-root not found: %s" % project_root}),
            file=sys.stderr,
        )
        return 2

    project_root = project_root.resolve()
    impl_artifacts = _resolve(args.impl_artifacts, project_root)

    # Every mode takes the slot of its call, or the guard refuses the same call for as long as the slot counts. Only
    # --assert-armed needs one.
    call, no_slot = None, None
    try:
        call = _this_call(project_root)
    except ucg_records.HandoffMissing as missing:
        no_slot = str(missing)

    if args.rollup:
        rollup = build_rollup(project_root=project_root, impl_artifacts=impl_artifacts)
        print(json.dumps(rollup, indent=2))
        return 0

    if args.assert_armed:
        manifest = build_assert_armed(
            project_root=project_root,
            impl_artifacts=impl_artifacts,
            epic_branch_prefix=args.epic_branch_prefix,
            protected=tuple(args.protected_branch)
            if args.protected_branch
            else DEFAULT_PROTECTED,
            story=args.story,
            run_id=args.run_id,
            trace_output=_resolve(args.trace_output, project_root)
            if args.trace_output
            else None,
            call=call,
        )
        if no_slot is not None:
            manifest.update(armed=False, reasons=[no_slot, *manifest["reasons"]])
            print(no_slot, file=sys.stderr)
        if call is not None:
            manifest["handoff"] = call.handoff._asdict()
        if call is not None and args.story and not args.no_start:
            try:
                started = _record_story_start(project_root, call, args.story, manifest["checks"], args.fix_round)
            except (OSError, ValueError) as error:  # a RecordError, and a text no UTF-8 record can hold, are ValueErrors
                said = _unusable(error, project_root) if isinstance(error, OSError) else error
                print(f"UltraCode-Goal: preflight_check.py could not record the story start: {said}. Then make the same call again.", file=sys.stderr)
                # Nothing goes on stdout, so what keeps the start from being armed whatever is recorded is said here.
                for reason in manifest["reasons"]:
                    print(reason, file=sys.stderr)
                return 1
            for grant in () if started.rounds is None else started.rounds.grants:
                print(_grant_line(args.story, grant), file=sys.stderr)
            if started.anew is not None:
                print(started.anew, file=sys.stderr)
            if started.line is not None:
                print(started.line, file=sys.stderr)
                manifest.update(armed=False, reasons=[*manifest["reasons"], started.line])
            if started.stopped:
                manifest["checks"]["story"]["route"] = _LIMIT_ROUTE
        print(json.dumps(manifest, indent=2))
        return 0 if manifest["armed"] else 1

    tea_config = _resolve(args.tea_config, project_root)
    protected = tuple(args.protected_branch) if args.protected_branch else DEFAULT_PROTECTED

    live_run, unread_history = _live_run_words(call, project_root, args.epic)
    report = build_report(
        project_root=project_root,
        epic=args.epic,
        tea_config=tea_config,
        impl_artifacts=impl_artifacts,
        protected_branches=protected,
        profile=args.profile,
        live_run=live_run,
        unread_history=unread_history,
    )
    try:
        given = "the --workflow-values object"
        options = _launch_options(args.epic, impl_artifacts, args.epic_branch_prefix, args.workflow_values, project_root, given)
        launch = _segment_launch(project_root, report, options)
    except (launch_steps.NoInterpreter, launch_steps.ArmingError, launch_steps.StateRootUnmade, LaunchRefused) as refusal:
        print(refusal, file=sys.stderr)
        return 1
    except (ucg_records.StateRootError, pin_common.ManifestError, record_io.RecordError) as refusal:
        # A pin copy or a pin-history line a newer UCG release wrote among them, whose words name the way out.
        print(f"UCG could not launch the segment: {refusal}, then run preflight again.", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"UCG could not launch the segment: {_unusable(error, project_root)}, then run preflight again.", file=sys.stderr)
        return 1
    if launch is not None:
        report["launch"] = launch
        # The rules the arming wrote are UCG's own from here on.
        report["checks"]["leftover_gh_rules"] = _leftover_gh_rules(project_root)
    if launch is None or "segment" not in launch:
        report.update(_recorded_limit_shown(project_root))
    start = start_check.pinned_start_path(project_root, old=True)
    report["start_path"] = start
    report["start_path_quoted"] = None if start is None else start_check.quoted(start)
    spelling = _spelling_line(project_root, start) if launch is not None and "segment" in launch else None
    if spelling is not None:
        print(spelling, file=sys.stderr)
    print(json.dumps(report, indent=2))
    return 0


def _launch_due_here() -> bool:
    """Whether a segment launch is due on the repository of the working folder (launch_steps.launch_due); true where
    the records cannot be read, so the launch reads them and names what it cannot."""
    try:
        return launch_steps.launch_due(ucg_records.find_common_dir())
    except (ucg_records.GitLayoutError, ucg_records.StateRootError, record_io.RecordError, OSError):
        return True


def _gone_refusal(gone: str) -> str:
    """The one line preflight refuses in where no file stands at the recorded start path `gone` any more and no
    segment launch is due, or a mode that launches nothing was asked for."""
    return (
        f"UltraCode-Goal: preflight_check.py refuses: the recorded start path {gone}, the interpreter this repository's "
        "kernel scripts start on, is gone, and only a due segment launch records a new one, which this run does not "
        "make (no launch is due, or --rollup or --assert-armed was given). The next step: rearm.py, typed in a "
        f"terminal outside the session, `{_rearm_command()}`, which arms UCG's hooks again on an interpreter it finds and records "
        "its start path."
    )


def _spelling_line(project_root: Path, start: str | None) -> str | None:
    """The line a launch prints where its project root, the skill root it arms from or the start path holds an ASCII
    digit right after a character past ASCII: each such path, and the spelling a kernel call must give it and every
    path under it (`start_check.quoted`); None where none does."""
    [skill_root, *_] = [*launch_steps.hook_roots(launch_steps.read_settings(project_root).settings), launch_steps.SKILL_ROOT]
    paths = (("the project root", str(project_root)), ("the skill root", skill_root), ("the start path", start))
    named = [
        f"{label} {path} as {start_check.quoted(path)}"
        for label, path in paths
        if path is not None and re.search("[^\\x00-\\x7f][0-9]", path)
    ]
    if not named:
        return None
    return (
        "UCG: in every kernel call, write " + "; ".join(named) + ", and every path under them so, with an empty quote "
        "pair between a character past ASCII and the ASCII digit right after it: UCG's guard refuses a kernel call that "
        "holds the two together, which bash in a GB18030 locale may read as the start of one character, and bash reads "
        "the spelled path as the same path in every locale."
    )


if __name__ == "__main__":
    sys.exit(main())
