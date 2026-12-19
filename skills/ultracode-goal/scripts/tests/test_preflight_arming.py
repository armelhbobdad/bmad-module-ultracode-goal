#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the arming a segment launch writes into the local settings file.

The launch arms UCG's two hooks in the kernel start form, with the recorded
start path and the repository's common dir as the hook's one argument:

    <start path> -I -S -B <skill-root>/scripts/hooks/<name>.py <common dir>

each path as a kernel call writes it: as `shlex.quote` writes it, bare where
that function leaves it bare and else in single quotes, a single quote inside
a path written `'"'"'`, with an empty quote pair between a character past
ASCII and an ASCII digit right after it; and no environment assignment; the guard on the all-tools matcher with
`"onFailure": "block"`, the Stop hook with no `onFailure`. Beside the `uv run`
rule the first launch is started under, it writes the allow rule for the
kernel start form in the form the allow-rule probe recorded as matching:
`Bash(<start path> -I -S -B:*)`, the start path as `shlex.quote` writes it.

- `test_arming_writes_kernel_form`: with plain paths, with a start path and a
  skill root that hold a space, and with ones that hold a single quote, the
  launch replaces the hooks 8.0.0 armed and leaves every other hook and rule
  in place; each command splits into six words, the start path, `-I`, `-S`,
  `-B`, the hook and the common dir, and run through `/bin/sh -c` the guard
  refuses a commit on the protected branch the fixture sits on and the Stop
  hook books the turn of a run's session in the folder the launch recorded.
- `test_arming_replaces_an_earlier_arming`: a group that held only 8.0.0's
  guard goes, one that also holds an operator's item (one with no command)
  keeps it, a kernel-form rule for another interpreter, which no segment
  record of the repository holds (an operator's own), stays where it was, the
  file keeps its mode, and a launch in the kernel start form leaves the same
  arming.
- `test_arming_refuses_settings_it_cannot_rewrite`: a settings file that is a
  folder, no JSON, or whose hooks, an event's list, a group, a hook item,
  `permissions.allow` or a rule in it has another type than the one Claude
  Code reads stops the launch with exit 1 and a message that names the file
  and the way out, before anything is written.
- `test_arming_refuses_a_settings_file_it_cannot_write`: a settings file in
  a folder the launch cannot write is refused with exit 1, and left as it was.
- `test_start_path_in_json`: preflight's JSON holds the recorded start path on
  every run, bare under `start_path` and as `shlex.quote` writes it under
  `start_path_quoted`, the path a kernel call of the stage text names: null
  on a run whose launch waits on a blocker, then the launch's start path, the
  one the guard's command starts, on the launch and on a later run in the
  kernel start form; a kernel call written with the quoted form, run through
  `/bin/sh -c`, starts its script. One parameter each: a plain start path and
  one that holds a space.

Each launch runs on the shared launch fixture, `launch_repository` in
`conftest.py`, the first test's from a copy of the scripts under a skill root
of the case's name. The kernel's modules are never loaded in this process. Every name, key
and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_ROOT = _SCRIPTS.parents[2]
_PROBE = _SCRIPTS / "tests" / "fixtures" / "probes" / "allowlist-absolute-path-rule.json"
_INSTALL_8X = _ROOT / "test" / "fixtures" / "native-windows" / "install-8x.json"
_GUARD = "guard_pretooluse.py"
_STOP_HOOK = "budget_stop.py"
_FLAGS = ("-I", "-S", "-B")
_STORY = "61-1-sample-story"
# The rule the first launch is started under, and an operator's own rule and hook.
_UV_RUN_RULE = "Bash(uv run:*)"
_OWN_RULE = "Bash(sample-tool:*)"
# An operator's own allow rule of the kernel start form, for an interpreter no launch of the repository recorded.
_OPERATOR_KERNEL_RULE = "Bash('/sample/operator python/python3' -I -S -B:*)"
_OWN_HOOK = {"matcher": "Write", "hooks": [{"type": "command", "command": "sample-formatter --check"}]}
# Each case: the name of the folder that holds the start path, and of the skill root.
_CASES = {
    "plain-paths": ("sample-python", "sample-skill-root"),
    "start-path-and-skill-root-with-a-space": ("sample python folder", "sample skill root"),
    "start-path-and-skill-root-with-a-single-quote": ("sample-python's-folder", "sample-skill's-root"),
}


def _quoted(path: str) -> str:
    """A path as a kernel call writes it, and so the hook command the launch arms: as `shlex.quote` writes it, with an
    empty quote pair between a character past ASCII and an ASCII digit right after it."""
    return re.sub("([^\\x00-\\x7f])(?=[0-9])", "\\1''", shlex.quote(path))


def _eight_x_command(script: str) -> str:
    """8.0.0's command form, as the 8.x install fixture holds it, for the hook `script`."""
    install = json.loads(_INSTALL_8X.read_text(encoding="utf-8"))
    settings = json.loads(install["files"][".claude/settings.local.json"])
    command = settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    assert command.endswith(_GUARD), command
    return command[: -len(_GUARD)] + script


def _armed_by_eight_x() -> dict:
    """A local settings file 8.0.0 armed, beside an operator's own hook and rule."""
    return {
        "hooks": {
            "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": _eight_x_command(_GUARD)}]}],
            "Stop": [{"hooks": [{"type": "command", "command": _eight_x_command(_STOP_HOOK)}]}],
            "PostToolUse": [_OWN_HOOK],
        },
        "permissions": {"allow": [_UV_RUN_RULE, _OWN_RULE]},
    }


