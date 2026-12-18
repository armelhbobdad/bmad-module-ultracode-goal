#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the segment launch's interpreter chooser in `lib/launch_steps.py`,
and for what the first launch does with its choice.

- On a host whose PATH holds no Python inside the tested range and whose uv
  manages one inside it, the launch records the managed one (the real uv).
- A repository holding a copied `.venv`, a `.python-version` and a `uv.toml`
  gets a system interpreter: each search runs from the state root with
  `--system --no-project --no-config` (the real uv, its calls logged by a
  wrapper), while the same files steer a search run from the repository.
- The chooser never returns a virtual environment, an interpreter whose real
  path lies inside the repository, or one found in a folder inside it, and
  never starts one inside it; the repository is the one the project root lies
  in, from a project root below its top too.
- A recorded interpreter whose start path runs a version inside the range is
  kept, and no search runs; one whose start path is gone, answers no version
  inside the range, fails, never answers or lies inside the repository is not.
- A uv that cannot start, or never answers, gives no candidate.
- The start path: the path uv returned when it is named `python3.<minor>`,
  else its sibling of that name with the same real path, else the real path.
- A candidate the account can write: the launch searches again with PATH cut
  to the folders the account cannot write, and records that answer when there
  is one (the real uv).
- With no candidate inside the range the first launch refuses with exit 1 and
  writes nothing; its Twin runs the same assertion on a copy of the scripts
  whose chooser has its range test removed; the refusal names the range and
  the command that installs a Python inside it, typed in a terminal. A folder
  the step made that is not empty at the refusal stays, with what it holds.
  `rearm.py`, on a repository a launch pinned whose recorded start path is
  gone, is held to the same three cases, its Twin re-arming the hooks on the
  interpreter below the range; that Twin runs from a whole skill copy, the
  hooks re-pointed at it, since `rearm.py` refuses to run from a copy other
  than the one UCG's armed hooks name.
- The launch prints the chosen start path, its real path and whether the
  account can write each.

The real uv runs where the criterion's host is one the test builds: PATH and
the folder of uv-managed Pythons are folders the test made, and the uv version
is recorded as the junit property `uv_version`. The unit cases run a stand-in
uv, a shell script that answers each search and logs its calls, and stand-in
interpreters, shell scripts that answer the chooser's probe. Every launch runs
on the shared launch fixture, `launch_repository` in `conftest.py`. The module
is loaded inside each test's body, never at import time; every version,
prefix and name a stand-in answers is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_PREFLIGHT = _SCRIPTS / "preflight_check.py"
# The scripts each caller of the chooser starts; a later caller joins the table.
_CALLERS = {"launch": _PREFLIGHT, "rearm": _SCRIPTS / "rearm.py"}

# The chooser with its range test removed: any version it can read is inside the range.
_RANGE_TEST_REMOVED = (
    ("return match is not None and LOWEST <= (int(match[1]), int(match[2])) < FIRST_UNTESTED", "return match is not None"),
)

# What a stand-in interpreter answers: a version inside the range, one below it and one above it.
_INSIDE = "3.11.9"
_BELOW = "3.10.9"
_ABOVE = "3.16.0"
# The arguments every search opens with.
_SEARCH = ["python", "find", "--system", "--no-project", "--no-config"]


def _launch_steps():
    """The launch steps, loaded inside a test's body."""
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from lib import launch_steps

    return launch_steps


def _records():
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from lib import ucg_records

    return ucg_records


def _git_helper():
    if str(_SCRIPTS / "tests") not in sys.path:
        sys.path.insert(0, str(_SCRIPTS / "tests"))
    import ucg_git

    return ucg_git


def _tested_range() -> tuple[str, str]:
    """The range the shipped scripts' headers carry, and the command that installs the newest minor inside it."""
    header = re.search(r'requires-python = "(>=3\.\d+,<3\.(\d+))"', _PREFLIGHT.read_text(encoding="utf-8"))
    assert header, "preflight_check.py carries no tested range"
    return header[1], f"uv python install 3.{int(header[2]) - 1}"


def _interpreter() -> str:
    """The real path of the interpreter these tests run on."""
    return os.path.realpath(getattr(sys, "_base_executable", sys.executable))


def _minor() -> str:
    """The name that interpreter's start path takes."""
    return f"python{sys.version_info[0]}.{sys.version_info[1]}"


def _real_uv() -> str:
    found = shutil.which("uv")
    assert found, "this case runs the real uv, which must be on PATH"
    return os.path.abspath(found)


def _uv_version(uv: str) -> str:
    done = subprocess.run([uv, "--version"], capture_output=True, text=True, timeout=60)
    return done.stdout.strip()


