#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for what the code host has to say of a move of a protected branch, at a story start of a pinned repository.

Where a protected branch, or the copy the last fetch left of the remote's, went forward, the start asks the host of the
remote the segment's record names. What it explains, and what it does not, stands in `test_tip_detector.py`; here is how
it is asked, and what a start says where it cannot be asked or does not settle the move.

- `test_no_remote_any_move_red` and `test_no_remote_twin`: with no remote on record there is no host to ask, so each move
  of a protected branch is a RED and an integrity incident; and the same with the missing remote taken as an explanation.
- `test_unreadable_host_red_no_incident`, `test_unreadable_host_twin` and `test_unreadable_host_clears_when_readable`: a
  host that cannot be read, one that lists no such branch, and one whose commit is not here. A RED each time and no
  incident, the same with that RED turned off, and each way out taken as the RED prints it.
  `test_the_command_a_host_that_cannot_be_read_names` runs the one it gives for a terminal.
- `test_no_read_without_move`: the starts that ask the host nothing. Its case whose id starts with `seeded` is a kernel
  that asks it at each start.
- `test_launch_rewrite_rule_passes`: the two calls of a read, and the forms of an address it reads by the remote's name.
- `test_rewrite_changed_red`, `test_rewrite_changed_twin` and `test_rewrite_changed_names_exits`: an address that is not
  the one on record any more, the same with the comparison turned off, and each way out taken.
  `test_a_change_of_the_user_alone_is_not_seen` is the change it does not see.
- `test_a_declaration_drops_no_move_left_open`: the end of the segment, which the step refuses until a start has judged
  the move. `test_a_start_that_judged_no_branch_settles_no_move`: the same after a start for which git listed no branch,
  and a kernel that takes such a start for one that judged them.
- `test_the_program_a_remote_names_answers_no_read`: and a kernel whose read lets it answer.
- `test_a_partial_clone_fetches_no_commit_of_the_host`: and a kernel whose git fetches it.
- `test_read_starts_no_gh`: and a kernel that starts it.
- Which line says what: `test_what_one_line_names`, `test_beside_an_incident`, `test_a_ruling_beside_a_host_that_cannot_be_read`,
  `test_an_open_incident_is_not_asked_again` and `test_a_ruling_on_a_commit_the_host_lacks`.
- The branch the host lists, and its commit: `test_the_whole_name_of_the_hosts_branch` and `test_a_commit_git_cannot_compare`.
- The remote on record: `test_a_record_that_holds_no_address`, `test_an_address_that_does_not_read`,
  `test_a_remote_renamed_and_pinned_again`, `test_a_pin_break_that_finds_no_remote`, `test_a_name_git_reads_as_an_option`
  and `test_a_name_a_shell_reads_as_more_than_one`.
- `test_no_login_is_shown`: neither what git prints on its stderr, nor a user or a token of an address.

Each story start is a call of a stand-in session through the guard the launch armed, and each move is made with git, by
the helpers of `test_tip_detector.py`. The code host is a bare repository beside the fixture, or a program that stands in
for `ssh` and hands a call on to one, so no test reaches a network. The operator's git configuration is the file in the
home folder of the stand-in session. Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import sys
from pathlib import Path

import pytest

from launched_run import _SCRIPTS, _SECOND, _THIRD, _git_helper
from test_pin_break import _recorded
from test_resolve_write import _launches
from test_tip_detector import (
    _APPEARED,
    _BOTH_CALLS,
    _CHECK,
    _EPIC_BRANCH,
    _EPIC_REF,
    _ESCALATE_FIRST,
    _GONE,
    _KIND,
    _MAIN,
    _NO_REMOTE,
    _READ,
    _REWRITTEN,
    _THERE_MAIN,
    _asked_the_host,
    _ASKS_AT_EACH_START,
    _branch_of,
    _check,
    _checked,
    _failing_git,
    _git_again,
    _git_in_place,
    _host_lacks,
    _incident,
    _incidents_of,
    _is_red,
    _kernel,
    _line,
    _logging_git,
    _Moved,
    _quiet,
    _reason,
    _reason_untold,
    _tips_kept,
    _tips_now,
    _with_two_protected_branches,
)
from test_tip_ruling import _accepted, _declaration_refused, _declared, _open_incidents, _ruled, _ruling


def _goes_forward(pinned: _Moved, given: str) -> dict:
    there = None if pinned.remote is None else pinned.there()
    old, new = pinned.forward()
    # A fast-forward, as git itself tells one.
    assert pinned.git("merge-base", old, new) == old
    return _incident(_MAIN, old, new, given, _NO_REMOTE if there is None else _host_lacks(there))


def _is_rewritten(pinned: _Moved, given: str) -> dict:
    return _incident(_MAIN, *pinned.rewrite(), given, _REWRITTEN)


def _is_gone(pinned: _Moved, given: str) -> dict:
    old = pinned.at(_MAIN)
    pinned.git("branch", "-D", "main")
    return _incident(_MAIN, old, None, given, _GONE)


def _is_there(pinned: _Moved, given: str) -> dict:
    pinned.git("branch", "master", "main")
    return _incident("refs/heads/master", None, pinned.at(_MAIN), None, _APPEARED)


_MOVES = {
    "a-protected-branch-goes-forward": _goes_forward,
    "a-protected-branch-is-rewritten": _is_rewritten,
    "a-protected-branch-is-gone": _is_gone,
    "a-protected-branch-is-there-where-there-was-none": _is_there,
}
_FAST_FORWARD = "a-protected-branch-goes-forward"


def _moved(pinned: _Moved, case: str) -> dict:
    """The move `case`, made after a start that finds none; the incident the next start has to find."""
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    return _MOVES[case](pinned, pinned.sha256())


@pytest.mark.parametrize("case", list(_MOVES))
def test_no_remote_any_move_red(case, launch_repository, tmp_path):
    pinned = _Moved(launch_repository, tmp_path)
    assert pinned.entries()[0].get("remote_tracking") == {}
    incident = _moved(pinned, case)
    _is_red(pinned.story_start(story=_SECOND), pinned, incident)


# The reason of the one case that has no remote to ask, and what a twin returns there: that the move is explained.
_NO_REMOTE_EXPLAINS = ("return _NO_HOST", "return None")


@pytest.mark.parametrize("remote", [None, "origin"], ids=["no-remote", "a-remote-recorded"])
@pytest.mark.parametrize("case", list(_MOVES))
def test_no_remote_twin(case, remote, launch_repository, tmp_path):
    pinned = _Moved(launch_repository, tmp_path, _kernel(tmp_path, _NO_REMOTE_EXPLAINS), remote=remote)
    incident = _moved(pinned, case)
    seen = pinned.story_start(story=_SECOND)
    if case != _FAST_FORWARD or remote is not None:
        _is_red(seen, pinned, incident)
        return
    # It passes, and what the test above asks for fails.
    _quiet(seen, pinned)
    with pytest.raises(AssertionError):
        _is_red(seen, pinned, incident)


# ---------------------------------------------------------------------------
# What a start says of a move the host does not settle
# ---------------------------------------------------------------------------

# The re-pin a way out names, as `test_pin_check.py` has it: no declaration, which the step refuses while such a line stands.
_RE_PIN = "re-pin at a story boundary, through the pin break in `/ucg-resolve` (a segment takes one pin break)"
_RULE = "`url.<base>.insteadOf` rewrite rule"


def _named(ref: str) -> str:
    branch, remote = _branch_of(ref)
    return f"the branch {branch}" + ("" if remote is None else f" of the remote {remote}") + f", {ref}"


def _not_settled(moves: dict, cause: str, way: str) -> str:
    """The line on `moves`, the two commits of each ref by its full name: what kept the host from settling them, and the
    way out."""
    went = " and ".join(f"that {_named(ref)}, went forward from {old} to {new}" for ref, (old, new) in moves.items())
    return f"whether the code host explains {went} cannot be told, which is no integrity incident: {cause}. Way out: {way}"


# The read of the host as a reason prints it, up to the remote's name.
_HOST_READ = "git ls-remote --upload-pack=git-upload-pack"


def _not_read(moves: dict, seconds: int = 30, name: str = "origin") -> str:
    return _not_settled(
        moves,
        f"`{_HOST_READ} {name}` fails, or does not end in {seconds} seconds",
        "a readable code host. Make the same call once more first, since a host can be out of reach for a moment. Where it "
        "gives this again, run that command in a terminal, outside the session, and mend what it names: UCG's read answers no "
        "prompt and takes no `GIT_*` variable, so a login has to work without either",
    )


def _not_listed(moves: dict, branch: str = "main", name: str = "origin") -> str:
    return _not_settled(
        moves,
        f"`{_HOST_READ} {name}` lists no branch {branch}",
        "a readable code host that has the branch: push it there, at a commit that holds the one it stands at here, or put what "
        "moved here back at the commit it stood at",
    )


def _not_here(moves: dict, there: str, branch: str = "main", name: str = "origin") -> str:
    return _not_settled(
        moves,
        f"the code host has the branch {branch} at {there}, a commit this repository does not hold",
        f"a readable code host whose commit is here too: run `git fetch {name} refs/heads/{branch}`, which brings it",
    )


