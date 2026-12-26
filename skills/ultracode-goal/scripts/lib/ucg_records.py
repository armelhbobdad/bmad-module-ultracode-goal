#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""The one record resolver: the path of every record UCG keeps outside a story's tree.

A shared kernel module, not a command: scripts import it as
``from lib import ucg_records``. No script builds a record path itself, and
the resolver never creates a folder: it only says where a record lies.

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
database holds no record for. A folder inside the repository is taken, and is the
operator's own choice: UCG's records then lie in the work tree, where git and any
command on that tree reach them.

Once the segment launch has written pin copy 1, which records the state-root
path and the common dir it serves, the state root comes from it:

- while it names the current common dir, the state root is the path it
  records, whatever ``ULTRACODE_STATE_ROOT`` and the account home say;
- while it names another common dir (a moved or a copied repository folder),
  the state root is ``<base>/repos/<key>/`` for the current common dir,
  ``<base>`` being the folder its state-root path lies under;
- while it cannot be read (no regular file, no JSON object, or no absolute
  state-root path or no common dir in it), no base can come from it, and the
  state root is the one a repository with no pin copy 1 gets.

So a test whose first launch ran under a moved base keeps that base.

In a moved or a copied folder the records written before lie under another state
root, the one pin copy 1 still names. ``old_place(common_dir)`` gives it, with the
common dir it serves, and ``old_root`` the root alone; ``path_below`` gives a
record's path below it, and ``records_below`` counts what it holds, by kind. They
serve the readers that clear such a folder, and nothing else: every record goes
under ``state_root(common_dir)``, and ``record_path`` gives no path below the old
root.

The records kept as they were before the state root existed (the health-check
seen cache, the split records beside the story files) are not served here.

The records of a run name the ``claude`` process it belongs to, by its pid and
its start time, and this module reads both from the process table:

- ``walk_to_claude()`` goes up the parent chain of the process that calls it
  and stops at the nearest process named ``claude`` above it. It returns the
  processes it walked, whether it found one or not, so a refusal can print
  them. A parent that is gone, a loop, or an entry or a table that cannot be
  read ends the walk with no ancestor;
