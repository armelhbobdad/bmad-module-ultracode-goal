#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for `rearm.py`, the one recovery command for UCG's armed hooks, typed
by the operator in a terminal as `uv run --no-config <skill-root>/scripts/rearm.py`.

- `test_missing_interpreter_hook_fails_naming_file`: with the recorded start
  path removed, the guard command a launch armed, started through the shell
  as Claude Code starts a hook command, exits non-zero with stderr naming the
  missing file, and its entry keeps the all-tools matcher and
  `"onFailure": "block"`, so Claude Code refuses the call. Its seeded cases,
  a start path left in place, an entry without `"onFailure": "block"` and one
  on a narrower matcher, are each reported. The plain case needs nothing
  `rearm.py` brings: a launch and the guard alone.
- `test_refuses_when_sound`: while the armed hooks start and pass their own
  check, `rearm.py` refuses with exit 1 and leaves the local settings file as
  it was, with hooks armed on plain paths (beside an operator's own
  `PreToolUse` hook) and with hooks armed on quoted paths under folders that
  hold a space; on a repository with no pin witness whose hooks are in
  8.0.0's `uv run` form, it refuses with exit 1 and writes nothing.
- `test_refuses_when_sound_twin`: a copy of the scripts whose `rearm.py` has
  its soundness test taken out rewrites a sound arming, and one whose
  `rearm.py` has its test for a pin witness taken out rewrites the hook
  entries of the repository with no pin witness; the check above fails for
  each, where it holds for the copy as it was.
- `test_sound_refusal_says_sound`: the refusal says the hooks are sound; on a
  repository with no pin witness it says that no 9.0.0 launch has pinned the
  repository, and names the way out: run the launch, and where hook entries
  an 8.x release armed cannot start, remove them by hand outside the session.
- `test_trigger_cases`: with the start path gone, with a start path that
  fails the self-check (a wrapper that starts another interpreter), with a
  guard command not in the kernel start form (8.0.0's), with the hook script
  file a command names gone (the hooks armed from a skill root that is no
  more), and with a start path that cannot be started, a guard command on
  another spelling of the start path, one on another common dir, a second
  guard entry and a record holding no start path, `rearm.py` runs and
  re-arms both hooks and the allow rule in the kernel start form, on the
  recorded start path where that one passes the self-check and on the one
  the chooser finds otherwise, the installed copy's hook scripts named.
- `test_no_config_ignores_python_version`: started as
  `uv run --no-config`, the real uv, `rearm.py` runs on the interpreter PATH
  gives, a `.python-version` beside it or at the top of the checkout, and a
  `uv.toml` there, left unread; without `--no-config` the same file steers
  uv, which never reaches `rearm.py`. The uv version is recorded as
  the junit property `uv_version`.
- `test_refusal_where_it_cannot_read`: typed in a folder in no repository,
  with a state root's base that is no absolute path, or on a pinned repository
  whose local settings file is no JSON, `rearm.py` refuses with exit 1 and its
  own words, no traceback.

Every launch runs on the shared launch fixture, `launch_repository` in
`conftest.py`. `rearm.py` is started in a process of its own, from the top of
the checkout, and the kernel's modules are never loaded in this process.
Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_ROOT = _SCRIPTS.parents[2]
_PREFLIGHT = _SCRIPTS / "preflight_check.py"
_REARM = _SCRIPTS / "rearm.py"
_INSTALL_8X = _ROOT / "test" / "fixtures" / "native-windows" / "install-8x.json"
_GUARD = "guard_pretooluse.py"
_STOP_HOOK = "budget_stop.py"
_FLAGS = ("-I", "-S", "-B")
_TIMEOUT = 180
_SETTINGS = Path(".claude") / "settings.local.json"
# An operator's own hook beside UCG's, which every arming keeps.
_OWN_HOOK = {"matcher": "Write", "hooks": [{"type": "command", "command": "sample-formatter --check"}]}
# The two tests a twin takes out of a copy of rearm.py, each replaced so the code past it runs.
_SOUNDNESS_TEST = "if armed == [expected] and started.returncode == 0:"
_NO_WITNESS_TEST = "if not pin_common.has_pin(common_dir):"
_TAKEN_OUT = "if False:"
_SEGMENT_FOLDER = re.compile(r"seg-\d{8}T\d{6}Z")
# The fixtures of the sound-hooks tests.
_PLAIN = "plain-paths"
_SPACE = "quoted-paths-under-a-folder-with-a-space"
_NO_WITNESS = "no-pin-witness-hooks-in-the-uv-run-form"


def _quoted(path: str) -> str:
    """A path in single quotes, a single quote inside it written '"'"'."""
    return "'" + path.replace("'", "'\"'\"'") + "'"


def _kernel_form(start: str, hook: str, common: str, scripts: Path = _SCRIPTS) -> str:
    """The hook command of the kernel start form, as the launch arms it."""
    return " ".join([_quoted(start), *_FLAGS, _quoted(str(scripts / "hooks" / hook)), _quoted(common)])


def _rule(start: str) -> str:
    """The allow rule of the kernel start form on the start path `start`."""
    return f"Bash({shlex.quote(start)} -I -S -B:*)"


def _eight_x_command(script: str) -> str:
    """8.0.0's command form, as the 8.x install fixture holds it, for the hook `script`."""
    install = json.loads(_INSTALL_8X.read_text(encoding="utf-8"))
    settings = json.loads(install["files"][".claude/settings.local.json"])
    command = settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    assert command.endswith(_GUARD), command
    return command[: -len(_GUARD)] + script


def _armed_by_eight_x() -> dict:
    """A local settings file 8.0.0 armed."""
    return {
        "hooks": {
            "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": _eight_x_command(_GUARD)}]}],
            "Stop": [{"hooks": [{"type": "command", "command": _eight_x_command(_STOP_HOOK)}]}],
        },
        "permissions": {"allow": ["Bash(uv run:*)"]},
    }


