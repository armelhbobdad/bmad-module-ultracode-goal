#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the pin check of `preflight_check.py --assert-armed`, which every story start runs.

On a repository a segment launch pinned, the assertion works out the manifest
again and compares it with the pin, and reads the pin itself against what the
segment records say was written. Any difference, and anything it cannot read,
fails the call with a reason that names the ways out.

- `test_mismatch_names_file`: each kind of input the pin holds, changed after a
  story start that passed, fails the next one, which names the file or the
  folder by its path; `test_mismatch_twin`: with the comparison removed, none of
  those changes does. `test_several_changes_at_once_are_all_named`,
  `test_an_input_only_the_pin_holds_is_named`,
  `test_a_personal_skill_is_named_by_a_path_a_person_can_open` and
  `test_a_failed_start_is_no_new_baseline`: the rest of what a difference is.
- `test_mismatch_names_exits`: the ways out, at the story start and in the
  closing line of `rearm.py`. `test_each_way_out_clears_it` and
  `test_a_re_pin_clears_what_both_pin_copies_hold_alike`: each way out a reason
  names, taken, and the start after it passes.
  `test_no_re_pin_clears_an_opt_in_record_altered_alike` and
  `test_no_other_way_out_is_named_where_the_step_log_does_not_read`: where the
  reason says that a re-pin is none.
- `test_removed_altered_unreadable_red`: a pin copy that is gone, altered or does
  not read, both copies altered alike, and an input that does not read;
  `test_unreadable_twin`: with a read failure taken as no difference, the
  unreadable ones pass; `test_a_pipe_at_an_input_ends_the_call` and
  `test_settings_that_are_no_object_end_in_a_failed_check`: neither a pipe in an
  input's place nor settings no reader takes end a start any other way;
  `test_settings_no_reader_takes_are_not_armed_with_no_pin_either`.
  `test_a_changed_input_is_named_beside_a_pin_copy_that_is_gone`,
  `test_a_segment_record_that_does_not_read_is_the_file_to_put_back`,
  `test_a_pipe_at_the_segment_record_ends_the_call`,
  `test_each_fault_of_a_pin_has_its_own_reason` and
  `test_a_folder_elsewhere_fails_until_its_ruling`: the other faults of a pin.
  `test_what_a_stopped_or_a_later_write_leaves_passes`: a sound pin beside
  records that say more than it, and
  `test_a_launch_that_stopped_before_its_tip_record_is_no_fault_of_the_pin`.
- `test_opt_in_differs_is_mismatch`: an opt-in entry removed, added or edited in
  one pin-history copy or in both; `test_a_recorded_opt_in_set_passes`: the ones
  the records carry;
  `test_opt_in_entries_in_another_order_or_number_are_a_mismatch` and
  `test_a_history_copy_with_no_opt_in_entry_is_not_this_checks_to_fault`: the
  edges of what is compared.
- `test_nothing_clears_but_restore_or_repin`: each option, each environment
  variable, every key of the configuration and each entry that might clear the
  check, and the two things that do; `test_no_close_takes_the_kind_of_the_check`.
- `test_undone_change_not_seen`: an input changed and put back between two story
  starts, which the check does not see.
- `test_non_kernel_form_hook_red`, `test_non_kernel_form_hook_twin` and
  `test_non_kernel_form_hook_names_rearm`: on a pinned repository, a UCG hook
  command in another form than the kernel start form that names the latest
  recorded start path; `test_a_hook_that_is_missing_leaves_the_two_in_no_form`.
- `test_mismatch_says_escalate_first`: every reason of the check says that the
  story is escalated before any other reason is fixed, and stands ahead of them.
- `test_where_no_pin_is_read`: a repository with no pin, a folder in no
  repository, and the errors that leave open which of them it is.

Each launch runs on the shared launch fixture, `launch_repository` in
`conftest.py`, through `launched_run.py`, and each story start in the kernel
start form below a process named `claude` the test starts. A twin is a copy of
the kernel with one line changed, in a temporary folder. What the check adds to
the kernel is read inside the tests alone. Every name, key and value is
invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import tomllib
from pathlib import Path
from typing import NamedTuple

import pytest

from launched_run import _FIRST, _KERNEL_FLAGS, _LATER, _Pinned, _SCRIPTS, _SECOND, _THIRD, _copy_of_scripts, _records, _stand_in
from test_assert_armed_kernel_form import _HOOK_ENV, _asserted, _eight_x_settings, _with_hook_env
from test_broken_state import (
    _COPY,
    _HISTORY,
    _common,
    _edit_pin,
    _elsewhere,
    _is_a_pipe,
    _launched,
    _leads_nowhere,
    _places,
    _ruled,
    pin,  # noqa: F401  (a fixture)
)
from test_pin_break import _ASKED, _broken, _digest, _histories, _recorded, _segment_file
from test_rearm import _TYPED, _eight_x_command, _kernel_form, _quoted, _rearm, _with_found, _without_run_values
from test_resolve_write import _by_hand, _declaration, _entries, _launches, _log, _write

_GUARD, _STOP = "guard_pretooluse.py", "budget_stop.py"
# A start that waits on a pipe ends the test here: one start takes well under a second.
_LIMIT = 60
_TEA_CONFIG = "_bmad/tea/config.yaml"
_TEA_RULE = ".claude/skills/bmad-testarch-trace"
_SETTINGS = ".claude/settings.local.json"
_HEX = re.compile(r"[0-9a-f]{64}")
# The kind of the check, as a RED id starts with it, and an id of that kind.
_KIND = "pin-mismatch"
# The checks a pin pair the pin library reads as broken fails: this one, and the one of a damaged pin with its own reason.
_BROKEN_PAIR = ["pin", "damaged_pin"]
_RED_ID = f"{_KIND}:_bmad-output/implementation-artifacts/{_FIRST}.md:0123456789ab"
# What every reason of the check ends with, and the re-pin it names, each in the words an operator reads.
_ESCALATE_FIRST = (
    "Escalate the story about to be driven before fixing any other reason this assertion names, as execute.md's "
    "re-assertion sweep says: a hooks re-merge waits for the resume after the operator's fix"
)
_RE_PIN = "re-pin at a story boundary, through the pin break or the boundary declaration in `/ucg-resolve`"
# The same where the segment had its one pin break.
_DECLARATION_ALONE = "re-pin at a story boundary, through the boundary declaration in `/ucg-resolve`, the segment {segment} having had its one pin break"
# The one left where the pin names a segment whose record is gone, which no boundary declaration ends.
_PIN_BREAK_ALONE = "re-pin at a story boundary, through the pin break in `/ucg-resolve`"
_ONE_PIN_BREAK = "(a segment takes one pin break)"
_BROKEN_RULING = "a broken-state ruling in the step log"

# Each line of preflight_check.py a twin changes, and what it holds in its place.
_NO_COMPARISON = ('pin_common.differences(pinned["manifest"], current)', "[]")
_UNREAD_PIN_PASSES = ("return None, f\"it cannot be read: {item['reason']}\"", "return None, None")
_UNREAD_INPUT_PASSES = ("return {**check, _UNREAD: str(unread), \"ok\": False}", "return check")
_ANY_FORM_PASSES = (
    'problem = _kernel_command_problem(entry["command"], script, place.start, place.common_dir)',
    "problem = None",
)


class _Seen(NamedTuple):
    """One `--assert-armed` call: its exit code, what it printed (None for nothing) and its stderr."""

    code: int
    out: dict | None
    err: str

    @property
    def check(self) -> dict:
        """What the pin check read."""
        assert "pin" in self.out["checks"], "the manifest holds no pin check"
        return self.out["checks"]["pin"]

    @property
    def failing(self) -> list[str]:
        return [name for name, check in self.out["checks"].items() if isinstance(check, dict) and check.get("ok") is False]

    @property
    def said(self) -> list[str]:
        """The reasons of the pin check."""
        return [reason for reason in self.out["reasons"] if reason.startswith(_KIND)]


def _start(
    pinned, *more: str, story: str | None = _FIRST, scripts: Path = _SCRIPTS, env: dict | None = None, repo: Path | None = None
) -> _Seen:
    """The `--assert-armed` call that starts `story`, in the kernel start form, with its handoff slot. What it prints is
    one JSON document or nothing."""
    repo = pinned.repo if repo is None else repo
    named = ["--project-root", str(repo), "--impl-artifacts", "{project-root}/_bmad-output/implementation-artifacts"]
    asked = [*named, "--assert-armed", *(() if story is None else ("--story", story)), *more]
    argv = [pinned.start, *_KERNEL_FLAGS, str(scripts / "preflight_check.py"), *asked]
    done = subprocess.run(
        _stand_in().handed(pinned.tmp_path, repo, argv, 4),
        cwd=repo,
        env=_without_run_values(pinned.fixture.env) if env is None else env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=_LIMIT,
    )
    assert "Traceback" not in done.stderr, done.stderr
    return _Seen(done.returncode, json.loads(done.stdout) if done.stdout else None, done.stderr)


def _passes(seen: _Seen) -> None:
    """The check that the start is armed and its pin check read the pin."""
    assert (seen.code, seen.out["armed"], seen.out["reasons"], seen.failing) == (0, True, [], []), seen.out["reasons"]
    assert (seen.check["asked"], seen.check["ok"]) == (True, True), seen.check


def _twin(tmp_path: Path, *changes: tuple[str, str]) -> Path:
    """The scripts folder of a copy of the kernel with each of `changes` made in its preflight_check.py."""
    scripts = _copy_of_scripts(tmp_path / f"sample-twin-{len(list(tmp_path.glob('sample-twin-*')))}")
    source = scripts / "preflight_check.py"
    text = source.read_text(encoding="utf-8")
    for old, new in changes:
        assert text.count(old) == 1, f"preflight_check.py holds {old!r} {text.count(old)} times, not once"
        text = text.replace(old, new)
    source.write_text(text, encoding="utf-8")
    return scripts


