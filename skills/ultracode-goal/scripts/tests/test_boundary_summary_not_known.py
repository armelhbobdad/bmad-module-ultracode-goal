#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for what the boundary summary cannot know: `lib/segment_summary.py`, and the two scripts that print it, where a
record it reads, or the folder that holds it, is gone, does not read, or is no file a reader can take in.

- A `none` line is told only where its source reads: each place it rests on is taken away in turn, from a repository
  whose step log holds decisions and from one where it holds none, and the repository folder is moved.
- The step log: an absent one reads `none` only where every place a record that shows an entry of it would stand in
  reads, and `unreadable` where one of them does not, or where one shows an entry, a pin-history entry among them.
- The changed paths: the last completed launch before the segment is looked for in each earlier segment whose folder
  is there or that a pin-history copy names, a copy kept under its dated name included.
- The start of the step-log entries since the last pin: where a record of that pin is gone, the entries are listed
  since an earlier one, and the first of them says so. A listing that counts below zero names no place to start from,
  and a re-arm that carries anything but text completed no pin.
- The boundary pass: a launch entry whose list of consumed hashes does not read is named, never the step log.
- A later segment whose folder is gone is named from the one record that still names it, and a pin break whose entry
  carries two ruling entries has a line for each.
- A pipe where pin copy 1, the run-history chain or a segment record stands holds no reader, the status view of a
  repository a real launch pinned included.

The modules the summary adds are loaded inside the tests, never at file level. Every value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
if str(_TESTS) not in sys.path:
    sys.path.insert(0, str(_TESTS))

import summary_records
from summary_records import FIRST, SECOND, THIRD, at
from test_boundary_summary import _LINES, _NO_CHANGE, _NOT_WHOLE, _UNPLACED, _damage, _lib, _line, _saved_after, _section, _summary

# A segment between the first and the second.
_MIDDLE = "seg-20260101T120000Z"
_NOT_KNOWN = "so whether the step log held an entry is not known"
_SHOWN = "unreadable: it holds no entry, and another record shows that it held one"
_NOTHING = "none: no decision has been recorded"


def _untold(segment: str) -> str:
    return f"so the last completed launch before the one of {segment} cannot be told"


@pytest.fixture
def records(tmp_path, monkeypatch):
    """A repository whose records the test writes."""
    return summary_records.Records(tmp_path, monkeypatch)


@pytest.fixture
def with_decisions(records):
    """Two launches, a remediation commit, a pin break and a re-arm, a decision before each launch and after, and two story
    starts."""
    summary_records.everything(records)
    return records


@pytest.fixture
def with_no_decision(records):
    """Two launches, a remediation commit and a re-arm, and no decision at all."""
    records.launch(FIRST, 1, reason="first-launch")
    records.launch(SECOND, 2, gh="/opt/sample-tools/bin/gh", gh_real_path="/opt/sample-tools/libexec/gh")
    records.remediation(3, ["sample.txt"])
    records.rearm(4)
    return records


def _reads(path: str) -> bool:
    """Whether a file stands at `path` that reads, or a folder that lists."""
    try:
        mode = os.stat(path).st_mode
        if stat.S_ISDIR(mode):
            os.listdir(path)
        elif stat.S_ISREG(mode):
            Path(path).read_bytes()
        else:
            return False
    except OSError:
        return False
    return True


# ---------------------------------------------------------------------------
# A none line, with each place it rests on taken away
# ---------------------------------------------------------------------------