# ---------------------------------------------------------------------------
# Stand-ins
# ---------------------------------------------------------------------------


def _script(path: Path, body: str, mode: int = 0o755) -> Path:
    """A shell script at `path`, using shell builtins only, so it runs with PATH cut to nothing."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n" + body, encoding="utf-8")
    path.chmod(mode)
    return path


def _stand_in_python(path: Path, version: str, *, prefix: str = "/opt/sample-python", mode: int = 0o755) -> Path:
    """A stand-in interpreter: whatever it is asked, it answers the chooser's probe with `version`, a base."""
    answer = json.dumps({"version": version, "prefix": prefix, "base_prefix": prefix})
    return _script(path, f"printf '%s\\n' '{answer}'\n", mode)


def _log_call(log: Path) -> str:
    """The line that logs a call: its working folder, then each argument, one per line, closed by `---`."""
    return f"{{ pwd -P; for word in \"$@\"; do printf '%s\\n' \"$word\"; done; printf -- '---\\n'; }} >> '{log}'\n"


def _stand_in_uv(path: Path, system_answer, default_answer, log: Path) -> Path:
    """A stand-in uv: it answers a search for system interpreters only with `system_answer`, any other with
    `default_answer` (None: uv's own "no interpreter found", exit 2), and logs each call."""

    def answer(found) -> str:
        if found is None:
            return "printf 'error: No interpreter found\\n' >&2; exit 2"
        return f"printf '%s\\n' '{found}'; exit 0"

    return _script(
        path,
        _log_call(log)
        + 'case " $* " in\n'
        + f"  *' only-system '*) {answer(system_answer)} ;;\n"
        + f"  *) {answer(default_answer)} ;;\n"
        + "esac\n",
    )


def _calls(log: Path) -> list[tuple[str, list[str]]]:
    """Each logged call: its working folder and its arguments."""
    if not log.exists():
        return []
    calls = []
    for block in log.read_text(encoding="utf-8").split("---\n"):
        lines = block.splitlines()
        if lines:
            calls.append((lines[0], lines[1:]))
    return calls


def _link(path: Path, target) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    os.symlink(target, path)
    return path


def _unit_host(tmp_path: Path, monkeypatch) -> tuple[Path, Path]:
    """A repository and a state root for a unit case, and PATH set to the folder of the stand-in uv."""
    repo = _git_helper().init(tmp_path / "repository")
    state = tmp_path / "state-root"
    state.mkdir()
    monkeypatch.setenv("PATH", str(tmp_path / "tools"))
    return repo, state


def _launch(done: subprocess.CompletedProcess) -> dict:
    """What a launch that ran printed under its key."""
    assert done.returncode == 0, f"exit {done.returncode}\n{done.stdout}{done.stderr}"
    return json.loads(done.stdout)["launch"]


# ---------------------------------------------------------------------------
# A host whose system interpreters are all outside the range
# ---------------------------------------------------------------------------


