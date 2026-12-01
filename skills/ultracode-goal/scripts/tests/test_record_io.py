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
`schema` is higher than it knows and ignores a key it does not know.

The seeded segment-record and step-log lines under `assets/seeded/records/`
are read here through the same reader. The source scan for a log opened in a
truncating or rewriting mode outside the append helper keeps its patterns in
this file. Every test loads the module inside its own body, never at import
time.

Stdlib + pytest only.
"""

from __future__ import annotations

import ast
import fnmatch
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

import pytest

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
# them all at once.
_APPENDER = r"""
import os, sys
sys.path.insert(0, sys.argv[1])
from lib import record_io

log, index, size, start = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
record = {"schema": 1, "writer": index, "pad": chr(ord("a") + index) * size}
open(f"{start}.ready-{index}", "w").close()
os.close(os.open(start, os.O_RDONLY))
record_io.append(log, record)
"""


def _append_at_once(module_root: Path, log: Path, start: Path) -> None:
    os.mkfifo(start)
    writers = [
        subprocess.Popen(
            [sys.executable, "-I", "-c", _APPENDER, str(module_root), str(log), str(index), str(_LINE_PAD), str(start)],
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
        if record.get("pad") != chr(ord("a") + index) * _LINE_PAD:
            problems.append(f"line {number} holds another writer's bytes")
        writers.append(index)
    if sorted(writers) != list(range(_WRITERS)):
        problems.append(f"writers {sorted(writers)}")
    return problems


def _lockless_copy(tmp_path: Path) -> Path:
    """A copy of the module with the lock taken out, in a folder of its own."""
    root = tmp_path / "lockless"
    (root / "lib").mkdir(parents=True)
    source = _HELPER_FILE.read_text(encoding="utf-8")
    mutant = source.replace("fcntl.flock(lock, fcntl.LOCK_EX)", "None")
    assert mutant != source, "the mutant must actually take the lock out"
    (root / "lib" / "record_io.py").write_text(mutant, encoding="utf-8")
    return root


@pytest.mark.parametrize("appender", ["eight-processes-through-the-helper", "seeded-the-helper-without-its-lock"])
def test_locked_append_no_torn_lines(appender, tmp_path):
    record_io = _record_io()
    if appender == "eight-processes-through-the-helper":
        log = tmp_path / "state-root" / "logs" / "sample.jsonl"
        log.parent.mkdir(parents=True)
        _append_at_once(_SCRIPTS, log, tmp_path / "go")
        assert _torn(log) == []
        assert (log.parent / (log.name + ".lock")).exists(), "the lock is not a sibling lock file"
        assert record_io.read_lines(log, schema=1)[0]["schema"] == 1
        return
    # The check reports a torn log when the lock is gone: a few tries, since
    # interleaving is a race the lockless writers almost always lose at once.
    root = _lockless_copy(tmp_path)
    reports = []
    for attempt in range(3):
        log = tmp_path / f"attempt-{attempt}" / "sample.jsonl"
        log.parent.mkdir(parents=True)
        reports = _torn(_append_and_return(root, log, tmp_path / f"go-{attempt}"))
        if reports:
            break
    assert reports, "eight lockless writers left eight whole lines: the check cannot see a torn line"


def _append_and_return(module_root: Path, log: Path, go: Path) -> Path:
    _append_at_once(module_root, log, go)
    return log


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


@pytest.mark.parametrize("name", ["segment-record.jsonl", "step-log.jsonl"])
def test_seeded_records_parse(name):
    record_io = _record_io()
    path = _SEEDED_RECORDS / name
    assert path.is_file(), f"no seeded lines at {path}"
    data = path.read_bytes()
    assert not data.startswith(b"\xef\xbb\xbf") and b"\r" not in data and data.endswith(b"\n")
    records = record_io.read_lines(path, schema=1)
    assert len(records) >= 2
    for record in records:
        assert isinstance(record, dict) and record["schema"] == 1
    # Every file in the folder is a log the reader parses.
    for other in sorted(_SEEDED_RECORDS.iterdir()):
        assert other.suffix == ".jsonl", other
        assert record_io.read_lines(other, schema=1)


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
_OPENERS = {"open", "io.open", "builtins.open", "codecs.open"}
_JOINS = {"os.path.join", "posixpath.join", "join", "Path", "PurePath", "PosixPath", "PurePosixPath", "pathlib.Path"}
# Calls whose second argument is a destination the call writes over.
_REWRITES_TO = {"os.replace", "os.rename", "shutil.move", "shutil.copy", "shutil.copyfile", "shutil.copy2"}


def _dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return f"{_dotted(node.value)}.{node.attr}"
    return ""


def _constants(tree: ast.AST) -> dict[str, str]:
    seen: dict[str, set[str]] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        else:
            continue
        text = value.value if isinstance(value, ast.Constant) and isinstance(value.value, str) else _UNKNOWN
        for target in targets:
            if isinstance(target, ast.Name):
                seen.setdefault(target.id, set()).add(text)
    return {name: values.pop() for name, values in seen.items() if len(values) == 1 and _UNKNOWN not in values}


def _text(node: ast.AST, constants: dict[str, str]) -> str:
    if isinstance(node, ast.Constant):
        return node.value if isinstance(node.value, str) else _UNKNOWN
    if isinstance(node, ast.JoinedStr):
        return "".join(
            part.value if isinstance(part, ast.Constant) else _text(part.value, constants) for part in node.values
        )
    if isinstance(node, ast.Name):
        return constants.get(node.id, _UNKNOWN)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        return f"{_text(node.left, constants)}/{_text(node.right, constants)}"
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _text(node.left, constants) + _text(node.right, constants)
    if isinstance(node, ast.Call):
        name = _dotted(node.func)
        if name in _JOINS or name.endswith(".joinpath"):
            parts = [_text(arg, constants) for arg in node.args]
            if name.endswith(".joinpath"):
                parts.insert(0, _text(node.func.value, constants))
            return "/".join(parts)
        if name in {"str", "os.fspath"} and node.args:
            return _text(node.args[0], constants)
    return _UNKNOWN


def _names_a_log(node: ast.AST, constants: dict[str, str], tainted: set[str]) -> bool:
    """True when an expression is a registry log path, or a record path from the resolver."""
    components = [part for part in _text(node, constants).split("/") if part]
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


def _tainted_names(tree: ast.AST, constants: dict[str, str]) -> set[str]:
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
            if _names_a_log(value, constants, grown):
                grown |= {target.id for target in targets if isinstance(target, ast.Name)}
        if grown == tainted:
            return tainted
        tainted = grown


def _mode(call: ast.Call, position: int, constants: dict[str, str]) -> str | None:
    """The mode a call opens with: its literal, "?" when not a literal, None when left at "r"."""
    node = call.args[position] if len(call.args) > position else None
    for keyword in call.keywords:
        if keyword.arg == "mode":
            node = keyword.value
    if node is None:
        return None
    text = _text(node, constants)
    return "?" if _UNKNOWN in text else text


def _truncates(mode: str | None) -> bool:
    if mode is None:
        return False
    return mode == "?" or "w" in mode or ("+" in mode and "a" not in mode)


def _truncating_opens_in_text(source: str, name: str) -> list[str]:
    tree = ast.parse(source, filename=name)
    constants = _constants(tree)
    tainted = _tainted_names(tree, constants)
    findings = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        called = _dotted(node.func)
        method = node.func.attr if isinstance(node.func, ast.Attribute) else ""
        target, how = None, ""
        if called in _OPENERS and node.args:
            if _truncates(_mode(node, 1, constants)):
                target, how = node.args[0], "opens it to rewrite"
        elif called == "os.open" and len(node.args) >= 2:
            flags = ast.unparse(node.args[1])
            if "O_TRUNC" in flags or (re.search(r"O_WRONLY|O_RDWR", flags) and "O_APPEND" not in flags):
                target, how = node.args[0], "opens it without O_APPEND"
        elif called in {"os.truncate"} and node.args:
            target, how = node.args[0], "truncates it"
        elif called in _REWRITES_TO and len(node.args) >= 2:
            target, how = node.args[1], "writes over it"
        elif method == "open" and called not in _OPENERS and called != "os.open":
            if _truncates(_mode(node, 0, constants)):
                target, how = node.func.value, "opens it to rewrite"
        elif method in {"write_text", "write_bytes"}:
            target, how = node.func.value, "rewrites it"
        elif method in {"replace", "rename"} and len(node.args) == 1 and not node.keywords:
            target, how = node.args[0], "writes over it"
        if target is not None and _names_a_log(target, constants, tainted):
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
