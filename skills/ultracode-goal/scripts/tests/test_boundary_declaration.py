#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the boundary declaration: the step of `resolve_write.py` that ends the segment, and the launch that
consumes it.

- `test_only_declaration_records_boundary`: an install, an update, each kernel
  script that writes a segment's records and a story's end leave the segment
  records with the entries that act writes and no other, so with no `boundary`
  entry, and the declaration records exactly one.
- `test_no_new_command_or_flag`: the installer's subcommands are the baseline's,
  and preflight's flags are the baseline's and at most three more.
- `test_writes_summary_closing_and_end_record`: the four records of a
  declaration, in their order, and the step-log entry that names them.
- `test_stored_copy_written_once`: the stored summary stays as it is, and is not
  written anew, through each later step of the segment and the launch that ends
  it, after each of which the summary says something else.
- `test_new_segment_after_declaration`: the launch that consumes a declaration
  opens a segment of its own, and a re-arm's pin keeps the segment.
- `test_short_mark`: the count of gated stories against the segment's minimum.
- `test_undecidable_run_ended_at_next_launch`: the run-end entry of an open run
  whose liveness cannot be decided.
- `test_break_and_rearm_listed_at_launch_and_close`: every pin break and re-arm
  of the segment that ended, at the launch and at the close of the Epic.
- `test_a_declaration_cut_off_is_completed_by_a_repeat`: a stop at each write of
  a declaration, whole or part-way.

The tests after those are of the same parts, in this order: what the step
refuses, alone and two at a time, with the way out of each; what counts as a
gated story, and the minimum of the pinned release; the mark a launch puts on a
short segment that no declaration counted; the runs a launch leaves open, and a
launch cut off; the edges of the listing; a declaration made again after a
change; the end plan-row record's writer and its rows; a boundary pass that has
no duration; and what the skill says of the step.

`test_no_new_command_or_flag` and `test_new_segment_after_declaration` are of
what stays as it was, so they add the declaration by hand. A case whose id
starts with `seeded` runs on a copy with a fault put in, and the same check
reports that fault. Each call goes through the guard a segment launch armed,
below a process named `claude` the test starts (`launched_run.py`). Every name,
key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import itertools
import json
import os
import re
import shlex
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest

import baseline_record
import summary_records
from summary_records import FIRST, SECOND, THIRD
from launched_run import (
    _FIRST,
    _LATER,
    _OTHER_SESSION,
    _Pinned,
    _SCRIPTS,
    _SECOND,
    _THIRD,
    _append,
    _changed_files,
    _copy_of_scripts,
    _records,
    _run_ends,
    _time_in,
    _told,
)
from test_epic_close import _Closable
from test_pin_break import (
    _ASKED,
    _broken,
    _digest,
    _histories,
    _pins,
    _segment_file,
)
from test_rearm import _TYPED, _break, _rearm, _ucg_commands, _with_found, _without_run_values
from test_resolve_write import _by_hand, _declaration, _entries, _launches, _log, _write, launch_base
from test_segment_launch import _FRESH, _MAIN_GUARD, _install, _seeded_copy, _write_earlier_install

_ROOT = _SCRIPTS.parents[2]
_KIND = "boundary-declaration"
_ANSWER = "End the segment here.\n"
_ELSE = {"session_id": _OTHER_SESSION}
# One more story of the same Epic, for a segment that gates more than its minimum.
_FOURTH = "61-4-sample-story"


def _library():
    """The kernel's modules, loaded inside a test's body."""
    return summary_records.library()


def _common(pinned: _Pinned) -> str:
    return os.path.realpath(pinned.repo / ".git")


def _summary(pinned: _Pinned) -> dict:
    """What the summary's own module says of the repository now."""
    _records()
    from lib import segment_summary

    return segment_summary.of_repository(_common(pinned))


def _segment_log(pinned: _Pinned, name: str, segment: str | None = None) -> Path:
    """The log `name` in the folder of `segment`, the one launched when None."""
    return pinned.state_root / "segments" / (segment or pinned.segment) / f"{name}.jsonl"


def _tip_log(pinned: _Pinned, segment: str | None = None) -> Path:
    return pinned.state_root / "tip" / f"{segment or pinned.segment}.jsonl"


