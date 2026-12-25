#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the pin of the skill copy UCG's guard runs from, where that copy lies in another checkout.

In a linked worktree the guard's command names the main checkout's copy of the
skill, whose scripts every kernel call and both hooks run, while Claude Code loads
the worktree's own `SKILL.md`. The pin holds both.

- `test_a_change_of_the_copy_the_guard_runs_is_named`: a story start in the worktree
  names the main checkout's copy by its path once a script of it changed, is gone, or
  the folder is; and the worktree's own once that one changed. Its seeded case is a
  kernel that hashes the checkout's own copy alone.
- `test_one_pin_serves_both_checkouts`: a pin written in either checkout passes a
  start in the other, and a launch made in the one completes what a launch of the
  other left; where the two copies differ as the worktree's launch pins them, both
  are pinned.
- `test_a_re_pin_takes_the_changed_copy`: the way out the reason names.
- `test_rearm_shows_it_and_writes_no_pin`: `rearm.py` typed in the worktree, with
  the guard's command there and with it gone.
- `test_which_copy_is_hashed_apart`: the manifest itself, for each place a guard's
  command can name.

Every session is a stand-in one, as `launched_run.py` says; the repository and its
worktree are git's own. Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from launched_run import _copy_of_scripts, _records
from test_pin_check import _passes
from test_rearm import _read, _write
from test_worktree_settings_file import _Linked, _without_ucg

_INSTALLED, _MODULE = ".claude/skills/ultracode-goal", "_bmad/ucg"
# Where each of the two copies of an install lies below the project root, by the input that holds it.
_COPIES = {_INSTALLED: _INSTALLED, _MODULE: f"{_MODULE}/ultracode-goal"}
_APART = "guard-copy"
_SCRIPT = "scripts/gate_eval.py"


class _Installed(_Linked):
    """The two checkouts of `_Linked`, each with a skill copy of its own at `place`, the segment launched from the main
    checkout's. With `own` the worktree's copy holds another `SKILL.md`, and is as the main checkout's else. `kernel`
    changes the main checkout's copy before anything runs."""

    def __init__(self, fixture, tmp_path: Path, *, place: str = _INSTALLED, own: str | None = None, kernel=None):
        self.mains_copy = fixture.repo / _COPIES[place]
        _copy_of_scripts(self.mains_copy)
        (self.mains_copy / "SKILL.md").write_text("Sample skill\n", encoding="utf-8")
        if kernel is not None:
            kernel(self.mains_copy / "scripts")
        super().__init__(fixture, tmp_path, self.mains_copy / "scripts")
        self.own_copy = self.worktree.checkout / _COPIES[place]
        shutil.copytree(self.mains_copy, self.own_copy, ignore=shutil.ignore_patterns("__pycache__"))
        if own is not None:
            (self.own_copy / "SKILL.md").write_text(own, encoding="utf-8")

    def pinned(self) -> dict:
        """The manifest pin copy 1 holds."""
        return json.loads((self.copies / "pin.json").read_text(encoding="utf-8"))["manifest"]


def _edited(path: Path) -> None:
    with open(path, "a", encoding="utf-8") as out:
        out.write("# a sample change\n")


def _own_copy_alone(scripts: Path) -> None:
    """The kernel that hashes no copy but the checkout's own."""
    library = scripts / "lib" / "pin_common.py"
    text = library.read_text(encoding="utf-8")
    line = "    inputs.update(_guard_copy_input(root, inputs, skill_root))\n"
    assert text.count(line) == 1
    library.write_text(text.replace(line, ""), encoding="utf-8")


_CHANGES = {
    "a-script-of-the-main-checkouts-copy": lambda world: _edited(world.mains_copy / _SCRIPT),
    "a-script-of-it-that-is-gone": lambda world: (world.mains_copy / _SCRIPT).unlink(),
    "a-file-added-to-it": lambda world: _edited(world.mains_copy / "scripts" / "sample_added.py"),
}


@pytest.mark.parametrize("place", list(_COPIES), ids=["the-skills-folder", "the-module-folder"])
@pytest.mark.parametrize("case", [*_CHANGES, "the-worktrees-own-copy", "seeded-the-own-copy-alone-is-hashed"])
def test_a_change_of_the_copy_the_guard_runs_is_named(case, place, launch_repository, tmp_path):
    seeded = case.startswith("seeded")
    world = _Installed(launch_repository, tmp_path, place=place, kernel=_own_copy_alone if seeded else None)
    _passes(world.started())
    if case == "the-worktrees-own-copy":
        _edited(world.own_copy / "SKILL.md")
        name, path = place, world.worktree.root / place
    else:
        _CHANGES.get(case, _CHANGES["a-script-of-the-main-checkouts-copy"])(world)
        name, path = f"{_APART}/{place}", world.main.root / place
    seen = world.started()
    if seeded:
        _passes(seen)
        return
    [item] = seen.check["differences"]
    assert (item["input"], item["path"], item["found"]) == (name, str(path), "folder")
    assert item["pinned"] == world.pinned()[place] != item["current"]
    assert seen.failing == ["pin"] and seen.code == 1
    [reason] = seen.out["reasons"]
    assert f"{path} (a folder)" in reason and "one hash for each folder" in reason, reason


