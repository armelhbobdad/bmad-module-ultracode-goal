#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for what a story start makes of the moves UCG's own scripts record and of the close of an Epic, and for the Epic
branches it judges: every one the segment's tip record gives a commit for, whatever is checked out.

- `test_creation_entry_explains`: a branch `run_launch.py` made stands where its creation entry says.
  `test_delete_recreate_red` and `test_deleted_and_made_again_after_a_ruling`: one deleted and made again, by the launch
  and by hand, with a start between and with none; one deletion is one incident.
  `test_made_again_by_hand_with_no_start_between`: what no start sees.
- `test_epic_branch_deleted_red`: an Epic branch deleted with no close of its Epic to explain it, and the closes that
  do not. `test_epic_branch_deleted_twin`: the same deletions on a kernel whose test of a deletion is turned off.
  `test_epic_branch_deleted_names_exit`: the words of the RED, and the way out taken.
  `test_auto_delete_on_merge_red`: the remote merges the branch and deletes it.
  `test_deleted_seen_from_another_checkout`: the same from a checkout on no Epic branch.
- `test_delete_after_epic_close_passes`: what a close explains, and
  `test_a_close_that_explains_nothing` and `test_a_close_log_that_does_not_read` what it does not.
  `test_a_close_where_no_entry_gave_a_commit`: nothing it could come after.
  `test_the_remotes_copy_of_an_epic_taken_up_again`: a story of a closed Epic, started again.
  `test_a_close_explains_no_move_of_a_protected_branch`: the one kind of branch it never speaks for.
- `test_detached_head_not_ref_write`: a gate's worktree and another whose HEAD moves on no branch.
- `test_remediation_moves_accepted_tip` and `test_moves_beside_a_remediation_commit`: a remediation commit explains its
  own step alone, a merge among them, on the branch and on the remote's copy; and the tests below them, what such a
  commit does not explain.
- `test_epic_remote_tracking_rewrite_red`: the remote's copy of an Epic branch, checked out or not.
- `test_two_epic_branches_interleaved`: two runs, each in a checkout of its own, whose starts take turns.
- `test_a_ruling_after_an_entry`, `test_a_step_waits_for_a_start_that_can_judge_it` and
  `test_what_a_start_told_beside_what_it_could_not_judge`: the steps no start has judged yet, and those one has.
  `test_a_deleted_branch_put_back_is_accepted_where_it_stands`: another way out than accepting that a branch is gone.
- `test_entries_of_another_shape`, `test_a_creation_entry_of_a_protected_branch`, `test_the_tips_an_entry_holds`,
  `test_a_start_on_a_protected_branch_gives_the_commit_it_found` and `test_a_repeated_fix_round_of_the_second_run`: what
  the record holds, and what a start reads there.
- `test_missing_record_red`: a tip record that is lost, each way it can be, is one RED at every start until a ruling writes
  it anew, whatever the count of failed rounds, an open escalation or a close says; and what is not lost.
  `test_missing_record_first_story_start_red`: the same at the first start of a segment. `test_missing_record_twin`: the same
  on a kernel that takes such a record for an empty one. `test_missing_record_names_exit`: the words, and the way out taken.
  `test_a_record_that_goes_while_a_start_runs` and `test_a_close_before_the_ruling_explains_no_later_move`: beside it.
- `test_holds_every_story_start` and `test_program_keys_recorded_never_red`: the tips of each start, and the git keys whose
  value is a program, in the entries of the starts.
- `test_two_epics_from_end_to_end`: launch, remediation commit, stories, close and deletion, twice, with no RED.

A case whose id starts with `seeded` runs the check of its test on a violation or on a changed copy of the kernel, and
passes only where the check fires. `_Epics` is the repository of `test_tip_detector.py` with what two Epics need to run
and to close. Each story start, launch, remediation commit, close and ruling is a call of a stand-in session through the
guard the launch armed, and each other move is made with git.

What the kernel adds for these tests is read inside them alone. Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import copy
import json
import os
import shutil
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from launched_run import _EPIC, _FIRST, _SCRIPTS, _SECOND, _THIRD, _append, _Driven, _git_helper, _records
from test_epic_close import _Closable
from test_pin_check import _ESCALATE_FIRST, _Seen
from test_resolve_write import _by_hand, _declaration, _launches, _write
from test_tip_detector import (
    _APPEARED,
    _CHECK,
    _EPIC_BRANCH,
    _EPIC_GONE,
    _EPIC_REF,
    _EVERY_MOVE_EXPLAINED,
    _FIRST_SIGHT_IS_A_MOVE,
    _GONE,
    _LOST,
    _LOST_KIND,
    _MADE_AGAIN,
    _MAIN,
    _MERGED,
    _NO_MOVE_EXPLAINED,
    _NO_OPENING,
    _NO_REMOTE,
    _REWRITTEN,
    _THERE_EPIC,
    _THERE_MAIN,
    _a_bad_line,
    _a_folder,
    _a_pipe,
    _cannot_compare,
    _check,
    _checked,
    _closed,
    _damaged,
    _failing_git,
    _git_again,
    _git_in_place,
    _incident,
    _incidents_of,
    _is_lost,
    _is_red,
    _kernel,
    _left_as_it_is,
    _line,
    _Moved,
    _of_a_newer_release,
    _quiet,
    _reason,
    _reason_untold,
    _record_check,
    _record_read,
    _no_script_waits_at_a_pipe,  # noqa: F401  (the fixture of that file, for each case here too)
    _ruling,
    _tips_kept,
    _tips_now,
    _told,
)
from test_tip_ruling import _RULING, _WORDS, _first_start, _ruled, _written_anew

_LATER_EPIC = "62"
_LATER = f"ultracode/epic-{_LATER_EPIC}"
_LATER_REF, _THERE_LATER = f"refs/heads/{_LATER}", f"refs/remotes/origin/{_LATER}"
_LATER_FIRST, _LATER_SECOND = "62-1-sample-story", "62-2-sample-story"
# One whose key names no Epic: it is started on whichever Epic branch is checked out.
_NO_EPICS = "sample-story"
# The sessions of a run beside the one each call has of itself: of the later Epic's run, of a second run of an Epic, and
# one that belongs to no run, which no story start keeps from a remediation commit.
_LATER_RUN, _NEXT_RUN, _IN_NO_RUN = "sample-later-run", "sample-next-run", "sample-session-of-no-run"
# And the one the operator answers in, which has no story open.
_ANSWERS = {"session_id": "sample-session-of-the-operator"}
# The deletion test, turned off alone.
_NO_DELETION_TEST = ("return _DELETED", "return None")


class _Epics(_Moved):
    """The repository of `test_tip_detector.py` with what two Epics need to run and to close: two tracked files a
    remediation commit takes, the folders a gate leaves its files in, and each story of both done in the sprint file and
    passed at its gate. `values` go over the run values the segment launch records."""

    of_epic, made, gate, assess, swept = _Driven.of_epic, _Driven.made, _Driven.gate, _Driven.assess, _Driven.swept
    close, remediate, closes = _Closable.close, _Closable.remediate, _Closable.closes

    def __init__(self, fixture, tmp_path: Path, scripts: Path = _SCRIPTS, *, values: dict | None = None, **options):
        self.assessments = fixture.repo / "_bmad-output" / "test-artifacts"
        self.trace, self.impl = self.assessments / "traceability", fixture.repo / "_bmad-output" / "implementation-artifacts"
        for name in ("sample.txt", "sample-other.txt"):
            (fixture.repo / name).write_text("as it was\n", encoding="utf-8")
            _git_helper().git(fixture.repo, "add", name)
        _git_helper().git(fixture.repo, "commit", "-q", "-m", "Sample files")
        folders = {"trace_output_dir": str(self.trace), "test_artifacts": str(self.assessments), "implementation_artifacts": str(self.impl)}
        super().__init__(fixture, tmp_path, scripts, values={**folders, **(values or {})}, **options)
        rows = []
        for epic, stories in ((_EPIC, (_FIRST, _SECOND, _THIRD)), (_LATER_EPIC, (_LATER_FIRST, _LATER_SECOND))):
            rows += [f"  epic-{epic}: in-progress\n", *(f"  {story}: done\n" for story in stories)]
            for story in stories:
                self.gate(story, "PASS")
                self.assess(story)
                self.swept(story)
        (self.impl / "sprint-status.yaml").write_text(f"development_status:\n{''.join(rows)}", encoding="utf-8")
        self.close_file = self.state_root / "logs" / "epic-close.jsonl"
        self.running = "sample-session"

    # The calls of a run.

    def launch(self, epic: str = _EPIC, *more: str, session: str = "sample-session") -> dict:
        """A launch of the Epic `epic` in the session `session`; what it printed of the Epic's branch."""
        [printed] = self.made(self.call(self.of_epic(epic, *more), session_id=session))
        self.running = session
        return printed["epic_branch"]

    def story_start(self, *more: str, **changed) -> _Seen:
        """A start in the session that launched last, where no other is given: its launch closed the run before it, whose
        process is gone, and a closed run starts no story."""
        return super().story_start(*more, **{"session_id": self.running, **changed})

    def remediated(self, text: str = "Sample setup", session: str = _IN_NO_RUN) -> tuple[str, str]:
        """A remediation commit of a file that holds `text` now, and of the merge in progress where there is one: the commit
        its branch left, and the one it is at."""
        [told] = self.made(self.remediate(text, session_id=session))
        assert told["committed"] is True and self.entries()[-1]["entry"] == "remediation"
        return told["old_tip"], told["new_tip"]

    def closed(self, session: str = "sample-session") -> dict:
        """The close of the Epic of the run of `session`, in a later second than the latest entry of the tip record; its
        record."""
        _after(self.entries()[-1]["written_at"])
        held = len(self.closes())
        [told] = self.made(self.close(session_id=session))
        assert told["epic_close"]["closed"] is True and len(self.closes()) == held + 1, told
        return self.closes()[-1]

    # The moves, and the record.

    def merging(self, words: str = "Sample side work") -> str:
        """A merge of a commit of another line begun on the branch checked out and not committed; that commit."""
        side = self.commit_on("HEAD", words=words)
        self.git("merge", "-q", "--no-ff", "--no-commit", side)
        return side

    def delete(self, ref: str, at: int = -1) -> dict:
        """The Epic branch `ref`, the full name of a local one, deleted; its incident, from the entry `at`."""
        given, old = self.sha256(at), self.at(ref)
        self.git("branch", "-D", ref.removeprefix("refs/heads/"))
        assert self.at(ref) is None
        return _incident(ref, old, None, given, _EPIC_GONE)

    def amended(self) -> str:
        """The latest commit of the branch checked out written again; its id."""
        self.git("commit", "-q", "--amend", "--allow-empty", "-m", f"Sample work, written again after {self.at('HEAD')}")
        return self.at("HEAD")

    def without(self, at: int) -> None:
        """The tip record with its entry `at` left out."""
        entries = self.entries()
        del entries[at]
        self.tip_file.write_text("".join(_line(entry) for entry in entries), encoding="utf-8")

    def edit_close(self, change) -> None:
        """The latest entry of the Epic-close log as `change` leaves it."""
        *held, last = self.closes()
        change(last)
        self.close_file.write_text("".join(_line(entry) for entry in (*held, last)), encoding="utf-8")

    def beside(self, branch: str) -> "_Epics":
        """The same repository from a second checkout, on the new branch `branch`, armed as the first one is."""
        other = copy.copy(self)
        # A session starts in the main checkout, where the slots of its calls are looked up.
        other.repo, other.session = self.tmp_path / "sample-second-checkout", self.session
        self.git("worktree", "add", "-q", "-b", branch, str(other.repo), "main")
        shutil.copy(self.repo / ".claude" / "settings.local.json", other.repo / ".claude" / "settings.local.json")
        return other


def _after(written_at: str) -> None:
    """Wait, by the clock, until the second `written_at` names is over."""
    over = datetime.fromisoformat(written_at) + timedelta(seconds=1)
    while datetime.now(timezone.utc) < over:
        time.sleep(0.01)


def _accepted(pinned: _Epics, *accepted: tuple[str, str | None]) -> dict:
    """The operator's ruling on each ref at the commit beside it, which must be recorded; its record."""
    done = _ruled(pinned, _ruling(*accepted), **_ANSWERS)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)[_RULING]


def _reads(seen, pinned: _Epics) -> tuple[int, list[str], list]:
    """The exit code of a start, the checks it failed, and the REDs its entry holds."""
    return seen.code, seen.failing, pinned.starts()[-1]["reds"]


# ---------------------------------------------------------------------------
# The creation entry
# ---------------------------------------------------------------------------


def _made_and_started(pinned: _Epics, epic: str, *, dropped: bool = False) -> None:
    """The check of the test: the launch of the Epic `epic` makes its branch and records it, and the first start there is
    armed, with no RED. With `dropped`, the entry that says so is taken out of the record between the two."""
    branch = f"ultracode/epic-{epic}"
    made = pinned.launch(epic)
    entry = pinned.entries()[-1]
    assert (made["created"], entry["entry"], entry["epic_branch"]) == (True, "branch-creation", {"name": branch, "tip": made["tip"]})
    if dropped:
        pinned.without(-1)
    seen = pinned.story_start(story=f"{epic}-1-sample-story")
    _quiet(seen, pinned, *(() if branch == _EPIC_BRANCH else (branch,)))


_CREATED = {
    # On the kernel as it is, and on one that takes the first sight of an Epic branch for a move, where the entry alone
    # explains it.
    "as-the-launch-made-it": (_EPIC, False),
    "explained-by-the-entry-alone": (_EPIC, True),
    "a-later-epics-branch-explained-by-the-entry-alone": (_LATER_EPIC, True),
}


@pytest.mark.parametrize("case", [*_CREATED, "written-again-before-the-first-start", "seeded-the-entry-left-out"])
def test_creation_entry_explains(case, launch_repository, tmp_path):
    if case in _CREATED:
        epic, strict = _CREATED[case]
        scripts = _kernel(tmp_path, _FIRST_SIGHT_IS_A_MOVE) if strict else _SCRIPTS
        _made_and_started(_Epics(launch_repository, tmp_path, scripts, branch=False), epic)
        return
    if case.startswith("seeded"):
        pinned = _Epics(launch_repository, tmp_path, _kernel(tmp_path, _FIRST_SIGHT_IS_A_MOVE), branch=False)
        with pytest.raises(AssertionError):
            _made_and_started(pinned, _EPIC, dropped=True)
        assert [red["check"] for red in pinned.starts()[-1]["reds"]] == [_CHECK]
        return
    # The entry is what the first start judges from.
    pinned = _Epics(launch_repository, tmp_path, branch=False)
    made, given = pinned.launch(), pinned.sha256()
    incident = _incident(_EPIC_REF, made["tip"], pinned.amended(), given, _REWRITTEN)
    _is_red(pinned.story_start(), pinned, incident)


