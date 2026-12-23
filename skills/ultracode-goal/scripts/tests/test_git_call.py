#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for lib/git_call.py, the one entry point of every kernel git call, and
for the guard's copy of it.

`git_call(args, cwd, write)` starts git by an absolute path. On a repository
whose segment launch pinned it, the repository of the process's working
folder, that is the `git` path the current segment's record holds in its
latest entry that has one, whatever PATH holds first; elsewhere it is the path
resolved once per process among the absolute folders of PATH, never the
current folder. It drops
every `GIT_*` variable it inherits and sets `GIT_TERMINAL_PROMPT=0`. A read also
runs with no repository hook, no file-system monitor, no replace ref, no grafts
file, no commit-graph file, no optional lock, no external diff, no textconv program and no signature check; a write
keeps the repository's hooks. The guard imports nothing of UCG's, so it holds
the module's code between two fence lines, and every kernel script, `lib/`
module and hook reaches git through one of the two.

The module, the resolver and the scripts are loaded inside each test's body,
never at import time, the scripts folder first on `sys.path` for the `lib`
package the module imports; each test runs in its own temporary folder, so no
call made in the test process reads the records of the checkout the suite
runs in. The two source scans (no git subprocess outside the
entry point, every call site a read) and the parity check stand in this file.
The first counts the entry point's own lookup, `git_path()`, as git, and both
read a name a file imports under another name as the name it stands for;
each case whose id starts with `seeded` runs one of them on a copy of the
kernel built at test time with one violation in it, and the check must report
it.

Every repository here is a real one made in a temporary folder. Plain git runs
through the tests' shared helper, with no global or system configuration; a kernel git call drops those settings
with every other `GIT_*` variable, so HOME and XDG_CONFIG_HOME point at empty
folders while it runs. Every key, path and message is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import ast
import collections
import hashlib
import importlib.util
import itertools
import json
import os
import posixpath
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_GIT_CALL_FILE = _SCRIPTS / "lib" / "git_call.py"
_RECORDS_FILE = _SCRIPTS / "lib" / "ucg_records.py"
_GUARD_FILE = _SCRIPTS / "hooks" / "guard_pretooluse.py"

# The two lines that fence the code the guard copies from lib/git_call.py.
_FENCE_BEGIN = "# --- git_call copy begin"
_FENCE_END = "# --- git_call copy end"

# The kernel files whose git calls moved onto the entry point, each of which
# must hold at least one call site of it.
_MOVED = (
    "claim_check.py",
    "drive_epic.py",
    "gate_trail.py",
    "link_worktree_deps.py",
    "preflight_check.py",
    "lib/mem_common.py",
    "hooks/guard_pretooluse.py",
)

# Each kernel git write, as (file, function): the call sites that pass `write`
# true. A kernel script that adds a git write adds its site here.
_WRITE_SITES: frozenset[tuple[str, str]] = frozenset(
    {
        ("gate_worktree.py", "add_worktree"),
        ("gate_worktree.py", "remove_worktree"),
        ("remediation_commit.py", "_commit"),
        ("run_launch.py", "_create"),
        ("run_launch.py", "_switch"),
        ("run_launch.py", "_move_submodules"),
    }
)

# The only `GIT_*` variables a read hands git.
_READ_VARIABLES = {
    "GIT_TERMINAL_PROMPT": "0",
    "GIT_OPTIONAL_LOCKS": "0",
    "GIT_NO_REPLACE_OBJECTS": "1",
    "GIT_GRAFT_FILE": "/dev/null/none",
}

_MARKER = "planted-git-ran"
_COUNTER = itertools.count()


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def _isolated(monkeypatch, tmp_path):
    """No inherited `GIT_*` variable, a home holding no git configuration, and the test's own folder as the
    working folder."""
    for name in [name for name in os.environ if name.startswith("GIT_")]:
        monkeypatch.delenv(name)
    home = tmp_path / "home"
    xdg = tmp_path / "xdg"
    home.mkdir()
    xdg.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg))
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "state-base"))
    monkeypatch.chdir(tmp_path)


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(f"{name}_{next(_COUNTER)}", path)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


def _git_call():
    """A fresh copy of the module, so it resolves git again in this test; the scripts folder goes first on
    `sys.path`, for the `lib` package the module imports."""
    if sys.path[:1] != [str(_SCRIPTS)]:
        sys.path.insert(0, str(_SCRIPTS))
    return _load(_GIT_CALL_FILE, "git_call_under_test")


def _ucg_git():
    """The tests' shared git helper, loaded inside the test that needs it."""
    if str(_SCRIPTS / "tests") not in sys.path:
        sys.path.insert(0, str(_SCRIPTS / "tests"))
    import ucg_git

    return ucg_git


def _plain(cwd: Path, *args: str, extra: dict | None = None, input: str | None = None) -> subprocess.CompletedProcess:
    """Plain git, as a user's shell would start it, through the shared helper."""
    return _ucg_git().run(cwd, *args, extra=extra, input=input if input is not None else "")


def _ok(cwd: Path, *args: str, input: str | None = None) -> str:
    proc = _plain(cwd, *args, input=input)
    assert proc.returncode == 0, (args, proc.stderr)
    return proc.stdout


def _repo(path: Path, *subjects: str) -> Path:
    """A repository at `path` with one commit of `a.txt` per subject."""
    path.mkdir(parents=True)
    _ok(path, "init", "-q", "-b", "main")
    _ok(path, "config", "user.name", "Sample Author")
    _ok(path, "config", "user.email", "sample@example.invalid")
    _ok(path, "config", "commit.gpgsign", "false")
    for number, subject in enumerate(subjects, start=1):
        (path / "a.txt").write_text(f"line {number}\n", encoding="utf-8")
        _ok(path, "add", "a.txt")
        _ok(path, "commit", "-q", "-m", subject)
    return path


