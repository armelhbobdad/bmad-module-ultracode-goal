#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the one rule every reader of a segment record keeps: the kernel's, `lib/record_io.py`'s
`log_entries`, which both hooks hold line for line.

- `test_log_reader_parity`: the guard's and the Stop hook's fenced copies of `log_entries` equal the library's
  block, line for line. Its cases whose ids start with `seeded` change one line of a copy, and the check reports it.
- `test_one_rule_for_a_damaged_record`: a later segment folder whose record holds a line that is not a whole entry
  before its last whole entry, naming another start path, does not read, for the pin library, the kernel's
  self-check, the guard and the Stop hook alike: each takes the earlier segment, whose start path the hooks then
  run on. So does a folder with a pipe in the place of its record, which holds no reader. A cut-off piece after the
  record's last whole entry is left out, and the folder stays current for all.
- `test_folder_named_with_other_digits`: a folder whose name has digits past ASCII where a segment id has its
  digits, holding a record that names another start path, is no segment for any reader: the guard and the Stop hook
  read the launched segment's record, with no traceback.

Every launch runs on the shared launch fixture, `launch_repository` in `conftest.py`, whose state root lies under its
home folder; each hook is started as Claude Code starts it, from the command the launch armed. Every name, key and
value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_RECORD_IO = _SCRIPTS / "lib" / "record_io.py"
_GUARD = _SCRIPTS / "hooks" / "guard_pretooluse.py"
_STOP_HOOK = _SCRIPTS / "hooks" / "budget_stop.py"
_FENCE = ("# --- log_entries copy begin", "# --- log_entries copy end")
_TIMEOUT = 180
# A later segment's id, and one written with Arabic-Indic digits where a segment id has its digits.
_LATER = "seg-29991231T235959Z"
_OTHER_DIGITS = "seg-٢٩٩٩١٢٣١T٢٣٥٩٥٩Z"


def _lib():
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from lib import pin_common, record_io, start_check, ucg_records

    return pin_common, record_io, start_check, ucg_records


def _body(text: str) -> list[str] | None:
    """The lines between a fenced block's two fence lines, the fence lines left out; None where there is no block."""
    lines = text.split("\n")
    begin = next((index for index, line in enumerate(lines) if line.startswith(_FENCE[0])), None)
    if begin is None:
        return None
    end = next((index for index, line in enumerate(lines) if index > begin and line.startswith(_FENCE[1])), None)
    return None if end is None else lines[begin + 1 : end]


def _parity_problems(hook: str, text: str) -> list[str]:
    copy, library = _body(text), _body(_RECORD_IO.read_text(encoding="utf-8"))
    if copy is None or library is None:
        return [f"{hook}: no fenced copy of log_entries" if copy is None else "lib/record_io.py holds no fenced block"]
    problems = [
        f"{hook}: line {number} reads {mine!r}, lib/record_io.py {theirs!r}"
        for number, (mine, theirs) in enumerate(zip(copy, library), start=1)
        if mine != theirs
    ]
    if len(copy) != len(library):
        problems.append(f"{hook}: {len(copy)} lines, lib/record_io.py's block {len(library)}")
    return problems


_HOOKS = {"guard": _GUARD, "stop-hook": _STOP_HOOK}


@pytest.mark.parametrize(
    "case", ["guard", "stop-hook", "seeded-guard-copy-with-one-line-changed", "seeded-stop-hook-copy-with-one-line-changed"]
)
def test_log_reader_parity(case):
    hook = _HOOKS[case.removeprefix("seeded-").removesuffix("-copy-with-one-line-changed")]
    text = hook.read_text(encoding="utf-8")
    if not case.startswith("seeded"):
        assert _parity_problems(hook.name, text) == []
        return
    old = '            raise RecordError(f"line {index + 1} is not a whole entry, and no cut-line entry right after it names it")'
    assert text.count(old) == 1
    changed = text.replace(old, "            continue")
    problems = _parity_problems(hook.name, changed)
    assert any("continue" in problem for problem in problems), problems


# ---------------------------------------------------------------------------
# Which folder each reader takes
# ---------------------------------------------------------------------------


def _launched(fixture) -> dict:
    done = fixture.run()
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)["launch"]


