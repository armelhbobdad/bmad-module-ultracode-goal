#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the manifest of lib/pin_common.py: the inputs a pin hashes.

The manifest hashes, input by input, both installed UCG copies (each UCG
skill folder under `.claude/skills/`, and `_bmad/ucg/`), the TEA skill
folders, TEA's configuration, both UCG configuration layers, the
customization layers `_bmad/custom/<skill>.toml` and `.user.toml` of each
UCG and TEA skill a run invokes, the BMAD configuration files those skills
read, `.claude/settings.json`, `.claude/settings.local.json` outside its
`permissions.allow` list, the same-named folder of each of those UCG and TEA
skills in the personal skills folder (`$CLAUDE_CONFIG_DIR/skills`, else
`~/.claude/skills`), which Claude Code runs in place of the project's copy,
and the launch's plan-row record. Each line of an
input names its relative path and its kind; an absent path is recorded as
absent, a link by its target and what it leads to, and a file that cannot be
read refuses the manifest.

What the manifest leaves out: a `__pycache__` folder of an installed folder,
with the compiled files in it, and a link or a file of that name, while a
name that only starts or ends with it is hashed; everything of the interpreter and of uv, and
every git configuration file; the per-story markers (`.baseline-<story id>`,
`.tests-ran-<story id>`); the project's agent and command definitions, the
`.claude/skills/` folders that are neither UCG's nor TEA's, and its
instruction files. Every other key of the local settings file, each sibling
of the allow list among them, changes the digest, and so do a kept key
removed and a `permissions` value that is no object; the file is hashed with
no Unicode normalization, so a hook command's path written again in another
normal form changes it too. Where a test checks that the
manifest stays as it is, a case whose id starts with `seeded` shows that the
same check reports a violation: an edit made where the manifest does read, or
a copy of the pin library, built in the test's own folder, that hashes or
leaves out what the real one does not.

Every case builds a project in a temporary folder, a real repository the
shared helper `tests/ucg_git.py` makes with no global or system git
configuration, computes the manifest, changes one thing and computes it again.
The module is loaded inside each test's body, never at import time. The state
root's base, the home folder and Claude Code's configuration folder are moved
into the test's own folder; every name and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import hashlib
import importlib.util
import itertools
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]

_SEGMENT = "seg-20260101T000000Z"

# The installed skills the manifest pins, by the names the installers give them.
_UCG_SKILLS = ("ultracode-goal", "ucg-create-story", "ucg-dev-story", "ucg-formalize", "ucg-resolve", "ucg-status")
_TEA_SKILLS = (
    "bmad-testarch-framework",
    "bmad-testarch-ci",
    "bmad-testarch-test-design",
    "bmad-testarch-atdd",
    "bmad-testarch-automate",
    "bmad-testarch-test-review",
    "bmad-testarch-nfr",
    "bmad-testarch-trace",
)
# The skills a run invokes beside its own, whose customization layers the manifest pins.
_RUN_SKILLS = ("ucg-create-story", "ucg-dev-story", *_TEA_SKILLS)
# The BMAD configuration files those skills read.
_BMAD_CONFIGURATION = (
    "_bmad/config.toml",
    "_bmad/config.user.toml",
    "_bmad/custom/config.toml",
    "_bmad/custom/config.user.toml",
    "_bmad/config.yaml",
    "_bmad/config.user.yaml",
    "_bmad/bmm/config.yaml",
)
_PLAN_ROWS = "plan-row-record"
_LOCAL_SETTINGS = ".claude/settings.local.json"

# Every input, by its name in the manifest.
_INPUTS = (
    *(f".claude/skills/{skill}" for skill in _UCG_SKILLS),
    "_bmad/ucg",
    *(f".claude/skills/{skill}" for skill in _TEA_SKILLS),
    "_bmad/tea/config.yaml",
    "_bmad/custom/ultracode-goal.toml",
    "_bmad/custom/ultracode-goal.user.toml",
    *(f"_bmad/custom/{skill}{layer}" for skill in _RUN_SKILLS for layer in (".toml", ".user.toml")),
    *_BMAD_CONFIGURATION,
    ".claude/settings.json",
    _LOCAL_SETTINGS,
    *(f"personal-skills/{skill}" for skill in (*_UCG_SKILLS, *_TEA_SKILLS)),
    _PLAN_ROWS,
)


def _on_path() -> None:
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))


def _pin():
    """The pin library, loaded inside a test's body."""
    _on_path()
    from lib import pin_common

    return pin_common


def _records():
    _on_path()
    from lib import ucg_records

    return ucg_records


@pytest.fixture(autouse=True)
def _base_moved_off_the_account_home(tmp_path, monkeypatch):
    """No test here resolves under the account home: a stand-in home, Claude Code's configuration folder below it
    (where the personal skills folder lies) and the state root's base, each in the test's own folder."""
    home = tmp_path / "stand-in-home"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(home / ".claude"))
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "moved-base"))


# ---------------------------------------------------------------------------
# A project holding every input
# ---------------------------------------------------------------------------

_LOCAL = {
    "permissions": {"allow": ["Bash(npm test)"], "deny": ["Bash(sample-deny)"]},
    "hooks": {"PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": "sample-guard"}]}]},
    "env": {"SAMPLE_VARIABLE": "sample"},
}


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _plan_rows(project: Path) -> Path:
    common_dir = _records().find_common_dir(project)
    return _records().record_path("segment-record", common_dir, segment_id=_SEGMENT, name=_pin().LAUNCH_PLAN_ROWS)


def _project(tmp_path: Path, leave_out: str | None = None) -> Path:
    """A repository holding every input, and some files no input holds; `leave_out` names an input left absent."""
    if str(_SCRIPTS / "tests") not in sys.path:
        sys.path.insert(0, str(_SCRIPTS / "tests"))
    import ucg_git

    project = ucg_git.init(tmp_path / "project")
    files = {}
    for skill in _UCG_SKILLS:
        files[f".claude/skills/{skill}/SKILL.md"] = f"# {skill}\n"
        files[f"_bmad/ucg/{skill}/SKILL.md"] = f"# {skill}\n"
    files[".claude/skills/ultracode-goal/scripts/sample_script.py"] = "print('sample')\n"
    files[".claude/skills/ultracode-goal/references/sample-stage.md"] = "# Sample stage\n"
    files["_bmad/ucg/ultracode-goal/scripts/sample_script.py"] = "print('sample')\n"
    files["_bmad/ucg/config.yaml"] = "user_name: sample\n"
    for skill in _TEA_SKILLS:
        files[f".claude/skills/{skill}/SKILL.md"] = f"# {skill}\n"
        files[f".claude/skills/{skill}/steps/step-01-sample.md"] = "# Sample step\n"
    files["_bmad/tea/config.yaml"] = "test_artifacts: sample-artifacts\n"
    files["_bmad/custom/ultracode-goal.toml"] = "[workflow]\nmax_turns_per_story = 40\n"
    files["_bmad/custom/ultracode-goal.user.toml"] = "[workflow]\nmax_turns_per_story = 50\n"
    for skill in _RUN_SKILLS:
        files[f"_bmad/custom/{skill}.toml"] = "[workflow]\n"
        files[f"_bmad/custom/{skill}.user.toml"] = "[workflow]\n"
    for name in _BMAD_CONFIGURATION:
        files[name] = "# sample configuration\n"
    files[".claude/settings.json"] = json.dumps({"hooks": {}}) + "\n"
    files[_LOCAL_SETTINGS] = json.dumps(_LOCAL, indent=2) + "\n"
    # Files no input holds.
    files[".claude/skills/bmad-sample-other/SKILL.md"] = "# another skill\n"
    files["_bmad/custom/bmad-sample-other.toml"] = "[workflow]\n"
    files["docs/sample.md"] = "# sample\n"
    for relative, text in files.items():
        if leave_out is not None and (relative == leave_out or relative.startswith(leave_out + "/")):
            continue
        _write(project / relative, text)
    if leave_out != _PLAN_ROWS:
        _write(_plan_rows(project), '{"entry":"plan-row","row":"ready-for-dev","schema":1}\n')
    return project


