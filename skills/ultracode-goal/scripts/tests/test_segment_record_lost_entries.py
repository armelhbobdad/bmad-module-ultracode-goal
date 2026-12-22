#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the boundary summary beside a segment record that lost entries, or that does not read
(`lib/segment_summary.py`).

- A segment record that is there but lost entries reads `unreadable` in each section that rests on it, where a
  pin-history copy, a pin copy or the launch's plan-row record shows one it no longer holds: the current segment's, an
  earlier one's, and the one of a re-arm that wrote no pin.
- Where a later segment's record does not read, each section that speaks of the segment before it names that segment.

Every value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
if str(_TESTS) not in sys.path:
    sys.path.insert(0, str(_TESTS))

import summary_records
from summary_records import FIRST, SECOND, THIRD, at
from test_boundary_summary import _LINES, _damage, _lib, _line, _section, _summary
from test_boundary_summary_not_known import _NOT_KNOWN, _pin_holds, _three_launches, _two_launches, _untold


@pytest.fixture
def records(tmp_path, monkeypatch):
    """A repository whose records the test writes."""
    return summary_records.Records(tmp_path, monkeypatch)


@pytest.fixture
def with_decisions(records):
    """Two launches, a remediation commit, a pin break and a re-arm, and a decision before each launch and after."""
    summary_records.everything(records)
    return records


# ---------------------------------------------------------------------------
# A segment record that is there and lost entries
# ---------------------------------------------------------------------------

_LOST = "it no longer holds an entry another record shows that it held"
_EVERY = "so where the last pin stands is not known and every entry of the step log is listed"
_BREAKS = "had a pin break or a re-arm that is not listed is not known"


def _keep_lines(path: Path, count: int) -> None:
    """The first `count` lines of the log at `path`, alone."""
    path.write_bytes(b"".join(path.read_bytes().splitlines(keepends=True)[:count]))


@pytest.mark.parametrize("left", [0, 2], ids=["no-entry-left", "its-first-entries-left"])
def test_the_current_segment_record_that_lost_its_entries(left, with_decisions):
    """The launch of the segment is in both pin-history copies, and its pin in both pin copies: the record held the
    entries written before them."""
    records = with_decisions
    record, shown = records.record(), (*records.histories, *records.pins)
    _keep_lines(record, left)
    told = {name: _section(records, name) for name in _LINES}
    assert told["segment"] == [_line(f"unreadable: {_LOST}, so whether the launch of {SECOND} completed is not known", record, *shown)]
    assert [line.partition(";")[0] for line in told["pin-history"]] == ["- class: launch", "- class: ruling", "- class: ruling"]
    assert told["step-log"][0] == _line(f"unreadable: {_LOST}, {_EVERY}", record)
    assert [re.search(r'answer: "([^\\]+)', line)[1] for line in told["step-log"][1:]] == [
        "Before the first launch.",
        "Before the second launch.",
        "After the re-arm.",
    ]
    assert told["breaks-and-re-arms"][0] == _line(f"unreadable: {_LOST}, so whether {SECOND} {_BREAKS}", record, *shown)
    assert [re.match(r"- entry: unreadable; reason: ([\w-]+);", line)[1] for line in told["breaks-and-re-arms"][1:]] == ["pin-break", "hooks-rearmed"]
    assert told["recorded-paths"] == [_line(f"unreadable: {_LOST}, so what {SECOND} recorded last is not known", record, *shown)]
    assert told["boundary-pass"] == [_line(f"unreadable: {_LOST}, so when the launch of {SECOND} completed is not known", record, *shown)]


def _plan_rows(records, segment: str) -> Path:
    """The plan-row record the launch of `segment` writes after the first entries of its record."""
    path = records.path("segment-record", segment_id=segment, name="plan-rows-launch")
    records.append(path, {"entry": "plan-rows", "point": "launch", "epic": "61", "segment": segment, "rows": []})
    return path


# Each record that alone shows what the current segment's record held, and the change that leaves it alone.
_ONE_WITNESS = {
    "a-pin-history-copy": lambda r: [r.histories[1].unlink(), *(path.unlink() for path in r.pins[1:]), _pin_holds(r, segment=FIRST)],
    "a-pin-copy": lambda r: [path.unlink() for path in [*r.histories, r.pins[1]]],
    "the-plan-row-record": lambda r: [_plan_rows(r, SECOND), *(path.unlink() for path in [*r.histories, r.pins[1]]), _pin_holds(r, segment=FIRST)],
}


@pytest.mark.parametrize("witness", _ONE_WITNESS)
def test_one_record_that_shows_a_lost_entry_is_enough(witness, records):
    _two_launches(records)
    _ONE_WITNESS[witness](records)
    records.record().write_bytes(b"")
    plan = records.path("segment-record", segment_id=SECOND, name="plan-rows-launch")
    shown = {"a-pin-history-copy": records.histories[0], "a-pin-copy": records.pins[0], "the-plan-row-record": plan}[witness]
    known = {
        "segment": f"whether the launch of {SECOND} completed",
        "breaks-and-re-arms": f"whether {SECOND} had a pin break or a re-arm that is not listed",
        "recorded-paths": f"what {SECOND} recorded last",
        "boundary-pass": f"when the launch of {SECOND} completed",
    }
    for name, what in known.items():
        assert _section(records, name)[-1] == _line(f"unreadable: {_LOST}, so {what} is not known", records.record(), shown), name