# How a branch is made again, at which commit, whether a start stands between that and its deletion, and of which Epic.
_AGAIN = {
    "by-the-launch-at-the-same-commit": ("launch", "same", False, _EPIC),
    "by-the-launch-at-another-commit": ("launch", "another", False, _EPIC),
    "by-the-launch-on-top-of-it": ("launch", "on-top", False, _EPIC),
    "by-the-launch-at-the-same-commit-after-a-start": ("launch", "same", True, _EPIC),
    "by-the-launch-at-another-commit-after-a-start": ("launch", "another", True, _EPIC),
    "by-hand-at-the-same-commit-after-a-start": ("hand", "same", True, _EPIC),
    "by-hand-at-another-commit": ("hand", "another", False, _EPIC),
    "by-hand-at-another-commit-after-a-start": ("hand", "another", True, _EPIC),
    "a-later-epics-branch-by-the-launch": ("launch", "same", False, _LATER_EPIC),
    "a-later-epics-branch-by-the-launch-after-a-start": ("launch", "another", True, _LATER_EPIC),
}


def _deleted_and_made_again(pinned: _Epics, how: str, where: str, between: bool, epic: str) -> tuple[list[dict], tuple[str, ...]]:
    """The branch of the Epic `epic`, which a start found, deleted and made again; the incidents the next start has to tell
    of, and the branches it reads beside those every start reads."""
    branch = f"ultracode/epic-{epic}"
    ref, more = f"refs/heads/{branch}", () if branch == _EPIC_BRANCH else (branch,)
    pinned.launch(epic)
    pinned.commit()
    _quiet(pinned.story_start(), pinned, *more)
    given, old = pinned.sha256(), pinned.at(ref)
    new = {"same": old, "another": pinned.commit_on("main", words="Sample work of another history"), "on-top": pinned.commit_on(old)}[where]
    pinned.git("checkout", "-q", "main")
    incidents = [pinned.delete(ref)] if between else []
    if between:
        # On a protected branch, so the check of the branch fails beside it.
        seen = pinned.story_start()
        assert (seen.failing, _told(seen)) == (["branch", _CHECK], [_reason(incidents[0])]), seen.out["reasons"]
    else:
        pinned.git("branch", "-D", branch)
    if how == "launch":
        assert pinned.launch(epic, "--base", new, session=_NEXT_RUN) == {"name": branch, "tip": new, "created": True}
        # The start that saw it gone told of the deletion, and the entry says where the branch is now.
        return incidents or [_incident(ref, old, new, given, _MADE_AGAIN)], more
    pinned.git("checkout", "-q", "-b", branch, new)
    # By hand nothing says how the branch came where it is: at another commit that is a move of its own.
    return [*incidents, *([_incident(ref, old, new, given, _REWRITTEN)] if where == "another" else [])], more


def _told_of(pinned: _Epics, incidents: list[dict], more: tuple[str, ...]) -> None:
    """The check of the test: each start tells of `incidents`, and the segment counts those and no other."""
    for number in (2, 3):
        _is_red(pinned.story_start(story=pinned.story_here(number)), pinned, *incidents, more=more)
        assert _incidents_of(pinned) == incidents


@pytest.mark.parametrize("case", [*_AGAIN, "before-the-first-start", "seeded-every-move-explained"])
def test_delete_recreate_red(case, launch_repository, tmp_path):
    if case == "before-the-first-start":
        pinned = _Epics(launch_repository, tmp_path, branch=False)
        made, given = pinned.launch(), pinned.sha256()
        pinned.git("checkout", "-q", "main")
        pinned.git("branch", "-D", _EPIC_BRANCH)
        assert pinned.launch(session=_NEXT_RUN) == made
        _told_of(pinned, [_incident(_EPIC_REF, made["tip"], made["tip"], given, _MADE_AGAIN)], ())
        return
    if case.startswith("seeded"):
        pinned = _Epics(launch_repository, tmp_path, _kernel(tmp_path, _EVERY_MOVE_EXPLAINED), branch=False)
        incidents, more = _deleted_and_made_again(pinned, *_AGAIN["by-hand-at-another-commit"])
        with pytest.raises(AssertionError):
            _told_of(pinned, incidents, more)
        assert pinned.starts()[-1]["reds"] == []
        return
    pinned = _Epics(launch_repository, tmp_path, branch=False)
    _told_of(pinned, *_deleted_and_made_again(pinned, *_AGAIN[case]))


def test_deleted_and_made_again_after_a_ruling(launch_repository, tmp_path):
    """The ruling accepted the branch at a commit, so the record last shows it there: a deletion since is one of its own."""
    pinned = _Epics(launch_repository, tmp_path)
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    first = _incident(_EPIC_REF, old, pinned.amended(), given, _REWRITTEN)
    _is_red(pinned.story_start(), pinned, first)
    _accepted(pinned, (_EPIC_REF, first["to"]))
    pinned.git("checkout", "-q", "main")
    pinned.git("branch", "-D", _EPIC_BRANCH)
    new = pinned.launch(session=_NEXT_RUN)["tip"]
    second = _incident(_EPIC_REF, first["to"], new, pinned.sha256(path=pinned.rulings_file), _MADE_AGAIN)
    _is_red(pinned.story_start(), pinned, second)
    assert _incidents_of(pinned) == [first, second]


@pytest.mark.parametrize("where", ["at-the-same-commit", "on-top-of-it"])
def test_made_again_by_hand_with_no_start_between(where, launch_repository, tmp_path):
    """The known limit: a branch deleted and made again by hand where it stood, or further on, leaves nothing to see."""
    pinned = _Epics(launch_repository, tmp_path)
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    old = pinned.at(_EPIC_REF)
    elsewhere = pinned.commit_on("main", words="Sample work of another history")
    for new, told in ((old if where == "at-the-same-commit" else pinned.commit_on(old), False), (elsewhere, True)):
        given, stood = pinned.sha256(), pinned.at(_EPIC_REF)
        pinned.git("checkout", "-q", "main")
        pinned.git("branch", "-D", _EPIC_BRANCH)
        pinned.git("checkout", "-q", "-b", _EPIC_BRANCH, new)
        seen = pinned.story_start()
        # The second time it is made on another history, which the same check sees.
        _is_red(seen, pinned, _incident(_EPIC_REF, stood, new, given, _REWRITTEN)) if told else _quiet(seen, pinned)


# ---------------------------------------------------------------------------
# An Epic branch deleted with no close of its Epic
# ---------------------------------------------------------------------------


def _on_the_later_branch(pinned: _Epics) -> None:
    """A branch for the later Epic, made by hand, which the record does not hold, checked out."""
    pinned.git("checkout", "-q", "-b", _LATER, "main")


def _the_segments_epic(pinned: _Epics) -> dict:
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    _on_the_later_branch(pinned)
    return pinned.delete(_EPIC_REF)


def _a_later_epic(pinned: _Epics) -> dict:
    _on_the_later_branch(pinned)
    pinned.commit()
    _quiet(pinned.story_start(story=_LATER_FIRST), pinned, _LATER)
    pinned.git("checkout", "-q", _EPIC_BRANCH)
    return pinned.delete(_LATER_REF)


def _a_branch_a_launch_made(pinned: _Epics) -> dict:
    pinned.launch(_LATER_EPIC)
    pinned.git("checkout", "-q", _EPIC_BRANCH)
    return pinned.delete(_LATER_REF)


def _a_branch_of_a_remediation_commit(pinned: _Epics) -> dict:
    _on_the_later_branch(pinned)
    pinned.remediated()
    pinned.git("checkout", "-q", _EPIC_BRANCH)
    return pinned.delete(_LATER_REF)


def _after_a_close_of_another_epic(pinned: _Epics) -> dict:
    pinned.launch()
    _on_the_later_branch(pinned)
    _quiet(pinned.story_start(story=_LATER_FIRST), pinned, _LATER)
    given = len(pinned.entries()) - 1
    pinned.git("checkout", "-q", _EPIC_BRANCH)
    _quiet(pinned.story_start(), pinned, _LATER)
    assert pinned.closed()["epic"] == _EPIC
    return pinned.delete(_LATER_REF, at=given)


def _after_an_older_close(pinned: _Epics) -> dict:
    """The close explains the first deletion, and not that of the branch a second run of the Epic made after it, though it
    came after each start of a story of the Epic."""
    pinned.launch()
    pinned.commit()
    for story in (_FIRST, _SECOND):
        _quiet(pinned.story_start(story=story), pinned)
    close = pinned.closed()
    pinned.git("checkout", "-q", "main")
    pinned.git("branch", "-D", _EPIC_BRANCH)
    _after(close["written_at"])
    assert pinned.launch(session=_NEXT_RUN)["created"] is True
    _on_the_later_branch(pinned)
    return pinned.delete(_EPIC_REF)


def _after_a_close_in_the_second_of_the_start(pinned: _Epics) -> dict:
    pinned.launch()
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    pinned.closed()
    pinned.edit_close(lambda close: close.update(written_at=pinned.starts()[-1]["written_at"]))
    _on_the_later_branch(pinned)
    # The close wrote the entry of the end of the run after the start.
    return pinned.delete(_EPIC_REF, at=pinned.entries().index(pinned.starts()[-1]))


def _after_a_start_that_follows_the_close(pinned: _Epics) -> dict:
    """A second run goes on with the branch after the close: that start gives its commit, and no longer the creation entry,
    which the close came after."""
    pinned.git("checkout", "-q", "main")
    pinned.git("branch", "-D", _EPIC_BRANCH)
    assert pinned.launch()["created"] is True
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    _after(pinned.closed()["written_at"])
    assert pinned.launch(session=_NEXT_RUN)["created"] is False
    _quiet(pinned.story_start(story=_SECOND, session_id=_NEXT_RUN), pinned)
    _on_the_later_branch(pinned)
    return pinned.delete(_EPIC_REF)


def _a_run_to_its_close(pinned: _Epics) -> None:
    """A launch makes the branch, a story of its Epic is started there, and the Epic is closed, a second ago or more: that
    start is the latest entry before the close to give a commit, and the creation entry the first."""
    pinned.git("checkout", "-q", "main")
    pinned.git("branch", "-D", _EPIC_BRANCH)
    assert pinned.launch()["created"] is True
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    _after(pinned.closed()["written_at"])


def _after_a_second_creation_that_follows_the_close(pinned: _Epics) -> dict:
    """The close explains that the branch the first run left was deleted, and nothing of the one the second run made."""
    _a_run_to_its_close(pinned)
    pinned.git("checkout", "-q", "main")
    pinned.git("branch", "-D", _EPIC_BRANCH)
    assert pinned.launch(session=_NEXT_RUN)["created"] is True and pinned.entries()[-1]["entry"] == "branch-creation"
    _on_the_later_branch(pinned)
    return pinned.delete(_EPIC_REF)


def _after_a_remediation_commit_that_follows_the_close(pinned: _Epics) -> dict:
    """The second run goes on with the branch the first one left, and makes a remediation commit there first."""
    _a_run_to_its_close(pinned)
    assert pinned.launch(session=_NEXT_RUN)["created"] is False
    pinned.remediated(session=_NEXT_RUN)
    _on_the_later_branch(pinned)
    return pinned.delete(_EPIC_REF)


# Each deletion made from the branch of another Epic, whose own check passes.
_DELETIONS = {
    "the-segments-epic-branch": _the_segments_epic,
    "a-later-epics-branch": _a_later_epic,
    "a-branch-its-creation-entry-alone-tells-of": _a_branch_a_launch_made,
    "a-branch-its-remediation-entry-alone-tells-of": _a_branch_of_a_remediation_commit,
    "after-a-close-of-another-epic": _after_a_close_of_another_epic,
    "after-an-older-close": _after_an_older_close,
    "after-a-close-in-the-second-of-the-start": _after_a_close_in_the_second_of_the_start,
    "after-a-start-that-follows-the-close": _after_a_start_that_follows_the_close,
    "after-a-second-creation-that-follows-the-close": _after_a_second_creation_that_follows_the_close,
    "after-a-remediation-commit-that-follows-the-close": _after_a_remediation_commit_that_follows_the_close,
}


def _the_deletion_is_told(seen, pinned: _Epics, incident: dict) -> None:
    """The check of the test: the start `seen`, the first after the deletion, is RED for it alone, and its entry holds it."""
    _is_red(seen, pinned, incident, more=(_LATER,), moved=(incident["ref"],))
    assert _incidents_of(pinned) == [incident]


@pytest.mark.parametrize("case", list(_DELETIONS))
def test_epic_branch_deleted_red(case, launch_repository, tmp_path):
    pinned = _Epics(launch_repository, tmp_path)
    incident = _DELETIONS[case](pinned)
    _the_deletion_is_told(pinned.story_start(), pinned, incident)
    # And the start after it, which finds no second one.
    _is_red(pinned.story_start(story=pinned.story_here(2)), pinned, incident, more=(_LATER,))
    assert _incidents_of(pinned) == [incident]


@pytest.mark.parametrize("case", list(_DELETIONS))
def test_epic_branch_deleted_twin(case, launch_repository, tmp_path):
    pinned = _Epics(launch_repository, tmp_path, _kernel(tmp_path, _NO_DELETION_TEST))
    incident = _DELETIONS[case](pinned)
    seen = pinned.story_start()
    # The deletion passes, and what the test of the row asks for fails.
    _quiet(seen, pinned, _LATER)
    with pytest.raises(AssertionError):
        _the_deletion_is_told(seen, pinned, incident)
    # That test is turned off alone: a rewrite is a RED still.
    pinned.commit()
    _quiet(pinned.story_start(), pinned, _LATER)
    given, old = pinned.sha256(), pinned.at("HEAD")
    rewrite = _incident(f"refs/heads/{pinned.on()[0]}", old, pinned.amended(), given, _REWRITTEN)
    _is_red(pinned.story_start(), pinned, rewrite, more=(_LATER,))


@pytest.mark.parametrize("case", ["deleted", "deleted-and-created-again"])
def test_epic_branch_deleted_names_exit(case, launch_repository, tmp_path):
    pinned = _Epics(launch_repository, tmp_path, branch=False)
    pinned.launch()
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    pinned.git("checkout", "-q", "main")
    if case == "deleted":
        incident, more = pinned.delete(_EPIC_REF), (_LATER,)
        _on_the_later_branch(pinned)
        opens = f"moved from {old} to none: it is gone, and UCG has recorded no close of its Epic since"
    else:
        pinned.git("branch", "-D", _EPIC_BRANCH)
        new, more = pinned.launch(session=_NEXT_RUN)["tip"], ()
        incident = _incident(_EPIC_REF, old, new, given, _MADE_AGAIN)
        opens = f"moved from {old} to {new}: it was deleted and created again, and UCG has recorded no close of its Epic since"
    seen = pinned.story_start()
    [said] = seen.out["reasons"]
    assert said == _reason(incident)
    # What the RED names, apart from the words the helpers spell a whole reason with.
    assert f"the branch {_EPIC_BRANCH}, {_EPIC_REF}, {opens}: a deletion does not stop a run, Ctrl-C does. " in said, said
    assert "Way out: a tip ruling in `/ucg-resolve`, " in said and "It counts as one integrity incident of the segment, and stays counted." in said
    # The way out, taken.
    _accepted(pinned, (_EPIC_REF, pinned.at(_EPIC_REF)))
    for number in (2, 3):
        _quiet(pinned.story_start(story=pinned.story_here(number)), pinned, *more)
        assert _incidents_of(pinned) == [incident]


def _merged_and_deleted_there(pinned: _Epics) -> None:
    """The remote merges the Epic branch into `main` and deletes it, as a code host does of itself on a merge."""
    git, clone = _git_helper().git, pinned.elsewhere_clone
    git(clone, "fetch", "-q", "origin")
    git(clone, "checkout", "-q", "-B", "main", "origin/main")
    git(clone, "merge", "-q", "--no-ff", "-m", "Sample merge of the Epic", f"origin/{_EPIC_BRANCH}")
    git(clone, "push", "-q", "origin", "main", f":{_EPIC_REF}")


