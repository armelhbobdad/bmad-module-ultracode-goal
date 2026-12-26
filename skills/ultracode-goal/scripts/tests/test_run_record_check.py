#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the run-record check of `preflight_check.py --assert-armed`, which every story start runs.

A launch writes the record of its run, and repeats in the run-history chain the
fields that say whose run it is. The assertion compares the two for the run the
session belongs to, and fails where the record is not the one the launch wrote.

- `test_changed_record_red`: each field the chain repeats changed in the record,
  each state in which the record does not read, a record that is gone, and a
  close in the step log that names the RED, each a RED at that start and at the
  one after; and the changed record of another open run, which is one line and
  no RED. `test_changed_record_twin`: with the comparison removed, the changed
  record passes. `test_changed_record_names_difference`: what the RED names, and
  its way out, taken.
- `test_what_is_no_change`: a record written another way, a run that ended, an
  older run of the session and a session told by its process.
- `test_the_lines_of_other_runs`: which other runs have a line, and that none
  turns the start RED. `test_a_launch_entry_with_an_id_no_record_is_kept_under`:
  the same two answers for an entry no record can be looked up for.
- `test_where_no_run_is_read`, `test_a_call_with_no_handoff_slot` and
  `test_a_repository_no_launch_pinned`: where the session belongs to no run, or
  no session is known.
- `test_a_chain_no_record_can_be_compared_with` and
  `test_a_run_the_chain_does_not_hold`: the other side of the comparison.
- `test_the_reason_stands_with_the_operators`: its place among the reasons.
- `test_a_start_with_a_value_no_record_can_hold`: the start is recorded whatever
  the run record holds. `test_a_field_one_of_the_two_does_not_hold` and
  `test_a_changed_record_that_does_not_read_either`: the words for both.
- `test_abort_then_retry_zero_reds`: sessions that each start a story and end with
  no word, under the driver that spawns another one after each, where the
  repository ignores the settings file a launch arms.
  `test_no_retry_over_a_settings_file_nothing_ignores`: where nothing ignores it,
  the driver spawns none after the first, and names that file.
- `test_every_refused_record_is_told`, `test_a_record_nested_too_deep_on_every_stack`,
  `test_the_session_and_its_run`,
  `test_a_session_whose_only_record_is_lost` and `test_no_read_waits_on_a_pipe`:
  the two functions of `lib/ucg_records.py` the check is made of, against the
  ones every other reader of a run record asks.

Each launch and story start is a call of a stand-in session through the guard
the launch armed, by the helpers of `launched_run.py`; the records of more runs
than one session launches are written by `run_history.py`. What the check adds
to the kernel is read inside the tests alone. Every name, key and value is
invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import shlex
import sys
from pathlib import Path

import pytest

import run_history
import summary_records
from launched_run import _FIRST, _SCRIPTS, _SECOND, _git_helper, _key_dropped, _Pinned, _printed, _records, _run_ends
from test_broken_state import _common, _elsewhere, _is_a_pipe
from test_pin_break import _histories
from test_pin_check import _ESCALATE_FIRST, _NESTED, _SETTINGS, _change, _passes, _Seen, _start, _twin
from test_rearm import _eight_x_command
from test_resolve_write import _by_hand, _write
from test_saved_approvals import _start_entry, _story_start

# The kind of the RED, its check among those of the manifest, and an id of that kind.
_KIND = "changed-run-record"
_CHECK = "run_record"
_RED_ID = f"{_KIND}:_bmad-output/implementation-artifacts/{_FIRST}.md:0123456789ab"
_ANOTHER, _THIRD_SESSION, _NEW = "another-sample-session", "third-sample-session", "new-sample-session"
_WAY_OUT = (
    "A changed run record reads as a lost one, and its way out is that of a lost one: close this Claude Code session, then "
    "launch a run from a new one"
)
_NOTHING_HERE = "It turns nothing RED here, since any story start of that run itself raises it"
_PUT_BACK = "put its lines back as UCG wrote them, outside the session"
# The fields a launch entry repeats, named here and not taken from the table the check reads, in the order it tells them.
_FIELDS = ("run_id", "segment", "epic", "session_id", "pid", "start_time", "checkout", "mode", "gate_profile", "written_at")
# The line of preflight_check.py that compares, and what a twin holds in its place.
_THE_COMPARISON = ("fault = ucg_records.record_fault(call.common_dir, launched)", "fault = None")


def _run(pinned: _Pinned, **changed) -> dict:
    """The run record a launch in a session of its own printed."""
    [run] = _runs(pinned, changed)
    return run


def _runs(pinned: _Pinned, *launches: dict) -> list[dict]:
    """The run record each of `launches` printed, made one after the other in one process, so that none closed another's."""
    return [printed["run"] for printed in _printed(pinned.launched(*(pinned.call(**changed) for changed in launches)).done.stdout)]


def _record(pinned: _Pinned, run: dict) -> Path:
    return pinned.runs / f"{run['run_id']}.json"


def _rewrite(pinned: _Pinned, run: dict, **fields) -> None:
    """The record of `run` with `fields` in the place of its own."""
    _record(pinned, run).write_text(json.dumps({**run, **fields}), encoding="utf-8")


def _another_value(field: str, value: object) -> object:
    """A value a run could hold under `field`, that is not `value`."""
    others = {
        "written_at": "2026-01-02T03:04:05Z",
        "mode": "headless",
        "segment": "seg-20260101T000000Z",
        "epic": "62",
        "checkout": "/sample/other-checkout",
        "gate_profile": "production",
    }
    return value + 1 if isinstance(value, int) else others.get(field, f"sample-{value}")


def _checked(seen: _Seen) -> dict:
    """What the run-record check read."""
    assert _CHECK in seen.out["checks"], "the manifest holds no check of the run record"
    return seen.out["checks"][_CHECK]


def _told(seen: _Seen) -> list[str]:
    """The reasons of the run-record check."""
    return [reason for reason in seen.out["reasons"] if reason.startswith(f"{_KIND}: ")]


def _difference(field: str, launched: object, recorded: object) -> dict:
    """One difference, each value as JSON text; a field one of the two does not hold is None there."""
    shown = [None if value is None else json.dumps(value) for value in (launched, recorded)]
    return {"field": field, "launched": shown[0], "recorded": shown[1]}


def _check_of(pinned: _Pinned, run: dict | None, **changed) -> dict:
    """The whole check of a start in `run`, or in no run, that found nothing, with `changed` in place."""
    named = (None, None) if run is None else (run["run_id"], str(_record(pinned, run)))
    held = {"kind": _KIND, "asked": True, "run_id": named[0], "path": named[1], "differences": [], "unread": None, "others": [], "ok": True}
    return {**held, **changed}


def _is_red(seen: _Seen, pinned: _Pinned, run: dict, named: bool = True, **changed) -> str:
    """The check that the start `seen` is RED for the record of `run` alone, read as `changed` says, and that its entry names
    that run, or none where `named` is false; its reason."""
    assert _checked(seen) == _check_of(pinned, run, ok=False, **changed)
    assert (seen.code, seen.out["armed"], seen.failing) == (1, False, [_CHECK]), seen.out["reasons"]
    assert seen.out["reasons"] == _told(seen) and len(_told(seen)) == 1, seen.out["reasons"]
    assert _start_entry(pinned)["reds"] == [{"check": _CHECK, "inputs": _checked(seen)}]
    assert _start_entry(pinned)["run_id"] == (run["run_id"] if named else None)
    # The manifest holds it all: stderr is for a start that is stopped or cannot be recorded.
    assert seen.err == "", seen.err
    return _told(seen)[0]


