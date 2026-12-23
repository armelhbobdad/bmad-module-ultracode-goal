#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""The outcomes several probe records state, read as the code that rests on them needs them.

The segment launch writes an allow rule for the kernel start form in the form
the allow-rule probe recorded as matching: the recorded start path, written as
`shlex.quote` writes it, then `-I -S -B`. The probe's record,
`fixtures/probes/allowlist-absolute-path-rule.json`, made in a real session,
must therefore read `matches-without-prompt` for both its cells, the bare path
and the single-quoted path that holds a space, in default and in acceptEdits
mode: in the outcome table and in each cell's own row alike.

- `test_allowlist_rule_matches_without_prompt`: the real record reads so. Its
  case whose id starts with `seeded` reads a copy of the record, written to a
  temporary folder at test time, whose quoted cell in acceptEdits mode reads
  `prompts`, and the same check reports that cell. The record itself is never
  changed.

A kernel script finds the Claude Code process it runs under by walking its own
parent chain in the process table. The record of the probe that tried it in
real sessions, `fixtures/probes/process-walk-linux.json`, must therefore read
`ancestor-found` for both versions the round ran on, in default and in
acceptEdits mode, in the outcome table and in each cell's own row, and each
row's ancestor must be a `claude` process above the script in the chain it
walked, whose pid is the CLAUDE_PID the hook saw.

- `test_process_walk_finds_the_claude_ancestor`: the real record reads so. Its
  cases whose ids start with `seeded` each read a copy of the record, written
  to a temporary folder at test time, with one cell changed in one way, and
  the same check reports that cell alone.

UCG's guard hands a kernel script the session's identity from its own hook
input, and the first segment launch arms that guard moments before the call
that needs it. The record of the probe that armed a hook inside a session and
made one more tool call, `fixtures/probes/first-launch-hook-handoff.json`, must
therefore read `fired` for the version the round ran on, in default and in
acceptEdits mode, in the outcome table and in each cell's own row, and each
row's hook input must have held `session_id` and `tool_use_id`.

- `test_handoff_hook_fired_with_ids`: the real record reads so. Its cases whose
  ids start with `seeded` each read a copy of the record, written to a
  temporary folder at test time, with one cell changed in one way, and the same
  check reports that cell alone.

The launch of a run rests on both at once: the guard hands it the session's
identity, and its own walk finds the `claude` process that identity belongs to.
So both records must read so together, the handoff `fired` on the version the
round ran on and the walk `ancestor-found` there too, on Linux.

- `test_launch_handoff_and_walk_outcomes`: the two real records read so. Its
  cases whose ids start with `seeded` each read a copy of both, written to a
  temporary folder at test time, with one of them changed in one way, and the
  same check reports that change alone.

A session belongs to the run whose record holds its session id or its `claude`
process. `/clear` must not take it out of its run, so the record of the probe
that cleared a session, `fixtures/probes/claude-pid-across-clear.json`, must
state that one of the two stayed: the hook input kept its `session_id`, or the
outcome reads `same-pid` and the hook saw one CLAUDE_PID, with one start time,
before and after.

- `test_clear_keeps_session_id_or_process`: the real record reads so, and so
  does a copy whose session id stayed while the process changed. Its cases
  whose ids start with `seeded` each read a copy, written to a temporary folder
  at test time, changed in one way, and the same check reports that change.

The Stop hook books a turn only in a session of an open run, so a `claude -p`
session a run's session starts must be told from it by its hook input. The two
records of the Stop-input probes, `fixtures/probes/stop-input-interactive.json`
(the version the round ran on) and `stop-input-floor-version.json` (2.1.295),
must therefore state the outcome `own` for that child's `Stop`, and the hook
inputs they list must hold it: each child's `Stop` carries the id its session
started with, and no id a `Stop` of another session of the round carries.

- `test_child_stop_carries_its_own_session_id`: both records and their hook
  inputs read so. Its cases whose ids start with `seeded` each read a copy of
  one record and of its hook inputs, written to a temporary folder at test
  time, with one thing changed, and the same check reports that change alone.

UCG's guard tells the call of an agent from the session's own by its hook
input, since both carry the session's id. The record of the probe that made one
call from a fork, a subagent and a workflow agent of a session,
`fixtures/probes/agent-id-in-forks-and-agents.json`, must therefore state
`agent_id` as present and `session_id` as the parent's for each of the three,
list both among the fields each hook input held, and list no `agent_id` for the
main session's own call; and the hook inputs the round kept must hold it so.

- `test_agent_inputs_carry_agent_id`: the real record and its hook inputs read
  so. Its cases whose ids start with `seeded` each read a copy of them, written
  to a temporary folder at test time, with one thing changed, and the same check
  reports that change alone.

