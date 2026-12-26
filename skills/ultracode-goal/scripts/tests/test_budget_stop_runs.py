#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the run the Stop hook books a turn in, where the records of the runs or of the segment leave it open.

`test_budget_stop.py` holds the sessions an open run counts and the ones it
does not. Here the hook, started by the very command a segment launch armed,
meets a record that is lost, a run another session's launch closed, and a run
launched in another checkout than the one whose folders the record holds.

- `test_a_lost_run_record_is_said`: an open run of this session whose record is
  damaged, or whose folder cannot be listed, counts no turn and says so on
  stderr; a session no launch names says nothing.
- `test_no_segment_record_to_read_books_nothing`: where no segment record reads,
  or the state root cannot be placed, it books nothing and says so, and takes no
  folder and no ceiling from its environment or from the event's working folder.
- `test_a_run_in_another_checkout_books_in_its_own_folder`: a run's turns are
  booked in the artifacts folder of its own checkout, at the place there of the
  folder on record, and in no other. `_CHECKOUTS` holds the cases: whichever
  checkout UCG armed last, a folder outside it, a project below its top, a
  run's checkout that is not on record or gone, whose folder is never made
  again, while one outside it is still counted in. Its seeded case is a hook
  that takes every folder from another place.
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
    HOOK,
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


# Each case: what is armed; the checkout the run was launched in, a linked worktree inside the main one or the main one
# itself, where the run's record is left as it was launched, or `none` and `lost-` with a field for one that names no checkout
# or another value there; the checkout whose folder its turn is booked in, None for no booking; and what stderr says, the run
# beside it.
_CHECKOUTS = {
    "a-run-in-a-worktree-on-the-main-checkouts-segment": ("main", "worktree", "worktree", ()),
    "the-main-checkouts-run-beside-it": ("main", "main", "main", ()),
    "the-main-checkouts-run-after-a-launch-in-the-worktree": ("a-launch-in-the-worktree", "main", "main", ()),
    "the-worktrees-run-after-that-launch": ("a-launch-in-the-worktree", "worktree", "worktree", ()),
    "the-main-checkouts-run-after-the-worktree-was-armed-again": ("a-re-arm-in-the-worktree", "main", "main", ()),
    "the-worktrees-run-after-that-re-arm": ("a-re-arm-in-the-worktree", "worktree", "worktree", ()),
    "the-main-checkouts-run-with-the-armed-worktree-gone": ("a-launch-in-a-worktree-gone-since", "main", "main", ()),
    "a-project-below-the-top-of-its-checkout": ("a-project-below-the-top", "main", "main", ()),
    "a-worktrees-run-of-a-project-below-the-top": ("a-project-below-the-top", "worktree", "worktree", ()),
    "a-folder-outside-that-checkout": ("a-folder-outside", "worktree", "outside", ()),
    "a-run-record-that-names-no-checkout": ("main", "none", None, ("is lost",)),
    "a-run-record-that-names-another-checkout": ("main", "lost-checkout", None, ("is lost",)),
    "a-run-record-that-names-another-epic": ("main", "lost-epic", None, ("is lost",)),
    "a-run-record-that-names-another-gate-profile": ("main", "lost-gate_profile", None, ("is lost",)),
    "a-run-record-and-its-launch-entry-that-name-no-checkout": ("main", "none-in-both", "main", ()),
    "a-segment-record-that-names-no-armed-checkout": ("no-checkout", "worktree", "main", ()),
    "a-worktree-that-is-gone": ("main", "worktree-gone-since", None, ("sample-worktree", "is gone")),
    "a-worktree-that-is-gone-and-a-story-the-environment-names": ("main", "worktree-gone-since", None, ("sample-worktree", "is gone")),
    "a-worktree-that-is-gone-and-a-folder-outside": (
        "a-folder-outside", "worktree-gone-since", "outside", ("sample-worktree", "is gone", "lies outside it and is read as recorded"),
    ),
}
# The hook's own line that takes the folder from the run values, and one that moves it.
_TAKEN, _MOVED = "        return Path(folder)\n", '        return Path(folder, "sample-moved")\n'


