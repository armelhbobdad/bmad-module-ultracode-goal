#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for whose run a session is, and whether the run rules apply to it, where a record of the runs gives no answer.

`run_of` and `run_rules_apply`, in `lib/ucg_records.py` and in the guard's copy
of it, answer the closed way on every Python: what cannot be read is a lost
record, so the rules apply.

- `test_a_folder_of_records_that_cannot_be_listed`: the run records' folder
  refuses to be listed, with or without letting its files be read, or is no
  folder: the session belongs to no run, and the rules apply to every session;
  listing every run record is an error. A folder that is not there holds no
  record, which is none.
- `test_permissions_that_refuse_the_read`: a run record and a chain this account
  may not read are a lost record and a chain that cannot be read.
- `test_an_agent_after_the_end_and_beside_a_lost_record`: an agent's call, which
  carries its session's id, stays under the rules once the run ended, and falls
  under them while another run's record is lost.
- `test_session_ids_that_begin_alike`: an id that another one starts with, or
  that differs in the case of a letter, names another session.
- `test_a_session_of_a_closed_run_with_no_process`: a session whose process
  cannot be told, and whose id names a run whose Epic is closed, may still be
  the one another open run names by its process.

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
_HOOK_INPUTS = _TESTS.parents[1] / "assets" / "seeded" / "hook-inputs"
_LAUNCHED, _LATER, _LAST = (f"2026-01-0{day}T00:00:00Z" for day in (2, 3, 4))
_RUN = ("sample-session", (4242, 7001))
_OTHER = ("another-sample-session", (5151, 9001))
_THIRD = ("third-sample-session", (5252, 9002))

_not_root = pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="root reads whatever a mode refuses")


def _helper():
    if str(_TESTS) not in sys.path:
        sys.path.insert(0, str(_TESTS))
    import run_history

    return run_history


def _runs(tmp_path: Path, monkeypatch):
    """A repository with no run yet, its state root under `tmp_path`."""
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "sample-state"))
    return _helper().Runs(tmp_path)


@pytest.mark.parametrize(
    "folder",
    [
        pytest.param("no-access", marks=_not_root),
        pytest.param("files-read-and-no-listing", marks=_not_root),
        "a-file-in-its-place",
        "absent",
    ],
)
def test_a_folder_of_records_that_cannot_be_listed(folder, tmp_path, monkeypatch):
    runs = _runs(tmp_path, monkeypatch)
    run = runs.launch(_LAUNCHED)
    runs.end(run)
    runs.close("61", _LATER)
    records, library = runs.record_file(run).parent, _helper().library()
    sessions = [_RUN, _OTHER, (_OTHER[0], None), (None, None)]
    assert [runs.run_of(*session) for session in sessions] == [run["run_id"], None, None, None]
    assert [runs.rules(*session) for session in sessions] == [False] * 4
    if folder in ("a-file-in-its-place", "absent"):
        records.rename(tmp_path / "sample-records")
        if folder == "a-file-in-its-place":
            records.write_text("sample\n", encoding="utf-8")
    else:
        records.chmod(0o000 if folder == "no-access" else 0o300)
    try:
        assert [runs.run_of(*session) for session in sessions] == [None] * 4
        assert [runs.rules(*session) for session in sessions] == [folder != "absent"] * 4
        if folder == "absent":
            assert library.run_records(runs.common_dir) == []
        else:
            with pytest.raises(OSError):
                library.run_records(runs.common_dir)
    finally:
        if records.is_dir():
            records.chmod(0o700)


@_not_root
@pytest.mark.parametrize("record", ["a-run-record", "the-chain"])
def test_permissions_that_refuse_the_read(record, tmp_path, monkeypatch):
    runs = _runs(tmp_path, monkeypatch)
    run = runs.launch(_LAUNCHED)
    sessions = [_RUN, _OTHER, _THIRD]
    assert [runs.rules(*session) for session in sessions] == [True, False, False]
    refused = runs.record_file(run) if record == "a-run-record" else runs.chain_file
    refused.chmod(0o000)
    try:
        assert [runs.rules(*session) for session in sessions] == [True] * 3
        # A record nobody may read names nobody; a chain nobody may read leaves the records that do.
        assert runs.run_of(*_RUN) == (None if record == "a-run-record" else run["run_id"])
    finally:
        refused.chmod(0o600)


@pytest.mark.parametrize("agent", ["02-subagent-subagentstart.json", "06-workflow-subagentstart.json"])
def test_an_agent_after_the_end_and_beside_a_lost_record(agent, tmp_path, monkeypatch):
    captured = json.loads((_HOOK_INPUTS / "stop-input-interactive" / agent).read_text(encoding="utf-8"))
    assert captured["agent_id"]
    runs, ask = _runs(tmp_path, monkeypatch), _helper().ask
    event = {**captured, "hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "true"}}

    def rules(**changed) -> bool:
        return ask("run_rules_apply", runs.common_dir, {**event, **changed}, _OTHER[1])

    run = runs.launch(_LAUNCHED, session=captured["session_id"])
    runs.end(run)
    assert (rules(), rules(session_id=_OTHER[0])) == (True, False)
    runs.close("61", _LATER)
    assert rules() is False
    lost = runs.launch(_LAST, session=_THIRD[0], process=_THIRD[1], epic="62", record=False)
    assert (rules(), rules(session_id=_OTHER[0])) == (True, True)
    assert ask("run_of", runs.common_dir, event, _OTHER[1]) == run
    runs.end(lost, "record-lost")
    assert rules() is False


@pytest.mark.parametrize("alike", ["sample-session-two", "sample-sessio", "Sample-session", "sample-session "])
def test_session_ids_that_begin_alike(alike, tmp_path, monkeypatch):
    runs = _runs(tmp_path, monkeypatch)
    run = runs.launch(_LAUNCHED)
    assert (runs.run_of(_RUN[0], _OTHER[1]), runs.rules(_RUN[0], _OTHER[1])) == (run["run_id"], True)
    assert (runs.run_of(alike, _OTHER[1]), runs.rules(alike, _OTHER[1])) == (None, False)
    second = runs.launch(_LATER, session=alike, process=_THIRD[1], epic="62")
    assert [runs.run_of(session, _OTHER[1]) for session in (_RUN[0], alike)] == [run["run_id"], second["run_id"]]


def test_a_session_of_a_closed_run_with_no_process(tmp_path, monkeypatch):
    runs = _runs(tmp_path, monkeypatch)
    closed = runs.launch(_LAUNCHED)
    runs.close("61", _LATER)
    still_open = runs.launch(_LATER, session=_THIRD[0], process=_THIRD[1], epic="62")
    # By its id it is the closed run's own, and with a process told that settles it.
    assert (runs.run_of(_RUN[0], None), runs.rules(*_RUN)) == (closed["run_id"], False)
    # With none it may be the process the open run names, until that run ends.
    assert runs.rules(_RUN[0], None) is True
    runs.end(still_open)
    assert runs.rules(_RUN[0], None) is False
