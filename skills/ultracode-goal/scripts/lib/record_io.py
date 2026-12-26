#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""Writing, reading and hashing UCG's records: the one place each is done.

A shared kernel module, not a command: scripts import it as
``from lib import record_io``. Hooks import nothing of UCG's and never load it,
but both hold its fenced block ``log_entries`` line for line, so a hook reads
a log by the very rule ``read_lines`` keeps (a parity test in
``tests/test_record_reader.py`` keeps the copies equal).

Every record is UTF-8 JSON without a byte order mark, with LF line ends, and
every object carries ``schema``, an integer from 1.

- A single-object record is replaced atomically by ``replace``: its bytes go to
  a temporary file in the record's own folder, which is flushed and synced and
  then moved over the record with ``os.replace``. An interruption at any point
  leaves the old record as it was; a temporary file a killed process leaves
  behind starts with a dot and ends in ``.tmp``, so no reader takes it for a
  record.
- A log is JSONL, one object per line, and only ever grows: ``append`` adds one
  line while it holds an exclusive ``fcntl.flock`` on a sibling lock file
  (``<log>.lock``), through ``held_lock``. A correction is a new line, never
  a rewrite. The top-level key ``cut_line`` is the append's own:
  ``encode_line``, and so ``append``, refuse a caller's record that holds it.
- A whole entry is a line, ended by a line break, that parses as a JSON object
  carrying ``schema``. An append cut off part-way (a full disk, a process
  killed between the writes of its line) leaves its line cut off at the log's
  end. So ``append``, under the lock, reads the log's end first: when anything
  follows the last whole entry, its closing write is, where no line break ends
  the log, a ``#`` and a line break, then a cut-line entry naming those bytes
  and the ``#`` and line break after them, from the end of that entry or the
  log's start, by offset, length and sha256; only then does it write its own
  line. No JSON object ends in ``#``, so however the closing write is cut, the
  piece before it never reads as a whole entry. No line is glued to a cut-off
  one, and a closing write cut off in turn is named, with the piece before it,
  by the next append.
- ``log_lines`` gives the lines that hold the entries ``log_entries`` hands
  on, as bytes, so two copies of one log compare by them; ``whole_part`` gives
  a log's bytes up to the end of its last whole entry.
- ``read_lines`` leaves out everything after the log's last whole entry, skips
  a run of lines a cut-line entry right after it names exactly, a whole entry
  among them included, each with a note on stderr naming the log and the
  offset, and hands on no cut-line entry. Any other line that is not a whole
  entry, and a cut-line entry naming other bytes than the run right before it,
  refuse the log. With ``operator``, it reads the log an operator writes by
  hand as well, the step log: a line that holds only white space is no entry, a
  last line with no line feed reads as a whole line, a line after the last
  whole entry and an entry ``encode_line`` cannot write refuse the log, and a
  refusal names a line by its place in the file.
- ``append``, with ``operator``, writes that log by the same reading: it ends a
  last line the operator left with no line feed by one, so the line stays an
  entry of its own, names a piece an append cut off, and refuses the log, with
  nothing written to it, where a line of the operator's does not read.
  ``end_operator_log`` makes that closing write alone, for a caller that writes
  other records before its entry. ``cut_piece`` gives the piece it would name,
  and ``read_lines`` with ``past_piece`` reads the entries before one, for a
  caller that writes nothing.
- A hash is lowercase sha256 hex: ``file_hash`` over a file's raw bytes,
  ``canonical_hash`` over canonical JSON (sorted keys, ``,`` and ``:``
  separators, no ASCII escaping, every string in Unicode normal form C).
- ``read`` and ``read_lines`` refuse a record whose ``schema`` is higher than
  the one the caller knows, saying a newer UCG release wrote it and naming the
  way out, and leave a key they do not know in place, unread.
- A time a record carries is UTC ISO 8601 to the second, ending in ``Z``
  (``utc_time``); an interval carries the seconds the monotonic clock measured
  between its two readings, beside their two times (``reading``, ``interval``).