@pytest.mark.parametrize("case", ["the-local-branch-still-there", "the-local-branch-gone-too"])
def test_auto_delete_on_merge_red(case, launch_repository, tmp_path):
    pinned = _Epics(launch_repository, tmp_path, remote="origin")
    pinned.commit()
    pinned.git("push", "-q", "origin", _EPIC_BRANCH)
    _quiet(pinned.story_start(), pinned)
    given, old, main = pinned.sha256(), pinned.at(_THERE_EPIC), pinned.at(_THERE_MAIN)
    assert None not in (old, main)
    incidents, more = [], ()
    if case == "the-local-branch-gone-too":
        _on_the_later_branch(pinned)
        incidents, more = [pinned.delete(_EPIC_REF)], (_LATER,)
    _merged_and_deleted_there(pinned)
    pinned.fetch("--prune")
    assert pinned.at(_THERE_EPIC) is None
    # The merge moved the remote's `main` too, which is a protected branch: the code host has it where the copy is now.
    assert pinned.at(_THERE_MAIN) == pinned.there() != main
    incidents.append(_incident(_THERE_EPIC, old, None, given, _EPIC_GONE))
    _is_red(pinned.story_start(), pinned, *incidents, more=more, moved=(_EPIC_REF, _THERE_EPIC) if more else ())
    assert _incidents_of(pinned) == incidents
    _accepted(pinned, *((incident["ref"], pinned.at(incident["ref"])) for incident in incidents))
    assert _incidents_of(pinned) == incidents
    for number in (2, 3):
        _quiet(pinned.story_start(story=pinned.story_here(number)), pinned, *more)
        assert _incidents_of(pinned) == incidents


@pytest.mark.parametrize("where", ["a-protected-branch", "no-branch", "the-branch-that-is-gone"])
def test_deleted_seen_from_another_checkout(where, launch_repository, tmp_path):
    """The check of the branch fails beside it and hides nothing: that start judged the deletion, and the next one, made
    from an Epic branch, finds no second one."""
    pinned = _Epics(launch_repository, tmp_path)
    _on_the_later_branch(pinned)
    pinned.commit()
    _quiet(pinned.story_start(story=_LATER_FIRST), pinned, _LATER)
    given, old = pinned.sha256(), pinned.at(_LATER_REF)
    if where == "the-branch-that-is-gone":
        pinned.git("update-ref", "-d", _LATER_REF)
        incident = _incident(_LATER_REF, old, None, given, _EPIC_GONE)
    else:
        pinned.git("checkout", "-q", *(("main",) if where == "a-protected-branch" else ("--detach", "main")))
        incident = pinned.delete(_LATER_REF)
    seen = pinned.story_start(story=_FIRST)
    assert (seen.failing, _checked(seen)["found"], _told(seen)) == (["branch", _CHECK], [incident], [_reason(incident)]), seen.out["reasons"]
    assert pinned.starts()[-1]["tips"] == {_EPIC_BRANCH: pinned.at(_EPIC_REF), "main": pinned.at(_MAIN), "master": None, _LATER: None}
    pinned.git("symbolic-ref", "HEAD", _EPIC_REF)
    _is_red(pinned.story_start(), pinned, incident, more=(_LATER,))
    assert _incidents_of(pinned) == [incident]


# ---------------------------------------------------------------------------
# The close of an Epic
# ---------------------------------------------------------------------------


def _deleted(pinned: _Epics) -> tuple[str, ...]:
    _on_the_later_branch(pinned)
    pinned.git("branch", "-D", _EPIC_BRANCH)
    return (_LATER,)


def _deleted_there_too(pinned: _Epics) -> tuple[str, ...]:
    pinned.git("push", "-q", "origin", f":{_EPIC_REF}")
    assert pinned.at(_THERE_EPIC) is None
    return _deleted(pinned)


def _deleted_and_made_again_by_the_launch(pinned: _Epics) -> tuple[str, ...]:
    pinned.git("checkout", "-q", "main")
    pinned.git("branch", "-D", _EPIC_BRANCH)
    assert pinned.launch(session=_NEXT_RUN)["created"] is True
    return ()


def _deleted_and_made_again_by_hand(pinned: _Epics) -> tuple[str, ...]:
    pinned.git("checkout", "-q", "main")
    pinned.git("branch", "-D", _EPIC_BRANCH)
    pinned.git("checkout", "-q", "-b", _EPIC_BRANCH)
    return ()


def _written_again(pinned: _Epics) -> tuple[str, ...]:
    pinned.amended()
    pinned.git("push", "-q", "--force", "origin", _EPIC_BRANCH)
    return ()


def _deleted_after_a_start_of_the_next_run(pinned: _Epics) -> tuple[str, ...]:
    """That start judges the branch, and does not record it anew after the close."""
    pinned.launch(_LATER_EPIC, session=_LATER_RUN)
    _quiet(pinned.story_start(story=_LATER_FIRST, session_id=_LATER_RUN), pinned, _LATER)
    pinned.git("branch", "-D", _EPIC_BRANCH)
    return (_LATER,)


def _started_for_the_later_epic(pinned: _Epics) -> None:
    """A start of the later Epic's first story, in a later second than the close and not on that Epic's branch: it is RED for
    the branch alone, and gives no commit of the closed Epic's."""
    _after(pinned.closes()[-1]["written_at"])
    seen = pinned.story_start(story=_LATER_FIRST)
    assert (seen.failing, _checked(seen)["found"]) == (["branch"], []), seen.out["reasons"]
    held = pinned.starts()[-1]
    assert held["story"] == _LATER_FIRST and not {_EPIC_BRANCH, _THERE_EPIC} & held["tips"].keys()


def _started_for_no_epic(pinned: _Epics, branch: str = _EPIC_BRANCH) -> None:
    """A start of a story whose key names no Epic, in a later second than the close, on the closed Epic's `branch`. It gives
    the commit of that branch, and is RED for nothing."""
    _after(pinned.closes()[-1]["written_at"])
    seen = pinned.story_start(story=_NO_EPICS)
    assert (seen.failing, _checked(seen)["found"]) == ([], []), seen.out["reasons"]
    held, there = pinned.starts()[-1]["tips"], f"refs/remotes/origin/{branch}"
    assert (held[branch], held[there]) == (pinned.at(f"refs/heads/{branch}"), pinned.at(there))


def _deleted_after_a_start_on_a_protected_branch(pinned: _Epics) -> tuple[str, ...]:
    pinned.git("checkout", "-q", "main")
    _started_for_the_later_epic(pinned)
    return _deleted(pinned)


def _deleted_after_a_start_on_no_branch(pinned: _Epics) -> tuple[str, ...]:
    pinned.git("checkout", "-q", "--detach")
    _started_for_the_later_epic(pinned)
    return _deleted(pinned)


def _deleted_after_a_start_made_on_it(pinned: _Epics) -> tuple[str, ...]:
    """The later Epic's first story is started with the closed Epic's branch still checked out."""
    _started_for_the_later_epic(pinned)
    return _deleted(pinned)


def _deleted_after_a_start_on_a_new_commit(pinned: _Epics) -> tuple[str, ...]:
    """The branch goes forward after the close, so that start gives a commit no entry before the close gave."""
    old = pinned.at(_EPIC_REF)
    assert pinned.commit("Sample work after the close") != old
    _started_for_no_epic(pinned)
    return _deleted(pinned)


def _deleted_there_too_after_a_start_on_a_new_commit(pinned: _Epics) -> tuple[str, ...]:
    pinned.commit("Sample work after the close")
    pinned.git("push", "-q", "origin", _EPIC_BRANCH)
    _started_for_no_epic(pinned)
    return _deleted_there_too(pinned)


_AFTER_THE_CLOSE = {
    "deleted": _deleted,
    "deleted-with-the-remotes-copy": _deleted_there_too,
    "deleted-and-made-again-by-the-launch": _deleted_and_made_again_by_the_launch,
    "deleted-and-made-again-by-hand": _deleted_and_made_again_by_hand,
    "written-again": _written_again,
    "deleted-after-a-start-of-the-next-run": _deleted_after_a_start_of_the_next_run,
    "deleted-after-a-start-on-a-protected-branch": _deleted_after_a_start_on_a_protected_branch,
    "deleted-after-a-start-on-no-branch": _deleted_after_a_start_on_no_branch,
    "deleted-after-another-epics-start-made-on-it": _deleted_after_a_start_made_on_it,
    "deleted-after-a-start-of-no-epic-on-a-new-commit": _deleted_after_a_start_on_a_new_commit,
    "deleted-with-the-remotes-copy-after-a-start-of-no-epic": _deleted_there_too_after_a_start_on_a_new_commit,
}


def _run_to_its_close(pinned: _Epics) -> None:
    """A run of the segment's Epic from its launch to the close, its branch pushed."""
    pinned.launch()
    for story in (_FIRST, _SECOND):
        pinned.commit()
        pinned.git("push", "-q", "origin", _EPIC_BRANCH)
        _quiet(pinned.story_start(story=story), pinned)
    pinned.closed()


def _ruled_after_the_close(pinned: _Epics, *, between: bool = False) -> tuple[list[dict], tuple[str, ...]]:
    """A rewrite a start of the run found, accepted once the run has ended and its Epic is closed. The ruling stands after the
    entry of that end, or with `between` after a start of the next run, and accepts what the start before the close found."""
    pinned.launch()
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    incidents = [_incident(_EPIC_REF, old, pinned.amended(), given, _REWRITTEN)]
    _is_red(pinned.story_start(), pinned, *incidents)
    close = pinned.closed()
    # The one call that writes both can end the run and close the Epic in one second.
    pinned.edit_close(lambda close: close.update(written_at=pinned.entries()[-1]["written_at"]))
    _after(close["written_at"])
    if between:
        pinned.launch(_LATER_EPIC, session=_LATER_RUN)
        _is_red(pinned.story_start(story=_LATER_FIRST, session_id=_LATER_RUN), pinned, *incidents, more=(_LATER,))
    ruling = _accepted(pinned, (_EPIC_REF, incidents[0]["to"]))
    kinds = [entry["entry"] for entry in pinned.entries()]
    assert ruling["after_sha256"] == pinned.sha256() and kinds[-1] == ("story-start" if between else "closing"), kinds
    if not between:
        return incidents, _deleted(pinned)
    pinned.git("branch", "-D", _EPIC_BRANCH)
    return incidents, (_LATER,)


def _closed_after_a_start_of_no_epic_alone(pinned: _Epics) -> tuple[list[dict], tuple[str, ...]]:
    """The one entry that gives a commit of the branch is a start of a story whose key names no Epic, and the close comes
    after it."""
    pinned.git("checkout", "-q", "-b", _EPIC_BRANCH)
    assert pinned.launch()["created"] is False
    _quiet(pinned.story_start(story=_NO_EPICS), pinned)
    pinned.closed()
    return [], _deleted(pinned)


def _closed_with_no_start_of_its_own(pinned: _Epics, started=_started_for_the_later_epic, *, named: bool = True) -> tuple[list[dict], tuple[str, ...]]:
    """The creation entry alone gives a commit of the branch before the close, as where the Epic's stories were started in an
    earlier segment. After it comes the start `started`, whose entry a hand takes the story out of where it is not `named`."""
    pinned.launch()
    pinned.commit()
    pinned.git("push", "-q", "origin", _EPIC_BRANCH)
    pinned.closed()
    started(pinned)
    if not named:
        pinned.edit(lambda entry: entry.pop("story"), at=-1)
    return [], _deleted(pinned)


def _closed_before_the_first_entry(pinned: _Epics) -> tuple[list[dict], tuple[str, ...]]:
    """A start of a story whose key names no Epic is the first entry to give a commit of the branch, after the close of its
    Epic."""
    pinned.git("checkout", "-q", "-b", _EPIC_BRANCH)
    _quiet(pinned.story_start(), pinned)
    _on_the_later_branch(pinned)
    assert pinned.launch(_LATER_EPIC, session=_LATER_RUN)["created"] is False
    close = pinned.closed(_LATER_RUN)
    assert close["epic"] == _LATER_EPIC
    _started_for_no_epic(pinned, _LATER)
    pinned.git("checkout", "-q", _EPIC_BRANCH)
    pinned.git("branch", "-D", _LATER)
    return [], (_LATER,)


def _first_pushed_after_the_last_start(pinned: _Epics) -> tuple[list[dict], tuple[str, ...]]:
    """No start of the run saw the remote's copy: the branch is pushed once the last one is made, and a start of no Epic's
    story, after the close, is the first entry to give a commit of that copy."""
    pinned.launch()
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    pinned.git("push", "-q", "origin", _EPIC_BRANCH)
    pinned.closed()
    assert all(entry.get("tips", {}).get(_THERE_EPIC) is None for entry in pinned.entries())
    _started_for_no_epic(pinned)
    return [], _deleted_there_too(pinned)


def _closed_in_the_segment_before(pinned: _Epics) -> tuple[list[dict], tuple[str, ...]]:
    """The next segment is launched for the next Epic, and a start of no Epic's story made with the closed one's branch still
    checked out."""
    _run_to_its_close(pinned)
    _a_new_segment(pinned, _LATER_EPIC)
    assert _EPIC_BRANCH not in json.dumps(pinned.entries())
    _started_for_no_epic(pinned)
    return [], _deleted_there_too(pinned)


_OTHER_CLOSES = {
    "deleted-after-a-close-from-before-the-first-entry": _closed_before_the_first_entry,
    "deleted-there-too-where-first-pushed-after-the-last-start": _first_pushed_after_the_last_start,
    "deleted-in-the-segment-after-the-close": _closed_in_the_segment_before,
    "deleted-after-a-ruling-given-after-the-close": _ruled_after_the_close,
    "deleted-after-a-ruling-given-after-a-start-of-the-next-run": lambda pinned: _ruled_after_the_close(pinned, between=True),
    "deleted-where-a-start-of-no-epic-alone-gave-the-commit": _closed_after_a_start_of_no_epic_alone,
    "deleted-after-another-epics-start-and-none-of-its-own": _closed_with_no_start_of_its_own,
    "deleted-after-a-start-of-a-story-that-names-no-epic": lambda pinned: _closed_with_no_start_of_its_own(pinned, _started_for_no_epic),
    "deleted-after-a-start-whose-entry-holds-no-story": lambda pinned: _closed_with_no_start_of_its_own(pinned, _started_for_no_epic, named=False),
}


@pytest.mark.parametrize("case", [*_AFTER_THE_CLOSE, *_OTHER_CLOSES])
def test_delete_after_epic_close_passes(case, launch_repository, tmp_path):
    pinned = _Epics(launch_repository, tmp_path, remote="origin", branch=False)
    if case in _AFTER_THE_CLOSE:
        _run_to_its_close(pinned)
        incidents, more = [], _AFTER_THE_CLOSE[case](pinned)
    else:
        incidents, more = _OTHER_CLOSES[case](pinned)
    for number in (3, 2):
        _quiet(pinned.story_start(story=pinned.story_here(number)), pinned, *more)
    assert _incidents_of(pinned) == incidents


