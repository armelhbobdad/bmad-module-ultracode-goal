#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""Commit what is there before a run's first story: the one commit of a run that no story's green gate stands behind.

Usage, as one tool call of the session that runs the Epic, from inside its
checkout, after ``run_launch.py`` put that checkout on the Epic branch:

    <start path> -I -S -B <skill-root>/scripts/remediation_commit.py [--message TEXT]

It commits every tracked change of the checkout, staged or not, whoever made
it: what preflight wrote itself, such as a scaffold, a story file or the hook
entries in a settings file the repository tracks, is among them. It adds no
file git does not track, so a new file is staged by its path before the call.
git runs with the repository's own hooks. UCG's own hooks stay armed: the guard
lets this call through, and writes the handoff slot the script takes first
(``take_handoff`` in ``lib/ucg_records.py``), which names the session.

It exits 1 and commits nothing:

- with no slot;
- on a protected branch, one of those the current segment's record holds (the
  default ones where it holds none), or on no branch. The way out is the launch,
  ``run_launch.py``;
- once a story started in a run of this session: where the current segment's tip
  record holds a story-start entry of a run that names the session, by its
  session id or by its process, in its run record or in its launch entry. A
  start in another session's run, in no run or in another segment is not asked
  about. The ways out are a new Claude Code session in the repository, and two
  commands it prints for a terminal, which stage and commit the paths by name;
- where a path holds a conflict, where the branch holds no commit yet, where the
  segment, its tip record or the run-history chain does not read, and where the
  tip record is gone or closed to writes;
- where git refuses, a hook of the repository's among the reasons. What was
  staged before stays staged then.

Holding the launch lock, it makes the commit and then appends one entry to the
segment's tip record, ``tip/<segment id>.jsonl`` under the state root: ``entry``
``remediation``, the ``branch``, its ``old_tip`` and its ``new_tip``, and the
``paths`` the commit changed, each from the top of the checkout, a byte that is
no UTF-8 escaped. The entry is written whenever the branch moved, also where git
failed after that. Where the entry cannot be written then, the commit stands:
the script exits 1 and names the branch and both commits.

It prints one JSON object: ``committed``, then the ``branch``, ``old_tip``,
``new_tip`` and ``paths`` of the entry. With no tracked change there is nothing
to commit: ``committed`` is false, both tips are the same, and no entry is
written. A submodule that is changed inside only is no change of this
repository's. Exit 0 then, 1 on a refusal, whose reason is on stderr, 2 on
arguments it does not take. Stdlib only.
"""

from __future__ import annotations

import sys

# On native Windows the script refuses before anything else runs. Its own
# folder goes first on sys.path, from __file__ alone (left where it is when it
# is first already), so that `lib` is the kernel's own package wherever the
# script is started or loaded from.
if sys.path[:1] != [__file__.rpartition("\\" if __file__.rfind("\\") > __file__.rfind("/") else "/")[0]]:
    sys.path.insert(0, __file__.rpartition("\\" if __file__.rfind("\\") > __file__.rfind("/") else "/")[0])
from lib import native_windows

native_windows.refuse(1)

# Then it refuses on a Python outside the tested range and, on a repository
# a launch pinned, any start but the kernel start form (lib/start_check.py).
from lib import start_check

start_check.version(1, __file__)
start_check.self_check(1, __file__)

import argparse
import json
import os
import shlex
import subprocess
from pathlib import Path
from typing import NamedTuple

from lib import launch_steps, pin_common, record_io, ucg_records
from lib.git_call import git_call

DEFAULT_MESSAGE = "chore: commit the tracked changes made before the first story"

_CHAIN_SCHEMA = 1
_LAUNCH_FIRST = (
    "run the launch first, run_launch.py, which creates the Epic branch where it is absent and switches to it with the "
    "uncommitted tree as it stands, then make this call again"
)
_NOTHING = "remediation_commit.py committed nothing"


class RemediationRefused(Exception):
    """A call that ends in a refusal: the message says the whole of it."""


class GitReadFailed(Exception):
    """A git read that failed: the message holds git's words."""


class Change(NamedTuple):
    """A tracked path that differs from the last commit: its bytes from the top of the checkout, and whether the work
    tree differs from the index there too, so that it is not staged as it stands."""

    path: bytes
    unstaged: bool


def _message(text: str) -> str:
    """`text` when git can make a commit message of it."""
    if not text.strip():
        raise argparse.ArgumentTypeError("a commit message cannot be blank")
    return text