@pytest.fixture
def pinned(launch_repository, tmp_path, monkeypatch) -> _Pinned:
    # What a test reads or writes in this process lies where the launch put it.
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(launch_repository.state_base))
    return _Pinned(launch_repository, tmp_path)


@pytest.fixture
def preflight():
    """`preflight_check.py`, loaded as a module."""
    _records()
    spec = importlib.util.spec_from_file_location("ucg_preflight_of_the_run_record", _SCRIPTS / "preflight_check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------------------
# The RED
# ---------------------------------------------------------------------------


def _without(run: dict, name: str) -> str:
    return json.dumps({key: value for key, value in run.items() if key != name})


# Each state in which a record is not the one its launch wrote though no field it repeats is seen to differ: what stands
# in its place (None for nothing, Path for a folder), and the words for it.
_STATES = {
    "gone": (lambda run: None, "it is gone"),
    "a-folder-in-its-place": (lambda run: Path, "it is no regular file"),
    "empty": (lambda run: "", "it holds no JSON UCG reads"),
    "cut-short": (lambda run: json.dumps(run)[:-1], "it holds no JSON UCG reads"),
    "no-utf-8": (lambda run: json.dumps(run).encode("utf-8") + b"\xff", "it is no UTF-8 text"),
    "nested-too-deep": (lambda run: _NESTED, "its JSON is nested too deep to read"),
    "no-json-object": (lambda run: json.dumps([run]), "it holds no JSON object"),
    "of-a-newer-schema": (lambda run: json.dumps(dict(run, schema=2)), "its schema, 2, is none this release reads"),
    "of-schema-zero": (lambda run: json.dumps(dict(run, schema=0)), "its schema, 0, is none this release reads"),
    "with-no-schema": (lambda run: _without(run, "schema"), "it is malformed: it holds no schema"),
    "whose-pid-is-no-whole-number": (lambda run: json.dumps(dict(run, pid=float(run["pid"]))), "it is malformed: its pid, {pid}.0, is no whole number"),
}
_CLOSED, _OTHER_RUN = "after-a-close-in-the-step-log-that-names-it", "of-another-open-run"


def _put(path: Path, content: object) -> None:
    """`content` in the place of the file at `path`: a folder for Path, nothing for None."""
    path.unlink()
    if content is Path:
        path.mkdir()
    elif content is not None:
        path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))


@pytest.mark.parametrize("case", [*(f"another-{field}" for field in _FIELDS), "several-fields-at-once", *_STATES, _CLOSED, _OTHER_RUN])
def test_changed_record_red(case, pinned):
    run, *others = _runs(pinned, {}, *([{"session_id": _ANOTHER}] if case == _OTHER_RUN else []))
    if case == _OTHER_RUN:
        # Another session launched after this one: its run is open, and this session's own record is as it was.
        [other] = others
        _rewrite(pinned, other, mode="headless")
        seen = _story_start(pinned)
        _passes(seen)
        [line] = _checked(seen)["others"]
        assert _checked(seen) == _check_of(pinned, run, others=[line]) and _start_entry(pinned)["reds"] == []
        assert other["run_id"] in line and str(_record(pinned, other)) in line and run["run_id"] not in line, line
        assert 'mode is "headless", and the launch wrote "attended"' in line and line.endswith(f". {_NOTHING_HERE}"), line
        # That run's own next story start raises it.
        _is_red(_story_start(pinned, session_id=_ANOTHER), pinned, other, differences=[_difference("mode", "attended", "headless")])
        return
    unread, fields = None, {}
    if case in _STATES:
        content, words = _STATES[case]
        _put(_record(pinned, run), content(run))
        unread = words.format(pid=run["pid"])
    else:
        # A record that says headless would have the guard refuse the attended step the last case ends with.
        named = {"several-fields-at-once": ("mode", "pid"), _CLOSED: ("written_at",)}.get(case, (case.removeprefix("another-"),))
        fields = {field: _another_value(field, run[field]) for field in named}
        _rewrite(pinned, run, **fields)
    # In the order of the table, whatever changed first.
    changed = {"unread": unread, "differences": [_difference(name, run[name], fields[name]) for name in _FIELDS if name in fields]}
    said = _is_red(_story_start(pinned), pinned, run, **changed)
    if case == _CLOSED:
        entry = {"schema": 1, "entry": "red-close", "red_id": _RED_ID, "session_id": "sample-session", "written_at": "2026-01-02T03:04:05Z"}
        _by_hand(pinned, json.dumps({**entry, "answer": f"red: {_RED_ID}\nSample ruling.\n", "records": []}) + "\n")
    # The start after it is RED still, for the same reason.
    assert _is_red(_story_start(pinned, story=_SECOND), pinned, run, **changed) == said
    if case == _CLOSED:
        _no_close_takes_it(pinned)


def _no_close_takes_it(pinned: _Pinned) -> None:
    """The check that the close the step log holds is one no reader takes, for what the table of RED kinds says of the
    kind, and that the step that writes a close refuses it."""
    _records()
    from lib import launch_steps, vocab

    assert vocab.RED_KINDS[_KIND] == {"overridable": False}
    assert launch_steps.red_overridable(_RED_ID) is False and launch_steps.red_closes(_common(pinned)) == {}
    with _key_dropped(vocab.RED_KINDS, _KIND):
        assert list(launch_steps.red_closes(_common(pinned))) == [_RED_ID]
    done = pinned.session(_write(pinned, f"red: {_RED_ID}\nSample ruling.\n", kind="red-close")).done
    assert done.returncode == 2 and "is an integrity RED, of a kind no close drops" in done.stderr, done.stderr


def test_changed_record_twin(pinned, tmp_path):
    run = _run(pinned)
    _passes(_start(pinned))
    _rewrite(pinned, run, mode="headless")
    seen = _start(pinned, scripts=_twin(tmp_path, _THE_COMPARISON))
    _passes(seen)
    assert _checked(seen) == _check_of(pinned, run)
    # The copy with nothing changed raises the RED on the same record.
    unchanged = _start(pinned, scripts=_twin(tmp_path))
    _is_red(unchanged, pinned, run, differences=[_difference("mode", "attended", "headless")])


def test_changed_record_names_difference(pinned):
    run = _run(pinned)
    _rewrite(pinned, run, mode="headless", pid=run["pid"] + 1)
    differences = [_difference("pid", run["pid"], run["pid"] + 1), _difference("mode", "attended", "headless")]
    said = _is_red(_story_start(pinned), pinned, run, differences=differences)
    what = f'pid is {run["pid"] + 1}, and the launch wrote {run["pid"]}; mode is "headless", and the launch wrote "attended"'
    assert said == (
        f"{_KIND}: the record of the run {run['run_id']}, which this session belongs to, {_record(pinned, run)}, does not match what "
        f"its launch left in the run-history chain {pinned.chain_file}: {what}. {_WAY_OUT}. {_ESCALATE_FIRST}"
    )
    # The next start of the same session is RED for it too.
    assert _is_red(_story_start(pinned), pinned, run, differences=differences) == said
    # That session ended, and a new one launches: the launch closes the changed run as a changed one.
    after = _run(pinned, session_id=_NEW)
    assert _run_ends(pinned.chain()) == [(run["run_id"], "record-changed")]
    seen = _story_start(pinned, session_id=_NEW)
    _passes(seen)
    assert _checked(seen) == _check_of(pinned, after)
    assert (_start_entry(pinned)["run_id"], _start_entry(pinned)["reds"]) == (after["run_id"], [])


def test_the_fields_the_check_compares():
    assert _records().LAUNCH_FIELDS == _FIELDS


