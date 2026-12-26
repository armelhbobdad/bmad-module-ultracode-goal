#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""The boundary declaration: what it refuses, what it writes, and how the gated stories of a segment are counted.

A shared kernel module, not a command: scripts import it as
``from lib import boundary``. ``declaration(common_dir, session_id)`` is the
step ``boundary-declaration`` of ``resolve_write.py``, which calls it in process
and appends what it returns. It writes nothing itself.

Its four records, in the order they are written, each one line of a log under the
state root:

1. the stored summary, ``segments/<segment id>/boundary-summary.jsonl``: what
   ``segment_summary.of_repository`` says of the repository at that moment, whole.
   A line of it that reads ``unreadable`` is stored as it is;
2. the end plan-row record, ``plan-rows-end.jsonl`` beside it, as a launch writes
   one of a segment that has none (``end_plan_rows`` in ``preflight_check.py``);
3. the closing entry in the segment's tip record. It names no run and holds no
   story's outcome, so it ends no run and gates no story;
4. the ``boundary`` entry in the segment record: ``declared_at``, the count of the
   segment's gated stories, the minimum its release asks for, and ``short`` where
   the count is below it, a key that is left out where it is not.
   It says what held at the declaration, and the launch that consumes the
   declaration does not count again: a story gated between the two is in the tip
   record, and neither in this count nor in the mark.

The second and the third hold ``written_by``, the kind of the step, which tells
them from a launch's or a run's own. Each counts where a step-log entry names it
(``launch_steps.attested``), so a declaration cut off before its step-log entry
left nothing that counts. The call made again takes each of the first three it
left as it stands, where what it would write is the same but for its time, and
writes it anew where it is not. The ``boundary`` entry it writes anew too, unless
the one left is of the same second, since the time in it is the one a boundary
pass is measured from.

It refuses a segment whose launch did not complete, a second declaration before a
launch consumed the first, a tip record that is lost (``tip_record`` in
``lib/launch_steps.py``), whose way out is the tip ruling, any other record it
needs that is absent or does not read, and a live run of another session in the
middle of a story, told live as a launch tells it: by the latest process the run
recorded (``ucg_records.process_of_another``). It also refuses while an integrity
incident of a branch is open, or while the segment's latest story start holds a
move it could not judge or judged no branch at all: the launch after a declaration
takes each branch where it stands, so nothing would tell of either any more.

``mark_short(common_dir, segment)`` is what a launch asks of the segment it ends
where no declaration counted its stories: one the operator declared by hand, or a
broken-state ruling ended. Where that segment is short, it appends an entry of its
own kind, ``short-segment``, to that segment's record. A launch that runs again
after it stopped appends another only where the count is another one by then.

A segment's gated stories are the ones its tip record holds
(``ucg_records.gated_stories``), with the last story of each open run where it was
started in that segment and has no recorded outcome: the outcome a launch that
ended that run now would record for it (``_ending`` in ``run_launch.py``) counts as
its latest, and is not written.

Stdlib only.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import NamedTuple

from lib import launch_steps, metrics_sources, pin_common, record_io, segment_summary, start_check, ucg_records
from lib.ids import SEGMENT_ID
from lib.ucg_records import record_path

# The stored summary's entry kind, and its log's name in the segment's folder.
SUMMARY = "boundary-summary"
# The key a record of the declaration holds the kind of its step under, and that kind.
WRITTEN_BY = "written_by"
DECLARATION = launch_steps.BOUNDARY_DECLARATION
# The entry a launch appends to the record of a short segment that no declaration counted.
SHORT_ENTRY = "short-segment"


class DeclarationRefused(Exception):
    """A declaration that cannot be recorded as things stand: the message says why, and the way out, after which the same
    call can be made again."""


class DeclarationSpent(Exception):
    """A declaration that is not recorded because the next segment launch is what is due: the message says why, and not to
    make the same call again."""


class Written(NamedTuple):
    """A record of the declaration: the log it goes into and its line; whether the line stands there already, left by a
    call that was cut off; and whether the operator is shown it."""

    log: Path
    entry: dict
    stands: bool = False
    shown: bool = False


