#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for which stops at the limit on failed rounds are pending, and for what is read to tell.

`resolve_write.py --pending-limit-stops` lists the pending ones, and a grant
answers one; both ask the same test. Beside the cases of `test_resolve_write.py`:

- `test_a_restarted_count_leaves_no_stop_pending`: once the story's count
  restarted after the stop, by an amendment close, a planning-change close, a
  passed gate or a grant that names no stop, the stop is listed no more, a grant of
  it is refused with a line that says so, and the story's next stop is listed.
  `test_another_storys_restart_leaves_the_stop_pending`, with its seeded copy.
- `test_a_restart_before_a_piece_is_seen`: the same, where the step log ends in a
  piece an append cut off after the restart.
- `test_a_stop_behind_another_counted_stop_names_it`: a later round that was
  itself stopped at the limit opened no fix round, and the refusal says so.
- `test_an_earlier_segment_the_listing_passes_over`: one whose folder is missing,
  or whose tip record does not read, is named on stderr, and the stops of the
  others are listed; `test_how_far_back_a_grant_reads`: to the segment that holds
  the stop it names, so damage behind it refuses nothing, and damage on the way
  there does.
- `test_a_start_no_log_line_can_hold`: a stopped start whose text no line can be
  written back from refuses the listing and the grant with a line naming the file,
  and in an earlier segment is passed over like any record that does not read.
- `test_a_count_past_its_limit`: the count and the limit each under its own name,
  and a seeded copy that turns them round.
- `test_the_listing_takes_no_agents_call` and
  `test_the_options_of_a_write_stay_required`: the seeded copies of the two
  controls of those names in `test_resolve_write.py`.
- `test_a_refused_listing_is_no_empty_one`: what `/ucg-resolve` says of one.

The repositories are real ones in a temporary folder, with a stand-in home and a
state root of their own. Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
if str(_TESTS) not in sys.path:
    sys.path.insert(0, str(_TESTS))

from test_failed_rounds import (
    _AMENDMENT_CLOSE,
    _GRANT,
    _OTHER,
    _PLANNING_CLOSE,
    _STORY,
    _cut_off_after,
    _line_hash,
    _linked_to_nothing,
    _locked,
    _made_a_folder,
    _Pinned,
    _piped,
    _prepended,
    _seeded_copy,
)

_WRITER = "resolve_write.py"
_OPENING = "UltraCode-Goal: resolve_write.py recorded no decision: "
_AGAIN = "Once that is cleared, make the same call again."


class _Limited(_Pinned):
    """A pinned repository whose segment holds the limit `limit` on failed rounds, and the stops, the listing and the
    grants of its stories."""

    def __init__(self, fixture, tmp_path: Path, limit: int = 1, **more):
        super().__init__(fixture, tmp_path, {"max_failed_rounds": limit}, **more)

    def at_the_limit(self, story: str = _STORY, loop: str | None = "review") -> dict:
        """What the listing holds of a start of `story` made now, which the limit must stop."""
        done, _ = self.stopped(story, *(() if loop is None else ("--fix-round", loop)))
        line = self.lines()[-1]
        entry = json.loads(line)
        assert (done.returncode, entry["story"], (entry["failed_round_stop"] or {}).get("reason")) == (1, story, "limit"), done.stderr
        return {
            "story": story,
            "stop_sha256": _line_hash(line),
            "count": entry["failed_rounds"]["count"],
            "loop": loop,
            "limit": entry["failed_round_stop"]["limit"],
            "segment": self.segment,
            "written_at": entry["written_at"],
        }

    def next_segment(self, limit: int = 1) -> str:
        """The boundary declared and the next segment launched with `limit`; the id of the one before it."""
        earlier = self.segment
        self.boundary({**self.values, "max_failed_rounds": limit})
        return earlier

    def writer(self, *args: str, **changed) -> str:
        """The shell text of one call of the writer, which the main session makes itself."""
        return self.call(_WRITER, *args, **{"agent_id": None, "agent_type": None, **changed})

    def listing(self) -> subprocess.CompletedProcess:
        return self.session(self.writer("--pending-limit-stops")).done

    def listed(self) -> list[dict]:
        """The stops the listing prints, with nothing on stderr."""
        done = self.listing()
        assert (done.returncode, done.stderr) == (0, ""), done.stderr
        return json.loads(done.stdout)["pending_limit_stops"]

    def grant(self, item: dict) -> subprocess.CompletedProcess:
        """The operator's grant for the stop `item`."""
        folder = self.run_folder
        folder.mkdir(parents=True, exist_ok=True)
        answer = folder / f".resolve-answer-{len(list(folder.iterdir()))}.txt"
        answer.write_text(f"story: {item['story']}\nstop: {item['stop_sha256']}\nSample words.\n", encoding="utf-8")
        return self.session(self.writer("--kind", _GRANT, "--answer-file", str(answer))).done

    def grants(self) -> list[tuple[str, str | None]]:
        """The story and the stop of each grant on record."""
        path = self.path("step-log")
        entries = [json.loads(line) for line in path.read_bytes().splitlines()] if path.exists() else []
        return [(entry["story"], entry.get("stop_sha256")) for entry in entries if entry["entry"] == _GRANT]