def _without_run_values(env: dict) -> dict:
    """`env` without the values a run injects into the hooks, so each hook reads its defaults."""
    return {name: value for name, value in env.items() if not name.startswith("ULTRACODE_") or name == "ULTRACODE_STATE_ROOT"}


def _copy_of_scripts(root: Path) -> Path:
    """A copy of the scripts folder under `root`, a skill root, its tests and caches left out; the copy's folder."""
    copy = root / "scripts"
    shutil.copytree(_SCRIPTS, copy, ignore=shutil.ignore_patterns("__pycache__", "tests"))
    return copy


def _edited(path: Path, old: str, new: str) -> None:
    """The file at `path` with `old`, found there once, replaced by `new`."""
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, f"{path.name} holds {old!r} {text.count(old)} times, not once"
    path.write_text(text.replace(old, new), encoding="utf-8")


def _link(path: Path, target) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    os.symlink(target, path)
    return path


def _script(path: Path, body: str, mode: int = 0o755) -> Path:
    """A shell script at `path`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n" + body, encoding="utf-8")
    path.chmod(mode)
    return path


def _settings_file(fixture) -> Path:
    return fixture.repo / _SETTINGS


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, settings: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")


def _ucg_commands(settings: dict, event: str, hook: str) -> list[str]:
    """The command of each item under `event` that names the hook `hook`, in file order."""
    return [
        item["command"]
        for group in settings.get("hooks", {}).get(event, [])
        for item in group.get("hooks", [])
        if hook in str(item.get("command"))
    ]


def _pin(fixture, script: Path = _PREFLIGHT, env: dict | None = None) -> tuple[str, str]:
    """Launch on the fixture repository: the start path the launch recorded and the repository's common dir."""
    done = fixture.run(script=script, env=env)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)["launch"]["interpreter"]["start_path"], os.path.realpath(fixture.repo / ".git")


