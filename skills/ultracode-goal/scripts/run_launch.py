#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""Launch a UCG run, or end it and close its Epic. A launch puts the checkout on the Epic branch, then records which
Claude Code session and which `claude` process the run is.

Usage, as one tool call of the session that runs the Epic, from inside the
repository a segment launch pinned (``preflight_check.py``):

    <start path> -I -S -B <skill-root>/scripts/run_launch.py --epic ID --profile <production|light> --mode <attended|headless> [--base BRANCH]
    <start path> -I -S -B <skill-root>/scripts/run_launch.py --end [--epic-close]

The session id comes from the handoff slot UCG's guard wrote for this very call
(``take_handoff`` in ``lib/ucg_records.py``), never from an argument or an
environment variable. With no slot the launch exits 1 with nothing on stdout
and nothing written. Where UCG's hooks are not armed in this checkout in the
kernel start form, as ``--assert-armed`` of ``preflight_check.py`` reads them, the
refusal says so first, with the command that arms them again, or with the
checkout a launch armed where none armed this one, but none that has a live run of
another Epic: where no other is left, it names a separate clone. Where the two local
settings files of a linked worktree hold different commands of UCG's, it says so
first, with the way out of that. Then it gives the ways out,
and, in a line made to be reported in public, what the launch saw: the platform,
the Claude Code version, the pid and the name of each process it walked (what
``shown_processes`` in ``lib/ucg_records.py`` shows of a name a process gave
itself), and the keys of the fresh slots. It prints no command line.

With its slot, and holding the launch lock, so that two launches on one
repository run one after the other, it refuses first where another session's run
of another Epic is live in this checkout (``find_live_run`` in
``lib/ucg_records.py`` says which run is): it would switch that run's checkout to
its own branch and take the work nobody committed along. It exits 1 with nothing
written, and names that run and the two ways on: a folder of its own for this Epic,
or this one once that run has ended (``live_run_words`` there). A run it cannot tell
to be such a one refuses nothing: a launch that goes on names it in a line on stderr.
Then the launch writes, in this order:

1. The Epic branch, whose name is the prefix the current segment's record holds
   (the default one where it holds none) and the Epic's id. Where the branch is
   absent, git creates it at the run's base and switches to it, and a creation
   entry with its name and tip goes into the segment's tip record, right after;
   where it exists and the checkout is on something else, git switches to it.
   Work nobody committed goes along, as git carries it. The run's base is the
   commit ``--base`` names; with none, the tip of the protected branch HEAD is
   on, else of the one protected branch the repository has. It is never the
   place HEAD sits on any other branch: where no base is known, the launch
   refuses and names ``--base``. Where HEAD was on no branch, the launch prints
   git's own words on stderr, which name the commits no branch holds and the
   command that keeps them. A submodule checked out at the pointer of the commit
   left moves to the one the branch records (``git submodule update --checkout
   --no-fetch``), since the next commit on the branch would record the old one;
   where it does not hold that commit, or holds changes to tracked files or an
   untracked file where that commit adds one, the launch refuses before the
   switch, with the way out. A submodule inside it stays where it stands, and is
   no such change. One the operator moved stays, and so does one that is not
   checked out or that the branch does not have. Where the submodule stands at
   another commit after git's move, whatever git's exit code, the launch
   refuses: git reports success for one its configuration does not name, and
   leaves it. Made again on the Epic branch, the launch refuses where HEAD's
   last move left a submodule behind, until it is moved or its pointer is
   committed by hand. It sees that last move alone: after a commit or a stash in
   between, it passes over the submodule. git runs with the repository's own
   hooks.
   Where one fails after git made the branch, the branch keeps its entry, and
   the launch refuses with what the hook said: made again, it finds the branch.
   Where the tip record is lost (``tip_record`` in ``lib/launch_steps.py``) or
   closed to writes, the launch refuses before git makes the branch, and names
   the tip ruling in ``/ucg-resolve`` or the file's rights; where the entry then cannot be written all the same,
   the branch stands with none, and the refusal names the branch and its tip.
2. The closing entry and the run-end entry of each open run whose process is
   gone. The run-end entry goes into the run-history chain, ``<git common
   dir>/ucg/run-history.jsonl``. A run is open while the chain holds its launch
   entry and no run-end entry. Its process is gone when no live process has the
   pid and the start time of the latest one the run is known to have, which its
   latest story start records, since a session resumed in a new process goes on
   there, and else its launch entry (``latest_process`` in
   ``lib/ucg_records.py``); a reading that decides
   nothing leaves the run open. The reason is ``session-gone``, or
   ``record-lost`` where the run's record is missing, cannot be read or is
   malformed, or ``record-changed`` where it reads and differs from its launch
   entry. An open run whose record is lost or changed
   and whose latest process is the one that launches now is closed too: a launch
   cut off before its record left it, or its record was lost since. The closing
   entry is the one
   ``--end`` writes (below), with the reason of the end beside the outcome: the
   run's session, resumed in another process, may still be going on, and its own
   ``--end`` then takes the closing entry as none. No story start opens such a run
   again: it stops, and has that session launch again (``preflight_check.py``).
   Its outcome is read before step 1, which can move
   the checkout off the branch that holds the story's gate files. No run whose
   process is gone refuses a launch: where its entries cannot be read, the launch
   says so on stderr, writes the run-end entry alone and goes on.
3. This run's launch entry in the chain, which repeats the fields of the run
   record that say whose run it is and those its stories' outcomes are read by,
   its Epic, its checkout and its gate profile (LAUNCH_FIELDS in
   ``lib/ucg_records.py``), and holds the pin digest. It comes before the
   record, so a launch cut off
   between the two leaves a run whose record is lost, which a later launch
   closes, and never a record the chain does not know. Where the record cannot
   be written, the launch appends the run-end entry of its own run, reason
   ``record-lost``, before it refuses; where that cannot be written either, the
   refusal names the launch entry left open.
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

An open run whose latest process a reading does not decide stays open here. The segment
launch that consumes a boundary declaration ends it (``preflight_check.py``),
through ``undecidable_runs`` and ``end_undecidable_runs`` below, where a launch
completed before it: the same two entries, with the same reasons.

``--end`` takes no argument of a launch and ends the run of the session that
makes the call: the one ``run_of`` (``lib/ucg_records.py``) names, the latest launched
of several, where it has not ended for that session (``run_ended`` there): a run
whose resumed session finds it closed by another session's launch, as one whose
process is gone, is still the session's to end. Holding the launch lock too, it
writes, in this order:

1. A closing entry in the tip record of the segment the run's last story was
   started in, whose gated stories that story is one of, with the outcome of
   that story: the one a story start would record for it now (``story_outcome`` in
   ``preflight_check.py``), read from the story's gate files under the gate
   profile the run record holds, in the folders that segment's record holds, at
   their place in the checkout the run was launched in, and ``unreadable``, with
   its reasons, where they give none. A start that a record that did not read
   stopped is passed over: the story
   before it is the run's last. A run that started no story leaves no closing entry.
