#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""The pin library: the witnesses of a pin, the opt-in state, the manifest, and
the pin and pin-history writer.

A shared kernel module, not a command: scripts import it as
``from lib import pin_common``. Every record it reads or writes is found
through the resolver, ``lib/ucg_records.py``, and written through
``lib/record_io.py``.

The pin lives in two homes, each a pin copy beside a pin-history copy:

- pin copy 1 and the pin-history copy in the common dir's own folder,
  ``<git common dir>/ucg/``;
- pin copy 2 and the pin history under the state root, in ``pin/``.

Both pin copies hold the same bytes, one JSON object: ``schema``, the common
dir it serves (``common_dir``, its real path), the state root's path
(``state_root``), the segment whose launch wrote it (``segment``), the UCG
version (``ucg_version``), the manifest digest (``pin_digest``), the hash of
each manifest input by its name (``manifest``) and the time it was written
(``written_at``). The resolver reads the state root from pin copy 1.

A pin-history entry is one line of each history copy, an object carrying
``schema``, its vocabulary ``class`` and its ``reason``; an entry of class
``opt-in`` records its names under ``entries``. Its hash is the sha256 of its
line as the copies hold it, line break included (``entry_hash``). Every
append writes the common-dir copy first, then the state-root copy
(``append_history``), one entry at a time, so a failure between the two
leaves the common-dir copy one line longer. Before the first entry of a pair
(neither copy holding a byte) it makes the state-root copy exist empty, so
that failure leaves two copies the agreement rule accepts there too; and
where the copies agree only by that rule, an earlier append having stopped
between its two writes, it first appends the missing line to the shorter
copy, the line the current segment's record carries, as the reader accepts
it and no other, so the next append leaves the copies byte-equal. A launch
that opens a new segment brings the pair level the same way before it
writes there (``level_histories``), while the segment whose record carries
the line is still the current one. A line only an earlier segment's record
carries is never appended: the reader reads that pair as broken, and so it
stays. An absent copy beside one holding entries is left absent, and reads
broken.

A segment's folder, ``segments/<segment id>/`` under the state root, holds its
records by name: the segment record (``segment``), whose entries carry the pin
digest under ``pin_digest`` and the hashes of the pin-history entries they
carry under ``pin_history_hashes``, and the launch plan-row record
(``plan-rows-launch``). The current segment is the latest of the segment ids
(ASCII digits only) whose folder there holds a segment record that reads: a
regular file that opens and reads as a log by the rule every reader of a log
keeps (``record_io.log_entries``, which both hooks hold line for line), so a
record with a line that is not a whole entry before its last whole entry does
not read, while a cut-off piece after its last whole entry is left out. A
launch writes its record before anything else lands in a new folder, so a
folder with no record, or one whose record does not read, which a cut launch
or anyone with access to the state root can leave, is no segment's yet, and
every reader of the current segment (``current_segment``, the guard, the Stop
hook, ``rearm.py``, a later launch) skips it alike. The
last completed launch is the latest segment whose readable record holds the
``launch`` entry a launch appends last, once its pin and its pin-history
entries are written (``last_launch_segment``); before the pin, the launch
appends a ``pin-write`` entry naming the digest it writes (``pin_written``),
so a pin pair it left half-written tells itself apart from one broken any
other way (``half_written_by``), also where two or more launches stopped in a
row since the last completed one (``half_made_since_launch``): pin copy 2 absent
only before a first pin, and the pin-history copies holding no entry only where
no record holds a ``launch`` entry. A pin break appends such an entry too, and
once its pin is written a ``pin-break-consumed`` entry that closes it, so a pair
a pin break left between its two pin copies is told apart the same way
(``half_written_by_pin_break``). An entry of the run-history chain
carries the pin digest under ``pin_digest`` too. ``refuse_newer_records``
raises ``record_io.NewerSchemaError``, naming the file, where either pin copy
or either pin-history copy holds a record a newer release wrote: every launch
asks it under the launch lock before it writes anything.

- ``has_pin(common_dir)`` is true when any one witness exists: either pin copy,
  either pin-history copy, or an entry carrying a pin digest in the run-history
  chain or in any segment record. A log or a folder that cannot be read counts
  as one, so a damaged witness never reads as none. The dated old pin-history
  copies are never read. It stands between two fence lines and calls the
  resolver by the bare names ``lib/ucg_records.py`` defines and nothing but
  the standard library, so the guard can hold it line for line beside its own
  copy of the resolver.
- ``pin_pair_sound(common_dir, carried)`` tells whether the pin pair reads
  sound: both pin copies readable, byte-equal and a pin a reader takes, both
  pin-history copies readable and agreeing. It stands between two fence
  lines with ``BROKEN_PIN_WAY_OUT``, the way out every refusal on a broken
  pin names, so the guard holds both line for line.
- ``opt_in_state(common_dir)`` reads ``never`` only when no witness exists. It
  reads ``broken`` when either pair (the two pin copies, the two pin-history
  copies) is not both present, readable and agreeing, when pin copy 1 cannot
  be read, and when pin copy 1 records another common dir than the current one
  (a moved or a copied repository folder). Otherwise it reads the entries
  folded by name, in pin-history order, from the entries of class ``opt-in``
  alone: each name once, where it first stands. Nothing else is read: a live
  file a feature uses turns no entry on or off. A pin or a pin-history entry a
  newer release wrote is refused, naming the way out.
- Two pin copies agree when byte-equal. Two pin-history copies agree when,
  each read by the log rule (``record_io.log_lines``: a piece an append cut off
  part-way, and the cut-line entry the next append writes to name it, left
  out), they hold the same lines, or one holds the other's lines plus one final
  line whose hash the current segment's record carries. Once a segment launch
  completed, a copy that holds no entry reads as broken, whatever the other
  holds: that launch wrote its entries into both before it completed.
