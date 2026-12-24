#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""Record an operator's decision: the one writer of the step log and of the records an attended step writes.

Usage, as one tool call of the session the operator answers in, from inside the
checkout:

    <start path> -I -S -B <skill-root>/scripts/resolve_write.py --kind KIND --answer-file PATH
    <start path> -I -S -B <skill-root>/scripts/resolve_write.py --pending-limit-stops

The first form records a decision, and all below is of it but the paragraphs that
name the option of the second, which records nothing.

On a repository a segment launch pinned, UCG's guard refuses either call, whatever
the step, from an agent (``G-attended-step-01``), from a headless run's session
(``G-attended-step-02``) and from a session whose own run is in the middle of a
story (``G-attended-step-03``). The way out of the first two is an attended session
that makes the call itself; of the last, the end of that run (``run_launch.py
--end``), or a new Claude Code session.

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
two classes of ``PIN_BREAK_CLASSES``. The answer's first line is ``class: <class>``,
its second ``boundary: <boundary>``, and everything after the second line is the
operator's written ruling, kept as given. White space around the class and around
the boundary is no part of either. The boundary is the key of the story the break
stands after, or the operator's own words where no story of the segment has
closed. It is checked to stand on that one line and not to be blank, and is
compared with no record. The entry holds ``segment``, the current one,
``ruling_class``, ``boundary`` and ``ruling``, and the step writes no record
beside it. The next launch writes the new pin (preflight_check.py), and writes the
entry's sha256 into the segment record, which is how a launch tells an entry it
consumed (``launch_steps.pending_entries``).

The step reads the answer first. It then refuses, exit 1, once the pin history
holds a pin break of the current segment, and, once it has counted those, while
the step log holds a pin-break ruling no launch has consumed, written through this
step or added by hand, whatever segment it names: the next launch consumes every
one that waits. That refusal names the step log and the time of the last ruling
that waits (its ``written_at``, or, where that is absent, no text or blank, words
that say its entry gives no time), says that it waits for the next segment launch,
which consumes it, and names the same two ways out as the first: restore the
pinned inputs, or declare the boundary in ``/ucg-resolve``, which ends the
segment. Where a boundary declaration or a broken-state ruling waits beside it, it
says instead that the launch opens a new segment and spends no pin break, and
names that launch as the way out. To tell what waits, the step reads the step log
and every segment record, once it has found that none of them that is there is
other than a regular file.

