"""Shared fixtures of the kernel suite.

The session fixture keeps the suite out of the folder the record resolver owns
under the account home: `.ultracode-goal/repos/`, under which every state root
lies. It works that folder out itself, from the home folder of the OS account
record (never HOME, which a test may point anywhere), takes a snapshot of it
when the session starts and compares it when the session ends. A difference
fails the run and names each changed path. A test that resolves a record path
moves the state root's base with ULTRACODE_STATE_ROOT instead.

Where there is no account record (no account database on the platform, or a
user id it holds no record for), there is no account home and nothing to
compare. This file loads nothing of the kernel's own modules: the comparison
runs the same on any tree. `account_home_guard` hands the same comparison to a test,
which runs it on a stand-in home folder.

A second session fixture keeps the suite out of the folder of UCG's copies in
the git common dir of the checkout the suite runs from, `<common dir>/ucg/`,
where a launch writes pin copy 1 and the pin history. It reads that common
dir from the `.git` above this file as git lays it out, with no git run (a
`.git` folder, or a `.git` file naming the git dir whose `commondir` file
names the common dir), snapshots the folder when the session starts and
compares it when the session ends, the same way. Where `<common dir>/ucg` is a
link, the pin library writes through it, so the snapshot holds the link and
everything below the folder it points to. Outside a checkout there is nothing
to compare. `checkout_guard` hands that comparison to a test.

The shared launch fixture, `launch_repository`, is what a test that needs the
segment launch asks for by name. It builds a repository whose preflight report
holds no blocker but `git_branch` and `git_clean`: UCG's story skills and the
production profile's TEA skills under `.claude/skills/`, TEA's config, a
pytest config, and a baseline committed on `main`. It gives that repository an
environment of its own: an empty home with the state root's base below it, a
folder of uv-managed Pythons that holds none, and a PATH of two folders, the
first holding a stand-in `claude` that prints the highest version preflight
requires, `git` and `uv`, the second `python3.<minor>`, the interpreter the
tests run on. So a launch behaves alike on any host, one with no `claude`
included. It asserts that report before it yields, read in a process of its
own, and its `run` starts preflight's default mode in another. Given a trace
file, `run` starts that mode through a driver instead, in a process of its
own: the driver wraps the record writer's `append` and `replace`, and writes
to the trace file each call it saw, in order, with its path, its record and
the pin-history entry hashes the current segment's record carried when the
call began, then hands preflight's exit code on. The driver loads the
kernel's modules in its own process, never in this one. Asked for the kernel
start form, `run` starts preflight, or the driver, on a repository a launch
pinned as the kernel's start-time self-check accepts there: the start path
the current segment's record holds, then `-I -S -B`, from the top of the
checkout; it reads that start path from the record's JSON lines, through the
state root pin copy 1 names, and on a repository with no such record starts
it as it does otherwise. Asked for a story start (`--assert-armed`) on a
repository that holds pin copy 1, `run` stands in for the guard a session's
call meets first: it starts preflight below a process named `claude` that
writes the call's handoff slot before it, so the story start finds the slot of
its call on any host, with a real `claude` above the suite or with none. Its
`open_run` puts an open run of a session on record on a repository a launch
pinned, by the run record alone, written here as JSON: the Stop hook armed
there books a turn in a run's session only. The fixture makes its baseline
commit through `tests/ucg_git.py` and that start through
`tests/stand_in_claude.py`, each imported inside its body.

Stdlib + pytest only.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import types
from pathlib import Path

import pytest

# The folder under the account home that holds every state root.
OWNED_PARTS = (".ultracode-goal", "repos")


def account_home() -> Path | None:
    """The home folder of the OS account record, or None where there is none."""
    try:
        import pwd
    except ImportError:  # no account record to read on this platform
        return None
    try:
        return Path(pwd.getpwuid(os.getuid()).pw_dir)
    except KeyError:  # a user id the account database holds no record for
        return None


def owned_folder(home: Path) -> Path:
    return Path(home).joinpath(*OWNED_PARTS)


def _entry(path: Path, info: os.stat_result) -> str:
    """What one entry holds, in a form two snapshots compare."""
    if stat.S_ISLNK(info.st_mode):
        return f"link:{os.readlink(path)}"
    if stat.S_ISDIR(info.st_mode):
        return f"dir:{stat.S_IMODE(info.st_mode):o}"
    if stat.S_ISREG(info.st_mode):
        try:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError:
            digest = f"unreadable:{info.st_size}:{info.st_mtime_ns}"
        return f"file:{stat.S_IMODE(info.st_mode):o}:{digest}"
    return f"other:{info.st_mode:o}"


def snapshot(home: Path) -> dict[str, str]:
    """Every entry under the owned folder of `home`, by its path below it ("." for the folder)."""
    return snapshot_folder(owned_folder(home))


def snapshot_folder(folder: Path) -> dict[str, str]:
    """Every entry under `folder`, by its path below it ("." for the folder); empty where it does not exist. Where
    `folder` is a link, "." holds the link and what it points to, and the entries are those below the folder it
    points to: a write through the link changes the snapshot as a write into a folder in its place does."""
    try:
        info = os.lstat(folder)
    except FileNotFoundError:
        return {}
    entries = {".": _entry(folder, info)}
    if stat.S_ISLNK(info.st_mode):
        try:
            info = os.stat(folder)
        except OSError:
            return entries
        entries["."] += " to " + _entry(folder, info)
    if not stat.S_ISDIR(info.st_mode):
        return entries
    for current, dirs, files in os.walk(folder):
        for name in [*dirs, *files]:
            path = Path(current) / name
            try:
                entries[path.relative_to(folder).as_posix()] = _entry(path, os.lstat(path))
            except FileNotFoundError:
                continue
    return entries


def changed(before: dict[str, str], after: dict[str, str]) -> list[str]:
    """The paths added, removed or changed between two snapshots."""
    return sorted(path for path in before.keys() | after.keys() if before.get(path) != after.get(path))


def report(home: Path, before: dict[str, str]) -> str | None:
    """None when the owned folder of `home` is as `before` holds it, else the failure's words."""
    paths = changed(before, snapshot(home))
    if not paths:
        return None
    folder = owned_folder(home)
    names = ", ".join(str(folder if path == "." else folder / path) for path in paths)
    return (
        f"the test run changed {names}, under {folder}, the folder the record resolver owns "
        "under the account home; another session on this machine may have written it. "
        "A test that resolves a record path moves the state root's base with ULTRACODE_STATE_ROOT."
    )


