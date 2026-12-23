#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for what the code host has to say of a move of a protected branch, at a story start of a pinned repository.

Where the segment's launch recorded no remote there is no code host to ask, so no
move of a protected branch can be explained: each one is a RED and an integrity
incident.

- `test_no_remote_any_move_red`: a protected branch that went forward, was
  rewritten, is gone, or is there where there was none.
- `test_no_remote_twin`: with the missing remote taken as an explanation, a
  protected branch that went forward passes, and the check above fails on it. Every
  other move, and the same one with a remote recorded, stays a RED there.

Each story start is a call of a stand-in session through the guard the launch
armed, and each move is made with git, by the helpers of `test_tip_detector.py`. Every
name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import pytest

from launched_run import _SECOND
from test_tip_detector import (
    _APPEARED,
    _FORWARD,
    _GONE,
    _MAIN,
    _NO_REMOTE,
    _REWRITTEN,
    _incident,
    _is_red,
    _kernel,
    _Moved,
    _quiet,
)


def _goes_forward(pinned: _Moved, given: str) -> dict:
    old, new = pinned.forward()
    # A fast-forward, as git itself tells one.
    assert pinned.git("merge-base", old, new) == old
    return _incident(_MAIN, old, new, given, _NO_REMOTE if pinned.remote is None else _FORWARD)


def _is_rewritten(pinned: _Moved, given: str) -> dict:
    return _incident(_MAIN, *pinned.rewrite(), given, _REWRITTEN)


def _is_gone(pinned: _Moved, given: str) -> dict:
    old = pinned.at(_MAIN)
    pinned.git("branch", "-D", "main")
    return _incident(_MAIN, old, None, given, _GONE)


def _is_there(pinned: _Moved, given: str) -> dict:
    pinned.git("branch", "master", "main")
    return _incident("refs/heads/master", None, pinned.at(_MAIN), None, _APPEARED)


_MOVES = {
    "a-protected-branch-goes-forward": _goes_forward,
    "a-protected-branch-is-rewritten": _is_rewritten,
    "a-protected-branch-is-gone": _is_gone,
    "a-protected-branch-is-there-where-there-was-none": _is_there,
}
_FAST_FORWARD = "a-protected-branch-goes-forward"


def _moved(pinned: _Moved, case: str) -> dict:
    """The move `case`, made after a start that finds none; the incident the next start has to find."""
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    return _MOVES[case](pinned, pinned.sha256())


@pytest.mark.parametrize("case", list(_MOVES))
def test_no_remote_any_move_red(case, launch_repository, tmp_path):
    pinned = _Moved(launch_repository, tmp_path)
    assert pinned.entries()[0].get("remote_tracking") == {}
    incident = _moved(pinned, case)
    _is_red(pinned.story_start(story=_SECOND), pinned, incident)


# The reason of the one case that has no remote to ask, and what a twin returns there: that the move is explained.
_NO_REMOTE_EXPLAINS = ('return "it went forward, and the launch of', 'return None and "it went forward, and the launch of')


@pytest.mark.parametrize("remote", [None, "origin"], ids=["no-remote", "a-remote-recorded"])
@pytest.mark.parametrize("case", list(_MOVES))
def test_no_remote_twin(case, remote, launch_repository, tmp_path):
    pinned = _Moved(launch_repository, tmp_path, _kernel(tmp_path, _NO_REMOTE_EXPLAINS), remote=remote)
    incident = _moved(pinned, case)
    seen = pinned.story_start(story=_SECOND)
    if case != _FAST_FORWARD or remote is not None:
        _is_red(seen, pinned, incident)
        return
    # It passes, and what the test above asks for fails.
    _quiet(seen, pinned)
    with pytest.raises(AssertionError):
        _is_red(seen, pinned, incident)
