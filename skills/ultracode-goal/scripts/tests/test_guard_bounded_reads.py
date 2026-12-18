#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the guard's bound on what it reads of an input a worker names.

The guard reads at most a fixed number of bytes of any file or text a worker
names: 4 MiB, 4,194,304 bytes, the bound its module docstring states.

- `test_worker_named_input_bounded`: on a `git commit` that would pass every
  check, one input at a time is replaced by one larger than the bound (the
  hook input on stdin, the story pointer, the tests-ran marker, the recorded
  baseline, the acceptance-test checklist, the staged content of an
  acceptance-test file it lists, the run latch); the guard still exits 0 or 2
  inside the per-call limit, and the bytes it reads exceed those it reads on
  the same call with that input small by no more than the bound and a slack;
  a larger input reads as one that cannot be read, so the call is refused
  where that input decides it (each but the run latch, which decides only a
  call that names it or the store).
- `test_checklist_scanned_in_linear_time`: an acceptance-test checklist near
  the bound costs the guard a few CPU seconds at most (the child's user and
  system time), not the minutes or hours a quadratic scan would take: one
  token with no test file in it, which a scan restarting at each of its
  characters reads quadratically; distinct test-file names with no
  frontmatter, which a deduplication against a list reads quadratically; a
  `generatedTestFiles` entry whose quote stays open over many short lines,
  which joining each line onto the entry reads quadratically.
- `test_line_endings_read_as_before`: the files the guard reads within the
  bound are read as `Path.read_text` reads them, a CRLF or a CR ending a line
  as a line feed does: the call that passes every check with line feeds
  passes with these too.

The per-call limit is the 600 s Claude Code gives a command hook by default,
the armed guard entry setting no `timeout` of its own, given to
`subprocess.run` as its `timeout`. The bytes a process reads are its `rchar`
count in `/proc/self/io`, written by a launcher that runs the guard as its
`__main__`, in 8.0.0's command form (no argument); where the system keeps no
such count the test is skipped. An oversized input is a sparse file, so no
test writes its bytes to disk. Every repository is a real one, its git run
with no global or system configuration; every name, key and value is
invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

try:
    import resource
except ImportError:  # no resource module: the CPU case is skipped
    resource = None

_SCRIPTS = Path(__file__).resolve().parents[1]
_GUARD = _SCRIPTS / "hooks" / "guard_pretooluse.py"
# The guard's read bound: 4 MiB, 4,194,304 bytes, which its module docstring states.
_BOUND = 4 * 1024 * 1024
# An input larger than the bound by far more than the slack below.
_OVERSIZED = _BOUND + 16 * 1024 * 1024
# What two runs of the guard may read apart, besides the bound, on their way to a decision: a module the one run
# imports and the other does not, a git call's output.
_SLACK = 1024 * 1024
# Claude Code's default timeout for a command hook, in seconds: the armed guard entry sets none of its own.
_PER_CALL_LIMIT = 600
_IO_COUNTS = "/proc/self/io"
_STORY = "61-1-sample-story"
_ACCEPTANCE = "tests/acceptance/sample.spec.ts"
# Runs the guard as its `__main__`, then writes the bytes the process read in all.
_LAUNCHER = """\
import runpy
import sys

guard, report = sys.argv[1], sys.argv[2]
sys.argv = [guard]


def read_bytes():
    with open("/proc/self/io", encoding="ascii") as stream:
        for line in stream:
            if line.startswith("rchar:"):
                return int(line.split()[1])
    return -1


try:
    runpy.run_path(guard, run_name="__main__")
finally:
    with open(report, "w", encoding="ascii") as out:
        out.write(str(read_bytes()))
"""


def _git_helper():
    if str(_SCRIPTS / "tests") not in sys.path:
        sys.path.insert(0, str(_SCRIPTS / "tests"))
    import ucg_git

    return ucg_git


