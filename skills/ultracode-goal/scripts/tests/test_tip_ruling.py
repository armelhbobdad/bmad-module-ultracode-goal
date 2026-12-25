#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the tip ruling: the step of `resolve_write.py` by which the operator accepts where a branch stands after a
move nothing explains, and what the story starts after it make of its record.

- `test_ruling_clears_red_keeps_incident`: the record and the step-log entry, the
  next start with no RED, and the incident still counted.
  `test_unmatched_ruling_ignored`: the same record with no step-log entry that
  names it. `test_ruling_accepts_named_tips_only`: what moves after it, and what it
  does not name.
- `test_an_answer_it_does_not_take`: each refusal of an answer, with the open
  incidents and the lines the step takes, and `test_the_lines_a_refusal_prints_are_taken`.
  `test_what_the_step_takes_after_a_start_that_did_not_judge`: which commit that
  is. `test_each_form_of_an_answer_it_takes`: the white space and the lines it
  reads past.
- `test_nothing_to_accept` and `test_records_that_do_not_read`: a state of the
  repository that keeps the ruling from being recorded. `test_a_later_segment`: a
  segment does not end under an open incident, and the incidents and the rulings of
  one segment are its own.
- `test_a_record_a_stopped_call_left`, `test_a_step_log_cut_off_at_its_end` and
  `test_the_entry_a_ruling_stands_after`: the record, and where it stands.
- `test_what_a_reader_takes`: a record of another shape, segment or place, each
  named by a step-log entry.
- `test_no_close_drops_the_red`: neither the step that closes a RED, nor a close
  written by hand.
- `test_ruling_writes_record_anew`: a tip record that is lost, each way it can be,
  with every branch moved meanwhile; the ruling, and the starts after it.
  `test_the_branches_a_ruling_takes_are_named_on_record`: their prefix and names.
  `test_lost_starts_count_nothing`: what the counts read then, and who says so.
  `test_an_answer_that_does_not_name_every_ref` and
  `test_a_branch_that_moves_between_the_list_and_the_answer`: the answers it
  refuses. `test_a_ruling_that_stopped_part_way`: the call made again.
  `test_a_record_written_anew_that_no_entry_names`,
  `test_whether_a_record_written_anew_counts_cannot_be_told`,
  `test_a_record_read_where_a_ruling_moved_it` and
  `test_a_newer_line_before_a_damaged_one`: what counts as lost.
  `test_the_name_a_lost_record_is_kept_under`,
  `test_the_order_of_what_rulings_moved_aside` and
  `test_something_that_comes_to_stand_there_as_the_ruling_writes`: what is moved
  aside. `test_a_ruling_waits_for_an_append`: the lock and the mode of the new
  record. `test_what_keeps_a_lost_record_from_being_written_anew` and
  `test_a_lost_record_of_a_launch_that_did_not_complete`: where there is no ruling.
- `test_the_skill_says_what_the_step_does` and
  `test_the_skill_says_what_the_step_does_for_a_lost_record`: the step's text in
  `/ucg-resolve`, whose forms are given to the step and whose sentences on a ruling
  are made to happen.

Each story start and each ruling is a call of a stand-in session through the
guard the launch armed, and each move is made with git, by the helpers of
`test_tip_detector.py`. Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from launched_run import _EPIC, _FIRST, _SCRIPTS, _SECOND, _THIRD, _append, _changed_files, _records, _stand_in, _time_in
from test_resolve_write import _by_hand, _declaration, _launches, _write
from test_tip_detector import (
    _APPEARED,
    _BY_THE_LAUNCH_DUE,
    _CHECK,
    _EPIC_BRANCH,
    _EPIC_GONE,
    _EPIC_REF,
    _GONE,
    _KIND,
    _LOST,
    _LOST_CHECK,
    _LOST_KIND,
    _MAIN,
    _MERGED,
    _NO_REMOTE,
    _NOT_WHOLE,
    _REWRITTEN,
    _ROWS,
    _THERE_EPIC,
    _THERE_MAIN,
    _check,
    _checked,
    _damaged,
    _failing_git,
    _git_again,
    _host_lacks,
    _incident,
    _is_lost,
    _is_red,
    _kernel,
    _left_as_it_is,
    _line,
    _lost_reason,
    _made,
    _module,
    _Moved,
    _no_script_waits_at_a_pipe,  # noqa: F401  (the fixture of that file, for each case here too)
    _pipe,
    _quiet,
    _reason_untold,
    _record_check,
    _record_read,
    _ruling,
    _seeded,
    _tips_now,
    _without_notes,
)

_RULING = "tip-ruling"
_REFUSED = "UltraCode-Goal: resolve_write.py recorded no decision: "
_ONCE_ONLY = "Do not make the same call again"


def _ruled(pinned: _Moved, answer: str, **changed):
    """One call that records `answer`, in a session of its own; the finished process."""
    return pinned.session(_write(pinned, answer, kind=_RULING, **changed)).done


def _accepted(pinned: _Moved, *accepted: tuple[str, str | None]) -> dict:
    """The operator's ruling on each ref at the commit beside it, which must be recorded; its record."""
    done = _ruled(pinned, _ruling(*accepted))
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)[_RULING]


