#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""Launch a UCG run: put the checkout on the Epic branch, then record which Claude Code session and which `claude`
process the run is.

Usage, as one tool call of the session that runs the Epic, from inside the
repository a segment launch pinned (``preflight_check.py``):

    <start path> -I -S -B <skill-root>/scripts/run_launch.py --epic ID --profile <production|light> --mode <attended|headless> [--base BRANCH]

The session id comes from the handoff slot UCG's guard wrote for this very call
(``take_handoff`` in ``lib/ucg_records.py``), never from an argument or an
environment variable. With no slot the launch exits 1 with nothing on stdout
and nothing written. The refusal gives the ways out, then, in a line made to be
reported in public, what the launch saw: the platform, the Claude Code version,
the pid and the name of each process it walked, and the keys of the fresh
slots. It prints no command line.

With its slot, and holding the launch lock, so that two launches on one
repository run one after the other, it writes, in this order:

1. The Epic branch, whose name is the prefix the current segment's record holds
   (the default one where it holds none) and the Epic's id. Where the branch is
   absent, git creates it at the run's base and switches to it, and a creation
   entry with its name and tip goes into the segment's tip record, right after;
   where it exists and the checkout is on something else, git switches to it.
   Work nobody committed goes along, as git carries it. The run's base is the
   commit ``--base`` names; with none, the tip of the protected branch HEAD is
   on, else of the one protected branch the repository has. It is never the
   place HEAD sits on any other branch: where no base is known, the launch
   refuses and names ``--base``. git runs with the repository's own hooks. Where
   one fails after git made the branch, the branch keeps its entry, and the
   launch refuses with what the hook said: made again, it finds the branch.
2. One run-end entry in the run-history chain, ``<git common dir>/ucg/
   run-history.jsonl``, for each open run whose process is gone. A run is open
   while the chain holds its launch entry and no run-end entry. Its process is
   gone when no live process has the pid and the start time its launch entry
   holds; a reading that decides nothing leaves the run open. The reason is
   ``session-gone``, or ``record-lost`` where the run's record is missing,
   cannot be read, is malformed or differs from its launch entry. No open run
   refuses a launch.
3. This run's launch entry in the chain, which repeats the fields of the run
   record that say whose run it is (LAUNCH_FIELDS in ``lib/ucg_records.py``)
   and holds the pin digest. It comes before the record, so a launch cut off
   between the two leaves a run whose record is lost, which a later launch
   closes, and never a record the chain does not know.
4. The run record, ``runs/<run id>.json`` under the state root: the run id this
   script mints, the segment, the Epic, the session id, the process's pid and
   start time, the checkout it was launched in, the mode, the Claude Code
   version ``claude --version`` prints (null where it cannot be read) and the
   gate profile.

The mode is sticky within a segment: a session that a run record or a launch
entry of the segment names as headless, by its session id or by its process, is
recorded headless whatever mode it claims.

It prints one JSON object: ``run``, the run record; ``closed``, the id and the
reason of each run it closed; and ``epic_branch``, the Epic branch's ``name``
and ``tip`` and whether this launch ``created`` it. Exit 0 then, 1 on a
refusal, 2 on arguments it does not take. Stdlib only.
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
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

from lib import ids, launch_steps, pin_common, record_io, ucg_records
from lib.git_call import git_call
from lib.vocab import RUN_END_REASONS

PROFILES = ("production", "light")
ATTENDED, HEADLESS = "attended", "headless"
SESSION_GONE, RECORD_LOST = RUN_END_REASONS
# The prefix of an Epic branch's name where the segment's record holds none.
DEFAULT_EPIC_BRANCH_PREFIX = "ultracode/epic-"

_CHAIN_SCHEMA = 1
_VERSION = re.compile(r"\d+\.\d+\.\d+")
_VERSION_TIMEOUT = 30  # seconds
# The last 8.x release's runs need no handoff.
_WAY_BACK = "install the last 8.x release, `npx bmad-module-ultracode-goal@8 install`"


class LaunchRefused(Exception):
    """A launch that cannot go on: the message says what it could not read."""


