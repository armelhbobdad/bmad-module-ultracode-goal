#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""The boundary summary: what UCG's records hold of a repository's current segment, computed from those records and,
for the approvals saved since the segment's launch, from the local settings files.

A shared kernel module, not a command: scripts import it as
``from lib import segment_summary``. `boundary_summary.py` prints the summary of
the working folder's repository, and `status_render.py` the one of the
repository it is given, with the same lines. It reads and nothing else: it
writes no file, takes no lock and starts no process. Of the repository it opens
UCG's records, what `.git` itself points with and the local settings files Claude
Code reads for a checkout, whose `permissions.allow` lists alone it shows. So no line
comes from a story file, a decision log, a run report, a ledger or a heartbeat.

``of_folder(folder)`` is the summary of the repository that folder lies in, and
``of_repository(common_dir)`` the one of the repository whose git common dir is
`common_dir`. Both return plain JSON data, ``pinned`` (whether a segment launch
pinned it) and ``lines``, which a record can hold. Each line is an object with
the name of its section (``line``), its ``state``, and the files it was read
from (``sources``, absolute paths). ``rendered(summary)`` is its text.
``break_and_rearm_listing(common_dir, segments)`` is the pin breaks and re-arms
of the segments it is given, for a segment launch and the close of an Epic to
print. ``saved_approvals(common_dir, segment, *settings_files)`` is what was added
to and removed from the `permissions.allow` lists of those settings files, taken
together, since the launch of a segment, the allow rules UCG's own arming wrote left
out (``launch_steps.arming_rules``), for the section ``segment`` here and for a
story start (`preflight_check.py`), so the two lists cannot part. The list as a file
holds it now is read by ``lib/settings_layers.py`` (``allow_list``).

The sections, in order:

- ``pin``: what the two pin copies hold.
- ``segment``: the current segment (``pin_common.current_segment``) and its
  launch, after each later segment whose record does not read: one whose folder
  is there, or that pin copy 1 or a pin-history copy names. After a launch that
  completed, each entry added to `permissions.allow` since it and each one
  removed, UCG's own allow rules left out (``saved_approvals``), in the local
  settings files Claude Code reads for the checkout the segment's record names
  last as the one its hooks were armed in:
  in a linked worktree the main checkout's too
  (``settings_layers.local_files``). Then each git
  configuration key that names a program and is new at a story start
  (``_key_lines``), as the segment's tip record holds what each start found.
- ``pin-history``: the entries of the segment, in the order the copies hold
  them, each once, with the copies that hold it.
- ``step-log``: the entries since the last pin, from where
  ``launch_steps.step_log_since`` puts its end: the latest listing of the
  segment whose pin completed (of its launch, of a pin break that closed, or of
  a re-arm whose pin-history lines both copies hold), or, where the segment has
  none, the one of the last completed launch. Where the records of a later pin do
  not all stand, the first entry says that the list starts at an earlier one.
- ``breaks-and-re-arms``: the segment's pin breaks and re-arms
  (``break_and_rearm_lines``).
- ``recorded-paths``: each field a launch records of the interpreter, git and gh
  that differs between the last completed launch before the segment's and now.
  It is told against what that launch itself recorded, where a launch prints its
  changes against the latest value of that segment, a re-arm's included. That
  launch is looked for in each earlier segment whose folder is there or that a
  pin-history copy names, a copy a launch kept under its dated name included.
- ``remediation-commits``: the commits made before a run's first story, as the
  segment's tip record holds them. Where a tip ruling wrote that record anew, the
  first line says so, and that which ones the lost record held is not known.
- ``boundary-pass``: how long the pass over the boundary before the segment took:
  from the time of the declaration, in the ``boundary`` entry a step-log entry
  names in the record of the last completed launch's segment before it, to the
  time in the segment's own ``launch`` entry, both shown, in seconds. A segment
  whose launch did not complete ends no pass and starts none.

The states of a line:

- ``n/a``: its source first ships in a later release than the pin's
  (``lib/metrics_sources.py``).
- ``unreadable``: a source that has shipped is missing, does not read, or holds
  less than another record shows, or a place where a record that would change
  the line could stand does not read, with the reason. A section goes on to its
  other sources, but for three: the changed paths and the boundary pass stop at the
  segment whose launch cannot be told, and the step log's one line names the first
  place that does not read. A segment record that is there holds less where a
  pin-history copy holds an entry of its segment that no entry of it carries, a
  pin copy names a pin of that segment it does not hold, or the launch's plan-row
  record stands beside it and it holds nothing: a launch, a pin break and a re-arm
  each write there first.
- ``none``: there is nothing to list, and each file it names read. A folder it
  names was searched: the segments folder, for a launch; the folder of
  ``of_folder``, for a git repository; and the two folders of the repository
  line, where each path ``pin_common.has_pin`` looks at is absent or holds no
  pin digest. The step log is the one record it may name that is absent, which
  is what its line tells, and only where every place a record that shows an
  entry of it could stand reads.
- ``read``: what the source holds. ``fields`` are the values as the record holds
  them; ``unreadable`` names those whose own source does not read, and ``notes``
  says what the values alone do not.

Where the record of a later segment does not read, the sections after ``segment``
speak of the one before it: each line of theirs that is ``read`` or ``none`` names
that segment.

Whatever else goes wrong in one section, an entry no record can hold among
them, makes that section one ``unreadable`` line that names the error, and the
others stand.

No file is opened before what stands at its path is looked at, the files a
library function opens for the summary included: a pipe would hold the reader
for ever. A pipe, a device or a folder where a file a line is read from should
be reads ``unreadable`` (``it is no regular file``), and one where
``pin_common.has_pin`` would open the run-history chain or a segment record
counts as a witness of a pin, as a file it cannot open does. Pin copy 1 names
the state root, so where it is no regular file the pin section says so and each
section is one ``unreadable`` line that says no record of the state root is
read. The start-up check every kernel script runs (``lib/start_check.py``) reads
pin copy 1 of the working folder's repository before this module is loaded, and
is not part of it.

In the text each line stands on one line. A value is bare where it is one word
no other value could be taken for, and else JSON, every character that does not
print written as a JSON escape, so a text a person typed reads back exactly,
adds no line and moves no cursor. Nothing is cut. A key a record is meant to
hold and does not reads ``none recorded``, and a path or a version recorded as
null ``absent``. The ``schema`` key is left out: a record of a newer one than this
release reads is ``unreadable``.

Stdlib only.
"""

from __future__ import annotations

import json
import os
import re
import stat
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

from lib import launch_steps, metrics_sources, pin_common, record_io, settings_layers, ucg_records
from lib.ids import SEGMENT_ID, SEGMENT_PREFIX
from lib.ucg_records import record_path

READ, NONE, UNREADABLE, NOT_SHIPPED = "read", "none", "unreadable", "n/a"
# The line of a repository nothing is read from: it is no section, and has no heading.
REPOSITORY = "repository"
# The segment-record entry `rearm.py` writes.
REARM_ENTRY = "rearm"

_INTERPRETER_PATHS = ("start_path", "real_path")
_OLD_AND_NEW_PATHS = tuple(f"{when}_{field}" for when in ("old", "new") for field in _INTERPRETER_PATHS)
_MOVED_BACK = "listed since an earlier pin, for the records of a later one do not all stand"
_EVERY_ENTRY = "so where the last pin stands is not known and every entry of the step log is listed"
_NO_PIN = "it holds no pin UCG reads, which names the common dir it serves, a state root and a manifest"
_NOT_PLACED = "pin copy 1 is no regular file, and it names the state root, so no record in the state root is read"
# Each pin-history copy, and the kind of the copy a launch that reads a broken-state ruling keeps it as.
_KEPT = (("pin-history-copy", "old-pin-history-copy"), ("pin-history", "old-pin-history"))
_OLD_COPY_HASHES = "old_copy_hashes"
_LOST = "it no longer holds an entry another record shows that it held"


def _line(name: str, state: str, sources, **held) -> dict:
    return {"line": name, "state": state, "sources": [str(source) for source in sources], **held}


def _item(name: str, fields: dict, sources, *, unreadable=(), notes=()) -> dict:
    """A line that shows `fields`, the record's schema left out."""
    held = {key: value for key, value in fields.items() if key != record_io.SCHEMA_KEY}
    return _line(name, READ, sources, fields=held, unreadable=list(unreadable), notes=list(notes))


def _why(error: Exception, path=None) -> str:
    """The reason a line gives for `error`, met while it read the record at `path`."""
    if isinstance(error, FileNotFoundError):
        return "it is absent"
    if isinstance(error, record_io.RecordError):
        return str(error).removeprefix(f"{path}: ")
    if isinstance(error, OSError):
        return f"it cannot be read ({type(error).__name__})"
    return f"{type(error).__name__}: {error}"


