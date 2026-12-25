#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the two checks of `preflight_check.py --assert-armed` on what can keep UCG's hooks from running, which every
story start runs.

`assets/seeded/silencers.json` holds what they look for, a row for each place it
is seen in: a setting that switches the hooks off, in each settings layer and in
what `--settings` gives; an option of the session's `claude` process, or the
variable that stands for it; and a mod in the session's own mods folder.

- `test_each_silencer_red`: each row a RED of its own, which names what was
  found and where. `test_silencer_twin`: with the check gone each row passes, and
  with one silencer's test gone its rows alone. `test_silencer_names_exit`: the
  way out the RED names, taken. `test_silencer_red_stands_while_present`: what
  clears none.
- `test_every_silencer_at_once`, `test_a_value_that_silences_nothing`,
  `test_each_form_of_an_option`, `test_the_file_the_settings_option_names` and
  `test_the_options_are_those_of_the_nearest_session`: the findings of a start
  in full, and in their order. The rest of the forms is asked of the module
  itself, in `test_settings_layers.py`.
- `test_the_settings_text_is_told_nowhere`: a secret in the JSON text of
  `--settings`, searched in what a start prints and records.
- `test_session_mods_red`, `test_session_mods_twin` and
  `test_session_mods_names_folder`: the same of the mods folder.
  `test_mods_that_fail_nothing`, `test_what_counts_as_a_mod`,
  `test_mods_where_the_records_do_not_read`,
  `test_mods_where_the_record_of_the_latest_run_is_lost`,
  `test_mods_where_the_run_records_cannot_be_listed` and
  `test_no_read_of_a_run_waits_on_a_pipe`: whose folder, in which run, and what
  in it. `test_a_mod_under_the_middle_id_of_two_clears` and
  `test_a_way_out_where_nothing_stands_in_the_way`: every id of a session that was
  cleared, and the ways out of a session with no such folder.
- `test_a_lock_that_silences_nothing` and
  `test_a_variable_counts_by_the_value_claude_code_reads`: the values that count.
  `test_a_silencer_that_was_pinned`: what taking out a pinned setting leads to.
- `test_checks_at_every_start`: three starts with a RED in the second alone, and
  options that cannot be read.
- `test_a_start_with_no_run_known`, `test_a_repository_no_launch_pinned` and
  `test_the_reasons_stand_with_the_operators`: the rest of a start.
- `test_bypass_hooks_not_red`: a hook group and a mod that are not UCG's, which
  fail nothing.

Each launch and story start is a call of a stand-in session through the guard
the launch armed, by the helpers of `launched_run.py`; the stand-in takes the
options a row names and passes them on to nothing, so the guard runs beside each
of them. The kernel is a copy whose folder of managed settings lies under the
test's own, so no test of this file reads or writes the machine's; `launched_run.py`
gives each copy it makes one too. A story start another file makes on the shipped
scripts reads the machine's folder. What the two checks add to
the kernel is read inside the tests alone. Every name, key and value is invented,
but those Claude Code gives its own files, settings, options and variables.

Stdlib + pytest only.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

import summary_records
from launched_run import (
    _FIRST,
    _KERNEL_FLAGS,
    _OTHER_SESSION,
    _SCRIPTS,
    _SECOND,
    _THIRD,
    _copy_of_scripts,
    _git_helper,
    _Pinned,
    _printed,
    _records,
)
from test_broken_state import _COPY, _common, _launched, _ruled
from test_damaged_pin import _DAMAGES
from test_pin_break import _change_a_pinned_input, _recorded
from test_pin_check import _ESCALATE_FIRST, _declare, _passes, _Seen
from test_rearm import _eight_x_command
from test_resolve_write import _by_hand, _close_of, _grant_of, _Limited, _write
from test_run_record_check import _rewrite
from test_saved_approvals import _start_entry

# The two checks among those of the manifest, the kind of both and an id of that kind.
_SILENCERS, _MODS = "hook_silencers", "session_mods"
_KIND = "hook-silencer"
_RED_ID = f"{_KIND}:_bmad-output/implementation-artifacts/{_FIRST}.md:0123456789ab"
_PROJECT, _LOCAL = ".claude/settings.json", ".claude/settings.local.json"
_CONFIG_DIR = "CLAUDE_CONFIG_DIR"
_ON_LINUX = pytest.mark.skipif(sys.platform != "linux", reason="ps prints a command line with no mark between its words")

# The module that reads the settings, and its line that names the folder of the managed ones, which a copy of the kernel
# has under the test's own.
_LAYERS_FILE = "lib/settings_layers.py"
_MANAGED = re.compile(r"(?m)^_MANAGED = .*$")


def _rows() -> dict[str, dict]:
    """Each row of the seeded file by its name, with what its case holds; where that file is not there, one row that no
    test can put in place."""
    path = _SCRIPTS.parent / "assets" / "seeded" / "silencers.json"
    if not path.is_file():
        return {"no-row-to-read": {}}
    cases = json.loads(path.read_text(encoding="utf-8"))["cases"]
    return {row["row"]: {**{key: value for key, value in case.items() if key != "rows"}, **row} for case in cases for row in case["rows"]}


_ROWS = _rows()
_SILENCER_ROWS = [name for name, row in _ROWS.items() if "folder" not in row]
_MOD_ROWS = [name for name, row in _ROWS.items() if "setting" not in row and "option" not in row]
# The layer each place of a row is told as.
_LAYERS = {
    "managed-file": "managed",
    "managed-drop-in": "managed",
    "managed-server-cache": "managed",
    "user-by-the-variable": "user",
    "user-under-the-home-folder": "user",
    "project": "project",
    "local": "local",
    "settings-option-file": "--settings file",
    "settings-option-text": "--settings text",
}
_VARIABLES = {"--bare": "CLAUDE_CODE_SIMPLE", "--safe-mode": "CLAUDE_CODE_SAFE_MODE", "--restricted": "CLAUDE_CODE_RESTRICTED"}
_MODES = {"--bare": "bare mode", "--safe-mode": "safe mode", "--restricted": "restricted mode"}
# The setting that counts in the managed layer alone, and by more than one value.
_PLUGINS_ONLY = "strictPluginOnlyCustomization"


# ---------------------------------------------------------------------------
# The repository, and what a row puts in its place
# ---------------------------------------------------------------------------


def _managed(tmp_path: Path) -> Path:
    return tmp_path / "sample-managed"


def _kernel(tmp_path: Path, *changes: tuple[str, str, str]) -> Path:
    """The scripts folder of a copy of the kernel whose managed settings lie under `tmp_path`, with each of `changes`, a
    file, a text of it and what stands in its place, made too."""
    scripts = _copy_of_scripts(tmp_path / f"sample-kernel-{len(list(tmp_path.glob('sample-kernel-*')))}")
    layers = scripts / _LAYERS_FILE
    if layers.is_file():  # a kernel that looks for no silencer has none of it to change
        text, named = _MANAGED.subn(lambda _line: f"_MANAGED = Path({str(_managed(tmp_path))!r})", layers.read_text(encoding="utf-8"))
        assert named == 1, f"{_LAYERS_FILE} names the folder of the managed settings {named} times, not once"
        layers.write_text(text, encoding="utf-8")
    for file, old, new in changes:
        source = scripts / file
        if not source.is_file():
            continue
        text = source.read_text(encoding="utf-8")
        assert text.count(old) == 1, f"{file} holds {old!r} {text.count(old)} times, not once"
        source.write_text(text.replace(old, new), encoding="utf-8")
    return scripts


def _prepared(fixture, tmp_path: Path, home: bool = False):
    """The launch fixture before its launch: Claude Code's folder where the variable says, or, with `home`, under the home
    folder with that variable not set, and a project settings file that says nothing."""
    if home:
        fixture.env.pop(_CONFIG_DIR, None)
    else:
        fixture.env[_CONFIG_DIR] = str(tmp_path / "sample-claude-config")
    project = fixture.repo / _PROJECT
    project.parent.mkdir(parents=True, exist_ok=True)
    project.write_text("{}", encoding="utf-8")
    return fixture


def _launch(fixture, tmp_path: Path, *changes: tuple[str, str, str], home: bool = False) -> _Pinned:
    """The repository of `fixture` pinned by such a copy of the kernel."""
    return _Pinned(_prepared(fixture, tmp_path, home), tmp_path, _kernel(tmp_path, *changes))


def _launch_for(name: str, fixture, tmp_path: Path, *changes: tuple[str, str, str]) -> _Pinned:
    """`_launch`, with Claude Code's folder where the row `name` has it."""
    return _launch(fixture, tmp_path, *changes, home=_ROWS[name].get("place") == "user-under-the-home-folder")


def _config(pinned: _Pinned) -> Path:
    """Claude Code's folder of the sessions `pinned` starts."""
    named = pinned.env.get(_CONFIG_DIR)
    return Path(named) if named else Path(pinned.env["HOME"]) / ".claude"


