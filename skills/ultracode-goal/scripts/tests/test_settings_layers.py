#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for `lib/settings_layers.py`, the one module that reads Claude Code's settings layers, the options of a
session's `claude` process and its mods folder.

- `test_single_reader`: a scan of every Python source UCG ships, by its syntax
  tree (`source_names.py`), for the names of the settings files, the mods folder
  and the hook files of plugins, skills, agents and the repository. Each place
  that names one is one of the known list, which gives the reason it is no
  reader beside the module, and one that is there for the name alone calls
  nothing that reads a file. Its cases whose ids start with `seeded` add a reader
  to a copy, spelled in one way each, and the same scan finds it.
- `test_a_layer_that_does_not_read`, `test_a_file_that_starts_with_a_byte_order_mark`,
  `test_the_folder_of_managed_drop_ins` and `test_no_home_folder`: what is told
  of a settings file that is there and does not read, and of one that does.
  `test_a_text_is_read_as_deep_on_every_stack`: how deep a settings text may
  nest, in a file and in an option, whatever Python's JSON reader could read.
- `test_the_words_of_a_command_line` and `test_a_command_line_that_does_not_read`:
  the options of a `claude` process, from the entry `/proc` gives of it.
  `test_the_words_ps_prints`, `test_a_ps_that_gives_no_words`,
  `test_the_ps_of_this_machine` and `test_ps_is_asked_as_for_the_process_table`:
  the same from `ps`, which a system with no `/proc` is asked through.
- `test_no_other_word_is_told`: a word that is none of the four options, nor the
  path of a file, is in nothing the module gives.
- `test_the_variables_of_the_modes`: which values switch a mode on.
- `test_whether_the_hooks_of_a_checkout_are_off`: the answer the writer of a
  handoff slot is chosen by, where the local file comes first.
- `test_the_copy_of_a_servers_settings`: which file is one.
- `test_a_session_id_that_names_no_folder`: an id no mods folder is named by.

What the module gives a story start is tested in `test_silencers.py`, its
reading of `permissions.allow` in `test_saved_approvals.py`, and which local
settings files a checkout has, with who reads them, in
`test_worktree_settings_file.py`. The module is
loaded inside the tests alone. Every name, key and value is invented, but those
Claude Code gives its own files, settings, options and variables.

