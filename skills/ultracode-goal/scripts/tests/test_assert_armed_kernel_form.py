#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for `preflight_check.py --assert-armed` on the hooks a segment launch arms.

On a pinned repository whose hooks the launch armed in the kernel start form,
naming the recorded start path, the assertion reads the guard and the Stop hook
as armed, each command read as the shell splits it, and asks no hook
environment of them: the hooks read their values from the segment record. On
a repository with no pin witness it reads 8.0.0's command form
(`<env> uv run <script>`) as it always has, the hook environment asked of the
process; on a pinned one, hooks in that form are not armed.

- `test_kernel_form_reads_armed`: plain paths, a start path and a skill root
  that hold a space, and ones that hold a single quote, each launched and
  asserted with no hook environment, read as armed, so a story start there
  passes its hook checks. The controls, 8.0.0's command form (the 8.x install
  fixture's) fully armed on a repository with no pin witness, with the hook
  environment in the process and without it, read as they always have. Its
  seeded case, a copy of `preflight_check.py` whose
  assertion reads 8.0.0's command form as not armed, a change made where the
  code stood before the kernel form, is reported by the controls' check.
- `test_misarmed_kernel_form_reads_not_armed`: on a pinned repository, a guard
  command on another start path, without `-S`, with a word more, with a hook
  outside a skill root, with another common dir, with an operator or with
  quoting that does not parse, and hooks on a repository whose segment holds
  no record, each read as not armed with the reason named, every command read
  in the kernel start form, so no hook environment is asked.
- `test_eight_x_form_reads_not_armed_on_a_pinned_repository`: 8.0.0's command
  form on a pinned repository, with the hook environment in the process,
  without it, and with the run's values assigned before `uv run`, reads as not
  armed for its form, and no hook environment is asked.
- `test_assertion_on_a_project_root_in_no_repository`: the hooks of a project
  root in no repository read as the baseline reads them.

Each launch runs on the shared launch fixture, `launch_repository` in
`conftest.py`, which starts preflight in the kernel start form once the
repository holds a pin. The kernel's modules are never loaded in this
process. Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_ROOT = _SCRIPTS.parents[2]
_INSTALL_8X = _ROOT / "test" / "fixtures" / "native-windows" / "install-8x.json"
_GUARD = "guard_pretooluse.py"
_STOP_HOOK = "budget_stop.py"
_EPIC_BRANCH = "ultracode/epic-61"
# The values a run injects into the hooks, which the assertion asks of 8.0.0's command form.
_HOOK_ENV = (
    "ULTRACODE_PROTECTED_BRANCHES",
    "ULTRACODE_IMPL_ARTIFACTS",
    "ULTRACODE_MAX_TURNS",
    "ULTRACODE_EPIC_BRANCH_PREFIX",
    "ULTRACODE_TEST_ARTIFACTS",
)
# The line of preflight_check.py that reads a command as one uv runs, and the seeded copy's: every command read
# as one that does not start its script.
_UV_COMMAND = 'if not words or _last_path_part(words[0]) not in ("uv", "uv.exe"):'
_EVERY_COMMAND_FAILS = "if True:"
# Each kernel-form case: the name of the folder that holds the start path, and of the skill root.
_KERNEL_CASES = {
    "plain-paths": ("sample-python", "sample-skill-root"),
    "start-path-and-skill-root-with-a-space": ("sample python folder", "sample skill root"),
    "start-path-and-skill-root-with-a-single-quote": ("sample-python's-folder", "sample-skill's-root"),
}
# Each control: whether the process carries the hook environment.
_CONTROLS = {
    "eight-x-form-on-a-repository-with-no-pin-witness": True,
    "eight-x-form-with-no-hook-environment-on-a-repository-with-no-pin-witness": False,
}
_SEEDED = "seeded-eight-x-form-read-as-not-armed-on-a-repository-with-no-pin-witness"


def _git_helper():
    if str(_SCRIPTS / "tests") not in sys.path:
        sys.path.insert(0, str(_SCRIPTS / "tests"))
    import ucg_git

    return ucg_git


