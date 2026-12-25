#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the window of the run rules: when `run_rules_apply`, in `lib/ucg_records.py` and in the guard's copy of it,
says that they apply to a session.

They apply to a run's session (`test_run_of.py`) from the run's launch until an
Epic-close record of its Epic written after that launch. While the run-history
chain holds a launch with no run-end entry whose run record is lost, they apply
to every session of the repository.

- `test_run_end_does_not_lift`: not before the launch; from it on, to the
  session by its id and by its process; after a run-end entry, whatever its
  reason; and no longer once the Epic is closed, with a run-end entry or with
  none.
- `test_epic_close_that_lifts_nothing`: a record of another Epic, of an Epic id
  that is no text, of a time before the launch or in its own second, with no
  time or one that cannot be read or names no zone; a log that cannot be
  read, that a newer release wrote or whose last append was cut off. Each leaves
  the rules in force, while the run is open and once it ended. A later record
  of the Epic then lifts them, and what lifts nothing, written after it, does
  not bring them back.
- `test_several_runs_of_one_session`: one run whose Epic is not closed is
  enough, whichever it is; a launch after the Epic's close opens a new window;
  one close lifts every run of its Epic launched before it.
- `test_lost_record_all_sessions`: a run record that is missing, cannot be
  read, is malformed or differs from its launch entry in any field the entry
  repeats puts every session under the rules, the session of another run whose
  Epic is closed among them, until the run's own run-end entry: the end of a
  run launched after it leaves it open, and so does an entry of another kind
  that names it.
- `test_other_session_keeps_7x`: while runs are open, a session each of their
  records tells apart from its own keeps 7.x behaviour, and no other does, also
  once a later run ended; so does every session where no launch entry is open,
  the one a lost record named among them.
- `test_session_that_cannot_be_told_apart`: while a run is open, a session with
  no process to compare or no session id may be the run's own, whether or not
  another run ended since.
- `test_chain_that_cannot_be_read`: a chain that cannot be read puts every
  session under the rules; one that is missing puts under them the session a
  run record still names, also once a later launch began the chain again, and
  no other that can be told apart; and an append cut off at its end is no
  entry.
- `test_agents_inherit_run_rules`: the hook inputs of a subagent and of a
  workflow agent, as real sessions gave them, carry the session's id.
- `test_reads_what_it_needs`: of the run records, the ones of the open runs and
  of the session's own alone, and the Epic-close log only for a session of a
  run, since the guard asks at every tool call.
- `test_epic_close_lifts`: after the Epic-close record a real
  `run_launch.py --end --epic-close` writes, the rules no longer apply to the
  run's session, by its id and by its process; after a close it refused, they do.
- `test_on_what_a_launch_writes`: the same answers on the records a real launch
  leaves; and a record that lost its Epic is lost for the rules and for the
  launch that closes its run alike.

Every case asks the library and the guard's copy, which must answer alike
(`run_history.py`). Every id, pid and time is invented, or read from the
captured hook inputs, whose ids are.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
_SCRIPTS = _TESTS.parent
_HOOK_INPUTS = _SCRIPTS.parent / "assets" / "seeded" / "hook-inputs"

_LAUNCHED = "2026-01-02T03:04:05Z"
_BEFORE = "2026-01-02T03:04:04Z"
_AFTER = "2026-01-02T03:04:06Z"
_LATER = "2026-01-03T00:00:00Z"
_LAST = "2026-01-04T00:00:00Z"
# The run's session; the same one after /clear, and resumed under another process; and three other sessions.
_RUN = ("sample-session", (4242, 7001))
_CLEARED = ("cleared-sample-session", _RUN[1])
_RESUMED = (_RUN[0], (4243, 7501))
_OTHER = ("another-sample-session", (5151, 9001))
_THIRD = ("third-sample-session", (5252, 9002))
_FOURTH = ("fourth-sample-session", (5353, 9003))


def _helper():
    if str(_TESTS) not in sys.path:
        sys.path.insert(0, str(_TESTS))
    import run_history

    return run_history


def _runs(tmp_path: Path, monkeypatch):
    """A repository with no run yet, its state root under `tmp_path`."""
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "sample-state"))
    return _helper().Runs(tmp_path)


