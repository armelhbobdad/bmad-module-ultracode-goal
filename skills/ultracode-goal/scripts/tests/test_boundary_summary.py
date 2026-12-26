#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the boundary summary: `lib/segment_summary.py`, which computes it from UCG's records, the two scripts that
print it, `boundary_summary.py` and `status_render.py`, and `lib/metrics_sources.py`, the release that first ships the
source of each of its lines.

The records are the ones `summary_records.py` writes: through the kernel's own writers in this process, where a test
sets every value, or by the kernel's own scripts. The expected lines are written out here, with the file each names.

- `test_no_figure_from_prose`: the running script opens no story file, decision log, run report, ledger or heartbeat,
  prints no figure planted in one, and opens each record its lines name. Each seeded case is a copy that reads one.
- `test_unshipped_reads_na`: every line reads n/a on a pin of a release before the one that ships its source, and none
  does on that release, a pre-release or a build of it, or a later one.
- `test_missing_reads_unreadable`: each record absent, damaged, of a newer schema or a folder reads unreadable, with
  the file and the reason, and the sections that do not read it stay as they were.
- `test_lists_pin_history`, `test_lists_step_log`, `test_lists_break_and_rearm`, `test_lists_remediation_commits`: each
  entry, in order, with each value it holds.
- `test_lists_saved_approvals`: each entry added to and removed from `permissions.allow` of the local settings file since
  the segment's launch; `test_saved_approvals_of_the_checkout_armed_last` and
  `test_saved_approvals_that_cannot_be_told`: which file that is, and each state in which it is not known.
- `test_ucgs_own_rules_left_out`: no line for an allow rule UCG's own arming wrote, whichever file of a checkout holds it
  and whatever changed it, and one for each rule a person approved or took out beside it.
- `test_lists_new_program_keys`: each git key whose value is a program that is new at a story start of the segment, told
  against the start before it, over the segments and past a record that does not read;
  `test_the_keys_of_a_later_segment_are_told_of_no_start`; `test_lists_the_keys_of_real_story_starts`:
  the same of starts a session made.
- `test_tool_path_changes_shown`, `test_interpreter_version_change_shown`: old and new of each recorded field that
  differs from what the last completed launch before the segment's recorded.

The tests after these hold the rest of what the module says: the repository it finds nothing to read in, a launch, a
pin break or a re-arm stopped part way, copies that differ, malformed entries, what a typed text cannot fake, and that
it only reads.

The modules the summary adds are loaded inside the tests, never at file level. Every value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import importlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
_SCRIPTS = _TESTS.parent
if str(_TESTS) not in sys.path:
    sys.path.insert(0, str(_TESTS))

import summary_records
from summary_records import FIRST, SECOND, THIRD, at, digest

_SKILL = _SCRIPTS.parents[1] / "ucg-status" / "SKILL.md"
_PATH_FIELDS = ("start_path", "real_path", "git", "git_real_path", "gh", "gh_real_path")


# ---------------------------------------------------------------------------
# Reading the summary
# ---------------------------------------------------------------------------


def _lib(name: str):
    summary_records.library()
    return importlib.import_module(f"lib.{name}")


@pytest.fixture
def records(tmp_path, monkeypatch):
    """A repository whose records the test writes."""
    return summary_records.Records(tmp_path, monkeypatch)


@pytest.fixture
def everything(records):
    """That repository after two launches, with something to list in every section."""
    summary_records.everything(records)
    return records


def _summary(records) -> dict:
    return _lib("segment_summary").of_repository(records.common)


def _section(records, name: str) -> list[str]:
    """The printed lines of the section `name`."""
    return _lib("segment_summary").rendered_lines([line for line in _summary(records)["lines"] if line["line"] == name])


def _sections(records) -> dict[str, list[str]]:
    """The printed lines of each section, by its name."""
    module = _lib("segment_summary")
    told: dict[str, list[str]] = {}
    for line in _summary(records)["lines"]:
        told.setdefault(line["line"], []).extend(module.rendered_lines([line]))
    return told


def _line(text: str, *sources) -> str:
    """The printed line that says `text` and names `sources`."""
    return f"- {text} [{', '.join(str(source) for source in sources)}]"


def _start(script: Path, *words: str, cwd: Path, start: str = summary_records.INTERPRETER, env: dict | None = None):
    """The finished process of `script`, in the kernel start form, in the folder `cwd`."""
    argv = [start, *summary_records.KERNEL_FLAGS, str(script), *words]
    return subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True, timeout=120)


def _copy_of_scripts(root: Path) -> Path:
    copy = root / "scripts"
    shutil.copytree(_SCRIPTS, copy, ignore=shutil.ignore_patterns("__pycache__", "tests"))
    return copy


# ---------------------------------------------------------------------------
# What the summary is read from
# ---------------------------------------------------------------------------

# Each file of a project that a model writes, with the figure planted in it.
_PROSE = {
    "story-file": ("_bmad-output/implementation-artifacts/61-1-sample-story.md", "7301641"),
    "decision-log": ("_bmad-output/ultracode-goal/epic-61/.decision-log.md", "7302652"),
    "run-report": ("_bmad-output/ultracode-goal/epic-61/run-report.md", "7303663"),
    "deferred-work-ledger": ("_bmad-output/implementation-artifacts/deferred-work.md", "7304674"),
    "heartbeat": ("_bmad-output/implementation-artifacts/run-status.json", "7305685"),
}
# At the end of a copy of the module: its text then ends with what one of those files holds.
_READS_PROSE = """

_rendered_from_records = rendered


def rendered(summary):
    with open({path!r}, encoding="utf-8") as prose:
        return [*_rendered_from_records(summary), "- " + prose.read().strip()]
"""


@pytest.mark.parametrize("read", [None, *_PROSE], ids=["as-shipped", *(f"seeded-a-copy-that-reads-the-{name}" for name in _PROSE)])
def test_no_figure_from_prose(read, everything, tmp_path):
    planted = {}
    for name, (relative, figure) in _PROSE.items():
        path = everything.repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"total": f"{figure} criteria pass"}) + "\n", encoding="utf-8")
        planted[name] = (os.path.realpath(path), figure)
    scripts = _SCRIPTS
    if read is not None:
        scripts = _copy_of_scripts(tmp_path)
        with open(scripts / "lib" / "segment_summary.py", "a", encoding="utf-8") as module:
            module.write(_READS_PROSE.format(path=planted[read][0]))

    done, events = summary_records.told(scripts / "boundary_summary.py", cwd=everything.repo, log=tmp_path / "opened")

    assert (done.returncode, done.stderr) == (0, "")
    # The script runs in the repository's folder, so a relative path is read from there.
    paths = [path for event, path, _writes in events if event in ("open", "os.listdir", "os.scandir") and path]
    touched = {os.path.realpath(everything.repo / path) for path in paths}
    opened = [name for name, (path, _figure) in planted.items() if path in touched]
    shown = [name for name, (_path, figure) in planted.items() if figure in done.stdout]
    assert (opened, shown) == (([], []) if read is None else ([read], [read]))
    if read is None:
        # Nothing of the work tree is opened but what lies in its `.git`, and its local settings file.
        inside = {path for path in touched if path.startswith(os.path.realpath(everything.repo) + os.sep)}
        assert {path for path in inside if not path.startswith(everything.common + os.sep)} == {str(everything.settings())} != inside
        told = [line for line in done.stdout.splitlines() if line.startswith("- ")]
        assert len(told) == len(_summary(everything)["lines"]) >= len(_lib("metrics_sources").FIRST_SHIPPED)
        for line in told:
            named = re.search(r" \[([^\[\]]+)\]$", line)
            assert named, line
            assert all(os.path.isabs(path) and path in touched for path in named[1].split(", ")), line


# ---------------------------------------------------------------------------
# The states of a line
# ---------------------------------------------------------------------------

_LINES = ("pin", "segment", "pin-history", "step-log", "breaks-and-re-arms", "recorded-paths", "remediation-commits", "boundary-pass")


@pytest.mark.parametrize(
    "version, ships",
    [
        pytest.param("7.0.0", False, id="an-earlier-major"),
        pytest.param("8.99.99", False, id="the-last-8.x"),
        pytest.param("8.99.99-rc.1", False, id="a-pre-release-of-the-last-8.x"),
        pytest.param("9.0.0-rc.1", True, id="a-pre-release-of-the-release-itself"),
        pytest.param("9.0.0", True, id="the-release-itself"),
        pytest.param("9.0.0+sample.2", True, id="a-build-of-the-release-itself"),
        pytest.param("9.0.1", True, id="a-later-patch"),
        pytest.param("9.10.0", True, id="a-later-minor"),
        pytest.param("10.0.0", True, id="a-later-major"),
    ],
)
def test_unshipped_reads_na(version, ships, records):
    records.launch(FIRST, 1, version=version, reason="first-launch")
    told = _sections(records)
    assert tuple(told) == _LINES
    if ships:
        assert not [line for lines in told.values() for line in lines if "n/a" in line]
        launched = _line(f"segment: {FIRST}; reason: first-launch; launched_at: {at(1)}", records.record())
        assert told["segment"] == [launched, *_saved_after(records, FIRST, _NO_CHANGE.format(FIRST))[1:]]
    else:
        unshipped = _line(f"n/a: its source first ships in UCG 9.0.0, and the pin names UCG {version}", records.pins[0])
        assert told == {name: [unshipped] for name in _LINES}


@pytest.mark.parametrize("copy", [0, 1], ids=["pin-copy-1", "pin-copy-2"])
def test_the_release_is_the_one_pin_copy_1_names(copy, everything):
    pin = json.loads(everything.pins[copy].read_bytes())
    everything.pins[copy].write_text(json.dumps({**pin, "ucg_version": "8.99.99"}), encoding="utf-8")
    told = _sections(everything)
    unshipped = [name for name, lines in told.items() if [line for line in lines if line.startswith("- n/a: ")]]
    assert tuple(told) == _LINES and unshipped == ([] if copy else list(_LINES))


def test_a_line_whose_source_ships_later_reads_na_alone(everything, monkeypatch):
    before = _sections(everything)
    monkeypatch.setitem(_lib("metrics_sources").FIRST_SHIPPED, "remediation-commits", "9.0.1")
    told = _sections(everything)
    unshipped = _line("n/a: its source first ships in UCG 9.0.1, and the pin names UCG 9.0.0", everything.pins[0])
    assert told == {**before, "remediation-commits": [unshipped]}


# Each record of the summary: the section whose line names it, and every section that reads it.
_READ_IN = {
    "pin-copy-1": ("pin", {"pin"}),
    "pin-copy-2": ("pin", {"pin"}),
    "pin-history-copy": ("pin-history", {"pin-history", "breaks-and-re-arms"}),
    "pin-history": ("pin-history", {"pin-history", "breaks-and-re-arms"}),
    "segment-record": ("segment", set(_LINES)),
    "tip-record": ("remediation-commits", {"remediation-commits", "segment"}),
    "step-log": ("step-log", {"step-log"}),
    "step-log-listing": ("step-log", {"step-log"}),
}
_NOT_WHOLE = "line 1 is not a whole entry, and no cut-line entry right after it names it"
_AS_WRITTEN = "; put its lines back as UCG wrote them, outside the session"
_NEWER = "a newer UCG release wrote this record (schema 2; this release reads schema 1 and lower): install that release or a later one"


def _damage(path: Path, how: str) -> None:
    """Damage the record at `path`: take it away, put a folder, a pipe or a device in its place, or change what it
    holds."""
    held = path.read_bytes()
    if how in ("absent", "folder", "pipe", "device"):
        path.unlink()
        if how == "folder":
            path.mkdir()
        elif how == "pipe":
            os.mkfifo(path)
        elif how == "device":
            path.symlink_to(os.devnull)
    elif how == "damaged":
        path.write_bytes(b"sample words\n" + held)
    else:
        path.write_bytes(re.sub(rb'"schema": ?1\b', b'"schema": 2', held))


# One pair is left out: a segment record of a newer schema is the current segment's all the same, which the test after
# this one holds.
_LEFT_OUT = {("segment-record", "of-a-newer-schema")}
_HOW = ("absent", "damaged", "folder", "pipe", "device", "of-a-newer-schema")
# The line of each section that would read a record of the state root, where pin copy 1, which places it, is no file.
_UNPLACED = "unreadable: pin copy 1 is no regular file, and it names the state root, so no record in the state root is read"


@pytest.mark.parametrize("kind, how", [(kind, how) for kind in _READ_IN for how in _HOW if (kind, how) not in _LEFT_OUT])
def test_missing_reads_unreadable(kind, how, everything):
    path = {
        "pin-copy-1": everything.pins[0],
        "pin-copy-2": everything.pins[1],
        "pin-history-copy": everything.histories[0],
        "pin-history": everything.histories[1],
        "segment-record": everything.record(),
        "tip-record": everything.tip(),
        "step-log": everything.log,
        "step-log-listing": everything.listing(),
    }[kind]
    before = _sections(everything)
    _damage(path, how)

    # A read that waits on a pipe ends the case here.
    with summary_records.within(30):
        told = _sections(everything)

    if kind == "pin-copy-1" and how in ("folder", "pipe", "device"):
        # The state root lies where pin copy 1 says, so nothing reads that path, and no record of the state root is read.
        unplaced = _line(_UNPLACED, path)
        assert told == {**{name: [unplaced] for name in _LINES}, "pin": [_line("unreadable: it is no regular file", path), unplaced]}
        return
    reason = {
        "absent": "it is absent",
        "folder": "it is no regular file",
        "pipe": "it is no regular file",
        "device": "it is no regular file",
        "of-a-newer-schema": _NEWER,
        "damaged": _NOT_WHOLE,
    }[how]
    if how == "damaged":
        if kind in ("pin-copy-1", "pin-copy-2"):
            reason = "not JSON: Expecting value: line 1 column 1 (char 0)"
        elif kind == "step-log":
            reason += "; mend or remove that line, outside the session"
        elif kind not in ("pin-history-copy", "pin-history"):
            reason += _AS_WRITTEN
    sources = [path]
    if kind == "step-log-listing":
        reason += ", so where the last pin stands is not known and every entry of the step log is listed"
    if (kind, how) == ("step-log", "absent"):
        # No record names an entry of it before the first decision: here each segment's listing does.
        reason = "it holds no entry, and another record shows that it held one"
        sources.append(everything.listing())
    section, reading = _READ_IN[kind]
    if section == "pin-history" and how in ("pipe", "device"):
        # Where a re-arm's pin completed is read from both copies, so the step log has no place to start from.
        reading = {*reading, "step-log"}
        assert told["step-log"][0] == _line(
            f"unreadable: {reason}, so where the last pin stands is not known and every entry of the step log is listed", path
        )
        assert len(told["step-log"]) == 4
    assert _line(f"unreadable: {reason}", *sources) in told[section]
    if kind == "tip-record":
        # The section of the segment reads it for one line of its own, by the words a story start uses of it.
        why = "it is gone" if how == "absent" else reason.removesuffix(_AS_WRITTEN)
        assert before["segment"][-1].startswith("- program-valued git key new at the story start of ")
        assert told["segment"] == [*before["segment"][:-1], _line(f"unreadable: {why}, {_KEYS_NOT_KNOWN.format(SECOND)}", path)]
    if section in ("pin", "pin-history"):
        # The other copy reads, so what it holds is listed, from it alone.
        [other] = [copy for copy in (everything.pins if section == "pin" else everything.histories) if copy != path]
        held = [line.rpartition(" [")[0] for line in before[section]]
        assert [line for line in told[section] if not line.startswith("- unreadable: ")] == [f"{line} [{other}]" for line in held]
        assert len(told[section]) == len(held) + 1
    assert not [line for lines in told.values() for line in lines if "n/a" in line]
    assert {name: lines for name, lines in told.items() if name not in reading} == {
        name: lines for name, lines in before.items() if name not in reading
    }


def test_a_segment_record_of_a_newer_schema_reads_unreadable(everything):
    """The pin library takes a record of any schema as the current segment's, so each section that reads it says why
    it lists nothing of it."""
    _damage(everything.record(), "of-a-newer-schema")
    everything.record(THIRD).parent.mkdir()
    told = _sections(everything)
    newer = _line(f"unreadable: {_NEWER}", everything.record())
    assert told["segment"] == [_line("unreadable: it is absent", everything.record(THIRD)), newer]
    assert told["recorded-paths"] == [newer]
    assert told["breaks-and-re-arms"][0] == newer
    assert [re.search(r"reason: (\S+);", line)[1] for line in told["breaks-and-re-arms"][1:]] == ["pin-break", "hooks-rearmed"]