def _unreadable(name: str, path, error: Exception) -> dict:
    return _line(name, UNREADABLE, [path], text=_why(error, path))


def _present(path: Path) -> None:
    """Raise where no regular file stands at `path`: a pipe would hold the reader for ever."""
    if not stat.S_ISREG(os.stat(path).st_mode):
        raise record_io.RecordError("it is no regular file")


def _log(path: Path, schema: int) -> list[dict]:
    """Every entry of the log at `path`, which a launch always writes: one that is absent raises too."""
    _present(path)
    return launch_steps.read_log(path, schema)


# ---------------------------------------------------------------------------
# The pin, and the segment
# ---------------------------------------------------------------------------


def _pin_copy(common_dir, kind: str) -> tuple[bytes, dict]:
    """The bytes and the record of the pin copy `kind`."""
    path = record_path(kind, common_dir)
    _present(path)
    return path.read_bytes(), record_io.read(path, schema=pin_common.PIN_SCHEMA)


def _pin_lines(common_dir, _segment) -> list[dict]:
    lines, held = [], []
    for kind in ("pin-copy-1", "pin-copy-2"):
        path = record_path(kind, common_dir)
        try:
            data, pin = _pin_copy(common_dir, kind)
            if kind == "pin-copy-1" and pin_common.read_pin(common_dir) is None:
                raise record_io.RecordError(_NO_PIN)
        except (OSError, record_io.RecordError) as error:
            lines.append(_unreadable("pin", path, error))
            continue
        held.append((data, pin, path))
        if kind != "pin-copy-1":
            continue
        if metrics_sources.release(pin.get("ucg_version")) is None:
            lines.append(_line("pin", UNREADABLE, [path], text=f"its ucg_version, {_shown(pin.get('ucg_version'))}, is no release"))
        if not ucg_records.same_common_dir(pin["common_dir"], common_dir):
            served = _json(pin["common_dir"])
            lines.append(_line("pin", READ, [path], text=f"it serves another git common dir, {served}: this repository folder was moved or copied"))
    same = len(held) == 2 and held[0][0] == held[1][0]
    shown = [(held[0][1], [path for _data, _pin, path in held])] if same else [(pin, [path]) for _data, pin, path in held]
    for pin, paths in shown:
        lines.append(_item("pin", {key: pin[key] for key in _ALWAYS["pin"] if key in pin}, paths))
    if len(held) == 2 and not same:
        lines.append(_line("pin", READ, [path for _data, _pin, path in held], text="the two pin copies do not hold the same bytes"))
    return lines


def _segments_folder(common_dir) -> Path:
    # The folder every segment's folder lies in, found through a segment id that stands for any.
    return record_path("segment-record", common_dir, segment_id="any", name="any").parent.parent


def _segment_record(common_dir, segment: str) -> Path:
    return record_path("segment-record", common_dir, segment_id=segment, name=pin_common.SEGMENT_RECORD)


def _no_segment(name: str, common_dir, more: str = "") -> dict:
    return _line(name, UNREADABLE, [_segments_folder(common_dir)], text=f"no segment record under it reads{more}")


def _pinned_segment(common_dir) -> str | None:
    """The segment pin copy 1 names; None where that copy does not read or names none."""
    try:
        pin = pin_common.read_pin(common_dir) or {}
    except record_io.NewerSchemaError:
        return None
    named = pin.get("segment")
    return named if isinstance(named, str) and SEGMENT_ID.fullmatch(named) else None


def _is_segment(value) -> bool:
    return isinstance(value, str) and bool(SEGMENT_ID.fullmatch(value))


def _later_unread(common_dir, segment: str | None) -> list[tuple[str, dict]]:
    """Each segment later than `segment` whose record does not read, the latest first, with the line that names it: one
    whose folder is there, or that pin copy 1 or a pin-history copy names."""
    found = []
    # A record that reads would make its segment the current one, so none of these does.
    named = {*pin_common.segments_latest_first(common_dir), _pinned_segment(common_dir), *_named_segments(_history_copies(common_dir)[0])}
    named.discard(None)
    for later in sorted((name for name in named if segment is None or name > segment), reverse=True):
        path = _segment_record(common_dir, later)
        try:
            _log(path, pin_common.SEGMENT_SCHEMA)
        except (OSError, record_io.RecordError) as error:
            found.append((later, _unreadable("segment", path, error)))
    return found


def _lost_entries(common_dir, segment: str, entries: list[dict]) -> list[Path]:
    """The records that show that the record of `segment`, which holds `entries`, held another entry: each pin-history
    copy that reads and holds an entry of the segment whose hash none of them carries; each pin copy that names the
    segment and a pin digest none of them holds; and, where there is no entry at all, the launch's plan-row record. A
    launch, a pin break and a re-arm each write to the segment record before they write to any of these."""
    carried = {digest for entry in entries for digest in _carried(entry)}
    pinned = [entry.get(pin_common.PIN_DIGEST_KEY) for entry in entries]
    shown = []
    for path, _entries in _history_copies(common_dir)[0]:
        held = _history_lines(path)[1]
        if any(json.loads(line).get("segment") == segment and pin_common.line_hash(line) not in carried for line in held):
            shown.append(path)
    for kind in ("pin-copy-1", "pin-copy-2"):
        try:
            pin = _pin_copy(common_dir, kind)[1]
        except (OSError, record_io.RecordError):
            continue
        if pin.get("segment") == segment and pin.get(pin_common.PIN_DIGEST_KEY) not in pinned:
            shown.append(record_path(kind, common_dir))
    plan = record_path("segment-record", common_dir, segment_id=segment, name=pin_common.LAUNCH_PLAN_ROWS)
    return [*shown, plan] if not entries and os.path.lexists(plan) else shown


def _segment_lines(common_dir, segment: str | None) -> list[dict]:
    lines = [line for _later, line in _later_unread(common_dir, segment)]
    if segment is None:
        return [*lines, _no_segment("segment", common_dir)]
    path = _segment_record(common_dir, segment)
    try:
        entries = _log(path, pin_common.SEGMENT_SCHEMA)
    except (OSError, record_io.RecordError) as error:
        return [*lines, _unreadable("segment", path, error)]
    launches = [entry for entry in entries if entry.get("entry") == pin_common.LAUNCH_ENTRY]
    lost = [] if launches else _lost_entries(common_dir, segment, entries)
    if lost:
        text = f"{_LOST}, so whether the launch of {segment} completed is not known"
        return [*lines, _line("segment", UNREADABLE, [path, *lost], text=text)]
    if not launches:
        text = f"the launch of {segment} did not complete: its record holds no {pin_common.LAUNCH_ENTRY} entry"
        return [*lines, _line("segment", READ, [path], text=text)]
    told = {"segment": segment, **{key: launches[0][key] for key in ("reason", "launched_at") if key in launches[0]}}
    return [*lines, _item("segment", told, [path]), *_approval_lines(common_dir, segment), *_key_lines(common_dir, segment)]


# ---------------------------------------------------------------------------
# The approvals saved since the segment's launch
# ---------------------------------------------------------------------------

# The list Claude Code saves an approval in, and the key of a segment's `launch` entry that holds it as it stood then.
_ALLOW = settings_layers.ALLOW
_ALLOW_AT_LAUNCH = "permissions_allow"


class SavedApprovals(NamedTuple):
    """What changed in the `permissions.allow` lists of a checkout's settings files, taken together, since the launch of a
    segment: the entries added, in the files' order, and the ones removed, in the launch's, each once and as it stands, but
    for the allow rules UCG's own arming wrote, which no person approved.
    Where it is not known, None for both, and under `unread` the file or folder that keeps it so and why."""

    added: list[str] | None
    removed: list[str] | None
    unread: tuple[Path, str] | None


def _texts(value) -> bool:
    return isinstance(value, list) and all(isinstance(entry, str) for entry in value)


