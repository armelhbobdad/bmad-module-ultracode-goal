#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for a damaged pin: a pin the pin library reads as broken.

While it does, every story start fails with a RED of its own, a per-story gate
answers NOT_EVALUATED (`test_gate_eval.py`), the close of an Epic is refused, and
no segment launch writes another pin over the pair but the one a broken-state
ruling waits for, or the one that completes a pin a launch or a pin break stopped
while writing.

- `test_red_every_story_start`: the first, a second and a third start on the same
  damage, a start of another story and a call that starts none, for each damage;
  `test_red_twin`: with the test of the state removed, the start passes.
  `test_red_names_ruling`: the way out the reason names, taken;
  `test_the_files_put_back_clear_it`, `test_a_ruling_that_waits_leaves_the_launch`,
  `test_a_step_log_that_does_not_read` and
  `test_a_list_of_consumed_hashes_that_does_not_read`: the ways out of the other
  states.
- `test_the_reason_stands_ahead_of_the_branch`,
  `test_a_start_that_cannot_be_recorded_prints_its_reasons`,
  `test_a_pin_a_newer_release_wrote_has_one_reason`,
  `test_a_pin_that_cannot_be_looked_for_is_not_armed`,
  `test_a_state_this_check_alone_cannot_read_has_its_own_reason` and
  `test_a_start_records_the_last_storys_own_verdict`: the rest of a start.
- `test_epic_close_refused`: the run ends, the Epic stays open and its log stays
  byte for byte as it was; `test_epic_close_twin`: with the test of the state
  removed, the record is appended; `test_epic_close_names_ruling`: the way out,
  taken, and the close after it. `test_an_epic_closed_before_stays_closed` and
  `test_epic_close_refused_on_a_pin_a_newer_release_wrote`: the edges;
  `test_epic_close_refused_where_the_state_cannot_be_read`: each read error.
- `test_only_ruling_clears`: a pin-break ruling and a boundary declaration, each
  with its launch, which is refused and writes nothing, and then the ruling;
  `test_close_does_not_clear`: a close in the step log that names the RED.
- `test_the_next_launch_completes_a_pin_break_that_stopped` and
  `test_the_next_launch_completes_a_launch_that_stopped`: after each write;
  `test_a_later_stop_leaves_the_pin_break_to_complete`: two stops in a row;
  `test_what_no_stop_leaves_needs_the_ruling`: each state a step away from the
  one such a stop leaves; `test_a_stopped_pin_break_whose_ruling_is_gone`.
- `test_a_re_arm_names_the_launch_that_completes_the_pin` and
  `test_a_re_arm_names_the_launch_that_takes_changed_inputs`: the next step
  `rearm.py` names where the launch needs no ruling, or holds the entry it needs;
  `test_a_re_arm_names_the_one_entry_that_lets_a_launch_over_the_pin`: elsewhere.
- `test_a_pin_copy_nested_past_what_a_reader_takes`: the way out from there;
  `test_a_changed_input_beside_it_names_no_re_pin`: the reason on the inputs.
- `test_each_place_names_the_same_ways_out` and
  `test_each_close_names_the_same_ways_out`: the story start, the gate and the
  close say the same; `test_the_words_with_no_file_told`;
  `test_a_gate_started_in_a_folder_that_is_gone`: the gate gives no verdict.

Each launch, story start and close goes through the helpers of
`launched_run.py`, `test_pin_check.py` and `test_epic_close.py`. What this check
adds to the kernel is read inside the tests alone. Every name, key and value is
invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import copy
import json
import os
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

from launched_run import (
    _FIRST,
    _KERNEL_FLAGS,
    _LATER,
    _OTHER_SESSION,
    _SCRIPTS,
    _SECOND,
    _THIRD,
    _Driven,
    _append,
    _changed_files,
    _copy_of_scripts,
    _entry_of_the_end,
    _git_helper,
    _records,
)
from test_assert_armed_kernel_form import _eight_x_settings, _with_hook_env
from test_broken_state import (
    _COPY,
    _HISTORY,
    _WAY_OUT,
    _common,
    _edit_pin,
    _elsewhere,
    _is_a_pipe,
    _launched,
    _launched_by_hand,
    _names_the_step,
    _opts_in,
    _places,
    _preflight_words,
    _rearm_refuses,
    _ruled,
    _state,
    pin,  # noqa: F401  (a fixture)
)
from test_epic_close import _CLOSE_KEYS, _Closable, _close_told
from test_pin_break import _broken, _change_a_pinned_input, _digest, _histories, _recorded, _segment_file
from test_pin_check import (
    _ESCALATE_FIRST,
    _LIMIT,
    _NESTED,
    _NO_PIN_READ,
    _RE_PIN,
    _SETTINGS,
    _add,
    _declare,
    _passes,
    _put_back,
    _start,
    _swap,
    _twin,
    _with_opt_in,
)
from test_rearm import _break, _leave_no_start_path, _without_run_values
from test_resolve_write import _by_hand, _declaration, _entries, _launches, _log, _write

# The kind of the RED, its check among those of the manifest, and an id of that kind.
_KIND = "damaged-pin"
_CHECK = "damaged_pin"
_RED_ID = f"{_KIND}:_bmad-output/implementation-artifacts/{_FIRST}.md:0123456789ab"
_STEP = "the broken-state ruling in `/ucg-resolve`"
_MOVED = "A moved or a copied repository folder reads as a damaged pin"
_DUE = "the segment launch that is due writes a new pin"
_DUE_WORDS = f"run preflight_check.py with the run's own options: {_DUE}"
# A time the operator's line holds, which is that of the call.
_TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")

# What the launch says of an entry that waits and lets it write over no broken pin.
_WAITS_TOO = "no pin-break ruling and no boundary declaration lets a launch write over a broken pin, and each one the step log holds waits for that launch too"

# The line of preflight_check.py that fails the check, and what a twin holds in its place.
_THE_TEST = ('"ok": state != pin_common.BROKEN', '"ok": True')
# The same of the close of an Epic, in run_launch.py.
_THE_CLOSES_TEST = ('attempt("the state of the pin cannot be read", _damaged_pin)', '""')


# ---------------------------------------------------------------------------
# The damages, and what a start says of one
# ---------------------------------------------------------------------------


def _edited_alone(pinned) -> None:
    """The entry the launch wrote, with another reason in the state root's copy of the pin history alone."""
    _swap(_histories(pinned)[1], '"reason":"first-launch"', '"reason":"boundary-re-pin"')


def _emptied(*places: int):
    """The damage that leaves the pin-history copies `places` with no entry, 0 for the common dir's, 1 for the state root's."""
    return lambda pinned: [_histories(pinned)[place].write_bytes(b"") for place in places]


def _three_entries(pinned) -> None:
    """A later segment and a pin break of it, so that each pin-history copy holds three entries."""
    _second_launch(pinned)
    _broken(pinned)
    assert [path.read_bytes().count(b"\n") for path in _histories(pinned)] == [3, 3]


def _cut_short(place: int, left: int):
    """The damage that leaves the pin-history copy `place` with the first `left` of its three entries."""

    def damage(pinned) -> None:
        _three_entries(pinned)
        path = _histories(pinned)[place]
        path.write_bytes(b"".join(path.read_bytes().splitlines(keepends=True)[:left]))

    return damage


def _opt_in_edited_alone(pinned) -> None:
    _with_opt_in(pinned)
    _swap(_histories(pinned)[1], "sample-one", "sample-two")


# Words of the fault of a pin-history copy that lost every entry a completed launch wrote there.
_EMPTY = "it holds no entry, though the launch of the segment"
# Each damage: what is done, the files at fault with words of each fault, and whether the pin check fails beside it.
_DAMAGES = {
    "the-state-roots-history-copy-gone": (lambda p: _histories(p)[1].unlink(), {_HISTORY: "it is absent"}, False),
    "the-common-dirs-history-copy-gone": (lambda p: _histories(p)[0].unlink(), {_COPY: "it is absent"}, False),
    "a-pipe-at-a-history-copy": (lambda p: _is_a_pipe(_histories(p)[1]), {_HISTORY: "it cannot be read: it is no regular file"}, False),
    "an-entry-edited-in-one-history-copy": (_edited_alone, dict.fromkeys((_COPY, _HISTORY), "it differs from the other copy"), False),
    "a-history-copy-gone-beside-an-opt-in-record": (
        lambda p: (_with_opt_in(p), _histories(p)[1].unlink()),
        {_HISTORY: "it is absent"},
        True,
    ),
    "an-entry-edited-beside-an-opt-in-record": (
        lambda p: (_with_opt_in(p), _edited_alone(p)),
        dict.fromkeys((_COPY, _HISTORY), "it differs from the other copy"),
        False,
    ),
    "an-opt-in-entry-edited-in-one-history-copy": (
        _opt_in_edited_alone,
        dict.fromkeys((_COPY, _HISTORY), "it differs from the other copy"),
        True,
    ),
    "a-pin-copy-that-does-not-read": (
        lambda p: _places(p)["pin-copy-1"].write_text("{a damaged sample\n", encoding="utf-8"),
        {"pin-copy-1": "it cannot be read: it holds no pin UCG reads"},
        True,
    ),
    "the-state-roots-history-copy-emptied": (_emptied(1), {_HISTORY: _EMPTY}, False),
    "the-common-dirs-history-copy-emptied": (_emptied(0), {_COPY: _EMPTY}, False),
    "both-history-copies-emptied": (_emptied(0, 1), dict.fromkeys((_COPY, _HISTORY), _EMPTY), True),
    "a-history-copy-cut-short-by-two-entries": (_cut_short(1, 1), dict.fromkeys((_COPY, _HISTORY), "it differs from the other copy"), False),
}
_ELSEWHERE = {"a-moved-folder": "moved", "a-copied-folder": "copied"}


