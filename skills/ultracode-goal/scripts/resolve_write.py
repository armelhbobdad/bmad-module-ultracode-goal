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
one line of a log under the state root. This release's table is empty: a step
comes with its row and its function. The function runs under the launch lock,
and raises ``AnswerRefused`` for an answer the step does not take and
``WriteRefused`` for a state of the repository that keeps it from being recorded.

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
decided nothing, and the same call made again records the decision. The script
reads its own records back by that rule before it says they are written. It never
changes an earlier line. The next segment launch and the close of the Epic list
the entries written since the last pin.

It prints one JSON object: ``entry``, the entry as written, and ``step_log``,
the file it stands in. Exit 0 then. Exit 1 on a refusal, whose reason is on
stderr: no slot, an answer file that is absent, no regular file, no UTF-8 text
or blank, a step log that does not read, a write that failed. Exit 2 on a kind
the table does not hold, an answer the step does not take and arguments it does
not take. None of those records a decision. One over a step log that does not
read may leave that log's lock file, ``resolve/step-log.jsonl.lock``, empty.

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

from lib import launch_steps, record_io, ucg_records

_NOTHING = "resolve_write.py recorded no decision"


class AnswerRefused(Exception):
    """A kind the table does not hold, or an answer its step does not take: the message says what it takes."""


class WriteRefused(Exception):
    """A decision that cannot be recorded as things stand: the message says why, and the way out."""


class EntryStands(Exception):
    """A call that failed with its entry in the step log: the message says where that and its records stand, and what
    failed."""


class Call(NamedTuple):
    """What a step's function takes: the git common dir, the session of the handoff slot, and the answer as given."""

    common_dir: Path
    session_id: str
    answer: str


class Record(NamedTuple):
    """A record a step writes: the log it goes into, a file under the state root, and the whole of its line."""

    log: Path
    entry: dict


class Step(NamedTuple):
    """What a step's function returns: the step-log entry's own fields, and the records the step writes, in order."""

    fields: dict
    records: list[Record]


# Each kind of step-log entry this script writes, and the function of its step.
STEPS: dict[str, Callable[[Call], Step]] = {}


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
    them, which is returned."""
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
            record.log.parent.mkdir(parents=True, exist_ok=True)
            record_io.append(record.log, record.entry)
        log.parent.mkdir(parents=True, exist_ok=True)
        written = f"wrote the entry of this decision to the step log {log}"
        if records:
            written += f" and its records to {', '.join(dict.fromkeys(str(record.log) for record in records))}"
        _append_entry(common_dir, log, entry, written)
        _read_back(common_dir, records, written)
    return {"entry": entry, "step_log": str(log)}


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
            held = ", ".join(sorted(STEPS)) or "none in this release"
            raise AnswerRefused(f"no step is of the kind {args.kind!r}. The kinds it takes: {held}")
        printed = _write(args.kind, Call(common_dir, handoff.session_id, _answer(args.answer_file)))
    except ucg_records.HandoffMissing as missing:
        print(f"UltraCode-Goal: {missing}", file=sys.stderr)
        return 1
    except AnswerRefused as refused:
        print(f"UltraCode-Goal: {_NOTHING}: {refused}.", file=sys.stderr)
        return 2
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