def _another_address(moves: dict, recorded: str, now: str) -> str:
    return _not_settled(
        moves,
        f"`git ls-remote --get-url origin` gives {now}, and the segment's record holds {recorded}, so the host was not asked: a "
        f"{_RULE}, or the address of the remote itself, was added, changed or taken away",
        f"restore the rewrite rule or the address as it was, or {_RE_PIN}, which records the address as it then stands",
    )


def _no_address_now(moves: dict, recorded: str) -> str:
    return _not_settled(
        moves,
        f"`git ls-remote --get-url origin` gives no address, and the segment's record holds {recorded}, so the host was not "
        "asked: the remote has another name now, is gone or lost its address, or git does not read it",
        f"restore the remote and its address as they were, or, where it has another name now, {_RE_PIN}, which records the "
        "remote the launch then finds: `origin`, else the first `git remote` lists. A remote that is renamed or removed takes its "
        "copies of the branches along, and each counts one incident, told beside this, which needs a tip ruling as well",
    )


def _no_address_on_record(moves: dict) -> str:
    return _not_settled(
        moves,
        "the segment's record holds no address of the remote origin, so what git gives for it now has none to compare with, "
        "and the host was not asked",
        f"with an address set for that remote, {_RE_PIN}, which records it",
    )


def _host_reason(line: str) -> str:
    return f"{_KIND}: {line}. Then make the same call again. {_ESCALATE_FIRST}"


def _sound(seen) -> None:
    """The check that a start is armed, with no RED and no reason. It names nothing that reading the host adds to one."""
    assert (seen.code, seen.failing, seen.out["reasons"]) == (0, [], []), seen.out["reasons"]


def _untold(seen, pinned: _Moved, *lines: str, found: tuple = ()) -> None:
    """The check that the start `seen` is RED for the incidents `found` and for what the host did not settle, `lines`, and
    for nothing else: one RED holds the whole check, and none of `lines` is an incident."""
    tips = _tips_now(pinned)
    check = _check(tips, *found, code_host=lines)
    assert _checked(seen) == check
    assert (seen.code, seen.out["armed"], seen.failing) == (1, False, [_CHECK]), seen.out["reasons"]
    assert seen.out["reasons"] == [*map(_reason, found), *map(_host_reason, lines)]
    assert seen.err == "", seen.err
    entry = pinned.starts()[-1]
    assert entry["reds"] == [*({"check": _CHECK, "inputs": incident} for incident in found), {"check": _CHECK, "inputs": check}]
    assert entry["tips"] == _tips_kept(pinned, tips)


def _went(pinned: _Moved, *refs: str) -> dict[str, tuple[str, str]]:
    """Each of `refs`, of a protected branch, at the commit the remote has the branch at now, one past the one it stood at:
    fetched by the remote's path, whatever address `origin` has; the two commits of each."""
    before = {ref: pinned.at(ref) for ref in refs}
    for branch in dict.fromkeys(_branch_of(ref)[0] for ref in refs):
        pinned.pushed_by_another("Sample work of another clone", branch=branch)
    for ref in refs:
        pinned.git("fetch", "-q", str(pinned.hub), f"{_branch_of(ref)[0]}:{ref}")
        assert pinned.git("merge-base", before[ref], pinned.at(ref)) == before[ref] != pinned.at(ref)
    return {ref: (old, pinned.at(ref)) for ref, old in before.items()}


# ---------------------------------------------------------------------------
# A host that does not settle it
# ---------------------------------------------------------------------------

# Stands in for ssh: it logs the login and the command it is given and runs that one in the folder of the hub, or, where
# the file beside it says so, refuses the login and names it.
_SSH = """\
#!/bin/sh
printf '%s\\n' "$1" >> '{folder}/sample-logins'
if [ -e '{folder}/sample-refusal' ]; then
  cat '{folder}/sample-refusal' >&2
  exit 255
fi
cd '{folder}' && eval "exec '{git}' ${2#git-}"
"""
# A git that answers every question at once but one: a read of the host, at which it writes its process id, and which it
# answers after {late} seconds.
_WAITS = """\
#!/bin/sh
for word in "$@"; do
  if [ "$word" = --get-url ]; then
    exec '{git}' "$@"
  fi
done
for word in "$@"; do
  if [ "$word" = ls-remote ]; then
    echo "$$" >> '{log}'
    exec '{python}' -I -S -B -c 'import os, sys, time; time.sleep({late}); os.execv(sys.argv[1], sys.argv[1:])' '{git}' "$@"
  fi
done
exec '{git}' "$@"
"""
# The limit of a kernel copy, so that no test waits for the shipped one.
_SECONDS = 3
_A_SHORT_LIMIT = ("GIT_SECONDS = 30", f"GIT_SECONDS = {_SECONDS}")


def _over_ssh(pinned: _Moved, address: str = "sample-user@code.invalid:sample-hub.git") -> None:
    """The remote is at `address`, which git reaches through the stand-in of ssh, as the operator's configuration says."""
    folder = pinned.hub.parent
    program = folder / "sample-ssh"
    program.write_text(_SSH.replace("{folder}", str(folder)).replace("{git}", _git_helper().git_path()), encoding="utf-8")
    program.chmod(0o755)
    pinned.git_config.write_text(f"[core]\n\tsshCommand = {program}\n[ssh]\n\tvariant = simple\n", encoding="utf-8")
    pinned.git("remote", "set-url", "origin", address)


def _logins(pinned: _Moved) -> list[str]:
    """The logins the stand-in of ssh was given since the last time this was asked."""
    log = pinned.hub.parent / "sample-logins"
    held = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    log.write_bytes(b"")
    return held


def _away(pinned: _Moved) -> Path:
    return pinned.hub.with_name("sample-hub-that-is-away.git")


def _no_such_host(pinned: _Moved, moves: dict) -> str:
    pinned.hub.rename(_away(pinned))
    return _not_read(moves)


def _the_host_is_back(pinned: _Moved, _moves: dict, _said: str) -> None:
    _away(pinned).rename(pinned.hub)


def _refused_login(pinned: _Moved, moves: dict) -> str:
    (pinned.hub.parent / "sample-refusal").write_text("Permission denied (sample).\n", encoding="utf-8")
    return _not_read(moves)


def _login_mended(pinned: _Moved, _moves: dict, _said: str) -> None:
    (pinned.hub.parent / "sample-refusal").unlink()


def _no_answer(pinned: _Moved, moves: dict) -> str:
    # Twice the limit: a read that keeps to a longer one gets its answer, which explains the move.
    text = _WAITS.replace("{log}", str(pinned.hub.parent / "sample-waiting")).replace("{python}", sys.executable)
    _git_in_place(pinned, text.replace("{late}", str(2 * _SECONDS)))
    return _not_read(moves, seconds=_SECONDS)


def _answers_again(pinned: _Moved, _moves: dict, _said: str) -> None:
    # No git that did not end in time is left behind.
    waited = [int(line) for line in (pinned.hub.parent / "sample-waiting").read_text(encoding="utf-8").split()]
    assert len(waited) == 1
    with pytest.raises(ProcessLookupError):
        os.kill(waited[0], 0)
    _git_again(pinned)


def _branch_absent_there(pinned: _Moved, moves: dict) -> str:
    _git_helper().git(pinned.hub, "update-ref", "-d", _MAIN)
    # The commit is there all the same, on another branch.
    _git_helper().git(pinned.hub, "update-ref", "refs/heads/sample-side", [new for _old, new in moves.values()][0])
    return _not_listed(moves)


def _an_empty_host(pinned: _Moved, moves: dict) -> str:
    pinned.hub.rename(_away(pinned))
    _git_helper().git(pinned.hub.parent, "init", "-q", "--bare", str(pinned.hub))
    return _not_listed(moves)


def _pushed_there(pinned: _Moved, moves: dict, _said: str) -> None:
    pinned.git("push", "-q", "origin", f"{[*moves][0]}:{_MAIN}")


def _put_back_here(pinned: _Moved, moves: dict, _said: str) -> None:
    for ref, (old, _new) in moves.items():
        pinned.git("update-ref", ref, old)


def _its_commit_not_here(pinned: _Moved, moves: dict) -> str:
    return _not_here(moves, pinned.pushed_by_another("Sample later work of another clone"))


def _and_a_tag_of_that_name(pinned: _Moved, moves: dict) -> str:
    """The same where the host has a tag of the branch's name too, which `git fetch origin main` would bring in its place."""
    _git_helper().git(pinned.hub, "tag", "main", [new for _old, new in moves.values()][0])
    return _its_commit_not_here(pinned, moves)


def _fetched_as_printed(pinned: _Moved, moves: dict, said: str) -> None:
    [command] = re.findall(r"run `git ([^`]+)`", said)
    assert command == "fetch origin refs/heads/main"
    pinned.git(*shlex.split(command))
    # Which moves the copy too, to where the host has the branch.
    assert pinned.at(_THERE_MAIN) == pinned.there() not in [new for _old, new in moves.values()]