def _damaged(pinned, case: str) -> tuple[object, dict[str, str]]:
    """`pinned` with the damage `case`, or in the other folder it names; and the files at fault with words of each fault."""
    if case in _ELSEWHERE:
        was = str(pinned.repo / ".git")
        return _elsewhere(pinned, _ELSEWHERE[case]), {"pin-copy-1": f"it serves the git common dir {was}, not this repository's"}
    damage, files, _also = _DAMAGES[case]
    damage(pinned)
    return pinned, files


def _reasons(seen) -> list[str]:
    """The reasons of the start `seen`, which one that could not be recorded prints on stderr after the line that says so."""
    if seen.out is not None:
        return seen.out["reasons"]
    first, *rest = seen.err.splitlines()
    assert "could not record the story start" in first, seen.err
    return rest


def _told(seen) -> list[str]:
    """The reasons of the damaged-pin check among those of the start `seen`."""
    return [reason for reason in _reasons(seen) if reason.startswith(f"{_KIND}: ")]


def _the_one(reasons: list[str]) -> str:
    """The one reason of `reasons`, which must hold one."""
    assert len(reasons) == 1, reasons
    return reasons[0]


def _checked(seen) -> dict:
    """What the damaged-pin check read."""
    assert _CHECK in seen.out["checks"], "the manifest holds no check of a damaged pin"
    return seen.out["checks"][_CHECK]


def _names_the_files(pinned, files: dict[str, str], check: dict, said: str) -> None:
    """The check that the fields `check` and the reason `said` name each file of `files`, with its fault, and no other."""
    paths = _places(pinned)
    assert [(item["witness"], item["path"]) for item in check["faults"]] == [(kind, str(paths[kind])) for kind in files]
    for item in check["faults"]:
        assert set(item) == {"witness", "path", "fault"} and files[item["witness"]] in item["fault"], item
        assert f"{item['witness']}, {item['path']}: {item['fault']}" in said, said


# ---------------------------------------------------------------------------
# The RED at a story start
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("case", [*_DAMAGES, *_ELSEWHERE])
def test_red_every_story_start(case, pin):  # noqa: F811
    pinned, files = _damaged(pin(), case)
    assert _state(pinned) == ("broken", [])
    said = []
    # The same start three times, one of another story, and a call that starts none.
    for more, story in (((), _FIRST), ((), _FIRST), ((), _FIRST), ((), _SECOND), (("--no-start",), _FIRST)):
        seen = _start(pinned, *more, story=story)
        assert seen.code == 1, seen
        reason = _the_one(_told(seen))
        said.append(_TIME.sub("", reason))
        if case in _ELSEWHERE and not more:
            # No segment record is there to start a story under, and the start says why it is not armed all the same.
            assert seen.out is None
            continue
        check = _checked(seen)
        assert (seen.out["armed"], check["kind"], check["asked"], check["state"], check["unread"], check["ok"]) == (False, _KIND, True, "broken", None, False)
        _names_the_files(pinned, files, check, reason)
        if case in _DAMAGES:
            also = _DAMAGES[case][2]
            assert seen.failing == [*(["pin"] if also else []), _CHECK], seen.out["reasons"]
            # Right after the reasons of the pin check, where that one fails beside it.
            kinds = [words.partition(": ")[0] for words in seen.out["reasons"]]
            assert kinds == [*(["pin-mismatch"] * (len(kinds) - 1)), _KIND] and (len(kinds) > 1) is also, kinds
    assert set(said) == {said[0]}
    if case in _DAMAGES:
        starts = [entry for entry in pinned.created() if entry["entry"] == "story-start"]
        assert [entry["story"] for entry in starts] == [_FIRST, _FIRST, _FIRST, _SECOND]
        assert all({"check": _CHECK, "inputs": check} in entry["reds"] for entry in starts)


def test_red_twin(pin, tmp_path):  # noqa: F811
    pinned = pin()
    _passes(_start(pinned))
    _DAMAGES["the-state-roots-history-copy-gone"][0](pinned)
    scripts = _twin(tmp_path, _THE_TEST)
    seen = _start(pinned, scripts=scripts)
    _passes(seen)
    assert _checked(seen)["state"] == "broken"
    # The copy with nothing changed raises the RED on the same state.
    unchanged = _start(pinned, scripts=_twin(tmp_path))
    assert (unchanged.code, unchanged.failing, len(_told(unchanged))) == (1, [_CHECK], 1), unchanged.out["reasons"]


@pytest.mark.parametrize("case", ["the-state-roots-history-copy-gone", "an-entry-edited-in-one-history-copy", *_ELSEWHERE])
def test_red_names_ruling(case, pin):  # noqa: F811
    pinned, files = _damaged(pin(), case)
    said = _the_one(_told(_start(pinned, "--no-start")))
    assert all(str(_places(pinned)[kind]) in said for kind in files), said
    # One ruling, the new segment its launch opens, and that a folder that moved or was copied reads so too.
    assert said.count(_STEP) == 1 and f"{_WAY_OUT}, opening a new segment" in said, said
    assert "then run preflight_check.py with the run's own options" in said, said
    assert _MOVED in said and said.endswith(f". {_ESCALATE_FIRST}"), said
    # No re-pin writes over a broken pin, and nothing is there to put back where the folder is another.
    assert "pin break" not in said and "boundary declaration" not in said and _DUE not in said, said
    put_back = {"the-state-roots-history-copy-gone": "put the file back as it was", "an-entry-edited-in-one-history-copy": "put the files back as they were"}
    if case in put_back:
        assert f"{put_back[case]}, outside the session, or make " in said, said
    else:
        assert "back as" not in said, said
    earlier = pinned.segment
    _ruled(pinned, _COPY)
    launch = _launched(pinned)
    assert launch["reason"] in ("first-launch", "boundary-re-pin") and (case in _ELSEWHERE or launch["segment"] != earlier)
    _passes(_start(pinned, story=_SECOND))


@pytest.mark.parametrize("case", ["the-state-roots-history-copy-gone", "an-entry-edited-in-one-history-copy"])
def test_the_files_put_back_clear_it(case, pin):  # noqa: F811
    pinned = pin()
    undo = _put_back(_histories(pinned)[1], lambda path: _DAMAGES[case][0](pinned))
    assert len(_told(_start(pinned))) == 1
    undo()
    _passes(_start(pinned))


@pytest.mark.parametrize("case", ["the-state-roots-history-copy-gone", "a-copied-folder"])
def test_a_ruling_that_waits_leaves_the_launch(case, pin):  # noqa: F811
    pinned, _files = _damaged(pin(), case)
    _ruled(pinned, _COPY)
    [said] = _told(_start(pinned, "--no-start"))
    assert f"{_DUE}, since the step log already holds a broken-state ruling no launch has consumed" in said, said
    # No second ruling is asked for: the step refuses one.
    assert _STEP not in said and "back as" not in said, said
    _launched(pinned)
    _passes(_start(pinned))


@pytest.mark.parametrize("case", ["the-state-roots-history-copy-gone", "a-moved-folder"])
def test_a_step_log_that_does_not_read(case, pin):  # noqa: F811
    pinned, _files = _damaged(pin(), case)
    _add(_log(pinned), "{a damaged sample\n{}\n")
    [said] = _told(_start(pinned, "--no-start"))
    assert f"no segment launch writes another pin while a log it reads does not read ({_log(pinned)}" in said and "mend" in said, said
    if case in _ELSEWHERE:
        # Nothing is there to put back: the ruling is the way out once the log reads.
        assert said.count(_STEP) == 1 and "once it reads, make" in said and "back as" not in said, said
    else:
        assert "put the file back as it was" in said and _STEP not in said, said
    _log(pinned).unlink()
    _ruled(pinned, _COPY)
    _launched(pinned)
    _passes(_start(pinned))


