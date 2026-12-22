#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""The probe records an attended round writes, read as the stories they decide need them.

A probe story records what a real Claude Code session did in a JSON file under
`fixtures/probes/`, and builds its other fixtures beside it, with invented
values only. The record names the Claude Code version the round ran on, the
platform, the setup, the steps, the observations, an outcome a test reads, and
the listing of what the round left under the Claude folder, which is empty.

The allow-rule probe: the first launch writes one `Bash(<entry>:*)` allow rule
per `allowlist_commands` entry into the local settings file, and 9.0.0 starts
every kernel script by the recorded interpreter's absolute path, then
`-I -S -B`. The record says, per permission mode (default, acceptEdits) and per
cell, whether the next kernel-form call in the same session ran without
asking. The bare cell's rule starts with an absolute path that needs no
quoting; the quoted cell's with a single-quoted absolute path that holds a
space, the form `shlex.quote` writes. Its outcome values:

  - matches-without-prompt: the call ran with no dialog in the running
    session, with no restart;
  - prompts: the call asked in the running session, and ran with no dialog in a
    new session of the same mode;
  - no-match: the call asked in the running session and in a new session of
    the same mode.

The forms fixture holds each rule form the record shows matching, with its
mode, cell and call.

The handoff probe (`first-launch-hook-handoff.json`): a tool call appends a
`PreToolUse` hook with the matcher `*` to the local settings file during a
session, and the session's next tool call starts a kernel script in the kernel
start form. The record names the Claude Code version the round ran on, newer
than the 2.1.295 floor, and the floor, and says, per version and per
permission mode (default, acceptEdits), whether the hook fired on that next
call, the hook-input fields it received, the value of `CLAUDE_PID` in its
environment, and whether the script found an ancestor with that pid. The hook
input of each cell where it fired is one fixture, and no two fixtures hold one
cell's, under `assets/seeded/hook-inputs/first-launch-hook-handoff/`; a
fixture wraps the input with the version and the two variables of the hook's
environment (`CLAUDE_PID`, `CLAUDE_CODE_SESSION_ID`), and holds `session_id`
and `tool_use_id`. Its outcome values:

  - fired: the hook ran on the next tool call of the same session, with no
    restart, and its input is a fixture;
  - not-fired: it did not run; such a cell needs no fixture.

The walk probe (`process-walk-linux.json`): the kernel script that next call
started walked its own parent chain in the process table on Linux. The record
holds, per version and mode, the call, the chain (pid, name, start time in
clock ticks since boot, from the script up to the first process, each started
at or after its parent) and the ancestor whose pid is the `CLAUDE_PID` the hook
saw on the same call, the `claude` process, which only a cell whose outcome is
no-ancestor leaves out. It names the same two versions as the handoff record.
Its outcome values:

  - ancestor-found: the chain above the script holds a process whose pid is
    that `CLAUDE_PID`;
  - no-ancestor: it holds none.

Each cell's outcome agrees with its chain, with the `CLAUDE_PID` the handoff
fixture of the same version and mode shows, and with the handoff record's
answer for that cell.

The probe across `/clear` (`claude-pid-across-clear.json`): one interactive
session, run through a terminal multiplexer, with the hook armed before it
started; the record holds `CLAUDE_PID`, `session_id`, `CLAUDE_CODE_SESSION_ID`
and the `claude` process's start time from the hook before and after `/clear`.
The two hook inputs are fixtures under
`assets/seeded/hook-inputs/claude-pid-across-clear/`, each from the version
and the permission mode the record names. Its outcome values:

  - same-pid: the hook saw the same `CLAUDE_PID` before and after `/clear`;
  - pid-changed: it saw another one after.

The agent-id probe (`agent-id-in-forks-and-agents.json`): one interactive
session, run through a terminal multiplexer, with one `PreToolUse` hook armed
before it started, made one Bash call of its own and had a fork, a subagent and
the single agent of a workflow make one each. The four hook inputs are fixtures
under `assets/seeded/hook-inputs/agent-id-in-forks-and-agents/`, the main
session's being the parent the other three are compared with, each wrapped as
the handoff fixtures are; `CLAUDE_PID` and `CLAUDE_CODE_SESSION_ID` are the same
in all four. The record lists the fields of each input, and its
outcome gives two values for each caller but the main session, which the
outcome test derives from the fixtures:

  - agent_id: present, the caller's input carries an `agent_id`; absent, it
    carries none;
  - session_id: parent, it carries the main session's `session_id`; other, it
    carries another one, or none.

The moved-folder probe (`moved-folder-rearm.json`): a repository pinned by the
first launch was moved to another path, a session there made one Bash call,
`rearm.py` was typed there in a terminal outside any Claude Code session, with
no `CLAUDECODE` in its environment, and a second session there made one more
call. The record holds the refusal of the first call, the whole output and the
exit code of `rearm.py`, and whether the second call was allowed. The sequence
(the launch, the move, `rearm.py`, each with the state `opt_in_state` read after
it) is a fixture beside the record, `moved-folder-rearm-sequence.json`; the
launch leaves the pin sound, and the move leaves it broken. The texts the record
keeps whole name paths, each of them on the invented list: a refused call's is
the hook error of the guard command the launch armed, and what `rearm.py` printed
says what its exit code and the state after it say, down to its last words. Its
outcome, `state_after_rearm`, is the state the sequence shows after `rearm.py`:

  - broken: the pin pair read as broken;
  - entries: it read as sound, with the entries the pin holds;
  - never: the repository read as one that was never pinned.

The resumed-session probe (`session-mods-resumed-run.json`): one interactive
session, run through a terminal multiplexer, wrote a mod into its own mods
folder, ended, and was resumed by its id. The session id, the mods folder and
whether the mod had loaded, read before the resume and after it, are one fixture
beside the record, `session-mods-resumed-run-readings.json`, each reading with
the permission mode of the Bash call its session id comes from, the one the
record names. Whether the mod loaded decides nothing. Its outcome gives two values, which the outcome test
derives from the readings:

  - session_id: kept, the two readings give one `session_id`; changed, they give
    two;
  - mods_folder: keyed-by-session-id, each reading's mods folder is the one
    named by that reading's `session_id`; other, one is not.

The message-target probe (`sendmessage-target-forms.json`): interactive
sessions, run through a terminal multiplexer, made one `SendMessage` call per
way of naming a target: another session by its name, by its name and its ref,
and in a subscription, the sender of a received message, a subagent by its agent
id, `main`, a teammate, and a team's lead. The hook input of each is a fixture
under `assets/seeded/hook-inputs/sendmessage-target-forms/`, one per form, named
after it. The record says what each form's target is and the `recipient_kind` its
input held, lists the fields of each hook input, and names the targets the round
did not try. Its outcome gives, per form, the field of the tool input that names
the target, `to`, or null when none does; the fixture test derives it as the
field beside `recipient_kind` whose value the input repeats in `recipient`.

The teammate probe (`teammate-hook-inputs.json`): one session started a named
subagent with agent teams off, the control, and two started a teammate each with
agent teams on, one in-process and one in a split pane; each teammate made one
Bash call. The hook inputs of the three starts and of the two teammates' own
calls are fixtures under `assets/seeded/hook-inputs/teammate-hook-inputs/`. Each
wraps the input as the handoff fixtures do and says besides whether the variable
that turns agent teams on was in the hook's environment, whose value the round
did not keep. The start calls hold the fields of the control's, so that variable
alone, of what a fixture holds, tells them from it. The record lists the fields
of each hook input, and holds `CLAUDE_PID` as each teammate's own call saw it:
the lead's for the in-process one, whose call carries an `agent_id` and the
lead's `session_id`, and another for the split-pane one, whose call carries no
`agent_id` and a `session_id` of its own. Its outcome values, one for each kind
of teammate, which the start-call test derives from the fixtures:

  - identifiable: the input of the call that starts the teammate, or the teams
    variable in the hook's environment, tells it from the control's;
  - not-identifiable: neither does.

The worktree probe (`enterworktree-hooks-fire.json`): one interactive session,
run through a terminal multiplexer, made one Bash call, entered a git worktree
outside the repository's folder with `EnterWorktree`, made one Bash call inside,
left the worktree and made one more. The four hook inputs are fixtures under
`assets/seeded/hook-inputs/enterworktree-hooks-fire/`, with `CLAUDE_PROJECT_DIR`
beside the two variables the handoff fixtures hold. The record lists the fields
of each hook input and says, per call, whether `cwd` and `CLAUDE_PROJECT_DIR`
named the repository's folder or the worktree. Its outcome values:

  - hooks-fire: the hook ran on the call inside the worktree, and its input is a
    fixture;
  - hooks-silent: it did not run on that call; such a record has no fixture of it.

The Stop-input probes (`stop-input-interactive.json`,
`stop-input-floor-version.json`): the `Stop`, `SubagentStart` and
`SubagentStop` inputs seen when a subagent, a workflow agent and a child
`claude -p` session finish, on the interactive terminal CLI of the version the
round ran on, run through a terminal multiplexer, and in `claude -p` sessions
on the 2.1.295 floor installed into a throwaway folder. Each input is a fixture
under `assets/seeded/hook-inputs/stop-input-interactive/` or
`stop-input-floor-version/`, the hook's stdin itself, with an env fixture
beside it that holds `CLAUDE_PID`, `CLAUDE_CODE_SESSION_ID`,
`CLAUDE_PROJECT_DIR` and the `claude` process's start time. The same steps run
as `claude -p` sessions of the interactive record's version are its
`print_mode_cell`, whose fixtures sit in the `print-mode/` subfolder; they are
extra evidence, apart from the interactive set. A record lists its events
(fixture, hook event, scenario, session, turn, and whether the input carries
`agent_id` and `agent_type`) and its scenarios with the counts their events
show and how many Stop inputs the round saw in each scenario's steps, every
one of which the scenario holds, how many `SubagentStart` and `SubagentStop`
inputs the round saw, the Stops of the turns a background job's notification
alone started, the model and effort of each role, each workflow agent's token
figure in the run record against its transcript's last request, the
transcripts' entry types and how many of their timestamps run backwards. The
floor record names every transcript parameter it checked 2.1.295 against and
those 2.1.295 cannot give, and what `claude -p` cannot exercise apart from
them; the interactive record and its print-mode cell name no parameter their
version cannot give. Its outcome values:

  - stop_agent_id: absent, no Stop input the round saw carried an `agent_id`;
    present, at least one did;
  - child_stop_session_id: own, the child session's Stop carried the child's
    own `session_id`, unlike its parent's and equal to the child's
    `SessionStart`'s; parent, it carried its parent's; no-stop, the child
    session fired no Stop.

The child's Stop is the Stop whose env fixture shows the `CLAUDE_PID` of the
child's `SessionStart`.

The transcript shapes (`assets/seeded/transcript-shapes/<version>/`): the
round's transcripts, built with invented values in Claude Code's own layout,
one folder per version: each session's transcript, its subagents' transcripts
and meta files, its workflow run record and its workflow agents' transcripts
and meta files, the print-mode cell's under `print-mode/`. An `index.json` per
version names, per cell, its files; each parameter's files and entries, by
uuid, or by line for an entry that has none; the entries stamped earlier than
the entry before them; the entries whose parent was left out; the run
record's token figures against its agents' last requests; the Stop input of
each turn a background job's notification alone started; and the entry types,
attachment types and files left out, with why. Each cell of a Stop-input
record names, for each of the twelve parameters, its fixtures, whether its
version gave it and the evidence, and only the floor record names those
2.1.295 cannot give, for which its index then names no fixture. The shape
check is one case per parameter, run on every cell of both versions, and reads
the parameter's entries for what it needs: an answered Agent call beside a
subagent transcript and its meta file; a Workflow call, its run record, and
two agents whose times overlap by the record and by their transcripts;
answered Edit and Write calls; an answered Skill call; a wait tool call or a
poll loop; a Bash call and its result, both stamped; a Bash call of an
invented tool and a connected server's tool call; a hook entry that took a
second or more and a call a hook refused, an errored result whose permission
decision is a hook's reject; for each source of the cell's `SessionStart`
inputs, which are the sources the record says the hook ran for, a
session-start hook entry beside the injected context, the instructions files
and the skill and agent listings, resume aside, which writes none; for each
role, an assistant entry of a file of that role with its model and effort, the
main session's transcripts and the child session's told apart by the session
ids of their hook inputs; a Read call of a memory file and an instructions
load; and each notification turn's user entry, which begins with the
task-notification tag, with the Stop input of the same prompt, those Stops
being the record's. Each case also reads each entry's version against its
folder, the run record beside the transcripts, and the record's entry types,
out-of-order count and token figures against the fixtures and the index.

The check by value over every fixture of the round (the hook inputs of each
of its probes and the transcript shapes) and the free text of its records:
every key and every string is a Claude Code key or value, an id or time key of
the invented list, a value of one of its sections, or matched whole by one of
its patterns or text patterns; the suite's scan finds in them no unlisted path
or address and no id-, time- or epoch-shaped value, numbers among them, that no
pattern matches; no absolute path stands inside a longer string (a shell
command is read word by word, as the round's calls are, and a word that is a
whole absolute path is a path value on the list; a closing tag of Claude
Code's markup, the slash command a command tag names and a path under a
variable are no paths); each transcript's timestamps parse, and the entries
stamped earlier than the one before them are those its index lists; each tool
result finds its call earlier in its file; each workflow agent's run-record
figure lies between its last request's context (input, cache-creation and
cache-read tokens) and that context plus the request's output tokens, and the
run's total is the sum of its agents' figures; each index holds only the keys
it declares (its cells, their files, parameters, entries, out-of-order and
dangling entries, token figures and notification Stop inputs, and what it left
out, by type name on the Claude Code list or by a declared kind of file), and
its reasons are free text. Every string of a record of the round, its
print-mode cell's included, holds no absolute path and no id- or time-shaped
value that no pattern matches; a kernel call is read word by word. The round's
capture folders must hold fixtures for the check to read.

The twelve record checks read the record alone. The fixture checks read the
fixtures, their record and the two lists of the capture rule. The outcome
checks read the records and their fixtures; the test of the outcome across
`/clear` also runs the capture rule's check by value over its two fixtures and
its record, the test of the handoff and walk outcomes over the walk record,
the test of the Stop-input outcomes over both records and every fixture of
their two folders, and the tests of the agent-id, the moved-folder, the
resumed-session, the message-target, the teammate and the worktree outcomes over
their own record and fixtures, the message-target one over the teammate fixtures
too. The shape check reads both Stop-input records, the
transcript shapes and the Stop inputs; the check by value reads every fixture
and every record of the round.

The capture rule's check by value, read for a probe record and its fixtures:
every key is one of the record's own keys declared below; a mode, a tool name
and the Claude Code version are on the Claude Code list; each shell word of a
rule's entry or of a call is a path on the invented list, a kernel flag, the
probe script's `--cell` option or an invented cell label; the record's free
text (observed, setup, steps, observations and what each outcome value means)
holds no absolute path, no address, and no id- or time-shaped value that no
pattern of the invented list matches. A process name in a chain is one of the
invented list's process names, or `claude`, on the Claude Code list. In a
hook-input fixture every key is one of the fixture's own three or a key name on
the Claude Code list, and a teammate fixture has one more of its own, which says
whether the teams variable was in the hook's environment; a path is on the
invented list; an id (`session_id`,
`prompt_id`, `tool_use_id`, `CLAUDE_PID`, `CLAUDE_CODE_SESSION_ID`) matches a
pattern of the invented list; a version, a mode, a hook event, a tool name and
an effort level are on the Claude Code list; the tool call's command is read as
a call, and its description as free text. A Stop-input fixture and its env
fixture are read as any capture of a round is: every key is a key name on the
Claude Code list or an id or time key of the invented list; every string is a
Claude Code value, or a path, a name, a text or a process name on the invented
list, or matches whole a pattern of the invented list, its text patterns
included; no absolute path stands inside a longer string. Every string of a
Stop-input record is free text in the sense above, and its versions, hook
events, sources, models, effort levels and entry types are on the Claude Code
list. The suite's invented-data scan of `test_test_discipline.py` runs over
every record and fixture as well, so the two read the lists the same way, and
it checks that every id-, time- or epoch-shaped value, process ids and start
times among them, matches a pattern of the invented list.

Each case whose id starts with `seeded` reads a copy of a record or a fixture
with one thing wrong, and must be refused with the problem it names.

Stdlib + pytest only.
"""

from __future__ import annotations

import copy
import functools
import importlib.util
import json
import re
import shlex
from datetime import datetime
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
_REPO_ROOT = _TESTS.parents[3]
_PROBES = _TESTS / "fixtures" / "probes"
_ALLOW_RECORD = _PROBES / "allowlist-absolute-path-rule.json"
_ALLOW_FORMS = _PROBES / "allowlist-absolute-path-rule-forms.json"

_MODES = ("default", "acceptEdits")
_CELLS = ("bare", "quoted")
_MATCHES = "matches-without-prompt"
_OUTCOMES = (_MATCHES, "prompts", "no-match")
_PLATFORM = "linux"
_KERNEL_FLAGS = ["-I", "-S", "-B"]
_RULE = re.compile(r"^Bash\((?P<entry>.+):\*\)$")
_INTERPRETER = re.compile(r"^python3(?:\.\d+)?$")
_VERSION = re.compile(r"^\d+\.\d+\.\d+$")

_RECORD_KEYS = {
    "observed",
    "claude_code_version",
    "platform",
    "setup",
    "steps",
    "observations",
    "outcome_values",
    "cells",
    "outcome",
    "left_under_claude_folder",
}
_CELL_KEYS = {"mode", "cell", "rule", "call", "control_asked", "asked", "outcome"}
_FIXTURE_KEYS = {"forms"}
_FORM_KEYS = {"mode", "cell", "rule", "call"}
_PROBE_WORDS = {*_KERNEL_FLAGS, "--cell"}
_LABEL = re.compile(r"^sample-(?:default|acceptedits)-(?:bare|quoted)$")
_FREE_TEXT = ("observed", "setup", "steps", "observations")

_SEEDED = _TESTS.parents[1] / "assets" / "seeded"
_INVENTED_LIST = _SEEDED / "invented-values.json"
_CLAUDE_CODE_LIST = _SEEDED / "claude-code-values.json"
_HANDOFF_RECORD = _PROBES / "first-launch-hook-handoff.json"
_HANDOFF_INPUTS = _SEEDED / "hook-inputs" / "first-launch-hook-handoff"
_WALK_RECORD = _PROBES / "process-walk-linux.json"
_CLEAR_RECORD = _PROBES / "claude-pid-across-clear.json"
_CLEAR_INPUTS = _SEEDED / "hook-inputs" / "claude-pid-across-clear"

_FLOOR = "2.1.295"
_CLAUDE = "claude"
_FIRED = "fired"
_HANDOFF_OUTCOMES = (_FIRED, "not-fired")
_FOUND = "ancestor-found"
_NO_ANCESTOR = "no-ancestor"
_WALK_OUTCOMES = (_FOUND, _NO_ANCESTOR)
_SAME_PID = "same-pid"
_CLEAR_OUTCOMES = (_SAME_PID, "pid-changed")
_CLEAR_SIDES = {"before_clear": "before-clear.json", "after_clear": "after-clear.json"}
_PID = re.compile(r"^\d+$")
_RUN_LABEL = re.compile(r"^sample-(?:(?:current|floor)-(?:default|acceptedits)|across-clear)$")

_RUN_RECORD_KEYS = {
    "observed",
    "claude_code_version",
    "floor_version",
    "platform",
    "setup",
    "steps",
    "observations",
    "outcome_values",
    "cells",
    "outcome",
    "left_under_claude_folder",
}
_HANDOFF_CELL_KEYS = {"claude_code_version", "mode", "fired", "hook_input_fields", "claude_pid", "ancestor_found", "outcome"}
_WALK_CELL_KEYS = {"claude_code_version", "mode", "call", "kernel_flags_in_effect", "claude_pid", "chain", "ancestor", "outcome"}
_PROCESS_KEYS = {"pid", "name", "start_time"}
_CLEAR_RECORD_KEYS = {
    "observed",
    "claude_code_version",
    "platform",
    "mode",
    "interactive",
    "through_terminal_multiplexer",
    "setup",
    "steps",
    "observations",
    "outcome_values",
    "before_clear",
    "after_clear",
    "outcome",
    "left_under_claude_folder",
}
_CLEAR_SIDE_KEYS = {"claude_pid", "session_id", "claude_code_session_id", "claude_start_time"}
_HOOK_FIXTURE_KEYS = {"claude_code_version", "hook_environment", "hook_input"}
# A teammate fixture says besides whether the variable that turns agent teams on was in the hook's environment.
_TEAMMATE_FIXTURE_KEYS = {*_HOOK_FIXTURE_KEYS, "teams_variable_in_environment"}
_HOOK_PATH_KEYS = {"cwd", "transcript_path", "scratchpad_dir"}
_HOOK_ID_KEYS = {"session_id", "prompt_id", "tool_use_id", "CLAUDE_PID", "CLAUDE_CODE_SESSION_ID"}
_HOOK_LISTED_VALUE_KEYS = {"permission_mode", "hook_event_name", "tool_name", "level"}

_STOP_INTERACTIVE_RECORD = _PROBES / "stop-input-interactive.json"
_STOP_FLOOR_RECORD = _PROBES / "stop-input-floor-version.json"
_STOP_INTERACTIVE_INPUTS = _SEEDED / "hook-inputs" / "stop-input-interactive"
_STOP_FLOOR_INPUTS = _SEEDED / "hook-inputs" / "stop-input-floor-version"
_PRINT_CELL = "print_mode_cell"
_STOP_OUTCOME_VALUES = {"stop_agent_id": ("absent", "present"), "child_stop_session_id": ("own", "parent", "no-stop")}
_STOP_EVENTS = ("Stop", "SubagentStart", "SubagentStop", "SessionStart")
_AGENT_EVENTS = ("SubagentStart", "SubagentStop")
_TURNS = ("typed", "notification", "slash-command", "none")
_SESSIONS = ("main", "after-clear", "child")
_ROLES = ("main", "subagent", "workflow-agent", "child-session")
_RELATIONS = ("equal", "last-request-context", "none")
_PROMPT_SUBMIT_ANSWERS = ("fires with the notification text", "does not fire")
_PARAMETERS = (
    "subagent",
    "workflow-two-agents-overlapping",
    "edit-and-write",
    "skill",
    "wait-or-poll",
    "bash-with-timing",
    "optional-tool-command",
    "slow-hook-and-deny-hook",
    "session-start-injection-by-source",
    "model-and-effort-per-role",
    "memory-read-and-instructions-load",
    "notification-only-turn",
)
_STOP_CELL_KEYS = {
    "scenarios",
    "events",
    "agent_events_seen",
    "outcome",
    "notification_turns",
    "session_start_sources",
    "model_and_effort",
    "token_cross_check",
    "entry_types",
    "timestamp_order",
    "transcript_shapes",
}
_STOP_RECORD_KEYS = {
    *_STOP_CELL_KEYS,
    "observed",
    "claude_code_version",
    "platform",
    "surface",
    "interactive",
    "setup",
    "steps",
    "observations",
    "outcome_values",
    "turn_values",
    "session_values",
    "effort_statement",
    "left_under_claude_folder",
}
_INTERACTIVE_RECORD_KEYS = {*_STOP_RECORD_KEYS, "through_terminal_multiplexer", _PRINT_CELL}
_FLOOR_RECORD_KEYS = {*_STOP_RECORD_KEYS, "installed_into_throwaway_folder", "cannot_give", "cannot_give_checked", "not_exercisable_under_p"}
_FLOOR_ONLY_KEYS = ("cannot_give", "cannot_give_checked")
_PRINT_CELL_KEYS = {*_STOP_CELL_KEYS, "surface", "interactive", "setup"}
_STOP_EVENT_KEYS = {"fixture", "env", "hook_event_name", "scenario", "session", "carries_agent_id", "carries_agent_type", "turn", "source"}
_SCENARIO_KEYS = {"scenario", "finished", "main_stops", "agent_finishes", "child_stops", "stops_seen", "events"}
_SCENARIO_COUNTS = ("main_stops", "agent_finishes", "child_stops")


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _load_discipline():
    """The invented-data scan of `test_test_discipline.py`, loaded once under a name of its own."""
    spec = importlib.util.spec_from_file_location("ucg_probe_records_discipline", _TESTS / "test_test_discipline.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_DISCIPLINE = _load_discipline()


def _entry(rule) -> str | None:
    match = _RULE.match(rule) if isinstance(rule, str) else None
    return match.group("entry") if match else None


def _shape_problems(where: str, name, rule, call) -> list[str]:
    """What keeps a rule and its call from the form the story names for the cell."""
    entry = _entry(rule)
    if entry is None:
        return [f"{where}: the rule is not a Bash(<entry>:*) rule"]
    try:
        words = shlex.split(entry)
    except ValueError:
        return [f"{where}: the rule's entry does not split into shell words"]
    if len(words) != 4 or words[1:] != _KERNEL_FLAGS:
        return [f"{where}: the rule's entry is not an interpreter followed by -I -S -B"]
    first = words[0]
    problems = []
    if not first.startswith("/") or not _INTERPRETER.match(first.rsplit("/", 1)[-1]):
        problems.append(f"{where}: the rule's first word is not an absolute interpreter path")
    if name == "bare":
        if shlex.quote(first) != first or entry != f"{first} -I -S -B":
            problems.append(f"{where}: the bare rule's first word is quoted or needs quoting")
    elif name == "quoted":
        if " " not in first or entry != f"{shlex.quote(first)} -I -S -B":
            problems.append(f"{where}: the quoted rule's first word is not a single-quoted path that holds a space")
    else:
        problems.append(f"{where}: the cell {name!r} is neither bare nor quoted")
    call = call if isinstance(call, str) else ""
    try:
        call_words = shlex.split(call)
    except ValueError:
        call_words = []
    if not call.startswith(entry + " ") or call_words[:4] != words or len(call_words) < 5 or not call_words[4].startswith("/"):
        problems.append(f"{where}: the call is not the kernel-form call its rule names, with a script after the flags")
    return problems


# ---------------------------------------------------------------------------
# The record is complete
# ---------------------------------------------------------------------------


def _common_problems(record: dict, outcomes) -> list[str]:
    """What every probe record holds: the version, the platform, the text, what each outcome value means, an empty listing."""
    problems = []
    version = record.get("claude_code_version")
    if not isinstance(version, str) or not _VERSION.match(version):
        problems.append("the record names no Claude Code version")
    if record.get("platform") != _PLATFORM:
        problems.append(f"the record's platform is not this machine's, {_PLATFORM}")
    for key in ("observed", "setup"):
        if not isinstance(record.get(key), str) or not record[key].strip():
            problems.append(f"the record has no {key}")
    for key in ("steps", "observations"):
        value = record.get(key)
        if not isinstance(value, list) or not value or not all(isinstance(item, str) and item.strip() for item in value):
            problems.append(f"the record has no {key}")
    if sorted(record.get("outcome_values") or {}) != sorted(outcomes):
        problems.append("the record does not say what each outcome value means")
    listing = record.get("left_under_claude_folder")
    if not isinstance(listing, list):
        problems.append("the record has no listing of what the round left under the Claude folder")
    elif listing:
        problems.append(f"the round left {len(listing)} item(s) under the Claude folder")
    return problems


def _record_problems(record: dict) -> list[str]:
    """What the record lacks that the allow-rule story needs from it."""
    problems = _common_problems(record, _OUTCOMES)
    cells = record.get("cells")
    if not isinstance(cells, list):
        problems.append("the record has no cells")
        cells = []
    seen = {}
    for cell in cells:
        key = (cell.get("mode"), cell.get("cell"))
        where = f"the cell {key[1]} in {key[0]} mode"
        if key in seen:
            problems.append(f"{where} is recorded twice")
        seen[key] = cell
        for field in ("control_asked", "asked"):
            if not isinstance(cell.get(field), bool):
                problems.append(f"{where} does not say whether Claude Code asked ({field})")
        if cell.get("control_asked") is False:
            problems.append(f"{where}: the control ran without asking, so something else approved the call")
        problems.extend(_shape_problems(where, key[1], cell.get("rule"), cell.get("call")))
    for mode in _MODES:
        for name in _CELLS:
            if (mode, name) not in seen:
                problems.append(f"the record has no cell for {name} in {mode} mode")
    return problems


def _cell(record: dict, mode: str, name: str) -> dict:
    return next(cell for cell in record["cells"] if (cell["mode"], cell["cell"]) == (mode, name))


def _without(key: str):
    def change(record: dict) -> None:
        del record[key]

    return change


def _drop_cell(record: dict) -> None:
    record["cells"].remove(_cell(record, "acceptEdits", "quoted"))


def _left_behind(record: dict) -> None:
    record["left_under_claude_folder"] = ["projects/sample-project/00000000-0000-4000-8000-000000000001.jsonl"]


def _control_ran(record: dict) -> None:
    _cell(record, "default", "bare")["control_asked"] = False


def _other_platform(record: dict) -> None:
    record["platform"] = "darwin"


_QUOTED_START = "'/opt/sample python/bin/python3'"


def _double_quoted(text: str) -> str:
    return text.replace(_QUOTED_START, '"/opt/sample python/bin/python3"')


def _no_space(text: str) -> str:
    return text.replace(_QUOTED_START, "/opt/sample-python/lib/python3.11/bin/python3.11")


def _requote(change):
    def seeded(record: dict) -> None:
        for mode in _MODES:
            cell = _cell(record, mode, "quoted")
            cell["rule"], cell["call"] = change(cell["rule"]), change(cell["call"])

    return seeded


def _bare_relative(record: dict) -> None:
    for mode in _MODES:
        cell = _cell(record, mode, "bare")
        cell["rule"] = cell["rule"].replace("/opt/sample-python/bin/python3.11", "python3.11")
        cell["call"] = cell["call"].replace("/opt/sample-python/bin/python3.11", "python3.11")


_RECORD_SEEDS = {
    "seeded-version-missing": (_without("claude_code_version"), "names no Claude Code version"),
    "seeded-platform-not-this-machine": (_other_platform, "platform is not this machine's"),
    "seeded-steps-missing": (_without("steps"), "the record has no steps"),
    "seeded-cell-missing": (_drop_cell, "no cell for quoted in acceptEdits mode"),
    "seeded-claude-folder-listing-not-empty": (_left_behind, "left 1 item(s) under the Claude folder"),
    "seeded-control-ran-without-asking": (_control_ran, "the control ran without asking"),
    "seeded-quoted-cell-double-quoted": (_requote(_double_quoted), "not a single-quoted path that holds a space"),
    "seeded-quoted-cell-holds-no-space": (_requote(_no_space), "not a single-quoted path that holds a space"),
    "seeded-bare-cell-first-word-relative": (_bare_relative, "first word is not an absolute interpreter path"),
}


@pytest.mark.parametrize("case", [None, *_RECORD_SEEDS], ids=lambda case: case or "real-record")
def test_allowlist_rule_record_complete(case):
    record = _load(_ALLOW_RECORD)
    if case is None:
        assert _record_problems(record) == []
        return
    change, expect = _RECORD_SEEDS[case]
    seeded = copy.deepcopy(record)
    change(seeded)
    problems = _record_problems(seeded)
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# Each matching rule form is a fixture in the kernel start form, with invented values
# ---------------------------------------------------------------------------


def _form_problems(fixture: dict, record: dict) -> list[str]:
    """What keeps the fixture from holding each matching form, in the form the launch writes for the kernel start."""
    forms = fixture.get("forms")
    if not isinstance(forms, list) or not forms:
        return ["the fixture holds no rule form"]
    problems = []
    for form in forms:
        where = f"the {form.get('cell')} form in {form.get('mode')} mode"
        problems.extend(_shape_problems(where, form.get("cell"), form.get("rule"), form.get("call")))
    fields = ("mode", "cell", "rule", "call")
    held = {tuple(form.get(key) for key in fields) for form in forms}
    matching = {tuple(cell.get(key) for key in fields) for cell in record.get("cells", []) if cell.get("outcome") == _MATCHES}
    problems.extend(f"a form the record shows matching is not in the fixture: {item[1]} in {item[0]} mode" for item in sorted(matching - held))
    problems.extend(f"a form in the fixture is not one the record shows matching: {item[1]} in {item[0]} mode" for item in sorted(held - matching))
    return problems


def _command_problems(where: str, command, lists, label=_LABEL) -> list[str]:
    """Each shell word of a rule's entry or of a call is on a list, or is one of the probe's own words."""
    if not isinstance(command, str):
        return []
    try:
        words = shlex.split(_entry(command) or command)
    except ValueError:
        return [f"{where}: does not split into shell words"]
    problems = []
    for word in words:
        if word.startswith(("/", "~", "\\")) or re.match(r"^[A-Za-z]:[\\/]", word):
            if word not in lists.listed["path"]:
                problems.append(f"{where}: the path {word!r} is in neither list")
        elif word not in _PROBE_WORDS and not label.match(word):
            problems.append(f"{where}: the word {word!r} is in neither list")
    return problems


def _free_text_problems(where: str, text, lists) -> list[str]:
    """Free text holds no absolute path, no address, and no id- or time-shaped value that no pattern matches."""
    if not isinstance(text, str):
        return []
    d = _DISCIPLINE
    problems = [f"{where}: holds the absolute path {token!r}" for token in d._PATH.findall(text) if re.search(r"[A-Za-z0-9]", token)]
    problems.extend(f"{where}: holds the address {token!r}" for pattern in (d._URL, d._MAIL) for token in pattern.findall(text))
    shaped = [*d._TIME.findall(text), *d._UUID.findall(text), *d._HEX.findall(text)]
    problems.extend(f"{where}: holds the id- or time-shaped value {token!r}" for token in shaped if not lists.matches(token))
    return problems


def _by_value_problems(record: dict, fixture: dict) -> list[str]:
    """The capture rule's check by value over the fixture and the record, its free text included."""
    d = _DISCIPLINE
    lists = d._Lists(_REPO_ROOT)
    problems = [f"record: the key {key!r} is in no list" for key in record if key not in _RECORD_KEYS]
    problems.extend(f"fixture: the key {key!r} is in no list" for key in fixture if key not in _FIXTURE_KEYS)
    if "Bash" not in lists.claude_code:
        problems.append("the tool name Bash is not on the Claude Code list")
    items = [("record cell", cell, _CELL_KEYS) for cell in record.get("cells", [])]
    items += [("fixture form", form, _FORM_KEYS) for form in fixture.get("forms", [])]
    for where, item, keys in items:
        problems.extend(f"{where}: the key {key!r} is in no list" for key in item if key not in keys)
        if item.get("mode") not in lists.claude_code:
            problems.append(f"{where}: the mode {item.get('mode')!r} is not on the Claude Code list")
        if item.get("cell") not in _CELLS:
            problems.append(f"{where}: the cell {item.get('cell')!r} is in no list")
        for field in ("rule", "call"):
            problems.extend(_command_problems(f"{where} {field}", item.get(field), lists))
    if record.get("claude_code_version") not in lists.claude_code:
        problems.append(f"record: the version {record.get('claude_code_version')!r} is not on the Claude Code list")
    for key in _FREE_TEXT:
        for _, value in d._pairs(record.get(key), key):
            problems.extend(_free_text_problems(f"record {key}", value, lists))
    for value in (record.get("outcome_values") or {}).values():
        problems.extend(_free_text_problems("record outcome_values", value, lists))
    for name, document in (("fixture", fixture), ("record", record)):
        for key, value in d._pairs(document):
            problems.extend(f"{name}: {problem}" for problem in d._value_problems(key, value, lists, capture=False))
    return problems