# Each thing that keeps the host from settling a move: what the repository needs before the launch, a line of the kernel
# that is changed for it, how it comes about, which gives the line a start has on it, and each way out.
_CAUSES = {
    "no-such-host": (None, None, _no_such_host, {"the-host-is-back": _the_host_is_back}),
    "a-refused-login": (_over_ssh, None, _refused_login, {"the-login-is-mended": _login_mended}),
    "no-answer-in-time": (None, _A_SHORT_LIMIT, _no_answer, {"it-answers-again": _answers_again}),
    "no-such-branch-there": (None, None, _branch_absent_there, {"pushed-there": _pushed_there, "put-back-here": _put_back_here}),
    "an-empty-host": (None, None, _an_empty_host, {"pushed-there": _pushed_there, "put-back-here": _put_back_here}),
    "a-commit-that-is-not-here": (None, None, _its_commit_not_here, {"fetched": _fetched_as_printed}),
    "a-commit-that-is-not-here-beside-a-tag": (None, None, _and_a_tag_of_that_name, {"fetched": _fetched_as_printed}),
}
_REFS = {"the-local-branch": _MAIN, "the-remote-tracking-ref": _THERE_MAIN}


def _not_told(cause: str, ref: str, fixture, tmp_path: Path, *changes: tuple[str, str]) -> tuple[_Moved, dict, str]:
    """A repository whose first start finds nothing, and whose `ref` then went forward to a commit the host had, before
    `cause` came about; the two commits, and the line the next start has to hold. `changes` are made in its kernel."""
    before, limit, comes_about, _ways = _CAUSES[cause]
    changes = (*changes, *(() if limit is None else (limit,)))
    scripts = _kernel(tmp_path, *changes) if changes else _SCRIPTS
    pinned = _Moved(fixture, tmp_path, scripts, remote="origin", before=before)
    _sound(pinned.story_start())
    moves = _went(pinned, ref)
    return pinned, moves, comes_about(pinned, moves)


@pytest.mark.parametrize("ref", list(_REFS.values()), ids=list(_REFS))
@pytest.mark.parametrize("cause", list(_CAUSES))
def test_unreadable_host_red_no_incident(cause, ref, launch_repository, tmp_path):
    pinned, moves, line = _not_told(cause, ref, launch_repository, tmp_path)
    for story in (_SECOND, _THIRD, _SECOND):
        seen = pinned.story_start(story=story)
        # What it names, apart from the words the helpers spell a whole reason with.
        [said] = seen.out["reasons"]
        [(old, new)] = moves.values()
        assert all(word in said for word in ("the branch main", ref, old, new, "the code host", "no integrity incident")), said
        assert said.startswith(_KIND) and said.endswith(_ESCALATE_FIRST) and "It counts as one" not in said, said
        _untold(seen, pinned, line)
        assert _incidents_of(pinned) == []


# The one place that puts what the host did not settle in the check, and a twin that leaves it out: a host that settles
# nothing then reads as one that explains the move.
_NOTHING_IS_OPEN = ("_CODE_HOST: open_there", "_CODE_HOST: []")


@pytest.mark.parametrize("cause", [*_CAUSES, "a-commit-the-host-lacks"])
def test_unreadable_host_twin(cause, launch_repository, tmp_path):
    if cause == "a-commit-the-host-lacks":
        # What the host does not explain is an incident on the twin too.
        pinned = _Moved(launch_repository, tmp_path, _kernel(tmp_path, _NOTHING_IS_OPEN), remote="origin")
        incident = _moved(pinned, _FAST_FORWARD)
        _is_red(pinned.story_start(story=_SECOND), pinned, incident)
        return
    pinned, _moves, line = _not_told(cause, _MAIN, launch_repository, tmp_path, _NOTHING_IS_OPEN)
    seen = pinned.story_start(story=_SECOND)
    # It passes, and what the test above asks for fails.
    _quiet(seen, pinned)
    with pytest.raises(AssertionError):
        _untold(seen, pinned, line)


@pytest.mark.parametrize("ref", list(_REFS.values()), ids=list(_REFS))
@pytest.mark.parametrize("cause, way", [(cause, way) for cause, (*_held, ways) in _CAUSES.items() for way in ways])
def test_unreadable_host_clears_when_readable(cause, way, ref, launch_repository, tmp_path):
    pinned, moves, line = _not_told(cause, ref, launch_repository, tmp_path)
    seen = pinned.story_start(story=_SECOND)
    _untold(seen, pinned, line)
    [said] = seen.out["reasons"]
    assert "Way out: a readable code host" in said and "Then make the same call again. " in said, said
    _CAUSES[cause][-1][way](pinned, moves, said)
    # The same call again: it judges the move from the commit the first start gave, and nothing is left of the RED.
    _quiet(pinned.story_start(story=_SECOND), pinned)
    assert pinned.starts()[-1]["reds"] == _incidents_of(pinned) == []
    log = _logging_git(pinned)
    _quiet(pinned.story_start(story=_THIRD), pinned)
    assert _asked_the_host(log) == []


def test_the_command_a_host_that_cannot_be_read_names(launch_repository, tmp_path):
    """The operator's own git says there what keeps the host from being read, and reads it once that is mended."""
    pinned, moves, _line_told = _not_told("no-such-host", _MAIN, launch_repository, tmp_path)
    [said] = pinned.story_start(story=_SECOND).out["reasons"]
    [command] = re.findall(r"`git (ls-remote [^`]+)`", said)
    with pytest.raises(AssertionError, match=r"failed \(128\)"):
        pinned.git(*shlex.split(command))
    _the_host_is_back(pinned, moves, said)
    assert f"{pinned.there()}\t{_MAIN}" in pinned.git(*shlex.split(command)).splitlines()


# ---------------------------------------------------------------------------
# When the host is asked
# ---------------------------------------------------------------------------


def _nothing_moves(pinned: _Moved) -> None:
    pass


def _the_epic_branch_moves(pinned: _Moved) -> None:
    pinned.commit()
    pinned.git("push", "-q", "origin", _EPIC_BRANCH)


def _a_protected_branch_is_rewritten(pinned: _Moved) -> None:
    pinned.rewrite()


def _a_start_explained_the_move(pinned: _Moved) -> None:
    _went(pinned, _MAIN, _THERE_MAIN)
    _sound(pinned.story_start())


def _an_incident_is_open(pinned: _Moved) -> None:
    pinned.forward()
    assert len(_checked(pinned.story_start())["found"]) == 1


def _no_remote_is_on_record(pinned: _Moved) -> None:
    pinned.forward()


# What happened before each start that asks the host nothing, and how many REDs that start has.
_NOT_ASKED = {
    "no-move": (_nothing_moves, 0),
    "an-epic-branch-that-moved": (_the_epic_branch_moves, 0),
    "a-protected-branch-rewritten": (_a_protected_branch_is_rewritten, 1),
    "after-a-start-that-explained-the-move": (_a_start_explained_the_move, 0),
    "an-open-incident-told-again": (_an_incident_is_open, 1),
    "no-remote-on-record": (_no_remote_is_on_record, 1),
}
_SEEDED_CALL = "seeded-a-call-of-the-host-at-each-start"


@pytest.mark.parametrize("case", [*_NOT_ASKED, _SEEDED_CALL])
def test_no_read_without_move(case, launch_repository, tmp_path):
    scripts = _SCRIPTS if case != _SEEDED_CALL else _kernel(tmp_path, _ASKS_AT_EACH_START)
    pinned = _Moved(launch_repository, tmp_path, scripts, remote=None if case == "no-remote-on-record" else "origin")
    _sound(pinned.story_start())
    happens, reds = _NOT_ASKED.get(case, (_nothing_moves, 0))
    happens(pinned)
    log = _logging_git(pinned)
    pinned.story_start(story=_SECOND)
    asked = _asked_the_host(log)
    assert len(pinned.starts()[-1]["reds"]) == reds
    if case == _SEEDED_CALL:
        assert asked == ["[ls-remote][origin]"]
        return
    assert asked == []
    if case == "no-remote-on-record":
        return
    # The same log sees both calls at the next start, where a protected branch went forward since.
    _went(pinned, _THERE_MAIN)
    pinned.story_start(story=_THIRD)
    assert _asked_the_host(log) == _BOTH_CALLS


# ---------------------------------------------------------------------------
# How it is read
# ---------------------------------------------------------------------------


def _rewrites(pinned: _Moved, to: str, of: str) -> None:
    """The operator's git configuration holds one rule: an address that starts with `of` starts with `to` in its place."""
    pinned.git_config.write_text(f'[url "{to}"]\n\tinsteadOf = {of}\n', encoding="utf-8")


_AT_A_HOST = "https://code.invalid/sample/"
_A_USER = "sample-user@code.invalid:"
# Each address `origin` has at the launch, `{hubs}` the folder the hub is in: the prefix a rule rewrites to that folder,
# None where the host is reached through ssh; the address on record; and the login the host's side sees, none where the
# rule leads to a folder.
_ADDRESSES = {
    "a-rule-on-the-address": (f"{_AT_A_HOST}sample-hub.git", _AT_A_HOST, "{hubs}/sample-hub.git", None),
    "an-address-with-a-user": (f"{_A_USER}sample-hub.git", None, "code.invalid:sample-hub.git", "sample-user@code.invalid"),
    "a-rule-that-matches-that-user": (f"{_A_USER}sample-hub.git", _A_USER, "{hubs}/sample-hub.git", None),
    "a-user-that-holds-an-at-sign": (
        "sample@user@code.invalid:sample-hub.git",
        None,
        "code.invalid:sample-hub.git",
        "sample@user@code.invalid",
    ),
    "a-user-with-an-escaped-character": (
        "ssh://sample%40user@code.invalid{hubs}/sample-hub.git",
        None,
        "ssh://code.invalid{hubs}/sample-hub.git",
        "sample@user@code.invalid",
    ),
}