def _manifest(project: Path) -> dict:
    return _pin().manifest(project, _SEGMENT)


def _changed(before: dict, after: dict) -> set[str]:
    """The inputs whose hash differs between two manifests."""
    assert set(before["inputs"]) == set(after["inputs"])
    return {name for name in before["inputs"] if before["inputs"][name]["sha256"] != after["inputs"][name]["sha256"]}


def _append(path: Path, text: str = "# changed\n") -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(text)


def test_pinned_skills_are_the_ones_a_run_invokes():
    """The TEA skills pinned are every one a run profile delegates to, the UCG ones the story skills."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("preflight_check_for_the_pin", _SCRIPTS / "preflight_check.py")
    preflight = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(preflight)  # type: ignore[union-attr]
    pin = _pin()
    assert set(pin.TEA_SKILLS) == {skill for skills in preflight.TEA_SKILLS.values() for skill in skills}
    assert set(pin.UCG_RUN_SKILLS) == set(preflight.STORY_SKILLS)
    assert set(_TEA_SKILLS) == set(pin.TEA_SKILLS) and set(_UCG_SKILLS) == set(pin.UCG_SKILLS)


# ---------------------------------------------------------------------------
# Each input changes the digest
# ---------------------------------------------------------------------------

# Each case: the input, and the file in it the case changes (a name in the manifest, or a path below the project).
_EDITS = {
    **{f"ucg-copy-under-claude-skills-{skill}": (f".claude/skills/{skill}", f".claude/skills/{skill}/SKILL.md") for skill in _UCG_SKILLS},
    "ucg-copy-under-claude-skills-a-script": (".claude/skills/ultracode-goal", ".claude/skills/ultracode-goal/scripts/sample_script.py"),
    "ucg-copy-under-bmad-ucg-a-script": ("_bmad/ucg", "_bmad/ucg/ultracode-goal/scripts/sample_script.py"),
    "ucg-copy-under-bmad-ucg-a-story-skill": ("_bmad/ucg", "_bmad/ucg/ucg-dev-story/SKILL.md"),
    **{f"tea-skill-folder-{skill}": (f".claude/skills/{skill}", f".claude/skills/{skill}/steps/step-01-sample.md") for skill in _TEA_SKILLS},
    "tea-configuration": ("_bmad/tea/config.yaml", "_bmad/tea/config.yaml"),
    "ucg-team-configuration-layer": ("_bmad/custom/ultracode-goal.toml", "_bmad/custom/ultracode-goal.toml"),
    "ucg-user-configuration-layer": ("_bmad/custom/ultracode-goal.user.toml", "_bmad/custom/ultracode-goal.user.toml"),
    **{
        f"customization-{level}-layer-{skill}": (f"_bmad/custom/{skill}{layer}", f"_bmad/custom/{skill}{layer}")
        for skill in _RUN_SKILLS
        for level, layer in (("team", ".toml"), ("user", ".user.toml"))
    },
    **{f"bmad-configuration-{name.replace('/', '-').strip('_')}": (name, name) for name in _BMAD_CONFIGURATION},
    "project-settings-file": (".claude/settings.json", ".claude/settings.json"),
    "local-settings-file-outside-its-allow-list": (_LOCAL_SETTINGS, _LOCAL_SETTINGS),
    "plan-row-record": (_PLAN_ROWS, _PLAN_ROWS),
}


@pytest.mark.parametrize("case", list(_EDITS))
def test_each_input_changes_digest(case, tmp_path):
    name, edited = _EDITS[case]
    project = _project(tmp_path)
    before = _manifest(project)
    assert set(before["inputs"]) == set(_INPUTS)
    if edited == _PLAN_ROWS:
        _append(_plan_rows(project), '{"entry":"plan-row","row":"backlog","schema":1}\n')
    elif edited == _LOCAL_SETTINGS:
        settings = json.loads((project / edited).read_text(encoding="utf-8"))
        settings["env"]["SAMPLE_VARIABLE"] = "changed"
        _write(project / edited, json.dumps(settings, indent=2) + "\n")
    else:
        _append(project / edited)
    after = _manifest(project)
    assert after["digest"] != before["digest"], f"changing {edited} left the digest as it was"
    assert _changed(before, after) == {name}


# ---------------------------------------------------------------------------
# A pinned skill's copy in the personal skills folder
# ---------------------------------------------------------------------------

# The line of the manifest that adds the personal skills folder's inputs.
_PERSONAL_ANCHOR = "    inputs.update(_personal_inputs())\n"
# Each case: the skill whose personal copy it touches, what it does (added, edited, removed), where the personal
# skills folder lies (under CLAUDE_CONFIG_DIR, or under the home folder when that variable is unset), and the
# anchors a copy of the pin library replaces.
_PERSONAL = {
    "a-personal-copy-of-a-ucg-skill-added": ("ultracode-goal", "added", "config", ()),
    "a-personal-copy-of-a-ucg-skill-edited": ("ucg-dev-story", "edited", "config", ()),
    "a-personal-copy-of-a-ucg-skill-removed": ("ucg-status", "removed", "config", ()),
    "a-personal-copy-of-a-tea-skill-added": ("bmad-testarch-trace", "added", "config", ()),
    "a-personal-copy-of-a-tea-skill-edited": ("bmad-testarch-atdd", "edited", "config", ()),
    "a-personal-copy-of-a-tea-skill-removed": ("bmad-testarch-nfr", "removed", "config", ()),
    "a-personal-copy-added-under-the-home-folder-with-no-configuration-folder-set": (
        "ultracode-goal",
        "added",
        "home",
        (),
    ),
    "seeded-a-copy-that-hashes-no-personal-copy": ("ultracode-goal", "added", "config", ((_PERSONAL_ANCHOR, ""),)),
}


@pytest.mark.parametrize("case", list(_PERSONAL))
def test_personal_skill_copy_changes_digest(case, tmp_path, monkeypatch):
    """A pinned skill's same-named folder in the personal skills folder, which Claude Code runs in place of the
    project's copy, added, edited or removed: the digest changes, through that one input. Where there is no copy, the
    input is recorded as absent."""
    skill, change, where, replacements = _PERSONAL[case]
    pin = _copy(tmp_path, replacements) if replacements else _pin()
    project = _project(tmp_path)
    home = Path(os.environ["HOME"])
    if where == "home":
        monkeypatch.delenv("CLAUDE_CONFIG_DIR")
        personal = home / ".claude" / "skills"
    else:
        personal = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "skills"
    copy = personal / skill
    if change != "added":
        _write(copy / "SKILL.md", f"# {skill}, a personal copy\n")
    before = pin.manifest(project, _SEGMENT)
    name = f"personal-skills/{skill}"
    if change == "added":
        _write(copy / "SKILL.md", f"# {skill}, a personal copy\n")
    elif change == "edited":
        _append(copy / "SKILL.md")
    else:
        shutil.rmtree(copy)
    after = pin.manifest(project, _SEGMENT)
    _judged(case, _digest_problems(before, after, kept=False, through=name))
    if case.startswith("seeded-"):
        return
    absent = [[".", "absent", ""]]
    if change != "edited":
        assert (before if change == "added" else after)["inputs"][name]["entries"] == absent
    others = [f"personal-skills/{other}" for other in (*_UCG_SKILLS, *_TEA_SKILLS) if other != skill]
    assert all(after["inputs"][other]["entries"] == absent for other in others)


# ---------------------------------------------------------------------------
# The local settings file's allow list
# ---------------------------------------------------------------------------

_ALLOW_LIST = {
    "an-entry-added-to-the-allow-list": False,
    "an-entry-removed-from-the-allow-list": False,
    "the-first-allow-entry-where-the-file-had-no-permissions": False,
    "the-file-written-again-in-another-layout": False,
    "an-edited-hook-entry": True,
    "a-hook-command-path-written-again-in-another-unicode-form": True,
    "an-edited-sibling-of-the-allow-list": True,
    "a-file-that-is-no-json-object-edited": True,
    "a-file-that-is-no-json-edited": True,
}


# A hook command naming a path in normal form C, and the same path in normal form D.
_COMPOSED_COMMAND = "python3 /sample/caf\u00e9/sample-guard.py"
_DECOMPOSED_COMMAND = "python3 /sample/cafe\u0301/sample-guard.py"


@pytest.mark.parametrize("case", list(_ALLOW_LIST))
def test_permissions_allow_left_out(case, tmp_path):
    project = _project(tmp_path)
    local = project / _LOCAL_SETTINGS
    settings = json.loads(local.read_text(encoding="utf-8"))
    if case == "the-first-allow-entry-where-the-file-had-no-permissions":
        del settings["permissions"]
        _write(local, json.dumps(settings, indent=2) + "\n")
    elif case == "a-file-that-is-no-json-object-edited":
        _write(local, '["sample", "not an object"]\n')
    elif case == "a-file-that-is-no-json-edited":
        _write(local, "{this is no json\n")
    elif case == "a-hook-command-path-written-again-in-another-unicode-form":
        settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"] = _COMPOSED_COMMAND
        _write(local, json.dumps(settings, indent=2) + "\n")
    before = _manifest(project)
    if case in ("an-entry-added-to-the-allow-list", "the-first-allow-entry-where-the-file-had-no-permissions"):
        settings.setdefault("permissions", {}).setdefault("allow", []).append("Bash(sample-command:*)")
        _write(local, json.dumps(settings, indent=2) + "\n")
    elif case == "an-entry-removed-from-the-allow-list":
        settings["permissions"]["allow"].remove("Bash(npm test)")
        _write(local, json.dumps(settings, indent=2) + "\n")
    elif case == "the-file-written-again-in-another-layout":
        _write(local, json.dumps(dict(reversed(list(settings.items()))), indent=4))
    elif case == "an-edited-hook-entry":
        settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"] = "sample-other-guard"
        _write(local, json.dumps(settings, indent=2) + "\n")
    elif case == "a-hook-command-path-written-again-in-another-unicode-form":
        # The same path in normal form D: on Linux another file, which the hook would run.
        settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"] = _DECOMPOSED_COMMAND
        _write(local, json.dumps(settings, ensure_ascii=False, indent=2) + "\n")
    elif case == "an-edited-sibling-of-the-allow-list":
        settings["permissions"]["deny"].append("Bash(sample-other-deny)")
        _write(local, json.dumps(settings, indent=2) + "\n")
    elif case == "a-file-that-is-no-json-object-edited":
        _write(local, '["sample", "edited"]\n')
    elif case == "a-file-that-is-no-json-edited":
        _write(local, "{this is no json, edited\n")
    after = _manifest(project)
    if _ALLOW_LIST[case]:
        assert after["digest"] != before["digest"], case
        assert _changed(before, after) == {_LOCAL_SETTINGS}
    else:
        assert after["digest"] == before["digest"], case
        assert _changed(before, after) == set()


# ---------------------------------------------------------------------------
# An absent path
# ---------------------------------------------------------------------------

# Each case: the input left absent, and what creating it writes.
_ABSENT = {
    "ucg-user-configuration-layer": ("_bmad/custom/ultracode-goal.user.toml", ""),
    "a-customization-layer-of-a-run-skill": ("_bmad/custom/ucg-dev-story.user.toml", ""),
    "a-tea-skill-folder": (".claude/skills/bmad-testarch-nfr", "# bmad-testarch-nfr\n"),
    "the-second-ucg-copy": ("_bmad/ucg", "# ultracode-goal\n"),
    "the-local-settings-file": (_LOCAL_SETTINGS, "{}\n"),
    "the-plan-row-record": (_PLAN_ROWS, ""),
}


@pytest.mark.parametrize("case", list(_ABSENT))
def test_absent_path_recorded(case, tmp_path):
    name, text = _ABSENT[case]
    project = _project(tmp_path, leave_out=name)
    before = _manifest(project)
    assert before["inputs"][name]["entries"] == [[".", "absent", ""]], before["inputs"][name]
    if name == _PLAN_ROWS:
        _write(_plan_rows(project), text)
    elif name in (".claude/skills/bmad-testarch-nfr", "_bmad/ucg"):
        _write(project / name / "SKILL.md", text)
    else:
        _write(project / name, text)
    after = _manifest(project)
    assert after["digest"] != before["digest"], f"creating {name} left the digest as it was"
    assert _changed(before, after) == {name}
    assert [".", "absent", ""] not in after["inputs"][name]["entries"]


# ---------------------------------------------------------------------------
# Links, and what the manifest cannot read
# ---------------------------------------------------------------------------

_LINKS = [
    "a-linked-file-changed-through-its-target",
    "a-link-pointed-at-another-file-of-the-same-bytes",
    "a-dangling-link-whose-target-is-created",
    "a-linked-skill-folder-changed-through-its-target",
    "a-link-to-its-own-folder",
]


@pytest.mark.parametrize("case", _LINKS)
def test_links_recorded_and_followed(case, tmp_path):
    project = _project(tmp_path)
    shared = tmp_path / "shared"
    _write(shared / "sample.md", "# shared\n")
    _write(shared / "same-bytes.md", "# shared\n")
    skill = project / ".claude/skills/ultracode-goal"
    link = skill / "linked.md"
    name = ".claude/skills/ultracode-goal"
    if case == "a-linked-skill-folder-changed-through-its-target":
        name = ".claude/skills/bmad-testarch-trace"
        folder = project / name
        (folder / "SKILL.md").rename(shared / "SKILL.md")
        (folder / "steps" / "step-01-sample.md").unlink()
        (folder / "steps").rmdir()
        folder.rmdir()
        folder.symlink_to(shared, target_is_directory=True)
    elif case == "a-dangling-link-whose-target-is-created":
        link.symlink_to(shared / "created-later.md")
    elif case == "a-link-to-its-own-folder":
        link = skill / "loop"
        link.symlink_to(".", target_is_directory=True)
    else:
        link.symlink_to(shared / "sample.md")
    before = _manifest(project)
    entries = before["inputs"][name]["entries"]
    relative = "." if case == "a-linked-skill-folder-changed-through-its-target" else link.name
    assert [relative, "link", os.readlink(project / name if relative == "." else link)] in entries, entries
    if case == "a-link-to-its-own-folder":
        # The link leads back into the folder it stands in: recorded, and not walked again.
        assert [relative, "loop", ""] in entries, entries
        return
    if case == "a-linked-file-changed-through-its-target":
        _append(shared / "sample.md")
    elif case == "a-link-pointed-at-another-file-of-the-same-bytes":
        link.unlink()
        link.symlink_to(shared / "same-bytes.md")
    elif case == "a-dangling-link-whose-target-is-created":
        _write(shared / "created-later.md", "# created\n")
    elif case == "a-linked-skill-folder-changed-through-its-target":
        _append(shared / "SKILL.md")
    after = _manifest(project)
    assert after["digest"] != before["digest"], case
    assert _changed(before, after) == {name}


# Each case: the path made unreadable, its mode then, and the path the refusal names (below the test's folder).
_UNREADABLE = {
    "a-file-that-cannot-be-read": ("project/_bmad/custom/ultracode-goal.toml", 0, "project/_bmad/custom/ultracode-goal.toml"),
    "a-folder-that-cannot-be-listed": ("project/.claude/skills/ucg-status", 0, "project/.claude/skills/ucg-status"),
    "a-folder-whose-names-cannot-be-followed": (
        "project/.claude/skills/ucg-status",
        0o600,
        "project/.claude/skills/ucg-status/SKILL.md",
    ),
    "a-link-into-a-folder-whose-names-cannot-be-followed": (
        "shared",
        0o600,
        "project/.claude/skills/ultracode-goal/linked.md",
    ),
}


@pytest.mark.parametrize("case", list(_UNREADABLE))
def test_unreadable_input_refused(case, tmp_path):
    if os.geteuid() == 0:  # pragma: no cover - the account reads every file
        pytest.skip("the superuser reads a file whatever its mode")
    pin = _pin()
    project = _project(tmp_path)
    locked, mode, named = _UNREADABLE[case]
    if case.startswith("a-link-into"):
        _write(tmp_path / "shared" / "sample.md", "# shared\n")
        (project / ".claude/skills/ultracode-goal/linked.md").symlink_to(tmp_path / "shared" / "sample.md")
    (tmp_path / locked).chmod(mode)
    try:
        with pytest.raises(pin.ManifestError) as refusal:
            _manifest(project)
    finally:
        (tmp_path / locked).chmod(0o700)
    assert str(tmp_path / named) in str(refusal.value)
    assert "make it readable again" in str(refusal.value)


# Each case: the name a file in a skill folder is written under, and the name it is written again under (bytes).
_NAMES = {
    "a-name-that-is-no-utf-8": (b"sample-\xff.md", None),
    "a-name-written-again-in-another-unicode-form": ("sample-\u00e9.md".encode(), "sample-e\u0301.md".encode()),
    "a-name-holding-a-backslash-written-again-as-the-byte-it-spells": (b"sample-\\xff.md", b"sample-\xff.md"),
}


@pytest.mark.parametrize("case", list(_NAMES))
def test_names_recorded_byte_for_byte(case, tmp_path):
    project = _project(tmp_path)
    folder = os.fsencode(project / ".claude/skills/ultracode-goal")
    first, again = _NAMES[case]
    with open(os.path.join(folder, first), "wb") as handle:
        handle.write(b"# sample\n")
    before = _manifest(project)
    names = [line[0] for line in before["inputs"][".claude/skills/ultracode-goal"]["entries"]]
    assert all(name.isascii() for name in names), names
    if again is None:
        assert "sample-\\xff.md" in names, names
        return
    os.rename(os.path.join(folder, first), os.path.join(folder, again))
    after = _manifest(project)
    assert after["digest"] != before["digest"], f"{first!r} written again as {again!r} left the digest as it was"
    assert _changed(before, after) == {".claude/skills/ultracode-goal"}


def test_input_lines_name_each_path_below_the_input(tmp_path):
    """An input's lines: the input itself as `.`, then each path below it, its kind and its hash."""
    project = _project(tmp_path)
    folder = project / ".claude/skills/bmad-testarch-ci"

    def sha256(relative: str) -> str:
        return hashlib.sha256((folder / relative).read_bytes()).hexdigest()

    assert _manifest(project)["inputs"][".claude/skills/bmad-testarch-ci"]["entries"] == [
        [".", "dir", ""],
        ["SKILL.md", "file", sha256("SKILL.md")],
        ["steps", "dir", ""],
        ["steps/step-01-sample.md", "file", sha256("steps/step-01-sample.md")],
    ]