def test_a_close_where_no_entry_gave_a_commit(launch_repository, tmp_path):
    """With no entry it could come after, a close explains nothing. The kernel as it is asks for no close there, so this runs
    on one that takes the first sight of an Epic branch for a move."""
    pinned = _Epics(launch_repository, tmp_path, _kernel(tmp_path, _FIRST_SIGHT_IS_A_MOVE), branch=False)
    pinned.launch()
    pinned.closed()
    pinned.without(1)
    assert [entry["entry"] for entry in pinned.entries()] == ["segment-open"]
    _is_red(pinned.story_start(), pinned, _incident(_EPIC_REF, None, pinned.at(_EPIC_REF), None, _APPEARED))


def test_the_remotes_copy_of_an_epic_taken_up_again(launch_repository, tmp_path):
    """A start of a story of the closed Epic itself: from there the close explains no move of the remote's copy either."""
    pinned = _Epics(launch_repository, tmp_path, remote="origin", branch=False)
    _run_to_its_close(pinned)
    _after(pinned.closes()[-1]["written_at"])
    assert pinned.launch(session=_NEXT_RUN)["created"] is False
    _quiet(pinned.story_start(story=_THIRD, session_id=_NEXT_RUN), pinned)
    incident = _incident(_THERE_EPIC, pinned.at(_THERE_EPIC), None, pinned.sha256(), _EPIC_GONE)
    pinned.git("push", "-q", "origin", f":{_EPIC_REF}")
    _is_red(pinned.story_start(story=_THIRD, session_id=_NEXT_RUN), pinned, incident)
    assert _incidents_of(pinned) == [incident]


@pytest.mark.parametrize("judges", [True, False], ids=["by-a-start-that-judges", "by-one-that-cannot"])
def test_a_closed_epic_taken_up_again(judges, launch_repository, tmp_path):
    """A start of a story of the closed Epic ends what the close explains, whether or not it could judge: a deletion after it
    is a RED."""
    pinned = _Epics(launch_repository, tmp_path, branch=False)
    pinned.launch()
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    _after(pinned.closed()["written_at"])
    assert pinned.launch(session=_NEXT_RUN)["created"] is False
    if judges:
        _quiet(pinned.story_start(story=_THIRD, session_id=_NEXT_RUN), pinned)
        given = pinned.sha256()
    else:
        further = pinned.commit()
        assert _checked(_uncompared_start(pinned, "rev-list", 128))["unread"] == [_cannot_compare(_EPIC_REF, old, further)]
    _on_the_later_branch(pinned)
    pinned.git("branch", "-D", _EPIC_BRANCH)
    incident = _incident(_EPIC_REF, old, None, given, _EPIC_GONE)
    _is_red(pinned.story_start(), pinned, incident, more=(_LATER,), moved=(_EPIC_REF,))
    assert _incidents_of(pinned) == [incident]


_NO_CLOSE = {
    "with-no-time": lambda close: close.pop("written_at"),
    "with-a-time-that-does-not-read": lambda close: close.update(written_at="sample time"),
    "with-a-time-of-no-zone": lambda close: close.update(written_at="2999-01-01T00:00:00"),
    "of-an-epic-that-is-no-text": lambda close: close.update(epic=int(_EPIC)),
    "of-no-epic": lambda close: close.pop("epic"),
    "from-before-the-start": lambda close: close.update(written_at="2020-01-01T00:00:00Z"),
}


@pytest.mark.parametrize("case", list(_NO_CLOSE))
def test_a_close_that_explains_nothing(case, launch_repository, tmp_path):
    """A record of the close whose fields a hand has changed: the deletion is a RED until the log says what UCG wrote."""
    pinned = _Epics(launch_repository, tmp_path)
    pinned.launch()
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    pinned.closed()
    held = pinned.close_file.read_bytes()
    pinned.edit_close(_NO_CLOSE[case])
    _on_the_later_branch(pinned)
    incident = pinned.delete(_EPIC_REF, at=pinned.entries().index(pinned.starts()[-1]))
    _is_red(pinned.story_start("--no-start"), pinned, incident, more=(_LATER,), recorded=False)
    pinned.close_file.write_bytes(held)
    _quiet(pinned.story_start(), pinned, _LATER)


def test_the_entry_that_gave_the_commit_says_no_time(launch_repository, tmp_path):
    """With no time to compare it with, no close is known to come after it."""
    pinned = _Epics(launch_repository, tmp_path)
    pinned.launch()
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    at = len(pinned.entries()) - 1
    pinned.closed()
    pinned.edit(lambda entry: entry.update(written_at="sample time"), at=at)
    _on_the_later_branch(pinned)
    incident = pinned.delete(_EPIC_REF, at=at)
    _is_red(pinned.story_start(), pinned, incident, more=(_LATER,), moved=(_EPIC_REF,))