# ---------------------------------------------------------------------------
# From the launch to the Epic's close
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("named", ["by-its-id", "by-its-process"])
@pytest.mark.parametrize("reason", ["session-gone", "record-lost", "record-changed", "no-run-end"])
def test_run_end_does_not_lift(reason, named, tmp_path, monkeypatch):
    runs = _runs(tmp_path, monkeypatch)
    session = _RESUMED if named == "by-its-id" else _CLEARED
    assert runs.rules(*session) is False
    run = runs.launch(_LAUNCHED)
    assert runs.rules(*session) is True
    if reason != "no-run-end":
        runs.end(run, reason)
        assert runs.rules(*session) is True
    runs.close("61", _AFTER)
    assert runs.rules(*session) is False


# What stands in the Epic-close log and lifts nothing from the run launched at _LAUNCHED, whose Epic is `61`.
_NO_CLOSE = {
    "another-epic": lambda runs: runs.close("71", _AFTER),
    "an-epic-id-that-is-no-text": lambda runs: runs.close(61, _AFTER),
    "before-the-launch": lambda runs: runs.close("61", _BEFORE),
    "in-the-launchs-own-second": lambda runs: runs.close("61", _LAUNCHED),
    "with-no-time": lambda runs: runs.close("61", None),
    "with-a-time-that-is-no-text": lambda runs: runs.close("61", 20260102),
    "with-a-time-that-cannot-be-read": lambda runs: runs.close("61", "tomorrow"),
    "with-a-time-that-names-no-zone": lambda runs: runs.close("61", _AFTER.removesuffix("Z")),
}


def _lifts(runs) -> bytes:
    """The bytes of an Epic-close log whose one record lifts the rules from that run; the log is taken away."""
    runs.close("61", _AFTER)
    assert runs.rules(*_RUN) is False
    held = runs.close_file.read_bytes()
    runs.close_file.unlink()
    return held


# The same, for what stands there of a log whose record would lift the rules: its bytes before and after the damage.
_DAMAGED = {
    "a-log-that-cannot-be-read": lambda held: b"sample\n" + held,
    "a-log-a-newer-release-wrote": lambda held: held.replace(b'"schema":1', b'"schema":2'),
    "an-append-cut-off": lambda held: held[:-1],
}


@pytest.mark.parametrize("case", [*_NO_CLOSE, *_DAMAGED, "a-folder-in-its-place"])
def test_epic_close_that_lifts_nothing(case, tmp_path, monkeypatch):
    runs = _runs(tmp_path, monkeypatch)
    run = runs.launch(_LAUNCHED)
    if case in _NO_CLOSE:
        _NO_CLOSE[case](runs)
    else:
        held = _lifts(runs)
        if case in _DAMAGED:
            damaged = _DAMAGED[case](held)
            assert damaged != held
            runs.close_file.write_bytes(damaged)
        else:
            runs.close_file.mkdir()
    assert runs.rules(*_RUN) is True
    assert runs.rules(*_OTHER) is False
    runs.end(run)
    assert runs.rules(*_RUN) is True
    if case in _NO_CLOSE:
        runs.close("61", _LATER)
        assert runs.rules(*_RUN) is False
        _NO_CLOSE[case](runs)
        assert runs.rules(*_RUN) is False


_CLOSED = {
    "neither-epic-closed": ((), True),
    "the-earlier-runs-epic-closed": (("61",), True),
    "the-later-runs-epic-closed": (("71",), True),
    "both-epics-closed": (("61", "71"), False),
}


@pytest.mark.parametrize("case", [*_CLOSED, "one-epic-launched-again-after-its-close", "one-epic-launched-twice-before-its-close"])
def test_several_runs_of_one_session(case, tmp_path, monkeypatch):
    runs = _runs(tmp_path, monkeypatch)
    first = runs.launch(_LAUNCHED, epic="61")
    if case in _CLOSED:
        closed, apply = _CLOSED[case]
        runs.launch(_LATER, epic="71")
        for epic in closed:
            runs.close(epic, _LAST)
        assert runs.rules(*_RUN) is apply
        return
    runs.end(first)
    if case == "one-epic-launched-again-after-its-close":
        runs.close("61", _AFTER)
        assert runs.rules(*_RUN) is False
        runs.launch(_LATER, epic="61")
    else:
        runs.launch(_AFTER, epic="61")
    assert runs.rules(*_RUN) is True
    runs.close("61", _LAST)
    assert runs.rules(*_RUN) is False


# ---------------------------------------------------------------------------
# A lost record
# ---------------------------------------------------------------------------