def _changed(pinned: _Closable, **fields) -> None:
    """Set `fields` in every launch entry and run record, as `_Closable.change` does, and those that tell the run's process
    in every story-start entry of each segment too, since a run is judged by the latest process it recorded, in whichever
    segment."""
    pinned.change(**fields)
    process = {name: fields[name] for name in ("pid", "start_time") if name in fields}
    for log in sorted(_tip_log(pinned).parent.glob("*.jsonl")):
        held = _entries(log)
        entries = [{**entry, **process} if entry["entry"] == "story-start" else entry for entry in held]
        if entries != held:
            log.write_text("".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8")


def _as_it_stands(path: Path) -> tuple[bytes, int, int]:
    """What the file at `path` holds, which file it is, and when it was last written: one that is written anew differs in
    one of the last two, also where it holds the same bytes."""
    status = path.stat()
    return path.read_bytes(), status.st_ino, status.st_mtime_ns


def _declared(pinned: _Pinned, answer: str = _ANSWER, **changed) -> dict:
    """What a declaration made through the step printed, which must be recorded."""
    done = pinned.launched(_write(pinned, answer, kind=_KIND, **changed)).done
    assert done.stderr == ""
    return json.loads(done.stdout)


def _boundaries(pinned: _Pinned) -> list[dict]:
    """Each boundary entry of any segment record that a step-log entry names."""
    lib, found = _library(), []
    for record in sorted((pinned.state_root / "segments").glob("*/segment.jsonl")):
        # Read as the kernel reads a record, whose last line a stopped call may have left cut.
        held = [entry for entry in lib.record_io.read_lines(record, schema=1) if entry["entry"] == "boundary"]
        found += lib.launch_steps.attested(_common(pinned), record, held)
    return found


def _written_boundaries(pinned: _Pinned) -> list[dict]:
    """Each boundary entry any segment record holds, whether a step-log entry names it or not."""
    records = sorted((pinned.state_root / "segments").glob("*/segment.jsonl"))
    return [entry for record in records for entry in _entries(record) if entry["entry"] == "boundary"]


def _rearmed(pinned: _Pinned, tmp_path: Path, *, another: bool = False) -> None:
    """A re-arm of the current segment that pins, by `rearm.py` beside the pinned scripts, after the hooks' form was
    changed; with `another`, after the interpreter the hooks start on was removed, on the other one there is."""
    fixture, env = pinned.fixture, _without_run_values(pinned.fixture.env)
    if another:
        env, _ = _with_found(fixture, tmp_path, env)
    _break(fixture, tmp_path, "start-path-gone" if another else "hook-command-not-in-the-kernel-start-form", pinned.start, _common(pinned))
    done = _rearm(fixture, script=pinned.script.with_name("rearm.py"), env=env, answer=_TYPED)
    assert done.returncode == 0, done.stderr
    pinned.start = json.loads(done.stdout)["rearmed"]["interpreter"]["start_path"]
    settings = json.loads((pinned.repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
    [pinned.hook] = _ucg_commands(settings, "PreToolUse", "guard_pretooluse.py")


def _gated(pinned: _Pinned, *stories: tuple[str, str], segment: str | None = None) -> None:
    """A closing entry in the tip record of `segment`, the one launched when None, for each story and outcome of
    `stories`, as the end of a run leaves one."""
    for index, (story, outcome) in enumerate(stories):
        told = {"story": story, "outcome": outcome, "reasons": ["Sample reason."]}
        run = f"epic-61-20260101T0000{index:02d}Z"
        closing = {"entry": "closing", "run_id": run, "story_outcome": told, "written_at": "2026-01-01T00:00:00Z"}
        _append(_tip_log(pinned, segment), closing)


# ---------------------------------------------------------------------------
# What records a boundary, and what does not
# ---------------------------------------------------------------------------


def _installs(pinned: _Closable, _tmp_path: Path) -> None:
    _install(pinned.fixture, _FRESH)


def _updates(pinned: _Closable, _tmp_path: Path) -> None:
    _install(pinned.fixture, {"_action": "update"})


def _launches_again(pinned: _Closable, _tmp_path: Path) -> None:
    _by_hand(pinned, json.dumps(_declaration(5)) + "\n")
    pinned.segment = _launches(pinned)["segment"]


def _ends_a_run(pinned: _Closable, _tmp_path: Path) -> None:
    pinned.launched(pinned.call(), pinned.end())


def _ends_a_story(pinned: _Closable, _tmp_path: Path) -> None:
    pinned.launched(pinned.call(), pinned.start_of(_FIRST), pinned.start_of(_SECOND), pinned.end())
    assert [entry["story_outcome"]["story"] for entry in _entries(_tip_log(pinned)) if entry.get("story_outcome")] == [_FIRST, _SECOND]


def _closes_an_epic(pinned: _Closable, _tmp_path: Path) -> None:
    pinned.launched(pinned.call(), pinned.close())
    assert pinned.closes()


def _commits_before_a_story(pinned: _Closable, _tmp_path: Path) -> None:
    pinned.launched(pinned.call(), pinned.remediate("Changed before the first story."))
    assert [entry["entry"] for entry in _entries(_tip_log(pinned))][-1] == "remediation"


_LAUNCH_KINDS = ["interpreter", "tool-paths", "workflow-values", "pin-write", "launch"]
# Each act that is no declaration: every kernel script that writes a segment's records or a run's end, and the installer;
# with the kinds of the entries it writes to a segment record, in order: the one there was, then the one it opens.
_ACTS = {
    "an-install": (_installs, []),
    "an-update": (_updates, []),
    "a-launch": (_launches_again, ["short-segment", *_LAUNCH_KINDS]),
    "a-pin-break": (lambda pinned, _tmp_path: _broken(pinned), ["pin-break", "pin-write", "pin-break-consumed"]),
    "a-re-arm": (_rearmed, ["rearm"]),
    "a-run-end": (_ends_a_run, []),
    "a-story-end": (_ends_a_story, []),
    "an-epic-close": (_closes_an_epic, []),
    "a-remediation-commit": (_commits_before_a_story, []),
}
# A story end that writes to the record of its segment as well, under another kind than a declaration's.
_MARKS_THE_SEGMENT = '''

_append_alone = append


def append(path, record, **options):
    """An invented fault."""
    _append_alone(path, record, **options)
    if record.get("story_outcome"):
        segment = Path(path).parent.parent / "segments" / Path(path).stem / "segment.jsonl"
        _append_alone(segment, {SCHEMA_KEY: 1, "entry": "segment-end", "declared_at": record["written_at"]})
'''


def _segment_kinds(pinned: _Pinned) -> list[str]:
    """The kind of each entry of every segment record, in order, the earliest segment's first."""
    return [entry["entry"] for record in sorted((pinned.state_root / "segments").glob("*/segment.jsonl")) for entry in _entries(record)]


@pytest.mark.parametrize("act", [*_ACTS, "seeded-a-story-end"])
def test_only_declaration_records_boundary(act, launch_repository, tmp_path):
    if act == "an-update":
        _write_earlier_install(launch_repository.repo)
    seeded, act = act.startswith("seeded-"), act.removeprefix("seeded-")
    scripts = _seeded_copy(tmp_path, "lib/record_io.py", _MARKS_THE_SEGMENT, wraps=("append",)).parent if seeded else _SCRIPTS
    pinned = _Closable(launch_repository, tmp_path, scripts)
    before, held = pinned.files(), _segment_kinds(pinned)
    assert held == _LAUNCH_KINDS
    acts, kinds = _ACTS[act]
    acts(pinned, tmp_path)
    assert pinned.files() != before, "the act changed nothing"
    if seeded:
        assert _segment_kinds(pinned) == [*held, "segment-end", "segment-end"] != [*held, *kinds]
        return
    assert _segment_kinds(pinned) == [*held, *kinds]
    assert _written_boundaries(pinned) == []
    assert not list((pinned.state_root / "segments").glob("*/boundary-summary.jsonl"))
    entry = _declared(pinned, **_ELSE)["entry"]
    [boundary] = _boundaries(pinned)
    assert _written_boundaries(pinned) == [boundary]
    assert boundary["segment"] == entry["segment"] == pinned.segment


# ---------------------------------------------------------------------------
# Unchanged: the installer's subcommands and preflight's flags
# ---------------------------------------------------------------------------

# The options beyond the baseline's that start no action on a segment.
_ALLOWED_FLAGS = {"--workflow-values", "--no-start", "--fix-round"}


def _surface_problems(root: Path) -> list[str]:
    """What the installer's subcommands and preflight's flags under `root` hold that the baseline record does not allow."""
    held = baseline_record.read_record(_ROOT / baseline_record.RECORD_PATH)["surfaces"]

    def read(path: str) -> str | None:
        file = root / path
        return file.read_text(encoding="utf-8") if file.is_file() else None

    commands = set(baseline_record.installer_commands(read(baseline_record.INSTALLER_CLI), read))
    flags = set(baseline_record.argparse_flags(read(baseline_record.PREFLIGHT), baseline_record.PREFLIGHT))
    before = set(held["installer_commands"]), set(held["preflight_check_flags"])
    problems = [f"a new subcommand: {name}" for name in sorted(commands - before[0])]
    problems += [f"a subcommand gone: {name}" for name in sorted(before[0] - commands)]
    problems += [f"a new flag: {name}" for name in sorted(flags - before[1] - _ALLOWED_FLAGS)]
    return problems + [f"a flag gone: {name}" for name in sorted(before[1] - flags)]


def _surface_copy(root: Path) -> Path:
    """A copy, under `root`, of the files the check reads."""
    for name in (baseline_record.INSTALLER_CLI, baseline_record.PREFLIGHT):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(_ROOT / name, root / name)
    shutil.copytree(_ROOT / baseline_record.INSTALLER_COMMANDS, root / baseline_record.INSTALLER_COMMANDS)
    return root


def _replaced(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, f"{path} no longer holds {old!r} once"
    path.write_text(text.replace(old, new), encoding="utf-8")


def _with_a_subcommand(root: Path) -> None:
    cli = root / baseline_record.INSTALLER_CLI
    _replaced(cli, "const updateCommand", "const declareCommand = require('./commands/sample-declare');\nconst updateCommand")
    _replaced(cli, "[installCommand, updateCommand,", "[installCommand, declareCommand, updateCommand,")
    command = root / baseline_record.INSTALLER_COMMANDS / "sample-declare.js"
    command.write_text("module.exports = { command: 'sample-declare', description: 'Sample words.' };\n", encoding="utf-8")


def _with_no_status(root: Path) -> None:
    _replaced(root / baseline_record.INSTALLER_CLI, "updateCommand, statusCommand,", "updateCommand,")


def _with_a_flag(root: Path) -> None:
    line = 'parser.add_argument("--project-root", required=True)\n'
    _replaced(root / baseline_record.PREFLIGHT, line, f'{line}    parser.add_argument("--declare-boundary", action="store_true")\n')


def _with_a_flag_gone(root: Path) -> None:
    _replaced(root / baseline_record.PREFLIGHT, 'add_argument("--project-root"', 'add_argument("project-root"')


_SURFACES = {
    "the-tree": (None, []),
    "seeded-a-new-subcommand": (_with_a_subcommand, ["a new subcommand: sample-declare"]),
    "seeded-a-subcommand-gone": (_with_no_status, ["a subcommand gone: status"]),
    "seeded-a-new-flag": (_with_a_flag, ["a new flag: --declare-boundary"]),
    "seeded-a-flag-gone": (_with_a_flag_gone, ["a flag gone: --project-root"]),
}


@pytest.mark.parametrize("case", list(_SURFACES))
def test_no_new_command_or_flag(case, tmp_path):
    edit, problems = _SURFACES[case]
    root = _ROOT
    if edit is not None:
        root = _surface_copy(tmp_path / "sample-copy")
        assert _surface_problems(root) == []
        edit(root)
    assert _surface_problems(root) == problems


# ---------------------------------------------------------------------------
# What the declaration writes
# ---------------------------------------------------------------------------


def _named(pinned: _Pinned, log: Path, entry: dict) -> dict:
    return {"record": log.relative_to(pinned.state_root).as_posix(), "sha256": _digest(entry)}


def _rows(pinned: _Closable) -> list[dict]:
    """The rows the sprint file `_Closable` writes holds of the Epic."""
    return [{"story": story, "status": "done"} for story in (_FIRST, _SECOND, _THIRD)]


def test_writes_summary_closing_and_end_record(launch_repository, tmp_path):
    # A pin of the release that first writes the records the summary reads, so its lines hold what they say.
    pinned = _Closable(launch_repository, tmp_path, summary_records.installed(launch_repository, "9.0.0"))
    pinned.launched(pinned.call(), pinned.start_of(_FIRST), pinned.end())
    call = _write(pinned, _ANSWER, kind=_KIND, **_ELSE)
    summary, held, files, before = _summary(pinned), pinned.closings(), pinned.files(), datetime.now(timezone.utc)
    done = pinned.launched(call).done
    logs = [_segment_log(pinned, "boundary-summary"), _segment_log(pinned, "plan-rows-end"), _tip_log(pinned), _segment_file(pinned)]
    stored, rows, closing, boundary = (_entries(log)[-1] for log in logs)
    common = {"schema": 1, "segment": pinned.segment}
    assert stored == {**common, "entry": "boundary-summary", "written_at": _time_in(stored, before), "summary": summary}
    # The launch, that no approval was saved since, and that no program-valued git key is new at the story start.
    assert [line["state"] for line in summary["lines"] if line["line"] == "segment"] == ["read", "none", "none"]
    written = {"entry": "plan-rows", "point": "end", "epic": "61", "rows": _rows(pinned), "written_by": _KIND}
    assert rows == {**common, **written, "written_at": _time_in(rows, before)}
    assert closing == {**common, "entry": "closing", "written_by": _KIND, "written_at": _time_in(closing, before)}
    minimum = {"gated_stories": 1, "minimum_gated_stories": 3, "short": True}
    assert boundary == {**common, "entry": "boundary", "declared_at": boundary["declared_at"], **minimum}
    _time_in({"written_at": boundary["declared_at"]}, before)
    [entry] = _entries(_log(pinned))
    assert entry == {
        **common,
        "entry": _KIND,
        "written_at": _time_in(entry, before),
        "session_id": _OTHER_SESSION,
        "records": [_named(pinned, log, record) for log, record in zip(logs, (stored, rows, closing, boundary))],
        "answer": _ANSWER,
    }
    assert json.loads(done.stdout) == {"entry": entry, "step_log": str(_log(pinned)), "boundary": boundary} and done.stderr == ""
    # One line in each log, and nothing else changed.
    assert [len(_entries(log)) for log in logs[:2]] == [1, 1] and len(pinned.closings()) == len(held) + 1
    made = [path for log in (*logs, _log(pinned)) for path in (str(log), f"{log}.lock")]
    folder = str(_log(pinned).parent)
    assert set(_changed_files(files, pinned.files(), pinned)) == {path for path in (*made, folder) if pinned.files().get(path) != files.get(path)}
    # The closing entry ends no story and gates none.
    records = _records()
    assert records.gated_stories(_common(pinned), pinned.segment) == {_FIRST: "advance"}
    [run] = records.run_records(_common(pinned))
    assert records.previous_story(records.run_entries(_common(pinned), run), "") is None


# Each later step of the segment a declaration closed, and the launch that ends it. After each of them, the refused one
# included, the summary says something else than the stored copy, which was taken before the declaration's own step-log
# entry was there to be listed.
_LATER_STEPS = {
    "another-decision": lambda pinned, _tmp_path: pinned.launched(_write(pinned, _ASKED, kind="pin-break-ruling")),
    "a-re-arm": _rearmed,
    "a-second-declaration": lambda pinned, _tmp_path: pinned.session(_write(pinned, _ANSWER, kind=_KIND)),
    "a-run": lambda pinned, _tmp_path: pinned.launched(pinned.call(), pinned.start_of(_FIRST), pinned.end()),
    "an-epic-close": lambda pinned, _tmp_path: pinned.launched(pinned.call(), pinned.close()),
    "a-remediation-commit": lambda pinned, _tmp_path: pinned.launched(pinned.call(), pinned.remediate("one")),
    "the-launch-that-ends-it": lambda pinned, _tmp_path: _launches(pinned),
}


@pytest.mark.parametrize("step", list(_LATER_STEPS))
def test_stored_copy_written_once(step, launch_repository, tmp_path):
    # A pin of the release that first writes the records the summary reads: before it, each line says so and stays.
    pinned = _Closable(launch_repository, tmp_path, summary_records.installed(launch_repository, "9.0.0"))
    summary = _summary(pinned)
    _declared(pinned)
    stored = _segment_log(pinned, "boundary-summary")
    held, files = _as_it_stands(stored), pinned.files()
    [entry] = _entries(stored)
    assert entry["summary"] == summary
    assert not os.path.realpath(stored).startswith(os.path.realpath(pinned.repo) + os.sep)
    _LATER_STEPS[step](pinned, tmp_path)
    assert pinned.files() != files, "the step changed nothing"
    assert _summary(pinned) != summary, "the summary still says what the stored copy holds"
    assert _as_it_stands(stored) == held


# ---------------------------------------------------------------------------
# Unchanged: the segment a launch opens, and the one a re-arm keeps
# ---------------------------------------------------------------------------

# A launch that keeps the segment id where a declaration is what it consumes.
_KEEPS_THE_ID = '''

_segment_after = new_segment_id


def new_segment_id(previous):
    """An invented fault: a declaration opens no segment of its own."""
    return _segment_after(previous) if previous is None else previous

'''
# A re-arm that pins another segment than the current one.
_PINS_ANOTHER = ("segment_id=segment, ucg_version=pin.get", 'segment_id="seg-20200101T000000Z", ucg_version=pin.get')


def _segments(pinned: _Pinned) -> list[str]:
    return sorted(path.name for path in (pinned.state_root / "segments").iterdir())


def _declaration_problems(pinned: _Pinned) -> list[str]:
    """What the launch that consumes a declaration shows wrong of the segment it opens."""
    before = _segments(pinned)
    held = _segment_file(pinned).read_bytes()
    _by_hand(pinned, json.dumps(_declaration(5)) + "\n")
    launch = _launches(pinned)
    assert launch["reason"] == "boundary-re-pin"
    problems = []
    if launch["segment"] in before:
        problems.append("the launch kept the segment id")
    if _segments(pinned) != sorted({*before, launch["segment"]}) or len(_segments(pinned)) != len(before) + 1:
        problems.append("the launch made no one segment record more")
    if [pin["segment"] for pin in _pins(pinned)] != [launch["segment"]] * 2:
        problems.append("the pin names another segment")
    # What the segment that ended held stays, whatever a launch adds after it.
    if not _segment_file(pinned).read_bytes().startswith(held):
        problems.append("the record of the segment that ended changed")
    launched = [entry["reason"] for entry in _entries(_segment_log(pinned, "segment", launch["segment"])) if entry["entry"] == "launch"]
    if launched != ["boundary-re-pin"]:
        problems.append(f"the new segment's record holds the launches {launched}")
    return problems


def _rearm_problems(pinned: _Pinned, tmp_path: Path) -> list[str]:
    """What a re-arm that pins shows wrong of the segment it keeps."""
    before = _segments(pinned)
    _rearmed(pinned, tmp_path)
    assert _entries(_histories(pinned)[1])[-1]["reason"] == "hooks-rearmed", "the re-arm wrote no pin"
    problems = [] if _segments(pinned) == before else ["the re-arm made a segment record"]
    return problems + ([] if [pin["segment"] for pin in _pins(pinned)] == [pinned.segment] * 2 else ["the pin names another segment"])


@pytest.mark.parametrize(
    "case", ["a-declaration", "a-re-arm", "seeded-the-id-kept-at-a-declaration", "seeded-another-id-at-a-re-arm"]
)
def test_new_segment_after_declaration(case, launch_repository, tmp_path):
    if case == "seeded-the-id-kept-at-a-declaration":
        script = _seeded_copy(tmp_path, "preflight_check.py", _KEEPS_THE_ID, wraps=("new_segment_id",), before=_MAIN_GUARD)
        problems = _declaration_problems(_Pinned(launch_repository, tmp_path, script.parent))
        assert {"the launch kept the segment id", "the launch made no one segment record more"} <= set(problems)
    elif case == "seeded-another-id-at-a-re-arm":
        scripts = _copy_of_scripts(tmp_path / "sample-skill-root")
        _replaced(scripts / "rearm.py", *_PINS_ANOTHER)
        assert _rearm_problems(_Pinned(launch_repository, tmp_path, scripts), tmp_path) == ["the pin names another segment"]
    elif case == "a-re-arm":
        assert _rearm_problems(_Pinned(launch_repository, tmp_path), tmp_path) == []
    else:
        assert _declaration_problems(_Pinned(launch_repository, tmp_path)) == []


# ---------------------------------------------------------------------------
# The count of gated stories, and the `short` mark
# ---------------------------------------------------------------------------

# The gated stories of a segment by their outcomes, how many of them count, and whether the segment is short of the three
# release 9.0.0 asks for.
_COUNTS = {
    "none-gated": ((), 0, True),
    "one-below-the-minimum": (((_FIRST, "advance"), (_SECOND, "defer")), 2, True),
    "exactly-the-minimum": (((_FIRST, "advance"), (_SECOND, "defer"), (_THIRD, "reloop")), 3, False),
    "one-above-the-minimum": (tuple((story, "advance") for story in (_FIRST, _SECOND, _THIRD, _FOURTH)), 4, False),
    "one-story-gated-twice": (((_FIRST, "reloop"), (_SECOND, "advance"), (_FIRST, "advance")), 2, True),
    "one-outcome-that-is-no-gates": (((_FIRST, "advance"), (_SECOND, "unreadable"), (_THIRD, "advance")), 2, True),
}


@pytest.mark.parametrize("case", list(_COUNTS))
def test_short_mark(case, launch_repository, tmp_path):
    stories, count, short = _COUNTS[case]
    pinned = _Pinned(launch_repository, tmp_path, summary_records.installed(launch_repository, "9.0.0"))
    _gated(pinned, *stories)
    printed = _declared(pinned)
    [boundary] = _boundaries(pinned)
    held = {key: boundary[key] for key in ("gated_stories", "minimum_gated_stories", "short") if key in boundary}
    assert held == {"gated_stories": count, "minimum_gated_stories": 3, **({"short": True} if short else {})}
    # The operator is told, and the launch that ends the segment adds no mark of its own to it.
    assert printed["boundary"] == boundary
    record = _segment_file(pinned).read_bytes()
    _launches(pinned)
    assert _segment_file(pinned).read_bytes() == record


# ---------------------------------------------------------------------------
# The open runs the consuming launch ends
# ---------------------------------------------------------------------------

# Each open run whose liveness cannot be decided: whether it started a story, what the test changes of its launch entry and
# its record, and the reason its end carries.
_UNDECIDABLE = {
    "a-run-in-a-story": (True, {"pid": 0}, "session-gone"),
    "a-run-with-no-story": (False, {"pid": 0}, "session-gone"),
    "a-run-whose-record-differs": (True, {"pid": None, "record": False}, "record-changed"),
}


@pytest.mark.parametrize("how", ["declared-through-the-step", "declared-by-hand", "declared-a-segment-later"])
@pytest.mark.parametrize("case", list(_UNDECIDABLE))
def test_undecidable_run_ended_at_next_launch(case, how, launch_repository, tmp_path):
    started, changed, reason = _UNDECIDABLE[case]
    pinned = _Closable(launch_repository, tmp_path)
    pinned.launched(pinned.call(), *([pinned.start_of(_SECOND)] if started else []))
    [run] = pinned.records().values()
    _changed(pinned, **changed)
    second = None
    if how == "declared-a-segment-later":
        # The launch that consumes a ruling leaves the run open, so the one after it ends a run of an earlier segment.
        _ended_by_a_ruling(pinned)
        second = _launches(pinned)["segment"]
        assert second != pinned.segment
    if how == "declared-through-the-step":
        _declared(pinned, **_ELSE)
    else:
        _by_hand(pinned, json.dumps(_declaration(5)) + "\n")
    before, held = datetime.now(timezone.utc), pinned.closings()
    assert _run_ends(pinned.chain()) == []
    done = pinned.fixture.run(script=pinned.script.with_name("preflight_check.py"), kernel_form=True)
    assert done.returncode == 0, done.stderr
    launch = json.loads(done.stdout)["launch"]
    end = pinned.chain()[-1]
    told = {"schema": 1, "entry": "run-end", "run_id": run["run_id"], "reason": reason}
    assert end == {**told, "written_at": _time_in(end, before)} and _run_ends(pinned.chain()) == [(run["run_id"], reason)]
    [line] = done.stderr.splitlines()
    assert run["run_id"] in line and f"`{reason}`" in line
    # Its last story's outcome is recorded in the segment the story was started in, and nowhere else.
    closings = pinned.closings()[len(held) :]
    outcome = "advance" if reason == "session-gone" else "unreadable"
    assert [(*_told(closing), closing["reason"]) for closing in closings] == ([(run["run_id"], _SECOND, outcome, reason)] if started else [])
    assert pinned.closings(launch["segment"]) == []
    if second is not None:
        assert pinned.closings(second) == [] and [mark["gated_stories"] for mark in _marks(pinned, second)] == [0]


# ---------------------------------------------------------------------------
# The listing of the pin breaks and re-arms
# ---------------------------------------------------------------------------


_INTERPRETER = ("start_path", "real_path")


def _listed(pinned: _Pinned) -> list[dict]:
    """The items the pin breaks and re-arms of the current segment make, from the records they left: the interpreter paths
    the segment's record held before each one, and the ones its own entry holds."""
    rulings = {_digest(entry): entry for entry in _entries(_histories(pinned)[0])}
    items, held = [], {}
    for entry in _entries(_segment_file(pinned)):
        own = {field: entry[field] for field in _INTERPRETER if field in entry}
        if entry["entry"] in ("pin-break", "rearm"):
            [ruling] = [rulings[digest] for digest in entry["pin_history_hashes"]]
            item = {"segment": pinned.segment, "entry": entry["entry"]}
            item.update({key: ruling[key] for key in ("reason", "written_at", "old_pin_digest", "new_pin_digest")})
            item.update({f"old_{field}": value for field, value in held.items()})
            items.append({**item, **{f"new_{field}": value for field, value in own.items()}})
        held.update(own)
    return items


@pytest.mark.parametrize("where", ["at-the-launch", "at-a-close", "at-a-refused-close"])
def test_break_and_rearm_listed_at_launch_and_close(where, launch_repository, tmp_path):
    pinned = _Closable(launch_repository, tmp_path)
    old = _pins(pinned)[0]["pin_digest"]
    _broken(pinned)
    _rearmed(pinned, tmp_path, another=True)
    expected = _listed(pinned)
    assert [item["reason"] for item in expected] == ["pin-break", "interpreter-gone"]
    assert expected[1]["old_start_path"] != expected[1]["new_start_path"] == pinned.start
    assert expected[0]["old_pin_digest"] == old and expected[0]["new_pin_digest"] == expected[1]["old_pin_digest"]
    assert expected[1]["new_pin_digest"] == _pins(pinned)[0]["pin_digest"]
    if where == "at-the-launch":
        _declared(pinned)
        listed = _launches(pinned)["breaks_and_rearms"]
    else:
        if where == "at-a-refused-close":
            pinned.sprint(third="in-progress")
        printed, done = pinned.tried(pinned.call(), pinned.close())
        assert printed[-1]["epic_close"]["closed"] is (where == "at-a-close"), done.stderr
        listed = printed[-1]["epic_close"]["breaks_and_rearms"]
    assert [{key: item[key] for key in expected[0]} for item in listed] == expected


# ---------------------------------------------------------------------------
# A declaration cut off between its writes
# ---------------------------------------------------------------------------

# An append that stops its process: after the nth append of the process, or part-way through it, as SAMPLE_STOP says.
_STOPS_AN_APPEND = '''

_append_whole = append
_appends_made = []


def append(path, record, **options):
    """An invented stop: the process ends at the append SAMPLE_STOP names, whole or part-way through its line."""
    number, _, how = os.environ.get("SAMPLE_STOP", "").partition(" ")
    _appends_made.append(path)
    if how == "part" and str(len(_appends_made)) == number:
        with open(path, "ab") as log:
            log.write(encode_line(record)[:-9])
        os._exit(9)
    _append_whole(path, record, **options)
    if how == "whole" and str(len(_appends_made)) == number:
        os._exit(9)
'''
_WRITES = ("the-stored-summary", "the-end-plan-row-record", "the-closing-entry", "the-boundary-entry", "the-step-log-entry")
_CUTS = {
    **{f"after-{name}": f"{index} whole" for index, name in enumerate(_WRITES[:-1], start=1)},
    **{f"part-way-through-{name}": f"{index} part" for index, name in enumerate(_WRITES, start=1)},
}


def _stops_an_append(scripts: Path) -> None:
    """Have the record writer of the copy `scripts` stop its process at the append SAMPLE_STOP names."""
    with open(scripts / "lib" / "record_io.py", "a", encoding="utf-8") as module:
        module.write(_STOPS_AN_APPEND)


def _with_stops(root: Path) -> Path:
    """A copy of the scripts whose record writer stops so."""
    scripts = _copy_of_scripts(root / "sample-skill-root")
    _stops_an_append(scripts)
    return scripts


def _cut_off(pinned: _Pinned, stop: str) -> None:
    """A declaration whose process stops where `stop` says."""
    env = pinned.env
    pinned.env = dict(env, SAMPLE_STOP=stop)
    try:
        done = pinned.session(_write(pinned, _ANSWER, kind=_KIND)).done
    finally:
        pinned.env = env
    assert (done.returncode, done.stdout, done.stderr) == (9, "", "")


@pytest.mark.parametrize("cut", list(_CUTS))
def test_a_declaration_cut_off_is_completed_by_a_repeat(cut, launch_repository, tmp_path):
    pinned = _Closable(launch_repository, tmp_path, summary_records.installed(launch_repository, "9.0.0", _stops_an_append))
    _cut_off(pinned, _CUTS[cut])
    logs = [_segment_log(pinned, "boundary-summary"), _segment_log(pinned, "plan-rows-end"), _tip_log(pinned)]
    number, _, how = _CUTS[cut].partition(" ")
    whole = int(number) if how == "whole" else int(number) - 1
    if cut != "part-way-through-the-step-log-entry":
        # Nothing it left counts: no boundary is recorded, and no launch is due.
        assert _boundaries(pinned) == [] and _entries(_log(pinned)) == []
    left = [_as_it_stands(log) for log in logs[:whole]]
    printed = json.loads(pinned.launched(_write(pinned, _ANSWER, kind=_KIND)).done.stdout)
    # What the cut-off call wrote whole is used again as it stands.
    assert [_as_it_stands(log) for log in logs[:whole]] == left
    # The last line of the step log is the one entry of a decision there.
    assert [line for line in map(json.loads, _log(pinned).read_bytes().splitlines()[-1:])] == [printed["entry"]]
    assert _library().launch_steps.step_log_entries(_common(pinned)) == [printed["entry"]]
    stored, rows, closing = (json.loads(log.read_bytes().splitlines()[-1]) for log in logs)
    names = [_named(pinned, log, record) for log, record in zip(logs, (stored, rows, closing))]
    assert printed["entry"]["records"] == [*names, _named(pinned, _segment_file(pinned), printed["boundary"])]
    assert (stored["entry"], rows["entry"], closing["entry"]) == ("boundary-summary", "plan-rows", "closing")
    assert [line["state"] for line in stored["summary"]["lines"] if line["line"] == "segment"] == ["read", "none", "none"]
    assert _boundaries(pinned) == [printed["boundary"]]
    # The next launch consumes that one decision.
    launched = pinned.fixture.run(script=pinned.script.with_name("preflight_check.py"), kernel_form=True)
    assert launched.returncode == 0, launched.stderr
    launch = json.loads(launched.stdout)["launch"]
    assert (launch["reason"], launch["consumed"]) == ("boundary-re-pin", [_digest(printed["entry"])])


# ---------------------------------------------------------------------------
# A declaration that is refused
# ---------------------------------------------------------------------------

_SPENT = "Do not make the same call again"
_OPENING = "UltraCode-Goal: resolve_write.py recorded no decision: "


def _refused(pinned: _Pinned, **changed) -> str:
    """The one line on stderr of a declaration the step refuses, which leaves every file as it was."""
    call = _write(pinned, _ANSWER, kind=_KIND, **{**_ELSE, **changed})
    files = pinned.files()
    done = pinned.session(call).done
    assert (done.returncode, done.stdout) == (1, ""), (done.stdout, done.stderr)
    assert _changed_files(files, pinned.files(), pinned) == []
    [line] = done.stderr.splitlines()
    assert line.startswith(_OPENING) and (_SPENT in line) is not line.endswith("make the same call again.")
    return line


def _put_back(path: Path, change) -> object:
    """Change the file at `path`; the act that puts it back."""
    held = path.read_bytes()
    change(path)

    def mend(_pinned: _Pinned) -> None:
        if os.path.lexists(path):
            path.unlink()
        path.write_bytes(held)

    return mend


def _spoilt(path: Path) -> None:
    """A line no reader takes, before the last whole one."""
    path.write_text("sample\n" + path.read_text(encoding="utf-8"), encoding="utf-8")


def _with_no_opening(path: Path) -> None:
    path.write_text('{"schema": 1, "entry": "sample-entry"}\n' + path.read_text(encoding="utf-8"), encoding="utf-8")


def _with_no_epic(path: Path) -> None:
    [entry] = _entries(path)
    path.write_text(json.dumps({key: value for key, value in entry.items() if key != "epic"}) + "\n", encoding="utf-8")


def _later_segment(pinned: _Pinned) -> Path:
    """The record of a segment a day after the current one, as a launch stopped after its first write leaves it."""
    lines = _segment_file(pinned).read_text(encoding="utf-8").splitlines(keepends=True)
    record = _segment_log(pinned, "segment", _LATER)
    record.parent.mkdir()
    record.write_text("".join(line for line in lines if json.loads(line)["entry"] in ("interpreter", "tool-paths", "workflow-values")), encoding="utf-8")
    return record


def _opens_the_next(pinned: _Pinned) -> None:
    """The launch that is due, after which the current segment is the one it opened."""
    segment = _launches(pinned)["segment"]
    assert segment != pinned.segment
    pinned.segment = segment


def _declared_and_waiting(pinned: _Pinned):
    _declared(pinned, **_ELSE)
    return _opens_the_next


def _declared_by_hand(pinned: _Pinned):
    _by_hand(pinned, json.dumps(_declaration(5)) + "\n")
    return _opens_the_next


def _half_made(pinned: _Pinned):
    _later_segment(pinned)
    return _opens_the_next


def _live_process() -> dict:
    """The process id and the start time of the process this test runs in, which is live."""
    found = _records().process_entry(os.getpid())
    return {"pid": found.pid, "start_time": found.start_time}


def _another_in_mid_story(pinned: _Closable):
    """A run of another session, its process live, whose story has no outcome on record. Its session is closed then."""
    pinned.launched(pinned.call(), pinned.start_of(_SECOND))
    [run] = pinned.records().values()
    _changed(pinned, **_live_process())
    return lambda _pinned: _changed(pinned, pid=run["pid"], start_time=run["start_time"])


def _another_resumed_in_mid_story(pinned: _Closable):
    """The same, the session having started the story in a new process once the one that launched the run was gone."""
    leads_out = _another_in_mid_story(pinned)
    pinned.change(pid=2**31 - 1, start_time=1)
    return leads_out


# Each state the step refuses a declaration in: what brings it about, which returns the act that leads out of it, and what
# the refusal says of it.
_STATES = {
    "a-declaration-that-waits": (_declared_and_waiting, "no launch has consumed it. The way out: run the segment launch, preflight_check.py"),
    "a-declaration-added-by-hand": (_declared_by_hand, "a boundary declaration made at 2026-01-02T03:04:05Z stands in the step log"),
    "a-launch-that-did-not-complete": (_half_made, f"the launch of the segment {_LATER} did not complete, so there is none to end"),
    "another-run-in-a-story": (_another_in_mid_story, f"is in the middle of the story {_SECOND}, and the declaration would end the segment under it"),
    "a-resumed-run-in-a-story": (_another_resumed_in_mid_story, f"is in the middle of the story {_SECOND}, and the declaration would end the segment under it"),
    "no-tip-record": (lambda p: _put_back(_tip_log(p), Path.unlink), "{tip}, is lost: it is gone"),
    "an-empty-tip-record": (lambda p: _put_back(_tip_log(p), lambda path: path.write_bytes(b"")), "{tip}, is lost: it holds no entry"),
    "a-tip-record-that-does-not-read": (lambda p: _put_back(_tip_log(p), _spoilt), "{tip}, is lost: line 1"),
    "a-tip-record-with-no-opening-entry": (lambda p: _put_back(_tip_log(p), _with_no_opening), "{tip}, is lost: it does not open with"),
    "no-launch-plan-rows": (lambda p: _put_back(_segment_log(p, "plan-rows-launch"), Path.unlink), "{rows}: it is absent"),
    "launch-plan-rows-that-do-not-read": (lambda p: _put_back(_segment_log(p, "plan-rows-launch"), _spoilt), "{rows}: line 1"),
    "launch-plan-rows-of-no-epic": (lambda p: _put_back(_segment_log(p, "plan-rows-launch"), _with_no_epic), "{rows}: its last entry names no Epic"),
}
_WAITS = ("a-declaration-that-waits", "a-declaration-added-by-hand", "a-launch-that-did-not-complete")
_ROWS = [state for state, (_brings, said) in _STATES.items() if said.startswith("{rows}")]
_TIPS = [state for state, (_brings, said) in _STATES.items() if said.startswith("{tip}")]
_BUSY = ("another-run-in-a-story", "a-resumed-run-in-a-story")


@pytest.mark.parametrize("state", list(_STATES))
def test_a_declaration_refused_and_its_way_out(state, launch_repository, tmp_path):
    pinned = _Closable(launch_repository, tmp_path)
    brings, said = _STATES[state]
    leads_out = brings(pinned)
    line = _refused(pinned)
    assert said.format(tip=_tip_log(pinned), rows=_segment_log(pinned, "plan-rows-launch")) in line
    assert (_SPENT in line) is ("The way out: run the segment launch, preflight_check.py" in line) is (state in _WAITS)
    if state in _TIPS:
        # The step of the tip ruling writes that record anew, so nothing is added by hand.
        assert ". The way out: a tip ruling in `/ucg-resolve`, by which" in line and "the operator appends" not in line
    if state in _ROWS:
        # Where the lines are lost, the line the operator adds ends the segment in place of the call.
        assert "put its lines back as UCG wrote them, outside the session, or, where they are lost, this step cannot write the entry" in line
        assert "so in place of this call the operator appends" in line
        assert '"entry": "boundary-declaration"' in line and str(_log(pinned)) in line
    if state in _BUSY:
        [run] = pinned.records().values()
        assert f"the run {run['run_id']} of the session {run['session_id']} " in line
        ends = shlex.join([pinned.start, "-I", "-S", "-B", str(pinned.script.with_name("run_launch.py")), "--end"])
        assert f"let that session finish the story and end its run with `{ends}`, or close that session" in line
    leads_out(pinned)
    entry = _declared(pinned, **_ELSE)["entry"]
    assert entry["segment"] == pinned.segment and len(_boundaries(pinned)) == (2 if state == "a-declaration-that-waits" else 1)


def test_a_declaration_that_waits_with_no_time(launch_repository, tmp_path):
    pinned = _Closable(launch_repository, tmp_path)
    _by_hand(pinned, '{"schema": 1, "entry": "boundary-declaration"}\n')
    assert "a boundary declaration made at a time its entry does not give stands in the step log" in _refused(pinned)


def test_a_pin_that_names_no_segment_holds_nothing_up(launch_repository, tmp_path, monkeypatch):
    """The pin's segment is asked only for a later one than the current: a value that is no segment id is none."""
    pinned = _Closable(launch_repository, tmp_path)
    for value in ("tip", 9):
        for path in (pinned.copies / "pin.json", pinned.state_root / "pin" / "pin.json"):
            held = json.loads(path.read_text(encoding="utf-8"))
            path.write_text(json.dumps({**held, "segment": value}), encoding="utf-8")
        assert _asked_directly(pinned, monkeypatch)[0] == pinned.segment


def test_a_refused_declaration_names_the_piece_the_step_log_ended_in(launch_repository, tmp_path):
    """The step log's end is closed before the declaration is judged, since the summary it stores quotes that log."""
    pinned = _Closable(launch_repository, tmp_path)
    mend = _put_back(_tip_log(pinned), Path.unlink)
    _by_hand(pinned, '{"schema": 1, "entry": "pin-br')
    done = pinned.session(_write(pinned, _ANSWER, kind=_KIND, **_ELSE)).done
    assert (done.returncode, done.stdout) == (1, "") and f"{_tip_log(pinned)}, is lost: it is gone" in done.stderr
    held = _log(pinned).read_bytes()
    assert set(json.loads(held.splitlines()[-1])) == {"schema", "cut_line"} and _written_boundaries(pinned) == []
    mend(pinned)
    entry = json.loads(pinned.launched(_write(pinned, _ANSWER, kind=_KIND, **_ELSE)).done.stdout)["entry"]
    assert _log(pinned).read_bytes().startswith(held) and _library().launch_steps.step_log_entries(_common(pinned)) == [entry]


def _of_two_files(first: str, second: str) -> bool:
    """Whether the two states can hold at once: no two of them are of one file."""
    return _STATES[first][1].partition(":")[0] != _STATES[second][1].partition(":")[0]


# Each two of those states that can hold at once, the declaration of each kind taken once.
_PAIRS = [pair for pair in itertools.combinations([state for state in list(_STATES)[1:] if state != _BUSY[1]], 2) if _of_two_files(*pair)]


@pytest.mark.parametrize("first, second", _PAIRS)
def test_two_refusals_at_once_lead_on(first, second, launch_repository, tmp_path):
    """Each refusal met on the way is one of the two states' own, and its way out leads to the other one or to the
    record."""
    pinned = _Closable(launch_repository, tmp_path)
    segment = pinned.segment
    # The run comes first: no session launches one beside a record that is lost.
    brought = {state: _STATES[state][0](pinned) for state in sorted((first, second), key=lambda state: state != "another-run-in-a-story")}
    for _ in range(3):
        call = _write(pinned, _ANSWER, kind=_KIND, **_ELSE)
        done = pinned.session(call).done
        if done.returncode == 0:
            break
        paths = {"tip": _tip_log(pinned, segment), "rows": _segment_log(pinned, "plan-rows-launch", segment)}
        met = [state for state in brought if _STATES[state][1].format(**paths) in done.stderr]
        assert len(met) == 1, done.stderr
        lead = brought.pop(met[0])
        if met[0] in _WAITS:
            launches = lambda: pinned.fixture.run(script=pinned.script.with_name("preflight_check.py"), kernel_form=True)  # noqa: E731
            done = launches()
            if done.returncode != 0:
                # The launch plan rows are a pinned input, which a launch no decision asked for holds to: it names them, and
                # goes through once they are put back.
                assert met == ["a-launch-that-did-not-complete"] and "(`plan-row-record`)" in done.stderr
                [mend] = brought.values()
                mend(pinned)
                done = launches()
            assert done.returncode == 0, done.stderr
            pinned.segment = json.loads(done.stdout)["launch"]["segment"]
        else:
            lead(pinned)
    assert _entries(_log(pinned))[-1]["segment"] == pinned.segment


# Each other state in which the call goes through beside a run of another session.
_BESIDE_A_RUN = {
    "a-live-run-with-no-story": (False, {}),
    "a-run-in-a-story-whose-process-is-gone": (True, None),
    "a-run-in-a-story-whose-process-cannot-be-told": (True, {"pid": 0}),
    "a-live-run-the-caller-is-the-session-of": (True, {"session_id": _OTHER_SESSION}),
    "a-live-run-whose-story-has-its-outcome": (True, {}),
    "a-run-in-a-story-whose-latest-process-is-gone": (True, {}),
    "a-run-in-a-story-whose-process-launched-another-since": (True, {}),
}


@pytest.mark.parametrize("case", list(_BESIDE_A_RUN))
def test_a_declaration_goes_through_beside_a_run(case, launch_repository, tmp_path, monkeypatch):
    started, changed = _BESIDE_A_RUN[case]
    pinned = _Closable(launch_repository, tmp_path)
    pinned.launched(pinned.call(), *([pinned.start_of(_SECOND)] if started else []))
    [run] = pinned.records().values()
    if changed is not None:
        _changed(pinned, **{**_live_process(), **changed})
    if case == "a-run-in-a-story-whose-latest-process-is-gone":
        # The process that launched the run lives on; the one its session was resumed in, and started the story in, does not.
        _changed(pinned, pid=2**31 - 1, start_time=1)
        pinned.change(**_live_process())
    if case == "a-run-in-a-story-whose-process-launched-another-since":
        later = {"run_id": "epic-61-29990101T000000Z", "written_at": "2999-01-01T00:00:00Z"}
        (pinned.runs / f"{later['run_id']}.json").write_text(json.dumps({**next(iter(pinned.records().values())), **later}), encoding="utf-8")
        _append(pinned.chain_file, {**pinned.chain()[0], **later})
    if case == "a-live-run-whose-story-has-its-outcome":
        _append(_tip_log(pinned), {"entry": "closing", "run_id": run["run_id"], "story_outcome": {"story": _SECOND, "outcome": "advance"}})
    chain = pinned.chain()
    segment, written = _asked_directly(pinned, monkeypatch)
    assert segment == pinned.segment and [record.entry["entry"] for record in written] == ["boundary-summary", "plan-rows", "closing", "boundary"]
    if case != "a-live-run-the-caller-is-the-session-of":
        _declared(pinned, **_ELSE)
        assert len(_boundaries(pinned)) == 1
    assert pinned.chain() == chain


def _more_runs(pinned: _Closable, stories: dict[str, str | None]) -> list[str]:
    """An open run of a live process for each of `stories`, by its id's last digit, in order, each with that story started
    and no outcome of it on record, or with none started: written as a run that is ended by now wrote its own."""
    pinned.launched(pinned.call(), pinned.start_of(_FIRST), pinned.end())
    [ended] = pinned.records().values()
    [opened] = [entry for entry in pinned.chain() if entry["entry"] == "run-launch"]
    [started] = [entry for entry in _entries(_tip_log(pinned)) if entry["entry"] == "story-start"]
    runs = []
    for digit, story in stories.items():
        runs.append(f"epic-61-20260101T00000{digit}Z")
        own = {"run_id": runs[-1], **_live_process()}
        (pinned.runs / f"{runs[-1]}.json").write_text(json.dumps({**ended, **own}), encoding="utf-8")
        _append(pinned.chain_file, {**opened, **own})
        if story is not None:
            _append(_tip_log(pinned), {**started, "run_id": runs[-1], "story": story, **_live_process()})
    return runs


@pytest.mark.parametrize("busy", [("1",), ("2",), ("1", "2")])
def test_each_run_in_mid_story_is_named(busy, launch_repository, tmp_path):
    """Beside another open run, launched before it or after it."""
    pinned = _Closable(launch_repository, tmp_path)
    stories = {"1": _SECOND, "2": _THIRD}
    runs = _more_runs(pinned, {digit: story if digit in busy else None for digit, story in stories.items()})
    line = _refused(pinned)
    said = [f"the run {run} " in line and f"is in the middle of the story {story}" in line for run, story in zip(runs, stories.values())]
    assert said == [digit in busy for digit in stories]


def _asked_directly(pinned: _Pinned, monkeypatch, *, by_the_step: bool = False):
    """What `lib/boundary.py` gives a session of no run for a declaration, or the function of its step in
    `resolve_write.py`, asked in this process, within a time no wait on a pipe keeps. The scripts it calls are loaded from
    the tests' own folder first."""
    _library()
    import gate_eval  # noqa: F401, PLC0415
    import preflight_check  # noqa: F401, PLC0415
    import resolve_write  # noqa: PLC0415
    import run_launch  # noqa: F401, PLC0415
    from lib import boundary  # noqa: PLC0415

    monkeypatch.setenv("ULTRACODE_STATE_ROOT", launch_base(pinned))
    with monkeypatch.context() as inside, summary_records.within(20):
        inside.chdir(pinned.repo)
        if by_the_step:
            return resolve_write._boundary(resolve_write.Call(Path(_common(pinned)), _OTHER_SESSION, _ANSWER))
        return boundary.declaration(Path(_common(pinned)), _OTHER_SESSION)


def _with_an_earlier_run(pinned: _Closable) -> dict:
    """A run whose process is gone, with a story started; its record."""
    pinned.launched(pinned.call(), pinned.start_of(_SECOND))
    [run] = pinned.records().values()
    return run


def _of_the_earlier_segment(pinned: _Closable, path) -> Path:
    """A file of the segment before the current one."""
    earlier = path(pinned)
    _by_hand(pinned, json.dumps(_declaration(5)) + "\n")
    _opens_the_next(pinned)
    return earlier


# Each file a declaration reads or writes, and how the test finds it once the repository holds it.
_READ = {
    "the-step-log": lambda p: _by_hand(p, json.dumps({"schema": 1, "entry": "sample-decision"}) + "\n") or _log(p),
    "the-segment-record": _segment_file,
    "an-earlier-segments-record": lambda p: _of_the_earlier_segment(p, _segment_file),
    "the-tip-record": _tip_log,
    "an-earlier-tip-record": lambda p: _of_the_earlier_segment(p, _tip_log),
    "the-launch-plan-rows": lambda p: _segment_log(p, "plan-rows-launch"),
    "the-run-history-chain": lambda p: _with_an_earlier_run(p) and p.chain_file,
    "the-record-of-an-open-run": lambda p: p.runs / f"{_with_an_earlier_run(p)['run_id']}.json",
    "the-log-of-the-stored-summary": lambda p: _segment_log(p, "boundary-summary"),
    "the-log-of-the-end-plan-rows": lambda p: _segment_log(p, "plan-rows-end"),
}


@pytest.mark.parametrize("which", list(_READ))
def test_a_declaration_waits_on_no_pipe(which, launch_repository, tmp_path, monkeypatch):
    pinned = _Closable(launch_repository, tmp_path)
    path = _READ[which](pinned)
    held = path.read_bytes() if path.exists() else None
    if held is not None:
        path.unlink()
    os.mkfifo(path)
    # A pipe in the place of the tip record is a record that is lost, whose way out is the tip ruling.
    said = "is lost: it is no regular file. The way out: a tip ruling" if which == "the-tip-record" else "it is no regular file; move it aside"
    with pytest.raises(Exception, match=said) as refused:
        _asked_directly(pinned, monkeypatch, by_the_step=True)
    assert str(path) in str(refused.value)
    # The twin: a file in the place of the pipe, and the same call gives the records.
    path.unlink()
    if held is not None:
        path.write_bytes(held)
    assert _asked_directly(pinned, monkeypatch, by_the_step=True).fields == {"segment": pinned.segment}


# Each record that does not read which the guard, or the start form, keeps the call from reaching: the refusal is the
# library's own.
_UNREAD = {
    "a-later-segments-record": (lambda p: _put_back(_later_segment(p), _spoilt), f"segments/{_LATER}/segment.jsonl: line 1"),
    "an-earlier-segments-record": (lambda p: _put_back(_of_the_earlier_segment(p, _segment_file), _spoilt), "segment.jsonl: line 1"),
    "the-record-of-the-segment-the-pin-names": (lambda p: _put_back(_segment_file(p), _spoilt), "segment.jsonl: line 1"),
    "no-record-of-the-segment-the-pin-names": (lambda p: _put_back(_segment_file(p), Path.unlink), "it is absent, and the pin names its segment"),
    "the-run-history-chain": (lambda p: _with_an_earlier_run(p) and _put_back(p.chain_file, _spoilt), "run-history.jsonl: line 1"),
    "a-launch-entry-of-no-run": (
        lambda p: _with_an_earlier_run(p) and _put_back(p.chain_file, lambda path: _replaced(path, '"run_id":"epic-', '"run_id":"/epic-')),
        "run-history.jsonl: the launch entry of an open run names no run or no segment",
    ),
    "a-launch-entry-of-no-segment": (
        lambda p: _with_an_earlier_run(p) and _put_back(p.chain_file, lambda path: _replaced(path, '"segment":', '"sample":')),
        "run-history.jsonl: the launch entry of an open run names no run or no segment",
    ),
}


@pytest.mark.parametrize("which", list(_UNREAD))
def test_a_declaration_needs_the_records_it_reads(which, launch_repository, tmp_path, monkeypatch):
    pinned = _Closable(launch_repository, tmp_path)
    brings, said = _UNREAD[which]
    mend, files = brings(pinned), pinned.files()
    with pytest.raises(Exception) as refused:
        _asked_directly(pinned, monkeypatch)
    assert said in str(refused.value) and "put its lines back as UCG wrote them" in str(refused.value)
    assert type(refused.value).__name__ in ("RecordError", "DeclarationRefused") and pinned.files() == files
    mend(pinned)
    if which == "a-later-segments-record":
        shutil.rmtree(_segment_log(pinned, "segment", _LATER).parent)
    assert _asked_directly(pinned, monkeypatch)[0] == pinned.segment


def test_a_newer_releases_record_keeps_its_own_words(launch_repository, tmp_path):
    pinned = _Closable(launch_repository, tmp_path)
    mend = _put_back(_tip_log(pinned), lambda path: _replaced(path, '"schema":1', '"schema":2'))
    line = _refused(pinned)
    assert "newer UCG release" in line and "where they are lost" not in line
    mend(pinned)
    _declared(pinned)


# Each caller the guard refuses the step from, whatever its kind: the calls the session makes first, and its hook input.
_KEPT_OUT = {
    "a-subagent": lambda p: ([], {"agent_id": "a0000000000000017", "agent_type": "general-purpose"}),
    "a-headless-run": lambda p: ([p.call(p.words(mode="headless"))], {}),
    "a-session-in-the-middle-of-a-story": lambda p: ([p.call(), p.start_of(_FIRST)], {}),
}


@pytest.mark.parametrize("caller", list(_KEPT_OUT))
def test_the_guard_refuses_a_declaration(caller, launch_repository, tmp_path):
    pinned = _Closable(launch_repository, tmp_path)
    before, changed = _KEPT_OUT[caller](pinned)
    done = pinned.session(*before, _write(pinned, _ANSWER, kind=_KIND, **changed)).done
    assert done.returncode == 2 and "G-attended-step-0" in done.stderr
    assert _written_boundaries(pinned) == [] and not _log(pinned).exists()
    # A session the operator answers in declares, with the run of the story ended.
    if caller == "a-session-in-the-middle-of-a-story":
        pinned.launched(pinned.end())
    _declared(pinned, **_ELSE)


# ---------------------------------------------------------------------------
# What counts as a gated story, and the minimum of the pinned release
# ---------------------------------------------------------------------------


def _count(pinned: _Pinned) -> dict:
    """What the boundary entry of a declaration made now says of the count."""
    _declared(pinned, **_ELSE)
    return {key: value for key, value in _boundaries(pinned)[-1].items() if key in ("gated_stories", "minimum_gated_stories", "short")}


def _fails_again(pinned: _Closable, run: dict) -> None:
    """The run's last story gated before its last start, in the same segment, and no gate file of it left."""
    told = {"story": _SECOND, "outcome": "advance", "reasons": ["Sample reason."]}
    lines = _tip_log(pinned).read_text(encoding="utf-8").splitlines(keepends=True)
    _tip_log(pinned).write_text(lines[0], encoding="utf-8")
    _append(_tip_log(pinned), {"entry": "closing", "run_id": "epic-61-20260101T000000Z", "story_outcome": told})
    with open(_tip_log(pinned), "a", encoding="utf-8") as log:
        log.writelines(lines[1:])
    (pinned.trace / f"gate-decision-{_SECOND}.json").unlink()


def _ends_part_way(pinned: _Closable, run: dict) -> None:
    """The run's own end, cut off between its closing entry and its run-end entry, and no gate file left of the story."""
    told = {"story": _SECOND, "outcome": "advance", "reasons": ["Sample reason."]}
    _append(_tip_log(pinned), {"entry": "closing", "run_id": run["run_id"], "story_outcome": told})
    (pinned.trace / f"gate-decision-{_SECOND}.json").unlink()


# The last story of an open run: the run's process, what a test changes after its start, and how many stories the segment
# gated, the first story of the run among them, whose outcome its second start recorded.
_OPEN_RUNS = {
    "its-process-gone": ({}, None, 2),
    "its-process-not-known": ({"pid": 0}, None, 2),
    "its-record-lost": ({"pid": None, "record": False}, None, 1),
    "its-gate-files-gone": ({}, lambda p, run: (p.trace / f"gate-decision-{_SECOND}.json").unlink(), 1),
    "its-story-gated-before-and-no-longer": ({}, _fails_again, 0),
    "its-outcome-on-record-and-its-gate-files-gone": ({}, _ends_part_way, 2),
}


@pytest.mark.parametrize("case", list(_OPEN_RUNS))
def test_the_last_story_of_an_open_run_counts(case, launch_repository, tmp_path):
    changed, change, count = _OPEN_RUNS[case]
    pinned = _Closable(launch_repository, tmp_path)
    starts = [] if case == "its-story-gated-before-and-no-longer" else [pinned.start_of(_FIRST)]
    pinned.launched(pinned.call(), *starts, pinned.start_of(_SECOND))
    [run] = pinned.records().values()
    if changed:
        _changed(pinned, **changed)
    if change is not None:
        change(pinned, run)
    held, chain = pinned.closings(), pinned.chain()
    assert _count(pinned) == {"gated_stories": count, "minimum_gated_stories": 3, "short": True}
    # The outcome is counted and not written: the segment's own closing entry is the one line more, and no run is ended.
    assert [entry.get("run_id") for entry in pinned.closings()[len(held) :]] == [None] and pinned.chain() == chain


def test_a_last_story_that_cannot_be_read(launch_repository, tmp_path):
    """The declaration refuses, since it cannot count; the launch ends the run with no closing entry and says why."""
    pinned = _Closable(launch_repository, tmp_path)
    pinned.launched(pinned.call(), pinned.start_of(_SECOND))
    [run] = pinned.records().values()
    _changed(pinned, pid=0)
    entries = _entries(_tip_log(pinned))
    assert [entry.pop("segment") for entry in entries if entry["entry"] == "story-start"] == [pinned.segment]
    _tip_log(pinned).write_text("".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8")
    assert f"the last story of the run {run['run_id']} cannot be read: 'segment'" in _refused(pinned)
    _ended_by_hand(pinned)
    done = _preflight(pinned)
    [line] = done.stderr.splitlines()
    assert done.returncode == 0 and line.endswith("with no closing entry, since the last story it started cannot be read: 'segment'")
    assert _run_ends(pinned.chain()) == [(run["run_id"], "session-gone")] and pinned.closings() == []


def _a_story_with_no_outcome(pinned: _Closable) -> None:
    pinned.launched(pinned.call(), pinned.start_of(_SECOND))
    _ended_by_hand(pinned)


def _the_minimum_and_a_boundary_entry(pinned: _Closable) -> None:
    _gated(pinned, *((story, "advance") for story in (_FIRST, _SECOND, _THIRD)))
    _declared(pinned)


def _as_many_stories_and_a_mark(pinned: _Closable) -> None:
    """The launch that ends it marks it with the count the next segment has, too."""
    _gated(pinned, (_FIRST, "advance"))
    _ended_by_hand(pinned)


# What the segment before the one that ends holds, each of which would make that one's count, or its mark, another.
_THE_ONE_BEFORE = {
    "a-story-with-no-outcome-on-record": _a_story_with_no_outcome,
    "enough-gated-stories-and-a-boundary-entry": _the_minimum_and_a_boundary_entry,
    "as-many-gated-stories-and-a-mark": _as_many_stories_and_a_mark,
}


@pytest.mark.parametrize("ends", ["declared", "declared-by-hand"])
@pytest.mark.parametrize("before", list(_THE_ONE_BEFORE))
def test_a_story_of_the_segment_before_counts_there_alone(before, ends, launch_repository, tmp_path):
    """Neither in the count of a declaration nor in the mark of a launch, which adds nothing to the record of that
    segment."""
    pinned = _Closable(launch_repository, tmp_path, summary_records.installed(launch_repository, "9.0.0"))
    _THE_ONE_BEFORE[before](pinned)
    earlier, first = pinned.segment, _segment_file(pinned)
    _opens_the_next(pinned)
    # An outcome recorded there since makes its count another than the one its record holds.
    _gated(pinned, (_FOURTH, "advance"), segment=earlier)
    held, second = first.read_bytes(), pinned.segment
    _gated(pinned, (_FOURTH, "advance"))
    told, counts = {"gated_stories": 1, "minimum_gated_stories": 3, "short": True}, []
    if ends == "declared":
        counts.append(_count(pinned))
    else:
        _ended_by_hand(pinned, 6)
    _opens_the_next(pinned)
    counts += [{key: mark[key] for key in told} for mark in _marks(pinned, second)]
    assert counts == [told] and first.read_bytes() == held


def _with_a_later_minimum(scripts: Path) -> None:
    _replaced(scripts / "lib" / "metrics_sources.py", '    "9.0.0": 3,\n}', '    "9.0.0": 3,\n    "9.2.0": 1,\n}')


@pytest.mark.parametrize("version, minimum", [("9.0.0", 3), ("9.1.7", 3), ("9.2.0", 1), ("9.2.0-rc.1", 1), ("9.10.0", 1), ("8.1.3", 3)])
def test_the_minimum_of_the_release_the_pin_names(version, minimum, launch_repository, tmp_path):
    """Each side of a later row of the table, in a copy that holds one: at the declaration, at the launch's own entry, and
    in the mark of a segment the operator ended by hand."""
    pinned = _Pinned(launch_repository, tmp_path, summary_records.installed(launch_repository, version, _with_a_later_minimum))
    assert [entry["minimum_gated_stories"] for entry in _entries(_segment_file(pinned)) if entry["entry"] == "launch"] == [minimum]
    first = pinned.segment
    _by_hand(pinned, json.dumps(_declaration(5)) + "\n")
    _opens_the_next(pinned)
    assert [entry["minimum_gated_stories"] for entry in _marks(pinned, first)] == [minimum]
    _gated(pinned, (_FIRST, "advance"))
    held = {"gated_stories": 1, "minimum_gated_stories": minimum}
    assert _count(pinned) == (held if minimum == 1 else {**held, "short": True})


# ---------------------------------------------------------------------------
# The mark of a short segment no declaration counted
# ---------------------------------------------------------------------------


def _marks(pinned: _Pinned, segment: str | None = None) -> list[dict]:
    """Each mark a launch left in the record of `segment`, the current one when None."""
    return [entry for entry in _entries(_segment_log(pinned, "segment", segment)) if entry["entry"] == "short-segment"]


def _preflight(pinned: _Pinned, **variables):
    """The next segment launch, with `variables` in its environment."""
    env = dict(pinned.fixture.env, **variables)
    return pinned.fixture.run(script=pinned.script.with_name("preflight_check.py"), kernel_form=True, env=env)


_BROKEN_STATE = {"schema": 1, "entry": "broken-state-ruling", "entries": ["sample-entry"], "written_at": "2026-01-02T03:04:01Z"}


def _ended_by_a_ruling(pinned: _Pinned) -> None:
    _by_hand(pinned, json.dumps(_BROKEN_STATE) + "\n")


def _ended_by_hand(pinned: _Pinned, second: int = 5) -> None:
    """The line the operator adds, whose time makes it another than an earlier one."""
    _by_hand(pinned, json.dumps(_declaration(second)) + "\n")


def _ended_beside_a_boundary_no_entry_names(pinned: _Pinned) -> None:
    """A `boundary` entry a stopped call left, which says that nothing is short, and the line the operator added since."""
    left = {"entry": "boundary", "segment": pinned.segment, "declared_at": "2026-01-01T00:00:00Z", "gated_stories": 9}
    _append(_segment_file(pinned), {**left, "minimum_gated_stories": 3})
    _ended_by_hand(pinned)


# How each segment ends with no `boundary` entry that counts, the stories it gated, and the count of its mark, None for a
# segment that is not short.
_MARKED = {
    "declared-by-hand": (_ended_by_hand, (_FIRST, _SECOND), 2),
    "declared-by-hand-with-no-story-gated": (_ended_by_hand, (), 0),
    "declared-by-hand-at-the-minimum": (_ended_by_hand, (_FIRST, _SECOND, _THIRD), None),
    "ended-by-a-broken-state-ruling": (_ended_by_a_ruling, (_FIRST,), 1),
    "ended-by-a-broken-state-ruling-above-the-minimum": (_ended_by_a_ruling, (_FIRST, _SECOND, _THIRD, _FOURTH), None),
    "beside-a-boundary-entry-no-step-log-entry-names": (_ended_beside_a_boundary_no_entry_names, (_FIRST,), 1),
}
# The two that are not short, each beside a copy whose launch marks every segment it ends.
_UNMARKED = {f"seeded-{case}": case for case, (_ends, _stories, count) in _MARKED.items() if count is None}
_MARKS_EVERY_SEGMENT = '''

_segment_launch_as_shipped = _segment_launch


def _segment_launch(project_root, report, options):
    """An invented fault: each launch marks the segment it ends, whatever that one gated."""
    common_dir = ucg_records.find_common_dir(project_root)
    ended = pin_common.last_launch_segment(common_dir)
    launched = _segment_launch_as_shipped(project_root, report, options)
    launch_steps.write_segment_record(common_dir, ended, [{"entry": "short-segment"}])
    return launched

'''


@pytest.mark.parametrize("case", [*_MARKED, *_UNMARKED])
def test_a_short_segment_no_declaration_counted_is_marked(case, launch_repository, tmp_path):
    ends, stories, count = _MARKED[_UNMARKED.get(case, case)]
    scripts = []
    if case in _UNMARKED:
        scripts = [_seeded_copy(tmp_path, "preflight_check.py", _MARKS_EVERY_SEGMENT, wraps=("_segment_launch",), before=_MAIN_GUARD).parent]
    pinned = _Pinned(launch_repository, tmp_path, *scripts)
    _gated(pinned, *((story, "advance") for story in stories))
    ends(pinned)
    held, first, before = _segment_file(pinned).read_bytes(), pinned.segment, datetime.now(timezone.utc)
    _opens_the_next(pinned)
    record = _segment_log(pinned, "segment", first)
    assert record.read_bytes().startswith(held)
    added = [json.loads(line) for line in record.read_bytes()[len(held) :].splitlines()]
    if scripts:
        assert [entry["entry"] for entry in added] == ["short-segment"]
    elif count is None:
        assert added == []
    else:
        told = {"gated_stories": count, "minimum_gated_stories": 3, "short": True}
        [mark] = added
        assert mark == {"schema": 1, "entry": "short-segment", "segment": first, "written_at": _time_in(mark, before), **told}
    # It is no boundary, and the new segment holds none of it.
    assert _boundaries(pinned) == [] and _marks(pinned) == []


def test_the_mark_comes_before_the_new_segment(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    _ended_by_hand(pinned)
    trace = tmp_path / "sample-trace.json"
    done = pinned.fixture.run(script=pinned.script.with_name("preflight_check.py"), kernel_form=True, trace=trace)
    assert done.returncode == 0, done.stderr
    appended = [call["path"] for call in json.loads(trace.read_text(encoding="utf-8")) if call["call"] == "append"]
    segment = json.loads(done.stdout)["launch"]["segment"]
    first = [name for name in appended if f"/{segment}/" in name][0]
    assert appended.index(str(_segment_file(pinned))) < appended.index(first)
    assert appended.count(str(_segment_file(pinned))) == 1


def test_a_launch_whose_arming_fails_ends_nothing(launch_repository, tmp_path):
    """The hooks are armed first: a launch that cannot arm them leaves the run open and the segment with no mark."""
    if os.geteuid() == 0:
        pytest.skip("the superuser writes into any folder")
    pinned = _Closable(launch_repository, tmp_path)
    pinned.launched(pinned.call())
    [run] = pinned.records().values()
    _changed(pinned, pid=0)
    _ended_by_hand(pinned)
    chain, settings = pinned.chain(), pinned.repo / ".claude"
    settings.chmod(0o500)
    done = _preflight(pinned)
    settings.chmod(0o755)
    assert done.returncode == 1 and "settings.local.json" in done.stderr, done.stderr
    assert _marks(pinned) == [] and pinned.chain() == chain
    first = pinned.segment
    again = _preflight(pinned)
    assert again.returncode == 0 and run["run_id"] in again.stderr, again.stderr
    assert len(_marks(pinned, first)) == 1 and _run_ends(pinned.chain()) == [(run["run_id"], "session-gone")]


@pytest.mark.parametrize("stories", ["the-same-stories", "one-more-since", "enough-since"])
def test_a_launch_stopped_after_the_mark_leaves_it(stories, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path, _with_stops(tmp_path))
    _gated(pinned, (_FIRST, "advance"))
    _ended_by_hand(pinned)
    # The end plan-row record, then the mark: the process stops there, twice over.
    assert _preflight(pinned, SAMPLE_STOP="2 whole").returncode == 9 and len(_marks(pinned)) == 1
    assert _preflight(pinned, SAMPLE_STOP="1 whole").returncode == 9 and len(_marks(pinned)) == 1
    # The later segment that stop left half-made holds gated stories too, fewer than the minimum: none of them counts for the
    # one before it.
    [_, half_made] = _segments(pinned)
    _gated(pinned, (_THIRD, "advance"), (_FOURTH, "advance"), segment=half_made)
    since = {"one-more-since": [(_SECOND, "advance")], "enough-since": [(_SECOND, "advance"), (_THIRD, "defer")]}.get(stories, [])
    _gated(pinned, *since)
    first = pinned.segment
    if since:
        # Stopped again after the mark it adds, which the last launch leaves, too. The end plan-row record of the segment the
        # stop before this one left half-made comes first.
        assert _preflight(pinned, SAMPLE_STOP="2 whole").returncode == 9 and len(_marks(pinned)) == 2
    _opens_the_next(pinned)
    counts = [(mark["gated_stories"], mark.get("short")) for mark in _marks(pinned, first)]
    assert counts == {"the-same-stories": [(1, True)], "one-more-since": [(1, True), (2, True)], "enough-since": [(1, True), (3, None)]}[stories]
    # Each of the two has its end plan-row record once, and no launch marks the half-made one, which is no segment that ended.
    assert [len(_entries(_segment_log(pinned, "plan-rows-end", segment))) for segment in (first, half_made)] == [1, 1]
    assert _marks(pinned, half_made) == []


@pytest.mark.parametrize("case", ["a-tip-record-that-does-not-read", "no-tip-record", "a-pipe", "a-chain-that-does-not-read"])
def test_a_launch_that_cannot_count_says_so_and_goes_on(case, launch_repository, tmp_path):
    pinned = _Closable(launch_repository, tmp_path)
    pinned.launched(pinned.call(), pinned.end())
    path = pinned.chain_file if case.startswith("a-chain") else _tip_log(pinned)
    if case.endswith("does-not-read"):
        _spoilt(path)
    else:
        path.unlink()
        if case == "a-pipe":
            os.mkfifo(path)
    # A declaration's launch needs the run-history chain, and a ruling's does not.
    (_ended_by_a_ruling if case.startswith("a-chain") else _ended_by_hand)(pinned)
    done = _preflight(pinned)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["launch"]["segment"] != pinned.segment and _marks(pinned) == []
    [line] = done.stderr.splitlines()
    assert line.startswith(f"UltraCode-Goal: whether the segment {pinned.segment}, which this launch ends, is short cannot be told: ")
    assert str(path) in line


def test_a_first_launch_marks_nothing(launch_repository, tmp_path):
    """Nor does the launch after one that stopped: no segment ended before it."""
    pinned = _Pinned(launch_repository, tmp_path)
    lines = _segment_file(pinned).read_text(encoding="utf-8").splitlines(keepends=True)
    _segment_file(pinned).write_text("".join(line for line in lines if json.loads(line)["entry"] != "launch"), encoding="utf-8")
    first = pinned.segment
    # It ends no run, so it needs no run history, a declaration waiting or not.
    _ended_by_hand(pinned)
    pinned.chain_file.write_text(_NO_LOG, encoding="utf-8")
    assert _launches(pinned)["breaks_and_rearms"] == [{"segment": None, "none": "no launch completed before this one, so no segment ended"}]
    assert _marks(pinned, first) == []


# ---------------------------------------------------------------------------
# The runs a consuming launch leaves open, and a launch cut off
# ---------------------------------------------------------------------------

# A launch that ends every open run, whatever it consumes: appended to a copy's preflight, where it wraps the one function
# each segment launch goes through.
_ENDS_EVERY_RUN = '''

_segment_launch_as_shipped = _segment_launch


def _segment_launch(project_root, report, options):
    """An invented fault: each segment launch ends every open run."""
    import run_launch

    common_dir = ucg_records.find_common_dir(project_root)
    chain = ucg_records.record_path("run-history", common_dir)
    for launch in run_launch._open_runs(launch_steps.read_log(chain, 1)):
        record_io.append(chain, {"schema": 1, "entry": "run-end", "run_id": launch["run_id"], "reason": "session-gone"})
    return _segment_launch_as_shipped(project_root, report, options)

'''


def _pin_break_waits(pinned: _Pinned) -> None:
    pinned.launched(_write(pinned, _ASKED, kind="pin-break-ruling", **_ELSE))


def _no_launch_completed(pinned: _Pinned) -> None:
    """The one segment, its `launch` entry gone: the next launch is a first one."""
    lines = _segment_file(pinned).read_text(encoding="utf-8").splitlines(keepends=True)
    _segment_file(pinned).write_text("".join(line for line in lines if json.loads(line)["entry"] != "launch"), encoding="utf-8")


# Each open run a segment launch ends nothing of: what is changed of its entry and its record, and what the launch consumes.
_LEFT_OPEN = {
    "a-live-run-at-a-declaration": (lambda: _live_process(), _ended_by_hand),
    "a-gone-run-at-a-declaration": (dict, _ended_by_hand),
    "an-undecidable-run-at-a-pin-break": (lambda: {"pid": 0}, _pin_break_waits),
    "an-undecidable-run-at-a-broken-state-ruling": (lambda: {"pid": 0}, _ended_by_a_ruling),
    "an-undecidable-run-at-a-first-launch": (lambda: {"pid": 0}, _no_launch_completed),
}


def _left_open_problems(pinned: _Closable, case: str) -> list[str]:
    """What the launch of `case` shows wrong of the run that was open before it."""
    changed, waits = _LEFT_OPEN[case]
    pinned.launched(pinned.call(), pinned.start_of(_SECOND))
    _changed(pinned, **changed())
    waits(pinned)
    chain, held = pinned.chain(), pinned.closings()
    _launches(pinned)
    problems = [] if pinned.chain() == chain else [f"the launch wrote {pinned.chain()[len(chain) :]}"]
    return problems + ([] if pinned.closings() == held else ["the launch wrote a closing entry"])


@pytest.mark.parametrize("case", [*_LEFT_OPEN, *(f"seeded-{case}" for case in _LEFT_OPEN)])
def test_a_launch_leaves_every_other_run_open(case, launch_repository, tmp_path):
    if case in _LEFT_OPEN:
        pinned = _Closable(launch_repository, tmp_path)
        assert _left_open_problems(pinned, case) == []
        # A run whose process is gone is ended by the next launch of a run, as it was.
        if case == "a-gone-run-at-a-declaration":
            [run] = pinned.records().values()
            pinned.segment = sorted(_segments(pinned))[-1]
            pinned.launched(pinned.call(**_ELSE))
            assert _run_ends(pinned.chain()) == [(run["run_id"], "session-gone")]
        return
    script = _seeded_copy(tmp_path, "preflight_check.py", _ENDS_EVERY_RUN, wraps=("_segment_launch",), before=_MAIN_GUARD)
    [problem] = _left_open_problems(_Closable(launch_repository, tmp_path, script.parent), case.removeprefix("seeded-"))
    assert problem.startswith("the launch wrote [{'") and "'run-end'" in problem


def test_each_undecidable_run_is_ended_and_named(launch_repository, tmp_path):
    """Two of them beside a live one, each named on a line of its own, and a run that is ended already not again."""
    pinned = _Closable(launch_repository, tmp_path)
    pinned.launched(pinned.call(), pinned.end())
    [ended] = pinned.records().values()
    entries = [json.loads(line) for line in pinned.chain_file.read_text(encoding="utf-8").splitlines()]
    opened = [entry for entry in entries if entry["entry"] == "run-launch"][0]
    others = {"epic-61-20260101T000001Z": {"pid": 0}, "epic-61-20260101T000002Z": {"pid": 0}, "epic-61-20260101T000003Z": _live_process()}
    for run, process in others.items():
        (pinned.runs / f"{run}.json").write_text(json.dumps({**ended, "run_id": run, **process}), encoding="utf-8")
        _append(pinned.chain_file, {**opened, "run_id": run, **process})
    _declared(pinned)
    done = _preflight(pinned)
    first, second, live = others
    ends = _run_ends([entry for entry in pinned.chain() if entry["run_id"] != ended["run_id"]])
    assert ends == [(first, "session-gone"), (second, "session-gone")]
    lines = done.stderr.splitlines()
    assert done.returncode == 0 and len(lines) == 2 and first in lines[0] and second in lines[1]
    # It says what it cannot tell, and claims no more: no launch showed the process to be gone.
    assert all("whether its process runs cannot be told" in line for line in lines) and live not in done.stderr


@pytest.mark.parametrize("stop, closings", [("1 whole", 2), ("2 whole", 1), ("3 whole", 1), ("5 whole", 1)])
def test_a_launch_cut_off_ends_a_run_once(stop, closings, launch_repository, tmp_path):
    """Stopped after the closing entry, after the run-end entry, and after each of two entries of the new segment."""
    pinned = _Closable(launch_repository, tmp_path, _with_stops(tmp_path))
    pinned.launched(pinned.call(), pinned.start_of(_SECOND))
    [run] = pinned.records().values()
    _changed(pinned, pid=0)
    _declared(pinned, **_ELSE)
    held = len(pinned.closings())
    assert _preflight(pinned, SAMPLE_STOP=stop).returncode == 9
    done = _preflight(pinned)
    assert done.returncode == 0, done.stderr
    assert _run_ends(pinned.chain()) == [(run["run_id"], "session-gone")] and len(pinned.closings()) - held == closings
    assert _records().gated_stories(_common(pinned), pinned.segment) == {_SECOND: "advance"}


def test_the_session_of_a_run_a_launch_ended_can_still_end_it(launch_repository, tmp_path):
    """Its process could not be told from one that is gone, and its own session may go on: the end the launch wrote is none
    for that session, which writes its own."""
    pinned = _Closable(launch_repository, tmp_path)
    pinned.launched(pinned.call(), pinned.start_of(_SECOND))
    [run] = pinned.records().values()
    _changed(pinned, pid=0)
    _declared(pinned, **_ELSE)
    assert _preflight(pinned).returncode == 0
    records = _records()
    assert records.run_ended(pinned.chain(), run, {"session_id": run["session_id"]}) is False
    assert records.run_ended(pinned.chain(), run, {"session_id": _OTHER_SESSION}) is True
    [told] = pinned.made(pinned.end())
    assert (told["ended"], told["story_outcome"]["story"]) == (run["run_id"], _SECOND)
    assert [entry.get("reason") for entry in pinned.chain() if entry["entry"] == "run-end"] == ["session-gone", None]


def test_a_chain_that_does_not_read_refuses_the_launch_of_a_declaration(launch_repository, tmp_path):
    pinned = _Closable(launch_repository, tmp_path)
    pinned.launched(pinned.call(), pinned.end())
    _ended_by_hand(pinned)
    mend, files = _put_back(pinned.chain_file, _spoilt), pinned.files()
    done = _preflight(pinned)
    assert (done.returncode, done.stdout) == (1, "") and pinned.files() == files
    [line] = done.stderr.splitlines()
    assert str(pinned.chain_file) in line and "put its lines back as UCG wrote them" in line
    mend(pinned)
    _opens_the_next(pinned)


@pytest.mark.parametrize("which", ["the-run-history-chain", "the-run-record", "the-tip-record"])
def test_a_launch_that_ends_a_run_waits_on_no_pipe(which, launch_repository, tmp_path):
    pinned = _Closable(launch_repository, tmp_path)
    pinned.launched(pinned.call(), pinned.start_of(_SECOND))
    [run] = pinned.records().values()
    _changed(pinned, pid=0)
    _ended_by_hand(pinned)
    record = pinned.runs / f"{run['run_id']}.json"
    path = {"the-run-history-chain": pinned.chain_file, "the-run-record": record, "the-tip-record": _tip_log(pinned)}[which]
    held = path.read_bytes()
    _a_pipe(path)
    done = _preflight(pinned)
    if which == "the-run-history-chain":
        # It cannot tell which runs are open, so it is refused with nothing written, until the file is back.
        assert (done.returncode, done.stdout) == (1, "") and f"{path}: it is no regular file" in done.stderr
        path.unlink()
        path.write_bytes(held)
        assert not _segment_log(pinned, "plan-rows-end").exists()
        done = _preflight(pinned)
    assert done.returncode == 0, done.stderr
    # A record that is no file is lost, and so is the outcome of a story whose tip record is none.
    reason = "record-lost" if which == "the-run-record" else "session-gone"
    assert _run_ends(pinned.chain()) == [(run["run_id"], reason)]
    assert (f"with no closing entry, since the last story it started cannot be read: {path}: it is no regular file" in done.stderr) is (which == "the-tip-record")


def test_a_run_ended_where_the_recorded_start_path_is_gone(launch_repository, tmp_path):
    """The start-time check then lets preflight alone start, and the launch still reads the runs and their gates."""
    pinned = _Closable(launch_repository, tmp_path)
    pinned.launched(pinned.call(), pinned.start_of(_SECOND))
    [run] = pinned.records().values()
    _changed(pinned, pid=0)
    _ended_by_hand(pinned)
    env, found = _with_found(pinned.fixture, tmp_path, pinned.fixture.env)
    os.unlink(pinned.start)
    argv = [str(found), "-I", "-S", "-B", str(pinned.script.with_name("preflight_check.py")), "--project-root", str(pinned.repo)]
    argv += ["--epic", "61", "--tea-config", "{project-root}/_bmad/tea/config.yaml", "--impl-artifacts", str(pinned.impl)]
    done = subprocess.run(argv, env=env, cwd=pinned.repo, capture_output=True, text=True, timeout=180)
    assert done.returncode == 0, done.stderr
    launch = json.loads(done.stdout)["launch"]
    assert launch["interpreter"]["start_path"] != pinned.start and _run_ends(pinned.chain()) == [(run["run_id"], "session-gone")]
    assert _told(pinned.closings()[-1]) == (run["run_id"], _SECOND, "advance")
    # Its last story counts in the mark of the segment that ended, too.
    assert [mark["gated_stories"] for mark in _marks(pinned)] == [1]


def test_the_start_time_check_stands_again_after_the_scripts_are_loaded():
    """preflight_check.py puts the check aside only while it loads the other scripts, a load that fails included."""
    _library()
    import preflight_check  # noqa: PLC0415

    held = preflight_check.start_check.self_check
    with pytest.raises(ImportError), preflight_check._loading_scripts():
        assert preflight_check.start_check.self_check is not held
        raise ImportError("sample words")
    assert preflight_check.start_check.self_check is held


def test_what_a_reading_tells_of_a_process(monkeypatch):
    records, live = _records(), _live_process()
    pid, start = live["pid"], live["start_time"]
    assert records.process_liveness(pid, start) is True
    assert records.process_liveness(pid, start + 1) is False and records.process_liveness(2**31 - 1, start) is False
    assert [records.process_liveness(*given) for given in ((0, start), (None, start), (pid, None), (pid, "sample"))] == [None] * 4
    # What it does not decide, process_is_live calls live.
    assert records.process_is_live(0, start) is True

    def unread(_pid):
        raise records.ProcessTableError("the sample table does not read")

    monkeypatch.setattr(records, "process_entry", unread)
    assert records.process_liveness(pid, start) is None and records.process_is_live(pid, start) is True


# ---------------------------------------------------------------------------
# The listing: its edges
# ---------------------------------------------------------------------------


@pytest.fixture
def records(tmp_path, monkeypatch):
    """A repository whose records the test writes."""
    return summary_records.Records(tmp_path, monkeypatch)


# A file no reader of a log takes: a line that is no entry before one that is.
_NO_LOG = 'sample\n{"schema":1,"entry":"sample"}\n'


def _items(records, *segments: str) -> list[dict]:
    _library()
    from lib import segment_summary  # noqa: PLC0415

    return segment_summary.break_and_rearm_listing(records.common, list(segments))


def _none_of(segment: str, *sources) -> dict:
    return {"segment": segment, "none": f"no pin break and no re-arm of {segment}", "sources": [str(source) for source in sources]}


def test_the_listing_says_what_is_not_held(records):
    records.launch(FIRST, 1, reason="first-launch", start_path=None)
    records.rearm(2, pins=False, start_path="/opt/sample/python")
    records.rearm(3)
    old, new = records.pin_break(4, ruling={"ruling": "Sample words.", "ruling_class": "integrity-defect", "boundary": _FIRST})
    lost = json.loads(records.histories[0].read_text(encoding="utf-8").splitlines()[1])
    for path in records.histories:
        path.write_text("".join(line for line in path.read_text(encoding="utf-8").splitlines(keepends=True) if '"hooks-rearmed"' not in line), encoding="utf-8")
    plain, unruled, broken = _items(records, FIRST)
    # A re-arm that wrote no pin holds no reason and no pin digest, and the path before it was recorded as absent.
    assert [plain[key] for key in ("entry", "reason", "old_pin_digest", "new_pin_digest")] == ["rearm", *["none recorded"] * 3]
    assert (plain["old_start_path"], plain["new_start_path"]) == ("absent", "/opt/sample/python") and plain["notes"] == ["it wrote no pin"]
    # The ruling entry of the second is lost with the reason and the pin it held; what the segment's record holds stays.
    assert lost["reason"] == "hooks-rearmed" and [unruled[key] for key in ("reason", "old_pin_digest")] == ["unreadable"] * 2
    assert (unruled["new_pin_digest"], unruled["written_at"]) == (lost["new_pin_digest"], lost["written_at"])
    assert unruled["notes"] == [f"no pin-history copy that reads holds the ruling entry it carries, {_digest(lost)}"]
    assert (broken["entry"], broken["reason"], broken["ruling"], broken["boundary"]) == ("pin-break", "pin-break", "Sample words.", _FIRST)
    assert (broken["old_pin_digest"], broken["new_pin_digest"]) == (old, new) and "notes" not in broken
    assert [str(records.record()), *map(str, records.histories)] == broken["sources"]
    json.dumps([plain, unruled, broken])


def test_the_listing_takes_each_segment_once_and_in_order(records):
    records.launch(FIRST, 1, reason="first-launch")
    records.pin_break(2)
    records.launch(SECOND, 3)
    records.launch(THIRD, 4)
    records.rearm(5)
    first, second, third = _items(records, FIRST, SECOND, THIRD)
    assert (first["segment"], first["reason"], third["segment"], third["reason"]) == (FIRST, "pin-break", THIRD, "hooks-rearmed")
    assert second == _none_of(SECOND, records.record(SECOND), *records.histories)
    # A segment whose record does not read is an item that says so, beside the pin history's entry of it, and the others
    # stand.
    records.record(FIRST).write_text(_NO_LOG, encoding="utf-8")
    unread, alone, *others = _items(records, FIRST, SECOND, THIRD)
    assert set(unread) == {"segment", "unreadable", "sources"} and unread["sources"] == [str(records.record(FIRST))]
    assert (alone["segment"], alone["entry"], alone["reason"]) == (FIRST, "unreadable", "pin-break") and others == [second, third]


def test_the_listing_outlives_the_history_a_ruling_put_aside(records):
    """The launch that reads a broken-state ruling keeps the pin history under a dated name: the segments before it are
    read from there, and the one it opened is not."""
    records.launch(FIRST, 1, reason="first-launch")
    old, new = records.pin_break(2)
    held = _items(records, FIRST)
    records.launch(SECOND, 3, opt_in=["sample-entry"], keeps=True)
    [item] = _items(records, FIRST)
    assert (item["old_pin_digest"], item["new_pin_digest"], item["reason"]) == (old, new, "pin-break")
    assert {**item, "sources": []} == {**held[0], "sources": []}
    assert item["sources"] == [str(records.record(FIRST)), *map(str, records.kept(SECOND))]
    records.kept(SECOND)[0].write_text(_NO_LOG, encoding="utf-8")
    unread, item = _items(records, FIRST)
    assert unread["sources"] == [str(records.kept(SECOND)[0])] and item["sources"] == [str(records.record(FIRST)), str(records.kept(SECOND)[1])]


def test_a_close_lists_the_current_segment_with_no_run_of_the_epic(records):
    records.launch(FIRST, 1, reason="first-launch")
    records.launch(SECOND, 2)
    _library()
    import run_launch  # noqa: PLC0415

    assert run_launch._breaks_and_rearms(records.common, SECOND, "61") == [_none_of(SECOND, records.record(SECOND), *records.histories)]


def test_a_segment_that_fails_in_the_listing_is_one_item(records, monkeypatch):
    records.launch(FIRST, 1, reason="first-launch")
    records.launch(SECOND, 2)
    _library()
    from lib import segment_summary  # noqa: PLC0415

    whole = segment_summary.break_and_rearm_lines

    def fails(common_dir, segment):
        if segment == FIRST:
            raise TypeError("sample words")
        return whole(common_dir, segment)

    monkeypatch.setattr(segment_summary, "break_and_rearm_lines", fails)
    failed, second = _items(records, FIRST, SECOND)
    assert failed["segment"] == FIRST and "sample words" in failed["unreadable"] and second["segment"] == SECOND


@pytest.mark.parametrize("ends", ["declared", "declared-by-hand", "a-broken-state-ruling"])
@pytest.mark.parametrize("held", ["none", "a-pin-break", "none-after-a-segment-with-one", "a-pin-break-after-a-segment-with-one"])
def test_each_launch_that_opens_a_segment_lists_the_one_that_ended(ends, held, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    if held.endswith("-after-a-segment-with-one"):
        _broken(pinned, turns=62)
        _ended_by_hand(pinned, 1)
        _opens_the_next(pinned)
    printed = _broken(pinned)[1] if held.startswith("a-pin-break") else {}
    # A pin break keeps its segment, which has not ended: its launch lists nothing of it.
    assert "breaks_and_rearms" not in printed
    expected, first = _listed(pinned), pinned.segment
    if ends == "declared":
        _declared(pinned)
    else:
        (_ended_by_hand if ends == "declared-by-hand" else _ended_by_a_ruling)(pinned)
    listed = _launches(pinned)["breaks_and_rearms"]
    if held.startswith("none"):
        assert listed == [_none_of(first, _segment_file(pinned), *_histories(pinned))]
    else:
        assert len(expected) == 1 and [{key: item[key] for key in expected[0]} for item in listed] == expected


def test_a_launch_after_one_that_stopped_lists_the_segment_that_ended(launch_repository, tmp_path):
    """Not the half-made one: a broken-state ruling's launch that stopped once it had put the pin history aside."""
    pinned = _Pinned(launch_repository, tmp_path, _with_stops(tmp_path))
    _broken(pinned)
    expected = _listed(pinned)
    _ended_by_a_ruling(pinned)
    done = _preflight(pinned, SAMPLE_STOP="9 whole")
    kept = [path for path in pinned.copies.glob("pin-history*.jsonl") if path != _histories(pinned)[0]]
    assert done.returncode == 9 and len(kept) == 1, "the stop is no longer past the move of the pin history"
    listed = _launches(pinned)["breaks_and_rearms"]
    assert [{key: item[key] for key in expected[0]} for item in listed] == expected


@pytest.mark.parametrize("case", ["", "a-story-started-in-the-second", "a-segment-record-that-does-not-read", "a-pin-history-copy-that-does-not-read"])
def test_a_close_lists_every_segment_of_its_epic(case, launch_repository, tmp_path):
    """The first segment had a run of the Epic and a pin break, the second a run of another Epic and a pin break, and the
    third, the current one, a re-arm. Each is listed with the time, the pin digests and the interpreter paths known of it
    while its segment was the current one. A record of a segment that does not read is an item, and refuses nothing. A
    pin-history copy that does not read is one too, and the listing stands beside the refusal of a damaged pin."""
    pinned = _Closable(launch_repository, tmp_path)
    segments, known = [], {}

    def pinned_over(change) -> None:
        old, before = _pins(pinned)[0]["pin_digest"], datetime.now(timezone.utc).replace(microsecond=0)
        change()
        [known[pinned.segment]] = _listed(pinned)
        told = known[pinned.segment]
        assert (told["old_pin_digest"], told["new_pin_digest"]) == (old, _pins(pinned)[0]["pin_digest"]) and old != told["new_pin_digest"]
        _time_in(told, before)

    for epic in ("61", "62"):
        pinned.launched(pinned.call(pinned.of_epic(epic)), pinned.end())
        pinned_over(lambda turns=int(epic): _broken(pinned, turns=turns))
        segments.append(pinned.segment)
        _ended_by_hand(pinned, int(epic) - 50)
        _opens_the_next(pinned)
    if case == "a-story-started-in-the-second":
        # The story's Epic is told by its key, whatever run started it.
        _append(_tip_log(pinned, segments[1]), {"entry": "story-start", "run_id": "epic-60-20260101T000000Z", "story": _FIRST, "segment": segments[1]})
    start = pinned.start
    pinned_over(lambda: _rearmed(pinned, tmp_path, another=True))
    paths = [(known[segment]["old_start_path"], known[segment]["new_start_path"]) for segment in (*segments, pinned.segment)]
    assert paths == [(start, start), (start, start), (start, pinned.start)] and start != pinned.start
    if case == "a-segment-record-that-does-not-read":
        _spoilt(_segment_log(pinned, "segment", segments[0]))
    elif case == "a-pin-history-copy-that-does-not-read":
        _spoilt(_histories(pinned)[1])
    printed, done = pinned.tried(pinned.call(), pinned.close())
    close = printed[-1]["epic_close"]
    damaged = case == "a-pin-history-copy-that-does-not-read"
    assert close["closed"] is not damaged and ("- damaged-pin: " in done.stderr) is damaged, done.stderr
    expected = [(segments[0], "pin-break"), *([(segments[1], "pin-break")] if case == "a-story-started-in-the-second" else []), (pinned.segment, "interpreter-gone")]
    listed = [item for item in close["breaks_and_rearms"] if "reason" in item]
    assert [(item["segment"], item["reason"]) for item in listed] == expected
    # What the segment's own record alone holds is not known where it does not read.
    alone = ("entry", *(f"{when}_{field}" for when in ("old", "new") for field in _INTERPRETER))
    lost = {segments[0]: dict.fromkeys(alone, "unreadable")} if case == "a-segment-record-that-does-not-read" else {}
    for item in listed:
        told = {**known[item["segment"]], **lost.get(item["segment"], {})}
        assert {key: item[key] for key in told} == told
    unread = {"a-segment-record-that-does-not-read": segments[:1], "a-pin-history-copy-that-does-not-read": [segments[0], pinned.segment]}
    assert [item["segment"] for item in close["breaks_and_rearms"] if "unreadable" in item] == unread.get(case, [])


# ---------------------------------------------------------------------------
# A declaration made again after something changed
# ---------------------------------------------------------------------------


def test_what_changed_since_a_cut_off_call_is_written_anew(launch_repository, tmp_path):
    pinned = _Closable(launch_repository, tmp_path, summary_records.installed(launch_repository, "9.0.0", _stops_an_append))
    _cut_off(pinned, "4 whole")
    logs = [_segment_log(pinned, "boundary-summary"), _segment_log(pinned, "plan-rows-end"), _tip_log(pinned)]
    left = [log.read_bytes() for log in logs]
    [abandoned] = _written_boundaries(pinned)
    time.sleep(1.1)  # the abandoned entry's time is another than the one the repeat writes
    _by_hand(pinned, json.dumps({"schema": 1, "entry": "sample-decision", "written_at": "2026-01-02T03:04:05Z"}) + "\n")
    pinned.sprint(third="review")
    _gated(pinned, (_FIRST, "advance"))
    summary = _summary(pinned)
    printed = _declared(pinned)
    # The summary and the rows differ from what the call had left, and the closing entry does not.
    assert [entry["summary"] == summary for entry in _entries(logs[0])] == [False, True]
    counts = [len(_entries(log)) for log in logs]
    assert counts == [2, 2, len(left[2].splitlines()) + 1] and all(log.read_bytes().startswith(held) for log, held in zip(logs, left))
    assert [entry["entry"] for entry in _entries(logs[2])] == ["segment-open", "closing", "closing"]
    stored, rows = _entries(logs[0])[-1], _entries(logs[1])[-1]
    closing = _entries(logs[2])[1]
    names = [_named(pinned, log, record) for log, record in zip([*logs, _segment_file(pinned)], (stored, rows, closing, printed["boundary"]))]
    assert printed["entry"]["records"] == names
    assert rows["rows"][-1] == {"story": _THIRD, "status": "review"} and closing["written_by"] == _KIND
    # The boundary entry is written anew, and only that one counts.
    assert _written_boundaries(pinned) == [abandoned, printed["boundary"]] and _boundaries(pinned) == [printed["boundary"]]
    assert (abandoned["gated_stories"], printed["boundary"]["gated_stories"]) == (0, 1)
    assert abandoned["declared_at"] < printed["boundary"]["declared_at"]


@pytest.mark.parametrize("second, boundary_stands", [(5, True), (6, False)])
def test_a_boundary_entry_left_stands_for_its_own_second(second, boundary_stands, launch_repository, tmp_path, monkeypatch):
    """Where the rest of what a cut-off call left stands whatever the time."""
    pinned = _Closable(launch_repository, tmp_path)
    record_io = _library().record_io
    monkeypatch.setattr(record_io, "utc_time", lambda: summary_records.at(5))
    for record in _asked_directly(pinned, monkeypatch)[1]:
        record_io.append(record.log, record.entry)
    monkeypatch.setattr(record_io, "utc_time", lambda: summary_records.at(second))
    assert [record.stands for record in _asked_directly(pinned, monkeypatch)[1]] == [True, True, True, boundary_stands]


# Each kind of white space a trimming step takes away, at both ends, and a text in another step's form.
_WORDS = ["yes", "class: sample\nboundary: here\n", "  Sample words,\n\nno form.  ", "\n\nx\n\n", "\r\nx\r\n", "\tx\t", "\u00a0x\u00a0", "\ufeffx\ufeff"]


@pytest.mark.parametrize("answer", _WORDS)
def test_any_words_declare(answer, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    assert _declared(pinned, answer)["entry"]["answer"] == answer


def test_a_blank_answer_declares_nothing(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    done = pinned.session(_write(pinned, " \n\t\n", kind=_KIND)).done
    assert (done.returncode, done.stdout) == (1, "") and "holds no answer" in done.stderr
    assert _written_boundaries(pinned) == []
    _declared(pinned)


def test_a_summary_line_that_does_not_read_is_stored_as_it_is(launch_repository, tmp_path, monkeypatch):
    pinned = _Closable(launch_repository, tmp_path, summary_records.installed(launch_repository, "9.0.0"))
    _spoilt(_histories(pinned)[1])
    summary = _summary(pinned)
    assert "unreadable" in {line["state"] for line in summary["lines"]}
    _, written = _asked_directly(pinned, monkeypatch)
    assert written[0].entry["summary"] == summary


# ---------------------------------------------------------------------------
# The end plan-row record: who writes it, and where its rows come from
# ---------------------------------------------------------------------------


def _left_by_a_cut_off_call(stop: str):
    def leaves(pinned: _Closable) -> None:
        _cut_off(pinned, stop)
        _ended_by_hand(pinned)

    return leaves


def _written_by_a_step(pinned: _Closable) -> None:
    _declared(pinned)


def _that_reads_as(change):
    def leaves(pinned: _Closable) -> None:
        log = _segment_log(pinned, "plan-rows-end")
        log.write_text('{"schema":1,"entry":"plan-rows","rows":[]}\n', encoding="utf-8")
        change(log)
        _ended_by_hand(pinned)

    return leaves


def _a_pipe(path: Path) -> None:
    path.unlink()
    os.mkfifo(path)


# A copy with a fault in the one function a launch writes a missing end plan-row record through: what it does before the
# shipped one, and after it.
_END_RECORD_FAULT = '''

_write_missing_end_record_as_shipped = _write_missing_end_record


def _write_missing_end_record(project_root, common_dir, previous, impl_artifacts, epic):
    """An invented fault."""
    log = ucg_records.record_path("segment-record", common_dir, segment_id=previous, name=END_PLAN_ROWS)
    {before}
    _write_missing_end_record_as_shipped(project_root, common_dir, previous, impl_artifacts, epic)
    {after}

'''


def _with_an_end_record_fault(tmp_path: Path, *, before: str = "pass", after: str = "pass") -> Path:
    fault = _END_RECORD_FAULT.replace("{before}", before).replace("{after}", after)
    return _seeded_copy(tmp_path, "preflight_check.py", fault, wraps=("_write_missing_end_record",), before=_MAIN_GUARD).parent


# What stands at the end plan-row record of the segment a launch ends, and whether the launch writes the record.
_STANDING = {
    "one-of-a-declaration-cut-off": (_left_by_a_cut_off_call("2 whole"), True),
    "a-piece-of-one": (_left_by_a_cut_off_call("2 part"), True),
    "one-a-step-log-entry-names": (_written_by_a_step, False),
    "one-that-does-not-read": (_that_reads_as(_spoilt), False),
    "a-pipe": (_that_reads_as(_a_pipe), False),
}
# The two a launch leaves as they stand, each beside a copy whose launch writes over what it finds.
_LEFT_STANDING = {f"seeded-{case}": case for case in ("one-that-does-not-read", "a-pipe")}


@pytest.mark.parametrize("case", [*_STANDING, *_LEFT_STANDING])
def test_a_launch_writes_the_end_record_where_none_counts(case, launch_repository, tmp_path):
    leaves, writes = _STANDING[_LEFT_STANDING.get(case, case)]
    scripts = _with_an_end_record_fault(tmp_path, before="log.unlink()") if case in _LEFT_STANDING else _with_stops(tmp_path)
    pinned = _Closable(launch_repository, tmp_path, scripts)
    leaves(pinned)
    log = _segment_log(pinned, "plan-rows-end")
    held = log.read_bytes() if log.is_file() else None
    pinned.sprint(third="review")
    done = _preflight(pinned)
    assert done.returncode == 0, done.stderr
    if case in _LEFT_STANDING:
        assert log.is_file() and log.read_bytes() != held
        return
    if not writes:
        assert (log.read_bytes() if log.is_file() else None) == held
        return
    assert log.read_bytes().startswith(held)
    last = _entries(log)[-1] if case == "one-of-a-declaration-cut-off" else json.loads(log.read_text(encoding="utf-8").splitlines()[-1])
    assert "written_by" not in last and last["rows"][-1] == {"story": _THIRD, "status": "review"} and last["point"] == "end"


def _in_the_recorded_folder(pinned: _Closable) -> None:
    pinned.record_values(implementation_artifacts="{project-root}/sample-artifacts")
    pinned.sprint(pinned.repo / "sample-artifacts", third="blocked")


def _in_the_armed_checkout(pinned: _Closable) -> None:
    """The hooks were armed again, in another checkout, whose sprint status is another."""
    other = pinned.tmp_path / "sample-other-checkout"
    pinned.record_values(implementation_artifacts="{project-root}/sample-artifacts")
    pinned.sprint(pinned.repo / "sample-artifacts", third="done")
    pinned.sprint(other / "sample-artifacts", third="blocked")
    _append(_segment_file(pinned), {"entry": "sample-arming", "armed_checkout": str(pinned.repo)})
    _append(_segment_file(pinned), {"entry": "sample-arming", "armed_checkout": str(other)})


def _in_this_checkout(pinned: _Closable) -> None:
    """The checkout the hooks were armed in last is gone."""
    pinned.record_values(implementation_artifacts="{project-root}/sample-artifacts")
    pinned.sprint(pinned.repo / "sample-artifacts", third="blocked")
    _append(_segment_file(pinned), {"entry": "sample-arming", "armed_checkout": str(pinned.tmp_path / "sample-gone")})


def _in_the_default_folder(pinned: _Closable) -> None:
    """Beside another one in the folder above it, where preflight looks next."""
    pinned.record_values(implementation_artifacts="")
    pinned.sprint(pinned.repo / "_bmad-output", third="done")
    pinned.sprint(third="blocked")


_SOURCES = {
    "the-recorded-folder": _in_the_recorded_folder,
    "the-checkout-armed-last": _in_the_armed_checkout,
    "this-checkout-where-that-one-is-gone": _in_this_checkout,
    "the-default-folder-where-none-is-recorded": _in_the_default_folder,
}


def _end_rows(pinned: _Closable, how: str) -> dict:
    """The end plan-row record of the current segment, by the declaration that ends it or by the launch that does."""
    if how == "by-a-declaration":
        _declared(pinned)
    else:
        _ended_by_hand(pinned)
        done = _preflight(pinned)
        assert done.returncode == 0, done.stderr
    [record] = _entries(_segment_log(pinned, "plan-rows-end"))
    return record


def _by_each(cases, control: str) -> list:
    """Each of `cases` by a declaration and by the launch, and the one of the launch's own that was so before, `control`,
    by a copy with a fault in it."""
    each = [pytest.param(case, how, id=f"{case}-{how}") for how in ("by-a-declaration", "by-the-launch") for case in cases]
    return [*each, pytest.param(control, "by-a-copy", id=f"seeded-{control}-by-a-copy")]


@pytest.mark.parametrize("source, how", _by_each(_SOURCES, "the-default-folder-where-none-is-recorded"))
def test_where_the_end_rows_come_from(source, how, launch_repository, tmp_path):
    copy = [_with_an_end_record_fault(tmp_path, before="impl_artifacts = impl_artifacts.parent")] if how == "by-a-copy" else []
    pinned = _Closable(launch_repository, tmp_path, *copy)
    _SOURCES[source](pinned)
    record = _end_rows(pinned, how)
    last = "done" if copy else "blocked"
    assert [row["status"] for row in record["rows"]] == ["done", "done", last] and "sprint_status_unread" not in record


def _sprint(pinned: _Closable) -> Path:
    return pinned.impl / "sprint-status.yaml"


# Each sprint status that gives no row, what the record says of it, None where it reads and holds rows of other Epics
# alone.
_NO_ROWS = {
    "absent": (Path.unlink, "it is absent"),
    "a-folder": (lambda path: (path.unlink(), path.mkdir()), "it is no regular file"),
    "a-pipe": (_a_pipe, "it is no regular file"),
    "with-no-row": (lambda path: path.write_text("development_status:\n\nother:\n  61-1-sample-story: done\n", encoding="utf-8"), "it holds no row under development_status"),
    "that-cannot-be-read": (lambda path: path.chmod(0), "it cannot be read: Permission denied"),
    "with-rows-of-other-epics-alone": (lambda path: path.write_text("development_status:\n  62-1-sample-story: done\n", encoding="utf-8"), None),
}


# A launch that says of every record with no rows that its sprint status does not read.
_SAYS_UNREAD = 'log.write_text(log.read_text().replace(\'"rows":[]\', \'"rows":[],"sprint_status_unread":{}\'))'


@pytest.mark.parametrize("case, how", _by_each(_NO_ROWS, "with-rows-of-other-epics-alone"))
def test_no_rows_say_why(case, how, launch_repository, tmp_path):
    change, reason = _NO_ROWS[case]
    if case == "that-cannot-be-read" and os.geteuid() == 0:
        pytest.skip("the superuser reads any file")
    copy = [_with_an_end_record_fault(tmp_path, after=_SAYS_UNREAD)] if how == "by-a-copy" else []
    pinned = _Closable(launch_repository, tmp_path, *copy)
    change(_sprint(pinned))
    record = _end_rows(pinned, how)
    assert record["rows"] == [] and record["epic"] == "61"
    if copy:
        assert "sprint_status_unread" in record
        return
    assert record.get("sprint_status_unread") == (None if reason is None else {"path": str(_sprint(pinned)), "reason": reason})


def test_a_sprint_status_that_is_no_text_says_so(launch_repository, tmp_path):
    pinned = _Closable(launch_repository, tmp_path)
    _sprint(pinned).write_bytes(b"development_status:\n  61-1-sample-story: \xff\n")
    assert _end_rows(pinned, "by-a-declaration")["sprint_status_unread"] == {"path": str(_sprint(pinned)), "reason": "it is no UTF-8 text"}


def test_end_rows_are_of_the_epic_the_launch_named(launch_repository, tmp_path):
    """The latest launch plan-row record names the Epic, and the launch that ends the segment runs another."""
    pinned = _Closable(launch_repository, tmp_path)
    _by_hand(pinned, json.dumps(_declaration(5)) + "\n")
    done = pinned.fixture.run(script=pinned.script.with_name("preflight_check.py"), kernel_form=True, args=("--epic", "62"))
    pinned.segment = json.loads(done.stdout)["launch"]["segment"]
    record = _end_rows(pinned, "by-a-declaration")
    assert (record["epic"], record["rows"]) == ("62", [{"story": "62-1-sample-story", "status": "backlog"}])


def test_end_rows_where_the_launch_named_no_epic(launch_repository, tmp_path):
    """The launch that ends the segment writes the rows of the Epic it runs."""
    pinned = _Closable(launch_repository, tmp_path)
    _with_no_epic(_segment_log(pinned, "plan-rows-launch"))
    record = _end_rows(pinned, "by-the-launch")
    assert (record["epic"], record["rows"]) == ("61", _rows(pinned))


# ---------------------------------------------------------------------------
# The boundary pass: each state but the duration
# ---------------------------------------------------------------------------


def _without_the_lines_of(path: Path, kind: str) -> None:
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    path.write_text("".join(line for line in lines if json.loads(line)["entry"] != kind), encoding="utf-8")


def _first_segment(records):
    return ["none: no declaration opened " + FIRST], [[records.record(FIRST)]]


def _after_a_ruling(records):
    ruling = _digest(records.decision(3, entry="broken-state-ruling"))
    records.launch(SECOND, 4, consumed=(ruling,))
    return [f"none: no declaration opened {SECOND}"], [[records.record(), records.log]]


def _by_a_line_added_by_hand(records):
    records.launch(SECOND, 20, consumed=(records.declaration(10, by_hand=True),))
    return [f"no time was recorded: the declaration that opened {SECOND} was added to the step log by hand"], [[records.log, records.record()]]


def _by_hand_after_a_pass_with_a_time(records):
    records.launch(SECOND, 20, consumed=(records.declaration(10),))
    records.launch(THIRD, 40, consumed=(records.declaration(30, by_hand=True),))
    return [f"no time was recorded: the declaration that opened {THIRD} was added to the step log by hand"], [[records.log, records.record()]]


def _after_a_ruling_and_a_pass_with_a_time(records):
    records.launch(SECOND, 20, consumed=(records.declaration(10),))
    ruling = _digest(records.decision(30, entry="broken-state-ruling"))
    records.launch(THIRD, 40, consumed=(ruling,))
    return [f"none: no declaration opened {THIRD}"], [[records.record(), records.log]]


def _its_boundary_entry_lost(records):
    records.launch(SECOND, 20, consumed=(records.declaration(10),))
    _without_the_lines_of(records.record(FIRST), "boundary")
    said = f"unreadable: the declaration that opened {SECOND} names a boundary entry that is not there, so its time is lost"
    return [said], [[records.record(FIRST), records.log]]


def _its_step_log_entry_lost(records):
    records.decision(2)
    records.launch(SECOND, 20, consumed=(records.declaration(10),))
    _without_the_lines_of(records.log, "boundary-declaration")
    said = f"unreadable: it no longer holds an entry the launch of {SECOND} consumed, so whether a declaration opened {SECOND} is not known"
    return [said], [[records.log, records.record()]]


def _nothing_said_of_what_was_consumed(records):
    records.launch(SECOND, 20)
    path = records.record()
    lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    path.write_text("".join(json.dumps({key: value for key, value in line.items() if key != "consumed_step_log_entries"}) + "\n" for line in lines), encoding="utf-8")
    said = f"unreadable: its launch entry does not say what the launch consumed, so whether a declaration opened {SECOND} is not known"
    return [said], [[path]]


def _launched_before_it_was_declared(records):
    records.launch(SECOND, 5, consumed=(records.declaration(10),))
    said = (
        f"ended: {FIRST}; declared_at: {summary_records.at(10)}; launched_at: {summary_records.at(5)}; seconds: none recorded; "
        "the launch's time is earlier than the declaration's, so the pass has no duration"
    )
    return [said], [[records.record(FIRST), records.record(), records.log]]


def _a_declared_time_that_is_none(value):
    def writes(records):
        records.launch(SECOND, 20, consumed=(records.declaration(10, declared_at=value),))
        said = "unreadable: its boundary entry holds no declared_at that is a time UCG writes, so the pass has no duration"
        return [said], [[records.record(FIRST)]]

    return writes


def _a_launch_time_that_is_none(records):
    records.launch(SECOND, 20, consumed=(records.declaration(10),))
    text = records.record().read_text(encoding="utf-8")
    records.record().write_text(text.replace(f'"launched_at":"{summary_records.at(20)}"', '"launched_at":"2026-01-01"'), encoding="utf-8")
    said = "unreadable: its launch entry holds no launched_at that is a time UCG writes, so the pass has no duration"
    return [said], [[records.record()]]


def _a_launch_that_did_not_complete(records):
    records.launch(SECOND, 20, consumed=(records.declaration(10),), stops="launch")
    return [f"the launch of {SECOND} did not complete, so no boundary pass ends with it"], [[records.record()]]


def _a_step_log_that_does_not_read(records):
    records.launch(SECOND, 20, consumed=(records.declaration(10),))
    records.log.unlink()
    records.log.mkdir()
    return ["unreadable: it is no regular file"], [[records.log]]


def _an_earlier_record_that_does_not_read(records):
    records.launch(SECOND, 20, consumed=(records.declaration(10),))
    records.record(FIRST).unlink()
    said = f"unreadable: it is absent, and a pin-history copy names {FIRST}, so the last completed launch before the one of {SECOND} cannot be told"
    return [said], [[records.record(FIRST), *records.histories]]


def _past_a_segment_that_never_pinned(records):
    declared = records.declaration(10)
    stray = records.record("seg-20260101T120000Z")
    records.launch(SECOND, 20, consumed=(declared,))
    stray.parent.mkdir()
    stray.write_text(_NO_LOG, encoding="utf-8")
    passed = "none: no pin-history copy names seg-20260101T120000Z, so its launch never pinned, and no boundary pass starts from it"
    whole = f"ended: {FIRST}; declared_at: {summary_records.at(10)}; launched_at: {summary_records.at(20)}; seconds: 10"
    return [None, passed, whole], [[stray], records.histories, [records.record(FIRST), records.record(), records.log]]


_PASSES = {
    "none-before-a-first-segment": _first_segment,
    "none-after-a-ruling-of-another-kind": _after_a_ruling,
    "none-after-a-ruling-and-a-pass-with-a-time": _after_a_ruling_and_a_pass_with_a_time,
    "no-time-of-a-line-added-by-hand": _by_a_line_added_by_hand,
    "no-time-of-a-line-added-by-hand-after-a-pass-with-a-time": _by_hand_after_a_pass_with_a_time,
    "a-boundary-entry-that-is-lost": _its_boundary_entry_lost,
    "a-step-log-entry-that-is-lost": _its_step_log_entry_lost,
    "a-launch-entry-that-names-nothing-consumed": _nothing_said_of_what_was_consumed,
    "a-launch-earlier-than-its-declaration": _launched_before_it_was_declared,
    "a-declared-time-in-another-form": _a_declared_time_that_is_none("2026-01-01 00:00:10"),
    "a-declared-time-that-is-no-text": _a_declared_time_that_is_none(10),
    "a-launch-time-in-another-form": _a_launch_time_that_is_none,
    "a-segment-whose-launch-did-not-complete": _a_launch_that_did_not_complete,
    "a-step-log-that-does-not-read": _a_step_log_that_does_not_read,
    "an-earlier-record-that-is-gone": _an_earlier_record_that_does_not_read,
    "past-a-segment-that-never-pinned": _past_a_segment_that_never_pinned,
}


@pytest.mark.parametrize("case", list(_PASSES))
def test_a_pass_with_no_duration_says_why(case, records):
    """`none` only where nothing shows a declaration: every other state says what is not known, or what was not kept."""
    records.launch(FIRST, 1, reason="first-launch")
    said, sources = _PASSES[case](records)
    _library()
    from lib import segment_summary  # noqa: PLC0415

    with summary_records.within(20):
        lines = [line for line in segment_summary.of_repository(records.common)["lines"] if line["line"] == "boundary-pass"]
    printed = segment_summary.rendered_lines(lines)
    assert len(printed) == len(said)
    for line, text, named in zip(printed, said, sources):
        assert line.endswith(f" [{', '.join(map(str, named))}]") and (text is None or line.startswith(f"- {text}"))


def test_a_pass_waits_on_no_pipe(records):
    records.launch(FIRST, 1, reason="first-launch")
    records.launch(SECOND, 20, consumed=(records.declaration(10),))
    _a_pipe(records.log)
    _library()
    from lib import segment_summary  # noqa: PLC0415

    with summary_records.within(20):
        [line] = segment_summary._boundary_pass_lines(records.common, SECOND)
    assert (line["state"], line["sources"]) == ("unreadable", [str(records.log)]) and "no regular file" in line["text"]


# ---------------------------------------------------------------------------
# What the skill says of the step
# ---------------------------------------------------------------------------


def test_the_skill_says_what_the_step_does(launch_repository, tmp_path):
    text = (_SCRIPTS.parents[1] / "ucg-resolve" / "SKILL.md").read_text(encoding="utf-8")
    [section] = re.findall(r"^### [^\n]*`boundary-declaration`\n(.*?)(?=^#)", text, re.MULTILINE | re.DOTALL)
    assert set(re.findall(r"`([a-z]+(?:-[a-z]+)*)`", section)) == {_KIND, "boundary", "short"}
    records, launches, short = (" ".join(point.split()) for point in re.findall(r"^- (.*?)(?=^- |^$)", section, re.MULTILINE | re.DOTALL))
    pinned = _Closable(launch_repository, tmp_path)
    ruling = json.loads(pinned.launched(_write(pinned, _ASKED, kind="pin-break-ruling")).done.stdout)["entry"]
    histories = [_entries(path) for path in _histories(pinned)]
    printed = _declared(pinned, **_ELSE)
    # The words of each record, in the order the entry names the records in.
    told = ("the boundary summary as it reads now", "the sprint status's rows", "a closing entry", "how many stories of the segment are gated")
    logs = ("boundary-summary", "plan-rows-end", pinned.segment, "segment")
    assert [Path(record["record"]).stem for record in printed["entry"]["records"]] == list(logs)
    places = [records.index(words) for words in (*told, "then the step-log entry")]
    assert places == sorted(places)
    assert short == "A segment with fewer gated stories than its UCG release asks for is marked `short`. It ends all the same."
    assert printed["boundary"]["gated_stories"] < printed["boundary"]["minimum_gated_stories"] and printed["boundary"]["short"] is True
    # The launch opens a segment of its own and consumes the ruling that waited, which leaves no word in the pin history.
    launch = _launches(pinned)
    assert launch["segment"] != pinned.segment and launch["consumed"] == [_digest(ruling), _digest(printed["entry"])]
    for path, held in zip(_histories(pinned), histories):
        [entry] = _entries(path)[len(held) :]
        assert (entry["class"], entry["reason"], entry["segment"]) == ("launch", "boundary-re-pin", launch["segment"])
        assert not {"ruling", "ruling_class", "boundary"} & set(entry)
    assert launches == (
        "The next UCG run's preflight launches the new segment, which pins the files as they stand then. A pin-break ruling "
        "that no launch has consumed yet is consumed with the declaration, and the pin history gets no entry of it."
    )
