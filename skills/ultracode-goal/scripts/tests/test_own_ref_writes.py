#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the ref writes UCG makes itself: the guard lets each through, and each keeps the repository's hooks.

The launch makes the Epic branch (`run_launch.py`) and the gate makes and takes
away its worktree (`gate_worktree.py`), each as one kernel call of the session.

- `test_run_launch_zero_denies`: on a repository a segment launch pinned, its
  hooks armed, the launch that makes the Epic branch is let through by the
  armed guard, and makes it.
- `test_gate_worktree_zero_denies`: so are the gate worktree's `add`, an `add`
  over one left there, and its `remove`, on that branch. Its seeded case sends
  one of the same calls in a form the guard refuses, and the count holds it.
- `test_writes_keep_repository_hooks`: in a repository whose `post-checkout`
  hook appends a line to a file outside the work tree, the add and the Epic
  branch's creation each run that hook once, through a call of `git_call` that
  passes `write` true and stands in the list of write sites of
  `test_git_call.py`. Its seeded case is a copy of `gate_worktree.py` whose add
  passes `write` false, so that no hook runs, and the check reports it.
- `test_every_write_passes_write_true`: so do the gate worktree's removal and
  the switch to an Epic branch that exists.

A process named `claude` that the test starts stands in for Claude Code
(`stand_in_claude.py`), and the launch runs on the shared launch fixture,
`launch_repository` in `conftest.py`. Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import ast
import json
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_TESTS = _SCRIPTS / "tests"
_KERNEL_FLAGS = ("-I", "-S", "-B")
_EPIC = "61"
_BRANCH = f"ultracode/epic-{_EPIC}"
_STORY = "61-1-sample-story"


def _helper(name: str):
    if str(_TESTS) not in sys.path:
        sys.path.insert(0, str(_TESTS))
    return __import__(name)


def _git(repo: Path, *words: str) -> str:
    return _helper("ucg_git").git(repo, *words)


def _tip(repo: Path, branch: str) -> str:
    """The commit `branch` points at; empty where there is no such branch."""
    return _helper("ucg_git").run(repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}").stdout.strip()