def _program(folder: Path, name: str, canary: Path, body: str = "") -> Path:
    """An executable that notes each start in `canary`, then runs `body`."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(f"#!/bin/sh\necho ran >> {shlex.quote(str(canary))}\n{body}exit 0\n", encoding="utf-8")
    path.chmod(0o755)
    return path


def _real_git_folder() -> str:
    return os.path.dirname(_ucg_git().git_path())


def _ran(canary: Path) -> bool:
    """Whether the program behind `canary` started since the last look."""
    started = canary.exists()
    if started:
        canary.unlink()
    return started


# ---------------------------------------------------------------------------
# The environment a call hands git
# ---------------------------------------------------------------------------


def _recording_git(folder: Path, log: Path) -> Path:
    """A `git` that notes its arguments and environment in `log`, then runs the real git."""
    folder.mkdir(parents=True)
    recorder = folder / "record.py"
    recorder.write_text(
        "import json, os, sys\n"
        "with open(sys.argv[1], 'a', encoding='utf-8') as out:\n"
        "    out.write(json.dumps({'argv': sys.argv[2:], 'env': dict(os.environ)}) + '\\n')\n",
        encoding="utf-8",
    )
    real = os.path.join(_real_git_folder(), "git")
    wrapper = folder / "git"
    wrapper.write_text(
        "#!/bin/sh\n"
        f"{shlex.quote(sys.executable)} -I {shlex.quote(str(recorder))} {shlex.quote(str(log))} \"$@\"\n"
        f"exec {shlex.quote(real)} \"$@\"\n",
        encoding="utf-8",
    )
    wrapper.chmod(0o755)
    return wrapper


def test_strips_git_env(tmp_path, monkeypatch):
    work = _repo(tmp_path / "work", "work tree commit")
    other = _repo(tmp_path / "other", "other repository commit")
    log = tmp_path / "calls.jsonl"
    wrapper = _recording_git(tmp_path / "recorder", log)
    steering = {
        "GIT_DIR": str(other / ".git"),
        "GIT_WORK_TREE": str(other),
        "GIT_INDEX_FILE": str(other / ".git" / "index"),
        "GIT_CONFIG_PARAMETERS": "'core.hookspath'='/nowhere'",
        "GIT_TERMINAL_PROMPT": "1",
        "GIT_OPTIONAL_LOCKS": "1",
        "GIT_SAMPLE_SETTING": "on",
    }
    # Control: the same variables steer plain git to the other repository.
    assert os.path.realpath(_plain(work, "rev-parse", "--show-toplevel", extra=steering).stdout.strip()) == os.path.realpath(other)

    for name, value in steering.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("PATH", f"{wrapper.parent}{os.pathsep}{os.environ['PATH']}")
    gc = _git_call()
    assert gc.git_path() == str(wrapper)
    top = gc.git_call(["git", "rev-parse", "--show-toplevel"], cwd=work, write=False, text=True)
    subject = gc.git_call(["git", "log", "-1", "--format=%s"], cwd=work, write=False, text=True)

    assert top.returncode == 0, top.stderr
    assert os.path.realpath(top.stdout.strip()) == os.path.realpath(work)
    assert subject.stdout.strip() == "work tree commit"
    calls = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    assert len(calls) == 2
    for call in calls:
        git_variables = {name: value for name, value in call["env"].items() if name.startswith("GIT_")}
        assert git_variables == _READ_VARIABLES
        # Only the GIT_* variables go: the home folders stay as they were.
        assert call["env"]["HOME"] == os.environ["HOME"]
        assert call["env"]["XDG_CONFIG_HOME"] == os.environ["XDG_CONFIG_HOME"]


_STDIN_DRIVER = """\
import importlib.util, os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(sys.argv[1]))))
spec = importlib.util.spec_from_file_location("git_call_reading", sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
fed = module.git_call(["git", "hash-object", "--stdin"], cwd=sys.argv[2], write=False, input="sample fed text\\n", text=True)
unfed = module.git_call(["git", "hash-object", "--stdin"], cwd=sys.argv[2], write=False, text=True)
print(fed.stdout.strip(), unfed.stdout.strip())
"""


def test_a_call_with_no_input_reads_no_stdin(tmp_path):
    """A call given no input reads the null device, never its process's own
    stdin; one given input reads that."""
    driver = tmp_path / "stdin_driver.py"
    driver.write_text(_STDIN_DRIVER, encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, "-I", str(driver), str(_GIT_CALL_FILE), str(tmp_path)],
        input="sample text on the process's stdin\n",
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    fed, unfed = proc.stdout.split()
    assert fed == _ok(tmp_path, "hash-object", "--stdin", input="sample fed text\n").strip()
    assert unfed == _ok(tmp_path, "hash-object", "--stdin", input="").strip()


@pytest.mark.parametrize(
    "args",
    [
        pytest.param([], id="no-word"),
        pytest.param(["status"], id="a-subcommand-alone"),
        pytest.param(["/usr/bin/git", "status"], id="git-named-by-a-path"),
        pytest.param(["sh", "-c", "git status"], id="a-shell-running-git"),
    ],
)
def test_an_argv_not_led_by_git_is_refused(tmp_path, args):
    gc = _git_call()
    with pytest.raises(ValueError):
        gc.git_call(args, cwd=tmp_path, write=False)


# ---------------------------------------------------------------------------
# Where git is found
# ---------------------------------------------------------------------------

_RESOLVE_DRIVER = """\
import importlib.util, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(sys.argv[1]))))
spec = importlib.util.spec_from_file_location("git_call_resolving", sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
here = os.getcwd()
result = {}


def call():
    proc = module.git_call(["git", "rev-parse", "--is-inside-work-tree"], cwd=here, write=False, text=True)
    return proc.stdout + proc.stderr


try:
    result["first"] = module.git_path()
    result["first_out"] = call()
    # A git planted in an absolute folder now first on PATH: a second
    # resolution would find it.
    os.environ["PATH"] = sys.argv[2] + os.pathsep + os.environ["PATH"]
    result["second"] = module.git_path()
    result["second_out"] = call()
except OSError as error:
    result["error"] = type(error).__name__ + ": " + str(error)
    try:
        call()
    except OSError as again:
        result["call_error"] = type(again).__name__
print(json.dumps(result))
"""


def _plant(folder: Path, canary: Path) -> Path:
    return _program(folder, "git", canary, f"echo {_MARKER}\n")


def _resolve_in_a_process(tmp_path: Path, module: Path, path_of: str) -> tuple[dict, Path, list[str], bool]:
    """Run `module`'s resolution in a process whose current folder is a
    repository holding a planted `git`; PATH as `path_of` builds it."""
    work = _repo(tmp_path / "work", "first commit")
    canary = tmp_path / "planted-ran"
    planted = [_plant(work, canary), _plant(work / "planted", canary), _plant(tmp_path / "late", canary)]
    entries = {
        "work": str(work),
        "real": _real_git_folder(),
        "absent": str(tmp_path / "absent"),
    }
    driver = tmp_path / "resolve_driver.py"
    driver.write_text(_RESOLVE_DRIVER, encoding="utf-8")
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    env["PATH"] = path_of.format(**entries, sep=os.pathsep)
    proc = subprocess.run(
        [sys.executable, "-I", str(driver), str(module), str(tmp_path / "late")],
        cwd=work,
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout), canary, [os.path.realpath(path) for path in planted], _ran(canary)


# Each PATH form, built from the folder of the real git (`real`), the working
# folder (`work`) and a folder that does not exist (`absent`).
_PATH_FORMS = [
    pytest.param("{real}", id="working-folder-not-on-path"),
    pytest.param("{sep}{real}", id="leading-empty-entry"),
    pytest.param("{absent}{sep}{sep}{real}", id="empty-entry-in-the-middle"),
    pytest.param(".{sep}{real}", id="dot-entry"),
    pytest.param("planted{sep}{real}", id="relative-first-entry-naming-a-subfolder"),
    pytest.param("{work}{sep}{real}", id="absolute-entry-naming-the-working-folder"),
]


@pytest.mark.parametrize("path_of", [*_PATH_FORMS, pytest.param(".{sep}{sep}planted", id="no-absolute-folder-holds-git")])
def test_first_launch_resolves_once(tmp_path, path_of):
    result, _, planted, planted_ran = _resolve_in_a_process(tmp_path, _GIT_CALL_FILE, path_of)
    assert not planted_ran, "a planted git ran"
    if "{real}" not in path_of:
        # Only the current folder and a folder below it hold a git: none is found.
        assert result.get("error", "").startswith("FileNotFoundError"), result
        assert result.get("call_error") == "FileNotFoundError", result
        return
    assert "error" not in result, result
    first = result["first"]
    assert os.path.isabs(first), first
    assert os.path.realpath(first) not in planted
    assert result["first_out"].strip() == "true"
    assert _MARKER not in result["first_out"]
    # Once per process: the git planted first on PATH after the first call is never found.
    assert result["second"] == first
    assert result["second_out"].strip() == "true"
    assert _MARKER not in result["second_out"]


# ---------------------------------------------------------------------------
# What a read runs
# ---------------------------------------------------------------------------


def _hook(repo: Path, name: str, canary: Path) -> None:
    _program(repo / ".git" / "hooks", name, canary)


def _stat_dirty(path: Path, seconds_ago: int) -> None:
    """Change the file's times and not its content, so a diff refreshes the index."""
    when = path.stat().st_mtime - seconds_ago
    os.utime(path, (when, when))


def test_read_neutralises_hooks_and_replace(tmp_path):
    repo = _repo(tmp_path / "repo", "original subject", "later subject")
    gc = _git_call()
    first = _ok(repo, "rev-parse", "HEAD~1").strip()
    forged = _ok(repo, "commit-tree", _ok(repo, "rev-parse", "HEAD^{tree}").strip(), "-m", "replacement subject").strip()
    _ok(repo, "replace", first, forged)

    # A replace ref: plain git reads the replacement, a read the original.
    assert _ok(repo, "log", "-1", "--format=%s", first).strip() == "replacement subject"
    for args in (["log", "-1", "--format=%s", first], ["cat-file", "-p", first]):
        out = gc.git_call(["git", *args], cwd=repo, write=False, text=True).stdout
        assert "original subject" in out and "replacement subject" not in out, args

    # A repository hook: plain `git diff` refreshes a stat-dirty index entry
    # and so runs post-index-change; a read runs no hook.
    index_hook = tmp_path / "index-hook-ran"
    _hook(repo, "post-index-change", index_hook)
    _stat_dirty(repo / "a.txt", 3600)
    assert gc.git_call(["git", "diff", "--quiet"], cwd=repo, write=False).returncode == 0
    assert not _ran(index_hook), "a read ran the repository's post-index-change hook"
    _stat_dirty(repo / "a.txt", 7200)
    _plain(repo, "diff", "--quiet")
    assert _ran(index_hook), "control: plain git diff runs the hook"

    # A file-system monitor hook: plain `git status` runs it, a read does not.
    monitor = tmp_path / "monitor-ran"
    _ok(repo, "config", "core.fsmonitor", str(_program(tmp_path / "programs", "monitor", monitor)))
    status = gc.git_call(["git", "status", "--porcelain"], cwd=repo, write=False, text=True)
    assert status.returncode == 0, status.stderr
    assert not _ran(monitor), "a read status ran the core.fsmonitor hook"
    assert not _ran(index_hook), "a read status ran the repository's post-index-change hook"
    _plain(repo, "status", "--porcelain")
    assert _ran(monitor), "control: plain git status runs the core.fsmonitor hook"


def test_a_read_ignores_a_grafts_file(tmp_path):
    """The file gives a commit other parents than its own: plain git follows it, a read does not, and prints no word of it."""
    repo = _repo(tmp_path / "repo", "first subject", "second subject", "third subject")
    first, second, third = _ok(repo, "rev-list", "--reverse", "HEAD").split()
    grafts = repo / ".git" / "info" / "grafts"
    grafts.parent.mkdir(exist_ok=True)
    grafts.write_text(f"{third} {first}\n", encoding="utf-8")
    gc = _git_call()

    ancestor = ["merge-base", "--is-ancestor", second, third]
    assert _ok(repo, "rev-list", "HEAD").split() == [third, first] and _plain(repo, *ancestor).returncode == 1
    listed = gc.git_call(["git", "rev-list", "HEAD"], cwd=repo, write=False, text=True)
    assert (listed.stdout.split(), listed.stderr) == ([third, second, first], "")
    asked = gc.git_call(["git", *ancestor], cwd=repo, write=False, text=True)
    assert (asked.returncode, asked.stderr) == (0, "")


def _with_a_forged_parent(repo: Path, child: str, parent: str) -> None:
    """The commit-graph file of `repo` gives the commit `child` the one parent `parent`. Plain git believes it of a commit
    it comes to from another, and reads the one it is given from its object."""
    _ok(repo, "-c", "commitGraph.generationVersion=1", "commit-graph", "write", "--stdin-commits", input=f"{child}\n{parent}\n")
    path = repo / ".git" / "objects" / "info" / "commit-graph"
    data = bytearray(path.read_bytes())
    # After eight bytes, of which the seventh counts the chunks, the name of each and its place in the file. OIDL is the ids
    # in order. CDAT has 36 bytes for each: the tree, the places of two parents, then the level above 34 bits of the date.
    places = {bytes(data[at : at + 4]): int.from_bytes(data[at + 4 : at + 12], "big") for at in range(8, 8 + 12 * data[6], 12)}
    ids, rows = places[b"OIDL"], places[b"CDAT"]
    of_child, of_parent = ((data.index(bytes.fromhex(commit), ids) - ids) // 20 for commit in (child, parent))
    row, above = rows + 36 * of_child, rows + 36 * of_parent
    level = (int.from_bytes(data[above + 28 : above + 36], "big") >> 34) + 1
    date = int.from_bytes(data[row + 28 : row + 36], "big") & ((1 << 34) - 1)
    no_second = 0x70000000
    data[row + 20 : row + 36] = b"".join((of_parent.to_bytes(4, "big"), no_second.to_bytes(4, "big"), (level << 34 | date).to_bytes(8, "big")))
    data[-20:] = hashlib.sha1(data[:-20]).digest()
    path.chmod(0o644)
    path.write_bytes(data)


def test_a_read_ignores_a_commit_graph_file(tmp_path):
    """The file gives a commit another parent than its own: plain git follows it, a read does not."""
    repo = _repo(tmp_path / "repo", "first subject", "second subject", "third subject", "fourth subject")
    first, second, third, fourth = _ok(repo, "rev-list", "--reverse", "HEAD").split()
    _with_a_forged_parent(repo, third, first)
    gc = _git_call()

    ancestor = ["merge-base", "--is-ancestor", second, fourth]
    assert _ok(repo, "rev-list", "HEAD").split() == [fourth, third, first] and _plain(repo, *ancestor).returncode == 1
    listed = gc.git_call(["git", "rev-list", "HEAD"], cwd=repo, write=False, text=True)
    assert (listed.stdout.split(), listed.stderr) == ([fourth, third, second, first], "")
    asked = gc.git_call(["git", *ancestor], cwd=repo, write=False, text=True)
    assert (asked.returncode, asked.stderr) == (0, "")


def _diff_repo(tmp_path: Path) -> tuple[Path, Path, Path]:
    """A repository whose `*.txt` paths name a diff driver with a textconv
    program, and whose `diff.external` names another program."""
    repo = _repo(tmp_path / "repo", "first", "second")
    external, textconv = tmp_path / "external-ran", tmp_path / "textconv-ran"
    programs = tmp_path / "programs"
    (repo / ".gitattributes").write_text("*.txt diff=sample\n", encoding="utf-8")
    _ok(repo, "config", "diff.external", str(_program(programs, "external", external)))
    _ok(repo, "config", "diff.sample.textconv", str(_program(programs, "textconv", textconv, 'cat "$1"\n')))
    return repo, external, textconv


# Each patch a read prints: (its arguments, the program plain git starts for it).
_PATCHES = [
    pytest.param(["diff", "HEAD~1", "HEAD", "--", "a.txt"], "external", id="diff"),
    pytest.param(["log", "-p", "-1", "HEAD", "--", "a.txt"], "textconv", id="log-with-a-patch"),
    pytest.param(["show", "HEAD", "--", "a.txt"], "textconv", id="show"),
]


@pytest.mark.parametrize(("args", "plain_starts"), _PATCHES)
def test_diff_runs_no_external(tmp_path, args, plain_starts):
    repo, external, textconv = _diff_repo(tmp_path)
    gc = _git_call()
    proc = gc.git_call(["git", *args], cwd=repo, write=False, text=True)
    assert proc.returncode == 0, proc.stderr
    assert "+line 2" in proc.stdout, "the read prints the patch itself"
    assert not _ran(external), "a read started the diff.external program"
    assert not _ran(textconv), "a read started the textconv program"

    # Controls on the same repository.
    _ok(repo, *args)
    assert _ran(external if plain_starts == "external" else textconv), f"plain git starts the {plain_starts} program"
    if args[0] == "diff":
        assert not _ran(textconv)
        _ok(repo, "diff", "--no-ext-diff", *args[1:])
        assert _ran(textconv), "plain git with --no-ext-diff alone starts the textconv program"
        assert not _ran(external)


def _signed_commit(repo: Path) -> str:
    """A commit that carries a signature header, written as an object."""
    body = _ok(repo, "cat-file", "commit", "HEAD")
    head, _, message = body.partition("\n\n")
    signature = "gpgsig -----BEGIN PGP SIGNATURE-----\n \n iQEzBAABCAAdFiEEinvented\n -----END PGP SIGNATURE-----"
    return _ok(repo, "hash-object", "-t", "commit", "-w", "--stdin", input=f"{head}\n{signature}\n\n{message}").strip()


@pytest.mark.parametrize(
    "args",
    [
        pytest.param(["log", "-1"], id="log"),
        pytest.param(["log", "-1", "--format=%h"], id="log-with-a-format"),
        pytest.param(["show"], id="show"),
    ],
)
def test_log_show_run_no_gpg(tmp_path, args):
    repo = _repo(tmp_path / "repo", "first")
    signed = _signed_commit(repo)
    gpg = tmp_path / "gpg-ran"
    _ok(repo, "config", "gpg.program", str(_program(tmp_path / "programs", "gpg", gpg)))
    _ok(repo, "config", "log.showSignature", "true")
    gc = _git_call()
    proc = gc.git_call(["git", *args, signed], cwd=repo, write=False, text=True)
    assert proc.returncode == 0, proc.stderr
    assert signed[:7] in proc.stdout or "first" in proc.stdout
    assert not _ran(gpg), "a read started the gpg program"
    _ok(repo, *args, signed)
    assert _ran(gpg), "control: plain git starts the gpg program"


# ---------------------------------------------------------------------------
# What a write keeps
# ---------------------------------------------------------------------------


def test_writes_keep_hooks(tmp_path, monkeypatch):
    work = _repo(tmp_path / "work", "first")
    other = _repo(tmp_path / "other", "other first")
    hook_ran = tmp_path / "pre-commit-ran"
    _hook(work, "pre-commit", hook_ran)
    monkeypatch.setenv("GIT_DIR", str(other / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(other))
    gc = _git_call()

    (work / "b.txt").write_text("sample work\n", encoding="utf-8")
    _ok(work, "add", "b.txt")
    proc = gc.git_call(["git", "-c", "commit.gpgsign=false", "commit", "-q", "-m", "sample write"], cwd=work, write=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert _ran(hook_ran), "a write did not run the repository's pre-commit hook"
    assert _ok(work, "log", "-1", "--format=%s").strip() == "sample write"
    assert _ok(other, "log", "-1", "--format=%s").strip() == "other first"

    # The same commit marked as a read runs no hook.
    (work / "c.txt").write_text("more sample work\n", encoding="utf-8")
    _ok(work, "add", "c.txt")
    proc = gc.git_call(["git", "-c", "commit.gpgsign=false", "commit", "-q", "-m", "marked as a read"], cwd=work, write=False, text=True)
    assert proc.returncode == 0, proc.stderr
    assert not _ran(hook_ran), "a commit marked as a read ran the pre-commit hook"


# ---------------------------------------------------------------------------
# No copy of the git configuration
# ---------------------------------------------------------------------------

_CONFIG_NAMES = frozenset({"config", "config.worktree", ".gitconfig", "gitconfig"})


def _config_copies(base: Path, configs: list[Path]) -> list[str]:
    """Each file under `base` that holds the bytes of a git configuration file
    or carries the name of one."""
    contents = {path.read_bytes() for path in configs if path.is_file()}
    found = []
    for path in sorted(base.rglob("*")):
        if path.is_file() and (path.name in _CONFIG_NAMES or path.read_bytes() in contents):
            found.append(path.relative_to(base).as_posix())
    return found


def _copies_the_configuration(repo: Path, root: Path) -> None:
    (root / "saved").mkdir()
    shutil.copyfile(repo / ".git" / "config", root / "saved" / "config")


def _copies_it_under_another_name(repo: Path, root: Path) -> None:
    shutil.copyfile(repo / ".git" / "config", root / "settings-of-the-run.txt")


def _saves_its_listing(repo: Path, root: Path) -> None:
    (root / ".gitconfig").write_text(_ok(repo, "config", "--list"), encoding="utf-8")


@pytest.mark.parametrize(
    "stand_in",
    [
        pytest.param(None, id="reads-and-a-write"),
        pytest.param(_copies_the_configuration, id="seeded-helper-copies-the-repository-configuration"),
        pytest.param(_copies_it_under_another_name, id="seeded-helper-copies-it-under-another-name"),
        pytest.param(_saves_its_listing, id="seeded-helper-saves-its-listing-as-a-gitconfig"),
    ],
)
def test_no_config_copy(tmp_path, stand_in):
    records = _load(_RECORDS_FILE, "ucg_records_under_test")
    repo = _repo(tmp_path / "repo", "first")
    _ok(repo, "config", "sample.key", "invented value")
    root = records.state_root(records.find_common_dir(repo))
    (root / "runs").mkdir(parents=True)
    (root / "runs" / "sample-run.json").write_text('{"schema": 1}\n', encoding="utf-8")
    gc = _git_call()
    for args in (["rev-parse", "--show-toplevel"], ["status", "--porcelain"], ["log", "-1"], ["config", "--list"]):
        assert gc.git_call(["git", *args], cwd=repo, write=False).returncode == 0, args
    (repo / "b.txt").write_text("sample\n", encoding="utf-8")
    assert gc.git_call(["git", "add", "b.txt"], cwd=repo, write=True).returncode == 0
    if stand_in is not None:
        stand_in(repo, root)

    configs = [repo / ".git" / "config", Path(os.environ["HOME"]) / ".gitconfig", Path(os.environ["XDG_CONFIG_HOME"]) / "git" / "config"]
    found = _config_copies(Path(os.environ["ULTRACODE_STATE_ROOT"]), configs)
    if stand_in is None:
        assert found == []
    else:
        assert found, "the check reported nothing on a seeded copy"


# ---------------------------------------------------------------------------
# No other git subprocess
# ---------------------------------------------------------------------------

# The calls that start a process, by module.
_STARTERS = {
    "subprocess": frozenset({"run", "Popen", "call", "check_call", "check_output", "getoutput", "getstatusoutput"}),
    "os": frozenset(
        {
            "system", "popen", "execl", "execle", "execlp", "execlpe", "execv", "execve", "execvp", "execvpe",
            "spawnl", "spawnle", "spawnlp", "spawnlpe", "spawnv", "spawnve", "spawnvp", "spawnvpe",
            "posix_spawn", "posix_spawnp",
        }
    ),
    "asyncio": frozenset({"create_subprocess_exec", "create_subprocess_shell"}),
    "pty": frozenset({"spawn"}),
}
# The keywords of a starting call that name the program or its argv.
_ARGV_KEYWORDS = frozenset({"args", "executable"})
# Calls whose value is their first argument, as far as the program goes.
_PASS_THROUGH = frozenset({"which", "list", "tuple", "split"})
# The entry point's own lookup of git, under whatever name a file imports it: its value is git.
_GIT_LOOKUP = "git_path"


def _kernel_files(root: Path) -> list[Path]:
    """The kernel scripts, the `lib/` modules and the hooks under `root`."""
    return sorted([*root.glob("*.py"), *(root / "lib").glob("*.py"), *(root / "hooks").glob("*.py")])


def _fence_span(text: str) -> tuple[int, int] | None:
    """The line numbers of the git_call fence lines, or None when there is no single pair."""
    lines = text.splitlines()
    begins = [number for number, line in enumerate(lines, start=1) if line.startswith(_FENCE_BEGIN)]
    ends = [number for number, line in enumerate(lines, start=1) if line.startswith(_FENCE_END)]
    if [len(begins), len(ends)] != [1, 1]:
        return None
    return begins[0], ends[0]


class _Scope:
    """A function, or a module's top level: its parameters, the names it binds
    and the calls it makes."""

    def __init__(self, node: ast.AST, rel: str, parent: _Scope | None):
        self.node, self.rel, self.parent = node, rel, parent
        self.name = getattr(node, "name", "<module>")
        args = getattr(node, "args", None)
        self.params: list[str] = []
        if args is not None:
            self.params = [arg.arg for arg in [*args.posonlyargs, *args.args, *args.kwonlyargs]]
            self.params += [arg.arg for arg in (args.vararg, args.kwarg) if arg is not None]
        self.bindings: dict[str, list[tuple[str, ast.expr]]] = {}
        self.calls: list[ast.Call] = []
        self.imports: _Imports | None = None

    def note(self, node: ast.AST) -> None:
        """Keep a call, and the name an assignment or a loop binds."""
        if isinstance(node, ast.Call):
            self.calls.append(node)
        elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.NamedExpr)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name) and node.value is not None:
                    self.bindings.setdefault(target.id, []).append(("value", node.value))
        elif isinstance(node, (ast.For, ast.comprehension)) and isinstance(node.target, ast.Name):
            self.bindings.setdefault(node.target.id, []).append(("element", node.iter))


def _scopes(tree: ast.Module, rel: str) -> list[_Scope]:
    """The module's top level and every function in it, a method among them;
    a class body and a lambda belong to the scope around them."""
    found: list[_Scope] = []

    def visit(node: ast.AST, parent: _Scope | None) -> None:
        scope = _Scope(node, rel, parent)
        found.append(scope)
        stack = list(ast.iter_child_nodes(node))
        while stack:
            child = stack.pop()
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                visit(child, scope)
                continue
            scope.note(child)
            stack.extend(ast.iter_child_nodes(child))

    visit(tree, None)
    imports = _Imports(tree)
    for scope in found:
        scope.imports = imports
    return found


def _git_word(text: str) -> bool:
    """Whether the first word of `text` names git, by itself or by a path."""
    return [posixpath.basename(word) for word in text.split()[:1]] == ["git"]


class _Imports:
    """How a file names the starting calls: module aliases and imported names."""

    def __init__(self, tree: ast.Module):
        self.modules: dict[str, str] = {}
        self.names: dict[str, tuple[str, str]] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.modules[alias.asname or alias.name] = alias.name
            elif isinstance(node, ast.ImportFrom) and node.module:
                for alias in node.names:
                    self.names[alias.asname or alias.name] = (node.module, alias.name)

    def starts_a_process(self, call: ast.Call) -> bool:
        func = call.func
        if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
            module = self.modules.get(func.value.id, func.value.id)
            return func.attr in _STARTERS.get(module, ())
        if isinstance(func, ast.Name) and func.id in self.names:
            module, name = self.names[func.id]
            return name in _STARTERS.get(module, ())
        return False


def _lookup(scope: _Scope, name: str) -> tuple[_Scope, list[tuple[str, ast.expr]]]:
    """The scope that binds `name` and its bindings there, none for a parameter
    or a name bound nowhere."""
    current: _Scope | None = scope
    while current is not None:
        if name in current.params:
            return current, []
        if name in current.bindings:
            return current, current.bindings[name]
        current = current.parent
    return scope, []


def _is_git(expr: ast.AST | None, scope: _Scope, seen: frozenset = frozenset()) -> bool:
    """Whether `expr` is a git argv, a git program or a git command line."""
    if isinstance(expr, ast.Constant):
        return _git_word(str(expr.value))
    if isinstance(expr, ast.JoinedStr):
        return _is_git(next(iter(expr.values), None), scope, seen)
    if isinstance(expr, (ast.List, ast.Tuple)):
        return _is_git(next(iter(expr.elts), None), scope, seen)
    if isinstance(expr, (ast.Starred, ast.FormattedValue, ast.Subscript)):
        return _is_git(expr.value, scope, seen)
    if isinstance(expr, ast.BinOp):
        return _is_git(expr.left, scope, seen)
    if isinstance(expr, ast.IfExp):
        return _is_git(expr.body, scope, seen) or _is_git(expr.orelse, scope, seen)
    if isinstance(expr, ast.Call) and _own_name(expr, scope) == _GIT_LOOKUP:
        # `git_path()` of lib/git_call.py or of a hook's copy, under any name.
        return True
    if isinstance(expr, ast.Call) and _callee(expr) in _PASS_THROUGH:
        # `which("git")`, `list(argv)`, `shlex.split(line)` and `line.split()`.
        candidates = [*expr.args[:1], getattr(expr.func, "value", None)]
        return any(_is_git(candidate, scope, seen) for candidate in candidates)
    if isinstance(expr, ast.Name):
        key = (id(scope), expr.id)
        if key in seen:
            return False
        owner, bindings = _lookup(scope, expr.id)
        for kind, value in bindings:
            # A loop's variable is bound to each item of what it loops over.
            items = getattr(value, "elts", [value]) if kind == "element" else [value]
            if any(_is_git(item, owner, seen | {key}) for item in items):
                return True
    return False


def _params_in(expr: ast.AST, scope: _Scope, seen: frozenset = frozenset()) -> set[str]:
    """The parameters of `scope` that `expr` is built from."""
    found: set[str] = set()
    for node in ast.walk(expr):
        if not isinstance(node, ast.Name):
            continue
        key = (id(scope), node.id)
        if key in seen:
            continue
        if node.id in scope.params:
            found.add(node.id)
        for _, value in scope.bindings.get(node.id, []):
            found |= _params_in(value, scope, seen | {key})
    return found


def _argv_exprs(call: ast.Call) -> list[ast.expr]:
    return [*call.args, *(keyword.value for keyword in call.keywords if keyword.arg in _ARGV_KEYWORDS)]


def _callee(call: ast.Call) -> str | None:
    func = call.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


def _own_name(call: ast.Call, scope: _Scope) -> str | None:
    """The name of the function a call makes, as the module that defines it names it: an
    imported name the file binds under another name resolves to its own."""
    func = call.func
    if isinstance(func, ast.Name) and scope.imports is not None and func.id in scope.imports.names:
        return scope.imports.names[func.id][1]
    return _callee(call)


def _argument(call: ast.Call, runner: _Scope, param: str) -> ast.expr | None:
    """The expression a call hands the runner's parameter, or None."""
    for keyword in call.keywords:
        if keyword.arg == param:
            return keyword.value
    # A method called through its object is not handed its first parameter.
    bound = isinstance(call.func, ast.Attribute) and runner.params[:1] in (["self"], ["cls"])
    index = runner.params.index(param) - bound
    return next(iter(call.args[index : index + 1]), None)


def _git_subprocesses(root: Path) -> tuple[list[str], list[str]]:
    """Every place a kernel file starts git other than through the entry
    point, as `<file>:<line>: <how>`, and the files read."""
    scopes: list[_Scope] = []
    starts: list[tuple[_Scope, ast.Call, _Imports]] = []
    excluded: dict[str, tuple[int, int] | None] = {}
    read: list[str] = []
    for path in _kernel_files(root):
        rel = path.relative_to(root).as_posix()
        if rel == "lib/git_call.py":
            continue
        text = path.read_text(encoding="utf-8")
        read.append(rel)
        # Only a hook holds a copy of the entry point.
        if rel.startswith("hooks/"):
            excluded[rel] = _fence_span(text)
        tree = ast.parse(text)
        imports = _Imports(tree)
        for scope in _scopes(tree, rel):
            scopes.append(scope)
            starts += [(scope, call, imports) for call in scope.calls]

    def outside_copy(scope: _Scope, call: ast.Call) -> bool:
        span = excluded.get(scope.rel)
        return span is None or not span[0] < call.lineno < span[1]

    reports: dict[tuple[str, int], str] = {}
    runners: dict[str, set[tuple[int, str]]] = {}  # function name -> (scope id, param)
    by_id = {id(scope): scope for scope in scopes}

    def add_runner(scope: _Scope, param: str) -> bool:
        """Note the scope as a runner of its parameter; False when it was one."""
        entry = (id(scope), param)
        known = runners.setdefault(scope.name, set())
        if entry in known:
            return False
        known.add(entry)
        return True

    for scope, call, imports in starts:
        if not outside_copy(scope, call) or not imports.starts_a_process(call):
            continue
        exprs = _argv_exprs(call)
        if any(_is_git(expr, scope) for expr in exprs):
            reports[(scope.rel, call.lineno)] = "starts git"
            continue
        for expr in exprs:
            for param in _params_in(expr, scope):
                add_runner(scope, param)

    changed = True
    while changed:
        changed = False
        for scope, call, _ in starts:
            name = _callee(call)
            if name not in runners:
                continue
            for runner_id, param in sorted(runners[name]):
                arg = _argument(call, by_id[runner_id], param)
                if arg is None:
                    continue
                if _is_git(arg, scope):
                    reports.setdefault((scope.rel, call.lineno), f"hands git to {name}, which starts it")
                else:
                    for own in _params_in(arg, scope):
                        changed |= add_runner(scope, own)
    return [f"{rel}:{line}: {how}" for (rel, line), how in sorted(reports.items())], read


def _kernel_copy(tmp_path: Path) -> Path:
    """A copy of the kernel's scripts, `lib/` modules and hooks."""
    root = tmp_path / "kernel"
    for path in _kernel_files(_SCRIPTS):
        target = root / path.relative_to(_SCRIPTS)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    return root


# Each seeded copy: the file it changes, and the code added at its end.
_SEEDED_SUBPROCESSES = {
    "written-in-the-call": (
        "gate_trail.py",
        "def _seeded_head(repo):\n"
        '    return subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True)\n',
    ),
    "split-over-several-lines": (
        "link_worktree_deps.py",
        "def _seeded_status(root):\n"
        "    return subprocess.Popen(\n"
        "        [\n"
        '            "git",\n'
        '            "status",\n'
        "        ],\n"
        "        cwd=root,\n"
        "    )\n",
    ),
    "generic-runner": (
        "preflight_check.py",
        "def _seeded_branch(project_root):\n"
        '    return _run(["git", "branch", "--show-current"], cwd=project_root)\n',
    ),
    "prebuilt-argv-handed-to-a-helper": (
        "claim_check.py",
        "def _seeded_names(argv, cwd):\n"
        "    return subprocess.run(argv, cwd=cwd, capture_output=True, timeout=60)\n"
        "\n\n"
        "def _seeded_tracked(repo):\n"
        '    return _seeded_names(["git", "ls-files", "-z"], repo)\n',
    ),
    "argv-built-beforehand-in-a-variable": (
        "claim_check.py",
        "def _seeded_names(argv, cwd):\n"
        "    return subprocess.run(argv, cwd=cwd, capture_output=True, timeout=60)\n"
        "\n\n"
        "def _seeded_tracked(repo):\n"
        '    argv = ["git", "ls-files", "-z", "--cached"]\n'
        "    return _seeded_names(argv, repo)\n",
    ),
    "argv-built-in-a-loop": (
        "claim_check.py",
        "def _seeded_names(argv, cwd):\n"
        "    return subprocess.run(argv, cwd=cwd, capture_output=True, timeout=60)\n"
        "\n\n"
        "def _seeded_listings(repo):\n"
        '    for argv in (["ls", "-a"], ["git", "ls-files", "-z", "--others"]):\n'
        "        _seeded_names(argv, repo)\n",
    ),
    "argv-built-in-a-comprehension": (
        "claim_check.py",
        "def _seeded_each(repo):\n"
        '    return [subprocess.run(argv, cwd=repo) for argv in (["ls"], ["git", "status"])]\n',
    ),
    "argv-built-with-a-type-annotation": (
        "link_worktree_deps.py",
        "def _seeded_prune(root):\n"
        '    argv: list[str] = ["git", "worktree", "prune"]\n'
        "    return subprocess.run(argv, cwd=root)\n",
    ),
    "argv-extended-in-place": (
        "gate_trail.py",
        "def _seeded_extend(repo):\n"
        "    argv = []\n"
        '    argv += ["git", "-C", str(repo), "fetch"]\n'
        "    return subprocess.run(argv)\n",
    ),
    "argv-bound-by-an-assignment-expression": (
        "drive_epic.py",
        "def _seeded_bound(repo):\n"
        '    if argv := ["git", "-C", str(repo), "gc"]:\n'
        "        return subprocess.run(argv)\n"
        "    return None\n",
    ),
    "argv-unpacked-from-a-module-constant": (
        "link_worktree_deps.py",
        '_SEEDED_GIT = ("git",)\n'
        "\n\n"
        "def _seeded_list(root):\n"
        '    return subprocess.run([*_SEEDED_GIT, "worktree", "list"], cwd=root)\n',
    ),
    "argv-joined-with-a-plus": (
        "preflight_check.py",
        "def _seeded_count(project_root, rev):\n"
        '    return subprocess.run(["git"] + ["rev-list", "--count", rev], cwd=project_root)\n',
    ),
    "argv-in-the-first-branch-of-a-condition": (
        "drive_epic.py",
        "def _seeded_pick(repo, loud):\n"
        '    return subprocess.run(["git", "-C", str(repo), "status"] if loud else ["true"])\n',
    ),
    "argv-in-the-second-branch-of-a-condition": (
        "drive_epic.py",
        "def _seeded_pick(repo, quiet):\n"
        '    return subprocess.run(["true"] if quiet else ["git", "-C", str(repo), "status"])\n',
    ),
    "argv-taken-from-a-list-of-argvs": (
        "claim_check.py",
        '_SEEDED_ARGVS = [["git", "rev-parse", "HEAD"]]\n'
        "\n\n"
        "def _seeded_head(repo):\n"
        "    return subprocess.run(_SEEDED_ARGVS[0], cwd=repo)\n",
    ),
    "argv-copied-into-a-list": (
        "gate_trail.py",
        "def _seeded_copy(repo):\n"
        '    words = ("git", "-C", str(repo), "status")\n'
        "    return subprocess.run(list(words))\n",
    ),
    "argv-copied-into-a-tuple": (
        "gate_trail.py",
        "def _seeded_copy(repo):\n"
        '    words = ["git", "-C", str(repo), "status"]\n'
        "    return subprocess.run(tuple(words))\n",
    ),
    "command-line-split-into-words": (
        "lib/mem_common.py",
        "def _seeded_remote(cwd):\n"
        '    return subprocess.run("git remote -v".split(), cwd=cwd)\n',
    ),
    "command-line-formatted-with-a-revision": (
        "gate_trail.py",
        "def _seeded_shell_log(rev):\n"
        '    return subprocess.run(f"git log -1 {rev}", shell=True)\n',
    ),
    "command-line-formatted-from-a-module-constant": (
        "gate_trail.py",
        '_SEEDED_PROGRAM = "git"\n'
        "\n\n"
        "def _seeded_shell_status():\n"
        '    return os.system(f"{_SEEDED_PROGRAM} status")\n',
    ),
    "argv-handed-by-keyword": (
        "claim_check.py",
        "def _seeded_names(argv, cwd):\n"
        "    return subprocess.run(argv, cwd=cwd, capture_output=True, timeout=60)\n"
        "\n\n"
        "def _seeded_tracked(repo):\n"
        '    return _seeded_names(cwd=repo, argv=["git", "ls-files", "-z"])\n',
    ),
    "argv-handed-to-a-method": (
        "drive_epic.py",
        "class _SeededRunner:\n"
        "    def start(self, argv):\n"
        "        return subprocess.run(argv)\n"
        "\n\n"
        "def _seeded_status(runner):\n"
        '    return runner.start(["git", "status"])\n',
    ),
    "argv-rebuilt-from-itself-in-a-runner": (
        "preflight_check.py",
        "def _seeded_quiet(words):\n"
        "    argv = list(words)\n"
        '    argv = argv + ["--quiet"]\n'
        "    return subprocess.run(argv)\n"
        "\n\n"
        "def _seeded_diff():\n"
        '    return _seeded_quiet(["git", "diff"])\n',
    ),
    "argv-passed-by-the-args-keyword": (
        "preflight_check.py",
        "def _seeded_keyword(project_root):\n"
        '    return subprocess.run(args=["git", "status"], cwd=project_root)\n',
    ),
    "program-named-by-the-executable-keyword": (
        "link_worktree_deps.py",
        "def _seeded_named(root):\n"
        '    return subprocess.run(["status"], executable="/usr/bin/git", cwd=root)\n',
    ),
    "started-by-asyncio-in-a-coroutine": (
        "drive_epic.py",
        "async def _seeded_spawn(argv):\n"
        "    return await asyncio.create_subprocess_exec(*argv)\n"
        "\n\n"
        "async def _seeded_fetch():\n"
        '    return await _seeded_spawn(["git", "fetch"])\n',
    ),
    "started-in-a-terminal": (
        # Imported under its own name: a kernel function is called spawn too.
        "gate_trail.py",
        "from pty import spawn as _seeded_terminal_start\n"
        "\n\n"
        "def _seeded_terminal():\n"
        '    return _seeded_terminal_start(["git", "log"])\n',
    ),
    "starter-module-imported-under-another-name": (
        "lib/record_io.py",
        "import subprocess as _seeded_sp\n"
        "\n\n"
        "def _seeded_log(cwd):\n"
        '    return _seeded_sp.run(["git", "log", "-1"], cwd=cwd)\n',
    ),
    "script-holding-a-copy-of-the-entry-point": (
        "drive_epic.py",
        None,
    ),
    "runner-relayed-by-another-helper": (
        "drive_epic.py",
        "def _seeded_start(command, cwd):\n"
        "    return subprocess.run(command, cwd=cwd)\n"
        "\n\n"
        "def _seeded_relay(command, cwd):\n"
        "    return _seeded_start(command, cwd)\n"
        "\n\n"
        "def _seeded_head(cwd):\n"
        '    return _seeded_relay(["git", "rev-parse", "HEAD"], cwd)\n',
    ),
    "program-found-by-which": (
        "lib/mem_common.py",
        "def _seeded_remote(cwd):\n"
        '    return subprocess.run([shutil.which("git"), "remote"], cwd=cwd)\n',
    ),
    "exec-family": (
        "drive_epic.py",
        "def _seeded_replace_process():\n"
        '    os.execvp("git", ["git", "status"])\n',
    ),
    "shell-command-line": (
        "gate_trail.py",
        "def _seeded_shell():\n"
        '    return os.system("git status --porcelain")\n',
    ),
    "starter-imported-under-another-name": (
        "lib/record_io.py",
        "from subprocess import run as _seeded_run\n"
        "\n\n"
        "def _seeded_log(cwd):\n"
        '    return _seeded_run(["git", "log", "-1"], cwd=cwd)\n',
    ),
    "in-a-hook-outside-its-copy": (
        "hooks/guard_pretooluse.py",
        "def _seeded_probe(cwd):\n"
        '    return subprocess.run(["git", "status"], cwd=cwd, capture_output=True)\n',
    ),
    "program-found-by-the-entry-points-own-lookup": (
        "drive_epic.py",
        "from lib.git_call import git_path\n"
        "\n\n"
        "def _seeded_head(repo):\n"
        '    return subprocess.run([git_path(), "-C", str(repo), "rev-parse", "HEAD"], capture_output=True)\n',
    ),
    "program-found-by-the-entry-points-lookup-under-another-name": (
        "gate_trail.py",
        "from lib.git_call import git_path as _seeded_program\n"
        "\n\n"
        "def _seeded_status(repo):\n"
        '    return subprocess.run([_seeded_program(), "status"], cwd=repo)\n',
    ),
    "program-found-by-the-lookup-of-the-entry-point-module": (
        "claim_check.py",
        "from lib import git_call as _seeded_entry\n"
        "\n\n"
        "def _seeded_status(repo):\n"
        "    program = _seeded_entry.git_path()\n"
        '    return subprocess.run([program, "status"], cwd=repo)\n',
    ),
    "program-found-by-a-hooks-own-lookup-outside-its-copy": (
        "hooks/guard_pretooluse.py",
        "def _seeded_probe(cwd):\n"
        '    return subprocess.run([git_path(), "status"], cwd=cwd, capture_output=True)\n',
    ),
}

# Code the scan must not report, each added at the end of a copy of one file.
_UNREPORTED_SUBPROCESSES = {
    "a-parameter-named-like-a-module-git-argv": (
        "claim_check.py",
        'argv = ["git", "status"]\n'
        "\n\n"
        "def _unreported_runner(argv):\n"
        "    return subprocess.run(argv)\n",
    ),
    "a-list-naming-git-after-its-first-word": (
        "gate_trail.py",
        "def _unreported_echo():\n"
        '    words = ["echo", "git"]\n'
        "    return subprocess.run(words)\n",
    ),
}


def _added_reports(tmp_path: Path, rel: str, code: str) -> list[str]:
    """The scan's reports at or below `code`, added at the end of a kernel copy's `rel`."""
    root = _kernel_copy(tmp_path)
    target = root / rel
    text = target.read_text(encoding="utf-8")
    first_added = text.count("\n") + 3
    target.write_text(text + "\n\n" + code, encoding="utf-8")
    reports, _ = _git_subprocesses(root)
    return [report for report in reports if report.startswith(f"{rel}:") and int(report.split(":")[1]) >= first_added]


@pytest.mark.parametrize(
    ("case", "reported"),
    [
        pytest.param(None, False, id="kernel-tree"),
        *(pytest.param(name, False, id=name) for name in _UNREPORTED_SUBPROCESSES),
        *(pytest.param(name, True, id=f"seeded-{name}") for name in _SEEDED_SUBPROCESSES),
    ],
)
def test_no_other_git_subprocess(tmp_path, case, reported):
    if case is None:
        reports, read = _git_subprocesses(_SCRIPTS)
        assert set(_MOVED) <= set(read), "the scan did not read every kernel file that calls git"
        assert reports == [], "a git subprocess outside lib/git_call.py and its hook copy:\n" + "\n".join(reports)
        return
    if not reported:
        rel, code = _UNREPORTED_SUBPROCESSES[case]
        assert _added_reports(tmp_path, rel, code) == []
        return
    rel, code = _SEEDED_SUBPROCESSES[case]
    if code is None:
        # The guard's copy of the entry point, in a script, and a call of it.
        guard = _GUARD_FILE.read_text(encoding="utf-8")
        code = guard[guard.index(_FENCE_BEGIN) : guard.index("\n", guard.index(_FENCE_END)) + 1]
        code += '\n\ndef _seeded_head(repo):\n    return git_call(["git", "-C", str(repo), "rev-parse", "HEAD"], cwd=None, write=False)\n'
    assert _added_reports(tmp_path, rel, code), f"the scan reported nothing on the seeded {case} site"


# ---------------------------------------------------------------------------
# Every call site a read
# ---------------------------------------------------------------------------


def _site_problems(root: Path, write_sites: frozenset[tuple[str, str]]) -> list[str]:
    """Each `git_call` site that does not pass `write` false unless the write
    sites name it, and each moved file that holds no site."""
    problems: list[str] = []
    counts: collections.Counter[str] = collections.Counter()
    for path in _kernel_files(root):
        rel = path.relative_to(root).as_posix()
        for scope in _scopes(ast.parse(path.read_text(encoding="utf-8")), rel):
            for call in scope.calls:
                if _own_name(call, scope) != "git_call":
                    continue
                counts[rel] += 1
                # `write` by keyword, or as the third argument.
                passed = [keyword.value for keyword in call.keywords if keyword.arg == "write"] + call.args[2:3]
                write = next(iter(passed), None)
                if isinstance(write, ast.Constant) and write.value is False:
                    continue
                if (rel, scope.name) in write_sites:
                    continue
                shown = ast.unparse(write) if write is not None else "nothing"
                problems.append(f"{rel}:{call.lineno} ({scope.name}) passes write {shown}, and no write site names it")
    problems += [f"{rel} holds no git_call site" for rel in _MOVED if counts[rel] == 0]
    return problems


# Each case: the file a copy changes, (old, new) once in it, the write sites
# the check is given, and whether it must report.
_SITE_CASES = [
    pytest.param(None, None, _WRITE_SITES, False, id="kernel-tree"),
    pytest.param("claim_check.py", ("write=False", "write=True"), _WRITE_SITES, True, id="seeded-claim-check-site-passing-write-true"),
    pytest.param(
        "claim_check.py",
        ("write=False", "write=True"),
        _WRITE_SITES | {("claim_check.py", "project_prefix")},
        False,
        id="listed-write-site-passing-write-true",
    ),
    pytest.param("hooks/guard_pretooluse.py", ("write=False", "write=True"), _WRITE_SITES, True, id="seeded-guard-site-passing-write-true"),
    pytest.param("gate_trail.py", ("write=False", "write=bool(repo)"), _WRITE_SITES, True, id="seeded-site-passing-write-by-an-expression"),
    pytest.param("drive_epic.py", ("write=False,", ""), _WRITE_SITES, True, id="seeded-site-passing-no-write"),
    pytest.param(
        "lib/mem_common.py",
        ("cwd=str(cwd),\n            write=False,", "str(cwd),\n            False,"),
        _WRITE_SITES,
        False,
        id="site-passing-write-false-as-its-third-argument",
    ),
    pytest.param(
        "lib/mem_common.py",
        ("cwd=str(cwd),\n            write=False,", "str(cwd),\n            True,"),
        _WRITE_SITES,
        True,
        id="seeded-site-passing-write-true-as-its-third-argument",
    ),
    pytest.param("link_worktree_deps.py", ("git_call(", "_other_call("), _WRITE_SITES, True, id="seeded-moved-script-with-no-site"),
    pytest.param(
        "claim_check.py",
        (
            "proc = git_call(argv, cwd=cwd, write=False, timeout=60)",
            "from lib.git_call import git_call as _sample_run_git\n"
            "        proc = _sample_run_git(argv, cwd=cwd, write=False, timeout=60)",
        ),
        _WRITE_SITES,
        False,
        id="site-under-another-name-passing-write-false",
    ),
    pytest.param(
        "claim_check.py",
        (
            "proc = git_call(argv, cwd=cwd, write=False, timeout=60)",
            "from lib.git_call import git_call as _seeded_run_git\n"
            "        proc = _seeded_run_git(argv, cwd=cwd, write=True, timeout=60)",
        ),
        _WRITE_SITES,
        True,
        id="seeded-site-under-another-name-passing-write-true",
    ),
]


@pytest.mark.parametrize(("rel", "edit", "write_sites", "reported"), _SITE_CASES)
def test_moved_sites_are_reads(tmp_path, rel, edit, write_sites, reported):
    root = _SCRIPTS
    if rel is not None:
        root = _kernel_copy(tmp_path)
        target = root / rel
        text = target.read_text(encoding="utf-8")
        old, new = edit
        assert old in text, f"{rel} no longer holds {old!r}"
        target.write_text(text.replace(old, new, 1), encoding="utf-8")
    problems = _site_problems(root, write_sites)
    if reported:
        assert problems, "the check reported nothing on a seeded site"
        assert any(problem.startswith(rel) for problem in problems), problems
    else:
        assert problems == []


# ---------------------------------------------------------------------------
# The guard's copy
# ---------------------------------------------------------------------------


def _fenced(text: str) -> str | None:
    span = _fence_span(text)
    if span is None:
        return None
    return "\n".join(text.splitlines()[span[0] : span[1] - 1])


def _parity_problems(module_text: str, hooks: dict[str, str]) -> list[str]:
    """Each hook whose fenced block is not the module's, and the guard when it
    holds none. A module with no single fenced block matches no copy."""
    copy = _fenced(module_text)
    problems = []
    if _fenced(hooks["guard_pretooluse.py"]) is None:
        problems.append("the guard holds no single copy of lib/git_call.py")
    for name, text in sorted(hooks.items()):
        fenced = _fenced(text)
        if fenced is None or fenced == copy:
            continue
        ours, theirs = (copy or "").splitlines(), fenced.splitlines()
        line = next((n for n, (a, b) in enumerate(zip(ours, theirs), start=1) if a != b), min(len(ours), len(theirs)) + 1)
        problems.append(f"hooks/{name}: its copy differs from lib/git_call.py at line {line} of the block")
    return problems


def _with_edit(text: str, old: str, new: str) -> str:
    """`text` with the first `old` inside its fenced block replaced by `new`."""
    index = text.index(old, text.index(_FENCE_BEGIN))
    return text[:index] + new + text[index + len(old) :]


_PARITY_CASES = [
    pytest.param(None, id="guard-and-module"),
    pytest.param("guard-line-changed", id="seeded-guard-copy-line-changed"),
    pytest.param("module-line-changed", id="seeded-module-line-changed"),
    pytest.param("guard-copy-missing", id="seeded-guard-copy-missing"),
    pytest.param("module-fence-missing", id="seeded-module-fence-missing"),
    pytest.param("other-hook-copy-changed", id="seeded-another-hook-holding-a-changed-copy"),
    pytest.param("guard-second-copy-changed", id="seeded-guard-holding-a-second-changed-copy"),
]


@pytest.mark.parametrize("seeded", _PARITY_CASES)
def test_hook_copy_parity(seeded):
    module_text = _GIT_CALL_FILE.read_text(encoding="utf-8")
    hooks = {path.name: path.read_text(encoding="utf-8") for path in sorted((_SCRIPTS / "hooks").glob("*.py"))}
    guard = hooks["guard_pretooluse.py"]
    if seeded == "guard-line-changed":
        hooks["guard_pretooluse.py"] = _with_edit(guard, '"GIT_TERMINAL_PROMPT"', '"GIT_TERMINAL_PROMPTS"')
    elif seeded == "module-line-changed":
        module_text = _with_edit(module_text, "core.fsmonitor=false", "core.fsmonitor=true")
    elif seeded == "guard-copy-missing":
        hooks["guard_pretooluse.py"] = guard.replace(_FENCE_BEGIN, "# --- a copy once began")
    elif seeded == "module-fence-missing":
        module_text = module_text.replace(_FENCE_END, "# --- the copy ends")
    elif seeded == "other-hook-copy-changed":
        block = guard[guard.index(_FENCE_BEGIN) : guard.index("\n", guard.index(_FENCE_END)) + 1]
        hooks["budget_stop.py"] = hooks["budget_stop.py"] + "\n" + block.replace('"--no-textconv"', '"--textconv"')
    elif seeded == "guard-second-copy-changed":
        # A later definition wins: a second copy below the first is the live code.
        block = guard[guard.index(_FENCE_BEGIN) : guard.index("\n", guard.index(_FENCE_END)) + 1]
        hooks["guard_pretooluse.py"] = guard + "\n" + block.replace('"--no-ext-diff", ', "")
    problems = _parity_problems(module_text, hooks)
    if seeded is None:
        assert problems == []
        # The fenced text is the guard's live code, not a comment or a string.
        loaded = _load(_GUARD_FILE, "guard_under_test")
        assert loaded.git_call.__code__.co_filename == str(_GUARD_FILE)
        assert loaded.git_path.__code__.co_filename == str(_GUARD_FILE)
    else:
        assert problems, "the parity check reported nothing on a seeded copy"


_GUARD_PUSH_EVENT = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "git push"}}


