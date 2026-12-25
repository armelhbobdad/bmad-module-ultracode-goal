#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the blocker `live_run` of `preflight_check.py`: another session's run of another Epic is live in the checkout.

- `test_blocker_and_waiting_launch`: on the Epic branch and on a protected one,
  the tree dirty and clean, the blocker stands first, cannot be remediated, and
  leaves out `git_clean` and `git_branch`, whose facts stay under `checks`; a
  segment launch that is due waits on it, and nothing is written.
  `test_blocker_twin`: with the blocker removed, that launch opens a segment
  under the live run.
- `test_blocker_names_ways_on`: its detail is the launch's own words, and the
  report holds no such blocker in the folder they name, nor here once the first
  run has ended or its process is gone.
- `test_no_blocker_without_own_process`: a call with no handoff slot, or whose
  `claude` process cannot be told, adds none, and a copy that adds it from the
  chain alone does. `test_no_blocker_beside`: nor does any run that refuses no
  launch, each with a copy of the kernel that adds the blocker always and one
  without that comparison.
- `test_undecided_run_is_named`: what cannot be told adds no blocker, and
  preflight says so in one line.
- `test_a_history_that_does_not_read`: the blocker `run_history` stands first,
  names the chain and leaves out `git_clean` and `git_branch`, since no reading
  says whose work the tree holds; `test_a_history_that_is_not_there`: an absent
  or empty chain names no run and adds none.
- `test_the_other_modes_hold_no_blocker` and `test_it_stands_before_every_other`:
  the modes with no blockers, and the blockers that stay beside it.
- `test_headless_reason_names_the_live_run`: the envelope a headless run writes
  from that report's own list of blockers names the live run.

Each call is made as `test_launch_beside_live_run.py` says. Every name, key and
value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
from pathlib import Path

import pytest
from launched_run import _EPIC, _FIRST, _OTHER_SESSION, _append, _changed_files, _records
from test_launch_beside_live_run import (
    _GOES_THROUGH,
    _LIBRARY,
    _OTHER,
    _UNDECIDED,
    _World,
    _commands,
    _declaration,
    _live_and_gone,
    _names_it_once,
    _on,
    _open,
    _project_below_the_top,
    _refused,
    _state,
    _the_branch_in_a_worktree,
    _typed,
    _undecided,
    _work_in_progress,
)
from test_run_beside_run import _kernel

_PREFLIGHT = "preflight_check.py"
_BLOCKER = {"id": "live_run", "kind": "git", "severity": "high", "remediable": False}


def _check_words(world: _World, project: Path | None, epic: str, *more: str) -> list[str]:
    """The words of a preflight for the Epic `epic` on the project at `project`, the first checkout when None."""
    under = ("--tea-config", "{project-root}/_bmad/tea/config.yaml", "--impl-artifacts", "{project-root}/_bmad-output/implementation-artifacts")
    return [str(world.script.with_name(_PREFLIGHT)), "--project-root", str(project or world.repo), "--epic", epic, *under, *more]


def _check(world: _World, *more: str, project: Path | None = None, epic: str = _OTHER, session_id: str = _OTHER_SESSION) -> str:
    """The call of that preflight by another session than the first run's, through the armed guard."""
    return world.call(_check_words(world, project, epic, *more), project, session_id=session_id)


def _reported(done: subprocess.CompletedProcess) -> dict:
    assert done.returncode == 0, (done.stdout, done.stderr)
    return json.loads(done.stdout)


def _ids(report: dict) -> list[str]:
    return [blocker["id"] for blocker in report["blockers"]]


def _append_line(path: Path, line: str) -> None:
    path.parent.mkdir(exist_ok=True)
    with path.open("a", encoding="utf-8") as file:
        file.write(f"{line}\n")


def _declare(world: _World) -> None:
    """A boundary declaration in the step log, which makes a segment launch due."""
    _append(world.state_root / "resolve" / "step-log.jsonl", _declaration(world.segment))