def checkout_common_dir(start: Path) -> Path | None:
    """The git common dir of the checkout that holds `start`, read from the first `.git` at or above it as git lays
    it out, with no git run: a `.git` folder, or a `.git` file whose `gitdir:` line names the git dir; a `commondir`
    file in the git dir names the common dir, relative to it, else the git dir is the common dir. None where no
    `.git` lies at or above `start`, or where it cannot be read."""
    for folder in (start, *start.parents):
        dot_git = folder / ".git"
        try:
            if dot_git.is_dir():
                git_dir = dot_git
            elif dot_git.is_file():
                line = dot_git.read_text(encoding="utf-8").strip()
                if not line.startswith("gitdir:"):
                    return None
                git_dir = folder / line[len("gitdir:"):].strip()
            else:
                continue
            commondir = git_dir / "commondir"
            if commondir.is_file():
                return (git_dir / commondir.read_text(encoding="utf-8").strip()).resolve()
            return git_dir.resolve()
        except (OSError, UnicodeDecodeError):
            return None
    return None


def checkout_folder(common_dir: Path) -> Path:
    """The folder of UCG's copies in the git common dir `common_dir`."""
    return Path(common_dir) / "ucg"


def checkout_report(common_dir: Path, before: dict[str, str]) -> str | None:
    """None when the folder of UCG's copies in `common_dir` is as `before` holds it, else the failure's words."""
    folder = checkout_folder(common_dir)
    paths = changed(before, snapshot_folder(folder))
    if not paths:
        return None
    names = ", ".join(str(folder if path == "." else folder / path) for path in paths)
    return (
        f"the test run changed {names}, under {folder}, the folder of UCG's copies in the git common dir of the "
        "checkout the suite runs from; another session on this machine may have written it. A test that launches "
        "a segment does so in a repository of its own."
    )