def _file(pinned: _Pinned, place: str) -> Path | None:
    """The settings file of `place`; None for the text of an option, which lies in none."""
    managed, config = _managed(pinned.tmp_path), _config(pinned)
    return {
        "managed-file": managed / "managed-settings.json",
        "managed-drop-in": managed / "managed-settings.d" / "50-sample.json",
        "managed-server-cache": config / "remote-settings.json",
        "user-by-the-variable": config / "settings.json",
        "user-under-the-home-folder": config / "settings.json",
        "project": pinned.repo / _PROJECT,
        "local": pinned.repo / _LOCAL,
        "settings-option-file": pinned.tmp_path / "sample-settings.json",
        "settings-option-text": None,
    }[place]


def _set(pinned: _Pinned, place: str, **held: object) -> dict:
    """`held` in the settings of `place`, beside what stands there; what a session has to be started with for them."""
    path = _file(pinned, place)
    if path is None:
        return {"options": ("--settings", json.dumps(held))}
    path.parent.mkdir(parents=True, exist_ok=True)
    settings = json.loads(path.read_bytes()) if path.exists() else {}
    path.write_text(json.dumps({**settings, **held}), encoding="utf-8")
    return {"options": ("--settings", str(path))} if place == "settings-option-file" else {}


def _put(pinned: _Pinned, name: str) -> dict:
    """What the row `name` says, put in its place; what a session has to be started with for it."""
    row = _ROWS[name]
    if "setting" in row:
        return _set(pinned, row["place"], **{row["setting"]: row.get("value", True)})
    return {"options": tuple(row.get("words", ())), "variables": row.get("variables", {})}


def _start_call(pinned: _Pinned, story: str = _FIRST, **changed) -> str:
    """The shell text of a start of `story`, the guard the launch armed before it, its hook input changed by `changed`."""
    named = ["--project-root", str(pinned.repo), "--impl-artifacts", "{project-root}/_bmad-output/implementation-artifacts"]
    words = [str(pinned.script.with_name("preflight_check.py")), *named, "--assert-armed", "--story", story]
    return pinned.call(words, **changed)


def _seen(done: subprocess.CompletedProcess) -> _Seen:
    assert "Traceback" not in done.stderr, done.stderr
    return _Seen(done.returncode, json.loads(done.stdout) if done.stdout else None, done.stderr)


def _start(
    pinned: _Pinned, options: tuple = (), variables: dict | None = None, start: Path | None = None, story: str = _FIRST, **changed
) -> _Seen:
    """A start of `story` in a session started with `options`, in the folder `start` and with `variables` set."""
    # Each is handed on where a case gives it alone: a helper that takes neither then starts every other case too.
    given = {name: value for name, value in (("options", options), ("start", start)) if value}
    held, pinned.env = pinned.env, {**pinned.env, **(variables or {})}
    try:
        return _seen(pinned.session(_start_call(pinned, story, **changed), **given).done)
    finally:
        pinned.env = held


def _run(pinned: _Pinned, **changed) -> dict:
    """The run record a launch in a session of its own printed."""
    [printed] = _printed(pinned.launched(pinned.call(**changed)).done.stdout)
    return printed["run"]


# ---------------------------------------------------------------------------
# What a start says of a row
# ---------------------------------------------------------------------------


def _checked(seen: _Seen, name: str = _SILENCERS) -> dict:
    assert name in seen.out["checks"], f"the manifest holds no {name}"
    return seen.out["checks"][name]


def _told(seen: _Seen) -> list[str]:
    """The reasons of the two checks."""
    return [reason for reason in seen.out["reasons"] if reason.startswith(f"{_KIND}: ")]


def _finding(pinned: _Pinned, name: str) -> dict:
    """What the check holds of the row `name`."""
    row = _ROWS[name]
    if "setting" in row:
        path = _file(pinned, row["place"])
        return {"setting": row["setting"], "layer": _LAYERS[row["place"]], "path": None if path is None else str(path)}
    by_option = [row["option"]] if "words" in row else []
    return {"option": row["option"], "seen": [*by_option, *row.get("variables", {})]}


_THE_FILE = "the file that the option `--settings` of this session's `claude` process names"
_THE_TEXT = "the JSON text that the option `--settings` of this session's `claude` process gives"
_AGAIN = "close this Claude Code session and start it again without"


def _what(finding: dict) -> str:
    """What the reason of `finding` says was found."""
    if "setting" in finding:
        held = f"`{finding['setting']}` is true in"
        if finding["layer"] == "--settings text":
            return f"{held} {_THE_TEXT}, which is not shown"
        if finding["layer"] == "--settings file":
            return f"{held} {_THE_FILE}, " + ("whose path is not shown" if finding["path"] is None else finding["path"])
        if finding["setting"] == _PLUGINS_ONLY:
            held = f"`{_PLUGINS_ONLY}` locks hooks to plugins and managed settings in"
        return f"{held} the {finding['layer']} settings, {finding['path']}"
    option, seen = finding["option"], finding["seen"]
    if option == "--setting-sources":
        return "the option `--setting-sources` of this session's `claude` process leaves out `local`, the settings UCG's hooks stand in"
    ways = [
        *(["the option stands on the command line of its `claude` process"] if option in seen else []),
        *([f"the variable `{_VARIABLES[option]}` is set in the environment of this call"] if _VARIABLES[option] in seen else []),
    ]
    return f"{_MODES[option]}, which the option `{option}` starts, is on for this session: {' and '.join(ways)}"


# What the reason says of a file the pin hashes, which the setting may have stood in when a launch pinned it.
_AFTER_IT_IS_GONE = "where a segment launch pinned that file with it, the next story start fails with `pin-mismatch`, which a re-pin clears"


def _way(finding: dict) -> str:
    """The way out the reason of `finding` names."""
    if "setting" in finding:
        setting = f"`{finding['setting']}`"
        if finding["layer"] == "--settings text":
            return f"{_AGAIN} `--settings`, or with {setting} taken out of that text"
        if finding["layer"] == "--settings file":
            return f"{_AGAIN} `--settings`, or with {setting} taken out of that file"
        if finding["layer"] in ("project", "local"):
            return f"remove {setting} from that file ({_AFTER_IT_IS_GONE})"
        if finding["layer"] != "managed":
            return f"remove {setting} from that file"
        if finding["path"].endswith("remote-settings.json"):
            return f"have an administrator remove {setting} from the managed settings of the server that file is a copy from"
        return f"have an administrator remove {setting} from that file"
    variable = _VARIABLES.get(finding["option"])
    return f"{_AGAIN} `{finding['option']}`" + (f", and without the variable `{variable}` set" if variable in finding["seen"] else "")


def _reason(finding: dict) -> str:
    return (
        f"{_KIND}: {_what(finding)}. That can keep UCG's hooks from running. Way out: {_way(finding)}, then make the same call "
        f"again. {_ESCALATE_FIRST}"
    )


def _silencer_check(*found: dict, unread: tuple = ()) -> dict:
    """The whole check of the silencers."""
    return {"kind": _KIND, "found": list(found), "unread": list(unread), "ok": not found}


def _mods_check(run: dict | None = None, *found: Path, unread: tuple = (), asked: bool = True) -> dict:
    """The whole check of the session's mods."""
    held = {"kind": _KIND, "asked": asked, "run_id": None if run is None else run["run_id"]}
    return {**held, "found": [str(path) for path in found], "unread": list(unread), "ok": not found and not unread}


def _is_red(seen: _Seen, pinned: _Pinned, *names: str) -> None:
    """The check that the start `seen` is RED for the rows `names`, told in that order, and for nothing else but the pin
    where a row stands in a file the pin holds."""
    found = [_finding(pinned, name) for name in names]
    assert _checked(seen) == _silencer_check(*found)
    assert _told(seen) == [_reason(finding) for finding in found]
    beside = ["pin"] if any(_ROWS[name].get("place") in ("project", "local") for name in names) else []
    assert (seen.code, seen.out["armed"], seen.failing) == (1, False, [*beside, _SILENCERS]), seen.out["reasons"]
    assert len(seen.out["reasons"]) == len(found) + len(beside), seen.out["reasons"]
    # The start is recorded with the RED and all its check read, and the manifest holds it all: nothing goes to stderr.
    assert _start_entry(pinned)["reds"][-1] == {"check": _SILENCERS, "inputs": _checked(seen)}
    assert seen.err == "", seen.err


def _finds_nothing(seen: _Seen, unread: tuple = ()) -> None:
    """The check that the start `seen` is armed, no silencer found, with each line of `unread`."""
    _passes(seen)
    assert _checked(seen) == _silencer_check(unread=unread)
    assert seen.err == "", seen.err


# ---------------------------------------------------------------------------
# The silencers
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("name", _SILENCER_ROWS)
def test_each_silencer_red(name, launch_repository, tmp_path):
    pinned = _launch_for(name, launch_repository, tmp_path)
    seen = _start(pinned, **_put(pinned, name))
    _is_red(seen, pinned, name)
    # What the RED names, apart from the words this file spells the whole reason with.
    [said], row = _told(seen), _ROWS[name]
    if "setting" not in row:
        assert f"`{row['option']}`" in said, said
        return
    path = _file(pinned, row["place"])
    assert f"`{row['setting']}`" in said and ("`--settings`" if path is None else str(path)) in said, said
    assert (f"the {_LAYERS[row['place']]} settings" if "option" not in row["place"] else "`--settings`") in said, said
    # The text itself, or a part of it, is nowhere.
    assert '{"' not in said and f'"{row["setting"]}"' not in said, said