def _rearm(fixture, script: Path = _REARM, env: dict | None = None, cwd: Path | None = None) -> subprocess.CompletedProcess:
    """`rearm.py` started from the top of the fixture's checkout (or from `cwd`), as typed in a terminal."""
    return subprocess.run(
        [sys.executable, str(script)],
        cwd=fixture.repo if cwd is None else cwd,
        env=_without_run_values(fixture.env) if env is None else env,
        input="",
        capture_output=True,
        text=True,
        timeout=_TIMEOUT,
    )


def _words(text: str) -> str:
    """`text` with every run of white space one space, so a line break inside a sentence reads as a space."""
    return " ".join(text.split())


def _snapshot(fixture) -> dict[str, tuple]:
    """Every file and folder of the fixture's work tree, of its common dir's own folder for UCG's copies and under
    the state root's base: its inode, its mode and its content's hash, so a file written anew reads as changed even
    where its bytes are the same."""
    entries: dict[str, tuple] = {}
    for root in (fixture.repo, fixture.repo / ".git" / "ucg", fixture.state_base):
        if not os.path.lexists(root):
            continue
        for current, folders, files in os.walk(root):
            if Path(current) == fixture.repo:
                folders[:] = [name for name in folders if name != ".git"]
            for name in [*folders, *files]:
                path = Path(current) / name
                info = os.lstat(path)
                digest = hashlib.sha256(path.read_bytes()).hexdigest() if stat.S_ISREG(info.st_mode) else None
                entries[str(path)] = (info.st_ino, info.st_mode, digest)
    return entries


# ---------------------------------------------------------------------------
# Unchanged: a hook whose interpreter is gone fails, and Claude Code refuses the call
# ---------------------------------------------------------------------------


def _probe_call(fixture) -> dict:
    """A Read call, which the guard lets through when it starts and passes its own check."""
    return {
        "hook_event_name": "PreToolUse",
        "session_id": "sample-session",
        "tool_name": "Read",
        "tool_input": {"file_path": str(fixture.repo / "pytest.ini")},
        "cwd": str(fixture.repo),
    }


def _hook_failure_problems(fixture, start: str) -> list[str]:
    """What the guard's armed entry does other than fail on its missing interpreter in a way Claude Code refuses:
    its entry on the all-tools matcher with `"onFailure": "block"`, its command, started through the shell as
    Claude Code starts a hook command, exiting non-zero with stderr naming the start path."""
    settings = _read(_settings_file(fixture))
    entries = [
        (group, item)
        for group in settings["hooks"].get("PreToolUse", [])
        for item in group.get("hooks", [])
        if _GUARD in str(item.get("command"))
    ]
    if len(entries) != 1:
        return [f"the settings file holds {len(entries)} guard entries, not one"]
    group, item = entries[0]
    problems = []
    if group.get("matcher") != "*":
        problems.append(f"the guard's entry is on the matcher {group.get('matcher')!r}, not the all-tools matcher '*'")
    if item.get("onFailure") != "block":
        problems.append(f"the guard's entry carries onFailure {item.get('onFailure')!r}, not 'block'")
    done = subprocess.run(
        ["/bin/sh", "-c", item["command"]],
        cwd=fixture.repo,
        env=_without_run_values(fixture.env),
        input=json.dumps(_probe_call(fixture)),
        capture_output=True,
        text=True,
        timeout=_TIMEOUT,
    )
    if done.returncode == 0:
        problems.append(f"the guard command exits 0: {done.stdout[:300]!r}")
    if start not in done.stderr:
        problems.append(f"the guard command's stderr does not name the missing file {start}: {done.stderr[-600:]!r}")
    return problems


