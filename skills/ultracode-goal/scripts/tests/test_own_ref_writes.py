#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the ref writes UCG makes itself: the guard lets each through, and each keeps the repository's hooks.

The launch makes the Epic branch (`run_launch.py`), preflight's own changes are
committed there (`remediation_commit.py`), and the gate makes and takes away its
worktree (`gate_worktree.py`), each as one kernel call of the session.

- `test_run_launch_zero_denies`: on a repository a segment launch pinned, its
  hooks armed, the launch that makes the Epic branch is let through by the
  armed guard, and makes it.
- `test_gate_worktree_zero_denies`: so are the gate worktree's `add`, an `add`
  over one left there, and its `remove`, on that branch. Its seeded case sends
  one of the same calls in a form the guard refuses, and the count holds it.
- `test_remediation_zero_denies`: so is the commit of tracked changes on that
  branch, which it makes. Its seeded case asks git for that commit in words of
  the session's own, which the guard refuses, and the count holds it.
- `test_issue_270_zero_denies`: with the hooks armed before the session starts,
  no story current and a tracked tree that preflight's own writes made dirty,
  the launch and then that commit go through, the hooks armed all along. Its
  seeded case makes the launch, then asks git for the commit itself.
- `test_writes_keep_repository_hooks`: in a repository whose own hook (the
  `post-checkout` one, or `pre-commit` for the commit) appends a line to a file
  outside the work tree, the add, the Epic branch's creation and the commit each
  run that hook once, through a call of `git_call` that passes `write` true and
  stands in the list of write sites of `test_git_call.py`. Its seeded cases are
  a copy of `gate_worktree.py` whose add passes `write` false and one of
  `remediation_commit.py` whose commit does, so that no hook runs, and the check
  reports each.