@pytest.mark.parametrize(
    "case",
    [
        *(pytest.param(form.values[0], id=f"guard-copy-{form.id}") for form in _PATH_FORMS),
        pytest.param("pin", id="repository-holding-a-pin-copy-naming-another-git"),
        pytest.param("hook", id="the-guard-asking-git-on-a-push"),
    ],
)
def test_hook_copy_unpinned_path(tmp_path, case):
    if case == "hook":
        # The guard itself, run on a push from a repository holding a planted
        # git, with the current folder first on PATH.
        work = _repo(tmp_path / "work", "first commit")
        _ok(work, "checkout", "-q", "-b", "sample-feature")
        canary = tmp_path / "planted-ran"
        _plant(work, canary)
        env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        env["PATH"] = f".{os.pathsep}{_real_git_folder()}"
        proc = subprocess.run(
            [sys.executable, str(_GUARD_FILE)],
            input=json.dumps({**_GUARD_PUSH_EVENT, "cwd": str(work)}),
            cwd=work,
            env=env,
            capture_output=True,
            text=True,
        )
        assert proc.returncode in (0, 2), proc.stderr
        assert not _ran(canary), "the guard started the git planted in the current folder"
        return
    if case == "pin":
        work = tmp_path / "work"
        result, _, planted, planted_ran = _resolve_with_a_pin(tmp_path, work)
    else:
        result, _, planted, planted_ran = _resolve_in_a_process(tmp_path, _GUARD_FILE, case)
    assert not planted_ran, "a planted git ran"
    assert "error" not in result, result
    assert os.path.isabs(result["first"])
    assert os.path.realpath(result["first"]) not in planted
    assert os.path.realpath(result["first"]) == os.path.realpath(os.path.join(_real_git_folder(), "git"))
    assert result["first_out"].strip() == "true"
    assert result["second"] == result["first"]