# What becomes of a record, and the reason the chain gives for the end of its run.
_ENDS = {
    "a-field-that-differs": (lambda run: json.dumps({**run, "mode": "headless"}), "record-changed"),
    "a-field-taken-away": (lambda run: _without(run, "epic"), "record-changed"),
    "gone": (lambda run: None, "record-lost"),
    "no-json": (lambda run: "{", "record-lost"),
    "a-field-that-differs-and-a-schema-that-does-not-read": (lambda run: json.dumps({**run, "mode": "headless", "schema": 2}), "record-lost"),
}


@pytest.mark.parametrize("where", ["in-the-same-process", "in-another-process"])
@pytest.mark.parametrize("case", list(_ENDS))
def test_a_new_launch_of_the_same_session_ends_the_run(case, where, pinned, tmp_path):
    """The launch is refused nothing: it writes a record of its own, and the chain says what became of the one before."""
    become, reason = _ENDS[case]
    if where == "in-another-process":
        run = _run(pinned)
        _put(_record(pinned, run), become(run))
        launched = _printed(pinned.launched(pinned.call()).done.stdout)
    else:
        # The text the record becomes is written by a script of the test's, in the middle of the one session.
        change = tmp_path / "sample_change.py"
        change.write_text(
            "import json, pathlib, sys\n[path] = pathlib.Path(sys.argv[1]).glob('*.json')\nrun = json.loads(path.read_text())\n"
            f"case = {case!r}\npath.unlink()\n"
            "held = {**run, 'mode': 'headless', 'schema': 2} if case.endswith('does-not-read') else {**run, 'mode': 'headless'}\n"
            "text = {'gone': None, 'no-json': '{', 'a-field-taken-away': json.dumps({k: v for k, v in run.items() if k != 'epic'})}\n"
            "text = text.get(case, json.dumps(held))\nif text is not None:\n    path.write_text(text)\n",
            encoding="utf-8",
        )
        changed = shlex.join([sys.executable, str(change), str(pinned.runs)])
        first, *launched = _printed(pinned.launched(pinned.call(), changed, pinned.call()).done.stdout)
        run = first["run"]
    [printed] = launched
    assert printed["closed"] == [{"run_id": run["run_id"], "reason": reason}]
    assert _run_ends(pinned.chain()) == [(run["run_id"], reason)]
    seen = _story_start(pinned)
    _passes(seen)
    assert _checked(seen) == _check_of(pinned, printed["run"]) and _start_entry(pinned)["run_id"] == printed["run"]["run_id"]


def test_the_entry_names_the_changed_run_and_no_older_one(pinned):
    """The story the changed run started before is told of too, by what its launch entry holds."""
    _run(pinned)
    latest = _run(pinned)
    _passes(_story_start(pinned))
    _rewrite(pinned, latest, mode="headless")
    _is_red(_story_start(pinned, story=_SECOND), pinned, latest, differences=[_difference("mode", "attended", "headless")])
    assert _start_entry(pinned)["story_outcome"]["story"] == _FIRST


def _with_neither(pinned: _Pinned, run: dict) -> None:
    """The record of `run` gone, and its launch entry taken out of the chain."""
    _record(pinned, run).unlink()
    left = [entry for entry in pinned.chain() if entry["run_id"] != run["run_id"]]
    pinned.chain_file.write_text("".join(json.dumps(entry) + "\n" for entry in left), encoding="utf-8")


_BOTH_GONE = "it is gone, and so is its launch entry in the chain, though a story start of this session names that run"


@pytest.mark.parametrize("beside", ["alone", "beside-a-run-of-another-session"])
def test_a_run_whose_record_and_launch_entry_are_gone(beside, pinned):
    """The story starts of the session name the run still."""
    run = _run(pinned)
    _passes(_story_start(pinned))
    if beside != "alone":
        _run(pinned, session_id=_ANOTHER)
    _with_neither(pinned, run)
    said = _is_red(_story_start(pinned, story=_SECOND), pinned, run, named=False, unread=_BOTH_GONE)
    assert f"{_BOTH_GONE}. {_WAY_OUT}. " in said, said
    # The entry of that start names no run, and the start after it is RED for the same one.
    assert _is_red(_story_start(pinned, story=_SECOND), pinned, run, named=False, unread=_BOTH_GONE) == said
    after = _run(pinned, session_id=_NEW)
    seen = _story_start(pinned, session_id=_NEW)
    _passes(seen)
    assert _checked(seen) == _check_of(pinned, after)


def test_a_run_whose_records_are_gone_told_by_its_process(pinned, tmp_path):
    """After `/clear` the call has another id, and the start before it names the process of both."""
    gone = tmp_path / "sample_gone.py"
    gone.write_text("import pathlib, sys\nfor path in pathlib.Path(sys.argv[1]).glob('*.json'):\n    path.unlink()\npathlib.Path(sys.argv[2]).unlink()\n", encoding="utf-8")
    named = ["--project-root", str(pinned.repo), "--impl-artifacts", "{project-root}/_bmad-output/implementation-artifacts"]
    words = [str(pinned.script.with_name("preflight_check.py")), *named, "--assert-armed", "--story"]
    remove = shlex.join([sys.executable, str(gone), str(pinned.runs), str(pinned.chain_file)])
    done = pinned.session(pinned.call(), pinned.call([*words, _FIRST]), remove, pinned.call([*words, _SECOND], session_id=_NEW)).done
    launched, first, manifest = _printed(done.stdout)
    assert first["armed"] is True, first["reasons"]
    _is_red(_Seen(done.returncode, manifest, ""), pinned, launched["run"], named=False, unread=_BOTH_GONE)


@pytest.mark.parametrize("left", ["the-record", "the-launch-entry"])
def test_a_story_start_that_names_a_run_of_another_session(left, pinned):
    """A run one of the two still tells of is no lost one: the entry stands for what that one says."""
    run = _run(pinned)
    _passes(_story_start(pinned))
    if left == "the-record":
        # A session that belongs to none, since the entry names another session and another process.
        [entry] = pinned.chain()
        pinned.chain_file.write_text(json.dumps({**entry, "session_id": _ANOTHER, "pid": 4243, "start_time": 7002}) + "\n", encoding="utf-8")
        seen = _story_start(pinned)
        assert _checked(seen)["ok"] is True and _checked(seen)["run_id"] is None, _checked(seen)
        return
    _record(pinned, run).unlink()
    _is_red(_story_start(pinned), pinned, run, unread="it is gone")


@pytest.mark.parametrize("how", ["moved", "copied"])
def test_a_folder_in_another_place_is_told_by_the_pin_alone(how, pinned):
    _run(pinned)
    there = _elsewhere(pinned, how)
    seen = _start(there, "--no-start")
    assert _checked(seen) == _check_of(there, None, asked=False), _checked(seen)
    assert "damaged_pin" in seen.failing and _CHECK not in seen.failing, seen.failing
    # A start there cannot be recorded, and the reasons it prints say nothing of a run either.
    said = _start(there).err
    assert "damaged-pin" in said and _KIND not in said, said


# ---------------------------------------------------------------------------
# No RED
# ---------------------------------------------------------------------------


def _as_the_launch_wrote_it(pinned: _Pinned) -> dict:
    return _run(pinned)


def _written_another_way(pinned: _Pinned) -> dict:
    run = _run(pinned)
    text = json.dumps(dict(sorted(run.items(), reverse=True)), indent=4) + "\n\n"
    assert text != _record(pinned, run).read_text(encoding="utf-8") and json.loads(text) == run
    _record(pinned, run).write_text(text, encoding="utf-8")
    return run


