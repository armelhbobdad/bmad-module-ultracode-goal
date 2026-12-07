#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""The steps of the segment launch that `rearm.py` is to run too, as functions.

A shared kernel module, not a command: scripts import it as
``from lib import launch_steps``. `preflight_check.py` runs the launch from its
default mode; the code a launch step and `rearm.py` are to share lives here.

Step 3, ``interpreter_and_tool_paths(project_root, common_dir)``, makes the
state root when it is absent, chooses the interpreter, and looks for ``git``
and ``gh`` on PATH, at every launch. It returns the chosen interpreter's start
path, real path and version (``interpreter``), whether the account can write
the start path and the real path (``account_can_write``), and the ``git`` and
``gh`` paths and real paths with the real path of git's ``--exec-path`` folder
(``tool_paths``), a tool PATH does not give recorded as absent (None). When
no candidate is inside the range it removes each folder it made on the way to
the state root, deepest first, while it is empty, one non-recursive ``rmdir``
each and never a tree delete, so the refusal writes nothing, and raises
``NoInterpreter``.

The chooser, ``choose_interpreter(repository, state_root, recorded=None)``:

- keeps ``recorded`` while its start path runs and reports a version inside
  the range, on the terms a search's answer is taken on;
- otherwise runs ``uv python find --system --no-project --no-config
  --python-preference only-system '>=3.11,<3.16'``, then the same with uv's
  default preference, each from the state root as its working folder, so no
  project file (``.venv``, ``.python-version``, ``uv.toml``, ``pyvenv.cfg``)
  steers the search, and takes the first answer that reports a version inside
  the range when it runs, is no virtual environment (one whose ``sys.prefix``
  differs from its ``sys.base_prefix``), and whose real path, and the folder
  uv found it in, lie outside the repository; an answer inside the repository
  is never started;
- when the account can write the executable that answer's start path leads
  to, or the folder that holds the start path, runs the same search once more
  with PATH cut to the folders of PATH the account cannot write, and takes
  that answer when there is one;
- raises ``NoInterpreter`` when no answer is taken, a uv that cannot start or
  never answers among the causes: its words name the range and the command
  that installs a Python inside it, typed in a terminal.

The start path is absolute and named for the minor version: the path uv
returned when it is named ``python3.<minor>``, else its sibling of that name
with the same real path, else the real path. A version is inside the range by
its minor, so a pre-release of a minor inside it is inside it. The chooser runs
each candidate isolated (``-I -B``) to read its version and prefixes; uv is
found on PATH as ``git`` is, and neither is pinned.

``on_path(name)`` reads PATH as every kernel git call does
(``lib/git_call.py``): only an absolute folder counts, other than the current
folder.

Stdlib only; POSIX only.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import subprocess
from pathlib import Path

from lib.git_call import git_call
from lib.ucg_records import state_root

# The tested range: its lowest minor, and the first minor not tested.
LOWEST = (3, 11)
FIRST_UNTESTED = (3, 16)
RANGE = f">={LOWEST[0]}.{LOWEST[1]},<{FIRST_UNTESTED[0]}.{FIRST_UNTESTED[1]}"
# The command that installs the newest minor inside the range.
INSTALL = f"uv python install {FIRST_UNTESTED[0]}.{FIRST_UNTESTED[1] - 1}"

# The search, its preferences in the order they run, and what a candidate reports when it runs.
_SEARCH = ("python", "find", "--system", "--no-project", "--no-config")
_PREFERENCES = (("--python-preference", "only-system"), ())
_PROBE = (
    "import json, platform, sys; "
    'print(json.dumps({"version": platform.python_version(), "prefix": sys.prefix, "base_prefix": sys.base_prefix}))'
)
_TIMEOUT = 120
_MINOR = re.compile(r"(\d+)\.(\d+)")


class NoInterpreter(Exception):
    """No candidate inside the range: the refusal, its words naming the range and the way out."""


def _refusal() -> NoInterpreter:
    return NoInterpreter(
        f"UCG found no Python inside the tested range {RANGE} to record: uv's search, run from the state root "
        "with no project and no configuration, found none inside it that is no virtual environment and lies "
        f"outside the repository. Install a Python inside the range, typed in a terminal (for example `{INSTALL}`), "
        "then run preflight again."
    )


def in_range(version: str) -> bool:
    """Whether `version`, as `platform.python_version()` writes it, is inside the tested range, by its minor."""
    match = _MINOR.match(version)
    return match is not None and LOWEST <= (int(match[1]), int(match[2])) < FIRST_UNTESTED


def on_path(name: str) -> str | None:
    """The executable `name` in the first absolute folder of PATH that holds one, the current folder left out."""
    here = os.path.realpath(os.getcwd())
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        if not os.path.isabs(folder) or os.path.realpath(folder) == here:
            continue
        candidate = os.path.join(folder, name)
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def account_can_write(path: str) -> bool:
    """Whether the account can write the file `path` names or the folder that holds it."""
    return os.access(path, os.W_OK) or os.access(os.path.dirname(path), os.W_OK)