# Each place, by the records it is found from.
_PLACES = {
    "the-state-root": lambda records: records.pins[1].parent.parent,
    "the-segments-folder": lambda records: records.segments,
    "the-current-segment-folder": lambda records: records.record(SECOND).parent,
    "the-earlier-segment-folder": lambda records: records.record(FIRST).parent,
    "the-common-dir-copies-folder": lambda records: records.pins[0].parent,
    "the-tip-record-folder": lambda records: records.tip(SECOND).parent,
    "the-local-settings-folder": lambda records: records.settings().parent,
}
_STATES = {"R": "read", "N": "none", "U": "unreadable"}
# The states each section's lines read in then, the sections in order. A case the code before these rulings met too
# is a control, and its id says so. The section of the segment reads its tip record for one line of its own.
_AFTER = [
    ("with_decisions", "the-state-root", "RU U U U U U U U", False),
    ("with_decisions", "the-segments-folder", "R U U RU U U U U", True),
    ("with_decisions", "the-current-segment-folder", "R RUN R R N N N N", True),
    ("with_decisions", "the-earlier-segment-folder", "R RN R R R U R U", False),
    ("with_decisions", "the-common-dir-copies-folder", "RU RN RU R RU R R N", True),
    ("with_decisions", "the-tip-record-folder", "R RUN R R R R U N", False),
    ("with_decisions", "the-local-settings-folder", "R RU R R R R R N", False),
    ("with_decisions", "the-repository-moved", "RU U U U U U U U", False),
    ("with_no_decision", "the-state-root", "RU U U U U U U U", False),
    ("with_no_decision", "the-segments-folder", "R U U U U U U U", False),
    ("with_no_decision", "the-current-segment-folder", "R RUN R U N N N N", False),
    ("with_no_decision", "the-earlier-segment-folder", "R RN R U R U R U", False),
    ("with_no_decision", "the-common-dir-copies-folder", "RU RN RU U RU R R N", False),
    ("with_no_decision", "the-tip-record-folder", "R RUN R N R R U N", False),
    ("with_no_decision", "the-repository-moved", "RU U U U U U U U", False),
]


@pytest.mark.parametrize(
    "fixture, place, states",
    [pytest.param(*case[:3], id=("control-" if case[3] else "") + f"{case[1]}-{case[0].replace('_', '-')}") for case in _AFTER],
)
def test_no_none_unless_its_source_reads(fixture, place, states, request, tmp_path):
    records = request.getfixturevalue(fixture)
    common = records.common
    if place == "the-repository-moved":
        moved = tmp_path / "moved-repository"
        os.rename(records.repo, moved)
        common = os.path.realpath(moved / ".git")
    else:
        shutil.rmtree(_PLACES[place](records))

    lines = _lib("segment_summary").of_repository(common)["lines"]

    told: dict[str, set[str]] = {}
    for line in lines:
        told.setdefault(line["line"], set()).add(line["state"])
    assert told == {name: {_STATES[letter] for letter in group} for name, group in zip(_LINES, states.split())}
    # An absent step log is what its own none line tells; every other source of a none line reads.
    told_absent = [(line["line"], source) for line in lines if line["state"] == "none" for source in line["sources"] if not _reads(source)]
    assert [where for where in told_absent if where != ("step-log", str(records.log)) or os.path.lexists(records.log)] == []


# ---------------------------------------------------------------------------
# The step log, where it holds no entry
# ---------------------------------------------------------------------------


def _pin_holds(records, **fields) -> None:
    pin = json.loads(records.pins[0].read_bytes())
    records.pins[0].write_text(json.dumps({**pin, **fields}), encoding="utf-8")


def _stopped_before_its_pin(records) -> None:
    records.launch(THIRD, 3, stops="pin")
    records.listing(THIRD).unlink()