def _lines(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def _incidents_of(pinned: _Moved) -> list[dict]:
    return _module().tip_incidents(pinned.entries())


def _rewritten(pinned: _Moved) -> dict:
    """`main` rewritten after the latest entry, and a start that finds it; its incident."""
    incident = _incident(_MAIN, *pinned.rewrite(), pinned.sha256(), _REWRITTEN)
    _is_red(pinned.story_start(), pinned, incident)
    return incident


# ---------------------------------------------------------------------------
# What a ruling does
# ---------------------------------------------------------------------------


def _branch_gone(pinned: _Moved) -> list[dict]:
    given, old = pinned.sha256(), pinned.at(_MAIN)
    pinned.git("branch", "-D", "main")
    return [_incident(_MAIN, old, None, given, _GONE)]


def _branch_moved_twice(pinned: _Moved) -> list[dict]:
    first = _rewritten(pinned)
    return [first, _incident(_MAIN, *pinned.forward(), pinned.sha256(), _host_lacks(first["from"]))]


def _branch_gone_twice(pinned: _Moved) -> list[dict]:
    """Gone, there again at another commit, and gone again, with a start between that could not compare two commits of another
    branch: three moves, of which the last begins where that start found the branch, and the latest start finds none."""
    given = pinned.sha256()
    [gone] = _branch_gone(pinned)
    _is_red(pinned.story_start(), pinned, gone)
    pinned.git("branch", "main", pinned.commit_on(words="Sample history written again"))
    there = _incident(_MAIN, gone["from"], pinned.at(_MAIN), given, _REWRITTEN)
    pinned.commit()
    _failing_git(pinned, "rev-list", 128)
    seen = pinned.story_start()
    assert (seen.failing, _checked(seen)["found"], len(_checked(seen)["unread"])) == ([_CHECK], [gone, there], 1)
    _git_again(pinned)
    return [gone, there, *_branch_gone(pinned)]


# Each move the operator accepts, beside those of the seeded file.
_ACCEPTED = {
    "a-branch-that-is-gone": _branch_gone,
    "a-branch-that-is-gone-twice": _branch_gone_twice,
    "a-branch-that-moved-twice": _branch_moved_twice,
}


@pytest.mark.parametrize("case", [*_ROWS, *_ACCEPTED])
def test_ruling_clears_red_keeps_incident(case, launch_repository, tmp_path):
    pinned = _seeded(case, launch_repository, tmp_path) if case in _ROWS else _Moved(launch_repository, tmp_path, remote="origin")
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    incidents = _made(pinned, case) if case in _ROWS else _ACCEPTED[case](pinned)
    _is_red(pinned.story_start(story=_SECOND), pinned, *incidents)
    tips = {incident["ref"]: pinned.at(incident["ref"]) for incident in incidents}
    answer = _ruling(*tips.items())
    call, held = _write(pinned, answer, kind=_RULING), pinned.files()
    after, before = pinned.sha256(), datetime.now(timezone.utc)
    done = pinned.launched(call).done
    # The record, the entry that names it, and what the call prints.
    [record], [entry] = _lines(pinned.rulings_file), _lines(pinned.step_log)
    assert record == {
        "schema": 1,
        "entry": _RULING,
        "segment": pinned.segment,
        "after_sha256": after,
        "incidents": incidents,
        "tips": tips,
        "written_at": _time_in(record, before),
    }
    assert entry == {
        "schema": 1,
        "entry": _RULING,
        "segment": pinned.segment,
        "tips": tips,
        "written_at": _time_in(entry, before),
        "session_id": _stand_in().SESSION_ID,
        "records": [{"record": "tip/rulings.jsonl", "sha256": pinned.sha256(path=pinned.rulings_file)}],
        "answer": answer,
    }
    assert json.loads(done.stdout) == {"entry": entry, "step_log": str(pinned.step_log), _RULING: record} and done.stderr == ""
    written = [pinned.step_log, Path(f"{pinned.step_log}.lock"), pinned.step_log.parent, pinned.rulings_file, Path(f"{pinned.rulings_file}.lock")]
    assert _changed_files(held, pinned.files(), pinned) == sorted(map(str, written))
    # The next starts have no RED, and the incidents stay counted.
    for story in (_SECOND, _THIRD):
        _quiet(pinned.story_start(story=story), pinned)
        assert _incidents_of(pinned) == incidents


@pytest.mark.parametrize("case", ["the-entry-gone", "another-sha256-in-the-entry", "another-log-in-the-entry"])
def test_unmatched_ruling_ignored(case, launch_repository, tmp_path):
    """The step-log entry alone is changed: the ruling's record stands as the step wrote it."""
    pinned = _Moved(launch_repository, tmp_path)
    incident = _rewritten(pinned)
    _accepted(pinned, (_MAIN, incident["to"]))
    record, named = pinned.rulings_file.read_bytes(), pinned.step_log.read_bytes()
    entry = json.loads(named)
    if case == "the-entry-gone":
        pinned.step_log.write_bytes(b"")
    else:
        changed = {"sha256": "0" * 64} if case == "another-sha256-in-the-entry" else {"record": "queue/items.jsonl"}
        entry["records"] = [{**entry["records"][0], **changed}]
        pinned.step_log.write_text(_line(entry), encoding="utf-8")
    for story in (_FIRST, _SECOND):
        _is_red(pinned.story_start(story=story), pinned, incident)
    # With the entry as the step wrote it, the same record counts.
    pinned.step_log.write_bytes(named)
    assert pinned.rulings_file.read_bytes() == record
    _quiet(pinned.story_start(), pinned)


def _a_later_move(pinned: _Moved) -> list[dict]:
    first = _rewritten(pinned)
    _accepted(pinned, (_MAIN, first["to"]))
    _quiet(pinned.story_start(), pinned)
    return [_incident(_MAIN, *pinned.rewrite(), pinned.sha256(), _REWRITTEN)]


def _a_move_before_the_next_start(pinned: _Moved) -> list[dict]:
    first = _rewritten(pinned)
    _accepted(pinned, (_MAIN, first["to"]))
    # From the commit the ruling accepted, which its record gave.
    return [_incident(_MAIN, *pinned.rewrite(), pinned.sha256(path=pinned.rulings_file), _REWRITTEN)]


def _back_and_there_again(pinned: _Moved) -> list[dict]:
    """The same two commits, moved between again after the ruling: a move each time."""
    first = _rewritten(pinned)
    _accepted(pinned, (_MAIN, first["to"]))
    pinned.git("branch", "-f", "main", first["from"])
    back = _incident(_MAIN, first["to"], first["from"], pinned.sha256(path=pinned.rulings_file), _REWRITTEN)
    _is_red(pinned.story_start(), pinned, back)
    given = pinned.sha256()
    pinned.git("branch", "-f", "main", first["to"])
    again = {**first, "from_sha256": given}
    _is_red(pinned.story_start(), pinned, back, again)
    assert _incidents_of(pinned) == [first, back, again]
    return [back, again]


def _one_branch_of_two(pinned: _Moved) -> list[dict]:
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    main = _incident(_MAIN, *pinned.rewrite(), given, _REWRITTEN)
    merge = pinned.merge()
    epic = _incident(_EPIC_REF, old, merge, given, _MERGED.format(merge))
    _is_red(pinned.story_start(), pinned, epic, main)
    record = _accepted(pinned, (_MAIN, main["to"]))
    assert (record["incidents"], record["tips"]) == ([main], {_MAIN: main["to"]})
    return [epic]


def _the_local_branch_alone(pinned: _Moved) -> list[dict]:
    given, old = pinned.sha256(), pinned.at(_MAIN)
    pinned.git("branch", "-f", "main", pinned.commit_on(old))
    pinned.git("push", "-q", "origin", "main")
    pinned.put_back_there(old)
    both = [_incident(ref, old, pinned.at(ref), given, _host_lacks(old)) for ref in (_MAIN, _THERE_MAIN)]
    _is_red(pinned.story_start(), pinned, *both)
    _accepted(pinned, (_MAIN, both[0]["to"]))
    return both[1:]


def _there_again_after_it_was_accepted_as_gone(pinned: _Moved) -> list[dict]:
    [gone] = _branch_gone(pinned)
    _is_red(pinned.story_start(), pinned, gone)
    _accepted(pinned, (_MAIN, None))
    _quiet(pinned.story_start(), pinned)
    pinned.git("branch", "main", gone["from"])
    return [_incident(_MAIN, None, gone["from"], pinned.sha256(path=pinned.rulings_file), _APPEARED)]


def _an_epic_branch_there_again(pinned: _Moved) -> list[dict]:
    """An Epic branch the record gave a commit for is not seen for the first time once its absence was accepted."""
    pinned.git("checkout", "-q", "-b", "ultracode/epic-62")
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    pinned.git("branch", "-D", _EPIC_BRANCH)
    gone = _incident(_EPIC_REF, old, None, given, _EPIC_GONE)
    _is_red(pinned.story_start(), pinned, gone, more=("ultracode/epic-62",), moved=(_EPIC_REF,))
    _accepted(pinned, (_EPIC_REF, None))
    _quiet(pinned.story_start(), pinned, "ultracode/epic-62")
    pinned.git("checkout", "-q", "-b", _EPIC_BRANCH, old)
    return [_incident(_EPIC_REF, None, old, pinned.sha256(path=pinned.rulings_file), _APPEARED)]


_NOT_ACCEPTED = {
    "a-later-move-of-the-same-branch": _a_later_move,
    "a-move-between-the-answer-and-the-next-start": _a_move_before_the_next_start,
    "back-and-there-again": _back_and_there_again,
    "one-branch-of-two": _one_branch_of_two,
    "a-local-branch-and-not-its-remote-tracking-ref": _the_local_branch_alone,
    "there-again-after-it-was-accepted-as-gone": _there_again_after_it_was_accepted_as_gone,
    "an-epic-branch-there-again": _an_epic_branch_there_again,
}
# The Epic branch a start of the case had checked out, which every later start reads too.
_ALSO_READ = {"an-epic-branch-there-again": ("ultracode/epic-62",)}


@pytest.mark.parametrize("case", list(_NOT_ACCEPTED))
def test_ruling_accepts_named_tips_only(case, launch_repository, tmp_path):
    pinned = _Moved(launch_repository, tmp_path, remote="origin")
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    left, more = _NOT_ACCEPTED[case](pinned), _ALSO_READ.get(case, ())
    # At this start, and at the one after it: the ruling stands where it was given, and not at the end of the record.
    for story in (_SECOND, _THIRD):
        _is_red(pinned.story_start(story=story), pinned, *left, more=more)
    # A ruling on what is left clears it in its turn.
    _accepted(pinned, *{incident["ref"]: pinned.at(incident["ref"]) for incident in left}.items())
    _quiet(pinned.story_start(), pinned, *more)


# ---------------------------------------------------------------------------
# The answer
# ---------------------------------------------------------------------------

_FORM = (
    "the tip ruling takes an answer whose first lines are `accept: <ref> <commit>`, one for each ref the operator accepts, "
    "the ref by its full name and the commit in full, or `none` for a ref that is gone, and whose lines after them are the "
    "operator's own words, which are not blank. The open incidents of the segment {segment}:"
)
_START_FIRST = (
    "it accepts {ref} at {given}, and the latest story start that judged it found it at {found}: a commit no start recorded "
    "has no incident on record, so make the story start again first, which records where the branch stands"
)


def _refusal(pinned: _Moved, incidents: list[dict], takes: list[tuple[str, str | None]], said: str) -> str:
    """The whole of what the step prints on an answer it does not take."""
    told = [f"- {held['ref']} moved from {held['from'] or 'none'} to {held['to'] or 'none'}: {held['why']}" for held in incidents]
    lines = [f"accept: {ref} {commit or 'none'}" for ref, commit in takes]
    parts = [_FORM.format(segment=pinned.segment), *told, "The line it takes for each of those refs:", *lines, f"What this answer lacks: {said}."]
    return _REFUSED + "\n".join(parts) + "\n"


# Each answer the step does not take, from the two refs with an open incident, the first gone, and the commit the second
# stands at; and what the refusal says of it.
_WORDS = "Sample words of the operator.\n"
_NOT_TAKEN = {
    "words-alone": (lambda gone, moved, at: _WORDS, "no `accept:` line opens it"),
    "a-blank-line-first": (lambda gone, moved, at: f"\naccept: {moved} {at}\n{_WORDS}", "no `accept:` line opens it"),
    "a-line-of-another-key": (lambda gone, moved, at: f"stands: {moved} {at}\n{_WORDS}", "no `accept:` line opens it"),
    "no-words": (lambda gone, moved, at: f"accept: {moved} {at}\n", "it holds no words of the operator after its `accept:` lines"),
    "blank-words": (lambda gone, moved, at: f"accept: {moved} {at}\n \t\n\n", "it holds no words of the operator after its `accept:` lines"),
    "no-commit": (lambda gone, moved, at: f"accept: {moved}\n{_WORDS}", "its line 1 is no `accept: <ref> <commit>`"),
    "a-word-too-many": (
        lambda gone, moved, at: f"accept: {gone} none\naccept: {moved} {at} {at}\n{_WORDS}",
        "its line 2 is no `accept: <ref> <commit>`",
    ),
    "a-branch-by-its-plain-name": (
        lambda gone, moved, at: f"accept: {moved.removeprefix('refs/heads/')} {at}\n{_WORDS}",
        "it names {plain}, which has no open incident",
    ),
    "a-ref-with-no-open-incident": (
        lambda gone, moved, at: f"accept: refs/heads/master {at}\n{_WORDS}",
        "it names refs/heads/master, which has no open incident",
    ),
    "a-ref-named-twice": (lambda gone, moved, at: f"accept: {moved} {at}\naccept: {moved} {at}\n{_WORDS}", "it names {moved} twice"),
    "a-commit-cut-short": (
        lambda gone, moved, at: f"accept: {moved} {at[:12]}\n{_WORDS}",
        _START_FIRST.format(ref="{moved}", given="{short}", found="{at}"),
    ),
    "a-commit-no-start-recorded": (None, _START_FIRST.format(ref="{moved}", given="{now}", found="{at}")),
    "a-commit-for-a-ref-that-is-gone": (
        lambda gone, moved, at: f"accept: {gone} {at}\n{_WORDS}",
        _START_FIRST.format(ref="{gone}", given="{at}", found="none"),
    ),
    "none-for-a-ref-that-is-there": (
        lambda gone, moved, at: f"accept: {moved} none\n{_WORDS}",
        _START_FIRST.format(ref="{moved}", given="none", found="{at}"),
    ),
    "one-line-of-two-not-taken": (
        lambda gone, moved, at: f"accept: {gone} none\naccept: {moved} none\n{_WORDS}",
        _START_FIRST.format(ref="{moved}", given="none", found="{at}"),
    ),
}


@pytest.mark.parametrize("case", list(_NOT_TAKEN))
def test_an_answer_it_does_not_take(case, launch_repository, tmp_path):
    pinned = _Moved(launch_repository, tmp_path)
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    [gone] = _branch_gone(pinned)
    merge = pinned.merge()
    epic = _incident(_EPIC_REF, old, merge, given, _MERGED.format(merge))
    _is_red(pinned.story_start(), pinned, epic, gone)
    answer, said = _NOT_TAKEN[case]
    now = pinned.commit() if case == "a-commit-no-start-recorded" else merge
    answer = answer(_MAIN, _EPIC_REF, merge) if answer is not None else _ruling((_EPIC_REF, now))
    call, held = _write(pinned, answer, kind=_RULING), pinned.files()
    done = pinned.session(call).done
    said = said.format(gone=_MAIN, moved=_EPIC_REF, plain=_EPIC_BRANCH, at=merge, now=now, short=merge[:12])
    assert (done.returncode, done.stdout) == (2, "")
    assert done.stderr == _refusal(pinned, [epic, gone], [(_EPIC_REF, merge), (_MAIN, None)], said)
    # Nothing is recorded, and the next start is RED as before.
    assert _changed_files(held, pinned.files(), pinned) == []
    if case != "a-commit-no-start-recorded":
        _is_red(pinned.story_start(), pinned, epic, gone)
        return
    # The start the refusal asks for records where the branch stands: a plain commit, so the incident is the same one.
    _is_red(pinned.story_start(), pinned, epic, gone)
    _accepted(pinned, (_EPIC_REF, now), (_MAIN, None))
    _quiet(pinned.story_start(), pinned)


def test_the_lines_a_refusal_prints_are_taken(launch_repository, tmp_path):
    """The operator's way to the form: a first answer of no form, then the lines the refusal prints, with their words."""
    pinned = _Moved(launch_repository, tmp_path)
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    [gone] = _branch_gone(pinned)
    pinned.git("commit", "-q", "--amend", "--allow-empty", "-m", "Sample work, written again")
    assert pinned.story_start().failing == [_CHECK]
    refused = _ruled(pinned, _WORDS)
    assert refused.returncode == 2
    lines = [line for line in refused.stderr.splitlines() if line.startswith("accept: ")]
    assert lines == [f"accept: {_EPIC_REF} {pinned.at(_EPIC_REF)}", f"accept: {_MAIN} none"] and gone["to"] is None
    done = _ruled(pinned, "\n".join([*lines, _WORDS]))
    assert done.returncode == 0, done.stderr
    _quiet(pinned.story_start(), pinned)


@pytest.mark.parametrize(
    "answer",
    ["accept:{ref} {at}\n{words}", "accept: \t{ref} \t {at} \t\r\n{words}", "accept: {ref} {at}\n{words}accept: refs/heads/master none\n"],
    ids=["no-space-after-the-key", "spaces-tabs-and-a-carriage-return", "a-line-of-that-form-among-the-words"],
)
def test_each_form_of_an_answer_it_takes(answer, launch_repository, tmp_path):
    pinned = _Moved(launch_repository, tmp_path)
    incident = _rewritten(pinned)
    given = answer.format(ref=_MAIN, at=incident["to"], words=_WORDS)
    done = pinned.launched(_write(pinned, given, kind=_RULING)).done
    printed = json.loads(done.stdout)
    assert (printed["entry"]["answer"], printed[_RULING]["tips"]) == (given, {_MAIN: incident["to"]})
    _quiet(pinned.story_start(), pinned)


@pytest.mark.parametrize(
    "case", ["the-refs-not-listed", "the-rulings-not-read", "another-branch-not-compared", "the-refs-not-listed-after-a-plain-commit"]
)
def test_what_the_step_takes_after_a_start_that_did_not_judge(case, launch_repository, tmp_path):
    """The commit the latest start that judged the ref found there: a later one that could not judge it recorded no incident
    of a move since."""
    pinned = _Moved(launch_repository, tmp_path)
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    if case == "another-branch-not-compared":
        [gone] = _branch_gone(pinned)
        new = pinned.commit()
        _failing_git(pinned, "merge-base", 127)
        assert pinned.story_start().failing == [_CHECK]
        _git_again(pinned)
        # That start judged this ref and not the other: it is taken where that start found it.
        assert _incidents_of(pinned) == [gone]
        done = _ruled(pinned, _ruling((_EPIC_REF, new)))
        assert done.returncode == 2 and done.stderr == _refusal(pinned, [gone], [(_MAIN, None)], f"it names {_EPIC_REF}, which has no open incident")
        _accepted(pinned, (_MAIN, None))
        _quiet(pinned.story_start(), pinned)
        return
    if case == "the-refs-not-listed-after-a-plain-commit":
        given, old = pinned.sha256(), pinned.at(_EPIC_REF)
        pinned.git("commit", "-q", "--amend", "--allow-empty", "-m", "Sample work, written again")
        epic = _incident(_EPIC_REF, old, pinned.at(_EPIC_REF), given, _REWRITTEN)
        _is_red(pinned.story_start(), pinned, epic)
        new = pinned.commit()
        _is_red(pinned.story_start(), pinned, epic)
        _failing_git(pinned, "for-each-ref", 128)
        assert pinned.story_start().failing == [_CHECK]
        _git_again(pinned)
        # Where the last start that judged it found it, and not where its incident says it moved to.
        _accepted(pinned, (_EPIC_REF, new))
        _quiet(pinned.story_start(), pinned)
        return
    incident = _rewritten(pinned)
    given = pinned.sha256()
    later = _incident(_MAIN, *pinned.rewrite(), given, _REWRITTEN)
    if case == "the-refs-not-listed":
        _failing_git(pinned, "for-each-ref", 128)
    else:
        _no_log(pinned.rulings_file)
    assert pinned.story_start().failing == [_CHECK]
    _git_again(pinned) if case == "the-refs-not-listed" else pinned.rulings_file.unlink()
    done = _ruled(pinned, _ruling((_MAIN, later["to"])))
    said = _START_FIRST.format(ref=_MAIN, given=later["to"], found=incident["to"])
    assert done.returncode == 2 and done.stderr == _refusal(pinned, [incident], [(_MAIN, incident["to"])], said)
    _is_red(pinned.story_start(), pinned, incident, later)
    _accepted(pinned, (_MAIN, later["to"]))
    _quiet(pinned.story_start(), pinned)


# ---------------------------------------------------------------------------
# The state of the repository
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("case", ["no-start-yet", "a-move-no-start-recorded", "a-ruling-given-twice", "an-answer-of-no-form"])
def test_nothing_to_accept(case, launch_repository, tmp_path):
    """Exit 1 whatever the answer says, with no list, since there is none, and no way back to the same call."""
    pinned = _Moved(launch_repository, tmp_path)
    answer = _ruling((_MAIN, pinned.at(_MAIN)))
    if case == "a-move-no-start-recorded":
        _quiet(pinned.story_start(), pinned)
        answer = _ruling((_MAIN, pinned.rewrite()[1]))
    elif case == "a-ruling-given-twice":
        incident = _rewritten(pinned)
        answer = _ruling((_MAIN, incident["to"]))
        assert _ruled(pinned, answer).returncode == 0
    elif case == "an-answer-of-no-form":
        answer = _WORDS
    call, held = _write(pinned, answer, kind=_RULING), pinned.files()
    done = pinned.session(call).done
    assert (done.returncode, done.stdout) == (1, "")
    assert done.stderr == (
        f"{_REFUSED}the tip record of the segment {pinned.segment} holds no open incident, so there is nothing to accept. A "
        f"branch that moved since the latest story start is told by the next one, which records it. {_ONCE_ONLY}.\n"
    )
    assert _changed_files(held, pinned.files(), pinned) == []


def _ends_the_segment(pinned: _Moved) -> str:
    """One call of the step that ends the segment, its answer file made first."""
    return _write(pinned, "End the segment here.\n", kind="boundary-declaration")


def _declared(pinned: _Moved) -> dict:
    """What a declaration printed, which must be recorded."""
    done = pinned.session(_ends_the_segment(pinned)).done
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _declaration_refused(pinned: _Moved, *said: str) -> None:
    """The check that the step refuses a declaration for `said`, names no other cause and changes no file."""
    call, held = _ends_the_segment(pinned), pinned.files()
    done = pinned.session(call).done
    assert (done.returncode, done.stdout) == (1, ""), (done.stdout, done.stderr)
    assert done.stderr == f"{_REFUSED}{'; '.join(said)}. Once that is cleared, make the same call again.\n"
    assert _changed_files(held, pinned.files(), pinned) == []


def _open_incidents(pinned: _Moved, *incidents: dict) -> str:
    """What the refusal of a declaration says of the open `incidents`."""
    told = "; ".join(f"{held['ref']} moved from {held['from'] or 'none'} to {held['to'] or 'none'}: {held['why']}" for held in incidents)
    return (
        f"a declaration drops no integrity incident of a branch, and the segment {pinned.segment} holds {len(incidents)} open: {told}. The "
        "way out: a tip ruling in `/ucg-resolve`, by which the operator accepts the commit the latest story start found there"
    )


@pytest.mark.parametrize("how", ["one-incident", "two-of-which-one-is-accepted-first"])
def test_a_later_segment(how, launch_repository, tmp_path):
    """No declaration ends the segment while an incident is open, so the next one starts with none. Its launch records where
    each branch stands: what moves after it is its own, and the ruling of the segment before accepts none of that."""
    pinned = _Moved(launch_repository, tmp_path)
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    left = [_incident(_MAIN, *pinned.rewrite(), given, _REWRITTEN)]
    if how != "one-incident":
        merge = pinned.merge()
        left.insert(0, _incident(_EPIC_REF, old, merge, given, _MERGED.format(merge)))
    _is_red(pinned.story_start(), pinned, *left)
    for number, incident in enumerate(left):
        _declaration_refused(pinned, _open_incidents(pinned, *left[number:]))
        _accepted(pinned, (incident["ref"], incident["to"]))
    # The ruling is the way out as it stands, with no story start after it.
    assert _declared(pinned)["entry"]["segment"] == pinned.segment
    earlier, record, held = pinned.segment, pinned.tip_file, pinned.tip_file.read_bytes()
    pinned.segment = _launches(pinned)["segment"]
    assert pinned.segment != earlier and pinned.tip_file != record
    done = _ruled(pinned, _ruling((_MAIN, left[-1]["to"])))
    assert done.returncode == 1 and f"the tip record of the segment {pinned.segment} holds no open incident" in done.stderr, done.stderr
    _quiet(pinned.story_start(), pinned)
    incident = _rewritten(pinned)
    assert _incidents_of(pinned) == [incident] and incident["from"] == left[-1]["to"]
    assert _accepted(pinned, (_MAIN, incident["to"]))["segment"] == pinned.segment
    _quiet(pinned.story_start(), pinned)
    assert record.read_bytes() == held


def _no_log(path: Path) -> None:
    path.parent.mkdir(exist_ok=True)
    held = path.read_text(encoding="utf-8") if path.exists() else '{"schema": 1, "entry": "sample"}\n'
    path.write_text("no entry\n" + held, encoding="utf-8")


def _is_a_pipe(path: Path) -> None:
    path.parent.mkdir(exist_ok=True)
    path.unlink(missing_ok=True)
    _pipe(path)


def _newer(path: Path) -> None:
    path.parent.mkdir(exist_ok=True)
    held = path.read_text(encoding="utf-8") if path.exists() else ""
    path.write_text(held + '{"schema": 2, "entry": "sample"}\n', encoding="utf-8")


@pytest.mark.parametrize("how", [_no_log, _is_a_pipe, _newer], ids=["a-line-that-does-not-read", "a-pipe", "a-line-of-a-newer-release"])
@pytest.mark.parametrize("name", ["tip_file", "rulings_file", "step_log"])
def test_records_that_do_not_read(name, how, launch_repository, tmp_path):
    """A tip record that does not read is lost: the step asks a line for every branch then, and the record put back is judged
    as before."""
    pinned = _Moved(launch_repository, tmp_path)
    incident = _rewritten(pinned)
    path = getattr(pinned, name)
    held = path.read_bytes() if path.exists() else None
    how(path)
    call = _write(pinned, _ruling((_MAIN, incident["to"])), kind=_RULING)
    done = pinned.session(call).done
    if name == "tip_file" and how is not _newer:
        why = _NOT_WHOLE.format(1) if how is _no_log else "it is no regular file"
        said = _not_all(pinned, why, _takes(pinned), f"it holds no line for {_EPIC_REF}, {_MASTER}")
        assert (done.returncode, done.stdout, done.stderr) == (2, "", said)
    else:
        assert (done.returncode, done.stdout) == (1, "")
        assert done.stderr.startswith(_REFUSED) and str(path) in done.stderr, done.stderr
        assert done.stderr.endswith(". Once that is cleared, make the same call again.\n"), done.stderr
    path.unlink()
    if held is not None:
        path.write_bytes(held)
    # Which is what the way out says.
    assert _lines(pinned.rulings_file) == []
    pinned.launched(call)
    _quiet(pinned.story_start(), pinned)


def test_a_log_of_rulings_this_account_cannot_read(launch_repository, tmp_path):
    """The step writes to that log, so its way out names writing too; a start only reads it."""
    if os.geteuid() == 0:
        pytest.skip("the superuser reads it all the same")
    pinned = _Moved(launch_repository, tmp_path)
    incident = _rewritten(pinned)
    pinned.rulings_file.write_text("", encoding="utf-8")
    pinned.rulings_file.chmod(0)
    fault = f"{pinned.rulings_file}: it cannot be read (Permission denied); "
    done = _ruled(pinned, _ruling((_MAIN, incident["to"])))
    assert (done.returncode, done.stdout) == (1, "")
    assert f"{fault}make it readable and writable for this account again. Once that is cleared" in done.stderr, done.stderr
    [line] = _checked(pinned.story_start())["unread"]
    assert line == f"{fault}make the file readable by this account"
    pinned.rulings_file.chmod(0o600)
    _accepted(pinned, (_MAIN, incident["to"]))
    _quiet(pinned.story_start(), pinned)


# What the step-log entry of a ruling says beside the record it names, and what a hand has put there in the place of it.
_SAYS_ANOTHER = {
    "another-segment": lambda entry: entry.update(segment="seg-20260102T030405Z"),
    "another-commit": lambda entry: entry["tips"].update({_MAIN: "1" * 40}),
    "one-ref-less": lambda entry: entry["tips"].pop(_MAIN),
    "one-ref-more": lambda entry: entry["tips"].update({"refs/heads/sample-side": None}),
    "no-segment": lambda entry: entry.pop("segment"),
    "no-tips": lambda entry: entry.pop("tips"),
}


@pytest.mark.parametrize("anew", [False, True], ids=["a-ruling-on-a-move", "a-record-written-anew"])
@pytest.mark.parametrize("case", list(_SAYS_ANOTHER))
def test_an_entry_that_says_another_thing_than_its_record(case, anew, launch_repository, tmp_path):
    """An entry of another segment, or of other commits, names no ruling, though it holds the sha256 of the line."""
    pinned = _Moved(launch_repository, tmp_path)
    if anew:
        _written_anew(pinned, _damaged(pinned, "gone"))
    else:
        incident = _rewritten(pinned)
        _accepted(pinned, (_MAIN, incident["to"]))
    held = pinned.step_log.read_bytes()
    [entry] = _lines(pinned.step_log)
    _SAYS_ANOTHER[case](entry)
    pinned.step_log.write_text(_line(entry), encoding="utf-8")
    seen = pinned.story_start("--no-start")
    if anew:
        assert (seen.code, _record_check(seen)["unread"]) == (1, _NO_ENTRY_NAMES_IT), seen.out["reasons"]
    else:
        assert (seen.code, _checked(seen)["found"]) == (1, [incident]), seen.out["reasons"]
    pinned.step_log.write_bytes(held)
    assert pinned.story_start("--no-start").code == 0


def test_no_segment_record_that_reads(launch_repository, tmp_path):
    pinned = _Moved(launch_repository, tmp_path)
    call = _write(pinned, _ruling((_MAIN, None)), kind=_RULING)
    record = pinned.state_root / "segments" / pinned.segment / "segment.jsonl"
    record.write_text("no entry\n" + record.read_text(encoding="utf-8"), encoding="utf-8")
    done = pinned.session(call).done
    assert (done.returncode, done.stdout) == (1, "") and "no segment record" in done.stderr, done.stderr


def test_a_record_a_stopped_call_left(launch_repository, tmp_path):
    """The same but for its time, it is named as it stands; once the tip record went on, it is not the same any more."""
    pinned = _Moved(launch_repository, tmp_path)
    incident = _rewritten(pinned)
    answer = _ruling((_MAIN, incident["to"]))
    _accepted(pinned, (_MAIN, incident["to"]))
    # As a call stopped before its entry left it, some time ago.
    [record] = _lines(pinned.rulings_file)
    left = _line({**record, "written_at": "2026-01-02T03:04:05Z"}).encode("utf-8")
    pinned.rulings_file.write_bytes(left)
    pinned.step_log.write_bytes(b"")
    printed = json.loads(pinned.launched(_write(pinned, answer, kind=_RULING)).done.stdout)
    assert pinned.rulings_file.read_bytes() == left and printed[_RULING] == json.loads(left)
    assert printed["entry"]["records"] == [{"record": "tip/rulings.jsonl", "sha256": hashlib.sha256(left).hexdigest()}]
    _quiet(pinned.story_start(), pinned)
    pinned.step_log.write_bytes(b"")
    _is_red(pinned.story_start(), pinned, incident)
    record = _accepted(pinned, (_MAIN, incident["to"]))
    assert pinned.rulings_file.read_bytes() == left + _line(record).encode("utf-8")
    _quiet(pinned.story_start(), pinned)


def test_a_step_log_cut_off_at_its_end(launch_repository, tmp_path):
    """What a call stopped in the middle of its entry leaves is closed before the step reads the log."""
    pinned = _Moved(launch_repository, tmp_path)
    incident = _rewritten(pinned)
    _accepted(pinned, (_MAIN, incident["to"]))
    held = pinned.rulings_file.read_bytes()
    pinned.step_log.write_bytes(pinned.step_log.read_bytes()[:40])
    _accepted(pinned, (_MAIN, incident["to"]))
    assert pinned.rulings_file.read_bytes() == held
    seen = pinned.story_start()
    assert (seen.code, _checked(seen)["found"], pinned.starts()[-1]["reds"]) == (0, [], [])
    # Every reader of that log says what the stopped call left there.
    assert seen.err.startswith(f"note: {pinned.step_log}: "), seen.err


def test_the_entry_a_ruling_stands_after(launch_repository, tmp_path):
    """The last of the tip record, whatever kind it is of, and the commit it takes is a start's all the same."""
    pinned = _Moved(launch_repository, tmp_path)
    incident = _rewritten(pinned)
    _append(pinned.tip_file, {"entry": "closing", "segment": pinned.segment, "run_id": None, "story_outcome": None})
    record = _accepted(pinned, (_MAIN, incident["to"]))
    assert record["after_sha256"] == pinned.sha256() and pinned.entries()[-1]["entry"] == "closing"
    _quiet(pinned.story_start(), pinned)


# ---------------------------------------------------------------------------
# What a reader takes
# ---------------------------------------------------------------------------


def _another(**fields):
    return lambda record: {**record, **fields}


# Each change of a ruling's record, and whether what it leaves is accepted. A step-log entry names each one.
_TAKEN = {
    "as-the-step-writes-it": (_another(), True),
    "with-a-field-more": (_another(sample="sample"), True),
    "of-another-segment": (_another(segment="seg-20260101T000000Z"), False),
    "after-an-entry-the-record-does-not-hold": (_another(after_sha256="0" * 64), False),
    "after-no-text": (_another(after_sha256=["sample"]), False),
    "of-another-kind": (_another(entry="sample-ruling"), False),
    "tips-that-are-no-object": (_another(tips=[_MAIN]), False),
    "a-tip-that-is-no-text": (_another(tips={_MAIN: 5}), False),
    "a-tip-that-is-no-commit": (_another(tips={_MAIN: "sample"}), False),
    "incidents-that-are-no-list": (_another(incidents=None), False),
    "an-incident-that-is-no-object": (lambda record: {**record, "incidents": [*record["incidents"], "sample"]}, False),
    "an-incident-of-ill-typed-fields": (lambda record: {**record, "incidents": [{**record["incidents"][0], "to": ["sample"]}]}, False),
    "no-tip-of-the-ref": (_another(tips={}), False),
    "a-tip-of-another-ref-alone": (_another(tips={"refs/heads/master": None}), False),
    "no-incident-named": (_another(incidents=[]), False),
}


@pytest.mark.parametrize("case", list(_TAKEN))
def test_what_a_reader_takes(case, launch_repository, tmp_path):
    pinned = _Moved(launch_repository, tmp_path)
    incident = _rewritten(pinned)
    record = _accepted(pinned, (_MAIN, incident["to"]))
    change, taken = _TAKEN[case]
    line = _line(change(record))
    pinned.rulings_file.write_text(line, encoding="utf-8")
    [entry] = _lines(pinned.step_log)
    entry["records"][0]["sha256"] = hashlib.sha256(line.encode("utf-8")).hexdigest()
    pinned.step_log.write_text(_line(entry), encoding="utf-8")
    seen = pinned.story_start()
    if taken:
        _quiet(seen, pinned)
    else:
        _is_red(seen, pinned, incident)


def test_no_close_drops_the_red(launch_repository, tmp_path):
    pinned = _Moved(launch_repository, tmp_path)
    given = pinned.sha256()
    incident = _incident(_MAIN, *pinned.forward(), given, _NO_REMOTE)
    _is_red(pinned.story_start(), pinned, incident)
    red = f"{_KIND}:refs/heads/main:0123456789ab"
    done = pinned.session(_write(pinned, f"red: {red}\n{_WORDS}", kind="red-close")).done
    assert done.returncode == 2 and f"the RED {red} is an integrity RED, of a kind no close drops" in done.stderr and "tip ruling" in done.stderr
    entry = {"schema": 1, "entry": "red-close", "red_id": red, "session_id": "sample-session", "written_at": "2026-01-02T03:04:05Z"}
    _by_hand(pinned, json.dumps({**entry, "answer": f"red: {red}\n{_WORDS}", "records": []}) + "\n")
    _records()
    from lib import launch_steps, vocab

    assert vocab.RED_KINDS[_KIND] == {"overridable": False} and launch_steps.red_overridable(red) is False
    _is_red(pinned.story_start(), pinned, incident)
    assert _checked(pinned.story_start("--no-start"))["found"] == [incident]


# ---------------------------------------------------------------------------
# A tip record that is lost
# ---------------------------------------------------------------------------

_LATER = "ultracode/epic-62"
_MASTER, _THERE_MASTER = "refs/heads/master", "refs/remotes/origin/master"
_STARTS_GONE = (
    "the story starts of the lost record count nothing: the count of failed rounds and the count of gated stories read what the "
    "records still hold"
)
_NO_ENTRY_NAMES_IT = "a tip ruling wrote it anew, and no entry of the step log names it, as after a call that was stopped"
_ANEW = (
    "the tip record of the segment {segment}, {path}, is lost: {why}. A tip ruling writes it anew, from the commits the branches "
    "stand at now. It takes an answer whose first lines are `accept: <ref> <commit>`, one for each of the refs below and none of "
    "them left out, the ref by its full name and the commit in full, or `none` for a ref that is not there, and whose lines after "
    "them are the operator's own words, which are not blank. The lines it takes:"
)
_KEPT_AS = r"{}\.jsonl\.lost-\d{{8}}T\d{{6}}Z(-\d+)?"


def _takes(pinned: _Moved, *more: str) -> dict[str, str | None]:
    """The commit each ref is at now that a ruling on a lost record asks a line for, by its full name and in the order of the
    refusal: the Epic branch the segment was launched for, the two branches protected by default and the branches `more`, each
    with the remote's copy after it."""
    places = ["refs/heads/", *(() if pinned.remote is None else (f"refs/remotes/{pinned.remote}/",))]
    return {ref: pinned.at(ref) for name in (_EPIC_BRANCH, "main", "master", *more) for ref in (f"{place}{name}" for place in places)}


def _not_all(pinned: _Moved, why: str, takes: dict[str, str | None], said: str) -> str:
    """The whole of what the step prints on an answer it does not take for a lost record."""
    lines = [f"accept: {ref} {commit or 'none'}" for ref, commit in takes.items()]
    form = _ANEW.format(segment=pinned.segment, path=pinned.tip_file, why=why)
    return _REFUSED + "\n".join([form, *lines, f"What this answer lacks: {said}."]) + "\n"


def _aside(pinned: _Moved) -> list[Path]:
    """Every file, folder, pipe and link a ruling moved out of the way of the segment's tip record, in their order."""
    folder = pinned.tip_file.parent
    return sorted(path for path in folder.iterdir() if re.fullmatch(_KEPT_AS.format(pinned.segment), path.name)) if folder.is_dir() else []


def _written_anew(pinned: _Moved, why: str, *more: str, **changed) -> dict:
    """The operator's way from a lost record: words alone, which are refused with why it is lost and the line for each ref,
    then those lines with the words after them, which must be recorded; what that call printed."""
    refused = _ruled(pinned, _WORDS, **changed)
    said = _not_all(pinned, why, _takes(pinned, *more), "no `accept:` line opens it")
    assert (refused.returncode, refused.stdout, _without_notes(refused.stderr)) == (2, "", said.splitlines())
    done = _ruled(pinned, "\n".join([*(line for line in refused.stderr.splitlines() if line.startswith("accept: ")), _WORDS]), **changed)
    assert (done.returncode, _without_notes(done.stderr)) == (0, []), done.stderr
    return json.loads(done.stdout)


def _is_the_new_record(pinned: _Moved, printed: dict, why: str, kept: str | None, *more: str, before: datetime) -> dict:
    """The check that `printed` is what a ruling on a record lost for the reason `why` prints, that the segment's tip record
    holds what a launch writes of the branches as they stand, `more` among them, and nothing else, and that the latest entry of
    the step log names it and says what was lost; that new entry."""
    takes = _takes(pinned, *more)
    [opened], entry = pinned.entries(), json.loads(pinned.step_log.read_text(encoding="utf-8").splitlines()[-1])
    lost = {"record": str(pinned.tip_file), "why": why, "kept": kept, "story_starts": _STARTS_GONE}
    assert opened == {
        "schema": 1,
        "entry": "segment-open",
        "segment": pinned.segment,
        "opened_at": opened["opened_at"],
        "epic_branch": {"name": _EPIC_BRANCH, "tip": takes[_EPIC_REF]},
        "protected_branches": {name: takes[f"refs/heads/{name}"] for name in ("main", "master")},
        "remote_tracking": {ref: tip for ref, tip in takes.items() if ref.startswith("refs/remotes/")},
        "further_epic_branches": {name: takes[f"refs/heads/{name}"] for name in more},
        "tip_ruling": lost,
    }
    assert _time_in({"written_at": opened["opened_at"]}, before) <= _time_in(entry, before)
    assert {key: entry[key] for key in ("entry", "segment", "tips", "lost_record", "records")} == {
        "entry": _RULING,
        "segment": pinned.segment,
        "tips": takes,
        "lost_record": lost,
        "records": [{"record": f"tip/{pinned.segment}.jsonl", "sha256": pinned.sha256()}],
    }
    assert printed == {"entry": entry, "step_log": str(pinned.step_log), "segment-open": opened}
    return opened


def _said_once(pinned: _Moved, opened: dict) -> str:
    """The one line of the first story start in the record whose first entry is `opened`."""
    return (
        f"UltraCode-Goal: a tip ruling wrote the tip record of the segment {pinned.segment} anew at {opened['opened_at']}, the one "
        "before it being lost: the story starts of the lost record count nothing."
    )


def _first_start(pinned: _Moved, opened: dict, *more: str, **changed):
    """The first story start in the record a ruling wrote, which prints its one line on stderr and says it nowhere else; that
    start, without the line."""
    seen = pinned.story_start(*more, **changed)
    assert _without_notes(seen.err) == [_said_once(pinned, opened)], seen.err
    assert not any("a tip ruling wrote" in reason for reason in seen.out["reasons"]), seen.out["reasons"]
    return seen._replace(err="")


def _of_epic(pinned: _Moved, epic: str, session: str) -> None:
    """A launch of a run of the Epic `epic` in the session `session`, which makes its branch where there is none and stays on it."""
    words = [epic if word == _EPIC else word for word in pinned.words()]
    pinned.launched(pinned.call(words, session_id=session))


def _all_moved(pinned: _Moved) -> None:
    """A rewrite of the Epic branch and of a protected one, and of the remote's copy of each: what a start is RED for where the
    record tells where they stood."""
    pinned.git("commit", "-q", "--amend", "--allow-empty", "-m", "Sample work, written again")
    pinned.rewrite()
    for branch in ("main", _EPIC_BRANCH):
        old = pinned.at(f"refs/remotes/origin/{branch}")
        pinned.pushed_by_another("Sample work, written again elsewhere", rewrite=True, branch=branch)
        pinned.fetch()
        assert pinned.at(f"refs/remotes/origin/{branch}") not in (None, old)


def _judged_from_it(pinned: _Moved, opened: dict) -> None:
    """The check that the starts in the new record, `opened` its first entry, are RED for none of the commits it holds, and judge
    a move of each ref from where it stands there: plain commits of the Epic branch pass, and a rewrite of any is a RED."""
    _quiet(_first_start(pinned, opened), pinned)
    pinned.commit()
    _quiet(pinned.story_start(story=_SECOND), pinned)
    given, incidents = pinned.sha256(), []
    old = pinned.at(_EPIC_REF)
    pinned.git("commit", "-q", "--amend", "--allow-empty", "-m", "Sample work, written again once more")
    incidents.append(_incident(_EPIC_REF, old, pinned.at(_EPIC_REF), given, _REWRITTEN))
    for branch, there in ((_EPIC_BRANCH, _THERE_EPIC), ("main", _THERE_MAIN)):
        if branch == "main":
            incidents.append(_incident(_MAIN, *pinned.rewrite(), given, _REWRITTEN))
        old = pinned.at(there)
        assert old == opened["remote_tracking"][there]
        pinned.pushed_by_another(f"Sample work on {branch}, written again once more", rewrite=True, branch=branch)
        pinned.fetch()
        incidents.append(_incident(there, old, pinned.at(there), given, _REWRITTEN))
    _is_red(pinned.story_start(story=_THIRD), pinned, *incidents)


_MORE_RULINGS = (
    "a-second-runs-epic-branch",
    "a-second-runs-epic-branch-that-is-gone",
    "a-branch-of-no-run-of-the-segment",
    "the-branch-checked-out-of-no-run",
    "a-branch-checked-out-that-is-no-epic-branch",
    "with-no-remote",
    "lost-again-after-a-ruling",
    "gone-after-a-ruling-that-kept-one",
    "after-an-answer-with-a-ref-left-out",
    "after-an-answer-with-a-ref-at-another-commit",
)
# What keeps each of those two answers from being taken, and the kernel's line for it that a twin does without.
_TAKES_LESS = {
    "after-an-answer-with-a-ref-left-out": ("    if every and left_out:\n", "    if False:\n"),
    "after-an-answer-with-a-ref-at-another-commit": ("        if given != found and every:\n", "        if False:\n"),
}


def _is_not_taken(pinned: _Moved, case: str) -> None:
    """The check that the ruling `case` names is refused, with exit 2, and that nothing is written of it."""
    lines, held = {ref: f"accept: {ref} {commit or 'none'}" for ref, commit in _takes(pinned).items()}, _left_as_it_is(pinned)
    if case.endswith("left-out"):
        del lines[_MAIN]
    else:
        lines[_MAIN] = f"accept: {_MAIN} {pinned.at(_EPIC_REF)}"
    done = _ruled(pinned, "\n".join([*lines.values(), _WORDS]))
    assert (done.returncode, done.stdout) == (2, ""), done.stderr
    changed = {path for path, what in _left_as_it_is(pinned).items() if held.get(path) != what}
    assert [path for path in changed if path.startswith(str(pinned.state_root))] == []


@pytest.mark.parametrize("case", list(_TAKES_LESS))
def test_ruling_writes_record_anew_twin(case, launch_repository, tmp_path):
    """A step that takes such an answer writes a record of it, and the check of the test says so."""
    old, new = _TAKES_LESS[case]
    more = [("        if given != found:\n", "        if False:\n")] if case.endswith("another-commit") else []
    pinned = _Moved(launch_repository, tmp_path, _kernel(tmp_path, (old, new), *more, script="resolve_write.py"))
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    _damaged(pinned, "gone")
    with pytest.raises(AssertionError):
        _is_not_taken(pinned, case)


@pytest.mark.parametrize("case", [*_LOST, *_MORE_RULINGS])
def test_ruling_writes_record_anew(case, launch_repository, tmp_path):
    pinned = _Moved(launch_repository, tmp_path, remote=None if case == "with-no-remote" else "origin")
    pinned.commit()
    if case != "with-no-remote":
        pinned.git("push", "-q", "origin", _EPIC_BRANCH)
    _quiet(pinned.story_start(), pinned)
    _quiet(pinned.story_start(story=_SECOND), pinned)
    before = datetime.now(timezone.utc)
    if case in _LOST:
        held = pinned.tip_file.read_bytes()
        why = _damaged(pinned, case)
        _all_moved(pinned)
        _is_lost(pinned.story_start(), pinned, why)
        printed = _written_anew(pinned, why)
        kept = _aside(pinned)
        assert len(kept) == (0 if why == "it is gone" else 1), kept
        opened = _is_the_new_record(pinned, printed, why, kept[0].name if kept else None, before=before)
        # What stood there is kept whole, whatever it is.
        if case == "closed-to-reads":
            kept[0].chmod(0o600)
            assert kept[0].read_bytes() == held
        elif case.startswith("a-line-that-is-no-entry"):
            assert kept[0].read_bytes().replace(b"no entry\n", b"") == held != kept[0].read_bytes()
        elif case == "the-opening-entry-gone":
            assert kept[0].read_bytes() == b"".join(held.splitlines(keepends=True)[1:])
        elif case == "another-entry-before-the-opening-one":
            assert kept[0].read_bytes() == held.splitlines(keepends=True)[1] + held
        elif kept:
            kinds = {"empty": stat.S_ISREG, "a-pipe-in-its-place": stat.S_ISFIFO, "a-folder-in-its-place": stat.S_ISDIR}
            assert kinds.get(case, stat.S_ISLNK)(kept[0].lstat().st_mode)
        assert not pinned.rulings_file.exists()
        _judged_from_it(pinned, opened)
        return
    more: tuple[str, ...] = ()
    if case == "a-second-runs-epic-branch":
        # Its run was launched in this segment, and its branch is not the one checked out.
        _of_epic(pinned, "62", "sample-later-run")
        pinned.commit()
        pinned.git("push", "-q", "origin", _LATER)
        pinned.git("checkout", "-q", _EPIC_BRANCH)
        more = (_LATER,)
    elif case == "a-second-runs-epic-branch-that-is-gone":
        _of_epic(pinned, "62", "sample-later-run")
        pinned.git("checkout", "-q", _EPIC_BRANCH)
        pinned.git("branch", "-q", "-D", _LATER)
    elif case == "a-branch-of-no-run-of-the-segment":
        # It is there, and no line is asked for it: its run was launched in the segment before, and the entry of this one that
        # names its Epic is of no run id.
        _of_epic(pinned, "62", "sample-later-run")
        pinned.commit()
        pinned.git("checkout", "-q", _EPIC_BRANCH)
        _by_hand(pinned, json.dumps(_declaration(5)) + "\n")
        pinned.segment = _launches(pinned)["segment"]
        launched = [entry for entry in _lines(pinned.chain_file) if entry["entry"] == "run-launch"][-1]
        assert "-62-" in launched["run_id"] and pinned.at(f"refs/heads/{_LATER}")
        _append(pinned.chain_file, {**launched, "run_id": "62-sample", "segment": pinned.segment, "session_id": "sample-of-no-run"})
    elif case == "the-branch-checked-out-of-no-run":
        pinned.git("checkout", "-q", "-b", _LATER)
        pinned.commit()
        more = (_LATER,)
    elif case == "a-branch-checked-out-that-is-no-epic-branch":
        pinned.git("checkout", "-q", "-b", "sample-topic")
    elif case == "gone-after-a-ruling-that-kept-one":
        # What the first ruling moved aside is not what is lost now: the step log names it. Nor is an older one no entry names.
        # An entry there of another shape names nothing.
        pinned.tip_file.with_name(f"{pinned.tip_file.name}.lost-20260102T030405Z").write_bytes(b"sample\n")
        assert _written_anew(pinned, _damaged(pinned, "a-line-that-is-no-entry-first"))["entry"]["lost_record"]["kept"]
        _by_hand(pinned, json.dumps({**_declaration(5), "entry": "sample-entry", "lost_record": "sample"}) + "\n")
    why = _damaged(pinned, "gone")
    if case in _TAKES_LESS:
        _is_not_taken(pinned, case)
    opened = _is_the_new_record(pinned, _written_anew(pinned, why, *more), why, None, *more, before=before)
    if case == "a-branch-checked-out-that-is-no-epic-branch":
        pinned.git("checkout", "-q", _EPIC_BRANCH)
    if case == "a-second-runs-epic-branch":
        # A move of it is judged from the new record too, before any start read it there.
        old, new = pinned.at(f"refs/heads/{_LATER}"), pinned.commit_on("main", words="Sample work of another history")
        pinned.git("branch", "-f", _LATER, new)
        moved = _incident(f"refs/heads/{_LATER}", old, new, pinned.sha256(), _REWRITTEN)
        _is_red(_first_start(pinned, opened), pinned, moved, more=more, moved=(f"refs/heads/{_LATER}",))
        return
    if case == "lost-again-after-a-ruling":
        _quiet(_first_start(pinned, opened), pinned)
        lost, why = pinned.tip_file.read_bytes(), _damaged(pinned, "a-line-that-is-no-entry-in-the-middle")
        _is_lost(pinned.story_start(), pinned, why)
        printed = _written_anew(pinned, why)
        [kept] = _aside(pinned)
        assert kept.read_bytes().replace(b"no entry\n", b"") == lost
        opened = _is_the_new_record(pinned, printed, why, kept.name, before=before)
        assert [entry["entry"] for entry in _lines(pinned.step_log)] == [_RULING, _RULING]
    _quiet(_first_start(pinned, opened), pinned, *more)
    _quiet(pinned.story_start(story=pinned.story_here(2)), pinned, *more)
    given = pinned.sha256()
    moved = _incident(_MAIN, *pinned.rewrite(), given, _REWRITTEN)
    _is_red(pinned.story_start(), pinned, moved, more=more)


def test_the_branches_a_ruling_takes_are_named_on_record(launch_repository, tmp_path):
    """The Epic branches by the prefix, and the protected branches, that the segment's record holds."""
    from test_tip_record import _Epics

    values = {"epic_branch_prefix": "sample-epics/", "protected_branches": ["main", "sample-release"]}
    pinned = _Epics(launch_repository, tmp_path, values=values, branch=False)
    for epic, session in ((_EPIC, "sample-session"), ("62", "sample-later-run")):
        _of_epic(pinned, epic, session)
        pinned.commit(f"Sample work of {session}")
    pinned.git("checkout", "-q", "sample-epics/61")
    pinned.git("branch", "sample-release", "main")
    why = _damaged(pinned, "gone")
    names = ["sample-epics/61", "main", "sample-release", "sample-epics/62"]
    takes = {f"refs/heads/{name}": pinned.at(f"refs/heads/{name}") for name in names}
    assert len(set(takes.values())) == 3 and None not in takes.values()
    refused = _ruled(pinned, _WORDS)
    assert (refused.returncode, refused.stderr) == (2, _not_all(pinned, why, takes, "no `accept:` line opens it"))
    done = _ruled(pinned, _ruling(*takes.items()))
    assert done.returncode == 0, done.stderr
    opened = json.loads(done.stdout)["segment-open"]
    assert opened["epic_branch"]["name"] == names[0] and list(opened["protected_branches"]) == names[1:3]
    assert list(opened["further_epic_branches"]) == names[3:]
    # The later launch closed the run of the first session, whose process was gone.
    assert _first_start(pinned, opened, "--epic-branch-prefix", "sample-epics/", session_id="sample-later-run").code == 0


# Whether the story has an entry in an earlier segment, and whether a grant was given in the time that was lost.
_GONE_WITH_IT = {
    "a-story-whose-starts-were-all-in-the-lost-record": (False, False),
    "a-story-with-an-entry-in-an-earlier-segment": (True, False),
    "a-story-with-an-entry-in-an-earlier-segment-and-a-grant-since": (True, True),
}


@pytest.mark.parametrize("case", list(_GONE_WITH_IT))
def test_lost_starts_count_nothing(case, launch_repository, tmp_path):
    from test_tip_record import _Epics

    earlier, granted = _GONE_WITH_IT[case]
    pinned = _Epics(launch_repository, tmp_path, values={"max_failed_rounds": 9})
    counted, common = _records(), pinned.repo / ".git"
    review = ("--fix-round", "review")

    def rounds() -> tuple:
        held = pinned.starts()[-1]
        assert held["story"] == _FIRST
        return tuple(held["failed_rounds"][key] for key in ("count", "gate_starts", "resets"))

    def a_run_of(fix_rounds: int) -> None:
        """A run whose first story passes its gate, and which sends its second one, the one counted, back `fix_rounds` times."""
        pinned.launch()
        assert pinned.story_start(story=_SECOND).code == 0
        for _round in range(fix_rounds):
            assert pinned.story_start(*review).code == 0
        assert counted.gated_stories(common, pinned.segment) == {_SECOND: "advance"}

    before_it = None
    if earlier:
        a_run_of(1)
        assert rounds() == (1, 0, 0)
        _by_hand(pinned, json.dumps(_declaration(5)) + "\n")
        before_it, pinned.segment = pinned.segment, _launches(pinned)["segment"]
    a_run_of(2)
    assert rounds() == (3 if earlier else 2, 0, 0)
    gated = counted.gated_stories(common, before_it) if earlier else {}
    assert gated.get(_SECOND) == ("advance" if earlier else None)
    # A gate cycle opened in the lost time is still on record, as a grant given then is.
    named = ["--project-root", str(pinned.repo), "--story", _FIRST, "--impl-artifacts", str(pinned.impl)]
    pinned.made(pinned.call([str(pinned.script.with_name("gate_worktree.py")), "add", *named, "--commit", "HEAD"]))
    if granted:
        grant = {"schema": 1, "entry": "failed-round-grant", "story": _FIRST, "stop_sha256": pinned.sha256(), "session_id": "sample"}
        _by_hand(pinned, json.dumps({**grant, "written_at": "2026-01-02T03:04:06Z", "records": [], "answer": "Sample.\n"}) + "\n")
    before, why = datetime.now(timezone.utc), _damaged(pinned, "a-line-that-is-no-entry-first")
    _is_lost(pinned.story_start(), pinned, why)
    printed = _written_anew(pinned, why, session_id="sample-session-of-the-operator")
    [kept] = _aside(pinned)
    opened = _is_the_new_record(pinned, printed, why, kept.name, before=before)
    # None of the lost record's starts is in it, and the counts read what the records hold.
    assert printed["entry"]["lost_record"]["story_starts"] == _STARTS_GONE
    assert counted.gated_stories(common, pinned.segment) == {}
    seen = pinned.story_start()
    said = _without_notes(seen.err)
    if granted:
        # The start that grant names was in the lost record, so its loop is not known, and the count restarts all the same.
        assert len(said) == 2 and "no story-start entry of the story has the sha256 it names" in said[0], said
    assert said[-1] == _said_once(pinned, opened) and len(said) == (2 if granted else 1), said
    assert (seen.code, seen.out["reasons"]) == (0, [])
    assert rounds() == ((0, 1, 1) if granted else (1 if earlier else 0, 1, 0))
    if earlier:
        assert counted.gated_stories(common, before_it) == gated
    # The start after it says nothing of it, and counts on.
    seen = pinned.story_start(*review)
    assert (seen.code, seen.err) == (0, "") and rounds()[0] == (2 if earlier and not granted else 1)
    assert pinned.starts()[-1]["story_outcome"] is None and len(pinned.starts()) == 2


# Each answer the step does not take for a lost record, from the lines it takes, by their refs, and the commit the Epic branch
# is at; and what the refusal says of it.
_NOT_ALL = {
    "words-alone": (lambda lines, now: [], "no `accept:` line opens it"),
    "one-ref-left-out": (lambda lines, now: [line for ref, line in lines.items() if ref != _MAIN], "it holds no line for {main}"),
    "two-refs-left-out": (lambda lines, now: [line for ref, line in lines.items() if ref not in (_EPIC_REF, _THERE_MAIN)], "it holds no line for {epic}, {there_main}"),
    "a-ref-that-is-not-there-left-out": (lambda lines, now: [line for ref, line in lines.items() if ref != _MASTER], "it holds no line for {master}"),
    "another-commit": (
        lambda lines, now: [*list(lines.values())[:-1], f"accept: {_THERE_MASTER} {now}"],
        "it accepts {there} at {now}, and that ref is at none now",
    ),
    "none-for-a-ref-that-is-there": (
        lambda lines, now: [f"accept: {_EPIC_REF} none", *list(lines.values())[1:]],
        "it accepts {epic} at none, and that ref is at {now} now",
    ),
    "a-ref-it-does-not-ask-for": (
        lambda lines, now: [*lines.values(), "accept: refs/heads/sample none"],
        "it names refs/heads/sample, which is none of the refs above",
    ),
    "a-ref-named-twice": (lambda lines, now: [lines[_EPIC_REF], *lines.values()], "it names {epic} twice"),
    "no-words": (None, "it holds no words of the operator after its `accept:` lines"),
}


@pytest.mark.parametrize("case", list(_NOT_ALL))
def test_an_answer_that_does_not_name_every_ref(case, launch_repository, tmp_path):
    pinned = _Moved(launch_repository, tmp_path, remote="origin")
    why, takes, now = _damaged(pinned, "gone"), _takes(pinned), pinned.at(_EPIC_REF)
    change, said = _NOT_ALL[case]
    lines = {ref: f"accept: {ref} {commit or 'none'}" for ref, commit in takes.items()}
    answer = "\n".join([*lines.values(), ""]) if change is None else "\n".join([*change(lines, now), _WORDS])
    call, held = _write(pinned, answer, kind=_RULING), _left_as_it_is(pinned)
    done = pinned.session(call).done
    said = said.format(main=_MAIN, epic=_EPIC_REF, master=_MASTER, there=_THERE_MASTER, there_main=_THERE_MAIN, now=now)
    assert (done.returncode, done.stdout, done.stderr) == (2, "", _not_all(pinned, why, takes, said))
    assert _left_as_it_is(pinned) == held
    _is_lost(pinned.story_start(), pinned, why)


def test_a_branch_that_moves_between_the_list_and_the_answer(launch_repository, tmp_path):
    """The commit is read as the answer is, so the one the list held is taken no more."""
    pinned = _Moved(launch_repository, tmp_path)
    why, takes = _damaged(pinned, "gone"), _takes(pinned)
    old, new = pinned.at(_EPIC_REF), pinned.commit()
    done = _ruled(pinned, _ruling(*takes.items()))
    said = f"it accepts {_EPIC_REF} at {old}, and that ref is at {new} now"
    assert (done.returncode, done.stderr) == (2, _not_all(pinned, why, _takes(pinned), said))
    assert not pinned.tip_file.exists() and not pinned.step_log.exists()


# Each place a call that writes a record anew can stop at: the line of `resolve_write.py` it stops before, None for a write of
# the step-log entry cut off part-way; whether the old record is moved by then, whether the new one stands, and whether the
# step log names it.
_STOPS_AT = {
    "before-the-old-record-is-moved": ("        if new.aside is not None:\n", False, False, False),
    "after-the-move": ("        os.link(fresh, log)\n", True, False, False),
    "after-the-new-record": ("        _append_entry(common_dir, log, entry, written)\n", True, True, False),
    "in-the-middle-of-the-step-log-entry": (None, True, True, False),
    "after-the-step-log-entry": ("        _read_back(common_dir, records, written)\n", True, True, True),
}


@pytest.mark.parametrize("moves", [False, True], ids=["with-nothing-moved-since", "with-a-branch-moved-since"])
@pytest.mark.parametrize("case", list(_STOPS_AT))
def test_a_ruling_that_stopped_part_way(case, moves, launch_repository, tmp_path):
    """The call made again ends with one record that counts, and what was lost is named where it is kept."""
    line, moved, stands, named = _STOPS_AT[case]
    scripts = _kernel(tmp_path)
    pinned = _Moved(launch_repository, tmp_path, scripts)
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    held, why = pinned.tip_file.read_bytes(), _damaged(pinned, "a-line-that-is-no-entry-first")
    answer, before = _ruling(*_takes(pinned).items()), datetime.now(timezone.utc)
    if line is None:
        assert _ruled(pinned, answer).returncode == 0
        pinned.step_log.write_bytes(pinned.step_log.read_bytes()[:40])
    else:
        step = scripts / "resolve_write.py"
        shipped = step.read_text(encoding="utf-8")
        assert shipped.count(line) == 1, line
        step.write_text(shipped.replace(line, f"        os._exit(9)\n{line}"), encoding="utf-8")
        assert _ruled(pinned, answer).returncode == 9
        step.write_text(shipped, encoding="utf-8")
        assert bool(_lines(pinned.step_log)) is named
    assert (len(_aside(pinned)), pinned.tip_file.exists()) == (int(moved), stands or not moved)
    left = pinned.tip_file.read_bytes() if stands else None
    now = _NO_ENTRY_NAMES_IT if stands else ("it is gone" if moved else why)
    if line is None:
        # A piece at the end of the step log can be the operator's own line, so what that log holds is not known.
        seen = pinned.story_start("--no-start")
        assert _record_check(seen) == _record_read(pinned) and seen.failing == [_CHECK]
    elif not named:
        _is_lost(pinned.story_start(), pinned, now)
    if moves:
        pinned.commit()
    if named:
        # It is recorded, and there is nothing more to do.
        done = _ruled(pinned, answer)
        assert done.returncode == 1 and "holds no open incident" in done.stderr and _ONCE_ONLY in done.stderr, done.stderr
        assert pinned.tip_file.read_bytes() == left and len(_lines(pinned.step_log)) == 1
        opened = pinned.entries()[0]
    elif stands and moves:
        # The new record is out of date by now, and is kept in its turn: it names what was kept before it.
        printed = _written_anew(pinned, now)
        first, second = _aside(pinned)
        assert (first.read_bytes(), second.read_bytes()) == (b"no entry\n" + held, left)
        assert json.loads(left)["tip_ruling"] == {"record": str(pinned.tip_file), "why": why, "kept": first.name, "story_starts": _STARTS_GONE}
        opened = _is_the_new_record(pinned, printed, now, second.name, before=before)
    else:
        printed = json.loads(pinned.launched(_write(pinned, _ruling(*_takes(pinned).items()), kind=_RULING)).done.stdout)
        [kept] = _aside(pinned)
        assert kept.read_bytes() == b"no entry\n" + held
        opened = _is_the_new_record(pinned, printed, why, kept.name, before=before)
        # The record the stopped call left is named as it stands.
        assert not stands or pinned.tip_file.read_bytes() == left
    _quiet(_first_start(pinned, opened), pinned)
    assert [path for path in pinned.tip_file.parent.iterdir() if path.name.startswith(".")] == []


_UNNAMED = ("the-entry-of-the-step-log-taken-out", "that-entry-taken-out-after-a-start", "a-changed-record", "a-ruling-key-of-another-shape", "a-value-no-line-can-hold")


@pytest.mark.parametrize("case", _UNNAMED)
def test_a_record_written_anew_that_no_entry_names(case, launch_repository, tmp_path):
    """It is lost still, and another ruling brings one that counts."""
    pinned = _Moved(launch_repository, tmp_path)
    why, before = _damaged(pinned, "gone"), datetime.now(timezone.utc)
    opened = _is_the_new_record(pinned, _written_anew(pinned, why), why, None, before=before)
    if case == "that-entry-taken-out-after-a-start":
        _quiet(_first_start(pinned, opened), pinned)
    if case in _UNNAMED[:2]:
        # The time of the ruling is no part of what the branches stand at.
        pinned.edit(lambda entry: entry.update(opened_at="2026-01-02T03:04:05Z"))
        opened = pinned.entries()[0]
        pinned.step_log.write_bytes(b"")
    elif case == "a-changed-record":
        another = pinned.commit_on("main")
        pinned.edit(lambda entry: entry["protected_branches"].update(main=another))
    elif case == "a-ruling-key-of-another-shape":
        pinned.edit(lambda entry: entry.update(tip_ruling="sample"))
    else:
        pinned.tip_file.write_text(json.dumps({**opened, "sample": "\ud800"}) + "\n", encoding="utf-8")
    for story in (_FIRST, _SECOND):
        _is_lost(pinned.story_start(story=story), pinned, _NO_ENTRY_NAMES_IT)
    printed = _written_anew(pinned, _NO_ENTRY_NAMES_IT)
    if case == "the-entry-of-the-step-log-taken-out":
        # The branches stand where the record says, so it is named as it stands.
        assert (_aside(pinned), printed["segment-open"], pinned.entries()) == ([], opened, [opened])
        assert printed["entry"]["lost_record"] == opened["tip_ruling"]
    else:
        # A start in it is no part of what a call that was stopped leaves, so that record is moved aside too.
        [kept] = _aside(pinned)
        assert len(_lines(kept)) == (2 if case == "that-entry-taken-out-after-a-start" else 1)
        opened = _is_the_new_record(pinned, printed, _NO_ENTRY_NAMES_IT, kept.name, before=before)
    _quiet(_first_start(pinned, opened), pinned)


def test_the_name_a_lost_record_is_kept_under(launch_repository, tmp_path):
    """A name something stands under is not taken: the next number is, and what stood there stays as it was."""
    pinned, now = _Moved(launch_repository, tmp_path), datetime.now(timezone.utc)
    times = [f"{now + timedelta(seconds=second):%Y%m%dT%H%M%SZ}" for second in range(300)]
    taken = [pinned.tip_file.with_name(f"{pinned.tip_file.name}.lost-{time}{number}") for time in times for number in ("", "-2")]
    for path in taken:
        path.write_text("sample\n", encoding="utf-8")
    held, why = pinned.tip_file.read_bytes(), _damaged(pinned, "a-line-that-is-no-entry-first")
    kept = _written_anew(pinned, why)["entry"]["lost_record"]["kept"]
    assert re.fullmatch(_KEPT_AS.format(pinned.segment), kept) and kept.endswith("Z-3")
    assert pinned.tip_file.with_name(kept).read_bytes() == b"no entry\n" + held
    assert {path.read_text(encoding="utf-8") for path in taken} == {"sample\n"}


def test_the_order_of_what_rulings_moved_aside(tmp_path):
    """By the time in the name, then by its number, whatever else stands beside them."""
    _records()
    import resolve_write

    record, of = tmp_path / "sample.jsonl", "sample.jsonl.lost-20260102T0304"
    expected = [f"{of}05Z", f"{of}05Z-2", f"{of}05Z-10", f"{of}06Z", f"{of}06Z-3"]
    for name in (*reversed(expected), "sample.jsonl", "sample.jsonl.lock", f"{of}07Z.bak", f"{of}7Z", f"{of}07Z-", f"other-{of}08Z"):
        (tmp_path / name).write_bytes(b"")
    assert [path.name for path in resolve_write._kept_aside(record)] == expected
    assert resolve_write._kept_aside(tmp_path / "sample-gone" / "sample.jsonl") == []


def test_something_that_comes_to_stand_there_as_the_ruling_writes(launch_repository, tmp_path):
    """It is not written over: the call records nothing, and the ruling made again moves it aside."""
    moved = "            os.rename(log, new.aside)\n"
    scripts = _kernel(tmp_path, (moved, f'{moved}        log.write_bytes(b"sample\\n")\n'), script="resolve_write.py")
    pinned = _Moved(launch_repository, tmp_path, scripts)
    _damaged(pinned, "gone")
    done = _ruled(pinned, _ruling(*_takes(pinned).items()))
    assert (done.returncode, done.stdout) == (1, "") and done.stderr.startswith(_REFUSED), done.stderr
    assert pinned.tip_file.read_bytes() == b"sample\n" and _lines(pinned.step_log) == []
    step = scripts / "resolve_write.py"
    step.write_text(step.read_text(encoding="utf-8").replace('        log.write_bytes(b"sample\\n")\n', ""), encoding="utf-8")
    printed = _written_anew(pinned, "it holds no entry")
    assert pinned.tip_file.with_name(printed["entry"]["lost_record"]["kept"]).read_bytes() == b"sample\n"
    _quiet(_first_start(pinned, printed["segment-open"]), pinned)


def test_a_ruling_waits_for_an_append(tmp_path, monkeypatch):
    """The new record is written under the lock an append to that log holds, and is closed to other accounts as every log is."""
    _records()
    import resolve_write

    log, entry = tmp_path / "sample.jsonl", {"schema": 1, "entry": "sample"}
    held_lock, asked = resolve_write.record_io.held_lock, threading.Event()

    def asking(path):
        asked.set()
        return held_lock(path)

    writing = threading.Thread(target=resolve_write._write_anew, args=(resolve_write.Record(log, entry, anew=True),), daemon=True)
    with held_lock(tmp_path / "sample.jsonl.lock"):
        monkeypatch.setattr(resolve_write.record_io, "held_lock", asking)
        writing.start()
        writing.join(1)
        waits = (asked.is_set(), writing.is_alive(), log.exists())
    writing.join(60)
    assert waits == (True, True, False)
    assert (_lines(log), stat.S_IMODE(log.stat().st_mode)) == ([entry], 0o600)


# Each way the step log does not read, and what is said of it.
_UNTOLD = {
    "a-line-that-does-not-read": (_no_log, "line 1 is not a whole entry"),
    "a-pipe": (_is_a_pipe, "it is no regular file"),
    "a-folder": (lambda path: (path.unlink(), path.mkdir()), "it is no regular file"),
    "closed-to-reads": (lambda path: path.chmod(0), "it cannot be read (Permission denied); make the file readable by this account"),
}


@pytest.mark.parametrize("case", list(_UNTOLD))
def test_whether_a_record_written_anew_counts_cannot_be_told(case, launch_repository, tmp_path):
    """Where the step log does not read, the record is not called lost, and the check of the branches fails."""
    pinned = _Moved(launch_repository, tmp_path)
    _written_anew(pinned, _damaged(pinned, "gone"))
    held, (how, why) = pinned.step_log.read_bytes(), _UNTOLD[case]
    if case == "closed-to-reads" and os.geteuid() == 0:
        pytest.skip("the superuser reads it all the same")
    how(pinned.step_log)
    seen = pinned.story_start("--no-start")
    [line] = _checked(seen)["unread"]
    assert line.startswith(f"whether the tip ruling that wrote {pinned.tip_file} anew counts: {pinned.step_log}: {why}"), line
    assert _record_check(seen) == _record_read(pinned)
    assert (seen.code, seen.failing, _checked(seen)) == (1, [_CHECK], _check(_tips_now(pinned), unread=(line,)))
    assert seen.out["reasons"] == [_reason_untold(line)]
    pinned.step_log.rmdir() if case == "a-folder" else pinned.step_log.unlink()
    pinned.step_log.write_bytes(held)
    assert pinned.story_start().code == 0


def test_a_record_read_where_a_ruling_moved_it(launch_repository, tmp_path):
    """The reader of the tip records takes what a file moved aside holds as that of the segment's own path, whose name the
    step log knows it by."""
    pinned = _Moved(launch_repository, tmp_path)
    _written_anew(pinned, _damaged(pinned, "gone"))
    _records()
    from lib import launch_steps

    kept = pinned.tip_file.with_name(f"{pinned.tip_file.name}.lost-20260102T030405Z")
    kept.write_bytes(pinned.tip_file.read_bytes())
    read = launch_steps.tip_record(pinned.repo / ".git", pinned.segment, kept)
    assert (read.path, read.entries, read.lost, read.untold) == (kept, pinned.entries(), None, None)
    pinned.step_log.unlink()
    assert launch_steps.tip_record(pinned.repo / ".git", pinned.segment, kept).lost == _NO_ENTRY_NAMES_IT


def _plan_rows(pinned: _Moved) -> Path:
    return pinned.state_root / "segments" / pinned.segment / "plan-rows-launch.jsonl"


def _with_the_epic(epic: object):
    def written(pinned: _Moved) -> None:
        path = _plan_rows(pinned)
        path.write_text(_line({**_lines(path)[-1], "epic": epic}), encoding="utf-8")

    return written


# Each state in which the step cannot say where every branch stands, or what the record is: what makes it, and words of the
# refusal.
_NOT_ASKED = {
    "no-epic-on-record": (lambda pinned: _plan_rows(pinned).unlink(), "plan-rows-launch.jsonl"),
    "an-epic-that-is-no-text": (_with_the_epic(61), "plan-rows-launch.jsonl"),
    "an-epic-that-is-blank": (_with_the_epic(""), "plan-rows-launch.jsonl"),
    "a-plan-row-record-that-does-not-read": (lambda pinned: _no_log(_plan_rows(pinned)), "plan-rows-launch.jsonl"),
    "a-run-history-chain-that-does-not-read": (lambda pinned: _no_log(pinned.chain_file), "run-history.jsonl"),
    "branches-git-does-not-list": (lambda pinned: _failing_git(pinned, "for-each-ref", 128), "git could not list the branches"),
    "a-step-log-that-does-not-read": (lambda pinned: _no_log(pinned.step_log), "step-log.jsonl"),
    "a-tip-record-of-a-newer-release": (lambda pinned: _newer(pinned.tip_file), "install that release or a later one"),
}


@pytest.mark.parametrize("case", list(_NOT_ASKED))
def test_what_keeps_a_lost_record_from_being_written_anew(case, launch_repository, tmp_path):
    pinned = _Moved(launch_repository, tmp_path)
    _damaged(pinned, "gone")
    answer = _ruling(*_takes(pinned).items())
    make, words = _NOT_ASKED[case]
    make(pinned)
    call, held = _write(pinned, answer, kind=_RULING), _left_as_it_is(pinned)
    done = pinned.session(call).done
    assert (done.returncode, done.stdout) == (1, "") and done.stderr.startswith(_REFUSED) and words in done.stderr, done.stderr
    assert done.stderr.endswith(". Once that is cleared, make the same call again.\n"), done.stderr
    # Closing the end of a step log that does not read may leave its lock file, and nothing else is written.
    left = _left_as_it_is(pinned)
    left.pop(f"{pinned.step_log}.lock", None)
    assert left == held


def test_a_newer_line_before_a_damaged_one(launch_repository, tmp_path):
    """The record holds an entry a newer release wrote, so none is written in its place, whatever else is wrong with it."""
    pinned = _Moved(launch_repository, tmp_path)
    _newer(pinned.tip_file)
    with open(pinned.tip_file, "ab") as out:
        out.write(b"no entry\n" + _line({"schema": 1, "entry": "sample"}).encode("utf-8"))
    held = pinned.tip_file.read_bytes()
    seen = pinned.story_start("--no-start")
    assert _record_check(seen) == _record_read(pinned) and "tip ruling" not in " ".join(seen.out["reasons"])
    done = _ruled(pinned, _ruling(*_takes(pinned).items()))
    assert done.returncode == 1 and "install that release or a later one" in done.stderr, done.stderr
    assert pinned.tip_file.read_bytes() == held and _aside(pinned) == []


def test_a_lost_record_of_a_launch_that_did_not_complete(launch_repository, tmp_path):
    """The missing record is what a stopped launch leaves: the RED names the launch that is due, the ruling refuses and names it
    too, and that launch opens a tip record of its own."""
    pinned = _Moved(launch_repository, tmp_path)
    record = pinned.state_root / "segments" / pinned.segment / "segment.jsonl"
    record.write_text("".join(_line(entry) for entry in _lines(record) if entry["entry"] != "launch"), encoding="utf-8")
    why = _damaged(pinned, "gone")
    seen = pinned.story_start()
    assert _record_check(seen) == {**_record_read(pinned), "unread": why, "ok": False} and _LOST_CHECK in seen.failing
    assert _lost_reason(pinned.tip_file, why, _BY_THE_LAUNCH_DUE) in seen.out["reasons"], seen.out["reasons"]
    assert not any("a tip ruling in" in reason for reason in seen.out["reasons"]), seen.out["reasons"]
    call, held = _write(pinned, _ruling(*_takes(pinned).items()), kind=_RULING), _left_as_it_is(pinned)
    done = pinned.session(call).done
    assert (done.returncode, done.stdout, _left_as_it_is(pinned)) == (1, "", held)
    assert done.stderr == (
        f"{_REFUSED}the tip record of the segment {pinned.segment}, {pinned.tip_file}, is lost: {why}. The launch of that segment "
        "did not complete, so there is nothing to rule on. The way out: run preflight_check.py with the run's own options: the "
        f"segment launch that is due writes a new pin, and opens a tip record of its own. {_ONCE_ONLY}.\n"
    )
    done = pinned.fixture.run(script=pinned.script.with_name("preflight_check.py"), kernel_form=True)
    assert done.returncode == 0, done.stderr
    earlier, pinned.segment = pinned.segment, json.loads(done.stdout)["launch"]["segment"]
    assert pinned.segment != earlier
    _quiet(pinned.story_start(), pinned)


# ---------------------------------------------------------------------------
# What the skill says of the step
# ---------------------------------------------------------------------------

_SAID = (
    "The incident stays counted in the segment's record, whatever they answer.",
    "The ruling closes no escalation. Where the stopped story has an escalation sidecar, it stays open after the ruling, and the "
    "next resume still stops at `decision-pending`: that sidecar is an item of its own in this pass (section 1), closed as "
    "section 3 says.",
    "The ruling accepts each ref they name at the commit printed for it, the one the latest story start found there, and "
    "accepts no later move: a branch that moves again is a new incident.",
    "A ref they do not name keeps its RED.",
    "They can put a branch back first, by hand, and then have the story start made again. That way back is a move too, so the "
    "start records it, and the ruling then accepts the commit the branch is back at.",
)


_SAID_OF_A_LOST_RECORD = (
    "It accepts whatever those branches did while no record could tell. A branch they want put back goes back first, by hand: "
    "then make the first call again, for the new list.",
    "It takes a line for every ref, as printed. One left out, or a branch that moved since the list was printed, has the answer "
    "refused, with the new list.",
    "Nothing is taken over from the lost record. Its story starts count nothing, neither for a story's failed rounds nor for the "
    "segment's gated stories, and the open incidents and the remediation commits it held are told nowhere any more.",
    "What stands in its place is moved aside in the same folder and never deleted: `kept`, in what the call prints, is the name "
    "it has then.",
)


def _step_in_the_skill() -> tuple[str, str]:
    """The section of the skill on this step: its part on a move nothing explains, and its part on a lost tip record."""
    text = (_SCRIPTS.parents[1] / "ucg-resolve" / "SKILL.md").read_text(encoding="utf-8")
    sections = re.findall(r"^### [^\n]*`tip-ruling`\n(.*?)(?=^#)", text, re.MULTILINE | re.DOTALL)
    assert len(sections) == 1, f"the skill has {len(sections)} sections on the tip ruling"
    parts = re.split(r"^(?=The same step answers )", sections[0], flags=re.MULTILINE)
    assert len(parts) == 2, f"the section on the tip ruling has {len(parts)} parts"
    return parts[0], parts[1]


def _points(part: str) -> tuple[str, ...]:
    return tuple(" ".join(point.split()) for point in re.findall(r"^- (.*?)(?=^- |^$)", part, re.MULTILINE | re.DOTALL))


def test_the_skill_says_what_the_step_does(launch_repository, tmp_path):
    section, _of_a_lost_record = _step_in_the_skill()
    assert _points(section) == _SAID
    assert set(re.findall(r"`([a-z]+(?:-[a-z]+)+)`", section)) == {_RULING, _KIND, "decision-pending"}
    said = " ".join(section.split())
    [kind] = re.findall(r"with the kind `([a-z-]+)`", said)
    [first] = re.findall(r"First write `([^`]+)` alone to the answer file", said)
    [form] = re.findall(r"^```\n(.*?)^```$", section, re.MULTILINE | re.DOTALL)

    pinned = _Moved(launch_repository, tmp_path)
    old = pinned.commit()
    _quiet(pinned.story_start(), pinned)
    [gone], given = _branch_gone(pinned), pinned.sha256()
    pinned.git("commit", "-q", "--amend", "--allow-empty", "-m", "Sample work, written again")
    epic = _incident(_EPIC_REF, old, pinned.at(_EPIC_REF), given, _REWRITTEN)
    _is_red(pinned.story_start(), pinned, epic, gone)

    def asked() -> list[str]:
        """The first call the skill asks for, which records nothing and prints each incident; the lines it takes for them."""
        call, held = _write(pinned, first, kind=kind), pinned.files()
        done = pinned.session(call).done
        assert (done.returncode, done.stdout, _changed_files(held, pinned.files(), pinned)) == (2, "", [])
        for one in _incidents_of(pinned):
            assert f"- {one['ref']} moved from {one['from'] or 'none'} to {one['to'] or 'none'}: {one['why']}\n" in done.stderr
        return [line for line in done.stderr.splitlines() if line.startswith("accept: ")]

    # `none` stands for the commit of a ref that is gone, and a branch put back is taken at the commit it is back at.
    assert "with `none` in the place of the commit for a ref that is gone" in said
    assert asked() == [f"accept: {_EPIC_REF} {epic['to']}", f"accept: {_MAIN} none"]
    given = pinned.sha256()
    pinned.git("reset", "-q", "--soft", old)
    back = _incident(_EPIC_REF, epic["to"], old, given, _REWRITTEN)
    _is_red(pinned.story_start(), pinned, epic, gone, back)
    of_epic, of_main = asked()
    assert (of_epic, of_main) == (f"accept: {_EPIC_REF} {old}", f"accept: {_MAIN} none")
    # The form, filled with what the call printed for one ref of the two.
    line, words = form.splitlines()
    filled = line.replace("<ref>", _EPIC_REF).replace("<commit>", old)
    assert filled == of_epic and re.fullmatch(r"<[^>]+>", words)
    done = pinned.session(_write(pinned, f"{filled}\n{_WORDS}", kind=kind)).done
    assert done.returncode == 0, done.stderr
    assert set(json.loads(done.stdout)) == {"entry", "step_log", _RULING}
    _is_red(pinned.story_start(), pinned, gone)
    assert _incidents_of(pinned) == [epic, gone, back]
    given = pinned.sha256()
    pinned.git("reset", "-q", "--soft", "HEAD~1")
    later = _incident(_EPIC_REF, old, pinned.at(_EPIC_REF), given, _REWRITTEN)
    _is_red(pinned.story_start(), pinned, gone, later)
    assert _incidents_of(pinned) == [epic, gone, back, later]
    # A ruling on both leaves the escalation of the stopped story open, and the next start stops at it.
    sidecar = pinned.repo / "_bmad-output" / "implementation-artifacts" / f"escalation-{_FIRST}.json"
    sidecar.parent.mkdir(parents=True, exist_ok=True)
    held = {"source": "sample-source", "kind": "failed-round-limit", "decision_needed": "Sample question.", "evidence": "sample"}
    sidecar.write_text(json.dumps(held), encoding="utf-8")
    _accepted(pinned, (_EPIC_REF, later["to"]), (_MAIN, None))
    seen = pinned.story_start()
    assert (json.loads(sidecar.read_text(encoding="utf-8")), _checked(seen)["found"]) == (held, [])
    assert seen.out["checks"]["story"]["route"] == "decision-pending"


def test_the_skill_says_what_the_step_does_for_a_lost_record(launch_repository, tmp_path):
    section, part = _step_in_the_skill()
    assert _points(part) == _SAID_OF_A_LOST_RECORD
    assert set(re.findall(r"`([a-z]+(?:-[a-z]+)+)`", part)) == {_LOST_KIND}
    said = " ".join(part.split())
    # The call and its kind are the ones the part before it gives.
    assert "Make the same first call, with `accept:` alone." in said and "```" not in part
    [kind] = re.findall(r"with the kind `([a-z-]+)`", " ".join(section.split()))
    [first] = re.findall(r"with `([^`]+)` alone\.", said)

    pinned = _Moved(launch_repository, tmp_path, remote="origin")
    _quiet(pinned.story_start(), pinned)
    given = pinned.sha256()
    old, new = pinned.rewrite()
    incident = _incident(_MAIN, old, new, given, _REWRITTEN)
    _is_red(pinned.story_start(), pinned, incident)
    lost, why = pinned.tip_file.read_bytes(), _damaged(pinned, "a-line-that-is-no-entry-in-the-middle")
    seen = pinned.story_start(story=_SECOND)
    _is_lost(seen, pinned, why)
    assert [line for line in seen.out["reasons"] if line.startswith(_LOST_KIND)] == seen.out["reasons"]

    def asked(answer: str = first) -> list[str]:
        """A call that records nothing: it prints why the record is lost and one line for each ref, at the commit it is at now."""
        call, held = _write(pinned, answer, kind=kind), pinned.files()
        done = pinned.session(call).done
        assert (done.returncode, done.stdout, _changed_files(held, pinned.files(), pinned)) == (2, "", [])
        assert why in done.stderr
        lines = [line for line in done.stderr.splitlines() if line.startswith("accept: ")]
        assert lines == [f"accept: {ref} {commit or 'none'}" for ref, commit in _takes(pinned).items()]
        return lines

    # A branch put back first is in the new list at the commit it is back at.
    printed = asked()
    assert f"accept: {_MAIN} {new}" in printed
    pinned.git("update-ref", _MAIN, old)
    lines = asked("\n".join([*printed, _WORDS]))
    assert f"accept: {_MAIN} {old}" in lines
    for line in lines:
        assert asked("\n".join([*(one for one in lines if one != line), _WORDS])) == lines
    # A branch that moves after the list was printed changes the list.
    pinned.commit()
    assert asked("\n".join([*lines, _WORDS])) != lines
    done = pinned.session(_write(pinned, "\n".join([*asked(), _WORDS]), kind=kind)).done
    assert done.returncode == 0, done.stderr
    out = json.loads(done.stdout)
    assert set(out) == {"entry", "step_log", "segment-open"} and out["segment-open"] == pinned.entries()[0]
    kept = pinned.tip_file.with_name(out["entry"]["lost_record"]["kept"])
    assert kept.read_bytes().replace(b"no entry\n", b"") == lost
    # The incident is told nowhere any more, and the next start says once that the lost starts count nothing.
    assert _incidents_of(pinned) == []
    _quiet(_first_start(pinned, out["segment-open"]), pinned)
    _quiet(pinned.story_start(), pinned)