def _another_field_changed(pinned: _Pinned) -> dict:
    """The launch entry repeats no version of Claude Code, so nothing says what the launch wrote there."""
    run = _run(pinned)
    assert "claude_code_version" not in _FIELDS and run["claude_code_version"] != "9.9.9"
    _rewrite(pinned, run, claude_code_version="9.9.9")
    return run


def _changed_alike(pinned: _Pinned) -> dict:
    """The check compares the two with each other, and with nothing else."""
    run = _run(pinned)
    [entry] = pinned.chain()
    _rewrite(pinned, run, mode="headless")
    pinned.chain_file.write_text(json.dumps({**entry, "mode": "headless"}) + "\n", encoding="utf-8")
    return run


def _after_its_end(pinned: _Pinned) -> dict:
    run = _run(pinned)
    pinned.launched(pinned.call([str(pinned.script), "--end"]))
    assert _run_ends_named(pinned) == [run["run_id"]]
    return run


def _after_an_older_run_that_changed(pinned: _Pinned) -> dict:
    """The same session launched twice; the record of its first run changed, and that run has ended."""
    older, latest = _run(pinned), _run(pinned)
    _rewrite(pinned, older, mode="headless")
    assert _run_ends_named(pinned) == [older["run_id"]]
    return latest


def _run_ends_named(pinned: _Pinned) -> list[str]:
    return [entry["run_id"] for entry in pinned.chain() if entry["entry"] == "run-end"]


_UNCHANGED = {
    "as-the-launch-wrote-it": _as_the_launch_wrote_it,
    "written-with-another-key-order-and-spacing": _written_another_way,
    "changed-in-a-field-the-launch-entry-does-not-repeat": _another_field_changed,
    "changed-alike-in-the-record-and-in-the-chain": _changed_alike,
    "of-a-run-that-ended": _after_its_end,
    "beside-an-older-run-of-the-session-that-changed": _after_an_older_run_that_changed,
}


@pytest.mark.parametrize("case", list(_UNCHANGED))
def test_what_is_no_change(case, pinned):
    run = _UNCHANGED[case](pinned)
    seen = _story_start(pinned)
    _passes(seen)
    assert _checked(seen) == _check_of(pinned, run) and seen.err == ""
    assert (_start_entry(pinned)["run_id"], _start_entry(pinned)["reds"]) == (run["run_id"], [])


@pytest.mark.parametrize("ended", [False, True], ids=["open", "ended"])
def test_a_changed_record_of_a_run_that_ended_or_not(ended, pinned):
    """An ended run is still the one its session belongs to, so its changed record is a RED there as an open one's is."""
    run = _run(pinned)
    if ended:
        pinned.launched(pinned.call([str(pinned.script), "--end"]))
    assert _run_ends_named(pinned) == ([run["run_id"]] if ended else [])
    _rewrite(pinned, run, mode="headless")
    _is_red(_story_start(pinned), pinned, run, differences=[_difference("mode", "attended", "headless")])


@pytest.mark.parametrize("changed", [False, True], ids=["as-the-launch-wrote-it", "changed"])
def test_a_session_told_by_its_process(changed, pinned):
    """After `/clear` a session has another id and the same process."""
    # The session's PATH holds no sed: bash alone changes the one record.
    rewrite = '''record=$(<"$file"); printf '%s\\n' "${record/\\"attended\\"/\\"headless\\"}" > "$file"'''
    edit = f"for file in '{pinned.runs}'/*.json; do {rewrite}; done" if changed else "true"
    named = ["--project-root", str(pinned.repo), "--impl-artifacts", "{project-root}/_bmad-output/implementation-artifacts"]
    words = [str(pinned.script.with_name("preflight_check.py")), *named, "--assert-armed", "--story", _FIRST]
    done = pinned.session(pinned.call(session_id="sample-session-before-clear"), edit, pinned.call(words)).done
    assert len(_printed(done.stdout)) == 2, done.stderr
    launched, manifest = _printed(done.stdout)
    seen, run = _Seen(done.returncode, manifest, done.stderr), launched["run"]
    if changed:
        _is_red(seen, pinned, run, differences=[_difference("mode", "attended", "headless")])
    else:
        _passes(seen)
        assert _checked(seen) == _check_of(pinned, run)


# ---------------------------------------------------------------------------
# The other runs
# ---------------------------------------------------------------------------


def _line_of(pinned: _Pinned, run: dict, what: str) -> str:
    """The whole line of another open run whose record is not the one its launch wrote."""
    return (
        f"the record of the run {run['run_id']}, another open run, {_record(pinned, run)}, does not match what its launch left in the "
        f"run-history chain: {what}. {_NOTHING_HERE}"
    )


_HEADLESS = 'mode is "headless", and the launch wrote "attended"'


@pytest.mark.parametrize("case", ["one-changed", "one-gone", "two-of-them", "one-that-ended", "none-changed", "beside-a-changed-one-of-its-own"])
def test_the_lines_of_other_runs(case, pinned):
    run = _run(pinned)
    # The runs of other sessions, written as a launch writes them, each open unless the case ends it.
    written = run_history.Runs(pinned.tmp_path, pinned.repo)
    other = written.launch("2026-01-02T00:00:00Z", session=_ANOTHER, process=(4243, 7002))
    third = written.launch("2026-01-03T00:00:00Z", session=_THIRD_SESSION, process=(4244, 7003), epic="62")
    lines, changed = [], {}
    if case == "one-gone":
        _record(pinned, other).unlink()
        lines = [_line_of(pinned, other, "it is gone")]
    elif case != "none-changed":
        _rewrite(pinned, other, mode="headless")
        lines = [_line_of(pinned, other, _HEADLESS)]
    if case == "two-of-them":
        _rewrite(pinned, third, start_time=7004)
        lines.append(_line_of(pinned, third, "start_time is 7004, and the launch wrote 7003"))
    if case == "one-that-ended":
        written.end(other)
        lines = []
    if case == "beside-a-changed-one-of-its-own":
        _rewrite(pinned, run, mode="headless")
        changed = {"differences": [_difference("mode", "attended", "headless")]}
    seen = _story_start(pinned)
    if changed:
        said = _is_red(seen, pinned, run, others=lines, **changed)
        assert other["run_id"] not in said, said
    else:
        _passes(seen)
        assert _checked(seen) == _check_of(pinned, run, others=lines)


def test_an_older_open_run_of_the_session_has_a_line(pinned):
    """A session that launches twice while its process lives leaves its first run open."""
    done = pinned.launched(pinned.call(), pinned.call()).done
    older, latest = (printed["run"] for printed in _printed(done.stdout))
    assert _run_ends_named(pinned) == []
    _rewrite(pinned, older, mode="headless")
    seen = _story_start(pinned)
    _passes(seen)
    assert _checked(seen) == _check_of(pinned, latest, others=[_line_of(pinned, older, _HEADLESS)])


