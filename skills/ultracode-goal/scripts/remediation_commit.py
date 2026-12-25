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
git runs with the repository's own hooks. The commit is made as the four
variables git reads an identity from say (``GIT_AUTHOR_NAME``,
``GIT_AUTHOR_EMAIL``, ``GIT_COMMITTER_NAME``, ``GIT_COMMITTER_EMAIL``), each one
that is set and not empty, and for the rest as git's configuration files do. The
script hands them on as settings, since a kernel git call drops every ``GIT_*``
variable. UCG's own hooks stay armed: the guard lets this call through, and
writes the handoff slot the script takes first (``take_handoff`` in
``lib/ucg_records.py``), which names the session.

It exits 1 and commits nothing:

- with no slot;
- on a protected branch, one of those the current segment's record holds (the
  default ones where it holds none), or on no branch. The way out is the launch,
  ``run_launch.py``;
- once a story started in a run of this session: where the current segment's tip
  record holds a story-start entry of a run that names the session, by its
  session id or by its process, in its run record or in its launch entry. A
  start in another session's run, in no run or in another segment is not asked
  about, nor is one in a run whose Epic was closed after the run's launch, since
  the run rules no longer apply to the session for that run. Nor is a start that
  went with a lost tip record: once a tip ruling wrote that record anew, a run
  that had started a story can make this commit until its next start. The ways out are a
  new Claude Code session in the repository, where the run itself goes on, and
  the commands it prints for a terminal, which save the changes alone: they stage
  the paths by name and commit what this script would have. Where another of
  these reasons holds too, the refusal names its way out in place of the
  commands;
- where a path holds a conflict, where the branch holds no commit yet, where the
  segment, its tip record or the run-history chain does not read, and where the
  tip record is lost (``tip_record`` in ``lib/launch_steps.py``) or closed to
  writes. The way out of a lost one is the tip ruling in ``/ucg-resolve``;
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
# The variables git reads who commits from, and the setting of each.
_IDENTITY = {
    "GIT_AUTHOR_NAME": "author.name",
    "GIT_AUTHOR_EMAIL": "author.email",
    "GIT_COMMITTER_NAME": "committer.name",
    "GIT_COMMITTER_EMAIL": "committer.email",
}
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
    """A tracked path that differs from the last commit: its bytes from the top of the checkout, and the letters git's
    short status gives it, one for the index against that commit and one for the work tree against the index, a space
    where the two are the same."""

    path: bytes
    index: bytes
    tree: bytes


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
    """What git said of a call that failed, on one line: that there is nothing to commit, it says on stdout."""
    words = b" ".join((done.stderr.strip() or done.stdout).split()).decode("utf-8", "backslashreplace")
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


def _changes() -> tuple[list[Change], list[str]]:
    """Every tracked path that differs from the last commit, in git's order, and apart from them each path that holds a
    conflict, which a commit of the whole checkout would take with its marks."""
    words = ["status", "--porcelain=v1", "-z", "--no-renames", "--untracked-files=no", "--ignore-submodules=dirty"]
    changes, conflicts = [], []
    for line in _read_git(*words).split(b"\0")[:-1]:
        state, path = line[:2], line[3:]
        if b"U" in state or state in (b"AA", b"DD"):
            conflicts.append(_shown(path))
        else:
            changes.append(Change(path, state[:1], state[1:]))
    return changes, conflicts


def _to_commit(changes: list[Change]) -> bool:
    """Whether a commit of the whole checkout takes any of `changes`: a file staged new and deleted since is in neither
    commit."""
    return any((change.index, change.tree) != (b"A", b"D") for change in changes)


def _in_the_way(branch: str, protected: list[str], conflicts: list[str]) -> str:
    """Why the checkout can take no commit as it stands, with the way out; empty where it can."""
    if not branch:
        return f"HEAD is on no branch, so {_LAUNCH_FIRST}."
    if branch in protected:
        return f"{branch} is a protected branch, so {_LAUNCH_FIRST}."
    if not _head():
        return f"the branch {branch} holds no commit yet. The first commit of a repository is its operator's to make."
    if conflicts:
        return f"a merge left a conflict in {', '.join(conflicts)}. Once it is settled, make the same call again."
    return ""


def _story_started(common_dir: Path, segment: str, session_id: str, claude: ucg_records.Process) -> bool:
    """Whether the tip record of `segment` holds a story start of a run that names this session, by its session id or by
    its process. Each such run counts, the latest or not, named by its record or by its launch entry, which stays where
    the record is lost, but not one whose Epic was closed after its launch, by the test run_rules_apply has: the next
    Epic's run in the same session starts anew."""
    chain = launch_steps.read_log(ucg_records.record_path("run-history", common_dir), _CHAIN_SCHEMA)
    records = ucg_records.run_records(common_dir)
    own = {run.get("run_id") for run in [*records, *chain] if ucg_records._names_session(run, {"session_id": session_id}, claude)}
    own -= {run["run_id"] for run in records if run["run_id"] in own and ucg_records._epic_closed(common_dir, run)}
    held = ucg_records.tip_entries(common_dir, segment)
    return any(entry.get("entry") == ucg_records.STORY_START_ENTRY and entry.get("run_id") in own for entry in held)


