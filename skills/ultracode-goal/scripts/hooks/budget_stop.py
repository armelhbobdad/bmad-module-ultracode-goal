#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""UltraCode-Goal turn-budget Stop hook (Claude Code hook).

Counts Stop events (turns) for the current story against max_turns_per_story.
On overrun it writes its turn-ceiling marker and surfaces a clear message, then
LETS THE STOP PROCEED. The conductor promotes that marker to a budget-overrun
escalation only when the story's gate escalates it on this count; a story
that advances gets a sizing note instead (references/execute.md).

Turns are the only thing counted here: this layer sees one event per stop and
no usage totals, so any other ceiling could never fire and none is claimed.

A runaway story is bounded by three layers, in order of authority:
  1. the "…or stop after N turns" clause inside a /goal condition, but only
     when an operator started a /goal whose own condition carries one, and then
     it bounds the session rather than the story: the conductor has no way to
     start a /goal itself, so in most sessions this layer is absent;
  2. the gate's re-loop budget: before each re-loop the conductor reads the
     turn count this hook keeps, and a reloop that would exceed
     max_turns_per_story becomes an escalate. That count advances once per
     Stop, so it cannot see re-loops spent inside a single response;
  3. this hook, as RECORDER. A Stop hook fires only when Claude is *already*
     trying to stop, so it cannot interrupt a /goal condition mid-turn. It
     records the overrun and warns; it is advisory end to end and never blocks.