# Each change to two launches that left no step log, and the line of the step log then.
_TOLD_THEN = {
    "pin-copy-1-absent": (lambda r: r.pins[0].unlink(), lambda r: [_line(f"unreadable: it is absent, {_NOT_KNOWN}", r.pins[0])]),
    "pin-copy-1-holding-no-pin": (
        lambda r: r.pins[0].write_bytes(b"sample words\n"),
        lambda r: [
            _line(
                f"unreadable: it holds no pin UCG reads, which names the common dir it serves, a state root and a manifest, {_NOT_KNOWN}",
                r.pins[0],
            )
        ],
    ),
    "pin-copy-1-serving-another-common-dir": (
        lambda r: _pin_holds(r, common_dir="/sample/another/.git"),
        lambda r: [_line(f"unreadable: it serves another git common dir, {_NOT_KNOWN}", r.pins[0])],
    ),
    "the-state-root-gone": (lambda r: shutil.rmtree(r.pins[1].parent.parent), lambda r: [_line(f"unreadable: it is absent, {_NOT_KNOWN}", r.pins[1].parent.parent)]),
    "the-segments-folder-gone": (lambda r: shutil.rmtree(r.segments), lambda r: [_line(f"unreadable: it is absent, {_NOT_KNOWN}", r.segments)]),
    "a-segment-folder-gone": (lambda r: shutil.rmtree(r.record(FIRST).parent), lambda r: [_line(f"unreadable: it is absent, {_NOT_KNOWN}", r.record(FIRST).parent)]),
    "a-segment-only-pin-copy-1-names": (
        lambda r: _pin_holds(r, segment=THIRD),
        lambda r: [_line(f"unreadable: it is absent, {_NOT_KNOWN}", r.record(THIRD).parent)],
    ),
    "a-segment-record-gone": (lambda r: r.record(FIRST).unlink(), lambda r: [_line(f"unreadable: it is absent, {_NOT_KNOWN}", r.record(FIRST))]),
    "an-empty-segment-folder": (
        lambda r: r.record(THIRD).parent.mkdir(),
        lambda r: [_line(f"unreadable: it is absent, {_NOT_KNOWN}", r.record(THIRD))],
    ),
    "a-listing-its-record-names-gone": (
        lambda r: r.listing(FIRST).unlink(),
        lambda r: [_line(f"unreadable: it is absent, {_NOT_KNOWN}", r.listing(FIRST))],
    ),
    "the-listing-of-a-launch-stopped-before-its-pin-gone": (
        _stopped_before_its_pin,
        lambda r: [_line(f"unreadable: it is absent, {_NOT_KNOWN}", r.listing(THIRD))],
    ),
    "the-common-dir-pin-history-copy-gone": (
        lambda r: r.histories[0].unlink(),
        lambda r: [_line(f"unreadable: it is absent, {_NOT_KNOWN}", r.histories[0])],
    ),
    "the-state-root-pin-history-copy-gone": (
        lambda r: r.histories[1].unlink(),
        lambda r: [_line(f"unreadable: it is absent, {_NOT_KNOWN}", r.histories[1])],
    ),
    "a-pin-history-copy-that-does-not-read": (
        lambda r: _damage(r.histories[1], "damaged"),
        lambda r: [_line(f"unreadable: {_NOT_WHOLE}, {_NOT_KNOWN}", r.histories[1])],
    ),
    "the-ruling-entry-of-a-pin-break": (lambda r: r.pin_break(3), lambda r: [_line(_SHOWN, r.log, r.histories[0])]),
    "the-opt-in-entry-of-a-broken-state-ruling": (
        lambda r: r.launch(THIRD, 3, opt_in=["sample-entry"]),
        lambda r: [_line(_SHOWN, r.log, r.histories[0])],
    ),
}


@pytest.mark.parametrize("change", _TOLD_THEN)
def test_an_absent_step_log_beside_a_place_that_does_not_read(change, records):
    """Whether it held an entry is not known where a place a record that would show one stands in does not read; a
    pin-history entry that a launch took from a step-log entry shows one."""
    records.launch(FIRST, 1, reason="first-launch")
    records.launch(SECOND, 2)
    made, told = _TOLD_THEN[change]
    made(records)
    assert _section(records, "step-log") == told(records)


def _stopped_before_its_listing(records) -> None:
    fields = {key: value for key, value in summary_records.FIELDS.items() if key in ("start_path", "real_path", "version")}
    summary_records.library().launch_steps.write_segment_record(records.common, THIRD, [{"entry": "interpreter", **fields}])