# ---------------------------------------------------------------------------
# The blocker, and the launch that waits on it
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("launch", ["a-launch-that-is-due", "no-launch-due"])
@pytest.mark.parametrize("tree", ["a-dirty-tree", "a-clean-tree"])
@pytest.mark.parametrize("branch", ["on-the-epic-branch", "on-a-protected-branch"])
def test_blocker_and_waiting_launch(branch, tree, launch, launch_repository, tmp_path):
    world = _World(launch_repository, tmp_path)
    due = launch == "a-launch-that-is-due"
    with _open(world) as first, _open(world) as second:
        _live_and_gone(world, first)
        if tree == "a-dirty-tree":
            _work_in_progress(world)
        else:  # the settings file the segment launch wrote, which a project keeps out of git
            _append_line(world.common / "info" / "exclude", ".claude/settings.local.json")
        if branch == "on-a-protected-branch":
            world.git(world.repo, "switch", "-q", "main")
        if due:
            _declare(world)
        before = world.files()
        done = second.does(_check(world))
        report = _reported(done)
        assert report["blockers"][0] == {**_BLOCKER, "detail": report["blockers"][0]["detail"]} and done.stderr == ""
        assert _ids(report) == ["live_run"] and (report["green"], report["budget"]) == (False, 1)
        # The two facts are reported all the same.
        on = "main" if branch == "on-a-protected-branch" else f"ultracode/epic-{_EPIC}"
        assert (report["checks"]["git_clean"], report["checks"]["git_branch"]) == (tree == "a-clean-tree", on)
        assert report.get("launch") == ({"waits_on": ["live_run"]} if due else None)
        assert _changed_files(before, world.files(), world) == []


# The line that hands the report the words, and a report that never gets them.
_HANDED, _NOT_HANDED = "        live_run=live_run,\n", "        live_run=None,\n"


@pytest.mark.parametrize("kernel", ["the-kernel-as-it-is", "the-blocker-removed"])
def test_blocker_twin(kernel, launch_repository, tmp_path):
    change = (_HANDED, _HANDED if kernel == "the-kernel-as-it-is" else _NOT_HANDED)
    world = _World(launch_repository, tmp_path, _kernel(tmp_path, change, script=_PREFLIGHT))
    with _open(world) as first, _open(world) as second:
        first.made(world.call())
        _work_in_progress(world)
        _declare(world)
        report = _reported(second.does(_check(world)))
        segments = sorted(folder.name for folder in (world.state_root / "segments").iterdir())
        if kernel == "the-kernel-as-it-is":
            assert _ids(report) == ["live_run"] and report["launch"] == {"waits_on": ["live_run"]} and segments == [world.segment]
            return
        # The first run goes on, and the segment it runs in is not its own any more.
        assert _ids(report) == ["git_clean"] and report["launch"]["reason"] == "boundary-re-pin"
        assert segments == [world.segment, report["launch"]["segment"]]


@pytest.mark.parametrize("blocker", ["live_run", "run_history"])
@pytest.mark.parametrize("case", ["its-own-blockers-beside-it", "head-with-no-commit", "in-no-repository"])
def test_it_stands_before_every_other(case, blocker, tmp_path, monkeypatch):
    """What the report is given stands first and counts; of the other blockers `git_clean` and `git_branch` alone are left out."""
    _records()
    import preflight_check
    import ucg_git

    monkeypatch.setattr(os, "environ", ucg_git.kernel_env(tmp_path / "home"))
    project = tmp_path / "sample-project"
    project.mkdir()
    if case != "in-no-repository":
        ucg_git.init(project)
        (project / "sample.txt").write_text("sample\n", encoding="utf-8")
    if case == "its-own-blockers-beside-it":
        ucg_git.commit(project, "Sample baseline")
        (project / "sample.txt").write_text("changed\n", encoding="utf-8")
    given = {"project_root": project, "epic": _OTHER, "tea_config": project / "none.yaml", "impl_artifacts": project / "none"}
    plain, held = (
        preflight_check.build_report(**given, protected_branches=("main",), **words)
        for words in ({}, {{"run_history": "unread_history"}.get(blocker, blocker): "sample words"})
    )
    assert held["blockers"][0] == {**_BLOCKER, "id": blocker, "detail": "sample words"} and held["budget"] == len(held["blockers"])
    left_out = [name for name in ("git_clean", "git_branch") if name in _ids(plain)]
    assert left_out == {"its-own-blockers-beside-it": ["git_clean", "git_branch"], "head-with-no-commit": ["git_clean", "git_branch"]}.get(case, [])
    assert _ids(held) == [blocker, *(name for name in _ids(plain) if name not in left_out)]
    assert {"head-with-no-commit": "git_unborn", "in-no-repository": "git_repo"}.get(case, "framework_present") in _ids(held)
    assert held["checks"] == plain["checks"]