def _sparse(path: Path, size: int) -> None:
    """A file of `size` zero bytes at `path`, written as a hole."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as stream:
        stream.truncate(size)


class _World:
    """A repository on a feature branch whose `git commit` passes every check of the guard, and the files it reads."""

    def __init__(self, folder: Path, oversized: str | None, line_end: str = "\n"):
        ucg_git = _git_helper()
        self.repo = ucg_git.init(folder / "repository")
        (self.repo / "README.md").write_text("Sample project\n", encoding="utf-8")
        base = ucg_git.commit(self.repo, "Sample baseline")
        ucg_git.git(self.repo, "checkout", "-q", "-b", "sample-feature")
        acceptance = self.repo / _ACCEPTANCE
        acceptance.parent.mkdir(parents=True)
        if oversized == "staged-acceptance-test":
            _sparse(acceptance, _OVERSIZED)
        else:
            acceptance.write_text('test("signs the sample user in", () => {});\n', encoding="utf-8")
        ucg_git.git(self.repo, "add", "--", _ACCEPTANCE)
        self.impl = folder / "implementation-artifacts"
        self.tests_root = folder / "test-artifacts"
        files = {
            "story-pointer": (self.impl / ".current-story", f"{_STORY}\n"),
            # A line before the baseline one: a CR line end not read as a line end leaves the baseline line
            # no line of its own.
            "tests-ran-marker": (self.impl / f".tests-ran-{_STORY}", f"suite=sample-suite\nbaseline={base}\n"),
            "recorded-baseline": (self.impl / f".baseline-{_STORY}", f"{base}\n"),
            "acceptance-checklist": (
                self.tests_root / f"atdd-checklist-{_STORY}.md",
                f"# Acceptance checklist for {_STORY}\n\n- criterion 1 -> `{_ACCEPTANCE}` (red-phase, must be green)\n",
            ),
        }
        for name, (path, text) in files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            if name == oversized:
                _sparse(path, _OVERSIZED)
            else:
                path.write_bytes(text.replace("\n", line_end).encode("utf-8"))
        if oversized == "run-latch":
            _sparse(self.impl / ".mem-state.json", _OVERSIZED)
        self.env = ucg_git.kernel_env(
            folder / "home",
            {"ULTRACODE_IMPL_ARTIFACTS": str(self.impl), "ULTRACODE_TEST_ARTIFACTS": str(self.tests_root)},
        )
        for name in [name for name in self.env if name.startswith("ULTRACODE_") and name not in ("ULTRACODE_IMPL_ARTIFACTS", "ULTRACODE_TEST_ARTIFACTS")]:
            del self.env[name]
        self.stdin = folder / "hook-input.json"
        if oversized == "hook-input":
            _sparse(self.stdin, _OVERSIZED)
        else:
            event = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "git commit -m 'Sample change'"}, "cwd": str(self.repo)}
            self.stdin.write_text(json.dumps(event), encoding="utf-8")


def _run(world: _World, report: Path) -> tuple[subprocess.CompletedProcess, int]:
    """The guard on the world's call, inside the per-call limit, and the bytes its process read."""
    with open(world.stdin, "rb") as stdin:
        done = subprocess.run(
            [sys.executable, "-c", _LAUNCHER, str(_GUARD), str(report)],
            cwd=world.repo,
            env=world.env,
            stdin=stdin,
            capture_output=True,
            timeout=_PER_CALL_LIMIT,
        )
    return done, int(report.read_text(encoding="ascii"))


_INPUTS = (
    "hook-input",
    "story-pointer",
    "tests-ran-marker",
    "recorded-baseline",
    "acceptance-checklist",
    "staged-acceptance-test",
    "run-latch",
)


@pytest.mark.skipif(not os.access(_IO_COUNTS, os.R_OK), reason="the system keeps no count of the bytes a process reads")
@pytest.mark.parametrize("oversized", _INPUTS)
def test_worker_named_input_bounded(oversized, tmp_path):
    small = _World(tmp_path / "small", None)
    control, control_read = _run(small, tmp_path / "small-read")
    assert control.returncode == 0, ("the call passes every check with its inputs small", control.stdout, control.stderr)

    large = _World(tmp_path / "large", oversized)
    done, large_read = _run(large, tmp_path / "large-read")

    assert done.returncode in (0, 2), (done.returncode, done.stdout[-600:], done.stderr[-600:])
    # An input larger than the bound reads as one that cannot be read; each but the run latch decides this call, so
    # the call is refused (failing closed). The latch decides only a call that names it or the store.
    if oversized != "run-latch":
        assert done.returncode == 2 and b'"deny"' in done.stdout, (done.returncode, done.stdout[-600:], done.stderr[-600:])
    assert control_read > 0 and large_read > 0, (control_read, large_read)
    assert large_read - control_read <= _BOUND + _SLACK, (
        f"with the {oversized} {_OVERSIZED} bytes long, the guard read {large_read - control_read} bytes more than with "
        f"it small, past the bound of {_BOUND} bytes"
    )
    # The bound is the one the guard's docstring states.
    assert "4,194,304 bytes" in " ".join(_GUARD.read_text(encoding="utf-8").split()), "the guard's docstring states no bound"