2. The run-end entry, with no reason. It comes last, so an end cut off between
   the two leaves the run open, and the same call made again ends it.

It prints one JSON object: ``ended``, the id of the run it ended;
``story_outcome``, as the closing entry holds it; and ``way_out``, the way out
of the run rules, which the end of a run does not lift. Exit 0. From a session
with no open run it changes nothing, prints the first two as null and exits 0:
outside a repository, on one no launch has pinned, after the run's own end, and
where the run's record is lost, which a later launch closes. With no slot it
cannot tell its session, so it exits 1 while any run of the repository is open,
as it does where a record it needs cannot be read, with nothing written.

``--end --epic-close`` ends the run so, and then closes its Epic: it appends the
Epic-close record to ``logs/epic-close.jsonl`` under the state root, which lifts
the run rules from the sessions of the Epic's runs launched before it. The record
also explains, to every later story start, a move of the Epic's branch or that it is
gone, until the Epic is taken up again (``preflight_check.py``). No other
code writes that record. The close is refused, the run ended all the same, where
one of these holds:

- The pin library reads the repository's pin as broken (``opt_in_state`` in
  ``lib/pin_common.py``). The refusal names the files at fault and the ways out that
  work as things stand (``damaged_pin`` in ``lib/launch_steps.py``): those files put
  back as they were, or a broken-state ruling in ``/ucg-resolve`` and the new segment
  its launch opens, or the launch that is due alone; then the same call is made again,
  in the same session.
- The Epic's roll-up does not pass: ``gate_eval.py --rollup``, started as a process
  of its own on the folders the current segment's record holds, at their place in
  the checkout the run was launched in, under the run's gate profile, answers
  neither ``advance`` nor ``defer``, or gives no answer.
- The latest remediation commit of the Epic branch (``remediation_commit.py``) has no
  start of a story of the Epic after it, in its segment or a later one, so no gate
  judged what it changed. The ways out are to run a story on the branch, or to
  revert the commit by hand. The commits that wait for a start refuse nothing once
  each path they changed is on the branch as it was before the first of them.
  Short of that, each one whose own paths are there as they were before it refuses
  nothing, and the refusal names the rest.
- A record the close reads or writes cannot be read or written.

It prints a fourth key, ``epic_close``: the ``epic``, whether it is ``closed``, each
reason it is ``refused`` for, the ``rollup`` (its verdict, the gate status it read and
its reasons), all the ``remediation_commits`` of the Epic branch with their paths,
under ``remediation_commits_not_known`` one line for each segment of the Epic whose tip
record a tip ruling wrote anew, since which of them the lost record held is not known,
the ``step_log_entries`` since the last pin, and the ``breaks_and_rearms``: every pin
break and re-arm (``break_and_rearm_listing`` in ``lib/segment_summary.py``) of each
segment a run of the Epic was launched in or a story of the Epic was started in, and
of the current one, in order. A list that cannot be read is null: ``breaks_and_rearms``
is where the tip record of any segment does not read, which refuses the close as
above. A segment record or a pin-history copy that does not read is an item of that
list that says so, and as one refuses nothing: the pin library reads the pin of such
a copy as broken, which refuses the close as above.
``way_out`` says so where the close lifted the rules from the session. Exit 1 where
the close is refused, each reason on stderr too. Made again in the same session,
the call judges an Epic that is not closed yet once more, whether or not its run
has ended, and writes nothing where the Epic is closed. In a session with no run
``epic_close`` is null and the exit code 0, but where the pin library reads the pin as
broken, or cannot read it: the close is refused there, its ``epic`` null, no run is
ended, and the exit code is 1. Stdlib only.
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

from lib import ids, launch_steps, pin_common, record_io, segment_summary, settings_layers, ucg_records
from lib.git_call import git_call
from lib.vocab import RUN_END_REASONS

PROFILES = ("production", "light")
# The verdicts of the Epic's roll-up that pass it, and the time its process has.
_ROLLUP_PASSES = ("advance", "defer")
_ROLLUP_TIMEOUT = 300  # seconds
ATTENDED, HEADLESS = "attended", "headless"
_, RECORD_LOST, RECORD_CHANGED = RUN_END_REASONS

_CHAIN_SCHEMA = 1
_VERSION = re.compile(r"\d+\.\d+\.\d+")
_VERSION_TIMEOUT = 30  # seconds
# The last 8.x release's runs need no handoff.
_WAY_BACK = "install the last 8.x release, `npx bmad-module-ultracode-goal@8 install`"
# What `--end` prints of the run rules, whether it ended a run or found none to end.
WAY_OUT = (
    "The run rules stay on the session of a run after the run has ended, until its Epic is closed. For any other work, "
    "start a new Claude Code session: quit this one and start `claude` again. `/clear` keeps this session's process, and "
    "`--resume` and `--continue` keep its session id, so neither a cleared nor a resumed session is a new one."
)
# What it prints there once the close of an Epic lifted them.
RULES_LIFTED = "The Epic is closed, and the run rules no longer apply to this session."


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


def _is_taken(common_dir: Path, top: str | os.PathLike, epic: str, claude: ucg_records.Process | None) -> bool:
    """Whether the checkout whose top is `top` has a live run of another Epic than `epic` (ucg_records.find_live_run); not
    where the run-history chain does not read."""
    try:
        chain = launch_steps.read_log(ucg_records.record_path("run-history", common_dir), _CHAIN_SCHEMA)
    except (record_io.RecordError, OSError):  # the launch itself refuses such a chain
        return False
    return ucg_records.find_live_run(common_dir, chain, epic, os.path.realpath(top), claude)[0] is not None


