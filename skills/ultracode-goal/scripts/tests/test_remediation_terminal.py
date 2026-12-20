#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the commands `remediation_commit.py` prints for a terminal after a story start.

Before a story start the script commits the whole checkout itself. After one it
prints commands that stage the paths by name and commit them. Both must commit
the same, whatever state a path is in.

- `test_commands_commit_what_the_script_would`: for each state, the commands run
  on one repository and the script's own commit on a copy of it leave the same
  tree, the same parents, the same index and the same work tree.
- `test_states_hold_each_pair_of_letters`: the states hold every pair of letters
  git's short status gives a tracked path with no conflict, renames left apart.
- `test_a_change_taken_back_is_told`: where the work tree holds again what the
  last commit does, git has nothing to commit, and the script passes its words on.

Each test runs the script's own functions inside a plain repository, with no
launch and no guard: `test_remediation_commit.py` runs the whole call. Every name
and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import importlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_MESSAGE = "sample: a subject"


def _loaded(name: str):
    """A module of the scripts folder or of this one."""
    for folder in (str(_SCRIPTS), str(_SCRIPTS / "tests")):
        if folder not in sys.path:
            sys.path.insert(0, folder)
    return importlib.import_module(name)


def _git(repo: Path, *words: str) -> str:
    return _loaded("ucg_git").git(repo, *words)


def _write(repo: Path, name: str, text: str) -> None:
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _link(repo: Path, name: str, target: str) -> None:
    (repo / name).unlink(missing_ok=True)
    (repo / name).symlink_to(target)


# ---------------------------------------------------------------------------
# One file, staged in one way and then changed in another
# ---------------------------------------------------------------------------

# What each letter of the index does to the file `sample.txt` before it is staged; `A` starts from a file that is not
# in the last commit.
_STAGED = {
    " ": None,
    "M": lambda repo: _write(repo, "sample.txt", "staged\n"),
    "T": lambda repo: _link(repo, "sample.txt", "beside.txt"),
    "A": lambda repo: _write(repo, "sample.txt", "new\n"),
    "D": lambda repo: (repo / "sample.txt").unlink(),
}


def _changed_since(repo: Path, letter: str) -> None:
    """Change `sample.txt` in the work tree, so that git gives it `letter` against the index."""
    file = repo / "sample.txt"
    if letter == "D":
        file.unlink()
    elif file.is_symlink() == (letter == "M"):
        _link(repo, "sample.txt", "kept.txt")
    elif letter != " ":
        file.unlink()
        _write(repo, "sample.txt", "changed since\n")


# Every pair git's manual gives a tracked path with no conflict, a rename or a copy read as the two paths it is: a letter
# for the index, then one for the work tree. A path taken out of the index has no second letter, and a path added with
# no content (`--intent-to-add`) is the one whose second letter is an A.
_PAIRS = [index + tree for index in " MTA" for tree in " MTD" if index + tree != "  "] + ["D ", " A"]


def _pair(letters: str):
    def make(repo: Path) -> None:
        if letters[0] == "A" or letters == " A":
            _git(repo, "rm", "-q", "sample.txt")
            _git(repo, "commit", "-q", "-m", "Sample file gone")
        if letters == " A":
            _write(repo, "sample.txt", "new\n")
            _git(repo, "add", "--intent-to-add", "--", "sample.txt")
            return
        if _STAGED[letters[0]]:
            _STAGED[letters[0]](repo)
            _git(repo, "add", "--all", "--", "sample.txt")
        if letters[1] != " ":
            _changed_since(repo, letters[1])

    return make


# ---------------------------------------------------------------------------
# What a pair of letters does not tell
# ---------------------------------------------------------------------------


def _out_of_the_index_and_kept(repo: Path) -> None:
    _git(repo, "rm", "-q", "--cached", "kept.txt")
    _write(repo, ".gitignore", "kept.txt\n")
    _git(repo, "add", "--", ".gitignore")


def _file_to_folder(repo: Path) -> None:
    (repo / "kept.txt").unlink()
    _write(repo, "kept.txt/below.txt", "nobody added this one\n")


def _file_to_folder_staged(repo: Path) -> None:
    _file_to_folder(repo)
    _git(repo, "add", "--all")
    _write(repo, "kept.txt/below.txt", "changed since\n")


def _folder_to_file(repo: Path) -> None:
    shutil.rmtree(repo / "folder")
    _write(repo, "folder", "nobody added this one\n")


def _folder_to_link(repo: Path) -> None:
    """Each path below the link still names a file, and git reads it as gone."""
    _write(repo, "folder/one.txt", "staged\n")
    _git(repo, "add", "--", "folder/one.txt")
    (repo / "folder").rename(repo / "elsewhere")
    (repo / "folder").symlink_to("elsewhere")
    _write(repo, "elsewhere/one.txt", "changed since\n")


def _ignored_but_tracked(repo: Path) -> None:
    _write(repo, ".gitignore", "kept.txt\n")
    _write(repo, "kept.txt", "changed\n")


def _side(repo: Path) -> None:
    """A branch whose one commit changes `kept.txt`, and one more commit here."""
    _git(repo, "switch", "-q", "-c", "sample-side")
    _write(repo, "kept.txt", "one side\n")
    _git(repo, "commit", "-q", "-a", "-m", "Sample side")
    _git(repo, "switch", "-q", "main")
    _write(repo, "folder/one.txt", "the other side\n")
    _git(repo, "commit", "-q", "-a", "-m", "Sample other side")


def _merge_not_committed(repo: Path) -> None:
    _side(repo)
    _git(repo, "merge", "-q", "--no-commit", "--no-ff", "sample-side")


