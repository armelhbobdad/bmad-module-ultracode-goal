#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""The one entry point of every kernel git call: ``git_call(args, cwd, write)``.

A shared kernel module, not a command: scripts import it as
``from lib.git_call import git_call``. The guard imports nothing of UCG's, so it
holds the code between the two fence lines below, line for line, and a parity
test keeps the two equal.

- ``args`` is the argv as the call site writes it, its first word ``git``,
  then any ``-c <name>=<value>`` and ``-C <path>`` options, the subcommand and
  its arguments. The word ``git`` is replaced by an absolute path. On a
  pinned repository, the one of the process's working folder when its common
  dir holds pin copy 1, a call starts the ``git`` path the current segment's
  record holds in its latest entry that has one (a null value holds none),
  found through ``lib/ucg_records.py``, whatever PATH holds first, while it
  can start (an absolute path to an executable file). In a moved or a copied
  repository folder the two scripts that clear it (``read_the_old_root``) take
  it from the record below the state root pin copy 1 still names, and every
  other process finds none under the current one. On a repository with no
  pin copy 1, from a working folder in no repository, where no entry holds
  one, and where the one it holds is gone or cannot start, a call starts the
  ``git`` resolved once per
  process among the absolute folders of PATH: an empty or relative entry,
  which names the current folder or a folder below it, is skipped, and so is
  an absolute entry naming the current folder, so a ``git`` planted in the
  folder a process runs in never starts. When no folder holds one, the call
  raises ``FileNotFoundError``, an ``OSError``. The guard holds the PATH
  resolution alone: the choice of the recorded path stands below the fence,
  where it binds ``git_path``, the name the fenced ``git_call`` calls, again.
- The child environment is the process's own less every ``GIT_*`` variable,
  with ``GIT_TERMINAL_PROMPT=0``: a ``GIT_DIR``, a ``GIT_WORK_TREE``, a
  configuration file or a safe directory supplied through the environment
  reaches no kernel git call. ``HOME`` and ``XDG_CONFIG_HOME`` stay, so git
  reads the operator's configuration files as it finds them; none is copied.
- A read (``write`` false) also gets ``-c core.hooksPath=<null device>``,
  ``-c core.fsmonitor=false`` and ``-c core.commitGraph=false`` before its
  subcommand, so no repository hook and no file-system monitor runs, and
  ``GIT_OPTIONAL_LOCKS=0``, ``GIT_NO_REPLACE_OBJECTS=1`` and a
  ``GIT_GRAFT_FILE`` that names no file, so it writes no index on its own. It
  reads no commit-graph file, no replace ref and no grafts file, each of which
  can give a commit other parents than its own. A ``diff``, ``log`` or ``show`` gets
  ``--no-ext-diff --no-textconv``, and a ``log`` or ``show``
  ``--no-show-signature``, so no external diff, textconv or gpg program runs.
  In the body of ``with no_lazy_fetch():`` it fetches nothing a partial clone
  lacks either (git 2.45 or later).
- A write (``write`` true) keeps the repository's hooks and settings.

Returns the ``subprocess.CompletedProcess``, output captured; ``input``,
``timeout``, ``text``, ``encoding`` and ``errors`` are handed to
``subprocess.run``, and stdin is the null device when no input is given.

