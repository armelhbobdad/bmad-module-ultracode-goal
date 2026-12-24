#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the plan-row records a segment launch writes.

- The launch writes the launch plan-row record of the new segment: the story
  rows of the Epic `--epic` names, as `sprint-status.yaml` holds them at the
  launch, and the pin hashes that record.
- When the previous segment has no end plan-row record, the launch writes it,
  with the rows as they stand of the Epic that segment's launch record names,
  which can be another than the new segment's, before the launch record of
  the new segment; when it has one, the launch leaves it as it is. Its seeded
  case shows the order check reporting an end record written after the
  launch record.
- A sprint status that is not UTF-8 stops no launch: the launch's own record
  holds no row, as for one that cannot be read, and the end record it writes
  of the segment before says why it holds none.

Every launch runs on the shared launch fixture, `launch_repository` in
`conftest.py`, started in the kernel start form once a launch has pinned the
repository; a launch whose record writes a test reads in order runs through
the fixture's trace driver. The kernel's modules are loaded inside each test's
body. Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import functools
import json
import sys
import types
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_ROWS = {
    "61-1-sample-story": "done",
    "61-2-sample-second-story": "ready-for-dev",
    "61-3-sample-third-story": "backlog",
}


def _lib():
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from lib import pin_common, record_io, ucg_records

    return types.SimpleNamespace(pin_common=pin_common, record_io=record_io, ucg_records=ucg_records)


@pytest.fixture
def repository(launch_repository, monkeypatch):
    """The shared launch fixture, with this process's state-root base set to the fixture's, starting preflight in the
    kernel start form once a launch has pinned the repository, as the start-time self-check accepts there."""
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(launch_repository.state_base))
    # The launches' stand-in home and Claude Code configuration folder, for what this process resolves itself.
    for variable in ("HOME", "CLAUDE_CONFIG_DIR"):
        monkeypatch.setenv(variable, launch_repository.env[variable])
    launch_repository.run = functools.partial(launch_repository.run, kernel_form=True)
    return launch_repository


def _report(done) -> dict:
    assert done.returncode == 0, f"exit {done.returncode}\n{done.stdout}{done.stderr}"
    return json.loads(done.stdout)


def _path(fixture, kind: str, **parts) -> Path:
    records = _lib().ucg_records
    return records.record_path(kind, records.find_common_dir(fixture.repo), **parts)


def _sprint_status(fixture, rows: dict[str, str]) -> None:
    """Write the sprint status: the Epic's rows, its own and its retrospective's, and another Epic's."""
    lines = ["development_status:", "  epic-61: in-progress"]
    lines += [f"  {story}: {status}" for story, status in rows.items()]
    lines += ["  epic-61-retrospective: optional", "  epic-62: backlog", "  62-1-sample-other-story: backlog"]
    path = fixture.repo / "_bmad-output" / "implementation-artifacts" / "sprint-status.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _rows(rows: dict[str, str]) -> list[dict]:
    return [{"story": story, "status": status} for story, status in rows.items()]


def test_launch_record(repository):
    fixture = repository
    lib = _lib()
    _sprint_status(fixture, _ROWS)

    segment = _report(fixture.run())["launch"]["segment"]

    path = _path(fixture, "segment-record", segment_id=segment, name="plan-rows-launch")
    records = lib.record_io.read_lines(path, schema=1)
    assert len(records) == 1
    record = records[0]
    assert (record["entry"], record["point"], record["epic"], record["segment"]) == ("plan-rows", "launch", "61", segment)
    assert record["rows"] == _rows(_ROWS)
    # The pin hashes the record as the launch wrote it.
    pin = json.loads(_path(fixture, "pin-copy-1").read_bytes())
    hashed = lib.pin_common.manifest(fixture.repo, segment)["inputs"]["plan-row-record"]["sha256"]
    assert pin["manifest"]["plan-row-record"] == hashed
    assert hashed != lib.pin_common.manifest(fixture.repo, "seg-20260101T000000Z")["inputs"]["plan-row-record"]["sha256"]