def _arm_as(armed: str, repository, folders: dict[str, Path], worktree: Path) -> None:
    """Bring the segment records to what `armed` names, through the entries a launch or a re-arm writes."""
    _run_records().library()  # which puts the scripts' folder on the import path
    from lib import launch_steps

    def arms(kind: str, project: Path) -> None:
        repository.record_entry({"entry": kind, **launch_steps.armed_fields(project, "/sample/skill")})

    repository.record_values({"implementation_artifacts": str(folders["main"])})
    if armed.startswith("a-launch"):
        later = repository.segment_record.parents[1] / "seg-29980101T000000Z" / repository.segment_record.name
        later.parent.mkdir()
        repository.segment_record = later
        arms("interpreter", worktree)
        repository.record_values({"implementation_artifacts": str(folders["worktree"])})
    elif armed == "a-re-arm-in-the-worktree":
        arms("re-arm", worktree)
    elif armed == "a-project-below-the-top":
        arms("interpreter", Path(repository.runs.checkout) / "sample-project")
        repository.record_values({"implementation_artifacts": str(folders["main"])})
    elif armed == "a-folder-outside":
        repository.record_values({"implementation_artifacts": str(folders["outside"])})
    elif armed == "no-checkout":
        entries = [json.loads(line) for line in repository.segment_record.read_text(encoding="utf-8").splitlines()]
        assert any("armed_checkout" in entry for entry in entries)
        kept = [{name: value for name, value in entry.items() if name != "armed_checkout"} for entry in entries]
        repository.segment_record.write_text("".join(json.dumps(entry) + "\n" for entry in kept), encoding="utf-8")
    if armed.endswith("gone-since"):
        shutil.rmtree(worktree)


def _moving_hook(tmp_path: Path) -> Path:
    """A copy of the Stop hook that takes the folder of the run values from another place."""
    text = HOOK.read_text(encoding="utf-8")
    assert text.count(_TAKEN) == 1
    copy = tmp_path / "sample-hooks" / HOOK.name
    shutil.copytree(HOOK.parent, copy.parent)
    copy.write_text(text.replace(_TAKEN, _MOVED), encoding="utf-8")
    return copy


@pytest.mark.parametrize("case", [*_CHECKOUTS, "seeded-every-folder-moved"])
def test_a_run_in_another_checkout_books_in_its_own_folder(case, launched, processes, tmp_path):  # noqa: F811
    repository, (own, _other) = _armed(launched, tmp_path), processes
    seeded = case.startswith("seeded")
    armed, launched_in, booked_in, words = _CHECKOUTS["the-main-checkouts-run-beside-it" if seeded else case]
    main = Path(repository.runs.checkout)
    worktree, project = main / "sample-worktree", "sample-project" if armed == "a-project-below-the-top" else "."
    _git(repository, "worktree", "add", "-q", "--detach", str(worktree), "HEAD")
    # The same story is current in each of the folders, and none of them holds a counter.
    places = {name: checkout / project / "_bmad-output" / "implementation-artifacts" for name, checkout in (("main", main), ("worktree", worktree))}
    folders = {name: _state_folder(folder) for name, folder in {**places, "outside": repository.impl}.items()}
    run = repository.runs.launch(_AT[0], session=_RUN_SESSION, process=own, checkout=worktree if launched_in.startswith("worktree") else main)
    if launched_in.startswith("none"):
        repository.runs.rewrite(run, {name: value for name, value in run.items() if name != "checkout"})
    if launched_in.startswith("lost-"):
        field, others = launched_in.removeprefix("lost-"), {"checkout": str(worktree), "epic": "62", "gate_profile": "production"}
        assert run[field] != others[field]
        repository.runs.rewrite(run, {**run, field: others[field]})
    if launched_in == "none-in-both":
        entries = [json.loads(line) for line in repository.runs.chain_file.read_text(encoding="utf-8").splitlines()]
        kept = [{name: value for name, value in entry.items() if name != "checkout"} for entry in entries]
        repository.runs.chain_file.write_text("".join(json.dumps(entry) + "\n" for entry in kept), encoding="utf-8")
    _arm_as(armed, repository, folders, worktree)
    if launched_in.endswith("gone-since"):
        shutil.rmtree(worktree)
    event = {"hook_event_name": "Stop", "session_id": _RUN_SESSION, "cwd": str(repository.repo)}
    named = {"ULTRACODE_STORY_ID": _STORY} if case.endswith("the-environment-names") else {}
    done = repository.stop(event, own[0], **named, **({"hook": _moving_hook(tmp_path)} if seeded else {}))
    assert (done.returncode, done.stdout) == (0, b"")
    counted = {} if booked_in is None or seeded else {booked_in: _ONE_TURN}
    assert {name: _booked(folder) for name, folder in folders.items() if _booked(folder)} == counted
    said = done.stderr.decode("utf-8")
    if booked_in is not None and not words:
        assert said == ""
        return
    assert run["run_id"] in said and ("this turn is not counted" in said) is (booked_in is None) and "Traceback" not in said
    assert ("not made again" in said) is (booked_in is None and "is gone" in words)
    assert all(word in said for word in words), said
    assert worktree.exists() is not launched_in.endswith("gone-since"), "the hook made the folder of a checkout again that is gone"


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