@pytest.mark.parametrize("hashes", ["{}", "[7]"], ids=["no-list", "a-hash-that-is-no-text"])
def test_a_list_of_consumed_hashes_that_does_not_read(hashes, pin):  # noqa: F811
    """No launch goes on over a segment record that does not say what a launch consumed, so the reason of a start and the
    one of a gate say that beside the files to put back, and name no ruling, which no launch would read."""
    pinned, _files = _damaged(pin(), "the-state-roots-history-copy-gone")
    _swap(_segment_file(pinned), '"consumed_step_log_entries":[]', f'"consumed_step_log_entries":{hashes}')
    [said] = _told(_start(pinned, "--no-start"))
    closed = f"no segment launch writes another pin while a log it reads does not read ({_segment_file(pinned)}: its launch entry holds no list of hashes"
    assert closed in said and "put the file back as it was" in said and _STEP not in said, said
    [reason] = _gated(pinned)["reasons"]
    assert closed in reason, reason


def test_the_reason_stands_ahead_of_the_branch(pin):  # noqa: F811
    pinned = pin()
    _DAMAGES["the-state-roots-history-copy-gone"][0](pinned)
    _git_helper().git(pinned.repo, "checkout", "-q", "main")
    seen = _start(pinned)
    first, second = seen.out["reasons"]
    assert first.startswith(f"{_KIND}: ") and second.startswith("branch 'main'"), seen.out["reasons"]


@pytest.mark.parametrize("place", [None, 0, 1], ids=["both-whole", "the-common-dirs-copy", "the-state-roots-copy"])
def test_a_history_copy_that_lacks_its_last_entry_alone_is_sound(place, pin):  # noqa: F811
    """What a write cut off between the two copies leaves: the start, the gate and the reading they share all pass it."""
    pinned = pin()
    _cut_short(place or 0, 3 if place is None else 2)(pinned)
    assert _state(pinned) == ("entries", [])
    _passes(_start(pinned))
    assert _gated(pinned)["verdict"] == "advance"


@pytest.mark.parametrize("case", ["the-state-roots-history-copy-emptied", "both-history-copies-emptied", "a-history-copy-cut-short-by-two-entries"])
def test_an_emptied_history_ends_every_call(case, closable):
    """The gate and the close refuse where the start does, and name the files it names."""
    pinned, run = closable()
    files = _DAMAGES[case][1]
    if case.endswith("two-entries"):
        # The run is of the first segment, so the entries the other copy lacks are written into the common dir's by hand.
        for name in ("sample-one", "sample-two"):
            _add(_histories(pinned)[0], json.dumps({"schema": 1, "class": "ruling", "reason": name}) + "\n")
    else:
        _DAMAGES[case][0](pinned)
    assert len(_told(_start(pinned))) == 1
    assert _gated(pinned)["gate_status"] == "NOT_EVALUATED"
    [told], done = pinned.tried(pinned.close())
    [refused] = _close_told(told, done, False)["refused"]
    assert refused.startswith(f"{_KIND}: ") and all(str(_places(pinned)[kind]) in refused for kind in files), refused
    assert told["ended"] == run["run_id"] and pinned.closes() == []


def test_a_first_launch_that_stopped_empties_no_history(launch_repository, tmp_path, monkeypatch):
    """The first launch makes the state root's copy empty before it writes the common dir's first entry. Stopped there, no
    launch has completed, so the pin is as sound to the gate as to the start, and the launch that is due goes on."""
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(launch_repository.state_base))
    scripts = _copy_of_scripts(tmp_path / "sample-stoppable")
    _swap(scripts / "preflight_check.py", _MAIN, _STOPS + _MAIN)
    env = dict(launch_repository.env, SAMPLE_STOPS_AFTER=_WRITES["the-common-dirs-history-entry"])
    done = launch_repository.run(script=scripts / "preflight_check.py", env=env)
    assert (done.returncode, done.stdout) == (75, ""), done.stderr
    _records()
    from lib import pin_common, ucg_records

    common = Path(os.path.realpath(launch_repository.repo / ".git"))
    copies = [ucg_records.record_path(kind, common) for kind in (_COPY, _HISTORY)]
    assert [path.read_bytes().count(b"\n") for path in copies] == [1, 0]
    assert pin_common.last_launch_segment(common) is None and pin_common.opt_in_state(common).state == "entries"
    assert json.loads(launch_repository.run().stdout)["launch"]["reason"] == "first-launch"
    assert [path.read_bytes().count(b"\n") for path in copies] == [2, 2]


@pytest.mark.parametrize(
    "case", ["pin-copy-1-names-a-state-root-with-no-record", "pin-copy-1-alone-names-another-state-root", "no-segment-record-that-reads"]
)
def test_a_start_that_cannot_be_recorded_prints_its_reasons(case, pin):  # noqa: F811
    pinned = pin()
    if case.endswith("with-no-record"):
        pinned = _elsewhere(pinned, "moved")
    elif case.startswith("pin-copy-1"):
        _edit_pin(_places(pinned)["pin-copy-1"], state_root=str(pinned.tmp_path / "sample-other-state-root"))
    else:
        _DAMAGES["the-state-roots-history-copy-gone"][0](pinned)
        _segment_file(pinned).write_text("{a damaged sample\n" + _segment_file(pinned).read_text(encoding="utf-8"), encoding="utf-8")
    held = _start(pinned, "--no-start").out["reasons"]
    seen = _start(pinned)
    assert (seen.code, seen.out) == (1, None)
    first, *rest = seen.err.splitlines()
    assert "could not record the story start" in first and first.endswith("Then make the same call again."), first
    assert [_TIME.sub("", line) for line in rest] == [_TIME.sub("", reason) for reason in held]
    assert len(held) >= 2 and len(_told(seen)) == 1, held
    if case.startswith("pin-copy-1"):
        # The pin check's own reason is among them, naming the file.
        assert any(reason.startswith("pin-mismatch: ") and str(pinned.copies / "pin.json") in reason for reason in rest), rest


@pytest.mark.parametrize("field", ["state_root", "common_dir"])
@pytest.mark.parametrize("letter", ["\0", "\udc80", "\ud800"], ids=["a-nul", "an-escaped-byte", "a-lone-surrogate"])
def test_a_path_no_file_can_have_in_pin_copy_1(field, letter, closable, monkeypatch):
    """Each call reads such a pin copy as one that does not read, and its reason names the file."""
    pinned, _run = closable()
    slots, copy_1 = pinned.slots, _places(pinned)["pin-copy-1"]
    monkeypatch.setattr("stand_in_claude.slots_folder", lambda repo: slots)
    _edit_pin(copy_1, **{field: json.loads(copy_1.read_bytes())[field] + letter})
    named = f"pin-copy-1, {copy_1}: it cannot be read: it holds no pin UCG reads"
    seen = _start(pinned)
    [mismatch], [damaged] = seen.said, _told(seen)
    assert (seen.code, seen.failing) == (1, ["pin", _CHECK]) and named in mismatch and named in damaged, seen.out["reasons"]
    [reason] = _gated(pinned)["reasons"]
    [told], done = pinned.tried(pinned.close())
    [refused] = _close_told(told, done, False)["refused"]
    assert named in reason and named in refused, (reason, refused)


# Each record a newer release wrote, among the four files of the pin.
_NEWER = {
    "pin-copy-2": lambda p: _edit_pin(_places(p)["pin-copy-2"], schema=2),
    "a-line-of-one-history-copy": lambda p: _add(_histories(p)[1], '{"schema":2}\n'),
    "a-line-of-both-history-copies": lambda p: [_add(path, '{"schema":2}\n') for path in _histories(p)],
}


@pytest.mark.parametrize("case", list(_NEWER))
def test_a_pin_a_newer_release_wrote_has_one_reason(case, pin):  # noqa: F811
    pinned = pin()
    _NEWER[case](pinned)
    seen = _start(pinned)
    check = _checked(seen)
    assert (seen.code, check["asked"], check["state"], check["faults"], check["ok"]) == (1, True, None, [], False), check
    folder = pinned.copies if case.endswith("both-history-copies") else pinned.state_root / "pin"
    assert "a newer UCG release wrote" in check["unread"] and str(folder) in check["unread"], check
    # The pin check beside it reads the same files, and its reason says why: no second one repeats it.
    assert _told(seen) == [] and ["a newer UCG release wrote" in reason for reason in seen.out["reasons"]] == [True], seen.out["reasons"]


