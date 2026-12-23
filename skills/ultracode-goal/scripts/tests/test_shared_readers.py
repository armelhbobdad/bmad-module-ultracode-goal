#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests that the readers every script shares read regular files only, and a copy nested too deep as one that does not read.

A pipe with no writer holds an open for ever, so each reader opens at once and looks at the type of the file it opened:
a look before the open says nothing of a file that was swapped in between.

- `test_a_reader_with_no_answer`: a reader that has no refusal of its own answers as for a record that cannot be read,
  in the library and in each hook that holds a copy of it. `swapped` is a pipe that a look at the path takes for a
  regular file.
- `test_a_reader_that_refuses`: a reader that refuses says that what stands there is no regular file, and the readers of
  a log give the way out. A folder there keeps the system's own words.
- `test_a_copy_nested_too_deep`: a JSON text nested past what Python reads.
- `test_a_script_starts_beside_a_pipe`: a kernel script started in a pinned repository with a pipe in the place of a
  record its start-up check reads comes to an end.

Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import importlib.util
import os
import stat
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
_SEGMENT = "seg-20260101T000000Z"
_RUN = "epic-61-20260102T000000Z"
_SLOT = {"pid": 4242, "start_time": 7001, "command_hash": "0" * 64}
_DEEP = b"[" * 200_000 + b"]" * 200_000
_SECONDS = 5


def _helper(name: str):
    if str(_TESTS) not in sys.path:
        sys.path.insert(0, str(_TESTS))
    return __import__(name)


def _module(name: str):
    if name == "guard":
        return _helper("run_history").guard()
    if name == "stop-hook":
        spec = importlib.util.spec_from_file_location("ucg_stop_hook_readers", _TESTS.parent / "hooks" / "budget_stop.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    return getattr(_helper("summary_records").library(), name)


@pytest.fixture
def common_dir(tmp_path, monkeypatch) -> Path:
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "state"))
    return _helper("ucg_git").init(tmp_path / "sample-repository") / ".git"


def _place(common_dir: Path, kind: str, **parts) -> Path:
    path = _module("ucg_records").record_path(kind, common_dir, **parts)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _put(thing: str, path: Path, monkeypatch) -> None:
    """Put `thing` at `path`."""
    if thing == "a-device":
        path.symlink_to("/dev/null")
        return
    os.mkfifo(path)
    if thing == "swapped":
        looked, regular = os.stat, os.stat(__file__)
        monkeypatch.setattr(os, "stat", lambda at, *more, **named: regular if str(at) == str(path) else looked(at, *more, **named))


def _segment_place(common_dir: Path) -> Path:
    return _place(common_dir, "segment-record", segment_id=_SEGMENT, name="segment")


# Each reader: the modules that hold it, where its record lies, the reading, and its answer for one it cannot read.
_NO_ANSWER = {
    "the-state-root-pin-copy-1-names": (
        ("ucg_records", "guard", "stop-hook"),
        lambda common: _place(common, "pin-copy-1"),
        lambda held, common, path: held._pinned_location(common),
        None,
    ),
    "a-run-record": (
        ("ucg_records", "guard", "stop-hook"),
        lambda common: _place(common, "run-record", run_id=_RUN),
        lambda held, common, path: held.read_run_record(common, _RUN),
        None,
    ),
    "the-run-history-chain": (
        ("ucg_records", "guard", "stop-hook"),
        lambda common: _place(common, "run-history"),
        lambda held, common, path: held._run_log("run-history", common),
        None,
    ),
    "a-handoff-slot": (
        ("ucg_records", "guard"),
        lambda common: _place(common, "handoff-slot", **_SLOT),
        lambda held, common, path: held.fresh_handoff(path, 60),
        None,
    ),
    "a-pin-digest-in-the-run-history-chain": (
        ("pin_common", "guard"),
        lambda common: _place(common, "run-history"),
        lambda held, common, path: held.has_pin(common),
        True,
    ),
    "a-pin-digest-in-a-segment-record": (
        ("pin_common", "guard"),
        _segment_place,
        lambda held, common, path: held.has_pin(common),
        True,
    ),
    "a-segment-record": (("pin_common",), _segment_place, lambda held, common, path: held.segment_entries(common, _SEGMENT), None),
    "the-current-segments-record-in-the-guard": (("guard",), _segment_place, lambda held, common, path: held._current_reading(common), None),
    "the-current-segments-record-in-the-stop-hook": (("stop-hook",), _segment_place, lambda held, common, path: held._current_entries(common), None),
    "the-listings-a-segment-completed": (
        ("launch_steps",),
        _segment_place,
        lambda held, common, path: held.completed_listings(common, _SEGMENT),
        set(),
    ),
    "the-lines-both-pin-histories-hold": (
        ("pin_common",),
        lambda common: _place(common, "pin-history-copy"),
        lambda held, common, path: held.history_hashes(common),
        frozenset(),
    ),
}


