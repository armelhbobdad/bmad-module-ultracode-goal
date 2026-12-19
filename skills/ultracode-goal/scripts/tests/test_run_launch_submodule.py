#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the submodules of a checkout the launch of a UCG run, `run_launch.py`, moves to the Epic branch.

git's own switch leaves a submodule at the commit it stood at, so the first
commit made on the Epic branch would record the pointer of the branch left.

- `test_submodule_follows_the_branch`: the launch moves a submodule that stood
  at the pointer of the commit left to the one of the Epic branch, one whose
  file was only touched among them, and leaves alone one the operator moved,
  which the commit made on the branch then records, one that is not checked out
  here and one the Epic branch does not have.
- `test_refused_before_the_switch`: a submodule that does not hold the commit it
  would move to, or that holds changes to tracked files, refuses the launch
  before git moves anything, with its way out.
- `test_refused_where_the_submodule_cannot_follow`: where git cannot move the
  submodule after the switch, the launch is refused, and names the command to
  run by hand.

Each call is made as `launched_run.py` says. Every name, key and value is
invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from launched_run import (
    _EPIC,
    _Pinned,
    _changed_files,
    _git_helper,
)

_BRANCH, _MODULE = f"ultracode/epic-{_EPIC}", "sample-module"


class _WithModule(_Pinned):
    """A pinned repository whose `main` holds a submodule at the first of its three commits, `commits`, and which has
    the branch `sample-work`, whose pointer is the second. The submodule's checkout here holds every commit but the
    last."""

    def __init__(self, fixture, tmp_path: Path):
        super().__init__(fixture, tmp_path, branch=False)
        # git's `submodule` is a shell script, which the few programs on the fixture's PATH do not start.
        self.env["PATH"] += os.pathsep + os.defpath
        helper = _git_helper()
        self.source, self.commits = helper.init(tmp_path / "sample-source"), []
        for number in (1, 2):
            self.add_commit(number)
        helper.git(self.source, "switch", "-q", "--detach", self.commits[0])
        local = ("-c", "protocol.file.allow=always")
        helper.git(self.repo, *local, "submodule", "--quiet", "add", str(self.source), _MODULE)
        helper.git(self.repo, "commit", "-q", "-m", "Sample submodule")
        helper.git(self.source, "switch", "-q", "main")
        self.add_commit(3)
        self.module = self.repo / _MODULE
        self.branch_at("sample-work", self.commits[1])
        assert (self.stands_at(), self.pointer("main"), self.on()[0]) == (self.commits[0], self.commits[0], "main")

    def add_commit(self, number: int) -> None:
        (self.source / "module.txt").write_text(f"sample {number}\n", encoding="utf-8")
        self.commits.append(_git_helper().commit(self.source, f"Sample module {number}"))

    def branch_at(self, name: str, commit: str | None) -> None:
        """A branch `name` off `main` whose pointer is `commit`, or that holds no submodule for None; `main` stays
        checked out, and the submodule where it stood."""
        git = _git_helper().git
        git(self.repo, "switch", "-q", "-c", name)
        if commit is None:
            git(self.repo, "rm", "-q", "--cached", _MODULE)
        else:
            git(self.repo, "update-index", "--cacheinfo", f"160000,{commit},{_MODULE}")
        git(self.repo, "commit", "-q", "-m", f"Sample pointer of {name}")
        git(self.repo, "switch", "-q", "main")

    def stands_at(self) -> str:
        """The commit the submodule's checkout stands at."""
        return _git_helper().git(self.module, "rev-parse", "HEAD").strip()

    def pointer(self, commit: str) -> str:
        """The commit `commit` records for the submodule; empty where it has none."""
        held = _git_helper().git(self.repo, "ls-tree", commit, _MODULE).split()
        return held[2] if held else ""

    def status(self) -> str:
        return _git_helper().git(self.repo, "status", "--porcelain", "--untracked-files=no")


# How the checkout stands before the launch, and the commit of the submodule, by its number, that it stands at after.
_FOLLOWED = {
    "the-epic-branch-exists": 1,
    "a-new-branch-from-main-on-a-feature-branch": 0,
    "a-file-was-only-touched": 1,
    "the-epic-branch-is-checked-out": 0,
}


