#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for a run whose session was quit and resumed in a new process, beside another session's launch.

That launch finds the process the run record names gone, and closes the run as
it closes every such run, with the reason `session-gone`. The session has the id
the record holds: it can still end that run, and starts its stories once it has
launched again.

- `test_resumed_run_keeps_its_outcomes`: the session leaves the outcome of every
  story, at the next story's start and at `--end`, with the other launch as
  without it. What the other launch wrote carries its reason, and a story start
  of the run it closed stops and records nothing.
- `test_a_closed_run_is_ended_by_its_own_session`: `--end` ends the run the other
  launch closed, with the outcome of its last story.
- `test_previous_story_after_a_close_by_another_launch`: a closing entry that
  carries a reason says nothing of the outcome the next start has to record.
- `test_one_name_of_the_reason`: the library's name of the reason is the
  vocabulary's.

Each call is made as `launched_run.py` says. Every name, key and value is
invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import pytest
from launched_run import (
    _Driven,
    _FIRST,
    _OTHER_SESSION,
    _SECOND,
    _git_helper,
    _is_the_outcome,
    _records,
)

# Where the run stands when its session is quit, and where the other session launches its own run.
_RESTARTS = {
    "before-any-story": ([], None),
    "in-a-story": ([_FIRST], None),
    "in-a-story-the-other-run-in-a-worktree": ([_FIRST], "sample-worktree"),
}


@pytest.mark.parametrize("other", ["no-other-launch", "another-launch"])
@pytest.mark.parametrize("case", list(_RESTARTS))
def test_resumed_run_keeps_its_outcomes(case, other, launch_repository, tmp_path):
    pinned = _Driven(launch_repository, tmp_path)
    started, worktree = _RESTARTS[case]
    run = pinned.made(pinned.call(), *map(pinned.start_of, started))[0]["run"]
    if other == "another-launch":
        if worktree is None:
            launch = pinned.call(session_id=_OTHER_SESSION)
        else:
            folder = tmp_path / worktree
            _git_helper().git(pinned.repo, "worktree", "add", "-q", "--detach", str(folder), "main")
            launch = pinned.call(pinned.of_epic("62", "--base", "main"), folder, session_id=_OTHER_SESSION)
        [printed] = pinned.made(launch)
        assert printed["closed"] == [{"run_id": run["run_id"], "reason": "session-gone"}]
    written = pinned.closings()
    # What the launch wrote of the run carries the launch's own reason.
    closed = [_FIRST] * (other == "another-launch" and bool(started))
    assert [(entry["reason"], entry["story_outcome"]["story"]) for entry in written] == [("session-gone", story) for story in closed]

    # The session resumed: its id, in another process. It starts the stories left and ends its run.
    left, going_on = [story for story in (_FIRST, _SECOND) if story not in started], run["run_id"]
    if other == "another-launch":
        entries = pinned.created()
        stopped = pinned.launched(pinned.start_of(left[0])).done
        assert f"the run {going_on} of this session was closed by a later launch" in stopped.stderr and pinned.created() == entries
        [printed] = pinned.made(pinned.call())
        going_on = printed["run"]["run_id"]
    *_, told = pinned.made(*map(pinned.start_of, left), pinned.end())
    starts = [entry for entry in pinned.created() if entry["entry"] == "story-start"]
    runs = [run["run_id"] if story in started else going_on for story in (_FIRST, _SECOND)]
    assert [(entry["run_id"], entry["story"]) for entry in starts] == list(zip(runs, (_FIRST, _SECOND)))
    assert starts[0]["story_outcome"] is None
    # The first story's outcome is the launch's to record where that launch closed its run.
    _is_the_outcome(written[0]["story_outcome"] if closed else starts[1]["story_outcome"], _FIRST, "reloop")
    assert (starts[1]["story_outcome"] is None) is bool(closed)
    assert told["ended"] == going_on
    _is_the_outcome(told["story_outcome"], _SECOND, "advance")
    [closing] = pinned.closings()[len(written) :]
    assert "reason" not in closing and (closing["run_id"], closing["story_outcome"]) == (going_on, told["story_outcome"])
    ends = [(entry["run_id"], entry.get("reason")) for entry in pinned.chain() if entry["entry"] == "run-end"]
    assert [end for end in ends if end[0] in (run["run_id"], going_on)] == [(run["run_id"], "session-gone")] * (other == "another-launch") + [(going_on, None)]
    # It is ended now: the same call made again ends nothing.
    before = pinned.chain()
    [again] = pinned.made(pinned.end())
    assert again["ended"] is None and pinned.chain() == before


def test_a_closed_run_is_ended_by_its_own_session(launch_repository, tmp_path):
    pinned = _Driven(launch_repository, tmp_path)
    run = pinned.made(pinned.call(), pinned.start_of(_SECOND))[0]["run"]
    [printed] = pinned.made(pinned.call(session_id=_OTHER_SESSION))
    assert printed["closed"] == [{"run_id": run["run_id"], "reason": "session-gone"}]
    [told] = pinned.made(pinned.end())
    assert told["ended"] == run["run_id"]
    _is_the_outcome(told["story_outcome"], _SECOND, "advance")
    ends = [(entry["run_id"], entry.get("reason")) for entry in pinned.chain() if entry["entry"] == "run-end"]
    assert ends == [(run["run_id"], "session-gone"), (run["run_id"], None)]


@pytest.mark.parametrize("reason", [None, "session-gone", "record-lost"])
def test_previous_story_after_a_close_by_another_launch(reason):
    given = {} if reason is None else {"reason": reason}
    closing = {"entry": "closing", "story_outcome": {"story": _FIRST, "outcome": "advance", "reasons": ["sample"]}, **given}
    entries = [{"entry": "story-start", "story": _FIRST}, closing]
    assert _records().previous_story(entries, _SECOND) == (None if reason is None else _FIRST)


def test_one_name_of_the_reason():
    library = _records()
    from lib import vocab

    assert library.SESSION_GONE == vocab.RUN_END_REASONS[0]