# ---------------------------------------------------------------------------
# The pin, and the segment
# ---------------------------------------------------------------------------


def test_the_pin(everything):
    pin = json.loads(everything.pins[0].read_bytes())
    held = f"ucg_version: 9.0.0; pin_digest: {digest(4)}; segment: {SECOND}; written_at: {pin['written_at']}"
    assert _section(everything, "pin") == [_line(held, *everything.pins)]


def test_two_pin_copies_that_differ_are_both_listed(everything):
    first = json.loads(everything.pins[0].read_bytes())
    everything.pins[1].write_text(json.dumps({**first, "pin_digest": digest(70)}), encoding="utf-8")
    items = [
        _line(f"ucg_version: 9.0.0; pin_digest: {held}; segment: {SECOND}; written_at: {first['written_at']}", path)
        for held, path in ((digest(4), everything.pins[0]), (digest(70), everything.pins[1]))
    ]
    assert _section(everything, "pin") == [*items, _line("the two pin copies do not hold the same bytes", *everything.pins)]


@pytest.mark.parametrize(
    "version", ["", "sample", "9.0", "V9.0.0", " 9.0.0", "9.0.0\n", "9.0.0-", "\u0669.0.0", None, 9, ["9.0.0"]], ids=lambda version: f"version-{version!r}"
)
def test_a_pin_whose_version_is_no_release_calls_no_line_unshipped(version, everything):
    """Nothing can be called later than it: each line is read from its source, and the pin's says so."""
    before = _sections(everything)
    for path in everything.pins:
        path.write_text(json.dumps({**json.loads(path.read_bytes()), "ucg_version": version}), encoding="utf-8")
    told = _sections(everything)
    shown = json.dumps(version, ensure_ascii=False)
    if version == "sample":
        shown = version
    elif isinstance(version, str) and re.fullmatch(r"[A-Za-z0-9.-]+", version) and version != "9.0":
        shown = version
    assert told["pin"][0] == _line(f"unreadable: its ucg_version, {shown}, is no release", everything.pins[0])
    assert told["pin"][1].startswith(f"- ucg_version: {shown}; pin_digest: {digest(4)}; ")
    assert len(told["pin"]) == 2
    assert {name: lines for name, lines in told.items() if name != "pin"} == {name: lines for name, lines in before.items() if name != "pin"}


def test_a_pin_no_reader_takes_reads_unreadable(everything):
    pin = json.loads(everything.pins[0].read_bytes())
    del pin["manifest"]
    for path in everything.pins:
        path.write_text(json.dumps(pin), encoding="utf-8")
    assert _section(everything, "pin")[0] == _line(
        "unreadable: it holds no pin UCG reads, which names the common dir it serves, a state root and a manifest", everything.pins[0]
    )


def test_a_pin_that_serves_another_repository_folder_says_so(everything, tmp_path):
    moved = tmp_path / "moved-repository"
    os.rename(everything.repo, moved)
    common = os.path.realpath(moved / ".git")
    summary = _lib("segment_summary").of_repository(common)
    told = _lib("segment_summary").rendered_lines(summary["lines"])
    copy = Path(common) / "ucg" / "pin.json"
    served = json.dumps(everything.common)
    assert _line(f"it serves another git common dir, {served}: this repository folder was moved or copied", copy) in told
    # The state root of the folder as it is named now holds no record.
    segments = _lib("ucg_records").record_path("segment-record", common, segment_id=SECOND, name="segment")
    assert _line("unreadable: it is absent", segments) in told


def test_a_launch_entry_that_holds_nothing_is_shown_as_it_stands(records):
    records.launch(FIRST, 1, reason="first-launch")
    *earlier, _launch = records.record().read_bytes().splitlines(keepends=True)
    records.record().write_bytes(b"".join(earlier))
    records.append(records.record(), {"entry": "launch"})
    assert _section(records, "segment") == [
        _line(f"segment: {FIRST}; reason: none recorded; launched_at: none recorded", records.record()),
        _line(f"unreadable: {_NO_LIST}, {_NOT_KNOWN.format(FIRST)}", records.record()),
        _line(_NO_NEW_KEY.format(FIRST), records.tip()),
    ]


@pytest.mark.parametrize("stops", ["pin", "launch"])
def test_a_launch_stopped_part_way_says_so(stops, everything):
    everything.launch(THIRD, 10, stops=stops)
    record = everything.record(THIRD)
    assert _section(everything, "segment") == [
        _line(f"the launch of {THIRD} did not complete: its record holds no launch entry", record)
    ]


def test_a_later_segment_whose_record_does_not_read_is_named(everything):
    """The current segment is the latest whose record reads: a later folder that holds none is named, and so is the
    segment the pin names where its folder is gone."""
    everything.record(THIRD).parent.mkdir()
    shutil.rmtree(everything.record(SECOND).parent)
    assert _section(everything, "segment") == [
        _line("unreadable: it is absent", everything.record(THIRD)),
        _line("unreadable: it is absent", everything.record(SECOND)),
        _line(f"segment: {FIRST}; reason: first-launch; launched_at: {at(2)}", everything.record(FIRST)),
        *_saved_after(everything, FIRST, _NO_CHANGE.format(FIRST))[1:],
    ]


def test_what_a_later_segment_recorded_is_left_out(everything):
    """The entries of a segment after the current one, whose own record does not read, are no entries of it."""
    _damage(everything.record(SECOND), "damaged")
    told = _sections(everything)
    assert [re.match(r"- class: (\S+); reason: (\S+); ", line).groups() for line in told["pin-history"]] == [("launch", "first-launch")]
    sources = (everything.record(FIRST), *everything.histories)
    assert told["breaks-and-re-arms"] == [_line(f"none: no pin break and no re-arm of {FIRST}", *sources)]
    assert told["remediation-commits"] == [_line(f"none: no remediation commit of {FIRST}", everything.tip(FIRST))]
    nothing = f"none: no launch before the one of {FIRST} completed, so there is nothing to compare with"
    assert told["recorded-paths"] == [_line(nothing, everything.segments, *everything.histories)]


def test_no_segment_record_that_reads(everything):
    """Each section that rests on the segment says why it lists nothing, with the folder it looked in, and the step log
    is listed whole."""
    for segment in (FIRST, SECOND):
        everything.record(segment).unlink()
    told = _sections(everything)
    gone = _line("unreadable: no segment record under it reads", everything.segments)
    for name in ("pin-history", "breaks-and-re-arms", "recorded-paths", "remediation-commits"):
        assert told[name] == [gone], name
    assert told["segment"] == [
        _line("unreadable: it is absent", everything.record(SECOND)),
        _line("unreadable: it is absent", everything.record(FIRST)),
        gone,
    ]
    assert told["step-log"][0] == _line(
        "unreadable: no segment record under it reads, so where the last pin stands is not known and every entry of the step log is listed",
        everything.segments,
    )
    assert [line.partition('answer: "')[2].partition("\\n")[0] for line in told["step-log"][1:]] == [
        "Before the first launch.",
        "Before the second launch.",
        "After the re-arm.",
    ]


# ---------------------------------------------------------------------------
# The approvals saved since the segment's launch
# ---------------------------------------------------------------------------

_NO_CHANGE = "none: no entry was added to or removed from permissions.allow since the launch of {}, UCG's own allow rules aside"
_NOT_KNOWN = "so what was added to or removed from permissions.allow since the launch of {} is not known"
# The line of the program-valued git keys where none is new.
_NO_NEW_KEY = "none: no program-valued git key is new at a story start the tip record of {} holds"


def _saved_after(records, segment: str, *lines: str, settings: Path | None = None, keys: tuple = (_NO_NEW_KEY,)) -> list[str]:
    """The whole section `segment` where the current one is `segment`: its launch, then a line for each of `lines`, read
    from its record and the local settings file `settings`, the repository's own when None, then one for each of `keys`,
    which name it, read from its tip record."""
    entries = [json.loads(line) for line in records.record(segment).read_text(encoding="utf-8").splitlines()]
    [launch] = [entry for entry in entries if entry["entry"] == "launch"]
    launched = f"segment: {segment}; reason: {launch['reason']}; launched_at: {launch['launched_at']}"
    sources = (records.record(segment), settings or records.settings())
    return [_line(launched, records.record(segment)), *(_line(line, *sources) for line in lines), *(_line(line.format(segment), records.tip(segment)) for line in keys)]


def _added(rule: str) -> str:
    return f"added to permissions.allow since the launch: {json.dumps(rule, ensure_ascii=False)}"


def _removed(rule: str) -> str:
    return f"removed from permissions.allow since the launch: {json.dumps(rule, ensure_ascii=False)}"


_OLD, _KEPT, _NEW, _NEWER_STILL = "Bash(sample-old:*)", "Bash(sample-kept:*)", summary_records.SAVED, "Bash(sample-a-newer:*)"
# Each case: the list at the segment's launch, the list now, and the lines.
_APPROVALS = {
    "one-added": ([_KEPT], [_KEPT, _NEW], [_added(_NEW)]),
    "one-removed": ([_OLD, _KEPT], [_KEPT], [_removed(_OLD)]),
    "one-added-and-one-removed": ([_OLD, _KEPT], [_KEPT, _NEW], [_added(_NEW), _removed(_OLD)]),
    "several-of-each-in-the-order-of-their-own-list": (
        [_OLD, _KEPT],
        [_NEW, _NEWER_STILL],
        [_added(_NEW), _added(_NEWER_STILL), _removed(_OLD), _removed(_KEPT)],
    ),
    "every-one-removed": ([_OLD, _KEPT], [], [_removed(_OLD), _removed(_KEPT)]),
    "nothing-changed": ([_OLD, _KEPT], [_OLD, _KEPT], [_NO_CHANGE.format(SECOND)]),
    "the-same-entries-in-another-order-and-number": ([_OLD, _KEPT], [_KEPT, _OLD, _KEPT], [_NO_CHANGE.format(SECOND)]),
}


@pytest.mark.parametrize("case", list(_APPROVALS))
def test_lists_saved_approvals(case, records):
    launched, now, lines = _APPROVALS[case]
    # The segment before held another list, which the current one is not told against.
    records.approve("Bash(sample-earlier:*)")
    records.launch(FIRST, 1, reason="first-launch")
    records.approve(*launched)
    records.launch(SECOND, 2)
    records.pin_break(3)
    records.rearm(4)
    before = _sections(records)
    records.approve(*now)
    told = _sections(records)
    assert told["segment"] == _saved_after(records, SECOND, *lines)
    states = [line["state"] for line in _summary(records)["lines"] if line["line"] == "segment"]
    assert states == ["read", *(["none"] if lines[0].startswith("none") else ["read"] * len(lines)), "none"]
    # No other section reads the settings file, and none is added for it.
    assert {**told, "segment": []} == {**before, "segment": []} and tuple(told) == _LINES


# The start path a launch here records, the one a re-arm does, and the allow rule UCG's arming writes for each.
_START, _LATER_START = "/opt/sample-tools/bin/python3.11", "/opt/sample later/python3.12"
_KERNEL_RULE, _LATER_KERNEL_RULE = "Bash(/opt/sample-tools/bin/python3.11 -I -S -B:*)", "Bash('/opt/sample later/python3.12' -I -S -B:*)"
_TWO, _ONE, _THREE = "Bash(sample-two --all:*)", "Bash(sample-one:*)", "Bash(sample-three:*)"
# What a person approves beside them: a command of their own; a rule in the form of UCG's for an entry no record holds, and
# for one a record holds in a value that is no list of texts; one that differs from a rule of UCG's by a blank, and one by
# letter case; and one of the kernel start form for an interpreter no launch recorded.
_PERSONS = [
    summary_records.SAVED,
    "Bash(sample-of-no-entry:*)",
    "Bash(sample-listed:*)",
    "Bash(sample-one :*)",
    "Bash(Sample-One:*)",
    "Bash('/sample/operator python/python3' -I -S -B:*)",
]


def _given(records, segment: str, entries: object) -> None:
    """The run values the record of `segment` holds from here on."""
    records.append(records.record(segment), {"entry": "workflow-values", "workflow_values": {"allowlist_commands": entries}})


def _a_later_start_path(records) -> list[str]:
    records.rearm(3, start_path=_LATER_START, real_path=_LATER_START)
    return [_TWO, _ONE, _LATER_KERNEL_RULE]


def _a_new_entry_at_a_pin_break(records) -> list[str]:
    records.pin_break(3)
    _given(records, SECOND, ["sample-three", "sample-one"])
    return [_TWO, _ONE, _THREE, _KERNEL_RULE]


def _back_after_a_pin_break(records) -> list[str]:
    records.pin_break(3)
    return [_KERNEL_RULE, _TWO, _ONE]


# Each change of UCG's own rules since the launch of the current segment, whose files held _TWO, _ONE and _KERNEL_RULE: what
# the records hold of it, and the rules of UCG's that are in the files after it.
_OWN_RULES = {
    "a-new-start-path-after-a-re-arm": _a_later_start_path,
    "the-kernel-rule-taken-out": lambda _records: [_TWO, _ONE],
    "an-entrys-rule-taken-out": lambda _records: [_TWO, _KERNEL_RULE],
    "every-entrys-rule-taken-out-and-back-after-a-pin-break": _back_after_a_pin_break,
    "a-new-entry-at-a-pin-break": _a_new_entry_at_a_pin_break,
    "the-rule-of-an-entry-an-earlier-segment-alone-holds-taken-out": lambda _records: [_ONE, _KERNEL_RULE],
}


def _a_linked_worktree(records) -> Path:
    """A linked worktree of the repository, as git leaves one."""
    worktree, gitdir = records.repo.parent / "sample-worktree", records.repo / ".git" / "worktrees" / "sample-worktree"
    worktree.mkdir()
    gitdir.mkdir(parents=True)
    (gitdir / "HEAD").write_text("ref: refs/heads/sample\n", encoding="utf-8")
    (gitdir / "commondir").write_text("../..\n", encoding="utf-8")
    (worktree / ".git").write_text(f"gitdir: {gitdir}\n", encoding="utf-8")
    return worktree


@pytest.mark.parametrize("place", ["the-main-checkouts-file", "the-worktrees-own-file", "both-files"])
@pytest.mark.parametrize("change", list(_OWN_RULES))
def test_ucgs_own_rules_left_out(change, place, records):
    """A line for each rule a person approved or took out, and none for a rule UCG's arming wrote."""
    records.launch(FIRST, 1, reason="first-launch", start_path=_START, real_path=_START)
    # What this launch was given is no list of texts, so UCG wrote no rule for the text it holds.
    _given(records, FIRST, ["sample-listed", 61])
    earlier = change == "the-rule-of-an-entry-an-earlier-segment-alone-holds-taken-out"
    if earlier:
        _given(records, FIRST, ["sample-two --all", "sample-one"])
    records.launch(SECOND, 2)
    _given(records, SECOND, ["sample-one"] if earlier else ["sample-two --all", "sample-one"])
    checkouts = {None: _KEPT} if place == "the-main-checkouts-file" else {None: _KEPT, _a_linked_worktree(records): _OLD}
    # The files that hold UCG's rules, by the checkout they lie in, and what the launch found in every file, the main
    # checkout's first.
    armed = list(checkouts)[1:] if place == "the-worktrees-own-file" else list(checkouts)
    launched = [_KEPT, *([_TWO, _ONE, _KERNEL_RULE] if None in armed else []), *([_OLD] if len(checkouts) > 1 else []), _TWO, _ONE, _KERNEL_RULE]
    _the_launch_entry_holds(list(dict.fromkeys(launched)))(records)
    own = _OWN_RULES[change](records)
    # The checkout the record names last as the one UCG's hooks were armed in.
    records.append(records.record(), {"entry": "sample-arming", "armed_checkout": os.path.realpath(list(checkouts)[-1] or records.repo)})

    def held(persons: dict) -> list[Path]:
        """Each file with the rules UCG has there now between a person's own rule, where it still stands, and `persons`."""
        kept = {checkout: [] if checkout in armed and persons else [rule] for checkout, rule in checkouts.items()}
        rules = {checkout: [*kept[checkout], *(own if checkout in armed else []), *persons.get(checkout, [])] for checkout in checkouts}
        return [records.approve(*rules[checkout], checkout=checkout) for checkout in checkouts]

    launch, no_key = _saved_after(records, SECOND)
    files = held({})
    # Where nothing but UCG's own rules changed, no entry is listed, and the line says that they are left out.
    assert _section(records, "segment") == [launch, _line(_NO_CHANGE.format(SECOND), records.record(), *files), no_key]
    persons = {checkout: _PERSONS[number :: len(armed)] for number, checkout in enumerate(armed)}
    held(persons)
    lines = [_added(rule) for rules in persons.values() for rule in rules] + [_removed(rule) for checkout, rule in checkouts.items() if checkout in armed]
    assert len(lines) == len(_PERSONS) + len(armed)
    assert _section(records, "segment") == [launch, *(_line(line, records.record(), *files) for line in lines), no_key]


