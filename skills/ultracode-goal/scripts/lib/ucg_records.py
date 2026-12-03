#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""The one record resolver: the path of every record UCG keeps outside a story's tree.

A shared kernel module, not a command: scripts import it as
``from lib import ucg_records``. No script builds a record path itself, and
this module never creates a folder: it only says where a record lies.

Two homes hold the records it serves:

- the state root, ``<base>/repos/<key>/``, for every record shared across
  stories or written outside a story's tree;
- the common-dir copies, ``<git common dir>/ucg/``, for pin copy 1, the
  pin-history copy and the run-history chain.

``<key>`` is the first 16 hex of the sha256 of
``os.path.normcase(os.path.realpath(<git common dir>))``, so a linked worktree
and its main checkout share one state root, and two clones never do.

The git common dir is found from a folder without starting git, by reading the
first ``.git`` at or above it. Two layouts are known: a ``.git`` folder (a main
checkout), and a ``.git`` file whose ``gitdir:`` line names a folder that holds
a ``commondir`` file (a linked worktree). Anything else is refused with
``GitLayoutError``: a file with no ``gitdir:`` line, a pointer to a missing
folder, a gitdir with no ``commondir`` file (a submodule checkout, or a clone
made with ``--separate-git-dir``), a common dir with no ``HEAD``, or an entry
that is neither a file nor a folder.

``<base>`` is ``ULTRACODE_STATE_ROOT`` while it is set, else ``.ultracode-goal``
under the home folder of the OS account record, read from the account database
and never from ``HOME``. Pin copy 1 is not read yet: no script writes it, so
every repository is one with no pin copy 1 and gets that base.

The records kept as they were before the state root existed (the health-check
seen cache, the split records beside the story files) are not served here.