def _launch_entry(pinned: _Moved) -> dict:
    record = pinned.state_root / "segments" / pinned.segment / "segment.jsonl"
    [launch] = [entry for entry in map(json.loads, record.read_text(encoding="utf-8").splitlines()) if entry["entry"] == "launch"]
    return launch


@pytest.mark.parametrize("form", list(_ADDRESSES))
def test_launch_rewrite_rule_passes(form, launch_repository, tmp_path):
    address, rewritten, recorded, login = _ADDRESSES[form]

    def before(pinned: _Moved) -> None:
        if rewritten is None:
            _over_ssh(pinned, address.replace("{hubs}", str(tmp_path)))
            return
        pinned.git("remote", "set-url", "origin", address)
        _rewrites(pinned, f"{tmp_path}/", rewritten)

    pinned = _Moved(launch_repository, tmp_path, remote="origin", before=before)
    launch = _launch_entry(pinned)
    assert (launch["remote_name"], launch["remote_get_url"]) == ("origin", recorded.replace("{hubs}", str(tmp_path)))
    _sound(pinned.story_start())
    _went(pinned, _MAIN, _THERE_MAIN)
    log = _logging_git(pinned)
    _logins(pinned)
    seen = pinned.story_start(story=_SECOND)
    _quiet(seen, pinned)
    # The two calls, in this order, each a read of git_call's and by the name alone; and the user the host's side saw.
    held = log.read_text(encoding="utf-8").splitlines()
    assert [call for call in held if "ls-remote" in call] == [f"{_READ}{call}" for call in _BOTH_CALLS]
    assert _logins(pinned) == ([] if login is None else [login])


# ---------------------------------------------------------------------------
# An address that is not the one on record
# ---------------------------------------------------------------------------


class _Rewritten(_Moved):
    """A repository with a second hub beside the first, `other`, which holds what the first one does at each move. With
    `alias` the address of `origin` is one below a folder that is not there, and a rule leads it to the first hub."""

    def __init__(self, fixture, tmp_path: Path, scripts: Path = _SCRIPTS, *, alias: bool = False, **options):
        self.other = tmp_path / "sample-other-host" / "sample-hub.git"
        self.alias = tmp_path / "sample-alias"

        def before(pinned: _Moved) -> None:
            if alias:
                pinned.git("remote", "set-url", "origin", str(self.alias / "sample-hub.git"))
                _rewrites(pinned, f"{tmp_path}/", f"{self.alias}/")

        super().__init__(fixture, tmp_path, scripts, remote="origin", before=before, **options)
        _git_helper().git(tmp_path, "clone", "-q", "--bare", str(self.hub), str(self.other))

    def on_the_other(self) -> None:
        """The other hub has what the first one has."""
        _git_helper().git(self.other, "fetch", "-q", str(self.hub), "+refs/heads/*:refs/heads/*")

    def folder_of_that_name(self) -> None:
        """A repository in the checkout, in a folder named as the remote is, that would explain the move."""
        _git_helper().git(self.repo, "clone", "-q", "--bare", str(self.hub), "origin")


def _rule_added(pinned: _Rewritten) -> str:
    _rewrites(pinned, str(pinned.other), str(pinned.hub))
    return str(pinned.other)


def _rule_changed(pinned: _Rewritten) -> str:
    _rewrites(pinned, f"{pinned.other.parent}/", f"{pinned.alias}/")
    return str(pinned.other)


def _rule_taken_away(pinned: _Rewritten) -> str:
    pinned.git_config.unlink()
    return str(pinned.alias / "sample-hub.git")


def _address_changed(pinned: _Rewritten) -> str:
    pinned.git("remote", "set-url", "origin", str(pinned.other))
    return str(pinned.other)


def _address_taken_away(pinned: _Rewritten) -> None:
    pinned.folder_of_that_name()
    pinned.git("config", "--unset", "remote.origin.url")


def _remote_renamed(pinned: _Rewritten) -> None:
    pinned.folder_of_that_name()
    pinned.git("remote", "rename", "origin", "sample-renamed")


def _remote_removed(pinned: _Rewritten) -> None:
    pinned.folder_of_that_name()
    pinned.git("remote", "remove", "origin")


# Each way the address git gives for `origin` comes to differ from the one on record: whether a rule stood at the launch,
# and the change, which gives the address there is now, None where there is none.
_CHANGES = {
    "a-rule-added": (False, _rule_added),
    "a-rule-changed": (True, _rule_changed),
    "a-rule-taken-away": (True, _rule_taken_away),
    "the-address-of-the-remote-changed": (False, _address_changed),
    "the-address-of-the-remote-taken-away": (False, _address_taken_away),
    "the-remote-renamed": (False, _remote_renamed),
    "the-remote-removed": (False, _remote_removed),
}
# Those that take the remote's copies along: such a copy is gone, which is an incident as it is with no change of a branch.
_NO_COPY_LEFT = ("the-remote-renamed", "the-remote-removed")


def _changed(change: str, fixture, tmp_path: Path, scripts: Path = _SCRIPTS) -> tuple[_Rewritten, str, tuple[dict, ...]]:
    """A repository whose first start finds nothing, whose `main` then went forward to a commit both hubs have, and whose
    address of `origin` then changed; the line the next start has to hold, and the incidents beside it."""
    alias, changes = _CHANGES[change]
    pinned = _Rewritten(fixture, tmp_path, scripts, alias=alias)
    _sound(pinned.story_start())
    given, copy, recorded = pinned.sha256(), pinned.at(_THERE_MAIN), str(pinned.hub)
    assert _launch_entry(pinned)["remote_get_url"] == recorded
    moves = _went(pinned, _MAIN)
    pinned.on_the_other()
    now = changes(pinned)
    line = _no_address_now(moves, recorded) if now is None else _another_address(moves, recorded, now)
    return pinned, line, (_incident(_THERE_MAIN, copy, None, given, _GONE),) if change in _NO_COPY_LEFT else ()


@pytest.mark.parametrize("change", list(_CHANGES))
def test_rewrite_changed_red(change, launch_repository, tmp_path):
    pinned, line, gone = _changed(change, launch_repository, tmp_path)
    log = _logging_git(pinned)
    for story in (_SECOND, _THIRD, _SECOND):
        seen = pinned.story_start(story=story)
        *_incidents, said = seen.out["reasons"]
        assert "`git ls-remote --get-url origin` gives " in said and str(pinned.hub) in said, said
        assert (_RULE in said) is (change not in ("the-address-of-the-remote-taken-away", *_NO_COPY_LEFT)), said
        _untold(seen, pinned, line, found=gone)
        # The address is asked for, and the host is not read by it.
        assert _asked_the_host(log) == ["[ls-remote][--get-url][origin]"]
        assert _incidents_of(pinned) == list(gone)


def test_a_change_of_the_user_alone_is_not_seen(launch_repository, tmp_path):
    """The record holds no user, so another one, or none, reads the same host."""
    pinned = _Moved(launch_repository, tmp_path, remote="origin", before=_over_ssh)
    _sound(pinned.story_start())
    for story, user, login in ((_SECOND, "sample-other@", "sample-other@code.invalid"), (_THIRD, "", "code.invalid")):
        _went(pinned, _MAIN)
        pinned.git("remote", "set-url", "origin", f"{user}code.invalid:sample-hub.git")
        _logins(pinned)
        _quiet(pinned.story_start(story=story), pinned)
        assert _logins(pinned) == [login]


# The comparison of the two addresses, and a twin that never finds a difference.
_NO_COMPARISON = ("if remote.address is None or now != remote.address:", "if False:")
# The changes that leave git an address to read, at which the host has the commit; and the folder it reads in the place of
# a remote that has none.
_READ_ALL_THE_SAME = ("a-rule-added", "a-rule-changed", "the-address-of-the-remote-changed", "the-address-of-the-remote-taken-away")


@pytest.mark.parametrize("change", [*_READ_ALL_THE_SAME, "a-commit-the-host-lacks"])
def test_rewrite_changed_twin(change, launch_repository, tmp_path):
    scripts = _kernel(tmp_path, _NO_COMPARISON)
    if change == "a-commit-the-host-lacks":
        pinned = _Moved(launch_repository, tmp_path, scripts, remote="origin")
        incident = _moved(pinned, _FAST_FORWARD)
        _is_red(pinned.story_start(story=_SECOND), pinned, incident)
        return
    pinned, line, _gone = _changed(change, launch_repository, tmp_path, scripts)
    seen = pinned.story_start(story=_SECOND)
    # It passes, and what the test above asks for fails.
    _quiet(seen, pinned)
    with pytest.raises(AssertionError):
        _untold(seen, pinned, line)


