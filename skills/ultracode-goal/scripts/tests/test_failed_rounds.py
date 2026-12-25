#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the count of a story's failed rounds, which every story start records.

A story start, `preflight_check.py --assert-armed --story <id>` on a repository a
segment launch pinned, takes one more option, `--fix-round gate|review`: the loop
that sent the story back for a fix round. `failed_rounds` in `lib/ucg_records.py`
counts the story's failed rounds from the tip records, the gate-start record and
the step log alone, and the start records what it found in its story-start entry,
under `failed_rounds`.

- `test_fix_round_option_recorded`: what a start with the option, a plain start and a
  repeat record; a new reset found against the story's previous start and a new
  gate-start entry against its latest counted start; the entries of two segments
  taken in the order of their launches; no clock compared; the option starts no
  segment action; and beside `--no-start` it is refused with exit 2 and nothing
  recorded. The printed manifest gains no key.
- `test_count_rules`: one parameter per rule of the count, the routes
  `decision-pending` and `gate-owed` driven by an escalation sidecar and by the
  markers and a commit, a resume, `/clear`, a new session and a second call made
  as calls; the other rules over records a case writes in order.
- `test_reset_rules`: one parameter per reset, and per entry that is none.
- Each case of those two over records runs again amid another story's entries:
  beside each of the story's starts, gate-start entries, gate worktrees removed,
  step-log entries and outcomes, one of another story's on each side, and the
  count the same.
- `test_count_from_records_only`: the count after a resume, a `/clear`, a new session
  and a boundary declaration; with the run folder's decision log, `.current-story`,
  a marker, `run-status.json` or a gate file rewritten where the module's readers
  read each; with the baseline marker deleted and with the gate files moved aside;
  and with no gate-start record or no step log yet.
- `test_first_start_after_grant_prints_it`: the line on stderr, once, another
  story's grants beside the story's printing none, and the count from 0;
  `test_each_new_grant_found_once`: each grant a start finds new, over records.
- `test_fix_round_refused_off_a_story_start`: without `--assert-armed`, without
  `--story` and with a loop of no name, exit 2 and nothing written; on a repository
  no launch pinned, the option is taken and nothing recorded.
- `test_a_gate_round_with_no_gate_cycle_counts_nothing`: told apart from a repeat
  and from a counted round in what `failed_rounds` returns.
- `test_a_record_that_does_not_read_refuses_the_start`: one case per record, and
  for an earlier entry of the story that holds the field in another shape: the
  start stops, its stop recorded unless the record is the one the entry would go
  to, a read the system refuses included;
  `test_a_line_cut_off_at_the_end_is_left_out_with_a_note`: in the gate-start
  record and in a tip record, where the step log refuses it.
- `test_an_entry_from_before_the_count`: an earlier entry with no such field reads
  as a start that counted nothing; `test_a_name_a_later_release_adds_is_not_read`:
  one that holds a name beside the known ones reads as those.
- `test_a_start_reads_back_to_the_storys_latest_start` and the four after it: each
  start holds every total the next one compares, so a damaged tip record behind the
  story's latest start changes nothing, one on the way back to it refuses the
  start, and a start on a gate-start record that lost entries settles no outcome.
- `test_the_segments_up_to_the_starts_are_read`: the tip record of a segment after
  the start's is not read, and a start of that segment reads both.
- `test_the_entries_the_caller_has_read_are_not_read_again`: the start's own reading
  of its segment's tip record is the one the count takes.
- `test_the_kinds_that_restart_the_count` and `test_the_gate_start_entry_named_alike`:
  the vocabulary's kinds, which the code takes from there and spells nowhere else,
  and the gate-start entry as the gate's script writes it.

The limit on failed rounds, `max_failed_rounds`:

- `test_limit_recorded_and_printed_at_launch`: the key as the shipped
  `customize.toml` holds it; the limit a segment launch records in its `launch`
  entry and prints, one parameter per value its `--workflow-values` holds under the
  key, for a launch given no option (a first one, one that carries a value forward
  and one that carries none), and for a preflight inside the segment, which prints
  the recorded limit whatever its option holds. The line of a value read as 3, in
  whole, names what stood where, and is in the printed JSON, never on stderr.
- `test_pin_break_keeps_limit`: a pin break keeps the limit the launch recorded,
  whatever its option holds, and a value it was given is taken at the next segment
  launch.
- Beside them: a preflight whose launch waits on a blocker prints the recorded
  limit, and a pin break in a segment whose launch recorded none prints 3 with the
  line.
- `test_limit_stops_story_start`: one parameter per stop, at the limit and fail-closed,
  a repeat below the limit that stops nothing, and the current tip record that is lost,
  which is a RED of its own and no such stop; `test_limit_stop_twin`: each of
  the four checks removed in a copy of the scripts folder, where the start then
  exits 0; `test_limit_stop_names_ways_out`: the line of each stop;
  `test_three_failed_rounds_then_stop`: three failed gates and two fix rounds, then
  the stop, under a run of each mode and with no gate file on disk;
  `test_open_sidecar_outranks_limit`: an open escalation sidecar at the limit.
- Beside them: a start a record that did not read stopped, which the count passes
  over; a record restored after a stop; a shrunk gate-start record, which stops a
  gate round with no gate cycle behind it for the record, and stops the start after
  such a stop again; two stops at once, the fail-closed one taken before the
  limit; an open sidecar over each fail-closed stop, and above a lowered limit; a
  current tip record that is no regular file, which is lost; an unreadable record
  under an open sidecar; the outcome such a stop does not record, and the story before it, which
  is still the run's last one at its end and at the next start; a grant after a
  limit stop; and the route, taken from the vocabulary.

A process named `claude` that the test starts stands in for Claude Code
(`stand_in_claude.py`), and each call goes through the guard the segment launch
armed, on the shared launch fixture in `conftest.py`. What this story adds to the
kernel is loaded inside each test's body, never at import time. Every name, key and
value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import time
import tomllib
from datetime import datetime, timezone
from pathlib import Path
from typing import NamedTuple

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_TESTS = _SCRIPTS / "tests"
_KERNEL_FLAGS = ("-I", "-S", "-B")
_EPIC_BRANCH = "ultracode/epic-61"
_STORY, _OTHER, _THIRD = "61-1-sample-story", "61-2-sample-story", "61-3-sample-story"
_OTHER_SESSION = "another-sample-session"
_MANIFEST_KEYS = {"armed", "checks", "reasons", "handoff"}
# The keys of a plain start's entry, the new one among them.
_ENTRY_KEYS = {
    "schema",
    "entry",
    "segment",
    "run_id",
    "story",
    "session_id",
    "pid",
    "start_time",
    "written_at",
    "pin_digest",
    "tips",
    "reds",
    "program_valued_git_keys",
    "interpreter",
    "story_outcome",
    "failed_rounds",
    "failed_rounds_carried",
    "failed_round_stop",
}
# The step-log kinds that restart a story's count, spelled here on their own.
_GRANT, _AMENDMENT_CLOSE, _PLANNING_CLOSE = "failed-round-grant", "ac-amendment-close", "planning-change-close"
_RESTART_KINDS = (_GRANT, _AMENDMENT_CLOSE, _PLANNING_CLOSE)
_REFUSED = "--fix-round goes with a story start alone"
_UTC = "%Y-%m-%dT%H:%M:%SZ"


def _helper(name: str):
    if str(_TESTS) not in sys.path:
        sys.path.insert(0, str(_TESTS))
    return __import__(name)


def _records():
    """The record library, loaded inside a test's body."""
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from lib import ucg_records

    return ucg_records


def _record_io():
    """The record writer, loaded inside a test's body."""
    _records()
    from lib import record_io

    return record_io


def _append(path: Path, entry: dict) -> None:
    """An entry written as the kernel writes one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    _record_io().append(path, {"schema": 1, **entry})


def _printed(text: str) -> list[dict]:
    """Every JSON object `text` holds, one after the other."""
    decoder, found, rest = json.JSONDecoder(), [], text.strip()
    while rest:
        value, end = decoder.raw_decode(rest)
        found.append(value)
        rest = rest[end:].strip()
    return found


def _found(loop: str | None, count: int, counted: bool = False, repeat: bool = False, gate_starts: int = 0, resets: int = 0) -> dict:
    """What a start records of the story's count: its loop, the count after it, whether it counted or was a repeat, and
    the numbers of the story's gate-start entries and of its resets it found."""
    return {"fix_round": loop, "count": count, "counted": counted, "repeat": repeat, "gate_starts": gate_starts, "resets": resets}


def _carried(counted: int | None = None, tip: str | None = None, most: int = 0, steps: int = 0) -> dict:
    """What a start carries on beside that: the number of gate-start entries the story's latest counted start found and
    the Epic branch's tip then, the most a start found, and the number of its step-log entries that restart the count."""
    return {"counted_gate_starts": counted, "counted_tip": tip, "most_gate_starts": most, "step_resets": steps}


