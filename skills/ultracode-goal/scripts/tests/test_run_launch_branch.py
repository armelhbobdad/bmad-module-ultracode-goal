#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the Epic branch the launch of a UCG run, `run_launch.py`, puts the checkout on.

Before it records the run, the launch creates the Epic branch where it is
absent, with a creation entry in the tip record, and switches to it.

- `test_creates_epic_branch_with_entry`: with no Epic branch, the launch
  creates it at the run's base, switches to it and appends one creation entry to
  the tip record, with the branch's name and tip. The base is the tip of the
  protected branch HEAD is on, the one protected branch the repository has where
  HEAD is on another branch or on none, or the branch `--base` names; never the
  other branch HEAD is on.
- `test_epic_branch_takes_the_default_name`: where the segment record holds no
  prefix, the branch has the default one.
- `test_epic_branch_that_exists_is_only_switched_to`: one that exists keeps its
  tip and gets no creation entry, whatever `--base` names; nor does one at the
  very commit the checkout is on, which the launch switches to all the same.
- `test_commits_only_a_detached_head_holds_are_named`: where HEAD was on no
  branch, the launch prints what git says of the commits the switch left, with
  the command that keeps them; where it was on one, nothing.
- `test_refused_where_the_base_is_not_known`: with HEAD on another branch and
  two protected branches, or none, or with a `--base` that names no commit, the
  launch exits 1, names `--base` and writes nothing.
- `test_refused_where_git_cannot_switch`: so does one whose checkout git cannot
  move, with git's own words.
- `test_no_branch_is_made_where_the_tip_record_takes_no_entry`: nor does git
  make the branch where that record is lost or closed to writes; the launch
  names the tip ruling, or the file's rights.
- `test_branch_made_beside_a_failing_hook_keeps_its_entry`: where the
  repository's own hook fails after git made the branch, the branch has its
  entry and no run is recorded, and the same launch made again goes through.
- `test_branch_comes_before_the_run`: a launch that cannot write its launch
  entry leaves the branch with its entry, and no run.

Each call is made as `launched_run.py` says. Every name, key and value is
invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone

import pytest
from launched_run import (
    _EPIC,
    _Pinned,
    _SCRIPT,
    _git_helper,
    _time_in,
)

# The run values the segment record holds in these cases: neither is the default.
_VALUES = {"epic_branch_prefix": "sample-epic/", "protected_branches": ["main", "sample-release"]}
_BRANCH = f"sample-epic/{_EPIC}"
# The branch the checkout is on when the launch starts (None for none), whether the repository holds the second
# protected branch, the branch `--base` names, and the branch whose tip the Epic branch starts at.
_STARTS = {
    "on-a-protected-branch": ("main", False, None, "main"),
    "on-the-second-protected-branch": ("sample-release", True, None, "sample-release"),
    "on-another-branch": ("sample-work", False, None, "main"),
    "on-no-branch": (None, False, None, "main"),
    "on-another-branch-with-a-base-named": ("sample-work", True, "sample-release", "sample-release"),
    "on-a-protected-branch-with-another-base-named": ("main", False, "sample-base", "sample-base"),
}


def _start(pinned: _Pinned, at: str | None, second: bool) -> dict[str, str]:
    """Give the repository the branches `sample-work` and `sample-base`, with `second` the second protected branch too,
    each at a commit of its own, and put the checkout on the branch `at`, or on the commit of `sample-work` and no
    branch where it is None; the commit of every branch, no two of them the same."""
    git = _git_helper().git
    for name in ["sample-work", "sample-base", *(["sample-release"] if second else [])]:
        git(pinned.repo, "switch", "-q", "main")
        pinned.branch_of_its_own(name)
    git(pinned.repo, "switch", "-q", *(["--detach", "sample-work"] if at is None else [at]))
    tips = pinned.tips()
    assert len(set(tips.values())) == len(tips)
    return tips


@pytest.mark.parametrize("case", list(_STARTS))
def test_creates_epic_branch_with_entry(case, launch_repository, tmp_path):
    at, second, base, expected = _STARTS[case]
    pinned = _Pinned(launch_repository, tmp_path, branch=False, values=_VALUES)
    before = _start(pinned, at, second)
    # Work nobody committed goes with the checkout.
    (pinned.repo / "pytest.ini").write_text("[pytest]\n# a sample change\n", encoding="utf-8")
    (pinned.repo / "sample-new.txt").write_text("new\n", encoding="utf-8")
    started = datetime.now(timezone.utc)
    seen = pinned.launched(pinned.call(pinned.words(*([] if base is None else ["--base", base]))))
    assert pinned.on() == (_BRANCH, before[expected])
    assert pinned.tips() == {**before, _BRANCH: before[expected]}
    [entry] = pinned.created()
    branch = {"name": _BRANCH, "tip": before[expected]}
    assert entry == {"schema": 1, "entry": "branch-creation", "epic_branch": branch, "written_at": _time_in(entry, started)}
    assert json.loads(seen.done.stdout)["epic_branch"] == {**branch, "created": True}
    assert len(pinned.records()) == 1 and len(pinned.chain()) == 1
    assert (pinned.repo / "pytest.ini").read_text(encoding="utf-8").endswith("# a sample change\n")
    assert (pinned.repo / "sample-new.txt").is_file()