class _Armed:
    """A repository a segment launch pinned, on its protected branch, with UCG's hooks armed, and a session's kernel
    calls there, each after the armed guard read it."""

    def __init__(self, fixture, tmp_path: Path):
        done = fixture.run()
        assert done.returncode == 0, done.stderr
        self.repo, self.env, self.tmp_path = fixture.repo, fixture.env, tmp_path
        self.impl = self.repo / "_bmad-output" / "implementation-artifacts"
        self.start = json.loads(done.stdout)["launch"]["interpreter"]["start_path"]
        settings = json.loads((self.repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
        self.hook = settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"]

    def call(self, script: str, *words: str, after: str = ""):
        """The session's call of `script` with `words`, `after` put behind it as it stands."""
        command = shlex.join([self.start, *_KERNEL_FLAGS, str(_SCRIPTS / script), *words]) + after
        return _helper("stand_in_claude").session(self.tmp_path, self.repo, self.env, command, guard=self.hook)

    def launch(self):
        return self.call("run_launch.py", "--epic", _EPIC, "--profile", "light", "--mode", "headless")

    def gate(self, verb: str, *words: str, after: str = ""):
        where = ["--project-root", str(self.repo), "--story", _STORY, "--impl-artifacts", str(self.impl)]
        return self.call("gate_worktree.py", verb, *where, *words, after=after)


def _denies(calls: list) -> list[str]:
    """What the guard answered to each of `calls` it did not let through."""
    return [seen.guard_output or "no reason" for seen in calls if seen.guard_exit != 0 or '"deny"' in seen.guard_output]


# ---------------------------------------------------------------------------
# Zero denies
# ---------------------------------------------------------------------------


def test_run_launch_zero_denies(launch_repository, tmp_path):
    armed = _Armed(launch_repository, tmp_path)
    base = _tip(armed.repo, "main")
    assert base and not _tip(armed.repo, _BRANCH)
    seen = armed.launch()
    assert _denies([seen]) == []
    assert seen.done.returncode == 0, seen.done.stderr
    assert _tip(armed.repo, _BRANCH) == base
    assert _git(armed.repo, "symbolic-ref", "HEAD").strip() == f"refs/heads/{_BRANCH}"


@pytest.mark.parametrize("form", ["the-calls-the-gate-makes", "seeded-a-call-that-writes-its-output-to-a-file"])
def test_gate_worktree_zero_denies(form, launch_repository, tmp_path):
    armed = _Armed(launch_repository, tmp_path)
    _git(armed.repo, "switch", "-q", "-c", _BRANCH)
    commit = _tip(armed.repo, _BRANCH)
    worktree = armed.impl / f".gate-worktree-{_STORY}"
    if form.startswith("seeded"):
        # The guard lets a kernel script run as one simple command only.
        seen = armed.gate("add", "--commit", commit, after=f" > {shlex.quote(str(tmp_path / 'sample-output'))}")
        assert len(_denies([seen])) == 1
        return
    calls, stands = [], []
    for verb, words in (("add", ["--commit", commit]), ("add", ["--commit", commit]), ("remove", [])):
        calls.append(armed.gate(verb, *words))
        assert calls[-1].done.returncode == 0, calls[-1].done.stderr
        stands.append(worktree.is_dir())
    assert _denies(calls) == []
    assert stands == [True, True, False]


# ---------------------------------------------------------------------------
# The repository's own hooks
# ---------------------------------------------------------------------------

# The words that name each write to git, and the script that makes it.
_WRITES = {"gate_worktree": ("gate_worktree.py", "worktree", "add"), "run_launch": ("run_launch.py", "switch", "--create")}


def _write_sites(source: str, words: tuple[str, ...]) -> dict[str, object]:
    """The value each function of `source` passes as `write` to a `git_call` whose argv holds `words`."""
    found = {}
    for function in ast.walk(ast.parse(source)):
        if not isinstance(function, ast.FunctionDef):
            continue
        for call in ast.walk(function):
            if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "git_call"):
                continue
            named = [node.value for node in ast.walk(call.args[0]) if isinstance(node, ast.Constant)]
            if all(word in named for word in words):
                [write] = [keyword.value for keyword in call.keywords if keyword.arg == "write"]
                found[function.name] = ast.literal_eval(write)
    return found


def _hook_problems(scripts: Path, script: str, words: tuple[str, ...], ran: list[str]) -> list[str]:
    """How `script` under `scripts`, whose write that names `words` was just made once, differs from one that keeps
    the repository's hooks: `ran` is what its `post-checkout` hook left."""
    problems = [] if ran == ["ran"] else [f"the hook ran {len(ran)} times"]
    sites = _write_sites((scripts / script).read_text(encoding="utf-8"), words)
    if len(sites) != 1:
        problems.append(f"{script} makes that write at {len(sites)} sites")
    listed = _helper("test_git_call")._WRITE_SITES
    for function, write in sites.items():
        if write is not True:
            problems.append(f"{function} passes write {write!r}")
        if (script, function) not in listed:
            problems.append(f"{function} is in no list of write sites")
    return problems


def _keep_hooks(repo: Path, log: Path) -> None:
    """A `post-checkout` hook of `repo` that appends one line to `log`, a file outside its work tree."""
    hook = repo / ".git" / "hooks" / "post-checkout"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text(f"#!/bin/sh\necho ran >> {shlex.quote(str(log))}\n", encoding="utf-8")
    hook.chmod(0o755)


def _copy_with_an_add_that_reads(root: Path) -> Path:
    """A copy of the kernel whose `gate_worktree.py` passes `write` false where it adds the worktree."""
    copy = root / "scripts"
    shutil.copytree(_SCRIPTS, copy, ignore=shutil.ignore_patterns("__pycache__", "tests"))
    script = copy / "gate_worktree.py"
    source = script.read_text(encoding="utf-8")
    at = source.index("write=True", source.index('"worktree", "add"'))
    script.write_text(source[:at] + "write=False" + source[at + len("write=True") :], encoding="utf-8")
    return copy


@pytest.mark.parametrize("write", ["gate_worktree", "run_launch", "seeded-gate-worktree-add-passing-write-false"])
def test_writes_keep_repository_hooks(write, launch_repository, tmp_path):
    log = tmp_path / "hook-log"
    script, *words = _WRITES.get(write, _WRITES["gate_worktree"])
    scripts = _SCRIPTS
    if write == "run_launch":
        armed = _Armed(launch_repository, tmp_path)
        _keep_hooks(armed.repo, log)
        done = armed.launch().done
    else:
        if write.startswith("seeded"):
            scripts = _copy_with_an_add_that_reads(tmp_path / "sample-skill-root")
        repo, env = launch_repository.repo, launch_repository.env
        _keep_hooks(repo, log)
        argv = [sys.executable, *_KERNEL_FLAGS, str(scripts / script), "add", "--project-root", str(repo), "--story", _STORY]
        argv += ["--commit", "HEAD", "--impl-artifacts", str(repo / "_bmad-output" / "implementation-artifacts")]
        done = subprocess.run(argv, cwd=repo, env=env, capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr
    ran = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    problems = _hook_problems(scripts, script, tuple(words), ran)
    if write.startswith("seeded"):
        assert "the hook ran 0 times" in problems and "passes write False" in " ".join(problems), problems
    else:
        assert problems == []


@pytest.mark.parametrize(
    ("script", "word", "functions"),
    [("gate_worktree.py", "--force", ["remove_worktree"]), ("run_launch.py", "switch", ["_create", "_switch"])],
    ids=["the-removal", "the-switch"],
)
def test_every_write_passes_write_true(script, word, functions):
    source = (_SCRIPTS / script).read_text(encoding="utf-8")
    assert _write_sites(source, (word,)) == {function: True for function in functions}