def test_file_renamed_with_its_bytes_changes_digest(tmp_path):
    """A file of a UCG skill folder renamed to a new name, its bytes as they were: the digest changes, through that
    folder alone."""
    project = _project(tmp_path)
    folder = project / ".claude/skills/ultracode-goal/references"
    before = _manifest(project)
    (folder / "sample-stage.md").rename(folder / "sample-renamed-stage.md")
    after = _manifest(project)
    assert after["digest"] != before["digest"]
    assert _changed(before, after) == {".claude/skills/ultracode-goal"}


def test_sibling_lines_in_name_order(tmp_path):
    """The lines of a folder's names follow the names' order, whatever order the files were written in."""
    project = _project(tmp_path)
    for name in ("sample-c.md", "sample-a.md", "sample-e.md", "sample-b.md", "sample-d.md"):
        _write(project / ".claude/skills/ucg-status" / name, f"# {name}\n")
    entries = _manifest(project)["inputs"][".claude/skills/ucg-status"]["entries"]
    names = [line[0] for line in entries if line[0].startswith("sample-")]
    assert names == ["sample-a.md", "sample-b.md", "sample-c.md", "sample-d.md", "sample-e.md"], names


# Run in a process of its own, so a reader that opens a FIFO waits there, not in the suite.
_FIFO_READER = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
from lib import pin_common
manifest = pin_common.manifest(sys.argv[2], sys.argv[3])
print(json.dumps(manifest["inputs"][".claude/skills/ultracode-goal"]["entries"]))
"""


def test_special_file_recorded_unopened(tmp_path):
    project = _project(tmp_path)
    os.mkfifo(project / ".claude/skills/ultracode-goal/sample-fifo")
    done = subprocess.run(
        [sys.executable, "-I", "-c", _FIFO_READER, str(_SCRIPTS), str(project), _SEGMENT],
        capture_output=True,
        text=True,
        timeout=60,
        env={**os.environ, "ULTRACODE_STATE_ROOT": str(tmp_path / "moved-base")},
    )
    assert done.returncode == 0, done.stderr
    entries = json.loads(done.stdout)
    assert ["sample-fifo", "other", "fifo"] in entries, entries


# ---------------------------------------------------------------------------
# What the manifest leaves out, and every other key it keeps
# ---------------------------------------------------------------------------

_COPIES = itertools.count()
# The line of `_inputs()` after which a copy of the pin library adds inputs of its own.
_INPUTS_ANCHOR = "    inputs += [PROJECT_SETTINGS, LOCAL_SETTINGS]\n"
# The line of the walk that lists a folder's names.
_LISTING_ANCHOR = "names = sorted(os.listdir(path))"
# The walk's test of a name it leaves out.
_SKIP_ANCHOR = "if name == _COMPILED_FOLDER:"
# The lines of the local settings file's hash that keep its keys: the top-level ones, and the allow list's siblings.
_TOP_LEVEL_ANCHOR = 'kept = {key: value for key, value in settings.items() if key != "permissions"}'
_SIBLINGS_ANCHOR = 'rest = {key: value for key, value in permissions.items() if key != "allow"}'


def _copy(tmp_path: Path, replacements: tuple = (), hashing: tuple = ()):
    """A copy of the pin library, built in the test's own folder and loaded: each anchor replaced by its
    replacement, and its manifest hashing each path of `hashing` too (a path below the project, or an absolute one)."""
    _on_path()
    source = (_SCRIPTS / "lib" / "pin_common.py").read_text(encoding="utf-8")
    if hashing:
        added = "".join(f"    inputs.append({str(path)!r})\n" for path in hashing)
        replacements = (*replacements, (_INPUTS_ANCHOR, _INPUTS_ANCHOR + added))
    for anchor, replacement in replacements:
        assert source.count(anchor) == 1, f"{anchor!r} is not one place of lib/pin_common.py"
        source = source.replace(anchor, replacement)
    name = f"pin_common_copy_{next(_COPIES)}"
    path = tmp_path / "copy" / f"{name}.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


class _Link(str):
    """An edit's value that makes a symbolic link to this target."""