@pytest.mark.parametrize("case", list(_NO_PIN_READ))
def test_a_pin_that_cannot_be_looked_for_is_not_armed(case, launch_repository, tmp_path):
    arrange, words = _NO_PIN_READ[case]
    project, variables = arrange(launch_repository, tmp_path)
    if not (project / _SETTINGS).is_file():
        _add(project / _SETTINGS, json.dumps(_eight_x_settings()))
    env = dict(_with_hook_env(_without_run_values(launch_repository.env), tmp_path), **variables)
    named = ("--project-root", str(project), "--impl-artifacts", str(tmp_path / "sample-impl-artifacts"))
    argv = [str(launch_repository.python / launch_repository.minor), *_KERNEL_FLAGS, str(_SCRIPTS / "preflight_check.py"), *named, "--assert-armed"]
    done = subprocess.run(argv, cwd=project, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=_LIMIT)
    assert "Traceback" not in done.stderr, done.stderr
    out = json.loads(done.stdout)
    assert _CHECK in out["checks"], "the manifest holds no check of a damaged pin"
    check = out["checks"][_CHECK]
    assert (check["state"], check["faults"]) == (None, []) and not any(reason.startswith(f"{_KIND}: ") for reason in out["reasons"])
    if words is None:
        assert (check["asked"], check["unread"], check["ok"]) == (False, None, True), check
    else:
        assert (check["asked"], check["ok"]) == (True, False) and words in check["unread"], check


def test_a_state_this_check_alone_cannot_read_has_its_own_reason(pin, tmp_path):  # noqa: F811
    """A read that fails after the pin check's own reads of the same files went well."""
    pinned = pin()
    read = "        (state, _entries), faults = pin_common.read_state(place.common_dir)\n"
    scripts = _twin(tmp_path, (read, '        raise OSError(5, "Input/output error (seeded)", "/sample/pin")\n'))
    seen = _start(pinned, scripts=scripts)
    check = _checked(seen)
    assert (seen.code, seen.failing, check["state"], check["ok"]) == (1, [_CHECK], None, False), check
    [said] = seen.out["reasons"]
    assert said == f"{_KIND}: it cannot be told whether this repository's pin is damaged: {check['unread']}. {_ESCALATE_FIRST}"
    assert "/sample/pin" in check["unread"], check


def test_a_start_records_the_last_storys_own_verdict(launch_repository, tmp_path):
    pinned = _Driven(launch_repository, tmp_path)
    pinned.made(pinned.call(), pinned.start_of(_SECOND))
    _histories(pinned)[1].unlink()
    pinned.launched(pinned.start_of(_THIRD))
    [_, start] = [entry for entry in pinned.created() if entry["entry"] == "story-start"]
    assert [red["check"] for red in start["reds"]] == [_CHECK], start["reds"]
    # What the gate files of the story before say, never what a per-story gate answers while the pin is damaged.
    assert (start["story_outcome"]["story"], start["story_outcome"]["outcome"]) == (_SECOND, "advance"), start["story_outcome"]


# ---------------------------------------------------------------------------
# The close of an Epic
# ---------------------------------------------------------------------------


@pytest.fixture
def closable(launch_repository, tmp_path, monkeypatch):
    """A function that pins a repository whose Epic can close, from the scripts folder it is given (the shipped one when
    None), launches a run there that starts a story, and returns both."""
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(launch_repository.state_base))

    def launched(scripts: Path = _SCRIPTS):
        pinned = _Closable(launch_repository, tmp_path, scripts)
        return pinned, pinned.made(pinned.call(), pinned.start_of(_SECOND))[0]["run"]

    return launched


def _held(path: Path) -> bytes | None:
    return path.read_bytes() if path.exists() else None


_OTHER_CLOSE = {"entry": "epic-close", "epic": "62", "run_id": "epic-62-20260101T000000Z", "gate_status": "PASS", "written_at": "2026-01-01T00:00:09Z"}


@pytest.mark.parametrize("log", ["no-log", "a-log-of-another-epics-close"])
@pytest.mark.parametrize("case", ["the-state-roots-history-copy-gone", "an-entry-edited-in-one-history-copy", "a-pin-copy-that-does-not-read"])
def test_epic_close_refused(case, log, closable, monkeypatch):
    pinned, run = closable()
    if log != "no-log":
        _append(pinned.close_file, _OTHER_CLOSE)
    held, slots = _held(pinned.close_file), pinned.slots
    pinned, files = _damaged(pinned, case)
    # A pin copy 1 that does not read names no folder of slots: they lie where the launch put them.
    monkeypatch.setattr("stand_in_claude.slots_folder", lambda repo: slots)
    before = datetime.now(timezone.utc)
    [told], done = pinned.tried(pinned.close())
    close = _close_told(told, done, False)
    assert told["ended"] == run["run_id"] and told["story_outcome"]["outcome"] == "advance"
    _entry_of_the_end(pinned, run, before)
    # The one thing that refuses it, and no byte of the log is another.
    [refused] = close["refused"]
    assert refused.startswith(f"{_KIND}: ") and all(str(_places(pinned)[kind]) in refused for kind in files), refused
    assert _held(pinned.close_file) == held
    # The rest of the answer is given as on a sound pin.
    assert (close["rollup"]["verdict"], close["remediation_commits"], close["step_log_entries"]) == ("advance", [], [])
    assert close["breaks_and_rearms"] is not None


def test_epic_close_twin(closable, tmp_path):
    scripts = _copy_of_scripts(tmp_path / "sample-twin")
    pinned, run = closable(scripts)
    _DAMAGES["the-state-roots-history-copy-gone"][0](pinned)
    # The copy with nothing changed refuses first, in the session whose next call finds the test removed.
    [told], done = pinned.tried(pinned.close())
    assert len(_close_told(told, done, False)["refused"]) == 1 and pinned.closes() == []
    _swap(scripts / "run_launch.py", *_THE_CLOSES_TEST)
    [told], done = pinned.tried(pinned.close())
    assert _close_told(told, done, True)["refused"] == []
    assert [entry["run_id"] for entry in pinned.closes()] == [run["run_id"]]


def test_epic_close_names_ruling(closable):
    pinned, run = closable()
    _DAMAGES["the-state-roots-history-copy-gone"][0](pinned)
    [told], done = pinned.tried(pinned.close())
    [refused] = _close_told(told, done, False)["refused"]
    assert refused.count(_STEP) == 1 and f"{_WAY_OUT}, opening a new segment" in refused and _MOVED in refused, refused
    assert "put the file back as it was" in refused and "Then make this call again, in this session" in refused, refused
    _ruled(pinned, _COPY)
    values = json.dumps({name: str(folder) for name, folder in (("trace_output_dir", pinned.trace), ("implementation_artifacts", pinned.impl))})
    pinned.launched(pinned.call(_preflight_words(pinned, "--workflow-values", values)))
    [told], done = pinned.tried(pinned.close())
    assert _close_told(told, done, True)["epic"] == run["epic"] and len(pinned.closes()) == 1


@pytest.mark.parametrize("case", ["the-close-of-that-epic-in-the-log", "seeded-the-close-of-another-epic-in-its-place"])
def test_an_epic_closed_before_stays_closed(case, closable):
    pinned, _run = closable()
    [told], done = pinned.tried(pinned.close())
    _close_told(told, done, True)
    if case.startswith("seeded"):
        pinned.close_file.unlink()
        _append(pinned.close_file, _OTHER_CLOSE)
    held = _held(pinned.close_file)
    _DAMAGES["the-state-roots-history-copy-gone"][0](pinned)
    [told], done = pinned.tried(pinned.close())
    # Reported closed, with nothing that refuses it and no byte written.
    stays = told["epic_close"]["closed"] and told["epic_close"]["refused"] == [] and done.returncode == 0 and _held(pinned.close_file) == held
    assert stays is not case.startswith("seeded"), (told["epic_close"], done.stderr)


def test_epic_close_refused_on_a_pin_a_newer_release_wrote(closable):
    pinned, run = closable()
    _NEWER["pin-copy-2"](pinned)
    [told], done = pinned.tried(pinned.close())
    [refused] = _close_told(told, done, False)["refused"]
    assert told["ended"] == run["run_id"] and "the state of the pin cannot be read: " in refused, refused
    assert str(_places(pinned)["pin-copy-2"]) in refused and "a newer UCG release wrote" in refused and pinned.closes() == []