def declaration(common_dir, session_id: str) -> tuple[str, list[Written]]:
    """The segment a boundary declaration of the session `session_id` ends, and the records it writes, in order. Raises
    DeclarationRefused, DeclarationSpent, record_io.RecordError, ucg_records.UnreadRecord or OSError before anything is
    written."""
    import preflight_check  # noqa: PLC0415  (a script of the folder above, on sys.path)

    segment = _current(common_dir)
    _refuse_a_launch_that_is_due(common_dir, segment)
    found = launch_steps.tip_record(common_dir, segment)
    if found.lost is not None:
        raise DeclarationRefused(launch_steps.lost_tip_record(common_dir, segment, found).replace(". Way out: ", ". The way out: ", 1))
    tip, held = found.path, found.entries
    launched = _lines(common_dir, _segment_log(common_dir, segment, pin_common.LAUNCH_PLAN_ROWS), 1)
    epic = launched[-1].get("epic")
    if not isinstance(epic, str) or not epic:
        raise _lost(common_dir, f"{_segment_log(common_dir, segment, pin_common.LAUNCH_PLAN_ROWS)}: its last entry names no Epic")
    _refuse_an_open_move(common_dir, segment, held)
    _refuse_another_run_in_mid_story(common_dir, session_id)
    now, shared = record_io.utc_time(), {record_io.SCHEMA_KEY: 1, "segment": segment}
    rows = preflight_check.end_plan_rows(common_dir, segment, epic, Path(launch_steps.top_level(os.getcwd())))
    summary = {**shared, "entry": SUMMARY, "written_at": now, "summary": segment_summary.of_repository(common_dir)}
    closing = {**shared, "entry": ucg_records.CLOSING_ENTRY, WRITTEN_BY: DECLARATION, "written_at": now}
    boundary = {**shared, "entry": launch_steps.BOUNDARY_ENTRY, "declared_at": now, **_counted(common_dir, segment)}
    return segment, [
        _record(_segment_log(common_dir, segment, SUMMARY), summary),
        _record(_segment_log(common_dir, segment, preflight_check.END_PLAN_ROWS), {**rows, WRITTEN_BY: DECLARATION, "written_at": now}),
        _record(tip, closing),
        _record(_segment_log(common_dir, segment, pin_common.SEGMENT_RECORD), boundary, shown=True),
    ]


def _segment_log(common_dir, segment: str, name: str) -> Path:
    return record_path("segment-record", common_dir, segment_id=segment, name=name)


def _record(log: Path, entry: dict, *, shown: bool = False) -> Written:
    """The record `entry` of `log`: the line there that holds the same but for `written_at`, where one does. A `boundary`
    entry holds its time under another key, so one stands for it only where a call of the same second left it."""

    def untimed(held: dict) -> bytes:
        return record_io.encode_line({**held, "written_at": None})

    launch_steps.refuse_special_file(log)
    standing = [held for held in launch_steps.read_log(log, 1) if untimed(held) == untimed(entry)]
    return Written(log, standing[-1] if standing else entry, bool(standing), shown)


# ---------------------------------------------------------------------------
# What the declaration refuses
# ---------------------------------------------------------------------------


def _lost(common_dir, said: str) -> DeclarationRefused:
    """The refusal of a declaration that needs a record which is not there as `said` tells, with the way out where its
    lines are to be had, and the one where they are not: the line the operator appends, since the step of /ucg-resolve
    that writes the entry is the one this refuses (launch_steps.way_to_entry would name it again)."""
    by_hand = pin_common.operator_appends(DECLARATION, common_dir)
    lost = f"where they are lost, this step cannot write the entry, so in place of this call {by_hand}"
    return DeclarationRefused(f"{said}; {launch_steps.LOG_WAY_OUT}, or, {lost}")


def _lines(common_dir, log: Path, schema: int) -> list[dict]:
    """Every entry of the log at `log`, which a segment launch writes: refused where it is absent, holds none or does not
    read."""
    launch_steps.refuse_special_file(log)
    try:
        entries = record_io.read_lines(log, schema=schema)
    except record_io.NewerSchemaError:
        raise
    except FileNotFoundError:
        raise _lost(common_dir, f"{log}: it is absent") from None
    except record_io.RecordError as error:
        raise _lost(common_dir, str(error)) from None
    if not entries:
        raise _lost(common_dir, f"{log}: it holds no entry")
    return entries