def test_the_other_modes_hold_no_blocker(launch_repository, tmp_path):
    world = _World(launch_repository, tmp_path)
    with _open(world) as first, _open(world) as second:
        first.made(world.call())
        assert _ids(_reported(second.does(_check(world)))) == ["live_run"]
        named = [str(world.script.with_name(_PREFLIGHT)), "--project-root", str(world.repo), "--impl-artifacts", str(world.impl)]
        for mode in ("--assert-armed", "--rollup"):
            done = second.does(world.call([*named, mode], session_id=_OTHER_SESSION))
            assert done.returncode in (0, 1) and json.loads(done.stdout) and "live_run" not in done.stdout + done.stderr


# ---------------------------------------------------------------------------
# The ways on
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "case",
    [
        "the-command",
        "a-folder-that-is-there",
        "a-separate-clone",
        "none-in-the-folder-the-command-makes",
        "none-in-the-folder-that-is-there",
        "none-here-once-the-run-has-ended",
        "none-here-once-its-process-is-gone",
    ],
)
def test_blocker_names_ways_on(case, launch_repository, tmp_path, monkeypatch):
    if case == "a-separate-clone":
        world, _ = _project_below_the_top(launch_repository, tmp_path, monkeypatch)
    else:
        world = _World(launch_repository, tmp_path)
    project = world.repo / "sample-project" if case == "a-separate-clone" else None
    with _open(world) as first, _open(world) as second:
        first.made(world.call())
        there = _the_branch_in_a_worktree(world) if case.endswith("folder-that-is-there") else Path(f"{world.top}-{_OTHER}")
        [blocker] = _reported(second.does(_check(world, project=project)))["blockers"]
        # The launch says the same, whole.
        assert blocker["detail"] == _refused(second.does(world.launch()))
        if not case.startswith("none-"):
            named = {"the-command": "`git worktree add", "a-folder-that-is-there": shlex.quote(str(there)), "a-separate-clone": "a separate clone"}
            assert named[case] in blocker["detail"]
            return
        if case.startswith("none-in-"):
            _typed(world, _commands(blocker["detail"]))
            with _open(world, there) as third:
                report = _reported(third.does(_check(world, project=there)))
        elif case == "none-here-once-the-run-has-ended":
            first.made(world.end())
            report = _reported(second.does(_check(world)))
        else:
            first.leave()
            report = _reported(second.does(_check(world)))
        assert "live_run" not in _ids(report)


# ---------------------------------------------------------------------------
# Where it is not added
# ---------------------------------------------------------------------------

# Preflight's own test for a call it can tell the process of, and a copy that takes the chain of the repository alone.
_KNOWS_ITS_CALL = "    if call is None:\n        return None, None\n"
_FROM_THE_CHAIN_ALONE = (
    "    if not (common_dir := _place(project_root).common_dir):\n        return None, None\n    call = _Call(common_dir, None, None)\n"
)
_KNOWS_ITS_PROCESS = "    if call.claude is None:\n        return None, None\n"
# A walk that finds no `claude` process where the environment says so, and a call that has a slot and no such process.
_WALKS = "            if len(chain) > 1 and entry.name == _CLAUDE:\n"
_WALKS_PAST = '            if len(chain) > 1 and entry.name == _CLAUDE and "SAMPLE_NO_CLAUDE" not in os.environ:\n'
_TELLS = "    return _Call(common_dir, ucg_records.take_handoff(common_dir, walk, old=True), walk.ancestor)\n"
_TELLS_NONE = "    return _Call(common_dir, ucg_records.take_handoff(common_dir, walk, old=True), None)\n"
_WITHOUT_PROCESS = ("no-handoff-slot", "no-claude-process-above", "a-slot-and-no-claude-process")