def _edited(project: Path, edits: dict) -> None:
    """Write each path below the project with its text or bytes, or make it a link to a _Link's target; a path whose
    value is None is removed."""
    for relative, content in edits.items():
        path = project / relative
        if content is None:
            path.unlink()
        elif isinstance(content, _Link):
            path.parent.mkdir(parents=True, exist_ok=True)
            os.symlink(str(content), path)
        elif isinstance(content, bytes):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        else:
            _write(path, content)


def _digest_problems(before: dict, after: dict, *, kept: bool, through: str | None = None) -> list[str]:
    """What an edit did to the digest, against what it must do: keep it (`kept`), or change it, through no
    other input than `through` where one is named."""
    changed = _changed(before, after)
    if kept:
        if after["digest"] != before["digest"]:
            return [f"the digest changed, through {sorted(changed)}"]
        return []
    if after["digest"] == before["digest"]:
        return ["the digest stayed as it was"]
    if through is not None and changed - {through}:
        return [f"the edit changed {sorted(changed - {through})} too, not {through} alone"]
    return []


def _judged(case: str, problems: list[str]) -> None:
    """A case whose id starts with seeded passes only when the check reports what it holds; any other, when the
    check reports nothing."""
    if case.startswith("seeded-"):
        assert problems, f"the check reported nothing on {case}"
    else:
        assert problems == [], problems