def _hook_commands(fixture) -> dict[str, str]:
    settings = json.loads((fixture.repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
    commands = {}
    for event, name in (("PreToolUse", "guard"), ("Stop", "stop-hook")):
        found = [item["command"] for group in settings["hooks"][event] for item in group["hooks"]]
        assert len(found) == 1, found
        commands[name] = found[0]
    return commands


def _hooks_read(fixture, start: str) -> list[str]:
    """What each hook, started as armed, does other than run on the recorded start path `start` with no traceback."""
    commands = _hook_commands(fixture)
    problems = []
    read = {"hook_event_name": "PreToolUse", "tool_name": "Read", "tool_input": {"file_path": str(fixture.repo / "pytest.ini")}, "cwd": str(fixture.repo)}
    guard = subprocess.run(["/bin/sh", "-c", commands["guard"]], cwd=fixture.repo, env=fixture.env, input=json.dumps(read), capture_output=True, text=True, timeout=_TIMEOUT)
    if guard.returncode != 0 or guard.stdout.strip() or "Traceback" in guard.stderr:
        problems.append(f"the guard: exit {guard.returncode}, {guard.stdout[:300]!r} {guard.stderr[-300:]!r}")
    stop = {"hook_event_name": "Stop", "session_id": "sample-session", "cwd": str(fixture.repo)}
    hook = subprocess.run(["/bin/sh", "-c", commands["stop-hook"]], cwd=fixture.repo, env=fixture.env, input=json.dumps(stop), capture_output=True, text=True, timeout=_TIMEOUT)
    if hook.returncode != 0 or "Traceback" in hook.stderr or "not started in the kernel start form" in hook.stderr:
        problems.append(f"the Stop hook: exit {hook.returncode}, {hook.stderr[-300:]!r}")
    assert os.path.isabs(start)
    return problems


def _kernel_reads(fixture) -> tuple[str | None, str | None]:
    """The current segment and the recorded start path, as the pin library and the kernel's self-check read them."""
    pin_common, _record_io, start_check, ucg_records = _lib()
    common = ucg_records.find_common_dir(fixture.repo)
    return pin_common.current_segment(common), start_check.recorded_start_path(common)


def _record(fixture, segment: str) -> Path:
    _p, _r, _s, ucg_records = _lib()
    common = ucg_records.find_common_dir(fixture.repo)
    if segment == _OTHER_DIGITS:
        return ucg_records.state_root(common) / "segments" / segment / "segment.jsonl"
    return ucg_records.record_path("segment-record", common, segment_id=segment, name="segment")


def _line(entry: dict) -> bytes:
    return (json.dumps({"schema": 1, **entry}, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


@pytest.mark.parametrize(
    "record",
    ["a-damaged-line-before-the-last-whole-entry", "a-pipe-in-the-place-of-the-record", "a-cut-off-piece-after-the-last-whole-entry"],
)
def test_one_rule_for_a_damaged_record(record, launch_repository, monkeypatch, tmp_path):
    fixture = launch_repository
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(fixture.state_base))
    launched = _launched(fixture)
    start = launched["interpreter"]["start_path"]
    later = _record(fixture, _LATER)
    later.parent.mkdir(parents=True)
    other = str(tmp_path / "sample-other-python")
    if record.startswith("a-damaged-line"):
        # A line no reader can take as a whole entry, then a whole entry naming another start path.
        later.write_bytes(b'{"schema":1,"entry":"interpre\n' + _line({"entry": "interpreter", "start_path": other}))
        expected = (launched["segment"], start)
    elif record.startswith("a-pipe"):
        os.mkfifo(later)
        expected = (launched["segment"], start)
    else:
        # The record's whole entries name the launched start path; a piece cut off after them is left out.
        later.write_bytes(_line({"entry": "interpreter", "start_path": start}) + b'{"schema":1,"start_path":"' + other.encode())
        expected = (_LATER, start)

    assert _kernel_reads(fixture) == expected
    assert _hooks_read(fixture, start) == []


def test_folder_named_with_other_digits(launch_repository, monkeypatch, tmp_path):
    fixture = launch_repository
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(fixture.state_base))
    launched = _launched(fixture)
    start = launched["interpreter"]["start_path"]
    folder = _record(fixture, _OTHER_DIGITS)
    folder.parent.mkdir(parents=True)
    folder.write_bytes(_line({"entry": "interpreter", "start_path": str(tmp_path / "sample-other-python")}))
    # Sorted by name, the folder comes after every segment id, so a reader that took it would take it first.
    assert sorted(os.listdir(folder.parent.parent))[-1] == _OTHER_DIGITS

    assert _kernel_reads(fixture) == (launched["segment"], start)
    assert _hooks_read(fixture, start) == []