def _without_run_values(env: dict) -> dict:
    """`env` without the values a run injects into the hooks."""
    return {name: value for name, value in env.items() if not name.startswith("ULTRACODE_") or name == "ULTRACODE_STATE_ROOT"}


def _with_hook_env(env: dict, tmp_path: Path) -> dict:
    return dict(
        env,
        ULTRACODE_PROTECTED_BRANCHES="main,master",
        ULTRACODE_IMPL_ARTIFACTS=str(tmp_path / "sample-impl-artifacts"),
        ULTRACODE_MAX_TURNS="25",
        ULTRACODE_EPIC_BRANCH_PREFIX="ultracode/epic-",
        ULTRACODE_TEST_ARTIFACTS=str(tmp_path / "sample-test-artifacts"),
    )


def _eight_x_settings() -> dict:
    """Both hooks fully armed in 8.0.0's command form, the 8.x install fixture's: the all-tools matcher and the
    guard's "onFailure": "block"."""
    install = json.loads(_INSTALL_8X.read_text(encoding="utf-8"))
    command = json.loads(install["files"][".claude/settings.local.json"])["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    assert command.endswith(_GUARD), command
    stop = command[: -len(_GUARD)] + _STOP_HOOK
    return {
        "hooks": {
            "PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": command, "onFailure": "block"}]}],
            "Stop": [{"hooks": [{"type": "command", "command": stop}]}],
        }
    }


def _copy_of_scripts(root: Path) -> Path:
    copy = root / "scripts"
    shutil.copytree(_SCRIPTS, copy, ignore=shutil.ignore_patterns("__pycache__", "tests"))
    return copy


def _launch(fixture, env: dict, script: Path | None = None) -> str:
    """Launch on the fixture repository; the start path the launch recorded."""
    done = fixture.run(env=env, **({"script": script} if script is not None else {}))
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)["launch"]["interpreter"]["start_path"]


def _asserted(fixture, env: dict, script: Path | None = None) -> dict:
    """What --assert-armed prints for the fixture repository, on the Epic branch."""
    ucg_git = _git_helper()
    if ucg_git.git(fixture.repo, "branch", "--show-current").strip() != _EPIC_BRANCH:
        ucg_git.git(fixture.repo, "checkout", "-q", "-b", _EPIC_BRANCH)
    done = fixture.run(env=env, args=("--assert-armed",), kernel_form=True, **({"script": script} if script is not None else {}))
    assert done.returncode in (0, 1), done.stderr
    manifest = json.loads(done.stdout)
    assert done.returncode == (0 if manifest["armed"] else 1)
    return manifest


def _reading_problems(manifest: dict, hook_env: str) -> list[str]:
    """How the assertion's reading differs from hooks read as armed, with the hook environment `hook_env`: `process`
    (asked, and found in the process), `missing` (asked, and found nowhere) or `not-asked`."""
    problems = []
    hooks, env = manifest["checks"]["hooks"], manifest["checks"]["hook_env"]
    if not hooks["ok"] or hooks["command_problems"]:
        problems.append(f"hooks read as not armed: {hooks}")
    if hook_env == "process" and (not env["ok"] or env["sources"] != {name: "process" for name in _HOOK_ENV}):
        problems.append(f"hook environment not read from the process: {env}")
    if hook_env == "missing" and (env["ok"] or env["missing"] != list(_HOOK_ENV)):
        problems.append(f"hook environment not asked: {env}")
    if hook_env == "not-asked" and (not env["ok"] or env["missing"]):
        problems.append(f"hook environment asked: {env}")
    if manifest["armed"] != (hook_env != "missing") or (manifest["armed"] and manifest["reasons"]):
        problems.append(f"armed {manifest['armed']} with reasons {manifest['reasons']}")
    return problems