def _ucg_items(settings: dict, event: str) -> list[tuple[dict, dict]]:
    """Each (group, item) under `event` whose command names one of UCG's hooks."""
    return [
        (group, item)
        for group in settings["hooks"].get(event, [])
        for item in group.get("hooks", [])
        if _GUARD in item.get("command", "") or _STOP_HOOK in item.get("command", "")
    ]


def _rule(start: str) -> str:
    """The allow rule for the kernel start form of the start path `start`."""
    return f"Bash({shlex.quote(start)} -I -S -B:*)"


def _without_run_values(env: dict) -> dict:
    """`env` without the values a run injects into the hooks, so each hook reads its defaults."""
    return {name: value for name, value in env.items() if not name.startswith("ULTRACODE_") or name == "ULTRACODE_STATE_ROOT"}


@pytest.mark.parametrize("case", list(_CASES))
def test_arming_writes_kernel_form(case, launch_repository, tmp_path):
    fixture = launch_repository
    folder, root_name = _CASES[case]
    python = fixture.home.parent / folder
    python.mkdir()
    os.symlink(fixture.interpreter, python / fixture.minor)
    skill_root = tmp_path / root_name
    shutil.copytree(_SCRIPTS, skill_root / "scripts", ignore=shutil.ignore_patterns("__pycache__", "tests"))
    env = _without_run_values(dict(fixture.env, PATH=os.pathsep.join([str(fixture.bin), str(python)])))
    settings_file = fixture.repo / ".claude" / "settings.local.json"
    settings_file.write_text(json.dumps(_armed_by_eight_x(), indent=2), encoding="utf-8")

    impl = tmp_path / "sample-impl-artifacts"
    impl.mkdir()

    values = ("--workflow-values", json.dumps({"implementation_artifacts": str(impl)}))
    done = fixture.run(script=skill_root / "scripts" / "preflight_check.py", env=env, args=values)

    assert done.returncode == 0, done.stderr
    start = json.loads(done.stdout)["launch"]["interpreter"]["start_path"]
    assert start == str(python / fixture.minor)
    common = os.path.realpath(fixture.repo / ".git")
    settings = json.loads(settings_file.read_text(encoding="utf-8"))
    hooks = {name: str(skill_root / "scripts" / "hooks" / name) for name in (_GUARD, _STOP_HOOK)}
    expected = {name: " ".join([_quoted(start), *_FLAGS, _quoted(path), _quoted(common)]) for name, path in hooks.items()}

    # The guard: one item, on the all-tools matcher, with "onFailure": "block"; 8.0.0's item gone.
    guard = _ucg_items(settings, "PreToolUse")
    assert len(guard) == 1, guard
    group, item = guard[0]
    assert group.get("matcher") == "*"
    assert item == {"type": "command", "command": expected[_GUARD], "onFailure": "block"}
    # The Stop hook: one item, with no onFailure.
    stop = _ucg_items(settings, "Stop")
    assert len(stop) == 1, stop
    assert stop[0][1] == {"type": "command", "command": expected[_STOP_HOOK]}
    # Every other hook stays.
    assert settings["hooks"]["PostToolUse"] == [_OWN_HOOK]
    # Each command, read as the shell reads it: six words, no assignment before the start path.
    for name, command in expected.items():
        assert shlex.split(command) == [start, *_FLAGS, hooks[name], common], command
    # The rules: the uv run rule and the operator's kept, the kernel start form's beside them, in the form the
    # allow-rule probe recorded for each of its cells.
    assert settings["permissions"]["allow"] == [_UV_RUN_RULE, _OWN_RULE, _rule(start)]
    for cell in json.loads(_PROBE.read_text(encoding="utf-8"))["cells"]:
        assert cell["rule"] == _rule(shlex.split(cell["call"])[0]), cell

    # Each command, started by a shell as Claude Code starts a hook command, runs its hook.
    commit = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "git commit -m sample"}, "cwd": str(fixture.repo)}
    guarded = subprocess.run(["/bin/sh", "-c", expected[_GUARD]], cwd=fixture.repo, env=env, input=json.dumps(commit), capture_output=True, text=True, timeout=180)
    assert guarded.returncode == 2, guarded.stderr
    reason = json.loads(guarded.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
    assert "main" in reason and "kernel start form" not in reason and "raised an error" not in reason, reason
    fixture.open_run("sample-session")
    stop_env = dict(env, ULTRACODE_STORY_ID=_STORY)
    event = {"hook_event_name": "Stop", "session_id": "sample-session", "cwd": str(fixture.repo)}
    stopped = subprocess.run(["/bin/sh", "-c", expected[_STOP_HOOK]], cwd=fixture.repo, env=stop_env, input=json.dumps(event), capture_output=True, text=True, timeout=180)
    assert stopped.returncode == 0 and stopped.stderr == "", stopped.stderr
    assert json.loads((impl / f".budget-{_STORY}.json").read_text(encoding="utf-8"))["turns"] == 1


def _commands(start: str, common: str) -> dict[str, str]:
    """The kernel start form of each hook the fixture's own skill root holds."""
    return {name: " ".join([_quoted(start), *_FLAGS, _quoted(str(_SCRIPTS / "hooks" / name)), _quoted(common)]) for name in (_GUARD, _STOP_HOOK)}


def test_arming_replaces_an_earlier_arming(launch_repository):
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    settings_file = fixture.repo / ".claude" / "settings.local.json"
    earlier = _armed_by_eight_x()
    # An operator's item beside UCG's in one group, an item with no command, and an operator's own kernel-form rule
    # for another interpreter, whose start path no segment record of the repository holds.
    prompt = {"type": "prompt", "prompt": "Sample check before a stop."}
    earlier["hooks"]["Stop"][0]["hooks"].insert(0, prompt)
    earlier["permissions"]["allow"].insert(1, _OPERATOR_KERNEL_RULE)
    settings_file.write_text(json.dumps(earlier, indent=2), encoding="utf-8")
    settings_file.chmod(0o640)

    done = fixture.run(env=env)

    assert done.returncode == 0, done.stderr
    start = json.loads(done.stdout)["launch"]["interpreter"]["start_path"]
    commands = _commands(start, os.path.realpath(fixture.repo / ".git"))
    expected = {
        "hooks": {
            # The group that held only 8.0.0's guard is gone; the one that held the operator's item keeps it.
            "PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": commands[_GUARD], "onFailure": "block"}]}],
            "Stop": [{"hooks": [prompt]}, {"hooks": [{"type": "command", "command": commands[_STOP_HOOK]}]}],
            "PostToolUse": [_OWN_HOOK],
        },
        "permissions": {"allow": [_UV_RUN_RULE, _OPERATOR_KERNEL_RULE, _OWN_RULE, _rule(start)]},
    }
    assert json.loads(settings_file.read_text(encoding="utf-8")) == expected
    assert stat.S_IMODE(settings_file.stat().st_mode) == 0o640

    # A launch in the kernel start form, on the repository it pinned, leaves the same arming.
    again = fixture.run(env=env, kernel_form=True)
    assert again.returncode == 0, again.stderr
    assert json.loads(settings_file.read_text(encoding="utf-8")) == expected
    assert stat.S_IMODE(settings_file.stat().st_mode) == 0o640


