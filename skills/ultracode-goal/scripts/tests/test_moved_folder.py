#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for a repository folder that moved, or was copied, after a segment launch pinned it.

Pin copy 1 then names the git common dir of the folder's old place, so the pin
library reads the pin as broken, and the state root it names is the old folder's.
One broken-state ruling through `/ucg-resolve` and the launch that consumes it
clear that. Where the skill copy moved with the folder, `rearm.py`, typed there,
arms the hooks first.

- `test_moved_clears` and `test_copied_clears`: one ruling, one launch, and the
  pin reads as sound.
- `test_reads_old_root_writes_new`: the handoff slot, the start path and the
  `git` path come from the old state root, and every record goes to the new one.
- `test_recorded_move_and_rearm_replayed`: the move and the `rearm.py` call the
  kept probe record names, then the ruling and the launch.
- `test_rearmed_with_current_common_dir`: what the launch arms, and what a later
  guard call in the copy leaves of the original.
- `test_new_root_starts_with_opt_in_set_only`: every file of the new state root
  but the handoff slots, the ones below its `runs/` folder too.
- `test_a_copy_is_armed_from_its_own_skill_copy`: a copied folder whose original
  still stands, armed by that launch from the skill copy that lies in it.
- Beside those: each state `rearm.py` arms such a folder in and each it refuses,
  and a launch typed while it waits for the word; a launch stopped after each of
  its writes; a folder moved back; and a path under the state root that something
  else stands at.

A test moves or copies a throwaway repository inside its own temporary folder
(`test_broken_state.py`). Each call goes through the guard armed there, below a
process named `claude` the test starts (`launched_run.py`). Every name, key and
value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import time
import types
from datetime import datetime, timezone
from pathlib import Path

import pytest

from launched_run import _KERNEL_FLAGS, _Pinned, _TESTS, _copy_of_scripts, _printed, _records, _stand_in
from test_broken_state import (
    _COPY,
    _HAND,
    _HISTORY,
    _KIND,
    _LAUNCHED,
    _SETS,
    _SHARED,
    _STEPS,
    _common,
    _elsewhere,
    _hook_of,
    _key_root,
    _launched,
    _launched_by_hand,
    _leave_records,
    _names_the_step,
    _places,
    _preflight_refuses,
    _preflight_words,
    _refused,
    _ruled,
    _same_set,
    _sets_that_differ,
    _state,
    _writer_words,
    pin,  # noqa: F401  (the fixture of that file)
)
from test_pin_break import _change_a_pinned_input, _digest
from test_rearm import (
    _STOP_HOOK,
    _TYPED,
    _append_line,
    _kernel_form,
    _logging_git,
    _other_interpreter,
    _rearm,
    _ucg_commands,
    _waiting_for_the_word,
    _with_found,
    _without_run_values,
)
from test_resolve_write import _by_hand, _entries, _log, _with_steps, _write
from test_segment_launch import _FAILS, _LAUNCH_WRITES, _MAIN_GUARD, _append_the_named_line

_GUARD = "guard_pretooluse.py"
_WRITER = "resolve_write.py"
_PREFLIGHT = "preflight_check.py"
_PROBE = _TESTS / "fixtures" / "probes" / "moved-folder-rearm.json"


# ---------------------------------------------------------------------------
# A folder that moved, and one that was copied
# ---------------------------------------------------------------------------


def _rearmed(pinned: _Pinned, **options) -> subprocess.CompletedProcess:
    """`rearm.py` of the folder's own skill copy, typed in its checkout, the word typed at its prompt."""
    done = _rearm(pinned.fixture, **{"script": pinned.script.with_name("rearm.py"), "cwd": pinned.repo, "answer": _TYPED, **options})
    assert "Traceback" not in done.stderr, done.stderr
    return done


def _armed_again(pinned: _Pinned, **options) -> str:
    """What `rearm.py` says of the folder it must arm; `pinned` then calls the guard it armed."""
    done = _rearmed(pinned, **options)
    assert done.returncode == 0, done.stderr
    pinned.hook = _hook_of(pinned.repo)
    pinned.start = shlex.split(pinned.hook)[0]
    return done.stderr


def _tree(*folders: Path) -> dict[str, bytes | None]:
    """Every file and folder below `folders`, with what each file holds."""
    paths = [path for folder in folders if folder.exists() for path in [folder, *sorted(folder.rglob("*"))]]
    return {str(path): path.read_bytes() if path.is_file() else None for path in paths}


def _but_slots(tree: dict, root: Path) -> dict:
    """`tree` without what the guard makes for its handoff slots under the state root `root`."""
    made = str(root / "runs")
    return {path: held for path, held in tree.items() if path != made and not path.startswith(f"{made}/handoff")}


def _ready(pinned: _Pinned, how: str) -> _Pinned:
    """The folder of `pinned` elsewhere, its hooks armed there where a move took the skill copy along."""
    found = _elsewhere(pinned, how)
    if pinned.repo in pinned.script.parents and how == "moved":
        _armed_again(found)
    return found