def _first_form(fixture: dict) -> dict:
    return fixture["forms"][0]


def _real_path_in_fixture(fixture: dict) -> None:
    form = _first_form(fixture)
    form["call"] = form["call"].replace("/opt/sample-skill/", "/home/sample-user/.claude/skills/")


def _first_word_relative(fixture: dict) -> None:
    form = _first_form(fixture)
    form["rule"] = form["rule"].replace("/opt/sample-python/bin/python3.11", "python3.11")
    form["call"] = form["call"].replace("/opt/sample-python/bin/python3.11", "python3.11")


def _flags_out_of_order(fixture: dict) -> None:
    form = _first_form(fixture)
    form["rule"] = form["rule"].replace(" -I -S -B", " -S -I -B")
    form["call"] = form["call"].replace(" -I -S -B", " -S -I -B")


def _quoted_form_double_quoted(fixture: dict) -> None:
    form = next(form for form in fixture["forms"] if form["cell"] == "quoted")
    form["rule"], form["call"] = _double_quoted(form["rule"]), _double_quoted(form["call"])


def _matching_form_dropped(fixture: dict) -> None:
    fixture["forms"].pop()


def _unlisted_word(fixture: dict) -> None:
    _first_form(fixture)["call"] += " --verbose"


def _undeclared_key(fixture: dict) -> None:
    _first_form(fixture)["note"] = "sample"


def _listed_path_in_free_text(record: dict) -> None:
    record["setup"] += " The interpreter was /opt/sample-python/bin/python3.11."


_FORM_SEEDS = {
    "seeded-fixture-holds-a-real-looking-path": ("fixture", _real_path_in_fixture, "'/home/sample-user/.claude/skills/"),
    "seeded-first-word-not-absolute": ("fixture", _first_word_relative, "first word is not an absolute interpreter path"),
    "seeded-kernel-flags-out-of-order": ("fixture", _flags_out_of_order, "not an interpreter followed by -I -S -B"),
    "seeded-quoted-form-double-quoted": ("fixture", _quoted_form_double_quoted, "not a single-quoted path that holds a space"),
    "seeded-fixture-lacks-a-matching-form": ("fixture", _matching_form_dropped, "a form the record shows matching is not in the fixture"),
    "seeded-call-word-in-neither-list": ("fixture", _unlisted_word, "the word '--verbose' is in neither list"),
    "seeded-fixture-key-in-no-list": ("fixture", _undeclared_key, "the key 'note' is in no list"),
    "seeded-record-free-text-holds-a-path": ("record", _listed_path_in_free_text, "record setup: holds the absolute path"),
}


@pytest.mark.parametrize("case", [None, *_FORM_SEEDS], ids=lambda case: case or "real-fixture")
def test_allowlist_rule_matching_fixture(case):
    record = _load(_ALLOW_RECORD)
    fixture = _load(_ALLOW_FORMS)
    if case is None:
        assert _form_problems(fixture, record) == []
        assert _by_value_problems(record, fixture) == []
        return
    target, change, expect = _FORM_SEEDS[case]
    if target == "fixture":
        fixture = copy.deepcopy(fixture)
        change(fixture)
    else:
        record = copy.deepcopy(record)
        change(record)
    problems = _form_problems(fixture, record) + _by_value_problems(record, fixture)
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# The outcome is stated per mode and per cell, equal to what the fixture shows
# ---------------------------------------------------------------------------


def _outcome_problems(record: dict, fixture: dict) -> list[str]:
    outcome = record.get("outcome")
    if not isinstance(outcome, dict):
        return ["the record has no outcome"]
    problems = []
    shown = {(form.get("mode"), form.get("cell"), form.get("rule")) for form in fixture.get("forms", [])}
    cells = {(cell.get("mode"), cell.get("cell")): cell for cell in record.get("cells", [])}
    for mode in _MODES:
        for name in _CELLS:
            where = f"the outcome for {name} in {mode} mode"
            stated = (outcome.get(mode) or {}).get(name)
            if stated not in _OUTCOMES:
                problems.append(f"{where} is not one of {_OUTCOMES}: {stated!r}")
                continue
            cell = cells.get((mode, name))
            if cell is None:
                problems.append(f"the record has no cell for {name} in {mode} mode")
                continue
            if cell.get("outcome") != stated:
                problems.append(f"{where} differs from its cell's")
            if (stated == _MATCHES) == cell.get("asked"):
                problems.append(f"{where} disagrees with whether Claude Code asked")
            if (stated == _MATCHES) != ((mode, name, cell.get("rule")) in shown):
                problems.append(f"{where} disagrees with the fixture")
    return problems


def _prompts_in_record(record: dict) -> None:
    """The quoted cell asked in acceptEdits mode, recorded consistently, while the fixture still shows it matching."""
    record["outcome"]["acceptEdits"]["quoted"] = "prompts"
    cell = _cell(record, "acceptEdits", "quoted")
    cell["outcome"], cell["asked"] = "prompts", True


def _outcome_off_its_cell(record: dict) -> None:
    record["outcome"]["acceptEdits"]["quoted"] = "prompts"


def _outcome_not_a_value(record: dict) -> None:
    record["outcome"]["default"]["bare"] = "matched"


_OUTCOME_SEEDS = {
    "seeded-outcome-disagrees-with-fixture": (_prompts_in_record, "the outcome for quoted in acceptEdits mode disagrees with the fixture"),
    "seeded-outcome-differs-from-its-cell": (_outcome_off_its_cell, "the outcome for quoted in acceptEdits mode differs from its cell's"),
    "seeded-outcome-not-a-value": (_outcome_not_a_value, "the outcome for bare in default mode is not one of"),
}


@pytest.mark.parametrize("case", [None, *_OUTCOME_SEEDS], ids=lambda case: case or "real-record")
def test_allowlist_rule_outcome_stated(case):
    record = _load(_ALLOW_RECORD)
    fixture = _load(_ALLOW_FORMS)
    if case is None:
        assert _outcome_problems(record, fixture) == []
        return
    change, expect = _OUTCOME_SEEDS[case]
    seeded = copy.deepcopy(record)
    change(seeded)
    problems = _outcome_problems(seeded, fixture)
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# What the probes on the claude process share: cells per version and mode, the fixtures, the lists
# ---------------------------------------------------------------------------


def _versions(record: dict) -> list:
    """The version the round ran on, which the record names, then the floor."""
    return list(dict.fromkeys((record.get("claude_code_version"), _FLOOR)))


def _floor_problems(record: dict) -> list[str]:
    """The record names the floor, and a version the round ran on that is newer than it."""
    problems = []
    if record.get("floor_version") != _FLOOR:
        problems.append(f"the record does not name the {_FLOOR} floor")
    version = record.get("claude_code_version")
    if isinstance(version, str) and _VERSION.match(version):
        if tuple(map(int, version.split("."))) <= tuple(map(int, _FLOOR.split("."))):
            problems.append(f"the version the round ran on, {version}, is not newer than the {_FLOOR} floor")
    return problems


def _cell_problems(record: dict, check) -> list[str]:
    """One cell per version and mode, each read by `check`, none twice."""
    cells = record.get("cells")
    if not isinstance(cells, list):
        return ["the record has no cells"]
    problems = []
    seen = set()
    for cell in cells:
        key = (cell.get("claude_code_version"), cell.get("mode"))
        where = f"the cell for {key[0]} in {key[1]} mode"
        if key in seen:
            problems.append(f"{where} is recorded twice")
        seen.add(key)
        problems.extend(check(where, cell))
    for version in _versions(record):
        for mode in _MODES:
            if (version, mode) not in seen:
                problems.append(f"the record has no cell for {version} in {mode} mode")
    return problems


def _by_version_and_mode(record: dict) -> dict:
    return {(cell.get("claude_code_version"), cell.get("mode")): cell for cell in record.get("cells") or []}


def _run_cell(record: dict, version: str, mode: str) -> dict:
    return _by_version_and_mode(record)[(version, mode)]


def _hook_fixtures(folder: Path) -> dict:
    """The hook-input fixtures of one probe, by file name."""
    return {path.name: _load(path) for path in sorted(folder.glob("*.json"))}


def _fixture_cell(fixture: dict) -> tuple:
    hook = fixture.get("hook_input") if isinstance(fixture.get("hook_input"), dict) else {}
    return fixture.get("claude_code_version"), hook.get("permission_mode")


def _hook_pid(fixture: dict):
    environment = fixture.get("hook_environment")
    return environment.get("CLAUDE_PID") if isinstance(environment, dict) else None


def _claude_code_list() -> tuple[set, set]:
    """The key names and the values of the Claude Code list, apart."""
    data = _load(_CLAUDE_CODE_LIST)
    return set(data["keys"]), set(data["values"])


def _capture_problems(where: str, fixture: dict, lists) -> list[str]:
    """The capture rule's check by value over one hook-input fixture."""
    d = _DISCIPLINE
    keys, values = _claude_code_list()
    problems = [f"{where}: the key {key!r} is in no list" for key in fixture if key not in _HOOK_FIXTURE_KEYS]
    if fixture.get("claude_code_version") not in values:
        problems.append(f"{where}: the version {fixture.get('claude_code_version')!r} is not on the Claude Code list")

    def visit(data) -> None:
        if not isinstance(data, dict):
            problems.append(f"{where}: {data!r} is not an object")
            return
        for key, value in data.items():
            if key not in keys:
                problems.append(f"{where}: the key {key!r} is in no list")
            elif isinstance(value, dict):
                visit(value)
            elif key in _HOOK_PATH_KEYS:
                if value not in lists.listed["path"]:
                    problems.append(f"{where}: the path {value!r} is in neither list")
            elif key in _HOOK_ID_KEYS:
                if not isinstance(value, str) or not lists.matches(value):
                    problems.append(f"{where}: the {key} {value!r} matches no pattern of the invented list")
            elif key in _HOOK_LISTED_VALUE_KEYS:
                if value not in values:
                    problems.append(f"{where}: the {key} {value!r} is not on the Claude Code list")
            elif key == "command":
                problems.extend(_command_problems(f"{where} command", value, lists, _RUN_LABEL))
            elif key == "description":
                problems.extend(_free_text_problems(f"{where} description", value, lists))
            else:
                problems.append(f"{where}: the value under {key!r} is in no list")

    visit(fixture.get("hook_environment"))
    visit(fixture.get("hook_input"))
    for key, value in d._pairs(fixture):
        problems.extend(f"{where}: {problem}" for problem in d._value_problems(key, value, lists, capture=True))
    return problems


def _record_value_problems(name: str, record: dict, keys: set, lists) -> list[str]:
    """A record's own keys, its free text, and the suite's scan over its values."""
    d = _DISCIPLINE
    problems = [f"{name}: the key {key!r} is in no list" for key in record if key not in keys]
    for key in _FREE_TEXT:
        for _, value in d._pairs(record.get(key), key):
            problems.extend(_free_text_problems(f"{name} {key}", value, lists))
    for value in (record.get("outcome_values") or {}).values():
        problems.extend(_free_text_problems(f"{name} outcome_values", value, lists))
    for key, value in d._pairs(record):
        problems.extend(f"{name}: {problem}" for problem in d._value_problems(key, value, lists, capture=False))
    return problems


def _listed_cell_problems(name: str, record: dict, cell_keys: set, values: set) -> list[str]:
    """The versions and modes of a record by version and mode are on the Claude Code list, and its cells' keys are its own."""
    problems = []
    for key in ("claude_code_version", "floor_version"):
        if record.get(key) not in values:
            problems.append(f"{name}: the version {record.get(key)!r} is not on the Claude Code list")
    for cell in record.get("cells") or []:
        problems.extend(f"{name} cell: the key {key!r} is in no list" for key in cell if key not in cell_keys)
        for key in ("claude_code_version", "mode"):
            if cell.get(key) not in values:
                problems.append(f"{name} cell: the {key} {cell.get(key)!r} is not on the Claude Code list")
    outcome = record.get("outcome")
    for version, modes in (outcome if isinstance(outcome, dict) else {}).items():
        if version not in values:
            problems.append(f"{name} outcome: the version {version!r} is not on the Claude Code list")
        for mode in modes if isinstance(modes, dict) else {}:
            if mode not in values:
                problems.append(f"{name} outcome: the mode {mode!r} is not on the Claude Code list")
    return problems


def _left_behind_too(record: dict) -> None:
    record["left_under_claude_folder"] = ["projects/sample-project/00000000-0000-4000-8000-000000000001.jsonl"]


def _in_cell(version: str, mode: str, change):
    def seeded(record: dict) -> None:
        change(_run_cell(record, version, mode))

    return seeded


def _set(**values):
    def change(item: dict) -> None:
        item.update(values)

    return change


def _drop(*keys):
    def change(item: dict) -> None:
        for key in keys:
            del item[key]

    return change


def _drop_run_cell(version: str, mode: str):
    def seeded(record: dict) -> None:
        record["cells"].remove(_run_cell(record, version, mode))

    return seeded


def _twice(version: str, mode: str):
    def seeded(record: dict) -> None:
        record["cells"].append(copy.deepcopy(_run_cell(record, version, mode)))

    return seeded


def _round_on_the_floor(record: dict) -> None:
    """The record names the floor as the version the round ran on and keeps only the floor's cells."""
    record["claude_code_version"] = _FLOOR
    record["cells"] = [cell for cell in record["cells"] if cell["claude_code_version"] == _FLOOR]
    record["outcome"] = {_FLOOR: record["outcome"][_FLOOR]}


def _seeded_record(path: Path, change) -> dict:
    record = copy.deepcopy(_load(path))
    change(record)
    return record


# ---------------------------------------------------------------------------
# The handoff record is complete
# ---------------------------------------------------------------------------


def _handoff_cell(where: str, cell: dict) -> list[str]:
    fired = cell.get("fired")
    if not isinstance(fired, bool):
        return [f"{where} does not say whether the hook fired"]
    fields, pid, found = cell.get("hook_input_fields"), cell.get("claude_pid"), cell.get("ancestor_found")
    if not fired:
        if fields or pid is not None or found is not None:
            return [f"{where}: a hook that did not fire received no input and saw no CLAUDE_PID"]
        return []
    problems = []
    if not isinstance(fields, list) or not fields or not all(isinstance(field, str) and field for field in fields):
        problems.append(f"{where} does not list the hook-input fields the hook received")
    if not isinstance(pid, str) or not _PID.match(pid):
        problems.append(f"{where} does not give the value of CLAUDE_PID in the hook's environment")
    if not isinstance(found, bool):
        problems.append(f"{where} does not say whether the script that call started found an ancestor with that pid")
    return problems


def _handoff_record_problems(record: dict) -> list[str]:
    """What the handoff record lacks: per version and mode, whether the hook fired, what it received, the walk's answer."""
    problems = _common_problems(record, _HANDOFF_OUTCOMES) + _floor_problems(record)
    return problems + _cell_problems(record, _handoff_cell)


_HANDOFF_SEEDS = {
    "seeded-version-missing": (_without("claude_code_version"), "names no Claude Code version"),
    "seeded-floor-not-named": (_without("floor_version"), f"does not name the {_FLOOR} floor"),
    "seeded-round-ran-on-the-floor": (_round_on_the_floor, f"the version the round ran on, {_FLOOR}, is not newer than the {_FLOOR} floor"),
    "seeded-platform-not-this-machine": (_other_platform, "platform is not this machine's"),
    "seeded-steps-missing": (_without("steps"), "the record has no steps"),
    "seeded-floor-cell-missing": (_drop_run_cell(_FLOOR, "acceptEdits"), f"no cell for {_FLOOR} in acceptEdits mode"),
    "seeded-cell-recorded-twice": (_twice(_FLOOR, "default"), "is recorded twice"),
    "seeded-fired-not-stated": (_in_cell(_FLOOR, "default", _drop("fired")), "does not say whether the hook fired"),
    "seeded-fields-not-listed": (_in_cell(_FLOOR, "default", _set(hook_input_fields=[])), "does not list the hook-input fields"),
    "seeded-claude-pid-missing": (_in_cell(_FLOOR, "acceptEdits", _set(claude_pid=None)), "does not give the value of CLAUDE_PID"),
    "seeded-ancestor-not-stated": (_in_cell(_FLOOR, "acceptEdits", _drop("ancestor_found")), "does not say whether the script"),
    "seeded-not-fired-cell-with-input": (_in_cell(_FLOOR, "default", _set(fired=False)), "a hook that did not fire received no input"),
    "seeded-claude-folder-listing-not-empty": (_left_behind_too, "left 1 item(s) under the Claude folder"),
}


@pytest.mark.parametrize("case", [None, *_HANDOFF_SEEDS], ids=lambda case: case or "real-record")
def test_first_launch_handoff_record_complete(case):
    if case is None:
        assert _handoff_record_problems(_load(_HANDOFF_RECORD)) == []
        return
    change, expect = _HANDOFF_SEEDS[case]
    problems = _handoff_record_problems(_seeded_record(_HANDOFF_RECORD, change))
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# Each handoff hook input is a fixture that holds its ids, with invented values
# ---------------------------------------------------------------------------


def _handoff_field_problems(fixtures: dict, record: dict) -> list[str]:
    """Each fired cell's hook input is one fixture, holding session_id, tool_use_id, and the fields and CLAUDE_PID its cell gives."""
    if not fixtures:
        return ["no hook input of the handoff is a fixture"]
    problems = []
    cells = _by_version_and_mode(record)
    held = {}
    for name, fixture in sorted(fixtures.items()):
        held.setdefault(_fixture_cell(fixture), []).append(name)
    for (version, mode), cell in cells.items():
        if cell.get("fired") is True and (version, mode) not in held:
            problems.append(f"the hook input of the cell for {version} in {mode} mode is not a fixture")
    for (version, mode), names in sorted(held.items(), key=str):
        if len(names) > 1:
            problems.append(f"the fixtures {', '.join(names)} hold the hook input of one cell, for {version} in {mode} mode")
    for name, fixture in sorted(fixtures.items()):
        hook = fixture.get("hook_input") if isinstance(fixture.get("hook_input"), dict) else {}
        for field in ("session_id", "tool_use_id"):
            if not isinstance(hook.get(field), str) or not hook[field]:
                problems.append(f"{name}: the hook input holds no {field}")
        if not isinstance(_hook_pid(fixture), str):
            problems.append(f"{name}: the fixture holds no CLAUDE_PID from the hook's environment")
        version, mode = _fixture_cell(fixture)
        cell = cells.get((version, mode))
        if cell is None:
            problems.append(f"{name}: no cell of the record is for {version} in {mode} mode")
            continue
        if cell.get("hook_input_fields") != list(hook):
            problems.append(f"{name}: the hook-input fields differ from the ones the record lists")
        if cell.get("claude_pid") != _hook_pid(fixture):
            problems.append(f"{name}: the CLAUDE_PID differs from the one the record gives")
    return problems


def _handoff_by_value_problems(fixtures: dict, record: dict) -> list[str]:
    """The capture rule's check by value over the handoff fixtures and its record, the record's free text included."""
    if not fixtures:
        return ["the check by value read no fixture of the handoff"]
    lists = _DISCIPLINE._Lists(_REPO_ROOT)
    keys, values = _claude_code_list()
    problems = []
    for name, fixture in sorted(fixtures.items()):
        problems.extend(_capture_problems(name, fixture, lists))
    problems.extend(_record_value_problems("record", record, _RUN_RECORD_KEYS, lists))
    problems.extend(_listed_cell_problems("record", record, _HANDOFF_CELL_KEYS, values))
    for cell in record.get("cells") or []:
        for field in cell.get("hook_input_fields") or []:
            if field not in keys:
                problems.append(f"record cell: the hook-input field {field!r} is not on the Claude Code list")
    return problems


_FIRST = "claude-code-2.1.337-default.json"


def _in_fixture(name: str, change):
    def seeded(docs: dict) -> None:
        change(docs["fixtures"][name])

    return seeded


def _in_hook_input(name: str, change):
    return _in_fixture(name, lambda fixture: change(fixture["hook_input"]))


def _in_record(change):
    def seeded(docs: dict) -> None:
        change(docs["record"])

    return seeded


def _real_looking_cwd(hook: dict) -> None:
    hook["cwd"] = "/home/sample-user/probe-repository"


def _real_shaped_tool_use_id(hook: dict) -> None:
    hook["tool_use_id"] = "toolu_01Xq7RkWm3NvTz9LpBc2YdHs"


def _description_with_a_path(hook: dict) -> None:
    hook["tool_input"]["description"] += " in /srv/sample-unlisted"


def _unlisted_word_in_command(hook: dict) -> None:
    hook["tool_input"]["command"] += " --verbose"


def _drop_a_listed_field(record: dict) -> None:
    _run_cell(record, "2.1.337", "default")["hook_input_fields"].remove("prompt_id")


def _path_in_free_text(record: dict) -> None:
    record["setup"] += " The repository was /opt/sample-probe/handoff-current-default."


def _fired_cell_fixture_dropped(docs: dict) -> None:
    del docs["fixtures"]["claude-code-2.1.295-default.json"]


def _one_cell_twice(docs: dict) -> None:
    """The fixture of one fired cell replaced by a copy of another's: the count still matches the fired cells."""
    docs["fixtures"]["claude-code-2.1.337-acceptedits.json"] = copy.deepcopy(docs["fixtures"][_FIRST])


_HANDOFF_FIELD_SEEDS = {
    "seeded-fired-cell-has-no-fixture": (
        _fired_cell_fixture_dropped,
        "the hook input of the cell for 2.1.295 in default mode is not a fixture",
    ),
    "seeded-two-fixtures-for-one-cell": (_one_cell_twice, "hold the hook input of one cell, for 2.1.337 in default mode"),
    "seeded-fixture-copy-holds-a-real-looking-path": (
        _in_hook_input(_FIRST, _real_looking_cwd),
        "the path '/home/sample-user/probe-repository' is in neither list",
    ),
    "seeded-fixture-lacks-session-id": (_in_hook_input(_FIRST, _drop("session_id")), "the hook input holds no session_id"),
    "seeded-fixture-lacks-tool-use-id": (_in_hook_input(_FIRST, _drop("tool_use_id")), "the hook input holds no tool_use_id"),
    "seeded-tool-use-id-matches-no-pattern": (_in_hook_input(_FIRST, _real_shaped_tool_use_id), "the tool_use_id 'toolu_01Xq7"),
    "seeded-claude-pid-matches-no-pattern": (
        _in_fixture(_FIRST, lambda fixture: fixture["hook_environment"].update(CLAUDE_PID="31337")),
        "the CLAUDE_PID '31337' matches no pattern",
    ),
    "seeded-hook-input-key-in-no-list": (_in_hook_input(_FIRST, _set(note="sample")), "the key 'note' is in no list"),
    "seeded-description-holds-a-path": (_in_hook_input(_FIRST, _description_with_a_path), "description: holds the absolute path"),
    "seeded-command-word-in-neither-list": (_in_hook_input(_FIRST, _unlisted_word_in_command), "the word '--verbose' is in neither list"),
    "seeded-fields-differ-from-the-record": (_in_record(_drop_a_listed_field), "the hook-input fields differ from the ones the record lists"),
    "seeded-record-free-text-holds-a-path": (_in_record(_path_in_free_text), "record setup: holds the absolute path"),
}


@pytest.mark.parametrize("case", ["fields", "check-by-value", *_HANDOFF_FIELD_SEEDS])
def test_first_launch_handoff_fixture_fields(case):
    docs = {"record": _load(_HANDOFF_RECORD), "fixtures": _hook_fixtures(_HANDOFF_INPUTS)}
    if case == "fields":
        assert _handoff_field_problems(docs["fixtures"], docs["record"]) == []
        return
    if case == "check-by-value":
        assert _handoff_by_value_problems(docs["fixtures"], docs["record"]) == []
        return
    change, expect = _HANDOFF_FIELD_SEEDS[case]
    docs = copy.deepcopy(docs)
    change(docs)
    problems = _handoff_field_problems(docs["fixtures"], docs["record"]) + _handoff_by_value_problems(docs["fixtures"], docs["record"])
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# The record across /clear is complete
# ---------------------------------------------------------------------------


def _clear_record_problems(record: dict) -> list[str]:
    """What the record across /clear lacks: the hook's CLAUDE_PID and session_id before and after, in one interactive session."""
    problems = _common_problems(record, _CLEAR_OUTCOMES)
    if record.get("mode") not in _MODES:
        problems.append("the record names no permission mode")
    if record.get("interactive") is not True:
        problems.append("the record does not say the session was interactive")
    if record.get("through_terminal_multiplexer") is not True:
        problems.append("the record does not say the session ran through a terminal multiplexer")
    for side in _CLEAR_SIDES:
        hook = record.get(side)
        where = f"the hook {side.replace('_', ' ')}"
        if not isinstance(hook, dict):
            problems.append(f"the record has no hook {side.replace('_', ' ')}")
            continue
        if not isinstance(hook.get("claude_pid"), str) or not _PID.match(hook["claude_pid"]):
            problems.append(f"{where} gives no CLAUDE_PID")
        for key, name in (("session_id", "session_id"), ("claude_code_session_id", "CLAUDE_CODE_SESSION_ID")):
            if not isinstance(hook.get(key), str) or not hook[key]:
                problems.append(f"{where} gives no {name}")
        if not isinstance(hook.get("claude_start_time"), int):
            problems.append(f"{where} gives no start time of the claude process")
    return problems


_CLEAR_SEEDS = {
    "seeded-version-missing": (_without("claude_code_version"), "names no Claude Code version"),
    "seeded-platform-not-this-machine": (_other_platform, "platform is not this machine's"),
    "seeded-observations-missing": (_without("observations"), "the record has no observations"),
    "seeded-hook-before-clear-missing": (_without("before_clear"), "the record has no hook before clear"),
    "seeded-claude-pid-after-clear-missing": (lambda record: record["after_clear"].pop("claude_pid"), "the hook after clear gives no CLAUDE_PID"),
    "seeded-session-id-after-clear-missing": (lambda record: record["after_clear"].pop("session_id"), "the hook after clear gives no session_id"),
    "seeded-not-interactive": (_set(interactive=False), "the session was interactive"),
    "seeded-not-through-a-multiplexer": (_set(through_terminal_multiplexer=False), "ran through a terminal multiplexer"),
    "seeded-claude-folder-listing-not-empty": (_left_behind_too, "left 1 item(s) under the Claude folder"),
}


@pytest.mark.parametrize("case", [None, *_CLEAR_SEEDS], ids=lambda case: case or "real-record")
def test_claude_pid_across_clear_record_complete(case):
    if case is None:
        assert _clear_record_problems(_load(_CLEAR_RECORD)) == []
        return
    change, expect = _CLEAR_SEEDS[case]
    problems = _clear_record_problems(_seeded_record(_CLEAR_RECORD, change))
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# The two hook inputs across /clear are fixtures, and the outcome is what they show
# ---------------------------------------------------------------------------


def _clear_outcome_problems(record: dict, fixtures: dict) -> list[str]:
    """The fixtures come from the record's session, its values before and after are theirs, and its outcome is what the two CLAUDE_PIDs show."""
    problems = []
    outcome = record.get("outcome")
    if outcome not in _CLEAR_OUTCOMES:
        problems.append(f"the outcome is not one of {_CLEAR_OUTCOMES}: {outcome!r}")
    shown = {}
    for side, name in _CLEAR_SIDES.items():
        fixture = fixtures.get(name)
        if fixture is None:
            problems.append(f"the hook input {side.replace('_', ' ')} is not a fixture")
            continue
        hook = fixture.get("hook_input") if isinstance(fixture.get("hook_input"), dict) else {}
        environment = fixture.get("hook_environment") if isinstance(fixture.get("hook_environment"), dict) else {}
        session = (record.get("claude_code_version"), record.get("mode"))
        if (fixture.get("claude_code_version"), hook.get("permission_mode")) != session:
            problems.append(f"the fixture {name} is not from the session the record names, {session[0]} in {session[1]} mode")
        shown[side] = environment.get("CLAUDE_PID")
        stated = record.get(side) if isinstance(record.get(side), dict) else {}
        for key, value in (
            ("claude_pid", environment.get("CLAUDE_PID")),
            ("session_id", hook.get("session_id")),
            ("claude_code_session_id", environment.get("CLAUDE_CODE_SESSION_ID")),
        ):
            if stated.get(key) != value:
                problems.append(f"the {key} {side.replace('_', ' ')} differs from its fixture's")
    problems.extend(f"the fixture {name} is neither hook input" for name in sorted(set(fixtures) - set(_CLEAR_SIDES.values())))
    if len(shown) == len(_CLEAR_SIDES) and outcome in _CLEAR_OUTCOMES:
        same = shown["before_clear"] is not None and shown["before_clear"] == shown["after_clear"]
        if (outcome == _SAME_PID) != same:
            problems.append("the outcome disagrees with the two fixtures")
    return problems


