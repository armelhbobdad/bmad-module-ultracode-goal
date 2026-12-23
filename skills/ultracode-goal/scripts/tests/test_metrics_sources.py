#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the minimum length of a segment, which `lib/metrics_sources.py` holds by release.

- `test_minimum_gated_stories_per_segment`: the table's row for release 9.0.0,
  the row the reader takes for each kind of version, and the number a segment
  launch records, shown with a copy of the kernel whose table holds others;
  `preflight_check.py` binds no name to the number of release 9.0.0.

Every name, key and value is invented, but for the release and its minimum.

Stdlib + pytest only.
"""

from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest

import summary_records
from launched_run import _records

_ROW = '"9.0.0": 3,\n'
# A table of three rows, out of order, no two of them the same.
_ROWS = {"9.10.0": 9, "9.0.0": 3, "9.2.1": 5}
# The version read, and the minimum the reader gives of that table.
_READ = {
    "the-first-rows-own-release": ("9.0.0", 3),
    "a-release-between-two-rows": ("9.2.0", 3),
    "a-later-rows-own-release": ("9.2.1", 5),
    "one-below-the-last-row": ("9.9.9", 5),
    "the-last-rows-own-release": ("9.10.0", 9),
    "past-the-last-row": ("10.0.0", 9),
    "a-pre-release-of-a-later-row": ("9.2.1-rc.1", 5),
    "a-build-of-a-later-row": ("9.10.0+sample.7", 9),
    "a-version-earlier-than-the-first-row": ("8.1.3", 3),
    "a-pre-release-earlier-than-the-first-row": ("8.9.9-next.4", 3),
    "no-release": ("0.0.0-", 3),
    "no-text": ("", 3),
    "no-version": (None, 3),
    "a-number": (9, 3),
}
# What a segment launch records: the rows a copy's table holds, the release of UCG the copy is, and the minimum.
_LAUNCHED = {
    "launch-with-one-row": ('"9.0.0": 7,\n', "9.0.0", 7),
    "launch-between-two-rows": ('"9.0.0": 7,\n    "9.2.0": 8,\n', "9.1.4", 7),
    "launch-at-a-later-row": ('"9.0.0": 7,\n    "9.2.0": 8,\n', "9.2.0", 8),
    "launch-before-the-first-row": ('"9.0.0": 7,\n    "9.2.0": 8,\n', "8.1.3", 7),
}


def _table():
    """The table's module, loaded inside a test's body."""
    _records()
    from lib import metrics_sources

    return metrics_sources


@pytest.mark.parametrize("case", ["the-table", *_READ, *_LAUNCHED])
def test_minimum_gated_stories_per_segment(case, launch_repository, monkeypatch, tmp_path):
    table = _table()
    if case == "the-table":
        assert table.MINIMUM_GATED_STORIES["9.0.0"] == 3
        assert table.minimum_gated_stories("9.0.0") == 3
        assert all(table.release(name) is not None for name in table.MINIMUM_GATED_STORIES)
        # No name of preflight's own is bound to that number, read or not.
        assert [name for name, value in vars(importlib.import_module("preflight_check")).items() if value == 3] == []
        return
    if case in _READ:
        version, minimum = _READ[case]
        monkeypatch.setattr(table, "MINIMUM_GATED_STORIES", dict(_ROWS))
        assert table.minimum_gated_stories(version) == minimum
        return
    rows, version, minimum = _LAUNCHED[case]
    scripts = summary_records.installed(launch_repository, version)
    module = scripts / "lib" / "metrics_sources.py"
    text = module.read_text(encoding="utf-8")
    assert text.count(_ROW) == 1, "the table no longer holds its first row on a line of its own"
    module.write_text(text.replace(_ROW, rows), encoding="utf-8")
    done = launch_repository.run(script=scripts / "preflight_check.py")
    assert done.returncode == 0, done.stderr
    [launch] = [entry for entry in _launched(launch_repository) if entry["entry"] == "launch"]
    assert launch["minimum_gated_stories"] == minimum


def _launched(fixture) -> list[dict]:
    """Every entry of the one segment record there is."""
    [record] = fixture.state_base.glob("repos/*/segments/*/segment.jsonl")
    return [json.loads(line) for line in Path(record).read_text(encoding="utf-8").splitlines()]