Stdlib only; POSIX only (``pwd``).
"""

from __future__ import annotations

import hashlib
import os
import pwd
import re
import stat
from pathlib import Path
from types import MappingProxyType

STATE_ROOT_VARIABLE = "ULTRACODE_STATE_ROOT"

STATE_ROOT = "state-root"
COMMON_DIR = "common-dir"

_BASE_NAME = ".ultracode-goal"
_REPOS = "repos"
_COPIES = "ucg"
_KEY_LENGTH = 16
_POINTER_LIMIT = 4096  # bytes read from a `.git` file or a `commondir` file
_GITDIR_PREFIX = b"gitdir: "

# Every record kind served: the home it lies in and its path below that home.
# A part in braces is given by the caller.
RECORD_KINDS = MappingProxyType(
    {
        # The common dir's copies.
        "pin-copy-1": (COMMON_DIR, "pin.json"),
        "pin-history-copy": (COMMON_DIR, "pin-history.jsonl"),
        "old-pin-history-copy": (COMMON_DIR, "pin-history-{date}.jsonl"),
        "run-history": (COMMON_DIR, "run-history.jsonl"),
        # The pin.
        "pin-copy-2": (STATE_ROOT, "pin/pin.json"),
        "pin-history": (STATE_ROOT, "pin/history.jsonl"),
        "old-pin-history": (STATE_ROOT, "pin/history-{date}.jsonl"),
        # Runs, and the guard's handoff slots.
        "run-record": (STATE_ROOT, "runs/{run_id}.json"),
        "handoff-slot": (STATE_ROOT, "runs/handoff/{pid}-{start_time}-{command_hash}.json"),
        # Segments and the tip.
        "segment-record": (STATE_ROOT, "segments/{segment_id}/{name}.jsonl"),
        "tip-record": (STATE_ROOT, "tip/{segment_id}.jsonl"),
        "tip-rulings": (STATE_ROOT, "tip/rulings.jsonl"),
        "gate-worktrees": (STATE_ROOT, "tip/gate-worktrees.jsonl"),
        # Logs.
        "epic-close": (STATE_ROOT, "logs/epic-close.jsonl"),
        "step-log": (STATE_ROOT, "resolve/step-log.jsonl"),
        "guard-log": (STATE_ROOT, "logs/guard.jsonl"),
        "queue": (STATE_ROOT, "queue/items.jsonl"),
        "metrics": (STATE_ROOT, "metrics/rows.jsonl"),
        # The privacy check.
        "folder-register": (STATE_ROOT, "privacy/folders.jsonl"),
        "key-source-cache": (STATE_ROOT, "privacy/key-sources.jsonl"),
        "privacy-terms": (STATE_ROOT, "privacy-terms.txt"),
    }
)

_PART = re.compile(r"\{(\w+)\}")
_PART_VALUE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:+-]{0,199}")
_FIXED = frozenset((home, template) for home, template in RECORD_KINDS.values() if "{" not in template)


class GitLayoutError(Exception):
    """A `.git` the reader does not know."""


# ---------------------------------------------------------------------------
# The git common dir, read from `.git`
# ---------------------------------------------------------------------------


def _read_pointer(path: Path) -> str:
    """The first line of a small file that names a path, without its line end."""
    with open(path, "rb") as handle:
        data = handle.read(_POINTER_LIMIT)
    line = data.split(b"\n", 1)[0].rstrip(b"\r")
    return os.fsdecode(line)


def _is_regular(path: Path) -> bool:
    try:
        return stat.S_ISREG(os.stat(path).st_mode)
    except OSError:
        return False


def _layout_common_dir(dot_git: Path, mode: int) -> Path | None:
    """The common dir a known layout names, or None for a layout the reader does not know."""
    if stat.S_ISDIR(mode):
        common = dot_git
    elif stat.S_ISREG(mode):
        line = _read_pointer(dot_git)
        prefix = os.fsdecode(_GITDIR_PREFIX)
        if not line.startswith(prefix) or not line[len(prefix) :]:
            return None
        admin = dot_git.parent / line[len(prefix) :]
        if not admin.is_dir() or not _is_regular(admin / "commondir"):
            return None
        named = _read_pointer(admin / "commondir")
        if not named:
            return None
        common = admin / named
    else:
        return None
    if not common.is_dir() or not os.path.lexists(common / "HEAD"):
        return None
    return Path(os.path.realpath(common))


def find_common_dir(start: str | os.PathLike | None = None) -> Path:
    """The git common dir of the repository at or above `start` (the working folder when None)."""
    folder = Path(os.path.abspath(start if start is not None else os.getcwd()))
    for candidate in (folder, *folder.parents):
        dot_git = candidate / ".git"
        if not os.path.lexists(dot_git):
            continue
        try:
            mode = os.stat(dot_git).st_mode
        except OSError:
            mode = 0
        common = _layout_common_dir(dot_git, mode)
        if common is None:
            raise GitLayoutError(f"{dot_git} is not a .git layout the reader knows")
        return common
    raise GitLayoutError(f"no .git at or above {folder}")


def repo_key(common_dir: str | os.PathLike) -> str:
    """The state-root key of a repository, from its git common dir."""
    text = os.path.normcase(os.path.realpath(common_dir))
    return hashlib.sha256(os.fsencode(text)).hexdigest()[:_KEY_LENGTH]


# ---------------------------------------------------------------------------
# The two homes
# ---------------------------------------------------------------------------


def account_home() -> Path:
    """The home folder of the OS account record (never HOME)."""
    return Path(pwd.getpwuid(os.getuid()).pw_dir)


def state_root_base() -> Path:
    """ULTRACODE_STATE_ROOT while it is set, else `.ultracode-goal` under the account home."""
    moved = os.environ.get(STATE_ROOT_VARIABLE)
    if moved:
        return Path(os.path.abspath(moved))
    return account_home() / _BASE_NAME


def state_root(common_dir: str | os.PathLike) -> Path:
    """`<base>/repos/<key>/` for the repository whose git common dir is `common_dir`."""
    return state_root_base() / _REPOS / repo_key(common_dir)


def common_dir_home(common_dir: str | os.PathLike) -> Path:
    """The common dir's own folder for UCG's copies."""
    return Path(common_dir) / _COPIES


def record_path(kind: str, common_dir: str | os.PathLike, **parts: object) -> Path:
    """The path of a record of `kind`, with the parts its path takes (others are ignored)."""
    try:
        home, template = RECORD_KINDS[kind]
    except KeyError:
        raise ValueError(f"no record kind {kind!r}") from None
    values = {}
    for name in _PART.findall(template):
        if name not in parts:
            raise ValueError(f"a {kind} path needs {name}")
        value = str(parts[name])
        if not _PART_VALUE.fullmatch(value):
            raise ValueError(f"{name} {value!r} is not a name a record path takes")
        values[name] = value
    relative = template.format(**values)
    if values and (home, relative) in _FIXED:
        raise ValueError(f"{relative} is another record's path")
    base = state_root(common_dir) if home == STATE_ROOT else common_dir_home(common_dir)
    return base / relative