# The line of the kernel that asks for the silencers, and what a twin holds in its place.
_NO_SILENCER = (
    "preflight_check.py",
    "found, unread = settings_layers.silencers(project_root, ucg_records.walk_to_claude().ancestor)",
    "found, unread = [], []",
)
# What a twin leaves out of the tests, one silencer's alone, by the case of the seeded file.
_SETTINGS_LINE = '_SILENCING_SETTINGS = (_EVERY_HOOK_OFF, "allowManagedHooksOnly")'
_WITHOUT_ONE = {
    "every-hook-off": (_LAYERS_FILE, _SETTINGS_LINE, '_SILENCING_SETTINGS = ("allowManagedHooksOnly",)'),
    "managed-hooks-alone": (_LAYERS_FILE, _SETTINGS_LINE, '_SILENCING_SETTINGS = (_EVERY_HOOK_OFF,)'),
    "sources-without-local": (_LAYERS_FILE, "if any(_without_local(sources)", "if False and any(_without_local(sources)"),
    "bare-mode": (_LAYERS_FILE, '{"--bare": "CLAUDE_CODE_SIMPLE", ', "{"),
    "safe-mode": (_LAYERS_FILE, ', "--safe-mode": "CLAUDE_CODE_SAFE_MODE"', ""),
    "restricted-mode": (_LAYERS_FILE, ', "--restricted": "CLAUDE_CODE_RESTRICTED"}', "}"),
    "customization-from-plugins-alone": (_LAYERS_FILE, "if layer == MANAGED_LAYER and _locks_hooks(", "if False and _locks_hooks("),
}
# Every silencer a session can have at once, the options after the settings.
_AT_ONCE = ["customization-from-plugins-alone-in-managed-file"]
_AT_ONCE += ["every-hook-off-in-user-by-the-variable", "managed-hooks-alone-in-user-by-the-variable"]
_AT_ONCE += ["sources-without-local-after-an-equals-sign", "bare-mode-by-both", "safe-mode-by-both", "restricted-mode-by-both"]


def _put_together(pinned: _Pinned, names: list[str]) -> dict:
    """Each of the rows `names` put in its place, and what a session has to be started with for all of them."""
    put = [_put(pinned, name) for name in names]
    options = tuple(word for one in put for word in one.get("options", ()))
    return {"options": options, "variables": {name: value for one in put for name, value in one.get("variables", {}).items()}}


@pytest.mark.parametrize("name", [*_SILENCER_ROWS, *(f"only-{case}-not-looked-for" for case in _WITHOUT_ONE)])
def test_silencer_twin(name, launch_repository, tmp_path):
    if name in _ROWS:
        pinned = _launch_for(name, launch_repository, tmp_path, _NO_SILENCER)
        seen = _start(pinned, **_put(pinned, name))
        # The row passes, and what the test of the row asks for fails.
        assert (_checked(seen), _told(seen)) == (_silencer_check(), [])
        with pytest.raises(AssertionError):
            _is_red(seen, pinned, name)
        if _ROWS[name].get("place") not in ("project", "local"):
            _passes(seen)
        return
    case = name.removeprefix("only-").removesuffix("-not-looked-for")
    pinned = _launch(launch_repository, tmp_path, _WITHOUT_ONE[case])
    # Of all of them at once its own are gone, and each other one is found still.
    left = [row for row in _AT_ONCE if _ROWS[row]["case"] != case]
    assert len(left) == len(_AT_ONCE) - 1
    _is_red(_start(pinned, **_put_together(pinned, _AT_ONCE)), pinned, *left)


def _ways_taken(pinned: _Pinned, name: str) -> list[dict]:
    """Each way out the RED of the row `name` names, taken: what the session after it is started with. A setting is taken
    out of its file once every way that leaves the file alone was tried."""
    row = _ROWS[name]
    if "setting" not in row:
        return [{}]
    if row["place"] == "settings-option-text":
        return [{}, {"options": ("--settings", "{}")}]
    path = _file(pinned, row["place"])

    def taken_out() -> dict:
        settings = json.loads(path.read_bytes())
        assert settings.pop(row["setting"]) == row.get("value", True)
        path.write_text(json.dumps(settings), encoding="utf-8")
        return {"options": ("--settings", str(path))} if row["place"] == "settings-option-file" else {}

    return [{}, taken_out] if row["place"] == "settings-option-file" else [taken_out]


@pytest.mark.parametrize("name", _SILENCER_ROWS)
def test_silencer_names_exit(name, launch_repository, tmp_path):
    pinned = _launch_for(name, launch_repository, tmp_path)
    seen = _start(pinned, **_put(pinned, name))
    [said] = _told(seen)
    assert said.endswith(f" Way out: {_way(_finding(pinned, name))}, then make the same call again. {_ESCALATE_FIRST}"), said
    for way in _ways_taken(pinned, name):
        after = _start(pinned, **(way() if callable(way) else way), story=_SECOND)
        _finds_nothing(after)
        assert _start_entry(pinned)["reds"] == []