- ``held_lock(path)`` holds an exclusive ``fcntl.flock`` on the file at
  ``path``, created with mode ``0o600`` where it is absent, for the body of a
  ``with``, which gets the descriptor: a second holder waits until the first
  one's body ends or its process dies, and the file stays behind. With
  ``create`` false it makes no file and raises where none is there.

No folder is created here: a writer's caller makes the record's folder.

Stdlib only, and, inside the two functions that read a whole record,
``lib/ucg_records.py`` for the reading of a regular file; POSIX only (``fcntl``).
"""

from __future__ import annotations

import bisect
import contextlib
import fcntl
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import time
import unicodedata
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path

UTC_FORMAT = "%Y-%m-%dT%H:%M:%SZ"

# One write call hands the file at most this many bytes. No file system
# promises that a single write lands whole, so the lock, held across every
# piece of a line, is what keeps the line whole, whatever its length.
_WRITE_PIECE = io.DEFAULT_BUFFER_SIZE
# An append reads the log's end back from its last byte in blocks of this size.
_TAIL_BLOCK = 1 << 16
# What a closing write puts after cut-off bytes that no line break ends: no JSON
# object ends in `#`, so the line it closes can never become a whole entry.
_CUT_END = b"#\n"


# --- log_entries copy begin: hooks/guard_pretooluse.py and hooks/budget_stop.py hold this block line for line ---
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


def whole_part(data: bytes) -> bytes:
    """The bytes of a log holding `data` up to the end of its last whole entry, as log_entries reads it: what follows
    (an append under way or cut off part-way, which the next append names) left out."""
    starts, entries = _lines(data)
    last = max((index for index, entry in enumerate(entries) if entry is not None), default=-1)
    return data[: starts[last + 1]] if last + 1 < len(starts) else data


class NewerSchemaError(RecordError):
    """A record whose ``schema`` is higher than the reader knows."""


# ---------------------------------------------------------------------------
# Encoding
# ---------------------------------------------------------------------------


def encode_record(record: dict) -> bytes:
    """The bytes of a single-object record file."""
    _schema_of(record)
    text = json.dumps(record, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
    return (text + "\n").encode("utf-8")


def _encode_line(record: dict) -> bytes:
    _schema_of(record)
    text = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return (text + "\n").encode("utf-8")


def encode_line(record: dict) -> bytes:
    """The bytes of one log line: one object, no line break inside, then LF. A caller's record
    holds no top-level ``cut_line`` key: only an append's own cut-line entry carries it."""
    if isinstance(record, dict) and CUT_LINE_KEY in record:
        raise RecordError(f"a record holds no top-level {CUT_LINE_KEY} key: only an append's own cut-line entry carries it")
    return _encode_line(record)


# ---------------------------------------------------------------------------
# Times
# ---------------------------------------------------------------------------


def utc_time(moment: datetime | None = None) -> str:
    """A time as a record carries it: UTC, ISO 8601 to the second, ending in Z; now when `moment` is None."""
    if moment is None:
        moment = datetime.now(timezone.utc)
    elif moment.utcoffset() is None:
        raise ValueError("a time with no zone cannot be written as UTC")
    return moment.astimezone(timezone.utc).strftime(UTC_FORMAT)


def reading() -> dict:
    """Both clocks read at once: the UTC time a record carries, and the monotonic clock in seconds."""
    return {"at": utc_time(), "monotonic": time.monotonic()}


def interval(start: dict, end: dict) -> dict:
    """The interval between two readings: the time of each, and the seconds the monotonic clock measured."""
    return {
        "started_at": start["at"],
        "ended_at": end["at"],
        "monotonic_seconds": end["monotonic"] - start["monotonic"],
    }


# ---------------------------------------------------------------------------
# Whole entries and cut-line entries
# ---------------------------------------------------------------------------


def _cut_line_entry(run: bytes, offset: int) -> dict:
    """The cut-line entry naming `run`, the log's bytes from `offset` up to the entry."""
    return {SCHEMA_KEY: 1, CUT_LINE_KEY: {"offset": offset, "length": len(run), "sha256": hashlib.sha256(run).hexdigest()}}