A pinned checkout that moves leaves its pin pair naming a folder that is gone.
The ruling `/ucg-resolve` records for a broken pair, and the launch that
consumes it, are the way out only where the pair still reads `broken` once
`rearm.py` was typed there. So the record of the probe that moved a checkout,
`fixtures/probes/moved-folder-rearm.json`, must state `broken` as the state after
`rearm.py`, and that `rearm.py` refused there, with exit 1.

- `test_moved_folder_reads_broken_after_rearm`: the real record reads so. Its
  cases whose ids start with `seeded` each read a copy of the record, written to
  a temporary folder at test time, with one thing changed, and the same check
  reports that change alone.

A story start looks for the mods of the session's open run in the folder Claude
Code keeps them in, `dev-mods/<session id>`, and takes that id from the run's
record. The record of the probe that resumed a session which had written a mod,
`fixtures/probes/session-mods-resumed-run.json`, must therefore state that the
session id is `kept` and that the folder is `keyed-by-session-id`: the session a
resume gives is then one of the run, and the folder it loads its mods from is
the one that run's record names.

- `test_resumed_session_mods_folder_named_by_run`: the real record reads so, and
  the run a launch of that session wrote names the same folder. Its cases whose
  ids start with `seeded` each read a copy of the record, written to a temporary
  folder at test time, with one thing changed, and the same check reports it.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

_PROBES = Path(__file__).resolve().parent / "fixtures" / "probes"
_RECORD = _PROBES / "allowlist-absolute-path-rule.json"

_MODES = ("default", "acceptEdits")
_CELLS = ("bare", "quoted")
_MATCHES = "matches-without-prompt"


def _outcome_problems(record: dict) -> list[str]:
    """Each mode and cell whose outcome is not `matches-without-prompt`, in the table or in the cell's row."""
    problems = []
    table = record.get("outcome")
    rows = record.get("cells")
    for mode in _MODES:
        for cell in _CELLS:
            stated = (table.get(mode) or {}).get(cell) if isinstance(table, dict) else None
            if stated != _MATCHES:
                problems.append(f"the outcome table reads {stated!r} for {mode} {cell}")
            found = [row for row in rows or () if isinstance(row, dict) and (row.get("mode"), row.get("cell")) == (mode, cell)]
            if len(found) != 1:
                problems.append(f"{len(found)} rows for {mode} {cell}, not one")
            elif found[0].get("outcome") != _MATCHES:
                problems.append(f"the row for {mode} {cell} reads {found[0].get('outcome')!r}")
    return problems


@pytest.mark.parametrize("case", ["the-probe-record", "seeded-quoted-cell-prompting-in-accept-edits-mode"])
def test_allowlist_rule_matches_without_prompt(case, tmp_path):
    record = json.loads(_RECORD.read_text(encoding="utf-8"))
    if case == "the-probe-record":
        assert _outcome_problems(record) == []
        return
    record["outcome"]["acceptEdits"]["quoted"] = "prompts"
    for row in record["cells"]:
        if (row["mode"], row["cell"]) == ("acceptEdits", "quoted"):
            row["outcome"] = "prompts"
    copy = tmp_path / _RECORD.name
    copy.write_text(json.dumps(record, indent=2), encoding="utf-8")
    problems = _outcome_problems(json.loads(copy.read_text(encoding="utf-8")))
    assert problems == [
        "the outcome table reads 'prompts' for acceptEdits quoted",
        "the row for acceptEdits quoted reads 'prompts'",
    ]


_WALK_RECORD = _PROBES / "process-walk-linux.json"
_WALK_VERSIONS = ("2.1.337", "2.1.295")
_FOUND = "ancestor-found"


def _walk_problems(record: dict) -> list[str]:
    """Each version and mode whose outcome is not `ancestor-found`, in the table or in the cell's row, and each row
    whose ancestor is not the `claude` process CLAUDE_PID names, found above the script in the row's chain."""
    problems = []
    table = record.get("outcome")
    rows = record.get("cells")
    for version in _WALK_VERSIONS:
        for mode in _MODES:
            where = f"{version} {mode}"
            stated = (table.get(version) or {}).get(mode) if isinstance(table, dict) else None
            if stated != _FOUND:
                problems.append(f"the outcome table reads {stated!r} for {where}")
            found = [
                row
                for row in rows or ()
                if isinstance(row, dict) and (row.get("claude_code_version"), row.get("mode")) == (version, mode)
            ]
            if len(found) != 1:
                problems.append(f"{len(found)} rows for {where}, not one")
                continue
            row = found[0]
            if row.get("outcome") != _FOUND:
                problems.append(f"the row for {where} reads {row.get('outcome')!r}")
            ancestor = row.get("ancestor") or {}
            if ancestor.get("name") != "claude" or str(ancestor.get("pid")) != row.get("claude_pid"):
                problems.append(f"the ancestor of the row for {where} is not the claude process CLAUDE_PID names")
            if ancestor not in (row.get("chain") or [])[1:]:
                problems.append(f"the chain of the row for {where} does not hold its ancestor above the script")
    return problems


