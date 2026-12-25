#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""UltraCode-Goal turn-count Stop hook (Claude Code hook).

Counts the Stop events (turns) of a run's session for the current story, beside
max_turns_per_story, and LETS EVERY STOP PROCEED. The count is a record: the
heartbeat and the run report show it, and no story stops, splits or escalates
on it. At and past max_turns_per_story the hook says so in one message and goes
on counting. It writes the counter and no other file: no marker, no escalation
and no metrics.

Turns are the only thing counted here: this layer sees one event per stop and
no usage totals, so any other ceiling could never fire and none is claimed. A
Stop hook fires only when Claude is *already* trying to stop, so it cannot
interrupt a session mid-turn; it is advisory end to end and never blocks. A
"…or stop after N turns" clause ends a session on a count only inside a /goal
condition an operator started.

Armed in the kernel start form (the start-time self-check below says what that
form is), it books a turn only in a session of an open run: one its fenced copy
of the record library's run_of places in a run, by the session id the Stop input
carries or by the live `claude` process CLAUDE_PID names, while the run-history
chain holds no run-end entry of that run. A run-end entry whose reason is
`session-gone` is no end for the session whose id the run record holds: a launch
of another session wrote it, finding the recorded process gone, or unable to
tell, and the session goes on, in that process or resumed in another. Of several runs that name the session,
run_of's one answer counts: the latest launched of those that hold its session
id, and only where none does, the latest launched of those that hold its
process. A chain that is missing or cannot be read says of no run that it ended,
so the run goes on counting. Where an open run's launch entry names the session
and its run record is lost (missing, unreadable, malformed, unlike its launch
entry or in a folder that cannot be listed), the turn is not counted, and stderr
says so. So the turns go on counting after /clear, which changes the session id
and keeps the process, and after a resume, which keeps the id and changes the
process, but not after a /clear of a resumed session, which has neither. A
`claude -p` session the run's session starts, a second window and any session
after the run's own end book none. No Stop input is left out by its event name
or by an agent_id: membership alone decides. In 8.0.0's command form, with no
argument, the hook reads no record and books every Stop with a current story,
whichever session it ends.

