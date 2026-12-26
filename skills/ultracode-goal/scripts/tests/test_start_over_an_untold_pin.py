#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the start of a kernel script where it cannot be told whether the repository is pinned.

- `test_a_start_where_the_pin_cannot_be_told`: such a start is refused in one
  line that says why, with the exit status the script refuses with; in a
  repository with no pin and in a folder in no repository the script runs.
- `test_the_scripts_that_answer_themselves`: `gate_eval.py` answers NOT_EVALUATED,
  a story start fails its checks, `red_ids.py` honours no close, and the two that
  show the boundary summary say why there is none, none of them refused.
- `test_a_start_in_a_folder_that_is_gone`: the same from a folder that was
  removed.
- `test_a_pin_a_newer_release_wrote_keeps_no_script_from_starting`: that pin is
  told from none, and each call that would go by it refuses, naming the release.

Every name and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

from launched_run import _KERNEL_FLAGS, _SCRIPTS, _changed_files
from test_damaged_pin import _IN_A_FOLDER_THAT_IS_GONE
from test_epic_close import _Closable
from test_pin_check import _NO_PIN_READ, _edit_pin, _places
from test_rearm import _without_run_values
from test_resolve_write import _write

_REFUSED = "refuses to start: it cannot be told whether a segment launch pinned this repository"
# Two scripts of the many the self-check refuses there.
_NAMES = ["drive_epic.py", "gate_trail.py"]


def _started(name: str, *words: str, cwd, env, before: tuple[str, ...] = ()) -> subprocess.CompletedProcess:
    argv = [sys.executable, *before, *([sys.executable] if before else []), *_KERNEL_FLAGS, str(_SCRIPTS / name), *words]
    return subprocess.run(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)


@pytest.mark.parametrize("name", _NAMES)
@pytest.mark.parametrize("case", list(_NO_PIN_READ))
def test_a_start_where_the_pin_cannot_be_told(case, name, launch_repository, tmp_path):
    arrange, words = _NO_PIN_READ[case]
    project, variables = arrange(launch_repository, tmp_path)
    done = _started(name, "--help", cwd=project, env=dict(_without_run_values(launch_repository.env), **variables))
    if words is None:
        assert done.returncode == 0 and done.stdout and done.stderr == "", done.stderr
        return
    assert (done.returncode, done.stdout) == (1, ""), (done.stdout, done.stderr)
    [line] = done.stderr.splitlines()
    # What this account cannot read is named in this script's own words, for a call that writes nothing there.
    words = words.replace("cannot be read or written", "cannot be read (")
    assert line.startswith(f"UltraCode-Goal: {name} {_REFUSED}") and words in line and not line.endswith(".."), line


@pytest.mark.parametrize("case", [case for case, (_arrange, words) in _NO_PIN_READ.items() if words is not None])
def test_the_scripts_that_answer_themselves(case, launch_repository, tmp_path):
    arrange, words = _NO_PIN_READ[case]
    project, variables = arrange(launch_repository, tmp_path)
    env = dict(_without_run_values(launch_repository.env), **variables)
    trace = tmp_path / "sample-trace"
    trace.mkdir()
    (trace / "gate-decision.json").write_text(json.dumps({"gate_status": "PASS"}), encoding="utf-8")
    gate = _started("gate_eval.py", "--trace-output", str(trace), "--profile", "light", cwd=project, env=env)
    assert (gate.returncode, json.loads(gate.stdout)["gate_status"]) == (0, "NOT_EVALUATED"), gate.stderr
    asked = ("--project-root", str(project), "--impl-artifacts", str(tmp_path / "sample-impl"), "--assert-armed")
    start = _started("preflight_check.py", *asked, cwd=project, env=env)
    out = json.loads(start.stdout)
    assert (start.returncode, out["armed"]) == (1, False) and words in out["checks"]["pin"]["unread"], start.stderr
    impl = tmp_path / "sample-impl"
    impl.mkdir(exist_ok=True)
    red = {"source": "sample/file.md:1", "kind": "sample-kind", "decision_needed": "Which sample counts?", "evidence": "sample"}
    scan_file = tmp_path / "sample-scan.json"
    scan_file.write_text(json.dumps({"reds": [red]}), encoding="utf-8")
    scan = _started("red_ids.py", "--scan", str(scan_file), "--impl-artifacts", str(impl), cwd=project, env=env)
    assert "refuses to start" not in scan.stderr and "honours no RED close" in scan.stderr, (scan.returncode, scan.stderr)
    for name, options in (("boundary_summary.py", ()), ("status_render.py", ("--impl-artifacts", str(impl)))):
        shown = _started(name, *options, cwd=project, env=env)
        assert shown.returncode == 0 and "refuses to start" not in shown.stderr and shown.stdout + shown.stderr, shown.stderr


def test_a_start_in_a_folder_that_is_gone(launch_repository, tmp_path):
    gone = tmp_path / "sample-folder-that-is-gone"
    gone.mkdir()
    env = _without_run_values(launch_repository.env)
    done = _started("drive_epic.py", "--help", cwd=gone, env=env, before=("-I", "-S", "-B", "-c", _IN_A_FOLDER_THAT_IS_GONE))
    assert not gone.exists() and (done.returncode, done.stdout) == (1, ""), (done.stdout, done.stderr)
    [line] = done.stderr.splitlines()
    assert _REFUSED in line and "the folder this call was started in is gone or cannot be read" in line, line


# Each call that would go by the pin.
_GO_BY_THE_PIN = {
    "a-run-launch": lambda pinned: pinned.call(),
    "a-re-arm": lambda pinned: pinned.command([str(_SCRIPTS / "rearm.py")]),
    "a-boundary-declaration": lambda pinned: _write(pinned, "End the segment here.\n", kind="boundary-declaration"),
    "an-epic-close": lambda pinned: pinned.close(),
}


@pytest.mark.parametrize("copies", [["pin-copy-1"], ["pin-copy-1", "pin-copy-2"]], ids=["pin-copy-1", "both-copies"])
def test_a_pin_a_newer_release_wrote_keeps_no_script_from_starting(copies, launch_repository, tmp_path):
    pinned = _Closable(launch_repository, tmp_path)
    for kind in copies:
        _edit_pin(_places(pinned)[kind], schema=2)
    for name in _NAMES:
        done = _started(name, "--help", cwd=pinned.repo, env=_without_run_values(launch_repository.env))
        assert (done.returncode, done.stderr) == (0, "") and done.stdout, done.stderr
    for case, asks in _GO_BY_THE_PIN.items():
        call, held = asks(pinned), pinned.files()
        done = pinned.session(call).done
        said = f"{_places(pinned)['pin-copy-1']}: a newer UCG release wrote this record (schema 2; this release reads schema 1 and lower): install that release"
        assert done.returncode == 1 and said in done.stderr and "refuses to start" not in done.stderr, (case, done.stderr)
        assert _changed_files(held, pinned.files(), pinned) == [], case