@pytest.fixture(scope="session", autouse=True)
def _checkout_common_dir_untouched():
    common_dir = checkout_common_dir(Path(__file__).resolve().parent)
    if common_dir is None:
        yield
        return
    before = snapshot_folder(checkout_folder(common_dir))
    yield
    message = checkout_report(common_dir, before)
    if message is not None:
        pytest.fail(message, pytrace=False)


@pytest.fixture
def checkout_guard():
    """The comparison the checkout's session fixture runs, for a test to run on a repository of its own."""
    return types.SimpleNamespace(
        common_dir=checkout_common_dir,
        folder=checkout_folder,
        snapshot=snapshot_folder,
        report=checkout_report,
    )


@pytest.fixture(scope="session", autouse=True)
def _account_home_untouched():
    home = account_home()
    if home is None:
        yield
        return
    before = snapshot(home)
    yield
    message = report(home, before)
    if message is not None:
        pytest.fail(message, pytrace=False)


@pytest.fixture
def account_home_guard():
    """The comparison the session fixture runs, for a test to run on a stand-in home."""
    return types.SimpleNamespace(
        account_home=account_home,
        owned_folder=owned_folder,
        snapshot=snapshot,
        report=report,
    )


# ---------------------------------------------------------------------------
# The shared launch fixture
# ---------------------------------------------------------------------------

_TESTS = Path(__file__).resolve().parent
_SCRIPTS = _TESTS.parent
_SKILLS = _SCRIPTS.parents[1]
PREFLIGHT = _SCRIPTS / "preflight_check.py"

# The blockers a launch runs beside: the Epic branch to create and the tree to commit.
LAUNCH_BLOCKERS = frozenset({"git_branch", "git_clean"})
# The version the stand-in `claude` prints: the highest of the minimums preflight checks.
STAND_IN_CLAUDE_VERSION = "2.1.295"
# The skills preflight looks for: UCG's story skills, copied from this tree, and the
# TEA skills the production profile delegates to, each a stand-in SKILL.md.
STORY_SKILLS = ("ucg-create-story", "ucg-dev-story")
TEA_SKILLS = (
    "bmad-testarch-framework",
    "bmad-testarch-ci",
    "bmad-testarch-test-design",
    "bmad-testarch-atdd",
    "bmad-testarch-automate",
    "bmad-testarch-test-review",
    "bmad-testarch-nfr",
    "bmad-testarch-trace",
)
# An invented Epic id for preflight's --epic.
_EPIC = "61"
# The kernel start form's options, and the name of a segment's folder.
KERNEL_FLAGS = ("-I", "-S", "-B")
_SEGMENT_FOLDER = re.compile(r"seg-\d{8}T\d{6}Z")
# Preflight's report on a repository, read in a process of its own: `build_report` alone, so
# reading it runs no launch step.
_REPORT = """\
import json
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
import preflight_check

root = Path(sys.argv[2])
report = preflight_check.build_report(
    project_root=root,
    epic=sys.argv[3],
    tea_config=root / "_bmad" / "tea" / "config.yaml",
    impl_artifacts=root / "_bmad-output" / "implementation-artifacts",
    protected_branches=preflight_check.DEFAULT_PROTECTED,
)
print(json.dumps(report))
"""
# Preflight's default mode, run by the script's `main` in a process whose record writer notes each call.
_TRACED = """\
import importlib.util
import json
import sys
from pathlib import Path

script, trace, argv = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:]
sys.path.insert(0, str(script.parent))
from lib import pin_common, record_io, ucg_records

common_dir = ucg_records.find_common_dir(argv[argv.index("--project-root") + 1])
calls = []


def traced(name, original):
    def call(path, record):
        carried = sorted(pin_common.carried_hashes(common_dir))
        calls.append({"call": name, "path": str(path), "record": record, "carried": carried})
        return original(path, record)

    return call


record_io.append = traced("append", record_io.append)
record_io.replace = traced("replace", record_io.replace)
spec = importlib.util.spec_from_file_location("preflight_check", script)
preflight = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preflight)
try:
    code = preflight.main(argv)
finally:
    trace.write_text(json.dumps(calls), encoding="utf-8")
sys.exit(code)
"""