def saved_approvals(common_dir, segment: str | None, *settings_files: Path) -> SavedApprovals:
    """What was added to and removed from the `permissions.allow` lists of `settings_files`, taken together, since the launch
    of `segment`, told against the list that segment's own `launch` entry holds, which no pin break and no re-arm writes
    again. An entry counts by its exact text, once: another order and a second copy, in the same file or in another one, are
    no change. A rule UCG's own arming wrote is neither added nor removed, whoever changed it, and that too is told by its
    exact text (launch_steps.arming_rules). Where one of the files does not read, what changed is not known."""
    if segment is None:
        return SavedApprovals(None, None, (_segments_folder(common_dir), "no segment record under it reads"))
    path = _segment_record(common_dir, segment)
    try:
        entries = _log(path, pin_common.SEGMENT_SCHEMA)
        launches = [entry for entry in entries if entry.get("entry") == pin_common.LAUNCH_ENTRY]
        if not launches and _lost_entries(common_dir, segment, entries):
            raise record_io.RecordError(f"{_LOST}, so whether the launch of {segment} completed is not known")
        if not launches:
            raise record_io.RecordError(f"it holds no {pin_common.LAUNCH_ENTRY} entry, so the launch of {segment} did not complete")
        launched = launches[0].get(_ALLOW_AT_LAUNCH)
        if not _texts(launched):
            raise record_io.RecordError(f"its {pin_common.LAUNCH_ENTRY} entry holds no list of texts under {_ALLOW_AT_LAUNCH}")
        held: list[str] = []
        for path in map(Path, settings_files):
            held += settings_layers.allow_list(path)
    except (OSError, record_io.RecordError) as error:
        return SavedApprovals(None, None, (path, _why(error, path)))
    own = launch_steps.arming_rules(common_dir)
    added = [entry for entry in dict.fromkeys(held) if entry not in launched and entry not in own]
    return SavedApprovals(added, [entry for entry in dict.fromkeys(launched) if entry not in held and entry not in own], None)


def _approval_lines(common_dir, segment: str) -> list[dict]:
    """The lines of the approvals saved since the launch of `segment`, which completed, in the local settings files Claude
    Code reads for the checkout its record names last as the one the hooks were armed in, whatever the working folder. Each
    line names every file that was read."""
    record, unknown = _segment_record(common_dir, segment), f"so what was added to or removed from {_ALLOW} since the launch of {segment} is not known"
    armed = [entry.get(launch_steps.ARMED_CHECKOUT_KEY) for entry in _log(record, pin_common.SEGMENT_SCHEMA)]
    named = [folder for folder in armed if isinstance(folder, str)]
    if not named:
        return [_line("segment", UNREADABLE, [record], text=f"it names no checkout the hooks were armed in, {unknown}")]
    if not os.path.isdir(named[-1]):
        return [_line("segment", UNREADABLE, [named[-1]], text=f"the checkout the hooks were armed in last is no folder any more, {unknown}")]
    settings = settings_layers.local_files(named[-1]).there
    found = saved_approvals(common_dir, segment, *settings)
    if found.unread is not None:
        path, why = found.unread
        return [_line("segment", UNREADABLE, [path], text=f"{why}, {unknown}")]
    told = [f"added to {_ALLOW} since the launch: {_json(entry)}" for entry in found.added]
    told += [f"removed from {_ALLOW} since the launch: {_json(entry)}" for entry in found.removed]
    if not told:
        text = f"none: no entry was added to or removed from {_ALLOW} since the launch of {segment}, UCG's own allow rules aside"
        return [_line("segment", NONE, [record, *settings], text=text)]
    return [_line("segment", READ, [record, *settings], text=text) for text in told]


# ---------------------------------------------------------------------------
# The program-valued git keys new at a story start
# ---------------------------------------------------------------------------


def _told_by(common_dir, segment: str) -> tuple[launch_steps.TipRecord | None, str | None, list[Path]]:
    """The tip record of `segment`; None and why where it tells nothing of the story starts: it is lost
    (launch_steps.tip_record), a newer UCG release wrote in it, or the step log does not tell whether the tip ruling that
    wrote it anew counts. And the files that say so."""
    path = record_path("tip-record", common_dir, segment_id=segment)
    try:
        found = launch_steps.tip_record(common_dir, segment)
    except ucg_records.UnreadRecord as error:
        return None, str(error).removeprefix(f"{path}: "), [path]
    if found.untold is not None:
        why = f"{found.untold.partition('; ')[0]}, so whether the tip ruling that wrote the tip record anew counts is not known"
        return None, why, [record_path("step-log", common_dir), path]
    return (found if found.lost is None else None), found.lost, [path]


def _keys_found(record: launch_steps.TipRecord) -> list[tuple[dict, list[str] | None]]:
    """Each story start of the tip record `record`, in order, with the program-valued git keys it found; None for one whose
    entry holds no list of them."""
    starts = [entry for entry in record.entries if entry.get("entry") == ucg_records.STORY_START_ENTRY]
    return [(entry, entry[ucg_records.PROGRAM_KEYS] if _texts(entry.get(ucg_records.PROGRAM_KEYS)) else None) for entry in starts]


def _opened_no_record(common_dir, segment: str) -> bool:
    """Whether the launch of `segment`, which no pin-history copy names, stopped before it opened a tip record: its record
    reads, lost no entry and holds no `launch` entry, and nothing stands where its tip record would. A launch opens that
    record before it writes a pin or its history."""
    entries = pin_common.segment_entries(common_dir, segment)
    launched = entries is None or any(entry.get("entry") == pin_common.LAUNCH_ENTRY for entry in entries)
    if launched or _lost_entries(common_dir, segment, entries):
        return False
    return not os.path.lexists(record_path("tip-record", common_dir, segment_id=segment))


def _keys_before(common_dir, segment: str) -> tuple[list[str] | None, list[Path], list[dict]]:
    """The program-valued git keys the latest story start before the first one of `segment` found, that holds a list of
    them, with the tip record it stands in; None and no record where no earlier one that reads holds such a start. And a line
    for each tip record nearer than that one that tells nothing: a start in it may be the later one."""
    unread, named = [], _named_segments(_history_copies(common_dir)[0])
    for earlier in sorted({*pin_common.segments_latest_first(common_dir), *named}, reverse=True):
        if earlier >= segment or (earlier not in named and _opened_no_record(common_dir, earlier)):
            continue
        record, why, sources = _told_by(common_dir, earlier)
        if record is None:
            unknown = f"so whether a story start of it comes before the first one of {segment}, and with which program-valued git keys, is not known"
            unread.append(_line("segment", UNREADABLE, sources, text=f"{why}, {unknown}"))
            continue
        lists = [keys for _start, keys in _keys_found(record) if keys is not None]
        if lists:
            return lists[-1], sources, unread
    return None, [], unread


def _recorded_as(key: str, entry: dict) -> str:
    return _shown(entry[key]) if key in entry else "none recorded"


def _key_lines(common_dir, segment: str) -> list[dict]:
    """The lines of the git configuration keys that name a program and are new at a story start of `segment`, from the list
    each start's entry in its tip record holds, by name: a line for each key a start's list holds and the list of the start
    before it does not. The start before the first one is the latest one of an earlier segment on record (_keys_before).

    The lists hold names alone, those of the repository's own configuration. So a key removed and added again is new again,
    a key whose value changed is listed nowhere, and neither is one of the user's, the system's or a worktree's own
    configuration, nor one of a file the configuration includes, whose `include.path` is itself a key a list holds.

    With no list on record before it, one line gives what the first start found and says that nothing tells which are new. A
    start whose entry holds no list has a line that says so, and the next one is told against the last list there is. A tip
    record that tells nothing (_told_by) is one `unreadable` line, one a tip ruling wrote anew says when it was, and where
    nothing is new and every record looked in reads, the line is `none`."""
    record, why, sources = _told_by(common_dir, segment)
    if record is None:
        text = f"{why}, so which program-valued git keys are new at a story start of {segment} is not known"
        return [_line("segment", UNREADABLE, sources, text=text)]
    anew, told, looked_in = [], [], sources
    if launch_steps.TIP_RULING_KEY in record.opened:
        when = _recorded_as("opened_at", record.opened)
        text = f"a tip ruling wrote the tip record of {segment} anew at {when}: which program-valued git keys the story starts before it found is not known"
        anew = [_line("segment", READ, sources, text=text)]
    found = _keys_found(record)
    before, earlier = None, []
    if any(keys is not None for _start, keys in found):
        before, earlier, told = _keys_before(common_dir, segment)
        looked_in = [*sources, *earlier]
    for start, keys in found:
        which = f"the story start of {_recorded_as('story', start)} at {_recorded_as('written_at', start)}"
        if keys is None and start.get(ucg_records.PROGRAM_KEYS, "") is None:
            text = f"{which} could not read the git configuration of the repository, so which program-valued keys are new at it is not known"
            told.append(_line("segment", READ, sources, text=text))
        elif keys is None:
            text = f"the entry of {which} holds no list of program-valued git keys, so which are new at it is not known"
            told.append(_line("segment", READ, sources, text=text))
        elif before is None:
            text = f"program-valued git keys at {which}, with none before it on record to tell which are new: {_json(keys)}"
            told += [_line("segment", READ, sources, text=text)] if keys else []
        else:
            new = [key for key in keys if key not in before]
            told += [_line("segment", READ, [*sources, *earlier], text=f"program-valued git key new at {which}: {_json(key)}") for key in new]
        if keys is not None:
            before, earlier = keys, []
    if not told:
        text = f"none: no program-valued git key is new at a story start the tip record of {segment} holds"
        told = [_line("segment", NONE, looked_in, text=text)]
    return [*anew, *told]