# Each settings file the arming cannot rewrite, and what the refusal says of it.
_UNREADABLE = {
    "a-folder-in-its-place": (None, "it cannot be read (IsADirectoryError)"),
    "no-json": ("{", "it is no JSON"),
    "no-object": ("[]", "it holds no JSON object"),
    "hooks-no-object": ('{"hooks": []}', "its hooks are no object"),
    "an-event-no-list": ('{"hooks": {"Stop": {}}}', "its Stop hooks are no list of objects"),
    "a-group-no-object": ('{"hooks": {"Stop": ["sample"]}}', "its Stop hooks are no list of objects"),
    "a-group-whose-hooks-are-no-list": ('{"hooks": {"Stop": [{"hooks": {}}]}}', "a group of its Stop hooks holds no list of objects"),
    "a-hook-item-no-object": ('{"hooks": {"Stop": [{"hooks": ["sample"]}]}}', "a group of its Stop hooks holds no list of objects"),
    "permissions-no-object": ('{"permissions": []}', "its permissions.allow is no list of strings"),
    "allow-no-list": ('{"permissions": {"allow": "Bash(sample-tool:*)"}}', "its permissions.allow is no list of strings"),
    "a-rule-no-string": ('{"permissions": {"allow": [1]}}', "its permissions.allow is no list of strings"),
}