@pytest.mark.parametrize(
    "change",
    [
        pytest.param(lambda records: records.rearm(3), id="control-the-ruling-entry-of-a-re-arm"),
        pytest.param(_stopped_before_its_listing, id="control-a-launch-stopped-before-its-listing"),
    ],
)
def test_a_record_that_shows_no_entry_of_the_step_log(change, records):
    """A re-arm's ruling is the word typed at its terminal, and a launch stopped before its listing wrote none."""
    records.launch(FIRST, 1, reason="first-launch")
    records.launch(SECOND, 2)
    change(records)
    [told] = _section(records, "step-log")
    assert told.rpartition(" [")[0] == f"- {_NOTHING}"


# ---------------------------------------------------------------------------
# The last completed launch before the segment
# ---------------------------------------------------------------------------


def _three_launches(records) -> None:
    """The second segment re-armed too, so each copy names it twice."""
    records.launch(FIRST, 1, reason="first-launch", git="/opt/one/git")
    records.launch(SECOND, 2, git="/opt/two/git")
    records.rearm(3)
    records.launch(THIRD, 4, git="/opt/three/git")


def _two_launches(records) -> None:
    records.launch(FIRST, 1, reason="first-launch")
    records.launch(SECOND, 2)


def _kept(records) -> None:
    records.launch(FIRST, 1, reason="first-launch")
    records.launch(SECOND, 2, opt_in=["sample-entry"], keeps=True)


def _lines_of(case: str, r) -> list[str]:
    """The lines of the changed paths, by the case."""
    named = f"a pin-history copy names {{}}, {_untold(THIRD if case.startswith('the-last') else SECOND)}"
    unread = f"a pin-history copy does not read, and no segment record that reads holds a completed launch before the one of {SECOND}"
    return {
        "the-last-completed-launch-folder-gone": [_line(f"unreadable: it is absent, and {named.format(SECOND)}", r.record(SECOND).parent, *r.histories)],
        "the-last-completed-launch-record-gone": [_line(f"unreadable: it is absent, and {named.format(SECOND)}", r.record(SECOND), *r.histories)],
        "the-only-earlier-launch-folder-gone": [_line(f"unreadable: it is absent, and {named.format(FIRST)}", r.record(FIRST).parent, *r.histories)],
        "its-record-gone-beside-one-pin-history-copy": [_line(f"unreadable: it is absent, and {named.format(FIRST)}", r.record(FIRST), r.histories[1])],
        "its-record-gone-beside-no-pin-history-copy-that-reads": [
            *(_line("unreadable: it is absent", path) for path in r.histories),
            _line(f"unreadable: it is absent, and a pin-history copy does not read, {_untold(SECOND)}", r.record(FIRST), *r.histories),
        ],
        "no-completed-launch-beside-a-pin-history-copy-that-does-not-read": [
            _line("unreadable: it is absent", r.histories[1]),
            _line(f"unreadable: {unread}, {_untold(SECOND)}", r.segments, r.histories[1]),
        ],
        "a-segment-no-pin-history-copy-names": [
            _line("unreadable: it is absent", r.record(_MIDDLE)),
            _line(f"none: no pin-history copy names {_MIDDLE}, so its launch never pinned, and it is no launch to compare with", *r.histories),
            _line(f"none changed since the launch of {FIRST}", r.record(FIRST), r.record(SECOND)),
        ],
        "the-folder-of-a-launch-a-kept-copy-names-gone": [
            _line(f"unreadable: it is absent, and {named.format(FIRST)}", r.record(FIRST).parent, *r.kept(SECOND))
        ],
        "the-kept-copies-gone-too": [
            *(_line("unreadable: it is absent", path) for path in r.kept(SECOND)),
            _line(f"unreadable: {unread}, {_untold(SECOND)}", r.segments, *r.kept(SECOND)),
        ],
        "control-a-launch-a-kept-copy-names": [_line(f"none changed since the launch of {FIRST}", r.record(FIRST), r.record(SECOND))],
        "a-segment-no-copy-names-before-one-that-cannot-be-told": [
            _line("unreadable: it is absent", r.record(_MIDDLE)),
            _line(f"unreadable: it is absent, and {named.format(FIRST)}", r.record(FIRST), *r.histories),
        ],
        "an-opt-in-entry-that-kept-no-copy": [
            _line(f"none: no launch before the one of {SECOND} completed, so there is nothing to compare with", r.segments, *r.histories)
        ],
    }[case]