def _resolve_with_a_pin(tmp_path: Path, work: Path) -> tuple[dict, Path, list[str], bool]:
    """The guard's resolution in a repository whose common dir holds a pin
    copy naming a planted git."""
    records = _load(_RECORDS_FILE, "ucg_records_under_test")
    canary = tmp_path / "planted-ran"
    pinned = _plant(tmp_path / "pinned", canary)
    _repo(work, "first commit")
    pin = records.record_path("pin-copy-1", records.find_common_dir(work))
    pin.parent.mkdir(parents=True)
    pin.write_text(json.dumps({"schema": 1, "git": str(pinned)}) + "\n", encoding="utf-8")
    driver = tmp_path / "resolve_driver.py"
    driver.write_text(_RESOLVE_DRIVER, encoding="utf-8")
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    env["PATH"] = _real_git_folder()
    proc = subprocess.run(
        [sys.executable, "-I", str(driver), str(_GUARD_FILE), str(tmp_path / "late-absent")],
        cwd=work,
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout), canary, [os.path.realpath(pinned)], _ran(canary)


# ---------------------------------------------------------------------------
# The git a pinned repository's record holds
# ---------------------------------------------------------------------------

_RECORDED_CASES = [
    "recorded-at-the-launch",
    "later-entry-holding-another-git",
    "later-entry-holding-no-git",
    "recorded-git-removed-since",
    "repository-with-no-pin-copy-1",
    "working-folder-in-no-repository",
    "repository-holding-only-pin-copy-1",
    "pin-copy-1-unreadable-under-a-relative-state-root-base",
    "launched-repository-with-pin-copy-1-gone",
    "launched-repository-whose-segment-record-cannot-be-read",
    "seeded-planted-git-started",
]
# The launched repositories where no record can be read, or the git it holds is gone, and a call starts PATH's first git.
_UNREAD_RECORD = (
    "launched-repository-with-pin-copy-1-gone",
    "launched-repository-whose-segment-record-cannot-be-read",
    "recorded-git-removed-since",
)