def _refused(done: subprocess.CompletedProcess) -> str:
    """The one line of a refused call, which prints nothing else."""
    assert (done.returncode, done.stdout) == (1, "") and done.stderr.startswith(_OPENING), (done.stdout, done.stderr)
    [line] = done.stderr.splitlines()
    return line


# ---------------------------------------------------------------------------
# A count that restarted after the stop
# ---------------------------------------------------------------------------


def _passed_gate(p: _Limited) -> None:
    """The run drove on: a new gate cycle, which the story passes, and the end of the run, which records its outcome."""
    p.made(p.launch(), p.gate_cycle())
    p.gate(_STORY, "PASS")
    p.swept(_STORY)
    # The start the limit stopped was of no run: one of the run's own has its outcome recorded.
    p.session(p.start(_STORY))
    p.made(p.call("run_launch.py", "--end"))
    assert json.loads(p.lines()[-1])["story_outcome"]["outcome"] == "advance"


_RESTARTS = {
    "an-amendment-close": lambda p: p.step(_AMENDMENT_CLOSE),
    "a-planning-change-close": lambda p: p.step(_PLANNING_CLOSE),
    "a-grant-that-names-no-stop": lambda p: p.step(_GRANT),
    "a-passed-gate": _passed_gate,
}


@pytest.mark.parametrize("case", list(_RESTARTS))
def test_a_restarted_count_leaves_no_stop_pending(case, launch_repository, tmp_path):
    pinned = _Limited(launch_repository, tmp_path)
    stop = pinned.at_the_limit()
    assert pinned.listed() == [stop]
    _RESTARTS[case](pinned)
    # The plain start the passed gate needs stops at the limit as well, and is the story's latest stop then.
    latest = _line_hash([line for line in pinned.lines() if (json.loads(line).get("failed_round_stop") or {}).get("reason") == "limit"][-1])
    assert pinned.listed() == []
    held = pinned.grants()
    said = _refused(pinned.grant({**stop, "stop_sha256": latest}))
    assert "the count of failed rounds of the story has restarted already" in said and latest in said, said
    assert f"the story {_STORY} has none. Do not make the same call again" in said and pinned.grants() == held, said
    # The next stop of the story is one of its new count.
    again = pinned.at_the_limit()
    assert again["count"] == 1 and pinned.listed() == [again]


@pytest.mark.parametrize("case", ["an-amendment-close", "a-grant-that-names-no-stop", "control-no-restart"])
def test_a_restart_before_a_piece_is_seen(case, launch_repository, tmp_path):
    """A piece an append cut off at the step log's end hides no restart recorded before it: the listing, which reads the
    whole entries before the piece and names it once, tells the pending stops as it did without the piece."""
    pinned = _Limited(launch_repository, tmp_path)
    stop = pinned.at_the_limit()
    pinned.step(_AMENDMENT_CLOSE, story=_OTHER)
    _RESTARTS.get(case, lambda p: None)(pinned)
    pending = [stop] if case.startswith("control") else []
    assert pinned.listed() == pending
    _cut_off_after("step-log", {"entry": _AMENDMENT_CLOSE, "story": _STORY})(pinned)
    held = pinned.path("step-log").read_bytes()
    done = pinned.listing()
    assert done.returncode == 0 and json.loads(done.stdout)["pending_limit_stops"] == pending, (done.stdout, done.stderr)
    [note] = done.stderr.splitlines()
    assert str(pinned.path("step-log")) in note and pinned.path("step-log").read_bytes() == held, note


@pytest.mark.parametrize("case", ["the-shipped-code", "seeded-any-restart-taken"])
def test_another_storys_restart_leaves_the_stop_pending(case, launch_repository, tmp_path):
    more = {}
    if case.startswith("seeded"):
        filtered = '    steps = [entry for entry in step_entries if entry.get("entry") in kinds and entry.get("story") == story]\n'
        more = {"scripts": _seeded_copy(tmp_path, "lib/ucg_records.py", filtered, filtered.replace(' and entry.get("story") == story', ""))}
    pinned = _Limited(launch_repository, tmp_path, **more)
    stop = pinned.at_the_limit()
    pinned.step(_AMENDMENT_CLOSE, story=_OTHER)
    assert pinned.listed() == ([] if case.startswith("seeded") else [stop])


