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
list, or a link, stays as it is and refuses the call. A locked worktree refuses
it too, unless the lock is git's own: git holds one while it checks the files
out, and an ``add`` killed then leaves it. Such a worktree has no ``gate-start``
entry after its last removal, which an ``add`` that ended always leaves, and the
record tells the two apart, since git words its lock's reason in the caller's
language. An ``add`` still at work leaves the same state, so each call holds
``tip/gate-worktrees.lock`` from the removal to its entry: a second call waits
for the first, and the lock of a killed one is free. Where the worktree's own
``.git`` file is gone, git removes nothing, and the refusal names the folder to
delete by hand.

Each worktree made and each one taken away leaves one entry in
``tip/gate-worktrees.jsonl`` under the state root (``lib/ucg_records.py``),
appended once git is done:

- ``gate-start``: the story, the worktree's path and the whole id of the commit
  it measures. An add that fails leaves none. One whose git failed once the
  worktree was made is no failure: git ends with the code of the repository's
  own ``post-checkout`` hook, and one that needs an untracked tool fails in each
  fresh worktree. So where git failed and lists the worktree at that path,
  unlocked, on the commit and with a clean status, the gate starts.
- ``gate-worktree-removed``: the story and the path.

git runs with the repository's own hooks and settings where it makes or removes
the worktree (``lib/git_call.py``).

It prints one JSON object: ``worktree``, its path; ``removed``, whether one was
taken away; for ``add``, ``commit``; and, where that hook failed,
``hook_failed``, its words, which stand on stderr too. Exit 0 then, 1 on a
refusal, whose reason, git's own words among them, is on stderr, 2 on arguments
it does not take. Stdlib only.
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

from lib import launch_steps, record_io, ucg_records
from lib.git_call import git_call

WORKTREE_PREFIX = ".gate-worktree-"
GATE_START_ENTRY = "gate-start"
REMOVAL_ENTRY = "gate-worktree-removed"

_SCHEMA = 1
# Not the record's own lock, which each entry's append takes.
_LOCK = "gate-worktrees.lock"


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


def _listed(project_root: str, worktree: str) -> dict[str, str] | None:
    """What git lists of the worktree at `worktree`, the rest of each line by its first word; None where it lists none
    there."""
    done = git_call(["git", "worktree", "list", "--porcelain"], cwd=project_root, write=False, encoding="utf-8", errors="surrogateescape")
    if done.returncode != 0:
        raise GateWorktreeRefused(f"git cannot list the repository's worktrees: {_said(done)}")
    for entry in done.stdout.split("\n\n"):
        lines = entry.split("\n")
        if lines[0] == f"worktree {worktree}":
            return {name: rest for name, _, rest in (line.partition(" ") for line in lines)}
    return None


def _standing(project_root: str, worktree: str) -> dict[str, str] | None:
    """What git lists of the gate's worktree at `worktree`, its folder deleted by hand or not; None where none stands.
    Refuses a link and anything else git does not list, which is not the gate's to take away."""
    listed = _listed(project_root, worktree)
    if os.path.islink(worktree) or (os.path.lexists(worktree) and listed is None):
        raise GateWorktreeRefused(
            f"what stands at {worktree} is not a worktree of this repository, so it is not the gate's to take away. Look at "
            "it, and move or delete it by hand"
        )
    return listed


def _add_ended(record: Path, worktree: str) -> bool:
    """Whether the `add` that made the worktree at `worktree` ended: its gate-start entry stands after the last removal."""
    ours = [entry.get("entry") for entry in launch_steps.read_log(record, _SCHEMA) if entry.get("worktree") == worktree]
    return ours[-1:] == [GATE_START_ENTRY]


def _made_whole(project_root: str, worktree: str, commit: str) -> bool:
    """Whether git, which ended with an error, made the worktree at `worktree` on `commit` all the same."""
    listed = _listed(project_root, worktree)
    if listed is None or "locked" in listed or listed.get("HEAD") != commit:
        return False
    status = git_call(["git", "status", "--porcelain", "--untracked-files=normal"], cwd=worktree, write=False)
    return status.returncode == 0 and not status.stdout


def _append(record: Path, name: str, story: str, worktree: str, **more: str) -> None:
    entry = {"schema": _SCHEMA, "entry": name, "story": story, "worktree": worktree, **more, "written_at": record_io.utc_time()}
    record_io.append(record, entry)


def remove_worktree(project_root: str, record: Path, story: str, worktree: str) -> bool:
    """Take the gate's worktree at `worktree` away and record it; false where none stands."""
    listed = _standing(project_root, worktree)
    if listed is None:
        return False
    # Given twice, it takes a locked worktree too: one whose lock git itself left.
    again = ["--force"] if "locked" in listed and not _add_ended(record, worktree) else []
    done = git_call(
        ["git", "worktree", "remove", "--force", *again, worktree],
        cwd=project_root,
        write=True,
        encoding="utf-8",
        errors="replace",
    )
    if done.returncode != 0:
        said = f"git could not remove the worktree at {worktree}: {_said(done)}"
        if os.path.isdir(worktree) and not os.path.lexists(os.path.join(worktree, ".git")):
            said = f"{said.rstrip('.')}. Its .git file is gone, so delete the folder {worktree} by hand"
        raise GateWorktreeRefused(said)
    _append(record, REMOVAL_ENTRY, story, worktree)
    return True


def add_worktree(project_root: str, record: Path, story: str, worktree: str, commit: str) -> str:
    """Make the gate's worktree at `worktree`, on `commit` and on no branch, and record the gate's start; what git said
    where the repository's own hook failed once the worktree was made, empty where none did."""
    done = git_call(
        ["git", "worktree", "add", "--detach", worktree, commit],
        cwd=project_root,
        write=True,
        encoding="utf-8",
        errors="replace",
    )
    if done.returncode != 0 and not _made_whole(project_root, worktree, commit):
        raise GateWorktreeRefused(f"git could not make the worktree at {worktree}: {_said(done)}")
    _append(record, GATE_START_ENTRY, story, worktree, commit=commit)
    return _said(done) if done.returncode != 0 else ""


def _run(args: argparse.Namespace) -> dict:
    """Make or remove the worktree `args` name; what the script prints."""
    # git lists a worktree by its real path.
    worktree = os.path.join(os.path.realpath(args.impl_artifacts), WORKTREE_PREFIX + args.story)
    record = ucg_records.record_path("gate-worktrees", ucg_records.find_common_dir(args.project_root))
    commit = _commit(args.project_root, args.commit) if args.action == "add" else None
    record.parent.mkdir(parents=True, exist_ok=True)
    with record_io.held_lock(record.parent / _LOCK):
        removed = remove_worktree(args.project_root, record, args.story, worktree)
        if commit is None:
            return {"worktree": worktree, "removed": removed}
        hook_said = add_worktree(args.project_root, record, args.story, worktree, commit)
    return {"worktree": worktree, "commit": commit, "removed": removed, **({"hook_failed": hook_said} if hook_said else {})}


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
    if "hook_failed" in done:
        print(
            "UltraCode-Goal: gate_worktree.py add made the worktree and recorded the gate's start. The repository's own "
            f"post-checkout hook then failed there: {done['hook_failed']}",
            file=sys.stderr,
        )
    print(json.dumps(done, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