def test_no_pin_history_entry_beside_a_record_that_lost_its_entries(records):
    """The copies hold none of the segment: with the record that would say whether they lost one, that is not known."""
    _two_launches(records)
    for path in records.histories:
        _keep_lines(path, 1)
    records.record().write_bytes(b"")
    text = f"unreadable: {_LOST}, so whether the pin history held an entry of {SECOND} is not known"
    assert _section(records, "pin-history") == [_line(text, records.record(), *records.pins)]


def test_a_re_arm_that_wrote_no_pin_in_a_record_that_lost_its_entries(records):
    """It stands in the segment record alone, so that there was none is not known, for the current segment and for one
    that ended."""
    records.launch(FIRST, 1, reason="first-launch")
    records.rearm(2, pins=False)
    records.record().write_bytes(b"")
    lost = _line(f"unreadable: {_LOST}, so whether {FIRST} {_BREAKS}", records.record(), *records.histories, *records.pins)
    assert _section(records, "breaks-and-re-arms") == [lost]
    records.launch(SECOND, 3)
    [item] = _lib("segment_summary").break_and_rearm_listing(records.common, [FIRST])
    told = {"segment": FIRST, "unreadable": f"{_LOST}, so whether {FIRST} {_BREAKS}"}
    assert item == {**told, "sources": [str(path) for path in (records.record(FIRST), *records.histories)]}


def test_an_earlier_segment_record_that_lost_its_entries(records):
    """Its launch may be the last completed one, so no older launch is compared with, and none is said not to be there."""
    _three_launches(records)
    records.record(SECOND).write_bytes(b"")
    lost = _line(f"unreadable: {_LOST}, {_untold(THIRD)}", records.record(SECOND), *records.histories)
    assert _section(records, "recorded-paths") == _section(records, "boundary-pass") == [lost]
    records.record(FIRST).write_bytes(b"")
    assert _section(records, "recorded-paths") == [lost]


def test_the_only_earlier_segment_record_that_lost_its_entries(records):
    _two_launches(records)
    records.record(FIRST).write_bytes(b"")
    lost = _line(f"unreadable: {_LOST}, {_untold(SECOND)}", records.record(FIRST), *records.histories)
    assert _section(records, "recorded-paths") == _section(records, "boundary-pass") == [lost]


def test_the_step_log_past_a_segment_record_that_lost_its_entries(records):
    """A launch stopped after the segment it belongs to, whose pin would be the last one: its place is not known."""
    records.decision(1)
    records.launch(FIRST, 2, reason="first-launch")
    records.decision(3)
    records.launch(SECOND, 4)
    records.decision(5)
    records.launch(THIRD, 6, stops="pin")
    records.record(SECOND).write_bytes(b"")
    told = _section(records, "step-log")
    assert told[0] == _line(f"unreadable: {_LOST}, {_EVERY}", records.record(SECOND))
    assert [re.search(r"written_at: (\S+);", line)[1] for line in told[1:]] == [at(1), at(3), at(5)]


def test_an_absent_step_log_beside_a_segment_record_that_lost_its_entries(records):
    """The record would hold the hash of an entry its launch consumed."""
    _two_launches(records)
    records.record(FIRST).write_bytes(b"")
    assert _section(records, "step-log") == [_line(f"unreadable: {_LOST}, {_NOT_KNOWN}", records.record(FIRST))]


# ---------------------------------------------------------------------------
# The segment before one whose record does not read
# ---------------------------------------------------------------------------


def _all_told(records) -> None:
    """Something to list in every section of the first segment, before the launch of the second."""
    records.decision(1)
    records.launch(FIRST, 2, reason="first-launch")
    records.launch(SECOND, 64, consumed=(records.declaration(3),), gh="/opt/sample-tools/bin/gh")
    records.remediation(65, ["sample.txt"])
    records.rearm(66)
    records.decision(67)


def _nothing_told(records) -> None:
    """Nothing to list in any of them."""
    records.launch(FIRST, 1, reason="first-launch")
    records.launch(SECOND, 2)


@pytest.mark.parametrize("held, state", [(_all_told, "read"), (_nothing_told, "none")], ids=["something-to-list", "nothing-to-list"])
@pytest.mark.parametrize("gone", ["its-record-damaged", "its-folder-gone"])
def test_each_section_names_the_segment_before_a_lost_one(gone, held, state, records):
    held(records)
    whole = {name: _section(records, name) for name in _LINES[2:]}
    records.launch(THIRD, 90)
    if gone == "its-record-damaged":
        _damage(records.record(THIRD), "damaged")
    else:
        shutil.rmtree(records.record(THIRD).parent)
    lines = _summary(records)["lines"]
    words = f"this speaks of {SECOND}, the segment before {THIRD}, whose record does not read"
    for name in _LINES[2:]:
        told = [line for line in lines if line["line"] == name and line["state"] != "unreadable"]
        if name == "step-log" and state == "none":
            continue  # it holds no entry, and the record that does not read could show one
        assert told and all(line["state"] == ("read" if name == "pin-history" else state) for line in told), name
        for line in told:
            said = line.get("text", "") + json.dumps(line.get("fields", {})) + "".join(line.get("notes", []))
            assert SECOND in said, (name, line)
        # Where a line names it already, no words are added.
        assert _section(records, name) == [line if SECOND in line.rpartition(" [")[0] else f"; {words} [".join(line.rsplit(" [", 1)) for line in whole[name]]