@pytest.mark.parametrize("case", list(_ELSEWHERE))
def test_epic_close_in_another_folder_says_why(case, closable, monkeypatch):
    """The runs of a moved or a copied folder lie where it was, so none is found: the call says so, and says that the pin
    reads as damaged, with what ends that."""
    pinned, _run = closable()
    slots = pinned.slots
    monkeypatch.setattr("stand_in_claude.slots_folder", lambda repo: slots)
    pinned, files = _damaged(pinned, case)
    [told], done = pinned.tried(pinned.close())
    assert (done.returncode, told["ended"], told["story_outcome"]) == (1, None, None), (told, done.stderr)
    close = told["epic_close"]
    assert set(close) == _CLOSE_KEYS and (close["epic"], close["closed"]) == (None, False), close
    none_found, damaged = close["refused"]
    assert "no open run of this folder was found" in none_found and "no close of an Epic was recorded" in none_found, none_found
    assert damaged.startswith(f"{_KIND}: ") and files["pin-copy-1"] in damaged and damaged.count(_STEP) == 1, damaged
    assert "A run launched here after that closes its Epic at its own end" in damaged and "make this call again" not in damaged, damaged
    assert done.stderr.startswith("UltraCode-Goal: no Epic is closed:\n") and all(reason in done.stderr for reason in close["refused"]), done.stderr
    assert pinned.closes() == []


@pytest.mark.parametrize("case", ["the-end-alone", "over-a-sound-pin", "over-a-damaged-pin"])
def test_a_session_with_no_run(case, closable):
    """`--end --epic-close` in a session that opened no run closes nothing, and fails only where the pin is damaged."""
    pinned, _run = closable()
    if case == "over-a-damaged-pin":
        _histories(pinned)[1].unlink()
    asked = pinned.end if case == "the-end-alone" else pinned.close
    [told], done = pinned.tried(asked(session_id=_OTHER_SESSION))
    if case == "over-a-damaged-pin":
        assert done.returncode == 1 and len(told["epic_close"]["refused"]) == 2, (told, done.stderr)
        return
    assert (done.returncode, done.stderr, told["ended"], told.get("epic_close")) == (0, "", None, None), (told, done.stderr)


@pytest.mark.parametrize("case", ["the-common-dirs-folder-gone", "the-common-dirs-folder-closed"])
def test_epic_close_where_the_run_cannot_end(case, closable, monkeypatch):
    """The run stays open there, and the call says why, beside the reason on the pin."""
    if case.endswith("closed") and os.geteuid() == 0:
        pytest.skip("an account that bypasses permissions searches every folder")
    pinned, _run = closable()
    slots = pinned.slots
    monkeypatch.setattr("stand_in_claude.slots_folder", lambda repo: slots)
    pinned.copies.rename(pinned.tmp_path / "sample-kept") if case.endswith("gone") else pinned.copies.chmod(0)
    try:
        printed, done = pinned.tried(pinned.close())
    finally:
        if case.endswith("closed"):
            pinned.copies.chmod(0o755)
    assert (printed, done.returncode) == ([], 1), (printed, done.stderr)
    first, *rest = done.stderr.splitlines()
    assert "could not end the run: " in first and str(pinned.copies) in first and "A run left open stays so" in first, first
    said, damaged = rest
    assert said == "No close of an Epic was recorded:" and damaged.startswith(f"- {_KIND}: "), rest
    assert str(pinned.copies / "pin.json") in damaged and damaged.count(_STEP) == 1, damaged


_THE_CLOSES_READ = "    (state, _entries), faults = pin_common.read_state(common_dir)\n"


@pytest.mark.parametrize(
    "error",
    ['OSError(5, "sample words", "/sample/pin")', 'ucg_records.StateRootError("sample words of /sample/pin")'],
    ids=["a-file-that-does-not-read", "a-state-root-that-cannot-be-placed"],
)
def test_epic_close_refused_where_the_state_cannot_be_read(error, closable, tmp_path):
    """A read that fails after each other read of the same files went well refuses the close, the run ended all the same."""
    scripts = _copy_of_scripts(tmp_path / "sample-twin")
    pinned, run = closable(scripts)
    _swap(scripts / "run_launch.py", _THE_CLOSES_READ, f"    raise {error}\n")
    [told], done = pinned.tried(pinned.close())
    [refused] = _close_told(told, done, False)["refused"]
    assert refused.startswith("the state of the pin cannot be read: ") and "sample words" in refused and "/sample/pin" in refused, refused
    assert told["ended"] == run["run_id"] and pinned.closes() == []


# ---------------------------------------------------------------------------
# What clears it, and what does not
# ---------------------------------------------------------------------------


def _launch_refused(pinned) -> str:
    """What the segment launch says on stderr that it refuses, which leaves every file as it was."""
    call = pinned.call(_preflight_words(pinned))
    files = pinned.files()
    done = pinned.session(call).done
    assert (done.returncode, done.stdout) == (1, ""), (done.returncode, done.stdout, done.stderr)
    assert _changed_files(files, pinned.files(), pinned) == []
    # Beside the one line of the refusal, no more than what a reader of a log says of a piece cut off at its end.
    *notes, line = done.stderr.splitlines()
    assert all(note.startswith("note: ") and "an append under way or cut off" in note for note in notes), notes
    return line


def _pin_break_ruled(pinned) -> None:
    """A pin-break ruling in the step log: through its step, but where a history copy is gone, which that step counts the
    segment's pin breaks in, as the line the operator adds."""
    if _histories(pinned)[1].exists():
        _recorded(pinned)
    else:
        _by_hand(pinned, json.dumps({"schema": 1, "entry": "pin-break-ruling", "written_at": "2026-01-02T03:04:05Z"}) + "\n")


_NO_CLEARANCE = {"a-pin-break-ruling-and-its-launch": _pin_break_ruled, "a-boundary-declaration-and-its-launch": _declare}


@pytest.mark.parametrize("damage", ["the-state-roots-history-copy-gone", "pin-copies-that-differ"])
@pytest.mark.parametrize("case", list(_NO_CLEARANCE))
def test_only_ruling_clears(case, damage, pin):  # noqa: F811
    pinned = pin()
    if damage == "pin-copies-that-differ":
        _edit_pin(_places(pinned)["pin-copy-2"], written_at="2026-01-01T00:00:09Z")
    else:
        _DAMAGES[damage][0](pinned)
    _NO_CLEARANCE[case](pinned)
    waiting = _entries(_log(pinned))
    said = _launch_refused(pinned)
    assert "UCG could not launch the segment" in said and "a new pin would hide that" in said and _MOVED in said, said
    assert f"{_WAY_OUT}, opening a new segment" in said, said
    _names_the_step(said, "broken-state-ruling", True)
    assert said.endswith(f"; {_WAITS_TOO}."), said
    assert _state(pinned) == ("broken", [])
    seen = _start(pinned)
    assert (seen.code, _checked(seen)["ok"], len(_told(seen))) == (1, False, 1), seen.out["reasons"]
    # The ruling clears it, and its launch consumes the entry that waited with it.
    ruling = _ruled(pinned, _COPY)
    launch = _launched(pinned)
    assert launch["consumed"] == [_digest(waiting[-1]), _digest(ruling)]
    assert _state(pinned) == ("entries", [])
    _passes(_start(pinned, story=_SECOND))


def test_close_does_not_clear(pin, monkeypatch):  # noqa: F811
    pinned = pin()
    _DAMAGES["the-state-roots-history-copy-gone"][0](pinned)
    first = _told(_start(pinned))
    entry = {"schema": 1, "entry": "red-close", "red_id": _RED_ID, "session_id": "sample-session", "written_at": "2026-01-02T03:04:05Z"}
    _by_hand(pinned, json.dumps({**entry, "answer": f"red: {_RED_ID}\nSample ruling.\n", "records": []}) + "\n")
    assert _state(pinned) == ("broken", [])
    seen = _start(pinned)
    assert (seen.code, _told(seen), len(first)) == (1, first, 1), seen.out["reasons"]
    # No reader takes that close, since the table of RED kinds holds this kind as one no close drops.
    _records()
    from lib import launch_steps, vocab

    assert vocab.RED_KINDS[_KIND] == {"overridable": False}
    assert launch_steps.red_overridable(_RED_ID) is False and launch_steps.red_closes(_common(pinned)) == {}
    with monkeypatch.context() as patched:
        patched.delitem(vocab.RED_KINDS, _KIND)
        assert list(launch_steps.red_closes(_common(pinned))) == [_RED_ID]
    # The step that writes a close refuses this one.
    done = pinned.session(_write(pinned, f"red: {_RED_ID}\nSample ruling.\n", kind="red-close")).done
    assert done.returncode == 2 and "is an integrity RED, of a kind no close drops" in done.stderr, done.stderr
    # It names what ends this very RED, and no other kind's way out.
    ends = "what ends it is the pin's files restored as they were, or a broken-state ruling and the launch after it, so record"
    assert ends in done.stderr, done.stderr
    # The ruling clears it, beside that entry.
    _ruled(pinned, _COPY)
    _launched(pinned)
    _passes(_start(pinned))


# ---------------------------------------------------------------------------
# A launch or a pin break that stopped while it wrote the pin
# ---------------------------------------------------------------------------

