#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""The one recovery command for UCG's armed hooks, typed by the operator in a
terminal, outside the session:

    uv run --no-config <skill-root>/scripts/rearm.py

from the top of the checkout a segment launch armed, or from any folder below
it. `--no-config` keeps a `.python-version` or a `uv.toml` of the project from
choosing the interpreter uv starts it on. It takes no argument.

It runs where UCG's armed hooks cannot start or refuse their own start: the
recorded start path gone or not executable, an interpreter there that fails
the guard's start-time self-check, a guard command not in the kernel start
form, or one that names a hook script where no file is. It tells those apart
from sound hooks by two readings:

- the guard command it would arm itself, rendered as the launch renders it
  (`launch_steps.hook_command`: the recorded start path, this copy's hook
  script and the repository's git common dir), started through the shell as
  Claude Code starts a hook command, on a probe call (a Read of the local
  settings file), exits 0: the guard starts and passes its own check;
- the guard entries of the local settings file are that command, once, byte
  for byte.

When both hold, the hooks are sound: it refuses with exit 1 and writes
nothing. On a repository with no pin witness, which no 9.0.0 launch has
pinned, there is no recorded interpreter: it refuses with exit 1, writes
nothing and names the way out. Otherwise it re-arms the hooks: launch step 3
keeps the recorded start path when the probe passed, the interpreter there
then passing the self-check, and chooses one inside the tested range
otherwise; launch step 4 rewrites both hook commands and the allow rule in the
kernel start form, naming this copy's hook scripts. It prints what it found
and what it wrote as one JSON object on stdout and exits 0. It writes no pin,
no pin-history entry and no segment-record entry.

It never starts the Stop hook, which books a turn while a story is current:
step 4 rewrites its command with the guard's.

A refusal is one line on stderr, `UltraCode-Goal: rearm.py refuses: <reason>`,
with exit 1 and nothing on stdout: the hooks are sound, the repository holds no
pin witness, no candidate is inside the range, the local settings file cannot
be rewritten, the folder lies in no repository, or the state root's base cannot
be placed. Each way out that names a command to run again names this one.

Stdlib only.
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

# Then it refuses on a Python outside the tested range (lib/start_check.py). It
# runs no start-form self-check: it is the command typed where the kernel start
# form cannot start.
from lib import start_check

start_check.version(1, __file__)

import argparse
import json
import os
import shlex
import subprocess

from lib import launch_steps, pin_common, ucg_records

# How long the probe call may take, as long as a launch step's own process.
_TIMEOUT = 120
# The session id the probe call carries.
_PROBE_SESSION = "ucg-rearm-probe"
# The way out a launch step's refusal names, and the one this command names in its place.
_LAUNCH_AGAIN = "then run preflight again"
_REARM_AGAIN = "then type rearm.py again"


def _refuse(reason: str) -> int:
    print(f"UltraCode-Goal: rearm.py refuses: {reason}", file=sys.stderr)
    return 1


def _sound(settings_file: str, recorded: str) -> str:
    return (
        f"the hooks are sound: UCG's guard command in {settings_file} is the kernel start form on the recorded start "
        f"path {recorded}, and, started through the shell on a probe call, it starts and passes its own check. It "
        "re-arms nothing and writes nothing."
    )


def _no_witness(settings_file: str) -> str:
    return (
        "no 9.0.0 launch has pinned this repository, so there is no recorded interpreter to re-arm UCG's hooks on, "
        "and it writes nothing. The way out: run the launch (start a UCG run, whose preflight pins the repository and "
        "arms the hooks); where hook entries an 8.x release armed cannot start, so that Claude Code refuses every "
        f"tool call, remove them by hand from {settings_file}, outside the session, then run the launch."
    )


def _probe(command: str, top: str, settings_file: str) -> subprocess.CompletedProcess:
    """The guard command `command` started through the shell, as Claude Code starts a hook command, from the top of
    the checkout, on a Read of the local settings file: exit 0 when the guard starts and passes its own check."""
    call = {
        "hook_event_name": "PreToolUse",
        "session_id": _PROBE_SESSION,
        "tool_name": "Read",
        "tool_input": {"file_path": settings_file},
        "cwd": top,
    }
    return subprocess.run(
        ["/bin/sh", "-c", command], cwd=top, input=json.dumps(call), capture_output=True, text=True, timeout=_TIMEOUT
    )


def _guard_commands(settings: dict) -> list:
    """The command of each item under PreToolUse that names the guard, in file order."""
    return [
        item.get("command")
        for group in settings.get("hooks", {}).get("PreToolUse", [])
        for item in group.get("hooks", [])
        if launch_steps.GUARD_HOOK in str(item.get("command"))
    ]


def rearm(here: str) -> int:
    """Re-arm UCG's hooks in the checkout that holds the folder `here`, or refuse; the exit status. Raises the
    errors `main` turns into a refusal."""
    common_dir = ucg_records.find_common_dir(here)
    top = launch_steps.top_level(here)
    settings_file = os.path.join(top, pin_common.LOCAL_SETTINGS)
    if not pin_common.has_pin(common_dir):
        return _refuse(_no_witness(settings_file))
    settings = launch_steps.read_settings(top)
    recorded = start_check.recorded_start_path(common_dir)
    expected = launch_steps.hook_command(recorded or "", launch_steps.GUARD_HOOK, common_dir)
    started = _probe(expected, top, settings_file)
    armed = _guard_commands(settings)
    if armed == [expected] and started.returncode == 0:
        return _refuse(_sound(settings_file, recorded))
    found = launch_steps.interpreter_and_tool_paths(top, common_dir, {"start_path": recorded} if started.returncode == 0 else None)
    written = launch_steps.arm(top, common_dir, found["interpreter"]["start_path"], settings)
    shown = {
        "found": {
            "recorded_start_path": recorded,
            "guard_commands": armed,
            "probe_exit": started.returncode,
            "probe_stderr": started.stderr[-2000:],
        },
        "interpreter": found["interpreter"],
        "account_can_write": found["account_can_write"],
        **written,
    }
    print(json.dumps({"rearmed": shown}, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    # The command is printed as typed, on a line of its own: a wrapped line could break a path that holds a space.
    argparse.ArgumentParser(
        prog="rearm.py",
        description="Re-arm UCG's hooks in the kernel start form where they cannot start or refuse their own\n"
        "start. Typed in a terminal, outside the session:\n\n"
        f"    uv run --no-config {shlex.quote(os.path.abspath(__file__))}",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    ).parse_args(argv)
    try:
        return rearm(os.getcwd())
    except (ucg_records.GitLayoutError, ucg_records.StateRootError, launch_steps.ArmingError, launch_steps.NoInterpreter) as refusal:
        return _refuse(str(refusal).replace(_LAUNCH_AGAIN, _REARM_AGAIN))


if __name__ == "__main__":
    sys.exit(main())