def _epic_id(text: str) -> str:
    """`text` when a run id takes it as its Epic id."""
    try:
        ids.run_id(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from None
    return text


def _claude_code_version() -> str | None:
    """The version `claude --version` prints; None where it cannot be read."""
    try:
        done = subprocess.run(["claude", "--version"], capture_output=True, encoding="utf-8", errors="replace", timeout=_VERSION_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        return None
    found = _VERSION.search(done.stdout) if done.returncode == 0 else None
    return found.group() if found else None


def _refusal(missing: ucg_records.HandoffMissing, common_dir: Path, walk: ucg_records.ProcessWalk) -> str:
    """The refusal of a launch with no handoff slot: its ways out, then what it saw, in a line that holds ids and names
    alone and can go into a public report."""
    walked = ", ".join(f"{process.pid} {process.name}" for process in walk.chain) or "none"
    fresh = ", ".join(ucg_records.fresh_handoff_keys(common_dir)) or "none"
    return (
        f"UltraCode-Goal: {missing}\n"
        f"Where neither helps, report it at {native_windows.ISSUE_TRACKER} with the line below, and to go on meanwhile, "
        f"{_WAY_BACK}.\n"
        f"What the launch saw: platform {sys.platform}, Claude Code {_claude_code_version() or '(version unreadable)'}, "
        f"processes walked {walked}; keys of the fresh slots {fresh}."
    )


def _read_git(*words: str) -> str:
    """What the git read `words` prints in the working folder; empty where it fails."""
    done = git_call(["git", *words], cwd=None, write=False, encoding="utf-8", errors="surrogateescape")
    return done.stdout.strip() if done.returncode == 0 else ""


def _commit(name: str) -> str:
    """The commit `name` names; empty where it names none."""
    return _read_git("rev-parse", "--verify", "--quiet", f"{name}^{{commit}}")


def _base(branch: str, current: str, protected: list[str], named: str | None) -> str:
    """The commit the absent Epic branch `branch` starts at, the checkout being on the branch `current` (empty for
    none): the one `named` names, else the tip of the protected branch `current`, else of the one branch of `protected`
    the repository holds."""
    if named is not None:
        if commit := _commit(named):
            return commit
        raise LaunchRefused(f"--base {named} names no commit of this repository, so the Epic branch {branch} cannot start there")
    tips = {name: tip for name in protected if (tip := _commit(f"refs/heads/{name}"))}
    if current in tips:
        return tips[current]
    if len(tips) == 1:
        return next(iter(tips.values()))
    where = f"on {current}" if current else "on no branch"
    found = f"several of the protected branches ({', '.join(tips)})" if tips else f"none of the protected branches ({', '.join(protected)})"
    raise LaunchRefused(
        f"the Epic branch {branch} does not exist, HEAD is {where}, and this repository holds {found}, so where the branch "
        "starts is not known: add --base with the branch this Epic starts from"
    )


def _create(branch: str, base: str) -> subprocess.CompletedProcess:
    """Create `branch` at the commit `base` and switch to it."""
    return git_call(["git", "switch", "--create", branch, base], cwd=None, write=True, encoding="utf-8", errors="replace")


def _switch(branch: str) -> subprocess.CompletedProcess:
    """Switch to `branch`, which exists."""
    return git_call(["git", "switch", branch], cwd=None, write=True, encoding="utf-8", errors="replace")


def _on_epic_branch(common_dir: Path, segment: str, epic: str, named_base: str | None) -> dict:
    """Put the checkout on the Epic branch of `epic`, created at the run's base where it is absent, with its creation
    entry in the tip record of `segment`; its name, its tip and whether this created it."""
    values = launch_steps.recorded_workflow_values(common_dir, segment)
    prefix = values.get("epic_branch_prefix")
    branch = (prefix if isinstance(prefix, str) else DEFAULT_EPIC_BRANCH_PREFIX) + epic
    current = _read_git("symbolic-ref", "--quiet", "HEAD").removeprefix("refs/heads/")
    tip = _commit(f"refs/heads/{branch}")
    if tip and current == branch:
        return {"name": branch, "tip": tip, "created": False}
    if tip:
        created, done = False, _switch(branch)
    else:
        base = _base(branch, current, pin_common.recorded_protected_branches(values), named_base)
        record = ucg_records.record_path("tip-record", common_dir, segment_id=segment)
        created, done = True, _create(branch, base)
        # A hook that fails after git made the branch leaves the branch there.
        if tip := _commit(f"refs/heads/{branch}"):
            entry = {"entry": ucg_records.BRANCH_CREATION_ENTRY, "epic_branch": {"name": branch, "tip": tip}}
            record_io.append(record, {"schema": ucg_records.TIP_SCHEMA, **entry, "written_at": record_io.utc_time()})
    if done.returncode != 0:
        said = " ".join(done.stderr.split()) or f"it exited {done.returncode} and said nothing"
        raise LaunchRefused(f"git could not put this checkout on the Epic branch {branch}: {said}")
    return {"name": branch, "tip": tip, "created": created}


def _close_gone_runs(common_dir: Path, chain_file: Path, chain: list[dict]) -> list[dict]:
    """Append the run-end entry of each open run of `chain` whose process is gone; the id and the reason of each."""
    ended = {entry.get("run_id") for entry in chain if entry.get("entry") == ucg_records.RUN_END_ENTRY}
    closed = []
    for entry in chain:
        run_id = entry.get("run_id")
        if entry.get("entry") != ucg_records.RUN_LAUNCH_ENTRY or run_id in ended:
            continue
        if ucg_records.process_is_live(entry.get("pid"), entry.get("start_time")):
            continue
        stands = ucg_records.launched_record(common_dir, entry) is not None
        end = {"run_id": run_id, "reason": SESSION_GONE if stands else RECORD_LOST}
        written = {"entry": ucg_records.RUN_END_ENTRY, **end, "written_at": record_io.utc_time()}
        record_io.append(chain_file, {"schema": _CHAIN_SCHEMA, **written})
        closed.append(end)
    return closed


def _named_headless(runs: list[dict], segment: str, session_id: str, claude: ucg_records.Process) -> bool:
    """Whether one of `runs`, run records and launch entries, names this session as headless in the segment `segment`,
    by its session id or by its process."""
    return any(
        run.get("segment") == segment
        and run.get("mode") == HEADLESS
        and (run.get("session_id") == session_id or (run.get("pid"), run.get("start_time")) == (claude.pid, claude.start_time))
        for run in runs
    )


def new_run_id(epic: str, taken: set) -> str:
    """The id of a run of the Epic `epic` that starts now, a second later for as long as `taken` holds it."""
    moment = datetime.now(timezone.utc)
    while (minted := ids.run_id(epic, moment)) in taken:
        moment += timedelta(seconds=1)
    return minted


def _launch(args: argparse.Namespace, common_dir: Path, session_id: str, claude: ucg_records.Process) -> dict:
    """Put the checkout on the Epic branch, close the gone runs, then write this run's launch entry and its record, under
    the launch lock; what the launch prints."""
    version = _claude_code_version()
    chain_file = ucg_records.record_path("run-history", common_dir)
    with launch_steps.launch_lock(common_dir):
        segment, pin = pin_common.current_segment(common_dir), pin_common.read_pin(common_dir)
        if segment is None or pin is None:
            raise LaunchRefused(
                "this repository's current segment or its pin cannot be read: run preflight_check.py, whose segment launch "
                "writes both"
            )
        chain = launch_steps.read_log(chain_file, _CHAIN_SCHEMA)
        epic_branch = _on_epic_branch(common_dir, segment, args.epic, args.base)
        closed = _close_gone_runs(common_dir, chain_file, chain)
        runs = [*ucg_records.run_records(common_dir), *chain]
        record = {
            "schema": _CHAIN_SCHEMA,
            "run_id": new_run_id(args.epic, {run.get("run_id") for run in runs}),
            "segment": segment,
            "epic": args.epic,
            "session_id": session_id,
            "pid": claude.pid,
            "start_time": claude.start_time,
            "checkout": launch_steps.top_level(os.getcwd()),
            "mode": HEADLESS if _named_headless(runs, segment, session_id, claude) else args.mode,
            "claude_code_version": version,
            "gate_profile": args.profile,
            "written_at": record_io.utc_time(),
        }
        repeated = {name: record[name] for name in ucg_records.LAUNCH_FIELDS}
        digest = {pin_common.PIN_DIGEST_KEY: pin[pin_common.PIN_DIGEST_KEY]}
        launch = {"entry": ucg_records.RUN_LAUNCH_ENTRY, **repeated, **digest}
        record_io.append(chain_file, {"schema": _CHAIN_SCHEMA, **launch})
        ucg_records.write_run_record(common_dir, record)
    return {"run": record, "closed": closed, "epic_branch": epic_branch}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Launch a UCG run: put the checkout on the Epic branch, record the run's session and its claude process "
        "from the handoff slot of this call, and close each open run whose process is gone."
    )
    parser.add_argument("--epic", required=True, type=_epic_id, help="The id of the Epic the run works on.")
    parser.add_argument("--profile", required=True, choices=PROFILES, help="The gate profile the run was started with.")
    parser.add_argument(
        "--mode",
        required=True,
        choices=(ATTENDED, HEADLESS),
        help="How the run was started. A session the segment already records as headless stays headless.",
    )
    parser.add_argument(
        "--base",
        metavar="BRANCH",
        help="The branch an absent Epic branch starts from. Default: the protected branch HEAD is on, else the one "
        "protected branch the repository has.",
    )
    args = parser.parse_args(argv)
    try:
        common_dir = ucg_records.find_common_dir()
        walk = ucg_records.walk_to_claude()
        try:
            handoff = ucg_records.take_handoff(common_dir, walk)
        except ucg_records.HandoffMissing as missing:
            print(_refusal(missing, common_dir, walk), file=sys.stderr)
            return 1
        launched = _launch(args, common_dir, handoff.session_id, walk.ancestor)
    except (
        LaunchRefused,
        ucg_records.GitLayoutError,
        ucg_records.StateRootError,
        record_io.RecordError,
        OSError,
    ) as error:
        said = str(error).rstrip(".")
        print(f"UltraCode-Goal: run_launch.py could not launch the run: {said}. Then run the launch again.", file=sys.stderr)
        return 1
    print(json.dumps(launched, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