def _clear_by_value_problems(record: dict, fixtures: dict) -> list[str]:
    lists = _DISCIPLINE._Lists(_REPO_ROOT)
    _, values = _claude_code_list()
    problems = [problem for name, fixture in sorted(fixtures.items()) for problem in _capture_problems(name, fixture, lists)]
    problems.extend(_record_value_problems("record", record, _CLEAR_RECORD_KEYS, lists))
    for side in _CLEAR_SIDES:
        problems.extend(f"record {side}: the key {key!r} is in no list" for key in record.get(side) or {} if key not in _CLEAR_SIDE_KEYS)
    for key in ("claude_code_version", "mode"):
        if record.get(key) not in values:
            problems.append(f"record: the {key} {record.get(key)!r} is not on the Claude Code list")
    return problems


def _pid_changed_in_record(docs: dict) -> None:
    docs["record"]["outcome"] = "pid-changed"


def _pid_changed_after_clear(docs: dict) -> None:
    """The fixture after /clear shows another CLAUDE_PID, and the record says so too, but keeps its outcome."""
    docs["fixtures"]["after-clear.json"]["hook_environment"]["CLAUDE_PID"] = "424299"
    docs["record"]["after_clear"]["claude_pid"] = "424299"


def _after_clear_fixture_dropped(docs: dict) -> None:
    del docs["fixtures"]["after-clear.json"]


def _session_off_its_fixture(docs: dict) -> None:
    docs["record"]["before_clear"]["session_id"] = docs["record"]["after_clear"]["session_id"]


_CLEAR_FIXTURE_SEEDS = {
    "seeded-outcome-disagrees-with-fixtures": (_pid_changed_in_record, "the outcome disagrees with the two fixtures"),
    "seeded-fixtures-show-another-pid": (_pid_changed_after_clear, "the outcome disagrees with the two fixtures"),
    "seeded-outcome-not-a-value": (lambda docs: docs["record"].update(outcome="same"), "the outcome is not one of"),
    "seeded-fixture-after-clear-missing": (_after_clear_fixture_dropped, "the hook input after clear is not a fixture"),
    "seeded-session-id-differs-from-its-fixture": (_session_off_its_fixture, "the session_id before clear differs from its fixture's"),
    "seeded-fixture-from-another-mode": (
        lambda docs: docs["fixtures"]["after-clear.json"]["hook_input"].update(permission_mode="acceptEdits"),
        "the fixture after-clear.json is not from the session the record names",
    ),
    "seeded-fixture-from-another-version": (
        lambda docs: docs["fixtures"]["before-clear.json"].update(claude_code_version=_FLOOR),
        "the fixture before-clear.json is not from the session the record names",
    ),
    "seeded-fixture-copy-holds-a-real-looking-path": (
        lambda docs: _real_looking_cwd(docs["fixtures"]["before-clear.json"]["hook_input"]),
        "the path '/home/sample-user/probe-repository' is in neither list",
    ),
}


@pytest.mark.parametrize("case", [None, *_CLEAR_FIXTURE_SEEDS], ids=lambda case: case or "real-fixtures")
def test_claude_pid_across_clear_outcome_matches_fixtures(case):
    docs = {"record": _load(_CLEAR_RECORD), "fixtures": _hook_fixtures(_CLEAR_INPUTS)}
    if case is None:
        assert _clear_outcome_problems(docs["record"], docs["fixtures"]) == []
        assert _clear_by_value_problems(docs["record"], docs["fixtures"]) == []
        return
    change, expect = _CLEAR_FIXTURE_SEEDS[case]
    docs = copy.deepcopy(docs)
    change(docs)
    problems = _clear_outcome_problems(docs["record"], docs["fixtures"]) + _clear_by_value_problems(docs["record"], docs["fixtures"])
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# The walk record is complete
# ---------------------------------------------------------------------------


def _kernel_call_problems(where: str, call) -> list[str]:
    try:
        words = shlex.split(call) if isinstance(call, str) else []
    except ValueError:
        words = []
    first = words[0] if words else ""
    if len(words) < 5 or words[1:4] != _KERNEL_FLAGS or not first.startswith("/") or not _INTERPRETER.match(first.rsplit("/", 1)[-1]):
        return [f"{where}: the call is not in the kernel start form, an absolute interpreter path then -I -S -B"]
    if not words[4].startswith("/"):
        return [f"{where}: the call names no script by its absolute path after the flags"]
    return []


def _walk_cell(where: str, cell: dict) -> list[str]:
    problems = []
    pid = cell.get("claude_pid")
    if not isinstance(pid, str) or not _PID.match(pid):
        problems.append(f"{where} does not give the CLAUDE_PID the hook saw")
    if cell.get("kernel_flags_in_effect") is not True:
        problems.append(f"{where}: the script did not report -I -S -B in effect")
    problems.extend(_kernel_call_problems(where, cell.get("call")))
    chain = cell.get("chain")
    if not isinstance(chain, list) or not chain:
        return [*problems, f"{where} holds no parent chain"]
    for entry in chain:
        if not isinstance(entry, dict) or not all(isinstance(entry.get(key), kind) for key, kind in (("pid", int), ("name", str), ("start_time", int))):
            return [*problems, f"{where}: a process of the chain lacks its pid, name or start time"]
    pids = [entry["pid"] for entry in chain]
    if len(set(pids)) != len(pids):
        problems.append(f"{where}: the chain holds one pid twice")
    if any(child["start_time"] < parent["start_time"] for child, parent in zip(chain, chain[1:])):
        problems.append(f"{where}: a process of the chain started before its parent")
    ancestor = cell.get("ancestor")
    if ancestor is None:
        if cell.get("outcome") != _NO_ANCESTOR:
            problems.append(f"{where} names no ancestor")
        return problems
    if ancestor not in chain[1:]:
        problems.append(f"{where}: the ancestor is not a process of the chain above the script")
    if str(ancestor.get("pid")) != pid:
        problems.append(f"{where}: the ancestor's pid is not the CLAUDE_PID the hook saw")
    if ancestor.get("name") != _CLAUDE:
        problems.append(f"{where}: the ancestor is not the {_CLAUDE} process")
    return problems


def _walk_record_problems(record: dict) -> list[str]:
    """What the walk record lacks: per version and mode, the chain the kernel script walked and its claude ancestor."""
    problems = _common_problems(record, _WALK_OUTCOMES) + _floor_problems(record)
    return problems + _cell_problems(record, _walk_cell)


def _chain_entry(cell: dict, name: str) -> dict:
    return next(entry for entry in cell["chain"] if entry["name"] == name)


def _ancestor_off_the_chain(cell: dict) -> None:
    cell["ancestor"] = {**cell["ancestor"], "pid": 424299}
    cell["claude_pid"] = "424299"


def _ancestor_renamed(cell: dict) -> None:
    renamed = {**cell["ancestor"], "name": "sample-shell"}
    cell["chain"][cell["chain"].index(cell["ancestor"])] = renamed
    cell["ancestor"] = renamed


def _child_before_parent(cell: dict) -> None:
    cell["chain"][0]["start_time"] = cell["chain"][-1]["start_time"] - 1


_WALK_SEEDS = {
    "seeded-version-missing": (_without("claude_code_version"), "names no Claude Code version"),
    "seeded-floor-not-named": (_without("floor_version"), f"does not name the {_FLOOR} floor"),
    "seeded-round-ran-on-the-floor": (_round_on_the_floor, f"the version the round ran on, {_FLOOR}, is not newer than the {_FLOOR} floor"),
    "seeded-floor-cell-missing": (_drop_run_cell(_FLOOR, "default"), f"no cell for {_FLOOR} in default mode"),
    "seeded-chain-missing": (_in_cell("2.1.337", "default", _set(chain=[])), "holds no parent chain"),
    "seeded-start-time-missing": (
        _in_cell("2.1.337", "default", lambda cell: _chain_entry(cell, "sample-shell").pop("start_time")),
        "lacks its pid, name or start time",
    ),
    "seeded-child-started-before-parent": (_in_cell("2.1.337", "acceptEdits", _child_before_parent), "started before its parent"),
    "seeded-ancestor-not-in-the-chain": (_in_cell(_FLOOR, "default", _ancestor_off_the_chain), "not a process of the chain above the script"),
    "seeded-ancestor-pid-not-the-hooks": (_in_cell(_FLOOR, "default", _set(claude_pid="424299")), "the ancestor's pid is not the CLAUDE_PID"),
    "seeded-ancestor-not-claude": (_in_cell(_FLOOR, "acceptEdits", _ancestor_renamed), "the ancestor is not the claude process"),
    "seeded-ancestor-missing": (_in_cell("2.1.337", "default", _drop("ancestor")), "names no ancestor"),
    "seeded-ancestor-and-outcome-missing": (_in_cell("2.1.337", "acceptEdits", _drop("ancestor", "outcome")), "names no ancestor"),
    "seeded-call-not-kernel-form": (
        _in_cell(_FLOOR, "acceptEdits", lambda cell: cell.update(call=cell["call"].replace(" -I -S -B", " -S -I -B"))),
        "not in the kernel start form",
    ),
    "seeded-flags-not-in-effect": (_in_cell("2.1.337", "default", _set(kernel_flags_in_effect=False)), "did not report -I -S -B in effect"),
    "seeded-claude-folder-listing-not-empty": (_left_behind_too, "left 1 item(s) under the Claude folder"),
}


@pytest.mark.parametrize("case", [None, *_WALK_SEEDS], ids=lambda case: case or "real-record")
def test_process_walk_linux_record_complete(case):
    if case is None:
        assert _walk_record_problems(_load(_WALK_RECORD)) == []
        return
    change, expect = _WALK_SEEDS[case]
    problems = _walk_record_problems(_seeded_record(_WALK_RECORD, change))
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# The handoff and walk outcomes are stated per version and mode, equal to what the fixtures show
# ---------------------------------------------------------------------------


def _stated(outcome, version, mode):
    modes = outcome.get(version) if isinstance(outcome, dict) else None
    return modes.get(mode) if isinstance(modes, dict) else None


def _handoff_outcome_problems(record: dict, fixtures: dict) -> list[str]:
    """Fired where a fixture holds the hook's input for the version and mode, not-fired where none does."""
    outcome = record.get("outcome")
    if not isinstance(outcome, dict):
        return ["the handoff record has no outcome"]
    problems = []
    shown = {}
    for name, fixture in sorted(fixtures.items()):
        key = _fixture_cell(fixture)
        if key in shown:
            problems.append(f"two fixtures hold a hook input for {key[0]} in {key[1]} mode")
        shown[key] = name
    cells = _by_version_and_mode(record)
    for version in _versions(record):
        for mode in _MODES:
            where = f"the handoff outcome for {version} in {mode} mode"
            stated = _stated(outcome, version, mode)
            if stated not in _HANDOFF_OUTCOMES:
                problems.append(f"{where} is not one of {_HANDOFF_OUTCOMES}: {stated!r}")
                continue
            cell = cells.get((version, mode))
            if cell is None:
                problems.append(f"the handoff record has no cell for {version} in {mode} mode")
                continue
            if cell.get("outcome") != stated:
                problems.append(f"{where} differs from its cell's")
            if (stated == _FIRED) != (cell.get("fired") is True):
                problems.append(f"{where} disagrees with whether its cell says the hook fired")
            if (stated == _FIRED) != ((version, mode) in shown):
                problems.append(f"{where} disagrees with the fixtures")
    problems.extend(f"the fixture {shown[key]} is for no cell of the handoff record" for key in sorted(set(shown) - set(cells), key=str))
    return problems


def _walk_outcome_problems(walk: dict, handoff: dict, fixtures: dict) -> list[str]:
    """Ancestor-found where the chain above the script holds the CLAUDE_PID the hook's fixture shows, and as the handoff says."""
    outcome = walk.get("outcome")
    if not isinstance(outcome, dict):
        return ["the walk record has no outcome"]
    problems = []
    hook_pids = {_fixture_cell(fixture): _hook_pid(fixture) for fixture in fixtures.values()}
    cells = _by_version_and_mode(walk)
    handoff_cells = _by_version_and_mode(handoff)
    for version in _versions(walk):
        for mode in _MODES:
            where = f"the walk outcome for {version} in {mode} mode"
            stated = _stated(outcome, version, mode)
            if stated not in _WALK_OUTCOMES:
                problems.append(f"{where} is not one of {_WALK_OUTCOMES}: {stated!r}")
                continue
            cell = cells.get((version, mode))
            if cell is None:
                problems.append(f"the walk record has no cell for {version} in {mode} mode")
                continue
            if cell.get("outcome") != stated:
                problems.append(f"{where} differs from its cell's")
            pid = hook_pids.get((version, mode), cell.get("claude_pid"))
            if cell.get("claude_pid") != pid:
                problems.append(f"{where}: its cell's CLAUDE_PID is not the one the hook's fixture shows")
            found = any(str(entry.get("pid")) == pid for entry in (cell.get("chain") or [])[1:] if isinstance(entry, dict))
            if (stated == _FOUND) != found:
                problems.append(f"{where} disagrees with the chain and the CLAUDE_PID the hook saw")
            answer = (handoff_cells.get((version, mode)) or {}).get("ancestor_found")
            if isinstance(answer, bool) and answer != (stated == _FOUND):
                problems.append(f"{where} disagrees with the handoff record's cell")
    return problems


def _walk_by_value_problems(walk: dict) -> list[str]:
    """The capture rule's check by value over the walk record: its keys, its call, its process names, its free text."""
    lists = _DISCIPLINE._Lists(_REPO_ROOT)
    _, values = _claude_code_list()
    names = set(_load(_INVENTED_LIST).get("process names", []))
    problems = _record_value_problems("walk record", walk, _RUN_RECORD_KEYS, lists)
    problems.extend(_listed_cell_problems("walk record", walk, _WALK_CELL_KEYS, values))
    if _CLAUDE not in values:
        problems.append(f"the process name {_CLAUDE} is not on the Claude Code list")
    for cell in walk.get("cells") or []:
        problems.extend(_command_problems("walk record call", cell.get("call"), lists, _RUN_LABEL))
        for entry in [*(cell.get("chain") or []), *([cell["ancestor"]] if cell.get("ancestor") else [])]:
            problems.extend(f"walk record chain: the key {key!r} is in no list" for key in entry if key not in _PROCESS_KEYS)
            if entry.get("name") not in names and entry.get("name") != _CLAUDE:
                problems.append(f"walk record chain: the process name {entry.get('name')!r} is neither an invented process name nor {_CLAUDE}")
    return problems


def _outcome_problems_of(docs: dict) -> list[str]:
    return _handoff_outcome_problems(docs["handoff"], docs["fixtures"]) + _walk_outcome_problems(docs["walk"], docs["handoff"], docs["fixtures"])


def _not_fired(version: str, mode: str):
    """The hook did not fire in one cell: the cell says so consistently, and its fixture is gone."""

    def change(docs: dict) -> None:
        _run_cell(docs["handoff"], version, mode).update(
            fired=False, hook_input_fields=[], claude_pid=None, ancestor_found=None, outcome="not-fired"
        )
        docs["handoff"]["outcome"][version][mode] = "not-fired"
        for name, fixture in list(docs["fixtures"].items()):
            if _fixture_cell(fixture) == (version, mode):
                del docs["fixtures"][name]

    return change


def _not_fired_in_record_only(docs: dict) -> None:
    _run_cell(docs["handoff"], "2.1.337", "default").update(
        fired=False, hook_input_fields=[], claude_pid=None, ancestor_found=None, outcome="not-fired"
    )
    docs["handoff"]["outcome"]["2.1.337"]["default"] = "not-fired"


def _handoff_fixture_dropped(docs: dict) -> None:
    del docs["fixtures"]["claude-code-2.1.337-acceptedits.json"]


def _walk_says_no_ancestor(docs: dict) -> None:
    _run_cell(docs["walk"], _FLOOR, "default")["outcome"] = "no-ancestor"
    docs["walk"]["outcome"][_FLOOR]["default"] = "no-ancestor"


def _walk_pid_off_the_fixture(docs: dict) -> None:
    """The walk cell is consistent in itself, but its claude process is not the one whose pid the hook saw."""
    cell = _run_cell(docs["walk"], _FLOOR, "acceptEdits")
    moved = {**cell["ancestor"], "pid": 424299}
    cell["chain"][cell["chain"].index(cell["ancestor"])] = moved
    cell["ancestor"], cell["claude_pid"] = moved, "424299"


def _handoff_says_no_ancestor(docs: dict) -> None:
    _run_cell(docs["handoff"], "2.1.337", "acceptEdits")["ancestor_found"] = False


def _unlisted_process_name(docs: dict) -> None:
    _chain_entry(_run_cell(docs["walk"], "2.1.337", "default"), "sample-terminal")["name"] = "unlisted-terminal"


def _id_in_walk_text(docs: dict) -> None:
    docs["walk"]["observations"].append("One session was 12345678-90ab-4cde-8f01-23456789abcd.")


_OUTCOME_CONTROLS = {"not-fired-cell-needs-no-fixture": _not_fired(_FLOOR, "acceptEdits")}

_RUN_OUTCOME_SEEDS = {
    "seeded-handoff-outcome-disagrees-with-fixtures": (
        _not_fired_in_record_only,
        "the handoff outcome for 2.1.337 in default mode disagrees with the fixtures",
    ),
    "seeded-handoff-fixture-dropped": (_handoff_fixture_dropped, "the handoff outcome for 2.1.337 in acceptEdits mode disagrees with the fixtures"),
    "seeded-handoff-outcome-differs-from-its-cell": (
        lambda docs: docs["handoff"]["outcome"][_FLOOR].update(default="not-fired"),
        f"the handoff outcome for {_FLOOR} in default mode differs from its cell's",
    ),
    "seeded-handoff-outcome-not-a-value": (
        lambda docs: docs["handoff"]["outcome"]["2.1.337"].update(acceptEdits="fire"),
        "the handoff outcome for 2.1.337 in acceptEdits mode is not one of",
    ),
    "seeded-walk-outcome-disagrees-with-the-chain": (
        _walk_says_no_ancestor,
        f"the walk outcome for {_FLOOR} in default mode disagrees with the chain",
    ),
    "seeded-walk-pid-not-the-fixtures": (
        _walk_pid_off_the_fixture,
        f"the walk outcome for {_FLOOR} in acceptEdits mode: its cell's CLAUDE_PID is not the one the hook's fixture shows",
    ),
    "seeded-walk-outcome-not-a-value": (
        lambda docs: docs["walk"]["outcome"][_FLOOR].update(acceptEdits="found"),
        f"the walk outcome for {_FLOOR} in acceptEdits mode is not one of",
    ),
    "seeded-walk-disagrees-with-the-handoff": (
        _handoff_says_no_ancestor,
        "the walk outcome for 2.1.337 in acceptEdits mode disagrees with the handoff record's cell",
    ),
    "seeded-walk-process-name-in-no-list": (_unlisted_process_name, "the process name 'unlisted-terminal' is neither an invented process name"),
    "seeded-walk-process-name-a-claude-code-value": (
        lambda docs: _chain_entry(_run_cell(docs["walk"], "2.1.337", "default"), "sample-launcher").update(name="system"),
        "the process name 'system' is neither an invented process name",
    ),
    "seeded-walk-free-text-holds-an-id": (_id_in_walk_text, "walk record observations: holds the id- or time-shaped value"),
}


@pytest.mark.parametrize("case", [None, *_OUTCOME_CONTROLS, *_RUN_OUTCOME_SEEDS], ids=lambda case: case or "real-records")
def test_handoff_and_process_walk_outcomes_stated(case):
    docs = {"handoff": _load(_HANDOFF_RECORD), "walk": _load(_WALK_RECORD), "fixtures": _hook_fixtures(_HANDOFF_INPUTS)}
    if case is None:
        assert _outcome_problems_of(docs) == []
        assert _walk_by_value_problems(docs["walk"]) == []
        return
    docs = copy.deepcopy(docs)
    if case in _OUTCOME_CONTROLS:
        _OUTCOME_CONTROLS[case](docs)
        assert _outcome_problems_of(docs) == []
        return
    change, expect = _RUN_OUTCOME_SEEDS[case]
    change(docs)
    problems = _outcome_problems_of(docs) + _walk_by_value_problems(docs["walk"])
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# The Stop-input records are complete
# ---------------------------------------------------------------------------


def _count(events: list, hook_event: str, session: str | None = None) -> int:
    return sum(1 for event in events if event.get("hook_event_name") == hook_event and (session is None or event.get("session") == session))


def _event_problems(name: str, events: list) -> list[str]:
    """Each event names its fixture and the env fixture beside it, once, and says what the input is and carries."""
    problems = []
    seen = set()
    for event in events:
        fixture = event.get("fixture")
        if not isinstance(fixture, str) or not fixture.endswith(".json") or fixture.endswith(".env.json"):
            problems.append(f"{name}: an event names no fixture")
            continue
        where = f"{name} event {fixture}"
        if fixture in seen:
            problems.append(f"{where} is recorded twice")
        seen.add(fixture)
        if event.get("env") != fixture[: -len(".json")] + ".env.json":
            problems.append(f"{where} names no env fixture beside its fixture")
        for key, values in (("hook_event_name", _STOP_EVENTS), ("session", _SESSIONS), ("turn", _TURNS)):
            if event.get(key) not in values:
                problems.append(f"{where}: its {key} is not one of {values}: {event.get(key)!r}")
        for key in ("carries_agent_id", "carries_agent_type"):
            if not isinstance(event.get(key), bool):
                problems.append(f"{where} does not say whether the input {key.replace('_', ' ')}")
        if event.get("hook_event_name") in _AGENT_EVENTS and event.get("carries_agent_id") is not True:
            problems.append(f"{where}: an agent's event whose input carries no agent_id")
    return problems


def _scenario_problems(name: str, events: list, scenarios: list) -> list[str]:
    """Each scenario lists the events recorded under it with the counts they show; the three finishes hold what they need."""
    problems = []
    under = {}
    for event in events:
        under.setdefault(event.get("scenario"), []).append(event)
    labels = [scenario.get("scenario") for scenario in scenarios]
    for scenario in scenarios:
        label = scenario.get("scenario")
        held = under.get(label, [])
        if labels.count(label) > 1:
            problems.append(f"{name} scenario {label} is recorded twice")
        if not isinstance(scenario.get("finished"), str) or not scenario["finished"]:
            problems.append(f"{name} scenario {label} does not say what finished")
        if scenario.get("events") != [event.get("fixture") for event in held]:
            problems.append(f"{name} scenario {label}: its events are not the events recorded under it")
        shown = {
            "main_stops": sum(1 for event in held if event.get("hook_event_name") == "Stop" and event.get("session") != "child"),
            "agent_finishes": _count(held, "SubagentStop"),
            "child_stops": _count(held, "Stop", "child"),
        }
        problems.extend(f"{name} scenario {label}: {key} is not what its events show" for key in _SCENARIO_COUNTS if scenario.get(key) != shown[key])
        stops_seen = scenario.get("stops_seen")
        if not isinstance(stops_seen, int) or isinstance(stops_seen, bool):
            problems.append(f"{name} scenario {label} does not say how many Stop inputs the round saw in its steps")
        elif stops_seen != shown["main_stops"] + shown["child_stops"]:
            problems.append(f"{name} scenario {label} holds {shown['main_stops'] + shown['child_stops']} of the {stops_seen} Stop inputs the round saw in its steps")
    problems.extend(f"{name}: the events under {label!r} belong to no scenario" for label in under if label not in labels)
    subagent, workflow, child = under.get("subagent", []), under.get("workflow", []), under.get("child-session", [])
    for hook_event in ("SubagentStart", "SubagentStop", "Stop"):
        if _count(subagent, hook_event) < 1:
            problems.append(f"{name}: the subagent scenario holds no {hook_event}")
    for hook_event in _AGENT_EVENTS:
        if _count(workflow, hook_event) < 2:
            problems.append(f"{name}: the workflow scenario holds fewer than 2 {hook_event} inputs")
    if _count(child, "Stop", "child") != 1:
        problems.append(f"{name}: the child-session scenario does not hold exactly one Stop of the child session")
    if _count(child, "SessionStart", "child") != 1:
        problems.append(f"{name}: the child-session scenario does not hold the child session's SessionStart")
    return problems


def _token_problems(name: str, check) -> list[str]:
    """Each workflow agent's run-record figure against its transcript, in the relation the record names, and the run's total."""
    if not isinstance(check, dict) or check.get("relation") not in _RELATIONS:
        return [f"{name} gives no relation between the run record's tokens and the agents' transcripts"]
    agents = check.get("agents")
    if not isinstance(agents, list) or len(agents) < 2:
        return [f"{name} compares fewer than 2 workflow agents' tokens"]
    problems = []
    fields = ("run_record_tokens", "transcript_total", "last_request_context", "last_request_output")
    for agent in agents:
        where = f"{name}: the agent {agent.get('agent')}"
        if not all(isinstance(agent.get(field), int) and not isinstance(agent.get(field), bool) for field in fields):
            problems.append(f"{where} lacks a token figure")
            continue
        figure, context = agent["run_record_tokens"], agent["last_request_context"]
        if check["relation"] == "last-request-context" and not context <= figure <= context + agent["last_request_output"]:
            problems.append(f"{where}: its run-record figure lies outside its last request's context and that context plus its output")
        if check["relation"] == "equal" and figure != agent["transcript_total"]:
            problems.append(f"{where}: its run-record figure is not its transcript's total")
    if check.get("run_total_tokens") != sum(agent.get("run_record_tokens") or 0 for agent in agents):
        problems.append(f"{name}: the run's total is not the sum of its agents' figures")
    return problems


def _stop_cell_problems(name: str, cell: dict) -> list[str]:
    """What one cell of a Stop-input probe holds: its events and scenarios, the counts seen, the notification turns, roles, tokens, shapes."""
    events = cell.get("events")
    if not isinstance(events, list) or not events or not all(isinstance(event, dict) for event in events):
        return [f"{name} holds no hook input"]
    scenarios = cell.get("scenarios")
    if not isinstance(scenarios, list) or not all(isinstance(scenario, dict) for scenario in scenarios):
        scenarios = []
    problems = _event_problems(name, events) + _scenario_problems(name, events, scenarios)
    seen = cell.get("agent_events_seen") if isinstance(cell.get("agent_events_seen"), dict) else {}
    for hook_event in _AGENT_EVENTS:
        if not isinstance(seen.get(hook_event), int):
            problems.append(f"{name} does not say how many {hook_event} inputs the round saw")
        elif seen[hook_event] != _count(events, hook_event):
            problems.append(f"{name} holds {_count(events, hook_event)} of the {seen[hook_event]} {hook_event} inputs the round saw")
    turns = cell.get("notification_turns")
    if not isinstance(turns, dict):
        problems.append(f"{name} says nothing of the turns a notification alone started")
    else:
        stops = [event.get("fixture") for event in events if event.get("hook_event_name") == "Stop" and event.get("turn") == "notification"]
        if not stops:
            problems.append(f"{name} holds no Stop of a turn a notification alone started")
        if turns.get("stops") != stops:
            problems.append(f"{name}: the notification turns' Stops are not the Stop events whose turn is notification")
        if turns.get("user_prompt_submit") not in _PROMPT_SUBMIT_ANSWERS:
            problems.append(f"{name} does not say whether UserPromptSubmit fires on a notification turn")
        if not isinstance(turns.get("told_apart_by"), str) or not turns["told_apart_by"]:
            problems.append(f"{name} does not say what tells a notification turn apart in a Stop input")
    roles = {item.get("role"): item for item in cell.get("model_and_effort") or [] if isinstance(item, dict)}
    for role in _ROLES:
        item = roles.get(role)
        if item is None:
            problems.append(f"{name} gives no model and effort for the {role} role")
        elif (
            not isinstance(item.get("model"), str)
            or "effort" not in item
            or not (item["effort"] is None or isinstance(item["effort"], str))
            or not isinstance(item.get("read_from"), str)
        ):
            problems.append(f"{name}: the {role} role's model, effort or where they were read is missing")
    problems.extend(_token_problems(name, cell.get("token_cross_check")))
    shapes = cell.get("entry_types") if isinstance(cell.get("entry_types"), dict) else {}
    for kind in ("entry", "attachment", "system"):
        if not isinstance(shapes.get(kind), list) or not shapes[kind] or not all(isinstance(item, str) and item for item in shapes[kind]):
            problems.append(f"{name} does not list the transcripts' {kind} types")
    order = cell.get("timestamp_order") if isinstance(cell.get("timestamp_order"), dict) else {}
    count = order.get("earlier_than_previous_entry")
    if not isinstance(count, int) or isinstance(count, bool) or count < 0:
        problems.append(f"{name} does not say how many timestamps are earlier than the entry before them")
    return problems


def _stop_record_problems(record: dict) -> list[str]:
    """What both Stop-input records hold: the common fields, what each value means, the effort statement, the cell itself."""
    problems = _common_problems(record, _STOP_OUTCOME_VALUES)
    meanings = record.get("outcome_values") if isinstance(record.get("outcome_values"), dict) else {}
    for key, values in _STOP_OUTCOME_VALUES.items():
        if isinstance(meanings.get(key), dict) and sorted(meanings[key]) != sorted(values):
            problems.append(f"the record does not say what each value of {key} means")
    for key, values in (("turn_values", _TURNS), ("session_values", _SESSIONS)):
        if sorted(record.get(key) or {}) != sorted(values):
            problems.append(f"the record does not say what each value of {key.replace('_values', '')} means")
    if not isinstance(record.get("surface"), str) or not record["surface"].strip():
        problems.append("the record names no surface")
    if not isinstance(record.get("effort_statement"), str) or not record["effort_statement"].strip():
        problems.append("the record has no effort statement")
    return problems + _stop_cell_problems("the record", record)


def _stop_interactive_problems(record: dict) -> list[str]:
    """The interactive record: one interactive session through a terminal multiplexer; its print-mode cell, if any, read the same way."""
    problems = _stop_record_problems(record)
    if record.get("interactive") is not True:
        problems.append("the record does not say the session was interactive")
    if record.get("through_terminal_multiplexer") is not True:
        problems.append("the record does not say the session ran through a terminal multiplexer")
    cell = record.get(_PRINT_CELL)
    if cell is not None:
        if not isinstance(cell, dict) or cell.get("interactive") is not False:
            problems.append("the print-mode cell does not say its sessions ran under claude -p")
        else:
            problems.extend(_stop_cell_problems("the print-mode cell", cell))
    for label, part in (("the record", record), ("the print-mode cell", cell if isinstance(cell, dict) else {})):
        if any(key in part for key in _FLOOR_ONLY_KEYS):
            problems.append(f"{label} names parameters its version cannot give, which only the {_FLOOR} floor record may")
    return problems


