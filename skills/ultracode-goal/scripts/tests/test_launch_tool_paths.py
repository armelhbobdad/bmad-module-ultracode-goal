#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the `git` and `gh` paths the segment launch records, and for
where its step runs at all.

- The launch records the absolute path and the real path of the `git` and
  the `gh` PATH gives, and the real path of git's `--exec-path` folder. Like
  every kernel git call, it skips a PATH folder that is the working folder or
  a relative one, and a name there that is a folder or a file the account
  cannot start, so a `git` or a `gh` planted that way is never recorded.
- With no `gh` on PATH, the launch records `gh` as absent and goes on; with no
  `git`, preflight's own git checks report a blocker the launch waits on, and
  the step, run on its own, records `git` and its `--exec-path` folder as
  absent.
- The step runs at a first launch only: on a repository that holds a pin
  witness, and on a project root inside no repository, no launch step runs,
  no key of its own stands in the report and no state root is made. Its
  seeded case shows that check reporting a report that carries the key and a
  state root that was made.

Every launch runs on the shared launch fixture, `launch_repository` in
`conftest.py`; `git` is the one the shared helper `tests/ucg_git.py` finds,
reached through a link, and `gh` a stand-in shell script, reached through a
link too. Every name a stand-in uses is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import sys
import types
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]


def _records():
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from lib import ucg_records

    return ucg_records


def _git_helper():
    if str(_SCRIPTS / "tests") not in sys.path:
        sys.path.insert(0, str(_SCRIPTS / "tests"))
    import ucg_git

    return ucg_git


def _script(path: Path, body: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n" + body, encoding="utf-8")
    path.chmod(0o755)
    return path


def _launch(done) -> dict:
    """What a launch that ran printed under its key."""
    assert done.returncode == 0, f"exit {done.returncode}\n{done.stdout}{done.stderr}"
    return json.loads(done.stdout)["launch"]


def test_records_git_gh_paths(launch_repository, tmp_path):
    fixture = launch_repository
    ucg_git = _git_helper()
    gh = _script(tmp_path / "gh-install" / "gh-sample", "printf 'gh version 0.0.0 (sample)\\n'\n")
    os.symlink(gh, fixture.bin / "gh")
    # A git and a gh in the working folder, an absolute folder first on PATH, and in a folder PATH names
    # relative to it; then, in an absolute folder, a folder named gh and a git the account cannot start.
    working = tmp_path / "working-folder"
    for name in ("git", "gh"):
        _script(working / name, "exit 0\n")
        _script(working / "relative-tools" / name, "exit 0\n")
    decoys = tmp_path / "decoys"
    (decoys / "gh").mkdir(parents=True)
    (decoys / "git").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    (decoys / "git").chmod(0o644)
    host = dict(fixture.env, PATH=os.pathsep.join([str(working), "relative-tools", str(decoys), fixture.env["PATH"]]))

    paths = _launch(fixture.run(env=host, cwd=working))["tool_paths"]

    exec_path = ucg_git.git(fixture.repo, "--exec-path").strip()
    assert paths == {
        "git": str(fixture.bin / "git"),
        "git_real_path": os.path.realpath(ucg_git.git_path()),
        "gh": str(fixture.bin / "gh"),
        "gh_real_path": str(gh),
        "git_exec_path": os.path.realpath(exec_path),
    }
    assert paths["git"] != paths["git_real_path"] and paths["gh"] != paths["gh_real_path"]


def test_gh_absent_continues(launch_repository):
    fixture = launch_repository
    assert not [folder for folder in fixture.env["PATH"].split(os.pathsep) if os.path.lexists(Path(folder) / "gh")]

    done = fixture.run()

    launch = _launch(done)
    assert launch["tool_paths"]["gh"] is None
    assert launch["tool_paths"]["gh_real_path"] is None
    # The launch went on: it recorded git and chose an interpreter, beside the report's checks.
    assert launch["tool_paths"]["git"] == str(fixture.bin / "git")
    assert launch["interpreter"]["start_path"] == str(fixture.python / fixture.minor)
    assert "checks" in json.loads(done.stdout)


def test_git_absent_recorded_absent(launch_repository, monkeypatch):
    fixture = launch_repository
    (fixture.bin / "git").unlink()
    monkeypatch.setenv("PATH", fixture.env["PATH"])
    monkeypatch.chdir(fixture.home)
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from lib import launch_steps

    paths = launch_steps.tool_paths()

    assert paths["git"] is None and paths["git_real_path"] is None and paths["git_exec_path"] is None


# ---------------------------------------------------------------------------
# A first launch only
# ---------------------------------------------------------------------------


def _launch_step_ran(done, state_base: Path) -> list[str]:
    """What shows that a launch step ran: a key of its own in preflight's report, or a state root made."""
    shown = []
    if "launch" in json.loads(done.stdout):
        shown.append("the report holds the launch's key")
    if os.path.lexists(state_base):
        shown.append(f"{state_base} was made")
    return shown


@pytest.mark.parametrize("where", ["repository-holding-a-pin-witness", "project-root-in-no-repository", "seeded-launch-step-ran"])
def test_launch_step_runs_at_a_first_launch_only(where, launch_repository, tmp_path):
    fixture = launch_repository
    if where == "seeded-launch-step-ran":
        # A report carrying the key, and a state root made: the check reports both.
        fixture.state_base.mkdir(parents=True)
        report = types.SimpleNamespace(returncode=0, stdout=json.dumps({"checks": {}, "launch": {}}))
        assert len(_launch_step_ran(report, fixture.state_base)) == 2
        return
    if where == "repository-holding-a-pin-witness":
        witness = _records().find_common_dir(fixture.repo) / "ucg" / "pin.json"
        witness.parent.mkdir()
        witness.write_text("{}\n", encoding="utf-8")
        done = fixture.run()
    else:
        plain = tmp_path / "plain-folder"
        plain.mkdir()
        done = fixture.run(project_root=plain)

    assert done.returncode == 0, done.stderr
    assert _launch_step_ran(done, fixture.state_base) == []