def start_path(found: str, version: str) -> str:
    """The start path of the interpreter uv found at `found`, whose version is `version`: `found`'s sibling
    named for the minor, `found` itself when it is so named, while it has `found`'s real path; else that real
    path."""
    match = _MINOR.match(version)
    sibling = os.path.join(os.path.dirname(found), f"python{match[1]}.{match[2]}")
    real = os.path.realpath(found)
    return sibling if os.path.realpath(sibling) == real else real


# ---------------------------------------------------------------------------
# The chooser
# ---------------------------------------------------------------------------


def _probe(path: str, cwd) -> dict:
    """What the interpreter at `path` reports when it runs isolated; empty when it does not answer."""
    try:
        done = subprocess.run(
            [path, "-I", "-B", "-c", _PROBE],
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=_TIMEOUT,
        )
        answer = json.loads(done.stdout)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return {}
    return answer if done.returncode == 0 and isinstance(answer, dict) else {}


def _inside(path: str, folder: str) -> bool:
    return os.path.commonpath([path, folder]) == folder


def _taken(found: str, repository: str, cwd) -> dict | None:
    """The interpreter at `found`, when the chooser can take it; None when it refuses it. One inside the
    repository is refused before it is started."""
    real = os.path.realpath(found)
    if _inside(real, repository) or _inside(os.path.realpath(os.path.dirname(found)), repository):
        return None
    answer = _probe(found, cwd)
    if not in_range(str(answer.get("version"))) or answer.get("prefix") != answer.get("base_prefix"):
        return None
    return {"start_path": start_path(found, answer["version"]), "real_path": real, "version": answer["version"]}


def _search(uv: str, repository: str, cwd, env) -> dict | None:
    """The first answer of the search, system interpreters only, then uv's default preference, that the chooser
    takes; None when it takes none."""
    for preference in _PREFERENCES:
        try:
            done = subprocess.run(
                [uv, *_SEARCH, *preference, RANGE],
                cwd=cwd,
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=_TIMEOUT,
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        for found in done.stdout.splitlines():
            taken = _taken(found, repository, cwd)
            if taken is not None:
                return taken
    return None


def _unwritable_path() -> str:
    """PATH cut to its folders the account cannot write."""
    folders = os.environ.get("PATH", "").split(os.pathsep)
    return os.pathsep.join(folder for folder in folders if not os.access(folder, os.W_OK))


def choose_interpreter(repository, state_root, recorded: dict | None = None) -> dict:
    """The interpreter to record: its start path, real path and version. Raises NoInterpreter."""
    repository = os.path.realpath(repository)
    if recorded is not None:
        kept = _taken(recorded["start_path"], repository, state_root)
        if kept is not None:
            return kept
    uv = on_path("uv")
    if uv is None:
        raise _refusal()
    chosen = _search(uv, repository, state_root, None)
    if chosen is not None and account_can_write(chosen["start_path"]):
        again = _search(uv, repository, state_root, dict(os.environ, PATH=_unwritable_path()))
        if again is not None:
            chosen = again
    if chosen is None:
        raise _refusal()
    return chosen


# ---------------------------------------------------------------------------
# The git and gh paths
# ---------------------------------------------------------------------------


def _real(path: str | None) -> str | None:
    return os.path.realpath(path) if path is not None else None


def tool_paths() -> dict:
    """The `git` and `gh` PATH gives and their real paths, and the real path of git's `--exec-path` folder; a tool
    PATH does not give, None."""
    git, gh = on_path("git"), on_path("gh")
    exec_path = None
    if git is not None:
        exec_path = _real(git_call(["git", "--exec-path"], cwd=None, write=False, text=True, timeout=_TIMEOUT).stdout.strip())
    return {"git": git, "git_real_path": _real(git), "gh": gh, "gh_real_path": _real(gh), "git_exec_path": exec_path}


# ---------------------------------------------------------------------------
# Step 3
# ---------------------------------------------------------------------------


def _top_level(project_root) -> str:
    """The checkout that holds `project_root`: the first folder at or above its real path that holds a `.git`."""
    folder = Path(os.path.realpath(project_root))
    return str(next(candidate for candidate in (folder, *folder.parents) if os.path.lexists(candidate / ".git")))


def _make(folder: Path) -> list[Path]:
    """Make `folder` and each missing folder above it; the folders made, the topmost first."""
    missing = []
    while not os.path.lexists(folder):
        missing.append(folder)
        folder = folder.parent
    for made in reversed(missing):
        made.mkdir()
    return missing[::-1]


def interpreter_and_tool_paths(project_root, common_dir) -> dict:
    """Launch step 3 on the repository at `project_root`, whose git common dir is `common_dir`. Raises
    NoInterpreter, having removed each folder it made."""
    root = state_root(common_dir)
    made = _make(root)
    try:
        chosen = choose_interpreter(_top_level(project_root), root)
    except NoInterpreter:
        for folder in reversed(made):
            with contextlib.suppress(OSError):
                os.rmdir(folder)
        raise
    return {
        "interpreter": chosen,
        "account_can_write": {
            "start_path": account_can_write(chosen["start_path"]),
            "real_path": account_can_write(chosen["real_path"]),
        },
        "tool_paths": tool_paths(),
    }