# Put before the entry point of a copy of preflight: the launch ends, as one whose process is killed does, right after it
# wrote what SAMPLE_STOPS_AFTER names, a file by its folder and its name, or an entry by its file's name and its kind.
_STOPS = """
_sample_writes = {name: getattr(record_io, name) for name in ("replace", "append")}


def _sample_write(name):
    def write(path, record, **more):
        _sample_writes[name](path, record, **more)
        path = Path(path)
        if os.environ.get("SAMPLE_STOPS_AFTER") in (f"{path.parent.name}/{path.name}", f"{path.name}:{record.get('entry')}"):
            os._exit(75)

    return write


record_io.replace, record_io.append = _sample_write("replace"), _sample_write("append")

"""
_MAIN = 'if __name__ == "__main__":\n'
_PIN_COPY_1, _PIN_COPY_2 = "ucg/pin.json", "pin/pin.json"
# Each write of a pin break, in its order, but its last, which completes it.
_WRITES = {
    "its-pin-break-entry": "segment.jsonl:pin-break",
    "its-pin-write-entry": "segment.jsonl:pin-write",
    "pin-copy-1": _PIN_COPY_1,
    "pin-copy-2": _PIN_COPY_2,
    "the-common-dirs-history-entry": "ucg/pin-history.jsonl",
    "the-state-roots-history-entry": "pin/history.jsonl",
}


@pytest.fixture
def stoppable(pin, tmp_path):  # noqa: F811
    """A repository pinned from a copy of the kernel whose launches stop where SAMPLE_STOPS_AFTER says."""
    scripts = _copy_of_scripts(tmp_path / "sample-stoppable")
    _swap(scripts / "preflight_check.py", _MAIN, _STOPS + _MAIN)
    return pin(scripts)


def _stopped(pinned, after: str) -> None:
    """The launch that is due, stopped right after the write `after`."""
    script, env = pinned.script.with_name("preflight_check.py"), dict(pinned.fixture.env, SAMPLE_STOPS_AFTER=after)
    done = pinned.fixture.run(script=script, kernel_form=True, env=env, stdin=subprocess.DEVNULL)
    assert (done.returncode, done.stdout) == (75, ""), (done.returncode, done.stdout, done.stderr)


def _stopped_pin_break(pinned, after: str = _PIN_COPY_1, turns: int = 61) -> dict:
    """A pin break that takes a changed input, stopped right after the write `after`; its step-log entry."""
    _change_a_pinned_input(pinned, turns)
    entry = _recorded(pinned)
    _stopped(pinned, after)
    return entry


def _names_the_launch(pinned, what: str, segment: str) -> None:
    """The check that a start names the launch that is due alone, since `what` of `segment` stopped."""
    [said] = _told(_start(pinned))
    assert f"{_DUE}, since the {what} of the segment {segment}, stopped while it wrote the pin, left the pin so" in said, said
    assert _STEP not in said and "back as" not in said, said


@pytest.mark.parametrize("write", list(_WRITES))
def test_the_next_launch_completes_a_pin_break_that_stopped(write, stoppable):
    pinned = stoppable
    entry = _stopped_pin_break(pinned, _WRITES[write])
    # Between the two pin copies alone does such a stop leave a pair the pin library reads as broken.
    state = "broken" if write == "pin-copy-1" else "entries"
    check = _checked(_start(pinned, "--no-start"))
    assert _state(pinned)[0] == state and (check["state"], check["ok"]) == (state, state != "broken"), check
    from lib import launch_steps

    assert launch_steps.half_written(_common(pinned)) == (("pin break", pinned.segment) if state == "broken" else None)
    if state == "broken":
        _names_the_launch(pinned, "pin break", pinned.segment)
    launch = _launches(pinned)
    assert (launch["reason"], launch["segment"], launch["consumed"]) == ("pin-break", pinned.segment, [_digest(entry)])
    _passes(_start(pinned, story=_SECOND))


def test_the_next_launch_completes_a_launch_that_stopped(stoppable):
    pinned = stoppable
    _declare(pinned)
    _stopped(pinned, _PIN_COPY_1)
    _records()
    from lib import pin_common

    segment = pin_common.current_segment(_common(pinned))
    assert _state(pinned) == ("broken", []) and segment != pinned.segment
    _names_the_launch(pinned, "segment launch", segment)
    launch = _launches(pinned)
    assert launch["reason"] == "boundary-re-pin" and launch["segment"] not in (segment, pinned.segment)
    _passes(_start(pinned, story=_SECOND))


@pytest.mark.parametrize("write", ["pin-copy-1", "pin-copy-2", "the-common-dirs-history-entry", "the-state-roots-history-entry"])
def test_the_next_launch_completes_the_launch_of_a_ruling_that_stopped(write, stoppable):
    """The launch of a broken-state ruling starts both history copies afresh, over a pin that read as broken. Stopped
    before its first entry stands in both, it leaves the pin broken still, one copy with no entry; the start then names
    the launch that is due, which goes through and takes the set the operator ruled."""
    pinned = stoppable
    _opts_in(_histories(pinned)[0], ["sample-ruled-on"])
    ruling = _ruled(pinned, _COPY)
    _stopped(pinned, _WRITES[write])
    if write == "the-common-dirs-history-entry":
        assert [len(path.read_bytes().splitlines()) for path in _histories(pinned)] == [1, 0]
    if write == "the-state-roots-history-entry":
        assert _state(pinned) == ("entries", ["sample-ruled-on"])
    else:
        assert _state(pinned) == ("broken", [])
        said = _the_one(_told(_start(pinned)))
        assert _DUE in said and _STEP not in said, said
    launch = _launches(pinned)
    assert launch["consumed"] == [_digest(ruling)], launch
    assert _state(pinned) == ("entries", ["sample-ruled-on"])
    _passes(_start(pinned, story=_SECOND))


@pytest.mark.parametrize("later", ["a-second-pin-break", "a-launch-of-a-declaration"])
def test_a_later_stop_leaves_the_pin_break_to_complete(later, stoppable):
    pinned = stoppable
    first = _stopped_pin_break(pinned)
    if later == "a-second-pin-break":
        _change_a_pinned_input(pinned, 62)
        consumed = [_digest(first)]
    else:
        _by_hand(pinned, json.dumps(_declaration(7)) + "\n")
        consumed = [_digest(first), _digest(_declaration(7))]
    # Stopped before it wrote a pin copy, it leaves the pair as the pin break left it.
    _stopped(pinned, _WRITES["its-pin-write-entry"])
    assert _state(pinned) == ("broken", [])
    _names_the_launch(pinned, "pin break", pinned.segment)
    assert _launches(pinned)["consumed"] == consumed
    _passes(_start(pinned, story=_SECOND))


def _earlier_pin_in_pin_copy_2(pinned, write) -> None:
    """Pin copy 2 as it was before `write` wrote a pin, and a declaration that makes another launch due."""
    copy_2 = _places(pinned)["pin-copy-2"]
    earlier = copy_2.read_bytes()
    write(pinned)
    assert copy_2.read_bytes() != earlier
    copy_2.write_bytes(earlier)
    _by_hand(pinned, json.dumps(_declaration(8)) + "\n")


def _second_launch(pinned) -> None:
    _by_hand(pinned, json.dumps(_declaration(7)) + "\n")
    pinned.segment = _launches(pinned)["segment"]


# Each state a step away from the one a pin break leaves that stopped between its two pin copies.
_NO_STOP = {
    "a-completed-launch": lambda p: _earlier_pin_in_pin_copy_2(p, _second_launch),
    "a-completed-pin-break": lambda p: _earlier_pin_in_pin_copy_2(p, _broken),
    "pin-copy-1-of-another-digest": lambda p: (_stopped_pin_break(p), _edit_pin(_places(p)["pin-copy-1"], pin_digest="0" * 64)),
    "pin-copy-1-of-another-segment": lambda p: (_stopped_pin_break(p), _edit_pin(_places(p)["pin-copy-1"], segment=_LATER)),
    "pin-copy-1-gone": lambda p: (_stopped_pin_break(p), _places(p)["pin-copy-1"].unlink()),
    "pin-copy-2-gone": lambda p: (_stopped_pin_break(p), _places(p)["pin-copy-2"].unlink()),
    "pin-copy-2-that-is-no-pin": lambda p: (_stopped_pin_break(p), _places(p)["pin-copy-2"].write_text("{a damaged sample\n", encoding="utf-8")),
    "pin-copy-2-nested-past-what-a-reader-takes": lambda p: (_stopped_pin_break(p), _places(p)["pin-copy-2"].write_text(_NESTED, encoding="utf-8")),
    "a-pipe-at-pin-copy-2": lambda p: (_stopped_pin_break(p), _is_a_pipe(_places(p)["pin-copy-2"])),
    "a-history-copy-gone": lambda p: (_stopped_pin_break(p), _histories(p)[1].unlink()),
    "both-history-copies-gone": lambda p: (_stopped_pin_break(p), [path.unlink() for path in _histories(p)]),
    "both-history-copies-emptied": lambda p: (_stopped_pin_break(p), [path.write_bytes(b"") for path in _histories(p)]),
    "both-history-copies-of-a-cut-piece-alone": lambda p: (_stopped_pin_break(p), [path.write_bytes(b'{"schema":1,') for path in _histories(p)]),
    "an-entry-edited-in-one-history-copy": lambda p: (_stopped_pin_break(p), _edited_alone(p)),
}


