#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""The one recovery command for UCG's armed hooks, typed by the operator in a
terminal, outside the session:

    uv run --no-config <skill-root>/scripts/rearm.py

from the top of the checkout a segment launch armed, or from any folder below
it that lies in no linked worktree. `--no-config` keeps a `.python-version` or a `uv.toml` of the project from
choosing the interpreter uv starts it on. It takes no argument.

It runs where UCG's armed hooks cannot start or refuse their own start: the
recorded start path gone or not executable, an interpreter there that fails
the guard's start-time self-check, a guard command not in the kernel start
form, or one that names a hook script where no file is. It tells those apart
from sound hooks by three readings:

- the guard command it would arm itself, rendered as the launch renders it
  (`launch_steps.hook_command`: the recorded start path, this copy's hook
  script and the repository's git common dir), started through the shell as
  Claude Code starts a hook command, on a probe call (a Read of the local
  settings file), exits 0: the guard starts and passes its own check. A probe
  that does not end within ``_TIMEOUT`` seconds is stopped and read as one
  that does not pass;
- the guard entries of the local settings file are that command, once, byte
  for byte;
- the Stop hook entries are the Stop hook command it would arm, once, byte
  for byte, and the script it names is there: judged by its written form, the
  Stop hook is never started, since it books a turn while a story is current.

When all three hold, the hooks are sound: it refuses with exit 1 and writes
nothing.

An install holds two copies of the skill, under `.claude/skills/` and under
`_bmad/ucg/`. Where UCG's armed hook commands name another copy's hook
scripts by their absolute path, or the hook commands the pin holds do (the
copy whose commands, armed on the recorded start path, leave the local
settings file hashing as pinned), and that copy holds its own `rearm.py`, it
refuses before the word and names that copy's command as the operator types
it, since a re-arm from this copy would point the hooks at scripts the
session's kernel calls do not name. Where that copy is gone, it re-arms on
this one and writes no pin, naming both copies.

Typed in a linked worktree, which shares the repository's common dir but not
the local settings file UCG's hooks run from, it refuses and names the main
checkout. On a pin the pin library reads as broken (``opt_in_state``), the
two pin copies differing among them, it refuses, says what differs and names
the way out, a broken-state ruling in the step log, which the next segment
launch consumes. On a repository with no pin witness, which no 9.0.0 launch has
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
nothing written. It reads the word only from a terminal, outside a Claude
Code session: where its standard input is not a terminal, or where
``CLAUDECODE`` is set in its environment (Claude Code sets it in every
process a session starts), it refuses before it shows the word, writes
nothing, and says to type it in a terminal outside the session.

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
  the skill copy the pinned hook commands name beside this one where they
  name another, each input that differs from the pinned one other than in
  UCG's hook commands, or pin copy 1 where it cannot be read or holds no
  manifest.

Where no segment's folder is left it appends no entry. It prints what it found
and what it wrote as one JSON object on stdout, and one closing line on
stderr, and exits 0.

It never starts the Stop hook, which books a turn while a story is current:
step 4 rewrites its command with the guard's.

It writes no compiled module (``__pycache__``) into the skill copy it runs
from, before the word or after it.

A refusal is one line on stderr, `UltraCode-Goal: rearm.py refuses: <reason>`,
with exit 1 and nothing on stdout: the hooks are sound, the repository holds no
pin witness, it was typed in a linked worktree, the hooks or the pin name
another skill copy that holds its own rearm.py, the pin reads as broken, an
input the pin hashes cannot be read, its standard input is not a terminal or
it runs inside a Claude Code session, the word was not typed,
no candidate is inside the range, the local settings file cannot be
rewritten, the folder lies in no repository, the state root's base cannot be
placed, or a newer release wrote the pin. Each way out that names a command to
run again names this one.

Stdlib only.
"""

from __future__ import annotations

import sys

# Typed as `uv run --no-config`, with no `-B`, it would write the compiled modules of `lib` into the skill copy before
# it reads the word; it writes none.
sys.dont_write_bytecode = True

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
# The variable Claude Code sets in the environment of every process a session starts.
_SESSION_VARIABLE = "CLAUDECODE"
# The segment-record entry it appends, and the reasons of the pin-history entry a re-arm that pins writes.
_ENTRY = "rearm"
_INTERPRETER_GONE = "interpreter-gone"
_HOOKS_REARMED = "hooks-rearmed"
_SAID = "UltraCode-Goal: rearm.py"


def _refuse(reason: str) -> int:
    print(f"UltraCode-Goal: rearm.py refuses: {reason}", file=sys.stderr)
    return 1


def _not_typed() -> str | None:
    """Why the word cannot be one the operator types, or None: it is read only from a terminal, outside a Claude Code
    session."""
    if _SESSION_VARIABLE in os.environ:
        where = f"it runs inside a Claude Code session ({_SESSION_VARIABLE} is set in its environment)"
    elif sys.stdin is None or not sys.stdin.isatty():
        where = "its standard input is not a terminal"
    else:
        return None
    return (
        f"it reads the word {WORD} only from a terminal the operator types in, outside a Claude Code session, and "
        f"{where}, so it wrote nothing. The way out: type `{_rearm_command(launch_steps.SKILL_ROOT)}` in a terminal "
        "outside the session"
    )


def _sound(settings_file: str, recorded: str) -> str:
    return (
        f"the hooks are sound: UCG's guard and Stop hook commands in {settings_file} are the kernel start form on the "
        f"recorded start path {recorded}, once each, the Stop hook's script is there, and the guard, started through "
        "the shell on a probe call, starts and passes its own check. It re-arms nothing and writes nothing."
    )


def _git_dir(top: str) -> str:
    """The real path of the git dir of the checkout at `top`: its `.git` folder, or the folder its `.git` file names."""
    dot_git = os.path.join(top, ".git")
    if os.path.isdir(dot_git):
        return os.path.realpath(dot_git)
    try:
        with open(dot_git, encoding="utf-8") as handle:
            named = handle.readline().strip().removeprefix("gitdir:").strip()
    except (OSError, UnicodeDecodeError):
        return os.path.realpath(dot_git)
    return os.path.realpath(os.path.join(top, named))


def _linked_worktree(top: str, common_dir) -> str:
    main = os.path.dirname(str(common_dir)) if os.path.basename(str(common_dir)) == ".git" else None
    checkout = f"the main checkout, {main}" if main else f"the main checkout of the repository whose git common dir is {common_dir}"
    return (
        f"it was typed in a linked worktree, {top}, and UCG's hooks run from the local settings file of {checkout}, "
        "the one a segment launch armed. It re-arms nothing and writes nothing. The way out: type rearm.py again from "
        "the top of that checkout, or from a folder below it that lies in no linked worktree."
    )


def _broken_pin(common_dir) -> str:
    """The refusal on a pin pair the pin library reads as broken, naming what differs."""
    copies = [ucg_records.record_path(name, common_dir) for name in ("pin-copy-1", "pin-copy-2")]
    histories = [ucg_records.record_path(name, common_dir) for name in ("pin-history-copy", "pin-history")]
    read = []
    for path in copies:
        try:
            read.append(path.read_bytes())
        except OSError:
            read.append(None)
    if read[0] is None or read[0] != read[1]:
        what = f"the two pin copies differ: pin copy 1, {copies[0]}, and pin copy 2, {copies[1]}"
    else:
        what = (
            f"the two pin copies agree, but pin copy 1 serves another repository's common dir, or the two pin-history "
            f"copies, {histories[0]} and {histories[1]}, do not agree"
        )
    return (
        f"the pin library reads this repository's pin as broken, since {what}. A re-arm would write both pin copies "
        "from pin copy 1 alone and hide that, so it re-arms nothing and writes nothing. The way out: a broken-state "
        "ruling in the step log, which the next segment launch consumes, opening a new segment and writing a new pin."
    )


# The copies an install lays out under the top of the checkout, and the name of the one in the personal skills folder:
# where the pinned hook commands may name a copy the armed ones no longer name.
_INSTALL_COPIES = ((".claude", "skills", "ultracode-goal"), ("_bmad", "ucg", "ultracode-goal"))
_SKILL = "ultracode-goal"


def _same_root(first: str, second: str) -> bool:
    return os.path.realpath(first) == os.path.realpath(second)


def _unique(roots) -> list[str]:
    """`roots` in order, each real path once."""
    kept: list[str] = []
    for root in roots:
        if not any(_same_root(root, seen) for seen in kept):
            kept.append(root)
    return kept


def _armed_roots(settings: dict) -> list[str]:
    """The skill root each of UCG's hook commands in `settings` names by an absolute path to its hook script
    (`<root>/scripts/hooks/<hook>`), in file order, each once. A relative path, 8.0.0's form, names none."""
    roots: list[str] = []
    for event, hook in (("PreToolUse", launch_steps.GUARD_HOOK), ("Stop", launch_steps.STOP_HOOK)):
        tail = "/scripts/hooks/" + hook
        for command in _commands(settings, event, hook):
            try:
                words = shlex.split(command)
            except ValueError:
                continue
            roots += [word[: -len(tail)] for word in words if os.path.isabs(word) and word.endswith(tail)]
    return _unique(roots)


def _pinned_root(pin: dict | None, settings: dict, recorded: str | None, common_dir, candidates: list[str]) -> str | None:
    """The first of `candidates` whose hook scripts, armed on the recorded start path, leave the local settings file
    hashing as the pin holds it: the skill root the pinned hook commands name. None where no candidate does."""
    pinned = None if pin is None else pin["manifest"].get(pin_common.LOCAL_SETTINGS)
    for root in candidates if pinned is not None else ():
        armed = launch_steps.armed_settings(settings, recorded or "", common_dir, skill_root=root)
        if pin_common.local_settings_hash(json.dumps(armed).encode()) == pinned:
            return root
    return None


# This script's own file name, the one each copy's scripts folder holds.
_NAME = os.path.basename(__file__)


def _rearm_command(root: str) -> str:
    """`rearm.py` of the skill copy at `root`, as the operator types it."""
    return f"uv run --no-config {shlex.quote(root)}/scripts/{_NAME}"


def _other_copy(elsewhere: list[tuple[str, str]], this_root: str) -> str:
    named = "; and ".join(f"{where} name the skill copy at {root}" for root, where in elsewhere)
    commands = " or ".join(f"`{_rearm_command(root)}`" for root, _where in elsewhere)
    return (
        f"{named}, not this one at {this_root}, and that copy holds its own rearm.py: re-armed from this copy, the "
        "hooks would name scripts other than the ones the session's kernel calls name. It re-arms nothing and writes "
        f"nothing. The way out: type {commands} in a terminal outside the session."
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
    try:
        return subprocess.run(
            ["/bin/sh", "-c", command], cwd=top, input=json.dumps(call), capture_output=True, text=True, timeout=_TIMEOUT
        )
    except subprocess.TimeoutExpired:
        # A guard that never ends blocks every call as one that cannot start does: it does not pass. No exit status.
        return subprocess.CompletedProcess(command, None, "", f"the guard did not end within {_TIMEOUT} s")


def _commands(settings: dict, event: str, hook: str) -> list:
    """The command of each item under `event` that names the hook `hook`, in file order."""
    return [
        item.get("command")
        for group in settings.get("hooks", {}).get(event, [])
        for item in group.get("hooks", [])
        if hook in str(item.get("command"))
    ]


def _guard_commands(settings: dict) -> list:
    """The command of each item under PreToolUse that names the guard, in file order."""
    return _commands(settings, "PreToolUse", launch_steps.GUARD_HOOK)


def _faults(armed: list, expected: str, started: subprocess.CompletedProcess, stops: list, expected_stop: str) -> list[str]:
    """What keeps UCG's hooks from being sound, each said once: the guard entries not the kernel start form on the
    recorded start path, once; that command not starting and passing its own check on the probe call; the Stop hook
    entries not that form, once; or the Stop hook script that command names not there. The Stop hook is judged by its
    written form and never started, since it books a turn while a story is current."""
    faults = []
    if armed != [expected]:
        faults.append("the guard command there is not the kernel start form on the recorded start path, once")
    if started.returncode is None:
        faults.append(f"the guard command on the recorded start path, started on a probe call, did not end within {_TIMEOUT} s")
    elif started.returncode != 0:
        faults.append("the guard command on the recorded start path, started on a probe call, does not start and pass its own check")
    if stops != [expected_stop]:
        faults.append("the Stop hook command there is not the kernel start form on the recorded start path, once")
    elif not os.path.isfile(shlex.split(expected_stop)[4]):
        faults.append("the Stop hook command names a script where no file is")
    return faults


def _shown(seen: dict) -> str:
    """What it prints on stderr before it writes, from what it found (`seen`): the pin check's differences, every
    step-log entry since the last pin, what it will write, and the word it waits for."""
    lines = [
        f"{_SAID} re-arms UCG's hooks in {seen['settings_file']}: {'; '.join(seen['faults'])}. Before it writes "
        "anything, here is what it found.",
        "",
        f"The pin check's differences, the manifest now against pin copy 1, {seen['pin_file']}, input by input:",
    ]
    if seen["differences"] is None:
        lines.append("  none compared: pin copy 1 cannot be read or holds no manifest")
    elif not seen["differences"]:
        lines.append("  none: every input is as the pin holds it")
    for difference in seen["differences"] or ():
        note = ""
        if difference["input"] == pin_common.LOCAL_SETTINGS and seen["hooks_only"]:
            note = ", only in UCG's hook commands"
        elif difference["input"] == pin_common.LOCAL_SETTINGS and seen["pinned_elsewhere"]:
            note = f", only in UCG's hook commands, which the pin holds naming the skill copy at {seen['pinned_elsewhere']}"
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
    # A linked worktree shares the common dir, but not the local settings file UCG's hooks run from.
    if _git_dir(top) != os.path.realpath(common_dir):
        return _refuse(_linked_worktree(top, common_dir))
    settings_file = os.path.join(top, pin_common.LOCAL_SETTINGS)
    if not pin_common.has_pin(common_dir):
        return _refuse(_no_witness(settings_file))
    settings = launch_steps.read_settings(top)
    recorded = start_check.recorded_start_path(common_dir)
    pin = pin_common.read_pin(common_dir)
    # The skill copy the armed hooks name, and the one the pinned hook commands name, where either is not this copy.
    this_root = launch_steps.SKILL_ROOT
    armed_roots = _armed_roots(settings)
    personal = pin_common.personal_skills_folder()
    candidates = _unique(
        [
            this_root,
            *armed_roots,
            *(os.path.join(top, *copy) for copy in _INSTALL_COPIES),
            *([os.path.join(personal, _SKILL)] if personal is not None else []),
        ]
    )
    pinned_root = _pinned_root(pin, settings, recorded, common_dir, candidates)
    pinned_elsewhere = pinned_root if pinned_root is not None and not _same_root(pinned_root, this_root) else None
    named = [(root, f"UCG's hook commands armed in {settings_file}") for root in armed_roots]
    if pinned_elsewhere is not None and not any(_same_root(pinned_elsewhere, root) for root in armed_roots):
        named.append((pinned_elsewhere, "the hook commands the pin holds"))
    elsewhere = [
        (root, where)
        for root, where in named
        if not _same_root(root, this_root) and os.path.isfile(os.path.join(root, "scripts", _NAME))
    ]
    if elsewhere:
        return _refuse(_other_copy(elsewhere, this_root))
    expected = launch_steps.hook_command(recorded or "", launch_steps.GUARD_HOOK, common_dir)
    expected_stop = launch_steps.hook_command(recorded or "", launch_steps.STOP_HOOK, common_dir)
    started = _probe(expected, top, settings_file)
    armed = _guard_commands(settings)
    faults = _faults(armed, expected, started, _commands(settings, "Stop", launch_steps.STOP_HOOK), expected_stop)
    if not faults:
        return _refuse(_sound(settings_file, recorded))
    if pin_common.opt_in_state(common_dir).state == pin_common.BROKEN:
        return _refuse(_broken_pin(common_dir))
    segment = pin_common.current_segment(common_dir)
    pin_file = ucg_records.record_path("pin-copy-1", common_dir)
    # With no segment there is no plan-row record: its path names none, and it is absent.
    differences = None if pin is None else pin_common.differences(pin["manifest"], pin_common.manifest(top, str(segment)))
    # The local settings file as a re-arm on the recorded start path would leave it, hashed as the manifest hashes it:
    # the pinned hash when the file differs from the pinned one only in UCG's hook commands.
    rearmed_hash = pin_common.local_settings_hash(json.dumps(launch_steps.armed_settings(settings, recorded or "", common_dir)).encode())
    hooks_only = pin is not None and pin["manifest"].get(pin_common.LOCAL_SETTINGS) == rearmed_hash
    others = [d["input"] for d in differences or () if not (hooks_only and d["input"] == pin_common.LOCAL_SETTINGS)]
    if pin is None:
        no_pin = f"pin copy 1, {pin_file}, cannot be read or holds no manifest, so no input could be compared with the pinned one"
    elif pinned_elsewhere is not None:
        # The pinned hook commands name another skill copy: re-armed on this one, the file differs from the pinned one
        # in those commands, and no pin is written over a changed skill copy.
        no_pin = (
            f"the pinned hook commands name the skill copy at {pinned_elsewhere}, not this one at {this_root}, and no pin "
            "is written over a changed skill copy"
        )
        rest = [name for name in others if name != pin_common.LOCAL_SETTINGS]
        if rest:
            no_pin += "; these inputs differ from the pinned ones too: " + ", ".join(f"`{name}`" for name in rest)
    elif others:
        no_pin = "these inputs differ from the pinned ones other than in UCG's hook commands: " + ", ".join(f"`{name}`" for name in others)
    else:
        no_pin = None
    reason = _HOOKS_REARMED if recorded is not None and os.path.exists(recorded) else _INTERPRETER_GONE
    start, log = launch_steps.step_log_since(common_dir, segment)
    since = log[start:]
    seen = {
        "faults": faults,
        "pinned_elsewhere": pinned_elsewhere,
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
    not_typed = _not_typed()
    if not_typed is not None:
        return _refuse(not_typed)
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