def _no_ancestor(record: dict, row: dict) -> None:
    record["outcome"]["2.1.295"]["acceptEdits"] = row["outcome"] = "no-ancestor"


def _ancestor_of_another_name(record: dict, row: dict) -> None:
    row["chain"][2]["name"] = row["ancestor"]["name"] = "sample-shell"


def _script_as_its_own_ancestor(record: dict, row: dict) -> None:
    del row["chain"][:2]


_NOT_THE_PROCESS = "the ancestor of the row for 2.1.295 acceptEdits is not the claude process CLAUDE_PID names"
# Each change to the row for the floor version in acceptEdits mode, and what the check says of it.
_WALK_SEEDS = {
    "seeded-a-cell-with-no-ancestor": (
        _no_ancestor,
        [
            "the outcome table reads 'no-ancestor' for 2.1.295 acceptEdits",
            "the row for 2.1.295 acceptEdits reads 'no-ancestor'",
        ],
    ),
    "seeded-a-cell-left-out": (
        lambda record, row: record["cells"].remove(row),
        ["0 rows for 2.1.295 acceptEdits, not one"],
    ),
    "seeded-an-ancestor-of-another-name": (_ancestor_of_another_name, [_NOT_THE_PROCESS]),
    "seeded-an-ancestor-claude-pid-does-not-name": (lambda record, row: row.update(claude_pid="424299"), [_NOT_THE_PROCESS]),
    "seeded-the-script-as-its-own-ancestor": (
        _script_as_its_own_ancestor,
        ["the chain of the row for 2.1.295 acceptEdits does not hold its ancestor above the script"],
    ),
}


@pytest.mark.parametrize("case", ["the-probe-record", *_WALK_SEEDS])
def test_process_walk_finds_the_claude_ancestor(case, tmp_path):
    record = json.loads(_WALK_RECORD.read_text(encoding="utf-8"))
    if case == "the-probe-record":
        assert _walk_problems(record) == []
        return
    change, expected = _WALK_SEEDS[case]
    change(record, next(row for row in record["cells"] if (row["claude_code_version"], row["mode"]) == ("2.1.295", "acceptEdits")))
    copy = tmp_path / _WALK_RECORD.name
    copy.write_text(json.dumps(record, indent=2), encoding="utf-8")
    assert _walk_problems(json.loads(copy.read_text(encoding="utf-8"))) == expected


_HANDOFF_RECORD = _PROBES / "first-launch-hook-handoff.json"
_HANDED_FIELDS = ("session_id", "tool_use_id")
_FIRED = "fired"


def _handoff_problems(record: dict) -> list[str]:
    """Each mode of the version the round ran on whose outcome is not `fired`, in the table or in the cell's row, and
    each row whose hook did not fire or whose input held no session id or no tool call id."""
    problems = []
    version = record.get("claude_code_version")
    table = record.get("outcome")
    rows = record.get("cells")
    for mode in _MODES:
        stated = (table.get(version) or {}).get(mode) if isinstance(table, dict) else None
        if stated != _FIRED:
            problems.append(f"the outcome table reads {stated!r} for {mode}")
        found = [
            row for row in rows or () if isinstance(row, dict) and (row.get("claude_code_version"), row.get("mode")) == (version, mode)
        ]
        if len(found) != 1:
            problems.append(f"{len(found)} rows for {mode}, not one")
            continue
        row = found[0]
        if row.get("outcome") != _FIRED or row.get("fired") is not True:
            problems.append(f"the row for {mode} reads {row.get('outcome')!r}, fired {row.get('fired')!r}")
        missing = [name for name in _HANDED_FIELDS if name not in (row.get("hook_input_fields") or ())]
        if missing:
            problems.append(f"the hook input of the row for {mode} held no {' and no '.join(missing)}")
    return problems


def _hook_not_fired(record: dict, row: dict) -> None:
    record["outcome"][row["claude_code_version"]][row["mode"]] = row["outcome"] = "not-fired"
    row["fired"] = False


def _input_without_a_session_id(record: dict, row: dict) -> None:
    row["hook_input_fields"].remove("session_id")


def _input_without_a_tool_call_id(record: dict, row: dict) -> None:
    row["hook_input_fields"].remove("tool_use_id")