@pytest.mark.parametrize("thing", ["a-pipe", "a-device", "swapped"])
@pytest.mark.parametrize("reader,module", [(reader, module) for reader, row in _NO_ANSWER.items() for module in row[0]])
def test_a_reader_with_no_answer(reader, module, thing, common_dir, monkeypatch):
    _modules, place, read, answer = _NO_ANSWER[reader]
    held, path = _module(module), place(common_dir)
    _put(thing, path, monkeypatch)
    with _helper("summary_records").within(_SECONDS):
        assert read(held, common_dir if module.endswith("s") or module == "pin_common" else str(common_dir), path) == answer


_LOG_WAY_OUT = "it is no regular file; move it aside and put the file UCG wrote back in its place, outside the session"
# Each reader that refuses: where its record lies, the reading, and what the refusal ends in.
_REFUSES = {
    "a-record": (_segment_place, lambda library, common, path: library.record_io.read(path, schema=1), "it is no regular file"),
    "the-lines-of-a-log": (_segment_place, lambda library, common, path: library.record_io.read_lines(path, schema=1), "it is no regular file"),
    "the-bytes-of-a-pin-file": (
        lambda common: _place(common, "pin-copy-2"),
        lambda library, common, path: library.pin_common.file_bytes(path),
        "it is no regular file",
    ),
    "a-log-a-launch-reads": (_segment_place, lambda library, common, path: library.launch_steps.read_log(path, 1), _LOG_WAY_OUT),
    "the-step-log": (lambda common: _place(common, "step-log"), lambda library, common, path: library.launch_steps.step_log_entries(common), _LOG_WAY_OUT),
    "a-tip-record": (
        lambda common: _place(common, "tip-record", segment_id=_SEGMENT),
        lambda library, common, path: library.ucg_records.tip_entries(common, _SEGMENT),
        _LOG_WAY_OUT,
    ),
    "a-tip-record-a-story-start-reads": (
        lambda common: _place(common, "tip-record", segment_id=_SEGMENT),
        lambda library, common, path: library.ucg_records.tip_entries(common, _SEGMENT, checked=True),
        _LOG_WAY_OUT,
    ),
    "the-tip-records-of-a-run": (
        lambda common: _place(common, "tip-record", segment_id=_SEGMENT),
        lambda library, common, path: library.ucg_records.run_entries(common, {"run_id": _RUN, "segment": _SEGMENT}),
        _LOG_WAY_OUT,
    ),
}


@pytest.mark.parametrize("thing", ["a-pipe", "a-device", "swapped"])
@pytest.mark.parametrize("reader", list(_REFUSES))
def test_a_reader_that_refuses(reader, thing, common_dir, monkeypatch):
    place, read, said = _REFUSES[reader]
    library, path = _helper("summary_records").library(), place(common_dir)
    _put(thing, path, monkeypatch)
    with _helper("summary_records").within(_SECONDS), pytest.raises((OSError, ValueError)) as refused:
        read(library, common_dir, path)
    # A look that took the pipe for a file cannot give the way out: the refusal is then the one of the open file.
    assert (said if thing != "swapped" else "it is no regular file") in str(refused.value)
    assert str(path) in str(refused.value)


@pytest.mark.parametrize("reader", ["a-record", "the-lines-of-a-log", "the-bytes-of-a-pin-file", "a-log-a-launch-reads", "the-step-log"])
def test_a_folder_keeps_the_words_of_the_system(reader, common_dir):
    place, read, _said = _REFUSES[reader]
    library, path = _helper("summary_records").library(), place(common_dir)
    path.mkdir()
    with pytest.raises(IsADirectoryError, match="Is a directory"):
        read(library, common_dir, path)


