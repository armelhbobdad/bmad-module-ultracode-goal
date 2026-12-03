#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""Writing, reading and hashing UCG's records: the one place each is done.

A shared kernel module, not a command: scripts import it as
``from lib import record_io``. Hooks import nothing of UCG's and never load it.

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
  (``<log>.lock``). A correction is a new line, never a rewrite.
- A hash is lowercase sha256 hex: ``file_hash`` over a file's raw bytes,
  ``canonical_hash`` over canonical JSON (sorted keys, ``,`` and ``:``
  separators, no ASCII escaping, every string in Unicode normal form C).
- ``read`` and ``read_lines`` refuse a record whose ``schema`` is higher than
  the one the caller knows, and leave a key they do not know in place, unread.

No folder is created here: a writer's caller makes the record's folder.

Stdlib only; POSIX only (``fcntl``).
"""

from __future__ import annotations

import contextlib
import fcntl
import hashlib
import io
import json
import os
import tempfile
import unicodedata
from pathlib import Path

SCHEMA_KEY = "schema"

# One write call hands the file at most this many bytes. No file system
# promises that a single write lands whole, so the lock, held across every
# piece of a line, is what keeps the line whole, whatever its length.
_WRITE_PIECE = io.DEFAULT_BUFFER_SIZE


class RecordError(ValueError):
    """A record that cannot be read or written as a record."""


class NewerSchemaError(RecordError):
    """A record whose ``schema`` is higher than the reader knows."""


# ---------------------------------------------------------------------------
# Encoding
# ---------------------------------------------------------------------------


def _schema_of(record: object) -> int:
    if not isinstance(record, dict):
        raise RecordError("a record is a JSON object")
    schema = record.get(SCHEMA_KEY)
    if isinstance(schema, bool) or not isinstance(schema, int) or schema < 1:
        raise RecordError("a record carries schema, an integer from 1")
    return schema


def encode_record(record: dict) -> bytes:
    """The bytes of a single-object record file."""
    _schema_of(record)
    text = json.dumps(record, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
    return (text + "\n").encode("utf-8")


def encode_line(record: dict) -> bytes:
    """The bytes of one log line: one object, no line break inside, then LF."""
    _schema_of(record)
    text = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return (text + "\n").encode("utf-8")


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


def append(path: str | os.PathLike, record: dict) -> None:
    """Append `record` as one line to the log at `path`, under its lock."""
    log = Path(path)
    data = memoryview(encode_line(record))
    lock = os.open(log.with_name(log.name + ".lock"), os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        out = os.open(log, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_CLOEXEC, 0o600)
        try:
            while data:
                written = os.write(out, data[:_WRITE_PIECE])
                data = data[written:]
        finally:
            os.close(out)
    finally:
        os.close(lock)


# ---------------------------------------------------------------------------
# Reading
# ---------------------------------------------------------------------------


def check(record: object, *, schema: int) -> dict:
    """`record` when its schema is one the reader knows (`schema` or lower)."""
    found = _schema_of(record)
    if found > schema:
        raise NewerSchemaError(f"schema {found} is higher than {schema}")
    return record


def _parse(data: bytes) -> object:
    try:
        return json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as error:
        raise RecordError(f"not JSON: {error}") from None


def read(path: str | os.PathLike, *, schema: int) -> dict:
    """The single-object record at `path`."""
    return check(_parse(Path(path).read_bytes()), schema=schema)


def read_lines(path: str | os.PathLike, *, schema: int) -> list[dict]:
    """Every line of the log at `path`, in order."""
    data = Path(path).read_bytes()
    if not data:
        return []
    if not data.endswith(b"\n"):
        raise RecordError("the last line is not whole")
    records = []
    for number, line in enumerate(data[:-1].split(b"\n"), 1):
        try:
            records.append(check(_parse(line), schema=schema))
        except NewerSchemaError:
            raise
        except RecordError as error:
            raise RecordError(f"line {number}: {error}") from None
    return records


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