def _hooks_not_armed(common_dir: Path, epic: str, base: str | None, claude: ucg_records.Process | None) -> str:
    """The line the refusal of a launch of the Epic `epic` with no slot starts with where UCG's hooks are not armed in this
    checkout as a launch arms them, in the kernel start form, so that no guard wrote a slot: read as `--assert-armed` reads
    them, in the local settings files Claude Code reads here, each of them named, with the way out; and where the two files
    of a linked worktree hold different hook commands, that and its way out (settings_layers.two_guards). Empty where they
    are armed and there is one guard, and on a repository no launch pinned.

    The line on hooks that are not armed names no checkout that has a live run of another Epic, neither as the way out nor by
    a settings file there; `claude` is the process that launches, None where it is not known. Where this checkout has one, it
    names the armed checkouts that have none, and where none of those is left, a separate clone, `base` being what `--base`
    names."""
    import preflight_check  # noqa: PLC0415  (sibling script, path set above)

    if not pin_common.has_pin(common_dir):
        return ""
    checkout = launch_steps.top_level(os.getcwd())
    root = launch_steps.project_root_of(common_dir, str(pin_common.current_segment(common_dir)), checkout)
    hooks, files = preflight_check._assert_hooks(root), settings_layers.local_files(root)
    guards = settings_layers.two_guards(files)
    if hooks["kernel_form"] and hooks["commands_start_scripts"]:
        return f"UltraCode-Goal: {guards}\n" if guards else ""

    def taken(folder: str | os.PathLike) -> bool:
        return _is_taken(common_dir, ucg_records.checkout_top(str(folder), None), epic, claude)

    here = os.path.realpath(root)
    named = {os.path.realpath(armed) for armed in launch_steps._recorded(common_dir, launch_steps.ARMED_CHECKOUT_KEY)}
    armed = sorted(folder for folder in named if os.path.isdir(folder))
    looked_in = [path for path in files.files if not taken(path.parents[len(Path(pin_common.LOCAL_SETTINGS).parts) - 1])]
    if len(looked_in) < len(files.files):
        guards = ""  # it names both files; the refusal after a re-arm says it again
    said = (
        f"UltraCode-Goal: {guards}{' ' if guards else ''}UCG's hooks are not armed in "
        f"{' or in '.join(map(os.path.realpath, looked_in)) or 'this checkout'} in the form a segment launch arms them in, so no "
        "guard wrote a handoff slot for this launch. The way out: "
    )
    if taken(root) or (armed and not {here, os.path.realpath(files.root)} & set(armed)):
        if left := [folder for folder in armed if not taken(folder)]:
            return f"{said}start Claude Code and the run in {', or in '.join(left)}, the checkout a segment launch armed.\n"
        why = "each checkout a segment launch armed has a live run of another Epic"
        return f"{said}run Epic {epic} {ucg_records.separate_clone(why, base)}\n"
    rearm = f"uv run --no-config {start_check.quoted(launch_steps.SKILL_ROOT)}/scripts/{start_check.REARM}"
    checkout_named = "that checkout" if len(files.files) == 1 else here
    return f"{said}rearm.py, typed in {checkout_named} in a terminal outside the session, `{rearm}`, which arms them again.\n"