def _row_left_out(record: dict, row: dict) -> None:
    record["cells"].remove(row)


_HANDOFF_SEEDS = {
    "seeded-hook-not-fired-in-accept-edits-mode": (
        _hook_not_fired,
        [
            "the outcome table reads 'not-fired' for acceptEdits",
            "the row for acceptEdits reads 'not-fired', fired False",
        ],
    ),
    "seeded-hook-input-without-a-session-id": (
        _input_without_a_session_id,
        ["the hook input of the row for acceptEdits held no session_id"],
    ),
    "seeded-hook-input-without-a-tool-call-id": (
        _input_without_a_tool_call_id,
        ["the hook input of the row for acceptEdits held no tool_use_id"],
    ),
    "seeded-row-left-out": (_row_left_out, ["0 rows for acceptEdits, not one"]),
}


@pytest.mark.parametrize("case", ["the-probe-record", *_HANDOFF_SEEDS])
def test_handoff_hook_fired_with_ids(case, tmp_path):
    record = json.loads(_HANDOFF_RECORD.read_text(encoding="utf-8"))
    if case == "the-probe-record":
        assert _handoff_problems(record) == []
        return
    change, expected = _HANDOFF_SEEDS[case]
    version = record["claude_code_version"]
    change(record, next(row for row in record["cells"] if (row["claude_code_version"], row["mode"]) == (version, "acceptEdits")))
    copy = tmp_path / _HANDOFF_RECORD.name
    copy.write_text(json.dumps(record, indent=2), encoding="utf-8")
    assert _handoff_problems(json.loads(copy.read_text(encoding="utf-8"))) == expected


def _launch_problems(handoff: dict, walk: dict) -> list[str]:
    """Where the two records do not state the outcomes a launch needs: the handoff `fired`, and the walk
    `ancestor-found` on Linux, on the version the handoff's round ran on among others."""
    problems = [*_handoff_problems(handoff), *_walk_problems(walk)]
    if walk.get("platform") != "linux":
        problems.append(f"the walk ran on {walk.get('platform')!r}, not on Linux")
    version = handoff.get("claude_code_version")
    if version not in walk["outcome"]:
        problems.append(f"the walk has no outcome for {version!r}, the version the handoff's round ran on")
    return problems


def _handoff_not_fired(handoff: dict, walk: dict) -> None:
    handoff["outcome"]["2.1.337"]["default"] = "not-fired"


def _walk_found_no_ancestor(handoff: dict, walk: dict) -> None:
    walk["outcome"]["2.1.337"]["default"] = "no-ancestor"


def _handoff_on_a_version_the_walk_never_saw(handoff: dict, walk: dict) -> None:
    handoff["claude_code_version"] = "9.9.9"
    handoff["outcome"]["9.9.9"] = handoff["outcome"].pop("2.1.337")
    for row in handoff["cells"]:
        if row["claude_code_version"] == "2.1.337":
            row["claude_code_version"] = "9.9.9"


_LAUNCH_SEEDS = {
    "seeded-handoff-not-fired": (_handoff_not_fired, ["the outcome table reads 'not-fired' for default"]),
    "seeded-walk-with-no-ancestor": (
        _walk_found_no_ancestor,
        ["the outcome table reads 'no-ancestor' for 2.1.337 default"],
    ),
    "seeded-walk-on-another-platform": (
        lambda handoff, walk: walk.update(platform="darwin"),
        ["the walk ran on 'darwin', not on Linux"],
    ),
    "seeded-handoff-on-a-version-the-walk-never-saw": (
        _handoff_on_a_version_the_walk_never_saw,
        ["the walk has no outcome for '9.9.9', the version the handoff's round ran on"],
    ),
}


@pytest.mark.parametrize("case", ["the-probe-records", *_LAUNCH_SEEDS])
def test_launch_handoff_and_walk_outcomes(case, tmp_path):
    records = [json.loads(path.read_text(encoding="utf-8")) for path in (_HANDOFF_RECORD, _WALK_RECORD)]
    if case == "the-probe-records":
        assert _launch_problems(*records) == []
        return
    change, expected = _LAUNCH_SEEDS[case]
    change(*records)
    copies = [tmp_path / path.name for path in (_HANDOFF_RECORD, _WALK_RECORD)]
    for copy, record in zip(copies, records, strict=True):
        copy.write_text(json.dumps(record, indent=2), encoding="utf-8")
    assert _launch_problems(*(json.loads(copy.read_text(encoding="utf-8")) for copy in copies)) == expected


_CLEAR_RECORD = _PROBES / "claude-pid-across-clear.json"
_SAME_PID = "same-pid"