def _order_problems(calls: list[dict], end: str, launch: str) -> list[str]:
    """What the record writes show wrong: not one end record, not one launch record, or the end record after."""
    paths = [call["path"] for call in calls if call["call"] == "append"]
    problems = [f"{path} written {paths.count(path)} times" for path in (end, launch) if paths.count(path) != 1]
    if not problems and paths.index(end) > paths.index(launch):
        problems.append("the end record was written after the launch record")
    return problems


@pytest.mark.parametrize("case", ["end-record-missing", "end-record-present", "seeded-end-record-after-launch-record"])
def test_missing_end_record_first(case, repository, tmp_path):
    fixture = repository
    record_io = _lib().record_io
    if case == "seeded-end-record-after-launch-record":
        calls = [{"call": "append", "path": "launch.jsonl"}, {"call": "append", "path": "end.jsonl"}]
        assert _order_problems(calls, "end.jsonl", "launch.jsonl") == ["the end record was written after the launch record"]
        return
    _sprint_status(fixture, _ROWS)
    previous = _report(fixture.run())["launch"]["segment"]
    moved = dict(_ROWS, **{"61-2-sample-second-story": "done", "61-3-sample-third-story": "in-progress"})
    _sprint_status(fixture, moved)
    end = _path(fixture, "segment-record", segment_id=previous, name="plan-rows-end")
    kept = None
    if case == "end-record-present":
        record_io.append(end, {"schema": 1, "entry": "plan-rows", "point": "end", "epic": "61", "segment": previous, "rows": _rows(_ROWS)})
        kept = end.read_bytes()
    log = _path(fixture, "step-log")
    log.parent.mkdir(parents=True, exist_ok=True)
    record_io.append(log, {"schema": 1, "entry": "boundary-declaration", "segment": previous, "written_at": record_io.utc_time()})
    trace = tmp_path / "trace.json"

    # Where the end record is missing, the new segment runs another Epic.
    args = ("--epic", "62") if case == "end-record-missing" else ()

    segment = _report(fixture.run(trace=trace, args=args))["launch"]["segment"]

    assert segment != previous
    calls = json.loads(trace.read_text(encoding="utf-8"))
    launch = str(_path(fixture, "segment-record", segment_id=segment, name="plan-rows-launch"))
    if case == "end-record-present":
        assert str(end) not in [call["path"] for call in calls]
        assert end.read_bytes() == kept
        assert [call["path"] for call in calls].count(launch) == 1
        return
    assert _order_problems(calls, str(end), launch) == []
    written = record_io.read_lines(end, schema=1)
    assert len(written) == 1
    assert (written[0]["entry"], written[0]["point"], written[0]["epic"], written[0]["segment"]) == ("plan-rows", "end", "61", previous)
    assert written[0]["rows"] == _rows(moved)
    opened = record_io.read_lines(_path(fixture, "segment-record", segment_id=segment, name="plan-rows-launch"), schema=1)
    assert [(record["epic"], record["rows"]) for record in opened] == [("62", _rows({"62-1-sample-other-story": "backlog"}))]


def test_a_sprint_status_that_is_not_utf8_stops_no_launch(repository):
    fixture, record_io = repository, _lib().record_io
    _sprint_status(fixture, _ROWS)
    previous = _report(fixture.run())["launch"]["segment"]
    path = fixture.repo / "_bmad-output" / "implementation-artifacts" / "sprint-status.yaml"
    path.write_bytes(path.read_bytes() + b"  61-4-sample-\xe9tape: backlog\n")
    log = _path(fixture, "step-log")
    log.parent.mkdir(parents=True, exist_ok=True)
    record_io.append(log, {"schema": 1, "entry": "boundary-declaration", "segment": previous, "written_at": record_io.utc_time()})

    segment = _report(fixture.run())["launch"]["segment"]

    assert segment != previous
    [opened] = record_io.read_lines(_path(fixture, "segment-record", segment_id=segment, name="plan-rows-launch"), schema=1)
    [ended] = record_io.read_lines(_path(fixture, "segment-record", segment_id=previous, name="plan-rows-end"), schema=1)
    assert (opened["rows"], ended["rows"]) == ([], [])
    assert ended["sprint_status_unread"] == {"path": str(path), "reason": "it is no UTF-8 text"}