@pytest.mark.parametrize("whose", ["of-this-session", "of-another-session"])
@pytest.mark.parametrize(
    "run_id",
    ["../sample", "sample\nrun", 7, None, ["sample"], {"sample": 1}],
    ids=["a-path", "a-line-break", "a-number", "none", "a-list", "an-object"],
)
def test_a_launch_entry_with_an_id_no_record_is_kept_under(run_id, whose, pinned):
    """No launch writes one. The start is answered whatever stands there, and told on one line."""
    run, words = _run(pinned), "its launch entry names no run a record is kept for"
    [entry] = pinned.chain()
    odd = {**entry, "run_id": run_id}
    if whose == "of-this-session":
        pinned.chain_file.write_text(json.dumps(odd) + "\n", encoding="utf-8")
        seen = _story_start(pinned)
        unread = f"{pinned.chain_file}: {words}; {_PUT_BACK}"
        assert (seen.code, seen.failing, _checked(seen)) == (1, [_CHECK], _check_of(pinned, None, unread=unread, ok=False))
        [said] = _told(seen)
        assert f" cannot be told: {unread}. Then make the same call again. " in said and "\n" not in said, said
        return
    odd.update(session_id=_ANOTHER, pid=4243, start_time=7002)
    pinned.chain_file.write_text(json.dumps(entry) + "\n" + json.dumps(odd) + "\n", encoding="utf-8")
    seen = _story_start(pinned)
    _passes(seen)
    line = f"the record of the run {json.dumps(run_id)}, another open run, does not match what its launch left in the run-history chain: {words}. {_NOTHING_HERE}"
    assert _checked(seen) == _check_of(pinned, run, others=[line])


@pytest.mark.parametrize("odd", [["sample"], {"sample": 1}], ids=["a-list", "an-object"])
def test_the_end_of_a_run_with_an_odd_id_ends_no_other(odd, pinned):
    _records()
    import run_launch

    launch, other = {"entry": "run-launch", "run_id": "epic-61-20260101T000000Z"}, {"entry": "run-launch", "run_id": odd}
    assert run_launch._open_runs([launch, other, {"entry": "run-end", "run_id": odd}]) == [launch]


# ---------------------------------------------------------------------------
# No run, no session, no pin
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("beside", ["no-run", "another-run", "another-run-that-changed"])
def test_where_no_run_is_read(beside, pinned):
    lines = []
    if beside != "no-run":
        other = _run(pinned, session_id=_ANOTHER)
        if beside == "another-run-that-changed":
            _rewrite(pinned, other, mode="headless")
            lines = [_line_of(pinned, other, _HEADLESS)]
    seen = _story_start(pinned)
    _passes(seen)
    assert _checked(seen) == _check_of(pinned, None, others=lines)
    assert _start_entry(pinned)["run_id"] is None


def test_a_call_with_no_handoff_slot(pinned):
    run = _run(pinned)
    _rewrite(pinned, run, mode="headless")
    named = ["--project-root", str(pinned.repo), "--impl-artifacts", str(pinned.repo / "_bmad-output")]
    # No guard before the call, so nothing says which session makes it.
    done = pinned.session(pinned.command([str(pinned.script.with_name("preflight_check.py")), *named, "--assert-armed", "--story", _FIRST])).done
    seen = _Seen(done.returncode, json.loads(done.stdout), done.stderr)
    assert _checked(seen) == _check_of(pinned, None, asked=False)
    # What keeps the call from being armed is the slot, and it alone.
    [said] = seen.out["reasons"]
    assert (seen.code, seen.out["armed"], seen.failing) == (1, False, []) and "found no fresh handoff slot" in said, said


def test_a_repository_no_launch_pinned(launch_repository):
    done = launch_repository.run(args=("--assert-armed", "--story", _FIRST))
    nothing = {"kind": _KIND, "asked": False, "run_id": None, "path": None, "differences": [], "unread": None, "others": [], "ok": True}
    assert json.loads(done.stdout)["checks"][_CHECK] == nothing


# ---------------------------------------------------------------------------
# The chain
# ---------------------------------------------------------------------------


def _a_line_cut_short(pinned: _Pinned) -> None:
    """A line cut short before the last whole entry: one after it is what a write that failed leaves."""
    pinned.chain_file.write_bytes(b'{"entry": "sample\n' + pinned.chain_file.read_bytes())


def _a_folder(pinned: _Pinned) -> None:
    pinned.chain_file.unlink()
    pinned.chain_file.mkdir()


def _a_link_to_nothing(pinned: _Pinned) -> None:
    """Whatever opens it finds no file, as where no run was ever launched."""
    pinned.chain_file.unlink()
    pinned.chain_file.symlink_to(pinned.chain_file.with_name("sample-chain.jsonl"))


def _of_a_newer_schema(pinned: _Pinned) -> None:
    with open(pinned.chain_file, "a", encoding="utf-8") as chain:
        chain.write(json.dumps({"schema": 2, "entry": "sample-entry"}) + "\n")


# Each chain that does not read: the change, and what the reason says of it and of the way out.
_CHAINS = {
    "a-line-that-is-no-entry": (_a_line_cut_short, f"; {_PUT_BACK}"),
    "a-folder-in-its-place": (_a_folder, f": it is no regular file; move it aside and {_PUT_BACK}"),
    "a-link-to-nothing-in-its-place": (_a_link_to_nothing, f": it is no regular file; move it aside and {_PUT_BACK}"),
    "an-entry-of-a-newer-release": (_of_a_newer_schema, "newer"),
}


@pytest.mark.parametrize("case", list(_CHAINS))
def test_a_chain_no_record_can_be_compared_with(case, pinned):
    _run(pinned)
    change, words = _CHAINS[case]
    change(pinned)
    seen = _story_start(pinned)
    unread = _checked(seen)["unread"]
    assert unread.startswith(str(pinned.chain_file)) and words in unread, unread
    assert _checked(seen) == _check_of(pinned, None, unread=unread, ok=False)
    assert (seen.code, seen.out["armed"], seen.failing) == (1, False, [_CHECK])
    assert seen.out["reasons"] == [
        f"{_KIND}: whether the record of this session's run is the one its launch wrote cannot be told: {unread}. Then make the same "
        f"call again. {_ESCALATE_FIRST}"
    ]
    # No way out of a lost record is named: the record may be as it was.
    assert _WAY_OUT not in seen.out["reasons"][0]


def test_a_chain_put_back_clears_it(pinned):
    run = _run(pinned)
    held = pinned.chain_file.read_bytes()
    _a_line_cut_short(pinned)
    assert _checked(_story_start(pinned))["ok"] is False
    pinned.chain_file.write_bytes(held)
    seen = _story_start(pinned)
    _passes(seen)
    assert _checked(seen) == _check_of(pinned, run)


@pytest.mark.parametrize("left", ["no-chain", "a-chain-of-another-run"])
def test_a_run_the_chain_does_not_hold(left, pinned):
    """The record names this session, and no launch entry says what its launch wrote."""
    run = _run(pinned)
    if left == "no-chain":
        pinned.chain_file.unlink()
    else:
        entry = dict(pinned.chain()[0], run_id="epic-61-20260101T000000Z", session_id=_ANOTHER, pid=4243, start_time=7002)
        pinned.chain_file.write_text(json.dumps({**entry, "entry": "run-end"}) + "\n", encoding="utf-8")
    words = "the chain holds no launch entry of that run"
    said = _is_red(_story_start(pinned), pinned, run, unread=words)
    assert f"in the run-history chain {pinned.chain_file}: {words}. {_WAY_OUT}. " in said, said
    # The way out of a lost record clears this one too.
    after = _run(pinned, session_id=_NEW)
    seen = _story_start(pinned, session_id=_NEW)
    _passes(seen)
    assert _checked(seen) == _check_of(pinned, after)


# ---------------------------------------------------------------------------
# The rest of a start
# ---------------------------------------------------------------------------


def test_the_reason_stands_with_the_operators(pinned):
    run = _run(pinned)
    _rewrite(pinned, run, mode="headless")
    _change(pinned, "teas-config")
    _git_helper().git(pinned.repo, "checkout", "-q", "main")
    settings = json.loads((pinned.repo / _SETTINGS).read_text(encoding="utf-8"))
    settings["hooks"]["Stop"][0]["hooks"][0]["command"] = _eight_x_command("budget_stop.py")
    (pinned.repo / _SETTINGS).write_text(json.dumps(settings), encoding="utf-8")
    seen = _story_start(pinned)
    assert seen.failing == ["branch", "hooks", "pin", _CHECK], seen.failing
    # After the pin's, before the hooks' form and what the run itself fixes.
    starts = [reason[:22] for reason in seen.out["reasons"]]
    assert starts == ["pin-mismatch: what the", f"{_KIND}: the"[:22], "UCG hook command is no", "branch 'main' is not a"], starts


