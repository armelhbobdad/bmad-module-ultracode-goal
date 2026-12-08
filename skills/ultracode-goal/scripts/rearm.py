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
nothing and names the way out.

Otherwise, before it writes anything, it prints on stderr the pin check's
differences: the manifest now (``pin_common.manifest``) against the one pin
copy 1 holds, each input that differs with its pinned hash and its hash now,
the local settings file noted where it differs only in UCG's hook commands
(where the file, re-armed on the recorded start path, would hash as pinned);
then every step-log entry since the last pin (from the latest step-log
listing of the current segment, as launch step 10 reads it), and what it
will write. Then it waits for the word it shows, ``rearm``, typed on stdin and
ended by Enter: any other input, none included, ends it with exit 1 and
nothing written.

Given the word, it re-arms the hooks: launch step 3 keeps the recorded start
path when the probe passed, the interpreter there then passing the
self-check, and chooses one inside the tested range otherwise; launch step 4
rewrites both hook commands and the allow rule in the kernel start form,
naming this copy's hook scripts. It appends one entry, ``rearm``, to the
current segment's record, holding step 3's result, so every reader that takes
the start path or the ``git`` path from the latest entry that holds one takes
the re-arm's. Then:

- where every input is as the pin holds it but the local settings file, which
  differs only in UCG's hook commands, it writes a new pin under the same
  segment and one pin-history entry of class ``ruling``, its reason
  ``interpreter-gone`` where the recorded start path is gone (or none is
  recorded) and ``hooks-rearmed`` otherwise, with the old and the new pin
  digest. Its segment-record entry carries the new pin digest, the hash of
  that pin-history entry and the digest of a new step-log listing, as a pin
  break's does;
- otherwise it writes no pin and no pin-history entry, and says so, naming
  each input that differs from the pinned one other than in UCG's hook
  commands, or pin copy 1 where it cannot be read or holds no manifest.

Where no segment's folder is left it appends no entry. It prints what it found
and what it wrote as one JSON object on stdout, and one closing line on
stderr, and exits 0.

It never starts the Stop hook, which books a turn while a story is current:
step 4 rewrites its command with the guard's.

A refusal is one line on stderr, `UltraCode-Goal: rearm.py refuses: <reason>`,
with exit 1 and nothing on stdout: the hooks are sound, the repository holds no
pin witness, an input the pin hashes cannot be read, the word was not typed,
no candidate is inside the range, the local settings file cannot be
rewritten, the folder lies in no repository, the state root's base cannot be
placed, or a newer release wrote the pin. Each way out that names a command to
run again names this one.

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

from lib import launch_steps, pin_common, record_io, ucg_records

# How long the probe call may take, as long as a launch step's own process.
_TIMEOUT = 120
# The session id the probe call carries.
_PROBE_SESSION = "ucg-rearm-probe"
# The way out a launch step's refusal names, and the one this command names in its place.
_LAUNCH_AGAIN = "then run preflight again"
_REARM_AGAIN = "then type rearm.py again"
# The word it shows and waits for on stdin before it writes anything.
WORD = "rearm"
# The segment-record entry it appends, and the reasons of the pin-history entry a re-arm that pins writes.
_ENTRY = "rearm"
_INTERPRETER_GONE = "interpreter-gone"
_HOOKS_REARMED = "hooks-rearmed"
_SAID = "UltraCode-Goal: rearm.py"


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