def _clear_problems(record: dict) -> list[str]:
    """What the record of the `/clear` probe says changed, when neither the session id nor the process stayed."""
    before, after = record.get("before_clear") or {}, record.get("after_clear") or {}
    if before.get("session_id") and before["session_id"] == after.get("session_id"):
        return []
    problems = []
    if record.get("outcome") != _SAME_PID:
        problems.append(f"the outcome reads {record.get('outcome')!r}")
    for name in ("claude_pid", "claude_start_time"):
        if not before.get(name) or before[name] != after.get(name):
            problems.append(f"{name} reads {before.get(name)!r} before the clear and {after.get(name)!r} after it")
    return problems


def _another_process(record: dict) -> None:
    record["after_clear"].update(claude_pid="424224", claude_start_time=500030999)


def _another_process_under_the_same_session(record: dict) -> None:
    _another_process(record)
    record["outcome"] = "pid-changed"
    record["after_clear"]["session_id"] = record["before_clear"]["session_id"]


def _no_session_id_and_another_process(record: dict) -> None:
    _another_process(record)
    for side in ("before_clear", "after_clear"):
        record[side]["session_id"] = None


_CLEAR_PID_CHANGED = "claude_pid reads '424223' before the clear and '424224' after it"
_CLEAR_START_CHANGED = "claude_start_time reads 500030553 before the clear and 500030999 after it"
_CLEAR_SEEDS = {
    "seeded-outcome-pid-changed": (lambda record: record.update(outcome="pid-changed"), ["the outcome reads 'pid-changed'"]),
    "seeded-another-process-under-the-outcome-same-pid": (_another_process, [_CLEAR_PID_CHANGED, _CLEAR_START_CHANGED]),
    "seeded-the-pid-used-again": (
        lambda record: record["after_clear"].update(claude_start_time=500030999),
        [_CLEAR_START_CHANGED],
    ),
    "seeded-no-session-id-and-another-process": (_no_session_id_and_another_process, [_CLEAR_PID_CHANGED, _CLEAR_START_CHANGED]),
    "seeded-no-process-recorded": (
        lambda record: [record[side].pop("claude_pid") for side in ("before_clear", "after_clear")],
        ["claude_pid reads None before the clear and None after it"],
    ),
}


@pytest.mark.parametrize("case", ["the-probe-record", "the-session-id-kept-under-another-process", *_CLEAR_SEEDS])
def test_clear_keeps_session_id_or_process(case, tmp_path):
    record = json.loads(_CLEAR_RECORD.read_text(encoding="utf-8"))
    if case == "the-probe-record":
        assert _clear_problems(record) == []
        return
    change, expected = _CLEAR_SEEDS.get(case, (_another_process_under_the_same_session, []))
    change(record)
    copy = tmp_path / _CLEAR_RECORD.name
    copy.write_text(json.dumps(record, indent=2), encoding="utf-8")
    assert _clear_problems(json.loads(copy.read_text(encoding="utf-8"))) == expected


_HOOK_INPUTS = Path(__file__).resolve().parents[2] / "assets" / "seeded" / "hook-inputs"
# Each record of the Stop-input probes, and the version it must name.
_STOP_INPUTS = {"stop-input-interactive": "2.1.337", "stop-input-floor-version": "2.1.295"}
_OWN = "own"


def _child_stop_problems(probes: Path, inputs: Path, name: str) -> list[str]:
    """What the record `name` in `probes`, or a hook input it lists, kept in the folder of that name in `inputs`, says
    other than that a child session's Stop carries the child's own session id, on the version the record must name."""
    record = json.loads((probes / f"{name}.json").read_text(encoding="utf-8"))
    problems = []
    if record.get("claude_code_version") != _STOP_INPUTS[name]:
        problems.append(f"{name}: the record names the version {record.get('claude_code_version')!r}")
    stated = (record.get("outcome") or {}).get("child_stop_session_id")
    if stated != _OWN:
        problems.append(f"{name}: the outcome reads {stated!r}")
    ids: dict[tuple[str, str], set] = {}
    for row in record.get("events") or ():
        held = json.loads((inputs / name / row["fixture"]).read_text(encoding="utf-8"))
        ids.setdefault((row["session"], row["hook_event_name"]), set()).add(held.get("session_id"))
    stops = ids.get(("child", "Stop"), set())
    if len(stops) != 1 or None in stops:
        problems.append(f"{name}: the child's Stop inputs hold {len(stops - {None})} session ids, not one")
    if stops != ids.get(("child", "SessionStart"), set()):
        problems.append(f"{name}: the child's Stop does not hold the session id the child started with")
    others = {held for (session, event), found in ids.items() if session != "child" and event == "Stop" for held in found}
    if not others:
        problems.append(f"{name}: no other session of the round has a Stop to tell the child's from")
    if stops & others:
        problems.append(f"{name}: the child's Stop holds the session id of another session's Stop")
    return problems