- ``process_entry(pid)`` is one live process, or None when the table was read
  and no live process has that pid. A process that ended and is not yet reaped
  (Linux's states Z and X) runs no more, so it is none. A table or an entry
  that cannot be read or understood raises ``ProcessTableError``;
- ``process_is_live(pid, start_time)`` is False only when one reading shows
  that no live process has both. Whatever cannot be decided reads live;
- ``process_liveness(pid, start_time)`` tells the two apart: True for a process
  the table shows, False for one it does not, and None where it cannot be decided.

On Linux the table is ``/proc``, each process one read of its ``stat`` entry.
The name is the kernel's, the base name of the path the process was started
by unless the process changed it, and the start time counts clock ticks
(hundredths of a second) since the boot. A process started after a reboot
would read as one recorded before it only with the same pid and the same tick
of its own boot. A pid namespace whose ``/proc`` is another's shows this
process by another pid, and is then no table to decide from.

On any other system, macOS among them, the table is one run of ``/bin/ps``, in
the C locale and in UTC, since ``lstart`` prints in its caller's language and
time zone and two callers would read two start times for one process. The name
is the base name of the path the process was started by, not the short
accounting name, which on macOS can be that of the file a link leads to. The
start time counts seconds since 1970, so a pid used again within the second
its first process started in would read as that process.

On both, a process whose program file lies in ``claude/versions/`` is named
``claude``: there an install keeps each version of Claude Code in a file named
for it, and one started by that path has the version for its name. Linux gives
the file by the link ``exe`` beside the ``stat`` entry, ``ps`` by the path it
prints.

On both, the start time is an integer, and its digits are a part a record's
path takes.

A kernel script learns the session it runs in from a handoff slot, the one
record UCG's guard writes for each call it lets through, in the kernel start
form, of a script that takes one: the session id, the tool call id and the
agent id of the hook input, under a key both sides build on their own:

- the ``claude`` process: the guard reads its pid from CLAUDE_PID, the script
  from the walk above;
- ``command_hash`` over the command's words from the script path onward: the
  guard's from the command as the shell splits it, the script's from
  ``sys.orig_argv``.

``take_handoff(common_dir)`` takes the fresh slot of the calling script and
removes it, once for each slot, looking below the state root a moved or a copied
folder left behind first where the script asks for that (``old``), and raises ``HandoffMissing`` where there is
none: its message names the key and, in the one wording every script prints, the
ways out, after the cause where it can tell one: a repository no launch pinned,
a walk that ended at process 1, as it does for a call typed in a terminal and
for one inside a sandbox, or a folder of slots this account cannot write. It
never reads CLAUDE_CODE_SESSION_ID, which can name another session than the one
whose call the guard read. ``fresh_handoff`` reads a slot written within the
bound ``lib/vocab.py`` holds, and one whose time cannot be read as none, and
``fresh_handoff_keys`` gives the key of each fresh slot there is, for a refusal
to print.

A run has one record, ``runs/<run id>.json``, which ``run_launch.py`` writes
through ``write_run_record``, the one function here that makes a folder: the
one that record lies in. ``read_run_record`` reads one run's, None where it is
missing, cannot be read or is malformed, and ``run_records`` every one that
reads. ``launched_record`` reads the one a launch entry of the run-history chain
stands for, and a record that differs from its entry is lost, as a missing one
is: the entry repeats the fields that say whose run it is, its Epic, its checkout
and its gate profile (``LAUNCH_FIELDS``).

A segment's record holds the folders of one checkout, the one its hooks were armed
in when they were recorded. ``workflow_values(entries, checkout)`` gives the run
values of such a record as a run launched in ``checkout`` reads them, each folder
of the project at its place there: here, in the guard and in the Stop hook, which
hold it line for line. ``checkout_top`` tells the top of an armed checkout, also of
one that is gone.

Which session belongs to which run, and whether the run rules apply to a
session, are two questions with one answer each, here and in the guard, which
holds both functions line for line. Both take a hook input, or a mapping with
its ``session_id``, and the session's ``claude`` process:

- ``run_of`` is the record of the run the session belongs to: the one that
  holds its session id, which a resumed session keeps, or its process, which
  ``/clear`` keeps. Any other session belongs to none;
- ``run_rules_apply`` says whether the run rules apply: to a run's session, its
  subagents and workflow agents among it, from the run's launch until the
  Epic-close log (``logs/epic-close.jsonl``) holds a record of its Epic written
  after that launch, whether or not the run ended; and to every session while a
  run whose record is lost has no run-end entry. What cannot be told reads as
  applying: the chain that does not read, and, while a run is open, a session
  that gives no session id or no process to tell it from the run's. Of an
  Epic-close record it reads ``epic``, the Epic id as the run record holds it,
  and ``written_at``.

Two more questions are a story start's alone, and the hooks hold no copy of
them. ``session_run`` is the run the session belongs to where the record of that
run is lost, which ``run_of`` passes over: it asks the launch entries first.
``record_fault`` says why the record a launch entry stands for is not the one
its launch wrote: what ``launched_record`` refuses, with each field that differs
or the words for what else is wrong.

A segment's tip record, ``tip/<segment id>.jsonl``, holds one story-start entry
for each story start ``preflight_check.py --assert-armed`` made. Such an entry
names the run, the story, the ``claude`` process that made the call and, where no
closing entry of the run carries it, the outcome of the story before it; a closing
entry, which the end of a run leaves, names the run and the outcome of its last
story. One a boundary declaration leaves (``lib/boundary.py``) names neither, so it
ends no run and gates no story.
The functions below read both kinds, and never ``.current-story``, a file the
session writes. A record of theirs that cannot be read raises, naming the file
and the way out:

- ``run_entries`` is every entry of one run, from the record of the segment it was
  launched in to the latest one, since a re-pin opens a segment inside a run;
- ``current_story`` is the story a session is on, the one the latest start of its
  run names; ``stories_started`` the starts of a run a story ran after, without
  those a record that did not read stopped; ``previous_story`` the one whose
  outcome a start has to record;
- ``gated_stories`` is the outcome of each story a segment gated, the latest one
  recorded, across every run and every Epic of the segment;
- ``starts_with_entries`` sets the starts a run made beside their entries;
- ``failed_rounds`` is what a start finds of its story's count of failed rounds,
  which ``preflight_check.py`` records in the story-start entry under
  ``failed_rounds``, with what the next start compares besides under
  ``failed_rounds_carried``. It reads the tip records from the start's segment
  back to the latest that holds a story-start entry of the story, the gate-start
  record (``tip/gate-worktrees.jsonl``) and the step log, and no other file and no
  clock. A record of those that does not read, a link to nothing or a pipe among
  them, raises ``UnreadRecord``, which names it, rather than reading as holding no
  entry, and a tip record further back refuses nothing; the bytes after the last
  whole entry of a tip record or of the gate-start record, an append cut off
  part-way, are left out with a note on stderr, as ``launch_steps.read_log`` reads
  those records. It passes over the entry of a start such a record stopped, which
  holds null under ``failed_rounds``, and that of a start that found the gate-start
  record shrunk, so the next start after the record is restored counts as if that
  start had not been made. Its own docstring gives the rules of the count, and
  ``passed_outcome`` adds to the outcome of a story that passed its gate the number
  of gate-start entries it saw;
- ``read_limit`` reads the limit on failed rounds, ``max_failed_rounds``, from an
  object of run values, and ``recorded_limit`` the one a segment's launch
  recorded; ``FAILED_ROUND_STOP`` names the key under which a story-start entry
  records its stop, and ``LIMIT_STOP``, ``UNREADABLE_STOP``,
  ``NO_GATE_CYCLE_STOP`` and ``SHRUNK_STOP`` the reasons a stop holds
  (``preflight_check.py`` says when each stops a start).

Whether another session's run of another Epic is live in a checkout is asked in one
place too, and no hook holds a copy of it. ``latest_process`` is the process a run is
judged by: the one its latest story start records, since a session resumed in a new
process goes on there, else the one of its launch. ``process_of_another`` is that
process where the run goes on in it beside the one that asks: the launch and the
boundary declaration (``lib/boundary.py``) both go by it. ``find_live_run`` finds the
live run by the run-history chain, the Epic-close log and one reading of the process
table for each run it comes to, and gives a line for each run that reading does not
decide, which stops nothing. ``live_run_words`` says why no launch is made beside it,
and the two ways on, for ``run_launch.py``, which refuses that launch, and for
``preflight_check.py``, whose blocker holds the same words: a folder of its own for the
second Epic, or this one once the first run has ended. Where a linked worktree is no
way on, ``separate_clone`` is the first of them. The words name no address of a remote.

``read_regular`` reads the bytes of a record for these and the other readers of the
library: of a regular file alone, looked at once it is open, so a pipe put in the
place of a record holds no script and no hook. ``text_nested_too_deep`` is the bound
past which a reader that says why it reads no JSON text calls it nested too deep, the
same on each Python and on every stack.

Stdlib only, and, inside the functions that need them, ``lib/vocab.py`` for that
bound and the step-log kinds that restart a story's count of failed rounds,
``lib/record_io.py`` for the writing of a run record and the one rule a log is
read by, ``lib/ids.py`` and ``lib/launch_steps.py`` for a segment id's form and the
reading of a tip record, the gate-start record and the step log,
``lib/pin_common.py`` for the segments in their order, a segment's record and the
sha256 of an entry's line, and, for the words of a live run alone,
``lib/launch_steps.py`` and ``lib/settings_layers.py`` for where the project and
UCG's hooks are, ``lib/git_call.py`` for the worktrees and the branches git lists and
``lib/start_check.py`` for the quoting of a path; POSIX only (``pwd``).
"""

from __future__ import annotations

import contextlib
import errno
import hashlib
import json
import os
import pwd
import re
import stat
import subprocess
import sys
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from types import MappingProxyType
from typing import NamedTuple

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


def _open_at_once(path: str, flags: int) -> int:
    return os.open(path, flags | os.O_NONBLOCK)


def read_regular(path: str | os.PathLike) -> bytes:
    """The bytes of the regular file at `path`, its type checked on the file once open: opened with O_NONBLOCK, a pipe
    there never holds the caller, and neither it nor a device is read. Raises the OSError of the open or of the read, a
    folder's among them, and one of its own where anything else stands there."""
    with open(path, "rb", opener=_open_at_once) as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise OSError(errno.EINVAL, "it is no regular file", str(path))
        return handle.read()


def same_common_dir(first: str | os.PathLike, second: str | os.PathLike) -> bool:
    """Whether two paths name one git common dir, read as the key reads them."""
    return os.path.normcase(os.path.realpath(first)) == os.path.normcase(os.path.realpath(second))


def can_be_a_path(name: str) -> bool:
    """Whether `name` can be the path of a file: it holds no NUL, and no character UTF-8 cannot write (a lone surrogate),
    which no record UCG writes holds."""
    return "\0" not in name and not any("\ud800" <= letter <= "\udfff" for letter in name)


def _pinned_location(common_dir: str | os.PathLike) -> tuple[Path, str] | None:
    """The state-root path and the common dir pin copy 1 records; None while it is absent or cannot be read, or where
    either can be no path."""
    path = common_dir_home(common_dir) / RECORD_KINDS["pin-copy-1"][1]
    try:
        record = json.loads(read_regular(path))
    except (OSError, ValueError, RecursionError):
        return None
    if not isinstance(record, dict):
        return None
    root, served = record.get("state_root"), record.get("common_dir")
    if not isinstance(root, str) or not os.path.isabs(root) or not isinstance(served, str):
        return None
    return (Path(root), served) if can_be_a_path(root) and can_be_a_path(served) else None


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


# ---------------------------------------------------------------------------
# The state root a moved or a copied folder left behind
# ---------------------------------------------------------------------------


class OldPlace(NamedTuple):
    """Where pin copy 1 says a repository was pinned, while that is another place than the one it is in now: the state
    root it records, and the git common dir it serves."""

    state_root: Path
    common_dir: str


def old_place(common_dir: str | os.PathLike) -> OldPlace | None:
    """The place pin copy 1 records while it names another common dir than `common_dir`, as in a moved or a copied
    repository folder, whose earlier records lie under that state root. It is there to read from: every record is
    written under state_root(common_dir), and no path record_path gives lies under the old one. None in any other state,
    pin copy 1 absent or not readable among them, since nothing names an old place then."""
    pinned = _pinned_location(common_dir)
    if pinned is None or same_common_dir(pinned[1], common_dir):
        return None
    return OldPlace(*pinned)


def old_root(common_dir: str | os.PathLike) -> Path | None:
    """The state root of old_place, None where there is none."""
    place = old_place(common_dir)
    return None if place is None else place.state_root


def path_below(root: Path | None, kind: str, common_dir: str | os.PathLike, **parts: object) -> Path:
    """The path of a record of `kind`, one a state root holds, below the state root `root`, to read it there; the path
    record_path gives where `root` is None."""
    path = record_path(kind, common_dir, **parts)
    return path if root is None else root / path.relative_to(state_root(common_dir))


def _named_files(folder: Path, components: list[str]) -> list[str]:
    """The files below `folder` whose path there reads as the parts `components` of a template, each by that path. A
    folder that is not there holds none, and one that cannot be read raises the OSError."""
    part = components[0]
    pattern = re.compile("".join(re.escape(piece) if index % 2 == 0 else f"(?:{_PART_VALUE.pattern})" for index, piece in enumerate(_PART.split(part))))
    try:
        names = os.listdir(folder) if _PART.search(part) else [part]
    except (FileNotFoundError, NotADirectoryError):
        return []
    found = []
    for name in sorted(filter(pattern.fullmatch, names)):
        if len(components) > 1:
            found += [f"{name}/{below}" for below in _named_files(folder / name, components[1:])]
            continue
        try:
            if stat.S_ISREG(os.stat(folder / name).st_mode):
                found.append(name)
        except (FileNotFoundError, NotADirectoryError):
            continue
    return found


def records_below(root: Path) -> dict[str, int]:
    """Each kind of RECORD_KINDS a state root holds that has a file below the state root `root`, with the number of its
    files: those whose path there is one its template gives. A lock, a file of a name no record takes and one of no kind
    are none. A folder there that cannot be read raises the OSError."""
    held = {}
    for kind, (home, template) in RECORD_KINDS.items():
        if home != STATE_ROOT:
            continue
        files = _named_files(root, template.split("/"))
        count = sum(1 for file in files if file == template or (home, file) not in _FIXED)
        if count:
            held[kind] = count
    return held


# ---------------------------------------------------------------------------
# The process a run belongs to
# ---------------------------------------------------------------------------

_CLAUDE = "claude"
_PROC = "/proc"
_PS = "/bin/ps"
# One `-o` per column: a BSD `ps` takes all that follows a column's `=` as its heading, commas included. The name
# comes last, since it can hold spaces, and `-ww` keeps it whole.
_PS_ARGUMENTS = ("-A", "-ww", "-o", "pid=", "-o", "ppid=", "-o", "stat=", "-o", "lstart=", "-o", "comm=")
_PS_VARIABLES = {"LC_ALL": "C", "TZ": "UTC0"}
_PS_TIMEOUT = 10  # seconds
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
# The states of a process that ended and whose entry is still there.
_ENDED = ("Z", "X")


class ProcessTableError(Exception):
    """A reading of the process table that decides nothing: the message says what could not be read."""


class Process(NamedTuple):
    """A live process, as the process table shows it."""

    pid: int
    parent: int
    name: str
    start_time: int


class ProcessWalk(NamedTuple):
    """The processes a walk went through, the one it started from first, and the `claude` process it ended at."""

    chain: tuple[Process, ...]
    ancestor: Process | None


def _process_name(name: str, program: str) -> str:
    """The name of the process `name` whose program file is `program`: `claude` where that file lies in
    `claude/versions/`, as an install keeps each version of Claude Code, since one started by that path is named by its
    version."""
    return "claude" if f"/{os.path.dirname(program)}".endswith("/claude/versions") else name


def _program_file(pid: int | str) -> str:
    """The program file `/proc` gives for the process `pid`; empty where it gives none, as for another account's."""
    try:
        return os.readlink(f"{_PROC}/{pid}/exe")
    except OSError:
        return ""


def _proc_entry(pid: int | str) -> Process | None:
    """The live process `/proc` shows under `pid`, from one read of its entry; None when it shows none."""
    path = f"{_PROC}/{pid}/stat"
    try:
        with open(path, "rb") as handle:
            data = handle.read()
    except (FileNotFoundError, ProcessLookupError):  # the second: reaped between the opening and the read
        return None
    except OSError as error:
        raise ProcessTableError(f"{path} cannot be read ({error})") from None
    # `<pid> (<name>) <state> <parent> ...`, and the name can hold spaces and parentheses.
    head, _, rest = data.rpartition(b")")
    number, _, name = head.partition(b"(")
    fields = os.fsdecode(rest).split()
    try:
        entry = Process(int(number), int(fields[1]), _process_name(os.fsdecode(name), _program_file(pid)), int(fields[19]))
    except (IndexError, ValueError):
        raise ProcessTableError(f"{path} reads {data[:200]!r}, which is no entry UCG knows") from None
    return None if fields[0] in _ENDED else entry


def _ps_entry(line: str) -> Process | None:
    """The live process a line of `ps` shows; None for one that ended."""
    fields = line.split(None, 8)
    if fields[2:3] and fields[2].startswith(_ENDED):
        return None
    try:
        pid, parent, _, _, month, day, clock, year, name = fields
        hour, minute, second = clock.split(":")
        numbers = [int(number) for number in (year, _MONTHS.index(month) + 1, day, hour, minute, second)]
        started = datetime(*numbers, tzinfo=timezone.utc)
        return Process(int(pid), int(parent), _process_name(os.path.basename(name), name), int(started.timestamp()))
    except ValueError:
        raise ProcessTableError(f"{_PS} printed {line!r}, which is no entry UCG knows") from None


def _process_reader() -> Callable[[int], Process | None]:
    """What gives the live process of a pid, or None, from the system's process table; refused when the table does
    not show the process that asks, since no pid missing from it could then be told from one that is gone."""
    if sys.platform == "linux":
        own = _proc_entry("self")
        if own is None or own.pid != os.getpid():
            raise ProcessTableError(f"{_PROC} does not show process {os.getpid()}, which reads it")
        return _proc_entry
    try:
        done = subprocess.run(
            [_PS, *_PS_ARGUMENTS], env=_PS_VARIABLES, stdin=subprocess.DEVNULL, capture_output=True, timeout=_PS_TIMEOUT
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ProcessTableError(f"{_PS} gave no process table ({error})") from None
    if done.returncode != 0:
        raise ProcessTableError(f"{_PS} gave no process table (exit {done.returncode})")
    lines = {line.split(None, 1)[0]: line for line in os.fsdecode(done.stdout).split("\n") if line.strip()}
    if str(os.getpid()) not in lines:
        raise ProcessTableError(f"{_PS} does not show process {os.getpid()}, which reads it")
    return lambda pid: _ps_entry(lines[str(pid)]) if str(pid) in lines else None


def process_entry(pid: int) -> Process | None:
    """The live process of `pid`, from one reading of the process table; None when no live process has that pid.

    Raises ProcessTableError when the reading decides nothing, or `pid` is no process id.
    """
    if type(pid) is not int or pid < 1:
        raise ProcessTableError(f"{pid!r} is no process id")
    return _process_reader()(pid)


def process_is_live(pid: int, start_time: int) -> bool:
    """Whether a process recorded by its pid and start time still runs: False only when one reading shows that no
    live process has both. What cannot be decided, a recorded value that is no number included, reads live."""
    try:
        entry = process_entry(pid)
    except ProcessTableError:
        return True
    if entry is None:
        return False
    return type(start_time) is not int or entry.start_time == start_time


def process_liveness(pid: int, start_time: int) -> bool | None:
    """Whether a process recorded by its pid and start time still runs, as process_is_live tells it, but for what cannot
    be decided, which is None: a table or an entry that does not read, a `pid` that is no process id, and a live process
    of that pid where `start_time` is no number to know it by."""
    try:
        entry = process_entry(pid)
    except ProcessTableError:
        return None
    if entry is None:
        return False
    return None if type(start_time) is not int else entry.start_time == start_time


def walk_to_claude() -> ProcessWalk:
    """The walk from the process that calls this up its parent chain, to the nearest `claude` process above it."""
    chain: list[Process] = []
    try:
        read = _process_reader()
        entry = read(os.getpid())
        while entry is not None and entry.pid not in {walked.pid for walked in chain}:
            chain.append(entry)
            if len(chain) > 1 and entry.name == _CLAUDE:
                return ProcessWalk(tuple(chain), entry)
            entry = read(entry.parent)
    except ProcessTableError:
        pass  # what was walked is returned below, with no ancestor
    return ProcessWalk(tuple(chain), None)


# ---------------------------------------------------------------------------
# The handoff slots
# ---------------------------------------------------------------------------


def command_hash(words: list[str]) -> str:
    """The hash of a kernel call: the sha256 of its words from the script path onward, as the shell splits them, in
    one JSON list whose characters past ASCII are escaped, so no word runs into the next."""
    return hashlib.sha256(json.dumps(words).encode("ascii")).hexdigest()


def fresh_handoff(path: Path, bound: int) -> dict | None:
    """The handoff slot at `path` while its time lies no more than `bound` seconds from now; None past that, and
    where no slot can be read there."""
    try:
        slot = json.loads(read_regular(path))
        age = datetime.now(timezone.utc) - datetime.fromisoformat(slot["written_at"])
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        return None
    return slot if abs(age.total_seconds()) <= bound else None


# What every kernel script that refuses without a slot prints after what it looked for: the ways out.
_NO_HANDOFF_WAYS_OUT = (
    "The way out: run the command again, and if it refuses again, start a new Claude Code session at the root of a "
    "checkout UCG armed and run it there. A call sent through the `PowerShell` tool has no slot outside a run, since "
    "the guard does not read that tool there: send it through the `Bash` tool."
)


class HandoffMissing(Exception):
    """No fresh handoff slot for the call that started this process: the message names the key looked for and the
    ways out. `walked` is the clause of it that names the processes walked, empty where it names none, for a script
    that prints them in a line of its own."""

    def __init__(self, message: str, walked: str = ""):
        super().__init__(message)
        self.walked = walked


# A process can give itself any name, so a message shows this much of one, and any character a program's name seldom
# holds as a question mark.
_NAME_SHOWN = 32
_NAME_HIDDEN = re.compile(r"[^A-Za-z0-9._+-]")


def shown_processes(chain: tuple[Process, ...]) -> str:
    """The processes `chain`, as walk_to_claude walked them, for a message that may go into a public report: the pid and
    the name of each, the name in letters, digits, `.`, `_`, `+` and `-`, cut at 32 characters; `none` where there is
    none."""
    return ", ".join(f"{entry.pid} {_NAME_HIDDEN.sub('?', entry.name)[:_NAME_SHOWN]}" for entry in chain) or "none"


def _no_slot_cause(common_dir: str | os.PathLike, walk: ProcessWalk, looked: list[Path]) -> str:
    """Why the guard wrote no slot in the folders `looked`, those the slot was looked for in, or none the process that
    walked `walk` can find, with the way out, where that can be told; empty where it cannot."""
    from lib import pin_common  # noqa: PLC0415

    if not pin_common.has_pin(common_dir):
        return (
            "No segment launch has pinned this repository, and UCG's guard writes no slot before one has: run "
            "preflight_check.py first, whose segment launch pins it. "
        )
    if walk.ancestor is None:
        if walk.chain and walk.chain[-1].pid == 1:
            return (
                "The walk ended at process 1: the call was typed in a terminal or a pipeline, or it ran in Claude Code's "
                "sandbox or another container. Make it as a `Bash` tool call of the session, outside the sandbox. "
            )
        return ""
    for slots in looked:
        folder = next(folder for folder in (slots, *slots.parents) if os.path.lexists(folder))
        if not os.access(folder, os.W_OK | os.X_OK):
            return (
                f"{folder} cannot be written by this account, so UCG's guard could not write the slot there: make it "
                "writable for this account again. "
            )
    return ""


class Handoff(NamedTuple):
    """What the guard read from the hook input of the call that started this process: the session, the tool call and
    the subagent that made it (None for a call the session made itself)."""

    session_id: str
    tool_use_id: str | None
    agent_id: str | None


def fresh_handoff_keys(common_dir: str | os.PathLike) -> list[str]:
    """The key of every fresh handoff slot of the repository whose git common dir is `common_dir`, sorted."""
    from lib.vocab import HANDOFF_FRESH_SECONDS  # noqa: PLC0415

    folder = record_path("handoff-slot", common_dir, pid=1, start_time=1, command_hash="any").parent
    return sorted(path.stem for path in folder.glob("*.json") if fresh_handoff(path, HANDOFF_FRESH_SECONDS) is not None)


def take_handoff(common_dir: str | os.PathLike, walk: ProcessWalk | None = None, *, old: bool = False) -> Handoff:
    """Take the handoff slot UCG's guard wrote for the call that started this process, on the pinned repository whose
    git common dir is `common_dir`, and remove it. `walk` is what walk_to_claude gave this process, for a script that
    uses it too; made here when None.

    With `old`, which the two scripts that clear a moved or a copied folder give (preflight_check.py and
    resolve_write.py), the slot is looked for below the state root pin copy 1 records where that names another place
    (old_place): the guard armed there still carries the old common dir, and writes its slots below that root. Where
    none is there it is looked for under the current one too, since a launch stopped before it wrote pin copy 1 left
    the hooks armed for the current common dir.

    The slot's key is the nearest `claude` process above this one and the hash of this process's own command line from
    the script path onward. Raises HandoffMissing, having written nothing, when no fresh slot of that key is there,
    or another script removes it first.
    """
    # Here and not above, so this file loads on its own, as it always has: only a script that takes a slot needs it.
    from lib.vocab import HANDOFF_FRESH_SECONDS  # noqa: PLC0415

    words = sys.orig_argv[-len(sys.argv) :]
    hashed = command_hash(words)
    walk = walk or walk_to_claude()
    claude, walked = walk.ancestor, ""
    slot: dict = {}
    # With no `claude` process the key is none a guard writes, and the path gives the folder alone.
    identity = {"pid": 1, "start_time": 1} if claude is None else {"pid": claude.pid, "start_time": claude.start_time}
    left = old_root(common_dir) if old else None
    roots = [None] if left is None else [left, None]
    paths = [path_below(root, "handoff-slot", common_dir, **identity, command_hash=hashed) for root in roots]
    if claude is not None:
        sought = f"it looked for {paths[0].stem} in {' and in '.join(str(path.parent) for path in paths)}"
        for path in paths:
            found = fresh_handoff(path, HANDOFF_FRESH_SECONDS)
            if found is not None:
                # The removal takes the slot: of two scripts that read it, one removes it.
                with contextlib.suppress(OSError):
                    os.unlink(path)
                    slot = found
                break
    else:
        walked = f" (the processes walked: {shown_processes(walk.chain)})"
        sought = (
            "a slot's key is the pid and the start time of the `claude` process above the script, then the command's "
            f"hash, here {hashed}, and no `claude` process runs above this one{walked}"
        )
    session_id = slot.get("session_id") or ""
    if not session_id:
        raise HandoffMissing(
            f"{os.path.basename(words[0])} found no fresh handoff slot for this call, so it cannot tell the session it "
            f"runs in and stops before it writes anything: {sought}. "
            f"{_no_slot_cause(common_dir, walk, [path.parent for path in paths])}UCG's "
            f"guard writes one slot for each kernel call it lets through, for one script to take within "
            f"{HANDOFF_FRESH_SECONDS} seconds. {_NO_HANDOFF_WAYS_OUT}",
            walked,
        )
    return Handoff(session_id, slot.get("tool_use_id"), slot.get("agent_id"))


# ---------------------------------------------------------------------------
# The run records
# ---------------------------------------------------------------------------

# The highest schema this release reads of a run record, of an entry of the run-history chain and of an Epic-close
# record.
_RUN_SCHEMA = 1
# The entries of the run-history chain that open a run and that end it.
RUN_LAUNCH_ENTRY = "run-launch"
RUN_END_ENTRY = "run-end"
# The reason of the run-end entry a launch writes of a run whose process is gone, or cannot be told live from gone, as
# lib/vocab.py names it; the end a run writes itself has none.
SESSION_GONE = "session-gone"
# The fields of a run record its launch entry repeats: a record that differs from its entry in one of them is lost. Whose
# run it is, and what its stories' outcomes are read by: its Epic, its checkout and its gate profile.
LAUNCH_FIELDS = ("run_id", "segment", "epic", "session_id", "pid", "start_time", "checkout", "mode", "gate_profile", "written_at")
# The kind of each value the rules below read of a run record, its run id and its time apart.
_RUN_RECORD_KINDS = {"schema": int, "epic": str, "session_id": str, "pid": int, "start_time": int}


def write_run_record(common_dir: str | os.PathLike, record: dict) -> None:
    """Write `record` as the record of the run its `run_id` names, in one atomic step."""
    from lib import record_io  # noqa: PLC0415

    path = record_path("run-record", common_dir, run_id=record["run_id"])
    path.parent.mkdir(parents=True, exist_ok=True)
    record_io.replace(path, record)


def log_entries(data: bytes, check: Callable, note: Callable) -> list[dict]:
    """Every entry of a log holding `data`, as lib/record_io.py's log_entries reads it. The guard holds that function
    itself under this name, so its copies of the functions below read a log by the same rule."""
    from lib import record_io  # noqa: PLC0415

    return record_io.log_entries(data, check, note)


def _written_at(record: dict) -> datetime | None:
    """The time `record` was written at; None where it holds none that reads, one that names no zone included."""
    try:
        moment = datetime.fromisoformat(record["written_at"])
    except (KeyError, TypeError, ValueError):
        return None
    return moment if moment.tzinfo is not None else None


def read_run_record(common_dir: str | os.PathLike, run_id: str) -> dict | None:
    """The record of the run `run_id`; None where it is missing, cannot be read or is malformed: no JSON object of a
    schema this release reads, another run's record, or one that lacks what says whose run it is."""
    try:
        record = json.loads(read_regular(record_path("run-record", common_dir, run_id=run_id)).decode("utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
    if not isinstance(record, dict) or record.get("run_id") != run_id or _written_at(record) is None:
        return None
    if any(type(record.get(name)) is not kind for name, kind in _RUN_RECORD_KINDS.items()):
        return None
    return record if 1 <= record["schema"] <= _RUN_SCHEMA and record["session_id"] else None


def run_records(common_dir: str | os.PathLike) -> list[dict]:
    """Every run record that can be read, in the order of their run ids. Raises OSError where their folder cannot be
    listed."""
    records = [read_run_record(common_dir, run_id) for run_id in _run_ids(common_dir)]
    return [record for record in records if record is not None]


def launched_record(common_dir: str | os.PathLike, entry: dict) -> dict | None:
    """The record of the run the launch entry `entry` opened; None where it is lost: it does not read
    (read_run_record), or it differs from the entry in a field the entry repeats, its Epic, its checkout and its gate
    profile among them. One that both hold alike, or both lack, does not differ."""
    record = read_run_record(common_dir, entry.get("run_id"))
    if record is None or any(record.get(name) != entry.get(name) for name in LAUNCH_FIELDS):
        return None
    return record


# ---------------------------------------------------------------------------
# The folders of a run
# ---------------------------------------------------------------------------

# The key an entry of a segment record holds run values under, and those of them that name a folder of the project.
WORKFLOW_VALUES = "workflow_values"
FOLDER_VALUES = ("implementation_artifacts", "test_artifacts", "trace_output_dir")
# The keys an entry that arms UCG's hooks names the project root it armed them in under, by its real path, and the place
# of that project below the top of its checkout, `.` at the top.
ARMED_CHECKOUT_KEY = "armed_checkout"
ARMED_PLACE_KEY = "armed_place"
# What a run value names the project root of the run by.
_PROJECT_ROOT_TOKEN = "{project-root}"


def _real_path(path: object) -> Path | None:
    """The real path of `path`, there or not; None where it is no absolute path as text, or one no path can hold."""
    try:
        return Path(os.path.realpath(path)) if isinstance(path, str) and os.path.isabs(path) else None
    except ValueError:
        return None


def checkout_top(armed: str, place: object) -> Path:
    """The top of the checkout that holds the project root `armed`, one an entry of a segment record armed, whose `place`
    below that top the entry holds: `armed` without it, which is told of a checkout that is gone too. A place counts where
    it is a relative path with no `..` whose parts are the last ones of `armed`. Without one, the top is the first folder at
    or above `armed` that holds a `.git`, while `armed` is a folder; else `armed` itself."""
    folder = Path(armed)
    below = Path(place).parts if isinstance(place, str) and place and not os.path.isabs(place) else None
    if below is not None and ".." not in below and folder.parts[len(folder.parts) - len(below) :] == below:
        return Path(*folder.parts[: len(folder.parts) - len(below)])
    above = (folder, *folder.parents) if os.path.isdir(folder) else ()
    return next((candidate for candidate in above if os.path.lexists(candidate / ".git")), folder)


def _parts_below(folder: str, top: Path | None) -> tuple[str, ...] | None:
    """The parts of the absolute path `folder` below the folder whose real path is `top`, as they are written, a link among
    them included; None where none of the folders the path goes through is that one, or `top` is None."""
    parts = Path(folder).parts
    # What stands before a `..` is no folder above the one the path names.
    first = max((index for index, part in enumerate(parts) if part == ".."), default=0) + 1
    return next((parts[end:] for end in range(first, len(parts) + 1) if _real_path(str(Path(*parts[:end]))) == top), None)


def _in_checkout(folder: object, top: Path | None, checkout: Path | None) -> object:
    """The recorded folder `folder` of a project whose checkout has its top at `top`, None for no checkout, at its place in the
    checkout `checkout`, or as it is where workflow_values says that it stays."""
    if checkout is None or top == checkout or _real_path(folder) is None or _PROJECT_ROOT_TOKEN in folder:
        return folder
    below = _parts_below(folder, top)
    if below is None or (top in checkout.parents and _parts_below(folder, checkout) is not None):
        return folder
    return str(checkout.joinpath(*below))


def workflow_values(entries: list[dict], checkout: object) -> dict:
    """The run values the entries `entries` of a segment record hold, as a run launched in `checkout` reads them: for each
    key of a `workflow_values` object, the value the latest entry whose object holds it gives, each folder of FOLDER_VALUES
    at its place in `checkout`.

    Each of those is told on its own, from the checkout that was armed when it was recorded: the one the latest entry at or
    before the value's own arms, that entry included. Its path below the top of that checkout (checkout_top) is kept as it
    is written, and a folder given through a link that leads to the checkout lies in it too. The folders are told by their
    paths alone, there or not.

    Two limits follow from that. A folder recorded in a third checkout that lies inside the armed one is moved by its
    path, as any other folder there. And a folder given through a link that lies outside the armed checkout and leads to a
    folder below its top stays as recorded, since no folder its path goes through is that top.

    A folder stays as recorded where `checkout` is no absolute path, as where a session belongs to no run; where no entry
    armed a checkout yet, or armed `checkout` itself; where it lies outside the armed checkout; where it is no absolute
    path or names `{project-root}`, which its reader resolves against the run's own project root; and where it lies in
    `checkout` already, a checkout inside the armed one."""
    here, top, values = _real_path(checkout), None, {}
    for entry in entries:
        if isinstance(entry.get(ARMED_CHECKOUT_KEY), str):
            top = _real_path(str(checkout_top(entry[ARMED_CHECKOUT_KEY], entry.get(ARMED_PLACE_KEY))))
        held = entry.get(WORKFLOW_VALUES)
        if isinstance(held, dict):
            values.update({key: _in_checkout(value, top, here) if key in FOLDER_VALUES else value for key, value in held.items()})
    return values


# ---------------------------------------------------------------------------
# Which session belongs to which run, and the run rules
# ---------------------------------------------------------------------------


def _run_log(kind: str, common_dir: str | os.PathLike) -> list[dict] | None:
    """Every entry of the log of `kind`, the run-history chain or the Epic-close log; none where it is missing, and
    None where it cannot be read or a newer release wrote one of its entries."""
    try:
        entries = log_entries(read_regular(record_path(kind, common_dir)), lambda entry: None, lambda text: None)
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        return None
    return entries if all(entry["schema"] <= _RUN_SCHEMA for entry in entries) else None


def _names_session(run: dict, hook_input: dict, process: Process | None) -> bool:
    """Whether `run`, a run record or a launch entry, holds the session id of `hook_input`, or the process `process` by
    its pid and its start time."""
    if run.get("session_id") == hook_input.get("session_id"):
        return True
    return process is not None and (run.get("pid"), run.get("start_time")) == (process.pid, process.start_time)


def _run_ids(common_dir: str | os.PathLike) -> list[str]:
    """The run id each run record is kept under, in order; none where their folder is missing. Raises OSError where the
    folder cannot be listed, which `glob` hides on some of the Pythons UCG runs on."""
    try:
        names = os.listdir(record_path("run-record", common_dir, run_id="any").parent)
    except FileNotFoundError:
        return []
    return sorted(Path(name).stem for name in names if name.endswith(".json"))


def _launches(chain: list[dict]) -> list[dict]:
    """The launch entries of the run-history chain `chain`, the latest last."""
    return [entry for entry in chain if entry.get("entry") == RUN_LAUNCH_ENTRY]


def _runs_of(common_dir: str | os.PathLike, launches: list[dict], hook_input: dict, process: Process | None) -> list[dict]:
    """The record of each run that names the session, the latest launch last. Of the runs the launch entries `launches`
    opened, only the records whose entry names the session are read, since a record that differs from its entry is
    lost. A record with no launch entry, as where the chain was lost, is read too, and comes before them, by its time.
    Raises OSError where the records cannot be listed (_run_ids)."""
    launched = [entry.get("run_id") for entry in launches]
    unlisted = [read_run_record(common_dir, run_id) for run_id in _run_ids(common_dir) if run_id not in launched]
    records = sorted((record for record in unlisted if record is not None), key=_written_at)
    records += [launched_record(common_dir, entry) for entry in launches if _names_session(entry, hook_input, process)]
    return [record for record in records if record is not None and _names_session(record, hook_input, process)]


def _epic_closed(common_dir: str | os.PathLike, run: dict) -> bool:
    """Whether the Epic-close log holds a record of the Epic of `run` written after its launch. One written in the
    launch's own second is not known to come after it, and a log that cannot be read closes nothing."""
    launched = _written_at(run)
    closes = [close for close in _run_log("epic-close", common_dir) or [] if close.get("epic") == run["epic"]]
    return any(closed is not None and closed > launched for closed in map(_written_at, closes))


def run_of(common_dir: str | os.PathLike, hook_input: dict, process: Process | None) -> dict | None:
    """The record of the run the session of `hook_input` belongs to, on the repository whose git common dir is
    `common_dir`; None where it belongs to none.

    `hook_input` is a hook's input, or any mapping that holds the session's `session_id`, as a kernel script has it
    from its handoff slot. `process` is the session's `claude` process, the one CLAUDE_PID names for a hook and the one
    walk_to_claude ends at for a script; None where it cannot be told, and then the session id alone decides.

    A session belongs to a run when its session id is the one the run's record holds, or its process is the one the
    record holds. Of several such runs it is the latest launched, among those that hold its session id where one does.
    Where the record of that one is lost (launched_record) it is None, never an older run of the session, and where the
    records cannot be listed each of them counts as lost. Whether the run ended or its Epic was closed is not asked here.
    """
    launches = _launches(_run_log("run-history", common_dir) or [])
    try:
        runs = _runs_of(common_dir, launches, hook_input, process)
    except OSError:
        return None
    for told in (None, process):
        launched = [entry for entry in launches if _names_session(entry, hook_input, told)]
        if launched:
            return launched_record(common_dir, launched[-1])
        unlisted = [run for run in runs if _names_session(run, hook_input, told)]
        if unlisted:
            return unlisted[-1]
    return None


def epic_checkout(common_dir: str | os.PathLike, epic: str) -> str | None:
    """The checkout the latest run of the Epic `epic` was launched in, as its run record names it, there or not. None where
    no run of that Epic is on record: the run-history chain does not read or holds no launch of it, or the record of the
    latest is lost (launched_record) or names no checkout."""
    launches = [entry for entry in _launches(_run_log("run-history", common_dir) or []) if entry.get("epic") == epic]
    run = launched_record(common_dir, launches[-1]) if launches else None
    checkout = None if run is None else run.get("checkout")
    return checkout if _real_path(checkout) is not None else None


def run_ended(chain: list[dict], run: dict, hook_input: dict) -> bool:
    """Whether the run-history chain `chain` says that `run`, the record run_of gives for the session of `hook_input`, has
    ended for that session. A launch ends a run whose process is gone, or cannot be told live from gone, and the session
    the record names by its id may be going on, resumed in another process where its own is gone: that end (SESSION_GONE)
    is none for it."""
    ends = [entry.get("reason") for entry in chain if entry.get("entry") == RUN_END_ENTRY and entry.get("run_id") == run["run_id"]]
    resumed = run["session_id"] == hook_input.get("session_id")
    return any(not resumed or reason != SESSION_GONE for reason in ends)


def run_rules_apply(common_dir: str | os.PathLike, hook_input: dict, process: Process | None) -> bool:
    """Whether the run rules apply to the session of `hook_input`, whose `claude` process is `process`, on the
    repository whose git common dir is `common_dir`, each given as run_of takes it.

    They apply while a run the session belongs to has no Epic-close record of its Epic after its launch: the end of the
    run alone lifts nothing. They apply to every session while the run-history chain cannot be read, or holds a launch
    with no run-end entry whose run record is lost, and while the run records cannot be listed. And where the session
    gives no session id or no process, so that it may be the one a record names, they apply to it as to that one while
    the run has no run-end entry. Every other session keeps the behaviour it has outside a run.
    """
    chain = _run_log("run-history", common_dir)
    if chain is None:
        return True
    ended = [entry.get("run_id") for entry in chain if entry.get("entry") == RUN_END_ENTRY]
    launches = _launches(chain)
    still_open = [launched_record(common_dir, entry) for entry in launches if entry.get("run_id") not in ended]
    if None in still_open:
        return True
    try:
        runs = _runs_of(common_dir, launches, hook_input, process)
    except OSError:
        return True
    session_id = hook_input.get("session_id")
    if process is None or not isinstance(session_id, str) or not session_id:
        runs += still_open
    return any(not _epic_closed(common_dir, run) for run in runs)


# ---------------------------------------------------------------------------
# Whether the record of a session's run is the one its launch wrote
# ---------------------------------------------------------------------------

# What a value read_run_record takes under each key is called, by its kind.
_KIND_WORDS = MappingProxyType({int: "whole number", str: "text"})


class RecordFault(NamedTuple):
    """Why the record of a run is not the one its launch wrote. `path` is where it is kept, None where the launch entry
    names no run a record is kept for. `differences` holds each `field` of LAUNCH_FIELDS the two differ in, with the value
    `launched` and the value `recorded`, each as JSON text in ASCII, None where the one or the other holds no such field.
    `unread` is the words for what keeps the record from being read whatever those fields hold, None where nothing does."""

    path: Path | None
    differences: list[dict]
    unread: str | None


def session_run(common_dir: str | os.PathLike, chain: list[dict], hook_input: dict, process: Process | None) -> tuple[str | None, dict | None]:
    """The id of the run the session of `hook_input` belongs to, and the launch entry of that run in the run-history chain
    `chain`; None for both where it belongs to none, and None for the entry of a run the chain does not hold. The hook
    input and the process are given as run_of takes them.

    It is the run run_of gives where every record is the one its launch wrote. run_of gives none where the record of the
    session's latest run is lost: here the launch entries say whose run it is, which hold the session id and the process
    too, and a record is read only where none of them names the session. The latest entry that holds the
    session id is asked for first, then the latest that holds the process, the order run_of has. Raises OSError where the
    records then have to be listed and cannot be (_run_ids)."""
    for told in (None, process):
        named = [entry for entry in _launches(chain) if _names_session(entry, hook_input, told)]
        if named:
            return named[-1].get("run_id"), named[-1]
        _run_ids(common_dir)  # run_of takes records that cannot be listed as lost ones
        run = run_of(common_dir, hook_input, told)
        if run is not None:
            return run["run_id"], None
    return None, None


def record_fault(common_dir: str | os.PathLike, entry: dict) -> RecordFault | None:
    """Why the record of the run the launch entry `entry` opened is not the one its launch wrote; None where it is.

    launched_record alone says whether it is. What stands at the record's path is looked at before anything is opened: a
    pipe there would hold the reader for ever."""
    run_id = entry.get("run_id")
    try:
        path = record_path("run-record", common_dir, run_id=run_id) if isinstance(run_id, str) else None
    except ValueError:
        path = None
    if path is None:
        return RecordFault(None, [], "its launch entry names no run a record is kept for")
    try:
        if not stat.S_ISREG(os.stat(path).st_mode):
            return RecordFault(path, [], "it is no regular file")
        if launched_record(common_dir, entry) is not None:
            return None
        differences, unread = _differences(path.read_bytes(), entry)
    except FileNotFoundError:
        return RecordFault(path, [], "it is gone")
    except OSError as error:
        return RecordFault(path, [], f"it cannot be read ({error.strerror or type(error).__name__})")
    if not differences and unread is None:
        unread = "it is none UCG takes for the record of that run"
    return RecordFault(path, differences, unread)


# The deepest a JSON text nests its lists and objects where a reader says why it does not read one: a text past it is
# NESTED_TOO_DEEP. A bound of UCG's own, since the depth at which json.loads raises RecursionError is the interpreter's, and
# from Python 3.14 on the stack's too: some 990 levels on 3.11, 10,000 on 3.12 and 3.13, and on 3.14 and 3.15 65,000 on a
# stack of 8 MiB, and more on a larger one.
_JSON_LEVELS = 500
NESTED_TOO_DEEP = "its JSON is nested too deep to read"
# What tells the depth of a JSON text: a bracket, and a string, one that is cut short too, whose brackets are none.
_STRING_OR_BRACKET = re.compile(r'"[^"\\]*(?:\\.[^"\\]*)*"?|[][{}]', re.DOTALL)


def text_nested_too_deep(text: str) -> bool:
    """Whether the JSON text `text` opens lists and objects more than _JSON_LEVELS deep. Told by its brackets before any
    reader parses it, so the answer is the same on each Python and on every stack."""
    if text.count("[") + text.count("{") <= _JSON_LEVELS:
        return False
    depth = 0
    for found in _STRING_OR_BRACKET.finditer(text):
        if found[0] in ("[", "{"):
            depth += 1
            if depth > _JSON_LEVELS:
                return True
        elif found[0] in ("]", "}"):
            depth -= 1
    return False


def _differences(data: bytes, entry: dict) -> tuple[list[dict], str | None]:
    """What a run record holding `data` differs from the launch entry `entry` in, and the words for what else keeps it from
    being read, as a RecordFault holds the two."""
    try:
        text = data.decode("utf-8")
        if text_nested_too_deep(text):
            return [], NESTED_TOO_DEEP
        record = json.loads(text)
        if not isinstance(record, dict):
            return [], "it holds no JSON object"
        differences = [
            {"field": name, "launched": _json_text(entry, name), "recorded": _json_text(record, name)}
            for name in LAUNCH_FIELDS
            if record.get(name) != entry.get(name)
        ]
        return differences, _malformed(record, [difference["field"] for difference in differences])
    except UnicodeDecodeError:
        return [], "it is no UTF-8 text"
    except ValueError:
        return [], "it holds no JSON UCG reads"


def _json_text(held: dict, name: str) -> str | None:
    return json.dumps(held[name]) if name in held else None


def _malformed(record: dict, differ: list[str]) -> str | None:
    """The words for the first thing read_run_record refuses the run record `record` for, its fields `differ`, which are
    told already, left out; None where there is none."""
    schema = record.get("schema")
    if type(schema) is int and not 1 <= schema <= _RUN_SCHEMA:
        return f"its schema, {json.dumps(schema)}, is none this release reads"
    for name, kind in _RUN_RECORD_KINDS.items():
        if name not in record and name not in differ:
            return f"it is malformed: it holds no {name}"
        if name not in differ and type(record[name]) is not kind:
            return f"it is malformed: its {name}, {json.dumps(record[name])}, is no {_KIND_WORDS[kind]}"
    if "session_id" not in differ and not record["session_id"]:
        return "it is malformed: its session_id is empty"
    if "written_at" not in differ and _written_at(record) is None:
        return f"it is malformed: its written_at, {json.dumps(record.get('written_at'))}, is no time with a zone"
    return None


# ---------------------------------------------------------------------------
# The story starts
# ---------------------------------------------------------------------------

# The highest schema this release reads of an entry of a tip record.
TIP_SCHEMA = 1
# The entries of a tip record that a segment's launch, the Epic branch's creation, the commit made before a run's first
# story, a story's start and the end of a run leave.
SEGMENT_OPEN_ENTRY = "segment-open"
BRANCH_CREATION_ENTRY = "branch-creation"
REMEDIATION_ENTRY = "remediation"
STORY_START_ENTRY = "story-start"
CLOSING_ENTRY = "closing"
# The key under which a story-start or a closing entry holds a story's outcome: its `story` and its `outcome`.
STORY_OUTCOME = "story_outcome"
# The key under which a story-start entry holds the program-valued git configuration keys the start found, by name and null
# where it could not read them.
PROGRAM_KEYS = "program_valued_git_keys"
# The outcomes a gate's verdict gives a story, and the one of a story whose outcome cannot be recomputed.
GATED_OUTCOMES = ("advance", "defer", "reloop")
UNREADABLE = "unreadable"
# The outcomes of a gate that let a story through, with or without noted concerns.
PASSED_OUTCOMES = ("advance", "defer")
# The key under which a story-start entry holds what the start found of its story's count of failed rounds, the names
# it holds there, in order, and the loops that send a story back for a fix round, which `--fix-round` names.
FAILED_ROUNDS = "failed_rounds"
ROUND_FIELDS = ("fix_round", "count", "counted", "repeat", "gate_starts", "resets")
# What a start that counted nothing and found 0 of each holds there: a story's start before its first, and one an earlier
# release wrote, which holds no such key.
_NOTHING_COUNTED = MappingProxyType(dict(zip(ROUND_FIELDS, (None, 0, False, False, 0, 0))))
# The key of a story-start entry that holds, beside FAILED_ROUNDS, what a start carries on from the story's starts before
# it, so that the latest entry alone holds every value the next start compares (failed_rounds): the number of gate-start
# entries of the story its latest counted start found and the commit the Epic branch pointed at then, the start's own
# where it counted, each null where none counted; the most gate-start entries of it a start found, the start's own
# number among them; and the number of its step-log entries that restart the count. And what a start carries that counted
# nothing and found none of them.
FAILED_ROUNDS_CARRIED = "failed_rounds_carried"
CARRIED_FIELDS = ("counted_gate_starts", "counted_tip", "most_gate_starts", "step_resets")
_NOTHING_CARRIED = MappingProxyType(dict(zip(CARRIED_FIELDS, (None, None, 0, 0))))
# The key under which the outcome of a story that passed its gate holds the number of the story's gate-start entries on
# record when the outcome was: a gate cycle opened later stands after it.
OUTCOME_GATE_STARTS = "gate_starts"
GATE_LOOP, REVIEW_LOOP = "gate", "review"
FIX_ROUND_LOOPS = (GATE_LOOP, REVIEW_LOOP)
# The route preflight_check.py gives a start whose story's escalation sidecar is open.
DECISION_PENDING = "decision-pending"
# The entry gate_worktree.py appends to the gate-start record for each gate cycle it opens, and the highest schema this
# release reads of that record.
GATE_START_ENTRY = "gate-start"
GATE_WORKTREES_SCHEMA = 1
# The key under which a step-log entry of the grant's kind names a story-start entry, by the sha256 of its line.
GRANT_STOP_KEY = "stop_sha256"
# The key under which a story-start entry records the stop of its start, null for a start that stops nothing, and the
# reasons a stop holds there: the limit on failed rounds reached, and the three that stop a start fail-closed, a record
# the count reads that does not read, a gate round with no gate cycle behind it, and a gate-start record that holds
# fewer gate-start entries of the story than an earlier start of it found there, or is gone.
FAILED_ROUND_STOP = "failed_round_stop"
LIMIT_STOP = "limit"
UNREADABLE_STOP = "unreadable-record"
NO_GATE_CYCLE_STOP = "no-gate-cycle"
SHRUNK_STOP = "shrunk-record"
# The [workflow] key of the limit on failed rounds, and the limit where no value of it can be taken.
LIMIT_KEY = "max_failed_rounds"
DEFAULT_LIMIT = 3
# What stands for a key a value does not hold.
_NO_VALUE = object()


class StartsWithEntries(NamedTuple):
    """The starts a run made, beside their entries: the entry of each start, None for one that left none, and the share
    of the starts that have one, None where there was no start."""

    entries: list[dict | None]
    ratio: float | None


class Grant(NamedTuple):
    """A step-log entry of the grant's kind a start found: the entry, whether a story-start entry of its story has the
    sha256 it names, and the loop that entry recorded, None where it recorded none or none has."""

    entry: dict
    named: bool
    loop: str | None


class FailedRounds(NamedTuple):
    """What a start finds of its story's count of failed rounds (failed_rounds): the six values its entry records, by
    the names ROUND_FIELDS gives; the four it carries on, by those of CARRIED_FIELDS, where `most_gate_starts` is the most
    an earlier start of the story found; and three it does not record: whether it names the gate loop with no gate cycle
    behind it, the grants it found that the previous start did not, and whether the gate-start record now holds fewer
    gate-start entries of the story than that most."""

    fix_round: str | None
    count: int
    counted: bool
    repeat: bool
    gate_starts: int
    resets: int
    counted_gate_starts: int | None
    counted_tip: str | None
    most_gate_starts: int
    step_resets: int
    no_gate_cycle: bool
    grants: tuple[Grant, ...]
    shrank: bool

    def recorded(self) -> dict:
        """What the start's story-start entry holds under FAILED_ROUNDS."""
        return {name: getattr(self, name) for name in ROUND_FIELDS}

    def carried(self) -> dict:
        """What the start's story-start entry holds under FAILED_ROUNDS_CARRIED."""
        return {**{name: getattr(self, name) for name in CARRIED_FIELDS}, "most_gate_starts": max(self.most_gate_starts, self.gate_starts)}


class Limit(NamedTuple):
    """The limit on failed rounds read from a value (read_limit): the limit, and what stood under LIMIT_KEY where no
    value could be taken there, `no max_failed_rounds` or `max_failed_rounds = ` and the value as JSON; None where one
    was taken."""

    value: int
    found: str | None


# The way out of a record the system refuses to read to the account that runs UCG.
READABLE_WAY_OUT = "make the file readable by this account"
# And of one that the caller writes too.
WRITABLE_WAY_OUT = "make it readable and writable for this account again"


class UnreadRecord(ValueError):
    """A record a story start reads that does not read (failed_rounds, tip_entries with `checked`): `path`, the record;
    its words, those of `refusal`, what refused it, which name the file, the fault and a way out; and those words apart:
    `fault`, and `way_out`, the way out of a fault in one line of the record, which is that line put right, or of a read
    the system refused (READABLE_WAY_OUT, WRITABLE_WAY_OUT). `way_out` is None, and `fault` holds every word, where neither is at fault."""

    def __init__(self, path: Path, refusal: Exception | str):
        from lib import launch_steps  # noqa: PLC0415

        super().__init__(str(refusal))
        self.path, self.fault, self.way_out = path, str(refusal), None
        ways_out = (launch_steps.LOG_WAY_OUT, launch_steps.PIECE_WAY_OUT, launch_steps.STEP_LOG_WAY_OUT, READABLE_WAY_OUT, WRITABLE_WAY_OUT)
        for way_out in ways_out:
            if self.fault.endswith(f"; {way_out}"):
                self.fault, self.way_out = self.fault.removesuffix(f"; {way_out}"), way_out
                break


def read_limit(values) -> Limit:
    """The limit on failed rounds the object `values` gives under LIMIT_KEY: a whole number from 1 up, an int and never
    a bool, as given; DEFAULT_LIMIT for any other value (0, a negative number, true or false, a float such as 5.0, a
    string, null, a list or an object), and where `values` holds no such key or is no object."""
    held = values.get(LIMIT_KEY, _NO_VALUE) if isinstance(values, dict) else _NO_VALUE
    if type(held) is int and held >= 1:
        return Limit(held, None)
    if held is _NO_VALUE:
        return Limit(DEFAULT_LIMIT, f"no {LIMIT_KEY}")
    return Limit(DEFAULT_LIMIT, f"{LIMIT_KEY} = {json.dumps(held)}")


def recorded_limit(common_dir: str | os.PathLike, segment: str) -> Limit:
    """The limit on failed rounds of the segment `segment`: what the latest `launch` entry of its record holds under
    LIMIT_KEY, read by read_limit; DEFAULT_LIMIT, with what was found, where that entry holds none, as one an earlier
    release wrote, and where the record holds no `launch` entry or does not read. A pin break writes none: the segment
    keeps its launch's."""
    from lib import pin_common  # noqa: PLC0415

    launches = [entry for entry in pin_common.segment_entries(common_dir, segment) or [] if entry.get("entry") == pin_common.LAUNCH_ENTRY]
    return read_limit(launches[-1] if launches else {})


def tip_entries(common_dir: str | os.PathLike, segment: str, *, checked: bool = False) -> list[dict]:
    """Every entry of the tip record of the segment `segment`, in order; none where it has none. A link to nothing or
    anything but a regular file there is refused (_whole_log). With `checked`, the record is read as failed_rounds reads
    the records it counts from: that refusal, and one of a record that does not read, is raised as UnreadRecord."""
    path = record_path("tip-record", common_dir, segment_id=segment)
    return _counted_log(path, TIP_SCHEMA) if checked else _whole_log(path, TIP_SCHEMA)


def run_entries(common_dir: str | os.PathLike, run: dict) -> list[dict]:
    """Every entry of the run `run`, a run record or its launch entry, the latest last. The tip records of the segments
    before the one the run was launched in are not read: they hold none of it. Raises record_io.RecordError where `run`
    names no segment or one of those records does not read (tip_entries), and OSError where their folder cannot be listed,
    which `glob` hides on some of the Pythons UCG runs on; a folder that is not there holds none."""
    from lib import launch_steps, record_io  # noqa: PLC0415
    from lib.ids import SEGMENT_ID  # noqa: PLC0415

    if not isinstance(run.get("segment"), str):
        raise record_io.RecordError(f"the record of the run {run['run_id']} names no segment; {launch_steps.LOG_WAY_OUT}")
    try:
        names = os.listdir(record_path("tip-record", common_dir, segment_id="any").parent)
    except FileNotFoundError:
        return []
    stems = sorted(name.removesuffix(".jsonl") for name in names if name.endswith(".jsonl"))
    segments = [stem for stem in stems if SEGMENT_ID.fullmatch(stem) and stem >= run["segment"]]
    entries = [entry for segment in segments for entry in tip_entries(common_dir, segment)]
    return [entry for entry in entries if entry.get("run_id") == run["run_id"]]


def _starts(entries: list[dict]) -> list[dict]:
    return [entry for entry in entries if entry.get("entry") == STORY_START_ENTRY]


def started_run(common_dir: str | os.PathLike, hook_input: dict, process: Process | None) -> tuple[str | None, list[str]]:
    """What the story-start entries of the tip records say of the run of the session of `hook_input`, `hook_input` and
    `process` given as run_of takes them: the id of the run that the latest entry of the session (_names_session) that names
    one names, None where none does; and every session id a story of that run was started under, in order, since a session
    that was cleared goes on under another id. They tell of a run whose record and launch entry are both gone. An entry an
    earlier build wrote holds no session id. A tip record that does not read tells nothing here, nor does a folder of them
    that cannot be listed: a story start asks the current segment's record for itself."""
    from lib.ids import SEGMENT_ID  # noqa: PLC0415
    from lib.record_io import RecordError  # noqa: PLC0415

    try:
        names = os.listdir(record_path("tip-record", common_dir, segment_id="any").parent)
    except OSError:
        return None, []
    starts = []
    for segment in sorted(name.removesuffix(".jsonl") for name in names if name.endswith(".jsonl")):
        if SEGMENT_ID.fullmatch(segment):
            try:
                starts += _starts(tip_entries(common_dir, segment))
            except (RecordError, OSError):
                continue
    named = [entry["run_id"] for entry in starts if isinstance(entry.get("run_id"), str) and _names_session(entry, hook_input, process)]
    if not named:
        return None, []
    ids = [entry.get("session_id") for entry in starts if entry.get("run_id") == named[-1]]
    return named[-1], list(dict.fromkeys(session_id for session_id in ids if isinstance(session_id, str)))


def current_story(common_dir: str | os.PathLike, hook_input: dict, process: Process | None) -> str | None:
    """The story the session of `hook_input` is on, `hook_input` and `process` given as run_of takes them: the one the
    latest story-start entry of its run names. None where the session is in no run, or its run started no story."""
    run = run_of(common_dir, hook_input, process)
    starts = [] if run is None else _starts(run_entries(common_dir, run))
    return starts[-1].get("story") if starts else None


def _stopped_unread(entry: dict) -> bool:
    """Whether the story-start entry `entry` is that of a start a record that did not read stopped before it could
    count: it holds null under FAILED_ROUNDS, and under FAILED_ROUND_STOP a stop whose reason is UNREADABLE_STOP. That
    start opened nothing and worked out no outcome of the story before it, so a later reader passes over its entry, as
    if the start had not been made."""
    stop = entry.get(FAILED_ROUND_STOP)
    return entry.get(FAILED_ROUNDS, _NO_VALUE) is None and isinstance(stop, dict) and stop.get("reason") == UNREADABLE_STOP


def stories_started(entries: list[dict]) -> list[dict]:
    """The story-start entry of each story started among `entries`, a run's own (run_entries), the latest last, but for
    those of the starts a record that did not read stopped (_stopped_unread): the story before such a start is still the
    last one the run ran, and its outcome is recorded nowhere yet."""
    return [entry for entry in _starts(entries) if not _stopped_unread(entry)]


def previous_story(entries: list[dict], story: str) -> str | None:
    """The story whose outcome a start of `story` made now has to record, from the entries of its run (run_entries):
    the latest story started among them (stories_started) other than `story` itself. None where there is none, and where
    a closing entry after that story's latest start carries its outcome already. One that holds a reason carries it not:
    a launch wrote it, which found the run's process gone or not to be told, or its record lost, and this run goes on."""
    for index in range(len(entries) - 1, -1, -1):
        entry = entries[index]
        if entry.get("entry") != STORY_START_ENTRY or entry.get("story") == story or _stopped_unread(entry):
            continue
        own = [later for later in entries[index:] if later.get("entry") == CLOSING_ENTRY and later.get("reason") is None]
        closings = [later.get(STORY_OUTCOME) for later in own]
        carried = any(isinstance(held, dict) and held.get("story") == entry.get("story") for held in closings)
        return None if carried else entry.get("story")
    return None


def gated_stories(common_dir: str | os.PathLike, segment: str) -> dict[str, str]:
    """The outcome of each story the segment `segment` gated, by its story id, in the order the outcomes were first
    recorded: one for each story, the latest. A story whose latest outcome is no gate's verdict is none of them. The
    close of an Epic ends nothing here: the next Epic's first gated story is the segment's next one."""
    latest: dict[str, str] = {}
    for entry in tip_entries(common_dir, segment):
        held = entry.get(STORY_OUTCOME)
        if isinstance(held, dict):
            latest[held.get("story")] = held.get("outcome")
    return {story: outcome for story, outcome in latest.items() if outcome in GATED_OUTCOMES}


def starts_with_entries(common_dir: str | os.PathLike, run: dict, starts: list[str]) -> StartsWithEntries:
    """The entry of each start in `starts`, the story ids of the starts the run `run` made, in order: a story started
    again has an entry for each of its starts, taken in their order."""
    left = _starts(run_entries(common_dir, run))
    found: list[dict | None] = []
    for story in starts:
        entry = next((entry for entry in left if entry.get("story") == story), None)
        if entry is not None:
            left.remove(entry)
        found.append(entry)
    return StartsWithEntries(found, sum(entry is not None for entry in found) / len(found) if found else None)


def _whole_log(path: Path, schema: int, *, operator: bool = False) -> list[dict]:
    """Every entry of the log at `path`, read as launch_steps.read_log reads it; none where nothing is there. Raises
    record_io.RecordError, naming the file and the way out, where a link to nothing or anything but a regular file
    stands there: a pipe or a device would hold the read for ever, and neither holds no entry."""
    from lib import launch_steps, record_io  # noqa: PLC0415

    if os.path.islink(path) and not os.path.exists(path):
        raise record_io.RecordError(
            f"{path}: it links to nothing; move it aside and put the file UCG wrote back in its place, outside the session"
        )
    launch_steps.refuse_special_file(path)
    return launch_steps.read_log(path, schema, operator=operator)


def _counted_log(path: Path, schema: int, *, operator: bool = False, way_out: str = READABLE_WAY_OUT) -> list[dict]:
    """Every entry of the log at `path`, read as _whole_log reads it; where _whole_log refuses it, or the system refuses
    the read, UnreadRecord is raised, naming `path`, and the log never reads as holding no entry. A caller that goes on to
    write to the log gives WRITABLE_WAY_OUT as the `way_out` of a read the system refuses."""
    from lib import record_io  # noqa: PLC0415

    try:
        return _whole_log(path, schema, operator=operator)
    except record_io.RecordError as refusal:
        raise UnreadRecord(path, refusal) from None
    except OSError as error:
        raise UnreadRecord(path, f"{path}: it cannot be read ({error.strerror or error}); {way_out}") from None


def _rounds_of(path: Path, entry: dict, story: str) -> dict:
    """What the story-start entry `entry` of `story`, in the tip record at `path`, holds under FAILED_ROUNDS and under
    FAILED_ROUNDS_CARRIED, by the names ROUND_FIELDS and CARRIED_FIELDS give; that of a start that counted nothing and
    found none of what they name where it holds no FAILED_ROUNDS key, as an entry an earlier release wrote. Raises
    UnreadRecord, naming the file, where it holds one of the two in another shape: no object, a name missing, a loop of no
    name, a flag that is no boolean, a number that is no whole number from 0 or a commit that is no text. A name a later
    release adds is not read."""
    from lib import launch_steps, record_io  # noqa: PLC0415

    if FAILED_ROUNDS not in entry:
        return {**_NOTHING_COUNTED, **_NOTHING_CARRIED}

    def number(value: object) -> bool:
        return type(value) is int and value >= 0

    held, carried = entry[FAILED_ROUNDS], entry.get(FAILED_ROUNDS_CARRIED)
    misshapen = None
    if (
        not isinstance(held, dict)
        or not set(ROUND_FIELDS) <= set(held)
        or held["fix_round"] not in (None, *FIX_ROUND_LOOPS)
        or any(type(held[name]) is not bool for name in ("counted", "repeat"))
        or not all(number(held[name]) for name in ("count", "gate_starts", "resets"))
    ):
        misshapen = FAILED_ROUNDS
    elif (
        not isinstance(carried, dict)
        or not set(CARRIED_FIELDS) <= set(carried)
        or not all(number(carried[name]) for name in ("most_gate_starts", "step_resets"))
        or not (carried["counted_gate_starts"] is None or number(carried["counted_gate_starts"]))
        or not isinstance(carried["counted_tip"], (str, type(None)))
    ):
        misshapen = FAILED_ROUNDS_CARRIED
    if misshapen is not None:
        said = f"{path}: a story-start entry of the story {story} holds {misshapen} in a shape this release does not read"
        raise UnreadRecord(path, record_io.RecordError(f"{said}; {launch_steps.LOG_WAY_OUT}"))
    return {**{name: held[name] for name in ROUND_FIELDS}, **{name: carried[name] for name in CARRIED_FIELDS}}


def _gate_start_count(common_dir: str | os.PathLike, story: str) -> int:
    """The number of gate-start entries of `story` in the gate-start record. Raises as _counted_log does."""
    entries = _counted_log(record_path("gate-worktrees", common_dir), GATE_WORKTREES_SCHEMA)
    return sum(entry.get("entry") == GATE_START_ENTRY and entry.get("story") == story for entry in entries)


def passed_outcome(common_dir: str | os.PathLike, story: str, outcome: dict) -> dict:
    """The outcome `outcome` of `story`, one of PASSED_OUTCOMES, as an entry of a tip record holds it: with the number of
    the story's gate-start entries on record now under OUTCOME_GATE_STARTS, or without it where the gate-start record does
    not read, which the outcome does not turn on."""
    try:
        return {**outcome, OUTCOME_GATE_STARTS: _gate_start_count(common_dir, story)}
    except UnreadRecord:
        return outcome


def _latest_start(
    common_dir: str | os.PathLike, segments: list[str], story: str, known: dict[str, list[dict]]
) -> tuple[dict, list[dict]]:
    """What the latest story-start entry of `story` holds of the count (_rounds_of), and every entry of the tip records of
    the segments `segments`, the latest first, that comes after it, in order. The records are read back to the one that
    holds that entry, no further: a record of an earlier segment refuses nothing. Two entries are passed over, as if their
    starts had not been made: that of a start a record that did not read stopped (_stopped_unread), and that of one that
    found fewer gate-start entries of the story than an earlier start had, on a gate-start record that lost some. What a
    start that counted nothing and found nothing holds, and every entry, where the story has no other. `known` holds the
    entries of each segment whose record the caller has read, which is not read again. Raises as _counted_log and _rounds_of
    do."""
    after: list[dict] = []
    for name in segments:
        path = record_path("tip-record", common_dir, segment_id=name)
        entries = known[name] if name in known else _counted_log(path, TIP_SCHEMA)
        for index in range(len(entries) - 1, -1, -1):
            entry = entries[index]
            if entry.get("entry") != STORY_START_ENTRY or entry.get("story") != story or _stopped_unread(entry):
                continue
            rounds = _rounds_of(path, entry, story)
            if rounds["gate_starts"] >= rounds["most_gate_starts"]:
                return rounds, entries[index + 1 :] + after
        after = entries + after
    return {**_NOTHING_COUNTED, **_NOTHING_CARRIED}, after


def _granted(common_dir: str | os.PathLike, segments: list[str], story: str, entry: dict) -> Grant:
    """The step-log entry `entry` of the grant's kind, beside the story-start entry of `story` whose line has the sha256
    it names under GRANT_STOP_KEY, looked for in the tip records of the segments `segments`, the latest first, until it is
    found. It gives the words of a printed line and no part of the count, so a record that does not read is passed over."""
    from lib import pin_common  # noqa: PLC0415

    for name in segments:
        try:
            held = _counted_log(record_path("tip-record", common_dir, segment_id=name), TIP_SCHEMA)
        except UnreadRecord:
            continue
        for start in _starts(held):
            try:
                named = start.get("story") == story and pin_common.entry_hash(start) == entry.get(GRANT_STOP_KEY)
            except ValueError:  # an entry no line of a log can hold has no sha256 a step-log entry could name
                continue
            if named:
                rounds = start.get(FAILED_ROUNDS)
                loop = rounds.get("fix_round") if isinstance(rounds, dict) else None
                return Grant(entry, True, loop if loop in FIX_ROUND_LOOPS else None)
    return Grant(entry, False, None)


def _outcome_resets(after: list[dict], story: str, rounds: dict, gate_starts: int) -> int:
    """How many of the entries `after`, those that come after the story's latest start, record the outcome of `story` as
    one of PASSED_OUTCOMES and are a reset of its count (failed_rounds says when): `rounds` is what that start holds of the
    count, and `gate_starts` the number of the story's gate-start entries now."""
    found = 0
    for entry in after:
        held = entry.get(STORY_OUTCOME)
        if not isinstance(held, dict) or held.get("story") != story or held.get("outcome") not in PASSED_OUTCOMES:
            continue
        saw = held.get(OUTCOME_GATE_STARTS)
        if type(saw) is not int or saw < rounds["most_gate_starts"]:
            saw = gate_starts
        found += saw > (rounds["counted_gate_starts"] or 0)
    return found


def failed_rounds(
    common_dir: str | os.PathLike,
    segment: str,
    story: str,
    *,
    fix_round: str | None,
    route: str,
    epic_tip: str | None,
    tip_record: list[dict] | None = None,
    step_entries: list[dict] | None = None,
) -> FailedRounds:
    """What a start of `story` in the segment `segment` finds of the story's count of failed rounds, the checks in a row
    that sent it back for a fix round. `fix_round` is the loop the start names (FIX_ROUND_LOOPS), None for a plain
    start; `route` the route preflight_check.py gives the start; `epic_tip` the commit the Epic branch points at, None
    where there is none; `tip_record` the entries of the tip record of `segment` where the caller has read them, as a start
    has, None where they are read here; `step_entries` the entries of the step log where the caller has read them, as the
    listing of the pending stops has past a piece cut off at its end, None, a start's, where they are read here.

    It reads three kinds of record and no other file, and compares no clock, the `written_at` of an entry among them: the
    tip records, from the one of `segment` back to the one of the latest segment that holds a story-start entry of the
    story, no further, a segment's id giving the order of their launches; the gate-start record; and the step log. A
    record not yet written holds no entry. The story's previous start is the latest of its story-start entries. That
    entry holds every value this start compares, its own and those it carried on (CARRIED_FIELDS), so what an earlier
    record holds, damaged or not, changes nothing. An entry that holds no FAILED_ROUNDS key, as one an earlier release
    wrote, reads as a start that counted nothing and found 0 of each. Two entries are passed over, so that once the record
    behind each is restored the next start counts as if that start had not been made: one that holds null under
    FAILED_ROUNDS beside a stop whose reason is UNREADABLE_STOP, that of a start a record that did not read stopped before
    it could count (any other null there is a shape this release does not read); and one of a start that found the
    gate-start record shrunk, as below, whether it stopped for that or not.

    - `gate_starts` is the number of the story's gate-start entries. One is new when there are more of them than the
      latest counted start found, or than 0 where there is none. `most_gate_starts` is the most any of the story's
      story-start entries found, 0 where there is none, and the record `shrank` where it now holds fewer than that,
      or is gone.
    - The start is a repeat where it names the gate loop, no gate-start entry is new, and the Epic branch points at the
      commit it pointed at when the latest counted start was made: that round's own call made again.
    - The start counts one where it names a loop, its route is not DECISION_PENDING, the record did not shrink and it
      is no repeat, and it names the review loop, or a gate-start entry is new, or its gate cycle is older than the
      gate-start record: no start of the story counted yet, and no gate-start entry of it is or was on record, as where
      an earlier release left a re-loop pending. A plain start counts nothing.
    - `resets` is the number of the story's resets: each step-log entry of the story whose kind is one of
      lib/vocab.py's COUNT_RESTART_STEP_KINDS, and each tip-record entry that records the story's outcome as one of
      PASSED_OUTCOMES with a gate-start entry of the story behind it that no counted start before it found. Such an
      outcome holds the number of gate-start entries it saw (OUTCOME_GATE_STARTS), so a gate cycle opened after it is
      not behind it. Where it holds none, or fewer than an earlier start found, the gate-start record did not read, or
      had shrunk, when the outcome was recorded: its standing is settled at the story's first start after it whose
      gate-start record is whole. The start adds the resets it finds after the previous start to the number that one
      recorded, so a reset once found stays one.
    - The count after the start is the previous start's, or 0 where the start finds more resets than the previous start
      found, plus one where the start counts.

    `no_gate_cycle` is True for a start that names the gate loop, finds no new gate-start entry, is no repeat, and whose
    gate cycle is not older than the record as above: no gate cycle stands behind it. `grants` holds each step-log entry of
    the story of the grant's kind, the first of COUNT_RESTART_STEP_KINDS, that the previous start did not find, each a new
    reset, beside the story-start entry of the story whose line has the sha256 the grant names under GRANT_STOP_KEY.

    Raises UnreadRecord, naming the record, and in its words the file and the way out, where a record it reads does not
    read as launch_steps.read_log reads it, and reads no such record as holding no entry: a link to nothing, a pipe, a
    folder, a line that read_log refuses as no whole entry, or an entry a newer release wrote (record_io.NewerSchemaError);
    and where the story's latest story-start entry holds FAILED_ROUNDS or FAILED_ROUNDS_CARRIED in a shape this release
    does not read. read_log refuses not every line that is no whole entry: in a tip record and in the gate-start record,
    the bytes after the last whole entry, an append under way or cut off part-way, are left out with a note on stderr, and
    a run of lines that a cut-line entry right after it names is skipped with one, so a gate-start entry cut off part-way
    is none; in the step log, which the operator writes by hand as well, such a last line raises. A read the system
    refuses, this account's right to the file missing say, raises it too, with READABLE_WAY_OUT."""
    from lib import launch_steps, pin_common, vocab  # noqa: PLC0415

    segments = [name for name in pin_common.segments_latest_first(common_dir) if name <= segment]
    before, after = _latest_start(common_dir, segments, story, {} if tip_record is None else {segment: tip_record})
    gate_starts = _gate_start_count(common_dir, story)
    if step_entries is None:
        step_entries = _counted_log(record_path("step-log", common_dir), launch_steps.STEP_LOG_SCHEMA, operator=True)
    kinds = vocab.COUNT_RESTART_STEP_KINDS
    steps = [entry for entry in step_entries if entry.get("entry") in kinds and entry.get("story") == story]

    most, counted_before = before["most_gate_starts"], before["counted_gate_starts"]
    shrank = gate_starts < most
    new_gate = gate_starts > (counted_before or 0)
    older_cycle = counted_before is None and gate_starts == most == 0
    repeat = fix_round == GATE_LOOP and not new_gate and epic_tip is not None and before["counted_tip"] == epic_tip
    sent_back = fix_round == REVIEW_LOOP or (fix_round == GATE_LOOP and (new_gate or older_cycle))
    counts = sent_back and route != DECISION_PENDING and not shrank and not repeat

    new_steps = steps[before["step_resets"] :]
    new_resets = len(new_steps) + _outcome_resets(after, story, before, gate_starts)
    return FailedRounds(
        fix_round=fix_round,
        count=(0 if new_resets else before["count"]) + (1 if counts else 0),
        counted=counts,
        repeat=repeat,
        gate_starts=gate_starts,
        resets=before["resets"] + new_resets,
        counted_gate_starts=gate_starts if counts else counted_before,
        counted_tip=epic_tip if counts else before["counted_tip"],
        most_gate_starts=most,
        step_resets=len(steps),
        no_gate_cycle=fix_round == GATE_LOOP and not new_gate and not repeat and not older_cycle,
        grants=tuple(_granted(common_dir, segments, story, entry) for entry in new_steps if entry.get("entry") == kinds[0]),
        shrank=shrank,
    )


# ---------------------------------------------------------------------------
# A live run of another Epic in a checkout
# ---------------------------------------------------------------------------

# The section of `docs/troubleshooting.md` on it, by its title and by its address on the documentation site.
SECOND_EPIC_SECTION = "A second Epic beside a live run"
SECOND_EPIC_ADDRESS = "https://armelhbobdad.github.io/bmad-module-ultracode-goal/troubleshooting/#a-second-epic-beside-a-live-run"
# What stands for the base in a command where nothing tells it.
_NO_BASE = "<branch the Epic starts from>"


class LiveRun(NamedTuple):
    """A live run of another Epic: its launch entry, and the pid of the process it was judged by (latest_process)."""

    launch: dict
    pid: object


class _Worktree(NamedTuple):
    """What git lists of a checkout of the repository: its path, the full name of the branch checked out there, None for
    none, and whether it is locked."""

    path: str
    branch: str | None
    locked: bool


def _run_starts(common_dir: str | os.PathLike, launch: dict) -> list[dict]:
    """The story-start entries of the run of the launch entry `launch`, the latest last; none where a tip record of the run
    does not read, whatever keeps it from being read: such a run is judged by its launch."""
    try:
        return _starts(run_entries(common_dir, launch))
    except Exception:  # noqa: BLE001
        return []


def latest_process(common_dir: str | os.PathLike, launch: dict) -> tuple[object, object]:
    """The pid and the start time, as they were recorded, of the latest `claude` process the run of the launch entry `launch`
    is known to have: those of its latest story-start entry that names a process, since a session resumed in a new one
    starts its stories there, else those of the launch entry. Those are the ones too where a tip record of the run does not
    read (_run_starts). An entry with no `pid`, as an earlier build wrote it, or null there names none."""
    for entry in reversed(_run_starts(common_dir, launch)):
        if entry.get("pid") is not None:
            return entry["pid"], entry.get("start_time")
    return launch.get("pid"), launch.get("start_time")


def process_of_another(
    common_dir: str | os.PathLike, launch: dict, later: list[dict], claude: Process | None
) -> tuple[object, object] | None:
    """The latest process (latest_process) of the run of the launch entry `launch`, where the run is another one than those of
    the process `claude` (None where that is not known) and goes on in it as far as the records tell; None where that process
    is `claude`, and where it went on to a run of its own: one of the launch entries `later`, those after `launch` in the
    chain, holds it and came after the latest story start of the run. A run that started no story recorded nothing after its
    launch, so each of them came after it. A launch of the same second as that story start, or one of the two whose time does
    not read, is not known to come after it: the session of the run can have been resumed in a process that had launched
    another run before."""
    process = latest_process(common_dir, launch)
    if claude is not None and process == (claude.pid, claude.start_time):
        return None
    again = [one for one in later if process[0] is not None and (one.get("pid"), one.get("start_time")) == process]
    if not again:
        return process
    starts = _run_starts(common_dir, launch)
    if not starts:
        return None
    since = _written_at(starts[-1])
    after = since is not None and any(time is not None and time > since for time in map(_written_at, again))
    return None if after else process


def find_live_run(
    common_dir: str | os.PathLike, chain: list[dict], epic: str, top: str | os.PathLike, claude: Process | None
) -> tuple[LiveRun | None, list[str]]:
    """The live run of another Epic than `epic` in the checkout whose top has the real path `top`, the latest launched of
    several, None where there is none; and a line for each run that could be one and that the reading does not decide.
    `chain` is the run-history chain, and `claude` the process that launches or asks, None where it is not known.

    A run with a run-end entry in the chain is none, nor is one that one of these settles, asked in this order: its Epic is
    `epic`; its checkout is known, and is another one; its latest process is `claude`, or launched another run after the
    latest story start of this one (process_of_another); an Epic-close record of its Epic was written after its launch, where
    the time of that launch reads; its process is gone. What is left is live, or not decided: one reading of the process table
    does not tell whether the process runs, or the launch entry names no Epic or no checkout. The run record is not read, so
    one that is lost or was changed hides no run."""
    ended = {entry.get("run_id") for entry in chain if entry.get("entry") == RUN_END_ENTRY}
    launches = _launches(chain)
    live, undecided = None, []
    for index, launch in enumerate(launches):
        if launch.get("run_id") in ended:
            continue
        named, checkout = launch.get("epic"), _real_path(launch.get("checkout"))
        if named == epic:
            continue
        if checkout is not None and checkout != Path(top):
            continue
        process = process_of_another(common_dir, launch, launches[index + 1 :], claude)
        if process is None:
            continue
        known = isinstance(named, str) and bool(named)
        if known and _written_at(launch) is not None and _epic_closed(common_dir, launch):
            continue
        running = process_liveness(*process)
        if running is False:
            continue
        told = {"whether its process still runs": running is not None, "its Epic": known, "its checkout": checkout is not None}
        untold = [words for words, is_told in told.items() if not is_told]
        if untold:
            undecided.append(
                f"UltraCode-Goal: the run {launch.get('run_id')} is open, and UCG cannot tell {' or '.join(untold)}, so it stops "
                "nothing. If a session is still running it in this checkout, run no other Epic here beside it."
            )
        else:
            live = LiveRun(launch, process[0])
    return live, undecided


def live_run_words(common_dir: str | os.PathLike, live: LiveRun, epic: str, base: str | None) -> str:
    """Why no launch of the Epic `epic` is made in the checkout where the run `live` goes on, and the two ways on; `base` is
    what `--base` names, None where it is not given. The launch's refusal and preflight's blocker hold these words."""
    from lib import launch_steps, pin_common  # noqa: PLC0415
    from lib.start_check import quoted  # noqa: PLC0415

    top, segment = os.path.realpath(live.launch["checkout"]), pin_common.current_segment(common_dir)
    values = launch_steps.recorded_workflow_values(common_dir, segment)
    branch = launch_steps.epic_branch(values, epic)
    why = _why_no_worktree(common_dir, segment, top)
    if why is None:
        apart = _folder_of_its_own(top, epic, branch, base, pin_common.recorded_protected_branches(values))
    else:
        apart = separate_clone(why, base)
    return (
        f"Epic {live.launch['epic']} is being run in this checkout, {quoted(top)}, by another Claude Code session that is still "
        f"open (process {live.pid}, run {live.launch.get('run_id')}). Starting Epic {epic} here would switch the checkout to "
        f"{branch} and take that run's uncommitted work along. No branch, file or commit was changed. There are two ways on. "
        f"Run Epic {epic} {apart} Or use this folder once that run has ended or its session is closed: first commit or stash, in "
        "a terminal, whatever `git status` still shows here."
    )


def separate_clone(why: str, base: str | None) -> str:
    """The way on by a clone, as the words after `Run Epic <id>`: `why` it takes one, a clause of its own, and the section of
    the documentation that says how. They hold no command and no address of a remote."""
    return (
        f'in a separate clone: {why}. The section "{SECOND_EPIC_SECTION}" of UCG\'s documentation, <{SECOND_EPIC_ADDRESS}>, says '
        f"how to make it and what to copy into it. Then start Claude Code in that clone and start the Epic there{_with_base(base)}."
    )


def _with_base(base: str | None, *, to_fill: bool = False) -> str:
    """What the start of the Epic in its own folder is given: the base `base` this launch was given, since that folder's own
    knows nothing of it, or with `to_fill` the branch the operator put in the command."""
    from lib.start_check import quoted  # noqa: PLC0415

    if base is None:
        return " with that branch as its `--base`" if to_fill else ""
    return f" with `--base {quoted(base)}` again"


def _why_no_worktree(common_dir: str | os.PathLike, segment: str | None, top: str) -> str | None:
    """Why no linked worktree is a way on from the checkout `top`, `segment` being the current segment of its repository; None
    where one is."""
    from lib import launch_steps, settings_layers  # noqa: PLC0415

    if launch_steps.project_root_of(common_dir, str(segment), top) != Path(top):
        return "this project lies below the top of its checkout, so a linked worktree is no way on here"
    if settings_layers._in_main_checkout(top) is None and os.path.realpath(common_dir) != os.path.join(top, ".git"):
        return "this repository's git folder is not the `.git` of its main checkout, so a linked worktree would run no hook of UCG's"
    files = settings_layers.local_files(top)
    if len(files.files) > 1 and files.state == settings_layers.OWN_ALONE:
        return "only this linked worktree holds UCG's hooks, so another one would run none"
    return None


def _folder_of_its_own(top: str, epic: str, branch: str, base: str | None, protected: list[str]) -> str:
    """The way on by a linked worktree beside the checkout `top` for the Epic `epic`, whose branch is `branch`, as the words
    after `Run Epic <id>`. A checkout that is there comes first: the one the branch is checked out in, since git checks no
    branch out twice, then the one at the place the command would make. Else it is the command, on the next free name where
    something else stands at that place. Before either stand the commands that take from git's list each worktree in its way
    whose folder is gone, one the branch is still checked out in for git among them. Each is typed in the checkout `top`."""
    from lib.start_check import quoted  # noqa: PLC0415

    def stands(path: str) -> bool:
        return os.path.lexists(os.path.join(path, ".git"))

    listed = {os.path.realpath(one.path): one for one in _worktrees(top)}
    listed.pop(top, None)
    holders = [one for one in listed.values() if one.branch == f"refs/heads/{branch}"]
    folder = f"{top}-{epic}"
    held = [one.path for one in holders if stands(one.path)]
    there = held or [folder] * (os.path.realpath(folder) in listed and stands(folder))
    if there:
        # No holder stands where `held` is empty, and git counts the branch as checked out in each all the same.
        first = f"In a terminal, inside this checkout, run {_clearing(holders)}. " if holders and not held else ""
        return (
            f"in a folder of its own: {quoted(there[0])} is a checkout of this repository. {first}Copy in what this project keeps "
            f"out of git and that folder does not hold yet, then start Claude Code in that folder and start the Epic there{_with_base(base)}."
        )
    place, count = folder, 2
    while os.path.lexists(place) or (place != folder and os.path.realpath(place) in listed):
        place, count = f"{folder}-{count}", count + 1
    gone = [one for path, one in listed.items() if one in holders or path == os.path.realpath(place)]
    first, named = f"{_clearing(gone)}, then " if gone else "", _base_word(top, base, protected)
    return (
        f"in a folder of its own: in a terminal, inside this checkout, {first}`git worktree add --detach {quoted(place)} {named}`, copy "
        "in what this project keeps out of git, then start Claude Code in that folder and start the Epic "
        f"there{_with_base(base, to_fill=named == _NO_BASE)}."
    )


def _clearing(gone: list[_Worktree]) -> str:
    """The commands that take from git's list the worktrees `gone`, whose folders are gone, and why."""
    from lib.start_check import quoted  # noqa: PLC0415

    commands = [*(f"`git worktree unlock {quoted(one.path)}`" for one in gone if one.locked), "`git worktree prune`"]
    return f"{', then '.join(commands)}, since git still lists a worktree whose folder is gone"


def _base_word(top: str, base: str | None, protected: list[str]) -> str:
    """The base as the command names it: `base`, else the one of the branches `protected` the repository of the checkout `top`
    has, else what stands for it."""
    from lib.start_check import quoted  # noqa: PLC0415

    if base is None:
        found = [name for name in dict.fromkeys(protected) if _git_reads(top, "rev-parse", "--verify", "--quiet", f"refs/heads/{name}^{{commit}}")]
        base = found[0] if len(found) == 1 else None
    return _NO_BASE if base is None else quoted(base)


def _worktrees(top: str) -> list[_Worktree]:
    """Each checkout git lists of the repository of the checkout `top`, the main one among them; none where git cannot list
    them."""
    entries = [dict(line.partition(" ")[::2] for line in entry.split("\n")) for entry in _git_reads(top, "worktree", "list", "--porcelain").split("\n\n")]
    return [_Worktree(held["worktree"], held.get("branch"), "locked" in held) for held in entries if "worktree" in held]


def _git_reads(top: str, *words: str) -> str:
    """What the git read `words` prints in the checkout `top`; empty where it fails or git cannot be started."""
    from lib.git_call import git_call  # noqa: PLC0415

    try:
        done = git_call(["git", *words], cwd=top, write=False, encoding="utf-8", errors="surrogateescape")
    except OSError:
        return ""
    return done.stdout if done.returncode == 0 else ""