def _current(common_dir) -> str | None:
    """The current segment (pin_common.current_segment). Raises where the record of a segment does not read, whichever it
    is, and where pin copy 1 names a later one than the current whose record is gone: the declaration would then end an
    earlier segment than the one in use. Every segment record is looked at here before a reader opens it, and the step log
    before this is called."""
    names = pin_common.segments_latest_first(common_dir)
    for name in names:
        launch_steps.refuse_special_file(_segment_log(common_dir, name, pin_common.SEGMENT_RECORD))
    current = pin_common.current_segment(common_dir)
    for name in names:
        # A record that reads makes its segment the current one, so this raises for each later one that is there. What a
        # launch consumed is told from every record, so an earlier one that does not read raises here too.
        launch_steps.read_log(_segment_log(common_dir, name, pin_common.SEGMENT_RECORD), pin_common.SEGMENT_SCHEMA)
    pinned = (pin_common.read_pin(common_dir) or {}).get("segment")
    if isinstance(pinned, str) and SEGMENT_ID.fullmatch(pinned) and (current is None or pinned > current):
        log = _segment_log(common_dir, pinned, pin_common.SEGMENT_RECORD)
        raise DeclarationRefused(f"{log}: it is absent, and the pin names its segment; {launch_steps.LOG_WAY_OUT}")
    return current


def _refuse_a_launch_that_is_due(common_dir, segment: str | None) -> None:
    """Raise DeclarationSpent where the segment launch is what is due: the current segment `segment` holds no completed
    launch, or a declaration stands that no launch consumed."""
    launch = "the segment launch, preflight_check.py"
    spent = "Do not make the same call again: the segment to end is then another one"
    if launch_steps.unfinished(common_dir, segment):
        named = "there is no segment" if segment is None else f"the launch of the segment {segment} did not complete"
        raise DeclarationSpent(f"{named}, so there is none to end, and a launch is due already. The way out: run {launch}. {spent}")
    declared = [entry for entry, _digest in launch_steps.pending_entries(common_dir) if entry.get("entry") == DECLARATION]
    if declared:
        raise DeclarationSpent(
            f"a boundary declaration made at {launch_steps.time_of(declared[-1])} stands in the step log, and no launch has consumed it. The way out: run "
            f"{launch}, which consumes it and opens the next segment. {spent}"
        )


def _refuse_an_open_move(common_dir, segment: str, entries: list[dict]) -> None:
    """Raise DeclarationRefused where the end of `segment`, whose tip record holds `entries`, would drop a move of a branch:
    an open incident, or a move its latest story start could not judge, as one that judged no branch could not."""
    import preflight_check  # noqa: PLC0415  (a script of the folder above, on sys.path)

    incidents, story, lines = preflight_check.tips_left_open(common_dir, segment, entries)
    said = []
    if incidents:
        moves = (f"{held['ref']} moved from {held['from'] or 'none'} to {held['to'] or 'none'}: {held['why']}" for held in incidents)
        said.append(
            f"a declaration drops no integrity incident of a branch, and the segment {segment} holds {len(incidents)} open: "
            f"{'; '.join(moves)}. The way out: a tip ruling in `/ucg-resolve`, by which the operator accepts the commit the latest "
            "story start found there"
        )
    if lines:
        said.append(
            f"the latest story start of the segment {segment}, of the story {story}, could not tell whether a move of a branch is an "
            "integrity incident, and the launch after a declaration takes each branch where it stands, so nothing would tell of that "
            f"move any more: {'; '.join(lines)}. Then have that story start made again, which judges the move"
        )
    if said:
        raise DeclarationRefused("; ".join(said))


def _open_launches(common_dir) -> list[dict]:
    """The launch entry of each open run, each naming its run and its segment, once every file a reader of theirs opens was
    looked at: the run-history chain, each tip record, and the record of each of those runs."""
    import run_launch  # noqa: PLC0415  (a script of the folder above, on sys.path)

    chain = record_path("run-history", common_dir)
    launch_steps.refuse_special_file(chain)
    launches = run_launch._open_runs(launch_steps.read_log(chain, run_launch._CHAIN_SCHEMA))
    for launch in launches:
        try:
            record = record_path("run-record", common_dir, run_id=launch["run_id"])
        except (KeyError, ValueError):
            record = None  # an id no run has
        if record is None or not isinstance(launch.get("segment"), str):
            raise record_io.RecordError(f"{chain}: the launch entry of an open run names no run or no segment; {launch_steps.LOG_WAY_OUT}")
        launch_steps.refuse_special_file(record)
    for tip in sorted(record_path("tip-record", common_dir, segment_id="any").parent.glob("*.jsonl")):
        launch_steps.refuse_special_file(tip)
    return launches


def _open_story(common_dir, launch: dict) -> str | None:
    """The last story the open run of `launch` started, where no outcome of it is recorded."""
    return ucg_records.previous_story(ucg_records.run_entries(common_dir, launch), "")