Stdlib + pytest only.
"""

from __future__ import annotations

import ast
import contextlib
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

import summary_records
from launched_run import _copy_of_scripts, _SCRIPTS, _records

_READER = "lib/settings_layers.py"

# ---------------------------------------------------------------------------
# One reader
# ---------------------------------------------------------------------------

# A part of a path, or a key of a git configuration, that names a file or a folder which can hold hooks or mods: the
# settings files, the plugins', the skills' and agents' own, and the repository's.
_NAMES = {
    "settings.json",
    "settings.local.json",
    "managed-settings.json",
    "managed-settings.d",
    "remote-settings.json",
    "dev-mods",
    "mods",
    "plugins",
    "installed_plugins.json",
    "plugin.json",
    ".claude-plugin",
    "marketplace.json",
    "hooks",
    "hooks.json",
    "skill.md",
    "agents",
    "core.hookspath",
    ".githooks",
    ".husky",
}
# The two settings that switch hooks off, which no place beside the module names, whatever it reads of a settings file.
_SWITCHES = {"disableallhooks", "allowmanagedhooksonly"}
# What hands over the path or the content of a local settings file: a use of one of these names it too.
_HANDED = {"local_files", "_local_settings_path", "_rewritable", "read_settings", "_local_settings"}

_WRITES = "the arming writer, which reads the local settings file it writes UCG's hook entries and allow rule into"
_SLOT = "slot_writer, which reads UCG's guard commands in a checkout's local settings file"
_REARM = "rearm.py, which writes UCG's hook entries again, and reads them there"
_CHECKS = "preflight_check.py's checks of UCG's hooks"
_ITS_CHECK = "the name of that check in the manifest"
_BASELINE = "the segment launch's reading of permissions.allow, which the segment record holds"
_SPELLED = "the line a launch prints on the skill root UCG's hook commands name, which the arming writer reads for it"
_APPROVALS = "the file whose permissions.allow the one reader is asked for"
_HASH = "the hash of the pinned inputs, and the names of the two settings files among them"
_GUARDS = "the pin library's reading of the skill copy UCG's guard runs from, by its command in the file the pin hashes"
_NAMED = "the file's path in the words of a refusal"
_GIT_KEY = "a key of the git configuration, listed or switched off, whose folder is not opened"
_OWN_HOOK = "the folder UCG's own hook scripts lie in"
_OWN_VERSION = "the marketplace file UCG's own release is read from, for its version"
_SKILL_THERE = "whether a skill is installed, by its file, whose text is not looked at"
_WAY_ON = "whether another linked worktree is a way on beside a live run, by which of a checkout's files holds UCG's hooks"
# Each place of the shipped sources that names one of them, with what it is there for.
_KNOWN = {
    ("health_check_fp.py", "_marketplace_version"): _OWN_VERSION,
    ("health_check_fp.py", "cmd_version"): _OWN_VERSION,
    ("hooks/guard_pretooluse.py", "GIT_PROGRAM_KEYS"): _GIT_KEY,
    ("hooks/guard_pretooluse.py", "_GIT_CALL_READ_OPTIONS"): _GIT_KEY,
    ("hooks/guard_pretooluse.py", "_hook_script_gate"): _OWN_HOOK,
    ("lib/git_call.py", "_GIT_CALL_READ_OPTIONS"): _GIT_KEY,
    ("lib/launch_steps.py", "_armed_guard_writes_slots"): _SLOT,
    ("lib/launch_steps.py", "_rewritable"): _WRITES,
    ("lib/launch_steps.py", "arm"): _WRITES,
    ("lib/launch_steps.py", "armed_settings"): _WRITES,
    ("lib/launch_steps.py", "hook_command"): _OWN_HOOK,
    ("lib/launch_steps.py", "hook_roots"): _WRITES,
    ("lib/launch_steps.py", "own_skill_root"): _OWN_HOOK,
    ("lib/launch_steps.py", "read_settings"): _WRITES,
    ("lib/pin_common.py", "LOCAL_SETTINGS"): _HASH,
    ("lib/pin_common.py", "PROJECT_SETTINGS"): _HASH,
    ("lib/pin_common.py", "_guard_root"): _GUARDS,
    ("lib/pin_common.py", "_inputs"): _HASH,
    ("lib/pin_common.py", "_local_settings_path"): _HASH,
    ("lib/pin_common.py", "_project_inputs"): _HASH,
    ("lib/pin_common.py", "input_path"): _HASH,
    ("lib/segment_summary.py", "_approval_lines"): _APPROVALS,
    ("lib/ucg_records.py", "_why_no_worktree"): _WAY_ON,
    ("lib/vocab.py", "GIT_PROGRAM_KEYS"): _GIT_KEY,
    ("preflight_check.py", "_ARMING_CHECKS"): _ITS_CHECK,
    ("preflight_check.py", "_assert_hook_env"): _CHECKS,
    ("preflight_check.py", "_assert_hooks"): _CHECKS,
    ("preflight_check.py", "_assert_saved_approvals"): _APPROVALS,
    ("preflight_check.py", "_baseline_kept"): _HASH,
    ("preflight_check.py", "_hook_entries"): _CHECKS,
    ("preflight_check.py", "_kernel_command_problem"): _OWN_HOOK,
    ("preflight_check.py", "_launch_segment"): _WRITES,
    ("preflight_check.py", "_leftover_gh_rules"): _APPROVALS,
    ("preflight_check.py", "_permissions_allow"): _BASELINE,
    ("preflight_check.py", "_pin_break"): _WRITES,
    ("preflight_check.py", "_rearmed_hashes"): _WRITES,
    ("preflight_check.py", "_reds"): _ITS_CHECK,
    ("preflight_check.py", "_refuse_a_rule_no_record_can_hold"): _BASELINE,
    ("preflight_check.py", "_refuse_a_worktrees_copy"): _WRITES,
    ("preflight_check.py", "_renamed_tea_skills"): _SKILL_THERE,
    ("preflight_check.py", "_settings_files_reason"): _CHECKS,
    ("preflight_check.py", "_skills_installed"): _SKILL_THERE,
    ("preflight_check.py", "_spelling_line"): _SPELLED,
    ("preflight_check.py", "build_assert_armed"): _ITS_CHECK,
    ("rearm.py", "_changed_files"): _REARM,
    ("rearm.py", "_chosen_folder"): _REARM,
    ("rearm.py", "_commands"): _REARM,
    ("rearm.py", "_entry_faults"): _REARM,
    ("rearm.py", "_hook_scripts"): _REARM,
    ("rearm.py", "_hooked_folder"): _REARM,
    ("rearm.py", "_names_ucg_hooks"): _REARM,
    ("rearm.py", "_no_witness"): _REARM,
    ("rearm.py", "_rearm_left_behind"): _REARM,
    ("rearm.py", "_runs_ucg_hooks"): _REARM,
    ("rearm.py", "_shown"): _REARM,
    ("rearm.py", "_three_steps"): _REARM,
    ("rearm.py", "rearm"): _REARM,
    ("run_launch.py", "_hooks_not_armed"): _NAMED,
}


def _places(scripts: Path, names: set[str] = _NAMES | _SWITCHES, handed: set[str] = _HANDED) -> set[tuple[str, str]]:
    """Each place of the sources under `scripts` that names one of `names` or uses one of `handed`, the module that reads
    them all aside: its file, and the function or the constant it stands in.

    It reads the texts a place spells out, and follows no value further: it does not see a name written in bytes, one put
    together in another function or from character codes, or a glob that matches the folder or the file without naming it.
    So it holds the readers there are to one module, and proves of new code only that it spells none of these names."""
    import source_names

    sources, found = source_names.Sources(scripts), set()
    for node, place in sources.expressions():
        if place.file == _READER:
            continue
        name = getattr(node, "attr", getattr(node, "id", None))
        named = name in handed and place.name != name
        parts = [part for text in sources.texts(node, place) for part in re.split(r"[/\\=\0]", text)]
        if named or any(part.lower() in names for part in parts):
            found.add((place.file, place.name))
    return found


def _switched(scripts: Path) -> set[tuple[str, str]]:
    """Each place that names one of the two settings, on the list or not."""
    return _places(scripts, _SWITCHES, set())


def _below_a_folder(scripts: Path) -> set[tuple[str, str]]:
    """Each place of the sources under `scripts` that puts the name of the local settings file below a folder, however it
    spells the two, and so chooses a checkout's file by itself."""
    import source_names

    sources, name = source_names.Sources(scripts), ".claude/settings.local.json"
    return {
        (place.file, place.name)
        for node, place in sources.expressions()
        if any(text.endswith(name) and text != name for text in sources.texts(node, place))
    }


# The reasons by which a place names a file and opens none, and the calls that would read one.
_OPENS_NONE = {_ITS_CHECK, _APPROVALS, _NAMED, _OWN_HOOK, _SKILL_THERE, _WAY_ON}
_READING_CALLS = {"open", "read", "read_text", "read_bytes", "file_bytes", "load", "loads", "read_settings", "_rewritable", "_local_settings"}