@pytest.mark.parametrize("case", [*_WITHOUT_PROCESS, *(f"seeded-{case}" for case in _WITHOUT_PROCESS)])
def test_no_blocker_without_own_process(case, launch_repository, tmp_path):
    kind, seeded = case.removeprefix("seeded-"), case.startswith("seeded-")
    changes = [(_KNOWS_ITS_CALL, _FROM_THE_CHAIN_ALONE), (_KNOWS_ITS_PROCESS, "")] if seeded else []
    changes += [(_TELLS, _TELLS_NONE)] if kind == "a-slot-and-no-claude-process" else []
    scripts = _kernel(tmp_path, *changes, script=_PREFLIGHT)
    if kind == "no-claude-process-above":
        library = scripts / _LIBRARY
        source = library.read_text(encoding="utf-8")
        assert source.count(_WALKS) == 1
        library.write_text(source.replace(_WALKS, _WALKS_PAST), encoding="utf-8")
    world = _World(launch_repository, tmp_path, scripts)
    with _open(world) as first:
        _live_and_gone(world, first)
        [run, _] = world.chain()
        _work_in_progress(world)
        if kind == "no-claude-process-above":
            world.env["SAMPLE_NO_CLAUDE"] = "1"
        with _open(world) as second:
            call = _check(world)
            if kind == "no-handoff-slot":
                call = world.command(_check_words(world, None, _OTHER))
            done = second.does(call)
        report = _reported(done)
        assert run["run_id"] not in done.stderr
        assert _ids(report) == (["live_run"] if seeded else ["git_clean"])


# The report's list of blockers as it begins, and one that holds the blocker whatever the chain says, where the environment
# asks for it: the segment launch that pins the repository runs beside none.
_NONE_YET = "    blockers: list[dict] = []\n"
_ONE_ALWAYS = f'    blockers: list[dict] = [{_BLOCKER!r}] if "SAMPLE_ALWAYS" in os.environ else []\n'


@pytest.mark.parametrize("case", [f"{kernel}{case}" for kernel in ("", "seeded-", "uncompared-") for case in _GOES_THROUGH])
def test_no_blocker_beside(case, launch_repository, tmp_path):
    """The same check on a copy of the kernel that adds the blocker always, and on one without the comparison of the case."""
    kind = case.removeprefix("seeded-").removeprefix("uncompared-")
    changes = {"seeded": (_NONE_YET, _ONE_ALWAYS), "uncompared": _GOES_THROUGH[kind][1:]}
    change, script = changes.get(case.partition("-")[0], ()), _PREFLIGHT if case.startswith("seeded-") else _LIBRARY
    world, make = _state(kind, launch_repository, tmp_path, *change, script=script)
    world.env["SAMPLE_ALWAYS"] = "1"
    with _open(world) as first, _open(world) as second:
        beside = make(world, first)
        by, session = (first, "sample-session") if beside.by_first else (second, _OTHER_SESSION)
        done = by.does(_check(world, project=beside.cwd, epic=beside.epic, session_id=session))
        report = _reported(done)
        assert done.stderr == ""
        assert ("live_run" in _ids(report)) == (case != kind)
        assert [entry["entry"] for entry in world.chain()].count("run-end") == (1 if "ended" in kind or "earlier-launch" in kind else 0)


@pytest.mark.parametrize("case", list(_UNDECIDED))
def test_undecided_run_is_named(case, launch_repository, tmp_path):
    world, make = _undecided(case, launch_repository, tmp_path)
    with _open(world) as first, _open(world) as resumed:
        run = make(first, resumed)
        with _open(world) as third:
            done = third.does(_check(world))
            assert "live_run" not in _ids(_reported(done))
            _names_it_once(done.stderr, run, _UNDECIDED[case][2])
            # The launch says the same of it, word for word.
            assert third.does(world.launch()).stderr == done.stderr


def test_a_blocker_names_no_undecided_run(launch_repository, tmp_path):
    world = _World(launch_repository, tmp_path)
    with _open(world) as first, _open(world) as second, _open(world) as third:
        first.made(world.call())
        world.change(pid=0)
        second.made(world.call(session_id="second-sample-session"))
        done = third.does(_check(world))
        assert _ids(_reported(done)) == ["live_run"] and done.stderr == ""


