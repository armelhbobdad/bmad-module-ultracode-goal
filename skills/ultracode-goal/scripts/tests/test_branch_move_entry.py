#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for a branch a kernel script moved whose entry in the tip record could not be written.

`run_launch.py` makes the Epic branch, and `remediation_commit.py` a commit on
it, and each then appends an entry that says so to the segment's tip record.

- `test_no_branch_is_made_where_its_entry_cannot_go`: a launch that finds the
  tip record closed to writes, or gone, exits 1 before it starts git, so no
  branch is made and nothing is written.
- `test_move_whose_entry_fails_is_named`: where the record closes while git
  runs, the branch or the commit stands with no entry, and the refusal names
  the branch and the commits it moved between.

Each call is made as `launched_run.py` says. Every name, key and value is
invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import os
import shlex
from pathlib import Path

import pytest
from launched_run import (
    _EPIC,
    _Pinned,
    _changed_files,
)

_BRANCH = f"ultracode/epic-{_EPIC}"


def _tip_record(pinned: _Pinned) -> Path:
    return pinned.state_root / "tip" / f"{pinned.segment}.jsonl"


@pytest.mark.parametrize("record", ["closed-to-writes", "gone"])
def test_no_branch_is_made_where_its_entry_cannot_go(record, launch_repository, tmp_path):
    if os.geteuid() == 0 and record == "closed-to-writes":
        pytest.skip("root writes to a file that refuses writes")
    pinned = _Pinned(launch_repository, tmp_path, branch=False)
    tip, branches = _tip_record(pinned), pinned.tips()
    if record == "gone":
        tip.unlink()
    else:
        tip.chmod(0o444)
    before = pinned.files()
    done = pinned.session(pinned.call()).done
    assert (done.returncode, done.stdout) == (1, "")
    assert "Traceback" not in done.stderr and str(tip) in done.stderr and "run the launch again" in done.stderr
    assert pinned.tips() == branches and pinned.on()[0] == "main"
    assert _changed_files(before, pinned.files(), pinned) == []


@pytest.mark.parametrize("script", ["run_launch", "remediation_commit"])
def test_move_whose_entry_fails_is_named(script, launch_repository, tmp_path):
    if os.geteuid() == 0:
        pytest.skip("root writes to a file that refuses writes")
    pinned = _Pinned(launch_repository, tmp_path, branch=script == "remediation_commit")
    tip, old = _tip_record(pinned), pinned.on()[1]
    # The repository's own hook, which git runs once it has moved the branch, closes the record.
    hook = pinned.repo / ".git" / "hooks" / ("post-checkout" if script == "run_launch" else "post-commit")
    hook.parent.mkdir(exist_ok=True)
    hook.write_text(f"#!/bin/sh\n/bin/chmod 444 {shlex.quote(str(tip))}\n", encoding="utf-8")
    hook.chmod(0o755)
    words = pinned.words()
    if script == "remediation_commit":
        (pinned.repo / "pytest.ini").write_text("[pytest]\n# a sample change\n", encoding="utf-8")
        words = [str(pinned.script.with_name("remediation_commit.py"))]
    done = pinned.session(pinned.call(words)).done
    tip.chmod(0o600)
    branch, new = pinned.on()
    # git did its part, and no entry says so.
    assert branch == _BRANCH and (new == old) is (script == "run_launch")
    assert pinned.created() == [] and pinned.chain() == []
    assert (done.returncode, done.stdout) == (1, "")
    named = [branch, new] if script == "run_launch" else [branch, old, new]
    assert [word for word in [*named, str(tip)] if word not in done.stderr] == []
    assert "no record of UCG's names" in done.stderr and "Traceback" not in done.stderr