def test_the_reason_stands_after_the_one_of_a_damaged_pin(pinned):
    """Each names its own way out: the one of the pin does not mend the record, nor the other way round."""
    run = _run(pinned)
    _rewrite(pinned, run, mode="headless")
    _histories(pinned)[1].unlink()
    seen = _story_start(pinned)
    starts = [reason.partition(":")[0] for reason in seen.out["reasons"]]
    assert starts == ["damaged-pin", _KIND] and seen.failing == ["damaged_pin", _CHECK], seen.out["reasons"]
    assert _checked(seen) == _check_of(pinned, run, ok=False, differences=[_difference("mode", "attended", "headless")])
    assert "broken-state ruling" in seen.out["reasons"][0] and _WAY_OUT in seen.out["reasons"][1]


# Texts no record UCG writes can hold, and no text file: each a value of the record's `mode`, as JSON writes it.
_VALUES = {
    "a-number-json-does-not-carry": "NaN",
    "a-lone-surrogate": '"\\ud800"',
    "a-very-large-number": "9" * 4000,
    "a-text-that-breaks-the-line": '"sample\\n\\u2028\\u001b[2J"',
    "an-object": '{"sample": ["\\u00e9", null]}',
}


@pytest.mark.parametrize("case", list(_VALUES))
def test_a_start_with_a_value_no_record_can_hold(case, pinned):
    run, text = _run(pinned), _VALUES[case]
    whole = json.dumps(run)
    assert whole.count('"mode": "attended"') == 1
    _record(pinned, run).write_text(whole.replace('"mode": "attended"', f'"mode": {text}'), encoding="utf-8")
    difference = {"field": "mode", "launched": '"attended"', "recorded": text}
    said = _is_red(_story_start(pinned), pinned, run, differences=[difference])
    assert f"mode is {text}, and the launch wrote " in said and said.isprintable() and said.isascii(), said


@pytest.mark.parametrize("which", ["of-the-record", "of-the-launch-entry"])
def test_a_field_one_of_the_two_does_not_hold(which, pinned):
    """A field that is not there is told as that, and not as a null."""
    run = _run(pinned)
    if which == "of-the-record":
        _record(pinned, run).write_text(_without(run, "mode"), encoding="utf-8")
        difference, words = _difference("mode", "attended", None), 'it holds no mode, and the launch wrote "attended"'
    else:
        [entry] = pinned.chain()
        pinned.chain_file.write_text(_without(entry, "mode") + "\n", encoding="utf-8")
        difference, words = _difference("mode", None, "attended"), 'mode is "attended", and its launch entry holds none'
    said = _is_red(_story_start(pinned), pinned, run, differences=[difference])
    assert f": {words}. {_WAY_OUT}. " in said, said


def test_a_changed_record_that_does_not_read_either(pinned):
    """What differs is told, and then what else is wrong with the record."""
    run = _run(pinned)
    _rewrite(pinned, run, mode="headless", schema=2)
    words = "its schema, 2, is none this release reads"
    said = _is_red(_story_start(pinned), pinned, run, differences=[_difference("mode", "attended", "headless")], unread=words)
    assert f": {_HEADLESS}; {words}. {_WAY_OUT}. " in said, said


# ---------------------------------------------------------------------------
# A session that ends with no word, and the driver's retry
# ---------------------------------------------------------------------------


# The settings file a launch arms, which a project ignores: it is this machine's own.
_ARMED = ".claude/settings.local.json"


def _driven_over_aborts(pinned: _Pinned, monkeypatch, left=None, *, ignored: bool = True) -> tuple[list[_Seen], list[str]]:
    """What each story start printed under `drive_epic.py`, the driver, itself, and the lines the driver printed: every
    session it spawns launches a headless run, starts the story the sprint file has next, and ends with no word. `left` is
    called on the repository as the first of them ends. The repository ignores the settings file a launch arms, unless
    `ignored` is false."""
    # The driver's git runs in this process: it reads the configuration of the sessions' home, which holds none, and not the
    # account's, whose own ignore file can name the settings file.
    for name in ("HOME", "XDG_CONFIG_HOME"):
        monkeypatch.setenv(name, str(pinned.fixture.home))
    git = _git_helper()
    if ignored:
        (pinned.repo / ".gitignore").write_text(f"{_ARMED}\n", encoding="utf-8")
        git.git(pinned.repo, "add", ".gitignore")
        git.git(pinned.repo, "commit", "-q", "-m", "Sample ignore file")
    assert git.run(pinned.repo, "check-ignore", "-q", _ARMED).returncode == (0 if ignored else 1)
    monkeypatch.syspath_prepend(str(_SCRIPTS))
    spec = importlib.util.spec_from_file_location("ucg_driver_over_aborts", _SCRIPTS / "drive_epic.py")
    driver = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(driver)
    artifacts = pinned.repo / "_bmad-output" / "implementation-artifacts"
    artifacts.mkdir(parents=True, exist_ok=True)
    (artifacts / "sprint-status.yaml").write_text(f"development_status:\n  epic-61: in-progress\n  {_FIRST}: ready-for-dev\n", encoding="utf-8")
    named = ["--project-root", str(pinned.repo), "--impl-artifacts", str(artifacts)]
    start = [str(pinned.script.with_name("preflight_check.py")), *named, "--assert-armed", "--story", _FIRST]
    seen: list[_Seen] = []
    said = io.StringIO()

    def spawn(command, cwd, timeout=None) -> int:
        session = {"session_id": f"sample-spawned-session-{len(seen)}"}
        launch = pinned.call(pinned.words(mode="headless"), **session)
        done = pinned.session(launch, f"{{ {pinned.call(start, **session)} || test $? = 1; }}").done
        launched, manifest = _printed(done.stdout)
        assert launched["run"]["mode"] == "headless" and "Traceback" not in done.stderr, done.stderr
        seen.append(_Seen(0 if manifest["armed"] else 1, manifest, done.stderr))
        if left is not None and len(seen) == 1:
            left(pinned)
        return 1

    monkeypatch.setattr(driver, "spawn", spawn)
    summary = driver.drive(epic="61", project_root=pinned.repo, impl_artifacts=artifacts, out=said)
    # Each retry is of the same story, over a tree nothing landed in, until the driver has none left.
    spawned = 1 + (driver.DEFAULT_MAX_ABORT_RETRIES if ignored else 0)
    assert (summary["stopped_because"], summary["driven"], len(seen)) == (driver.STOP_NO_TERMINAL, [_FIRST], spawned), said.getvalue()
    return seen, said.getvalue().splitlines()


def _main_moved(pinned: _Pinned) -> None:
    """A move of a protected branch that nothing explains, and that leaves the checkout as it was."""
    git = _git_helper().git
    another = git(pinned.repo, "commit-tree", "HEAD^{tree}", "-m", "Sample history written again").strip()
    git(pinned.repo, "branch", "-f", "main", another)


