"""Tests for `resolve_write.py`, the one writer of an operator's decisions, and for the step log it appends to.

- `test_step_log_entry_fields`: each write appends one entry with its kind, its
  time, the session of the handoff slot, each record written with its sha256,
  and the answer as given, and changes no other file.
- `test_unmatched_record_ignored`: a record no step-log entry names counts for
  nothing where it is read, as does one whose entry was never written.
- `test_entries_listed_at_launch_and_epic_close`: the next segment launch and
  the close of an Epic list the entries written since the last pin, each answer
  as given, and neither asks for a confirmation.
- `test_matches_seeded_shape`: an entry reads by the reader of the seeded lines.
- `test_single_writer_of_decision_records`: no other shipped code writes a
  step-log entry, a tip ruling or a queue answer, and each seeded copy that
  does is reported.
- `test_step_log_lines_never_rewritten`: the earlier bytes of the step log stand
  after every later write.
- `test_red_close_written_and_honoured`: the RED close of `/ucg-resolve` is an
  entry that names the RED's id, written through the guard, and neither the
  override `/ucg-resolve` re-applies nor the next preflight's scan raises that
  RED again; a close of an integrity RED, one of another form and a second
  close of one RED are refused, and write nothing.
- `test_grant_entry_and_pending_stops`: the grant of more rounds, one step-log
  entry that names the story and the sha256 of the stop's story-start entry, and
  the pending limit stops as the script lists them, over real story starts; after
  the grant the story's next start counts from 0.
- `test_grant_and_close_entries_refused`, `test_grant_and_close_entries_twin` and
  `test_grant_and_close_entries_name_exits`: each grant and each close with nothing
  behind it exits 1 and writes nothing, is written once the check it falls to is
  taken out of a copy of the scripts, and names what it found and its way out.
- Beside those three steps: a close written while its sidecar is open and where
  that is looked for, the answer forms, the records that do not read, the
  listing's options and its handoff slot, and the kinds taken from the vocabulary.
- Beside those: a line the operator added by hand with no line feed stays an
  entry of its own, a piece an append cut off is named by the next write, before
  its step reads the log, and read past by the listing, a pipe in the log's place
  refuses each step, the operator's own bad line is refused, the order of a write's acts and the locks
  it holds over them, each refusal of the script, and what it says where the
  entry stands although the call failed.

Each write here runs on a copy of the scripts that gains a few invented steps
beside those the shipped script holds. Each call goes through the guard a segment
launch armed, below a process named `claude` the test starts (`launched_run.py`).
Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import textwrap
from datetime import datetime, timezone
from pathlib import Path
from typing import NamedTuple

import pytest

from launched_run import (
    _KERNEL_FLAGS,
    _OTHER_SESSION,
    _Pinned,
    _SCRIPTS,
    _append,
    _changed_files,
    _copy_of_scripts,
    _git_helper,
    _records,
    _stand_in,
    _time_in,
)

_WRITER = "resolve_write.py"
_SEEDED = _SCRIPTS.parent / "assets" / "seeded" / "records" / "step-log.jsonl"
# The line that opens the table of the shipped script, and what a copy holds there, ahead of the shipped steps: an invented
# step that writes two records and takes any answer but one, one that writes none, one that refuses while the launch lock
# is held, one that tells each file opened after it, three that return what no line of a log can hold, and two that leave
# the call with a standard output that takes nothing.
_TABLE = "STEPS: dict[str, Callable[[Call], Step]] = {"
_SAMPLE_TABLE = '''\
def _sample_step(call: Call) -> Step:
    """An invented step: it takes any answer but `sample-other`, and writes a ruling and a queue answer."""
    if call.answer.strip() == "sample-other":
        raise AnswerRefused("the sample step takes sample-keep")
    common = {"schema": 1, "written_at": record_io.utc_time()}
    ruling = {**common, "entry": "sample-ruling", "words": call.answer}
    item = {**common, "entry": "sample-item", "asked_by": call.session_id}
    logs = [ucg_records.record_path(kind, call.common_dir) for kind in ("tip-rulings", "queue")]
    # A step sets none of the writer's own keys: the writer's stand.
    own = ("schema", "entry", "written_at", "session_id", "records", "answer")
    fields = {"story": "61-1-sample-story", **dict.fromkeys(own, "named-by-the-step")}
    return Step(fields, [Record(log, entry) for log, entry in zip(logs, (ruling, item))])


def _sample_held_step(call: Call) -> Step:
    """An invented step that a state of the repository holds: the launch lock no other call has."""
    import fcntl

    with open(ucg_records.state_root(call.common_dir) / "launch.lock", encoding="utf-8") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise WriteRefused("this call holds the launch lock") from None
    return Step({}, [])


def _sample_told_step(call: Call) -> Step:
    """The sample step, after which each open of a log under the state root is told in the file the answer names: the log,
    whether it is opened to write, and which locks no other holder could take then, the launch lock and the log's own."""
    import fcntl

    root, telling = ucg_records.state_root(call.common_dir), []
    told = os.open(call.answer, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)

    def held(lock: Path) -> bool:
        with open(lock, encoding="utf-8") as other:
            try:
                fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
        return False

    def tell(event: str, args: tuple) -> None:
        if event != "open" or telling or not isinstance(args[0], (str, Path)):
            return
        log = Path(args[0])
        if root not in log.parents or log.suffix != ".jsonl":
            return
        telling.append(log)
        locks = [name for name, lock in (("launch", root / "launch.lock"), ("its own", Path(f"{log}.lock"))) if held(lock)]
        act = "write" if args[2] & (os.O_WRONLY | os.O_RDWR) else "read"
        os.write(told, (json.dumps([log.relative_to(root).as_posix(), act, locks]) + "\\n").encode("utf-8"))
        telling.clear()

    step = _sample_step(call)
    sys.addaudithook(tell)
    return step


def _sample_unwritable(call: Call, *, record: bool) -> Step:
    """The sample step with a key no line a writer gives a log holds, in its last record or in the entry's own fields."""
    fields, records = _sample_step(call)
    (records[-1].entry if record else fields)["cut_line"] = "sample"
    return Step(fields, records)


def _sample_unprinted(call: Call, *, device: bool) -> Step:
    """The sample step, after which standard output takes nothing: a full device, or a pipe nobody reads."""
    if device:
        end = os.open("/dev/full", os.O_WRONLY)
    else:
        other, end = os.pipe()
        os.close(other)
    os.dup2(end, 1)
    return _sample_step(call)


