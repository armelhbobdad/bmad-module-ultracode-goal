#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the segment launch: the pin it writes, when it runs, and the
records it writes beside the pin.

- Each launch, the first and one that consumes a boundary declaration, writes
  one pin, in both copies, pin copy 1 holding the resolved state-root path and
  the common dir, and appends one pin-history entry of class `launch` holding
  the UCG version and the reason that names the launch. The version is UCG's
  root's, and for the copy installed in a project, which has no root of its
  own, the one its installer wrote in `_bmad/ucg/VERSION`. A first launch
  opens one segment folder and no other.
- A preflight inside the segment, a later session's launch or a story start,
  leaves both pin copies as they were. Its seeded case shows the check
  reporting a pin copy rewritten.
- The launch runs only on a report whose blockers are none (a clean tree on
  a branch no list protects) or only
  `git_branch` and `git_clean`, and there only when no pin witness exists or
  the step log holds a boundary declaration, a pin-break ruling or a
  broken-state ruling no launch has consumed; over a pin the pin library reads
  as broken, the last of the three alone, and a refused launch leaves no more
  than the lock it takes. Where none is due, a report
  holding another blocker gives no `launch` key, and a stray name in the
  segments folder that no segment id takes is read as no segment. On any other report it writes
  nothing, consumes no entry and names the blockers it waits on under its
  key. A step log that does not read as a log ends it in one line naming
  the file, its line and the way out, with nothing written, and so does a
  segment record whose launch names what it consumed by no list of hashes; a
  launch cut off before its segment record leaves no witness. Its seeded case shows the check
  reporting a write.
- Preflight's `--rollup` and `--assert-armed` modes return before the
  launch: on a repository no launch has pinned they print no `launch` key
  and write no pin copy, pin history or segment folder, and the roll-up no
  state root.
- The hash of each pin-history entry the launch appends is in its carrier,
  the segment record, before the entry is appended. A broken-state launch
  keeps each old pin-history copy under a dated name and starts both afresh.
  Its seeded case shows the check reporting an entry appended before its
  carrier holds it.
- A launch that cannot place its state root (a relative
  `ULTRACODE_STATE_ROOT`), cannot make it (a base this account cannot write)
  or cannot read a manifest input refuses in one line on stderr naming the
  variable, the folder or the path and the way out, prints nothing on stdout
  and exits 1, with no traceback; one that waits on a blocker prints its
  report and what it waits on even where the state root cannot be placed. A
  manifest input it cannot read refuses it before it writes anything: no
  local settings file, no segment folder; at a pin break, the current
  segment's launch plan-row record too: no arming, no record, pin or
  pin-history line. A segments folder this account
  cannot write at a boundary launch, or cannot read while the launch only
  waits on a blocker, refuses in one line naming that folder.
- A personal skills folder that is a file, a dangling link or a folder this
  account cannot search holds no personal copy: the launch goes on, records
  each personal copy as absent and the report names no skill blocker.
- A launch stopped right after a write: after arming, the first launch
  leaves no witness; after its `pin-write` entry, after pin copy 1 and after
  both pin copies, a pin witness and the broken state; after its pin-history
  entry, before its `launch` entry, a sound pin. A boundary re-pin
  stopped right after its launch plan-row record leaves a latest segment
  folder whose record names the start path, so the start-time self-check and
  the guard still refuse a kernel script started in another form.
- A launch after one stopped right after its segment record's first entries,
  or right after its step-log listing, each before its launch entry: a boundary re-pin tells its changes (a gh found since
  the last completed launch) and lists the step-log entries it consumes
  against the last completed launch, never against the half-made segment,
  and a first launch after a first launch stopped that way is still a first
  launch and prints no change.
- A launch whose write fails (its segment record's first entries, the launch
  plan-row record, the step-log listing, the `pin-write` entry, the tip
  record, pin copy 1, pin copy 2, either pin-history copy or the `launch`
  entry), a first launch and a boundary re-pin alike, refuses in one line;
  preflight run again completes it: a new current segment holding a
  `launch` entry, a sound pin naming it, the guard letting a kernel call
  through, and nothing due after it.
- On a pinned repository whose latest segment holds no completed launch (its
  record deleted, or holding no start path), the guard
  fails closed and lets preflight through in the kernel start form on its own
  hook command's start path; that preflight launches where the pinned files
  hash as pinned, refuses in one line naming a pin-break ruling in the step
  log, the step of `/ucg-resolve` that writes it and the file that changed
  where one changed, and with such a ruling pending launches and consumes it.
  Where the pin pair is broken by another cause, the guard's deny and
  preflight name the broken-pin way out, with a pin-break ruling pending too:
  no launch consumes that one over a broken pair. Preflight names the step of
  `/ucg-resolve` that writes the broken-state ruling, and no line to append,
  since the armed guard can write that step's slot; a guard that cannot tell
  its session's process, and so writes no slot, gives the line, which,
  appended as given, lets the next preflight launch.
- A launch due on a latest segment with no completed launch, its clock
  reading the same second as the launch that left it, names its segment a
  second past every segment folder and completes.
- After a pin-history append stopped between its two writes, the next launch,
  a pin break in the same segment or a boundary re-pin opening a later one,
  leaves the two pin-history copies byte-equal, the stopped line in both, and
  the pin sound.
- The next launch reads the last step-log listing from its latest line that
  holds an integer end (`to`), and from the step log's first entry where no
  line does: a last line with no end or one written as text ends it in no
  traceback.
- The launch writes the tip record's segment-open entry, with the tips of the
  Epic branch and of every branch the guard protects, read as the guard reads
  the new record (the text names of the list `--workflow-values` carries,
  stripped, else `main` and `master`, never `--protected-branch`): with an
  empty list, a list holding a non-string item, a padded name or a string,
  the entry names the branches the armed guard refuses a commit on, and
  prints every step-log entry
  since the last pin under its key, storing that listing in the segment's
  folder and its digest in the segment record; a pin break, which re-pins
  under the current segment, appends its listing, from where that segment's
  last one ended, to the same file, and its own entry carries that digest.
- A first launch from a headless session writes what an attended one writes.
- A new segment's id follows the current one's, a second later when the clock
  has not moved past it, the clock reading that segment's own second
  included.
- The UCG version comes from a package.json only when that file is UCG's.
- A launch after one that recorded `gh` as absent looks for it on PATH again
  and records the path it finds. Its seeded case, a copy of the scripts whose
  step 3 keeps a `gh` recorded as absent and does not look on PATH, is
  reported.
- After a fresh install, and after an update over an earlier release's
  install, each made by UCG's installer run in process with node, the
  installed copy's default preflight launches, arms its own hooks and leaves
  the pin's opt-in record empty. Its seeded case, an opt-in entry added to
  both pin-history copies, is reported.
- Across a segment of a first launch and three story starts
  (`--assert-armed`) on the Epic branch, each story start exits 0, armed, and
  no command writes an opt-in entry in either pin-history copy. Its seeded
  case, a copy of `preflight_check.py` whose story start writes one, is
  reported in each copy.
- A preflight inside the segment on the Epic branch, a later session's launch
  (headless, and attended: no `CLAUDE_CODE_ENTRYPOINT`, a terminal on stdin)
  or a story start, on a local settings file edited after the launch so that
  arming it again would change its bytes, leaves `.claude/settings.json` and
  `.claude/settings.local.json` byte for byte as they were; the story start
  exits 1, for the Stop hook the edit took out alone. Its seeded cases,
  a copy of `preflight_check.py` that runs the launch's arming step at a
  preflight inside the segment and one that writes the project settings file
  again with another layout, are each reported, naming the file rewritten.
- A project under a folder whose name holds an ASCII digit right after a
  character past ASCII (`项目2`, `Проект2`), with the skill installed in it,
  so the start path, the skill root and the project root all hold that
  pair: its first launch pins it and prints one line on stderr naming each
  path and its spelling, an empty quote pair between the character and the
  digit; preflight prints the start path so spelled, and the allow rule of
  the kernel start form is written so. A kernel call as the stage prose
  writes it, each path written as it is, is refused, and the deny names
  each word that holds such a pair, the character, the digit and the
  spelled word; that call with each word spelled as the deny gives it is
  allowed, and bash runs it as one call of the script; the way out the
  deny prints, followed by the arguments so spelled, is allowed and runs;
  and so is the command the kernel script's start-time self-check prints
  where it is started in another form.
- A pin copy or a pin-history line a newer UCG release wrote, in both copies,
  ends every launch path in one line on stderr naming the file and that
  release, exit 1, with no pin copy, pin-history copy or segment folder
  written: a boundary re-pin with a boundary declaration or a broken-state
  ruling pending, a pin break with a pin-break ruling pending, a launch on
  an unfinished segment with a pin-break ruling pending and with none, and
  one after a first launch stopped before its pin.
- On each of those launch paths, the latest segment's record holding an
  entry a newer release wrote, one this account cannot read, a folder in its
  place or a damaged line in it, the step log holding a newer line or one
  this account cannot read, and the step-log listing of the last completed
  launch one this account cannot read, each ends the launch in one line
  naming the file and its cause or that release, with nothing written under
  the state root, in the pin's folder or in `.claude`; with none of them,
  the launch runs.
- After a completed launch, a segment made unfinished and one or two
  relaunches stopped (before the second pin-history copy, then before pin
  copy 2), a pin pair broken by removing pin copy 2 or both pin-history
  copies refuses the launch with the broken-pin way out: pin copy 2 absent
  passes only before a first pin, and pin-history copies with no entry only
  where no launch has completed.
- Two first launches started together on a repository with no state root,
  the time between finding a folder absent and making it widened to a
  second in a seeded copy of the launch steps, both exit 0, one launching
  and the other finding nothing due.
- A first launch stopped after pin copy 1, on an interpreter that is then
  removed: preflight from the project root, in the kernel start form on
  another interpreter, starts, completes the launch and records that start
  path; there with nothing due it refuses in one line naming `rearm.py`, and
  so does `--rollup`; started in another form it is refused naming the
  kernel form on the interpreter it ran on; another kernel script started
  so is refused.
- With the recorded start path gone, after a completed launch and after a
  first launch stopped before its pin, `drive_epic.py`, `gate_eval.py` and
  `status_render.py`, started in the kernel start form on another
  interpreter, are refused in one line that says the start path is gone and
  names the next step, never a command on it: `rearm.py` under
  `uv run --no-config` where no launch is due, and where one is due,
  preflight in the kernel start form on the interpreter the script ran on,
  which, run as named with preflight's arguments, launches and records a
  new start path.
- A step log the operator wrote with a line that holds only white space (a
  lone line break before the first entry, a blank line between two, a line
  of spaces, a line of ideographic or no-break spaces read as UTF-8 text)
  reads as holding its entries alone: a launch consumes the boundary
  declaration it holds. A line there that does not read (one whose bytes are
  not UTF-8 and hold no ASCII white space alone, one nested deeper than
  Python's JSON reader goes), or whose entry is nested deeper than 100
  levels, refuses the launch in one line naming the line
  and the way out of mending or removing it outside the session, where a
  segment record, which UCG writes, with such a line names its lines put
  back as UCG wrote them.
- A run whose values protect a branch other than `main`, its start path then
  gone, with a launch due as a first launch stopped before pin copy 2 left
  it and with one due for a boundary declaration over a sound pin: the step
  the refusal names (preflight's launch, run as printed with no
  `--workflow-values`, in the first; `rearm.py` in the second, since it
  records the start path there), followed as printed, leaves a commit on
  that branch refused: the launch carries the run values of the current
  segment's record forward, and a re-arm records the start path in that
  record.

Every launch runs on the shared launch fixture, `launch_repository` in
`conftest.py`, started in the kernel start form once a launch has pinned the
repository; a launch whose record writes a test reads in order runs through
the fixture's trace driver. The kernel's modules are loaded inside each test's
body; a seeded copy of the scripts is built in the test's own folder. Every
name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import functools
import hashlib
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import time
import types
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_UCG_ROOT = _SCRIPTS.parents[2]
_STORY = "61-1-sample-story"
# The two blockers a launch runs beside.
_LAUNCH_BLOCKERS = {"git_branch", "git_clean"}
_SEGMENT_ID = re.compile(r"seg-\d{8}T\d{6}Z")
# The release a sample project's installer wrote for the copy it installed.
_INSTALLED_VERSION = "0.0.0-sample"


def _lib():
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from lib import pin_common, record_io, ucg_records

    return types.SimpleNamespace(pin_common=pin_common, record_io=record_io, ucg_records=ucg_records)


def _git_helper():
    if str(_SCRIPTS / "tests") not in sys.path:
        sys.path.insert(0, str(_SCRIPTS / "tests"))
    import ucg_git

    return ucg_git


@pytest.fixture
def repository(launch_repository, monkeypatch):
    """The shared launch fixture, with this process's state-root base set to the fixture's, starting preflight in the
    kernel start form once a launch has pinned the repository, as the start-time self-check accepts there."""
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(launch_repository.state_base))
    launch_repository.run = functools.partial(launch_repository.run, kernel_form=True)
    return launch_repository


def _report(done) -> dict:
    assert done.returncode == 0, f"exit {done.returncode}\n{done.stdout}{done.stderr}"
    return json.loads(done.stdout)


def _common_dir(fixture) -> Path:
    return _lib().ucg_records.find_common_dir(fixture.repo)


def _path(fixture, kind: str, **parts) -> Path:
    return _lib().ucg_records.record_path(kind, _common_dir(fixture), **parts)


def _state_root(fixture) -> Path:
    return _lib().ucg_records.state_root(_common_dir(fixture))


def _segments(fixture) -> list[str]:
    """The names of the segment folders, a name no segment id takes left out."""
    folder = _state_root(fixture) / "segments"
    return sorted(name for name in os.listdir(folder) if _SEGMENT_ID.fullmatch(name)) if folder.is_dir() else []


def _segment_record(fixture, segment: str) -> list[dict]:
    path = _path(fixture, "segment-record", segment_id=segment, name="segment")
    return _lib().record_io.read_lines(path, schema=1)


def _history(fixture, kind: str) -> list[dict]:
    return _lib().record_io.read_lines(_path(fixture, kind), schema=1)


def _declare(fixture, kind: str, **fields) -> dict:
    """Append a step-log entry of `kind`, as the operator's surface writes one."""
    record_io = _lib().record_io
    log = _path(fixture, "step-log")
    log.parent.mkdir(parents=True, exist_ok=True)
    entry = {"schema": 1, "entry": kind, "written_at": record_io.utc_time(), **fields}
    record_io.append(log, entry)
    return entry


# A commit, as a session's Bash call types it.
_COMMIT = "git commit -m 'Sample change'"
# The Epic branch preflight's story start asserts for the fixture's Epic, under the shipped prefix.
_EPIC_BRANCH = "ultracode/epic-61"


def _on_the_epic_branch(fixture) -> None:
    """The fixture repository moved to its Epic branch, which no list protects, so a story start's branch check holds."""
    _git_helper().git(fixture.repo, "checkout", "-q", "-b", _EPIC_BRANCH)


def _launched(fixture, **run) -> dict:
    """Run a launch that must write the pin, and return what it printed under its key."""
    launch = _report(fixture.run(**run))["launch"]
    for kind in ("pin-copy-1", "pin-copy-2"):
        assert _path(fixture, kind).is_file(), f"the launch wrote no {kind}"
    assert "segment" in launch, launch
    return launch


def _entry_hash(entry: dict) -> str:
    return hashlib.sha256(_lib().record_io.encode_line(entry)).hexdigest()