@pytest.mark.parametrize("case", ["the-session-gone-with-no-word", "seeded-a-protected-branch-moved-as-it-went"])
def test_abort_then_retry_zero_reds(case, pinned, monkeypatch):
    seen, _said = _driven_over_aborts(pinned, monkeypatch, _main_moved if case.startswith("seeded") else None)
    starts = [entry for entry in pinned.created() if entry["entry"] == "story-start"]
    # Each session left its start on record, in a run of its own, which the launch after it found gone.
    runs = [entry["run_id"] for entry in starts]
    assert [entry["story"] for entry in starts] == [_FIRST] * len(seen) and len(set(runs)) == len(seen) > 1
    assert _run_ends(pinned.chain()) == [(run_id, "session-gone") for run_id in runs[:-1]]

    def zero_reds(at: int) -> None:
        _passes(seen[at])
        assert starts[at]["reds"] == []

    zero_reds(0)
    for retry in range(1, len(seen)):
        if case.startswith("seeded"):
            with pytest.raises(AssertionError):
                zero_reds(retry)
            assert seen[retry].failing == [red["check"] for red in starts[retry]["reds"]] == ["branch_tips"]
        else:
            zero_reds(retry)


def test_no_retry_over_a_settings_file_nothing_ignores(pinned, monkeypatch):
    """The launch of the session itself wrote that file, and the driver takes it for work the session left in the tree."""
    seen, said = _driven_over_aborts(pinned, monkeypatch, ignored=False)
    _passes(seen[0])
    assert [line.partition("dirty: ")[2] for line in said if "dirty: " in line] == [f"?? {_ARMED}"], said
    [stopped] = [line for line in said if ": stopped: " in line]
    assert stopped.endswith("(not retried: the tree is not in a safe re-spawn state)"), stopped


# ---------------------------------------------------------------------------
# The two functions the check is made of
# ---------------------------------------------------------------------------


@pytest.fixture
def runs(tmp_path, monkeypatch) -> run_history.Runs:
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "state-base"))
    return run_history.Runs(tmp_path)


def _entry_of(runs: run_history.Runs, run: dict) -> dict:
    """The launch entry of `run`."""
    entries = [json.loads(line) for line in runs.chain_file.read_text(encoding="utf-8").splitlines()]
    [entry] = [entry for entry in entries if entry["entry"] == "run-launch" and entry["run_id"] == run["run_id"]]
    return entry


def _contents(run: dict) -> dict[str, object]:
    """Contents of a run record, by what each is: each field changed to a value of another kind, left out, and what is no
    record at all."""
    told: dict[str, object] = {name: content(run) for name, (content, _words) in _STATES.items()}
    others = {"null": "null", "true": "true", "an-empty-text": '""', "a-number": "61", "a-half": "0.5", "not-a-number": "NaN", "a-list": "[]", "text": '"sample"'}
    for field in run:
        told[f"no-{field}"] = _without(run, field)
        for name, value in others.items():
            pairs = ", ".join(f"{json.dumps(key)}: {value if key == field else json.dumps(held)}" for key, held in run.items())
            told[f"{field}-as-{name}"] = f"{{{pairs}}}"
    for depth in range(20, 4000, 97):
        told[f"nested-{depth}"] = json.dumps(run)[:-1] + ', "mode": ' + "[" * depth + "]" * depth + "}"
    told["a-mark-of-byte-order"] = "\ufeff" + json.dumps(run)
    told["a-number-too-long-to-read"] = json.dumps(run).replace(f'"pid": {run["pid"]}', f'"pid": {"9" * 5000}')
    told["as-written"] = json.dumps(run)
    return told


# A field neither the record nor its launch entry holds.
_LEFT_OUT = object()


def test_every_refused_record_is_told(runs):
    """Whether a record is the launch's is what launched_record answers, and each one it refuses has a word."""
    records = _records()
    run = runs.launch("2026-01-01T00:00:00Z")
    entry, refused, taken = _entry_of(runs, run), [], []
    for name, content in _contents(run).items():
        runs.rewrite(run, content)
        fault = records.record_fault(runs.common_dir, entry)
        (taken if records.launched_record(runs.common_dir, entry) is not None else refused).append(name)
        if name in taken:
            assert fault is None, (name, fault)
        else:
            assert fault is not None and (fault.differences or fault.unread) and fault.path == runs.record_file(run), name
            # Whatever the record holds, what is told of it goes into a record of UCG's and stands on one line.
            text = json.dumps([fault.differences, fault.unread], ensure_ascii=False)
            assert text.isprintable() and text.isascii(), (name, text[:200])
        path = runs.record_file(run)
        if path.is_dir():
            path.rmdir()
        path.write_text("{}", encoding="utf-8")
    # The sweep met both: a record as written, one changed where the entry repeats nothing, and every other.
    assert "as-written" in taken and "claude_code_version-as-null" in taken and "no-claude_code_version" in taken
    assert len(refused) > 60 and {*(f"no-{field}" for field in records.LAUNCH_FIELDS)} <= set(refused)


@pytest.mark.parametrize("mebibytes", [8, 64])
def test_a_record_nested_too_deep_on_every_stack(mebibytes, runs):
    """The word for it is the same whether Python's JSON reader could read the record there or not."""
    run = runs.launch("2026-01-01T00:00:00Z")
    entry = _entry_of(runs, run)
    for levels in (501, 100_000):
        runs.rewrite(run, "[" * levels + "]" * levels)
        fault = summary_records.on_a_stack_of(mebibytes, lambda: _records().record_fault(runs.common_dir, entry))
        assert fault == (runs.record_file(run), [], "its JSON is nested too deep to read"), levels
    runs.rewrite(run, "[" * 500 + "]" * 500)
    assert _records().record_fault(runs.common_dir, entry) == (runs.record_file(run), [], "it holds no JSON object")


@pytest.mark.parametrize(
    "field, value, words",
    [
        ("session_id", "", "it is malformed: its session_id is empty"),
        ("session_id", None, "it is malformed: its session_id, null, is no text"),
        ("pid", True, "it is malformed: its pid, true, is no whole number"),
        ("start_time", "7001", 'it is malformed: its start_time, "7001", is no whole number'),
        ("written_at", "2026-01-01T00:00:00", 'it is malformed: its written_at, "2026-01-01T00:00:00", is no time with a zone'),
        ("written_at", 61, "it is malformed: its written_at, 61, is no time with a zone"),
        ("epic", 61, "it is malformed: its epic, 61, is no text"),
        ("epic", _LEFT_OUT, "it is malformed: it holds no epic"),
    ],
    ids=[
        "an-empty-session-id",
        "a-null-session-id",
        "a-truth-value-for-a-pid",
        "a-text-for-a-start-time",
        "a-time-with-no-zone",
        "a-number-for-a-time",
        "a-number-for-an-epic",
        "no-epic",
    ],
)
def test_a_malformed_record_its_entry_repeats(field, value, words, runs):
    """The entry holds the same value, or none either, so no difference tells why the record is refused."""
    held = {} if value is _LEFT_OUT else {"session" if field == "session_id" else field: value}
    run = runs.launch("2026-01-01T00:00:00Z", **held)
    if value is _LEFT_OUT:
        runs.rewrite(run, _without(run, field))
        runs.chain_file.write_text(_without(_entry_of(runs, run), field) + "\n", encoding="utf-8")
    records = _records()
    assert records.launched_record(runs.common_dir, _entry_of(runs, run)) is None
    assert records.record_fault(runs.common_dir, _entry_of(runs, run)) == (runs.record_file(run), [], words)


def test_a_record_refused_for_a_reason_no_word_covers(runs, monkeypatch):
    """What launched_record refuses is a fault, whatever a later release makes it refuse."""
    records = _records()
    run = runs.launch("2026-01-01T00:00:00Z")
    assert records.record_fault(runs.common_dir, _entry_of(runs, run)) is None
    monkeypatch.setattr(records, "launched_record", lambda common_dir, entry: None)
    fault = records.record_fault(runs.common_dir, _entry_of(runs, run))
    assert fault == (runs.record_file(run), [], "it is none UCG takes for the record of that run")