def _managed_install(folder: Path, fixture, uv: str) -> Path:
    """A folder of uv-managed Pythons holding one install, named as uv names the interpreter these tests run on,
    whose `bin/python3.<minor>` leads to it; that path."""
    listed = subprocess.run(
        [uv, "python", "list", "--only-installed", "--no-config", "--python-preference", "only-system", "--output-format", "json"],
        env=dict(fixture.env, PATH=str(fixture.python), UV_PYTHON_INSTALL_DIR=str(folder)),
        cwd=fixture.home,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert listed.returncode == 0, listed.stderr
    keys = {entry["key"] for entry in json.loads(listed.stdout)}
    assert len(keys) == 1, f"uv listed {sorted(keys)} for one interpreter"
    return _link(folder / keys.pop() / "bin" / fixture.minor, fixture.interpreter)


def test_out_of_range_host_gets_in_range(launch_repository, tmp_path, record_property):
    fixture = launch_repository
    uv = _real_uv()
    record_property("uv_version", _uv_version(uv))
    managed = _managed_install(tmp_path / "managed-pythons", fixture, uv)
    # PATH holds no Python at all: every system interpreter the search sees is outside the range.
    host = dict(fixture.env, PATH=str(fixture.bin), UV_PYTHON_INSTALL_DIR=str(tmp_path / "managed-pythons"))
    assert not [name for name in os.listdir(fixture.bin) if name.startswith("python")]

    chosen = _launch(fixture.run(env=host))["interpreter"]

    assert chosen == {"start_path": str(managed), "real_path": fixture.interpreter, "version": platform.python_version()}


# ---------------------------------------------------------------------------
# Project files never steer the search
# ---------------------------------------------------------------------------


def test_project_files_do_not_steer(launch_repository, tmp_path, record_property):
    fixture = launch_repository
    records = _records()
    uv = _real_uv()
    record_property("uv_version", _uv_version(uv))
    repo = fixture.repo
    # A virtual environment made elsewhere and copied in, a .python-version naming its interpreter, and a
    # uv.toml that would refuse every system interpreter.
    made = tmp_path / "made-venv"
    subprocess.run([fixture.interpreter, "-m", "venv", "--without-pip", str(made)], check=True, capture_output=True, timeout=120)
    shutil.copytree(made, repo / ".venv", symlinks=True)
    (repo / ".python-version").write_text(f"{repo / '.venv' / 'bin' / 'python'}\n", encoding="utf-8")
    (repo / "uv.toml").write_text('python-preference = "only-managed"\n', encoding="utf-8")
    # These files steer a search run from the repository that reads them.
    steered = subprocess.run([uv, "python", "find"], cwd=repo, env=fixture.env, capture_output=True, text=True, timeout=120)
    assert steered.returncode == 0, steered.stderr
    found = os.path.join(repo, steered.stdout.strip())
    assert os.path.commonpath([found, str(repo)]) == str(repo), f"uv run from the repository found {found}"
    # Every call the launch makes to uv is logged, then handed to the real uv.
    log = tmp_path / "uv-calls.log"
    (fixture.bin / "uv").unlink()
    _script(fixture.bin / "uv", _log_call(log) + f"exec '{uv}' \"$@\"\n")

    chosen = _launch(fixture.run())["interpreter"]

    # A system interpreter: the one on PATH, outside the repository.
    assert chosen["start_path"] == str(fixture.python / fixture.minor)
    assert chosen["real_path"] == fixture.interpreter
    for path in (chosen["start_path"], chosen["real_path"]):
        assert os.path.commonpath([path, str(repo)]) != str(repo)
    # Each search ran from the state root, with no project and no configuration.
    state = fixture.state_base / "repos" / records.repo_key(records.find_common_dir(repo))
    tested, _ = _tested_range()
    calls = _calls(log)
    assert calls, "the launch never started uv"
    assert calls[0][1] == [*_SEARCH, "--python-preference", "only-system", tested]
    for folder, words in calls:
        assert folder == os.path.realpath(state)
        assert words[: len(_SEARCH)] == _SEARCH and words[-1] == tested


# ---------------------------------------------------------------------------
# No virtual environment, nothing inside the repository
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("candidate", ["virtual-environment", "real-path-inside-the-repository", "found-inside-the-repository"])
def test_refuses_venv_and_in_repo(candidate, tmp_path, monkeypatch):
    steps = _launch_steps()
    repo, state = _unit_host(tmp_path, monkeypatch)
    interpreter, minor = _interpreter(), _minor()
    if candidate == "virtual-environment":
        venv = tmp_path / "outside-venv"
        subprocess.run([interpreter, "-m", "venv", "--without-pip", str(venv)], check=True, capture_output=True, timeout=120)
        refused = venv / "bin" / minor
    elif candidate == "real-path-inside-the-repository":
        # Found outside the repository, it leads into it; it logs each start.
        answer = json.dumps({"version": _INSIDE, "prefix": "/opt/sample-python", "base_prefix": "/opt/sample-python"})
        inside = _script(repo / "tools" / minor, _log_call(tmp_path / "started.log") + f"printf '%s\\n' '{answer}'\n")
        refused = _link(tmp_path / "linked-python" / minor, inside)
    else:
        refused = _link(repo / "tools" / minor, interpreter)
    accepted = _link(tmp_path / "machine-python" / minor, interpreter)
    log = tmp_path / "uv-calls.log"

    # Refused by the first search, the candidate gives way to the second search's answer.
    _stand_in_uv(tmp_path / "tools" / "uv", refused, accepted, log)
    assert steps.choose_interpreter(repo, state)["start_path"] == str(accepted)
    # The only answer, it gives no candidate.
    _stand_in_uv(tmp_path / "tools" / "uv", refused, refused, log)
    with pytest.raises(steps.NoInterpreter):
        steps.choose_interpreter(repo, state)
    # An interpreter inside the repository is refused before it is started.
    assert not (tmp_path / "started.log").exists()


def test_repository_is_the_one_the_project_root_lies_in(launch_repository, tmp_path):
    fixture = launch_repository
    below_top = fixture.repo / "sample-package"
    # A project root the check finds ready but for the branch and the tree, so the launch runs there.
    shutil.copytree(fixture.repo / ".claude", below_top / ".claude")
    shutil.copytree(fixture.repo / "_bmad", below_top / "_bmad")
    shutil.copy(fixture.repo / "pytest.ini", below_top / "pytest.ini")
    inside = _stand_in_python(fixture.repo / "tools" / "python3.11", _INSIDE)
    log = tmp_path / "uv-calls.log"
    (fixture.bin / "uv").unlink()
    _stand_in_uv(fixture.bin / "uv", inside, inside, log)

    done = fixture.run(env=dict(fixture.env, PATH=str(fixture.bin)), project_root=below_top)

    # Outside the project root but inside its repository, the only answer gives no candidate.
    assert done.returncode == 1, done.stdout
    assert _calls(log), "the stand-in uv was never asked: the refusal is not the chooser's"


# ---------------------------------------------------------------------------
# A recorded interpreter
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "recorded",
    [
        "start-path-runs-inside-the-range",
        "start-path-gone",
        "version-below-the-range",
        "start-path-runs-no-python",
        "start-path-answers-no-object",
        "start-path-fails",
        "start-path-never-answers",
        "start-path-inside-the-repository",
    ],
)
def test_keeps_recorded(recorded, tmp_path, monkeypatch):
    steps = _launch_steps()
    repo, state = _unit_host(tmp_path, monkeypatch)
    interpreter, minor = _interpreter(), _minor()
    start = tmp_path / "recorded-python" / minor
    inside = json.dumps({"version": _INSIDE, "prefix": "/opt/sample-python", "base_prefix": "/opt/sample-python"})
    if recorded == "start-path-runs-inside-the-range":
        _link(start, interpreter)
    elif recorded == "version-below-the-range":
        _stand_in_python(start, _BELOW)
    elif recorded == "start-path-runs-no-python":
        _script(start, "printf 'sample-tool 1.0\\n'\n")
    elif recorded == "start-path-answers-no-object":
        _script(start, f"printf '%s\\n' '{json.dumps([_INSIDE])}'\n")
    elif recorded == "start-path-fails":
        _script(start, f"printf '%s\\n' '{inside}'; exit 1\n")
    elif recorded == "start-path-never-answers":
        monkeypatch.setattr(steps, "_TIMEOUT", 1)
        _script(start, "while :; do :; done\n")
    elif recorded == "start-path-inside-the-repository":
        start = _link(repo / "tools" / minor, interpreter)
    searched = _link(tmp_path / "searched-python" / minor, interpreter)
    log = tmp_path / "uv-calls.log"
    _stand_in_uv(tmp_path / "tools" / "uv", searched, searched, log)
    record = {"start_path": str(start), "real_path": str(start), "version": _INSIDE}

    chosen = steps.choose_interpreter(repo, state, record)

    if recorded == "start-path-runs-inside-the-range":
        assert chosen == {"start_path": str(start), "real_path": interpreter, "version": platform.python_version()}
        assert _calls(log) == [], "a kept interpreter needs no search"
    else:
        assert chosen["start_path"] == str(searched)
        assert _calls(log)