@pytest.mark.parametrize("case", list(_NO_STOP))
def test_what_no_stop_leaves_needs_the_ruling(case, stoppable):
    pinned = stoppable
    _NO_STOP[case](pinned)
    assert _state(pinned) == ("broken", [])
    said = _launch_refused(pinned)
    _names_the_step(said, "broken-state-ruling", True)
    [reason] = _told(_start(pinned, "--no-start"))
    assert reason.count(_STEP) == 1 and _DUE not in reason, reason
    held = [kind for kind, path in zip((_COPY, _HISTORY), _histories(pinned)) if path.is_file()]
    _ruled(pinned, held[0] if held else "none")
    _launched(pinned)
    _passes(_start(pinned, story=_SECOND))


@pytest.mark.parametrize("stopped", ["pin break", "segment launch"])
def test_no_ruling_is_taken_over_a_pin_a_stopped_write_left(stopped, stoppable):
    """The launch that is due completes that pin, so the step of the ruling refuses and names that launch, as a start does."""
    pinned = stoppable
    segment = pinned.segment
    if stopped == "pin break":
        _stopped_pin_break(pinned)
    else:
        _declare(pinned)
        _stopped(pinned, _PIN_COPY_1)
        _records()
        from lib import pin_common

        segment = pin_common.current_segment(_common(pinned))
    held = _entries(_log(pinned))
    done = pinned.session(_write(pinned, f"stands: {_COPY}\nSample ruling.\n", kind="broken-state-ruling")).done
    assert (done.returncode, _entries(_log(pinned))) == (1, held), done.stderr
    assert f"a {stopped} that stopped while it wrote the pin left it so, the one of the segment {segment}" in done.stderr, done.stderr
    assert "The way out: run preflight, whose segment launch is due" in done.stderr, done.stderr
    _launches(pinned)
    _passes(_start(pinned, story=_SECOND))


def test_an_entry_recorded_after_the_ruling(pin):  # noqa: F811
    """Whatever the step log holds after the ruling, the launch that is due writes the pin, and consumes both."""
    pinned = pin()
    _DAMAGES["the-state-roots-history-copy-gone"][0](pinned)
    ruling = _ruled(pinned, _COPY)
    later = {"schema": 1, "entry": "pin-break-ruling", "written_at": "2026-01-02T03:04:05Z"}
    _by_hand(pinned, json.dumps(later) + "\n")
    said = _the_one(_told(_start(pinned, "--no-start")))
    assert f"{_DUE}, since the step log already holds a broken-state ruling no launch has consumed" in said, said
    assert _launched(pinned)["consumed"] == [_digest(ruling), _digest(later)]
    _passes(_start(pinned))


def test_a_stopped_pin_break_whose_ruling_is_gone(stoppable):
    pinned = stoppable
    _stopped_pin_break(pinned)
    _log(pinned).unlink()
    # With nothing for a launch to consume, none is due, and none completes the pin.
    done = pinned.fixture.run(script=pinned.script.with_name("preflight_check.py"), kernel_form=True, stdin=subprocess.DEVNULL)
    assert done.returncode == 0 and "launch" not in json.loads(done.stdout), done.stdout
    [said] = _told(_start(pinned))
    assert said.count(_STEP) == 1 and _DUE not in said, said
    _ruled(pinned, _COPY)
    _launched(pinned)
    _passes(_start(pinned))


# ---------------------------------------------------------------------------
# The next step of rearm.py
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("stopped", ["pin break", "segment launch"])
def test_a_re_arm_names_the_launch_that_completes_the_pin(stopped, stoppable, tmp_path):
    pinned = stoppable
    segment = pinned.segment
    if stopped == "pin break":
        _stopped_pin_break(pinned)
    else:
        _declare(pinned)
        _stopped(pinned, _PIN_COPY_1)
        _records()
        from lib import pin_common

        segment = pin_common.current_segment(_common(pinned))
    # The Stop hook alone is broken: the guard still runs.
    _break(pinned.fixture, tmp_path, "stop-hook-alone-in-the-uv-run-form", pinned.start, str(_common(pinned)))
    said = " ".join(_rearm_refuses(pinned).split())
    assert f"only as the {stopped} of {segment}, stopped while it wrote the pin, left it" in said, said
    assert "completes the pin with no broken-state ruling" in said and "/ucg-resolve" not in said, said
    _launches(pinned)
    _passes(_start(pinned, story=_SECOND))


@pytest.mark.parametrize("waiting", ["pin-break-ruling", "boundary-declaration", "seeded-nothing"])
def test_a_re_arm_names_the_launch_that_takes_changed_inputs(waiting, pin):  # noqa: F811
    """Over a sound pair, an entry of either kind that waits lets the launch take them, so no second one is named."""
    pinned = pin()
    _leave_no_start_path(pinned.fixture, "record-deleted")
    _change_a_pinned_input(pinned, 61)
    if waiting != "seeded-nothing":
        _by_hand(pinned, json.dumps({"schema": 1, "entry": waiting, "written_at": "2026-01-02T03:04:05Z"}) + "\n")
    said = " ".join(_rearm_refuses(pinned).split())
    entry = waiting.replace("-ruling", " ruling").replace("-declaration", " declaration")
    alone = f"preflight's segment launch, since the step log already holds a {entry} no launch has consumed; that launch consumes it"
    problems = [] if alone in said else ["it names no launch alone"]
    problems += ["it names a step"] if "/ucg-resolve" in said else []
    assert problems == (["it names no launch alone", "it names a step"] if waiting == "seeded-nothing" else []), said


def _no_armed_checkout(pinned) -> None:
    """The segment record names one checkout alone as armed, a linked worktree that is gone."""
    git, worktree = _git_helper().git, pinned.tmp_path / "sample-linked-worktree"
    git(pinned.repo, "worktree", "add", "-q", "--detach", str(worktree), "HEAD")
    _declare(pinned)
    there = copy.copy(pinned)
    there.repo = worktree
    _launched_by_hand(there)
    (pinned.repo / _SETTINGS).unlink()
    # The main checkout's own arming is of an earlier segment, and its record names it: take that segment away.
    shutil.rmtree(pinned.state_root / "segments" / pinned.segment)
    git(pinned.repo, "worktree", "remove", "--force", str(worktree))


@pytest.mark.parametrize(
    ("arrange", "armed"),
    [(lambda p: _leave_no_start_path(p.fixture, "record-deleted"), True), (_no_armed_checkout, False)],
    ids=["no-start-path-on-record", "no-armed-checkout-left"],
)
def test_a_re_arm_names_the_one_entry_that_lets_a_launch_over_the_pin(arrange, armed, pin):  # noqa: F811
    """A pin-break ruling that waits lets none, so the ruling is named beside it."""
    pinned = pin()
    arrange(pinned)
    _histories(pinned)[1].unlink()
    _by_hand(pinned, json.dumps({"schema": 1, "entry": "pin-break-ruling", "written_at": "2026-01-02T03:04:05Z"}) + "\n")
    said = " ".join(_rearm_refuses(pinned).split())
    assert "a launch writes a new pin over it only where the step log holds a broken-state ruling no launch has consumed. The " in said, said
    _names_the_step(said, "broken-state-ruling", armed)
    assert "pin-break" not in said and "boundary declaration" not in said, said


# ---------------------------------------------------------------------------
# The rest
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("copy", ["pin-copy-1", "pin-copy-2"])
def test_a_pin_copy_nested_past_what_a_reader_takes(copy, closable, monkeypatch):
    """The start, the gate and the close each say that this file does not read, with the way out; the ruling ends it."""
    pinned, _run = closable()
    slots, path = pinned.slots, _places(pinned)[copy]
    monkeypatch.setattr("stand_in_claude.slots_folder", lambda repo: slots)
    path.write_text(_NESTED, encoding="utf-8")
    seen = _start(pinned)
    said = [*seen.said, *_told(seen), *_gated(pinned)["reasons"]]
    [told], done = pinned.tried(pinned.close())
    said += _close_told(told, done, False)["refused"]
    assert len(said) == 4, said
    assert all(f"{copy}, {path}: it cannot be read" in reason and reason.count(_STEP) == 1 for reason in said), said
    _ruled(pinned, _COPY)
    _launched(pinned)
    _passes(_start(pinned))