# What stands in the place of the record: None for nothing, `Path` for a folder, else its content.
_LOST = {
    "missing": lambda run: None,
    "a-folder-in-its-place": lambda run: Path,
    "not-json": lambda run: "{",
    "not-utf-8": lambda run: json.dumps(run).encode("utf-8").replace(b"/sample/checkout", b"/sample/\xff"),
    "after-a-byte-order-mark": lambda run: b"\xef\xbb\xbf" + json.dumps(run).encode("utf-8"),
    "nested-too-deep-to-read": lambda run: "[" * 200_000,
    "a-list": lambda run: [run],
    "of-no-schema": lambda run: {name: value for name, value in run.items() if name != "schema"},
    "of-a-schema-that-is-no-number": lambda run: dict(run, schema="1"),
    "of-schema-true": lambda run: dict(run, schema=True),
    "of-schema-zero": lambda run: dict(run, schema=0),
    "of-a-newer-release": lambda run: dict(run, schema=2),
    "with-no-epic": lambda run: {name: value for name, value in run.items() if name != "epic"},
    "with-an-epic-that-is-no-text": lambda run: dict(run, epic=61),
    "naming-another-run": lambda run: dict(run, run_id="epic-61-20260101T000000Z"),
    "naming-another-segment": lambda run: dict(run, segment="seg-20260202T000000Z"),
    "naming-another-session": lambda run: dict(run, session_id=_THIRD[0]),
    "naming-another-process": lambda run: dict(run, pid=_THIRD[1][0]),
    "naming-another-start-time": lambda run: dict(run, start_time=_THIRD[1][1]),
    "naming-another-mode": lambda run: dict(run, mode="headless"),
    "naming-another-time": lambda run: dict(run, written_at=_LATER),
}
# A field of the wrong kind that the record and its launch entry hold alike, so that only its kind tells.
_MALFORMED = {
    "with-a-session-id-that-is-no-text": {"session_id": 7},
    "with-an-empty-session-id": {"session_id": ""},
    "with-a-pid-that-is-no-number": {"pid": "4242"},
    "with-a-start-time-that-is-no-number": {"start_time": "7001"},
    "with-a-time-that-cannot-be-read": {"written_at": "today"},
}


@pytest.mark.parametrize("lost", [*_LOST, *_MALFORMED])
def test_lost_record_all_sessions(lost, tmp_path, monkeypatch):
    runs = _runs(tmp_path, monkeypatch)
    # Another run beside it, open and its record sound, whose Epic is closed: the rules let its session go.
    runs.launch(_BEFORE, session=_OTHER[0], process=_OTHER[1], epic="71")
    runs.close("71", _LAST)
    sessions = [_RUN, _CLEARED, _RESUMED, _OTHER, _THIRD, (_THIRD[0], None), (None, None)]
    if lost in _LOST:
        run = runs.launch(_LAUNCHED)
        assert [runs.rules(*session) for session in (_RUN, _OTHER, _THIRD)] == [True, False, False]
        runs.rewrite(run, _LOST[lost](run))
    else:
        run = runs.launch(_LAUNCHED, **_MALFORMED[lost])
    # What ends another run, launched after it, does not end this one, nor does an entry of another kind that names it.
    runs.end(runs.launch(_AFTER, session=_OTHER[0], process=_OTHER[1], epic="71"))
    runs.add_to_chain({"entry": "sample-entry", "run_id": run["run_id"]})
    # The last launch is sound too: one lost record among several is enough.
    runs.launch(_LATER, session=_OTHER[0], process=_OTHER[1], epic="71")
    runs.close("71", _LAST)
    assert [session for session in sessions if runs.rules(*session) is not True] == []
    # The Epic's close lifts nothing here, since no record says whose Epic it is.
    runs.close("61", _LAST)
    assert [session for session in sessions if runs.rules(*session) is not True] == []
    runs.end(run, "record-lost")
    assert [session for session in sessions if runs.rules(*session) is not False] == []


# ---------------------------------------------------------------------------
# Every other session
# ---------------------------------------------------------------------------


def _open_runs(runs) -> list[tuple]:
    """Two open runs of other sessions, and one that ended since: each session told apart from the open two keeps 7.x
    behaviour, and no other does."""
    runs.launch(_LAUNCHED)
    runs.launch(_LATER, session=_THIRD[0], process=_THIRD[1], epic="71")
    runs.end(runs.launch(_LAST, session=_FOURTH[0], process=_FOURTH[1], epic="81"))
    assert [runs.rules(*session) for session in (_RUN, _THIRD, (_OTHER[0], None), (None, _OTHER[1]))] == [True] * 4
    # The pid of one of them used again, and the start time of one of them alone, name another process.
    return [_OTHER, (_OTHER[0], (_RUN[1][0], 9001)), (_OTHER[0], (5151, _THIRD[1][1]))]