@pytest.mark.parametrize("uv", ["uv-cannot-start", "uv-never-answers"])
def test_search_that_cannot_run_gives_no_candidate(uv, tmp_path, monkeypatch):
    steps = _launch_steps()
    repo, state = _unit_host(tmp_path, monkeypatch)
    if uv == "uv-cannot-start":
        _script(tmp_path / "tools" / "uv", "exit 0\n")
        (tmp_path / "tools" / "uv").write_text("#!/nonexistent/sample-shell\n", encoding="utf-8")
    else:
        monkeypatch.setattr(steps, "_TIMEOUT", 1)
        _script(tmp_path / "tools" / "uv", "while :; do :; done\n")

    with pytest.raises(steps.NoInterpreter):
        steps.choose_interpreter(repo, state)


# ---------------------------------------------------------------------------
# The start path's form
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("form", ["named-for-the-minor", "sibling-of-that-name", "real-path"])
def test_start_path_form(form, tmp_path, monkeypatch):
    steps = _launch_steps()
    repo, state = _unit_host(tmp_path, monkeypatch)
    interpreter, minor = _interpreter(), _minor()
    folder = tmp_path / "found-python"
    if form == "named-for-the-minor":
        found = expected = _link(folder / minor, interpreter)
    else:
        found = _link(folder / "python3", interpreter)
        if form == "sibling-of-that-name":
            expected = _link(folder / minor, interpreter)
        else:
            # A sibling of that name that leads elsewhere is not the start path.
            _stand_in_python(tmp_path / "elsewhere" / minor, _INSIDE)
            _link(folder / minor, tmp_path / "elsewhere" / minor)
            expected = Path(interpreter)
    _stand_in_uv(tmp_path / "tools" / "uv", found, None, tmp_path / "uv-calls.log")

    chosen = steps.choose_interpreter(repo, state)

    assert chosen["start_path"] == str(expected)
    assert os.path.isabs(chosen["start_path"])
    assert os.path.realpath(chosen["start_path"]) == chosen["real_path"] == interpreter