# What the guard may spend, in CPU seconds, on a checklist near the bound: a scan linear in its length takes a
# fraction of a second, one quadratic in it far longer than the wall limit.
_CPU_BUDGET = 10
_WALL_LIMIT = 60


def _one_token() -> str:
    """A checklist of one token near the bound, which a scan restarting at each of its characters reads in quadratic
    time."""
    token = "sample/" * ((_BOUND - 4096) // len("sample/"))
    return f"# Acceptance checklist for {_STORY}\n\n{token}\n"


def _many_test_files() -> str:
    """A checklist with no frontmatter naming distinct test files up to near the bound, which a deduplication against
    a list reads in quadratic time."""
    names, size, number = [], 0, 0
    while size < _BOUND - 4096 - 64:
        name = f"tests/acceptance/s{number}.test.js"
        names.append(name)
        size += len(name) + 1
        number += 1
    return f"# Acceptance checklist for {_STORY}\n\n" + "\n".join(names) + "\n"


def _carried_entry() -> str:
    """A checklist whose `generatedTestFiles` entry opens a quote and runs on over many short lines up to near the
    bound, which joining one line at a time onto the entry reads in quadratic time."""
    lines = ["---", "generatedTestFiles:", "  - 'tests/acceptance/sample.test.js"]
    lines += ["    x"] * ((_BOUND - 4096) // len("    x\n"))
    return "\n".join(lines) + "\n---\n"


_LONG_CHECKLISTS = {
    "one-token": _one_token,
    "many-distinct-test-files": _many_test_files,
    "a-quoted-entry-carried-over-many-lines": _carried_entry,
}


@pytest.mark.skipif(resource is None, reason="the system gives no CPU time of a child process")
@pytest.mark.parametrize("shape", list(_LONG_CHECKLISTS))
def test_checklist_scanned_in_linear_time(shape, tmp_path):
    world = _World(tmp_path, None)
    checklist = world.tests_root / f"atdd-checklist-{_STORY}.md"
    text = _LONG_CHECKLISTS[shape]()
    assert _BOUND - 8192 < len(text.encode("utf-8")) <= _BOUND, len(text)
    checklist.write_text(text, encoding="utf-8")
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    with open(world.stdin, "rb") as stdin:
        try:
            done = subprocess.run(
                [sys.executable, str(_GUARD)], cwd=world.repo, env=world.env, stdin=stdin, capture_output=True, timeout=_WALL_LIMIT
            )
        except subprocess.TimeoutExpired:
            pytest.fail(f"the guard took more than {_WALL_LIMIT} s on the {shape} checklist of {len(text)} characters")
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    spent = (after.ru_utime + after.ru_stime) - (before.ru_utime + before.ru_stime)

    assert done.returncode in (0, 2), (done.returncode, done.stdout[-600:], done.stderr[-600:])
    assert spent < _CPU_BUDGET, f"the guard spent {spent:.1f} CPU seconds on the {shape} checklist of {len(text)} characters"


@pytest.mark.skipif(not os.access(_IO_COUNTS, os.R_OK), reason="the system keeps no count of the bytes a process reads")
@pytest.mark.parametrize("ending", ["crlf", "cr"])
def test_line_endings_read_as_before(ending, tmp_path):
    world = _World(tmp_path, None, {"crlf": "\r\n", "cr": "\r"}[ending])

    done, _ = _run(world, tmp_path / "read")

    assert done.returncode == 0, ("the files are read as Path.read_text reads them", done.stdout, done.stderr)