@pytest.mark.parametrize("at", ["on-no-branch", "on-a-branch"])
def test_commits_only_a_detached_head_holds_are_named(at, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    git = _git_helper().git
    if at == "on-no-branch":
        git(pinned.repo, "switch", "-q", "--detach", "main")
        (pinned.repo / "sample.txt").write_text("on no branch\n", encoding="utf-8")
        git(pinned.repo, "add", "sample.txt")
        git(pinned.repo, "commit", "-q", "-m", "Sample work on no branch")
    else:
        git(pinned.repo, "switch", "-q", "main")
    left = git(pinned.repo, "rev-parse", "--short", "HEAD").strip()
    seen = pinned.launched(pinned.call())
    assert pinned.on()[0] == f"ultracode/epic-{_EPIC}"
    if at == "on-a-branch":
        assert seen.done.stderr == ""
        return
    assert f"{left} Sample work on no branch" in seen.done.stderr and f"git branch <new-branch-name> {left}" in seen.done.stderr


def test_epic_branch_takes_the_default_name(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path, branch=False)
    tip = pinned.tips()["main"]
    pinned.launched(pinned.call())
    assert pinned.on() == (f"ultracode/epic-{_EPIC}", tip)
    [entry] = pinned.created()
    assert entry["epic_branch"] == {"name": f"ultracode/epic-{_EPIC}", "tip": tip}


@pytest.mark.parametrize("at", ["main", "sample-work", _BRANCH])
def test_epic_branch_that_exists_is_only_switched_to(at, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path, branch=False, values=_VALUES)
    tip = pinned.branch_of_its_own(_BRANCH)
    before = _start(pinned, at, False)
    log = tmp_path / "hook-log"
    pinned.checkout_hook(log, 0)
    seen = pinned.launched(pinned.call(pinned.words("--base", "sample-base")))
    assert pinned.on() == (_BRANCH, tip)
    # The switch runs the repository's own hook; where the checkout is on the branch, git moves nothing.
    assert log.exists() is (at != _BRANCH)
    assert pinned.tips() == before
    assert pinned.created() == []
    assert json.loads(seen.done.stdout)["epic_branch"] == {"name": _BRANCH, "tip": tip, "created": False}
    assert len(pinned.records()) == 1


def test_epic_branch_at_the_commit_the_checkout_is_on_is_switched_to(launch_repository, tmp_path):
    # A launch cut off after git made the branch leaves one with no commit of its own.
    pinned = _Pinned(launch_repository, tmp_path, branch=False, values=_VALUES)
    tip = pinned.tips()["main"]
    _git_helper().git(pinned.repo, "branch", _BRANCH, "main")
    pinned.launched(pinned.call())
    assert pinned.on() == (_BRANCH, tip)
    assert pinned.created() == []


def test_another_epics_branch_is_not_this_ones(launch_repository, tmp_path):
    # Its name starts with this Epic's branch, and the checkout is on it.
    pinned = _Pinned(launch_repository, tmp_path, branch=False, values=_VALUES)
    other = pinned.branch_of_its_own(f"{_BRANCH}2")
    tip = pinned.tips()["main"]
    pinned.launched(pinned.call())
    assert pinned.on() == (_BRANCH, tip)
    assert pinned.tips()[f"{_BRANCH}2"] == other
    assert [entry["epic_branch"] for entry in pinned.created()] == [{"name": _BRANCH, "tip": tip}]


def _changed_by_a_refused_launch(pinned: _Pinned, *more: str) -> tuple[list[str], str]:
    """The files of the repository, its common dir among them, and of the state root that a launch with the words `more`
    changed, what the guard makes for its slot aside, and what it said: it must exit 1."""
    before = pinned.files()
    done = pinned.session(pinned.call(pinned.words(*more))).done
    after = pinned.files()
    assert (done.returncode, done.stdout) == (1, ""), done.stderr
    assert _SCRIPT in done.stderr and "Traceback" not in done.stderr
    changed = {path for path in before.keys() | after.keys() if before.get(path) != after.get(path)}
    return sorted(changed - {str(pinned.runs), str(pinned.slots), f"{pinned.slots}.lock"}), done.stderr


@pytest.mark.parametrize("case", ["two-protected-branches", "no-protected-branch", "a-base-that-names-nothing"])
def test_refused_where_the_base_is_not_known(case, launch_repository, tmp_path):
    values = dict(_VALUES, protected_branches=["sample-trunk"]) if case == "no-protected-branch" else _VALUES
    pinned = _Pinned(launch_repository, tmp_path, branch=False, values=values)
    _start(pinned, "main" if case == "a-base-that-names-nothing" else "sample-work", True)
    more = ["--base", "sample-nowhere"] if case == "a-base-that-names-nothing" else []
    changed, said = _changed_by_a_refused_launch(pinned, *more)
    assert changed == []
    named = {"two-protected-branches": ["main", "sample-release"], "no-protected-branch": ["sample-trunk"]}
    assert [name for name in ["--base", *named.get(case, ["sample-nowhere"])] if name not in said] == []


def test_refused_where_git_cannot_switch(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path, branch=False, values=_VALUES)
    before = _start(pinned, "main", False)
    # The base holds another file at this path, which git will not write over.
    (pinned.repo / "sample.txt").write_text("nobody committed this\n", encoding="utf-8")
    changed, said = _changed_by_a_refused_launch(pinned, "--base", "sample-base")
    assert changed == []
    assert "sample.txt" in said
    assert pinned.on() == ("main", before["main"])


_RULING = "Way out: a tip ruling in `/ucg-resolve`, by which"
# What stands at the path of the segment's tip record, None for nothing, and what the refusal says of it.
_NO_RECORD = {
    "gone": (None, ["is lost: it is gone", _RULING]),
    "empty": (b"", ["is lost: it holds no entry", _RULING]),
    "with-a-line-that-is-no-entry": (b"sample\n", ["is lost: line 1", _RULING]),
    "closed-to-writes": (b"", ["cannot be written", "Way out: make it readable and writable for this account again"]),
}


@pytest.mark.parametrize("case", list(_NO_RECORD))
def test_no_branch_is_made_where_the_tip_record_takes_no_entry(case, launch_repository, tmp_path):
    if case == "closed-to-writes" and os.geteuid() == 0:
        pytest.skip("root writes to a file that refuses writes")
    pinned = _Pinned(launch_repository, tmp_path, branch=False, values=_VALUES)
    before, tip = pinned.tips(), pinned.state_root / "tip" / f"{pinned.segment}.jsonl"
    left, says = _NO_RECORD[case]
    if case == "closed-to-writes":
        tip.chmod(0o444)
    elif left is None:
        tip.unlink()
    else:
        tip.write_bytes(left + (tip.read_bytes() if left else b""))
    changed, said = _changed_by_a_refused_launch(pinned)
    assert (changed, pinned.tips()) == ([], before)
    assert f"git was not asked to make the Epic branch {_BRANCH}: " in said and str(tip) in said
    assert [text for text in says if text not in said] == []


def test_branch_made_beside_a_failing_hook_keeps_its_entry(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path, branch=False, values=_VALUES)
    tip = pinned.tips()["main"]
    pinned.checkout_hook(tmp_path / "hook-log", 3)
    done = pinned.session(pinned.call()).done
    assert (done.returncode, done.stdout) == (1, "")
    assert "sample hook words" in done.stderr and "Traceback" not in done.stderr
    assert pinned.on() == (_BRANCH, tip)
    assert [entry["epic_branch"] for entry in pinned.created()] == [{"name": _BRANCH, "tip": tip}]
    assert pinned.records() == {} and pinned.chain() == []
    pinned.launched(pinned.call())
    assert len(pinned.created()) == 1 and len(pinned.records()) == 1
    # The checkout was on the branch already, so git moved nothing and ran no hook.
    assert (tmp_path / "hook-log").read_text(encoding="utf-8") == "ran\n"


def test_branch_comes_before_the_run(launch_repository, tmp_path):
    if os.geteuid() == 0:
        pytest.skip("root writes to a file that refuses writes")
    pinned = _Pinned(launch_repository, tmp_path, branch=False, values=_VALUES)
    tip = pinned.tips()["main"]
    pinned.chain_file.touch()
    pinned.chain_file.chmod(0o444)
    done = pinned.session(pinned.call()).done
    assert (done.returncode, done.stdout) == (1, "")
    assert pinned.records() == {} and pinned.chain() == []
    assert pinned.on() == (_BRANCH, tip)
    assert [entry["epic_branch"] for entry in pinned.created()] == [{"name": _BRANCH, "tip": tip}]