# ---------------------------------------------------------------------------
# A candidate the account can write
# ---------------------------------------------------------------------------


def _stand_in_uv_by_path(path: Path, answers: list[tuple[Path, Path]], last: Path, log: Path) -> Path:
    """A stand-in uv that logs the PATH of each call, one line each, and answers a search with the interpreter of
    the first pair in `answers` whose folder that PATH holds, else with `last`."""
    lines = [f"printf '%s\\n' \"$PATH\" >> '{log}'\n", 'case ":$PATH:" in\n']
    lines += [f"  *':{folder}:'*) printf '%s\\n' '{found}'; exit 0 ;;\n" for folder, found in answers]
    lines += [f"  *) printf '%s\\n' '{last}'; exit 0 ;;\n", "esac\n"]
    return _script(path, "".join(lines))


# Each case: the folders on PATH after the stand-in uv's, as (name, writable, the mode of the interpreter in it).
_CUT_CASES = {
    # The first answer is a file the account can write, in a folder it cannot.
    "writable-file-in-an-unwritable-folder": (("first-answer", False, 0o755), ("unwritable-python", False, 0o555)),
    # Two folders the account can write, each with an interpreter inside the range, and one it cannot.
    "two-writable-folders-before-an-unwritable-one": (
        ("first-answer", True, 0o755),
        ("second-writable-python", True, 0o755),
        ("unwritable-python", False, 0o555),
    ),
}


@pytest.mark.parametrize("case", list(_CUT_CASES))
def test_second_search_runs_on_the_unwritable_folders_alone(case, tmp_path, monkeypatch):
    """A first answer the account can write, the file or its folder, starts a second search with PATH cut to the
    folders the account cannot write, and that search's answer is the one taken."""
    steps = _launch_steps()
    repo, state = _unit_host(tmp_path, monkeypatch)
    folders = []
    for name, _writable, mode in _CUT_CASES[case]:
        folder = tmp_path / name
        _stand_in_python(folder / "python3.11", _INSIDE, mode=mode)
        folders.append(folder)
    log = tmp_path / "uv-paths.log"
    # The first answer goes to the search on the whole PATH, the one holding the stand-in uv's own folder; each
    # writable folder after it answers with its own interpreter while PATH holds it; the last folder answers the rest.
    first, *between, last = folders
    answers = [(tmp_path / "tools", first / "python3.11"), *((folder, folder / "python3.11") for folder in between)]
    _stand_in_uv_by_path(tmp_path / "tools" / "uv", answers, last / "python3.11", log)
    monkeypatch.setenv("PATH", os.pathsep.join(str(folder) for folder in [tmp_path / "tools", *folders]))
    for folder, (_name, writable, _mode) in zip(folders, _CUT_CASES[case]):
        if not writable:
            folder.chmod(0o555)
    try:
        chosen = steps.choose_interpreter(repo, state)
    finally:
        for folder in folders:
            folder.chmod(0o755)

    paths = log.read_text(encoding="utf-8").splitlines()
    unwritable = [str(folder) for folder, (_name, writable, _mode) in zip(folders, _CUT_CASES[case]) if not writable]
    assert len(paths) == 2, paths
    assert paths[1] == os.pathsep.join(unwritable), "the second search's PATH holds a folder the account can write"
    assert chosen["start_path"] == str(last / "python3.11")


@pytest.mark.parametrize("unwritable", ["candidate-in-an-unwritable-folder", "no-unwritable-candidate"])
def test_prefers_unwritable_candidate(unwritable, launch_repository, tmp_path, record_property):
    fixture = launch_repository
    record_property("uv_version", _uv_version(_real_uv()))
    folders = [fixture.bin, fixture.python]
    locked = tmp_path / "unwritable-python"
    if unwritable == "candidate-in-an-unwritable-folder":
        _link(locked / fixture.minor, fixture.interpreter)
        locked.chmod(0o555)
        folders.append(locked)
        expected = locked / fixture.minor
    else:
        expected = fixture.python / fixture.minor
    try:
        assert os.access(fixture.python, os.W_OK)
        done = fixture.run(env=dict(fixture.env, PATH=os.pathsep.join(str(folder) for folder in folders)))
    finally:
        if locked.exists():
            locked.chmod(0o755)

    assert _launch(done)["interpreter"]["start_path"] == str(expected)