# ---------------------------------------------------------------------------
# The pin history
# ---------------------------------------------------------------------------


def _history_lines(path: Path) -> tuple[bytes, list[bytes]]:
    """The bytes of the pin-history copy at `path`, and its lines by the log rule, each a pin-history entry."""
    _present(path)
    data = path.read_bytes()
    held = record_io.log_lines(data)
    for line in held:
        record_io.check(json.loads(line), schema=pin_common.HISTORY_SCHEMA)
    return data, held


def _histories(common_dir, name: str) -> tuple[list[dict], list[tuple[Path, bytes, list[bytes]]]]:
    """The `unreadable` line of each pin-history copy that does not read, for the section `name`, and each one that
    does: its path, its bytes, and its lines by the log rule."""
    lines, copies = [], []
    for kind, _kept in _KEPT:
        path = record_path(kind, common_dir)
        try:
            data, held = _history_lines(path)
        except (OSError, record_io.RecordError) as error:
            lines.append(_unreadable(name, path, error))
        else:
            copies.append((path, data, held))
    return lines, copies


def _history_copies(common_dir) -> tuple[list[tuple[Path, list[dict]]], list[tuple[Path, Exception]]]:
    """Each pin-history copy that reads, with its entries, and each one that does not, with the error: the two copies,
    then each copy a launch that read a broken-state ruling kept under its dated name, as an entry of a copy that reads
    names it by a hash that is not null (the `old_copy_hashes` its `opt-in` entry holds, under its segment)."""
    read, unread, waiting = [], [], [record_path(kind, common_dir) for kind, _kept in _KEPT]
    while waiting:
        path = waiting.pop(0)
        if path in [*(found for found, _entries in read), *(found for found, _error in unread)]:
            continue
        try:
            entries = [json.loads(line) for line in _history_lines(path)[1]]
        except (OSError, record_io.RecordError) as error:
            unread.append((path, error))
            continue
        read.append((path, entries))
        for entry in entries:
            hashes, segment = entry.get(_OLD_COPY_HASHES), entry.get("segment")
            if isinstance(hashes, dict) and _is_segment(segment):
                date = segment.removeprefix(SEGMENT_PREFIX)
                waiting += [record_path(kept, common_dir, date=date) for kind, kept in _KEPT if hashes.get(kind) is not None]
    return read, unread


def _kept_histories(common_dir, name: str) -> tuple[list[dict], list[tuple[Path, bytes, list[bytes]]]]:
    """What _histories gives, of each pin-history copy a launch kept under its dated name instead."""
    read, lost = _history_copies(common_dir)
    live = [record_path(kind, common_dir) for kind, _kept in _KEPT]
    lines = [_unreadable(name, path, error) for path, error in lost if path not in live]
    return lines, [(path, *_history_lines(path)) for path, _entries in read if path not in live]


def _named_segments(read: list[tuple[Path, list[dict]]]) -> dict[str, list[Path]]:
    """Each segment an entry of the pin-history copies `read` names, with the copies that name it. A launch appends its
    entry before its record's `launch` entry, so a segment no copy names never completed its launch."""
    named: dict[str, list[Path]] = {}
    for path, entries in read:
        for segment in (entry.get("segment") for entry in entries):
            if _is_segment(segment) and path not in named.setdefault(segment, []):
                named[segment].append(path)
    return named


def _merged(copies: list[tuple[Path, bytes, list[bytes]]]) -> list[tuple[bytes, list[Path]]]:
    """Each line of the pin-history copies `copies`, once, with the copies that hold it: in the order the first copy
    holds them, a line only the second holds after the one it follows there."""
    order: list[bytes] = []
    for _path, _data, lines in copies:
        place = 0
        for line in lines:
            if line not in order:
                order.insert(place, line)
            place = order.index(line) + 1
    return [(line, [path for path, _data, lines in copies if line in lines]) for line in order]


def _entries_of(copies, segment: str) -> list[tuple[str, dict, list[Path]]]:
    """Each pin-history entry of `segment`, one that names no segment among them, with its hash and the copies that
    hold it. An entry of another segment is left out."""
    found = []
    for line, paths in _merged(copies):
        entry = json.loads(line)
        named = entry.get("segment")
        if named == segment or not (isinstance(named, str) and SEGMENT_ID.fullmatch(named)):
            found.append((pin_common.line_hash(line), entry, paths))
    return found


def _carried(entry: dict) -> list[str]:
    """The hashes of the pin-history entries the segment-record entry `entry` carries."""
    hashes = entry.get(pin_common.CARRIED_KEY)
    return [value for value in hashes if isinstance(value, str)] if isinstance(hashes, list) else []


def _pin_history_lines(common_dir, segment: str | None) -> list[dict]:
    if segment is None:
        return [_no_segment("pin-history", common_dir)]
    lines, copies = _histories(common_dir, "pin-history")
    if not copies:
        return lines
    paths = [path for path, _data, _held in copies]
    found = _entries_of(copies, segment)
    lines += [_item("pin-history", entry, held_by) for _digest, entry, held_by in found]
    # A launch and a pin break write the entry that carries these hashes last, once both copies hold the lines.
    record = _segment_record(common_dir, segment)
    written = (pin_common.LAUNCH_ENTRY, launch_steps.PIN_BREAK_CLOSING)
    entries = pin_common.segment_entries(common_dir, segment) or []
    completed = [entry for entry in entries if entry.get("entry") in written]
    held = {pin_common.line_hash(line) for _path, _data, held_lines in copies for line in held_lines}
    lost = list(dict.fromkeys(digest for entry in completed for digest in _carried(entry) if digest not in held))
    which = "neither copy" if len(copies) == 2 else "no copy that reads"
    for digest in lost:
        text = f"{which} holds the entry whose hash is {_shown(digest)}, which the segment's record carries"
        lines.append(_line("pin-history", UNREADABLE, [*paths, record], text=text))
    if len(copies) == 2 and not pin_common.histories_agree(copies[0][1], copies[1][1], pin_common.carried_hashes(common_dir)):
        lines.append(_line("pin-history", READ, paths, text="the two pin-history copies do not agree"))
    if found or lost:
        return lines
    shown = _lost_entries(common_dir, segment, entries)
    if shown:
        text = f"{_LOST}, so whether the pin history held an entry of {segment} is not known"
        lines.append(_line("pin-history", UNREADABLE, [record, *shown], text=text))
    else:
        lines.append(_line("pin-history", NONE, paths, text=f"none: no entry of {segment}"))
    return lines


# ---------------------------------------------------------------------------
# The step log since the last pin
# ---------------------------------------------------------------------------


def _listing(common_dir, segment: str) -> Path:
    return record_path("segment-record", common_dir, segment_id=segment, name=launch_steps.STEP_LOG_LISTING)


def _ends(entries: list[dict]) -> list[int]:
    """Where each step-log listing of `entries` says the step log ended."""
    return [entry["to"] for entry in entries if isinstance(entry.get("to"), int) and not isinstance(entry["to"], bool)]


def _from_the_step_log(entry: dict) -> bool:
    """Whether a launch took the pin-history entry `entry` from a step-log entry: the ruling of a pin break, and the
    `opt-in` entry of a broken-state ruling. A re-arm's ruling is the word typed at its terminal."""
    kind = entry.get(pin_common.CLASS_KEY)
    return kind == pin_common.OPT_IN_CLASS or (kind == "ruling" and entry.get("reason") == launch_steps.PIN_BREAK_ENTRY)