@pytest.mark.parametrize("case", _RECORDED_CASES)
def test_uses_recorded_path(case, tmp_path, monkeypatch, request):
    """On a repository the launch pinned, a call starts the `git` the current segment's record holds in its
    latest entry that has one, a `git` planted first on PATH never; elsewhere, where that record cannot be read, and
    where the git it holds is gone, it starts PATH's first."""
    canary = tmp_path / "planted-ran"
    planted = _plant(tmp_path / "planted-first", canary)
    if case == "seeded-planted-git-started":
        # The planted git, started: the check reports it.
        subprocess.run([str(planted)], capture_output=True, check=True)
        assert _ran(canary)
        return
    expected = str(planted)
    if case == "repository-with-no-pin-copy-1":
        monkeypatch.chdir(_repo(tmp_path / "plain-repository", "first commit"))
    elif case == "working-folder-in-no-repository":
        (tmp_path / "plain-folder").mkdir()
        monkeypatch.chdir(tmp_path / "plain-folder")
    elif case in ("repository-holding-only-pin-copy-1", "pin-copy-1-unreadable-under-a-relative-state-root-base"):
        repo = _repo(tmp_path / "plain-repository", "first commit")
        monkeypatch.syspath_prepend(str(_SCRIPTS))
        from lib import ucg_records

        pin = ucg_records.record_path("pin-copy-1", ucg_records.find_common_dir(repo))
        pin.parent.mkdir(parents=True)
        if case == "repository-holding-only-pin-copy-1":
            # A pin copy and no segment under the state root.
            pin.write_text('{"schema": 1}\n', encoding="utf-8")
        else:
            # No state root pin copy 1 names, and a base no state root can lie under.
            pin.write_text("a damaged sample pin\n", encoding="utf-8")
            monkeypatch.setenv("ULTRACODE_STATE_ROOT", "sample-relative-base")
        monkeypatch.chdir(repo)
    else:
        fixture = request.getfixturevalue("launch_repository")
        done = fixture.run()
        assert done.returncode == 0, done.stderr
        segment = json.loads(done.stdout)["launch"]["segment"]
        monkeypatch.syspath_prepend(str(_SCRIPTS))
        from lib import record_io, ucg_records

        record = ucg_records.record_path("segment-record", ucg_records.find_common_dir(fixture.repo), segment_id=segment, name="segment")
        tools = [entry for entry in record_io.read_lines(record, schema=1) if entry["entry"] == "tool-paths"]
        assert tools and tools[-1]["git"] == str(fixture.bin / "git")
        expected = tools[-1]["git"]
        if case != "recorded-at-the-launch":
            other = _program(tmp_path / "recorded-later", "git", tmp_path / "recorded-ran", f'exec {shlex.quote(_ucg_git().git_path())} "$@"\n')
            record_io.append(record, {"schema": 1, "entry": "tool-paths", "segment": segment, "git": str(other)})
            expected = str(other)
        if case == "recorded-git-removed-since":
            # The git the latest entry holds, removed after the launch recorded it.
            other.unlink()
        elif case == "later-entry-holding-no-git":
            record_io.append(record, {"schema": 1, "entry": "tool-paths", "segment": segment, "git": None})
            record_io.append(record, {"schema": 1, "entry": "verdict", "segment": segment, "story": "61-1-sample-story"})
        elif case == "launched-repository-with-pin-copy-1-gone":
            # The record still lies under the base this process reads: only pin copy 1 is gone.
            monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(fixture.state_base))
            ucg_records.record_path("pin-copy-1", ucg_records.find_common_dir(fixture.repo)).unlink()
        elif case == "launched-repository-whose-segment-record-cannot-be-read":
            # A damaged line before whole entries: the reader refuses the record.
            record.write_bytes(b"{damaged\n" + record.read_bytes())
        if case in _UNREAD_RECORD:
            expected = str(planted)
        monkeypatch.chdir(fixture.repo / ".claude")
    monkeypatch.setenv("PATH", f"{planted.parent}{os.pathsep}{_real_git_folder()}")
    gc = _git_call()

    assert gc.git_path() == expected
    done = gc.git_call(["git", "rev-parse", "--is-inside-work-tree"], cwd=os.getcwd(), write=False, text=True)
    if expected == str(planted):
        assert done.stdout.strip() == _MARKER and _ran(canary)
        return
    assert done.returncode == 0 and done.stdout.strip() == "true", done.stderr
    assert not _ran(canary), "the git planted first on PATH ran"
    if case != "recorded-at-the-launch":
        assert _ran(tmp_path / "recorded-ran"), "the git the latest entry holds did not run"