STEPS: dict[str, Callable[[Call], Step]] = {
    "sample-step": _sample_step,
    "sample-full-output": lambda call: _sample_unprinted(call, device=True),
    "sample-broken-output": lambda call: _sample_unprinted(call, device=False),
    "sample-nan-entry": lambda call: Step({"rounds": float("nan")}, []),
    "sample-bare-step": lambda call: Step({}, []),
    "sample-held-step": _sample_held_step,
    "sample-told-step": _sample_told_step,
    "sample-unwritable-entry": lambda call: _sample_unwritable(call, record=False),
    "sample-unwritable-record": lambda call: _sample_unwritable(call, record=True),
'''


def _library():
    """The record library and the launch library, loaded inside a test's body."""
    _records()
    from lib import launch_steps, record_io

    return launch_steps, record_io


def _with_steps(root: Path, old: str = "", new: str = "") -> Path:
    """A copy of the scripts under `root` whose writer holds the invented steps beside its own, and the lines `new` in the
    place of its line `old`, both written without the indentation that line has."""
    scripts = _copy_of_scripts(root / "sample-skill-root")
    script = scripts / _WRITER
    source = script.read_text(encoding="utf-8")
    assert source.count(_TABLE) == 1, "the shipped script no longer opens its table of steps on that line"
    source = source.replace(_TABLE, _SAMPLE_TABLE)
    if old:
        [line] = [line for line in source.splitlines(keepends=True) if line.lstrip(" ") == old]
        source = source.replace(line, textwrap.indent(new, line[: -len(old)]))
    script.write_text(source, encoding="utf-8")
    return scripts


def _answer_file(pinned: _Pinned, answer: str | bytes) -> Path:
    """A file that holds `answer`, in a run folder, as the Write tool leaves one."""
    folder = pinned.repo / "_bmad-output" / "ultracode-goal" / "sample-run"
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / f".resolve-answer-{len(list(folder.iterdir()))}.txt"
    file.write_bytes(answer if isinstance(answer, bytes) else answer.encode("utf-8"))
    return file


def _write(pinned: _Pinned, answer: str | bytes = "sample-keep\n", *, kind: str = "sample-step", **changed) -> str:
    """The shell text of one write of `kind`, its answer file made first."""
    words = [str(pinned.script.with_name(_WRITER)), "--kind", kind, "--answer-file", str(_answer_file(pinned, answer))]
    return pinned.call(words, **changed)


def _log(pinned: _Pinned) -> Path:
    return pinned.state_root / "resolve" / "step-log.jsonl"


def _entries(path: Path) -> list[dict]:
    """Every line of the log at `path` that holds an object, in order."""
    return [json.loads(line) for line in path.read_text(encoding="utf-8").split("\n") if line.strip()] if path.exists() else []


def _by_hand(pinned: _Pinned, text: str) -> None:
    """Add `text` to the step log as it stands, as the operator does in a terminal."""
    _log(pinned).parent.mkdir(exist_ok=True)
    with open(_log(pinned), "a", encoding="utf-8") as log:
        log.write(text)


def _declaration(second: int) -> dict:
    return {"schema": 1, "entry": "boundary-declaration", "written_at": f"2026-01-02T03:04:{second:02d}Z"}


# ---------------------------------------------------------------------------
# The entry of a write
# ---------------------------------------------------------------------------

# What a step that trims or normalises a text takes away, or puts something else in the place of, a kind each.
_TAKEN = {
    "spaces": "  ",
    "tabs": "\t\t",
    "line-feeds": "\n\n",
    "carriage-returns": "\r\n\r",
    "form-feeds": "\f\v",
    "wide-spaces": "\u00a0\u3000",
    "a-byte-order-mark": "\ufeff",
    "a-zero-width-space": "\u200b",
    "control-characters": "\x00\x1b\x7f",
    "a-letter-in-a-compatibility-form": "\ufb01",
}
# Each kind stands alone at the start of one answer and at the end of another: beside another kind, one that is not taken
# away would hide one that is.
_ANSWERS = {
    "one-line": "sample-keep\n",
    "several-lines": 'Keep it.\r\n\n  "quoted", a \\ and a\ttab\n',
    "beyond-ascii-with-no-line-end": "garder: \u00e9 e\u0301 \u2028 \u5b57",
    **{f"{kind}-at-its-start": f"{taken}sample words" for kind, taken in _TAKEN.items()},
    **{f"{kind}-at-its-end": f"sample words{taken}" for kind, taken in _TAKEN.items()},
}


@pytest.mark.parametrize("case", list(_ANSWERS))
def test_step_log_entry_fields(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path, _with_steps(tmp_path))
    call = _write(pinned, _ANSWERS[case])
    before, files = datetime.now(timezone.utc), pinned.files()
    done = pinned.launched(call).done
    [entry] = _entries(_log(pinned))
    assert json.loads(done.stdout) == {"entry": entry, "step_log": str(_log(pinned))} and done.stderr == ""
    logs = [pinned.state_root / "tip" / "rulings.jsonl", pinned.state_root / "queue" / "items.jsonl"]
    assert entry == {
        "schema": 1,
        "entry": "sample-step",
        "written_at": _time_in(entry, before),
        "session_id": _stand_in().SESSION_ID,
        "records": [
            {"record": str(log.relative_to(pinned.state_root)), "sha256": hashlib.sha256(log.read_bytes()).hexdigest()} for log in logs
        ],
        "answer": _ANSWERS[case],
        "story": "61-1-sample-story",
    }
    # The step got the answer as given, and the slot's session.
    [ruling], [item] = map(_entries, logs)
    assert (ruling["entry"], ruling["words"]) == ("sample-ruling", _ANSWERS[case])
    assert (item["entry"], item["asked_by"]) == ("sample-item", _stand_in().SESSION_ID)
    made = [path for log in (*logs, _log(pinned)) for path in (str(log), f"{log}.lock")]
    folders = [str(pinned.state_root / name) for name in ("queue", "resolve")]
    assert _changed_files(files, pinned.files(), pinned) == sorted([*made, *folders])
    # A later write of another session and kind appends one entry more, which names no record where it wrote none.
    pinned.launched(_write(pinned, kind="sample-bare-step", session_id=_OTHER_SESSION))
    held, later = _entries(_log(pinned))
    assert held == entry
    told = {"session_id": _OTHER_SESSION, "records": [], "answer": "sample-keep\n"}
    assert later == {"schema": 1, "entry": "sample-bare-step", "written_at": _time_in(later, before), **told}


def test_the_order_of_a_write_and_the_locks_over_it(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path, _with_steps(tmp_path))
    _by_hand(pinned, json.dumps(_declaration(5)))
    told = tmp_path / "sample-told"
    pinned.launched(_write(pinned, str(told), kind="sample-told-step"))
    acts = [json.loads(line) for line in told.read_text(encoding="utf-8").splitlines()]
    log, both = "resolve/step-log.jsonl", ["launch", "its own"]
    assert [act for at, act in enumerate(acts) if act != acts[at - 1] or at == 0] == [
        # The log's end is closed, then each record appended, then the entry: each under the launch lock and its log's own.
        [log, "write", both],
        [log, "read", both],
        ["tip/rulings.jsonl", "write", both],
        ["queue/items.jsonl", "write", both],
        [log, "write", both],
        [log, "read", both],
        # The records are read back before the launch lock goes.
        [log, "read", ["launch"]],
    ]
    assert [entry["entry"] for entry in _entries(_log(pinned))] == ["boundary-declaration", "sample-told-step"]


# What a call that gave the answer by other means than a file would hold, each refused by the guard before the script runs.
_OTHER_MEANS = {"a-redirection": " < {file}", "a-pipe": " | cat", "a-heredoc": " <<'END'\nsample-keep\nEND", "a-line-break": "\nsample-keep"}


@pytest.mark.parametrize("means", ["the-file-alone", *_OTHER_MEANS])
def test_the_guard_lets_the_answer_through_in_its_file_alone(means, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path, _with_steps(tmp_path))
    file = str(_answer_file(pinned, "sample-keep\n"))
    words = [str(pinned.script.with_name(_WRITER)), "--kind", _KIND, "--answer-file", file]
    command = pinned.command(words) + _OTHER_MEANS.get(means, "").format(file=file)
    done = pinned.session(pinned.guard(words, tool_input={"command": command})).done
    if means == "the-file-alone":
        assert (done.returncode, done.stdout) == (0, "")
        return
    assert json.loads(done.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_matches_seeded_shape(launch_repository, tmp_path):
    _, record_io = _library()
    pinned = _Pinned(launch_repository, tmp_path, _with_steps(tmp_path))
    pinned.launched(_write(pinned))
    [line] = _log(pinned).read_bytes().splitlines(keepends=True)
    seeded = _SEEDED.read_bytes()
    both = tmp_path / "sample-step-log.jsonl"
    both.write_bytes(seeded + line)
    *shapes, entry = record_io.read_lines(both, schema=1)
    assert shapes == record_io.read_lines(_SEEDED, schema=1) and len(shapes) >= 2
    assert entry == json.loads(line) and entry["answer"] == "sample-keep\n"
    # Each key every seeded line holds, and the time those that carry one write.
    shared = set.intersection(*map(set, shapes))
    assert shared == {"schema", "entry"} and all(type(entry[key]) is type(shape[key]) for key in shared for shape in shapes)
    times = [shape["written_at"] for shape in [*shapes, entry] if "written_at" in shape]
    assert len(times) >= 2 and all(datetime.strptime(time, record_io.UTC_FORMAT) for time in times)
    # No seeded line is of a kind that nothing writes.
    assert "decision" not in {shape["entry"] for shape in shapes}


# ---------------------------------------------------------------------------
# A record no entry names
# ---------------------------------------------------------------------------

_RULING = {"schema": 1, "entry": "sample-ruling", "words": "sample words"}
_OTHER_RULING = {"schema": 1, "entry": "sample-ruling", "words": "other sample words"}


def _digest(entry: dict) -> str:
    line = json.dumps(entry, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    return hashlib.sha256(line.encode("utf-8")).hexdigest()


def _named(entry: dict, record: str = "tip/rulings.jsonl") -> dict:
    return {"record": record, "sha256": _digest(entry)}


# What the entries of the step log hold under `records`, None where there is no step log, and which of the two rulings
# the tip rulings hold then count.
_NAMED = {
    "each-named-by-an-entry-of-its-own": ([[_named(_RULING)], [_named(_OTHER_RULING)]], [_RULING, _OTHER_RULING]),
    "both-named-by-one-entry": ([[_named(_OTHER_RULING), _named(_RULING)]], [_RULING, _OTHER_RULING]),
    "one-named": ([[_named(_OTHER_RULING)]], [_OTHER_RULING]),
    "one-named-with-a-key-of-a-later-release": ([[{**_named(_OTHER_RULING), "sample": "words"}]], [_OTHER_RULING]),
    "one-named-beside-a-record-of-another-log": ([[_named(_RULING, "queue/items.jsonl"), _named(_RULING)]], [_RULING]),
    "no-step-log": (None, []),
    "an-entry-that-names-none": ([[]], []),
    "an-entry-that-names-a-like-record-of-another-log": ([[_named(_RULING, "queue/items.jsonl")]], []),
    "an-entry-that-names-another-record": ([[_named({**_RULING, "words": "never written"})]], []),
    "an-entry-whose-records-are-no-list": ([_named(_RULING)], []),
    "an-entry-whose-records-are-a-text": ([_digest(_RULING)], []),
    "an-entry-whose-records-are-a-number": ([7], []),
    "an-entry-whose-records-are-hashes-alone": ([[_digest(_RULING), _digest(_OTHER_RULING)]], []),
    "an-entry-whose-record-names-no-log": ([[{"sha256": _digest(_RULING)}]], []),
}


def _repository(tmp_path: Path, monkeypatch) -> Path:
    """The git common dir of a repository no launch pinned, its state root below `tmp_path`."""
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "state"))
    repo = _git_helper().init(tmp_path / "repository")
    return Path(os.path.realpath(repo / ".git"))


_OTHERS = ["entries-of-other-kinds", "an-entry-of-no-records-key", "a-step-log-that-does-not-read", "an-entry-never-written"]


@pytest.mark.parametrize("case", [*_NAMED, *_OTHERS])
def test_unmatched_record_ignored(case, request, tmp_path, monkeypatch):
    if case == "an-entry-never-written":
        # The disk is full, say, once the records are written: the write is refused, and its records count for nothing.
        full = tmp_path / "sample-full"
        refuses = f"if os.path.exists({str(full)!r}):\n    raise OSError('sample words')\n{_APPENDS_THE_ENTRY}"
        pinned = _Pinned(request.getfixturevalue("launch_repository"), tmp_path, _with_steps(tmp_path, _APPENDS_THE_ENTRY, refuses))
        monkeypatch.setenv("ULTRACODE_STATE_ROOT", launch_base(pinned))
        launch_steps, _ = _library()
        common_dir, rulings = Path(os.path.realpath(pinned.repo / ".git")), pinned.state_root / "tip" / "rulings.jsonl"
        full.write_text("", encoding="utf-8")
        done = pinned.session(_write(pinned, "sample-first\n")).done
        assert (done.returncode, done.stdout) == (1, "") and "sample words" in done.stderr and "recorded no decision" in done.stderr
        assert [held["words"] for held in _entries(rulings)] == ["sample-first\n"] and not _log(pinned).exists()
        assert launch_steps.attested(common_dir, rulings, _entries(rulings)) == []
        full.unlink()
        pinned.launched(_write(pinned, "sample-second\n"))
        assert [held["words"] for held in launch_steps.attested(common_dir, rulings, _entries(rulings))] == ["sample-second\n"]
        return
    launch_steps, record_io = _library()
    common_dir = _repository(tmp_path, monkeypatch)
    rulings, log = (_records().record_path(kind, common_dir) for kind in ("tip-rulings", "step-log"))
    for ruling in (_RULING, _OTHER_RULING):
        _append(rulings, ruling)
    held = record_io.read_lines(rulings, schema=1)
    assert held == [_RULING, _OTHER_RULING]
    if case == "a-step-log-that-does-not-read":
        _append(log, {"entry": "sample-step", "records": [_named(_RULING)]})
        with open(log, "a", encoding="utf-8") as lines:
            lines.write("no entry\n")
        with pytest.raises(record_io.RecordError, match="line 2 .*mend or remove that line"):
            launch_steps.attested(common_dir, rulings, held)
        return
    if case == "entries-of-other-kinds":
        # A kind a launch consumes, which the operator adds by hand, and one no step is of: the entry's kind is not read.
        for kind, ruling in (("boundary-declaration", _RULING), ("sample-kind-of-no-step", _OTHER_RULING)):
            _append(log, {"entry": kind, "records": [_named(ruling)]})
        expected = [_RULING, _OTHER_RULING]
    elif case == "an-entry-of-no-records-key":
        _append(log, {"entry": "sample-step", "sha256": _digest(_RULING)})
        expected = []
    else:
        entries, expected = _NAMED[case]
        for records in entries or ():
            _append(log, {"entry": "sample-step", "records": records})
    assert launch_steps.attested(common_dir, rulings, held) == expected


def launch_base(pinned: _Pinned) -> str:
    """The base of the state roots of the fixture's repository."""
    return pinned.fixture.env["ULTRACODE_STATE_ROOT"]


_NAMES_THEM = "entry[launch_steps.RECORDS_KEY] = named\n"


def _stands(done: subprocess.CompletedProcess, pinned: _Pinned, *words: str, records: tuple = ("tip/rulings.jsonl", "queue/items.jsonl")):
    """The check that the call `done` failed with its entry in the step log and said so: in one line that names the log and
    that of each of `records`, holds `words`, and has nobody make the call again."""
    assert (done.returncode, done.stdout) == (1, ""), done.stderr
    [line] = done.stderr.splitlines()
    assert line.startswith(f"UltraCode-Goal: resolve_write.py wrote the entry of this decision to the step log {_log(pinned)}")
    assert [record for record in records if str(pinned.state_root / record) not in line] == []
    assert [word for word in words if word not in line] == []
    assert "Do not make the same call again: it would record the decision twice." in line
    assert "recorded no decision" not in line and line.count("the same call again") == 1


def test_a_write_its_entry_does_not_name_is_refused(launch_repository, tmp_path):
    # The writer reads its own records back by the rule their readers keep.
    pinned = _Pinned(launch_repository, tmp_path, _with_steps(tmp_path, _NAMES_THEM, _NAMES_THEM.replace("= named", "= named[1:]")))
    done = pinned.session(_write(pinned)).done
    _stands(done, pinned, f"names no record written to {pinned.state_root / 'tip' / 'rulings.jsonl'}, which counts for nothing without that")
    assert f"names no record written to {pinned.state_root / 'queue' / 'items.jsonl'}" not in done.stderr
    assert [entry["entry"] for entry in _entries(_log(pinned))] == ["sample-step"]
    # A step that writes no record has none to name.
    pinned.launched(_write(pinned, kind="sample-bare-step"))


_APPENDS_THE_ENTRY = "record_io.append(log, entry, operator=True)\n"
# What becomes of the step log right after the entry is appended, and what the read-back then says of it.
_NO_READ_BACK = {
    "a-line-that-does-not-read": (
        "log.write_bytes(log.read_bytes() + b'no entry\\n')",
        ("line 2 is not a whole entry", "mend or remove that line, outside the session. Do not"),
    ),
    "a-line-a-newer-release-wrote": (
        "log.write_bytes(log.read_bytes() + b'{\"schema\":2}\\n')",
        ("a newer UCG release wrote this record",),
    ),
    "a-log-that-cannot-be-opened": ("log.rename(log.with_name('sample-log')); log.mkdir()", ("Is a directory",)),
}


@pytest.mark.parametrize("case", list(_NO_READ_BACK))
def test_a_write_that_cannot_be_read_back_says_what_stands(case, launch_repository, tmp_path):
    change, words = _NO_READ_BACK[case]
    scripts = _with_steps(tmp_path, _APPENDS_THE_ENTRY, f"{_APPENDS_THE_ENTRY}{change}\n")
    pinned = _Pinned(launch_repository, tmp_path, scripts)
    _stands(pinned.session(_write(pinned)).done, pinned, *words)
    held = _log(pinned).with_name("sample-log") if case == "a-log-that-cannot-be-opened" else _log(pinned)
    entry = json.loads(held.read_bytes().splitlines()[0])
    rulings = pinned.state_root / "tip" / "rulings.jsonl"
    assert entry["answer"] == "sample-keep\n" and entry["records"][0]["sha256"] == hashlib.sha256(rulings.read_bytes()).hexdigest()


# The disk is full, say, once `kept` bytes of the entry's line are written.
_FULL_DISK = """\
data = record_io.encode_line(entry)
with open(log, "ab") as out:
    out.write(data[:len(data) + {kept}])
raise OSError("sample words")
"""


@pytest.mark.parametrize("case", ["all-but-its-line-feed", "all-but-its-last-two-bytes"])
def test_an_entry_cut_off_stands_where_it_is_whole(case, launch_repository, tmp_path, monkeypatch):
    whole = case == "all-but-its-line-feed"
    scripts = _with_steps(tmp_path, _APPENDS_THE_ENTRY, _FULL_DISK.format(kept=-1 if whole else -2))
    pinned = _Pinned(launch_repository, tmp_path, scripts)
    done = pinned.session(_write(pinned, kind="sample-bare-step")).done
    if not whole:
        # A piece is no entry: the same call made again records the decision, here by the shipped script's own append.
        assert (done.returncode, done.stdout) == (1, "") and "recorded no decision: sample words. " in done.stderr
        piece = _log(pinned).read_bytes()
        writer = scripts / _WRITER
        held = _FULL_DISK.format(kept=-2)
        source = writer.read_text(encoding="utf-8")
        assert source.count(textwrap.indent(held, " " * 8)) == 1
        writer.write_text(source.replace(textwrap.indent(held, " " * 8), " " * 8 + _APPENDS_THE_ENTRY), encoding="utf-8")
        pinned.launched(_write(pinned, kind="sample-bare-step"))
        first, _named_piece, entry = _log(pinned).read_bytes().splitlines(keepends=True)
        assert first == piece + b"#\n" and json.loads(entry)["answer"] == "sample-keep\n"
        return
    _stands(done, pinned, "sample words", records=())
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", launch_base(pinned))
    launch_steps, _ = _library()
    common_dir = Path(os.path.realpath(pinned.repo / ".git"))
    assert [entry["answer"] for entry in launch_steps.step_log_entries(common_dir)] == ["sample-keep\n"]


@pytest.mark.parametrize("kind", ["sample-full-output", "sample-broken-output"])
def test_a_decision_that_cannot_be_printed_stands(kind, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path, _with_steps(tmp_path))
    _stands(pinned.session(_write(pinned, kind=kind)).done, pinned, "could not print it: ", records=())


# ---------------------------------------------------------------------------
# Where the entries are listed
# ---------------------------------------------------------------------------


def _launches(pinned: _Pinned, *more: str) -> dict:
    """What the next segment launch, with the options `more`, printed, made with nothing on its standard input to answer a
    question with. It has no word of its own beside that: not on stderr, and no request to confirm an entry in what it
    printed."""
    script = pinned.script.with_name("preflight_check.py")
    done = pinned.fixture.run(script=script, kernel_form=True, stdin=subprocess.DEVNULL, args=more)
    assert (done.returncode, done.stderr) == (0, "") and _asks_to_confirm(done.stdout) == []
    return json.loads(done.stdout)["launch"]


_STEP_LOG_WORDS = re.compile(r"step[-_ ]log", re.IGNORECASE)
_CONFIRM_WORDS = re.compile(r"\bconfirm|\bapprov|\backnowledg|\baccepts? each\b", re.IGNORECASE)


def _asks_to_confirm(text: str) -> list[str]:
    """The sentences of `text` on the step log that have anyone confirm anything."""
    sentences = re.split(r"(?<=[.!?])\s+|\n\s*\n", text)
    return [sentence for sentence in sentences if _STEP_LOG_WORDS.search(sentence) and _CONFIRM_WORDS.search(sentence)]


_LISTED = ["at-a-launch", "at-epic-close", "at-epic-close-after-a-later-pin"]
_LISTED_AS_GIVEN = ["each-kind-of-answer-at-a-launch", "each-kind-of-answer-at-epic-close"]


@pytest.mark.parametrize("case", [*_LISTED, *_LISTED_AS_GIVEN, "with-no-confirmation"])
def test_entries_listed_at_launch_and_epic_close(case, request, tmp_path):
    if case == "with-no-confirmation":
        stages = [_SCRIPTS.parent / "SKILL.md", *sorted((_SCRIPTS.parent / "references").glob("*.md"))]
        texts = [stage.read_text(encoding="utf-8") for stage in stages]
        assert sum(len(_STEP_LOG_WORDS.findall(text)) for text in texts) >= 5
        assert (_SCRIPTS / _WRITER).is_file() and [found for text in texts for found in _asks_to_confirm(text)] == []
        assert _asks_to_confirm(f"{texts[1]}\n\nAsk the operator to confirm each step-log entry the launch prints.\n")
        return
    scripts, fixture = _with_steps(tmp_path), request.getfixturevalue("launch_repository")
    if case == "each-kind-of-answer-at-a-launch":
        pinned = _Pinned(fixture, tmp_path, scripts)
        pinned.launched(*(_write(pinned, answer, kind=_BARE) for answer in _ANSWERS.values()))
        _by_hand(pinned, json.dumps(_declaration(5)) + "\n")
        *listed, _ = _launches(pinned)["step_log_listing"]["entries"]
        assert [entry["answer"] for entry in listed] == list(_ANSWERS.values())
        return
    if case == "at-a-launch":
        pinned = _Pinned(fixture, tmp_path, scripts)
        pinned.launched(_write(pinned, "sample-first\n"))
        _by_hand(pinned, json.dumps(_declaration(5)) + "\n")
        pinned.launched(_write(pinned, "sample-second\n", kind="sample-bare-step"))
        launch = _launches(pinned)
        assert launch["segment"] != pinned.segment
        since = launch["step_log_listing"]["entries"]
        assert since == _entries(_log(pinned)) and since[1] == _declaration(5)
        assert [since[0]["answer"], since[2]["answer"]] == ["sample-first\n", "sample-second\n"]
        # The launch after that lists what was written since, and no entry twice.
        pinned.launched(_write(pinned, "sample-third\n"))
        _by_hand(pinned, json.dumps(_declaration(6)) + "\n")
        later = _launches(pinned)["step_log_listing"]["entries"]
        assert later == _entries(_log(pinned))[3:] and [entry.get("answer") for entry in later] == ["sample-third\n", None]
        return
    from test_epic_close import _Closable, _close_told

    pinned = _Closable(fixture, tmp_path, scripts)
    if case == "each-kind-of-answer-at-epic-close":
        pinned.launched(*(_write(pinned, answer, kind=_BARE) for answer in _ANSWERS.values()))
        [_, told], done = pinned.tried(pinned.call(), pinned.close())
        assert [entry["answer"] for entry in _close_told(told, done, True)["step_log_entries"]] == list(_ANSWERS.values())
        return
    pinned.launched(_write(pinned, "sample-first\n"))
    if case == "at-epic-close-after-a-later-pin":
        _by_hand(pinned, json.dumps(_declaration(5)) + "\n")
        _launches(pinned)
        pinned.launched(_write(pinned, "sample-second\n"), _write(pinned, "sample-third\n", kind="sample-bare-step"))
    [_, told], done = pinned.tried(pinned.call(), pinned.close())
    listed = _close_told(told, done, True)["step_log_entries"]
    expected = ["sample-first\n"] if case == "at-epic-close" else ["sample-second\n", "sample-third\n"]
    assert [entry["answer"] for entry in listed] == expected and listed == _entries(_log(pinned))[-len(expected) :]


# ---------------------------------------------------------------------------
# The log's end, where the operator or a cut-off append left it
# ---------------------------------------------------------------------------

_FIRST_LINE = b'{"answer":"sample","entry":"sample-step","schema":1}\n'
_BY_HAND = b'{"schema": 1, "entry": "boundary-declaration", "written_at": "2026-01-02T03:04:05Z"}'
_PIECE = b'{"answer":"caf\xc3'
_NEW = {"schema": 1, "entry": "sample-step", "answer": "sample-new"}


def _cut(read: bytes, run: bytes) -> bytes:
    """The line of the cut-line entry naming `run`, which starts where `read` ends."""
    named = {"offset": len(read), "length": len(run), "sha256": hashlib.sha256(run).hexdigest()}
    return json.dumps({"cut_line": named, "schema": 1}, sort_keys=True, separators=(",", ":")).encode("utf-8") + b"\n"


# The bytes of a step log before a write, and what the write puts before its own line. The offsets of a cut-line entry
# are those of the bytes the log is read in, which leave out each line of white space.
_ENDS = {
    "no-log": (None, b""),
    "an-empty-log": (b"", b""),
    "a-whole-line": (_FIRST_LINE, b""),
    "a-hand-added-line-with-no-line-feed": (_FIRST_LINE + _BY_HAND, b"\n"),
    "a-hand-added-line-alone": (_BY_HAND, b"\n"),
    "a-blank-line": (_FIRST_LINE + b"\n", b""),
    "white-space-with-no-line-feed": (_FIRST_LINE + b"  ", b"\n"),
    "a-hand-added-line-below-blank-lines": (b"\n" + _FIRST_LINE + b" \n" + _BY_HAND, b"\n"),
    "a-piece": (_FIRST_LINE + _PIECE, b"#\n" + _cut(_FIRST_LINE, _PIECE + b"#\n")),
    "a-piece-alone": (_PIECE, b"#\n" + _cut(b"", _PIECE + b"#\n")),
    "a-piece-below-blank-lines": (b"\n\n" + _FIRST_LINE + b"\t\n" + _PIECE, b"#\n" + _cut(_FIRST_LINE, _PIECE + b"#\n")),
    "a-piece-below-a-hand-added-line": (
        _FIRST_LINE + _BY_HAND + b"\n" + _PIECE,
        b"#\n" + _cut(_FIRST_LINE + _BY_HAND + b"\n", _PIECE + b"#\n"),
    ),
    "a-piece-ended-and-not-named": (_FIRST_LINE + _PIECE + b"#\n", _cut(_FIRST_LINE, _PIECE + b"#\n")),
    "a-piece-ended-in-part": (_FIRST_LINE + _PIECE + b"#", b"#\n" + _cut(_FIRST_LINE, _PIECE + b"##\n")),
    "a-piece-ended-and-a-blank-line": (_FIRST_LINE + _PIECE + b"#\n\n  ", b"\n" + _cut(_FIRST_LINE, _PIECE + b"#\n")),
    "a-piece-and-a-piece-of-its-name": (
        _FIRST_LINE + _PIECE + b'#\n{"cut_l',
        b"#\n" + _cut(_FIRST_LINE, _PIECE + b'#\n{"cut_l#\n'),
    ),
    "a-piece-named-with-no-line-feed": (_FIRST_LINE + _PIECE + b"#\n" + _cut(_FIRST_LINE, _PIECE + b"#\n")[:-1], b"\n"),
}


@pytest.mark.parametrize("by", ["the-append-alone", "the-log-ended-first"])
@pytest.mark.parametrize("case", list(_ENDS))
def test_a_write_ends_what_the_log_ends_in(case, by, tmp_path, capsys):
    _, record_io = _library()
    log, (data, closing) = tmp_path / "step-log.jsonl", _ENDS[case]
    if data is not None:
        log.write_bytes(data)
    held = data or b""
    if by == "the-log-ended-first":
        record_io.end_operator_log(log, schema=1)
        # An absent log stays absent, with no lock file made, and the end is closed once.
        assert (log.read_bytes() if log.exists() else None) == (None if data is None else held + closing)
        assert log.with_name("step-log.jsonl.lock").exists() is (data is not None)
        record_io.end_operator_log(log, schema=1)
    record_io.append(log, _NEW, operator=True)
    new = json.dumps(_NEW, sort_keys=True, separators=(",", ":")).encode("utf-8") + b"\n"
    assert log.read_bytes() == held + closing + new
    earlier = [json.loads(line) for line in (_FIRST_LINE, _BY_HAND) if line in held]
    capsys.readouterr()
    assert record_io.read_lines(log, schema=1, operator=True) == [*earlier, _NEW]
    assert ("an append cut off there" in capsys.readouterr().err) is (_PIECE in held)


_BAD = b'{"schema": 1, "entry": "boundary-decl\n'
# A log that holds a line of the operator's that does not read, and what the refusal says of it.
_UNREAD = {
    "the-last-line": (_FIRST_LINE + _BAD, "line 2 is not a whole entry"),
    "the-last-line-below-blank-lines": (b"\n" + _FIRST_LINE + b"\n" + _BAD, "line 4 is not a whole entry"),
    "the-only-line": (_BAD, "line 1 is not a whole entry"),
    "an-earlier-line": (_BAD + _FIRST_LINE, "line 1 is not a whole entry"),
    "an-earlier-line-above-one-with-no-line-feed": (_BAD + _BY_HAND, "line 1 is not a whole entry"),
    "a-line-above-a-piece": (_FIRST_LINE + _BAD + _PIECE, "line 2 is not a whole entry"),
    "a-number-json-does-not-carry": (b'{"schema": 1, "entry": "sample", "rounds": NaN}\n', "line 1 holds a number"),
    "a-cut-line-entry-that-names-other-bytes": (_FIRST_LINE + _PIECE + b"#\n" + _cut(b"", _PIECE + b"#\n"), "line 3"),
    "a-line-a-newer-release-wrote": (_FIRST_LINE + b'{"schema":2}\n', "a newer UCG release wrote this record"),
    "an-earlier-line-a-newer-release-wrote": (b'{"schema":2}\n' + _FIRST_LINE, "a newer UCG release wrote this record"),
}


@pytest.mark.parametrize("case", list(_UNREAD))
def test_the_operators_bad_line_is_never_named_a_cut(case, tmp_path):
    _, record_io = _library()
    log, (data, words) = tmp_path / "step-log.jsonl", _UNREAD[case]
    log.write_bytes(data)
    with pytest.raises(record_io.RecordError, match=words) as refused:
        record_io.end_operator_log(log, schema=1)
    assert str(log) in str(refused.value) and log.read_bytes() == data
    # The log's lock file, empty, is all a refusal leaves beside it.
    lock = log.with_name("step-log.jsonl.lock")
    assert sorted(tmp_path.iterdir()) == [log, lock] and lock.read_bytes() == b""
    if not case.endswith("a-newer-release-wrote"):  # whose schema the caller that ends the log first checks
        with pytest.raises(record_io.RecordError, match=words) as refused:
            record_io.append(log, _NEW, operator=True)
        assert str(log) in str(refused.value) and log.read_bytes() == data


_SECOND_LINE = _FIRST_LINE.replace(b"sample-step", b"sample-other-step")
_TAKEN_OUT = "an earlier line of this log was taken out, added or changed since"
# A log whose write named a piece, and what becomes of it by hand: its bytes, and whether the refusal names that case.
_MOVED = {
    "an-earlier-line-taken-out": (lambda first, second, rest: second + rest, True),
    "an-earlier-line-added": (lambda first, second, rest: first + first + second + rest, True),
    "a-byte-of-the-piece-changed": (lambda first, second, rest: first + second + b"[" + rest[1:], False),
    "the-piece-taken-out": (lambda first, second, rest: first + second + rest.partition(b"#\n")[2], False),
}


@pytest.mark.parametrize("case", list(_MOVED))
def test_a_named_piece_an_earlier_line_moved(case, tmp_path):
    """A cut-line entry names its piece by where it starts, so a line taken out above it refuses the log, which reads
    again once that line is back."""
    _, record_io = _library()
    log, (by_hand, named) = tmp_path / "step-log.jsonl", _MOVED[case]
    log.write_bytes(_FIRST_LINE + _SECOND_LINE + _PIECE)
    record_io.append(log, _NEW, operator=True)
    written = log.read_bytes()
    rest = written[len(_FIRST_LINE + _SECOND_LINE) :]
    log.write_bytes(by_hand(_FIRST_LINE, _SECOND_LINE, rest))
    with pytest.raises(record_io.RecordError, match=r"the cut-line entry on line \d names other bytes than the run right before it") as refused:
        record_io.read_lines(log, schema=1, operator=True)
    assert (_TAKEN_OUT in str(refused.value)) is named
    log.write_bytes(written)
    assert len(record_io.read_lines(log, schema=1, operator=True)) == 3


@pytest.mark.parametrize("case", ["a-whole-line", "a-hand-added-line-below-blank-lines", "a-piece-below-blank-lines"])
def test_an_append_cut_off_at_any_byte_is_named_by_the_next(case, tmp_path, capsys):
    _, record_io = _library()
    log, data = tmp_path / "step-log.jsonl", _ENDS[case][0]
    log.write_bytes(data)
    record_io.append(log, _NEW, operator=True)
    written = log.read_bytes()[len(data) :]
    earlier = [json.loads(line) for line in (_FIRST_LINE, _BY_HAND) if line in data]
    last = {**_NEW, "answer": "sample-last"}
    for length in range(len(written)):
        cut = data + written[:length]
        log.write_bytes(cut)
        record_io.append(log, last, operator=True)
        assert log.read_bytes().startswith(cut)
        # The line cut off just short of its line feed is whole by the operator's reading, and stands.
        whole = [_NEW] if length == len(written) - 1 else []
        assert record_io.read_lines(log, schema=1, operator=True) == [*earlier, *whole, last], length
    capsys.readouterr()


# What stands at the end of a step log that one write made, and how many entries it adds.
_LEFT = {
    "nothing": (b"", 0),
    "a-blank-line-an-editor-left": (b"\n", 0),
    "a-hand-added-line-with-no-line-feed": (_BY_HAND, 1),
    "a-hand-added-line-with-no-line-feed-below-a-blank-line": (b"\n" + _BY_HAND, 1),
    "a-piece-an-append-cut-off": (_PIECE, 0),
}


@pytest.mark.parametrize("case", list(_LEFT))
def test_step_log_lines_never_rewritten(case, launch_repository, tmp_path, monkeypatch):
    pinned = _Pinned(launch_repository, tmp_path, _with_steps(tmp_path))
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", launch_base(pinned))
    launch_steps, record_io = _library()
    common_dir, (left, added) = Path(os.path.realpath(pinned.repo / ".git")), _LEFT[case]
    pinned.launched(_write(pinned, "sample-first\n"))
    with open(_log(pinned), "ab") as log:
        log.write(left)
    if case.startswith("a-piece"):
        # The refusal names both ways out: the line can be one the operator typed, or one a write of the step's left.
        again = "or make the decision it was to hold again in `/ucg-resolve`, whose write names the piece$"
        with pytest.raises(record_io.RecordError, match=f"line 2 is not a whole entry.*; mend or remove that line, outside the session, {again}"):
            launch_steps.step_log_entries(common_dir)
    expected = ["sample-first\n", *[None] * added]
    for answer in ("sample-second\n", "sample-third\n"):
        before = _log(pinned).read_bytes()
        done = pinned.launched(_write(pinned, answer, kind="sample-bare-step")).done
        # The write that names a piece says so once: the operator may have typed that line.
        told = [line for line in done.stderr.splitlines() if "If you added that line by hand" in line]
        assert len(told) == (case.startswith("a-piece") and answer == "sample-second\n"), done.stderr
        for line in told:
            assert f"{_log(pinned)}: " in line and f"the {len(left)} bytes " in line and "make its decision in `/ucg-resolve`" in line
        after = _log(pinned).read_bytes()
        assert after.startswith(before) and len(after) > len(before)
        expected.append(answer)
        assert [entry.get("answer") for entry in launch_steps.step_log_entries(common_dir)] == expected
    # A declaration the operator added by hand waits for a launch, as it did before the writes.
    pending = [entry for entry, _ in launch_steps.pending_entries(common_dir)]
    assert pending == [json.loads(_BY_HAND)] * added


# A piece of the entry an earlier call of the step wrote, by the step's kind, cut off after its first bytes.
_PIECES = {kind: f'{{"answer":"sample","entry":"{kind}'.encode() for kind in ("red-close", "failed-round-grant", "broken-state-ruling")}


def _a_red_to_close(fixture, tmp_path: Path) -> tuple[_Pinned, str]:
    return _Pinned(fixture, tmp_path), "red: undecided-product:docs/sample-prd.md:0123456789ab\nSample words.\n"


def _a_stop_to_grant(fixture, tmp_path: Path) -> tuple[_Pinned, str]:
    pinned = _Limited(fixture, tmp_path)
    return pinned, _grant_of(pinned.at_the_limit())


def _a_pin_to_clear(fixture, tmp_path: Path) -> tuple[_Pinned, str]:
    pinned = _Pinned(fixture, tmp_path)
    (pinned.state_root / "pin" / "pin.json").unlink()
    return pinned, "stands: pin-history-copy\nSample words.\n"


_READS_THE_LOG = {"red-close": _a_red_to_close, "failed-round-grant": _a_stop_to_grant, "broken-state-ruling": _a_pin_to_clear}


@pytest.mark.parametrize("before", ["nothing-before-it", "a-whole-entry-before-it"])
@pytest.mark.parametrize("kind", list(_READS_THE_LOG))
def test_a_step_that_reads_the_log_reads_past_a_piece(kind, before, launch_repository, tmp_path):
    """The step log ends in the piece an earlier call of the step left: the same call made again names it and records the
    decision."""
    pinned, answer = _READS_THE_LOG[kind](launch_repository, tmp_path)
    held = (_FIRST_LINE if before.startswith("a-whole") else b"") + _PIECES[kind]
    _log(pinned).parent.mkdir(exist_ok=True)
    _log(pinned).write_bytes(held)
    done = pinned.session(_write(pinned, answer, kind=kind)).done
    assert done.returncode == 0, done.stderr
    after = _log(pinned).read_bytes()
    assert after.startswith(held + b"#\n")
    named, entry = map(json.loads, after[len(held) + 2 :].splitlines())
    assert set(named) == {"schema", "cut_line"} and (entry["entry"], entry["answer"]) == (kind, answer)
    assert json.loads(done.stdout)["entry"] == entry


def _another_step(answer: str):
    return lambda fixture, tmp_path: (_Pinned(fixture, tmp_path), answer)


def _an_escalation_to_close(kind: str):
    def made(fixture, tmp_path: Path) -> tuple[_Pinned, str]:
        pinned = _Limited(fixture, tmp_path)
        pinned.sidecar(_CLOSED_BY[kind])
        return pinned, _close_of()

    return made


def _a_move_to_accept(fixture, tmp_path: Path) -> tuple[_Pinned, str]:
    from test_tip_detector import _MAIN, _Moved, _ruling

    pinned = _Moved(fixture, tmp_path)
    pinned.commit()
    pinned.story_start()
    _, new = pinned.rewrite()
    # The start after the rewrite records the incident the ruling accepts.
    pinned.story_start()
    return pinned, _ruling((_MAIN, new))


# Each step the script holds, with the state it takes its answer in.
_EACH_STEP = {
    **_READS_THE_LOG,
    "boundary-declaration": _another_step("Sample words.\n"),
    "pin-break-ruling": _another_step("class: stops-every-story\nboundary: sample\nSample words.\n"),
    **{kind: _an_escalation_to_close(kind) for kind in ("ac-amendment-close", "planning-change-close")},
    "tip-ruling": _a_move_to_accept,
}


@pytest.mark.parametrize("kind", list(_EACH_STEP))
def test_a_pipe_in_the_place_of_the_step_log_refuses_each_step(kind, launch_repository, tmp_path, monkeypatch):
    """The write is asked for in this process, within a time no wait on a pipe keeps, and changes no file."""
    _records()
    # The scripts the steps call are loaded before the repository is pinned to this process: their start form is not its own.
    import gate_eval  # noqa: F401
    import preflight_check  # noqa: F401
    import red_ids  # noqa: F401
    import resolve_write
    import run_launch  # noqa: F401
    import summary_records

    pinned, answer = _EACH_STEP[kind](launch_repository, tmp_path)
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", launch_base(pinned))
    assert set(_EACH_STEP) == set(resolve_write.STEPS)
    call = resolve_write.Call(Path(os.path.realpath(pinned.repo / ".git")), "sample-session", answer)
    monkeypatch.chdir(pinned.repo)
    _log(pinned).parent.mkdir(exist_ok=True)
    os.mkfifo(_log(pinned))
    before = pinned.files()
    with pytest.raises(ValueError, match="it is no regular file; move it aside") as refused, summary_records.within(20):
        resolve_write._write(kind, call)
    assert str(_log(pinned)) in str(refused.value) and _changed_files(before, pinned.files(), pinned) == []
    # The twin: with nothing in the place of the pipe, the same call records the decision.
    _log(pinned).unlink()
    assert resolve_write._write(kind, call)["entry"]["answer"] == answer


# Each log a step reads, by the kind of the step and the log a pipe takes the place of.
_READ_BY = [("red-close", "step-log"), ("broken-state-ruling", "step-log"), ("broken-state-ruling", "segment-record")]


@pytest.mark.parametrize(("kind", "which"), _READ_BY, ids=map("-reads-the-".join, _READ_BY))
def test_a_step_waits_on_no_pipe(kind, which, launch_repository, tmp_path, monkeypatch):
    """The step's own function, asked in this process, looks at each log it reads before it opens it."""
    _records()
    import preflight_check  # noqa: F401
    import resolve_write
    import summary_records

    pinned, answer = _READS_THE_LOG[kind](launch_repository, tmp_path)
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", launch_base(pinned))
    monkeypatch.chdir(pinned.repo)
    call = resolve_write.Call(Path(os.path.realpath(pinned.repo / ".git")), "sample-session", answer)
    path = _log(pinned) if which == "step-log" else pinned.state_root / "segments" / pinned.segment / "segment.jsonl"
    held = path.read_bytes() if path.exists() else None
    path.parent.mkdir(exist_ok=True)
    path.unlink(missing_ok=True)
    os.mkfifo(path)
    with pytest.raises(ValueError, match="it is no regular file; move it aside") as refused, summary_records.within(20):
        resolve_write.STEPS[kind](call)
    assert str(path) in str(refused.value)
    path.unlink()
    if held is not None:
        path.write_bytes(held)
    assert resolve_write.STEPS[kind](call).records == []


@pytest.mark.parametrize("before", ["nothing-before-it", "a-grant-before-it"])
def test_the_listing_reads_past_a_piece_and_writes_nothing(before, launch_repository, tmp_path):
    pinned = _Limited(launch_repository, tmp_path)
    stop = pinned.at_the_limit()
    expected = [_item(stop)]
    _log(pinned).parent.mkdir(exist_ok=True)
    if before.startswith("a-grant"):
        # The grant before the piece is read: its stop is pending no more, and another story's is.
        _granted(pinned, stop)
        expected = [_item(pinned.at_the_limit(story=_OTHER_STORY))]
    at = _log(pinned).stat().st_size if _log(pinned).exists() else 0
    with open(_log(pinned), "ab") as log:
        log.write(_PIECES["red-close"])
    call, files = pinned.listing(), pinned.files()
    done = pinned.session(call).done
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == {"pending_limit_stops": expected}
    [line] = done.stderr.splitlines()
    assert f"{_log(pinned)}: left out the {len(_PIECES['red-close'])} bytes after its last whole entry, from offset {at}" in line, line
    assert "names" in line and _changed_files(files, pinned.files(), pinned) == []


# ---------------------------------------------------------------------------
# The refusals
# ---------------------------------------------------------------------------


def _is_absent(file: Path) -> None:
    file.unlink()


def _is_a_folder(file: Path) -> None:
    file.unlink()
    file.mkdir()


def _is_a_link(file: Path) -> None:
    other = file.with_name("sample-other.txt")
    file.rename(other)
    file.symlink_to(other)


def _is_a_pipe(file: Path) -> None:
    file.unlink()
    os.mkfifo(file)


def _is_a_device(file: Path) -> Path:
    return Path("/dev/null")


# Each refusal: the kind and the answer of the call, what is done to the file (or the other file the call then names), the
# log's bytes, the exit code and what the refusal says. The last ones hold two reasons at once, the one the script meets
# first told.
_KIND, _BARE = "sample-step", "sample-bare-step"
_REFUSALS = {
    "a-kind-the-table-does-not-hold": ("sample-other-step", "sample-keep", None, None, 2, "'sample-other-step'"),
    "an-answer-the-step-does-not-take": (_KIND, "sample-other\n", None, None, 2, "the sample step takes sample-keep"),
    "a-state-the-step-refuses-under-the-launch-lock": ("sample-held-step", "sample-keep", None, None, 1, "this call holds the launch lock"),
    "no-answer-file": (_KIND, "sample-keep", _is_absent, None, 1, "there is no such file"),
    "a-folder": (_KIND, "sample-keep", _is_a_folder, None, 1, "is no regular file"),
    "a-link": (_KIND, "sample-keep", _is_a_link, None, 1, "is no regular file"),
    "a-pipe": (_KIND, "sample-keep", _is_a_pipe, None, 1, "is no regular file"),
    "a-device": (_KIND, "sample-keep", _is_a_device, None, 1, "is no regular file"),
    "bytes-that-are-no-utf-8": (_KIND, b"sample \xff", None, None, 1, "is no UTF-8 text"),
    "an-empty-answer": (_BARE, "", None, None, 1, "holds no answer"),
    "only-white-space": (_BARE, " \n\u3000\n", None, None, 1, "holds no answer"),
    "only-a-byte-order-mark": (_BARE, "\ufeff", None, None, 1, "holds no answer"),
    "only-characters-nobody-sees": (_BARE, " \u200b\n\u2060\u00ad\0\n", None, None, 1, "holds no answer"),
    "a-step-whose-entry-is-no-line-of-a-log": ("sample-unwritable-entry", "sample-keep", None, None, 1, "holds no top-level cut_line key"),
    "a-step-whose-last-record-is-no-line-of-a-log": ("sample-unwritable-record", "sample-keep", None, None, 1, "holds no top-level cut_line key"),
    "a-step-whose-entry-holds-a-nan": ("sample-nan-entry", "sample-keep", None, None, 1, "holds a value no line of a log carries"),
    "a-step-log-with-a-bad-line": (_KIND, "sample-keep", None, _BAD, 1, "line 1 is not a whole entry"),
    "a-step-log-a-newer-release-wrote": (_KIND, "sample-keep", None, b'{"schema":2}\n', 1, "a newer UCG release wrote this record"),
    "a-kind-it-does-not-hold-and-no-file": ("sample-other-step", "sample-keep", _is_absent, None, 2, "'sample-other-step'"),
    "no-file-and-a-bad-line": (_KIND, "sample-keep", _is_absent, _BAD, 1, "there is no such file"),
    "an-answer-not-taken-and-a-bad-line": (_KIND, "sample-other", None, _BAD, 2, "the sample step takes sample-keep"),
}


@pytest.mark.parametrize("case", list(_REFUSALS))
def test_a_refused_write_changes_nothing(case, launch_repository, tmp_path):
    kind, answer, change, held, code, words = _REFUSALS[case]
    pinned = _Pinned(launch_repository, tmp_path, _with_steps(tmp_path))
    file = _answer_file(pinned, answer)
    if change is not None:
        file = change(file) or file
    if held is not None:
        _log(pinned).parent.mkdir()
        _log(pinned).write_bytes(held)
    call = pinned.call([str(pinned.script.with_name(_WRITER)), "--kind", kind, "--answer-file", str(file)])
    before = pinned.files()
    done = pinned.session(call).done
    assert (done.returncode, done.stdout) == (code, ""), done.stderr
    [line] = done.stderr.splitlines()
    assert line.startswith("UltraCode-Goal: resolve_write.py recorded no decision: ") and words in line
    # A call that came to a step log that does not read leaves the log's empty lock file, and nothing else.
    lock, after = str(_log(pinned).with_name("step-log.jsonl.lock")), pinned.files()
    came_to_it = case in ("a-step-log-with-a-bad-line", "a-step-log-a-newer-release-wrote")
    assert _changed_files(before, after, pinned) == [lock] * came_to_it and after.get(lock, b"") == b""
    if change is not None or isinstance(answer, bytes) or "holds no answer" in words:
        assert (str(file) in line) is (code == 1)
    if held == _BAD and code == 1 and change is None:
        # A line that ends in a line break is no piece, and no write names it.
        assert "mend or remove that line, outside the session" in line and "whose write names" not in line
    elif held is not None and code == 1:
        assert "mend or remove" not in line


@pytest.mark.parametrize("case", ["no-kind", "no-answer-file-option", "an-answer-as-an-argument", "no-argument"])
def test_arguments_it_does_not_take(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path, _with_steps(tmp_path))
    file = str(_answer_file(pinned, "sample-keep"))
    words = {
        "no-kind": ["--answer-file", file],
        "no-answer-file-option": ["--kind", _KIND],
        "an-answer-as-an-argument": ["--kind", _KIND, "--answer-file", file, "sample-keep"],
        "no-argument": [],
    }[case]
    before = pinned.files()
    done = pinned.session(pinned.call([str(pinned.script.with_name(_WRITER)), *words])).done
    assert (done.returncode, done.stdout) == (2, "") and "usage:" in done.stderr
    # The slot the guard wrote for the call stays there, which no such call takes.
    [slot] = _changed_files(before, pinned.files(), pinned)
    assert Path(slot).parent == pinned.slots


def test_the_shipped_script_holds_no_invented_step(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    before = pinned.files()
    call = _write(pinned)
    files = pinned.files()
    done = pinned.session(call).done
    assert (done.returncode, done.stdout) == (2, "") and "'sample-step'" in done.stderr and before.keys() < files.keys()
    assert _changed_files(files, pinned.files(), pinned) == []


def test_outside_a_repository(tmp_path):
    answer = tmp_path / "answer.txt"
    answer.write_text("sample-keep", encoding="utf-8")
    words = [str(_SCRIPTS / _WRITER), "--kind", _KIND, "--answer-file", str(answer)]
    env = _git_helper().kernel_env(tmp_path / "home")
    done = subprocess.run([sys.executable, *_KERNEL_FLAGS, *words], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=120)
    assert (done.returncode, done.stdout) == (1, "") and done.stderr.startswith("UltraCode-Goal: ")
    assert "Traceback" not in done.stderr and sorted(path.name for path in tmp_path.iterdir()) == ["answer.txt", "home"]


# ---------------------------------------------------------------------------
# The one writer
# ---------------------------------------------------------------------------

_RECORDS = "ultracode-goal/scripts/lib/ucg_records.py"
_HOOKS = "ultracode-goal/scripts/hooks"
_WRITER_PLACE = (f"ultracode-goal/scripts/{_WRITER}", "_write")
# Where the shipped code names the step log, the tip rulings or the queue: the record library and its copies in the two
# hooks, which place the logs; the words of a refusal that names the step log; its reader; the count of a story's failed
# rounds, which looks at it before it reads it; the boundary summary, whose line of the step log has that name and reads
# it, and whose line of the boundary pass looks at its file; the one writer, whose steps of a boundary declaration
# and of a RED close look at it first, whose steps of a broken-state ruling and of a pin break look at it before they read
# it for a ruling that waits (_refuse_special_logs) and name it in the refusal of one, whose step of a grant reads the
# grants it holds (_step_entries), and whose step of a tip ruling looks at it, closes its end and places the rulings;
# the ways out of a damaged pin, which look at it as a launch does before they name one; and the tip rulings a start
# reads, with the step log that names them (_tip_rulings). The health check's parser names a subcommand `queue`,
# which writes a file of its own.
_PLACES = {
    (_RECORDS, "the module"),
    (_RECORDS, "failed_rounds"),
    (f"{_HOOKS}/guard_pretooluse.py", "the module"),
    (f"{_HOOKS}/guard_pretooluse.py", "operator_appends"),
    (f"{_HOOKS}/budget_stop.py", "the module"),
    ("ultracode-goal/scripts/lib/pin_common.py", "operator_appends"),
    ("ultracode-goal/scripts/lib/launch_steps.py", "step_log_entries"),
    ("ultracode-goal/scripts/lib/launch_steps.py", "log_no_launch_reads"),
    ("ultracode-goal/scripts/lib/launch_steps.py", "tip_record"),
    ("ultracode-goal/scripts/lib/metrics_sources.py", "the module"),
    ("ultracode-goal/scripts/lib/segment_summary.py", "the module"),
    ("ultracode-goal/scripts/lib/segment_summary.py", "_told_by"),
    ("ultracode-goal/scripts/lib/segment_summary.py", "_empty_step_log"),
    ("ultracode-goal/scripts/lib/segment_summary.py", "_step_log_lines"),
    ("ultracode-goal/scripts/lib/segment_summary.py", "_boundary_pass_lines"),
    ("ultracode-goal/scripts/health_check_fp.py", "main"),
    (f"ultracode-goal/scripts/{_WRITER}", "_boundary"),
    (f"ultracode-goal/scripts/{_WRITER}", "_broken_state"),
    (f"ultracode-goal/scripts/{_WRITER}", "_refuse_special_logs"),
    (f"ultracode-goal/scripts/{_WRITER}", "_red_close"),
    (f"ultracode-goal/scripts/{_WRITER}", "_pin_break"),
    (f"ultracode-goal/scripts/{_WRITER}", "_step_entries"),
    (f"ultracode-goal/scripts/{_WRITER}", "_tip_ruling"),
    ("ultracode-goal/scripts/lib/branch_tips.py", "_tip_rulings"),
    ("ultracode-goal/scripts/preflight_check.py", "_untold_ruling"),
    _WRITER_PLACE,
}
# The kind of one of the logs, or its file's name or path, as a whole string: no sentence.
_NAMES_A_LOG = re.compile(r"step-log|tip-rulings|queue|(?:\S*/)?(?:step-log|rulings|items)\.jsonl")
_WRITES = {"append", "replace", "write", "write_text", "write_bytes", "writelines", "rename", "open", "end_operator_log"}


def _is_a_log(node: ast.AST | None) -> bool:
    return isinstance(node, ast.Constant) and isinstance(node.value, str) and bool(_NAMES_A_LOG.fullmatch(node.value))


def _names_in(node: ast.AST) -> set[str]:
    """Every name `node` holds, at any depth: a variable's, or an attribute's of whatever it is one."""
    return {getattr(part, "attr", getattr(part, "id", "")) for part in ast.walk(node) if isinstance(part, (ast.Name, ast.Attribute))}


def _scan(skills: Path) -> tuple[set, set, set]:
    """Each place in the Python code under `skills`, tests aside, that names one of the logs, by its file and its
    outermost function: by a string, or by a module-level constant of any file that holds one. Those of them that call
    something that writes. And each file that reaches the writer's own function from outside its script."""
    trees = {path.relative_to(skills).as_posix(): ast.parse(path.read_text(encoding="utf-8")) for path in sorted(skills.rglob("*.py"))}
    parts = [(file, node) for file, tree in trees.items() if "/tests/" not in file for node in tree.body]
    bound = [node for _, node in parts if isinstance(node, (ast.Assign, ast.AnnAssign)) and _is_a_log(node.value)]
    constants = set().union(*(_names_in(target) for node in bound for target in getattr(node, "targets", [getattr(node, "target", None)])))
    places, writers, callers = set(), set(), set()
    for file, node in parts:
        place, names = (file, getattr(node, "name", "the module")), _names_in(node)
        imported = {alias.name for part in ast.walk(node) if isinstance(part, (ast.Import, ast.ImportFrom)) for alias in part.names}
        if Path(_WRITER).stem in names | imported:
            callers.add(place)
        if not names & constants and not any(map(_is_a_log, ast.walk(node))):
            continue
        places.add(place)
        called = [call.func for call in ast.walk(node) if isinstance(call, ast.Call)]
        if any(getattr(func, "attr", getattr(func, "id", "")) in _WRITES for func in called):
            writers.add(place)
    return places, writers, callers


_APPENDS = "\n\ndef _sample(common_dir):\n    record_io.append({}record_path('{}', common_dir), {{'schema': 1, 'entry': 'sample'}})\n"
# A second writer put into a copy of the skills: its file, and its code.
_SEEDS = {
    "seeded-a-script-appends-a-step-log-entry": ("run_launch.py", _APPENDS.format("ucg_records.", "step-log")),
    "seeded-a-script-appends-a-tip-ruling": ("remediation_commit.py", _APPENDS.format("ucg_records.", "tip-rulings")),
    "seeded-a-script-appends-a-queue-answer": ("gate_trail.py", _APPENDS.format("ucg_records.", "queue")),
    "seeded-the-launch-library-appends-one": ("lib/launch_steps.py", _APPENDS.format("", "step-log")),
    "seeded-the-writer-itself-in-another-function": (_WRITER, _APPENDS.format("ucg_records.", "step-log")),
    "seeded-a-hook-writes-the-file-by-its-path": (
        "hooks/budget_stop.py",
        "\n\ndef _sample(root):\n    (root / 'resolve' / 'step-log.jsonl').write_text('{}')\n",
    ),
    "seeded-a-script-opens-the-queue-by-its-path": (
        "drive_epic.py",
        "\n\ndef _sample(root):\n    with open(f'{root}/' + 'queue/items.jsonl', 'a') as log:\n        print('{}', file=log)\n",
    ),
    "seeded-a-module-level-constant-holds-the-kind": (
        "gate_trail.py",
        "\n\n_SAMPLE_KIND = 'step-log'\n" + _APPENDS.format("ucg_records.", "step-log").replace("'step-log'", "_SAMPLE_KIND"),
    ),
    "seeded-another-script-calls-the-one-writer": (
        "gate_trail.py",
        "\n\ndef _sample(common_dir, call):\n    import resolve_write\n\n    resolve_write._write('sample-step', call)\n",
    ),
}


@pytest.mark.parametrize("case", ["the-shipped-code", *_SEEDS])
def test_single_writer_of_decision_records(case, tmp_path):
    if case == "the-shipped-code":
        places, writers, callers = _scan(_SCRIPTS.parents[1])
        assert (places, writers, callers) == (_PLACES, {_WRITER_PLACE}, set())
        return
    file, added = _SEEDS[case]
    scripts = _copy_of_scripts(tmp_path / "ultracode-goal")
    seeded = scripts / file
    seeded.write_text(seeded.read_text(encoding="utf-8") + added, encoding="utf-8")
    places, writers, callers = _scan(tmp_path)
    place = (f"ultracode-goal/scripts/{file}", "_sample")
    if case.endswith("calls-the-one-writer"):
        assert callers == {place}
    else:
        assert place in writers - _PLACES and place in places


# ---------------------------------------------------------------------------
# The RED close
# ---------------------------------------------------------------------------

_REDS_FOUND = [
    {"source": "docs/sample-prd.md:7", "kind": "undecided-product", "decision_needed": "Pick the sample session length",
     "evidence": "one invented line"},
    {"source": "docs/sample-prd.md:30", "kind": "contradiction", "decision_needed": "Pick one sample store",
     "evidence": "another invented line"},
]
_SAMPLE_RULING = "Sample ruling on the invented finding.\n"
_INTEGRITY_ID = "pin-mismatch:docs/sample-pin.md:0123456789ab"
_INTEGRITY_EXITS = "what ends it is the input restored as it was, or a re-pin, so record no close for it"
_CLOSE_FORM = "`red: <RED id>`"
# Each close refused: the answer ({id} the first RED's id), what the step log holds first, the exit code and what the
# refusal says. The last ones hold two reasons at once, the one the script meets first told.
_CLOSES_REFUSED = {
    "an-integrity-red": (f"red: {_INTEGRITY_ID}\n{_SAMPLE_RULING}", None, 2, _INTEGRITY_EXITS),
    "an-id-of-no-red-form": (f"red: undecided-product:docs/sample-prd.md\n{_SAMPLE_RULING}", None, 2, _CLOSE_FORM),
    "no-words-after-the-id": ("red: {id}\n \n", None, 2, _CLOSE_FORM),
    "no-line-after-the-id": ("red: {id}", None, 2, _CLOSE_FORM),
    "a-character-nobody-sees-after-the-id": ("red: {id}\n\u200b\n", None, 2, _CLOSE_FORM),
    "a-kind-no-close-can-name": (
        f"red: undecided_product:docs/sample-prd.md:0123456789ab\n{_SAMPLE_RULING}", None, 2, "no close can name a RED of the kind `undecided_product`"
    ),
    "another-first-line": ("stands: {id}\n" + _SAMPLE_RULING, None, 2, _CLOSE_FORM),
    "a-step-log-that-does-not-read": ("red: {id}\n" + _SAMPLE_RULING, b"no entry\n", 1, "mend or remove that line"),
    "an-integrity-red-and-a-step-log-that-does-not-read": (
        f"red: {_INTEGRITY_ID}\n{_SAMPLE_RULING}", b"no entry\n", 2, _INTEGRITY_EXITS
    ),
    "an-id-of-no-red-form-and-a-step-log-that-does-not-read": (
        f"red: undecided-product:docs/sample-prd.md\n{_SAMPLE_RULING}", b"no entry\n", 2, _CLOSE_FORM
    ),
}


def _red_ids_call(pinned: _Pinned, impl: Path, *words: str) -> dict:
    """What `red_ids.py` prints, called with `words` through the guard in a session of its own: the RED sidecar."""
    done = pinned.launched(pinned.call([str(pinned.script.with_name("red_ids.py")), *words, "--impl-artifacts", str(impl)])).done
    printed = json.loads(done.stdout)
    assert printed == json.loads((impl / ".preflight-reds.json").read_text(encoding="utf-8"))
    return printed


@pytest.mark.parametrize(
    "case",
    [
        "a-close-honoured-at-the-next-preflight",
        "an-id-with-white-space-around-it",
        "a-close-of-another-red-after-a-close",
        "a-second-close",
        *_CLOSES_REFUSED,
    ],
)
def test_red_close_written_and_honoured(case, launch_repository, tmp_path, monkeypatch):
    pinned = _Pinned(launch_repository, tmp_path)
    impl = pinned.repo / "_bmad-output" / "implementation-artifacts"
    scan = tmp_path / "sample-scan.json"
    scan.write_text(json.dumps({"reds": _REDS_FOUND}), encoding="utf-8")
    found = _red_ids_call(pinned, impl, "--scan", str(scan))
    first, other = (red["id"] for red in found["reds"])
    if case in _CLOSES_REFUSED:
        answer, held, code, words = _CLOSES_REFUSED[case]
        if held is not None:
            _log(pinned).parent.mkdir()
            _log(pinned).write_bytes(held)
        call = _write(pinned, answer.replace("{id}", first), kind="red-close")
        before = pinned.files()
        done = pinned.session(call).done
        assert (done.returncode, done.stdout) == (code, ""), done.stderr
        [line] = done.stderr.splitlines()
        assert line.startswith("UltraCode-Goal: resolve_write.py recorded no decision: ") and words in line, line
        if words == _INTEGRITY_EXITS:
            assert _INTEGRITY_ID in line
        lock, after = str(_log(pinned).with_name("step-log.jsonl.lock")), pinned.files()
        assert set(_changed_files(before, after, pinned)) <= {lock} and after.get(lock, b"") == b""
        assert _red_ids_call(pinned, impl, "--from-sidecar")["reds"] == found["reds"]
        return
    spaced = case == "an-id-with-white-space-around-it"
    answer = (f"red: \t{first}  \n" if spaced else f"red: {first}\n") + _SAMPLE_RULING
    call = _write(pinned, answer, kind="red-close")
    before, files = datetime.now(timezone.utc), pinned.files()
    done = pinned.launched(call).done
    [entry] = _entries(_log(pinned))
    assert json.loads(done.stdout) == {"entry": entry, "step_log": str(_log(pinned))} and done.stderr == ""
    assert entry == {
        "schema": 1,
        "entry": "red-close",
        "written_at": _time_in(entry, before),
        "session_id": _stand_in().SESSION_ID,
        "records": [],
        "answer": answer,
        "red_id": first,
    }
    log = _log(pinned)
    assert _changed_files(files, pinned.files(), pinned) == sorted([str(log), f"{log}.lock", str(log.parent)])
    # No launch waits on a RED close: it is none of the entries a launch consumes.
    launch_steps, _ = _library()
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", launch_base(pinned))
    assert launch_steps.pending_entries(Path(os.path.realpath(pinned.repo / ".git"))) == []
    closed = [first]
    if case == "a-close-of-another-red-after-a-close":
        pinned.launched(_write(pinned, f"red: {other}\n{_SAMPLE_RULING}", kind="red-close"))
        assert [held["red_id"] for held in _entries(log)] == [first, other]
        closed.append(other)
    if case == "a-second-close":
        # A later close of the same RED, written by hand: the refusal names the first entry that closes it.
        later = dict(entry, written_at="2026-01-02T03:04:05Z", session_id="a-hand-written-session")
        with log.open("a", encoding="utf-8") as out:
            out.write(json.dumps(later) + "\n")
        held = log.read_bytes()
        again = pinned.session(_write(pinned, answer, kind="red-close")).done
        assert (again.returncode, again.stdout) == (1, ""), again.stderr
        [line] = again.stderr.splitlines()
        assert line.startswith("UltraCode-Goal: resolve_write.py recorded no decision: ")
        assert f"closes the RED {first} already" in line and entry["written_at"] in line
        assert later["written_at"] not in line and "re-apply the override" in line
        assert "Do not make the same call again" in line and "make the same call again." not in line.replace(
            "Do not make the same call again", ""
        )
        assert log.read_bytes() == held
    # The close takes effect where /ucg-resolve re-applies the override, and the next preflight's scan does not raise
    # that RED again.
    for words in (["--from-sidecar"], ["--scan", str(scan)]):
        sidecar = _red_ids_call(pinned, impl, *words)
        assert [red["id"] for red in sidecar["reds"]] == [red_id for red_id in (first, other) if red_id not in closed]
        assert [tombstone["id"] for tombstone in sidecar["resolved"]] == sorted(closed)


# What keeps the guard from writing a slot on a repository no launch pinned.
_NO_SLOT_UNPINNED = "    return common_dir if has_pin(common_dir) else None\n"


@pytest.mark.parametrize("case", ["the-shipped-guard", "the-close-of-an-amendment", "seeded-a-guard-that-writes-a-slot-there"])
def test_no_close_on_a_repository_no_launch_pinned(case, launch_repository, tmp_path, monkeypatch):
    """The real guard writes no handoff slot for the call there, so the script refuses it and records nothing, as the
    skill's step says, and names the resume whose launch pins the repository."""
    scripts = _SCRIPTS
    if case.startswith("seeded"):
        scripts = _copy_of_scripts(tmp_path / "sample-skill-root")
        guard = scripts / "hooks" / "guard_pretooluse.py"
        source = guard.read_text(encoding="utf-8")
        assert source.count(_NO_SLOT_UNPINNED) == 1
        guard.write_text(source.replace(_NO_SLOT_UNPINNED, "    return common_dir\n"), encoding="utf-8")
    pinned = _Pinned(launch_repository, tmp_path, scripts)
    call = _write(pinned, f"red: undecided-product:docs/sample-prd.md:0123456789ab\n{_SAMPLE_RULING}", kind="red-close")
    if case == "the-close-of-an-amendment":
        call = _write(pinned, f"story: 61-1-sample-story\n{_SAMPLE_RULING}", kind="ac-amendment-close")
    slots = pinned.slots
    monkeypatch.setattr(_stand_in(), "slots_folder", lambda repo: slots)  # no pin copy names the folder of slots now
    shutil.rmtree(pinned.copies)
    shutil.rmtree(pinned.state_root)
    before = pinned.files()
    done = pinned.session(call).done
    if case.startswith("seeded"):
        assert done.returncode == 0 and [entry["entry"] for entry in _entries(_log(pinned))] == ["red-close"], done.stderr
        return
    assert (done.returncode, done.stdout) == (1, "") and "handoff" in done.stderr, done.stderr
    [line] = done.stderr.splitlines()
    assert line.startswith("UltraCode-Goal: resolve_write.py recorded no decision: no segment launch has pinned this repository")
    assert "The way out: resume the run." in line and "preflight_check.py" not in line
    assert _changed_files(before, pinned.files(), pinned) == [] and not _log(pinned).exists()


# What a text says of a step, in the file that says it, and a wrong copy of it.
_SAID_OF_A_STEP = {
    "a-close-in-decisions": (
        "ultracode-goal/references/preflight.md",
        '"action": "close|defer"}]}`) drops no RED:',
        '"action": "close|defer"}]}`) drops its RED too:',
    ),
    "a-close-in-decisions-at-the-readiness-gate": (
        "ucg-formalize/SKILL.md",
        "drops every red whose id a RED close in the step log names, the entry `/ucg-resolve` records for the operator, so a "
        "decision answered there does not re-block this surface at every invocation. A `close` in `.decisions.json` drops none.",
        "drops every red whose id an operator already closed in `{workflow.implementation_artifacts}/.decisions.json`.",
    ),
    "a-close-of-an-integrity-red": ("ucg-resolve/SKILL.md", "The call refuses a close of one, exit 2,", "The call refuses a close of one, exit 1,"),
    "a-pin-break-a-new-segment-covers": (
        "ucg-resolve/SKILL.md",
        "It opens a new segment instead where the launch of this one never completed, or where a boundary declaration or a "
        "broken-state ruling waits beside the pin break: that segment's pin covers every change, so the pin history gets no "
        "entry of the pin break, and the ruling stays in the step log, whose entries since the last pin that launch prints.",
        "It opens a new segment instead where the launch of this one never completed.",
    ),
    "the-sessions-the-guard-refuses": (
        "ultracode-goal/scripts/resolve_write.py",
        "UCG's guard refuses either call, whatever the step, from an agent (``G-attended-step-01``), from a headless run's "
        "session (``G-attended-step-02``) and from a session whose own run is in the middle of a story (``G-attended-step-03``).",
        "",
    ),
}


@pytest.mark.parametrize("copy", ["shipped", "seeded"])
@pytest.mark.parametrize("case", list(_SAID_OF_A_STEP))
def test_what_the_texts_say_of_a_step(case, copy):
    file, said, wrong = _SAID_OF_A_STEP[case]
    text = " ".join((_SCRIPTS.parents[1] / file).read_text(encoding="utf-8").split())
    if copy == "seeded":
        text = text.replace(said, wrong)
    assert (text.count(said) == 1) is (copy == "shipped")


# ---------------------------------------------------------------------------
# The grant of more rounds, the closes that restart the count, and the listing of the pending limit stops
# ---------------------------------------------------------------------------

_STORY, _OTHER_STORY = "61-1-sample-story", "61-2-sample-story"
# The step kinds and the escalation kinds, spelled here on their own.
_GRANT, _AMENDMENT_CLOSE, _PLANNING_CLOSE = "failed-round-grant", "ac-amendment-close", "planning-change-close"
_AMENDMENT, _PLANNING, _AT_THE_LIMIT = "ac-amendment-needed", "planning-change-needed", "failed-round-limit"
_CLOSED_BY = {_AMENDMENT_CLOSE: _AMENDMENT, _PLANNING_CLOSE: _PLANNING}
_ROUND_WORDS = "  Sample words of the answer.\n\n  On more lines.  \n"
_OPENING = "UltraCode-Goal: resolve_write.py recorded no decision: "


class _Start(NamedTuple):
    """A story start as made: its entry, the sha256 of that entry's line, the segment it lies in, and its stderr."""

    entry: dict
    sha: str
    segment: str
    said: str


class _Limited(_Pinned):
    """A pinned repository whose segment holds the limit `limit` on failed rounds and its implementation-artifacts folder,
    as `folder` where one is given, and the starts, the sidecars and the listing of its stories."""

    def __init__(self, fixture, tmp_path: Path, scripts: Path = _SCRIPTS, *, limit: int = 1, folder: str | None = None):
        self.impl, self.limit = fixture.repo / "_bmad-output" / "implementation-artifacts", limit
        super().__init__(fixture, tmp_path, scripts, values={"implementation_artifacts": folder or str(self.impl), "max_failed_rounds": limit})

    def tip(self, segment: str | None = None) -> Path:
        return self.state_root / "tip" / f"{segment or self.segment}.jsonl"

    def started(self, *options: str, story: str = _STORY, code: int = 0) -> _Start:
        """A story start of `story` with `options`, in a session of its own, which must exit `code`."""
        named = ("--project-root", str(self.repo), "--impl-artifacts", str(self.impl))
        words = [str(self.script.with_name("preflight_check.py")), *named, "--assert-armed", "--story", story, *options]
        done = self.session(self.call(words)).done
        assert done.returncode == code, (done.stdout, done.stderr)
        line = self.tip().read_bytes().splitlines(keepends=True)[-1]
        entry = json.loads(line)
        assert (entry["entry"], entry["story"]) == ("story-start", story)
        return _Start(entry, hashlib.sha256(line).hexdigest(), self.segment, done.stderr)

    def at_the_limit(self, story: str = _STORY, *, plain: bool = False) -> _Start:
        """A start of `story` the limit stops: one that opens a fix round, or a plain one."""
        start = self.started(*(() if plain else ("--fix-round", "review")), story=story, code=1)
        assert start.entry["failed_round_stop"]["reason"] == "limit"
        return start

    def with_no_gate_cycle(self, story: str = _STORY) -> _Start:
        """A start of `story` that stops for another reason than the limit: it names the gate loop, once a fix round of the
        story counted, the review step's where none did, and the Epic branch moved past it, and no gate cycle of the story
        is on record. That review round reaches a limit of 1 itself."""
        held = [json.loads(line) for line in self.tip().read_text(encoding="utf-8").splitlines()] if self.tip().exists() else []
        if not any(entry.get("story") == story and entry["failed_rounds"]["counted"] for entry in held if entry["entry"] == "story-start"):
            self.started("--fix-round", "review", story=story, code=int(self.limit == 1))
        _git_helper().git(self.repo, "commit", "-q", "--allow-empty", "-m", "Sample work")
        start = self.started("--fix-round", "gate", story=story, code=1)
        assert start.entry["failed_round_stop"]["reason"] == "no-gate-cycle"
        return start

    def next_segment(self, limit: int) -> None:
        """The boundary declared, and the next segment launched with the limit `limit`."""
        _by_hand(self, json.dumps(_declaration(5)) + "\n")
        values = json.dumps({"implementation_artifacts": str(self.impl), "max_failed_rounds": limit})
        script = self.script.with_name("preflight_check.py")
        done = self.fixture.run(script=script, kernel_form=True, args=("--workflow-values", values))
        assert done.returncode == 0, done.stderr
        earlier, self.segment = self.segment, json.loads(done.stdout)["launch"]["segment"]
        assert self.segment > earlier

    def sidecar(self, kind: str, *, decision: str = "Sample decision.", story: str = _STORY) -> dict:
        """The story's open escalation sidecar, as the stage text writes one; its fields."""
        self.impl.mkdir(parents=True, exist_ok=True)
        body = {"source": f"sample/{story}.md:1", "kind": kind, "decision_needed": decision, "evidence": "sample"}
        (self.impl / f"escalation-{story}.json").write_text(json.dumps(body), encoding="utf-8")
        return body

    def closed_in_decisions(self, sidecar: dict) -> str:
        """The close of `sidecar` in the decisions file, under its own id; the id."""
        _records()
        import red_ids

        minted = red_ids.mint_id(sidecar["kind"], sidecar["source"], sidecar["decision_needed"])
        body = {"decisions": [{"id": minted, "answer": "Sample answer.", "action": "close"}]}
        (self.impl / ".decisions.json").write_text(json.dumps(body), encoding="utf-8")
        return minted

    def listing(self, **changed) -> str:
        """The shell text of one call that lists the pending limit stops."""
        return self.call([str(self.script.with_name(_WRITER)), "--pending-limit-stops"], **changed)

    def listed(self) -> list[dict]:
        """The pending limit stops as the script lists them: it says nothing on stderr and leaves every file as it was."""
        call, before = self.listing(), self.files()
        done = self.session(call).done
        assert (done.returncode, done.stderr) == (0, ""), done.stderr
        assert _changed_files(before, self.files(), self) == []
        assert not list(self.slots.glob("*.json"))
        printed = json.loads(done.stdout)
        assert list(printed) == ["pending_limit_stops"]
        return printed["pending_limit_stops"]


def _grant_of(stop: _Start, story: str | None = None) -> str:
    """The answer that grants the stop of the start `stop`."""
    return f"story: {story or stop.entry['story']}\nstop: {stop.sha}\n{_ROUND_WORDS}"


def _close_of(story: str = _STORY) -> str:
    return f"story: {story}\n{_ROUND_WORDS}"


def _item(stop: _Start) -> dict:
    """What the listing holds of the start `stop`."""
    return {
        "story": stop.entry["story"],
        "stop_sha256": stop.sha,
        "count": stop.entry["failed_rounds"]["count"],
        "limit": stop.entry["failed_round_stop"]["limit"],
        "loop": stop.entry["failed_rounds"]["fix_round"],
        "segment": stop.segment,
        "written_at": stop.entry["written_at"],
    }


def _recorded(pinned: _Pinned, answer: str, kind: str, **fields) -> dict:
    """The entry of the write of `answer` to the step `kind`, which must hold `fields` beside the common ones, and be all
    the call changes."""
    call = _write(pinned, answer, kind=kind)
    earlier, before, files = _entries(_log(pinned)), datetime.now(timezone.utc), pinned.files()
    done = pinned.launched(call).done
    [*held, entry] = _entries(_log(pinned))
    assert held == earlier
    assert json.loads(done.stdout) == {"entry": entry, "step_log": str(_log(pinned))} and done.stderr == ""
    common = {"schema": 1, "entry": kind, "session_id": _stand_in().SESSION_ID, "records": [], "answer": answer}
    assert entry == {**common, "written_at": _time_in(entry, before), **fields}
    log = _log(pinned)
    assert set(_changed_files(files, pinned.files(), pinned)) <= {str(log), f"{log}.lock", str(log.parent)}
    return entry


def _granted(pinned: _Pinned, stop: _Start) -> dict:
    return _recorded(pinned, _grant_of(stop), _GRANT, story=stop.entry["story"], stop_sha256=stop.sha)


_GRANTED = [
    "a-stop-with-no-escalation-sidecar",
    "a-stop-with-its-escalation-sidecar",
    "a-decision-pending-start-between-the-stop-and-the-grant",
    "a-second-stop-of-one-story-after-a-grant",
    "a-stop-of-another-reason-never-listed",
    "a-grant-after-which-the-next-start-counts-from-0",
]


@pytest.mark.parametrize("case", _GRANTED)
def test_grant_entry_and_pending_stops(case, launch_repository, tmp_path):
    pinned = _Limited(launch_repository, tmp_path, limit=2 if case.endswith(("counts-from-0", "never-listed")) else 1)
    if case == "a-stop-of-another-reason-never-listed":
        # The other reason before the story's limit stop, after it, and on a story that has no other.
        pinned.with_no_gate_cycle(_OTHER_STORY)
        assert pinned.listed() == []
        pinned.with_no_gate_cycle()
        stop = pinned.at_the_limit()
        pinned.with_no_gate_cycle()
        assert pinned.listed() == [_item(stop)]
        return
    if case.endswith("counts-from-0"):
        first = pinned.started("--fix-round", "review")
        assert first.entry["failed_rounds"]["count"] == 1 and pinned.listed() == []
        stop = pinned.at_the_limit()
        grant = _granted(pinned, stop)
        after = pinned.started()
        assert after.said.splitlines() == [
            f"UltraCode-Goal: the story {_STORY} counts its failed rounds from 0 again after the {_GRANT} entry of the step log written "
            f"at {grant['written_at']} in the session {grant['session_id']}; the story-start entry it names recorded the fix-round loop review."
        ]
        assert after.entry["failed_rounds"] == {"fix_round": None, "count": 0, "counted": False, "repeat": False, "gate_starts": 0, "resets": 1}
        assert after.entry["failed_round_stop"] is None
        # The limit's rounds are the story's again, the one the stop interrupted the first of them.
        assert pinned.started("--fix-round", "review").entry["failed_rounds"]["count"] == 1
        assert pinned.at_the_limit().entry["failed_rounds"]["count"] == 2
        return
    stop = pinned.at_the_limit()
    if case == "a-stop-with-no-escalation-sidecar":
        assert not list(pinned.repo.rglob("escalation-*"))
    else:
        pinned.sidecar(_AT_THE_LIMIT, decision=stop.said.strip())
    assert pinned.listed() == [_item(stop)]
    if case.startswith("a-decision-pending"):
        between = pinned.started(code=1)
        assert between.entry["failed_round_stop"] is None and between.sha != stop.sha
        assert pinned.listed() == [_item(stop)]
    _granted(pinned, stop)
    assert pinned.listed() == []
    if case.startswith("a-second-stop"):
        (pinned.impl / f"escalation-{_STORY}.json").unlink()
        pinned.started()
        later = pinned.at_the_limit()
        assert later.sha != stop.sha and pinned.listed() == [_item(later)]
        _granted(pinned, later)
        assert pinned.listed() == []


# Each call refused: the kind, what stands before it, which returns the answer, and the words the refusal holds of what it
# found and of its way out, `{...}` standing for what the case gives.


class _Asked(NamedTuple):
    """An answer a case gives, and what the refusal must name of what it found."""

    answer: str
    names: list[str]


def _never_stopped(pinned: _Limited) -> _Asked:
    plain = pinned.started()
    return _Asked(_grant_of(plain), [f"no stop of the story {_STORY} is recorded", plain.sha, f"the story {_STORY} has none"])


def _granted_already(pinned: _Limited) -> _Asked:
    stop = pinned.at_the_limit()
    entry = _granted(pinned, stop)
    return _Asked(_grant_of(stop), [stop.sha, f"is granted already, by the entry of the step log written at {entry['written_at']}"])


def _of_another_reason(pinned: _Limited) -> _Asked:
    stop = pinned.with_no_gate_cycle()
    return _Asked(_grant_of(stop), [stop.sha, "is no stop at the limit: its reason is `no-gate-cycle`", "the line its own start printed"])


def _of_another_story(pinned: _Limited) -> _Asked:
    others, own = pinned.at_the_limit(story=_OTHER_STORY), pinned.at_the_limit()
    named = [f"no stop of the story {_STORY} is recorded", others.sha, f"the one of the story {_STORY} has the sha256 {own.sha}"]
    return _Asked(_grant_of(others, _STORY), named)


def _an_earlier_one(pinned: _Limited) -> _Asked:
    earlier, later = pinned.at_the_limit(), pinned.at_the_limit(plain=True)
    return _Asked(_grant_of(earlier), [earlier.sha, "stopped at the limit after it", later.entry["written_at"], f"has the sha256 {later.sha}"])


def _a_counted_start_after(pinned: _Limited) -> _Asked:
    stop = pinned.at_the_limit()
    pinned.next_segment(5)
    after = pinned.started("--fix-round", "review")
    assert after.entry["failed_rounds"]["counted"] is True
    return _Asked(_grant_of(stop), [stop.sha, f"opened a fix round after it, at {after.entry['written_at']}", f"the story {_STORY} has none"])


def _no_sidecar(kind: str):
    def made(pinned: _Limited) -> _Asked:
        # Another story's sidecar of that kind is open.
        pinned.sidecar(_CLOSED_BY[kind], story=_OTHER_STORY)
        return _Asked(_close_of(), [f"there is no escalation sidecar at {pinned.impl / f'escalation-{_STORY}.json'}"])

    return made


def _of_kind(held: str):
    def made(pinned: _Limited) -> _Asked:
        pinned.sidecar(held)
        return _Asked(_close_of(), [f"escalation-{_STORY}.json holds the kind `{held}`"])

    return made


def _closed_already(kind: str):
    def made(pinned: _Limited) -> _Asked:
        pinned.closed_in_decisions(pinned.sidecar(_CLOSED_BY[kind]))
        return _Asked(_close_of(), [f"escalation-{_STORY}.json is closed already", "`.decisions.json` holds its close"])

    return made


def _unreadable_sidecar(pinned: _Limited) -> _Asked:
    pinned.impl.mkdir(parents=True, exist_ok=True)
    (pinned.impl / f"escalation-{_STORY}.json").write_text("{no object", encoding="utf-8")
    return _Asked(_close_of(), [f"escalation-{_STORY}.json cannot be read"])


_OTHER_CLOSE = {_AMENDMENT_CLOSE: _PLANNING_CLOSE, _PLANNING_CLOSE: _AMENDMENT_CLOSE}
_CLOSE_NAMES = {_AMENDMENT_CLOSE: "an-amendment-close", _PLANNING_CLOSE: "a-planning-change-close"}
_ROUND_REFUSALS = {
    "a-grant-for-a-story-with-no-pending-limit-stop": (_GRANT, _never_stopped),
    "a-second-grant-for-a-stop-already-granted": (_GRANT, _granted_already),
    "a-grant-for-a-stop-of-another-reason": (_GRANT, _of_another_reason),
    "a-grant-for-a-stop-of-another-story": (_GRANT, _of_another_story),
    "a-grant-for-an-earlier-limit-stop-while-a-later-one-is-pending": (_GRANT, _an_earlier_one),
    "a-grant-for-a-limit-stop-a-counted-start-followed": (_GRANT, _a_counted_start_after),
    **{f"{name}-with-no-sidecar": (kind, _no_sidecar(kind)) for kind, name in _CLOSE_NAMES.items()},
    **{f"{name}-with-the-sidecar-of-the-other-close": (kind, _of_kind(_CLOSED_BY[_OTHER_CLOSE[kind]])) for kind, name in _CLOSE_NAMES.items()},
    **{f"{name}-with-a-limit-stops-sidecar": (kind, _of_kind(_AT_THE_LIMIT)) for kind, name in _CLOSE_NAMES.items()},
    **{f"{name}-with-a-hand-off": (kind, _of_kind("story-decomposed")) for kind, name in _CLOSE_NAMES.items()},
    **{f"{name}-with-a-sidecar-closed-already": (kind, _closed_already(kind)) for kind, name in _CLOSE_NAMES.items()},
    **{f"{name}-with-a-sidecar-that-does-not-read": (kind, _unreadable_sidecar) for kind, name in _CLOSE_NAMES.items()},
}


def _asked(case: str, fixture, tmp_path: Path, scripts: Path = _SCRIPTS) -> tuple[subprocess.CompletedProcess, _Asked, list[str], list[dict]]:
    """The call of `case`, made with `scripts`: the finished call, what was asked, the files it changed and the entries it
    added to the step log."""
    kind, made = _ROUND_REFUSALS[case]
    pinned = _Limited(fixture, tmp_path, scripts)
    asked = made(pinned)
    call = _write(pinned, asked.answer, kind=kind)
    held, before = _entries(_log(pinned)), pinned.files()
    done = pinned.session(call).done
    return done, asked, _changed_files(before, pinned.files(), pinned), _entries(_log(pinned))[len(held) :]


def _refusal_problems(done: subprocess.CompletedProcess, changed: list[str], added: list[dict]) -> list[str]:
    """How a call differs from one refused for the state of the records, which writes nothing."""
    checks = {
        "it exits 1": done.returncode == 1,
        "it prints nothing": done.stdout == "",
        "one line says why": len(done.stderr.splitlines()) == 1 and done.stderr.startswith(_OPENING),
        "it writes nothing": (changed, added) == ([], []),
    }
    return [name for name, holds in checks.items() if not holds]


@pytest.mark.parametrize("case", list(_ROUND_REFUSALS))
def test_grant_and_close_entries_refused(case, launch_repository, tmp_path):
    done, _asked_for, changed, added = _asked(case, launch_repository, tmp_path)
    assert _refusal_problems(done, changed, added) == [], (done.stdout, done.stderr, changed)


# The check each refused case falls to, by the text a Twin takes it out of the script with: the anchor, and what is put
# in its place.
_NO_SUCH_STOP = ("        found = _no_such_stop(story, sha256)\n", "        found = None\n")
_NO_SIDECAR = ('        found = f"there is no escalation sidecar at {path}"\n', "        found = None\n")
_UNREAD_SIDECAR = ('        found = f"the escalation sidecar {path} cannot be read"\n', "        found = None\n")
_ANOTHER_KIND = ('    elif sidecar["kind"] != kind:\n', "    elif False:\n")
_CLOSED_ONE = ('    elif sidecar["state"] != "open":\n', "    elif False:\n")
_CHECKS_REMOVED = {
    "a-grant-for-a-story-with-no-pending-limit-stop": _NO_SUCH_STOP,
    "a-second-grant-for-a-stop-already-granted": ("    if stop.grant is not None:\n", "    if False:\n"),
    "a-grant-for-a-stop-of-another-reason": ("    if stop.reason != ucg_records.LIMIT_STOP:\n", "    if False:\n"),
    "a-grant-for-a-stop-of-another-story": (
        "stop for stop in _stops(call.common_dir, sha256) if stop.story == story]\n",
        "stop for stop in _stops(call.common_dir, sha256)]\n",
    ),
    "a-grant-for-an-earlier-limit-stop-while-a-later-one-is-pending": ("    if stop.stopped_again is not None:\n", "    if False:\n"),
    "a-grant-for-a-limit-stop-a-counted-start-followed": ("    if stop.went_on is not None:\n", "    if False:\n"),
    **{f"{name}-with-no-sidecar": _NO_SIDECAR for name in _CLOSE_NAMES.values()},
    **{f"{name}-with-the-sidecar-of-the-other-close": _ANOTHER_KIND for name in _CLOSE_NAMES.values()},
    **{f"{name}-with-a-limit-stops-sidecar": _ANOTHER_KIND for name in _CLOSE_NAMES.values()},
    # A hand-off is neither of the kind nor open: its kind is the check met first, and the one removed takes both.
    **{
        f"{name}-with-a-hand-off": ('    elif sidecar["kind"] != kind:\n        found =', '    elif sidecar["kind"] != kind:\n        _ =')
        for name in _CLOSE_NAMES.values()
    },
    **{f"{name}-with-a-sidecar-closed-already": _CLOSED_ONE for name in _CLOSE_NAMES.values()},
    **{f"{name}-with-a-sidecar-that-does-not-read": _UNREAD_SIDECAR for name in _CLOSE_NAMES.values()},
}


@pytest.mark.parametrize("case", list(_ROUND_REFUSALS))
def test_grant_and_close_entries_twin(case, launch_repository, tmp_path):
    line, instead = _CHECKS_REMOVED[case]
    scripts = _copy_of_scripts(tmp_path / "sample-skill-root")
    source = (scripts / _WRITER).read_text(encoding="utf-8")
    assert source.count(line) == 1, line
    (scripts / _WRITER).write_text(source.replace(line, instead), encoding="utf-8")
    done, asked, changed, added = _asked(case, launch_repository, tmp_path, scripts)
    assert done.returncode == 0, done.stderr
    # The entry the shipped script refuses is written, so the check of the refused case reports it.
    kind, _made = _ROUND_REFUSALS[case]
    assert [(entry["entry"], entry["story"], entry["answer"]) for entry in added] == [(kind, _STORY, asked.answer)]
    assert _refusal_problems(done, changed, added) == ["it exits 1", "it prints nothing", "one line says why", "it writes nothing"]


_ANSWERS_A_STOP = "A grant answers a pending limit stop, which `/ucg-resolve` lists: "
_ANSWERED_BY = {
    _AMENDMENT_CLOSE: f"An amendment close answers an open `{_AMENDMENT}` escalation of the story",
    _PLANNING_CLOSE: f"A planning-change close answers an open `{_PLANNING}` escalation of the story",
}
_NOT_AGAIN = "Do not make the same call again"


@pytest.mark.parametrize("case", list(_ROUND_REFUSALS))
def test_grant_and_close_entries_name_exits(case, launch_repository, tmp_path):
    kind, _made = _ROUND_REFUSALS[case]
    done, asked, _changed, _added = _asked(case, launch_repository, tmp_path)
    [line] = done.stderr.splitlines()
    assert line.startswith(_OPENING), line
    assert [words for words in (*asked.names, _ANSWERS_A_STOP if kind == _GRANT else _ANSWERED_BY[kind]) if words not in line] == [], line
    # The one refusal whose way out leads back to the same call says so, and no other does.
    if case.endswith("does-not-read"):
        assert "put back a file that reads" in line and line.endswith("Once that is cleared, make the same call again.") and _NOT_AGAIN not in line
    else:
        assert line.endswith(f"{_NOT_AGAIN}.") and line.count("the same call again") == 1, line
    if case.endswith("closed-already"):
        assert "delete that sidecar" in line, line


# Beside the named tests: the closes as written, and what each reads.


# The implementation-artifacts folder as the segment's record holds it.
_FOLDERS = {
    "an-absolute-folder": None,
    "a-folder-under-the-project-root-token": "{project-root}/_bmad-output/implementation-artifacts",
    "a-folder-relative-to-the-project": "_bmad-output/implementation-artifacts",
}


@pytest.mark.parametrize("kind", list(_CLOSED_BY))
@pytest.mark.parametrize("case", list(_FOLDERS))
def test_a_close_written_while_its_sidecar_is_open(case, kind, launch_repository, tmp_path):
    pinned = _Limited(launch_repository, tmp_path, folder=_FOLDERS[case])
    stop = pinned.at_the_limit()
    pinned.sidecar(_CLOSED_BY[kind])
    _recorded(pinned, _close_of(), kind, story=_STORY)
    # The step leaves the sidecar where it is, and the story's next start finds the reset.
    assert (pinned.impl / f"escalation-{_STORY}.json").is_file()
    if case == "an-absolute-folder":
        (pinned.impl / f"escalation-{_STORY}.json").unlink()
        after = pinned.started()
        assert (after.entry["failed_rounds"]["count"], after.entry["failed_rounds"]["resets"]) == (0, 1)
        # The count restarted after the stop, so the story needs no grant for it.
        assert stop.entry["failed_rounds"]["resets"] == 0 and pinned.listed() == []


@pytest.mark.parametrize("case", ["in-the-checkout-the-call-is-made-from", "from-a-folder-below-its-top", "a-relative-folder-from-below-its-top"])
def test_a_close_looks_in_the_checkout_of_its_call(case, launch_repository, tmp_path):
    """A linked worktree has an artifacts folder of its own, where the call made there looks."""
    held = "a-folder-relative-to-the-project" if case.startswith("a-relative") else "a-folder-under-the-project-root-token"
    pinned = _Limited(launch_repository, tmp_path, folder=_FOLDERS[held])
    pinned.sidecar(_AMENDMENT)
    cwd = pinned.repo / "_bmad-output"
    if case.startswith("in-the-checkout"):
        cwd = tmp_path / "sample-checkout"
        _git_helper().git(pinned.repo, "worktree", "add", "-q", "--detach", str(cwd))
    words = [str(pinned.script.with_name(_WRITER)), "--kind", _AMENDMENT_CLOSE, "--answer-file", str(_answer_file(pinned, _close_of()))]
    done = pinned.session(pinned.call(words, cwd)).done
    if case.startswith("in-the-checkout"):
        elsewhere = cwd / "_bmad-output" / "implementation-artifacts" / f"escalation-{_STORY}.json"
        assert done.returncode == 1 and f"there is no escalation sidecar at {elsewhere}" in done.stderr, done.stderr
        return
    assert done.returncode == 0, done.stderr


@pytest.mark.parametrize("made_in", ["the-main-checkout-after-a-launch-in-the-worktree", "the-worktree-beside-the-main-checkouts-folder"])
def test_a_close_beside_the_recorded_folder_of_another_checkout(made_in, launch_repository, tmp_path):
    """The segment record names the folder of one checkout by its path, and a call made in the other one looks for the
    sidecar at that folder's place there."""
    pinned = _Limited(launch_repository, tmp_path)
    worktree, place = tmp_path / "sample-checkout", pinned.impl.relative_to(pinned.repo)
    _git_helper().git(pinned.repo, "worktree", "add", "-q", "--detach", str(worktree))
    own, other = worktree, pinned.repo
    if made_in.startswith("the-main-checkout"):
        own, other = other, own
        # What a segment launch in the worktree records.
        _records()
        from lib import launch_steps

        record = pinned.state_root / "segments" / pinned.segment / "segment.jsonl"
        _append(record, {"entry": "sample-arming", **launch_steps.armed_fields(worktree), "workflow_values": {"implementation_artifacts": str(worktree / place)}})
    pinned.impl = other / place
    pinned.sidecar(_AMENDMENT)
    words = [str(pinned.script.with_name(_WRITER)), "--kind", _AMENDMENT_CLOSE, "--answer-file", str(_answer_file(pinned, _close_of()))]
    done = pinned.session(pinned.call(words, own)).done
    looked = Path(os.path.realpath(own)) / place / f"escalation-{_STORY}.json"
    assert done.returncode == 1 and f"there is no escalation sidecar at {looked}" in done.stderr, done.stderr
    pinned.impl.joinpath(looked.name).unlink()
    pinned.impl = own / place
    pinned.sidecar(_AMENDMENT)
    done = pinned.session(pinned.call(words, own)).done
    assert done.returncode == 0, done.stderr


@pytest.mark.parametrize("held", ["no-such-key", "an-empty-text", "no-text"])
@pytest.mark.parametrize("kind", list(_CLOSED_BY))
def test_a_close_with_no_folder_on_record(kind, held, launch_repository, tmp_path):
    values = {"no-such-key": {}, "an-empty-text": {"implementation_artifacts": ""}, "no-text": {"implementation_artifacts": 7}}[held]
    pinned = _Pinned(launch_repository, tmp_path, values=values)
    call = _write(pinned, _close_of(), kind=kind)
    before = pinned.files()
    done = pinned.session(call).done
    assert _refusal_problems(done, _changed_files(before, pinned.files(), pinned), _entries(_log(pinned))) == [], done.stderr
    assert f"the record of the segment {pinned.segment} holds no folder under `implementation_artifacts`" in done.stderr
    assert "declare the boundary in `/ucg-resolve`" in done.stderr and done.stderr.endswith("make the same call again.\n")


@pytest.mark.parametrize("asked", ["the-listing", _GRANT, *_CLOSED_BY])
def test_with_no_segment_record_that_reads(asked, launch_repository, tmp_path):
    """With no segment record to read, what is pending is not known: no call reads it as nothing pending."""
    pinned = _Limited(launch_repository, tmp_path)
    stop = pinned.at_the_limit()
    pinned.sidecar(_CLOSED_BY.get(asked, _AMENDMENT))
    call = pinned.listing() if asked == "the-listing" else _write(pinned, _grant_of(stop) if asked == _GRANT else _close_of(), kind=asked)
    (pinned.state_root / "segments").rename(pinned.state_root / "sample-segments")
    before = pinned.files()
    done = pinned.session(call).done
    assert _refusal_problems(done, _changed_files(before, pinned.files(), pinned), _entries(_log(pinned))) == [], done.stderr
    assert f"no segment record under {pinned.state_root} can be read" in done.stderr and "run preflight" in done.stderr


# What a form refusal says, and each answer that is refused for its form: the kind, and the answer, {sha} standing for
# the sha256 of the story's pending stop.
_GRANT_FORM = "whose first line is `story: <story key>`, whose second line is `stop: <sha256>`"
_CLOSE_FORM_OF = {
    _AMENDMENT_CLOSE: "the amendment close takes an answer whose first line is `story: <story key>`",
    _PLANNING_CLOSE: "the planning-change close takes an answer whose first line is `story: <story key>`",
}
_WRONG_FORMS = {
    "a-grant-with-another-first-line": (_GRANT, f"red: {_STORY}\nstop: {{sha}}\nSample.\n"),
    "a-grant-with-another-second-line": (_GRANT, f"story: {_STORY}\nstory: {{sha}}\nSample.\n"),
    "a-grant-with-the-two-lines-turned-round": (_GRANT, f"stop: {{sha}}\nstory: {_STORY}\nSample.\n"),
    "a-grant-with-no-story": (_GRANT, "story: \nstop: {sha}\nSample.\n"),
    "a-grant-with-a-sha256-cut-short": (_GRANT, f"story: {_STORY}\nstop: 0123456789ab\nSample.\n"),
    "a-grant-with-a-longer-sha256": (_GRANT, f"story: {_STORY}\nstop: {{sha}}0\nSample.\n"),
    "a-grant-with-a-sha256-in-capitals": (_GRANT, f"story: {_STORY}\nstop: {'AB' * 32}\nSample.\n"),
    "a-grant-with-no-words": (_GRANT, f"story: {_STORY}\nstop: {{sha}}\n \t\n"),
    "a-grant-with-words-nobody-sees": (_GRANT, f"story: {_STORY}\nstop: {{sha}}\n\u200b\n"),
    "a-grant-of-two-lines": (_GRANT, f"story: {_STORY}\nstop: {{sha}}"),
    "a-grant-of-one-line": (_GRANT, f"story: {_STORY}"),
    "a-grant-with-a-path-as-its-story": (_GRANT, f"story: ../{_STORY}\nstop: {{sha}}\nSample.\n"),
    **{
        f"{_CLOSE_NAMES[kind]}-{name}": (kind, answer)
        for kind in _CLOSED_BY
        for name, answer in {
            "with-another-first-line": f"stop: {_STORY}\nSample.\n",
            "with-no-story": "story:  \nSample.\n",
            "with-no-words": f"story: {_STORY}\n \n",
            "with-words-nobody-sees": f"story: {_STORY}\n\ufeff\n",
            "of-one-line": f"story: {_STORY}",
            "with-a-slash-in-its-story": f"story: sample/{_STORY}\nSample.\n",
            "with-a-backslash-in-its-story": f"story: sample\\{_STORY}\nSample.\n",
            "with-two-dots-as-its-story": "story: ..\nSample.\n",
            "with-one-dot-as-its-story": "story: .\nSample.\n",
            "with-a-nul-in-its-story": f"story: {_STORY}\0x\nSample.\n",
        }.items()
    },
}


@pytest.mark.parametrize("case", list(_WRONG_FORMS))
def test_a_round_answer_in_another_form(case, launch_repository, tmp_path):
    kind, answer = _WRONG_FORMS[case]
    pinned = _Limited(launch_repository, tmp_path)
    stop = pinned.at_the_limit()
    pinned.sidecar(_CLOSED_BY.get(kind, _AT_THE_LIMIT))
    call = _write(pinned, answer.replace("{sha}", stop.sha), kind=kind)
    before = pinned.files()
    done = pinned.session(call).done
    assert (done.returncode, done.stdout, len(done.stderr.splitlines())) == (2, "", 1), done.stderr
    assert done.stderr.startswith(_OPENING) and (_GRANT_FORM if kind == _GRANT else _CLOSE_FORM_OF[kind]) in done.stderr
    assert "not blank" in done.stderr and "a plain file-name component" in done.stderr
    assert _changed_files(before, pinned.files(), pinned) == []


@pytest.mark.parametrize("kind", [_GRANT, *_CLOSED_BY])
def test_white_space_around_the_key_is_no_part_of_it(kind, launch_repository, tmp_path):
    pinned = _Limited(launch_repository, tmp_path)
    stop = pinned.at_the_limit()
    pinned.sidecar(_CLOSED_BY.get(kind, _AT_THE_LIMIT))
    named = {"stop_sha256": stop.sha} if kind == _GRANT else {}
    second = f"stop:\t {stop.sha} \r\n" if kind == _GRANT else ""
    _recorded(pinned, f"story: \t{_STORY}  \n{second}{_ROUND_WORDS}", kind, story=_STORY, **named)


def test_each_story_has_its_own_pending_stop(launch_repository, tmp_path):
    """Two stories stopped across two segments: the grant of one, and the other story's counted start, touch the other's
    stop in nothing; a plain start that stops again takes the earlier stop's place; and a stop in the next segment
    stands beside one of the segment before."""
    pinned = _Limited(launch_repository, tmp_path)
    first, other = pinned.at_the_limit(), pinned.at_the_limit(story=_OTHER_STORY)
    assert pinned.listed() == [_item(first), _item(other)]
    again = pinned.at_the_limit(plain=True)
    assert again.entry["failed_rounds"]["fix_round"] is None
    assert pinned.listed() == [_item(other), _item(again)]
    pinned.next_segment(2)
    _granted(pinned, other)
    assert pinned.listed() == [_item(again)]
    pinned.started("--fix-round", "review", story=_OTHER_STORY)
    later = pinned.at_the_limit(story=_OTHER_STORY)
    assert later.segment != again.segment and pinned.listed() == [_item(again), _item(later)]
    assert (_item(later)["limit"], _item(later)["count"], _item(again)["limit"]) == (2, 2, 1)
    # An entry of another kind that names both answers neither.
    _by_hand(pinned, json.dumps({"schema": 1, "entry": "sample-step", "story": _STORY, "stop_sha256": again.sha}) + "\n")
    assert pinned.listed() == [_item(again), _item(later)]
    # A grant of the other story that names this one's stop, added by hand, leaves this one's pending, and restarts the
    # other story's count, whose stop needs no grant after it.
    _by_hand(pinned, json.dumps({"schema": 1, "entry": _GRANT, "story": _OTHER_STORY, "stop_sha256": again.sha}) + "\n")
    assert pinned.listed() == [_item(again)]
    # A grant of its own does answer it, whatever else the line leaves out, and the refusal of a second says so.
    _by_hand(pinned, json.dumps({"schema": 1, "entry": _GRANT, "story": _STORY, "stop_sha256": again.sha}) + "\n")
    assert pinned.listed() == []
    done = pinned.session(_write(pinned, _grant_of(again), kind=_GRANT)).done
    assert done.returncode == 1 and "written at a time its entry does not give" in done.stderr, done.stderr
    # A counted start of a story leaves none of its stops pending, one no grant named included.
    assert pinned.started("--fix-round", "review", story=_OTHER_STORY).entry["failed_rounds"]["counted"] is True
    assert pinned.listed() == []


# ---------------------------------------------------------------------------
# What the listing and the grant read, and the listing's call
# ---------------------------------------------------------------------------


def _bad_line(path: Path) -> None:
    path.write_bytes(b"no entry\n" + (path.read_bytes() if path.exists() else b""))


def _newer_line(path: Path) -> None:
    path.write_bytes((path.read_bytes() if path.exists() else b"") + b'{"schema":2}\n')


def _a_pipe(path: Path) -> None:
    path.unlink(missing_ok=True)
    os.mkfifo(path)


def _a_folder(path: Path) -> None:
    path.unlink(missing_ok=True)
    path.mkdir()


def _a_link_to_nothing(path: Path) -> None:
    path.unlink(missing_ok=True)
    path.symlink_to(path.with_name("sample-nothing"))


def _changed_entry(**changed):
    """The last entry of the log changed in the fields `changed`."""

    def change(path: Path) -> None:
        *lines, last = path.read_bytes().splitlines(keepends=True)
        path.write_bytes(b"".join(lines) + json.dumps({**json.loads(last), **changed}).encode("utf-8") + b"\n")

    return change


_BADLY_SHAPED = "in a shape this release does not read"
# What stands at a record's place, and what the refusal says of it, for each of the records read.
_STANDS = {
    "a-line-that-does-not-read": (_bad_line, "line 1 is not a whole entry"),
    "a-line-of-a-newer-release": (_newer_line, "a newer UCG release wrote this record"),
    "a-pipe": (_a_pipe, "it is no regular file"),
    "a-folder": (_a_folder, "it is no regular file"),
    "a-link-to-nothing": (_a_link_to_nothing, "it links to nothing"),
}
_TIP_ENTRIES = {
    "the-tip-record-a-start-with-no-story": (_changed_entry(story=None), _BADLY_SHAPED),
    "the-tip-record-a-stop-that-is-no-object": (_changed_entry(failed_round_stop="limit"), _BADLY_SHAPED),
    "the-tip-record-a-count-of-another-shape": (_changed_entry(failed_rounds={"count": 1}), _BADLY_SHAPED),
}
_UNREAD_RECORDS = {
    **{f"{record}-{name}": (record, *stands) for record in ("the-tip-record", "the-step-log") for name, stands in _STANDS.items()},
    **{name: ("the-tip-record", *stands) for name, stands in _TIP_ENTRIES.items()},
}


@pytest.mark.parametrize("asked", ["the-listing", "the-grant"])
@pytest.mark.parametrize("case", list(_UNREAD_RECORDS))
def test_a_record_that_does_not_read_is_never_nothing_pending(case, asked, launch_repository, tmp_path):
    record, change, words = _UNREAD_RECORDS[case]
    pinned = _Limited(launch_repository, tmp_path)
    stop = pinned.at_the_limit()
    path = pinned.tip() if record == "the-tip-record" else _log(pinned)
    path.parent.mkdir(exist_ok=True)
    change(path)
    call = pinned.listing() if asked == "the-listing" else _write(pinned, _grant_of(stop), kind=_GRANT)
    stands = os.lstat(path)[:7]
    done = pinned.session(call).done
    assert (done.returncode, done.stdout) == (1, ""), done.stderr
    [line] = done.stderr.splitlines()
    assert line.startswith(_OPENING) and str(path) in line and words in line, line
    assert line.endswith("Once that is cleared, make the same call again.")
    assert os.lstat(path)[:7] == stands


def test_a_start_a_record_that_did_not_read_stopped_is_passed_over(launch_repository, tmp_path):
    """Such a start holds no count: it neither answers the limit stop before it nor keeps the listing from reading it."""
    pinned = _Limited(launch_repository, tmp_path)
    stop = pinned.at_the_limit()
    log = _log(pinned)
    log.parent.mkdir(exist_ok=True)
    log.write_bytes(b"no entry\n")
    unread = pinned.started(code=1)
    assert unread.entry["failed_rounds"] is None and unread.entry["failed_round_stop"]["reason"] == "unreadable-record"
    log.unlink()
    assert pinned.listed() == [_item(stop)]


@pytest.mark.parametrize("case", ["two-listings-in-one-session", "a-listing-then-a-grant"])
def test_the_listing_takes_the_slot_of_its_call(case, launch_repository, tmp_path):
    """The guard refuses a call while the slot of the one before stands, so a listing that left its own would block it."""
    pinned = _Limited(launch_repository, tmp_path)
    stop = pinned.at_the_limit()
    then = pinned.listing() if case.startswith("two") else _write(pinned, _grant_of(stop), kind=_GRANT)
    pinned.launched(pinned.listing(), then)
    assert not list(pinned.slots.glob("*.json"))
    # With no slot of its own, the call is refused, as each call of the script is.
    words = [str(pinned.script.with_name(_WRITER)), "--pending-limit-stops"]
    done = pinned.session(pinned.command(words)).done
    assert (done.returncode, done.stdout) == (1, "") and "handoff" in done.stderr, done.stderr


def test_the_listing_takes_no_agents_call(launch_repository, tmp_path):
    """The guard refuses the listing from an agent, as it refuses every call of the script."""
    pinned = _Limited(launch_repository, tmp_path)
    words = [str(pinned.script.with_name(_WRITER)), "--pending-limit-stops"]
    done = pinned.session(pinned.guard(words, agent_id="sample-agent", agent_type="general-purpose")).done
    assert json.loads(done.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"


@pytest.mark.parametrize("beside", ["--kind", "--answer-file"])
def test_the_listing_is_asked_for_alone(beside, launch_repository, tmp_path):
    pinned = _Limited(launch_repository, tmp_path)
    value = _GRANT if beside == "--kind" else str(_answer_file(pinned, "Sample.\n"))
    call = pinned.call([str(pinned.script.with_name(_WRITER)), "--pending-limit-stops", beside, value])
    done = pinned.session(call).done
    assert (done.returncode, done.stdout) == (2, "") and "usage:" in done.stderr
    assert "--pending-limit-stops is taken alone" in done.stderr


@pytest.mark.parametrize("left_out", ["--kind", "--answer-file", "both"])
def test_the_options_of_a_write_stay_required(left_out, launch_repository, tmp_path):
    pinned = _Limited(launch_repository, tmp_path)
    given = {"--kind": _GRANT, "--answer-file": str(_answer_file(pinned, "Sample.\n"))}
    words = [word for option, value in given.items() if left_out not in (option, "both") for word in (option, value)]
    done = pinned.session(pinned.call([str(pinned.script.with_name(_WRITER)), *words])).done
    missing = "--kind, --answer-file" if left_out == "both" else left_out
    assert (done.returncode, done.stdout) == (2, "") and f"the following arguments are required: {missing}\n" in done.stderr


_SPELLS_NONE = ["the-script-spells-neither", *(f"seeded-a-{place}-that-spells-one" for place in ("message", "comment", "docstring"))]


@pytest.mark.parametrize("case", _SPELLS_NONE)
def test_the_writer_takes_the_escalation_kinds_from_the_vocabulary(case):
    source = (_SCRIPTS / _WRITER).read_text(encoding="utf-8")
    if case.startswith("seeded"):
        source += {
            "message": f"\n\ndef _sample():\n    raise CallSpent('no {_AMENDMENT} escalation')\n",
            "comment": f"\n# {_PLANNING}\n",
            "docstring": f'\n\ndef _sample():\n    """An {_AMENDMENT} escalation."""\n',
        }[case.split("-")[2]]
    spelled = [kind for kind in _CLOSED_BY.values() if kind in source]
    assert len(spelled) == (1 if case.startswith("seeded") else 0)
    if not case.startswith("seeded"):
        # The kinds of the steps are the vocabulary's too: no string of the code is one of them alone.
        texts = {node.value for node in ast.walk(ast.parse(source)) if isinstance(node, ast.Constant)}
        assert texts & {_GRANT, _AMENDMENT_CLOSE, _PLANNING_CLOSE} == set()
        _records()
        import resolve_write

        assert {_GRANT, _AMENDMENT_CLOSE, _PLANNING_CLOSE} <= set(resolve_write.STEPS)


@pytest.mark.parametrize("case", ["a-kind-no-escalation-answers", "a-kind-two-escalations-answer"])
def test_a_vocabulary_the_closes_cannot_be_read_from_fails_at_load(case, tmp_path):
    scripts = _copy_of_scripts(tmp_path / "sample-skill-root")
    vocabulary = scripts / "lib" / "vocab.py"
    source, line = vocabulary.read_text(encoding="utf-8"), f'    "{_AMENDMENT}",\n'
    assert source.count(line) == 1
    vocabulary.write_text(source.replace(line, "" if case.startswith("a-kind-no") else line + '    "ac-amendment-sample",\n'), encoding="utf-8")
    done = subprocess.run([sys.executable, *_KERNEL_FLAGS, str(scripts / _WRITER), "--help"], cwd=tmp_path, capture_output=True, text=True, timeout=120)
    assert done.returncode != 0 and "ValueError" in done.stderr, done.stderr