@pytest.mark.parametrize(
    ("seed", "expect"),
    [
        pytest.param(None, None, id="start-path-removed"),
        pytest.param("start-path-left", "exits 0", id="seeded-start-path-left-in-place"),
        pytest.param("no-on-failure", "onFailure", id="seeded-guard-entry-without-on-failure-block"),
        pytest.param("narrower-matcher", "all-tools matcher", id="seeded-guard-entry-on-a-narrower-matcher"),
    ],
)
def test_missing_interpreter_hook_fails_naming_file(seed, expect, launch_repository):
    fixture = launch_repository
    start, _common = _pin(fixture, env=_without_run_values(fixture.env))
    settings_file = _settings_file(fixture)
    if seed != "start-path-left":
        os.unlink(start)
    if seed in ("no-on-failure", "narrower-matcher"):
        settings = _read(settings_file)
        for group in settings["hooks"]["PreToolUse"]:
            for item in group["hooks"]:
                if _GUARD in item["command"]:
                    if seed == "no-on-failure":
                        del item["onFailure"]
                    else:
                        group["matcher"] = "Bash"
        _write(settings_file, settings)

    problems = _hook_failure_problems(fixture, start)

    if expect is None:
        assert problems == []
    else:
        assert any(expect in problem for problem in problems), problems


# ---------------------------------------------------------------------------
# rearm.py refuses while the hooks are sound, and on a repository with no pin witness
# ---------------------------------------------------------------------------


def _arrange(fixture, tmp_path: Path, case: str, scripts: Path = _SCRIPTS) -> tuple[Path, dict]:
    """The fixture of a refusal case, and the `rearm.py` and environment it is started with: hooks a launch from
    `scripts` armed on plain paths (beside an operator's own hook), on a start path and a skill root under folders
    that hold a space, or 8.0.0's hooks on a repository no launch pinned."""
    env = _without_run_values(fixture.env)
    settings_file = _settings_file(fixture)
    if case == _PLAIN:
        _write(settings_file, {"hooks": {"PreToolUse": [_OWN_HOOK]}})
        _pin(fixture, scripts / "preflight_check.py", env)
        return scripts / "rearm.py", env
    if case == _SPACE:
        python = tmp_path / "sample python folder"
        _link(python / fixture.minor, fixture.interpreter)
        scripts = _copy_of_scripts(tmp_path / "sample skill root")
        env = dict(env, PATH=os.pathsep.join([str(fixture.bin), str(python)]))
        start, common = _pin(fixture, scripts / "preflight_check.py", env)
        # The armed commands hold the space in two paths, quoted, and read as the kernel start form after shell word
        # splitting.
        guard = _ucg_commands(_read(settings_file), "PreToolUse", _GUARD)
        assert " " in start and guard == [_kernel_form(start, _GUARD, common, scripts)], guard
        assert shlex.split(guard[0]) == [start, *_FLAGS, str(scripts / "hooks" / _GUARD), common]
        return scripts / "rearm.py", env
    _write(settings_file, _armed_by_eight_x())
    return scripts / "rearm.py", env


def _refusal_problems(fixture, script: Path, env: dict) -> list[str]:
    """What `script`, started on the fixture, does other than refuse: exit 1, nothing on stdout, no traceback, and
    nothing written in the work tree, the common dir's own folder or the state root's base."""
    before = _snapshot(fixture)
    done = _rearm(fixture, script, env)
    after = _snapshot(fixture)
    problems = []
    if done.returncode != 1:
        problems.append(f"exit {done.returncode}, not 1: {done.stderr[-600:]!r}")
    if done.stdout:
        problems.append(f"printed on stdout {done.stdout[:300]!r}")
    if "Traceback" in done.stderr:
        problems.append(f"an error escaped: {done.stderr[-600:]!r}")
    problems += [f"wrote {path}" for path in sorted(before.keys() | after.keys()) if before.get(path) != after.get(path)]
    return problems


@pytest.mark.parametrize("case", [_PLAIN, _SPACE, _NO_WITNESS])
def test_refuses_when_sound(case, launch_repository, tmp_path):
    fixture = launch_repository
    script, env = _arrange(fixture, tmp_path, case)

    assert _refusal_problems(fixture, script, env) == []