# ---------------------------------------------------------------------------
# The moved read paths, on a repository with every program-valued setting planted
# ---------------------------------------------------------------------------


def _planted_repo(tmp_path: Path) -> tuple[Path, Path, str]:
    """A repository whose settings would each start a program that notes its
    start in one canary folder: a file-system monitor, repository hooks, an
    external diff, a textconv driver and a gpg program; HEAD is a commit
    carrying a signature header, and the index holds a staged change."""
    repo = _repo(tmp_path / "repo", "first", "second")
    base = _ok(repo, "rev-parse", "HEAD~1").strip()
    signed = _signed_commit(repo)
    _ok(repo, "update-ref", "HEAD", signed)
    canaries = tmp_path / "canaries"
    programs = tmp_path / "programs"
    (repo / ".gitattributes").write_text("*.txt diff=sample\n", encoding="utf-8")
    _ok(repo, "config", "core.fsmonitor", str(_program(programs, "monitor", canaries / "monitor")))
    _ok(repo, "config", "diff.external", str(_program(programs, "external", canaries / "external")))
    _ok(repo, "config", "diff.sample.textconv", str(_program(programs, "textconv", canaries / "textconv", 'cat "$1"\n')))
    _ok(repo, "config", "gpg.program", str(_program(programs, "gpg", canaries / "gpg")))
    _ok(repo, "config", "log.showSignature", "true")
    for hook in ("post-index-change", "reference-transaction", "post-checkout"):
        _hook(repo, hook, canaries / hook)
    (repo / "a.txt").write_text("staged change\n", encoding="utf-8")
    _ok(repo, "add", "a.txt")
    _stat_dirty(repo / "a.txt", 3600)
    # What the setup's own plain git calls started.
    canaries.mkdir(exist_ok=True)
    for path in canaries.glob("*"):
        path.unlink()
    return repo, canaries, base