def test_a_close_after_the_segments_own_launch(launch_repository, tmp_path):
    """The segment-open entry gives a commit too, at the time it names: a close after it explains the deletion, and one
    before it none."""
    pinned = _Epics(launch_repository, tmp_path, before=lambda pinned: pinned.git("branch", _EPIC_BRANCH), branch=False)
    opened, old = pinned.entries()[0], pinned.at(_EPIC_REF)
    assert opened["epic_branch"] == {"name": _EPIC_BRANCH, "tip": old} and old is not None
    _on_the_later_branch(pinned)
    incident = pinned.delete(_EPIC_REF)
    moment = datetime.fromisoformat(opened["opened_at"])
    for seconds, told in ((0, True), (1, False)):
        pinned.close_file.unlink(missing_ok=True)
        stamp = (moment + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")
        _append(pinned.close_file, {"entry": "epic-close", "epic": _EPIC, "run_id": "sample", "gate_status": "PASS", "written_at": stamp})
        seen = pinned.story_start("--no-start")
        assert (seen.code, _checked(seen)["found"]) == ((1, [incident]) if told else (0, [])), seen.out["reasons"]


def test_the_prefix_the_segment_records(launch_repository, tmp_path):
    """The Epic of a branch is told by the prefix the segment's record holds, and by no other."""
    pinned = _Epics(launch_repository, tmp_path, values={"epic_branch_prefix": "sample-epics/"}, branch=False)
    branch, more = f"sample-epics/{_EPIC}", ("--epic-branch-prefix", "sample-epics/")
    assert pinned.launch()["name"] == branch
    pinned.commit()
    assert pinned.story_start(*more).code == 0
    pinned.closed()
    pinned.git("checkout", "-q", "-b", f"sample-epics/{_LATER_EPIC}", "main")
    pinned.git("branch", "-D", branch)
    seen = pinned.story_start("--no-start", *more)
    assert (seen.code, _checked(seen)["found"]) == (0, []), seen.out["reasons"]


# What stands in the place of the Epic-close log, and words of what is said of it.
_CLOSES_UNREAD = {
    "a-pipe": (_a_pipe, "it is no regular file"),
    "a-folder": (_a_folder, "it is no regular file"),
    "a-line-that-does-not-read": (_a_bad_line, "put its lines back as UCG wrote them"),
    "of-a-newer-release": (_of_a_newer_release, "a newer UCG release wrote"),
    "this-account-cannot-read-it": (_closed, "it cannot be read (Permission denied); make the file readable by this account"),
}


@pytest.mark.parametrize("case", list(_CLOSES_UNREAD))
def test_a_close_log_that_does_not_read(case, launch_repository, tmp_path):
    """Whether a close explains the moves cannot be told: a RED that names the file and the refs, with no incident of
    theirs and one of a move it does not matter for. Where no step depends on it, it is not read."""
    if case == "this-account-cannot-read-it" and os.geteuid() == 0:
        pytest.skip("the superuser reads it all the same")
    put, words = _CLOSES_UNREAD[case]
    pinned = _Epics(launch_repository, tmp_path, remote="origin")
    pinned.commit()
    pinned.git("push", "-q", "origin", _EPIC_BRANCH)
    put(pinned.close_file)
    _quiet(pinned.story_start(), pinned)
    given, old = pinned.sha256(), pinned.at(_THERE_EPIC)
    pinned.git("push", "-q", "origin", f":{_EPIC_REF}")
    _on_the_later_branch(pinned)
    gone = [pinned.delete(_EPIC_REF), _incident(_THERE_EPIC, old, None, given, _EPIC_GONE)]
    moved = _incident(_MAIN, *pinned.rewrite(), given, _REWRITTEN)
    seen = pinned.story_start()
    [line] = _checked(seen)["unread"]
    opens = f"the Epic-close log, which could hold a close that explains the move of {_EPIC_REF}, {_THERE_EPIC}, does not read: "
    assert line.startswith(opens) and str(pinned.close_file) in line and words in line, line
    tips = _tips_now(pinned, _LATER)
    check = _check(tips, moved, unread=(line,))
    assert (seen.code, seen.failing, _checked(seen)) == (1, [_CHECK], check), seen.out["reasons"]
    assert seen.out["reasons"] == [_reason(moved), _reason_untold(line)]
    entry = pinned.starts()[-1]
    assert entry["reds"] == [{"check": _CHECK, "inputs": moved}, {"check": _CHECK, "inputs": check}]
    assert entry["tips"] == _tips_kept(pinned, tips)
    shutil.rmtree(pinned.close_file) if pinned.close_file.is_dir() else pinned.close_file.unlink()
    # With no such log there is no close: the moves are told, from the commits they were judged from before.
    _is_red(pinned.story_start(), pinned, moved, *gone, more=(_LATER,), moved=(_EPIC_REF, _THERE_EPIC))


def test_two_moves_of_one_branch_a_close_could_explain(launch_repository, tmp_path):
    """The line on the log that does not read names the branch once."""
    pinned = _Epics(launch_repository, tmp_path)
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    pinned.amended()
    pinned.remediated()
    pinned.amended()
    _a_pipe(pinned.close_file)
    [line] = _checked(pinned.story_start("--no-start"))["unread"]
    assert line.startswith(f"the Epic-close log, which could hold a close that explains the move of {_EPIC_REF}, does not read: "), line


@pytest.mark.parametrize("beside", [False, True], ids=["alone", "beside-a-move-the-log-is-read-for"])
def test_a_close_explains_no_move_of_a_protected_branch(beside, launch_repository, tmp_path):
    """The Epic branch is a protected one by the run values: the close of its Epic does not explain that it is gone."""
    values = {"protected_branches": [_EPIC_BRANCH, "main"]}
    pinned = _Epics(launch_repository, tmp_path, values=values, before=lambda pinned: pinned.git("branch", _EPIC_BRANCH), branch=False)
    assert pinned.launch()["created"] is False
    _on_the_later_branch(pinned)
    pinned.commit()
    assert _reads(pinned.story_start(story=_LATER_FIRST), pinned) == (0, [], [])
    later, stood = pinned.sha256(), pinned.at(_LATER_REF)
    pinned.git("checkout", "-q", _EPIC_BRANCH)
    assert _reads(pinned.story_start(), pinned) == (0, [], [])
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    pinned.closed()
    pinned.git("checkout", "-q", _LATER)
    pinned.git("branch", "-D", _EPIC_BRANCH)
    incidents = [_incident(_EPIC_REF, old, None, given, _GONE)]
    if beside:
        incidents.append(_incident(_LATER_REF, stood, pinned.amended(), later, _REWRITTEN))
    seen = pinned.story_start()
    assert (seen.failing, _checked(seen)["found"], seen.out["reasons"]) == ([_CHECK], incidents, list(map(_reason, incidents)))


# ---------------------------------------------------------------------------
# A HEAD on no branch
# ---------------------------------------------------------------------------


def _moved_in_a_worktree(pinned: _Epics, kind: str, branch: str | None) -> None:
    """The check of the test: a worktree of the kind `kind` moves from one commit to another, on no branch, or on `branch`
    where one is given, and each start is armed and records no RED. It names nothing the check of the tips adds to a
    start."""

    def sound(story: str) -> dict:
        done = pinned.session(pinned.call(pinned.words_of(story=story))).done
        entry = pinned.starts()[-1]
        assert (done.returncode, entry["story"], entry["reds"]) == (0, story, []), done.stdout
        return entry["tips"]

    helper = _git_helper()
    pinned.commit()
    held = sound(_FIRST)
    gate = [str(pinned.script.with_name("gate_worktree.py"))]
    named = ["--project-root", str(pinned.repo), "--story", _FIRST, "--impl-artifacts", str(pinned.impl)]
    if kind == "a-gate-worktree":
        [made] = pinned.made(pinned.call([*gate, "add", *named, "--commit", "HEAD"]))
        worktree = Path(made["worktree"])
    else:
        worktree = tmp = pinned.tmp_path / "sample-worktree"
        pinned.git("worktree", "add", "-q", "--detach", str(tmp), "HEAD")
    start = helper.git(worktree, "rev-parse", "HEAD").strip()
    assert start == pinned.at("HEAD")
    if branch is not None:
        helper.git(worktree, "checkout", "-q", branch)
    if kind == "a-gate-worktree":
        helper.git(worktree, "reset", "-q", "--hard", pinned.commit_on("main", words="Sample work of another history"))
    else:
        helper.git(worktree, "commit", "-q", "--allow-empty", "-m", "Sample work in the worktree")
    on = helper.run(worktree, "symbolic-ref", "-q", "HEAD")
    assert (on.returncode, on.stdout.strip()) == ((1, "") if branch is None else (0, f"refs/heads/{branch}"))
    assert helper.git(worktree, "rev-parse", "HEAD").strip() != start
    assert sound(_SECOND) == held
    if kind == "a-gate-worktree":
        assert pinned.made(pinned.call([*gate, "remove", *named]))[0]["removed"] is True and not worktree.exists()
    else:
        pinned.git("worktree", "remove", "--force", str(worktree))
    assert sound(_THIRD) == held


@pytest.mark.parametrize(
    "case",
    ["a-gate-worktree", "a-worktree-of-a-hand", "seeded-a-gate-worktree-on-a-branch-the-record-names", "seeded-a-worktree-of-a-hand-on-one"],
)
def test_detached_head_not_ref_write(case, launch_repository, tmp_path):
    pinned = _Epics(launch_repository, tmp_path)
    kind = "a-gate-worktree" if "gate" in case else "a-worktree-of-a-hand"
    if not case.startswith("seeded"):
        _moved_in_a_worktree(pinned, kind, None)
        return
    old = pinned.at(_MAIN)
    with pytest.raises(AssertionError):
        _moved_in_a_worktree(pinned, kind, "main")
    # Judged from the first start, which stands right after the launch's entry.
    assert pinned.starts()[-1]["reds"] == [{"check": _CHECK, "inputs": _incident(_MAIN, old, pinned.at(_MAIN), pinned.sha256(1), _NO_REMOTE)}]


# ---------------------------------------------------------------------------
# The remediation entry
# ---------------------------------------------------------------------------


def _remediated_and_started(pinned: _Epics, *, dropped: bool = False) -> None:
    """The check of the test: a start gives the Epic branch's commit, a remediation commit moves it, and the next start is
    armed, with no RED. With `dropped`, the entry of that commit is taken out of the record between the two."""
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    old, new = pinned.remediated()
    assert old == pinned.starts()[-1]["tips"][_EPIC_BRANCH] and new == pinned.at(_EPIC_REF) != old
    if dropped:
        pinned.without(-1)
    _quiet(pinned.story_start(), pinned)


@pytest.mark.parametrize(
    "case",
    ["the-remediation-commit", "the-remediation-commit-by-its-entry-alone", "put-back-and-moved-forward-again", "seeded-the-entry-left-out"],
)
def test_remediation_moves_accepted_tip(case, launch_repository, tmp_path):
    if case == "the-remediation-commit":
        _remediated_and_started(_Epics(launch_repository, tmp_path))
        return
    if case == "put-back-and-moved-forward-again":
        pinned = _Epics(launch_repository, tmp_path)
        pinned.commit()
        _quiet(pinned.story_start(), pinned)
        old, new = pinned.remediated()
        given = pinned.sha256()
        pinned.git("reset", "-q", "--hard", old)
        incident = _incident(_EPIC_REF, new, pinned.commit("Sample work after it"), given, _REWRITTEN)
        _is_red(pinned.story_start(), pinned, incident)
        return
    # A kernel that explains no move of itself: the entry alone does.
    pinned = _Epics(launch_repository, tmp_path, _kernel(tmp_path, _NO_MOVE_EXPLAINED))
    if case.startswith("seeded"):
        with pytest.raises(AssertionError):
            _remediated_and_started(pinned, dropped=True)
        assert [red["check"] for red in pinned.starts()[-1]["reds"]] == [_CHECK]
        return
    _remediated_and_started(pinned)


def _two_commits(pinned: _Epics, given: str, old: str) -> list[dict]:
    first, second = pinned.remediated("Sample first"), pinned.remediated("Sample second")
    assert first[1] == second[0]
    return []


def _a_merge(pinned: _Epics, given: str, old: str) -> list[dict]:
    side = pinned.merging()
    _old, new = pinned.remediated()
    assert pinned.git("log", "-1", "--format=%P", new).split() == [old, side]
    return []


def _a_merge_and_work_after_it(pinned: _Epics, given: str, old: str) -> list[dict]:
    _a_merge(pinned, given, old)
    pinned.commit("Sample work after it")
    return []


def _two_merges(pinned: _Epics, given: str, old: str) -> list[dict]:
    for words in ("Sample first side", "Sample second side"):
        pinned.merging(words)
        pinned.remediated(words)
        pinned.commit(f"Sample work after {words}")
    return []


def _a_rewrite_before_it(pinned: _Epics, given: str, old: str) -> list[dict]:
    again = pinned.amended()
    left, _new = pinned.remediated()
    assert left == again
    return [_incident(_EPIC_REF, old, again, given, _REWRITTEN)]


def _a_merge_of_a_hand_before_it(pinned: _Epics, given: str, old: str) -> list[dict]:
    merge = pinned.merge()
    pinned.merging("Sample other side")
    left, _new = pinned.remediated()
    assert left == merge
    return [_incident(_EPIC_REF, old, merge, given, _MERGED.format(merge))]


def _a_merge_of_a_hand_after_it(pinned: _Epics, given: str, old: str) -> list[dict]:
    _a_merge(pinned, given, old)
    new, given = pinned.at(_EPIC_REF), pinned.sha256()
    merge = pinned.merge("Sample other side")
    return [_incident(_EPIC_REF, new, merge, given, _MERGED.format(merge))]


def _a_merge_of_a_hand_between_two(pinned: _Epics, given: str, old: str) -> list[dict]:
    pinned.merging("Sample first side")
    _old, new = pinned.remediated("Sample first")
    first = pinned.sha256()
    merge = pinned.merge("Sample other side")
    pinned.merging("Sample second side")
    pinned.remediated("Sample second")
    return [_incident(_EPIC_REF, new, merge, first, _MERGED.format(merge))]


_BESIDE = {
    "two-remediation-commits": _two_commits,
    "a-merge": _a_merge,
    "a-merge-and-work-after-it": _a_merge_and_work_after_it,
    "two-merges": _two_merges,
    "a-rewrite-before-it": _a_rewrite_before_it,
    "a-merge-of-a-hand-before-it": _a_merge_of_a_hand_before_it,
    "a-merge-of-a-hand-after-it": _a_merge_of_a_hand_after_it,
    "a-merge-of-a-hand-between-two": _a_merge_of_a_hand_between_two,
}


@pytest.mark.parametrize("case", list(_BESIDE))
def test_moves_beside_a_remediation_commit(case, launch_repository, tmp_path):
    """The entry explains its own step alone, whatever that commit merges. What a hand did beside it is told, on the branch
    and on the remote's copy, which the push moves across all of it in one step."""
    pinned = _Epics(launch_repository, tmp_path, remote="origin")
    pinned.commit()
    pinned.git("push", "-q", "origin", _EPIC_BRANCH)
    _quiet(pinned.story_start(), pinned)
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    incidents = _BESIDE[case](pinned, given, old)
    pinned.git("push", "-q", "--force", "origin", _EPIC_BRANCH)
    now = pinned.at(_THERE_EPIC)
    assert now == pinned.at(_EPIC_REF) != old
    there = [_incident(_THERE_EPIC, old, now, given, incident["why"]) for incident in incidents]
    _is_red(pinned.story_start(), pinned, *incidents, *there) if incidents else _quiet(pinned.story_start(), pinned)
    # That start judged every step: the next one finds no other.
    seen = pinned.story_start(story=_SECOND)
    _is_red(seen, pinned, *incidents, *there) if incidents else _quiet(seen, pinned)
    assert _incidents_of(pinned) == [*incidents, *there]


def test_a_remotes_copy_that_starts_past_a_merge(launch_repository, tmp_path):
    """The recorded merge lies behind the copy, and is taken out of no step of it: a merge of a hand after it is told, and
    once it is accepted not told again. The entry of the branch's creation, which holds one commit, stands beside it."""
    pinned = _Epics(launch_repository, tmp_path, remote="origin", branch=False)
    pinned.launch()
    pinned.commit()
    pinned.merging()
    pinned.remediated()
    pinned.commit("Sample work after it")
    pinned.git("push", "-q", "origin", _EPIC_BRANCH)
    _quiet(pinned.story_start(), pinned)
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    merge = pinned.merge("Sample other side")
    pinned.git("push", "-q", "origin", _EPIC_BRANCH)
    _is_red(pinned.story_start(), pinned, *(_incident(ref, old, merge, given, _MERGED.format(merge)) for ref in (_EPIC_REF, _THERE_EPIC)))
    _accepted(pinned, (_EPIC_REF, merge), (_THERE_EPIC, merge))
    pinned.commit("Sample work after the ruling")
    pinned.git("push", "-q", "origin", _EPIC_BRANCH)
    _quiet(pinned.story_start(), pinned)


def test_a_remotes_copy_that_does_not_hold_the_remediation_commit(launch_repository, tmp_path):
    """It was pushed to the side that commit merged, which holds a merge of a hand: it did not move across the commit."""
    pinned = _Epics(launch_repository, tmp_path, remote="origin")
    pinned.commit()
    pinned.git("push", "-q", "origin", _EPIC_BRANCH)
    _quiet(pinned.story_start(), pinned)
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    side = pinned.commit_on(old, pinned.commit_on(old, words="Sample side"), words="Sample merge of a hand")
    pinned.git("merge", "-q", "--no-ff", "--no-commit", side)
    pinned.remediated()
    pinned.git("push", "-q", "origin", f"{side}:{_EPIC_REF}")
    _is_red(pinned.story_start(), pinned, _incident(_THERE_EPIC, old, side, given, _MERGED.format(side)))


def test_a_remediation_commit_of_another_epics_branch(launch_repository, tmp_path):
    """It explains its step on that branch, and nothing of this one, which a hand moves onto it and pushes."""
    pinned = _Epics(launch_repository, tmp_path, remote="origin")
    pinned.commit()
    pinned.git("push", "-q", "origin", _EPIC_BRANCH)
    _quiet(pinned.story_start(), pinned)
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    pinned.git("checkout", "-q", "-b", _LATER)
    pinned.merging()
    _old, merge = pinned.remediated()
    pinned.git("checkout", "-q", _EPIC_BRANCH)
    pinned.git("merge", "-q", "--ff-only", _LATER)
    pinned.git("push", "-q", "origin", _EPIC_BRANCH)
    incidents = [_incident(ref, old, merge, given, _MERGED.format(merge)) for ref in (_EPIC_REF, _THERE_EPIC)]
    _is_red(pinned.story_start(), pinned, *incidents, more=(_LATER,))


def test_a_branch_a_hand_moves_onto_its_remediation_commit(launch_repository, tmp_path):
    """The entry explains the one step UCG made. The same step made by hand, after a start found the branch put back, gains
    the merge commit anew."""
    pinned = _Epics(launch_repository, tmp_path)
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    pinned.merging()
    old, new = pinned.remediated()
    pinned.git("reset", "-q", "--hard", old)
    back = _incident(_EPIC_REF, new, old, pinned.sha256(), _REWRITTEN)
    _is_red(pinned.story_start(), pinned, back)
    again = _incident(_EPIC_REF, old, new, pinned.sha256(), _MERGED.format(new))
    pinned.git("merge", "-q", "--ff-only", new)
    _is_red(pinned.story_start(), pinned, back, again)


@pytest.mark.parametrize("ruled", [True, False], ids=["ruled-gone", "seen-gone"])
def test_a_remediation_commit_on_a_branch_a_hand_made_again(ruled, launch_repository, tmp_path):
    """Nothing says how the branch came to the commit the entry begins at, so that is a move of its own, beside the deletion
    a start found: from the last commit on record, or from none where a ruling accepted that the branch was gone."""
    pinned = _Epics(launch_repository, tmp_path)
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    pinned.git("checkout", "-q", "main")
    gone = pinned.delete(_EPIC_REF)
    assert _checked(pinned.story_start())["found"] == [gone]
    if ruled:
        _accepted(pinned, (_EPIC_REF, None))
    new = pinned.commit_on("main", words="Sample work of another history")
    pinned.git("checkout", "-q", "-b", _EPIC_BRANCH, new)
    assert pinned.remediated()[0] == new
    there = _incident(_EPIC_REF, old, new, given, _REWRITTEN)
    if ruled:
        there = _incident(_EPIC_REF, None, new, pinned.sha256(path=pinned.rulings_file), _APPEARED)
    _is_red(pinned.story_start(), pinned, *([] if ruled else [gone]), there)
    assert _incidents_of(pinned) == [gone, there]


def test_a_first_remediation_commit_of_a_branch_no_entry_names(launch_repository, tmp_path):
    """A branch a hand made is seen for the first time where the commit left it: that is no move, and the commit gives where
    it stands."""
    pinned = _Epics(launch_repository, tmp_path)
    pinned.commit()
    _old, new = pinned.remediated()
    given = pinned.sha256()
    _quiet(pinned.story_start(), pinned)
    pinned.without(-1)
    incident = _incident(_EPIC_REF, new, pinned.amended(), given, _REWRITTEN)
    _is_red(pinned.story_start(), pinned, incident)


# ---------------------------------------------------------------------------
# The remote's copy of an Epic branch
# ---------------------------------------------------------------------------


def _rewritten_there(pinned: _Epics, branch: str, on: str) -> tuple[dict, tuple[str, ...], tuple[str, ...]]:
    """The remote's copy of the Epic branch `branch` rewritten by a push while `on` is checked out; its incident, the
    branches a start reads beside those every start reads, and the refs whose move the first start after it records for
    another Epic."""
    for name in dict.fromkeys((branch, on)):
        if name != _EPIC_BRANCH:
            pinned.git("checkout", "-q", "-b", name, "main")
    pinned.git("checkout", "-q", branch)
    more = tuple(name for name in (_LATER,) if name in (branch, on))
    pinned.commit()
    pinned.git("push", "-q", "origin", branch)
    _quiet(pinned.story_start(), pinned, *(more if branch == _LATER else ()))
    ref = f"refs/remotes/origin/{branch}"
    given, old = pinned.sha256(), pinned.at(ref)
    other = pinned.commit_on("main", words="Sample work of another history")
    pinned.git("push", "-q", "--force", "origin", f"{other}:refs/heads/{branch}")
    assert pinned.at(ref) == other
    pinned.git("checkout", "-q", on)
    return _incident(ref, old, other, given, _REWRITTEN), more, () if on == branch else (ref,)


_COPIES = {
    "of-the-branch-checked-out": (_EPIC_BRANCH, _EPIC_BRANCH),
    "of-the-segments-epic-from-a-later-one": (_EPIC_BRANCH, _LATER),
    "of-a-later-epic-from-the-segments": (_LATER, _EPIC_BRANCH),
}


@pytest.mark.parametrize("case", [*_COPIES, "seeded-every-move-explained"])
def test_epic_remote_tracking_rewrite_red(case, launch_repository, tmp_path):
    if case in _COPIES:
        pinned = _Epics(launch_repository, tmp_path, remote="origin")
        incident, more, moved = _rewritten_there(pinned, *_COPIES[case])
        _is_red(pinned.story_start(), pinned, incident, more=more, moved=moved)
        assert _incidents_of(pinned) == [incident]
        return
    pinned = _Epics(launch_repository, tmp_path, _kernel(tmp_path, _EVERY_MOVE_EXPLAINED), remote="origin")
    incident, more, moved = _rewritten_there(pinned, *_COPIES["of-the-branch-checked-out"])
    with pytest.raises(AssertionError):
        _is_red(pinned.story_start(), pinned, incident, more=more, moved=moved)
    assert pinned.starts()[-1]["reds"] == []


# ---------------------------------------------------------------------------
# Two runs whose starts take turns
# ---------------------------------------------------------------------------


# Where the second run's checkout is at the start it makes between a commit of the first run and its amend.
_ELSEWHERE = {
    "an-amend-before-the-first-runs-start": None,
    "an-amend-after-a-start-on-a-protected-branch": ("main",),
    "an-amend-after-a-start-on-no-branch": ("--detach",),
}


@pytest.mark.parametrize("case", ["one-start-between", "three-starts-between", "a-second-rewrite-between", *_ELSEWHERE])
@pytest.mark.parametrize("first", [_EPIC, _LATER_EPIC], ids=["the-segments-epic-first", "a-later-epic-first"])
def test_two_epic_branches_interleaved(first, case, launch_repository, tmp_path):
    segments = _Epics(launch_repository, tmp_path)
    runs = {_EPIC: segments, _LATER_EPIC: segments.beside(_LATER)}
    one, [two] = runs.pop(first), runs.values()
    second = _LATER_EPIC if first == _EPIC else _EPIC
    ref, story, other = f"refs/heads/ultracode/epic-{first}", f"{first}-1-sample-story", f"{second}-1-sample-story"
    for run in (one, two):
        run.commit(f"Sample work in {run.repo.name}")
    _quiet(two.story_start(story=other), two, *((_LATER,) if second == _LATER_EPIC else ()))
    _quiet(one.story_start(story=story), one, _LATER)
    given, old = one.sha256(), one.at(ref)
    if case in _ELSEWHERE:
        # What a story commits after its start and amends before the next one was never where the run said it stood.
        one.commit("Sample story")
        if _ELSEWHERE[case] is None:
            _quiet(two.story_start(story=other), two, _LATER)
        else:
            two.git("checkout", "-q", *_ELSEWHERE[case])
            seen = two.story_start(story=other)
            assert (seen.failing, _checked(seen)["found"]) == (["branch"], []), seen.out["reasons"]
            own = f"ultracode/epic-{second}"
            assert two.starts()[-1]["tips"] == {own: two.at(f"refs/heads/{own}"), "main": two.at(_MAIN), "master": None}
            two.git("checkout", "-q", own)
        one.amended()
        _quiet(two.story_start(story=other), two, _LATER)
        _quiet(one.story_start(story=story), one, _LATER)
        assert _incidents_of(one) == []
        return
    incidents = [_incident(ref, old, one.amended(), given, _REWRITTEN)]
    _is_red(two.story_start(story=other), two, *incidents, more=(_LATER,), moved=(ref,))
    assert _incidents_of(one) == incidents
    if case == "a-second-rewrite-between":
        # Judged from the start of the other run, the latest entry that gives a commit of the branch.
        given, old = one.sha256(), one.at(ref)
        incidents.append(_incident(ref, old, one.amended(), given, _REWRITTEN))
        _is_red(two.story_start(story=other), two, *incidents, more=(_LATER,), moved=(ref,))
    if case == "three-starts-between":
        for _again in range(2):
            _is_red(two.story_start(story=other), two, *incidents, more=(_LATER,))
            assert _incidents_of(one) == incidents
    for run, named in ((one, story), (two, other)):
        _is_red(run.story_start(story=named), run, *incidents, more=(_LATER,))
        assert _incidents_of(one) == incidents


# ---------------------------------------------------------------------------
# Steps no start has judged yet
# ---------------------------------------------------------------------------


def _a_remediation_commit(pinned: _Epics, stood: str) -> list[dict]:
    """A merge, so that a branch judged from where the start found it would have gained a merge commit."""
    pinned.merging()
    assert pinned.remediated()[0] == stood
    return []


def _a_remediation_commit_after_a_rewrite(pinned: _Epics, stood: str) -> list[dict]:
    given = pinned.sha256()
    again = pinned.amended()
    pinned.remediated()
    return [_incident(_EPIC_REF, stood, again, given, _REWRITTEN)]


def _a_creation(pinned: _Epics, stood: str) -> list[dict]:
    given = pinned.sha256()
    pinned.git("checkout", "-q", "main")
    pinned.git("branch", "-D", _EPIC_BRANCH)
    return [_incident(_EPIC_REF, stood, pinned.launch(session=_NEXT_RUN)["tip"], given, _MADE_AGAIN)]


def _two_remediation_commits_after_rewrites(pinned: _Epics, stood: str) -> list[dict]:
    [first] = _a_remediation_commit_after_a_rewrite(pinned, stood)
    given, new = pinned.sha256(), pinned.at(_EPIC_REF)
    again = pinned.amended()
    pinned.remediated("Sample second")
    return [first, _incident(_EPIC_REF, new, again, given, _REWRITTEN)]


_ENTRIES = {
    "a-remediation-commit": _a_remediation_commit,
    "a-remediation-commit-after-a-rewrite": _a_remediation_commit_after_a_rewrite,
    "two-remediation-commits-after-rewrites": _two_remediation_commits_after_rewrites,
    "the-branch-deleted-and-made-again": _a_creation,
}


@pytest.mark.parametrize("case", list(_ENTRIES))
def test_a_ruling_after_an_entry(case, launch_repository, tmp_path):
    """The ruling accepts what the latest start found, and what an entry says of a later move stands: the branch is judged
    from where the entry left it, and a step from where the start found it to where the entry begins is left to judge."""
    pinned = _Epics(launch_repository, tmp_path)
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    first = _incident(_EPIC_REF, old, pinned.amended(), given, _REWRITTEN)
    _is_red(pinned.story_start(), pinned, first)
    left = _ENTRIES[case](pinned, first["to"])
    # The step takes the commit the start found, and no later one.
    refused = _ruled(pinned, _ruling((_EPIC_REF, pinned.at(_EPIC_REF))), **_ANSWERS)
    assert refused.returncode == 2 and f"accept: {_EPIC_REF} {first['to']}\n" in refused.stderr, refused.stderr
    _accepted(pinned, (_EPIC_REF, first["to"]))
    for story in (_SECOND, _THIRD):
        _is_red(pinned.story_start(story=story), pinned, *left) if left else _quiet(pinned.story_start(story=story), pinned)
    assert _incidents_of(pinned) == [first, *left]
    if left:
        _accepted(pinned, (_EPIC_REF, pinned.at(_EPIC_REF)))
        _quiet(pinned.story_start(), pinned)


@pytest.mark.parametrize("ruled", [True, False], ids=["ruled-gone", "seen-gone"])
def test_a_creation_after_the_branch_was_found_gone(ruled, launch_repository, tmp_path):
    """The creation adds no incident of its own, before the ruling on the deletion and after it."""
    pinned = _Epics(launch_repository, tmp_path)
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    pinned.git("checkout", "-q", "main")
    gone = pinned.delete(_EPIC_REF)
    assert _checked(pinned.story_start())["found"] == [gone]
    if ruled:
        _accepted(pinned, (_EPIC_REF, None))
    pinned.launch(session=_NEXT_RUN)
    if not ruled:
        _is_red(pinned.story_start(), pinned, gone)
        pinned.amended()
        given, old = pinned.sha256(), pinned.starts()[-1]["tips"][_EPIC_BRANCH]
        second = _incident(_EPIC_REF, old, pinned.at(_EPIC_REF), given, _REWRITTEN)
        _is_red(pinned.story_start(), pinned, gone, second)
        return
    _quiet(pinned.story_start(), pinned)
    assert _incidents_of(pinned) == [gone]


@pytest.mark.parametrize("how", ["by-hand", "by-the-launch"])
def test_a_deleted_branch_put_back_is_accepted_where_it_stands(how, launch_repository, tmp_path):
    """The run of another Epic tells of the deletion, and its next start of where the branch is again: the ruling accepts it
    there, and the segment counts the one incident."""
    pinned = _Epics(launch_repository, tmp_path)
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    _on_the_later_branch(pinned)
    gone = pinned.delete(_EPIC_REF)
    for _again in range(2):
        _is_red(pinned.story_start(), pinned, gone, more=(_LATER,), moved=(_EPIC_REF,) if not _again else ())
    if how == "by-hand":
        pinned.git("branch", _EPIC_BRANCH, gone["from"])
    else:
        pinned.launch(session=_NEXT_RUN)
        pinned.git("checkout", "-q", _LATER)
    _is_red(pinned.story_start(), pinned, gone, more=(_LATER,), moved=(_EPIC_REF,))
    # Once a start gave its commit, the next one of this run gives none.
    _is_red(pinned.story_start(), pinned, gone, more=(_LATER,))
    _accepted(pinned, (_EPIC_REF, pinned.at(_EPIC_REF)))
    _quiet(pinned.story_start(), pinned, _LATER)
    assert _incidents_of(pinned) == [gone]


def test_a_ruling_on_the_deletion_after_a_remediation_commit(launch_repository, tmp_path):
    """One deletion is one incident here too: the step the remediation commit leaves begins at the creation, which the ruling
    on the branch before it says nothing of."""
    pinned = _Epics(launch_repository, tmp_path)
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    pinned.git("checkout", "-q", "main")
    gone = pinned.delete(_EPIC_REF)
    assert _checked(pinned.story_start())["found"] == [gone]
    pinned.launch(session=_NEXT_RUN)
    pinned.remediated()
    _accepted(pinned, (_EPIC_REF, None))
    for story in (_SECOND, _THIRD):
        _quiet(pinned.story_start(story=story), pinned)
    assert _incidents_of(pinned) == [gone]


def test_a_ruling_on_the_deletion_after_the_creation(launch_repository, tmp_path):
    """The ruling accepts that the branch is gone, as the start found it, and does not move it back there."""
    pinned = _Epics(launch_repository, tmp_path)
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    pinned.git("checkout", "-q", "main")
    gone = pinned.delete(_EPIC_REF)
    assert _checked(pinned.story_start())["found"] == [gone]
    pinned.launch(session=_NEXT_RUN)
    given = pinned.sha256()
    _accepted(pinned, (_EPIC_REF, None))
    incident = _incident(_EPIC_REF, pinned.at(_EPIC_REF), pinned.amended(), given, _REWRITTEN)
    _is_red(pinned.story_start(), pinned, incident)


def _uncompared_start(pinned: _Epics, word: str, code: int):
    """A start whose git ends in `code` where it is asked for `word`."""
    _failing_git(pinned, word, code)
    seen = pinned.story_start()
    _git_again(pinned)
    assert (seen.code, seen.failing) == (1, [_CHECK]), seen.out["reasons"]
    return seen


@pytest.mark.parametrize("case", ["a-remediation-commit", "a-second-one-after-that-start", "the-branch-deleted-and-made-again"])
def test_a_step_waits_for_a_start_that_can_judge_it(case, launch_repository, tmp_path):
    """A start that could not compare two commits judged no step of the branch: the next one that can judges each."""
    pinned = _Epics(launch_repository, tmp_path)
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    again = pinned.amended()
    if case == "the-branch-deleted-and-made-again":
        pinned.git("reset", "-q", "--hard", old)
        [first] = _a_creation(pinned, old)
        pinned.commit()
        line = _cannot_compare(_EPIC_REF, first["to"], pinned.at(_EPIC_REF))
    else:
        first = _incident(_EPIC_REF, old, again, given, _REWRITTEN)
        line = _cannot_compare(_EPIC_REF, old, again).replace("at which it stands now", "through which it came to where it stands now")
        pinned.remediated()
    seen = _uncompared_start(pinned, "merge-base", 127)
    assert _checked(seen) == _check(_tips_now(pinned), unread=(line,)) and _incidents_of(pinned) == []
    incidents = [first]
    if case == "a-second-one-after-that-start":
        given, stood = pinned.sha256(2), pinned.at(_EPIC_REF)
        assert pinned.entries()[2]["entry"] == "remediation"
        incidents.append(_incident(_EPIC_REF, stood, pinned.amended(), given, _REWRITTEN))
        pinned.remediated("Sample second")
    _is_red(pinned.story_start(), pinned, *incidents)
    _is_red(pinned.story_start(), pinned, *incidents)
    assert _incidents_of(pinned) == incidents


@pytest.mark.parametrize("ruled", [True, False], ids=["then-a-ruling", "with-no-ruling"])
@pytest.mark.parametrize("case", ["a-remediation-commit", "a-remediation-commit-after-a-rewrite", "the-branch-deleted-and-made-again"])
def test_a_step_told_beside_one_that_could_not_be_judged(case, ruled, launch_repository, tmp_path):
    """A start that tells of a move of one branch and cannot judge another gives the commit to judge the first from. An
    entry comes after it, then a ruling or none: the move is told once, and accepted once."""
    pinned = _Epics(launch_repository, tmp_path)
    _on_the_later_branch(pinned)
    pinned.commit()
    _quiet(pinned.story_start(story=_LATER_FIRST), pinned, _LATER)
    pinned.git("checkout", "-q", _EPIC_BRANCH)
    pinned.commit()
    _quiet(pinned.story_start(), pinned, _LATER)
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    first = _incident(_EPIC_REF, old, pinned.amended(), given, _REWRITTEN)
    stood, further = pinned.forward(_LATER)
    seen = _uncompared_start(pinned, "rev-list", 128)
    assert (_checked(seen)["found"], _checked(seen)["unread"]) == ([first], [_cannot_compare(_LATER_REF, stood, further)])
    left = _ENTRIES[case](pinned, first["to"])
    if ruled:
        _accepted(pinned, (_EPIC_REF, first["to"]))
        seen = pinned.story_start()
        _is_red(seen, pinned, *left, more=(_LATER,)) if left else _quiet(seen, pinned, _LATER)
        assert _incidents_of(pinned) == [first, *left]
        return
    _is_red(pinned.story_start(), pinned, first, *left, more=(_LATER,))
    assert _incidents_of(pinned) == [first, *left]
    # That start judged each step: with no branch moved since, the next one has nothing to ask git.
    pinned.git("branch", "-f", _LATER, stood)
    _is_red(_uncompared_start(pinned, "merge-base", 127), pinned, first, *left, more=(_LATER,))


def test_a_move_of_another_epics_branch_told_beside_one_that_could_not_be_judged(launch_repository, tmp_path):
    """The start that tells of it gives the commit to judge from, so work that goes on from there is not told as a second
    move."""
    pinned = _Epics(launch_repository, tmp_path)
    _on_the_later_branch(pinned)
    pinned.commit()
    _quiet(pinned.story_start(story=_LATER_FIRST), pinned, _LATER)
    given = pinned.sha256()
    pinned.git("checkout", "-q", _EPIC_BRANCH)
    pinned.commit()
    _quiet(pinned.story_start(), pinned, _LATER)
    incident = _incident(_LATER_REF, *pinned.rewrite(_LATER), given, _REWRITTEN)
    stood, further = pinned.at(_EPIC_REF), pinned.commit()
    seen = _uncompared_start(pinned, "rev-list", 128)
    assert (_checked(seen)["found"], _checked(seen)["unread"]) == ([incident], [_cannot_compare(_EPIC_REF, stood, further)])
    assert pinned.starts()[-1]["tips"][_LATER] == incident["to"]
    pinned.forward(_LATER)
    _is_red(pinned.story_start(), pinned, incident, more=(_LATER,))
    assert _incidents_of(pinned) == [incident]


@pytest.mark.parametrize("case", ["a-step-an-entry-left", "the-branch-gone"])
def test_what_a_start_told_beside_what_it_could_not_judge(case, launch_repository, tmp_path):
    """The start that tells of a move of one branch judged that one, whatever it could not judge: a ruling settles the step an
    entry before that start left, and a creation after it adds nothing to the deletion it told of."""
    pinned = _Epics(launch_repository, tmp_path)
    _on_the_later_branch(pinned)
    pinned.commit()
    _quiet(pinned.story_start(story=_LATER_FIRST), pinned, _LATER)
    pinned.git("checkout", "-q", _EPIC_BRANCH)
    pinned.commit()
    _quiet(pinned.story_start(), pinned, _LATER)
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    stood, further = pinned.forward(_LATER)
    if case == "the-branch-gone":
        pinned.git("checkout", "-q", _LATER)
        first = pinned.delete(_EPIC_REF)
    else:
        first = _incident(_EPIC_REF, old, pinned.amended(), given, _REWRITTEN)
        pinned.remediated()
    seen = _uncompared_start(pinned, "rev-list", 128)
    assert (_checked(seen)["found"], _checked(seen)["unread"]) == ([first], [_cannot_compare(_LATER_REF, stood, further)])
    if case == "the-branch-gone":
        pinned.launch(session=_NEXT_RUN)
        _is_red(pinned.story_start(), pinned, first, more=(_LATER,))
    else:
        _accepted(pinned, (_EPIC_REF, pinned.at(_EPIC_REF)))
        _quiet(pinned.story_start(), pinned, _LATER)
    assert _incidents_of(pinned) == [first]


# ---------------------------------------------------------------------------
# What the record holds, and what a start reads there
# ---------------------------------------------------------------------------


def _creation(**changed) -> dict:
    return {"entry": "branch-creation", "epic_branch": changed}


def _remediation(**changed) -> dict:
    return {"entry": "remediation", "paths": ["sample.txt"], **changed}


# Each entry of a shape its writer does not write, which says that the rewrite of the Epic branch, or that of `main`, is a
# move UCG made itself; `old` and `new` are the commits of the one, `here` those of the other.
_ILL_SHAPED = {
    "a-creation-with-no-object": lambda old, new, here: {"entry": "branch-creation", "epic_branch": _EPIC_BRANCH, "tip": new},
    "a-creation-under-another-kind": lambda old, new, here: {**_creation(name=_EPIC_BRANCH, tip=new), "entry": "sample"},
    "a-creation-with-no-name": lambda old, new, here: _creation(tip=new),
    "a-creation-whose-name-is-no-text": lambda old, new, here: _creation(name=[_EPIC_BRANCH], tip=new),
    "a-creation-of-an-empty-name": lambda old, new, here: _creation(name="", tip=new),
    "a-creation-of-a-name-git-takes-for-no-branch": lambda old, new, here: _creation(name="sample\0branch", tip=new),
    "a-creation-of-a-pattern": lambda old, new, here: _creation(name="ultracode/*", tip=new),
    "a-creation-with-no-tip": lambda old, new, here: _creation(name=_EPIC_BRANCH),
    "a-creation-whose-tip-is-cut-short": lambda old, new, here: _creation(name=_EPIC_BRANCH, tip=new[:12]),
    "a-creation-of-a-protected-branch": lambda old, new, here: _creation(name="main", tip=here[1]),
    "a-remediation-under-another-kind": lambda old, new, here: {
        **_remediation(branch=_EPIC_BRANCH, old_tip=old, new_tip=new),
        "entry": "sample",
    },
    "a-remediation-with-no-branch": lambda old, new, here: _remediation(old_tip=old, new_tip=new),
    "a-remediation-with-no-new-tip": lambda old, new, here: _remediation(branch=_EPIC_BRANCH, old_tip=old),
    "a-remediation-whose-new-tip-is-no-commit": lambda old, new, here: _remediation(branch=_EPIC_BRANCH, old_tip=old, new_tip=_EPIC_BRANCH),
    "a-remediation-with-no-old-tip": lambda old, new, here: _remediation(branch=_EPIC_BRANCH, new_tip=new),
    "a-remediation-whose-old-tip-is-cut-short": lambda old, new, here: _remediation(branch=_EPIC_BRANCH, old_tip=old[:12], new_tip=new),
    "a-remediation-of-a-protected-branch": lambda old, new, here: _remediation(branch="main", old_tip=here[0], new_tip=here[1]),
}


@pytest.mark.parametrize("case", list(_ILL_SHAPED))
def test_entries_of_another_shape(case, launch_repository, tmp_path):
    """It explains nothing, moves nothing and stops nothing: the start judges as if the record did not hold it."""
    pinned = _Epics(launch_repository, tmp_path)
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    new, here = pinned.amended(), pinned.rewrite()
    _append(pinned.tip_file, {**_ILL_SHAPED[case](old, new, here), "written_at": pinned.starts()[-1]["written_at"]})
    _is_red(pinned.story_start(), pinned, _incident(_EPIC_REF, old, new, given, _REWRITTEN), _incident(_MAIN, *here, given, _REWRITTEN))


def test_a_creation_entry_of_a_protected_branch(launch_repository, tmp_path):
    """The run values protect the Epic branch itself: nothing explains its first sight, the launch's own entry among them."""
    pinned = _Epics(launch_repository, tmp_path, values={"protected_branches": [_EPIC_BRANCH, "main"]}, branch=False)
    tip = pinned.launch()["tip"]
    seen = pinned.story_start()
    assert (seen.failing, _checked(seen)["found"]) == ([_CHECK], [_incident(_EPIC_REF, None, tip, None, _APPEARED)])


def test_the_tips_an_entry_holds(launch_repository, tmp_path):
    """The check reads every branch it judges; the entry holds the protected branches and the run's own, and of another
    Epic's branch the one ref this start was the first to find moved."""
    pinned = _Epics(launch_repository, tmp_path, remote="origin")
    main = pinned.at(_MAIN)
    protected = {"main": main, "master": None, _THERE_MAIN: main, "refs/remotes/origin/master": None}

    def held(branch: str) -> dict:
        return {name: pinned.at(name if name.startswith("refs/") else f"refs/heads/{name}") for name in (branch, f"refs/remotes/origin/{branch}")}

    pinned.commit()
    pinned.git("push", "-q", "origin", _EPIC_BRANCH)
    assert _checked(pinned.story_start())["tips"] == pinned.starts()[-1]["tips"] == {**protected, **held(_EPIC_BRANCH)}
    _on_the_later_branch(pinned)
    pinned.commit()
    pinned.git("push", "-q", "origin", _LATER)
    assert _checked(pinned.story_start())["tips"] == {**protected, **held(_EPIC_BRANCH), **held(_LATER)}
    assert pinned.starts()[-1]["tips"] == {**protected, **held(_LATER)}
    # From a protected branch, and from no branch, the run's own is the one of its story's Epic all the same.
    for where in ("main", "--detach"):
        pinned.git("checkout", "-q", where)
        for story, own in ((_FIRST, _EPIC_BRANCH), (_LATER_FIRST, _LATER)):
            assert pinned.story_start(story=story).failing == ["branch"]
            assert pinned.starts()[-1]["tips"] == {**protected, **held(own)}
    given = pinned.sha256(-2)
    pinned.git("checkout", "-q", _LATER)
    # The remote's copy of the first one moves alone.
    old, other = pinned.at(_THERE_EPIC), pinned.commit_on("main", words="Sample work of another history")
    pinned.git("push", "-q", "--force", "origin", f"{other}:{_EPIC_REF}")
    incident = _incident(_THERE_EPIC, old, other, given, _REWRITTEN)
    for tips in ({**protected, **held(_LATER), _THERE_EPIC: other}, {**protected, **held(_LATER)}):
        seen = pinned.story_start()
        assert (_checked(seen)["found"], pinned.starts()[-1]["tips"]) == ([incident], tips)
        assert _checked(seen)["tips"] == {**protected, **held(_EPIC_BRANCH), **held(_LATER)}


def test_a_start_on_a_protected_branch_gives_the_commit_it_found(launch_repository, tmp_path):
    """It judges the remote's copy of another Epic's branch, and the next one judges that copy from where it found it, though
    the entry holds no commit of the branch itself."""
    pinned = _Epics(launch_repository, tmp_path, remote="origin")
    _on_the_later_branch(pinned)
    pinned.commit()
    pinned.git("push", "-q", "origin", _LATER)
    _quiet(pinned.story_start(story=_LATER_FIRST), pinned, _LATER)
    pinned.git("checkout", "-q", "main")
    incidents = []
    for words in ("Sample first history", "Sample second history"):
        given, old, new = pinned.sha256(), pinned.at(_THERE_LATER), pinned.commit_on("main", words=words)
        pinned.git("push", "-q", "--force", "origin", f"{new}:{_LATER_REF}")
        incidents.append(_incident(_THERE_LATER, old, new, given, _REWRITTEN))
        seen = pinned.story_start()
        assert (seen.failing, _checked(seen)["found"]) == (["branch", _CHECK], incidents), seen.out["reasons"]
        assert _LATER not in pinned.starts()[-1]["tips"]


@pytest.mark.parametrize("case", ["the-other-runs-branch-moved", "the-runs-own-branch-moved"])
def test_a_repeated_fix_round_of_the_second_run(case, launch_repository, tmp_path):
    """The call of a fix round made again is told by the branch of the run that makes it, and not by the segment's first."""
    pinned = _Epics(launch_repository, tmp_path)
    _on_the_later_branch(pinned)
    pinned.commit()
    named = ["--project-root", str(pinned.repo), "--story", _LATER_FIRST, "--impl-artifacts", str(pinned.impl)]
    add = [str(pinned.script.with_name("gate_worktree.py")), "add", *named, "--commit", "HEAD"]
    pinned.made(pinned.call(pinned.words_of(story=_LATER_FIRST)), pinned.call(add))
    first = pinned.story_start("--fix-round", "gate", story=_LATER_FIRST)
    assert first.code == 0 and pinned.starts()[-1]["failed_rounds"]["counted"] is True, first.err
    if case == "the-other-runs-branch-moved":
        pinned.forward(_EPIC_BRANCH)
    else:
        pinned.commit("Sample fix")
    again = pinned.story_start("--fix-round", "gate", story=_LATER_FIRST)
    rounds, stop = (pinned.starts()[-1][key] for key in ("failed_rounds", "failed_round_stop"))
    if case == "the-other-runs-branch-moved":
        assert (again.code, rounds["counted"], rounds["repeat"], stop) == (0, False, True, None), again.err
    else:
        assert (again.code, rounds["repeat"], stop["reason"]) == (1, False, "no-gate-cycle"), again.err


# ---------------------------------------------------------------------------
# A tip record that is lost
# ---------------------------------------------------------------------------


def _red_that_changes_nothing(pinned: _Epics, why: str, *more: str, story: str | None = _FIRST, **told) -> None:
    """A call that is RED for the lost record alone, `told` as _is_lost takes it, and changes no file."""
    held = _left_as_it_is(pinned)
    _is_lost(pinned.story_start(*more, story=story), pinned, why, **told)
    left = _left_as_it_is(pinned)
    assert left == held, sorted(path for path in left.keys() | held.keys() if left.get(path) != held.get(path))


def _a_new_segment(pinned: _Epics, epic: str = _EPIC) -> None:
    """The segment ended by a declaration in the step log, and the next one launched for the Epic `epic`."""
    _by_hand(pinned, json.dumps(_declaration(5)) + "\n")
    earlier, pinned.segment = pinned.segment, _launches(pinned, "--epic", epic)["segment"]
    assert pinned.segment != earlier


def _the_record_of_the_segment_before(pinned: _Epics) -> str:
    """The next segment is launched, and the record of the one before copied over its own; why that one is lost."""
    before, earlier = pinned.tip_file.read_bytes(), pinned.segment
    _a_new_segment(pinned)
    pinned.tip_file.write_bytes(before)
    return f"it opens with the `segment-open` entry of another segment, {earlier}"


def _open_escalation(pinned: _Epics) -> None:
    body = {"source": f"sample/{_FIRST}.md:1", "kind": "evidence-commit-rejected", "decision_needed": "Sample decision.", "evidence": "sample"}
    (pinned.impl / f"escalation-{_FIRST}.json").write_text(json.dumps(body), encoding="utf-8")


def _no_close_takes_it(pinned: _Epics, monkeypatch) -> None:
    """A close in the step log that names a RED of the kind, as the step that closes a preflight RED writes one, is one no
    reader takes, for what the table of RED kinds says of the kind; and that step refuses to write it."""
    _records()
    from lib import launch_steps, vocab

    common = pinned.repo / ".git"
    red = f"{_LOST_KIND}:tip/{pinned.segment}.jsonl:0123456789ab"
    entry = {"schema": 1, "entry": "red-close", "red_id": red, "session_id": "sample-session", "written_at": "2026-01-02T03:04:05Z"}
    _by_hand(pinned, json.dumps({**entry, "answer": f"red: {red}\n{_WORDS}", "records": []}) + "\n")
    assert vocab.RED_KINDS.get(_LOST_KIND) == {"overridable": False}
    assert launch_steps.red_overridable(red) is False and launch_steps.red_closes(common) == {}
    with monkeypatch.context() as patched:
        patched.delitem(vocab.RED_KINDS, _LOST_KIND)
        assert list(launch_steps.red_closes(common)) == [red]
    done = pinned.session(_write(pinned, f"red: {red}\n{_WORDS}", kind="red-close")).done
    assert done.returncode == 2 and f"the RED {red} is an integrity RED, of a kind no close drops" in done.stderr, done.stderr


_REVIEW = ("--fix-round", "review")
_FAIL_CLOSED = (
    "past-the-limit-on-failed-rounds",
    "past-the-limit-in-a-fix-round",
    "in-a-fix-round-that-reaches-the-limit",
    "gone-under-an-open-escalation",
    "not-read-under-an-open-escalation",
    "a-close-in-the-step-log-that-names-it",
    "a-call-that-starts-no-story",
    "an-opening-entry-of-another-shape",
    "an-entry-cut-off-and-nothing-else",
    "the-record-of-the-segment-before",
)
_NOT_LOST = ("of-a-newer-release", "a-last-line-cut-off")


@pytest.mark.parametrize("case", [*_LOST, *_FAIL_CLOSED, *_NOT_LOST])
def test_missing_record_red(case, launch_repository, tmp_path, monkeypatch):
    limit = {"max_failed_rounds": 2 if case.startswith("past") else 1} if "limit" in case else None
    pinned = _Epics(launch_repository, tmp_path, values=limit)
    if case.startswith("past"):
        # The count of the story stands at the limit in the segment before this one, whose record is there.
        pinned.story_start(*_REVIEW)
        stopped = pinned.story_start(*_REVIEW)
        assert (stopped.code, stopped.out["checks"]["story"]["route"]) == (1, "failed-round-limit"), stopped.err
        _a_new_segment(pinned)
        assert pinned.story_start().out["checks"]["story"]["route"] == "failed-round-limit"
    else:
        _quiet(pinned.story_start(), pinned)
    _quiet(pinned.story_start(story=_SECOND), pinned)
    if case in _LOST:
        why = _damaged(pinned, case)
        for story in (_FIRST, _SECOND):
            _red_that_changes_nothing(pinned, why, story=story)
        return
    if case == "of-a-newer-release":
        # Its own refusal, as before: the release to install, in the words of the count of failed rounds, and no ruling.
        with open(pinned.tip_file, "ab") as out:
            out.write(b'{"schema": 2, "entry": "sample"}\n')
        for _start in range(2):
            held, seen = _left_as_it_is(pinned), pinned.story_start()
            [said] = seen.out["reasons"]
            assert (seen.code, seen.failing, seen.err, _record_check(seen)) == (1, [], f"{said}\n", _record_read(pinned))
            assert seen.out["checks"]["story"]["route"] == "failed-round-limit" and "tip ruling" not in said
            assert f"{pinned.tip_file}: a newer UCG release wrote this record" in said and "install that release or a later one" in said
            [line] = _checked(seen)["unread"]
            assert _checked(seen) == _check(None, unread=(line,), ok=True) and "install that release" in line
            assert _left_as_it_is(pinned) == held
        return
    if case == "a-last-line-cut-off":
        # It is no entry, and what stands before it is judged from.
        given, held = pinned.sha256(), pinned.tip_file.read_bytes()
        with open(pinned.tip_file, "ab") as out:
            out.write(b'{"entry":"story-st')
        incident = _incident(_MAIN, *pinned.rewrite(), given, _REWRITTEN)
        seen = pinned.story_start()
        assert _record_check(seen) == _record_read(pinned)
        assert (seen.failing, _checked(seen)) == ([_CHECK], _check(_tips_now(pinned), incident))
        assert seen.err.startswith(f"note: {pinned.tip_file}: ") and pinned.tip_file.read_bytes().startswith(held)
        return
    if case == "the-record-of-the-segment-before":
        why = _the_record_of_the_segment_before(pinned)
    elif case == "an-opening-entry-of-another-shape":
        why = _NO_OPENING
        pinned.edit(lambda entry: entry.update(protected_branches=["main"]))
    elif case == "an-entry-cut-off-and-nothing-else":
        why = "it holds no entry"
        pinned.tip_file.write_bytes(pinned.tip_file.read_bytes()[:40])
    else:
        why = _damaged(pinned, "a-line-that-is-no-entry-first" if case.startswith("not-read") else "gone")
    more = _REVIEW if "fix-round" in case else ()
    route = "story-boundary"
    if case.endswith("escalation"):
        _open_escalation(pinned)
        route = "decision-pending"
    _red_that_changes_nothing(pinned, why, *more, route=route)
    if case == "a-close-in-the-step-log-that-names-it":
        _no_close_takes_it(pinned, monkeypatch)
    if case == "a-call-that-starts-no-story":
        _red_that_changes_nothing(pinned, why, "--no-start")
        _red_that_changes_nothing(pinned, why, story=None, route=None)
    _red_that_changes_nothing(pinned, why, *more, route=route)


# The one function that says a record is lost, and what a twin holds in its place: no entry, and nothing said.
_THE_LOSS = ("    return TipRecord(path, [], None, why)\n", "    return TipRecord(path, [], None)\n")
_TAKEN_FOR_EMPTY = ("gone", "empty", "a-line-that-is-no-entry-first", "the-opening-entry-gone")


@pytest.mark.parametrize("case", _TAKEN_FOR_EMPTY)
def test_missing_record_twin(case, launch_repository, tmp_path):
    scripts = _kernel(tmp_path, _THE_LOSS, script="lib/launch_steps.py")
    pinned = _Epics(launch_repository, tmp_path, scripts)
    _quiet(pinned.story_start(), pinned)
    _quiet(pinned.story_start(story=_SECOND), pinned)
    pinned.rewrite()
    why = _damaged(pinned, case)
    seen = pinned.story_start()
    # The start passes with no RED of any kind, over a branch that was rewritten, and what the test above asks for fails.
    assert (seen.code, seen.out["armed"], seen.failing, seen.out["reasons"], seen.err) == (0, True, [], [], "")
    assert (_checked(seen)["found"], json.loads(pinned.tip_file.read_text(encoding="utf-8").splitlines()[-1])["reds"]) == ([], [])
    with pytest.raises(AssertionError):
        _is_lost(seen, pinned, why)
    # The shipped kernel is RED on what is left, a record that another start has begun again among them.
    (scripts / "lib" / "launch_steps.py").write_bytes((_SCRIPTS / "lib" / "launch_steps.py").read_bytes())
    _is_lost(pinned.story_start(), pinned, why if case == "a-line-that-is-no-entry-first" else _NO_OPENING)


# What says that a record opens with the entry of its own segment, and what each twin holds in its place.
_OPENS = {
    "another-entry-before-the-opening-one": ("for entry in entries[:1]:", "for entry in entries:"),
    "the-record-of-the-segment-before": ('if opened["segment"] != segment:', "if False:"),
}


@pytest.mark.parametrize("case", list(_OPENS))
def test_missing_record_opening_twin(case, launch_repository, tmp_path):
    """On a kernel that does not ask that, a start goes on."""
    pinned = _Epics(launch_repository, tmp_path, _kernel(tmp_path, _OPENS[case], script="lib/launch_steps.py"))
    _quiet(pinned.story_start(), pinned)
    if case in _LOST:
        why = _damaged(pinned, case)
    else:
        why = _the_record_of_the_segment_before(pinned)
    seen = pinned.story_start()
    _quiet(seen, pinned)
    with pytest.raises(AssertionError):
        _is_lost(seen, pinned, why)


@pytest.mark.parametrize("case", ["gone", "a-line-that-is-no-entry-first"])
def test_missing_record_names_exit(case, launch_repository, tmp_path):
    pinned = _Epics(launch_repository, tmp_path)
    pinned.launch()
    _quiet(pinned.story_start(), pinned)
    why = _damaged(pinned, case)
    pinned.amended()
    seen = pinned.story_start()
    _is_lost(seen, pinned, why)
    # The words, apart from the ones the helper spells the whole reason with.
    [said] = seen.out["reasons"]
    assert str(pinned.tip_file) in said and f"is lost: {why}." in said and said.endswith(_ESCALATE_FIRST), said
    way = "Way out: a tip ruling in `/ucg-resolve`, by which the operator accepts the commits the branches stand at now and which writes that record anew"
    assert way in said and "then make the same call again" in said and "answer it from a new Claude Code session" in said, said
    # The way out as it is printed, its first step in this session, whose run is open, and where the guard refuses it there,
    # in a new one.
    asked = _ruled(pinned, _WORDS)
    if case == "gone":
        printed = _written_anew(pinned, why)
    else:
        assert asked.returncode == 2 and "rule G-attended-step-03" in asked.stderr and "from a new Claude Code session" in asked.stderr, asked.stderr
        assert "accept: " not in asked.stderr and not pinned.step_log.exists()
        printed = _written_anew(pinned, why, session_id="sample-new-session")
    assert printed["segment-open"] == pinned.entries()[0]
    seen = _first_start(pinned, pinned.entries()[0])
    _quiet(seen, pinned)


def _hold(pinned: _Epics, tips: list[dict]) -> None:
    """The check of the test: the record holds a story start for each of `tips`, in order, with the commits it found."""
    assert [entry["tips"] for entry in pinned.starts()] == tips and pinned.entries()[0]["entry"] == "segment-open"


_STARTS_OVER_IT = (
    "    record_io.append(path, entry)\n    if stop is not None:\n",
    "    path.write_bytes(record_io.encode_line(entry))\n    if stop is not None:\n",
)


_NO_RED_START = (_STARTS_OVER_IT[0], _STARTS_OVER_IT[0].replace("    record_io.append(path, entry)", '    if not entry["reds"]:\n        record_io.append(path, entry)', 1))
_HOLDS = {
    "each-start": None,
    "a-red-start": None,
    "a-record-lost-between-two-starts": None,
    "seeded-each-start-writes-the-record-over": _STARTS_OVER_IT,
    "seeded-a-red-start-is-not-recorded": _NO_RED_START,
}


@pytest.mark.parametrize("case", list(_HOLDS))
def test_holds_every_story_start(case, launch_repository, tmp_path):
    scripts = _kernel(tmp_path, _HOLDS[case]) if case.startswith("seeded") else _SCRIPTS
    pinned, tips = _Epics(launch_repository, tmp_path, scripts, remote="origin"), []
    for story in (_FIRST, _SECOND, _FIRST, _THIRD):
        pinned.commit()
        pinned.pushed_by_another(f"Sample work of another clone before {story}")
        pinned.fetch()
        pinned.story_start(story=story)
        tips.append(_tips_kept(pinned, _tips_now(pinned)))
    assert len({json.dumps(held) for held in tips}) == 4
    if "red-start" in case:
        # A start that is RED is a start all the same: its entry holds what it found, the branch that moved too.
        _hold(pinned, tips)
        pinned.amended()
        seen = pinned.story_start()
        assert (seen.code, seen.failing) == (1, [_CHECK]), seen.out["reasons"]
        tips.append(_tips_kept(pinned, _tips_now(pinned)))
        assert tips[-1][_EPIC_BRANCH] == pinned.at(_EPIC_REF) != tips[-2][_EPIC_BRANCH]
    if case.startswith("seeded"):
        with pytest.raises(AssertionError):
            _hold(pinned, tips)
        return
    _hold(pinned, tips)
    if case != "a-record-lost-between-two-starts":
        return
    held = pinned.tip_file.read_bytes()
    why = _damaged(pinned, "gone")
    pinned.commit()
    # No record holds this start alone: it is not recorded, and the starts before it are not taken for none.
    _red_that_changes_nothing(pinned, why)
    pinned.tip_file.write_bytes(held)
    _quiet(pinned.story_start(), pinned)
    _hold(pinned, [*tips, _tips_kept(pinned, _tips_now(pinned))])


def _in_an_included_file(pinned: _Epics) -> None:
    (pinned.repo / ".git" / "sample-included").write_text("[core]\n\teditor = sample-editor\n", encoding="utf-8")
    pinned.git("config", "include.path", "sample-included")


def _set_twice(pinned: _Epics) -> None:
    for value in ("sample-one", "sample-other"):
        pinned.git("config", "--add", "credential.helper", value)


# Each key a configuration gains between two starts, how it comes there, and what a start then lists.
_KEYS = {
    "a-plain-key": (lambda pinned: pinned.git("config", "core.pager", "sample-pager"), ["core.pager"]),
    "a-key-with-a-subsection": (lambda pinned: pinned.git("config", "diff.Sample.Driver.textconv", "sample-tool"), ["diff.Sample.Driver.textconv"]),
    "a-key-in-other-letter-case": (lambda pinned: pinned.git("config", "Core.SSHCommand", "sample-ssh"), ["core.sshcommand"]),
    # What the included file holds is not listed, and the key that names it is.
    "a-key-in-a-file-the-configuration-includes": (_in_an_included_file, ["include.path"]),
    "a-key-set-twice": (_set_twice, ["credential.helper"]),
}
_NO_KEY_LISTED = ("_program_valued_git_keys(project_root),", "[],")


def _recorded(pinned: _Epics, keys: list[str], first: bool = False) -> None:
    """The check of the test: two starts, each armed, with no RED and no word of the keys, whose entries hold `keys`; the
    first of the two the first one in a record a ruling wrote where `first` is set."""
    for story in (_SECOND, _THIRD):
        seen = _first_start(pinned, pinned.entries()[0], story=story) if first and story == _SECOND else pinned.story_start(story=story)
        _quiet(seen, pinned)
        assert pinned.starts()[-1]["program_valued_git_keys"] == keys
        assert not any(key in json.dumps(seen.out) for key in keys), keys


@pytest.mark.parametrize("case", [*_KEYS, "a-key-removed", "a-record-a-ruling-wrote-anew", "seeded-no-key-listed"])
def test_program_keys_recorded_never_red(case, launch_repository, tmp_path):
    scripts = _kernel(tmp_path, _NO_KEY_LISTED) if case.startswith("seeded") else _SCRIPTS
    pinned = _Epics(launch_repository, tmp_path, scripts)
    _quiet(pinned.story_start(), pinned)
    assert pinned.starts()[-1]["program_valued_git_keys"] == []
    add, keys = _KEYS.get(case, _KEYS["a-plain-key"])
    add(pinned)
    # A key whose value is no program is none of them.
    pinned.git("config", "sample.name", "sample-value")
    if case.startswith("seeded"):
        with pytest.raises(AssertionError):
            _recorded(pinned, keys)
        return
    _recorded(pinned, keys)
    if case == "a-key-removed":
        pinned.git("config", "--unset", "core.pager")
        _recorded(pinned, [])
    elif case == "a-record-a-ruling-wrote-anew":
        # The keys the lost record held are recorded again by the starts after the ruling, one added since among them.
        pinned.git("config", "alias.sample", "!sample-tool")
        _written_anew(pinned, _damaged(pinned, "gone"))
        _recorded(pinned, ["alias.sample", *keys], first=True)
        assert len(pinned.starts()) == 2


@pytest.mark.parametrize("case", [*_LOST])
def test_missing_record_first_story_start_red(case, launch_repository, tmp_path):
    """Where the entry the segment's launch wrote should be: no start begins the record afresh."""
    pinned = _Epics(launch_repository, tmp_path, branch=False)
    pinned.launch()
    assert [entry["entry"] for entry in pinned.entries()] == ["segment-open", "branch-creation"]
    why = _damaged(pinned, case)
    for story in (_FIRST, _SECOND):
        _red_that_changes_nothing(pinned, why, story=story)


# A git that takes the tip record away as it is asked for {word}, and else does as it is asked.
_TAKES_IT_AWAY = """\
#!/bin/sh
for word in "$@"; do
  if [ "$word" = {word} ]; then
    /bin/rm -f '{record}'
  fi
done
exec '{git}' "$@"
"""


@pytest.mark.parametrize("word", ["for-each-ref", "config"])
def test_a_record_that_goes_while_a_start_runs(word, launch_repository, tmp_path):
    """There for the check and gone for the entry: the start refuses, and begins none."""
    pinned = _Epics(launch_repository, tmp_path)
    _quiet(pinned.story_start(), pinned)
    _git_in_place(pinned, _TAKES_IT_AWAY.replace("{word}", word).replace("{record}", str(pinned.tip_file)))
    seen = pinned.story_start(story=_SECOND)
    _git_again(pinned)
    assert (seen.code, seen.out) == (1, None) and not pinned.tip_file.exists()
    assert seen.err == (
        f"UltraCode-Goal: preflight_check.py could not record the story start: the tip record of the segment, {pinned.tip_file}, is "
        "lost: it is gone. Then make the same call again.\n"
    )
    _red_that_changes_nothing(pinned, "it is gone")


def test_a_close_before_the_ruling_explains_no_later_move(launch_repository, tmp_path):
    """As after a segment launch: the ruling accepts the commits the branches stand at, and a close explains what comes after
    it. The close of the Epic taken after the ruling does."""
    pinned = _Epics(launch_repository, tmp_path, branch=False)
    pinned.launch()
    for story in (_FIRST, _SECOND, _THIRD):
        _quiet(pinned.story_start(story=story), pinned)
    pinned.closed()
    pinned.git("checkout", "-q", "main")
    _after(pinned.closes()[-1]["written_at"])
    opened = _written_anew(pinned, _damaged(pinned, "gone"))["segment-open"]
    incident = pinned.delete(_EPIC_REF)
    seen = _first_start(pinned, opened)
    assert (seen.failing, _told(seen)) == (["branch", _CHECK], [_reason(incident)]), seen.out["reasons"]


def test_two_epics_from_end_to_end(launch_repository, tmp_path):
    """The moves of two runs as they go, one after the other: no start is RED."""
    pinned = _Epics(launch_repository, tmp_path, remote="origin", branch=False)
    more: tuple[str, ...] = ()
    for epic, stories, session in ((_EPIC, (_FIRST, _SECOND), "sample-session"), (_LATER_EPIC, (_LATER_FIRST, _LATER_SECOND), _LATER_RUN)):
        branch = f"ultracode/epic-{epic}"
        more = () if epic == _EPIC else (_LATER,)
        assert pinned.launch(epic, session=session)["created"] is True
        pinned.merging(f"Sample side work of {epic}")
        pinned.remediated(f"Sample setup of {epic}", session=session)
        for story in stories:
            _quiet(pinned.story_start(story=story, session_id=session), pinned, *more)
            pinned.commit(f"Sample work on {story}")
            pinned.amended()
            pinned.git("push", "-q", "origin", branch)
        pinned.closed(session)
        pinned.git("checkout", "-q", "main")
        pinned.git("push", "-q", "origin", f":refs/heads/{branch}")
        pinned.git("branch", "-D", branch)
    kinds = [entry["entry"] for entry in pinned.entries()]
    one_run = ["branch-creation", "remediation", "story-start", "story-start", "closing"]
    assert kinds == ["segment-open", *one_run, *one_run], kinds
    assert [entry["reds"] for entry in pinned.starts()] == [[]] * 4 and _incidents_of(pinned) == []
    # And from the branch of an Epic after them, with both gone.
    pinned.git("checkout", "-q", "-b", "ultracode/epic-60")
    _quiet(pinned.story_start(story="60-1-sample-story"), pinned, _LATER, "ultracode/epic-60")
    assert json.loads(pinned.tip_file.read_text(encoding="utf-8").splitlines()[-1])["reds"] == []