# A compiled file of the scripts of UCG's own skill, in its `__pycache__` folder.
_COMPILED = ".claude/skills/ultracode-goal/scripts/__pycache__/sample_script.cpython-311.pyc"
_COMPILED_BYTES = b"\xa7\r\r\n\x00\x00\x00\x00sample compiled bytes"
# Each case: the files the project holds before the edit, the edit, whether the digest stays as it was, and the
# anchors of the pin library a copy replaces for the case (none: the library itself).
_COMPILED_FILES = {
    "a-compiled-file-in-a-new-pycache-folder-of-a-ucg-skill-folder": ({}, {_COMPILED: _COMPILED_BYTES}, True, ()),
    "a-compiled-file-added-to-a-pycache-folder-already-there": (
        {_COMPILED: _COMPILED_BYTES},
        {".claude/skills/ultracode-goal/scripts/__pycache__/sample_other.cpython-311.pyc": _COMPILED_BYTES},
        True,
        (),
    ),
    "a-compiled-file-rewritten-in-its-pycache-folder": (
        {_COMPILED: _COMPILED_BYTES},
        {_COMPILED: _COMPILED_BYTES + b" compiled again"},
        True,
        (),
    ),
    "a-compiled-file-under-the-second-ucg-copy": (
        {"_bmad/ucg/ultracode-goal/scripts/lib/sample_lib.py": "SAMPLE = 1\n"},
        {"_bmad/ucg/ultracode-goal/scripts/lib/__pycache__/sample_lib.cpython-311.pyc": _COMPILED_BYTES},
        True,
        (),
    ),
    "a-compiled-file-under-a-tea-skill-folder": (
        {".claude/skills/bmad-testarch-trace/scripts/sample_step.py": "print('sample')\n"},
        {".claude/skills/bmad-testarch-trace/scripts/__pycache__/sample_step.cpython-311.pyc": _COMPILED_BYTES},
        True,
        (),
    ),
    "a-pycache-folder-at-the-top-of-a-skill-folder": (
        {},
        {".claude/skills/ucg-status/__pycache__/sample_status.cpython-311.pyc": _COMPILED_BYTES},
        True,
        (),
    ),
    "seeded-a-compiled-file-in-a-folder-not-named-pycache": (
        {},
        {".claude/skills/ultracode-goal/scripts/compiled/sample_script.cpython-311.pyc": _COMPILED_BYTES},
        True,
        (),
    ),
    "a-source-file-beside-a-pycache-folder-edited": (
        {_COMPILED: _COMPILED_BYTES},
        {".claude/skills/ultracode-goal/scripts/sample_script.py": "print('changed')\n"},
        False,
        (),
    ),
    "seeded-a-copy-that-leaves-out-every-folder-holding-a-pycache-folder": (
        {_COMPILED: _COMPILED_BYTES},
        {".claude/skills/ultracode-goal/scripts/sample_script.py": "print('changed')\n"},
        False,
        ((_LISTING_ANCHOR, 'names = [] if "__pycache__" in os.listdir(path) else sorted(os.listdir(path))'),),
    ),
    "a-file-in-a-folder-whose-name-only-holds-pycache": (
        {},
        {".claude/skills/ultracode-goal/scripts/sample-__pycache__-notes/notes.md": "# notes\n"},
        False,
        (),
    ),
    "seeded-a-copy-that-leaves-out-every-name-holding-pycache": (
        {},
        {".claude/skills/ultracode-goal/scripts/sample-__pycache__-notes/notes.md": "# notes\n"},
        False,
        ((_LISTING_ANCHOR, 'names = sorted(name for name in os.listdir(path) if "__pycache__" not in name)'),),
    ),
    # Whatever stands under the name, CPython reads it as its compiled cache: a link and a file of that name too.
    "a-link-named-pycache-made-in-a-ucg-skill-folder": (
        {},
        {".claude/skills/ultracode-goal/scripts/__pycache__": _Link("../references")},
        True,
        (),
    ),
    "a-file-named-pycache-made-in-a-ucg-skill-folder": (
        {},
        {".claude/skills/ultracode-goal/scripts/__pycache__": b"sample bytes under the compiled folder's name"},
        True,
        (),
    ),
    "a-file-named-pycache-rewritten": (
        {".claude/skills/ultracode-goal/scripts/__pycache__": b"sample bytes"},
        {".claude/skills/ultracode-goal/scripts/__pycache__": b"sample bytes written again"},
        True,
        (),
    ),
    # Only the whole name is left out: a name that starts or ends with it is walked.
    "a-file-in-a-folder-whose-name-starts-with-pycache": (
        {},
        {".claude/skills/ultracode-goal/scripts/__pycache__-sample-notes/notes.md": "# notes\n"},
        False,
        (),
    ),
    "seeded-a-copy-that-leaves-out-every-name-starting-with-pycache": (
        {},
        {".claude/skills/ultracode-goal/scripts/__pycache__-sample-notes/notes.md": "# notes\n"},
        False,
        ((_SKIP_ANCHOR, "if name.startswith(_COMPILED_FOLDER):"),),
    ),
    "a-file-in-a-folder-whose-name-ends-with-pycache": (
        {},
        {".claude/skills/ultracode-goal/scripts/sample-notes-__pycache__/notes.md": "# notes\n"},
        False,
        (),
    ),
    "seeded-a-copy-that-leaves-out-every-name-ending-with-pycache": (
        {},
        {".claude/skills/ultracode-goal/scripts/sample-notes-__pycache__/notes.md": "# notes\n"},
        False,
        ((_SKIP_ANCHOR, "if name.endswith(_COMPILED_FOLDER):"),),
    ),
}


