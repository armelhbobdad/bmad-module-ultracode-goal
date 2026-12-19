#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""Launch a UCG run, or end it. A launch puts the checkout on the Epic branch, then records which Claude Code session
and which `claude` process the run is.

Usage, as one tool call of the session that runs the Epic, from inside the
repository a segment launch pinned (``preflight_check.py``):

    <start path> -I -S -B <skill-root>/scripts/run_launch.py --epic ID --profile <production|light> --mode <attended|headless> [--base BRANCH]
    <start path> -I -S -B <skill-root>/scripts/run_launch.py --end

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
2. The closing entry and the run-end entry of each open run whose process is
   gone. The run-end entry goes into the run-history chain, ``<git common
   dir>/ucg/run-history.jsonl``. A run is open while the chain holds its launch
   entry and no run-end entry. Its process is gone when no live process has the
   pid and the start time its launch entry holds; a reading that decides
   nothing leaves the run open. The reason is ``session-gone``, or
   ``record-lost`` where the run's record is missing, cannot be read, is
   malformed or differs from its launch entry. The closing entry is the one
   ``--end`` writes (below), in the tip record of the segment the run's last
   story was started in, whose gated stories that story is one of, and read from
   that segment's folders. Its outcome is read before step 1, which can move
   the checkout off the branch that holds the story's gate files. No open run
   refuses a launch: where the run's entries cannot be read, the launch says so
   on stderr, writes the run-end entry alone and goes on.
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
refusal, 2 on arguments it does not take.

``--end`` takes no other argument and ends the run of the session that makes
the call: the one ``run_of`` (``lib/ucg_records.py``) names, the latest launched
of several, where it is open. Holding the launch lock too, it writes, in this
order:

1. A closing entry in the current segment's tip record, with the outcome of the
   last story the run started: the one a story start would record for it now
   (``story_outcome`` in ``preflight_check.py``), read from the story's gate
   files under the gate profile the run record holds, in the folders the segment
   record holds, and ``unreadable``, with its reasons, where they give none.
   Folders named from the project root lie in the checkout the run was launched
   in. A run that started no story leaves no closing entry.
2. The run-end entry, with no reason. It comes last, so an end cut off between
   the two leaves the run open, and the same call made again ends it.

It prints one JSON object: ``ended``, the id of the run it ended;
``story_outcome``, as the closing entry holds it; and ``way_out``, the way out
of the run rules, which the end of a run does not lift. Exit 0. From a session
with no open run it changes nothing, prints the first two as null and exits 0:
outside a repository, on one no launch has pinned, after the run's end, and
where the run's record is lost, which a later launch closes. With no slot it
cannot tell its session, so it exits 1 while any run of the repository is open,
as it does where a record it needs cannot be read, with nothing written. Stdlib
only.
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
from typing import NamedTuple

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
# What `--end` prints of the run rules, whether it ended a run or found none to end.
WAY_OUT = (
    "The run rules stay on the session of a run after the run has ended, until its Epic is closed. For any other work, "
    "start a new Claude Code session: quit this one and start `claude` again. `/clear` keeps this session's process, and "
    "`--resume` and `--continue` keep its session id, so none of them leaves the rules."
)


class LaunchRefused(Exception):
    """A launch, or the end of a run, that cannot go on: the message says what it could not read."""


class _Closing(NamedTuple):
    """What the closing entry of a run holds, and where it goes: the segment whose tip record takes it, and the outcome
    of the last story the run started."""

    segment: str
    outcome: dict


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


def _open_runs(chain: list[dict]) -> list[dict]:
    """The launch entry of each run `chain` holds no run-end entry of, in order."""
    ended = {entry.get("run_id") for entry in chain if entry.get("entry") == ucg_records.RUN_END_ENTRY}
    return [entry for entry in chain if entry.get("entry") == ucg_records.RUN_LAUNCH_ENTRY and entry.get("run_id") not in ended]


