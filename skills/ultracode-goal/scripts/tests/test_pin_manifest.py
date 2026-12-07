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
`permissions.allow` list, and the launch's plan-row record. Each line of an
input names its relative path and its kind; an absent path is recorded as
absent, a link by its target and what it leads to, and a file that cannot be
read refuses the manifest.

Every case builds a project in a temporary folder, a real repository the
shared helper `tests/ucg_git.py` makes with no global or system git
configuration, computes the manifest, changes one thing and computes it again.
The module is loaded inside each test's body, never at import time. The state
root's base is moved into the test's own folder; every name and value is
invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import hashlib
import json
import os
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
    """No test here resolves under the account home."""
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
# The local settings file's allow list
# ---------------------------------------------------------------------------

_ALLOW_LIST = {
    "an-entry-added-to-the-allow-list": False,
    "an-entry-removed-from-the-allow-list": False,
    "the-first-allow-entry-where-the-file-had-no-permissions": False,
    "the-file-written-again-in-another-layout": False,
    "an-edited-hook-entry": True,
    "an-edited-sibling-of-the-allow-list": True,
    "a-file-that-is-no-json-object-edited": True,
    "a-file-that-is-no-json-edited": True,
}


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