@pytest.mark.parametrize("arming", ["rearm", "pin-break"])
def test_saved_approvals_of_the_checkout_armed_last(arming, records, tmp_path, monkeypatch):
    """The list is the one of the checkout the segment's record names last: not of the one it was launched in, nor of the
    working folder."""
    records.launch(FIRST, 1, reason="first-launch")
    last, here = tmp_path / "sample-last-checkout", tmp_path / "sample-working-folder"
    records.approve(_OLD)
    settings = records.approve(summary_records.APPROVED, _NEW, checkout=last)
    records.approve(_NEWER_STILL, checkout=here)
    monkeypatch.chdir(here)
    records.append(records.record(), {"entry": arming, "armed_checkout": os.path.realpath(last)})
    # An entry that names no checkout, or no text for one, is none the hooks were armed in.
    records.append(records.record(), {"entry": "sample-entry"}, {"entry": "sample-entry", "armed_checkout": 61})
    assert _section(records, "segment") == _saved_after(records, FIRST, _added(_NEW), settings=settings)


def _no_checkout(records) -> Path:
    entries = [json.loads(line) for line in records.record().read_text(encoding="utf-8").splitlines()]
    kept = [{key: value for key, value in entry.items() if key != "armed_checkout"} for entry in entries]
    records.record().write_text("".join(json.dumps(entry) + "\n" for entry in kept), encoding="utf-8")
    return records.record()


def _a_checkout_that_is_gone(records) -> Path:
    gone = records.repo.parent / "sample-gone"
    records.append(records.record(), {"entry": "sample-arming", "armed_checkout": str(gone)})
    return gone


def _a_file_where_the_checkout_was(records) -> Path:
    path = _a_checkout_that_is_gone(records)
    path.write_text("sample\n", encoding="utf-8")
    return path