def _project_root(common_dir: Path, segment: str, checkout: str) -> Path:
    """The project root of a run launched in `checkout`: the folder that lies there where the project UCG armed for
    the segment `segment` lies in its own checkout, the top in most projects."""
    entries = pin_common.segment_entries(common_dir, segment) or ()
    armed = [entry[launch_steps.ARMED_CHECKOUT_KEY] for entry in entries if isinstance(entry.get(launch_steps.ARMED_CHECKOUT_KEY), str)]
    try:
        return Path(checkout, os.path.relpath(armed[-1], launch_steps.top_level(armed[-1])))
    except (IndexError, StopIteration):  # no arming on record, or of a checkout that is gone
        return Path(checkout)


def _recomputed(common_dir: Path, segment: str, record: dict | None, story: str) -> dict:
    """The outcome of `story`, the last one the run of `record` started (None for a run whose record is lost), as a
    story start records the one before it: from the folders the record of the segment `segment` holds, under the
    run's own gate profile. `unreadable`, never a gate's verdict, where it cannot be had."""
    if record is None:
        reason = "the run's record is lost, and with it the gate profile and the checkout the run had"
    elif not isinstance(record.get("checkout"), str):
        reason = "the run record names no checkout"
    else:
        import preflight_check  # noqa: PLC0415  (sibling script, path set above)

        try:
            root = _project_root(common_dir, segment, record["checkout"])
            return preflight_check.story_outcome(root, common_dir, segment, record, story)
        except (record_io.RecordError, OSError) as error:
            reason = str(error)
    return {"story": story, "outcome": ucg_records.UNREADABLE, "reasons": [reason]}


def _closing(common_dir: Path, launch: dict, record: dict | None, segment: str | None = None) -> _Closing | None:
    """The closing of the run the launch entry `launch` opened, whose record is `record` (None where it is lost), in
    the segment `segment`, or in the one the run's last story was started in when None; None where it started none."""
    started = [entry for entry in ucg_records.run_entries(common_dir, launch) if entry.get("entry") == ucg_records.STORY_START_ENTRY]
    if not started:
        return None
    segment = segment or started[-1]["segment"]
    return _Closing(segment, _recomputed(common_dir, segment, record, started[-1]["story"]))


def _write_end(common_dir: Path, chain_file: Path, end: dict, closing: _Closing | None) -> None:
    """Append the closing entry `closing` of the run `end` names, where it has one, then its run-end entry, which holds
    `end`."""
    if closing is not None:
        held = {"run_id": end["run_id"], ucg_records.STORY_OUTCOME: closing.outcome}
        entry = {"entry": ucg_records.CLOSING_ENTRY, **held, "written_at": record_io.utc_time()}
        tip = ucg_records.record_path("tip-record", common_dir, segment_id=closing.segment)
        record_io.append(tip, {"schema": ucg_records.TIP_SCHEMA, **entry})
    written = {"entry": ucg_records.RUN_END_ENTRY, **end, "written_at": record_io.utc_time()}
    record_io.append(chain_file, {"schema": _CHAIN_SCHEMA, **written})


def _gone_runs(common_dir: Path, chain: list[dict]) -> list[tuple[dict, _Closing | None, str | None]]:
    """Each open run of `chain` whose process is gone: its id and the reason of its end, its closing, and why that
    cannot be read, None where it can."""
    gone = []
    for launch in _open_runs(chain):
        if ucg_records.process_is_live(launch.get("pid"), launch.get("start_time")):
            continue
        record = ucg_records.launched_record(common_dir, launch)
        closing, problem = None, None
        try:
            closing = _closing(common_dir, launch, record)
        except Exception as error:  # noqa: BLE001  (whatever an earlier run left, the launch goes on)
            problem = str(error)
        gone.append(({"run_id": launch.get("run_id"), "reason": RECORD_LOST if record is None else SESSION_GONE}, closing, problem))
    return gone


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
    """Put the checkout on the Epic branch, close the gone runs, whose last stories were read before the checkout moved,
    then write this run's launch entry and its record, under the launch lock; what the launch prints."""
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
        gone = _gone_runs(common_dir, chain)
        epic_branch = _on_epic_branch(common_dir, segment, args.epic, args.base)
        for end, closing, problem in gone:
            _write_end(common_dir, chain_file, end, closing)
            if problem is not None:
                print(
                    f"UltraCode-Goal: the run {end['run_id']}, whose process is gone, is closed with no closing entry, since the "
                    f"last story it started cannot be read: {problem}",
                    file=sys.stderr,
                )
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
    return {"run": record, "closed": [end for end, *_ in gone], "epic_branch": epic_branch}