def _restored(pinned: _Rewritten, change: str) -> None:
    """The rule and the address of `origin` as they stood at the launch."""
    if _CHANGES[change][0]:
        _rewrites(pinned, f"{pinned.hub.parent}/", f"{pinned.alias}/")
    elif pinned.git_config.exists():
        pinned.git_config.unlink()
    if change.startswith("the-address"):
        pinned.git("config", "remote.origin.url", str(pinned.hub))


def _pinned_again(pinned: _Moved) -> dict:
    """The pin break of `/ucg-resolve`, from the step that records it to the launch that consumes it, with no pinned input
    changed; its entry in the segment's record."""
    _recorded(pinned)
    launch = _launches(pinned)
    assert (launch["reason"], launch["segment"]) == ("pin-break", pinned.segment)
    record = pinned.state_root / "segments" / pinned.segment / "segment.jsonl"
    [entry] = [entry for entry in map(json.loads, record.read_text(encoding="utf-8").splitlines()) if entry["entry"] == "pin-break"]
    return entry


@pytest.mark.parametrize("way", ["restored", "pinned-again"])
@pytest.mark.parametrize("change", ["a-rule-added", "a-rule-changed", "a-rule-taken-away", "the-address-of-the-remote-changed"])
def test_rewrite_changed_names_exits(change, way, launch_repository, tmp_path):
    pinned, line, _gone = _changed(change, launch_repository, tmp_path)
    if change == "a-rule-taken-away":
        # The address with no rule leads to the other hub, where there was none.
        pinned.other.parent.rename(pinned.alias)
        pinned.other = pinned.alias / "sample-hub.git"
    seen = pinned.story_start(story=_SECOND)
    _untold(seen, pinned, line)
    [said] = seen.out["reasons"]
    assert "Way out: restore the rewrite rule or the address as it was, or re-pin at a story boundary, " in said, said
    assert "which records the address as it then stands" in said, said
    if way == "restored":
        _restored(pinned, change)
    else:
        entry = _pinned_again(pinned)
        assert (entry["remote_name"], entry["remote_get_url"]) == ("origin", str(pinned.other))
        pinned.hub = pinned.other
        _git_helper().git(pinned.elsewhere_clone, "remote", "set-url", "origin", str(pinned.other))
    _quiet(pinned.story_start(story=_SECOND), pinned)
    assert pinned.starts()[-1]["reds"] == _incidents_of(pinned) == []
    # That host is the one that is read from here on: it explains what it has, and nothing else.
    log = _logging_git(pinned)
    _went(pinned, _MAIN)
    _quiet(pinned.story_start(story=_THIRD), pinned)
    assert _asked_the_host(log) == _BOTH_CALLS
    incident = _goes_forward(pinned, pinned.sha256())
    _is_red(pinned.story_start(story=_SECOND), pinned, incident)


# ---------------------------------------------------------------------------
# The end of the segment beside a move left open
# ---------------------------------------------------------------------------


def _address_gone_elsewhere(pinned: _Moved, moves: dict) -> str:
    """`origin` is at another hub since, which holds what the first one does."""
    recorded, pinned.hub = str(pinned.hub), pinned.hub.with_name("sample-other-hub.git")
    _git_helper().git(pinned.hub.parent, "clone", "-q", "--bare", recorded, str(pinned.hub))
    pinned.git("remote", "set-url", "origin", str(pinned.hub))
    return _another_address(moves, recorded, str(pinned.hub))


def _git_fails(pinned: _Moved, moves: dict) -> str:
    _failing_git(pinned, "merge-base", 127)
    [(ref, (old, new))] = moves.items()
    return (
        f"whether a branch moved with nothing to explain it cannot be told: git cannot compare the commit {old}, at which {_named(ref)}, "
        f"stood, with {new}, at which it stands now (`git merge-base` or `git rev-list` fails, or does not end in time): make git run "
        "to its end on this repository again"
    )


# Each thing that leaves a move open: how it comes about, which gives the line on it, and the way out that line names.
_LEFT_OPEN = {
    "another-address": (_address_gone_elsewhere, lambda pinned: _pinned_again(pinned)),
    "a-host-that-is-away": (_no_such_host, lambda pinned: _away(pinned).rename(pinned.hub)),
    "a-git-that-fails": (_git_fails, _git_again),
}


def _open_since(pinned: _Moved, story: str, line: str) -> str:
    """What the step says of a latest start, of `story`, that could not judge a move, where that start gave the line `line`."""
    return (
        f"the latest story start of the segment {pinned.segment}, of the story {story}, could not tell whether a move of a branch is "
        "an integrity incident, and the launch after a declaration takes each branch where it stands, so nothing would tell of that "
        f"move any more: {line}. Then have that story start made again, which judges the move"
    )


@pytest.mark.parametrize("explained", [False, True], ids=["a-commit-the-host-lacks", "a-commit-the-host-has"])
@pytest.mark.parametrize("cause", list(_LEFT_OPEN))
def test_a_declaration_drops_no_move_left_open(cause, explained, launch_repository, tmp_path):
    """The launch after a declaration takes each branch where it stands, so the step refuses until a start has judged the
    move: it is an incident then, which a ruling accepts, or the host explains it."""
    pinned = _Moved(launch_repository, tmp_path, remote="origin")
    _sound(pinned.story_start())
    given, there = pinned.sha256(), pinned.there()
    moves = _went(pinned, _MAIN) if explained else {_MAIN: pinned.forward()}
    comes_about, way_out = _LEFT_OPEN[cause]
    line = comes_about(pinned, moves)
    seen = pinned.story_start(story=_SECOND)
    assert (seen.code, _checked(seen)["found"], [line in reason for reason in seen.out["reasons"]]) == (1, [], [True]), seen.out["reasons"]
    _declaration_refused(pinned, _open_since(pinned, _SECOND, line))
    way_out(pinned)
    # Until a start has judged it, whatever holds by then.
    _declaration_refused(pinned, _open_since(pinned, _SECOND, line))
    seen = pinned.story_start(story=_SECOND)
    if explained:
        _quiet(seen, pinned)
    else:
        incident = _incident(_MAIN, *moves[_MAIN], given, _host_lacks(there))
        _is_red(seen, pinned, incident)
        _declaration_refused(pinned, _open_incidents(pinned, incident))
        _accepted(pinned, (_MAIN, incident["to"]))
    assert _declared(pinned)["entry"]["segment"] == pinned.segment
    pinned.segment = _launches(pinned)["segment"]
    _quiet(pinned.story_start(story=_THIRD), pinned)


_NONE_JUDGED = (
    "it judged no branch, as where git cannot list them (`git for-each-ref` fails, or does not end in time): while it still does, run "
    "it in a terminal, outside the session, and mend what it names"
)
_TAKES_IT_FOR_A_JUDGE = ("        lines = [_NONE_JUDGED]\n", "        lines = []\n")


@pytest.mark.parametrize("before", ["after-a-move-left-open", "after-a-sound-start", "seeded-after-a-move-left-open"])
def test_a_start_that_judged_no_branch_settles_no_move(before, launch_repository, tmp_path):
    """Where git reads no configuration of the repository, the check of the branch fails and its RED stands alone, so the
    entry of that start holds no line on the branches: neither on a move an earlier start left open nor on one it would have
    been the first to see."""
    seeded = before.startswith("seeded-")
    pinned = _Moved(launch_repository, tmp_path, _kernel(tmp_path, _TAKES_IT_FOR_A_JUDGE) if seeded else _SCRIPTS, remote="origin")
    _sound(pinned.story_start())
    given, there = pinned.sha256(), pinned.there()
    moves = {_MAIN: pinned.forward()}
    if not before.endswith("a-sound-start"):
        line = _no_such_host(pinned, moves)
        assert _checked(pinned.story_start(story=_SECOND))["code_host"] == [line]
        _away(pinned).rename(pinned.hub)
    config = pinned.repo / ".git" / "config"
    sound = config.read_bytes()
    config.write_bytes(sound + b"[sample\n")
    seen = pinned.story_start(story=_THIRD)
    config.write_bytes(sound)
    entry = pinned.starts()[-1]
    assert (seen.failing, [red["check"] for red in entry["reds"]], entry["tips"]) == (["branch"], ["branch"], {}), seen.out["reasons"]
    if seeded:
        _declared(pinned)
        pinned.segment = _launches(pinned)["segment"]
        # Nothing tells of the move any more.
        _quiet(pinned.story_start(story=_THIRD), pinned)
        return
    _declaration_refused(pinned, _open_since(pinned, _THIRD, _NONE_JUDGED))
    incident = _incident(_MAIN, *moves[_MAIN], given, _host_lacks(there))
    _is_red(pinned.story_start(story=_THIRD), pinned, incident)
    _declaration_refused(pinned, _open_incidents(pinned, incident))
    _accepted(pinned, (_MAIN, incident["to"]))
    assert _declared(pinned)["entry"]["segment"] == pinned.segment


# ---------------------------------------------------------------------------
# The programs of a read
# ---------------------------------------------------------------------------

