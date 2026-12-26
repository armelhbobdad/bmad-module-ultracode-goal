#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for lib/record_io.py, the one way records are written and read.

A single-object record is replaced atomically (a temporary file in the same
folder, then os.replace); a log is JSONL, each line appended under a short
exclusive lock on a sibling lock file; a structured value hashes to the
lowercase sha256 of its canonical JSON; a reader refuses a record whose
`schema` is higher than it knows, saying a newer release wrote it, and ignores
a key it does not know. A time a record carries is UTC ending in Z, and an
interval carries a monotonic reading. An append cut off part-way is named by
the next append's cut-line entry, so no line is glued to it, and the reader
leaves out or skips what was cut off while it still refuses any other damage.
A caller's record holding the top-level key `cut_line` is refused. The
refusal of a higher schema is also shown to fail on a copy of the module with
its test removed; each copy is written and loaded in a temporary folder.

Eight processes append at once, once as the system lands their writes and once
with each write call landing in pieces, as on a file system that does not
land a write whole: the lock alone keeps every line whole then, however the
helper splits its writes, and the check reports a torn log for a copy with no
lock, whether it writes a line in pieces or in one call.

`held_lock` makes a second process that asks for the lock while a first one
holds it wait, until the first one's `with` body ends or its process is
killed; a copy of the module with the lock taken out is reported.

The seeded segment-record and step-log lines under `assets/seeded/records/`
are read here through the same reader, and each run, segment and RED id they
give matches whole the pattern `lib/ids.py` holds for it. The source scan for
a log opened in a truncating or rewriting mode outside the append helper keeps
its patterns in this file; a name in a path, a mode or `os.open` flags stands
for every value the file binds it to. Every test loads the module inside its
own body, never at import time.

Stdlib + pytest only.
"""

from __future__ import annotations

import ast
import errno
import fnmatch
import hashlib
import importlib.util
import io
import itertools
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import summary_records

_SCRIPTS = Path(__file__).resolve().parents[1]
_SKILLS = _SCRIPTS.parents[1]
_HELPER_FILE = _SCRIPTS / "lib" / "record_io.py"
_SEEDED_RECORDS = _SCRIPTS.parent / "assets" / "seeded" / "records"


def _record_io():
    """The module, loaded inside a test's body."""
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from lib import record_io

    return record_io


# ---------------------------------------------------------------------------
# An interrupted single-object write
# ---------------------------------------------------------------------------

_OLD = {"schema": 1, "state": "old", "story": "61-1-sample-story"}
_NEW = {"schema": 1, "state": "new", "story": "61-1-sample-story", "note": "café"}

# Killed right after the temporary file is written: os.replace never runs.
_KILLED_WRITER = r"""
import os, sys
sys.path.insert(0, sys.argv[1])
from lib import record_io

def _killed(source, target):
    os._exit(17)

os.replace = _killed
record_io.replace(sys.argv[2], {"schema": 1, "state": "new", "story": "61-1-sample-story", "note": "café"})
"""