@pytest.mark.parametrize("case", ["soundness-test-removed", "no-witness-test-removed"])
def test_refuses_when_sound_twin(case, launch_repository, tmp_path):
    fixture = launch_repository
    scripts = _copy_of_scripts(tmp_path / "sample-skill-root")
    script, env = _arrange(fixture, tmp_path, _PLAIN if case == "soundness-test-removed" else _NO_WITNESS, scripts)
    assert _refusal_problems(fixture, script, env) == []

    _edited(script, _SOUNDNESS_TEST if case == "soundness-test-removed" else _NO_WITNESS_TEST, _TAKEN_OUT)

    problems = _refusal_problems(fixture, script, env)
    # Past the test it took out, the copy re-arms: it exits 0 and writes the local settings file anew.
    assert any(problem.startswith("exit 0, not 1") for problem in problems), problems
    assert f"wrote {_settings_file(fixture)}" in problems, problems


@pytest.mark.parametrize("case", ["sound-hooks", "no-pin-witness"])
def test_sound_refusal_says_sound(case, launch_repository, tmp_path):
    fixture = launch_repository
    script, env = _arrange(fixture, tmp_path, _PLAIN if case == "sound-hooks" else _NO_WITNESS)

    done = _rearm(fixture, script, env)

    assert done.returncode == 1 and not done.stdout, (done.returncode, done.stdout, done.stderr)
    said = _words(done.stderr)
    assert "UltraCode-Goal: rearm.py refuses" in said, said
    if case == "sound-hooks":
        assert "the hooks are sound" in said, said
        assert "no 9.0.0 launch" not in said, said
    else:
        assert "no 9.0.0 launch has pinned this repository" in said, said
        assert "run the launch" in said, said
        assert "where hook entries an 8.x release armed cannot start" in said, said
        assert "remove them by hand" in said and "outside the session" in said, said
        assert "the hooks are sound" not in said, said


# ---------------------------------------------------------------------------
# rearm.py runs, and re-arms the hooks, where the armed guard cannot start or refuses its start
# ---------------------------------------------------------------------------

# Each case, and the interpreter the re-armed hooks name: the recorded one, which passes the self-check, or the one
# the chooser finds on PATH.
_TRIGGERS = {
    "start-path-gone": "found",
    "self-check-fails-on-the-start-path": "found",
    "hook-command-not-in-the-kernel-start-form": "recorded",
    "hook-script-file-missing": "recorded",
    "start-path-not-executable": "found",
    "start-path-spelled-another-way": "recorded",
    "common-dir-of-another-repository": "recorded",
    "second-guard-entry-beside-it": "recorded",
    "no-recorded-start-path": "found",
}


def _state_root(fixture) -> Path:
    """The state root pin copy 1 names."""
    return Path(_read(fixture.repo / ".git" / "ucg" / "pin.json")["state_root"])


def _drop_start_paths(fixture) -> None:
    """The current segment's record with every start path taken out of its entries."""
    segments = _state_root(fixture) / "segments"
    record = segments / max(name for name in os.listdir(segments) if _SEGMENT_FOLDER.fullmatch(name)) / "segment.jsonl"
    entries = [json.loads(line) for line in record.read_text(encoding="utf-8").splitlines() if line.strip()]
    record.write_text("".join(json.dumps({k: v for k, v in entry.items() if k != "start_path"}) + "\n" for entry in entries), encoding="utf-8")