@pytest.mark.parametrize("state", ["the-copies-alike", "the-worktrees-own-differs"])
def test_one_pin_serves_both_checkouts(state, launch_repository, tmp_path):
    differs = state == "the-worktrees-own-differs"
    world = _Installed(launch_repository, tmp_path, own="Another sample skill\n" if differs else None)
    # Pinned in the main checkout: the worktree's own copy is compared too, and the main checkout's is as it was pinned.
    assert not [name for name in world.pinned() if name.startswith(_APART)]
    first = world.started()
    if differs:
        assert [item["path"] for item in first.check["differences"]] == [str(world.worktree.root / _INSTALLED)]
    else:
        _passes(first)
    # Pinned in the worktree.
    world.launched_again("boundary-declaration")
    assert [name for name in world.pinned() if name.startswith(_APART)] == ([f"{_APART}/{_INSTALLED}"] if differs else [])
    _passes(world.started())
    mains = world.started(world.main)
    if differs:
        assert [item["path"] for item in mains.check["differences"]] == [str(world.main.root / _INSTALLED)]
    else:
        _passes(mains)
    _edited(world.mains_copy / _SCRIPT)
    seen = world.started()
    [item] = seen.check["differences"]
    assert (item["input"], item["path"]) == (f"{_APART}/{_INSTALLED}", str(world.main.root / _INSTALLED))


def test_a_launch_stopped_in_one_checkout_is_completed_in_the_other(launch_repository, tmp_path):
    world = _Installed(launch_repository, tmp_path)
    # As a launch stopped after its pin leaves the record.
    record = world.record()
    kept = [line for line in record.read_text(encoding="utf-8").splitlines(keepends=True) if json.loads(line).get("entry") != "launch"]
    record.write_text("".join(kept), encoding="utf-8")
    done = world.fixture.run(script=world.scripts / "preflight_check.py", project_root=world.worktree.root)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["launch"]["reason"] == "first-launch"
    _passes(world.started())


def test_a_re_pin_takes_the_changed_copy(launch_repository, tmp_path):
    world = _Installed(launch_repository, tmp_path)
    _edited(world.mains_copy / _SCRIPT)
    assert world.started().failing == ["pin"]
    world.launched_again("pin-break-ruling")
    assert f"{_APART}/{_INSTALLED}" in world.pinned()
    _passes(world.started())


@pytest.mark.parametrize("guard", ["in-the-form-8.0.0-armed", "gone"])
def test_rearm_shows_it_and_writes_no_pin(guard, launch_repository, tmp_path):
    world = _Installed(launch_repository, tmp_path, own="Another sample skill\n")
    world.launched_again("pin-break-ruling")
    apart = f"{_APART}/{_INSTALLED}"
    before = world.pinned()
    assert apart in before
    if guard == "gone":
        # The hooks stand in the worktree's own file alone, whose guard is taken out: the record names the copy.
        world.put("the-worktrees-own-alone")
        held = _without_ucg(_read(world.own))
        stop = {"hooks": [{"type": "command", "command": world.stop_command}]}
        _write(world.own, {**held, "hooks": {**held["hooks"], "Stop": [stop]}})
    else:
        world.broken()
    said = world.rearmed()
    assert said.returncode == 0, said.stderr
    shown = json.loads(said.stdout)["rearmed"]
    assert apart not in [item["input"] for item in shown["differences"]]
    # Nothing but the hook commands differs, so it pins them, with both copies as they were.
    assert shown["pin_history_entry"] is not None and world.pinned()[apart] == before[apart]
    _edited(world.mains_copy / _SCRIPT)
    world.broken()
    shown = json.loads(world.rearmed().stdout)["rearmed"]
    assert apart in [item["input"] for item in shown["differences"]] and shown["pin_history_entry"] is None


@pytest.mark.parametrize("named", ["another-checkouts", "another-repositorys", "one-that-is-no-input", "its-own", "a-relative-path", "no-guard"])
def test_which_copy_is_hashed_apart(named, launch_repository, tmp_path):
    _records()
    from lib import pin_common

    world = _Installed(launch_repository, tmp_path)
    _edited(world.mains_copy / _SCRIPT)
    elsewhere = tmp_path / "sample-elsewhere" / _INSTALLED
    shutil.copytree(world.mains_copy, elsewhere)
    if named == "another-repositorys":
        world.git(tmp_path / "sample-elsewhere", "init", "-q")
    copies = {
        "another-checkouts": world.mains_copy,
        "another-repositorys": elsewhere,
        "one-that-is-no-input": world.main.checkout / "sample-tools" / "ultracode-goal",
        "its-own": world.own_copy,
        "a-relative-path": Path(_INSTALLED),
    }
    if named == "no-guard":
        _write(world.mains, _without_ucg(_read(world.mains)))
        # No launch wrote the record of a segment that is not there, and the copy is told by nothing.
        segment = "seg-20260101T000000Z"
    else:
        _write(world.mains, json.loads(json.dumps(_read(world.mains)).replace(str(world.mains_copy), str(copies[named]))))
        segment = world.segment if named != "a-relative-path" else "seg-20260101T000000Z"
    inputs = pin_common.manifest(world.worktree.root, segment)["inputs"]
    apart = {name: value for name, value in inputs.items() if name.startswith(_APART)}
    if named != "another-checkouts":
        assert apart == {}
        return
    [(name, value)] = apart.items()
    assert name == f"{_APART}/{_INSTALLED}"
    assert value["sha256"] == pin_common.manifest(world.main.root, world.segment)["inputs"][_INSTALLED]["sha256"]
    assert pin_common.input_path(world.worktree.root, name, segment) == world.main.root / _INSTALLED