def _empty_step_log(common_dir, log: Path) -> dict:
    """The line of a step log that is absent or holds no entry. It holds none before the first decision. Where another
    record shows that it held one, it lost it: a listing of a segment that counts one, a segment record that carries
    the hash of one it consumed, or a pin-history entry a launch took from one (_from_the_step_log).

    Where none does, `none` is told only where every place such a record would stand in reads: pin copy 1 holds a pin
    that serves this common dir, so the state root is the one it names; the state root and its segments folder list;
    the record of each segment whose folder is there, or that pin copy 1 or a pin-history copy names, reads and lost no
    entry another record shows (_lost_entries), and its listing reads where it is there or the record holds a `pin-write`
    entry, which a launch and a pin break write after it; and every pin-history copy reads. Else whether it held an entry
    is not known, and the line names the first place that does not read: a segment's folder where the folder is gone."""
    shown, unread = [], []

    def not_read(where: Path, error: Exception, path: Path) -> list[dict]:
        text = f"{_why(error, path)}, so whether the step log held an entry is not known"
        return [_line("step-log", UNREADABLE, [where], text=text)]

    pin = record_path("pin-copy-1", common_dir)
    try:
        _present(pin)
        held = pin_common.read_pin(common_dir)
        if held is None:
            raise record_io.RecordError(_NO_PIN)
        if not ucg_records.same_common_dir(held["common_dir"], common_dir):
            raise record_io.RecordError("it serves another git common dir")
    except (OSError, record_io.RecordError) as error:
        unread += not_read(pin, error, pin)
    segments = _segments_folder(common_dir)
    for folder in (ucg_records.state_root(common_dir), segments):
        try:
            os.listdir(folder)
        except OSError as error:
            unread += not_read(folder, error, folder)
    read, lost = _history_copies(common_dir)
    names = {*pin_common.segments_latest_first(common_dir), _pinned_segment(common_dir), *_named_segments(read)}
    names.discard(None)
    for segment in sorted(names, reverse=True):
        record, listing = _segment_record(common_dir, segment), _listing(common_dir, segment)
        try:
            entries = _log(record, pin_common.SEGMENT_SCHEMA)
        except (OSError, record_io.RecordError) as error:
            entries, failed = None, error
        # A launch and a pin break write their listing before their `pin-write` entry.
        listed = entries is not None and any(entry.get("entry") == pin_common.PIN_WRITE_ENTRY for entry in entries)
        if listed or os.path.lexists(listing):
            try:
                if any(end > 0 for end in _ends(_log(listing, launch_steps.LISTING_SCHEMA))):
                    shown += [listing]
            except (OSError, record_io.RecordError) as error:
                unread += not_read(listing, error, listing)
        if entries is None:
            unread += not_read(record if os.path.lexists(record.parent) else record.parent, failed, record)
        elif any(entry.get(launch_steps.CONSUMED_KEY) for entry in entries):
            shown += [record]
        elif _lost_entries(common_dir, segment, entries):
            unread += not_read(record, record_io.RecordError(_LOST), record)
    shown += [path for path, entries in read if any(map(_from_the_step_log, entries))]
    for path, error in lost:
        unread += not_read(path, error, path)
    if shown:
        return _line("step-log", UNREADABLE, [log, shown[0]], text="it holds no entry, and another record shows that it held one")
    if unread:
        return unread[0]
    return _line("step-log", NONE, [log, pin, segments, *(path for path, _entries in read)], text="none: no decision has been recorded")


def _step_log_lines(common_dir, segment: str | None) -> list[dict]:
    log = record_path("step-log", common_dir)
    try:
        if os.path.lexists(log):
            _present(log)
        entries = launch_steps.step_log_entries(common_dir)
    except (OSError, record_io.RecordError) as error:
        return [_unreadable("step-log", log, error)]
    if not entries:
        return [_empty_step_log(common_dir, log)]
    if segment is None:
        return [_no_segment("step-log", common_dir, f", {_EVERY_ENTRY}"), *(_item("step-log", entry, [log]) for entry in entries)]
    since, start, lines, sources, moved = pin_common.last_launch_segment(common_dir), 0, [], [log], False
    where = _segment_record(common_dir, segment)
    try:
        # Whether the pin of a re-arm's listing completed is read from both pin-history copies, a folder there as none.
        for kind in ("pin-history-copy", "pin-history"):
            where = record_path(kind, common_dir)
            if where.exists() and not where.is_dir():
                _present(where)
        # The segment's own listing, of its launch, a pin break or a re-arm, once the pin it was made for completed.
        where = _segment_record(common_dir, segment)
        if launch_steps.completed_listings(common_dir, segment):
            since = segment
        # A record that lost entries, of the segment or of one passed on the way to `since`, may have held a later pin's.
        for passed in pin_common.segments_latest_first(common_dir):
            where = _segment_record(common_dir, passed)
            if (since or "") <= passed <= segment and _lost_entries(common_dir, passed, pin_common.segment_entries(common_dir, passed) or []):
                raise record_io.RecordError(_LOST)
        if since is not None:
            where = _listing(common_dir, since)
            sources = [log, where]
            listed = _log(where, launch_steps.LISTING_SCHEMA)
            completed = launch_steps.completed_listings(common_dir, since)
            ends = _ends([entry for entry in listed if pin_common.entry_hash(entry) in completed])
            if not ends:
                raise record_io.RecordError("it holds no listing of a completed pin")
            if not 0 <= ends[-1] <= len(entries):
                text = f"it holds fewer entries ({len(entries)}) than the last pin's listing counts ({ends[-1]}), so every entry of the step log is listed"
                lines = [_line("step-log", UNREADABLE, sources, text=text)]
            # A listing after that one, or one the record names that is not there, is of a pin whose records do not all stand.
            moved = max(_ends(listed)) > ends[-1] or not completed <= {pin_common.entry_hash(entry) for entry in listed}
            start, entries = launch_steps.step_log_since(common_dir, since)
    except Exception as error:  # noqa: BLE001 (whatever keeps the start from being told, the entries are still listed)
        lines += [_line("step-log", UNREADABLE, [where], text=f"{_why(error, where)}, {_EVERY_ENTRY}")]
    first = [_MOVED_BACK] if moved else []
    lines += [_item("step-log", entry, [log], notes=() if index else first) for index, entry in enumerate(entries[start:])]
    return lines or [_line("step-log", NONE, sources, text="none: no entry since the last pin")]


# ---------------------------------------------------------------------------
# Pin breaks and re-arms
# ---------------------------------------------------------------------------

_RULING_FIELDS = ("reason", "old_pin_digest", "new_pin_digest", "ruling", "ruling_class", "boundary")


def break_and_rearm_lines(common_dir, segment: str) -> list[dict]:
    """The lines of the pin breaks and re-arms of `segment`, the current segment or one that ended, whose entries a
    launch that read a broken-state ruling since may have kept in a pin-history copy under its dated name.

    The lines of each `pin-break` and `rearm` entry of its record, in order. Such an entry has a line for each `ruling`
    entry of the pin history whose hash it carries, which holds its reason, its pin digests and the operator's ruling,
    so an entry that carries two has two lines. One whose hashes no copy that reads holds has one line that says so, and
    one that carries none, a re-arm that wrote no pin, has one line that says it wrote none. The old interpreter paths
    are the ones the record held before that entry, the new ones the entry's own. A pin break no `pin-break-consumed`
    entry follows stopped part way, and the one that ran again is another line. A `ruling` entry of the segment no such
    entry carries is a line too, after them. Where none of these lines stands, the `none` line is told only where the
    record read, since a re-arm that wrote no pin and a pin break stopped before its ruling entry stand in it alone. A
    record that lost entries (_lost_entries) may have held one of those, so a line says so and no `none` line stands."""
    name, record = "breaks-and-re-arms", _segment_record(common_dir, segment)
    lines, copies = _histories(common_dir, name)
    if segment != pin_common.current_segment(common_dir):
        unread, kept = _kept_histories(common_dir, name)
        lines, copies = lines + unread, copies + kept
    read = [path for path, _data, _held in copies]
    try:
        entries = _log(record, pin_common.SEGMENT_SCHEMA)
    except (OSError, record_io.RecordError) as error:
        lines.append(_unreadable(name, record, error))
        entries, read = [], []
    else:
        read.insert(0, record)
        lost = _lost_entries(common_dir, segment, entries)
        if lost:
            text = f"{_LOST}, so whether {segment} had a pin break or a re-arm that is not listed is not known"
            lines.append(_line(name, UNREADABLE, [record, *lost], text=text))
            read = []
    rulings = {digest: (entry, paths) for digest, entry, paths in _entries_of(copies, segment) if entry.get("class") == "ruling"}
    items, joined, held = [], set(), {}
    for index, entry in enumerate(entries):
        own = {field: entry[field] for field in _INTERPRETER_PATHS if field in entry}
        kind = entry.get("entry")
        if kind in (launch_steps.PIN_BREAK_ENTRY, REARM_ENTRY):
            carried = _carried(entry)
            found = [digest for digest in carried if digest in rulings]
            joined.update(found)
            fields = {key: entry[key] for key in ("entry", "written_at") if key in entry}
            fields.update({f"old_{field}": value for field, value in held.items()})
            fields.update({f"new_{field}": value for field, value in own.items()})
            if pin_common.PIN_DIGEST_KEY in entry:
                fields["new_pin_digest"] = entry[pin_common.PIN_DIGEST_KEY]
            stopped = []
            if kind == launch_steps.PIN_BREAK_ENTRY and not _closed(entries[index + 1 :]):
                stopped = [f"it stopped part way, since no {launch_steps.PIN_BREAK_CLOSING} entry follows it"]
            for ruling, paths in (rulings[digest] for digest in found):
                told = {**fields, **{key: ruling[key] for key in _RULING_FIELDS if key in ruling}}
                items.append(_item(name, told, [record, *paths], notes=stopped))
            if carried and not found:
                note = f"no pin-history copy that reads holds the ruling entry it carries, {_shown(carried[-1])}"
                sources = [record, *(path for path, _data, _held in copies)]
                items.append(_item(name, fields, sources, unreadable=("reason", "old_pin_digest"), notes=[note, *stopped]))
            elif not carried:
                items.append(_item(name, fields, [record], notes=["it wrote no pin", *stopped]))
        held.update(own)
    for digest, (ruling, paths) in rulings.items():
        if digest not in joined:
            fields = {key: ruling[key] for key in ("written_at", *_RULING_FIELDS) if key in ruling}
            note = f"no {launch_steps.PIN_BREAK_ENTRY} or {REARM_ENTRY} entry of the segment's record carries it"
            items.append(_item(name, fields, [*paths, record], unreadable=("entry", *_OLD_AND_NEW_PATHS), notes=[note]))
    if not items and read:
        lines.append(_line(name, NONE, read, text=f"none: no pin break and no re-arm of {segment}"))
    return lines + items