def _a_segment_no_copy_names(records) -> None:
    records.launch(FIRST, 1, reason="first-launch")
    records.launch(_MIDDLE, 2, stops="pin")
    records.launch(SECOND, 3)
    records.record(_MIDDLE).unlink()


def _no_completed_launch(records) -> None:
    records.launch(FIRST, 1, reason="first-launch", stops="launch")
    records.launch(SECOND, 2)
    records.histories[1].unlink()


def _kept_no_copy(records) -> None:
    """An opt-in entry whose launch found neither copy, so it kept none, and two that name no copy a launch keeps: one
    whose hashes are no object, and one that names no segment."""
    records.launch(FIRST, 1, reason="first-launch", stops="launch")
    records.launch(SECOND, 2)
    opt_in = {"class": "opt-in", "reason": "broken-state-ruling", "entries": [], "segment": SECOND, "written_at": at(3)}
    kept = {"old_copy_hashes": {"pin-history-copy": None, "pin-history": None}}
    named = {key: value for key, value in opt_in.items() if key != "segment"}
    held = [{**opt_in, **kept}, {**opt_in, "old_copy_hashes": ["sample"]}, {**named, "old_copy_hashes": {"pin-history": "sample"}}]
    for path in records.histories:
        records.append(path, *held)
    entry_hash = summary_records.library().pin_common.entry_hash
    records.append(records.record(), {"entry": "sample-carrier", "pin_history_hashes": [entry_hash({"schema": 1, **entry}) for entry in held]})


# Each case: the records, then what is taken away.
_WALKS = {
    "the-last-completed-launch-folder-gone": (_three_launches, lambda r: shutil.rmtree(r.record(SECOND).parent)),
    "the-last-completed-launch-record-gone": (_three_launches, lambda r: r.record(SECOND).unlink()),
    "the-only-earlier-launch-folder-gone": (_two_launches, lambda r: shutil.rmtree(r.record(FIRST).parent)),
    "its-record-gone-beside-one-pin-history-copy": (_two_launches, lambda r: [r.record(FIRST).unlink(), r.histories[0].unlink()]),
    "its-record-gone-beside-no-pin-history-copy-that-reads": (
        _two_launches,
        lambda r: [r.record(FIRST).unlink(), *(path.unlink() for path in r.histories)],
    ),
    "no-completed-launch-beside-a-pin-history-copy-that-does-not-read": (_no_completed_launch, lambda r: None),
    "a-segment-no-pin-history-copy-names": (_a_segment_no_copy_names, lambda r: None),
    "the-folder-of-a-launch-a-kept-copy-names-gone": (_kept, lambda r: shutil.rmtree(r.record(FIRST).parent)),
    "the-kept-copies-gone-too": (_kept, lambda r: [shutil.rmtree(r.record(FIRST).parent), *(path.unlink() for path in r.kept(SECOND))]),
    "control-a-launch-a-kept-copy-names": (_kept, lambda r: None),
    "a-segment-no-copy-names-before-one-that-cannot-be-told": (_a_segment_no_copy_names, lambda r: r.record(FIRST).unlink()),
    "an-opt-in-entry-that-kept-no-copy": (_kept_no_copy, lambda r: None),
}


@pytest.mark.parametrize("case", _WALKS)
def test_the_last_completed_launch_before_the_segment(case, records):
    """Each earlier segment whose folder is there or that a pin-history copy names, the latest first. One whose record
    does not read and that a copy names, or met while a copy does not read, leaves the baseline not known; one no copy
    names never pinned, and the walk goes on past it."""
    made, taken = _WALKS[case]
    made(records)
    taken(records)
    assert _section(records, "recorded-paths") == _lines_of(case, records)