def _module(script: str):
    """The kernel script `script`, loaded as a module."""
    _records()
    spec = importlib.util.spec_from_file_location(f"ucg_{script}_beside_a_silencer", _SCRIPTS / f"{script}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _resolve_kinds() -> list[str]:
    """Each kind of answer `/ucg-resolve` records, as the script that writes them has them."""
    return list(_module("resolve_write").STEPS)


def _a_pin_break(pinned: _Pinned) -> None:
    _change_a_pinned_input(pinned, 61)
    _recorded(pinned)
    _launched(pinned)


def _a_boundary_declaration(pinned: _Pinned) -> None:
    _declare(pinned)
    _launched(pinned)


def _a_broken_state_ruling(pinned: _Pinned) -> None:
    _DAMAGES["the-state-roots-history-copy-gone"][0](pinned)
    _ruled(pinned, _COPY)
    _launched(pinned)


def _a_red_close(pinned: _Pinned) -> None:
    answer = "red: undecided-product:docs/sample-prd.md:0123456789ab\nSample ruling.\n"
    pinned.launched(_write(pinned, answer, kind="red-close"))


def _a_tip_ruling(pinned: _Pinned) -> None:
    """A real one: `main` moves, a start finds it and records it, and the operator accepts the commit it found."""
    git = _git_helper().git
    new = git(pinned.repo, "commit-tree", "main^{tree}", "-m", "Sample history written again").strip()
    git(pinned.repo, "branch", "-f", "main", new)
    assert "branch_tips" in [red["check"] for red in pinned.started(story=_THIRD, code=1).entry["reds"]]
    pinned.launched(_write(pinned, f"accept: refs/heads/main {new}\nSample ruling.\n", kind="tip-ruling"))


def _a_grant(pinned: _Pinned) -> None:
    pinned.launched(_write(pinned, _grant_of(pinned.at_the_limit()), kind="failed-round-grant"))


def _a_close_of(kind: str, escalation: str):
    def closed(pinned: _Pinned) -> None:
        pinned.sidecar(escalation)
        pinned.launched(_write(pinned, _close_of(), kind=kind))

    return closed


# How each of those answers is given, with the launch that takes it up where one does. A kind that is in none of these
# rows fails its case.
_ANSWERED = {
    "boundary-declaration": _a_boundary_declaration,
    "pin-break-ruling": _a_pin_break,
    "broken-state-ruling": _a_broken_state_ruling,
    "tip-ruling": _a_tip_ruling,
    "red-close": _a_red_close,
    "failed-round-grant": _a_grant,
    "ac-amendment-close": _a_close_of("ac-amendment-close", "ac-amendment-needed"),
    "planning-change-close": _a_close_of("planning-change-close", "planning-change-needed"),
}
_A_CLOSE = "after-a-close-in-the-step-log-that-names-it"
_STANDING = ["every-hook-off-in-user-by-the-variable", "bare-mode-by-its-option"]


def _closed_by_hand(pinned: _Pinned, monkeypatch) -> None:
    """A close that names the RED, in the step log. No reader takes it, for what the table of RED kinds says of the kind,
    and the step that writes a close refuses it."""
    entry = {"schema": 1, "entry": "red-close", "red_id": _RED_ID, "session_id": "sample-session", "written_at": "2026-01-02T03:04:05Z"}
    _by_hand(pinned, json.dumps({**entry, "answer": f"red: {_RED_ID}\nSample ruling.\n", "records": []}) + "\n")
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", pinned.fixture.env["ULTRACODE_STATE_ROOT"])
    _records()
    from lib import launch_steps, vocab

    assert vocab.RED_KINDS[_KIND] == {"overridable": False}
    assert launch_steps.red_overridable(_RED_ID) is False and launch_steps.red_closes(_common(pinned)) == {}
    with monkeypatch.context() as patched:
        patched.delitem(vocab.RED_KINDS, _KIND)
        assert list(launch_steps.red_closes(_common(pinned))) == [_RED_ID]
    # From a session of its own, since one whose run started a story records no answer in the middle of it.
    done = pinned.session(_write(pinned, f"red: {_RED_ID}\nSample ruling.\n", kind="red-close", session_id="sample-answering")).done
    assert done.returncode == 2 and "is an integrity RED, of a kind no close drops" in done.stderr, done.stderr


@pytest.mark.parametrize("case", ["with-the-pinned-hook-group", *(f"after-the-answer-of-a-{kind}" for kind in _resolve_kinds()), _A_CLOSE])
def test_silencer_red_stands_while_present(case, launch_repository, tmp_path, monkeypatch):
    pinned = _Limited(_prepared(launch_repository, tmp_path), tmp_path, _kernel(tmp_path))
    if case == "with-the-pinned-hook-group":
        # The setting beside the hooks in one file, whose every byte but the setting's own is the one the launch wrote.
        settings = pinned.repo / _LOCAL
        as_pinned = settings.read_bytes()
        settings.write_bytes(b'{"disableAllHooks": true, ' + as_pinned.removeprefix(b"{"))
        seen = _start(pinned)
        _is_red(seen, pinned, "every-hook-off-in-local")
        assert seen.out["checks"]["hooks"]["ok"] is True and seen.out["checks"]["hooks"]["kernel_form"] is True
        settings.write_bytes(as_pinned)
    given = _put_together(pinned, _STANDING)
    first = _start(pinned, **given)
    _is_red(first, pinned, *_STANDING)
    if case == _A_CLOSE:
        _closed_by_hand(pinned, monkeypatch)
    elif case != "with-the-pinned-hook-group":
        _ANSWERED[case.removeprefix("after-the-answer-of-a-")](pinned)
    seen = _start(pinned, **given, story=_SECOND)
    assert (seen.code, seen.out["armed"], _checked(seen), _told(seen)) == (1, False, _checked(first), _told(first)), seen.out["reasons"]
    assert seen.failing == [_SILENCERS] and seen.check["ok"] is True, seen.out["reasons"]
    if case == "with-the-pinned-hook-group":
        assert (pinned.repo / _LOCAL).read_bytes() == as_pinned


# ---------------------------------------------------------------------------
# What is found, in full
# ---------------------------------------------------------------------------


def test_every_silencer_at_once(launch_repository, tmp_path):
    pinned = _launch(launch_repository, tmp_path)
    places = [place for place in _LAYERS if place != "user-under-the-home-folder"]
    names = [f"{case}-in-{place}" for place in places for case in ("every-hook-off", "managed-hooks-alone")]
    # Two drop-ins more: one read before the first, and one that is hidden, which Claude Code does not read.
    held = [_set(pinned, place, disableAllHooks=True, allowManagedHooksOnly=True) for place in places]
    drop_in = _file(pinned, "managed-drop-in")
    earlier = drop_in.with_name("10-sample.json")
    for path in (earlier, drop_in.with_name(".60-sample.json"), drop_in.with_name("70-sample.json.old")):
        path.write_bytes(drop_in.read_bytes())
    words = [word for one in held for word in one.get("options", ())]
    options = (*words, "--setting-sources", "user", "--safe-mode", "--bare")
    seen = _start(pinned, options=options, variables={"CLAUDE_CODE_SAFE_MODE": "true"})
    found = [_finding(pinned, name) for name in names]
    first = next(at for at, finding in enumerate(found) if finding["path"] == str(drop_in))
    found[first:first] = [{**finding, "path": str(earlier)} for finding in found[first : first + 2]]
    found += [
        {"option": "--setting-sources", "seen": ["--setting-sources"]},
        {"option": "--bare", "seen": ["--bare"]},
        {"option": "--safe-mode", "seen": ["--safe-mode", "CLAUDE_CODE_SAFE_MODE"]},
    ]
    assert _checked(seen) == _silencer_check(*found)
    # One reason for each, in the same order.
    assert _told(seen) == [_reason(finding) for finding in found]


# Each value of a setting that is no JSON true, and what is false in every layer but the user's, where it is true.
_VALUES = {"false": False, "a-text": "true", "null": None, "a-number": 1, "a-list": [True], "an-object": {"value": True}}


@pytest.mark.parametrize("case", [*_VALUES, "true-in-the-user-layer-alone"])
def test_a_value_that_silences_nothing(case, launch_repository, tmp_path):
    """In every layer at once, so the project's file and the local one are changed before the launch pins them."""
    pinned = _launch(launch_repository, tmp_path)
    value = _VALUES.get(case, False)
    both = {"disableAllHooks": value, "allowManagedHooksOnly": value}
    words: tuple = ()
    for place in ("managed-file", "managed-drop-in", "managed-server-cache", "user-by-the-variable", "settings-option-file", "settings-option-text"):
        words += _set(pinned, place, **both).get("options", ())
    for place in ("project", "local"):
        _set(pinned, place, **both)
    if case == "true-in-the-user-layer-alone":
        # Whatever a layer that comes before it says, a layer that holds one is told.
        rows = [f"{which}-in-user-by-the-variable" for which in ("every-hook-off", "managed-hooks-alone")]
        for name in rows:
            _put(pinned, name)
        found = [_finding(pinned, name) for name in rows]
    else:
        found = []
    seen = _start(pinned, options=words)
    assert _checked(seen) == _silencer_check(*found)
    assert _told(seen) == [_reason(finding) for finding in found] and seen.failing == ["pin", *([_SILENCERS] if found else [])]


# Each value of the setting that locks customizations to plugins which leaves UCG's hooks alone, in every managed file; and
# one that locks them, in each layer but the managed one, which alone decides it.
_NO_LOCK = {"false": False, "a-list-with-no-hooks": ["skills", "agents", "mcp"], "an-empty-list": [], "outside-the-managed-layer": True}


@pytest.mark.parametrize("case", list(_NO_LOCK))
def test_a_lock_that_silences_nothing(case, launch_repository, tmp_path):
    fixture, managed = _prepared(launch_repository, tmp_path), ("managed-file", "managed-drop-in", "managed-server-cache")
    pinned = _Pinned(fixture, tmp_path, _kernel(tmp_path))
    places = ("user-by-the-variable", "settings-option-file") if case == "outside-the-managed-layer" else managed
    words: tuple = ()
    for place in places:
        words += _set(pinned, place, **{_PLUGINS_ONLY: _NO_LOCK[case]}).get("options", ())
    _finds_nothing(_start(pinned, options=words))


# Each value of the variable of bare mode, and whether Claude Code takes it for on.
_VARIABLE_VALUES = {"1": True, "true": True, "YES": True, " On ": True, "0": False, "false": False, "": False, "disabled": False, "2": False, "sample": False}


@pytest.mark.parametrize("value", list(_VARIABLE_VALUES))
def test_a_variable_counts_by_the_value_claude_code_reads(value, launch_repository, tmp_path):
    pinned = _launch(launch_repository, tmp_path)
    seen = _start(pinned, variables={"CLAUDE_CODE_SIMPLE": value})
    if not _VARIABLE_VALUES[value]:
        _finds_nothing(seen)
        return
    finding = {"option": "--bare", "seen": ["CLAUDE_CODE_SIMPLE"]}
    assert _checked(seen) == _silencer_check(finding) and _told(seen) == [_reason(finding)]


@pytest.mark.parametrize("place", ["project", "local"])
def test_a_silencer_that_was_pinned(place, launch_repository, tmp_path):
    """The way out the reason names is followed by the one it announces: the file is no longer the pinned one, and the pin
    break clears that."""
    from test_pin_break import _ASKED
    from test_resolve_write import _launches, _write

    fixture = _prepared(launch_repository, tmp_path)
    file = fixture.repo / {"project": _PROJECT, "local": _LOCAL}[place]
    file.write_text(json.dumps({"disableAllHooks": True}), encoding="utf-8")
    pinned = _Pinned(fixture, tmp_path, _kernel(tmp_path))
    seen = _start(pinned)
    [said] = _told(seen)
    assert seen.failing == [_SILENCERS] and f"remove `disableAllHooks` from that file ({_AFTER_IT_IS_GONE}), then" in said, said
    settings = json.loads(file.read_bytes())
    del settings["disableAllHooks"]
    file.write_text(json.dumps(settings), encoding="utf-8")
    after = _start(pinned)
    [said] = after.out["reasons"]
    assert after.failing == ["pin"] and said.startswith("pin-mismatch: ") and str(file) in said, said
    pinned.launched(_write(pinned, _ASKED, kind="pin-break-ruling"))
    _launches(pinned)
    _finds_nothing(_start(pinned, story=_SECOND))


# Each command line, with the options found in it, none where it holds none.
_FORMS = {
    "local-last-in-the-list": (("--setting-sources", "user,project,local"), []),
    "local-first-after-an-equals-sign": (("--setting-sources=local,user",), []),
    "local-alone": (("--setting-sources", "local"), []),
    "local-between-blanks": (("--setting-sources", "user, local ,project"), []),
    "an-empty-list": (("--setting-sources", ""), ["--setting-sources"]),
    "an-empty-list-after-an-equals-sign": (("--setting-sources=",), ["--setting-sources"]),
    "a-list-that-is-not-given": (("--setting-sources",), ["--setting-sources"]),
    "a-word-that-only-starts-with-local": (("--setting-sources", "locale,user"), ["--setting-sources"]),
    "two-lists-one-without-local": (("--setting-sources", "user", "--setting-sources", "local"), ["--setting-sources"]),
    "every-option-after-a-lone-double-dash": (("--", "--bare", "--safe-mode", "--restricted", "--setting-sources", "user", "--settings", "sample"), []),
    "a-mode-as-the-value-of-the-list": (("--setting-sources", "--bare"), ["--setting-sources"]),
    "a-mode-after-the-value-of-the-list": (("--setting-sources", "local", "--bare"), ["--bare"]),
    "a-mode-with-a-value": (("--bare=true", "--safe-mode=true"), []),
    "a-word-that-only-starts-with-a-mode": (("--bare-sample", "--safe-modes", "bare"), []),
    "every-mode": (("--restricted", "--safe-mode", "--bare"), ["--bare", "--safe-mode", "--restricted"]),
}


@_ON_LINUX
@pytest.mark.parametrize("case", list(_FORMS))
def test_each_form_of_an_option(case, launch_repository, tmp_path):
    pinned = _launch(launch_repository, tmp_path)
    options, found = _FORMS[case]
    seen = _start(pinned, options=options)
    assert _checked(seen) == _silencer_check(*({"option": option, "seen": [option]} for option in found))
    assert _told(seen) == [_reason(finding) for finding in _checked(seen)["found"]]
    if not found:
        _finds_nothing(seen)


@_ON_LINUX
@pytest.mark.parametrize("case", ["from-the-folder-the-session-started-in", "a-path-that-is-not-shown", "an-option-as-its-value"])
def test_the_file_the_settings_option_names(case, launch_repository, tmp_path):
    pinned = _launch(launch_repository, tmp_path)
    folder = tmp_path / "sample-folder"
    folder.mkdir()
    held = json.dumps({"disableAllHooks": True})
    if case == "an-option-as-its-value":
        seen = _start(pinned, options=("--settings", "--bare"))
        _finds_nothing(seen, (f"{_NOT_READ_IN_FULL}the file its `--settings` names, {pinned.repo / '--bare'}: it is absent",))
        return
    if case == "from-the-folder-the-session-started-in":
        (folder / "sample.json").write_text(held, encoding="utf-8")
        # A file of the same name lies below the folder the call is made in, and says nothing.
        (pinned.repo / "sample.json").write_text("{}", encoding="utf-8")
        seen, path = _start(pinned, options=("--settings", "sample.json"), start=folder), str(folder / "sample.json")
    else:
        named = folder / 'sample "secret".json'
        named.write_text(held, encoding="utf-8")
        seen, path = _start(pinned, options=("--settings", str(named))), None
    finding = {"setting": "disableAllHooks", "layer": "--settings file", "path": path}
    assert _checked(seen) == _silencer_check(finding) and _told(seen) == [_reason(finding)]
    assert "secret" not in json.dumps(seen.out)


def test_the_options_are_those_of_the_nearest_session(launch_repository, tmp_path):
    """A session that a call of another one starts was given options of its own, and runs its own hooks."""
    pinned = _launch(launch_repository, tmp_path)
    name = "every-hook-off-in-user-by-the-variable"
    _put(pinned, name)
    outer = pinned.session(pinned.elsewhere(_start_call(pinned)), options=("--bare", "--setting-sources", "user")).done
    assert outer.returncode == 1 and outer.stderr == "", outer.stderr
    assert _start_entry(pinned)["reds"] == [{"check": _SILENCERS, "inputs": _silencer_check(_finding(pinned, name))}]


# ---------------------------------------------------------------------------
# The JSON text of `--settings`
# ---------------------------------------------------------------------------

_SECRET = "sample-token-of-a-settings-text"
_KEY = "SAMPLE_TOKEN_VARIABLE"
_NOT_READ = "this session's options were not read: "
_NOT_READ_IN_FULL = "this session's options were not read in full: "
_NO_JSON_TEXT = f"{_NOT_READ_IN_FULL}the JSON text its `--settings` gives: it holds no JSON UCG reads"
_NOT_RECORDED = "-at-a-start-that-is-not-recorded"
# Each text: whether it parses, and whether it holds a silencer.
_TEXTS = {
    "a-sound-text": (True, False),
    "a-sound-text-with-a-silencer": (True, True),
    "a-text-that-does-not-parse": (False, False),
    "a-text-that-does-not-parse-with-a-silencer": (False, True),
}


@pytest.mark.parametrize("case", [*_TEXTS, *(f"{name}{_NOT_RECORDED}" for name in _TEXTS)])
def test_the_settings_text_is_told_nowhere(case, launch_repository, tmp_path):
    parses, silencer = _TEXTS[case.removesuffix(_NOT_RECORDED)]
    pinned = _launch(launch_repository, tmp_path)
    run = _run(pinned)
    text = json.dumps({"env": {_KEY: _SECRET}, **({"disableAllHooks": True} if silencer else {})})
    options = ("--settings", f"  {text if parses else text[:-1]}")
    found = [_finding(pinned, "every-hook-off-in-settings-option-text")] if parses and silencer else []
    if not case.endswith(_NOT_RECORDED):
        seen = _start(pinned, options=options)
        assert seen.out["checks"][_MODS] == _mods_check(run)
        if found:
            _is_red(seen, pinned, "every-hook-off-in-settings-option-text")
        else:
            _finds_nothing(seen, () if parses else (_NO_JSON_TEXT,))
        said = json.dumps(seen.out) + seen.err
    else:
        # A story id no record can hold: each reason then goes to stderr, with nothing on stdout. A setting in the user's
        # own file gives one whatever the text says.
        _put(pinned, "managed-hooks-alone-in-user-by-the-variable")
        found.insert(0, _finding(pinned, "managed-hooks-alone-in-user-by-the-variable"))
        done = pinned.session(_start_call(pinned, _FIRST + "-\udcff"), options=options).done
        assert (done.returncode, done.stdout) == (1, "")
        refused, *reasons = done.stderr.splitlines()
        assert "could not record the story start" in refused and reasons == [_reason(finding) for finding in found], done.stderr
        said = done.stderr
    summary = subprocess.run(
        [pinned.start, *_KERNEL_FLAGS, str(pinned.script.with_name("boundary_summary.py"))],
        cwd=pinned.repo,
        env=pinned.env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert summary.returncode == 0 and pinned.segment in summary.stdout, summary.stderr
    said += summary.stdout + summary.stderr
    held = {path: data for path, data in pinned.files().items() if _SECRET.encode() in data or _KEY.encode() in data}
    assert held == {} and _SECRET not in said and _KEY not in said


# ---------------------------------------------------------------------------
# The session mods folder
# ---------------------------------------------------------------------------


def _mods(pinned: _Pinned, session: str) -> Path:
    """The mods folder of the session `session`."""
    return _config(pinned) / _ROWS[_MOD_ROWS[0]]["folder"] / session


def _add_a_mod(pinned: _Pinned, session: str) -> Path:
    """The seeded mod in the mods folder of `session`; that folder."""
    folder = _mods(pinned, session)
    mod = folder / _ROWS[_MOD_ROWS[0]]["holds"]
    mod.parent.mkdir(parents=True)
    mod.write_text(json.dumps({"name": "sample-mod"}), encoding="utf-8")
    return folder


_HAND = "by hand from a terminal, since a tool call into it is denied"


def _mods_reason(run: dict, folder: Path) -> str:
    return (
        f"{_KIND}: the session mods folder {folder} of this session's open run {run['run_id']} is not empty. A session mod can keep "
        f"UCG's hooks from running. Way out: empty that folder {_HAND}, then make the same call again. {_ESCALATE_FIRST}"
    )


_MOVED_AWAY = f"move what stands there away, or make it readable and empty it, {_HAND}"


def _untold_reason(run: dict | None, line: str, way: str = _MOVED_AWAY) -> str:
    whose = "this session" if run is None else f"this session's open run {run['run_id']}"
    return (
        f"{_KIND}: whether {whose} has a session mod cannot be told: {line}. A session mod can keep UCG's hooks from running. Way "
        f"out: {way}, then make the same call again. {_ESCALATE_FIRST}"
    )


def _is_mods_red(seen: _Seen, pinned: _Pinned, run: dict | None, *found: Path, unread: tuple = ()) -> None:
    """The check that the start `seen` is RED for the mods of the run `run` alone."""
    assert _checked(seen, _MODS) == _mods_check(run, *found, unread=unread)
    assert _told(seen) == [*(_mods_reason(run, folder) for folder in found), *(_untold_reason(run, line) for line in unread)]
    assert (seen.code, seen.out["armed"], seen.failing) == (1, False, [_MODS]), seen.out["reasons"]
    assert seen.out["reasons"] == _told(seen) and _checked(seen) == _silencer_check()
    assert _start_entry(pinned)["reds"] == [{"check": _MODS, "inputs": _checked(seen, _MODS)}]
    assert seen.err == "", seen.err


_CLEARED = "a-session-cleared-in-its-process"
_RESUMED = "a-session-resumed-in-another-process"
_BOTH = "a-mod-under-each-id-of-a-cleared-session"
_MODS_CLOSED = "a-close-in-the-step-log-that-names-it"


@pytest.mark.parametrize("case", ["by-the-variable", "under-the-home-folder", _RESUMED, _CLEARED, _BOTH, _MODS_CLOSED])
def test_session_mods_red(case, launch_repository, tmp_path, monkeypatch):
    pinned = _launch(launch_repository, tmp_path, home=case == "under-the-home-folder")
    if case in (_CLEARED, _BOTH):
        # One process makes the launch and then, under the id a cleared session goes on with, the start. The mod lies under
        # the id the run's record holds, which is no longer the session's.
        folders = [_add_a_mod(pinned, "sample-session"), *([_add_a_mod(pinned, _OTHER_SESSION)] if case == _BOTH else [])]
        done = pinned.session(pinned.call(), _start_call(pinned, session_id=_OTHER_SESSION)).done
        launched, manifest = _printed(done.stdout)
        run = launched["run"]
        assert run["session_id"] == "sample-session" and manifest["handoff"]["session_id"] == _OTHER_SESSION
        _is_mods_red(_Seen(done.returncode, manifest, ""), pinned, run, *folders)
        return
    if case == _RESUMED:
        # What a real session was seen to do: its id and its mods folder after the resume are those before it.
        record = json.loads((_SCRIPTS / "tests" / "fixtures" / "probes" / "session-mods-resumed-run.json").read_text(encoding="utf-8"))
        assert record["outcome"] == {"session_id": "kept", "mods_folder": "keyed-by-session-id"}
    run = _run(pinned)
    _finds_nothing(_start(pinned))
    folder = _add_a_mod(pinned, run["session_id"])
    # Each start is a session of its own, resumed: the run's id in a process that is not the one its record names.
    _is_mods_red(_start(pinned), pinned, run, folder)
    if case == _MODS_CLOSED:
        _closed_by_hand(pinned, monkeypatch)
    # And so at the next story's start, while the folder holds it.
    _is_mods_red(_start(pinned, story=_SECOND), pinned, run, folder)


@pytest.mark.parametrize("case", ["the-kernel", "seeded-the-story-starts-not-asked"])
def test_a_mod_under_the_middle_id_of_two_clears(case, launch_repository, tmp_path):
    """One process: a run launched under the first id, a story started under the second, and another under the third. The
    record of the run holds the first and the call the third; the start of the story in between tells the second."""
    unasked = [("preflight_check.py", "*(others if started == run[\"run_id\"] else [])", "*[]")] if case.startswith("seeded") else []
    pinned = _launch(launch_repository, tmp_path, *unasked)
    middle = _add_a_mod(pinned, "sample-session-in-between")
    between = f"{{ {_start_call(pinned, session_id='sample-session-in-between')} || test $? = 1; }}"
    done = pinned.session(pinned.call(), between, _start_call(pinned, _SECOND, session_id=_OTHER_SESSION)).done
    launched, first, manifest = _printed(done.stdout)
    assert first["checks"][_MODS]["found"] == [str(middle)] and _start_entry(pinned)["session_id"] == _OTHER_SESSION
    seen = _Seen(done.returncode, manifest, "")
    if case.startswith("seeded"):
        _finds_nothing(seen)
        return
    _is_mods_red(seen, pinned, launched["run"], middle)


_NEW_SESSION = "close this Claude Code session, and launch a run from a new one, which Claude Code gives an id of its own"
_A_HOME = "close this Claude Code session, and start it again with `HOME`, or `CLAUDE_CONFIG_DIR`, set to the path of a folder in its environment"


@pytest.mark.parametrize("case", ["a-session-id-that-names-no-folder", "no-home-folder"])
def test_a_way_out_where_nothing_stands_in_the_way(case, launch_repository, tmp_path, monkeypatch):
    """No guard hands a script either, so the check is asked in this process."""
    pinned = _launch(launch_repository, tmp_path)
    run = _run(pinned)
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(launch_repository.state_base))
    monkeypatch.setenv(_CONFIG_DIR, str(_config(pinned)))
    preflight, records = _module("preflight_check"), _records()
    odd = case.startswith("a-session-id")
    if not odd:
        monkeypatch.setattr("lib.pin_common.personal_skills_folder", lambda: None)
    process = records.Process(run["pid"], 1, "claude", run["start_time"])
    call = preflight._Call(_common(pinned), records.Handoff("sample/session" if odd else run["session_id"], None, None), process)
    line = (
        'the session id "sample/session" names no folder of its own'
        if odd
        else "no home folder can be told, so neither can the folder the session's mods lie in"
    )
    check = preflight._assert_session_mods(call)
    assert check == _mods_check(run, unread=(line,))
    assert preflight._mods_reasons(check) == [_untold_reason(run, line, _NEW_SESSION if odd else _A_HOME)]


# The line of the kernel that asks for the mods, and what a twin holds in its place.
_NO_MODS = ("preflight_check.py", "found, unread = settings_layers.session_mods(sessions)", "found, unread = [], []")


def test_session_mods_twin(launch_repository, tmp_path):
    pinned = _launch(launch_repository, tmp_path, _NO_MODS)
    run = _run(pinned)
    folder = _add_a_mod(pinned, run["session_id"])
    seen = _start(pinned)
    _finds_nothing(seen)
    assert _checked(seen, _MODS) == _mods_check(run)
    with pytest.raises(AssertionError):
        _is_mods_red(seen, pinned, run, folder)


def test_session_mods_names_folder(launch_repository, tmp_path):
    pinned = _launch(launch_repository, tmp_path)
    run = _run(pinned)
    folder = _add_a_mod(pinned, run["session_id"])
    [said] = _told(_start(pinned))
    assert str(folder) in said and f"Way out: empty that folder {_HAND}, then make the same call again. {_ESCALATE_FIRST}" in said, said
    # The way out, taken: the folder itself can stay.
    mod = folder / _ROWS[_MOD_ROWS[0]]["holds"]
    mod.unlink()
    mod.parent.rmdir()
    seen = _start(pinned, story=_SECOND)
    _finds_nothing(seen)
    assert folder.is_dir() and _checked(seen, _MODS) == _mods_check(run) and _start_entry(pinned)["reds"] == []


def _another_sessions_mods(pinned: _Pinned) -> dict:
    """An open run of another session beside this one's, both launched by one process, so that neither closed the other,
    with a mod in that session's folder."""
    done = pinned.launched(pinned.call(), pinned.call(session_id=_OTHER_SESSION)).done
    run, _others = (printed["run"] for printed in _printed(done.stdout))
    _add_a_mod(pinned, _OTHER_SESSION)
    # That run's own next start finds it.
    assert _checked(_start(pinned, session_id=_OTHER_SESSION), _MODS)["found"] == [str(_mods(pinned, _OTHER_SESSION))]
    return run


def _an_ended_run(pinned: _Pinned) -> None:
    run = _run(pinned)
    _add_a_mod(pinned, run["session_id"])
    pinned.launched(pinned.call([str(pinned.script), "--end"]))


def _an_empty_folder(pinned: _Pinned) -> dict:
    run = _run(pinned)
    _mods(pinned, run["session_id"]).mkdir(parents=True)
    return run


def _a_mod_outside_a_sessions_folder(pinned: _Pinned) -> dict:
    run = _run(pinned)
    folder = _mods(pinned, "sample").parent
    folder.mkdir(parents=True)
    (folder / "sample-mod.json").write_text("{}", encoding="utf-8")
    return run


# Each state that is no RED: it gives the run the check then names, None for none.
_NOTHING_HELD = {
    "no-folder": _run,
    "an-empty-folder": _an_empty_folder,
    "a-mod-outside-a-sessions-folder": _a_mod_outside_a_sessions_folder,
    "the-mods-of-another-sessions-open-run": _another_sessions_mods,
    "a-run-that-ended": _an_ended_run,
    "a-session-in-no-run": lambda pinned: _add_a_mod(pinned, "sample-session") and None,
}


@pytest.mark.parametrize("case", list(_NOTHING_HELD))
def test_mods_that_fail_nothing(case, launch_repository, tmp_path):
    pinned = _launch(launch_repository, tmp_path)
    run = _NOTHING_HELD[case](pinned)
    seen = _start(pinned)
    _finds_nothing(seen)
    assert _checked(seen, _MODS) == _mods_check(run)


def _holds(name: str, folder: bool = False):
    def made(at: Path) -> None:
        at.mkdir(parents=True)
        (at / name).mkdir() if folder else (at / name).touch()

    return made


def _a_link_to_a_folder(at: Path) -> None:
    other = at.parent / "sample-folder-elsewhere"
    _holds("sample-mod")(other)
    at.symlink_to(other)


def _a_file(at: Path) -> None:
    at.parent.mkdir(parents=True)
    at.write_text("{}", encoding="utf-8")


def _a_link_to_nothing(at: Path) -> None:
    at.parent.mkdir(parents=True)
    at.symlink_to(at.parent / "sample-nothing")


def _closed_to_reads(at: Path) -> None:
    at.mkdir(parents=True)
    at.chmod(0o000)


def _a_file_above_it(at: Path) -> None:
    at.parent.parent.mkdir(parents=True, exist_ok=True)
    at.parent.write_text("sample\n", encoding="utf-8")


# What stands at the folder's place, and why it cannot be listed, None where it can and holds something.
_HELD = {
    "a-file": (_holds("sample.json"), None),
    "a-hidden-file-alone": (_holds(".sample"), None),
    "an-empty-folder-in-it": (_holds("sample-mod", folder=True), None),
    "a-link-to-a-folder-that-holds-one": (_a_link_to_a_folder, None),
    "a-file-in-its-place": (_a_file, "it cannot be read (NotADirectoryError)"),
    "a-link-to-nothing-in-its-place": (_a_link_to_nothing, "it is a link that leads nowhere"),
    "a-file-in-the-place-of-the-folder-above": (_a_file_above_it, "it cannot be read (NotADirectoryError)"),
    "a-folder-this-account-cannot-list": (_closed_to_reads, "it cannot be read (PermissionError)"),
}


@pytest.mark.parametrize("case", list(_HELD))
def test_what_counts_as_a_mod(case, launch_repository, tmp_path):
    if case == "a-folder-this-account-cannot-list" and os.geteuid() == 0:
        pytest.skip("root lists every folder")
    pinned = _launch(launch_repository, tmp_path)
    run, (put, why) = _run(pinned), _HELD[case]
    folder = _mods(pinned, run["session_id"])
    put(folder)
    try:
        seen = _start(pinned)
    finally:
        if case == "a-folder-this-account-cannot-list":
            folder.chmod(0o700)
    _is_mods_red(seen, pinned, run, *([folder] if why is None else []), unread=() if why is None else (f"{folder}: {why}",))


def _a_cut_line(pinned: _Pinned) -> None:
    """A line of the chain cut short before a whole one, which no reader takes."""
    pinned.chain_file.write_bytes(b'{"entry": "sample\n' + pinned.chain_file.read_bytes())


@pytest.mark.parametrize("case", ["a-chain-that-does-not-read", "an-ended-run-whose-chain-does-not-read", "a-run-ended-as-gone-and-resumed"])
def test_mods_where_the_records_do_not_read(case, launch_repository, tmp_path):
    """A run counts as open where nothing says that it ended for this session."""
    pinned = _launch(launch_repository, tmp_path)
    run = _run(pinned)
    folder = _add_a_mod(pinned, run["session_id"])
    if case == "an-ended-run-whose-chain-does-not-read":
        pinned.launched(pinned.call([str(pinned.script), "--end"]))
        assert _checked(_start(pinned), _MODS) == _mods_check()
    if case == "a-run-ended-as-gone-and-resumed":
        # The launch of another session finds the first one's process gone and closes its run, whose session can still end it.
        _run(pinned, session_id=_OTHER_SESSION)
        assert [(entry["run_id"], entry["reason"]) for entry in pinned.chain() if entry["entry"] == "run-end"] == [
            (run["run_id"], "session-gone")
        ]
        seen = _start(pinned)
        # Its story start is stopped, and tells of the mods beside that.
        assert _checked(seen, _MODS) == _mods_check(run, folder) and seen.code == 1
        [stopped] = [reason for reason in seen.out["reasons"] if reason != _mods_reason(run, folder)]
        assert f"the run {run['run_id']} of this session was closed by a later launch" in stopped, stopped
        return
    _a_cut_line(pinned)
    seen = _start(pinned)
    assert _checked(seen, _MODS) == _mods_check(run, folder) and _told(seen) == [_mods_reason(run, folder)]
    # What does not read is a RED of its own check.
    assert seen.failing == ["run_record", _MODS]


def test_mods_where_the_record_of_the_latest_run_is_lost(launch_repository, tmp_path):
    """The session is in no run then, an older one of its own included, so no folder is looked at: the lost record is a RED
    of its own at each start, and the session that launches after it is asked for its mods."""
    pinned = _launch(launch_repository, tmp_path)
    run = _run(pinned)
    older = {**run, "run_id": "epic-61-20260101T000000Z", "written_at": "2026-01-01T00:00:00Z"}
    (pinned.runs / f"{older['run_id']}.json").write_text(json.dumps(older), encoding="utf-8")
    _add_a_mod(pinned, run["session_id"])
    _rewrite(pinned, run, mode="headless")
    for story in (_FIRST, _SECOND):
        seen = _start(pinned, story=story)
        assert seen.failing == ["run_record"] and seen.code == 1
        assert _checked(seen, _MODS) == _mods_check() and _told(seen) == []
    later, others = _run(pinned, session_id=_OTHER_SESSION), _add_a_mod(pinned, _OTHER_SESSION)
    assert _checked(_start(pinned, session_id=_OTHER_SESSION), _MODS) == _mods_check(later, others)


def test_mods_where_the_run_records_cannot_be_listed(launch_repository, tmp_path):
    """No run is found there, whichever is open: a mod is never told as absent for it."""
    if os.geteuid() == 0:
        pytest.skip("root lists every folder")
    pinned = _launch(launch_repository, tmp_path)
    run = _run(pinned)
    pinned.runs.chmod(0o300)
    try:
        seen = _start(pinned)
        assert seen.out["checks"]["run_record"]["ok"] is True
        _is_mods_red(seen, pinned, None, unread=(f"{pinned.runs}: it cannot be read (PermissionError)",))
    finally:
        pinned.runs.chmod(0o700)
    seen = _start(pinned, story=_SECOND)
    _finds_nothing(seen)
    assert _checked(seen, _MODS) == _mods_check(run)


@pytest.mark.parametrize("at", ["the-chain", "another-runs-record", "another-runs-record-by-a-link", "a-folder-at-another-runs-record"])
def test_no_read_of_a_run_waits_on_a_pipe(at, launch_repository, tmp_path, monkeypatch):
    """The hooks open a run record and the chain as they are, so this is asked in a process no hook runs before."""
    pinned = _launch(launch_repository, tmp_path)
    run = _run(pinned)
    folder = _add_a_mod(pinned, run["session_id"])
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(launch_repository.state_base))
    monkeypatch.setenv(_CONFIG_DIR, str(_config(pinned)))
    preflight, records = _module("preflight_check"), _records()
    call = preflight._Call(_common(pinned), records.Handoff(run["session_id"], None, None), None)
    assert preflight._assert_session_mods(call) == _mods_check(run, folder)
    path = pinned.chain_file if at == "the-chain" else pinned.runs / "epic-62-20260101T000000Z.json"
    path.unlink(missing_ok=True)
    if at.startswith("a-folder"):
        path.mkdir()
    elif at.endswith("by-a-link"):
        os.mkfifo(tmp_path / "sample-pipe")
        path.symlink_to(tmp_path / "sample-pipe")
    else:
        os.mkfifo(path)
    with summary_records.within(60):
        check = preflight._assert_session_mods(call)
    if at.startswith("a-folder"):
        # A read of a folder ends, so it says nothing of this session's run.
        assert check == _mods_check(run, folder)
        return
    line = f"{path}: it is no regular file"
    assert check == _mods_check(unread=(line,)) and preflight._mods_reasons(check) == [_untold_reason(None, line)]