def _add(path: Path, text: str = "sample words\n") -> None:
    """`text` at the end of the file at `path`, made where it is absent."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as out:
        out.write(text)


def _under(name: str):
    return lambda pinned: pinned.repo / name


def _plan_rows(pinned) -> Path:
    return pinned.state_root / "segments" / pinned.segment / "plan-rows-launch.jsonl"


def _config_dir(pinned) -> Path:
    return pinned.tmp_path / "sample-claude-config"


# Each kind of input the pin holds: its name in the manifest, the file or the folder a reason names, and the file a change
# writes, below it where it is a folder.
_CHANGES = {
    "a-file-of-the-ucg-copy-in-the-skills-folder": (".claude/skills/ucg-dev-story", _under(".claude/skills/ucg-dev-story"), "SKILL.md"),
    "a-file-of-the-ucg-copy-under-bmad": ("_bmad/ucg", _under("_bmad/ucg"), "sample-skill/SKILL.md"),
    "a-tea-rule": (_TEA_RULE, _under(_TEA_RULE), "resources/knowledge/sample-rule.md"),
    "teas-config": (_TEA_CONFIG, _under(_TEA_CONFIG), None),
    "the-shared-ucg-configuration-layer": ("_bmad/custom/ultracode-goal.toml", _under("_bmad/custom/ultracode-goal.toml"), None),
    "the-personal-ucg-configuration-layer": ("_bmad/custom/ultracode-goal.user.toml", _under("_bmad/custom/ultracode-goal.user.toml"), None),
    "a-customization-layer-of-a-skill-a-run-invokes": ("_bmad/custom/ucg-dev-story.toml", _under("_bmad/custom/ucg-dev-story.toml"), None),
    "a-bmad-config-file-a-skill-reads": ("_bmad/bmm/config.yaml", _under("_bmad/bmm/config.yaml"), None),
    "the-project-settings-file": (".claude/settings.json", _under(".claude/settings.json"), None),
    "the-plan-row-record": ("plan-row-record", _plan_rows, None),
    "a-personal-skill-under-the-home-folder": (
        "personal-skills/bmad-testarch-nfr",
        lambda pinned: Path(pinned.fixture.env["HOME"]) / ".claude" / "skills" / "bmad-testarch-nfr",
        "SKILL.md",
    ),
    "a-personal-skill-under-the-claude-config-dir": (
        "personal-skills/ucg-create-story",
        lambda pinned: _config_dir(pinned) / "skills" / "ucg-create-story",
        "SKILL.md",
    ),
}
_RELOCATED = "a-personal-skill-under-the-claude-config-dir"
# The case about the folder a start looks in where CLAUDE_CONFIG_DIR is not set.
_AT_HOME = "a-personal-skill-under-the-home-folder"


def _change(pinned, case: str) -> None:
    """The change of `case`, made in the file it writes."""
    _name, named, below = _CHANGES[case]
    _add(named(pinned) / below if below else named(pinned))


def _environment(pinned, case: str) -> dict:
    """The environment of a start of `case`: the relocated personal skills folder's where the case is about that one, and
    no CLAUDE_CONFIG_DIR where it is about the one below the home folder, a stand-in."""
    env = _without_run_values(pinned.fixture.env)
    if case == _AT_HOME:
        env.pop("CLAUDE_CONFIG_DIR", None)
    return dict(env, CLAUDE_CONFIG_DIR=str(_config_dir(pinned))) if case == _RELOCATED else env


def _unnamed(seen: _Seen, pinned, cases: list[str]) -> list[str]:
    """What the start `seen` fails to say of the changes `cases`, in the manifest's order: each input, the file or folder
    it is, the hash pinned and the hash now, in the check's fields, and each path in its one reason."""
    problems = [] if (seen.code, seen.out["armed"]) == (1, False) else ["the start passed"]
    check = seen.out["checks"].get("pin") or {"differences": []}
    wanted = [(_CHANGES[case][0], str(_CHANGES[case][1](pinned))) for case in cases]
    held = [(item["input"], item["path"]) for item in check["differences"]]
    if held != wanted:
        problems.append(f"the check holds {held}, not {wanted}")
    problems += [
        f"{item['input']}: hashes {item['pinned']!r} and {item['current']!r}"
        for item in check["differences"]
        if not (_HEX.fullmatch(item["pinned"]) and _HEX.fullmatch(item["current"]) and item["pinned"] != item["current"])
    ]
    if len(seen.said) != 1:
        return [*problems, f"{len(seen.said)} reasons"]
    folders = [case for case in cases if _CHANGES[case][2]]
    problems += [f"the reason leaves out {path}" for _name, path in wanted if path not in seen.said[0]]
    if ("one hash for each folder" in seen.said[0]) is not bool(folders):
        problems.append("the reason speaks of folders" if not folders else "the reason does not say why it names a folder")
    return problems


# ---------------------------------------------------------------------------
# A changed input
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("case", list(_CHANGES))
def test_mismatch_names_file(case, launch_repository, tmp_path):
    fixture = launch_repository
    if case == _RELOCATED:
        fixture.env = dict(fixture.env, CLAUDE_CONFIG_DIR=str(tmp_path / "sample-claude-config"))
    pinned = _Pinned(fixture, tmp_path)
    assert ("CLAUDE_CONFIG_DIR" in _environment(pinned, case)) is (case != _AT_HOME)
    _passes(_start(pinned, env=_environment(pinned, case)))
    _change(pinned, case)
    seen = _start(pinned, story=_SECOND, env=_environment(pinned, case))
    assert _unnamed(seen, pinned, [case]) == []
    # Nothing else fails, and the start is recorded with what the check read.
    assert seen.failing == ["pin"] and seen.out["reasons"] == seen.said
    entry = pinned.created()[-1]
    assert (entry["story"], entry["reds"]) == (_SECOND, [{"check": "pin", "inputs": seen.check}])


def test_mismatch_twin(launch_repository, tmp_path):
    pinned, scripts = _Pinned(launch_repository, tmp_path), _twin(tmp_path, _NO_COMPARISON)
    for case in _CHANGES:
        _change(pinned, case)
        seen = _start(pinned, scripts=scripts, env=_environment(pinned, case))
        _passes(seen)
        assert "the start passed" in _unnamed(seen, pinned, [case])