def _ucg_version() -> str:
    marketplace = json.loads((_UCG_ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    return next(plugin["version"] for plugin in marketplace["plugins"] if plugin["name"] == "bmad-module-ultracode-goal")


def _history_paths(fixture) -> list[str]:
    return [str(_path(fixture, kind)) for kind in ("pin-history-copy", "pin-history")]


# ---------------------------------------------------------------------------
# One pin per launch
# ---------------------------------------------------------------------------


def _installed_copy(fixture) -> Path:
    """The scripts copied where UCG's installer puts them in a project, with the release file the installer writes and,
    in the folder above the skills, a package.json of the project's own; the copy's preflight_check.py."""
    copy = fixture.repo / ".claude" / "skills" / "ultracode-goal" / "scripts"
    shutil.copytree(_SCRIPTS, copy, ignore=shutil.ignore_patterns("__pycache__", "tests"))
    (fixture.repo / ".claude" / "package.json").write_text('{"name": "sample-hooks", "version": "0.0.1"}\n', encoding="utf-8")
    (fixture.repo / "_bmad" / "ucg").mkdir(parents=True)
    (fixture.repo / "_bmad" / "ucg" / "VERSION").write_text(_INSTALLED_VERSION + "\n", encoding="utf-8")
    return copy / "preflight_check.py"


@pytest.mark.parametrize("launch", ["first-launch", "boundary-re-pin", "first-launch-from-the-installed-copy"])
def test_each_launch_writes_one_pin(launch, repository, tmp_path):
    fixture = repository
    lib = _lib()
    common = _common_dir(fixture)
    earlier = []
    run, version, reason = {}, _ucg_version(), launch
    if launch == "boundary-re-pin":
        first = _launched(fixture)
        earlier = _history(fixture, "pin-history")
        _declare(fixture, "boundary-declaration", segment=first["segment"])
    elif launch == "first-launch-from-the-installed-copy":
        run, version, reason = {"script": _installed_copy(fixture)}, _INSTALLED_VERSION, "first-launch"
    trace = tmp_path / "trace.json"

    printed = _report(fixture.run(trace=trace, **run))["launch"]

    calls = json.loads(trace.read_text(encoding="utf-8"))
    copies = [_path(fixture, kind) for kind in ("pin-copy-1", "pin-copy-2")]
    # One pin: each copy written once, and nothing else replaced.
    assert sorted(call["path"] for call in calls if call["call"] == "replace") == sorted(map(str, copies))
    assert copies[0].read_bytes() == copies[1].read_bytes()
    pin = json.loads(copies[0].read_bytes())
    resolved = Path(os.path.normpath(fixture.state_base)) / "repos" / lib.ucg_records.repo_key(common)
    assert pin["state_root"] == str(resolved)
    assert pin["common_dir"] == os.path.realpath(common)
    assert copies[1] == resolved / "pin" / "pin.json"
    assert pin["segment"] == printed["segment"]
    if launch != "boundary-re-pin":
        assert _segments(fixture) == [printed["segment"]]
    # One pin-history entry of class launch, in each copy, the common dir's first.
    appended = [call for call in calls if call["call"] == "append" and call["path"] in _history_paths(fixture)]
    assert [call["path"] for call in appended] == _history_paths(fixture)
    entry = appended[0]["record"]
    assert appended[1]["record"] == entry
    assert (entry["class"], entry["reason"], entry["ucg_version"]) == ("launch", reason, version)
    for kind in ("pin-history-copy", "pin-history"):
        assert _history(fixture, kind) == [*earlier, entry]
    assert _path(fixture, "pin-history-copy").read_bytes() == _path(fixture, "pin-history").read_bytes()


# ---------------------------------------------------------------------------
# Nothing rewritten inside a segment
# ---------------------------------------------------------------------------


def _pins(fixture) -> dict[str, tuple[int, bytes]]:
    """Each pin copy present: its inode and its bytes."""
    found = {}
    for kind in ("pin-copy-1", "pin-copy-2"):
        path = _path(fixture, kind)
        if path.is_file():
            found[kind] = (os.lstat(path).st_ino, path.read_bytes())
    return found


def _rewritten(before: dict, after: dict) -> list[str]:
    """The pin copies gone, written again or changed between two readings."""
    return sorted(kind for kind in before.keys() | after.keys() if before.get(kind) != after.get(kind))


@pytest.mark.parametrize("case", ["later-session-launch", "story-start", "seeded-pin-copy-rewritten"])
def test_inside_segment_never_rewrites(case, repository):
    fixture = repository
    if case == "seeded-pin-copy-rewritten":
        # Two pin copies written by hand, then one written again with other bytes: the check reports it.
        for kind in ("pin-copy-1", "pin-copy-2"):
            path = _path(fixture, kind)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('{"schema": 1}\n', encoding="utf-8")
        before = _pins(fixture)
        _path(fixture, "pin-copy-2").write_text('{"schema": 1, "segment": "seg-20260101T000000Z"}\n', encoding="utf-8")
        assert _rewritten(before, _pins(fixture)) == ["pin-copy-2"]
        return
    _launched(fixture)
    before = _pins(fixture)
    assert sorted(before) == ["pin-copy-1", "pin-copy-2"]

    if case == "later-session-launch":
        report = _report(fixture.run(env=dict(fixture.env, CLAUDE_CODE_ENTRYPOINT="sdk-cli")))
        assert "launch" not in report
    else:
        done = fixture.run(args=("--assert-armed", "--story", _STORY))
        assert done.returncode in (0, 1), done.stderr
        assert "launch" not in json.loads(done.stdout)

    assert _rewritten(before, _pins(fixture)) == []


# ---------------------------------------------------------------------------
# The trigger rule
# ---------------------------------------------------------------------------


def _tree(*folders: Path) -> dict[str, tuple]:
    """Each folder and file at or below `folders`: its type, inode and bytes."""
    found = {}
    for folder in folders:
        if not os.path.lexists(folder):
            continue
        for current, dirs, files in os.walk(folder):
            for name in [".", *dirs, *files]:
                path = Path(current) / name if name != "." else Path(current)
                info = os.lstat(path)
                data = path.read_bytes() if stat.S_ISREG(info.st_mode) else b""
                found[str(path)] = (stat.S_IFMT(info.st_mode), info.st_ino, data)
    return found


def _changed(before: dict, after: dict) -> list[str]:
    return sorted(path for path in before.keys() | after.keys() if before.get(path) != after.get(path))


def _written(fixture) -> tuple[dict, int]:
    """The inode of each pin copy present, and how many segment-record entries there are, a segment with no record
    holding none."""
    inodes = {}
    for kind in ("pin-copy-1", "pin-copy-2"):
        path = _path(fixture, kind)
        inodes[kind] = os.lstat(path).st_ino if os.path.lexists(path) else None
    recorded = [segment for segment in _segments(fixture) if _path(fixture, "segment-record", segment_id=segment, name="segment").exists()]
    return inodes, sum(len(_segment_record(fixture, segment)) for segment in recorded)


def _change_pinned_input(fixture) -> None:
    """Change an input the pin hashes: UCG's team customization layer."""
    layer = fixture.repo / "_bmad" / "custom" / "ultracode-goal.toml"
    layer.parent.mkdir(parents=True, exist_ok=True)
    layer.write_text('[workflow]\nmax_turns_per_story = 61\n', encoding="utf-8")


def _arrange(case: str, fixture) -> list[str] | None:
    """Set the repository up for `case`; the blockers the launch waits on, None when it launches or does not run."""
    skills = fixture.repo / ".claude" / "skills"
    if case == "first-preflight-holding-only-branch-and-clean":
        (fixture.repo / "sample-notes.txt").write_text("an untracked sample file\n", encoding="utf-8")
        return None
    if case == "first-preflight-with-no-blocker":
        # On a branch no list protects, with a clean tree: nothing for the launch to run beside.
        _git_helper().git(fixture.repo, "checkout", "-q", "-b", "sample-epic-61")
        return None
    if case == "first-preflight-with-framework-present-and-branch":
        (fixture.repo / "pytest.ini").unlink()
        return ["framework_present"]
    if case == "first-preflight-with-tea-skills-and-branch":
        shutil.rmtree(skills / "bmad-testarch-trace")
        return ["tea_skills"]
    if case == "first-preflight-after-a-launch-cut-off-before-its-segment-record":
        # A launch cut off while it wrote its launch plan-row record: a segment folder, and no witness.
        cut = _path(fixture, "segment-record", segment_id="seg-20260101T000000Z", name="plan-rows-launch")
        cut.parent.mkdir(parents=True)
        cut.write_text('{"entry":"plan-rows","epic":"61"', encoding="utf-8")
        return None
    if case in (_OVER_A_BROKEN_WITNESS, "unconsumed-broken-state-ruling-on-a-witness-with-no-segment"):
        # A pin copy that holds no pin, and no segment: the launch a broken-state ruling lets through opens one.
        witness = _path(fixture, "pin-copy-1")
        witness.parent.mkdir()
        witness.write_text("{}\n", encoding="utf-8")
        kind = "pin-break-ruling" if case == _OVER_A_BROKEN_WITNESS else "broken-state-ruling"
        _declare(fixture, kind, segment="seg-20260101T000000Z", story=_STORY)
        return None
    first = _launched(fixture)
    if case == "witness-with-nothing-unconsumed":
        return None
    if case == "witness-with-nothing-unconsumed-and-a-stray-name-in-the-segments-folder":
        # A file no segment id names, as a file manager leaves one: no segment, and nothing to read.
        (_state_root(fixture) / "segments" / ".sample-stray-file").write_text("sample\n", encoding="utf-8")
        return None
    if case == "witness-with-nothing-unconsumed-holding-tea-skills-and-branch":
        # A blocker the launch would wait on, where no launch is due: nothing to wait for.
        shutil.rmtree(skills / "bmad-testarch-trace")
        return None
    if case == "witness-with-every-entry-consumed":
        _declare(fixture, "boundary-declaration", segment=first["segment"])
        _launched(fixture)
        _declare(fixture, "decision", story=_STORY, answer="accept")
    elif case == "witness-and-a-step-log-that-cannot-be-read":
        # A damaged line before a whole entry: the reader refuses the log.
        whole = {"schema": 1, "entry": "boundary-declaration", "segment": first["segment"]}
        log = _path(fixture, "step-log")
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_bytes(b'{"entry": "boundary-declaration"\n' + _lib().record_io.encode_line(whole))
    elif case == "unconsumed-boundary-declaration":
        _declare(fixture, "boundary-declaration", segment=first["segment"])
    elif case == "unconsumed-pin-break-ruling":
        _change_pinned_input(fixture)
        _declare(fixture, "pin-break-ruling", segment=first["segment"], story=_STORY)
    elif case == "unconsumed-broken-state-ruling":
        _path(fixture, "pin-copy-2").unlink()
        assert _lib().pin_common.opt_in_state(_common_dir(fixture)).state == "broken"
        _declare(fixture, "broken-state-ruling", entries=[], standing="pin-history-copy")
    elif case == "unconsumed-boundary-declaration-with-tea-skills-and-branch":
        _declare(fixture, "boundary-declaration", segment=first["segment"])
        shutil.rmtree(skills / "bmad-testarch-trace")
        return ["tea_skills"]
    return None


# The entry that lets no launch write over a pin the pin library reads as broken.
_OVER_A_BROKEN_WITNESS = "unconsumed-pin-break-ruling-on-a-witness-with-no-segment"
# The cases where no launch runs, with nothing to wait on.
_NO_LAUNCH = (
    "witness-with-nothing-unconsumed",
    "witness-with-nothing-unconsumed-and-a-stray-name-in-the-segments-folder",
    "witness-with-nothing-unconsumed-holding-tea-skills-and-branch",
    "witness-with-every-entry-consumed",
)
# The blockers beside the launch's own that a case holds where no launch runs.
_NO_LAUNCH_BLOCKERS = {"witness-with-nothing-unconsumed-holding-tea-skills-and-branch": {"tea_skills"}}

_TRIGGER_CASES = [
    "first-preflight-holding-only-branch-and-clean",
    "first-preflight-with-no-blocker",
    "witness-with-nothing-unconsumed",
    "witness-with-nothing-unconsumed-and-a-stray-name-in-the-segments-folder",
    "witness-with-nothing-unconsumed-holding-tea-skills-and-branch",
    "witness-with-every-entry-consumed",
    "witness-and-a-step-log-that-cannot-be-read",
    "unconsumed-boundary-declaration",
    "unconsumed-pin-break-ruling",
    "unconsumed-broken-state-ruling",
    "first-preflight-after-a-launch-cut-off-before-its-segment-record",
    _OVER_A_BROKEN_WITNESS,
    "unconsumed-broken-state-ruling-on-a-witness-with-no-segment",
    "first-preflight-with-framework-present-and-branch",
    "first-preflight-with-tea-skills-and-branch",
    "unconsumed-boundary-declaration-with-tea-skills-and-branch",
    "project-root-in-no-repository",
    "seeded-write-while-waiting",
]


@pytest.mark.parametrize("case", _TRIGGER_CASES)
def test_launch_trigger_rule(case, repository, tmp_path):
    fixture = repository
    if case == "seeded-write-while-waiting":
        # A state root made while the launch waits: the check reports it.
        before = _tree(fixture.state_base)
        (_state_root(fixture) / "segments").mkdir(parents=True)
        assert _changed(before, _tree(fixture.state_base))
        return
    if case == "project-root-in-no-repository":
        # No repository, so no key to pin under: no launch, and no word of one.
        plain = tmp_path / "sample-plain-folder"
        plain.mkdir()
        before = _tree(fixture.state_base)
        report = _report(fixture.run(project_root=plain))
        assert "git_repo" in [blocker["id"] for blocker in report["blockers"]] and "launch" not in report
        assert _changed(before, _tree(fixture.state_base)) == []
        return
    waits_on = _arrange(case, fixture)
    folders = (fixture.state_base, _common_dir(fixture) / "ucg")
    before, (pins_before, lines_before) = _tree(*folders), _written(fixture)

    done = fixture.run()
    if case == "witness-and-a-step-log-that-cannot-be-read":
        # Read as holding no entry, the step log would hide the boundary declaration it holds: the launch refuses in
        # one line naming it, its line and the way out, and writes nothing.
        log = _path(fixture, "step-log")
        assert done.returncode == 1 and done.stdout == "", (done.returncode, done.stdout, done.stderr)
        assert done.stderr.splitlines() == [
            f"UCG could not launch the segment: {log}: line 1 is not a whole entry, and no cut-line entry right after it "
            "names it; mend or remove that line, outside the session, then run preflight again."
        ], done.stderr
        assert _changed(before, _tree(*folders)) == [], "a refused launch wrote something"
        return
    if case == _OVER_A_BROKEN_WITNESS:
        assert (done.returncode, done.stdout) == (1, "") and len(done.stderr.splitlines()) == 1, (done.returncode, done.stdout, done.stderr)
        assert "the pin library reads this repository's pin as broken" in done.stderr and "a new pin would hide that" in done.stderr
        written = [path for path in _changed(before, _tree(*folders)) if Path(path).name != "launch.lock"]
        assert written == [], "a refused launch wrote something beside the lock it takes"
        return
    report = _report(done)

    blockers = [blocker["id"] for blocker in report["blockers"]]
    if waits_on is not None:
        assert "git_branch" in blockers and set(blockers) - _LAUNCH_BLOCKERS == set(waits_on), blockers
        assert report["launch"] == {"waits_on": waits_on}
        assert _changed(before, _tree(*folders)) == [], "a launch that waits wrote something"
        return
    assert set(blockers) - _LAUNCH_BLOCKERS == _NO_LAUNCH_BLOCKERS.get(case, set()), blockers
    if case == "first-preflight-holding-only-branch-and-clean":
        assert set(blockers) == _LAUNCH_BLOCKERS
    if case == "first-preflight-with-no-blocker":
        assert blockers == [] and report["green"] is True, blockers
    if case in _NO_LAUNCH:
        assert "launch" not in report
        assert _changed(before, _tree(*folders)) == [], "a preflight with nothing to consume wrote something"
        assert done.stderr == ""
        return
    assert _SEGMENT_ID.fullmatch(str(report["launch"].get("segment"))), report.get("launch")
    pins_after, lines_after = _written(fixture)
    for kind, inode in pins_after.items():
        assert inode is not None and inode != pins_before[kind], f"the launch wrote no {kind}"
    assert lines_after > lines_before, "the launch wrote no segment-record entry"


# A step log as the operator writes it, by hand or in an editor, around one boundary declaration appended as the
# refusal's line says: the bytes before it and after it (its own line feed among them), and the line of the file the
# refusal names, None where the launch runs for it.
_UNREAD = b'{"entry": "boundary-declaration"\n'
_OPERATOR_STEP_LOGS = {
    "a-lone-line-break-before-it": (b"\n", b"\n", None),
    "a-blank-line-between-it-and-an-earlier-entry": (b'{"schema": 1, "entry": "sample-note"}\n\n', b"\n", None),
    "a-line-of-spaces-after-it": (b"", b"\n   \n", None),
    # White space past ASCII, as an editor or a CJK input method leaves it, read as UTF-8 text.
    "a-line-of-ideographic-spaces-after-it": (b"", "\n\u3000\u3000\n".encode("utf-8"), None),
    "a-line-of-no-break-spaces-before-it": ("\u00a0\u00a0\n".encode("utf-8"), b"\n", None),
    # A line whose bytes are not UTF-8 is read as bytes: a Latin-1 no-break space is no white space there.
    "a-line-that-is-not-utf8-before-it": (b"\xa0\n", b"\n", 1),
    "no-line-feed-after-it": (b"", b"", None),
    "no-line-feed-after-it-and-a-blank-line-before-it": (b"\n", b"", None),
    "a-line-that-does-not-read-before-it": (_UNREAD, b"\n", 1),
    "a-line-that-does-not-read-then-a-blank-line-before-it": (_UNREAD + b"\n", b"\n", 1),
    "a-line-that-does-not-read-then-a-line-of-spaces-before-it": (_UNREAD + b"  \t\n", b"\n", 1),
    "a-blank-line-then-a-line-that-does-not-read-before-it": (b"\n" + _UNREAD, b"\n", 2),
    "a-line-that-does-not-read-after-it": (b"", b"\n" + _UNREAD, 2),
    "a-line-that-does-not-read-after-it-with-no-line-feed": (b"", b"\n\n" + _UNREAD.rstrip(b"\n"), 3),
    "itself-again-with-no-line-feed-between": (b"", b"@\n", 1),
}


@pytest.mark.parametrize("written", list(_OPERATOR_STEP_LOGS))
def test_a_step_log_line_the_operator_left(written, repository, tmp_path):
    fixture = repository
    first = _launched(fixture)
    lib = _lib()
    before, after, refused = _OPERATOR_STEP_LOGS[written]
    log = _path(fixture, "step-log")
    log.parent.mkdir(parents=True, exist_ok=True)
    line = lib.pin_common.step_log_line("boundary-declaration").encode("utf-8")
    # Appended as the operator appends it (`printf '%s\n' '<line>' >> <file>`): no cut-line entry names the bytes before.
    # `@` stands for the same line appended again, glued to one an editor saved with no line feed.
    log.write_bytes(before + line + after.replace(b"@", line))
    common = _common_dir(fixture)

    done = fixture.run(kernel_form=True)
    if refused is None:
        launch = _report(done)["launch"]
        assert launch.get("reason") == "boundary-re-pin" and launch["segment"] != first["segment"], launch
        from lib import launch_steps

        assert launch_steps.pending_entries(common) == []
        return
    # A last line that ends in no line feed looks like one a write cut off, which the next write of a decision names.
    again = ", or make the decision it was to hold again in `/ucg-resolve`, whose write names the piece"
    assert done.returncode == 1 and done.stderr.splitlines() == [
        f"UCG could not launch the segment: {log}: line {refused} is not a whole entry, and no cut-line entry right "
        f"after it names it; mend or remove that line, outside the session{again if written.endswith('with-no-line-feed') else ''}, "
        "then run preflight again."
    ], done.stderr
    if written != "a-line-that-does-not-read-before-it":
        return
    # A segment record, which UCG writes, with a line that does not read names its lines put back as UCG wrote them.
    log.write_bytes(line + b"\n")
    record = _path(fixture, "segment-record", segment_id=first["segment"], name="segment")
    record.write_bytes(record.read_bytes() + b"\n")
    lines = record.read_bytes().count(b"\n")
    with record.open("ab") as handle:
        handle.write(lib.record_io.encode_line({"schema": 1, "entry": "sample-entry"}))
    done = fixture.run(kernel_form=True)
    assert done.returncode == 1 and done.stderr.splitlines() == [
        f"UCG could not launch the segment: {record}: line {lines} is not a whole entry, and no cut-line entry right "
        "after it names it; put its lines back as UCG wrote them, outside the session, then run preflight again."
    ], done.stderr


# A boundary declaration whose `written_at` JSON reads but UCG cannot write back as a line, and what the refusal says
# the line holds.
_UNWRITABLE = {
    "nan": (b"NaN", "a number JSON does not carry (NaN, Infinity, or one too large for a float)"),
    "infinity": (b"-Infinity", "a number JSON does not carry (NaN, Infinity, or one too large for a float)"),
    "a-number-too-large-for-a-float": (b"1e999", "a number JSON does not carry (NaN, Infinity, or one too large for a float)"),
    "a-lone-surrogate": (b'"\\ud800"', "a lone surrogate (an escape such as \\ud800 with no pair)"),
}


@pytest.mark.parametrize("value", list(_UNWRITABLE))
def test_a_step_log_entry_ucg_cannot_write_back(value, repository, tmp_path, monkeypatch):
    """A step-log line that reads as JSON but that UCG cannot write back as a line, the form its hash is taken in, is a
    line that does not read: preflight's launch, a kernel script's gone start path and rearm.py's reading of the step
    log each refuse in one line naming it and the step log's way out, with no traceback, and nothing is written."""
    fixture = repository
    _launched(fixture)
    written, said = _UNWRITABLE[value]
    log = _path(fixture, "step-log")
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_bytes(b'{"schema": 1, "entry": "sample-note"}\n\n{"schema": 1, "entry": "boundary-declaration", "written_at": ' + written + b"}\n")
    refusal = (
        f"{log}: line 3 holds {said}, which UCG cannot write back as a line; mend or remove that line, outside the "
        "session"
    )
    before = _tree(_state_root(fixture))
    done = fixture.run(kernel_form=True)
    assert done.returncode == 1 and done.stderr.splitlines() == [
        f"UCG could not launch the segment: {refusal}, then run preflight again."
    ], done.stderr
    from lib import launch_steps, record_io, start_check

    common = _common_dir(fixture)
    # rearm.py reads the logs through refuse_unreadable_logs and refuses with its words; a launch's pending entries
    # read the step log alike.
    for reading in (lambda: launch_steps.refuse_unreadable_logs(common, None), lambda: launch_steps.pending_entries(common)):
        with pytest.raises(record_io.RecordError) as raised:
            reading()
        assert str(raised.value) == refusal
    # A kernel script's gone-start-path refusal asks the same records which step to name: it reads the step log as
    # one it cannot read and names preflight's launch, which then names the line.
    monkeypatch.chdir(fixture.repo)
    assert start_check._launch_named() is True
    assert _changed(before, _tree(_state_root(fixture))) == [], "a refused launch wrote something"


# Deeper than Python's JSON reader goes on each version the kernel runs on: about 1,000 levels on 3.11, and on 3.14 and
# 3.15, on the C stack, near 65,000.
_PAST_THE_READER = 200_000


@pytest.mark.parametrize(
    ("depth", "why"),
    [
        (_PAST_THE_READER, "is not a whole entry, and no cut-line entry right after it names it"),
        (900, "holds a value nested deeper than 100 levels, which UCG cannot write back as a line"),
    ],
    ids=["past-what-python-reads", "past-a-fixed-depth"],
)
def test_a_step_log_line_nested_too_deep(depth, why, repository, tmp_path, monkeypatch):
    """A step-log line nested deeper than Python's JSON reader goes is a line that does not read, and one nested past a
    fixed depth is one UCG cannot write back: preflight's launch, a kernel script's gone start path and rearm.py's
    reading of the step log each refuse in one line naming it and the step log's way out, with no traceback, and
    nothing is written."""
    fixture = repository
    _launched(fixture)
    log = _path(fixture, "step-log")
    log.parent.mkdir(parents=True, exist_ok=True)
    nested = b'{"schema": 1, "entry": "sample-note", "x": ' + b"[" * depth + b"]" * depth + b"}\n"
    line = _lib().pin_common.step_log_line("boundary-declaration").encode("utf-8")
    log.write_bytes(b'{"schema": 1, "entry": "sample-note"}\n\n' + nested + line + b"\n")
    refusal = (
        f"{log}: line 3 {why}; mend or remove that line, outside the session"
    )
    before = _tree(_state_root(fixture))
    done = fixture.run(kernel_form=True)
    assert done.returncode == 1 and done.stderr.splitlines() == [
        f"UCG could not launch the segment: {refusal}, then run preflight again."
    ], done.stderr[-2000:]
    from lib import launch_steps, record_io, start_check

    common = _common_dir(fixture)
    for reading in (lambda: launch_steps.refuse_unreadable_logs(common, None), lambda: launch_steps.pending_entries(common)):
        with pytest.raises(record_io.RecordError) as raised:
            reading()
        assert str(raised.value) == refusal
    monkeypatch.chdir(fixture.repo)
    assert start_check._launch_named() is True
    assert _changed(before, _tree(_state_root(fixture))) == [], "a refused launch wrote something"


# What a launch's record holds where the hashes of the step-log entries it consumed belong, beside the hash it wrote.
_NO_HASHES = {
    "control-the-hash-it-wrote": lambda consumed: consumed,
    "an-object": lambda consumed: [{"sample": consumed[0]}],
    "a-list": lambda consumed: [consumed],
    "a-number": lambda consumed: [7],
    "a-null": lambda consumed: [None],
    "a-number-beside-the-hash": lambda consumed: [*consumed, 7],
    "no-list": lambda consumed: consumed[0],
    "a-null-for-the-list": lambda consumed: None,
}


@pytest.mark.parametrize("held", list(_NO_HASHES))
def test_consumed_hashes_that_are_no_text_end_every_reading(held, repository, monkeypatch):
    """A segment record whose launch names what it consumed by anything but a list of hashes does not say which entries
    those are. Passed over, the declaration it consumed would be pending again: the launch refuses in one line naming the
    record and the way out, with no traceback, and writes nothing. The control finds nothing pending and launches nothing."""
    fixture = repository
    _launched(fixture)
    _declare(fixture, "boundary-declaration")
    segment = _launched(fixture)["segment"]
    record = _path(fixture, "segment-record", segment_id=segment, name="segment")
    entries = _segment_record(fixture, segment)
    [launch] = [entry for entry in entries if entry.get("entry") == "launch"]
    assert len(launch["consumed_step_log_entries"]) == 1
    launch["consumed_step_log_entries"] = _NO_HASHES[held](launch["consumed_step_log_entries"])
    record.write_bytes(b"".join(map(_lib().record_io.encode_line, entries)))
    from lib import launch_steps, record_io, start_check

    common = _common_dir(fixture)
    before = _tree(_state_root(fixture))
    done = fixture.run(kernel_form=True)
    if held.startswith("control"):
        assert "launch" not in _report(done) and launch_steps.pending_entries(common) == []
        return
    refusal = (
        f"{record}: its launch entry holds no list of hashes under consumed_step_log_entries, so what it consumed is not "
        "known; put its lines back as UCG wrote them, outside the session"
    )
    assert done.returncode == 1 and done.stdout == "", (done.returncode, done.stdout, done.stderr)
    assert done.stderr.splitlines() == [f"UCG could not launch the segment: {refusal}, then run preflight again."], done.stderr
    # Each script that asks whether a launch is due, or which entry waits for one, reads it alike.
    for reading in (launch_steps.pending_entries, launch_steps.launch_due, launch_steps.clearing_entry):
        with pytest.raises(record_io.RecordError) as raised:
            reading(common)
        assert str(raised.value) == refusal
    # A kernel script whose start path is gone names preflight's launch, which then names the record.
    monkeypatch.chdir(fixture.repo)
    assert start_check._launch_named() is True
    assert _changed(before, _tree(_state_root(fixture))) == [], "a refused launch wrote something"


@pytest.mark.parametrize("mode", ["--rollup", "--assert-armed"])
def test_report_modes_launch_nothing(mode, repository):
    """Preflight's two report modes return before the launch: on a repository no launch has pinned, where the
    default mode would launch, they print no `launch` key and write no pin copy, no pin history and no segment
    folder, and the roll-up makes no state root. The resume's manifest may write under the state root, so no more
    is asked of it."""
    fixture = repository
    done = fixture.run(args=(mode,))
    assert done.returncode in (0, 1), f"exit {done.returncode}\n{done.stdout}{done.stderr}"
    printed = json.loads(done.stdout)
    assert "launch" not in printed, printed
    for kind in ("pin-copy-1", "pin-copy-2", "pin-history-copy", "pin-history"):
        assert not _path(fixture, kind).exists(), f"{mode} wrote {kind}"
    assert not (_state_root(fixture) / "segments").exists(), f"{mode} wrote a segment folder"
    if mode == "--rollup":
        assert not _state_root(fixture).exists(), "the roll-up made a state root"


# ---------------------------------------------------------------------------
# The carrier holds each entry's hash first
# ---------------------------------------------------------------------------


def _carrier_problems(calls: list[dict], histories: list[str]) -> list[str]:
    """Each pin-history append whose entry's hash the current segment's record did not carry when it began."""
    return [
        f"{call['path']}: {call['record'].get('class')} entry appended before its carrier held its hash"
        for call in calls
        if call["call"] == "append" and call["path"] in histories and _entry_hash(call["record"]) not in call["carried"]
    ]


_BROKEN = [("opt-in", "broken-state-ruling"), ("launch", "boundary-re-pin")]
# A segment folder later than the launched one, cut off after its launch plan-row record, before its record: no
# segment's yet, so the launched segment stays the current one.
_CUT_OFF = "seg-20991231T235959Z"
_CARRIED = {
    "first-launch": [("launch", "first-launch")],
    "boundary-re-pin": [("launch", "boundary-re-pin")],
    "pin-break": [("ruling", "pin-break")],
    "pin-break-past-a-folder-cut-off-before-its-record": [("ruling", "pin-break")],
    "broken-state-ruling": _BROKEN,
    "broken-state-ruling-with-a-history-copy-gone": _BROKEN,
}


@pytest.mark.parametrize("launch", [*_CARRIED, "seeded-entry-appended-before-its-carrier"])
def test_carrier_holds_entry_hash(launch, repository, tmp_path):
    fixture = repository
    histories = _history_paths(fixture)
    if launch == "seeded-entry-appended-before-its-carrier":
        entry = {"schema": 1, "class": "launch", "reason": "first-launch"}
        calls = [{"call": "append", "path": histories[0], "record": entry, "carried": []}]
        assert _carrier_problems(calls, histories)
        return
    first = None if launch == "first-launch" else _launched(fixture)
    old = {}
    if launch == "boundary-re-pin":
        _declare(fixture, "boundary-declaration", segment=first["segment"])
    elif launch == "pin-break":
        _change_pinned_input(fixture)
        # An entry of the segment that carries no pin digest, after the launch's.
        record = _path(fixture, "segment-record", segment_id=first["segment"], name="segment")
        _lib().record_io.append(record, {"schema": 1, "entry": "verdict", "segment": first["segment"], "story": _STORY})
        _declare(fixture, "pin-break-ruling", segment=first["segment"], story=_STORY)
    elif launch == "pin-break-past-a-folder-cut-off-before-its-record":
        _change_pinned_input(fixture)
        cut = _path(fixture, "segment-record", segment_id=_CUT_OFF, name="plan-rows-launch")
        cut.parent.mkdir()
        _lib().record_io.append(cut, {"schema": 1, "entry": "plan-rows", "point": "launch", "epic": "61", "segment": _CUT_OFF, "rows": []})
        _declare(fixture, "pin-break-ruling", segment=_CUT_OFF, story=_STORY)
    elif launch.startswith("broken-state-ruling"):
        gone = "pin-copy-2" if launch == "broken-state-ruling" else "pin-history"
        _path(fixture, gone).unlink()
        old = {kind: _path(fixture, kind).read_bytes() for kind in ("pin-history-copy", "pin-history") if _path(fixture, kind).exists()}
        entries = ["sample-entry"] if launch == "broken-state-ruling" else "sample-entry"
        _declare(fixture, "broken-state-ruling", entries=entries, standing="pin-history-copy")
    trace = tmp_path / "trace.json"

    printed = _report(fixture.run(trace=trace))["launch"]

    calls = json.loads(trace.read_text(encoding="utf-8"))
    assert _carrier_problems(calls, histories) == []
    appended = [call["record"] for call in calls if call["call"] == "append" and call["path"] == histories[0]]
    assert [(entry["class"], entry["reason"]) for entry in appended] == _CARRIED[launch]
    # The carrier: the new segment's record, or for a pin break the current one's.
    segment = printed["segment"]
    if launch.startswith("pin-break"):
        # Past a folder cut off before its record too: that folder is no segment's.
        assert segment == first["segment"]
    elif first is not None:
        assert segment != first["segment"]
    carrier = _segment_record(fixture, segment)[-1]
    assert carrier["pin_history_hashes"] == [_entry_hash(entry) for entry in appended]
    if launch.startswith("pin-break"):
        # The old pin digest the current segment's record holds.
        assert (appended[0]["old_pin_digest"], appended[0]["new_pin_digest"]) == (first["pin_digest"], printed["pin_digest"])
        assert first["pin_digest"] != printed["pin_digest"] and "workflow_values" not in carrier
    if launch.startswith("broken-state-ruling"):
        # The old copies kept under the new segment's stamp, both copies started afresh.
        stamp = segment[len("seg-") :]
        dated = {"pin-history-copy": "old-pin-history-copy", "pin-history": "old-pin-history"}
        for kind in dated:
            kept = _path(fixture, dated[kind], date=stamp)
            assert (kept.read_bytes() if kept.exists() else None) == old.get(kind)
            assert _history(fixture, kind) == appended
        hashes = {kind: hashlib.sha256(data).hexdigest() for kind, data in old.items()}
        assert appended[0]["old_copy_hashes"] == {kind: hashes.get(kind) for kind in dated}
        assert appended[0]["entries"] == (["sample-entry"] if launch == "broken-state-ruling" else [])


# ---------------------------------------------------------------------------
# A launch that cannot place, make or read what it writes refuses in one line
# ---------------------------------------------------------------------------

# Each case: the words the refusal must hold (none: the launch waits and the report prints).
_REFUSALS = {
    "a-relative-state-root-base": ("ULTRACODE_STATE_ROOT is 'sample-relative-base'", "Set ULTRACODE_STATE_ROOT to an absolute path"),
    "a-state-root-base-this-account-cannot-write": ("could not make its state root", "ULTRACODE_STATE_ROOT"),
    "a-manifest-input-that-cannot-be-read": ("bmad-testarch-trace/SKILL.md cannot be read", "make it readable again"),
    "a-pin-break-whose-launch-plan-row-record-cannot-be-read": ("plan-rows-launch.jsonl cannot be read", "make it readable again"),
    "a-relative-state-root-base-while-the-launch-waits-on-a-blocker": None,
    "a-segments-folder-this-account-cannot-write-at-a-boundary-launch": ("/segments", "cannot be read or written", "Permission denied"),
    "a-segments-folder-this-account-cannot-read-while-the-launch-waits-on-a-blocker": (
        "/segments",
        "cannot be read or written",
        "Permission denied",
    ),
}
# The cases that take a permission away: an account that bypasses permissions cannot hold them.
_PERMISSION_REFUSALS = (
    "a-state-root-base-this-account-cannot-write",
    "a-manifest-input-that-cannot-be-read",
    "a-pin-break-whose-launch-plan-row-record-cannot-be-read",
    "a-segments-folder-this-account-cannot-write-at-a-boundary-launch",
    "a-segments-folder-this-account-cannot-read-while-the-launch-waits-on-a-blocker",
)


@pytest.mark.parametrize("case", list(_REFUSALS))
def test_launch_refusal_in_one_line(case, repository, tmp_path):
    fixture = repository
    if case in _PERMISSION_REFUSALS and os.geteuid() == 0:
        pytest.skip("an account that bypasses permissions reads and writes every folder")
    env = dict(fixture.env)
    locked = None
    if "relative-state-root-base" in case:
        env["ULTRACODE_STATE_ROOT"] = "sample-relative-base"
    if case == "a-state-root-base-this-account-cannot-write":
        locked = tmp_path / "sample-locked-folder"
        locked.mkdir()
        env["ULTRACODE_STATE_ROOT"] = str(locked / "state-base")
        locked.chmod(0o555)
    elif case == "a-manifest-input-that-cannot-be-read":
        locked = fixture.repo / ".claude" / "skills" / "bmad-testarch-trace" / "SKILL.md"
        locked.chmod(0o000)
    elif case == "a-pin-break-whose-launch-plan-row-record-cannot-be-read":
        first = _launched(fixture)
        # UCG's Stop hook taken out by hand, so an arming would write the settings file again.
        settings_file = fixture.repo / ".claude" / "settings.local.json"
        settings = json.loads(settings_file.read_text(encoding="utf-8"))
        settings["hooks"].pop("Stop")
        settings_file.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
        _change_pinned_input(fixture)
        _declare(fixture, "pin-break-ruling", segment=first["segment"], story=_STORY)
        locked = _path(fixture, "segment-record", segment_id=first["segment"], name="plan-rows-launch")
        before = _tree(fixture.state_base, _common_dir(fixture) / "ucg", settings_file.parent)
        locked.chmod(0o000)
    elif case.startswith("a-segments-folder"):
        first = _launched(fixture)
        locked = _state_root(fixture) / "segments"
        if case.endswith("boundary-launch"):
            _declare(fixture, "boundary-declaration", segment=first["segment"])
            locked.chmod(0o555)
        else:
            (fixture.repo / "pytest.ini").unlink()
            locked.chmod(0o311)
    elif case.endswith("waits-on-a-blocker"):
        (fixture.repo / "pytest.ini").unlink()
    try:
        done = fixture.run(env=env)
    finally:
        if locked is not None:
            locked.chmod(0o755 if locked.is_dir() else 0o644)

    assert "Traceback" not in done.stderr, done.stderr
    assert not (fixture.home / "sample-relative-base").exists(), "a relative state root was made"
    words = _REFUSALS[case]
    if words is None:
        report = _report(done)
        assert report["launch"] == {"waits_on": ["framework_present"]}
        return
    assert done.returncode == 1 and done.stdout == "", (done.returncode, done.stdout)
    lines = done.stderr.strip().splitlines()
    assert len(lines) == 1, lines
    assert all(word in lines[0] for word in words), lines[0]
    assert "then run preflight again" in lines[0], lines[0]
    if case == "a-manifest-input-that-cannot-be-read":
        # Read before the launch writes anything: no hooks armed, no segment folder.
        assert not (fixture.repo / ".claude" / "settings.local.json").exists(), "the refused launch armed the hooks"
        assert _segments(fixture) == [], "the refused launch wrote a segment folder"
    if case == "a-pin-break-whose-launch-plan-row-record-cannot-be-read":
        # Read before the pin break writes anything: the hooks not armed again, no record, pin or history written.
        assert _changed(before, _tree(fixture.state_base, _common_dir(fixture) / "ucg", fixture.repo / ".claude")) == []


# Each personal skills folder that holds no skill Claude Code on this account can load, and how it is made.
_UNUSABLE_PERSONAL_FOLDERS = ["a-file", "a-dangling-link", "a-folder-this-account-cannot-search"]


@pytest.mark.parametrize("case", _UNUSABLE_PERSONAL_FOLDERS)
def test_launch_past_a_personal_skills_folder_holding_no_skill(case, repository, tmp_path):
    fixture = repository
    if case == "a-folder-this-account-cannot-search" and os.geteuid() == 0:
        pytest.skip("an account that bypasses permissions searches every folder")
    lib = _lib()
    personal = Path(fixture.env["CLAUDE_CONFIG_DIR"]) / "skills"
    personal.parent.mkdir(parents=True, exist_ok=True)
    if case == "a-file":
        personal.write_text("sample text, no folder\n", encoding="utf-8")
    elif case == "a-dangling-link":
        os.symlink(tmp_path / "sample-gone-folder", personal)
    else:
        (personal / "ultracode-goal").mkdir(parents=True)
        (personal / "ultracode-goal" / "SKILL.md").write_text("# a personal copy\n", encoding="utf-8")
        personal.chmod(0o000)
    try:
        done = fixture.run()
    finally:
        if case == "a-folder-this-account-cannot-search":
            personal.chmod(0o755)

    assert "Traceback" not in done.stderr, done.stderr
    report = _report(done)
    assert "segment" in report["launch"], report["launch"]
    assert [blocker["id"] for blocker in report["blockers"] if "skill" in blocker["id"]] == [], report["blockers"]
    pin = lib.record_io.read(_path(fixture, "pin-copy-1"), schema=1)
    absent = lib.record_io.canonical_hash([[".", "absent", ""]])
    personal_inputs = {name: value for name, value in pin["manifest"].items() if name.startswith("personal-skills/")}
    assert personal_inputs and set(personal_inputs.values()) == {absent}, personal_inputs


# ---------------------------------------------------------------------------
# A launch stopped right after a write
# ---------------------------------------------------------------------------

# Written into a copy of preflight_check.py before its main guard: each writer named wrapped so that the process stops
# (as a killed one does, with no cleanup) right after the write the case names.
_STOPS = {
    "arming": """
_real_arm = launch_steps.arm


def _arm_then_stop(*args, **kwargs):
    done = _real_arm(*args, **kwargs)
    os._exit(75)


launch_steps.arm = _arm_then_stop
""",
    "pin-write-entry": """
_real_record = launch_steps.write_segment_record


def _record_then_stop(common_dir, segment_id, entries):
    _real_record(common_dir, segment_id, entries)
    if any(entry.get("entry") == "pin-write" for entry in entries):
        os._exit(75)


launch_steps.write_segment_record = _record_then_stop
""",
    "pin-history": """
_real_append_history = pin_common.append_history


def _append_history_then_stop(common_dir, entry):
    done = _real_append_history(common_dir, entry)
    os._exit(75)


pin_common.append_history = _append_history_then_stop
""",
    "launch-plan-row-record": """
_real_plan_rows = _write_plan_rows


def _write_plan_rows(common_dir, segment, name, point, epic, rows):
    _real_plan_rows(common_dir, segment, name, point, epic, rows)
    if name == pin_common.LAUNCH_PLAN_ROWS:
        os._exit(75)
""",
}
# Stopping after pin copy 1 or after both: record_io.replace wrapped, the process stopped after that many pin copies.
_PIN_COPY_STOP = """
_real_replace = record_io.replace
_pin_copies = []


def _replace_then_stop(path, record):
    _real_replace(path, record)
    if Path(path).name == "pin.json":
        _pin_copies.append(path)
        if len(_pin_copies) == {count}:
            os._exit(75)


record_io.replace = _replace_then_stop
"""
# Each case: the launch stopped (a first launch or a boundary re-pin), the write it stops after, whether a pin witness
# remains, and the opt-in state then read.
_CUTS = {
    "first-launch-stopped-right-after-arming": ("first", "arming", False, "never"),
    "first-launch-stopped-after-its-pin-write-entry": ("first", "pin-write-entry", True, "broken"),
    "first-launch-stopped-after-pin-copy-1": ("first", _PIN_COPY_STOP.replace("{count}", "1"), True, "broken"),
    "first-launch-stopped-after-both-pin-copies": ("first", _PIN_COPY_STOP.replace("{count}", "2"), True, "broken"),
    "first-launch-stopped-after-its-pin-history-entry": ("first", "pin-history", True, "entries"),
    "boundary-re-pin-stopped-after-its-launch-plan-row-record": ("boundary", "launch-plan-row-record", True, "entries"),
}


@pytest.mark.parametrize("case", list(_CUTS))
def test_launch_stopped_after_a_write(case, repository, tmp_path):
    fixture = repository
    lib = _lib()
    launch, stop, witness, state = _CUTS[case]
    insertion = _STOPS.get(stop, stop)
    script = _seeded_copy(tmp_path, "preflight_check.py", insertion, wraps=(), before=_MAIN_GUARD)
    first = None
    if launch == "boundary":
        first = _launched(fixture)
        _declare(fixture, "boundary-declaration", segment=first["segment"])

    done = fixture.run(script=script)

    assert done.returncode == 75, f"exit {done.returncode}\n{done.stdout}{done.stderr}"
    common_dir = _common_dir(fixture)
    assert lib.pin_common.has_pin(common_dir) is witness
    assert lib.pin_common.opt_in_state(common_dir).state == state
    if launch != "boundary":
        return
    # The new segment's folder is the latest, and its record names the start path the launch recorded.
    current = lib.pin_common.current_segment(common_dir)
    assert current is not None and current > first["segment"]
    start = first["interpreter"]["start_path"]
    held = [entry.get("start_path") for entry in _segment_record(fixture, current) if "start_path" in entry]
    assert held == [start], held
    # The start-time self-check still refuses preflight started in another form from the repository.
    refused = fixture.run(cwd=fixture.repo, kernel_form=False)
    assert refused.returncode == 1 and "refuses to start" in refused.stderr, (refused.returncode, refused.stderr)
    assert "launch" not in refused.stdout
    # The guard, as armed, still denies that start with its kernel-form rule.
    settings = json.loads((fixture.repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
    guard = [item["command"] for group in settings["hooks"]["PreToolUse"] for item in group["hooks"]]
    assert len(guard) == 1, guard
    command = f"{sys.executable} {_SCRIPTS / 'preflight_check.py'} --project-root . --epic 61"
    event = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(fixture.repo)}
    judged = subprocess.run(
        ["/bin/sh", "-c", guard[0]], cwd=fixture.repo, env=fixture.env, input=json.dumps(event), capture_output=True, text=True, timeout=180
    )
    output = json.loads(judged.stdout or "{}").get("hookSpecificOutput", {})
    assert output.get("permissionDecision") == "deny", (judged.returncode, judged.stdout, judged.stderr)
    assert "G-kernel-form-02" in output.get("permissionDecisionReason", ""), output


# ---------------------------------------------------------------------------
# A launch after one refused or stopped before its end
# ---------------------------------------------------------------------------

# Written into a copy of preflight_check.py before its main guard: the step-log listing written, the process stops.
_LISTING_STOP = """
_real_listing = launch_steps.list_step_log


def _listing_then_stop(*args, **kwargs):
    done = _real_listing(*args, **kwargs)
    os._exit(75)


launch_steps.list_step_log = _listing_then_stop
"""
# Written into a copy of preflight_check.py before its main guard: the new segment record's first entries written,
# the process stops, before the launch plan-row record and the launch entry.
_RECORD_STOP = """
_real_first_record = launch_steps.write_segment_record


def _first_record_then_stop(common_dir, segment_id, entries):
    _real_first_record(common_dir, segment_id, entries)
    if any(entry.get("entry") == "interpreter" for entry in entries):
        os._exit(75)


launch_steps.write_segment_record = _first_record_then_stop
"""
_AFTER_HALF_MADE = [
    "boundary-re-pin-after-one-stopped-past-its-segment-record",
    "boundary-re-pin-after-one-stopped-past-its-step-log-listing",
    "first-launch-after-one-stopped-past-its-segment-record",
]


def _gh_on_path(fixture, tmp_path: Path) -> str:
    """A gh put on PATH, ahead of none: its path as PATH gives it."""
    gh = tmp_path / "gh-install" / "gh-sample"
    gh.parent.mkdir()
    gh.write_text("#!/bin/sh\nprintf 'gh version 0.0.0 (sample)\\n'\n", encoding="utf-8")
    gh.chmod(0o755)
    os.symlink(gh, fixture.bin / "gh")
    return str(fixture.bin / "gh")


@pytest.mark.parametrize("case", _AFTER_HALF_MADE)
def test_launch_after_a_half_made_segment(case, repository, tmp_path):
    """A launch after one stopped past its segment record's first entries, before its launch entry, which leaves a
    half-made segment: its changes and its step-log listing are told against the last completed launch, never
    against that segment, and a first launch after a first launch stopped that way is still a first launch, with no
    change."""
    fixture = repository
    lib = _lib()
    first = None
    if case.startswith("boundary"):
        first = _launched(fixture)
        assert first["tool_paths"]["gh"] is None
    gh = _gh_on_path(fixture, tmp_path)
    if first is not None:
        declared = _declare(fixture, "boundary-declaration", segment=first["segment"])
    stop = _RECORD_STOP if case.endswith("stopped-past-its-segment-record") else _LISTING_STOP
    stopped = fixture.run(script=_seeded_copy(tmp_path, "preflight_check.py", stop, wraps=(), before=_MAIN_GUARD))
    assert stopped.returncode == 75, stopped.stderr
    half_made = _segments(fixture)[-1]
    assert half_made != (first or {}).get("segment")
    entries = [entry.get("entry") for entry in _segment_record(fixture, half_made)]
    assert "interpreter" in entries and "launch" not in entries, entries

    later = _launched(fixture)

    assert later["segment"] > half_made
    if first is None:
        assert later["reason"] == "first-launch" and later["changes"] == [], later
        assert lib.pin_common.last_launch_segment(_common_dir(fixture)) == later["segment"]
        return
    assert later["reason"] == "boundary-re-pin", later
    changed = {change["field"]: (change["old"], change["new"]) for change in later["changes"]}
    assert changed.get("gh") == (None, gh), later["changes"]
    assert [entry.get("entry") for entry in later["step_log_listing"]["entries"]] == ["boundary-declaration"], later["step_log_listing"]
    assert later["consumed"] == [_entry_hash(declared)], later["consumed"]


# ---------------------------------------------------------------------------
# An append stopped between its two writes, then the next launch
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("launch", ["pin-break", "boundary-re-pin"])
def test_next_launch_mends_a_stopped_append(launch, repository):
    fixture = repository
    lib = _lib()
    first = _launched(fixture)
    common_dir = _common_dir(fixture)
    # A pin-history append stopped between its two writes: its hash in the segment's record, its line in the
    # common-dir copy alone.
    stopped = {"schema": 1, "class": "ruling", "reason": "pin-break", "segment": first["segment"], "written_at": lib.record_io.utc_time()}
    record = _path(fixture, "segment-record", segment_id=first["segment"], name="segment")
    lib.record_io.append(record, {"schema": 1, "entry": "sample-carrier", "segment": first["segment"], "pin_history_hashes": [_entry_hash(stopped)]})
    lib.record_io.append(_path(fixture, "pin-history-copy"), stopped)
    assert lib.pin_common.opt_in_state(common_dir).state == "entries"
    if launch == "pin-break":
        _change_pinned_input(fixture)
        _declare(fixture, "pin-break-ruling", segment=first["segment"], story=_STORY)
    else:
        _declare(fixture, "boundary-declaration", segment=first["segment"])

    printed = _launched(fixture)

    assert printed["reason"] == launch
    assert (printed["segment"] == first["segment"]) is (launch == "pin-break")
    common, state = (_path(fixture, kind).read_bytes() for kind in ("pin-history-copy", "pin-history"))
    assert common == state, "the next launch left the two pin-history copies apart"
    following = ("ruling", "pin-break") if launch == "pin-break" else ("launch", "boundary-re-pin")
    assert [(entry["class"], entry["reason"]) for entry in _history(fixture, "pin-history")] == [
        ("launch", "first-launch"),
        ("ruling", "pin-break"),
        following,
    ]
    assert tuple(lib.pin_common.opt_in_state(common_dir)) == ("entries", ())


@pytest.mark.parametrize("listing", ["a-last-line-with-no-end", "a-last-line-whose-end-is-text", "no-line-with-an-integer-end"])
def test_listing_read_past_a_line_with_no_integer_end(listing, repository):
    """The next launch reads the last listing from its latest line that holds an integer end (`to`), and from the
    step log's first entry where no line does, with no traceback."""
    fixture = repository
    lib = _lib()
    first = _launched(fixture)
    declared = _declare(fixture, "boundary-declaration", segment=first["segment"])
    path = _path(fixture, "segment-record", segment_id=first["segment"], name="step-log-listing")
    bad = {"schema": 1, "segment": first["segment"], "listed_at": lib.record_io.utc_time(), "from": 0, "entries": []}
    if listing == "a-last-line-whose-end-is-text":
        bad["to"] = "5"
    if listing == "no-line-with-an-integer-end":
        path.unlink()
    lib.record_io.append(path, bad)

    later = _launched(fixture)

    assert [entry.get("entry") for entry in later["step_log_listing"]["entries"]] == ["boundary-declaration"], later
    assert later["step_log_listing"]["from"] == 0 and later["consumed"] == [_entry_hash(declared)]


# ---------------------------------------------------------------------------
# A launch whose write failed, then preflight again
# ---------------------------------------------------------------------------

# Written into a copy of preflight_check.py before its main guard: the write the case names fails, as a write to a
# file this account cannot write fails, before it lands; every other write goes ahead.
_FAILURE = """
import errno as _errno


def _seeded_failure(path):
    raise OSError(_errno.EACCES, "Permission denied (seeded)", str(path))


"""
_FAILS = {
    "segment-record": """
_real_record = launch_steps.write_segment_record


def _record_or_fail(common_dir, segment_id, entries):
    if any(entry.get("entry") == "interpreter" for entry in entries):
        _seeded_failure(segment_id)
    _real_record(common_dir, segment_id, entries)


launch_steps.write_segment_record = _record_or_fail
""",
    "launch-plan-row-record": """
_real_plan_rows = _write_plan_rows


def _write_plan_rows(common_dir, segment, name, point, epic, rows):
    if name == pin_common.LAUNCH_PLAN_ROWS:
        _seeded_failure(name)
    _real_plan_rows(common_dir, segment, name, point, epic, rows)
""",
    "step-log-listing": """
def _listing_fails(common_dir, segment_id, since):
    _seeded_failure(segment_id)


launch_steps.list_step_log = _listing_fails
""",
    "pin-write-entry": """
_real_record = launch_steps.write_segment_record


def _record_or_fail(common_dir, segment_id, entries):
    if any(entry.get("entry") == "pin-write" for entry in entries):
        _seeded_failure(segment_id)
    _real_record(common_dir, segment_id, entries)


launch_steps.write_segment_record = _record_or_fail
""",
    "tip-record": """
def _write_segment_open(project_root, common_dir, segment, epic_branch, protected, remote):
    _seeded_failure(segment)
""",
    "pin-copy-1": """
_real_replace = record_io.replace


def _replace_or_fail(path, record):
    if Path(path).name == "pin.json" and Path(path).parent.name == "ucg":
        _seeded_failure(path)
    _real_replace(path, record)


record_io.replace = _replace_or_fail
""",
    "pin-copy-2": """
_real_replace = record_io.replace


def _replace_or_fail(path, record):
    if Path(path).name == "pin.json" and Path(path).parent.name == "pin":
        _seeded_failure(path)
    _real_replace(path, record)


record_io.replace = _replace_or_fail
""",
    "pin-history-copy": """
_real_append = record_io.append


def _append_or_fail(path, record):
    if Path(path).name == "pin-history.jsonl":
        _seeded_failure(path)
    _real_append(path, record)


record_io.append = _append_or_fail
""",
    "pin-history": """
_real_append = record_io.append


def _append_or_fail(path, record):
    if Path(path).name == "history.jsonl" and Path(path).parent.name == "pin":
        _seeded_failure(path)
    _real_append(path, record)


record_io.append = _append_or_fail
""",
    "launch-entry": """
_real_record = launch_steps.write_segment_record


def _record_or_fail(common_dir, segment_id, entries):
    if any(entry.get("entry") == "launch" for entry in entries):
        _seeded_failure(segment_id)
    _real_record(common_dir, segment_id, entries)


launch_steps.write_segment_record = _record_or_fail
""",
    "pin-break-consumed-entry": """
_real_record = launch_steps.write_segment_record


def _record_or_fail(common_dir, segment_id, entries):
    if any(entry.get("entry") == "pin-break-consumed" for entry in entries):
        _seeded_failure(segment_id)
    _real_record(common_dir, segment_id, entries)


launch_steps.write_segment_record = _record_or_fail
""",
}
# The writes of each kind of launch: a pin break writes no segment record's first entries, plan rows, tip record or
# launch entry, and only a pin break writes a pin-break-consumed entry.
_LAUNCH_WRITES = [name for name in _FAILS if name != "pin-break-consumed-entry"]
_PIN_BREAK_WRITES = ["step-log-listing", "pin-write-entry", "pin-copy-1", "pin-copy-2", "pin-history-copy", "pin-history", "pin-break-consumed-entry"]


def _armed_guard(fixture) -> str:
    settings = json.loads((fixture.repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
    guard = [item["command"] for group in settings["hooks"]["PreToolUse"] for item in group["hooks"]]
    assert len(guard) == 1, guard
    return guard[0]


def _guard_decides(fixture, command: str) -> tuple[str, str]:
    """The armed guard's decision on a Bash call of `command`, started as Claude Code starts it: allow or deny, and
    the reason."""
    event = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(fixture.repo)}
    judged = subprocess.run(
        ["/bin/sh", "-c", _armed_guard(fixture)], cwd=fixture.repo, env=fixture.env, input=json.dumps(event), capture_output=True, text=True, timeout=180
    )
    assert judged.returncode in (0, 2) and "Traceback" not in judged.stderr, (judged.returncode, judged.stderr)
    output = json.loads(judged.stdout or "{}").get("hookSpecificOutput", {})
    return output.get("permissionDecision", "allow"), output.get("permissionDecisionReason", "")


def _kernel_call(fixture, scripts: Path = _SCRIPTS) -> str:
    """A kernel call in the kernel start form on the start path the current segment's record holds, of the copy of
    the skill whose scripts folder is `scripts`."""
    start = _report_start_path(fixture)
    return f"{shlex.quote(start)} -I -S -B {shlex.quote(str(scripts / 'gate_eval.py'))} --help"


def _report_start_path(fixture) -> str:
    sys.path.insert(0, str(_SCRIPTS)) if str(_SCRIPTS) not in sys.path else None
    from lib import start_check

    start = start_check.recorded_start_path(_common_dir(fixture))
    assert start is not None, "no segment record holds a start path"
    return start


def _completed(fixture, printed: dict, scripts: Path = _SCRIPTS) -> list[str]:
    """What is wrong with a launch preflight completed: its segment current and holding a `launch` entry, the pin sound
    and naming that segment, and the armed guard letting through a kernel call of the copy whose scripts folder is
    `scripts`, the one the launch armed from."""
    lib = _lib()
    common = _common_dir(fixture)
    problems = []
    if lib.pin_common.current_segment(common) != printed["segment"]:
        problems.append(f"the current segment is {lib.pin_common.current_segment(common)}, not {printed['segment']}")
    if "launch" not in [entry.get("entry") for entry in _segment_record(fixture, printed["segment"])]:
        problems.append("the launch's segment holds no launch entry")
    if lib.pin_common.opt_in_state(common).state != "entries":
        problems.append(f"the pin reads {lib.pin_common.opt_in_state(common).state}")
    if json.loads(_path(fixture, "pin-copy-1").read_bytes())["segment"] != printed["segment"]:
        problems.append("pin copy 1 names another segment")
    decision, reason = _guard_decides(fixture, _kernel_call(fixture, scripts))
    if decision != "allow":
        problems.append(f"the guard refuses a kernel call: {reason[:300]}")
    return problems


@pytest.mark.parametrize(
    ("launch", "write"),
    [
        *[("first-launch", write) for write in _LAUNCH_WRITES],
        *[("boundary-re-pin", write) for write in _LAUNCH_WRITES],
        *[("pin-break", write) for write in _PIN_BREAK_WRITES],
    ],
)
def test_launch_again_after_a_failed_write(launch, write, repository, tmp_path):
    fixture = repository
    lib = _lib()
    first = None
    if launch == "boundary-re-pin":
        first = _launched(fixture)
        declared = _declare(fixture, "boundary-declaration", segment=first["segment"])
    if launch == "pin-break":
        first = _launched(fixture)
        old_digest = first["pin_digest"]
        _change_pinned_input(fixture)
        declared = _declare(fixture, "pin-break-ruling", segment=first["segment"], story=_STORY)
    script = _seeded_copy(tmp_path, "preflight_check.py", _FAILURE + _FAILS[write], wraps=(), before=_MAIN_GUARD)

    failed = fixture.run(script=script)

    assert failed.returncode == 1 and "Traceback" not in failed.stderr, (failed.returncode, failed.stderr)
    assert "Permission denied (seeded)" in failed.stderr and "then run preflight again" in failed.stderr, failed.stderr

    again = _launched(fixture)

    assert _completed(fixture, again) == []
    assert again["reason"] == launch, again["reason"]
    if first is not None:
        assert again["consumed"] == [_entry_hash(declared)], again["consumed"]
    if launch == "boundary-re-pin":
        assert lib.pin_common.last_launch_segment(_common_dir(fixture)) == again["segment"] != first["segment"]
    if launch == "pin-break":
        # The pin break ran again under the same segment, its ruling naming the pin the launch wrote as the old one.
        assert again["segment"] == first["segment"]
        rulings = [entry for entry in _history(fixture, "pin-history") if entry["class"] == "ruling"]
        assert [(entry["old_pin_digest"], entry["new_pin_digest"]) for entry in rulings][-1] == (old_digest, again["pin_digest"]), rulings
    # Nothing due once it completed.
    assert "launch" not in _report(fixture.run())


# ---------------------------------------------------------------------------
# A launch after launches that failed in a row
# ---------------------------------------------------------------------------

# Each case: how many first launches fail in a row, the write the first one fails at, and the write each later one
# fails at.
_IN_A_ROW = [(count, first, later) for count in (2, 3) for first in _LAUNCH_WRITES for later in _LAUNCH_WRITES]
# Written into a copy of preflight_check.py before its main guard: the write SAMPLE_FAILING_WRITE names fails as _FAILS
# has it fail.
_FAILING_WRITE = f"""
_seeded_failures = {({write: _FAILURE + text for write, text in _FAILS.items()})!r}
if os.environ.get("SAMPLE_FAILING_WRITE"):
    exec(_seeded_failures[os.environ["SAMPLE_FAILING_WRITE"]], globals())
"""


@pytest.mark.parametrize(
    ("count", "first", "later"), _IN_A_ROW, ids=[f"{count}-in-a-row-at-{first}-then-at-{later}" for count, first, later in _IN_A_ROW]
)
def test_launch_completes_after_launches_failed_in_a_row(count, first, later, repository, tmp_path):
    """First launches that fail in a row, the first at one write and each later one at another, each saying to run
    preflight again: whatever pin pair the failed ones left half-written, the earliest of them included, the next
    preflight completes the launch, and nothing is due once it completed. Every failed launch runs one copy of the
    scripts, as one installed skill does, so each arms UCG's hooks from the same folder."""
    fixture = repository
    script = _seeded_copy(tmp_path, "preflight_check.py", _FAILING_WRITE, wraps=(), before=_MAIN_GUARD)
    for write in [first, *[later] * (count - 1)]:
        failed = fixture.run(script=script, env=dict(fixture.env, SAMPLE_FAILING_WRITE=write))
        assert failed.returncode == 1 and "Traceback" not in failed.stderr, (write, failed.returncode, failed.stderr)
        assert "Permission denied (seeded)" in failed.stderr and "then run preflight again" in failed.stderr, failed.stderr

    again = _launched(fixture)

    assert _completed(fixture, again) == []
    assert again["reason"] == "first-launch", again["reason"]
    assert "launch" not in _report(fixture.run())


# ---------------------------------------------------------------------------
# A pin pair broken by another cause beside a half-made segment
# ---------------------------------------------------------------------------

# A pin-history line of a launch no segment of this repository made.
_OTHER_LAUNCH = {"schema": 1, "class": "launch", "reason": "first-launch", "segment": "seg-20200101T000000Z", "written_at": "2020-01-01T00:00:00Z"}
# The pin library's check of a pin pair a stopped launch left half-written, accepting every pair: written at the end
# of lib/pin_common.py, where it binds the name again.
_ACCEPTS_EVERY_PAIR = """


def half_written_by(common_dir, segment):
    return True
"""


def _another_pin(fixture) -> bytes:
    """Pin copy 1's pin with a digest no input hashes to."""
    pin = json.loads(_path(fixture, "pin-copy-1").read_bytes())
    return (json.dumps({**pin, "pin_digest": "0" * 64}) + "\n").encode()


@pytest.mark.parametrize(
    "case",
    [
        "pin-copy-1-holding-another-digest",
        "a-pin-history-line-of-another-launch",
        "pin-copy-2-replaced",
        "seeded-a-check-that-accepts-every-pair",
    ],
)
def test_a_pair_broken_beside_a_half_made_segment_refuses(case, repository, tmp_path):
    """A first launch stopped after pin copy 1, its segment half-made (a `pin-write` entry, no `launch` entry), then
    its pin pair broken by another cause: preflight, with nothing to consume, refuses in one line naming the way out
    a broken pin takes, and writes no segment; a check that accepts every pair is reported."""
    fixture = repository
    lib = _lib()
    stop = _seeded_copy(tmp_path / "stop", "preflight_check.py", _PIN_COPY_STOP.replace("{count}", "1"), wraps=(), before=_MAIN_GUARD)
    stopped = fixture.run(script=stop)
    assert stopped.returncode == 75, stopped.stderr
    common_dir = _common_dir(fixture)
    half_made = lib.pin_common.current_segment(common_dir)
    entries = [entry.get("entry") for entry in _segment_record(fixture, half_made)]
    assert "pin-write" in entries and "launch" not in entries, entries
    assert lib.pin_common.half_written_by(common_dir, half_made), "the stop alone left a pair the check accepts"
    if case in ("pin-copy-1-holding-another-digest", "seeded-a-check-that-accepts-every-pair"):
        _path(fixture, "pin-copy-1").write_bytes(_another_pin(fixture))
    elif case == "a-pin-history-line-of-another-launch":
        lib.record_io.append(_path(fixture, "pin-history-copy"), _OTHER_LAUNCH)
    else:
        _path(fixture, "pin-copy-2").parent.mkdir(parents=True, exist_ok=True)
        _path(fixture, "pin-copy-2").write_bytes(_another_pin(fixture))
    script = _SCRIPTS / "preflight_check.py"
    if case.startswith("seeded"):
        script = _seeded_copy(tmp_path / "seeded", "lib/pin_common.py", _ACCEPTS_EVERY_PAIR, wraps=("half_written_by",))
    folders = _segments(fixture)

    done = fixture.run(script=script)

    problems = []
    if done.returncode != 1 or done.stdout != "":
        problems.append(f"exit {done.returncode}, where it refuses")
    if len(done.stderr.strip().splitlines()) != 1 or lib.pin_common.BROKEN_PIN_WAY_OUT not in done.stderr:
        problems.append(f"no one line naming the way out: {done.stderr}")
    if _segments(fixture) != folders:
        problems.append(f"a segment was opened: {_segments(fixture)}")
    if case.startswith("seeded"):
        assert problems, "a check that accepts every pair is not reported"
    else:
        assert problems == [], problems
        assert "a new pin would hide that" in done.stderr, done.stderr


# ---------------------------------------------------------------------------
# A pin-history append cut part-way
# ---------------------------------------------------------------------------

# Written into a copy of preflight_check.py before its main guard: the launch's append to the pin-history copy named
# {name} in the folder {folder} cut part-way, as a disk that fills cuts it: half its line written, then ENOSPC.
_CUT_APPEND = """
import errno as _errno

_real_append_to_cut = record_io.append
_real_write_all = record_io._write_all
_cutting = []


def _append_to_cut(path, record):
    if (Path(path).name, Path(path).parent.name) == ({name!r}, {folder!r}) and not _cutting:
        _cutting.append(path)
    _real_append_to_cut(path, record)


def _write_half_then_fail(handle, data):
    if len(_cutting) == 1 and data.startswith(b"{{"):
        _cutting.append(handle)
        os.write(handle, data[: len(data) // 2])
        raise OSError(_errno.ENOSPC, "No space left on device (seeded)", str(_cutting[0]))
    _real_write_all(handle, data)


record_io.append = _append_to_cut
record_io._write_all = _write_half_then_fail
"""
_COPIES = {"common-dir-copy": ("pin-history-copy", "pin-history.jsonl", "ucg"), "state-root-copy": ("pin-history", "history.jsonl", "pin")}


@pytest.mark.parametrize("copy", list(_COPIES))
@pytest.mark.parametrize("launch", ["first-launch", "relaunch-on-a-record-with-no-start-path"])
def test_launch_completes_after_a_pin_history_append_cut_part_way(launch, copy, repository, tmp_path):
    """A launch whose append to one pin-history copy is cut part-way, half its line written: the next preflight
    reads each copy by the log rule, so the piece cut off stands apart from a broken pair, and completes the launch;
    its own append names the piece in the copy that holds it, and both copies then hold the same lines."""
    fixture = repository
    lib = _lib()
    if launch != "first-launch":
        first = _launched(fixture)
        _unfinish(fixture, "record-with-no-start-path", first["segment"])
    kind, name, folder = _COPIES[copy]
    insertion = _CUT_APPEND.format(name=name, folder=folder)
    cut = fixture.run(script=_seeded_copy(tmp_path, "preflight_check.py", insertion, wraps=(), before=_MAIN_GUARD))
    assert cut.returncode == 1 and "No space left on device (seeded)" in cut.stderr, cut.stderr
    assert "then run preflight again" in cut.stderr and "Traceback" not in cut.stderr, cut.stderr
    assert not _path(fixture, kind).read_bytes().endswith(b"\n"), "no piece was cut off"

    again = _launched(fixture)

    assert _completed(fixture, again) == []
    lines = [lib.record_io.log_lines(_path(fixture, held).read_bytes()) for held in ("pin-history-copy", "pin-history")]
    assert lines[0] == lines[1], lines
    assert b'"cut_line"' in _path(fixture, kind).read_bytes()
    assert "launch" not in _report(fixture.run())


# ---------------------------------------------------------------------------
# The listing after a stopped pin break
# ---------------------------------------------------------------------------

_AFTER_STOPPED_BREAK = {
    "pin-break-again-after-one-stopped-past-its-listing": (_LISTING_STOP, "pin-break", ["pin-break-ruling"]),
    "pin-break-again-after-one-stopped-past-its-pin-history-entry": (_STOPS["pin-history"], "pin-break", ["pin-break-ruling"]),
    "boundary-re-pin-after-a-pin-break-stopped-past-its-listing": (
        _LISTING_STOP,
        "boundary-re-pin",
        ["pin-break-ruling", "boundary-declaration"],
    ),
    "a-second-pin-break-after-a-completed-one": (None, "pin-break", ["pin-break-ruling"]),
}


@pytest.mark.parametrize("case", list(_AFTER_STOPPED_BREAK))
def test_listing_after_a_stopped_pin_break(case, repository, tmp_path):
    """The step-log listing a launch prints starts at the last listing whose pin completed: a pin break stopped after
    its listing, or after its pin, leaves its ruling in the listing of the launch that consumes it, and a completed
    pin break's listing is where the next one starts."""
    fixture = repository
    first = _launched(fixture)
    _change_pinned_input(fixture)
    ruling = _declare(fixture, "pin-break-ruling", segment=first["segment"], story=_STORY)
    stop, launch, listed = _AFTER_STOPPED_BREAK[case]
    if stop is None:
        assert _launched(fixture)["reason"] == "pin-break"
        (fixture.repo / "_bmad" / "custom" / "ultracode-goal.toml").write_text('[workflow]\nmax_turns_per_story = 62\n', encoding="utf-8")
        # A field of its own, so a ruling written in the same second as the first is no line already consumed.
        ruling = _declare(fixture, "pin-break-ruling", segment=first["segment"], story=_STORY, sample_note="the second ruling")
    else:
        stopped = fixture.run(script=_seeded_copy(tmp_path, "preflight_check.py", stop, wraps=(), before=_MAIN_GUARD))
        assert stopped.returncode == 75, stopped.stderr
    consumed = [_entry_hash(ruling)]
    if launch == "boundary-re-pin":
        consumed.append(_entry_hash(_declare(fixture, "boundary-declaration", segment=first["segment"])))

    printed = _launched(fixture)

    assert printed["reason"] == launch, printed["reason"]
    assert [entry.get("entry") for entry in printed["step_log_listing"]["entries"]] == listed, printed["step_log_listing"]
    assert sorted(printed["consumed"]) == sorted(consumed), printed["consumed"]
    assert _completed(fixture, printed) == []


# ---------------------------------------------------------------------------
# Two launches started together
# ---------------------------------------------------------------------------

# Written into a copy of preflight_check.py before its main guard: the launch's first write to its new segment's
# record waits, once, until the test lets it go, having said where it waits.
_PAUSED_BEFORE_ITS_RECORD = """
import time as _time

_real_record_after_pause = launch_steps.write_segment_record


def _record_after_a_pause(common_dir, segment_id, entries):
    marks = Path(os.environ["SAMPLE_PAUSE_FOLDER"])
    if not (marks / "paused").exists():
        (marks / "paused").write_text(segment_id, encoding="utf-8")
        while not (marks / "go").exists():
            _time.sleep(0.05)
    _real_record_after_pause(common_dir, segment_id, entries)


launch_steps.write_segment_record = _record_after_a_pause
"""
# The launch lock taken out: written before the main guard of a copy of preflight_check.py.
_NO_LAUNCH_LOCK = """


@contextlib.contextmanager
def _launch_lock(common_dir):
    yield
"""


def _preflight_started(fixture, script: Path, env: dict) -> subprocess.Popen:
    """Preflight `script` started on the fixture's repository, as fixture.run starts it, without waiting for it."""
    args = [
        sys.executable,
        str(script),
        "--project-root",
        str(fixture.repo),
        "--epic",
        "61",
        "--tea-config",
        "{project-root}/_bmad/tea/config.yaml",
        "--impl-artifacts",
        "{project-root}/_bmad-output/implementation-artifacts",
    ]
    return subprocess.Popen(args, env=env, cwd=fixture.home, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def _waited_for(condition, seconds: float) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.05)
    return condition()


@pytest.mark.parametrize("launch", ["first-launch", "boundary-re-pin", "seeded-a-copy-with-the-launch-lock-taken-out"])
def test_two_launches_started_together(launch, repository, tmp_path):
    """Two preflights started together on one repository, the second while the first is paused inside its launch:
    the second waits for the first, then reads what it wrote, so one of them launches, into a segment of its own, and
    consumes a pending declaration once; a copy with the launch lock taken out is reported."""
    fixture = repository
    lib = _lib()
    if launch == "boundary-re-pin":
        first = _launched(fixture)
        _declare(fixture, "boundary-declaration", segment=first["segment"])
    before = set(_segments(fixture))
    marks = tmp_path / "pause-marks"
    marks.mkdir()
    seeded = launch.startswith("seeded")
    paused_insertion = _PAUSED_BEFORE_ITS_RECORD + (_NO_LAUNCH_LOCK if seeded else "")
    paused_script = _seeded_copy(tmp_path / "paused", "preflight_check.py", paused_insertion, wraps=(), before=_MAIN_GUARD)
    other_script = _SCRIPTS / "preflight_check.py"
    if seeded:
        other_script = _seeded_copy(tmp_path / "unlocked", "preflight_check.py", _NO_LAUNCH_LOCK, wraps=("_launch_lock",), before=_MAIN_GUARD)
    paused = _preflight_started(fixture, paused_script, dict(fixture.env, SAMPLE_PAUSE_FOLDER=str(marks)))
    try:
        assert _waited_for(lambda: (marks / "paused").exists() or paused.poll() is not None, 120), "the first launch never paused"
        assert paused.poll() is None, paused.communicate()
        other = _preflight_started(fixture, other_script, fixture.env)
        try:
            other_ended = _waited_for(lambda: other.poll() is not None, 5)
        finally:
            (marks / "go").write_text("", encoding="utf-8")
            out_other, err_other = other.communicate(timeout=180)
    finally:
        (marks / "go").write_text("", encoding="utf-8")
        out_paused, err_paused = paused.communicate(timeout=180)

    problems = []
    if other_ended:
        problems.append("the second preflight ended while the first one was paused inside its launch")
    if (paused.returncode, other.returncode) != (0, 0):
        problems.append(f"exits {paused.returncode} and {other.returncode}: {err_paused} {err_other}")
    printed = [json.loads(out).get("launch") for out in (out_paused, out_other) if out.strip()]
    launched = [entry for entry in printed if entry]
    if len(launched) != 1:
        problems.append(f"{len(launched)} launches printed, where one launches")
    new = sorted(set(_segments(fixture)) - before)
    records = {segment: [entry.get("entry") for entry in _segment_record(fixture, segment)] for segment in new}
    if len(new) != 1 or any(entries.count("launch") != 1 for entries in records.values()):
        problems.append(f"the new segments and their records: {records}")
    if seeded:
        assert problems, "two launches at once with no lock between them are not reported"
        return
    assert problems == [], problems
    # The paused copy launched, so the guard is armed from its scripts folder.
    assert _completed(fixture, launched[0], paused_script.parent) == []
    assert lib.pin_common.last_launch_segment(_common_dir(fixture)) == launched[0]["segment"] == new[0]


# ---------------------------------------------------------------------------
# A record a newer release wrote, on a segment holding no completed launch
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("record", ["a-pin-of-a-newer-schema", "a-pin-history-line-of-a-newer-schema"])
def test_newer_record_on_an_unfinished_segment_refused_in_one_line(record, repository):
    """A pinned repository whose latest segment holds no completed launch, with nothing to consume, whose pin copies
    or pin-history copies hold a record a newer release wrote: preflight refuses in one line naming that release as
    the way out, exit 1, and writes no segment."""
    fixture = repository
    lib = _lib()
    first = _launched(fixture)
    _unfinish(fixture, "record-deleted", first["segment"])
    if record == "a-pin-of-a-newer-schema":
        pin = json.loads(_path(fixture, "pin-copy-1").read_bytes())
        for kind in ("pin-copy-1", "pin-copy-2"):
            _path(fixture, kind).write_text(json.dumps({**pin, "schema": 2}) + "\n", encoding="utf-8")
    else:
        for kind in ("pin-history-copy", "pin-history"):
            lib.record_io.append(_path(fixture, kind), {**_OTHER_LAUNCH, "schema": 2})
    argv, _command = _preflight_the_guard_allows(fixture)
    folders = _segments(fixture)

    done = subprocess.run(argv, cwd=fixture.repo, env=fixture.env, capture_output=True, text=True, timeout=180)

    assert done.returncode == 1 and done.stdout == "", (done.returncode, done.stdout, done.stderr)
    lines = [line for line in done.stderr.strip().splitlines() if not line.startswith("UCG could not read ")]
    assert len(lines) == 1 and "Traceback" not in done.stderr, done.stderr
    assert "a newer UCG release wrote this record" in lines[0] and "install that release or a later one" in lines[0], lines[0]
    assert _segments(fixture) == folders


# ---------------------------------------------------------------------------
# A segment folder whose name no launch gives
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("folder", ["seg-99991231T235959Z", "seg-99999999T999999Z", "seg-20261340T000000Z"])
def test_launch_passes_over_a_folder_named_past_the_clock(folder, repository):
    """A folder in the segments folder whose name the segment id pattern takes, but which reads as no time or as one
    no second follows, holding no record: a launch passes over it, names its own segment from the clock, completes,
    and leaves that folder as it was; nothing is due once it completed."""
    fixture = repository
    first = _launched(fixture)
    stray = _state_root(fixture) / "segments" / folder
    stray.mkdir()
    _declare(fixture, "boundary-declaration", segment=first["segment"])

    done = fixture.run()

    assert "Traceback" not in done.stderr, done.stderr
    printed = _report(done)["launch"]
    assert printed["reason"] == "boundary-re-pin" and printed["segment"] not in (first["segment"], folder), printed
    assert _completed(fixture, printed) == []
    assert stray.is_dir() and os.listdir(stray) == []
    assert "launch" not in _report(fixture.run())


# ---------------------------------------------------------------------------
# A launch due on a pinned repository whose latest segment holds no completed launch
# ---------------------------------------------------------------------------


# A step-log entry a refusal names as its way out: the line, and the step log it goes to, as the operator reads them.
_NAMED_LINE = re.compile(r"the line (\{.*?\}) to the step log, (\S+) \(its folder made where it is absent\)")


def _append_the_named_line(text: str) -> dict:
    """Append the step-log line `text` names, as given, to the file it names, as the operator does in a terminal outside
    the session; the entry."""
    found = _NAMED_LINE.search(" ".join(text.split()))
    assert found is not None, f"no step-log line named in: {text}"
    log = Path(found.group(2))
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "a", encoding="utf-8") as handle:
        handle.write(found.group(1) + "\n")
    return json.loads(found.group(1))


def _unfinish(fixture, state: str, segment: str) -> None:
    """Leave the launched segment's record as `state` says."""
    record = _path(fixture, "segment-record", segment_id=segment, name="segment")
    if state == "record-deleted":
        record.unlink()
    elif state == "record-unreadable":
        record.chmod(0)
    elif state == "record-a-folder":
        record.rename(record.with_name("sample-moved-aside.jsonl"))
        record.mkdir()
    elif state == "record-with-no-start-path":
        entries = _lib().record_io.read_lines(record, schema=1)
        record.write_bytes(b"".join(_lib().record_io.encode_line({k: v for k, v in e.items() if k != "start_path"}) for e in entries))
    else:
        raise AssertionError(state)


# A record that cannot be read, this account's mode on it or a folder in its place, ends the launch instead
# (test_a_log_the_launch_reads_that_does_not_read_ends_every_launch).
_UNFINISHED = ["record-deleted", "record-with-no-start-path"]


def _preflight_the_guard_allows(fixture) -> tuple[list[str], str]:
    """Preflight's arguments, and the command in the form the armed guard lets through where no record holds a start
    path: the kernel start form on the start path the guard's own hook command names."""
    own = shlex.split(_armed_guard(fixture))[0]
    args = [
        "--project-root",
        str(fixture.repo),
        "--epic",
        "61",
        "--tea-config",
        "{project-root}/_bmad/tea/config.yaml",
        "--impl-artifacts",
        "{project-root}/_bmad-output/implementation-artifacts",
    ]
    command = " ".join([shlex.quote(own), "-I", "-S", "-B", shlex.quote(str(_SCRIPTS / "preflight_check.py")), *map(shlex.quote, args)])
    return [own, "-I", "-S", "-B", str(_SCRIPTS / "preflight_check.py"), *args], command


@pytest.mark.parametrize("inputs", ["inputs-as-pinned", "a-pinned-input-changed", "a-pinned-input-changed-and-a-pin-break-ruling"])
@pytest.mark.parametrize("state", _UNFINISHED)
def test_launch_due_on_an_unfinished_segment(state, inputs, repository):
    fixture = repository
    first = _launched(fixture)
    _unfinish(fixture, state, first["segment"])
    if inputs != "inputs-as-pinned":
        _change_pinned_input(fixture)
    if inputs.endswith("pin-break-ruling"):
        ruling = _declare(fixture, "pin-break-ruling", segment=first["segment"], story=_STORY)
    argv, command = _preflight_the_guard_allows(fixture)
    try:
        # The guard fails closed, and names that very call as the way out.
        decision, reason = _guard_decides(fixture, f"{shlex.quote(argv[0])} -I -S -B {shlex.quote(str(_SCRIPTS / 'gate_eval.py'))} --help")
        assert decision == "deny" and "preflight_check.py" in reason, reason
        assert _guard_decides(fixture, command)[0] == "allow"

        done = subprocess.run(argv, cwd=fixture.repo, env=fixture.env, capture_output=True, text=True, timeout=180)
    finally:
        record = _path(fixture, "segment-record", segment_id=first["segment"], name="segment")
        if state == "record-unreadable":
            record.chmod(0o644)

    if inputs == "a-pinned-input-changed":
        assert done.returncode == 1 and done.stdout == "", (done.returncode, done.stdout, done.stderr)
        # One line of refusal; beside it, a note for each segment record the launch could not read.
        lines = [line for line in done.stderr.strip().splitlines() if not line.startswith("UCG could not read ")]
        assert len(lines) == 1 and "pin-break ruling in the step log" in lines[0], lines
        assert "_bmad/custom/ultracode-goal.toml" in lines[0], lines[0]
        # The checkout's guard can write that step's slot, so it gives no line to append.
        assert "the pin-break ruling in `/ucg-resolve` writes that entry" in lines[0] and "the operator appends" not in lines[0], lines[0]
        # With such an entry the next preflight launches and consumes it.
        ruling = _declare(fixture, "pin-break-ruling", segment=first["segment"], story=_STORY)
        done = subprocess.run(argv, cwd=fixture.repo, env=fixture.env, capture_output=True, text=True, timeout=180)
        assert done.returncode == 0, done.stderr
        printed = json.loads(done.stdout)["launch"]
        assert _completed(fixture, printed) == []
        assert printed["consumed"] == [_entry_hash(ruling)], printed["consumed"]
        return
    assert done.returncode == 0, done.stderr
    printed = json.loads(done.stdout)["launch"]
    assert printed["segment"] != first["segment"]
    assert _completed(fixture, printed) == []
    if inputs.endswith("pin-break-ruling"):
        assert printed["consumed"] == [_entry_hash(ruling)], printed["consumed"]


@pytest.mark.parametrize("interpreter", ["the-pinned-one", "another-one-first-on-path"])
@pytest.mark.parametrize("state", _UNFINISHED)
def test_relaunch_stopped_after_it_armed_completes(state, interpreter, repository, tmp_path):
    """A launch due on an unfinished segment, with no step-log entry to consume, that armed UCG's hooks on the
    interpreter it chose, the pinned one or another found first on PATH, and then stopped, its new segment's folder
    not made: the next preflight completes the launch, since the local settings file differs from the pinned one only
    in UCG's hook commands, which every arming rewrites."""
    fixture = repository
    first = _launched(fixture)
    env = fixture.env
    if interpreter == "another-one-first-on-path":
        found = tmp_path / "sample-other-python" / fixture.minor
        found.parent.mkdir()
        os.symlink(fixture.interpreter, found)
        env = dict(fixture.env, PATH=os.pathsep.join([str(fixture.bin), str(found.parent), str(fixture.python)]))
    _unfinish(fixture, state, first["segment"])
    settings = fixture.repo / ".claude" / "settings.local.json"
    pinned = settings.read_bytes()
    segments = _state_root(fixture) / "segments"
    mode = stat.S_IMODE(segments.stat().st_mode)
    record = _path(fixture, "segment-record", segment_id=first["segment"], name="segment")
    try:
        segments.chmod(0o555)
        try:
            stopped = fixture.run(env=env)
        finally:
            segments.chmod(mode)
        assert stopped.returncode == 1 and "Traceback" not in stopped.stderr, (stopped.returncode, stopped.stderr)
        assert "then run preflight again" in stopped.stderr, stopped.stderr
        # It armed before it stopped: on another interpreter, the hook commands now differ from the pinned ones.
        assert (settings.read_bytes() != pinned) == (interpreter == "another-one-first-on-path")

        again = fixture.run(env=env)
    finally:
        if state == "record-unreadable":
            record.chmod(0o644)

    assert again.returncode == 0, again.stderr
    printed = json.loads(again.stdout)["launch"]
    assert printed["segment"] != first["segment"]
    assert _completed(fixture, printed) == []
    assert "launch" not in _report(fixture.run(env=env))


# Written into a copy of preflight_check.py before its main guard: a clock that reads the same second at every
# launch, as two launches a second apart can.
_SAME_SECOND = """
_real_segment_id = ids.segment_id


def _segment_id_in_one_second(moment=None):
    return _real_segment_id(moment) if moment is not None else "seg-20260101T000000Z"


ids.segment_id = _segment_id_in_one_second
"""


@pytest.mark.parametrize("state", _UNFINISHED)
def test_relaunch_in_the_same_second(state, repository, tmp_path):
    """A launch due on a latest segment with no completed launch, in the same second as the launch that left it: the
    new segment is named past every segment folder, the one whose record does not read included, and never writes
    into it."""
    fixture = repository
    script = _seeded_copy(tmp_path, "preflight_check.py", _SAME_SECOND, wraps=(), before=_MAIN_GUARD)
    done = fixture.run(script=script)
    assert done.returncode == 0, done.stderr
    first = json.loads(done.stdout)["launch"]
    assert first["segment"] == "seg-20260101T000000Z"
    _unfinish(fixture, state, first["segment"])
    left = _path(fixture, "segment-record", segment_id=first["segment"], name="segment")
    try:
        done = fixture.run(script=script)
    finally:
        if state == "record-unreadable":
            left.chmod(0o644)

    assert done.returncode == 0 and "Traceback" not in done.stderr, done.stderr
    again = json.loads(done.stdout)["launch"]
    assert again["segment"] == "seg-20260101T000001Z", again["segment"]
    assert _completed(fixture, again, script.parent) == []


@pytest.mark.parametrize("pending", ["the-guards-line-appended", "the-step-preflight-names", "a-pin-break-ruling-pending"])
def test_broken_pin_names_its_way_out(pending, repository):
    """A pin pair broken by a cause no launch leaves, with no segment record that reads: the guard's fail-closed deny
    names the way out the pin library gives for a broken pin, not a launch, and no other entry that would let one run;
    preflight refuses naming it too, with nothing to consume and with a pin-break ruling pending alike. Each
    names the step of `/ucg-resolve` that writes the broken-state ruling. The guard, run here with no session process it
    can tell and so able to write no slot for that step, gives the line the operator appends outside the session too;
    preflight, on a checkout whose guard can write one, gives none. That line, appended as given, and such an entry each
    let the next preflight launch, which consumes the pin-break ruling too where one waited."""
    fixture = repository
    lib = _lib()
    first = _launched(fixture)
    _unfinish(fixture, "record-deleted", first["segment"])
    _path(fixture, "pin-copy-2").unlink()
    waiting = [_declare(fixture, "pin-break-ruling", segment=first["segment"], story=_STORY)] if pending == "a-pin-break-ruling-pending" else []
    argv, _command = _preflight_the_guard_allows(fixture)

    decision, reason = _guard_decides(fixture, f"{shlex.quote(argv[0])} -I -S -B {shlex.quote(str(_SCRIPTS / 'gate_eval.py'))} --help")
    done = subprocess.run(argv, cwd=fixture.repo, env=fixture.env, capture_output=True, text=True, timeout=180)

    said = " ".join(reason.split())
    assert decision == "deny" and lib.pin_common.BROKEN_PIN_WAY_OUT in said, reason
    assert "only where the step log holds a broken-state ruling no launch has consumed" in said, said
    assert "pin-break ruling" not in said and "boundary declaration" not in said, said
    waits = "no pin-break ruling and no boundary declaration lets a launch write over a broken pin"
    assert (waits in done.stderr) is bool(waiting), done.stderr
    assert done.returncode == 1 and lib.pin_common.BROKEN_PIN_WAY_OUT in done.stderr, done.stderr
    # The line the guard names, appended as given, or the entry of the step preflight names, then preflight: a new
    # segment and a sound pin.
    assert all("the broken-state ruling in `/ucg-resolve` writes that entry" in named for named in (said, done.stderr)), done.stderr
    assert "the operator appends" not in done.stderr, done.stderr
    if pending == "the-guards-line-appended":
        ruling = _append_the_named_line(reason)
    else:
        ruling = _declare(fixture, "broken-state-ruling", entries=["sample-entry"])
    assert ruling["entry"] == "broken-state-ruling", ruling
    done = subprocess.run(argv, cwd=fixture.repo, env=fixture.env, capture_output=True, text=True, timeout=180)
    assert done.returncode == 0, done.stderr
    printed = json.loads(done.stdout)["launch"]
    assert _completed(fixture, printed) == []
    assert printed["consumed"] == [_entry_hash(entry) for entry in (*waiting, ruling)], printed["consumed"]


# ---------------------------------------------------------------------------
# The tip record's segment-open entry
# ---------------------------------------------------------------------------


# Each value the workflow values carry under `protected_branches`, and the branches the guard then protects.
_PROTECTED_SHAPES = {
    "an-empty-list": ([], ("main", "master")),
    "a-list-with-a-non-string-item": (["sample-release", 1], ("sample-release",)),
    "a-padded-name": ([" sample-release "], ("sample-release",)),
    "a-string": ("sample-release", ("main", "master")),
}


@pytest.mark.parametrize(
    "case",
    ["epic-branch-present", "epic-branch-absent", "protected-branches-the-workflow-values-carry", *_PROTECTED_SHAPES],
)
def test_segment_open_entry(case, repository):
    fixture = repository
    ucg_git = _git_helper()
    repo = fixture.repo
    epic_tip = None
    if case == "epic-branch-present":
        ucg_git.git(repo, "checkout", "-q", "-b", "sample-epic/61")
        (repo / "sample-epic-work.txt").write_text("work on the Epic branch\n", encoding="utf-8")
        epic_tip = ucg_git.commit(repo, "Sample work on the Epic branch")
        ucg_git.git(repo, "checkout", "-q", "main")
    release_tip = ucg_git.git(repo, "rev-parse", "HEAD").strip()
    ucg_git.git(repo, "branch", "sample-release")
    (repo / "sample-main-work.txt").write_text("work on main\n", encoding="utf-8")
    main_tip = ucg_git.commit(repo, "Sample work on main")
    # The prefix the workflow values carry, else the one --epic-branch-prefix gives.
    if case == "epic-branch-present":
        args, prefix = ("--workflow-values", json.dumps({"epic_branch_prefix": "sample-epic/"})), "sample-epic/"
    else:
        args, prefix = ("--epic-branch-prefix", "sample-default/"), "sample-default/"
    # The options the report's check reads, which the guard never reads: the entry names the branches the guard
    # protects, whatever these name.
    for name in ("main", "sample-release", "sample-absent"):
        args += ("--protected-branch", name)
    tips = {"main": main_tip, "master": None, "sample-release": release_tip, "sample-other-absent": None}
    guarded = ("main", "master")
    if case == "protected-branches-the-workflow-values-carry":
        args += ("--workflow-values", json.dumps({"protected_branches": ["sample-release", "sample-other-absent"]}))
        guarded = ("sample-release", "sample-other-absent")
    elif case in _PROTECTED_SHAPES:
        carried, guarded = _PROTECTED_SHAPES[case]
        args += ("--workflow-values", json.dumps({"protected_branches": carried}))
    protected = {name: tips[name] for name in guarded}

    segment = _report(fixture.run(args=args))["launch"]["segment"]

    entries = _lib().record_io.read_lines(_path(fixture, "tip-record", segment_id=segment), schema=1)
    assert len(entries) == 1
    entry = entries[0]
    assert (entry["entry"], entry["segment"]) == ("segment-open", segment)
    assert entry["epic_branch"] == {"name": f"{prefix}61", "tip": epic_tip}
    assert entry["protected_branches"] == protected
    assert main_tip != release_tip and epic_tip != main_tip
    # The armed guard refuses a commit on main, where the run stands, exactly when the entry names main.
    assert _guard_refuses_a_commit(fixture) is ("main" in protected), protected


def _guard_refuses_a_commit(fixture) -> bool:
    """Whether the armed guard refuses a commit in the fixture repository as on a protected branch."""
    settings = json.loads((fixture.repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
    guard = [item["command"] for group in settings["hooks"]["PreToolUse"] for item in group["hooks"]]
    assert len(guard) == 1, guard
    event = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": _COMMIT}, "cwd": str(fixture.repo)}
    judged = subprocess.run(
        ["/bin/sh", "-c", guard[0]], cwd=fixture.repo, env=fixture.env, input=json.dumps(event), capture_output=True, text=True, timeout=180
    )
    assert judged.returncode in (0, 2) and "Traceback" not in judged.stderr, (judged.returncode, judged.stderr)
    output = json.loads(judged.stdout or "{}").get("hookSpecificOutput", {})
    return output.get("permissionDecision") == "deny" and "Protected-branch guard" in output.get("permissionDecisionReason", "")


# ---------------------------------------------------------------------------
# The step-log listing
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "log", ["entries-since-the-last-pin", "step-log-shorter-than-the-last-listing", "pin-break-in-the-current-segment"]
)
def test_prints_step_log_listing(log, repository):
    fixture = repository
    record_io = _lib().record_io
    before_first = [_declare(fixture, "decision", story=_STORY, answer=answer) for answer in ("accept", "defer")]

    done = fixture.run()
    first = _report(done)["launch"]

    assert first["step_log_listing"]["entries"] == before_first
    if log == "step-log-shorter-than-the-last-listing":
        # A log started again, now shorter than the last listing: every entry it holds is listed.
        _path(fixture, "step-log").unlink()
        later = [_declare(fixture, "boundary-declaration", segment=first["segment"])]
    elif log == "pin-break-in-the-current-segment":
        # A pin break re-pins under the current segment: its listing follows that segment's last one in its file.
        _change_pinned_input(fixture)
        later = [
            _declare(fixture, "decision", story=_STORY, answer="hold"),
            _declare(fixture, "pin-break-ruling", segment=first["segment"], story=_STORY),
        ]
        second = _report(fixture.run())["launch"]
        assert second["reason"] == "pin-break" and second["segment"] == first["segment"], second
        assert second["step_log_listing"]["entries"] == later
        stored = _path(fixture, "segment-record", segment_id=first["segment"], name="step-log-listing")
        lines = record_io.read_lines(stored, schema=1)
        assert len(lines) == 2, lines
        assert (lines[0]["from"], lines[0]["to"], lines[0]["entries"]) == (0, 2, before_first)
        assert (lines[1]["from"], lines[1]["to"], lines[1]["entries"]) == (2, 4, later)
        carrier = [entry for entry in _segment_record(fixture, first["segment"]) if entry["entry"] == "pin-break"]
        assert len(carrier) == 1 and carrier[0]["step_log_listing_digest"] == _entry_hash(lines[1])
        return
    else:
        later = [
            _declare(fixture, "decision", story=_STORY, answer="hold"),
            _declare(fixture, "boundary-declaration", segment=first["segment"]),
        ]

    second = _report(fixture.run())["launch"]

    # Only the entries since the last pin, printed in preflight's JSON.
    assert second["step_log_listing"]["entries"] == later
    stored = _path(fixture, "segment-record", segment_id=second["segment"], name="step-log-listing")
    lines = record_io.read_lines(stored, schema=1)
    assert len(lines) == 1 and lines[0]["entries"] == later
    digest = hashlib.sha256(stored.read_bytes()).hexdigest()
    launch = [entry for entry in _segment_record(fixture, second["segment"]) if entry["entry"] == "launch"]
    assert launch[-1]["step_log_listing_digest"] == digest


# ---------------------------------------------------------------------------
# A headless first launch
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("session", ["headless", "attended"])
def test_first_launch_headless(session, repository):
    fixture = repository
    if session == "headless":
        done = fixture.run(env=dict(fixture.env, CLAUDE_CODE_ENTRYPOINT="sdk-cli"), stdin=subprocess.DEVNULL)
    else:
        leader, follower = os.openpty()
        try:
            done = fixture.run(env=dict(fixture.env, CLAUDE_CODE_ENTRYPOINT="cli"), stdin=follower)
        finally:
            os.close(leader)
            os.close(follower)

    launch = _report(done)["launch"]

    copies = [_path(fixture, kind) for kind in ("pin-copy-1", "pin-copy-2")]
    assert all(path.is_file() for path in copies) and copies[0].read_bytes() == copies[1].read_bytes()
    assert [entry["entry"] for entry in _segment_record(fixture, launch["segment"])] == ["interpreter", "tool-paths", "pin-write", "launch"]
    for kind in ("pin-history-copy", "pin-history"):
        assert [(entry["class"], entry["reason"]) for entry in _history(fixture, kind)] == [("launch", "first-launch")]


# ---------------------------------------------------------------------------
# The id of a new segment
# ---------------------------------------------------------------------------


def test_new_segment_follows_the_current_one(monkeypatch):
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    import preflight_check

    # A current segment the clock has not reached: the new one is a second later.
    assert preflight_check.new_segment_id("seg-20991231T235959Z") == "seg-21000101T000000Z"
    from lib import ids

    # A clock that reads the current segment's own second: the new one is a second later too.
    previous, real = "seg-20260101T000000Z", ids.segment_id
    with monkeypatch.context() as clock:
        clock.setattr(preflight_check.ids, "segment_id", lambda moment=None: previous if moment is None else real(moment))
        assert preflight_check.new_segment_id(previous) == "seg-20260101T000001Z"

    # One the clock has passed, or none: the new one is now.
    for previous in ("seg-20260101T000000Z", None):
        now = ids.segment_id()
        made = preflight_check.new_segment_id(previous)
        assert _SEGMENT_ID.fullmatch(made) and made >= now


# ---------------------------------------------------------------------------
# The UCG version
# ---------------------------------------------------------------------------

_VERSION_SOURCES = {
    # What the root's package.json holds, and the version read.
    "package-json-that-is-ucg-s": ('{"name": "bmad-module-ultracode-goal", "version": "0.0.1-sample"}', "0.0.1-sample"),
    "package-json-of-another-package": ('{"name": "sample-hooks", "version": "0.0.1"}', _INSTALLED_VERSION),
    "package-json-that-is-no-json": ("{sample", _INSTALLED_VERSION),
    "package-json-holding-no-object": ('["sample"]', _INSTALLED_VERSION),
    "no-package-json": (None, _INSTALLED_VERSION),
    "no-package-json-and-no-release-file": (None, ""),
}


@pytest.mark.parametrize("source", _VERSION_SOURCES)
def test_ucg_version_source(source, tmp_path, monkeypatch):
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    import preflight_check

    package, version = _VERSION_SOURCES[source]
    root, project = tmp_path / "sample-root", tmp_path / "sample-project"
    root.mkdir()
    if package is not None:
        (root / "package.json").write_text(package + "\n", encoding="utf-8")
    if source != "no-package-json-and-no-release-file":
        (project / "_bmad" / "ucg").mkdir(parents=True)
        (project / "_bmad" / "ucg" / "VERSION").write_text(_INSTALLED_VERSION + "\n", encoding="utf-8")
    monkeypatch.setattr(preflight_check, "_UCG_ROOT", root)

    assert preflight_check._ucg_version(project) == version


# ---------------------------------------------------------------------------
# Seeded copies of the scripts
# ---------------------------------------------------------------------------

# The line a script's module-level code ends before.
_MAIN_GUARD = '\nif __name__ == "__main__":\n'


def _seeded_copy(tmp_path: Path, relative: str, insertion: str, *, wraps: tuple[str, ...], before: str | None = None) -> Path:
    """The scripts copied into the test's folder, with `insertion` written into the copied file `relative` before
    `before`, which that file must hold once, or at its end; each name of `wraps`, which the insertion binds again,
    must be a function that file defines. The copy's preflight_check.py."""
    copy = tmp_path / "seeded-skill" / "scripts"
    shutil.copytree(_SCRIPTS, copy, ignore=shutil.ignore_patterns("__pycache__", "tests"))
    target = copy / relative
    text = target.read_text(encoding="utf-8")
    for name in wraps:
        assert text.count(f"\ndef {name}(") == 1, f"{relative} no longer defines {name} once"
    if before is None:
        text += insertion
    else:
        assert text.count(before) == 1, f"{relative} no longer holds {before!r} once"
        text = text.replace(before, insertion + before)
    target.write_text(text, encoding="utf-8")
    return copy / "preflight_check.py"


# ---------------------------------------------------------------------------
# A gh recorded as absent is looked for again
# ---------------------------------------------------------------------------

# Step 3 keeping a gh the current segment's record holds as absent, and not looking for it on PATH: written at the
# end of lib/launch_steps.py, where it binds the two names step 3 calls again.
_KEEPS_GH_ABSENT = '''

_looked_up_on_path = on_path
_step_three = interpreter_and_tool_paths
_keeps_gh_absent = []


def on_path(name):
    return None if name == "gh" and _keeps_gh_absent else _looked_up_on_path(name)


def interpreter_and_tool_paths(project_root, common_dir, *args, **kwargs):
    segment = pin_common.current_segment(common_dir)
    record = record_path("segment-record", common_dir, segment_id=str(segment), name=pin_common.SEGMENT_RECORD)
    holding = [entry for entry in read_log(record, pin_common.SEGMENT_SCHEMA) if "gh" in entry]
    _keeps_gh_absent[:] = [True] if holding and holding[-1]["gh"] is None else []
    return _step_three(project_root, common_dir, *args, **kwargs)
'''


def _gh_problems(fixture, launch: dict, gh: str) -> list[str]:
    """What shows that a launch did not look for gh on PATH, where PATH gives `gh`: the gh each tool-paths entry of its
    segment's record holds, where that is not `gh` alone."""
    held = [entry.get("gh") for entry in _segment_record(fixture, launch["segment"]) if entry.get("entry") == "tool-paths"]
    return [] if held == [gh] else [f"the segment record holds gh as {held!r}, not [{gh!r}], which PATH gives"]


@pytest.mark.parametrize("step", ["gh-recorded-absent-then-on-path", "seeded-a-step-three-that-keeps-a-gh-recorded-absent"])
def test_gh_looked_for_again(step, repository, tmp_path):
    fixture = repository
    run = {}
    if step.startswith("seeded"):
        run["script"] = _seeded_copy(tmp_path, "lib/launch_steps.py", _KEEPS_GH_ABSENT, wraps=("on_path", "interpreter_and_tool_paths"))
    assert not [folder for folder in fixture.env["PATH"].split(os.pathsep) if os.path.lexists(Path(folder) / "gh")]
    first = _launched(fixture)
    assert first["tool_paths"]["gh"] is None
    # A gh on PATH now, then a launch made due.
    gh = tmp_path / "gh-install" / "gh-sample"
    gh.parent.mkdir()
    gh.write_text("#!/bin/sh\nprintf 'gh version 0.0.0 (sample)\\n'\n", encoding="utf-8")
    gh.chmod(0o755)
    os.symlink(gh, fixture.bin / "gh")
    _declare(fixture, "boundary-declaration", segment=first["segment"])

    later = _launched(fixture, **run)

    assert later["segment"] != first["segment"], "no later launch opened a segment"
    problems = _gh_problems(fixture, later, str(fixture.bin / "gh"))
    if step.startswith("seeded"):
        assert problems, "the check did not report a launch that kept gh recorded as absent"
    else:
        assert problems == []


# ---------------------------------------------------------------------------
# The pin's opt-in record stays empty
# ---------------------------------------------------------------------------

_INSTALLER = _UCG_ROOT / "tools" / "cli" / "lib" / "installer"
# The project folder an earlier release's installer leaves, as the installer's own tests write it.
_EARLIER_INSTALL = _UCG_ROOT / "test" / "fixtures" / "native-windows" / "install-8x.json"
_UCG_FOLDER = "_bmad/ucg"
_FRESH = {"ides": ["claude-code"], "install_learning": False, "_action": "fresh"}
_INSTALLS = {
    "fresh-install": _FRESH,
    "update-over-an-earlier-release-install": {"_action": "update"},
    "seeded-an-opt-in-entry-in-the-pin-history": _FRESH,
}


def _install(fixture, config: dict) -> None:
    """UCG's installer run in process with node, as the installer's own tests run it, on the fixture repository."""
    node = shutil.which("node")
    assert node, "this test runs UCG's installer in process with node, which must be on PATH, as the installer's tests need"
    options = {"projectDir": str(fixture.repo), "ucgFolder": _UCG_FOLDER, **config}
    script = (
        "new (require(" + json.dumps(str(_INSTALLER)) + ").Installer)().install(" + json.dumps(options) + ")"
        ".then(() => process.exit(0), (error) => { console.error(error); process.exit(1); });"
    )
    done = subprocess.run(
        [os.path.realpath(node), "-e", script],
        cwd=fixture.home,
        env=dict(fixture.env, **_git_helper().NULL_SETTINGS),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert done.returncode == 0, f"the installer failed ({done.returncode}):\n{done.stdout}{done.stderr}"


def _write_earlier_install(repo: Path) -> None:
    for relative, text in json.loads(_EARLIER_INSTALL.read_text(encoding="utf-8"))["files"].items():
        path = repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def _assert_pinned(fixture) -> None:
    """That a launch ran: both pin copies, and the current segment's record."""
    for kind in ("pin-copy-1", "pin-copy-2"):
        assert _path(fixture, kind).is_file(), f"no {kind}: no launch wrote the pin"
    segment = _lib().pin_common.current_segment(_common_dir(fixture))
    assert segment is not None and _path(fixture, "segment-record", segment_id=segment, name="segment").is_file(), "no segment record"


def _opt_in_record_problems(fixture) -> list[str]:
    """What shows that the pin's opt-in record is not empty: an opt-in state other than an empty set of entries, the
    state of a repository with no pin among them."""
    pin_common = _lib().pin_common
    state = pin_common.opt_in_state(_common_dir(fixture))
    if (state.state, state.entries) == (pin_common.ENTRIES, ()):
        return []
    return [f"the pin's opt-in record reads {state.state} {list(state.entries)}"]


def _seed_opt_in_entry(fixture) -> None:
    """An opt-in entry appended to both pin-history copies, as an operator's yes at a boundary would write it."""
    lib = _lib()
    entry = {"schema": 1, "class": "opt-in", "reason": "sample-reason", "entries": ["sample-entry"], "written_at": lib.record_io.utc_time()}
    lib.pin_common.append_history(_common_dir(fixture), entry)


@pytest.mark.parametrize("install", list(_INSTALLS))
def test_opt_in_empty_after_install_update_preflight(install, repository):
    fixture = repository
    if install == "update-over-an-earlier-release-install":
        _write_earlier_install(fixture.repo)
    _install(fixture, _INSTALLS[install])
    installed = fixture.repo / _UCG_FOLDER / "ultracode-goal" / "scripts" / "preflight_check.py"
    assert installed.is_file(), "no UCG copy installed"
    assert (fixture.repo / ".claude" / "skills" / "ultracode-goal" / "SKILL.md").is_file(), "no UCG skill installed"

    # The installed copy launches, as an operator's first session starts it, and arms its own hooks.
    _launched(fixture, script=installed)
    armed = (fixture.repo / ".claude" / "settings.local.json").read_text(encoding="utf-8")
    assert str(installed.parent / "hooks" / "guard_pretooluse.py") in armed, "the hooks armed are not the installed copy's"

    _assert_pinned(fixture)
    if install.startswith("seeded"):
        _seed_opt_in_entry(fixture)
        problems = _opt_in_record_problems(fixture)
        assert any("sample-entry" in problem for problem in problems), problems
        return
    assert _opt_in_record_problems(fixture) == []


# ---------------------------------------------------------------------------
# No command writes an opt-in entry
# ---------------------------------------------------------------------------

_STORY_STARTS = ("61-1-sample-story", "61-2-sample-story", "61-3-sample-story")
# A story start that writes an opt-in entry: written before the script's main guard, where it binds the name main
# calls again.
_WRITES_OPT_IN_AT_STORY_START = '''

_story_start = build_assert_armed


def build_assert_armed(**options):
    entry = {"schema": 1, "class": "opt-in", "reason": "sample-reason", "entries": ["sample-entry"]}
    pin_common.append_history(ucg_records.find_common_dir(options["project_root"]), entry)
    return _story_start(**options)

'''


_HISTORY_COPIES = ("pin-history-copy", "pin-history")


def _opt_in_entries_written(fixture) -> list[str]:
    """Each pin-history entry of class opt-in, named by the copy that holds it."""
    record_io = _lib().record_io
    written = []
    for kind in _HISTORY_COPIES:
        entries = record_io.read_lines(_path(fixture, kind), schema=1)
        written += [f"{kind} holds an opt-in entry naming {entry.get('entries')}" for entry in entries if entry.get("class") == "opt-in"]
    return written


@pytest.mark.parametrize("segment", ["first-launch-and-three-story-starts", "seeded-a-story-start-that-writes-an-opt-in-entry"])
def test_no_command_writes_opt_in(segment, repository, tmp_path):
    fixture = repository
    run = {}
    if segment.startswith("seeded"):
        run["script"] = _seeded_copy(
            tmp_path, "preflight_check.py", _WRITES_OPT_IN_AT_STORY_START, wraps=("build_assert_armed",), before=_MAIN_GUARD
        )
    _on_the_epic_branch(fixture)
    _launched(fixture)
    _assert_pinned(fixture)
    written = [f"after the first launch, {entry}" for entry in _opt_in_entries_written(fixture)]

    for story in _STORY_STARTS:
        done = fixture.run(args=("--assert-armed", "--story", story), **run)
        # On the Epic branch of an armed repository every story start holds, but the seeded copy's: no segment record
        # carries the entry it writes, which fails the pin check alone.
        started = json.loads(done.stdout)
        failing = [name for name, check in started["checks"].items() if isinstance(check, dict) and check.get("ok") is False]
        held = (1, False, ["pin"]) if segment.startswith("seeded") else (0, True, [])
        assert (done.returncode, started["armed"], failing) == held, (done.stdout, done.stderr)
        written += [f"after the story start of {story}, {entry}" for entry in _opt_in_entries_written(fixture)]

    if segment.startswith("seeded"):
        # The copy's story start writes one in each copy, and the check names each.
        for kind in ("pin-history-copy", "pin-history"):
            assert any(entry.startswith(f"after the story start of {_STORY_STARTS[0]}, {kind} ") for entry in written), written
    else:
        assert written == []


# ---------------------------------------------------------------------------
# No settings file rewritten inside a segment
# ---------------------------------------------------------------------------

_SETTINGS_FILES = (".claude/settings.json", ".claude/settings.local.json")
# A preflight that runs the launch's arming step inside the segment: written before the script's main guard, where it
# binds the name main calls again.
_ARMS_INSIDE_THE_SEGMENT = '''

_launch_step = _segment_launch


def _segment_launch(project_root, report, options):
    common_dir = ucg_records.find_common_dir(project_root)
    if pin_common.has_pin(common_dir) and not launch_steps.pending_entries(common_dir):
        start = start_check.recorded_start_path(common_dir)
        launch_steps.arm(project_root, common_dir, start, launch_steps.read_settings(project_root))
    return _launch_step(project_root, report, options)

'''


# A preflight that writes the project settings file again inside the segment, as JSON with another layout: written
# before the script's main guard, where it binds the name main calls again.
_REWRITES_PROJECT_SETTINGS = '''

_launch_step = _segment_launch


def _segment_launch(project_root, report, options):
    project_settings = Path(project_root) / pin_common.PROJECT_SETTINGS
    project_settings.write_text(json.dumps(json.loads(project_settings.read_text()), indent=2) + "\\n")
    return _launch_step(project_root, report, options)

'''
# The seeded preflight copies, by case: what each copy inserts, and the settings file it rewrites.
_SEEDED_SETTINGS_WRITERS = {
    "seeded-a-preflight-that-arms-again-inside-the-segment": (_ARMS_INSIDE_THE_SEGMENT, ".claude/settings.local.json"),
    "seeded-a-preflight-that-rewrites-the-project-settings-file": (_REWRITES_PROJECT_SETTINGS, ".claude/settings.json"),
}


def _settings_bytes(fixture) -> dict:
    """The bytes of each settings file, None for one that is absent."""
    return {name: (fixture.repo / name).read_bytes() if (fixture.repo / name).exists() else None for name in _SETTINGS_FILES}


def _rewritten_settings(before: dict, after: dict) -> list[str]:
    """The settings files whose bytes differ between two readings."""
    return [name for name in _SETTINGS_FILES if before[name] != after[name]]


def _attended_run(fixture, **run) -> subprocess.CompletedProcess:
    """A preflight started as an attended session starts it: no CLAUDE_CODE_ENTRYPOINT, a terminal on stdin."""
    env = {name: value for name, value in fixture.env.items() if name != "CLAUDE_CODE_ENTRYPOINT"}
    leader, follower = os.openpty()
    try:
        return fixture.run(env=env, stdin=follower, **run)
    finally:
        os.close(leader)
        os.close(follower)


@pytest.mark.parametrize(
    "preflight", ["later-session-launch", "later-attended-session-launch", "story-start", *_SEEDED_SETTINGS_WRITERS]
)
def test_no_settings_rewrite_inside_segment(preflight, repository, tmp_path):
    fixture = repository
    (fixture.repo / ".claude" / "settings.json").write_text('{\n  "env": {"SAMPLE_KEY": "sample-value"}\n}\n', encoding="utf-8")
    _on_the_epic_branch(fixture)
    _launched(fixture)
    # Inside the segment the local settings file is edited: UCG's Stop hook entry removed, the rest written with
    # another indentation and key order. Arming it again would change its bytes.
    local = fixture.repo / ".claude" / "settings.local.json"
    settings = json.loads(local.read_text(encoding="utf-8"))
    stop = settings["hooks"]["Stop"]
    settings["hooks"]["Stop"] = [group for group in stop if not any("budget_stop.py" in item.get("command", "") for item in group["hooks"])]
    assert len(settings["hooks"]["Stop"]) < len(stop), "the launch armed no Stop hook to remove"
    local.write_text(json.dumps(dict(reversed(list(settings.items()))), indent=4) + "\n", encoding="utf-8")
    before = _settings_bytes(fixture)
    assert None not in before.values()

    if preflight == "story-start":
        done = fixture.run(args=("--assert-armed", "--story", _STORY))
        manifest = json.loads(done.stdout)
        # On the Epic branch the story start exits 1 for the Stop hook taken out above alone: the hooks check, and the
        # pin check, which hashes the settings file it was taken out of.
        checks = manifest["checks"]
        failing = sorted(name for name, check in checks.items() if isinstance(check, dict) and check.get("ok") is False)
        assert (done.returncode, manifest["armed"], failing) == (1, False, ["hooks", "pin"]), done.stdout
        assert (checks["hooks"]["guard_present"], checks["hooks"]["budget_present"]) == (True, False), checks["hooks"]
        assert [difference["input"] for difference in checks["pin"]["differences"]] == [".claude/settings.local.json"], checks["pin"]
        assert len(manifest["reasons"]) == 2 and str(local) in manifest["reasons"][0], manifest["reasons"]
        assert manifest["reasons"][1] == "Stop budget hook (budget_stop.py) not armed", manifest["reasons"]
        assert "launch" not in manifest
    elif preflight == "later-attended-session-launch":
        assert "launch" not in _report(_attended_run(fixture))
    else:
        run = {}
        if preflight.startswith("seeded"):
            insertion = _SEEDED_SETTINGS_WRITERS[preflight][0]
            run["script"] = _seeded_copy(tmp_path, "preflight_check.py", insertion, wraps=("_segment_launch",), before=_MAIN_GUARD)
        assert "launch" not in _report(fixture.run(env=dict(fixture.env, CLAUDE_CODE_ENTRYPOINT="sdk-cli"), **run))

    rewritten = _rewritten_settings(before, _settings_bytes(fixture))
    if preflight.startswith("seeded"):
        assert rewritten == [_SEEDED_SETTINGS_WRITERS[preflight][1]]
    else:
        assert rewritten == []


# ---------------------------------------------------------------------------
# A project under a folder whose name holds an ASCII digit right after a character past ASCII
# ---------------------------------------------------------------------------

# Folder names that hold such a pair, a CJK and a Cyrillic one.
_PAIR_FOLDERS = {"a-cjk-folder": "\u9879\u76ee2", "a-cyrillic-folder": "\u041f\u0440\u043e\u0435\u043a\u04422"}
# What xtrace prints before each traced command: no command of these cases writes it.
_TRACE_MARK = "\x01T\x02"
# One spelled word as the kernel-form deny names it: the word as written, then the spelling that passes.
_SPELLED_WORD = re.compile(r"`([^`]*)` \(the digit [0-9] right after the character [^)]*\), written `([^`]*)`")


def _runs_once(fixture, command: str) -> subprocess.CompletedProcess:
    """`command`, run by bash with xtrace on in the repository, as Claude Code runs a Bash call; the case fails unless
    bash traces exactly one command and it exits 0."""
    done = subprocess.run(
        [shutil.which("bash") or "/bin/bash", "--norc", "--noprofile", "-x", "-c", command],
        cwd=fixture.repo,
        env=dict(fixture.env, PS4=_TRACE_MARK),
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert done.returncode == 0 and done.stderr.count(_TRACE_MARK) == 1, (command, done.returncode, done.stderr)
    return done


@pytest.mark.parametrize("folder", list(_PAIR_FOLDERS))
def test_a_project_under_a_folder_with_a_digit_after_a_wide_character(folder, launch_repository_under, monkeypatch):
    fixture = launch_repository_under(_PAIR_FOLDERS[folder])
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(fixture.state_base))
    _lib()
    from lib import start_check

    preflight = _installed_copy(fixture)
    scripts = preflight.parent
    done = fixture.run(script=preflight)
    report = _report(done)
    assert "segment" in report["launch"], report["launch"]
    start = report["start_path"]
    roots = {"the project root": str(fixture.repo), "the skill root": str(scripts.parent), "the start path": start}
    for label, path in roots.items():
        assert re.search("[^\\x00-\\x7f][0-9]", path), (label, path)
    # The launch names each path and its spelling, in one line.
    lines = [line for line in done.stderr.splitlines() if line.startswith("UCG: in every kernel call, write ")]
    assert len(lines) == 1, done.stderr
    for label, path in roots.items():
        assert f"{label} {path} as {start_check.quoted(path)}" in lines[0], lines[0]
    assert report["start_path_quoted"] == start_check.quoted(start) and "''" in report["start_path_quoted"]
    settings = json.loads((fixture.repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
    rule = f"Bash({report['start_path_quoted']} -I -S -B:*)"
    assert rule in settings["permissions"]["allow"], settings["permissions"]["allow"]

    # A kernel call as the stage prose writes it, the start path as preflight printed it and each other path as it is.
    script = scripts / "gate_eval.py"
    arguments = f"--project-root {fixture.repo} --help"
    head = f"{report['start_path_quoted']} -I -S -B"
    decision, reason = _guard_decides(fixture, f"{head} {script} {arguments}")
    assert decision == "deny" and "G-kernel-form-02" in reason, reason
    spelled = dict(_SPELLED_WORD.findall(reason))
    assert spelled == {str(script): start_check.quoted(str(script))[1:-1], str(fixture.repo): start_check.quoted(str(fixture.repo))[1:-1]}, reason

    # The same call, each word spelled as the deny gives it: allowed, and bash runs it as one call of the script.
    command = f"{head} {spelled[str(script)]} --project-root {spelled[str(fixture.repo)]} --help"
    assert command.startswith(rule[len("Bash(") : -len(":*)")])
    assert _guard_decides(fixture, command) == ("allow", "")
    assert "usage:" in _runs_once(fixture, command).stdout

    # The way out the deny prints, followed by the arguments as spelled: allowed, and run.
    way_out = re.search(r"The way out: run `([^`]*)`, followed by its arguments", reason)
    assert way_out is not None, reason
    fed_back = f"{way_out.group(1)} --project-root {spelled[str(fixture.repo)]} --help"
    assert _guard_decides(fixture, fed_back) == ("allow", "")
    assert "usage:" in _runs_once(fixture, fed_back).stdout

    # The command the start-time self-check prints for a script started in another form: allowed, and run.
    refused = subprocess.run(
        [fixture.interpreter, str(script), "--help"], cwd=fixture.repo, env=fixture.env, capture_output=True, text=True, timeout=180
    )
    assert refused.returncode == 1, (refused.returncode, refused.stderr)
    printed = refused.stderr.strip().splitlines()[-1]
    assert printed == start_check.accepted_command(start, str(script)), refused.stderr
    assert _guard_decides(fixture, f"{printed} --help") == ("allow", "")
    assert "usage:" in _runs_once(fixture, f"{printed} --help").stdout


# ---------------------------------------------------------------------------
# A record a newer release wrote ends every launch path
# ---------------------------------------------------------------------------

_NEWER_RECORDS = ["newer-pin-copies", "newer-pin-history-lines"]
_NEWER_PATHS = [
    "boundary-declaration",
    "broken-state-ruling",
    "pin-break-ruling",
    "unfinished-segment-with-a-pin-break-ruling",
    "unfinished-segment-with-no-trigger",
    "a-first-launch-stopped-before-its-pin",
]
_RECORD_KINDS = ("pin-copy-1", "pin-copy-2", "pin-history-copy", "pin-history")


def _held(fixture) -> dict:
    """The bytes of each pin copy and pin-history copy, None for one that is absent."""
    return {kind: _path(fixture, kind).read_bytes() if _path(fixture, kind).exists() else None for kind in _RECORD_KINDS}


def _onto_the_launch_path(fixture, tmp_path: Path, path: str, unfinished: str = "record-deleted") -> str:
    """Leave the fixture repository where its next preflight takes the launch path `path`, one of _NEWER_PATHS, a
    segment made unfinished left as `unfinished` says (_unfinish); the latest segment."""
    if path == "a-first-launch-stopped-before-its-pin":
        script = _seeded_copy(tmp_path, "preflight_check.py", _FAILURE + _FAILS["pin-copy-1"], wraps=(), before=_MAIN_GUARD)
        assert fixture.run(script=script).returncode == 1
        segment = _segments(fixture)[-1]
    else:
        segment = _launched(fixture)["segment"]
    if path.startswith("unfinished-segment"):
        _unfinish(fixture, unfinished, segment)
    if path == "pin-break-ruling":
        _change_pinned_input(fixture)
    if path.endswith("pin-break-ruling"):
        _declare(fixture, "pin-break-ruling", segment=segment, story=_STORY)
    elif path in ("boundary-declaration", "broken-state-ruling"):
        _declare(fixture, path, segment=segment)
    return segment


@pytest.mark.parametrize("record", _NEWER_RECORDS)
@pytest.mark.parametrize("path", _NEWER_PATHS)
def test_a_record_a_newer_release_wrote_ends_every_launch(path, record, repository, tmp_path):
    fixture = repository
    lib = _lib()
    _onto_the_launch_path(fixture, tmp_path, path)
    if record == "newer-pin-copies":
        pin = json.loads(_path(fixture, "pin-copy-1").read_bytes()) if _path(fixture, "pin-copy-1").exists() else {}
        for kind in ("pin-copy-1", "pin-copy-2"):
            _path(fixture, kind).parent.mkdir(parents=True, exist_ok=True)
            _path(fixture, kind).write_text(json.dumps({**pin, "schema": 2}) + "\n", encoding="utf-8")
        newer = _path(fixture, "pin-copy-1")
    else:
        for kind in ("pin-history-copy", "pin-history"):
            _path(fixture, kind).parent.mkdir(parents=True, exist_ok=True)
            lib.record_io.append(_path(fixture, kind), {**_OTHER_LAUNCH, "schema": 2})
        newer = _path(fixture, "pin-history-copy")
    before, folders = _held(fixture), _segments(fixture)

    done = fixture.run()
    assert done.returncode == 1 and done.stdout == "", (done.returncode, done.stdout, done.stderr)
    assert len(done.stderr.strip().splitlines()) == 1, done.stderr
    assert f"{newer}: a newer UCG release wrote this record (schema 2" in done.stderr, done.stderr
    assert (_held(fixture), _segments(fixture)) == (before, folders)


# ---------------------------------------------------------------------------
# A log the launch reads that does not read, or holds an entry a newer release wrote, ends every launch path
# ---------------------------------------------------------------------------

# What is done to a log the launch reads: the latest segment's record, the step log, or the step-log listing of the
# last completed launch, which a new segment's launch and a pin break list the step log from. The control does nothing.
_LOG_FAULTS = [
    "control-nothing-done",
    "segment-record-holding-a-newer-entry",
    "segment-record-this-account-cannot-read",
    "segment-record-that-is-a-folder",
    "segment-record-with-a-damaged-line",
    "step-log-holding-a-newer-line",
    "step-log-this-account-cannot-read",
    "step-log-listing-this-account-cannot-read",
]
# A first launch lists the step log from its first entry and reads no listing.
_LOG_CASES = [
    (path, fault)
    for path in _NEWER_PATHS
    for fault in _LOG_FAULTS
    if not (path == "a-first-launch-stopped-before-its-pin" and fault.startswith("step-log-listing"))
]


def _fault_in_a_log(fixture, fault: str, segment: str) -> tuple[Path | None, str | None]:
    """`fault`, one of _LOG_FAULTS, done to its log, the segment record and the step-log listing being those of
    `segment`, save the mode a fault ending in `cannot-read` takes away, which the caller takes; the log, and the
    words the launch's refusal names it and its cause in."""
    if fault.startswith("control"):
        return None, None
    if fault.startswith("segment-record"):
        log = _path(fixture, "segment-record", segment_id=segment, name="segment")
    elif fault.startswith("step-log-listing"):
        log = _path(fixture, "segment-record", segment_id=segment, name="step-log-listing")
    else:
        log = _path(fixture, "step-log")
    log.parent.mkdir(parents=True, exist_ok=True)
    if "newer" in fault:
        _lib().record_io.append(log, {"schema": 2, "entry": "sample-later-kind", "written_at": "2026-12-01T00:00:00Z"})
        return log, f"{log}: a newer UCG release wrote this record (schema 2; this release reads schema 1 and lower): install that release or a later one"
    if fault.endswith("cannot-read"):
        log.touch()
        return log, f"{log} cannot be read or written (Permission denied); make it readable and writable for this account again"
    if fault.endswith("folder"):
        _unfinish(fixture, "record-a-folder", segment)
        return log, f"{log} cannot be read or written (Is a directory); make it readable and writable for this account again"
    # A line that is no JSON before the last whole entry.
    lines = log.read_bytes().splitlines(keepends=True)
    log.write_bytes(b"".join([*lines[:-1], b"sample damaged line\n", lines[-1]]))
    return log, (
        f"{log}: line {len(lines)} is not a whole entry, and no cut-line entry right after it names it; put its lines "
        "back as UCG wrote them, outside the session"
    )


@pytest.mark.parametrize(("path", "fault"), _LOG_CASES, ids=[f"{path}-{fault}" for path, fault in _LOG_CASES])
def test_a_log_the_launch_reads_that_does_not_read_ends_every_launch(path, fault, repository, tmp_path):
    """A log the launch reads to tell what is pending and what each segment consumed, read as holding no entry, sets a
    consumed declaration pending again, or hides one that is pending: on every launch path, the launch refuses in one
    line naming the log and its cause, or the release that wrote it, and writes nothing. The control launches."""
    fixture = repository
    if fault.endswith("cannot-read") and os.geteuid() == 0:
        pytest.skip("an account that bypasses permissions reads every file")
    # A segment made unfinished keeps its record, holding no start path, for the fault to be done to.
    segment = _onto_the_launch_path(fixture, tmp_path, path, unfinished="record-with-no-start-path")
    log, words = _fault_in_a_log(fixture, fault, segment)
    folders = (fixture.state_base, _common_dir(fixture) / "ucg", fixture.repo / ".claude")
    before = _tree(*folders)
    mode = stat.S_IMODE(log.stat().st_mode) if log is not None and fault.endswith("cannot-read") else None
    if mode is not None:
        log.chmod(0)
    try:
        done = fixture.run()
    finally:
        if mode is not None:
            log.chmod(mode)

    if words is None:
        assert done.returncode == 0, done.stderr
        assert _SEGMENT_ID.fullmatch(str(_report(done)["launch"].get("segment"))), done.stdout
        return
    assert done.returncode == 1 and done.stdout == "", (done.returncode, done.stdout, done.stderr)
    assert done.stderr.splitlines() == [f"UCG could not launch the segment: {words}, then run preflight again."], done.stderr
    assert _changed(before, _tree(*folders)) == [], "the launch wrote before it refused"


# ---------------------------------------------------------------------------
# A pin pair broken by a removed copy after stopped launches
# ---------------------------------------------------------------------------

# What removing a copy breaks: pin copy 2 over a completed pin, and both pin-history copies after a completed launch.
_REMOVED = {"pin-copy-2-removed": ("pin-copy-2",), "both-pin-history-copies-removed": ("pin-history-copy", "pin-history")}
# The relaunches stopped before that: before the second pin-history copy, then before pin copy 2.
_STOPPED = {"one-stopped-relaunch": ("pin-history",), "two-stopped-relaunches": ("pin-history", "pin-copy-2")}


@pytest.mark.parametrize("stopped", list(_STOPPED))
@pytest.mark.parametrize("removed", list(_REMOVED))
def test_a_removed_copy_after_stopped_launches_is_a_broken_pair(removed, stopped, repository, tmp_path):
    fixture = repository
    lib = _lib()
    first = _launched(fixture)
    _unfinish(fixture, "record-with-no-start-path", first["segment"])
    for stop in _STOPPED[stopped]:
        script = _seeded_copy(tmp_path / stop, "preflight_check.py", _FAILURE + _FAILS[stop], wraps=(), before=_MAIN_GUARD)
        assert fixture.run(script=script).returncode == 1
    for kind in _REMOVED[removed]:
        _path(fixture, kind).unlink()
    common = _common_dir(fixture)
    assert not any(lib.pin_common.half_written_by(common, segment) for segment in lib.pin_common.half_made_since_launch(common))
    folders = _segments(fixture)

    done = fixture.run()
    assert done.returncode == 1 and lib.pin_common.BROKEN_PIN_WAY_OUT in done.stderr, (done.returncode, done.stderr)
    assert _segments(fixture) == folders


# ---------------------------------------------------------------------------
# Two first launches started together on a repository with no state root
# ---------------------------------------------------------------------------

# The first folder a process makes, made a second after it was asked for, so two first launches started together both
# find the state root absent before either makes it.
_SLOW_FIRST_FOLDER = """

import time as _sample_time

_sample_mkdir = Path.mkdir
_sample_slept = []


def _sample_slow_mkdir(self, *args, **kwargs):
    if not _sample_slept:
        _sample_slept.append(self)
        _sample_time.sleep(1.0)
    return _sample_mkdir(self, *args, **kwargs)


Path.mkdir = _sample_slow_mkdir
"""


def test_two_first_launches_started_together(repository, tmp_path):
    fixture = repository
    assert not fixture.state_base.exists()
    script = _seeded_copy(tmp_path, "lib/launch_steps.py", _SLOW_FIRST_FOLDER, wraps=("_make",))
    started = [_preflight_started(fixture, script, fixture.env) for _ in range(2)]
    done = [(process.wait(timeout=180), *process.communicate()) for process in started]
    assert [code for code, _out, _err in done] == [0, 0], done
    launched = [json.loads(out).get("launch") for _code, out, _err in done]
    assert sorted(bool(launch and "segment" in launch) for launch in launched) == [False, True], launched
    assert len(_segments(fixture)) == 1


# ---------------------------------------------------------------------------
# A recorded start path that is gone
# ---------------------------------------------------------------------------

_PREFLIGHT_ARGUMENTS = (
    "--epic",
    "61",
    "--tea-config",
    "{project-root}/_bmad/tea/config.yaml",
    "--impl-artifacts",
    "{project-root}/_bmad-output/implementation-artifacts",
)


def _started_in_the_root(fixture, head: list[str], script: Path, env: dict, *args: str) -> subprocess.CompletedProcess:
    """`script` started with `head` from the project root, on it, with preflight's arguments and `args`."""
    argv = [*head, str(script), "--project-root", str(fixture.repo), *_PREFLIGHT_ARGUMENTS, *args]
    return subprocess.run(argv, cwd=fixture.repo, env=env, capture_output=True, text=True, timeout=180)


def test_a_stopped_first_launch_whose_interpreter_is_gone(repository, tmp_path):
    fixture = repository
    _lib()
    from lib import start_check

    chosen = tmp_path / "sample-first-python" / fixture.minor
    chosen.parent.mkdir()
    os.symlink(fixture.interpreter, chosen)
    env = dict(fixture.env, PATH=os.pathsep.join([str(fixture.bin), str(chosen.parent), str(fixture.python)]))
    script = _seeded_copy(tmp_path, "preflight_check.py", _FAILURE + _FAILS["pin-copy-2"], wraps=(), before=_MAIN_GUARD)
    assert fixture.run(script=script, env=env).returncode == 1
    common = _common_dir(fixture)
    assert start_check.recorded_start_path(common) == str(chosen)
    os.unlink(chosen)
    env = fixture.env
    other = str(fixture.python / fixture.minor)
    kernel = [other, "-I", "-S", "-B"]
    pins = _held(fixture)

    # Started in another form, preflight is refused naming the kernel form on the interpreter it ran on.
    refused = _started_in_the_root(fixture, [other], _SCRIPTS / "preflight_check.py", env)
    assert refused.returncode == 1 and refused.stderr.strip().splitlines()[-1] == start_check.accepted_command(
        os.path.realpath(other), str(_SCRIPTS / "preflight_check.py")
    ), refused.stderr
    # Another kernel script gets no such start.
    gate = _started_in_the_root(fixture, kernel, _SCRIPTS / "gate_eval.py", env, "--rollup")
    assert gate.returncode == 1 and str(chosen) in gate.stderr, gate.stderr
    assert _held(fixture) == pins

    # In the kernel start form on another interpreter, preflight completes the launch and records that start path.
    done = _started_in_the_root(fixture, kernel, _SCRIPTS / "preflight_check.py", env)
    report = _report(done)
    assert report["launch"].get("reason") == "first-launch", report["launch"]
    assert start_check.recorded_start_path(common) == report["start_path"] != str(chosen)
    assert os.path.exists(report["start_path"])


@pytest.mark.parametrize("mode", ["no-launch-due", "rollup"])
def test_a_gone_start_path_with_no_launch_due_names_rearm(mode, repository, tmp_path):
    fixture = repository
    _lib()
    from lib import start_check

    chosen = tmp_path / "sample-first-python" / fixture.minor
    chosen.parent.mkdir()
    os.symlink(fixture.interpreter, chosen)
    _launched(fixture, env=dict(fixture.env, PATH=os.pathsep.join([str(fixture.bin), str(chosen.parent), str(fixture.python)])))
    common = _common_dir(fixture)
    assert start_check.recorded_start_path(common) == str(chosen)
    os.unlink(chosen)
    pins, folders = _held(fixture), _segments(fixture)
    args = ("--rollup",) if mode == "rollup" else ()

    done = _started_in_the_root(fixture, [str(fixture.python / fixture.minor), "-I", "-S", "-B"], _SCRIPTS / "preflight_check.py", fixture.env, *args)
    assert done.returncode == 1 and done.stdout == "", (done.returncode, done.stdout, done.stderr)
    lines = done.stderr.strip().splitlines()
    assert len(lines) == 1 and str(chosen) in lines[0] and "/scripts/rearm.py" in lines[0], done.stderr
    assert (_held(fixture), _segments(fixture)) == (pins, folders)


# Kernel scripts other than preflight, each with arguments that would run it, and the status it refuses with.
_GONE_SCRIPTS = {"drive_epic.py": (("--help",), 1), "gate_eval.py": (("--rollup",), 1), "status_render.py": (("--help",), 0)}


@pytest.mark.parametrize("due", ["no-launch-due", "a-launch-due"])
@pytest.mark.parametrize("name", list(_GONE_SCRIPTS))
def test_a_gone_start_path_ends_another_kernel_script_naming_the_next_step(name, due, repository, tmp_path):
    fixture = repository
    _lib()
    from lib import start_check

    chosen = tmp_path / "sample-first-python" / fixture.minor
    chosen.parent.mkdir()
    os.symlink(fixture.interpreter, chosen)
    env = dict(fixture.env, PATH=os.pathsep.join([str(fixture.bin), str(chosen.parent), str(fixture.python)]))
    if due == "a-launch-due":
        # A first launch stopped before pin copy 2: its segment holds no completed launch, so one is due.
        seeded = _seeded_copy(tmp_path, "preflight_check.py", _FAILURE + _FAILS["pin-copy-2"], wraps=(), before=_MAIN_GUARD)
        assert fixture.run(script=seeded, env=env).returncode == 1
    else:
        _launched(fixture, env=env)
    assert start_check.recorded_start_path(_common_dir(fixture)) == str(chosen)
    os.unlink(chosen)
    other = str(fixture.python / fixture.minor)
    args, status = _GONE_SCRIPTS[name]
    pins, folders = _held(fixture), _segments(fixture)

    done = subprocess.run(
        [other, "-I", "-S", "-B", str(_SCRIPTS / name), *args], cwd=fixture.repo, env=fixture.env, capture_output=True, text=True, timeout=180
    )

    lines = done.stderr.strip().splitlines()
    assert done.returncode == status and done.stdout == "" and len(lines) == 1, (done.returncode, done.stdout, done.stderr)
    said = lines[0]
    assert said.startswith(f"UltraCode-Goal: {name} refuses to start: the recorded start path {chosen}, "), said
    assert "is gone, so no kernel script starts in the kernel start form until a new one is recorded." in said, said
    # The gone start path is named once, as gone, and the one command named starts on no such path.
    named = re.findall(r"`([^`]*)`", said)
    assert said.count(str(chosen)) == 1 and len(named) == 1, said
    assert (_held(fixture), _segments(fixture)) == (pins, folders)
    if due == "no-launch-due":
        assert named[0] == f"uv run --no-config {start_check.quoted(str(_SCRIPTS.parent))}/scripts/rearm.py", said
        assert "rearm.py, typed in a terminal outside the session" in said, said
        assert os.path.isfile(shlex.split(named[0])[-1])
        return
    assert named[0] == start_check.accepted_command(os.path.realpath(other), str(_SCRIPTS / "preflight_check.py")), said
    assert "preflight's segment launch, which is due and records a new start path" in said, said
    # Run as named, followed by preflight's arguments, from the project root: the launch completes on that interpreter.
    arguments = shlex.join(["--project-root", str(fixture.repo), *_PREFLIGHT_ARGUMENTS])
    ran = subprocess.run(
        [shutil.which("bash") or "/bin/bash", "-c", f"{named[0]} {arguments}"],
        cwd=fixture.repo,
        env=fixture.env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    report = _report(ran)
    assert report["launch"].get("reason") == "first-launch", report["launch"]
    assert start_check.recorded_start_path(_common_dir(fixture)) == report["start_path"] != str(chosen)


# The run values of a run that protects a branch other than `main`.
_PROTECTING_VALUES = {"protected_branches": ["main", "sample-release"], "epic_branch_prefix": "sample-epic/"}


def _typed_in_a_terminal(command: str, cwd: Path, env: dict) -> subprocess.CompletedProcess:
    """`command` typed in bash in a terminal, the word rearm.py waits for typed after it."""
    master, slave = os.openpty()
    try:
        process = subprocess.Popen(
            [shutil.which("bash") or "/bin/bash", "-c", command], cwd=cwd, env=env, stdin=slave, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
        )
    finally:
        os.close(slave)
    try:
        os.write(master, b"rearm\n")
        stdout, stderr = process.communicate(timeout=180)
    except BaseException:
        process.kill()
        process.wait()
        raise
    finally:
        os.close(master)
    return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)


@pytest.mark.parametrize("due", ["a-first-launch-stopped-before-its-pin", "a-boundary-declaration-over-a-sound-pin"])
def test_a_gone_start_path_keeps_the_branches_the_run_protects(due, repository, tmp_path):
    fixture = repository
    _lib()
    from lib import start_check

    chosen = tmp_path / "sample-first-python" / fixture.minor
    chosen.parent.mkdir()
    os.symlink(fixture.interpreter, chosen)
    env = dict(fixture.env, PATH=os.pathsep.join([str(fixture.bin), str(chosen.parent), str(fixture.python)]))
    values = ("--workflow-values", json.dumps(_PROTECTING_VALUES))
    if due == "a-first-launch-stopped-before-its-pin":
        seeded = _seeded_copy(tmp_path, "preflight_check.py", _FAILURE + _FAILS["pin-copy-2"], wraps=(), before=_MAIN_GUARD)
        assert fixture.run(script=seeded, env=env, args=values).returncode == 1
    else:
        first = _launched(fixture, env=env, args=values)
        _declare(fixture, "boundary-declaration", segment=first["segment"])
    _git_helper().git(fixture.repo, "checkout", "-q", "-b", "sample-release")
    assert _guard_refuses_a_commit(fixture)
    os.unlink(chosen)
    other = str(fixture.python / fixture.minor)

    done = subprocess.run(
        [other, "-I", "-S", "-B", str(_SCRIPTS / "drive_epic.py"), "--help"], cwd=fixture.repo, env=fixture.env, capture_output=True, text=True, timeout=180
    )
    assert done.returncode == 1 and "is gone" in done.stderr, done.stderr
    (named,) = re.findall(r"`([^`]*)`", done.stderr)
    if due == "a-first-launch-stopped-before-its-pin":
        # Preflight's launch, run as printed with the arguments preflight needs and no --workflow-values.
        assert named == start_check.accepted_command(os.path.realpath(other), str(_SCRIPTS / "preflight_check.py")), done.stderr
        arguments = shlex.join(["--project-root", str(fixture.repo), *_PREFLIGHT_ARGUMENTS])
        ran = subprocess.run(
            [shutil.which("bash") or "/bin/bash", "-c", f"{named} {arguments}"], cwd=fixture.repo, env=fixture.env, capture_output=True, text=True, timeout=180
        )
        assert _report(ran)["launch"].get("reason") == "first-launch", ran.stdout
    else:
        # rearm.py, typed as printed in a terminal, `uv run --no-config` taken as the other interpreter, and every
        # other uv call, the interpreter search among them, left to uv.
        assert named == f"uv run --no-config {start_check.quoted(str(_SCRIPTS.parent))}/scripts/rearm.py", done.stderr
        uv = tmp_path / "sample-uv" / "uv"
        uv.parent.mkdir()
        real = shlex.quote(os.path.realpath(fixture.bin / "uv"))
        uv.write_text(
            f'#!/bin/sh\nif [ "$1" = run ] && [ "$2" = --no-config ]; then shift 2; exec {shlex.quote(other)} "$@"; fi\nexec {real} "$@"\n',
            encoding="utf-8",
        )
        uv.chmod(0o755)
        ran = _typed_in_a_terminal(named, fixture.repo, dict(fixture.env, PATH=f"{uv.parent}{os.pathsep}{fixture.env['PATH']}"))
        assert ran.returncode == 0, ran.stderr
    assert start_check.recorded_start_path(_common_dir(fixture)) not in (None, str(chosen))
    assert _guard_refuses_a_commit(fixture), "a commit on the branch the run protects is let through"