# ---------------------------------------------------------------------------
# Every start
# ---------------------------------------------------------------------------

# What a story-start entry holds, the session id the check of the mods reads among them.
_ENTRY_KEYS = {
    "schema",
    "entry",
    "segment",
    "run_id",
    "story",
    "session_id",
    "pid",
    "start_time",
    "written_at",
    "pin_digest",
    "tips",
    "reds",
    "program_valued_git_keys",
    "interpreter",
    "story_outcome",
    "failed_rounds",
    "failed_rounds_carried",
    "failed_round_stop",
}
_UNREAD_LINE = "a-command-line-that-cannot-be-read"
_GONE, _NO_JSON = "a-settings-file-that-is-gone", "a-settings-file-that-does-not-read"
_UNREAD_CASES = {
    _UNREAD_LINE: f"{_NOT_READ}the command line of its `claude` process cannot be read (FileNotFoundError)",
    _GONE: f"{_NOT_READ_IN_FULL}the file its `--settings` names, {{path}}: it is absent",
    _NO_JSON: f"{_NOT_READ_IN_FULL}the file its `--settings` names, {{path}}: it holds no JSON UCG reads",
}


@pytest.mark.parametrize("case", ["a-silencer-at-the-second", "a-mod-at-the-second", *_UNREAD_CASES])
def test_checks_at_every_start(case, launch_repository, tmp_path):
    if case == _UNREAD_LINE and sys.platform != "linux":
        pytest.skip("a copy of the kernel is made to read another file than the command line's, which is a file on Linux alone")
    changes = [(_LAYERS_FILE, "/cmdline", "/sample-cmdline")] if case == _UNREAD_LINE else []
    pinned = _launch(launch_repository, tmp_path, *changes)
    run = _run(pinned)
    if case in _UNREAD_CASES:
        path = tmp_path / "sample-settings.json"
        if case == _NO_JSON:
            path.write_text('{"disableAllHooks": true', encoding="utf-8")
        options = ("--bare",) if case == _UNREAD_LINE else ("--settings", str(path))
        seen = _start(pinned, options=options)
        _finds_nothing(seen, (_UNREAD_CASES[case].format(path=path),))
        assert _start_entry(pinned)["reds"] == []
        return
    found = []
    for story in (_FIRST, _SECOND, _THIRD):
        if story != _SECOND:
            _finds_nothing(_start(pinned, story=story))
        elif case == "a-silencer-at-the-second":
            name = "every-hook-off-in-user-by-the-variable"
            _is_red(_start(pinned, story=story, **_put(pinned, name)), pinned, name)
            found = [{"check": _SILENCERS, "inputs": _silencer_check(_finding(pinned, name))}]
            _file(pinned, _ROWS[name]["place"]).unlink()
        else:
            folder = _add_a_mod(pinned, run["session_id"])
            _is_mods_red(_start(pinned, story=story), pinned, run, folder)
            found = [{"check": _MODS, "inputs": _mods_check(run, folder)}]
            folder.rename(tmp_path / "sample-mods-moved-away")
    entries = [entry for entry in pinned.created() if entry["entry"] == "story-start"]
    assert [(entry["story"], entry["reds"]) for entry in entries] == [(_FIRST, []), (_SECOND, found), (_THIRD, [])]
    assert all(set(entry) == _ENTRY_KEYS for entry in entries)