def _shown(seen: dict) -> str:
    """What it prints on stderr before it writes, from what it found (`seen`): the pin check's differences, every
    step-log entry since the last pin, what it will write, and the word it waits for."""
    lines = [
        f"{_SAID} re-arms UCG's hooks in {seen['settings_file']}: the guard command there is not the kernel start form "
        "on the recorded start path, once, or that command does not start and pass its own check. Before it writes "
        "anything, here is what it found.",
        "",
        f"The pin check's differences, the manifest now against pin copy 1, {seen['pin_file']}, input by input:",
    ]
    if seen["differences"] is None:
        lines.append("  none compared: pin copy 1 cannot be read or holds no manifest")
    elif not seen["differences"]:
        lines.append("  none: every input is as the pin holds it")
    for difference in seen["differences"] or ():
        note = ", only in UCG's hook commands" if seen["hooks_only"] and difference["input"] == pin_common.LOCAL_SETTINGS else ""
        lines.append(f"  {difference['input']}: pinned {difference['pinned'] or 'none'}, now {difference['current']}{note}")
    lines += ["", f"Every step-log entry since the last pin ({len(seen['since'])}):"]
    lines += [f"  {json.dumps(entry)}" for entry in seen["since"]] or ["  none"]
    if seen["probe_exit"] == 0:
        interpreter = f"the recorded start path {seen['recorded']}, whose interpreter passes the self-check"
    else:
        interpreter = (
            "the interpreter inside the tested range that launch step 3 chooses, since the guard command on the "
            "recorded start path does not start and pass its own check"
        )
    lines += [
        "",
        "What it writes once you type the word:",
        f"  UCG's hooks and the allow rule, in the kernel start form, on {interpreter};",
    ]
    if seen["segment"] is None:
        lines.append("  no segment-record entry, since no segment's folder is left under the state root;")
    else:
        lines.append(f"  an entry appended to the record of the segment {seen['segment']}, naming that interpreter;")
    if seen["no_pin"] is None:
        lines.append(f"  a new pin under that segment, with one pin-history entry of class ruling, reason {seen['reason']}.")
    else:
        lines.append(f"  no new pin, since {seen['no_pin']}.")
    lines += [
        "",
        f"{_SAID} writes nothing until you type the word {WORD} and press Enter; any other input ends it with nothing "
        "written.",
    ]
    return "\n".join(lines)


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
    segment = pin_common.current_segment(common_dir)
    pin_file = ucg_records.record_path("pin-copy-1", common_dir)
    pin = pin_common.read_pin(common_dir)
    # With no segment there is no plan-row record: its path names none, and it is absent.
    differences = None if pin is None else pin_common.differences(pin["manifest"], pin_common.manifest(top, str(segment)))
    # The local settings file as a re-arm on the recorded start path would leave it, hashed as the manifest hashes it:
    # the pinned hash when the file differs from the pinned one only in UCG's hook commands.
    rearmed_hash = pin_common.local_settings_hash(json.dumps(launch_steps.armed_settings(settings, recorded or "", common_dir)).encode())
    hooks_only = pin is not None and pin["manifest"].get(pin_common.LOCAL_SETTINGS) == rearmed_hash
    others = [d["input"] for d in differences or () if not (hooks_only and d["input"] == pin_common.LOCAL_SETTINGS)]
    if pin is None:
        no_pin = f"pin copy 1, {pin_file}, cannot be read or holds no manifest, so no input could be compared with the pinned one"
    elif others:
        no_pin = "these inputs differ from the pinned ones other than in UCG's hook commands: " + ", ".join(f"`{name}`" for name in others)
    else:
        no_pin = None
    reason = _HOOKS_REARMED if recorded is not None and os.path.exists(recorded) else _INTERPRETER_GONE
    start, log = launch_steps.step_log_since(common_dir, segment)
    since = log[start:]
    seen = {
        "settings_file": settings_file,
        "pin_file": pin_file,
        "differences": differences,
        "hooks_only": hooks_only,
        "since": since,
        "recorded": recorded,
        "probe_exit": started.returncode,
        "segment": segment,
        "no_pin": no_pin,
        "reason": reason,
    }
    print(_shown(seen), file=sys.stderr)
    typed = sys.stdin.readline()
    if typed.removesuffix("\n") != WORD:
        return _refuse(
            f"it read {json.dumps(typed)} where it waits for the word {WORD}, so it wrote nothing; type rearm.py again, "
            f"and the word {WORD}, to re-arm UCG's hooks"
        )
    found = launch_steps.interpreter_and_tool_paths(top, common_dir, {"start_path": recorded} if started.returncode == 0 else None)
    written = launch_steps.arm(top, common_dir, found["interpreter"]["start_path"], settings)
    now = record_io.utc_time()
    entry = {"entry": _ENTRY, "written_at": now, **found["interpreter"], **found["tool_paths"]}
    ruling = new = None
    if no_pin is None:
        new = pin_common.manifest(top, segment)
        _listing, listing_digest = launch_steps.list_step_log(common_dir, segment, since=segment)
        ruling = {
            "schema": pin_common.HISTORY_SCHEMA,
            "class": "ruling",
            "reason": reason,
            "segment": segment,
            "ucg_version": pin.get("ucg_version"),
            "old_pin_digest": pin.get("pin_digest"),
            "new_pin_digest": new["digest"],
            "written_at": now,
        }
        entry.update(
            {
                pin_common.PIN_DIGEST_KEY: new["digest"],
                launch_steps.LISTING_DIGEST_KEY: listing_digest,
                pin_common.CARRIED_KEY: [pin_common.entry_hash(ruling)],
            }
        )
    if segment is not None:
        launch_steps.write_segment_record(common_dir, segment, [entry])
    if ruling is not None:
        pin_common.write_pin(common_dir, new, segment_id=segment, ucg_version=pin.get("ucg_version"))
        pin_common.append_history(common_dir, ruling)
    rearmed = found["interpreter"]["start_path"]
    if segment is None:
        appended = ", appended no segment-record entry, since no segment's folder is left under the state root,"
    else:
        appended = f", appended an entry naming it to the record of the segment {segment}"
    if ruling is not None:
        closing = (
            f"{_SAID} re-armed UCG's hooks on {rearmed}{appended} and wrote a new pin under that segment, with one "
            f"pin-history entry of class ruling, reason {reason}, from the pin digest {ruling['old_pin_digest']} to "
            f"{ruling['new_pin_digest']}."
        )
    else:
        closing = f"{_SAID} re-armed UCG's hooks on {rearmed}{appended} and wrote no new pin, since {no_pin}."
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
        "segment": segment,
        "differences": differences,
        "step_log_entries": since,
        "segment_record_entry": entry if segment is not None else None,
        "pin_history_entry": ruling,
        "new_pin_digest": None if new is None else new["digest"],
    }
    print(json.dumps({"rearmed": shown}, indent=2))
    print(closing, file=sys.stderr)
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
    except (
        ucg_records.GitLayoutError,
        ucg_records.StateRootError,
        launch_steps.ArmingError,
        launch_steps.NoInterpreter,
        launch_steps.StateRootUnmade,
        pin_common.ManifestError,
        record_io.NewerSchemaError,
    ) as refusal:
        return _refuse(str(refusal).replace(_LAUNCH_AGAIN, _REARM_AGAIN))


if __name__ == "__main__":
    sys.exit(main())