def _stop_floor_problems(record: dict) -> list[str]:
    """The floor record: claude -p sessions of 2.1.295 installed into a throwaway folder, and each parameter checked against it."""
    problems = _stop_record_problems(record)
    if record.get("claude_code_version") != _FLOOR:
        problems.append(f"the record's version is not the {_FLOOR} floor")
    if record.get("interactive") is not False:
        problems.append("the record does not say its sessions ran under claude -p")
    if record.get("installed_into_throwaway_folder") is not True:
        problems.append(f"the record does not say {_FLOOR} was installed into a throwaway folder")
    checked = record.get("cannot_give_checked")
    if not isinstance(checked, list) or sorted(checked) != sorted(_PARAMETERS):
        problems.append(f"the record does not name each parameter it checked {_FLOOR} against, once")
    cannot = record.get("cannot_give")
    if not isinstance(cannot, list):
        problems.append(f"the record does not list the parameters {_FLOOR} cannot give")
    else:
        problems.extend(f"the parameter {item!r} the floor cannot give is not one of the parameters" for item in cannot if item not in _PARAMETERS)
    outside = record.get("not_exercisable_under_p")
    if not isinstance(outside, list):
        problems.append("the record does not list what claude -p cannot exercise")
        outside = []
    for item in outside:
        what = item.get("what") if isinstance(item, dict) else None
        if not isinstance(what, str) or not isinstance(item.get("evidence"), str) or not item["evidence"].strip():
            problems.append("a thing claude -p cannot exercise is named without its evidence")
        elif what in _PARAMETERS:
            problems.append(f"the parameter {what!r} is put in a class of its own")
    return problems


def _stop_event(record: dict, fixture: str) -> dict:
    return next(event for event in record["events"] if event["fixture"] == fixture)


def _drop_event(fixture: str):
    """The event leaves the record, and its scenario's list and counts follow, so only what the story needs is missing."""

    def change(record: dict) -> None:
        event = _stop_event(record, fixture)
        record["events"].remove(event)
        scenario = next(item for item in record["scenarios"] if item["scenario"] == event["scenario"])
        scenario["events"].remove(fixture)
        if event["hook_event_name"] == "SubagentStop":
            scenario["agent_finishes"] -= 1
        if event["hook_event_name"] == "Stop":
            scenario["child_stops" if event["session"] == "child" else "main_stops"] -= 1
        if event["hook_event_name"] in _AGENT_EVENTS:
            record["agent_events_seen"][event["hook_event_name"]] -= 1
        stops = record["notification_turns"]["stops"]
        if fixture in stops:
            stops.remove(fixture)

    return change


def _first_of(record: dict, scenario: str, hook_event: str) -> str:
    return next(e["fixture"] for e in record["events"] if e["scenario"] == scenario and e["hook_event_name"] == hook_event)


def _agent_event_unseen(record: dict) -> None:
    """The round saw one SubagentStop more than the record holds."""
    record["agent_events_seen"]["SubagentStop"] += 1


def _set_event(fixture_of, **values):
    def change(record: dict) -> None:
        _stop_event(record, fixture_of(record)).update(values)

    return change


def _typed_stop_as_notification(record: dict) -> None:
    """A Stop of a typed turn is listed among the notification turns' Stops, while its event still says typed."""
    typed = next(e["fixture"] for e in record["events"] if e["hook_event_name"] == "Stop" and e["turn"] == "typed")
    record["notification_turns"]["stops"].append(typed)


def _drop_role(role: str):
    def change(record: dict) -> None:
        record["model_and_effort"] = [item for item in record["model_and_effort"] if item["role"] != role]

    return change


def _figure_above_its_bound(record: dict) -> None:
    agent = record["token_cross_check"]["agents"][0]
    bound = agent["last_request_context"] + agent["last_request_output"]
    record["token_cross_check"]["run_total_tokens"] += bound + 1 - agent["run_record_tokens"]
    agent["run_record_tokens"] = bound + 1


def _total_off_the_sum(record: dict) -> None:
    record["token_cross_check"]["run_total_tokens"] += 1


def _scenario_count_off(record: dict) -> None:
    next(item for item in record["scenarios"] if item["scenario"] == "workflow")["main_stops"] += 1


def _in_print_cell(change):
    def seeded(record: dict) -> None:
        change(record[_PRINT_CELL])

    return seeded


_STOP_RECORD_SEEDS = {
    "seeded-version-missing": (_without("claude_code_version"), "names no Claude Code version"),
    "seeded-platform-not-this-machine": (_other_platform, "platform is not this machine's"),
    "seeded-steps-missing": (_without("steps"), "the record has no steps"),
    "seeded-outcome-value-meaning-missing": (
        lambda record: record["outcome_values"]["child_stop_session_id"].pop("no-stop"),
        "does not say what each value of child_stop_session_id means",
    ),
    "seeded-subagent-finish-missing": (
        lambda record: _drop_event(_first_of(record, "subagent", "SubagentStop"))(record),
        "the subagent scenario holds no SubagentStop",
    ),
    "seeded-workflow-agent-start-missing": (
        lambda record: _drop_event(_first_of(record, "workflow", "SubagentStart"))(record),
        "the workflow scenario holds fewer than 2 SubagentStart inputs",
    ),
    "seeded-child-stop-missing": (
        lambda record: _drop_event(_first_of(record, "child-session", "Stop"))(record),
        "does not hold exactly one Stop of the child session",
    ),
    "seeded-agent-event-seen-not-held": (_agent_event_unseen, "SubagentStop inputs the round saw"),
    "seeded-stop-seen-not-held": (
        lambda record: _drop_event(_first_of(record, "workflow", "Stop"))(record),
        "scenario workflow holds 1 of the 2 Stop inputs the round saw in its steps",
    ),
    "seeded-scenario-count-off-its-events": (_scenario_count_off, "scenario workflow: main_stops is not what its events show"),
    "seeded-agent-event-without-agent-id": (
        _set_event(lambda record: _first_of(record, "workflow", "SubagentStop"), carries_agent_id=False),
        "an agent's event whose input carries no agent_id",
    ),
    "seeded-turn-not-a-value": (_set_event(lambda record: _first_of(record, "subagent", "Stop"), turn="queued"), "its turn is not one of"),
    "seeded-typed-stop-listed-as-notification": (_typed_stop_as_notification, "the notification turns' Stops are not the Stop events"),
    "seeded-role-missing": (_drop_role("child-session"), "gives no model and effort for the child-session role"),
    "seeded-agent-tokens-above-the-bound": (_figure_above_its_bound, "lies outside its last request's context"),
    "seeded-run-total-off-the-sum": (_total_off_the_sum, "the run's total is not the sum of its agents' figures"),
    "seeded-claude-folder-listing-not-empty": (_left_behind_too, "left 1 item(s) under the Claude folder"),
}
_INTERACTIVE_SEEDS = {
    **_STOP_RECORD_SEEDS,
    "seeded-not-interactive": (_set(interactive=False), "the session was interactive"),
    "seeded-not-through-a-multiplexer": (_set(through_terminal_multiplexer=False), "ran through a terminal multiplexer"),
    "seeded-current-version-cannot-give": (_set(cannot_give=["skill"]), "the record names parameters its version cannot give"),
    "seeded-print-cell-child-stop-missing": (
        _in_print_cell(lambda cell: _drop_event(_first_of(cell, "child-session", "Stop"))(cell)),
        "the print-mode cell: the child-session scenario does not hold exactly one Stop",
    ),
}
_INTERACTIVE_CONTROLS = {"print-mode-cell-is-extra-evidence": _without(_PRINT_CELL)}


@pytest.mark.parametrize("case", [None, *_INTERACTIVE_CONTROLS, *_INTERACTIVE_SEEDS], ids=lambda case: case or "real-record")
def test_stop_input_interactive_record_complete(case):
    if case is None:
        assert _stop_interactive_problems(_load(_STOP_INTERACTIVE_RECORD)) == []
        return
    if case in _INTERACTIVE_CONTROLS:
        assert _stop_interactive_problems(_seeded_record(_STOP_INTERACTIVE_RECORD, _INTERACTIVE_CONTROLS[case])) == []
        return
    change, expect = _INTERACTIVE_SEEDS[case]
    problems = _stop_interactive_problems(_seeded_record(_STOP_INTERACTIVE_RECORD, change))
    assert any(expect in problem for problem in problems), (case, problems)


_FLOOR_SEEDS = {
    **_STOP_RECORD_SEEDS,
    "seeded-not-the-floor": (_set(claude_code_version="2.1.337"), f"the record's version is not the {_FLOOR} floor"),
    "seeded-interactive-on-the-floor": (_set(interactive=True), "its sessions ran under claude -p"),
    "seeded-not-installed-into-a-throwaway-folder": (_without("installed_into_throwaway_folder"), "installed into a throwaway folder"),
    "seeded-parameter-not-checked": (
        lambda record: record["cannot_give_checked"].remove("notification-only-turn"),
        "does not name each parameter it checked",
    ),
    "seeded-parameter-checked-twice": (
        lambda record: record["cannot_give_checked"].append("skill"),
        "does not name each parameter it checked",
    ),
    "seeded-cannot-give-an-unknown-parameter": (
        lambda record: record["cannot_give"].append("sample-parameter"),
        "the parameter 'sample-parameter' the floor cannot give is not one of the parameters",
    ),
    "seeded-parameter-in-a-class-of-its-own": (
        lambda record: record["not_exercisable_under_p"].append({"what": "skill", "evidence": "Not run under claude -p."}),
        "the parameter 'skill' is put in a class of its own",
    ),
    "seeded-not-exercisable-without-evidence": (
        lambda record: record["not_exercisable_under_p"][0].pop("evidence"),
        "named without its evidence",
    ),
}
_FLOOR_CONTROLS = {
    "floor-cannot-give-a-parameter": lambda record: record["cannot_give"].append("notification-only-turn"),
    "nothing-outside-the-parameters": _set(not_exercisable_under_p=[]),
}


@pytest.mark.parametrize("case", [None, *_FLOOR_CONTROLS, *_FLOOR_SEEDS], ids=lambda case: case or "real-record")
def test_stop_input_floor_record_complete(case):
    if case is None:
        assert _stop_floor_problems(_load(_STOP_FLOOR_RECORD)) == []
        return
    if case in _FLOOR_CONTROLS:
        assert _stop_floor_problems(_seeded_record(_STOP_FLOOR_RECORD, _FLOOR_CONTROLS[case])) == []
        return
    change, expect = _FLOOR_SEEDS[case]
    problems = _stop_floor_problems(_seeded_record(_STOP_FLOOR_RECORD, change))
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# The Stop inputs are fixtures, and each outcome is what they show
# ---------------------------------------------------------------------------


def _capture_folder(folder: Path) -> dict:
    """Every JSON file under a capture folder, by its path relative to the folder."""
    return {path.relative_to(folder).as_posix(): _load(path) for path in sorted(folder.rglob("*.json"))}


def _stop_cells(docs: dict) -> list:
    """Each Stop-input cell: its name, its part of a record, and the fixtures of its folder."""
    cells = [("interactive", docs["interactive"], "interactive_inputs")]
    if isinstance(docs["interactive"].get(_PRINT_CELL), dict):
        cells.append(("print-mode", docs["interactive"][_PRINT_CELL], "interactive_inputs"))
    cells.append(("floor", docs["floor"], "floor_inputs"))
    return [(name, cell, docs[folder]) for name, cell, folder in cells]


def _child_stop_shown(pairs: list, main_ids: set, name: str) -> tuple:
    """What the fixtures show of the child's Stop: own, parent or no-stop, read by the child process's CLAUDE_PID."""
    starts = [(fixture, env) for event, fixture, env in pairs if event.get("session") == "child" and fixture.get("hook_event_name") == "SessionStart"]
    if len(starts) != 1:
        return None, [f"the {name} cell holds not exactly one SessionStart of the child session"]
    start, start_env = starts[0]
    problems = []
    if start.get("session_id") in main_ids:
        problems.append(f"the {name} cell: the child's SessionStart carries the main session's session_id")
    stops = [fixture for event, fixture, env in pairs if fixture.get("hook_event_name") == "Stop" and env.get("CLAUDE_PID") == start_env.get("CLAUDE_PID")]
    if not stops:
        return "no-stop", problems
    ids = {fixture.get("session_id") for fixture in stops}
    if ids == {start.get("session_id")} and not ids & main_ids:
        return "own", problems
    if ids <= main_ids:
        return "parent", problems
    return None, [*problems, f"the {name} cell: the child's Stops carry neither the child's session_id nor the main session's"]


def _stop_outcome_problems(name: str, cell: dict, fixtures: dict) -> list[str]:
    """The cell's events are its fixtures, and its outcome is what the fixtures show."""
    problems = []
    outcome = cell.get("outcome") if isinstance(cell.get("outcome"), dict) else {}
    for key, values in _STOP_OUTCOME_VALUES.items():
        if outcome.get(key) not in values:
            problems.append(f"the {name} outcome {key} is not one of {values}: {outcome.get(key)!r}")
    pairs = []
    for event in cell.get("events") or []:
        where = f"the {name} event {event.get('fixture')}"
        fixture, env = fixtures.get(event.get("fixture")), fixtures.get(event.get("env"))
        if not isinstance(fixture, dict) or not isinstance(env, dict):
            problems.append(f"{where} has no fixture or no env fixture")
            continue
        if fixture.get("hook_event_name") != event.get("hook_event_name"):
            problems.append(f"{where}: its hook event is not its fixture's")
        for key, field in (("carries_agent_id", "agent_id"), ("carries_agent_type", "agent_type")):
            if event.get(key) != (field in fixture):
                problems.append(f"{where}: {key} is not what its fixture shows")
        if "source" in event and event["source"] != fixture.get("source"):
            problems.append(f"{where}: its source is not its fixture's")
        if env.get("CLAUDE_CODE_SESSION_ID") != fixture.get("session_id"):
            problems.append(f"{where}: its env fixture's CLAUDE_CODE_SESSION_ID is not its fixture's session_id")
        if not isinstance(env.get("claude_start_time"), int) or not isinstance(env.get("CLAUDE_PID"), str):
            problems.append(f"{where}: its env fixture gives no CLAUDE_PID or no start time of the claude process")
        pairs.append((event, fixture, env))
    ids = {}
    for event, fixture, _ in pairs:
        ids.setdefault(event.get("session"), set()).add(fixture.get("session_id"))
    for session, held in sorted(ids.items(), key=lambda item: str(item[0])):
        if len(held) != 1:
            problems.append(f"the {name} events of the {session} session carry more than one session_id")
    main_ids = ids.get("main", set())
    stops = [fixture for _, fixture, _ in pairs if fixture.get("hook_event_name") == "Stop"]
    if not stops:
        problems.append(f"the {name} cell holds no Stop fixture")
    elif outcome.get("stop_agent_id") in _STOP_OUTCOME_VALUES["stop_agent_id"]:
        shown = "present" if any("agent_id" in fixture for fixture in stops) else "absent"
        if outcome["stop_agent_id"] != shown:
            problems.append(f"the {name} outcome stop_agent_id disagrees with the fixtures, which show {shown}")
    shown, found = _child_stop_shown(pairs, main_ids, name)
    problems.extend(found)
    if shown is not None and outcome.get("child_stop_session_id") in _STOP_OUTCOME_VALUES["child_stop_session_id"]:
        if outcome["child_stop_session_id"] != shown:
            problems.append(f"the {name} outcome child_stop_session_id disagrees with the fixtures, which show {shown}")
    return problems


def _stop_outcomes_problems(docs: dict) -> list[str]:
    """Each cell's events and outcome against its fixtures, and every fixture of the two folders named by an event."""
    problems = []
    named = {"interactive_inputs": set(), "floor_inputs": set()}
    for name, cell, fixtures in _stop_cells(docs):
        problems.extend(_stop_outcome_problems(name, cell, fixtures))
        folder = "floor_inputs" if name == "floor" else "interactive_inputs"
        named[folder].update(event.get(key) for event in cell.get("events") or [] for key in ("fixture", "env"))
    for folder, names in named.items():
        problems.extend(f"the fixture {path} is named by no event of its record" for path in docs[folder] if path not in names)
    return problems


def _capture_lists() -> dict:
    """What the invented list holds beside what `test_test_discipline.py` reads: names, texts, process names, text patterns."""
    invented = _load(_INVENTED_LIST)
    return {
        "listed": set(invented.get("names", [])) | set(invented.get("texts", [])) | set(invented.get("process names", [])),
        "text patterns": [re.compile(pattern) for pattern in (invented.get("text patterns") or {}).values()],
    }


def _capture_value_problems(where: str, document, lists, extra: dict) -> list[str]:
    """The capture rule's check by value over one capture file: every key and every string on a list or matched whole by a pattern."""
    d = _DISCIPLINE
    keys, values = _claude_code_list()
    invented_keys = lists.id_keys | lists.time_keys
    problems = []

    def visit(data, key=None) -> None:
        if isinstance(data, dict):
            for name, value in data.items():
                if name not in keys and name not in invented_keys:
                    problems.append(f"{where}: the key {name!r} is in no list")
                visit(value, name)
        elif isinstance(data, list):
            for value in data:
                visit(value, key)
        elif isinstance(data, str) and data:
            if data in values or data in lists.listed["path"] or data in extra["listed"]:
                return
            if lists.matches(data) or any(pattern.fullmatch(data) for pattern in extra["text patterns"]):
                return
            inside = [token for token in d._PATH.findall(data) if re.search(r"[A-Za-z0-9]", token) and token != data]
            problems.extend(f"{where}: the absolute path {token!r} stands inside a longer string" for token in inside)
            problems.append(f"{where}: the {key} {data!r} is in neither list")

    visit(document)
    for key, value in d._pairs(document):
        problems.extend(f"{where}: {problem}" for problem in d._value_problems(key, value, lists, capture=True))
    return problems


def _stop_record_value_problems(name: str, record: dict, lists, record_keys: set) -> list[str]:
    """A Stop-input record's keys, every string of it read as free text, its Claude Code values on that list, and the suite's scan."""
    d = _DISCIPLINE
    _, values = _claude_code_list()
    problems = [f"{name}: the key {key!r} is in no list" for key in record if key not in record_keys]
    cells = [(name, record)]
    if isinstance(record.get(_PRINT_CELL), dict):
        cells.append((f"{name} print-mode cell", record[_PRINT_CELL]))
        problems.extend(f"{name} print-mode cell: the key {key!r} is in no list" for key in record[_PRINT_CELL] if key not in _PRINT_CELL_KEYS)
    if record.get("claude_code_version") not in values:
        problems.append(f"{name}: the version {record.get('claude_code_version')!r} is not on the Claude Code list")
    for where, cell in cells:
        for event in cell.get("events") or []:
            problems.extend(f"{where} event: the key {key!r} is in no list" for key in event if key not in _STOP_EVENT_KEYS)
            for key in ("hook_event_name", "source"):
                if key in event and event[key] not in values:
                    problems.append(f"{where} event: the {key} {event[key]!r} is not on the Claude Code list")
        for scenario in cell.get("scenarios") or []:
            problems.extend(f"{where} scenario: the key {key!r} is in no list" for key in scenario if key not in _SCENARIO_KEYS)
        for item in cell.get("model_and_effort") or []:
            for key in ("model", "effort"):
                if item.get(key) is not None and item.get(key) not in values:
                    problems.append(f"{where}: the {key} {item.get(key)!r} is not on the Claude Code list")
        for kind, types in (cell.get("entry_types") or {}).items():
            problems.extend(f"{where}: the {kind} type {item!r} is not on the Claude Code list" for item in types if item not in values)
    for key, value in d._pairs(record):
        if isinstance(value, str):
            problems.extend(_free_text_problems(f"{name} {key}", value, lists))
        problems.extend(f"{name}: {problem}" for problem in d._value_problems(key, value, lists, capture=False))
    return problems


def _stop_by_value_problems(docs: dict) -> list[str]:
    """The capture rule's check by value over every fixture of the two folders and over both records."""
    lists = _DISCIPLINE._Lists(_REPO_ROOT)
    extra = _capture_lists()
    problems = []
    for folder, label in (("interactive_inputs", "stop-input-interactive"), ("floor_inputs", "stop-input-floor-version")):
        for path, fixture in docs[folder].items():
            problems.extend(_capture_value_problems(f"{label}/{path}", fixture, lists, extra))
    for name, keys in (("interactive", _INTERACTIVE_RECORD_KEYS), ("floor", _FLOOR_RECORD_KEYS)):
        problems.extend(_stop_record_value_problems(f"{name} record", docs[name], lists, keys))
    return problems


def _stop_docs() -> dict:
    return {
        "interactive": _load(_STOP_INTERACTIVE_RECORD),
        "floor": _load(_STOP_FLOOR_RECORD),
        "interactive_inputs": _capture_folder(_STOP_INTERACTIVE_INPUTS),
        "floor_inputs": _capture_folder(_STOP_FLOOR_INPUTS),
    }


def _first_stop(docs: dict, record: str = "interactive") -> str:
    return next(e["fixture"] for e in docs[record]["events"] if e["hook_event_name"] == "Stop" and e["session"] == "main")


def _child_fixtures(docs: dict, record: str, hook_event: str) -> tuple:
    event = next(e for e in docs[record]["events"] if e["session"] == "child" and e["hook_event_name"] == hook_event)
    folder = docs["floor_inputs" if record == "floor" else "interactive_inputs"]
    return event, folder[event["fixture"]], folder[event["env"]]


def _stop_carries_agent_id(docs: dict, outcome: str) -> None:
    """A main Stop's fixture carries an agent_id, its event says so, and the record's outcome reads `outcome`."""
    fixture = _first_stop(docs)
    docs["interactive_inputs"][fixture]["agent_id"] = "a0000000000000001"
    _stop_event(docs["interactive"], fixture)["carries_agent_id"] = True
    docs["interactive"]["outcome"]["stop_agent_id"] = outcome


def _child_stop_carries_parent_session(docs: dict) -> None:
    """The child's Stop carries the main session's id, in its fixture and its env fixture alike."""
    main = next(e for e in docs["floor"]["events"] if e["session"] == "main")
    main_id = docs["floor_inputs"][main["fixture"]]["session_id"]
    _, fixture, env = _child_fixtures(docs, "floor", "Stop")
    fixture["session_id"] = env["CLAUDE_CODE_SESSION_ID"] = main_id


def _child_stop_gone(docs: dict, outcome: str) -> None:
    """The child's Stop and its env fixture are gone from the folder and the record, and the outcome reads `outcome`."""
    event, _, _ = _child_fixtures(docs, "floor", "Stop")
    docs["floor"]["events"].remove(event)
    for name in (event["fixture"], event["env"]):
        del docs["floor_inputs"][name]
    docs["floor"]["outcome"]["child_stop_session_id"] = outcome


def _env_session_off(docs: dict) -> None:
    fixture = _first_stop(docs, "floor")
    docs["floor_inputs"][fixture[: -len(".json")] + ".env.json"]["CLAUDE_CODE_SESSION_ID"] = "00000000-0000-4000-8000-000000000199"


def _stray_fixture(docs: dict) -> None:
    docs["floor_inputs"]["99-sample-stop.json"] = copy.deepcopy(docs["floor_inputs"][_first_stop(docs, "floor")])


def _in_first_stop(change, record: str = "interactive"):
    def seeded(docs: dict) -> None:
        folder = docs["floor_inputs" if record == "floor" else "interactive_inputs"]
        change(folder[_first_stop(docs, record)])

    return seeded


def _in_first_env(change):
    def seeded(docs: dict) -> None:
        fixture = _first_stop(docs, "floor")
        change(docs["floor_inputs"][fixture[: -len(".json")] + ".env.json"])

    return seeded


def _path_inside_a_command(fixture: dict) -> None:
    fixture["background_tasks"] = [
        {
            "id": "bsample01",
            "type": "shell",
            "status": "running",
            "description": "Sample task description 01",
            "command": "cat /opt/sample-probe/stop-input-floor-version/tasks/bsample01.output",
        }
    ]


_STOP_OUTCOME_CONTROLS = {
    "stop-carrying-agent-id-reads-present": lambda docs: _stop_carries_agent_id(docs, "present"),
    "child-without-stop-reads-no-stop": lambda docs: _child_stop_gone(docs, "no-stop"),
}

_STOP_OUTCOME_SEEDS = {
    "seeded-stop-carries-agent-id": (
        lambda docs: _stop_carries_agent_id(docs, "absent"),
        "the interactive outcome stop_agent_id disagrees with the fixtures, which show present",
    ),
    "seeded-child-stop-carries-parent-session": (
        _child_stop_carries_parent_session,
        "the floor outcome child_stop_session_id disagrees with the fixtures, which show parent",
    ),
    "seeded-child-stop-missing": (
        lambda docs: _child_stop_gone(docs, "own"),
        "the floor outcome child_stop_session_id disagrees with the fixtures, which show no-stop",
    ),
    "seeded-outcome-not-a-value": (
        lambda docs: docs["floor"]["outcome"].update(stop_agent_id="none"),
        "the floor outcome stop_agent_id is not one of",
    ),
    "seeded-event-off-its-fixture": (
        lambda docs: _stop_event(docs["interactive"], _first_stop(docs)).update(carries_agent_type=True),
        "carries_agent_type is not what its fixture shows",
    ),
    "seeded-env-session-off-its-fixture": (_env_session_off, "its env fixture's CLAUDE_CODE_SESSION_ID is not its fixture's session_id"),
    "seeded-fixture-named-by-no-event": (_stray_fixture, "the fixture 99-sample-stop.json is named by no event"),
    "seeded-fixture-copy-holds-a-real-looking-path": (
        _in_first_stop(_real_looking_cwd),
        "the path '/home/sample-user/probe-repository' is in neither list",
    ),
    "seeded-fixture-pid-matches-no-pattern": (
        _in_first_env(_set(CLAUDE_PID="31337")),
        "the id- or time-shaped value '31337' matches no pattern of the invented list",
    ),
    "seeded-start-time-matches-no-pattern": (
        _in_first_env(_set(claude_start_time=12345678)),
        "the id- or time-shaped number 12345678 matches no pattern",
    ),
    "seeded-text-in-neither-list": (
        _in_first_stop(_set(last_assistant_message="An unlisted reply.")),
        "the last_assistant_message 'An unlisted reply.' is in neither list",
    ),
    "seeded-path-inside-a-longer-string": (
        _in_first_stop(_path_inside_a_command, "floor"),
        "the absolute path '/opt/sample-probe/stop-input-floor-version/tasks/bsample01.output' stands inside a longer string",
    ),
    "seeded-fixture-key-in-no-list": (_in_first_stop(_set(sample_key=True)), "the key 'sample_key' is in no list"),
    "seeded-record-free-text-holds-a-path": (
        lambda docs: docs["floor"]["observations"].append("The capture went to /opt/sample-probe/stop-input-floor-version."),
        "floor record observations: holds the absolute path",
    ),
    "seeded-record-model-in-no-list": (
        lambda docs: docs["interactive"]["model_and_effort"][0].update(model="sample-model"),
        "the model 'sample-model' is not on the Claude Code list",
    ),
    "seeded-floor-key-on-the-interactive-record": (
        lambda docs: docs["interactive"].update(cannot_give_checked=list(_PARAMETERS)),
        "interactive record: the key 'cannot_give_checked' is in no list",
    ),
}


@pytest.mark.parametrize("case", [None, *_STOP_OUTCOME_CONTROLS, *_STOP_OUTCOME_SEEDS], ids=lambda case: case or "real-fixtures")
def test_stop_inputs_outcome(case):
    docs = _stop_docs()
    if case is None:
        assert _stop_outcomes_problems(docs) == []
        assert _stop_by_value_problems(docs) == []
        return
    docs = copy.deepcopy(docs)
    if case in _STOP_OUTCOME_CONTROLS:
        _STOP_OUTCOME_CONTROLS[case](docs)
        assert _stop_outcomes_problems(docs) == []
        return
    change, expect = _STOP_OUTCOME_SEEDS[case]
    change(docs)
    problems = _stop_outcomes_problems(docs) + _stop_by_value_problems(docs)
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# The transcript shapes the round's sessions left are fixtures of each version
# ---------------------------------------------------------------------------

_SHAPES = _SEEDED / "transcript-shapes"
_HOOK_INPUTS = _SEEDED / "hook-inputs"
_ROUND_RECORDS = (
    "first-launch-hook-handoff.json",
    "process-walk-linux.json",
    "claude-pid-across-clear.json",
    "stop-input-interactive.json",
    "stop-input-floor-version.json",
)
_HOOK_FOLDERS = {
    "interactive": "hook-inputs/stop-input-interactive/",
    "print-mode": "hook-inputs/stop-input-interactive/",
    "floor-version": "hook-inputs/stop-input-floor-version/",
}
_RUN_RECORD = re.compile(r"^(?P<session>(?:print-mode/)?[^/]+)/workflows/[^/]+\.json$")
_SUBAGENT = re.compile(r"(?:^|/)subagents/agent-[^/]+\.jsonl$")
_WORKFLOW_AGENT = re.compile(r"(?:^|/)subagents/workflows/[^/]+/agent-[^/]+\.jsonl$")
_TOP_LEVEL = re.compile(r"^(?:print-mode/)?[^/]+\.jsonl$")
_WAIT_TOOLS = {"Monitor", "ScheduleWakeup", "TaskStop"}
_START_SOURCES = {"hook_additional_context", "instructions", "skill_listing", "agent_listing_delta"}
_NO_START_ENTRY = {"resume"}
_NOTIFICATION = "<task-notification>"
_USAGE_CONTEXT = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


def _read_fixture(path: Path):
    if path.suffix == ".jsonl":
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return _load(path)


@functools.cache
def _round_docs() -> dict:
    """Both Stop-input records, every transcript-shape fixture by its path under the folder, every hook-input fixture and
    every record of the round, read once, by the first test body that needs them; a test that changes them changes a copy."""
    return {
        "interactive": _load(_STOP_INTERACTIVE_RECORD),
        "floor": _load(_STOP_FLOOR_RECORD),
        "shapes": {path.relative_to(_SHAPES).as_posix(): _read_fixture(path) for path in sorted(_SHAPES.rglob("*")) if path.is_file()},
        "hook_inputs": {path.relative_to(_SEEDED).as_posix(): _load(path) for path in sorted(_HOOK_INPUTS.rglob("*.json"))},
        "records": {name: _load(_PROBES / name) for name in _ROUND_RECORDS},
    }



def _shape_cells(docs: dict) -> list:
    """Each cell of the transcript shapes: its name in its version's index, its part of a record, its version."""
    version = docs["interactive"].get("claude_code_version")
    cells = [("interactive", docs["interactive"], version)]
    if isinstance(docs["interactive"].get(_PRINT_CELL), dict):
        cells.append(("print-mode", docs["interactive"][_PRINT_CELL], version))
    cells.append(("floor-version", docs["floor"], docs["floor"].get("claude_code_version")))
    return cells


def _index_cell(docs: dict, name: str, version) -> dict:
    index = docs["shapes"].get(f"{version}/index.json")
    cells = index.get("cells") if isinstance(index, dict) and isinstance(index.get("cells"), dict) else {}
    return cells.get(name) if isinstance(cells.get(name), dict) else {}


def _parts(entry: dict, entry_type: str, part_type: str) -> list:
    message = entry.get("message") if isinstance(entry.get("message"), dict) else {}
    content = message.get("content") if entry.get("type") == entry_type else None
    return [part for part in content if isinstance(part, dict) and part.get("type") == part_type] if isinstance(content, list) else []


def _calls(entries: list) -> dict:
    """Each tool call among the entries whose result is among them too, by its id: the call."""
    calls = {part.get("id"): part for entry in entries for part in _parts(entry, "assistant", "tool_use")}
    answered = {part.get("tool_use_id") for entry in entries for part in _parts(entry, "user", "tool_result")}
    return {key: call for key, call in calls.items() if key in answered}


def _attachments(entries: list) -> list:
    return [entry["attachment"] for entry in entries if entry.get("type") == "attachment" and isinstance(entry.get("attachment"), dict)]