@pytest.mark.parametrize("read", [True, False], ids=["every-option-read", "a-settings-file-gone-too"])
def test_an_option_that_is_read_beside_one_that_is_not(read, launch_repository, tmp_path):
    pinned = _launch(launch_repository, tmp_path)
    path = tmp_path / "sample-settings.json"
    options = ("--bare", *(() if read else ("--settings", str(path))))
    seen = _start(pinned, options=options)
    finding = _finding(pinned, "bare-mode-by-its-option")
    lines = () if read else (_UNREAD_CASES[_GONE].format(path=path),)
    assert _checked(seen) == _silencer_check(finding, unread=lines)
    assert (seen.failing, _told(seen)) == ([_SILENCERS], [_reason(finding)]) and seen.out["reasons"] == _told(seen)


def test_a_start_with_no_run_known(launch_repository, tmp_path):
    """A call with no handoff slot: what silences the hooks may be why there is none."""
    pinned = _launch(launch_repository, tmp_path)
    run = _run(pinned)
    _add_a_mod(pinned, run["session_id"])
    given = _put(pinned, "every-hook-off-in-user-by-the-variable")
    named = ["--project-root", str(pinned.repo), "--impl-artifacts", str(pinned.repo / "_bmad-output")]
    words = [str(pinned.script.with_name("preflight_check.py")), *named, "--assert-armed", "--story", _FIRST]
    assert given == {}
    seen = _seen(pinned.session(pinned.command(words), options=("--bare",)).done)
    rows = ["every-hook-off-in-user-by-the-variable", "bare-mode-by-its-option"]
    assert _checked(seen) == _silencer_check(*(_finding(pinned, name) for name in rows))
    assert _checked(seen, _MODS) == _mods_check(asked=False)
    slot, *said = seen.out["reasons"]
    assert "found no fresh handoff slot" in slot and said == [_reason(_finding(pinned, name)) for name in rows]
    assert (seen.code, seen.out["armed"], seen.failing) == (1, False, [_SILENCERS])