def _closed(later: list[dict]) -> bool:
    """Whether the closing entry of a pin break is among the entries `later`, after it and before the next one's."""
    for entry in later:
        if entry.get("entry") == launch_steps.PIN_BREAK_CLOSING:
            return True
        if entry.get("entry") == launch_steps.PIN_BREAK_ENTRY:
            return False
    return False


def _break_and_rearm_lines(common_dir, segment: str | None) -> list[dict]:
    return [_no_segment("breaks-and-re-arms", common_dir)] if segment is None else break_and_rearm_lines(common_dir, segment)


def break_and_rearm_listing(common_dir, segments) -> list[dict]:
    """What a segment launch prints of the segment that ended, and the close of an Epic of each of its segments: an item
    for each line break_and_rearm_lines gives of each of `segments`, in order, naming its segment and its sources. A pin
    break or a re-arm holds the values the line shows, with the words of the summary's text where one is not held
    (_missing). Any other line is one text, under its state: `none` where the segment had no pin break and no re-arm, and
    `unreadable`. A segment whose records raise something else is one `unreadable` item, so this raises for none."""
    name, items = "breaks-and-re-arms", []
    for segment in segments:
        try:
            lines = break_and_rearm_lines(common_dir, segment)
        except Exception as error:  # noqa: BLE001 (the item names it, and the other segments stand)
            lines = [_failed(name, "segment-record", common_dir, segment, error)]
        for line in lines:
            told = {line["state"]: line["text"].removeprefix(f"{NONE}: ")} if "text" in line else _values(line)
            items.append({"segment": segment, **told, "sources": line["sources"]})
    return items


# ---------------------------------------------------------------------------
# The recorded interpreter and tool paths
# ---------------------------------------------------------------------------


def _recorded(entries: list[dict]) -> dict:
    """The latest value `entries` of a segment record hold of each field a launch records, a null one kept."""
    held = {}
    for entry in entries:
        held.update({field: entry[field] for field in launch_steps.RECORDED_FIELDS if field in entry})
    return held


class _Before(NamedTuple):
    """The last completed launch before a segment's, as _launch_before finds it. `told` is false where it cannot be told,
    and `lines` then say why, `unreadable` ones only; else they are what the walk says of the segments it passed.
    `segment` is the one that launch opened, None where none completed; `entries` are its record's, `launch` the place of
    the `launch` entry among them, and `copies` the pin-history copies that read."""

    lines: list[dict]
    told: bool
    segment: str | None
    entries: list[dict]
    launch: int
    copies: list[Path]


def _launch_before(name: str, common_dir, segment: str, passed: str) -> _Before:
    """The last completed launch before the one of `segment`, for the section `name`: the latest earlier segment, of those
    whose folder is there or that a pin-history copy names, whose record reads and holds a `launch` entry. One whose
    record reads and holds none is passed. One whose record is missing or does not read, where a copy that reads names it
    or where a copy does not read, leaves that launch not known, and so does one that reads, holds none and lost an entry
    another record shows (_lost_entries). One no copy names while every copy reads never pinned:
    its record is named `unreadable`, a `none` line says why the walk goes on, in the words `passed`, and it goes on.
    Where no earlier segment holds that launch, a copy that does not read leaves it not known too."""
    read, lost = _history_copies(common_dir)
    named, copies = _named_segments(read), [path for path, _entries in read]
    untold = f"so the last completed launch before the one of {segment} cannot be told"
    lines = []

    def unknown(*more: dict) -> _Before:
        return _Before([*_unread_only(lines), *more], False, None, [], 0, copies)

    for earlier in sorted({*pin_common.segments_latest_first(common_dir), *named}, reverse=True):
        if earlier >= segment:
            continue
        path = _segment_record(common_dir, earlier)
        try:
            entries = _log(path, pin_common.SEGMENT_SCHEMA)
        except (OSError, record_io.RecordError) as error:
            where = path if os.path.lexists(path.parent) else path.parent
            if earlier in named:
                text = f"{_why(error, path)}, and a pin-history copy names {earlier}, {untold}"
                return unknown(_line(name, UNREADABLE, [where, *named[earlier]], text=text))
            if lost:
                text = f"{_why(error, path)}, and a pin-history copy does not read, {untold}"
                unread = [copy for copy, _error in lost]
                return unknown(*_copies_unread(name, lost), _line(name, UNREADABLE, [where, *unread], text=text))
            text = f"none: no pin-history copy names {earlier}, so its launch never pinned, and {passed}"
            lines += [_line(name, UNREADABLE, [where], text=_why(error, path)), _line(name, NONE, copies, text=text)]
            continue
        launch = next((index for index, entry in enumerate(entries) if entry.get("entry") == pin_common.LAUNCH_ENTRY), None)
        if launch is not None:
            return _Before(lines, True, earlier, entries, launch, copies)
        shown = _lost_entries(common_dir, earlier, entries)
        if shown:
            return unknown(_line(name, UNREADABLE, [path, *shown], text=f"{_LOST}, {untold}"))
    if lost:
        text = f"a pin-history copy does not read, and no segment record that reads holds a completed launch before the one of {segment}, {untold}"
        unread = [copy for copy, _error in lost]
        return unknown(*_copies_unread(name, lost), _line(name, UNREADABLE, [_segments_folder(common_dir), *unread], text=text))
    return _Before(lines, True, None, [], 0, copies)


def _recorded_path_lines(common_dir, segment: str | None) -> list[dict]:
    """The fields that differ from what the last completed launch before the segment's recorded (_launch_before). Where
    that launch is not known, the section is `unreadable` lines only, and where none completed, a `none` line says there
    is nothing to compare with."""
    name = "recorded-paths"
    if segment is None:
        return [_no_segment(name, common_dir)]
    record = _segment_record(common_dir, segment)
    entries = _log(record, pin_common.SEGMENT_SCHEMA)
    lost, now = _lost_entries(common_dir, segment, entries), _recorded(entries)
    if lost:
        return [_line(name, UNREADABLE, [record, *lost], text=f"{_LOST}, so what {segment} recorded last is not known")]
    before = _launch_before(name, common_dir, segment, "it is no launch to compare with")
    if not before.told:
        return before.lines
    if before.segment is None:
        text = f"none: no launch before the one of {segment} completed, so there is nothing to compare with"
        return [*before.lines, _line(name, NONE, [_segments_folder(common_dir), *before.copies], text=text)]
    lines, sources = list(before.lines), [_segment_record(common_dir, before.segment), record]
    then = _recorded(before.entries[: before.launch + 1])
    # A field neither record holds is no field that stayed the same.
    changed = [field for field in launch_steps.RECORDED_FIELDS if field not in then or field not in now or then[field] != now[field]]
    for field in changed:
        held = {key: values[field] for key, values in (("old", then), ("new", now)) if field in values}
        lines.append(_item(name, {"field": field, **held, "since": before.segment}, sources))
    if not changed:
        lines.append(_line(name, NONE, sources, text=f"none changed since the launch of {before.segment}"))
    return lines