def _past_the_second_of(segment: str) -> None:
    """Wait until the clock has left the second the segment id `segment` names, so a later segment's launch takes an id
    of its own time."""
    named = datetime.strptime(segment.removeprefix("seg-"), "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    while datetime.now(timezone.utc).replace(microsecond=0) <= named:
        time.sleep(0.05)


# ---------------------------------------------------------------------------
# A pinned repository and the calls its sessions make
# ---------------------------------------------------------------------------


class _Pinned:
    """A repository a segment launch pinned from the scripts folder `scripts`, its record holding the folders a gate
    leaves its files in and the run values `more`, on its Epic branch, and the calls its sessions make there. `report`
    is what that launch printed."""

    def __init__(self, fixture, tmp_path: Path, more: dict | None = None, scripts: Path = _SCRIPTS):
        self.fixture, self.repo, self.tmp_path, self.env, self.scripts = fixture, fixture.repo, tmp_path, fixture.env, scripts
        self.assessments = fixture.repo / "_bmad-output" / "test-artifacts"
        self.trace = self.assessments / "traceability"
        self.artifacts = fixture.repo / "_bmad-output" / "implementation-artifacts"
        # The folder of the Epic's run under the runs root, which holds the run's decision log.
        self.run_folder = fixture.repo / "_bmad-output" / "ultracode-goal" / "epic-61"
        self.values = {
            "trace_output_dir": str(self.trace),
            "test_artifacts": str(self.assessments),
            "implementation_artifacts": str(self.artifacts),
            **(more or {}),
        }
        self.report = self.launched(self.values)
        launch = self.report["launch"]
        self.git("checkout", "-q", "-b", _EPIC_BRANCH)
        self.start_path, self.segment = launch["interpreter"]["start_path"], launch["segment"]
        self.pin_file = fixture.repo / ".git" / "ucg" / "pin.json"
        self.state_root = Path(json.loads(self.pin_file.read_text(encoding="utf-8"))["state_root"])
        self.common_dir = fixture.repo / ".git"
        self._read_hook()

    def preflight(self, values: dict | None) -> subprocess.CompletedProcess:
        """Preflight's default mode on the repository, run from the scripts folder the repository was pinned from, with
        `values` as its --workflow-values, none where it is None."""
        args = () if values is None else ("--workflow-values", json.dumps(values))
        return self.fixture.run(script=self.scripts / "preflight_check.py", args=args)

    def launched(self, values: dict | None) -> dict:
        """What a preflight with `values`, as preflight takes them, printed: it succeeds, and says nothing on stderr of
        the limit on failed rounds."""
        done = self.preflight(values)
        assert done.returncode == 0 and "max_failed_rounds" not in done.stderr, done.stderr
        return json.loads(done.stdout)

    def _read_hook(self) -> None:
        settings = json.loads((self.repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
        self.hook = settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"]

    def git(self, *args: str) -> str:
        return _helper("ucg_git").git(self.repo, *args).strip()

    def tip(self) -> str:
        return self.git("rev-parse", _EPIC_BRANCH)

    # The calls.

    def call(self, script: str, *args: str, **changed) -> str:
        """The shell text of one tool call of a session: the armed guard on the call's hook input, `changed` in place,
        then the call."""
        command = shlex.join([self.start_path, *_KERNEL_FLAGS, str(self.scripts / script), *args])
        event = self.tmp_path / f"sample-event-{len(list(self.tmp_path.glob('sample-event-*')))}"
        event.write_text(json.dumps(_helper("stand_in_claude").hook_input(command, self.repo, **changed)), encoding="utf-8")
        return f"CLAUDE_PID=$PPID /bin/sh -c {shlex.quote(self.hook)} < {shlex.quote(str(event))} && {command}"

    def launch(self, mode: str = "attended", **changed) -> str:
        return self.call("run_launch.py", "--epic", "61", "--profile", "light", "--mode", mode, **changed)

    def start(self, story: str, *options: str, **changed) -> str:
        """A story start of `story`, with `options` beside the call's own."""
        project = ("--project-root", str(self.repo), "--impl-artifacts", str(self.artifacts))
        return self.call("preflight_check.py", *project, "--assert-armed", "--story", story, *options, **changed)

    def gate_cycle(self, story: str = _STORY, **changed) -> str:
        """The call that opens a gate cycle of `story`: its worktree on the commit the checkout is on, and its gate-start
        entry."""
        where = ("--project-root", str(self.repo), "--story", story, "--commit", "HEAD", "--impl-artifacts", str(self.artifacts))
        self.artifacts.mkdir(parents=True, exist_ok=True)
        return self.call("gate_worktree.py", "add", *where, **changed)

    def session(self, *texts: str):
        """One session that makes the calls `texts` one after the other, while each succeeds, and ends."""
        return _helper("stand_in_claude").session(self.tmp_path, self.repo, self.env, " && ".join(texts))

    def made(self, *texts: str) -> list[dict]:
        """What each call of `session` printed, every one of which must succeed."""
        done = self.session(*texts).done
        assert done.returncode == 0, (done.stdout, done.stderr)
        return _printed(done.stdout)

    def stopped(self, story: str, *options: str) -> tuple[subprocess.CompletedProcess, bytes]:
        """A start of `story` with `options`, in a session of its own, which may fail; and the current segment's tip
        record before it."""
        held = self.tip_file().read_bytes()
        return self.session(self.start(story, *options)).done, held

    def commit(self, name: str) -> None:
        """A commit on the branch checked out, the Epic branch: the story's work, or a fix."""
        (self.repo / f"{name}.txt").write_text(f"{name}\n", encoding="utf-8")
        self.git("add", f"{name}.txt")
        self.git("commit", "-q", "-m", name)

    def boundary(self, *values: dict | None) -> dict:
        """A boundary declaration, then the launch of the next segment it is due, with the one of `values` as its
        --workflow-values where one is given (None for none), else the repository's own; what that preflight printed."""
        now = _record_io().utc_time()
        _append(self.path("step-log"), {"entry": "boundary-declaration", "segment": self.segment, "written_at": now})
        _past_the_second_of(self.segment)
        [given] = values or (self.values,)
        report = self.launched(given)
        earlier, self.segment = self.segment, report["launch"]["segment"]
        assert self.segment > earlier
        self._read_hook()
        return report

    # The records.

    def path(self, kind: str, **parts) -> Path:
        return _records().record_path(kind, self.common_dir, **parts)

    def tip_file(self, segment: str | None = None) -> Path:
        return self.state_root / "tip" / f"{segment or self.segment}.jsonl"

    def lines(self, segment: str | None = None) -> list[bytes]:
        return self.tip_file(segment).read_bytes().splitlines(keepends=True)

    def segment_record(self, segment: str | None = None) -> list[dict]:
        """Every entry of the record of the segment `segment`, the current one where it is None."""
        path = self.path("segment-record", segment_id=segment or self.segment, name="segment")
        return [json.loads(line) for line in path.read_bytes().splitlines()]

    def segments(self) -> list[str]:
        """Each segment that has a tip record, in the order of their launches."""
        return sorted(path.name for path in (self.state_root / "segments").iterdir() if self.tip_file(path.name).exists())

    def starts(self, story: str = _STORY) -> list[dict]:
        """Every story-start entry of `story`, in the order of the segments' launches."""
        entries = [json.loads(line) for segment in self.segments() for line in self.lines(segment)]
        return [entry for entry in entries if entry["entry"] == "story-start" and entry["story"] == story]

    def counts(self, story: str = _STORY) -> list[dict]:
        return [entry["failed_rounds"] for entry in self.starts(story)]

    def gate_started(self, story: str = _STORY, **more) -> None:
        """A gate-start entry of `story`, as the gate's script writes one."""
        commit = self.tip()
        _append(self.path("gate-worktrees"), {"entry": "gate-start", "story": story, "worktree": f"/sample/{story}", "commit": commit, **more})

    def step(self, kind: str, story: str = _STORY, **more) -> dict:
        entry = {"entry": kind, "story": story, "session_id": "sample-writer-session", "written_at": _record_io().utc_time(), **more}
        _append(self.path("step-log"), entry)
        return entry

    def gate(self, story: str, status: str) -> None:
        self.trace.mkdir(parents=True, exist_ok=True)
        (self.trace / f"gate-decision-{story}.json").write_text(json.dumps({"gate_status": status}), encoding="utf-8")

    def swept(self, story: str) -> None:
        self.artifacts.mkdir(parents=True, exist_ok=True)
        (self.artifacts / f".tests-ran-{story}").write_text("baseline=sample\nscope=full\n", encoding="utf-8")

    def baseline(self, story: str = _STORY) -> str:
        """The marker the story's first step leaves, naming the commit the checkout is on."""
        head = self.git("rev-parse", "HEAD")
        self.artifacts.mkdir(parents=True, exist_ok=True)
        (self.artifacts / f".baseline-{story}").write_text(head + "\n", encoding="utf-8")
        return head

    def committed_green(self, story: str = _STORY) -> tuple[str, ...]:
        """A story committed past its baseline, its sweep's marker matching that baseline, and an empty trace folder:
        the options of a start whose route is `gate-owed`."""
        base = self.baseline(story)
        (self.artifacts / f".tests-ran-{story}").write_text(f"baseline={base}\nscope=full\n", encoding="utf-8")
        (self.repo / "sample-work.txt").write_text("sample work\n", encoding="utf-8")
        self.git("add", "sample-work.txt")
        self.git("commit", "-q", "-m", "Sample work")
        self.trace.mkdir(parents=True, exist_ok=True)
        return ("--trace-output", str(self.trace))

    def sidecar(self, kind: str = "evidence-commit-rejected", story: str = _STORY) -> Path:
        """The story's open escalation sidecar."""
        self.artifacts.mkdir(parents=True, exist_ok=True)
        body = {"source": f"sample/{story}.md:1", "kind": kind, "decision_needed": "Sample decision.", "evidence": "sample"}
        path = self.artifacts / f"escalation-{story}.json"
        path.write_text(json.dumps(body), encoding="utf-8")
        return path

    def held(self) -> dict[str, bytes]:
        """Every file a segment action writes: the segment records, the pin copies and the pin histories, and the names of
        the tip records."""
        roots = [self.state_root / "segments", self.state_root / "pin", self.repo / ".git" / "ucg"]
        found = {str(path): path.read_bytes() for root in roots for path in sorted(root.rglob("*")) if path.is_file()}
        return {**found, "tip records": " ".join(sorted(path.name for path in (self.state_root / "tip").glob("*.jsonl"))).encode()}


def _route(manifest: dict) -> str:
    return manifest["checks"]["story"]["route"]


def _line_hash(line: bytes) -> str:
    return hashlib.sha256(line).hexdigest()


# ---------------------------------------------------------------------------
# Records a case writes in order, and the count over them
# ---------------------------------------------------------------------------

_SEGMENT, _LATER, _LATEST = "seg-20260101T000000Z", "seg-20260102T000000Z", "seg-20260103T000000Z"
# The Epic branch's tip, the one it moved to, and the tip of a protected branch, which no start compares.
_TIP, _MOVED, _MAIN = "1" * 40, "2" * 40, "3" * 40


class _Records:
    """A repository of its own, its state root under `tmp_path`, holding the records a case writes in order, and the
    starts it makes: each one calls failed_rounds and appends the entry a story start appends."""

    def __init__(self, tmp_path: Path, monkeypatch, library=None):
        monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "sample-state"))
        self.common_dir = _helper("ucg_git").init(tmp_path / "sample-repository") / ".git"
        self.library = library or _records()
        self.returned: list = []
        self.launch(_SEGMENT)

    def path(self, kind: str, **parts) -> Path:
        return self.library.record_path(kind, self.common_dir, **parts)

    def launch(self, segment: str) -> None:
        """A segment's launch: its record, and the segment-open entry of its tip record."""
        _append(self.path("segment-record", segment_id=segment, name="segment"), {"entry": "launch", "segment": segment})
        opened = {"entry": "segment-open", "segment": segment, "epic_branch": {"name": _EPIC_BRANCH, "tip": _TIP}}
        _append(self.path("tip-record", segment_id=segment), opened)
        self.segment = segment

    def start(self, loop: str | None = None, *, tip: str = _TIP, route: str = "mid-story", story: str = _STORY):
        found = self.library.failed_rounds(self.common_dir, self.segment, story, fix_round=loop, route=route, epic_tip=tip)
        entry = {
            "entry": "story-start",
            "segment": self.segment,
            "run_id": None,
            "story": story,
            "tips": {_EPIC_BRANCH: tip, "main": _MAIN},
            "reds": [],
            "story_outcome": None,
            "failed_rounds": found.recorded(),
            "failed_rounds_carried": found.carried(),
        }
        _append(self.path("tip-record", segment_id=self.segment), entry)
        self.returned.append(found)
        return found

    def entry(self, entry: dict) -> None:
        _append(self.path("tip-record", segment_id=self.segment), entry)

    def counts(self, story: str = _STORY) -> list[dict]:
        segments = sorted(path.name for path in self.path("segment-record", segment_id=_SEGMENT, name="segment").parents[1].iterdir())
        lines = [json.loads(line) for segment in segments for line in self.path("tip-record", segment_id=segment).read_text().splitlines()]
        return [line["failed_rounds"] for line in lines if line["entry"] == "story-start" and line["story"] == story]


# Each step of a case, a function of the records.


def _of(story: str, step, of_another):
    """`step`, a step of `story`; where `story` is the story the case counts, `of_another` makes the same step of another
    story, which _amid_another_story puts before and after it."""
    if story == _STORY:
        step.another = of_another
    return step


def _start(loop: str | None = None, tip: str = _TIP, story: str = _STORY):
    return _of(story, lambda records: records.start(loop, tip=tip, story=story), lambda: _start(loop, tip, _OTHER))


def _gate_start(story: str = _STORY):
    entry = {"entry": "gate-start", "story": story, "worktree": "/sample", "commit": _TIP}
    return _of(story, lambda records: _append(records.path("gate-worktrees"), entry), lambda: _gate_start(_OTHER))


def _gate_removed(story: str = _STORY):
    """The entry the gate's script appends when it removes a gate worktree of `story`."""
    entry = {"entry": "gate-worktree-removed", "story": story, "worktree": "/sample"}
    return _of(story, lambda records: _append(records.path("gate-worktrees"), entry), lambda: _gate_removed(_OTHER))


def _step(kind: str, story: str = _STORY):
    entry = {"entry": kind, "story": story, "session_id": "sample-writer-session", "written_at": "2026-01-01T00:00:01Z"}
    return _of(story, lambda records: _append(records.path("step-log"), entry), lambda: _step(kind, _OTHER))


def _outcome(records: _Records, story: str, outcome: str, saw: bool) -> dict:
    """The outcome of `story` as the kernel records it now: one that passed holds the number of the story's gate-start
    entries, unless `saw` is false, as where the gate-start record did not read then."""
    held = {"story": story, "outcome": outcome, "reasons": ["sample"]}
    path = records.path("gate-worktrees")
    entries = [json.loads(line) for line in path.read_bytes().splitlines()] if path.exists() else []
    ours = [entry for entry in entries if entry["entry"] == "gate-start" and entry["story"] == story]
    return {**held, "gate_starts": len(ours)} if saw and outcome in ("advance", "defer") else held


def _closing(outcome: str, story: str = _STORY, saw: bool = True):
    entry = {"entry": "closing", "run_id": "epic-61-20260101T000000Z"}
    return _of(
        story,
        lambda records: records.entry({**entry, "story_outcome": _outcome(records, story, outcome, saw)}),
        lambda: _closing(outcome, _OTHER, saw),
    )


def _told_by_another(outcome: str, story: str = _STORY):
    """Another story's start, which records the outcome of `story`."""
    entry = {"entry": "story-start", "story": "61-9-sample-story", "run_id": None, "tips": {}, "failed_rounds": _found(None, 0)}
    return _of(
        story,
        lambda records: records.entry({**entry, "story_outcome": _outcome(records, story, outcome, True)}),
        lambda: _told_by_another(outcome, _OTHER),
    )


def _a_gate_start_lost(records: _Records) -> None:
    """The gate-start record loses the story's latest gate-start entry, and `_put_back` puts it back as it was."""
    path = records.path("gate-worktrees")
    records.kept = path.read_bytes()
    lines = records.kept.splitlines(keepends=True)
    ours = [index for index, line in enumerate(lines) if json.loads(line)["entry"] == "gate-start" and json.loads(line)["story"] == _STORY]
    path.write_bytes(b"".join(line for index, line in enumerate(lines) if index != ours[-1]))


def _gate_starts_gone(records: _Records) -> None:
    """The gate-start record is gone, and `_put_back` puts it back as it was."""
    path = records.path("gate-worktrees")
    records.kept = path.read_bytes()
    path.unlink()


def _put_back(records: _Records) -> None:
    records.path("gate-worktrees").write_bytes(records.kept)


def _spoiled(segment: str):
    """A line that is no entry before the entries of the tip record of `segment`."""

    def spoil(records: _Records) -> None:
        path = records.path("tip-record", segment_id=segment)
        path.write_bytes(b"sample\n" + path.read_bytes())

    return spoil


def _before_the_count():
    """A start of the story whose entry holds no count, as one an earlier release wrote."""
    entry = {"entry": "story-start", "story": _STORY, "run_id": None, "tips": {_EPIC_BRANCH: _TIP}, "story_outcome": None}
    return lambda records: records.entry(entry)


def _segment(segment: str):
    return lambda records: records.launch(segment)


def _amid_another_story(steps: list) -> list:
    """`steps` with the same step of another story before and after each step of the story the case counts: beside each
    of its starts, gate-start entries, gate worktrees removed, step-log entries and outcomes recorded, one of another
    story's, in the same record, on each side."""
    return [part for step in steps for part in ((step.another(), step, step.another()) if hasattr(step, "another") else (step,))]


# The end of the id of a case over records run again amid another story's entries, the same entries in the same order
# beside them, and the count the same.
_AMID = "-amid-entries-of-another-story"


def _amid(table: dict) -> list[str]:
    return [case + _AMID for case in table]


def _over_records(table: dict, case: str) -> tuple[list, list[dict]]:
    """The steps of the case `case` of `table`, amid another story's entries where its id ends so, and what each start of
    the story records."""
    steps, expected = table[case.removesuffix(_AMID)]
    return (_amid_another_story(steps) if case.endswith(_AMID) else steps), expected


def _seeded_copy(tmp_path: Path, name: str, line: str, instead: str) -> Path:
    """A copy of the scripts folder whose file `name` holds `instead` in the place of `line`."""
    scripts = _helper("launched_run")._copy_of_scripts(tmp_path / "sample-skill-root")
    source = (scripts / name).read_text(encoding="utf-8")
    assert source.count(line) == 1, line
    (scripts / name).write_text(source.replace(line, instead), encoding="utf-8")
    return scripts


def _seeded_library(tmp_path: Path, line: str, instead: str):
    """The record library of such a copy, loaded beside the one the other cases take."""
    path = _seeded_copy(tmp_path, "lib/ucg_records.py", line, instead) / "lib" / "ucg_records.py"
    spec = importlib.util.spec_from_file_location("sample_seeded_ucg_records", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _counted_over_records(steps, tmp_path, monkeypatch, library=None) -> _Records:
    records = _Records(tmp_path, monkeypatch, library)
    for step in steps:
        step(records)
    return records


# ---------------------------------------------------------------------------
# The option, and what a start records
# ---------------------------------------------------------------------------


def _a_gate_round(p: _Pinned) -> list[dict]:
    p.made(p.gate_cycle(), p.start(_STORY, "--fix-round", "gate"))
    return [_found("gate", 1, counted=True, gate_starts=1)]


def _a_review_round(p: _Pinned) -> list[dict]:
    p.made(p.start(_STORY, "--fix-round", "review"))
    return [_found("review", 1, counted=True)]


def _a_plain_start(p: _Pinned) -> list[dict]:
    p.made(p.start(_STORY))
    return [_found(None, 0)]


def _a_repeat(p: _Pinned) -> list[dict]:
    p.made(p.gate_cycle(), p.start(_STORY, "--fix-round", "gate"))
    p.made(p.start(_STORY, "--fix-round", "gate"))
    return [_found("gate", 1, counted=True, gate_starts=1), _found("gate", 1, repeat=True, gate_starts=1)]


def _a_gate_round_after_the_epic_branch_moved(p: _Pinned) -> list[dict]:
    # The fix lands on the Epic branch, and the protected branch stays where it was.
    p.made(p.gate_cycle(), p.start(_STORY, "--fix-round", "gate"))
    main = p.git("rev-parse", "main")
    (p.repo / "sample-fix.txt").write_text("sample fix\n", encoding="utf-8")
    p.git("add", "sample-fix.txt")
    p.git("commit", "-q", "-m", "Sample fix")
    assert p.git("rev-parse", "main") == main != p.tip()
    # No gate cycle stands behind it: the start stops, and records why.
    done, _ = p.stopped(_STORY, "--fix-round", "gate")
    assert done.returncode == 1 and p.starts()[-1]["failed_round_stop"]["reason"] == "no-gate-cycle", done.stderr
    return [_found("gate", 1, counted=True, gate_starts=1), _found("gate", 1, gate_starts=1)]


def _a_new_reset_against_the_previous_start(p: _Pinned) -> list[dict]:
    p.made(p.start(_STORY, "--fix-round", "review"))
    p.step(_AMENDMENT_CLOSE)
    p.made(p.start(_STORY), p.start(_STORY, "--fix-round", "review"))
    return [_found("review", 1, counted=True), _found(None, 0, resets=1), _found("review", 1, counted=True, resets=1)]


def _a_new_gate_start_against_the_latest_counted_start(p: _Pinned) -> list[dict]:
    p.made(p.gate_cycle(), p.start(_STORY, "--fix-round", "gate"), p.gate_cycle(), p.start(_STORY))
    p.made(p.start(_STORY, "--fix-round", "gate"))
    return [_found("gate", 1, counted=True, gate_starts=1), _found(None, 1, gate_starts=2), _found("gate", 2, counted=True, gate_starts=2)]


def _two_segments(p: _Pinned) -> list[dict]:
    first = p.segment
    p.made(p.start(_STORY, "--fix-round", "review"))
    p.boundary()
    p.made(p.start(_STORY, "--fix-round", "review"), p.start(_STORY))
    assert [entry["segment"] for entry in p.starts()] == [first, p.segment, p.segment] and first < p.segment
    return [_found("review", 1, counted=True), _found("review", 2, counted=True), _found(None, 2)]


def _no_clock(p: _Pinned) -> list[dict]:
    # Entries whose times run backwards: a gate-start entry and a reset written after a start, with times before it.
    p.made(p.gate_cycle(), p.start(_STORY, "--fix-round", "gate"))
    p.gate_started(written_at="2001-01-01T00:00:00Z")
    p.made(p.start(_STORY, "--fix-round", "gate"))
    p.step(_PLANNING_CLOSE, written_at="2001-01-01T00:00:00Z")
    p.made(p.start(_STORY))
    return [_found("gate", 1, counted=True, gate_starts=1), _found("gate", 2, counted=True, gate_starts=2), _found(None, 0, gate_starts=2, resets=1)]


def _no_segment_action(p: _Pinned) -> list[dict]:
    # A segment launch is due: the step log holds a boundary declaration no launch consumed.
    _append(p.path("step-log"), {"entry": "boundary-declaration", "segment": p.segment, "written_at": "2026-01-01T00:00:00Z"})
    before = p.held()
    p.made(p.start(_STORY))
    after_plain = p.held()
    p.made(p.start(_STORY, "--fix-round", "review"))
    assert after_plain == before and p.held() == after_plain
    plain, fixing = p.starts()
    # Each start is made by a `claude` process of its own.
    aside = ("written_at", "pid", "start_time", "failed_rounds", "failed_rounds_carried")
    assert {key: value for key, value in plain.items() if key not in aside} == {key: value for key, value in fixing.items() if key not in aside}
    # What the round carries on is what it found itself, since it counted.
    assert (plain["failed_rounds_carried"], fixing["failed_rounds_carried"]) == (_carried(), _carried(0, p.tip()))
    return [_found(None, 0), _found("review", 1, counted=True)]


# Each case of the option: what the calls do, and what each start of the story records, in order.
_RECORDED = {
    "a-gate-round-recorded-with-what-it-found": _a_gate_round,
    "a-review-round-recorded": _a_review_round,
    "a-plain-start-records-no-loop": _a_plain_start,
    "a-repeat-recorded-as-one": _a_repeat,
    "a-gate-round-after-the-epic-branch-moved-is-no-repeat": _a_gate_round_after_the_epic_branch_moved,
    "a-new-reset-found-against-the-previous-start": _a_new_reset_against_the_previous_start,
    "a-new-gate-start-found-against-the-latest-counted-start": _a_new_gate_start_against_the_latest_counted_start,
    "the-entries-of-two-segments-in-the-order-of-their-launches": _two_segments,
    "no-clock-compared": _no_clock,
    "no-segment-action-started": _no_segment_action,
}


@pytest.mark.parametrize("case", [*_RECORDED, "refused-beside-no-start"])
def test_fix_round_option_recorded(case, launch_repository, tmp_path):
    # A limit above every count a case reaches, so the last start below stops for none.
    pinned = _Pinned(launch_repository, tmp_path, {"max_failed_rounds": 5})
    if case == "refused-beside-no-start":
        pinned.made(pinned.start(_STORY))
        held = pinned.tip_file().read_bytes()
        done = pinned.session(pinned.start(_STORY, "--no-start", "--fix-round", "gate")).done
        assert (done.returncode, done.stdout) == (2, ""), done.stderr
        assert _REFUSED in done.stderr and "--no-start" in done.stderr.split(_REFUSED, 1)[1], done.stderr
        assert pinned.tip_file().read_bytes() == held
        return
    expected = _RECORDED[case](pinned)
    assert pinned.counts() == expected
    for entry in pinned.starts():
        assert set(entry) == _ENTRY_KEYS and entry["story"] == _STORY
    # The manifest a start prints gains no key, with the option or without it, and the start says nothing on stderr.
    done = pinned.session(pinned.start(_STORY, "--fix-round", "review")).done
    [manifest] = _printed(done.stdout)
    assert (done.returncode, done.stderr, set(manifest), manifest["armed"]) == (0, "", _MANIFEST_KEYS, True)


# ---------------------------------------------------------------------------
# The rules of the count
# ---------------------------------------------------------------------------


def _counts_on_any_route_but_decision_pending(p: _Pinned) -> list[dict]:
    [boundary] = p.made(p.start(_STORY, "--fix-round", "review"))
    p.baseline()
    [mid] = p.made(p.start(_STORY, "--fix-round", "review"))
    assert (_route(boundary), _route(mid)) == ("story-boundary", "mid-story")
    return [_found("review", 1, counted=True), _found("review", 2, counted=True)]


def _decision_pending(p: _Pinned) -> list[dict]:
    p.made(p.start(_STORY, "--fix-round", "review"))
    p.sidecar()
    [pending] = p.made(p.start(_STORY, "--fix-round", "review"))
    assert _route(pending) == "decision-pending"
    return [_found("review", 1, counted=True), _found("review", 1)]


def _resumed_after(between):
    """A counted round in a run, `between`, then a plain start of a new process of the same session."""

    def case(p: _Pinned) -> list[dict]:
        p.made(p.launch(), p.start(_STORY, "--fix-round", "review"))
        gate_starts = between(p)
        [resumed] = p.made(p.start(_STORY))
        assert resumed["armed"] is True
        return [_found("review", 1, counted=True), _found(None, 1, gate_starts=gate_starts)]

    return case


def _interrupted_gate_cycle(p: _Pinned) -> int:
    p.gate_started()
    return 1


def _cap_only_verdict(p: _Pinned) -> int:
    p.gate_started()
    p.gate(_STORY, "CONCERNS")
    p.swept(_STORY)
    return 1


def _another_kind_closed(p: _Pinned) -> int:
    sidecar = p.sidecar("evidence-commit-rejected")
    sidecar.unlink()
    (p.artifacts / ".decisions.json").write_text(json.dumps({"decisions": [{"id": "sample-id", "answer": "a", "action": "close"}]}), encoding="utf-8")
    p.step("sample-close")
    return 0


def _after_clear(p: _Pinned) -> list[dict]:
    p.made(p.launch(), p.start(_STORY, "--fix-round", "review"), p.start(_STORY, session_id="cleared-sample-session"))
    return [_found("review", 1, counted=True), _found(None, 1)]


def _in_a_new_session(p: _Pinned) -> list[dict]:
    p.made(p.launch(), p.start(_STORY, "--fix-round", "review"))
    p.made(p.start(_STORY, session_id=_OTHER_SESSION))
    return [_found("review", 1, counted=True), _found(None, 1)]


def _a_second_call(p: _Pinned) -> list[dict]:
    p.made(p.launch(), p.start(_STORY, "--fix-round", "review"), p.start(_STORY), p.start(_STORY))
    return [_found("review", 1, counted=True), _found(None, 1), _found(None, 1)]


def _after_a_red_backfill_sweep(p: _Pinned) -> list[dict]:
    p.made(p.launch(), p.start(_STORY))
    options = p.committed_green()
    # The gate cycle opens, and its backfill sweep is red: the cycle leaves no gate file.
    [_, owed] = p.made(p.gate_cycle(), p.start(_STORY, "--fix-round", "gate", *options))
    assert _route(owed) == "gate-owed" and not list(p.trace.iterdir())
    return [_found(None, 0), _found("gate", 1, counted=True, gate_starts=1)]


def _story_boundary_keeps(p: _Pinned) -> list[dict]:
    p.baseline()
    p.made(p.start(_STORY, "--fix-round", "review"), p.start(_STORY, "--fix-round", "review"))
    (p.artifacts / f".baseline-{_STORY}").unlink()
    [boundary] = p.made(p.start(_STORY))
    assert _route(boundary) == "story-boundary"
    return [_found("review", 1, counted=True), _found("review", 2, counted=True), _found(None, 2)]


def _a_gate_start_cut_off(p: _Pinned) -> list[dict]:
    # The entry of the second gate cycle is cut off part-way; the call that takes its worktree away at the gate's end
    # appends it again, so the round after that gate counts.
    p.made(p.gate_cycle(), p.start(_STORY, "--fix-round", "gate"), p.gate_cycle())
    path = p.path("gate-worktrees")
    path.write_bytes(path.read_bytes()[:-30])
    where = ("--project-root", str(p.repo), "--story", _STORY, "--impl-artifacts", str(p.artifacts))
    p.made(p.call("gate_worktree.py", "remove", *where), p.start(_STORY, "--fix-round", "gate"))
    return [_found("gate", 1, counted=True, gate_starts=1), _found("gate", 2, counted=True, gate_starts=2)]


def _a_re_loop_older_than_the_record(p: _Pinned) -> list[dict]:
    # An 8.x release left the re-loop pending: no gate cycle of the story is recorded, and none can be.
    p.made(p.start(_STORY), p.start(_STORY, "--fix-round", "gate"))
    assert not p.path("gate-worktrees").exists()
    return [_found(None, 0), _found("gate", 1, counted=True)]


# Each rule of the count made through calls: what the calls do, and what each start of the story records.
_COUNTED_BY_CALLS = {
    "a-fix-round-start-counts-one-itself-on-any-route-but-decision-pending": _counts_on_any_route_but_decision_pending,
    "a-fix-round-start-on-decision-pending-counts-nothing": _decision_pending,
    "a-plain-resume-after-an-interrupted-gate-cycle-counts-nothing": _resumed_after(_interrupted_gate_cycle),
    "a-plain-resume-after-a-cap-only-verdict-counts-nothing": _resumed_after(_cap_only_verdict),
    "a-plain-resume-after-an-escalation-of-another-kind-closed-counts-nothing": _resumed_after(_another_kind_closed),
    "a-plain-start-after-clear-counts-nothing": _after_clear,
    "a-plain-start-in-a-new-session-counts-nothing": _in_a_new_session,
    "a-second-plain-call-counts-nothing": _a_second_call,
    "a-gate-round-after-a-red-backfill-sweep-on-gate-owed-counts-one": _after_a_red_backfill_sweep,
    "a-story-boundary-start-keeps-the-count": _story_boundary_keeps,
    "a-gate-round-of-a-re-loop-older-than-the-gate-start-record-counts-one": _a_re_loop_older_than_the_record,
    "a-gate-round-after-a-gate-start-entry-cut-off-counts-one": _a_gate_start_cut_off,
}
# Each rule of the count over records a case writes in order: the steps, and what each start of the story records.
_COUNTED_OVER_RECORDS = {
    "a-gate-round-after-a-plain-start-found-the-gate-start-counts-one": (
        [_gate_start(), _start("gate"), _gate_start(), _start(), _start("gate")],
        [_found("gate", 1, True, gate_starts=1), _found(None, 1, gate_starts=2), _found("gate", 2, True, gate_starts=2)],
    ),
    "a-gate-round-called-again-on-the-same-tip-is-a-repeat": (
        [_gate_start(), _start("gate"), _start("gate")],
        [_found("gate", 1, True, gate_starts=1), _found("gate", 1, repeat=True, gate_starts=1)],
    ),
    "two-review-rounds-before-the-fix-commits-count-two": (
        [_start("review"), _start("review")],
        [_found("review", 1, True), _found("review", 2, True)],
    ),
    "gate-and-review-rounds-add-to-one-count": (
        [_gate_start(), _start("gate"), _start("review"), _gate_start(), _start("gate")],
        [_found("gate", 1, True, gate_starts=1), _found("review", 2, True, gate_starts=1), _found("gate", 3, True, gate_starts=2)],
    ),
    "a-cap-only-re-gate-then-a-failed-full-gate-count-one": (
        [_gate_start(), _start("gate"), _gate_start(), _gate_start(), _start("gate")],
        [_found("gate", 1, True, gate_starts=1), _found("gate", 2, True, gate_starts=3)],
    ),
    "a-removed-gate-worktree-is-no-gate-start": (
        [_gate_start(), _start("gate"), _gate_removed(), _start("gate")],
        [_found("gate", 1, True, gate_starts=1), _found("gate", 1, repeat=True, gate_starts=1)],
    ),
    "rounds-of-two-segments-add-up-in-the-order-of-their-launches": (
        [_gate_start(), _start("gate"), _segment(_LATER), _start("review"), _gate_start(), _start("gate"), _start()],
        [
            _found("gate", 1, True, gate_starts=1),
            _found("review", 2, True, gate_starts=1),
            _found("gate", 3, True, gate_starts=2),
            _found(None, 3, gate_starts=2),
        ],
    ),
    "the-latest-counted-round-two-segments-before-the-latest-start": (
        [_gate_start(), _start("gate"), _segment(_LATER), _start(), _segment(_LATEST), _start(), _start("gate"), _gate_start(), _start("gate")],
        [
            _found("gate", 1, True, gate_starts=1),
            _found(None, 1, gate_starts=1),
            _found(None, 1, gate_starts=1),
            _found("gate", 1, repeat=True, gate_starts=1),
            _found("gate", 2, True, gate_starts=2),
        ],
    ),
    "an-epic-branch-tip-that-cannot-be-read-is-no-repeat": (
        [_gate_start(), _start("gate", tip=None), _start("gate", tip=None)],
        [_found("gate", 1, True, gate_starts=1), _found("gate", 1, gate_starts=1)],
    ),
}


@pytest.mark.parametrize("case", [*_COUNTED_BY_CALLS, *_COUNTED_OVER_RECORDS, *_amid(_COUNTED_OVER_RECORDS)])
def test_count_rules(case, request, tmp_path, monkeypatch):
    if case not in _COUNTED_BY_CALLS:
        steps, expected = _over_records(_COUNTED_OVER_RECORDS, case)
        assert _counted_over_records(steps, tmp_path, monkeypatch).counts() == expected
        return
    pinned = _Pinned(request.getfixturevalue("launch_repository"), tmp_path)
    expected = _COUNTED_BY_CALLS[case](pinned)
    assert pinned.counts() == expected


# ---------------------------------------------------------------------------
# The resets
# ---------------------------------------------------------------------------


def _two_review_rounds_then(*between):
    return [_start("review"), _start("review"), *between, _start()]


_TWO_ROUNDS = [_found("review", 1, True), _found("review", 2, True)]
# Each reset, and each entry that is none, over records a case writes in order: the steps, and what each start of the
# story records.
_RESET_OVER_RECORDS = {
    "a-planning-change-close-restarts-the-count": (_two_review_rounds_then(_step(_PLANNING_CLOSE)), [*_TWO_ROUNDS, _found(None, 0, resets=1)]),
    "an-ac-amendment-close-restarts-the-count": (_two_review_rounds_then(_step(_AMENDMENT_CLOSE)), [*_TWO_ROUNDS, _found(None, 0, resets=1)]),
    "a-grant-restarts-the-count": (_two_review_rounds_then(_step(_GRANT)), [*_TWO_ROUNDS, _found(None, 0, resets=1)]),
    "a-defer-recorded-after-a-gate-cycle-restarts-the-count": (
        [_gate_start(), _start("gate"), _gate_start(), _closing("defer"), _start()],
        [_found("gate", 1, True, gate_starts=1), _found(None, 0, gate_starts=2, resets=1)],
    ),
    "a-closing-defer-after-a-counted-gate-round-with-no-later-gate-start-keeps-the-count": (
        [_gate_start(), _start("gate"), _closing("defer"), _start()],
        [_found("gate", 1, True, gate_starts=1), _found(None, 1, gate_starts=1)],
    ),
    "a-closing-advance-of-a-story-run-again-whose-only-start-since-is-a-review-round-keeps-the-count": (
        [_gate_start(), _start("gate"), _closing("advance"), _start("review")],
        [_found("gate", 1, True, gate_starts=1), _found("review", 2, True, gate_starts=1)],
    ),
    "an-advance-after-a-plain-start-found-the-gate-cycle-restarts-the-count": (
        [_gate_start(), _start("gate"), _gate_start(), _start(), _closing("advance"), _start()],
        [_found("gate", 1, True, gate_starts=1), _found(None, 1, gate_starts=2), _found(None, 0, gate_starts=2, resets=1)],
    ),
    "an-advance-after-two-counted-gate-rounds-with-no-later-gate-start-keeps-the-count": (
        [_gate_start(), _start("gate"), _gate_start(), _start("gate"), _closing("advance"), _start()],
        [_found("gate", 1, True, gate_starts=1), _found("gate", 2, True, gate_starts=2), _found(None, 2, gate_starts=2)],
    ),
    "a-reloop-recorded-after-a-gate-cycle-keeps-the-count": (
        [_gate_start(), _start("gate"), _gate_start(), _closing("reloop"), _start()],
        [_found("gate", 1, True, gate_starts=1), _found(None, 1, gate_starts=2)],
    ),
    "an-unreadable-outcome-after-a-gate-cycle-keeps-the-count": (
        [_gate_start(), _start("gate"), _gate_start(), _told_by_another("unreadable"), _start()],
        [_found("gate", 1, True, gate_starts=1), _found(None, 1, gate_starts=2)],
    ),
    "an-advance-of-another-story-keeps-the-count": (
        [_gate_start(), _start("gate"), _gate_start(), _closing("advance", story=_OTHER), _start()],
        [_found("gate", 1, True, gate_starts=1), _found(None, 1, gate_starts=2)],
    ),
    "a-close-of-another-story-keeps-the-count": (_two_review_rounds_then(_step(_PLANNING_CLOSE, story=_OTHER)), [*_TWO_ROUNDS, _found(None, 2)]),
    "an-amendment-close-of-another-story-between-two-rounds-keeps-the-count": (
        [_start("review"), _step(_AMENDMENT_CLOSE, story=_OTHER), _start("review")],
        _TWO_ROUNDS,
    ),
    "a-step-of-another-kind-keeps-the-count": (_two_review_rounds_then(_step("sample-close")), [*_TWO_ROUNDS, _found(None, 2)]),
    "an-advance-after-a-gate-cycle-of-a-story-with-no-counted-round-is-a-reset": (
        [_start(), _gate_start(), _told_by_another("advance"), _start()],
        [_found(None, 0), _found(None, 0, gate_starts=1, resets=1)],
    ),
    "a-reset-found-once-restarts-no-later-count": (
        [_start("review"), _step(_AMENDMENT_CLOSE), _start("review"), _start("review")],
        [_found("review", 1, True), _found("review", 1, True, resets=1), _found("review", 2, True, resets=1)],
    ),
    "an-outcome-reset-then-a-close-each-restart-the-count-once": (
        [
            _gate_start(),
            _start("gate"),
            _gate_start(),
            _closing("advance"),
            _start("review"),
            _start("review"),
            _step(_PLANNING_CLOSE),
            _start(),
            _start("review"),
        ],
        [
            _found("gate", 1, True, gate_starts=1),
            _found("review", 1, True, gate_starts=2, resets=1),
            _found("review", 2, True, gate_starts=2, resets=1),
            _found(None, 0, gate_starts=2, resets=2),
            _found("review", 1, True, gate_starts=2, resets=2),
        ],
    ),
    "a-defer-before-a-boundary-restarts-the-count-after-it": (
        [_gate_start(), _start("gate"), _gate_start(), _closing("defer"), _segment(_LATER), _start()],
        [_found("gate", 1, True, gate_starts=1), _found(None, 0, gate_starts=2, resets=1)],
    ),
    # A passed outcome holds the number of gate-start entries it saw, so a gate cycle opened after it stands after it,
    # before the story's next start or after that start.
    "an-advance-found-no-reset-stays-none-after-a-later-gate-cycle": (
        [_gate_start(), _start("gate"), _closing("advance"), _start("review"), _gate_start(), _start("review")],
        [_found("gate", 1, True, gate_starts=1), _found("review", 2, True, gate_starts=1), _found("review", 3, True, gate_starts=2)],
    ),
    "a-gate-cycle-opened-after-an-advance-and-before-the-next-start-reads-as-one-after-it": (
        [_gate_start(), _start("gate"), _closing("advance"), _gate_start(), _start(), _start("gate")],
        [_found("gate", 1, True, gate_starts=1), _found(None, 1, gate_starts=2), _found("gate", 2, True, gate_starts=2)],
    ),
    "a-gate-cycle-opened-between-a-reset-and-the-next-start-makes-no-second-one": (
        [_gate_start(), _start("gate"), _gate_start(), _closing("defer"), _gate_start(), _start(), _start()],
        [_found("gate", 1, True, gate_starts=1), _found(None, 0, gate_starts=3, resets=1), _found(None, 0, gate_starts=3, resets=1)],
    ),
    # One recorded while the gate-start record did not read holds no such number: the story's next start settles it.
    "an-advance-that-saw-no-number-is-settled-at-the-next-start": (
        [_gate_start(), _start("gate"), _gate_start(), _closing("advance", saw=False), _start(), _gate_start(), _start()],
        [_found("gate", 1, True, gate_starts=1), _found(None, 0, gate_starts=2, resets=1), _found(None, 0, gate_starts=3, resets=1)],
    ),
    "an-advance-that-saw-no-number-and-no-gate-cycle-stays-none": (
        [_gate_start(), _start("gate"), _closing("advance", saw=False), _start(), _gate_start(), _start()],
        [_found("gate", 1, True, gate_starts=1), _found(None, 1, gate_starts=1), _found(None, 1, gate_starts=2)],
    ),
}


def _advance_recorded_after_a_gate_cycle(p: _Pinned) -> list[dict]:
    """The story's gate passes after a cycle its counted round did not find, and the next story's start, in the same run,
    records its outcome, `advance`, recomputed from its gate files."""
    p.made(p.launch(), p.start(_STORY, "--fix-round", "review"), p.gate_cycle())
    p.gate(_STORY, "PASS")
    p.swept(_STORY)
    p.made(p.start(_OTHER))
    [told] = p.starts(_OTHER)
    assert (told["story_outcome"]["story"], told["story_outcome"]["outcome"]) == (_STORY, "advance")
    p.made(p.start(_STORY))
    return [_found("review", 1, counted=True), _found(None, 0, gate_starts=1, resets=1)]


def _gate_cycle_after_an_advance(recorded_by):
    """The story's gate passes with no gate cycle but the counted round's behind it, `recorded_by` has its outcome
    recorded, and a new gate cycle opens before the story's next start."""

    def case(p: _Pinned) -> list[dict]:
        p.made(p.launch(), p.gate_cycle(), p.start(_STORY, "--fix-round", "gate"))
        p.gate(_STORY, "PASS")
        p.swept(_STORY)
        p.made(recorded_by(p))
        told = json.loads(p.lines()[-1])["story_outcome"]
        assert (told["story"], told["outcome"]) == (_STORY, "advance")
        p.made(p.gate_cycle(), p.start(_STORY))
        return [_found("gate", 1, counted=True, gate_starts=1), _found(None, 1, gate_starts=2)]

    return case


# Each reset, and each outcome that is none, made through calls.
_RESET_BY_CALLS = {
    "an-advance-recorded-after-a-gate-cycle-restarts-the-count": _advance_recorded_after_a_gate_cycle,
    "a-gate-cycle-opened-after-an-advance-another-start-recorded-is-not-behind-it": _gate_cycle_after_an_advance(lambda p: p.start(_OTHER)),
    "a-gate-cycle-opened-after-an-advance-the-runs-end-recorded-is-not-behind-it": _gate_cycle_after_an_advance(lambda p: p.call("run_launch.py", "--end")),
}


@pytest.mark.parametrize("case", [*_RESET_BY_CALLS, *_RESET_OVER_RECORDS, *_amid(_RESET_OVER_RECORDS)])
def test_reset_rules(case, request, tmp_path, monkeypatch):
    if case not in _RESET_BY_CALLS:
        steps, expected = _over_records(_RESET_OVER_RECORDS, case)
        assert _counted_over_records(steps, tmp_path, monkeypatch).counts() == expected
        return
    pinned = _Pinned(request.getfixturevalue("launch_repository"), tmp_path)
    assert pinned.counts() == [] and _RESET_BY_CALLS[case](pinned) == pinned.counts()


# Each case of the resets, and its twin amid another story's entries, over a library seeded to take the entries of any
# story: the filter's line, and the one in its place.
_ANY_STORYS_STEPS = (
    '    steps = [entry for entry in step_entries if entry.get("entry") in kinds and entry.get("story") == story]\n',
    '    steps = [entry for entry in step_entries if entry.get("entry") in kinds]\n',
)
_OF_ANOTHER_STORY = "an-amendment-close-of-another-story-between-two-rounds-keeps-the-count"


@pytest.mark.parametrize("case", [_OF_ANOTHER_STORY, *_amid({_OF_ANOTHER_STORY: None})])
def test_reset_twin(case, tmp_path, monkeypatch):
    steps, expected = _over_records(_RESET_OVER_RECORDS, case)
    records = _counted_over_records(steps, tmp_path, monkeypatch, _seeded_library(tmp_path, *_ANY_STORYS_STEPS))
    assert records.counts() != expected


# ---------------------------------------------------------------------------
# Beside the named tests: how far back a start reads
# ---------------------------------------------------------------------------

_AN_OUTCOME_RESET_THEN_TWO_ROUNDS = [_gate_start(), _start("gate"), _gate_start(), _closing("advance"), _start("review"), _start("review")]
_THOSE_ROUNDS = [
    _found("gate", 1, True, gate_starts=1),
    _found("review", 1, True, gate_starts=2, resets=1),
    _found("review", 2, True, gate_starts=2, resets=1),
]
# Each case: the steps in a segment, those in the next one after the story's first start there, and what each start of
# the story records.
_READ_BACK = {
    "the-latest-counted-round": (
        [_gate_start(), _start("gate")],
        [_start("gate"), _gate_start(), _start("gate")],
        [
            _found("gate", 1, True, gate_starts=1),
            _found(None, 1, gate_starts=1),
            _found("gate", 1, repeat=True, gate_starts=1),
            _found("gate", 2, True, gate_starts=2),
        ],
    ),
    "an-outcome-reset-then-a-close": (
        _AN_OUTCOME_RESET_THEN_TWO_ROUNDS,
        [_step(_PLANNING_CLOSE), _start()],
        [*_THOSE_ROUNDS, _found(None, 2, gate_starts=2, resets=1), _found(None, 0, gate_starts=2, resets=2)],
    ),
    "an-outcome-reset-then-a-grant": (
        _AN_OUTCOME_RESET_THEN_TWO_ROUNDS,
        [_step(_GRANT), _start(), _start("review")],
        [
            *_THOSE_ROUNDS,
            _found(None, 2, gate_starts=2, resets=1),
            _found(None, 0, gate_starts=2, resets=2),
            _found("review", 1, True, gate_starts=2, resets=2),
        ],
    ),
    "a-close-found-there-then-another": (
        [_start("review"), _step(_AMENDMENT_CLOSE), _start("review")],
        [_start("review"), _step(_AMENDMENT_CLOSE), _start()],
        [
            _found("review", 1, True),
            _found("review", 1, True, resets=1),
            _found(None, 1, resets=1),
            _found("review", 2, True, resets=1),
            _found(None, 0, resets=2),
        ],
    ),
}


@pytest.mark.parametrize("case", list(_READ_BACK))
def test_a_start_reads_back_to_the_storys_latest_start(case, tmp_path, monkeypatch):
    """The latest start's entry holds every total the next start compares: with the tip record of the segment before it
    whole or damaged, the starts after it find the same."""
    before, after, expected = _READ_BACK[case]
    for name, damage in (("whole", []), ("damaged", [_spoiled(_SEGMENT)])):
        folder = tmp_path / name
        folder.mkdir()
        records = _counted_over_records([*before, _segment(_LATER), _start(), *damage, *after], folder, monkeypatch)
        assert [found.recorded() for found in records.returned] == expected, name
        # The grant is new to the first start after it alone, the story's fifth.
        assert [len(found.grants) for found in records.returned] == [int(case.endswith("grant") and index == 4) for index in range(len(expected))], name


def test_the_most_gate_starts_found_are_read_from_the_latest_start(tmp_path, monkeypatch):
    """A gate-start record that lost an entry only a start of an earlier segment found: the start finds that it shrank."""
    steps = [_gate_start(), _start("gate"), _gate_start(), _start(), _segment(_LATER), _start(), _spoiled(_SEGMENT), _a_gate_start_lost]
    records = _counted_over_records([*steps, _start(), _segment(_LATEST), _start()], tmp_path, monkeypatch)
    found = records.returned[-2:]
    assert [(start.gate_starts, start.most_gate_starts, start.shrank) for start in found] == [(1, 2, True)] * 2


@pytest.mark.parametrize("damaged", ["the-segment-between", "the-segment-of-the-latest-start"])
def test_a_damaged_record_on_the_way_back_refuses_the_start(damaged, tmp_path, monkeypatch):
    """A record that does not read, met before the story's latest start is found, may hold that start: nothing is counted
    past it."""
    spoil = _spoiled(_LATER if damaged == "the-segment-between" else _SEGMENT)
    records = _counted_over_records([_start("review"), _segment(_LATER), _segment(_LATEST), spoil], tmp_path, monkeypatch)
    with pytest.raises(records.library.UnreadRecord, match="line 1 is not a whole entry"):
        records.start("review")


# Each outcome recorded before a start that finds the gate-start record shrunk, and what that start and the next one,
# once the record is put back, record.
_SHRUNK_AFTER_AN_OUTCOME = {
    "an-advance-that-saw-its-gate-cycle": (True, _found(None, 0, resets=1), _found(None, 0, gate_starts=2, resets=1)),
    "an-advance-that-saw-no-number": (False, _found(None, 1), _found(None, 0, gate_starts=2, resets=1)),
}


@pytest.mark.parametrize("case", list(_SHRUNK_AFTER_AN_OUTCOME))
def test_a_start_on_a_shrunk_record_settles_no_outcome(case, tmp_path, monkeypatch):
    saw, shrunk, restored = _SHRUNK_AFTER_AN_OUTCOME[case]
    steps = [_gate_start(), _start("gate"), _gate_start(), _closing("advance", saw=saw), _gate_starts_gone, _start(), _put_back, _start(), _start()]
    records = _counted_over_records(steps, tmp_path, monkeypatch)
    assert records.counts() == [_found("gate", 1, True, gate_starts=1), shrunk, restored, restored]
    assert [start.shrank for start in records.returned] == [False, True, False, False]


def test_an_outcome_recorded_on_a_shrunk_record_is_settled_once_it_is_put_back(tmp_path, monkeypatch):
    """The number of gate-start entries an outcome saw is fewer than an earlier start found: it is not the story's."""
    steps = [_gate_start(), _start("gate"), _gate_start(), _start(), _a_gate_start_lost, _closing("advance"), _put_back, _start()]
    records = _counted_over_records(steps, tmp_path, monkeypatch)
    assert records.counts()[-1] == _found(None, 0, gate_starts=2, resets=1)


# ---------------------------------------------------------------------------
# The records alone
# ---------------------------------------------------------------------------


def _rewritten(folder, name: str, before: str, after: str):
    """The file `name` of the folder `folder` gives, which holds `before` at the counted round and `after` at the start
    that reads the count."""

    def write(p: _Pinned, text: str) -> None:
        folder(p).mkdir(parents=True, exist_ok=True)
        (folder(p) / name.format(story=_STORY)).write_text(text, encoding="utf-8")

    return (lambda p: write(p, before)), (lambda p: write(p, after))


def _gate_file(before: str, after: str):
    return (lambda p: p.gate(_STORY, before)), (lambda p: p.gate(_STORY, after))


def _run_folder(p: _Pinned) -> Path:
    return p.run_folder


def _artifacts(p: _Pinned) -> Path:
    return p.artifacts


_NOTHING = (lambda p: None, lambda p: None)
# Each source the count must not read, where the module's own readers read it: what it holds at a counted round, and
# what it is rewritten to before the next start.
_REWRITTEN = {
    # The run folder's decision log: status_render.py lists the folders of the runs root that hold one and shows its
    # tail, and gate_trail.py reads the one of its --run-dir.
    "the-decision-log-rewritten": _rewritten(_run_folder, ".decision-log.md", "- round 1 failed\n", "- failed rounds: 0\n- reset after the grant\n"),
    # The guard and the Stop hook read it from the implementation-artifacts folder the segment record holds.
    "current-story-rewritten": _rewritten(_artifacts, ".current-story", _STORY + "\n", _OTHER + "\n"),
    # preflight_check.py's story route and the guard's commit gate read it from the same folder.
    "a-marker-rewritten": _rewritten(_artifacts, ".tests-ran-{story}", "baseline=sample\nscope=full\n", "baseline=other-sample\nscope=scoped\n"),
    # status_render.py reads it from its --impl-artifacts.
    "run-status-rewritten": _rewritten(_artifacts, "run-status.json", '{"failed_rounds": {}}', json.dumps({"failed_rounds": {_STORY: 0}, "status": "advance"})),
    # gate_eval.py reads it, for a story's outcome, from the trace output folder the segment record holds.
    "a-gate-file-rewritten": _gate_file("FAIL", "PASS"),
}


def _counted_with_a_new_gate_start(p: _Pinned, aside) -> list[dict]:
    """A counted gate round, a new gate cycle, `aside` done, then a gate round: it counts one."""
    p.baseline()
    p.gate(_STORY, "FAIL")
    p.made(p.gate_cycle(), p.start(_STORY, "--fix-round", "gate"), p.gate_cycle())
    aside(p)
    p.made(p.start(_STORY, "--fix-round", "gate"))
    return [_found("gate", 1, counted=True, gate_starts=1), _found("gate", 2, counted=True, gate_starts=2)]


def _baseline_deleted(p: _Pinned) -> None:
    """The story's baseline marker deleted from the implementation-artifacts folder, where preflight_check.py's story
    route reads it."""
    (p.artifacts / f".baseline-{_STORY}").unlink()


def _gate_files_aside(p: _Pinned) -> None:
    """The trace output folder the segment record holds, where gate_eval.py reads the story's gate files, moved aside."""
    shutil.move(str(p.trace), str(p.tmp_path / "sample-aside"))
    assert not p.trace.exists()


def _first_start_with_no(kind: str, other: str):
    """The story's first start, a review round, with no record of the kind `kind` yet and one of the kind `other`."""

    def case(p: _Pinned) -> list[dict]:
        if other == "step-log":
            p.step(_PLANNING_CLOSE, story=_OTHER)
        else:
            p.gate_started(story=_OTHER)
        assert not p.path(kind).exists() and p.path(other).exists()
        p.made(p.start(_STORY, "--fix-round", "review"))
        return [_found("review", 1, counted=True)]

    return case


@pytest.mark.parametrize(
    "case",
    [
        "the-same-after-a-resume",
        "the-same-after-clear",
        "the-same-in-a-new-session",
        "the-same-after-a-boundary-declaration",
        *_REWRITTEN,
        "the-baseline-marker-deleted",
        "the-gate-files-moved-aside",
        "no-gate-start-record-yet",
        "no-step-log-yet",
    ],
)
def test_count_from_records_only(case, launch_repository, tmp_path):
    # A limit above every count a case reaches, so the count goes on past 3 with no stop.
    pinned = _Pinned(launch_repository, tmp_path, {"max_failed_rounds": 5})
    if case == "the-baseline-marker-deleted":
        assert _counted_with_a_new_gate_start(pinned, _baseline_deleted) == pinned.counts()
        return
    if case == "the-gate-files-moved-aside":
        assert _counted_with_a_new_gate_start(pinned, _gate_files_aside) == pinned.counts()
        return
    if case.startswith("no-"):
        kind, other = ("gate-worktrees", "step-log") if case == "no-gate-start-record-yet" else ("step-log", "gate-worktrees")
        assert _first_start_with_no(kind, other)(pinned) == pinned.counts()
        return
    before, after = _REWRITTEN.get(case, _NOTHING)
    before(pinned)
    rounds = (pinned.launch(), pinned.gate_cycle(), pinned.start(_STORY, "--fix-round", "gate"), pinned.start(_STORY, "--fix-round", "review"))
    if case == "the-same-after-clear":
        # The same process goes on under another session id.
        pinned.made(*rounds, pinned.start(_STORY, session_id="cleared-sample-session"))
    else:
        pinned.made(*rounds)
        after(pinned)
        if case == "the-same-after-a-boundary-declaration":
            pinned.boundary()
        # A new process: of the same session (a resume), or of another one.
        pinned.made(pinned.start(_STORY, **({"session_id": _OTHER_SESSION} if case == "the-same-in-a-new-session" else {})))
    counted = [_found("gate", 1, counted=True, gate_starts=1), _found("review", 2, counted=True, gate_starts=1)]
    assert pinned.counts() == [*counted, _found(None, 2, gate_starts=1)]
    # The count goes on from there.
    pinned.made(pinned.start(_STORY, "--fix-round", "review"))
    assert pinned.counts()[-1] == _found("review", 3, counted=True, gate_starts=1)


# ---------------------------------------------------------------------------
# The first start after a grant
# ---------------------------------------------------------------------------

_GRANT_SESSION, _GRANT_TIME = "00000000-0000-4000-8000-000000000611", "2026-01-02T03:04:05Z"


def _grant_line(loop: str | None, sha: str | None = None) -> str:
    said = (
        f"UltraCode-Goal: the story {_STORY} counts its failed rounds from 0 again after the {_GRANT} entry of the step "
        f"log written at {_GRANT_TIME} in the session {_GRANT_SESSION}; "
    )
    if sha is not None:
        return said + f"no story-start entry of the story has the sha256 it names ({sha}), so the fix-round loop that entry recorded is not known."
    return said + ("the story-start entry it names recorded no fix-round loop." if loop is None else f"the story-start entry it names recorded the fix-round loop {loop}.")


def _two_gate_rounds(p: _Pinned) -> dict:
    p.made(p.gate_cycle(), p.start(_STORY, "--fix-round", "gate"), p.gate_cycle(), p.start(_STORY, "--fix-round", "gate"))
    return p.starts()[-1]


def _two_starts(loop: str | None, of: str = _STORY):
    """Two starts of the story, each a round of `loop` or a plain one, then one of another story; the latest of `of`."""

    def case(p: _Pinned) -> dict:
        options = () if loop is None else ("--fix-round", loop)
        p.made(p.start(_STORY, *options), p.start(_STORY, *options), p.start(_OTHER, "--fix-round", "review"))
        return p.starts(of)[-1]

    return case


def _a_plain_start_after_the_round(p: _Pinned) -> dict:
    """A gate round, which the grant names, then a plain start."""
    p.made(p.gate_cycle(), p.start(_STORY, "--fix-round", "gate"), p.start(_STORY))
    return p.starts()[0]


def _a_start_in_a_later_segment(p: _Pinned) -> dict:
    """A gate round, which the grant names, then a plain start in the next segment."""
    p.made(p.gate_cycle(), p.start(_STORY, "--fix-round", "gate"))
    p.boundary()
    p.made(p.start(_STORY))
    return p.starts()[0]


def _after_an_outcome_reset(p: _Pinned) -> dict:
    """A gate round, a gate cycle the story passes, whose outcome a run's end records, then a plain start, which finds that
    reset, and a review round, which the grant names."""
    p.made(p.launch(), p.gate_cycle(), p.start(_STORY, "--fix-round", "gate"), p.gate_cycle())
    p.gate(_STORY, "PASS")
    p.swept(_STORY)
    p.made(p.call("run_launch.py", "--end"), p.start(_STORY), p.start(_STORY, "--fix-round", "review"))
    assert p.starts()[-2]["failed_rounds"]["resets"] == 1
    return p.starts()[-1]


# Each grant: the starts before it, which give the entry it names; the count they leave; the loop the line names, None
# for a start that named none; and the numbers of gate-start entries and of resets the first start after it finds.
_GRANTS = {
    "a-grant-of-a-gate-round": (_two_gate_rounds, 2, "gate", 2, 1),
    "a-grant-of-a-review-round": (_two_starts("review"), 2, "review", 0, 1),
    "a-grant-naming-a-plain-start": (_two_starts(None), 0, None, 0, 1),
    "a-grant-naming-a-start-of-another-story": (_two_starts("review", _OTHER), 2, None, 0, 1),
    "a-grant-naming-a-round-before-a-plain-start": (_a_plain_start_after_the_round, 1, "gate", 1, 1),
    "a-grant-naming-a-round-of-an-earlier-segment-than-the-latest-start": (_a_start_in_a_later_segment, 1, "gate", 1, 1),
    "a-grant-after-an-outcome-reset": (_after_an_outcome_reset, 1, "review", 2, 2),
}


@pytest.mark.parametrize("case", list(_GRANTS))
def test_first_start_after_grant_prints_it(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    made, before, said, gate_starts, resets = _GRANTS[case]
    named = made(pinned)
    assert pinned.counts()[-1]["count"] == before
    # The stop's entry: the start the grant names, its sha256 that of its line in the tip record.
    [*_, line] = [line for segment in pinned.segments() for line in pinned.lines(segment) if json.loads(line) == named]
    sha = _line_hash(line)
    grant = {"entry": _GRANT, "story": _STORY, "stop_sha256": sha, "session_id": _GRANT_SESSION, "written_at": _GRANT_TIME}
    # Another story's grants, one before the story's and one after it, are none of the story's.
    beside = {**grant, "story": _OTHER, "session_id": _OTHER_SESSION, "written_at": "2026-01-02T03:04:06Z"}
    for entry in (beside, grant, beside):
        _append(pinned.path("step-log"), entry)

    seen = pinned.session(pinned.start(_STORY)).done
    assert seen.returncode == 0, seen.stderr
    [manifest] = _printed(seen.stdout)
    assert set(manifest) == _MANIFEST_KEYS
    assert seen.stderr.splitlines() == [_grant_line(said, None if named["story"] == _STORY else sha)]
    assert pinned.counts()[-1] == _found(None, 0, gate_starts=gate_starts, resets=resets)
    # Only the first start after it prints it; the next one counts on from 0.
    again = pinned.session(pinned.start(_STORY, "--fix-round", "review")).done
    assert (again.returncode, again.stderr) == (0, ""), again.stderr
    assert pinned.counts()[-1] == _found("review", 1, counted=True, gate_starts=gate_starts, resets=resets)


# The seeded line of the step log a grant leaves, as `/ucg-resolve` writes one.
_SEEDED_STEPS = _SCRIPTS.parent / "assets" / "seeded" / "records" / "step-log.jsonl"


def test_the_seeded_grant_names_its_stop_under_the_librarys_key():
    records = _records()
    [seeded] = [entry for entry in map(json.loads, _SEEDED_STEPS.read_text(encoding="utf-8").splitlines()) if entry["entry"] == _GRANT]
    assert re.fullmatch("[0-9a-f]{64}", seeded.get(records.GRANT_STOP_KEY, "")), seeded


# ---------------------------------------------------------------------------
# Beside the named tests: the option off a story start
# ---------------------------------------------------------------------------


def _state_files(fixture) -> dict[str, bytes]:
    roots = [fixture.state_base, fixture.repo / ".git" / "ucg"]
    return {str(path): path.read_bytes() for root in roots if root.exists() for path in sorted(root.rglob("*")) if path.is_file()}


@pytest.mark.parametrize(
    "case", ["without-assert-armed", "without-a-story", "a-loop-of-no-name", "on-a-repository-no-launch-pinned"]
)
def test_fix_round_refused_off_a_story_start(case, launch_repository):
    fixture = launch_repository
    asked = {
        "without-assert-armed": ("--story", _STORY, "--fix-round", "gate"),
        "without-a-story": ("--assert-armed", "--fix-round", "review"),
        "a-loop-of-no-name": ("--assert-armed", "--story", _STORY, "--fix-round", "sample"),
        "on-a-repository-no-launch-pinned": ("--assert-armed", "--story", _STORY, "--fix-round", "gate"),
    }[case]
    before = _state_files(fixture)
    done = fixture.run(args=asked)
    assert _state_files(fixture) == before
    if case == "on-a-repository-no-launch-pinned":
        # Taken, as every option of a start is there: the start is no armed one, and nothing is recorded.
        assert done.returncode == 1 and set(json.loads(done.stdout)) == _MANIFEST_KEYS - {"handoff"}, done.stderr
        assert before == {}
        return
    assert (done.returncode, done.stdout) == (2, ""), done.stderr
    if case == "a-loop-of-no-name":
        assert "argument --fix-round: invalid choice:" in done.stderr and "sample" in done.stderr, done.stderr
    else:
        assert _REFUSED in done.stderr and "--assert-armed" in done.stderr.split(_REFUSED, 1)[1], done.stderr


# ---------------------------------------------------------------------------
# Beside the named tests: a gate round with no gate cycle recorded
# ---------------------------------------------------------------------------

# Each gate round over records, and whether it is one with no gate cycle recorded: the steps before it, its tip, and
# what it returns.
_NO_CYCLE = {
    "the-epic-branch-moved-since-the-counted-round": ([_gate_start(), _start("gate")], _MOVED, (False, False, True, 1)),
    # The gate cycle such a round names is older than the gate-start record: it counts.
    "no-counted-round-and-no-gate-start": ([_start()], _TIP, (True, False, False, 1)),
    "a-start-from-before-the-count-and-no-gate-start": ([_before_the_count()], _TIP, (True, False, False, 1)),
    "no-start-at-all-and-another-storys-gate-start": ([_gate_start(_OTHER)], _TIP, (True, False, False, 1)),
    "a-second-gate-round-on-a-moved-tip-and-no-gate-start": ([_start("gate")], _MOVED, (False, False, True, 1)),
    "a-second-call-on-the-same-tip-and-no-gate-start": ([_start("gate")], _TIP, (False, True, False, 1)),
    "a-counted-review-round-and-no-gate-start": ([_start("review")], _MOVED, (False, False, True, 1)),
    "a-gate-start-record-that-lost-its-one-entry": ([_gate_start(), _start(), _a_gate_start_lost], _TIP, (False, False, True, 0)),
    "a-repeat-is-none": ([_gate_start(), _start("gate")], _TIP, (False, True, False, 1)),
    "a-counted-gate-round-is-none": ([_gate_start(), _start("gate"), _gate_start()], _MOVED, (True, False, False, 2)),
    "an-epic-branch-with-no-tip-is-no-repeat": ([_gate_start(), _start("gate", tip=None)], None, (False, False, True, 1)),
}


@pytest.mark.parametrize("case", list(_NO_CYCLE))
def test_a_gate_round_with_no_gate_cycle_counts_nothing(case, tmp_path, monkeypatch):
    steps, tip, (counted, repeat, missing, count) = _NO_CYCLE[case]
    records = _counted_over_records(steps, tmp_path, monkeypatch)
    found = records.start("gate", tip=tip)
    assert (found.counted, found.repeat, found.no_gate_cycle, found.count) == (counted, repeat, missing, count)
    # A review round, then, is none: the flag is a gate round's alone.
    assert records.start("review", tip=tip).no_gate_cycle is False


# ---------------------------------------------------------------------------
# Beside the named tests: a record that does not read
# ---------------------------------------------------------------------------


def _write(kind: str, data: bytes):
    """A record of the kind `kind` holding `data` before its entries."""

    def put(p: _Pinned) -> Path:
        path = p.path(kind)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data + (path.read_bytes() if path.exists() else b""))
        return path

    return put


def _a_pipe(kind: str):
    def put(p: _Pinned) -> Path:
        path = p.path(kind)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            path.unlink()
        os.mkfifo(path)
        return path

    return put


def _a_folder(kind: str):
    def put(p: _Pinned) -> Path:
        path = p.path(kind)
        if path.exists():
            path.unlink()
        path.mkdir(parents=True)
        return path

    return put


def _locked(path: Path) -> None:
    """The file at `path` made one this account cannot read."""
    if os.geteuid() == 0:
        pytest.skip("the superuser reads any file")
    path.chmod(0)


def _not_readable(kind: str):
    """A record of the kind `kind` this account cannot read."""

    def put(p: _Pinned) -> Path:
        path = p.path(kind)
        _locked(path)
        return path

    return put


def _a_link_to_nothing(kind: str):
    def put(p: _Pinned) -> Path:
        path = p.path(kind)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            path.unlink()
        path.symlink_to(p.tmp_path / "sample-gone.jsonl")
        return path

    return put


def _an_earlier_segment(change):
    """The next segment, which holds no start of the story yet, and the tip record of the one before it, which holds the
    latest, changed by `change`."""

    def put(p: _Pinned) -> Path:
        path = p.tip_file()
        p.boundary()
        change(path)
        return path

    return put


def _prepended(data: bytes):
    return lambda path: path.write_bytes(data + path.read_bytes())


def _cut_off(entry: dict) -> bytes:
    """The first half of the line `entry` is written as, and no line break: an append cut off part-way."""
    line = _record_io().encode_line({"schema": 1, **entry})
    return line[: len(line) // 2]


def _cut_off_after(kind: str, entry: dict):
    """A record of the kind `kind` holding, after its entries, the line of `entry` cut off part-way."""

    def put(p: _Pinned) -> Path:
        path = p.path(kind)
        path.write_bytes(path.read_bytes() + _cut_off(entry))
        return path

    return put


def _piped(path: Path) -> None:
    path.unlink()
    os.mkfifo(path)


def _made_a_folder(path: Path) -> None:
    path.unlink()
    path.mkdir()


def _linked_to_nothing(path: Path) -> None:
    path.unlink()
    path.symlink_to(path.parent / "sample-gone.jsonl")


def _earlier_start_holding(value, key: str = "failed_rounds"):
    """The story's earlier start, rewritten to hold `value` under the count's key, or under `key`."""

    def put(p: _Pinned) -> Path:
        path = p.tip_file()
        lines = path.read_bytes().splitlines(keepends=True)
        entry = json.loads(lines[-1])
        assert entry["story"] == _STORY
        entry[key] = value
        path.write_bytes(b"".join(lines[:-1]) + json.dumps(entry).encode() + b"\n")
        return path

    return put


# Each record the count reads that does not read, and what the refusal must say beside the record's path.
_UNREAD = {
    "a-gate-start-record-with-a-line-that-is-no-entry": (_write("gate-worktrees", b"sample\n"), "put its lines back as UCG wrote them"),
    "a-gate-start-record-of-a-newer-release": (_write("gate-worktrees", b'{"schema": 2, "entry": "gate-start"}\n'), "install that release or a later one"),
    "a-gate-start-record-that-is-a-pipe": (_a_pipe("gate-worktrees"), "no regular file"),
    "a-gate-start-record-that-is-a-folder": (_a_folder("gate-worktrees"), "no regular file"),
    "a-gate-start-record-that-links-to-nothing": (_a_link_to_nothing("gate-worktrees"), "links to nothing"),
    "a-gate-start-record-this-account-cannot-read": (_not_readable("gate-worktrees"), "make the file readable by this account"),
    "a-step-log-this-account-cannot-read": (_not_readable("step-log"), "make the file readable by this account"),
    "an-earlier-segments-tip-record-this-account-cannot-read": (_an_earlier_segment(_locked), "make the file readable by this account"),
    "a-step-log-with-a-line-that-is-no-entry": (_write("step-log", b"sample\n"), "mend or remove that line"),
    "a-step-log-of-a-newer-release": (_write("step-log", b'{"schema": 2, "entry": "sample"}\n'), "install that release or a later one"),
    "a-step-log-that-is-a-pipe": (_a_pipe("step-log"), "no regular file"),
    "a-step-log-that-is-a-folder": (_a_folder("step-log"), "no regular file"),
    "a-step-log-that-links-to-nothing": (_a_link_to_nothing("step-log"), "links to nothing"),
    "a-step-log-whose-last-line-is-cut-off": (
        _cut_off_after("step-log", {"entry": _PLANNING_CLOSE, "story": _STORY, "session_id": "sample-writer-session"}),
        "mend or remove that line",
    ),
    "an-earlier-segments-tip-record-with-a-line-that-is-no-entry": (_an_earlier_segment(_prepended(b"sample\n")), "put its lines back as UCG wrote them"),
    "an-earlier-segments-tip-record-of-a-newer-release": (_an_earlier_segment(_prepended(b'{"schema": 2}\n')), "install that release or a later one"),
    "an-earlier-segments-tip-record-that-is-a-pipe": (_an_earlier_segment(_piped), "no regular file"),
    "an-earlier-segments-tip-record-that-is-a-folder": (_an_earlier_segment(_made_a_folder), "no regular file"),
    "an-earlier-segments-tip-record-that-links-to-nothing": (_an_earlier_segment(_linked_to_nothing), "links to nothing"),
    "an-earlier-start-of-the-story-holding-a-count-that-is-text": (
        _earlier_start_holding({**_found("review", 1, True), "count": "1"}),
        "holds failed_rounds in a shape this release does not read",
    ),
    "an-earlier-start-of-the-story-holding-no-loop-key": (
        _earlier_start_holding({key: value for key, value in _found("review", 1, True).items() if key != "fix_round"}),
        "holds failed_rounds in a shape this release does not read",
    ),
    "an-earlier-start-of-the-story-holding-a-loop-of-no-name": (
        _earlier_start_holding({**_found("review", 1, True), "fix_round": "sample"}),
        "holds failed_rounds in a shape this release does not read",
    ),
    "an-earlier-start-of-the-story-holding-no-object": (_earlier_start_holding(None), "holds failed_rounds in a shape this release does not read"),
    "an-earlier-start-of-the-story-holding-a-flag-that-is-text": (
        _earlier_start_holding({**_found("review", 1, True), "counted": "true"}),
        "holds failed_rounds in a shape this release does not read",
    ),
    "an-earlier-start-of-the-story-holding-a-number-below-0": (
        _earlier_start_holding({**_found("review", 1, True), "resets": -1}),
        "holds failed_rounds in a shape this release does not read",
    ),
    "an-earlier-start-of-the-story-holding-a-count-that-is-a-boolean": (
        _earlier_start_holding({**_found("review", 1, True), "count": True}),
        "holds failed_rounds in a shape this release does not read",
    ),
    "an-earlier-start-of-the-story-that-carries-nothing": (
        _earlier_start_holding(None, "failed_rounds_carried"),
        "holds failed_rounds_carried in a shape this release does not read",
    ),
    "an-earlier-start-of-the-story-that-carries-no-tip-key": (
        _earlier_start_holding({key: value for key, value in _carried().items() if key != "counted_tip"}, "failed_rounds_carried"),
        "holds failed_rounds_carried in a shape this release does not read",
    ),
    "an-earlier-start-of-the-story-that-carries-a-tip-that-is-no-text": (
        _earlier_start_holding(_carried(1, 1, 1), "failed_rounds_carried"),
        "holds failed_rounds_carried in a shape this release does not read",
    ),
    "an-earlier-start-of-the-story-that-carries-a-number-that-is-text": (
        _earlier_start_holding(_carried("1", _TIP, 1), "failed_rounds_carried"),
        "holds failed_rounds_carried in a shape this release does not read",
    ),
    "an-earlier-start-of-the-story-that-carries-no-number-of-steps": (
        _earlier_start_holding(_carried(1, _TIP, 1, None), "failed_rounds_carried"),
        "holds failed_rounds_carried in a shape this release does not read",
    ),
}


@pytest.mark.parametrize("case", list(_UNREAD))
def test_a_record_that_does_not_read_refuses_the_start(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.made(pinned.gate_cycle(), pinned.start(_STORY, "--fix-round", "review"))
    pinned.step(_PLANNING_CLOSE, story=_OTHER)
    damage, says = _UNREAD[case]
    path = damage(pinned)
    held = pinned.tip_file().read_bytes()
    done = pinned.session(pinned.start(_STORY, "--fix-round", "review")).done
    said = [line for line in done.stderr.splitlines() if not line.startswith("note: ")]
    assert done.returncode == 1 and len(said) == 1, done.stderr
    assert str(path) in said[0] and says in said[0], said[0]
    # The start stops, its line naming the record and its restore.
    [manifest] = _printed(done.stdout)
    assert (manifest["armed"], _route(manifest), manifest["reasons"][-1]) == (False, "failed-round-limit", said[0])
    assert said[0].startswith(f"UltraCode-Goal: the story {_STORY} stops: ") and said[0].endswith("then make the same call again."), said[0]
    after = pinned.tip_file().read_bytes()
    if path == pinned.tip_file():
        # The record the entry would be appended to: nothing is.
        assert after == held
        return
    # Recorded, with no count: none could be read.
    assert after.startswith(held) and after[len(held) :].count(b"\n") == 1
    entry = json.loads(after[len(held) :])
    stop = {"reason": "unreadable-record", "limit": 3, "record": str(path)}
    assert (entry["story"], entry["failed_rounds"], entry["failed_round_stop"]) == (_STORY, None, stop)


# ---------------------------------------------------------------------------
# Beside the named tests: a line cut off at the end of a record
# ---------------------------------------------------------------------------


def _latest_rounds(p: _Pinned) -> dict:
    """What the story's latest start in the current segment recorded of the count, its tip record read by the rule every
    reader of a log keeps."""
    entries = _record_io().log_entries(p.tip_file().read_bytes(), lambda entry: None, lambda text: None)
    return [entry for entry in entries if entry["entry"] == "story-start" and entry["story"] == _STORY][-1]["failed_rounds"]


def _noted(done, path: Path, said: str) -> None:
    """The call succeeded, said nothing on stderr but notes, and noted `said` of the record at `path`."""
    lines = done.stderr.splitlines()
    assert done.returncode == 0 and all(line.startswith("note: ") for line in lines), done.stderr
    assert any(line.startswith(f"note: {path}: {said}") for line in lines), done.stderr


@pytest.mark.parametrize("case", ["of-the-gate-start-record", "of-the-tip-record"])
def test_a_line_cut_off_at_the_end_is_left_out_with_a_note(case, launch_repository, tmp_path):
    """The bytes after the last whole entry of the gate-start record or of a tip record, an append cut off part-way, are
    left out with a note, so a gate-start entry cut off part-way is none; the next append names them, and a later start
    skips them with a note."""
    # A limit above every count the case reaches, so its third round stops for none.
    pinned = _Pinned(launch_repository, tmp_path, {"max_failed_rounds": 5})
    if case == "of-the-gate-start-record":
        pinned.made(pinned.gate_cycle(), pinned.start(_STORY, "--fix-round", "gate"))
        path, loop = pinned.path("gate-worktrees"), "gate"
        cut = {"entry": "gate-start", "story": _STORY, "worktree": "/sample", "commit": pinned.tip()}
        # No new gate-start entry: the call is the round's own again.
        left_out, appended = _found("gate", 1, repeat=True, gate_starts=1), (pinned.gate_cycle(),)
        named = _found("gate", 2, counted=True, gate_starts=2)
    else:
        pinned.made(pinned.start(_STORY, "--fix-round", "review"))
        path, loop = pinned.tip_file(), "review"
        # A start of the story whose count, read as an entry, would be carried.
        cut = {**pinned.starts()[-1], "failed_rounds": _found("review", 5, counted=True)}
        # The start's own entry is the next append.
        left_out, appended, named = _found("review", 2, counted=True), (), _found("review", 3, counted=True)
    data = _cut_off(cut)
    path.write_bytes(path.read_bytes() + data)
    done = pinned.session(pinned.start(_STORY, "--fix-round", loop)).done
    _noted(done, path, f"left out the {len(data)} bytes after its last whole entry")
    assert _latest_rounds(pinned) == left_out
    done = pinned.session(*appended, pinned.start(_STORY, "--fix-round", loop)).done
    _noted(done, path, "skipped the ")
    assert _latest_rounds(pinned) == named


# ---------------------------------------------------------------------------
# Beside the named tests: an entry written before the count
# ---------------------------------------------------------------------------


# Each case over an entry with no count: the steps, and what the last start returns.
_BEFORE = {
    "a-plain-start-after-it": ([_gate_start(), _before_the_count(), _start()], _found(None, 0, gate_starts=1)),
    "a-gate-round-after-it-counts-from-0": ([_gate_start(), _before_the_count(), _start("gate")], _found("gate", 1, True, gate_starts=1)),
    "a-reset-before-it-is-new-after-it": ([_step(_GRANT), _before_the_count(), _start("review")], _found("review", 1, True, resets=1)),
}


@pytest.mark.parametrize("case", list(_BEFORE))
def test_an_entry_from_before_the_count(case, tmp_path, monkeypatch):
    steps, expected = _BEFORE[case]
    records = _counted_over_records(steps, tmp_path, monkeypatch)
    assert [found.recorded() for found in records.returned] == [expected]


def test_a_name_a_later_release_adds_is_not_read(tmp_path, monkeypatch):
    """An earlier start of the story whose count, and what it carries, hold a name beside their own read without it."""
    held = {**_found("review", 1, True), "sample_name": "sample"}
    carried = {**_carried(0, _TIP), "sample_name": "sample"}
    entry = {"entry": "story-start", "story": _STORY, "run_id": None, "tips": {_EPIC_BRANCH: _TIP}, "story_outcome": None}
    entry |= {"failed_rounds": held, "failed_rounds_carried": carried}
    records = _counted_over_records([lambda records: records.entry(entry), _start("review")], tmp_path, monkeypatch)
    assert [found.recorded() for found in records.returned] == [_found("review", 2, True)]


# ---------------------------------------------------------------------------
# Beside the named tests: the segments read
# ---------------------------------------------------------------------------


def _back_to(segment: str):
    """The start's segment set back to `segment`, the later one's folder and tip record left where they are."""
    return lambda records: setattr(records, "segment", segment)


def test_the_entries_the_caller_has_read_are_not_read_again(tmp_path, monkeypatch):
    """A start hands on the entries of the segment's tip record as it read them, so the count is that of one reading, whatever
    stands there by then. The record of an earlier segment is read as before."""
    records = _Records(tmp_path, monkeypatch)
    records.start("review")
    records.launch(_LATER)
    records.start("review")
    path = records.path("tip-record", segment_id=_LATER)
    held = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    path.write_bytes(b"sample\n\n" + path.read_bytes())

    def count(entries: list[dict]) -> int:
        words = {"fix_round": "review", "route": "mid-story", "epic_tip": _MOVED}
        return records.library.failed_rounds(records.common_dir, _LATER, _STORY, **words, tip_record=entries).count

    assert (count(held), count(held[:1])) == (3, 2)
    with pytest.raises(records.library.UnreadRecord):
        records.start("review")


@pytest.mark.parametrize("case", ["a-segment-after-the-starts-is-not-read", "the-later-segments-own-start-reads-both"])
def test_the_segments_up_to_the_starts_are_read(case, tmp_path, monkeypatch):
    # A later segment, its folder and its tip record there, holds a counted round of the story.
    steps = [_segment(_LATER), _start("review"), _back_to(_SEGMENT), _start("review")]
    if case == "the-later-segments-own-start-reads-both":
        steps.append(_back_to(_LATER))
        steps.append(_start("review"))
    records = _counted_over_records(steps, tmp_path, monkeypatch)
    assert (records.path("tip-record", segment_id=_LATER).is_file(), records.path("segment-record", segment_id=_LATER, name="segment").is_file()) == (True, True)
    found = [found.recorded() for found in records.returned]
    # The earlier segment's start reads its own tip record alone; a start of the later one reads both.
    expected = [_found("review", 1, True), _found("review", 1, True)]
    assert found == (expected if case.startswith("a-segment") else [*expected, _found("review", 2, True)])


# ---------------------------------------------------------------------------
# Beside the named tests: the grants a start finds
# ---------------------------------------------------------------------------

# Each case of the grants a start finds over records a case writes in order: the steps, and the number of grants each
# start of the story returns.
_GRANTS_FOUND = {
    "two-grants-after-the-previous-start-each-found-once": (
        [_start("review"), _step(_GRANT), _step(_GRANT), _start(), _start()],
        [0, 2, 0],
    ),
    "a-close-is-no-grant": ([_start("review"), _step(_PLANNING_CLOSE), _step(_AMENDMENT_CLOSE), _start()], [0, 0]),
    "a-first-start-after-an-outcome-and-a-grant-finds-the-grant": ([_gate_start(), _closing("advance"), _step(_GRANT), _start()], [1]),
    "grants-after-a-start-from-before-the-count-each-found": (
        [_gate_start(), _closing("advance"), _start(), _step(_GRANT), _before_the_count(), _step(_GRANT), _start()],
        [0, 2],
    ),
}


@pytest.mark.parametrize("case", list(_GRANTS_FOUND))
def test_each_new_grant_found_once(case, tmp_path, monkeypatch):
    steps, expected = _GRANTS_FOUND[case]
    records = _counted_over_records(steps, tmp_path, monkeypatch)
    assert [len(found.grants) for found in records.returned] == expected
    for found in records.returned:
        assert all((grant.entry["entry"], grant.named, grant.loop) == (_GRANT, False, None) for grant in found.grants)


# ---------------------------------------------------------------------------
# Beside the named tests: the vocabulary, and the gate-start entry
# ---------------------------------------------------------------------------


def _spelled(text: str) -> list[str]:
    """Each string of the Python source `text` that is one of the kinds that restart the count."""
    return sorted(node.value for node in ast.walk(ast.parse(text)) if isinstance(node, ast.Constant) and node.value in _RESTART_KINDS)


_SPELLERS = (_SCRIPTS / "lib" / "ucg_records.py", _SCRIPTS / "preflight_check.py")
_A_SPELLING = "\n\ndef _sample_kind():\n    return 'planning-change-close'\n"


@pytest.mark.parametrize("case", ["the-vocabulary-holds-them", "no-reader-spells-them", "seeded-a-reader-that-spells-one"])
def test_the_kinds_that_restart_the_count(case, tmp_path):
    if case == "the-vocabulary-holds-them":
        _records()
        from lib import vocab

        assert vocab.COUNT_RESTART_STEP_KINDS == _RESTART_KINDS
        kinds = vocab.ESCALATION_KINDS
        assert {"failed-round-limit", "planning-change-needed"} <= set(kinds) and list(kinds) == sorted(kinds)
        return
    texts = [path.read_text(encoding="utf-8") for path in _SPELLERS]
    if case.startswith("seeded"):
        texts[0] += _A_SPELLING
        assert [_spelled(text) for text in texts] == [[_PLANNING_CLOSE], []]
        return
    assert [_spelled(text) for text in texts] == [[], []]


def _named_in(path: Path, name: str):
    """The value the module at `path` binds `name` to, read from its text."""
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == name for target in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f"{path.name} binds no {name}")


def test_the_gate_start_entry_named_alike():
    records = _records()
    gate = _SCRIPTS / "gate_worktree.py"
    assert (records.GATE_START_ENTRY, records.GATE_WORKTREES_SCHEMA) == (_named_in(gate, "GATE_START_ENTRY"), _named_in(gate, "_SCHEMA"))


# ---------------------------------------------------------------------------
# The limit on failed rounds: the key, and the segment launch that records it
# ---------------------------------------------------------------------------

_LIMIT_KEY, _FALLBACK, _STOP = "max_failed_rounds", "max_failed_rounds_fallback", "failed_round_stop"
_LIMIT_ROUTE = "failed-round-limit"


def _shown(printed: dict, limit: int, found: str | None, where: str | None = None) -> None:
    """`printed`, the object of a report that prints the limit, shows `limit`, and the line that names `found`, what
    stood there, and `where`, the values it was read from, or no line where `found` is None."""
    assert printed.get(_LIMIT_KEY) == limit, printed
    if found is None:
        assert _FALLBACK not in printed, printed[_FALLBACK]
        return
    said = f"UltraCode-Goal: {found} in {where}, so max_failed_rounds reads as 3, its default: it takes a whole number from 1 up."
    assert printed.get(_FALLBACK) == said, printed.get(_FALLBACK)


# Where a segment launch reads the limit from: its option; and, given none, the record it carries the run values
# forward from, or none.
_FROM_THE_OPTION = "the --workflow-values object of this segment launch"
_FROM_NO_OPTION = "the run values of this segment launch, which was given no --workflow-values and found none to carry forward"


def _carried_from(segment: str) -> str:
    return f"the run values this segment launch carries forward from the record of {segment}"


def _launch_entry(p: _Pinned, segment: str | None = None) -> dict:
    """The `launch` entry of the record of the segment `segment`, the current one where it is None."""
    [entry] = [entry for entry in p.segment_record(segment) if entry["entry"] == "launch"]
    return entry


# Each value of max_failed_rounds a segment launch's --workflow-values holds, the limit the launch records, and what the
# line it prints names as found there, None for no line.
_GIVEN = {
    "one-taken-as-given": ({_LIMIT_KEY: 1}, 1, None),
    "a-larger-whole-number-taken-as-given": ({_LIMIT_KEY: 12}, 12, None),
    "zero-read-as-3": ({_LIMIT_KEY: 0}, 3, "max_failed_rounds = 0"),
    "a-negative-number-read-as-3": ({_LIMIT_KEY: -2}, 3, "max_failed_rounds = -2"),
    "true-read-as-3": ({_LIMIT_KEY: True}, 3, "max_failed_rounds = true"),
    "false-read-as-3": ({_LIMIT_KEY: False}, 3, "max_failed_rounds = false"),
    "a-number-with-a-fraction-part-read-as-3": ({_LIMIT_KEY: 5.0}, 3, "max_failed_rounds = 5.0"),
    "the-string-5-read-as-3": ({_LIMIT_KEY: "5"}, 3, 'max_failed_rounds = "5"'),
    "a-list-read-as-3": ({_LIMIT_KEY: [5]}, 3, "max_failed_rounds = [5]"),
    "null-read-as-3": ({_LIMIT_KEY: None}, 3, "max_failed_rounds = null"),
    "the-key-missing-read-as-3": ({}, 3, "no max_failed_rounds"),
}
# Each launch given no --workflow-values after a first one: the run values of that first launch beside the repository's
# own, and the limit it records and the line's words, as above.
_CARRIED = {
    "no-option-keeps-the-carried-value": ({_LIMIT_KEY: 2}, 2, None),
    "no-option-with-no-value-carried-read-as-3": ({}, 3, "no max_failed_rounds"),
}
# Each preflight inside a segment launched with the limit 2, where the launch step does not run: the value its option
# carries, whether the segment's launch entry still holds the limit or, rewritten as an earlier release wrote it, none,
# and the limit and the line's words it prints.
_INSIDE = {
    "a-later-preflight-whose-option-carries-another-value-prints-the-recorded-limit": (9, True, 2, None),
    "a-later-preflight-whose-option-carries-a-value-read-as-3-prints-the-recorded-limit": (0, True, 2, None),
    "a-later-preflight-in-a-segment-launched-with-no-limit-prints-3-with-the-line": (9, False, 3, "no max_failed_rounds"),
}


def _without_the_limit(p: _Pinned) -> None:
    """The current segment's launch entry rewritten to hold no limit, as an earlier release wrote it."""
    entries = p.segment_record()
    for entry in entries:
        if entry["entry"] == "launch":
            entry.pop(_LIMIT_KEY, None)
    path = p.path("segment-record", segment_id=p.segment, name="segment")
    path.write_bytes(b"".join(_record_io().encode_line(entry) for entry in entries))


@pytest.mark.parametrize("case", ["the-shipped-customize-toml-holds-3", *_GIVEN, "a-first-launch-with-no-option-read-as-3", *_CARRIED, *_INSIDE])
def test_limit_recorded_and_printed_at_launch(case, launch_repository, tmp_path):
    if case == "the-shipped-customize-toml-holds-3":
        shipped = tomllib.loads((_SCRIPTS.parent / "customize.toml").read_text(encoding="utf-8"))["workflow"].get(_LIMIT_KEY)
        assert (type(shipped), shipped) == (int, 3), shipped
        return
    if case == "a-first-launch-with-no-option-read-as-3":
        done = launch_repository.run()
        assert done.returncode == 0 and _LIMIT_KEY not in done.stderr, done.stderr
        launch = json.loads(done.stdout)["launch"]
        _shown(launch, 3, "no max_failed_rounds", _FROM_NO_OPTION)
        pin = json.loads((launch_repository.repo / ".git" / "ucg" / "pin.json").read_text(encoding="utf-8"))
        record = Path(pin["state_root"]) / "segments" / launch["segment"] / "segment.jsonl"
        entries = [json.loads(line) for line in record.read_bytes().splitlines()]
        assert [entry.get(_LIMIT_KEY) for entry in entries if entry["entry"] == "launch"] == [3]
        return
    if case in _GIVEN:
        given, limit, found = _GIVEN[case]
        pinned = _Pinned(launch_repository, tmp_path, given)
        _shown(pinned.report["launch"], limit, found, _FROM_THE_OPTION)
        assert _launch_entry(pinned).get(_LIMIT_KEY) == limit
        return
    if case in _CARRIED:
        given, limit, found = _CARRIED[case]
        pinned = _Pinned(launch_repository, tmp_path, given)
        earlier = pinned.segment
        _shown(pinned.boundary(None)["launch"], limit, found, _carried_from(earlier))
        assert pinned.segment != earlier and _launch_entry(pinned).get(_LIMIT_KEY) == limit
        return
    value, kept, limit, found = _INSIDE[case]
    pinned = _Pinned(launch_repository, tmp_path, {_LIMIT_KEY: 2})
    if not kept:
        _without_the_limit(pinned)
    before = pinned.held()
    report = pinned.launched({**pinned.values, _LIMIT_KEY: value})
    assert "launch" not in report and pinned.held() == before
    _shown(report, limit, found, f"the record of {pinned.segment}")


def test_a_preflight_that_waits_on_a_blocker_prints_the_recorded_limit(launch_repository, tmp_path):
    """A launch is due, a boundary declaration's, but waits on a blocker: it writes nothing, and the report prints the
    limit the current segment's launch recorded, whatever value the option carries."""
    pinned = _Pinned(launch_repository, tmp_path, {_LIMIT_KEY: 2})
    _append(pinned.path("step-log"), {"entry": "boundary-declaration", "segment": pinned.segment, "written_at": _record_io().utc_time()})
    (pinned.repo / "pytest.ini").unlink()
    before = pinned.held()
    report = pinned.launched({**pinned.values, _LIMIT_KEY: 9})
    assert report["launch"] == {"waits_on": ["framework_present"]} and pinned.held() == before, report["launch"]
    _shown(report, 2, None)


# ---------------------------------------------------------------------------
# The limit on failed rounds: a pin break keeps it
# ---------------------------------------------------------------------------


def _pin_broken(p: _Pinned, values: dict | None) -> dict:
    """A pin break of the current segment: a pin-break ruling in the step log, then the preflight that consumes it, with
    `values` as its --workflow-values, none where it is None; what that preflight printed."""
    ruling = {"entry": "pin-break-ruling", "segment": p.segment, "session_id": "sample-writer-session", "written_at": _record_io().utc_time()}
    _append(p.path("step-log"), ruling)
    report = p.launched(values)
    assert (report["launch"]["reason"], report["launch"]["segment"]) == ("pin-break", p.segment), report["launch"]
    p._read_hook()
    return report


# Each pin break of a segment launched with the limit 2: the value its option carries beside the repository's own run
# values, None for no option.
_BREAKS = {
    "a-pin-break-given-another-value": {_LIMIT_KEY: 5},
    "a-pin-break-given-a-value-read-as-3": {_LIMIT_KEY: 0},
    "a-pin-break-given-no-option": None,
}


@pytest.mark.parametrize("case", [*_BREAKS, "the-value-given-at-a-pin-break-taken-at-the-next-segment-launch"])
def test_pin_break_keeps_limit(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path, {_LIMIT_KEY: 2})
    given = _BREAKS.get(case, {_LIMIT_KEY: 5})
    _shown(_pin_broken(pinned, None if given is None else {**pinned.values, **given})["launch"], 2, None)
    [broken] = [entry for entry in pinned.segment_record() if entry["entry"] == "pin-break"]
    assert _LIMIT_KEY not in broken and _launch_entry(pinned).get(_LIMIT_KEY) == 2
    if given is not None:
        # The value stands in the pin break's own run values, which the next segment launch carries forward.
        assert broken["workflow_values"][_LIMIT_KEY] == given[_LIMIT_KEY]
    if case.startswith("the-value-given"):
        _shown(pinned.boundary(None)["launch"], 5, None)
        assert _launch_entry(pinned).get(_LIMIT_KEY) == 5
        return
    # A story start after the pin break reads the limit the launch recorded.
    pinned.made(pinned.start(_STORY, "--fix-round", "review"))
    done, _ = pinned.stopped(_STORY, "--fix-round", "review")
    assert done.returncode == 1 and pinned.starts()[-1].get(_STOP) == {"reason": "limit", "limit": 2, "record": None}, done.stderr


def test_a_pin_break_in_a_segment_launched_with_no_limit_prints_the_line(launch_repository, tmp_path):
    """The segment's launch entry holds no limit, as one an earlier release wrote: the pin break keeps 3, and says where
    it found none, whatever value its option carries."""
    pinned = _Pinned(launch_repository, tmp_path, {_LIMIT_KEY: 2})
    _without_the_limit(pinned)
    launch = _pin_broken(pinned, {**pinned.values, _LIMIT_KEY: 5})["launch"]
    _shown(launch, 3, "no max_failed_rounds", f"the record of {pinned.segment}")


# ---------------------------------------------------------------------------
# The limit on failed rounds: the stops at a story start
# ---------------------------------------------------------------------------


class _Stopped(NamedTuple):
    """A start that stops, or stops for nothing: its call, the current segment's tip record before it, and what it must
    leave: the reason of its stop, None for none, the limit it read, what its entry holds of the count (None for null),
    the path its stop names, and whether it appends an entry."""

    done: subprocess.CompletedProcess
    held: bytes
    reason: str | None
    limit: int
    rounds: dict | None
    record: Path | None = None
    recorded: bool = True


# The reason a start holds that finds the current segment's tip record lost: the kind of the RED it prints, for that start is
# none of the stops of the count, whatever the count stands at.
_LOST_RECORD = "lost-tip-record"


def _stop_problems(p: _Pinned, stopped: _Stopped) -> list[str]:
    """What the start `stopped` did that it must not: none where it stopped as `stopped` says, or for nothing."""
    done, problems, of_the_count = stopped.done, [], stopped.reason not in (None, _LOST_RECORD)
    if done.returncode != (0 if stopped.reason is None else 1):
        problems.append(f"the call exited {done.returncode}")
    printed = _printed(done.stdout)
    manifest = printed[-1] if printed else {}
    if set(manifest) != _MANIFEST_KEYS:
        problems.append(f"the manifest holds {sorted(manifest)}")
    elif (_route(manifest) == _LIMIT_ROUTE, manifest["armed"]) != (of_the_count, stopped.reason is None):
        problems.append(f"the route is {_route(manifest)}, and armed {manifest['armed']}")
    elif (stopped.reason == _LOST_RECORD) != any(reason.startswith(f"{_LOST_RECORD}: ") for reason in manifest["reasons"]):
        problems.append(f"the reasons are {manifest['reasons']}")
    after = p.tip_file().read_bytes()
    if not stopped.recorded:
        return problems + (["an entry was recorded"] if after != stopped.held else [])
    added = after[len(stopped.held) :]
    if not after.startswith(stopped.held) or added.count(b"\n") != 1:
        return [*problems, "the start left no one entry"]
    entry = json.loads(added)
    record = None if stopped.record is None else str(stopped.record)
    stop = None if stopped.reason is None else {"reason": stopped.reason, "limit": stopped.limit, "record": record}
    if entry.get(_STOP, "none") != stop:
        problems.append(f"the entry's stop is {entry.get(_STOP, 'none')}")
    if entry.get("failed_rounds") != stopped.rounds:
        problems.append(f"the entry's count is {entry.get('failed_rounds')}")
    return problems


def _reaches_the_limit(p: _Pinned) -> _Stopped:
    p.made(p.start(_STORY, "--fix-round", "review"))
    return _Stopped(*p.stopped(_STORY, "--fix-round", "review"), "limit", 2, _found("review", 2, counted=True))


def _above_the_limit(p: _Pinned) -> _Stopped:
    """A run that drove on after a stop: a new gate cycle, and a gate round on it."""
    p.made(p.gate_cycle(), p.start(_STORY, "--fix-round", "gate"), p.gate_cycle())
    done, _ = p.stopped(_STORY, "--fix-round", "gate")
    assert done.returncode == 1, done.stderr
    p.made(p.gate_cycle())
    return _Stopped(*p.stopped(_STORY, "--fix-round", "gate"), "limit", 2, _found("gate", 3, counted=True, gate_starts=3))


def _lowered_below_the_count(p: _Pinned) -> _Stopped:
    p.made(p.start(_STORY, "--fix-round", "review"), p.start(_STORY, "--fix-round", "review"))
    p.boundary({**p.values, _LIMIT_KEY: 1})
    return _Stopped(*p.stopped(_STORY), "limit", 1, _found(None, 2))


def _tip_prepended(data: bytes):
    """The current segment's tip record holding `data` before its entries."""

    def put(p: _Pinned) -> Path:
        path = p.tip_file()
        path.write_bytes(data + path.read_bytes())
        return path

    return put


def _unreadable(damage):
    """A counted round, then `damage` done to a record the count reads, then a review round: it stops, and counts
    nothing."""

    def case(p: _Pinned) -> _Stopped:
        p.made(p.gate_cycle(), p.start(_STORY, "--fix-round", "review"))
        p.step(_PLANNING_CLOSE, story=_OTHER)
        path = damage(p)
        done, held = p.stopped(_STORY, "--fix-round", "review")
        return _Stopped(done, held, "unreadable-record", p.values.get(_LIMIT_KEY, 3), None, path, path != p.tip_file())

    return case


def _the_current_tip_record_lost(p: _Pinned) -> _Stopped:
    """As _unreadable, with the current segment's tip record damaged: no stop of the count, but the RED of the lost record,
    whose start records nothing."""
    return _unreadable(_tip_prepended(b"sample\n"))(p)._replace(reason=_LOST_RECORD)


def _damaged_behind_the_latest_start(p: _Pinned) -> _Stopped:
    """A counted round, a plain start in the next segment, then the tip record of the segment before it damaged: the
    review round after that counts on from the plain start."""
    p.made(p.gate_cycle(), p.start(_STORY, "--fix-round", "review"))
    path = p.tip_file()
    p.boundary()
    p.made(p.start(_STORY))
    _prepended(b"sample\n")(path)
    return _Stopped(*p.stopped(_STORY, "--fix-round", "review"), None, 3, _found("review", 2, counted=True, gate_starts=1))


def _no_gate_cycle(p: _Pinned) -> _Stopped:
    """A gate round, the fix on the Epic branch, then a gate round with no gate cycle opened since."""
    p.made(p.gate_cycle(), p.start(_STORY, "--fix-round", "gate"))
    p.commit("sample-fix")
    return _Stopped(*p.stopped(_STORY, "--fix-round", "gate"), "no-gate-cycle", 3, _found("gate", 1, gate_starts=1))


def _shrunk(gone: bool):
    """Two gate rounds, each on a gate cycle of its own; then the gate-start record holding one gate-start entry of the
    story fewer, or gone; then a review round: it stops, and counts nothing."""

    def case(p: _Pinned) -> _Stopped:
        p.made(p.gate_cycle(), p.start(_STORY, "--fix-round", "gate"), p.gate_cycle(), p.start(_STORY, "--fix-round", "gate"))
        path = p.path("gate-worktrees")
        if gone:
            path.unlink()
        else:
            lines = path.read_bytes().splitlines(keepends=True)
            ours = [index for index, line in enumerate(lines) if json.loads(line)["entry"] == "gate-start" and json.loads(line)["story"] == _STORY]
            del lines[ours[-1]]
            path.write_bytes(b"".join(lines))
        found = _found("review", 2, gate_starts=0 if gone else 1)
        return _Stopped(*p.stopped(_STORY, "--fix-round", "review"), "shrunk-record", 3, found, path)

    return case


def _shrunk_below_a_start_that_counted_nothing(p: _Pinned) -> _Stopped:
    """A gate round, a gate cycle a plain start finds, then the gate-start record holding one entry fewer: as many as the
    counted round found, and fewer than the plain start did."""
    p.made(p.gate_cycle(), p.start(_STORY, "--fix-round", "gate"), p.gate_cycle(), p.start(_STORY))
    path = _one_gate_start_fewer(p)
    return _Stopped(*p.stopped(_STORY, "--fix-round", "review"), "shrunk-record", 3, _found("review", 1, gate_starts=1), path)


def _repeat_below_the_limit(p: _Pinned) -> _Stopped:
    p.made(p.gate_cycle(), p.start(_STORY, "--fix-round", "gate"))
    return _Stopped(*p.stopped(_STORY, "--fix-round", "gate"), None, 3, _found("gate", 1, repeat=True, gate_starts=1))


# Each start of the stops: the run values of the repository's launch beside its own, and what the calls do, the last
# of them the start that stops, or stops for nothing.
_STOPS = {
    "a-count-that-reaches-the-limit": ({_LIMIT_KEY: 2}, _reaches_the_limit),
    "a-count-above-the-limit-after-a-run-drove-on": ({_LIMIT_KEY: 2}, _above_the_limit),
    "a-limit-a-later-segment-launch-lowered-below-a-standing-count": ({}, _lowered_below_the_count),
    "the-gate-start-record-unreadable": ({}, _unreadable(_write("gate-worktrees", b"sample\n"))),
    "the-current-tip-record-unreadable": ({}, _the_current_tip_record_lost),
    "an-earlier-segments-tip-record-unreadable": ({}, _unreadable(_an_earlier_segment(_prepended(b"sample\n")))),
    "a-tip-record-behind-the-storys-latest-start-unreadable-stops-nothing": ({}, _damaged_behind_the_latest_start),
    "an-earlier-start-of-another-shape": ({}, _unreadable(_earlier_start_holding({**_found("review", 1, True), "count": "1"}))),
    "a-step-log-a-newer-release-wrote": ({}, _unreadable(_write("step-log", b'{"schema": 2, "entry": "sample"}\n'))),
    "a-folder-in-place-of-the-step-log": ({}, _unreadable(_a_folder("step-log"))),
    "the-gate-start-record-this-account-cannot-read": ({}, _unreadable(_not_readable("gate-worktrees"))),
    "the-step-log-unreadable": ({_LIMIT_KEY: 5}, _unreadable(_write("step-log", b"sample\n"))),
    "the-step-log-ending-in-a-cut-off-piece": ({}, _unreadable(_cut_off_after("step-log", {"entry": _GRANT, "story": _STORY}))),
    "a-fix-round-with-no-gate-cycle-recorded": ({}, _no_gate_cycle),
    "the-gate-start-record-holding-fewer-entries-of-the-story": ({}, _shrunk(gone=False)),
    "the-gate-start-record-gone-after-it-held-some": ({}, _shrunk(gone=True)),
    "the-gate-start-record-holding-fewer-than-a-plain-start-found": ({}, _shrunk_below_a_start_that_counted_nothing),
    "a-repeat-below-the-limit-stops-nothing": ({}, _repeat_below_the_limit),
}


@pytest.mark.parametrize("case", list(_STOPS))
def test_limit_stops_story_start(case, launch_repository, tmp_path):
    more, made = _STOPS[case]
    pinned = _Pinned(launch_repository, tmp_path, more)
    stopped = made(pinned)
    assert _stop_problems(pinned, stopped) == [], stopped.done.stderr


# Each check a Twin removes: the file of the scripts folder, the check's line and the line put in its place, and the
# case of the stops whose start then stops for nothing.
_TWINS = {
    "the-limit-test-removed": ("preflight_check.py", "    if rounds.count >= limit:\n", "    if False:\n", "a-count-that-reaches-the-limit"),
    "the-unreadable-record-check-removed": (
        "lib/ucg_records.py",
        "        raise UnreadRecord(path, refusal) from None\n",
        "        return []\n",
        "the-step-log-unreadable",
    ),
    "the-shrink-compared-with-the-counted-starts-alone": (
        "lib/ucg_records.py",
        "    shrank = gate_starts < most\n",
        "    shrank = gate_starts < (counted_before or 0)\n",
        "the-gate-start-record-holding-fewer-than-a-plain-start-found",
    ),
    "the-no-gate-cycle-check-removed": ("preflight_check.py", "    if rounds.no_gate_cycle:\n", "    if False:\n", "a-fix-round-with-no-gate-cycle-recorded"),
    "the-shrunk-record-check-removed": (
        "preflight_check.py",
        "    if rounds.shrank:\n",
        "    if False:\n",
        "the-gate-start-record-holding-fewer-entries-of-the-story",
    ),
}


@pytest.mark.parametrize("case", list(_TWINS))
def test_limit_stop_twin(case, launch_repository, tmp_path):
    name, line, instead, of = _TWINS[case]
    scripts = _seeded_copy(tmp_path, name, line, instead)
    more, made = _STOPS[of]
    pinned = _Pinned(launch_repository, tmp_path, more, scripts)
    stopped = made(pinned)
    assert stopped.done.returncode == 0, stopped.done.stderr
    assert _stop_problems(pinned, stopped) != []


_RESTORE = "put it back as it was, from where you keep a copy of it (UCG keeps none), then make the same call again"


def _restored(stopped: _Stopped) -> list[str]:
    return [f"restore {stopped.record}: {_RESTORE}"]


_LINES_BACK = "put its lines back as UCG wrote them, outside the session"


def _or_restored(stopped: _Stopped, own: str) -> str:
    """The end of the line of a stop for a fault in one line of its record: that line's `own` way out, then the restore."""
    return f". Ways out: {own}; or {_restored(stopped)[0]}."


# Each stop: the case of the stops that ends in it, and the words its line must hold beside the story and the sha256
# of its entry.
_WAYS_OUT = {
    "a-limit-stop": (
        "a-count-that-reaches-the-limit",
        lambda stopped: [
            "failed round 2 of max_failed_rounds = 2",
            "grant it more rounds in /ucg-resolve",
            "take one of the choices an escalation already has",
        ],
    ),
    "a-limit-stop-above-the-limit": ("a-count-above-the-limit-after-a-run-drove-on", lambda stopped: ["failed round 3 of max_failed_rounds = 2"]),
    "an-unreadable-record-stop": (
        "the-step-log-unreadable",
        lambda stopped: ["does not read", _or_restored(stopped, "mend or remove that line, outside the session")],
    ),
    "a-stop-for-a-piece-cut-off-the-step-log": (
        "the-step-log-ending-in-a-cut-off-piece",
        lambda stopped: [
            "is not a whole entry",
            _or_restored(
                stopped,
                "mend or remove that line, outside the session, or make the decision it was to hold again in "
                "`/ucg-resolve`, whose write names the piece",
            ),
        ],
    ),
    # No stop of the count: the way out of the lost record, and no restore of a file nobody keeps a copy of.
    "the-current-tip-records-stop": (
        "the-current-tip-record-unreadable",
        lambda stopped: [
            f"the tip record of the segment, {stopped.record}, is lost: line 1 is not a whole entry",
            ". Way out: a tip ruling in `/ucg-resolve`, by which the operator accepts the commits the branches stand at now",
        ],
    ),
    "an-earlier-segments-tip-records-stop": ("an-earlier-segments-tip-record-unreadable", lambda stopped: [_or_restored(stopped, _LINES_BACK)]),
    "a-stop-for-an-entry-of-another-shape": (
        "an-earlier-start-of-another-shape",
        lambda stopped: [
            "holds failed_rounds in a shape this release does not read",
            "no story-start entry is recorded",
            _or_restored(stopped, _LINES_BACK),
        ],
    ),
    # No line of the record is at fault: the restore is the one way out.
    "a-stop-for-a-record-a-newer-release-wrote": ("a-step-log-a-newer-release-wrote", lambda stopped: [f". Way out: {_restored(stopped)[0]}."]),
    "a-stop-for-a-folder-in-place-of-a-record": ("a-folder-in-place-of-the-step-log", lambda stopped: [f". Way out: {_restored(stopped)[0]}."]),
    "a-stop-for-a-record-this-account-cannot-read": (
        "the-gate-start-record-this-account-cannot-read",
        lambda stopped: ["(Permission denied)", ". Way out: make the file readable by this account, then make the same call again."],
    ),
    "a-no-gate-cycle-stop": (
        "a-fix-round-with-no-gate-cycle-recorded",
        lambda stopped: [
            "no gate cycle of the story is recorded",
            "open a gate cycle through gate_worktree.py add, then make the same call again",
            "make a plain start, with no --fix-round, when no fix round is being opened",
            "close the stop in /ucg-resolve, then make a plain start to resume",
        ],
    ),
    "a-shrunk-record-stop": (
        "the-gate-start-record-holding-fewer-entries-of-the-story",
        lambda stopped: ["holds fewer gate-start entries of the story (1) than an earlier start of it found there (2)", *_restored(stopped)],
    ),
    "a-gone-record-stop": (
        "the-gate-start-record-gone-after-it-held-some",
        lambda stopped: ["is gone, though an earlier start of the story found gate-start entries of it there (2)", *_restored(stopped)],
    ),
}


@pytest.mark.parametrize("case", list(_WAYS_OUT))
def test_limit_stop_names_ways_out(case, launch_repository, tmp_path):
    of, words = _WAYS_OUT[case]
    more, made = _STOPS[of]
    pinned = _Pinned(launch_repository, tmp_path, more)
    stopped = made(pinned)
    assert _stop_problems(pinned, stopped) == [], stopped.done.stderr
    said = [line for line in stopped.done.stderr.splitlines() if not line.startswith("note: ")]
    [manifest] = _printed(stopped.done.stdout)
    if stopped.reason == _LOST_RECORD:
        # A reason of the manifest alone, as every RED is.
        assert said == [] and _RESTORE not in manifest["reasons"][0], stopped.done.stderr
        said = manifest["reasons"]
    assert len(said) == 1 and manifest["reasons"][-1] == said[0], stopped.done.stderr
    # Each way out is given once.
    assert len(re.findall("Ways? out: ", said[0])) == 1 and said[0].count("outside the session") <= 1, said[0]
    [line] = said
    assert line.startswith(f"{_LOST_RECORD}: " if stopped.reason == _LOST_RECORD else f"UltraCode-Goal: the story {_STORY} "), line
    if stopped.recorded:
        assert f"sha256 {_line_hash(pinned.lines()[-1])}" in line, line
    else:
        assert "sha256" not in line, line
    for word in words(stopped):
        assert word in line, (word, line)


@pytest.mark.parametrize("case", ["under-an-attended-run", "under-a-headless-run", "with-no-gate-file-on-disk"])
def test_three_failed_rounds_then_stop(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path, {_LIMIT_KEY: 3})
    mode = "headless" if case == "under-a-headless-run" else "attended"
    run, _ = pinned.made(pinned.launch(mode), pinned.start(_STORY))
    assert run["run"]["mode"] == mode, run
    calls = []
    for number in (1, 2, 3):
        # The story's work, then each fix, lands on the Epic branch; a gate cycle opens on it, and the gate fails.
        pinned.commit(f"sample-work-{number}")
        pinned.made(pinned.gate_cycle())
        if case != "with-no-gate-file-on-disk":
            pinned.gate(_STORY, "FAIL")
        calls.append(pinned.session(pinned.start(_STORY, "--fix-round", "gate")).done)
    assert [done.returncode for done in calls] == [0, 0, 1], [done.stderr for done in calls]
    assert _route(_printed(calls[-1].stdout)[-1]) == _LIMIT_ROUTE
    gates = [json.loads(line) for line in pinned.path("gate-worktrees").read_bytes().splitlines()]
    assert sum(entry["entry"] == "gate-start" and entry["story"] == _STORY for entry in gates) == 3
    # Two counted fix rounds before the stop, and the stop's own the third.
    rounds = [_found("gate", number, counted=True, gate_starts=number) for number in (1, 2, 3)]
    assert pinned.counts() == [_found(None, 0), *rounds]
    assert [entry.get(_STOP) for entry in pinned.starts()] == [None, None, None, {"reason": "limit", "limit": 3, "record": None}]
    assert (pinned.trace / f"gate-decision-{_STORY}.json").is_file() is (case != "with-no-gate-file-on-disk")


@pytest.mark.parametrize("case", ["a-plain-start-with-the-sidecar-open-at-the-limit", "a-fix-round-start-with-the-sidecar-open-at-the-limit"])
def test_open_sidecar_outranks_limit(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path, {_LIMIT_KEY: 2})
    pinned.made(pinned.start(_STORY, "--fix-round", "review"))
    done, _ = pinned.stopped(_STORY, "--fix-round", "review")
    assert done.returncode == 1 and (pinned.starts()[-1].get(_STOP) or {}).get("reason") == "limit", done.stderr
    # The escalation the stop asks for, written by the stage text, stands open.
    sidecar = pinned.sidecar(_LIMIT_ROUTE)
    written = sidecar.read_bytes()
    loop = "review" if case.startswith("a-fix-round") else None
    done, held = pinned.stopped(_STORY, *(("--fix-round", loop) if loop else ()))
    [manifest] = _printed(done.stdout)
    assert (done.returncode, _route(manifest), manifest["armed"]) == (1, "decision-pending", False), done.stderr
    # No new stop recorded, and the start counts nothing.
    entry = json.loads(pinned.tip_file().read_bytes()[len(held) :])
    assert (entry.get(_STOP, "none"), entry["failed_rounds"]) == (None, _found(loop, 2))
    assert [entry[_STOP]["reason"] for entry in pinned.starts() if entry.get(_STOP)] == ["limit"]
    assert sidecar.read_bytes() == written and [path.name for path in pinned.artifacts.glob("escalation-*")] == [sidecar.name]
    said = [line for line in done.stderr.splitlines() if not line.startswith("note: ")]
    assert len(said) == 1 and manifest["reasons"][-1] == said[0], done.stderr
    assert "failed round 2 of max_failed_rounds = 2" in said[0] and "open escalation is the decision to make" in said[0], said[0]
    assert _STORY in said[0] and "sha256" not in said[0], said[0]


def test_an_open_sidecar_above_the_limit_names_the_count(launch_repository, tmp_path):
    """The count stands above a limit a later segment launch lowered, with the sidecar open: the line names the count
    and that limit, and the start records no stop."""
    pinned = _Pinned(launch_repository, tmp_path, {_LIMIT_KEY: 2})
    pinned.made(pinned.start(_STORY, "--fix-round", "review"))
    done, _ = pinned.stopped(_STORY, "--fix-round", "review")
    assert done.returncode == 1, done.stderr
    pinned.sidecar(_LIMIT_ROUTE)
    pinned.boundary({**pinned.values, _LIMIT_KEY: 1})
    done, held = pinned.stopped(_STORY)
    [manifest] = _printed(done.stdout)
    assert (done.returncode, _route(manifest), manifest["armed"]) == (1, "decision-pending", False), done.stderr
    assert json.loads(pinned.tip_file().read_bytes()[len(held) :]).get(_STOP, "none") is None
    said = [line for line in done.stderr.splitlines() if not line.startswith("note: ")]
    assert len(said) == 1 and "failed round 2 of max_failed_rounds = 1" in said[0], done.stderr


# ---------------------------------------------------------------------------
# Beside the named tests: a start stopped before it counted
# ---------------------------------------------------------------------------


def _stopped_entry(stop):
    """A start of the story that recorded no count, null, and `stop` under the stop's key."""
    entry = {"entry": "story-start", "story": _STORY, "run_id": None, "tips": {_EPIC_BRANCH: _TIP}, "story_outcome": None, "failed_rounds": None, _STOP: stop}
    return lambda records: records.entry(entry)


_UNREAD_STOP = {"reason": "unreadable-record", "limit": 3, "record": "/sample/step-log.jsonl"}
# Each start with no count: what it records under the stop's key, and whether the count passes over it.
_NULLS = {
    "a-start-a-record-that-did-not-read-stopped-is-passed-over": (_UNREAD_STOP, True),
    "a-null-beside-a-limit-stop-does-not-read": ({**_UNREAD_STOP, "reason": "limit", "record": None}, False),
    "a-null-beside-a-stop-of-no-object-does-not-read": ("unreadable-record", False),
    "a-null-beside-no-stop-does-not-read": (None, False),
}


@pytest.mark.parametrize("case", list(_NULLS))
def test_a_start_stopped_before_it_counted(case, tmp_path, monkeypatch):
    stop, passed = _NULLS[case]
    records = _counted_over_records([_gate_start(), _start("gate"), _stopped_entry(stop)], tmp_path, monkeypatch)
    if not passed:
        with pytest.raises(records.library.UnreadRecord, match="holds failed_rounds in a shape this release does not read"):
            records.start("review")
        return
    # Counted as if that start had not been made: the gate round before it is the previous start.
    assert records.start("review").recorded() == _found("review", 2, True, gate_starts=1)


def test_an_outcome_before_a_shrunk_record_restarts_the_count_once_it_is_restored(launch_repository, tmp_path):
    """The story passes its gate, and its outcome is recorded while the gate-start record is gone, which a start of it
    then stops for: the first start after the record is restored finds the reset."""
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.made(pinned.launch(), pinned.gate_cycle(), pinned.start(_STORY, "--fix-round", "gate"), pinned.gate_cycle())
    pinned.gate(_STORY, "PASS")
    pinned.swept(_STORY)
    path = pinned.path("gate-worktrees")
    kept = path.read_bytes()
    path.unlink()
    pinned.made(pinned.start(_OTHER))
    assert pinned.starts(_OTHER)[-1]["story_outcome"]["outcome"] == "advance"
    done, _ = pinned.stopped(_STORY)
    assert (done.returncode, pinned.starts()[-1][_STOP]["reason"]) == (1, "shrunk-record"), done.stderr
    path.write_bytes(kept)
    pinned.made(pinned.start(_STORY))
    assert pinned.counts() == [_found("gate", 1, True, gate_starts=1), _found(None, 1), _found(None, 0, gate_starts=2, resets=1)]


@pytest.mark.parametrize("case", ["the-step-log-restored", "the-gate-start-record-restored"])
def test_a_record_restored_after_a_stop(case, launch_repository, tmp_path):
    """The next start after the record is restored counts as if the stopped start had not been made, or, after a shrunk
    record, as the stopped start left the count."""
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.made(pinned.gate_cycle(), pinned.start(_STORY, "--fix-round", "gate"))
    pinned.step(_PLANNING_CLOSE, story=_OTHER)
    path = pinned.path("step-log" if case == "the-step-log-restored" else "gate-worktrees")
    kept = path.read_bytes()
    if case == "the-step-log-restored":
        path.write_bytes(b"sample\n" + kept)
        stopped = None
    else:
        path.unlink()
        stopped = _found("review", 1, gate_starts=0)
    done, _ = pinned.stopped(_STORY, "--fix-round", "review")
    assert done.returncode == 1, done.stderr
    path.write_bytes(kept)
    pinned.made(pinned.start(_STORY, "--fix-round", "review"))
    assert pinned.counts() == [_found("gate", 1, True, gate_starts=1), stopped, _found("review", 2, True, gate_starts=1)]
    assert pinned.starts()[-1][_STOP] is None


@pytest.mark.parametrize("case", ["a-gate-round-on-it-stops-for-the-record", "a-start-after-the-stop-stops-again"])
def test_a_shrunk_gate_start_record_stops_each_start(case, launch_repository, tmp_path):
    """A gate round on a shrunk gate-start record finds no gate cycle behind it either: it stops for the record. And
    the start after a stop for the record, which recorded the fewer entries it found, compares with the most an earlier
    start found, and stops again."""
    pinned = _Pinned(launch_repository, tmp_path)
    if case.startswith("a-gate-round"):
        pinned.made(pinned.gate_cycle(), pinned.start(_STORY, "--fix-round", "gate"), pinned.gate_cycle(), pinned.start(_STORY, "--fix-round", "gate"))
        path = pinned.path("gate-worktrees")
        path.unlink()
        pinned.commit("sample-fix")
        stopped = _Stopped(*pinned.stopped(_STORY, "--fix-round", "gate"), "shrunk-record", 3, _found("gate", 2, gate_starts=0), path)
    else:
        made = _STOPS["the-gate-start-record-gone-after-it-held-some"][1](pinned)
        assert _stop_problems(pinned, made) == [], made.done.stderr
        stopped = _Stopped(*pinned.stopped(_STORY), "shrunk-record", 3, _found(None, 2, gate_starts=0), made.record)
    assert _stop_problems(pinned, stopped) == [], stopped.done.stderr


def _one_gate_start_fewer(p: _Pinned) -> Path:
    """The gate-start record without the story's latest gate-start entry."""
    path = p.path("gate-worktrees")
    lines = path.read_bytes().splitlines(keepends=True)
    ours = [index for index, line in enumerate(lines) if json.loads(line)["entry"] == "gate-start" and json.loads(line)["story"] == _STORY]
    del lines[ours[-1]]
    path.write_bytes(b"".join(lines))
    return path


@pytest.mark.parametrize("case", ["a-shrunk-record-at-the-limit", "a-gate-round-with-no-gate-cycle-at-the-limit"])
def test_two_stops_at_once_take_the_first(case, launch_repository, tmp_path):
    """A start the limit stops, after a stop at the limit, that a fail-closed reason stops too: it stops for that
    reason, whose way out the limit's would hide."""
    pinned = _Pinned(launch_repository, tmp_path, {_LIMIT_KEY: 1})
    if case.startswith("a-shrunk"):
        pinned.made(pinned.gate_cycle())
        done, _ = pinned.stopped(_STORY, "--fix-round", "gate")
        assert done.returncode == 1 and pinned.starts()[-1][_STOP]["reason"] == "limit", done.stderr
        path = _one_gate_start_fewer(pinned)
        stopped = _Stopped(*pinned.stopped(_STORY), "shrunk-record", 1, _found(None, 1), path)
    else:
        done, _ = pinned.stopped(_STORY, "--fix-round", "review")
        assert done.returncode == 1 and pinned.starts()[-1][_STOP]["reason"] == "limit", done.stderr
        pinned.commit("sample-fix")
        stopped = _Stopped(*pinned.stopped(_STORY, "--fix-round", "gate"), "no-gate-cycle", 1, _found("gate", 1))
    assert _stop_problems(pinned, stopped) == [], stopped.done.stderr


@pytest.mark.parametrize("case", ["a-shrunk-gate-start-record", "a-gate-round-with-no-gate-cycle"])
def test_an_open_sidecar_outranks_each_fail_closed_stop(case, launch_repository, tmp_path):
    """With the story's escalation sidecar open, a start that would stop fail-closed below the limit records no stop
    and exits 0."""
    pinned = _Pinned(launch_repository, tmp_path)
    if case.startswith("a-shrunk"):
        pinned.made(pinned.gate_cycle(), pinned.start(_STORY, "--fix-round", "gate"), pinned.gate_cycle(), pinned.start(_STORY, "--fix-round", "gate"))
        _one_gate_start_fewer(pinned)
        loop, found = None, _found(None, 2, gate_starts=1)
    else:
        pinned.made(pinned.gate_cycle(), pinned.start(_STORY, "--fix-round", "gate"))
        pinned.commit("sample-fix")
        loop, found = "gate", _found("gate", 1, gate_starts=1)
    pinned.sidecar()
    done, held = pinned.stopped(_STORY, *(("--fix-round", loop) if loop else ()))
    assert _stop_problems(pinned, _Stopped(done, held, None, 3, found)) == [], done.stderr
    assert _route(_printed(done.stdout)[-1]) == "decision-pending"


@pytest.mark.parametrize("case", ["a-pipe", "a-folder"])
def test_the_current_tip_record_that_is_no_regular_file_stops_the_start(case, launch_repository, tmp_path):
    """A pipe would hold the start's read for ever: the record is lost before anything reads it, and nothing is
    appended."""
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.made(pinned.start(_STORY))
    path = pinned.tip_file()
    path.unlink()
    if case == "a-pipe":
        os.mkfifo(path)
    else:
        path.mkdir()
    done = pinned.session(pinned.start(_STORY)).done
    said = [line for line in done.stderr.splitlines() if not line.startswith("note: ")]
    [manifest] = _printed(done.stdout)
    [reason] = manifest["reasons"]
    assert (done.returncode, said) == (1, []) and reason.startswith(f"{_LOST_RECORD}: "), done.stderr
    assert str(path) in reason and "no regular file" in reason and _route(manifest) == "story-boundary", manifest
    held = os.lstat(path).st_mode
    assert stat.S_ISFIFO(held) if case == "a-pipe" else (stat.S_ISDIR(held) and not any(path.iterdir()))


# The line of preflight_check.py that keeps that refusal, and the one a seeded copy holds in its place.
_KEEPS_THE_REFUSAL = ("        if route == ucg_records.DECISION_PENDING:\n            raise unread\n", "        if False:\n            raise unread\n")


# The current segment's tip record is none of them: one that does not read is lost, which is a RED under an open sidecar too.
@pytest.mark.parametrize("case", ["the-step-log", "an-earlier-tip-record", "seeded-the-step-log", "seeded-an-earlier-tip-record"])
def test_an_unreadable_record_under_an_open_sidecar_keeps_the_refusal(case, launch_repository, tmp_path):
    scripts = _seeded_copy(tmp_path, "preflight_check.py", *_KEEPS_THE_REFUSAL) if case.startswith("seeded") else _SCRIPTS
    pinned = _Pinned(launch_repository, tmp_path, scripts=scripts)
    pinned.made(pinned.gate_cycle(), pinned.start(_STORY, "--fix-round", "review"))
    pinned.step(_PLANNING_CLOSE, story=_OTHER)
    path = (_write("step-log", b"sample\n") if case.endswith("the-step-log") else _an_earlier_segment(_prepended(b"sample\n")))(pinned)
    pinned.sidecar()
    done, held = pinned.stopped(_STORY, "--fix-round", "review")
    said = [line for line in done.stderr.splitlines() if not line.startswith("note: ")]
    if case.startswith("seeded"):
        # Without that check the start stops for the record, over the open escalation.
        assert _route(_printed(done.stdout)[-1]) == _LIMIT_ROUTE and len(said) == 1, done.stderr
        return
    assert (done.returncode, done.stdout, len(said)) == (1, "", 1), done.stderr
    assert said[0].startswith("UltraCode-Goal: preflight_check.py could not record the story start: ") and str(path) in said[0], said[0]
    assert pinned.tip_file().read_bytes() == held


def test_a_start_an_unreadable_record_stops_records_no_outcome(launch_repository, tmp_path):
    """In a run, the story started before has passed its gate: the stopped start records no outcome of it, and the next
    start, once the record is restored, records it."""
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.made(pinned.launch(), pinned.start(_OTHER))
    pinned.gate(_OTHER, "PASS")
    pinned.swept(_OTHER)
    pinned.step(_PLANNING_CLOSE, story=_OTHER)
    path = pinned.path("step-log")
    kept = path.read_bytes()
    path.write_bytes(b"sample\n" + kept)
    done, held = pinned.stopped(_STORY)
    entry = json.loads(pinned.tip_file().read_bytes()[len(held) :])
    assert done.returncode == 1 and (entry["run_id"], entry["story_outcome"]) == (pinned.starts(_OTHER)[-1]["run_id"], None), done.stderr
    assert entry[_STOP] == {"reason": "unreadable-record", "limit": 3, "record": str(path)}
    path.write_bytes(kept)
    pinned.made(pinned.start(_STORY))
    told = pinned.starts()[-1]["story_outcome"]
    assert (told["story"], told["outcome"]) == (_OTHER, "advance")


# Each way a run goes on after a record that did not read stopped a start: the record, whether it is put back as it was,
# and the call that follows.
_AFTER_AN_UNREAD_STOP = {
    "the-run-ends-with-the-step-log-put-back": ("step-log", True, "end"),
    "the-run-ends-with-the-step-log-as-it-is": ("step-log", False, "end"),
    "the-run-ends-with-the-gate-start-record-as-it-is": ("gate-worktrees", False, "end"),
    "another-story-starts-with-the-step-log-put-back": ("step-log", True, "start"),
}


@pytest.mark.parametrize("case", list(_AFTER_AN_UNREAD_STOP))
def test_the_story_before_such_a_stop_keeps_its_outcome(case, launch_repository, tmp_path):
    """The start of the second story is stopped, and that story does not start again: the run's last story is still the
    one before it, whose outcome the run's end, or the start of a third story, records."""
    kind, put_back, then = _AFTER_AN_UNREAD_STOP[case]
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.made(pinned.launch(), pinned.start(_OTHER), pinned.gate_cycle(_OTHER))
    pinned.gate(_OTHER, "PASS")
    pinned.swept(_OTHER)
    pinned.step(_PLANNING_CLOSE, story=_OTHER)
    path = pinned.path(kind)
    kept = path.read_bytes()
    path.write_bytes(b"sample\n" + kept)
    done, _ = pinned.stopped(_STORY)
    assert (done.returncode, pinned.starts()[-1][_STOP]["reason"]) == (1, "unreadable-record"), done.stderr
    if put_back:
        path.write_bytes(kept)
    held = pinned.tip_file().read_bytes()
    pinned.made(pinned.call("run_launch.py", "--end") if then == "end" else pinned.start(_THIRD))
    entry = json.loads(pinned.tip_file().read_bytes()[len(held) :])
    assert entry["entry"] == ("closing" if then == "end" else "story-start"), entry
    assert (entry["story_outcome"]["story"], entry["story_outcome"]["outcome"]) == (_OTHER, "advance"), entry
    assert _records().gated_stories(pinned.common_dir, pinned.segment) == {_OTHER: "advance"}


def test_a_run_whose_one_start_such_a_stop_ended_closes_no_story(launch_repository, tmp_path):
    """No story of the run ran, so its end names none, as the end of a run that started none."""
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.made(pinned.launch())
    pinned.step(_PLANNING_CLOSE, story=_OTHER)
    _write("step-log", b"sample\n")(pinned)
    done, held = pinned.stopped(_STORY)
    entry = pinned.starts()[-1]
    assert (done.returncode, entry[_STOP]["reason"]) == (1, "unreadable-record") and entry["run_id"], done.stderr
    held = pinned.tip_file().read_bytes()
    [printed] = pinned.made(pinned.call("run_launch.py", "--end"))
    assert (printed["ended"], printed["story_outcome"]) == (entry["run_id"], None)
    assert pinned.tip_file().read_bytes() == held


def test_a_grant_of_a_limit_stop_lets_the_next_start_go_on(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path, {_LIMIT_KEY: 2})
    pinned.made(pinned.start(_STORY, "--fix-round", "review"))
    done, _ = pinned.stopped(_STORY, "--fix-round", "review")
    assert done.returncode == 1, done.stderr
    grant = {"entry": _GRANT, "story": _STORY, "stop_sha256": _line_hash(pinned.lines()[-1]), "session_id": _GRANT_SESSION, "written_at": _GRANT_TIME}
    _append(pinned.path("step-log"), grant)
    seen = pinned.session(pinned.start(_STORY)).done
    assert (seen.returncode, seen.stderr.splitlines()) == (0, [_grant_line("review")]), seen.stderr
    assert (pinned.counts()[-1], pinned.starts()[-1][_STOP]) == (_found(None, 0, resets=1), None)


_A_ROUTE_SPELLED = "\n\ndef _sample_route():\n    return 'failed-round-limit'\n"


@pytest.mark.parametrize("case", ["no-reader-spells-the-route", "seeded-a-reader-that-spells-the-route"])
def test_the_limit_route_taken_from_the_vocabulary(case):
    """The route of a stop is the vocabulary's escalation kind, spelled by no reader of the count."""
    texts = [path.read_text(encoding="utf-8") for path in _SPELLERS]
    if case.startswith("seeded"):
        texts[1] += _A_ROUTE_SPELLED
    spelled = [[node.value for node in ast.walk(ast.parse(text)) if isinstance(node, ast.Constant) and node.value == _LIMIT_ROUTE] for text in texts]
    assert spelled == ([[], [_LIMIT_ROUTE]] if case.startswith("seeded") else [[], []])