def _opt_in(library, common: Path):
    for kind in ("pin-copy-2", "pin-history-copy", "pin-history"):
        _place(common, kind).write_bytes(b"")
    return library.pin_common.opt_in_state(common).state


def _refusal_of(read, *given) -> str:
    try:
        return read(*given)
    except _module("record_io").RecordError as refusal:
        return type(refusal).__name__


# Each reading of a pin copy, or of another record of one JSON object, nested too deep, and its answer.
_NESTED = {
    "the-state-root-pin-copy-1-names": ("pin-copy-1", {}, lambda library, common, path: library.ucg_records._pinned_location(common), None),
    "the-state-root-in-the-guard": ("pin-copy-1", {}, lambda library, common, path: _module("guard")._pinned_location(str(common)), None),
    "the-state-root-in-the-stop-hook": ("pin-copy-1", {}, lambda library, common, path: _module("stop-hook")._pinned_location(str(common)), None),
    "a-pin-copy": ("pin-copy-1", {}, lambda library, common, path: library.pin_common.pin_held(path.read_bytes(), common), None),
    "a-pin-copy-in-the-guard": ("pin-copy-1", {}, lambda library, common, path: _module("guard").pin_held(path.read_bytes(), str(common)), None),
    "the-opt-in-entries-of-the-pin": ("pin-copy-1", {}, lambda library, common, path: _opt_in(library, common), "broken"),
    "a-newer-release-looked-for": ("pin-copy-1", {}, lambda library, common, path: library.pin_common.refuse_newer_records(common), None),
    "a-pin-digest": ("run-history", {}, lambda library, common, path: library.pin_common.has_pin(common), False),
    "a-pin-digest-in-the-guard": ("run-history", {}, lambda library, common, path: _module("guard").has_pin(str(common)), False),
    "a-handoff-slot": ("handoff-slot", _SLOT, lambda library, common, path: library.ucg_records.fresh_handoff(path, 60), None),
    "a-handoff-slot-in-the-guard": ("handoff-slot", _SLOT, lambda library, common, path: _module("guard").fresh_handoff(path, 60), None),
    "a-record": ("pin-copy-1", {}, lambda library, common, path: _refusal_of(lambda: library.record_io.read(path, schema=1)), "RecordError"),
}


@pytest.mark.parametrize("reading", list(_NESTED))
def test_a_copy_nested_too_deep(reading, common_dir):
    kind, parts, read, answer = _NESTED[reading]
    path = _place(common_dir, kind, **parts)
    path.write_bytes(_DEEP)
    assert read(_helper("summary_records").library(), common_dir, path) == answer


@pytest.mark.parametrize("place", ["pin-copy-1", "run-history"])
@pytest.mark.parametrize("script", ["boundary_summary.py", "red_ids.py"])
def test_a_script_starts_beside_a_pipe(place, script, launch_repository, tmp_path):
    records = _helper("summary_records")
    pinned = _helper("launched_run")._Pinned(launch_repository, tmp_path)
    path = pinned.copies / {"pin-copy-1": "pin.json", "run-history": "run-history.jsonl"}[place]
    path.unlink(missing_ok=True)
    os.mkfifo(path)
    if place == "run-history":
        # With no pin copy left, the check asks the chain whether a pin was ever there.
        for copy in (pinned.copies / "pin.json", pinned.copies / "pin-history.jsonl"):
            copy.unlink()
    words = [pinned.start, *records.KERNEL_FLAGS, str(pinned.script.with_name(script)), *(["--help"] if script == "red_ids.py" else [])]
    done = subprocess.run(words, cwd=pinned.repo, env=pinned.env, capture_output=True, text=True, timeout=60)
    assert "Traceback" not in done.stderr
    assert stat.S_ISFIFO(os.stat(path).st_mode)


def test_the_time_of_a_slot_still_counts(common_dir):
    """A fresh slot reads as before, and an old one does not."""
    records = _helper("summary_records").library()
    path = _place(common_dir, "handoff-slot", **_SLOT)
    for at, answer in ((records.record_io.utc_time(), True), (datetime(2026, 1, 1, tzinfo=timezone.utc).isoformat(), False)):
        path.write_text(f'{{"written_at": "{at}"}}', encoding="utf-8")
        assert (records.ucg_records.fresh_handoff(path, 60) is not None) is answer