def _opened(scripts: Path) -> set[tuple[str, str]]:
    """Each place of the known list that is there to name a file alone, and calls what would read one."""
    import source_names

    trees = source_names.Sources(scripts).trees
    named = [place for place, why in _KNOWN.items() if why in _OPENS_NONE]
    return {
        (file, name)
        for file, name in named
        for node in trees[file].body
        if getattr(node, "name", None) == name
        for call in ast.walk(node)
        if isinstance(call, ast.Call) and getattr(call.func, "attr", getattr(call.func, "id", None)) in _READING_CALLS
    }


_AT_A_KNOWN_PLACE = "a-reading-where-the-file-is-only-named"
_OF_THE_SLOT_WRITER = "a-setting-read-by-the-writer-of-the-slot"
# Each reader a copy of the kernel is given: the file it is added to, and its text.
_SEEDED = {
    "the-name-spelled-whole": ("run_launch.py", 'def _sample(root):\n    return (root / ".claude/settings.json").read_text()\n'),
    "the-name-built-from-parts": (
        "status_render.py",
        'def _sample(root):\n    name = "settings" + ".local"\n    return Path(root, ".claude", f"{name}.json").read_text()\n',
    ),
    "through-the-constant-of-the-pin-library": (
        "gate_eval.py",
        "from lib import pin_common as _held\n\n\ndef _sample(root):\n    return (root / _held.LOCAL_SETTINGS).read_text()\n",
    ),
    "through-the-reader-of-the-arming": (
        "run_launch.py",
        'def _sample(root):\n    return launch_steps.read_settings(root).get("sample")\n',
    ),
    "through-the-function-that-names-the-files": (
        "status_render.py",
        "def _sample(root):\n    return settings_layers.local_files(root).read.read_text()\n",
    ),
    "the-managed-file-by-join": (
        "lib/boundary.py",
        'def _sample():\n    parts = ("managed", "settings.json")\n    return open("/etc/claude-code/" + "-".join(parts)).read()\n',
    ),
    "the-managed-drop-ins-by-format": (
        "lib/start_check.py",
        'def _sample(root):\n    return sorted(root.glob("{}-settings.d/*.json".format("managed")))\n',
    ),
    "the-servers-cache-in-a-hook": (
        "hooks/budget_stop.py",
        '_SAMPLE = "remote-%s.json" % "settings"\n\n\ndef _sample(root):\n    return open(os.path.join(root, _SAMPLE)).read()\n',
    ),
    "the-mods-folder-by-with-name": ("rearm.py", 'def _sample(folder):\n    return os.listdir(folder.with_name("dev" + "-mods"))\n'),
    "an-installed-mod": ("red_ids.py", 'def _sample(root):\n    return (root / "sample-mod" / "plugin.json").read_text()\n'),
    "the-hooks-of-a-plugin": ("claim_check.py", 'def _sample(root):\n    return (root / "hooks").joinpath("hooks" + ".json").read_text()\n'),
    "the-frontmatter-of-a-skill": ("lib/ids.py", 'def _sample(root):\n    return [each.read_text() for each in root.glob("*/SKILL.md")]\n'),
    "the-frontmatter-of-an-agent": (
        "moved_ac_check.py",
        'def _sample(root):\n    folder = root / ".claude" / "agents"\n    return [each.read_text() for each in folder.iterdir()]\n',
    ),
    "a-hook-of-the-repository": ("probe_servers.py", 'def _sample(common):\n    return open(f"{common}/hooks/pre-commit").read()\n'),
    "the-setting-that-moves-the-repositorys-hooks": ("lib/launch_steps.py", 'def _sample():\n    return git_call(["config", "core." + "hooksPath"])\n'),
    _AT_A_KNOWN_PLACE: (
        "preflight_check.py",
        "def _leftover_gh_rules(root):\n    return json.loads((root / pin_common.LOCAL_SETTINGS).read_text())\n",
    ),
    _OF_THE_SLOT_WRITER: (
        "lib/launch_steps.py",
        'def _armed_guard_writes_slots(folder):\n    return "disableAllHooks" not in read_settings(folder)\n',
    ),
    "a-setting-that-switches-the-hooks-off": ("gate_eval.py", 'def _sample(settings):\n    return settings["disable" + "AllHooks"]\n'),
}


@pytest.mark.parametrize("case", ["the-shipped-sources", *(f"seeded-{name}" for name in _SEEDED)])
def test_single_reader(case, tmp_path):
    if case == "the-shipped-sources":
        assert (_SCRIPTS / _READER).is_file(), "no one module reads the settings layers"
        found = _places(_SCRIPTS)
        assert found - _KNOWN.keys() == set(), "a place names a settings, a mods or a hook file and is not on the list"
        assert _KNOWN.keys() - found == set(), "the list holds a place that names none any more"
        assert _switched(_SCRIPTS) == set(), "a place on the list reads for itself whether the hooks are off"
        assert _opened(_SCRIPTS) == set(), "a place that is on the list for the name alone reads a file"
        return
    file, added = _SEEDED[case.removeprefix("seeded-")]
    scripts = _copy_of_scripts(tmp_path)
    source = scripts / file
    held = source.read_text(encoding="utf-8")
    source.write_text(f"{held}\n\n{added}", encoding="utf-8")
    if case.endswith(_AT_A_KNOWN_PLACE):
        assert _opened(scripts) == {(file, "_leftover_gh_rules")}
        return
    if case.endswith(_OF_THE_SLOT_WRITER):
        assert _switched(scripts) == {(file, "_armed_guard_writes_slots")}
        return
    # The copy's own places are those of the shipped sources, and the one added.
    before = _places(_SCRIPTS)
    assert {place for place in _places(scripts) - before if place[1] != "_SAMPLE"} == {(file, "_sample")}