@pytest.mark.parametrize("names", ["the-pin-history", "control-pin-copy-1"])
def test_a_later_segment_one_record_names_is_named(names, with_decisions):
    """Its folder is gone, and the other record that names it does not read."""
    if names == "the-pin-history":
        with_decisions.pins[0].write_bytes(b"sample words\n")
    else:
        for path in with_decisions.histories:
            path.unlink()
    shutil.rmtree(with_decisions.record(SECOND).parent)
    assert _section(with_decisions, "segment") == [
        _line("unreadable: it is absent", with_decisions.record(SECOND)),
        *_saved_after(with_decisions, FIRST, _NO_CHANGE.format(FIRST)),
    ]


# ---------------------------------------------------------------------------
# Where the step-log entries since the last pin start
# ---------------------------------------------------------------------------

_MOVED_BACK = "listed since an earlier pin, for the records of a later one do not all stand"


def _without_its_last_line(path: Path) -> None:
    path.write_bytes(b"".join(path.read_bytes().splitlines(keepends=True)[:-1]))


# What pinned last, and the record of that pin that is gone, None in a control.
_LAST_PINS = {
    "one-pin-history-copy-after-a-re-arm": ("rearm", lambda r: r.histories[1]),
    "the-last-line-of-a-listing": ("pin_break", lambda r: r.listing()),
    "the-line-that-closes-a-pin-break": ("pin_break", lambda r: r.record()),
    "control-every-record-of-a-re-arm-stands": ("rearm", None),
    "control-every-record-of-a-pin-break-stands": ("pin_break", None),
}


@pytest.mark.parametrize("case", _LAST_PINS)
def test_a_start_moved_back_is_said_on_the_first_entry(case, records):
    pins, gone = _LAST_PINS[case]
    records.launch(FIRST, 1, reason="first-launch")
    records.decision(2)
    getattr(records, pins)(3)
    records.decision(4)
    if gone is not None:
        _without_its_last_line(gone(records))
    told = _section(records, "step-log")
    listed = [re.search(r"written_at: (\S+);", line)[1] for line in told]
    assert listed == ([at(4)] if gone is None else [at(2), at(4)])
    assert [_MOVED_BACK in line for line in told] == ([False] if gone is None else [True, False])


def test_a_listing_that_counts_below_zero_names_no_place_to_start_from(records):
    """No script writes such a count: the entries before the last pin are listed then, never the ones a count from the end
    would leave."""
    records.decision(1)
    records.decision(2)
    records.launch(FIRST, 3, reason="first-launch")
    lib = summary_records.library()
    held = json.loads(records.listing().read_bytes())
    below = {**held, "to": -1}
    records.listing().write_bytes(lib.record_io.encode_line(below))
    old, new = (lib.pin_common.entry_hash(entry).encode("ascii") for entry in (held, below))
    launched = records.record().read_bytes()
    assert launched.count(old) == 1
    records.record().write_bytes(launched.replace(old, new))
    told = _section(records, "step-log")
    assert told[0].startswith("- unreadable: ") and "so every entry of the step log is listed" in told[0]
    assert [re.search(r"written_at: (\S+);", line)[1] for line in told[1:]] == [at(1), at(2)]
    assert lib.launch_steps.step_log_since(records.common, FIRST)[0] == 0


@pytest.mark.parametrize("carried", [[{}], [["sample"]], [7], [None]], ids=["an-object", "a-list", "a-number", "null"])
def test_a_re_arm_that_carries_no_text_completed_no_pin(carried, records):
    """Every reader of the listings takes the launch's, the last pin the records show, and none raises."""
    records.decision(1)
    records.launch(FIRST, 2, reason="first-launch")
    records.decision(3)
    launched = json.loads(records.listing().read_bytes())
    lib = summary_records.library()
    records.append(records.listing(), {**launched, "to": 2})
    later = lib.pin_common.entry_hash(json.loads(records.listing().read_bytes().splitlines()[-1]))
    records.append(records.record(), {"entry": "rearm", "step_log_listing_digest": later, "pin_history_hashes": carried})
    assert lib.launch_steps.completed_listings(records.common, FIRST) == {lib.pin_common.entry_hash(launched)}
    assert lib.launch_steps.step_log_since(records.common, FIRST)[0] == 1
    [line] = _section(records, "step-log")
    assert f"written_at: {at(3)};" in line and _MOVED_BACK in line


