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
  that one goes first and its removal entry comes first; with an add git refuses
  and makes nothing for, no gate-start entry is there.
- `test_failed_add_records_no_start`: nor after any other add that fails, where
  the removal of one left there stays recorded.
- `test_hook_that_fails_in_a_whole_worktree`: where git made the worktree and
  only the repository's own `post-checkout` hook then failed, the gate starts:
  its entry is there, and the hook's words stand in the JSON and on stderr.
- `test_hook_that_fails_and_leaves_no_whole_worktree`: a worktree the hook left
  with a changed file, on another commit or locked is none, and the add fails.
- `test_remove_recorded`: the worktree goes, whatever a mutation or a copied
  file left in it, and its removal entry comes after its gate-start entry.
- `test_remove_where_none_stands`: exits 0, says so and records nothing.
- `test_one_left_there_with_its_folder_gone`: git still lists a worktree whose
  folder was deleted by hand, and an add clears it.
- `test_never_takes_away_what_is_no_gate_worktree`: a folder git knows nothing
  of and a link to another worktree are refused, and stay as they are, a link
  put where git still lists the story's own among them.
- `test_one_git_will_not_remove`: a worktree git refuses to remove (one an
  operator locked) stays, with git's own words, and no removal is recorded.
- `test_one_git_itself_left_locked`: one whose git was killed while it checked
  the files out is locked by git, and goes all the same, a story's first one and
  one after an earlier gate.
- `test_two_adds_at_once`: a second add of the story waits until the first, whose
  git still checks the files out, has recorded its gate start, and then takes
  that worktree away and makes its own: both exit 0.
- `test_a_gate_start_entry_cut_off_is_appended_again`: an add killed, or a machine
  gone down, part-way through its entry leaves a piece of it at the end of the
  record: the next call of any story appends the entry again, whole, before its own.
  `test_a_cut_off_end_that_is_no_gate_start_of_a_worktree_there`: a piece of a
  removal entry, one of an entry no worktree there would have and one beside a
  worktree git left locked start no gate; without the check that tells the last two
  apart, a seeded copy records one.
- `test_one_whose_git_file_is_gone`: git takes none of it away, the refusal names
  the folder to delete by hand, and the same call goes through once it is gone.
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
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_TESTS = _SCRIPTS / "tests"
_SCRIPT = _SCRIPTS / "gate_worktree.py"
_UTC = "%Y-%m-%dT%H:%M:%SZ"
_STORY = "61-1-sample-story"
_OTHER = "61-2-other-story"