def test_a_stop_behind_another_counted_stop_names_it(launch_repository, tmp_path):
    pinned = _Limited(launch_repository, tmp_path)
    first, second = pinned.at_the_limit(), pinned.at_the_limit()
    assert (second["count"], pinned.listed()) == (2, [second])
    said = _refused(pinned.grant(first))
    assert f"another start stopped at the limit after it, at {second['written_at']}" in said and "opened a fix round" not in said, said


# ---------------------------------------------------------------------------
# What is read
# ---------------------------------------------------------------------------


def _folder_gone(p: _Limited, segment: str) -> str:
    shutil.move(p.state_root / "segments" / segment, p.tmp_path / "sample-segment")
    return "its folder is missing"


def _all_gone(p: _Limited, segment: str) -> str:
    p.tip_file(segment).unlink()
    return _folder_gone(p, segment)


def _tip_record(change, why: str):
    """The tip record of a segment changed by `change`, and what is said of it."""

    def damage(p: _Limited, segment: str) -> str:
        path = p.tip_file(segment)
        change(path)
        return f"{path}: {why}"

    return damage


_damaged = _tip_record(_prepended(b"sample\n"), "line 1 is not a whole entry")
_PASSED_OVER = {
    "its-folder-missing": _folder_gone,
    "its-folder-and-its-tip-record-missing": _all_gone,
    "its-tip-record-damaged": _damaged,
    "its-tip-record-of-a-newer-release": _tip_record(_prepended(b'{"schema": 2}\n'), "a newer UCG release wrote this record"),
    "its-tip-record-a-pipe": _tip_record(_piped, "it is no regular file"),
    "its-tip-record-a-folder": _tip_record(_made_a_folder, "it is no regular file"),
    "its-tip-record-a-link-to-nothing": _tip_record(_linked_to_nothing, "it links to nothing"),
    "its-tip-record-this-account-cannot-read": _tip_record(_locked, "it cannot be read (Permission denied)"),
}


@pytest.mark.parametrize("case", list(_PASSED_OVER))
def test_an_earlier_segment_the_listing_passes_over(case, launch_repository, tmp_path):
    pinned = _Limited(launch_repository, tmp_path)
    pinned.at_the_limit(_OTHER)
    earlier = pinned.next_segment()
    stop = pinned.at_the_limit()
    why = _PASSED_OVER[case](pinned, earlier)
    done = pinned.listing()
    assert (done.returncode, json.loads(done.stdout)) == (0, {"pending_limit_stops": [stop]}), done.stderr
    [line] = done.stderr.splitlines()
    assert line.startswith("UltraCode-Goal: ") and f"the segment {earlier}" in line and why in line, line
    # A grant of the stop reads no further back than its own segment, and says nothing of the one before.
    done = pinned.grant(stop)
    assert (done.returncode, done.stderr, pinned.grants()) == (0, "", [(_STORY, stop["stop_sha256"])]), done.stderr


# Each damage to a tip record of three segments, the stop in the middle one: the segment it is done to, and whether the
# grant of the stop goes through.
_HOW_FAR = {"behind-the-stop": (0, True), "after-the-stop": (2, False)}


@pytest.mark.parametrize("case", list(_HOW_FAR))
def test_how_far_back_a_grant_reads(case, launch_repository, tmp_path):
    place, granted = _HOW_FAR[case]
    pinned = _Limited(launch_repository, tmp_path)
    segments = [pinned.next_segment()]
    stop = pinned.at_the_limit()
    segments += [pinned.next_segment(), pinned.next_segment()]
    assert segments[1] == stop["segment"]
    why = _damaged(pinned, segments[place])
    # The listing passes over either, and says which.
    done = pinned.listing()
    assert json.loads(done.stdout) == {"pending_limit_stops": [stop]} and why in done.stderr, done.stderr
    done = pinned.grant(stop)
    if granted:
        assert (done.returncode, done.stderr, pinned.grants()) == (0, "", [(_STORY, stop["stop_sha256"])]), done.stderr
        return
    said = _refused(done)
    assert why in said and said.endswith(_AGAIN) and pinned.grants() == [], said