def _unread_only(lines: list[dict]) -> list[dict]:
    """The `unreadable` lines of `lines`: where the launch to compare with cannot be told, no `none` line stands."""
    return [line for line in lines if line["state"] == UNREADABLE]


def _copies_unread(name: str, lost: list[tuple[Path, Exception]]) -> list[dict]:
    """The `unreadable` line of each pin-history copy of `lost`, for the section `name`."""
    return [_unreadable(name, path, error) for path, error in lost]


# ---------------------------------------------------------------------------
# Remediation commits
# ---------------------------------------------------------------------------


def _remediation_lines(common_dir, segment: str | None) -> list[dict]:
    name = "remediation-commits"
    if segment is None:
        return [_no_segment(name, common_dir)]
    path = record_path("tip-record", common_dir, segment_id=segment)
    try:
        _present(path)
        entries = ucg_records.tip_entries(common_dir, segment)
        if not entries:
            raise record_io.RecordError("it holds no entry, and a segment launch writes its first")
    except (OSError, record_io.RecordError) as error:
        return [_unreadable(name, path, error)]
    commits = [_item(name, entry, [path]) for entry in entries if entry.get("entry") == ucg_records.REMEDIATION_ENTRY]
    if said := launch_steps.written_anew(entries):
        return [_line(name, READ, [path], text=said), *commits]
    return commits or [_line(name, NONE, [path], text=f"none: no remediation commit of {segment}")]


# ---------------------------------------------------------------------------
# The boundary pass
# ---------------------------------------------------------------------------


def _boundary_pass_lines(common_dir, segment: str | None) -> list[dict]:
    """The time between the declaration that ended the segment before and the launch of `segment`. The declaration's time
    is the one in the latest `boundary` entry a step-log entry names (launch_steps.attested) in the record of the last
    completed launch's segment before it (_launch_before). Where there is no such entry, what the launch of `segment`
    consumed says why: a declaration whose `boundary` entry is gone; one the operator added by hand, which records no
    time; an entry the step log lost; a list of hashes that does not read; and `none` only where it consumed no
    declaration."""
    name = "boundary-pass"
    if segment is None:
        return [_no_segment(name, common_dir)]
    record, log = _segment_record(common_dir, segment), record_path("step-log", common_dir)
    entries = _log(record, pin_common.SEGMENT_SCHEMA)
    launch = next((entry for entry in entries if entry.get("entry") == pin_common.LAUNCH_ENTRY), None)
    lost = _lost_entries(common_dir, segment, entries) if launch is None else []
    if lost:
        return [_line(name, UNREADABLE, [record, *lost], text=f"{_LOST}, so when the launch of {segment} completed is not known")]
    if launch is None:
        return [_line(name, READ, [record], text=f"the launch of {segment} did not complete, so no boundary pass ends with it")]
    before = _launch_before(name, common_dir, segment, "no boundary pass starts from it")
    if not before.told:
        return before.lines
    ended = _segments_folder(common_dir) if before.segment is None else _segment_record(common_dir, before.segment)
    marks = [entry for entry in before.entries if entry.get("entry") == launch_steps.BOUNDARY_ENTRY]
    consumed = launch.get(launch_steps.CONSUMED_KEY)
    if consumed == [] and not marks:
        return [*before.lines, _line(name, NONE, [record], text=f"none: no declaration opened {segment}")]
    try:
        if os.path.lexists(log):
            _present(log)
        steps = {pin_common.entry_hash(entry): entry for entry in launch_steps.step_log_entries(common_dir)}
        marks = launch_steps.attested(common_dir, ended, marks) if marks else []
    except (OSError, record_io.RecordError) as error:
        return [*_unread_only(before.lines), _unreadable(name, log, error)]
    if marks:
        return [*before.lines, _pass_line(name, before.segment, marks[-1], launch, (ended, record, log))]
    unknown = f"so whether a declaration opened {segment} is not known"
    if not isinstance(consumed, list):
        text = f"its {pin_common.LAUNCH_ENTRY} entry does not say what the launch consumed, {unknown}"
        return [*_unread_only(before.lines), _line(name, UNREADABLE, [record], text=text)]
    if not all(isinstance(one, str) for one in consumed):
        text = f"its {pin_common.LAUNCH_ENTRY} entry's list of consumed hashes does not read, {unknown}"
        return [*_unread_only(before.lines), _line(name, UNREADABLE, [record], text=text)]
    held = [steps[digest] for digest in consumed if digest in steps]
    declared = [entry for entry in held if entry.get("entry") == launch_steps.BOUNDARY_DECLARATION]
    if any(entry.get(launch_steps.RECORDS_KEY) for entry in declared):
        text = f"the declaration that opened {segment} names a {launch_steps.BOUNDARY_ENTRY} entry that is not there, so its time is lost"
        return [*_unread_only(before.lines), _line(name, UNREADABLE, [ended, log], text=text)]
    if declared:
        text = f"no time was recorded: the declaration that opened {segment} was added to the step log by hand"
        return [*before.lines, _line(name, READ, [log, record], text=text)]
    if len(held) < len(consumed):
        text = f"it no longer holds an entry the launch of {segment} consumed, {unknown}"
        return [*_unread_only(before.lines), _line(name, UNREADABLE, [log, record], text=text)]
    return [*before.lines, _line(name, NONE, [record, *([log] if held else [])], text=f"none: no declaration opened {segment}")]


def _pass_line(name: str, ended: str, mark: dict, launch: dict, sources: tuple) -> dict:
    """The line of the pass from the `boundary` entry `mark` of the segment `ended` to the `launch` entry `launch`."""
    told, moments = {"ended": ended}, []
    for key, entry, source in (("declared_at", mark, sources[0]), ("launched_at", launch, sources[1])):
        try:
            moments.append(datetime.strptime(entry[key], record_io.UTC_FORMAT))
        except (KeyError, TypeError, ValueError):
            text = f"its {entry['entry']} entry holds no {key} that is a time UCG writes, so the pass has no duration"
            return _line(name, UNREADABLE, [source], text=text)
        told[key] = entry[key]
    seconds = int((moments[1] - moments[0]).total_seconds())
    if seconds < 0:
        return _item(name, told, sources, notes=["the launch's time is earlier than the declaration's, so the pass has no duration"])
    return _item(name, {**told, "seconds": seconds}, sources)


# ---------------------------------------------------------------------------
# The summary
# ---------------------------------------------------------------------------

# Each section: its name, its heading, the record a line names where the section fails as a whole, and its lines.
_SECTIONS = (
    ("pin", "Pin", "pin-copy-1", _pin_lines),
    ("segment", "Segment", "segment-record", _segment_lines),
    ("pin-history", "Pin history of the segment", "pin-history-copy", _pin_history_lines),
    ("step-log", "Step log since the last pin", "step-log", _step_log_lines),
    ("breaks-and-re-arms", "Pin breaks and re-arms of the segment", "segment-record", _break_and_rearm_lines),
    (
        "recorded-paths",
        "Interpreter, git and gh since the last completed launch before the segment's",
        "segment-record",
        _recorded_path_lines,
    ),
    ("remediation-commits", "Remediation commits of the segment", "tip-record", _remediation_lines),
    ("boundary-pass", "Boundary pass before the segment", "segment-record", _boundary_pass_lines),
)


def _pinned_version(common_dir):
    """The UCG version pin copy 1 names; None where that copy does not read."""
    try:
        return (pin_common.read_pin(common_dir) or {}).get("ucg_version")
    except record_io.NewerSchemaError:
        return None


def _failed(name: str, kind: str, common_dir, segment: str | None, error: Exception) -> dict:
    """The one line of a section that met `error`, which nothing in it foresaw."""
    if segment is None and "{segment_id}" in ucg_records.RECORD_KINDS[kind][1]:
        source = _segments_folder(common_dir)
    else:
        source = record_path(kind, common_dir, segment_id=segment, name=pin_common.SEGMENT_RECORD)
    return _line(name, UNREADABLE, [source], text=_why(error, source))


def _not_regular(path: Path) -> bool:
    """Whether something that is no regular file stands at `path`, such as a pipe, which would hold a reader that opens
    it for ever."""
    try:
        return not stat.S_ISREG(os.stat(path).st_mode)
    except OSError:
        return False