def test_kernel_reads_run_no_planted_program(tmp_path, monkeypatch):
    repo, canaries, base = _planted_repo(tmp_path)
    monkeypatch.syspath_prepend(str(_SCRIPTS))
    claim = _load(_SCRIPTS / "claim_check.py", "claim_check_under_test")
    trail = _load(_SCRIPTS / "gate_trail.py", "gate_trail_under_test")
    links = _load(_SCRIPTS / "link_worktree_deps.py", "link_worktree_deps_under_test")
    preflight = _load(_SCRIPTS / "preflight_check.py", "preflight_check_under_test")
    driver = _load(_SCRIPTS / "drive_epic.py", "drive_epic_under_test")
    common = _load(_SCRIPTS / "lib" / "mem_common.py", "mem_common_under_test")
    guard = _load(_GUARD_FILE, "guard_under_test")

    assert claim.check("edited a.txt", repo)["staged"] == ["a.txt"]
    assert claim.amend_base(repo)
    assert trail._git_log(repo, base, "HEAD")
    assert links._listed_worktrees(repo)[1] == ""
    for args in (["status", "--porcelain"], ["rev-parse", "--abbrev-ref", "HEAD"], ["rev-list", "--count", f"{base}..HEAD"]):
        assert preflight._git(args, repo)[0] == 0, args
    assert driver.head_sha(repo)
    assert driver._git_out(repo, "status", "--porcelain", "-z") is not None
    assert common._git(repo, "rev-list", "--max-parents=0", "HEAD")[0] == 0
    assert guard._current_branch(str(repo)) == "main"
    assert guard._staged_index_nonempty(str(repo)) is True
    assert guard._intent_to_add_entries(str(repo)) == []
    assert guard._staged_blob("a.txt", str(repo)) == (True, "staged change\n")

    started = sorted(path.name for path in canaries.glob("*"))
    assert started == [], f"a kernel read started a planted program: {started}"
    # Control: the same settings start their programs under plain git.
    _plain(repo, "status", "--porcelain")
    _plain(repo, "log", "-1", "-p")
    assert {"monitor", "gpg"} <= {path.name for path in canaries.glob("*")}