# ---------------------------------------------------------------------------
# No candidate inside the range
# ---------------------------------------------------------------------------


def _assert_refuses_and_writes_nothing(fixture, tmp_path: Path, script: Path) -> None:
    """The first launch, its search answering only an interpreter below the range for system interpreters and
    one above it for uv's default preference, or with no uv on PATH, refuses with exit 1 and writes nothing: no
    state root, no folder of the common dir's, no file in the work tree. The state root's base absent before
    stays absent; present and empty, it stays empty."""
    common_dir = _records().find_common_dir(fixture.repo)
    below = _stand_in_python(tmp_path / "older-python" / "python3.10", _BELOW)
    above = _stand_in_python(tmp_path / "newer-python" / "python3.16", _ABOVE)
    log = tmp_path / "uv-calls.log"
    (fixture.bin / "uv").unlink()
    _stand_in_uv(fixture.bin / "uv", below, above, log)
    host = dict(fixture.env, PATH=str(fixture.bin))
    for case in ("base-absent", "base-present", "no-uv-on-path"):
        if case == "base-present":
            fixture.state_base.mkdir()
        elif case == "no-uv-on-path":
            fixture.state_base.rmdir()
            (fixture.bin / "uv").unlink()
        done = fixture.run(script=script, env=host)
        assert done.returncode == 1, f"the launch did not refuse ({case}): exit {done.returncode}\n{done.stderr}"
        if case == "base-present":
            assert sorted(os.listdir(fixture.state_base)) == [], f"the refusal left a folder in {fixture.state_base}"
        else:
            assert not os.path.lexists(fixture.state_base), f"the refusal left {fixture.state_base}"
        assert not os.path.lexists(common_dir / "ucg")
        assert _git_helper().git(fixture.repo, "status", "--porcelain", "--ignored") == ""
    assert _calls(log), "the stand-in uv was never asked: the refusal is not the chooser's"


def _without_run_values(env: dict) -> dict:
    """`env` without the values a run injects into the hooks, so each hook reads its defaults."""
    return {name: value for name, value in env.items() if not name.startswith("ULTRACODE_") or name == "ULTRACODE_STATE_ROOT"}