def _has_pin(common_dir) -> bool:
    """Whether a witness of a pin stands for the repository (pin_common.has_pin), which opens the run-history chain and
    each segment record: one that is no regular file counts as a witness unread, as one that cannot be opened does."""
    looked_at = [record_path("run-history", common_dir)]
    try:
        names = os.listdir(_segments_folder(common_dir))
    except OSError:
        names = []
    for name in names:
        try:
            looked_at.append(_segment_record(common_dir, name))
        except ValueError:
            continue
    return any(map(_not_regular, looked_at)) or pin_common.has_pin(common_dir)


def _naming(line: dict, segment: str, later: str) -> dict:
    """`line`, of a section that speaks of `segment` where the record of the segment `later` after it does not read: with
    words that name `segment` where the line says something of it, `read` or `none`, and no value or word of it does."""
    if line["state"] == UNREADABLE or segment in (line["text"] if "text" in line else line["fields"].values()):
        return line
    words = f"this speaks of {segment}, the segment before {later}, whose record does not read"
    return {**line, "text": f"{line['text']}; {words}"} if "text" in line else {**line, "notes": [*line["notes"], words]}


def of_repository(common_dir) -> dict:
    """The summary of the repository whose git common dir is `common_dir`. The repository line `none` is told where no
    witness of a pin stands in the two folders it names (_has_pin): each path pin_common.has_pin looks at is absent, or
    holds no pin digest."""
    copies, pin = ucg_records.common_dir_home(common_dir), record_path("pin-copy-1", common_dir)
    if _not_regular(pin):
        # The state root is the one pin copy 1 names: reading that copy to place it could wait on a pipe for ever.
        names = [name for name, _heading, _kind, _lines_of in _SECTIONS]
        lines = [_line(names[0], UNREADABLE, [pin], text="it is no regular file"), *(_line(name, UNREADABLE, [pin], text=_NOT_PLACED) for name in names)]
        return {"pinned": True, "lines": lines}
    try:
        if not _has_pin(common_dir):
            looked_in = [copies, ucg_records.state_root(common_dir)]
            return {"pinned": False, "lines": [_line(REPOSITORY, NONE, looked_in, text="no segment launch has pinned this repository")]}
        version, segment = _pinned_version(common_dir), pin_common.current_segment(common_dir)
    except Exception as error:  # noqa: BLE001 (a state root that cannot be placed, say: the one line names it)
        return {"pinned": False, "lines": [_line(REPOSITORY, UNREADABLE, [copies], text=_why(error))]}
    lines, later = [], None
    for name, _heading, kind, lines_of in _SECTIONS:
        if not metrics_sources.shipped(name, version):
            release = metrics_sources.FIRST_SHIPPED[name]
            text = f"its source first ships in UCG {release}, and the pin names UCG {_shown(version)}"
            lines.append(_line(name, NOT_SHIPPED, [record_path("pin-copy-1", common_dir)], text=text))
            continue
        try:
            told = lines_of(common_dir, segment)
            if segment is not None and name not in ("pin", "segment"):
                later = [found for found, _line_of_it in _later_unread(common_dir, segment)] if later is None else later
                told = [_naming(line, segment, later[-1]) for line in told] if later else told
            # A record must be able to hold the summary, and its text must be one that prints.
            record_io.encode_line({record_io.SCHEMA_KEY: 1, "lines": told})
            rendered_lines(told)
        except Exception as error:  # noqa: BLE001 (the line names it, and the other sections stand)
            told = [_failed(name, kind, common_dir, segment, error)]
        lines += told
    return {"pinned": True, "lines": lines}


def of_folder(folder=None) -> dict:
    """The summary of the repository `folder` lies in, the working folder where it is None. A folder that is not there,
    or that cannot be looked at, reads `unreadable`: whether it lies in a repository is then not known."""
    where = "." if folder is None else folder
    try:
        where = os.path.realpath(where)
        os.stat(where)
        common_dir = ucg_records.find_common_dir(where)
    except ucg_records.GitLayoutError as error:
        return {"pinned": False, "lines": [_line(REPOSITORY, NONE, [where], text=f"this folder lies in no git repository UCG reads: {error}")]}
    except OSError as error:
        text = f"{_why(error)}, so whether this folder lies in a git repository UCG reads is not known"
        return {"pinned": False, "lines": [_line(REPOSITORY, UNREADABLE, [where], text=text)]}
    return of_repository(common_dir)


# ---------------------------------------------------------------------------
# Its text
# ---------------------------------------------------------------------------

# The keys a line of each section shows first, in this order, whether the record holds them or not. Every other key it
# holds follows, by name.
_ALWAYS = {
    "pin": ("ucg_version", "pin_digest", "segment", "written_at"),
    "segment": ("segment", "reason", "launched_at"),
    "pin-history": ("class", "reason", "written_at"),
    "step-log": ("entry", "written_at", "session_id", launch_steps.RECORDS_KEY, "answer"),
    "breaks-and-re-arms": ("entry", "reason", "written_at", "old_pin_digest", "new_pin_digest", *_OLD_AND_NEW_PATHS),
    "recorded-paths": ("field", "old", "new", "since"),
    "remediation-commits": ("branch", "old_tip", "new_tip", "written_at", "paths"),
    "boundary-pass": ("ended", "declared_at", "launched_at", "seconds"),
}
# The values shown as JSON whatever they hold: the texts a person typed.
_TYPED = frozenset({"answer", "ruling", "boundary"})
# The values that are a path, or a version beside one, where null is how a launch records an absent tool.
_PATHS = frozenset({"old", "new", *_OLD_AND_NEW_PATHS})
# A word that reads as itself beside `: `, `; `, `, ` and the brackets of a source. A path starts with none of these.
_WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:+/@-]*", re.ASCII)
_NOT_WORDS = frozenset({"none", "absent", UNREADABLE, NOT_SHIPPED})


def _escaped(text: str) -> str:
    """`text` with every character that does not print written as a JSON string writes it escaped."""
    return "".join(character if character.isprintable() else json.dumps(character)[1:-1] for character in text)


def _json(value) -> str:
    return _escaped(json.dumps(value, ensure_ascii=False, sort_keys=True))


def _shown(value) -> str:
    """`value` as it is where it is one word that reads as no JSON value and none of the words a line uses for a value
    that is not there; else as JSON."""
    if not isinstance(value, str) or not _WORD.fullmatch(value) or value in _NOT_WORDS:
        return _json(value)
    try:
        json.loads(value)
    except ValueError:
        return value
    return _json(value)


def _keys(line: dict) -> list[str]:
    """The keys the line `line` shows, in order."""
    first = _ALWAYS[line["line"]]
    return [*first, *sorted(key for key in line["fields"] if key not in first)]


def _missing(key: str, line: dict) -> str | None:
    """The words the line `line` shows for its field `key` where the record holds no value under it; None where it does."""
    if key in line["unreadable"]:
        return UNREADABLE
    if key not in line["fields"]:
        return "none recorded"
    return "absent" if line["fields"][key] is None and key in _PATHS else None


def _values(line: dict) -> dict:
    """What the line `line` shows, by key: each value as the record holds it, or the words for one that is not there, and
    under `notes` what the values alone do not say."""
    words = {key: _missing(key, line) for key in _keys(line)}
    held = {key: line["fields"][key] if word is None else word for key, word in words.items()}
    return {**held, **({"notes": line["notes"]} if line["notes"] else {})}


def _field(key: str, line: dict) -> str:
    """The field `key` of the line `line`."""
    word = _missing(key, line)
    shown = (_json if key in _TYPED else _shown)(line["fields"][key]) if word is None else word
    return f"{_shown(key)}: {shown}"


def _source(path: str) -> str:
    return path if path.isprintable() and not re.search(r'[\s",\[\]\\]', path) else _json(path)


def rendered_lines(lines: list[dict]) -> list[str]:
    """The text of each of `lines`, in order: what it says, then its sources in brackets."""
    told = []
    for line in lines:
        if "fields" in line:
            text = "; ".join([*(_field(key, line) for key in _keys(line)), *map(_escaped, line["notes"])])
        else:
            text = _escaped(line["text"])
        if line["state"] in (UNREADABLE, NOT_SHIPPED):
            text = f"{line['state']}: {text}"
        told.append(f"- {text} [{', '.join(map(_source, line['sources']))}]")
    return told


def rendered(summary: dict) -> list[str]:
    """The text of `summary`, a line each, with a heading for it and one for each section."""
    headings = {name: heading for name, heading, _kind, _lines_of in _SECTIONS}
    told, above = ["## Boundary summary", ""], None
    for line in summary["lines"]:
        if line["line"] != above:
            above = line["line"]
            heading = [f"### {headings[above]}", ""] if above in headings else []
            told += [*([""] if told[-1] else []), *heading]
        told += rendered_lines([line])
    return [*told, ""]