def _refuse_another_run_in_mid_story(common_dir, session_id: str) -> None:
    """Raise DeclarationRefused where a run that is not the caller's own goes on in a live process, the one a launch judges
    it by (ucg_records.process_of_another), and is in the middle of a story. The guard refuses the caller of its own run
    there, before this script starts."""
    import run_launch  # noqa: PLC0415  (a script of the folder above, on sys.path)

    caller = ucg_records.walk_to_claude().ancestor
    busy, still_open = [], _open_launches(common_dir)
    launches = ucg_records._launches(launch_steps.read_log(record_path("run-history", common_dir), run_launch._CHAIN_SCHEMA))
    for launch in still_open:
        # The session alone tells the caller's own run here: which process a run goes on in is asked next.
        if ucg_records._names_session(launch, {"session_id": session_id}, None):
            continue
        process = ucg_records.process_of_another(common_dir, launch, launches[launches.index(launch) + 1 :], caller)
        # A process that is gone, or that cannot be told, holds nothing open.
        story = _open_story(common_dir, launch) if process is not None and ucg_records.process_liveness(*process) else None
        if story is not None:
            busy.append(f"the run {launch['run_id']} of the session {launch.get('session_id')} is in the middle of the story {story}")
    if busy:
        ends = start_check.printed_command(run_launch.__file__, "run_launch.py")
        raise DeclarationRefused(
            f"{'; '.join(busy)}, and the declaration would end the segment under it. The way out: let that session finish the "
            f"story and end its run with `{ends} --end`, or close that session"
        )


# ---------------------------------------------------------------------------
# The count, and the `short` mark
# ---------------------------------------------------------------------------


def _counted(common_dir, segment: str) -> dict:
    """The count of the gated stories of `segment`, the minimum for the release the pin names, and `short` where the first
    is below the second."""
    import run_launch  # noqa: PLC0415  (a script of the folder above, on sys.path)

    outcomes = ucg_records.gated_stories(common_dir, segment)
    for launch in _open_launches(common_dir):
        if _open_story(common_dir, launch) is None:
            continue
        _end, closing, problem = run_launch._ending(common_dir, launch, ucg_records.launched_record(common_dir, launch))
        if problem is not None:
            raise record_io.RecordError(f"the last story of the run {launch['run_id']} cannot be read: {problem}")
        if closing is not None and closing.segment == segment:
            outcomes[closing.outcome["story"]] = closing.outcome["outcome"]
    gated = [story for story, outcome in outcomes.items() if outcome in ucg_records.GATED_OUTCOMES]
    minimum = metrics_sources.minimum_gated_stories((pin_common.read_pin(common_dir) or {}).get("ucg_version"))
    counts = {"gated_stories": len(gated), "minimum_gated_stories": minimum}
    return {**counts, "short": True} if len(gated) < minimum else counts


def mark_short(common_dir, segment: str) -> None:
    """Append the `short-segment` entry to the record of `segment`, which the launch that calls this ends, where it is
    short and holds no `boundary` entry that counts, since that one carries the mark. A launch that stopped after it runs
    again whole, and the entry then stands: another is appended only where the count is no longer the one it holds. Where
    the stories cannot be counted, that is said on stderr, and the launch goes on."""
    record = _segment_log(common_dir, segment, pin_common.SEGMENT_RECORD)
    entries = pin_common.segment_entries(common_dir, segment) or []
    try:
        if launch_steps.attested(common_dir, record, [entry for entry in entries if entry.get("entry") == launch_steps.BOUNDARY_ENTRY]):
            return
        launch_steps.refuse_special_file(record_path("tip-record", common_dir, segment_id=segment))
        if not ucg_records.tip_entries(common_dir, segment):
            raise record_io.RecordError(f"{record_path('tip-record', common_dir, segment_id=segment)}: it is absent or holds no entry")
        counted = _counted(common_dir, segment)
    except (record_io.RecordError, OSError) as error:
        print(f"UltraCode-Goal: whether the segment {segment}, which this launch ends, is short cannot be told: {error}", file=sys.stderr)
        return
    marks = [entry.get("gated_stories") for entry in entries if entry.get("entry") == SHORT_ENTRY]
    if marks[-1] != counted["gated_stories"] if marks else "short" in counted:
        launch_steps.write_segment_record(common_dir, segment, [{"entry": SHORT_ENTRY, "written_at": record_io.utc_time(), **counted}])