def _user_text(entry: dict):
    message = entry.get("message") if isinstance(entry.get("message"), dict) else {}
    return message.get("content") if entry.get("type") == "user" and isinstance(message.get("content"), str) else None


def _stamp(entry: dict):
    try:
        return datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00"))
    except (KeyError, AttributeError, TypeError, ValueError):
        return None


def _span(transcript: list):
    stamps = [stamp for stamp in map(_stamp, transcript) if stamp is not None]
    return (min(stamps), max(stamps)) if stamps else None


def _workflow_problems(seen: dict) -> list[str]:
    """A Workflow call answered, its run record, each agent's transcript and meta file named, and the agents alive at the same time."""
    problems = [] if "Workflow" in {call.get("name") for call in _calls(seen["entries"]).values()} else ["the workflow parameter shows no Workflow call with its result"]
    records = [(rel, document) for rel, document in seen["files"].items() if _RUN_RECORD.match(rel) and isinstance(document, dict)]
    if not records:
        return [*problems, "the workflow parameter names no run record"]
    rel, record = records[0]
    session = _RUN_RECORD.match(rel).group("session")
    agents = [item for item in record.get("workflowProgress") or [] if isinstance(item, dict) and item.get("type") == "workflow_agent"]
    if len(agents) < 2:
        return [*problems, "the run record holds fewer than 2 workflow agents"]
    spans = []
    for agent in agents:
        transcript = f"{session}/subagents/workflows/{record.get('runId')}/agent-{agent.get('agentId')}"
        if f"{transcript}.jsonl" not in seen["files"] or f"{transcript}.meta.json" not in seen["files"]:
            problems.append(f"the workflow parameter does not name the transcript and the meta file of the agent {agent.get('agentId')}")
            continue
        spans.append(_span(seen["files"][f"{transcript}.jsonl"]))
    started = [(agent.get("startedAt"), agent.get("durationMs")) for agent in agents]
    if not all(isinstance(start, int) and isinstance(length, int) for start, length in started):
        problems.append("the run record gives no start and duration of an agent")
    elif max(start for start, _ in started) >= min(start + length for start, length in started):
        problems.append("the run record's agents do not overlap in time")
    if len(spans) >= 2 and (None in spans or max(span[0] for span in spans) >= min(span[1] for span in spans)):
        problems.append("the agents' transcripts do not overlap in time")
    return problems


def _cell_inputs(seen: dict) -> list:
    """Each event of the cell's record with its hook-input fixture."""
    folder = _HOOK_FOLDERS.get(seen["name"], "")
    pairs = []
    for event in seen["cell"].get("events") or []:
        fixture = seen["docs"]["hook_inputs"].get(f"{folder}{event.get('fixture')}") if isinstance(event, dict) else None
        if isinstance(fixture, dict):
            pairs.append((event, fixture))
    return pairs


def _file_role(rel: str, document, sessions: dict):
    """The role a fixture's transcript belongs to: a workflow agent's, a subagent's, or by its session id the main
    session's (before and after the clear command) or the child session's."""
    if _WORKFLOW_AGENT.search(rel):
        return "workflow-agent"
    if _SUBAGENT.search(rel):
        return "subagent"
    if _TOP_LEVEL.match(rel) and isinstance(document, list):
        ids = {entry.get("sessionId") for entry in document if entry.get("sessionId")}
        for role, wanted in sessions.items():
            if ids and ids <= wanted:
                return role
    return None


def _role_problems(seen: dict) -> list[str]:
    """For each role the record names, an assistant entry of a file of that role holds its model and its effort."""
    sessions = {"main": set(), "child-session": set()}
    for event, fixture in _cell_inputs(seen):
        if event.get("session") in ("main", "after-clear"):
            sessions["main"].add(fixture.get("session_id"))
        elif event.get("session") == "child" and event.get("hook_event_name") == "SessionStart":
            sessions["child-session"].add(fixture.get("session_id"))
    problems = []
    for item in seen["cell"].get("model_and_effort") or []:
        held = {
            ((entry.get("message") or {}).get("model"), entry.get("effort"))
            for rel, entries in seen["by_file"].items()
            if _file_role(rel, seen["files"].get(rel), sessions) == item.get("role")
            for entry in entries
            if entry.get("type") == "assistant"
        }
        if (item.get("model"), item.get("effort")) not in held:
            problems.append(f"no assistant entry of the {item.get('role')} role holds the model {item.get('model')!r} and the effort {item.get('effort')!r}")
    return problems


def _notification_problems(seen: dict) -> list[str]:
    """Each notification-only turn: its user entry begins with the tag, and its Stop input is the record's, of the same prompt."""
    problems = []
    folder = _HOOK_FOLDERS.get(seen["name"], "")
    turns = [entry for entry in seen["entries"] if (_user_text(entry) or "").startswith(_NOTIFICATION)]
    if not turns:
        return ["the notification-only-turn parameter shows no user entry that begins with the task-notification tag"]
    stops = seen["part"].get("notification_stop_inputs") if isinstance(seen["part"].get("notification_stop_inputs"), dict) else {}
    named = set()
    for entry in turns:
        fixture = stops.get(entry.get("uuid"))
        stop = seen["docs"]["hook_inputs"].get(fixture) if isinstance(fixture, str) else None
        if not isinstance(stop, dict) or stop.get("hook_event_name") != "Stop":
            problems.append(f"the notification turn {entry.get('uuid')} names no Stop input")
        elif stop.get("prompt_id") != entry.get("promptId"):
            problems.append(f"the Stop input of the notification turn {entry.get('uuid')} carries another prompt_id")
        else:
            named.add(fixture[len(folder) :] if fixture.startswith(folder) else fixture)
    if named != set((seen["cell"].get("notification_turns") or {}).get("stops") or []):
        problems.append("the notification turns' Stop inputs are not the Stops the record lists")
    return problems


def _injection_problems(seen: dict) -> list[str]:
    """The sources the session-start hook ran for are those of the cell's SessionStart inputs, and each of them but resume,
    which writes no entry, has its hook entry beside the injected context, the instructions files and the listings."""
    attachments = _attachments(seen["entries"])
    hooks = {item.get("hookName") for item in attachments if item.get("type") == "hook_success"}
    fired = {fixture.get("source") for event, fixture in _cell_inputs(seen) if fixture.get("hook_event_name") == "SessionStart" and event.get("session") != "child"}
    stated = seen["cell"].get("session_start_sources") if isinstance(seen["cell"].get("session_start_sources"), dict) else {}
    problems = []
    if set(stated.get("hook_ran") or []) != fired:
        problems.append(f"the record's sources the session-start hook ran for are not those of its SessionStart inputs, {sorted(fired, key=str)}")
    written = set(stated.get("injection_in_transcript") or [])
    for source in sorted(fired - _NO_START_ENTRY, key=str):
        if source not in written:
            problems.append(f"the record does not count the {source} source among those whose injection the transcript holds")
    for source in sorted(written, key=str):
        if f"SessionStart:{source}" not in hooks:
            problems.append(f"no session-start hook entry of the {source} source")
    types = {item.get("type") for item in attachments}
    problems.extend(f"no {kind} attachment among the session-start injections" for kind in sorted(_START_SOURCES - types))
    return problems


def _named(seen: dict, names: set) -> set:
    return {call.get("name") for call in _calls(seen["entries"]).values()} & names


def _bash_commands(seen: dict) -> list[str]:
    return [str((call.get("input") or {}).get("command", "")) for call in _calls(seen["entries"]).values() if call.get("name") == "Bash"]


def _timed_problems(seen: dict) -> list[str]:
    """A Bash call and its result, each stamped, the result no earlier than the call."""
    stamps = {}
    for entry in seen["entries"]:
        for part in _parts(entry, "assistant", "tool_use"):
            if part.get("name") == "Bash":
                stamps.setdefault(part.get("id"), [None, None])[0] = _stamp(entry)
        for part in _parts(entry, "user", "tool_result"):
            stamps.setdefault(part.get("tool_use_id"), [None, None])[1] = _stamp(entry)
    if not any(call and result and call <= result for call, result in stamps.values()):
        return ["the bash-with-timing parameter shows no Bash call and result with their times"]
    return []


def _optional_tool_problems(seen: dict) -> list[str]:
    listed = set(_load(_INVENTED_LIST).get("names", []))
    problems = []
    if not any(command.split()[:1] and command.split()[0] in listed for command in _bash_commands(seen)):
        problems.append("the optional-tool-command parameter shows no Bash call of an invented tool")
    if not any(name.startswith("mcp__") for name in (call.get("name") or "" for call in _calls(seen["entries"]).values())):
        problems.append("the optional-tool-command parameter shows no call of a connected server's tool")
    return problems


def _hook_problems(seen: dict) -> list[str]:
    problems = []
    if not any(isinstance(item.get("durationMs"), int) and item["durationMs"] >= 1000 for item in _attachments(seen["entries"]) if item.get("type") == "hook_success"):
        problems.append("the slow-hook-and-deny-hook parameter shows no hook entry that took a second or more")
    refused = [
        entry
        for entry in seen["entries"]
        if any(part.get("is_error") is True for part in _parts(entry, "user", "tool_result"))
        and isinstance(entry.get("permissionDecision"), dict)
        and entry["permissionDecision"].get("source") == "hook"
        and entry["permissionDecision"].get("decision") == "reject"
    ]
    if not refused:
        problems.append("the slow-hook-and-deny-hook parameter shows no call a hook refused")
    return problems


def _memory_problems(seen: dict) -> list[str]:
    problems = []
    reads = [call for call in _calls(seen["entries"]).values() if call.get("name") == "Read"]
    if not any("/memory/" in str((call.get("input") or {}).get("file_path", "")) for call in reads):
        problems.append("the memory-read-and-instructions-load parameter shows no Read call of a memory file")
    if not {"instructions", "nested_memory"} & {item.get("type") for item in _attachments(seen["entries"])}:
        problems.append("the memory-read-and-instructions-load parameter shows no instructions load")
    return problems


def _wait_problems(seen: dict) -> list[str]:
    polls = [command for command in _bash_commands(seen) if "sleep" in command and ("until " in command or "for " in command)]
    if not _named(seen, _WAIT_TOOLS) and not polls:
        return ["the wait-or-poll parameter shows no wait tool call and no poll loop"]
    return []


def _called_problems(parameter: str, names: set):
    def check(seen: dict) -> list[str]:
        missing = names - _named(seen, names)
        return [f"the {parameter} parameter shows no {name} call with its result" for name in sorted(missing)]

    return check


def _subagent_problems(seen: dict) -> list[str]:
    problems = _called_problems("subagent", {"Agent"})(seen)
    transcripts = [rel for rel in seen["files"] if _SUBAGENT.search(rel) and not _WORKFLOW_AGENT.search(rel)]
    if not any(rel[: -len(".jsonl")] + ".meta.json" in seen["files"] for rel in transcripts):
        problems.append("the subagent parameter names no subagent transcript with its meta file")
    return problems


_PARAMETER_CHECKS = {
    "subagent": _subagent_problems,
    "workflow-two-agents-overlapping": _workflow_problems,
    "edit-and-write": _called_problems("edit-and-write", {"Edit", "Write"}),
    "skill": _called_problems("skill", {"Skill"}),
    "wait-or-poll": _wait_problems,
    "bash-with-timing": _timed_problems,
    "optional-tool-command": _optional_tool_problems,
    "slow-hook-and-deny-hook": _hook_problems,
    "session-start-injection-by-source": _injection_problems,
    "model-and-effort-per-role": _role_problems,
    "memory-read-and-instructions-load": _memory_problems,
    "notification-only-turn": _notification_problems,
}


def _parameter_entries(where: str, parameter: str, items: list, files: dict) -> tuple:
    """The entries an index names for one parameter, by file, and what it names that its files do not hold."""
    problems, entries, by_file = [], [], {}
    for item in items:
        rel = item.get("file") if isinstance(item, dict) else None
        document = files.get(rel)
        if document is None:
            problems.append(f"{where}: the parameter {parameter} names {rel}, which is not a fixture of its cell")
            continue
        if not isinstance(document, list):
            continue
        uuids = {entry.get("uuid"): entry for entry in document if entry.get("uuid")}
        chosen = []
        for uuid in item.get("entries") or []:
            if uuid in uuids:
                chosen.append(uuids[uuid])
            else:
                problems.append(f"{where}: the entry {uuid} of {parameter} is not in {rel}")
        for line in item.get("lines") or []:
            if isinstance(line, int) and 1 <= line <= len(document) and not document[line - 1].get("uuid"):
                chosen.append(document[line - 1])
            else:
                problems.append(f"{where}: the line {line} of {parameter} names no entry without a uuid in {rel}")
        entries.extend(chosen)
        by_file[rel] = chosen
    return problems, entries, by_file


def _shape_cell_problems(docs: dict, name: str, cell: dict, version, checked=_PARAMETERS) -> list[str]:
    """One cell: its fixtures exist and name its version, its run record sits beside them, each checked parameter shows
    what it names. Only the floor's cell may name a parameter its version cannot give, and its index then names no
    fixture for it."""
    where = f"the {name} cell"
    part = _index_cell(docs, name, version)
    if not part:
        return [f"{where}: the index of {version} holds no such cell"]
    problems, files = [], {}
    for rel in part.get("files") or []:
        document = docs["shapes"].get(f"{version}/{rel}")
        if document is None:
            problems.append(f"{where}: the fixture {version}/{rel} does not exist")
        else:
            files[rel] = document
    for rel, document in files.items():
        for entry in document if isinstance(document, list) else []:
            if "version" in entry and entry["version"] != version:
                problems.append(f"{where}: an entry of {rel} names the version {entry['version']!r}, not its folder's {version}")
    if not any(_RUN_RECORD.match(rel) for rel in files):
        problems.append(f"{where}: no workflow run record sits beside its transcripts")
    shapes = cell.get("transcript_shapes") if isinstance(cell.get("transcript_shapes"), dict) else {}
    if sorted(shapes) != sorted(_PARAMETERS):
        problems.append(f"{where}: the record does not name each of the twelve parameters once")
    floor = name == "floor-version"
    if not floor and any(key in cell for key in _FLOOR_ONLY_KEYS):
        problems.append(f"{where} names parameters its version cannot give, which only the {_FLOOR} floor may")
    cannot = set(cell.get("cannot_give") or []) if floor else set()
    parameters = part.get("parameters") if isinstance(part.get("parameters"), dict) else {}
    for parameter in checked:
        shown = shapes.get(parameter) if isinstance(shapes.get(parameter), dict) else {}
        if parameter in cannot:
            if shown.get("given") is not False:
                problems.append(f"{where}: the parameter {parameter} the floor cannot give is marked given")
            if parameters.get(parameter):
                problems.append(f"{where}: the index names fixtures for the parameter {parameter} the floor cannot give")
            continue
        if shown.get("given") is not True:
            problems.append(f"{where}: the parameter {parameter} is not given")
        if not isinstance(shown.get("evidence"), str) or not shown["evidence"].strip():
            problems.append(f"{where}: the parameter {parameter} has no evidence")
        items = parameters.get(parameter) if isinstance(parameters.get(parameter), list) else []
        if not items:
            problems.append(f"{where}: the index names no fixture for the parameter {parameter}")
            continue
        if sorted(shown.get("fixtures") or []) != sorted(f"{version}/{item.get('file')}" for item in items if isinstance(item, dict)):
            problems.append(f"{where}: the record's fixtures of {parameter} are not the files its index names")
        missing, entries, by_file = _parameter_entries(where, parameter, items, files)
        problems.extend(missing)
        seen = {"name": name, "cell": cell, "part": part, "docs": docs, "entries": entries, "by_file": by_file, "files": files}
        problems.extend(f"{where}: {problem}" for problem in _PARAMETER_CHECKS[parameter](seen))
    problems.extend(_shape_fact_problems(where, cell, part, files, docs, version))
    return problems


def _shape_fact_problems(where: str, cell: dict, part: dict, files: dict, docs: dict, version) -> list[str]:
    """The record's entry types, out-of-order count and token figures are what the cell's fixtures and index hold."""
    problems = []
    held = {"entry": set(), "attachment": set(), "system": set()}
    for document in files.values():
        for entry in document if isinstance(document, list) else []:
            held["entry"].add(entry.get("type"))
            if entry.get("type") == "attachment":
                held["attachment"].add((entry.get("attachment") or {}).get("type"))
            if entry.get("type") == "system":
                held["system"].add(entry.get("subtype"))
    index = docs["shapes"].get(f"{version}/index.json") or {}
    left = (index.get("left_out") or {}) if isinstance(index, dict) else {}
    recorded = cell.get("entry_types") if isinstance(cell.get("entry_types"), dict) else {}
    for kind, left_key in (("entry", "entry_types"), ("attachment", "attachment_types"), ("system", None)):
        types = set(recorded.get(kind) or [])
        for item in sorted(held[kind] - types, key=str):
            problems.append(f"{where}: the {kind} type {item!r} its fixtures hold is not in the record")
        for item in sorted(types - held[kind]):
            if item not in (left.get(left_key) or {} if left_key else {}):
                problems.append(f"{where}: the record's {kind} type {item!r} is neither in its fixtures nor left out by its index")
    late = sum(len(uuids) for uuids in (part.get("out_of_order") or {}).values())
    if (cell.get("timestamp_order") or {}).get("earlier_than_previous_entry") != late:
        problems.append(f"{where}: the record's count of entries stamped earlier than the one before them is not its index's")
    recorded_tokens = cell.get("token_cross_check") or {}
    index_tokens = part.get("token_cross_check") or {}
    if (
        _token_figures(recorded_tokens) != _token_figures(index_tokens)
        or recorded_tokens.get("run_total_tokens") != index_tokens.get("run_total_tokens")
        or recorded_tokens.get("relation") != index_tokens.get("relation")
    ):
        problems.append(f"{where}: the record's token figures are not its index's")
    return problems


def _token_figures(check: dict) -> list:
    fields = ("agent", "run_record_tokens", "last_request_context", "last_request_output")
    return sorted(tuple(agent.get(field) for field in fields) for agent in check.get("agents") or [] if isinstance(agent, dict))


def _transcript_shape_problems(docs: dict, checked=_PARAMETERS) -> list[str]:
    """Every cell of both records against its fixtures and its index, each checked parameter in every cell, and every
    fixture named by a cell."""
    problems = []
    named = set()
    for name, cell, version in _shape_cells(docs):
        index = docs["shapes"].get(f"{version}/index.json")
        if not isinstance(index, dict) or index.get("claude_code_version") != version:
            problems.append(f"no index names the version {version}")
            continue
        named.update(f"{version}/{rel}" for rel in _index_cell(docs, name, version).get("files") or [])
        problems.extend(_shape_cell_problems(docs, name, cell, version, checked))
    problems.extend(f"the fixture {path} is named by no cell of its version's index" for path in docs["shapes"] if not path.endswith("/index.json") and path not in named)
    return problems


def _shape_part(docs: dict, name: str) -> dict:
    version = docs["floor" if name == "floor-version" else "interactive"]["claude_code_version"]
    return _index_cell(docs, name, version)


def _first_item(docs: dict, name: str, parameter: str) -> dict:
    return next(item for item in _shape_part(docs, name)["parameters"][parameter] if item["entries"])


def _shape_file(docs: dict, name: str, pattern) -> str:
    version = docs["floor" if name == "floor-version" else "interactive"]["claude_code_version"]
    return next(f"{version}/{rel}" for rel in _shape_part(docs, name)["files"] if re.search(pattern, rel))


def _main_transcript(docs: dict, name: str = "interactive") -> list:
    """The cell's largest top-level transcript: its main session's."""
    version = docs["floor" if name == "floor-version" else "interactive"]["claude_code_version"]
    rels = [rel for rel in _shape_part(docs, name)["files"] if _TOP_LEVEL.match(rel)]
    return max((docs["shapes"][f"{version}/{rel}"] for rel in rels), key=len)


def _agents_apart(docs: dict) -> None:
    record = docs["shapes"][_shape_file(docs, "interactive", r"^[^/]+/workflows/[^/]+\.json$")]
    first, second = [item for item in record["workflowProgress"] if item.get("type") == "workflow_agent"][:2]
    second["startedAt"] = first["startedAt"] + first["durationMs"] + 1000


def _stop_of_a_typed_turn(docs: dict) -> None:
    stops = _shape_part(docs, "interactive")["notification_stop_inputs"]
    typed = next(event["fixture"] for event in docs["interactive"]["events"] if event["hook_event_name"] == "Stop" and event["turn"] == "typed")
    stops[next(iter(stops))] = _HOOK_FOLDERS["interactive"] + typed


def _cannot_give_skill(record: str, name: str, index_too: bool = True):
    """The cell says its version cannot give the skill parameter; with `index_too` its index names no fixture for it either."""

    def seeded(docs: dict) -> None:
        docs[record]["cannot_give"] = ["skill"]
        docs[record]["transcript_shapes"]["skill"] = {"fixtures": [], "given": False, "evidence": "The version wrote no Skill call."}
        if index_too:
            _shape_part(docs, name)["parameters"].pop("skill")

    return seeded


def _role_off_its_session(docs: dict) -> None:
    """The child-session role names the main session's model and effort, and the child's transcript leaves the parameter."""
    record = docs["interactive"]
    main = next(item for item in record["model_and_effort"] if item["role"] == "main")
    child = next(item for item in record["model_and_effort"] if item["role"] == "child-session")
    child.update(model=main["model"], effort=main["effort"])
    start = next(e["fixture"] for e in record["events"] if e["session"] == "child" and e["hook_event_name"] == "SessionStart")
    child_file = docs["hook_inputs"][_HOOK_FOLDERS["interactive"] + start]["session_id"] + ".jsonl"
    items = _shape_part(docs, "interactive")["parameters"]["model-and-effort-per-role"]
    items[:] = [item for item in items if item["file"] != child_file]
    shown = record["transcript_shapes"]["model-and-effort-per-role"]["fixtures"]
    shown[:] = [rel for rel in shown if rel != f"{record['claude_code_version']}/{child_file}"]


def _clear_source_dropped(docs: dict) -> None:
    """The record leaves the clear source out of the injections the transcript holds, and the after-clear transcript leaves the parameter."""
    record = docs["interactive"]
    record["session_start_sources"]["injection_in_transcript"].remove("clear")
    after = next(e["fixture"] for e in record["events"] if e["session"] == "after-clear")
    after_file = docs["hook_inputs"][_HOOK_FOLDERS["interactive"] + after]["session_id"] + ".jsonl"
    items = _shape_part(docs, "interactive")["parameters"]["session-start-injection-by-source"]
    items[:] = [item for item in items if item["file"] != after_file]
    shown = record["transcript_shapes"]["session-start-injection-by-source"]["fixtures"]
    shown[:] = [rel for rel in shown if rel != f"{record['claude_code_version']}/{after_file}"]


def _deny_not_by_a_hook(docs: dict) -> None:
    """The refused calls' results keep their error, but no permission decision says a hook refused them."""
    for entry in _main_transcript(docs):
        if (entry.get("permissionDecision") or {}).get("source") == "hook":
            entry.pop("permissionDecision")


_SHAPE_CONTROLS = {"floor-names-a-parameter-it-cannot-give": _cannot_give_skill("floor", "floor-version")}

_SHAPE_SEEDS = {
    "seeded-parameter-without-fixture": (
        lambda docs: _shape_part(docs, "interactive")["parameters"].pop("skill"),
        "the interactive cell: the index names no fixture for the parameter skill",
    ),
    "seeded-listed-entry-not-in-its-file": (
        lambda docs: _first_item(docs, "floor-version", "subagent")["entries"].__setitem__(0, "00000000-0000-4000-8002-000000099999"),
        "the entry 00000000-0000-4000-8002-000000099999 of subagent is not in",
    ),
    "seeded-fixture-missing": (
        lambda docs: docs["shapes"].pop(_shape_file(docs, "print-mode", r"/subagents/agent-[^/]+\.meta\.json$")),
        "does not exist",
    ),
    "seeded-entry-names-another-version": (
        lambda docs: next(entry for entry in _main_transcript(docs) if "version" in entry).update(version=_FLOOR),
        f"names the version '{_FLOOR}', not its folder's",
    ),
    "seeded-record-parameter-not-given": (
        lambda docs: docs["interactive"]["transcript_shapes"]["skill"].update(given=False),
        "the interactive cell: the parameter skill is not given",
    ),
    "seeded-record-fixtures-off-the-index": (
        lambda docs: docs["interactive"][_PRINT_CELL]["transcript_shapes"]["subagent"]["fixtures"].pop(),
        "the print-mode cell: the record's fixtures of subagent are not the files its index names",
    ),
    "seeded-workflow-agents-apart-in-time": (_agents_apart, "the run record's agents do not overlap in time"),
    "seeded-notification-stop-of-a-typed-turn": (_stop_of_a_typed_turn, "carries another prompt_id"),
    "seeded-out-of-order-count-off": (
        lambda docs: docs["floor"]["timestamp_order"].update(earlier_than_previous_entry=docs["floor"]["timestamp_order"]["earlier_than_previous_entry"] + 1),
        "the floor-version cell: the record's count of entries stamped earlier than the one before them is not its index's",
    ),
    "seeded-entry-type-not-in-the-record": (
        lambda docs: docs["floor"]["entry_types"]["entry"].remove("queue-operation"),
        "the entry type 'queue-operation' its fixtures hold is not in the record",
    ),
    "seeded-fixture-named-by-no-cell": (
        lambda docs: docs["shapes"].__setitem__(f"{_FLOOR}/sample.jsonl", []),
        f"the fixture {_FLOOR}/sample.jsonl is named by no cell",
    ),
    "seeded-run-record-missing": (
        lambda docs: docs["shapes"].pop(_shape_file(docs, "floor-version", r"^[^/]+/workflows/[^/]+\.json$")),
        "the floor-version cell: no workflow run record sits beside its transcripts",
    ),
    "seeded-token-figures-off-the-index": (
        lambda docs: docs["interactive"]["token_cross_check"]["agents"][0].update(last_request_output=0),
        "the interactive cell: the record's token figures are not its index's",
    ),
    "seeded-deny-not-by-a-hook": (_deny_not_by_a_hook, "the interactive cell: the slow-hook-and-deny-hook parameter shows no call a hook refused"),
    "seeded-current-version-cannot-give": (
        _cannot_give_skill("interactive", "interactive"),
        f"the interactive cell names parameters its version cannot give, which only the {_FLOOR} floor may",
    ),
    "seeded-floor-cannot-give-what-its-index-shows": (
        _cannot_give_skill("floor", "floor-version", index_too=False),
        "the floor-version cell: the index names fixtures for the parameter skill the floor cannot give",
    ),
    "seeded-session-start-source-dropped": (_clear_source_dropped, "the interactive cell: the record does not count the clear source"),
    "seeded-session-start-source-not-fired": (
        lambda docs: docs["floor"]["session_start_sources"]["hook_ran"].remove("resume"),
        "the floor-version cell: the record's sources the session-start hook ran for are not those of its SessionStart inputs",
    ),
    "seeded-child-role-read-from-the-main-session": (
        _role_off_its_session,
        "the interactive cell: no assistant entry of the child-session role holds the model",
    ),
}


@pytest.mark.parametrize("case", [*_PARAMETERS, *_SHAPE_CONTROLS, *_SHAPE_SEEDS])
def test_transcript_shapes_captured(case):
    if case in _PARAMETERS:
        assert _transcript_shape_problems(_round_docs(), (case,)) == []
        return
    docs = copy.deepcopy(_round_docs())
    if case in _SHAPE_CONTROLS:
        _SHAPE_CONTROLS[case](docs)
        assert _transcript_shape_problems(docs) == []
        return
    change, expect = _SHAPE_SEEDS[case]
    change(docs)
    problems = _transcript_shape_problems(docs)
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# The capture rule's check by value over every fixture of the round
# ---------------------------------------------------------------------------


def _listed_values() -> dict:
    """Every value of the invented list's own sections, and its text patterns, beside what the suite's scan reads."""
    invented = _load(_INVENTED_LIST)
    sections = ("story keys", "epic ids", "run ids", "paths", "addresses", "process names", "names", "texts")
    return {
        "listed": {value for section in sections for value in invented.get(section) or []},
        "text patterns": [re.compile(pattern) for pattern in (invented.get("text patterns") or {}).values()],
    }


def _paths_inside(key, text: str, lists) -> list[str]:
    """The absolute paths a string holds inside it. A shell command is read word by word, as the round's calls are: a word
    that is an absolute path is a path value, on the invented list. A closing tag of Claude Code's markup, a slash command
    it names and a path under a variable are no absolute paths."""
    d = _DISCIPLINE
    found = []
    if key == "command":
        try:
            words = shlex.split(text)
        except ValueError:
            words = text.split()
        for word in words:
            if word.startswith("/") and word != text:
                if word not in lists.listed["path"]:
                    found.append(f"the path {word!r} is in neither list")
                continue
            found.extend(f"the absolute path {token!r} stands inside a longer string" for token in _tokens_inside(word, d) if token != word)
        return found
    return [f"the absolute path {token!r} stands inside a longer string" for token in _tokens_inside(text, d) if token != text]


def _tokens_inside(text: str, d) -> list[str]:
    tokens = []
    for match in d._PATH.finditer(text):
        token = match.group().rstrip(d._TRIM)
        before = text[: match.start()]
        if not re.search(r"[A-Za-z0-9]", token):
            continue
        if before.endswith("<") and text[match.start() + len(token) : match.start() + len(token) + 1] == ">":
            continue  # a closing tag
        if before.endswith("<command-name>"):
            continue  # the slash command a command tag names
        if re.search(r"\$\{?[A-Za-z_][A-Za-z0-9_]*\}?\"?$", before):
            continue  # a path under a variable
        tokens.append(token)
    return tokens


def _listed_only_problems(where: str, document, lists, extra: dict, frame: set = frozenset()) -> list[str]:
    """Every key and every string on a list or matched whole by a pattern, no absolute path inside a longer string, and the suite's scan."""
    keys, values = _claude_code_list()
    invented_keys = lists.id_keys | lists.time_keys
    problems = []

    def listed(text: str) -> bool:
        return (
            text in values
            or text in extra["listed"]
            or lists.matches(text)
            or any(pattern.fullmatch(text) for pattern in extra["text patterns"])
        )

    def visit(data, key=None, top=False) -> None:
        if isinstance(data, dict):
            for name, value in data.items():
                if not (top and name in frame) and name not in keys and name not in invented_keys and not listed(name):
                    problems.append(f"{where}: the key {name!r} is in no list")
                visit(value, name)
        elif isinstance(data, list):
            for value in data:
                visit(value, key)
        elif isinstance(data, str) and data:
            if not listed(data):
                problems.append(f"{where}: the {key} {data!r} is in neither list")
            if data not in values:
                problems.extend(f"{where}: {problem}" for problem in _paths_inside(key, data, lists))

    for document_part in document if isinstance(document, list) else [document]:
        visit(document_part, top=True)
    for key, value in _DISCIPLINE._pairs(document):
        problems.extend(f"{where}: {problem}" for problem in _DISCIPLINE._value_problems(key, value, lists, capture=True))
    return problems


def _transcript_value_problems(where: str, transcript: list, late: list) -> list[str]:
    """Each timestamp parses, the entries stamped earlier than the one before them are those the index lists, and each
    tool result finds its call earlier in the file."""
    problems = []
    last, found, calls = None, [], set()
    for entry in transcript:
        if "timestamp" in entry:
            stamp = _stamp(entry)
            if stamp is None:
                problems.append(f"{where}: the timestamp {entry.get('timestamp')!r} does not parse")
                continue
            if last is not None and stamp < last:
                found.append(entry.get("uuid"))
            last = stamp
        calls.update(part.get("id") for part in _parts(entry, "assistant", "tool_use"))
        for part in _parts(entry, "user", "tool_result"):
            if part.get("tool_use_id") not in calls:
                problems.append(f"{where}: the tool result of {part.get('tool_use_id')} finds no call before it")
    if found != list(late):
        problems.append(f"{where}: the entries stamped earlier than the one before them are not those its index lists")
    return problems