@pytest.mark.parametrize("case", list(_COMPILED_FILES))
def test_pycache_left_out(case, tmp_path):
    present, edit, kept, replacements = _COMPILED_FILES[case]
    pin = _copy(tmp_path, replacements) if replacements else _pin()
    project = _project(tmp_path)
    _edited(project, present)
    before = pin.manifest(project, _SEGMENT)
    _edited(project, edit)
    after = pin.manifest(project, _SEGMENT)
    _judged(case, _digest_problems(before, after, kept=kept))


def _members(project: Path, manifest: dict) -> list[Path]:
    """Every path the manifest reads: each input's own path, and each path below an input that it lists."""
    members = []
    for name, value in manifest["inputs"].items():
        base = _plan_rows(project) if name == _PLAN_ROWS else project / name
        members += [base if line[0] == "." else base / line[0] for line in value["entries"]]
    return members


def _interpreter_folders() -> set[str]:
    """The prefix of the interpreter the manifest runs on, each form of it the interpreter gives, by its real path."""
    return {os.path.realpath(folder) for folder in (sys.prefix, sys.base_prefix, sys.exec_prefix, sys.base_exec_prefix)}


def _uv_folders(project: Path) -> dict[str, str]:
    """uv's folders, as the real uv names them (its cache, its interpreters, its tools), the project's environment,
    and the uv executable, each by its real path."""
    uv = shutil.which("uv")
    assert uv, "this case asks the real uv for its folders, which must be on PATH"
    folders = {"executable": os.path.realpath(uv), "project-environment": os.path.realpath(project / ".venv")}
    for name in ("cache", "python", "tool"):
        done = subprocess.run([uv, name, "dir"], capture_output=True, text=True, timeout=60, cwd=project)
        assert done.returncode == 0, done.stderr
        folders[name] = os.path.realpath(done.stdout.strip())
    return folders


def _git_configuration_files(project: Path) -> set[str]:
    """git's configuration files for the project: the repository's own and its worktree's, the account's (in the
    home folder and in the configuration home) and the system's, each by its real path."""
    common_dir = _records().find_common_dir(project)
    home = Path.home()
    configuration_home = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    files = (
        common_dir / "config",
        common_dir / "config.worktree",
        home / ".gitconfig",
        configuration_home / "git" / "config",
        Path("/etc/gitconfig"),
    )
    return {os.path.realpath(path) for path in files}


def _under(path: str, folder: str) -> bool:
    """Whether `path` is `folder` or lies below it."""
    return (path.rstrip(os.sep) + os.sep).startswith(folder.rstrip(os.sep) + os.sep)


def _scope_problems(members: list[Path], interpreter: set[str], uv: set[str], git_files: set[str]) -> list[str]:
    """Each member that lies under the interpreter's prefix or uv's folders, or is a git configuration file, by
    the kind of what it is (the word before the colon)."""
    problems = []
    for member in members:
        real = os.path.realpath(member)
        if any(_under(real, folder) for folder in interpreter):
            problems.append(f"interpreter: {member} lies under the interpreter's prefix")
        if any(_under(real, folder) for folder in uv):
            problems.append(f"uv: {member} lies under uv's folders")
        if real in git_files:
            problems.append(f"git configuration: {member} is a git configuration file")
    return problems


# Each case: the kind of member the check must report (none: the library itself, on a project holding an
# environment uv made, beside its git configuration), and how the case makes one: a copy of the pin library that
# hashes it, or a link to it in UCG's own skill folder.
_SCOPE = {
    "a-project-beside-an-interpreter-uv-and-its-git-configuration": (None, None),
    "seeded-a-copy-that-hashes-a-module-of-the-interpreter": ("interpreter", "copy"),
    "seeded-a-copy-that-hashes-a-file-of-uv-s-cache": ("uv", "copy"),
    "seeded-a-copy-that-hashes-the-repository-s-git-configuration": ("git configuration", "copy"),
    "seeded-a-skill-folder-linking-a-module-of-the-interpreter": ("interpreter", "link"),
}