def _break(fixture, tmp_path: Path, case: str, start: str, common: str) -> None:
    """Break the pinned fixture's hooks as `case` says."""
    settings_file = _settings_file(fixture)
    settings = _read(settings_file)
    guard = next(item for group in settings["hooks"]["PreToolUse"] for item in group["hooks"] if _GUARD in item["command"])
    stop = next(item for group in settings["hooks"]["Stop"] for item in group["hooks"] if _STOP_HOOK in item["command"])
    if case == "start-path-gone":
        os.unlink(start)
    elif case == "self-check-fails-on-the-start-path":
        # A wrapper that starts the same interpreter by its own path: the real path of sys.executable is then not the
        # start path's.
        os.unlink(start)
        _script(Path(start), f'exec {shlex.quote(fixture.interpreter)} "$@"\n')
    elif case == "start-path-not-executable":
        os.unlink(start)
        _script(Path(start), f'exec {shlex.quote(fixture.interpreter)} "$@"\n', mode=0o644)
    elif case == "hook-command-not-in-the-kernel-start-form":
        guard["command"], stop["command"] = _eight_x_command(_GUARD), _eight_x_command(_STOP_HOOK)
    elif case == "hook-script-file-missing":
        # Armed from a skill root that is no more, while the installed copy holds the scripts.
        gone = tmp_path / "sample-old-skill-root" / "scripts"
        assert not os.path.lexists(gone)
        guard["command"], stop["command"] = (_kernel_form(start, hook, common, gone) for hook in (_GUARD, _STOP_HOOK))
    elif case == "start-path-spelled-another-way":
        real = os.path.realpath(start)
        assert real != start
        guard["command"] = _kernel_form(real, _GUARD, common)
    elif case == "common-dir-of-another-repository":
        guard["command"] = _kernel_form(start, _GUARD, str(tmp_path / "sample-other-repository" / ".git"))
    elif case == "second-guard-entry-beside-it":
        settings["hooks"]["PreToolUse"].append({"matcher": "Bash", "hooks": [{"type": "command", "command": _eight_x_command(_GUARD)}]})
    else:
        _drop_start_paths(fixture)
    _write(settings_file, settings)


@pytest.mark.parametrize("case", list(_TRIGGERS))
def test_trigger_cases(case, launch_repository, tmp_path):
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    start, common = _pin(fixture, env=env)
    # A folder ahead of the recorded one on PATH, so the interpreter the chooser finds is not the recorded one.
    found = _link(tmp_path / "sample-found-python" / fixture.minor, fixture.interpreter)
    env = dict(env, PATH=os.pathsep.join([str(fixture.bin), str(found.parent), str(fixture.python)]))
    _break(fixture, tmp_path, case, start, common)

    done = _rearm(fixture, env=env)

    assert done.returncode == 0, done.stderr
    armed = start if _TRIGGERS[case] == "recorded" else str(found)
    settings = _read(_settings_file(fixture))
    # Both hooks, once each, in the kernel start form on that interpreter, the installed copy's scripts named.
    assert _ucg_commands(settings, "PreToolUse", _GUARD) == [_kernel_form(armed, _GUARD, common)]
    assert _ucg_commands(settings, "Stop", _STOP_HOOK) == [_kernel_form(armed, _STOP_HOOK, common)]
    assert [item for group in settings["hooks"]["PreToolUse"] for item in group["hooks"] if _GUARD in item["command"]][0]["onFailure"] == "block"
    # The allow rule of the kernel start form on that interpreter, and no other.
    assert [rule for rule in settings["permissions"]["allow"] if rule.endswith(" -I -S -B:*)")] == [_rule(armed)]
    assert json.loads(done.stdout)["rearmed"]["guard"] == _kernel_form(armed, _GUARD, common)


# ---------------------------------------------------------------------------
# Started as `uv run --no-config`, rearm.py reads no .python-version or uv.toml
# ---------------------------------------------------------------------------


def _uv_env(fixture, tmp_path: Path) -> dict:
    """An environment for the real uv: no uv variable of the caller's and no active environment (the one these
    tests run in would answer every search), PATH and the folder of uv-managed Pythons folders the fixture and the
    test made, no download and no network, the cache in the test's folder."""
    env = {
        name: value
        for name, value in _without_run_values(fixture.env).items()
        if not name.startswith("UV_") and name not in ("VIRTUAL_ENV", "CONDA_PREFIX")
    }
    env.update(
        PATH=os.pathsep.join([str(fixture.bin), str(fixture.python)]),
        UV_PYTHON_INSTALL_DIR=str(tmp_path / "uv-pythons"),
        UV_PYTHON_DOWNLOADS="never",
        UV_OFFLINE="1",
        UV_CACHE_DIR=str(tmp_path / "uv-cache"),
    )
    return env