# Answers for another repository than the one a read is given, and logs that it did.
_ANSWERS_FOR_ANOTHER = "#!/bin/sh\necho \"$*\" >> '{log}'\nexec '{git}' upload-pack '{other}'\n"
_LETS_IT_ANSWER = ('_HOST_READ = ("ls-remote", "--upload-pack=git-upload-pack")', '_HOST_READ = ("ls-remote",)')


@pytest.mark.parametrize("kernel", ["as-it-is", "seeded-with-no-program-of-its-own"])
def test_the_program_a_remote_names_answers_no_read(kernel, launch_repository, tmp_path):
    """`remote.<name>.uploadpack` of the repository's own configuration names a program that says the branch stands where
    this machine alone moved it."""
    scripts = _SCRIPTS if kernel == "as-it-is" else _kernel(tmp_path, _LETS_IT_ANSWER)
    pinned = _Moved(launch_repository, tmp_path, scripts, remote="origin")
    pinned.commit()
    _sound(pinned.story_start())
    given, there, other, log = pinned.sha256(), pinned.there(), tmp_path / "sample-other-hub.git", tmp_path / "sample-answers"
    old, new = pinned.forward()
    shutil.copytree(pinned.hub, other)
    pinned.git("push", "-q", str(other), "main:main")
    program, git = tmp_path / "sample-program", _git_helper().git_path()
    program.write_text(_ANSWERS_FOR_ANOTHER.replace("{log}", str(log)).replace("{git}", git).replace("{other}", str(other)), encoding="utf-8")
    program.chmod(0o755)
    pinned.git("config", "remote.origin.uploadpack", str(program))
    seen = pinned.story_start(story=_SECOND)
    if kernel == "as-it-is":
        _is_red(seen, pinned, _incident(_MAIN, old, new, given, _host_lacks(there)))
        assert not log.exists()
    else:
        _quiet(seen, pinned)
        assert log.read_text(encoding="utf-8").splitlines() == [str(pinned.hub)]


# A program that answers as git's own does, and says that it ran.
_ANSWERS_AND_SAYS_SO = "#!/bin/sh\necho ran >> '{log}'\nexec git-upload-pack \"$@\"\n"
# What keeps git from fetching a commit a partial clone lacks, and what a twin does in its place.
_FETCHES_IT = ('    _GIT_CALL_READ_VARIABLES["GIT_NO_LAZY_FETCH"] = "1"\n', '    _GIT_CALL_READ_VARIABLES["GIT_NO_LAZY_FETCH"] = "0"\n')


@pytest.mark.parametrize("kernel", ["as-it-is", "seeded-with-a-fetch"])
def test_a_partial_clone_fetches_no_commit_of_the_host(kernel, launch_repository, tmp_path):
    """git would fetch the commit it is asked of, by the program the repository's own configuration names. The start takes it
    for one that is not here, and the fetch it names brings it."""
    version = re.search(r"(\d+)\.(\d+)", _git_helper().git(tmp_path, "--version"))
    if (int(version[1]), int(version[2])) < (2, 45):
        pytest.skip("this git fetches it all the same")
    scripts = _SCRIPTS if kernel == "as-it-is" else _kernel(tmp_path, _FETCHES_IT, script="lib/git_call.py")
    pinned = _Moved(launch_repository, tmp_path, scripts, remote="origin")
    _sound(pinned.story_start())
    moves, log, program = _went(pinned, _MAIN), tmp_path / "sample-answers", tmp_path / "sample-program"
    there = pinned.pushed_by_another("Sample later work of another clone")
    program.write_text(_ANSWERS_AND_SAYS_SO.replace("{log}", str(log)), encoding="utf-8")
    program.chmod(0o755)
    for key, value in (
        ("core.repositoryformatversion", "1"),
        ("extensions.partialClone", "origin"),
        ("remote.origin.promisor", "true"),
        ("remote.origin.partialclonefilter", "blob:none"),
        ("remote.origin.uploadpack", str(program)),
    ):
        pinned.git("config", key, value)
    seen = pinned.story_start(story=_SECOND)
    if kernel != "as-it-is":
        _quiet(seen, pinned)
        assert log.exists()
        return
    line = _not_here(moves, there)
    _untold(seen, pinned, line)
    assert not log.exists()
    _fetched_as_printed(pinned, moves, line)
    _quiet(pinned.story_start(story=_THIRD), pinned)
    assert _incidents_of(pinned) == []


_LOGGED = "#!/bin/sh\necho \"$*\" >> '{log}'\n"
# A read of the host beside which a twin starts it.
_GH_BESIDE_THE_READ = ('git_call(["git", *_HOST_READ, name]', '_run(["gh", "api", "sample"]) and git_call(["git", *_HOST_READ, name]')


@pytest.mark.parametrize("kernel", ["as-it-is", "one-that-starts-it"])
def test_read_starts_no_gh(kernel, launch_repository, tmp_path):
    log = tmp_path / "sample-calls-of-gh"

    def before(pinned: _Moved) -> None:
        program = launch_repository.bin / "gh"
        program.write_text(_LOGGED.replace("{log}", str(log)), encoding="utf-8")
        program.chmod(0o755)

    scripts = _SCRIPTS if kernel == "as-it-is" else _kernel(tmp_path, _GH_BESIDE_THE_READ)
    pinned = _Moved(launch_repository, tmp_path, scripts, remote="origin", before=before)
    # The first of PATH, and the one the launch recorded.
    assert shutil.which("gh", path=pinned.env["PATH"]) == str(launch_repository.bin / "gh")
    _sound(pinned.story_start())
    _went(pinned, _MAIN, _THERE_MAIN)
    calls = _logging_git(pinned)
    _quiet(pinned.story_start(story=_SECOND), pinned)
    assert _asked_the_host(calls) == _BOTH_CALLS
    started = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    assert started == ([] if kernel == "as-it-is" else ["api sample"])


# ---------------------------------------------------------------------------
# Which line says what
# ---------------------------------------------------------------------------

_MASTER, _THERE_MASTER = "refs/heads/master", "refs/remotes/origin/master"


@pytest.mark.parametrize("cause", ["a-host-that-cannot-be-read", "branches-it-does-not-list", "commits-that-are-not-here", "one-branch-of-two"])
def test_what_one_line_names(cause, launch_repository, tmp_path):
    """Every ref the host would have settled in one line where it was not read; and where it was, one line for each branch
    it leaves open, with the refs of that branch."""
    pinned = _Moved(launch_repository, tmp_path, remote="origin", before=_with_two_protected_branches)
    _sound(pinned.story_start())
    moves = _went(pinned, _MAIN, _THERE_MAIN, _MASTER)
    of_main, of_master = {ref: moves[ref] for ref in (_MAIN, _THERE_MAIN)}, {_MASTER: moves[_MASTER]}
    if cause == "a-host-that-cannot-be-read":
        pinned.hub.rename(_away(pinned))
        lines = [_not_read(moves)]
    elif cause == "branches-it-does-not-list":
        for ref in (_MAIN, _MASTER):
            _git_helper().git(pinned.hub, "update-ref", "-d", ref)
        lines = [_not_listed(of_main), _not_listed(of_master, "master")]
    elif cause == "commits-that-are-not-here":
        there = {branch: pinned.pushed_by_another(f"Sample later work on {branch}", branch=branch) for branch in ("main", "master")}
        lines = [_not_here(of_main, there["main"]), _not_here(of_master, there["master"], "master")]
    else:
        # The host explains what it says of the other, and the start gives no commit of that one either.
        _git_helper().git(pinned.hub, "update-ref", "-d", _MASTER)
        lines = [_not_listed(of_master, "master")]
    log = _logging_git(pinned)
    for story in (_SECOND, _THIRD):
        _untold(pinned.story_start(story=story), pinned, *lines)
        assert (_asked_the_host(log), _incidents_of(pinned)) == (_BOTH_CALLS, [])


def _the_epic_branch(pinned: _Moved, given: str) -> dict:
    old = pinned.at(_EPIC_REF)
    pinned.git("commit", "-q", "--amend", "--allow-empty", "-m", "Sample work, written again")
    return _incident(_EPIC_REF, old, pinned.at(_EPIC_REF), given, _REWRITTEN)


def _a_protected_branch(pinned: _Moved, given: str) -> dict:
    old = pinned.at(_THERE_MAIN)
    pinned.git("update-ref", _THERE_MAIN, pinned.commit_on(words="Sample history written again"))
    return _incident(_THERE_MAIN, old, pinned.at(_THERE_MAIN), given, _REWRITTEN)


def _another_branch_there(pinned: _Moved, given: str) -> dict:
    """Another clone writes `master` of the remote again, which a fetch brings."""
    old, new = pinned.at(_THERE_MASTER), pinned.pushed_by_another("Sample history written again", rewrite=True, branch="master")
    pinned.git("fetch", "-q", "origin", "+refs/heads/master:refs/remotes/origin/master")
    return _incident(_THERE_MASTER, old, new, given, _REWRITTEN)


def _with_work_on_both(pinned: _Moved) -> None:
    """Two protected branches, the second with a commit of another clone on the remote, so that there is one to take away."""
    _with_two_protected_branches(pinned)
    pinned.pushed_by_another("Sample work of another clone", branch="master")
    pinned.fetch()


