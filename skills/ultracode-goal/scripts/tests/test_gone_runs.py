#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for what the launch of a UCG run, `run_launch.py`, does with the other runs it finds.

It closes each open run whose process is gone, with the closing entry the run's
own end would have left, and leaves every other run as it is.

- `test_second_run_not_refused`: a launch while the process of another run still
  runs goes through, both records stand, and no run is closed.
- `test_gone_run_closed`: an open run whose process is gone, its pid used again
  by another process included, gets one run-end entry, reason `session-gone`.
- `test_record_lost_closed`: the same for a run whose record is missing or cannot
  be read, reason `record-lost`, or reads and differs from its launch entry,
  reason `record-changed`, and the launch goes on.
- `test_nothing_else_is_closed`: a lost record whose process runs, a process
  that cannot be decided, and an entry that is no launch entry.
- `test_gone_run_outcome_recomputed`: the launch that finds a run's process gone
  leaves the closing entry `--end` would have left, with the reason of the
  run's end beside the outcome, under the gone run's own profile, in the segment it was last in, read before the launch moves the
  checkout; a run whose record is lost has an unreadable outcome.
- `test_gone_runs_closed_by_one_launch`: each with its own story, and one that
  started none with no closing entry.
- `test_gone_run_whose_tip_record_does_not_read_is_closed`: that launch goes on,
  and says which run has no closing entry.
- `test_refused_launch_closes_no_gone_run`: a launch that refuses writes neither
  entry, and says nothing of a close. The seeded case is one that goes on.

Each call is made as `launched_run.py` says. Every name, key and value is
invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import shlex
from datetime import datetime, timezone
from pathlib import Path

import pytest
from launched_run import (
    _Driven,
    _EPIC,
    _FIRST,
    _LATER,
    _LATEST,
    _LOST_RECORDS,
    _OTHER_SESSION,
    _OUTCOMES,
    _Pinned,
    _SECOND,
    _THIRD,
    _changed_files,
    _git_helper,
    _is_the_outcome,
    _printed,
    _run_ends,
    _time_in,
    _told,
)


# ---------------------------------------------------------------------------
# Which run a launch closes
# ---------------------------------------------------------------------------