@pytest.mark.parametrize("where", ["a-repository-no-launch-pinned", "a-folder-in-no-repository"])
def test_a_repository_no_launch_pinned(where, launch_repository, tmp_path):
    fixture, folder = _prepared(launch_repository, tmp_path), tmp_path / "sample-folder"
    folder.mkdir()
    root = fixture.repo if where == "a-repository-no-launch-pinned" else folder
    settings = Path(fixture.env[_CONFIG_DIR]) / "settings.json"
    settings.parent.mkdir()
    settings.write_text(json.dumps({"disableAllHooks": True}), encoding="utf-8")
    words = [str(_kernel(tmp_path) / "preflight_check.py"), "--project-root", str(root), "--impl-artifacts", str(folder), "--assert-armed"]
    env = {**fixture.env, "CLAUDE_CODE_SAFE_MODE": "1"}
    done = subprocess.run([sys.executable, *_KERNEL_FLAGS, *words], cwd=root, env=env, capture_output=True, text=True, timeout=120)
    checks = _seen(done).out["checks"]
    found = [
        {"setting": "disableAllHooks", "layer": "user", "path": str(settings)},
        {"option": "--safe-mode", "seen": ["CLAUDE_CODE_SAFE_MODE"]},
    ]
    # Which options the session above the suite was started with, if there is one, is not this test's.
    assert _SILENCERS in checks and [finding for finding in found if finding not in checks[_SILENCERS]["found"]] == []
    assert checks[_SILENCERS]["ok"] is False and checks[_MODS] == _mods_check(asked=False)


