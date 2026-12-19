#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the run the Stop hook books a turn in, where the records of the runs or of the segment leave it open.

`test_budget_stop.py` holds the sessions an open run counts and the ones it
does not. Here the hook, started by the very command a segment launch armed,
meets a record that is lost, a run another session's launch closed, and a run
launched in another checkout than the one whose hooks UCG armed.

- `test_a_lost_run_record_is_said`: an open run of this session whose record is
  damaged, or whose folder cannot be listed, counts no turn and says so on
  stderr; a session no launch names says nothing.
- `test_no_segment_record_to_read_books_nothing`: where no segment record reads,
  or the state root cannot be placed, it books nothing and says so, and takes no
  folder and no ceiling from its environment or from the event's working folder.
- `test_a_run_in_another_checkout_books_nothing`: the count is kept in a folder of
  the checkout UCG armed, so a run of another checkout books nothing there and
  stderr names both. `_CHECKOUTS` holds the cases: the two are compared as the
  tops of their checkouts, never by a path that holds the other.
- `test_a_clear_after_a_resume_books_nothing`: the run's session counts after a
  resume, and after a `/clear` in the process that resumed it no longer.
- `test_a_run_another_launch_closed`: an end whose reason is `session-gone` is
  none for the session the run record names by its id, which was resumed in
  another process; every other end is one, the run's own after it too.

Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest
from test_budget_stop import (
    _AT,
    _OTHER_SESSION,
    _RUN_SESSION,
    _STORY,
    _booked,
    _run_records,
    _state_folder,
    launched,  # noqa: F401  (a fixture)
    processes,  # noqa: F401  (a fixture)
)

_ONE_TURN = {f".budget-{_STORY}.json": 1}


def _armed(launched, tmp_path: Path):  # noqa: F811
    """A launched repository whose recorded artifacts folder, `impl`, points at a story."""
    impl = _state_folder(tmp_path / "impl")
    repository = launched({"implementation_artifacts": str(impl), "max_turns_per_story": 25})
    repository.impl = impl
    return repository


@pytest.mark.parametrize("lost", ["a-damaged-record", "a-folder-that-cannot-be-listed"])
def test_a_lost_run_record_is_said(lost, launched, processes, tmp_path):  # noqa: F811
    if lost == "a-folder-that-cannot-be-listed" and os.geteuid() == 0:
        pytest.skip("root lists a folder that refuses it")
    repository, (own, other) = _armed(launched, tmp_path), processes
    run = repository.runs.launch(_AT[0], session=_RUN_SESSION, process=own)
    records = repository.runs.record_file(run).parent
    if lost == "a-damaged-record":
        repository.runs.rewrite(run, "{")
    else:
        records.chmod(0o300)
    try:
        # By the session's id, by its process, and for a session neither names.
        stops = [(_RUN_SESSION, other[0]), (_OTHER_SESSION, own[0]), (_OTHER_SESSION, other[0])]
        seen = [repository.stop_of(*stop) for stop in stops]
    finally:
        records.chmod(0o700)
    assert [(done.returncode, done.stdout) for done in seen] == [(0, b"")] * 3 and _booked(repository.impl) == {}
    said = [done.stderr.decode("utf-8") for done in seen]
    assert all(run["run_id"] in line and "is lost" in line and "this turn is not counted" in line for line in said[:2])
    assert said[2] == "" and "Traceback" not in "".join(said)
    # The control: the same Stop books its turn once the record reads.
    repository.runs.rewrite(run, run)
    assert repository.stop_of(_RUN_SESSION, other[0]).stderr == b"" and _booked(repository.impl) == _ONE_TURN


def _git(repository, *words: str) -> str:
    """git's own words on the launched repository, through the tests' git helper."""
    _run_records()  # which puts the tests' folder on the import path
    import ucg_git

    return ucg_git.git(repository.repo, *words)