def _note(text: str) -> None:
    print(f"note: {text}", file=sys.stderr)


# ---------------------------------------------------------------------------
# Writing
# ---------------------------------------------------------------------------


def _sync_folder(folder: Path) -> None:
    """Make a rename in `folder` durable, where the system allows it."""
    with contextlib.suppress(OSError):
        handle = os.open(folder, os.O_RDONLY)
        try:
            os.fsync(handle)
        finally:
            os.close(handle)


def replace(path: str | os.PathLike, record: dict) -> None:
    """Replace the single-object record at `path` atomically with `record`."""
    target = Path(path)
    data = encode_record(record)
    handle, temporary = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=".tmp")
    try:
        with os.fdopen(handle, "wb") as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        os.replace(temporary, target)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(temporary)
        raise
    _sync_folder(target.parent)


def _whole_end(handle: int, size: int) -> int:
    """Where the log's last whole entry ends, read back from the log's end: 0 when it holds none."""
    base, held, end = size, b"", size
    while end > 0:
        # The line examined ends at `end`; it starts after the line break before its last byte.
        cut = held.rfind(b"\n", 0, max(end - 1 - base, 0))
        if cut < 0 and base > 0:
            step = min(base, _TAIL_BLOCK)
            base -= step
            held = os.pread(handle, step, base) + held
            continue
        start = base + cut + 1
        if _whole_entry(held[start - base : end - base]) is not None:
            return end
        end = start
    return 0


def _closing_write(handle: int) -> bytes:
    """What an append writes before its own line: nothing when no byte follows the log's last whole
    entry; else `#` and a line break where none ends the log, then a cut-line entry naming those bytes."""
    size = os.fstat(handle).st_size
    start = _whole_end(handle, size)
    if start == size:
        return b""
    run = os.pread(handle, size - start, start)
    end = b"" if run.endswith(b"\n") else _CUT_END
    return end + _encode_line(_cut_line_entry(run + end, start))