@pytest.mark.parametrize("case", ["python-version-beside-it", "python-version-at-the-top-of-the-checkout", "uv-toml-at-the-top-of-the-checkout"])
def test_no_config_ignores_python_version(case, launch_repository, tmp_path, record_property):
    fixture = launch_repository
    uv = str(fixture.bin / "uv")
    record_property("uv_version", subprocess.run([uv, "--version"], capture_output=True, text=True, timeout=60).stdout.strip())
    # The installed copy, inside the checkout, as an install lays it out; a repository no launch pinned.
    scripts = _copy_of_scripts(fixture.repo / ".claude" / "skills" / "ultracode-goal")
    log = tmp_path / "steered-python.log"
    steered = _script(tmp_path / "steered-python" / "python3", f"printf 'started\\n' >> {shlex.quote(str(log))}\nexit 1\n")
    if case == "python-version-beside-it":
        (scripts / ".python-version").write_text(f"{steered}\n", encoding="utf-8")
    elif case == "python-version-at-the-top-of-the-checkout":
        (fixture.repo / ".python-version").write_text(f"{steered}\n", encoding="utf-8")
    else:
        (fixture.repo / "uv.toml").write_text('python-preference = "only-managed"\n', encoding="utf-8")
    env = _uv_env(fixture, tmp_path)

    done = subprocess.run([uv, "run", "--no-config", str(scripts / "rearm.py")], cwd=fixture.repo, env=env, input="", capture_output=True, text=True, timeout=_TIMEOUT)

    # rearm.py ran, on the interpreter PATH gives: its own refusal on a repository no launch pinned.
    assert done.returncode == 1, done.stderr
    assert "no 9.0.0 launch has pinned this repository" in _words(done.stderr), done.stderr
    assert not log.exists(), "uv started the interpreter the file names"
    # Without --no-config the same file steers uv, which never reaches rearm.py. Its own cache, so no environment the
    # first run left answers for it.
    env = dict(env, UV_CACHE_DIR=str(tmp_path / "uv-cache-steered"))
    steered_run = subprocess.run([uv, "run", str(scripts / "rearm.py")], cwd=fixture.repo, env=env, input="", capture_output=True, text=True, timeout=_TIMEOUT)
    assert steered_run.returncode not in (0, 1) and "rearm.py refuses" not in steered_run.stderr, steered_run.stderr
    assert log.exists() == (case != "uv-toml-at-the-top-of-the-checkout"), steered_run.stderr


# ---------------------------------------------------------------------------
# Where rearm.py cannot read what it needs, it refuses in its own words
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("case", ["a-folder-in-no-repository", "a-state-root-base-that-is-no-absolute-path", "a-settings-file-that-is-no-json"])
def test_refusal_where_it_cannot_read(case, launch_repository, tmp_path):
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    cwd = fixture.repo
    if case == "a-folder-in-no-repository":
        cwd = tmp_path / "sample-plain-folder"
        cwd.mkdir()
        expect = f"no .git at or above {os.path.realpath(cwd)}"
    elif case == "a-state-root-base-that-is-no-absolute-path":
        env["ULTRACODE_STATE_ROOT"] = "sample-state-root"
        expect = "ULTRACODE_STATE_ROOT is 'sample-state-root', not an absolute path"
    else:
        _pin(fixture, env=env)
        _settings_file(fixture).write_text("{", encoding="utf-8")
        expect = f"UCG cannot arm its hooks in {_settings_file(fixture)}: it is no JSON"

    done = _rearm(fixture, env=env, cwd=cwd)

    assert done.returncode == 1 and not done.stdout, (done.returncode, done.stdout)
    assert "Traceback" not in done.stderr, done.stderr
    said = _words(done.stderr)
    assert f"UltraCode-Goal: rearm.py refuses: {expect}" in said, said
    if case == "a-settings-file-that-is-no-json":
        # The way out names this command, never preflight.
        assert "type rearm.py again" in said and "preflight" not in said, said