@pytest.mark.parametrize("case", [*_KERNEL_CASES, *_CONTROLS, _SEEDED])
def test_kernel_form_reads_armed(case, launch_repository, tmp_path):
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    settings_file = fixture.repo / ".claude" / "settings.local.json"
    if case in _KERNEL_CASES:
        folder, root_name = _KERNEL_CASES[case]
        python = fixture.home.parent / folder
        python.mkdir()
        os.symlink(fixture.interpreter, python / fixture.minor)
        env = dict(env, PATH=os.pathsep.join([str(fixture.bin), str(python)]))
        script = _copy_of_scripts(tmp_path / root_name) / "preflight_check.py"
        start = _launch(fixture, env, script)
        assert start == str(python / fixture.minor)
        # The launch armed both hooks in the kernel start form, on the start path it recorded.
        armed = json.loads(settings_file.read_text(encoding="utf-8"))["hooks"]
        commands = [item["command"] for groups in armed.values() for group in groups for item in group["hooks"]]
        assert len(commands) == 2 and all(shlex.split(command)[0] == start for command in commands), commands
        # No hook environment in the process: the kernel form asks none.
        assert _reading_problems(_asserted(fixture, env, script), "not-asked") == []
        return
    with_env = _CONTROLS.get(case, True)
    settings_file.write_text(json.dumps(_eight_x_settings(), indent=2), encoding="utf-8")
    if with_env:
        env = _with_hook_env(env, tmp_path)
    if case == _SEEDED:
        mutant = _copy_of_scripts(tmp_path / "sample-mutant-root") / "preflight_check.py"
        source = mutant.read_text(encoding="utf-8")
        assert source.count(_UV_COMMAND) == 1
        mutant.write_text(source.replace(_UV_COMMAND, _EVERY_COMMAND_FAILS), encoding="utf-8")
        problems = _reading_problems(_asserted(fixture, env, mutant), "process")
        assert any(problem.startswith("hooks read as not armed") for problem in problems), problems
        return
    assert _reading_problems(_asserted(fixture, env), "process" if with_env else "missing") == []


def _quoted(path: str) -> str:
    """A path in single quotes, a single quote inside it written '"'"'."""
    return "'" + path.replace("'", "'\"'\"'") + "'"


def _state_root(fixture) -> Path:
    return Path(json.loads((fixture.repo / ".git" / "ucg" / "pin.json").read_text(encoding="utf-8"))["state_root"])


# Each guard command a pinned repository's settings hold in place of the one the launch armed, from the start path,
# the hook's path and the common dir, and what the assertion says of it.
_MISARMED = {
    "another-start-path": (lambda s, h, c: f"{_quoted('/sample/other python/python3')} -I -S -B {_quoted(h)} {_quoted(c)}", "not the recorded start path"),
    "without-dash-S": (lambda s, h, c: f"{_quoted(s)} -I -B {_quoted(h)} {_quoted(c)}", "not the recorded start path"),
    "a-word-more": (lambda s, h, c: f"{_quoted(s)} -I -S -B {_quoted(h)} {_quoted(c)} sample-word", "hand the hook 3 words"),
    "a-hook-outside-a-skill-root": (lambda s, h, c: f"{_quoted(s)} -I -S -B {_quoted('/sample/folder/' + _GUARD)} {_quoted(c)}", "under a skill root's scripts/hooks/"),
    "another-common-dir": (lambda s, h, c: f"{_quoted(s)} -I -S -B {_quoted(h)} {_quoted('/sample/other/.git')}", "not this repository's common dir"),
    "an-operator": (lambda s, h, c: f"{_quoted(s)} -I -S -B {_quoted(h)} {_quoted(c)}; true", "the shell would read"),
    "quoting-that-does-not-parse": (lambda s, h, c: f"{_quoted(s)} -I -S -B {_quoted(h)} '{c}", "its quoting does not parse"),
    "a-segment-that-holds-no-record": (None, "no segment record of this repository holds a start path"),
}