# ---------------------------------------------------------------------------
# The module, asked by itself
# ---------------------------------------------------------------------------

_BOTH = {"disableAllHooks": True, "allowManagedHooksOnly": True}
_PID = 424243


class _Layers:
    """The module with each folder it reads under a folder of the test's own, and what stands in them."""

    def __init__(self, folder: Path, monkeypatch):
        self.records = _records()
        self.module = importlib.import_module("lib.settings_layers")
        self.managed, self.config, self.root = folder / "sample-managed", folder / "sample-config", folder / "sample-project"
        self.proc, self.start = folder / "sample-proc", folder / "sample-start"
        monkeypatch.setattr(self.module, "_MANAGED", self.managed)
        monkeypatch.setattr(self.records, "_PROC", str(self.proc))
        monkeypatch.setattr(sys, "platform", "linux")
        monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(self.config))
        for variable in ("CLAUDE_CODE_SIMPLE", "CLAUDE_CODE_SAFE_MODE", "CLAUDE_CODE_RESTRICTED"):
            monkeypatch.delenv(variable, raising=False)
        self.entry = self.proc / str(_PID)
        for made in (self.managed / "managed-settings.d", self.config, self.root / ".claude", self.entry, self.start):
            made.mkdir(parents=True)
        (self.entry / "cwd").symlink_to(self.start)
        self.started_with()
        # Each settings file with the layer it is told as, in the order they are told.
        self.files = [
            ("managed", self.managed / "managed-settings.json"),
            ("managed", self.managed / "managed-settings.d" / "sample.json"),
            ("managed", self.config / "remote-settings.json"),
            ("user", self.config / "settings.json"),
            ("project", self.root / ".claude" / "settings.json"),
            ("local", self.root / ".claude" / "settings.local.json"),
        ]

    def started_with(self, *words: str) -> None:
        """The command line of the session's process, with `words` after its program."""
        (self.entry / "cmdline").write_bytes(b"".join(os.fsencode(word) + b"\0" for word in ("claude", *words)))

    def asked(self, *words: str) -> tuple[list[dict], list[str]]:
        """What the module finds in a session started with `words`, and what it could not read."""
        if words:
            self.started_with(*words)
        with summary_records.within(20):
            return self.module.silencers(self.root, self.records.Process(_PID, 1, "claude", 7001))


@pytest.fixture
def layers(tmp_path, monkeypatch) -> _Layers:
    return _Layers(tmp_path, monkeypatch)


def _found(layer: str, path: Path | None, held: dict = _BOTH) -> list[dict]:
    """What a file of `layer` that holds the settings `held` is found with."""
    return [{"setting": setting, "layer": layer, "path": None if path is None else str(path)} for setting in held]


def _options(*names: str) -> list[dict]:
    return [{"option": name, "seen": [name]} for name in names]


# ---------------------------------------------------------------------------
# The files
# ---------------------------------------------------------------------------


def _holds(content: bytes):
    return lambda path: path.write_bytes(content)


def _closed(path: Path) -> None:
    path.write_text(json.dumps(_BOTH), encoding="utf-8")
    path.chmod(0)


_CLOSED = "closed-to-reads"
# What stands at a settings file's place, and why it does not read.
_STATES = {
    "a-pipe": (os.mkfifo, "it is no regular file"),
    "a-folder": (Path.mkdir, "it is no regular file"),
    "a-device": (lambda path: path.symlink_to("/dev/zero"), "it is no regular file"),
    "a-link-to-nothing": (lambda path: path.symlink_to(path.with_name("sample-nothing")), "it is a link that leads nowhere"),
    "a-link-to-itself": (lambda path: path.symlink_to(path), "it cannot be read (OSError)"),
    _CLOSED: (_closed, "it cannot be read (PermissionError)"),
    "no-utf-8": (_holds(b'{"disableAllHooks": true, "sample": "\xff"}'), "it is no UTF-8 text"),
    "no-json": (_holds(b'{"disableAllHooks": true'), "it holds no JSON UCG reads"),
    "empty": (_holds(b""), "it holds no JSON UCG reads"),
    "nested-too-deep": (_holds(b"[" * 200_000), "its JSON is nested too deep to read"),
    "a-number-too-long": (_holds(b'{"disableAllHooks": true, "sample": ' + b"9" * 5000 + b"}"), "it holds no JSON UCG reads"),
    "no-object": (_holds(b'["disableAllHooks"]'), "it holds no JSON object"),
}


@pytest.mark.parametrize("state", list(_STATES))
def test_a_layer_that_does_not_read(state, layers):
    if state == _CLOSED and os.geteuid() == 0:
        pytest.skip("the superuser reads a file whatever its mode is")
    put, why = _STATES[state]
    for _layer, path in layers.files:
        put(path)
    # One line for each file, and none of them a finding.
    assert layers.asked() == ([], [f"the {layer} settings were not read: {path}: {why}" for layer, path in layers.files])
    # The option's file is told among the options, and the ones that were read stand beside it.
    named = layers.start / "sample.json"
    put(named)
    line = f"this session's options were not read in full: the file its `--settings` names, {named}: {why}"
    found, unread = layers.asked("--settings", str(named), "--bare")
    assert (found, unread[len(layers.files) :]) == (_options("--bare"), [line])


def test_files_that_read_beside_one_that_does_not(layers):
    for number, (_layer, path) in enumerate(layers.files):
        path.write_text("{" if number == 2 else json.dumps(_BOTH), encoding="utf-8")
    found, unread = layers.asked()
    assert found == [finding for number, (layer, path) in enumerate(layers.files) if number != 2 for finding in _found(layer, path)]
    assert unread == [f"the managed settings were not read: {layers.files[2][1]}: it holds no JSON UCG reads"]