@pytest.mark.parametrize("case", list(_SCOPE))
def test_no_interpreter_uv_or_git_config(case, tmp_path):
    kind, made_by = _SCOPE[case]
    project = _project(tmp_path)
    # The project's environment, as uv makes one: its configuration, and its interpreter linked to the real one.
    _write(project / ".venv" / "pyvenv.cfg", f"home = {os.path.dirname(os.path.realpath(sys.executable))}\n")
    (project / ".venv" / "bin").mkdir()
    (project / ".venv" / "bin" / "python").symlink_to(os.path.realpath(sys.executable))
    uv = _uv_folders(project)
    git_files = _git_configuration_files(project)
    member = {
        None: None,
        "interpreter": os.path.realpath(os.__file__),
        "uv": os.path.join(uv["cache"], "CACHEDIR.TAG"),
        "git configuration": str(_records().find_common_dir(project) / "config"),
    }[kind]
    pin = _pin()
    if made_by == "copy":
        pin = _copy(tmp_path, hashing=(member,))
    elif made_by == "link":
        (project / ".claude/skills/ultracode-goal/sample-link").symlink_to(member)
    members = _members(project, pin.manifest(project, _SEGMENT))
    problems = _scope_problems(members, _interpreter_folders(), set(uv.values()), git_files)
    if case.startswith("seeded-"):
        reported = any(problem.startswith(f"{kind}:") for problem in problems)
        assert reported, f"the check reported no {kind} member: {problems}"
    else:
        assert problems == [], problems


_IMPLEMENTATION_ARTIFACTS = "_bmad-output/implementation-artifacts"
_BASELINE_MARKER = f"{_IMPLEMENTATION_ARTIFACTS}/.baseline-61-1-sample-story"
_TESTS_RAN_MARKER = f"{_IMPLEMENTATION_ARTIFACTS}/.tests-ran-61-1-sample-story"
_FIRST_SHA = "a" * 40
_SECOND_SHA = "b" * 40
# Each case: the markers the project holds before the edit, the edit, and the paths a copy of the pin library
# hashes too (none: the library itself).
_MARKERS = {
    "a-baseline-marker-written": ({}, {_BASELINE_MARKER: f"{_FIRST_SHA}\n"}, ()),
    "a-baseline-marker-rewritten": ({_BASELINE_MARKER: f"{_FIRST_SHA}\n"}, {_BASELINE_MARKER: f"{_SECOND_SHA}\n"}, ()),
    "a-baseline-marker-removed": ({_BASELINE_MARKER: f"{_FIRST_SHA}\n"}, {_BASELINE_MARKER: None}, ()),
    "a-tests-ran-marker-written": ({}, {_TESTS_RAN_MARKER: f"baseline={_FIRST_SHA}\nscope=full\n"}, ()),
    "a-tests-ran-marker-rewritten": (
        {_TESTS_RAN_MARKER: f"baseline={_FIRST_SHA}\nscope=full\n"},
        {_TESTS_RAN_MARKER: f"baseline={_SECOND_SHA}\nscope=scoped\n"},
        (),
    ),
    "a-tests-ran-marker-removed": (
        {_TESTS_RAN_MARKER: f"baseline={_FIRST_SHA}\nscope=full\n"},
        {_TESTS_RAN_MARKER: None},
        (),
    ),
    "seeded-a-baseline-marker-rewritten-on-a-copy-that-hashes-the-implementation-artifacts-folder": (
        {_BASELINE_MARKER: f"{_FIRST_SHA}\n"},
        {_BASELINE_MARKER: f"{_SECOND_SHA}\n"},
        (_IMPLEMENTATION_ARTIFACTS,),
    ),
    "seeded-a-tests-ran-marker-written-on-a-copy-that-hashes-the-implementation-artifacts-folder": (
        {},
        {_TESTS_RAN_MARKER: f"baseline={_FIRST_SHA}\nscope=full\n"},
        (_IMPLEMENTATION_ARTIFACTS,),
    ),
}


@pytest.mark.parametrize("case", list(_MARKERS))
def test_per_story_inputs_outside(case, tmp_path):
    present, edit, hashing = _MARKERS[case]
    pin = _copy(tmp_path, hashing=hashing) if hashing else _pin()
    project = _project(tmp_path)
    rows = "development_status:\n  61-1-sample-story: in-progress\n"
    _write(project / _IMPLEMENTATION_ARTIFACTS / "sprint-status.yaml", rows)
    _edited(project, present)
    before = pin.manifest(project, _SEGMENT)
    _edited(project, edit)
    after = pin.manifest(project, _SEGMENT)
    _judged(case, _digest_problems(before, after, kept=True))


_NOT_IN_THE_FILE = object()
_HOOKS = {"PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": "sample-guard"}]}]}
# One row per key of the local settings file but the allow list, by its path there: its value before the edit
# and after it (absent: the key is not in the file).
_KEPT_KEYS = {
    "permissions.deny": (["Bash(sample-deny)"], ["Bash(sample-deny)", "Bash(sample-other-deny)"]),
    "permissions.ask": (["Bash(sample-ask)"], ["Bash(sample-other-ask)"]),
    "permissions.defaultMode": ("default", "acceptEdits"),
    "permissions.additionalDirectories": (["../sample-shared"], ["../sample-shared", "../sample-other"]),
    "permissions.disableBypassPermissionsMode": (_NOT_IN_THE_FILE, "disable"),
    "permissions.blockReadsOutsideWorkingDirectories": (False, True),
    "permissions.blockWritesOutsideWorkingDirectories": (False, True),
    "permissions.denyInsteadOfPrompting": (False, True),
    "permissions.sampleUndocumentedKey": ("sample", "changed"),
    "hooks": (_HOOKS, {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "sample-guard"}]}]}),
    "disableAllHooks": (_NOT_IN_THE_FILE, True),
    "env": ({"SAMPLE_VARIABLE": "sample"}, {"SAMPLE_VARIABLE": "changed"}),
    "model": ("sample-model", "sample-other-model"),
    "fallbackModel": ("sample-model", "sample-other-model"),
    "statusLine": (
        {"type": "command", "command": "sample-status"},
        {"type": "command", "command": "sample-other-status"},
    ),
    "apiKeyHelper": ("sample-key-helper", "sample-other-key-helper"),
    "enabledPlugins": ({"sample-plugin@sample-marketplace": True}, {"sample-plugin@sample-marketplace": False}),
    "extraKnownMarketplaces": (
        {"sample-marketplace": {"source": {"source": "github", "repo": "sample-owner/sample-repository"}}},
        {"sample-marketplace": {"source": {"source": "github", "repo": "sample-owner/sample-other-repository"}}},
    ),
    "enableAllProjectMcpServers": (False, True),
    "enabledMcpjsonServers": (["sample-server"], ["sample-server", "sample-other-server"]),
    "disabledMcpjsonServers": ([], ["sample-server"]),
    "outputStyle": ("sample-style", "sample-other-style"),
    "claudeMdExcludes": ([], ["docs/CLAUDE.md"]),
    "autoMemoryEnabled": (True, False),
    "autoMemoryDirectory": ("~/sample-memory", "~/sample-other-memory"),
    "cleanupPeriodDays": (30, 7),
    "includeCoAuthoredBy": (True, False),
    "sandbox": ({"enabled": False}, {"enabled": True}),
    "worktree": ({"sparsePaths": [".claude"]}, {"sparsePaths": [".claude", "docs"]}),
    "sampleUndocumentedKey": ("sample", "changed"),
}
# Each case: an edit no row above makes, as the key it edits, that key's value before the edit and after it.
_KEPT_KEY_EDITS = {
    "env-removed": ("env", {"SAMPLE_VARIABLE": "sample"}, _NOT_IN_THE_FILE),
    "permissions-turned-into-a-list": (
        "permissions",
        {"allow": ["Bash(npm test)"], "deny": ["Bash(sample-deny)"]},
        ["Bash(npm test)", "Bash(sample-deny)"],
    ),
}
# Each case: the key it edits, the anchors a copy of the pin library replaces, and the paths that copy hashes too.
_KEPT_KEY_COPIES = {
    "seeded-permissions.deny-on-a-copy-that-leaves-out-every-sibling-of-the-allow-list": (
        "permissions.deny",
        ((_SIBLINGS_ANCHOR, "rest = {}"),),
        (),
    ),
    "seeded-env-on-a-copy-that-keeps-the-permissions-object-alone": ("env", ((_TOP_LEVEL_ANCHOR, "kept = {}"),), ()),
    "seeded-hooks-on-a-copy-that-also-hashes-the-whole-claude-folder": ("hooks", (), (".claude",)),
}