Stdlib only; POSIX only.
"""

from __future__ import annotations

import contextlib
import os
import subprocess

from lib import pin_common, record_io, ucg_records

# --- git_call copy begin: hooks/guard_pretooluse.py holds this block line for line ---
# The options a read puts before its subcommand: no repository hook (a hooks
# folder that holds none), no file-system monitor and no commit-graph file.
_GIT_CALL_READ_OPTIONS = ("-c", "core.hooksPath=" + os.devnull, "-c", "core.fsmonitor=false", "-c", "core.commitGraph=false")
# The variables a read adds: no optional lock, so no index write of its own,
# no replace ref and no grafts file, by a path no file can have: for a file
# that is there, an empty one too, git prints a hint on every call.
_GIT_CALL_READ_VARIABLES = {
    "GIT_OPTIONAL_LOCKS": "0",
    "GIT_NO_REPLACE_OBJECTS": "1",
    "GIT_GRAFT_FILE": os.devnull + "/none",
}
# The subcommands that print a patch, and those that check a signature.
_GIT_CALL_PATCH_COMMANDS = frozenset({"diff", "log", "show"})
_GIT_CALL_SIGNATURE_COMMANDS = frozenset({"log", "show"})
# The options before the subcommand that take the next word as their value.
_GIT_CALL_VALUE_OPTIONS = frozenset({"-c", "-C"})
# The resolved path, once there is one.
_git_call_resolved: list[str] = []


def git_path() -> str:
    """The absolute path of the git PATH gives, resolved once per process.

    A call starts it on a repository with no pin copy 1.

    Only an absolute folder of PATH counts, other than the current folder.
    Raises FileNotFoundError when none holds an executable git.
    """
    if not _git_call_resolved:
        here = os.path.realpath(os.getcwd())
        for folder in os.environ.get("PATH", "").split(os.pathsep):
            if not os.path.isabs(folder) or os.path.realpath(folder) == here:
                continue
            candidate = os.path.join(folder, "git")
            if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
                _git_call_resolved.append(candidate)
                break
        else:
            raise FileNotFoundError("no git in an absolute folder of PATH other than the current folder")
    return _git_call_resolved[0]


def git_call(
    args: list[str],
    cwd: str | os.PathLike | None,
    write: bool,
    *,
    input: bytes | str | None = None,
    timeout: float | None = None,
    text: bool | None = None,
    encoding: str | None = None,
    errors: str | None = None,
) -> subprocess.CompletedProcess:
    """Run git with `args` (its first word `git`) in `cwd`: a read unless `write`."""
    if not args or args[0] != "git":
        raise ValueError(f"git_call takes an argv whose first word is git, not {list(args)[:1]!r}")
    words = list(args[1:])
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    env["GIT_TERMINAL_PROMPT"] = "0"
    if not write:
        index = 0
        while index < len(words) and words[index].startswith("-"):
            index += 2 if words[index] in _GIT_CALL_VALUE_OPTIONS else 1
        command = words[index] if index < len(words) else ""
        flags = []
        if command in _GIT_CALL_PATCH_COMMANDS:
            flags += ["--no-ext-diff", "--no-textconv"]
        if command in _GIT_CALL_SIGNATURE_COMMANDS:
            flags.append("--no-show-signature")
        words = [*words[:index], *_GIT_CALL_READ_OPTIONS, *words[index : index + 1], *flags, *words[index + 1 :]]
        env.update(_GIT_CALL_READ_VARIABLES)
    feed = {"input": input} if input is not None else {"stdin": subprocess.DEVNULL}
    return subprocess.run(
        [git_path(), *words],
        cwd=cwd,
        env=env,
        capture_output=True,
        timeout=timeout,
        text=text,
        encoding=encoding,
        errors=errors,
        **feed,
    )
# --- git_call copy end ---


@contextlib.contextmanager
def no_lazy_fetch():
    """Have the reads of the body of a `with` ask of what the repository holds and of nothing else. In a partial clone git
    fetches a commit or a file that is missing the moment a command asks for it, by the program the repository's own
    `remote.<name>.uploadpack` names; with GIT_NO_LAZY_FETCH=1 it reports it as missing. git reads that variable from 2.45
    on: an older one fetches all the same."""
    _GIT_CALL_READ_VARIABLES["GIT_NO_LAZY_FETCH"] = "1"
    try:
        yield
    finally:
        del _GIT_CALL_READ_VARIABLES["GIT_NO_LAZY_FETCH"]


# The fenced PATH resolution, which `git_path` below falls back on.
_path_git_path = git_path


def can_start(path) -> bool:
    """Whether `path` names a program this process can start as recorded: an absolute path to an executable file.
    The rule every kernel git call, step 3 of a launch and the guard read a recorded tool path by."""
    return isinstance(path, str) and os.path.isabs(path) and os.path.isfile(path) and os.access(path, os.X_OK)


# Whether this process reads the recorded `git` path below the state root a moved or a copied folder left behind, where
# there is one: set by read_the_old_root.
_reads_the_old_root: list[bool] = []


def read_the_old_root() -> None:
    """Have every git call of this process take the recorded `git` path from below the state root pin copy 1 names while
    that names another place (ucg_records.old_root). Called by the two scripts that clear such a folder as they start
    (start_check.OLD_ROOT_SCRIPTS), and by no module."""
    _reads_the_old_root[:] = [True]


def _recorded_git() -> str | None:
    """The `git` path the current segment's record holds in its latest entry that has one, on the repository of the
    process's working folder when its common dir holds pin copy 1, when it can start: an absolute path to an
    executable file. None elsewhere, where none can be read, and where the one it holds cannot start (removed or
    moved since the launch recorded it), as the guard reads it too."""
    try:
        common_dir = ucg_records.find_common_dir()
        if not os.path.lexists(ucg_records.record_path("pin-copy-1", common_dir)):
            return None
        root = ucg_records.old_root(common_dir) if _reads_the_old_root else None
        # With no segment there is no record to read: its path names none, and reading it fails.
        segment = str(pin_common.current_segment(common_dir, root))
        record = ucg_records.path_below(root, "segment-record", common_dir, segment_id=segment, name=pin_common.SEGMENT_RECORD)
        entries = record_io.read_lines(record, schema=pin_common.SEGMENT_SCHEMA)
    except (ucg_records.GitLayoutError, ucg_records.StateRootError, OSError, ValueError):
        return None
    recorded = next((entry["git"] for entry in reversed(entries) if isinstance(entry.get("git"), str)), None)
    return recorded if can_start(recorded) else None


def git_path() -> str:  # noqa: F811  (binds the name the fenced git_call calls again)
    """The absolute path of the git a call starts: the one the pinned repository's record holds when it can start,
    else PATH's, so a launch whose recorded git is gone looks for one on PATH as its step 3 does."""
    recorded = _recorded_git()
    return recorded if recorded is not None else _path_git_path()