def _the_launch_entry_holds(value: object):
    def changed(records) -> Path:
        entries = [json.loads(line) for line in records.record().read_text(encoding="utf-8").splitlines()]
        [launch] = [entry for entry in entries if entry["entry"] == "launch"]
        launch.update(permissions_allow=value)
        records.record().write_text("".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8")
        return records.record()

    return changed


def _the_file_is(how: str):
    def changed(records) -> Path:
        _damage(records.settings(), how)
        return records.settings()

    return changed


def _the_file_holds(content: object):
    def changed(records) -> Path:
        data = content if isinstance(content, bytes) else json.dumps(content).encode("utf-8")
        records.settings().write_bytes(data)
        return records.settings()

    return changed


_NO_LIST = "its launch entry holds no list of texts under permissions_allow"
# Each state in which what changed cannot be told: the change, which returns the file or the folder at fault, and the
# words for it.
_NO_TELLING = {
    "a-record-that-names-no-checkout": (_no_checkout, "it names no checkout the hooks were armed in"),
    "a-checkout-that-is-gone": (_a_checkout_that_is_gone, "the checkout the hooks were armed in last is no folder any more"),
    "a-file-where-the-checkout-was": (_a_file_where_the_checkout_was, "the checkout the hooks were armed in last is no folder any more"),
    "no-settings-file": (_the_file_is("absent"), "it is absent"),
    "a-pipe-in-its-place": (_the_file_is("pipe"), "it is no regular file"),
    "a-folder-in-its-place": (_the_file_is("folder"), "it is no regular file"),
    "a-device-in-its-place": (_the_file_is("device"), "it is no regular file"),
    "a-settings-file-of-no-json": (_the_file_is("damaged"), "it holds no JSON UCG reads"),
    "a-settings-file-of-no-text": (_the_file_holds(b"\xff"), "it is no UTF-8 text"),
    "a-settings-file-nested-too-deep": (_the_file_holds(b"[" * 200_000 + b"]" * 200_000), "its JSON is nested too deep to read"),
    "a-settings-file-of-no-object": (_the_file_holds([]), "it holds no JSON object"),
    "permissions-that-is-no-object": (_the_file_holds({"permissions": []}), "its permissions is no JSON object"),
    "an-allow-that-is-no-list": (_the_file_holds({"permissions": {"allow": {}}}), "its permissions.allow is no list"),
    "an-entry-that-is-no-text": (_the_file_holds({"permissions": {"allow": [_OLD, None]}}), "its permissions.allow holds an entry that is no text"),
    "a-launch-entry-whose-list-is-no-list": (_the_launch_entry_holds("sample"), _NO_LIST),
    "a-launch-entry-that-holds-no-text": (_the_launch_entry_holds([_OLD, 61]), _NO_LIST),
}


@pytest.mark.parametrize("case", list(_NO_TELLING))
def test_saved_approvals_that_cannot_be_told(case, records):
    """One line that says why, never one that says nothing changed or that lists every entry as removed."""
    records.launch(FIRST, 1, reason="first-launch")
    records.approve(_NEW)
    change, words = _NO_TELLING[case]
    fault = change(records)
    launched, no_key = _saved_after(records, FIRST)
    with summary_records.within(30):
        told, states = _section(records, "segment"), [line["state"] for line in _summary(records)["lines"] if line["line"] == "segment"]
    assert told == [launched, _line(f"unreadable: {words}, {_NOT_KNOWN.format(FIRST)}", fault), no_key]
    assert states == ["read", "unreadable", "none"]


# ---------------------------------------------------------------------------
# The program-valued git keys new at a story start
# ---------------------------------------------------------------------------

_KEYS_NOT_KNOWN = "so which program-valued git keys are new at a story start of {} is not known"
_BEFORE_NOT_KNOWN = "so whether a story start of it comes before the first one of {}, and with which program-valued git keys, is not known"
_STORY, _LATER_STORY = "61-1-sample-story", "61-2-sample-later"
_PAGER, _DRIVER, _ALIAS = "core.pager", "diff.Sample Driver.textconv", "alias.sample"
_A_LINK = "it links to nothing"


def _new_key(key: str, second: int, story: str = _STORY) -> str:
    return f"program-valued git key new at the story start of {story} at {at(second)}: {json.dumps(key, ensure_ascii=False)}"


def _found_first(keys: list[str], second: int, story: str = _STORY) -> str:
    held = json.dumps(keys, ensure_ascii=False)
    return f"program-valued git keys at the story start of {story} at {at(second)}, with none before it on record to tell which are new: {held}"


def _wrote_anew(segment: str, second: int) -> str:
    return f"a tip ruling wrote the tip record of {segment} anew at {at(second)}: which program-valued git keys the story starts before it found is not known"


def _starts(records, *found, second: int = 10, story: str = _STORY) -> None:
    """A story start for each of `found`, the keys it records, in order, a second apart."""
    for later, keys in enumerate(found):
        records.story_start(second + later, keys, story=story)


def _new_at_the_second_start(records) -> list[tuple]:
    records.launch(FIRST, 1, reason="first-launch")
    _starts(records, [], [_PAGER])
    return [(_new_key(_PAGER, 11), records.tip())]


def _several_over_several_starts(records) -> list[tuple]:
    records.launch(FIRST, 1, reason="first-launch")
    _starts(records, [], [_ALIAS, _DRIVER])
    _starts(records, [_ALIAS, _PAGER, _DRIVER], second=20, story=_LATER_STORY)
    held = [(_ALIAS, 11, _STORY), (_DRIVER, 11, _STORY), (_PAGER, 20, _LATER_STORY)]
    return [(_new_key(key, second, story), records.tip()) for key, second, story in held]


def _removed_and_added_again(records) -> list[tuple]:
    records.launch(FIRST, 1, reason="first-launch")
    _starts(records, [], [_PAGER], [], [_PAGER], [_PAGER])
    return [(_new_key(_PAGER, second), records.tip()) for second in (11, 13)]


def _keys_the_first_start_on_record_found(records) -> list[tuple]:
    records.launch(FIRST, 1, reason="first-launch")
    _starts(records, [_ALIAS, _PAGER], [_ALIAS, _PAGER])
    return [(_found_first([_ALIAS, _PAGER], 10), records.tip())]


def _no_start(records) -> list[tuple]:
    records.launch(FIRST, 1, reason="first-launch")
    return [(_NO_NEW_KEY.format(FIRST), records.tip())]


def _no_key_at_any_start(records) -> list[tuple]:
    records.launch(FIRST, 1, reason="first-launch")
    _starts(records, [], [])
    return [(_NO_NEW_KEY.format(FIRST), records.tip())]


def _new_since_the_latest_start_of_the_segment_before(records) -> list[tuple]:
    records.launch(FIRST, 1, reason="first-launch")
    _starts(records, [_ALIAS, _DRIVER], [_ALIAS])
    records.launch(SECOND, 20)
    _starts(records, [_ALIAS, _DRIVER, _PAGER], [_ALIAS], second=21)
    return [(_new_key(key, 21), records.tip(), records.tip(FIRST)) for key in (_DRIVER, _PAGER)]


def _the_keys_the_segment_before_ended_with(records) -> list[tuple]:
    records.launch(FIRST, 1, reason="first-launch")
    _starts(records, [_ALIAS, _DRIVER])
    records.launch(SECOND, 20)
    _starts(records, [_DRIVER], [_DRIVER], second=21)
    return [(_NO_NEW_KEY.format(SECOND), records.tip(), records.tip(FIRST))]


def _the_nearer_of_two_segments(records) -> list[tuple]:
    records.launch(FIRST, 1, reason="first-launch")
    _starts(records, [_ALIAS, _PAGER])
    records.launch(SECOND, 20)
    _starts(records, [_ALIAS], second=21)
    records.launch(THIRD, 30)
    _starts(records, [_ALIAS, _PAGER], second=31)
    return [(_new_key(_PAGER, 31), records.tip(), records.tip(SECOND))]


def _past_a_segment_with_no_start(records) -> list[tuple]:
    records.launch(FIRST, 1, reason="first-launch")
    _starts(records, [_ALIAS])
    records.launch(SECOND, 20)
    records.launch(THIRD, 30)
    _starts(records, [_ALIAS, _PAGER], second=31)
    return [(_new_key(_PAGER, 31), records.tip(), records.tip(FIRST))]


def _past_a_segment_whose_launch_stopped(records) -> list[tuple]:
    records.launch(FIRST, 1, reason="first-launch")
    _starts(records, [_ALIAS])
    records.launch(SECOND, 20, stops="pin")
    assert not records.tip(SECOND).exists()
    records.launch(THIRD, 30)
    _starts(records, [_ALIAS, _PAGER], second=31)
    return [(_new_key(_PAGER, 31), records.tip(), records.tip(FIRST))]


def _of_a_segment_only_the_pin_history_names(records) -> list[tuple]:
    records.launch(FIRST, 1, reason="first-launch")
    _starts(records, [_ALIAS])
    records.launch(SECOND, 20)
    _starts(records, [_ALIAS, _PAGER], second=21)
    shutil.rmtree(records.record(FIRST).parent)
    return [(_new_key(_PAGER, 21), records.tip(), records.tip(FIRST))]


def _a_launch_that_may_have_opened_a_record(stops: str, lose):
    """The record of the segment between two others holds no `launch` entry, what `lose` takes out of it, and its tip record
    is gone: whether a launch that `stops` there opened one is not known, so the line says that it is gone."""

    def changed(records) -> list[tuple]:
        records.launch(FIRST, 1, reason="first-launch")
        _starts(records, [_ALIAS])
        records.launch(SECOND, 20, stops=stops)
        lose(records.record(SECOND))
        records.tip(SECOND).unlink(missing_ok=True)
        records.launch(THIRD, 30)
        _starts(records, [_ALIAS, _PAGER], second=31)
        lost = f"unreadable: it is gone, {_BEFORE_NOT_KNOWN.format(THIRD)}"
        return [(lost, records.tip(SECOND)), (_new_key(_PAGER, 31), records.tip(), records.tip(FIRST))]

    return changed


def _of_a_launch_that_stopped_past_its_tip_record(records) -> list[tuple]:
    records.launch(FIRST, 1, reason="first-launch")
    _starts(records, [_ALIAS])
    records.launch(SECOND, 20, stops="pin")
    records.append(records.tip(SECOND), records.opening(20))
    _starts(records, [_ALIAS, _DRIVER], second=21)
    records.launch(THIRD, 30)
    _starts(records, [_ALIAS, _DRIVER, _PAGER], second=31)
    return [(_new_key(_PAGER, 31), records.tip(), records.tip(SECOND))]


def _gone_with_the_pin_history(damaged: bool):
    """The tip record of a launch that completed is gone, and no pin-history copy names its segment: its own record says that
    it completed, or does not read, and then whether it did is not known."""

    def changed(records) -> list[tuple]:
        lines = _an_earlier_record_is(_damaged_as("absent"), "it is gone")(records)
        for path in records.histories:
            path.unlink()
        if damaged:
            _damage(records.record(SECOND), "damaged")
        return lines

    return changed


def _the_launch_entry(record: Path) -> None:
    lines = record.read_bytes().splitlines(keepends=True)
    assert json.loads(lines[-1])["entry"] == "launch"
    record.write_bytes(b"".join(lines[:-1]))


def _every_entry(record: Path) -> None:
    assert record.read_bytes()
    record.write_bytes(b"")
    record.with_name("plan-rows-launch.jsonl").write_bytes(b"")


def _an_earlier_record_is(damage, why: str):
    """The record of the segment before the current one `damage`d: a line that names it, `why` and what is not known for it;
    and the starts are told against the segment before that."""

    def changed(records) -> list[tuple]:
        records.launch(FIRST, 1, reason="first-launch")
        _starts(records, [_ALIAS])
        records.launch(SECOND, 20)
        _starts(records, [_ALIAS, _PAGER], second=21)
        records.launch(THIRD, 30)
        _starts(records, [_ALIAS, _PAGER], second=31)
        damage(records.tip(SECOND))
        lost = f"unreadable: {why}, {_BEFORE_NOT_KNOWN.format(THIRD)}"
        return [(lost, records.tip(SECOND)), (_new_key(_PAGER, 31), records.tip(), records.tip(FIRST))]

    return changed


def _an_earlier_record_gone_and_nothing_new(records) -> list[tuple]:
    records.launch(FIRST, 1, reason="first-launch")
    _starts(records, [_ALIAS])
    records.launch(SECOND, 20)
    records.launch(THIRD, 30)
    _starts(records, [_ALIAS], [_ALIAS], second=31)
    records.tip(SECOND).unlink()
    # No line says that nothing is new: what the record that is gone held is not known.
    return [(f"unreadable: it is gone, {_BEFORE_NOT_KNOWN.format(THIRD)}", records.tip(SECOND))]


def _no_earlier_record_that_reads(records) -> list[tuple]:
    records.launch(FIRST, 1, reason="first-launch")
    _starts(records, [_ALIAS])
    records.launch(SECOND, 20)
    _starts(records, [_ALIAS], second=21)
    records.tip(FIRST).unlink()
    return [
        (f"unreadable: it is gone, {_BEFORE_NOT_KNOWN.format(SECOND)}", records.tip(FIRST)),
        (_found_first([_ALIAS], 21), records.tip()),
    ]


def _an_earlier_record_no_start_is_told_against(records) -> list[tuple]:
    """No start of the segment holds a list, so no record of an earlier one is read."""
    records.launch(FIRST, 1, reason="first-launch")
    records.launch(SECOND, 20)
    records.tip(FIRST).unlink()
    return [(_NO_NEW_KEY.format(SECOND), records.tip())]


def _a_start_that_could_not_read_the_configuration(records) -> list[tuple]:
    records.launch(FIRST, 1, reason="first-launch")
    _starts(records, [_ALIAS], None)
    records.launch(SECOND, 20)
    _starts(records, None, [_ALIAS, _PAGER], None, [_ALIAS, _DRIVER, _PAGER], second=21)
    not_read = "the story start of {} at {} could not read the git configuration of the repository, so which program-valued keys are new at it is not known"
    return [
        (not_read.format(_STORY, at(21)), records.tip()),
        (_new_key(_PAGER, 22), records.tip(), records.tip(FIRST)),
        (not_read.format(_STORY, at(23)), records.tip()),
        (_new_key(_DRIVER, 24), records.tip()),
    ]


def _entries_that_hold_no_list(records) -> list[tuple]:
    records.launch(FIRST, 1, reason="first-launch")
    _starts(records, [_ALIAS], "sample", [_ALIAS, 61], {_PAGER: 1})
    records.append(records.tip(), {"entry": "story-start"})
    _starts(records, [_ALIAS, _PAGER], second=20)
    no_list = "the entry of the story start of {} at {} holds no list of program-valued git keys, so which are new at it is not known"
    held = [(_STORY, at(11)), (_STORY, at(12)), (_STORY, at(13)), ("none recorded", "none recorded")]
    first = (_found_first([_ALIAS], 10), records.tip())
    return [first, *((no_list.format(*one), records.tip()) for one in held), (_new_key(_PAGER, 20), records.tip())]


def _a_key_of_any_characters(records) -> list[tuple]:
    records.launch(FIRST, 1, reason="first-launch")
    _starts(records, [], ["filter.x\r- none [/sample]\x1b[2J\u2028\u202e.clean"], story="a story; of: any\nwords")
    shown = '"filter.x\\r- none [/sample]\\u001b[2J\\u2028\\u202e.clean"'
    line = f'program-valued git key new at the story start of "a story; of: any\\nwords" at {at(11)}: {shown}'
    return [(line, records.tip())]


def _lost(damage, why: str):
    """The record of the current segment `damage`d: the one line that names it, and why it tells nothing."""

    def changed(records) -> list[tuple]:
        records.launch(FIRST, 1, reason="first-launch")
        _starts(records, [_ALIAS])
        records.launch(SECOND, 20)
        _starts(records, [_ALIAS], [_ALIAS, _PAGER], second=21)
        damage(records.tip())
        return [(f"unreadable: {why}, {_KEYS_NOT_KNOWN.format(SECOND)}", records.tip())]

    return changed


def _no_opening_entry(path: Path) -> None:
    path.write_bytes(b"".join(path.read_bytes().splitlines(keepends=True)[1:]))


def _anew(records) -> dict:
    """The record of the current segment as a tip ruling writes it anew: the step's entry, which names it."""
    records.launch(FIRST, 1, reason="first-launch")
    _starts(records, [_ALIAS])
    records.launch(SECOND, 20)
    _starts(records, [_ALIAS, _DRIVER], second=21)
    return records.tip_ruling(30)


def _a_record_a_ruling_wrote_anew(records) -> list[tuple]:
    _anew(records)
    _starts(records, [_ALIAS, _DRIVER], [_ALIAS, _DRIVER, _PAGER], second=31)
    keys = [(_new_key(_DRIVER, 31), records.tip(), records.tip(FIRST)), (_new_key(_PAGER, 32), records.tip())]
    return [(_wrote_anew(SECOND, 30), records.tip()), *keys]


def _a_record_a_ruling_wrote_anew_and_no_start(records) -> list[tuple]:
    _anew(records)
    return [(_wrote_anew(SECOND, 30), records.tip()), (_NO_NEW_KEY.format(SECOND), records.tip())]


def _a_record_written_anew_that_no_entry_names(records) -> list[tuple]:
    _anew(records)
    records.log.write_bytes(b"")
    why = "a tip ruling wrote it anew, and no entry of the step log names it, as after a call that was stopped"
    return [(f"unreadable: {why}, {_KEYS_NOT_KNOWN.format(SECOND)}", records.tip())]


def _a_record_written_anew_and_no_step_log_that_reads(records) -> list[tuple]:
    _anew(records)
    _damage(records.log, "pipe")
    why = "it is no regular file, so whether the tip ruling that wrote the tip record anew counts is not known"
    return [(f"unreadable: {why}, {_KEYS_NOT_KNOWN.format(SECOND)}", records.log, records.tip())]


def _damaged_as(how: str):
    return lambda path: _damage(path, how)


# Each case: what writes the records, and returns the lines after the ones of the approvals, each with its sources.
_KEY_LINES = {
    "one-new-at-the-second-start": _new_at_the_second_start,
    "several-over-several-starts-in-their-order": _several_over_several_starts,
    "one-removed-and-added-again": _removed_and_added_again,
    "the-first-start-on-record": _keys_the_first_start_on_record_found,
    "no-start": _no_start,
    "no-key-at-any-start": _no_key_at_any_start,
    "against-the-latest-start-of-the-segment-before": _new_since_the_latest_start_of_the_segment_before,
    "none-new-since-the-segment-before": _the_keys_the_segment_before_ended_with,
    "past-a-segment-whose-launch-stopped": _past_a_segment_whose_launch_stopped,
    "the-nearer-of-two-segments": _the_nearer_of_two_segments,
    "past-a-segment-with-no-start": _past_a_segment_with_no_start,
    "of-a-segment-only-the-pin-history-names": _of_a_segment_only_the_pin_history_names,
    "an-earlier-launch-entry-gone-with-the-tip-record": _a_launch_that_may_have_opened_a_record("", _the_launch_entry),
    "of-a-launch-that-stopped-past-its-tip-record": _of_a_launch_that_stopped_past_its_tip_record,
    "an-earlier-record-gone-with-the-pin-history": _gone_with_the_pin_history(damaged=False),
    "an-earlier-record-gone-with-the-pin-history-and-its-segment-record": _gone_with_the_pin_history(damaged=True),
    "an-earlier-segment-record-emptied": _a_launch_that_may_have_opened_a_record("pin", _every_entry),
    "an-earlier-record-gone": _an_earlier_record_is(_damaged_as("absent"), "it is gone"),
    "an-earlier-record-damaged": _an_earlier_record_is(_damaged_as("damaged"), _NOT_WHOLE),
    "an-earlier-record-that-is-a-pipe": _an_earlier_record_is(_damaged_as("pipe"), "it is no regular file"),
    "an-earlier-record-of-a-newer-release": _an_earlier_record_is(_damaged_as("of-a-newer-schema"), _NEWER),
    "an-earlier-record-gone-and-nothing-new": _an_earlier_record_gone_and_nothing_new,
    "no-earlier-record-that-reads": _no_earlier_record_that_reads,
    "an-earlier-record-gone-and-no-start": _an_earlier_record_no_start_is_told_against,
    "starts-that-could-not-read-the-configuration": _a_start_that_could_not_read_the_configuration,
    "entries-that-hold-no-list": _entries_that_hold_no_list,
    "a-key-of-any-characters": _a_key_of_any_characters,
    "the-record-gone": _lost(_damaged_as("absent"), "it is gone"),
    "the-record-damaged": _lost(_damaged_as("damaged"), _NOT_WHOLE),
    "a-folder-in-its-place": _lost(_damaged_as("folder"), "it is no regular file"),
    "a-pipe-in-its-place": _lost(_damaged_as("pipe"), "it is no regular file"),
    "a-link-to-nothing-in-its-place": _lost(lambda path: (path.unlink(), path.symlink_to("sample-nowhere")), _A_LINK),
    "the-record-empty": _lost(lambda path: path.write_bytes(b""), "it holds no entry"),
    "the-opening-entry-gone": _lost(_no_opening_entry, "it does not open with a `segment-open` entry as a segment launch writes one"),
    "the-record-of-a-newer-release": _lost(_damaged_as("of-a-newer-schema"), _NEWER),
    "a-record-a-ruling-wrote-anew": _a_record_a_ruling_wrote_anew,
    "a-record-a-ruling-wrote-anew-and-no-start": _a_record_a_ruling_wrote_anew_and_no_start,
    "a-record-written-anew-that-no-entry-names": _a_record_written_anew_that_no_entry_names,
    "a-record-written-anew-and-no-step-log-that-reads": _a_record_written_anew_and_no_step_log_that_reads,
}


@pytest.mark.parametrize("case", list(_KEY_LINES))
def test_lists_new_program_keys(case, records):
    """The keys whose value is a program that a story start's entry holds and the one of the start before it does not, a
    line each, after the approvals."""
    lines = _KEY_LINES[case](records)
    # A read that waits on a pipe ends the case here.
    with summary_records.within(30):
        summary = _summary(records)
    told = [line for line in summary["lines"] if line["line"] == "segment"]
    shown = _lib("segment_summary").rendered_lines(told)
    assert shown[2:] == [_line(text, *sources) for text, *sources in lines]
    assert shown[:2] == _saved_after(records, records.segment, _NO_CHANGE.format(records.segment), keys=())
    states = ["unreadable" if text.startswith("unreadable: ") else "none" if text.startswith("none: ") else "read" for text, *_sources in lines]
    assert [line["state"] for line in told] == ["read", "none", *states]
    # No section is added for them, and a record can hold them.
    assert tuple(dict.fromkeys(line["line"] for line in summary["lines"])) == _LINES
    kept = json.loads(summary_records.library().record_io.encode_line({"schema": 1, "summary": summary}))["summary"]
    assert _lib("segment_summary").rendered(kept) == _lib("segment_summary").rendered(summary)


def test_the_keys_of_a_later_segment_are_told_of_no_start(records):
    """The latest segment whose record reads is the current one, and a start of a later segment comes before none of its."""
    records.launch(FIRST, 1, reason="first-launch")
    _starts(records, [_ALIAS], [_ALIAS, _PAGER])
    records.launch(SECOND, 20)
    _starts(records, [_DRIVER], second=21)
    _damage(records.record(SECOND), "damaged")
    told = _section(records, "segment")
    assert told[0].startswith("- unreadable: ") and SECOND in told[0]
    assert told[-2:] == [_line(_found_first([_ALIAS], 10), records.tip(FIRST)), _line(_new_key(_PAGER, 11), records.tip(FIRST))]


def test_lists_the_keys_of_real_story_starts(launch_repository, tmp_path):
    """What the starts of a run recorded, as the script prints it: the key added between two of them, and not the change of a
    key's value, nor a key that names no program."""
    from test_tip_detector import _FIRST, _SECOND, _Moved

    pinned = _Moved(launch_repository, tmp_path, summary_records.installed(launch_repository, "9.0.0"))
    pinned.story_start(story=_FIRST)
    pinned.git("config", "core.pager", "sample-pager")
    pinned.git("config", "sample.name", "sample-value")
    pinned.story_start(story=_SECOND)
    pinned.git("config", "core.pager", "sample-other-pager")
    pinned.story_start(story=_FIRST)
    done = _start(pinned.script.with_name("boundary_summary.py"), cwd=pinned.repo, start=pinned.start, env=pinned.env)
    assert (done.returncode, done.stderr) == (0, "")
    started = [entry["written_at"] for entry in pinned.starts()]
    told = [line for line in done.stdout.splitlines() if "program-valued git key" in line]
    assert told == [_line(f'program-valued git key new at the story start of {_SECOND} at {started[1]}: "core.pager"', pinned.tip_file)]


# ---------------------------------------------------------------------------
# The pin history of the segment
# ---------------------------------------------------------------------------


def _four_entries(records) -> list[str]:
    """The records of a segment whose pin history holds an entry of each class, after an earlier segment's; what each
    prints, without its sources."""
    records.launch(FIRST, 1, reason="first-launch")
    records.launch(SECOND, 2, reason="broken-state-ruling", opt_in=["sample-entry", "another entry"])
    records.pin_break(3, ruling={"ruling": "Take the new file.\n", "ruling_class": "sample-class", "boundary": "61-2-sample-story"})
    records.rearm(4, reason="interpreter-gone")
    told = f"segment: {SECOND}; ucg_version: 9.0.0"
    return [
        f'class: opt-in; reason: broken-state-ruling; written_at: {at(2)}; entries: ["sample-entry", "another entry"]; '
        f'old_copy_hashes: {{"pin-history": "{digest(90)}"}}; segment: {SECOND}',
        f"class: launch; reason: broken-state-ruling; written_at: {at(2)}; pin_digest: {digest(2)}; {told}",
        f'class: ruling; reason: pin-break; written_at: {at(3)}; boundary: "61-2-sample-story"; new_pin_digest: {digest(3)}; '
        f'old_pin_digest: {digest(2)}; ruling: "Take the new file.\\n"; ruling_class: sample-class; {told}',
        f"class: ruling; reason: interpreter-gone; written_at: {at(4)}; new_pin_digest: {digest(4)}; old_pin_digest: {digest(3)}; {told}",
    ]


def test_lists_pin_history(records):
    expected = _four_entries(records)
    # As many entries in each copy as the four and the first launch's, which is another segment's.
    assert [len(path.read_bytes().splitlines()) for path in records.histories] == [5, 5]
    assert _section(records, "pin-history") == [_line(text, *records.histories) for text in expected]


def test_a_first_launch_lists_its_own_entry(records):
    records.launch(FIRST, 1, reason="first-launch")
    held = f"class: launch; reason: first-launch; written_at: {at(1)}; pin_digest: {digest(1)}; segment: {FIRST}; ucg_version: 9.0.0"
    assert _section(records, "pin-history") == [_line(held, *records.histories)]


@pytest.mark.parametrize("lost", [0, 1], ids=["the-common-dir-copy", "the-state-root-copy"])
def test_one_pin_history_copy_lists_the_entries_of_the_segment(lost, records):
    expected = _four_entries(records)
    records.histories[lost].unlink()
    left = records.histories[1 - lost]
    assert _section(records, "pin-history") == [
        _line("unreadable: it is absent", records.histories[lost]),
        *(_line(text, left) for text in expected),
    ]


def test_no_pin_history_copy_that_reads(everything):
    for path in everything.histories:
        path.write_bytes(b"")
        path.unlink()
    assert _section(everything, "pin-history") == [_line("unreadable: it is absent", path) for path in everything.histories]


@pytest.mark.parametrize("emptied", [(0,), (1,), (0, 1)], ids=["the-common-dir-copy", "the-state-root-copy", "both-copies"])
def test_an_entry_the_segment_carries_and_no_copy_holds_reads_unreadable(emptied, records):
    """The launch wrote its entry to both copies before its last entry, which carries the hash: a copy without it lost it."""
    records.launch(FIRST, 1, reason="first-launch")
    carried = summary_records.library().pin_common.line_hash(records.histories[0].read_bytes())
    for index in emptied:
        records.histories[index].write_bytes(b"")
    told = _section(records, "pin-history")
    if len(emptied) == 2:
        assert told == [
            _line(f"unreadable: neither copy holds the entry whose hash is {carried}, which the segment's record carries", *records.histories, records.record())
        ]
    else:
        # One copy a line short agrees with the other, as an append stopped between the two leaves them.
        assert [line.partition(";")[0] for line in told] == ["- class: launch"]
        assert told[0].endswith(f" [{records.histories[1 - emptied[0]]}]")


def test_a_ruling_entry_a_completed_pin_break_carries_and_no_copy_holds_reads_unreadable(records):
    records.launch(FIRST, 1, reason="first-launch")
    records.pin_break(2)
    launch, ruling = records.histories[0].read_bytes().splitlines(keepends=True)
    records.histories[0].unlink()
    records.histories[1].write_bytes(launch)
    carried = summary_records.library().pin_common.line_hash(ruling)
    told = _section(records, "pin-history")
    assert told[0] == _line("unreadable: it is absent", records.histories[0])
    assert told[1].startswith("- class: launch; ")
    lost = f"unreadable: no copy that reads holds the entry whose hash is {carried}, which the segment's record carries"
    assert told[2:] == [_line(lost, records.histories[1], records.record())]


def test_a_pin_break_stopped_before_its_ruling_entry_lost_none(records):
    """Its own entry carries the hash of a line it wrote in neither copy."""
    records.launch(FIRST, 1, reason="first-launch")
    records.pin_break(2, stops="history")
    told = _section(records, "pin-history")
    assert [line.partition(";")[0] for line in told] == ["- class: launch"]


@pytest.mark.parametrize("alone", [0, 1], ids=["in-the-common-dir-copy", "in-the-state-root-copy"])
def test_two_pin_history_copies_that_do_not_agree(alone, records):
    """Each entry once, in the order the copies hold it, with the copies that hold it, and a line that says they differ."""
    records.launch(FIRST, 1, reason="first-launch")
    records.pin_break(2)
    launch, pin_break = records.histories[0].read_bytes().splitlines(keepends=True)
    extra = summary_records.library().record_io.encode_line(
        {"schema": 1, "class": "ruling", "reason": "sample-reason", "segment": FIRST, "written_at": at(50)}
    )
    records.histories[alone].write_bytes(launch + extra + pin_break)
    told = _section(records, "pin-history")
    assert [(re.search(r"reason: ([\w-]+)", line)[1], line.rpartition(" [")[2][:-1]) for line in told[:3]] == [
        ("first-launch", ", ".join(map(str, records.histories))),
        ("sample-reason", str(records.histories[alone])),
        ("pin-break", ", ".join(map(str, records.histories))),
    ]
    assert told[3:] == [_line("the two pin-history copies do not agree", *records.histories)]


def test_an_entry_both_copies_hold_is_listed_once_wherever_it_stands(records):
    records.launch(FIRST, 1, reason="first-launch")
    records.pin_break(2)
    records.rearm(3)
    held = records.histories[1].read_bytes().splitlines(keepends=True)
    records.histories[1].write_bytes(held[0] + held[2] + held[1])
    told = _section(records, "pin-history")
    assert [re.search(r"reason: (\S+);", line)[1] for line in told[:-1]] == ["first-launch", "pin-break", "hooks-rearmed"]
    assert all(line.endswith(f" [{records.histories[0]}, {records.histories[1]}]") for line in told)
    assert told[-1] == _line("the two pin-history copies do not agree", *records.histories)


def test_a_pin_history_one_carried_line_apart_agrees(records):
    """A pin break stopped between its two pin-history writes: the copies agree by the pin library's rule."""
    records.launch(FIRST, 1, reason="first-launch")
    records.pin_break(2, stops="consumed")
    records.histories[1].write_bytes(records.histories[1].read_bytes().splitlines(keepends=True)[0])
    told = _section(records, "pin-history")
    assert [line.rpartition(" [")[2][:-1] for line in told] == [", ".join(map(str, records.histories)), str(records.histories[0])]


def test_a_launch_stopped_before_its_pin_has_no_pin_history(everything):
    everything.launch(THIRD, 10, stops="pin")
    assert _section(everything, "pin-history") == [_line(f"none: no entry of {THIRD}", *everything.histories)]


# ---------------------------------------------------------------------------
# The step log since the last pin
# ---------------------------------------------------------------------------


def _after_a_launch(records) -> list[dict]:
    records.decision(1)
    records.launch(FIRST, 2, reason="first-launch")
    return [records.decision(3), records.decision(4)]


def _after_a_second_launch(records) -> list[dict]:
    _after_a_launch(records)
    records.launch(SECOND, 5)
    return [records.decision(6)]


def _after_a_pin_break(records) -> list[dict]:
    _after_a_launch(records)
    records.pin_break(5)
    return [records.decision(6), records.decision(7)]


def _after_a_re_arm(records) -> list[dict]:
    _after_a_pin_break(records)
    records.rearm(8)
    return [records.decision(9)]


def _after_a_re_arm_that_wrote_no_pin(records) -> list[dict]:
    since = _after_a_launch(records)
    records.rearm(5, pins=False)
    return [*since, records.decision(6)]


def _after_a_pin_break_stopped_part_way(records) -> list[dict]:
    since = _after_a_launch(records)
    records.pin_break(5, stops="consumed")
    return [*since, records.decision(6)]


def _after_a_launch_stopped_part_way(records) -> list[dict]:
    since = _after_a_launch(records)
    records.launch(SECOND, 5, stops="launch")
    return [*since, records.decision(6)]


def _after_a_re_arm_of_a_segment_whose_launch_stopped(records) -> list[dict]:
    _after_a_launch_stopped_part_way(records)
    records.rearm(7)
    return [records.decision(8)]


def _after_a_first_launch_stopped_part_way(records) -> list[dict]:
    first = records.decision(1)
    records.launch(FIRST, 2, reason="first-launch", stops="launch")
    return [first, records.decision(3)]


@pytest.mark.parametrize(
    "after",
    [
        _after_a_launch,
        _after_a_second_launch,
        _after_a_pin_break,
        _after_a_re_arm,
        _after_a_re_arm_that_wrote_no_pin,
        _after_a_pin_break_stopped_part_way,
        _after_a_launch_stopped_part_way,
        _after_a_re_arm_of_a_segment_whose_launch_stopped,
        _after_a_first_launch_stopped_part_way,
    ],
    ids=lambda case: case.__name__.strip("_").replace("_", "-"),
)
def test_lists_step_log(after, records):
    since = after(records)
    expected = [
        _line(f'entry: sample-decision; written_at: {entry["written_at"]}; session_id: sample-session; records: []; answer: "Sample answer.\\n"', records.log)
        for entry in since
    ]
    if after is _after_a_pin_break_stopped_part_way:
        # Its listing stands, and the entry that closes the pin break does not.
        expected[0] = expected[0].replace('\\n"', '\\n"; listed since an earlier pin, for the records of a later one do not all stand', 1)
    assert _section(records, "step-log") == expected


def test_an_entry_of_the_step_log_shows_everything_it_holds(records):
    records.launch(FIRST, 1, reason="first-launch")
    named = [{"record": "tip/rulings.jsonl", "sha256": digest(40)}]
    # Its keys stand in no order, as a person may add them.
    entry = {"sample key": {"b": 2, "a": [True, None]}, "ruling": "Sample ruling.", "answer": "  Keep it, \"as is\".\n", "records": named}
    entry.update({"session_id": "sample-session", "written_at": at(2), "entry": "sample-decision", "schema": 1})
    records.by_hand(records.log, json.dumps(entry))
    records.by_hand(records.log, '{"schema": 1, "entry": "sample-bare-decision"}')
    assert _section(records, "step-log") == [
        _line(
            f"entry: sample-decision; written_at: {at(2)}; session_id: sample-session; "
            f'records: [{{"record": "tip/rulings.jsonl", "sha256": "{digest(40)}"}}]; answer: "  Keep it, \\"as is\\".\\n"; '
            'ruling: "Sample ruling."; "sample key": {"a": [true, null], "b": 2}',
            records.log,
        ),
        _line(
            "entry: sample-bare-decision; written_at: none recorded; session_id: none recorded; records: none recorded; answer: none recorded",
            records.log,
        ),
    ]


def test_no_entry_since_the_last_pin(records):
    records.decision(1)
    records.launch(FIRST, 2, reason="first-launch")
    assert _section(records, "step-log") == [_line("none: no entry since the last pin", records.log, records.listing())]


def test_a_step_log_no_record_says_held_an_entry(records):
    """Before the first decision there is no step log, and an empty one holds none either. A listing that counts no
    entry, or that says where the step log ended in no number, shows none. The line names the places it looked in."""
    records.launch(FIRST, 1, reason="first-launch")
    records.launch(SECOND, 2)
    nothing = [_line("none: no decision has been recorded", records.log, records.pins[0], records.segments, *records.histories)]
    assert _section(records, "step-log") == nothing
    records.append(records.listing(), {"to": True}, {"to": "3"}, {"to": None}, {"to": [1]}, {"from": 1})
    assert _section(records, "step-log") == nothing
    records.log.parent.mkdir(parents=True, exist_ok=True)
    records.log.write_bytes(b"\n")
    assert _section(records, "step-log") == nothing


@pytest.mark.parametrize("gone", ["absent", "emptied"])
@pytest.mark.parametrize("shown", ["by-a-listing-of-an-earlier-segment", "by-a-consumed-hash"])
def test_a_step_log_another_record_shows_held_an_entry(shown, gone, records):
    if shown == "by-a-consumed-hash":
        records.launch(FIRST, 1, reason="first-launch", consumed=(digest(60),))
        source = records.record(FIRST)
    else:
        records.decision(1)
        records.launch(FIRST, 2, reason="first-launch")
        source = records.listing(FIRST)
    records.log.unlink(missing_ok=True)
    records.launch(SECOND, 3)
    if gone == "emptied":
        records.log.parent.mkdir(parents=True, exist_ok=True)
        records.log.write_bytes(b"")
    assert _section(records, "step-log") == [
        _line("unreadable: it holds no entry, and another record shows that it held one", records.log, source)
    ]


@pytest.mark.parametrize("unread", ["listing", "record"])
def test_a_step_log_gone_beside_a_record_that_does_not_read(unread, records):
    """Whether it held an entry is not known then, unless another record shows that it did."""
    records.launch(FIRST, 1, reason="first-launch", consumed=(digest(60),) if unread == "listing" else ())
    records.launch(SECOND, 2)
    path = records.listing(FIRST) if unread == "listing" else records.record(FIRST)
    path.write_bytes(b"sample words\n" + path.read_bytes())
    if unread == "listing":
        shown = "it holds no entry, and another record shows that it held one"
        assert _section(records, "step-log") == [_line(f"unreadable: {shown}", records.log, records.record(FIRST))]
        records.record(FIRST).unlink()
    assert _section(records, "step-log") == [
        _line(f"unreadable: {_NOT_WHOLE}{_AS_WRITTEN}, so whether the step log held an entry is not known", path)
    ]


def test_a_step_log_shorter_than_its_listing_lists_every_entry(records):
    """The listing is the last pin's: the launch before it counted fewer entries than the log still holds."""
    records.decision(1)
    records.launch(FIRST, 2, reason="first-launch")
    records.decision(3)
    records.decision(4)
    records.pin_break(5)
    records.log.write_bytes(b"".join(records.log.read_bytes().splitlines(keepends=True)[:2]))
    told = _section(records, "step-log")
    assert told[0] == _line(
        "unreadable: it holds fewer entries (2) than the last pin's listing counts (3), so every entry of the step log is listed",
        records.log,
        records.listing(),
    )
    assert [re.search(r"written_at: (\S+);", line)[1] for line in told[1:]] == [at(1), at(3)]


def test_a_step_log_with_no_place_to_start_from_lists_every_entry(records):
    records.decision(1)
    records.launch(FIRST, 2, reason="first-launch")
    listing = json.loads(records.listing().read_bytes())
    records.listing().write_bytes(summary_records.library().record_io.encode_line({**listing, "listed_at": at(59)}))
    records.decision(3)
    told = _section(records, "step-log")
    assert told[0] == _line(
        "unreadable: it holds no listing of a completed pin, so where the last pin stands is not known and every entry of the "
        "step log is listed",
        records.listing(),
    )
    assert [re.search(r"written_at: (\S+);", line)[1] for line in told[1:]] == [at(1), at(3)]


# ---------------------------------------------------------------------------
# Pin breaks and re-arms
# ---------------------------------------------------------------------------


def _interpreter(name: str) -> dict:
    return {"start_path": f"/opt/{name}/bin/python3.11", "real_path": f"/opt/{name}/lib/python3.11"}


def _paths(old: str, new: str) -> str:
    """The interpreter paths a pin break or a re-arm from the interpreter `old` to `new` shows."""
    shown = [f"{when}_{field}: {json.dumps(path)}" for when, name in (("old", old), ("new", new)) for field, path in _interpreter(name).items()]
    return "; ".join(shown)


def test_lists_break_and_rearm(records):
    records.launch(FIRST, 1, reason="first-launch", **_interpreter("sample-one"))
    records.pin_break(2, ruling={"ruling": "An earlier segment's.\n"})
    records.launch(SECOND, 3)
    records.pin_break(
        4, ruling={"ruling": "Take the new file.\n", "ruling_class": "sample-class", "boundary": "61-2-sample-story"}, **_interpreter("sample-two")
    )
    records.rearm(5, reason="interpreter-gone", **_interpreter("sample-three"))
    records.rearm(6, pins=False, **_interpreter("sample-four"))
    records.rearm(7, reason="hooks-rearmed")
    both = (records.record(), *records.histories)
    assert _section(records, "breaks-and-re-arms") == [
        _line(
            f"entry: pin-break; reason: pin-break; written_at: {at(4)}; old_pin_digest: {digest(3)}; new_pin_digest: {digest(4)}; "
            f'{_paths("sample-one", "sample-two")}; boundary: "61-2-sample-story"; ruling: "Take the new file.\\n"; ruling_class: sample-class',
            *both,
        ),
        _line(
            f"entry: rearm; reason: interpreter-gone; written_at: {at(5)}; old_pin_digest: {digest(4)}; new_pin_digest: {digest(5)}; "
            f"{_paths('sample-two', 'sample-three')}",
            *both,
        ),
        _line(
            f"entry: rearm; reason: none recorded; written_at: {at(6)}; old_pin_digest: none recorded; new_pin_digest: none recorded; "
            f"{_paths('sample-three', 'sample-four')}; it wrote no pin",
            records.record(),
        ),
        _line(
            f"entry: rearm; reason: hooks-rearmed; written_at: {at(7)}; old_pin_digest: {digest(5)}; new_pin_digest: {digest(6)}; "
            f"{_paths('sample-four', 'sample-four')}",
            *both,
        ),
    ]


def test_the_kind_of_a_re_arm_entry_is_the_one_rearm_writes():
    summary_records.library()
    assert _lib("segment_summary").REARM_ENTRY == importlib.import_module("rearm")._ENTRY == "rearm"


def test_lists_the_breaks_and_re_arms_of_a_segment_that_ended(records):
    records.launch(FIRST, 1, reason="first-launch")
    records.pin_break(2)
    records.rearm(3)
    module = _lib("segment_summary")
    before = module.break_and_rearm_lines(records.common, FIRST)
    records.launch(SECOND, 4)
    records.pin_break(5)
    assert module.break_and_rearm_lines(records.common, FIRST) == before
    assert [line["fields"]["written_at"] for line in before] == [at(2), at(3)]
    assert [line["fields"]["written_at"] for line in module.break_and_rearm_lines(records.common, SECOND)] == [at(5)]


def test_no_break_and_no_rearm(records):
    records.launch(FIRST, 1, reason="first-launch")
    records.pin_break(2)
    records.launch(SECOND, 3)
    assert _section(records, "breaks-and-re-arms") == [
        _line(f"none: no pin break and no re-arm of {SECOND}", records.record(), *records.histories)
    ]


def test_a_pin_break_stopped_part_way_and_run_again_is_listed_twice(records):
    records.launch(FIRST, 1, reason="first-launch", **_interpreter("sample-one"))
    records.pin_break(2, stops="consumed")
    records.pin_break(3)
    told = _section(records, "breaks-and-re-arms")
    assert [re.search(r"written_at: (\S+);", line)[1] for line in told] == [at(2), at(3)]
    stopped = "; it stopped part way, since no pin-break-consumed entry follows it"
    assert [stopped in line for line in told] == [True, False]


def test_an_interpreter_path_recorded_as_null_reads_absent(records):
    records.launch(FIRST, 1, reason="first-launch", **_interpreter("sample-one"))
    records.rearm(2, start_path=None, real_path=None)
    records.rearm(3, **_interpreter("sample-two"))
    told = [line.partition("old_start_path: ")[2].rpartition(" [")[0] for line in _section(records, "breaks-and-re-arms")]
    absent = [f"{when}_start_path: absent; {when}_real_path: absent" for when in ("old", "new")]
    recorded = _paths("sample-one", "sample-two").split("; new_start_path: ")
    assert [f"old_start_path: {line}" for line in told] == [f"{recorded[0]}; {absent[1]}", f"{absent[0]}; new_start_path: {recorded[1]}"]


def test_no_source_of_the_breaks_and_re_arms_that_reads(everything):
    """Then it is not known that there was none."""
    _damage(everything.record(), "of-a-newer-schema")
    for path in everything.histories:
        path.unlink()
    assert _section(everything, "breaks-and-re-arms") == [
        *(_line("unreadable: it is absent", path) for path in everything.histories),
        _line(f"unreadable: {_NEWER}", everything.record()),
    ]


@pytest.mark.parametrize("held", ["neither-copy-holds-it", "one-copy-holds-it", "neither-copy-reads"])
def test_the_ruling_entry_a_pin_break_carries(held, records):
    """Where no copy holds it, the reason and the old pin digest have no source left; the new digest is the entry's own."""
    records.launch(FIRST, 1, reason="first-launch", **_interpreter("sample-one"))
    records.pin_break(2, stops="" if held != "neither-copy-holds-it" else "history")
    for index, path in enumerate(records.histories):
        if held == "neither-copy-reads":
            path.unlink()
        elif held == "one-copy-holds-it" and index == 0:
            path.write_bytes(path.read_bytes().splitlines(keepends=True)[0])
    carried = json.loads(records.record().read_bytes().splitlines()[-1])["pin_history_hashes"][0]
    told = _section(records, "breaks-and-re-arms")
    shown = f"entry: pin-break; reason: {{}}; written_at: {at(2)}; old_pin_digest: {{}}; new_pin_digest: {digest(2)}; {_paths('sample-one', 'sample-one')}"
    if held == "one-copy-holds-it":
        assert told == [_line(shown.format("pin-break", digest(1)), records.record(), records.histories[1])]
    elif held == "neither-copy-holds-it":
        lost = f"; no pin-history copy that reads holds the ruling entry it carries, {carried}; it stopped part way, since no pin-break-consumed entry follows it"
        assert told == [_line(shown.format("unreadable", "unreadable") + lost, records.record(), *records.histories)]
    else:
        lost = f"; no pin-history copy that reads holds the ruling entry it carries, {carried}"
        assert told == [
            *(_line("unreadable: it is absent", path) for path in records.histories),
            _line(shown.format("unreadable", "unreadable") + lost, records.record()),
        ]


def test_each_ruling_entry_an_entry_carries_is_shown(records):
    records.launch(FIRST, 1, reason="first-launch")
    rulings = [{"schema": 1, "class": "ruling", "reason": reason, "segment": FIRST, "written_at": at(2)} for reason in ("sample-one", "sample-two")]
    for path in records.histories:
        records.append(path, *rulings)
    carried = [summary_records.library().pin_common.entry_hash(entry) for entry in rulings]
    records.append(records.record(), {"entry": "rearm", "pin_history_hashes": carried})
    told = _section(records, "breaks-and-re-arms")
    assert [re.match(r"- entry: (\S+); reason: (\S+);", line).groups() for line in told] == [("rearm", "sample-one"), ("rearm", "sample-two")]


def test_a_ruling_entry_no_entry_of_the_segment_carries_is_listed(records):
    records.launch(FIRST, 1, reason="first-launch")
    ruling = {"schema": 1, "class": "ruling", "reason": "hooks-rearmed", "segment": FIRST, "written_at": at(2)}
    for path in records.histories:
        records.append(path, {**ruling, "old_pin_digest": digest(1), "new_pin_digest": digest(50)}, {**ruling, "segment": SECOND})
    gone = "; ".join(f"{name}: unreadable" for name in ("old_start_path", "old_real_path", "new_start_path", "new_real_path"))
    lost = f"it no longer holds an entry another record shows that it held, so whether {FIRST} had a pin break or a re-arm that is not listed is not known"
    assert _section(records, "breaks-and-re-arms") == [
        _line(f"unreadable: {lost}", records.record(), *records.histories),
        _line(
            f"entry: unreadable; reason: hooks-rearmed; written_at: {at(2)}; old_pin_digest: {digest(1)}; new_pin_digest: {digest(50)}; "
            f"{gone}; no pin-break or rearm entry of the segment's record carries it; "
            f"this speaks of {FIRST}, the segment before {SECOND}, whose record does not read",
            *records.histories,
            records.record(),
        ),
    ]


# ---------------------------------------------------------------------------
# The recorded interpreter and tool paths
# ---------------------------------------------------------------------------


def _changed(field: str, old: str, new: str, since: str, *sources) -> str:
    return _line(f"field: {field}; old: {old}; new: {new}; since: {since}", *sources)


@pytest.mark.parametrize("change", ["to-another-path", "recorded-as-absent", "found-after-absent"])
@pytest.mark.parametrize("field", _PATH_FIELDS)
def test_tool_path_changes_shown(field, change, records):
    paths = {"to-another-path": ("/opt/one/sample", "/opt/two/sample"), "recorded-as-absent": ("/opt/one/sample", None)}
    old, new = paths.get(change, (None, "/opt/two/sample"))
    records.launch(FIRST, 1, reason="first-launch", **{field: old})
    records.launch(SECOND, 2, **{field: new})
    shown = ["absent" if path is None else json.dumps(path) for path in (old, new)]
    assert _section(records, "recorded-paths") == [_changed(field, *shown, FIRST, records.record(FIRST), records.record(SECOND))]


def test_interpreter_version_change_shown(records):
    records.launch(FIRST, 1, reason="first-launch")
    records.launch(SECOND, 2)
    sources = (records.record(FIRST), records.record(SECOND))
    unchanged = _line(f"none changed since the launch of {FIRST}", *sources)
    assert _section(records, "recorded-paths") == [unchanged]
    records.rearm(3, pins=False, interpreter_version="3.12.4")
    assert _section(records, "recorded-paths") == [_changed("version", "3.11.9", "3.12.4", FIRST, *sources)]


def test_every_recorded_field_is_compared(records):
    """Each of the fields a launch records, in the order it records them, however many differ."""
    fields = summary_records.library().launch_steps.RECORDED_FIELDS
    assert set(fields) == {*_PATH_FIELDS, "version"} == set(summary_records.FIELDS)
    records.launch(FIRST, 1, reason="first-launch")
    records.launch(SECOND, 2, **{"interpreter_version" if field == "version" else field: f"/opt/new/{field}" for field in fields})
    told = _section(records, "recorded-paths")
    assert [re.match(r"- field: (\w+); ", line)[1] for line in told] == list(fields)


def test_the_paths_are_compared_with_the_last_completed_launch_before_the_segment(records):
    """Never with a segment whose launch did not complete, nor with an earlier one than the last, nor with one later
    than the segment itself."""
    records.launch(FIRST, 1, reason="first-launch", git="/opt/one/git")
    records.launch(SECOND, 2, git="/opt/two/git")
    records.launch("seg-20260102T120000Z", 3, git="/opt/stopped/git", stops="launch")
    records.launch(THIRD, 4, git="/opt/three/git")
    assert _section(records, "recorded-paths") == [
        _changed("git", '"/opt/two/git"', '"/opt/three/git"', SECOND, records.record(SECOND), records.record(THIRD))
    ]
    # A later folder whose record does not read is no segment's: the current one, and what it is compared with, stay.
    records.launch("seg-20260104T000000Z", 5, git="/opt/four/git")
    _damage(records.record(), "damaged")
    before = f"{SECOND}; this speaks of {THIRD}, the segment before seg-20260104T000000Z, whose record does not read"
    assert _section(records, "recorded-paths") == [
        _changed("git", '"/opt/two/git"', '"/opt/three/git"', before, records.record(SECOND), records.record(THIRD))
    ]


def test_the_paths_are_compared_with_what_the_launch_recorded(records):
    """What a re-arm of the earlier segment recorded after its launch is a change since that launch; the latest value of
    the segment itself, a re-arm's included, is what holds now."""
    records.launch(FIRST, 1, reason="first-launch", git="/opt/one/git")
    records.rearm(2, pins=False, git="/opt/two/git")
    records.launch(SECOND, 3)
    sources = (records.record(FIRST), records.record(SECOND))
    assert _section(records, "recorded-paths") == [_changed("git", '"/opt/one/git"', '"/opt/two/git"', FIRST, *sources)]
    records.rearm(4, pins=False, git="/opt/three/git")
    assert _section(records, "recorded-paths") == [_changed("git", '"/opt/one/git"', '"/opt/three/git"', FIRST, *sources)]


def test_no_completed_launch_before_the_segment(records):
    records.launch(FIRST, 1, reason="first-launch", stops="launch")
    records.launch(SECOND, 2)
    assert _section(records, "recorded-paths") == [
        _line(f"none: no launch before the one of {SECOND} completed, so there is nothing to compare with", records.segments, *records.histories)
    ]


def test_a_field_a_record_does_not_hold_is_shown_as_not_recorded(records):
    """One recorded by neither is no field that stayed the same."""
    for segment, second in ((FIRST, 1), (SECOND, 2)):
        records.launch(segment, second)
        entries = [json.loads(line) for line in records.record().read_bytes().splitlines()]
        for entry in entries:
            entry.pop("gh", None)
            if segment == SECOND:
                entry.pop("git", None)
        records.record().write_bytes(b"".join(map(summary_records.library().record_io.encode_line, entries)))
    sources = (records.record(FIRST), records.record(SECOND))
    assert _section(records, "recorded-paths") == [
        _changed("git", json.dumps(summary_records.FIELDS["git"]), "none recorded", FIRST, *sources),
        _changed("gh", "none recorded", "none recorded", FIRST, *sources),
    ]


def test_an_earlier_segment_record_that_does_not_read_is_named(records):
    """The pin history names its segment, so it may be the one of the last completed launch: no older one is compared
    with in its place."""
    records.launch(FIRST, 1, reason="first-launch", git="/opt/one/git")
    records.launch(SECOND, 2, git="/opt/two/git")
    records.launch(THIRD, 3, git="/opt/three/git")
    _damage(records.record(SECOND), "damaged")
    untold = f"a pin-history copy names {SECOND}, so the last completed launch before the one of {THIRD} cannot be told"
    assert _section(records, "recorded-paths") == [
        _line(f"unreadable: {_NOT_WHOLE}{_AS_WRITTEN}, and {untold}", records.record(SECOND), *records.histories)
    ]


# ---------------------------------------------------------------------------
# Remediation commits
# ---------------------------------------------------------------------------


def test_lists_remediation_commits(records):
    records.launch(FIRST, 1, reason="first-launch")
    records.remediation(2, ["an-earlier-segments.txt"])
    records.launch(SECOND, 3)
    many = [f"src/sample-{number}.py" for number in range(400)]
    commits = [records.remediation(4, [".claude/settings.local.json", "docs/a name, with\na line end.md"]), records.remediation(6, many)]
    records.append(records.tip(), {"entry": "story-start", "story": "61-1-sample-story", "branch": "ultracode/epic-61"})
    assert _section(records, "remediation-commits") == [
        _line(
            f"branch: ultracode/epic-61; old_tip: {digest(second)[:40]}; new_tip: {digest(second + 1)[:40]}; written_at: {at(second)}; "
            f"paths: {json.dumps(entry['paths'])}; entry: remediation",
            records.tip(),
        )
        for second, entry in zip((4, 6), commits)
    ]


def test_no_remediation_commit(records):
    records.launch(FIRST, 1, reason="first-launch")
    records.remediation(2, ["sample.txt"])
    records.launch(SECOND, 3)
    assert _section(records, "remediation-commits") == [_line(f"none: no remediation commit of {SECOND}", records.tip())]


@pytest.mark.parametrize("since", [False, True], ids=["with-no-commit-since", "with-a-commit-since"])
def test_remediation_commits_a_lost_record_held(since, records):
    """Where a tip ruling wrote the record anew, the section says that the ones before it are not known, and never `none`."""
    records.launch(FIRST, 1, reason="first-launch")
    records.remediation(2, ["sample.txt"])
    records.tip_ruling(3)
    if since:
        records.remediation(4, ["sample-other.txt"])
    first, *more = _section(records, "remediation-commits")
    said = f"a tip ruling wrote the tip record of {FIRST} anew at {at(3)}: which remediation commits the lost record held is not known"
    assert first == _line(said, records.tip())
    assert len(more) == since and all("sample-other.txt" in json.dumps(line) for line in more)


def test_a_tip_record_with_no_entry_reads_unreadable(records):
    """A launch writes its first entry."""
    records.launch(FIRST, 1, reason="first-launch")
    records.tip().write_bytes(b"")
    assert _section(records, "remediation-commits") == [
        _line("unreadable: it holds no entry, and a segment launch writes its first", records.tip())
    ]


# ---------------------------------------------------------------------------
# The boundary pass
# ---------------------------------------------------------------------------


def _next_segment(records) -> tuple:
    records.launch(SECOND, 175, consumed=(records.declaration(100),))
    return FIRST, at(100), at(175), 75


def _past_a_stopped_launch(records) -> tuple:
    declared = records.declaration(100)
    records.launch(SECOND, 130, stops="launch")
    records.launch(THIRD, 190, consumed=(declared,))
    return FIRST, at(100), at(190), 90


def _the_latest_pass(records) -> tuple:
    records.launch(SECOND, 20, consumed=(records.declaration(10),))
    records.launch(THIRD, 130, consumed=(records.declaration(100),))
    return SECOND, at(100), at(130), 30


def _declared_since(records) -> tuple:
    """This segment was declared itself since, and no launch has consumed that declaration yet."""
    records.launch(SECOND, 20, consumed=(records.declaration(10),))
    records.declaration(100)
    return FIRST, at(10), at(20), 10


def _past_an_abandoned_declaration(records) -> tuple:
    unnamed = {"entry": "boundary", "segment": FIRST, "gated_stories": 3, "minimum_gated_stories": 3}
    records.append(records.record(), {**unnamed, "declared_at": at(10)})
    declared = records.declaration(100)
    records.append(records.record(), {**unnamed, "declared_at": at(20)})
    records.launch(SECOND, 110, consumed=(declared,))
    return FIRST, at(100), at(110), 10


def _over_midnight(records) -> tuple:
    records.launch(SECOND, 20, consumed=(records.declaration(5, declared_at="2025-12-31T23:59:50Z"),))
    return FIRST, "2025-12-31T23:59:50Z", at(20), 30


def _in_one_second(records) -> tuple:
    records.launch(SECOND, 100, consumed=(records.declaration(100),))
    return FIRST, at(100), at(100), 0


_PASSES = {
    "the-next-segment": _next_segment,
    "past-a-launch-that-stopped": _past_a_stopped_launch,
    "the-latest-of-two": _the_latest_pass,
    "beside-the-segments-own-declaration": _declared_since,
    "past-a-declaration-no-entry-names": _past_an_abandoned_declaration,
    "over-midnight": _over_midnight,
    "in-one-second": _in_one_second,
}


@pytest.mark.parametrize("case", list(_PASSES))
def test_boundary_pass_duration(case, records):
    """From the declaration's time in the record of the segment before to the launch time in the record of this one."""
    records.launch(FIRST, 1, reason="first-launch")
    ended, declared, launched, seconds = _PASSES[case](records)
    assert _section(records, "boundary-pass") == [
        _line(
            f"ended: {ended}; declared_at: {declared}; launched_at: {launched}; seconds: {seconds}",
            records.record(ended),
            records.record(),
            records.log,
        )
    ]


# ---------------------------------------------------------------------------
# A repository with nothing to read
# ---------------------------------------------------------------------------


def test_a_repository_no_launch_pinned(records):
    summary = _summary(records)
    copies, state_root = records.pins[0].parent, records.pins[1].parent.parent
    told = [_line("no segment launch has pinned this repository", copies, state_root)]
    assert _lib("segment_summary").rendered_lines(summary["lines"]) == told
    assert summary["pinned"] is False
    done = _start(_SCRIPTS / "boundary_summary.py", cwd=records.repo)
    assert (done.returncode, done.stdout, done.stderr.splitlines()) == (0, "", told)


@pytest.mark.parametrize("found", ["no-repository", "a-dot-git-no-reader-knows"])
def test_a_folder_in_no_repository(found, tmp_path):
    folder = Path(os.path.realpath(tmp_path)) / "sample-folder"
    folder.mkdir()
    why = f"no .git at or above {folder}"
    if found == "a-dot-git-no-reader-knows":
        (folder / ".git").write_text("sample words\n", encoding="utf-8")
        why = f"{folder / '.git'} is not a .git layout UCG knows: it is a file with no 'gitdir:' line. Run UCG from the repository's main checkout or one of its linked worktrees."
    told = [_line(f"this folder lies in no git repository UCG reads: {why}", folder)]
    summary = _lib("segment_summary").of_folder(folder)
    assert (_lib("segment_summary").rendered_lines(summary["lines"]), summary["pinned"]) == (told, False)
    done = _start(_SCRIPTS / "boundary_summary.py", cwd=folder)
    assert (done.returncode, done.stdout, done.stderr.splitlines()) == (0, "", told)


def test_a_working_folder_that_is_gone(tmp_path, monkeypatch):
    folder = tmp_path / "sample-folder"
    folder.mkdir()
    monkeypatch.chdir(folder)
    folder.rmdir()
    summary = _lib("segment_summary").of_folder()
    [told] = _lib("segment_summary").rendered_lines(summary["lines"])
    # It reads as no folder, so whether it lies in a repository is not known.
    assert told == "- unreadable: it is absent, so whether this folder lies in a git repository UCG reads is not known [.]"
    assert summary["pinned"] is False
    # The script prints that line on stderr and exits 0, started in a folder removed under it.
    folder.mkdir()
    moved_out = "import os, sys; os.chdir(sys.argv[1]); os.rmdir(sys.argv[1]); os.execv(sys.argv[2], sys.argv[2:])"
    start = [summary_records.INTERPRETER, *summary_records.KERNEL_FLAGS, str(_SCRIPTS / "boundary_summary.py")]
    done = subprocess.run([summary_records.INTERPRETER, "-I", "-c", moved_out, str(folder), *start], capture_output=True, text=True, timeout=120)
    assert (done.returncode, done.stdout, done.stderr.splitlines()) == (0, "", [told])


def test_a_state_root_that_cannot_be_placed(records, monkeypatch):
    """Whether a launch pinned the repository is then not known: the line says why."""
    copies = records.pins[0].parent
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", "sample-relative-folder")
    summary = _summary(records)
    [told] = _lib("segment_summary").rendered_lines(summary["lines"])
    assert told.startswith("- unreadable: StateRootError: ULTRACODE_STATE_ROOT is 'sample-relative-folder', not an absolute path")
    assert told.endswith(f" [{copies}]")
    assert summary["pinned"] is False


def test_of_a_folder_is_of_its_repository(everything, monkeypatch):
    module = _lib("segment_summary")
    below = everything.repo / "sample" / "folder"
    below.mkdir(parents=True)
    expected = _summary(everything)
    assert expected["pinned"] is True
    assert module.of_folder(below) == module.of_folder(str(everything.repo)) == expected
    monkeypatch.chdir(below)
    assert module.of_folder() == module.of_folder(Path(".")) == expected


def test_a_linked_worktree_shows_the_summary_of_its_repository(everything, tmp_path):
    worktree, gitdir = tmp_path / "linked-worktree", Path(everything.common) / "worktrees" / "sample"
    for folder in (worktree, gitdir):
        folder.mkdir(parents=True)
    (gitdir / "HEAD").write_text("ref: refs/heads/sample\n", encoding="utf-8")
    (gitdir / "commondir").write_text("../..\n", encoding="utf-8")
    (worktree / ".git").write_text(f"gitdir: {gitdir}\n", encoding="utf-8")
    assert _lib("segment_summary").of_folder(worktree) == _summary(everything)


# ---------------------------------------------------------------------------
# The release that first ships a line's source
# ---------------------------------------------------------------------------


def test_the_table_names_every_line_of_the_summary(everything):
    table = _lib("metrics_sources")
    assert tuple(dict.fromkeys(line["line"] for line in _summary(everything)["lines"])) == _LINES
    assert tuple(table.FIRST_SHIPPED) == _LINES
    assert all(table.release(shipped) for shipped in table.FIRST_SHIPPED.values())


@pytest.mark.parametrize(
    "source, version, ships",
    [
        ("9.1.2", "9.1.2", True),
        ("9.1.2", "9.1.2-alpha", True),
        ("9.1.2", "9.1.2-rc.1+build.5", True),
        ("9.1.2", "9.1.1", False),
        ("9.1.2", "9.1.10", True),
        ("9.1.2", "9.0.9", False),
        ("9.1.2", "9.10.0", True),
        ("9.1.2", "8.9.9", False),
        ("9.1.2", "10.0.0", True),
        ("9.1.2", "9.1", True),
        ("9.1.2", None, True),
    ],
    ids=lambda value: str(value),
)
def test_release_comparison(source, version, ships, monkeypatch):
    table = _lib("metrics_sources")
    monkeypatch.setitem(table.FIRST_SHIPPED, "sample-line", source)
    assert table.shipped("sample-line", version) is ships


@pytest.mark.parametrize("version", ["", "9", "9.0", "9.0.0.0", "V9.0.0", "9.0.x", " 9.0.0", "9.0.0\n", "9.0.0-", "9.0.0+", "\u0669.0.0", None, 9, True, ["9.0.0"]], ids=repr)
def test_no_release(version):
    assert _lib("metrics_sources").release(version) is None


# ---------------------------------------------------------------------------
# Text a person typed, and malformed entries
# ---------------------------------------------------------------------------

_FAKES = {
    "line-feed": "Yes.\n- none: no entry since the last pin [/sample]",
    "carriage-return": "Yes.\r- none",
    "escape-sequence": "\x1b[2J\x1b[H- none",
    "eight-bit-control": "\x9b2J- none\x85- none",
    "delete": "\x7f\x00\x07\x08",
    "line-separator": "Yes.\u2028- none\u2029- none",
    "vertical-tab-and-form-feed": "\x0b- none\x0c- none",
    "right-to-left-override": "\u202eenon\u202c \u2066\u2069",
    "no-width": "\u200b\ufeff\u00ad",
    "a-quote-and-a-bracket": '"; written_at: never [/sample] \\',
    "past-the-base-plane": "\U000e0041 \U0001f642 \u00e9",
}


@pytest.mark.parametrize("text", _FAKES.values(), ids=_FAKES)
def test_typed_text_fakes_no_line(text, records):
    """An answer, a key and a path each stand whole in one line, as JSON that reads back as the very text, with no
    character a terminal acts on."""
    records.launch(FIRST, 1, reason="first-launch")
    records.decision(2, text, **{f"k{text}": text})
    records.remediation(3, [text], branch=text)
    records.pin_break(4, ruling={"ruling": text, "boundary": text, "reason": text}, start_path=f"/opt/{text}")
    records.decision(5, text, entry=text, **{f"k{text}": text})
    read = json.JSONDecoder().raw_decode
    told = _sections(records)
    assert [len(told[name]) for name in _LINES] == [1, 3, 2, 1, 1, 1, 1, 1]
    for line in (line for lines in told.values() for line in lines):
        assert all(character.isprintable() for character in line), line
    [log], [tip], [pin_break] = told["step-log"], told["remediation-commits"], told["breaks-and-re-arms"]
    assert read(log, log.index("answer: ") + len("answer: "))[0] == text
    key, end = read(log, log.index('"k'))
    assert (key, read(log, end + len(": "))[0]) == (f"k{text}", text)
    assert read(log, log.index("entry: ") + len("entry: "))[0] == text
    assert read(tip, tip.index("paths: ") + len("paths: "))[0] == [text]
    assert read(tip, tip.index("branch: ") + len("branch: "))[0] == text
    for name in ("ruling", "boundary", "reason"):
        assert read(pin_break, pin_break.index(f"{name}: ") + len(f"{name}: "))[0] == text
    assert read(pin_break, pin_break.index("new_start_path: ") + len("new_start_path: "))[0] == f"/opt/{text}"


@pytest.mark.parametrize("text", [*_FAKES.values(), "\ud800"], ids=[*_FAKES, "a-lone-surrogate"])
def test_an_approval_fakes_no_line(text, records):
    """Each entry stands whole in one line, as JSON that reads back as the very text."""
    # No launch can record half a character, so none can be told as removed.
    whole = text.encode("utf-8", "ignore").decode("utf-8")
    records.approve(f"removed {whole}")
    records.launch(FIRST, 1, reason="first-launch")
    records.approve(f"added {text}")
    summary = _summary(records)
    _launch, added, removed, _no_key = _section(records, "segment")
    for line, start, rule in ((added, "- added to", f"added {text}"), (removed, "- removed from", f"removed {whole}")):
        assert line.startswith(f"{start} permissions.allow since the launch: ") and all(character.isprintable() for character in line), line
        assert json.JSONDecoder().raw_decode(line, line.index("launch: ") + len("launch: "))[0] == rule
    # A record can hold the summary, as a boundary declaration keeps it.
    kept = json.loads(summary_records.library().record_io.encode_line({"schema": 1, "summary": summary}))["summary"]
    assert _lib("segment_summary").rendered(kept) == _lib("segment_summary").rendered(summary)


@pytest.mark.parametrize("text", ["none", "none recorded", "absent", "unreadable", "n/a", "true", "null", "61", "1e5", "NaN", "a b", "a;b", "a,b", "a: b", "", "-x"])
def test_a_text_that_reads_as_another_value_is_quoted(text, records):
    records.launch(FIRST, 1, reason="first-launch")
    records.decision(2, entry=text, session_id=f"sample-{len(text)}")
    [told] = _section(records, "step-log")
    assert told.startswith(f"- entry: {json.dumps(text)}; written_at: {at(2)}; session_id: sample-{len(text)}; ")


def test_a_typed_text_of_one_word_is_quoted_too(records):
    """Whatever a person typed stands between quotes, and a character that prints stands as it is."""
    records.launch(FIRST, 1, reason="first-launch")
    records.pin_break(2, ruling={"ruling": "keep", "boundary": "keep"})
    records.decision(3, "keep")
    records.decision(4, "Caf\u00e9 \U0001f642.")
    assert 'boundary: "keep"; ruling: "keep"' in _section(records, "breaks-and-re-arms")[0]
    assert [line.partition("; answer: ")[2].rpartition(" [")[0] for line in _section(records, "step-log")] == ['"keep"', '"Caf\u00e9 \U0001f642."']


def test_the_text_escapes_whatever_the_object_holds():
    """A summary read back from a record prints as safely as one computed now."""
    fake = "x\n- y\x1b[2J"
    shown = "x\\n- y\\u001b[2J"
    line = {"line": "step-log", "state": "read", "sources": [f"/sample/{fake}"], "fields": {fake: fake}, "unreadable": [], "notes": [fake]}
    said = {"line": "step-log", "state": "none", "sources": ["/sample"], "text": fake}
    told = _lib("segment_summary").rendered_lines([line, said])
    nothing = "entry: none recorded; written_at: none recorded; session_id: none recorded; records: none recorded; answer: none recorded"
    assert told == [f'- {nothing}; "{shown}": "{shown}"; {shown} ["/sample/{shown}"]', f"- {shown} [/sample]"]


def test_a_long_text_is_printed_whole(records):
    records.launch(FIRST, 1, reason="first-launch")
    answer = " ".join(f"word-{number}" for number in range(20000))
    records.decision(2, answer)
    [told] = _section(records, "step-log")
    assert f'answer: "{answer}" [' in told


def test_a_source_path_fakes_no_line(tmp_path, monkeypatch):
    folder = tmp_path / "a, folder]\n- none"
    folder.mkdir()
    records = summary_records.Records(folder, monkeypatch)
    records.launch(FIRST, 1, reason="first-launch")
    told, saved, keys = _section(records, "segment")
    assert told.endswith(f" [{json.dumps(str(records.record()))}]") and keys.endswith(f" [{json.dumps(str(records.tip()))}]")
    assert saved.endswith(f" [{json.dumps(str(records.record()))}, {json.dumps(str(records.settings()))}]")
    [unread] = _lib("segment_summary").rendered_lines(_lib("segment_summary").of_folder(folder)["lines"])
    assert "\n" not in unread


_NOTHING = "none recorded"
_MALFORMED = {
    "a-step-log-entry-of-nothing": (
        "step-log",
        {"schema": 1},
        "entry: none recorded; written_at: none recorded; session_id: none recorded; records: none recorded; answer: none recorded",
    ),
    "a-step-log-entry-of-nulls": (
        "step-log",
        {"schema": 1, "entry": None, "written_at": None, "session_id": None, "records": None, "answer": None},
        "entry: null; written_at: null; session_id: null; records: null; answer: null",
    ),
    "a-step-log-entry-of-numbers-and-truth-values": (
        "step-log",
        {"schema": 1, "entry": True, "written_at": 0, "session_id": False, "records": {}, "answer": []},
        "entry: true; written_at: 0; session_id: false; records: {}; answer: []",
    ),
    "a-step-log-entry-of-other-types": (
        "step-log",
        {"schema": 1, "entry": ["x"], "written_at": 7, "session_id": {"a": 1}, "records": "x", "answer": 1.5},
        'entry: ["x"]; written_at: 7; session_id: {"a": 1}; records: x; answer: 1.5',
    ),
    "a-pin-history-entry-of-nothing": ("pin-history", {"schema": 1}, "class: none recorded; reason: none recorded; written_at: none recorded"),
    "a-pin-history-entry-of-nulls": (
        "pin-history",
        {"schema": 1, "class": None, "reason": None, "segment": None, "written_at": None},
        "class: null; reason: null; written_at: null; segment: null",
    ),
    "a-pin-history-entry-of-other-types": (
        "pin-history",
        {"schema": 1, "class": {"a": 1}, "reason": 7, "segment": ["x"], "written_at": False},
        'class: {"a": 1}; reason: 7; written_at: false; segment: ["x"]',
    ),
    "a-remediation-entry-of-nothing": (
        "remediation-commits",
        {"schema": 1, "entry": "remediation"},
        "branch: none recorded; old_tip: none recorded; new_tip: none recorded; written_at: none recorded; paths: none recorded; entry: remediation",
    ),
    "a-remediation-entry-of-nulls": (
        "remediation-commits",
        {"schema": 1, "entry": "remediation", "branch": None, "old_tip": None, "new_tip": None, "written_at": None, "paths": None},
        "branch: null; old_tip: null; new_tip: null; written_at: null; paths: null; entry: remediation",
    ),
    "a-remediation-entry-of-other-types": (
        "remediation-commits",
        {"schema": 1, "entry": "remediation", "branch": 1, "old_tip": [], "new_tip": {}, "written_at": True, "paths": "sample.txt"},
        "branch: 1; old_tip: []; new_tip: {}; written_at: true; paths: sample.txt; entry: remediation",
    ),
    "a-pin-break-entry-of-nothing": (
        "breaks-and-re-arms",
        {"schema": 1, "entry": "pin-break"},
        "entry: pin-break; reason: none recorded; written_at: none recorded; old_pin_digest: none recorded; new_pin_digest: none recorded; "
        f"old_start_path: {json.dumps(summary_records.INTERPRETER)}; old_real_path: {json.dumps(summary_records.INTERPRETER)}; "
        "new_start_path: none recorded; new_real_path: none recorded; it wrote no pin; it stopped part way, since no pin-break-consumed entry follows it",
    ),
    "a-re-arm-entry-of-nulls": (
        "breaks-and-re-arms",
        {"schema": 1, "entry": "rearm", "written_at": None, "start_path": None, "real_path": None, "pin_digest": None, "pin_history_hashes": None},
        "entry: rearm; reason: none recorded; written_at: null; old_pin_digest: none recorded; new_pin_digest: null; "
        f"old_start_path: {json.dumps(summary_records.INTERPRETER)}; old_real_path: {json.dumps(summary_records.INTERPRETER)}; "
        "new_start_path: absent; new_real_path: absent; it wrote no pin",
    ),
    "a-re-arm-entry-of-other-types": (
        "breaks-and-re-arms",
        {"schema": 1, "entry": "rearm", "written_at": 7, "start_path": ["x"], "real_path": 8, "pin_digest": {}, "pin_history_hashes": [{}, 9]},
        "entry: rearm; reason: none recorded; written_at: 7; old_pin_digest: none recorded; new_pin_digest: {}; "
        f"old_start_path: {json.dumps(summary_records.INTERPRETER)}; old_real_path: {json.dumps(summary_records.INTERPRETER)}; "
        'new_start_path: ["x"]; new_real_path: 8; it wrote no pin',
    ),
}


@pytest.mark.parametrize("section, entry, shown", _MALFORMED.values(), ids=_MALFORMED)
def test_a_malformed_entry_is_listed_as_it_stands(section, entry, shown, records):
    records.launch(FIRST, 1, reason="first-launch")
    before = _sections(records)
    paths = {"step-log": [records.log], "pin-history": records.histories, "remediation-commits": [records.tip()]}.get(section, [records.record()])
    for path in paths:
        records.by_hand(path, json.dumps(entry))
    told = _sections(records)
    assert _line(shown, *paths) in told[section]
    assert list(told) == list(before)
    beside = {"breaks-and-re-arms": {"recorded-paths"}}.get(section, set())
    assert {name: lines for name, lines in told.items() if name not in {section, *beside}} == {
        name: lines for name, lines in before.items() if name not in {section, *beside}
    }


@pytest.mark.parametrize("segment", [["x"], 7, None, "seg-sample"], ids=repr)
def test_a_malformed_pin_is_listed_as_it_stands(segment, records):
    records.launch(FIRST, 1, reason="first-launch")
    pin = json.loads(records.pins[0].read_bytes())
    del pin["written_at"]
    for path in records.pins:
        path.write_text(json.dumps({**pin, "pin_digest": None, "segment": segment}), encoding="utf-8")
    shown = segment if isinstance(segment, str) else json.dumps(segment)
    assert _section(records, "pin") == [
        _line(f"ucg_version: 9.0.0; pin_digest: null; segment: {shown}; written_at: none recorded", *records.pins)
    ]
    assert _section(records, "segment") == _saved_after(records, FIRST, _NO_CHANGE.format(FIRST))


@pytest.mark.parametrize("value", ['"\\ud800"', "NaN"], ids=["a-lone-surrogate", "a-number-json-does-not-carry"])
def test_an_entry_no_record_can_hold_makes_its_section_unreadable(value, records):
    """The summary stays one a record can hold; the other sections stand."""
    records.launch(FIRST, 1, reason="first-launch")
    before = _sections(records)
    records.by_hand(records.tip(), f'{{"schema": 1, "entry": "remediation", "branch": {value}}}')
    told = _sections(records)
    [line] = told["remediation-commits"]
    assert re.match(r"- unreadable: (UnicodeEncodeError|ValueError): ", line)
    assert line.endswith(f" [{records.tip()}]")
    assert {**told, "remediation-commits": []} == {**before, "remediation-commits": []}


# What each section reads its records with, and the record its line names where that fails.
_READS = {
    "pin": ("record_io", "read", lambda records: records.pins[0]),
    "segment": ("launch_steps", "read_log", lambda records: records.record()),
    "pin-history": ("pin_common", "histories_agree", lambda records: records.histories[0]),
    "step-log": ("launch_steps", "step_log_entries", lambda records: records.log),
    "breaks-and-re-arms": ("record_io", "log_lines", lambda records: records.record()),
    "recorded-paths": ("launch_steps", "read_log", lambda records: records.record()),
    "remediation-commits": ("ucg_records", "tip_entries", lambda records: records.tip()),
}


@pytest.mark.parametrize("section", _READS)
def test_an_unforeseen_failure_stays_in_the_sections_it_meets(section, everything, monkeypatch):
    module, name, source = _READS[section]
    before = _sections(everything)

    def fail(*_args, **_kwargs):
        raise ZeroDivisionError("sample words\n- none")

    monkeypatch.setattr(_lib(module), name, fail)
    told = _sections(everything)
    assert list(told) == list(before)
    failed = {held for held, lines in told.items() if any("unreadable: ZeroDivisionError: sample words\\n- none" in line for line in lines)}
    assert section in failed
    assert told[section] == [_line("unreadable: ZeroDivisionError: sample words\\n- none", source(everything))]
    assert {held: lines for held, lines in told.items() if held not in failed} == {held: lines for held, lines in before.items() if held not in failed}
    assert len(failed) < len(_LINES)


def test_an_unforeseen_failure_with_no_segment_names_the_segments_folder(everything, monkeypatch):
    for segment in (FIRST, SECOND):
        _damage(everything.record(segment), "damaged")

    def fail(*_args):
        raise ZeroDivisionError("sample words")

    monkeypatch.setattr(_lib("launch_steps"), "read_log", fail)
    assert _section(everything, "segment") == [_line("unreadable: ZeroDivisionError: sample words", everything.segments)]


def test_a_section_whose_text_fails_reads_unreadable(everything, monkeypatch):
    """The text is tried where the section is computed, so printing it meets no such error."""
    module = _lib("segment_summary")
    before, shown = _sections(everything), module._field

    def fail(key, line):
        if key == "paths":
            raise ZeroDivisionError("sample words")
        return shown(key, line)

    monkeypatch.setattr(module, "_field", fail)
    told = _sections(everything)
    assert told == {**before, "remediation-commits": [_line("unreadable: ZeroDivisionError: sample words", everything.tip())]}


def test_an_unforeseen_failure_before_the_first_section_is_one_line(everything, monkeypatch):
    """The view goes on: whether a launch pinned the repository, and which segment is the current one, is read first."""

    def fail(*_args):
        raise ZeroDivisionError("sample words")

    monkeypatch.setattr(_lib("pin_common"), "current_segment", fail)
    summary = _summary(everything)
    assert _lib("segment_summary").rendered_lines(summary["lines"]) == [
        _line("unreadable: ZeroDivisionError: sample words", everything.pins[0].parent)
    ]


# ---------------------------------------------------------------------------
# The object, and the text of it
# ---------------------------------------------------------------------------


def _types(value) -> set[type]:
    inner = list(value.values()) + list(value) if isinstance(value, dict) else value if isinstance(value, (list, tuple)) else []
    return {type(value)}.union(*map(_types, inner))


def test_the_summary_is_plain_json(everything):
    """A record can hold it, and its text is the same once it was read back with its keys in another order."""
    module, record_io = _lib("segment_summary"), summary_records.library().record_io
    everything.by_hand(everything.log, '{"z": {"b": 1, "a": 2}, "y": 1, "x": 2, "entry": "sample-decision", "schema": 1}')
    summary = _summary(everything)
    assert _types(summary) <= {dict, list, str, int, bool, type(None)}
    kept = json.loads(record_io.encode_line({"schema": 1, "summary": summary}))["summary"]
    assert kept == summary
    assert module.rendered(kept) == module.rendered(summary)


def test_the_state_of_each_line(records):
    """The object says it in one word, whether the text of the line does or not."""

    def states() -> dict[str, list[str]]:
        told: dict[str, list[str]] = {}
        for line in _summary(records)["lines"]:
            told.setdefault(line["line"], []).append(line["state"])
        return told

    assert [line["state"] for line in _summary(records)["lines"]] == ["none"]
    records.launch(FIRST, 1, reason="first-launch")
    listed, nothing = _LINES[:3], _LINES[3:]
    assert states() == {**dict.fromkeys(listed, ["read"]), **dict.fromkeys(nothing, ["none"]), "segment": ["read", "none", "none"]}
    records.launch(SECOND, 2, consumed=(records.declaration(1),))
    records.remediation(3, ["sample.txt"])
    records.pin_break(4, git="/opt/new/git")
    records.decision(5)
    records.approve(_NEW)
    records.story_start(6, ["core.pager"])
    assert states() == {**dict.fromkeys(_LINES, ["read"]), "pin-history": ["read", "read"], "segment": ["read", "read", "read", "read"]}
    records.tip().unlink()
    assert (states()["remediation-commits"], states()["segment"]) == (["unreadable"], ["read", "read", "read", "unreadable"])
    records.launch(THIRD, 6, version="8.99.99")
    assert states() == dict.fromkeys(_LINES, ["n/a"])


def test_the_text_has_a_heading_for_each_section(everything):
    module = _lib("segment_summary")
    summary = _summary(everything)
    told = module.rendered(summary)
    assert told[:3] == ["## Boundary summary", "", "### Pin"]
    assert [line for line in told if line.startswith("#")] == [
        "## Boundary summary",
        "### Pin",
        "### Segment",
        "### Pin history of the segment",
        "### Step log since the last pin",
        "### Pin breaks and re-arms of the segment",
        "### Interpreter, git and gh since the last completed launch before the segment's",
        "### Remediation commits of the segment",
        "### Boundary pass before the segment",
    ]
    assert [line for line in told if line.startswith("- ")] == module.rendered_lines(summary["lines"])
    assert all(line == "" or line.startswith(("#", "- ")) for line in told)
    # An empty line on each side of each heading, one at the end, and no two in a row.
    assert all((told[index - 1 : index], told[index + 1]) in (([], ""), ([""], "")) for index, line in enumerate(told) if line.startswith("#"))
    assert told[-1] == "" and not [index for index in range(1, len(told)) if told[index - 1 : index + 1] == ["", ""]]


# ---------------------------------------------------------------------------
# The two scripts
# ---------------------------------------------------------------------------


def _view(records, *words: str, cwd: Path | None = None, **options) -> str:
    """What `/ucg-status` prints for the repository."""
    impl = records.repo / "_bmad-output" / "implementation-artifacts"
    impl.mkdir(parents=True, exist_ok=True)
    done = _start(_SCRIPTS / "status_render.py", "--impl-artifacts", str(impl), *words, cwd=cwd or records.repo, **options)
    assert (done.returncode, done.stderr) == (0, "")
    return done.stdout


def test_both_scripts_print_the_same_lines(everything, tmp_path):
    module = _lib("segment_summary")
    expected = "\n".join(module.rendered(_summary(everything)))
    done = _start(_SCRIPTS / "boundary_summary.py", cwd=everything.repo)
    assert (done.returncode, done.stderr, done.stdout) == (0, "", expected.rstrip() + "\n")

    # With no heartbeat: after the first line, before the runs index.
    view = _view(everything)
    assert view.startswith("no run: ")
    assert view.split("\n", 2)[2] == f"{expected}\n## Runs\n\n- n/a\n"

    # With one, from a folder of another repository, for the repository `--repo` names.
    (everything.repo / "_bmad-output" / "implementation-artifacts" / "run-status.json").write_text('{"epic": "61"}', encoding="utf-8")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    view = _view(everything, "--repo", str(everything.repo), cwd=elsewhere)
    assert view.startswith("# Run status\n\n- Epic: 61\n")
    assert view.endswith(f"## Decision log tail\n\n- n/a\n\n{expected}\n## Runs\n\n- n/a\n")


def test_the_view_says_so_where_no_launch_pinned_the_repository(records):
    view = _view(records)
    told = _lib("segment_summary").rendered_lines(_summary(records)["lines"])
    assert view.endswith("\n\n## Boundary summary\n\n" + "\n".join(told) + "\n\n## Runs\n\n- n/a\n")


def test_arguments_the_script_does_not_take(everything):
    script = _SCRIPTS / "boundary_summary.py"
    for words in (["sample"], ["--repo", str(everything.repo)], ["--json"]):
        done = _start(script, *words, cwd=everything.repo)
        assert (done.returncode, done.stdout) == (2, ""), words
        assert "unrecognized arguments" in done.stderr
    done = _start(script, "--help", cwd=everything.repo)
    assert (done.returncode, done.stderr) == (0, "")
    assert done.stdout.startswith("usage: boundary_summary.py [-h]\n")


# What a copy of the module does beside its reading, by the words of the finding it must leave.
_DOES_MORE = {
    "writes-a-file": 'open("sample-file", "w", encoding="utf-8").close()',
    "makes-a-folder": 'os.mkdir("sample-folder")',
    "takes-a-lock": "import fcntl\n    with open(os.devnull) as held:\n        fcntl.flock(held, fcntl.LOCK_SH)",
    "starts-a-process": 'import subprocess\n    subprocess.run(["true"])',
    "forks": "child = os.fork()\n    if child == 0:\n        os._exit(0)\n    os.waitpid(child, 0)",
}
_CHANGES = ("os.mkdir", "os.rename", "os.remove", "os.rmdir", "os.link", "os.symlink", "os.truncate", "os.chmod", "os.utime", "os.mkfifo")
_STARTS = ("subprocess.Popen", "os.system", "os.posix_spawn", "os.exec", "os.fork", "os.forkpty")


@pytest.mark.parametrize("more", [None, *_DOES_MORE], ids=["as-shipped", *(f"seeded-a-copy-that-{name}" for name in _DOES_MORE)])
def test_the_script_only_reads(more, everything, tmp_path):
    scripts = _SCRIPTS
    if more is not None:
        scripts = _copy_of_scripts(tmp_path)
        with open(scripts / "lib" / "segment_summary.py", "a", encoding="utf-8") as module:
            module.write(f"\n\n_read_only = rendered\n\n\ndef rendered(summary):\n    import os\n    {_DOES_MORE[more]}\n    return _read_only(summary)\n")
    done, events = summary_records.told(scripts / "boundary_summary.py", cwd=everything.repo, log=tmp_path / "events")
    assert (done.returncode, done.stderr) == (0, "")
    found = [
        event
        for event, _path, writes in events
        if (event == "open" and writes) or event in (*_CHANGES, *_STARTS, "fcntl.flock", "fcntl.lockf", "shutil.copyfile")
    ]
    if more is None:
        assert found == []
    else:
        assert found, more


# ---------------------------------------------------------------------------
# What the kernel's own scripts wrote
# ---------------------------------------------------------------------------


def test_reads_what_the_scripts_wrote(launch_repository, tmp_path):
    """On a repository two launches, a remediation commit, a pin break and a re-arm left, started as a session and an
    operator start them, every section lists what they recorded, and no line is unreadable."""
    pinned = summary_records.filled(launch_repository, tmp_path)
    done = _start(pinned.script.with_name("boundary_summary.py"), cwd=pinned.repo, start=pinned.start, env=pinned.env)
    assert (done.returncode, done.stderr) == (0, "")
    told: dict[str, list[str]] = {}
    for line in done.stdout.splitlines():
        if line.startswith("### "):
            lines = told.setdefault(line[4:], [])
        elif line.startswith("- "):
            lines.append(line)
    pin, segment, history, log, breaks, paths, commits, passed = told.values()
    assert re.match(rf"- ucg_version: 9\.0\.0; pin_digest: [0-9a-f]{{64}}; segment: {pinned.segment}; written_at: 2\S+Z \[\S+, \S+\]$", pin[0])
    assert re.match(rf"- segment: {pinned.segment}; reason: boundary-re-pin; launched_at: 2\S+Z \[", segment[0])
    # The one approval saved since: neither the pin break nor the re-arm changed the list here.
    record = pinned.state_root / "segments" / pinned.segment / "segment.jsonl"
    settings_file = Path(os.path.realpath(pinned.repo)) / ".claude" / "settings.local.json"
    # And no story start, so no program-valued git key is new at one.
    tips = pinned.state_root / "tip" / f"{pinned.segment}.jsonl"
    assert segment[1:] == [_line(_added(summary_records.SAVED), record, settings_file), _line(_NO_NEW_KEY.format(pinned.segment), tips)]
    assert [re.match(r"- class: (\S+); reason: (\S+); ", line).groups() for line in history] == [
        ("launch", "boundary-re-pin"),
        ("ruling", "pin-break"),
        ("ruling", "hooks-rearmed"),
    ]
    assert [re.match(r"- entry: (\S+); ", line)[1] for line in log] == ["sample-decision", "sample-bare-decision"]
    digests = [re.search(r"old_pin_digest: ([0-9a-f]{64}); new_pin_digest: ([0-9a-f]{64}); ", line).groups() for line in breaks]
    assert [re.match(r"- entry: (\S+); reason: (\S+); ", line).groups() for line in breaks] == [("pin-break", "pin-break"), ("rearm", "hooks-rearmed")]
    assert digests[0][1] == digests[1][0] and digests[1][1] in pin[0]
    # The digest the pin break pinned over is the launch's, and each time is the one its script recorded.
    record = _lib("ucg_records").record_path("segment-record", pinned.repo / ".git", segment_id=pinned.segment, name="segment")
    held = [json.loads(line) for line in record.read_text(encoding="utf-8").splitlines()]
    assert digests[0][0] == next(entry["pin_digest"] for entry in held if entry["entry"] == "launch")
    times = [entry["written_at"] for entry in held if entry["entry"] in ("pin-break", "rearm")]
    assert [re.search(r"; written_at: (\S+); ", line)[1] for line in breaks] == times
    start, real = json.dumps(pinned.start), json.dumps(os.path.realpath(pinned.start))
    for line in breaks:
        assert f"old_start_path: {start}; old_real_path: {real}; new_start_path: {start}; new_real_path: {real}" in line
    gh = json.dumps(str(launch_repository.bin / "gh"))
    assert [line.partition("; since: ")[0] for line in paths] == [
        f"- field: gh; old: absent; new: {gh}",
        f"- field: gh_real_path; old: absent; new: {json.dumps(os.path.realpath(launch_repository.bin / 'gh'))}",
    ]
    assert all(f"; since: {pinned.first} [" in line for line in paths)
    [commit] = commits
    assert '"pytest.ini"' in commit and "branch: ultracode/epic-61; " in commit
    # The declaration was added by hand, which records no time.
    [untimed] = passed
    assert untimed.startswith(f"- no time was recorded: the declaration that opened {pinned.segment} was added to the step log by hand [")
    assert not [line for lines in told.values() for line in lines if "unreadable" in line or "n/a" in line]


# ---------------------------------------------------------------------------
# What the skill says
# ---------------------------------------------------------------------------


def test_the_skill_describes_the_summary():
    """The view of it, and each state a line can read, in the words the lines use."""
    text = " ".join(_SKILL.read_text(encoding="utf-8").split())
    assert "boundary summary" in text.partition(" --- ")[0]
    assert "| boundary summary | " in text
    assert "Every other row is copied from an artifact a model wrote" not in text
    module = _lib("segment_summary")
    said = text.partition("**The boundary summary describes the repository, not the run.**")[2].partition("**Escalations render")[0]
    assert re.findall(r"- `([^`]+)`: ", said) == [module.NOT_SHIPPED, module.UNREADABLE, module.NONE]
