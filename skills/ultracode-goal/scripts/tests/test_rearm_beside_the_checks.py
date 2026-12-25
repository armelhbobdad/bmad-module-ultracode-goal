#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for `rearm.py` read beside the checks of a story start.

- `test_the_same_entries_are_sound_to_both`: each guard entry the hooks check
  of a story start fails is one `rearm.py` re-arms, and each one it passes is
  one `rearm.py` calls sound; after the re-arm the start passes. In the seeded
  cases `rearm.py` reads the command alone, as it once did.
- `test_the_steps_after_a_re_arm_beside_another_change`: the closing line of a
  re-arm that wrote no pin names the steps that end the failed check, each of
  them needed, and they end it.

Each launch, re-arm and story start goes through the helpers of
`launched_run.py`, `test_rearm.py` and `test_pin_check.py`. Every name and value
is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json

import pytest

from launched_run import _Pinned, _copy_of_scripts
from test_pin_check import _RE_PIN, _TEA_CONFIG, _TYPED, _add, _passes, _start, _start_path_gone, _swap
from test_rearm import _rearm, _settings_file, _words


def _guard_group(settings: dict) -> dict:
    """The group of the PreToolUse hooks UCG's guard stands in."""
    [group] = [group for group in settings["hooks"]["PreToolUse"] if "guard_pretooluse.py" in group["hooks"][0]["command"]]
    return group


def _with_item(**changed):
    """The change that sets the keys `changed` of the guard's item, one whose value is None taken away."""

    def change(settings: dict) -> None:
        [item] = _guard_group(settings)["hooks"]
        item.update(changed)
        for name in [name for name, value in changed.items() if value is None]:
            del item[name]

    return change


def _on(matcher: str | None):
    """The change that puts the guard's group on `matcher`, or takes its matcher away."""

    def change(settings: dict) -> None:
        group = _guard_group(settings)
        group["matcher"] = matcher
        if matcher is None:
            del group["matcher"]

    return change


# Each change of the guard's entry, and whether a guard armed so refuses every call it has to.
_ENTRIES = {
    "as-the-launch-armed-it": (lambda settings: None, True),
    "on-no-matcher": (_on(None), True),
    "on-a-narrower-matcher": (_on("Bash"), False),
    "with-no-on-failure": (_with_item(onFailure=None), False),
    "with-another-on-failure": (_with_item(onFailure="continue"), False),
}
# The line of rearm.py that reads the rest of an entry, and what a seeded copy holds in its place.
_READS_THE_ENTRY = ("named, _entry_faults(settings))", "named, [])")


@pytest.mark.parametrize("case", [*_ENTRIES, "seeded-on-a-narrower-matcher", "seeded-with-no-on-failure"])
def test_the_same_entries_are_sound_to_both(case, launch_repository, tmp_path):
    change, sound = _ENTRIES[case.removeprefix("seeded-")]
    pinned = _Pinned(launch_repository, tmp_path)
    file = _settings_file(launch_repository)
    settings = json.loads(file.read_text(encoding="utf-8"))
    change(settings)
    file.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    held = file.read_bytes()
    assert _start(pinned, "--no-start").out["checks"]["hooks"]["ok"] is sound
    script = pinned.script.with_name("rearm.py")
    if case.startswith("seeded-"):
        script = _copy_of_scripts(tmp_path / "sample-seeded") / "rearm.py"
        _swap(script, *_READS_THE_ENTRY)
        # A copy names its own hook scripts, so it is asked what it reads of the entry and nothing more.
        said = _words(_rearm(launch_repository, script=script, answer="no\n").stderr)
        assert "matcher that leaves tools out" not in said and "onFailure" not in said, said
        return
    done = _rearm(launch_repository, script=script, answer=_TYPED)
    said = _words(done.stderr)
    if sound:
        assert done.returncode == 1 and "the hooks are sound" in said and file.read_bytes() == held, said
        return
    assert done.returncode == 0 and "the hooks are sound" not in said, said
    assert ("matcher that leaves tools out" in said) is ("matcher" in case) and ("onFailure" in said) is ("failure" in case), said
    _passes(_start(pinned))