def _word(raw: bytes) -> str:
    """`raw` as one word of a command for a terminal: in the quotes of `$'...'`, which bash and zsh read, where it holds
    a byte a terminal does not show as it is."""
    text = os.fsdecode(raw)
    if text.isprintable():
        return shlex.quote(text)
    return "$'" + "".join(chr(byte) if 32 <= byte < 127 and byte not in b"\\'" else f"\\x{byte:02x}" for byte in raw) + "'"


def _after_a_start(in_the_way: str, changes: list[Change], message: str) -> str:
    """The refusal of a call made after a story start, with its two ways out: a new session, and commands that take the
    steps of `_commit` by name, each path the work tree holds otherwise than the index first. A path gone from the work
    tree is taken out of the index by itself, since git's `add` takes no path below a link. With `in_the_way`, what
    keeps the checkout from taking a commit stands in place of the commands."""
    said = (
        f"{_NOTHING}: a story was started in a run of this session already, and this commit is made before a run's first "
        "story alone. A story's own changes are committed at its green gate. For anything else, start a new Claude Code "
        "session in this repository, whose run makes this call before its first story."
    )
    if in_the_way:
        return f"{said} This call also prints commands that commit the paths in a terminal, but not now: {in_the_way}"
    if not _to_commit(changes):
        return f"{said} There is nothing tracked to commit now."
    git = f"git -C {_word(os.fsencode(launch_steps.top_level(os.getcwd())))}"
    staged = [_word(change.path) for change in changes if change.tree == b" "]
    gone = [_word(change.path) for change in changes if change.tree == b"D"]
    changed = [_word(change.path) for change in changes if change.tree not in (b" ", b"D")]
    lines = [f"  Staged already: {' '.join(staged)}"] if staged else []
    if changed:
        lines.append(f"  {git} --literal-pathspecs add -- {' '.join(changed)}")
    if gone:
        lines.append(f"  {git} --literal-pathspecs rm --cached --force -- {' '.join(gone)}")
    # With no path: git commits the index then, in a merge too, and gives the repository's hooks no pathspec setting.
    lines.append(f"  {git} commit -m {_word(os.fsencode(message))}")
    return "\n".join(
        [
            f"{said} Or stage and commit the paths yourself, in a terminal outside the session. The last command commits all "
            "that is staged, so first take out each path that is a story's: leave it out of the commands, and where it is "
            "staged, unstage it with git restore --staged. These commands save the changes, and the run itself goes on in a "
            "new session. UCG records nothing of a commit made that way:",
            *lines,
        ]
    )


def _commit(message: str) -> subprocess.CompletedProcess:
    """Commit every tracked change of the checkout, with the repository's own hooks, as who the environment names."""
    identity = [word for name, setting in _IDENTITY.items() if os.environ.get(name) for word in ("-c", f"{setting}={os.environ[name]}")]
    return git_call(["git", *identity, "commit", "--all", "--file=-"], cwd=None, write=True, input=os.fsencode(message))


def _record(record: Path, branch: str, old: str, new: str) -> list[str]:
    """Append the entry of the move of `branch` from `old` to `new` to the tip record `record`; the paths it names."""
    try:
        # A submodule set to be ignored is committed all the same.
        changed = _read_git("diff-tree", "-r", "--name-only", "-z", "--ignore-submodules=none", old, new)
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
        branch, old = _branch(), _head()
        protected = pin_common.recorded_protected_branches(launch_steps.recorded_workflow_values(common_dir, segment))
        changes, conflicts = _changes()
        in_the_way = _in_the_way(branch, protected, conflicts)
        # The story starts are read from the tip record, so one that is lost is told before them.
        lost = launch_steps.lost_tip_record(common_dir, segment, launch_steps.tip_record(common_dir, segment))
        if lost and _to_commit(changes):
            raise RemediationRefused(f"{_NOTHING}: {lost}.")
        # Asked next: its ways out hold whatever else is in the way, and those of the others do not hold after a start.
        if not lost and _story_started(common_dir, segment, session_id, claude):
            raise RemediationRefused(_after_a_start(in_the_way, changes, message))
        if in_the_way:
            raise RemediationRefused(f"{_NOTHING}: {in_the_way}")
        if not _to_commit(changes):
            return {"committed": False, "branch": branch, "old_tip": old, "new_tip": old, "paths": []}
        record = ucg_records.record_path("tip-record", common_dir, segment_id=segment)
        if closed := launch_steps.tip_record_takes_no_entry(common_dir, segment, "the commit's"):
            raise RemediationRefused(f"{_NOTHING}: {closed}.")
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
        ucg_records.UnreadRecord,
        OSError,
    ) as error:
        said = str(error).rstrip(".")
        print(f"UltraCode-Goal: {_NOTHING}: {said}. Once that is cleared, make the same call again.", file=sys.stderr)
        return 1
    print(json.dumps(printed, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
