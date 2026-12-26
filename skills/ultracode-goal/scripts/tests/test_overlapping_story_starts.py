#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for two story starts of one segment that overlap: one of them listed the branches, and a branch moves before it
writes its entry.

- `test_a_start_waits_for_the_one_before_it`: the second start judges after the first wrote its entry, so one move is one
  incident, and an amend of what the second one found is told. Its cases whose id starts with `seeded` run on a kernel
  whose starts hold no lock, and see the move counted twice, or not at all.
- `test_what_the_start_lock_is_taken_on`: the tip record as it stands once the wait is over, and nothing where no start
  could write to it.

Each start is a call of a stand-in session through the guard the launch armed, and the first one is held by a program in
the place of the git the launch recorded. Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import fcntl
import os
import threading
import time
from pathlib import Path

import pytest

from launched_run import _FIRST, _SCRIPTS, _SECOND, _THIRD, _records
from test_resolve_write import launch_base
from test_tip_detector import _EPIC_REF, _MAIN, _REWRITTEN, _git_in_place, _incident, _incidents_of, _is_red, _kernel, _Moved, _quiet

# A git that does as it is asked, but for the first listing of the branches after it was put there: that one ends once the
# file {go} is there.
_HOLDS_A_LISTING = """\
#!/bin/sh
for word in "$@"; do
  if [ "$word" = for-each-ref ] && /bin/mkdir '{held}' 2>/dev/null; then
    '{git}' "$@"
    code=$?
    while [ ! -e '{go}' ]; do /bin/sleep 0.05; done
    exit $code
  fi
done
exec '{git}' "$@"
"""
_NO_LOCK = ("with launch_steps.start_lock(call.common_dir) if recorded else contextlib.nullcontext():", "with contextlib.nullcontext():")
# How long the second start is given to end beside the one that is held: it does not, unless nothing keeps it waiting.
_A_WHILE = 5


def _overlapping(pinned: _Moved, moves, *, waits: bool) -> None:
    """A start of the first story is held right after it listed the branches; `moves` moves a branch, and a start of the
    second story is made. The first goes on once the second has ended, or, where that one `waits`, has not for a while."""
    held, go = pinned.tmp_path / "sample-held", pinned.tmp_path / "sample-go"
    _git_in_place(pinned, _HOLDS_A_LISTING.replace("{held}", str(held)).replace("{go}", str(go)))
    first, second = (threading.Thread(target=pinned.story_start, kwargs={"story": story}, daemon=True) for story in (_FIRST, _SECOND))
    before = len(pinned.starts())
    first.start()
    until = time.monotonic() + 60
    while not held.exists():
        assert time.monotonic() < until, "the first start listed no branch"
        time.sleep(0.05)
    moves(pinned)
    second.start()
    second.join(_A_WHILE if waits else 25)
    waited = second.is_alive()
    go.touch()
    for start in (first, second):
        start.join(60)
        assert not start.is_alive()
    assert waited is waits
    order = [_FIRST, _SECOND] if waits else [_SECOND, _FIRST]
    assert [entry["story"] for entry in pinned.starts()[before:]] == order


@pytest.mark.parametrize("kernel", ["as-it-is", "seeded-with-no-lock"])
@pytest.mark.parametrize("case", ["a-rewrite-between-the-two", "an-amend-of-what-the-second-one-found"])
def test_a_start_waits_for_the_one_before_it(case, kernel, launch_repository, tmp_path):
    waits = kernel == "as-it-is"
    pinned = _Moved(launch_repository, tmp_path, _SCRIPTS if waits else _kernel(tmp_path, _NO_LOCK))
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    if case == "a-rewrite-between-the-two":
        moved = []
        _overlapping(pinned, lambda pinned: moved.append(pinned.rewrite()), waits=waits)
        [incident] = [_incident(_MAIN, *moves, pinned.sha256(-2), _REWRITTEN) for moves in moved]
        seen = pinned.story_start(story=_THIRD)
        if waits:
            _is_red(seen, pinned, incident)
        assert len(_incidents_of(pinned)) == (1 if waits else 2)
        return
    _overlapping(pinned, lambda pinned: pinned.commit("Sample work of a story"), waits=waits)
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    pinned.git("commit", "-q", "--amend", "--allow-empty", "-m", "Sample work, written again")
    seen = pinned.story_start(story=_THIRD)
    if waits:
        _is_red(seen, pinned, _incident(_EPIC_REF, old, pinned.at(_EPIC_REF), given, _REWRITTEN))
    else:
        _quiet(seen, pinned)


def _is_held(path: Path) -> bool:
    """Whether somebody holds the lock on the file at `path`."""
    with open(path, "rb+") as record:
        try:
            fcntl.flock(record, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
    return False


@pytest.mark.parametrize("case", ["as-it-stands", "written-anew-meanwhile", "gone", "a-pipe", "closed-to-writes"])
def test_what_the_start_lock_is_taken_on(case, launch_repository, tmp_path, monkeypatch):
    if case == "closed-to-writes" and os.geteuid() == 0:
        pytest.skip("the superuser writes it all the same")
    pinned = _Moved(launch_repository, tmp_path)
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", launch_base(pinned))
    _records()
    from lib import launch_steps, record_io

    record, text = pinned.tip_file, pinned.tip_file.read_text(encoding="utf-8")
    held, done = threading.Event(), threading.Event()

    def start() -> None:
        with launch_steps.start_lock(pinned.repo / ".git"):
            held.set()
            done.wait(60)

    start_of_another = threading.Thread(target=start, daemon=True)
    if case in ("as-it-stands", "written-anew-meanwhile"):
        with record_io.held_lock(record, create=False):
            start_of_another.start()
            assert not held.wait(1)
            if case == "written-anew-meanwhile":
                record.unlink()
                record.write_text(text, encoding="utf-8")
        assert held.wait(60) and _is_held(record)
        done.set()
        start_of_another.join(60)
        assert not start_of_another.is_alive() and not _is_held(record)
        return
    record.unlink() if case != "closed-to-writes" else record.chmod(0o400)
    if case == "a-pipe":
        os.mkfifo(record)
    beside = sorted(record.parent.iterdir())
    # Such a start writes no entry: nothing keeps it waiting, and it makes no file.
    start_of_another.start()
    assert held.wait(60) and sorted(record.parent.iterdir()) == beside
    done.set()
    start_of_another.join(60)
    assert not start_of_another.is_alive()