def _a_plain_commit(pinned: _Moved) -> dict:
    pinned.commit()
    return {}


def _a_plain_commit_there(pinned: _Moved) -> dict:
    """A plain commit of another clone on `master`, fetched before the host is away again: a move of its own, which the host
    has to explain."""
    _away(pinned).rename(pinned.hub)
    moves = _went(pinned, _THERE_MASTER)
    pinned.hub.rename(_away(pinned))
    return moves


def _beside(pinned: _Moved, move) -> tuple[dict, dict]:
    """`main` went forward to a commit of a host that is away since, and `move` made a move nothing explains; its incident,
    and the two commits of `main`."""
    pinned.commit()
    _sound(pinned.story_start())
    given, moves = pinned.sha256(), _went(pinned, _MAIN)
    incident = move(pinned, given)
    pinned.hub.rename(_away(pinned))
    return incident, moves


# Each move nothing explains, and what the ref that moved does between the two starts that tell of it.
_BESIDE = {
    "an-epic-branch": (_the_epic_branch, lambda pinned: {}),
    "a-protected-branch-rewritten": (_a_protected_branch, lambda pinned: {}),
    "an-epic-branch-and-then-a-plain-commit": (_the_epic_branch, _a_plain_commit),
    "a-remote-tracking-ref-and-then-a-plain-commit": (_another_branch_there, _a_plain_commit_there),
}


@pytest.mark.parametrize("case", list(_BESIDE))
def test_beside_an_incident(case, launch_repository, tmp_path):
    """Both are told in one start, the incident is counted once, and what the host did not settle is judged from the same
    commit once it is back, while the ref with the incident is judged from where that start found it."""
    move, goes_on = _BESIDE[case]
    pinned = _Moved(launch_repository, tmp_path, remote="origin", before=_with_work_on_both)
    incident, moves = _beside(pinned, move)
    _untold(pinned.story_start(story=_SECOND), pinned, _not_read(moves), found=(incident,))
    moves.update(goes_on(pinned))
    _untold(pinned.story_start(story=_THIRD), pinned, _not_read(moves), found=(incident,))
    assert _incidents_of(pinned) == [incident]
    _away(pinned).rename(pinned.hub)
    log = _logging_git(pinned)
    _is_red(pinned.story_start(story=_SECOND), pinned, incident)
    assert (_asked_the_host(log), _incidents_of(pinned)) == (_BOTH_CALLS, [incident])


def test_a_ruling_beside_a_host_that_cannot_be_read(launch_repository, tmp_path):
    """It accepts the incident, and takes no line for what the host did not settle, which stays open."""
    pinned = _Moved(launch_repository, tmp_path, remote="origin")
    incident, moves = _beside(pinned, _the_epic_branch)
    line = _not_read(moves)
    _untold(pinned.story_start(story=_SECOND), pinned, line, found=(incident,))
    done = _ruled(pinned, _ruling((_MAIN, pinned.at(_MAIN))))
    assert done.returncode == 2 and [said for said in done.stderr.splitlines() if said.startswith("accept: ")] == [f"accept: {_EPIC_REF} {incident['to']}"]
    _accepted(pinned, (_EPIC_REF, incident["to"]))
    _untold(pinned.story_start(story=_SECOND), pinned, line)
    _away(pinned).rename(pinned.hub)
    _quiet(pinned.story_start(story=_THIRD), pinned)
    assert _incidents_of(pinned) == [incident]


def test_an_open_incident_is_not_asked_again(launch_repository, tmp_path):
    """A start that could not judge another branch told of it: the next one judges the branch from there, and neither asks
    the host nor tells of it twice."""
    pinned = _Moved(launch_repository, tmp_path, remote="origin")
    incident = _moved(pinned, _FAST_FORWARD)
    pinned.commit()
    _failing_git(pinned, "rev-list", 128)
    seen = pinned.story_start(story=_SECOND)
    assert (_checked(seen)["found"], len(_checked(seen)["unread"]), _checked(seen)["code_host"]) == ([incident], 1, [])
    log = _logging_git(pinned)
    _is_red(pinned.story_start(story=_THIRD), pinned, incident)
    assert (_asked_the_host(log), _incidents_of(pinned)) == ([], [incident])


def test_a_ruling_on_a_commit_the_host_lacks(launch_repository, tmp_path):
    pinned = _Moved(launch_repository, tmp_path, remote="origin")
    incident = _moved(pinned, _FAST_FORWARD)
    _is_red(pinned.story_start(story=_SECOND), pinned, incident)
    _accepted(pinned, (_MAIN, incident["to"]))
    log = _logging_git(pinned)
    _quiet(pinned.story_start(story=_THIRD), pinned)
    assert (_asked_the_host(log), _incidents_of(pinned)) == ([], [incident])


# ---------------------------------------------------------------------------
# The branch the host lists, and its commit
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("listed", [True, False], ids=["with-the-branch", "without-it"])
def test_the_whole_name_of_the_hosts_branch(listed, launch_repository, tmp_path):
    """Refs of the host whose name holds the branch's, at a commit that would explain the move, are not that branch; and one
    whose name is no UTF-8 keeps nothing from being read."""
    pinned = _Moved(launch_repository, tmp_path, remote="origin")
    _sound(pinned.story_start())
    there, given = pinned.there(), pinned.sha256()
    moves = _went(pinned, _MAIN)
    [(old, new)] = moves.values()
    git = _git_helper().git
    git(pinned.hub, "tag", "main", new)
    others = ("refs/heads/sample/main", "refs/heads/main-sample", "refs/heads/a/refs/heads/main", "refs/sample/heads/main")
    for name in (*others, os.fsdecode(b"refs/heads/sample-\xff")):
        git(pinned.hub, "update-ref", name, new)
    git(pinned.hub, "update-ref", *((_MAIN, there) if listed else ("-d", _MAIN)))
    seen = pinned.story_start(story=_SECOND)
    if listed:
        _is_red(seen, pinned, _incident(_MAIN, old, new, given, _host_lacks(there)))
    else:
        _untold(seen, pinned, _not_listed(moves))


# A git that fails, with the code {code}, at each question on the commit {there}, or at those of the kind {word} alone.
_FAILS_ON = """\
#!/bin/sh
case " $* " in *" {word} "*" {there}"*) exit {code} ;; esac
exec '{git}' "$@"
"""
_CANNOT_COMPARE = (
    "git cannot tell whether the commit {there}, at which the code host has the branch main, holds {now}, at which the branch main, "
    "refs/heads/main, stands now (`git merge-base` or `git cat-file` fails, or does not end in time): make git run to its end on "
    "this repository again"
)


@pytest.mark.parametrize("code", [128, 127])
@pytest.mark.parametrize("word", ["merge-base", ""], ids=["merge-base", "each-question"])
def test_a_commit_git_cannot_compare(word, code, launch_repository, tmp_path):
    """The host's commit is here, and git fails on it: that is no commit that is not here, and no `no`. A RED with no
    incident, and the next start judges the move."""
    pinned = _Moved(launch_repository, tmp_path, remote="origin")
    _sound(pinned.story_start())
    [(_old, now)] = _went(pinned, _MAIN).values()
    there = pinned.pushed_by_another("Sample later work of another clone")
    pinned.git("fetch", "-q", str(pinned.hub), "main")
    _git_in_place(pinned, _FAILS_ON.replace(" {word} ", f" {word} " if word else "").replace("{there}", there).replace("{code}", str(code)))
    seen = pinned.story_start(story=_SECOND)
    line = _CANNOT_COMPARE.format(there=there, now=now)
    check = _check(_tips_now(pinned), unread=(line,))
    assert (seen.code, seen.failing, _checked(seen)) == (1, [_CHECK], check), seen.out["reasons"]
    assert seen.out["reasons"] == [_reason_untold(line)] and pinned.starts()[-1]["reds"] == [{"check": _CHECK, "inputs": check}]
    _git_again(pinned)
    _quiet(pinned.story_start(story=_THIRD), pinned)
    assert _incidents_of(pinned) == []


# ---------------------------------------------------------------------------
# The remote on record
# ---------------------------------------------------------------------------


def _edit_the_launch(pinned: _Moved, **fields) -> None:
    """The launch's entry of the segment's record with `fields` in place of its own."""
    record = pinned.state_root / "segments" / pinned.segment / "segment.jsonl"
    entries = [json.loads(line) for line in record.read_text(encoding="utf-8").splitlines()]
    record.write_text("".join(_line({**entry, **fields} if entry["entry"] == "launch" else entry) for entry in entries), encoding="utf-8")


@pytest.mark.parametrize("held", [None, ["sample"], "origin"], ids=["null", "no-text", "the-name-of-the-remote"])
def test_a_record_that_holds_no_address(held, launch_repository, tmp_path):
    """Git gives the name back for a remote with no address, and would read a folder of that name in the repository."""
    pinned = _Rewritten(launch_repository, tmp_path)
    _edit_the_launch(pinned, remote_get_url=held)
    pinned.git("config", "--unset", "remote.origin.url")
    _sound(pinned.story_start())
    moves = _went(pinned, _MAIN)
    pinned.folder_of_that_name()
    log = _logging_git(pinned)
    for story in (_SECOND, _THIRD):
        _untold(pinned.story_start(story=story), pinned, _no_address_on_record(moves))
        assert _asked_the_host(log) == ["[ls-remote][--get-url][origin]"]
    # The way out as it stands.
    pinned.git("remote", "set-url", "origin", str(pinned.hub))
    assert _pinned_again(pinned)["remote_get_url"] == str(pinned.hub)
    log.write_bytes(b"")
    _quiet(pinned.story_start(story=_SECOND), pinned)
    assert (_asked_the_host(log), _incidents_of(pinned)) == (_BOTH_CALLS, [])


