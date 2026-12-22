#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests that the guard and the library tell the same last story of a run from its tip records.

The guard refuses an operator's decision in the middle of a story, and reads the
run's tip records itself for it (`_run_entries` and `_unclosed_story`); a
boundary declaration, a story start and the end of a run read them through
`lib/ucg_records.py` (`run_entries` and `previous_story`).

- `test_the_last_story_of_a_run`: one parameter per state of the records, asked
  of both. A start that a record that did not read stopped is none of the run's
  stories, for either.

The records are written as the kernel writes them (`run_history.py`). Every name,
key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_TESTS = _SCRIPTS / "tests"
_FIRST, _SECOND = "61-1-sample-story", "61-2-sample-story"
_AT = "2026-01-02T00:00:00Z"


def _helper(name: str):
    if str(_TESTS) not in sys.path:
        sys.path.insert(0, str(_TESTS))
    return __import__(name)


class _Records:
    """One repository, the run launched there, and the tip record of its segment, written by hand."""

    def __init__(self, folder: Path):
        self.library, self.guard = _helper("run_history").library(), _helper("run_history").guard()
        self.runs = _helper("run_history").Runs(folder)
        self.common_dir, self.run = self.runs.common_dir, self.runs.launch(_AT)

    def tip(self, segment: str | None = None) -> Path:
        return self.library.record_path("tip-record", self.common_dir, segment_id=segment or self.run["segment"])

    def entry(self, entry: dict, segment: str | None = None) -> None:
        self.runs._append(self.tip(segment), {"run_id": self.run["run_id"], "written_at": _AT, **entry})

    def start(self, story: str, stop: object = None, rounds: object = None) -> None:
        """A story start of `story` that recorded the stop `stop` and holds `rounds` of the count of failed rounds."""
        self.entry({"entry": "story-start", "story": story, "story_outcome": None, "failed_rounds": rounds, "failed_round_stop": stop})

    def of_the_library(self) -> str | None:
        return self.library.previous_story(self.library.run_entries(self.common_dir, self.run), "no-story")

    def of_the_guard(self) -> str | None:
        return self.guard._unclosed_story(self.guard._run_entries(str(self.common_dir), self.run))


_COUNTED = {"fix_round": None, "count": 0, "counted": False, "repeat": False, "gate_starts": 0, "resets": 0}
_UNREAD = {"reason": "unreadable-record", "limit": 3, "record": "/sample/step-log.jsonl"}


def _stopped_after_a_story(records: _Records) -> None:
    records.start(_FIRST, rounds=_COUNTED)
    records.start(_SECOND, stop=_UNREAD)


def _stopped_alone(records: _Records) -> None:
    records.start(_SECOND, stop=_UNREAD)


def _stopped_twice(records: _Records) -> None:
    _stopped_after_a_story(records)
    records.start(_SECOND, stop=_UNREAD)


def _stopped_in_a_later_segment(records: _Records) -> None:
    records.start(_FIRST, rounds=_COUNTED)
    stopped = {"entry": "story-start", "story": _SECOND, "story_outcome": None, "failed_rounds": None, "failed_round_stop": _UNREAD}
    records.entry(stopped, "seg-20270101T000000Z")


def _stopped_and_started_again(records: _Records) -> None:
    _stopped_after_a_story(records)
    records.start(_SECOND, rounds=_COUNTED)


def _stopped_at_the_limit(records: _Records) -> None:
    records.start(_FIRST, rounds=_COUNTED)
    records.start(_SECOND, stop={"reason": "limit", "limit": 3, "record": None}, rounds={**_COUNTED, "count": 3})


# Each state of the run's records, and the run's last story that has no outcome on record.
_STATES = {
    "a-start-an-unreadable-record-stopped-after-a-story": (_stopped_after_a_story, _FIRST),
    "a-start-an-unreadable-record-stopped-alone": (_stopped_alone, None),
    "two-starts-an-unreadable-record-stopped": (_stopped_twice, _FIRST),
    "a-start-an-unreadable-record-stopped-in-a-later-segment": (_stopped_in_a_later_segment, _FIRST),
    "a-stopped-story-started-again": (_stopped_and_started_again, _SECOND),
    "a-start-the-limit-stopped": (_stopped_at_the_limit, _SECOND),
}


@pytest.mark.parametrize("state", list(_STATES))
def test_the_last_story_of_a_run(state, tmp_path, monkeypatch):
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "state"))
    records = _Records(tmp_path)
    build, story = _STATES[state]
    build(records)
    assert (records.of_the_library(), records.of_the_guard()) == (story, story)