def test_second_run_not_refused(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    # The second session starts, launches and ends while the first one's process still runs.
    pinned.launched(pinned.call(), pinned.elsewhere(pinned.call(session_id="another-sample-session")))
    records = list(pinned.records().values())
    assert sorted(record["session_id"] for record in records) == ["another-sample-session", "sample-session"]
    assert records[0]["pid"] != records[1]["pid"]
    chain = pinned.chain()
    assert sorted(entry["run_id"] for entry in chain) == sorted(record["run_id"] for record in records)
    assert [entry["entry"] for entry in chain] == ["run-launch", "run-launch"]


@pytest.mark.parametrize("gone", ["its-process-ended", "its-pid-used-again"])
def test_gone_run_closed(gone, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.launched(pinned.call())
    [first] = [entry["run_id"] for entry in pinned.chain()]
    if gone == "its-pid-used-again":  # this process has the pid, and another start time
        pinned.change(pid=os.getpid(), start_time=1)
    before = datetime.now(timezone.utc)
    seen = pinned.launched(pinned.call())
    chain = pinned.chain()
    assert [entry["entry"] for entry in chain] == ["run-launch", "run-end", "run-launch"]
    written_at = _time_in(chain[1], before)
    assert chain[1] == {"schema": 1, "entry": "run-end", "run_id": first, "reason": "session-gone", "written_at": written_at}
    assert json.loads(seen.done.stdout)["closed"] == [{"run_id": first, "reason": "session-gone"}]
    # A third launch closes the second run alone.
    second = chain[2]["run_id"]
    pinned.launched(pinned.call())
    assert _run_ends(pinned.chain()) == [(first, "session-gone"), (second, "session-gone")]
    assert len(pinned.records()) == 3


# What becomes of the first run's record: None where it is gone, else the content it holds then.
_LOST = {
    "missing": lambda record: None,
    "unreadable": lambda record: "{",
    "of-no-schema": lambda record: json.dumps({name: value for name, value in record.items() if name != "schema"}),
    "naming-another-session": lambda record: json.dumps(dict(record, session_id="another-sample-session")),
    "naming-another-process": lambda record: json.dumps(dict(record, pid=record["pid"] + 1)),
    "naming-another-start-time": lambda record: json.dumps(dict(record, start_time=record["start_time"] + 1)),
    "naming-another-mode": lambda record: json.dumps(dict(record, mode="headless")),
    "naming-another-segment": lambda record: json.dumps(dict(record, segment="seg-20260101T000000Z")),
    "naming-another-run": lambda record: json.dumps(dict(record, run_id="epic-61-20260101T000000Z")),
    "naming-another-time": lambda record: json.dumps(dict(record, written_at="2026-01-01T00:00:00Z")),
    "naming-another-epic": lambda record: json.dumps(dict(record, epic="62")),
    "naming-another-checkout": lambda record: json.dumps(dict(record, checkout="/sample/checkout")),
    "naming-another-gate-profile": lambda record: json.dumps(dict(record, gate_profile="production")),
}


@pytest.mark.parametrize("lost", list(_LOST))
def test_record_lost_closed(lost, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.launched(pinned.call())
    [(name, record)] = pinned.records().items()
    content = _LOST[lost](record)
    (pinned.runs / name).unlink()
    if content is not None:
        (pinned.runs / name).write_text(content, encoding="utf-8")
    seen = pinned.launched(pinned.call(session_id="later-sample-session"))
    assert [entry["entry"] for entry in pinned.chain()] == ["run-launch", "run-end", "run-launch"]
    reason = "record-changed" if lost.startswith("naming-") else "record-lost"
    assert _run_ends(pinned.chain()) == [(record["run_id"], reason)]
    output = json.loads(seen.done.stdout)
    assert output["closed"] == [{"run_id": record["run_id"], "reason": reason}]
    written = json.loads((pinned.runs / f"{output['run']['run_id']}.json").read_text(encoding="utf-8"))
    assert written["session_id"] == "later-sample-session"


@pytest.mark.parametrize("case", ["a-lost-record-whose-process-runs", "a-process-that-cannot-be-decided", "an-entry-of-another-kind"])
def test_nothing_else_is_closed(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    if case == "a-lost-record-whose-process-runs":
        remove = f"/bin/rm {shlex.quote(str(pinned.runs))}/*.json"
        pinned.launched(pinned.call(), remove, pinned.elsewhere(pinned.call(session_id="another-sample-session")))
    else:
        pinned.launched(pinned.call())
        changed = {"pid": None} if case == "a-process-that-cannot-be-decided" else {"entry": "sample-entry"}
        pinned.change(**changed, record=False)
        pinned.launched(pinned.call(session_id="another-sample-session"))
    first, second = pinned.chain()
    assert (first["entry"] == "sample-entry") == (case == "an-entry-of-another-kind")
    assert second["entry"] == "run-launch" and second["session_id"] == "another-sample-session"


# ---------------------------------------------------------------------------
# The closing entry of a run whose process is gone
# ---------------------------------------------------------------------------

# Each case of a gone run apart from the outcomes above: the story and the outcome its closing entry names, and what its
# reasons must name.
_GONE = {
    "its-record-lost": (_SECOND, "unreadable", "record"),
    **{case: (_SECOND, "unreadable", "the run's record is lost") for case in _LOST_RECORDS},
    "of-an-earlier-segment": (_SECOND, "advance", ""),
    "of-a-segment-it-was-re-pinned-into": (_SECOND, "defer", ""),
    "an-earlier-segment-whose-record-does-not-read": (_SECOND, "unreadable", "segment.jsonl"),
    "an-earlier-segment-whose-record-does-not-open": (_SECOND, "unreadable", "segment.jsonl"),
    "its-files-on-its-own-branch": (_SECOND, "advance", ""),
    "in-a-linked-worktree": (_SECOND, "defer", ""),
    "in-a-worktree-that-was-removed": (_SECOND, "unreadable", "NOT_EVALUATED"),
}


def _leave(case: str, pinned: _Driven, tmp_path: Path) -> tuple[dict, str, list[str]]:
    """Make the run of `case`, whose process ends; its record, the segment whose tip record its closing entry belongs
    in, and the words of the launch that finds it gone."""
    later, git = pinned.words(profile="production"), _git_helper().git
    if "worktree" in case:
        git(pinned.repo, "switch", "-q", "main")
        worktree = tmp_path / "sample-worktree"
        git(pinned.repo, "worktree", "add", "-q", str(worktree), f"ultracode/epic-{_EPIC}")
        pinned.gate(_SECOND, "CONCERNS", worktree / "sample-kept")
        pinned.gate(_SECOND, "FAIL", pinned.repo / "sample-kept")
        pinned.swept(_SECOND, checkout=worktree)
        pinned.swept(_SECOND, "scope=scoped")
        run = pinned.made(pinned.call(cwd=worktree), pinned.start_of(_SECOND, worktree))[0]["run"]
        if case == "in-a-worktree-that-was-removed":
            git(pinned.repo, "worktree", "remove", "--force", str(worktree))
        return run, pinned.segment, pinned.of_epic("62", profile="production")
    if case == "its-files-on-its-own-branch":
        git(pinned.repo, "add", "-f", "_bmad-output")
        git(pinned.repo, "commit", "-q", "-m", "Sample gate files")
    away = pinned.repo / "sample-kept"
    if case == "of-a-segment-it-was-re-pinned-into":
        run = pinned.made(pinned.call(), pinned.start_of(_FIRST))[0]["run"]
        pinned.gate(_SECOND, "CONCERNS", away)
        pinned.re_pin(_LATER, trace_output_dir=str(away))
        pinned.made(pinned.start_of(_SECOND))
        pinned.re_pin(_LATEST, trace_output_dir=str(pinned.trace))
        return run, _LATER, later
    run = pinned.made(pinned.call(), pinned.start_of(_FIRST), pinned.start_of(_SECOND))[0]["run"]
    if "earlier-segment" in case:
        pinned.gate(_SECOND, "CONCERNS", away)
        pinned.re_pin(_LATER, trace_output_dir=str(away))
    if case == "an-earlier-segment-whose-record-does-not-read":
        path = pinned.state_root / "segments" / pinned.segment / "segment.jsonl"
        path.write_text("sample\n" + path.read_text(encoding="utf-8"), encoding="utf-8")
    elif case == "an-earlier-segment-whose-record-does-not-open":
        path = pinned.state_root / "segments" / pinned.segment / "segment.jsonl"
        path.unlink()
        path.mkdir()
    elif case == "its-record-lost":
        (pinned.runs / f"{run['run_id']}.json").unlink()
    elif case in _LOST_RECORDS:
        _LOST_RECORDS[case](pinned, run)
    return run, pinned.segment, pinned.of_epic("62", profile="production") if case == "its-files-on-its-own-branch" else later


@pytest.mark.parametrize("case", [*_OUTCOMES, *_GONE])
def test_gone_run_outcome_recomputed(case, launch_repository, tmp_path):
    values = {"trace_output_dir": "{project-root}/sample-kept"} if "worktree" in case else None
    pinned = _Driven(launch_repository, tmp_path, values)
    if case in _GONE:
        run, segment, words = _leave(case, pinned, tmp_path)
        expected = _GONE[case]
    else:
        profile, change, outcome, named = _OUTCOMES[case]
        run = pinned.made(pinned.call(pinned.words(profile=profile)), pinned.start_of(_FIRST), pinned.start_of(_SECOND))[0]["run"]
        if change is not None:
            change(pinned, run)
        # The launch that closes the run has the other profile: the run's own record gives the one that counts.
        segment, words = pinned.segment, pinned.words(profile="production" if profile == "light" else "light")
        expected = (_SECOND, outcome, named)
    before = datetime.now(timezone.utc)
    [printed] = pinned.made(pinned.call(words, session_id="later-sample-session"))
    reason = "record-changed" if case in _LOST_RECORDS else "record-lost" if case == "its-record-lost" else "session-gone"
    assert printed["closed"] == [{"run_id": run["run_id"], "reason": reason}]
    assert _run_ends(pinned.chain()) == [(run["run_id"], reason)]
    if case == "its-files-on-its-own-branch":  # the launch took the files with the branch it left
        assert not pinned.trace.exists()
    assert [found for name in (pinned.segment, _LATER, _LATEST) if name != segment for found in pinned.closings(name)] == []
    [closing] = pinned.closings(segment)
    _is_the_outcome(closing["story_outcome"], *expected)
    # The reason says that a launch wrote it, and not the run.
    held = {"run_id": run["run_id"], "reason": reason, "story_outcome": closing["story_outcome"]}
    assert closing == {"schema": 1, "entry": "closing", **held, "written_at": _time_in(closing, before)}


def test_gone_runs_closed_by_one_launch(launch_repository, tmp_path):
    pinned = _Driven(launch_repository, tmp_path)
    # Each later run lives inside the session of the one before, so the three are open until every process has ended.
    # The last of them started no story.
    inner, idle = {"session_id": _OTHER_SESSION}, {"session_id": "idle-sample-session"}
    none = f"{pinned.elsewhere(pinned.call(**idle))} > /dev/null"
    second = " && ".join([pinned.call(pinned.words(profile="production"), **inner), pinned.start_of(_SECOND, **inner), none])
    pinned.made(pinned.call(), pinned.start_of(_FIRST), f"{pinned.elsewhere(second)} > /dev/null")
    first_id, second_id, idle_id = [entry["run_id"] for entry in pinned.chain()]
    pinned.assess(_SECOND, "FAIL")
    outer, later = {"session_id": "third-sample-session"}, {"session_id": "later-sample-session"}
    living = f"{pinned.call(**outer)} > /dev/null"
    # The next launch closes the three; the one after it, made while that run lives, closes none.
    pinned.made(living, f"{pinned.start_of(_THIRD, **outer)} > /dev/null", f"{pinned.elsewhere(pinned.call(**later))} > /dev/null")
    assert _run_ends(pinned.chain()) == [(run_id, "session-gone") for run_id in (first_id, second_id, idle_id)]
    assert [_told(closing) for closing in pinned.closings()] == [(first_id, _FIRST, "reloop"), (second_id, _SECOND, "reloop")]
    reasons = [" ".join(closing["story_outcome"]["reasons"]) for closing in pinned.closings()]
    assert reasons[0] != reasons[1], "the two outcomes were read from one story or under one profile"
    assert [entry["entry"] for entry in pinned.chain()] == ["run-launch"] * 3 + ["run-end"] * 3 + ["run-launch"] * 2


def test_gone_run_whose_tip_record_does_not_read_is_closed(launch_repository, tmp_path):
    pinned = _Driven(launch_repository, tmp_path)
    run = pinned.made(pinned.call(), pinned.start_of(_SECOND))[0]["run"]
    tip = pinned.state_root / "tip" / f"{pinned.segment}.jsonl"
    tip.write_text("sample\n" + tip.read_text(encoding="utf-8"), encoding="utf-8")
    held = tip.read_bytes()
    seen = pinned.launched(pinned.call(session_id="later-sample-session"))
    [printed] = _printed(seen.done.stdout)
    assert printed["closed"] == [{"run_id": run["run_id"], "reason": "session-gone"}]
    assert tip.read_bytes() == held
    # The launch says which run has no closing entry, and why.
    assert "is closed with no closing entry" in seen.done.stderr
    assert run["run_id"] in seen.done.stderr and tip.name in seen.done.stderr and "Traceback" not in seen.done.stderr


@pytest.mark.parametrize("case", ["its-tip-record-reads", "its-tip-record-does-not-read", "seeded-a-launch-that-goes-on"])
def test_refused_launch_closes_no_gone_run(case, launch_repository, tmp_path):
    pinned = _Driven(launch_repository, tmp_path)
    pinned.made(pinned.call(), pinned.start_of(_SECOND))
    if case == "its-tip-record-does-not-read":
        tip = pinned.state_root / "tip" / f"{pinned.segment}.jsonl"
        tip.write_text("sample\n" + tip.read_text(encoding="utf-8"), encoding="utf-8")
    before = pinned.files()
    goes_on = case.startswith("seeded-")
    done = pinned.session(pinned.call(pinned.of_epic("62", "--base", "main" if goes_on else "sample-nowhere"))).done
    changed = _changed_files(before, pinned.files(), pinned)
    if goes_on:
        assert done.returncode == 0 and str(pinned.chain_file) in changed, "a launch that closes the run changes no file"
        return
    assert (done.returncode, done.stdout) == (1, "") and "sample-nowhere" in done.stderr
    assert changed == []
    assert "closed" not in done.stderr