A Stop with no current story at all (no ULTRACODE_STORY_ID and no
.current-story marker, as before a project's first story's step 0 once the
hooks are armed) is not a story's turn: nothing is counted and nothing is
written, so the hook never leaves a stray .budget-unknown.json in the tree.
An empty or unreadable marker (one that is not UTF-8 included) still counts
against "unknown", because a story may be in flight behind it, and so does a
story id that holds a NUL byte, which no counter's file name can, or a slash
or a backslash, which would name the counter and the turn-ceiling marker in
another folder (outside the state dir, with `..` steps after it), or bytes
that are not UTF-8 (an ULTRACODE_STORY_ID's), which the marker's text cannot
hold, or a character the file system's encoding cannot spell, or that is too
long for a file name: the marker's name, the longer of the two, would pass
255 bytes. An id whose marker's whole path would pass the longest path the
system takes counts against "unknown" too, when unknown's marker path does
not; the system says so with ENAMETOOLONG, or on Windows with error 206, and
where it answers otherwise (Windows may say the path is not found), the turn
counts against the story and the marker's write says on stderr why it failed.

The hook reads and writes only a regular file at the counter's and the
marker's names. It opens the counter without following a symlink at its name
or waiting on a FIFO there, and writes each through a new file in the state
dir renamed onto the name, so neither write goes through a link put there.
Where it cannot make or rename that file (a state dir it may change files in
but not add names to, or a path the new file's longer name takes past the
system's longest), it writes into the file at the name instead, opened the
same way, and only into a regular file that no other name links to. A
name that holds a symlink, a FIFO, a folder or any other file that is not a
regular one is left as it is and said on stderr: at the counter's, the turn
counts against "unknown" (and goes uncounted when unknown's counter holds one
too); at the marker's, no marker is written, and the overrun message says so.

The hook exits 0 whatever it is given. Claude Code ignores `onFailure` on
Stop, so a budget hook that exited 1 would only print a hook error, and the
turn it should have counted would be lost. The hook reads its input as
UTF-8, which Claude Code always writes, whatever the locale's codec. A Stop
event that is not UTF-8, is not a JSON object, or is nested past what Python
reads, reads as no event. The turn is then counted only where the run
injects ULTRACODE_IMPL_ARTIFACTS, as 8.0.0's hook form does: it still names
the state dir, and the story is read from ULTRACODE_STORY_ID or from the
.current-story marker there. Armed in the kernel start form, whose command
injects nothing, the hook finds no state dir in an event it could not read,
and counts no turn. Each such read-past is said
on stderr, which Claude Code shows in its debug output, and any other error
ends the hook with exit 0 and its name on stderr.

Below Python 3.15, where the filesystem encoding is not UTF-8 (a start
under -I takes the locale's codec, such as GB18030 or Big5), the hook counts
no turn, reads nothing, and says on stderr why and how to start Claude Code
under a UTF-8 locale, as it does when it was not started in the kernel start
form: the paths of the records, the counter and the marker cannot be read as
written.

Every other Stop counts, including one that ends a response that only
acknowledged a background task's notification. The Stop input carries the
response's final text and the tasks still in flight, not its tool calls, and
the transcript may not hold the final message yet, so the hook cannot tell
waiting from work and does not try: skipping a Stop on a guess would let a
story that keeps a task running spend responses the ceiling never sees.
Execute keeps waits few instead (references/execute.md, "Waiting spends
turns").

Hook contract (reads one JSON object on stdin):
  in : {session_id, cwd, hook_event_name:"Stop", ...}
  out: exit 0. We never set decision:"block" (we WANT the stop to proceed);
       on overrun we emit {systemMessage, suppressOutput:false} so the user
       sees the overrun. JSON is best-effort; absence is also valid.

State + config (env wins so the conductor injects per-story values):
  ULTRACODE_IMPL_ARTIFACTS    state dir; default <cwd>/_bmad-output/implementation-artifacts
  ULTRACODE_STORY_ID          current story id; else <impl>/.current-story
  ULTRACODE_MAX_TURNS         int; default 25

Any other ULTRACODE_* variable a conductor still injects is ignored here,
but for ULTRACODE_STATE_ROOT, which its copy of the record resolver reads.

Start-time self-check: the segment launch arms the hook in the kernel start
form, `<start path> -I -S -B <skill-root>/scripts/hooks/budget_stop.py
<common dir>`, each path as a kernel call writes it, the git common dir of the
repository it pinned being the hook's one argument, the armed scalar. Started
so, before it reads the event, the hook lets the stop go ahead uncounted, exit
0 with nothing on stdout and nothing booked, unless it runs isolated with no
site (`sys.flags.isolated`, `sys.flags.no_site`) on the recorded interpreter:
the real path of `sys.executable` is the real path of the start path the
current segment's record holds in its latest entry that has one, read through
its fenced copy of the record resolver, lib/ucg_records.py; stderr names each
comparison that failed. Where the scalar leads to a repository with no pin
witness or no segment record holding a start path, it skips the self-check and
books as in 8.0.0's form, from its environment and its defaults; started in
8.0.0's command form, with no argument, it runs no self-check either. On a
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
Turn-ceiling marker: <impl>/.escalation-<story>.md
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
from pathlib import Path
from types import MappingProxyType
from typing import NoReturn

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
# copy of the record resolver, lib/ucg_records.py, between the two fence
# lines below: the parts of it the start-time self-check calls, each line
# the module's own, in the module's order, its reader of `.git` left out,
# since the hook is handed its common dir.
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


def same_common_dir(first: str | os.PathLike, second: str | os.PathLike) -> bool:
    """Whether two paths name one git common dir, read as the key reads them."""
    return os.path.normcase(os.path.realpath(first)) == os.path.normcase(os.path.realpath(second))


def _pinned_location(common_dir: str | os.PathLike) -> tuple[Path, str] | None:
    """The state-root path and the common dir pin copy 1 records; None while it is absent or cannot be read."""
    path = common_dir_home(common_dir) / RECORD_KINDS["pin-copy-1"][1]
    try:
        with open(path, "rb") as handle:
            record = json.loads(handle.read())
    except (OSError, ValueError):
        return None
    if not isinstance(record, dict):
        return None
    root, served = record.get("state_root"), record.get("common_dir")
    if not isinstance(root, str) or not os.path.isabs(root) or not isinstance(served, str):
        return None
    return Path(root), served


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
# Started in 8.0.0's command form, with no argument, it keeps 8.0.0's
# behaviour and runs no self-check.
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
            if not stat.S_ISREG(os.stat(record).st_mode):
                continue
            with open(record, "rb") as handle:
                data = handle.read()
            return log_entries(data, lambda entry: None, lambda text: None)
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
    record holds a start path, does not run isolated with no site on the recorded interpreter. Where the armed
    scalar leads to no pin witness or no such record, the hook books as in 8.0.0's form."""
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
    """Exit 0 and let the stop proceed; surface a message only on overrun."""
    if message:
        print(json.dumps({"systemMessage": message, "suppressOutput": False}))
    sys.exit(0)


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, "") or default)
    except ValueError:
        return default


def _impl_artifacts(cwd: str | None) -> Path | None:
    env = os.environ.get("ULTRACODE_IMPL_ARTIFACTS")
    if env:
        return Path(env)
    if cwd:
        return Path(cwd) / "_bmad-output" / "implementation-artifacts"
    return None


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
        # Neither the counter nor the marker could be named after it.
        _warn("the story id holds a NUL byte, which no file name can; counting the turn against unknown")
        return "unknown"
    if "/" in sid or "\\" in sid:
        # The counter and the marker are named after it inside impl, and a
        # separator would put them in another folder: with `..` steps after
        # it, outside impl. A backslash is a separator on Windows only, but
        # no story id holds one, so it counts the same way everywhere.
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
        # surrogates: its counter could be named, but the marker's UTF-8 text
        # could not hold the id, so the ceiling never wrote one.
        _warn(
            "the story id holds bytes that are not UTF-8, which its turn-ceiling marker cannot hold; "
            "counting the turn against unknown"
        )
        return "unknown"
    try:
        name_bytes = len(os.fsencode(f".escalation-{sid}.md"))
    except UnicodeError:
        _warn(
            "the story id holds a character the file system's encoding cannot spell, so no counter "
            "can be named after it; counting the turn against unknown"
        )
        return "unknown"
    if name_bytes > _NAME_MAX:
        # The marker's name is two bytes longer than the counter's, so an id
        # that fits it fits both. Past it, the marker could not be written,
        # and two bytes further the counter could not be read or written.
        _warn(
            f"the story id is too long for a file name: its turn-ceiling marker's name would pass "
            f"{_NAME_MAX} bytes; counting the turn against unknown"
        )
        return "unknown"
    if (
        impl is not None
        and _path_too_long(impl / f".escalation-{sid}.md")
        and not _path_too_long(impl / ".escalation-unknown.md")
    ):
        # The same for the whole path, when unknown's marker still fits: a
        # shorter id than "unknown" would gain nothing from it.
        _warn(
            "the path of the story's turn-ceiling marker would pass the longest path the system takes; "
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
    # Below Python 3.15, a filesystem encoding other than UTF-8 garbles the paths of the records, the counter and the
    # marker: no turn is counted, before anything is read.
    problem = encoding_problem()
    if problem is not None:
        _warn(f"{problem}; this turn is not counted")
        _emit(None)
    _start_check()
    event = _read_event()
    cwd = event.get("cwd")
    if cwd is not None and not isinstance(cwd, str):
        _warn(f"the Stop event's cwd is a JSON {type(cwd).__name__}, not a string; reading it as no cwd")
        cwd = None
    impl = _impl_artifacts(cwd)

    if impl is None:
        _emit(None)  # nowhere to keep state; proceed silently

    story = _current_story(impl)
    if story is None:
        _emit(None)  # no story yet: not a story's turn to count
    max_turns = _int_env("ULTRACODE_MAX_TURNS", DEFAULT_MAX_TURNS)

    state_path = impl / f".budget-{story}.json"
    if story != "unknown" and not _regular_or_absent(state_path):
        _not_regular_note(state_path, "counting the turn against unknown")
        story = "unknown"
        state_path = impl / f".budget-{story}.json"
    if not _regular_or_absent(state_path):
        _not_regular_note(state_path, "this turn is not counted")
        _emit(None)
    state = _load_state(state_path)
    state["turns"] += 1
    _save_state(state_path, state)

    if state["turns"] < max_turns:
        _emit(None)

    detail = f"turns {state['turns']}/{max_turns}"

    marker = impl / f".escalation-{story}.md"
    written = False
    if not _regular_or_absent(marker):
        _not_regular_note(marker, "no marker is written")
    else:
        try:
            _write_text(
                marker,
                f"# Turn ceiling reached: story {story}\n\n"
                f"Story turn ceiling reached ({detail}). Unless this story advances at "
                f"its gate, UltraCode-Goal escalates it: re-scope, split, or hand off. "
                f"If it advances, this is a sizing note, not an escalation. A Stop hook "
                f"cannot interrupt a session mid-turn, so this marker is a record: the "
                f"conductor's checks against this count, at a resume and before each "
                f"re-loop, are what stop the story.\n",
            )
            written = True
        except (OSError, ValueError) as exc:
            _warn(f"could not write {marker.name} ({type(exc).__name__})")

    where = f"Marker written to {marker}." if written else f"No marker was written at {marker}: stderr says why."
    _emit(
        f"UltraCode-Goal: story {story} reached its turn ceiling ({detail}). "
        f"{where} It escalates if its gate does not advance it; "
        f"if the gate advances it, the overrun becomes a sizing note."
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001  (exit 1 here is a lost turn and a hook error, nothing more)
        _warn(f"stopped on {type(exc).__name__}: {exc}; the stop proceeds")
        sys.exit(0)