def _folder_at(kind: str):
    """The damage that puts a folder at the place of the pin file `kind`."""

    def damage(pinned) -> None:
        path = _places(pinned)[kind]
        path.unlink()
        path.mkdir()

    return damage


# What stands at a pin file's place that the launch can neither keep nor write over: the damage, the file, the step before.
_IN_THE_WAY = {
    "a-folder-at-pin-copy-1": (_folder_at("pin-copy-1"), "pin-copy-1", "move {path} away"),
    "a-folder-at-pin-copy-2": (_folder_at("pin-copy-2"), "pin-copy-2", "move {path} away"),
    "a-folder-at-a-history-copy": (_folder_at(_HISTORY), _HISTORY, "move {path} away"),
    "a-pipe-at-a-history-copy": (lambda p: _is_a_pipe(_histories(p)[1]), _HISTORY, "move {path} away"),
    "a-history-copy-closed-to-reads": (lambda p: _histories(p)[1].chmod(0), _HISTORY, "make {path} readable"),
}


@pytest.mark.parametrize("case", list(_IN_THE_WAY))
def test_a_pin_file_no_launch_can_replace(case, pin):  # noqa: F811
    """The reason names what the launch asks for first, before the ruling and after it; done, that launch goes through."""
    if case.endswith("closed-to-reads") and os.geteuid() == 0:
        pytest.skip("an account that bypasses permissions reads every file")
    pinned = pin()
    damage, kind, step = _IN_THE_WAY[case]
    damage(pinned)
    path = _places(pinned)[kind]
    first = f"first {step.format(path=path)}, in a terminal outside the session, since the launch refuses until then; then "
    [said] = _told(_start(pinned, "--no-start"))
    assert f"outside the session, or {first}make {_WAY_OUT}" in said and said.count(_STEP) == 1, said
    _ruled(pinned, _COPY)
    [said] = _told(_start(pinned, "--no-start"))
    assert f"{first}{_DUE_WORDS}" in said, said
    # As it stands the launch refuses, and names the file. The helper reads every file, the closed one too.
    if "readable" in step:
        done = pinned.session(pinned.call(_preflight_words(pinned))).done
        assert done.returncode == 1 and str(path) in done.stderr, done.stderr
    else:
        assert str(path) in _launch_refused(pinned)
    path.chmod(0o644) if "readable" in step else path.rename(pinned.tmp_path / "sample-moved-away")
    _launched(pinned)
    _passes(_start(pinned))


# Each state a gone start path meets the pin in, what is done, and whether preflight's launch is the step to name.
_GONE_STARTS = {
    "a-pin-break-ruling-over-a-broken-pin": (lambda p: (_histories(p)[1].unlink(), _pin_break_ruled(p)), False),
    "a-broken-state-ruling-over-a-broken-pin": (lambda p: (_histories(p)[1].unlink(), _ruled(p, _COPY)), True),
    "a-pin-break-that-stopped": (_stopped_pin_break, True),
    "nothing-waits-over-a-broken-pin": (lambda p: _histories(p)[1].unlink(), False),
    "a-pin-break-ruling-over-a-sound-pin": (_pin_break_ruled, False),
}


@pytest.mark.parametrize("case", list(_GONE_STARTS))
def test_a_gone_start_path_names_the_launch_that_goes_through(case, stoppable):
    """Where the launch that is due would refuse the broken pin, rearm.py is named, which names the ruling it waits for."""
    pinned = stoppable
    arrange, launch = _GONE_STARTS[case]
    arrange(pinned)
    kept, recorded = pinned.tmp_path / "sample-interpreter", Path(pinned.start)
    recorded.rename(kept)
    argv = [str(pinned.fixture.interpreter), *_KERNEL_FLAGS, str(_SCRIPTS / "gate_eval.py"), "--rollup"]
    done = subprocess.run(argv, cwd=pinned.repo, env=pinned.fixture.env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=_LIMIT)
    assert (done.returncode, done.stdout) == (1, "") and "is gone, so no kernel script starts" in done.stderr, done.stderr
    assert ("preflight's segment launch, which is due" in done.stderr, "/scripts/rearm.py" in done.stderr) == (launch, not launch), done.stderr


def test_a_changed_input_beside_it_names_no_re_pin(pin):  # noqa: F811
    pinned = pin()
    _histories(pinned)[1].unlink()
    _add(pinned.repo / "_bmad" / "tea" / "config.yaml")
    seen = _start(pinned)
    [differs] = seen.said
    assert _RE_PIN not in differs and "let the segment launch that the reason on the pin leads to pin them" in differs, differs
    _ruled(pinned, _COPY)
    _launched(pinned)
    _passes(_start(pinned))


# Put before a command: it takes away the folder it is started in, and runs the command there.
_IN_A_FOLDER_THAT_IS_GONE = "import os, sys; os.rmdir(os.getcwd()); os.execv(sys.argv[1], sys.argv[1:])"


def _gated(pinned, gone: Path | None = None) -> dict:
    """What a per-story gate started in the checkout, or in the folder `gone`, taken away first, prints on a passing gate
    decision."""
    trace = pinned.tmp_path / "sample-trace"
    trace.mkdir(exist_ok=True)
    (trace / "gate-decision.json").write_text(json.dumps({"gate_status": "PASS"}), encoding="utf-8")
    argv = [pinned.start, *_KERNEL_FLAGS, str(_SCRIPTS / "gate_eval.py"), "--trace-output", str(trace), "--profile", "light"]
    if gone is not None:
        gone.mkdir()
        argv = [pinned.start, "-I", "-S", "-B", "-c", _IN_A_FOLDER_THAT_IS_GONE, *argv]
    folder = pinned.repo if gone is None else gone
    done = subprocess.run(argv, cwd=folder, env=pinned.fixture.env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=_LIMIT)
    assert (done.returncode, done.stderr) == (0, ""), done.stderr
    return json.loads(done.stdout)


@pytest.mark.parametrize("where", ["in-the-checkout", "in-no-repository"])
def test_a_gate_started_in_a_folder_that_is_gone(where, pin, tmp_path):  # noqa: F811
    """No repository can be looked for from there, so the gate gives no verdict and says why, whatever the pin holds."""
    pinned = pin()
    gone = (pinned.repo if where == "in-the-checkout" else tmp_path) / "sample-folder-that-is-gone"
    gate = _gated(pinned, gone)
    assert not gone.exists() and (gate["gate_status"], gate["verdict"]) == ("NOT_EVALUATED", "escalate"), gate
    [reason] = gate["reasons"]
    assert "it cannot be told whether this repository's pin is damaged: the folder this call was started in is gone" in reason, reason
    assert reason.endswith("make the call again from a folder that is there."), reason
    assert _gated(pinned)["verdict"] == "advance"


_PLACES = {
    "a-file-to-put-back": lambda p: _histories(p)[1].unlink(),
    "a-ruling-that-waits": lambda p: (_histories(p)[1].unlink(), _ruled(p, _COPY)),
    "a-pin-break-that-stopped": _stopped_pin_break,
}


@pytest.mark.parametrize("case", list(_PLACES))
def test_each_place_names_the_same_ways_out(case, stoppable):
    pinned = stoppable
    _PLACES[case](pinned)
    [red] = _told(_start(pinned))
    way = red.removeprefix(f"{_KIND}: ").removesuffix(f". {_ESCALATE_FIRST}")
    assert way.startswith("the pin library reads this repository's pin as broken") and _MOVED in way, way
    gate = _gated(pinned)
    assert (gate["gate_status"], len(gate["reasons"])) == ("NOT_EVALUATED", 1) and way in gate["reasons"][0], gate


def test_each_close_names_the_same_ways_out(closable):
    pinned, _run = closable()
    _histories(pinned)[1].unlink()
    [red] = _told(_start(pinned))
    [told], done = pinned.tried(pinned.close())
    [refused] = _close_told(told, done, False)["refused"]
    assert red.removeprefix(f"{_KIND}: ").removesuffix(f". {_ESCALATE_FIRST}") in refused, (red, refused)


def test_the_words_with_no_file_told(pin):  # noqa: F811
    """A pair another call put right between the two reads leaves no file at fault to name."""
    pinned = pin()
    _records()
    from lib import launch_steps

    said = launch_steps.damaged_pin(_common(pinned), [], [pinned.repo])
    assert said.startswith("the pin library reads this repository's pin as broken. A moved") and said.count(_STEP) == 1, said
    assert "The way out: make " in said and "back as" not in said, said