The count of a run is kept in the artifacts folder of the checkout it was
launched in. The segment record holds the folder of one checkout, the one that
was armed when it was recorded, and a run of another, as one in a linked
worktree beside it, has it at the same place in its own (workflow_values, by
which the guard reads the run's folders too); a folder outside every checkout
is each run's as recorded. Where the run's checkout is gone, stderr says so. A
folder that lay in it is not made again, and the turn is not counted; one
outside it is read as recorded, and the turn is counted there.

A Stop with no current story at all (no ULTRACODE_STORY_ID and no
.current-story marker, as before a project's first story's step 0 once the
hooks are armed) is not a story's turn: nothing is counted and nothing is
written, so the hook never leaves a stray .budget-unknown.json in the tree.
An empty or unreadable marker (one that is not UTF-8 included) still counts
against "unknown", because a story may be in flight behind it, and so does a
story id that names no counter: one that holds a NUL byte, which no file name
can, or a slash or a backslash, which would name the counter in another folder
(outside the state dir, with `..` steps after it), or bytes that are not UTF-8
(an ULTRACODE_STORY_ID's), or a character the file system's encoding cannot
spell, or that is too long for a file name: the counter's name would pass 255
bytes. An id whose counter's whole path would pass the longest path the system
takes counts against "unknown" too, when the path of unknown's counter does
not; the system says so with ENAMETOOLONG, or on Windows with error 206, and
where it answers otherwise (Windows may say the path is not found), the turn
counts against the story and the write says on stderr why it failed.

The hook reads and writes only a regular file at the counter's name. It opens
the counter without following a symlink at its name or waiting on a FIFO
there, and writes it through a new file in the state dir renamed onto the
name, so no write goes through a link put there. Where it cannot make or
rename that file (a state dir it may change files in but not add names to, or
a path the new file's longer name takes past the system's longest), it writes
into the file at the name instead, opened the same way, and only into a
regular file that no other name links to. A counter's name that holds a
symlink, a FIFO, a folder or any other file that is not a regular one is left
as it is and said on stderr: the turn counts against "unknown", and goes
uncounted when unknown's counter holds one too.

The hook exits 0 whatever it is given. Claude Code ignores `onFailure` on
Stop, so a budget hook that exited 1 would only print a hook error, and the
turn it should have counted would be lost. The hook reads its input as
UTF-8, which Claude Code always writes, whatever the locale's codec. A Stop
event that is not UTF-8, is not a JSON object, or is nested past what Python
reads, reads as no event. The turn is then counted where the values that are
left still say whose it is and where it goes: in the kernel start form, for a
run's session told by its process; in 8.0.0's form, where the run injects
ULTRACODE_IMPL_ARTIFACTS, which still names the state dir. Each such read-past
is said on stderr, which Claude Code shows in its debug output, and any other
error ends the hook with exit 0 and its name on stderr.

Below Python 3.15, where the filesystem encoding is not UTF-8 (a start
under -I takes the locale's codec, such as GB18030 or Big5), the hook counts
no turn, reads nothing, and says on stderr why and how to start Claude Code
under a UTF-8 locale, as it does when it was not started in the kernel start
form: the paths of the records and the counter cannot be read as written.

Every other Stop of the session counts, including one that ends a response that
only acknowledged a background task's notification. The Stop input carries the
response's final text and the tasks still in flight, not its tool calls, and
the transcript may not hold the final message yet, so the hook cannot tell
waiting from work and does not try: skipping a Stop on a guess would let a
story that keeps a task running spend responses the ceiling never sees.
Execute keeps waits few instead (references/execute.md, "Waiting spends
turns").

Hook contract (reads one JSON object on stdin):
  in : {session_id, cwd, hook_event_name:"Stop", ...}
  out: exit 0. We never set decision:"block" (we WANT the stop to proceed);
       at and past the ceiling we emit {systemMessage, suppressOutput:false} so
       the user sees the count. JSON is best-effort; absence is also valid.

Config, in one of two forms. In the kernel start form, from the latest entry of
the current segment's record whose `workflow_values` object holds each key, the
object a segment launch writes from preflight's `--workflow-values`:
  implementation_artifacts    state dir, an absolute path; with none recorded the
                              turn is not counted, and stderr says so
  max_turns_per_story         int; default 25
There neither is read from the environment or from the event's working folder:
where no segment record reads, or the state root cannot be placed, the turn is
not counted, and stderr says so. The state dir is read at its place in the
checkout the run was launched in. In 8.0.0's form, from the environment:
  ULTRACODE_IMPL_ARTIFACTS    state dir; default <cwd>/_bmad-output/implementation-artifacts
  ULTRACODE_MAX_TURNS         int; default 25
In both forms:
  ULTRACODE_STORY_ID          current story id; else <impl>/.current-story

Any other ULTRACODE_* variable a conductor still injects is ignored here,
but for ULTRACODE_STATE_ROOT, which its copy of the record library reads.

Start-time self-check: the segment launch arms the hook in the kernel start
form, `<start path> -I -S -B <skill-root>/scripts/hooks/budget_stop.py
<common dir>`, each path as a kernel call writes it, the git common dir of the
repository it pinned being the hook's one argument, the armed scalar. Started
so, before it reads the event, the hook lets the stop go ahead uncounted, exit
0 with nothing on stdout and nothing booked, unless it runs isolated with no
site (`sys.flags.isolated`, `sys.flags.no_site`) on the recorded interpreter:
the real path of `sys.executable` is the real path of the start path the
current segment's record holds in its latest entry that has one, read through
its fenced copy of the record library, lib/ucg_records.py; stderr names each
comparison that failed. Where the scalar leads to a repository with no segment
record that reads, or to one that holds no start path, it skips the self-check;
started in 8.0.0's command form, with no argument, it runs none either. On a
Python below the tested range, `>=3.11,<3.16` as its fenced copy of
lib/start_check.py's range holds it, which cannot evaluate this file's
annotations, it lets the stop go ahead uncounted, exit 0, with one line on
stderr naming the version and the range, before it reads anything (on native
Windows it lets the stop go ahead before that). That holds from Python 3.8:
the file holds an assignment expression, new in 3.8, so below that it cannot
compile and the check never runs; it then ends with Python's own error, exit
1, which Claude Code reads as a non-blocking error, so the stop goes ahead
uncounted, while the guard, whose `onFailure` block refuses every call there
with Python's own error, says nothing of the version either.

State file: <impl>/.budget-<story>.json  {turns:int}
"""

import json
import sys

# This hook imports nothing from lib/, so it keeps its own copy of
# lib/native_windows.py's platform values and warning between the two fence
# lines below, line for line, and the parity test in test/test-native-windows.py
# compares the two.
# --- native_windows copy begin: lib/native_windows.py, line for line ---
# The values of sys.platform on native Windows, compared whole: a substring
# test would also match darwin, where UCG runs.
NATIVE_WINDOWS_PLATFORMS = frozenset({"win32", "cygwin", "msys"})
# What the guard says on native Windows, where the hooks let every call through.
HOOK_WARNING = (
    "UltraCode-Goal: UCG's guard is off on native Windows, where UCG 9.0.0 does not run yet, "
    "so this tool call goes ahead unchecked. Ways out: install the last 8.x release "
    "(`npx bmad-module-ultracode-goal@8 install`), remove UCG's hook entries from "
    "`.claude/settings.local.json`, or work in WSL."
)
# --- native_windows copy end ---

# On native Windows, where UCG 9.0.0 does not run, the stop goes ahead before
# anything else is imported or read: nothing is printed and no turn is booked
# (the guard says why, on every tool call).
if sys.platform in NATIVE_WINDOWS_PLATFORMS:
    sys.exit(0)

# This hook imports nothing from lib/, so it keeps its own copy of
# lib/start_check.py's tested range and its encoding check between the two
# fence lines below, line for line, and the parity test in
# tests/test_kernel_self_check.py compares the two.
# --- start_check copy begin: lib/start_check.py, line for line ---
# The tested range: its lowest minor, and the first minor not tested.
LOWEST = (3, 11)
FIRST_UNTESTED = (3, 16)
RANGE = f">={LOWEST[0]}.{LOWEST[1]},<{FIRST_UNTESTED[0]}.{FIRST_UNTESTED[1]}"
# The newest minor inside the range, and the command that installs it.
INSIDE = f"{FIRST_UNTESTED[0]}.{FIRST_UNTESTED[1] - 1}"
INSTALL = f"uv python install {INSIDE}"


# UCG reads and writes its paths in UTF-8. Below Python 3.15, a start under -I takes the filesystem encoding from the
# locale's codec, which may be another (GB18030, Big5, EUC-JP, Latin-9); Python 3.15 runs in UTF-8 mode by default.
def encoding_problem(fix=None):
    """The cause and the fix, in one clause, where this Python's filesystem encoding is not UTF-8; None where it is.
    Python gives the encoding's normalized name (`utf-8`, `gb18030`, `big5hkscs`, `euc_jp`, `iso8859-15`). The fix is
    starting Claude Code again under a UTF-8 locale, or `fix` where one is given."""
    name = sys.getfilesystemencoding()
    if name.lower().replace("_", "-") in ("utf-8", "utf8"):
        return None
    if fix is None:
        fix = (
            "start Claude Code again under a UTF-8 locale, typed in a terminal outside the session (`LC_ALL=C.UTF-8 "
            "claude`, or a `.UTF-8` locale of your language)"
        )
    return (
        f"Python {sys.version_info[0]}.{sys.version_info[1]} runs with the filesystem encoding {name}, the locale's "
        f"codec, not UTF-8, so it cannot read the paths UCG records in UTF-8 as they are; {fix}"
    )


# --- start_check copy end ---

# On a Python below the tested range, which cannot evaluate this file's
# annotations, the stop goes ahead uncounted, before anything else is read,
# with one line on stderr: the guard, started there too, refuses every tool
# call and says how to arm the hooks on a Python inside the range. That holds
# from Python 3.8: below that neither file, each holding an assignment
# expression, can compile.
if tuple(sys.version_info[:2]) < LOWEST:
    print(
        "budget_stop: it runs on Python "
        + "%d.%d.%d" % tuple(sys.version_info[:3])
        + f", outside the tested range {RANGE}, below it; this turn is not counted. Arm UCG's hooks on a Python "
        + f"inside the range, such as Python {INSIDE}, which `{INSTALL}` installs, typed in a terminal.",
        file=sys.stderr,
    )
    sys.exit(0)

import bisect
import errno
import hashlib
import os
import pwd
import re
import stat
import subprocess
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from types import MappingProxyType
from typing import NamedTuple, NoReturn

DEFAULT_MAX_TURNS = 25

# The longest file name, in bytes: NAME_MAX on Linux and macOS. Windows takes
# 255 UTF-16 units, so a name within 255 UTF-8 bytes fits there too.
_NAME_MAX = 255

# Open the counter without following a symlink at its name or waiting on a
# FIFO there, where the system has the flags (Windows has neither, nor FIFOs,
# and _regular_or_absent turns a link away first).
_READ_FLAGS = (
    os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
)
# Create the new file a write goes through, refusing any file already there.
_CREATE_FLAGS = (
    os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
)
# Open the file at a name to write into it where no new file can be made
# beside it: create it if absent, but follow no symlink at the name and do
# not wait on a FIFO there, as the read does.
_IN_PLACE_FLAGS = (
    os.O_WRONLY
    | os.O_CREAT
    | getattr(os, "O_NOFOLLOW", 0)
    | getattr(os, "O_NONBLOCK", 0)
    | getattr(os, "O_BINARY", 0)
)
# Windows's ERROR_FILENAME_EXCED_RANGE: a path longer than it takes.
_WINDOWS_PATH_TOO_LONG = 206


class _NotRegular(Exception):
    """A name holds a symlink or a file that is not a regular one."""


# This hook imports nothing from lib/ (module docstring), so it keeps its own
# copy of the record library, lib/ucg_records.py, between the two fence lines
# below: the parts of it the start-time self-check, the folders of a run
# (workflow_values) and the membership rule (run_of) call, each line the
# module's own, in the module's order, its reader of `.git` left out, since the
# hook is handed its common dir.
# --- ucg_records copy begin: lib/ucg_records.py, line for line ---
STATE_ROOT_VARIABLE = "ULTRACODE_STATE_ROOT"

STATE_ROOT = "state-root"
COMMON_DIR = "common-dir"

_BASE_NAME = ".ultracode-goal"
_REPOS = "repos"
_COPIES = "ucg"
_KEY_LENGTH = 16

# Every record kind served: the home it lies in and its path below that home.
# A part in braces is given by the caller.
RECORD_KINDS = MappingProxyType(
    {
        # The common dir's copies.
        "pin-copy-1": (COMMON_DIR, "pin.json"),
        "pin-history-copy": (COMMON_DIR, "pin-history.jsonl"),
        "old-pin-history-copy": (COMMON_DIR, "pin-history-{date}.jsonl"),
        "run-history": (COMMON_DIR, "run-history.jsonl"),
        # The pin.
        "pin-copy-2": (STATE_ROOT, "pin/pin.json"),
        "pin-history": (STATE_ROOT, "pin/history.jsonl"),
        "old-pin-history": (STATE_ROOT, "pin/history-{date}.jsonl"),
        # Runs, and the guard's handoff slots.
        "run-record": (STATE_ROOT, "runs/{run_id}.json"),
        "handoff-slot": (STATE_ROOT, "runs/handoff/{pid}-{start_time}-{command_hash}.json"),
        # Segments and the tip.
        "segment-record": (STATE_ROOT, "segments/{segment_id}/{name}.jsonl"),
        "tip-record": (STATE_ROOT, "tip/{segment_id}.jsonl"),
        "tip-rulings": (STATE_ROOT, "tip/rulings.jsonl"),
        "gate-worktrees": (STATE_ROOT, "tip/gate-worktrees.jsonl"),
        # Logs.
        "epic-close": (STATE_ROOT, "logs/epic-close.jsonl"),
        "step-log": (STATE_ROOT, "resolve/step-log.jsonl"),
        "guard-log": (STATE_ROOT, "logs/guard.jsonl"),
        "queue": (STATE_ROOT, "queue/items.jsonl"),
        "metrics": (STATE_ROOT, "metrics/rows.jsonl"),
        # The privacy check.
        "folder-register": (STATE_ROOT, "privacy/folders.jsonl"),
        "key-source-cache": (STATE_ROOT, "privacy/key-sources.jsonl"),
        "privacy-terms": (STATE_ROOT, "privacy-terms.txt"),
    }
)

_PART = re.compile(r"\{(\w+)\}")
_PART_VALUE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:+-]{0,199}")
_FIXED = frozenset((home, template) for home, template in RECORD_KINDS.values() if "{" not in template)


class StateRootError(Exception):
    """A state root's base that cannot be placed: the message names why and the way out."""


def repo_key(common_dir: str | os.PathLike) -> str:
    """The state-root key of a repository, from its git common dir."""
    text = os.path.normcase(os.path.realpath(common_dir))
    return hashlib.sha256(os.fsencode(text)).hexdigest()[:_KEY_LENGTH]


# ---------------------------------------------------------------------------
# The two homes
# ---------------------------------------------------------------------------


def account_home() -> Path:
    """The home folder of the OS account record (never HOME)."""
    uid = os.getuid()
    try:
        return Path(pwd.getpwuid(uid).pw_dir)
    except KeyError:
        raise StateRootError(
            f"the account database holds no record for user id {uid}, so UCG has no home folder to keep "
            "its state root under: run UCG as a user the account database holds"
        ) from None


def state_root_base() -> Path:
    """ULTRACODE_STATE_ROOT while it is set, else `.ultracode-goal` under the account home."""
    moved = os.environ.get(STATE_ROOT_VARIABLE)
    if moved:
        if not os.path.isabs(moved):
            raise StateRootError(
                f"{STATE_ROOT_VARIABLE} is {moved!r}, not an absolute path: a relative path or one starting "
                "with ~ is read against each process's working folder, so a main checkout and its linked "
                f"worktrees would get two state roots. Set {STATE_ROOT_VARIABLE} to an absolute path, or unset it"
            )
        return Path(os.path.normpath(moved))
    return account_home() / _BASE_NAME


def _open_at_once(path: str, flags: int) -> int:
    return os.open(path, flags | os.O_NONBLOCK)


def read_regular(path: str | os.PathLike) -> bytes:
    """The bytes of the regular file at `path`, its type checked on the file once open: opened with O_NONBLOCK, a pipe
    there never holds the caller, and neither it nor a device is read. Raises the OSError of the open or of the read, a
    folder's among them, and one of its own where anything else stands there."""
    with open(path, "rb", opener=_open_at_once) as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise OSError(errno.EINVAL, "it is no regular file", str(path))
        return handle.read()


def same_common_dir(first: str | os.PathLike, second: str | os.PathLike) -> bool:
    """Whether two paths name one git common dir, read as the key reads them."""
    return os.path.normcase(os.path.realpath(first)) == os.path.normcase(os.path.realpath(second))


def can_be_a_path(name: str) -> bool:
    """Whether `name` can be the path of a file: it holds no NUL, and no character UTF-8 cannot write (a lone surrogate),
    which no record UCG writes holds."""
    return "\0" not in name and not any("\ud800" <= letter <= "\udfff" for letter in name)


def _pinned_location(common_dir: str | os.PathLike) -> tuple[Path, str] | None:
    """The state-root path and the common dir pin copy 1 records; None while it is absent or cannot be read, or where
    either can be no path."""
    path = common_dir_home(common_dir) / RECORD_KINDS["pin-copy-1"][1]
    try:
        record = json.loads(read_regular(path))
    except (OSError, ValueError, RecursionError):
        return None
    if not isinstance(record, dict):
        return None
    root, served = record.get("state_root"), record.get("common_dir")
    if not isinstance(root, str) or not os.path.isabs(root) or not isinstance(served, str):
        return None
    return (Path(root), served) if can_be_a_path(root) and can_be_a_path(served) else None


def state_root(common_dir: str | os.PathLike) -> Path:
    """The state root of the repository whose git common dir is `common_dir`: the one pin copy 1 names
    while it names that common dir, else `<base>/repos/<key>/`."""
    pinned = _pinned_location(common_dir)
    if pinned is None:
        return state_root_base() / _REPOS / repo_key(common_dir)
    root, served = pinned
    if same_common_dir(served, common_dir):
        return root
    # A moved or a copied repository folder: the base pin copy 1's state-root path lies under.
    return root.parent.parent / _REPOS / repo_key(common_dir)


def common_dir_home(common_dir: str | os.PathLike) -> Path:
    """The common dir's own folder for UCG's copies."""
    return Path(common_dir) / _COPIES


def record_path(kind: str, common_dir: str | os.PathLike, **parts: object) -> Path:
    """The path of a record of `kind`, with the parts its path takes (others are ignored)."""
    try:
        home, template = RECORD_KINDS[kind]
    except KeyError:
        raise ValueError(f"no record kind {kind!r}") from None
    values = {}
    for name in _PART.findall(template):
        if name not in parts:
            raise ValueError(f"a {kind} path needs {name}")
        value = str(parts[name])
        if not _PART_VALUE.fullmatch(value):
            raise ValueError(f"{name} {value!r} is not a name a record path takes")
        values[name] = value
    relative = template.format(**values)
    if values and (home, relative) in _FIXED:
        raise ValueError(f"{relative} is another record's path")
    base = state_root(common_dir) if home == STATE_ROOT else common_dir_home(common_dir)
    return base / relative


# ---------------------------------------------------------------------------
# The process a run belongs to
# ---------------------------------------------------------------------------

_PROC = "/proc"
_PS = "/bin/ps"
# One `-o` per column: a BSD `ps` takes all that follows a column's `=` as its heading, commas included. The name
# comes last, since it can hold spaces, and `-ww` keeps it whole.
_PS_ARGUMENTS = ("-A", "-ww", "-o", "pid=", "-o", "ppid=", "-o", "stat=", "-o", "lstart=", "-o", "comm=")
_PS_VARIABLES = {"LC_ALL": "C", "TZ": "UTC0"}
_PS_TIMEOUT = 10  # seconds
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
# The states of a process that ended and whose entry is still there.
_ENDED = ("Z", "X")


class ProcessTableError(Exception):
    """A reading of the process table that decides nothing: the message says what could not be read."""


class Process(NamedTuple):
    """A live process, as the process table shows it."""

    pid: int
    parent: int
    name: str
    start_time: int


def _process_name(name: str, program: str) -> str:
    """The name of the process `name` whose program file is `program`: `claude` where that file lies in
    `claude/versions/`, as an install keeps each version of Claude Code, since one started by that path is named by its
    version."""
    return "claude" if f"/{os.path.dirname(program)}".endswith("/claude/versions") else name


def _program_file(pid: int | str) -> str:
    """The program file `/proc` gives for the process `pid`; empty where it gives none, as for another account's."""
    try:
        return os.readlink(f"{_PROC}/{pid}/exe")
    except OSError:
        return ""


def _proc_entry(pid: int | str) -> Process | None:
    """The live process `/proc` shows under `pid`, from one read of its entry; None when it shows none."""
    path = f"{_PROC}/{pid}/stat"
    try:
        with open(path, "rb") as handle:
            data = handle.read()
    except (FileNotFoundError, ProcessLookupError):  # the second: reaped between the opening and the read
        return None
    except OSError as error:
        raise ProcessTableError(f"{path} cannot be read ({error})") from None
    # `<pid> (<name>) <state> <parent> ...`, and the name can hold spaces and parentheses.
    head, _, rest = data.rpartition(b")")
    number, _, name = head.partition(b"(")
    fields = os.fsdecode(rest).split()
    try:
        entry = Process(int(number), int(fields[1]), _process_name(os.fsdecode(name), _program_file(pid)), int(fields[19]))
    except (IndexError, ValueError):
        raise ProcessTableError(f"{path} reads {data[:200]!r}, which is no entry UCG knows") from None
    return None if fields[0] in _ENDED else entry


def _ps_entry(line: str) -> Process | None:
    """The live process a line of `ps` shows; None for one that ended."""
    fields = line.split(None, 8)
    if fields[2:3] and fields[2].startswith(_ENDED):
        return None
    try:
        pid, parent, _, _, month, day, clock, year, name = fields
        hour, minute, second = clock.split(":")
        numbers = [int(number) for number in (year, _MONTHS.index(month) + 1, day, hour, minute, second)]
        started = datetime(*numbers, tzinfo=timezone.utc)
        return Process(int(pid), int(parent), _process_name(os.path.basename(name), name), int(started.timestamp()))
    except ValueError:
        raise ProcessTableError(f"{_PS} printed {line!r}, which is no entry UCG knows") from None


def _process_reader() -> Callable[[int], Process | None]:
    """What gives the live process of a pid, or None, from the system's process table; refused when the table does
    not show the process that asks, since no pid missing from it could then be told from one that is gone."""
    if sys.platform == "linux":
        own = _proc_entry("self")
        if own is None or own.pid != os.getpid():
            raise ProcessTableError(f"{_PROC} does not show process {os.getpid()}, which reads it")
        return _proc_entry
    try:
        done = subprocess.run(
            [_PS, *_PS_ARGUMENTS], env=_PS_VARIABLES, stdin=subprocess.DEVNULL, capture_output=True, timeout=_PS_TIMEOUT
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ProcessTableError(f"{_PS} gave no process table ({error})") from None
    if done.returncode != 0:
        raise ProcessTableError(f"{_PS} gave no process table (exit {done.returncode})")
    lines = {line.split(None, 1)[0]: line for line in os.fsdecode(done.stdout).split("\n") if line.strip()}
    if str(os.getpid()) not in lines:
        raise ProcessTableError(f"{_PS} does not show process {os.getpid()}, which reads it")
    return lambda pid: _ps_entry(lines[str(pid)]) if str(pid) in lines else None


def process_entry(pid: int) -> Process | None:
    """The live process of `pid`, from one reading of the process table; None when no live process has that pid.

    Raises ProcessTableError when the reading decides nothing, or `pid` is no process id.
    """
    if type(pid) is not int or pid < 1:
        raise ProcessTableError(f"{pid!r} is no process id")
    return _process_reader()(pid)


# ---------------------------------------------------------------------------
# The run records
# ---------------------------------------------------------------------------

# The highest schema this release reads of a run record, of an entry of the run-history chain and of an Epic-close
# record.
_RUN_SCHEMA = 1
# The entries of the run-history chain that open a run and that end it.
RUN_LAUNCH_ENTRY = "run-launch"
RUN_END_ENTRY = "run-end"
# The reason of the run-end entry a launch writes of a run whose process is gone, or cannot be told live from gone, as
# lib/vocab.py names it; the end a run writes itself has none.
SESSION_GONE = "session-gone"
# The fields of a run record its launch entry repeats: a record that differs from its entry in one of them is lost. Whose
# run it is, and what its stories' outcomes are read by: its Epic, its checkout and its gate profile.
LAUNCH_FIELDS = ("run_id", "segment", "epic", "session_id", "pid", "start_time", "checkout", "mode", "gate_profile", "written_at")
# The kind of each value the rules below read of a run record, its run id and its time apart.
_RUN_RECORD_KINDS = {"schema": int, "epic": str, "session_id": str, "pid": int, "start_time": int}


def _written_at(record: dict) -> datetime | None:
    """The time `record` was written at; None where it holds none that reads, one that names no zone included."""
    try:
        moment = datetime.fromisoformat(record["written_at"])
    except (KeyError, TypeError, ValueError):
        return None
    return moment if moment.tzinfo is not None else None


def read_run_record(common_dir: str | os.PathLike, run_id: str) -> dict | None:
    """The record of the run `run_id`; None where it is missing, cannot be read or is malformed: no JSON object of a
    schema this release reads, another run's record, or one that lacks what says whose run it is."""
    try:
        record = json.loads(read_regular(record_path("run-record", common_dir, run_id=run_id)).decode("utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
    if not isinstance(record, dict) or record.get("run_id") != run_id or _written_at(record) is None:
        return None
    if any(type(record.get(name)) is not kind for name, kind in _RUN_RECORD_KINDS.items()):
        return None
    return record if 1 <= record["schema"] <= _RUN_SCHEMA and record["session_id"] else None


def launched_record(common_dir: str | os.PathLike, entry: dict) -> dict | None:
    """The record of the run the launch entry `entry` opened; None where it is lost: it does not read
    (read_run_record), or it differs from the entry in a field the entry repeats, its Epic, its checkout and its gate
    profile among them. One that both hold alike, or both lack, does not differ."""
    record = read_run_record(common_dir, entry.get("run_id"))
    if record is None or any(record.get(name) != entry.get(name) for name in LAUNCH_FIELDS):
        return None
    return record


# ---------------------------------------------------------------------------
# The folders of a run
# ---------------------------------------------------------------------------

# The key an entry of a segment record holds run values under, and those of them that name a folder of the project.
WORKFLOW_VALUES = "workflow_values"
FOLDER_VALUES = ("implementation_artifacts", "test_artifacts", "trace_output_dir")
# The keys an entry that arms UCG's hooks names the project root it armed them in under, by its real path, and the place
# of that project below the top of its checkout, `.` at the top.
ARMED_CHECKOUT_KEY = "armed_checkout"
ARMED_PLACE_KEY = "armed_place"
# What a run value names the project root of the run by.
_PROJECT_ROOT_TOKEN = "{project-root}"


def _real_path(path: object) -> Path | None:
    """The real path of `path`, there or not; None where it is no absolute path as text, or one no path can hold."""
    try:
        return Path(os.path.realpath(path)) if isinstance(path, str) and os.path.isabs(path) else None
    except ValueError:
        return None


def checkout_top(armed: str, place: object) -> Path:
    """The top of the checkout that holds the project root `armed`, one an entry of a segment record armed, whose `place`
    below that top the entry holds: `armed` without it, which is told of a checkout that is gone too. A place counts where
    it is a relative path with no `..` whose parts are the last ones of `armed`. Without one, the top is the first folder at
    or above `armed` that holds a `.git`, while `armed` is a folder; else `armed` itself."""
    folder = Path(armed)
    below = Path(place).parts if isinstance(place, str) and place and not os.path.isabs(place) else None
    if below is not None and ".." not in below and folder.parts[len(folder.parts) - len(below) :] == below:
        return Path(*folder.parts[: len(folder.parts) - len(below)])
    above = (folder, *folder.parents) if os.path.isdir(folder) else ()
    return next((candidate for candidate in above if os.path.lexists(candidate / ".git")), folder)


def _parts_below(folder: str, top: Path | None) -> tuple[str, ...] | None:
    """The parts of the absolute path `folder` below the folder whose real path is `top`, as they are written, a link among
    them included; None where none of the folders the path goes through is that one, or `top` is None."""
    parts = Path(folder).parts
    # What stands before a `..` is no folder above the one the path names.
    first = max((index for index, part in enumerate(parts) if part == ".."), default=0) + 1
    return next((parts[end:] for end in range(first, len(parts) + 1) if _real_path(str(Path(*parts[:end]))) == top), None)


def _in_checkout(folder: object, top: Path | None, checkout: Path | None) -> object:
    """The recorded folder `folder` of a project whose checkout has its top at `top`, None for no checkout, at its place in the
    checkout `checkout`, or as it is where workflow_values says that it stays."""
    if checkout is None or top == checkout or _real_path(folder) is None or _PROJECT_ROOT_TOKEN in folder:
        return folder
    below = _parts_below(folder, top)
    if below is None or (top in checkout.parents and _parts_below(folder, checkout) is not None):
        return folder
    return str(checkout.joinpath(*below))


def workflow_values(entries: list[dict], checkout: object) -> dict:
    """The run values the entries `entries` of a segment record hold, as a run launched in `checkout` reads them: for each
    key of a `workflow_values` object, the value the latest entry whose object holds it gives, each folder of FOLDER_VALUES
    at its place in `checkout`.

    Each of those is told on its own, from the checkout that was armed when it was recorded: the one the latest entry at or
    before the value's own arms, that entry included. Its path below the top of that checkout (checkout_top) is kept as it
    is written, and a folder given through a link that leads to the checkout lies in it too. The folders are told by their
    paths alone, there or not.

    Two limits follow from that. A folder recorded in a third checkout that lies inside the armed one is moved by its
    path, as any other folder there. And a folder given through a link that lies outside the armed checkout and leads to a
    folder below its top stays as recorded, since no folder its path goes through is that top.

    A folder stays as recorded where `checkout` is no absolute path, as where a session belongs to no run; where no entry
    armed a checkout yet, or armed `checkout` itself; where it lies outside the armed checkout; where it is no absolute
    path or names `{project-root}`, which its reader resolves against the run's own project root; and where it lies in
    `checkout` already, a checkout inside the armed one."""
    here, top, values = _real_path(checkout), None, {}
    for entry in entries:
        if isinstance(entry.get(ARMED_CHECKOUT_KEY), str):
            top = _real_path(str(checkout_top(entry[ARMED_CHECKOUT_KEY], entry.get(ARMED_PLACE_KEY))))
        held = entry.get(WORKFLOW_VALUES)
        if isinstance(held, dict):
            values.update({key: _in_checkout(value, top, here) if key in FOLDER_VALUES else value for key, value in held.items()})
    return values


# ---------------------------------------------------------------------------
# Which session belongs to which run, and the run rules
# ---------------------------------------------------------------------------


def _run_log(kind: str, common_dir: str | os.PathLike) -> list[dict] | None:
    """Every entry of the log of `kind`, the run-history chain or the Epic-close log; none where it is missing, and
    None where it cannot be read or a newer release wrote one of its entries."""
    try:
        entries = log_entries(read_regular(record_path(kind, common_dir)), lambda entry: None, lambda text: None)
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        return None
    return entries if all(entry["schema"] <= _RUN_SCHEMA for entry in entries) else None


def _names_session(run: dict, hook_input: dict, process: Process | None) -> bool:
    """Whether `run`, a run record or a launch entry, holds the session id of `hook_input`, or the process `process` by
    its pid and its start time."""
    if run.get("session_id") == hook_input.get("session_id"):
        return True
    return process is not None and (run.get("pid"), run.get("start_time")) == (process.pid, process.start_time)


def _run_ids(common_dir: str | os.PathLike) -> list[str]:
    """The run id each run record is kept under, in order; none where their folder is missing. Raises OSError where the
    folder cannot be listed, which `glob` hides on some of the Pythons UCG runs on."""
    try:
        names = os.listdir(record_path("run-record", common_dir, run_id="any").parent)
    except FileNotFoundError:
        return []
    return sorted(Path(name).stem for name in names if name.endswith(".json"))


def _launches(chain: list[dict]) -> list[dict]:
    """The launch entries of the run-history chain `chain`, the latest last."""
    return [entry for entry in chain if entry.get("entry") == RUN_LAUNCH_ENTRY]


def _runs_of(common_dir: str | os.PathLike, launches: list[dict], hook_input: dict, process: Process | None) -> list[dict]:
    """The record of each run that names the session, the latest launch last. Of the runs the launch entries `launches`
    opened, only the records whose entry names the session are read, since a record that differs from its entry is
    lost. A record with no launch entry, as where the chain was lost, is read too, and comes before them, by its time.
    Raises OSError where the records cannot be listed (_run_ids)."""
    launched = [entry.get("run_id") for entry in launches]
    unlisted = [read_run_record(common_dir, run_id) for run_id in _run_ids(common_dir) if run_id not in launched]
    records = sorted((record for record in unlisted if record is not None), key=_written_at)
    records += [launched_record(common_dir, entry) for entry in launches if _names_session(entry, hook_input, process)]
    return [record for record in records if record is not None and _names_session(record, hook_input, process)]


def run_of(common_dir: str | os.PathLike, hook_input: dict, process: Process | None) -> dict | None:
    """The record of the run the session of `hook_input` belongs to, on the repository whose git common dir is
    `common_dir`; None where it belongs to none.

    `hook_input` is a hook's input, or any mapping that holds the session's `session_id`, as a kernel script has it
    from its handoff slot. `process` is the session's `claude` process, the one CLAUDE_PID names for a hook and the one
    walk_to_claude ends at for a script; None where it cannot be told, and then the session id alone decides.

    A session belongs to a run when its session id is the one the run's record holds, or its process is the one the
    record holds. Of several such runs it is the latest launched, among those that hold its session id where one does.
    Where the record of that one is lost (launched_record) it is None, never an older run of the session, and where the
    records cannot be listed each of them counts as lost. Whether the run ended or its Epic was closed is not asked here.
    """
    launches = _launches(_run_log("run-history", common_dir) or [])
    try:
        runs = _runs_of(common_dir, launches, hook_input, process)
    except OSError:
        return None
    for told in (None, process):
        launched = [entry for entry in launches if _names_session(entry, hook_input, told)]
        if launched:
            return launched_record(common_dir, launched[-1])
        unlisted = [run for run in runs if _names_session(run, hook_input, told)]
        if unlisted:
            return unlisted[-1]
    return None


def run_ended(chain: list[dict], run: dict, hook_input: dict) -> bool:
    """Whether the run-history chain `chain` says that `run`, the record run_of gives for the session of `hook_input`, has
    ended for that session. A launch ends a run whose process is gone, or cannot be told live from gone, and the session
    the record names by its id may be going on, resumed in another process where its own is gone: that end (SESSION_GONE)
    is none for it."""
    ends = [entry.get("reason") for entry in chain if entry.get("entry") == RUN_END_ENTRY and entry.get("run_id") == run["run_id"]]
    resumed = run["session_id"] == hook_input.get("session_id")
    return any(not resumed or reason != SESSION_GONE for reason in ends)
# --- ucg_records copy end ---


# --- log_entries copy begin: lib/record_io.py, line for line ---
# The key every record carries its schema under, and the top-level key of an append's cut-line entry.
SCHEMA_KEY = "schema"
CUT_LINE_KEY = "cut_line"


class RecordError(ValueError):
    """A record that cannot be read or written as a record."""


def _schema_of(record: object) -> int:
    if not isinstance(record, dict):
        raise RecordError("a record is a JSON object")
    schema = record.get(SCHEMA_KEY)
    if isinstance(schema, bool) or not isinstance(schema, int) or schema < 1:
        raise RecordError("a record carries schema, an integer from 1")
    return schema


def _whole_entry(line: bytes) -> dict | None:
    """The entry `line` holds when it is a whole entry: ended by a line break, a JSON object carrying schema. A line
    nested past what Python's JSON reader reads (RecursionError) holds none, as one that does not parse."""
    if not line.endswith(b"\n"):
        return None
    try:
        entry = json.loads(line.decode("utf-8"))
        _schema_of(entry)
    except (ValueError, RecursionError):
        return None
    return entry


def _lines(data: bytes) -> tuple[list[int], list[dict | None]]:
    """Where each line of a log starts, and the entry each holds when it is a whole entry, else None."""
    starts, entries = [], []
    begin = 0
    while begin < len(data):
        stop = data.find(b"\n", begin) + 1 or len(data)
        starts.append(begin)
        entries.append(_whole_entry(data[begin:stop]))
        begin = stop
    return starts, entries


def _named_run(entry: dict, data: bytes, starts: list[int], index: int) -> int | None:
    """The line the run a cut-line entry names starts on, when it names exactly the bytes right before it."""
    try:
        named = entry[CUT_LINE_KEY]
        offset = named["offset"]
        run = data[offset : starts[index]]
        first = bisect.bisect_left(starts, offset, 0, index)
        # A key the entry carries beyond these three is one a later release added: it is not read.
        if starts[first] == offset and (named["length"], named["sha256"]) == (len(run), hashlib.sha256(run).hexdigest()):
            return first
    except (TypeError, KeyError):
        pass
    return None


def log_entries(data: bytes, check, note) -> list[dict]:
    """Every entry of a log holding `data`, in order, by the one rule each reader of a log keeps, the kernel's and
    the hooks': the bytes after the last whole entry left out, a run of lines a cut-line entry right after it names
    exactly skipped, no cut-line entry handed on. Any other line that is not a whole entry, and a cut-line entry
    naming other bytes than the run right before it, raise RecordError: the log cannot be read. `check` is called
    on each entry read, the latest first, and `note` with the words of each piece left out or skipped."""
    starts, entries = _lines(data)
    return [entries[index] for index in _kept(data, starts, entries, check, note)]


def log_lines(data: bytes) -> list[bytes]:
    """The lines of a log holding `data` that hold the entries log_entries hands on, in order, each as its bytes,
    its line break included; RecordError where log_entries raises it. Two copies of one log compare by these."""
    starts, entries = _lines(data)
    bounds = [*starts, len(data)]
    kept = _kept(data, starts, entries, lambda entry: None, lambda text: None)
    return [data[bounds[index] : bounds[index + 1]] for index in kept]


def _kept(data: bytes, starts: list[int], entries: list[dict | None], check, note) -> list[int]:
    """The indexes of the lines of a log holding `data` (lines `starts`, entries `entries`) whose entries
    log_entries hands on, in order, by its rule."""
    last = max((index for index, entry in enumerate(entries) if entry is not None), default=-1)
    end = starts[last + 1] if last + 1 < len(starts) else len(data)
    if end < len(data):
        note(
            f"left out the {len(data) - end} bytes after its last whole entry, from offset {end}: "
            "an append under way or cut off, which the next append names"
        )
    kept = []
    index = last
    while index >= 0:
        entry = entries[index]
        if entry is None:
            raise RecordError(f"line {index + 1} is not a whole entry, and no cut-line entry right after it names it")
        check(entry)
        if CUT_LINE_KEY not in entry:
            kept.append(index)
            index -= 1
            continue
        first = _named_run(entry, data, starts, index)
        if first is None:
            raise RecordError(f"the cut-line entry on line {index + 1} names other bytes than the run right before it")
        note(
            f"skipped the {starts[index] - starts[first]} bytes from offset {starts[first]}: "
            f"an append cut off there, named by the cut-line entry on line {index + 1}"
        )
        index = first - 1
    kept.reverse()
    return kept


# --- log_entries copy end ---


# The start-time self-check. Armed in the kernel start form, the hook is
# started as `<start path> -I -S -B <this file> <common dir>`, the common
# dir of the repository the segment launch armed it for being its one argument,
# the armed scalar, which it reads in place of the hook input's working folder.
# Started in 8.0.0's command form, with no argument, it runs no self-check.
# The name of a segment's folder: the current segment is the latest of them that holds a readable record, as the
# pin library reads it (lib/pin_common.py, current_segment) and the guard does.
_START_CHECK_SEGMENT = re.compile(r"seg-\d{8}T\d{6}Z", re.ASCII)


def _current_entries(common_dir: str) -> list[dict] | None:
    """The entries of the current segment's record on the repository whose git common dir is `common_dir`: the record
    in the latest segment folder that holds one that reads, a regular file that opens and reads as a log by the rule
    the kernel's reader keeps (the fenced log_entries). A folder with no record, with one that cannot be read or
    with a line that is not a whole entry before its last whole entry, and a name no record path takes, are skipped,
    as the pin library and the guard skip them. None where no folder holds one."""
    segments = record_path("segment-record", common_dir, segment_id="any", name="segment").parent.parent
    try:
        names = sorted((name for name in os.listdir(segments) if _START_CHECK_SEGMENT.fullmatch(name)), reverse=True)
    except OSError:
        return None
    for name in names:
        try:
            record = record_path("segment-record", common_dir, segment_id=name, name="segment")
            return log_entries(read_regular(record), lambda entry: None, lambda text: None)
        except (OSError, ValueError):
            continue
    return None


def _recorded_start_path(common_dir: str) -> str | None:
    """The start path the current segment's record holds in its latest entry that has one, on the repository whose
    git common dir is `common_dir`; None where no segment folder holds a record that reads, or no entry holds one."""
    start = None
    for entry in _current_entries(common_dir) or ():
        if isinstance(entry.get("start_path"), str):
            start = entry["start_path"]
    return start


def _start_problems(start: str) -> list[str]:
    """Each comparison of the self-check that fails for this process, against the recorded start path `start`."""
    failed = []
    if not sys.flags.isolated:
        failed.append("it runs without -I (sys.flags.isolated is 0)")
    if not sys.flags.no_site:
        failed.append("it runs without -S (sys.flags.no_site is 0)")
    running, recorded = os.path.realpath(sys.executable), os.path.realpath(start)
    if running != recorded:
        failed.append(f"it runs on the interpreter {running}, and the recorded start path {start} leads to {recorded}")
    return failed


def _start_check() -> None:
    """Let the stop go ahead uncounted when the hook, armed in the kernel start form on a repository whose segment
    record holds a start path, does not run isolated with no site on the recorded interpreter. Where no such record
    reads, or it holds no start path, there is nothing to compare."""
    if len(sys.argv) < 2:
        return
    try:
        start = _recorded_start_path(sys.argv[1])
    except StateRootError:
        start = None
    if start is None:
        return
    failed = _start_problems(start)
    if not failed:
        return
    _warn(
        "not started in the kernel start form the segment launch armed it in, isolated with no site on the recorded "
        f"interpreter: {'; '.join(failed)}; this turn is not counted"
    )
    _emit(None)


def _warn(message: str) -> None:
    """Say on stderr what the hook read past, and go on."""
    print(f"budget_stop: {message}", file=sys.stderr)


def _read_event() -> dict:
    """The Stop event, read as bytes and decoded as UTF-8, which Claude Code always writes, whatever the locale's
    codec (below Python 3.15, the stream's text would be the locale's); {} for one that is absent, is not UTF-8, or
    cannot be read as a JSON object, each said on stderr but the absent one."""
    stream = getattr(sys.stdin, "buffer", sys.stdin)
    try:
        data = stream.read() if stream is not None else b""
    except (OSError, ValueError) as exc:
        # ValueError: a stdin already closed.
        _warn(f"the Stop event cannot be read ({type(exc).__name__}); reading it as no event")
        return {}
    if isinstance(data, bytes):
        try:
            data = data.decode("utf-8")
        except UnicodeDecodeError as error:
            _warn(
                f"the Stop event is not UTF-8, which Claude Code always writes (byte 0x{data[error.start]:02x} at "
                f"offset {error.start}); reading it as no event"
            )
            return {}
    try:
        event = json.loads(data) if data.strip() else {}
    except (ValueError, RecursionError) as exc:
        # ValueError covers JSON that does not parse; RecursionError, JSON
        # nested past what Python reads.
        _warn(f"the Stop event is not JSON it can read ({type(exc).__name__}); reading it as no event")
        return {}
    if not isinstance(event, dict):
        _warn(f"the Stop event is a JSON {type(event).__name__}, not an object; reading it as no event")
        return {}
    return event


def _emit(message: str | None) -> NoReturn:
    """Exit 0 and let the stop proceed; surface a message only at and past the ceiling."""
    if message:
        print(json.dumps({"systemMessage": message, "suppressOutput": False}))
    sys.exit(0)


# The two of the run values the segment record holds that the hook reads.
_FOLDER_KEY = "implementation_artifacts"
_CEILING_KEY = "max_turns_per_story"


def _kernel_entries(common_dir: str) -> list[dict] | None:
    """The entries of the current segment's record, which hold the run values, for the hook armed in the kernel start form
    on the repository whose git common dir is `common_dir`; None, said on stderr, where no segment record reads or the
    state root cannot be placed."""
    try:
        entries, why = _current_entries(common_dir), f"no segment record of the repository whose git common dir is {common_dir} reads"
    except StateRootError as error:
        entries, why = None, str(error)
    if entries is None:
        _warn(f"{why}; nothing says which run's turns to count or where, so this turn is not counted")
    return entries


def _session_process() -> Process | None:
    """The live process CLAUDE_PID names in the hook's own environment, the session's `claude`; None where it names
    none, or the process table cannot be read."""
    try:
        return process_entry(int(os.environ.get("CLAUDE_PID", "")))
    except (ValueError, ProcessTableError):
        return None


def _in_open_run(common_dir: str, event: dict) -> dict | None:
    """The record of the open run of the repository whose git common dir is `common_dir` that the session of the Stop
    event `event` belongs to: the run run_of places it in, where the run-history chain does not say that it has ended
    for the session (run_ended); None where there is none. Where run_of places it in none and the launch entry of an open
    run names it all the same, the run's record is lost, and stderr says so."""
    process = _session_process()
    run = run_of(common_dir, event, process)
    chain = _run_log("run-history", common_dir) or []
    if run is not None:
        return None if run_ended(chain, run, event) else run
    ended = [entry.get("run_id") for entry in chain if entry.get("entry") == RUN_END_ENTRY]
    named = [entry.get("run_id") for entry in _launches(chain) if _names_session(entry, event, process)]
    lost = [str(run_id) for run_id in named if run_id not in ended]
    if lost:
        _warn(
            f"the record of this session's run {lost[-1]} is lost: it is missing, changed or cannot be read; this turn is "
            "not counted"
        )
    return None


def _folder_is_there(run: dict, impl: Path | None) -> bool:
    """Whether the artifacts folder `impl`, the one the record of the run `run` leads to, may be counted in: not one that lies
    in the run's checkout once that is gone. True where the record names no checkout a folder can have, whose values are
    read as recorded, and where there is no folder. Where the checkout is gone, stderr says so, and says what becomes of
    the folder."""
    checkout = run.get("checkout")
    if impl is None or _real_path(checkout) is None or os.path.isdir(checkout):
        return True
    gone = f"the checkout this session's run {run['run_id']} was launched in, {checkout}, is gone"
    if _parts_below(str(impl), _real_path(checkout)) is None:
        _warn(f"{gone}; the folder the count is kept in, {impl}, lies outside it and is read as recorded")
        return True
    _warn(f"{gone}, and the count is kept in its artifacts folder, which is not made again; this turn is not counted")
    return False


def _recorded_folder(values: dict) -> Path | None:
    """The artifacts folder `values`, the run values as the run reads them, hold when it is an absolute path a folder can have;
    None, said on stderr, for no value or one of another shape, so a relative path is never read against a working
    folder."""
    folder = values.get(_FOLDER_KEY)
    if isinstance(folder, str) and os.path.isabs(folder) and "\0" not in folder:
        return Path(folder)
    _warn(
        f"the current segment's record of the repository whose git common dir is {sys.argv[1]} holds no absolute path "
        f"under {_FOLDER_KEY}, the folder the count is kept in; this turn is not counted. A segment launch records it "
        "from preflight's --workflow-values"
    )
    return None


def _injected_folder(event: dict) -> Path | None:
    """The artifacts folder in 8.0.0's form: the one the environment gives, else the default under the event's cwd."""
    cwd = event.get("cwd")
    if cwd is not None and not isinstance(cwd, str):
        _warn(f"the Stop event's cwd is a JSON {type(cwd).__name__}, not a string; reading it as no cwd")
        cwd = None
    env = os.environ.get("ULTRACODE_IMPL_ARTIFACTS")
    if env:
        return Path(env)
    return Path(cwd) / "_bmad-output" / "implementation-artifacts" if cwd else None


def _ceiling(value: object) -> int:
    """The ceiling `value` gives, the recorded one or the environment's text: a whole number, or a text that reads as
    one; the default for anything else."""
    try:
        return int(str(value))
    except ValueError:
        return DEFAULT_MAX_TURNS


def _counter_name(story: str) -> str:
    """The name of the story's counter in the artifacts folder."""
    return f".budget-{story}.json"


def _current_story(impl: Path | None) -> str | None:
    """The current story id, "unknown" for an unusable marker, None for none at all."""
    sid = (os.environ.get("ULTRACODE_STORY_ID") or "").strip()
    if not sid and impl is not None:
        marker = impl / ".current-story"
        if not marker.is_file():
            return None
        # A marker that is not UTF-8 is unreadable too: raising here would
        # end the hook before it counted the turn.
        try:
            sid = marker.read_text(encoding="utf-8").strip() or "unknown"
        except (OSError, UnicodeDecodeError):
            return "unknown"
    if "\0" in sid:
        # No counter could be named after it.
        _warn("the story id holds a NUL byte, which no file name can; counting the turn against unknown")
        return "unknown"
    if "/" in sid or "\\" in sid:
        # The counter is named after it inside impl, and a separator would put
        # it in another folder: with `..` steps after it, outside impl. A
        # backslash is a separator on Windows only, but no story id holds one,
        # so it counts the same way everywhere.
        _warn(
            "the story id holds a path separator, which would name its counter in another folder; "
            "counting the turn against unknown"
        )
        return "unknown"
    if not sid:
        return None
    try:
        sid.encode("utf-8")
    except UnicodeEncodeError:
        # An ULTRACODE_STORY_ID holding bytes that are not UTF-8 decodes to
        # surrogates. It names no story, as a pointer that is not UTF-8 names
        # none.
        _warn("the story id holds bytes that are not UTF-8; counting the turn against unknown")
        return "unknown"
    try:
        name_bytes = len(os.fsencode(_counter_name(sid)))
    except UnicodeError:
        _warn(
            "the story id holds a character the file system's encoding cannot spell, so no counter "
            "can be named after it; counting the turn against unknown"
        )
        return "unknown"
    if name_bytes > _NAME_MAX:
        # Past it, the counter could not be read or written.
        _warn(
            f"the story id is too long for a file name: its counter's name would pass {_NAME_MAX} bytes; "
            "counting the turn against unknown"
        )
        return "unknown"
    if impl is not None and _path_too_long(impl / _counter_name(sid)) and not _path_too_long(impl / _counter_name("unknown")):
        # The same for the whole path, when unknown's counter still fits: a
        # shorter id than "unknown" would gain nothing from it.
        _warn(
            "the path of the story's counter would pass the longest path the system takes; "
            "counting the turn against unknown"
        )
        return "unknown"
    return sid


def _path_too_long(path: Path) -> bool:
    """Whether the system refuses path as longer than it takes: ENAMETOOLONG,
    or Windows's "filename or extension is too long". Any other answer, no
    such file included, is False."""
    try:
        os.lstat(path)
    except OSError as exc:
        return exc.errno == errno.ENAMETOOLONG or getattr(exc, "winerror", None) == _WINDOWS_PATH_TOO_LONG
    except ValueError:
        return False
    return False


def _regular_or_absent(path: Path) -> bool:
    """Whether path names a regular file or nothing; False for a symlink, a
    FIFO, a folder or any other file, which the hook neither reads nor writes
    through. An error that says neither (no access, say) is left to the read
    or the write to report."""
    try:
        return stat.S_ISREG(os.lstat(path).st_mode)
    except (OSError, ValueError):  # nothing there (FileNotFoundError) included
        return True


def _read_text(path: Path) -> str:
    """The UTF-8 text of the regular file at path, opened without following a
    symlink at its name or waiting on a FIFO there; _NotRegular for any other
    file, FileNotFoundError for none."""
    fd = os.open(path, _READ_FLAGS)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise _NotRegular(path.name)
        chunks = []
        while chunk := os.read(fd, 65536):
            chunks.append(chunk)
    finally:
        os.close(fd)
    return b"".join(chunks).decode("utf-8")


def _write_text(path: Path, text: str) -> None:
    """Write text to path through a new file in its folder, renamed onto the
    name: whatever sits at the name is replaced, never written through. The
    new file's name starts with `.budget-` and ends in `.tmp`, so preflight's
    purge of `.budget-*` takes one a crash left behind.

    Where that fails (a folder the hook may change files in but not add names
    to, or a path the new file's longer name takes past the longest the
    system takes), it writes into the file at the name instead, through
    _write_in_place, and raises the first error when that fails too."""
    data = text.encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        _write_through_new_file(path, data)
    except OSError as exc:
        try:
            _write_in_place(path, data)
        except (OSError, _NotRegular):
            raise exc from None


def _write_in_place(path: Path, data: bytes) -> None:
    """Write data into the file at path, or into a new one there, opened
    without following a symlink at its name or waiting on a FIFO there. It
    writes only into a regular file no other name links to (a hard link to a
    file outside the state dir, say), raising _NotRegular for any other, and
    truncates it only once fstat has shown that."""
    fd = os.open(path, _IN_PLACE_FLAGS, 0o666)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise _NotRegular(path.name)
        os.ftruncate(fd, 0)
        while data:
            data = data[os.write(fd, data) :]
    finally:
        os.close(fd)


def _write_through_new_file(path: Path, data: bytes) -> None:
    temp = path.parent / f".budget-{os.getpid()}-{os.urandom(4).hex()}.tmp"
    fd = os.open(temp, _CREATE_FLAGS, 0o666)
    try:
        try:
            while data:
                data = data[os.write(fd, data) :]
        finally:
            os.close(fd)
        os.replace(temp, path)
    except BaseException:
        try:
            os.unlink(temp)
        except OSError:
            pass
        raise


def _load_state(path: Path) -> dict:
    try:
        data = json.loads(_read_text(path))
        return {"turns": int(data.get("turns", 0))}
    except FileNotFoundError:
        return {"turns": 0}
    except (OSError, ValueError, TypeError, AttributeError, OverflowError, RecursionError, _NotRegular) as exc:
        # Not a count it can read (not JSON, not an object, nested past what
        # Python reads, an infinite or absent number, or a link or a FIFO put
        # at the name since _regular_or_absent looked): it restarts at 0.
        _warn(f"{path.name} is not a count it can read ({type(exc).__name__}); counting from 0")
        return {"turns": 0}


def _save_state(path: Path, state: dict) -> None:
    try:
        _write_text(path, json.dumps(state))
    except (OSError, ValueError) as exc:
        _warn(f"could not write {path.name} ({type(exc).__name__}); this turn is not counted")


def _not_regular_note(path: Path, outcome: str) -> None:
    _warn(f"{path.name} is a symlink or not a regular file, which it neither reads nor writes through; {outcome}")


def main() -> None:
    # Below Python 3.15, a filesystem encoding other than UTF-8 garbles the paths of the records and the counter: no
    # turn is counted, before anything is read.
    problem = encoding_problem()
    if problem is not None:
        _warn(f"{problem}; this turn is not counted")
        _emit(None)
    _start_check()
    event = _read_event()
    if len(sys.argv) < 2:
        impl = _injected_folder(event)
        max_turns = _ceiling(os.environ.get("ULTRACODE_MAX_TURNS"))
    else:
        entries = _kernel_entries(sys.argv[1])
        if entries is None:
            _emit(None)  # nothing to count by; 8.0.0's values are never read in its place
        run = _in_open_run(sys.argv[1], event)
        if run is None:
            _emit(None)  # no turn of a run
        values = workflow_values(entries, run.get("checkout"))
        impl = _recorded_folder(values)
        if not _folder_is_there(run, impl):
            _emit(None)  # no folder to count it in
        max_turns = _ceiling(values.get(_CEILING_KEY))
    if impl is None:
        _emit(None)  # nowhere to keep state; proceed

    story = _current_story(impl)
    if story is None:
        _emit(None)  # no story yet: not a story's turn to count

    state_path = impl / _counter_name(story)
    if story != "unknown" and not _regular_or_absent(state_path):
        _not_regular_note(state_path, "counting the turn against unknown")
        story = "unknown"
        state_path = impl / _counter_name(story)
    if not _regular_or_absent(state_path):
        _not_regular_note(state_path, "this turn is not counted")
        _emit(None)
    state = _load_state(state_path)
    state["turns"] += 1
    _save_state(state_path, state)

    if state["turns"] < max_turns:
        _emit(None)
    _emit(
        f"UltraCode-Goal: the turns recorded for story {story} have reached {_CEILING_KEY} (turns {state['turns']}/"
        f"{max_turns}). The count is a record: nothing stops, splits or escalates the story on it."
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001  (exit 1 here is a lost turn and a hook error, nothing more)
        _warn(f"stopped on {type(exc).__name__}: {exc}; the stop proceeds")
        sys.exit(0)