def _closing(done) -> str:
    assert done.returncode == 0, done.stderr
    return done.stderr.splitlines()[-1]


@pytest.mark.parametrize("left_out", [None, "the-settings-file", "the-second-re-arm"])
def test_the_steps_after_a_re_arm_beside_another_change(left_out, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    file, changed = _settings_file(launch_repository), pinned.repo / _TEA_CONFIG
    armed, as_pinned = file.read_bytes(), changed.read_bytes()
    _add(changed)
    _start_path_gone(pinned)
    said = _closing(_rearm(pinned.fixture, answer=_TYPED))
    steps = (
        f"you take these steps, in this order: put `{_TEA_CONFIG}` back as the pin holds it, put {file} back as it was before "
        "this re-arm, UCG's hook commands included, and type rearm.py again, which then writes a new pin"
    )
    assert steps in said and said.count(_RE_PIN) == 1, said
    pinned.start = json.loads((pinned.state_root / "segments" / pinned.segment / "segment.jsonl").read_text(encoding="utf-8").splitlines()[-1])["start_path"]
    changed.write_bytes(as_pinned)
    if left_out != "the-settings-file":
        file.write_bytes(armed)
    if left_out != "the-second-re-arm":
        done = _rearm(pinned.fixture, answer=_TYPED)
        assert (done.returncode == 0) is (left_out is None), done.stderr
    seen = _start(pinned)
    if left_out is None:
        _passes(seen)
    else:
        # The re-armed file is not the pinned one, and the pinned one's hook commands name the start path that is gone.
        failing = {"the-settings-file": "pin", "the-second-re-arm": "hooks"}[left_out]
        assert (seen.code, seen.failing) == (1, [failing]), seen.out["reasons"]


@pytest.mark.parametrize("change", ["undone", "kept"])
def test_the_steps_where_the_settings_file_itself_was_changed_too(change, launch_repository, tmp_path):
    """The file as it was before the re-arm still holds the other change, so that alone brings no new pin."""
    pinned = _Pinned(launch_repository, tmp_path)
    file = _settings_file(launch_repository)
    armed = file.read_bytes()
    settings = json.loads(armed)
    settings.setdefault("permissions", {})["deny"] = ["Bash(sample-tool:*)"]
    file.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    before = file.read_bytes()
    _start_path_gone(pinned)
    said = _closing(_rearm(pinned.fixture, answer=_TYPED))
    steps = (
        f"you take these steps, in this order: put {file} back as it was before this re-arm, UCG's hook commands included, but "
        "with every other change made in it since the pin undone, and type rearm.py again, which then writes a new pin"
    )
    assert steps in said and said.count(_RE_PIN) == 1, said
    file.write_bytes(armed if change == "undone" else before)
    again = _closing(_rearm(pinned.fixture, answer=_TYPED))
    assert ("wrote a new pin" in again) is (change == "undone") and ("wrote no new pin" in again) is (change == "kept"), again
    if change == "undone":
        pinned.start = json.loads((pinned.state_root / "segments" / pinned.segment / "segment.jsonl").read_text(encoding="utf-8").splitlines()[-1])["start_path"]
        _passes(_start(pinned))


def test_a_re_arm_that_writes_the_pinned_file_again_names_no_step_for_it(launch_repository, tmp_path):
    """The hook commands it wrote are the pinned ones, so the other input put back is all that is left."""
    pinned = _Pinned(launch_repository, tmp_path)
    file, changed = _settings_file(launch_repository), pinned.repo / _TEA_CONFIG
    as_pinned = changed.read_bytes()
    _add(changed)
    settings = json.loads(file.read_text(encoding="utf-8"))
    _on("Bash")(settings)
    file.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    said = _closing(_rearm(pinned.fixture, answer=_TYPED))
    assert "until what differs from the pin is put back as it was or you " in said and "these steps" not in said, said
    changed.write_bytes(as_pinned)
    _passes(_start(pinned))