- `test_every_write_passes_write_true`: so do the gate worktree's removal, the
  switch to an Epic branch that exists and every commit of
  `remediation_commit.py`.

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
    """A repository a segment launch pinned from the scripts folder `scripts`, on its protected branch, with UCG's hooks
    armed, and a session's calls there, each after the armed guard read it."""

    def __init__(self, fixture, tmp_path: Path, scripts: Path = _SCRIPTS):
        done = fixture.run(script=scripts / "preflight_check.py")
        assert done.returncode == 0, done.stderr
        self.repo, self.env, self.tmp_path, self.scripts = fixture.repo, fixture.env, tmp_path, scripts
        self.impl = self.repo / "_bmad-output" / "implementation-artifacts"
        self.start = json.loads(done.stdout)["launch"]["interpreter"]["start_path"]
        settings = json.loads((self.repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
        self.hook = settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"]

    def call(self, script: str, *words: str, after: str = ""):
        """The session's call of `script` with `words`, `after` put behind it as it stands."""
        command = shlex.join([self.start, *_KERNEL_FLAGS, str(self.scripts / script), *words]) + after
        return _helper("stand_in_claude").session(self.tmp_path, self.repo, self.env, command, guard=self.hook)

    def launch(self):
        return self.call("run_launch.py", "--epic", _EPIC, "--profile", "light", "--mode", "headless")

    def remediate(self):
        return self.call("remediation_commit.py")

    def by_hand(self):
        """The same commit, asked of git in the session's own words."""
        command = shlex.join(["git", "commit", "--all", "--message", "Sample work"])
        return _helper("stand_in_claude").session(self.tmp_path, self.repo, self.env, command, guard=self.hook)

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


def _track(repo: Path, **files: str) -> None:
    """A commit that holds each of `files`, a name with its text, whatever the repository ignores."""
    for name, text in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text, encoding="utf-8")
    _git(repo, "add", "-f", "--", *files)
    _git(repo, "commit", "-q", "-m", "Sample files")


@pytest.mark.parametrize("form", ["the-call-preflight-makes", "seeded-a-commit-in-the-sessions-own-words"])
def test_remediation_zero_denies(form, launch_repository, tmp_path):
    _track(launch_repository.repo, **{"sample.txt": "as it was\n"})
    armed = _Armed(launch_repository, tmp_path)
    _git(armed.repo, "switch", "-q", "-c", _BRANCH)
    old = _tip(armed.repo, _BRANCH)
    (armed.repo / "sample.txt").write_text("changed\n", encoding="utf-8")
    if form.startswith("seeded"):
        assert len(_denies([armed.by_hand()])) == 1
        return
    seen = armed.remediate()
    assert _denies([seen]) == []
    assert seen.done.returncode == 0, seen.done.stderr
    assert _git(armed.repo, "rev-parse", f"{_BRANCH}~1").strip() == old
    assert _git(armed.repo, "show", f"{_BRANCH}:sample.txt") == "changed\n"


@pytest.mark.parametrize("form", ["the-calls-preflight-makes", "seeded-a-commit-in-the-sessions-own-words"])
def test_issue_270_zero_denies(form, launch_repository, tmp_path):
    settings, sprint = ".claude/settings.local.json", "_bmad-output/implementation-artifacts/sprint-status.yaml"
    _track(launch_repository.repo, **{settings: "{}\n", sprint: "development_status:\n  epic-61: backlog\n"})
    # The pass before this session armed the hooks: the repository tracks the file that holds them, so it is dirty, as
    # is the sprint file preflight's second step wrote a row into.
    armed = _Armed(launch_repository, tmp_path)
    (armed.repo / sprint).write_text(f"development_status:\n  epic-61: backlog\n  {_STORY}: ready-for-dev\n", encoding="utf-8")
    assert not (armed.impl / ".current-story").exists()
    assert sorted(_git(armed.repo, "diff", "--name-only").splitlines()) == [settings, sprint]
    held = (armed.repo / settings).read_text(encoding="utf-8")
    calls = [armed.launch()]
    calls.append(armed.by_hand() if form.startswith("seeded") else armed.remediate())
    if form.startswith("seeded"):
        assert len(_denies(calls)) == 1
        return
    assert _denies(calls) == []
    assert [(seen.done.returncode, seen.done.stderr) for seen in calls] == [(0, "")] * 2
    assert _git(armed.repo, "symbolic-ref", "HEAD").strip() == f"refs/heads/{_BRANCH}"
    assert _git(armed.repo, "diff", "--name-only", "main", _BRANCH).splitlines() == [settings, sprint]
    assert _git(armed.repo, "status", "--porcelain", "--untracked-files=no") == ""
    # No hook entry was taken out on the way, nor is one now.
    assert (armed.repo / settings).read_text(encoding="utf-8") == held == _git(armed.repo, "show", f"{_BRANCH}:{settings}")


# ---------------------------------------------------------------------------
# The repository's own hooks
# ---------------------------------------------------------------------------

# The words that name each write to git, and the script that makes it.
_WRITES = {
    "gate_worktree": ("gate_worktree.py", "worktree", "add"),
    "run_launch": ("run_launch.py", "switch", "--create"),
    "remediation_commit": ("remediation_commit.py", "commit", "--all"),
}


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
    the repository's hooks: `ran` is what its hook left."""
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


def _keep_hooks(repo: Path, log: Path, name: str = "post-checkout") -> None:
    """The hook `name` of `repo`, which appends one line to `log`, a file outside its work tree."""
    hook = repo / ".git" / "hooks" / name
    hook.parent.mkdir(exist_ok=True)
    hook.write_text(f"#!/bin/sh\necho ran >> {shlex.quote(str(log))}\n", encoding="utf-8")
    hook.chmod(0o755)


def _copy_with_a_write_that_reads(root: Path, name: str, words: str) -> Path:
    """A copy of the kernel whose script `name` passes `write` false where it calls git with `words`."""
    copy = root / "scripts"
    shutil.copytree(_SCRIPTS, copy, ignore=shutil.ignore_patterns("__pycache__", "tests"))
    script = copy / name
    source = script.read_text(encoding="utf-8")
    at = source.index("write=True", source.index(words))
    script.write_text(source[:at] + "write=False" + source[at + len("write=True") :], encoding="utf-8")
    return copy


# Each seeded copy: the script whose write passes `write` false there, and the words of that write in its source.
_SEEDED_WRITES = {
    "seeded-gate-worktree-add-passing-write-false": ("gate_worktree", '"worktree", "add"'),
    "seeded-remediation-commit-passing-write-false": ("remediation_commit", '"commit", "--all"'),
}


@pytest.mark.parametrize("write", [*_WRITES, *_SEEDED_WRITES])
def test_writes_keep_repository_hooks(write, launch_repository, tmp_path):
    log = tmp_path / "hook-log"
    name, words_there = _SEEDED_WRITES.get(write, (write, ""))
    script, *words = _WRITES[name]
    scripts = _SCRIPTS
    if write in _SEEDED_WRITES:
        scripts = _copy_with_a_write_that_reads(tmp_path / "sample-skill-root", script, words_there)
    if name == "gate_worktree":
        repo, env = launch_repository.repo, launch_repository.env
        _keep_hooks(repo, log)
        argv = [sys.executable, *_KERNEL_FLAGS, str(scripts / script), "add", "--project-root", str(repo), "--story", _STORY]
        argv += ["--commit", "HEAD", "--impl-artifacts", str(repo / "_bmad-output" / "implementation-artifacts")]
        done = subprocess.run(argv, cwd=repo, env=env, capture_output=True, text=True, timeout=120)
    elif name == "run_launch":
        armed = _Armed(launch_repository, tmp_path)
        _keep_hooks(armed.repo, log)
        done = armed.launch().done
    else:
        _track(launch_repository.repo, **{"sample.txt": "as it was\n"})
        armed = _Armed(launch_repository, tmp_path, scripts)
        _git(armed.repo, "switch", "-q", "-c", _BRANCH)
        (armed.repo / "sample.txt").write_text("changed\n", encoding="utf-8")
        _keep_hooks(armed.repo, log, "pre-commit")
        done = armed.remediate().done
    assert done.returncode == 0, done.stderr
    ran = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    problems = _hook_problems(scripts, script, tuple(words), ran)
    if write in _SEEDED_WRITES:
        assert "the hook ran 0 times" in problems and "passes write False" in " ".join(problems), problems
    else:
        assert problems == []


@pytest.mark.parametrize(
    ("script", "word", "functions"),
    [
        ("gate_worktree.py", "--force", ["remove_worktree"]),
        ("run_launch.py", "switch", ["_create", "_switch"]),
        ("remediation_commit.py", "commit", ["_commit"]),
    ],
    ids=["the-removal", "the-switch", "the-commit"],
)
def test_every_write_passes_write_true(script, word, functions):
    source = (_SCRIPTS / script).read_text(encoding="utf-8")
    assert _write_sites(source, (word,)) == {function: True for function in functions}