@pytest.mark.parametrize("case", list(_MISARMED))
def test_misarmed_kernel_form_reads_not_armed(case, launch_repository):
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    start = _launch(fixture, env)
    settings_file = fixture.repo / ".claude" / "settings.local.json"
    settings = json.loads(settings_file.read_text(encoding="utf-8"))
    build, said = _MISARMED[case]
    if build is None:
        root = _state_root(fixture)
        for record in (root / "segments").glob("*/segment.jsonl"):
            record.unlink()
    else:
        guard = settings["hooks"]["PreToolUse"][-1]["hooks"][0]
        guard["command"] = build(start, str(_SCRIPTS / "hooks" / _GUARD), os.path.realpath(fixture.repo / ".git"))
        settings_file.write_text(json.dumps(settings, indent=2), encoding="utf-8")

    manifest = _asserted(fixture, env)

    hooks = manifest["checks"]["hooks"]
    assert not manifest["armed"] and not hooks["ok"], hooks
    assert any(said in problem for problem in hooks["command_problems"]), hooks["command_problems"]
    # Every UCG command is read in the kernel start form, so no hook environment is asked.
    assert manifest["checks"]["hook_env"]["asked"] is False, manifest["checks"]["hook_env"]


def _assigned_settings(tmp_path: Path) -> dict:
    """Both hooks armed in 8.0.0's command form with the values a run injects assigned before `uv run`."""
    values = " ".join(f"{name}={_quoted(value)}" for name, value in _with_hook_env({}, tmp_path).items())
    settings = _eight_x_settings()
    for groups in settings["hooks"].values():
        for item in groups[0]["hooks"]:
            item["command"] = f"{values} {item['command']}"
    return settings


# Hooks in 8.0.0's command form on a pinned repository: the settings, and whether the process carries the hook environment.
_PINNED_EIGHT_X = {
    "eight-x-form-on-a-pinned-repository": (lambda tmp_path: _eight_x_settings(), True),
    "eight-x-form-with-no-hook-environment-on-a-pinned-repository": (lambda tmp_path: _eight_x_settings(), False),
    "eight-x-form-with-its-assignments-on-a-pinned-repository": (_assigned_settings, False),
}


@pytest.mark.parametrize("case", list(_PINNED_EIGHT_X))
def test_eight_x_form_reads_not_armed_on_a_pinned_repository(case, launch_repository, tmp_path):
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    _launch(fixture, env)
    settings, with_env = _PINNED_EIGHT_X[case]
    settings_file = fixture.repo / ".claude" / "settings.local.json"
    settings_file.write_text(json.dumps(settings(tmp_path), indent=2), encoding="utf-8")

    manifest = _asserted(fixture, _with_hook_env(env, tmp_path) if with_env else env)

    hooks, hook_env = manifest["checks"]["hooks"], manifest["checks"]["hook_env"]
    # Both hooks are there, on the all-tools matcher and with "onFailure": "block": each fails for its form alone.
    assert (hooks["guard_present"], hooks["budget_present"], hooks["matcher_all_tools"], hooks["guard_on_failure_block"]) == (True,) * 4, hooks
    assert not hooks["ok"] and len(hooks["command_problems"]) == 2 and hooks["commands_start_scripts"] is False, hooks
    assert (hook_env["asked"], hook_env["ok"], hook_env["missing"]) == (False, True, []), hook_env
    assert not manifest["armed"] and any("kernel start form" in reason for reason in manifest["reasons"]), manifest["reasons"]


def test_assertion_on_a_project_root_in_no_repository(launch_repository, tmp_path):
    fixture = launch_repository
    project = tmp_path / "sample-plain-project"
    (project / ".claude").mkdir(parents=True)
    (project / ".claude" / "settings.local.json").write_text(json.dumps(_eight_x_settings(), indent=2), encoding="utf-8")

    done = fixture.run(env=_with_hook_env(_without_run_values(fixture.env), tmp_path), project_root=project, args=("--assert-armed",))

    assert done.returncode in (0, 1) and "Traceback" not in done.stderr, done.stderr
    hooks = json.loads(done.stdout)["checks"]["hooks"]
    # Read as the baseline reads it, as on any repository with no pin witness.
    assert hooks["ok"] and hooks["kernel_form"] is False, hooks