@pytest.mark.parametrize("case", [*_FOLLOWED, "a-pointer-the-operator-moved", "not-checked-out-here", "the-epic-branch-has-none"])
def test_submodule_follows_the_branch(case, launch_repository, tmp_path):
    pinned, git = _WithModule(launch_repository, tmp_path), _git_helper().git
    first, second, _ = pinned.commits
    if case == "a-new-branch-from-main-on-a-feature-branch":
        git(pinned.repo, "switch", "-q", "sample-work")
        git(pinned.module, "switch", "-q", "--detach", second)
    else:
        pinned.branch_at(_BRANCH, None if case == "the-epic-branch-has-none" else second)
    if case == "a-file-was-only-touched":
        os.utime(pinned.module / "module.txt", (1, 1))
    elif case == "the-epic-branch-is-checked-out":  # the operator switched by hand and left the submodule behind
        git(pinned.repo, "switch", "-q", _BRANCH)
    elif case == "not-checked-out-here":
        git(pinned.repo, "submodule", "--quiet", "deinit", "-f", _MODULE)
    elif case == "a-pointer-the-operator-moved":
        git(pinned.source, "tag", "sample-kept")
        git(pinned.module, "-c", "protocol.file.allow=always", "fetch", "-q", "origin")
        git(pinned.module, "switch", "-q", "--detach", pinned.commits[2])
    calls = [pinned.call()]
    if case == "a-pointer-the-operator-moved":
        calls.append(pinned.call([str(pinned.script.with_name("remediation_commit.py"))]))
    pinned.launched(*calls)
    assert pinned.on()[0] == _BRANCH and len(pinned.records()) == 1
    if case in _FOLLOWED:
        assert pinned.stands_at() == pinned.commits[_FOLLOWED[case]]
        assert (pinned.status() == "") is (case != "the-epic-branch-is-checked-out")
    elif case == "a-pointer-the-operator-moved":
        assert pinned.stands_at() == pinned.pointer("HEAD") == pinned.commits[2]
    elif case == "not-checked-out-here":
        assert list(pinned.module.iterdir()) == []
    else:
        assert pinned.stands_at() == first and (pinned.module / "module.txt").is_file()


@pytest.mark.parametrize("case", ["a-commit-it-does-not-hold", "a-tracked-edit-inside", "a-staged-edit-inside"])
def test_refused_before_the_switch(case, launch_repository, tmp_path):
    pinned, git = _WithModule(launch_repository, tmp_path), _git_helper().git
    pinned.branch_at(_BRANCH, pinned.commits[2 if case == "a-commit-it-does-not-hold" else 1])
    if case != "a-commit-it-does-not-hold":
        (pinned.module / "module.txt").write_text("a sample edit\n", encoding="utf-8")
        if case == "a-staged-edit-inside":
            git(pinned.module, "add", "module.txt")
    before, on = pinned.files(), pinned.on()
    done = pinned.session(pinned.call()).done
    assert (done.returncode, done.stdout) == (1, "") and "Traceback" not in done.stderr
    assert pinned.on() == on and _changed_files(before, pinned.files(), pinned) == []
    said = " ".join(done.stderr.split())
    if case == "a-commit-it-does-not-hold":
        assert pinned.commits[2] in said and f"`git -C {os.path.realpath(pinned.module)} fetch`" in said
        git(pinned.module, "-c", "protocol.file.allow=always", "fetch", "-q", "origin")
    else:
        assert os.path.realpath(pinned.module) in said and "commit or stash them there" in said
        git(pinned.module, "stash", "-q")
    # The way out it names is one.
    pinned.launched(pinned.call())
    assert pinned.stands_at() == pinned.pointer(_BRANCH)


def test_refused_where_the_submodule_cannot_follow(launch_repository, tmp_path):
    pinned, git = _WithModule(launch_repository, tmp_path), _git_helper().git
    # The commit it moves to holds a file that stands here untracked.
    git(pinned.module, "switch", "-q", "--detach", pinned.commits[1])
    (pinned.module / "sample-new.txt").write_text("committed\n", encoding="utf-8")
    target = _git_helper().commit(pinned.module, "Sample new file")
    git(pinned.module, "switch", "-q", "--detach", pinned.commits[0])
    pinned.branch_at(_BRANCH, target)
    (pinned.module / "sample-new.txt").write_text("untracked\n", encoding="utf-8")
    done = pinned.session(pinned.call()).done
    assert (done.returncode, done.stdout) == (1, "") and "Traceback" not in done.stderr
    said = " ".join(done.stderr.split())
    by_hand = f"git -C {os.path.realpath(pinned.repo)} submodule update --checkout --no-fetch -- {_MODULE}"
    assert f"`{by_hand}`" in said and "sample-new.txt" in said
    assert pinned.on()[0] == _BRANCH and pinned.chain() == [] and pinned.records() == {}
    assert (pinned.module / "sample-new.txt").read_text(encoding="utf-8") == "untracked\n"