def test_nothing_is_there(layers):
    assert layers.asked() == ([], [])
    for folder in (layers.managed, layers.config, layers.root / ".claude"):
        shutil.rmtree(folder)
    assert layers.asked() == ([], [])


def _nested(levels: int) -> str:
    """A settings text that switches every hook off, nested `levels` deep, the object itself the first."""
    return '{"disableAllHooks": true, "sample": ' + "[" * (levels - 1) + "]" * (levels - 1) + "}"


@pytest.mark.parametrize("mebibytes", [8, 64])
def test_a_text_is_read_as_deep_on_every_stack(mebibytes, layers):
    layer, path = layers.files[-1]
    for text, read in ((_nested(500), True), (_nested(501), False), (_nested(100_000), False), ('{"sample": ' * 100_000, False)):
        path.write_text(text, encoding="utf-8")
        layers.started_with("--settings", text)
        process = layers.records.Process(_PID, 1, "claude", 7001)
        found, unread = summary_records.on_a_stack_of(mebibytes, lambda: layers.module.silencers(layers.root, process))
        held, why = {"disableAllHooks": True}, "its JSON is nested too deep to read"
        assert found == ([*_found(layer, path, held), *_found("--settings text", None, held)] if read else []), len(text)
        assert unread == ([] if read else [f"the {layer} settings were not read: {path}: {why}", f"{_IN_FULL}{_NO_JSON.partition(':')[0]}: {why}"])


def test_a_file_that_starts_with_a_byte_order_mark(layers):
    named = layers.start / "sample.json"
    for _layer, path in [*layers.files, ("", named)]:
        path.write_bytes(b"\xef\xbb\xbf" + json.dumps(_BOTH).encode("utf-8"))
    found, unread = layers.asked("--settings", str(named))
    assert found == [finding for layer, path in [*layers.files, ("--settings file", named)] for finding in _found(layer, path)]
    assert unread == []


@pytest.mark.parametrize("state", ["a-pipe", "a-folder-closed-to-reads", "a-link-to-nothing", "no-drop-in-but-other-files"])
def test_the_folder_of_managed_drop_ins(state, layers):
    folder = layers.managed / "managed-settings.d"
    if state == "a-folder-closed-to-reads" and os.geteuid() == 0:
        pytest.skip("the superuser lists a folder whatever its mode is")
    if state == "no-drop-in-but-other-files":
        for name in (".hidden.json", "sample.json.bak", "sample.JSON", "sample"):
            (folder / name).write_text(json.dumps(_BOTH), encoding="utf-8")
        assert layers.asked() == ([], [])
        return
    if state == "a-folder-closed-to-reads":
        folder.chmod(0)
    else:
        folder.rmdir()
        os.mkfifo(folder) if state == "a-pipe" else folder.symlink_to(folder.with_name("sample-nothing"))
    why = {"a-pipe": "it cannot be read (NotADirectoryError)", "a-link-to-nothing": "it is a link that leads nowhere"}
    try:
        said = layers.asked()
    finally:
        if state == "a-folder-closed-to-reads":
            folder.chmod(0o700)
    assert said == ([], [f"the managed settings were not read: {folder}: {why.get(state, 'it cannot be read (PermissionError)')}"])


def test_no_home_folder(layers, monkeypatch):
    """Claude Code's folder is the one the pin library finds, whatever this module makes of it."""
    local = layers.files[-1][1]
    local.write_text(json.dumps(_BOTH), encoding="utf-8")
    for _layer, path in layers.files[2:4]:
        path.write_text(json.dumps(_BOTH), encoding="utf-8")
    monkeypatch.setattr(layers.module.pin_common, "personal_skills_folder", lambda: None)
    line = "the user settings, and the managed ones a server gives, were not read: no home folder can be told, so neither can Claude Code's own"
    assert layers.asked() == (_found("local", local), [line])
    assert layers.module.session_mods(["sample-session"]) == ([], ["no home folder can be told, so neither can the folder the session's mods lie in"])


# ---------------------------------------------------------------------------
# The words of a command line
# ---------------------------------------------------------------------------

_TEXT = json.dumps(_BOTH)
_IN_FULL = "this session's options were not read in full: "
_NO_JSON = "the JSON text its `--settings` gives: it holds no JSON UCG reads"
_IN_TEXT = _found("--settings text", None)
# Each command line after the program: what it is found with, and what is said not to read.
_COMMAND_LINES = {
    "no-option": (("-p", "sample words"), [], []),
    "a-text": (("--settings", _TEXT), _IN_TEXT, []),
    "a-text-after-an-equals-sign": ((f"--settings={_TEXT}",), _IN_TEXT, []),
    "a-text-after-white-space": (("--settings", f" \t\r\n {_TEXT} "), _IN_TEXT, []),
    "a-text-that-holds-one-of-the-two": (("--settings", '{"allowManagedHooksOnly": true}'), _found("--settings text", None, {"allowManagedHooksOnly": True}), []),
    "a-text-that-holds-neither": (("--settings", '{"model": "sample"}'), [], []),
    "a-setting-below-another-key": (("--settings", '{"sample": {"disableAllHooks": true}}'), [], []),
    "the-same-text-twice": (("--settings", _TEXT, f"--settings={_TEXT}"), _IN_TEXT, []),
    "a-text-cut-short": (("--settings", _TEXT[:-1]), [], [f"{_IN_FULL}{_NO_JSON}"]),
    "a-text-with-more-after-it": (("--settings", f"{_TEXT} sample"), [], [f"{_IN_FULL}{_NO_JSON}"]),
    "a-text-nested-too-deep": (("--settings", '{"sample": ' * 100_000), [], [f"{_IN_FULL}{_NO_JSON.partition(':')[0]}: its JSON is nested too deep to read"]),
    "a-text-cut-short-beside-a-sound-one": (("--settings", _TEXT[:-1], "--settings", _TEXT), _IN_TEXT, [f"{_IN_FULL}{_NO_JSON}"]),
    "two-texts-cut-short-in-one-line": (("--settings", "{", "--settings", '{"'), [], [f"{_IN_FULL}{_NO_JSON}"]),
    "a-text-cut-short-and-no-value": (
        ("--settings", "{", "--settings"),
        [],
        [f"{_IN_FULL}{_NO_JSON}; its `--settings` names no file and gives no JSON text"],
    ),
    "an-empty-value": (("--settings=",), [], [f"{_IN_FULL}its `--settings` names no file and gives no JSON text"]),
    "an-option-as-a-value": (("--settings", "--setting-sources", "user"), [], [f"{_IN_FULL}the file its `--settings` names, {{start}}/--setting-sources: it is absent"]),
    "a-text-as-the-value-of-the-sources": (("--setting-sources", _TEXT), _options("--setting-sources"), []),
    "a-list-after-an-equals-sign": (("--setting-sources=user, local",), [], []),
    "a-word-that-only-starts-with-an-option": (("--settings-sample", _TEXT, "--setting-sources-sample=user"), [], []),
    "a-lone-double-dash-as-a-value": (("--setting-sources", "--", "--bare"), _options("--setting-sources", "--bare"), []),
    "nothing-after-a-lone-double-dash": (("--safe-mode", "--", "--bare", "--settings", _TEXT), _options("--safe-mode"), []),
}