def _another_kind_of_entry(runs) -> list[tuple]:
    """An entry of another kind that names a run with no record: it is no launch, so no run is lost."""
    runs.add_to_chain({"entry": "sample-entry", "run_id": "epic-62-20260101T000000Z"})
    return [_RUN, _OTHER, (None, None)]


def _no_chain(runs) -> list[tuple]:
    assert not runs.chain_file.exists()
    return [_RUN, _OTHER, (_OTHER[0], None), (None, None)]


def _every_run_ended(runs) -> list[tuple]:
    """Two runs that ended, one of them with its record lost, which then names nobody, its own session among them."""
    runs.end(runs.launch(_LAUNCHED))
    runs.end(runs.launch(_LATER, session=_THIRD[0], process=_THIRD[1], epic="71", record=False), "record-lost")
    assert runs.rules(*_RUN) is True
    return [_OTHER, _THIRD, (_OTHER[0], None), (None, None)]


_SEVEN_X = {
    "open-runs-of-others": _open_runs,
    "no-chain": _no_chain,
    "no-launch-entry": _another_kind_of_entry,
    "no-open-launch-entry": _every_run_ended,
}


@pytest.mark.parametrize("case", list(_SEVEN_X))
def test_other_session_keeps_7x(case, tmp_path, monkeypatch):
    runs = _runs(tmp_path, monkeypatch)
    sessions = _SEVEN_X[case](runs)
    assert [session for session in sessions if runs.rules(*session) is not False] == []


_UNTOLD = {
    "no-process-told": (_OTHER[0], None),
    "no-session-id": (None, _OTHER[1]),
    "an-empty-session-id": ("", _OTHER[1]),
    "a-session-id-that-is-no-text": (7, _OTHER[1]),
}


@pytest.mark.parametrize("case", list(_UNTOLD))
def test_session_that_cannot_be_told_apart(case, tmp_path, monkeypatch):
    runs = _runs(tmp_path, monkeypatch)
    session = _UNTOLD[case]
    runs.launch(_LAUNCHED)
    runs.launch(_LATER, session=_THIRD[0], process=_THIRD[1], epic="71")
    assert [runs.rules(*session), runs.rules(*_OTHER)] == [True, False]
    # The end of a later run ends neither of them.
    runs.end(runs.launch("2026-01-03T12:00:00Z", session=_FOURTH[0], process=_FOURTH[1], epic="71"))
    assert [runs.rules(*session), runs.rules(*_OTHER)] == [True, False]
    # Any of the open runs may be its own for as long as that run's Epic is not closed: the first alone, then the last.
    runs.close("71", _LAST)
    assert runs.rules(*session) is True
    runs.launch(_LAST, session=_THIRD[0], process=_THIRD[1], epic="81")
    runs.close("61", "2026-01-05T00:00:00Z")
    assert runs.rules(*session) is True
    runs.close("81", "2026-01-05T00:00:00Z")
    assert runs.rules(*session) is False
    # And for as long as that run is open.
    run = runs.launch("2026-01-06T00:00:00Z")
    assert runs.rules(*session) is True
    runs.end(run)
    assert runs.rules(*session) is False


# ---------------------------------------------------------------------------
# The chain
# ---------------------------------------------------------------------------


def _with_a_newer_schema(chain: bytes) -> bytes:
    """The chain with its first entry written by a newer release."""
    return chain.replace(b'"schema":1', b'"schema":2', 1)


_UNREADABLE = {
    "a-line-that-is-no-entry": lambda chain: b"sample\n" + chain,
    "an-entry-a-newer-release-wrote": _with_a_newer_schema,
}


@pytest.mark.parametrize("case", [*_UNREADABLE, "a-folder-in-its-place"])
def test_chain_that_cannot_be_read(case, tmp_path, monkeypatch):
    runs = _runs(tmp_path, monkeypatch)
    runs.end(runs.launch(_LAUNCHED))
    runs.close("61", _LAST)
    sessions = [_RUN, _OTHER, (None, None)]
    assert [runs.rules(*session) for session in sessions] == [False, False, False]
    held = runs.chain_file.read_bytes()
    runs.chain_file.unlink()
    if case in _UNREADABLE:
        damaged = _UNREADABLE[case](held)
        assert damaged != held
        runs.chain_file.write_bytes(damaged)
    else:
        runs.chain_file.mkdir()
    assert [runs.rules(*session) for session in sessions] == [True, True, True]


