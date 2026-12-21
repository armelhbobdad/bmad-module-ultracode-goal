#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""Record an operator's decision: the one writer of the step log and of the records an attended step writes.

Usage, as one tool call of the session the operator answers in, from inside the
checkout:

    <start path> -I -S -B <skill-root>/scripts/resolve_write.py --kind KIND --answer-file PATH

``KIND`` names the step the operator answered, a row of ``STEPS``. ``PATH`` is
the file that holds the answer, word for word, which the session writes first
with the Write tool. The answer comes in that file alone: UCG's guard lets
through no kernel call that holds a redirection, a pipe, a heredoc or a line
break, so it fits neither standard input nor an argument.

``STEPS`` maps each kind to the function of its step, which takes a ``Call``
(the repository's common dir, the session and the answer), checks the answer
and returns a ``Step``: the entry's own fields, and the records it writes, each
one line of a log under the state root. The function runs under the launch lock,
and raises ``AnswerRefused`` for an answer the step does not take,
``WriteRefused`` for a state of the repository that keeps it from being recorded,
and ``CallSpent`` for one whose way out does not lead back to the same call.

``pin-break-ruling`` is the pin break: a pinned input changed inside a segment,
and the operator wants the change now, under the same segment. The step takes the
two classes of ``PIN_BREAK_CLASSES``, and refuses once the pin history holds a pin
break of the current segment. The answer's first line is ``class: <class>``, its
second ``boundary: <boundary>``, and everything after the second line is the
operator's written ruling, kept as given. White space around the class and around
the boundary is no part of either. The boundary is the key of the story the break
stands after, or the operator's own words where no story of the segment has
closed. It is checked to stand on that one line and not to be blank, and is
compared with no record. The entry holds ``segment``, the current one,
``ruling_class``, ``boundary`` and ``ruling``, and the step writes no record
beside it. The next launch writes the new pin (preflight_check.py).

``boundary-declaration`` ends the current segment. Its answer is the operator's
own words, kept as given: any text that is not blank declares the boundary. The
step writes the four records of ``lib/boundary.py`` (the stored summary, the end
plan-row record, the segment's closing entry and its ``boundary`` entry), and its
step-log entry holds ``segment``, the one it ends. It refuses a segment whose
launch did not complete, a second declaration before a launch consumed the first,
a record it needs that is absent or does not read, and a live run of another
session in the middle of a story. The guard refuses this script from a subagent,
a headless run and a session in the middle of a story, whatever the step. The
next launch opens the next segment (preflight_check.py).

The script takes the handoff slot the guard wrote for this very call first
(``take_handoff`` in ``lib/ucg_records.py``), which names the session. Then,
holding the launch lock, it closes the step log's end
(``record_io.end_operator_log``): a last line the operator added by hand with no
line feed gets one, a piece an earlier append cut off is named, and a step log
that does not read is refused before any record is written. It appends each record
the step writes, and last the step's entry to the step log,
``resolve/step-log.jsonl`` under the state root:

- ``entry``, the kind, ``written_at`` and ``session_id``, the slot's session;
- ``records``, each record written: its log, from the state root, and the sha256
  of its line;
- ``answer``, the file's text as it stands;
- the step's own fields, none of which replaces one of those.

A record with no entry that names it counts for nothing where it is read
(``launch_steps.attested``). So a call stopped between its records and its entry
decided nothing, and the same call made again records the decision: a record its
step finds as the stopped call left it is named as it stands, and is not appended
a second time. The script reads its own records back by that rule before it says
they are written. It never changes an earlier line. The next segment launch and
the close of the Epic list the entries written since the last pin.

It prints one JSON object: ``entry``, the entry as written, ``step_log``,
the file it stands in, and each record the step shows the operator, under its own
kind: the ``boundary`` entry of a declaration. Exit 0 then. Exit 1 on a refusal,
whose reason is on stderr: no slot, an answer file that is absent, no regular
file, no UTF-8 text or blank, a second pin break of a segment, a pin break asked
for where either pin-history copy is absent or does not read, a boundary
declaration ``lib/boundary.py`` refuses, a step log that does not read, a write
that failed. Exit 2 on a kind the table does not hold, an answer the step does
not take and arguments it does not take. None of those records a decision. One
over a step log that does not read may leave that log's lock file,
``resolve/step-log.jsonl.lock``, empty, and a declaration refused over one that
ended in a piece leaves the entry that names the piece.

Exit 1 too where the entry stands in the step log and the call failed all the
same: the write of the entry failed once the whole of it was there, the records
could not be read back, or the step log does not name one of them. The line on
stderr then says where the entry and its records stand and what failed, and not
to make the same call again, which would record the decision twice. Stdlib only.
"""

from __future__ import annotations

import sys

# On native Windows the script refuses before anything else runs. Its own
# folder goes first on sys.path, from __file__ alone (left where it is when it
# is first already), so that `lib` is the kernel's own package wherever the
# script is started or loaded from.
if sys.path[:1] != [__file__.rpartition("\\" if __file__.rfind("\\") > __file__.rfind("/") else "/")[0]]:
    sys.path.insert(0, __file__.rpartition("\\" if __file__.rfind("\\") > __file__.rfind("/") else "/")[0])
from lib import native_windows

native_windows.refuse(1)

# Then it refuses on a Python outside the tested range and, on a repository
# a launch pinned, any start but the kernel start form (lib/start_check.py).
from lib import start_check

start_check.version(1, __file__)
start_check.self_check(1, __file__)

import argparse
import json
import os
import stat
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from lib import boundary, launch_steps, pin_common, record_io, ucg_records

_NOTHING = "resolve_write.py recorded no decision"


class AnswerRefused(Exception):
    """A kind the table does not hold, or an answer its step does not take: the message says what it takes."""


class WriteRefused(Exception):
    """A decision that cannot be recorded as things stand: the message says why, and the way out."""


class CallSpent(Exception):
    """A decision that is not recorded, and whose way out does not lead back to the same call: the message says why, the
    way out, and not to make that call again."""


class EntryStands(Exception):
    """A call that failed with its entry in the step log: the message says where that and its records stand, and what
    failed."""


class Call(NamedTuple):
    """What a step's function takes: the git common dir, the session of the handoff slot, and the answer as given."""

    common_dir: Path
    session_id: str
    answer: str


class Record(NamedTuple):
    """A record a step writes: the log it goes into, a file under the state root, and the whole of its line; whether that
    line stands there already, so that it is named and not appended; and whether the call prints it."""

    log: Path
    entry: dict
    stands: bool = False
    shown: bool = False


class Step(NamedTuple):
    """What a step's function returns: the step-log entry's own fields, and the records the step writes, in order."""

    fields: dict
    records: list[Record]


# The classes of defect a pin break is for, and what each is.
PIN_BREAK_CLASSES = {
    "integrity-defect": (
        "a defect that lets an unchecked tree reach the Epic branch, lets a judge input be forged or skipped, moves the "
        "Epic branch or a protected branch outside a guarded commit or a landing, or lets a P0 criterion defer"
    ),
    "stops-every-story": "a defect that stops every story of the segment",
}
# The reasons of the `ruling` entries a re-arm writes in the pin history (rearm.py). An entry of any other reason, or of
# none, is a pin break.
_REARMED = ("interpreter-gone", "hooks-rearmed")


def _pin_break_answer(answer: str) -> tuple[str, str, str]:
    """The class, the boundary and the ruling of a pin break, read from the lines of `answer`, each ended by a line feed."""
    lines = answer.split("\n", 2)
    if len(lines) == 3 and lines[0].startswith("class:") and lines[1].startswith("boundary:"):
        ruling_class, boundary = (line.partition(":")[2].strip() for line in lines[:2])
        if ruling_class in PIN_BREAK_CLASSES and boundary and lines[2].strip():
            return ruling_class, boundary, lines[2]
    classes = ", or ".join(f"`{name}`, {meaning}" for name, meaning in PIN_BREAK_CLASSES.items())
    raise AnswerRefused(
        "the pin break takes an answer whose first line is `class: <class>`, whose second line is `boundary: <boundary>`, "
        "and whose lines after those two are the operator's written ruling, with none of the three blank. The class is "
        f"{classes}. The boundary is the key of the story the break stands after, or the operator's own words where no "
        "story of the segment has closed"
    )


def _pin_breaks(common_dir: Path, segment: str) -> list[dict]:
    """The pin breaks the pin history holds of `segment`: its entries of class `ruling`, a re-arm's left out, each taken
    from either copy, since a launch that stopped between its two appends leaves one copy a line short. Where either copy
    is absent or does not read, an earlier break may be missing from what is left, and they cannot be counted."""
    entries, unread = [], []
    for kind in ("pin-history-copy", "pin-history"):
        history = ucg_records.record_path(kind, common_dir)
        try:
            held = record_io.read_lines(history, schema=pin_common.HISTORY_SCHEMA)
        except record_io.NewerSchemaError:
            raise
        except record_io.RecordError as error:
            unread.append(str(error))
        except OSError as error:
            unread.append(f"{history}: {error.strerror}")
        else:
            entries += [entry for entry in held if entry not in entries]
    if unread:
        way_out = pin_common.operator_appends(launch_steps.BROKEN_STATE_RULING, common_dir)
        raise CallSpent(
            f"the pin breaks of the segment {segment} cannot be counted: {'; '.join(unread)}. The way out: "
            f"{pin_common.BROKEN_PIN_WAY_OUT}: {way_out}. Do not make the same call again: that pin takes the pinned files "
            "as they stand at that launch"
        )
    return [
        entry
        for entry in entries
        if entry.get("segment") == segment and entry.get("class") == "ruling" and entry.get("reason") not in _REARMED
    ]


def _pin_break(call: Call) -> Step:
    """The segment's one pin break. The answer is read first, then the breaks the segment has had are counted."""
    ruling_class, boundary, ruling = _pin_break_answer(call.answer)
    segment = pin_common.current_segment(call.common_dir)
    breaks = _pin_breaks(call.common_dir, segment)
    if breaks:
        made = f"made at {breaks[-1].get('written_at', 'a time its entry does not give')}"
        if breaks[-1].get("boundary") is not None:
            made += f", at the story boundary {breaks[-1]['boundary']!r}"
        raise CallSpent(
            f"the segment {segment} has had its one pin break, {made}. The ways out: restore the pinned inputs, or declare "
            "the boundary in `/ucg-resolve`, which ends the segment. Do not make the same call again: neither way out "
            "leads back to it"
        )
    return Step({"segment": segment, "ruling_class": ruling_class, "boundary": boundary, "ruling": ruling}, [])


def _boundary(call: Call) -> Step:
    """The end of the current segment, with the records of lib/boundary.py. The summary among them quotes the step log, so
    a last line that a stopped call left cut is closed first: a call after that one then finds the summary it stored."""
    log = ucg_records.record_path("step-log", call.common_dir)
    launch_steps.refuse_special_file(log)
    try:
        launch_steps.step_log_entries(call.common_dir)
    except record_io.NewerSchemaError:
        raise
    except record_io.RecordError:
        _close_end(log)
    try:
        segment, written = boundary.declaration(call.common_dir, call.session_id)
    except boundary.DeclarationRefused as refused:
        raise WriteRefused(str(refused)) from None
    except boundary.DeclarationSpent as spent:
        raise CallSpent(str(spent)) from None
    return Step({"segment": segment}, [Record(*record) for record in written])


# Each kind of step-log entry this script writes, and the function of its step.
STEPS: dict[str, Callable[[Call], Step]] = {
    launch_steps.BOUNDARY_DECLARATION: _boundary,
    launch_steps.PIN_BREAK_RULING: _pin_break,
}


def _answer(file: Path) -> str:
    """The operator's answer, the whole text of `file`. A link, a device or a pipe is refused unread: the answer is in a
    file of its own, or it is not the one the session wrote."""
    try:
        mode = os.lstat(file).st_mode
    except (FileNotFoundError, NotADirectoryError):
        raise WriteRefused(f"there is no such file as the answer file {file}: write the operator's answer to it first") from None
    if not stat.S_ISREG(mode):
        raise WriteRefused(f"the answer file {file} is no regular file: write the operator's answer to a new file")
    try:
        text = file.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        raise WriteRefused(f"the answer file {file} is no UTF-8 text: write the operator's answer to it again") from None
    if not text.strip():
        raise WriteRefused(f"the answer file {file} holds no answer: write the operator's words to it")
    return text


def _close_end(log: Path) -> None:
    """Close the end of the step log `log` before anything is written, refusing one that does not read."""
    try:
        record_io.end_operator_log(log, schema=launch_steps.STEP_LOG_SCHEMA)
    except record_io.NewerSchemaError:
        raise
    except record_io.RecordError as error:
        raise WriteRefused(f"{error}; {launch_steps.STEP_LOG_WAY_OUT}") from None


def _append_entry(common_dir: Path, log: Path, entry: dict, written: str) -> None:
    """Append `entry` to the step log `log`. A write that fails once the whole entry is there, its line feed alone
    missing, say, raises EntryStands, whose message `written` opens: what stands, and where."""
    try:
        record_io.append(log, entry, operator=True)
    except OSError as error:
        line = record_io.encode_line(entry)
        try:
            stands = line in map(record_io.encode_line, launch_steps.step_log_entries(common_dir))
        except (record_io.RecordError, OSError):
            stands = False  # what the write left is a piece, or nothing that reads
        if not stands:
            raise
        raise EntryStands(f"{written}, and that write then failed: {error}") from None


def _read_back(common_dir: Path, records: list[Record], written: str) -> None:
    """Read each of `records` back by the rule its readers keep (launch_steps.attested), once their entry stands. One that
    cannot be read, or that no entry names, raises EntryStands, whose message `written` opens: what stands, and where."""
    try:
        unnamed = [record.log for record in records if not launch_steps.attested(common_dir, record.log, [record.entry])]
    except (record_io.RecordError, OSError) as error:
        raise EntryStands(f"{written}, and could not read them back: {error}") from None
    if unnamed:
        logs = ", ".join(map(str, unnamed))
        raise EntryStands(f"{written}, but the step log names no record written to {logs}, which counts for nothing without that")


def _write(kind: str, call: Call) -> dict:
    """Record the answer of `call` to the step `kind`, under the launch lock: its records, then the entry that names
    them. Returned is what the call prints."""
    common_dir = call.common_dir
    log = ucg_records.record_path("step-log", common_dir)
    with launch_steps.launch_lock(common_dir):
        fields, records = STEPS[kind](call)
        named = [launch_steps.named_record(common_dir, record.log, record.entry) for record in records]
        entry = {
            **fields,
            "schema": launch_steps.STEP_LOG_SCHEMA,
            "entry": kind,
            "written_at": record_io.utc_time(),
            "session_id": call.session_id,
            launch_steps.RECORDS_KEY: named,
            "answer": call.answer,
        }
        record_io.encode_line(entry)  # an entry that is no log line fails here, before anything is written
        _close_end(log)
        for record in records:
            if not record.stands:
                record.log.parent.mkdir(parents=True, exist_ok=True)
                record_io.append(record.log, record.entry)
        log.parent.mkdir(parents=True, exist_ok=True)
        written = f"wrote the entry of this decision to the step log {log}"
        if records:
            written += f" and its records to {', '.join(dict.fromkeys(str(record.log) for record in records))}"
        _append_entry(common_dir, log, entry, written)
        _read_back(common_dir, records, written)
    return {"entry": entry, "step_log": str(log), **{record.entry["entry"]: record.entry for record in records if record.shown}}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Record an operator's decision: the records of its step, and the step-log entry that names them."
    )
    parser.add_argument("--kind", required=True, help="The step the operator answered.")
    parser.add_argument(
        "--answer-file",
        required=True,
        metavar="PATH",
        type=Path,
        help="The file that holds the operator's answer, word for word, written first with the Write tool.",
    )
    args = parser.parse_args(argv)
    try:
        common_dir = ucg_records.find_common_dir()
        handoff = ucg_records.take_handoff(common_dir)
        if args.kind not in STEPS:
            held = ", ".join(sorted(STEPS))
            raise AnswerRefused(f"no step is of the kind {args.kind!r}. The kinds it takes: {held}")
        printed = _write(args.kind, Call(common_dir, handoff.session_id, _answer(args.answer_file)))
    except ucg_records.HandoffMissing as missing:
        print(f"UltraCode-Goal: {missing}", file=sys.stderr)
        return 1
    except AnswerRefused as refused:
        print(f"UltraCode-Goal: {_NOTHING}: {refused}.", file=sys.stderr)
        return 2
    except CallSpent as spent:
        print(f"UltraCode-Goal: {_NOTHING}: {spent}.", file=sys.stderr)
        return 1
    except EntryStands as stands:
        said = str(stands).rstrip(".")
        twice = "Do not make the same call again: it would record the decision twice."
        print(f"UltraCode-Goal: resolve_write.py {said}. {twice}", file=sys.stderr)
        return 1
    except (
        WriteRefused,
        ucg_records.GitLayoutError,
        ucg_records.StateRootError,
        launch_steps.StateRootUnmade,
        record_io.RecordError,
        OSError,
    ) as error:
        said = str(error).rstrip(".")
        print(f"UltraCode-Goal: {_NOTHING}: {said}. Once that is cleared, make the same call again.", file=sys.stderr)
        return 1
    print(json.dumps(printed, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