@pytest.mark.parametrize("where", ["in-the-current-segment", "in-an-earlier-segment"])
def test_a_start_no_log_line_can_hold(where, launch_repository, tmp_path):
    pinned = _Limited(launch_repository, tmp_path)
    pinned.at_the_limit(_OTHER)
    path = pinned.tip_file()
    *lines, last = path.read_bytes().splitlines(keepends=True)
    entry = {**json.loads(last), "sample_text": "\ud800"}
    path.write_bytes(b"".join(lines) + json.dumps(entry).encode("ascii") + b"\n")
    if where == "in-an-earlier-segment":
        pinned.next_segment()
        stop = pinned.at_the_limit()
        done = pinned.listing()
        assert (done.returncode, json.loads(done.stdout)) == (0, {"pending_limit_stops": [stop]}), done.stderr
        [line] = done.stderr.splitlines()
        assert str(path) in line, line
        assert pinned.grant(stop).returncode == 0
        return
    for done in (pinned.listing(), pinned.grant({"story": _OTHER, "stop_sha256": "0" * 64})):
        said = _refused(done)
        assert f"{path}: a story-start entry holds text no log line can hold" in said and said.endswith(_AGAIN), said


# ---------------------------------------------------------------------------
# What the listing prints, and its controls
# ---------------------------------------------------------------------------

_COUNT_LINE, _LIMIT_LINE = '            "count": stop.count,\n', '            "limit": stop.limit,\n'


@pytest.mark.parametrize("case", ["the-shipped-code", "seeded-the-two-turned-round"])
def test_a_count_past_its_limit(case, launch_repository, tmp_path):
    more = {}
    if case.startswith("seeded"):
        turned = _COUNT_LINE.replace("stop.count", "stop.limit") + _LIMIT_LINE.replace("stop.limit", "stop.count")
        more = {"scripts": _seeded_copy(tmp_path, _WRITER, _COUNT_LINE + _LIMIT_LINE, turned)}
    pinned = _Limited(launch_repository, tmp_path, 3, **more)
    pinned.made(pinned.start(_STORY, "--fix-round", "review"), pinned.start(_STORY, "--fix-round", "review"))
    pinned.next_segment(1)
    stop = pinned.at_the_limit()
    assert (stop["count"], stop["limit"]) == (3, 1)
    assert (pinned.listed() == [stop]) is not case.startswith("seeded")


@pytest.mark.parametrize("case", ["the-shipped-code", "seeded-no-agent-told-apart"])
def test_the_listing_takes_no_agents_call(case, launch_repository, tmp_path):
    more = {}
    if case.startswith("seeded"):
        more = {"scripts": _seeded_copy(tmp_path, "hooks/guard_pretooluse.py", '    if hook_input.get("agent_id") is not None:\n', "    if False:\n")}
    pinned = _Limited(launch_repository, tmp_path, **more)
    guarded, _, _command = pinned.writer("--pending-limit-stops", agent_id="sample-agent", agent_type="general-purpose").rpartition(" && ")
    said = pinned.session(guarded).done.stdout
    denied = bool(said) and json.loads(said)["hookSpecificOutput"].get("permissionDecision") == "deny"
    assert denied is not case.startswith("seeded"), said


@pytest.mark.parametrize("left_out", ["--kind", "--answer-file"])
@pytest.mark.parametrize("case", ["the-shipped-code", "seeded-none-required"])
def test_the_options_of_a_write_stay_required(case, left_out, launch_repository, tmp_path):
    more = {}
    if case.startswith("seeded"):
        more = {"scripts": _seeded_copy(tmp_path, _WRITER, "    if missing and not args.pending_limit_stops:\n", "    if False:\n")}
    pinned = _Limited(launch_repository, tmp_path, **more)
    given = {"--kind": _GRANT, "--answer-file": str(tmp_path / "sample-answer.txt")}
    done = pinned.session(pinned.writer(*(word for option, value in given.items() if option != left_out for word in (option, value)))).done
    told = done.returncode == 2 and f"the following arguments are required: {left_out}\n" in done.stderr
    assert told is not case.startswith("seeded"), done.stderr


_NOT_KNOWN = (
    "Where the call is refused or exits non-zero, show the operator the line it printed and say that the pending limit stops are not known: "
    "that is never an empty list."
)


@pytest.mark.parametrize("case", ["the-shipped-text", "seeded-a-refusal-read-as-none"])
def test_a_refused_listing_is_no_empty_one(case):
    text = " ".join((_TESTS.parents[2] / "ucg-resolve" / "SKILL.md").read_text(encoding="utf-8").split())
    if case.startswith("seeded"):
        text = text.replace("say that the pending limit stops are not known: that is never an empty list", "go on with none pending")
    assert (text.count(_NOT_KNOWN) == 1) is not case.startswith("seeded")


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