def _child_stop_row(record: dict) -> dict:
    return next(row for row in record["events"] if (row["session"], row["hook_event_name"]) == ("child", "Stop"))


def _parents_id(record: dict, inputs: Path) -> None:
    """The child's Stop input given the session id of the main session's."""
    main = next(row for row in record["events"] if (row["session"], row["hook_event_name"]) == ("main", "Stop"))
    path = inputs / _child_stop_row(record)["fixture"]
    held = json.loads(path.read_text(encoding="utf-8"))
    held["session_id"] = json.loads((inputs / main["fixture"]).read_text(encoding="utf-8"))["session_id"]
    path.write_text(json.dumps(held), encoding="utf-8")


def _no_id(record: dict, inputs: Path) -> None:
    path = inputs / _child_stop_row(record)["fixture"]
    held = json.loads(path.read_text(encoding="utf-8"))
    del held["session_id"]
    path.write_text(json.dumps(held), encoding="utf-8")


_STARTED_WITH = "{0}: the child's Stop does not hold the session id the child started with"
_CHILD_SEEDS = {
    "outcome-parent": (lambda record, inputs: record["outcome"].update(child_stop_session_id="parent"), ["{0}: the outcome reads 'parent'"]),
    "outcome-no-stop": (lambda record, inputs: record["outcome"].update(child_stop_session_id="no-stop"), ["{0}: the outcome reads 'no-stop'"]),
    "no-outcome": (lambda record, inputs: record.pop("outcome"), ["{0}: the outcome reads None"]),
    "another-version": (lambda record, inputs: record.update(claude_code_version="9.9.9"), ["{0}: the record names the version '9.9.9'"]),
    "the-parents-id-in-the-childs-stop": (_parents_id, [_STARTED_WITH, "{0}: the child's Stop holds the session id of another session's Stop"]),
    "no-id-in-the-childs-stop": (_no_id, ["{0}: the child's Stop inputs hold 0 session ids, not one", _STARTED_WITH]),
    "no-stop-of-the-child": (
        lambda record, inputs: record["events"].remove(_child_stop_row(record)),
        ["{0}: the child's Stop inputs hold 0 session ids, not one", _STARTED_WITH],
    ),
}
# The record each seeded case changes, so both are.
_CHILD_CASES = {f"seeded-{name}-{seed}": (name, seed) for name in _STOP_INPUTS for seed in _CHILD_SEEDS}


