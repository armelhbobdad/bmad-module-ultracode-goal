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
first ``.git`` at or above its real path (symbolic links resolved, as git
walks up from the working folder it changes to), as git reads it. The gitdir is the ``.git``
folder, or the folder a ``.git`` file's ``gitdir:`` line names; the common dir
is the folder the gitdir's ``commondir`` file names (a ``.git`` folder's
included), and with no such file the gitdir itself; and the gitdir must hold
``HEAD`` and the common dir ``objects/`` and ``refs/``, the test git applies
before it takes a folder for a repository. So a main checkout, a linked
worktree, a submodule checkout, a linked worktree of a submodule, a clone made
with ``--separate-git-dir`` and a ``.git`` that links to a linked worktree's
folder each resolve to the folder ``git rev-parse --git-common-dir`` gives
there. Anything else is refused with ``GitLayoutError``, whose message names
the ``.git`` and what was found there, and the way out: run UCG from the
repository's main checkout or one of its linked worktrees. A linked worktree
whose ``commondir`` file was removed is refused so, as git refuses it.

A repository with no pin copy 1 gets ``<base>``: ``ULTRACODE_STATE_ROOT`` while
it is set, else ``.ultracode-goal`` under the home folder of the OS account
record, read from the account database and never from ``HOME``. A base that
cannot be placed is refused with ``StateRootError``: an ``ULTRACODE_STATE_ROOT``
that is not an absolute path (a relative one, or one starting with ``~``, would
be read against each process's working folder), and a user id the account
database holds no record for.

Once the segment launch has written pin copy 1, which records the state-root
path and the common dir it serves, the state root comes from it:

- while it names the current common dir, the state root is the path it
  records, whatever ``ULTRACODE_STATE_ROOT`` and the account home say;
- while it names another common dir (a moved or a copied repository folder),
  the state root is ``<base>/repos/<key>/`` for the current common dir,
  ``<base>`` being the folder its state-root path lies under;
- while it cannot be read (no JSON object, or no absolute state-root path or no
  common dir in it), no base can come from it, and the state root is the one a
  repository with no pin copy 1 gets.

So a test whose first launch ran under a moved base keeps that base.

The records kept as they were before the state root existed (the health-check
seen cache, the split records beside the story files) are not served here.

Stdlib only; POSIX only (``pwd``).
"""

from __future__ import annotations

import hashlib
import json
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
# The folders a common dir holds, by the test git applies.
_REPOSITORY_FOLDERS = ("objects", "refs")
_WAY_OUT = "Run UCG from the repository's main checkout or one of its linked worktrees."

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


class StateRootError(Exception):
    """A state root's base that cannot be placed: the message names why and the way out."""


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


def _refusal(dot_git: Path, found: str) -> GitLayoutError:
    """The refusal of a `.git` the reader does not know: what it found there, and the way out."""
    return GitLayoutError(f"{dot_git} is not a .git layout UCG knows: {found}. {_WAY_OUT}")


def _gitdir(dot_git: Path, mode: int) -> Path:
    """The gitdir a `.git` names: the folder itself, or the folder its `gitdir:` line names."""
    if stat.S_ISDIR(mode):
        return dot_git
    if not stat.S_ISREG(mode):
        raise _refusal(dot_git, "it is neither a file nor a folder")
    line = _read_pointer(dot_git)
    prefix = os.fsdecode(_GITDIR_PREFIX)
    if not line.startswith(prefix) or not line[len(prefix) :]:
        raise _refusal(dot_git, "it is a file with no 'gitdir:' line")
    return dot_git.parent / line[len(prefix) :]


def _layout_common_dir(dot_git: Path, mode: int) -> Path:
    """The common dir a known layout names; a layout the reader does not know is refused."""
    gitdir = _gitdir(dot_git, mode)
    if not gitdir.is_dir():
        raise _refusal(dot_git, f"its gitdir {gitdir} is no folder")
    if not os.path.lexists(gitdir / "HEAD"):
        raise _refusal(dot_git, f"its gitdir {gitdir} holds no HEAD")
    pointer = gitdir / "commondir"
    if not os.path.lexists(pointer):
        common = gitdir
    else:
        named = _read_pointer(pointer) if _is_regular(pointer) else ""
        if not named:
            raise _refusal(dot_git, f"the commondir file of its gitdir {gitdir} names no folder")
        common = gitdir / named
    missing = [f"{name}/" for name in _REPOSITORY_FOLDERS if not (common / name).is_dir()]
    if missing:
        raise _refusal(dot_git, f"its common dir {common} holds no {' and no '.join(missing)}")
    return Path(os.path.realpath(common))


def find_common_dir(start: str | os.PathLike | None = None) -> Path:
    """The git common dir of the repository at or above the real path of `start` (the working folder when None)."""
    folder = Path(os.path.realpath(start if start is not None else os.getcwd()))
    for candidate in (folder, *folder.parents):
        dot_git = candidate / ".git"
        if not os.path.lexists(dot_git):
            continue
        try:
            mode = os.stat(dot_git).st_mode
        except OSError:
            mode = 0
        return _layout_common_dir(dot_git, mode)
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
    uid = os.getuid()
    try:
        return Path(pwd.getpwuid(uid).pw_dir)
    except KeyError:
        raise StateRootError(
            f"the account database holds no record for user id {uid}, so UCG has no home folder to keep "
            "its state root under: run UCG as a user the account database holds"
        ) from None


def state_root_base() -> Path:
    """ULTRACODE_STATE_ROOT while it is set, else `.ultracode-goal` under the account home."""
    moved = os.environ.get(STATE_ROOT_VARIABLE)
    if moved:
        if not os.path.isabs(moved):
            raise StateRootError(
                f"{STATE_ROOT_VARIABLE} is {moved!r}, not an absolute path: a relative path or one starting "
                "with ~ is read against each process's working folder, so a main checkout and its linked "
                f"worktrees would get two state roots. Set {STATE_ROOT_VARIABLE} to an absolute path, or unset it"
            )
        return Path(os.path.normpath(moved))
    return account_home() / _BASE_NAME


def same_common_dir(first: str | os.PathLike, second: str | os.PathLike) -> bool:
    """Whether two paths name one git common dir, read as the key reads them."""
    return os.path.normcase(os.path.realpath(first)) == os.path.normcase(os.path.realpath(second))


def _pinned_location(common_dir: str | os.PathLike) -> tuple[Path, str] | None:
    """The state-root path and the common dir pin copy 1 records; None while it is absent or cannot be read."""
    path = common_dir_home(common_dir) / RECORD_KINDS["pin-copy-1"][1]
    try:
        with open(path, "rb") as handle:
            record = json.loads(handle.read())
    except (OSError, ValueError):
        return None
    if not isinstance(record, dict):
        return None
    root, served = record.get("state_root"), record.get("common_dir")
    if not isinstance(root, str) or not os.path.isabs(root) or not isinstance(served, str):
        return None
    return Path(root), served


def state_root(common_dir: str | os.PathLike) -> Path:
    """The state root of the repository whose git common dir is `common_dir`: the one pin copy 1 names
    while it names that common dir, else `<base>/repos/<key>/`."""
    pinned = _pinned_location(common_dir)
    if pinned is None:
        return state_root_base() / _REPOS / repo_key(common_dir)
    root, served = pinned
    if same_common_dir(served, common_dir):
        return root
    # A moved or a copied repository folder: the base pin copy 1's state-root path lies under.
    return root.parent.parent / _REPOS / repo_key(common_dir)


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
