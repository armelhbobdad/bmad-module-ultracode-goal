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
  repository that keeps the ruling from being recorded. `test_a_later_segment`: the
  incidents and the rulings of one segment are its own.
- `test_a_record_a_stopped_call_left`, `test_a_step_log_cut_off_at_its_end` and
  `test_the_entry_a_ruling_stands_after`: the record, and where it stands.
- `test_what_a_reader_takes`: a record of another shape, segment or place, each
  named by a step-log entry.
- `test_no_close_drops_the_red`: neither the step that closes a RED, nor a close
  written by hand.
- `test_the_skill_says_what_the_step_does`: the step's text in `/ucg-resolve`, whose
  forms are given to the step and whose sentences on a ruling are made to happen.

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
from datetime import datetime, timezone
from pathlib import Path

import pytest

from launched_run import _FIRST, _SCRIPTS, _SECOND, _THIRD, _append, _changed_files, _records, _stand_in, _time_in
from test_resolve_write import _by_hand, _declaration, _launches, _write
from test_tip_detector import (
    _APPEARED,
    _CHECK,
    _EPIC_BRANCH,
    _EPIC_GONE,
    _EPIC_REF,
    _GONE,
    _KIND,
    _MAIN,
    _MERGED,
    _NO_REMOTE,
    _REWRITTEN,
    _ROWS,
    _THERE_MAIN,
    _checked,
    _failing_git,
    _git_again,
    _host_lacks,
    _incident,
    _is_red,
    _line,
    _made,
    _module,
    _Moved,
    _quiet,
    _ruling,
    _seeded,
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
    branch, so that each of the three is judged from the same commit: two moves, and the latest start finds no branch."""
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
    pinned.git("branch", "-D", "main")
    return [gone, there]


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


def test_a_later_segment(launch_repository, tmp_path):
    """Its launch records where each branch stands, so a move of the segment before is none of its own: that one stays
    counted where it was found, and no ruling is asked for it here."""
    pinned = _Moved(launch_repository, tmp_path)
    left, record = _rewritten(pinned), pinned.tip_file
    held = record.read_bytes()
    _by_hand(pinned, json.dumps(_declaration(5)) + "\n")
    earlier, pinned.segment = pinned.segment, _launches(pinned)["segment"]
    assert pinned.segment != earlier and pinned.tip_file != record
    done = _ruled(pinned, _ruling((_MAIN, left["to"])))
    assert done.returncode == 1 and f"the tip record of the segment {pinned.segment} holds no open incident" in done.stderr, done.stderr
    incident = _rewritten(pinned)
    assert _incidents_of(pinned) == [incident] and incident["from"] == left["to"]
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
    os.mkfifo(path)


def _newer(path: Path) -> None:
    path.parent.mkdir(exist_ok=True)
    held = path.read_text(encoding="utf-8") if path.exists() else ""
    path.write_text(held + '{"schema": 2, "entry": "sample"}\n', encoding="utf-8")


@pytest.mark.parametrize("how", [_no_log, _is_a_pipe, _newer], ids=["a-line-that-does-not-read", "a-pipe", "a-line-of-a-newer-release"])
@pytest.mark.parametrize("name", ["tip_file", "rulings_file", "step_log"])
def test_records_that_do_not_read(name, how, launch_repository, tmp_path):
    pinned = _Moved(launch_repository, tmp_path)
    incident = _rewritten(pinned)
    path = getattr(pinned, name)
    held = path.read_bytes() if path.exists() else None
    how(path)
    call = _write(pinned, _ruling((_MAIN, incident["to"])), kind=_RULING)
    done = pinned.session(call).done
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
# What the skill says of the step
# ---------------------------------------------------------------------------

_SAID = (
    "The incident stays counted in the segment's record, whatever they answer.",
    "The ruling accepts each ref they name at the commit printed for it, the one the latest story start found there, and "
    "accepts no later move: a branch that moves again is a new incident.",
    "A ref they do not name keeps its RED.",
    "They can put a branch back first, by hand, and then have the story start made again. That way back is a move too, so the "
    "start records it, and the ruling then accepts the commit the branch is back at.",
)


def test_the_skill_says_what_the_step_does(launch_repository, tmp_path):
    text = (_SCRIPTS.parents[1] / "ucg-resolve" / "SKILL.md").read_text(encoding="utf-8")
    sections = re.findall(r"^### [^\n]*`tip-ruling`\n(.*?)(?=^#)", text, re.MULTILINE | re.DOTALL)
    assert len(sections) == 1, f"the skill has {len(sections)} sections on the tip ruling"
    [section] = sections
    points = re.findall(r"^- (.*?)(?=^- |^$)", section, re.MULTILINE | re.DOTALL)
    assert tuple(" ".join(point.split()) for point in points) == _SAID
    assert set(re.findall(r"`([a-z]+(?:-[a-z]+)+)`", section)) == {_RULING, _KIND}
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