@pytest.mark.parametrize("case", list(_UNREADABLE))
def test_arming_refuses_settings_it_cannot_rewrite(case, launch_repository):
    fixture = launch_repository
    text, found = _UNREADABLE[case]
    settings_file = fixture.repo / ".claude" / "settings.local.json"
    if text is None:
        settings_file.mkdir()
    else:
        settings_file.write_text(text, encoding="utf-8")

    done = fixture.run(env=_without_run_values(fixture.env))

    assert done.returncode == 1, done.stderr
    assert done.stdout == "" and "Traceback" not in done.stderr, done.stderr
    assert f"UCG cannot arm its hooks in {settings_file}: {found}. Mend the file by hand" in done.stderr, done.stderr
    # Read before the launch writes anything: no pin, no state root, the file as it was.
    assert not os.path.lexists(fixture.repo / ".git" / "ucg")
    assert not os.path.lexists(fixture.state_base)
    assert settings_file.is_dir() if text is None else settings_file.read_text(encoding="utf-8") == text


@pytest.mark.skipif(os.name == "posix" and os.geteuid() == 0, reason="the superuser writes through a folder's mode")
def test_arming_refuses_a_settings_file_it_cannot_write(launch_repository):
    fixture = launch_repository
    folder = fixture.repo / ".claude"
    settings_file = folder / "settings.local.json"
    text = json.dumps(_armed_by_eight_x(), indent=2)
    settings_file.write_text(text, encoding="utf-8")
    folder.chmod(0o555)
    try:
        done = fixture.run(env=_without_run_values(fixture.env))
    finally:
        folder.chmod(0o755)

    assert done.returncode == 1, done.stderr
    assert "Traceback" not in done.stderr, done.stderr
    assert f"UCG cannot arm its hooks in {settings_file}: writing it failed (PermissionError" in done.stderr, done.stderr
    assert settings_file.read_text(encoding="utf-8") == text
    assert [path.name for path in folder.iterdir() if path.name.endswith(".new")] == []


# Each start-path case: the name of the folder that holds the start path.
_START_CASES = {
    "plain-path": "sample-python",
    "start-path-with-a-space": "sample python folder",
}


@pytest.mark.parametrize("case", list(_START_CASES))
def test_start_path_in_json(case, launch_repository):
    fixture = launch_repository
    python = fixture.home.parent / _START_CASES[case]
    python.mkdir()
    os.symlink(fixture.interpreter, python / fixture.minor)
    start = str(python / fixture.minor)
    env = _without_run_values(dict(fixture.env, PATH=os.pathsep.join([str(fixture.bin), str(python)])))

    # A run whose launch waits on a blocker (no test framework): no start path is recorded, and both keys say so.
    framework = fixture.repo / "pytest.ini"
    aside = fixture.home.parent / "pytest.ini.aside"
    framework.rename(aside)
    waiting = fixture.run(env=env)
    aside.rename(framework)
    assert waiting.returncode == 0, waiting.stderr
    report = json.loads(waiting.stdout)
    assert "waits_on" in report["launch"], report.get("launch")
    assert report["start_path"] is None and report["start_path_quoted"] is None, report

    # The launch: the start path it recorded, the one the guard's command starts.
    launched = fixture.run(env=env)
    assert launched.returncode == 0, launched.stderr
    report = json.loads(launched.stdout)
    assert report["launch"]["interpreter"]["start_path"] == start
    assert (report["start_path"], report["start_path_quoted"]) == (start, shlex.quote(start))
    settings = json.loads((fixture.repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
    guard = _ucg_items(settings, "PreToolUse")
    assert len(guard) == 1, guard
    assert shlex.split(guard[0][1]["command"])[0] == report["start_path"]
    # A kernel call written with the quoted form, as the stage text writes one, starts its script through a shell.
    call = f"{report['start_path_quoted']} -I -S -B {shlex.quote(str(_SCRIPTS / 'story_sizing.py'))} --help"
    started = subprocess.run(["/bin/sh", "-c", call], cwd=fixture.repo, env=env, capture_output=True, text=True, timeout=180)
    assert started.returncode == 0 and started.stdout.startswith("usage: "), started.stderr

    # A later run, in the kernel start form, launches nothing and prints the same path.
    later = fixture.run(env=env, kernel_form=True)
    assert later.returncode == 0, later.stderr
    report = json.loads(later.stdout)
    assert "launch" not in report, report["launch"]
    assert (report["start_path"], report["start_path_quoted"]) == (start, shlex.quote(start))