@pytest.mark.parametrize("case", ["no-segment-record", "a-damaged-segment-record", "a-state-root-it-cannot-place"])
def test_no_segment_record_to_read_books_nothing(case, launched, processes, tmp_path):  # noqa: F811
    repository, (own, _other) = _armed(launched, tmp_path), processes
    repository.runs.launch(_AT[0], session=_RUN_SESSION, process=own)
    folders = {
        "recorded": repository.impl,
        "injected": _state_folder(tmp_path / "injected"),
        "under-cwd": _state_folder(repository.repo / "_bmad-output" / "implementation-artifacts"),
    }
    env = {"ULTRACODE_IMPL_ARTIFACTS": str(folders["injected"]), "ULTRACODE_MAX_TURNS": "1"}
    held, named = repository.segment_record.read_text(encoding="utf-8"), str(repository.runs.common_dir)
    pin = repository.runs.common_dir / "ucg" / "pin.json"
    pinned = pin.read_bytes()
    if case == "no-segment-record":
        repository.segment_record.unlink()
    elif case == "a-damaged-segment-record":
        repository.segment_record.write_text("sample\n" + held, encoding="utf-8")
    else:
        pin.unlink()  # which says where the state root is
        env["ULTRACODE_STATE_ROOT"] = named = "sample/relative"
    event = {"hook_event_name": "Stop", "session_id": _RUN_SESSION, "cwd": str(repository.repo)}
    for given in (env, {name: value for name, value in env.items() if name != "ULTRACODE_IMPL_ARTIFACTS"}):
        done = repository.stop(event, own[0], **given)
        assert (done.returncode, done.stdout) == (0, b"")
        assert {name: _booked(folder) for name, folder in folders.items() if _booked(folder)} == {}
        said = done.stderr.decode("utf-8")
        assert named in said and said.rstrip().endswith("this turn is not counted") and "Traceback" not in said
    # The control: the same Stop books its turn in the recorded folder once the record reads.
    repository.segment_record.write_text(held, encoding="utf-8")
    pin.write_bytes(pinned)
    assert repository.stop_of(_RUN_SESSION, own[0]).stderr == b"" and _booked(repository.impl) == _ONE_TURN


# Each case: what is armed, the checkout the run was launched in ("main", a linked worktree inside it, or none where the
# record names none), and whether its turn is booked in the armed checkout's folder.
_CHECKOUTS = {
    "a-run-in-a-worktree-on-the-main-checkouts-segment": ("main", "worktree", False),
    "the-main-checkouts-run-beside-it": ("main", "main", True),
    "the-main-checkouts-run-after-a-launch-in-the-worktree": ("a-launch-in-the-worktree", "main", False),
    "the-worktrees-run-after-that-launch": ("a-launch-in-the-worktree", "worktree", True),
    "the-main-checkouts-run-after-the-worktree-was-armed-again": ("a-re-arm-in-the-worktree", "main", True),
    "the-worktrees-run-after-that-re-arm": ("a-re-arm-in-the-worktree", "worktree", False),
    "the-main-checkouts-run-with-the-armed-worktree-gone": ("a-launch-in-a-worktree-gone-since", "main", False),
    "a-project-below-the-top-of-its-checkout": ("a-project-below-the-top", "main", True),
    "a-run-record-that-names-no-checkout": ("main", None, False),
    "a-segment-record-that-names-no-armed-checkout": ("no-checkout", "worktree", True),
}


def _arm_as(armed: str, repository, worktree: Path) -> None:
    """Bring the segment records to what `armed` names, through the entries a launch or a re-arm writes."""
    values = {"entry": "workflow-values", "workflow_values": {"implementation_artifacts": str(repository.impl)}}
    if armed.startswith("a-launch"):
        later = repository.segment_record.parents[1] / "seg-29980101T000000Z" / repository.segment_record.name
        later.parent.mkdir()
        repository.segment_record = later
        repository.record_entry({"entry": "interpreter", "armed_checkout": str(worktree), "skill_root": "/sample/skill"})
        repository.record_entry(values)
    elif armed == "a-re-arm-in-the-worktree":
        repository.record_entry({"entry": "re-arm", "armed_checkout": str(worktree), "skill_root": "/sample/skill"})
    elif armed == "a-project-below-the-top":
        (repository.repo / "sample-project").mkdir()
        repository.record_entry({"entry": "interpreter", "armed_checkout": str(repository.repo / "sample-project")})
        repository.record_entry(values)
    elif armed == "no-checkout":
        entries = [json.loads(line) for line in repository.segment_record.read_text(encoding="utf-8").splitlines()]
        assert any("armed_checkout" in entry for entry in entries)
        kept = [{name: value for name, value in entry.items() if name != "armed_checkout"} for entry in entries]
        repository.segment_record.write_text("".join(json.dumps(entry) + "\n" for entry in kept), encoding="utf-8")
    if armed.endswith("gone-since"):
        shutil.rmtree(worktree)