@pytest.mark.parametrize("case", list(_COMMAND_LINES))
def test_the_words_of_a_command_line(case, layers):
    words, found, unread = _COMMAND_LINES[case]
    assert layers.asked(*words) == (found, [line.format(start=layers.start) if "{start}" in line else line for line in unread])


# A file name no path is shown for, each with a character that could be a part of a JSON text, that breaks the line or that
# no record can hold.
_NOT_SHOWN = {
    "an-opening-brace": "sample{.json",
    "a-closing-brace": "sample}.json",
    "a-quotation-mark": 'sample".json',
    "a-line-feed": "sample\n.json",
    "a-carriage-return": "sample\r.json",
    "a-line-separator": "sample\u2028.json",
    "no-utf-8": "sample\udcff.json",
}


@pytest.mark.parametrize("held", ["a-silencer", "no-json", "no-file"])
@pytest.mark.parametrize("case", list(_NOT_SHOWN))
def test_a_path_that_is_not_shown(case, held, layers):
    named = layers.start / _NOT_SHOWN[case]
    if held != "no-file":
        named.write_text(json.dumps(_BOTH) if held == "a-silencer" else "{", encoding="utf-8")
    why = {"no-json": "it holds no JSON UCG reads", "no-file": "it is absent"}.get(held)
    expected = (_found("--settings file", None), []) if why is None else ([], [f"{_IN_FULL}the file its `--settings` names, which is not shown: {why}"])
    assert layers.asked("--settings", str(named)) == expected
    # And so by a path from the folder the session started in.
    assert layers.asked(f"--settings={_NOT_SHOWN[case]}") == expected


def test_a_relative_path_whose_folder_cannot_be_told(layers):
    (layers.start / "sample.json").write_text(_TEXT, encoding="utf-8")
    assert layers.asked("--settings", "sample.json") == (_found("--settings file", layers.start / "sample.json"), [])
    (layers.entry / "cwd").unlink()
    line = f"{_IN_FULL}the file its `--settings` names, sample.json: the folder the session started in cannot be told"
    assert layers.asked("--settings", "sample.json") == ([], [line])
    # A whole path needs none.
    assert layers.asked("--settings", str(layers.start / "sample.json"))[1] == []


def _no_entry(layers: _Layers) -> None:
    shutil.rmtree(layers.entry)


# Each state of the command line, and why it was not read.
_NO_COMMAND_LINE = {
    "a-process-that-is-gone": (_no_entry, "the command line of its `claude` process cannot be read (FileNotFoundError)"),
    "a-command-line-that-is-empty": (lambda layers: (layers.entry / "cmdline").write_bytes(b""), "the command line of its `claude` process is empty"),
    "a-command-line-of-nothing-but-ends": (
        lambda layers: (layers.entry / "cmdline").write_bytes(b"\0" * 64),
        "the command line of its `claude` process is empty",
    ),
}