@pytest.mark.parametrize("interruption", ["replace-raises-after-the-temporary-write", "process-killed-after-the-temporary-write"])
def test_replace_is_atomic(interruption, tmp_path, monkeypatch):
    record_io = _record_io()
    folder = tmp_path / "state-root" / "runs"
    folder.mkdir(parents=True)
    target = folder / "sample-run.json"
    record_io.replace(target, _OLD)
    old_bytes = target.read_bytes()
    new_bytes = record_io.encode_record(_NEW)
    assert new_bytes != old_bytes
    if interruption == "replace-raises-after-the-temporary-write":
        seen = []

        def _interrupted(source, destination):
            source, destination = Path(source), Path(destination)
            seen.append(source)
            assert source.parent == destination.parent, "the temporary file is not in the record's folder"
            assert source.read_bytes() == new_bytes, "the temporary file was not written in full"
            raise OSError("interrupted after the temporary write")

        monkeypatch.setattr(os, "replace", _interrupted)
        with pytest.raises(OSError, match="interrupted"):
            record_io.replace(target, _NEW)
        monkeypatch.undo()
        assert seen, "the write never reached os.replace"
        assert sorted(path.name for path in folder.iterdir()) == [target.name], "the temporary file was left"
    else:
        done = subprocess.run(
            [sys.executable, "-I", "-c", _KILLED_WRITER, str(_SCRIPTS), str(target)],
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert done.returncode == 17, done.stderr
        leftovers = [path for path in folder.iterdir() if path != target]
        assert len(leftovers) == 1, leftovers
        assert leftovers[0].read_bytes() == new_bytes, "the temporary file was not written in full"
        assert leftovers[0].name.endswith(".tmp") and leftovers[0].name.startswith(".")
    assert target.read_bytes() == old_bytes, "the old record changed"
    record_io.replace(target, _NEW)
    assert target.read_bytes() == new_bytes
    assert record_io.read(target, schema=1) == _NEW


# ---------------------------------------------------------------------------
# Eight processes appending to one log at once
# ---------------------------------------------------------------------------

# Each line is far longer than one write buffer, so a line that goes out in
# more than one write call can only stay whole while the lock holds.
_LINE_PAD = 128 * io.DEFAULT_BUFFER_SIZE
_WRITERS = 8

# A writer says it is ready, then blocks opening the start FIFO for reading:
# the parent opens it for writing once every writer is ready, which releases
# them all at once. With "pieces", each write call the helper makes lands in
# pieces of 4096 bytes, the writer yielding between two pieces, as on a file
# system that does not land a write whole: then only the lock keeps a line
# whole, however the helper splits its writes.
_APPENDER = r"""
import os, sys
sys.path.insert(0, sys.argv[1])
from lib import record_io

log, index, size, start, landing = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5], sys.argv[6]
if landing == "pieces":
    real_write = os.write

    def write(handle, data):
        view, done = memoryview(data), 0
        while done < len(view):
            done += real_write(handle, view[done : done + 4096])
            os.sched_yield()
        return done

    os.write = write
record = {"schema": 1, "writer": index, "pad": chr(ord("a") + index) * size}
open(f"{start}.ready-{index}", "w").close()
os.close(os.open(start, os.O_RDONLY))
record_io.append(log, record)
"""


def _append_at_once(module_root: Path, log: Path, start: Path, landing: str = "whole") -> None:
    os.mkfifo(start)
    writers = [
        subprocess.Popen(
            [
                sys.executable,
                "-I",
                "-c",
                _APPENDER,
                str(module_root),
                str(log),
                str(index),
                str(_LINE_PAD),
                str(start),
                landing,
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        for index in range(_WRITERS)
    ]
    try:
        ready = [start.with_name(f"{start.name}.ready-{index}") for index in range(_WRITERS)]
        for _ in range(120_000):
            if all(path.exists() for path in ready):
                break
            failed = [writer for writer in writers if writer.poll() not in (None, 0)]
            assert not failed, failed[0].communicate()[1].decode("utf-8", "replace")
            time.sleep(0.001)
        else:
            raise AssertionError("the writers never got ready")
        release = os.open(start, os.O_WRONLY)
        try:
            for writer in writers:
                _, err = writer.communicate(timeout=120)
                assert writer.returncode == 0, err.decode("utf-8", "replace")
        finally:
            os.close(release)
    finally:
        for writer in writers:
            if writer.poll() is None:
                writer.kill()
                writer.wait()


def _torn(log: Path) -> list[str]:
    """What is wrong with the log: anything but eight whole lines, one per writer."""
    data = log.read_bytes()
    problems = []
    lines = data.split(b"\n")
    if lines[-1] != b"":
        problems.append("the log does not end with a newline")
    lines = lines[:-1]
    if len(lines) != _WRITERS:
        problems.append(f"{len(lines)} lines, not {_WRITERS}")
    writers = []
    for number, line in enumerate(lines, 1):
        try:
            record = json.loads(line)
        except ValueError:
            problems.append(f"line {number} is torn")
            continue
        index = record.get("writer")
        if not isinstance(index, int):
            problems.append(f"line {number} is no writer's line")
            continue
        if record.get("pad") != chr(ord("a") + index) * _LINE_PAD:
            problems.append(f"line {number} holds another writer's bytes")
        writers.append(index)
    if sorted(writers) != list(range(_WRITERS)):
        problems.append(f"writers {sorted(writers)}")
    return problems


# An append that takes no lock and writes its line in one call: a copy of the
# module gains it at its end, over the module's own, whatever that one does.
_ONE_CALL_APPEND = """

def append(path, record):
    out = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_CLOEXEC, 0o600)
    try:
        os.write(out, encode_line(record))
    finally:
        os.close(out)
"""


def _lockless_copy(tmp_path: Path, one_call: bool) -> Path:
    """A copy of the module with the lock taken out, or with a lockless one-call append when `one_call`, in a folder of its own."""
    root = tmp_path / "lockless"
    (root / "lib").mkdir(parents=True)
    source = _HELPER_FILE.read_text(encoding="utf-8")
    if one_call:
        mutant = source + _ONE_CALL_APPEND
    else:
        mutant = source.replace("fcntl.flock(lock, fcntl.LOCK_EX)", "None")
        assert mutant != source, "the mutant must actually take the lock out"
    (root / "lib" / "record_io.py").write_text(mutant, encoding="utf-8")
    return root


_APPENDERS = [
    "eight-processes-through-the-helper",
    "eight-processes-through-the-helper-each-write-landing-in-pieces",
    "seeded-the-helper-without-its-lock",
    "seeded-a-lockless-helper-writing-each-line-in-one-call",
]


@pytest.mark.parametrize("appender", _APPENDERS)
def test_locked_append_no_torn_lines(appender, tmp_path):
    record_io = _record_io()
    if not appender.startswith("seeded-"):
        log = tmp_path / "state-root" / "logs" / "sample.jsonl"
        log.parent.mkdir(parents=True)
        _append_at_once(_SCRIPTS, log, tmp_path / "go", "pieces" if appender.endswith("-in-pieces") else "whole")
        assert _torn(log) == []
        assert (log.parent / (log.name + ".lock")).exists(), "the lock is not a sibling lock file"
        assert record_io.read_lines(log, schema=1)[0]["schema"] == 1
        return
    # With each write landing in pieces, the check reports a torn log when the
    # lock is gone, however the helper splits its writes: a few tries, since
    # interleaving is a race the lockless writers almost always lose at once.
    root = _lockless_copy(tmp_path, one_call=appender.endswith("-in-one-call"))
    reports = []
    for attempt in range(3):
        log = tmp_path / f"attempt-{attempt}" / "sample.jsonl"
        log.parent.mkdir(parents=True)
        reports = _torn(_append_and_return(root, log, tmp_path / f"go-{attempt}"))
        if reports:
            break
    assert reports, "eight lockless writers left eight whole lines: the check cannot see a torn line"


def _append_and_return(module_root: Path, log: Path, go: Path) -> Path:
    _append_at_once(module_root, log, go, "pieces")
    return log


# ---------------------------------------------------------------------------
# A lock two processes take turns under
# ---------------------------------------------------------------------------

# A process that takes the lock at the path it is given through `held_lock`, marks that it holds it in its marks
# folder, and keeps it until it reads one byte from stdin. Where another process holds the lock, it marks that
# before it waits for it.
_HOLDER = r"""
import fcntl, os, sys
sys.path.insert(0, sys.argv[1])
from lib import record_io

lock, marks = sys.argv[2], sys.argv[3]
real_flock = fcntl.flock


def flock(handle, operation):
    try:
        real_flock(handle, operation | fcntl.LOCK_NB)
    except BlockingIOError:
        open(os.path.join(marks, "waiting"), "w").close()
        real_flock(handle, operation)


fcntl.flock = flock
with record_io.held_lock(lock):
    open(os.path.join(marks, "held"), "w").close()
    sys.stdin.buffer.read(1)
"""


def _holder(module_root: Path, lock: Path, marks: Path) -> subprocess.Popen:
    marks.mkdir()
    return subprocess.Popen(
        [sys.executable, "-I", "-c", _HOLDER, str(module_root), str(lock), str(marks)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def _marked(mark: Path, process: subprocess.Popen) -> bool:
    """Wait until `mark` exists, True, or until `process` has ended without it, False."""
    for _ in range(120_000):
        if mark.exists():
            return True
        if process.poll() is not None:
            return mark.exists()
        time.sleep(0.001)
    return mark.exists()


@pytest.mark.parametrize(
    "release",
    ["the-first-holder-ends-its-with", "the-first-holder-is-killed", "seeded-the-helper-without-its-lock"],
)
def test_held_lock_makes_a_second_holder_wait(release, tmp_path):
    """`held_lock` holds an exclusive lock on a file it creates with mode
    0o600: a second process that asks for it while a first one holds it
    waits, and gets it once the first one's `with` body ends or the first
    process is killed with SIGKILL; the file stays behind. Its seeded case, a
    copy of the module with the lock taken out, whose second holder goes
    ahead at once, is reported."""
    import stat

    root = _lockless_copy(tmp_path, one_call=False) if release.startswith("seeded-") else _SCRIPTS
    lock = tmp_path / "state-root" / ".sample.lock"
    lock.parent.mkdir(parents=True)
    first_marks, second_marks = tmp_path / "marks-first", tmp_path / "marks-second"
    problems = []
    first = _holder(root, lock, first_marks)
    second = None
    try:
        assert _marked(first_marks / "held", first), first.communicate(timeout=60)
        second = _holder(root, lock, second_marks)
        if not _marked(second_marks / "waiting", second) or (second_marks / "held").exists():
            problems.append("the second holder went ahead while the first one held the lock")
        if release == "the-first-holder-is-killed":
            first.kill()
            first.communicate(timeout=60)
        else:
            first.communicate(b"g", timeout=60)
        if not _marked(second_marks / "held", second):
            problems.append("the second holder never got the lock once the first one let it go")
        _, err = second.communicate(b"g", timeout=60)
    finally:
        for process in (first, second):
            if process is not None and process.poll() is None:
                process.kill()
                process.communicate()
    if second.returncode != 0:
        problems.append(f"the second holder exited {second.returncode}: {err.decode('utf-8', 'replace')}")
    if not lock.is_file() or stat.S_IMODE(lock.stat().st_mode) != 0o600:
        problems.append("the lock file is not left behind with mode 0o600")
    if release.startswith("seeded-"):
        assert problems, release
    else:
        assert problems == [], problems


# ---------------------------------------------------------------------------
# The canonical hash
# ---------------------------------------------------------------------------

_E_ACUTE_NFC = "é"
_E_ACUTE_NFD = "é"

_SAME_CONTENT = {
    "key-order": (
        {"schema": 1, "story": "61-1-sample-story", "state": "sample"},
        {"state": "sample", "story": "61-1-sample-story", "schema": 1},
    ),
    "unicode-normal-form": (
        {"schema": 1, "note": f"caf{_E_ACUTE_NFC}", f"cl{_E_ACUTE_NFC}": "sample"},
        {"schema": 1, "note": f"caf{_E_ACUTE_NFD}", f"cl{_E_ACUTE_NFD}": "sample"},
    ),
    "nested-key-order-and-normal-form": (
        {"schema": 1, "rows": [{"b": f"r{_E_ACUTE_NFC}sum{_E_ACUTE_NFC}", "a": 2}], "z": {"y": 1, "x": None}},
        {"z": {"x": None, "y": 1}, "rows": [{"a": 2, "b": f"r{_E_ACUTE_NFD}sum{_E_ACUTE_NFD}"}], "schema": 1},
    ),
    # Normal form C keeps a compatibility character (the ligature fi, a full-width digit) as it is; form KC would not.
    "compatibility-characters-kept": (
        {"schema": 1, "note": f"\ufb01le \uff11 caf{_E_ACUTE_NFC}", f"\ufb01l{_E_ACUTE_NFC}": "sample"},
        {"schema": 1, "note": f"\ufb01le \uff11 caf{_E_ACUTE_NFD}", f"\ufb01l{_E_ACUTE_NFD}": "sample"},
    ),
}


def _independent_hash(value) -> str:
    """sha256 of canonical JSON, computed here: sorted keys, `,` and `:`, no ASCII escaping, NFC."""

    def nfc(item):
        if isinstance(item, str):
            return unicodedata.normalize("NFC", item)
        if isinstance(item, dict):
            return {nfc(key): nfc(inner) for key, inner in item.items()}
        if isinstance(item, list):
            return [nfc(inner) for inner in item]
        return item

    text = json.dumps(nfc(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@pytest.mark.parametrize("difference", list(_SAME_CONTENT))
def test_canonical_hash_stable(difference):
    record_io = _record_io()
    first, second = _SAME_CONTENT[difference]
    digest = record_io.canonical_hash(first)
    assert re.fullmatch(r"[0-9a-f]{64}", digest), digest
    assert record_io.canonical_hash(second) == digest
    assert digest == _independent_hash(first)
    changed = dict(first, schema=2)
    assert record_io.canonical_hash(changed) != digest, "a change of content keeps its hash"
    # Content that only normal form KC makes the same hashes apart.
    folded = json.loads(unicodedata.normalize("NFKC", json.dumps(first, ensure_ascii=False)))
    if folded != json.loads(unicodedata.normalize("NFC", json.dumps(first, ensure_ascii=False))):
        assert record_io.canonical_hash(folded) != digest, "a compatibility character was folded"


# ---------------------------------------------------------------------------
# A higher schema refused, an unknown key ignored
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("form", ["single-object-record", "log-line"])
def test_higher_schema_refused_unknown_key_ignored(form, tmp_path):
    record_io = _record_io()
    known = {"schema": 1, "story": "61-1-sample-story", "a-key-a-later-release-adds": {"sample": True}}
    newer = {"schema": 2, "story": "61-1-sample-story"}
    if form == "single-object-record":
        path = tmp_path / "record.json"
        path.write_bytes(record_io.encode_record(known))
        assert record_io.read(path, schema=1) == known
        assert record_io.read(path, schema=2) == known, "a lower schema is read"
        path.write_bytes(record_io.encode_record(newer))
        with pytest.raises(record_io.NewerSchemaError):
            record_io.read(path, schema=1)
        assert record_io.read(path, schema=2) == newer
    else:
        path = tmp_path / "log.jsonl"
        path.write_bytes(record_io.encode_line(known) + record_io.encode_line(known))
        assert record_io.read_lines(path, schema=1) == [known, known]
        path.write_bytes(record_io.encode_line(known) + record_io.encode_line(newer))
        with pytest.raises(record_io.NewerSchemaError):
            record_io.read_lines(path, schema=1)
        assert record_io.read_lines(path, schema=2) == [known, newer]
    assert issubclass(record_io.NewerSchemaError, record_io.RecordError)


# ---------------------------------------------------------------------------
# The seeded record lines
# ---------------------------------------------------------------------------


# The key a seeded line gives each id under, and the pattern of lib/ids.py the id matches whole.
_SEEDED_IDS = {"run": "RUN_ID", "segment": "SEGMENT_ID", "red": "RED_ID"}


def _id_problems(records: list[dict], ids) -> list[str]:
    """Each id a seeded line gives that the pattern of lib/ids.py for its key does not match whole."""
    return [
        f"line {number}: {key} {record[key]!r} is not an id lib/ids.py's {pattern} matches"
        for number, record in enumerate(records, start=1)
        for key, pattern in _SEEDED_IDS.items()
        if key in record and not (isinstance(record[key], str) and getattr(ids, pattern).fullmatch(record[key]))
    ]


@pytest.mark.parametrize("name", ["segment-record.jsonl", "step-log.jsonl", "seeded-a-red-id-with-a-16-hex-digest"])
def test_seeded_records_parse(name):
    record_io = _record_io()
    from lib import ids

    if name.startswith("seeded-"):
        line = {"entry": "red-close", "red": "pin-mismatch:_bmad-output/implementation-artifacts/61-1-sample-story.md:0123456789abcdef"}
        assert _id_problems([{"schema": 1, **line}], ids), "a RED id of 16 hex went unreported"
        return
    path = _SEEDED_RECORDS / name
    assert path.is_file(), f"no seeded lines at {path}"
    data = path.read_bytes()
    assert not data.startswith(b"\xef\xbb\xbf") and b"\r" not in data and data.endswith(b"\n")
    records = record_io.read_lines(path, schema=1)
    assert len(records) >= 2
    for record in records:
        assert isinstance(record, dict) and record["schema"] == 1
    # Every id a seeded line gives is one lib/ids.py's pattern for it matches.
    assert _id_problems(records, ids) == []
    # Every file in the folder is a log the reader parses, and the files give each kind of id at least once.
    given = set()
    for other in sorted(_SEEDED_RECORDS.iterdir()):
        assert other.suffix == ".jsonl", other
        lines = record_io.read_lines(other, schema=1)
        assert lines and _id_problems(lines, ids) == [], other
        given |= {key for line in lines for key in _SEEDED_IDS if key in line}
    assert given == set(_SEEDED_IDS)


# ---------------------------------------------------------------------------
# Logs stay append-only
# ---------------------------------------------------------------------------

# A registry log, as a run of path components (fnmatch patterns) anywhere in a
# path a script builds.
_LOG_PATTERNS = (
    ("tip", "*.jsonl"),
    ("logs", "*.jsonl"),
    ("resolve", "*.jsonl"),
    ("queue", "*.jsonl"),
    ("metrics", "*.jsonl"),
    ("privacy", "*.jsonl"),
    ("pin", "*.jsonl"),
    ("segments", "*", "*.jsonl"),
    ("ucg", "*.jsonl"),
)
# A call into the resolver returns a record path, whatever kind it names.
_RESOLVER_CALLS = {"record_path"}
_RESOLVER_MODULE = "ucg_records"

_UNKNOWN = "\0"
_OPENERS = {"open", "io.open", "builtins.open", "codecs.open", "io.FileIO", "FileIO", "_io.FileIO"}
_JOINS = {"os.path.join", "posixpath.join", "join", "Path", "PurePath", "PosixPath", "PurePosixPath", "pathlib.Path"}
_PASS_THROUGH = {"str", "os.fspath", "os.path.abspath", "os.path.normpath", "os.path.realpath", "os.path.expanduser"}
# A method that hands back the path it is called on, absolute or with `~` expanded.
_SAME_PATH_METHODS = {"resolve", "expanduser", "absolute", "as_posix"}
# A separator whose `join` builds a path: "/" or the system's.
_SEPARATORS = {"os.sep", "os.path.sep", "posixpath.sep"}
# Calls whose second argument is a destination the call writes over.
_REWRITES_TO = {"os.replace", "os.rename", "shutil.move", "shutil.copy", "shutil.copyfile", "shutil.copy2"}
# At most this many texts are kept for one expression: enough for every binding of a name in a script.
_MOST_TEXTS = 64


def _dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return f"{_dotted(node.value)}.{node.attr}"
    return ""


def _product(*choices: set[str], join: str = "") -> set[str]:
    """Each way of picking one text from each set, joined by `join`, at most `_MOST_TEXTS` of them."""
    found = {join.join(parts) for parts in itertools.islice(itertools.product(*map(sorted, choices)), _MOST_TEXTS)}
    return found or {_UNKNOWN}


class _Paths:
    """The texts an expression of one file can build: a name stands for every value it is bound to in the file."""

    def __init__(self, tree: ast.AST):
        self.bound: dict[str, list[ast.AST]] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                targets, value = node.targets, node.value
            elif isinstance(node, (ast.AnnAssign, ast.NamedExpr)) and node.value is not None:
                targets, value = [node.target], node.value
            else:
                continue
            for target in targets:
                if isinstance(target, ast.Name):
                    self.bound.setdefault(target.id, []).append(value)
        self.names: dict[str, set[str]] = {}
        self.flag_names: dict[str, set[str]] = {}

    def name(self, name: str) -> set[str]:
        if name not in self.names:
            # A name met again while its own values are worked out stands for some text.
            self.names[name] = {_UNKNOWN}
            found: set[str] = set()
            for value in self.bound.get(name, ()):
                found |= self.texts(value)
            self.names[name] = set(sorted(found)[:_MOST_TEXTS]) or {_UNKNOWN}
        return self.names[name]

    def texts(self, node: ast.AST) -> set[str]:
        """Every text the expression can build, with `_UNKNOWN` for each part not known from the source."""
        if isinstance(node, ast.Constant):
            return {node.value if isinstance(node.value, str) else _UNKNOWN}
        if isinstance(node, ast.JoinedStr):
            return _product(*({part.value} if isinstance(part, ast.Constant) else self.texts(part.value) for part in node.values))
        if isinstance(node, ast.Name):
            return self.name(node.id)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            return _product(self.texts(node.left), self.texts(node.right), join="/")
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return _product(self.texts(node.left), self.texts(node.right))
        if isinstance(node, ast.Call):
            return self._call(node)
        return {_UNKNOWN}

    def _call(self, node: ast.Call) -> set[str]:
        name = _dotted(node.func)
        if name in _JOINS or name.endswith(".joinpath"):
            parts = [self.texts(arg) for arg in node.args]
            if name.endswith(".joinpath"):
                parts.insert(0, self.texts(node.func.value))
            return _product(*parts, join="/")
        if name in _PASS_THROUGH and node.args:
            return self.texts(node.args[0])
        if not isinstance(node.func, ast.Attribute):
            return {_UNKNOWN}
        method, owner = node.func.attr, node.func.value
        if method in _SAME_PATH_METHODS and not node.args:
            return self.texts(owner)
        if method == "join" and len(node.args) == 1 and isinstance(node.args[0], (ast.Tuple, ast.List)):
            separator = "/" if _dotted(owner) in _SEPARATORS else None
            if isinstance(owner, ast.Constant) and isinstance(owner.value, str):
                separator = owner.value
            if separator is not None:
                return _product(*(self.texts(item) for item in node.args[0].elts), join=separator)
        return {_UNKNOWN}

    def flags(self, node: ast.AST) -> set[str]:
        """Each way `os.open` flags can be written out, a name standing for every value it is bound to."""
        if isinstance(node, ast.Name) and node.id in self.bound:
            if node.id not in self.flag_names:
                self.flag_names[node.id] = {node.id}
                found: set[str] = set()
                for value in self.bound[node.id]:
                    found |= self.flags(value)
                self.flag_names[node.id] = set(sorted(found)[:_MOST_TEXTS])
            return self.flag_names[node.id]
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
            return _product(self.flags(node.left), self.flags(node.right), join=" | ")
        return {ast.unparse(node)}


def _names_a_log(node: ast.AST, paths: _Paths, tainted: set[str]) -> bool:
    """True when an expression is a registry log path, or a record path from the resolver."""
    for text in paths.texts(node):
        components = [part for part in text.split("/") if part]
        for pattern in _LOG_PATTERNS:
            width = len(pattern)
            for start in range(len(components) - width + 1):
                if all(
                    fnmatch.fnmatchcase(components[start + i].replace(_UNKNOWN, "x"), pattern[i]) for i in range(width)
                ):
                    return True
    for inner in ast.walk(node):
        if isinstance(inner, ast.Name) and inner.id in tainted:
            return True
        if isinstance(inner, ast.Call):
            name = _dotted(inner.func)
            if name.split(".")[-1] in _RESOLVER_CALLS or name.split(".")[0] == _RESOLVER_MODULE:
                return True
    return False


def _tainted_names(tree: ast.AST, paths: _Paths) -> set[str]:
    """Names bound, anywhere in the file, to a log path or to a name already bound to one."""
    tainted: set[str] = set()
    while True:
        grown = set(tainted)
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                targets, value = node.targets, node.value
            elif isinstance(node, (ast.AnnAssign, ast.NamedExpr)) and node.value is not None:
                targets, value = [node.target], node.value
            else:
                continue
            if _names_a_log(value, paths, grown):
                grown |= {target.id for target in targets if isinstance(target, ast.Name)}
        if grown == tainted:
            return tainted
        tainted = grown


def _mode(call: ast.Call, position: int, paths: _Paths) -> str | None:
    """The mode a call opens with: "?" when any value it can have is not a literal, the literals joined, None when left at "r"."""
    node = call.args[position] if len(call.args) > position else None
    for keyword in call.keywords:
        if keyword.arg == "mode":
            node = keyword.value
    if node is None:
        return None
    texts = paths.texts(node)
    return "?" if any(_UNKNOWN in text for text in texts) else " ".join(sorted(texts))


def _truncates(mode: str | None) -> bool:
    if mode is None:
        return False
    return mode == "?" or any("w" in one or ("+" in one and "a" not in one) for one in mode.split(" "))


def _flags_rewrite(flags: set[str]) -> bool:
    """True when any way the flags can be written truncates, or writes without O_APPEND."""
    return any("O_TRUNC" in one or (re.search(r"O_WRONLY|O_RDWR", one) and "O_APPEND" not in one) for one in flags)


def _truncating_opens_in_text(source: str, name: str) -> list[str]:
    tree = ast.parse(source, filename=name)
    paths = _Paths(tree)
    tainted = _tainted_names(tree, paths)
    findings = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        called = _dotted(node.func)
        method = node.func.attr if isinstance(node.func, ast.Attribute) else ""
        target, how = None, ""
        if called in _OPENERS and node.args:
            if _truncates(_mode(node, 1, paths)):
                target, how = node.args[0], "opens it to rewrite"
        elif called == "os.open" and len(node.args) >= 2:
            if _flags_rewrite(paths.flags(node.args[1])):
                target, how = node.args[0], "opens it without O_APPEND"
        elif called in {"os.truncate"} and node.args:
            target, how = node.args[0], "truncates it"
        elif called in _REWRITES_TO and len(node.args) >= 2:
            target, how = node.args[1], "writes over it"
        elif method == "open" and called not in _OPENERS and called != "os.open":
            if _truncates(_mode(node, 0, paths)):
                target, how = node.func.value, "opens it to rewrite"
        elif method in {"write_text", "write_bytes"}:
            target, how = node.func.value, "rewrites it"
        elif method in {"replace", "rename"} and len(node.args) == 1 and not node.keywords:
            target, how = node.args[0], "writes over it"
        if target is not None and _names_a_log(target, paths, tainted):
            findings.add(f"{name}:{node.lineno}: {how}")
    return sorted(findings)


def _truncating_opens(root: Path) -> list[str]:
    findings = []
    for path in sorted(root.rglob("*.py")):
        relative = path.relative_to(root)
        if "tests" in relative.parts[:-1]:
            continue
        findings += _truncating_opens_in_text(path.read_text(encoding="utf-8"), relative.as_posix())
    return findings


# Lines a seeded copy of a script gains, each opening a log to truncate or rewrite it.
_SEEDED_OPENS = {
    "seeded-open-for-writing-on-a-step-log-path": (
        "def _sample_reset(state_root):\n"
        "    with open(os.path.join(state_root, 'resolve', 'step-log.jsonl'), 'w', encoding='utf-8') as log:\n"
        "        log.write('')\n"
    ),
    "seeded-write-text-on-a-resolved-log": (
        "def _sample_clear(common_dir):\n"
        "    log = ucg_records.record_path('guard-log', common_dir)\n"
        "    log.write_text('', encoding='utf-8')\n"
    ),
    "seeded-os-open-with-o-trunc-on-a-tip-record": (
        "def _sample_restart(root, segment):\n"
        "    fd = os.open(Path(root) / 'tip' / f'{segment}.jsonl', os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)\n"
        "    os.close(fd)\n"
    ),
    "seeded-replace-onto-the-queue-log": (
        "def _sample_compact(root, rewritten):\n"
        "    os.replace(rewritten, Path(root) / 'queue' / 'items.jsonl')\n"
    ),
    "seeded-read-write-open-through-a-module-constant": (
        "_SAMPLE_METRICS = 'metrics/rows.jsonl'\n"
        "def _sample_rewrite(root):\n"
        "    with (Path(root) / _SAMPLE_METRICS).open('r+') as log:\n"
        "        log.truncate(0)\n"
    ),
    "seeded-open-for-writing-on-a-guard-log-built-over-two-statements": (
        "def _sample_reset(root):\n"
        "    logs = root / 'logs'\n"
        "    open(logs / 'guard.jsonl', 'w').close()\n"
    ),
    "seeded-os-open-with-its-flags-in-a-name": (
        "def _sample_restart(root):\n"
        "    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC\n"
        "    os.close(os.open(root / 'logs' / 'guard.jsonl', flags, 0o600))\n"
    ),
    "seeded-file-io-for-writing-on-a-queue-log": (
        "def _sample_clear(root):\n"
        "    io.FileIO(root / 'queue' / 'items.jsonl', 'w').close()\n"
    ),
    "seeded-open-for-writing-on-a-guard-log-joined-with-a-slash": (
        "def _sample_reset(root):\n"
        "    open('/'.join([root, 'logs', 'guard.jsonl']), 'w').close()\n"
    ),
}


@pytest.mark.parametrize(
    "case", ["appends-through-the-helper-keep-earlier-bytes", "the-real-tree", *_SEEDED_OPENS]
)
def test_logs_append_only(case, tmp_path):
    if case == "appends-through-the-helper-keep-earlier-bytes":
        record_io = _record_io()
        log = tmp_path / "state-root" / "resolve" / "sample.jsonl"
        log.parent.mkdir(parents=True)
        records = [
            {"schema": 1, "entry": index, "note": "café   sample", "pad": "x" * (index * 3000)}
            for index in range(12)
        ]
        earlier = b""
        for record in records:
            record_io.append(log, record)
            now = log.read_bytes()
            assert now.startswith(earlier), "an append changed the earlier bytes of the log"
            assert now[len(earlier) :] == record_io.encode_line(record)
            earlier = now
        assert record_io.read_lines(log, schema=1) == records
        return
    if case == "the-real-tree":
        findings = _truncating_opens(_SKILLS)
        assert findings == [], "a log opened to truncate or rewrite it:\n" + "\n".join(findings)
        assert (_SKILLS / "ultracode-goal" / "scripts" / "red_ids.py").is_file()
        return
    copy_root = tmp_path / "skills"
    copy = copy_root / "ultracode-goal" / "scripts" / "red_ids.py"
    copy.parent.mkdir(parents=True)
    original = (_SCRIPTS / "red_ids.py").read_text(encoding="utf-8")
    assert _truncating_opens_in_text(original, "red_ids.py") == []
    copy.write_text(original + "\n\n" + _SEEDED_OPENS[case], encoding="utf-8")
    added_from = original.count("\n") + 3
    findings = _truncating_opens(copy_root)
    assert findings, f"the scan misses {case}"
    assert all(int(finding.split(":")[1]) >= added_from for finding in findings), findings


# ---------------------------------------------------------------------------
# Copies of the module with one rule changed, each in a folder of its own
# ---------------------------------------------------------------------------

_COPIES = itertools.count()


def _record_io_copy(root: Path, mutations: tuple[tuple[str, str], ...]):
    """A copy of the module with each anchor replaced, loaded from `root/lib/record_io.py`."""
    source = _HELPER_FILE.read_text(encoding="utf-8")
    for anchor, replacement in mutations:
        assert source.count(anchor) == 1, f"{anchor!r} is not one place of lib/record_io.py"
        source = source.replace(anchor, replacement)
    (root / "lib").mkdir(parents=True)
    path = root / "lib" / "record_io.py"
    path.write_text(source, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(f"record_io_copy_{next(_COPIES)}", path)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


# ---------------------------------------------------------------------------
# Times are UTC ISO 8601 ending in Z; an interval carries a monotonic reading
# ---------------------------------------------------------------------------

_UTC_TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")


@pytest.mark.parametrize(
    "case",
    [
        "a-moment-in-another-zone-written-in-utc",
        "now-written-in-utc-under-a-local-zone-far-from-it",
        "a-moment-with-no-zone-refused",
        "an-interval-carries-a-monotonic-reading",
    ],
)
def test_time_format(case, monkeypatch):
    record_io = _record_io()
    if case == "a-moment-in-another-zone-written-in-utc":
        moment = datetime(2026, 1, 1, 1, 0, 5, tzinfo=timezone(timedelta(hours=1)))
        assert record_io.utc_time(moment) == "2026-01-01T00:00:05Z"
        assert record_io.utc_time(moment.astimezone(timezone(timedelta(hours=-7)))) == "2026-01-01T00:00:05Z"
        return
    if case == "now-written-in-utc-under-a-local-zone-far-from-it":
        # A local time written with a Z would fall outside the two UTC readings around it.
        monkeypatch.setenv("TZ", "Pacific/Kiritimati")
        time.tzset()
        try:
            earliest = datetime.now(timezone.utc).replace(microsecond=0)
            written = [record_io.utc_time(), record_io.reading()["at"]]
            latest = datetime.now(timezone.utc)
        finally:
            monkeypatch.undo()
            time.tzset()
        for text in written:
            assert _UTC_TIME.fullmatch(text), text
            assert earliest <= datetime.strptime(text, "%Y-%m-%dT%H:%M:%S%z") <= latest, text
        return
    if case == "a-moment-with-no-zone-refused":
        with pytest.raises(ValueError):
            record_io.utc_time(datetime(2026, 1, 1, 0, 0, 5))
        return
    # The monotonic clock, not the wall clock, measures the interval.
    lower = time.monotonic()
    first = record_io.reading()
    upper = time.monotonic()
    assert lower <= first["monotonic"] <= upper, "a reading's monotonic value is no monotonic clock reading"
    second = record_io.reading()
    measured = record_io.interval(first, second)
    assert measured == {
        "started_at": first["at"],
        "ended_at": second["at"],
        "monotonic_seconds": second["monotonic"] - first["monotonic"],
    }
    assert _UTC_TIME.fullmatch(measured["started_at"]) and _UTC_TIME.fullmatch(measured["ended_at"])
    # A wall clock set back between the two readings leaves the measured seconds as the monotonic clock gives them.
    stepped = record_io.interval(
        {"at": "2026-01-01T00:00:09Z", "monotonic": 100.25}, {"at": "2026-01-01T00:00:01Z", "monotonic": 102.75}
    )
    assert stepped == {"started_at": "2026-01-01T00:00:09Z", "ended_at": "2026-01-01T00:00:01Z", "monotonic_seconds": 2.5}


# ---------------------------------------------------------------------------
# The higher-schema refusal: its Twin, and the way out it names
# ---------------------------------------------------------------------------

# The reader with its schema test removed: a higher schema is read as any other.
_SCHEMA_TEST_REMOVED = (("if found > schema:", "if False:"),)


@pytest.mark.parametrize("form", ["single-object-record", "log-line"])
def test_higher_schema_twin(form, tmp_path, monkeypatch):
    copy = _record_io_copy(tmp_path / "copy", _SCHEMA_TEST_REMOVED)
    # The refusal's own test fails on the copy.
    monkeypatch.setattr(sys.modules[__name__], "_record_io", lambda: copy)
    (tmp_path / "refusal").mkdir()
    with pytest.raises(pytest.fail.Exception):
        test_higher_schema_refused_unknown_key_ignored(form, tmp_path / "refusal")
    # The copy reads the record of a higher schema.
    newer = {"schema": 2, "story": "61-1-sample-story"}
    if form == "single-object-record":
        path = tmp_path / "record.json"
        path.write_bytes(copy.encode_record(newer))
        assert copy.read(path, schema=1) == newer
    else:
        path = tmp_path / "log.jsonl"
        path.write_bytes(copy.encode_line(newer))
        assert copy.read_lines(path, schema=1) == [newer]


@pytest.mark.parametrize("form", ["single-object-record", "log-line"])
def test_higher_schema_names_release(form, tmp_path):
    record_io = _record_io()
    known = {"schema": 1, "story": "61-1-sample-story"}
    newer = {"schema": 3, "story": "61-1-sample-story"}
    if form == "single-object-record":
        path = tmp_path / "record.json"
        path.write_bytes(record_io.encode_record(newer))
        with pytest.raises(record_io.NewerSchemaError) as refusal:
            record_io.read(path, schema=1)
    else:
        path = tmp_path / "log.jsonl"
        path.write_bytes(record_io.encode_line(known) + record_io.encode_line(newer))
        with pytest.raises(record_io.NewerSchemaError) as refusal:
            record_io.read_lines(path, schema=1)
    message = str(refusal.value)
    assert str(path) in message, message
    assert "a newer UCG release wrote" in message, message
    assert "install that release or a later one" in message, message


# ---------------------------------------------------------------------------
# An append cut off part-way, and the append after it
# ---------------------------------------------------------------------------

_REAL_WRITE = os.write


def _cut_line(run: bytes, offset: int) -> bytes:
    """The cut-line entry naming `run`, the log's bytes from `offset` to the entry, encoded here."""
    entry = {"cut_line": {"length": len(run), "offset": offset, "sha256": hashlib.sha256(run).hexdigest()}, "schema": 1}
    return (json.dumps(entry, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _failing_writes(log: Path, keep):
    """An os.write whose first call on the log writes `keep(n)` of the n bytes it is given; its next fails as on a full disk."""
    calls = []

    def write(handle, data):
        if not (log.exists() and os.path.samestat(os.fstat(handle), os.stat(log))):
            return _REAL_WRITE(handle, data)
        calls.append(len(data))
        if len(calls) == 1:
            return _REAL_WRITE(handle, bytes(data[: keep(len(data))]))
        raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))

    return write


# Killed by a signal at its second write: the first wrote half of what it was given.
_KILLED_APPENDER = r"""
import os, signal, sys
sys.path.insert(0, sys.argv[1])
from lib import record_io

real_write = os.write
calls = []

def write(handle, data):
    calls.append(len(data))
    if len(calls) == 1:
        return real_write(handle, bytes(data[: len(data) // 2]))
    os.kill(os.getpid(), signal.SIGKILL)

os.write = write
record_io.append(sys.argv[2], {"schema": 1, "entry": "cut-off", "note": "sample " * 20})
"""

# Each case: how the first append is cut off (its first write keeps half of its line, or all of it but its line
# break, or the process is killed between its two writes), and how the next append's closing write is cut off in
# turn, if it is: after the `#` and line break that close the piece, or inside its cut-line entry.
_CUTS = {
    "second-write-fails-as-on-a-full-disk": ("half-of-the-line", None),
    "process-killed-between-the-two-writes": ("killed", None),
    "cut-leaves-all-of-the-line-but-its-line-break": ("all-of-the-line-but-its-line-break", None),
    "cut-of-the-logs-first-append": ("half-of-the-line", None),
    "closing-write-cut-after-its-line-break": ("half-of-the-line", "after-its-line-break"),
    "closing-write-cut-inside-its-cut-line-entry": ("half-of-the-line", "inside-its-cut-line-entry"),
    "all-but-the-line-break-then-closing-write-cut-after-its-line-break": (
        "all-of-the-line-but-its-line-break",
        "after-its-line-break",
    ),
    "all-but-the-line-break-then-closing-write-cut-inside-its-cut-line-entry": (
        "all-of-the-line-but-its-line-break",
        "inside-its-cut-line-entry",
    ),
}
# What a closing write puts after a piece that no line break ends.
_CUT_END = b"#\n"


@pytest.mark.parametrize("cut", list(_CUTS))
def test_append_after_a_cut_off_append(cut, tmp_path, monkeypatch, capsys):
    record_io = _record_io()
    first_cut, closing_cut = _CUTS[cut]
    log = tmp_path / "state-root" / "logs" / "sample.jsonl"
    log.parent.mkdir(parents=True)
    before = [] if cut == "cut-of-the-logs-first-append" else [{"schema": 1, "entry": n, "note": "sample"} for n in (1, 2)]
    for entry in before:
        record_io.append(log, entry)
    prefix = log.read_bytes() if before else b""
    # An append after a whole entry writes its own line alone.
    assert prefix == b"".join(record_io.encode_line(entry) for entry in before)
    start = len(prefix)
    cut_off = {"schema": 1, "entry": "cut-off", "note": "sample " * 20}
    if first_cut == "killed":
        done = subprocess.run(
            [sys.executable, "-I", "-c", _KILLED_APPENDER, str(_SCRIPTS), str(log)],
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert done.returncode == -signal.SIGKILL, done.stderr
    else:
        keep = (lambda n: n - 1) if first_cut == "all-of-the-line-but-its-line-break" else (lambda n: n // 2)
        with monkeypatch.context() as patch:
            patch.setattr(os, "write", _failing_writes(log, keep))
            with pytest.raises(OSError):
                record_io.append(log, cut_off)
    piece = log.read_bytes()[start:]
    assert piece and not piece.endswith(b"\n"), "the append was not cut off part-way"
    if first_cut == "all-of-the-line-but-its-line-break":
        assert piece == record_io.encode_line(cut_off)[:-1]
    run = piece + _CUT_END
    if closing_cut is not None:
        keep = (lambda n: len(_CUT_END)) if closing_cut == "after-its-line-break" else (lambda n: n // 2)
        with monkeypatch.context() as patch:
            patch.setattr(os, "write", _failing_writes(log, keep))
            with pytest.raises(OSError):
                record_io.append(log, {"schema": 1, "entry": "cut-off-in-its-closing-write"})
        closing = log.read_bytes()[start + len(piece) :]
        if closing_cut == "after-its-line-break":
            assert closing == _CUT_END
        else:
            whole = _CUT_END + _cut_line(run, start)
            assert len(_CUT_END) < len(closing) < len(whole) and whole.startswith(closing), closing
        # A read before the next append: every entry before the first cut, with a note; no append that raised.
        capsys.readouterr()
        assert record_io.read_lines(log, schema=1) == before
        noted = capsys.readouterr().err
        assert str(log) in noted and f"offset {start}" in noted, noted
        run = piece + closing + (b"" if closing.endswith(b"\n") else _CUT_END)
    later = {"schema": 1, "entry": "later", "note": "sample"}
    record_io.append(log, later)
    # Its closing write, a cut-line entry naming every piece at once, then its own line.
    assert log.read_bytes() == prefix + run + _cut_line(run, start) + record_io.encode_line(later)
    capsys.readouterr()
    entries = record_io.read_lines(log, schema=1)
    assert entries == [*before, later]
    assert not any("cut_line" in entry for entry in entries), "a cut-line entry was handed on"
    noted = capsys.readouterr().err
    assert str(log) in noted and f"offset {start}" in noted, noted


@pytest.mark.parametrize("value", ["sample", {"offset": 0, "length": 1, "sha256": "0" * 64}])
def test_caller_record_with_a_cut_line_key_refused(value, tmp_path):
    """A caller's record holding the append's own key is refused, so no log holds a line every later read refuses."""
    record_io = _record_io()
    log = tmp_path / "sample.jsonl"
    whole = [{"schema": 1, "entry": n, "note": "sample"} for n in (1, 3)]
    record_io.append(log, whole[0])
    before = log.read_bytes()
    reserved = {"schema": 1, "entry": "note", "cut_line": value}
    with pytest.raises(record_io.RecordError, match="cut_line"):
        record_io.encode_line(reserved)
    with pytest.raises(record_io.RecordError, match="cut_line"):
        record_io.append(log, reserved)
    assert log.read_bytes() == before, "the refused record reached the log"
    record_io.append(log, whole[1])
    assert record_io.read_lines(log, schema=1) == whole
    # A key that only holds the word inside a value, or deeper down, is the caller's own.
    record_io.append(log, {"schema": 1, "entry": "note", "note": "cut_line", "detail": {"cut_line": value}})
    assert len(record_io.read_lines(log, schema=1)) == 3


# ---------------------------------------------------------------------------
# What a reader leaves out, skips and refuses
# ---------------------------------------------------------------------------

_WHOLE = [{"schema": 1, "entry": n, "note": "sample"} for n in (1, 2)]
_TORN = b'{"schema":1,"entry":"cut-off","no'


def _cut_line_value(value) -> bytes:
    return (json.dumps({"cut_line": value, "schema": 1}, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _damaged_log(case: str, record_io) -> bytes:
    first, second = (record_io.encode_line(entry) for entry in _WHOLE)
    damage = _TORN + b"\n"
    if case == "a-last-piece-with-no-line-break-left-out":
        return first + second + _TORN
    if case == "a-last-line-with-a-line-break-left-out":
        return first + second + b'{"entry":"a line with no schema"}\n'
    if case == "a-line-not-whole-before-a-whole-entry-refused":
        return first + damage + second
    if case == "a-cut-line-entry-naming-other-bytes-refused":
        other = _cut_line(damage.replace(b"no", b"on"), len(first))
        return first + damage + other + second
    if case == "a-cut-line-entry-naming-bytes-from-inside-a-line-refused":
        offset = len(first) - 6
        return first + damage + _cut_line((first + damage)[offset:], offset) + second
    if case == "a-cut-line-entry-naming-nothing-it-can-read-refused":
        return first + damage + _cut_line_value("sample") + second
    if case == "a-cut-line-entry-with-no-sha256-refused":
        return first + damage + _cut_line_value({"offset": len(first), "length": len(damage)}) + second
    if case == "a-cut-line-entry-with-a-key-it-does-not-know-read":
        named = {"offset": len(first), "length": len(damage), "sha256": hashlib.sha256(damage).hexdigest()}
        return first + damage + _cut_line_value({**named, "reason": "sample"}) + second
    raise AssertionError(case)  # pragma: no cover - a table typo


# The copy of the reader that skips every line that is not a whole entry, and drops every cut-line entry unread.
_SKIPPING_READER = (
    (
        'raise RecordError(f"line {index + 1} is not a whole entry, and no cut-line entry right after it names it")',
        "index -= 1\n            continue",
    ),
    ("first = _named_run(entry, data, starts, index)", "first = index"),
)

_LEFT_OUT = ["a-last-piece-with-no-line-break-left-out", "a-last-line-with-a-line-break-left-out"]
_REFUSED = [
    "a-line-not-whole-before-a-whole-entry-refused",
    "a-cut-line-entry-naming-other-bytes-refused",
    "a-cut-line-entry-naming-bytes-from-inside-a-line-refused",
    "a-cut-line-entry-naming-nothing-it-can-read-refused",
    "a-cut-line-entry-with-no-sha256-refused",
]
# A key a later release adds to a cut-line entry is left unread, as in any record.
_SKIPPED = ["a-cut-line-entry-with-a-key-it-does-not-know-read"]


@pytest.mark.parametrize(
    "case", [*_LEFT_OUT, *_SKIPPED, *_REFUSED, *(f"seeded-skipping-reader-on-{refused}" for refused in _REFUSED)]
)
def test_cut_lines_read_and_damage_refused(case, tmp_path, capsys):
    record_io = _record_io()
    log = tmp_path / "sample.jsonl"
    seeded = case.startswith("seeded-skipping-reader-on-")
    layout = case[len("seeded-skipping-reader-on-") :] if seeded else case
    log.write_bytes(_damaged_log(layout, record_io))
    if case in _LEFT_OUT:
        capsys.readouterr()
        assert record_io.read_lines(log, schema=1) == _WHOLE
        noted = capsys.readouterr().err
        assert str(log) in noted, noted
        return
    if case in _SKIPPED:
        capsys.readouterr()
        assert record_io.read_lines(log, schema=1) == _WHOLE
        noted = capsys.readouterr().err
        assert str(log) in noted and f"offset {len(record_io.encode_line(_WHOLE[0]))}" in noted, noted
        return
    reader = _record_io_copy(tmp_path / "skipping-reader", _SKIPPING_READER) if seeded else record_io
    try:
        read = reader.read_lines(log, schema=1)
    except reader.RecordError:
        read = None
    if seeded:
        assert read is not None, "the check reported nothing on a reader that skips every line that is not whole"
    else:
        assert read is None, f"the damaged log was read: {read}"


# ---------------------------------------------------------------------------
# A log only the operator writes: lines nested too deep, and lines of white space past ASCII
# ---------------------------------------------------------------------------

# Deeper than Python's JSON reader goes on each version the kernel runs on: about 1,000 levels on 3.11, and on 3.14 and
# 3.15, on a C stack of 8 MiB, near 65,000.
_PAST_THE_READER = 200_000
_NOTE = b'{"schema": 1, "entry": "sample-note"}\n'


def _nested(depth: int) -> bytes:
    return b'{"schema": 1, "entry": "sample-note", "x": ' + b"[" * depth + b"]" * depth + b"}\n"


@pytest.mark.parametrize("reader", ["operator", "every-reader"])
def test_a_line_nested_past_what_json_reads_is_one_that_does_not_read(reader, tmp_path):
    """A line nested deeper than Python's JSON reader goes reads as a line that is not a whole entry: the step log's
    reading refuses it naming its line in the file, as the hooks' and every other log reader refuse it, with no
    RecursionError carried out."""
    record_io = _record_io()
    log = tmp_path / "step-log.jsonl"
    log.write_bytes(_NOTE + b"\n" + _nested(_PAST_THE_READER) + _NOTE)
    with pytest.raises(record_io.RecordError) as raised:
        summary_records.on_a_stack_of(8, lambda: record_io.read_lines(log, schema=1, operator=reader == "operator"))
    assert str(raised.value) == f"{log}: line 3 is not a whole entry, and no cut-line entry right after it names it"


def test_a_step_log_line_nested_past_a_fixed_depth_is_refused_naming_it(tmp_path):
    """A step-log entry nested 100 levels deep, the entry itself the first, is read, and one of 101 is refused naming
    its line in the file, like a number JSON does not carry, on every version: UCG writes a step-log entry back inside
    a record of its own, so one Python's JSON reader reads just short of where it stops would fail a later write. In
    any other log such an entry reads."""
    record_io = _record_io()
    log = tmp_path / "step-log.jsonl"
    log.write_bytes(_NOTE + b"\n" + _nested(99) + _NOTE)
    entries = record_io.read_lines(log, schema=1, operator=True)
    assert len(entries) == 3 and record_io.encode_line({"schema": 1, "entries": entries})
    for data in (_nested(100), _nested(900), b'{"schema": 1, "entry": "sample-note", "x": ' + b'{"y": [' * 50 + b"]}" * 50 + b"}\n"):
        log.write_bytes(_NOTE + b"\n" + data + _NOTE)
        with pytest.raises(record_io.RecordError) as raised:
            record_io.read_lines(log, schema=1, operator=True)
        assert str(raised.value) == (
            f"{log}: line 3 holds a value nested deeper than 100 levels, which UCG cannot write back as a line"
        )
    log.write_bytes(_NOTE + _nested(100) + _NOTE)
    assert len(record_io.read_lines(log, schema=1)) == 3


# A line of white space as the operator's editor or input method leaves it, in UTF-8.
_WHITE_SPACE_LINES = {
    "ideographic-spaces": "　　",
    "no-break-spaces": "   ",
    "an-em-space-and-a-tab": " \t",
    "a-next-line-character": "\u0085",
}


@pytest.mark.parametrize("white", list(_WHITE_SPACE_LINES))
def test_a_step_log_line_of_white_space_past_ascii_is_no_entry(white, tmp_path):
    """A step-log line that holds only white space, read as UTF-8 text, is no entry and is never refused, whatever
    white space it holds; a line whose bytes are not UTF-8 is read as bytes, where only ASCII white space is white
    space, and a no-break space in Latin-1 (byte 0xa0) is refused as a line that is not a whole entry."""
    record_io = _record_io()
    log = tmp_path / "step-log.jsonl"
    log.write_bytes(_NOTE + _WHITE_SPACE_LINES[white].encode("utf-8") + b"\n" + _NOTE)
    assert record_io.read_lines(log, schema=1, operator=True) == [json.loads(_NOTE)] * 2
    log.write_bytes(_NOTE + b"\xa0\xa0\n" + _NOTE)
    with pytest.raises(record_io.RecordError) as raised:
        record_io.read_lines(log, schema=1, operator=True)
    assert str(raised.value) == f"{log}: line 2 is not a whole entry, and no cut-line entry right after it names it"