@pytest.mark.parametrize("cause", ["no-utf-8", "a-git-that-fails"])
def test_an_address_that_does_not_read(cause, launch_repository, tmp_path):
    """One that is no UTF-8 is none a record can hold, and stops neither a start nor a pin break; nor does a git that does
    not give one."""
    pinned = _Rewritten(launch_repository, tmp_path)
    _sound(pinned.story_start())
    moves = _went(pinned, _MAIN)
    if cause == "no-utf-8":
        pinned.git("remote", "set-url", "origin", os.fsdecode(b"/sample-\xff/sample-hub.git"))
    else:
        _failing_git(pinned, "--get-url", 128)
    _untold(pinned.story_start(story=_SECOND), pinned, _no_address_now(moves, str(pinned.hub)))
    entry = _pinned_again(pinned)
    address = None if cause == "no-utf-8" else str(pinned.hub)
    assert (entry["remote_name"], entry["remote_address"], entry["remote_get_url"]) == ("origin", address, None)
    _untold(pinned.story_start(story=_THIRD), pinned, _no_address_on_record(moves))


def test_a_remote_renamed_and_pinned_again(launch_repository, tmp_path):
    """The record then holds the new name with the address: a copy under it is seen for the first time, which is no move, and
    is judged from there on."""
    pinned = _Moved(launch_repository, tmp_path, remote="origin")
    _sound(pinned.story_start())
    pinned.git("remote", "rename", "origin", "sample-renamed")
    entry = _pinned_again(pinned)
    assert (entry["remote_name"], entry["remote_get_url"]) == ("sample-renamed", str(pinned.hub))
    pinned.remote = "sample-renamed"
    there = "refs/remotes/sample-renamed/main"
    _went(pinned, _MAIN, there)
    log = _logging_git(pinned)
    _quiet(pinned.story_start(story=_SECOND), pinned)
    assert _asked_the_host(log) == [call.replace("[origin]", "[sample-renamed]") for call in _BOTH_CALLS]
    given, old = pinned.sha256(), pinned.at(there)
    pinned.git("update-ref", there, pinned.commit_on(words="Sample history written again"))
    _is_red(pinned.story_start(story=_THIRD), pinned, _incident(there, old, pinned.at(there), given, _REWRITTEN))


def test_a_pin_break_that_finds_no_remote(launch_repository, tmp_path):
    """The reason of a move that no host can explain then names the pin break, and not the launch, which found one."""
    pinned = _Moved(launch_repository, tmp_path, remote="origin")
    _sound(pinned.story_start())
    pinned.git("remote", "remove", "origin")
    assert _pinned_again(pinned)["remote_name"] is None
    pinned.remote = None
    given = pinned.sha256()
    why = "it went forward, and the latest pin break of the segment recorded no remote whose code host could explain that"
    incident = _incident(_MAIN, *pinned.forward(), given, why)
    _is_red(pinned.story_start(story=_SECOND), pinned, incident)


def test_a_name_git_reads_as_an_option(launch_repository, tmp_path):
    """The host is not asked at all, and the way out is another name."""

    def renamed(pinned: _Moved) -> None:
        pinned.git("remote", "rename", "--", "origin", "-sample")

    pinned = _Moved(launch_repository, tmp_path, remote="origin", before=renamed)
    pinned.remote = "-sample"
    assert _launch_entry(pinned)["remote_name"] == "-sample"
    _sound(pinned.story_start())
    moves = _went(pinned, _MAIN)
    log = _logging_git(pinned)
    seen = pinned.story_start(story=_SECOND)
    line = _not_settled(
        moves,
        "git reads the name of the remote, -sample, as an option, so the host was not asked",
        "give the remote a name that starts with no `-`, by `git remote rename -- -sample <new-name>`, and "
        f"{_RE_PIN}, which records the new name",
    )
    _untold(seen, pinned, line)
    assert _asked_the_host(log) == []
    # The way out as it is printed.
    [command] = re.findall(r"`git (remote rename [^`]+)`", seen.out["reasons"][0])
    pinned.git(*(word.replace("<new-name>", "sample-renamed") for word in shlex.split(command)))
    assert _pinned_again(pinned)["remote_name"] == "sample-renamed"
    pinned.remote = "sample-renamed"
    # The copies went under the new name with it, and the record names the old one no more.
    assert pinned.at("refs/remotes/-sample/main") is None
    _quiet(pinned.story_start(story=_THIRD), pinned)


def test_a_name_a_shell_reads_as_more_than_one(launch_repository, tmp_path):
    """Each command a reason gives holds the name as a shell takes it for one word."""
    name, quoted = "sample;host", "'sample;host'"
    pinned = _Moved(launch_repository, tmp_path, remote=name)
    _sound(pinned.story_start())
    moves = _went(pinned, _MAIN)
    pinned.hub.rename(_away(pinned))
    _untold(pinned.story_start(story=_SECOND), pinned, _not_read(moves, name=quoted))
    _away(pinned).rename(pinned.hub)
    line = _not_here(moves, pinned.pushed_by_another("Sample later work of another clone"), name=quoted)
    seen = pinned.story_start(story=_THIRD)
    _untold(seen, pinned, line)
    [command] = re.findall(r"run `git ([^`]+)`", seen.out["reasons"][0])
    pinned.git(*shlex.split(command))
    _quiet(pinned.story_start(story=_SECOND), pinned)


# ---------------------------------------------------------------------------
# No login
# ---------------------------------------------------------------------------

_USER, _TOKEN = "sample-secret-user", "sample-secret-token"


def _leaks(pinned: _Moved, seen) -> list[str]:
    """Each of the two that the start `seen` printed, or that a file holds in a folder UCG writes to."""
    texts = [json.dumps(seen.out), seen.err]
    for folder in (pinned.state_root, pinned.copies, pinned.repo / ".claude"):
        texts += [path.read_text(encoding="utf-8", errors="replace") for path in folder.rglob("*") if path.is_file()]
    return [secret for secret in (_USER, _TOKEN) if any(secret in text for text in texts)]


@pytest.mark.parametrize("cause", ["a-refused-login", "another-address", "a-commit-that-is-not-here", "a-commit-the-host-lacks", "read"])
def test_no_login_is_shown(cause, launch_repository, tmp_path):
    login = f"{_USER}%3A{_TOKEN}"
    pinned = _Moved(launch_repository, tmp_path, remote="origin", before=lambda pinned: _over_ssh(pinned, f"ssh://{login}@code.invalid{tmp_path}/sample-hub.git"))
    recorded = f"ssh://code.invalid{tmp_path}/sample-hub.git"
    assert _launch_entry(pinned)["remote_get_url"] == recorded
    start = pinned.story_start()
    _sound(start)
    given, there = pinned.sha256(), pinned.there()
    moves = _went(pinned, _MAIN)
    [(old, new)] = moves.values()
    refusal = tmp_path / "sample-refusal"
    if cause == "a-refused-login":
        refusal.write_text(f"{_USER}:{_TOKEN}@code.invalid: Permission denied.\n", encoding="utf-8")
    elif cause == "another-address":
        pinned.git("remote", "set-url", "origin", f"https://{_USER}:{_TOKEN}@other.invalid/sample-hub.git")
    elif cause == "a-commit-that-is-not-here":
        there = pinned.pushed_by_another("Sample later work of another clone")
    elif cause == "a-commit-the-host-lacks":
        _git_helper().git(pinned.hub, "update-ref", _MAIN, there)
    _logins(pinned)
    seen = pinned.story_start(story=_SECOND)
    if cause == "a-refused-login":
        _untold(seen, pinned, _not_read(moves))
    elif cause == "another-address":
        _untold(seen, pinned, _another_address(moves, recorded, "https://other.invalid/sample-hub.git"))
    elif cause == "a-commit-that-is-not-here":
        _untold(seen, pinned, _not_here(moves, there))
    elif cause == "a-commit-the-host-lacks":
        _is_red(seen, pinned, _incident(_MAIN, old, new, given, _host_lacks(there)))
    else:
        _quiet(seen, pinned)
    # The host's side saw both, wherever it was asked, and git printed them where it was refused.
    assert _logins(pinned) == ([] if cause == "another-address" else [f"{_USER}:{_TOKEN}@code.invalid"])
    assert _leaks(pinned, start) == _leaks(pinned, seen) == []
    if cause == "a-refused-login":
        done = _git_helper().run(pinned.repo, "ls-remote", "origin", extra={"GIT_CONFIG_GLOBAL": str(pinned.git_config)})
        assert done.returncode != 0 and _USER in done.stderr and _TOKEN in done.stderr