def _cherry_pick_settled(repo: Path) -> None:
    _side(repo)
    _write(repo, "kept.txt", "the other side\n")
    _git(repo, "commit", "-q", "-a", "-m", "Sample conflict")
    assert _loaded("ucg_git").run(repo, "cherry-pick", "sample-side").returncode != 0
    _write(repo, "kept.txt", "settled\n")
    _git(repo, "add", "--", "kept.txt")


def _submodule(repo: Path) -> None:
    other = _loaded("ucg_git").init(repo.parent / "sample-other")
    _write(other, "inner.txt", "as it was\n")
    _loaded("ucg_git").commit(other, "Sample inner file")
    _git(repo, "-c", "protocol.file.allow=always", "submodule", "--quiet", "add", str(other), "sample-module")
    _git(repo, "commit", "-q", "-m", "Sample submodule")


def _submodule_moved(repo: Path) -> None:
    _submodule(repo)
    module = repo / "sample-module"
    _git(module, "-c", "user.name=Sample", "-c", "user.email=sample@example.invalid", "commit", "-q", "--allow-empty", "-m", "Sample move")
    _git(repo, "config", "submodule.sample-module.ignore", "all")


def _submodule_gone(repo: Path) -> None:
    """The module's folder is gone, and the file that names it changed: git takes neither out while the other is not staged."""
    _submodule(repo)
    shutil.rmtree(repo / "sample-module")
    _write(repo, ".gitmodules", "")


_OTHERS = {
    "out-of-the-index-and-kept": _out_of_the_index_and_kept,
    "a-file-that-became-a-folder": _file_to_folder,
    "a-folder-staged-for-a-file-and-changed": _file_to_folder_staged,
    "a-folder-that-became-a-file": _folder_to_file,
    "a-folder-that-became-a-link": _folder_to_link,
    "a-tracked-file-git-ignores": _ignored_but_tracked,
    "a-merge-not-committed": _merge_not_committed,
    "a-cherry-pick-settled": _cherry_pick_settled,
    "a-moved-submodule-set-to-be-ignored": _submodule_moved,
    "a-submodule-that-is-gone": _submodule_gone,
}
_STATES = {**{f"letters-{pair.replace(' ', '-')}": _pair(pair) for pair in _PAIRS}, **_OTHERS}


@pytest.fixture
def sample(tmp_path, monkeypatch):
    """Builds a repository with a path in the state named, beside one change that any commit takes; returns its path."""
    for name in ("HOME", "XDG_CONFIG_HOME"):
        (tmp_path / "home").mkdir(exist_ok=True)
        monkeypatch.setenv(name, str(tmp_path / "home"))

    def build(state: str) -> Path:
        repo = _loaded("ucg_git").init(tmp_path / "sample-repository")
        for name in ("sample.txt", "beside.txt", "kept.txt", "folder/one.txt", "folder/two.txt"):
            _write(repo, name, f"{name} as it was\n" * 4)
        _loaded("ucg_git").commit(repo, "Sample files")
        _STATES[state](repo)
        _write(repo, "beside.txt", "changed\n")
        return repo

    return build


def _made(repo: Path) -> dict:
    """The last commit's tree and parents, the index, and what git says of the work tree."""
    return {
        "tree": _git(repo, "rev-parse", "HEAD^{tree}"),
        "parents": _git(repo, "log", "-1", "--format=%P"),
        "index": _git(repo, "ls-files", "--stage"),
        "status": _git(repo, "status", "--porcelain", "--untracked-files=all", "--ignore-submodules=dirty"),
    }


@pytest.mark.parametrize("state", list(_STATES))
def test_commands_commit_what_the_script_would(state, sample, monkeypatch, tmp_path):
    script, repo, twin = _loaded("remediation_commit"), sample(state), tmp_path / "sample-twin"
    shutil.copytree(repo, twin, symlinks=True)
    before = _made(repo)
    monkeypatch.chdir(twin)
    done = script._commit(_MESSAGE)
    assert done.returncode == 0, done
    monkeypatch.chdir(repo)
    changes, conflicts = script._changes()
    assert conflicts == []
    said = script._after_a_start("", changes, _MESSAGE)
    commands = "\n".join(line for line in said.splitlines() if line.startswith("  git -C "))
    ran = subprocess.run(
        ["/bin/bash", "--norc", "--noprofile", "-e", "-c", commands],
        cwd=tmp_path,
        env=_loaded("ucg_git").env(),
        capture_output=True,
        text=True,
    )
    assert ran.returncode == 0, (commands, ran.stderr)
    assert _made(repo) == _made(twin) != before


def test_states_hold_each_pair_of_letters(sample, monkeypatch):
    script, seen = _loaded("remediation_commit"), set()
    for state in (state for state in _STATES if state not in _OTHERS):
        repo = sample(state)
        monkeypatch.chdir(repo)
        changes, _ = script._changes()
        seen |= {os.fsdecode(change.index + change.tree) for change in changes if change.path == b"sample.txt"}
        monkeypatch.chdir(repo.parent)
        shutil.rmtree(repo)
    assert seen == set(_PAIRS) and len(_PAIRS) == 17


def test_a_change_taken_back_is_told(sample, monkeypatch):
    script, repo = _loaded("remediation_commit"), sample("letters-M-")
    _git(repo, "checkout", "-q", "HEAD", "--", "beside.txt")
    _write(repo, "sample.txt", "sample.txt as it was\n" * 4)
    monkeypatch.chdir(repo)
    assert script._to_commit(script._changes()[0])
    done = script._commit(_MESSAGE)
    assert done.returncode != 0 and "nothing to commit" in script._said(done)