def recorded_start_path(repo: Path) -> str | None:
    """The start path the current segment's record of the repository at `repo`, a main checkout, holds in its latest
    entry that has one; None where pin copy 1 names no state root or no record holds one."""
    try:
        pin = json.loads((repo / ".git" / "ucg" / "pin.json").read_text(encoding="utf-8"))
        segments = Path(pin["state_root"]) / "segments"
        current = max(name for name in os.listdir(segments) if _SEGMENT_FOLDER.fullmatch(name))
        lines = (segments / current / "segment.jsonl").read_text(encoding="utf-8").splitlines()
        entries = [json.loads(line) for line in lines if line.strip()]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    starts = [entry["start_path"] for entry in entries if isinstance(entry, dict) and isinstance(entry.get("start_path"), str)]
    return starts[-1] if starts else None


def _stand_in(path: Path, body: str) -> Path:
    """An executable shell script at `path`."""
    path.write_text("#!/bin/sh\n" + body, encoding="utf-8")
    path.chmod(0o755)
    return path


@pytest.fixture
def launch_repository(tmp_path):
    """The launch fixture (_launch_repository) under `tmp_path`."""
    return _launch_repository(tmp_path / "launch")


@pytest.fixture
def launch_repository_under(tmp_path):
    """A function that sets up the launch fixture (_launch_repository) under the folder of `tmp_path` it names, and
    returns it: every path it holds, the repository, the start path and a skill copied into the repository, lies
    below that folder."""
    return lambda name: _launch_repository(tmp_path / name)