def _read_git(*words: str) -> bytes:
    """What the git read `words` prints in the working folder."""
    done = git_call(["git", *words], cwd=None, write=False)
    if done.returncode != 0:
        raise GitReadFailed(_said(done))
    return done.stdout


def _said(done: subprocess.CompletedProcess) -> str:
    """What git said of a call that failed, on one line."""
    words = b" ".join(done.stderr.split()).decode("utf-8", "backslashreplace")
    return words or f"git exited {done.returncode} and said nothing"


def _head() -> str:
    """The commit HEAD is at; empty where its branch holds none."""
    done = git_call(["git", "rev-parse", "--verify", "--quiet", "HEAD^{commit}"], cwd=None, write=False)
    return done.stdout.decode("ascii").strip()


def _branch() -> str:
    """The branch HEAD is on; empty where it is on none."""
    done = git_call(["git", "symbolic-ref", "--quiet", "HEAD"], cwd=None, write=False)
    return os.fsdecode(done.stdout).strip().removeprefix("refs/heads/")


def _shown(path: bytes) -> str:
    """`path` as text: a byte that is no UTF-8 escaped."""
    return path.decode("utf-8", "backslashreplace")


def _changes() -> list[Change]:
    """Every tracked change a commit of the whole checkout takes, in git's order. Raises RemediationRefused where a path
    holds a conflict, which such a commit would take with its marks."""
    words = ["status", "--porcelain=v1", "-z", "--no-renames", "--untracked-files=no", "--ignore-submodules=dirty"]
    changes, conflicts = [], []
    for line in _read_git(*words).split(b"\0")[:-1]:
        state, path = line[:2], line[3:]
        if b"U" in state or state in (b"AA", b"DD"):
            conflicts.append(_shown(path))
        # A file staged new and deleted since is in neither commit.
        elif state != b"AD":
            changes.append(Change(path, state[1:] != b" "))
    if conflicts:
        raise RemediationRefused(
            f"{_NOTHING}: a merge left a conflict in {', '.join(conflicts)}. Once it is settled, make the same call again."
        )
    return changes


def _story_started(common_dir: Path, segment: str, session_id: str, claude: ucg_records.Process) -> bool:
    """Whether the tip record of `segment` holds a story start of a run that names this session, by its session id or by
    its process. Each such run counts, the latest or not, named by its record or by its launch entry, which stays where
    the record is lost."""
    chain = launch_steps.read_log(ucg_records.record_path("run-history", common_dir), _CHAIN_SCHEMA)
    own = {
        run.get("run_id")
        for run in [*ucg_records.run_records(common_dir), *chain]
        if run.get("session_id") == session_id or (run.get("pid"), run.get("start_time")) == (claude.pid, claude.start_time)
    }
    held = ucg_records.tip_entries(common_dir, segment)
    return any(entry.get("entry") == ucg_records.STORY_START_ENTRY and entry.get("run_id") in own for entry in held)


def _word(raw: bytes) -> str:
    """`raw` as one word of a command for a terminal: in the quotes of `$'...'`, which bash and zsh read, where it holds
    a byte a terminal does not show as it is."""
    text = os.fsdecode(raw)
    if text.isprintable():
        return shlex.quote(text)
    return "$'" + "".join(chr(byte) if 32 <= byte < 127 and byte not in b"\\'" else f"\\x{byte:02x}" for byte in raw) + "'"


def _after_a_start(changes: list[Change], message: str) -> str:
    """The refusal of a call made after a story start, with its two ways out."""
    said = (
        f"{_NOTHING}: a story was started in a run of this session already, and this commit is made before a run's first "
        "story alone. A story's own changes are committed at its green gate. For anything else, start a new Claude Code "
        "session in this repository, whose run makes this call before its first story."
    )
    if not changes:
        return f"{said} There is nothing tracked to commit now."
    git = f"git -C {_word(os.fsencode(launch_steps.top_level(os.getcwd())))} --literal-pathspecs"
    unstaged = [_word(change.path) for change in changes if change.unstaged]
    commands = [f"  {git} add -- {' '.join(unstaged)}"] if unstaged else []
    commands.append(f"  {git} commit -m {_word(os.fsencode(message))} -- {' '.join(_word(change.path) for change in changes)}")
    return "\n".join(
        [
            f"{said} Or stage and commit the paths yourself, in a terminal outside the session, each path that is a story's "
            "taken out first; UCG records nothing of a commit made that way:",
            *commands,
        ]
    )


def _commit(message: str) -> subprocess.CompletedProcess:
    """Commit every tracked change of the checkout, with the repository's own hooks."""
    return git_call(["git", "commit", "--all", "--file=-"], cwd=None, write=True, input=os.fsencode(message))