def _end() -> dict:
    """End the open run of the session this call comes from, under the launch lock; what `--end` prints. Nothing is
    written where the session has none. Raises HandoffMissing where the session cannot be told while a run is open."""
    told = {"ended": None, ucg_records.STORY_OUTCOME: None, "way_out": WAY_OUT}
    here = Path(os.path.realpath(os.getcwd()))
    if not any(os.path.lexists(folder / ".git") for folder in (here, *here.parents)):
        return told
    common_dir = ucg_records.find_common_dir()
    chain_file = ucg_records.record_path("run-history", common_dir)
    walk = ucg_records.walk_to_claude()
    try:
        handoff = ucg_records.take_handoff(common_dir, walk)
    except ucg_records.HandoffMissing:
        if _open_runs(launch_steps.read_log(chain_file, _CHAIN_SCHEMA)):
            raise
        return told
    with launch_steps.launch_lock(common_dir):
        still_open = {launch.get("run_id") for launch in _open_runs(launch_steps.read_log(chain_file, _CHAIN_SCHEMA))}
        run = ucg_records.run_of(common_dir, {"session_id": handoff.session_id}, walk.ancestor)
        if run is None or run["run_id"] not in still_open:
            return told
        closing = _closing(common_dir, run, run, pin_common.current_segment(common_dir))
        _write_end(common_dir, chain_file, {"run_id": run["run_id"]}, closing)
    return {**told, "ended": run["run_id"], ucg_records.STORY_OUTCOME: closing and closing.outcome}


def _run_end() -> int:
    """`--end`, with its refusals; the exit code."""
    left = "A run left open stays so until its `claude` process is gone: a later launch closes it then."
    try:
        ended = _end()
    except ucg_records.HandoffMissing as missing:
        print(f"UltraCode-Goal: run_launch.py could not end the run: {missing}\n{left}", file=sys.stderr)
        return 1
    except (ucg_records.GitLayoutError, ucg_records.StateRootError, record_io.RecordError, OSError) as error:
        said = str(error).rstrip(".")
        print(f"UltraCode-Goal: run_launch.py could not end the run: {said}. Then make the same call again. {left}", file=sys.stderr)
        return 1
    print(json.dumps(ended, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Launch a UCG run: put the checkout on the Epic branch, record the run's session and its claude process "
        "from the handoff slot of this call, and close each open run whose process is gone. A launch needs --epic, --profile "
        "and --mode. With --end, end the run of this session instead."
    )
    parser.add_argument("--epic", type=_epic_id, help="The id of the Epic the run works on.")
    parser.add_argument("--profile", choices=PROFILES, help="The gate profile the run was started with.")
    parser.add_argument(
        "--mode",
        choices=(ATTENDED, HEADLESS),
        help="How the run was started. A session the segment already records as headless stays headless.",
    )
    parser.add_argument(
        "--base",
        metavar="BRANCH",
        help="The branch an absent Epic branch starts from. Default: the protected branch HEAD is on, else the one "
        "protected branch the repository has.",
    )
    parser.add_argument(
        "--end",
        action="store_true",
        help="End the open run of the session this call comes from, and record the outcome of its last story. Takes no other "
        "option. A session with no open run changes nothing.",
    )
    args = parser.parse_args(argv)
    needed = {"--epic": args.epic, "--profile": args.profile, "--mode": args.mode}
    if args.end:
        given = [option for option, value in {**needed, "--base": args.base}.items() if value is not None]
        if given:
            parser.error(f"--end takes no other option, and this call gives {', '.join(given)}")
        return _run_end()
    if missing_options := [option for option, value in needed.items() if value is None]:
        parser.error(f"the following arguments are required: {', '.join(missing_options)}")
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