def _set(settings: dict, key: str, value) -> None:
    """Set the key at its dotted path in the settings, or remove it where the value is absent."""
    *parents, last = key.split(".")
    holder = settings
    for parent in parents:
        holder = holder.setdefault(parent, {})
    if value is _NOT_IN_THE_FILE:
        holder.pop(last, None)
    else:
        holder[last] = value


@pytest.mark.parametrize("case", [*_KEPT_KEYS, *_KEPT_KEY_EDITS, *_KEPT_KEY_COPIES])
def test_only_permissions_allow_left_out(case, tmp_path):
    if case in _KEPT_KEY_EDITS:
        key, first, second = _KEPT_KEY_EDITS[case]
        replacements, hashing = (), ()
    else:
        key, replacements, hashing = _KEPT_KEY_COPIES.get(case, (case, (), ()))
        first, second = _KEPT_KEYS[key]
    pin = _copy(tmp_path, replacements, hashing) if replacements or hashing else _pin()
    project = _project(tmp_path)
    local = project / _LOCAL_SETTINGS
    settings = json.loads(local.read_text(encoding="utf-8"))
    _set(settings, key, first)
    _write(local, json.dumps(settings, indent=2) + "\n")
    before = pin.manifest(project, _SEGMENT)
    _set(settings, key, second)
    _write(local, json.dumps(settings, indent=2) + "\n")
    after = pin.manifest(project, _SEGMENT)
    _judged(case, _digest_problems(before, after, kept=False, through=_LOCAL_SETTINGS))


# The non-UCG, non-TEA skill folder a case links in from outside the project, as `npm ci` links a reference skill.
_LINKED_SKILL = ".claude/skills/sample-reference-skill"
# Each case: the file it edits (a path below the project), its text before the edit (none: absent) and after it.
_DEFINITIONS = {
    "an-agent-definition-edited-under-claude-agents": (
        ".claude/agents/sample-reviewer.md",
        "---\nname: sample-reviewer\n---\n",
        "---\nname: sample-reviewer\n---\nReview the sample.\n",
    ),
    "an-agent-definition-added-under-claude-agents": (
        ".claude/agents/sample-planner.md",
        None,
        "---\nname: sample-planner\n---\n",
    ),
    "a-command-definition-edited-under-claude-commands": (
        ".claude/commands/sample-command.md",
        "Run the sample.\n",
        "Run the sample twice.\n",
    ),
    "a-command-definition-added-under-claude-commands": (
        ".claude/commands/sample-other-command.md",
        None,
        "Run another sample.\n",
    ),
    "a-file-edited-in-a-skill-folder-that-is-neither-ucg-s-nor-tea-s": (
        ".claude/skills/bmad-sample-other/SKILL.md",
        "# another skill\n",
        "# another skill, edited\n",
    ),
    "a-skill-folder-added-that-is-neither-ucg-s-nor-tea-s": (
        ".claude/skills/sample-project-skill/SKILL.md",
        None,
        "# sample\n",
    ),
    "a-skill-folder-whose-name-starts-with-a-ucg-skill-s-name": (
        ".claude/skills/ultracode-goal-sample-notes/SKILL.md",
        "# notes\n",
        "# notes, edited\n",
    ),
    "a-linked-skill-folder-that-is-neither-ucg-s-nor-tea-s-edited-through-its-target": (
        f"{_LINKED_SKILL}/SKILL.md",
        "# reference\n",
        "# reference, edited\n",
    ),
    "the-project-instruction-file": ("CLAUDE.md", "# Sample project\n", "# Sample project, edited\n"),
    "the-project-instruction-file-under-claude": (".claude/CLAUDE.md", "# Sample\n", "# Sample, edited\n"),
    "the-local-instruction-file": ("CLAUDE.local.md", "# Sample notes\n", "# Sample notes, edited\n"),
    "a-rule-under-claude-rules": (".claude/rules/sample-rule.md", "Sample rule.\n", "Sample rule, edited.\n"),
    "the-agents-instruction-file": ("AGENTS.md", "# Sample agents\n", "# Sample agents, edited\n"),
    "the-instruction-file-of-a-subfolder": ("docs/CLAUDE.md", "# Sample docs\n", "# Sample docs, edited\n"),
    "the-project-context-file-the-story-skills-read": (
        "_bmad-output/project-context.md",
        "# Sample rules\n",
        "# Sample rules, edited\n",
    ),
}
# Each case: the edit it makes, and the path a copy of the pin library hashes too.
_DEFINITION_COPIES = {
    "seeded-an-agent-definition-edited-on-a-copy-that-hashes-claude-agents": (
        "an-agent-definition-edited-under-claude-agents",
        ".claude/agents",
    ),
    "seeded-a-command-definition-edited-on-a-copy-that-hashes-claude-commands": (
        "a-command-definition-edited-under-claude-commands",
        ".claude/commands",
    ),
    "seeded-a-skill-folder-edited-on-a-copy-that-hashes-every-folder-under-claude-skills": (
        "a-file-edited-in-a-skill-folder-that-is-neither-ucg-s-nor-tea-s",
        ".claude/skills",
    ),
    "seeded-the-project-instruction-file-on-a-copy-that-hashes-it": ("the-project-instruction-file", "CLAUDE.md"),
}


@pytest.mark.parametrize("case", [*_DEFINITIONS, *_DEFINITION_COPIES])
def test_project_definitions_outside(case, tmp_path):
    edit, hashing = _DEFINITION_COPIES.get(case, (case, None))
    relative, first, second = _DEFINITIONS[edit]
    pin = _copy(tmp_path, hashing=(hashing,)) if hashing else _pin()
    project = _project(tmp_path)
    edited = project / relative
    if relative.startswith(_LINKED_SKILL + "/"):
        target = tmp_path / "sample-reference" / "sample-reference-skill"
        target.mkdir(parents=True)
        (project / _LINKED_SKILL).symlink_to(target, target_is_directory=True)
        edited = target / "SKILL.md"
    if first is not None:
        _write(edited, first)
    before = pin.manifest(project, _SEGMENT)
    _write(edited, second)
    after = pin.manifest(project, _SEGMENT)
    _judged(case, _digest_problems(before, after, kept=True))