``boundary-declaration`` ends the current segment. Its answer is the operator's
own words, kept as given: any text that is not blank declares the boundary. The
step writes the four records of ``lib/boundary.py`` (the stored summary, the end
plan-row record, the segment's closing entry and its ``boundary`` entry), and its
step-log entry holds ``segment``, the one it ends. It refuses a segment whose
launch did not complete, a second declaration before a launch consumed the first,
a record it needs that is absent or does not read, and a live run of another
session in the middle of a story. The next launch opens the next segment
(preflight_check.py).

``broken-state-ruling`` clears a pin the pin library reads as broken
(``pin_common.opt_in_state``): the two pin copies or the two pin-history copies
differ, one is absent or does not read, or pin copy 1 records another common dir,
as after a move or a copy of the repository folder. The operator names the
pin-history copy whose opt-in set stands, on the answer's first line,
``stands: <copy>``; the lines after it are their own words, or none. The step
chooses nothing. A call whose first line names no copy it takes is refused, exit
2, with what each of the four files of the pin holds (``pin_common.witnesses``:
its path, whether it reads, absent or why it does not read, its sha256, what it
names, and whether it differs from its pair), the names it takes (a copy that
reads; ``none`` where neither does, for no set) and the state root pin copy 1
still records, where that is another, with the kinds of records left there
(``ucg_records.records_below``) and the runs still open there. The entry holds ``entries``, the set the named
copy folds, ``standing``, ``witnesses``, ``old_state_root`` (null where pin copy
1 records the current common dir) and ``left_there``. The step writes no record
beside it and changes none of the four files. It refuses, exit 1, whatever the
answer, a record a newer release wrote, a pin that reads as sound, a pair a
segment launch stopped while it wrote the pin left so (the launch that is due
completes it), and a broken-state ruling no launch has consumed yet. The next
launch writes the new pin, keeps the old pin-history copies under dated names
and starts both afresh from that set (preflight_check.py); it opens a new segment,
and what the old state root holds stays there, read by nothing that launch writes.

``tip-ruling`` accepts where a branch stands after a move nothing explains, which
every story start is RED for until then (``preflight_check.py --assert-armed``).
The answer's first lines are ``accept: <ref> <commit>``, one for each ref the
operator accepts, the ref by its full name and the commit in full, or ``none`` for
a ref that is gone, blanks around either no part of it; the lines after them are
the operator's own words, kept as given, which must not be blank. For a ref the
step takes one commit alone, the one the latest story start that judged it found
there, since a commit no start recorded has no incident on record that the ruling
could accept. The ruling accepts every open incident of a ref it names, and none
of another. What is open is told from the current segment's tip record as a story
start tells it (``preflight_check.tips_on_record``). An answer it does not take is
refused, exit 2, with the open incidents, the line it takes for each ref and what
the answer lacks; that refusal is also how the operator gets the list. With no
open incident it refuses, exit 1, whatever the answer says. The step writes one
record beside its entry, in ``tip/rulings.jsonl``: ``segment``, ``after_sha256``
(the sha256 of the tip record's last entry, right after which a reader takes the
ruling to stand), ``incidents``, each in full as the start recorded it, ``tips``,
each ref with its commit, null for one that is gone, and ``written_at``. The entry
holds ``segment`` and ``tips``. The incidents stay counted: the tip record is not
changed, and the ruling accepts no later move.

Where the current segment's tip record is lost, as a story start tells that too
(``launch_steps.tip_record``), the same step writes that record anew. It takes a line
for each ref a segment launch records: the segment's Epic branch, each protected
branch, and the copy of each on the remote on record. It takes one besides for each
Epic branch that is there now of a run launched in the segment, and for the branch
checked out where that is an Epic branch, and for the copy of each. The commit is the
one the ref stands at now, ``none`` for one that is not there. An answer that leaves a
ref out, or names another commit, as after a move between the list and the answer, is
refused, exit 2, with why the record is lost, the lines the step takes and what the
answer lacks. What stands at the record's path is moved aside in its folder and never
deleted, under the name ``<segment id>.jsonl.lost-<time>``. The new record holds one
``segment-open`` entry as a launch writes one, with ``further_epic_branches``, the
commits of those other Epic branches, and ``tip_ruling``, what was lost: ``record``,
its path, ``why``, ``kept``, the name it is kept under, null where nothing stood
there, and ``story_starts``, that its story starts count nothing. Nothing is taken over
from the lost record, and nothing is written in ``tip/rulings.jsonl``. The step-log
entry holds ``segment``, ``tips``, every one of those refs with its commit, and
``lost_record``, what the new record holds under ``tip_ruling``. A record that no such
entry names is lost still: after a call that was stopped, the same call made again names
it where no branch moved since, and else writes another. A close of an Epic explains a
later move of its branch only where it comes after the ruling, as after a segment
launch. The step refuses, exit 1, where the launch of the segment did not complete,
naming the launch that is due, and where a newer release wrote an entry of the tip
record, which is not lost, naming that release.

``red-close`` closes a preflight RED. The answer's first line is
``red: <RED id>``, the id of the RED as ``.preflight-reds.json`` holds it,
white space around it no part of it, and the lines after it are the operator's
answer to that RED, kept as given, which must not be blank. The id must be a
whole RED id (``lib/ids.py``'s ``RED_ID``). The entry holds ``red_id``, that
id, and the step writes no record beside it: it reads and changes no file under
the implementation artifacts, and ``/ucg-resolve`` re-applies the override with
``red_ids.py --from-sidecar`` after it. ``red_ids.py`` drops a RED only where
a close in the step log names it (``launch_steps.red_closes``). The step refuses,
exit 2, a RED whose kind ``lib/vocab.py`` marks not overridable, an integrity
RED, naming its exits, whatever the step log holds, and, exit 1, a RED the step
log closes already, naming the time of that close.

``failed-round-grant`` grants a story more rounds after a stop at the limit on
failed rounds. The answer's first line is ``story: <story key>``, its second
``stop: <sha256>``, the sha256 of the line of the story-start entry that records
the stop, and the lines after those two are the operator's own words, kept as
given, which must not be blank. White space around the key and around the sha256
is no part of either. The entry holds ``story`` and ``stop_sha256``. The stop must
be pending: the latest stop of its story whose reason is the limit, that no grant
of the story in the step log names, that no start of the story which counted and
went on followed, and after which the story's count did not restart (a close of the
two kinds below, a passed gate, a grant that names another stop or none); a plain
start after it, one an open escalation sidecar held included, leaves it pending
unless the limit stopped that start too, whose stop then takes its place. The step
refuses, exit 1, a stop of another reason, one of another story, one granted
already, one the story went on after, one that is not its story's latest at the
limit and one whose count has restarted already. The story's next start finds the
grant and counts from 0 (``ucg_records.failed_rounds``).

``ac-amendment-close`` and ``planning-change-close`` restart a story's count the
same way, once the operator closes the story's escalation for an amendment of an
acceptance criterion or for a change of the planning documents. The answer's first
line is ``story: <story key>``, and the lines after it are the operator's own
words, which must not be blank. The entry holds ``story``. The step refuses, exit
1, unless the story's escalation sidecar is there, reads, holds the kind that
close answers and is open (``lib/escalations.py``), in the
implementation-artifacts folder the current segment's record holds, resolved in
the checkout the call is made from; it checks nothing of the amendment or of the
change, and does not touch the sidecar, which ``/ucg-resolve`` deletes after it.
None of these three steps writes a record beside its entry. A story key that is no
plain file-name component is refused with the answer's form.

``--pending-limit-stops``, taken alone, lists the pending limit stops, as the grant
tells one, whether or not an escalation sidecar stands for them. It takes the
call's handoff slot as every call does, writes no record and no entry, and prints
one JSON object, ``{"pending_limit_stops": [...]}``: for each stop, in the order
they were recorded, ``story``, ``stop_sha256``, the ``count`` and the ``loop`` its
start recorded (null for a plain start), the ``limit`` it stopped at, the
``segment`` whose tip record holds it and its ``written_at``. Exit 0, for an empty
list too. It and the grant refuse, exit 1, where no segment record reads, and where
the step log or a segment's tip record is no regular file, does not read, holds a
line a newer release wrote or a story start in a shape this release does not read,
naming the file; a segment with no tip record holds no stop. A piece an append cut
off at the step log's end refuses neither: the grant's call names it first, as
below, and the listing, which writes nothing, reads the entries before it and says
so on stderr.

The grant reads back from the latest segment to the one that holds the stop it
names, no further. The listing reads every segment's, and passes over one before the
current segment whose tip record it cannot read, or whose folder is missing while a
record names it, with a line on stderr that names it: which stops of that segment
are pending is not known.

In a moved or a copied folder the guard armed there still passes the common
dir pin copy 1 records, so the slot of this call lies below the state root that
names (``take_handoff`` with ``old``), and so do the recorded start path and the
``git`` path it starts on (``start_check.OLD_ROOT_SCRIPTS``,
``git_call.read_the_old_root``); every record it writes goes under the current
common dir's own state root.

Where no segment record holds a start path, the guard lets this script through,
as it does preflight, in the kernel start form on the start path its own hook
command names.

The script takes the handoff slot the guard wrote for this very call first
(``take_handoff`` in ``lib/ucg_records.py``), which names the session. Then,
holding the launch lock, it refuses a step log that is no regular file and, where a
piece an earlier append cut off ends that log, names the piece, so that the step,
which runs next, reads the log past it, whatever its kind. Once the step has taken
the answer, the script closes the step log's end
(``record_io.end_operator_log``): a last line the operator added by hand with no
line feed gets one, a piece an earlier append cut off is named, and a step log
that does not read is refused before any record is written. It appends each record
the step writes, where a tip record written anew takes the place of the lost one instead,
and last the step's entry to the step log, ``resolve/step-log.jsonl`` under the state root:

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
kind: the ``boundary`` entry of a declaration, the ``tip-ruling`` record and the
``segment-open`` entry of a tip record written anew. Exit 0
then. Exit 1 on a refusal, whose reason is on stderr: no slot, an answer file that is absent, no regular
file, no UTF-8 text or that holds nothing an operator can see (white space, a byte
order mark, a zero-width space), a second pin break of a segment, a second close of
a RED, a pin break asked
for where either pin-history copy is absent or does not read (its way out is the
broken-state ruling, named as the step of `/ucg-resolve` that writes it), a pin
break asked for while a pin-break ruling no launch has consumed waits in the step
log, or where the step log or a segment record is no regular file, or a segment
record does not read, one a newer release wrote a line of among them (what waits
cannot be told then), a
boundary declaration ``lib/boundary.py`` refuses, a broken-state ruling the
state refuses, a grant or a close of an escalation the state refuses, a tip ruling
with no open incident to accept, one on a lost tip record whose segment's launch did not
complete, or one where a newer release wrote an entry of the tip record or the log of the
rulings does not read, a step log that does not read, a write that failed. Exit 2 on a kind
the table does not hold, an answer the step does not take (a RED close of an integrity RED among them) and
arguments it does not take, ``--pending-limit-stops`` beside another option among
them. None of those records a decision. One
over a step log that does not read may leave that log's lock file,
``resolve/step-log.jsonl.lock``, empty, and one over a step log that ended in a
piece an earlier append cut off leaves the entry that names the piece. Each call
that names one, refused or not, says so in a line on stderr of its own, since a last
line the operator typed that does not read is named like a piece.

Exit 1 too where the entry stands in the step log and the call failed all the
same: the write of the entry failed once the whole of it was there, the records
could not be read back, the step log does not name one of them, or standard output
took nothing. The line on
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
import contextlib
import json
import os
import re
import stat
import unicodedata
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from lib import boundary, escalations, git_call, ids, launch_steps, pin_common, record_io, ucg_records, vocab

_NOTHING = "resolve_write.py recorded no decision"
# What the refusal of a call with no handoff slot says where no segment launch has pinned the repository: the launch that
# pins it is the resume's own, never one this call's session makes.
_UNPINNED = (
    "no segment launch has pinned this repository, and UCG's guard writes no handoff slot for this call before one has. The "
    "way out: resume the run. The resume's preflight check launches and pins once no blocker holds that launch, and the "
    "resume then stops at what is still open: make this call then"
)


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
    line stands there already, so that it is named and not appended; whether the call prints it; whether it is written as
    the one line of a log begun anew (_write_anew); and the path that what stands at the log's own is moved aside to
    then, None where nothing stands there."""

    log: Path
    entry: dict
    stands: bool = False
    shown: bool = False
    anew: bool = False
    aside: Path | None = None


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


def _blank(text: str) -> bool:
    """Whether `text` holds nothing an operator can see: white space, control characters and characters of no width, a
    byte order mark or a zero-width space, say."""
    return all(character.isspace() or unicodedata.category(character) in ("Cc", "Cf") for character in text)


def _pin_break_answer(answer: str) -> tuple[str, str, str]:
    """The class, the boundary and the ruling of a pin break, read from the lines of `answer`, each ended by a line feed."""
    lines = answer.split("\n", 2)
    if len(lines) == 3 and lines[0].startswith("class:") and lines[1].startswith("boundary:"):
        ruling_class, boundary = (line.partition(":")[2].strip() for line in lines[:2])
        if ruling_class in PIN_BREAK_CLASSES and not _blank(boundary) and not _blank(lines[2]):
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
            if not history.is_dir():  # a folder's own read says so; a pipe's may never end
                launch_steps.refuse_special_file(history)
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
        # The guard wrote the slot of this very call, so it can write that step's too.
        way_out = pin_common.resolve_step(launch_steps.BROKEN_STATE_RULING, common_dir, True)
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


def _refuse_special_logs(common_dir: Path) -> None:
    """Refuse the call where the step log or a segment record is no regular file, before anything reads one of them: a
    pipe in the place of one would hold the call for ever."""
    launch_steps.refuse_special_file(ucg_records.record_path("step-log", common_dir))
    for name in pin_common.segments_latest_first(common_dir):
        record = ucg_records.record_path("segment-record", common_dir, segment_id=name, name=pin_common.SEGMENT_RECORD)
        launch_steps.refuse_special_file(record)


def _unconsumed(common_dir: Path, *kinds: str) -> list[dict]:
    """The rulings of `kinds` the step log holds that no launch has consumed, in order, read by the reader a launch tells
    what it consumes by (launch_steps.pending_entries): of any segment, since the next launch consumes every entry that
    waits, whatever segment it names. Each file it reads is looked at first (_refuse_special_logs); a piece an append cut
    off at the step log's end is named by then (_write). Raises record_io.RecordError, a record a newer release wrote
    among them, where the step log or a segment record does not read: whether a launch consumed an entry cannot be told
    then."""
    _refuse_special_logs(common_dir)
    return [entry for entry, _digest in launch_steps.pending_entries(common_dir) if entry["entry"] in kinds]


# The entries that have the next launch open a new segment, whatever waits beside them, as a refusal names each.
_OPENS_A_SEGMENT = {launch_steps.BOUNDARY_DECLARATION: "a boundary declaration", launch_steps.BROKEN_STATE_RULING: "a broken-state ruling"}


def _pin_break(call: Call) -> Step:
    """The segment's one pin break. The answer is read first, then the breaks the segment has had are counted, and then
    the step log is read for a ruling that waits for the launch that consumes it."""
    ruling_class, boundary, ruling = _pin_break_answer(call.answer)
    segment = pin_common.current_segment(call.common_dir)
    breaks = _pin_breaks(call.common_dir, segment)
    if breaks:
        made = f"made at {launch_steps.time_of(breaks[-1])}"
        if breaks[-1].get("boundary") is not None:
            made += f", at the story boundary {breaks[-1]['boundary']!r}"
        raise CallSpent(
            f"the segment {segment} has had its one pin break, {made}. The ways out: restore the pinned inputs, or declare "
            "the boundary in `/ucg-resolve`, which ends the segment. Do not make the same call again: neither way out "
            "leads back to it"
        )
    # A ruling that waits is looked for after the count. The count's refusal holds for the rest of the segment, past the
    # launch that consumes such a ruling, so where both hold it is the one that tells the operator most, and it stands as
    # it did. Neither hides a way out of the other: both name the same two, or the launch that a declaration waits for,
    # and the broken-state ruling that a history which cannot be counted asks for is one the next launch consumes beside a
    # ruling that waits.
    waiting = _unconsumed(call.common_dir, launch_steps.PIN_BREAK_RULING, *_OPENS_A_SEGMENT)
    unconsumed = [entry for entry in waiting if entry["entry"] == launch_steps.PIN_BREAK_RULING]
    if unconsumed:
        waits = (
            f"the step log {ucg_records.record_path('step-log', call.common_dir)} holds a pin-break ruling no launch has "
            f"consumed, written at {launch_steps.time_of(unconsumed[-1])}: it waits for the next segment launch, which "
            "consumes it"
        )
        beside = [entry for entry in waiting if entry["entry"] in _OPENS_A_SEGMENT]
        if beside:
            raise CallSpent(
                f"{waits}. Beside it {_OPENS_A_SEGMENT[beside[-1]['entry']]} waits, so that launch opens a new segment, "
                "whose pin covers every change, and spends no pin break. The way out: run preflight, whose segment launch "
                "is due. Do not make the same call again: that pin covers the change it asks for"
            )
        raise CallSpent(
            f"{waits}. The ways out: restore the pinned inputs, or declare the boundary in `/ucg-resolve`, which ends "
            "the segment. Restoring the inputs alone leaves the ruling waiting, and the next launch still spends the "
            "segment's one pin break on it. Do not make the same call again: neither way out leads back to it"
        )
    return Step({"segment": segment, "ruling_class": ruling_class, "boundary": boundary, "ruling": ruling}, [])


def _boundary(call: Call) -> Step:
    """The end of the current segment, with the records of lib/boundary.py. The summary among them quotes the step log, so
    one that does not read is refused first. A last line a stopped call left cut is named by then (_write): a call after
    that one finds the summary it stored."""
    launch_steps.refuse_special_file(ucg_records.record_path("step-log", call.common_dir))
    launch_steps.step_log_entries(call.common_dir)
    try:
        segment, written = boundary.declaration(call.common_dir, call.session_id)
    except boundary.DeclarationRefused as refused:
        raise WriteRefused(str(refused)) from None
    except boundary.DeclarationSpent as spent:
        raise CallSpent(str(spent)) from None
    return Step({"segment": segment}, [Record(*record) for record in written])


# The one word a broken-state ruling takes in the place of a copy, where neither pin-history copy reads: no opt-in set stands.
_NO_COPY = "none"


def _shown(item: dict) -> str:
    """One of the four files of the pin (pin_common.witnesses), as the refusal of an answer that names no copy shows it."""
    said = f"- {item['witness']}, {item['path']}: {item['state']}"
    if "reason" in item:
        said += f" ({item['reason']})"
    if item["sha256"] is not None:
        said += f", sha256 {item['sha256']}"
    names = item["names"]
    if names is not None and "count" in names:
        entries = ", ".join(f"`{name}`" for name in names[pin_common.ENTRIES_KEY]) or "none"
        said += f", {names['count']} entries, whose opt-in set is: {entries}"
    elif names is not None:
        said += f", naming the common dir {names['common_dir']}, the segment {names['segment']} and the pin digest {names['pin_digest']}"
    pair = {True: "it differs from its pair", False: "it agrees with its pair", None: "whether it differs from its pair cannot be told"}
    return f"{said}; {pair[item['differs_from_pair']]}"


def _left_open(common_dir: Path, root: Path) -> list[str]:
    """The id of each run the run-history chain holds open whose record lies below the old state root `root`: no launch
    ends one, and no record under the current state root names it."""
    runs = [launch["run_id"] for launch in boundary._open_launches(common_dir)]
    return [run for run in runs if ucg_records.path_below(root, "run-record", common_dir, run_id=run).is_file()]


def _standing(common_dir: Path, answer: str, held: list[dict], root: Path | None, left: dict) -> tuple[str, list]:
    """The pin-history copy the first line of `answer` names, and the opt-in set it folds, from the four files `held`. Only a
    copy that reads can be named; where neither does, the one word taken is `none`, for no set. Any other answer raises
    AnswerRefused, whose message shows the four files, the names it takes, and what lies below the old state root `root`,
    by `left`, with the runs still open there (_left_open)."""
    sets = {item["witness"]: item["names"][pin_common.ENTRIES_KEY] for item in held if item["names"] and "count" in item["names"]}
    takes = sets or {_NO_COPY: []}
    key, _colon, named = answer.split("\n", 1)[0].partition(":")
    if key == "stands" and named.strip() in takes:
        return named.strip(), takes[named.strip()]
    behind = "none" if root is None else str(root)
    if root is not None:
        kinds = ", ".join(f"{count} {kind}" for kind, count in left.items()) or "no record of UCG's"
        behind += f", where the new segment leaves what it holds: {kinds}"
        runs = _left_open(common_dir, root)
        if runs:
            behind += f"; the runs still open there, which no record under the new one names: {', '.join(runs)}"
    raise AnswerRefused(
        "the broken-state ruling takes an answer whose first line is `stands: <copy>`, the pin-history copy whose opt-in set "
        "stands, and whose lines after it are the operator's own words, or none. What each of the four files of the pin "
        "holds:\n" + "\n".join(map(_shown, held)) + f"\nthe names it takes here: {', '.join(f'`{name}`' for name in takes)}"
        f"\nthe old state root: {behind}"
    )


def _broken_state(call: Call) -> Step:
    """The ruling on a pin the pin library reads as broken: the operator names the pin-history copy whose opt-in set stands,
    and the next launch opens a segment whose pin and whose two history copies start from that set. The state is read
    before the answer: a record a newer release wrote, a pin that is not broken, one a stopped launch left half-written
    and a ruling that waits each refuse it, whatever the answer says."""
    common_dir = call.common_dir
    # A file of the four a newer release wrote ends the step here (pin_common.witnesses).
    held = pin_common.witnesses(common_dir)
    _refuse_special_logs(common_dir)
    spent = "Do not make the same call again"
    if pin_common.opt_in_state(common_dir).state != pin_common.BROKEN:
        raise CallSpent(f"the pin library reads this repository's pin as sound, so there is nothing to clear. {spent}")
    stopped = [segment for segment in pin_common.half_made_since_launch(common_dir) if pin_common.half_written_by(common_dir, segment)]
    if stopped:
        raise CallSpent(
            f"the pin reads as broken, but a segment launch that stopped while it wrote the pin left it so, the one of the "
            f"segment {stopped[0]}, and the launch that is due completes the pin with no ruling. The way out: run preflight, "
            f"whose segment launch is due. {spent}"
        )
    waiting = _unconsumed(common_dir, launch_steps.BROKEN_STATE_RULING)
    if waiting:
        raise CallSpent(
            f"the step log {ucg_records.record_path('step-log', common_dir)} holds a broken-state ruling no launch has "
            f"consumed, written at {launch_steps.time_of(waiting[-1])}. The way out: run preflight, "
            f"whose segment launch consumes it. {spent}"
        )
    root = ucg_records.old_root(common_dir)
    left = {} if root is None else ucg_records.records_below(root)
    standing, entries = _standing(common_dir, call.answer, held, root, left)
    fields = {
        pin_common.ENTRIES_KEY: entries,
        "standing": standing,
        "witnesses": held,
        "old_state_root": None if root is None else str(root),
        "left_there": left,
    }
    return Step(fields, [])


# A line of a tip ruling's answer that accepts a ref, and what a commit is written as where the ref is gone.
_ACCEPT = "accept:"
_ACCEPTS = re.compile(rf"{_ACCEPT}[ \t]*([^ \t\r]+)[ \t]+([^ \t\r]+)[ \t\r]*")
_GONE = "none"


def _accepted(answer: str, takes: dict[str, str | None], *, every: bool = False) -> tuple[dict[str, str | None], str | None]:
    """The refs the first lines of `answer` accept, each at the commit it names, None for `none`, and what keeps the answer
    from being taken, None where nothing does: its first lines are `accept: <ref> <commit>`, each of a ref of `takes`, once,
    at the commit held there; and the lines after them, the operator's own words, are not blank. A line of that form after
    the first of those words is one of them. With `every`, the ruling on a lost tip record, `takes` holds where each ref is
    now, and the answer needs a line for each."""
    lines = answer.split("\n")
    named: dict[str, str | None] = {}
    for number, line in enumerate(lines, 1):
        if not line.startswith(_ACCEPT):
            break
        parts = _ACCEPTS.fullmatch(line)
        if parts is None:
            return named, f"its line {number} is no `accept: <ref> <commit>`"
        ref, given = parts.groups()
        if ref not in takes:
            return named, f"it names {ref}, which {'is none of the refs above' if every else 'has no open incident'}"
        if ref in named:
            return named, f"it names {ref} twice"
        found = takes[ref] or _GONE
        if given != found and every:
            return named, f"it accepts {ref} at {given}, and that ref is at {found} now"
        if given != found:
            return named, (
                f"it accepts {ref} at {given}, and the latest story start that judged it found it at {found}: a commit no start "
                "recorded has no incident on record, so make the story start again first, which records where the branch stands"
            )
        named[ref] = takes[ref]
    if not named:
        return named, f"no `{_ACCEPT}` line opens it"
    left_out = [ref for ref in takes if ref not in named]
    if every and left_out:
        return named, f"it holds no line for {', '.join(left_out)}"
    if not "\n".join(lines[len(named) :]).strip():
        return named, f"it holds no words of the operator after its `{_ACCEPT}` lines"
    return named, None


def _tip_ruling(call: Call) -> Step:
    """The operator's ruling on branches that moved with nothing to explain it: for each ref the answer names, the commit
    the latest story start that judged it found there is accepted, with every open incident of that ref; one of a ref it
    does not name stays open. What stands open is told from the tip record as a story start tells it
    (preflight_check.tips_on_record), and before the answer is read: with nothing open there is nothing to accept,
    whatever the answer says. The record names the last entry of the tip record, after which it takes its place. Where the
    tip record is lost, as a story start tells that too (launch_steps.tip_record), the ruling writes it anew (_write_over)."""
    import preflight_check  # noqa: PLC0415  (sibling script, path set above)

    common_dir = call.common_dir
    segment, log = _segment_in_use(common_dir), ucg_records.record_path("step-log", common_dir)
    launch_steps.refuse_special_file(log)
    try:
        launch_steps.step_log_entries(common_dir)
    except record_io.RecordError:
        _close_end(log)
    found = launch_steps.tip_record(common_dir, segment)
    if found.lost is not None:
        return _write_over(call, segment, found)
    entries = found.entries
    stands, incidents = preflight_check.tips_on_record(common_dir, segment, entries)
    if not incidents:
        raise CallSpent(
            f"the tip record of the segment {segment} holds no open incident, so there is nothing to accept. A branch that "
            "moved since the latest story start is told by the next one, which records it. Do not make the same call again"
        )
    takes = {incident["ref"]: stands[incident["ref"]].seen for incident in incidents}
    named, lacks = _accepted(call.answer, takes)
    if lacks is not None:
        told = [f"- {held['ref']} moved from {held['from'] or _GONE} to {held['to'] or _GONE}: {held['why']}" for held in incidents]
        lines = [f"{_ACCEPT} {ref} {commit or _GONE}" for ref, commit in takes.items()]
        form = (
            f"the tip ruling takes an answer whose first lines are `{_ACCEPT} <ref> <commit>`, one for each ref the operator "
            f"accepts, the ref by its full name and the commit in full, or `{_GONE}` for a ref that is gone, and whose lines "
            f"after them are the operator's own words, which are not blank. The open incidents of the segment {segment}:"
        )
        raise AnswerRefused("\n".join([form, *told, "The line it takes for each of those refs:", *lines, f"What this answer lacks: {lacks}"]))
    record = {
        "schema": ucg_records.TIP_SCHEMA,
        "entry": launch_steps.TIP_RULING,
        "segment": segment,
        "after_sha256": pin_common.entry_hash(entries[-1]),
        "incidents": [incident for incident in incidents if incident["ref"] in named],
        "tips": named,
        "written_at": record_io.utc_time(),
    }
    written = boundary._record(ucg_records.record_path("tip-rulings", common_dir), record, shown=True)
    return Step({"segment": segment, "tips": named}, [Record(*written)])


# What the ruling's step-log entry, and the record it writes, say of the story starts a lost tip record held.
_STARTS_LOST = (
    "the story starts of the lost record count nothing: the count of failed rounds and the count of gated stories read what the "
    "records still hold"
)
# What the name of a tip record ends in that a ruling moved aside: no reader of the tip records takes a file of that name.
_MOVED_ASIDE = re.compile(r"\.lost-(\d{8}T\d{6}Z)(?:-(\d+))?", re.ASCII)


def _kept_aside(record: Path) -> list[Path]:
    """What rulings moved aside from the place of the tip record `record`, the latest last."""
    try:
        beside = list(record.parent.iterdir())
    except FileNotFoundError:
        return []
    named = [(_MOVED_ASIDE.fullmatch(path.name.removeprefix(record.name)), path) for path in beside if path.name.startswith(record.name)]
    return [path for _when, path in sorted(((made[1], int(made[2] or 1)), path) for made, path in named if made)]


def _path_aside(record: Path) -> Path:
    """Where the tip record `record` is moved aside to now: a path in its folder that nothing stands at."""
    first = record.with_name(f"{record.name}.lost-{ids.utc_stamp()}")
    aside, number = first, 1
    while os.path.lexists(aside):
        number += 1
        aside = first.with_name(f"{first.name}-{number}")
    return aside


def _what_was_lost(common_dir: Path, segment: str, found: launch_steps.TipRecord) -> tuple[dict, Path | None]:
    """What a ruling says was lost of the tip record `found`: its path, why, the name it is kept under, null where nothing
    stood there, and that its story starts count nothing; and the path to move it aside to, None where nothing stands
    there. Where nothing does and the latest record moved aside is one no step-log entry names, a call that was stopped
    moved it, and it is what was lost."""
    path, why, aside = found.path, found.lost, _path_aside(found.path) if os.path.lexists(found.path) else None
    kept = None if aside is None else aside.name
    if aside is None:
        lost = [entry.get(launch_steps.LOST_RECORD_KEY) for entry in launch_steps.step_log_entries(common_dir)]
        named = [held.get("kept") for held in lost if isinstance(held, dict)]
        for left in [left for left in _kept_aside(path)[-1:] if left.name not in named]:
            why, kept = launch_steps.tip_record(common_dir, segment, left).lost or why, left.name
    return {"record": str(path), "why": why, "kept": kept, "story_starts": _STARTS_LOST}, aside


def _left_by_a_stopped_call(path: Path) -> dict | None:
    """The one entry of the tip record at `path` where a tip ruling wrote it and nothing was added since; None for anything
    else."""
    try:
        entries = ucg_records._whole_log(path, ucg_records.TIP_SCHEMA)
    except (OSError, ValueError):  # a RecordError is a ValueError
        return None
    return entries[0] if len(entries) == 1 and isinstance(entries[0].get(launch_steps.TIP_RULING_KEY), dict) else None


def _launched_epics(common_dir: Path, segment: str) -> tuple[str, list[str]]:
    """The Epic the segment `segment` was launched for, as its plan-row record names it, and the Epic of each run launched
    in that segment, in order, as the run's id names it. Raises, naming the file, where either is not known."""
    rows = ucg_records.record_path("segment-record", common_dir, segment_id=segment, name=pin_common.LAUNCH_PLAN_ROWS)
    launched = launch_steps.read_log(rows, 1)
    epic = launched[-1].get("epic") if launched else None
    if not isinstance(epic, str) or not epic:
        raise WriteRefused(f"{rows}: no entry of it names the Epic the segment {segment} was launched for; {launch_steps.LOG_WAY_OUT}")
    chain = launch_steps.read_log(ucg_records.record_path("run-history", common_dir), ucg_records._RUN_SCHEMA)
    here = [str(entry.get("run_id")) for entry in ucg_records._launches(chain) if entry.get("segment") == segment]
    return epic, [run.rpartition("-")[0].removeprefix(ids.RUN_PREFIX) for run in here if ids.RUN_ID.fullmatch(run)]


def _write_over(call: Call, segment: str, found: launch_steps.TipRecord) -> Step:
    """The operator's ruling on the tip record `found` of the segment `segment`, which is lost: the answer names every ref a
    segment launch records, and besides them each Epic branch that is there now of a run launched in the segment and the
    branch checked out where it is an Epic branch, with the remote's copy of each, at the commit it stands at now. The step
    writes the record anew from those: the entry a launch opens it with, which says that a ruling wrote it, and what was lost.
    One that a stopped call wrote so, of the same commits, is named as it stands. Nothing is taken over from the lost record,
    which is kept beside the new one. Where the launch of the segment did not complete there is nothing to rule on."""
    import preflight_check  # noqa: PLC0415  (sibling script, path set above)

    common_dir, path = call.common_dir, found.path
    lost = f"the tip record of the segment {segment}, {path}, is lost: {found.lost}"
    if launch_steps.unfinished(common_dir, segment):
        raise CallSpent(
            f"{lost}. The launch of that segment did not complete, so there is nothing to rule on. The way out: "
            f"{launch_steps.DUE_LAUNCH}, and opens a tip record of its own. Do not make the same call again"
        )
    values = launch_steps.recorded_workflow_values(common_dir, segment)
    root = launch_steps.project_root_of(common_dir, segment, launch_steps.top_level(os.getcwd()))
    launched, of_runs = _launched_epics(common_dir, segment)
    epic, protected = launch_steps.epic_branch(values, launched), pin_common.recorded_protected_branches(values)
    out, remote = preflight_check._assert_branch(root, launch_steps.epic_branch(values, ""), tuple(protected)), None
    if in_use := preflight_check._remote_in_use(common_dir, segment):
        remote = in_use.name
    others = dict.fromkeys([*(launch_steps.epic_branch(values, one) for one in of_runs), *([out["current"]] if out["ok"] else [])])
    others = [name for name in others if name != epic]
    tips = preflight_check._read_tips(root, preflight_check._tip_refs(epic, protected, remote, others))
    if tips is None:
        raise WriteRefused(
            f"{lost}, and git could not list the branches (`git for-each-ref` fails, or does not end in time), so where they "
            "stand now is not known. The way out: run it in a terminal, outside the session, and mend what it names"
        )
    others = [name for name in others if tips[name] is not None]
    refs = preflight_check._tip_refs(epic, protected, remote, others)
    takes = {ref.ref: tips[key] for key, ref in refs.items()}
    named, lacks = _accepted(call.answer, takes, every=True)
    if lacks is not None:
        lines = [f"{_ACCEPT} {ref} {commit or _GONE}" for ref, commit in takes.items()]
        form = (
            f"{lost}. A tip ruling writes it anew, from the commits the branches stand at now. It takes an answer whose first "
            f"lines are `{_ACCEPT} <ref> <commit>`, one for each of the refs below and none of them left out, the ref by its full "
            f"name and the commit in full, or `{_GONE}` for a ref that is not there, and whose lines after them are the operator's "
            "own words, which are not blank. The lines it takes:"
        )
        raise AnswerRefused("\n".join([form, *lines, f"What this answer lacks: {lacks}"]))
    was, aside = _what_was_lost(common_dir, segment, found)
    opened = {
        **preflight_check.segment_open(segment, epic, protected, refs, tips),
        launch_steps.FURTHER_BRANCHES_KEY: {name: tips[name] for name in others},
        launch_steps.TIP_RULING_KEY: was,
    }
    left = _left_by_a_stopped_call(path)
    if left is not None:
        said = left[launch_steps.TIP_RULING_KEY]
        same = {"opened_at": opened["opened_at"], launch_steps.TIP_RULING_KEY: {**said, "why": was["why"], "kept": was["kept"]}}
        if {**left, **same} == opened:
            return Step({"segment": segment, "tips": named, launch_steps.LOST_RECORD_KEY: said}, [Record(path, left, stands=True, shown=True)])
    return Step(
        {"segment": segment, "tips": named, launch_steps.LOST_RECORD_KEY: was}, [Record(path, opened, shown=True, anew=True, aside=aside)]
    )


def _red_close_answer(answer: str) -> str:
    """The id of the RED a close names on the first line of `answer`, `red: <RED id>`, white space around the id no part
    of it; the lines after that one are the operator's answer to that RED, which is not blank."""
    first, _line_feed, words = answer.partition("\n")
    key, _colon, named = first.partition(":")
    red = named.strip()
    if key == "red" and ids.RED_ID.fullmatch(red) and not _blank(words):
        return red
    takes = (
        "the RED close takes an answer whose first line is `red: <RED id>`, the id of the preflight RED it closes as "
        "`.preflight-reds.json` holds it, and whose lines after that one are the operator's answer to that RED, which is "
        "not blank"
    )
    kind, _colon, rest = red.partition(":")
    if key == "red" and kind and ids.RED_ID.fullmatch(f"sample:{rest}"):
        takes += (
            f". That id is whole but for its kind: no close can name a RED of the kind `{kind}`, since a kind is lowercase "
            "words joined by hyphens. The way out: have preflight's scan give that RED a kind of that form, which gives it "
            "another id"
        )
    raise AnswerRefused(takes)


def _red_close(call: Call) -> Step:
    """The close of a preflight RED, named by its id. The answer is read first; then an integrity RED is refused, whatever
    the step log holds, and so is a RED a close in the step log closes already, by the reader red_ids.py honours
    (launch_steps.red_closes). The step writes no record, and reads and changes no file under the implementation
    artifacts."""
    red = _red_close_answer(call.answer)
    if not launch_steps.red_overridable(red):
        raise AnswerRefused(
            f"the RED {red} is an integrity RED, of a kind no close drops: its exits are restoring the input, a re-pin, a "
            "tip ruling or a readable code host, so record no close for it"
        )
    launch_steps.refuse_special_file(ucg_records.record_path("step-log", call.common_dir))
    closed = launch_steps.red_closes(call.common_dir).get(red)
    if closed is not None:
        raise CallSpent(
            f"the step log closes the RED {red} already, by the entry written at {closed['written_at']}: nothing is left "
            "to close. The way out: re-apply the override from `.preflight-reds.json`, which drops that RED. Do not make "
            "the same call again"
        )
    return Step({launch_steps.RED_ID_KEY: red}, [])


# The steps whose entry restarts a story's count of failed rounds, as lib/vocab.py names them.
_GRANT, _AMENDMENT_CLOSE, _PLANNING_CLOSE = vocab.COUNT_RESTART_STEP_KINDS


def _escalation_closed_by(step: str) -> str:
    """The escalation kind the step `step` closes: the one of lib/vocab.py's ESCALATION_KINDS that differs from it in its
    last word alone. A vocabulary that holds none, or two, stops the script as it loads."""
    [kind] = [kind for kind in vocab.ESCALATION_KINDS if kind.rpartition("-")[0] == step.rpartition("-")[0]]
    return kind


# Each of the two closes: how a message names it, and the kind of the escalation it answers.
_CLOSES = {
    _AMENDMENT_CLOSE: ("amendment close", _escalation_closed_by(_AMENDMENT_CLOSE)),
    _PLANNING_CLOSE: ("planning-change close", _escalation_closed_by(_PLANNING_CLOSE)),
}
_SHA256 = re.compile(r"[0-9a-f]{64}", re.ASCII)


class _Stop(NamedTuple):
    """A story-start entry that records a stop, of whatever reason: its story, the sha256 of its line, the reason and the
    limit of the stop, the count and the loop the start recorded, the segment whose tip record holds it and its time;
    then what answered or followed it: the first grant of the story in the step log that names that sha256, the time of
    the first later start of the story that counted and went on, that of the first one the limit stopped, each None where
    there is none, and whether the story's count restarted after it (_restarted)."""

    story: str
    sha256: str
    reason: object
    limit: object
    count: int | None
    loop: str | None
    segment: str
    written_at: object
    grant: dict | None
    went_on: object
    stopped_again: object
    restarted: bool


def _segment_in_use(common_dir: Path) -> str:
    """The current segment. Raises WriteRefused where no segment record reads: which tip records there are, and where a
    story's sidecar lies, cannot be told then, and neither is ever taken for nothing pending."""
    segment = pin_common.current_segment(common_dir)
    if segment is None:
        raise WriteRefused(
            f"no segment record under {ucg_records.state_root(common_dir)} can be read. The way out: run preflight, whose "
            "segment launch writes one"
        )
    return segment


class _Started(NamedTuple):
    """A story-start entry: the segment whose tip record holds it, the entry, the sha256 of its line, and what it holds of
    the count of failed rounds, None for a start that a record which did not read stopped before it could count."""

    segment: str
    entry: dict
    sha256: str
    rounds: dict | None


def _starts_in(common_dir: Path, segment: str) -> list[_Started]:
    """Every story-start entry of the tip record of the segment `segment`, in order; none where it has none. Raises
    ucg_records.UnreadRecord, naming the record, where it does not read, or holds a start in a shape this release does not
    read or that no line of a log can hold, whose sha256 nothing can name."""
    path = ucg_records.record_path("tip-record", common_dir, segment_id=segment)
    starts = []
    for entry in ucg_records.tip_entries(common_dir, segment, checked=True):
        if entry.get("entry") != ucg_records.STORY_START_ENTRY:
            continue
        story, stop, said = entry.get("story"), entry.get(ucg_records.FAILED_ROUND_STOP), None
        if not isinstance(story, str) or not isinstance(stop, (dict, type(None))):
            said = "a story-start entry holds its story or its stop in a shape this release does not read"
        else:
            try:
                sha256 = pin_common.entry_hash(entry)
            except ValueError:  # a lone surrogate, which the escape of a line can name and no text of one can hold
                said = "a story-start entry holds text no log line can hold"
        if said is not None:
            raise ucg_records.UnreadRecord(path, record_io.RecordError(f"{path}: {said}; {launch_steps.LOG_WAY_OUT}"))
        rounds = None if ucg_records._stopped_unread(entry) else ucg_records._rounds_of(path, entry, story)
        starts.append(_Started(segment, entry, sha256, rounds))
    return starts


def _story_starts(common_dir: Path, named: str | None = None) -> list[_Started]:
    """The story-start entries of the tip records, in the order of the segments and then of each record's entries.

    With `named`, the sha256 of the stop a grant names, they are read back from the latest segment to the one that holds
    that entry, no further, as a story start reads back to the story's latest: what an earlier record holds, damaged or
    not, changes nothing, and one on the way there that does not read raises, as it may hold what answered that stop.

    With none, for the listing, every segment's are read, and one of a segment before the current one that does not read
    is passed over, with a line on stderr naming that segment, as is a segment on record whose folder is missing: the
    stops there are not known, and the others are. The current segment's raises. A segment with no tip record holds no
    start. Raises as _starts_in and _segment_in_use do."""
    current = _segment_in_use(common_dir)
    starts: list[_Started] = []
    for segment in pin_common.segments_latest_first(common_dir):
        try:
            held = _starts_in(common_dir, segment)
        except ucg_records.UnreadRecord as unread:
            if named is not None or segment >= current:
                raise
            _pass_over(segment, str(unread))
            continue
        starts = held + starts
        if named is not None and any(start.sha256 == named for start in held):
            break
    if named is None:
        for segment in _folders_missing(common_dir):
            _pass_over(segment, "its folder is missing from the state root's `segments` folder")
    return starts


def _pass_over(segment: str, why: str) -> None:
    """Say on stderr that the listing leaves out the stops of `segment`, a segment before the current one, and why."""
    print(
        f"UltraCode-Goal: the listing of the pending limit stops passes over the segment {segment}, so which stops of it are "
        f"pending is not known: {why}.",
        file=sys.stderr,
    )


def _folders_missing(common_dir: Path) -> list[str]:
    """The segments on record that have no folder, in order: those a tip record is named for, and those either pin-history
    copy names. A copy that does not read names none, which its own check at a launch says."""
    named = {path.stem for path in ucg_records.record_path("tip-record", common_dir, segment_id="any").parent.glob("*.jsonl")}
    for kind in ("pin-history-copy", "pin-history"):
        try:
            entries = [json.loads(line) for line in record_io.log_lines(pin_common.file_bytes(ucg_records.record_path(kind, common_dir)))]
        except (OSError, record_io.RecordError):
            continue
        named |= {entry["segment"] for entry in entries if isinstance(entry.get("segment"), str)}
    return sorted(name for name in named - set(pin_common.segments_latest_first(common_dir)) if ids.SEGMENT_ID.fullmatch(name))


def _step_entries(common_dir: Path) -> list[dict]:
    """Every entry the step log holds, in order. A piece an append cut off at the log's end is left out, with a note on
    stderr: the listing writes nothing, so it does not name it, and the grant it serves does. Raises
    ucg_records.UnreadRecord, naming the step log, where it does not read for another reason."""
    log = ucg_records.record_path("step-log", common_dir)
    if _cut_piece(log):
        return record_io.read_lines(log, schema=launch_steps.STEP_LOG_SCHEMA, operator=True, past_piece=True)
    return ucg_records._counted_log(log, launch_steps.STEP_LOG_SCHEMA, operator=True)


def _restarted(common_dir: Path, story: str, rounds: dict, steps: list[dict]) -> bool:
    """Whether the count of failed rounds of `story` restarted after a start of it that holds `rounds`: a start of it made
    now would find more resets than that one did, by the reading each start makes (ucg_records.failed_rounds), over the
    step-log entries `steps` (_step_entries), so a restart before a piece cut off at the log's end counts. A record that
    reading refuses tells of no reset: the story's next start stops for that record."""
    latest = pin_common.segments_latest_first(common_dir)[0]
    try:
        found = ucg_records.failed_rounds(common_dir, latest, story, fix_round=None, route="", epic_tip=None, step_entries=steps)
    except ucg_records.UnreadRecord:
        return False
    return found.resets > rounds["resets"]


def _stops(common_dir: Path, named: str | None = None) -> list[_Stop]:
    """Every stop the story starts `_story_starts` reads record, in the order they were recorded, each with what answered
    or followed it; `named` is the stop a grant names, as there. A grant is one whatever its line leaves out. Raises as
    _story_starts and _step_entries do."""
    starts, steps = _story_starts(common_dir, named), _step_entries(common_dir)
    grants = [entry for entry in steps if entry.get("entry") == _GRANT]
    stops = []
    for index, (segment, entry, sha256, rounds) in enumerate(starts):
        stop, story = entry.get(ucg_records.FAILED_ROUND_STOP), entry["story"]
        if stop is None:
            continue
        granted = [grant for grant in grants if grant.get("story") == story and grant.get(ucg_records.GRANT_STOP_KEY) == sha256]
        later = [start for start in starts[index + 1 :] if start.entry["story"] == story]
        went_on = [start for start in later if start.rounds is not None and start.rounds["counted"] and start.entry.get(ucg_records.FAILED_ROUND_STOP) is None]
        again = [start for start in later if (start.entry.get(ucg_records.FAILED_ROUND_STOP) or {}).get("reason") == ucg_records.LIMIT_STOP]
        # Only a stop nothing else answers or follows turns on it.
        asked = rounds is not None and not (granted or went_on or again)
        stops.append(
            _Stop(
                story=story,
                sha256=sha256,
                reason=stop.get("reason"),
                limit=stop.get("limit"),
                count=None if rounds is None else rounds["count"],
                loop=None if rounds is None else rounds["fix_round"],
                segment=segment,
                written_at=entry.get("written_at"),
                grant=next(iter(granted), None),
                went_on=_written_at(went_on[0].entry) if went_on else None,
                stopped_again=_written_at(again[0].entry) if again else None,
                restarted=asked and _restarted(common_dir, story, rounds, steps),
            )
        )
    return stops


def _written_at(entry: dict) -> str:
    """The time `entry` gives, or words that say it gives none, as an entry the operator added by hand may."""
    return launch_steps.time_of(entry)


def _why_not_pending(stop: _Stop) -> str | None:
    """What keeps `stop` from being a pending limit stop; None where it is one: the latest stop of its story whose reason
    is the limit, with no grant that names it, no counted start of the story that went on after it, and no restart of the
    story's count since. A plain start after it, one a decision was pending at included, leaves it pending."""
    named = f"the stop of the story {stop.story} whose entry has the sha256 {stop.sha256}"
    if stop.reason != ucg_records.LIMIT_STOP:
        return f"{named} is no stop at the limit: its reason is `{stop.reason}`, and its ways out are in the line its own start printed"
    if stop.grant is not None:
        return f"{named} is granted already, by the entry of the step log written at {_written_at(stop.grant)}, and a stop takes one grant"
    if stop.went_on is not None:
        return f"{named} is behind the story, which opened a fix round after it, at {stop.went_on}"
    if stop.stopped_again is not None:
        return f"{named} is not the story's latest: another start stopped at the limit after it, at {stop.stopped_again}"
    if stop.restarted:
        return f"{named} needs no grant: the count of failed rounds of the story has restarted already, by what was recorded after that stop"
    return None


def _pending_limit_stops(common_dir: Path) -> list[dict]:
    """The pending limit stops, in the order they were recorded, at most one for each story."""
    return [
        {
            "story": stop.story,
            ucg_records.GRANT_STOP_KEY: stop.sha256,
            "count": stop.count,
            "limit": stop.limit,
            "loop": stop.loop,
            "segment": stop.segment,
            "written_at": stop.written_at,
        }
        for stop in _stops(common_dir)
        if _why_not_pending(stop) is None
    ]


def _named_story(line: str) -> str | None:
    """The story key the line `story: <story key>` names, white space around it no part of it; None where `line` is no such
    line or the key is no plain file-name component, since it names a file (the story's escalation sidecar)."""
    key, _colon, named = line.partition(":")
    story = named.strip()
    plain = story not in ("", ".", "..") and not set(story) & set("/\\\0")
    return story if key == "story" and plain else None


# What each form refusal says of the story key.
_PLAIN_KEY = "The story key is a plain file-name component, with no path separator and no NUL, and not `.` or `..`"


def _grant_answer(answer: str) -> tuple[str, str]:
    """The story and the sha256 of the stop a grant names on the first two lines of `answer`, white space around each no
    part of it; the lines after those two are the operator's own words, which are not blank."""
    first, second, words = (*answer.split("\n", 2), "", "")[:3]
    story = _named_story(first)
    key, _colon, named = second.partition(":")
    sha256 = named.strip()
    if story is not None and key == "stop" and _SHA256.fullmatch(sha256) and not _blank(words):
        return story, sha256
    raise AnswerRefused(
        "the grant takes an answer whose first line is `story: <story key>`, whose second line is `stop: <sha256>`, the "
        f"sha256 `--pending-limit-stops` prints of the stop under `{ucg_records.GRANT_STOP_KEY}`, and whose lines after "
        f"those two are the operator's own words, which are not blank. {_PLAIN_KEY}"
    )


def _no_such_stop(story: str, sha256: str) -> str:
    return f"no stop of the story {story} is recorded whose story-start entry has the sha256 {sha256}"


def _grant(call: Call) -> Step:
    """The grant of more rounds to a story, for the one stop it names, which must be pending (_why_not_pending). The step
    writes no record beside its entry."""
    story, sha256 = _grant_answer(call.answer)
    stops = [stop for stop in _stops(call.common_dir, sha256) if stop.story == story]
    named = next((stop for stop in stops if stop.sha256 == sha256), None)
    if named is None:
        found = _no_such_stop(story, sha256)
    else:
        found = _why_not_pending(named)
    if found is None:
        return Step({"story": story, ucg_records.GRANT_STOP_KEY: sha256}, [])
    pending = next((stop.sha256 for stop in stops if _why_not_pending(stop) is None), None)
    lists = f"the story {story} has none" if pending is None else f"the one of the story {story} has the sha256 {pending}"
    raise CallSpent(f"{found}. A grant answers a pending limit stop, which `/ucg-resolve` lists: {lists}. Do not make the same call again")


def _artifacts_folder(common_dir: Path) -> tuple[Path, Path]:
    """The implementation-artifacts folder the current segment's record holds, read at its place in the checkout the call is
    made from (launch_steps.recorded_workflow_values), its project-root token and a relative path resolved against the
    project there, and that project's root."""
    segment = _segment_in_use(common_dir)
    checkout = launch_steps.top_level(os.getcwd())
    folder = launch_steps.recorded_workflow_values(common_dir, segment, checkout).get("implementation_artifacts")
    if not isinstance(folder, str) or not folder:
        raise WriteRefused(
            f"the record of the segment {segment} holds no folder under `implementation_artifacts`, so where the story's "
            "escalation sidecar lies is not known. The way out: declare the boundary in `/ucg-resolve`, then run preflight "
            "with that folder in its --workflow-values, whose segment launch records it"
        )
    root = launch_steps.project_root_of(common_dir, segment, checkout)
    return launch_steps.resolved_path(folder, root), root


def _close(call: Call, step: str) -> Step:
    """The close `step` of a story's escalation, which restarts the story's count of failed rounds: the story's sidecar must
    be open, as a story start reads one (escalations.escalation_of), with the kind that close answers. The step
    writes no record beside its entry, and leaves the sidecar where it is."""
    name, kind = _CLOSES[step]
    first, _line_feed, words = call.answer.partition("\n")
    story = _named_story(first)
    if story is None or _blank(words):
        raise AnswerRefused(
            f"the {name} takes an answer whose first line is `story: <story key>`, and whose lines after that one are the "
            f"operator's own words, which are not blank. {_PLAIN_KEY}"
        )
    folder, root = _artifacts_folder(call.common_dir)
    path = folder / f"escalation-{story}.json"
    sidecar = escalations.escalation_of(folder, story, root)
    found, way_out = None, None
    if sidecar is None:
        found = f"there is no escalation sidecar at {path}"
    elif not sidecar["readable"]:
        found = f"the escalation sidecar {path} cannot be read"
        way_out = "put back a file that reads, as the run wrote it, outside the session"
    elif sidecar["kind"] != kind:
        found = f"the escalation sidecar {path} holds the kind `{sidecar['kind']}`"
    elif sidecar["state"] != "open":
        found = f"the escalation sidecar {path} is closed already: `.decisions.json` holds its close, so delete that sidecar"
    if found is None:
        return Step({"story": story}, [])
    answers = f"{found}. {'An' if name[0] in 'aeiou' else 'A'} {name} answers an open `{kind}` escalation of the story"
    if way_out is not None:
        raise WriteRefused(f"{answers}. The way out: {way_out}")
    raise CallSpent(f"{answers}: list the pending decisions in `/ucg-resolve` again. Do not make the same call again")


# Each kind of step-log entry this script writes, and the function of its step.
STEPS: dict[str, Callable[[Call], Step]] = {
    launch_steps.BOUNDARY_DECLARATION: _boundary,
    launch_steps.PIN_BREAK_RULING: _pin_break,
    launch_steps.BROKEN_STATE_RULING: _broken_state,
    launch_steps.TIP_RULING: _tip_ruling,
    launch_steps.RED_CLOSE: _red_close,
    _GRANT: _grant,
    _AMENDMENT_CLOSE: lambda call: _close(call, _AMENDMENT_CLOSE),
    _PLANNING_CLOSE: lambda call: _close(call, _PLANNING_CLOSE),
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
    if _blank(text):
        raise WriteRefused(f"the answer file {file} holds no answer: write the operator's words to it")
    return text


def _cut_piece(log: Path) -> bytes:
    """The piece an earlier append cut off at the end of the step log `log` (record_io.cut_piece); empty where there is
    none, and where the log cannot be read or does not read for another reason, which its next reader says."""
    with contextlib.suppress(record_io.RecordError, OSError):
        launch_steps.refuse_special_file(log)
        return record_io.cut_piece(log, schema=launch_steps.STEP_LOG_SCHEMA)
    return b""


def _close_end(log: Path) -> None:
    """Close the end of the step log `log` before anything is written, refusing one that does not read."""
    try:
        record_io.end_operator_log(log, schema=launch_steps.STEP_LOG_SCHEMA)
    except record_io.NewerSchemaError:
        raise
    except record_io.RecordError as error:
        raise WriteRefused(f"{error}; {launch_steps.STEP_LOG_WAY_OUT}") from None


def _write_anew(new: Record) -> None:
    """Write the record `new` as the one line of its log, under the lock an append to that log holds: what stands at the
    log's path is moved aside first and never deleted, and the line is written whole to a file beside it, which then takes
    the log's name. So a call stopped part-way leaves the old log, no log, or the new one whole. Raises FileExistsError
    where something came to stand there since."""
    log = new.log
    fresh = log.with_name(f".{log.name}.new")
    with record_io.held_lock(log.with_name(f"{log.name}.lock")):
        with contextlib.suppress(FileNotFoundError):
            os.unlink(fresh)
        with open(os.open(fresh, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600), "ab") as out:
            out.write(record_io.encode_line(new.entry))
            out.flush()
            os.fsync(out.fileno())
        if new.aside is not None:
            os.rename(log, new.aside)
        os.link(fresh, log)
        os.unlink(fresh)
        record_io._sync_folder(log.parent)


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
    them. Returned is what the call prints. A piece an earlier append cut off at the step log's end is named before the
    step runs, so that every step reads the log past it; the refusal of a log that does not read for another reason comes
    after the step's own."""
    common_dir = call.common_dir
    log = ucg_records.record_path("step-log", common_dir)
    with launch_steps.launch_lock(common_dir):
        launch_steps.refuse_special_file(log)  # before anything opens it: a pipe would hold the call for ever
        piece = _cut_piece(log)
        if piece:
            _close_end(log)
            print(
                f"note: {log}: the {len(piece)} bytes after its last whole entry were taken for a piece an earlier write cut "
                "off, and named so: they decide nothing. If you added that line by hand, make its decision in `/ucg-resolve`",
                file=sys.stderr,
            )
        fields, records = STEPS[kind](call)
        entry = {
            **fields,
            "schema": launch_steps.STEP_LOG_SCHEMA,
            "entry": kind,
            "written_at": record_io.utc_time(),
            "session_id": call.session_id,
            "answer": call.answer,
        }
        try:  # an entry or a record that is no log line fails here, before anything is written
            named = [launch_steps.named_record(common_dir, record.log, record.entry) for record in records]
            entry[launch_steps.RECORDS_KEY] = named
            record_io.encode_line(entry)
        except record_io.RecordError:
            raise
        except ValueError as error:  # a NaN, say
            raise WriteRefused(f"what the step gives for this decision holds a value no line of a log carries: {error}") from None
        _close_end(log)
        for record in records:
            if not record.stands:
                record.log.parent.mkdir(parents=True, exist_ok=True)
                if record.anew:
                    _write_anew(record)
                else:
                    record_io.append(record.log, record.entry)
        log.parent.mkdir(parents=True, exist_ok=True)
        written = f"wrote the entry of this decision to the step log {log}"
        if records:
            written += f" and its records to {', '.join(dict.fromkeys(str(record.log) for record in records))}"
        _append_entry(common_dir, log, entry, written)
        _read_back(common_dir, records, written)
    return {"entry": entry, "step_log": str(log), **{record.entry["entry"]: record.entry for record in records if record.shown}}


def _print(printed: dict) -> None:
    """Print `printed`. Where standard output takes nothing, a full disk or a reader that is gone, a call that wrote an
    entry raises EntryStands, and the listing, which wrote none, the OSError itself."""
    try:
        print(json.dumps(printed, indent=2), flush=True)
    except OSError as error:
        # What the failed print left in the buffer goes nowhere: the interpreter would fail on it again as it ends.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        if "step_log" not in printed:
            raise
        written = f"wrote the entry of this decision to the step log {printed['step_log']}"
        raise EntryStands(f"{written}, and could not print it: {error}") from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Record an operator's decision: the records of its step, and the step-log entry that names them."
    )
    parser.add_argument("--kind", help="The step the operator answered.")
    parser.add_argument(
        "--answer-file",
        metavar="PATH",
        type=Path,
        help="The file that holds the operator's answer, word for word, written first with the Write tool.",
    )
    parser.add_argument(
        "--pending-limit-stops",
        action="store_true",
        help="Record nothing, and print the pending stops at the limit on failed rounds, which a grant answers; taken alone.",
    )
    args = parser.parse_args(argv)
    given = {"--kind": args.kind, "--answer-file": args.answer_file}
    missing = [option for option, value in given.items() if value is None]
    if args.pending_limit_stops and len(missing) < len(given):
        parser.error("--pending-limit-stops is taken alone, without --kind or --answer-file")
    if missing and not args.pending_limit_stops:
        parser.error(f"the following arguments are required: {', '.join(missing)}")
    # In a moved or a copied folder the `git` path and the handoff slot are below the state root pin copy 1 still names.
    git_call.read_the_old_root()
    try:
        common_dir = ucg_records.find_common_dir()
        handoff = ucg_records.take_handoff(common_dir, old=True)
        if args.pending_limit_stops:
            printed = {"pending_limit_stops": _pending_limit_stops(common_dir)}
        elif args.kind not in STEPS:
            held = ", ".join(sorted(STEPS))
            raise AnswerRefused(f"no step is of the kind {args.kind!r}. The kinds it takes: {held}")
        else:
            printed = _write(args.kind, Call(common_dir, handoff.session_id, _answer(args.answer_file)))
        _print(printed)
    except ucg_records.HandoffMissing as missing:
        said = missing if pin_common.has_pin(common_dir) else f"{_NOTHING}: {_UNPINNED}."
        print(f"UltraCode-Goal: {said}", file=sys.stderr)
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
        ucg_records.UnreadRecord,
        record_io.RecordError,
        OSError,
    ) as error:
        said = str(error).rstrip(".")
        print(f"UltraCode-Goal: {_NOTHING}: {said}. Once that is cleared, make the same call again.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