@pytest.mark.parametrize("branch", ["on-the-epic-branch", "on-a-protected-branch"])
@pytest.mark.parametrize("case", ["a-damaged-line", "a-folder-in-its-place", "a-newer-release-wrote-it"])
def test_a_history_that_does_not_read(case, branch, launch_repository, tmp_path):
    """The live run's work is in the tree, and nothing says so but the chain; the launch refuses there too."""
    world = _World(launch_repository, tmp_path)
    with _open(world) as first, _open(world) as second:
        first.made(world.call(), world.start_of(_FIRST))
        _work_in_progress(world)
        if branch == "on-a-protected-branch":
            world.git(world.repo, "switch", "-q", "main")
        _declare(world)
        if case == "a-damaged-line":
            world.chain_file.write_text("sample\n" + world.chain_file.read_text(encoding="utf-8"), encoding="utf-8")
        elif case == "a-newer-release-wrote-it":
            _append(world.chain_file, {"schema": 99, "entry": "sample-entry"})
        else:
            world.chain_file.unlink()
            world.chain_file.mkdir()
        before = world.files()
        done = second.does(_check(world))
        report = _reported(done)
        assert _ids(report) == ["run_history"] and done.stderr == ""
        [blocker] = report["blockers"]
        assert blocker == {**_BLOCKER, "id": "run_history", "detail": blocker["detail"]} and "\n" not in blocker["detail"]
        assert blocker["detail"].startswith("Preflight cannot tell whether another Epic is being run in this checkout") and str(world.chain_file) in blocker["detail"]
        on = "main" if branch == "on-a-protected-branch" else f"ultracode/epic-{_EPIC}"
        assert (report["checks"]["git_clean"], report["checks"]["git_branch"], report["launch"]) == (False, on, {"waits_on": ["run_history"]})
        assert _changed_files(before, world.files(), world) == []
        refused = second.does(world.launch())
        assert refused.returncode == 1 and world.chain_file.name in refused.stderr


@pytest.mark.parametrize("case", ["absent", "empty"])
def test_a_history_that_is_not_there(case, launch_repository, tmp_path):
    """It reads as one that names no run, so the tree is this pass's to clear: the limit the documentation states."""
    world = _World(launch_repository, tmp_path)
    with _open(world) as first, _open(world) as second:
        first.made(world.call())
        _work_in_progress(world)
        if case == "absent":
            world.chain_file.unlink()
        else:
            world.chain_file.write_text("", encoding="utf-8")
        assert _ids(_reported(second.does(_check(world)))) == ["git_clean"]


@pytest.mark.parametrize("case", ["a-repository-no-launch-pinned", "a-project-in-no-repository"])
def test_says_nothing_where_no_launch_pinned(case, launch_repository, tmp_path):
    """Such a call finds no pin, so it asks for no slot and looks for no run; the seeded state of it is every other test here."""
    fixture = _on(launch_repository, launch_repository.repo)
    project = tmp_path / "sample-project"
    project.mkdir()
    if case == "a-repository-no-launch-pinned":
        project = launch_repository.repo
        (project / "pytest.ini").unlink()  # a blocker the launch waits on
    done = fixture.run(project_root=project)
    assert done.returncode == 0 and "live_run" not in done.stdout and done.stderr == ""
    _records()
    import preflight_check

    assert preflight_check._live_run_words(None, project, _OTHER) == (None, None)


# ---------------------------------------------------------------------------
# The headless envelope
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("tree", ["a-dirty-tree", "a-clean-tree"])
def test_headless_reason_names_the_live_run(tree, launch_repository, tmp_path):
    world = _World(launch_repository, tmp_path)
    with _open(world) as first, _open(world) as second:
        first.made(world.call())
        [run] = world.chain()
        if tree == "a-dirty-tree":
            _work_in_progress(world)
        report = _reported(second.does(_check(world)))
        blockers, artifacts = tmp_path / "sample-blockers.json", tmp_path / "sample-artifacts"
        blockers.write_text(json.dumps(report["blockers"]), encoding="utf-8")
        artifacts.mkdir()
        named = ("--decision-log", str(tmp_path / "sample-decision-log.md"), "--blockers", str(blockers), "--impl-artifacts", str(artifacts))
        done = second.does(world.call([str(world.script.with_name("headless_envelope.py")), "blocked", *named], session_id=_OTHER_SESSION))
        assert done.returncode == 0, done.stderr
        envelope = json.loads(done.stdout)
        assert envelope["status"] == "blocked" and envelope["reason"].count("\n") == 0
        assert report["blockers"][0]["detail"] in envelope["reason"]
        assert f"Epic {_EPIC} is being run in this checkout" in envelope["reason"] and f"run {run['run_id']})" in envelope["reason"]
        assert json.loads((artifacts / "run-result.json").read_text(encoding="utf-8")) == envelope