def _start_rearm(fixture, script: Path, env: dict) -> subprocess.CompletedProcess:
    """`script`, a rearm.py, started from the top of the fixture's checkout, as typed in a terminal: a
    pseudo-terminal as its stdin, the only place it reads its word from, and the word it shows typed there, so it
    runs on past the word to the chooser."""
    argv = [sys.executable, str(script)]
    master, slave = os.openpty()
    try:
        process = subprocess.Popen(argv, cwd=fixture.repo, env=env, stdin=slave, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    finally:
        os.close(slave)
    try:
        os.write(master, b"rearm\n")
        stdout, stderr = process.communicate(timeout=180)
    except BaseException:
        process.kill()
        process.wait()
        raise
    finally:
        os.close(master)
    return subprocess.CompletedProcess(argv, process.returncode, stdout, stderr)


def _pinned_with_start_path_gone(fixture) -> None:
    """The fixture repository pinned by a launch (the real uv), the start path it recorded removed."""
    os.unlink(_launch(fixture.run(env=_without_run_values(fixture.env)))["interpreter"]["start_path"])


def _tree(fixture) -> dict[str, tuple]:
    """Every file and folder of the fixture's work tree, of its common dir's own folder for UCG's copies and under
    the state root's base, with its inode, mode and bytes."""
    entries: dict[str, tuple] = {}
    for root in (fixture.repo, fixture.repo / ".git" / "ucg", fixture.state_base):
        for current, folders, files in os.walk(root):
            if Path(current) == fixture.repo:
                folders[:] = [name for name in folders if name != ".git"]
            for name in [*folders, *files]:
                path = Path(current) / name
                info = os.lstat(path)
                entries[str(path)] = (info.st_ino, info.st_mode, path.read_bytes() if os.path.isfile(path) else None)
    return entries


def _hooks_pointed_at(fixture, root: Path) -> None:
    """UCG's hook commands in the fixture's local settings file re-pointed from this skill root's hook scripts to
    those of the skill copy at `root`, as a launch from that copy would have armed them."""
    settings = fixture.repo / ".claude" / "settings.local.json"
    text = settings.read_text(encoding="utf-8")
    ours = str(_SCRIPTS / "hooks") + "/"
    assert ours in text, "the launch armed no hook from this skill root"
    settings.write_text(text.replace(ours, str(root / "scripts" / "hooks") + "/"), encoding="utf-8")


def _assert_rearm_refuses_and_writes_nothing(fixture, tmp_path: Path, script: Path) -> None:
    """`script`, a rearm.py, on a repository a launch pinned whose recorded start path is gone, its search answering
    only an interpreter below the range for system interpreters and one above it for uv's default preference, or
    with no uv on PATH, refuses with exit 1 and writes nothing: the work tree, the common dir's own folder for UCG's
    copies and the state root's base stay as they were. A `script` of another skill copy has the hooks the launch
    armed re-pointed at that copy first."""
    _pinned_with_start_path_gone(fixture)
    if script.parent != _SCRIPTS:
        _hooks_pointed_at(fixture, script.parent.parent)
    below = _stand_in_python(tmp_path / "older-python" / "python3.10", _BELOW)
    above = _stand_in_python(tmp_path / "newer-python" / "python3.16", _ABOVE)
    log = tmp_path / "uv-calls.log"
    (fixture.bin / "uv").unlink()
    _stand_in_uv(fixture.bin / "uv", below, above, log)
    host = dict(_without_run_values(fixture.env), PATH=str(fixture.bin))
    for case in ("out-of-range-answers", "no-uv-on-path"):
        if case == "no-uv-on-path":
            (fixture.bin / "uv").unlink()
        before = _tree(fixture)
        done = _start_rearm(fixture, script, host)
        assert done.returncode == 1, f"rearm.py did not refuse ({case}): exit {done.returncode}\n{done.stderr}"
        assert _tree(fixture) == before, f"the refusal wrote in the repository or the state root ({case})"
    assert _calls(log), "the stand-in uv was never asked: the refusal is not the chooser's"


@pytest.mark.parametrize("caller", list(_CALLERS))
def test_no_candidate_refuses(caller, launch_repository, tmp_path):
    if caller == "rearm":
        _assert_rearm_refuses_and_writes_nothing(launch_repository, tmp_path, _CALLERS[caller])
        return
    _assert_refuses_and_writes_nothing(launch_repository, tmp_path, _CALLERS[caller])


def _skill_copy(root: Path, mutations: tuple[tuple[str, str], ...], script: Path) -> Path:
    """A whole copy of the skill's scripts, under `root/scripts`, with each anchor of lib/launch_steps.py replaced;
    the copy's `script`."""
    shutil.copytree(_SCRIPTS, root / "scripts", ignore=shutil.ignore_patterns("__pycache__", "tests"))
    chooser = root / "scripts" / "lib" / "launch_steps.py"
    source = chooser.read_text(encoding="utf-8")
    for anchor, replacement in mutations:
        assert source.count(anchor) == 1, f"{anchor!r} is not one place of lib/launch_steps.py"
        source = source.replace(anchor, replacement)
    chooser.write_text(source, encoding="utf-8")
    return root / "scripts" / script.name


def _chooser_copy(root: Path, mutations: tuple[tuple[str, str], ...], script: Path = _PREFLIGHT) -> Path:
    """A copy of `script` (preflight_check.py unless said) and of lib/ with each anchor of lib/launch_steps.py
    replaced; the copy's `script`."""
    root.mkdir(parents=True)
    shutil.copy(script, root / script.name)
    shutil.copytree(_SCRIPTS / "lib", root / "lib", ignore=shutil.ignore_patterns("__pycache__"))
    chooser = root / "lib" / "launch_steps.py"
    source = chooser.read_text(encoding="utf-8")
    for anchor, replacement in mutations:
        assert source.count(anchor) == 1, f"{anchor!r} is not one place of lib/launch_steps.py"
        source = source.replace(anchor, replacement)
    chooser.write_text(source, encoding="utf-8")
    return root / script.name


@pytest.mark.parametrize("caller", list(_CALLERS))
def test_no_candidate_refusal_twin(caller, launch_repository, tmp_path):
    fixture = launch_repository
    if caller == "rearm":
        # The refusal's own assertion fails on the copy, which re-armed the hooks on the interpreter below the range.
        # rearm.py runs only from the skill copy the armed hooks name, so the copy is a whole one, the hooks its own.
        copy = _skill_copy(tmp_path / "copy", _RANGE_TEST_REMOVED, _CALLERS[caller])
        with pytest.raises(AssertionError, match="did not refuse"):
            _assert_rearm_refuses_and_writes_nothing(fixture, tmp_path / "refusal", copy)
        settings = json.loads((fixture.repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
        guard = [
            item["command"]
            for group in settings["hooks"]["PreToolUse"]
            for item in group["hooks"]
            if "guard_pretooluse.py" in item["command"]
        ]
        assert [shlex.split(command)[0] for command in guard] == [str(tmp_path / "refusal" / "older-python" / "python3.10")]
        return
    assert _CALLERS[caller] == _PREFLIGHT
    copy = _chooser_copy(tmp_path / "copy", _RANGE_TEST_REMOVED, _CALLERS[caller])

    # The refusal's own assertion fails on the copy.
    with pytest.raises(AssertionError, match="did not refuse"):
        _assert_refuses_and_writes_nothing(fixture, tmp_path / "refusal", copy)
    # The copy recorded the interpreter below the range, at a first launch once more: the one above pinned the
    # repository, so its witnesses go first.
    shutil.rmtree(_records().find_common_dir(fixture.repo) / "ucg")
    shutil.rmtree(fixture.state_base)
    done = fixture.run(script=copy, env=dict(fixture.env, PATH=str(fixture.bin)))
    assert _launch(done)["interpreter"]["version"] == _BELOW


@pytest.mark.parametrize("caller", list(_CALLERS))
def test_no_candidate_names_install(caller, launch_repository, tmp_path):
    fixture = launch_repository
    if caller == "rearm":
        _pinned_with_start_path_gone(fixture)
    below = _stand_in_python(tmp_path / "older-python" / "python3.10", _BELOW)
    (fixture.bin / "uv").unlink()
    _stand_in_uv(fixture.bin / "uv", below, below, tmp_path / "uv-calls.log")

    if caller == "rearm":
        done = _start_rearm(fixture, _CALLERS[caller], dict(_without_run_values(fixture.env), PATH=str(fixture.bin)))
    else:
        done = fixture.run(script=_CALLERS[caller], env=dict(fixture.env, PATH=str(fixture.bin)))

    assert done.returncode == 1, done.stdout
    tested, install = _tested_range()
    assert tested in done.stderr
    assert install in done.stderr
    assert "typed in a terminal" in done.stderr
    # The refusal's own words, not an error escaping the script.
    assert "Traceback" not in done.stderr
    if caller == "rearm":
        # Its way out names the command typed again, not the launch.
        assert "rearm.py refuses" in done.stderr and "type rearm.py again" in done.stderr, done.stderr
        assert "preflight" not in done.stderr, done.stderr


def test_refusal_keeps_a_folder_it_made_that_is_not_empty(tmp_path, monkeypatch):
    steps, records = _launch_steps(), _records()
    repo = _git_helper().init(tmp_path / "repository")
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "state-root-base"))
    common_dir = records.find_common_dir(repo)
    root = records.state_root(common_dir)

    def refuse(repository, state_root, recorded=None):
        # Something writes beside the state root while the step runs.
        (Path(state_root).parent / "written-meanwhile").write_text("sample\n", encoding="utf-8")
        raise steps.NoInterpreter("sample refusal")

    monkeypatch.setattr(steps, "choose_interpreter", refuse)
    with pytest.raises(steps.NoInterpreter):
        steps.interpreter_and_tool_paths(repo, common_dir)

    # The state root, empty, is gone; the folder above it, not empty, stays with what it holds.
    assert not os.path.lexists(root)
    assert sorted(os.listdir(root.parent)) == ["written-meanwhile"]


# ---------------------------------------------------------------------------
# What the launch prints of its choice
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("place", "can_write"),
    [
        pytest.param("link-in-a-writable-folder", {"start_path": True, "real_path": False}, id="link-in-a-writable-folder"),
        pytest.param("read-only-file-in-an-unwritable-folder", {"start_path": False, "real_path": False}, id="read-only-file-in-an-unwritable-folder"),
        pytest.param("writable-file-in-an-unwritable-folder", {"start_path": True, "real_path": True}, id="writable-file-in-an-unwritable-folder"),
    ],
)
def test_prints_choice_and_writability(place, can_write, launch_repository, tmp_path):
    fixture = launch_repository
    locked = tmp_path / "unwritable-python"
    real = _stand_in_python(locked / "python3.11", _INSIDE, mode=0o755 if place.startswith("writable") else 0o555)
    start = _link(tmp_path / "writable-python" / "python3.11", real) if place.startswith("link") else real
    (fixture.bin / "uv").unlink()
    _stand_in_uv(fixture.bin / "uv", start, None, tmp_path / "uv-calls.log")
    locked.chmod(0o555)
    try:
        launch = _launch(fixture.run(env=dict(fixture.env, PATH=str(fixture.bin))))
    finally:
        locked.chmod(0o755)

    assert launch["interpreter"] == {"start_path": str(start), "real_path": str(real), "version": _INSIDE}
    assert launch["account_can_write"] == can_write
