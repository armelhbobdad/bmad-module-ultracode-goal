"""Real git repositories for the tests, with no global and no system git configuration.

A test file that needs a repository imports this module itself; in
`conftest.py` only the shared launch fixture does, inside its body. It is the
one place a test starts git (a kernel script's own git calls go through
`lib/git_call.py`):

- `env(extra)` is the environment of every git this module starts: the
  process's own less every `GIT_*` variable, with `GIT_CONFIG_GLOBAL` at the
  null device, `GIT_CONFIG_NOSYSTEM=1`, `GIT_TERMINAL_PROMPT=0`, and
  `core.excludesFile` and `core.attributesFile` given as the null device,
  `maintenance.auto` as false and `user.useConfigOnly` as true through
  `GIT_CONFIG_COUNT`, and `extra` on top. So neither the account's configuration nor the host's reaches a test's
  repository, nor the account's own ignore and attributes files (`git/ignore`
  and `git/attributes` under XDG_CONFIG_HOME or `~/.config`, which git reads
  when those two settings are unset), and a `GIT_DIR` a test inherits steers
  none of them. A commit, a merge or a fetch starts no automatic maintenance,
  which git runs in the background after the command returns: it would hold a
  lock file under `.git/objects/` while the test goes on. And git makes up no
  author from the machine's name: a commit in a repository with no author of
  its own fails on every machine, not only on one whose name gives git none.
- `run(cwd, *args)` starts git and returns the finished process; `git(cwd,
  *args)` returns its output and fails the test when git fails.
- `init(path)` makes a repository on the branch `main` whose own
  configuration holds an invented author and no signing; `set_author(repo)`
  puts them in a repository made another way, such as a clone; `commit(repo,
  message)` commits everything in its work tree and returns the commit id.
- `git_path()` is the absolute path of the git on PATH, for a test that wraps it.
- `kernel_env(folder, extra)` is the environment of a process that runs a
  kernel script. A kernel git call drops every `GIT_*` variable it inherits,
  the null settings above among them, so HOME and XDG_CONFIG_HOME point at
  `folder`, an empty folder, and git finds no account configuration there;
  ULTRACODE_STATE_ROOT points below it, so the script resolves no record under
  the account home. The host's system configuration stays read.

Stdlib only.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

# What every git this module starts runs with, whatever the test inherits: no
# global or system configuration, no ignore or attributes file of the account's,
# no automatic maintenance, and no author git makes up from the machine's name,
# which one machine has and another lacks: a commit in a repository with no
# author of its own fails on each. The settings reach git through the environment.
NULL_SETTINGS = {
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_TERMINAL_PROMPT": "0",
    "GIT_CONFIG_COUNT": "4",
    "GIT_CONFIG_KEY_0": "core.excludesFile",
    "GIT_CONFIG_VALUE_0": os.devnull,
    "GIT_CONFIG_KEY_1": "core.attributesFile",
    "GIT_CONFIG_VALUE_1": os.devnull,
    "GIT_CONFIG_KEY_2": "maintenance.auto",
    "GIT_CONFIG_VALUE_2": "false",
    "GIT_CONFIG_KEY_3": "user.useConfigOnly",
    "GIT_CONFIG_VALUE_3": "true",
}

# The invented author of every commit a test makes.
AUTHOR_NAME = "Sample Author"
AUTHOR_EMAIL = "author@example.invalid"


def _without_git_variables() -> dict[str, str]:
    return {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}


def env(extra: dict[str, str] | None = None) -> dict[str, str]:
    """The environment of a git a test starts: no inherited `GIT_*` variable, no global or system
    configuration, no ignore or attributes file of the account's, no automatic maintenance, no author git makes up."""
    environment = _without_git_variables()
    environment.update(NULL_SETTINGS)
    environment.update(extra or {})
    return environment


def git_path() -> str:
    """The absolute path of the git on PATH."""
    found = shutil.which("git")
    if not found:
        raise FileNotFoundError("these tests need git on PATH")
    return os.path.abspath(found)


def run(
    cwd: str | os.PathLike,
    *args: str,
    extra: dict[str, str] | None = None,
    input: str | bytes | None = None,
    text: bool = True,
    timeout: float | None = 120,
) -> subprocess.CompletedProcess:
    """Start git with `args` in `cwd`; the finished process, output captured."""
    return subprocess.run(
        [git_path(), *args],
        cwd=cwd,
        env=env(extra),
        input=input,
        capture_output=True,
        text=text,
        timeout=timeout,
        check=False,
    )


def git(cwd: str | os.PathLike, *args: str, extra: dict[str, str] | None = None, input: str | None = None) -> str:
    """Start git with `args` in `cwd` and return its output; a git that fails fails the test."""
    done = run(cwd, *args, extra=extra, input=input)
    if done.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed ({done.returncode}): {done.stderr.strip()}")
    return done.stdout


def init(path: str | os.PathLike) -> Path:
    """A new repository at `path`, on the branch `main`, its author in its own configuration."""
    repo = Path(path)
    repo.mkdir(parents=True, exist_ok=True)
    git(repo, "init", "-q", "-b", "main")
    set_author(repo)
    return repo


def set_author(repo: str | os.PathLike) -> None:
    """Put the invented author, whose commits and tags are unsigned, in the configuration of `repo`, such as a clone's."""
    for name, value in (
        ("user.name", AUTHOR_NAME),
        ("user.email", AUTHOR_EMAIL),
        ("commit.gpgsign", "false"),
        ("tag.gpgsign", "false"),
    ):
        git(repo, "config", name, value)


def commit(repo: str | os.PathLike, message: str) -> str:
    """Commit everything in the work tree of `repo`; the new commit's id."""
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)
    return git(repo, "rev-parse", "HEAD").strip()


def kernel_env(folder: str | os.PathLike, extra: dict[str, str] | None = None) -> dict[str, str]:
    """The environment of a process that runs a kernel script: an empty home, Claude Code's configuration folder and
    a state root below it, and none of the variables a Claude Code session running the suite sets and the operator's
    terminal does not: with `CLAUDE_PID`, the guard hands each kernel call it lets through the session of that process,
    and the two of bare mode and of safe mode make a story start say that such a session runs none of UCG's hooks."""
    home = Path(folder)
    home.mkdir(parents=True, exist_ok=True)
    environment = _without_git_variables()
    for name in ("CLAUDECODE", "CLAUDE_PID", "CLAUDE_CODE_SIMPLE", "CLAUDE_CODE_SAFE_MODE"):
        environment.pop(name, None)
    environment.update(
        HOME=str(home),
        XDG_CONFIG_HOME=str(home),
        CLAUDE_CONFIG_DIR=str(home / ".claude"),
        ULTRACODE_STATE_ROOT=str(home / "state-root"),
    )
    environment.update(extra or {})
    return environment