@pytest.mark.parametrize("run_id", ["../sample", None, "", "sample\nrun"], ids=["a-path", "none", "empty", "a-line-break"])
def test_a_launch_entry_that_names_no_record(run_id, runs):
    records = _records()
    entry = {"schema": 1, "entry": "run-launch", "run_id": run_id, "session_id": "sample-session"}
    fault = records.record_fault(runs.common_dir, entry)
    assert fault == (None, [], "its launch entry names no run a record is kept for")
    assert records.launched_record(runs.common_dir, entry) is None


def test_a_record_closed_to_reads(runs):
    if os.geteuid() == 0:
        pytest.skip("the superuser reads a file whatever its mode is")
    run = runs.launch("2026-01-01T00:00:00Z")
    runs.record_file(run).chmod(0)
    fault = _records().record_fault(runs.common_dir, _entry_of(runs, run))
    assert fault == (runs.record_file(run), [], "it cannot be read (Permission denied)")


_ASKED = {
    "the-session-of-the-first": ("sample-session", None),
    "the-session-of-the-first-and-its-process": ("sample-session", (4242, 7001)),
    "the-session-that-launched-twice": (_ANOTHER, None),
    "the-process-that-launched-twice": ("a-sample-session-after-clear", (4243, 7002)),
    "a-session-in-the-process-of-another": ("sample-session", (4243, 7002)),
    "a-session-in-the-process-of-a-later-run-of-another": (_ANOTHER, (4244, 7003)),
    "a-process-id-used-again": ("a-sample-session-after-clear", (4243, 7999)),
    "the-session-the-chain-does-not-hold": (_THIRD_SESSION, None),
    "the-process-the-chain-does-not-hold": ("a-sample-session-after-clear", (4245, 7005)),
    "the-session-the-chain-does-not-hold-in-the-process-of-another": (_THIRD_SESSION, (4243, 7002)),
    "a-session-no-run-names": (_NEW, (4999, 7999)),
    "no-session-id": (None, (4242, 7001)),
    "neither": (None, None),
}


def _several_runs(runs: run_history.Runs) -> dict[str, dict]:
    """Runs of three sessions and three processes, one of which ended and one of which the chain does not hold."""
    made = {
        "first": runs.launch("2026-01-01T00:00:00Z"),
        "second": runs.launch("2026-01-02T00:00:00Z", session=_ANOTHER, process=(4243, 7002)),
        "third": runs.launch("2026-01-03T00:00:00Z", session=_ANOTHER, process=(4243, 7002), epic="62"),
        "ended": runs.launch("2026-01-04T00:00:00Z", process=(4244, 7003)),
    }
    runs.end(made["ended"])
    unlisted = {**made["first"], "run_id": "epic-61-20260105T000000Z", "written_at": "2026-01-05T00:00:00Z"}
    unlisted.update(session_id=_THIRD_SESSION, pid=4245, start_time=7005)
    _records().write_run_record(runs.common_dir, unlisted)
    return {**made, "unlisted": unlisted}


def _asked(runs: run_history.Runs, session: object, process: tuple[int, int] | None) -> tuple:
    """What session_run answers for the session `session` with the process `process`."""
    records = _records()
    chain = [json.loads(line) for line in runs.chain_file.read_text(encoding="utf-8").splitlines()]
    identity = None if process is None else records.Process(process[0], 1, "claude", process[1])
    return records.session_run(runs.common_dir, chain, run_history.hook_input(session), identity)


@pytest.mark.parametrize("case", list(_ASKED))
def test_the_session_and_its_run(case, runs):
    """With every record as its launch wrote it, the run the check reads is the one every other reader takes."""
    _several_runs(runs)
    session, process = _ASKED[case]
    run_id, launched = _asked(runs, session, process)
    assert run_id == runs.run_of(session, process)
    unlisted = "the-chain-does-not-hold" in case
    assert (run_id is None) == (case in ("a-process-id-used-again", "a-session-no-run-names", "neither"))
    assert (launched is None) == (run_id is None or unlisted) and (launched is None or launched["run_id"] == run_id)


def test_a_session_whose_only_record_is_lost(runs):
    """The launch entries say whose run it is, where run_of gives none for the lost record of the latest one."""
    made = _several_runs(runs)
    runs.rewrite(made["third"], dict(made["third"], mode="headless"))
    for session, process in ((_ANOTHER, None), ("a-sample-session-after-clear", (4243, 7002))):
        assert runs.run_of(session, process) is None
        assert _asked(runs, session, process)[0] == made["third"]["run_id"]
    runs.rewrite(made["second"], None)
    assert runs.run_of(_ANOTHER, None) is None and _asked(runs, _ANOTHER, None)[0] == made["third"]["run_id"]


def test_no_read_waits_on_a_pipe(pinned, preflight, monkeypatch):
    """The hooks open a run record and the chain as they are, so these are asked in a process no hook runs before."""
    run = _run(pinned)
    written = run_history.Runs(pinned.tmp_path, pinned.repo)
    other = written.launch("2026-01-02T00:00:00Z", session=_ANOTHER, process=(4243, 7002))
    records = _records()
    call = preflight._Call(_common(pinned), records.Handoff("sample-session", None, None), None)
    _is_a_pipe(_record(pinned, other))
    with summary_records.within(60):
        check = preflight._assert_run_record(pinned.repo, call)
    assert check == _check_of(pinned, run, others=[_line_of(pinned, other, "it is no regular file")])
    _is_a_pipe(_record(pinned, run))
    with summary_records.within(60):
        check = preflight._assert_run_record(pinned.repo, call)
    assert (check["ok"], check["unread"], len(check["others"])) == (False, "it is no regular file", 1)
    _is_a_pipe(pinned.chain_file)
    with summary_records.within(60):
        check = preflight._assert_run_record(pinned.repo, call)
    assert (check["ok"], check["others"]) == (False, []) and check["unread"].startswith(f"{pinned.chain_file}: it is no regular file"), check


@pytest.mark.parametrize("at", ["the-chain", "the-run-records"])
def test_an_error_of_the_system_ends_in_the_check(at, pinned, preflight, monkeypatch):
    _run(pinned)
    records = _records()
    call = preflight._Call(_common(pinned), records.Handoff(_NEW, None, None), None)

    def failing(*_args):
        raise PermissionError(13, "sample reason", "/sample/place")

    target = (preflight.launch_steps, "read_log") if at == "the-chain" else (records, "_run_ids")
    monkeypatch.setattr(*target, failing)
    check = preflight._assert_run_record(pinned.repo, call)
    words = "/sample/place cannot be read or written (sample reason); make it readable and writable for this account again"
    assert (check["asked"], check["run_id"], check["unread"], check["ok"]) == (True, None, words, False)
    [said] = preflight._run_record_reasons(call, check)
    assert said.startswith(f"{_KIND}: whether the record of this session's run ") and f": {words}. Then make the same call again. {_ESCALATE_FIRST}" in said


def test_each_check_that_decides_is_one_of_the_arming(preflight):
    """The run-record check decides whether the start is armed, after those before it, and the listing does not."""
    at = preflight._ARMING_CHECKS.index("pin")
    assert preflight._ARMING_CHECKS[at : at + 3] == ("pin", "damaged_pin", _CHECK) and "saved_approvals" not in preflight._ARMING_CHECKS
    assert preflight._CHANGED_RUN_RECORD == _KIND


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
