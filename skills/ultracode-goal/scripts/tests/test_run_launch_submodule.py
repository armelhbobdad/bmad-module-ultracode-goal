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
  file was only touched and one whose ignored file git writes over among them,
  and leaves alone one the operator moved, which the commit made on the branch
  then records, one that is not checked out here and one the Epic branch does
  not have.
- `test_refused_before_the_switch`: a submodule that does not hold the commit it
  would move to, that holds changes to tracked files, or that holds an untracked
  file where that commit adds one refuses the launch before git moves anything,
  with its way out. The same call made again is refused the same way.
- `test_a_submodule_inside_the_submodule_is_in_no_way`: the launch moves the
  submodule and leaves one inside it where it stood; the launch of another Epic
  moves the submodule again.
- `test_refused_where_the_submodule_was_left_behind`: where git cannot move the
  submodule after the switch, or reports success and leaves one it does not know
  where it stood, the launch is refused, and names the command to run by hand.
  So is the same call made again, and a launch after a switch made by hand,
  until that command has run or the operator has committed the pointer.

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
        helper.set_author(self.module)
        self.branch_at("sample-work", self.commits[1])
        assert (self.stands_at(), self.pointer("main"), self.on()[0]) == (self.commits[0], self.commits[0], "main")

    def commit_that_adds(self, **files: str) -> str:
        """A commit of the submodule after its second one, which adds each of `files` (an underscore stands for the dot of
        a name) and renames `module.txt` to `renamed.txt`; the checkout stands where it stood after."""
        git, stood = _git_helper().git, self.stands_at()
        git(self.module, "switch", "-q", "--detach", self.commits[1])
        git(self.module, "mv", "module.txt", "renamed.txt")
        for name, text in files.items():
            path = self.module / name.replace("__", "/").replace("_", ".")
            path.parent.mkdir(exist_ok=True)
            path.write_text(text, encoding="utf-8")
        git(self.module, "add", "--force", "--all")
        commit = _git_helper().commit(self.module, "Sample new files")
        git(self.module, "switch", "-q", "--detach", stood)
        return commit

    def with_one_inside(self) -> list[str]:
        """Three commits of the submodule, each of which records another commit of a submodule of its own, `inner`; that
        one is checked out at the first, `main` records the first of the three, and the submodule stands there."""
        helper, commits = _git_helper(), []
        source = helper.init(self.tmp_path / "sample-inner-source")
        inner = []
        for number in (1, 2, 3):
            (source / "inner.txt").write_text(f"sample {number}\n", encoding="utf-8")
            inner.append(helper.commit(source, f"Sample inner {number}"))
        helper.git(self.module, "clone", "-q", str(source), "inner")
        helper.git(self.module / "inner", "switch", "-q", "--detach", inner[0])
        for number, held in enumerate(inner, 1):
            helper.git(self.module, "update-index", "--add", "--cacheinfo", f"160000,{held},inner")
            helper.git(self.module, "commit", "-q", "-m", f"Sample pointer {number}")
            commits.append(self.stands_at())
        helper.git(self.module, "switch", "-q", "--detach", commits[0])
        helper.git(self.repo, "commit", "-q", "-a", "-m", "Sample submodule with one inside")
        return commits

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
    "an-ignored-file-where-the-commit-adds-one": 2,
}


@pytest.mark.parametrize("case", [*_FOLLOWED, "a-pointer-the-operator-moved", "not-checked-out-here", "the-epic-branch-has-none"])
def test_submodule_follows_the_branch(case, launch_repository, tmp_path):
    pinned, git = _WithModule(launch_repository, tmp_path), _git_helper().git
    first, second, _ = pinned.commits
    if case.startswith("an-ignored-file"):
        second = pinned.commits[2] = pinned.commit_that_adds(sample_new="committed\n")
        (pinned.repo / ".git" / "modules" / _MODULE / "info" / "exclude").write_text("sample.new\n", encoding="utf-8")
        (pinned.module / "sample.new").write_text("ignored\n", encoding="utf-8")
    if case == "a-new-branch-from-main-on-a-feature-branch":
        git(pinned.repo, "switch", "-q", "sample-work")
        git(pinned.module, "switch", "-q", "--detach", second)
    else:
        pinned.branch_at(_BRANCH, None if case == "the-epic-branch-has-none" else second)
    if case == "a-file-was-only-touched":
        os.utime(pinned.module / "module.txt", (1, 1))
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
        assert pinned.stands_at() == pinned.commits[_FOLLOWED[case]] and pinned.status() == ""
    elif case == "a-pointer-the-operator-moved":
        assert pinned.stands_at() == pinned.pointer("HEAD") == pinned.commits[2]
    elif case == "not-checked-out-here":
        assert list(pinned.module.iterdir()) == []
    else:
        assert pinned.stands_at() == first and (pinned.module / "module.txt").is_file()


# Each untracked file of the submodule that stands where the commit it would move to adds one.
_IN_THE_WAY = {
    "an-untracked-file-the-commit-adds": "sample.new",
    "an-untracked-file-at-a-renamed-path": "renamed.txt",
    "an-untracked-file-where-a-folder-comes": "folder",
    "an-untracked-folder-where-a-file-comes": "sample.new/kept.txt",
}


