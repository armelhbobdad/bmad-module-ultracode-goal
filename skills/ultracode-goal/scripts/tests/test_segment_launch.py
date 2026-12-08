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
- The launch runs only on a report whose blockers are none or only
  `git_branch` and `git_clean`, and there only when no pin witness exists or
  the step log holds a boundary declaration, a pin-break ruling or a
  broken-state ruling no launch has consumed. On any other report it writes
  nothing, consumes no entry and names the blockers it waits on under its
  key. A step log that cannot be read holds no entry, and a launch cut off
  before its segment record leaves no witness. Its seeded case shows the check
  reporting a write.
- The hash of each pin-history entry the launch appends is in its carrier,
  the segment record, before the entry is appended. A broken-state launch
  keeps each old pin-history copy under a dated name and starts both afresh.
  Its seeded case shows the check reporting an entry appended before its
  carrier holds it.
- The launch writes the tip record's segment-open entry, with the tips of the
  Epic branch and of every protected branch, and prints every step-log entry
  since the last pin under its key, storing that listing in the segment's
  folder and its digest in the segment record.
- A first launch from a headless session writes what an attended one writes.
- A new segment's id follows the current one's, a second later when the clock
  has not moved past it.
- The UCG version comes from a package.json only when that file is UCG's.

Every launch runs on the shared launch fixture, `launch_repository` in
`conftest.py`, started in the kernel start form once a launch has pinned the
repository; a launch whose record writes a test reads in order runs through
the fixture's trace driver. The kernel's modules are loaded inside each test's
body. Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import functools
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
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
    folder = _state_root(fixture) / "segments"
    return sorted(os.listdir(folder)) if folder.is_dir() else []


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
    if case == "unconsumed-pin-break-ruling-on-a-witness-with-no-segment":
        # A pin copy and no segment: the launch opens one.
        witness = _path(fixture, "pin-copy-1")
        witness.parent.mkdir()
        witness.write_text("{}\n", encoding="utf-8")
        _declare(fixture, "pin-break-ruling", segment="seg-20260101T000000Z", story=_STORY)
        return None
    first = _launched(fixture)
    if case == "witness-with-nothing-unconsumed":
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


# The cases where no launch runs, with nothing to wait on.
_NO_LAUNCH = ("witness-with-nothing-unconsumed", "witness-with-every-entry-consumed", "witness-and-a-step-log-that-cannot-be-read")

_TRIGGER_CASES = [
    "first-preflight-holding-only-branch-and-clean",
    "witness-with-nothing-unconsumed",
    "witness-with-every-entry-consumed",
    "witness-and-a-step-log-that-cannot-be-read",
    "unconsumed-boundary-declaration",
    "unconsumed-pin-break-ruling",
    "unconsumed-broken-state-ruling",
    "first-preflight-after-a-launch-cut-off-before-its-segment-record",
    "unconsumed-pin-break-ruling-on-a-witness-with-no-segment",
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
    report = _report(done)

    blockers = [blocker["id"] for blocker in report["blockers"]]
    if waits_on is not None:
        assert "git_branch" in blockers and set(blockers) - _LAUNCH_BLOCKERS == set(waits_on), blockers
        assert report["launch"] == {"waits_on": waits_on}
        assert _changed(before, _tree(*folders)) == [], "a launch that waits wrote something"
        return
    assert set(blockers) <= _LAUNCH_BLOCKERS, blockers
    if case == "first-preflight-holding-only-branch-and-clean":
        assert set(blockers) == _LAUNCH_BLOCKERS
    if case in _NO_LAUNCH:
        assert "launch" not in report
        assert _changed(before, _tree(*folders)) == [], "a preflight with nothing to consume wrote something"
        if case == "witness-and-a-step-log-that-cannot-be-read":
            assert f"UCG could not read {_path(fixture, 'step-log')}" in done.stderr
        else:
            assert done.stderr == ""
        return
    assert _SEGMENT_ID.fullmatch(str(report["launch"].get("segment"))), report.get("launch")
    pins_after, lines_after = _written(fixture)
    for kind, inode in pins_after.items():
        assert inode is not None and inode != pins_before[kind], f"the launch wrote no {kind}"
    assert lines_after > lines_before, "the launch wrote no segment-record entry"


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
# A segment later than the launched one, cut off after its launch plan-row record.
_CUT_OFF = "seg-20991231T235959Z"
_CARRIED = {
    "first-launch": [("launch", "first-launch")],
    "boundary-re-pin": [("launch", "boundary-re-pin")],
    "pin-break": [("ruling", "pin-break")],
    "pin-break-on-a-segment-cut-off-before-its-record": [("ruling", "pin-break")],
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
    elif launch == "pin-break-on-a-segment-cut-off-before-its-record":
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
    if launch == "pin-break":
        assert segment == first["segment"]
    elif launch == "pin-break-on-a-segment-cut-off-before-its-record":
        assert segment == _CUT_OFF
    elif first is not None:
        assert segment != first["segment"]
    carrier = _segment_record(fixture, segment)[-1]
    assert carrier["pin_history_hashes"] == [_entry_hash(entry) for entry in appended]
    if launch.startswith("pin-break"):
        # The old pin digest the segment's record holds, none for a segment cut off before its record.
        old_digest = first["pin_digest"] if launch == "pin-break" else None
        assert (appended[0]["old_pin_digest"], appended[0]["new_pin_digest"]) == (old_digest, printed["pin_digest"])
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
# The tip record's segment-open entry
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("case", ["epic-branch-present", "epic-branch-absent"])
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
    for name in ("main", "sample-release", "sample-absent"):
        args += ("--protected-branch", name)

    segment = _report(fixture.run(args=args))["launch"]["segment"]

    entries = _lib().record_io.read_lines(_path(fixture, "tip-record", segment_id=segment), schema=1)
    assert len(entries) == 1
    entry = entries[0]
    assert (entry["entry"], entry["segment"]) == ("segment-open", segment)
    assert entry["epic_branch"] == {"name": f"{prefix}61", "tip": epic_tip}
    assert entry["protected_branches"] == {"main": main_tip, "sample-release": release_tip, "sample-absent": None}
    assert main_tip != release_tip and epic_tip != main_tip


# ---------------------------------------------------------------------------
# The step-log listing
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("log", ["entries-since-the-last-pin", "step-log-shorter-than-the-last-listing"])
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
    assert [entry["entry"] for entry in _segment_record(fixture, launch["segment"])] == ["interpreter", "tool-paths", "launch"]
    for kind in ("pin-history-copy", "pin-history"):
        assert [(entry["class"], entry["reason"]) for entry in _history(fixture, kind)] == [("launch", "first-launch")]


# ---------------------------------------------------------------------------
# The id of a new segment
# ---------------------------------------------------------------------------


def test_new_segment_follows_the_current_one():
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    import preflight_check

    # A current segment the clock has not reached: the new one is a second later.
    assert preflight_check.new_segment_id("seg-20991231T235959Z") == "seg-21000101T000000Z"
    from lib import ids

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