def _write_all(handle: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        written = os.write(handle, view[:_WRITE_PIECE])
        view = view[written:]


@contextlib.contextmanager
def held_lock(path: str | os.PathLike, *, create: bool = True) -> Iterator[int]:
    """Hold an exclusive `fcntl.flock` on the file at `path`, created with mode 0o600 where it is absent and `create` is
    true, for the body of a `with`, which gets the descriptor it locked. Another holder of it waits; the lock goes when
    the body ends, or with the process that holds it, and the file stays behind."""
    lock = os.open(path, os.O_RDWR | (os.O_CREAT if create else 0) | os.O_CLOEXEC, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield lock
    finally:
        os.close(lock)


def _operator_closing_write(data: bytes, check) -> tuple[bytes, bytes]:
    """What an append to a log holding `data`, which the operator writes by hand as well, puts before its own line, by the
    operator's reading (_operator_entries), and the piece that names, empty where it names none. Nothing where the log ends in a line break after its last whole entry, or after a blank
    line. A line break alone where the last line is whole, or blank, and has none. Where an append cut off there left a
    piece, what _closing_write puts after one, its offset counted in the bytes that reading reads. An append's piece is
    the log's last line with no line break, or a line `#` ends, which a closing write cut off in turn left: any other
    line after the last whole entry is the operator's, and is never named. Raises RecordError where the log, ended so,
    still does not read: `check` is called on each entry."""
    tail = data[data.rfind(b"\n") + 1 :]
    kept, _numbers = _operator_lines(data)
    starts, entries = _lines(kept)
    last = max((index for index, entry in enumerate(entries) if entry is not None), default=-1)
    closing, piece = b"\n" if tail else b"", b""
    if last + 1 < len(starts):
        start = starts[last + 1]
        run = kept[start:]
        if tail and not _blank(tail):
            closing, run = _CUT_END, run[:-1] + _CUT_END
        if all(line.endswith(b"#") for line in run.split(b"\n")[:-1]):
            closing += _encode_line(_cut_line_entry(run, start))
            piece = data[len(whole_part(data)) :]
    _operator_entries(data + closing, check, lambda text: None)
    return closing, piece


@contextlib.contextmanager
def _open_log(log: Path) -> Iterator[int]:
    """Hold the lock of the log at `log` for the body of a `with`, which gets the log opened to append to it."""
    with held_lock(log.with_name(log.name + ".lock")):
        out = os.open(log, os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_CLOEXEC, 0o600)
        try:
            yield out
        finally:
            os.close(out)


@contextlib.contextmanager
def _naming(log: Path) -> Iterator[None]:
    """Name the file `log` in a RecordError of the body of a `with`, as read_lines does."""
    try:
        yield
    except NewerSchemaError:
        raise
    except RecordError as error:
        raise RecordError(f"{log}: {error}") from None


def append(path: str | os.PathLike, record: dict, *, operator: bool = False) -> None:
    """Append `record` as one line to the log at `path`, under its lock, after naming any cut-off bytes at its end. With
    `operator`, the log is one the operator writes by hand as well, the step log: its end is closed by the operator's
    reading (_operator_closing_write), and a log that does not read by it is refused, with nothing written to it."""
    log = Path(path)
    data = encode_line(record)
    with _open_log(log) as out:
        with _naming(log):
            closing = _operator_closing_write(log.read_bytes(), lambda entry: None)[0] if operator else _closing_write(out)
        _write_all(out, closing)
        _write_all(out, data)


def end_operator_log(path: str | os.PathLike, *, schema: int) -> None:
    """Close the end of the log at `path`, one the operator writes by hand as well, as `append` with `operator` does
    before its own line, and write no line: for a caller that writes other records first, which this refuses before any
    of them is written. An absent log stays absent, and one that is there gets its lock file where it has none, a
    refused one too: another process may wait on that file by then, so it stays. Raises RecordError where the log does not
    read, and NewerSchemaError where an entry's schema is higher than `schema`."""
    log = Path(path)
    if not log.exists():
        return
    with _open_log(log) as out, _naming(log):
        _write_all(out, _operator_closing_write(log.read_bytes(), lambda entry: _checked(log, entry, schema))[0])


def cut_piece(path: str | os.PathLike, *, schema: int) -> bytes:
    """The piece an append cut off at the end of the log at `path`, one the operator writes by hand as well: the bytes after
    its last whole entry, where the next append names them (_operator_closing_write). Empty where nothing follows that
    entry, or a last line the operator left with no line feed, or white space, and where the log is absent. It writes
    nothing, and makes no lock file. Raises as end_operator_log does."""
    log = Path(path)
    if not log.exists():
        return b""
    with _naming(log):
        return _operator_closing_write(log.read_bytes(), lambda entry: _checked(log, entry, schema))[1]


# ---------------------------------------------------------------------------
# Reading
# ---------------------------------------------------------------------------


def check(record: object, *, schema: int) -> dict:
    """`record` when its schema is one the reader knows (`schema` or lower)."""
    found = _schema_of(record)
    if found > schema:
        raise NewerSchemaError(
            f"a newer UCG release wrote this record (schema {found}; this release reads schema {schema} and lower): "
            "install that release or a later one"
        )
    return record


def _parse(data: bytes) -> object:
    try:
        return json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError) as error:
        raise RecordError(f"not JSON: {error}") from None


def _checked(path: str | os.PathLike, record: object, schema: int) -> dict:
    """`check`, its refusal of a higher schema naming the record's file."""
    try:
        return check(record, schema=schema)
    except NewerSchemaError as error:
        raise NewerSchemaError(f"{path}: {error}") from None


def read(path: str | os.PathLike, *, schema: int) -> dict:
    """The single-object record at `path`, a regular file (ucg_records.read_regular)."""
    from lib.ucg_records import read_regular  # noqa: PLC0415

    return _checked(path, _parse(read_regular(path)), schema)


def _blank(line: bytes) -> bool:
    """Whether `line` holds only white space: read as UTF-8 text where it is UTF-8, so a no-break space or an
    ideographic space (U+3000, which a CJK input method types) counts as white space too, and as bytes where it is
    not, where only ASCII white space does."""
    try:
        return not line.decode("utf-8").strip()
    except UnicodeDecodeError:
        return not line.strip()


def _operator_lines(data: bytes) -> tuple[bytes, list[int]]:
    """The bytes of a log the operator writes by hand, as the log rule then reads them, and the line number in the file
    of each of their lines: a line that holds only white space (_blank) passed over, and a last line no line feed
    ends given one."""
    pieces = data.split(b"\n")
    lines = [piece + b"\n" for piece in pieces[:-1]] + ([pieces[-1] + b"\n"] if pieces[-1] else [])
    kept = [(number, line) for number, line in enumerate(lines, 1) if not _blank(line)]
    return b"".join(line for _number, line in kept), [number for number, _line in kept]


# Where a refusal or a note of the log rule names a line by its number, read in the bytes _operator_lines gives.
_LINE_NUMBER = re.compile(r"line (\d+)")


# The deepest an entry of a log the operator writes by hand nests its lists and objects, the entry itself the first level.
# A fixed depth, far short of where Python's JSON reader and writer stop: UCG writes such an entry back inside a record
# of its own, a few levels deeper, so one read just short of that stop would fail a write after the first.
_OPERATOR_LEVELS = 100


def _nested_past(value: object, levels: int) -> bool:
    """Whether `value` nests lists and objects more than `levels` deep, read without recursion."""
    pending = [(value, 1)]
    while pending:
        item, depth = pending.pop()
        if not isinstance(item, (dict, list)):
            continue
        if depth > levels:
            return True
        pending.extend((inner, depth + 1) for inner in (item.values() if isinstance(item, dict) else item))
    return False


def _moved(data: bytes, starts: list[int], entries: list[dict | None], refusal: str) -> bool:
    """Whether the line `refusal` names, of a log holding `data`, is a cut-line entry that names the bytes right before
    it in all but their offset."""
    line = _LINE_NUMBER.search(refusal)
    index = int(line.group(1)) - 1 if line else 0
    named = (entries[index] or {}).get(CUT_LINE_KEY)
    length = named.get("length") if isinstance(named, dict) else None
    if isinstance(length, bool) or not isinstance(length, int) or not 0 < length <= starts[index]:
        return False
    return hashlib.sha256(data[starts[index] - length : starts[index]]).hexdigest() == named.get("sha256")


def _operator_entries(data: bytes, check, note) -> list[dict]:
    """Every entry of a log holding `data` that the operator writes by hand, the step log, in order, by the rule the
    fenced log_entries keeps, read in the bytes _operator_lines gives: a line that holds only white space is no entry,
    and a last line no line feed ends is read as that line ended by one. A line after the last whole entry refuses the
    log, since it can be the operator's own: what an append of UCG's cut off there refuses it too, until the next append
    names it. So does a cut-line entry that names other bytes than the run right before it, and where an earlier line
    taken out moved those bytes the refusal says so. So does an entry UCG cannot write back as a line (encode_line: a NaN or infinite number, or a lone
    surrogate) or one nested more than _OPERATOR_LEVELS deep, and a line nested deeper than Python's JSON reader goes
    reads as one that is not a whole entry. Each refusal and note names a line by its number in the file."""
    kept, numbers = _operator_lines(data)

    def in_file(text: str) -> str:
        return _LINE_NUMBER.sub(lambda match: f"line {numbers[int(match.group(1)) - 1]}", text, count=1)

    starts, entries = _lines(kept)
    last = max((index for index, entry in enumerate(entries) if entry is not None), default=-1)
    if last + 1 < len(entries):
        raise RecordError(f"line {numbers[last + 1]} is not a whole entry, and no cut-line entry right after it names it")
    try:
        indexes = _kept(kept, starts, entries, check, lambda text: note(in_file(text)))
    except NewerSchemaError:
        raise
    except RecordError as error:
        said = in_file(str(error))
        if _moved(kept, starts, entries, str(error)):
            said += (
                "; it names the bytes right before it by another offset, so an earlier line of this log was taken out, added "
                "or changed since, and the log reads again once its earlier lines are back as they were"
            )
        raise RecordError(said) from None
    for index in indexes:
        if _nested_past(entries[index], _OPERATOR_LEVELS):
            raise RecordError(
                f"line {numbers[index]} holds a value nested deeper than {_OPERATOR_LEVELS} levels, which UCG cannot "
                "write back as a line"
            )
        try:
            encode_line(entries[index])
        except UnicodeEncodeError:
            raise RecordError(
                f"line {numbers[index]} holds a lone surrogate (an escape such as \\ud800 with no pair), which UCG "
                "cannot write back as a line"
            ) from None
        except ValueError:
            raise RecordError(
                f"line {numbers[index]} holds a number JSON does not carry (NaN, Infinity, or one too large for a "
                "float), which UCG cannot write back as a line"
            ) from None
    return [entries[index] for index in indexes]


def read_lines(path: str | os.PathLike, *, schema: int, operator: bool = False, past_piece: bool = False) -> list[dict]:
    """Every entry of the log at `path`, in order: cut-off bytes left out or skipped, no cut-line entry handed on, by
    the rule the fenced log_entries keeps for every reader, each entry's schema checked against `schema`. With
    `operator`, the log is one the operator writes as well, by hand or in an editor, the step log, read as
    _operator_entries reads it: a line that holds only white space is no entry, a last line with no line feed is read
    as a whole line, a line after the last whole entry and an entry UCG cannot write back refuse the log, and a refusal
    names a line by its place in the file. No UCG writer leaves a blank line in a log, and a blank line holds no entry
    to lose. With `past_piece` beside `operator`, a piece an append cut off at the log's end (cut_piece) is left out, with
    a note that says so, and refuses nothing."""
    log = Path(path)
    from lib.ucg_records import read_regular  # noqa: PLC0415  (nothing but a regular file is read)

    try:
        data = read_regular(log)
        check = lambda entry: _checked(log, entry, schema)  # noqa: E731
        note = lambda text: _note(f"{log}: {text}")  # noqa: E731
        if operator:
            piece = _operator_closing_write(data, check)[1] if past_piece else b""
            if piece:
                data = data[: -len(piece)]
                note(
                    f"left out the {len(piece)} bytes after its last whole entry, from offset {len(data)}: "
                    "an append cut off there, which the next decision recorded in `/ucg-resolve` names"
                )
            return _operator_entries(data, check, note)
        return log_entries(data, check, note)
    except NewerSchemaError:
        raise
    except RecordError as error:
        raise RecordError(f"{log}: {error}") from None


# ---------------------------------------------------------------------------
# Hashing
# ---------------------------------------------------------------------------


def _normal_form(value: object) -> object:
    if isinstance(value, str):
        return unicodedata.normalize("NFC", value)
    if isinstance(value, dict):
        normal = {}
        for key, inner in value.items():
            if not isinstance(key, str):
                raise RecordError("a key of structured content is a string")
            key = unicodedata.normalize("NFC", key)
            if key in normal:
                raise RecordError("two keys are one in normal form C")
            normal[key] = _normal_form(inner)
        return normal
    if isinstance(value, (list, tuple)):
        return [_normal_form(inner) for inner in value]
    return value


def canonical_json(value: object) -> bytes:
    """Canonical JSON: sorted keys, `,` and `:` separators, no ASCII escaping, strings in NFC."""
    text = json.dumps(
        _normal_form(value), ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    return text.encode("utf-8")


def canonical_hash(value: object) -> str:
    """Lowercase sha256 hex of the canonical JSON of `value`."""
    return hashlib.sha256(canonical_json(value)).hexdigest()


def file_hash(path: str | os.PathLike) -> str:
    """Lowercase sha256 hex of a file's raw bytes."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 16), b""):
            digest.update(block)
    return digest.hexdigest()