@pytest.mark.parametrize("case", ["the-probe-records", *_CHILD_CASES])
def test_child_stop_carries_its_own_session_id(case, tmp_path):
    if case == "the-probe-records":
        assert [problem for name in _STOP_INPUTS for problem in _child_stop_problems(_PROBES, _HOOK_INPUTS, name)] == []
        return
    name, seed = _CHILD_CASES[case]
    change, expected = _CHILD_SEEDS[seed]
    inputs = tmp_path / "hook-inputs"
    shutil.copytree(_HOOK_INPUTS / name, inputs / name)
    record = json.loads((_PROBES / f"{name}.json").read_text(encoding="utf-8"))
    change(record, inputs / name)
    (tmp_path / f"{name}.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    assert _child_stop_problems(tmp_path, inputs, name) == [problem.format(name) for problem in expected]


_AGENT_IDS = "agent-id-in-forks-and-agents"
_MAIN = "main-session"
_AGENT_CALLERS = ("fork", "subagent", "workflow-agent")


def _agent_id_problems(probes: Path, inputs: Path) -> list[str]:
    """What the record of the agent-id probe in `probes`, or a hook input it kept in `inputs`, says other than that the
    call of each agent carries an `agent_id` beside the session id of the main session, whose own call carries none."""
    record = json.loads((probes / f"{_AGENT_IDS}.json").read_text(encoding="utf-8"))
    table, fields = record.get("outcome") or {}, record.get("hook_input_fields") or {}
    held = {
        caller: json.loads((inputs / _AGENT_IDS / f"{caller}.json").read_text(encoding="utf-8"))["hook_input"]
        for caller in (_MAIN, *_AGENT_CALLERS)
    }
    problems = []
    if "agent_id" in (fields.get(_MAIN) or ()):
        problems.append("the fields listed for the main session's own call hold agent_id")
    if "agent_id" in held[_MAIN]:
        problems.append("the main session's own hook input carries an agent_id")
    for caller in _AGENT_CALLERS:
        for name, needed in (("agent_id", "present"), ("session_id", "parent")):
            stated = (table.get(caller) or {}).get(name)
            if stated != needed:
                problems.append(f"the outcome table reads {stated!r} for {name} of the {caller}")
            if name not in (fields.get(caller) or ()):
                problems.append(f"the fields listed for the {caller} hold no {name}")
        if not held[caller].get("agent_id"):
            problems.append(f"the hook input of the {caller} carries no agent_id")
        if held[caller].get("session_id") != held[_MAIN]["session_id"]:
            problems.append(f"the hook input of the {caller} carries another session_id than the main session's")
    return problems


# Each change to the copies, for one caller: what it does to the record and to the caller's hook input, and what the
# check says of it.
_AGENT_SEEDS = {
    "no-agent-id-in-the-hook-input": (
        lambda record, held, caller: held.pop("agent_id"),
        "the hook input of the {0} carries no agent_id",
    ),
    "another-session-id-in-the-hook-input": (
        lambda record, held, caller: held.update(session_id="00000000-0000-4000-8000-000000000102"),
        "the hook input of the {0} carries another session_id than the main session's",
    ),
    "agent-id-absent-in-the-outcome-of-a-call-whose-fields-list-it": (
        lambda record, held, caller: record["outcome"][caller].update(agent_id="absent"),
        "the outcome table reads 'absent' for agent_id of the {0}",
    ),
    "another-session-in-the-outcome": (
        lambda record, held, caller: record["outcome"][caller].update(session_id="other"),
        "the outcome table reads 'other' for session_id of the {0}",
    ),
    "no-agent-id-among-the-fields-of-a-call-whose-outcome-says-present": (
        lambda record, held, caller: record["hook_input_fields"][caller].remove("agent_id"),
        "the fields listed for the {0} hold no agent_id",
    ),
}
_MAIN_SEEDS = {
    "an-agent-id-in-the-main-sessions-hook-input": (
        lambda record, held, caller: held.update(agent_id="a0000000000000017"),
        "the main session's own hook input carries an agent_id",
    ),
    "agent-id-among-the-main-sessions-fields": (
        lambda record, held, caller: record["hook_input_fields"][caller].append("agent_id"),
        "the fields listed for the main session's own call hold agent_id",
    ),
}
# The caller each seeded case changes, so every one of them is.
_AGENT_CASES = {
    **{f"seeded-{caller}-{seed}": (caller, *_AGENT_SEEDS[seed]) for caller in _AGENT_CALLERS for seed in _AGENT_SEEDS},
    **{f"seeded-{seed}": (_MAIN, *_MAIN_SEEDS[seed]) for seed in _MAIN_SEEDS},
}


@pytest.mark.parametrize("case", ["the-probe-record", *_AGENT_CASES])
def test_agent_inputs_carry_agent_id(case, tmp_path):
    if case == "the-probe-record":
        assert _agent_id_problems(_PROBES, _HOOK_INPUTS) == []
        return
    caller, change, expected = _AGENT_CASES[case]
    shutil.copytree(_HOOK_INPUTS / _AGENT_IDS, tmp_path / _AGENT_IDS)
    record = json.loads((_PROBES / f"{_AGENT_IDS}.json").read_text(encoding="utf-8"))
    path = tmp_path / _AGENT_IDS / f"{caller}.json"
    kept = json.loads(path.read_text(encoding="utf-8"))
    change(record, kept["hook_input"], caller)
    path.write_text(json.dumps(kept), encoding="utf-8")
    (tmp_path / f"{_AGENT_IDS}.json").write_text(json.dumps(record), encoding="utf-8")
    assert _agent_id_problems(tmp_path, tmp_path) == [expected.format(caller)]


_MOVED_RECORD = _PROBES / "moved-folder-rearm.json"
_BROKEN = "broken"


def _moved_problems(record: dict) -> list[str]:
    """What the record of the moved checkout says other than that `rearm.py` refused there and left the state `broken`."""
    problems = []
    stated = (record.get("outcome") or {}).get("state_after_rearm")
    if stated != _BROKEN:
        problems.append(f"the outcome reads {stated!r} after rearm.py")
    if _BROKEN not in (record.get("outcome_values") or {}):
        problems.append("the values an outcome can have hold no broken")
    code = (record.get("rearm") or {}).get("exit_code")
    if code != 1:
        problems.append(f"rearm.py exited {code!r}")
    return problems


# Each change to a copy of the record, and what the check says of it.
_MOVED_SEEDS = {
    "seeded-the-state-reads-entries": (
        lambda record: record["outcome"].update(state_after_rearm="entries"),
        ["the outcome reads 'entries' after rearm.py"],
    ),
    "seeded-the-state-reads-never": (
        lambda record: record["outcome"].update(state_after_rearm="never"),
        ["the outcome reads 'never' after rearm.py"],
    ),
    "seeded-no-outcome": (lambda record: record.pop("outcome"), ["the outcome reads None after rearm.py"]),
    "seeded-broken-means-nothing": (
        lambda record: record["outcome_values"].pop(_BROKEN),
        ["the values an outcome can have hold no broken"],
    ),
    "seeded-rearm-did-not-refuse": (lambda record: record["rearm"].update(exit_code=0), ["rearm.py exited 0"]),
}


@pytest.mark.parametrize("case", ["the-probe-record", *_MOVED_SEEDS])
def test_moved_folder_reads_broken_after_rearm(case, tmp_path):
    record = json.loads(_MOVED_RECORD.read_text(encoding="utf-8"))
    if case == "the-probe-record":
        assert _moved_problems(record) == []
        return
    change, expected = _MOVED_SEEDS[case]
    change(record)
    copy = tmp_path / _MOVED_RECORD.name
    copy.write_text(json.dumps(record, indent=2), encoding="utf-8")
    assert _moved_problems(json.loads(copy.read_text(encoding="utf-8"))) == expected


_RESUMED_MODS_RECORD = _PROBES / "session-mods-resumed-run.json"
_BEFORE_RESUME, _ANOTHER_ID = "sample-session", "another-sample-session"
_MODS_FOLDER = "dev-mods"


def _resumed_mods_problems(record: dict, runs) -> list[str]:
    """What the record of the resumed session says other than that the resume leaves it in its run, one of `runs`, and that
    its mods folder is the one that run's record names."""
    outcome, values = record.get("outcome") or {}, record.get("outcome_values") or {}
    problems = [f"the values an outcome can have hold no {word}" for word in ("kept", "keyed-by-session-id") if word not in values]
    after = {"kept": _BEFORE_RESUME, "changed": _ANOTHER_ID}.get(outcome.get("session_id"))
    folder = {"keyed-by-session-id": f"{_MODS_FOLDER}/{after}", "other": f"{_MODS_FOLDER}/sample-folder"}.get(outcome.get("mods_folder"))
    # The session goes on under that id in another process than the one the run's record holds.
    run_id = runs.run_of(after, (4343, 7002))
    if run_id is None:
        problems.append(f"the session belongs to no run after the resume: its id reads {outcome.get('session_id')!r}")
        return problems
    held = json.loads(runs.record_file({"run_id": run_id}).read_text(encoding="utf-8"))
    if folder != f"{_MODS_FOLDER}/{held['session_id']}":
        problems.append(f"the run names another folder than the session's: its folder reads {outcome.get('mods_folder')!r}")
    return problems


# Each change to a copy of the record, and what the check says of it.
_RESUMED_MODS_SEEDS = {
    "seeded-another-session-id-after-the-resume": (
        lambda record: record["outcome"].update(session_id="changed"),
        ["the session belongs to no run after the resume: its id reads 'changed'"],
    ),
    "seeded-another-folder-after-the-resume": (
        lambda record: record["outcome"].update(mods_folder="other"),
        ["the run names another folder than the session's: its folder reads 'other'"],
    ),
    "seeded-no-folder-stated": (
        lambda record: record["outcome"].pop("mods_folder"),
        ["the run names another folder than the session's: its folder reads None"],
    ),
    "seeded-no-outcome": (
        lambda record: record.pop("outcome"),
        ["the session belongs to no run after the resume: its id reads None"],
    ),
    "seeded-the-words-mean-nothing": (
        lambda record: record.pop("outcome_values"),
        ["the values an outcome can have hold no kept", "the values an outcome can have hold no keyed-by-session-id"],
    ),
}


@pytest.mark.parametrize("case", ["the-probe-record", *_RESUMED_MODS_SEEDS])
def test_resumed_session_mods_folder_named_by_run(case, tmp_path, monkeypatch):
    import run_history

    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "sample-state"))
    runs = run_history.Runs(tmp_path)
    runs.launch("2026-01-01T00:00:00Z", session=_BEFORE_RESUME)
    record = json.loads(_RESUMED_MODS_RECORD.read_text(encoding="utf-8"))
    if case == "the-probe-record":
        assert _resumed_mods_problems(record, runs) == []
        return
    change, expected = _RESUMED_MODS_SEEDS[case]
    change(record)
    copy = tmp_path / _RESUMED_MODS_RECORD.name
    copy.write_text(json.dumps(record, indent=2), encoding="utf-8")
    assert _resumed_mods_problems(json.loads(copy.read_text(encoding="utf-8")), runs) == expected
