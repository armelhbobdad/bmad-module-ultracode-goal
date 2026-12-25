#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""The one recovery command for UCG's armed hooks, typed by the operator in a
terminal, outside the session:

    uv run --no-config <skill-root>/scripts/rearm.py

from the folder a segment launch armed UCG's hooks in (the
project root of the main checkout or of a linked worktree a launch ran in),
from any folder below it that lies in no other checkout, or from any linked
worktree where the main checkout's hooks run, as Claude Code runs them in every
one. `--no-config`
keeps a `.python-version` or a `uv.toml` of the project from choosing the
interpreter uv starts it on. It takes no argument.

It works on the nearest folder at or above the one it is typed in, and no
higher than the top of that folder's checkout, that an
arming entry of any segment record names (``armed_checkout``), or for which one
of the local settings files Claude Code reads there
(``settings_layers.local_files``: in a linked worktree the main checkout's and the
worktree's own) holds UCG's hook commands for this repository's git common dir, or,
in whatever form, stands in a folder such an entry names. Where there is none, it
refuses, writes nothing and names each checkout the segment records name as
armed that still exists, never one that is gone; where none exists, it
names preflight's segment launch as the way out.

Of the two files of a linked worktree it judges, probes and compares with the pin the
one the pin reads, the main checkout's where that one holds UCG's hooks, and arms the
ones a launch there would arm: that one; the worktree's own too, first, where it holds
the same commands; or the worktree's own alone where it alone holds them. Where the
worktree's own holds other commands of UCG's than the main checkout's, it leaves that
file as it is, and names it with the way out, which only the operator can take
(``settings_layers.two_guards``), in what it shows, in its closing line and where it
refuses sound hooks. The other inputs it compares in the folder it works on. "The local
settings file" below is the one the pin reads. Where either file is there and holds no
JSON object, it refuses, naming it, since what to arm is not known then.

It runs where UCG's armed hooks cannot start or refuse their own start: the
recorded start path gone or not executable, an interpreter there that fails
the guard's start-time self-check, a guard command not in the kernel start
form, or one that names a hook script where no file is. It tells those apart
from sound hooks by three readings:

- the guard command it would arm itself, rendered as the launch renders it
  (`launch_steps.hook_command`: the recorded start path, this copy's hook
  script and the repository's git common dir), started through the shell as
  Claude Code starts a hook command, on a probe call (a Read of the local
  settings file), exits 0: the guard starts and passes its own check. The
  probe runs under a UTF-8 locale (``_PROBE_LOCALE``), whatever the
  terminal's: a guard that refuses the codec of the terminal's locale is no
  fault a re-arm mends, since its fix is Claude Code started under a UTF-8
  locale. A probe that does not end within ``_TIMEOUT`` seconds is stopped
  and read as one that does not pass;
- the guard entries of the local settings file are that command, once, byte
  for byte, on a matcher that selects every tool and with
  ``"onFailure": "block"``, as the hooks check of every story start reads
  them (``_entry_faults``);
- the Stop hook entries are the Stop hook command it would arm, once, byte
  for byte, and the script it names is there: judged by its written form, the
  Stop hook is never started, since it books a turn while a story is current.

The start path those readings take is the recorded one; where no segment
record that reads holds one, it is the start path the armed guard command
names, its first word where that is an absolute path, never an empty one, and
where it names none either there is none to probe and the hooks read as
needing a re-arm.

When all three hold, the hooks are sound: it refuses with exit 1 and writes
nothing; where no segment record that reads holds a start path, it names the
next step there, as below.

Each entry of a segment record that arms the hooks (a launch's first entry,
a pin break's, a re-arm's) records the real path of a checkout
(``armed_checkout``), the one a launch or a pin break was made in, and the one whose
local settings file a re-arm wrote, the main one where it wrote both; the place of the
project below the top of that checkout (``armed_place``), ``.`` at the top, by which the
folders the record holds are found in another checkout; and the skill root its hook
commands name (``skill_root``). An install holds two copies of the skill,
under `.claude/skills/` and under `_bmad/ucg/`. The skill root a re-arm
names is, in this order: the first copy UCG's armed hook commands name by an
absolute path whose hook scripts are there; else the copy the current
segment's record names, where its hook scripts are there; else this copy.
Where that root is another copy that holds its own `rearm.py`, it refuses
before the word and names that copy's command as the operator types it,
since a re-arm from this copy would point the hooks at scripts the session's
kernel calls do not name; both copies choose alike, so neither sends the
operator to the other. Otherwise it re-arms on the root it chose, this copy
or one that holds the hook scripts and no `rearm.py` (``launch_steps.arm``
takes that root). A copy holds a hook script only where it is a regular file
this account can read. Where no copy holds the hook scripts, this one
included, it refuses before the word, naming each file that is missing or
that this account cannot read, and as the way out the skill installed again,
typed in the project root it found (the folder whose local settings file it
would re-arm), or, for a file that cannot be read, its permissions put back,
rather than re-arm hooks that name a script that cannot start on a new
interpreter. Where the records name another copy
for the hook commands the pin holds (one gone since), it writes no pin,
naming both copies. A hook item of UCG's hooks whose command is no string,
or holds a NUL character, is refused, naming the file; a local settings file
on the way up whose hook command holds one is read as one that holds no hook
command of UCG's for this repository.

On a pin the pin library reads as broken (``opt_in_state``), the
two pin copies differing among them, it refuses, says what differs and names
the way out, a broken-state ruling in the step log, which the next segment
launch consumes: the step of `/ucg-resolve` that writes it, with the line the
operator appends in a terminal outside the session only where no armed guard
of UCG's can write that step's handoff slot (``launch_steps.way_to_entry``);
and, where the step log already holds a broken-state ruling no launch has
consumed, the one entry that lets a launch write a new pin over the pair, that
launch alone. Where the pair reads broken only as a launch or a pin break stopped
while it wrote the pin left it (``launch_steps.half_written``), it names the
segment launch that is due instead, which completes the pin with no broken-state
ruling, as preflight reads that pair. Where no checkout the segment records
name as armed still exists, it names preflight's segment launch from the
project root, after that broken-state ruling on a broken pin, and after a
boundary declaration where no launch is due. On a repository with no pin witness, which no 9.0.0 launch has
pinned, there is no recorded interpreter: it refuses with exit 1, writes
nothing and names the way out, with the local settings file that holds hook
entries of UCG's, an 8.x release's among them, the nearest at or above the
folder it was typed in and no higher than the top of its checkout.

Otherwise, before it writes anything, it prints on stderr the pin check's
differences: the manifest now (``pin_common.manifest``) against the one pin
copy 1 holds, each input that differs with its pinned hash and its hash now,
the local settings file noted where it differs only in UCG's hook commands
(where the file, re-armed on a start path and from a skill copy an arming may
have pinned it with, as a launch reads it (``launch_steps.rearmed_hashes``),
or on the start path the probe took, would hash as pinned);
then every step-log entry since the last pin (from the latest step-log
listing of the current segment, as launch step 10 reads it), and what it
will write, each allow rule for a command of `allowlist_commands` by its
text, or the line that says that it writes none and why. Then it waits for the
word it shows, ``rearm``, typed on stdin and ended by Enter: any other input,
none included, ends it with exit 1 and nothing written. It reads the word only
from a terminal, outside a Claude
Code session: where its standard input is not a terminal, or where
``CLAUDECODE`` is set in its environment (Claude Code sets it in every
process a session starts), it refuses before it shows the word, writes
nothing, and says to type it in a terminal outside the session. These two
checks stop a session's undisguised call, not a disguised one: a call that
unsets ``CLAUDECODE`` and supplies a pseudo-terminal, through a wrapper whose
payload splits the script's name with quotes or a script the session wrote,
reaches the word. That stays within the limits the guard states, which leave
out a name the command does not hold whole and a program that starts a
kernel script from a command it reads elsewhere.

Given the word, it takes the launch lock (``launch_steps.launch_lock``) and
reads the current segment, both pin copies and both pin-history copies again
under it: where a segment launch changed them while it waited, it writes
nothing and refuses, naming itself again as the next step. Otherwise, under
the lock, it re-arms the hooks: launch step 3 keeps the start path the
probe took when the probe passed, the interpreter there then passing the
self-check, and chooses one inside the tested range otherwise; launch step 4
rewrites both hook commands and the allow rule in the kernel start form,
naming the hook scripts of the root it chose, in each file it arms
(``written`` in what it prints on stdout), and in the same write the allow rule
of each entry of `allowlist_commands` that the run values of the current
segment's record hold (``entry_rules`` there), so that a rule taken out by hand
stands again. Where that record holds no such key, or no list of texts under it,
and where no segment record reads, it writes the kernel's own allow rule alone,
and one line says so three times: before the word, before the closing line, and
on stdout (``allowlist_commands_fallback``). It appends one entry, ``rearm``, to the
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
  manifest. It says too that the next story start shows this as a failed
  check, and names the re-pin that takes what differs as pinned
  (``pin_common.RE_PIN``), but where no segment record is there to start a
  story under.

Where no segment folder holds a record that reads it appends no entry and
writes no pin, since no record is there to carry one, and it hashes the pin's
plan-row record input from the segment pin copy 1 names. It says which next
step works: preflight's segment launch, due there, which takes the re-armed
local settings file as the pinned one where it differs from it only in UCG's
hook commands, since every arming rewrites them; a pin-break ruling first,
named as the step of `/ucg-resolve` that writes it, where another input
differs; and a broken-state ruling first where the pin pair reads as broken.
The guard refuses every kernel call but preflight and resolve_write.py until a
launch writes a segment record. It prints what it found and what it wrote as
one JSON object on stdout, and one closing line on stderr, the last one, with
the line on the allow rules before it where there is one, and exits 0.

It never starts the Stop hook, which books a turn while a story is current:
step 4 rewrites its command with the guard's.

In a moved or a copied repository folder, whose pin copy 1 records another
common dir (``ucg_records.old_place``), the pin reads as broken until a
broken-state ruling and the launch that consumes it, and no segment record lies
under the folder's own state root. There it works on the nearest folder at or above
the one it is typed in, no higher than the top of its checkout, for which the local
settings file the pin reads holds UCG's hook commands, and re-arms them only where those
commands name a skill folder that is gone, as after a move of a folder that holds
its skill copy: with this copy's hook scripts, passing as their scalar the common
dir pin copy 1 records, so that the guard they start reads the records left
under the state root pin copy 1 names and writes its handoff slots there. It
shows the differences against pin copy 1 (the plan-row record read below that
root), every step-log entry of that root since its last pin and of the current
one, and waits for the word; under the launch lock it reads the records of both
roots again. The entries whose allow rules it writes are those of the current segment's
record there. The start path is the one recorded there while the guard starts and
passes its check on it, else one launch step 3 chooses. Where it changes, the
``rearm`` entry goes to that record, the one that guard reads, only where the old
common dir is gone (a move); where it is still there (a copy) it refuses and
writes nothing, naming the start path, that record and that common dir, and says
to type rearm.py in the original first. It writes no pin and no pin-history
entry, and names the next step: the broken-state ruling in `/ucg-resolve`,
answered in a new Claude Code session opened in that folder, then the launch
that consumes it; or that launch alone where such a ruling already waits in the step
log. Where the hook commands name a skill folder that is
there, as in a copy, it refuses, says so, and names the ruling; so it does where
no settings file there holds UCG's hook commands, and where the state root of the
old common dir holds no pin a guard armed for it would find. Each names the ruling
as the step of `/ucg-resolve` that writes it, with the line the operator appends
where no armed guard of UCG's can write that step's slot.

A refusal on a file of the records that names a folder, or a link that leads
nowhere, at the launch lock's place, or a file at the state root's, names what
stands there and says to move it away (``launch_steps.in_the_way``).

It writes no compiled module (``__pycache__``) into the skill copy it runs
from, before the word or after it.

A refusal is one line on stderr, `UltraCode-Goal: rearm.py refuses: <reason>`,
with exit 1 and nothing on stdout: the hooks are sound, the repository holds no
pin witness, it was typed in a checkout other than the armed one, a hook item
of UCG's hooks holds a command that is no string, the hooks or the record
name another skill copy that holds its own rearm.py, no skill copy holds the
hook scripts, the pin reads as broken, an
input the pin hashes cannot be read, its standard input is not a terminal or
it runs inside a Claude Code session, the word was not typed,
no candidate is inside the range, the local settings file cannot be
rewritten, the folder lies in no repository, the state root's base cannot be
placed, a newer release wrote the pin, the step log or a segment record or a
step-log listing it reads holds an entry a newer release wrote or does not read
as a log (``launch_steps.refuse_unreadable_logs``, read before it shows anything
and again under the launch lock before it writes), a launch changed the records
while it waited for the word, or a file or folder of the records cannot be read
or written (an OSError, named with its path as preflight names one). Each way
out that names a command to run again names this one.

Before any of that, right after its version check and before it reads
anything, it refuses to start where its filesystem encoding is not UTF-8
(``start_check.encoding``): below Python 3.15, a start in a terminal whose
locale's codec is another (GB18030, Big5 and the like) cannot read the paths
UCG records in UTF-8 as they are, so it would misread the records. The line,
`UltraCode-Goal: rearm.py refuses to start: <cause>; <fix>.`, names the codec
and the fix, this command typed again under a UTF-8 locale, with exit 1: by
its path from the folder it was typed in where that path is ASCII
(`LC_ALL=C.UTF-8 uv run --no-config .claude/skills/ultracode-goal/scripts/rearm.py`),
else the command typed with `LC_ALL=C.UTF-8` in front, the absolute path
only as a fallback.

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

# Then it refuses on a Python outside the tested range, and on a filesystem
# encoding other than UTF-8, in one line naming its own fix, before it reads
# anything (lib/start_check.py). It runs no start-form self-check: it is the
# command typed where the kernel start form cannot start.
from lib import start_check

start_check.version(1, __file__)
start_check.encoding(1, __file__)

import argparse
import json
import os
import shlex
import stat
import subprocess
from pathlib import Path

from lib import launch_steps, pin_common, record_io, settings_layers, ucg_records

# How long the probe call may take, as long as a launch step's own process.
_TIMEOUT = 120
# The session id the probe call carries.
_PROBE_SESSION = "ucg-rearm-probe"
# The locale the probe call runs under: one whose codec is UTF-8, as UCG needs below Python 3.15. Where the system has
# no such locale, Python starts in the C locale, which runs in UTF-8 mode.
_PROBE_LOCALE = "C.UTF-8"
# The way out a launch step's refusal names, and the one this command names in its place.
_LAUNCH_AGAIN = "then run preflight again"
_REARM_AGAIN = "then type rearm.py again"
# The word it shows and waits for on stdin before it writes anything.
WORD = "rearm"
# The variable Claude Code sets in the environment of every process a session starts. With the terminal check it
# stops a session's undisguised call, not a disguised one that unsets it and supplies a pseudo-terminal (a name split by
# quotes in a wrapper's payload, a script the session wrote), which stays within the guard's stated limits.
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


def _sound(settings_file: str, start: str, named: str) -> str:
    return (
        f"the hooks are sound: UCG's guard and Stop hook commands in {settings_file} are the kernel start form on "
        f"{named} {start}, once each, the guard's on every tool with `\"onFailure\": \"block\"`, the Stop hook's script is "
        "there, and the guard, started through the shell on a probe call, starts and passes its own check. It re-arms "
        "nothing and writes nothing."
    )


def _armed_start(settings: dict) -> str | None:
    """The start path the first of UCG's guard commands in `settings` that names one names: its first word, where that
    is an absolute path. None where none does."""
    for command in _guard_commands(settings):
        try:
            words = shlex.split(command)
        except ValueError:
            continue
        if words and os.path.isabs(words[0]):
            return words[0]
    return None


def _armed_checkouts(common_dir, root: Path | None = None) -> list[str]:
    """The real path of each checkout an arming entry of any segment record that reads names (`armed_checkout`), the
    latest segment's first, each once. With `root`, of the records below that state root (ucg_records.old_root)."""
    named: list[str] = []
    for segment in pin_common.segments_latest_first(common_dir, root):
        for entry in reversed(pin_common.segment_entries(common_dir, segment, root) or []):
            checkout = entry.get(launch_steps.ARMED_CHECKOUT_KEY)
            if isinstance(checkout, str) and os.path.realpath(checkout) not in named:
                named.append(os.path.realpath(checkout))
    return named


def _runs_ucg_hooks(checkout: str) -> bool:
    """Whether Claude Code runs a hook command of UCG's in `checkout`, in any form: whether the local settings files it reads
    there, the main checkout's in a linked worktree among them, read and hold one."""
    return settings_layers.local_files(checkout).state not in (settings_layers.NEITHER, settings_layers.UNTOLD)


def _holds_ucg_hooks(settings_file: Path, common_dir) -> bool:
    """Whether the local settings file at `settings_file` holds a hook command of UCG's that names this repository's git
    common dir as one of its words, as each command an arming writes does."""
    try:
        settings = json.loads(pin_common.file_bytes(settings_file).decode("utf-8"))
        commands = [
            command
            for event, hook in (("PreToolUse", launch_steps.GUARD_HOOK), ("Stop", launch_steps.STOP_HOOK))
            for command in _commands(settings, event, hook)
        ]
    except (OSError, ValueError, AttributeError, TypeError):
        return False
    for command in commands:
        try:
            words = shlex.split(command) if isinstance(command, str) else []
        except ValueError:
            continue
        if any(os.path.isabs(word) and "\0" not in word and ucg_records.same_common_dir(word, common_dir) for word in words):
            return True
    return False


def _chosen_folder(here: str, top: str, armed: list[str], common_dir) -> str | None:
    """The folder a re-arm works on: the nearest folder at or above `here` and no higher than the top of its checkout,
    `top`, that an arming entry of a segment record names (`armed`), or for which one of the local settings files Claude
    Code reads there (settings_layers.local_files) holds UCG's hook commands for this repository's git common dir, or
    lies in a folder of `armed` and holds hook commands of UCG's in any form, or does not read; None where there is
    none."""
    folder = Path(os.path.realpath(here))
    for candidate in (folder, *folder.parents):
        files = settings_layers.local_files(candidate)
        if str(candidate) in armed or any(_holds_ucg_hooks(path, common_dir) for path in files.files):
            return str(candidate)
        if files.state != settings_layers.NEITHER and os.path.realpath(files.root) in armed:
            return str(candidate)
        if candidate == Path(top):
            break
    return None


def _needs_ruling(common_dir) -> bool:
    """Whether the pin library reads the pin pair as broken in a way only a broken-state ruling lets a launch write
    over: broken, and half-written by no launch and no pin break the launch that is due completes
    (launch_steps.half_written)."""
    return pin_common.opt_in_state(common_dir).state == pin_common.BROKEN and launch_steps.half_written(common_dir) is None


def _waits(common_dir, kind: str) -> str | None:
    """The kind, in words, of the entry the step log already holds that lets the launch that is due write a new pin, where
    a way out names an entry of `kind`; None where there is none. Over a pair the pin library reads as broken, where that
    is a broken-state ruling, only such a ruling does (launch_steps.clearing_entry); over changed inputs, where it is a
    pin-break ruling, the last entry a launch consumes does, whatever its kind."""
    if kind == launch_steps.BROKEN_STATE_RULING:
        entry = launch_steps.clearing_entry(common_dir)
    else:
        entry = next((entry for entry, _digest in reversed(launch_steps.pending_entries(common_dir))), None)
    return None if entry is None else entry["entry"].replace("-", " ").replace("broken state", "broken-state").replace("pin break", "pin-break")


def _entry_then_launch(common_dir, folders, kind: str, named: str) -> str:
    """The words of a way out that is a step-log entry of `kind`, `named`, and the segment launch that consumes it: the
    step of `/ucg-resolve` that writes that entry (launch_steps.way_to_entry), its line only where no armed guard can
    write that step's slot; and, where an entry that waits already lets the launch write a new pin, that launch alone,
    since no second one is needed (_waits). The words end where the caller says what the launch does."""
    waits = _waits(common_dir, kind)
    if waits is not None:
        return f"preflight's segment launch, since the step log already holds a {waits} no launch has consumed; that launch"
    return f"{named}: {launch_steps.way_to_entry(kind, common_dir, folders)}; then preflight's segment launch, which"


def _no_armed_folder(here: str, top: str, armed: list[str], common_dir) -> str:
    """The refusal where no folder from `here` up to its checkout's top is one a re-arm works on. Of the checkouts the
    segment records name as armed that still exist, it names those UCG's hooks still run in, and all of them, as records
    alone, where they run in none; never one that is gone. Where none still exists, the way out
    is preflight's segment launch from the project root, which arms UCG's hooks there: with the way out for a broken
    pin before it where the pin library reads the pin pair as broken and no stopped launch or pin break left it
    half-written (_needs_ruling), and, where no launch is due
    (launch_steps.launch_due), with a boundary declaration before it, which makes one due."""
    folders = launch_steps.folders_up(here, top)
    said = (
        f"it was typed in {os.path.realpath(here)}, and no folder from there up to the top of its checkout, {top}, "
        "holds a local settings file a segment launch armed, as the segment records name them, or one holding UCG's "
        "hook commands for this repository. It re-arms nothing and writes nothing."
    )
    existing = [checkout for checkout in armed if os.path.isdir(checkout)]
    if existing:
        again = "The way out: type rearm.py again from that folder, or from a folder below it that lies in no other checkout."
        holding = [checkout for checkout in existing if _runs_ucg_hooks(checkout)]
        if holding:
            return (
                f"{said} UCG's hooks run in {', or in '.join(holding)}, the checkout a segment launch armed, as the segment "
                f"records name it. {again}"
            )
        return (
            f"{said} A segment launch armed UCG's hooks in {', or in '.join(existing)}, as the segment records name it, and "
            f"no local settings file Claude Code reads there holds them now, or one does not read. {again}"
        )
    gone = said + _none_left(common_dir)
    if _needs_ruling(common_dir):
        return (
            f"{gone} The pin library reads this repository's pin pair as broken, so a launch writes a new pin over it "
            f"{_ONLY_WITH_A_RULING}. The way out: "
            f"{_entry_then_launch(common_dir, folders, launch_steps.BROKEN_STATE_RULING, pin_common.BROKEN_PIN_WAY_OUT)} "
            "consumes it, writes a new pin and, started from the project root, arms UCG's hooks there."
        )
    if launch_steps.launch_due(common_dir):
        return f"{gone} The way out: preflight's segment launch from the project root, which is due and arms UCG's hooks there."
    return (
        f"{gone} No segment launch is due, since the latest segment holds a completed launch and the step log no entry "
        "a launch consumes, so preflight alone arms nothing. The way out: a boundary declaration in the step log, which "
        f"the next segment launch consumes: {launch_steps.way_to_entry(launch_steps.BOUNDARY_DECLARATION, common_dir, folders)}; "
        "then preflight's segment launch from the project root, which consumes it and arms UCG's hooks there."
    )


# When a launch writes a new pin over a pair the pin library reads as broken, and no stopped write left so.
_ONLY_WITH_A_RULING = "only where the step log holds a broken-state ruling no launch has consumed"


def _none_left(common_dir) -> str:
    """A sentence that says no checkout the segment records name as armed still exists, those a moved or a copied folder
    left behind among them; empty where one of these does, as the original of a copy."""
    root = ucg_records.old_root(common_dir)
    left = [] if root is None else _armed_checkouts(common_dir, root)
    return "" if any(map(os.path.isdir, left)) else " No checkout the segment records name as armed still exists."


# Said where no segment record that reads holds a start path: the guard refuses every kernel call but preflight and
# resolve_write.py until a launch writes a segment record, and that launch is due.
_NEXT_STEP = (
    "The next step is preflight's segment launch, due on a pinned repository whose latest segment holds no completed "
    "launch: it writes a new segment record, which the guard needs before it lets any other kernel call through"
)


def _launch_next(common_dir, folder: str, others: list[str]) -> str:
    """The next step that works where no segment record that reads holds a start path, `folder` being the one a re-arm
    works on: preflight's segment launch, which keeps the baseline where every input is as the pin holds it but UCG's
    hook commands, which every arming rewrites; after a pin-break ruling where the inputs `others` differ from the pinned
    ones other than in those commands; after a broken-state ruling where the pin library reads the pin pair as broken and
    no stopped launch or pin break left it half-written (_needs_ruling)."""
    if _needs_ruling(common_dir):
        return (
            f"The pin library reads this repository's pin pair as broken, so a launch writes a new pin over it "
            f"{_ONLY_WITH_A_RULING}. The next step: "
            f"{_entry_then_launch(common_dir, [folder], launch_steps.BROKEN_STATE_RULING, pin_common.BROKEN_PIN_WAY_OUT)} "
            "consumes it and writes a new segment record, which the guard needs before it lets any other kernel call "
            "through."
        )
    if others:
        return (
            "These inputs differ from the pinned ones other than in UCG's hook commands: "
            + ", ".join(f"`{name}`" for name in others)
            + ", and the segment launch takes changed files as its baseline only where a step-log entry accepts them. "
            "The next step: "
            + _entry_then_launch(common_dir, [folder], launch_steps.PIN_BREAK_RULING, "a pin-break ruling in the step log, which that launch consumes")
            + " consumes it, is due on a pinned repository whose latest segment holds no completed launch, and writes a "
            "new segment record, which the guard needs before it lets any other kernel call through."
        )
    return (
        f"{_NEXT_STEP}; it takes the local settings file as the pinned one where it differs from it only in UCG's hook "
        "commands, which every arming rewrites."
    )


def _broken_pin(common_dir, folder: str) -> str:
    """The refusal on a pin pair the pin library reads as broken, naming what differs, for a re-arm that works on
    `folder`."""
    copies = [ucg_records.record_path(name, common_dir) for name in ("pin-copy-1", "pin-copy-2")]
    histories = [ucg_records.record_path(name, common_dir) for name in ("pin-history-copy", "pin-history")]
    read = []
    for path in copies:
        try:
            read.append(pin_common.file_bytes(path))
        except OSError:
            read.append(None)
    if read[0] is None or read[0] != read[1]:
        what = f"the two pin copies differ: pin copy 1, {copies[0]}, and pin copy 2, {copies[1]}"
    else:
        what = (
            f"the two pin copies agree, but pin copy 1 serves another repository's common dir, or the two pin-history "
            f"copies, {histories[0]} and {histories[1]}, do not agree or hold no entry"
        )
    return (
        f"the pin library reads this repository's pin as broken, since {what}. A re-arm would write both pin copies "
        "from pin copy 1 alone and hide that, so it re-arms nothing and writes nothing. The way out: "
        f"{_entry_then_launch(common_dir, [folder], launch_steps.BROKEN_STATE_RULING, pin_common.BROKEN_PIN_WAY_OUT)} consumes it, "
        "writes a new pin and, started from the project root, arms UCG's hooks there."
    )


def _half_written_pin(stopped: tuple[str, str]) -> str:
    """The refusal on a pin pair the pin library reads as broken only as `stopped` (launch_steps.half_written), a segment
    launch or a pin break and its segment, left it: the segment launch that is due completes it."""
    what, segment = stopped
    return (
        f"the pin library reads this repository's pin pair as broken, but only as the {what} of "
        f"{segment}, stopped while it wrote the pin, left it, and the segment launch that is due completes the pin with "
        "no broken-state ruling. A re-arm would write both pin copies "
        "from pin copy 1 alone, so it re-arms nothing and writes nothing. The way out: preflight's segment launch from "
        "the project root, which is due, completes the pin and arms UCG's hooks there."
    )


def _records_now(common_dir) -> tuple:
    """What a launch changes and a re-arm reads before it waits for the word: the current segment, and the bytes of
    both pin copies and both pin-history copies, None for one that is absent."""
    return pin_common.current_segment(common_dir), tuple(_held(ucg_records.record_path(kind, common_dir)) for kind in pin_common.WITNESS_KINDS)


def _held(path: Path) -> bytes | str | None:
    """The bytes of the file at `path`; None where it is absent, and a word that says so where a pipe or a device stands
    there, whose read may never end: the pin library reads the pin pair as broken by it. Raises the OSError of any other
    read."""
    try:
        mode = os.stat(path).st_mode
        return path.read_bytes() if stat.S_ISREG(mode) or stat.S_ISDIR(mode) else "no file"
    except FileNotFoundError:
        return None


def _unusable(error: OSError) -> str:
    """The words of a refusal for `error`, an OSError on a file or folder of the records it reads or writes: the path,
    the system's reason and the way out, on one line, as preflight's are; or what stands where the launch lock or the
    state root belongs (launch_steps.in_the_way)."""
    stands = launch_steps.in_the_way(error, os.getcwd())
    if stands is not None:
        return f"{stands}, {_REARM_AGAIN}".replace("\n", " ")
    path = error.filename if error.filename is not None else "a file under the state root"
    reason = error.strerror or type(error).__name__
    return f"{path} cannot be read or written ({reason}); make it readable and writable for this account again, {_REARM_AGAIN}".replace("\n", " ")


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
    (`<root>/scripts/hooks/<hook>`), in file order, the guard's first, each once. A relative path, 8.0.0's form, names
    none (launch_steps.hook_roots)."""
    return _unique(launch_steps.hook_roots(settings))


def _hook_script_fault(path: str) -> str | None:
    """Why the hook script at `path` cannot be started: "hidden" where this account cannot search a folder on the way
    to it (_unsearchable), so whether it stands there cannot be told, "missing" where no regular file stands there,
    "unreadable" where this account cannot open it to read; None where it can be started."""
    if not os.path.isfile(path):
        return "hidden" if _unsearchable(path) is not None else "missing"
    try:
        with open(path, "rb"):
            pass
    except OSError:
        return "unreadable"
    return None


def _unsearchable(path: str) -> str | None:
    """The first folder on the way to `path` this account cannot search, a lookup of what `path` names in it refused
    for want of permission; None where there is none."""
    for step in (*reversed(Path(path).parents[:-1]), Path(path)):
        try:
            os.stat(step)
        except PermissionError:
            return str(step.parent)
        except OSError:
            return None
    return None


def _hook_scripts(root: str) -> list[str]:
    """The paths of the two hook scripts of the skill copy at `root`, the guard's first."""
    return [os.path.join(root, "scripts", "hooks", hook) for hook in (launch_steps.GUARD_HOOK, launch_steps.STOP_HOOK)]


def _has_hook_scripts(root: str) -> bool:
    """Whether the skill copy at `root` holds both hook scripts, each a regular file this account can read."""
    return all(_hook_script_fault(path) is None for path in _hook_scripts(root))


def _record_entries(common_dir, segment: str | None) -> list[dict]:
    """The entries of the record of the segment `segment`; none where there is no segment or it cannot be read."""
    if segment is None:
        return []
    path = ucg_records.record_path("segment-record", common_dir, segment_id=segment, name=pin_common.SEGMENT_RECORD)
    try:
        return record_io.read_lines(path, schema=pin_common.SEGMENT_SCHEMA)
    except (OSError, record_io.RecordError):
        return []


def _latest(entries: list[dict], key: str) -> str | None:
    """The text the latest of `entries` that holds one holds under `key`; None where none does."""
    return next((entry[key] for entry in reversed(entries) if isinstance(entry.get(key), str)), None)


def _pinned_root(common_dir, pin: dict | None) -> str | None:
    """The skill root the hook commands the pin holds name, as the records name it: in the record of the segment pin
    copy 1 names, the latest skill root recorded at or before the entry that carries the pin's digest (the entry that
    armed the hooks the pin hashed). None where no record names one."""
    if pin is None or not isinstance(pin.get("segment"), str) or not pin.get("pin_digest"):
        return None
    root = pinned = None
    for entry in _record_entries(common_dir, pin["segment"]):
        if isinstance(entry.get(launch_steps.SKILL_ROOT_KEY), str):
            root = entry[launch_steps.SKILL_ROOT_KEY]
        if entry.get(pin_common.PIN_DIGEST_KEY) == pin["pin_digest"]:
            pinned = root
    return pinned


def _chosen_root(settings: dict, settings_file: str, entries: list[dict], segment: str | None) -> tuple[str, str | None]:
    """The skill root a re-arm names, and what names it: the first copy UCG's armed hook commands name whose hook
    scripts are there; else the copy the current segment's record names, where its hook scripts are there; else this
    copy, named by nothing. Both copies of an install choose alike, so neither sends the operator to the other."""
    for root in _armed_roots(settings):
        if _has_hook_scripts(root):
            return root, f"UCG's hook commands armed in {settings_file} name"
    recorded = _latest(entries, launch_steps.SKILL_ROOT_KEY)
    if recorded is not None and _has_hook_scripts(recorded):
        return recorded, f"the record of the segment {segment}, which the last arming wrote, names"
    return launch_steps.SKILL_ROOT, None


# This script's own file name, the one each copy's scripts folder holds.
_NAME = os.path.basename(__file__)


def _rearm_command(root: str) -> str:
    """`rearm.py` of the skill copy at `root`, as the operator types it."""
    return f"uv run --no-config {shlex.quote(root)}/scripts/{_NAME}"


def _no_hook_scripts(root: str, settings: dict, entries: list[dict], project_root: str) -> str:
    """The refusal where no skill copy holds UCG's hook scripts: not the copy at `root`, this one, which the root choice
    fell back to, nor any copy UCG's hook commands in `settings` or the segment record `entries` name. A re-arm would
    point the hooks at a file that is not there, or that this account cannot read, so the way out is the skill
    installed again, typed in `project_root`, the folder whose local settings file the re-arm works on: the install
    updates the project of the folder it is typed in, and nothing below it. Where this account cannot search a folder
    on the way to a script, the install could not write there either, so giving that folder back its permissions comes
    first."""
    faults = {path: _hook_script_fault(path) for path in _hook_scripts(root)}
    missing = [path for path, fault in faults.items() if fault == "missing"]
    unreadable = [path for path, fault in faults.items() if fault == "unreadable"]
    hidden = [path for path, fault in faults.items() if fault == "hidden"]
    folders = " and ".join(_unique(filter(None, map(_unsearchable, hidden))))
    found = [
        *([f"no file stands at {' or at '.join(missing)}"] if missing else []),
        *([f"this account cannot read {' or '.join(unreadable)}"] if unreadable else []),
        *([f"this account cannot search {folders}, so it cannot tell whether {' and '.join(hidden)} are there"] if hidden else []),
    ]
    named = [*_armed_roots(settings), *filter(None, [_latest(entries, launch_steps.SKILL_ROOT_KEY)])]
    others = [other for other in _unique(named) if not _same_root(other, root)]
    elsewhere = (
        f", and neither does any other skill copy UCG's hook commands or the segment record name ({', '.join(others)})"
        if others
        else ""
    )
    permissions = (
        ", or, for a file this account cannot read, give it back the read permission it had"
        if unreadable
        else ""
    )
    lacks = "gives this account none of UCG's hook scripts" if hidden else "lacks UCG's hook scripts"
    first = (
        f"give {folders} back the permissions it had (this account must be able to search it), then, where the hook "
        "scripts are not there, "
        if hidden
        else ""
    )
    return (
        f"{'; '.join(found)}: this skill copy at {root} {lacks}{elsewhere}, so hooks re-armed from it "
        "would name a script that is not there or cannot be read, and could not start. It re-arms nothing and writes "
        f"nothing. The way out: {first}install the skill again (`npx bmad-module-ultracode-goal update`, typed in a terminal "
        f"outside the session, in the project root {project_root}){permissions}, then type `{_rearm_command(root)}` "
        "again where the hooks still do not start."
    )


def _other_copy(root: str, where: str, this_root: str) -> str:
    return (
        f"{where} the skill copy at {root}, not this one at {this_root}, and that copy holds its own rearm.py: "
        "re-armed from this copy, the hooks would name scripts other than the ones the session's kernel calls name. "
        f"It re-arms nothing and writes nothing. The way out: type `{_rearm_command(root)}` in a terminal outside the "
        "session."
    )


def _not_a_string(held: launch_steps.ArmedFrom) -> str | None:
    """The refusal for a hook item of UCG's hooks, in a file of `held` a re-arm would write, whose command is no string,
    which Claude Code cannot run, or holds a NUL character, which no path holds; None where there is none."""
    way_out = (
        "It re-arms nothing and writes nothing. The way out: mend that item by hand, or remove it, outside the session, "
        "then type rearm.py again."
    )
    found = [
        (settings_file, event, hook, command)
        for settings_file, settings in held.held.items()
        for event, hook in (("PreToolUse", launch_steps.GUARD_HOOK), ("Stop", launch_steps.STOP_HOOK))
        for command in _commands(settings, event, hook)
    ]
    for settings_file, event, hook, command in found:
        if not isinstance(command, str):
            return (
                f"a {event} hook item in {settings_file} names {hook} in a command that is no string but a JSON "
                f"{type(command).__name__}, which Claude Code cannot run and a re-arm cannot read. {way_out}"
            )
        if "\0" in command:
            return (
                f"a {event} hook item in {settings_file} names {hook} in a command that holds a NUL character, "
                f"which no path holds and a re-arm cannot read. {way_out}"
            )
    return None


def _names_ucg_hooks(path: Path) -> bool:
    """Whether the local settings file at `path` holds a hook item whose command names one of UCG's hook scripts, in
    any form: the kernel start form, or the `uv run` one an 8.x release armed."""
    try:
        settings = json.loads(pin_common.file_bytes(path).decode("utf-8"))
        events = settings.get("hooks", {}).values()
        commands = [item.get("command") for groups in events for group in groups for item in group.get("hooks", [])]
    except (OSError, ValueError, AttributeError, TypeError):
        return False
    return any(map(settings_layers.is_ucg_command, commands))


def _no_witness(here: str, top: str) -> str:
    """The refusal on a repository with no pin witness, naming the local settings file that holds UCG's hook entries, or
    both files of a linked worktree where both do, of the nearest folder at or above `here` for which one does
    (settings_layers.local_files), no higher than the top of its checkout, `top`."""
    held: list[str] = []
    folder = Path(os.path.realpath(here))
    for candidate in (folder, *folder.parents):
        held = [str(path) for path in settings_layers.local_files(candidate).files if _names_ucg_hooks(path)]
        if held or candidate == Path(top):
            break
    if not held:
        where = (
            f"the local settings file that holds them, outside the session (none from {folder} up to the top of its "
            f"checkout, {top}, holds a hook entry of UCG's)"
        )
    else:
        where = f"{' and from '.join(held)}, outside the session"
    return (
        "no 9.0.0 launch has pinned this repository, so there is no recorded interpreter to re-arm UCG's hooks on, "
        "and it writes nothing. The way out: run the launch (start a UCG run, whose preflight pins the repository and "
        "arms the hooks); where hook entries an 8.x release armed cannot start, so that Claude Code refuses every "
        f"tool call, remove them by hand from {where}, then run the launch."
    )


def _probe(command: str, folder: str, settings_file: str) -> subprocess.CompletedProcess:
    """The guard command `command` started through the shell, as Claude Code starts a hook command, from the folder
    `folder` a re-arm works on, on a Read of its local settings file, under a UTF-8 locale (_PROBE_LOCALE): exit 0
    when the guard starts and passes its own check."""
    call = {
        "hook_event_name": "PreToolUse",
        "session_id": _PROBE_SESSION,
        "tool_name": "Read",
        "tool_input": {"file_path": settings_file},
        "cwd": folder,
    }
    try:
        return subprocess.run(
            ["/bin/sh", "-c", command],
            cwd=folder,
            env=dict(os.environ, LC_ALL=_PROBE_LOCALE),
            input=json.dumps(call),
            capture_output=True,
            text=True,
            timeout=_TIMEOUT,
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


def _entry_faults(settings: dict) -> list[str]:
    """What keeps an entry of UCG's guard in `settings` from refusing every call it has to, whatever its command is, each
    said once, as the hooks check of every story start reads it (launch_steps.every_tool, refuses_when_it_fails)."""
    held = [
        (group.get("matcher"), item)
        for group in settings.get("hooks", {}).get("PreToolUse", [])
        for item in group.get("hooks", [])
        if launch_steps.GUARD_HOOK in str(item.get("command"))
    ]
    faults = []
    if not all(launch_steps.every_tool(matcher) for matcher, _item in held):
        faults.append("the guard there stands on a matcher that leaves tools out, so their calls go unchecked")
    if not all(launch_steps.refuses_when_it_fails(item) for _matcher, item in held):
        faults.append('the guard there is not armed with `"onFailure": "block"`, so a call it fails on goes through')
    return faults


def _faults(
    armed: list, expected: str | None, started: subprocess.CompletedProcess | None, stops: list, expected_stop: str | None, named: str, entries: list[str]
) -> list[str]:
    """What keeps UCG's hooks from being sound, each said once: the guard entries not the kernel start form on the
    start path the probe takes, `named` (the recorded start path, else the one the armed guard command names), once;
    what else is wrong with them, `entries` (_entry_faults);
    that command not starting and passing its own check on the probe call; the Stop hook entries not that form, once;
    or the Stop hook script that command names not there. With no start path (`expected` None) there is nothing to
    probe. The Stop hook is judged by its written form and never started, since it books a turn while a story is
    current."""
    if expected is None or started is None or expected_stop is None:
        return [
            "no segment record that reads holds a start path, and no guard command there names one by an absolute "
            "path, so there is no start path to probe"
        ]
    faults = []
    if armed != [expected]:
        faults.append(f"the guard command there is not the kernel start form on {named}, once")
    faults += entries
    if started.returncode is None:
        faults.append(f"the guard command on {named}, started on a probe call, did not end within {_TIMEOUT} s")
    elif started.returncode != 0:
        faults.append(f"the guard command on {named}, started on a probe call, does not start and pass its own check")
    if stops != [expected_stop]:
        faults.append(f"the Stop hook command there is not the kernel start form on {named}, once")
    elif not os.path.isfile(shlex.split(expected_stop)[4]):
        faults.append("the Stop hook command names a script where no file is")
    return faults


def _shown(seen: dict) -> str:
    """What it prints on stderr before it writes, from what it found (`seen`): the pin check's differences, every
    step-log entry since the last pin, what it will write, and the word it waits for."""
    lines = [
        f"{_SAID} re-arms UCG's hooks in {' and in '.join(seen['written'])}: {'; '.join(seen['faults'])}. Before it writes "
        "anything, here is what it found.",
        "",
        *([f"It leaves the worktree's own file as it is. {seen['guards']}", ""] if seen["guards"] else []),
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
        lines.append(f"  {difference['input']}: pinned {difference['pinned'] or 'none'}, now {difference['current'] or 'none'}{note}")
    lines += ["", f"Every step-log entry since the last pin ({len(seen['since'])}):"]
    lines += [f"  {json.dumps(entry)}" for entry in seen["since"]] or ["  none"]
    if "on" in seen:
        interpreter = seen["on"]
    elif seen["probe_exit"] == 0:
        interpreter = f"{seen['named']} {seen['probed']}, whose interpreter passes the self-check"
    elif seen["probed"] is None:
        interpreter = "the interpreter inside the tested range that launch step 3 chooses, since there is no start path to probe"
    else:
        interpreter = (
            f"the interpreter inside the tested range that launch step 3 chooses, since the guard command on "
            f"{seen['named']} does not start and pass its own check"
        )
    lines += [
        "",
        "What it writes once you type the word:",
        f"  UCG's hooks and the allow rule, in the kernel start form, on {interpreter};",
    ]
    if seen["entry_rules"]:
        lines.append(f"  the allow rule of each entry of {launch_steps.ALLOWLIST_KEY} in {seen['record']}, in each file that does not hold it yet:")
        # As JSON, so that no character of an entry breaks a line or moves the terminal's cursor.
        lines += [f"    {json.dumps(rule)}" for rule in seen["entry_rules"]]
    if "entry" in seen:
        lines.append(f"  {seen['entry']};")
    elif seen["segment"] is None:
        lines.append("  no segment-record entry, since no segment folder under the state root holds a record that reads;")
    else:
        lines.append(f"  an entry appended to the record of the segment {seen['segment']}, naming that interpreter;")
    if seen["no_pin"] is None:
        lines.append(f"  a new pin under that segment, with one pin-history entry of class ruling, reason {seen['reason']}.")
    else:
        lines.append(f"  no new pin, since {seen['no_pin']}.")
    if seen["no_rules"] is not None:
        lines += ["", seen["no_rules"]]
    lines += [
        "",
        f"{_SAID} writes nothing until you type the word {WORD} and press Enter; any other input ends it with nothing "
        "written.",
    ]
    return "\n".join(lines)


def _allowlisted(common_dir, segment: str | None, root=None) -> tuple[tuple[str, ...], dict]:
    """The commands a re-arm writes an allow rule for (launch_steps.allowlist_entries), from the run values the record of
    the segment `segment` holds in the repository whose git common dir is `common_dir`; and what it shows of them before
    the word (_shown): the record they are read from, the state root `root` named with it where one is given, their rules,
    and the line that says why there are none (launch_steps.no_allowlist), None where that record holds a list of texts."""
    values = launch_steps.recorded_workflow_values(common_dir, segment)
    if segment is None:
        segments = ucg_records.record_path("segment-record", common_dir, segment_id="any", name=pin_common.SEGMENT_RECORD).parent.parent
        record = f"a segment record, since none under {segments} reads"
    else:
        record = f"the record of {segment}{'' if root is None else f' under {root}'}"
    entries = launch_steps.allowlist_entries(values)
    return entries, {"record": record, "entry_rules": launch_steps.entry_rules(entries), "no_rules": launch_steps.no_allowlist(values, record)}


def _printed(shown: dict, closing: str, no_rules: str | None) -> None:
    """Print what it wrote, `shown`, as one JSON object on stdout, and `closing` on stderr; and `no_rules`, the line that
    says why it wrote no allow rule for the project's commands, in both, where it is not None: before `closing`, which
    stays the last line, since it names the next step."""
    print(json.dumps({"rearmed": shown if no_rules is None else {**shown, launch_steps.ALLOWLIST_FALLBACK: no_rules}}, indent=2))
    print(closing if no_rules is None else f"{no_rules}\n{closing}", file=sys.stderr)


def _not_given(seen: dict) -> str | None:
    """Show what it found, `seen`, and wait for the word: None where the operator typed it, else the refusal."""
    not_typed = _not_typed()
    if not_typed is not None:
        return not_typed
    print(_shown(seen), file=sys.stderr)
    typed = sys.stdin.readline()
    if typed.removesuffix("\n") == WORD:
        return None
    return (
        f"it read {json.dumps(typed)} where it waits for the word {WORD}, so it wrote nothing; type rearm.py again, "
        f"and the word {WORD}, to re-arm UCG's hooks"
    )


def _changed_files(held: launch_steps.ArmedFrom, folder: str) -> list[str]:
    """The local settings files of the checkout at `folder`, read again under the launch lock, that do not hold what `held`
    read there before it waited for the word; every one of them where they come to another state together."""
    now = launch_steps.read_settings(folder)
    if now == held:
        return []
    changed = [path for path in held.files.files if now.held.get(path) != held.held.get(path)]
    return [str(path) for path in changed or held.files.files]


def _changed_meanwhile(files: list[str] | None = None) -> str:
    """The refusal where the records, or the local settings files `files`, are not the ones it showed, read again under the
    launch lock."""
    if files:
        what = f"the local settings file {' and '.join(files)} changed"
        why = ", as when a session saves an approval there,"
        read = "file as it is"
    else:
        what, why, read = "a segment launch changed this repository's segment or pin pair", "", "records as they are"
    return (
        f"{what} while it waited for the word {WORD}{why or ','} "
        "so the differences it showed no longer hold, and it wrote nothing. The next step: type "
        f"`{_rearm_command(launch_steps.SKILL_ROOT)}` again in a terminal outside the session, which reads the "
        f"{read} now"
    )


# ---------------------------------------------------------------------------
# A moved or a copied repository folder
# ---------------------------------------------------------------------------


def _hooked_folder(here: str, top: str) -> str | None:
    """The nearest folder at or above `here`, no higher than the top of its checkout, `top`, for which the local settings
    file the pin reads (settings_layers.local_files) holds a hook command of UCG's that names a skill copy
    (launch_steps.hook_roots), whatever common dir it passes; None where none does."""
    for folder in launch_steps.folders_up(here, top):
        try:
            if launch_steps.hook_roots(json.loads(pin_common.file_bytes(settings_layers.local_files(folder).read).decode("utf-8"))):
                return folder
        except (OSError, ValueError, AttributeError, TypeError):
            continue
    return None


def _way_out_there(common_dir, folder: str) -> str:
    """The way out of a pin that reads as broken since the folder moved or was copied, for a refusal on `folder`: the
    segment launch alone where a launch stopped while it wrote the pin left it so (launch_steps.half_written)."""
    if not _needs_ruling(common_dir):
        return "The way out: preflight's segment launch from the project root, which is due, completes the pin and arms UCG's hooks there."
    return (
        "The way out: "
        f"{_entry_then_launch(common_dir, [folder], launch_steps.BROKEN_STATE_RULING, pin_common.BROKEN_PIN_WAY_OUT)} consumes it, "
        "writes a new pin and, started from the project root, arms UCG's hooks there."
    )


def _rearm_left_behind(here: str, top: str, common_dir, place: ucg_records.OldPlace) -> int:
    """Re-arm UCG's hooks in a repository folder pin copy 1 names another place for, `place`, as after a move of the
    folder: only where the hook commands of the nearest local settings file that holds some name a skill folder that is
    gone. They then name this copy's hook scripts and pass the common dir pin copy 1 records, so that the guard they start
    reads the records left under the old state root, and writes the handoff slots `/ucg-resolve` needs under it. It writes
    no pin and no pin-history entry, and names the broken-state ruling as the next step; the exit status."""
    old, root = place.common_dir, launch_steps.SKILL_ROOT
    pin = pin_common.read_pin(common_dir)
    folder = _hooked_folder(here, top)
    if folder is None:
        return _refuse(_no_armed_folder(here, top, [], common_dir))
    held = launch_steps.read_settings(folder)
    settings_file, settings, guards = str(held.files.read), held.settings, settings_layers.two_guards(held.files)
    not_a_string = _not_a_string(held)
    if not_a_string is not None:
        return _refuse(not_a_string)
    pin_file = ucg_records.record_path("pin-copy-1", common_dir)
    said = f"pin copy 1, {pin_file}, records the git common dir {old}, not this repository's, as after a move or a copy of the folder"
    named = _armed_roots(settings)
    gone = [each for each in named if not os.path.isdir(each) and _unsearchable(each) is None]
    if not gone:
        works = launch_steps.slot_writer(common_dir, [folder]) == os.path.realpath(folder)
        return _refuse(
            f"{said}, so the pin library reads this repository's pin as broken, and UCG's hook commands in {settings_file} "
            f"name the skill copy at {' and at '.join(named)}, which is there. "
            + ("UCG's hooks work there already, so it" if works else "Here it re-arms only hooks whose skill folder is gone, so it")
            + f" re-arms nothing and writes nothing.{_none_left(common_dir)} {_way_out_there(common_dir, folder)}"
        )
    if not _has_hook_scripts(root):
        return _refuse(_no_hook_scripts(root, settings, [], folder))
    # The guard finds the records by the common dir its command passes: where it would find no pin by that one, it could
    # write no slot, and the hooks would be armed for nothing.
    found = ucg_records.state_root(old)
    if found != place.state_root or not pin_common.has_pin(old):
        elsewhere = "" if found == place.state_root else f", but UCG looks for its records under {found} ({ucg_records.STATE_ROOT_VARIABLE} may have been set otherwise)"
        return _refuse(
            f"{said}, and the state root {place.state_root}{elsewhere}; a guard armed for that common dir finds no pin there, so "
            f"it could write no handoff slot. It re-arms nothing and writes nothing. {_way_out_there(common_dir, folder)}"
        )
    segment = pin_common.current_segment(old)
    launch_steps.refuse_unreadable_logs(old, segment)
    commands, allowlist = _allowlisted(old, segment, place.state_root)
    before = (_records_now(common_dir), _records_now(old))
    recorded = start_check.recorded_start_path(old)
    probed = recorded if recorded is not None else _armed_start(settings)
    started = None
    if probed is not None:
        started = _probe(launch_steps.hook_command(probed, launch_steps.GUARD_HOOK, old, root), folder, settings_file)
    passed = started is not None and started.returncode == 0
    # The search runs from a state root, and only the old one is there before the word is typed.
    chosen = launch_steps.choose_interpreter(top, place.state_root, {"start_path": probed} if passed else None)
    start = chosen["start_path"]
    # The guard takes the start path from the segment record it reads, so another one has to be on record there: under the
    # old state root, which is this folder's own past where the old common dir is gone, and another repository's where not.
    record = ucg_records.record_path("segment-record", old, segment_id=str(segment), name=pin_common.SEGMENT_RECORD)
    changes = recorded is not None and start != recorded
    if changes and os.path.lexists(old):
        return _refuse(
            f"{said}, and hooks armed here run on the start path the segment record {record} names, {recorded}, on which the "
            f"guard does not start and pass its own check. That record belongs to the repository whose git common dir is {old}, "
            "which is still there, so nothing is written to it from here. It re-arms nothing and writes nothing. The way out: "
            f"type rearm.py in the original first (`{_rearm_command(root)}`, typed in its checkout), which records a start path "
            "that starts, then type rearm.py again here."
        )
    segment_pinned = (pin or {}).get("segment")
    differences = None
    if pin is not None and isinstance(segment_pinned, str) and pin_common.SEGMENT_ID.fullmatch(segment_pinned):
        differences = pin_common.differences(pin["manifest"], pin_common.manifest(folder, segment_pinned, place.state_root))
    rearmed = launch_steps.rearmed_hashes(settings, common_dir, old)
    position, log = launch_steps.step_log_since(old, segment)
    since = [*log[position:], *launch_steps.step_log_entries(common_dir)]
    if changes:
        entry_line = f"an entry appended to the record of the segment {segment}, {record}, naming that interpreter"
    else:
        entry_line = f"no segment-record entry, since {'that start path is on record' if recorded is not None else 'no segment record holds a start path'} under {place.state_root}"
    not_given = _not_given(
        {
            "faults": [f"they name the skill copy at {' and at '.join(gone)}, which is gone, and {said}"],
            "pinned_elsewhere": None,
            "written": [str(path) for path in held.held],
            "guards": guards,
            "pin_file": pin_file,
            "differences": differences,
            "hooks_only": pin is not None and pin["manifest"].get(pin_common.LOCAL_SETTINGS) in rearmed,
            "since": since,
            "on": f"the start path {start}, naming this skill copy's hook scripts and passing the common dir {old}",
            "entry": entry_line,
            "no_pin": "the pin library reads the pin as broken until a broken-state ruling and the segment launch that consumes it",
            **allowlist,
        }
    )
    if not_given is not None:
        return _refuse(not_given)
    with launch_steps.launch_lock(common_dir):
        launch_steps.refuse_unreadable_logs(common_dir, None)
        launch_steps.refuse_unreadable_logs(old, segment)
        if (_records_now(common_dir), _records_now(old)) != before:
            return _refuse(_changed_meanwhile())
        if changed := _changed_files(held, folder):
            return _refuse(_changed_meanwhile(changed))
        written = launch_steps.arm(folder, common_dir, start, held, root, old, entries=commands)
        entry = None
        if changes:
            tools = launch_steps.tool_paths()
            entry = {"entry": _ENTRY, "written_at": record_io.utc_time(), **chosen, **tools, **launch_steps.armed_fields(held.files.root, root)}
            launch_steps.write_segment_record(old, segment, [entry])
    shown = {
        "found": {
            "recorded_start_path": recorded,
            "guard_commands": _guard_commands(settings),
            "start_path_probed": probed,
            "probe_exit": None if started is None else started.returncode,
            "probe_stderr": None if started is None else started.stderr[-2000:],
        },
        "interpreter": chosen,
        **written,
        "old_state_root": str(place.state_root),
        "segment": segment,
        "differences": differences,
        "step_log_entries": since,
        "segment_record_entry": entry,
        "pin_history_entry": None,
        "new_pin_digest": None,
    }
    appended = "" if entry is None else f", appended an entry naming it to {record}"
    closing = (
        f"{_SAID} re-armed UCG's hooks in {' and in '.join(written['written'])} on {start}{appended}, and wrote no pin and no "
        f"pin-history entry. {_next_there(common_dir, folder)}{' ' if guards else ''}{guards}"
    )
    _printed(shown, closing, allowlist["no_rules"])
    return 0


def _next_there(common_dir, folder: str) -> str:
    """The next step after a re-arm in a moved folder: the broken-state ruling, answered in a new Claude Code session
    opened in the folder whose hooks were armed, then the launch that consumes it; the launch alone where such a ruling
    waits already, or where that launch completes a pin a launch stopped while it wrote."""
    if not _needs_ruling(common_dir) or _waits(common_dir, launch_steps.BROKEN_STATE_RULING) is not None:
        return _way_out_there(common_dir, folder).replace("The way out", "The next step", 1)
    writer = launch_steps.slot_writer(common_dir, [folder])
    where = f", in a new Claude Code session opened in {writer}" if writer is not None else ""
    return (
        "The pin library reads the pin as broken until a ruling clears it. The next step: "
        f"{pin_common.BROKEN_PIN_WAY_OUT}: {pin_common.resolve_step(launch_steps.BROKEN_STATE_RULING, common_dir, writer is not None, where)}; "
        "then preflight's segment launch, which consumes it, writes a new pin and arms UCG's hooks for the folder as it is now."
    )


def _three_steps(others: list[str], settings_file: str) -> str:
    """The steps that clear the pin check after a re-arm that wrote no pin since the inputs `others` differ too, in words
    that follow "until": those inputs put back alone leave the local settings file as this re-arm wrote it, with hook
    commands the pin does not hold, and another re-arm would find them sound. Where that file is one of `others`, it held
    another change before this re-arm too, which has to be undone as well."""
    rest = " and ".join(f"`{name}`" for name in others if name != pin_common.LOCAL_SETTINGS)
    first = f"put {rest} back as the pin holds it, " if rest else ""
    undone = ", but with every other change made in it since the pin undone" if pin_common.LOCAL_SETTINGS in others else ""
    return (
        f"you take these steps, in this order: {first}put {settings_file} back as it was before this re-arm, UCG's hook commands "
        f"included{undone}, and type rearm.py again, which then writes a new pin"
    )


def rearm(here: str) -> int:
    """Re-arm UCG's hooks in the folder a re-arm works on at or above the folder `here` (_chosen_folder), or refuse;
    the exit status. Raises the errors `main` turns into a refusal."""
    common_dir = ucg_records.find_common_dir(here)
    top = launch_steps.top_level(here)
    if not pin_common.has_pin(common_dir):
        return _refuse(_no_witness(here, top))
    # A step log, a segment record or a step-log listing it reads that cannot be read, or holds an entry a newer
    # release wrote, ends it before it shows anything: read as holding no entry, it would append to a record a newer
    # release wrote, or list the step log from its start. It lists from the current segment's listings.
    launch_steps.refuse_unreadable_logs(common_dir, pin_common.current_segment(common_dir))
    # A folder that moved, or was copied, has no segment here, and its hooks may name a skill folder that is gone.
    place = ucg_records.old_place(common_dir)
    if place is not None:
        return _rearm_left_behind(here, top, common_dir, place)
    # What a launch would change while the operator reads the differences, taken again under the launch lock after
    # the word.
    before = _records_now(common_dir)
    segment = before[0]
    entries = _record_entries(common_dir, segment)
    commands, allowlist = _allowlisted(common_dir, segment)
    # The folder UCG's hooks run in, nearest to where it was typed: one an arming entry of any segment record names (the
    # main checkout, a linked worktree a launch ran in, or a project root below either's top), or one of whose local
    # settings files, the main checkout's in a linked worktree among them, holds UCG's hook commands for this common dir.
    armed = _armed_checkouts(common_dir)
    folder = _chosen_folder(here, top, armed, common_dir)
    if folder is None:
        return _refuse(_no_armed_folder(here, top, armed, common_dir))
    held = launch_steps.read_settings(folder)
    settings_file, settings, guards = str(held.files.read), held.settings, settings_layers.two_guards(held.files)
    not_a_string = _not_a_string(held)
    if not_a_string is not None:
        return _refuse(not_a_string)
    recorded = start_check.recorded_start_path(common_dir)
    pin = pin_common.read_pin(common_dir)
    # The skill copy a re-arm names, from the armed hook commands, else the record: where it is another copy that holds
    # its own rearm.py, that copy's command is the one to type.
    this_root = launch_steps.SKILL_ROOT
    chosen, where = _chosen_root(settings, settings_file, entries, segment)
    if where is not None and not _same_root(chosen, this_root) and os.path.isfile(os.path.join(chosen, "scripts", _NAME)):
        return _refuse(_other_copy(chosen, where, this_root))
    # Where no copy holds the hook scripts, this one included, a re-arm would name a script that is not there: the
    # probe of such a guard fails as an interpreter that cannot start it would, so it is refused before the probe.
    if not _has_hook_scripts(chosen):
        return _refuse(_no_hook_scripts(chosen, settings, entries, folder))
    # The copy the pinned hook commands name, as the records name it, where it is not the one the re-arm names.
    pinned_root = _pinned_root(common_dir, pin)
    pinned_elsewhere = pinned_root if pinned_root is not None and not _same_root(pinned_root, chosen) else None
    # The start path the probe and the commands it would arm take: the recorded one, else, where no segment record that
    # reads holds one, the one the armed guard command names; never an empty one.
    probed = recorded if recorded is not None else _armed_start(settings)
    named = "the recorded start path" if recorded is not None else "the start path the guard command names"
    if probed is None:
        expected = expected_stop = started = None
    else:
        expected = launch_steps.hook_command(probed, launch_steps.GUARD_HOOK, common_dir, chosen)
        expected_stop = launch_steps.hook_command(probed, launch_steps.STOP_HOOK, common_dir, chosen)
        started = _probe(expected, folder, settings_file)
    armed = _guard_commands(settings)
    faults = _faults(armed, expected, started, _commands(settings, "Stop", launch_steps.STOP_HOOK), expected_stop, named, _entry_faults(settings))
    pin_file = ucg_records.record_path("pin-copy-1", common_dir)
    # The plan-row record the pin hashed: the current segment's, else, where no segment folder holds a record that
    # reads, the one of the segment pin copy 1 names.
    pinned_segment = segment if segment is not None else (pin or {}).get("segment")
    comparable = pin is not None and isinstance(pinned_segment, str) and bool(pin_common.SEGMENT_ID.fullmatch(pinned_segment))

    def compared() -> tuple[list[dict] | None, bool, list[str]]:
        """The pin check's differences, whether the local settings file differs from the pinned one only in UCG's hook
        commands (re-armed on a start path and from a skill copy an arming may have pinned it with, as a launch reads
        it, launch_steps.rearmed_hashes, or on the start path the probe took, it would hash as pinned), and every
        other input that differs."""
        if not comparable:
            return None, False, []
        found = pin_common.differences(pin["manifest"], pin_common.manifest(folder, pinned_segment))
        rearmed = set(launch_steps.rearmed_hashes(settings, common_dir))
        if probed is not None:
            armed_on_probed = launch_steps.armed_settings(settings, probed, common_dir, chosen)
            rearmed.add(pin_common.local_settings_hash(json.dumps(armed_on_probed).encode()))
        only = pin["manifest"].get(pin_common.LOCAL_SETTINGS) in rearmed
        return found, only, [d["input"] for d in found if not (only and d["input"] == pin_common.LOCAL_SETTINGS)]

    if not faults:
        sound = _sound(settings_file, probed, named)
        if recorded is None:
            # No segment record that reads holds a start path: the guard lets no kernel call through but preflight's and
            # resolve_write.py's.
            sound += " No segment record that reads holds a start path. " + _launch_next(common_dir, folder, compared()[2])
        return _refuse(f"{sound}{' ' if guards else ''}{guards}")
    if pin_common.opt_in_state(common_dir).state == pin_common.BROKEN:
        stopped = launch_steps.half_written(common_dir)
        return _refuse(_broken_pin(common_dir, folder) if stopped is None else _half_written_pin(stopped))
    differences, hooks_only, others = compared()
    if pin is None:
        no_pin = f"pin copy 1, {pin_file}, cannot be read or holds no manifest, so no input could be compared with the pinned one"
    elif not comparable:
        no_pin = f"pin copy 1, {pin_file}, names no segment, so no input could be compared with the pinned one"
    elif segment is None:
        no_pin = "no segment record is there to carry one, and the segment launch that is due writes its own"
    elif pinned_elsewhere is not None:
        # The pinned hook commands name another skill copy: re-armed on this one, the file differs from the pinned one
        # in those commands, and no pin is written over a changed skill copy.
        named = f"this one at {this_root}" if _same_root(chosen, this_root) else f"the one at {chosen} the re-arm names"
        no_pin = (
            f"the pinned hook commands name the skill copy at {pinned_elsewhere}, not {named}, and no pin is written over "
            "a changed skill copy"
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
        "written": [str(path) for path in held.held],
        "guards": guards,
        "pin_file": pin_file,
        "differences": differences,
        "hooks_only": hooks_only,
        "since": since,
        "probed": probed,
        "named": named,
        "probe_exit": None if started is None else started.returncode,
        "segment": segment,
        "no_pin": no_pin,
        "reason": reason,
        **allowlist,
    }
    not_given = _not_given(seen)
    if not_given is not None:
        return _refuse(not_given)
    # The writes run under the launch lock, on the records as they were shown: a launch that ran while the operator
    # read the differences changed what they rest on.
    with launch_steps.launch_lock(common_dir):
        # Read again under the lock, before the first write: a log may have changed while it waited for the word, and
        # a record that no longer reads would otherwise pass for another current segment.
        launch_steps.refuse_unreadable_logs(common_dir, segment)
        if _records_now(common_dir) != before:
            return _refuse(_changed_meanwhile())
        # The files it writes whole, from what it read of them before the word.
        if changed := _changed_files(held, folder):
            return _refuse(_changed_meanwhile(changed))
        passed = started is not None and started.returncode == 0
        found = launch_steps.interpreter_and_tool_paths(folder, common_dir, {"start_path": probed} if passed else None)
        written = launch_steps.arm(folder, common_dir, found["interpreter"]["start_path"], held, chosen, entries=commands)
        now = record_io.utc_time()
        entry = {"entry": _ENTRY, "written_at": now, **found["interpreter"], **found["tool_paths"], **launch_steps.armed_fields(held.files.root, chosen)}
        ruling = new = None
        if no_pin is None:
            new = pin_common.manifest(folder, segment)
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
        until = f"what differs from the pin is put back as it was or you {launch_steps.re_pin(common_dir)}"
        if others and pinned_elsewhere is None:
            armed_now = launch_steps.armed_settings(settings, rearmed, common_dir, chosen, entries=commands)
            if pin_common.local_settings_hash(json.dumps(armed_now).encode()) != pin["manifest"].get(pin_common.LOCAL_SETTINGS):
                until = f"{_three_steps(others, settings_file)}; or until you {launch_steps.re_pin(common_dir)}"
        if segment is None:
            appended = ", appended no segment-record entry, since no segment folder under the state root holds a record that reads,"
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
        if segment is None:
            closing += " " + _launch_next(common_dir, folder, others)
        elif ruling is None:
            closing += f" The next story start shows this as a failed check, {pin_common.PIN_MISMATCH}, until {until}."
        closing += f" {guards}" if guards else ""
        shown = {
            "found": {
                "recorded_start_path": recorded,
                "guard_commands": armed,
                "start_path_probed": probed,
                "probe_exit": None if started is None else started.returncode,
                "probe_stderr": None if started is None else started.stderr[-2000:],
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
        _printed(shown, closing, allowlist["no_rules"])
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
    except record_io.RecordError as refusal:
        # A log it reads that does not read as one (launch_steps.read_log), named with its line and the way out.
        return _refuse(f"{refusal}, {_REARM_AGAIN}")
    except OSError as error:
        return _refuse(_unusable(error))


if __name__ == "__main__":
    sys.exit(main())