def _run_record_value_problems(where: str, session: str, record: dict, shapes: dict) -> list[str]:
    """Each workflow agent's figure lies between its last request's context and that context plus its output; the total is their sum."""
    problems, figures = [], []
    for item in record.get("workflowProgress") or []:
        if not isinstance(item, dict) or item.get("type") != "workflow_agent":
            continue
        transcript = shapes.get(f"{session}/subagents/workflows/{record.get('runId')}/agent-{item.get('agentId')}.jsonl")
        if not isinstance(transcript, list):
            problems.append(f"{where}: the agent {item.get('agentId')} has no transcript")
            continue
        usage = {}
        for entry in transcript:
            message = entry.get("message") if isinstance(entry.get("message"), dict) else {}
            if entry.get("type") == "assistant" and message.get("id") and isinstance(message.get("usage"), dict):
                usage.pop(message["id"], None)
                usage[message["id"]] = message["usage"]
        if not usage:
            problems.append(f"{where}: the agent {item.get('agentId')}'s transcript holds no request")
            continue
        last = list(usage.values())[-1]
        context = sum(last.get(field) or 0 for field in _USAGE_CONTEXT)
        figure = item.get("tokens")
        figures.append(figure if isinstance(figure, int) else 0)
        if not isinstance(figure, int) or not context <= figure <= context + (last.get("output_tokens") or 0):
            problems.append(f"{where}: the agent {item.get('agentId')}'s figure lies outside its last request's context and that context plus its output")
    if record.get("totalTokens") != sum(figures):
        problems.append(f"{where}: the run's total is not the sum of its agents' figures")
    return problems


def _record_text_problems(name: str, record: dict, lists) -> list[str]:
    """Every string of a record, its print-mode cell's included, read as free text; a kernel call is read word by word,
    each word that is an absolute path on the invented list."""
    problems = []
    for key, value in _DISCIPLINE._pairs(record):
        if not isinstance(value, str):
            continue
        if key == "call":
            problems.extend(f"{name} {key}: {problem}" for problem in _paths_inside("command", value, lists))
        else:
            problems.extend(_free_text_problems(f"{name} {key}", value, lists))
    return problems


_INDEX_KEYS = {"claude_code_version", "cells", "left_out"}
_INDEX_CELL_KEYS = {"folder", "files", "parameters", "out_of_order", "dangling_parents", "token_cross_check", "notification_stop_inputs"}
_INDEX_ITEM_KEYS = {"file", "entries", "lines"}
_INDEX_TOKEN_KEYS = {"run_record", "relation", "run_total_tokens", "agents"}
_INDEX_AGENT_KEYS = {"agent", "transcript", "run_record_tokens", "last_request_context", "last_request_output"}
_INDEX_LEFT_OUT = {"entry_types", "attachment_types", "files"}
_LEFT_OUT_FILES = {"workflow scripts", "workflow journal", "memory folder"}


def _index_problems(path: str, index, docs: dict, lists) -> list[str]:
    """An index holds only the keys it declares: its cells by name, each cell's files, parameters, entries by id, files
    by their path under the version, the Stop inputs of its notification turns, and what it left out, with why."""
    if not isinstance(index, dict):
        return [f"{path}: is not an object"]
    version = path.split("/")[0]
    _, values = _claude_code_list()
    problems = [f"{path}: the key {key!r} is not one the index declares" for key in index if key not in _INDEX_KEYS]

    def undeclared(where: str, item, keys: set) -> list[str]:
        if not isinstance(item, dict):
            return [f"{path}: {where} is not an object"]
        return [f"{path}: the key {key!r} of {where} is not one the index declares" for key in item if key not in keys]

    def ids(where: str, items) -> list[str]:
        return [f"{path}: {where} names {item!r}, which no pattern of the invented list matches" for item in items or [] if not (isinstance(item, str) and lists.matches(item))]

    cells = index.get("cells") if isinstance(index.get("cells"), dict) else {}
    for name, part in cells.items():
        if name not in _HOOK_FOLDERS:
            problems.append(f"{path}: the key {name!r} of the cells is not one the index declares")
        problems.extend(undeclared(f"the cell {name}", part, _INDEX_CELL_KEYS))
        if not isinstance(part, dict):
            continue
        files = set(part.get("files") or [])
        problems.extend(f"{path}: the cell {name} names {rel!r}, which is no fixture of {version}" for rel in files if f"{version}/{rel}" not in docs["shapes"])
        for parameter, items in (part.get("parameters") or {}).items():
            if parameter not in _PARAMETERS:
                problems.append(f"{path}: the key {parameter!r} of the cell {name}'s parameters is not one the index declares")
            for item in items or []:
                problems.extend(undeclared(f"an item of {parameter}", item, _INDEX_ITEM_KEYS))
                if isinstance(item, dict):
                    if item.get("file") not in files:
                        problems.append(f"{path}: an item of {parameter} names {item.get('file')!r}, which is not a file of its cell")
                    problems.extend(ids(f"an item of {parameter}", item.get("entries")))
                    problems.extend(f"{path}: an item of {parameter} names the line {line!r}" for line in item.get("lines") or [] if not isinstance(line, int))
        for key in ("out_of_order", "dangling_parents"):
            for rel, uuids in (part.get(key) or {}).items():
                if rel not in files:
                    problems.append(f"{path}: the key {rel!r} of the cell {name}'s {key} is not a file of its cell")
                problems.extend(ids(f"{key} of {rel}", uuids))
        tokens = part.get("token_cross_check") or {}
        problems.extend(undeclared(f"the cell {name}'s token_cross_check", tokens, _INDEX_TOKEN_KEYS))
        for agent in tokens.get("agents") or [] if isinstance(tokens, dict) else []:
            problems.extend(undeclared("an agent of the token_cross_check", agent, _INDEX_AGENT_KEYS))
        for uuid, fixture in (part.get("notification_stop_inputs") or {}).items():
            problems.extend(ids("notification_stop_inputs", [uuid]))
            if fixture not in docs["hook_inputs"]:
                problems.append(f"{path}: the notification turn {uuid} names {fixture!r}, which is no hook-input fixture")
    left = index.get("left_out") if isinstance(index.get("left_out"), dict) else {}
    problems.extend(undeclared("left_out", left, _INDEX_LEFT_OUT))
    for kind, reasons in left.items():
        for item, reason in (reasons or {}).items() if isinstance(reasons, dict) else []:
            if kind == "files" and item not in _LEFT_OUT_FILES or kind != "files" and item not in values:
                problems.append(f"{path}: the key {item!r} of left_out {kind} is not one the index declares")
            if not isinstance(reason, str) or not reason.strip():
                problems.append(f"{path}: left_out {kind} gives no reason for {item!r}")
            problems.extend(_free_text_problems(f"{path} left_out {kind}", reason, lists))
    return problems


def _round_value_problems(docs: dict) -> list[str]:
    """The capture rule's check by value over every fixture of the round and over the free text of its records."""
    lists = _DISCIPLINE._Lists(_REPO_ROOT)
    extra = _listed_values()
    problems = []
    for path, fixture in docs["hook_inputs"].items():
        frame = _TEAMMATE_FIXTURE_KEYS if path.startswith("hook-inputs/teammate-hook-inputs/") else _HOOK_FIXTURE_KEYS
        problems.extend(_listed_only_problems(path, fixture, lists, extra, frame))
    if not any(path.endswith("/index.json") for path in docs["shapes"]):
        problems.append("the round's transcript shapes hold no fixture to read")
    for folder in ("stop-input-interactive", "stop-input-floor-version"):
        if not any(path.startswith(f"hook-inputs/{folder}/") for path in docs["hook_inputs"]):
            problems.append(f"the round's hook inputs hold no fixture under {folder}/ to read")
    late = {}
    for path, index in docs["shapes"].items():
        if path.endswith("/index.json") and isinstance(index, dict):
            version = path.split("/")[0]
            for part in (index.get("cells") or {}).values():
                late.update({f"{version}/{rel}": uuids for rel, uuids in (part.get("out_of_order") or {}).items()})
            problems.extend(_index_problems(path, index, docs, lists))
            for key, value in _DISCIPLINE._pairs(index):
                problems.extend(f"{path}: {problem}" for problem in _DISCIPLINE._value_problems(key, value, lists, capture=True))
    for path, fixture in docs["shapes"].items():
        if path.endswith("/index.json"):
            continue
        problems.extend(_listed_only_problems(path, fixture, lists, extra))
        if isinstance(fixture, list):
            problems.extend(_transcript_value_problems(path, fixture, late.get(path, [])))
        version, rel = path.split("/", 1)
        match = _RUN_RECORD.match(rel)
        if match and isinstance(fixture, dict):
            problems.extend(_run_record_value_problems(path, f"{version}/{match.group('session')}", fixture, docs["shapes"]))
    for name, record in docs["records"].items():
        problems.extend(_record_text_problems(name, record, lists))
    return problems


def _in_shape(pattern, change, name: str = "interactive"):
    def seeded(docs: dict) -> None:
        change(docs["shapes"][_shape_file(docs, name, pattern)])

    return seeded


def _in_main(change, name: str = "interactive"):
    def seeded(docs: dict) -> None:
        change(_main_transcript(docs, name))

    return seeded


def _first_with(key: str):
    def pick(transcript: list) -> dict:
        return next(entry for entry in transcript if key in entry)

    return pick


def _reply(transcript: list) -> dict:
    return next(part for entry in transcript for part in _parts(entry, "assistant", "text"))


def _result(transcript: list) -> dict:
    return next(part for entry in transcript for part in _parts(entry, "user", "tool_result"))


def _swap_order(transcript: list) -> None:
    """The entry after an in-order pair is stamped an hour before the one before it."""
    stamped = [entry for entry in transcript if _stamp(entry) is not None]
    later = next(b for a, b in zip(stamped, stamped[1:]) if _stamp(a) <= _stamp(b) and _stamp(b).minute > 0)
    later["timestamp"] = "2026-01-01T00:00:00.000Z"


def _first_agent(record: dict) -> dict:
    return next(item for item in record["workflowProgress"] if item.get("type") == "workflow_agent")


_RUN_RECORD_FILE = r"^[^/]+/workflows/[^/]+\.json$"
_FIRST_CLEAR = "hook-inputs/claude-pid-across-clear/before-clear.json"
_FIRST_ENV = "hook-inputs/stop-input-floor-version/01-session-start-sources-sessionstart.env.json"

_VALUE_CONTROLS = {
    "listed-call-holds-its-paths-as-words": lambda docs: next(
        part for entry in _main_transcript(docs) for part in _parts(entry, "assistant", "tool_use") if part.get("name") == "Bash"
    )["input"].update(command=docs["hook_inputs"][_FIRST_CLEAR]["hook_input"]["tool_input"]["command"]),
}

_VALUE_SEEDS = {
    "seeded-teams-variable-outside-the-teammate-fixtures": (
        lambda docs: docs["hook_inputs"][_FIRST_CLEAR].update(teams_variable_in_environment=True),
        f"{_FIRST_CLEAR}: the key 'teams_variable_in_environment' is in no list",
    ),
    "seeded-fixture-copy-holds-a-real-looking-path": (
        _in_main(lambda transcript: _first_with("cwd")(transcript).update(cwd="/home/sample-user/probe-repository")),
        "the path '/home/sample-user/probe-repository' is in neither list",
    ),
    "seeded-fixture-pid-matches-no-pattern": (
        lambda docs: docs["hook_inputs"][_FIRST_CLEAR]["hook_environment"].update(CLAUDE_PID="31337"),
        "the id- or time-shaped value '31337' matches no pattern of the invented list",
    ),
    "seeded-start-time-matches-no-pattern": (
        lambda docs: docs["hook_inputs"][_FIRST_ENV].update(claude_start_time=12345678),
        "the id- or time-shaped number 12345678 matches no pattern",
    ),
    "seeded-text-in-neither-list": (
        _in_main(lambda transcript: _reply(transcript).update(text="An unlisted reply.")),
        "the text 'An unlisted reply.' is in neither list",
    ),
    "seeded-key-in-no-list": (
        _in_main(lambda transcript: transcript[0].update(sample_key=True)),
        "the key 'sample_key' is in no list",
    ),
    "seeded-path-inside-a-longer-string": (
        _in_main(lambda transcript: _reply(transcript).update(text="Read /opt/sample-probe/stop-input-interactive/CLAUDE.md first.")),
        "the absolute path '/opt/sample-probe/stop-input-interactive/CLAUDE.md' stands inside a longer string",
    ),
    "seeded-path-inside-a-command-word": (
        _in_main(lambda transcript: next(
            part for entry in transcript for part in _parts(entry, "assistant", "tool_use") if part.get("name") == "Bash"
        )["input"].update(command="cat --file=/opt/sample-probe/stop-input-interactive/CLAUDE.md")),
        "the absolute path '/opt/sample-probe/stop-input-interactive/CLAUDE.md' stands inside a longer string",
    ),
    "seeded-timestamp-does-not-parse": (
        _in_main(lambda transcript: _first_with("timestamp")(transcript).update(timestamp="2026-01-01T99:00:00.000Z"), "floor-version"),
        "the timestamp '2026-01-01T99:00:00.000Z' does not parse",
    ),
    "seeded-timestamp-out-of-order": (
        _in_main(_swap_order, "print-mode"),
        "the entries stamped earlier than the one before them are not those its index lists",
    ),
    "seeded-tool-result-without-its-call": (
        _in_main(lambda transcript: _result(transcript).update(tool_use_id="toolu_01Sample0000000000009999")),
        "the tool result of toolu_01Sample0000000000009999 finds no call before it",
    ),
    "seeded-run-record-figure-above-its-bound": (
        _in_shape(_RUN_RECORD_FILE, lambda record: [_first_agent(record).update(tokens=_first_agent(record)["tokens"] + 1000), record.update(totalTokens=record["totalTokens"] + 1000)]),
        "figure lies outside its last request's context and that context plus its output",
    ),
    "seeded-run-total-off-the-sum": (
        _in_shape(_RUN_RECORD_FILE, lambda record: record.update(totalTokens=record["totalTokens"] + 1), "floor-version"),
        "the run's total is not the sum of its agents' figures",
    ),
    "seeded-record-steps-hold-a-path": (
        lambda docs: docs["records"]["stop-input-floor-version.json"]["steps"].append("The captures went to /opt/sample-probe/stop-input-floor-version."),
        "stop-input-floor-version.json steps: holds the absolute path",
    ),
    "seeded-record-observation-holds-a-time": (
        lambda docs: docs["records"]["process-walk-linux.json"]["observations"].append("The walk ran at 2031-05-17T09:41:00Z."),
        "process-walk-linux.json observations: holds the id- or time-shaped value",
    ),
    "seeded-print-cell-setup-holds-a-path": (
        lambda docs: docs["records"]["stop-input-interactive.json"][_PRINT_CELL].update(
            setup=docs["records"]["stop-input-interactive.json"][_PRINT_CELL]["setup"] + " The captures went to /opt/sample-probe/stop-input-print-mode."
        ),
        "stop-input-interactive.json setup: holds the absolute path '/opt/sample-probe/stop-input-print-mode.'",
    ),
    "seeded-index-key-undeclared": (
        lambda docs: docs["shapes"]["2.1.337/index.json"].update(note="An unlisted sentence."),
        "2.1.337/index.json: the key 'note' is not one the index declares",
    ),
    "seeded-index-left-out-reason-holds-a-path": (
        lambda docs: docs["shapes"]["2.1.295/index.json"]["left_out"]["files"].update({"workflow journal": "Kept in /opt/sample-probe/journal.jsonl."}),
        "2.1.295/index.json left_out files: holds the absolute path",
    ),
}


@pytest.mark.parametrize("case", [None, *_VALUE_CONTROLS, *_VALUE_SEEDS], ids=lambda case: case or "real-fixtures")
def test_capture_fixtures_hold_listed_values_only(case):
    docs = copy.deepcopy(_round_docs()) if case else _round_docs()
    if case is None:
        assert _round_value_problems(docs) == []
        return
    if case in _VALUE_CONTROLS:
        _VALUE_CONTROLS[case](docs)
        assert _round_value_problems(docs) == []
        return
    change, expect = _VALUE_SEEDS[case]
    change(docs)
    problems = _round_value_problems(docs)
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# The agent-id record is complete
# ---------------------------------------------------------------------------

_AGENT_ID_RECORD = _PROBES / "agent-id-in-forks-and-agents.json"
_AGENT_ID_INPUTS = _HOOK_INPUTS / "agent-id-in-forks-and-agents"
_MAIN_SESSION = "main-session"
# Each caller but the main session, with the agent type its input names.
_AGENT_CALLERS = {"fork": "fork", "subagent": "general-purpose", "workflow-agent": "workflow-subagent"}
# The variables of the hook's environment that name the session and its claude process.
_SESSION_VARIABLES = ("CLAUDE_PID", "CLAUDE_CODE_SESSION_ID")
_AGENT_ID_OUTCOMES = {"agent_id": ("present", "absent"), "session_id": ("parent", "other")}
_SESSION_RECORD_KEYS = {
    "observed",
    "claude_code_version",
    "platform",
    "mode",
    "interactive",
    "through_terminal_multiplexer",
    "setup",
    "steps",
    "observations",
    "outcome_values",
    "outcome",
    "left_under_claude_folder",
}
_AGENT_ID_RECORD_KEYS = {*_SESSION_RECORD_KEYS, "hook_input_fields"}


def _session_problems(record: dict, outcomes) -> list[str]:
    """What the record of an interactive round through a terminal multiplexer holds beside what every record does."""
    problems = _common_problems(record, outcomes)
    if record.get("mode") not in _MODES:
        problems.append("the record names no permission mode")
    if record.get("interactive") is not True:
        problems.append("the record does not say the session was interactive")
    if record.get("through_terminal_multiplexer") is not True:
        problems.append("the record does not say the session ran through a terminal multiplexer")
    return problems


def _agent_id_record_problems(record: dict) -> list[str]:
    """What the agent-id record lacks: the fields a hook saw on the call of the main session and of each caller under it."""
    problems = _session_problems(record, [value for values in _AGENT_ID_OUTCOMES.values() for value in values])
    fields = record.get("hook_input_fields") if isinstance(record.get("hook_input_fields"), dict) else {}
    for caller in (_MAIN_SESSION, *_AGENT_CALLERS):
        if not isinstance(fields.get(caller), list) or not fields[caller]:
            problems.append(f"the record does not list the hook-input fields of the {caller}'s call")
    return problems


_SESSION_SEEDS = {
    "seeded-version-missing": (_without("claude_code_version"), "names no Claude Code version"),
    "seeded-platform-not-this-machine": (_other_platform, "platform is not this machine's"),
    "seeded-mode-missing": (_without("mode"), "names no permission mode"),
    "seeded-not-interactive": (_set(interactive=False), "the session was interactive"),
    "seeded-not-through-a-multiplexer": (_set(through_terminal_multiplexer=False), "ran through a terminal multiplexer"),
    "seeded-claude-folder-listing-missing": (_without("left_under_claude_folder"), "no listing of what the round left"),
    "seeded-claude-folder-listing-not-empty": (_left_behind_too, "left 1 item(s) under the Claude folder"),
}

_AGENT_ID_SEEDS = {
    **_SESSION_SEEDS,
    "seeded-observations-missing": (_without("observations"), "the record has no observations"),
    "seeded-outcome-value-unexplained": (
        lambda record: record["outcome_values"].pop("parent"),
        "does not say what each outcome value means",
    ),
    "seeded-workflow-agent-fields-missing": (
        lambda record: record["hook_input_fields"].pop("workflow-agent"),
        "does not list the hook-input fields of the workflow-agent's call",
    ),
}


@pytest.mark.parametrize("case", [None, *_AGENT_ID_SEEDS], ids=lambda case: case or "real-record")
def test_agent_id_record_complete(case):
    if case is None:
        assert _agent_id_record_problems(_load(_AGENT_ID_RECORD)) == []
        return
    change, expect = _AGENT_ID_SEEDS[case]
    problems = _agent_id_record_problems(_seeded_record(_AGENT_ID_RECORD, change))
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# The four hook inputs are fixtures, and the agent-id outcome is what they show
# ---------------------------------------------------------------------------


def _agent_id_shown(hook: dict, parent: dict) -> dict:
    """The outcome of one caller, read from its hook input beside the main session's."""
    session = hook.get("session_id")
    return {
        "agent_id": "present" if isinstance(hook.get("agent_id"), str) and hook["agent_id"] else "absent",
        "session_id": "parent" if session and session == parent.get("session_id") else "other",
    }


def _agent_id_outcome_problems(record: dict, fixtures: dict) -> list[str]:
    """Each fixture is the PreToolUse input of its caller's Bash call, its environment is the main session's, its fields
    are those the record lists, and the record's outcome is what the fixtures show against the main session's."""
    names = {f"{caller}.json": caller for caller in (_MAIN_SESSION, *_AGENT_CALLERS)}
    problems = [f"the fixture {name} is no caller's hook input" for name in sorted(set(fixtures) - set(names))]
    stated_fields = record.get("hook_input_fields") if isinstance(record.get("hook_input_fields"), dict) else {}
    hooks, environments = {}, {}
    for name, caller in names.items():
        fixture = fixtures.get(name)
        if fixture is None:
            problems.append(f"the hook input of the {caller}'s call is not a fixture")
            continue
        hook = hooks[caller] = fixture.get("hook_input") if isinstance(fixture.get("hook_input"), dict) else {}
        environment = fixture.get("hook_environment") if isinstance(fixture.get("hook_environment"), dict) else {}
        if fixture.get("claude_code_version") != record.get("claude_code_version"):
            problems.append(f"the fixture {name} is not from the version the record names")
        if (hook.get("hook_event_name"), hook.get("tool_name")) != ("PreToolUse", "Bash"):
            problems.append(f"the fixture {name} is not the PreToolUse input of a Bash call")
        if hook.get("agent_type") != _AGENT_CALLERS.get(caller):
            problems.append(f"the fixture {name} is not from the {caller}: its agent_type is {hook.get('agent_type')!r}")
        environments[caller] = {variable: environment.get(variable) for variable in _SESSION_VARIABLES}
        for variable, value in environments[caller].items():
            if not value:
                problems.append(f"the fixture {name} holds no {variable} from the hook's environment")
            elif value != environments.get(_MAIN_SESSION, environments[caller])[variable]:
                problems.append(f"the fixture {name} is from another session: its {variable} is not the main session's")
        if stated_fields.get(caller) != list(hook):
            problems.append(f"the hook-input fields of the {caller}'s call differ from its fixture's")
    parent = hooks.get(_MAIN_SESSION, {})
    if hooks.get(_MAIN_SESSION) is not None:
        if "agent_id" in parent:
            problems.append("the main session's hook input carries an agent_id")
        if parent.get("permission_mode") != record.get("mode"):
            problems.append("the main session's hook input is not from the mode the record names")
        if environments[_MAIN_SESSION]["CLAUDE_CODE_SESSION_ID"] != parent.get("session_id"):
            problems.append("the main session's CLAUDE_CODE_SESSION_ID is not its hook input's session_id")
    ids = [hook["agent_id"] for hook in hooks.values() if hook.get("agent_id")]
    if len(set(ids)) != len(ids):
        problems.append("two callers' hook inputs carry one agent_id")
    outcome = record.get("outcome") if isinstance(record.get("outcome"), dict) else {}
    if sorted(outcome) != sorted(_AGENT_CALLERS):
        problems.append(f"the outcome does not state each of {tuple(_AGENT_CALLERS)}")
    for caller, stated in outcome.items():
        stated = stated if isinstance(stated, dict) else {}
        if sorted(stated) != sorted(_AGENT_ID_OUTCOMES) or any(stated[key] not in _AGENT_ID_OUTCOMES[key] for key in stated):
            problems.append(f"the outcome of the {caller} is not one value each of agent_id and session_id: {stated!r}")
        if caller in hooks and caller in _AGENT_CALLERS and stated != _agent_id_shown(hooks[caller], parent):
            problems.append(f"the outcome of the {caller} disagrees with its fixture")
    return problems


def _agent_id_by_value_problems(record: dict, fixtures: dict) -> list[str]:
    lists = _DISCIPLINE._Lists(_REPO_ROOT)
    extra = _listed_values()
    keys, values = _claude_code_list()
    problems = [
        problem for name, fixture in sorted(fixtures.items()) for problem in _listed_only_problems(name, fixture, lists, extra, _HOOK_FIXTURE_KEYS)
    ]
    problems.extend(_record_value_problems("record", record, _AGENT_ID_RECORD_KEYS, lists))
    stated_fields = record.get("hook_input_fields") or {}
    problems.extend(f"record hook_input_fields: {caller!r} is no caller" for caller in stated_fields if caller not in (_MAIN_SESSION, *_AGENT_CALLERS))
    for field in sorted({field for fields in stated_fields.values() for field in fields}):
        if field not in keys:
            problems.append(f"record: the hook-input field {field!r} is not on the Claude Code list")
    for key in ("claude_code_version", "mode"):
        if record.get(key) not in values:
            problems.append(f"record: the {key} {record.get(key)!r} is not on the Claude Code list")
    return problems


def _in_caller(caller: str, change):
    return _in_hook_input(f"{caller}.json", change)


def _agent_id_gone(docs: dict) -> None:
    """The workflow agent's fixture carries no agent_id, and the record lists its fields so, but keeps its outcome."""
    del docs["fixtures"]["workflow-agent.json"]["hook_input"]["agent_id"]
    docs["record"]["hook_input_fields"]["workflow-agent"].remove("agent_id")


def _every_environment_off(docs: dict) -> None:
    for fixture in docs["fixtures"].values():
        fixture["hook_environment"]["CLAUDE_CODE_SESSION_ID"] = "00000000-0000-4000-8000-000000000008"


_AGENT_ID_OUTCOME_SEEDS = {
    "seeded-outcome-disagrees-with-its-fixture": (
        _in_record(lambda record: record["outcome"]["subagent"].update(agent_id="absent")),
        "the outcome of the subagent disagrees with its fixture",
    ),
    "seeded-fixture-carries-no-agent-id": (_agent_id_gone, "the outcome of the workflow-agent disagrees with its fixture"),
    "seeded-fixture-from-another-session": (
        _in_caller("fork", _set(session_id="00000000-0000-4000-8000-000000000008")),
        "the outcome of the fork disagrees with its fixture",
    ),
    "seeded-outcome-not-a-value": (
        _in_record(lambda record: record["outcome"]["fork"].update(session_id="same")),
        "the outcome of the fork is not one value each",
    ),
    "seeded-outcome-lacks-a-caller": (_in_record(lambda record: record["outcome"].pop("workflow-agent")), "the outcome does not state each of"),
    "seeded-fixture-missing": (lambda docs: docs["fixtures"].pop("fork.json"), "the hook input of the fork's call is not a fixture"),
    "seeded-main-session-fixture-missing": (
        lambda docs: docs["fixtures"].pop("main-session.json"),
        "the hook input of the main-session's call is not a fixture",
    ),
    "seeded-main-session-carries-an-agent-id": (
        _in_caller(_MAIN_SESSION, _set(agent_id="a0000000000000017")),
        "the main session's hook input carries an agent_id",
    ),
    "seeded-two-callers-share-an-agent-id": (
        lambda docs: docs["fixtures"]["fork.json"]["hook_input"].update(agent_id=docs["fixtures"]["subagent.json"]["hook_input"]["agent_id"]),
        "two callers' hook inputs carry one agent_id",
    ),
    "seeded-two-fixtures-swapped": (
        lambda docs: docs["fixtures"].update({"fork.json": docs["fixtures"]["subagent.json"], "subagent.json": docs["fixtures"]["fork.json"]}),
        "the fixture fork.json is not from the fork",
    ),
    "seeded-fixture-from-another-version": (
        _in_fixture("subagent.json", _set(claude_code_version=_FLOOR)),
        "the fixture subagent.json is not from the version the record names",
    ),
    "seeded-fields-differ-from-the-fixture": (
        _in_record(lambda record: record["hook_input_fields"]["fork"].remove("agent_type")),
        "the hook-input fields of the fork's call differ from its fixture's",
    ),
    "seeded-fixture-copy-holds-a-real-looking-path": (
        _in_caller("fork", _real_looking_cwd),
        "fork.json: the cwd ",
    ),
    "seeded-fixture-agent-id-matches-no-pattern": (
        _in_caller("subagent", _set(agent_id="a1b2c3d4e5f607182")),
        "the id- or time-shaped value 'a1b2c3d4e5f607182' matches no pattern",
    ),
    "seeded-fixture-agent-id-is-an-outcome-word": (
        _in_caller("fork", _set(agent_id="absent")),
        "fork.json: the id- or time-shaped value 'absent' matches no pattern",
    ),
    "seeded-fixture-environment-names-another-session": (
        _in_fixture("fork.json", lambda fixture: fixture["hook_environment"].update(CLAUDE_CODE_SESSION_ID="00000000-0000-4000-8000-000000000008")),
        "the fixture fork.json is from another session: its CLAUDE_CODE_SESSION_ID is not the main session's",
    ),
    "seeded-fixture-environment-names-another-process": (
        _in_fixture("workflow-agent.json", lambda fixture: fixture["hook_environment"].update(CLAUDE_PID="424299")),
        "the fixture workflow-agent.json is from another session: its CLAUDE_PID is not the main session's",
    ),
    "seeded-every-environment-off-the-hook-inputs": (
        _every_environment_off,
        "the main session's CLAUDE_CODE_SESSION_ID is not its hook input's session_id",
    ),
    "seeded-fields-of-an-unknown-caller": (
        _in_record(lambda record: record["hook_input_fields"].update({"/home/sample-user/x": ["session_id"]})),
        "record hook_input_fields: '/home/sample-user/x' is no caller",
    ),
    "seeded-record-free-text-holds-a-path": (
        _in_record(lambda record: record["steps"].append("The captures went to /opt/sample-probe/agent-ids.")),
        "record steps: holds the absolute path",
    ),
}


@pytest.mark.parametrize("case", [None, *_AGENT_ID_OUTCOME_SEEDS], ids=lambda case: case or "real-fixtures")
def test_agent_id_outcome_stated(case):
    docs = {"record": _load(_AGENT_ID_RECORD), "fixtures": _hook_fixtures(_AGENT_ID_INPUTS)}
    if case is None:
        assert _agent_id_outcome_problems(docs["record"], docs["fixtures"]) == []
        assert _agent_id_by_value_problems(docs["record"], docs["fixtures"]) == []
        return
    change, expect = _AGENT_ID_OUTCOME_SEEDS[case]
    change(docs)
    problems = _agent_id_outcome_problems(docs["record"], docs["fixtures"]) + _agent_id_by_value_problems(docs["record"], docs["fixtures"])
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# The record of rearm.py in a moved checkout is complete
# ---------------------------------------------------------------------------