def test_chain_that_is_missing(tmp_path, monkeypatch):
    runs = _runs(tmp_path, monkeypatch)
    runs.launch(_LAUNCHED)
    runs.launch(_LATER, session=_THIRD[0], process=_THIRD[1], epic="71")
    runs.close("71", _LAST)
    runs.chain_file.unlink()
    # A run record says a launch was made, and whose; nothing says that a launch is open.
    sessions = [_RUN, _CLEARED, _RESUMED, _THIRD, _OTHER, (_OTHER[0], None)]
    assert [runs.rules(*session) for session in sessions] == [True, True, True, False, False, False]
    # A later launch begins the chain again, which knows nothing of those records: they still say whose they are. Only
    # the session with no process is read otherwise now, since it may be the one of the run that is open.
    runs.launch(_LAST, session=_FOURTH[0], process=_FOURTH[1], epic="81")
    assert [runs.rules(*session) for session in sessions] == [True, True, True, False, False, True]


@pytest.mark.parametrize("cut", ["a-launch-entry", "a-run-end-entry"])
def test_append_to_the_chain_cut_off(cut, tmp_path, monkeypatch):
    runs = _runs(tmp_path, monkeypatch)
    run = runs.launch(_LAUNCHED, record=cut == "a-launch-entry")
    before = len(runs.chain_file.read_bytes())
    if cut == "a-launch-entry":  # no record was written yet, and no run is open whose record is lost
        runs.launch(_LATER, session=_THIRD[0], process=_THIRD[1], epic="71", record=False)
        assert runs.rules(*_OTHER) is True
    else:  # the run whose record is lost has not ended yet
        runs.end(run, "record-lost")
        assert runs.rules(*_OTHER) is False
    with open(runs.chain_file, "r+b") as chain:
        chain.truncate(before + 20)
    assert runs.rules(*_OTHER) is (cut == "a-run-end-entry")


# ---------------------------------------------------------------------------
# A run's agents
# ---------------------------------------------------------------------------

# A hook input a real session gave for an agent, by the version's capture and the kind of agent.
_AGENTS = {
    "a-subagent": "stop-input-interactive/02-subagent-subagentstart.json",
    "a-workflow-agent": "stop-input-interactive/06-workflow-subagentstart.json",
    "a-subagent-on-the-oldest-supported-version": "stop-input-floor-version/03-subagent-subagentstart.json",
    "a-workflow-agent-on-the-oldest-supported-version": "stop-input-floor-version/06-workflow-subagentstart.json",
}