# ---------------------------------------------------------------------------
# The boundary pass
# ---------------------------------------------------------------------------

# What a launch's record holds where the hashes of the step-log entries it consumed belong, from the hash it wrote.
_CONSUMED = {
    "control-the-hash-it-wrote": lambda consumed: [consumed],
    "an-object": lambda consumed: [{"sample": consumed}],
    "a-list": lambda consumed: [[consumed]],
    "a-number": lambda consumed: [7],
    "null": lambda consumed: [None],
    "a-number-beside-the-hash": lambda consumed: [consumed, 7],
}


@pytest.mark.parametrize("held", list(_CONSUMED))
def test_a_list_of_consumed_hashes_that_does_not_read_is_named(held, records):
    """A declaration added to the step log by hand, which no `boundary` entry backs, is told from those hashes alone. The
    launch entry is named then, never an error of Python's, nor the step log as if it had lost an entry."""
    lib = summary_records.library()
    records.launch(FIRST, 1, reason="first-launch")
    records.append(records.log, {"schema": 1, "entry": lib.launch_steps.BOUNDARY_DECLARATION})
    declared = lib.pin_common.entry_hash(json.loads(records.log.read_bytes()))
    records.launch(SECOND, 2, consumed=_CONSUMED[held](declared))
    said = {
        True: [_line(f"no time was recorded: the declaration that opened {SECOND} was added to the step log by hand", records.log, records.record())],
        False: [
            _line(
                f"unreadable: its launch entry's list of consumed hashes does not read, so whether a declaration opened {SECOND} is not known",
                records.record(),
            )
        ],
    }
    assert _section(records, "boundary-pass") == said[held.startswith("control")]


# ---------------------------------------------------------------------------
# Pin breaks and re-arms, the repository line
# ---------------------------------------------------------------------------


def test_no_pin_break_and_no_re_arm_is_told_from_the_segment_record_alone(records):
    """A re-arm that wrote no pin, and a pin break stopped before its ruling entry, stand in it alone."""
    records.launch(FIRST, 1, reason="first-launch")
    _damage(records.record(), "of-a-newer-schema")
    newer = "a newer UCG release wrote this record (schema 2; this release reads schema 1 and lower): install that release or a later one"
    assert _section(records, "breaks-and-re-arms") == [_line(f"unreadable: {newer}", records.record())]
    lines = _lib("segment_summary").break_and_rearm_lines(records.common, _MIDDLE)
    assert _lib("segment_summary").rendered_lines(lines) == [_line("unreadable: it is absent", records.record(_MIDDLE))]


@pytest.mark.parametrize("rulings", [pytest.param(2, id="control-two-ruling-entries")])
def test_an_entry_that_carries_ruling_entries_has_a_line_for_each(rulings, records):
    records.launch(FIRST, 1, reason="first-launch")
    lib = summary_records.library()
    held = [{"schema": 1, "class": "ruling", "reason": "pin-break", "segment": FIRST, "new_pin_digest": summary_records.digest(70 + n)} for n in range(rulings)]
    for path in records.histories:
        records.append(path, *held)
    carried = [lib.pin_common.entry_hash(entry) for entry in held]
    lib.launch_steps.write_segment_record(records.common, FIRST, [{"entry": "pin-break", "written_at": at(2), "pin_history_hashes": carried}])
    told = _section(records, "breaks-and-re-arms")
    assert [re.search(r"new_pin_digest: (\w+);", line)[1] for line in told] == [summary_records.digest(70 + n) for n in range(rulings)]