def test_several_changes_at_once_are_all_named(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    cases = [case for case in _CHANGES if case != _RELOCATED]
    for case in cases:
        _change(pinned, case)
    order = [name for name in json.loads((pinned.copies / "pin.json").read_bytes())["manifest"]]
    held = [item["input"] for item in _start(pinned).check["differences"]]
    # In one order at every start, and the one the reason holds.
    seen = _start(pinned)
    assert [item["input"] for item in seen.check["differences"]] == held and sorted(held) == sorted(_CHANGES[case][0] for case in cases)
    assert set(held) <= set(order)
    in_order = sorted(cases, key=lambda case: held.index(_CHANGES[case][0]))
    assert _unnamed(seen, pinned, in_order) == []


@pytest.mark.parametrize("case", ["one-that-is-gone", "one-the-code-no-longer-lists"])
def test_an_input_only_the_pin_holds_is_named(case, launch_repository, tmp_path):
    scripts = _SCRIPTS if case == "one-that-is-gone" else _twin(tmp_path)
    pinned = _Pinned(launch_repository, tmp_path, scripts)
    if case == "one-that-is-gone":
        (pinned.repo / _TEA_CONFIG).unlink()
    else:
        library = scripts / "lib" / "pin_common.py"
        text = library.read_text(encoding="utf-8")
        assert text.count("    inputs.append(_TEA_CONFIGURATION)\n") == 1
        library.write_text(text.replace("    inputs.append(_TEA_CONFIGURATION)\n", ""), encoding="utf-8")
    seen = _start(pinned, scripts=scripts)
    [item] = seen.check["differences"]
    path = str(pinned.repo / _TEA_CONFIG)
    assert (item["input"], item["path"], bool(item["pinned"])) == (_TEA_CONFIG, path, True)
    assert (item["current"] is None) is (case != "one-that-is-gone")
    [reason] = seen.said
    said = "it is gone" if case == "one-that-is-gone" else "this release of UCG hashes no such input"
    assert f"{path} ({said})" in reason, reason
    # A re-arm lists it too, with what the pin holds and what it is now.
    _start_path_gone(pinned)
    listed = _rearm(pinned.fixture, script=scripts / "rearm.py", answer="no\n").stderr
    assert f"  {_TEA_CONFIG}: pinned {item['pinned']}, now {item['current'] or 'none'}\n" in listed, listed


@pytest.mark.parametrize("case", ["a-relative-claude-config-dir", "no-home-folder"])
def test_a_personal_skill_is_named_by_a_path_a_person_can_open(case, tmp_path, monkeypatch):
    _records()
    from lib import pin_common

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", "sample-claude-config")
    path = tmp_path / "sample-claude-config" / "skills" / "ucg-dev-story"
    if case == "no-home-folder":
        monkeypatch.setattr(pin_common, "personal_skills_folder", lambda: None)
        path = "~/.claude/skills/ucg-dev-story"
    assert str(pin_common.input_path(tmp_path, "personal-skills/ucg-dev-story", _LATER)) == str(path)


def test_a_failed_start_is_no_new_baseline(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    _change(pinned, "a-tea-rule")
    first, *later = [_start(pinned, story=story) for story in (_FIRST, _FIRST, _SECOND)]
    assert _unnamed(first, pinned, ["a-tea-rule"]) == []
    assert [(seen.code, seen.check, seen.said) for seen in later] == [(1, first.check, first.said)] * 2


# ---------------------------------------------------------------------------
# The ways out
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("place", ["the-story-start", "rearms-closing-line"])
def test_mismatch_names_exits(place, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    _change(pinned, "teas-config")
    if place == "the-story-start":
        [said] = _start(pinned).said
        assert "restore" in said and said.count(_RE_PIN) == 1, said
        # No way out that does not clear a difference.
        assert "broken-state" not in said and "rearm.py" not in said, said
        return
    _start_path_gone(pinned)
    done = _rearm(pinned.fixture, answer=_TYPED)
    assert done.returncode == 0, done.stderr
    closing = done.stderr.splitlines()[-1]
    assert f"`{_TEA_CONFIG}`" in closing and "wrote no new pin" in closing, closing
    assert f"The next story start shows this as a failed check, {_KIND}" in closing and closing.count(_RE_PIN) == 1, closing


def _start_path_gone(pinned) -> None:
    """The recorded start path removed, and another interpreter on PATH for a re-arm to find."""
    os.unlink(pinned.start)
    pinned.fixture.env, _found = _with_found(pinned.fixture, pinned.tmp_path, pinned.fixture.env)


def _with_opt_in(pinned, names=("sample-one",), *, last: bool = False) -> str:
    """One entry of class `opt-in` in both pin-history copies, before every other or `last`, and an entry of the current
    segment's record that carries its hash, as the launch that writes one leaves it; the line."""
    entry = {"schema": 1, "class": "opt-in", "reason": "sample-reason", "entries": list(names), "segment": pinned.segment}
    line = json.dumps(entry, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    for path in _histories(pinned):
        held = path.read_text(encoding="utf-8")
        path.write_text(held + line if last else line + held, encoding="utf-8")
    carrier = {"schema": 1, "entry": "sample-carrier", "pin_history_hashes": [_digest(entry)]}
    _add(_segment_file(pinned), json.dumps(carrier) + "\n")
    return line


def _swap(path: Path, old: str, new: str) -> None:
    """The file at `path` with `old`, which it holds once, replaced by `new`."""
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, (path, old)
    path.write_text(text.replace(old, new), encoding="utf-8")


def _put_back(path: Path, change) -> tuple:
    """`change` made at `path`, and the function that puts back the bytes it held."""
    held = path.read_bytes()
    change(path)
    return lambda: path.write_bytes(held)


def _altered_alike(pinned, **fields) -> None:
    for kind in ("pin-copy-1", "pin-copy-2"):
        _edit_pin(_places(pinned)[kind], **fields)


def _half_written(pinned) -> None:
    """The pin as a segment launch leaves it that stopped between its two writes of a pin copy: the later segment's record
    holds no `launch` entry, pin copy 1 is its pin, pin copy 2 the earlier one, and no history copy holds its entry."""
    copy_2, histories = _places(pinned)["pin-copy-2"], _histories(pinned)
    earlier, held = copy_2.read_bytes(), [path.read_bytes() for path in histories]
    _by_hand(pinned, json.dumps(_declaration(7)) + "\n")
    pinned.segment = _launches(pinned)["segment"]
    _log(pinned).unlink()
    copy_2.write_bytes(earlier)
    for path, data in zip(histories, held):
        path.write_bytes(data)
    record = _segment_file(pinned)
    lines = record.read_text(encoding="utf-8").splitlines(keepends=True)
    assert json.loads(lines[-1])["entry"] == "launch"
    record.write_text("".join(lines[:-1]), encoding="utf-8")


def _cut_short_between_the_histories(pinned) -> None:
    """A later segment whose launch stopped between its two writes of an opt-in entry, before it wrote the pin."""
    _a_later_segment_cut_short(pinned)
    pinned.segment = _LATER
    _swap(_histories(pinned)[1], _with_opt_in(pinned, last=True), "")


def _declare(pinned) -> None:
    pinned.launched(_write(pinned, "End the segment here.\n", kind="boundary-declaration"))


_DUE = "the segment launch that is due"
# The ways out taken from a pin pair the pin library reads as broken.
_OUT_OF_A_BROKEN_PAIR = {
    "a-pin-copy-put-back",
    "a-broken-state-ruling-over-a-pin-copy-that-is-gone",
    "the-due-launch-of-a-ruling-that-waits",
    "the-due-launch-over-a-pin-a-launch-left-half-written",
}
# Each way out: what fails the check, words its reason must hold, words it must not, and what the operator then does.
_WAYS_OUT = {
    "an-input-put-back": (
        lambda p: _put_back(p.repo / _TEA_CONFIG, _add),
        ["restore"],
        [_BROKEN_RULING, _DUE],
        lambda p, undo: undo(),
    ),
    "a-pin-break-that-takes-a-changed-input": (
        lambda p: _add(p.repo / _TEA_CONFIG),
        [_RE_PIN],
        [_BROKEN_RULING, _DUE],
        lambda p, _: (_recorded(p), _launches(p)),
    ),
    "a-boundary-declaration-that-takes-a-changed-input": (
        lambda p: _add(p.repo / _TEA_CONFIG),
        [_RE_PIN],
        [_BROKEN_RULING, _DUE],
        lambda p, _: (_declare(p), _launches(p)),
    ),
    "a-pin-copy-put-back": (
        lambda p: _put_back(_places(p)["pin-copy-1"], Path.unlink),
        ["put the file back as it was, outside the session", _BROKEN_RULING],
        [_RE_PIN, _DUE],
        lambda p, undo: undo(),
    ),
    "a-broken-state-ruling-over-a-pin-copy-that-is-gone": (
        lambda p: _places(p)["pin-copy-2"].unlink(),
        ["put the file back as it was", _BROKEN_RULING],
        [_RE_PIN, _DUE],
        lambda p, _: (_ruled(p, _COPY), _launched(p)),
    ),
    "the-due-launch-of-a-ruling-that-waits": (
        lambda p: (_places(p)["pin-copy-2"].unlink(), _ruled(p, _COPY)),
        [_DUE],
        [_RE_PIN, "the broken-state ruling in `/ucg-resolve`"],
        lambda p, _: _launched(p),
    ),
    "the-due-launch-over-a-pin-a-launch-left-half-written": (
        _half_written,
        [_DUE],
        [_RE_PIN, _BROKEN_RULING],
        lambda p, _: _launches(p),
    ),
    "a-pin-break-over-pin-copies-altered-alike": (
        lambda p: _altered_alike(p, pin_digest="0" * 64),
        ["put the files back as they were", _RE_PIN],
        [_BROKEN_RULING, _DUE],
        lambda p, _: (_recorded(p), _launches(p)),
    ),
    "a-boundary-declaration-over-pin-copies-altered-alike": (
        lambda p: _altered_alike(p, pin_digest="0" * 64),
        ["put the files back as they were", _RE_PIN],
        [_BROKEN_RULING, _DUE],
        lambda p, _: (_declare(p), _launches(p)),
    ),
    "a-pin-break-that-levels-the-opt-in-record": (
        lambda p: _swap(_histories(p)[1], _with_opt_in(p, last=True), ""),
        ["put the file back as it was", _RE_PIN],
        [_BROKEN_RULING, _DUE],
        lambda p, _: (_recorded(p), _launches(p)),
    ),
    "the-due-launch-that-levels-the-opt-in-record": (
        _cut_short_between_the_histories,
        [_DUE],
        [_RE_PIN, _BROKEN_RULING, "put the file back"],
        lambda p, _: _launches(p),
    ),
    "a-broken-state-ruling-over-an-opt-in-record-with-no-copy-kept": (
        lambda p: [_swap(path, line, "") for line in [_with_opt_in(p)] for path in _histories(p)],
        ["put the files back as they were", "no re-pin clears this", "move one of the two aside", _BROKEN_RULING],
        [_RE_PIN, _DUE],
        lambda p, _: (_histories(p)[1].rename(p.tmp_path / "sample-aside.jsonl"), _ruled(p, _COPY), _launched(p)),
    ),
}


@pytest.mark.parametrize("case", list(_WAYS_OUT))
def test_each_way_out_clears_it(case, pin):  # noqa: F811
    pinned = pin()
    fail, holds, lacks, take = _WAYS_OUT[case]
    undo = fail(pinned)
    seen = _start(pinned)
    assert (seen.code, seen.failing) == (1, _BROKEN_PAIR if case in _OUT_OF_A_BROKEN_PAIR else ["pin"]), seen.out["reasons"]
    said = " ".join(seen.said)
    assert [words for words in holds if words not in said] == [] and [words for words in lacks if words in said] == [], said
    take(pinned, undo)
    _passes(_start(pinned, story=_SECOND))


# Each damage both pin copies take alike, which the pin library reads as a sound pair, with a re-pin that clears it: all but
# the pin break of a segment that has had its one, and the declaration that would end a segment whose record is gone.
_ALIKE = {
    f"{damage}-{name}": (damage, make)
    for name, make in {"by-a-pin-break": lambda p: _recorded(p), "by-a-boundary-declaration": lambda p: _declare(p)}.items()
    for damage in (
        "both-altered-alike-in-an-inputs-hash",
        "both-holding-no-manifest",
        "both-naming-another-segment",
        "both-naming-no-segment",
        "both-put-back-to-an-earlier-pin",
    )
    if (damage, name) not in {("both-naming-another-segment", "by-a-boundary-declaration"), ("both-put-back-to-an-earlier-pin", "by-a-pin-break")}
}


@pytest.mark.parametrize("case", list(_ALIKE))
def test_a_re_pin_clears_what_both_pin_copies_hold_alike(case, pin):  # noqa: F811
    pinned = pin()
    damage, re_pin = _ALIKE[case]
    _DAMAGED[damage][0](pinned)
    [said] = _start(pinned).said
    # The one of the two re-pins that is open where the other is not: a segment has one pin break, and one with no record ends by none.
    alone = {
        "both-naming-another-segment": f"{_PIN_BREAK_ALONE} {_ONE_PIN_BREAK}",
        "both-put-back-to-an-earlier-pin": f"through the boundary declaration in `/ucg-resolve`, the segment {pinned.segment} having had its one pin break",
    }.get(damage)
    assert "put the files back as they were" in said and (alone or f"{_RE_PIN} {_ONE_PIN_BREAK}") in said, said
    assert (_RE_PIN in said) is (alone is None), said
    re_pin(pinned)
    _launches(pinned)
    _passes(_start(pinned, story=_SECOND))


@pytest.mark.parametrize("case", ["a-pin-break", "a-boundary-declaration-and-its-new-segment"])
def test_no_re_pin_clears_an_opt_in_record_altered_alike(case, pin):  # noqa: F811
    pinned = pin()
    line = _with_opt_in(pinned)
    for path in _histories(pinned):
        _swap(path, line, "")
    before = _start(pinned)
    _recorded(pinned) if case == "a-pin-break" else _declare(pinned)
    launched = _launches(pinned)["segment"]
    assert (launched == pinned.segment) is (case == "a-pin-break")
    after = _start(pinned)
    assert (before.failing, after.failing) == (["pin"], ["pin"]) and after.check["faults"] == before.check["faults"]


# ---------------------------------------------------------------------------
# A pin that is gone, altered or does not read, and an input that does not read
# ---------------------------------------------------------------------------


def _is_a_folder(path: Path) -> None:
    path.unlink()
    path.mkdir()


def _leads_to_itself(path: Path) -> None:
    path.unlink()
    path.symlink_to(path.name)


def _manifest_with(pinned, **changed) -> dict:
    """The manifest the pin holds, with `changed` in it: `input` and `sha256`."""
    held = json.loads(_places(pinned)["pin-copy-1"].read_bytes())["manifest"]
    return {**held, changed["input"]: changed["sha256"]}


def _forged(pinned) -> None:
    """A changed input taken into both pin copies alike, with the digest of the manifest they then hold."""
    _add(pinned.repo / _TEA_CONFIG)
    [item] = _start(pinned).check["differences"]
    manifest = _manifest_with(pinned, input=_TEA_CONFIG, sha256=item["current"])
    _records()
    from lib import record_io

    _altered_alike(pinned, manifest=manifest, pin_digest=record_io.canonical_hash(manifest))


def _rolled_back(pinned) -> None:
    """Both pin copies as they were before the segment's pin break, and the input it took as it was then."""
    copies = [_places(pinned)[kind] for kind in ("pin-copy-1", "pin-copy-2")]
    earlier = copies[0].read_bytes()
    _broken(pinned)
    _passes(_start(pinned))
    (pinned.repo / "_bmad" / "custom" / "ultracode-goal.toml").unlink()
    for path in copies:
        path.write_bytes(earlier)


def _names_no_state_root(path: Path) -> None:
    _edit_pin(path, state_root=None)


def _names_a_folder_elsewhere(path: Path) -> None:
    _edit_pin(path, common_dir="/sample/other/.git")


_BOTH = ("pin-copy-1", "pin-copy-2")
# JSON nested past what Python's reader takes.
_NESTED = "[" * 200_000 + "]" * 200_000 + "\n"
_ONE_HASH = {"input": _TEA_CONFIG, "sha256": "0" * 64}
# Each damage to the pin: what is done, and each file the check then faults with words of the fault.
_DAMAGED = {
    "pin-copy-1-removed": (lambda p: _places(p)["pin-copy-1"].unlink(), {"pin-copy-1": "it is absent"}),
    "pin-copy-2-removed": (lambda p: _places(p)["pin-copy-2"].unlink(), {"pin-copy-2": "it is absent"}),
    "both-pin-copies-removed-with-the-histories-left": (
        lambda p: [_places(p)[kind].unlink() for kind in _BOTH],
        dict.fromkeys(_BOTH, "it is absent"),
    ),
    "pin-copy-1-altered": (
        lambda p: _edit_pin(_places(p)["pin-copy-1"], manifest=_manifest_with(p, **_ONE_HASH)),
        {"pin-copy-1": "not the digest of the manifest it holds"},
    ),
    "pin-copy-2-altered": (
        lambda p: _edit_pin(_places(p)["pin-copy-2"], manifest=_manifest_with(p, **_ONE_HASH)),
        {"pin-copy-2": "not the digest of the manifest it holds"},
    ),
    "pin-copy-2-with-another-time": (
        lambda p: _edit_pin(_places(p)["pin-copy-2"], written_at="2026-01-01T00:00:09Z"),
        dict.fromkeys(_BOTH, "the two pin copies differ"),
    ),
    "both-altered-alike-in-an-inputs-hash": (
        lambda p: _altered_alike(p, manifest=_manifest_with(p, **_ONE_HASH)),
        dict.fromkeys(_BOTH, "not the digest of the manifest it holds"),
    ),
    "both-altered-alike-with-the-digest-of-what-they-hold": (_forged, dict.fromkeys(_BOTH, "holds no pin of its digest")),
    "both-holding-no-manifest": (lambda p: _altered_alike(p, manifest=None), dict.fromkeys(_BOTH, "it holds no manifest")),
    "both-naming-another-segment": (lambda p: _altered_alike(p, segment=_LATER), dict.fromkeys(_BOTH, "is absent")),
    "both-naming-no-segment": (lambda p: _altered_alike(p, segment="../sample"), dict.fromkeys(_BOTH, "it names no segment")),
    "both-put-back-to-an-earlier-pin": (_rolled_back, dict.fromkeys(_BOTH, "a later pin was written")),
    "a-folder-at-pin-copy-1": (lambda p: _is_a_folder(_places(p)["pin-copy-1"]), {"pin-copy-1": "it cannot be read: Is a directory"}),
    "a-folder-at-pin-copy-2": (lambda p: _is_a_folder(_places(p)["pin-copy-2"]), {"pin-copy-2": "it cannot be read: Is a directory"}),
    "pin-copy-1-that-is-no-json": (
        lambda p: _places(p)["pin-copy-1"].write_text("{a damaged sample\n", encoding="utf-8"),
        {"pin-copy-1": "it cannot be read: it holds no pin UCG reads"},
    ),
    "pin-copy-2-nested-past-what-a-reader-takes": (
        lambda p: _places(p)["pin-copy-2"].write_text(_NESTED, encoding="utf-8"),
        {"pin-copy-2": "it cannot be read: it holds no pin UCG reads"},
    ),
    "pin-copy-1-that-names-no-state-root": (
        lambda p: _names_no_state_root(_places(p)["pin-copy-1"]),
        {"pin-copy-1": "it cannot be read: it holds no pin UCG reads"},
    ),
    "a-pipe-at-pin-copy-1": (lambda p: _is_a_pipe(_places(p)["pin-copy-1"]), {"pin-copy-1": "it cannot be read: it is no regular file"}),
    "a-pipe-at-pin-copy-2": (lambda p: _is_a_pipe(_places(p)["pin-copy-2"]), {"pin-copy-2": "it cannot be read: it is no regular file"}),
    "a-link-that-leads-nowhere-at-pin-copy-2": (
        lambda p: _leads_nowhere(_places(p)["pin-copy-2"]),
        {"pin-copy-2": "it cannot be read: it is a link that leads nowhere"},
    ),
    "pin-copy-2-of-another-repository": (
        lambda p: _names_a_folder_elsewhere(_places(p)["pin-copy-2"]),
        {"pin-copy-2": "it serves the git common dir /sample/other/.git"},
    ),
}
_NO_PIN_PROVEN = {
    "both-pin-copies-removed-with-the-histories-left",
    *(case for case in _DAMAGED if case.startswith("both-")),
}
# The damages both copies took alike, which the pin library reads as a sound pair: the pin check alone finds those.
_READ_AS_SOUND = {case for case in _NO_PIN_PROVEN if not case.startswith("both-pin-copies-removed")}
_UNREAD_INPUTS = {
    "teas-config-a-link-to-itself": lambda p: p.repo / _TEA_CONFIG,
    "the-plan-row-record-a-link-to-itself": _plan_rows,
}
_NEWER = {"pin-copy-1-of-a-newer-release": "pin-copy-1", "pin-copy-2-of-a-newer-release": "pin-copy-2"}


def _untold(seen: _Seen, pinned, case: str) -> list[str]:
    """What the start `seen` fails to say of the damage `case`."""
    broken = case in _DAMAGED and case not in _READ_AS_SOUND
    failing = _BROKEN_PAIR if broken or case in _NEWER else ["pin"]
    problems = [] if (seen.code, seen.out["armed"], seen.failing) == (1, False, failing) else [f"the start passed, or {seen.failing} fail"]
    check = seen.out["checks"].get("pin") or {"faults": [], "unread": None}
    # Beside its own reasons, a broken pair has the one of a damaged pin, and no other damage has one.
    others = [reason.partition(":")[0] for reason in seen.out["reasons"] if reason not in seen.said]
    if not seen.said or others != (["damaged-pin"] if broken else []):
        problems.append(f"the reasons are {seen.out['reasons']}")
    said = " ".join(seen.said)
    if case in _DAMAGED:
        wanted = _DAMAGED[case][1]
        held = {item["witness"]: item for item in check["faults"]}
        if list(held) != list(wanted) or len(check["faults"]) != len(wanted):
            return [*problems, f"it faults {check['faults']}, not {list(wanted)}"]
        for kind, words in wanted.items():
            path = str(_places(pinned)[kind])
            if held[kind]["path"] != path or words not in held[kind]["fault"]:
                problems.append(f"it says {held[kind]} of {path}, not {words!r}")
            if path not in said or held[kind]["fault"] not in said:
                problems.append(f"the reason leaves out {path}, or what is wrong with it")
        if ("no input could be compared" in said) is not (case in _NO_PIN_PROVEN):
            problems.append("the reason says of the inputs what is not so")
        return problems
    path = str(_places(pinned)[_NEWER[case]] if case in _NEWER else _UNREAD_INPUTS[case](pinned))
    words = "a newer UCG release wrote" if case in _NEWER else "cannot be read (Too many levels of symbolic links)"
    if any(text is None or path not in text or words not in text for text in (check["unread"], said)):
        problems.append(f"it says {check['unread']!r}, and {said!r}")
    if case in _UNREAD_INPUTS and ("make it readable again" not in said or "a segment launch refuses on it too" not in said or _RE_PIN in said):
        problems.append("the way out is not the one that works")
    if "nothing else could be compared" not in said:
        problems.append("the reason does not say that nothing else was compared")
    return problems


@pytest.mark.parametrize("case", [*_DAMAGED, *_UNREAD_INPUTS, *_NEWER])
def test_removed_altered_unreadable_red(case, pin):  # noqa: F811
    pinned = pin()
    more = ()
    if case in _DAMAGED:
        _DAMAGED[case][0](pinned)
    elif case in _NEWER:
        _edit_pin(_places(pinned)[_NEWER[case]], schema=2)
        # A start that would record an entry ends at pin copy 1 with the release named, and prints no manifest.
        more = ("--no-start",)
        if _NEWER[case] == "pin-copy-1":
            recorded = _start(pinned)
            assert (recorded.code, recorded.out) == (1, None) and "a newer UCG release wrote" in recorded.err
    else:
        _leads_to_itself(_UNREAD_INPUTS[case](pinned))
    assert _untold(_start(pinned, *more), pinned, case) == []


@pytest.mark.parametrize("case", ["the-pin", "an-input"])
def test_unreadable_twin(case, pin, tmp_path):  # noqa: F811
    pinned = pin()
    if case == "the-pin":
        scripts, damages = _twin(tmp_path, _UNREAD_PIN_PASSES), ["pin-copy-1-that-is-no-json", "a-folder-at-pin-copy-2", "a-pipe-at-pin-copy-1"]
    else:
        scripts, damages = _twin(tmp_path, _UNREAD_INPUT_PASSES), list(_UNREAD_INPUTS)
    for damage in damages:
        if damage in _DAMAGED:
            kind = next(iter(_DAMAGED[damage][1]))
            held = _places(pinned)[kind].read_bytes()
            _DAMAGED[damage][0](pinned)
        else:
            kind, held = None, None
            _leads_to_itself(_UNREAD_INPUTS[damage](pinned))
        seen = _start(pinned, scripts=scripts)
        # The check of a damaged pin is another one, which a pin copy that does not read still fails.
        left = ["damaged_pin"] if damage in _DAMAGED else []
        assert (seen.code, seen.failing, seen.check["ok"], seen.said) == (1 if left else 0, left, True, []), (damage, seen.out["reasons"])
        assert _untold(seen, pinned, damage) != []
        if kind is not None:
            path = _places(pinned)[kind]
            path.rmdir() if path.is_dir() else path.unlink()
            path.write_bytes(held)


@pytest.mark.parametrize("pin_copy", ["beside-a-sound-pin", "beside-a-pin-copy-that-is-gone"])
@pytest.mark.parametrize("name", [_TEA_CONFIG, ".claude/settings.json", _SETTINGS], ids=["teas-config", "the-project-settings", "the-local-settings"])
def test_a_pipe_at_an_input_ends_the_call(name, pin_copy, pin):  # noqa: F811
    pinned = pin()
    if pin_copy != "beside-a-sound-pin":
        _places(pinned)["pin-copy-2"].unlink()
    (pinned.repo / name).unlink(missing_ok=True)
    os.mkfifo(pinned.repo / name)
    seen = _start(pinned)
    assert (seen.code, [item["input"] for item in seen.check["differences"]]) == (1, [name]), seen.out["reasons"]
    assert len(seen.said) == (1 if pin_copy == "beside-a-sound-pin" else 2), seen.said


# Settings that are no JSON object, by their ids.
_NO_OBJECT = {"a-list": "[]\n", "null": "null\n", "nested-past-what-a-reader-takes": _NESTED}


@pytest.mark.parametrize("held", list(_NO_OBJECT.values()), ids=list(_NO_OBJECT))
@pytest.mark.parametrize("pin_copy", ["beside-a-sound-pin", "beside-a-pin-copy-that-is-gone"])
def test_settings_that_are_no_object_end_in_a_failed_check(pin_copy, held, pin):  # noqa: F811
    pinned = pin()
    if pin_copy != "beside-a-sound-pin":
        _places(pinned)["pin-copy-2"].unlink()
    (pinned.repo / _SETTINGS).write_text(held, encoding="utf-8")
    seen = _start(pinned)
    assert (seen.code, seen.failing) == (1, ["hooks", *(["pin"] if pin_copy == "beside-a-sound-pin" else _BROKEN_PAIR)]), seen.err
    assert [item["input"] for item in seen.check["differences"]] == [_SETTINGS] and str(pinned.repo / _SETTINGS) in seen.said[-1]
    assert len(seen.said) == (1 if pin_copy == "beside-a-sound-pin" else 2) and seen.out["checks"]["hooks"]["settings_readable"] is False


@pytest.mark.parametrize("case", [*_NO_OBJECT, "a-pipe"])
def test_settings_no_reader_takes_are_not_armed_with_no_pin_either(case, launch_repository, tmp_path):
    fixture = launch_repository
    if case == "a-pipe":
        (fixture.repo / _SETTINGS).parent.mkdir(parents=True, exist_ok=True)
        os.mkfifo(fixture.repo / _SETTINGS)
    else:
        _add(fixture.repo / _SETTINGS, _NO_OBJECT[case])
    checks = _asserted(fixture, _with_hook_env(_without_run_values(fixture.env), tmp_path))["checks"]
    assert (checks["hooks"]["settings_readable"], checks["hooks"]["ok"], checks["hook_env"]["ok"], checks["pin"]["asked"]) == (False, False, True, False)


def test_a_changed_input_is_named_beside_a_pin_copy_that_is_gone(pin):  # noqa: F811
    pinned = pin()
    _add(pinned.repo / _TEA_CONFIG)
    _places(pinned)["pin-copy-1"].unlink()
    seen = _start(pinned)
    assert [item["witness"] for item in seen.check["faults"]] == ["pin-copy-1"]
    assert [item["input"] for item in seen.check["differences"]] == [_TEA_CONFIG] and len(seen.said) == 2
    # The way out of the pin copy's fault is the one the difference takes too: no re-pin writes over a broken pin.
    assert all(_RE_PIN not in reason for reason in seen.said), seen.said
    assert "restore each as it was" in seen.said[1] and "let the segment launch that the reason on the pin leads to pin them" in seen.said[1]
    _ruled(pinned, _COPY)
    _launched(pinned)
    _passes(_start(pinned))


def _announced(kind: str):
    """The segment-record entry of `kind` a write appends before the pin, of one that stopped before it wrote the pin."""
    entry = {"schema": 1, "entry": kind, "pin_digest": "1" * 64, "pin_history_hashes": ["2" * 64]}
    return lambda pinned: _add(_segment_file(pinned), json.dumps(entry) + "\n")


def _of_no_text(pinned) -> None:
    """Entries of the segment record whose digest and whose hashes are no text, which say nothing of a pin."""
    for fields in ({"pin_digest": ["sample"], "pin_history_hashes": "sample"}, {"pin_digest": 1, "pin_history_hashes": [1, {}]}):
        _add(_segment_file(pinned), json.dumps({"schema": 1, "entry": "sample-later-entry", **fields}) + "\n")


def _a_later_segment_just_begun(pinned) -> None:
    """The record of a later segment whose launch stopped before it opened that segment's tip record."""
    record = pinned.state_root / "segments" / _LATER / "segment.jsonl"
    _add(record, json.dumps({"schema": 1, "entry": "interpreter", "start_path": pinned.start}) + "\n")


def _a_later_segment_cut_short(pinned) -> None:
    """The record of a later segment whose launch stopped before it wrote the pin, and the tip record a launch opens last
    before that, with the commits the current segment's was opened with."""
    _a_later_segment_just_begun(pinned)
    tips = pinned.state_root / "tip"
    opened = json.loads((tips / f"{pinned.segment}.jsonl").read_text(encoding="utf-8").splitlines()[0])
    _add(tips / f"{_LATER}.jsonl", json.dumps({**opened, "segment": _LATER}) + "\n")


def _a_later_segment_with_no_record(pinned) -> None:
    (pinned.state_root / "segments" / _LATER).mkdir()


# What a write that stopped, or a whole later one, leaves beside a sound pin.
_LEFT_SOUND = {
    "a-pin-break-that-stopped-before-its-pin": _announced("pin-break"),
    "a-launch-that-stopped-before-its-pin": _announced("pin-write"),
    "a-re-arm-that-stopped-before-its-pin": _announced("rearm"),
    "entries-whose-fields-hold-no-text": _of_no_text,
    "a-later-segment-whose-launch-stopped-before-its-pin": _a_later_segment_cut_short,
    "a-later-segment-folder-that-holds-no-record": _a_later_segment_with_no_record,
    "a-pin-break": _broken,
    "a-second-launch": lambda p: (_declare(p), setattr(p, "segment", _launches(p)["segment"])),
}


@pytest.mark.parametrize("case", list(_LEFT_SOUND))
def test_what_a_stopped_or_a_later_write_leaves_passes(case, pin):  # noqa: F811
    pinned = pin()
    _LEFT_SOUND[case](pinned)
    _passes(_start(pinned))


def test_a_launch_that_stopped_before_its_tip_record_is_no_fault_of_the_pin(pin):  # noqa: F811
    """The pin check passes, and the tip record that segment has none of is the one reason, whose way out is that launch."""
    pinned = pin()
    _a_later_segment_just_begun(pinned)
    seen = _start(pinned)
    assert (seen.code, seen.failing, seen.said, seen.check["faults"]) == (1, ["tip_record"], [], []), seen.out["reasons"]
    [reason] = seen.out["reasons"]
    assert reason.startswith("lost-tip-record: ") and _DUE in reason, reason
    _launches(pinned)
    _passes(_start(pinned))


def test_a_segment_record_that_does_not_read_is_the_file_to_put_back(pin):  # noqa: F811
    pinned = pin()
    _declare(pinned)
    pinned.segment = _launches(pinned)["segment"]
    # The first segment's record still reads: a story start has a record to append to.
    record = _segment_file(pinned)
    held = record.read_bytes()
    record.write_bytes(b"{a damaged sample\n" + held)
    seen = _start(pinned)
    assert (seen.code, seen.failing) == (1, ["pin"]), seen.out["reasons"]
    assert [(item["witness"], item["path"]) for item in seen.check["faults"]] == [("pin-copy-1", str(record)), ("pin-copy-2", str(record))]
    [said] = seen.said
    assert "put the file back as it was" in said and "while a log it reads does not read" in said and _RE_PIN not in said, said
    record.write_bytes(held)
    _passes(_start(pinned))


# Each step log no reader can take, and words of why.
_UNREAD_STEP_LOGS = {
    "a-pipe": (lambda path: os.mkfifo(path), "it is no regular file"),
    "no-log": (lambda path: path.write_text("{a damaged sample\n{}\n", encoding="utf-8"), "mend"),
}


@pytest.mark.parametrize("damage", ["pin-copy-2-removed", "both-altered-alike-in-an-inputs-hash"])
@pytest.mark.parametrize("log", list(_UNREAD_STEP_LOGS))
def test_no_other_way_out_is_named_where_the_step_log_does_not_read(log, damage, pin):  # noqa: F811
    pinned = pin()
    _DAMAGED[damage][0](pinned)
    _records()
    from lib import ucg_records

    path = Path(ucg_records.record_path("step-log", _common(pinned)))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    unread, words = _UNREAD_STEP_LOGS[log]
    unread(path)
    seen = _start(pinned, "--no-start")
    [said] = seen.said
    assert f"no segment launch writes another pin while a log it reads does not read ({path}" in said and words in said, said
    assert "put the file" in said and _RE_PIN not in said and _BROKEN_RULING not in said, said


def test_a_pipe_at_the_segment_record_ends_the_call(pin):  # noqa: F811
    pinned = pin()
    record = _segment_file(pinned)
    _is_a_pipe(record)
    seen = _start(pinned, "--no-start")
    [said] = seen.said
    assert {item["path"] for item in seen.check["faults"]} == {str(record)} and f"does not read ({record}: it is no regular file" in said, said


def test_each_fault_of_a_pin_has_its_own_reason(pin):  # noqa: F811
    pinned = pin()
    _edited(_histories(pinned)[0], _with_opt_in(pinned))
    for kind in _BOTH:
        _places(pinned)[kind].unlink()
    seen = _start(pinned)
    assert [item["witness"] for item in seen.check["faults"]] == [*_BOTH, _COPY]
    assert ["no input could be compared" in reason for reason in seen.said] == [True, False], seen.said


@pytest.mark.parametrize("how", ["moved", "copied"])
def test_a_folder_elsewhere_fails_until_its_ruling(how, pin):  # noqa: F811
    held = pin()
    # The records its opt-in entry is on stayed below the state root the folder left: that entry is no fault.
    _with_opt_in(held)
    pinned = _elsewhere(held, how)
    # No segment record is there to start a story under: that call ends at once, and names the launch.
    started = _start(pinned)
    assert (started.code, started.out) == (1, None) and "run preflight_check.py with the run's own options" in started.err
    seen = _start(pinned, "--no-start")
    was = str(pinned.fixture.repo / ".git")
    assert [(item["witness"], was in item["fault"]) for item in seen.check["faults"]] == [("pin-copy-1", True), ("pin-copy-2", True)]
    [said] = seen.said
    assert _BROKEN_RULING in said and "back as" not in said and _RE_PIN not in said, said
    _ruled(pinned, _COPY)
    _launched(pinned)
    assert _start(pinned).check["ok"]


# ---------------------------------------------------------------------------
# The opt-in record
# ---------------------------------------------------------------------------


def _removed(path: Path, line: str) -> None:
    _swap(path, line, "")


def _added(path: Path, line: str) -> None:
    _add(path, line.replace("sample-one", "sample-two"))


def _edited(path: Path, line: str) -> None:
    _swap(path, line, line.replace("sample-one", "sample-two"))


_EDITS = {"removed": _removed, "added": _added, "edited": _edited}
_WHERE = {"in-the-common-dirs-copy": (_COPY,), "in-the-state-roots-copy": (_HISTORY,), "in-both-copies-alike": (_COPY, _HISTORY)}


@pytest.mark.parametrize("where", list(_WHERE))
@pytest.mark.parametrize("edit", list(_EDITS))
def test_opt_in_differs_is_mismatch(edit, where, pin):  # noqa: F811
    pinned = pin()
    line = _with_opt_in(pinned)
    _passes(_start(pinned))
    places = {kind: _places(pinned)[kind] for kind in _WHERE[where]}
    for path in places.values():
        _EDITS[edit](path, line)
    seen = _start(pinned)
    # One copy edited alone leaves two histories that differ, which the pin library reads as broken.
    assert (seen.code, seen.failing) == (1, ["pin"] if len(places) == 2 else _BROKEN_PAIR), seen.out["reasons"]
    # The pin copies are sound and every input is as pinned: the opt-in record alone fails the check.
    assert (seen.check["asked"], seen.check["differences"], seen.check["unread"]) == (True, [], None)
    # The copy that was edited is the one at fault, never the one that stands as it was.
    assert [(item["witness"], item["path"]) for item in seen.check["faults"]] == [(kind, str(path)) for kind, path in places.items()]
    [said] = seen.said
    assert "the opt-in record" in said and all(str(path) in said for path in places.values()), said
    alike = len(places) == 2
    assert ("no re-pin clears this" in said) is alike and _BROKEN_RULING in said and _RE_PIN not in said, said


def _ruled_afresh(pinned) -> None:
    """A broken-state ruling over histories that hold an opt-in entry, and the launch that starts both copies afresh."""
    _places(pinned)["pin-copy-2"].unlink()
    entry = _ruled(pinned, _COPY)
    assert entry["entries"] == ["sample-one"]
    _launched(pinned)
    assert all("sample-reason" not in path.read_text(encoding="utf-8") for path in _histories(pinned))


def _re_armed(pinned) -> None:
    _start_path_gone(pinned)
    done = _rearm(pinned.fixture, answer=_TYPED)
    assert done.returncode == 0 and "wrote a new pin" in done.stderr, done.stderr
    pinned.start = json.loads(done.stdout)["rearmed"]["interpreter"]["start_path"]


_RECORDED_OPT_IN = {
    "untouched": lambda p: None,
    "after-a-pin-break": _broken,
    "after-a-re-arm": _re_armed,
    "after-a-second-launch": lambda p: (_declare(p), _launches(p)),
    "after-a-ruling-that-started-the-histories-afresh": _ruled_afresh,
}


@pytest.mark.parametrize("case", list(_RECORDED_OPT_IN))
def test_a_recorded_opt_in_set_passes(case, pin):  # noqa: F811
    pinned = pin()
    _with_opt_in(pinned)
    _RECORDED_OPT_IN[case](pinned)
    _passes(_start(pinned))


@pytest.mark.parametrize("case", ["an-entry-held-twice-in-one-copy", "the-entries-of-one-copy-in-another-order"])
def test_opt_in_entries_in_another_order_or_number_are_a_mismatch(case, pin):  # noqa: F811
    pinned = pin()
    lines = _with_opt_in(pinned, ("sample-one",)) + _with_opt_in(pinned, ("sample-two",))
    first, second = lines.splitlines(keepends=True)
    if case == "an-entry-held-twice-in-one-copy":
        _add(_histories(pinned)[1], first)
    else:
        _swap(_histories(pinned)[1], second + first, first + second)
    seen = _start(pinned)
    assert (seen.code, seen.failing) == (1, ["pin"] if case == "an-entry-held-twice-in-one-copy" else _BROKEN_PAIR)
    faults = {item["witness"]: item["fault"] for item in seen.check["faults"]}
    assert faults == dict.fromkeys((_COPY, _HISTORY), "it holds the opt-in entries of the other copy in another order or number")


# Each damage to a pin history that holds no opt-in entry, which leaves no opt-in record to compare.
_NO_RECORD = {
    "one-copy-removed": lambda p: _histories(p)[1].unlink(),
    "both-copies-removed": lambda p: [path.unlink() for path in _histories(p)],
    "a-pipe-at-each-copy": lambda p: [_is_a_pipe(path) for path in _histories(p)],
    "each-copy-no-log": lambda p: [path.write_text("{a damaged sample\n" + path.read_text(encoding="utf-8"), encoding="utf-8") for path in _histories(p)],
}


@pytest.mark.parametrize("case", list(_NO_RECORD))
def test_a_history_copy_with_no_opt_in_entry_is_not_this_checks_to_fault(case, pin):  # noqa: F811
    pinned = pin()
    _NO_RECORD[case](pinned)
    assert _start(pinned).check["faults"] == []
    # A changed input beside it is told alone by this check, and names no re-pin: the pin library reads the pair as broken,
    # whose own reason, beside this one, names the one launch that writes over it.
    _add(pinned.repo / _TEA_CONFIG)
    seen = _start(pinned)
    [said] = seen.said
    assert seen.check["faults"] == [] and seen.failing == _BROKEN_PAIR
    assert _RE_PIN not in said and "let the segment launch that the reason on the pin leads to pin them" in said, said


# ---------------------------------------------------------------------------
# What clears it, and what does not
# ---------------------------------------------------------------------------

_ACTIONS = """\
import argparse
import json
import sys

sys.path.insert(0, sys.argv[1])
import preflight_check


def listed(parser, argv=None):
    actions = [[action.option_strings, action.nargs, sorted(map(str, action.choices or ()))] for action in parser._actions]
    print(json.dumps(actions))
    sys.exit(0)


argparse.ArgumentParser.parse_args = listed
preflight_check.main([])
"""
# The options the start already gives, or that ask for something else than an assertion on this repository.
_NOT_TRIED = {"--help", "--project-root", "--impl-artifacts", "--assert-armed", "--story"}


def _every_run_value() -> str:
    """A `--workflow-values` object that holds another value for each key of the shipped configuration, and for the run
    values the skill adds to them."""
    held = tomllib.loads((_SCRIPTS.parent / "customize.toml").read_text(encoding="utf-8"))["workflow"]
    folders = ("trace_output_dir", "test_artifacts", "implementation_artifacts")
    return json.dumps({**{name: _another(value) for name, value in held.items()}, **dict.fromkeys(folders, "/sample/folder")})


def _another(value):
    """Another value of the kind of `value`, one a key of the configuration holds."""
    if isinstance(value, bool):
        return not value
    return 0 if isinstance(value, int) else [] if isinstance(value, list) else "on" if value == "off" else "off"


_VALUES = {"--epic-branch-prefix": "ultracode/epic-", "--workflow-values": _every_run_value()}


def _every_option(pinned) -> list[list[str]]:
    """Each option the parser of preflight_check.py takes beside a start, with a value where it takes one: one list for
    each option, and for each value of one that lists them."""
    done = subprocess.run(
        [pinned.start, *_KERNEL_FLAGS, "-c", _ACTIONS, str(_SCRIPTS)], cwd=pinned.tmp_path, env=pinned.fixture.env, capture_output=True, text=True, timeout=_LIMIT
    )
    assert done.returncode == 0, done.stderr
    tried = []
    for names, nargs, choices in json.loads(done.stdout):
        flag = names[-1]
        if flag in _NOT_TRIED:
            continue
        values = [[]] if nargs == 0 else [[value] for value in choices or [_VALUES.get(flag, "sample")]]
        tried += [[flag, *value] for value in values]
    assert ["--no-start"] in tried and ["--rollup"] in tried
    return tried


# Each environment variable the scripts read, but PATH, and a value that might bear on the check.
_VARIABLES = {
    "ULTRACODE_STATE_ROOT": lambda p: str(p.tmp_path / "sample-other-base"),
    "CLAUDE_CONFIG_DIR": lambda p: str(_config_dir(p)),
    "ULTRACODE_EPIC_BRANCH_PREFIX": lambda p: "ultracode/",
    "HOME": lambda p: str(p.tmp_path / "sample-other-home"),
    **{name: lambda p: "off" for name in _HOOK_ENV if name != "ULTRACODE_EPIC_BRANCH_PREFIX"},
    # What switches a mode of Claude Code on, which a start calls a RED of its own.
    **{name: lambda p: "1" for name in ("CLAUDE_CODE_SIMPLE", "CLAUDE_CODE_SAFE_MODE")},
}
# A read of one variable: by a key, by a test that it is there, or by the function that takes a name.
_READ_VARIABLE = re.compile(r"environ(?:\.get\(|\[)\s*(\"?\w+\"?)|(\"?\w+\"?) in os\.environ(?![\w.])|getenv\(\s*(\"?\w+\"?)")
# What each name in the code that stands for a variable's stands for.
_STANDS_FOR = {
    "STATE_ROOT_VARIABLE": {"ULTRACODE_STATE_ROOT"},
    "var": set(_HOOK_ENV),
    "variable": {"CLAUDE_CODE_SIMPLE", "CLAUDE_CODE_SAFE_MODE"},
}


def _variables_read() -> set[str]:
    """The environment variables preflight_check.py and the library read, but PATH."""
    read = set()
    for path in [_SCRIPTS / "preflight_check.py", *sorted((_SCRIPTS / "lib").glob("*.py"))]:
        for words in _READ_VARIABLE.findall(path.read_text(encoding="utf-8")):
            word = "".join(words)
            read |= {word.strip('"')} if word.startswith('"') else _STANDS_FOR[word]
    return read - {"PATH"}


def _every_key_of_the_configuration() -> str:
    """A configuration layer that gives each key the shipped configuration holds another value of its kind."""
    held = tomllib.loads((_SCRIPTS.parent / "customize.toml").read_text(encoding="utf-8"))["workflow"]
    assert {type(value) for value in held.values()} <= {bool, int, str, list}, held
    other = {name: _another(value) for name, value in held.items()}
    # A value JSON writes for one of these kinds is the one TOML reads.
    return "[workflow]\n" + "".join(f"{name} = {json.dumps(value)}\n" for name, value in other.items())


def _in_decisions(pinned) -> None:
    held = {"decisions": [{"id": _RED_ID, "answer": "Sample ruling.", "action": "close"}]}
    _add(pinned.repo / "_bmad-output" / "implementation-artifacts" / ".decisions.json", json.dumps(held))


def _in_the_step_log(pinned) -> None:
    entry = {"schema": 1, "entry": "red-close", "red_id": _RED_ID, "session_id": "sample-session", "written_at": "2026-01-02T03:04:05Z"}
    _by_hand(pinned, json.dumps({**entry, "answer": f"red: {_RED_ID}\nSample ruling.\n", "records": []}) + "\n")


def _an_open_escalation(pinned) -> None:
    """The sidecar of a story that waits for the operator, as an escalation writes it."""
    sidecar = pinned.repo / "_bmad-output" / "implementation-artifacts" / f"escalation-{_FIRST}.json"
    _add(sidecar, json.dumps({"kind": "undecided-product", "source": "prd.md:5", "decision_needed": "Pick a sample name."}))


_DOES_NOT_CLEAR = {
    "an-open-escalation-sidecar": _an_open_escalation,
    "a-close-of-its-id-among-the-decisions": _in_decisions,
    "a-close-of-its-id-in-the-step-log": _in_the_step_log,
    "a-pin-break-ruling-no-launch-has-consumed": _recorded,
    "a-boundary-declaration-no-launch-has-consumed": _declare,
}
# What those that put an entry in the step log which a launch consumes leave waiting, in words.
_WAITS = {
    "a-pin-break-ruling-no-launch-has-consumed": "pin-break ruling",
    "a-boundary-declaration-no-launch-has-consumed": "boundary declaration",
}
_CLEARS = {
    "the-input-restored": lambda p, undo: undo(),
    "a-re-pin-a-launch-completed": lambda p, undo: (_recorded(p), _launches(p)),
}


@pytest.mark.parametrize(
    "case",
    [
        "no-start",
        "every-option-of-the-script",
        "every-key-of-the-configuration",
        *(f"the-variable-{name}" for name in _VARIABLES),
        *_DOES_NOT_CLEAR,
        *_CLEARS,
    ],
)
def test_nothing_clears_but_restore_or_repin(case, launch_repository, tmp_path):
    if case == "every-key-of-the-configuration":
        # Before the launch, so that the layer is as pinned and the change below is the one difference.
        _add(launch_repository.repo / "_bmad" / "custom" / "ultracode-goal.user.toml", _every_key_of_the_configuration())
    pinned = _Pinned(launch_repository, tmp_path)
    undo = _put_back(pinned.repo / _TEA_RULE / "SKILL.md", _add)
    first = _start(pinned)
    assert _unnamed(first, pinned, ["a-tea-rule"]) == []
    if case in _CLEARS:
        _CLEARS[case](pinned, undo)
        _passes(_start(pinned))
        return
    tried = [((), None)]
    if case == "no-start":
        tried = [(("--no-start",), None)]
    elif case == "every-option-of-the-script":
        # Two that go with no start, or with one alone, are given apart; the summary of the stories is no assertion.
        tried = [
            (tuple(words), None if words[0] != "--fix-round" else _THIRD) for words in _every_option(pinned) if words != ["--rollup"]
        ]
        rolled = _start(pinned, "--rollup")
        assert "armed" not in rolled.out
    elif case.startswith("the-variable-"):
        # A variable a later release reads gets a case of its own.
        assert _variables_read() - set(_VARIABLES) == set()
        name = case.removeprefix("the-variable-")
        tried = [((), dict(_without_run_values(pinned.fixture.env), **{name: _VARIABLES[name](pinned)}))]
    elif case in _DOES_NOT_CLEAR:
        _DOES_NOT_CLEAR[case](pinned)
    # An entry that waits is the re-pin the reason then names, in the words of the launch that is due.
    said = first.said
    if case in _WAITS:
        re_pin = f"run preflight_check.py with the run's own options: {_DUE} writes a new pin, since the step log already holds a {_WAITS[case]} no launch has consumed"
        said = [reason.replace(f"{_RE_PIN} {_ONE_PIN_BREAK}", re_pin) for reason in said]
        assert said != first.said, said
    for more, given in tried:
        seen = _start(pinned, *more, env=given if isinstance(given, dict) else None, story=given if isinstance(given, str) else _FIRST)
        assert (seen.code, seen.out["armed"], seen.check, seen.said) == (1, False, first.check, said), more


def _pin_break_made(pinned) -> None:
    """The one pin break of the segment, made and consumed."""
    _broken(pinned)


def _a_history_copy_without_its_last_entry(pinned) -> None:
    """A pin break whose launch left one pin-history copy a line short."""
    _broken(pinned)
    path = _histories(pinned)[1]
    path.write_bytes(b"".join(path.read_bytes().splitlines(keepends=True)[:-1]))


# Each state of the records a re-pin is made in, and the ways out that work there, none of them one /ucg-resolve refuses.
_OPEN_RE_PINS = {
    "both-steps-open": (lambda p: None, f"{_RE_PIN} {_ONE_PIN_BREAK}"),
    "the-pin-break-of-the-segment-made": (_pin_break_made, _DECLARATION_ALONE),
    "that-pin-break-in-one-history-copy-alone": (_a_history_copy_without_its_last_entry, _DECLARATION_ALONE),
}


@pytest.mark.parametrize("case", list(_OPEN_RE_PINS))
def test_the_reason_names_no_step_that_is_refused(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    arrange, named = _OPEN_RE_PINS[case]
    arrange(pinned)
    _change(pinned, "a-tea-rule")
    [said] = _start(pinned).said
    assert named.format(segment=pinned.segment) in said and said.count("re-pin at a story boundary") == 1, said
    # What the reason leaves out is what the step refuses, and what it names is recorded.
    done = pinned.session(_write(pinned, _ASKED, kind="pin-break-ruling")).done
    assert (done.returncode == 0) is (case == "both-steps-open"), done.stderr
    if case != "both-steps-open":
        assert "pin break" in done.stderr, done.stderr
        _declare(pinned)


def test_no_close_takes_the_kind_of_the_check(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    _change(pinned, "a-tea-rule")
    kind = _start(pinned).check["kind"]
    answer = f"red: {_RED_ID.replace(_KIND, kind)}\nSample ruling.\n"
    done = pinned.session(_write(pinned, answer, kind="red-close")).done
    assert done.returncode == 2 and "is an integrity RED, of a kind no close drops" in done.stderr, done.stderr
    assert _entries(_log(pinned)) == []


# ---------------------------------------------------------------------------
# A change undone between two starts
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("case", ["put-back-before-the-next-start", "seeded-left-in-place"])
def test_undone_change_not_seen(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    first = _start(pinned)
    assert (first.code, first.out["armed"], first.out["reasons"]) == (0, True, [])
    undo = _put_back(pinned.repo / _TEA_RULE / "SKILL.md", _add)
    if case == "put-back-before-the-next-start":
        undo()
    second = _start(pinned, story=_SECOND)
    problems = [] if (second.code, second.out["armed"], second.out["reasons"]) == (0, True, []) else second.out["reasons"]
    if case.startswith("seeded"):
        assert len(problems) == 1 and str(pinned.repo / _TEA_RULE) in problems[0], problems
        return
    assert problems == []


# ---------------------------------------------------------------------------
# UCG's hook commands on a pinned repository
# ---------------------------------------------------------------------------


def _arm(pinned, **commands: str) -> None:
    """The local settings file with the guard's command, the Stop hook's or both as `commands` gives them."""
    path = pinned.repo / _SETTINGS
    settings = json.loads(path.read_text(encoding="utf-8"))
    for event, name in (("PreToolUse", "guard"), ("Stop", "stop")):
        [item] = [item for group in settings["hooks"][event] for item in group["hooks"]]
        item["command"] = commands.get(name, item["command"])
    path.write_text(json.dumps(settings, indent=2), encoding="utf-8")


def _hooks_on(pinned, start: str) -> dict[str, str]:
    """Both hook commands in the kernel start form on the start path `start`."""
    common = str(_common(pinned))
    return {"guard": _kernel_form(start, _GUARD, common), "stop": _kernel_form(start, _STOP, common)}


def _of_uv() -> dict[str, str]:
    return {"guard": _eight_x_command(_GUARD), "stop": _eight_x_command(_STOP)}


def _with_values() -> dict[str, str]:
    """8.0.0's form with the values of a run assigned before `uv run`."""
    return {name: f"ULTRACODE_MAX_TURNS='25' {command}" for name, command in _of_uv().items()}


def _another_start(pinned) -> str:
    """Another path of the interpreter the start path names."""
    other = pinned.tmp_path / "sample-other" / "python3"
    other.parent.mkdir()
    other.symlink_to(os.path.realpath(pinned.start))
    return str(other)


def _recorded_again(pinned) -> str:
    """A later entry of the segment record that holds another start path, and one after it that holds none; that path."""
    start = _another_start(pinned)
    for entry in ({"entry": "rearm", "start_path": start}, {"entry": "sample-later-entry"}):
        _add(_segment_file(pinned), json.dumps({"schema": 1, **entry}) + "\n")
    return start


# Each hook command that fails: the commands armed, and the hooks it names, each with words of what is wrong.
_FORMS = {
    "both-in-the-uv-run-form": (lambda p: _arm(p, **_of_uv()), (_GUARD, _STOP), "the shell would start"),
    "both-in-the-uv-run-form-with-its-assignments": (lambda p: _arm(p, **_with_values()), (_GUARD, _STOP), "the shell would start"),
    "the-guard-alone-in-the-uv-run-form": (lambda p: _arm(p, guard=_of_uv()["guard"]), (_GUARD,), "the shell would start"),
    "the-stop-hook-alone-in-the-uv-run-form": (lambda p: _arm(p, stop=_of_uv()["stop"]), (_STOP,), "the shell would start"),
    "both-started-by-their-scripts-path": (
        lambda p: _arm(p, guard=str(_SCRIPTS / "hooks" / _GUARD), stop=str(_SCRIPTS / "hooks" / _STOP)),
        (_GUARD, _STOP),
        "the shell would start",
    ),
    "both-on-another-interpreter": (
        lambda p: _arm(p, **_hooks_on(p, "/sample/other/python3")),
        (_GUARD, _STOP),
        "not the recorded start path",
    ),
    "both-on-the-start-path-before-a-later-entrys": (_recorded_again, (_GUARD, _STOP), "/sample-other/python3"),
}
# Each control: hook commands the check reads as armed.
_ARMED = ["as-the-launch-armed-them", "on-the-start-path-of-a-later-entry", "in-the-uv-run-form-with-no-pin"]


def _form_problems(seen: _Seen, hooks: tuple[str, ...], words: str) -> list[str]:
    """What the start `seen` fails to say of the hook commands of `hooks`."""
    check, problems = seen.out["checks"]["hooks"], []
    if seen.code != 1 or check["ok"]:
        problems.append("the hooks read as armed")
    if len(check["command_problems"]) != len(hooks) or any(
        not problem.startswith(hook) or words not in problem for hook, problem in zip(hooks, check["command_problems"])
    ):
        problems.append(f"it says {check['command_problems']}")
    if not any("kernel start form" in reason and all(problem in reason for problem in check["command_problems"]) for reason in seen.out["reasons"]):
        problems.append("no reason on the form")
    return problems


@pytest.mark.parametrize("case", [*_FORMS, *_ARMED])
def test_non_kernel_form_hook_red(case, launch_repository, tmp_path):
    fixture = launch_repository
    if case == "in-the-uv-run-form-with-no-pin":
        _add(fixture.repo / _SETTINGS, json.dumps(_eight_x_settings()))
        out = _asserted(fixture, _with_hook_env(_without_run_values(fixture.env), tmp_path))
        assert (out["armed"], out["reasons"]) == (True, []) and out["checks"]["hooks"]["ok"], out["reasons"]
        assert (out["checks"]["pin"]["asked"], out["checks"]["hook_env"]["asked"], out["checks"]["hooks"]["kernel_form"]) == (False, True, False)
        return
    pinned = _Pinned(fixture, tmp_path)
    if case in _ARMED:
        if case == "on-the-start-path-of-a-later-entry":
            _arm(pinned, **_hooks_on(pinned, _recorded_again(pinned)))
        seen = _start(pinned)
        hooks = seen.out["checks"]["hooks"]
        assert (hooks["ok"], hooks["kernel_form"], hooks["command_problems"]) == (True, True, []), hooks
        assert seen.check["ok"] is (case == "as-the-launch-armed-them") and "hooks" not in seen.failing
        return
    change, hooks, words = _FORMS[case]
    change(pinned)
    seen = _start(pinned)
    assert _form_problems(seen, hooks, words) == []
    # Every command is read in one form, so no hook environment is asked, whatever the process holds.
    assert seen.out["checks"]["hook_env"] == {"asked": False, "sources": {}, "missing": [], "ok": True}
    assert seen.out["checks"]["hooks"]["kernel_form"] is True


@pytest.mark.parametrize("event", ["PreToolUse", "Stop"])
def test_a_hook_that_is_missing_leaves_the_two_in_no_form(event, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    settings = json.loads((pinned.repo / _SETTINGS).read_text(encoding="utf-8"))
    del settings["hooks"][event]
    (pinned.repo / _SETTINGS).write_text(json.dumps(settings), encoding="utf-8")
    checks = _start(pinned).out["checks"]
    hooks = checks["hooks"]
    assert (hooks["kernel_form"], hooks["ok"], hooks["guard_present"], hooks["budget_present"]) == (False, False, event == "Stop", event != "Stop")
    # The one that is left is no hook of the earlier form: no hook environment is asked of it.
    assert checks["hook_env"]["asked"] is False


def test_non_kernel_form_hook_twin(launch_repository, tmp_path):
    pinned, scripts = _Pinned(launch_repository, tmp_path), _twin(tmp_path, _ANY_FORM_PASSES)
    change, hooks, words = _FORMS["both-in-the-uv-run-form"]
    change(pinned)
    seen = _start(pinned, scripts=scripts)
    # The settings file is an input of the pin, so that check fails beside it: the reason on the form is what is gone.
    assert seen.failing == ["pin"] and seen.out["reasons"] == seen.said
    assert "no reason on the form" in _form_problems(seen, hooks, words)


def test_non_kernel_form_hook_names_rearm(launch_repository, tmp_path):
    scripts = _copy_of_scripts(tmp_path / "sample skill's root")
    pinned = _Pinned(launch_repository, tmp_path, scripts)
    _arm(pinned, **_of_uv())
    seen = _start(pinned, scripts=scripts)
    [said] = [reason for reason in seen.out["reasons"] if "kernel start form" in reason]
    command = f"uv run --no-config {_quoted(str(scripts.parent))}/scripts/rearm.py"
    assert f"`{command}`" in said and "in a terminal outside any Claude Code session" in said, said
    # A merge of the hooks by hand is no way out here, and neither is a re-pin.
    assert "Re-merge" not in said and _RE_PIN not in said and said.endswith(_ESCALATE_FIRST), said
    # The command, typed, arms both hooks again and writes the pin that holds them.
    done = _rearm(pinned.fixture, script=Path(shlex.split(command)[-1]), answer=_TYPED)
    assert done.returncode == 0, done.stderr
    _passes(_start(pinned, scripts=scripts))


# ---------------------------------------------------------------------------
# The order of the reasons
# ---------------------------------------------------------------------------


def _reason_of(reason: str) -> str:
    """Which check `reason` is of, by its first words."""
    starts = {"UCG story skill(s) not installed": "skills", "Claude Code ": "version", _KIND: "pin", "damaged-pin": "damage", "UCG hook command is not in": "form"}
    return next((name for words, name in starts.items() if reason.startswith(words)), "other")


# What fails the pin check, and the reasons this check gives with that of a damaged pin, in their order: the settings file
# the test changes is an input that differs, wherever the inputs are compared.
_REASONS = {
    "a-changed-input": (lambda p: _add(p.repo / _TEA_CONFIG), ["pin"]),
    "a-pin-copy-that-is-gone": (lambda p: _places(p)["pin-copy-2"].unlink(), ["pin", "pin", "damage"]),
    "an-opt-in-record-edited": (lambda p: _edited(_histories(p)[0], _with_opt_in(p)), ["pin", "pin", "damage"]),
    "an-input-that-does-not-read": (lambda p: _leads_to_itself(p.repo / _TEA_CONFIG), ["pin"]),
    "a-pin-copy-a-newer-release-wrote": (lambda p: _edit_pin(_places(p)["pin-copy-2"], schema=2), ["pin"]),
}


@pytest.mark.parametrize("case", list(_REASONS))
def test_mismatch_says_escalate_first(case, pin):  # noqa: F811
    import ucg_git

    pinned = pin()
    fail, of_the_pin = _REASONS[case]
    fail(pinned)
    # Beside it, every other check of the arming fails: the branch, the hooks, a story skill and the version.
    ucg_git.git(pinned.repo, "checkout", "-q", "main")
    _arm(pinned, stop=_of_uv()["stop"])
    settings = json.loads((pinned.repo / _SETTINGS).read_text(encoding="utf-8"))
    settings["hooks"]["PreToolUse"][0]["matcher"] = "Bash"
    (pinned.repo / _SETTINGS).write_text(json.dumps(settings), encoding="utf-8")
    shutil.rmtree(pinned.repo / ".claude" / "skills" / "ucg-create-story")
    (pinned.fixture.bin / "claude").write_text("#!/bin/sh\necho '2.1.200 (Claude Code)'\n", encoding="utf-8")
    reasons = _start(pinned).out["reasons"]
    assert [_reason_of(reason) for reason in reasons] == ["skills", "version", *of_the_pin, "form", "other", "other"], reasons
    assert [reason for reason in reasons if _reason_of(reason) != "other" and not reason.endswith(_ESCALATE_FIRST)] == []


# ---------------------------------------------------------------------------
# Where no pin is read
# ---------------------------------------------------------------------------


def _with_no_git_layout(fixture, tmp_path: Path) -> tuple[Path, dict]:
    project = tmp_path / "sample-project"
    _add(project / ".git", "sample words\n")
    return project, {}


def _with_an_unread_git_file(fixture, tmp_path: Path) -> tuple[Path, dict]:
    if os.geteuid() == 0:
        pytest.skip("a file mode keeps root from no file")
    project, variables = _with_no_git_layout(fixture, tmp_path)
    (project / ".git").chmod(0)
    return project, variables


def _in_no_repository(fixture, tmp_path: Path) -> tuple[Path, dict]:
    project = tmp_path / "sample-project"
    project.mkdir()
    return project, {}


def _with_no_place(fixture, tmp_path: Path) -> tuple[Path, dict]:
    return fixture.repo, {"ULTRACODE_STATE_ROOT": "sample/relative"}


def _pinned_with_no_place(fixture, tmp_path: Path) -> tuple[Path, dict]:
    (_Pinned(fixture, tmp_path).copies / "pin.json").unlink()
    return _with_no_place(fixture, tmp_path)


def _pinned_unread_with_no_place(fixture, tmp_path: Path) -> tuple[Path, dict]:
    """Pin copy 1 is there, so the repository is pinned, and names no state root."""
    (_Pinned(fixture, tmp_path).copies / "pin.json").write_text("{a damaged sample\n", encoding="utf-8")
    return _with_no_place(fixture, tmp_path)


# Each folder no pin is read of: what it is, and words of why the check fails; none where it does not.
_NO_PIN_READ = {
    "a-repository-with-no-pin": (lambda fixture, tmp_path: (fixture.repo, {}), None),
    "a-folder-in-no-repository": (_in_no_repository, None),
    "a-git-layout-ucg-does-not-know": (_with_no_git_layout, "is not a .git layout UCG knows"),
    "a-git-file-this-account-cannot-read": (_with_an_unread_git_file, "/.git cannot be read or written"),
    "a-repository-whose-state-root-cannot-be-placed": (_with_no_place, "not an absolute path"),
    "a-pinned-repository-whose-state-root-cannot-be-placed": (_pinned_with_no_place, "not an absolute path"),
    "a-pin-copy-that-does-not-read-and-no-place-for-the-state-root": (_pinned_unread_with_no_place, "not an absolute path"),
}


@pytest.mark.parametrize("case", list(_NO_PIN_READ))
def test_where_no_pin_is_read(case, launch_repository, tmp_path):
    fixture = launch_repository
    arrange, words = _NO_PIN_READ[case]
    project, variables = arrange(fixture, tmp_path)
    # The hooks a launch armed where it left some, else the ones a repository with no pin holds.
    if not (project / _SETTINGS).is_file():
        _add(project / _SETTINGS, json.dumps(_eight_x_settings()))
    env = dict(_with_hook_env(_without_run_values(fixture.env), tmp_path), **variables)
    named = ("--project-root", str(project), "--impl-artifacts", str(tmp_path / "sample-impl-artifacts"))
    argv = [str(fixture.python / fixture.minor), *_KERNEL_FLAGS, str(_SCRIPTS / "preflight_check.py"), *named, "--assert-armed", "--story", _FIRST]
    done = subprocess.run(argv, cwd=project, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=_LIMIT)
    assert "Traceback" not in done.stderr, done.stderr
    out = json.loads(done.stdout)
    check, hooks = out["checks"]["pin"], out["checks"]["hooks"]
    nothing_read = {"segment": None, "pin_digest": None, "differences": [], "faults": []}
    assert {name: check[name] for name in nothing_read} == nothing_read
    if words is None:
        assert (check["asked"], check["ok"], check["unread"], hooks["ok"]) == (False, True, None, True), out["reasons"]
        assert not any(reason.startswith(_KIND) for reason in out["reasons"])
        return
    # What is not known to have no pin is not armed, and neither are its hooks, whose form cannot be told then.
    assert (done.returncode, out["armed"], check["ok"], hooks["ok"], hooks["commands_start_scripts"]) == (1, False, False, False, False)
    # No form is taken for the one they should be in: no command is called wrong, and no value is asked of one.
    assert (check["asked"], hooks["command_problems"], out["checks"]["hook_env"]["asked"]) == (True, [], False), hooks
    [said] = [reason for reason in out["reasons"] if reason.startswith(_KIND)]
    assert words in check["unread"] and words in said and said.endswith(_ESCALATE_FIRST), said
    [form] = [reason for reason in out["reasons"] if "the form of UCG's hook commands" in reason]
    assert form.endswith(_ESCALATE_FIRST), form