@pytest.mark.parametrize("agent", list(_AGENTS))
def test_agents_inherit_run_rules(agent, tmp_path, monkeypatch):
    captured = json.loads((_HOOK_INPUTS / _AGENTS[agent]).read_text(encoding="utf-8"))
    assert captured["agent_id"] and (captured["agent_type"] == "workflow-subagent") == ("workflow" in agent)
    runs, ask = _runs(tmp_path, monkeypatch), _helper().ask
    # A tool call of the agent: what the capture says of it, and the call.
    event = {**captured, "hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "true"}}
    # Its process is not the run's, so nothing but the session id names the run.
    assert ask("run_rules_apply", runs.common_dir, event, _OTHER[1]) is False
    run = runs.launch(_LAUNCHED, session=captured["session_id"])
    assert ask("run_rules_apply", runs.common_dir, event, _OTHER[1]) is True
    assert ask("run_of", runs.common_dir, event, _OTHER[1]) == run
    # An agent of another session does not, and the run's own agent no longer does once the Epic is closed.
    assert ask("run_rules_apply", runs.common_dir, dict(event, session_id=_OTHER[0]), _OTHER[1]) is False
    runs.close("61", _AFTER)
    assert ask("run_rules_apply", runs.common_dir, event, _OTHER[1]) is False


# ---------------------------------------------------------------------------
# What it reads
# ---------------------------------------------------------------------------


def test_reads_what_it_needs(tmp_path, monkeypatch):
    runs = _runs(tmp_path, monkeypatch)
    own = runs.launch(_LAUNCHED)
    runs.end(own)
    for epic in ("71", "81", "91"):
        runs.end(runs.launch(_LAUNCHED, session=_THIRD[0], process=_THIRD[1], epic=epic))
    still_open = runs.launch(_LATER, session=_THIRD[0], process=_THIRD[1], epic="101")
    sought = {runs.close_file: "the Epic-close log", **{path: path.stem for path in runs.record_file(own).parent.glob("*.json")}}
    assert len(sought) == 6

    def opened(module, session: tuple) -> list[str]:
        """What one call of the predicate of `module` opens of `sought`, each once."""
        seen = set()

        def noting(path, *given, **named):
            seen.add(sought.get(Path(path)))
            return open(path, *given, **named)

        with monkeypatch.context() as patched:
            patched.setattr(module, "open", noting, raising=False)
            module.run_rules_apply(runs.common_dir, _helper().hook_input(session[0]), module.Process(session[1][0], 1, "claude", session[1][1]))
        assert seen, "the call opened nothing through the name it was given"
        return sorted(seen - {None})

    for module in (_helper().library(), _helper().guard()):
        assert opened(module, _OTHER) == [still_open["run_id"]]
        assert opened(module, _RUN) == sorted(["the Epic-close log", own["run_id"], still_open["run_id"]])


# ---------------------------------------------------------------------------
# What a real launch writes
# ---------------------------------------------------------------------------


def test_on_what_a_launch_writes(launch_repository, tmp_path):
    helper = _helper()
    from launched_run import _Pinned

    pinned = _Pinned(launch_repository, tmp_path)
    common_dir = Path(os.path.realpath(pinned.repo / ".git"))

    def rules(session: str, process: tuple[int, int]) -> bool:
        return helper.ask("run_rules_apply", common_dir, helper.hook_input(session), process)

    def run_of(session: str, process: tuple[int, int]) -> dict | None:
        return helper.ask("run_of", common_dir, helper.hook_input(session), process)

    assert rules(*_RUN) is False
    seen = pinned.launched(pinned.call())
    run = json.loads(seen.done.stdout)["run"]
    process = (seen.pid, seen.start_time)
    assert run_of(run["session_id"], _OTHER[1]) == run_of(_OTHER[0], process) == run
    assert run_of(*_OTHER) is None
    assert [rules(run["session_id"], _OTHER[1]), rules(_OTHER[0], process), rules(*_OTHER)] == [True, True, False]
    # Its record lost, every session is under the rules until a later launch finds its process ended and closes it.
    (pinned.runs / f"{run['run_id']}.json").write_text(json.dumps({**run, "epic": None}), encoding="utf-8")
    assert [rules(run["session_id"], _OTHER[1]), rules(*_OTHER)] == [True, True]
    later = json.loads(pinned.launched(pinned.call(session_id=_THIRD[0])).done.stdout)
    assert later["closed"] == [{"run_id": run["run_id"], "reason": "record-changed"}]
    assert [rules(run["session_id"], _RUN[1]), rules(*_OTHER), rules(*_THIRD)] == [False, False, True]
    assert run_of(*_THIRD) == later["run"]


# The gate status of the Epic's last story, and whether the rules go on once the call that closes the Epic was made.
_ENDS = {
    "the-epic-closed": ("PASS", False),
    "a-refused-close": ("FAIL", True),
}


@pytest.mark.parametrize("case", list(_ENDS))
def test_epic_close_lifts(case, launch_repository, tmp_path):
    helper = _helper()
    from launched_run import _THIRD
    from test_epic_close import _Closable

    status, apply = _ENDS[case]
    pinned = _Closable(launch_repository, tmp_path)
    common_dir = Path(os.path.realpath(pinned.repo / ".git"))
    seen = pinned.launched(pinned.call())
    run, process = json.loads(seen.done.stdout)["run"], (seen.pid, seen.start_time)

    def rules() -> list[bool]:
        """Whether they apply to the run's session, by its id and by its process, and to a session of no run."""
        sessions = ((run["session_id"], _OTHER[1]), (_CLEARED[0], process), _OTHER)
        return [helper.ask("run_rules_apply", common_dir, helper.hook_input(session), identity) for session, identity in sessions]

    assert rules() == [True, True, False]
    pinned.gate(_THIRD, status)
    [told], done = pinned.tried(pinned.close())
    assert told["ended"] == run["run_id"] and done.returncode == (1 if apply else 0), done.stderr
    assert rules() == [apply, apply, False]
    # What the call says of the rules is so.
    assert ("no longer apply" in told["way_out"]) is not apply
    # A later run of the same session opens the window again, until its own Epic is closed.
    if not apply:
        helper.after_the_close(common_dir)
    pinned.made(pinned.call())
    assert rules()[0] is True
