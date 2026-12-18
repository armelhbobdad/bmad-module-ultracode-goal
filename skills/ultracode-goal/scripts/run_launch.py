#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""Launch a UCG run: record which Claude Code session and which `claude` process it is.

Usage, as one tool call of the session that runs the Epic, from inside the
repository a segment launch pinned (``preflight_check.py``):

    <start path> -I -S -B <skill-root>/scripts/run_launch.py --epic ID --profile <production|light> --mode <attended|headless>

The session id comes from the handoff slot UCG's guard wrote for this very call
(``take_handoff`` in ``lib/ucg_records.py``), never from an argument or an
environment variable. With no slot the launch exits 1 with nothing on stdout
and nothing written. The refusal gives the ways out, then, in a line made to be
reported in public, what the launch saw: the platform, the Claude Code version,
the pid and the name of each process it walked, and the keys of the fresh
slots. It prints no command line.

With its slot, and holding the launch lock, so that two launches on one
repository run one after the other, it writes, in this order:

1. One run-end entry in the run-history chain, ``<git common dir>/ucg/
   run-history.jsonl``, for each open run whose process is gone. A run is open
   while the chain holds its launch entry and no run-end entry. Its process is
   gone when no live process has the pid and the start time its launch entry
   holds; a reading that decides nothing leaves the run open. The reason is
   ``session-gone``, or ``record-lost`` where the run's record is missing,
   cannot be read or differs from its launch entry. No open run refuses a
   launch.
2. This run's launch entry in the chain, which repeats the fields of the run
   record that say whose run it is (_LAUNCH_FIELDS) and holds the pin digest.
   It comes before the record, so a launch cut off between the two leaves a
   run whose record is lost, which a later launch closes, and never a record
   the chain does not know.
3. The run record, ``runs/<run id>.json`` under the state root: the run id this
   script mints, the segment, the Epic, the session id, the process's pid and
   start time, the checkout it was launched in, the mode, the Claude Code
   version ``claude --version`` prints (null where it cannot be read) and the
   gate profile.

The mode is sticky within a segment: a session that a run record or a launch
entry of the segment names as headless, by its session id or by its process, is
recorded headless whatever mode it claims.

It prints one JSON object: ``run``, the run record, and ``closed``, the id and
the reason of each run it closed. Exit 0 then, 1 on a refusal, 2 on arguments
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
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

from lib import ids, launch_steps, pin_common, record_io, ucg_records
from lib.vocab import RUN_END_REASONS

PROFILES = ("production", "light")
ATTENDED, HEADLESS = "attended", "headless"
SESSION_GONE, RECORD_LOST = RUN_END_REASONS

_CHAIN_SCHEMA = 1
_LAUNCH_ENTRY = "run-launch"
_END_ENTRY = "run-end"
# The fields of a run record its launch entry repeats: a record that differs from its entry in one of them is lost.
_LAUNCH_FIELDS = ("run_id", "segment", "session_id", "pid", "start_time", "mode", "written_at")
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


def _close_gone_runs(common_dir: Path, chain_file: Path, chain: list[dict]) -> list[dict]:
    """Append the run-end entry of each open run of `chain` whose process is gone; the id and the reason of each."""
    ended = {entry.get("run_id") for entry in chain if entry.get("entry") == _END_ENTRY}
    closed = []
    for entry in chain:
        run_id = entry.get("run_id")
        if entry.get("entry") != _LAUNCH_ENTRY or run_id in ended:
            continue
        if ucg_records.process_is_live(entry.get("pid"), entry.get("start_time")):
            continue
        record = ucg_records.read_run_record(common_dir, run_id) or {}
        stands = all(record.get(name) == entry.get(name) for name in _LAUNCH_FIELDS)
        end = {"run_id": run_id, "reason": SESSION_GONE if stands else RECORD_LOST}
        record_io.append(chain_file, {"schema": _CHAIN_SCHEMA, "entry": _END_ENTRY, **end, "written_at": record_io.utc_time()})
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
    """Close the gone runs, then write this run's launch entry and its record, under the launch lock; what the launch
    prints."""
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
        repeated = {name: record[name] for name in _LAUNCH_FIELDS}
        digest = {pin_common.PIN_DIGEST_KEY: pin[pin_common.PIN_DIGEST_KEY]}
        record_io.append(chain_file, {"schema": _CHAIN_SCHEMA, "entry": _LAUNCH_ENTRY, **repeated, **digest})
        ucg_records.write_run_record(common_dir, record)
    return {"run": record, "closed": closed}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Launch a UCG run: record its session and its claude process from the handoff slot of this call, and "
        "close each open run whose process is gone."
    )
    parser.add_argument("--epic", required=True, type=_epic_id, help="The id of the Epic the run works on.")
    parser.add_argument("--profile", required=True, choices=PROFILES, help="The gate profile the run was started with.")
    parser.add_argument(
        "--mode",
        required=True,
        choices=(ATTENDED, HEADLESS),
        help="How the run was started. A session the segment already records as headless stays headless.",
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