- ``manifest(project_root, segment_id)`` hashes, input by input, both installed
  UCG copies (each UCG skill folder under ``.claude/skills/``, and the whole
  ``_bmad/ucg/``), each TEA skill folder a run profile can delegate to,
  TEA's configuration, both UCG configuration layers, the customization
  layers ``_bmad/custom/<skill>.toml`` and ``.user.toml`` of each UCG and TEA
  skill a run invokes, the BMAD configuration files those skills read,
  ``.claude/settings.json``, ``.claude/settings.local.json`` but its
  ``permissions.allow`` list (every other key of that file is hashed, each
  sibling of the allow list included; in a linked worktree the file is the main
  checkout's where it holds UCG's hooks or does not read, as
  ``settings_layers.local_files`` tells), the same-named folder of each of those
  UCG and TEA skills in the personal skills folder (``personal_skills_folder``,
  where preflight's skill check looks too: Claude Code runs a personal copy in
  place of the project's), each named ``personal-skills/<skill>`` and recorded
  as absent where there is none, also where the personal skills folder is a
  file, a dangling link or a folder this account cannot search, from which
  Claude Code loads nothing, and the segment's launch plan-row record. Where UCG's guard runs from the skill copy of
  another checkout, as in a linked worktree whose hooks are the main checkout's, and that copy does not hold what this
  checkout's own does, it hashes that copy too, named ``guard-copy/`` with the input it is there. Every file of an installed folder is hashed but what a
  ``__pycache__`` folder below it holds: the walk leaves out each name
  ``__pycache__``, a link or a file of that name too, with all it holds.
  Each line of an input names its path below the input (``.`` for the input
  itself) and its kind: ``absent``, ``dir``, ``file`` (raw-byte sha256),
  ``settings`` (the local settings file without its allow list, an empty
  ``permissions`` object read as none, as JSON with sorted keys and each
  character past ASCII escaped: no Unicode normalization, so two normal forms
  of one path, which name two files, hash apart), ``link`` (its target as
  written, then what it leads to, a folder that leads back into one being
  walked recorded as ``loop``) or ``other`` (a special file, never opened).
  Names are written byte for byte, a backslash doubled and each byte past ASCII
  as an escape, so no two names read alike. A local settings file that is no
  JSON object is hashed as raw bytes; ``local_settings_hash(content)`` is the
  hash that input gets when the file holds ``content``. A path
  that cannot be read refuses the manifest with ``ManifestError``. Nothing of
  the interpreter or of uv is hashed, nor any git configuration file, nor a
  per-story marker (``.baseline-<story id>``, ``.tests-ran-<story id>``), nor
  the project's own definitions: its agents (``.claude/agents/``), its
  commands (``.claude/commands/``), the ``.claude/skills/`` folders that are
  neither UCG's nor TEA's, and its instruction files (``CLAUDE.md`` and the
  like).
- ``read_pin(common_dir)`` is the pin pin copy 1 holds, None where it cannot
  be read or holds no manifest; ``differences(pinned, current)`` names each
  input whose hash in a manifest differs from the one the pin holds, with both
  hashes, an input only the pin holds among them, and ``input_path`` says where
  an input lies. ``preflight_check.py --assert-armed`` fails a story start on
  any of them, under the kind ``PIN_MISMATCH``, and ``rearm.py`` prints them
  before it writes; ``RE_PIN`` names the re-pin that takes changed inputs as
  pinned, for both. A state that reads ``broken`` fails that start under a kind
  of its own, ``DAMAGED_PIN``.
- ``witnesses(common_dir)`` is what each of the four files of the pin holds,
  as the broken-state ruling shows them (``resolve_write.py``): in a moved or a
  copied folder the state root's two are read below the state root pin copy 1
  still names (``ucg_records.old_root``), and left there. The readers of the
  current segment and its record take that root too (``root``), and so does
  ``manifest`` (``state``) for the plan-row record. ``read_state(common_dir)`` is
  the opt-in state with, where it reads ``broken``, which of the four files are at
  fault and why; it refuses a record a newer release wrote in any of the four.
  ``file_bytes`` reads a file only once it is no pipe or device, whose read may
  never end, and every reader of the four files reads through it.
- The way out of a refusal whose answer is a step-log entry is the step of
  `/ucg-resolve` that writes it (``resolve_step``), with the line the operator
  appends in a terminal outside the session (``operator_appends``) only where no
  armed guard can write the handoff slot that step takes. Both stand in the
  fenced block the guard holds line for line.

Stdlib only; POSIX only (through ``lib/record_io.py``).
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
import time
from pathlib import Path
from typing import NamedTuple

from lib import record_io
from lib.ids import SEGMENT_ID
from lib.record_io import RecordError, log_lines
from lib.ucg_records import (
    GitLayoutError,
    can_be_a_path,
    find_common_dir,
    old_root,
    path_below,
    read_regular,
    record_path,
    same_common_dir,
    state_root,
)
from lib.vocab import RED_KINDS

# --- has_pin copy begin: the standard library and the resolver's bare names only, so the guard can hold this block line for line ---
# The segment record's name in its segment's folder.
SEGMENT_RECORD = "segment"
# The key an entry of the run-history chain or of a segment record carries a pin digest under.
PIN_DIGEST_KEY = "pin_digest"
# The pin copy and the pin-history copy of each home: the common dir's, then the state root's.
_HAS_PIN_COMMON_DIR_FILES = ("pin-copy-1", "pin-history-copy")
_HAS_PIN_STATE_ROOT_FILES = ("pin-copy-2", "pin-history")
# A segment id that stands for any, to find the folder every segment's folder lies in.
_HAS_PIN_ANY_SEGMENT = "any"


def _has_pin_digest_entry(path) -> bool:
    """Whether the log at `path` holds an entry carrying a pin digest; one that cannot be read counts as one."""
    try:
        data = read_regular(path)
    except FileNotFoundError:
        return False
    except OSError:
        return True
    for line in data.split(b"\n"):
        try:
            entry = json.loads(line)
        except (ValueError, RecursionError):
            continue
        if isinstance(entry, dict) and entry.get(PIN_DIGEST_KEY):
            return True
    return False


def _has_pin_file(path) -> bool:
    """Whether a pin file stands at `path`; one in a folder that cannot be searched counts as one."""
    try:
        os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        return True
    return True


def has_pin(common_dir) -> bool:
    """Whether any witness of a pin exists for the repository whose git common dir is `common_dir`."""
    for kind in _HAS_PIN_COMMON_DIR_FILES:
        if _has_pin_file(record_path(kind, common_dir)):
            return True
    if _has_pin_digest_entry(record_path("run-history", common_dir)):
        return True
    for kind in _HAS_PIN_STATE_ROOT_FILES:
        if _has_pin_file(record_path(kind, common_dir)):
            return True
    segments = record_path("segment-record", common_dir, segment_id=_HAS_PIN_ANY_SEGMENT, name=SEGMENT_RECORD).parent.parent
    try:
        names = os.listdir(segments)
    except FileNotFoundError:
        return False
    except OSError:
        return True
    for name in names:
        try:
            record = record_path("segment-record", common_dir, segment_id=name, name=SEGMENT_RECORD)
        except ValueError:
            continue
        if _has_pin_digest_entry(record):
            return True
    return False


# The branches the guard protects on a pinned repository whose current segment's record names none.
RECORDED_PROTECTED_DEFAULT = ("main", "master")


def recorded_protected_branches(values: dict) -> list[str]:
    """The branches the guard protects on a pinned repository, by the workflow values `values` its current segment's
    record holds: each name of a `protected_branches` list that is text, stripped, a blank one left out; the default
    where that leaves none or the value is no list. A segment launch records the tips of these very branches."""
    branches = values.get("protected_branches")
    names = [b.strip() for b in branches if isinstance(b, str) and b.strip()] if isinstance(branches, list) else []
    return names or list(RECORDED_PROTECTED_DEFAULT)


# --- has_pin copy end ---


# --- pin_state copy begin: the standard library and the bare names of the resolver and the log rule only, so the guard can hold this block line for line ---
# The schema of the pin this release writes and reads.
PIN_SCHEMA = 1
# The key a segment-record entry carries the hashes of the pin-history entries it carries under.
CARRIED_KEY = "pin_history_hashes"
# The way out of a pin pair the pin library reads as broken, as each refusal on one names it.
BROKEN_PIN_WAY_OUT = (
    "a broken-state ruling in the step log, which the next segment launch consumes, opening a new segment and "
    "writing a new pin"
)


def step_log_line(kind: str) -> str:
    """A step-log entry of `kind` (`boundary-declaration`, `pin-break-ruling` or `broken-state-ruling`) as the operator
    appends it: one JSON line whose time, now, makes it one no launch has consumed yet."""
    return json.dumps({"schema": 1, "entry": kind, "written_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})


def operator_appends(kind: str, common_dir) -> str:
    """The words of a refusal whose way out is a step-log entry of `kind`: the operator appends it, in a terminal
    outside the session, since the guard refuses a session's write under the state root; the line, and the file."""
    return (
        f"the operator appends, in a terminal outside the session, the line {step_log_line(kind)} to the step log, "
        f"{record_path('step-log', common_dir)} (its folder made where it is absent)"
    )


def resolve_step(kind: str, common_dir, armed: bool, where: str = "") -> str:
    """The words of a refusal whose way out is a step-log entry of `kind`: the step of `/ucg-resolve` that writes it from
    the operator's answer, `where` naming the session it is answered in where that is another than this one. Only where
    no armed guard can write the handoff slot that step takes (`armed` false) does the line the operator appends
    follow."""
    named, _dash, last = kind.rpartition("-")
    step = f"the {named} {last} in `/ucg-resolve` writes that entry from the operator's answer"
    if armed:
        return f"{step}{where}"
    return f"{step}, but no armed guard of UCG's can write the handoff slot of that step here, so {operator_appends(kind, common_dir)}"


def file_bytes(path) -> bytes:
    """The bytes of the file at `path`, a regular one, as read_regular reads it and raising what it raises."""
    return read_regular(path)


def line_hash(line: bytes) -> str:
    """The hash of one pin-history line, its line break included."""
    return hashlib.sha256(line).hexdigest()


def histories_agree(first: bytes, second: bytes, carried) -> bool:
    """Whether two pin-history copies agree, each read by the log rule (log_lines), so a piece an append cut off
    part-way, and the cut-line entry that names it, are left out: the same lines, or one the other's lines plus one
    final line whose hash is among `carried`. A copy that does not read by that rule agrees with none."""
    try:
        shorter, longer = sorted((log_lines(first), log_lines(second)), key=len)
    except RecordError:
        return False
    if shorter == longer:
        return True
    return len(longer) == len(shorter) + 1 and longer[:-1] == shorter and line_hash(longer[-1]) in carried


def pin_held(data: bytes, common_dir) -> dict | None:
    """The pin the bytes `data` of a pin copy hold, when a reader takes it: a JSON object of a schema from 1 to
    PIN_SCHEMA, serving the common dir `common_dir`, with an absolute state root, each a path a file can have; None
    otherwise."""
    try:
        record = json.loads(data)
    except (ValueError, RecursionError):
        return None
    if not isinstance(record, dict):
        return None
    schema = record.get("schema")
    if isinstance(schema, bool) or not isinstance(schema, int) or not 1 <= schema <= PIN_SCHEMA:
        return None
    root, served = record.get("state_root"), record.get("common_dir")
    if not isinstance(root, str) or not os.path.isabs(root) or not isinstance(served, str):
        return None
    if not can_be_a_path(root) or not can_be_a_path(served):
        return None
    return record if same_common_dir(served, common_dir) else None


def pin_pair_sound(common_dir, carried) -> bool:
    """Whether the pin pair of the repository whose git common dir is `common_dir` reads sound: both pin copies
    readable and holding the same bytes, a pin a reader takes (pin_held), and both pin-history copies readable and
    agreeing (histories_agree) by the hashes `carried`, those the current segment's record carries. Anything else
    reads broken."""
    try:
        pins = [file_bytes(record_path(kind, common_dir)) for kind in ("pin-copy-1", "pin-copy-2")]
        histories = [file_bytes(record_path(kind, common_dir)) for kind in ("pin-history-copy", "pin-history")]
    except OSError:
        return False
    if pins[0] != pins[1] or pin_held(pins[0], common_dir) is None:
        return False
    return histories_agree(histories[0], histories[1], carried)


# --- pin_state copy end ---


HISTORY_SCHEMA = 1
SEGMENT_SCHEMA = 1
# The kind of the failed check on a pin: the one RED kind of lib/vocab.py's on it, which no close drops.
[PIN_MISMATCH] = [kind for kind in RED_KINDS if kind.startswith("pin-")]
# The kind of the failed check on a pin this library reads as broken, which no close drops either.
[DAMAGED_PIN] = [kind for kind in RED_KINDS if kind.startswith("damaged-")]
# The re-pin that takes changed inputs as the pinned ones, as each report of a difference names it, and the one that is left
# where no boundary declaration can be made. Neither writes a pin over a pair the pin library reads as broken:
# BROKEN_PIN_WAY_OUT does.
_IN_THE_RESOLVE_SKILL = "in `/ucg-resolve` (a segment takes one pin break)"
RE_PIN = f"re-pin at a story boundary, through the pin break or the boundary declaration {_IN_THE_RESOLVE_SKILL}"
PIN_BREAK_RE_PIN = f"re-pin at a story boundary, through the pin break {_IN_THE_RESOLVE_SKILL}"
# The same where it cannot be told whether the segment has had its pin break.
UNTOLD_RE_PIN = f"{RE_PIN}, which refuses the pin break where the segment has had one or a ruling for one waits"


def boundary_re_pin(segment: str | None) -> str:
    """RE_PIN where the segment `segment` has had its one pin break: `/ucg-resolve` refuses a second one."""
    return (
        "re-pin at a story boundary, through the boundary declaration in `/ucg-resolve`, the segment "
        f"{segment} having had its one pin break"
    )


# The launch plan-row record's name in its segment's folder.
LAUNCH_PLAN_ROWS = "plan-rows-launch"
# A pin-history entry's class, the class the opt-in set folds from, and the key its names stand under.
CLASS_KEY = "class"
OPT_IN_CLASS = "opt-in"
ENTRIES_KEY = "entries"

# The three opt-in states.
NEVER = "never"
BROKEN = "broken"
ENTRIES = "entries"

# The UCG skills the installer copies, each a folder of both installed copies.
UCG_SKILLS = ("ultracode-goal", "ucg-create-story", "ucg-dev-story", "ucg-formalize", "ucg-resolve", "ucg-status")
# UCG's own skill, whose two configuration layers are UCG's, and the UCG skills a run invokes beside it.
UCG_SKILL = "ultracode-goal"
UCG_RUN_SKILLS = ("ucg-create-story", "ucg-dev-story")
# The TEA skills a run profile can delegate to (every profile of preflight_check.py's table).
TEA_SKILLS = (
    "bmad-testarch-framework",
    "bmad-testarch-ci",
    "bmad-testarch-test-design",
    "bmad-testarch-atdd",
    "bmad-testarch-automate",
    "bmad-testarch-test-review",
    "bmad-testarch-nfr",
    "bmad-testarch-trace",
)
# The BMAD configuration files those skills read: the four central layers BMAD's resolver merges, and the
# files a skill reads when that resolver cannot run.
BMAD_CONFIGURATION = (
    "_bmad/config.toml",
    "_bmad/config.user.toml",
    "_bmad/custom/config.toml",
    "_bmad/custom/config.user.toml",
    "_bmad/config.yaml",
    "_bmad/config.user.yaml",
    "_bmad/bmm/config.yaml",
)
# Where the inputs lie below the project root.
_SKILLS_FOLDER = ".claude/skills"
_UCG_COPY = "_bmad/ucg"
_TEA_CONFIGURATION = "_bmad/tea/config.yaml"
_CUSTOMIZATION_FOLDER = "_bmad/custom"
_LAYERS = (".toml", ".user.toml")
PROJECT_SETTINGS = ".claude/settings.json"
LOCAL_SETTINGS = ".claude/settings.local.json"
# The plan-row record's name among the manifest's inputs.
PLAN_ROW_INPUT = "plan-row-record"
# What the name of each input from the personal skills folder starts with, the skill's name following.
PERSONAL_SKILLS_INPUT = "personal-skills"
# What the name of the input for the copy the guard runs from in another checkout starts with, the input that copy is there
# following.
GUARD_COPY_INPUT = "guard-copy"
# The folder CPython writes compiled files in: a name below an input the walk leaves out, with all it holds.
_COMPILED_FOLDER = "__pycache__"
# The name of a special file's type, by its mode.
_SPECIAL_FILES = {
    stat.S_IFIFO: "fifo",
    stat.S_IFSOCK: "socket",
    stat.S_IFCHR: "character-device",
    stat.S_IFBLK: "block-device",
}


class ManifestError(Exception):
    """A manifest input that cannot be read: no pin can be computed while it cannot."""


class OptInState(NamedTuple):
    """The opt-in state: `never`, `broken` or `entries`, and the entries folded (none but in `entries`)."""

    state: str
    entries: tuple[str, ...] = ()


class _Broken(Exception):
    """A witness pair that is not both present, readable and agreeing, or a pin copy 1 serving another common dir."""


# ---------------------------------------------------------------------------
# Pin-history entries and their carrier
# ---------------------------------------------------------------------------


def entry_hash(entry: dict) -> str:
    """The hash a carrier holds for `entry`: that of its line as the pin-history copies hold it."""
    return line_hash(record_io.encode_line(entry))


# The segment-record entry a launch appends last, once its pin and its pin-history entries are written: a segment
# whose record holds none is half-made.
LAUNCH_ENTRY = "launch"
# The segment-record entry a launch or a pin break appends before it writes the pin: the pin's digest, and the hashes
# of the pin-history entries it will append. A pin copy that names the segment and that digest is the one it wrote.
PIN_WRITE_ENTRY = "pin-write"
# The segment-record entries of a pin break: the first, whose name its `pin-write` entry gives as its `reason`, and the
# closing one, which it appends last, once its pin and its pin-history entry are written.
PIN_BREAK_ENTRY = "pin-break"
PIN_BREAK_CLOSING = "pin-break-consumed"


def segments_latest_first(common_dir, root: Path | None = None) -> list[str]:
    """The segment ids that name a folder in the state root's segments folder, the latest first; none where that
    folder cannot be listed. With `root`, here and in the readers below, the state root read is that one, the one a moved
    or a copied folder left behind (ucg_records.old_root)."""
    segments = path_below(root, "segment-record", common_dir, segment_id=_HAS_PIN_ANY_SEGMENT, name=SEGMENT_RECORD).parent.parent
    try:
        names = os.listdir(segments)
    except OSError:
        return []
    return sorted((name for name in names if SEGMENT_ID.fullmatch(name)), reverse=True)


def segment_entries(common_dir, segment: str, root: Path | None = None) -> list[dict] | None:
    """The entries of the record of the segment `segment` when it reads: a regular file that opens and reads, as a
    log by the rule every reader of a log keeps (record_io.log_entries), whatever schema its entries carry; None
    otherwise (absent, a folder, a link to nothing, a pipe, one this account cannot read, or one with a line that is
    not a whole entry before its last whole entry)."""
    path = path_below(root, "segment-record", common_dir, segment_id=segment, name=SEGMENT_RECORD)
    try:
        return record_io.log_entries(read_regular(path), lambda entry: None, lambda text: None)
    except (OSError, ValueError):
        return None


def current_segment(common_dir, root: Path | None = None) -> str | None:
    """The latest of the segment ids whose folder in the state root's segments folder holds a record that reads
    (segment_entries); None when no folder holds one. A folder with no record, or with one that does not read, is
    skipped, by the guard and the Stop hook alike."""
    for segment in segments_latest_first(common_dir, root):
        if segment_entries(common_dir, segment, root) is not None:
            return segment
    return None


def last_launch_segment(common_dir, root: Path | None = None) -> str | None:
    """The segment of the last completed launch: the latest segment whose record reads and holds a `launch` entry;
    None when no record holds one, as before a first launch completes. A half-made segment, cut or refused before
    its launch entry, is skipped. The records are those below the state root `root`, the current one where it is None."""
    for segment in segments_latest_first(common_dir, root):
        if any(entry.get("entry") == LAUNCH_ENTRY for entry in segment_entries(common_dir, segment, root) or ()):
            return segment
    return None


def carried_hashes(common_dir, root: Path | None = None) -> frozenset[str]:
    """The pin-history entry hashes the current segment's record carries; none where it cannot be read."""
    segment = current_segment(common_dir, root)
    if segment is None:
        return frozenset()
    return _carried_by(common_dir, segment, root)


def _carried_by(common_dir, segment: str, root: Path | None = None) -> frozenset[str]:
    """The pin-history entry hashes the record of the segment `segment` carries; none where it cannot be read."""
    record = path_below(root, "segment-record", common_dir, segment_id=segment, name=SEGMENT_RECORD)
    try:
        entries = record_io.read_lines(record, schema=SEGMENT_SCHEMA)
    except (OSError, record_io.RecordError):
        return frozenset()
    carried = set()
    for entry in entries:
        hashes = entry.get(CARRIED_KEY)
        if isinstance(hashes, list):
            carried.update(value for value in hashes if isinstance(value, str))
    return frozenset(carried)


def fold(history: list[dict]) -> tuple[str, ...]:
    """The names the entries of class `opt-in` record, folded in pin-history order: each once, where it first stands."""
    folded: list[str] = []
    for entry in history:
        if entry.get(CLASS_KEY) != OPT_IN_CLASS:
            continue
        names = entry.get(ENTRIES_KEY)
        if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
            raise ValueError("an opt-in entry records its entries as a list of names")
        for name in names:
            if name not in folded:
                folded.append(name)
    return tuple(folded)


# ---------------------------------------------------------------------------
# The opt-in state
# ---------------------------------------------------------------------------


def _read_bytes(path: Path) -> bytes:
    try:
        return file_bytes(path)
    except OSError:
        raise _Broken from None


def _pin_record(path: Path, data: bytes) -> dict:
    """The pin a copy holds, when it can be read: a record carrying the common dir it serves and an absolute state root,
    each a path a file can have."""
    try:
        record = json.loads(data)
        record_io.check(record, schema=PIN_SCHEMA)
    except record_io.NewerSchemaError as error:
        raise record_io.NewerSchemaError(f"{path}: {error}") from None
    except (ValueError, RecursionError):  # RecursionError: JSON nested too deep
        raise _Broken from None
    root, served = record.get("state_root"), record.get("common_dir")
    if not isinstance(root, str) or not os.path.isabs(root) or not isinstance(served, str) or not (can_be_a_path(root) and can_be_a_path(served)):
        raise _Broken
    return record


def _emptied(common_dir, first: bytes, second: bytes, root: Path | None = None) -> bool:
    """Whether one of the two pin-history copies, holding `first` and `second`, or each of them holds no entry though a
    segment launch completed (last_launch_segment). A launch writes its entries into both copies before the `launch` entry
    that completes it, so a write that was cut off leaves an empty copy only where none has completed yet, or while the
    launch that consumes a broken-state ruling starts the two afresh, over a pin that read as broken before it. A copy
    that does not read is the pair's to judge."""
    try:
        whole = all(map(log_lines, (first, second)))
    except RecordError:
        return False
    return not whole and last_launch_segment(common_dir, root) is not None


def _pinned_entries(common_dir) -> tuple[str, ...]:
    """The entries the pin folds, or _Broken. A pin a newer release wrote is refused before the pair is read."""
    copy_1 = record_path("pin-copy-1", common_dir)
    _pin_record(copy_1, _read_bytes(copy_1))
    if not pin_pair_sound(common_dir, carried_hashes(common_dir)):
        raise _Broken
    copies = (record_path("pin-history-copy", common_dir), record_path("pin-history", common_dir))
    first, second = _read_bytes(copies[0]), _read_bytes(copies[1])
    if _emptied(common_dir, first, second):
        raise _Broken
    longer = copies[0] if len(first) >= len(second) else copies[1]
    try:
        return fold(record_io.read_lines(longer, schema=HISTORY_SCHEMA))
    except record_io.NewerSchemaError:
        raise
    except (OSError, ValueError):
        raise _Broken from None


def refuse_newer_records(common_dir) -> None:
    """Raise record_io.NewerSchemaError, naming the file, where either pin copy or either pin-history copy of the
    repository whose git common dir is `common_dir` holds a record a newer UCG release wrote. A copy that is absent,
    cannot be read or holds no record is left to the reading of the pin pair."""
    for kind in ("pin-copy-1", "pin-copy-2"):
        path = record_path(kind, common_dir)
        try:
            record_io.check(json.loads(file_bytes(path)), schema=PIN_SCHEMA)
        except record_io.NewerSchemaError as error:
            raise record_io.NewerSchemaError(f"{path}: {error}") from None
        except (OSError, ValueError, RecursionError):  # RecursionError: JSON nested too deep
            continue
    for kind in ("pin-history-copy", "pin-history"):
        path = record_path(kind, common_dir)
        try:
            record_io.read_lines(path, schema=HISTORY_SCHEMA)
        except record_io.NewerSchemaError:
            raise
        except (OSError, RecordError):
            continue


def opt_in_state(common_dir) -> OptInState:
    """The opt-in state of the repository whose git common dir is `common_dir`, read from its witnesses alone."""
    if not has_pin(common_dir):
        return OptInState(NEVER)
    try:
        return OptInState(ENTRIES, _pinned_entries(common_dir))
    except _Broken:
        return OptInState(BROKEN)


# The four files of the pin, in the order a ruling shows them: each pair one after the other.
WITNESS_KINDS = ("pin-copy-1", "pin-copy-2", "pin-history-copy", "pin-history")
# What a witness says of its file, under `state`.
READ, ABSENT, UNREADABLE = "read", "absent", "unreadable"
# What a pin copy names, as a witness holds it.
_PIN_NAMES = ("common_dir", "segment", PIN_DIGEST_KEY)


def _witness_names(kind: str, path: Path, data: bytes) -> dict:
    """What the file at `path`, a witness of `kind` holding `data`, names: a pin copy's common dir, segment and pin digest;
    a pin-history copy's number of entries and the opt-in set they fold. Raises ValueError, its words saying why, where it
    does not read, and record_io.NewerSchemaError, naming the file, where a newer release wrote it."""
    if kind in ("pin-copy-1", "pin-copy-2"):
        try:
            record = _pin_record(path, data)
        except _Broken:
            raise ValueError("it holds no pin UCG reads: a JSON object with a schema, a common dir and an absolute state root, two paths a file can have") from None
        return {name: record.get(name) for name in _PIN_NAMES}
    try:
        history = record_io.log_entries(data, lambda entry: record_io.check(entry, schema=HISTORY_SCHEMA), lambda text: None)
    except record_io.NewerSchemaError as error:
        raise record_io.NewerSchemaError(f"{path}: {error}") from None
    return {"count": len(history), ENTRIES_KEY: list(fold(history))}


def _witness(kind: str, path: Path) -> tuple[dict, bytes | None]:
    """One of the four files of the pin, as witnesses gives it, but for its pair; and its bytes, None where they cannot be
    read."""
    said = {"witness": kind, "path": str(path)}
    unread = {"sha256": None, "names": None}
    try:
        data = file_bytes(path)
    except (FileNotFoundError, NotADirectoryError):
        if os.path.islink(path):
            return {**said, "state": UNREADABLE, "reason": "it is a link that leads nowhere", **unread}, None
        return {**said, "state": ABSENT, **unread}, None
    except OSError as error:
        return {**said, "state": UNREADABLE, "reason": error.strerror or type(error).__name__, **unread}, None
    try:
        names = _witness_names(kind, path, data)
    except record_io.NewerSchemaError:
        raise
    except ValueError as error:
        return {**said, "state": UNREADABLE, "reason": str(error), "sha256": line_hash(data), "names": None}, data
    return {**said, "state": READ, "sha256": line_hash(data), "names": names}, data


def witnesses(common_dir) -> list[dict]:
    """What each of the four files of the pin holds (WITNESS_KINDS), for the operator who rules on a pin that reads as
    broken: its `witness`, the name of its kind; its `path`; its `state`, READ, ABSENT or UNREADABLE, with the `reason` of
    the last; the `sha256` of its bytes and what it `names` (_witness_names), None for each where there is none; and
    `differs_from_pair`, whether it differs from the other copy of its pair: bytes for a pin copy, the agreement rule
    (histories_agree) for a history, but that a copy emptied after a completed launch agrees with none that holds an entry,
    one that is there beside one that is not differing, and None where that cannot be told, the bytes of one that is there
    not read.

    In a moved or a copied folder the two files a state root holds are the ones below the root pin copy 1 records
    (ucg_records.old_root), read there and left as they are. A file a newer release wrote raises
    record_io.NewerSchemaError, naming it."""
    root = old_root(common_dir)
    held = [
        _witness(kind, path_below(root, kind, common_dir) if kind in _HAS_PIN_STATE_ROOT_FILES else record_path(kind, common_dir))
        for kind in WITNESS_KINDS
    ]
    found = []

    def one_history(first: bytes, second: bytes) -> bool:
        return histories_agree(first, second, carried_hashes(common_dir, root)) and not _emptied(common_dir, first, second, root)

    for pair, agree in (
        (held[:2], lambda first, second: first == second),
        (held[2:], lambda first, second: first == second or one_history(first, second)),
    ):
        absent = [item["state"] == ABSENT for item, _data in pair]
        if any(absent):
            differs = not all(absent)
        elif any(data is None for _item, data in pair):
            differs = None
        else:
            differs = not agree(*(data for _item, data in pair))
        found += [{**item, "differs_from_pair": differs} for item, _data in pair]
    return found


def serves_elsewhere(served: str, common_dir) -> str:
    """The fault of a pin copy that serves the common dir `served` and not `common_dir`, in words."""
    return f"it serves the git common dir {served}, not this repository's, {common_dir}, as in a folder that was moved or copied"


def read_state(common_dir) -> tuple[OptInState, list[dict]]:
    """The opt-in state (opt_in_state), and, where it reads broken, the files of the pin at fault: the `witness` of each
    (WITNESS_KINDS), its `path` and the `fault`, in words. A file is at fault that is absent or cannot be read; pin copy 1
    is where it serves another common dir; a pin-history copy is where it holds no entry though a launch completed; and
    both of a pair are where each reads otherwise and the two differ. None is where the state is another. A file of the
    four a newer release wrote raises record_io.NewerSchemaError, naming it, also where the pair reads as broken whatever
    that file holds."""
    held = witnesses(common_dir)
    state = opt_in_state(common_dir)
    if state.state != BROKEN:
        return state, []
    faults = []
    launched = last_launch_segment(common_dir, old_root(common_dir))

    def empty(item: dict) -> bool:
        return launched is not None and item["names"] is not None and item["names"].get("count") == 0

    for item, other in zip(held, (held[1], held[0], held[3], held[2])):
        if item["state"] == ABSENT:
            fault = "it is absent"
        elif item["state"] == UNREADABLE:
            fault = f"it cannot be read: {item['reason']}"
        elif item["witness"] == WITNESS_KINDS[0] and not same_common_dir(item["names"]["common_dir"], common_dir):
            fault = serves_elsewhere(item["names"]["common_dir"], common_dir)
        elif empty(item):
            fault = f"it holds no entry, though the launch of the segment {launched} completed, which wrote one there"
        elif item["differs_from_pair"] and other["state"] == READ and not empty(other):
            fault = "it differs from the other copy"
        else:
            continue
        faults.append({"witness": item["witness"], "path": item["path"], "fault": fault})
    return state, faults


def pin_written(common_dir, segment: str) -> str | None:
    """The digest of the pin the record of the segment `segment` says its launch or pin break wrote last (its latest
    `pin-write` entry); None where it says none or does not read."""
    digests = [entry.get(PIN_DIGEST_KEY) for entry in segment_entries(common_dir, segment) or () if entry.get("entry") == PIN_WRITE_ENTRY]
    return digests[-1] if digests and isinstance(digests[-1], str) else None


def half_made_since_launch(common_dir) -> list[str]:
    """The segments a launch stopped or refused before its `launch` entry left since the last completed launch
    (last_launch_segment), the latest first: each segment folder newer than that one's whose record reads and holds no
    `launch` entry. Any of them may be the one whose pin writes the pin pair stands half-made by: a later one that
    stopped before it wrote a pin copy leaves the pair as an earlier one left it."""
    launched = last_launch_segment(common_dir)
    found = []
    for segment in segments_latest_first(common_dir):
        if segment == launched:
            break
        entries = segment_entries(common_dir, segment)
        if entries is not None and not any(entry.get("entry") == LAUNCH_ENTRY for entry in entries):
            found.append(segment)
    return found


def history_hashes(common_dir) -> frozenset[str]:
    """The hashes of the lines both pin-history copies hold, each read by the log rule; none where either cannot be
    read."""
    held = []
    for kind in ("pin-history-copy", "pin-history"):
        try:
            held.append({line_hash(line) for line in log_lines(file_bytes(record_path(kind, common_dir)))})
        except (OSError, RecordError):
            return frozenset()
    return frozenset(held[0] & held[1])


def _witness_bytes(common_dir) -> list[bytes | None] | None:
    """The bytes of each of the four files of the pin (WITNESS_KINDS), None for one that is absent; None in their place
    where one of them cannot be read."""
    held: list[bytes | None] = []
    for kind in WITNESS_KINDS:
        try:
            held.append(file_bytes(record_path(kind, common_dir)))
        except FileNotFoundError:
            held.append(None)
        except OSError:
            return None
    return held


def _pin_of(data: bytes | None, common_dir) -> dict | None:
    """The pin the bytes `data` of a pin copy hold, when a reader takes it (pin_held); None for a copy that is absent, or
    whose JSON is nested too deep to read."""
    try:
        return None if data is None else pin_held(data, common_dir)
    except RecursionError:
        return None


def half_written_by_pin_break(common_dir) -> str | None:
    """The segment whose pin break, stopped between its two pin copies, left the pin pair just as its write order leaves
    it there; None where none did. The segment is the last completed launch's (last_launch_segment), the one a pin break
    runs under, whether or not a launch after it stopped before it wrote a pin copy. Its record holds a `pin-write` entry
    of a pin break with no `pin-break-consumed` entry after it, pin copy 1 names the segment and the digest that entry
    holds, pin copy 2 holds other bytes that a reader takes as a pin, as it does before the pin break writes it, and the
    two pin-history copies both hold entries and agree by the hashes that record carries. So a pin copy removed, one
    damaged past reading, a pin-history copy removed or edited, and any damage after a launch or a pin break that
    completed leave none."""
    segment, held = last_launch_segment(common_dir), _witness_bytes(common_dir)
    if held is None:
        return None
    begun: list = []
    # With no completed launch, the path of its record names none, and there is no entry to read.
    for entry in segment_entries(common_dir, str(segment)) or ():
        if entry.get("entry") == PIN_BREAK_CLOSING:
            begun = []
        elif entry.get("entry") == PIN_WRITE_ENTRY and entry.get("reason") == PIN_BREAK_ENTRY:
            begun.append(entry.get(PIN_DIGEST_KEY))
    first, second = (_pin_of(data, common_dir) for data in held[:2])
    if first is None or second is None or held[0] == held[1]:
        return None
    if first.get("segment") != segment or first.get(PIN_DIGEST_KEY) not in begun:
        return None
    histories = [data and record_io.whole_part(data) for data in held[2:]]
    return segment if all(histories) and histories_agree(*histories, _carried_by(common_dir, segment)) else None


def half_written_by(common_dir, segment: str) -> bool:
    """Whether the pin pair reads broken only as the launch of the segment `segment`, which wrote no `launch` entry,
    leaves it when stopped while it writes the pin in its order (pin copy 1, pin copy 2, then the pin-history
    entries), over a sound pin or over none: the pin-history copies hold no entry yet (absent or empty, a first pin)
    or agree by the hashes that segment's record carries, and pin copy 1 is the pin the record says it wrote
    (pin_written), with pin copy 2 absent, that same pin or, over an earlier pin, another pin a reader takes, or, over
    none, the pin a launch stopped before it since the last completed one wrote (half_made_since_launch, pin_written);
    or, a first pin, neither pin copy written yet. Pin copy 2 may be absent only over none, and the pin-history copies
    may hold no entry only where no segment record holds a `launch` entry (last_launch_segment): over a completed pin a
    stopped launch leaves pin copy 2 holding that pin and the pin-history copies holding its entries. Each pin-history
    copy is read by the log rule first (record_io.whole_part, histories_agree), so the piece a pin-history append cut
    off part-way left at its end (a full disk, say) is left out, as the next append names it. A pin pair broken any
    other way, a copy removed, damaged or written by hand, is not."""
    digest = pin_written(common_dir, segment)
    entries = segment_entries(common_dir, segment)
    if digest is None or entries is None or any(entry.get("entry") == LAUNCH_ENTRY for entry in entries):
        return False
    held = _witness_bytes(common_dir)
    if held is None:
        return False
    first, second = held[0], held[1]
    histories = [None if data is None else record_io.whole_part(data) for data in held[2:]]
    fresh = not any(histories)
    if fresh and last_launch_segment(common_dir) is not None:
        return False
    if not fresh and (None in histories or not histories_agree(histories[0], histories[1], _carried_by(common_dir, segment))):
        return False

    def written(data: bytes | None) -> bool:
        pin = _pin_of(data, common_dir)
        return pin is not None and (pin.get("segment"), pin.get(PIN_DIGEST_KEY)) == (segment, digest)

    if fresh and first is None and second is None:
        return True
    if not written(first):
        return False
    if second is None:
        return fresh
    if second == first:
        return True
    if not fresh:
        return _pin_of(second, common_dir) is not None
    # Over no completed pin, pin copy 2 may hold the pin a launch stopped before this one, since the last completed
    # launch, wrote: two or more launches stopped in a row.
    earlier = _pin_of(second, common_dir)
    return earlier is not None and any(
        (earlier.get("segment"), earlier.get(PIN_DIGEST_KEY)) == (other, pin_written(common_dir, other))
        for other in half_made_since_launch(common_dir)
        if other < segment
    )


# ---------------------------------------------------------------------------
# The writer
# ---------------------------------------------------------------------------


def write_pin(common_dir, manifest: dict, *, segment_id: str, ucg_version: str) -> dict:
    """Write both pin copies, pin copy 1 first, the same bytes in each; the record written."""
    served = Path(os.path.realpath(common_dir))
    record = {
        "schema": PIN_SCHEMA,
        "common_dir": str(served),
        "state_root": str(state_root(served)),
        "segment": segment_id,
        "ucg_version": ucg_version,
        "pin_digest": manifest["digest"],
        "manifest": {name: value["sha256"] for name, value in manifest["inputs"].items()},
        "written_at": record_io.utc_time(),
    }
    for kind in ("pin-copy-1", "pin-copy-2"):
        path = record_path(kind, served)
        path.parent.mkdir(parents=True, exist_ok=True)
        record_io.replace(path, record)
    return record


def _held(path: Path) -> bytes | None:
    """The bytes of a pin-history copy, None where it is absent."""
    try:
        return file_bytes(path)
    except FileNotFoundError:
        return None


def _make_empty(path: Path) -> None:
    """Make the pin-history copy at `path` exist, holding no byte; one already there is left as it is."""
    try:
        handle = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
    except FileExistsError:
        return
    os.close(handle)


def _history_copies(common_dir) -> tuple[Path, Path]:
    """The two pin-history copies, the common dir's first, in the order an append writes them."""
    return record_path("pin-history-copy", common_dir), record_path("pin-history", common_dir)


def _level(copies: tuple[Path, Path], common_dir, held: list[bytes | None]) -> None:
    """Where the pin-history copies `copies`, holding `held`, agree only by one final line the shorter lacks, a line
    the current segment's record carries, as the reader accepts it, append that line to the shorter, whose append names
    a piece an earlier append cut off at its end first. Any other pair is left as it is, for the reader to judge."""
    first, second = held
    if first is None or second is None or not histories_agree(first, second, carried_hashes(common_dir)):
        return
    lines = [log_lines(first), log_lines(second)]
    if len(lines[0]) == len(lines[1]):
        return
    shorter = 0 if len(lines[0]) < len(lines[1]) else 1
    extra = lines[1 - shorter][-1]
    try:
        entry = json.loads(extra)
        if record_io.encode_line(entry) != extra:
            return
    except ValueError:
        return
    record_io.append(copies[shorter], entry)


def _ready_for_append(copies: tuple[Path, Path], common_dir) -> None:
    """Before an append: where neither pin-history copy holds a byte, make the state-root copy, the one the second
    write appends to, exist empty; else bring a pair one carried line apart level (_level)."""
    try:
        held = [_held(path) for path in copies]
    except OSError:
        return
    if not any(held):
        if held[1] is None:
            _make_empty(copies[1])
        return
    _level(copies, common_dir, held)


def level_histories(common_dir) -> None:
    """Bring a pin-history pair an earlier append left one line apart level, where the current segment's record
    carries that line: a launch that opens a new segment runs this before it writes there, while the segment whose
    record carries the line is still the current one. It makes no copy and changes no other pair."""
    copies = _history_copies(common_dir)
    try:
        held = [_held(path) for path in copies]
    except OSError:
        return
    _level(copies, common_dir, held)


def append_history(common_dir, entry: dict) -> str:
    """Append `entry` to both pin-history copies, the common dir's first, then the state root's; its hash.

    Each copy lies in the folder of its pin copy, which `write_pin` makes: no entry is appended before the pin.
    Before the first entry of a pair the state-root copy is made to exist empty, and a pair an earlier append left
    one line apart, by a line the current segment's record carries, is brought level first, so a stop after any
    entry's write leaves copies that agree. After a launch completed, a pair started afresh over a broken pin reads as
    broken still until its first entry stands in both (_emptied)."""
    copies = _history_copies(common_dir)
    _ready_for_append(copies, common_dir)
    for path in copies:
        record_io.append(path, entry)
    return entry_hash(entry)


# ---------------------------------------------------------------------------
# The manifest
# ---------------------------------------------------------------------------


def _inputs() -> list[str]:
    """Every manifest input below the project root, by its path there."""
    inputs = [f"{_SKILLS_FOLDER}/{skill}" for skill in UCG_SKILLS]
    inputs.append(_UCG_COPY)
    inputs += [f"{_SKILLS_FOLDER}/{skill}" for skill in TEA_SKILLS]
    inputs.append(_TEA_CONFIGURATION)
    for skill in (UCG_SKILL, *UCG_RUN_SKILLS, *TEA_SKILLS):
        inputs += [f"{_CUSTOMIZATION_FOLDER}/{skill}{layer}" for layer in _LAYERS]
    inputs += BMAD_CONFIGURATION
    inputs += [PROJECT_SETTINGS, LOCAL_SETTINGS]
    return inputs


def _without_allow_list(settings: dict) -> dict:
    """The local settings without the `permissions.allow` list; a `permissions` object left empty read as none."""
    permissions = settings.get("permissions")
    if not isinstance(permissions, dict):
        return settings
    kept = {key: value for key, value in settings.items() if key != "permissions"}
    rest = {key: value for key, value in permissions.items() if key != "allow"}
    if rest:
        kept["permissions"] = rest
    return kept


def _file_hash(path: Path) -> tuple[str, str]:
    return "file", record_io.file_hash(path)


def _settings_json(settings: dict) -> bytes:
    """The local settings as JSON with sorted keys and each character past ASCII escaped: no Unicode normalization,
    since two normal forms of a path in a hook command or a rule name two files."""
    return json.dumps(settings, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def _settings_kind_and_hash(data: bytes) -> tuple[str, str]:
    """The kind and the hash of a local settings file's bytes: its JSON object without the allow list, or the raw
    bytes where they hold no JSON object."""
    try:
        settings = json.loads(data)
        if isinstance(settings, dict):
            return "settings", line_hash(_settings_json(_without_allow_list(settings)))
    except (ValueError, RecursionError):  # RecursionError: JSON nested too deep
        pass
    return "file", line_hash(data)


def _local_settings_hash(path: Path) -> tuple[str, str]:
    return _settings_kind_and_hash(path.read_bytes())


def local_settings_hash(content: bytes) -> str:
    """The hash the manifest gives the local settings file input when the file, a plain file, holds `content`."""
    return record_io.canonical_hash([[".", *_settings_kind_and_hash(content)]])


def _shown(name: str) -> str:
    """A name as a manifest line holds it, byte for byte: a backslash doubled and each byte past ASCII written as an
    escape, so no two names read alike (canonical JSON would read two Unicode forms of one name alike)."""
    return os.fsencode(name).replace(b"\\", b"\\\\").decode("ascii", "backslashreplace")


def _refusal(path: Path, error: OSError) -> ManifestError:
    return ManifestError(
        f"{path} cannot be read ({error.strerror or error}): the pin hashes it, so no pin can be computed "
        "while it cannot be read; make it readable again"
    )


def _walk(path: Path, relative: str, lines: list, walking: frozenset[str], hash_file) -> None:
    """Add the lines of `path`, named `relative` below its input, and of everything below it."""
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        lines.append([relative, "absent", ""])
        return
    except OSError as error:
        raise _refusal(path, error) from None
    if stat.S_ISLNK(info.st_mode):
        try:
            lines.append([relative, "link", _shown(os.readlink(path))])
            info = os.stat(path)
        except FileNotFoundError:
            return
        except OSError as error:
            raise _refusal(path, error) from None
    if stat.S_ISDIR(info.st_mode):
        real = os.path.realpath(path)
        if real in walking:
            lines.append([relative, "loop", ""])
            return
        lines.append([relative, "dir", ""])
        try:
            names = sorted(os.listdir(path))
        except OSError as error:
            raise _refusal(path, error) from None
        for name in names:
            if name == _COMPILED_FOLDER:
                continue
            child = _shown(name) if relative == "." else f"{relative}/{_shown(name)}"
            _walk(path / name, child, lines, walking | {real}, hash_file)
    elif stat.S_ISREG(info.st_mode):
        try:
            lines.append([relative, *hash_file(path)])
        except OSError as error:
            raise _refusal(path, error) from None
    else:
        lines.append([relative, "other", _SPECIAL_FILES.get(stat.S_IFMT(info.st_mode), "unknown")])


def _input(path: Path, hash_file) -> dict:
    lines: list = []
    _walk(path, ".", lines, frozenset(), hash_file)
    return {"sha256": record_io.canonical_hash(lines), "entries": lines}


def personal_skills_folder() -> Path | None:
    """The personal skills folder Claude Code loads a skill from, ahead of the project's copy of the same name:
    `$CLAUDE_CONFIG_DIR/skills` when that variable relocates Claude Code's home-directory files, taken as given (no
    `~` expansion, as Claude Code takes it), else `~/.claude/skills`; None where no home folder can be resolved."""
    config_dir = os.environ.get("CLAUDE_CONFIG_DIR")
    if config_dir:
        return Path(config_dir) / "skills"
    try:
        return Path.home() / ".claude" / "skills"
    except RuntimeError:
        return None


def _searchable(folder: Path) -> bool:
    """Whether `folder` is a folder this account can search, the only kind Claude Code on this account loads a skill
    from: a file, a dangling link, nothing at all, a folder with no search permission and one below a folder it
    cannot search are not, and preflight's skill check finds no skill in any of them either."""
    try:
        return stat.S_ISDIR(os.stat(folder).st_mode) and os.access(folder, os.X_OK)
    except (OSError, ValueError):
        return False


def _personal_inputs() -> dict:
    """The same-named folder in the personal skills folder of each UCG and TEA skill the manifest pins, by its input
    name; each recorded as absent where there is no personal skills folder this account can search."""
    folder = personal_skills_folder()
    if folder is not None and not _searchable(folder):
        folder = None
    inputs = {}
    for skill in (*UCG_SKILLS, *TEA_SKILLS):
        name = f"{PERSONAL_SKILLS_INPUT}/{skill}"
        if folder is None:
            lines = [[".", "absent", ""]]
            inputs[name] = {"sha256": record_io.canonical_hash(lines), "entries": lines}
        else:
            inputs[name] = _input(folder / skill, _file_hash)
    return inputs


def _local_settings_path(root: Path) -> Path:
    """The local settings file of the project at `root` that the pin reads: in a linked worktree the main checkout's where it
    holds UCG's hooks, or does not read."""
    from lib import settings_layers  # noqa: PLC0415  (settings_layers imports this module)

    return settings_layers.local_files(root).read


def _guard_root(root: Path, segment_id: str | None, state: Path | None) -> str | None:
    """The skill copy UCG's guard runs from for a session in the checkout of `root`: the one the first of UCG's hook commands
    in the file the pin reads names by an absolute path (launch_steps.hook_roots), else the one the record of the segment
    `segment_id`, below the state root `state` where one is given, says the hooks were last armed from; None where neither
    names one."""
    from lib import launch_steps  # noqa: PLC0415  (launch_steps imports this module)

    try:
        named = launch_steps.hook_roots(json.loads(file_bytes(_local_settings_path(root))))
    except (OSError, ValueError, AttributeError, TypeError, RecursionError):
        named = []
    if not named and segment_id is not None:
        entries = segment_entries(find_common_dir(root), segment_id, state) or []
        named = [entry[launch_steps.SKILL_ROOT_KEY] for entry in reversed(entries) if isinstance(entry.get(launch_steps.SKILL_ROOT_KEY), str)]
    return named[0] if named else None


def _guard_copy(root: Path, copy: str | None) -> tuple[str, Path] | None:
    """Where the skill copy at `copy`, the one the guard runs from, lies in a checkout of this repository other than that of
    `root`: the input that copy is there, a UCG skill folder or the module's, and its folder; None everywhere else. A copy
    in this checkout is an input of its own, and so is a personal one; one that is no input in the checkout it lies in, and
    one in no checkout of this repository, as a plugin's, are in no pin, whichever checkout wrote it."""
    if copy is None or not os.path.isabs(copy) or "\0" in copy:
        return None
    # As its path is spelled: a skill folder linked into a checkout lies in that checkout.
    for folder in (Path(copy), *Path(copy).parents):
        for name in (f"{_SKILLS_FOLDER}/{UCG_SKILL}", _UCG_COPY):
            parts = Path(name).parts
            if folder.parts[-len(parts) :] != parts:
                continue
            project = folder.parents[len(parts) - 1]
            try:
                if os.path.realpath(project) == os.path.realpath(root) or not same_common_dir(find_common_dir(project), find_common_dir(root)):
                    return None
            except (GitLayoutError, OSError, ValueError):
                return None
            return name, folder
    return None


def _guard_copy_input(root: Path, inputs: dict, copy: str | None) -> dict:
    """The input for the skill copy at `copy` where that one lies in another checkout of this repository (_guard_copy) and
    does not hold what this checkout's own does, by its name; none else. The scripts every kernel call and both hooks run
    are that copy's, and Claude Code loads the `SKILL.md` of this checkout's, so the pin holds both. Where the two hold the
    same, the input of this checkout's own says so for both, and a pin reads alike in every checkout."""
    found = _guard_copy(root, copy)
    if found is None:
        return {}
    name, folder = found
    value = _input(folder, _file_hash)
    return {} if value["sha256"] == inputs[name]["sha256"] else {f"{GUARD_COPY_INPUT}/{name}": value}


def _project_inputs(root: Path, skill_root: str | None = None) -> dict:
    """Each manifest input but the launch plan-row record, which the launch writes itself, by its name. The local settings
    file is the one that settings_layers.local_files gives as the file the pin reads; `skill_root` is the skill copy the
    guard runs from (_guard_root)."""
    inputs = {}
    for name in _inputs():
        local = name == LOCAL_SETTINGS
        inputs[name] = _input(_local_settings_path(root) if local else root / name, _local_settings_hash if local else _file_hash)
    inputs.update(_personal_inputs())
    inputs.update(_guard_copy_input(root, inputs, skill_root))
    return inputs


def read_inputs(project_root, skill_root: str, segment_id: str | None = None) -> None:
    """Read every manifest input of the project at `project_root` but the launch plan-row record, and, with
    `segment_id`, the launch plan-row record of that segment too, raising ManifestError where one cannot be read: a
    launch runs this before it writes anything, so an input it cannot read refuses it with nothing written. A launch
    that opens a new segment writes that segment's record itself; a pin break reads the current one's. `skill_root` is
    the skill copy the launch arms the hooks from, which the guard runs from once it has."""
    root = Path(project_root)
    _project_inputs(root, skill_root)
    if segment_id is not None:
        _input(record_path("segment-record", find_common_dir(root), segment_id=segment_id, name=LAUNCH_PLAN_ROWS), _file_hash)


def manifest(project_root, segment_id: str, state: Path | None = None) -> dict:
    """The manifest of the project at `project_root` for the segment `segment_id`: each input's lines and hash, by
    its name, and the digest over every input's hash. With `state`, the segment's launch plan-row record is the one below
    that state root (ucg_records.old_root)."""
    root = Path(project_root)
    inputs = _project_inputs(root, _guard_root(root, segment_id, state))
    plan_rows = path_below(state, "segment-record", find_common_dir(root), segment_id=segment_id, name=LAUNCH_PLAN_ROWS)
    inputs[PLAN_ROW_INPUT] = _input(plan_rows, _file_hash)
    return {
        "digest": record_io.canonical_hash({name: value["sha256"] for name, value in inputs.items()}),
        "inputs": inputs,
    }


def input_path(project_root, name: str, segment_id: str) -> Path:
    """Where the manifest input `name` of the project at `project_root` lies, as a path a person can open: the launch
    plan-row record of the segment `segment_id`; the folder of a skill in the personal skills folder, never the name the
    manifest gives it; the local settings file that was hashed, which in a linked worktree can be the main checkout's; the
    folder of the skill copy the guard runs from in another checkout; else the path below the project root that its name
    is."""
    if name == PLAN_ROW_INPUT:
        return record_path("segment-record", find_common_dir(project_root), segment_id=segment_id, name=LAUNCH_PLAN_ROWS)
    home, _slash, skill = name.partition("/")
    if home == PERSONAL_SKILLS_INPUT:
        folder = personal_skills_folder()
        # Where no home folder can be resolved there is none to open: the place as a shell writes it.
        return Path("~/.claude/skills" if folder is None else os.path.abspath(folder), skill)
    if name == LOCAL_SETTINGS:
        return _local_settings_path(Path(project_root))
    if home == GUARD_COPY_INPUT:
        found = _guard_copy(Path(project_root), _guard_root(Path(project_root), segment_id, None))
        # A pin may hold the copy of another checkout where the guard now runs from this one's.
        return Path(project_root, skill) if found is None else found[1]
    return Path(project_root, name)


def digest_with(manifest: dict, name: str, sha256: str) -> str:
    """The digest of the manifest `manifest` with `sha256` taken as the hash of its input `name`."""
    return record_io.canonical_hash({key: sha256 if key == name else value["sha256"] for key, value in manifest["inputs"].items()})


def read_pin(common_dir) -> dict | None:
    """The pin pin copy 1 of the repository whose git common dir is `common_dir` holds, when it can be read and holds
    a manifest; None otherwise. A pin a newer release wrote raises record_io.NewerSchemaError."""
    path = record_path("pin-copy-1", common_dir)
    try:
        record = _pin_record(path, _read_bytes(path))
    except _Broken:
        return None
    return record if isinstance(record.get("manifest"), dict) else None


def differences(pinned: dict, current: dict) -> list[dict]:
    """Each input of the manifest `current` whose hash differs from the one the pin's manifest `pinned` (the hash of
    each input by its name) holds for it, in the manifest's order: its name, the hash pinned (None where the pin
    holds none) and its hash now. After them, each input the pin holds that the manifest no longer lists, as one another
    release pinned may: its hash now is None.

    The input for the copy the guard runs from in another checkout stands in one of the two alone where that copy held
    what the checkout's own does as the other was made (_guard_copy_input): the hash of that one is then its hash there."""
    inputs = {name: value["sha256"] for name, value in current["inputs"].items()}

    def held(hashes: dict, name: str) -> str | None:
        home, _slash, own = name.partition("/")
        return hashes.get(name, hashes.get(own) if home == GUARD_COPY_INPUT else None)

    names = [*inputs, *(name for name in pinned if name not in inputs)]
    return [
        {"input": name, "pinned": held(pinned, name), "current": held(inputs, name)}
        for name in names
        if held(pinned, name) != held(inputs, name)
    ]
