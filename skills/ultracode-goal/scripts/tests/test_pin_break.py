#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the pin break: the step of `resolve_write.py` that records the operator's ruling, and the launch that
consumes it.

A segment takes one pin break. The operator's ruling, its class and the story
boundary go into the step log, and the next segment launch writes the new pin
under the same segment, with one pin-history entry that holds the three.

- `test_step_writes_only_step_log_entry`: the step writes its step-log entry and
  no other file, its fields read from the lines of the answer, the ruling kept
  as given at both ends.
- `test_break_keeps_segment`, `test_ruling_entry_fields` and
  `test_carrier_entry_appended`: what the launch that consumes the entry writes;
  `test_break_consumed_once`: that launch holds the entry's sha256, so the next
  preflight launches nothing and leaves the pin as it is.
- `test_the_remote_a_break_records`: the three fields of the remote its entry
  holds, as the launch's entry does.
- `test_tip_and_count_continue`: the tip record and the count of gated stories
  go on across a pin break, shown with a story started after it.
- `test_class_values` and `test_answer_form`: the two classes the step takes, and
  each answer it refuses, with exit 2 and nothing written;
  `test_the_answer_is_read_before_the_breaks_are_counted`: before it counts.
- `test_a_kind_the_script_does_not_hold_is_told_the_ones_it_does`: the kind of
  this step among them.
- `test_second_break_refused`, `test_second_break_twin` and
  `test_second_break_names_exits`: the second pin break of a segment.
- `test_unconsumed_break_refused`, `test_unconsumed_break_twin` and
  `test_unconsumed_break_names_exits`: a pin break asked for while a ruling
  waits in the step log for the launch that consumes it;
  `test_a_break_beside_an_entry_that_opens_a_segment`: what that refusal says
  where a declaration or a broken-state ruling waits beside the ruling;
  `test_the_answer_is_read_before_a_waiting_ruling_is_looked_for` and
  `test_the_breaks_are_counted_before_a_waiting_ruling_is_looked_for`: the order
  of the refusals; `test_an_entry_that_is_no_waiting_ruling_lets_it_through`: a
  declaration or a broken-state ruling that waits, and a ruling a launch
  consumed; `test_waiting_rulings_that_cannot_be_told`,
  `test_a_waiting_ruling_is_looked_for_past_no_pipe` and
  `test_a_refused_break_names_the_piece_the_step_log_ended_in`: a step log or a
  segment record that does not read or is a pipe, and a step log that ended in a
  piece.
- `test_rearm_not_counted`, `test_opt_in_not_counted` and
  `test_break_of_another_segment_not_counted`: the entries that are no pin break
  of this segment.
- `test_breaks_that_cannot_be_counted`,
  `test_each_copy_that_does_not_read_is_named_with_its_own_cause` and
  `test_a_newer_releases_history_keeps_the_readers_words`: a pin-history copy
  that is absent or does not read.
- `test_mid_story_repin_refused`: the guard refuses the step in mid-story, and
  lets the same call through once the run has ended, or from a new session.
- `test_writes_no_opt_in`: the launch that consumes a pin break writes no entry
  of class `opt-in`.
- `test_a_ruling_added_by_hand`, `test_which_ruling_the_entry_holds` and
  `test_ruling_on_an_unfinished_segment`: a ruling that holds none of the three,
  several that wait together, and a segment whose launch never completed.
- `test_the_kept_line_has_a_written_entrys_shape` and
  `test_the_skill_gives_the_form_the_step_takes`: the sample line and the words
  of `/ucg-resolve` against what the step does.

Two tests of what stays as it was, `test_tip_and_count_continue` and
`test_writes_no_opt_in`, add the ruling by hand. Every other ruling, but where a
case says that the operator added it by hand, is written through the step, by a
call that goes through the guard a segment launch armed, below a process named
`claude` the test starts (`launched_run.py`). A case whose id starts with
`seeded` runs on a copy of the kernel with a fault put in, and the same check
reports that fault. Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

import pytest

import summary_records
from launched_run import (
    _FIRST,
    _LATER,
    _Pinned,
    _SCRIPTS,
    _SECOND,
    _THIRD,
    _changed_files,
    _copy_of_scripts,
    _git_helper,
    _records,
    _stand_in,
    _time_in,
)
from test_epic_close import _Closable
from test_rearm import _TYPED, _break, _rearm, _ucg_commands, _with_found, _without_run_values
from test_resolve_refusals import _NEW_SESSION, _answer, _refusal_problems
from test_resolve_write import _SEEDED, _TABLE, _TAKEN, _answer_file, _by_hand, _declaration, _entries, _launches, _log, _write, launch_base
from test_segment_launch import _MAIN_GUARD, _seeded_copy

_WRITER = "resolve_write.py"
_KIND = "pin-break-ruling"
_DEFECT, _STOPS = "integrity-defect", "stops-every-story"
_HELD = ("ruling", "ruling_class", "boundary")
_RULING = "Sample words of the ruling.\n"
_ASKED = f"class: {_DEFECT}\nboundary: {_FIRST}\n{_RULING}"
_ASKED_AGAIN = f"class: {_STOPS}\nboundary: {_SECOND}\nOther sample words.\n"
_OPENING = "UltraCode-Goal: resolve_write.py recorded no decision: "
# The table of the classes the step takes, whole, with what it says of each.
_CLASSES = {
    _DEFECT: (
        "a defect that lets an unchecked tree reach the Epic branch, lets a judge input be forged or skipped, moves the "
        "Epic branch or a protected branch outside a guarded commit or a landing, or lets a P0 criterion defer"
    ),
    _STOPS: "a defect that stops every story of the segment",
}
# What the step says of every answer it does not take.
_TAKES = (
    f"{_OPENING}the pin break takes an answer whose first line is `class: <class>`, whose second line is `boundary: "
    "<boundary>`, and whose lines after those two are the operator's written ruling, with none of the three blank. The "
    f"class is `{_DEFECT}`, {_CLASSES[_DEFECT]}, or `{_STOPS}`, {_CLASSES[_STOPS]}. The boundary is the key of "
    "the story the break stands after, or the operator's own words where no story of the segment has closed."
)
_WAYS_OUT = (
    "The ways out: restore the pinned inputs, or declare the boundary in `/ucg-resolve`, which ends the segment. Do not "
    "make the same call again: neither way out leads back to it."
)


def _histories(pinned: _Pinned) -> list[Path]:
    """The two pin-history copies, the common dir's first."""
    return [pinned.copies / "pin-history.jsonl", pinned.state_root / "pin" / "history.jsonl"]


def _pins(pinned: _Pinned) -> list[dict]:
    """What the two pin copies hold."""
    return [json.loads(path.read_bytes()) for path in (pinned.copies / "pin.json", pinned.state_root / "pin" / "pin.json")]


def _segment_file(pinned: _Pinned) -> Path:
    return pinned.state_root / "segments" / pinned.segment / "segment.jsonl"


