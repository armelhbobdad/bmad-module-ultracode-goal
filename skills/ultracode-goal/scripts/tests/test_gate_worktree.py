#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the gate worktree's script, `gate_worktree.py`.

`add` makes the worktree a gate measures a commit in, at
`<implementation artifacts>/.gate-worktree-<story id>`, and `remove` takes it
away. Each leaves its entry in one record, `tip/gate-worktrees.jsonl` under the
state root: a gate-start entry for a worktree made, a removal entry for one
taken away.

- `test_add_recorded`: with no worktree there, the worktree stands at the path
  `link_worktree_deps.py --install` checks, on the commit it was given and on no
  branch, and the gate-start entry names the story, that path and the whole id
  of that commit, which is not the one the main tree is on; with one left there,
  that one goes first and its removal entry comes first; with an add that fails
  (the repository's own hook refuses it), no gate-start entry is there.
- `test_failed_add_records_no_start`: nor after any other add that fails, where
  the removal of one left there stays recorded.
- `test_remove_recorded`: the worktree goes, whatever a mutation or a copied
  file left in it, and its removal entry comes after its gate-start entry.
- `test_remove_where_none_stands`: exits 0, says so and records nothing.
- `test_one_left_there_with_its_folder_gone`: git still lists a worktree whose
  folder was deleted by hand, and an add clears it.
- `test_never_takes_away_what_is_no_gate_worktree`: a folder git knows nothing
  of and a link to another worktree are refused, and stay as they are, a link
  put where git still lists the story's own among them.
- `test_one_git_will_not_remove`: a worktree git refuses to remove (a locked
  one) stays, with git's own words, and no removal is recorded.
- `test_acts_on_the_repository_it_is_given`: started inside another repository,
  and given the artifacts folder through a link, both calls act on the
  repository `--project-root` names, at the folder's real path.
- `test_nothing_made_where_no_record_can_lie`: with no place for the record, the
  add is refused before git makes anything.
- `test_arguments_it_does_not_take`: a story id that names another folder, and a
  call with an argument missing, exit 2.

In every case another story's gate worktree stands beside it, with its own
gate-start entry, before and after: no call changes either. The repositories are
real ones in a temporary folder, with no account configuration and a state root
of their own. Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_TESTS = _SCRIPTS / "tests"
_SCRIPT = _SCRIPTS / "gate_worktree.py"
_UTC = "%Y-%m-%dT%H:%M:%SZ"
_STORY = "61-1-sample-story"
_OTHER = "61-2-other-story"


def _git_helper():
    if str(_TESTS) not in sys.path:
        sys.path.insert(0, str(_TESTS))
    import ucg_git

    return ucg_git


def _link_worktree_deps():
    spec = importlib.util.spec_from_file_location("link_worktree_deps_for_the_gate", _SCRIPTS / "link_worktree_deps.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _Gate:
    """A repository with two commits, the main tree on the second, another story's gate worktree standing on the first
    with its gate-start entry, and the calls a gate makes there."""

    def __init__(self, tmp_path: Path):
        git = _git_helper()
        self.repo = git.init(tmp_path / "sample-repository")
        (self.repo / ".gitignore").write_text("_bmad-output/\n", encoding="utf-8")
        (self.repo / "sample.txt").write_text("first\n", encoding="utf-8")
        self.first = git.commit(self.repo, "First sample")
        (self.repo / "sample.txt").write_text("second\n", encoding="utf-8")
        self.second = git.commit(self.repo, "Second sample")
        self.impl = self.repo / "_bmad-output" / "implementation-artifacts"
        self.impl.mkdir(parents=True)
        self.env = git.kernel_env(tmp_path / "home")
        self.state_base = Path(self.env["ULTRACODE_STATE_ROOT"])
        self.path, self.other = (self.impl / f".gate-worktree-{story}" for story in (_STORY, _OTHER))
        done = self.add(self.first, story=_OTHER)
        assert done.returncode == 0, done.stderr
        [self.other_start] = self.records()

    def call(self, *words: str, cwd: Path | None = None, **changed) -> subprocess.CompletedProcess:
        """`gate_worktree.py` with `words`, started in `cwd`, the repository where it is None."""
        env = {**self.env, **changed}
        argv = [sys.executable, "-I", "-S", "-B", str(_SCRIPT), *words]
        return subprocess.run(argv, cwd=cwd or self.repo, env=env, capture_output=True, text=True, timeout=120)

    def _where(self, story: str) -> list[str]:
        return ["--project-root", str(self.repo), "--story", story, "--impl-artifacts", str(self.impl)]

    def add(self, commit: str, *, story: str = _STORY, **changed) -> subprocess.CompletedProcess:
        return self.call("add", *self._where(story), "--commit", commit, **changed)

    def remove(self, *, story: str = _STORY) -> subprocess.CompletedProcess:
        return self.call("remove", *self._where(story))

    def records(self) -> list[dict]:
        """Every entry of the gate-worktree record, in order."""
        found = sorted(self.state_base.glob("repos/*/tip/gate-worktrees.jsonl"))
        assert len(found) <= 1
        return [json.loads(line) for path in found for line in path.read_text(encoding="utf-8").splitlines()]

    def entries(self) -> list[dict]:
        """The entries after the other story's gate-start entry, which must stand first and as it was."""
        first, *rest = self.records()
        assert first == self.other_start
        return rest

    def listed(self) -> list[str]:
        """Every worktree git lists for the repository but the main one."""
        lines = _git_helper().git(self.repo, "worktree", "list", "--porcelain").splitlines()
        return sorted(line[len("worktree ") :] for line in lines if line.startswith("worktree "))[1:]

    def head(self, worktree: Path) -> tuple[str, str]:
        """The commit `worktree` is on, and the branch, `HEAD` where it is on none."""
        git = _git_helper().git
        return git(worktree, "rev-parse", "HEAD").strip(), git(worktree, "rev-parse", "--abbrev-ref", "HEAD").strip()

    def hook(self, log: Path, exit_code: int) -> None:
        """A `post-checkout` hook that says what it saw in `log`, then exits `exit_code`."""
        hook = self.repo / ".git" / "hooks" / "post-checkout"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text(f"#!/bin/sh\necho ran >> '{log}'\necho sample hook words >&2\nexit {exit_code}\n", encoding="utf-8")
        hook.chmod(0o755)

    def other_stands(self) -> bool:
        """Whether the other story's worktree is there, on its commit."""
        return self.head(self.other) == (self.first, "HEAD") and (self.other / "sample.txt").read_text(encoding="utf-8") == "first\n"


def _written(entry: dict, before: datetime) -> str:
    """The time `entry` carries, which must lie between `before` and now."""
    written = datetime.strptime(entry["written_at"], _UTC).replace(tzinfo=timezone.utc)
    assert before.replace(microsecond=0) <= written <= datetime.now(timezone.utc)
    return entry["written_at"]


def _expected(gate: _Gate, name: str, found: dict, before: datetime, **more) -> dict:
    """The entry `name` of the story's worktree, with the time `found` carries."""
    return {"schema": 1, "entry": name, "story": _STORY, "worktree": str(gate.path), **more, "written_at": _written(found, before)}


# ---------------------------------------------------------------------------
# add
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("case", ["none-there", "one-left-there", "an-add-that-fails"])
def test_add_recorded(case, tmp_path):
    gate = _Gate(tmp_path)
    before = datetime.now(timezone.utc)
    left = []
    if case == "one-left-there":
        # A dead session's, on the other commit, holding a mutant and a copied-in file.
        assert gate.add(gate.second).returncode == 0
        (gate.path / "sample.txt").write_text("a mutant\n", encoding="utf-8")
        (gate.path / "copied-in.txt").write_text("copied in\n", encoding="utf-8")
        left = gate.entries()
        assert [entry["entry"] for entry in left] == ["gate-start"]
    if case == "an-add-that-fails":
        gate.hook(tmp_path / "hook-log", 3)

    done = gate.add(gate.first)

    if case == "an-add-that-fails":
        # git made the worktree, then the repository's own hook refused it.
        assert (tmp_path / "hook-log").read_text(encoding="utf-8") == "ran\n"
        assert (done.returncode, done.stdout) == (1, "")
        assert "sample hook words" in done.stderr and "Traceback" not in done.stderr
        assert gate.entries() == []
        assert gate.other_stands()
        return
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == {"worktree": str(gate.path), "commit": gate.first, "removed": case == "one-left-there"}
    assert gate.head(gate.path) == (gate.first, "HEAD")
    assert _git_helper().git(gate.path, "status", "--porcelain", "--untracked-files=all") == ""
    assert (gate.path / "sample.txt").read_text(encoding="utf-8") == "first\n"
    assert _link_worktree_deps().not_the_gate_worktree(gate.repo, gate.path, gate.impl) is None
    new = gate.entries()[len(left) :]
    expected = [_expected(gate, "gate-start", new[-1], before, commit=gate.first)]
    if case == "one-left-there":
        expected.insert(0, _expected(gate, "gate-worktree-removed", new[0], before))
    assert new == expected
    assert gate.other_stands()
    assert gate.listed() == sorted([str(gate.path), str(gate.other)])


@pytest.mark.parametrize("given", ["a-short-id", "a-branch-name"])
def test_records_the_whole_id_of_the_commit(given, tmp_path):
    gate = _Gate(tmp_path)
    _git_helper().git(gate.repo, "branch", "sample-branch", gate.first)
    done = gate.add(gate.first[:9] if given == "a-short-id" else "sample-branch")
    assert done.returncode == 0, done.stderr
    [start] = gate.entries()
    assert start["commit"] == gate.first
    assert gate.head(gate.path) == (gate.first, "HEAD")


_FAILING = {
    "a-commit-git-does-not-know": "no commit",
    "a-folder-git-knows-nothing-of": "not a worktree",
    "a-hook-that-fails-after-a-removal": "sample hook words",
}


@pytest.mark.parametrize("case", list(_FAILING))
def test_failed_add_records_no_start(case, tmp_path):
    gate = _Gate(tmp_path)
    commit, expected = gate.first, []
    if case == "a-commit-git-does-not-know":
        # One left there is still the story's own: an add refused for its commit leaves it.
        assert gate.add(gate.second).returncode == 0
        commit, expected = "0123456789" * 4, ["gate-start"]
    elif case == "a-folder-git-knows-nothing-of":
        gate.path.mkdir()
        (gate.path / "kept.txt").write_text("kept\n", encoding="utf-8")
    else:
        assert gate.add(gate.second).returncode == 0
        gate.hook(tmp_path / "hook-log", 3)
        expected = ["gate-start", "gate-worktree-removed"]
    done = gate.add(commit)
    assert (done.returncode, done.stdout) == (1, ""), done.stderr
    assert _FAILING[case] in done.stderr and "Traceback" not in done.stderr
    assert [entry["entry"] for entry in gate.entries()] == expected
    if case == "a-commit-git-does-not-know":
        assert gate.head(gate.path) == (gate.second, "HEAD")
    assert gate.other_stands()


def test_an_add_after_a_failed_one_goes_through(tmp_path):
    gate = _Gate(tmp_path)
    gate.hook(tmp_path / "hook-log", 3)
    assert gate.add(gate.first).returncode == 1
    gate.hook(tmp_path / "hook-log", 0)
    done = gate.add(gate.first)
    assert done.returncode == 0, done.stderr
    # The first add left the worktree its hook refused, and the second took it away.
    assert [entry["entry"] for entry in gate.entries()] == ["gate-worktree-removed", "gate-start"]


# ---------------------------------------------------------------------------
# remove
# ---------------------------------------------------------------------------


def test_remove_recorded(tmp_path):
    gate = _Gate(tmp_path)
    assert gate.add(gate.first).returncode == 0
    (gate.path / "sample.txt").write_text("a mutant\n", encoding="utf-8")
    (gate.path / "copied-in.txt").write_text("copied in\n", encoding="utf-8")
    before = datetime.now(timezone.utc)
    done = gate.remove()
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == {"worktree": str(gate.path), "removed": True}
    assert not os.path.lexists(gate.path)
    start, removal = gate.entries()
    assert start["entry"] == "gate-start"
    assert removal == _expected(gate, "gate-worktree-removed", removal, before)
    assert gate.other_stands()
    assert gate.listed() == [str(gate.other)]


def test_remove_where_none_stands(tmp_path):
    gate = _Gate(tmp_path)
    done = gate.remove()
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == {"worktree": str(gate.path), "removed": False}
    assert gate.entries() == []
    assert gate.other_stands()


@pytest.mark.parametrize("call", ["add", "remove"])
def test_one_left_there_with_its_folder_gone(call, tmp_path):
    gate = _Gate(tmp_path)
    assert gate.add(gate.second).returncode == 0
    shutil.rmtree(gate.path)
    assert str(gate.path) in gate.listed()
    done = gate.add(gate.first) if call == "add" else gate.remove()
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["removed"] is True
    names = [entry["entry"] for entry in gate.entries()]
    assert names == ["gate-start", "gate-worktree-removed", *(["gate-start"] if call == "add" else [])]
    assert (str(gate.path) in gate.listed()) is (call == "add")
    assert gate.other_stands()


# ---------------------------------------------------------------------------
# What it leaves alone
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("call", ["add", "remove"])
@pytest.mark.parametrize("there", ["a-folder", "a-link-to-a-worktree", "a-link-where-git-lists-one"])
def test_never_takes_away_what_is_no_gate_worktree(there, call, tmp_path):
    gate = _Gate(tmp_path)
    kept = gate.path if there == "a-folder" else tmp_path / "sample-worktree"
    if there == "a-folder":
        kept.mkdir()
    elif there == "a-link-where-git-lists-one":
        # The story's own, moved by hand: git lists it where it was made.
        assert gate.add(gate.second).returncode == 0
        gate.path.rename(kept)
        gate.path.symlink_to(kept)
        assert str(gate.path) in gate.listed()
    else:
        _git_helper().git(gate.repo, "worktree", "add", "-q", "--detach", str(kept), gate.second)
        gate.path.symlink_to(kept)
    (kept / "kept.txt").write_text("kept\n", encoding="utf-8")
    listed, entries = gate.listed(), gate.entries()
    done = gate.add(gate.first) if call == "add" else gate.remove()
    assert (done.returncode, done.stdout) == (1, "")
    assert str(gate.path) in done.stderr and "Traceback" not in done.stderr
    assert (kept / "kept.txt").read_text(encoding="utf-8") == "kept\n"
    assert gate.path.is_symlink() is (there != "a-folder")
    assert gate.listed() == listed
    assert gate.entries() == entries


@pytest.mark.parametrize("call", ["add", "remove"])
def test_one_git_will_not_remove(call, tmp_path):
    gate = _Gate(tmp_path)
    assert gate.add(gate.second).returncode == 0
    _git_helper().git(gate.repo, "worktree", "lock", "--reason", "a sample reason", str(gate.path))
    done = gate.add(gate.first) if call == "add" else gate.remove()
    assert (done.returncode, done.stdout) == (1, "")
    assert "a sample reason" in done.stderr and "Traceback" not in done.stderr
    assert gate.head(gate.path) == (gate.second, "HEAD")
    assert [entry["entry"] for entry in gate.entries()] == ["gate-start"]
    assert gate.other_stands()


def test_acts_on_the_repository_it_is_given(tmp_path):
    git = _git_helper()
    gate = _Gate(tmp_path)
    elsewhere = git.init(tmp_path / "another-repository")
    (elsewhere / "sample.txt").write_text("elsewhere\n", encoding="utf-8")
    git.commit(elsewhere, "Sample elsewhere")
    link = tmp_path / "sample-link"
    link.symlink_to(gate.impl)
    where = ["--project-root", str(gate.repo), "--story", _STORY, "--impl-artifacts", str(link)]
    done = gate.call("add", *where, "--commit", gate.first, cwd=elsewhere)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["worktree"] == str(gate.path)
    assert gate.head(gate.path) == (gate.first, "HEAD")
    done = gate.call("remove", *where, cwd=elsewhere)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == {"worktree": str(gate.path), "removed": True}
    assert [(entry["entry"], entry["worktree"]) for entry in gate.entries()] == [
        ("gate-start", str(gate.path)),
        ("gate-worktree-removed", str(gate.path)),
    ]
    assert gate.listed() == [str(gate.other)]
    assert not (elsewhere / ".git" / "worktrees").exists()


def test_nothing_made_where_no_record_can_lie(tmp_path):
    gate = _Gate(tmp_path)
    done = gate.add(gate.first, ULTRACODE_STATE_ROOT="sample-folder")
    assert (done.returncode, done.stdout) == (1, "")
    assert "not an absolute path" in done.stderr and "Traceback" not in done.stderr
    assert not os.path.lexists(gate.path)
    assert gate.listed() == [str(gate.other)]


def test_outside_a_repository(tmp_path):
    gate = _Gate(tmp_path)
    folder = tmp_path / "sample-folder"
    folder.mkdir()
    done = gate.call("remove", "--project-root", str(folder), "--story", _STORY, "--impl-artifacts", str(folder))
    assert (done.returncode, done.stdout) == (1, "")
    assert "no .git at or above" in done.stderr and "Traceback" not in done.stderr


_WRONG = {
    "a-story-that-names-another-folder": ["add", "--story", "x/../../sample-folder", "--commit", "HEAD"],
    "a-story-with-no-name": ["remove", "--story", ""],
    "no-story": ["add", "--commit", "HEAD"],
    "no-commit": ["add", "--story", _STORY],
    "a-commit-for-a-removal": ["remove", "--story", _STORY, "--commit", "HEAD"],
    "neither-add-nor-remove": ["--story", _STORY],
}


@pytest.mark.parametrize("case", list(_WRONG))
def test_arguments_it_does_not_take(case, tmp_path):
    gate = _Gate(tmp_path)
    done = gate.call(*_WRONG[case], "--project-root", str(gate.repo), "--impl-artifacts", str(gate.impl))
    assert (done.returncode, done.stdout) == (2, "")
    assert "usage:" in done.stderr
    assert gate.entries() == []
    assert gate.listed() == [str(gate.other)]