_MOVED_RECORD = _PROBES / "moved-folder-rearm.json"
_MOVED_SEQUENCE = _PROBES / "moved-folder-rearm-sequence.json"
_BROKEN = "broken"
_ENTRIES = "entries"
_STATES = (_BROKEN, _ENTRIES, "never")
_CALL_KEYS = {"allowed", "refusal"}
_REARM_KEYS = {"claudecode_in_environment", "output", "exit_code"}
_MOVED_RECORD_KEYS = {*_SESSION_RECORD_KEYS, "call_after_move", "rearm", "call_after_rearm"}
_SEQUENCE_KEYS = {"claude_code_version", "sequence"}
# The parts of rearm.py's refusal on a broken pin pair the record must hold, the last of them its end.
_REFUSES = "UltraCode-Goal: rearm.py refuses: "
_WROTE_NOTHING = " It re-arms nothing and writes nothing. "
_READS_BROKEN = " The pin library reads this repository's pin pair as broken, "
_BROKEN_WAY_OUT = re.compile(
    r" The way out: a broken-state ruling in the step log, .* the line "
    r'\{"schema": 1, "entry": "broken-state-ruling", "written_at": "[^"]+"\} to the step log, /\S+/step-log\.jsonl \(.*\); '
    r"then preflight's segment launch from the project root, which consumes it and arms UCG's hooks there\.\n\Z"
)
_SEQUENCE_STEPS = {
    "launch": {"step", "checkout", "guard_command", "opt_in_state_after"},
    "move": {"step", "from", "to", "opt_in_state_after"},
    "rearm": {"step", "typed_in", "exit_code", "opt_in_state_after"},
}


def _text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _moved_record_problems(record: dict) -> list[str]:
    """What the record lacks: the refusal after the move, what rearm.py printed and returned outside any session, and
    whether the call after it was allowed."""
    problems = _session_problems(record, _STATES)
    parts = {key: record.get(key) if isinstance(record.get(key), dict) else {} for key in ("call_after_move", "rearm", "call_after_rearm")}
    if parts["call_after_move"].get("allowed") is not False or not _text(parts["call_after_move"].get("refusal")):
        problems.append("the record does not hold the refusal Claude Code gave on the call after the move")
    if parts["rearm"].get("claudecode_in_environment") is not False:
        problems.append("the record does not say the terminal rearm.py was typed in had no CLAUDECODE")
    if not _text(parts["rearm"].get("output")):
        problems.append("the record does not hold what rearm.py printed")
    if type(parts["rearm"].get("exit_code")) is not int:
        problems.append("the record does not hold the exit code of rearm.py")
    allowed = parts["call_after_rearm"].get("allowed")
    if not isinstance(allowed, bool):
        problems.append("the record does not say whether the call after rearm.py was allowed")
    elif allowed is not True and not _text(parts["call_after_rearm"].get("refusal")):
        problems.append("the record does not hold the refusal Claude Code gave on the call after rearm.py")
    if allowed is True and "refusal" in parts["call_after_rearm"]:
        problems.append("the record says the call after rearm.py was allowed, and holds a refusal of it")
    return problems


def _in_part(part: str, change):
    def seeded(record: dict) -> None:
        change(record[part])

    return seeded


_MOVED_SEEDS = {
    **_SESSION_SEEDS,
    "seeded-outcome-value-unexplained": (
        lambda record: record["outcome_values"].pop("never"),
        "does not say what each outcome value means",
    ),
    "seeded-refusal-after-the-move-missing": (
        _in_part("call_after_move", _drop("refusal")),
        "does not hold the refusal Claude Code gave on the call after the move",
    ),
    "seeded-call-after-the-move-allowed": (
        _in_part("call_after_move", _set(allowed=True)),
        "does not hold the refusal Claude Code gave on the call after the move",
    ),
    "seeded-rearm-typed-inside-a-session": (_in_part("rearm", _set(claudecode_in_environment=True)), "had no CLAUDECODE"),
    "seeded-rearm-output-missing": (_in_part("rearm", _set(output="")), "does not hold what rearm.py printed"),
    "seeded-rearm-exit-code-missing": (_in_part("rearm", _drop("exit_code")), "does not hold the exit code of rearm.py"),
    "seeded-call-after-rearm-missing": (_without("call_after_rearm"), "does not say whether the call after rearm.py was allowed"),
    "seeded-refusal-after-rearm-missing": (
        _in_part("call_after_rearm", _drop("refusal")),
        "does not hold the refusal Claude Code gave on the call after rearm.py",
    ),
    "seeded-call-after-rearm-allowed-and-refused": (
        _in_part("call_after_rearm", _set(allowed=True)),
        "says the call after rearm.py was allowed, and holds a refusal of it",
    ),
}


@pytest.mark.parametrize("case", [None, *_MOVED_SEEDS], ids=lambda case: case or "real-record")
def test_moved_folder_rearm_record_complete(case):
    if case is None:
        assert _moved_record_problems(_load(_MOVED_RECORD)) == []
        return
    change, expect = _MOVED_SEEDS[case]
    problems = _moved_record_problems(_seeded_record(_MOVED_RECORD, change))
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# The move and rearm.py are a fixture, and the outcome is the state it shows after rearm.py
# ---------------------------------------------------------------------------


def _rearm_output_problems(output: str, rearm: dict) -> list[str]:
    """What rearm.py printed agrees with its exit code and the state after it. Where it exited other than 0, that is one
    refusal that wrote nothing, and, on a broken pin pair, one kept whole, down to the way out it ends with."""
    if f"typed in {rearm.get('typed_in')}," not in output:
        return ["what rearm.py printed does not name the folder it was typed in"]
    if rearm.get("exit_code") == 0:
        return ["rearm.py exited 0, and what it printed is a refusal"] if output.startswith(_REFUSES) else []
    problems = []
    if not output.startswith(_REFUSES) or output.count("\n") != 1 or not output.endswith("\n"):
        problems.append("rearm.py did not exit 0, and what it printed is not one line of refusal")
    if _WROTE_NOTHING not in output:
        problems.append("rearm.py did not exit 0, and what it printed does not say that it re-armed nothing and wrote nothing")
    broken = rearm.get("opt_in_state_after") == _BROKEN
    if broken != (_READS_BROKEN in output):
        problems.append("what rearm.py printed disagrees with the sequence on whether the pin pair reads as broken")
    if broken and not _BROKEN_WAY_OUT.search(output):
        problems.append("what rearm.py printed does not end with the way out of a broken pin pair")
    return problems


def _moved_outcome_problems(record: dict, fixture: dict) -> list[str]:
    """The sequence is a launch, the move of its checkout and rearm.py typed where it went, each with the state after it;
    the kept texts are the guard's failed start and what rearm.py printed there; the record's outcome is the state after
    rearm.py."""
    problems = []
    if fixture.get("claude_code_version") != record.get("claude_code_version"):
        problems.append("the sequence is not from the version the record names")
    steps = fixture.get("sequence") if isinstance(fixture.get("sequence"), list) else []
    if [step.get("step") for step in steps] != list(_SEQUENCE_STEPS):
        return [*problems, f"the sequence is not the steps {tuple(_SEQUENCE_STEPS)}, in that order"]
    launch, move, rearm = steps
    for step in steps:
        if step.get("opt_in_state_after") not in _STATES:
            problems.append(f"the sequence gives no state after the step {step['step']}")
    if launch.get("opt_in_state_after") != _ENTRIES:
        problems.append("the sequence's launch did not leave the repository pinned")
    if move.get("opt_in_state_after") != _BROKEN:
        problems.append("the sequence's move did not leave the pin pair broken")
    if not _text(move.get("from")) or move["from"] != launch.get("checkout") or move["from"] == move.get("to"):
        problems.append("the sequence does not move the checkout its launch pinned to another path")
    if not _text(move.get("to")) or rearm.get("typed_in") != move["to"]:
        problems.append("rearm.py was not typed in the moved checkout")
    stated = {key: record.get(key) if isinstance(record.get(key), dict) else {} for key in ("call_after_move", "rearm", "call_after_rearm", "outcome")}
    for key in ("call_after_move", "call_after_rearm"):
        start, _, error = str(stated[key].get("refusal")).partition("]: ")
        if stated[key].get("allowed") is False and (start != f"PreToolUse:Bash hook error: [{launch.get('guard_command')}" or not error.strip()):
            problems.append(f"the refusal of the {key.replace('_', ' ')} is not the hook error of the guard command the launch armed")
    problems.extend(_rearm_output_problems(str(stated["rearm"].get("output")), rearm))
    if stated["rearm"].get("exit_code") != rearm.get("exit_code"):
        problems.append("the exit code of rearm.py differs from the sequence's")
    outcome = stated["outcome"]
    if set(outcome) != {"state_after_rearm"} or outcome["state_after_rearm"] not in _STATES:
        problems.append(f"the outcome is not a state_after_rearm out of {_STATES}: {record.get('outcome')!r}")
    elif outcome["state_after_rearm"] != rearm.get("opt_in_state_after"):
        problems.append("the outcome disagrees with the state the sequence shows after rearm.py")
    return problems


def _moved_by_value_problems(record: dict, fixture: dict) -> list[str]:
    """The capture rule's check by value over the sequence and the record: the kept texts hold listed paths and invented
    ids and times alone, the record's free text no path at all."""
    d = _DISCIPLINE
    lists = d._Lists(_REPO_ROOT)
    _, values = _claude_code_list()
    problems = _record_value_problems("record", record, _MOVED_RECORD_KEYS, lists)
    for part, keys in (("call_after_move", _CALL_KEYS), ("rearm", _REARM_KEYS), ("call_after_rearm", _CALL_KEYS)):
        problems.extend(f"record {part}: the key {key!r} is in no list" for key in record.get(part) or {} if key not in keys)
    for key in ("claude_code_version", "mode"):
        if record.get(key) not in values:
            problems.append(f"record: the {key} {record.get(key)!r} is not on the Claude Code list")
    problems.extend(f"sequence: the key {key!r} is in no list" for key in fixture if key not in _SEQUENCE_KEYS)
    for step in fixture.get("sequence") or []:
        where = f"sequence {step.get('step')}"
        problems.extend(f"{where}: the key {key!r} is in no list" for key in step if key not in _SEQUENCE_STEPS.get(step.get("step"), ()))
        problems.extend(_command_problems(f"{where} guard_command", step.get("guard_command"), lists))
        for key in ("checkout", "from", "to", "typed_in"):
            if key in step and step[key] not in lists.listed["path"]:
                problems.append(f"{where}: the {key} {step[key]!r} is in neither list")
    for key, value in d._pairs(fixture):
        problems.extend(f"sequence: {problem}" for problem in d._value_problems(key, value, lists, capture=False))
    return problems


_UNLISTED_CHECKOUT = "/srv/sample-unlisted/checkout"


def _in_step(index: int, change):
    def seeded(docs: dict) -> None:
        change(docs["fixture"]["sequence"][index])

    return seeded


def _in_record_part(part: str, change):
    return _in_record(_in_part(part, change))


def _in_rearm_output(change):
    return _in_record_part("rearm", lambda rearm: rearm.update(output=change(rearm["output"])))


def _exit_code_0(docs: dict) -> None:
    """The record and the sequence both say rearm.py exited 0, but keep what it printed."""
    docs["record"]["rearm"]["exit_code"] = docs["fixture"]["sequence"][2]["exit_code"] = 0


_MOVED_OUTCOME_SEEDS = {
    "seeded-outcome-disagrees-with-the-sequence": (
        _in_record_part("outcome", _set(state_after_rearm=_ENTRIES)),
        "the outcome disagrees with the state the sequence shows after rearm.py",
    ),
    "seeded-sequence-shows-another-state": (
        _in_step(2, _set(opt_in_state_after=_ENTRIES)),
        "the outcome disagrees with the state the sequence shows after rearm.py",
    ),
    "seeded-outcome-not-a-value": (_in_record_part("outcome", _set(state_after_rearm="sound")), "the outcome is not a state_after_rearm out of"),
    "seeded-sequence-lacks-the-move": (lambda docs: docs["fixture"]["sequence"].pop(1), "the sequence is not the steps"),
    "seeded-state-after-the-move-missing": (_in_step(1, _drop("opt_in_state_after")), "gives no state after the step move"),
    "seeded-pin-sound-after-the-move": (_in_step(1, _set(opt_in_state_after=_ENTRIES)), "the sequence's move did not leave the pin pair broken"),
    "seeded-launch-pinned-nothing": (_in_step(0, _set(opt_in_state_after="never")), "did not leave the repository pinned"),
    "seeded-checkout-not-moved": (
        lambda docs: docs["fixture"]["sequence"][1].update(to=docs["fixture"]["sequence"][1]["from"]),
        "does not move the checkout its launch pinned to another path",
    ),
    "seeded-rearm-typed-elsewhere": (
        lambda docs: docs["fixture"]["sequence"][2].update(typed_in=docs["fixture"]["sequence"][0]["checkout"]),
        "rearm.py was not typed in the moved checkout",
    ),
    "seeded-sequence-from-another-version": (
        lambda docs: docs["fixture"].update(claude_code_version=_FLOOR),
        "the sequence is not from the version the record names",
    ),
    "seeded-refusal-names-another-command": (
        _in_record_part("call_after_rearm", _set(refusal="PreToolUse:Bash hook error: [another command]: it failed\n")),
        "the refusal of the call after rearm is not the hook error of the guard command the launch armed",
    ),
    "seeded-refusal-is-no-hook-error": (
        lambda docs: docs["record"]["call_after_move"].update(refusal=f"ran: {docs['fixture']['sequence'][0]['guard_command']}"),
        "the refusal of the call after move is not the hook error of the guard command the launch armed",
    ),
    "seeded-rearm-output-cut": (
        _in_rearm_output(lambda output: output.split(" The way out: ")[0] + "\n"),
        "what rearm.py printed does not end with the way out of a broken pin pair",
    ),
    "seeded-rearm-output-says-it-re-armed": (
        _in_rearm_output(lambda output: output.replace("rearm.py refuses: it", "rearm.py re-armed UCG's hooks: it")),
        "rearm.py did not exit 0, and what it printed is not one line of refusal",
    ),
    "seeded-rearm-output-says-it-wrote-a-pin": (
        _in_rearm_output(lambda output: output.replace("It re-arms nothing and writes nothing.", "It wrote a new pin.")),
        "what it printed does not say that it re-armed nothing and wrote nothing",
    ),
    "seeded-rearm-output-says-the-pin-is-sound": (
        _in_rearm_output(lambda output: output.replace("pin pair as broken", "pin pair as sound")),
        "what rearm.py printed disagrees with the sequence on whether the pin pair reads as broken",
    ),
    "seeded-refusal-with-exit-code-0": (_exit_code_0, "rearm.py exited 0, and what it printed is a refusal"),
    "seeded-exit-code-differs": (_in_record_part("rearm", _set(exit_code=0)), "the exit code of rearm.py differs from the sequence's"),
    "seeded-fixture-copy-holds-a-real-looking-path": (
        _in_step(1, _set(to=_UNLISTED_CHECKOUT)),
        f"sequence move: the to {_UNLISTED_CHECKOUT!r} is in neither list",
    ),
    "seeded-refusal-holds-a-real-looking-path": (
        _in_record_part("call_after_move", lambda call: call.update(refusal=call["refusal"] + f"The checkout was {_UNLISTED_CHECKOUT}.")),
        f"record: the path {_UNLISTED_CHECKOUT!r} is in neither list",
    ),
    "seeded-rearm-output-holds-a-real-looking-time": (
        _in_record_part("rearm", lambda rearm: rearm.update(output=rearm["output"].replace("2026-01-01T", "2031-05-17T"))),
        "record: the id- or time-shaped value '2031-05-17T00:00:00Z' matches no pattern",
    ),
    "seeded-record-free-text-holds-a-path": (
        _in_record(lambda record: record["steps"].append("The checkout stood at /opt/sample-probe/moved-folder/after.")),
        "record steps: holds the absolute path",
    ),
}


@pytest.mark.parametrize("case", [None, *_MOVED_OUTCOME_SEEDS], ids=lambda case: case or "real-sequence")
def test_moved_folder_rearm_outcome_stated(case):
    docs = {"record": _load(_MOVED_RECORD), "fixture": _load(_MOVED_SEQUENCE)}
    if case is None:
        assert _moved_outcome_problems(docs["record"], docs["fixture"]) == []
        assert _moved_by_value_problems(docs["record"], docs["fixture"]) == []
        return
    change, expect = _MOVED_OUTCOME_SEEDS[case]
    change(docs)
    problems = _moved_outcome_problems(docs["record"], docs["fixture"]) + _moved_by_value_problems(docs["record"], docs["fixture"])
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# The record of a resumed session's mods folder is complete
# ---------------------------------------------------------------------------

_RESUMED_RECORD = _PROBES / "session-mods-resumed-run.json"
_RESUMED_READINGS = _PROBES / "session-mods-resumed-run-readings.json"
_KEYED = "keyed-by-session-id"
_RESUMED_OUTCOMES = {"session_id": ("kept", "changed"), "mods_folder": (_KEYED, "other")}
_READINGS = ("before-resume", "after-resume")
_READINGS_KEYS = {"claude_code_version", "readings"}
_READING_KEYS = {"reading", "bash_call_mode", "session_id", "mods_folder", "mod_loaded"}


def _resumed_record_problems(record: dict) -> list[str]:
    return _session_problems(record, [value for values in _RESUMED_OUTCOMES.values() for value in values])


_RESUMED_SEEDS = {
    **_SESSION_SEEDS,
    "seeded-steps-missing": (_without("steps"), "the record has no steps"),
    "seeded-observations-missing": (_without("observations"), "the record has no observations"),
    "seeded-outcome-value-unexplained": (
        lambda record: record["outcome_values"].pop("changed"),
        "does not say what each outcome value means",
    ),
}


@pytest.mark.parametrize("case", [None, *_RESUMED_SEEDS], ids=lambda case: case or "real-record")
def test_session_mods_resumed_run_record_complete(case):
    if case is None:
        assert _resumed_record_problems(_load(_RESUMED_RECORD)) == []
        return
    change, expect = _RESUMED_SEEDS[case]
    problems = _resumed_record_problems(_seeded_record(_RESUMED_RECORD, change))
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# The two readings are one fixture, and the outcome is what they show
# ---------------------------------------------------------------------------


def _resumed_outcome_problems(record: dict, fixture: dict) -> list[str]:
    """The fixture holds a reading before the resume and one after it, the Bash call of each made in the mode the record
    names, and the record's outcome is what the two show."""
    problems = []
    if fixture.get("claude_code_version") != record.get("claude_code_version"):
        problems.append("the readings are not from the version the record names")
    readings = fixture.get("readings") if isinstance(fixture.get("readings"), list) else []
    if [reading.get("reading") for reading in readings] != list(_READINGS):
        return [*problems, f"the readings are not {_READINGS}, in that order"]
    for reading in readings:
        where = f"the reading {reading['reading']}"
        for key in ("session_id", "mods_folder"):
            if not _text(reading.get(key)):
                problems.append(f"{where} gives no {key}")
        if not isinstance(reading.get("mod_loaded"), bool):
            problems.append(f"{where} does not say whether the mod loaded")
        if reading.get("bash_call_mode") != record.get("mode"):
            problems.append(f"{where}: its Bash call was not made in the mode the record names")
    before, after = readings
    keyed = all(_text(item.get("session_id")) and str(item.get("mods_folder")).endswith(f"/{item['session_id']}") for item in readings)
    shown = {
        "session_id": "kept" if before.get("session_id") == after.get("session_id") else "changed",
        "mods_folder": _KEYED if keyed else "other",
    }
    outcome = record.get("outcome") if isinstance(record.get("outcome"), dict) else {}
    if sorted(outcome) != sorted(_RESUMED_OUTCOMES):
        problems.append(f"the outcome does not state each of {tuple(_RESUMED_OUTCOMES)}")
    for key, stated in outcome.items():
        if stated not in _RESUMED_OUTCOMES.get(key, ()):
            problems.append(f"the outcome {key} is not one of its values: {stated!r}")
        elif stated != shown[key]:
            problems.append(f"the outcome {key} disagrees with the readings, which show {shown[key]}")
    return problems


def _session_value_problems(record: dict, keys: set, lists) -> list[str]:
    """The check by value over the record of an interactive round: its keys, its free text, its version and its mode."""
    _, values = _claude_code_list()
    problems = _record_value_problems("record", record, keys, lists)
    for key in ("claude_code_version", "mode"):
        if record.get(key) not in values:
            problems.append(f"record: the {key} {record.get(key)!r} is not on the Claude Code list")
    return problems


def _resumed_by_value_problems(record: dict, fixture: dict) -> list[str]:
    lists = _DISCIPLINE._Lists(_REPO_ROOT)
    problems = _session_value_problems(record, _SESSION_RECORD_KEYS, lists)
    problems.extend(f"readings: the key {key!r} is in no list" for key in fixture if key not in _READINGS_KEYS)
    for reading in fixture.get("readings") or []:
        where = f"readings {reading.get('reading')}"
        problems.extend(f"{where}: the key {key!r} is in no list" for key in reading if key not in _READING_KEYS)
        if reading.get("mods_folder") not in lists.listed["path"]:
            problems.append(f"{where}: the mods_folder {reading.get('mods_folder')!r} is in neither list")
    for key, value in _DISCIPLINE._pairs(fixture):
        problems.extend(f"readings: {problem}" for problem in _DISCIPLINE._value_problems(key, value, lists, capture=False))
    return problems


_ANOTHER_SESSION = "00000000-0000-4000-8000-000000000008"


def _in_reading(index: int, change):
    def seeded(docs: dict) -> None:
        change(docs["fixture"]["readings"][index])

    return seeded


def _new_id_and_folder(reading: dict) -> None:
    """The reading after the resume gives another session id, and the folder named by it."""
    reading["mods_folder"] = reading["mods_folder"].replace(reading["session_id"], _ANOTHER_SESSION)
    reading["session_id"] = _ANOTHER_SESSION


_RESUMED_OUTCOME_SEEDS = {
    "seeded-outcome-disagrees-with-the-readings": (
        _in_record(lambda record: record["outcome"].update(session_id="changed")),
        "the outcome session_id disagrees with the readings, which show kept",
    ),
    "seeded-readings-show-another-session-id": (
        _in_reading(1, _new_id_and_folder),
        "the outcome session_id disagrees with the readings, which show changed",
    ),
    "seeded-readings-show-another-folder": (
        _in_reading(1, lambda reading: reading.update(mods_folder=reading["mods_folder"].replace(reading["session_id"], _ANOTHER_SESSION))),
        "the outcome mods_folder disagrees with the readings, which show other",
    ),
    "seeded-outcome-not-a-value": (
        _in_record(lambda record: record["outcome"].update(mods_folder="same")),
        "the outcome mods_folder is not one of its values: 'same'",
    ),
    "seeded-outcome-lacks-the-mods-folder": (
        _in_record(lambda record: record["outcome"].pop("mods_folder")),
        "the outcome does not state each of",
    ),
    "seeded-reading-after-the-resume-missing": (lambda docs: docs["fixture"]["readings"].pop(), "the readings are not"),
    "seeded-mod-loaded-not-stated": (_in_reading(1, _drop("mod_loaded")), "after-resume does not say whether the mod loaded"),
    "seeded-bash-call-in-another-mode": (
        _in_reading(0, _set(bash_call_mode="auto")),
        "before-resume: its Bash call was not made in the mode the record names",
    ),
    "seeded-readings-from-another-version": (
        lambda docs: docs["fixture"].update(claude_code_version=_FLOOR),
        "the readings are not from the version the record names",
    ),
    "seeded-fixture-copy-holds-a-real-looking-path": (
        _in_reading(0, lambda reading: reading.update(mods_folder=f"/home/sample-user/.claude/dev-mods/{reading['session_id']}")),
        "readings before-resume: the mods_folder '/home/sample-user/.claude/dev-mods/",
    ),
    "seeded-session-id-matches-no-pattern": (
        _in_reading(0, _set(session_id="1f0c2d3e-4b5a-4c6d-8e7f-90a1b2c3d4e5")),
        "readings: the id- or time-shaped value '1f0c2d3e-4b5a-4c6d-8e7f-90a1b2c3d4e5' matches no pattern",
    ),
    "seeded-record-free-text-holds-a-path": (
        _in_record(lambda record: record["steps"].append("The mod lay in /opt/sample-home/.claude/dev-mods.")),
        "record steps: holds the absolute path",
    ),
}


@pytest.mark.parametrize("case", [None, *_RESUMED_OUTCOME_SEEDS], ids=lambda case: case or "real-readings")
def test_session_mods_resumed_run_outcome_stated(case):
    docs = {"record": _load(_RESUMED_RECORD), "fixture": _load(_RESUMED_READINGS)}
    if case is None:
        assert _resumed_outcome_problems(docs["record"], docs["fixture"]) == []
        assert _resumed_by_value_problems(docs["record"], docs["fixture"]) == []
        return
    change, expect = _RESUMED_OUTCOME_SEEDS[case]
    change(docs)
    problems = _resumed_outcome_problems(docs["record"], docs["fixture"]) + _resumed_by_value_problems(docs["record"], docs["fixture"])
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# The record of the message targets is complete
# ---------------------------------------------------------------------------

_TARGETS_RECORD = _PROBES / "sendmessage-target-forms.json"
_TARGETS_INPUTS = _HOOK_INPUTS / "sendmessage-target-forms"
_OTHER_SESSION = "other-session"
_SUBSCRIPTION = "other-session-subscription"
# Each target form, with what its fixture's `to` looks like.
_TARGET_FORMS = {
    _OTHER_SESSION: re.compile(r"sample-session-\w+"),
    "other-session-with-ref": re.compile(r"sample-session-\w+ \[[0-9a-f]{6}\]"),
    _SUBSCRIPTION: re.compile(r"sample-session-\w+"),
    "message-sender": re.compile(r"uds:/\S+\.sock"),
    "agent-id": re.compile(r"a\d{16}"),
    "main": re.compile(r"main"),
    "teammate": re.compile(r"sample-teammate"),
    "team-lead": re.compile(r"team-lead"),
}
_TARGET_FORM_KEYS = {"target", "recipient_kind"}
_TARGET_OUTCOMES = ("to", None)
_TARGETS_RECORD_KEYS = {*_SESSION_RECORD_KEYS, "target_forms", "hook_input_fields", "not_tried"}


def _fields_listed_problems(record: dict, calls) -> list[str]:
    """The record lists the hook-input fields of each of its calls."""
    fields = record.get("hook_input_fields") if isinstance(record.get("hook_input_fields"), dict) else {}
    return [f"the record does not list the hook-input fields of {call}" for call in calls if not isinstance(fields.get(call), list) or not fields[call]]


def _fields_differ_problems(record: dict, fixtures: dict) -> list[str]:
    """The hook-input fields the record lists are those of its fixtures, each named after its call."""
    fields = record.get("hook_input_fields") if isinstance(record.get("hook_input_fields"), dict) else {}
    shown = {name.removesuffix(".json"): list(_call_parts(fixture)[0]) for name, fixture in fixtures.items()}
    return [f"the hook-input fields of {call} differ from its fixture's" for call in sorted({*fields, *shown}) if fields.get(call) != shown.get(call)]


def _fields_value_problems(record: dict) -> list[str]:
    """Each hook-input field the record lists is a key name on the Claude Code list."""
    keys, _ = _claude_code_list()
    named = sorted({field for fields in (record.get("hook_input_fields") or {}).values() for field in fields})
    return [f"record: the hook-input field {field!r} is not on the Claude Code list" for field in named if field not in keys]


def _targets_record_problems(record: dict) -> list[str]:
    """What the record lacks: per target form, what the target is, the recipient_kind and the fields its input held, and
    what was not tried."""
    problems = [*_session_problems(record, ("to", "null")), *_fields_listed_problems(record, _TARGET_FORMS)]
    forms = record.get("target_forms") if isinstance(record.get("target_forms"), dict) else {}
    if _OTHER_SESSION not in forms:
        problems.append("the record holds no target form for another session")
    for form, stated in forms.items():
        stated = stated if isinstance(stated, dict) else {}
        problems.extend(f"the record gives no {key} for the target form {form}" for key in sorted(_TARGET_FORM_KEYS) if not _text(stated.get(key)))
    not_tried = record.get("not_tried")
    if not isinstance(not_tried, list) or not not_tried or not all(_text(item) for item in not_tried):
        problems.append("the record does not say which targets the round did not try")
    return problems


_TARGETS_SEEDS = {
    **_SESSION_SEEDS,
    "seeded-outcome-value-unexplained": (
        lambda record: record["outcome_values"].pop("null"),
        "does not say what each outcome value means",
    ),
    "seeded-other-session-missing": (
        lambda record: record["target_forms"].pop(_OTHER_SESSION),
        "the record holds no target form for another session",
    ),
    "seeded-recipient-kind-missing": (
        lambda record: record["target_forms"]["teammate"].pop("recipient_kind"),
        "the record gives no recipient_kind for the target form teammate",
    ),
    "seeded-fields-of-a-form-missing": (
        lambda record: record["hook_input_fields"].pop("main"),
        "does not list the hook-input fields of main",
    ),
    "seeded-not-tried-missing": (_without("not_tried"), "does not say which targets the round did not try"),
}


@pytest.mark.parametrize("case", [None, *_TARGETS_SEEDS], ids=lambda case: case or "real-record")
def test_sendmessage_targets_record_complete(case):
    if case is None:
        assert _targets_record_problems(_load(_TARGETS_RECORD)) == []
        return
    change, expect = _TARGETS_SEEDS[case]
    problems = _targets_record_problems(_seeded_record(_TARGETS_RECORD, change))
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# Each target form is a fixture, and the outcome is the field that names its target
# ---------------------------------------------------------------------------


def _call_parts(fixture: dict) -> tuple[dict, dict, dict]:
    """The hook input of one call, its tool input and what the fixture keeps of the hook's environment."""
    hook = fixture.get("hook_input") if isinstance(fixture.get("hook_input"), dict) else {}
    tool = hook.get("tool_input") if isinstance(hook.get("tool_input"), dict) else {}
    environment = fixture.get("hook_environment") if isinstance(fixture.get("hook_environment"), dict) else {}
    return hook, tool, environment


def _call_problems(name: str, fixture: dict, record: dict, tool: str) -> list[str]:
    """The fixture is the PreToolUse input of a call of that tool, from the version and the mode the record names, and
    its environment names the session its input does."""
    hook, tool_input, environment = _call_parts(fixture)
    problems = []
    if fixture.get("claude_code_version") != record.get("claude_code_version"):
        problems.append(f"the fixture {name} is not from the version the record names")
    if hook.get("permission_mode") != record.get("mode"):
        problems.append(f"the fixture {name} is not from the mode the record names")
    if (hook.get("hook_event_name"), hook.get("tool_name")) != ("PreToolUse", tool):
        problems.append(f"the fixture {name} is not the PreToolUse input of a call of {tool}")
    if not environment.get("CLAUDE_PID"):
        problems.append(f"the fixture {name} holds no CLAUDE_PID from the hook's environment")
    if not hook.get("session_id") or environment.get("CLAUDE_CODE_SESSION_ID") != hook["session_id"]:
        problems.append(f"the fixture {name}: its CLAUDE_CODE_SESSION_ID is not its hook input's session_id")
    if tool == "Bash" and not _text(tool_input.get("command")):
        problems.append(f"the fixture {name} holds no command")
    return problems


def _target_field(tool: dict):
    """The field of a SendMessage input that names its target: the one whose value the input repeats in `recipient`. The
    recipient_kind says what the target is, and for main its value is the target's name too."""
    recipient = tool.get("recipient")
    fields = (key for key in tool if key not in ("recipient", "recipient_kind"))
    return next((key for key in fields if _text(tool[key]) and tool[key] == recipient), None)


