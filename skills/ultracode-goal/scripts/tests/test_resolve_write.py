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
- Beside those: a line the operator added by hand with no line feed stays an
  entry of its own, a piece an append cut off is named by the next write, the
  operator's own bad line is refused, the order of a write's acts and the locks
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
import subprocess
import sys
import textwrap
from datetime import datetime, timezone
from pathlib import Path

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
# is held, one that tells each file opened after it, and two that return what no line of a log can hold.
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


STEPS: dict[str, Callable[[Call], Step]] = {
    "sample-step": _sample_step,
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


_NAMES_THEM = "launch_steps.RECORDS_KEY: named,\n"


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
    pinned = _Pinned(launch_repository, tmp_path, _with_steps(tmp_path, _NAMES_THEM, _NAMES_THEM.replace("named,", "named[1:],")))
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
        # A piece is no entry: the same call made again records the decision.
        assert (done.returncode, done.stdout) == (1, "") and "recorded no decision: sample words. " in done.stderr
        return
    _stands(done, pinned, "sample words", records=())
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", launch_base(pinned))
    launch_steps, _ = _library()
    common_dir = Path(os.path.realpath(pinned.repo / ".git"))
    assert [entry["answer"] for entry in launch_steps.step_log_entries(common_dir)] == ["sample-keep\n"]


# ---------------------------------------------------------------------------
# Where the entries are listed
# ---------------------------------------------------------------------------


def _launches(pinned: _Pinned) -> dict:
    """What the next segment launch printed, made with nothing on its standard input to answer a question with. It has no
    word of its own beside that: not on stderr, and no request to confirm an entry in what it printed."""
    done = pinned.fixture.run(script=pinned.script.with_name("preflight_check.py"), kernel_form=True, stdin=subprocess.DEVNULL)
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
        with pytest.raises(record_io.RecordError, match="line 2 is not a whole entry.*; mend or remove that line, outside the session$"):
            launch_steps.step_log_entries(common_dir)
    expected = ["sample-first\n", *[None] * added]
    for answer in ("sample-second\n", "sample-third\n"):
        before = _log(pinned).read_bytes()
        pinned.launched(_write(pinned, answer, kind="sample-bare-step"))
        after = _log(pinned).read_bytes()
        assert after.startswith(before) and len(after) > len(before)
        expected.append(answer)
        assert [entry.get("answer") for entry in launch_steps.step_log_entries(common_dir)] == expected
    # A declaration the operator added by hand waits for a launch, as it did before the writes.
    pending = [entry for entry, _ in launch_steps.pending_entries(common_dir)]
    assert pending == [json.loads(_BY_HAND)] * added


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
    "a-step-whose-entry-is-no-line-of-a-log": ("sample-unwritable-entry", "sample-keep", None, None, 1, "holds no top-level cut_line key"),
    "a-step-whose-last-record-is-no-line-of-a-log": ("sample-unwritable-record", "sample-keep", None, None, 1, "holds no top-level cut_line key"),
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
    if change is not None or isinstance(answer, bytes) or not answer.strip():
        assert (str(file) in line) is (code == 1)
    if held == _BAD and code == 1 and change is None:
        assert "mend or remove that line, outside the session" in line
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
# it, and whose line of the boundary pass looks at its file; and the one writer, whose step of a boundary declaration
# looks at it first, whose step of a broken-state ruling names it in a refusal, and whose step of a pin break looks at
# it, and closes its end, before it reads it for a ruling that waits (_unconsumed_breaks), and names it in the refusal of
# one. The health check's parser names a subcommand `queue`, which writes a file of its own.
_PLACES = {
    (_RECORDS, "the module"),
    (_RECORDS, "failed_rounds"),
    (f"{_HOOKS}/guard_pretooluse.py", "the module"),
    (f"{_HOOKS}/guard_pretooluse.py", "operator_appends"),
    (f"{_HOOKS}/budget_stop.py", "the module"),
    ("ultracode-goal/scripts/lib/pin_common.py", "operator_appends"),
    ("ultracode-goal/scripts/lib/launch_steps.py", "step_log_entries"),
    ("ultracode-goal/scripts/lib/metrics_sources.py", "the module"),
    ("ultracode-goal/scripts/lib/segment_summary.py", "the module"),
    ("ultracode-goal/scripts/lib/segment_summary.py", "_empty_step_log"),
    ("ultracode-goal/scripts/lib/segment_summary.py", "_step_log_lines"),
    ("ultracode-goal/scripts/lib/segment_summary.py", "_boundary_pass_lines"),
    ("ultracode-goal/scripts/health_check_fp.py", "main"),
    (f"ultracode-goal/scripts/{_WRITER}", "_boundary"),
    (f"ultracode-goal/scripts/{_WRITER}", "_broken_state"),
    (f"ultracode-goal/scripts/{_WRITER}", "_unconsumed_breaks"),
    (f"ultracode-goal/scripts/{_WRITER}", "_pin_break"),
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
_INTEGRITY_EXITS = "restoring the input, a re-pin, a tip ruling or a readable code host"
_CLOSE_FORM = "`red: <RED id>`"
# Each close refused: the answer ({id} the first RED's id), what the step log holds first, the exit code and what the
# refusal says. The last ones hold two reasons at once, the one the script meets first told.
_CLOSES_REFUSED = {
    "an-integrity-red": (f"red: {_INTEGRITY_ID}\n{_SAMPLE_RULING}", None, 2, _INTEGRITY_EXITS),
    "an-id-of-no-red-form": (f"red: undecided-product:docs/sample-prd.md\n{_SAMPLE_RULING}", None, 2, _CLOSE_FORM),
    "no-words-after-the-id": ("red: {id}\n \n", None, 2, _CLOSE_FORM),
    "no-line-after-the-id": ("red: {id}", None, 2, _CLOSE_FORM),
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