@pytest.mark.parametrize("case", [*_NO_COMMAND_LINE, "no-process"])
def test_a_command_line_that_does_not_read(case, layers, monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_SIMPLE", "1")
    layers.files[3][1].write_text(_TEXT, encoding="utf-8")
    layers.started_with("--safe-mode")
    if case == "no-process":
        why, found, unread = "no `claude` process runs above this call", *layers.module.silencers(layers.root, None)
    else:
        change, why = _NO_COMMAND_LINE[case]
        change(layers)
        found, unread = layers.asked()
    # The variables of this call and the files are read whatever that process shows.
    assert found == [*_found("user", layers.files[3][1]), {"option": "--bare", "seen": ["CLAUDE_CODE_SIMPLE"]}]
    assert unread == [f"this session's options were not read: {why}"]


# ---------------------------------------------------------------------------
# The words `ps` prints
# ---------------------------------------------------------------------------


@pytest.fixture
def by_ps(layers, tmp_path, monkeypatch):
    """A function that has a stand-in `ps` run the shell text it is given, and gives what the module then finds."""
    monkeypatch.setattr(sys, "platform", "darwin")
    stand_in = tmp_path / "sample-ps"

    def asked(script: str) -> tuple[list[dict], list[str]]:
        stand_in.write_text(f"#!/bin/sh\n{script}\n", encoding="utf-8")
        stand_in.chmod(0o755)
        monkeypatch.setattr(layers.records, "_PS", str(stand_in))
        return layers.asked()

    return asked


def _prints(line: str) -> str:
    """The shell text that prints `line`."""
    return f"cat <<'SAMPLE_END'\n{line}\nSAMPLE_END"


_SECRET = "sample-token-of-a-settings-text"
# Each line `ps` prints, what it is found with and what is said not to read.
_PS_LINES = {
    "the-options": ("claude --setting-sources user --bare -p sample words", _options("--setting-sources", "--bare"), []),
    "a-text-with-blanks": ('claude --settings {"sample": "a -- b --bare",  "disableAllHooks" : true} --safe-mode', [*_IN_TEXT[:1], *_options("--safe-mode")], []),
    "a-text-after-an-equals-sign": (f"claude --settings={_TEXT} --bare", [*_IN_TEXT, *_options("--bare")], []),
    "two-texts": (f'claude --settings {{"model": "sample"}} --settings   {_TEXT}', _IN_TEXT, []),
    "a-text-on-two-lines": ('claude --settings {\n"disableAllHooks": true} --bare', [*_IN_TEXT[:1], *_options("--bare")], []),
    "a-text-that-does-not-parse": (
        f'claude --bare --settings {{"env": {{"SAMPLE": {_SECRET}}} --settings {_SECRET} --safe-mode',
        _options("--bare"),
        [f"{_IN_FULL}{_NO_JSON}"],
    ),
    "a-prompt-that-holds-an-option": ("claude explain what --bare does", _options("--bare"), []),
    "a-prompt-that-holds-one-after-a-lone-double-dash": ("claude -- explain what --bare does", [], []),
    "a-word-that-ends-with-an-option": (f"claude x--settings {_TEXT}", [], []),
    "a-text-nested-too-deep": ("claude --bare --settings " + '{"sample": ' * 100_000 + " --safe-mode", _options("--bare"), [f"{_IN_FULL}{_NO_JSON}"]),
    "a-whole-text-as-deep-as-is-read": (f"claude --settings {_nested(500)} --safe-mode", [*_IN_TEXT[:1], *_options("--safe-mode")], []),
    "a-whole-text-one-level-deeper": (f"claude --bare --settings {_nested(501)} --safe-mode", _options("--bare"), [f"{_IN_FULL}{_NO_JSON}"]),
    "a-relative-path": ("claude --settings sample.json", [], [f"{_IN_FULL}the file its `--settings` names, sample.json: the folder the session started in cannot be told"]),
}


@pytest.mark.parametrize("case", list(_PS_LINES))
def test_the_words_ps_prints(case, by_ps):
    line, found, unread = _PS_LINES[case]
    given = by_ps(_prints(line))
    assert given == (found, unread) and _SECRET not in json.dumps(given)


# Each `ps` that gives no words, and why the options were not read.
_NO_WORDS = {
    "a-ps-that-fails": ("echo claude --bare; exit 1", "{ps} gave no command line (exit 1)"),
    "a-ps-that-prints-nothing": ("exit 0", "the command line of its `claude` process is empty"),
    "a-ps-that-prints-the-name-alone": ("echo '(claude)'", "the command line of its `claude` process cannot be read (ps gives its name alone)"),
    "a-ps-that-does-not-end": ("exec sleep 30", "{ps} gave no command line (TimeoutExpired)"),
}


@pytest.mark.parametrize("case", [*_NO_WORDS, "no-ps"])
def test_a_ps_that_gives_no_words(case, by_ps, layers, tmp_path, monkeypatch):
    monkeypatch.setattr(layers.records, "_PS_TIMEOUT", 0.5)
    ps = tmp_path / "sample-ps"
    if case == "no-ps":
        monkeypatch.setattr(layers.records, "_PS", str(ps))
        given, why = layers.asked(), "{ps} gave no command line (FileNotFoundError)"
    else:
        script, why = _NO_WORDS[case]
        given = by_ps(script)
    assert given == ([], [f"this session's options were not read: {why.format(ps=ps)}"])


def test_ps_is_asked_as_for_the_process_table(by_ps, tmp_path):
    """For the one process, its whole line, in an environment that holds two variables and no more."""
    seen = tmp_path / "sample-seen"
    by_ps(f'printf "%s\\n" "$@" > {seen}; /usr/bin/env >> {seen}; echo claude')
    words, given = seen.read_text(encoding="utf-8").splitlines(), []
    assert words[:6] == ["-ww", "-o", "args=", "-p", str(_PID), *words[5:6]]
    given = {line.partition("=")[0] for line in words[5:]}
    # What the shell that stands in for `ps` sets itself.
    assert {"LC_ALL", "TZ"} <= given and given <= {"LC_ALL", "TZ", "PWD", "OLDPWD", "SHLVL", "_"}


@pytest.mark.skipif(not os.access("/bin/ps", os.X_OK), reason="no ps on this machine")
def test_the_ps_of_this_machine(layers, tmp_path, monkeypatch):
    """The real `ps` on a real process, started as a session is, with options and a text that holds blanks."""
    monkeypatch.setattr(sys, "platform", "darwin")
    text = '{"sample": "two  words",   "disableAllHooks": true}'
    link = tmp_path / "claude"
    link.symlink_to("/bin/bash")
    given = [str(link), "--norc", "--noprofile", "-c", "read sample_line; exit 0", "claude", "--settings", text, "--setting-sources=user", "--bare"]
    with subprocess.Popen(given, stdin=subprocess.PIPE) as process:
        try:
            deadline = time.monotonic() + 20
            while True:
                found, unread = layers.module.silencers(layers.root, layers.records.Process(process.pid, 1, "claude", 7001))
                # Until the new process runs its own program, `ps` shows the one that starts it.
                if found or time.monotonic() > deadline:
                    break
                time.sleep(0.02)
        finally:
            with contextlib.suppress(BrokenPipeError):
                process.stdin.close()
    assert (found, unread) == ([*_IN_TEXT[:1], *_options("--setting-sources", "--bare")], [])


@pytest.mark.parametrize("by", ["proc", "ps"])
def test_no_other_word_is_told(by, layers, by_ps, monkeypatch):
    words = ["--append-system-prompt", _SECRET, "--setting-sources", f"user,{_SECRET}", "--settings", '{"env": {"SAMPLE": "' + _SECRET + '"}}']
    words += ["--settings", '{"env": "' + _SECRET, "-p", _SECRET]
    if by == "ps":
        given = by_ps(_prints(" ".join(["claude", *words])))
    else:
        monkeypatch.setattr(sys, "platform", "linux")
        given = layers.asked(*words)
    assert given == (_options("--setting-sources"), [f"{_IN_FULL}{_NO_JSON}"])


# ---------------------------------------------------------------------------
# The variables
# ---------------------------------------------------------------------------

# A value turns a mode on only where it is one of the four Claude Code takes for on, in any case; no other does.
_OFF = ["", "0", "false", "no", "off", "FALSE", "No", " Off ", "  ", "disabled", "2", "sample", "00", "none"]
_ON = ["1", "true", "yes", "on", "TRUE", "Yes", " On "]
_VARIABLES = [("--bare", "CLAUDE_CODE_SIMPLE"), ("--safe-mode", "CLAUDE_CODE_SAFE_MODE"), ("--restricted", "CLAUDE_CODE_RESTRICTED")]


@pytest.mark.parametrize(("option", "variable"), _VARIABLES)
def test_the_variables_of_the_modes(option, variable, layers, monkeypatch):
    for value in _OFF:
        monkeypatch.setenv(variable, value)
        assert layers.asked() == ([], []), value
    for value in _ON:
        monkeypatch.setenv(variable, value)
        assert layers.asked() == ([{"option": option, "seen": [variable]}], []), value
    assert layers.asked(option) == ([{"option": option, "seen": [option, variable]}], [])


# ---------------------------------------------------------------------------
# The other answers of the module
# ---------------------------------------------------------------------------

# What the local file and the project's hold, None for an absent file, and whether the checkout's hooks are off.
_CHECKOUTS = {
    "neither-file": (None, None, False),
    "off-in-the-local-file": ({"disableAllHooks": True}, None, True),
    "off-in-the-project-file": (None, {"disableAllHooks": True}, True),
    "off-in-the-project-file-beside-a-local-one-that-says-nothing": ({"model": "sample"}, {"disableAllHooks": True}, True),
    "on-in-the-local-file-over-the-project-one": ({"disableAllHooks": False}, {"disableAllHooks": True}, False),
    "no-value-in-the-local-file-over-the-project-one": ({"disableAllHooks": "true"}, {"disableAllHooks": True}, False),
    "a-text-in-the-project-file": (None, {"disableAllHooks": "true"}, False),
    "managed-hooks-alone": ({"allowManagedHooksOnly": True}, {"allowManagedHooksOnly": True}, False),
    "a-local-file-that-does-not-read": ("{", {"disableAllHooks": True}, True),
    "a-project-file-that-does-not-read": (None, "{", False),
}


@pytest.mark.parametrize("case", list(_CHECKOUTS))
def test_whether_the_hooks_of_a_checkout_are_off(case, layers):
    local, project, off = _CHECKOUTS[case]
    for (_layer, path), held in zip(reversed(layers.files), (local, project)):
        if held is not None:
            path.write_text(held if isinstance(held, str) else json.dumps(held), encoding="utf-8")
    assert layers.module.hooks_disabled(layers.root) is off
    # No other layer is asked: which checkout's guard can write is told by what the checkout holds.
    layers.files[3][1].write_text(json.dumps({"disableAllHooks": not off}), encoding="utf-8")
    assert layers.module.hooks_disabled(layers.root) is off


def test_the_copy_of_a_servers_settings(layers, monkeypatch):
    """By its place, and not by its name alone, which a drop-in can have too."""
    drop_in = layers.managed / "managed-settings.d" / "remote-settings.json"
    drop_in.write_text(json.dumps(_BOTH), encoding="utf-8")
    assert layers.asked() == (_found("managed", drop_in), [])
    assert layers.module.is_server_copy(str(layers.files[2][1])) is True
    assert layers.module.is_server_copy(str(drop_in)) is False
    monkeypatch.setattr(layers.module.pin_common, "personal_skills_folder", lambda: None)
    assert layers.module.is_server_copy(str(layers.files[2][1])) is False


_NO_NAMES = {
    "nothing": "",
    "a-dot": ".",
    "two-dots": "..",
    "a-path-below": "sample/other",
    "a-path-elsewhere": "../sample-config",
    "a-nul": "sample\0id",
    "a-lone-surrogate": "sample\ud800",
}


@pytest.mark.parametrize("case", list(_NO_NAMES))
def test_a_session_id_that_names_no_folder(case, layers):
    name = _NO_NAMES[case]
    (layers.config / "dev-mods" / "sample").mkdir(parents=True)
    line = f"the session id {json.dumps(name)} names no folder of its own"
    assert layers.module.session_mods([name]) == ([], [line])
    # The other ids are looked at all the same.
    assert layers.module.session_mods([name, "sample"]) == ([], [line])
    (layers.config / "dev-mods" / "sample" / "sample-mod").touch()
    assert layers.module.session_mods([name, "sample"]) == ([str(layers.config / "dev-mods" / "sample")], [line])


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