def _record_io():
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from lib import record_io

    return record_io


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

    def __init__(self, tmp_path: Path, script: Path = _SCRIPT):
        git = _git_helper()
        self.script = script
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
        argv = [sys.executable, "-I", "-S", "-B", str(self.script), *words]
        return subprocess.run(argv, cwd=cwd or self.repo, env=env, capture_output=True, text=True, timeout=120)

    def start_add(self, commit: str) -> subprocess.Popen:
        """An add of the story's worktree, started and not waited for."""
        argv = [sys.executable, "-I", "-S", "-B", str(self.script), "add", *self._where(_STORY), "--commit", commit]
        return subprocess.Popen(argv, cwd=self.repo, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def _where(self, story: str) -> list[str]:
        return ["--project-root", str(self.repo), "--story", story, "--impl-artifacts", str(self.impl)]

    def add(self, commit: str, *, story: str = _STORY, **changed) -> subprocess.CompletedProcess:
        return self.call("add", *self._where(story), "--commit", commit, **changed)

    def remove(self, *, story: str = _STORY) -> subprocess.CompletedProcess:
        return self.call("remove", *self._where(story))

    def record(self) -> Path:
        """The gate-worktree record, which the other story's add made."""
        [found] = self.state_base.glob("repos/*/tip/gate-worktrees.jsonl")
        return found

    def records(self) -> list[dict]:
        """Every entry of the gate-worktree record, in order."""
        found = sorted(self.state_base.glob("repos/*/tip/gate-worktrees.jsonl"))
        assert len(found) <= 1
        return [json.loads(line) for path in found for line in path.read_text(encoding="utf-8").splitlines()]

    def cut_off(self, left: int) -> None:
        """The last entry of the record cut off part-way, after `left` of its bytes, or that many before its end."""
        lines = self.record().read_bytes().splitlines(keepends=True)
        self.record().write_bytes(b"".join(lines[:-1]) + lines[-1][:left])

    def whole_entries(self) -> list[tuple[str, str, str | None]]:
        """The name, the story and the commit of each whole entry of the record, as every reader of it reads them."""
        entries = _record_io().read_lines(self.record(), schema=1)
        return [(entry["entry"], entry["story"], entry.get("commit")) for entry in entries]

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

    def hook(self, log: Path, exit_code: int, does: str = ":") -> None:
        """A `post-checkout` hook that notes in `log` that it ran, does `does` in the worktree, then exits `exit_code`."""
        hook = self.repo / ".git" / "hooks" / "post-checkout"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text(f"#!/bin/sh\necho ran >> '{log}'\n{does}\necho sample hook words >&2\nexit {exit_code}\n", encoding="utf-8")
        hook.chmod(0o755)

    def filter(self, program: str) -> None:
        """Have git run `program` for the content of `sample.txt` wherever it checks that file out, and need it."""
        attributes = self.repo / ".git" / "info" / "attributes"
        attributes.parent.mkdir(exist_ok=True)
        attributes.write_text("sample.txt filter=sample\n", encoding="utf-8")
        for name, value in (("required", "true"), ("clean", "cat"), ("smudge", program)):
            _git_helper().git(self.repo, "config", f"filter.sample.{name}", value)

    def locked(self) -> bool:
        """Whether git holds the story's worktree as locked."""
        listed = _git_helper().git(self.repo, "worktree", "list", "--porcelain").split("\n\n")
        return any(f"worktree {self.path}\n" in entry and "\nlocked" in entry for entry in listed)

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


# A filter git needs and that fails: git refuses the add, and takes back what it made of the worktree.
_FAILS = "exit 1"
_PASSES = "cat"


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
        gate.filter(_FAILS)

    done = gate.add(gate.first)

    if case == "an-add-that-fails":
        assert (done.returncode, done.stdout) == (1, "")
        assert "could not make the worktree" in done.stderr and "smudge filter" in done.stderr
        assert "Traceback" not in done.stderr
        assert not os.path.lexists(gate.path) and gate.listed() == [str(gate.other)]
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
    "an-add-git-refuses-after-a-removal": "smudge filter",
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
        gate.filter(_FAILS)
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
    # A failure that leaves the worktree standing: the second add takes it away.
    gate.hook(tmp_path / "hook-log", 3, "echo changed > sample.txt")
    assert gate.add(gate.first).returncode == 1
    gate.hook(tmp_path / "hook-log", 0)
    done = gate.add(gate.first)
    assert done.returncode == 0, done.stderr
    assert "hook_failed" not in json.loads(done.stdout)
    assert [entry["entry"] for entry in gate.entries()] == ["gate-worktree-removed", "gate-start"]


@pytest.mark.parametrize("there", ["none-there", "one-left-there"])
def test_hook_that_fails_in_a_whole_worktree(there, tmp_path):
    gate = _Gate(tmp_path)
    left = there == "one-left-there"
    if left:
        assert gate.add(gate.second).returncode == 0
    # As one that needs a tool git does not track: it fails in every fresh worktree, whatever is done about it.
    gate.hook(tmp_path / "hook-log", 3, "sample-folder/sample-tool")
    before = datetime.now(timezone.utc)
    done = gate.add(gate.first)
    assert (tmp_path / "hook-log").read_text(encoding="utf-8") == "ran\n"
    assert done.returncode == 0, done.stderr
    printed = json.loads(done.stdout)
    said = printed.pop("hook_failed")
    assert printed == {"worktree": str(gate.path), "commit": gate.first, "removed": left}
    assert "sample-folder/sample-tool" in said and "sample hook words" in said
    assert said in done.stderr and "post-checkout hook then failed" in done.stderr
    assert gate.head(gate.path) == (gate.first, "HEAD")
    assert [entry["entry"] for entry in gate.entries()] == (["gate-start", "gate-worktree-removed"] if left else []) + ["gate-start"]
    start = gate.entries()[-1]
    assert start == _expected(gate, "gate-start", start, before, commit=gate.first)
    assert gate.other_stands()


# What a hook that then fails left of the worktree, which is no longer the one the add was asked for.
_NOT_WHOLE = {
    "with-a-changed-file": lambda gate: "echo changed > sample.txt",
    "on-another-commit": lambda gate: f"git reset -q --hard {gate.second}",
    "locked": lambda gate: f"git worktree lock '{gate.path}'",
}


@pytest.mark.parametrize("left", list(_NOT_WHOLE))
def test_hook_that_fails_and_leaves_no_whole_worktree(left, tmp_path):
    gate = _Gate(tmp_path)
    gate.hook(tmp_path / "hook-log", 3, _NOT_WHOLE[left](gate))
    done = gate.add(gate.first)
    assert (done.returncode, done.stdout) == (1, "")
    assert "sample hook words" in done.stderr and "Traceback" not in done.stderr
    assert str(gate.path) in gate.listed() and gate.locked() is (left == "locked")
    assert gate.entries() == []
    assert gate.other_stands()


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


# Ends the git that makes the worktree and the one it started to check the files out, as a kill of the whole call does.
_KILLS_GIT = "kill -9 $(ps -o ppid= -p $PPID) $PPID"


@pytest.mark.parametrize("call", ["add", "remove"])
@pytest.mark.parametrize("gated", ["a-first-gate", "a-later-gate"])
def test_one_git_itself_left_locked(gated, call, tmp_path):
    gate = _Gate(tmp_path)
    before = []
    if gated == "a-later-gate":
        assert gate.add(gate.second).returncode == 0 and gate.remove().returncode == 0
        before = ["gate-start", "gate-worktree-removed"]
    gate.filter(_KILLS_GIT)
    cut = gate.add(gate.second)
    assert (cut.returncode, cut.stdout) == (1, "") and "Traceback" not in cut.stderr
    assert gate.locked() and [entry["entry"] for entry in gate.entries()] == before
    gate.filter(_PASSES)
    done = gate.add(gate.first) if call == "add" else gate.remove()
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["removed"] is True
    after = ["gate-worktree-removed", *(["gate-start"] if call == "add" else [])]
    assert [entry["entry"] for entry in gate.entries()] == before + after
    assert not gate.locked() and (str(gate.path) in gate.listed()) is (call == "add")
    assert gate.other_stands()


def test_two_adds_at_once(tmp_path):
    gate = _Gate(tmp_path)
    checks_out, go = tmp_path / "checks-out", tmp_path / "go"
    gate.filter(f"echo started >> '{checks_out}'; while [ ! -e '{go}' ]; do sleep 0.05; done; cat")
    calls = [gate.start_add(gate.first)]
    try:
        until = time.monotonic() + 60
        while not checks_out.exists():
            assert calls[0].poll() is None and time.monotonic() < until, "the first add never came to its checkout"
            time.sleep(0.02)
        # The first add's git is at work, and stays so until `go` is there. The second one gets the time to reach the
        # worktree; where nothing holds it back, it takes the first one's away, which the wait then ends on.
        calls.append(gate.start_add(gate.second))
        until = time.monotonic() + 3
        while calls[1].poll() is None and not gate.entries() and time.monotonic() < until:
            time.sleep(0.02)
        assert calls[1].poll() is None and gate.entries() == []
    finally:
        go.touch()
        said = [call.communicate(timeout=120) for call in calls]
    assert [call.returncode for call in calls] == [0, 0], said
    assert [json.loads(out)["removed"] for out, _ in said] == [False, True]
    assert [(entry["entry"], entry.get("commit")) for entry in gate.entries()] == [
        ("gate-start", gate.first),
        ("gate-worktree-removed", None),
        ("gate-start", gate.second),
    ]
    assert gate.head(gate.path) == (gate.second, "HEAD") and not gate.locked()
    assert gate.other_stands()


# Each call that comes after an add whose entry was cut off, and what it records itself.
_CALLS_AFTER = {
    "a-remove-of-the-story": (lambda gate: gate.remove(), lambda gate: [("gate-worktree-removed", _STORY, None)]),
    "an-add-of-the-story": (
        lambda gate: gate.add(gate.first),
        lambda gate: [("gate-worktree-removed", _STORY, None), ("gate-start", _STORY, gate.first)],
    ),
    "a-remove-of-another-story": (lambda gate: gate.remove(story=_OTHER), lambda gate: [("gate-worktree-removed", _OTHER, None)]),
    "a-remove-where-none-stands": (lambda gate: gate.remove(story="61-3-third-story"), lambda gate: []),
}


@pytest.mark.parametrize("left", [1, 20, 100, -1], ids=["its-first-byte", "part-of-its-commit", "part-of-its-story", "all-but-its-line-break"])
@pytest.mark.parametrize("call", list(_CALLS_AFTER))
def test_a_gate_start_entry_cut_off_is_appended_again(call, left, tmp_path):
    gate = _Gate(tmp_path)
    assert gate.add(gate.second).returncode == 0
    gate.cut_off(left)
    stood = [("gate-start", _OTHER, gate.first)]
    assert gate.whole_entries() == stood
    made, recorded = _CALLS_AFTER[call]
    done = made(gate)
    assert done.returncode == 0, done.stderr
    assert gate.whole_entries() == [*stood, ("gate-start", _STORY, gate.second), *recorded(gate)]


def _killed_add(gate: _Gate) -> None:
    """The story's add, whose git was killed at its checkout: the worktree stands, locked, with no entry."""
    gate.filter(_KILLS_GIT)
    assert gate.add(gate.second).returncode == 1 and gate.locked()
    gate.filter(_PASSES)


def _another_commits(gate: _Gate) -> None:
    """The story's worktree with no entry, and a piece at the end that names another commit than the one it is on."""
    assert gate.add(gate.second).returncode == 0
    gate.cut_off(0)
    _piece(gate, b'{"commit":"' + gate.first[:8].encode())


def _piece(gate: _Gate, data: bytes) -> None:
    gate.record().write_bytes(gate.record().read_bytes() + data)


def _a_removals(gate: _Gate) -> None:
    assert gate.add(gate.second).returncode == 0 and gate.remove().returncode == 0
    gate.cut_off(-20)


def _beside_a_locked_one(gate: _Gate) -> None:
    _killed_add(gate)
    _piece(gate, b'{"commit":"')


# Each end that is no gate-start entry of a worktree there: what leaves it, the entries of the story before it, and the
# check that tells it apart, with what a seeded copy holds in its place; None where git's own list does.
_NO_GATE_START = {
    "a-removals": (_a_removals, ["gate-start"], None),
    "another-commits": (_another_commits, [], ("if not (piece.startswith(known) or known.startswith(piece)):", "if False:")),
    "one-beside-a-worktree-git-left-locked": (_beside_a_locked_one, [], (' or "locked" in held:', ":")),
}


@pytest.mark.parametrize("case", [*_NO_GATE_START, *(f"seeded-{case}" for case, (_, _, check) in _NO_GATE_START.items() if check)])
def test_a_cut_off_end_that_is_no_gate_start_of_a_worktree_there(case, tmp_path):
    left, before, check = _NO_GATE_START[case.removeprefix("seeded-")]
    script = _SCRIPT
    if case.startswith("seeded-"):
        script = tmp_path / "sample-skill-root" / "scripts" / _SCRIPT.name
        shutil.copytree(_SCRIPTS, script.parent, ignore=shutil.ignore_patterns("tests", "__pycache__"))
        source = script.read_text(encoding="utf-8")
        assert source.count(check[0]) == 1
        script.write_text(source.replace(*check), encoding="utf-8")
    gate = _Gate(tmp_path, script)
    left(gate)
    done = gate.remove(story=_OTHER)
    assert done.returncode == 0, done.stderr
    ours = [name for name, story, _ in gate.whole_entries() if story == _STORY]
    assert ours == (before if script == _SCRIPT else [*before, "gate-start"])


@pytest.mark.parametrize("call", ["add", "remove"])
def test_one_whose_git_file_is_gone(call, tmp_path):
    gate = _Gate(tmp_path)
    assert gate.add(gate.second).returncode == 0
    (gate.path / ".git").unlink()

    def again() -> subprocess.CompletedProcess:
        return gate.add(gate.first) if call == "add" else gate.remove()

    done = again()
    assert (done.returncode, done.stdout) == (1, "")
    assert f"delete the folder {gate.path} by hand" in done.stderr and "Traceback" not in done.stderr
    assert (gate.path / "sample.txt").is_file()
    assert [entry["entry"] for entry in gate.entries()] == ["gate-start"]
    shutil.rmtree(gate.path)
    done = again()
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["removed"] is True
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