def _targets_outcome_problems(record: dict, fixtures: dict) -> list[str]:
    """Each form is one fixture, the input of its SendMessage call; its fields, its recipient_kind and the field that names
    its target are those the record gives."""
    names = {f"{form}.json": form for form in _TARGET_FORMS}
    problems = [f"the fixture {name} is no target form's hook input" for name in sorted(set(fixtures) - set(names))]
    outcome = record.get("outcome") if isinstance(record.get("outcome"), dict) else {}
    stated_forms = record.get("target_forms") if isinstance(record.get("target_forms"), dict) else {}
    for what, forms in (("outcome", outcome), ("record's target_forms", stated_forms)):
        if sorted(forms) != sorted(_TARGET_FORMS):
            problems.append(f"the {what} does not state each of {tuple(_TARGET_FORMS)}")
    for form, field in outcome.items():
        if field not in _TARGET_OUTCOMES:
            problems.append(f"the outcome of the target form {form} is not one of its values: {field!r}")
    problems.extend(_fields_differ_problems(record, fixtures))
    for name, form in names.items():
        if name not in fixtures:
            problems.append(f"the hook input of the target form {form} is not a fixture")
            continue
        problems.extend(_call_problems(name, fixtures[name], record, "SendMessage"))
        _, tool, _ = _call_parts(fixtures[name])
        if not _TARGET_FORMS[form].fullmatch(str(tool.get("recipient"))):
            problems.append(f"the fixture {name} does not name the target of the form {form}")
        if (tool.get("notify_when_idle") is True and tool.get("message") == "") != (form == _SUBSCRIPTION):
            problems.append(f"the fixture {name}: a subscription, and it alone, has notify_when_idle and an empty message")
        if form in outcome and outcome[form] != _target_field(tool):
            problems.append(f"the outcome of the target form {form} disagrees with its fixture, whose target stands in {_target_field(tool)!r}")
        stated = stated_forms.get(form) if isinstance(stated_forms.get(form), dict) else {}
        if stated.get("recipient_kind") != tool.get("recipient_kind"):
            problems.append(f"the recipient_kind of the target form {form} is not its fixture's")
    return problems


def _inputs_by_value_problems(fixtures: dict, lists, frame: set = _HOOK_FIXTURE_KEYS) -> list[str]:
    """The capture rule's check by value over the hook-input fixtures of one probe, whose own keys are the frame's."""
    extra = _listed_values()
    return [problem for name, fixture in sorted(fixtures.items()) for problem in _listed_only_problems(name, fixture, lists, extra, frame)]


def _targets_by_value_problems(docs: dict) -> list[str]:
    """The check by value over the record, its fixtures and the teammate fixtures, which are of the same round."""
    record, lists = docs["record"], _DISCIPLINE._Lists(_REPO_ROOT)
    problems = _inputs_by_value_problems(docs["fixtures"], lists)
    problems.extend(_inputs_by_value_problems(docs["teammates"], lists, _TEAMMATE_FIXTURE_KEYS))
    problems.extend(_session_value_problems(record, _TARGETS_RECORD_KEYS, lists) + _fields_value_problems(record))
    for form, stated in (record.get("target_forms") or {}).items():
        problems.extend(f"record target_forms {form}: the key {key!r} is in no list" for key in stated if key not in _TARGET_FORM_KEYS)
        for value in stated.values():
            problems.extend(_free_text_problems(f"record target_forms {form}", value, lists))
    for value in record.get("not_tried") or []:
        problems.extend(_free_text_problems("record not_tried", value, lists))
    return problems


def _in_tool_input(name: str, change):
    return _in_hook_input(name, lambda hook: change(hook["tool_input"]))


def _swapped(first: str, second: str):
    def seeded(docs: dict) -> None:
        fixtures = docs["fixtures"]
        fixtures[first], fixtures[second] = fixtures[second], fixtures[first]

    return seeded


_TARGETS_OUTCOME_SEEDS = {
    "seeded-outcome-disagrees-with-its-fixture": (
        _in_record(lambda record: record["outcome"].update({_OTHER_SESSION: "recipient"})),
        "the outcome of the target form other-session disagrees with its fixture, whose target stands in 'to'",
    ),
    "seeded-fixture-names-its-target-in-no-field": (
        _in_tool_input("other-session.json", _drop("to")),
        "the outcome of the target form other-session disagrees with its fixture, whose target stands in None",
    ),
    "seeded-main-fixture-names-its-target-in-no-field": (
        _in_tool_input("main.json", _drop("to")),
        "the outcome of the target form main disagrees with its fixture, whose target stands in None",
    ),
    "seeded-outcome-not-a-value": (
        _in_record(lambda record: record["outcome"].update(main="recipient_kind")),
        "the outcome of the target form main is not one of its values: 'recipient_kind'",
    ),
    "seeded-fixture-lacks-a-listed-field": (
        _in_hook_input("main.json", _drop("agent_id", "agent_type")),
        "the hook-input fields of main differ from its fixture's",
    ),
    "seeded-listed-field-is-no-key-name": (
        _in_record(lambda record: record["hook_input_fields"]["main"].append("sample_field")),
        "record: the hook-input field 'sample_field' is not on the Claude Code list",
    ),
    "seeded-teams-variable-outside-the-teammate-fixtures": (
        _in_fixture("main.json", _set(teams_variable_in_environment=True)),
        "main.json: the key 'teams_variable_in_environment' is in no list",
    ),
    "seeded-outcome-null-where-the-fixture-names-the-target": (
        _in_record(lambda record: record["outcome"].update(teammate=None)),
        "the outcome of the target form teammate disagrees with its fixture",
    ),
    "seeded-outcome-lacks-other-session": (
        _in_record(lambda record: record["outcome"].pop(_OTHER_SESSION)),
        "the outcome does not state each of",
    ),
    "seeded-fixture-missing": (
        lambda docs: docs["fixtures"].pop("main.json"),
        "the hook input of the target form main is not a fixture",
    ),
    "seeded-fixture-of-no-form": (
        lambda docs: docs["fixtures"].update({"sample.json": docs["fixtures"]["main.json"]}),
        "the fixture sample.json is no target form's hook input",
    ),
    "seeded-two-fixtures-swapped": (
        _swapped("other-session.json", "teammate.json"),
        "the fixture teammate.json does not name the target of the form teammate",
    ),
    "seeded-recipient-kind-not-its-fixtures": (
        _in_record(lambda record: record["target_forms"]["teammate"].update(recipient_kind="agent")),
        "the recipient_kind of the target form teammate is not its fixture's",
    ),
    "seeded-subscription-with-a-message": (
        _in_tool_input(f"{_SUBSCRIPTION}.json", _set(message="Sample text 0270.")),
        "a subscription, and it alone, has notify_when_idle and an empty message",
    ),
    "seeded-fixture-of-another-tool": (
        _in_hook_input("agent-id.json", _set(tool_name="Agent")),
        "the fixture agent-id.json is not the PreToolUse input of a call of SendMessage",
    ),
    "seeded-fixture-from-another-version": (
        _in_fixture("main.json", _set(claude_code_version=_FLOOR)),
        "the fixture main.json is not from the version the record names",
    ),
    "seeded-fixture-environment-names-another-session": (
        _in_fixture("main.json", lambda fixture: fixture["hook_environment"].update(CLAUDE_CODE_SESSION_ID=_ANOTHER_SESSION)),
        "the fixture main.json: its CLAUDE_CODE_SESSION_ID is not its hook input's session_id",
    ),
    "seeded-fixture-copy-holds-a-real-looking-path": (
        _in_hook_input("other-session.json", _real_looking_cwd),
        "other-session.json: the cwd '/home/sample-user/probe-repository' is in neither list",
    ),
    "seeded-fixture-holds-a-real-looking-socket": (
        _in_tool_input("message-sender.json", _set(to="uds:/srv/sample-unlisted/31337.sock")),
        "message-sender.json: the to 'uds:/srv/sample-unlisted/31337.sock' is in neither list",
    ),
    "seeded-fixture-names-an-unlisted-session": (
        _in_tool_input("other-session.json", _set(to="sample-session-unlisted")),
        "other-session.json: the to 'sample-session-unlisted' is in neither list",
    ),
    "seeded-teammate-fixture-copy-holds-a-real-looking-path": (
        lambda docs: _real_looking_cwd(docs["teammates"]["in-process-start.json"]["hook_input"]),
        "in-process-start.json: the cwd '/home/sample-user/probe-repository' is in neither list",
    ),
    "seeded-record-free-text-holds-a-path": (
        _in_record(lambda record: record["observations"].append("The socket lay under /opt/sample-run.")),
        "record observations: holds the absolute path",
    ),
}


@pytest.mark.parametrize("case", [None, *_TARGETS_OUTCOME_SEEDS], ids=lambda case: case or "real-fixtures")
def test_sendmessage_targets_fixture_targets(case):
    docs = {"record": _load(_TARGETS_RECORD), "fixtures": _hook_fixtures(_TARGETS_INPUTS), "teammates": _hook_fixtures(_TEAMMATE_INPUTS)}
    if case is None:
        assert docs["teammates"], "the check by value read no teammate fixture"
        assert _targets_outcome_problems(docs["record"], docs["fixtures"]) == []
        assert _targets_by_value_problems(docs) == []
        return
    change, expect = _TARGETS_OUTCOME_SEEDS[case]
    change(docs)
    problems = _targets_outcome_problems(docs["record"], docs["fixtures"]) + _targets_by_value_problems(docs)
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# The record of hooks in an entered worktree is complete
# ---------------------------------------------------------------------------

_WORKTREE_RECORD = _PROBES / "enterworktree-hooks-fire.json"
_WORKTREE_INPUTS = _HOOK_INPUTS / "enterworktree-hooks-fire"
_INSIDE = "inside"
# Each call the round kept, with its tool.
_WORKTREE_CALLS = {"before": "Bash", "enter-worktree": "EnterWorktree", _INSIDE: "Bash", "after-leaving": "Bash"}
_FIRE = "hooks-fire"
_SILENT = "hooks-silent"
_FOLDER_VARIABLES = {"cwd", "CLAUDE_PROJECT_DIR"}
_REPOSITORY = "repository"
_WORKTREE = "worktree"
_WORKTREE_RECORD_KEYS = {*_SESSION_RECORD_KEYS, "folders", "hook_input_fields"}


def _worktree_record_problems(record: dict) -> list[str]:
    """What the record lacks: the fields of the hook input of each call the hook ran on, and which folder cwd and
    CLAUDE_PROJECT_DIR named on it."""
    calls = [call for call in _WORKTREE_CALLS if call != _INSIDE or record.get("outcome") != _SILENT]
    problems = [*_session_problems(record, (_FIRE, _SILENT)), *_fields_listed_problems(record, calls)]
    folders = record.get("folders") if isinstance(record.get("folders"), dict) else {}
    for call in calls:
        stated = folders.get(call) if isinstance(folders.get(call), dict) else {}
        for variable in sorted(_FOLDER_VARIABLES):
            if stated.get(variable) not in (_REPOSITORY, _WORKTREE):
                problems.append(f"the record does not say which folder {variable} named on the call {call}")
    return problems


_WORKTREE_SEEDS = {
    **_SESSION_SEEDS,
    "seeded-outcome-value-unexplained": (
        lambda record: record["outcome_values"].pop(_SILENT),
        "does not say what each outcome value means",
    ),
    "seeded-call-inside-missing": (
        lambda record: record["folders"].pop(_INSIDE),
        "does not say which folder cwd named on the call inside",
    ),
    "seeded-fields-of-a-call-missing": (
        lambda record: record["hook_input_fields"].pop("enter-worktree"),
        "does not list the hook-input fields of enter-worktree",
    ),
    "seeded-project-folder-after-leaving-missing": (
        lambda record: record["folders"]["after-leaving"].pop("CLAUDE_PROJECT_DIR"),
        "does not say which folder CLAUDE_PROJECT_DIR named on the call after-leaving",
    ),
}


@pytest.mark.parametrize("case", [None, *_WORKTREE_SEEDS], ids=lambda case: case or "real-record")
def test_enterworktree_hooks_record_complete(case):
    if case is None:
        assert _worktree_record_problems(_load(_WORKTREE_RECORD)) == []
        return
    change, expect = _WORKTREE_SEEDS[case]
    problems = _worktree_record_problems(_seeded_record(_WORKTREE_RECORD, change))
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# The calls around the worktree are fixtures, and the outcome is whether the one inside is among them
# ---------------------------------------------------------------------------


def _worktree_outcome_problems(record: dict, fixtures: dict) -> list[str]:
    """The fixtures are one session's calls, in the repository's folder but for the one inside; the fields and the folders
    the record gives are theirs, and its outcome says whether the hook ran on the call inside."""
    names = {f"{call}.json": call for call in _WORKTREE_CALLS}
    problems = [f"the fixture {name} is no call of the round" for name in sorted(set(fixtures) - set(names))]
    problems.extend(_fields_differ_problems(record, fixtures))
    _, entered, first = _call_parts(fixtures.get("enter-worktree.json") or {})
    repository, worktree = first.get("CLAUDE_PROJECT_DIR"), entered.get("path")
    if not _text(repository) or not _text(worktree) or repository == worktree:
        problems.append("the EnterWorktree call names no worktree outside the project's folder")
    word = {repository: _REPOSITORY, worktree: _WORKTREE}
    sessions, shown = set(), {}
    for name, call in names.items():
        if name not in fixtures:
            if call != _INSIDE:
                problems.append(f"the hook input of the call {call} is not a fixture")
            continue
        problems.extend(_call_problems(name, fixtures[name], record, _WORKTREE_CALLS[call]))
        hook, _, environment = _call_parts(fixtures[name])
        sessions.add((hook.get("session_id"), environment.get("CLAUDE_PID")))
        shown[call] = {"cwd": word.get(hook.get("cwd")), "CLAUDE_PROJECT_DIR": word.get(environment.get("CLAUDE_PROJECT_DIR"))}
        if shown[call]["cwd"] != (_WORKTREE if call == _INSIDE else _REPOSITORY):
            problems.append(f"the fixture {name} is not from a call made {'inside' if call == _INSIDE else 'outside'} the worktree")
    if len(sessions) > 1:
        problems.append("the fixtures are not from one session and one process")
    if record.get("folders") != shown:
        problems.append("the folders the record gives are not those its fixtures show")
    outcome, fired = record.get("outcome"), _FIRE if _INSIDE in shown else _SILENT
    if outcome not in (_FIRE, _SILENT):
        problems.append(f"the outcome is not one of {(_FIRE, _SILENT)}: {outcome!r}")
    elif outcome != fired:
        problems.append(f"the outcome disagrees with the fixtures, which show {fired}")
    return problems


def _worktree_by_value_problems(record: dict, fixtures: dict) -> list[str]:
    lists = _DISCIPLINE._Lists(_REPO_ROOT)
    problems = _inputs_by_value_problems(fixtures, lists)
    problems.extend(_session_value_problems(record, _WORKTREE_RECORD_KEYS, lists) + _fields_value_problems(record))
    for call, stated in (record.get("folders") or {}).items():
        if call not in _WORKTREE_CALLS or set(stated) - _FOLDER_VARIABLES:
            problems.append(f"record folders: {call!r} is no call of the round, or holds a key in no list")
    return problems


def _hook_silent_inside(docs: dict) -> None:
    """A round whose hook did not run inside the worktree: no fixture of that call, no fields, no folders, and the outcome
    says so."""
    del docs["fixtures"]["inside.json"]
    del docs["record"]["hook_input_fields"][_INSIDE]
    del docs["record"]["folders"][_INSIDE]
    docs["record"]["outcome"] = _SILENT


_WORKTREE_CONTROLS = {"no-fixture-inside-reads-hooks-silent": _hook_silent_inside}

_WORKTREE_OUTCOME_SEEDS = {
    "seeded-outcome-disagrees-with-the-fixtures": (
        _in_record(_set(outcome=_SILENT)),
        "the outcome disagrees with the fixtures, which show hooks-fire",
    ),
    "seeded-fixture-inside-missing": (
        lambda docs: docs["fixtures"].pop("inside.json"),
        "the outcome disagrees with the fixtures, which show hooks-silent",
    ),
    "seeded-outcome-not-a-value": (_in_record(_set(outcome="fired")), "the outcome is not one of"),
    "seeded-fixture-before-missing": (lambda docs: docs["fixtures"].pop("before.json"), "the hook input of the call before is not a fixture"),
    "seeded-fixture-lacks-a-listed-field": (
        _in_hook_input("inside.json", _drop("prompt_id")),
        "the hook-input fields of inside differ from its fixture's",
    ),
    "seeded-call-inside-holds-no-command": (_in_hook_input("inside.json", _set(tool_input={})), "the fixture inside.json holds no command"),
    "seeded-call-inside-made-outside": (
        lambda docs: docs["fixtures"]["inside.json"]["hook_input"].update(cwd=docs["fixtures"]["before.json"]["hook_input"]["cwd"]),
        "the fixture inside.json is not from a call made inside the worktree",
    ),
    "seeded-project-folder-off-the-record": (
        _in_fixture(
            "inside.json",
            lambda fixture: fixture["hook_environment"].update(CLAUDE_PROJECT_DIR=fixture["hook_input"]["cwd"]),
        ),
        "the folders the record gives are not those its fixtures show",
    ),
    "seeded-worktree-is-the-project-folder": (
        lambda docs: docs["fixtures"]["enter-worktree.json"]["hook_input"]["tool_input"].update(
            path=docs["fixtures"]["before.json"]["hook_input"]["cwd"]
        ),
        "the EnterWorktree call names no worktree outside the project's folder",
    ),
    "seeded-fixture-from-another-process": (
        _in_fixture("after-leaving.json", lambda fixture: fixture["hook_environment"].update(CLAUDE_PID="424299")),
        "the fixtures are not from one session and one process",
    ),
    "seeded-fixture-of-another-tool": (
        _in_hook_input("enter-worktree.json", _set(tool_name="ExitWorktree")),
        "the fixture enter-worktree.json is not the PreToolUse input of a call of EnterWorktree",
    ),
    "seeded-fixture-copy-holds-a-real-looking-path": (
        _in_hook_input("after-leaving.json", _real_looking_cwd),
        "after-leaving.json: the cwd '/home/sample-user/probe-repository' is in neither list",
    ),
    "seeded-command-holds-a-real-looking-path": (
        lambda docs: docs["fixtures"]["inside.json"]["hook_input"]["tool_input"].update(command="touch /srv/sample-unlisted/ran-inside"),
        "inside.json: the path '/srv/sample-unlisted/ran-inside' is in neither list",
    ),
    "seeded-record-free-text-holds-a-path": (
        _in_record(lambda record: record["steps"].append("The worktree stood at /opt/sample-probe/session-targets/outside.")),
        "record steps: holds the absolute path",
    ),
}


@pytest.mark.parametrize("case", [None, *_WORKTREE_CONTROLS, *_WORKTREE_OUTCOME_SEEDS], ids=lambda case: case or "real-fixtures")
def test_enterworktree_hooks_outcome_stated(case):
    docs = {"record": _load(_WORKTREE_RECORD), "fixtures": _hook_fixtures(_WORKTREE_INPUTS)}
    if case is None or case in _WORKTREE_CONTROLS:
        if case is not None:
            _WORKTREE_CONTROLS[case](docs)
        assert _worktree_record_problems(docs["record"]) == []
        assert _worktree_outcome_problems(docs["record"], docs["fixtures"]) == []
        assert _worktree_by_value_problems(docs["record"], docs["fixtures"]) == []
        return
    change, expect = _WORKTREE_OUTCOME_SEEDS[case]
    change(docs)
    problems = _worktree_outcome_problems(docs["record"], docs["fixtures"]) + _worktree_by_value_problems(docs["record"], docs["fixtures"])
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# The record of the teammates' hook inputs is complete
# ---------------------------------------------------------------------------

_TEAMMATE_RECORD = _PROBES / "teammate-hook-inputs.json"
_TEAMMATE_INPUTS = _HOOK_INPUTS / "teammate-hook-inputs"
_IN_PROCESS = "in-process"
_SPLIT_PANE = "split-pane"
_TEAMMATES = (_IN_PROCESS, _SPLIT_PANE)
_CONTROL_START = "named-subagent-start.json"
_TEAMS_VARIABLE = "CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS"
_IDENTIFIABLE = "identifiable"
_TEAMMATE_OUTCOMES = (_IDENTIFIABLE, "not-identifiable")
_TEAMMATE_RECORD_KEYS = {*_SESSION_RECORD_KEYS, "teams_variable", "claude_pid", "hook_input_fields"}
# Each hook input the round kept, with the tool of its call.
_TEAMMATE_CALLS = {_CONTROL_START: "Agent", **{f"{kind}-start.json": "Agent" for kind in _TEAMMATES}, **{f"{kind}-own-call.json": "Bash" for kind in _TEAMMATES}}


def _teammate_record_problems(record: dict) -> list[str]:
    """What the record lacks: the variable that turns agent teams on, the fields of each hook input, and the CLAUDE_PID of
    each teammate's own call."""
    problems = _session_problems(record, _TEAMMATE_OUTCOMES)
    problems.extend(_fields_listed_problems(record, [name.removesuffix(".json") for name in _TEAMMATE_CALLS]))
    if record.get("teams_variable") != _TEAMS_VARIABLE:
        problems.append("the record does not name the variable that turns agent teams on")
    pids = record.get("claude_pid") if isinstance(record.get("claude_pid"), dict) else {}
    for kind in _TEAMMATES:
        if not isinstance(pids.get(kind), str) or not _PID.match(pids[kind]):
            problems.append(f"the record does not give the CLAUDE_PID of the {kind} teammate")
    return problems


_TEAMMATE_SEEDS = {
    **_SESSION_SEEDS,
    "seeded-outcome-value-unexplained": (
        lambda record: record["outcome_values"].pop("not-identifiable"),
        "does not say what each outcome value means",
    ),
    "seeded-teams-variable-missing": (_without("teams_variable"), "does not name the variable that turns agent teams on"),
    "seeded-fields-of-a-call-missing": (
        lambda record: record["hook_input_fields"].pop("split-pane-own-call"),
        "does not list the hook-input fields of split-pane-own-call",
    ),
    "seeded-split-pane-claude-pid-missing": (
        lambda record: record["claude_pid"].pop(_SPLIT_PANE),
        "does not give the CLAUDE_PID of the split-pane teammate",
    ),
}


@pytest.mark.parametrize("case", [None, *_TEAMMATE_SEEDS], ids=lambda case: case or "real-record")
def test_teammates_record_complete(case):
    if case is None:
        assert _teammate_record_problems(_load(_TEAMMATE_RECORD)) == []
        return
    change, expect = _TEAMMATE_SEEDS[case]
    problems = _teammate_record_problems(_seeded_record(_TEAMMATE_RECORD, change))
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# The start calls and the teammates' own calls are fixtures, and the outcome is what tells a start from the control's
# ---------------------------------------------------------------------------


def _own_call_problems(kind: str, start: dict, own: dict) -> list[str]:
    """A teammate's own call beside the call that started it: an in-process one is an agent of the lead's session and
    process, a split-pane one a session and a process of its own."""
    lead, started, lead_environment = _call_parts(start)
    hook, _, environment = _call_parts(own)
    same_session = hook.get("session_id") == lead.get("session_id")
    same_process = environment.get("CLAUDE_PID") == lead_environment.get("CLAUDE_PID")
    if kind == _IN_PROCESS:
        checks = (
            (_text(hook.get("agent_id")), "carries no agent_id"),
            (hook.get("agent_type") == started.get("name"), "carries another agent_type than the teammate's name"),
            (same_session, "does not carry the lead's session_id"),
            (same_process, "does not carry the lead's CLAUDE_PID"),
        )
    else:
        checks = (
            ("agent_id" not in hook, "carries an agent_id"),
            (_text(hook.get("agent_type")) and hook["agent_type"] == started.get("subagent_type"), "carries another agent_type than its subagent_type"),
            (not same_session, "carries the lead's session_id"),
            (not same_process, "carries the lead's CLAUDE_PID"),
        )
    return [f"the {kind} teammate's own call {problem}" for held, problem in checks if not held]


def _teammate_outcome_problems(record: dict, fixtures: dict) -> list[str]:
    """The start calls hold the control's fields, and of what the fixtures keep the teams variable alone tells them from it;
    the fields and the teammates' own calls are what the record says, and its outcome is what the fixtures show."""
    problems = [f"the fixture {name} is no call of the round" for name in sorted(set(fixtures) - set(_TEAMMATE_CALLS))]
    problems.extend(_fields_differ_problems(record, fixtures))
    for name, tool in _TEAMMATE_CALLS.items():
        if name not in fixtures:
            problems.append(f"the hook input {name} is not a fixture")
            continue
        problems.extend(_call_problems(name, fixtures[name], record, tool))
        if fixtures[name].get("teams_variable_in_environment") is not (name != _CONTROL_START):
            problems.append(f"the fixture {name} is from a session with agent teams {'on' if name == _CONTROL_START else 'off'}")
        if tool == "Agent" and not _text(_call_parts(fixtures[name])[1].get("name")):
            problems.append(f"the fixture {name} starts an agent with no name")
    outcome = record.get("outcome") if isinstance(record.get("outcome"), dict) else {}
    if sorted(outcome) != sorted(_TEAMMATES) or any(value not in _TEAMMATE_OUTCOMES for value in outcome.values()):
        problems.append(f"the outcome does not give one of {_TEAMMATE_OUTCOMES} for each of {_TEAMMATES}")
    control = fixtures.get(_CONTROL_START) or {}
    control_hook, control_tool, _ = _call_parts(control)
    pids = record.get("claude_pid") if isinstance(record.get("claude_pid"), dict) else {}
    for kind in _TEAMMATES:
        start, own = fixtures.get(f"{kind}-start.json") or {}, fixtures.get(f"{kind}-own-call.json") or {}
        hook, tool, _ = _call_parts(start)
        same_fields = set(hook) == set(control_hook) and set(tool) == set(control_tool)
        by_variable = start.get("teams_variable_in_environment") is True and control.get("teams_variable_in_environment") is False
        if not same_fields:
            problems.append(f"the call that started the {kind} teammate does not hold the fields of the control's, as the record says")
        shown = _IDENTIFIABLE if by_variable or not same_fields else "not-identifiable"
        if kind in outcome and outcome[kind] != shown:
            problems.append(f"the outcome of the {kind} teammate disagrees with the fixtures, which show {shown}")
        problems.extend(_own_call_problems(kind, start, own))
        if pids.get(kind) != _hook_pid(own):
            problems.append(f"the CLAUDE_PID the record gives for the {kind} teammate is not its own call's")
    return problems


def _teammate_by_value_problems(record: dict, fixtures: dict) -> list[str]:
    lists = _DISCIPLINE._Lists(_REPO_ROOT)
    _, values = _claude_code_list()
    problems = _inputs_by_value_problems(fixtures, lists, _TEAMMATE_FIXTURE_KEYS)
    problems.extend(_session_value_problems(record, _TEAMMATE_RECORD_KEYS, lists) + _fields_value_problems(record))
    if record.get("teams_variable") not in values:
        problems.append(f"record: the teams_variable {record.get('teams_variable')!r} is not on the Claude Code list")
    for kind, pid in (record.get("claude_pid") or {}).items():
        if kind not in _TEAMMATES or not lists.matches(str(pid)):
            problems.append(f"record claude_pid: {kind!r} is no teammate, or {pid!r} matches no pattern of the invented list")
    return problems


def _teams_off(docs: dict) -> None:
    """The split-pane start call shows no teams variable: nothing in it tells it from the control's."""
    docs["fixtures"]["split-pane-start.json"]["teams_variable_in_environment"] = False


def _split_pane_in_the_lead_session(docs: dict) -> None:
    own, start = (docs["fixtures"][f"split-pane-{part}.json"] for part in ("own-call", "start"))
    own["hook_input"]["session_id"] = own["hook_environment"]["CLAUDE_CODE_SESSION_ID"] = start["hook_input"]["session_id"]


_TEAMMATE_OUTCOME_SEEDS = {
    "seeded-outcome-disagrees-with-the-fixtures": (
        _in_record(lambda record: record["outcome"].update({_IN_PROCESS: "not-identifiable"})),
        "the outcome of the in-process teammate disagrees with the fixtures, which show identifiable",
    ),
    "seeded-start-call-shows-no-teams-variable": (
        _teams_off,
        "the outcome of the split-pane teammate disagrees with the fixtures, which show not-identifiable",
    ),
    "seeded-control-from-a-session-with-teams-on": (
        _in_fixture(_CONTROL_START, _set(teams_variable_in_environment=True)),
        "the fixture named-subagent-start.json is from a session with agent teams on",
    ),
    "seeded-outcome-not-a-value": (
        _in_record(lambda record: record["outcome"].update({_SPLIT_PANE: "yes"})),
        "the outcome does not give one of",
    ),
    "seeded-outcome-lacks-a-teammate": (_in_record(lambda record: record["outcome"].pop(_SPLIT_PANE)), "the outcome does not give one of"),
    "seeded-control-missing": (
        lambda docs: docs["fixtures"].pop(_CONTROL_START),
        "the hook input named-subagent-start.json is not a fixture",
    ),
    "seeded-start-call-holds-another-field": (
        lambda docs: docs["fixtures"]["in-process-start.json"]["hook_input"]["tool_input"].update(run_in_background=True),
        "the call that started the in-process teammate does not hold the fields of the control's",
    ),
    "seeded-fixture-lacks-a-listed-field": (
        _in_hook_input("split-pane-own-call.json", _drop("transcript_path")),
        "the hook-input fields of split-pane-own-call differ from its fixture's",
    ),
    "seeded-split-pane-call-carries-a-prompt-id": (
        _in_hook_input("split-pane-own-call.json", _set(prompt_id="00000000-0000-4000-8001-000000000113")),
        "the hook-input fields of split-pane-own-call differ from its fixture's",
    ),
    "seeded-in-process-call-carries-no-agent-id": (
        _in_hook_input("in-process-own-call.json", _drop("agent_id")),
        "the in-process teammate's own call carries no agent_id",
    ),
    "seeded-split-pane-call-carries-an-agent-id": (
        _in_hook_input("split-pane-own-call.json", _set(agent_id="a0000000000000020")),
        "the split-pane teammate's own call carries an agent_id",
    ),
    "seeded-split-pane-call-in-the-lead-session": (
        _split_pane_in_the_lead_session,
        "the split-pane teammate's own call carries the lead's session_id",
    ),
    "seeded-claude-pid-off-its-fixture": (
        _in_record(lambda record: record["claude_pid"].update({_SPLIT_PANE: "424299"})),
        "the CLAUDE_PID the record gives for the split-pane teammate is not its own call's",
    ),
    "seeded-fixture-from-another-version": (
        _in_fixture("split-pane-start.json", _set(claude_code_version=_FLOOR)),
        "the fixture split-pane-start.json is not from the version the record names",
    ),
    "seeded-fixture-copy-holds-a-real-looking-path": (
        _in_hook_input("split-pane-own-call.json", _real_looking_cwd),
        "split-pane-own-call.json: the cwd '/home/sample-user/probe-repository' is in neither list",
    ),
    "seeded-teammate-agent-id-matches-no-pattern": (
        _in_hook_input("in-process-own-call.json", _set(agent_id="asample-teammate-a1b2c3d4e5f60718")),
        "the id- or time-shaped value 'asample-teammate-a1b2c3d4e5f60718' matches no pattern",
    ),
    "seeded-record-free-text-holds-a-path": (
        _in_record(lambda record: record["steps"].append("The teammate ran in /opt/sample-probe/session-targets/one/repo.")),
        "record steps: holds the absolute path",
    ),
}


@pytest.mark.parametrize("case", [None, *_TEAMMATE_OUTCOME_SEEDS], ids=lambda case: case or "real-fixtures")
def test_teammates_fixture_start_call(case):
    docs = {"record": _load(_TEAMMATE_RECORD), "fixtures": _hook_fixtures(_TEAMMATE_INPUTS)}
    if case is None:
        assert _teammate_outcome_problems(docs["record"], docs["fixtures"]) == []
        assert _teammate_by_value_problems(docs["record"], docs["fixtures"]) == []
        return
    change, expect = _TEAMMATE_OUTCOME_SEEDS[case]
    change(docs)
    problems = _teammate_outcome_problems(docs["record"], docs["fixtures"]) + _teammate_by_value_problems(docs["record"], docs["fixtures"])
    assert any(expect in problem for problem in problems), (case, problems)