def _launch_repository(base: Path):
    """A repository the segment launch runs on, and the environment it runs in, each under `base`.

    The namespace it returns holds `repo`, `home` (the working folder `run`
    starts preflight in, outside the repository), `state_base` (the state root's
    base, absent until a launch makes it), `bin` and `python` (the two folders
    of PATH), `interpreter` (the real path of the interpreter the tests run
    on, which `python` names `python3.<minor>`), `minor` (that name), `env`, and
    `run(script=..., env=..., cwd=..., project_root=..., args=..., stdin=...,
    trace=..., kernel_form=...)`, which starts preflight's default mode on
    `repo` (or on `project_root`), with `args` after the options it always
    passes, and returns the finished process; with `trace`, through the driver
    that writes the record writer's calls there; with `kernel_form`, once a
    launch pinned `repo`, in the kernel start form, from `repo` unless `cwd`
    names another folder; with `--assert-armed` in `args`, once a launch pinned
    the repository it names, with the handoff slot of its call there. And
    `open_run(session)`, which puts the record of an open run of the session
    `session` in the state root pin copy 1 of `repo` names.
    """
    if str(_TESTS) not in sys.path:
        sys.path.insert(0, str(_TESTS))
    import stand_in_claude
    import ucg_git

    repo = ucg_git.init(base / "repository")
    skills = repo / ".claude" / "skills"
    for skill in STORY_SKILLS:
        shutil.copytree(_SKILLS / skill, skills / skill, ignore=shutil.ignore_patterns("__pycache__"))
    for skill in TEA_SKILLS:
        (skills / skill).mkdir(parents=True)
        (skills / skill / "SKILL.md").write_text(f"---\nname: {skill}\n---\n", encoding="utf-8")
    tea = repo / "_bmad" / "tea"
    tea.mkdir(parents=True)
    (tea / "config.yaml").write_text('test_artifacts: "{project-root}/_bmad-output/test-artifacts"\n', encoding="utf-8")
    (repo / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    ucg_git.commit(repo, "Sample baseline")

    tools = base / "bin"
    tools.mkdir()
    _stand_in(tools / "claude", f"printf '%s\\n' '{STAND_IN_CLAUDE_VERSION} (Claude Code)'\n")
    os.symlink(ucg_git.git_path(), tools / "git")
    uv = shutil.which("uv")
    assert uv, "the launch fixture needs uv on PATH, as the launch does"
    os.symlink(os.path.abspath(uv), tools / "uv")
    python = base / "python"
    python.mkdir()
    interpreter = os.path.realpath(getattr(sys, "_base_executable", sys.executable))
    minor = f"python{sys.version_info[0]}.{sys.version_info[1]}"
    os.symlink(interpreter, python / minor)
    home = base / "home"
    env = ucg_git.kernel_env(
        home,
        {"PATH": os.pathsep.join([str(tools), str(python)]), "UV_PYTHON_INSTALL_DIR": str(base / "uv-pythons")},
    )

    read = subprocess.run(
        [sys.executable, "-c", _REPORT, str(_SCRIPTS), str(repo), _EPIC],
        env=env,
        cwd=home,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert read.returncode == 0, read.stderr
    blockers = {blocker["id"] for blocker in json.loads(read.stdout)["blockers"]}
    assert blockers <= LAUNCH_BLOCKERS, f"the launch fixture's report holds blockers a launch waits on: {sorted(blockers)}"

    def run(
        *,
        script: Path = PREFLIGHT,
        env: dict | None = None,
        cwd: Path | None = None,
        project_root: Path | None = None,
        args: tuple = (),
        stdin=None,
        trace: Path | None = None,
        kernel_form: bool = False,
    ) -> subprocess.CompletedProcess:
        recorded = recorded_start_path(repo) if kernel_form else None
        head = [sys.executable] if recorded is None else [recorded, *KERNEL_FLAGS]
        where = (home if recorded is None else repo) if cwd is None else cwd
        start = [*head, str(script)] if trace is None else [*head, "-c", _TRACED, str(script), str(trace)]
        project = repo if project_root is None else project_root
        argv = [
            *start,
            "--project-root",
            str(project),
            "--epic",
            _EPIC,
            "--tea-config",
            "{project-root}/_bmad/tea/config.yaml",
            "--impl-artifacts",
            "{project-root}/_bmad-output/implementation-artifacts",
            *args,
        ]
        if "--assert-armed" in args and os.path.lexists(project / ".git" / "ucg" / "pin.json"):
            argv = stand_in_claude.handed(base, project, argv, len(head))
        return subprocess.run(
            argv,
            env=fixture.env if env is None else env,
            cwd=where,
            stdin=stdin,
            capture_output=True,
            text=True,
            timeout=180,
        )

    def open_run(session: str) -> None:
        pin = json.loads((repo / ".git" / "ucg" / "pin.json").read_text(encoding="utf-8"))
        named = {"run_id": f"epic-{_EPIC}-20260101T000000Z", "epic": _EPIC, "session_id": session, "checkout": os.path.realpath(repo)}
        # No live process has this pid: the session is told by its id.
        record = {"schema": 1, **named, "pid": 2**31 - 1, "start_time": 1, "written_at": "2026-01-01T00:00:00Z"}
        runs = Path(pin["state_root"]) / "runs"
        runs.mkdir(exist_ok=True)
        (runs / f"{record['run_id']}.json").write_text(json.dumps(record), encoding="utf-8")

    fixture = types.SimpleNamespace(
        repo=repo,
        home=home,
        state_base=Path(env["ULTRACODE_STATE_ROOT"]),
        bin=tools,
        python=python,
        interpreter=interpreter,
        minor=minor,
        env=env,
        run=run,
        open_run=open_run,
    )
    return fixture