def _digest(entry: dict) -> str:
    """The sha256 of the line UCG writes of `entry`."""
    line = json.dumps(entry, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    return hashlib.sha256(line.encode("utf-8")).hexdigest()


def _change_a_pinned_input(pinned: _Pinned, turns: int) -> None:
    """The project's UCG configuration layer, which the pin hashes, now with `turns` as a value of its own."""
    layer = pinned.repo / "_bmad" / "custom" / "ultracode-goal.toml"
    layer.parent.mkdir(parents=True, exist_ok=True)
    layer.write_text(f"[workflow]\nmax_turns_per_story = {turns}\n", encoding="utf-8")


def _recorded(pinned: _Pinned, answer: str | bytes = _ASKED) -> dict:
    """The step-log entry of a pin break asked for through the step, which must record it."""
    pinned.launched(_write(pinned, answer, kind=_KIND))
    entry = _entries(_log(pinned))[-1]
    assert entry["entry"] == _KIND
    return entry


def _broken(pinned: _Pinned, answer: str = _ASKED, turns: int = 61) -> tuple[dict, dict]:
    """One whole pin break of the current segment: a pinned input changed, the ruling recorded through the step, and the
    launch that consumes it. The step-log entry, and what the launch printed."""
    _change_a_pinned_input(pinned, turns)
    entry = _recorded(pinned, answer)
    launch = _launches(pinned)
    assert (launch["reason"], launch["segment"], launch["consumed"]) == ("pin-break", pinned.segment, [_digest(entry)])
    return entry, launch


def _in_a_new_segment(pinned: _Pinned, entry: dict) -> None:
    """A later segment, opened by the launch that consumes `entry`, added to the step log by hand."""
    _by_hand(pinned, json.dumps(entry) + "\n")
    segment = _launches(pinned)["segment"]
    assert segment != pinned.segment
    pinned.segment = segment


def _add_to_histories(pinned: _Pinned, *entries: dict) -> None:
    """`entries` at the end of both pin-history copies, as UCG writes a line."""
    for path in _histories(pinned):
        with open(path, "a", encoding="utf-8") as history:
            history.writelines(json.dumps(entry, sort_keys=True, separators=(",", ":")) + "\n" for entry in entries)


def _history_entry(pinned: _Pinned, **fields) -> dict:
    """An entry of the pin history as a pin break of the current segment leaves one, with `fields` over its own, and
    without each that is None."""
    entry = {"schema": 1, "class": "ruling", "reason": "pin-break", "segment": pinned.segment, "written_at": "2026-01-01T00:00:09Z"}
    return {key: value for key, value in {**entry, **fields}.items() if value is not None}


def _cut_last_line(path: Path) -> None:
    path.write_bytes(b"".join(path.read_bytes().splitlines(keepends=True)[:-1]))


def _refused(pinned: _Pinned, answer: str | bytes, code: int = 1) -> str:
    """The one line on stderr of the step asked with `answer`, which must exit `code`, print nothing on stdout and leave
    every file of the repository and of the state root as it was."""
    call = _write(pinned, answer, kind=_KIND)
    files = pinned.files()
    done = pinned.session(call).done
    assert (done.returncode, done.stdout) == (code, ""), (done.stdout, done.stderr)
    assert _changed_files(files, pinned.files(), pinned) == []
    [line] = done.stderr.splitlines()
    return line


# ---------------------------------------------------------------------------
# What the step writes
# ---------------------------------------------------------------------------

# Each answer, and the class, the boundary and the ruling the entry holds of it.
_ANSWERS = {
    "an-integrity-defect": (_ASKED, (_DEFECT, _FIRST, _RULING)),
    "a-boundary-in-the-operators-words": (
        f"class: {_STOPS}\nboundary: before the segment's first story: none has closed\nSample words,\n\n  on three lines",
        (_STOPS, "before the segment's first story: none has closed", "Sample words,\n\n  on three lines"),
    ),
    "a-boundary-no-record-holds": (f"class: {_DEFECT}\nboundary: 62-9-sample-story\nSample.\n", (_DEFECT, "62-9-sample-story", "Sample.\n")),
    "white-space-around-each-value": (
        f"class: \t {_DEFECT} \u00a0\nboundary:\u3000 {_FIRST}\t \nSample.\n",
        (_DEFECT, _FIRST, "Sample.\n"),
    ),
    "no-space-after-a-colon": (f"class:{_STOPS}\nboundary:{_FIRST}\nSample.\n", (_STOPS, _FIRST, "Sample.\n")),
    "carriage-returns-before-the-line-feeds": (
        f"class: {_DEFECT}\r\nboundary: {_FIRST}\r\nSample,\r\nwords.\r\n",
        (_DEFECT, _FIRST, "Sample,\r\nwords.\r\n"),
    ),
    "a-ruling-that-looks-like-the-lines-above-it": (
        f"class: {_DEFECT}\nboundary: {_FIRST}\nclass: {_STOPS}\nboundary: {_SECOND}\n",
        (_DEFECT, _FIRST, f"class: {_STOPS}\nboundary: {_SECOND}\n"),
    ),
    "a-boundary-with-a-break-that-is-no-line-feed": (
        f"class: {_DEFECT}\nboundary: sample\u2028words\x0bhere\nSample.\n",
        (_DEFECT, "sample\u2028words\x0bhere", "Sample.\n"),
    ),
    # One kind at both ends of the ruling: a step that trims either end gives another text.
    **{
        f"{kind}-at-both-ends-of-the-ruling": (
            f"class: {_DEFECT}\nboundary: {_FIRST}\n{taken}Sample{taken}",
            (_DEFECT, _FIRST, f"{taken}Sample{taken}"),
        )
        for kind, taken in _TAKEN.items()
    },
}


@pytest.mark.parametrize("case", list(_ANSWERS))
def test_step_writes_only_step_log_entry(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    answer, (ruling_class, boundary, ruling) = _ANSWERS[case]
    call = _write(pinned, answer, kind=_KIND)
    before, files = datetime.now(timezone.utc), pinned.files()
    done = pinned.launched(call).done
    [entry] = _entries(_log(pinned))
    assert json.loads(done.stdout) == {"entry": entry, "step_log": str(_log(pinned))} and done.stderr == ""
    assert entry == {
        "schema": 1,
        "entry": _KIND,
        "written_at": _time_in(entry, before),
        "session_id": _stand_in().SESSION_ID,
        "records": [],
        "answer": answer,
        "segment": pinned.segment,
        "ruling_class": ruling_class,
        "boundary": boundary,
        "ruling": ruling,
    }
    made = [str(_log(pinned)), f"{_log(pinned)}.lock", str(_log(pinned).parent)]
    assert _changed_files(files, pinned.files(), pinned) == sorted(made)


# ---------------------------------------------------------------------------
# What the launch that consumes it writes
# ---------------------------------------------------------------------------


def test_break_keeps_segment(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    [old, _], segments = _pins(pinned), sorted(os.listdir(pinned.state_root / "segments"))
    entry, launch = _broken(pinned)
    new, other = _pins(pinned)
    assert new == other and new["segment"] == old["segment"] == pinned.segment == entry["segment"]
    assert new["pin_digest"] == launch["pin_digest"] != old["pin_digest"]
    changed = {name for name in {**old["manifest"], **new["manifest"]} if old["manifest"].get(name) != new["manifest"].get(name)}
    assert changed == {"_bmad/custom/ultracode-goal.toml"}
    assert sorted(os.listdir(pinned.state_root / "segments")) == segments == [pinned.segment]
    # The launch lists the ruling, the operator's whole answer with it.
    assert launch["step_log_listing"]["entries"] == [entry] and entry["answer"] == _ASKED
    # The ruling is consumed: no launch is due after it.
    done = pinned.fixture.run(script=pinned.script.with_name("preflight_check.py"), kernel_form=True)
    assert done.returncode == 0 and "launch" not in json.loads(done.stdout)


@pytest.mark.parametrize("case", list(_ANSWERS))
def test_ruling_entry_fields(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    answer, (ruling_class, boundary, ruling) = _ANSWERS[case]
    [old, _], earlier = _pins(pinned), [path.read_bytes() for path in _histories(pinned)]
    before = datetime.now(timezone.utc)
    _broken(pinned, answer)
    [new, _] = _pins(pinned)
    for path, held in zip(_histories(pinned), earlier):
        assert path.read_bytes().startswith(held)
        [entry] = _entries(path)[len(held.splitlines()) :]
        assert entry == {
            "schema": 1,
            "class": "ruling",
            "reason": "pin-break",
            "segment": pinned.segment,
            "ucg_version": new["ucg_version"],
            "old_pin_digest": old["pin_digest"],
            "new_pin_digest": new["pin_digest"],
            "written_at": _time_in(entry, before),
            "ruling": ruling,
            "ruling_class": ruling_class,
            "boundary": boundary,
        }


def test_carrier_entry_appended(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    _change_a_pinned_input(pinned, 61)
    ruling, held = _recorded(pinned), _segment_file(pinned).read_bytes()
    trace = tmp_path / "sample-trace.json"
    done = pinned.fixture.run(script=pinned.script.with_name("preflight_check.py"), kernel_form=True, trace=trace)
    assert done.returncode == 0, done.stderr
    assert _segment_file(pinned).read_bytes().startswith(held)
    opened, written, closed = _entries(_segment_file(pinned))[len(held.splitlines()) :]
    [line] = {path.read_bytes().splitlines(keepends=True)[-1] for path in _histories(pinned)}
    assert json.loads(line)["ruling"] == _RULING
    carried = [hashlib.sha256(line).hexdigest()]
    assert [entry["entry"] for entry in (opened, written, closed)] == ["pin-break", "pin-write", "pin-break-consumed"]
    assert all(entry["segment"] == pinned.segment and entry["pin_history_hashes"] == carried for entry in (opened, written, closed))
    assert opened["pin_digest"] == written["pin_digest"] == _pins(pinned)[0]["pin_digest"]
    assert closed["consumed_step_log_entries"] == [_digest(ruling)]
    assert (opened["armed_checkout"], opened["armed_place"]) == (os.path.realpath(pinned.repo), ".")
    # The current segment's record carried the hash before either copy held the line.
    appended = [call for call in json.loads(trace.read_text(encoding="utf-8")) if call["path"] in map(str, _histories(pinned))]
    assert len(appended) == 2 and all(carried[0] in call["carried"] for call in appended)


_KEPT, _MOVED, _LOGIN = "https://code.invalid/sample.git", "https://other.invalid/sample.git", "sample-user:sample-token@"
# Each remote a pin break finds: what git is told after the launch, where one stood named `origin` at _KEPT, given with a
# user and a token; and the name, the address and the `--get-url` value the entry of the break holds.
_REMOTES = {
    "as-the-launch-found-it": ([], ("origin", _KEPT, _KEPT)),
    "at-another-address": ([("remote", "set-url", "origin", f"https://{_LOGIN}other.invalid/sample.git")], ("origin", _MOVED, _MOVED)),
    "with-a-rewrite-rule": (
        [("config", f"url.https://{_LOGIN}other.invalid/.insteadOf", f"https://{_LOGIN}code.invalid/")],
        ("origin", _KEPT, _MOVED),
    ),
    "with-another-name": ([("remote", "rename", "origin", "sample-renamed")], ("sample-renamed", _KEPT, _KEPT)),
    "with-none": ([("remote", "remove", "origin")], (None, None, None)),
}


@pytest.mark.parametrize("case", list(_REMOTES))
def test_the_remote_a_break_records(case, launch_repository, tmp_path):
    """Its entry holds the three fields of the remote as the launch's does, as git gives them by then, and with no user and
    no token; the launch's own stay as they were."""
    git = _git_helper().git
    git(launch_repository.repo, "remote", "add", "origin", f"https://{_LOGIN}code.invalid/sample.git")
    pinned = _Pinned(launch_repository, tmp_path)
    told, held = _REMOTES[case]
    for words in told:
        git(pinned.repo, *words)
    _broken(pinned)
    fields = ("remote_name", "remote_address", "remote_get_url")
    entries = {entry["entry"]: entry for entry in _entries(_segment_file(pinned))}
    assert set(fields) <= set(entries["pin-break"])
    assert tuple(entries["pin-break"][field] for field in fields) == held
    assert tuple(entries["launch"][field] for field in fields) == ("origin", _KEPT, _KEPT)
    assert not any("sample-user" in text or "sample-token" in text for text in map(json.dumps, entries.values()))


# A copy of preflight whose pin break leaves the sha256 of each step-log entry it consumes out of its closing entry.
_LEAVES_THE_HASH_OUT = """

_sample_write_segment_record = launch_steps.write_segment_record


def _sample_without_the_hash(common_dir, segment_id, entries):
    kept = [{**entry, launch_steps.CONSUMED_KEY: []} if entry.get("entry") == PIN_BREAK_CONSUMED else entry for entry in entries]
    return _sample_write_segment_record(common_dir, segment_id, kept)


launch_steps.write_segment_record = _sample_without_the_hash
"""


def _consumed_once_problems(pinned: _Pinned) -> list[str]:
    """What is other than a pin break consumed once: the ruling recorded through the step, the launch that consumes it,
    then a pinned input changed again, which a launch would pin, and the next preflight of the segment."""
    _change_a_pinned_input(pinned, 61)
    ruling, held = _recorded(pinned), _segment_file(pinned).read_bytes()
    preflight = pinned.script.with_name("preflight_check.py")
    done = pinned.fixture.run(script=preflight, kernel_form=True)
    assert done.returncode == 0, done.stderr
    launch = json.loads(done.stdout)["launch"]
    assert (launch["reason"], launch["segment"], launch["consumed"]) == ("pin-break", pinned.segment, [_digest(ruling)])
    problems = []
    added = _entries(_segment_file(pinned))[len(held.splitlines()) :]
    if not any(_digest(ruling) in entry.get("consumed_step_log_entries", []) for entry in added):
        problems.append("no entry the launch appended to the segment record holds the ruling's sha256")
    _change_a_pinned_input(pinned, 62)
    copies = (pinned.copies / "pin.json", pinned.state_root / "pin" / "pin.json")
    pins, record = [path.read_bytes() for path in copies], _segment_file(pinned).read_bytes()
    logs = {"a pin-history copy": _histories(pinned), "a step-log listing": sorted(_segment_file(pinned).parent.glob("step-log-listing*"))}
    assert all(logs.values())
    held = {path: path.read_bytes() for paths in logs.values() for path in paths}
    done = pinned.fixture.run(script=preflight, kernel_form=True)
    if done.returncode != 0 or "launch" in json.loads(done.stdout) or _segment_file(pinned).read_bytes() != record:
        problems.append("the next preflight ran a launch step")
    if [path.read_bytes() for path in copies] != pins:
        problems.append("a pin copy changed")
    problems += [f"{name} changed" for name, paths in logs.items() if any(path.read_bytes() != held[path] for path in paths)]
    return problems


# A copy of preflight that writes `does` at each preflight that runs no segment launch.
_WRITES_WITH_NO_LAUNCH = """

_sample_shipped_launch = _segment_launch


def _segment_launch(project_root, report, options):
    launch = _sample_shipped_launch(project_root, report, options)
    if launch is None:
        common_dir = ucg_records.find_common_dir(project_root)
        segment = pin_common.current_segment(common_dir)
        {does}
    return launch
"""
_A_RULING = '{"schema": 1, "class": "ruling", "reason": "pin-break", "segment": segment}'
_NOT_ONCE = {
    "seeded-a-launch-that-leaves-the-entrys-sha256-out": (
        _LEAVES_THE_HASH_OUT,
        (),
        [
            "no entry the launch appended to the segment record holds the ruling's sha256",
            "the next preflight ran a launch step",
            "a pin copy changed",
            "a pin-history copy changed",
            "a step-log listing changed",
        ],
    ),
    "seeded-a-preflight-with-no-launch-that-lists-the-step-log": (
        _WRITES_WITH_NO_LAUNCH.format(does="launch_steps.list_step_log(common_dir, segment, since=segment)"),
        ("_segment_launch",),
        ["a step-log listing changed"],
    ),
    "seeded-a-preflight-with-no-launch-that-writes-a-pin-history-line": (
        _WRITES_WITH_NO_LAUNCH.format(does=f"pin_common.append_history(common_dir, {_A_RULING})"),
        ("_segment_launch",),
        ["a pin-history copy changed"],
    ),
}


@pytest.mark.parametrize("case", ["the-shipped-launch", *_NOT_ONCE])
def test_break_consumed_once(case, launch_repository, tmp_path):
    scripts, expected = _SCRIPTS, []
    if case in _NOT_ONCE:
        added, wraps, expected = _NOT_ONCE[case]
        scripts = _seeded_copy(tmp_path, "preflight_check.py", added, wraps=wraps, before=_MAIN_GUARD).parent
    assert _consumed_once_problems(_Pinned(launch_repository, tmp_path, scripts)) == expected


# ---------------------------------------------------------------------------
# What goes on across a pin break
# ---------------------------------------------------------------------------

_RULING_BY_HAND = {"schema": 1, "entry": _KIND, "written_at": "2026-01-02T03:04:05Z"}
_BROKEN_STATE_RULING = {"schema": 1, "entry": "broken-state-ruling", "entries": ["sample-entry"], "written_at": "2026-01-02T03:04:01Z"}


def _pin_break_that(does: str) -> str:
    """Code for a copy of preflight, before its main guard: its pin break, and then `does`, lines that may name the
    common dir and the segment."""
    body = "".join(f"    {line}\n" for line in does.splitlines())
    return (
        "\n\n_sample_shipped_break = _pin_break\n\n\n"
        "def _pin_break(project_root, common_dir, segment, pending, options):\n"
        "    printed = _sample_shipped_break(project_root, common_dir, segment, pending, options)\n"
        f"{body}    return printed\n"
    )


_TIP = 'tip = ucg_records.record_path("tip-record", common_dir, segment_id=segment)\n'
# Each fault put into a pin break, and what the check then reports first.
_NO_LONGER_CONTINUES = {
    "seeded-the-tip-record-moved-aside": (f'{_TIP}tip.rename(tip.with_name("sample-aside.jsonl"))', "the tip record is not as it was"),
    "seeded-the-tip-record-started-afresh": (
        f"{_TIP}tip.write_bytes(tip.read_bytes().splitlines(keepends=True)[0])",
        "the tip record is not as it was",
    ),
    "seeded-a-segment-of-its-own-opened": (
        'import shutil\n\nroot = ucg_records.state_root(common_dir) / "segments"\n'
        f'shutil.copytree(root / segment, root / "{_LATER}")',
        "another segment is the current one",
    ),
    "seeded-a-run-value-blanked": (
        'blank = {"entry": "workflow-values", "workflow_values": {"trace_output_dir": ""}}\n'
        "launch_steps.write_segment_record(common_dir, segment, [blank])",
        "the next gated story is not counted beside the earlier ones",
    ),
}


def _continuation_problems(pinned: _Closable) -> list[str]:
    """What does not go on across a pin break of `pinned`: two stories gated, the ruling added by hand, the launch that
    consumes it, then one more story gated."""
    _records()
    from lib import pin_common, ucg_records

    common_dir, tip = Path(os.path.realpath(pinned.repo / ".git")), pinned.state_root / "tip" / f"{pinned.segment}.jsonl"
    pinned.gate(_SECOND, "FAIL")
    pinned.launched(pinned.call(), pinned.start_of(_FIRST), pinned.start_of(_SECOND), pinned.end())
    held, gated = tip.read_bytes(), ucg_records.gated_stories(common_dir, pinned.segment)
    assert len(held.splitlines()) >= 4 and gated == {_FIRST: "advance", _SECOND: "reloop"}
    _change_a_pinned_input(pinned, 61)
    _by_hand(pinned, json.dumps(_RULING_BY_HAND) + "\n")
    old, launch = _pins(pinned)[0], _launches(pinned)
    # The launch ran, and it was a pin break.
    assert (launch["reason"], launch["segment"], len(launch["consumed"])) == ("pin-break", pinned.segment, 1)
    assert _pins(pinned)[0]["pin_digest"] == launch["pin_digest"] != old["pin_digest"]
    problems = []
    if not tip.is_file() or tip.read_bytes() != held:
        problems.append("the tip record is not as it was")
    current = pin_common.current_segment(common_dir)
    if current != pinned.segment:
        problems.append("another segment is the current one")
    if ucg_records.gated_stories(common_dir, current) != gated:
        problems.append("the count of gated stories is not as it was")
    if problems:
        return problems
    pinned.launched(pinned.call(), pinned.start_of(_THIRD), pinned.end())
    if not tip.read_bytes().startswith(held) or len(tip.read_bytes()) <= len(held):
        problems.append("the next story's entries do not stand after the earlier ones")
    if ucg_records.gated_stories(common_dir, pinned.segment) != {**gated, _THIRD: "advance"}:
        problems.append("the next gated story is not counted beside the earlier ones")
    return problems


@pytest.mark.parametrize("case", ["the-shipped-launch", *_NO_LONGER_CONTINUES])
def test_tip_and_count_continue(case, launch_repository, tmp_path, monkeypatch):
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(launch_repository.state_base))
    if case == "the-shipped-launch":
        assert _continuation_problems(_Closable(launch_repository, tmp_path)) == []
        return
    does, reported = _NO_LONGER_CONTINUES[case]
    script = _seeded_copy(tmp_path, "preflight_check.py", _pin_break_that(does), wraps=("_pin_break",), before=_MAIN_GUARD)
    assert _continuation_problems(_Closable(launch_repository, tmp_path, script.parent))[:1] == [reported]


# Each ruling added by hand: one that holds nothing of its own, and one that names entries, as a broken-state ruling does.
_BY_HAND_RULINGS = {
    "a-ruling-that-holds-nothing": _RULING_BY_HAND,
    "a-ruling-that-names-entries": {**_RULING_BY_HAND, "entries": ["sample-entry"]},
}
_OPT_IN = '{"schema": 1, "class": "opt-in", "reason": "pin-break", "entries": ["sample-entry"], "segment": segment}'
# A pin break that appends an entry of class opt-in: to both copies, and to one alone.
_WRITES_OPT_IN = {
    "seeded-an-opt-in-entry-in-both-copies": (f"pin_common.append_history(common_dir, {_OPT_IN})", [0, 1]),
    "seeded-an-opt-in-entry-in-the-common-dirs-copy": (
        f'record_io.append(ucg_records.record_path("pin-history-copy", common_dir), {_OPT_IN})',
        [0],
    ),
    "seeded-an-opt-in-entry-in-the-state-roots-copy": (
        f'record_io.append(ucg_records.record_path("pin-history", common_dir), {_OPT_IN})',
        [1],
    ),
}


@pytest.mark.parametrize("case", [*_BY_HAND_RULINGS, *_WRITES_OPT_IN])
def test_writes_no_opt_in(case, launch_repository, tmp_path):
    does, expected, scripts = None, [], _SCRIPTS
    if case in _WRITES_OPT_IN:
        does, expected = _WRITES_OPT_IN[case]
        scripts = _seeded_copy(tmp_path, "preflight_check.py", _pin_break_that(does), wraps=("_pin_break",), before=_MAIN_GUARD).parent
    pinned = _Pinned(launch_repository, tmp_path, scripts)
    # A segment whose history holds an entry of that class already, the one a launch on a broken pin writes.
    _in_a_new_segment(pinned, {**_BROKEN_STATE_RULING, "entries": ["sample-earlier-entry"]})
    earlier = [[entry for entry in _entries(path) if entry["class"] == "opt-in"] for path in _histories(pinned)]
    assert [[entry["entries"] for entry in held] for held in earlier] == [[["sample-earlier-entry"]]] * 2
    _change_a_pinned_input(pinned, 61)
    _by_hand(pinned, json.dumps(_BY_HAND_RULINGS.get(case, _RULING_BY_HAND)) + "\n")
    launch = _launches(pinned)
    # The launch ran, and each copy holds its entry.
    assert (launch["reason"], launch["segment"]) == ("pin-break", pinned.segment)
    histories = [_entries(path) for path in _histories(pinned)]
    assert [[entry["reason"] for entry in held if entry["class"] == "ruling"] for held in histories] == [["pin-break"]] * 2
    added = [[entry for entry in held if entry["class"] == "opt-in"] != before for held, before in zip(histories, earlier)]
    assert [at for at, grew in enumerate(added) if grew] == expected


# ---------------------------------------------------------------------------
# The answers the step takes
# ---------------------------------------------------------------------------

_OTHER_CLASSES = {
    "another-word": "sample-class",
    "no-class": "",
    "white-space-alone": " \t",
    "an-upper-case-letter": "Integrity-defect",
    "spaces-for-its-hyphens": "stops every story",
    "an-underscore-for-its-hyphen": "integrity_defect",
    "what-the-step-says-of-one": _CLASSES[_STOPS],
    "a-piece-of-one": "integrity",
    "one-and-more-words": "integrity-defect of the sample",
    "both-at-once": "integrity-defect, stops-every-story",
    "one-in-quotes": "`stops-every-story`",
    "the-reason-of-a-re-arm": "hooks-rearmed",
    "the-class-of-the-history-entry": "ruling",
}


@pytest.mark.parametrize("case", [_DEFECT, _STOPS, *_OTHER_CLASSES])
def test_class_values(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    if case in _OTHER_CLASSES:
        assert _refused(pinned, f"class: {_OTHER_CLASSES[case]}\nboundary: {_FIRST}\n{_RULING}", 2) == _TAKES
        return
    assert _recorded(pinned, f"class: {case}\nboundary: {_FIRST}\n{_RULING}")["ruling_class"] == case


# The look-up of a class, and what a step that takes more of them would hold in its place, with what it then takes.
_LOOKED_UP = "if ruling_class in PIN_BREAK_CLASSES and"
_WIDER = {
    "seeded-an-underscore": ('if ruling_class.replace("_", "-") in PIN_BREAK_CLASSES and', "an-underscore-for-its-hyphen"),
    "seeded-what-it-says-of-one": ("if ruling_class in {*PIN_BREAK_CLASSES, *PIN_BREAK_CLASSES.values()} and", "what-the-step-says-of-one"),
    "seeded-a-third-class": ('if ruling_class in {*PIN_BREAK_CLASSES, "sample-class"} and', "another-word"),
}


@pytest.mark.parametrize("case", ["the-shipped-step", *_WIDER])
def test_the_classes_the_step_takes(case):
    _records()  # puts the scripts folder on the import path
    import resolve_write

    read, wider = resolve_write._pin_break_answer, None
    if case in _WIDER:
        looked_up, wider = _WIDER[case]
        source = inspect.getsource(read)
        assert source.count(_LOOKED_UP) == 1
        space = dict(vars(resolve_write))
        exec(compile(source.replace(_LOOKED_UP, looked_up), "a copy of the step", "exec"), space)  # noqa: S102
        read = space[read.__name__]

    def takes(ruling_class: str) -> bool:
        try:
            return read(f"class: {ruling_class}\nboundary: {_FIRST}\n{_RULING}")[0] == ruling_class
        except resolve_write.AnswerRefused:
            return False

    assert resolve_write.PIN_BREAK_CLASSES == _CLASSES and [takes(name) for name in _CLASSES] == [True, True]
    assert [name for name, ruling_class in _OTHER_CLASSES.items() if takes(ruling_class)] == ([wider] if wider else [])


_OTHER_FORMS = {
    "its-first-two-lines-swapped": f"boundary: {_FIRST}\nclass: {_DEFECT}\n{_RULING}",
    "no-class-line": f"boundary: {_FIRST}\n{_RULING}",
    "no-boundary-line": f"class: {_DEFECT}\n{_RULING}",
    "another-line-before-the-class": f"\nclass: {_DEFECT}\nboundary: {_FIRST}\n{_RULING}",
    "a-space-before-the-class": f" class: {_DEFECT}\nboundary: {_FIRST}\n{_RULING}",
    "a-space-before-the-boundary": f"class: {_DEFECT}\n boundary: {_FIRST}\n{_RULING}",
    "another-word-before-the-class": f"kind: {_DEFECT}\nboundary: {_FIRST}\n{_RULING}",
    "another-word-before-the-boundary": f"class: {_DEFECT}\nstory: {_FIRST}\n{_RULING}",
    "an-upper-case-letter-in-each-word": f"Class: {_DEFECT}\nBoundary: {_FIRST}\n{_RULING}",
    "a-line-between-the-two": f"class: {_DEFECT}\n\nboundary: {_FIRST}\n{_RULING}",
    "no-colon-after-the-boundary": f"class: {_DEFECT}\nboundary {_FIRST}\n{_RULING}",
    "the-class-alone": f"class: {_DEFECT}",
    "no-word-before-the-values": f"{_DEFECT}\n{_FIRST}\n{_RULING}",
    "an-empty-boundary": f"class: {_DEFECT}\nboundary:\n{_RULING}",
    "a-boundary-of-white-space": f"class: {_DEFECT}\nboundary: \t\u3000\r\n{_RULING}",
    "no-line-after-the-boundary": f"class: {_DEFECT}\nboundary: {_FIRST}",
    "an-empty-ruling": f"class: {_DEFECT}\nboundary: {_FIRST}\n",
    "a-ruling-of-white-space": f"class: {_DEFECT}\nboundary: {_FIRST}\n \r\n\u3000\n",
}


@pytest.mark.parametrize("case", list(_OTHER_FORMS))
def test_answer_form(case, launch_repository, tmp_path):
    assert _refused(_Pinned(launch_repository, tmp_path), _OTHER_FORMS[case], 2) == _TAKES


@pytest.mark.parametrize("state", ["a-second-break", "breaks-that-cannot-be-counted"])
def test_the_answer_is_read_before_the_breaks_are_counted(state, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    _broken(pinned)
    if state == "breaks-that-cannot-be-counted":
        _histories(pinned)[1].unlink()
    # The same state refuses an answer the step takes, with exit 1, and that refusal says nothing of the form.
    assert "`class: <class>`" not in _refused(pinned, _ASKED_AGAIN)
    assert _refused(pinned, _ASKED_AGAIN.replace(_STOPS, "sample-class"), 2) == _TAKES


def test_a_kind_the_script_does_not_hold_is_told_the_ones_it_does(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    done = pinned.session(_write(pinned, _ASKED, kind="sample-step")).done
    said, _, held = done.stderr.partition(". The kinds it takes: ")
    assert (done.returncode, done.stdout, said) == (2, "", f"{_OPENING}no step is of the kind 'sample-step'")
    assert _KIND in held.removesuffix(".\n").split(", ") and not _log(pinned).parent.exists()


# ---------------------------------------------------------------------------
# The second pin break of a segment
# ---------------------------------------------------------------------------


def _no_step_log(pinned: _Pinned) -> None:
    _broken(pinned)
    shutil.rmtree(_log(pinned).parent)


def _in_one_copy(pinned: _Pinned, other: int) -> None:
    """A pin break whose launch stopped between its two appends to the pin history, or whose other copy lost a line."""
    _broken(pinned)
    _cut_last_line(_histories(pinned)[other])
    assert len({len(_entries(path)) for path in _histories(pinned)}) == 2


def _before_a_re_arm(pinned: _Pinned) -> None:
    _broken(pinned)
    _add_to_histories(pinned, _history_entry(pinned, reason="hooks-rearmed", written_at="2026-01-01T00:00:10Z"))


def _before_a_line_with_no_line_feed(pinned: _Pinned) -> None:
    """A pin break, and then a line the operator added to the step log by hand, its end open: a write closes it first."""
    _broken(pinned)
    _by_hand(pinned, '{"schema": 1, "entry": "sample-entry", "written_at": "2026-01-02T03:04:05Z"}')


def _by_a_ruling_added_by_hand(pinned: _Pinned) -> None:
    _change_a_pinned_input(pinned, 61)
    _by_hand(pinned, json.dumps(_RULING_BY_HAND) + "\n")
    assert _launches(pinned)["reason"] == "pin-break"


# How the segment came by its first pin break, each a state that keeps it from a second.
_BROKEN_ONCE = {
    "its-launch-completed": _broken,
    "no-step-log-left": _no_step_log,
    "in-the-common-dirs-copy-alone": lambda pinned: _in_one_copy(pinned, 1),
    "in-the-state-roots-copy-alone": lambda pinned: _in_one_copy(pinned, 0),
    "a-re-arm-after-it": _before_a_re_arm,
    "a-line-with-no-line-feed-after-it": _before_a_line_with_no_line_feed,
    "by-a-ruling-added-by-hand": _by_a_ruling_added_by_hand,
    "of-a-reason-no-release-gives": lambda pinned: _add_to_histories(pinned, _history_entry(pinned, reason="sample-reason")),
    "of-no-reason": lambda pinned: _add_to_histories(pinned, _history_entry(pinned, reason=None)),
}


def _second_break_problems(pinned: _Pinned) -> list[str]:
    """What is other than a pin break asked for and refused, with exit 1, nothing on stdout and no file changed."""
    entries = _entries(_log(pinned))
    call = _write(pinned, _ASKED_AGAIN, kind=_KIND)
    files = pinned.files()
    done = pinned.session(call).done
    problems = []
    if _entries(_log(pinned)) != entries:
        problems.append("a pin-break entry was written")
    if (done.returncode, done.stdout) != (1, "") or "has had its one pin break" not in done.stderr:
        problems.append("the call was not refused")
    if _changed_files(files, pinned.files(), pinned):
        problems.append("a file changed")
    return problems


@pytest.mark.parametrize("case", list(_BROKEN_ONCE))
def test_second_break_refused(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    _BROKEN_ONCE[case](pinned)
    _change_a_pinned_input(pinned, 62)
    assert _second_break_problems(pinned) == []
    # Where the repository held no step log, the refusal made none, nor its folder.
    assert _log(pinned).parent.exists() is (case not in ("no-step-log-left", "of-a-reason-no-release-gives", "of-no-reason"))


# The line of the step that refuses a second pin break, and the one of its twin, which refuses none.
_COUNT_TEST = "    if breaks:\n"


def test_second_break_twin(launch_repository, tmp_path):
    scripts = _copy_of_scripts(tmp_path / "sample-skill-root")
    source = (scripts / _WRITER).read_text(encoding="utf-8")
    assert source.count(_COUNT_TEST) == 1
    (scripts / _WRITER).write_text(source.replace(_COUNT_TEST, "    if False:\n"), encoding="utf-8")
    pinned = _Pinned(launch_repository, tmp_path, scripts)
    first, _ = _broken(pinned)
    _change_a_pinned_input(pinned, 62)
    assert _second_break_problems(pinned) == ["a pin-break entry was written", "the call was not refused", "a file changed"]
    assert [entry["answer"] for entry in _entries(_log(pinned))] == [first["answer"], _ASKED_AGAIN]


# The pin-history entry of a pin break, by what it holds beside its segment, and the words that name that break.
_NAMED_BREAKS = {
    "a-boundary-in-words": (
        {"boundary": "before\u2028the first\nstory"},
        r"made at 2026-01-01T00:00:09Z, at the story boundary 'before\u2028the first\nstory'",
    ),
    "no-boundary": ({}, "made at 2026-01-01T00:00:09Z"),
    "no-time": ({"written_at": None}, "made at a time its entry does not give"),
}


@pytest.mark.parametrize("case", ["the-one-a-launch-wrote", *_NAMED_BREAKS])
def test_second_break_names_exits(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    if case == "the-one-a-launch-wrote":
        _broken(pinned)
        [written] = {_entries(path)[-1]["written_at"] for path in _histories(pinned)}
        named = f"made at {written}, at the story boundary '{_FIRST}'"
    else:
        fields, named = _NAMED_BREAKS[case]
        # The latest one of this segment is named: not an earlier one, not a later re-arm, not one of another segment.
        others = {"boundary": "sample-other-boundary", "written_at": "2026-01-01T00:00:08Z"}
        _add_to_histories(
            pinned,
            _history_entry(pinned, **others),
            _history_entry(pinned, **fields),
            _history_entry(pinned, **others, reason="hooks-rearmed"),
            _history_entry(pinned, **others, segment=_LATER),
        )
    said = _refused(pinned, _ASKED_AGAIN)
    assert said == f"{_OPENING}the segment {pinned.segment} has had its one pin break, {named}. {_WAYS_OUT}"
    if case == "the-one-a-launch-wrote":
        # The second way out is one: the next launch opens a segment, which has had no pin break.
        _in_a_new_segment(pinned, _declaration(5))
        assert _recorded(pinned, _ASKED_AGAIN)["segment"] == pinned.segment


# ---------------------------------------------------------------------------
# A pin break that waits for its launch
# ---------------------------------------------------------------------------

# What the refusal of a pin break says of a ruling that waits, and the words it names a time with that its entry does not give.
_WAITS = "holds a pin-break ruling no launch has consumed"
_NO_TIME = "a time its entry does not give"
# What it says the first of its two ways out leaves.
_STILL_SPENT = "Restoring the inputs alone leaves the ruling waiting, and the next launch still spends the segment's one pin break on it."


def _waiting(pinned: _Pinned) -> None:
    """A pinned input changed, and the ruling recorded through the step, with no launch since."""
    _change_a_pinned_input(pinned, 61)
    _recorded(pinned)


def _added_by_hand(pinned: _Pinned, end: str = "\n", **fields) -> None:
    """A pinned input changed, and a ruling the operator added by hand: the fields `preflight.md` gives that line, and
    `fields` over them, followed by `end`."""
    _change_a_pinned_input(pinned, 61)
    _by_hand(pinned, json.dumps({**_RULING_BY_HAND, **fields}) + end)


def _earlier_segment_record(pinned: _Pinned) -> Path:
    """The record of the segment the fixture's launch opened, once a declaration added by hand had the next launch open
    another one."""
    earlier = _segment_file(pinned)
    _in_a_new_segment(pinned, _declaration(5))
    return earlier


def _naming_an_earlier_segment(pinned: _Pinned) -> None:
    earlier = pinned.segment
    _in_a_new_segment(pinned, _declaration(5))
    _added_by_hand(pinned, segment=earlier)


def _after_one_a_launch_consumed(pinned: _Pinned) -> None:
    """A ruling recorded through the step in a segment after one whose pin break a launch consumed: the step log holds
    that ruling, and the declaration that ended its segment, before the one that waits."""
    _broken(pinned)
    _in_a_new_segment(pinned, _declaration(5))
    _change_a_pinned_input(pinned, 62)
    _recorded(pinned)


def _before_a_declaration_added_by_hand(pinned: _Pinned) -> None:
    _waiting(pinned)
    _by_hand(pinned, json.dumps(_declaration(5)) + "\n")


# Each ruling that waits for the launch that consumes it, by how it came into the step log and what stands beside it.
_WAITING = {
    "the-ruling-the-step-wrote": _waiting,
    "a-ruling-added-by-hand": _added_by_hand,
    "a-ruling-added-by-hand-with-no-line-feed": lambda pinned: _added_by_hand(pinned, ""),
    "a-ruling-added-by-hand-naming-an-earlier-segment": _naming_an_earlier_segment,
    "a-ruling-added-by-hand-naming-a-later-segment": lambda pinned: _added_by_hand(pinned, segment=_LATER),
    "a-ruling-the-step-wrote-after-one-a-launch-consumed": _after_one_a_launch_consumed,
    "a-ruling-the-step-wrote-before-a-declaration-added-by-hand": _before_a_declaration_added_by_hand,
    "a-ruling-the-step-wrote-before-a-broken-state-ruling-added-by-hand": lambda pinned: _waiting(pinned)
    or _by_hand(pinned, json.dumps(_BROKEN_STATE_RULING) + "\n"),
}


def _unconsumed_break_problems(pinned: _Pinned) -> list[str]:
    """What is other than a pin break asked for and refused because a ruling waits for its launch: exit 1, nothing on
    stdout, one line on stderr that says so, and no file changed."""
    entries = _entries(_log(pinned))
    call = _write(pinned, _ASKED_AGAIN, kind=_KIND)
    files = pinned.files()
    done = pinned.session(call).done
    problems = []
    if _entries(_log(pinned)) != entries:
        problems.append("a pin-break entry was written")
    if (done.returncode, done.stdout) != (1, "") or len(done.stderr.splitlines()) != 1 or _WAITS not in done.stderr:
        problems.append("the call was not refused")
    if _changed_files(files, pinned.files(), pinned):
        problems.append("a file changed")
    return problems


@pytest.mark.parametrize("case", list(_WAITING))
def test_unconsumed_break_refused(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    _WAITING[case](pinned)
    assert _unconsumed_break_problems(pinned) == []


# The line of the step that refuses a pin break while a ruling waits, and the one of its twin, which refuses none.
_WAITING_TEST = "    if unconsumed:\n"


def test_unconsumed_break_twin(launch_repository, tmp_path):
    scripts = _copy_of_scripts(tmp_path / "sample-skill-root")
    source = (scripts / _WRITER).read_text(encoding="utf-8")
    assert source.count(_WAITING_TEST) == 1
    (scripts / _WRITER).write_text(source.replace(_WAITING_TEST, "    if False:\n"), encoding="utf-8")
    pinned = _Pinned(launch_repository, tmp_path, scripts)
    _waiting(pinned)
    [first] = _entries(_log(pinned))
    assert _unconsumed_break_problems(pinned) == ["a pin-break entry was written", "the call was not refused", "a file changed"]
    assert [entry["answer"] for entry in _entries(_log(pinned))] == [first["answer"], _ASKED_AGAIN]


def _the_steps_time(pinned: _Pinned) -> str:
    _waiting(pinned)
    return _entries(_log(pinned))[-1]["written_at"]


def _the_last_of_two(pinned: _Pinned, line: dict) -> None:
    """Two rulings that wait: the step's, and then `line`, added by hand."""
    _waiting(pinned)
    _by_hand(pinned, json.dumps(line) + "\n")


def _no_time(pinned: _Pinned, **fields) -> str:
    """A ruling added by hand that gives no time: none at all, or `fields` in its place. The words that say so."""
    _change_a_pinned_input(pinned, 61)
    _by_hand(pinned, json.dumps({"schema": 1, "entry": _KIND, **fields}) + "\n")
    return _NO_TIME


# Each state of the step log, and the time the refusal names: the last waiting ruling's, or the words for none.
_NAMED_TIMES = {
    "the-ruling-the-step-wrote": _the_steps_time,
    "the-last-of-two-added-by-hand": lambda pinned: _the_last_of_two(pinned, _RULING_BY_HAND) or _RULING_BY_HAND["written_at"],
    "the-last-of-two-added-by-hand-giving-no-time": lambda pinned: _the_last_of_two(pinned, {"schema": 1, "entry": _KIND}) or _NO_TIME,
    "one-added-by-hand-that-gives-no-time": _no_time,
    "one-added-by-hand-whose-time-is-null": lambda pinned: _no_time(pinned, written_at=None),
    "one-added-by-hand-whose-time-is-blank": lambda pinned: _no_time(pinned, written_at=" \t"),
    "one-added-by-hand-whose-time-is-no-text": lambda pinned: _no_time(pinned, written_at=20260102),
}


@pytest.mark.parametrize("case", list(_NAMED_TIMES))
def test_unconsumed_break_names_exits(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    made = _NAMED_TIMES[case](pinned)
    said = _refused(pinned, _ASKED_AGAIN)
    waits = f"the step log {_log(pinned)} {_WAITS}, written at {made}: it waits for the next segment launch, which consumes it"
    ways, again = _WAYS_OUT.split(" Do not make the same call again", 1)
    assert said == f"{_OPENING}{waits}. {ways} {_STILL_SPENT} Do not make the same call again{again}"
    if case == "the-ruling-the-step-wrote":
        # The second way out is one: the launch after the declaration consumes both, and opens a segment that has had no
        # pin break.
        _in_a_new_segment(pinned, _declaration(5))
        assert _recorded(pinned, _ASKED_AGAIN)["segment"] == pinned.segment


def _then_declared_through_the_step(pinned: _Pinned) -> None:
    _waiting(pinned)
    pinned.launched(_write(pinned, "Sample words that end the segment.\n", kind="boundary-declaration"))


# Each entry that has the next launch open a new segment, waiting beside the ruling, and what the refusal calls it.
_BESIDE = {
    "a-declaration-made-through-the-step": (_then_declared_through_the_step, "a boundary declaration waits"),
    "a-declaration-added-by-hand": (_before_a_declaration_added_by_hand, "a boundary declaration waits"),
    "a-broken-state-ruling-added-by-hand": (_WAITING["a-ruling-the-step-wrote-before-a-broken-state-ruling-added-by-hand"], "a broken-state ruling waits"),
}


@pytest.mark.parametrize("case", list(_BESIDE))
def test_a_break_beside_an_entry_that_opens_a_segment(case, launch_repository, tmp_path):
    """The launch then opens a new segment and spends no pin break on the ruling: the refusal says so, and names no way
    out that is refused. What it says is what the launch does."""
    pinned = _Pinned(launch_repository, tmp_path)
    brings, waits = _BESIDE[case]
    brings(pinned)
    [ruling] = [entry for entry in _entries(_log(pinned)) if entry["entry"] == _KIND]
    ended, said = pinned.segment, _refused(pinned, _ASKED_AGAIN)
    assert said == (
        f"{_OPENING}the step log {_log(pinned)} {_WAITS}, written at {ruling['written_at']}: it waits for the next segment "
        f"launch, which consumes it. Beside it {waits}, so that launch opens a new segment, whose pin covers every change, "
        "and spends no pin break. The way out: run preflight, whose segment launch is due. Do not make the same call "
        "again: that pin covers the change it asks for."
    )
    launch = _launches(pinned)
    assert launch["reason"] == "boundary-re-pin" and launch["segment"] != ended
    assert [entry for entry in _entries(_histories(pinned)[0]) if entry.get("reason") == "pin-break"] == []


def test_the_inputs_restored_leave_the_ruling_waiting(launch_repository, tmp_path):
    """What the refusal says of its first way out: the ruling is no less consumed, and the segment's one break is spent."""
    pinned = _Pinned(launch_repository, tmp_path)
    layer = pinned.repo / "_bmad" / "custom" / "ultracode-goal.toml"
    assert not layer.exists()
    [old, _] = _pins(pinned)
    _waiting(pinned)
    layer.unlink()
    launch = _launches(pinned)
    assert (launch["reason"], launch["segment"], launch["pin_digest"]) == ("pin-break", pinned.segment, old["pin_digest"])
    assert "has had its one pin break" in _refused(pinned, _ASKED_AGAIN)


def test_the_answer_is_read_before_a_waiting_ruling_is_looked_for(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    _waiting(pinned)
    # The same state refuses an answer the step takes, with exit 1, and that refusal says nothing of the form.
    said = _refused(pinned, _ASKED_AGAIN)
    assert _WAITS in said and "`class: <class>`" not in said
    assert _refused(pinned, _ASKED_AGAIN.replace(_STOPS, "sample-class"), 2) == _TAKES


def _a_break_and_a_ruling_added_by_hand(pinned: _Pinned) -> None:
    """The segment's pin break, which a launch consumed, and then a ruling the operator added by hand."""
    _broken(pinned)
    _by_hand(pinned, json.dumps(_RULING_BY_HAND) + "\n")


def _a_ruling_and_no_copy(pinned: _Pinned) -> None:
    _waiting(pinned)
    _histories(pinned)[1].unlink()


# Each state in which the breaks of the segment are counted, or cannot be, while a ruling waits, and what the count says.
_COUNTED_FIRST = {
    "a-break-and-a-ruling-added-by-hand-after-it": (_a_break_and_a_ruling_added_by_hand, "has had its one pin break, made at "),
    "a-ruling-and-a-pin-history-copy-gone": (_a_ruling_and_no_copy, "cannot be counted: "),
}
# A copy of the step that looks for a ruling that waits before anything else.
_LOOKS_FOR_A_WAITING_RULING_FIRST = (
    "_sample_shipped_break = _pin_break\n\n\n"
    "def _pin_break(call):\n"
    "    kinds = [entry['entry'] for entry, _digest in launch_steps.pending_entries(call.common_dir)]\n"
    "    if launch_steps.PIN_BREAK_RULING in kinds:\n"
    "        raise CallSpent('sample words: the step log holds a pin-break ruling no launch has consumed')\n"
    "    return _sample_shipped_break(call)\n\n\n"
)


@pytest.mark.parametrize("case", [*_COUNTED_FIRST, "seeded-a-step-that-looks-for-a-waiting-ruling-first"])
def test_the_breaks_are_counted_before_a_waiting_ruling_is_looked_for(case, launch_repository, tmp_path):
    scripts = _SCRIPTS
    if case.startswith("seeded"):
        scripts = _seeded_copy(tmp_path, _WRITER, _LOOKS_FOR_A_WAITING_RULING_FIRST, wraps=("_pin_break",), before=_TABLE).parent
    pinned = _Pinned(launch_repository, tmp_path, scripts)
    brings, counted = _COUNTED_FIRST.get(case, _COUNTED_FIRST["a-break-and-a-ruling-added-by-hand-after-it"])
    brings(pinned)
    said = _refused(pinned, _ASKED_AGAIN)
    # The count's refusal hides no way out of the other: restoring the pinned inputs and the boundary declaration are
    # ways out of a ruling that waits too, and a broken-state ruling is one the next launch consumes beside it.
    first = counted in said and _WAITS not in said
    assert first is not case.startswith("seeded"), said


# Each entry of the step log that is no pin-break ruling waiting for its launch.
_NO_WAITING_RULING = {
    "a-declaration-that-waits-added-by-hand": lambda pinned: _by_hand(pinned, json.dumps(_declaration(5)) + "\n"),
    "a-broken-state-ruling-that-waits-added-by-hand": lambda pinned: _by_hand(pinned, json.dumps(_BROKEN_STATE_RULING) + "\n"),
    "a-ruling-the-launch-of-a-declaration-consumed": lambda pinned: _waiting(pinned) or _in_a_new_segment(pinned, _declaration(5)),
}
# A copy of the step that any entry a launch consumes refuses while it waits, of whatever kind.
_REFUSES_ANY_ENTRY_THAT_WAITS = (
    "_sample_shipped_break = _pin_break\n\n\n"
    "def _pin_break(call):\n"
    "    if launch_steps.pending_entries(call.common_dir):\n"
    "        raise CallSpent('sample words: an entry of some kind waits')\n"
    "    return _sample_shipped_break(call)\n\n\n"
)


@pytest.mark.parametrize("case", [*_NO_WAITING_RULING, "seeded-a-step-that-any-entry-that-waits-refuses"])
def test_an_entry_that_is_no_waiting_ruling_lets_it_through(case, launch_repository, tmp_path):
    scripts = _SCRIPTS
    if case.startswith("seeded"):
        scripts = _seeded_copy(tmp_path, _WRITER, _REFUSES_ANY_ENTRY_THAT_WAITS, wraps=("_pin_break",), before=_TABLE).parent
    pinned = _Pinned(launch_repository, tmp_path, scripts)
    _NO_WAITING_RULING.get(case, _NO_WAITING_RULING["a-declaration-that-waits-added-by-hand"])(pinned)
    _change_a_pinned_input(pinned, 62)
    entries = _entries(_log(pinned))
    done = pinned.session(_write(pinned, _ASKED_AGAIN, kind=_KIND)).done
    recorded = done.returncode == 0 and [entry["answer"] for entry in _entries(_log(pinned))[len(entries) :]] == [_ASKED_AGAIN]
    assert recorded is not case.startswith("seeded"), done.stderr


def _newer_line(path: Path) -> None:
    with open(path, "a", encoding="utf-8") as lines:
        lines.write('{"schema":2}\n')


def _step_log_beside_a_ruling(pinned: _Pinned) -> Path:
    _waiting(pinned)
    return _log(pinned)


_NEWER = "a newer UCG release wrote this record (schema 2; this release reads schema 1 and lower): install that release or a later one"
_BAD_LINE = "line 1 is not a whole entry, and no cut-line entry right after it names it"
# Each file whether a ruling waits is told from, as it comes not to read, and what the refusal says of it after its path:
# the cause, and the way out the operator takes for a log they write by hand as well, or for one UCG alone writes.
_CANNOT_BE_TOLD = {
    "a-step-log-with-a-bad-line": (
        _step_log_beside_a_ruling,
        lambda path: _has_a_bad_line(path),
        f"{_BAD_LINE}; mend or remove that line, outside the session",
    ),
    "a-step-log-with-a-line-a-newer-release-wrote": (_step_log_beside_a_ruling, _newer_line, _NEWER),
    "an-earlier-segments-record-with-a-bad-line": (
        _earlier_segment_record,
        lambda path: _has_a_bad_line(path),
        f"{_BAD_LINE}; put its lines back as UCG wrote them, outside the session",
    ),
    "an-earlier-segments-record-with-a-line-a-newer-release-wrote": (_earlier_segment_record, _newer_line, _NEWER),
}
# A copy of the step that moves a step log aside where it does not read, and so writes the entry to a new one.
_MOVES_A_STEP_LOG_THAT_DOES_NOT_READ_ASIDE = (
    "_sample_shipped_reading = _unconsumed\n\n\n"
    "def _unconsumed(common_dir, *kinds):\n"
    "    try:\n"
    "        return _sample_shipped_reading(common_dir, *kinds)\n"
    "    except record_io.RecordError:\n"
    "        log = ucg_records.record_path('step-log', common_dir)\n"
    "        log.rename(log.with_name('sample-aside.jsonl'))\n"
    "        return []\n\n\n"
)


@pytest.mark.parametrize("case", [*_CANNOT_BE_TOLD, "seeded-a-step-that-moves-a-step-log-that-does-not-read-aside"])
def test_waiting_rulings_that_cannot_be_told(case, launch_repository, tmp_path):
    scripts = _SCRIPTS
    if case.startswith("seeded"):
        scripts = _seeded_copy(tmp_path, _WRITER, _MOVES_A_STEP_LOG_THAT_DOES_NOT_READ_ASIDE, wraps=("_unconsumed",), before="\ndef main(").parent
    pinned = _Pinned(launch_repository, tmp_path, scripts)
    brings, spoil, cause = _CANNOT_BE_TOLD.get(case, _CANNOT_BE_TOLD["a-step-log-with-a-bad-line"])
    path = brings(pinned)
    spoil(path)
    call = _write(pinned, _ASKED_AGAIN, kind=_KIND)
    files = pinned.files()
    done = pinned.session(call).done
    said = f"{_OPENING}{path}: {cause}. Once that is cleared, make the same call again.\n"
    told = (done.returncode, done.stdout, done.stderr) == (1, "", said)
    assert (told and _changed_files(files, pinned.files(), pinned) == []) is not case.startswith("seeded"), done.stderr


def _asked_directly(pinned: _Pinned, monkeypatch):
    """The function of the step, asked in this process for a pin break, within a time no wait on a pipe keeps."""
    _records()
    import resolve_write  # noqa: PLC0415

    monkeypatch.setenv("ULTRACODE_STATE_ROOT", launch_base(pinned))
    with monkeypatch.context() as inside, summary_records.within(20):
        inside.chdir(pinned.repo)
        return resolve_write._pin_break(resolve_write.Call(Path(os.path.realpath(pinned.repo / ".git")), "sample-session", _ASKED_AGAIN))


@pytest.mark.parametrize("which", ["the-step-log", "an-earlier-segments-record"])
def test_a_waiting_ruling_is_looked_for_past_no_pipe(which, launch_repository, tmp_path, monkeypatch):
    pinned = _Pinned(launch_repository, tmp_path)
    path = _log(pinned) if which == "the-step-log" else _earlier_segment_record(pinned)
    held = path.read_bytes() if path.exists() else None
    if held is not None:
        path.unlink()
    path.parent.mkdir(parents=True, exist_ok=True)
    os.mkfifo(path)
    with pytest.raises(ValueError, match="it is no regular file; move it aside") as refused:
        _asked_directly(pinned, monkeypatch)
    assert str(path) in str(refused.value)
    # The twin: a file in the place of the pipe, and the same call gives the entry's fields.
    path.unlink()
    if held is not None:
        path.write_bytes(held)
    assert _asked_directly(pinned, monkeypatch).fields["segment"] == pinned.segment


def _a_ruling_that_waits(pinned: _Pinned) -> tuple[str, list[str]]:
    """A ruling that waits: what the refusal says, and the note the reader gives of the piece once it is named."""
    _waiting(pinned)
    return _WAITS, ["an append cut off there, named by the cut-line entry on line 3"]


def _an_earlier_record_that_does_not_read(pinned: _Pinned) -> tuple[str, list[str]]:
    """An earlier segment's record that does not read, which is read before the step log is read again: no note."""
    _has_a_bad_line(_earlier_segment_record(pinned))
    return _BAD_LINE, []


# Each refusal a pin break meets once the piece the step log ends in is named, by what brings it about.
_AFTER_THE_NAMING = {"a-ruling-that-waits": _a_ruling_that_waits, "an-earlier-segments-record-that-does-not-read": _an_earlier_record_that_does_not_read}


@pytest.mark.parametrize("cause", list(_AFTER_THE_NAMING))
def test_a_refused_break_names_the_piece_the_step_log_ended_in(cause, launch_repository, tmp_path):
    """A piece an append cut off at the step log's end is named before the step looks for the rulings that wait, as before
    every step, not refused: a refusal after that leaves the cut-line entry that names it, and nothing else."""
    pinned = _Pinned(launch_repository, tmp_path)
    said, notes = _AFTER_THE_NAMING[cause](pinned)
    _by_hand(pinned, '{"schema": 1, "entry": "pin-br')
    held = _log(pinned).read_bytes()
    done = pinned.session(_write(pinned, _ASKED_AGAIN, kind=_KIND)).done
    told, *noted, line = done.stderr.splitlines()
    assert (done.returncode, done.stdout) == (1, "") and line.startswith(_OPENING) and said in line
    assert told.startswith(f"note: {_log(pinned)}: ") and "If you added that line by hand" in told
    assert [note.rpartition(": ")[2] for note in noted] == notes
    after = _log(pinned).read_bytes()
    assert after.startswith(held) and len(after.splitlines()) == len(held.splitlines()) + 1
    assert set(json.loads(after.splitlines()[-1])) == {"schema", "cut_line"}


# ---------------------------------------------------------------------------
# The entries that are no pin break of this segment
# ---------------------------------------------------------------------------

# The fault that has the operator re-arm the hooks, by the reason the pin-history entry of the re-arm gives.
_REARMED = {"interpreter-gone": "start-path-gone", "hooks-rearmed": "hook-command-not-in-the-kernel-start-form"}


@pytest.mark.parametrize("reason", list(_REARMED))
def test_rearm_not_counted(reason, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    fixture, env = pinned.fixture, _without_run_values(pinned.fixture.env)
    if reason == "interpreter-gone":
        env, _ = _with_found(fixture, tmp_path, env)
    _break(fixture, tmp_path, _REARMED[reason], pinned.start, os.path.realpath(pinned.repo / ".git"))
    done = _rearm(fixture, env=env, answer=_TYPED)
    assert done.returncode == 0, done.stderr
    [held, other] = [[(entry["class"], entry["reason"], entry["segment"]) for entry in _entries(path)] for path in _histories(pinned)]
    assert held == other == [("launch", "first-launch", pinned.segment), ("ruling", reason, pinned.segment)]
    # What a session finds in the local settings file after the re-arm.
    settings = json.loads((pinned.repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
    [pinned.hook] = _ucg_commands(settings, "PreToolUse", "guard_pretooluse.py")
    pinned.start = json.loads(done.stdout)["rearmed"]["interpreter"]["start_path"]
    _, launch = _broken(pinned)
    assert [entry["reason"] for entry in _entries(_histories(pinned)[0])] == ["first-launch", reason, "pin-break"]
    # The pin break counts, and the one named is that one, not the re-arm.
    [made] = [entry["written_at"] for entry in _entries(_histories(pinned)[1]) if entry["reason"] == "pin-break"]
    assert f"has had its one pin break, made at {made}, at the story boundary '{_FIRST}'." in _refused(pinned, _ASKED_AGAIN)


@pytest.mark.parametrize("case", ["the-one-a-launch-on-a-broken-pin-writes", "one-of-the-reason-a-pin-break-gives"])
def test_opt_in_not_counted(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    if case == "the-one-a-launch-on-a-broken-pin-writes":
        _in_a_new_segment(pinned, _BROKEN_STATE_RULING)
    else:
        _add_to_histories(pinned, {**_history_entry(pinned), "class": "opt-in", "entries": ["sample-entry"]})
    for path in _histories(pinned):
        assert ("opt-in", pinned.segment) in [(entry["class"], entry["segment"]) for entry in _entries(path)]
    assert _recorded(pinned)["segment"] == pinned.segment


_OTHER_SEGMENTS = {
    "an-earlier-segment": {"segment": "seg-20200101T000000Z"},
    "a-later-segment": {"segment": _LATER},
    "no-segment": {"segment": None},
}


@pytest.mark.parametrize("case", ["the-segment-before-this-one", *_OTHER_SEGMENTS])
def test_break_of_another_segment_not_counted(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    if case == "the-segment-before-this-one":
        _broken(pinned)
        _in_a_new_segment(pinned, _declaration(5))
    else:
        _add_to_histories(pinned, _history_entry(pinned, **_OTHER_SEGMENTS[case]))
    assert all("pin-break" in [entry["reason"] for entry in _entries(path)] for path in _histories(pinned))
    assert _recorded(pinned)["segment"] == pinned.segment


# ---------------------------------------------------------------------------
# A pin history that cannot be counted
# ---------------------------------------------------------------------------


def _has_a_bad_line(path: Path) -> None:
    path.write_bytes(b"no entry\n" + path.read_bytes())


def _is_a_folder(path: Path) -> None:
    path.unlink()
    path.mkdir()


_UNREAD = {
    "absent": (Path.unlink, "No such file or directory"),
    "a-bad-line": (_has_a_bad_line, "line 1 is not a whole entry"),
    "a-folder": (_is_a_folder, "Is a directory"),
}
_COPIES = {"the-common-dirs-copy": [0], "the-state-roots-copy": [1], "both-copies": [0, 1]}


@pytest.mark.parametrize("state", ["after-a-pin-break", "before-any"])
@pytest.mark.parametrize("copies", list(_COPIES))
@pytest.mark.parametrize("case", list(_UNREAD))
def test_breaks_that_cannot_be_counted(case, copies, state, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    if state == "after-a-pin-break":
        _broken(pinned)
    spoil, cause = _UNREAD[case]
    histories = _histories(pinned)
    for at in _COPIES[copies]:
        spoil(histories[at])
    said = _refused(pinned, _ASKED_AGAIN)
    assert said.startswith(f"{_OPENING}the pin breaks of the segment {pinned.segment} cannot be counted: ")
    assert [str(path) in said for path in histories] == [at in _COPIES[copies] for at in (0, 1)]
    assert said.count(cause) == len(_COPIES[copies])
    way_out = "a broken-state ruling in the step log, which the next segment launch consumes, opening a new segment and writing a new pin"
    # The guard let this very call through, so it can write the slot of the step it names, and there is no line to append.
    assert f". The way out: {way_out}: the broken-state ruling in `/ucg-resolve` writes that entry from the operator's answer" in said
    assert "the operator appends" not in said
    assert said.endswith(". Do not make the same call again: that pin takes the pinned files as they stand at that launch.")
    # The way out is one: such an entry has the next launch open a segment, whose pin holds the changed file.
    _change_a_pinned_input(pinned, 63)
    ruling = {"schema": 1, "entry": "broken-state-ruling", "written_at": "2026-01-02T03:04:05Z"}
    _by_hand(pinned, json.dumps(ruling) + "\n")
    [old, _] = _pins(pinned)
    if case == "a-folder":
        # A launch keeps no folder under a copy's dated name: it names the folder, which the operator moves away first.
        done = pinned.fixture.run(script=pinned.script.with_name("preflight_check.py"), kernel_form=True)
        assert done.returncode == 1 and str(histories[_COPIES[copies][0]]) in done.stderr
        for at in _COPIES[copies]:
            histories[at].rmdir()
    launch = _launches(pinned)
    assert launch["consumed"] == [_digest(ruling)] and launch["segment"] != pinned.segment
    new, other = _pins(pinned)
    assert new == other and new["manifest"]["_bmad/custom/ultracode-goal.toml"] != old["manifest"]["_bmad/custom/ultracode-goal.toml"]


def test_each_copy_that_does_not_read_is_named_with_its_own_cause(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    first, second = _histories(pinned)
    _has_a_bad_line(first)
    second.unlink()
    said = _refused(pinned, _ASKED)
    start = f"{_OPENING}the pin breaks of the segment {pinned.segment} cannot be counted: {first}: line 1 is not a whole entry"
    assert said.startswith(start) and said[len(start) :].partition(". The way out: ")[0].endswith(f"; {second}: No such file or directory")


@pytest.mark.parametrize("beside", ["a-copy-that-reads", "a-copy-that-is-absent", "a-copy-that-holds-a-bad-line"])
@pytest.mark.parametrize("at", [0, 1], ids=list(_COPIES)[:2])
def test_a_newer_releases_history_keeps_the_readers_words(at, beside, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    history = _histories(pinned)[at]
    with open(history, "a", encoding="utf-8") as lines:
        lines.write('{"schema":2}\n')
    if beside == "a-copy-that-is-absent":
        _histories(pinned)[1 - at].unlink()
    elif beside == "a-copy-that-holds-a-bad-line":
        _has_a_bad_line(_histories(pinned)[1 - at])
    reader = "a newer UCG release wrote this record (schema 2; this release reads schema 1 and lower): install that release or a later one"
    assert _refused(pinned, _ASKED) == f"{_OPENING}{history}: {reader}. Once that is cleared, make the same call again."


# ---------------------------------------------------------------------------
# In mid-story
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("log", ["beside-an-earlier-entry", "with-no-step-log"])
@pytest.mark.parametrize("way_out", ["after-the-runs-end", "from-a-new-session"])
def test_mid_story_repin_refused(way_out, log, launch_repository, tmp_path):
    pinned = _Closable(launch_repository, tmp_path)
    if log == "beside-an-earlier-entry":
        _by_hand(pinned, '{"schema": 1, "entry": "sample-entry", "written_at": "2026-01-02T03:04:05Z"}\n')
    _change_a_pinned_input(pinned, 61)
    words = [str(pinned.script.with_name(_WRITER)), "--kind", _KIND, "--answer-file", str(_answer_file(pinned, _ASKED))]
    pinned.launched(pinned.call(), pinned.start_of(_FIRST))
    call, entries = pinned.call(words), _entries(_log(pinned))
    files = pinned.files()
    denied = _answer(pinned.session(call).done)
    assert _refusal_problems(pinned, "mid-story", denied, len(entries)) == []
    assert _changed_files(files, pinned.files(), pinned) == [] and len(entries) == (log == "beside-an-earlier-entry")
    # The same words past the end of the run, or from a new session, which is in no run.
    if way_out == "after-the-runs-end":
        pinned.launched(pinned.end(), call)
    else:
        pinned.launched(pinned.call(words, **_NEW_SESSION))
    *earlier, entry = _entries(_log(pinned))
    assert earlier == entries and (entry["entry"], entry["answer"]) == (_KIND, _ASKED)
    assert entry["session_id"] == (_stand_in().SESSION_ID if way_out == "after-the-runs-end" else _NEW_SESSION["session_id"])


# ---------------------------------------------------------------------------
# The rulings a launch finds
# ---------------------------------------------------------------------------

# A launch that writes null in the pin-history entry for each key its ruling does not hold.
_WRITES_NULLS = """

_sample_append_history = pin_common.append_history


def _sample_with_nulls(common_dir, entry):
    return _sample_append_history(common_dir, {"ruling": None, "ruling_class": None, "boundary": None, **entry})


pin_common.append_history = _sample_with_nulls
"""


@pytest.mark.parametrize("case", ["the-shipped-launch", "seeded-a-launch-that-writes-null-for-each"])
def test_a_ruling_added_by_hand(case, launch_repository, tmp_path):
    scripts = _SCRIPTS
    if case.startswith("seeded"):
        scripts = _seeded_copy(tmp_path, "preflight_check.py", _WRITES_NULLS, wraps=(), before=_MAIN_GUARD).parent
    pinned = _Pinned(launch_repository, tmp_path, scripts)
    _change_a_pinned_input(pinned, 61)
    _by_hand(pinned, json.dumps(_RULING_BY_HAND) + "\n")
    launch = _launches(pinned)
    assert (launch["reason"], launch["segment"], launch["consumed"]) == ("pin-break", pinned.segment, [_digest(_RULING_BY_HAND)])
    assert _entries(_segment_file(pinned))[-1]["entry"] == "pin-break-consumed"
    written = [_entries(path)[-1] for path in _histories(pinned)]
    assert [(entry["class"], entry["reason"], entry["new_pin_digest"]) for entry in written] == [("ruling", "pin-break", launch["pin_digest"])] * 2
    assert [[key for key in _HELD if key in entry] for entry in written] == [list(_HELD) if case.startswith("seeded") else []] * 2


_FROM_THE_STEP = dict(zip(_HELD, (_RULING, _DEFECT, _FIRST)))
_LATER_RULING = {"ruling": "  Later sample words.\n", "ruling_class": _STOPS, "boundary": _SECOND}
# The rulings added by hand after one the step recorded, each with what it holds of its own, and what the one pin-history
# entry then holds.
_SEVERAL = {
    "a-later-one-that-holds-none": ([{}], _FROM_THE_STEP),
    "a-later-one-that-holds-all-three": ([_LATER_RULING], _LATER_RULING),
    "the-latest-of-three-holds-none": ([_LATER_RULING, {}], _LATER_RULING),
    "a-later-one-of-a-blank-ruling": ([{**_LATER_RULING, "ruling": " \n"}], _FROM_THE_STEP),
    "a-later-one-of-a-ruling-that-is-no-text": ([{**_LATER_RULING, "ruling": 7}], _FROM_THE_STEP),
    "a-later-one-of-no-class": ([{"ruling": "Sample.", "boundary": _SECOND}], {"ruling": "Sample.", "boundary": _SECOND}),
    "a-later-one-of-a-class-that-is-null": ([{**_LATER_RULING, "ruling_class": None}], {"ruling": "  Later sample words.\n", "boundary": _SECOND}),
    "a-later-one-of-no-boundary": ([{"ruling": "Sample.", "ruling_class": _STOPS}], {"ruling": "Sample.", "ruling_class": _STOPS}),
    "values-the-step-would-not-take": (
        [{"ruling": "Sample.", "ruling_class": "sample-class", "boundary": ["sample", 2]}],
        {"ruling": "Sample.", "ruling_class": "sample-class", "boundary": ["sample", 2]},
    ),
}


@pytest.mark.parametrize("case", list(_SEVERAL))
def test_which_ruling_the_entry_holds(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    _change_a_pinned_input(pinned, 61)
    _recorded(pinned)
    added, held = _SEVERAL[case]
    for second, fields in enumerate(added):
        _by_hand(pinned, json.dumps({**_RULING_BY_HAND, "written_at": f"2026-01-02T03:04:{second:02d}Z", **fields}) + "\n")
    launch = _launches(pinned)
    # One pin break consumes them all, with one entry in each copy.
    assert (launch["reason"], launch["consumed"]) == ("pin-break", [_digest(entry) for entry in _entries(_log(pinned))])
    assert len(launch["consumed"]) == len(added) + 1
    for path in _histories(pinned):
        _, entry = _entries(path)
        assert (entry["class"], {key: entry[key] for key in _HELD if key in entry}) == ("ruling", held)


def test_ruling_on_an_unfinished_segment(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    # A launch stopped before its last write leaves its segment's record without its launch entry.
    assert _entries(_segment_file(pinned))[-1]["entry"] == "launch"
    _cut_last_line(_segment_file(pinned))
    _change_a_pinned_input(pinned, 61)
    ruling = _recorded(pinned)
    assert ruling["segment"] == pinned.segment
    launch = _launches(pinned)
    assert launch["segment"] != pinned.segment and launch["consumed"] == [_digest(ruling)]
    assert all(pin["segment"] == launch["segment"] for pin in _pins(pinned))
    segments = [pinned.segment, launch["segment"]]
    for path in _histories(pinned):
        assert [(entry["class"], entry["segment"]) for entry in _entries(path)] == [("launch", segment) for segment in segments]


# ---------------------------------------------------------------------------
# The sample line and the skill
# ---------------------------------------------------------------------------


def test_the_kept_line_has_a_written_entrys_shape(launch_repository, tmp_path, monkeypatch):
    pinned = _Pinned(launch_repository, tmp_path)
    [kept] = [entry for entry in _entries(_SEEDED) if entry["entry"] == _KIND]
    written = _recorded(pinned, kept["answer"])
    assert {key: type(value) for key, value in kept.items()} == {key: type(value) for key, value in written.items()}
    # Beside what each call gives anew, the line is the one the step writes of that answer.
    own = ("segment", "session_id", "written_at")
    assert {key: value for key, value in kept.items() if key not in own} == {key: value for key, value in written.items() if key not in own}
    # It is in the form UCG writes a line in, and a launch takes it for a ruling that waits.
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", launch_base(pinned))
    _records()
    from lib import launch_steps, record_io

    assert record_io.encode_line(kept) in _SEEDED.read_bytes().splitlines(keepends=True)
    _log(pinned).write_bytes(record_io.encode_line(kept))
    assert [entry for entry, _ in launch_steps.pending_entries(Path(os.path.realpath(pinned.repo / ".git")))] == [kept]


def test_the_skill_gives_the_form_the_step_takes(launch_repository, tmp_path):
    text = (_SCRIPTS.parents[1] / "ucg-resolve" / "SKILL.md").read_text(encoding="utf-8")
    [section] = re.findall(r"^### [^\n]*`pin-break-ruling`\n(.*?)(?=^#)", text, re.MULTILINE | re.DOTALL)
    [form] = re.findall(r"^```\n(.*?)^```$", section, re.MULTILINE | re.DOTALL)
    first, second, third = form.splitlines()
    assert set(re.findall(r"`([a-z]+(?:-[a-z]+)+)`", section)) == {_KIND, _DEFECT, _STOPS}
    # What the skill says each class is, the refusal of another one says too.
    said = dict(re.findall(r"^- `([a-z-]+)`: (.*?)\.$", section, re.MULTILINE | re.DOTALL))
    assert list(said) == [_DEFECT, _STOPS] and all(f"`{name}`, {' '.join(what.split())}" in _TAKES for name, what in said.items())
    pinned = _Pinned(launch_repository, tmp_path)
    filled = {"class": _STOPS, "boundary": _FIRST, "ruling": "Sample words."}
    [answer] = {re.sub(r"<[^>]+>", "{}", form).format(*filled.values())}
    assert first.startswith("class: <") and second.startswith("boundary: <") and re.fullmatch(r"<[^>]+>", third)
    entry = _recorded(pinned, answer)
    assert (entry["ruling_class"], entry["boundary"], entry["ruling"]) == (_STOPS, _FIRST, "Sample words.\n")
