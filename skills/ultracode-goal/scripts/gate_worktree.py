#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""Make and remove the worktree a gate measures a commit in, and record each.

The gate (references/gate.md) measures a commit, not the working tree, in a
worktree of its own:

    <start path> -I -S -B <skill-root>/scripts/gate_worktree.py add --project-root DIR --story ID --commit COMMIT --impl-artifacts DIR
    <start path> -I -S -B <skill-root>/scripts/gate_worktree.py remove --project-root DIR --story ID --impl-artifacts DIR

The worktree stands at ``.gate-worktree-<story id>`` right inside the
implementation artifacts folder, the path ``link_worktree_deps.py --install``
checks, on the commit and on no branch.

``add`` takes a worktree left there away first (a session that ended before its
gate did leaves one), whatever it holds, then makes the new one. ``remove``
takes it away, and exits 0 where none stands. Both act on a worktree git lists
for the repository at that very path and on nothing else: a folder git does not
list, or a link, stays as it is and refuses the call.

Each worktree made and each one taken away leaves one entry in
``tip/gate-worktrees.jsonl`` under the state root (``lib/ucg_records.py``),
appended once git is done:

- ``gate-start``: the story, the worktree's path and the whole id of the commit
  it measures. An add that fails leaves none, also where git made the worktree
  and the repository's own ``post-checkout`` hook then failed; the next ``add``
  takes that worktree away.
- ``gate-worktree-removed``: the story and the path.

git runs with the repository's own hooks and settings where it makes or removes
the worktree (``lib/git_call.py``).

It prints one JSON object: ``worktree``, its path; ``removed``, whether one was
taken away; and, for ``add``, ``commit``. Exit 0 then, 1 on a refusal, whose
reason, git's own words among them, is on stderr, 2 on arguments it does not
take. Stdlib only.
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
import subprocess
from pathlib import Path

from lib import record_io, ucg_records
from lib.git_call import git_call

WORKTREE_PREFIX = ".gate-worktree-"
GATE_START_ENTRY = "gate-start"
REMOVAL_ENTRY = "gate-worktree-removed"

_SCHEMA = 1


class GateWorktreeRefused(Exception):
    """A worktree that was not made or not removed: the message says why."""


def _story_id(text: str) -> str:
    """`text` when it can end the name of one folder."""
    if not text or "/" in text:
        raise argparse.ArgumentTypeError(f"{text!r} is not a story id: it ends the name of one folder")
    return text


def _said(done: subprocess.CompletedProcess) -> str:
    """What git said of a call that failed, on one line."""
    return " ".join(done.stderr.split()) or f"git exited {done.returncode} and said nothing"


def _commit(project_root: str, named: str) -> str:
    """The whole id of the commit `named` names."""
    words = ["rev-parse", "--verify", "--quiet", f"{named}^{{commit}}"]
    done = git_call(["git", *words], cwd=project_root, write=False, encoding="utf-8", errors="replace")
    if done.returncode != 0:
        raise GateWorktreeRefused(f"no commit of the repository is named {named}")
    return done.stdout.strip()


def _stands(project_root: str, worktree: str) -> bool:
    """Whether the gate's worktree stands at `worktree`: git lists one there, its folder deleted by hand or not. Refuses
    a link and anything else git does not list, which is not the gate's to take away."""
    done = git_call(["git", "worktree", "list", "--porcelain"], cwd=project_root, write=False, encoding="utf-8", errors="surrogateescape")
    if done.returncode != 0:
        raise GateWorktreeRefused(f"git cannot list the repository's worktrees: {_said(done)}")
    listed = f"worktree {worktree}" in done.stdout.splitlines()
    if os.path.islink(worktree) or (os.path.lexists(worktree) and not listed):
        raise GateWorktreeRefused(
            f"what stands at {worktree} is not a worktree of this repository, so it is not the gate's to take away. Look at "
            "it, and move or delete it by hand"
        )
    return listed


def _append(record: Path, name: str, story: str, worktree: str, **more: str) -> None:
    entry = {"schema": _SCHEMA, "entry": name, "story": story, "worktree": worktree, **more, "written_at": record_io.utc_time()}
    record_io.append(record, entry)


def remove_worktree(project_root: str, record: Path, story: str, worktree: str) -> bool:
    """Take the gate's worktree at `worktree` away and record it; false where none stands."""
    if not _stands(project_root, worktree):
        return False
    done = git_call(["git", "worktree", "remove", "--force", worktree], cwd=project_root, write=True, encoding="utf-8", errors="replace")
    if done.returncode != 0:
        raise GateWorktreeRefused(f"git could not remove the worktree at {worktree}: {_said(done)}")
    _append(record, REMOVAL_ENTRY, story, worktree)
    return True


def add_worktree(project_root: str, record: Path, story: str, worktree: str, commit: str) -> None:
    """Make the gate's worktree at `worktree`, on `commit` and on no branch, and record the gate's start."""
    done = git_call(
        ["git", "worktree", "add", "--detach", worktree, commit],
        cwd=project_root,
        write=True,
        encoding="utf-8",
        errors="replace",
    )
    if done.returncode != 0:
        raise GateWorktreeRefused(f"git could not make the worktree at {worktree}: {_said(done)}")
    _append(record, GATE_START_ENTRY, story, worktree, commit=commit)


def _run(args: argparse.Namespace) -> dict:
    """Make or remove the worktree `args` name; what the script prints."""
    # git lists a worktree by its real path.
    worktree = os.path.join(os.path.realpath(args.impl_artifacts), WORKTREE_PREFIX + args.story)
    record = ucg_records.record_path("gate-worktrees", ucg_records.find_common_dir(args.project_root))
    commit = _commit(args.project_root, args.commit) if args.action == "add" else None
    record.parent.mkdir(parents=True, exist_ok=True)
    removed = remove_worktree(args.project_root, record, args.story, worktree)
    if commit is None:
        return {"worktree": worktree, "removed": removed}
    add_worktree(args.project_root, record, args.story, worktree, commit)
    return {"worktree": worktree, "commit": commit, "removed": removed}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Make or remove the worktree a gate measures a commit in, and record it.")
    actions = parser.add_subparsers(dest="action", required=True)
    add = actions.add_parser("add", help="Take a worktree left there away, then make the story's on --commit.")
    add.add_argument("--commit", required=True, help="The commit under assessment.")
    remove = actions.add_parser("remove", help="Take the story's worktree away, whatever it holds.")
    for action in (add, remove):
        action.add_argument("--project-root", required=True, help="The main tree.")
        action.add_argument("--story", required=True, type=_story_id, help="The id of the story the gate assesses.")
        action.add_argument("--impl-artifacts", required=True, help="The implementation artifacts folder, where the worktree stands.")
    args = parser.parse_args(argv)
    try:
        done = _run(args)
    except (
        GateWorktreeRefused,
        ucg_records.GitLayoutError,
        ucg_records.StateRootError,
        record_io.RecordError,
        OSError,
    ) as error:
        said = str(error).rstrip(".")
        print(
            f"UltraCode-Goal: gate_worktree.py {args.action} stopped: {said}. Once that is cleared, make the same call again.",
            file=sys.stderr,
        )
        return 1
    print(json.dumps(done, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