def test_a_folder_that_is_absent_reads_unreadable(tmp_path):
    folder = Path(os.path.realpath(tmp_path)) / "sample-folder"
    summary = _lib("segment_summary").of_folder(folder)
    assert summary["pinned"] is False
    assert _lib("segment_summary").rendered_lines(summary["lines"]) == [
        _line("unreadable: it is absent, so whether this folder lies in a git repository UCG reads is not known", folder)
    ]


# ---------------------------------------------------------------------------
# A pipe where a record stands
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("place", ["the-run-history-chain", "a-segment-record", "a-segment-record-beside-a-folder-of-another-name"])
def test_a_pipe_where_a_pin_witness_is_read(place, records):
    """With no pin copy and no pin-history copy, the reading of whether a launch pinned the repository opens the chain
    and each segment record: what is no regular file is a witness that cannot be read. A folder whose name no record
    path takes holds none."""
    records.launch(FIRST, 1, reason="first-launch")
    for path in [*records.pins, *records.histories]:
        path.unlink()
    if place.endswith("another-name"):
        (records.segments / ".sample-folder").mkdir()
    pipe = records.path("run-history") if place == "the-run-history-chain" else records.record()
    pipe.unlink(missing_ok=True)
    os.mkfifo(pipe)
    with summary_records.within(30):
        summary = _summary(records)
    assert summary["pinned"] is True
    assert tuple(dict.fromkeys(line["line"] for line in summary["lines"])) == _LINES


@pytest.mark.parametrize("case", ["a-pipe-at-pin-copy-1", "the-state-root-gone", "the-repository-folder-moved"])
def test_the_scripts_say_what_is_not_known_on_a_launched_repository(case, launch_repository, tmp_path):
    """On a repository a real launch pinned, with two decisions after it. The view is started outside the repository:
    every kernel script's own start-up check reads pin copy 1 of the working folder's repository."""
    from launched_run import _Pinned
    from test_resolve_write import _by_hand

    pinned = _Pinned(launch_repository, tmp_path, summary_records.installed(launch_repository, "9.0.0"))
    _by_hand(pinned, "".join(json.dumps(entry) + "\n" for entry in summary_records.LATER_DECISIONS))
    common = os.path.realpath(pinned.repo / ".git")
    script, words, cwd = pinned.script.with_name("boundary_summary.py"), [], pinned.repo
    if case == "a-pipe-at-pin-copy-1":
        pin = Path(common) / "ucg" / "pin.json"
        pin.unlink()
        os.mkfifo(pin)
        impl = pinned.repo / "_bmad-output" / "implementation-artifacts"
        impl.mkdir(parents=True, exist_ok=True)
        script, words, cwd = script.with_name("status_render.py"), ["--impl-artifacts", str(impl), "--repo", str(pinned.repo)], tmp_path
        expected = [_line("unreadable: it is no regular file", pin), *[_line(_UNPLACED, pin)] * len(_LINES)]
    elif case == "the-state-root-gone":
        root = _lib("ucg_records").state_root(common)
        shutil.rmtree(root)
        expected = [_line(f"unreadable: it is absent, {_NOT_KNOWN}", root)]
    else:
        moved = tmp_path / "moved-repository"
        os.rename(pinned.repo, moved)
        script, cwd = moved / script.relative_to(pinned.repo), moved
        expected = [_line(f"unreadable: it serves another git common dir, {_NOT_KNOWN}", Path(os.path.realpath(moved / ".git")) / "ucg" / "pin.json")]

    done = subprocess.run([pinned.start, *summary_records.KERNEL_FLAGS, str(script), *words], cwd=cwd, env=pinned.env, capture_output=True, text=True, timeout=90)

    assert (done.returncode, done.stderr) == (0, "")
    told = [line for line in done.stdout.partition("## Boundary summary\n")[2].partition("\n## Runs\n")[0].splitlines() if line.startswith("- ")]
    assert [line for line in told if line in expected] == expected
    assert not [line for line in told if line.startswith(("- none", "- n/a"))]