def _past_the_second_of(segment: str) -> None:
    """Wait until the clock has left the second the segment id `segment` names. A segment id, and the dated name a launch
    gives a pin-history copy it keeps, are to the second, and a launch at a state root that holds no segment takes the
    second it runs in. So two launches a test makes within one second, at the two state roots one folder has had, can be
    given the same id or the same dated name, where a person moving or copying a folder, ruling and launching again
    takes longer than a second."""
    named = datetime.strptime(segment.removeprefix("seg-"), "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    while datetime.now(timezone.utc).replace(microsecond=0) <= named:
        time.sleep(0.05)


@pytest.mark.parametrize("skill", ["a-skill-copy-in-the-folder", "a-skill-copy-elsewhere"])
def test_moved_clears(skill, pin):  # noqa: F811
    pinned = pin(inside=skill == "a-skill-copy-in-the-folder")
    _sets_that_differ(pinned)
    moved = _elsewhere(pinned, "moved")
    assert _state(moved)[0] == "broken"
    if skill == "a-skill-copy-in-the-folder":
        # The armed command names a script that is gone, so no call goes through before `rearm.py` was typed.
        assert moved.session(moved.call(_preflight_words(moved))).done.returncode == 2
        _armed_again(moved)
        assert _state(moved)[0] == "broken"
    ruling = _ruled(moved, _HISTORY)
    launch = _launched(moved)
    assert launch["consumed"] == [_digest(ruling)] and _state(moved) == ("entries", _SETS[_HISTORY])
    # Nothing is due after it, and the step finds nothing to clear.
    assert "launch" not in _printed(moved.launched(moved.call(_preflight_words(moved))).done.stdout)[-1]
    assert "there is nothing to clear" in _refused(moved, f"stands: {_COPY}\n", code=1)


@pytest.mark.parametrize("skill", ["a-skill-copy-in-the-folder", "a-skill-copy-elsewhere"])
def test_copied_clears(skill, pin):  # noqa: F811
    pinned = pin(inside=skill == "a-skill-copy-in-the-folder")
    _same_set(pinned)
    copied = _elsewhere(pinned, "copied")
    original = [_tree(pinned.repo), _tree(pinned.state_root)]
    ruling = _ruled(copied, _COPY)
    after = [_tree(pinned.repo), _tree(pinned.state_root)]
    assert after[0] == original[0] and _but_slots(after[1], pinned.state_root) == _but_slots(original[1], pinned.state_root)
    launch = _launched(copied)
    assert launch["consumed"] == [_digest(ruling)] and _state(copied) == ("entries", [_SHARED])
    after = [_tree(pinned.repo), _tree(pinned.state_root)]
    assert after[0] == original[0] and _but_slots(after[1], pinned.state_root) == _but_slots(original[1], pinned.state_root)
    # The original reads as it did, and its own guard lets its own calls through.
    assert _state(pinned) == ("entries", [_SHARED])
    pinned.launched(pinned.call(_preflight_words(pinned)))


# ---------------------------------------------------------------------------
# What is read under the old state root, and where each record goes
# ---------------------------------------------------------------------------

# A step that writes the `git` path the kernel's calls start into its entry.
_GIT_STEP = 'lambda call: Step({"git": __import__("lib.git_call", fromlist=["git_path"]).git_path()}, []),\n'


def _old_record(pinned: _Pinned) -> Path:
    return pinned.old_root / "segments" / pinned.segment / "segment.jsonl"


def _direct(pinned: _Pinned, script: str, env: dict | None = None) -> subprocess.CompletedProcess:
    """The writer or preflight started in the kernel start form, with no guard before it and so no slot."""
    words = _writer_words(pinned) if script == "resolve-write" else [pinned.start, *_KERNEL_FLAGS, *_preflight_words(pinned)]
    return subprocess.run(words, cwd=pinned.repo, env=env or pinned.env, capture_output=True, text=True, timeout=180)


@pytest.mark.parametrize("what", ["slot", "start-path", "git-path", "writes"])
@pytest.mark.parametrize("script", ["resolve-write", "preflight"])
def test_reads_old_root_writes_new(script, what, pin, tmp_path):  # noqa: F811
    pinned = pin(_with_steps(tmp_path, '"sample-bare-step": lambda call: Step({}, []),\n', f'"sample-bare-step": {_GIT_STEP}'))
    _same_set(pinned)
    moved = _elsewhere(pinned, "moved")
    old, new = moved.old_root, moved.state_root
    assert old == _places(moved)["pin-copy-2"].parents[1] and new == _key_root(moved) != old
    if what == "slot":
        # With a slot in the old root the call goes on; with none there it names the folder it looked in. The call with none
        # is a session's too, no guard before it: a script with no `claude` process above it looks in no folder, and what
        # runs the tests may have one above it or none.
        asked = moved.call(_preflight_words(moved)) if script == "preflight" else _write(moved, "sample\n", kind="sample-bare-step")
        done = moved.session(asked).done
        if script == "resolve-write":
            assert done.returncode == 0 and _entries(_log(moved))[-1]["session_id"] == _stand_in().SESSION_ID, done.stderr
            assert _stand_in().slots(old / "runs" / "handoff") == {} and not (new / "runs").exists()
            alone = _writer_words(moved)
        else:
            # Preflight takes a slot at a story start: the one the guard left for that call is under the old root.
            words = [*_preflight_words(moved), "--assert-armed", "--story", "61-1-sample-story"]
            started = moved.session(moved.call(words)).done
            assert "found no fresh handoff slot" not in started.stderr, started.stderr
            assert [name for name in _stand_in().slots(old / "runs" / "handoff") if name.endswith(_words_key(words))] == []
            alone = [moved.start, *_KERNEL_FLAGS, *words]
        said = moved.session(shlex.join(alone)).done.stderr
        assert f"in {old / 'runs' / 'handoff'}" in said and "found no fresh handoff slot" in said, said
        return
    if what == "start-path":
        # The record of the old root's current segment names another interpreter since: neither script starts on the first.
        other = _other_interpreter(tmp_path / "sample-other-python")
        assert "kernel start form" not in _direct(moved, script).stderr
        _append_line(_old_record(moved), {"schema": 1, "entry": "sample-later-entry", "start_path": str(other)})
        done = _direct(moved, script)
        assert (done.returncode, done.stdout) == (1, "") and str(other) in done.stderr and "kernel start form" in done.stderr, done.stderr
        return
    if what == "git-path":
        recorded = next(entry["git"] for entry in _entries(_old_record(moved)) if isinstance(entry.get("git"), str))
        logs = [tmp_path / f"sample-{name}.log" for name in ("recorded", "first-on-path")]
        real = os.path.realpath(recorded)
        os.unlink(recorded)
        _logging_git(Path(recorded), logs[0], real)
        first = _logging_git(tmp_path / "sample-first-on-path" / "git", logs[1], real)
        moved.env = dict(moved.env, PATH=os.pathsep.join([str(first.parent), moved.env["PATH"]]))
        if script == "resolve-write":
            moved.launched(_write(moved, "sample\n", kind="sample-bare-step"))
            assert _entries(_log(moved))[-1]["git"] == recorded
            return
        done = _direct(moved, script)
        assert done.returncode == 1 and "broken-state ruling" in done.stderr, done.stderr
        assert logs[0].exists() and not logs[1].exists()
        # The launch keeps the `git` path the record of the old root's current segment holds, not the first on PATH.
        _ruled(moved, _COPY)
        assert _launched(moved)["tool_paths"]["git"] == recorded
        return
    # Every write: the ruling's alone, or the launch's too, goes under the new root, the common dir and the checkout.
    left = _leave_records(old)
    before = _but_slots(_tree(old), old)
    _ruled(moved, _COPY)
    if script == "preflight":
        launch = _launched(moved)
        assert (new / "segments" / launch["segment"] / "segment.jsonl").is_file()
    assert _but_slots(_tree(old), old) == before and left["queue"] == 1
    assert [entry["entry"] for entry in _entries(new / "resolve" / "step-log.jsonl")] == [_KIND]


def _words_key(words: list[str]) -> str:
    return f"-{_stand_in().words_hash(words)}.json"


# ---------------------------------------------------------------------------
# The move and the call the probe record names, replayed
# ---------------------------------------------------------------------------


def test_recorded_move_and_rearm_replayed(pin):  # noqa: F811
    record = json.loads(_PROBE.read_text(encoding="utf-8"))
    sequence = json.loads(_PROBE.with_name("moved-folder-rearm-sequence.json").read_text(encoding="utf-8"))["sequence"]
    assert [step["step"] for step in sequence] == ["launch", "move", "rearm"]
    # The checkout the record names was armed from the skill copy that lies in it, and `rearm.py` typed where it moved.
    launched, move, typed = sequence
    skill = "/.claude/skills/ultracode-goal/scripts/"
    assert f"{launched['checkout']}{skill}hooks/{_GUARD}" in launched["guard_command"] and typed["typed_in"] == move["to"]
    pinned = pin(inside=True)
    _same_set(pinned)
    assert pinned.script == pinned.repo / skill.strip("/") / "run_launch.py" and _state(pinned)[0] == launched["opt_in_state_after"]
    moved = _elsewhere(pinned, "moved")
    assert _state(moved)[0] == move["opt_in_state_after"]
    refused = moved.session(moved.call(_preflight_words(moved))).done
    assert refused.returncode != 0 and "No such file or directory" in refused.stderr
    assert not record["call_after_move"]["allowed"] and "No such file or directory" in record["call_after_move"]["refusal"]
    said = _armed_again(moved)
    # The state is the one the record's outcome names, and what `rearm.py` now says is the way on.
    assert _state(moved)[0] == record["outcome"]["state_after_rearm"] == typed["opt_in_state_after"]
    assert _STEPS[_KIND] in said and "in a new Claude Code session opened in" in said, said
    ruling, launch = _ruled(moved, _COPY), _launched(moved)
    assert launch["consumed"] == [_digest(ruling)] and _state(moved) == ("entries", [_SHARED])
    pins = [json.loads(path.read_bytes()) for path in list(_places(moved).values())[:2]]
    assert pins[0] == pins[1] and pins[0]["common_dir"] == str(_common(moved))
    # Armed: the guard the launch left lets a kernel call through and refuses one that is none.
    moved.launched(moved.call(_preflight_words(moved)))
    denied = moved.session(moved.guard([], tool_input={"command": f"python3 {moved.script} --epic 61"})).done
    assert json.loads(denied.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"


# ---------------------------------------------------------------------------
# What the launch arms, and what the new state root holds
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("how", ["moved", "copied"])
def test_rearmed_with_current_common_dir(how, pin):  # noqa: F811
    pinned = pin(inside=True)
    _same_set(pinned)
    found = _ready(pinned, how)
    old, first = found.old_root, pinned.segment
    settings = found.repo / ".claude" / "settings.local.json"

    def scalars() -> list[str]:
        held = json.loads(settings.read_text(encoding="utf-8"))
        return [shlex.split(command)[-1] for event, hook in (("PreToolUse", _GUARD), ("Stop", _STOP_HOOK)) for command in _ucg_commands(held, event, hook)]

    # Before the launch the hooks carry the common dir pin copy 1 records, so the guard reads that segment.
    assert scalars() == [os.path.realpath(pinned.repo / ".git")] * 2
    _ruled(found, _COPY)
    _past_the_second_of(first)
    launch = _launched(found)
    assert scalars() == [str(_common(found))] * 2 and str(_common(found)) != os.path.realpath(pinned.repo / ".git")
    assert launch["segment"] > first
    assert [path.name for path in (found.state_root / "segments").iterdir()] == [launch["segment"]]
    record = _entries(found.state_root / "segments" / launch["segment"] / "segment.jsonl")
    assert [entry["entry"] for entry in record] == ["interpreter", "tool-paths", "pin-write", "launch"]
    assert (record[0]["armed_checkout"], record[0]["armed_place"]) == (os.path.realpath(found.repo), ".")
    # Later calls through that guard leave the old state root as it is, the slots too.
    before = _tree(old)
    asked = [str(found.script), "--epic", "61", "--profile", "light", "--mode", "attended"]
    found.launched(found.guard(asked))
    assert [name for name in _stand_in().slots(found.state_root / "runs" / "handoff") if name.endswith(_words_key(asked))] != []
    assert _tree(old) == before
    if how == "copied":
        assert _hook_of(pinned.repo) == pinned.hook and _state(pinned) == ("entries", [_SHARED])


# A launch that carries the run records below the old state root into the new one.
_CARRIES_RUN_RECORDS = """

_refuse_what_cannot_be_kept_alone = _refuse_what_cannot_be_kept


def _refuse_what_cannot_be_kept(common_dir):
    \"\"\"An invented fault.\"\"\"
    _refuse_what_cannot_be_kept_alone(common_dir)
    runs = ucg_records.state_root(common_dir) / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    for path in (ucg_records.old_root(common_dir) / "runs").glob("epic-*.json"):
        (runs / path.name).write_bytes(path.read_bytes())

"""


def _is_a_slot(root: Path, path: str) -> bool:
    """Whether `path` is that of a handoff slot below the state root `root`, by the template the record library gives."""
    _records()
    from lib import ucg_records

    pieces = re.split(r"\{\w+\}", ucg_records.RECORD_KINDS["handoff-slot"][1])
    return re.fullmatch("[^/]+".join(map(re.escape, pieces)), os.path.relpath(path, root)) is not None


@pytest.mark.parametrize("how", ["moved", "copied", "seeded-a-run-record-carried-over"])
def test_new_root_starts_with_opt_in_set_only(how, pin):  # noqa: F811
    pinned = pin(inside=True)
    seeded = how.startswith("seeded-")
    how = "moved" if seeded else how
    if seeded:
        script = pinned.script.with_name(_PREFLIGHT)
        shipped = script.read_text(encoding="utf-8")
        assert shipped.count(_MAIN_GUARD) == 1
        script.write_text(shipped.replace(_MAIN_GUARD, _CARRIES_RUN_RECORDS + _MAIN_GUARD), encoding="utf-8")
    _same_set(pinned)
    left = _leave_records(pinned.state_root)
    assert set(left) == set(_LAUNCHED) | {kind for kind in left if kind not in _LAUNCHED} and len(left) > 10
    found = _ready(pinned, how)
    ruling, launch = _ruled(found, _COPY), _launched(found)
    root, segment = found.state_root, launch["segment"]
    logs = [
        "pin/history.jsonl",
        "resolve/step-log.jsonl",
        *(f"segments/{segment}/{name}.jsonl" for name in ("plan-rows-launch", "segment", "step-log-listing")),
        f"tip/{segment}.jsonl",
    ]
    held = {path: data for path, data in _tree(root).items() if data is not None and not _is_a_slot(root, path)}
    expected = sorted(str(root / name) for name in ["launch.lock", "pin/pin.json", *logs, *(f"{log}.lock" for log in logs)])
    if seeded:
        # Both run records of the old root, and nothing else, are what the list finds there beside its own.
        carried = {str(root / "runs" / f"epic-61-2026010{day}T000000Z.json") for day in (1, 2)}
        assert set(held) - set(expected) == carried and set(expected) <= set(held)
        return
    assert sorted(held) == expected
    # The locks are empty, and each log holds what the ruling and that launch wrote.
    assert [path for path, data in held.items() if path.endswith(".lock") and data] == []
    assert _entries(root / "resolve" / "step-log.jsonl") == [ruling]
    assert [(entry["class"], entry["segment"]) for entry in _entries(root / "pin" / "history.jsonl")] == [("opt-in", segment), ("launch", segment)]
    assert [entry["entry"] for entry in _entries(root / "tip" / f"{segment}.jsonl")] == ["segment-open"]
    assert launch["step_log_listing"]["entries"] == [ruling]
    # The hash of the second old copy is of the one left under the old root, which holds it still under its own name.
    [opted, _] = _entries(root / "pin" / "history.jsonl")
    kept = found.copies / f"pin-history-{segment.removeprefix('seg-')}.jsonl"
    assert opted["old_copy_hashes"] == {
        _COPY: hashlib.sha256(kept.read_bytes()).hexdigest(),
        _HISTORY: hashlib.sha256((pinned.state_root / "pin" / "history.jsonl").read_bytes()).hexdigest(),
    }


@pytest.mark.parametrize("own", ["whole", "seeded-with-no-hook-scripts"])
def test_a_copy_is_armed_from_its_own_skill_copy(own, pin):  # noqa: F811
    """The original still stands, and its guard is the one the copied folder's hook commands name until the launch that
    consumes the ruling. That launch names the skill copy that lies in the folder, in the hook commands and in the segment
    record, so the original may go. A folder that holds no such copy keeps the original's."""
    pinned = pin(inside=True)
    _same_set(pinned)
    copied = _elsewhere(pinned, "copied")
    skill = pinned.script.parents[1]
    there = copied.repo / skill.relative_to(pinned.repo)
    assert str(skill) in copied.hook and pinned.script == copied.script
    if own != "whole":
        (there / "scripts" / "hooks" / _GUARD).unlink()
    armed = there if own == "whole" else skill
    original = (pinned.repo / ".claude" / "settings.local.json").read_bytes()
    _ruled(copied, _COPY)
    launch = _launched(copied)
    settings = json.loads((copied.repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
    for event, hook in (("PreToolUse", _GUARD), ("Stop", _STOP_HOOK)):
        assert _ucg_commands(settings, event, hook) == [_kernel_form(copied.start, hook, str(_common(copied)), armed / "scripts")]
    [recorded, *_] = _entries(copied.state_root / "segments" / launch["segment"] / "segment.jsonl")
    assert recorded["skill_root"] == str(armed)
    assert (pinned.repo / ".claude" / "settings.local.json").read_bytes() == original and _state(pinned) == ("entries", [_SHARED])
    if own == "whole":
        pinned.repo.rename(pinned.repo.with_name("sample-aside"))
    assert copied.script == armed / "scripts" / "run_launch.py"
    assert "launch" not in _printed(copied.launched(copied.call(_preflight_words(copied))).done.stdout)[-1]


def test_a_launch_in_a_copy_spells_the_skill_root_it_armed(pin):  # noqa: F811
    """The line on how a kernel call must spell a path names the skill copy the launch armed, not the one it ran from."""
    pinned = pin(inside=True)
    _same_set(pinned)
    copied = _elsewhere(pinned, "copied")
    _ruled(copied, _COPY)
    # The folder's own name then holds a digit right after a character past ASCII; the original's path holds none.
    found = copied.repo.rename(copied.repo.with_name("\u9879\u76ee2"))
    waiting = copied.state_root / "resolve"
    copied.repo = found
    shutil.copytree(waiting, _key_root(copied) / "resolve")
    argv = [copied.start, *_KERNEL_FLAGS, *_preflight_words(copied)]
    done = subprocess.run(argv, cwd=found, env=pinned.fixture.env, capture_output=True, text=True, timeout=180)
    assert done.returncode == 0 and "segment" in json.loads(done.stdout)["launch"], done.stderr
    own = str(found / pinned.script.parents[1].relative_to(pinned.repo))
    [line] = [line for line in done.stderr.splitlines() if line.startswith("UCG: in every kernel call, write ")]
    assert f"the skill root {own} as " in line and str(pinned.repo) not in line, line


# ---------------------------------------------------------------------------
# rearm.py typed in such a folder
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("start", ["the-recorded-start-path-starts", "the-recorded-start-path-gone"])
def test_rearm_arms_a_moved_folder(start, pin, tmp_path):  # noqa: F811
    pinned = pin(inside=True)
    _same_set(pinned)
    moved = _elsewhere(pinned, "moved")
    old = os.path.realpath(pinned.repo / ".git")
    before = _tree(moved.old_root)
    pins = {kind: path.read_bytes() for kind, path in _places(moved).items()}
    # Another interpreter comes first on PATH: a recorded start path the guard starts and passes its check on is kept.
    env, found = _with_found(pinned.fixture, tmp_path, _without_run_values(pinned.fixture.env))
    armed = pinned.start
    if start == "the-recorded-start-path-gone":
        os.unlink(pinned.start)
        armed = str(found)
    said = _armed_again(moved, env=env)
    settings = json.loads((moved.repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
    scripts = moved.script.parent
    for event, hook in (("PreToolUse", _GUARD), ("Stop", _STOP_HOOK)):
        assert _ucg_commands(settings, event, hook) == [_kernel_form(armed, hook, old, scripts)]
    # No pin and no pin-history entry, and nothing under the new root but the lock it held.
    assert {kind: path.read_bytes() for kind, path in _places(moved).items()} == pins
    assert list(_tree(moved.state_root)) == [str(moved.state_root), str(moved.state_root / "launch.lock")]
    after = _tree(moved.old_root)
    changed = [path for path in {**before, **after} if before.get(path) != after.get(path)]
    if start == "the-recorded-start-path-starts":
        assert changed == []
    else:
        # The guard takes the start path from the segment record it reads, so that record says the new one.
        assert changed == [str(_old_record(moved))]
        entry = _entries(_old_record(moved))[-1]
        assert (entry["entry"], entry["start_path"], entry["armed_checkout"]) == ("rearm", armed, os.path.realpath(moved.repo))
        assert entry["armed_place"] == "."
        assert "pin_history_hashes" not in entry or entry["pin_history_hashes"] == []
    _names_the_step(said, _KIND, True)
    assert f"in a new Claude Code session opened in {os.path.realpath(moved.repo)}" in " ".join(said.split()), said
    # The differences and the word came first, as at every re-arm.
    assert "type the word rearm" in " ".join(said.split()) and ".claude/settings.local.json" in said, said
    moved.env = dict(env, CLAUDE_CODE_SESSION_ID="another-session")
    _ruled(moved, _COPY)
    _launched(moved)
    assert _state(moved) == ("entries", [_SHARED])


def test_rearm_needs_the_word_in_a_moved_folder(pin):  # noqa: F811
    pinned = pin(inside=True)
    moved = _elsewhere(pinned, "moved")
    before = _tree(moved.repo, pinned.fixture.state_base)
    done = _rearmed(moved, answer="sample\n")
    assert done.returncode == 1 and "type the word rearm" in " ".join(done.stderr.split()), done.stderr
    assert _tree(moved.repo, pinned.fixture.state_base) == before
    _armed_again(moved)


def test_a_launch_while_rearm_waits_in_a_moved_folder(pin):  # noqa: F811
    """The operator's line and the launch that consumes it, typed while `rearm.py` waits for the word in a moved folder:
    the word then re-arms nothing, and nothing else is written."""
    pinned = pin(inside=True)
    _same_set(pinned)
    moved = _elsewhere(pinned, "moved")
    env = _without_run_values(pinned.fixture.env)
    process, master = _waiting_for_the_word(types.SimpleNamespace(repo=moved.repo), env)
    try:
        _log(moved).parent.mkdir(parents=True, exist_ok=True)
        _by_hand(moved, json.dumps({"schema": 1, "entry": _KIND, "written_at": "2026-01-02T03:04:05Z"}) + "\n")
        _launched_by_hand(moved)
        written = _tree(moved.repo, pinned.fixture.state_base)
        os.write(master, _TYPED.encode())
        _out, err = process.communicate(timeout=180)
    finally:
        os.close(master)
    said = " ".join(err.decode(errors="replace").split())
    assert process.returncode == 1, said
    assert "a segment launch changed this repository's segment or pin pair while it waited for the word" in said, said
    assert _tree(moved.repo, pinned.fixture.state_base) == written


# Each state `rearm.py` refuses in such a folder: what is done there, and words of the refusal; it writes nothing.
_REARM_REFUSES = {
    "pin-copy-1-absent": lambda p: _places(p)["pin-copy-1"].unlink(),
    "pin-copy-1-that-does-not-read": lambda p: _places(p)["pin-copy-1"].write_text("{a damaged sample\n", encoding="utf-8"),
}


@pytest.mark.parametrize("case", list(_REARM_REFUSES))
def test_rearm_refuses_where_pin_copy_1_names_no_old_folder(case, pin):  # noqa: F811
    pinned = pin(inside=True)
    moved = _elsewhere(pinned, "moved")
    held = _places(moved)["pin-copy-1"].read_bytes()
    _REARM_REFUSES[case](moved)
    before = _tree(moved.repo, pinned.fixture.state_base)
    done = _rearmed(moved)
    assert done.returncode == 1 and done.stdout == "", done.stderr
    assert _tree(moved.repo, pinned.fixture.state_base) == before
    # No guard runs there, so the line is the way out.
    _names_the_step(done.stderr, _KIND, False)
    _places(moved)["pin-copy-1"].write_bytes(held)
    _armed_again(moved)


def test_rearm_leaves_a_copy_whose_hooks_work(pin):  # noqa: F811
    """A copied folder's hook commands name the original's skill folder, which is there: they work, and `rearm.py` says so
    and names the ruling."""
    pinned = pin(inside=True)
    copied = _elsewhere(pinned, "copied")
    before = _tree(pinned.repo, copied.repo, pinned.fixture.state_base)
    done = _rearmed(copied, script=copied.repo / ".claude" / "skills" / "ultracode-goal" / "scripts" / "rearm.py")
    said = " ".join(done.stderr.split())
    assert done.returncode == 1 and done.stdout == "", done.stderr
    assert "UCG's hooks work there already" in said and str(pinned.script.parents[1]) in said, said
    assert "No checkout the segment records name as armed still exists" not in said, said
    _names_the_step(said, _KIND, True)
    assert _tree(pinned.repo, copied.repo, pinned.fixture.state_base) == before
    _ruled(copied, _COPY)


@pytest.mark.parametrize("start", ["the-recorded-start-path-starts", "the-recorded-start-path-gone"])
def test_rearm_in_a_copy_whose_skill_copy_is_gone(start, pin, tmp_path):  # noqa: F811
    """A copied folder whose original lost its skill copy, its git folder still there: the hooks are armed from the copy's
    own scripts, and nothing is written under the original's state root. Where the start path would have to change, the
    original's record would have to say so, and `rearm.py` refuses instead."""
    pinned = pin(inside=True)
    _same_set(pinned)
    copied = _elsewhere(pinned, "copied")
    copied.script = copied.repo / pinned.script.relative_to(pinned.repo)
    shutil.rmtree(pinned.script.parents[1])
    env = _without_run_values(pinned.fixture.env)
    if start == "the-recorded-start-path-gone":
        env, _found = _with_found(pinned.fixture, tmp_path, env)
        os.unlink(pinned.start)
    before = _tree(pinned.repo, pinned.state_root)
    if start == "the-recorded-start-path-gone":
        done = _rearmed(copied, env=env)
        said = " ".join(done.stderr.split())
        assert done.returncode == 1 and done.stdout == "", done.stderr
        assert pinned.start in said and str(_old_record(copied)) in said and os.path.realpath(pinned.repo / ".git") in said, said
        assert "type rearm.py in the original first" in said, said
        assert _tree(pinned.repo, pinned.state_root) == before
        # The way out it names: `rearm.py` in the original, which records the start path it arms there, then here.
        typed = shlex.split(said.partition("type rearm.py in the original first (`")[2].partition("`")[0])
        assert typed[-1] == str(copied.script.with_name("rearm.py")), said
        assert _rearm(pinned.fixture, script=Path(typed[-1]), env=env, cwd=pinned.repo, answer=_TYPED).returncode == 0
        _armed_again(copied, env=env)
        _ruled(copied, _COPY)
        _launched(copied)
        assert _state(copied) == ("entries", [_SHARED])
        return
    _armed_again(copied, env=env)
    assert _tree(pinned.repo, pinned.state_root) == before
    _ruled(copied, _COPY)
    _launched(copied)
    assert _state(copied) == ("entries", [_SHARED])


def test_an_old_root_that_is_gone_leaves_the_operators_line(pin):  # noqa: F811
    """With the old state root gone no guard armed for the old folder finds a pin, so none can write a slot: `rearm.py`
    arms nothing, and the line the operator appends is the way out."""
    pinned = pin(inside=True)
    moved = _elsewhere(pinned, "moved")
    shutil.rmtree(moved.old_root)
    before = _tree(moved.repo, pinned.fixture.state_base)
    done = _rearmed(moved)
    assert done.returncode == 1 and str(moved.old_root) in done.stderr, done.stderr
    _names_the_step(done.stderr, _KIND, False)
    assert _tree(moved.repo, pinned.fixture.state_base) == before
    _names_the_step(_preflight_refuses(moved), _KIND, False)
    entry = _append_the_named_line(done.stderr)
    argv = [moved.start, *_KERNEL_FLAGS, *_preflight_words(moved)]
    launched = subprocess.run(argv, cwd=moved.repo, env=pinned.fixture.env, capture_output=True, text=True, timeout=180)
    assert launched.returncode == 0, launched.stderr
    assert json.loads(launched.stdout)["launch"]["consumed"] == [_digest(entry)] and _state(moved) == ("entries", [])


def test_rearm_refuses_where_the_old_records_are_looked_for_elsewhere(pin, tmp_path):  # noqa: F811
    """The state root UCG finds for the old common dir is not the one pin copy 1 records, as where ULTRACODE_STATE_ROOT was
    set otherwise since: a guard armed for that common dir would find no pin there, so nothing is armed."""
    pinned = pin(inside=True)
    moved = _elsewhere(pinned, "moved")
    base = tmp_path / "sample-other-base"
    before = _tree(moved.repo, pinned.fixture.state_base)
    done = _rearmed(moved, env=dict(_without_run_values(pinned.fixture.env), ULTRACODE_STATE_ROOT=str(base)))
    said = " ".join(done.stderr.split())
    assert done.returncode == 1 and done.stdout == "", done.stderr
    assert f"the state root {moved.old_root}, but UCG looks for its records under {base}{os.sep}" in said, said
    assert "(ULTRACODE_STATE_ROOT may have been set otherwise)" in said and "It re-arms nothing and writes nothing" in said, said
    assert _tree(moved.repo, pinned.fixture.state_base) == before and not base.exists()
    # With the variable as it was, the same call arms the folder.
    _armed_again(moved)


def test_an_entry_that_waits_names_the_launch_alone(pin):  # noqa: F811
    pinned = pin(inside=True)
    moved = _elsewhere(pinned, "moved")
    entry = {"schema": 1, "entry": _KIND, "written_at": "2026-01-02T03:04:05Z", "entries": ["sample-hand"]}
    _by_hand_there(moved, entry)
    said = " ".join(_armed_again(moved).split())
    assert "/ucg-resolve" not in said and "the operator appends" not in said, said
    assert "the step log already holds a broken-state ruling" in said and "preflight's segment launch" in said, said
    assert _launched(moved)["consumed"] == [_digest(entry)] and _state(moved) == ("entries", ["sample-hand"])


def _by_hand_there(pinned: _Pinned, entry: dict) -> None:
    """`entry` in the step log of the folder's new state root, added in a terminal."""
    pinned.state_root.mkdir(parents=True, exist_ok=True)
    _by_hand(pinned, json.dumps(entry) + "\n")


@pytest.mark.parametrize("how", ["moved", "copied"])
def test_preflight_names_the_step_in_such_a_folder(how, pin):  # noqa: F811
    """Preflight's own refusal there: the line alone while no guard runs in a moved folder, and the step alone once one
    does, as from the start in a copied one."""
    pinned = pin(inside=True)
    found = _elsewhere(pinned, how)
    said = _preflight_refuses(found)
    _names_the_step(said, _KIND, how == "copied")
    if how == "moved":
        _armed_again(found)
        _names_the_step(_preflight_refuses(found), _KIND, True)
    _ruled(found, _COPY)


# ---------------------------------------------------------------------------
# A launch stopped after each of its writes, and a folder moved back
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("failing", _LAUNCH_WRITES)
def test_a_stopped_launch_runs_again_whole(failing, pin, tmp_path):  # noqa: F811
    """The launch that consumes the ruling in a moved folder, stopped right before the write `failing` and so right after
    the one before it, ends as one that never stopped when it runs again: the same set, the same hashes of the old
    copies, the ruling consumed once, and the old state root as it was."""
    scripts = _copy_of_scripts(tmp_path / "sample-shipped")
    pinned = pin(scripts)
    _sets_that_differ(pinned)
    hashes = {kind: hashlib.sha256(path.read_bytes()).hexdigest() for kind, path in _places(pinned).items() if kind in (_COPY, _HISTORY)}
    moved = _elsewhere(pinned, "moved")
    old = moved.old_root
    ruling = _ruled(moved, _HISTORY)
    before = _but_slots(_tree(old), old)
    script = scripts / _PREFLIGHT
    shipped = script.read_text(encoding="utf-8")
    assert shipped.count(_MAIN_GUARD) == 1
    seeded = "\nimport errno as _errno\n\n\ndef _seeded_failure(path):\n    raise OSError(_errno.EACCES, 'Permission denied (seeded)', str(path))\n"
    script.write_text(shipped.replace(_MAIN_GUARD, seeded + _FAILS[failing] + _MAIN_GUARD), encoding="utf-8")
    stopped = moved.session(moved.call(_preflight_words(moved))).done
    assert stopped.returncode == 1 and "Permission denied (seeded)" in stopped.stderr, stopped.stderr
    script.write_text(shipped, encoding="utf-8")
    moved.hook = _hook_of(moved.repo)
    assert shlex.split(moved.hook)[-1] == str(_common(moved))
    launch = _launched(moved)
    assert launch["consumed"] == [_digest(ruling)] and _state(moved) == ("entries", _SETS[_HISTORY])
    opted = [entry for entry in _entries(_places(moved)[_COPY]) if entry["class"] == "opt-in"]
    assert [entry["entries"] for entry in opted][-1] == _SETS[_HISTORY]
    assert opted[-1]["old_copy_hashes"] == hashes and opted[-1]["step_log_entry"]["sha256"] == _digest(ruling)
    assert _but_slots(_tree(old), old) == before
    assert "launch" not in _printed(moved.launched(moved.call(_preflight_words(moved))).done.stdout)[-1]


@pytest.mark.parametrize("failing", ["segment-record", "pin-copy-1"])
def test_the_step_answers_after_a_launch_that_stopped(failing, pin, tmp_path):  # noqa: F811
    """A launch that stopped before it wrote pin copy 1 left the hooks armed for the new folder, whose guard writes its
    slots under the new state root, while pin copy 1 still names the old one: the step finds the slot there. The ruling
    that let that launch through is taken out of the step log again, outside the session, so that the step has one to
    record."""
    scripts = _copy_of_scripts(tmp_path / "sample-shipped")
    pinned = pin(scripts)
    moved = _elsewhere(pinned, "moved")
    entry = {"schema": 1, "entry": "boundary-declaration", "written_at": "2026-01-02T03:04:05Z"}
    _by_hand_there(moved, entry)
    declared = _log(moved).read_bytes()
    _by_hand_there(moved, {**_HAND, "entries": ["sample-taken-back"]})
    script = scripts / _PREFLIGHT
    shipped = script.read_text(encoding="utf-8")
    seeded = "\nimport errno as _errno\n\n\ndef _seeded_failure(path):\n    raise OSError(_errno.EACCES, 'Permission denied (seeded)', str(path))\n"
    script.write_text(shipped.replace(_MAIN_GUARD, seeded + _FAILS[failing] + _MAIN_GUARD), encoding="utf-8")
    stopped = moved.session(moved.call(_preflight_words(moved))).done
    assert stopped.returncode == 1 and "Permission denied (seeded)" in stopped.stderr, stopped.stderr
    script.write_text(shipped, encoding="utf-8")
    moved.hook = _hook_of(moved.repo)
    assert json.loads((moved.copies / "pin.json").read_bytes())["common_dir"] == os.path.realpath(pinned.repo / ".git")
    _log(moved).write_bytes(declared)
    ruling = _ruled(moved, _COPY)
    assert _launched(moved)["consumed"] == [_digest(entry), _digest(ruling)] and _state(moved)[0] == "entries"


def test_a_folder_moved_back_clears_the_same_way(pin):  # noqa: F811
    """A folder cleared at a new place and moved back to its first one: the state root of that place is the one its first
    launch made, whose own history is kept under a dated name like any old copy."""
    pinned = pin()
    _same_set(pinned)
    first_root, there = pinned.state_root, _elsewhere(pinned, "moved")
    _ruled(there, _COPY)
    moved_launch = _launched(there)
    new_root = there.state_root
    stale = (first_root / "pin" / "history.jsonl").read_bytes()
    there.repo.rename(pinned.repo)
    back = copy.copy(there)
    back.repo, back.copies, back.old_root, back.state_root = pinned.repo, pinned.copies, new_root, first_root
    assert _state(back)[0] == "broken"
    ruling = _ruled(back, _HISTORY)
    assert ruling["old_state_root"] == str(new_root) and ruling["entries"] == [_SHARED]
    before = _but_slots(_tree(new_root), new_root)
    _past_the_second_of(moved_launch["segment"])
    launch = _launched(back)
    assert back.state_root == first_root and _state(back) == ("entries", [_SHARED])
    dated = first_root / "pin" / f"history-{launch['segment'].removeprefix('seg-')}.jsonl"
    assert dated.read_bytes() == stale
    assert _but_slots(_tree(new_root), new_root) == before


def test_a_pinned_input_changed_in_a_moved_folder_is_taken(pin):  # noqa: F811
    """The ruling clears the pair whatever the pinned files hold: the new pin takes them as they stand at the launch."""
    pinned = pin()
    _same_set(pinned)
    moved = _elsewhere(pinned, "moved")
    _change_a_pinned_input(moved, 61)
    _ruled(moved, _COPY)
    _launched(moved)
    assert _state(moved) == ("entries", [_SHARED])
    assert "launch" not in _printed(moved.launched(moved.call(_preflight_words(moved))).done.stdout)[-1]


# ---------------------------------------------------------------------------
# What stands in the way at the state root and at its lock
# ---------------------------------------------------------------------------


def _in_the_way(pinned: _Pinned, what: str) -> Path:
    """What `what` puts in the way of the state root or of the launch lock; the path of it."""
    lock = pinned.state_root / "launch.lock"
    if what == "a-folder-at-the-lock":
        lock.unlink()
        lock.mkdir()
    elif what == "a-link-to-nothing-at-the-lock":
        lock.unlink()
        lock.symlink_to(pinned.tmp_path / "sample-absent" / "lock")
    elif what == "a-file-at-the-state-root":
        pinned.state_root.rename(pinned.state_root.with_name("sample-aside"))
        pinned.state_root.write_text("", encoding="utf-8")
        return pinned.state_root
    else:
        lock.chmod(0)
    return lock


_OBSTACLES = ("a-folder-at-the-lock", "a-link-to-nothing-at-the-lock", "a-file-at-the-state-root", "a-lock-this-account-cannot-read")
# What each script says of a lock this account cannot read, and what a copy of the two says in its place.
_USABLE_AGAIN, _MOVES_IT = "make it readable and writable for this account again", "move it away"


def _says_to_move_a_lock(root: Path) -> Path:
    scripts = _copy_of_scripts(root)
    for name in (_PREFLIGHT, "rearm.py"):
        shipped = (scripts / name).read_text(encoding="utf-8")
        assert shipped.count(_USABLE_AGAIN) == 1, name
        (scripts / name).write_text(shipped.replace(_USABLE_AGAIN, _MOVES_IT), encoding="utf-8")
    return scripts


@pytest.mark.parametrize("script", ["preflight", "rearm"])
@pytest.mark.parametrize("what", [*_OBSTACLES, "seeded-a-lock-this-account-cannot-read"])
def test_what_stands_in_the_way_is_named(what, script, pin, tmp_path):  # noqa: F811
    seeded, what = what.startswith("seeded-"), what.removeprefix("seeded-")
    if what == "a-lock-this-account-cannot-read" and os.geteuid() == 0:
        pytest.skip("an account that bypasses permissions reads every file")
    pinned = pin(_says_to_move_a_lock(tmp_path / "sample-seeded") if seeded else None)
    _by_hand(pinned, json.dumps({"schema": 1, "entry": "boundary-declaration", "written_at": "2026-01-02T03:04:05Z"}) + "\n")
    settings = pinned.repo / ".claude" / "settings.local.json"
    held = json.loads(settings.read_text(encoding="utf-8"))
    held["hooks"]["Stop"] = []
    settings.write_text(json.dumps(held), encoding="utf-8")
    path = _in_the_way(pinned, what)
    try:
        if script == "preflight":
            argv = [pinned.start, *_KERNEL_FLAGS, *_preflight_words(pinned)]
            done = subprocess.run(argv, cwd=pinned.repo, env=pinned.fixture.env, capture_output=True, text=True, timeout=180)
        else:
            done = _rearmed(pinned)
    finally:
        if what == "a-lock-this-account-cannot-read":
            path.chmod(stat.S_IRUSR | stat.S_IWUSR)
    assert done.returncode == 1 and "Traceback" not in done.stderr, done.stderr
    said = done.stderr.splitlines()[-1]
    again = "run preflight again" if script == "preflight" else "type rearm.py again"
    assert str(path) in said and again in said, done.stderr
    if what == "a-lock-this-account-cannot-read":
        assert (_USABLE_AGAIN in said and _MOVES_IT not in said) is not seeded, said
        return
    stands = {
        "a-folder-at-the-lock": f"a folder stands at {path}",
        "a-link-to-nothing-at-the-lock": f"a link that leads nowhere stands at {path}",
        "a-file-at-the-state-root": f"a file stands at {path}",
    }[what]
    assert stands in said and "move it away" in said and "readable and writable" not in said, said