def _refusal(
    missing: ucg_records.HandoffMissing, common_dir: Path, walk: ucg_records.ProcessWalk, epic: str, base: str | None
) -> str:
    """The refusal of a launch of the Epic `epic`, on the base `--base` names, with no handoff slot: the hooks first where
    they are not armed here, its ways out, then what it saw, in a line that holds ids and names alone and can go into a
    public report. That line alone names the processes walked."""
    fresh = ", ".join(ucg_records.fresh_handoff_keys(common_dir)) or "none"
    return (
        f"{_hooks_not_armed(common_dir, epic, base, walk.ancestor)}UltraCode-Goal: {str(missing).replace(missing.walked, '')}\n"
        f"Where neither helps, report it at {native_windows.ISSUE_TRACKER} with the line below, once you have read it, and "
        f"to go on meanwhile, {_WAY_BACK}.\n"
        f"What the launch saw: platform {sys.platform}, Claude Code {_claude_code_version() or '(version unreadable)'}, "
        f"processes walked {ucg_records.shown_processes(walk.chain)}; keys of the fresh slots {fresh}."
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
        return _named_base(branch, named)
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


def _named_base(branch: str, named: str) -> str:
    """The commit `named`, what `--base` holds, names for the Epic branch `branch`."""
    if commit := _commit(named):
        return commit
    raise LaunchRefused(f"--base {named} names no commit of this repository, so the Epic branch {branch} cannot start there")


def _create(branch: str, base: str) -> subprocess.CompletedProcess:
    """Create `branch` at the commit `base` and switch to it."""
    return git_call(["git", "switch", "--create", branch, base], cwd=None, write=True, encoding="utf-8", errors="replace")


def _switch(branch: str) -> subprocess.CompletedProcess:
    """Switch to `branch`, which exists."""
    return git_call(["git", "switch", branch], cwd=None, write=True, encoding="utf-8", errors="replace")


class _Submodule(NamedTuple):
    """A submodule the switch to the Epic branch leaves behind: its path below the top of the checkout, the folder it is
    checked out in, and the commit the branch records for it."""

    path: str
    folder: str
    target: str


def _pointers(commit: str) -> dict[str, str]:
    """The commit `commit` records for each submodule, by the submodule's path from the top; none where it is empty."""
    listed = _read_git("ls-tree", "-r", "-z", "--full-tree", commit) if commit else ""
    entries = [entry.split("\t", 1) for entry in listed.split("\0") if entry.startswith("160000 ")]
    return {path: held.split()[2] for held, path in entries}


def _left_behind(top: str, left: str, target: str) -> list[_Submodule]:
    """Each submodule whose pointer differs between the commits `left` and `target` and whose checkout below `top` stands
    at the one of `left`, where nobody moved it. One that is not checked out here, or that `target` does not have, is
    none of them."""
    found, pointers = [], _pointers(target)
    for path, held in _pointers(left).items():
        folder = os.path.join(top, path)
        if pointers.get(path, held) != held and os.path.lexists(os.path.join(folder, ".git")):
            if _read_git("-C", folder, "rev-parse", "--verify", "--quiet", "HEAD") == held:
                found.append(_Submodule(path, folder, pointers[path]))
    return found


def _in_the_way(folder: str, target: str) -> list[str]:
    """Each untracked file of the checkout `folder` that stands where the commit `target` adds a file or the folder of
    one: git moves the checkout over none of them. It writes over one the repository ignores, which is not named."""

    def above(path: str) -> set[str]:
        steps = path.split("/")
        return {"/".join(steps[:count]) for count in range(1, len(steps))}

    added = _read_git("-C", folder, "diff-tree", "-r", "-z", "--name-only", "--no-renames", "--diff-filter=A", "HEAD", target).split("\0")
    files = set(filter(None, added))
    folders = set().union(*map(above, files))
    untracked = filter(None, _read_git("-C", folder, "ls-files", "-z", "--others", "--exclude-standard").split("\0"))
    return [path for path in untracked if path in files | folders or above(path) & files]


def _submodules_to_move(top: str, branch: str, left: str, target: str) -> list[_Submodule]:
    """The submodules _left_behind names, each of which can follow the checkout to `branch`, at the commit `target`. Refuses
    the launch where one does not hold the commit it would move to, or holds changes to tracked files or an untracked
    file that commit would write over. A submodule inside it that stands elsewhere is in no way: git leaves it there."""
    moving = _left_behind(top, left, target)
    for module in moving:
        kept = f"git was not asked to put this checkout on the Epic branch {branch}, which records"
        if not _read_git("-C", module.folder, "rev-parse", "--verify", "--quiet", f"{module.target}^{{commit}}"):
            raise LaunchRefused(
                f"{kept} the commit {module.target} for the submodule {module.path}, and the submodule does not hold it. Fetch "
                f"it there, in a terminal outside the session: `git -C {start_check.quoted(module.folder)} fetch`"
            )
        if _read_git("-C", module.folder, "status", "--porcelain", "--untracked-files=no", "--ignore-submodules=all"):
            raise LaunchRefused(
                f"{kept} another commit for the submodule {module.path} than the one it stands at, and {module.folder} holds "
                "changes to tracked files, which would be in the way: commit or stash them there"
            )
        if found := _in_the_way(module.folder, module.target):
            shown = ", ".join(map(start_check.quoted, found[:5])) + (f" and {len(found) - 5} more" if len(found) > 5 else "")
            raise LaunchRefused(
                f"{kept} another commit for the submodule {module.path} than the one it stands at. That commit adds files where "
                f"{module.folder} holds untracked ones, which git does not write over: {shown}. In a terminal outside the "
                "session, move that away"
            )
    return moving


def _by_hand(module: _Submodule) -> str:
    """What a refusal says of the command that moves the checkout of `module` to the commit the branch records, whether
    git's configuration names the submodule or not. _refuse_left_behind sees HEAD's last move alone, so it comes first."""
    words = ["git", "-C", module.folder, "checkout", "--detach", module.target]
    command = " ".join(map(start_check.quoted, words))
    return f"run by hand, in a terminal outside the session, `{command}`, before any other git command in this checkout"


def _refuse_left_behind(top: str, branch: str, tip: str) -> None:
    """Refuse the launch where a submodule of the checkout `top`, on `branch` at the commit `tip`, stands at the pointer of
    the commit HEAD was at before its last move, and `tip` records another: that move left it behind, as a launch that
    could not move it does, and the next commit would record the old pointer. It sees that last move alone: a commit, a
    stash or any other move of HEAD since hides the submodule."""
    for module in _left_behind(top, _commit("HEAD@{1}"), tip):
        raise LaunchRefused(
            f"the checkout is on the Epic branch {branch}, which records the commit {module.target} for the submodule "
            f"{module.path}, and the submodule still stands where it stood before the checkout moved there, so the next commit on "
            f"the branch would record that. To move it, {_by_hand(module)}. Where it is meant to stand there, "
            "commit it on the branch by hand"
        )


def _move_submodules(top: str, branch: str, moving: list[_Submodule]) -> None:
    """Move the checkout of each submodule of `moving` to the commit `branch` records: git's switch leaves it where it
    stood, and the next commit on the branch would record that. Where it stands after is what counts, not git's exit
    code: git exits 0 and moves nothing where its configuration does not name the submodule."""
    for module in moving:
        words = ["git", "-C", top, "submodule", "update", "--checkout", "--no-fetch", "--", module.path]
        done = git_call(words, cwd=None, write=True, encoding="utf-8", errors="replace")
        if _read_git("-C", module.folder, "rev-parse", "--verify", "--quiet", "HEAD") != module.target:
            said = " ".join(done.stderr.split()) or f"it exited {done.returncode} and gave no error"
            raise LaunchRefused(
                f"the checkout is on the Epic branch {branch}, and git did not move its submodule {module.path} to the commit the "
                f"branch records ({said}). Settle any error git names there, and {_by_hand(module)}"
            )


def _on_epic_branch(common_dir: Path, segment: str, epic: str, named_base: str | None) -> dict:
    """Put the checkout on the Epic branch of `epic`, created at the run's base where it is absent, with its creation
    entry in the tip record of `segment`; its name, its tip and whether this created it."""
    values = launch_steps.recorded_workflow_values(common_dir, segment)
    branch = launch_steps.epic_branch(values, epic)
    current = _read_git("symbolic-ref", "--quiet", "HEAD").removeprefix("refs/heads/")
    tip = _commit(f"refs/heads/{branch}")
    top, left = launch_steps.top_level(os.getcwd()), _commit("HEAD")
    if tip and current == branch:
        _refuse_left_behind(top, branch, tip)
        return {"name": branch, "tip": tip, "created": False}
    if tip:
        moving = _submodules_to_move(top, branch, left, tip)
        created, done = False, _switch(branch)
    else:
        base = _base(branch, current, pin_common.recorded_protected_branches(values), named_base)
        record = ucg_records.record_path("tip-record", common_dir, segment_id=segment)
        if closed := launch_steps.tip_record_takes_no_entry(common_dir, segment, "the Epic branch's"):
            raise LaunchRefused(f"git was not asked to make the Epic branch {branch}: {closed}")
        moving = _submodules_to_move(top, branch, left, base)
        created, done = True, _create(branch, base)
        # A hook that fails after git made the branch leaves the branch there.
        if tip := _commit(f"refs/heads/{branch}"):
            entry = {"entry": ucg_records.BRANCH_CREATION_ENTRY, "epic_branch": {"name": branch, "tip": tip}}
            try:
                record_io.append(record, {"schema": ucg_records.TIP_SCHEMA, **entry, "written_at": record_io.utc_time()})
            except (record_io.RecordError, OSError) as error:
                raise LaunchRefused(
                    f"git made the Epic branch {branch} at {tip}, and the entry that says so could not be written to "
                    f"{record}: {error}. The branch stands. Log its name and that commit, since no record of UCG's names them"
                ) from None
    # A hook that fails after git moved the checkout leaves it on the branch, so its submodules follow all the same.
    if _read_git("symbolic-ref", "--quiet", "HEAD") == f"refs/heads/{branch}":
        _move_submodules(top, branch, moving)
    if done.returncode != 0:
        said = " ".join(done.stderr.split()) or f"it exited {done.returncode} and said nothing"
        raise LaunchRefused(f"git could not put this checkout on the Epic branch {branch}: {said}")
    if not current and done.stderr.strip():
        # HEAD was on no branch: git names the commits no branch holds, with the command that keeps them.
        print(f"UltraCode-Goal: HEAD was on no branch, and git said when it left it:\n{done.stderr.strip()}", file=sys.stderr)
    return {"name": branch, "tip": tip, "created": created}


def _open_runs(chain: list[dict]) -> list[dict]:
    """The launch entry of each run `chain` holds no run-end entry of, in order."""
    # A list: an id UCG wrote is a text, and one it did not write may be a value no set takes.
    ended = [entry.get("run_id") for entry in chain if entry.get("entry") == ucg_records.RUN_END_ENTRY]
    return [entry for entry in chain if entry.get("entry") == ucg_records.RUN_LAUNCH_ENTRY and entry.get("run_id") not in ended]


def _why_ended(common_dir: Path, launch: dict, record: dict | None) -> str:
    """The reason of the end of the run the launch entry `launch` opened, whose record is `record` (None where it is lost):
    a lost record that reads, and differs from that entry in a field the entry repeats, is a changed one. An entry an
    earlier build wrote can lack such a field, and nothing says then what the launch wrote there."""
    if record is not None:
        return ucg_records.SESSION_GONE
    fault = ucg_records.record_fault(common_dir, launch)
    changed = fault is not None and fault.unread is None and any(each["launched"] is not None for each in fault.differences)
    return RECORD_CHANGED if changed else RECORD_LOST


def _recomputed(common_dir: Path, segment: str, record: dict | None, story: str) -> dict:
    """The outcome of `story`, the last one the run of `record` started (None for a run whose record is lost), as a
    story start records the one before it: from the folders the record of the segment `segment` holds, at their place
    in the run's own checkout, under the run's own gate profile. `unreadable`, never a gate's verdict, where it cannot be
    had, and where the record names no checkout, since nothing says then whose folders they are."""
    if record is None:
        reason = "the run's record is lost, and with it the gate profile and the checkout the run had"
    elif not isinstance(record.get("checkout"), str):
        reason = "the run record names no checkout"
    else:
        import preflight_check  # noqa: PLC0415  (sibling script, path set above)

        try:
            root = launch_steps.project_root_of(common_dir, segment, record["checkout"])
            return preflight_check.story_outcome(root, common_dir, segment, record, story)
        except (record_io.RecordError, OSError) as error:
            reason = str(error)
    return {"story": story, "outcome": ucg_records.UNREADABLE, "reasons": [reason]}


def _closing(common_dir: Path, launch: dict, record: dict | None) -> _Closing | None:
    """The closing of the run the launch entry `launch` opened, whose record is `record` (None where it is lost), in the
    segment the run's last story was started in, whose gated stories it is one of; None where the run started none. A
    start a record that did not read stopped is none of its stories' (ucg_records.stories_started)."""
    started = ucg_records.stories_started(ucg_records.run_entries(common_dir, launch))
    if not started:
        return None
    segment = started[-1]["segment"]
    return _Closing(segment, _recomputed(common_dir, segment, record, started[-1]["story"]))


def _write_end(common_dir: Path, chain_file: Path, end: dict, closing: _Closing | None) -> None:
    """Append the closing entry `closing` of the run `end` names, where it has one, then its run-end entry. Each holds
    `end`, whose reason says that a launch wrote the two and not the run."""
    if closing is not None:
        held = {**end, ucg_records.STORY_OUTCOME: closing.outcome}
        entry = {"entry": ucg_records.CLOSING_ENTRY, **held, "written_at": record_io.utc_time()}
        tip = ucg_records.record_path("tip-record", common_dir, segment_id=closing.segment)
        record_io.append(tip, {"schema": ucg_records.TIP_SCHEMA, **entry})
    written = {"entry": ucg_records.RUN_END_ENTRY, **end, "written_at": record_io.utc_time()}
    record_io.append(chain_file, {"schema": _CHAIN_SCHEMA, **written})


def _tip_segments(common_dir: Path) -> list[str]:
    """Each segment that has a tip record, in order."""
    folder = ucg_records.record_path("tip-record", common_dir, segment_id="any").parent
    return sorted(path.stem for path in folder.glob("*.jsonl") if ids.SEGMENT_ID.fullmatch(path.stem))


def _ending(common_dir: Path, launch: dict, record: dict | None) -> tuple[dict, _Closing | None, str | None]:
    """What another session's launch writes to end the run the launch entry `launch` opened, whose record is `record`
    (None where it is lost): the run's id and the reason of its end, its closing, and why that cannot be read, None where
    it can."""
    closing, problem = None, None
    try:
        for segment in _tip_segments(common_dir):
            launch_steps.refuse_special_file(ucg_records.record_path("tip-record", common_dir, segment_id=segment))
        closing = _closing(common_dir, launch, record)
    except Exception as error:  # noqa: BLE001  (whatever an earlier run left, the launch goes on)
        problem = str(error)
    return {"run_id": launch.get("run_id"), "reason": _why_ended(common_dir, launch, record)}, closing, problem


def _gone_runs(common_dir: Path, chain: list[dict], claude: ucg_records.Process) -> list[tuple[dict, _Closing | None, str | None]]:
    """The ending (_ending) of each open run of `chain` whose process is gone, and of each whose record is lost and whose
    process is `claude`, the one that launches now. A run's process is the latest it is known to have
    (ucg_records.latest_process)."""
    gone = []
    for launch in _open_runs(chain):
        process = ucg_records.latest_process(common_dir, launch)
        own = process == (claude.pid, claude.start_time)
        if not own and ucg_records.process_is_live(*process):
            continue
        record = ucg_records.launched_record(common_dir, launch)
        if own and record is not None:
            continue
        gone.append(_ending(common_dir, launch, record))
    return gone


def undecidable_runs(common_dir: Path) -> list[tuple[dict, _Closing | None, str | None]]:
    """The ending (_ending) of each open run whose process, the latest it is known to have (ucg_records.latest_process), a
    reading does not decide (ucg_records.process_liveness), for a segment launch that consumes a boundary declaration: it
    reads them before its first write and has them written by end_undecidable_runs. A run whose process is live, or gone, is
    none of them. Raises where the run-history chain cannot be read; a run record that cannot be read, or is no regular
    file, is lost."""
    chain_file = ucg_records.record_path("run-history", common_dir)
    launch_steps.refuse_special_file(chain_file)
    found = []
    for launch in _open_runs(launch_steps.read_log(chain_file, _CHAIN_SCHEMA)):
        if ucg_records.process_liveness(*ucg_records.latest_process(common_dir, launch)) is not None:
            continue
        try:
            launch_steps.refuse_special_file(ucg_records.record_path("run-record", common_dir, run_id=launch.get("run_id")))
            record = ucg_records.launched_record(common_dir, launch)
        except (ValueError, OSError):
            record = None
        found.append(_ending(common_dir, launch, record))
    return found


def end_undecidable_runs(common_dir: Path, ended: list[tuple[dict, _Closing | None, str | None]]) -> None:
    """Append the closing entry, where it can be read, and then the run-end entry of each run of `ended`, as
    undecidable_runs gives them, and name each on stderr."""
    chain_file = ucg_records.record_path("run-history", common_dir)
    for end, closing, problem in ended:
        _write_end(common_dir, chain_file, end, closing)
        unread = "" if problem is None else f", with no closing entry, since the last story it started cannot be read: {problem}"
        print(
            f"UltraCode-Goal: the run {end['run_id']} was still open and whether its process runs cannot be told, so this "
            f"launch ended it, for the reason `{end['reason']}`{unread}",
            file=sys.stderr,
        )


def _named_headless(runs: list[dict], segment: str, session_id: str, claude: ucg_records.Process) -> bool:
    """Whether one of `runs`, run records and launch entries, names this session as headless in the segment `segment`,
    by its session id or by its process."""
    return any(
        run.get("segment") == segment
        and run.get("mode") == HEADLESS
        and ucg_records._names_session(run, {"session_id": session_id}, claude)
        for run in runs
    )


def new_run_id(epic: str, taken: set) -> str:
    """The id of a run of the Epic `epic` that starts now, a second later for as long as `taken` holds it."""
    moment = datetime.now(timezone.utc)
    while (minted := ids.run_id(epic, moment)) in taken:
        moment += timedelta(seconds=1)
    return minted


def _closed_unrecorded(common_dir: Path, chain_file: Path, run_id: str, error: Exception) -> str:
    """End the run `run_id`, whose launch entry stands in the chain and whose record `error` kept from being written, as
    one whose record is lost: left open, it would put every session of the repository under the run rules. The words of
    the refusal, which name the entry left open where the end cannot be written either."""
    record = ucg_records.record_path("run-record", common_dir, run_id=run_id)
    said = f"the run record {record} could not be written ({error})"
    try:
        _write_end(common_dir, chain_file, {"run_id": run_id, "reason": RECORD_LOST}, None)
    except (record_io.RecordError, OSError) as second:
        return (
            f"{said}, nor the end of its run in {chain_file} ({second}), so the launch entry of {run_id} stays open there, "
            "and the run rules stay on every session of this repository until a launch from this session, or one after it "
            "has ended, closes that run. Make both files ones this account can write"
        )
    return f"{said}, so the run {run_id} is ended again, as one whose record is lost. Make {record.parent} a folder this account can write"


def _launch(args: argparse.Namespace, common_dir: Path, session_id: str, claude: ucg_records.Process) -> dict:
    """Refuse a launch beside another Epic's live run in this checkout, then put the checkout on the Epic branch, close the
    gone runs, whose last stories were read before the checkout moved, and write this run's launch entry and its record,
    under the launch lock; what the launch prints. A launch that goes on names each run on stderr that could be such a live
    one and that nothing decides."""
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
        live, undecided = ucg_records.find_live_run(common_dir, chain, args.epic, launch_steps.top_level(os.getcwd()), claude)
        if live is not None:
            if args.base is not None:  # the words repeat it in a command git would refuse
                _named_base(launch_steps.epic_branch(launch_steps.recorded_workflow_values(common_dir, segment), args.epic), args.base)
            raise LaunchRefused(ucg_records.live_run_words(common_dir, live, args.epic, args.base))
        gone = _gone_runs(common_dir, chain, claude)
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
        try:
            ucg_records.write_run_record(common_dir, record)
        except (record_io.RecordError, OSError) as error:
            raise LaunchRefused(_closed_unrecorded(common_dir, chain_file, record["run_id"], error)) from None
    for line in undecided:
        print(line, file=sys.stderr)
    return {"run": record, "closed": [end for end, *_ in gone], "epic_branch": epic_branch}


def _changed(old: str, new: str) -> set[str] | None:
    """The paths whose content differs between the commits `old` and `new`; None where git cannot tell."""
    words = ["diff-tree", "-r", "--name-only", "--no-renames", "-z", "--ignore-submodules=none", old, new]
    done = git_call(["git", *words], cwd=None, write=False, encoding="utf-8", errors="surrogateescape")
    return set(done.stdout.split("\0")[:-1]) if done.returncode == 0 else None


def _taken_back(branch: str, commits: list[dict]) -> bool:
    """Whether each path the remediation commits `commits`, the earliest first, changed is on `branch` as it was before
    the first of them."""
    moves = [_changed(str(commit.get("old_tip")), str(commit.get("new_tip"))) for commit in commits]
    since = _changed(str(commits[0].get("old_tip")), f"refs/heads/{branch}")
    return since is not None and None not in moves and not since & set().union(*moves)


def _starts_a_story_of(epic: str, entry: dict) -> bool:
    """Whether `entry`, of a tip record, is the start of a story of the Epic `epic`, a story's Epic told as the roll-up
    tells it."""
    import preflight_check  # noqa: PLC0415  (sibling script, path set above)

    return entry.get("entry") == ucg_records.STORY_START_ENTRY and preflight_check._epic_id_of(str(entry.get("story"))) == epic


def _remediation_not_known(common_dir: Path, segment: str | None, epic: str) -> list[str]:
    """One line for each segment of the Epic (_segments_of) whose tip record a tip ruling wrote anew: which remediation
    commits the lost record held is not known (launch_steps.written_anew)."""
    named = [(name, ucg_records.tip_entries(common_dir, name)) for name in _segments_of(common_dir, segment, epic)]
    said = [(name, launch_steps.written_anew(entries)) for name, entries in named]
    return [f"{ucg_records.record_path('tip-record', common_dir, segment_id=name)}: {line}" for name, line in said if line]


def _remediation(common_dir: Path, segment: str | None, epic: str) -> tuple[list[dict], str]:
    """Every remediation commit of the branch of the Epic `epic`, in the order they were made, in any segment; and why
    they refuse the close of the Epic, empty where they do not."""
    branch = launch_steps.epic_branch(launch_steps.recorded_workflow_values(common_dir, segment), epic)
    commits, waiting = [], []
    for entry in (entry for name in _tip_segments(common_dir) for entry in ucg_records.tip_entries(common_dir, name)):
        if entry.get("entry") == ucg_records.REMEDIATION_ENTRY and entry.get("branch") == branch:
            commits.append({name: entry.get(name) for name in ("branch", "old_tip", "new_tip", "paths", "written_at")})
            waiting.append(commits[-1])
        elif _starts_a_story_of(epic, entry):
            waiting = []
    # Taken back all together, or one by one: what the operator reverted is no longer asked for.
    whole = not waiting or _taken_back(branch, waiting)
    standing = [] if whole else [commit for commit in waiting if not _taken_back(branch, [commit])]
    if standing:
        one = len(standing) == 1
        made = "the remediation commit " if one else "the remediation commits "
        return commits, (
            f"no story was started on {branch} after {made}{', '.join(str(commit['new_tip']) for commit in standing)}, so no "
            f"gate judged what {'it' if one else 'they'} changed. There are two ways out: run a story on the branch, or revert "
            f"the {'commit' if one else 'commits'} by hand, in a terminal outside the session. Where a later commit changed a "
            f"path {'it' if one else 'they'} changed, a revert does not clear this, and a story on the branch does. Then make "
            "this call again: the run that drives the story makes it at its end, and after a revert this session can, resumed "
            "where it was left."
        )
    return commits, ""


def _steps_since_the_pin(common_dir: Path, segment: str | None) -> list[dict]:
    start, entries = launch_steps.step_log_since(common_dir, segment)
    return entries[start:]


def _segments_of(common_dir: Path, segment: str | None, epic: str) -> list[str]:
    """Each segment a run of the Epic `epic` was launched in, as its launch entry's run id names the Epic, or a story of it
    was started in, and the current one, `segment`: each once, in order."""
    chain = launch_steps.read_log(ucg_records.record_path("run-history", common_dir), _CHAIN_SCHEMA)
    named = {segment}
    for entry in chain:
        if entry.get("entry") == ucg_records.RUN_LAUNCH_ENTRY and str(entry.get("run_id")).rpartition("-")[0] == f"{ids.RUN_PREFIX}{epic}":
            named.add(entry.get("segment"))
    for name in _tip_segments(common_dir):
        if any(_starts_a_story_of(epic, entry) for entry in ucg_records.tip_entries(common_dir, name)):
            named.add(name)
    return sorted(name for name in named if isinstance(name, str) and ids.SEGMENT_ID.fullmatch(name))


def _breaks_and_rearms(common_dir: Path, segment: str | None, epic: str) -> list[dict]:
    """The pin breaks and re-arms (segment_summary.break_and_rearm_listing) of each segment of the Epic (_segments_of)."""
    return segment_summary.break_and_rearm_listing(common_dir, _segments_of(common_dir, segment, epic))


def _rollup(common_dir: Path, segment: str | None, run: dict) -> tuple[dict | None, str]:
    """What gate_eval.py answers of the Epic of `run` from its stories' gate files, in the folders the record of the
    segment `segment` holds at their place in the run's own checkout, None where it gives no answer; and why the roll-up
    does not pass, empty where it does."""
    values = launch_steps.recorded_workflow_values(common_dir, segment, run.get("checkout"))
    folders = [values.get(name) for name in ("trace_output_dir", "implementation_artifacts")]
    if not all(isinstance(folder, str) and folder for folder in folders):
        return None, (
            "the Epic's roll-up has nothing to read: the segment record does not hold both folders it reads, "
            "`trace_output_dir` and `implementation_artifacts`"
        )
    if not isinstance(run.get("checkout"), str):
        return None, "the Epic's roll-up has nothing to read: the run record names no checkout"
    root = launch_steps.project_root_of(common_dir, segment, run["checkout"])
    trace, artifacts = (root / folder.replace("{project-root}", str(root)) for folder in folders)
    argv = [sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve().parent / "gate_eval.py")]
    argv += ["--trace-output", str(trace), "--story", run["epic"], "--profile", str(run.get("gate_profile"))]
    argv += ["--epic-level", "--rollup", "--sprint-status", str(artifacts / "sprint-status.yaml")]
    try:
        done = subprocess.run(
            argv, stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace", timeout=_ROLLUP_TIMEOUT
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        return None, f"the Epic's roll-up gave no answer: {error}"
    try:
        printed = json.loads(done.stdout)
        answer = {name: printed[name] for name in ("verdict", "gate_status", "reasons")}
    except (ValueError, TypeError, KeyError):
        answer = None
    if done.returncode != 0 or answer is None:
        said = " ".join((done.stderr or done.stdout).split()) or "nothing"
        return None, f"the Epic's roll-up gave no answer: gate_eval.py exited {done.returncode} and said {said}"
    if answer["verdict"] in _ROLLUP_PASSES:
        return answer, ""
    reasons = "; ".join(str(reason) for reason in answer["reasons"])
    return answer, f"the Epic's roll-up did not pass: its verdict is {answer['verdict']} ({reasons})"


def _append_close(common_dir: Path, run: dict, gate_status: str) -> None:
    """Append the Epic-close record of the Epic of `run`, its time later than the second the run was launched in: a
    record of that second is not known to come after the launch."""
    log = ucg_records.record_path("epic-close", common_dir)
    launch_steps.read_log(log, _CHAIN_SCHEMA)  # in a log that does not read, the record would lift nothing
    log.parent.mkdir(parents=True, exist_ok=True)
    moment = max(datetime.now(timezone.utc), datetime.fromisoformat(run["written_at"]) + timedelta(seconds=1))
    held = {"epic": run["epic"], "run_id": run["run_id"], "gate_status": gate_status}
    record_io.append(log, {"schema": _CHAIN_SCHEMA, "entry": "epic-close", **held, "written_at": record_io.utc_time(moment)})


def _damaged_pin(common_dir: Path, then: str = ". Then make this call again, in this session") -> str:
    """Why a pin the pin library reads as broken refuses the close, with the files at fault and the ways out
    (launch_steps.damaged_pin), and the words `then` after them; empty where it reads the pin otherwise."""
    (state, _entries), faults = pin_common.read_state(common_dir)
    if state != pin_common.BROKEN:
        return ""
    here = os.getcwd()
    said = launch_steps.damaged_pin(common_dir, faults, launch_steps.folders_up(here, launch_steps.top_level(here)))
    return f"{pin_common.DAMAGED_PIN}: {said}{then}"


# What `--end --epic-close` says first of a close it refuses in a session that has no run here.
_NO_RUN_HERE = "no open run of this folder was found for this session, so no close of an Epic was recorded"


def _no_close(common_dir: Path) -> dict | None:
    """What `--end --epic-close` prints of the close in a session that has no run, over a pin the pin library reads as
    broken, as in a moved or a copied folder, whose runs lie below the state root the folder left: refused, with the ways
    out (_damaged_pin). Where the pin cannot be read, refused with why. None over any other pin, and where none is there:
    the session then has nothing to close."""
    try:
        damaged = _damaged_pin(common_dir, ". A run launched here after that closes its Epic at its own end")
    except (record_io.RecordError, ucg_records.StateRootError, OSError) as error:
        damaged = f"the state of the pin cannot be read: {error}"
    if not damaged:
        return None
    unread = dict.fromkeys(("rollup", "remediation_commits", "remediation_commits_not_known", "step_log_entries", "breaks_and_rearms"))
    return {"epic": None, "closed": False, "refused": [_NO_RUN_HERE, damaged], **unread}


def _damaged_too(epic_close: bool) -> str:
    """The lines a call that could not end the run adds with `--epic-close` where the pin reads as broken: the close it did
    not record, and why the pin would refuse it, since what broke the pin may be what kept the run open. Empty in any other
    state, one that cannot be told among them, whose error the call has named."""
    if not epic_close:
        return ""
    try:
        damaged = _damaged_pin(ucg_records.find_common_dir())
    except (ucg_records.GitLayoutError, ucg_records.StateRootError, record_io.RecordError, OSError):
        return ""
    return f"\nNo close of an Epic was recorded:\n- {damaged}" if damaged else ""


def _close_epic(common_dir: Path, segment: str | None, run: dict) -> dict:
    """Close the Epic of `run`, unless it was closed since the run's launch or something refuses it; what
    `--end --epic-close` prints of it."""
    refused: list[str] = []

    def attempt(failed: str, step, *given):
        """What `step` gives; None where a record it needs cannot be read or written, which refuses the close."""
        try:
            return step(common_dir, *given)
        except (record_io.RecordError, ucg_records.StateRootError, OSError) as error:
            refused.append(f"{failed}: {error}")
            return None

    closed, rollup = ucg_records._epic_closed(common_dir, run), None
    commits, standing = attempt("the remediation commits of the Epic branch cannot be read", _remediation, segment, run["epic"]) or (None, "")
    # What keeps that listing from being read has refused the close under one of the two beside it.
    try:
        not_known = _remediation_not_known(common_dir, segment, run["epic"])
    except (record_io.RecordError, OSError):
        not_known = None
    steps = attempt("the step-log entries since the last pin cannot be read", _steps_since_the_pin, segment)
    breaks = attempt("the pin breaks and re-arms of the Epic's segments cannot be read", _breaks_and_rearms, segment, run["epic"])
    if not closed:
        damaged = attempt("the state of the pin cannot be read", _damaged_pin)
        rollup, failed = attempt("the Epic's roll-up cannot be read", _rollup, segment, run) or (None, "")
        refused += [reason for reason in (damaged, standing, failed) if reason]
        if not refused:
            attempt("the Epic-close record cannot be written", _append_close, run, rollup["gate_status"])
            closed = not refused
    return {
        "epic": run["epic"],
        "closed": closed,
        "refused": [] if closed else refused,
        "rollup": rollup,
        "remediation_commits": commits,
        "remediation_commits_not_known": not_known,
        "step_log_entries": steps,
        "breaks_and_rearms": breaks,
    }


def _end(epic_close: bool = False) -> dict:
    """End the open run of the session this call comes from, under the launch lock, and with `epic_close` close the Epic
    of that session's run, ended before or now; what `--end` prints. Nothing is written where the session has no run, and
    a close is then refused where the pin is damaged (_no_close); in a moved or a copied folder it is refused before the
    session is asked for, since the records of its runs and its handoff slots lie where the folder was. Raises
    HandoffMissing where the session cannot be told while a run is open, or an Epic is to be closed."""
    told = {"ended": None, ucg_records.STORY_OUTCOME: None, "way_out": WAY_OUT, **({"epic_close": None} if epic_close else {})}
    here = Path(os.path.realpath(os.getcwd()))
    if not any(os.path.lexists(folder / ".git") for folder in (here, *here.parents)):
        return told
    common_dir = ucg_records.find_common_dir()
    chain_file = ucg_records.record_path("run-history", common_dir)
    if epic_close and ucg_records.old_place(common_dir) is not None:
        return {**told, "epic_close": _no_close(common_dir)}
    walk = ucg_records.walk_to_claude()
    try:
        handoff = ucg_records.take_handoff(common_dir, walk)
    except ucg_records.HandoffMissing:
        chain = launch_steps.read_log(chain_file, _CHAIN_SCHEMA)
        if _open_runs(chain) or (epic_close and chain):
            raise
        return {**told, "epic_close": _no_close(common_dir)} if epic_close else told
    session = {"session_id": handoff.session_id}
    with launch_steps.launch_lock(common_dir):
        chain = launch_steps.read_log(chain_file, _CHAIN_SCHEMA)
        run = ucg_records.run_of(common_dir, session, walk.ancestor)
        if run is None:
            return {**told, "epic_close": _no_close(common_dir)} if epic_close else told
        segment = pin_common.current_segment(common_dir)
        if not ucg_records.run_ended(chain, run, session):
            closing = _closing(common_dir, run, run)
            _write_end(common_dir, chain_file, {"run_id": run["run_id"]}, closing)
            told |= {"ended": run["run_id"], ucg_records.STORY_OUTCOME: closing and closing.outcome}
        if epic_close:
            told["epic_close"] = _close_epic(common_dir, segment, run)
            if not ucg_records.run_rules_apply(common_dir, session, walk.ancestor):
                told["way_out"] = RULES_LIFTED
    return told


def _run_end(epic_close: bool) -> int:
    """`--end`, with `--epic-close` where `epic_close` is true, and its refusals; the exit code."""
    left = (
        "A run left open stays so until its `claude` process is gone: a later launch closes it then. Where that cannot be "
        "told, the segment launch that consumes a boundary declaration closes it."
    )
    try:
        ended = _end(epic_close)
    except ucg_records.HandoffMissing as missing:
        print(f"UltraCode-Goal: run_launch.py could not end the run: {missing}\n{left}{_damaged_too(epic_close)}", file=sys.stderr)
        return 1
    except (
        ucg_records.GitLayoutError,
        ucg_records.StateRootError,
        launch_steps.StateRootUnmade,
        record_io.RecordError,
        OSError,
    ) as error:
        said = str(error).rstrip(".")
        again = f"Then make the same call again. {left}{_damaged_too(epic_close)}"
        print(f"UltraCode-Goal: run_launch.py could not end the run: {said}. {again}", file=sys.stderr)
        return 1
    print(json.dumps(ended, indent=2))
    close = ended.get("epic_close")
    if close is None or close["closed"]:
        return 0
    ended_too = "no Epic is closed" if close["epic"] is None else f"the run has ended, and its Epic {close['epic']} is not closed"
    print(f"UltraCode-Goal: {ended_too}:", file=sys.stderr)
    print("\n".join(f"- {reason}" for reason in close["refused"]), file=sys.stderr)
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Launch a UCG run: put the checkout on the Epic branch, record the run's session and its claude process "
        "from the handoff slot of this call, and close each open run whose process is gone. A launch is refused, with nothing "
        "written, while another session's run of another Epic is live in this checkout: the refusal names the two ways on, a "
        "folder of its own for this Epic or this one once that run has ended. A launch needs --epic, --profile "
        "and --mode. With --end, end the run of this session instead, and with --epic-close close its Epic."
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
        help="End the open run of the session this call comes from, and record the outcome of its last story. Takes no "
        "option of a launch. A session with no open run changes nothing.",
    )
    parser.add_argument(
        "--epic-close",
        action="store_true",
        help="With --end, close the Epic of the session's run too, where the pin library does not read the "
        "repository's pin as broken, its roll-up passes and its branch's latest remediation commit has a story start "
        "after it. A refused close exits 1, the run ended all the same where the session has one.",
    )
    args = parser.parse_args(argv)
    needed = {"--epic": args.epic, "--profile": args.profile, "--mode": args.mode}
    if args.end:
        given = [option for option, value in {**needed, "--base": args.base}.items() if value is not None]
        if given:
            parser.error(f"--end takes no option of a launch, and this call gives {', '.join(given)}")
        return _run_end(args.epic_close)
    if args.epic_close:
        parser.error("--epic-close closes the Epic of a run that ends: give it with --end")
    if missing_options := [option for option, value in needed.items() if value is None]:
        parser.error(f"the following arguments are required: {', '.join(missing_options)}")
    try:
        common_dir = ucg_records.find_common_dir()
        walk = ucg_records.walk_to_claude()
        try:
            handoff = ucg_records.take_handoff(common_dir, walk)
        except ucg_records.HandoffMissing as missing:
            print(_refusal(missing, common_dir, walk, args.epic, args.base), file=sys.stderr)
            return 1
        launched = _launch(args, common_dir, handoff.session_id, walk.ancestor)
    except (
        LaunchRefused,
        ucg_records.GitLayoutError,
        ucg_records.StateRootError,
        launch_steps.StateRootUnmade,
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
