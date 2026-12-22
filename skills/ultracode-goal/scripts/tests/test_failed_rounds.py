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
  for an earlier entry of the story that holds the field in another shape;
  `test_a_line_cut_off_at_the_end_is_left_out_with_a_note`: in the gate-start
  record and in a tip record, where the step log refuses it.
- `test_an_entry_from_before_the_count`: an earlier entry with no such field reads
  as a start that counted nothing; `test_a_name_beside_the_six_is_not_read`: one
  that holds a name beside the six reads as the six it holds.
- `test_the_segments_up_to_the_starts_are_read`: the tip record of a segment after
  the start's is not read, and a start of that segment reads both.
- `test_the_kinds_that_restart_the_count` and `test_the_gate_start_entry_named_alike`:
  the vocabulary's kinds, which the code takes from there and spells nowhere else,
  and the gate-start entry as the gate's script writes it.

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
import json
import os
import shlex
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_TESTS = _SCRIPTS / "tests"
_KERNEL_FLAGS = ("-I", "-S", "-B")
_EPIC_BRANCH = "ultracode/epic-61"
_STORY, _OTHER = "61-1-sample-story", "61-2-sample-story"
_OTHER_SESSION = "another-sample-session"
_MANIFEST_KEYS = {"armed", "checks", "reasons", "handoff"}
# The keys of a plain start's entry, the new one among them.
_ENTRY_KEYS = {
    "schema",
    "entry",
    "segment",
    "run_id",
    "story",
    "written_at",
    "pin_digest",
    "tips",
    "reds",
    "program_valued_git_keys",
    "interpreter",
    "story_outcome",
    "failed_rounds",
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
    """A repository a segment launch pinned, its record holding the folders a gate leaves its files in, on its Epic
    branch, and the calls its sessions make there."""

    def __init__(self, fixture, tmp_path: Path):
        self.fixture, self.repo, self.tmp_path, self.env = fixture, fixture.repo, tmp_path, fixture.env
        self.assessments = fixture.repo / "_bmad-output" / "test-artifacts"
        self.trace = self.assessments / "traceability"
        self.artifacts = fixture.repo / "_bmad-output" / "implementation-artifacts"
        # The folder of the Epic's run under the runs root, which holds the run's decision log.
        self.run_folder = fixture.repo / "_bmad-output" / "ultracode-goal" / "epic-61"
        self.values = {
            "trace_output_dir": str(self.trace),
            "test_artifacts": str(self.assessments),
            "implementation_artifacts": str(self.artifacts),
        }
        launch = self._launched()
        self.git("checkout", "-q", "-b", _EPIC_BRANCH)
        self.start_path, self.segment = launch["interpreter"]["start_path"], launch["segment"]
        self.pin_file = fixture.repo / ".git" / "ucg" / "pin.json"
        self.state_root = Path(json.loads(self.pin_file.read_text(encoding="utf-8"))["state_root"])
        self.common_dir = fixture.repo / ".git"
        self._read_hook()

    def _launched(self) -> dict:
        done = self.fixture.run(args=("--workflow-values", json.dumps(self.values)))
        assert done.returncode == 0, done.stderr
        return json.loads(done.stdout)["launch"]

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
        command = shlex.join([self.start_path, *_KERNEL_FLAGS, str(_SCRIPTS / script), *args])
        event = self.tmp_path / f"sample-event-{len(list(self.tmp_path.glob('sample-event-*')))}"
        event.write_text(json.dumps(_helper("stand_in_claude").hook_input(command, self.repo, **changed)), encoding="utf-8")
        return f"CLAUDE_PID=$PPID /bin/sh -c {shlex.quote(self.hook)} < {shlex.quote(str(event))} && {command}"

    def launch(self, **changed) -> str:
        return self.call("run_launch.py", "--epic", "61", "--profile", "light", "--mode", "attended", **changed)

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

    def boundary(self) -> None:
        """A boundary declaration, then the launch of the next segment it is due."""
        now = _record_io().utc_time()
        _append(self.path("step-log"), {"entry": "boundary-declaration", "segment": self.segment, "written_at": now})
        _past_the_second_of(self.segment)
        earlier, self.segment = self.segment, self._launched()["segment"]
        assert self.segment > earlier
        self._read_hook()

    # The records.

    def path(self, kind: str, **parts) -> Path:
        return _records().record_path(kind, self.common_dir, **parts)

    def tip_file(self, segment: str | None = None) -> Path:
        return self.state_root / "tip" / f"{segment or self.segment}.jsonl"

    def lines(self, segment: str | None = None) -> list[bytes]:
        return self.tip_file(segment).read_bytes().splitlines(keepends=True)

    def starts(self, story: str = _STORY) -> list[dict]:
        """Every story-start entry of `story`, in the order of the segments' launches."""
        segments = sorted(path.name for path in (self.state_root / "segments").iterdir())
        entries = [json.loads(line) for segment in segments if self.tip_file(segment).exists() for line in self.lines(segment)]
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

_SEGMENT, _LATER = "seg-20260101T000000Z", "seg-20260102T000000Z"
# The Epic branch's tip, the one it moved to, and the tip of a protected branch, which no start compares.
_TIP, _MOVED, _MAIN = "1" * 40, "2" * 40, "3" * 40


class _Records:
    """A repository of its own, its state root under `tmp_path`, holding the records a case writes in order, and the
    starts it makes: each one calls failed_rounds and appends the entry a story start appends."""

    def __init__(self, tmp_path: Path, monkeypatch):
        monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "sample-state"))
        self.common_dir = _helper("ucg_git").init(tmp_path / "sample-repository") / ".git"
        self.library = _records()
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
        found = self.library.failed_rounds(
            self.common_dir, self.segment, story, fix_round=loop, route=route, epic_branch=_EPIC_BRANCH, epic_tip=tip
        )
        entry = {
            "entry": "story-start",
            "segment": self.segment,
            "run_id": None,
            "story": story,
            "tips": {_EPIC_BRANCH: tip, "main": _MAIN},
            "reds": [],
            "story_outcome": None,
            "failed_rounds": found.recorded(),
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


def _closing(outcome: str, story: str = _STORY):
    held = {"story": story, "outcome": outcome, "reasons": ["sample"]}
    entry = {"entry": "closing", "run_id": "epic-61-20260101T000000Z", "story_outcome": held}
    return _of(story, lambda records: records.entry(entry), lambda: _closing(outcome, _OTHER))


def _told_by_another(outcome: str, story: str = _STORY):
    """Another story's start, which records the outcome of `story`."""
    held = {"story": story, "outcome": outcome, "reasons": ["sample"]}
    entry = {"entry": "story-start", "story": "61-9-sample-story", "run_id": None, "tips": {}, "story_outcome": held, "failed_rounds": _found(None, 0)}
    return _of(story, lambda records: records.entry(entry), lambda: _told_by_another(outcome, _OTHER))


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


def _counted_over_records(steps, tmp_path, monkeypatch) -> _Records:
    records = _Records(tmp_path, monkeypatch)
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
    p.made(p.start(_STORY, "--fix-round", "gate"))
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
    assert {key: value for key, value in plain.items() if key not in ("written_at", "failed_rounds")} == {
        key: value for key, value in fixing.items() if key not in ("written_at", "failed_rounds")
    }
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
    pinned = _Pinned(launch_repository, tmp_path)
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
    # An outcome's standing is settled at the story's first start after it: a gate cycle opened after that start does
    # not make it a reset, and one opened before that start reads as behind it.
    "an-advance-found-no-reset-stays-none-after-a-later-gate-cycle": (
        [_gate_start(), _start("gate"), _closing("advance"), _start("review"), _gate_start(), _start("review")],
        [_found("gate", 1, True, gate_starts=1), _found("review", 2, True, gate_starts=1), _found("review", 3, True, gate_starts=2)],
    ),
    "a-gate-cycle-opened-after-an-advance-and-before-the-next-start-reads-as-one-behind-it": (
        [_gate_start(), _start("gate"), _closing("advance"), _gate_start(), _start()],
        [_found("gate", 1, True, gate_starts=1), _found(None, 0, gate_starts=2, resets=1)],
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


@pytest.mark.parametrize("case", ["an-advance-recorded-after-a-gate-cycle-restarts-the-count", *_RESET_OVER_RECORDS, *_amid(_RESET_OVER_RECORDS)])
def test_reset_rules(case, request, tmp_path, monkeypatch):
    if case != "an-advance-recorded-after-a-gate-cycle-restarts-the-count":
        steps, expected = _over_records(_RESET_OVER_RECORDS, case)
        assert _counted_over_records(steps, tmp_path, monkeypatch).counts() == expected
        return
    pinned = _Pinned(request.getfixturevalue("launch_repository"), tmp_path)
    assert pinned.counts() == [] and _advance_recorded_after_a_gate_cycle(pinned) == pinned.counts()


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
    pinned = _Pinned(launch_repository, tmp_path)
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


# Each grant: the round before it, the story whose start it names, and the loop the line names, None for a start that
# named none.
_GRANTS = {
    "a-grant-of-a-gate-round": ("gate", _STORY, "gate"),
    "a-grant-of-a-review-round": ("review", _STORY, "review"),
    "a-grant-naming-a-plain-start": (None, _STORY, None),
    "a-grant-naming-a-start-of-another-story": ("review", _OTHER, None),
}


@pytest.mark.parametrize("case", list(_GRANTS))
def test_first_start_after_grant_prints_it(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    loop, named, said = _GRANTS[case]
    if loop == "gate":
        pinned.made(pinned.gate_cycle(), pinned.start(_STORY, "--fix-round", "gate"), pinned.gate_cycle())
        pinned.made(pinned.start(_STORY, "--fix-round", "gate"))
    else:
        options = () if loop is None else ("--fix-round", loop)
        pinned.made(pinned.start(_STORY, *options), pinned.start(_STORY, *options), pinned.start(_OTHER, "--fix-round", "review"))
    before = pinned.counts()[-1]["count"]
    assert before == (0 if loop is None else 2)
    # The stop's entry: the latest start of the story the grant names, its sha256 that of its line in the tip record.
    lines = [line for line in pinned.lines() if json.loads(line).get("story") == named and json.loads(line)["entry"] == "story-start"]
    sha = _line_hash(lines[-1])
    grant = {"entry": _GRANT, "story": _STORY, "stop_sha256": sha, "session_id": _GRANT_SESSION, "written_at": _GRANT_TIME}
    # Another story's grants, one before the story's and one after it, are none of the story's.
    beside = {**grant, "story": _OTHER, "session_id": _OTHER_SESSION, "written_at": "2026-01-02T03:04:06Z"}
    for entry in (beside, grant, beside):
        _append(pinned.path("step-log"), entry)

    seen = pinned.session(pinned.start(_STORY)).done
    assert seen.returncode == 0, seen.stderr
    [manifest] = _printed(seen.stdout)
    assert set(manifest) == _MANIFEST_KEYS
    assert seen.stderr.splitlines() == [_grant_line(said, None if named == _STORY else sha)]
    assert pinned.counts()[-1] == _found(None, 0, gate_starts=2 if loop == "gate" else 0, resets=1)
    # Only the first start after it prints it; the next one counts on from 0.
    again = pinned.session(pinned.start(_STORY, "--fix-round", "review")).done
    assert (again.returncode, again.stderr) == (0, ""), again.stderr
    assert pinned.counts()[-1] == _found("review", 1, counted=True, gate_starts=2 if loop == "gate" else 0, resets=1)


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
    "no-counted-round-and-no-gate-start": ([_start()], _TIP, (False, False, True, 0)),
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


def _not_readable(kind: str):
    """A record of the kind `kind` this account cannot read."""

    def put(p: _Pinned) -> Path:
        path = p.path(kind)
        path.chmod(0)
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


_OLDER = "seg-20010101T000000Z"


def _an_earlier_segment(change):
    """An earlier segment's record and tip record, the tip record then changed by `change`."""

    def put(p: _Pinned) -> Path:
        segments = p.state_root / "segments"
        shutil.copytree(segments / p.segment, segments / _OLDER)
        path = p.tip_file(_OLDER)
        shutil.copy(p.tip_file(), path)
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


def _earlier_start_holding(value):
    """The story's earlier start, rewritten to hold `value` under the count's key."""

    def put(p: _Pinned) -> Path:
        path = p.tip_file()
        lines = path.read_bytes().splitlines(keepends=True)
        entry = json.loads(lines[-1])
        assert entry["story"] == _STORY
        entry["failed_rounds"] = value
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
    "a-gate-start-record-this-account-cannot-read": (_not_readable("gate-worktrees"), "cannot be read or written (Permission denied)"),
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
}


@pytest.mark.parametrize("case", list(_UNREAD))
def test_a_record_that_does_not_read_refuses_the_start(case, launch_repository, tmp_path):
    if case.endswith("cannot-read") and os.geteuid() == 0:
        pytest.skip("the superuser reads any file")
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.made(pinned.gate_cycle(), pinned.start(_STORY, "--fix-round", "review"))
    pinned.step(_PLANNING_CLOSE, story=_OTHER)
    damage, says = _UNREAD[case]
    path = damage(pinned)
    held = pinned.tip_file().read_bytes()
    done = pinned.session(pinned.start(_STORY, "--fix-round", "review")).done
    assert (done.returncode, done.stdout) == (1, ""), done.stderr
    said = [line for line in done.stderr.splitlines() if not line.startswith("note: ")]
    assert len(said) == 1 and said[0].startswith("UltraCode-Goal: preflight_check.py could not record the story start: "), done.stderr
    assert str(path) in said[0] and says in said[0] and said[0].endswith("Then make the same call again."), said[0]
    assert pinned.tip_file().read_bytes() == held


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
    pinned = _Pinned(launch_repository, tmp_path)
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


def _before_the_count():
    """A start of the story whose entry holds no count, as one an earlier release wrote."""
    entry = {"entry": "story-start", "story": _STORY, "run_id": None, "tips": {_EPIC_BRANCH: _TIP}, "story_outcome": None}
    return lambda records: records.entry(entry)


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


def test_a_name_beside_the_six_is_not_read(tmp_path, monkeypatch):
    """An earlier start of the story whose count holds a name beside the six reads as the six it holds."""
    held = {**_found("review", 1, True), "sample_name": "sample"}
    entry = {"entry": "story-start", "story": _STORY, "run_id": None, "tips": {_EPIC_BRANCH: _TIP}, "story_outcome": None, "failed_rounds": held}
    records = _counted_over_records([lambda records: records.entry(entry), _start("review")], tmp_path, monkeypatch)
    assert [found.recorded() for found in records.returned] == [_found("review", 2, True)]


# ---------------------------------------------------------------------------
# Beside the named tests: the segments read
# ---------------------------------------------------------------------------


def _back_to(segment: str):
    """The start's segment set back to `segment`, the later one's folder and tip record left where they are."""
    return lambda records: setattr(records, "segment", segment)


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
    "a-grant-after-an-outcome-reset-found-once": (
        [_gate_start(), _start("gate"), _gate_start(), _closing("advance"), _start(), _step(_GRANT), _start(), _start()],
        [0, 0, 1, 0],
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