def _writable(record: Path) -> None:
    """Refuse, before git makes the commit, where the tip record `record`, which the segment's launch made, is gone or
    closed to writes."""
    if not os.access(record, os.W_OK):
        raise RemediationRefused(
            f"{_NOTHING}: the record the commit's entry goes into is gone or cannot be written: {record}. Once it can, make "
            "the same call again."
        )


def _record(record: Path, branch: str, old: str, new: str) -> list[str]:
    """Append the entry of the move of `branch` from `old` to `new` to the tip record `record`; the paths it names."""
    try:
        changed = _read_git("diff-tree", "-r", "--name-only", "-z", old, new)
        paths = [_shown(path) for path in changed.split(b"\0")[:-1]]
        told = {"branch": branch, "old_tip": old, "new_tip": new, "paths": paths}
        entry = {"entry": ucg_records.REMEDIATION_ENTRY, **told, "written_at": record_io.utc_time()}
        record_io.append(record, {"schema": ucg_records.TIP_SCHEMA, **entry})
    except (GitReadFailed, record_io.RecordError, OSError) as error:
        raise RemediationRefused(
            f"remediation_commit.py moved {branch} from {old} to {new}, and could not write the entry that says so to "
            f"{record}: {error}. The commit stands. Log its branch and both ids, since no record of UCG's names them."
        ) from None
    return paths


def _remediate(message: str, common_dir: Path, session_id: str, claude: ucg_records.Process) -> dict:
    """Make the commit and record it, under the launch lock; what the script prints."""
    with launch_steps.launch_lock(common_dir):
        segment = pin_common.current_segment(common_dir)
        if segment is None:
            raise RemediationRefused(
                f"{_NOTHING}: this repository's current segment cannot be read. Run preflight_check.py, whose segment launch "
                "writes it, then make this call again."
            )
        branch = _branch()
        if not branch:
            raise RemediationRefused(f"{_NOTHING}: HEAD is on no branch, so {_LAUNCH_FIRST}.")
        protected = pin_common.recorded_protected_branches(launch_steps.recorded_workflow_values(common_dir, segment))
        if branch in protected:
            raise RemediationRefused(f"{_NOTHING}: {branch} is a protected branch, so {_LAUNCH_FIRST}.")
        changes = _changes()
        if _story_started(common_dir, segment, session_id, claude):
            raise RemediationRefused(_after_a_start(changes, message))
        old = _head()
        if not old:
            raise RemediationRefused(
                f"{_NOTHING}: the branch {branch} holds no commit yet. The first commit of a repository is its operator's to "
                "make."
            )
        if not changes:
            return {"committed": False, "branch": branch, "old_tip": old, "new_tip": old, "paths": []}
        record = ucg_records.record_path("tip-record", common_dir, segment_id=segment)
        _writable(record)
        done = _commit(message)
        new = _head()
        paths = _record(record, branch, old, new) if new != old else []
    if done.returncode != 0:
        made = _NOTHING if new == old else f"remediation_commit.py made the commit {new} on {branch} and recorded it, and git then failed"
        raise RemediationRefused(f"{made}: {_said(done)}. Once that is cleared, make the same call again.")
    return {"committed": True, "branch": branch, "old_tip": old, "new_tip": new, "paths": paths}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Commit every tracked change of this checkout before a run's first story, on the Epic branch, and record "
        "the move of the branch."
    )
    parser.add_argument(
        "--message",
        metavar="TEXT",
        type=_message,
        default=DEFAULT_MESSAGE,
        help="The commit's message, for a repository whose own hook takes no other form. Default: %(default)s.",
    )
    args = parser.parse_args(argv)
    try:
        common_dir = ucg_records.find_common_dir()
        walk = ucg_records.walk_to_claude()
        handoff = ucg_records.take_handoff(common_dir, walk)
        printed = _remediate(args.message, common_dir, handoff.session_id, walk.ancestor)
    except (RemediationRefused, ucg_records.HandoffMissing) as refused:
        print(f"UltraCode-Goal: {refused}", file=sys.stderr)
        return 1
    except (
        GitReadFailed,
        ucg_records.GitLayoutError,
        ucg_records.StateRootError,
        launch_steps.StateRootUnmade,
        record_io.RecordError,
        OSError,
    ) as error:
        said = str(error).rstrip(".")
        print(f"UltraCode-Goal: {_NOTHING}: {said}. Once that is cleared, make the same call again.", file=sys.stderr)
        return 1
    print(json.dumps(printed, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