@pytest.mark.parametrize("case", ["a-commit-it-does-not-hold", "a-tracked-edit-inside", "a-staged-edit-inside", *_IN_THE_WAY])
def test_refused_before_the_switch(case, launch_repository, tmp_path):
    pinned, git = _WithModule(launch_repository, tmp_path), _git_helper().git
    if case in _IN_THE_WAY:
        pinned.branch_at(_BRANCH, pinned.commit_that_adds(sample_new="committed\n", folder__inner_txt="committed\n"))
        kept = pinned.module / _IN_THE_WAY[case]
        kept.parent.mkdir(exist_ok=True)
        kept.write_text("untracked\n", encoding="utf-8")
        (pinned.module / "beside.txt").write_text("untracked, and in no way\n", encoding="utf-8")
    else:
        pinned.branch_at(_BRANCH, pinned.commits[2 if case == "a-commit-it-does-not-hold" else 1])
    if case.endswith("edit-inside"):
        (pinned.module / "module.txt").write_text("a sample edit\n", encoding="utf-8")
        if case == "a-staged-edit-inside":
            git(pinned.module, "add", "module.txt")
    before, on = pinned.files(), pinned.on()
    # The stage text has a refused launch made once more.
    done, again = (pinned.session(pinned.call()).done for _ in range(2))
    assert (done.returncode, done.stdout) == (1, "") and "Traceback" not in done.stderr
    assert (again.returncode, again.stdout, again.stderr) == (1, "", done.stderr)
    assert pinned.on() == on and _changed_files(before, pinned.files(), pinned) == []
    said = " ".join(done.stderr.split())
    if case in _IN_THE_WAY:
        assert _IN_THE_WAY[case] in said and "beside.txt" not in said and "move that away" in said
        assert kept.read_text(encoding="utf-8") == "untracked\n"
        (kept.parent if "/" in _IN_THE_WAY[case] else kept).rename(tmp_path / "sample-moved-away")
    elif case == "a-commit-it-does-not-hold":
        assert pinned.commits[2] in said and f"`git -C {os.path.realpath(pinned.module)} fetch`" in said
        git(pinned.module, "-c", "protocol.file.allow=always", "fetch", "-q", "origin")
    else:
        assert os.path.realpath(pinned.module) in said and "commit or stash them there" in said
        git(pinned.module, "stash", "-q")
    # The way out it names is one.
    pinned.launched(pinned.call())
    assert pinned.stands_at() == pinned.pointer(_BRANCH)


def test_a_submodule_inside_the_submodule_is_in_no_way(launch_repository, tmp_path):
    pinned, git = _WithModule(launch_repository, tmp_path), _git_helper().git
    _, second, third = pinned.with_one_inside()
    pinned.branch_at(_BRANCH, second)
    pinned.branch_at(_BRANCH.replace(_EPIC, "62"), third)
    pinned.launched(pinned.call())
    assert pinned.stands_at() == second and git(pinned.module, "status", "--porcelain") == " M inner\n"
    pinned.launched(pinned.call(["62" if word == _EPIC else word for word in pinned.words()]))
    assert pinned.on()[0].endswith("62") and pinned.stands_at() == third


_LEFT_BEHIND = ["the-launch-could-not-move-it", "git-does-not-know-it", "the-operator-switched-by-hand", "its-pointer-is-committed-by-hand"]


@pytest.mark.parametrize("case", _LEFT_BEHIND)
def test_refused_where_the_submodule_was_left_behind(case, launch_repository, tmp_path):
    pinned, git = _WithModule(launch_repository, tmp_path), _git_helper().git
    first, second, _ = pinned.commits
    pinned.branch_at(_BRANCH, second)
    # Another git at work in the submodule, as far as git can tell: no look before the switch finds it.
    lock = pinned.repo / ".git" / "modules" / _MODULE / "index.lock"
    # A command that moves one the repository's git configuration does not name, too.
    by_hand = f"git -C {os.path.realpath(pinned.module)} checkout --detach {second}"

    def refused() -> str:
        done = pinned.session(pinned.call()).done
        assert (done.returncode, done.stdout) == (1, "") and "Traceback" not in done.stderr
        assert pinned.on()[0] == _BRANCH and pinned.chain() == [] and pinned.records() == {}
        assert pinned.stands_at() == first and pinned.pointer("HEAD") == second
        said = " ".join(done.stderr.split())
        assert f"`{by_hand}`, before any other git command in this checkout" in said
        return said

    if case == "the-operator-switched-by-hand":
        git(pinned.repo, "switch", "-q", _BRANCH)
    elif case == "git-does-not-know-it":
        git(pinned.repo, "config", "--remove-section", f"submodule.{_MODULE}")
        assert "not initialized" in refused()
    else:
        lock.touch()
        assert "index.lock" in refused()
        lock.unlink()
    assert "commit it on the branch by hand" in refused()
    if case == "its-pointer-is-committed-by-hand":
        git(pinned.repo, "commit", "-q", "-a", "-m", "Sample pointer by hand")
    else:
        git(pinned.module, *by_hand.split()[3:])
    pinned.launched(pinned.call())
    assert pinned.status() == "" and len(pinned.records()) == 1
    assert pinned.stands_at() == pinned.pointer("HEAD") == (first if case.startswith("its-pointer") else second)