@pytest.mark.parametrize("case", list(_CHECKOUTS))
def test_a_run_in_another_checkout_books_nothing(case, launched, processes, tmp_path):  # noqa: F811
    repository, (own, _other) = _armed(launched, tmp_path), processes
    armed, launched_in, booked = _CHECKOUTS[case]
    worktree = Path(os.path.realpath(repository.repo)) / "sample-worktree"
    _git(repository, "worktree", "add", "-q", "--detach", str(worktree), "HEAD")
    checkout = worktree if launched_in == "worktree" else repository.runs.checkout
    run = repository.runs.launch(_AT[0], session=_RUN_SESSION, process=own, checkout=checkout)
    if launched_in is None:
        repository.runs.rewrite(run, {name: value for name, value in run.items() if name != "checkout"})
    _arm_as(armed, repository, worktree)
    done = repository.stop_of(_RUN_SESSION, own[0])
    assert (done.returncode, done.stdout) == (0, b"")
    assert _booked(repository.impl) == (_ONE_TURN if booked else {})
    said = done.stderr.decode("utf-8")
    if booked:
        assert said == ""
    else:
        assert run["run_id"] in said and "this turn is not counted" in said and "Traceback" not in said
        assert (str(worktree) if armed.startswith("a-launch") else repository.runs.checkout) in said
        assert launched_in is None or str(checkout) in said


def test_a_clear_after_a_resume_books_nothing(launched, processes, tmp_path):  # noqa: F811
    repository, (own, other) = _armed(launched, tmp_path), processes
    repository.runs.launch(_AT[0], session=_RUN_SESSION, process=own)
    for session in (_RUN_SESSION, "cleared-sample-session"):  # each in the process that resumed the first
        done = repository.stop_of(session, other[0])
        assert (done.returncode, done.stdout, done.stderr) == (0, b"", b"")
        assert _booked(repository.impl) == _ONE_TURN


# Each case: the reasons of the ends the chain holds of the run, None for the run's own, whose session stops and in which
# process, and the turns booked. The run's process is gone in every case.
_ENDS = {
    "resumed-and-no-other-launch": ([], _RUN_SESSION, "other", 1),
    "resumed-and-closed-by-another-launch": (["session-gone"], _RUN_SESSION, "other", 1),
    "resumed-and-ended-after-that": (["session-gone", None], _RUN_SESSION, "other", 0),
    "resumed-and-ended-with-no-other-launch": ([None], _RUN_SESSION, "other", 0),
    "closed-for-its-lost-record": (["record-lost"], _RUN_SESSION, "other", 0),
    "another-session-after-that-close": (["session-gone"], _OTHER_SESSION, "other", 0),
    "another-id-in-the-process-of-a-closed-run": (["session-gone"], _OTHER_SESSION, "own", 0),
}


@pytest.mark.parametrize("case", list(_ENDS))
def test_a_run_another_launch_closed(case, launched, processes, tmp_path):  # noqa: F811
    repository, (own, other) = _armed(launched, tmp_path), processes
    reasons, session, process, turns = _ENDS[case]
    run = repository.runs.launch(_AT[0], session=_RUN_SESSION, process=own)
    for reason in reasons:
        repository.runs.end(run, reason)
    done = repository.stop_of(session, {"own": own, "other": other}[process][0])
    assert (done.returncode, done.stdout, done.stderr) == (0, b"", b"")
    assert _booked(repository.impl) == (_ONE_TURN if turns else {})