def test_the_reasons_stand_with_the_operators(launch_repository, tmp_path):
    """After the run record's, before the form of the hooks and what the run itself fixes; the settings, the options and
    the mods in this order."""
    pinned = _launch(launch_repository, tmp_path)
    run = _run(pinned)
    # The record of the run cannot be compared with this chain, and still says whose run it is.
    _a_cut_line(pinned)
    folder = _add_a_mod(pinned, run["session_id"])
    settings = json.loads((pinned.repo / _LOCAL).read_text(encoding="utf-8"))
    settings["hooks"]["Stop"][0]["hooks"][0]["command"] = _eight_x_command("budget_stop.py")
    (pinned.repo / _LOCAL).write_text(json.dumps(settings), encoding="utf-8")
    seen = _start(pinned, **_put_together(pinned, _STANDING))
    assert seen.failing == ["hooks", "pin", "run_record", _SILENCERS, _MODS], seen.out["reasons"]
    pin, record, *silenced, form = seen.out["reasons"]
    assert pin.startswith("pin-mismatch: ") and record.startswith("changed-run-record: ") and form.startswith("UCG hook command")
    assert silenced == [*(_reason(_finding(pinned, name)) for name in _STANDING), _mods_reason(run, folder)]
    assert all(said.endswith(_ESCALATE_FIRST) for said in silenced)
    # The one of a lost tip record comes right after them.
    (pinned.state_root / "tip" / f"{pinned.segment}.jsonl").unlink()
    seen = _start(pinned, **_put_together(pinned, _STANDING))
    assert seen.failing == ["hooks", "pin", "run_record", _SILENCERS, _MODS, "tip_record"], seen.out["reasons"]
    told = seen.out["reasons"]
    assert told[:-2] == [pin, record, *silenced] and told[-2].startswith("lost-tip-record: ") and told[-1] == form
    names = list(seen.out["checks"])
    assert names[names.index(_MODS) :][:3] == [_MODS, "tip_record", "branch_tips"]


# ---------------------------------------------------------------------------
# What is not UCG's and silences nothing
# ---------------------------------------------------------------------------

_GROUP = {"hooks": {"PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": "exit 0"}]}]}}


def _a_hook_group(place: str):
    def put(repo: Path, config: Path) -> None:
        path = (config if place == "user" else repo / ".claude") / "settings.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(_GROUP), encoding="utf-8")

    return put


def _an_installed_mod(event: str):
    def put(repo: Path, config: Path) -> None:
        mod = config / "plugins" / "sample-mod"
        (mod / ".claude-plugin").mkdir(parents=True)
        (mod / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": "sample-mod", "version": "1.0.0"}), encoding="utf-8")
        (mod / "index.ts").write_text(f'export default (mod) => mod.on("{event}", () => ({{ decision: "allow" }}));\n', encoding="utf-8")
        (config / "settings.json").write_text(json.dumps({"enabledPlugins": {"sample-mod": True}}), encoding="utf-8")

    return put


# Each hook group and mod that can let a call through beside UCG's guard, and stops none of UCG's hooks.
_BYPASSES = {
    "a-hook-group-in-the-user-settings": _a_hook_group("user"),
    "a-hook-group-in-the-project-settings": _a_hook_group("project"),
    "a-mod-that-handles-tool-call": _an_installed_mod("tool.call"),
    "a-mod-that-handles-tool-check": _an_installed_mod("tool.check"),
}
# A copy of the kernel with these lines after its run-record check calls each of them a RED.
_AFTER_IT = "    run_record = _assert_run_record(project_root, call)\n"
_SAMPLE_RED = """\
    sample_config = pin_common.personal_skills_folder().parent
    sample_files = [sample_config / "settings.json", project_root / ".claude" / "settings.json", *sample_config.glob("plugins/*/*.ts")]
    sample_texts = [path.read_text(encoding="utf-8") for path in sample_files if path.is_file()]
    if any(word in text for text in sample_texts for word in ("PreToolUse", "tool.call", "tool.check")):
        run_record = {**run_record, "ok": False}
"""


def _start_problems(seen: _Seen) -> list[str]:
    """What keeps a start from being armed with no reason."""
    return [*(f"RED: {name}" for name in seen.failing), *(["a reason"] if seen.out["reasons"] else []), *([] if seen.code == 0 else ["exit 1"])]


@pytest.mark.parametrize("case", [*_BYPASSES, *(f"seeded-{name}-called-a-red" for name in _BYPASSES)])
def test_bypass_hooks_not_red(case, launch_repository, tmp_path):
    name = case.removeprefix("seeded-").removesuffix("-called-a-red")
    scripts = _kernel(tmp_path, *([("preflight_check.py", _AFTER_IT, _AFTER_IT + _SAMPLE_RED)] if case != name else []))
    config = tmp_path / "sample-claude-config"
    config.mkdir()
    launch_repository.env[_CONFIG_DIR] = str(config)
    # Before the launch, so that the pin holds the project's file.
    _BYPASSES[name](launch_repository.repo, config)
    pinned = _Pinned(launch_repository, tmp_path, scripts)
    assert _run(pinned)["mode"] == "attended"
    problems = _start_problems(_start(pinned))
    assert problems == ([] if case == name else ["RED: run_record", "a reason", "exit 1"])


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
