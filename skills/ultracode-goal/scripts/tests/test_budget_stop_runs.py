#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the run the Stop hook books a turn in, where the records of the runs or of the segment leave it open.

`test_budget_stop.py` holds the sessions an open run counts and the ones it
does not. Here the hook, started by the very command a segment launch armed,
meets a record that is lost, and a run another session's launch closed.

- `test_a_lost_run_record_is_said`: an open run of this session whose record is
  damaged, or whose folder cannot be listed, counts no turn and says so on
  stderr; a session no launch names says nothing.
- `test_a_clear_after_a_resume_books_nothing`: the run's session counts after a
  resume, and after a `/clear` in the process that resumed it no longer.
- `test_a_run_another_launch_closed`: an end whose reason is `session-gone` is
  none for the session the run record names by its id, which was resumed in
  another process; every other end is one, the run's own after it too.

Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from test_budget_stop import (
    _AT,
    _OTHER_SESSION,
    _RUN_SESSION,
    _STORY,
    _booked,
    _state_folder,
    launched,  # noqa: F401  (a fixture)
    processes,  # noqa: F401  (a fixture)
)

_ONE_TURN = {f".budget-{_STORY}.json": 1}


def _armed(launched, tmp_path: Path):  # noqa: F811
    """A launched repository whose recorded artifacts folder, `impl`, points at a story."""
    impl = _state_folder(tmp_path / "impl")
    repository = launched({"implementation_artifacts": str(impl), "max_turns_per_story": 25})
    repository.impl = impl
    return repository


@pytest.mark.parametrize("lost", ["a-damaged-record", "a-folder-that-cannot-be-listed"])
def test_a_lost_run_record_is_said(lost, launched, processes, tmp_path):  # noqa: F811
    if lost == "a-folder-that-cannot-be-listed" and os.geteuid() == 0:
        pytest.skip("root lists a folder that refuses it")
    repository, (own, other) = _armed(launched, tmp_path), processes
    run = repository.runs.launch(_AT[0], session=_RUN_SESSION, process=own)
    records = repository.runs.record_file(run).parent
    if lost == "a-damaged-record":
        repository.runs.rewrite(run, "{")
    else:
        records.chmod(0o300)
    try:
        # By the session's id, by its process, and for a session neither names.
        stops = [(_RUN_SESSION, other[0]), (_OTHER_SESSION, own[0]), (_OTHER_SESSION, other[0])]
        seen = [repository.stop_of(*stop) for stop in stops]
    finally:
        records.chmod(0o700)
    assert [(done.returncode, done.stdout) for done in seen] == [(0, b"")] * 3 and _booked(repository.impl) == {}
    said = [done.stderr.decode("utf-8") for done in seen]
    assert all(run["run_id"] in line and "is lost" in line and "this turn is not counted" in line for line in said[:2])
    assert said[2] == "" and "Traceback" not in "".join(said)
    # The control: the same Stop books its turn once the record reads.
    repository.runs.rewrite(run, run)
    assert repository.stop_of(_RUN_SESSION, other[0]).stderr == b"" and _booked(repository.impl) == _ONE_TURN


def test_a_clear_after_a_resume_books_nothing(launched, processes, tmp_path):  # noqa: F811
    repository, (own, other) = _armed(launched, tmp_path), processes
    repository.runs.launch(_AT[0], session=_RUN_SESSION, process=own)
    for session in (_RUN_SESSION, "cleared-sample-session"):  # each in the process that resumed the first
        done = repository.stop_of(session, other[0])
        assert (done.returncode, done.stdout, done.stderr) == (0, b"", b"")
        assert _booked(repository.impl) == _ONE_TURN


# Each case: the reasons of the ends the chain holds of the run, None for the run's own, whose session stops and in which
# process, and the turns booked. The run's process is gone in every case.
_ENDS = {
    "resumed-and-no-other-launch": ([], _RUN_SESSION, "other", 1),
    "resumed-and-closed-by-another-launch": (["session-gone"], _RUN_SESSION, "other", 1),
    "resumed-and-ended-after-that": (["session-gone", None], _RUN_SESSION, "other", 0),
    "resumed-and-ended-with-no-other-launch": ([None], _RUN_SESSION, "other", 0),
    "closed-for-its-lost-record": (["record-lost"], _RUN_SESSION, "other", 0),
    "another-session-after-that-close": (["session-gone"], _OTHER_SESSION, "other", 0),
    "another-id-in-the-process-of-a-closed-run": (["session-gone"], _OTHER_SESSION, "own", 0),
}


@pytest.mark.parametrize("case", list(_ENDS))
def test_a_run_another_launch_closed(case, launched, processes, tmp_path):  # noqa: F811
    repository, (own, other) = _armed(launched, tmp_path), processes
    reasons, session, process, turns = _ENDS[case]
    run = repository.runs.launch(_AT[0], session=_RUN_SESSION, process=own)
    for reason in reasons:
        repository.runs.end(run, reason)
    done = repository.stop_of(session, {"own": own, "other": other}[process][0])
    assert (done.returncode, done.stdout, done.stderr) == (0, b"", b"")
    assert _booked(repository.impl) == (_ONE_TURN if turns else {})
