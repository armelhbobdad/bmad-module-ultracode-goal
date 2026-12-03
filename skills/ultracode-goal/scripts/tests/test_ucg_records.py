#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for lib/ucg_records.py, the one record resolver.

The resolver returns the path of every record UCG keeps outside a story's
tree: under the state root `<base>/repos/<key>/`, where the key comes from the
repository's git common dir, and in the common dir's own `ucg/` folder. It finds
the common dir by reading `.git`, never by starting git, as git reads it (a
submodule, a linked worktree of one, a clone with a separate gitdir and a
`.git` folder holding a `commondir` file resolve where git says), refuses a
`.git` it does not know with a message naming what it found and the way out,
takes its base from the home folder of the OS account record (or
ULTRACODE_STATE_ROOT), and never creates a folder. The layout refusal is also
shown to fail on copies of the resolver with one rule changed, each written
and loaded in a temporary folder.

Two tests here check that something stays as it is, and so run on a tree that
does not hold the resolver: the account-home guard of conftest.py, and the
source scan that finds a record path built outside the resolver, whose
patterns stand in this file. Every other test loads the resolver inside its
own body, never at import time.

Every repository here is a real one the shared helper `tests/ucg_git.py` makes
in a temporary folder, with no global or system git configuration; every key,
story and path is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import ast
import fnmatch
import hashlib
import importlib.util
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_SKILLS = _SCRIPTS.parents[1]
_RESOLVER_FILE = _SCRIPTS / "lib" / "ucg_records.py"


def _resolver():
    """The resolver module, loaded inside a test's body."""
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from lib import ucg_records

    return ucg_records


@pytest.fixture(autouse=True)
def _base_moved_off_the_account_home(tmp_path, monkeypatch):
    """No test here resolves under the account home unless it says so."""
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "moved-base"))


# ---------------------------------------------------------------------------
# Real repositories with no global or system configuration
# ---------------------------------------------------------------------------


def _git(cwd: Path, *args: str) -> str:
    """Git through the shared helper tests/ucg_git.py, loaded here, inside a test's body."""
    if str(_SCRIPTS / "tests") not in sys.path:
        sys.path.insert(0, str(_SCRIPTS / "tests"))
    import ucg_git

    return ucg_git.git(cwd, "-c", "init.defaultBranch=main", *args)


def _repository(path: Path) -> Path:
    """A main checkout with one commit, so a linked worktree can be added."""
    path.mkdir(parents=True)
    _git(path, "init", "-q")
    (path / "sample.txt").write_text("sample\n", encoding="utf-8")
    _git(path, "add", "sample.txt")
    _git(
        path,
        "-c",
        "user.name=Sample Author",
        "-c",
        "user.email=author@example.invalid",
        "-c",
        "commit.gpgsign=false",
        "commit",
        "-q",
        "-m",
        "sample commit",
    )
    return path


def _expected_key(common_dir: Path) -> str:
    """The key computed here, independently of the resolver."""
    text = os.path.normcase(os.path.realpath(common_dir))
    return hashlib.sha256(os.fsencode(text)).hexdigest()[:16]


def _account_home() -> Path:
    import pwd

    return Path(pwd.getpwuid(os.getuid()).pw_dir)


# ---------------------------------------------------------------------------
# The key of a linked worktree
# ---------------------------------------------------------------------------

# Run in a process of its own: every way of starting a process refuses, and the
# only `git` on PATH writes a canary file, so a key that needs git fails.
_KEY_READER = r"""
import json, os, subprocess, sys

def _refuse(*args, **kwargs):
    raise AssertionError("the resolver started a process")

subprocess.Popen = _refuse
for _name in (
    "system", "popen", "fork", "forkpty", "posix_spawn", "posix_spawnp",
    "execv", "execve", "execvp", "execvpe", "execl", "execle", "execlp", "execlpe",
    "spawnv", "spawnve", "spawnvp", "spawnvpe", "spawnl", "spawnle", "spawnlp", "spawnlpe",
):
    if hasattr(os, _name):
        setattr(os, _name, _refuse)

sys.path.insert(0, sys.argv[1])
from lib import ucg_records

out = {}
for start in sys.argv[2:]:
    common_dir = ucg_records.find_common_dir(start)
    out[start] = [str(common_dir), ucg_records.repo_key(common_dir)]
print(json.dumps(out))
"""


def _linked_worktree(tmp_path: Path, layout: str) -> tuple[Path, list[Path]]:
    """The main checkout's `.git` folder and the folders whose key must equal its key."""
    main = _repository(tmp_path / "main-checkout")
    worktree = tmp_path / "linked-worktree"
    _git(main, "worktree", "add", "-q", str(worktree))
    pointer = (worktree / ".git").read_text(encoding="utf-8")
    assert pointer.startswith("gitdir: "), pointer
    admin = Path(pointer[len("gitdir: ") :].strip())
    assert (admin / "commondir").is_file()
    starts = [main, worktree]
    if layout == "worktree-with-an-absolute-commondir":
        (admin / "commondir").write_text(str(main / ".git") + "\n", encoding="utf-8")
    elif layout == "worktree-with-a-relative-gitdir":
        (worktree / ".git").write_text(f"gitdir: {os.path.relpath(admin, worktree)}\n", encoding="utf-8")
    elif layout == "repository-reached-through-a-symlink":
        link = tmp_path / "symlink-to-the-main-checkout"
        link.symlink_to(main, target_is_directory=True)
        starts.append(link)
    elif layout == "from-a-subfolder-of-the-worktree":
        deeper = worktree / "sample-folder" / "deeper"
        deeper.mkdir(parents=True)
        starts.append(deeper)
    return main / ".git", starts


@pytest.mark.parametrize(
    "layout",
    [
        "linked-worktree",
        "worktree-with-an-absolute-commondir",
        "worktree-with-a-relative-gitdir",
        "repository-reached-through-a-symlink",
        "from-a-subfolder-of-the-worktree",
    ],
)
def test_key_same_for_linked_worktree(layout, tmp_path):
    common_dir, starts = _linked_worktree(tmp_path, layout)
    canary = tmp_path / "git-was-started"
    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir()
    fake_git = fake_bin / "git"
    fake_git.write_text(f"#!/bin/sh\ntouch '{canary}'\nexit 1\n", encoding="utf-8")
    fake_git.chmod(0o755)
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env["PATH"] = str(fake_bin)
    env["ULTRACODE_STATE_ROOT"] = str(tmp_path / "moved-base")
    done = subprocess.run(
        [sys.executable, "-I", "-c", _KEY_READER, str(_SCRIPTS), *map(str, starts)],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    assert not canary.exists(), "the key was computed by starting git"
    found = json.loads(done.stdout)
    expected = _expected_key(common_dir)
    assert re.fullmatch(r"[0-9a-f]{16}", expected)
    for start in starts:
        found_dir, key = found[str(start)]
        assert key == expected, f"{start} has key {key}, its main checkout {expected}"
        assert os.path.realpath(found_dir) == os.path.realpath(common_dir)
    # The key names the repository, not the folder the reader started from.
    other = _repository(tmp_path / "another-repository")
    assert _resolver().repo_key(_resolver().find_common_dir(other)) != expected


# ---------------------------------------------------------------------------
# A `.git` the reader does not know
# ---------------------------------------------------------------------------


def _unknown_layout(tmp_path: Path, layout: str) -> Path:
    checkout = tmp_path / "checkout"
    if layout == "separate-git-dir-without-commondir-or-objects":
        # A layout git makes, less its objects/ folder: a gitdir with no commondir file, which git refuses then.
        checkout.parent.mkdir(parents=True, exist_ok=True)
        _git(tmp_path, "init", "-q", f"--separate-git-dir={tmp_path / 'separate.git'}", str(checkout))
        assert not (tmp_path / "separate.git" / "commondir").exists()
        shutil.rmtree(tmp_path / "separate.git" / "objects")
        return checkout
    checkout.mkdir(parents=True)
    dot_git = checkout / ".git"
    if layout == "git-file-without-a-gitdir-line":
        dot_git.write_text("this is not a pointer to a git folder\n", encoding="utf-8")
    elif layout == "gitdir-naming-a-missing-folder":
        dot_git.write_text(f"gitdir: {tmp_path / 'missing-admin-folder'}\n", encoding="utf-8")
    elif layout == "commondir-naming-a-missing-folder":
        admin = tmp_path / "admin-folder"
        admin.mkdir()
        (admin / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
        (admin / "commondir").write_text(str(tmp_path / "missing-common-dir") + "\n", encoding="utf-8")
        dot_git.write_text(f"gitdir: {admin}\n", encoding="utf-8")
    elif layout == "git-folder-without-head":
        dot_git.mkdir()
        (dot_git / "sample.txt").write_text("not a git folder\n", encoding="utf-8")
    elif layout == "git-entry-that-is-a-fifo":
        os.mkfifo(dot_git)
    else:  # pragma: no cover - a table typo
        raise AssertionError(layout)
    return checkout


@pytest.mark.parametrize(
    "layout",
    [
        "git-file-without-a-gitdir-line",
        "gitdir-naming-a-missing-folder",
        "separate-git-dir-without-commondir-or-objects",
        "commondir-naming-a-missing-folder",
        "git-folder-without-head",
        "git-entry-that-is-a-fifo",
    ],
)
def test_unknown_git_layout_refused(layout, tmp_path):
    ucg_records = _resolver()
    checkout = _unknown_layout(tmp_path, layout)
    with pytest.raises(ucg_records.GitLayoutError) as refusal:
        ucg_records.find_common_dir(checkout)
    assert str(refusal.value).strip(), "the refusal carries a reason"


# ---------------------------------------------------------------------------
# Copies of the resolver with one rule changed, each in a folder of its own
# ---------------------------------------------------------------------------

_COPIES = itertools.count()

# The resolver with its layout test removed: no HEAD, objects/ or refs/ looked for.
_LAYOUT_TEST_REMOVED = (('if not os.path.lexists(gitdir / "HEAD"):', "if False:"), ("if missing:", "if False:"))
# A resolver that reads every gitdir as its own common dir.
_EVERY_GITDIR_ITS_OWN_COMMON_DIR = (("if not os.path.lexists(pointer):", "if True:"),)
# A resolver that takes any gitdir with no commondir file as its own common dir.
_GITDIR_WITHOUT_COMMONDIR_TAKEN = (("        common = gitdir\n", "        return Path(os.path.realpath(gitdir))\n"),)


def _resolver_copy(root: Path, mutations: tuple[tuple[str, str], ...]):
    """A copy of the resolver with each anchor replaced, at `root/lib/ucg_records.py`, loaded."""
    source = _RESOLVER_FILE.read_text(encoding="utf-8")
    for anchor, replacement in mutations:
        assert source.count(anchor) == 1, f"{anchor!r} is not one place of lib/ucg_records.py"
        source = source.replace(anchor, replacement)
    (root / "lib").mkdir(parents=True)
    path = root / "lib" / "ucg_records.py"
    path.write_text(source, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(f"ucg_records_copy_{next(_COPIES)}", path)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


# ---------------------------------------------------------------------------
# The refusal of an unknown layout: its Twin, and what it names
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "layout",
    ["git-folder-without-head", "commondir-naming-a-missing-folder", "separate-git-dir-without-commondir-or-objects"],
)
def test_unknown_git_layout_twin(layout, tmp_path, monkeypatch):
    copy = _resolver_copy(tmp_path / "copy", _LAYOUT_TEST_REMOVED)
    # The refusal's own test fails on the copy.
    monkeypatch.setattr(sys.modules[__name__], "_resolver", lambda: copy)
    with pytest.raises(pytest.fail.Exception):
        test_unknown_git_layout_refused(layout, tmp_path / "refusal")
    # The copy returns a common dir for the unknown layout.
    checkout = _unknown_layout(tmp_path / "layout", layout)
    assert isinstance(copy.find_common_dir(checkout), Path)


def _commondir_naming_nothing(base: Path, layout: str) -> Path:
    """A `.git` file naming a gitdir whose commondir names no folder: an empty file, or a folder."""
    checkout = base / "checkout"
    checkout.mkdir(parents=True)
    admin = base / "admin-folder"
    admin.mkdir()
    (admin / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    if layout == "commondir-entry-that-is-a-folder":
        (admin / "commondir").mkdir()
    else:
        (admin / "commondir").write_bytes(b"")
    (checkout / ".git").write_text(f"gitdir: {admin}\n", encoding="utf-8")
    return checkout


# What the refusal says it found, by layout.
_FOUND = {
    "git-entry-that-is-a-fifo": "neither a file nor a folder",
    "git-file-without-a-gitdir-line": "a file with no 'gitdir:' line",
    "gitdir-naming-a-missing-folder": "is no folder",
    "git-folder-without-head": "holds no HEAD",
    "git-folder-with-objects-and-refs-but-no-head": "holds no HEAD",
    "commondir-file-naming-no-folder": "names no folder",
    "commondir-entry-that-is-a-folder": "names no folder",
    "commondir-naming-a-missing-folder": "holds no objects/ and no refs/",
    "separate-git-dir-without-commondir-or-objects": "holds no objects/",
}
_WAY_OUT = "run UCG from the repository's main checkout or one of its linked worktrees"


@pytest.mark.parametrize("layout", list(_FOUND))
def test_unknown_git_layout_names_exit(layout, tmp_path):
    ucg_records = _resolver()
    outer = tmp_path / "outer-repository"
    outer.mkdir()
    _git(outer, "init", "-q")
    if layout.startswith("commondir-file-") or layout.startswith("commondir-entry-"):
        checkout = _commondir_naming_nothing(outer, layout)
    elif layout == "git-folder-with-objects-and-refs-but-no-head":
        checkout = outer / "checkout"
        for name in ("objects", "refs"):
            (checkout / ".git" / name).mkdir(parents=True)
    else:
        checkout = _unknown_layout(outer, layout)
    # The outer repository is one the reader knows: a reader that skipped the unknown `.git` would return it.
    assert ucg_records.find_common_dir(outer) == Path(os.path.realpath(outer / ".git"))
    with pytest.raises(ucg_records.GitLayoutError) as refusal:
        ucg_records.find_common_dir(checkout)
    message = str(refusal.value)
    assert str(checkout / ".git") in message, message
    assert _FOUND[layout] in message, message
    assert _WAY_OUT.lower() in message.lower(), message


# ---------------------------------------------------------------------------
# The layouts git knows, read as git reads them
# ---------------------------------------------------------------------------

# Run in a process of its own, as the key reader above: every way of starting
# a process refuses, so a common dir read by starting git fails.
_LAYOUT_READER = r"""
import json, os, subprocess, sys

def _refuse(*args, **kwargs):
    raise AssertionError("the resolver started a process")

subprocess.Popen = _refuse
for _name in (
    "system", "popen", "fork", "forkpty", "posix_spawn", "posix_spawnp",
    "execv", "execve", "execvp", "execvpe", "execl", "execle", "execlp", "execlpe",
    "spawnv", "spawnve", "spawnvp", "spawnvpe", "spawnl", "spawnle", "spawnlp", "spawnlpe",
):
    if hasattr(os, _name):
        setattr(os, _name, _refuse)

sys.path.insert(0, sys.argv[1])
from lib import ucg_records

out = {}
for start in sys.argv[2:]:
    try:
        common_dir = ucg_records.find_common_dir(start)
    except ucg_records.GitLayoutError as error:
        out[start] = ["refused", str(error)]
    else:
        out[start] = ["read", str(common_dir), ucg_records.repo_key(common_dir)]
print(json.dumps(out))
"""


def _read_without_git(tmp_path: Path, module_root: Path, start: Path) -> list[str]:
    """What the resolver under `module_root` reads at `start`, in a process where git only marks that it ran."""
    canary = tmp_path / "git-was-started"
    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir()
    fake_git = fake_bin / "git"
    fake_git.write_text(f"#!/bin/sh\ntouch '{canary}'\nexit 1\n", encoding="utf-8")
    fake_git.chmod(0o755)
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env["PATH"] = str(fake_bin)
    env["ULTRACODE_STATE_ROOT"] = str(tmp_path / "moved-base")
    done = subprocess.run(
        [sys.executable, "-I", "-c", _LAYOUT_READER, str(module_root), str(start)],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    assert not canary.exists(), "the common dir was read by starting git"
    return json.loads(done.stdout)[str(start)]


def _known_layout(tmp_path: Path, layout: str) -> Path:
    """A checkout in a layout git knows: the folder to start from."""
    source = _repository(tmp_path / "source-repository")
    if layout in ("submodule-checkout", "linked-worktree-of-a-submodule"):
        superproject = _repository(tmp_path / "superproject")
        _git(superproject, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(source), "sample-submodule")
        submodule = superproject / "sample-submodule"
        assert (submodule / ".git").is_file()
        if layout == "submodule-checkout":
            return submodule
        worktree = tmp_path / "submodule-worktree"
        _git(submodule, "worktree", "add", "-q", "--detach", str(worktree))
        return worktree
    if layout == "clone-with-a-separate-git-dir":
        clone = tmp_path / "clone"
        _git(tmp_path, "clone", "-q", f"--separate-git-dir={tmp_path / 'separate.git'}", str(source), str(clone))
        assert (clone / ".git").is_file() and not (tmp_path / "separate.git" / "commondir").exists()
        return clone
    if layout == "git-folder-holding-a-commondir-file":
        worktree = tmp_path / "linked-worktree"
        _git(source, "worktree", "add", "-q", "--detach", str(worktree))
        pointer = (worktree / ".git").read_text(encoding="utf-8")
        admin = Path(pointer[len("gitdir: ") :].strip())
        checkout = tmp_path / "checkout-linking-the-worktree-folder"
        checkout.mkdir()
        (checkout / ".git").symlink_to(admin, target_is_directory=True)
        assert (checkout / ".git").is_dir() and (checkout / ".git" / "commondir").is_file()
        return checkout
    raise AssertionError(layout)  # pragma: no cover - a table typo


def _resolution_problems(read: list[str], git_reads: str) -> list[str]:
    """How the resolver's reading differs from the common dir git gives."""
    if read[0] != "read":
        return [f"refused ({read[1]}), where git reads {git_reads}"]
    problems = []
    if os.path.realpath(read[1]) != git_reads:
        problems.append(f"read {read[1]}, where git reads {git_reads}")
    if read[2] != _expected_key(Path(git_reads)):
        problems.append(f"key {read[2]}, not the key of {git_reads}")
    return problems


_KNOWN_LAYOUTS = [
    "submodule-checkout",
    "linked-worktree-of-a-submodule",
    "clone-with-a-separate-git-dir",
    "git-folder-holding-a-commondir-file",
]


@pytest.mark.parametrize("case", [*_KNOWN_LAYOUTS, "seeded-resolver-reading-every-gitdir-as-its-own-common-dir"])
def test_known_layouts_resolve_as_git_does(case, tmp_path):
    seeded = case.startswith("seeded-")
    layout = "linked-worktree-of-a-submodule" if seeded else case
    start = _known_layout(tmp_path / "layout", layout)
    git_reads = os.path.realpath(os.path.join(start, _git(start, "rev-parse", "--git-common-dir").strip()))
    module_root = _SCRIPTS
    if seeded:
        module_root = tmp_path / "copy"
        _resolver_copy(module_root, _EVERY_GITDIR_ITS_OWN_COMMON_DIR)
    problems = _resolution_problems(_read_without_git(tmp_path, module_root, start), git_reads)
    if seeded:
        assert problems, "the check reported nothing on a resolver that reads every gitdir as its own common dir"
    else:
        assert problems == [], problems


@pytest.mark.parametrize(
    "case", ["linked-worktree-without-its-commondir-file", "seeded-resolver-taking-a-gitdir-without-commondir-as-its-own"]
)
def test_worktree_without_commondir_refused(case, tmp_path):
    main = _repository(tmp_path / "main-checkout")
    worktree = tmp_path / "linked-worktree"
    _git(main, "worktree", "add", "-q", str(worktree))
    pointer = (worktree / ".git").read_text(encoding="utf-8")
    admin = Path(pointer[len("gitdir: ") :].strip())
    (admin / "commondir").unlink()
    # git refuses the worktree there.
    if str(_SCRIPTS / "tests") not in sys.path:
        sys.path.insert(0, str(_SCRIPTS / "tests"))
    import ucg_git

    assert ucg_git.run(worktree, "rev-parse", "--git-common-dir").returncode != 0, "git reads the worktree"
    if case.startswith("seeded-"):
        ucg_records = _resolver_copy(tmp_path / "copy", _GITDIR_WITHOUT_COMMONDIR_TAKEN)
    else:
        ucg_records = _resolver()
    try:
        ucg_records.find_common_dir(worktree)
    except ucg_records.GitLayoutError:
        refused = True
    else:
        refused = False
    if case.startswith("seeded-"):
        assert not refused, "the check reported nothing on a resolver that takes the gitdir as its own common dir"
    else:
        assert refused, "a linked worktree whose commondir file was removed was read"


# ---------------------------------------------------------------------------
# The state root's base
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("case", ["home-variable-pointing-elsewhere", "state-root-variable-moves-the-base"])
def test_state_root_base(case, tmp_path, monkeypatch):
    ucg_records = _resolver()
    repository = _repository(tmp_path / "repository")
    common_dir = ucg_records.find_common_dir(repository)
    assert not (common_dir / "ucg").exists(), "the repository has no pin copy 1"
    key = _expected_key(repository / ".git")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.setenv("HOME", str(elsewhere))
    monkeypatch.setenv("USERPROFILE", str(elsewhere))
    if case == "home-variable-pointing-elsewhere":
        monkeypatch.delenv("ULTRACODE_STATE_ROOT", raising=False)
        base = _account_home() / ".ultracode-goal"
    else:
        base = tmp_path / "state-root-base"
        monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(base))
    assert ucg_records.state_root_base() == base
    root = ucg_records.state_root(common_dir)
    assert root == base / "repos" / key
    assert not root.is_relative_to(elsewhere), "HOME does not choose the state root"
    assert list(elsewhere.iterdir()) == [], "resolving wrote nothing under HOME"


# ---------------------------------------------------------------------------
# The account-home guard of conftest.py
# ---------------------------------------------------------------------------

_GUARD_CASES = [
    "nothing-written-under-a-stand-in-home",
    "a-write-beside-the-owned-folder",
    "seeded-a-new-record-under-the-stand-in-home",
    "seeded-an-append-to-a-log-under-the-stand-in-home",
]


@pytest.mark.parametrize("case", _GUARD_CASES)
def test_account_home_guard_names_a_write(case, tmp_path, account_home_guard):
    home = tmp_path / "stand-in-home"
    owned = home / ".ultracode-goal" / "repos"
    assert account_home_guard.owned_folder(home) == owned
    existing = owned / "0123456789abcdef" / "logs" / "sample.jsonl"
    existing.parent.mkdir(parents=True)
    existing.write_bytes(b'{"schema":1}\n')
    before = account_home_guard.snapshot(home)
    written = None
    if case == "a-write-beside-the-owned-folder":
        (home / ".ultracode-goal" / "health-check-seen.json").write_text("{}\n", encoding="utf-8")
    elif case == "seeded-a-new-record-under-the-stand-in-home":
        written = owned / "fedcba9876543210" / "resolve" / "sample.jsonl"
        written.parent.mkdir(parents=True)
        written.write_bytes(b'{"schema":1}\n')
    elif case == "seeded-an-append-to-a-log-under-the-stand-in-home":
        written = existing
        with existing.open("ab") as log:
            log.write(b'{"schema":1,"note":"appended"}\n')
    message = account_home_guard.report(home, before)
    if written is None:
        assert message is None, message
        # The session fixture compares the account record's home, not HOME.
        if account_home_guard.account_home() is not None:
            assert account_home_guard.account_home() == _account_home()
    else:
        assert message is not None, "a write under the owned folder goes unreported"
        assert str(written) in message
        assert "another session on this machine may have written it" in message


# ---------------------------------------------------------------------------
# Every record kind the resolver serves, and nothing created
# ---------------------------------------------------------------------------

# The registry's rows the resolver serves, by kind, with the home each lies in:
# the state root, or the common dir's `ucg/` folder.
_SERVED = {
    "pin-copy-1": "common-dir",
    "pin-history-copy": "common-dir",
    "old-pin-history-copy": "common-dir",
    "run-history": "common-dir",
    "pin-copy-2": "state-root",
    "pin-history": "state-root",
    "old-pin-history": "state-root",
    "run-record": "state-root",
    "handoff-slot": "state-root",
    "segment-record": "state-root",
    "tip-record": "state-root",
    "tip-rulings": "state-root",
    "gate-worktrees": "state-root",
    "epic-close": "state-root",
    "step-log": "state-root",
    "guard-log": "state-root",
    "queue": "state-root",
    "metrics": "state-root",
    "folder-register": "state-root",
    "key-source-cache": "state-root",
    "privacy-terms": "state-root",
}

# Invented values for each name in braces a record's path takes.
_PARTS = {
    "run_id": "epic-61-20260101T000000Z",
    "segment_id": "seg-20260101T000000Z",
    "name": "sample-entries",
    "date": "20260101",
    "pid": "4242",
    "start_time": "1767225600",
    "command_hash": "0123456789abcdef",
}


def _tree(folder: Path) -> list[str]:
    return sorted(str(path.relative_to(folder)) for path in folder.rglob("*"))


@pytest.mark.parametrize("base", ["base-moved-to-an-empty-home", "base-under-the-account-home"])
def test_resolver_creates_nothing(base, tmp_path, monkeypatch):
    ucg_records = _resolver()
    repository = _repository(tmp_path / "repository")
    home = tmp_path / "empty-home"
    home.mkdir()
    if base == "base-moved-to-an-empty-home":
        monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(home / ".ultracode-goal"))
    else:
        monkeypatch.delenv("ULTRACODE_STATE_ROOT", raising=False)
    before = _tree(tmp_path)
    common_dir = ucg_records.find_common_dir(repository)
    root = ucg_records.state_root(common_dir)
    copies = ucg_records.common_dir_home(common_dir)
    assert copies == common_dir / "ucg"
    assert set(ucg_records.RECORD_KINDS) == set(_SERVED)
    paths = {}
    for kind, home_name in _SERVED.items():
        path = ucg_records.record_path(kind, common_dir, **_PARTS)
        paths[kind] = path
        under = root if home_name == "state-root" else copies
        assert path.is_relative_to(under) and path != under, f"{kind} resolves to {path}, outside {under}"
        assert "{" not in str(path) and "}" not in str(path), path
        # The rows marked as today stay outside the resolver.
        assert path.name != "health-check-seen.json" and not path.name.startswith(".split-"), path
    assert len(set(paths.values())) == len(paths), "two kinds share one path"
    assert _tree(tmp_path) == before, "resolving created a file or a folder"
    assert not root.exists() and not copies.exists()
    if base == "base-under-the-account-home":
        assert root.is_relative_to(_account_home() / ".ultracode-goal" / "repos")
    # The rows marked as today are outside the record-path scan too.
    as_today = (
        "from pathlib import Path\n"
        "SEEN = Path.home() / '.ultracode-goal' / 'health-check-seen.json'\n"
        "def split_record(impl, key):\n"
        "    return impl / f'.split-{key}.json'\n"
    )
    assert _record_path_findings_in_text(as_today, "as_today.py") == []


# ---------------------------------------------------------------------------
# No script builds a record path itself
# ---------------------------------------------------------------------------

# A path of a record the resolver serves, as a run of path components (fnmatch
# patterns) anywhere in a path a script builds: the state roots under the
# account home, each record's folder and name under the state root, and the
# common dir's copies.
_RECORD_PATH_PATTERNS = (
    (".ultracode-goal", "repos"),
    ("pin", "*"),
    ("runs", "*.json"),
    ("runs", "handoff"),
    ("segments", "*"),
    ("tip", "*.jsonl"),
    ("logs", "guard.jsonl"),
    ("logs", "epic-close.jsonl"),
    ("resolve", "step-log.jsonl"),
    ("queue", "items.jsonl"),
    ("metrics", "rows.jsonl"),
    ("privacy", "*"),
    ("privacy-terms.txt",),
    ("ucg", "pin*.json*"),
    ("ucg", "run-history*"),
)
# The variable that moves the state root's base: only the resolver reads it.
_BASE_VARIABLE = "ULTRACODE_STATE_ROOT"

_UNKNOWN = "\0"
_JOINS = {
    "os.path.join",
    "posixpath.join",
    "path.join",
    "join",
    "Path",
    "PurePath",
    "PosixPath",
    "PurePosixPath",
    "pathlib.Path",
    "pathlib.PurePath",
    "pathlib.PosixPath",
    "pathlib.PurePosixPath",
}
_PASS_THROUGH = {"str", "os.fspath", "os.path.abspath", "os.path.normpath", "os.path.realpath", "Path.resolve"}


def _dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return f"{_dotted(node.value)}.{node.attr}"
    return ""


def _constants(tree: ast.AST) -> dict[str, str]:
    """Names bound to one string (or a tuple of strings, read as a path) wherever they are bound."""
    seen: dict[str, set[str]] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        else:
            continue
        text = None
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            text = value.value
        elif isinstance(value, (ast.Tuple, ast.List)) and all(
            isinstance(item, ast.Constant) and isinstance(item.value, str) for item in value.elts
        ):
            text = "/".join(item.value for item in value.elts)
        for target in targets:
            if isinstance(target, ast.Name):
                seen.setdefault(target.id, set()).add(text if text is not None else _UNKNOWN)
    return {name: values.pop() for name, values in seen.items() if len(values) == 1 and _UNKNOWN not in values}


def _text(node: ast.AST, constants: dict[str, str]) -> str:
    """The path an expression builds, with `_UNKNOWN` for each part not known from the source."""
    if isinstance(node, ast.Constant):
        return node.value if isinstance(node.value, str) else _UNKNOWN
    if isinstance(node, ast.JoinedStr):
        return "".join(
            part.value if isinstance(part, ast.Constant) else _text(part.value, constants) for part in node.values
        )
    if isinstance(node, ast.Name):
        return constants.get(node.id, _UNKNOWN)
    if isinstance(node, (ast.Tuple, ast.List)):
        return "/".join(_text(item, constants) for item in node.elts)
    if isinstance(node, ast.Starred):
        return _text(node.value, constants)
    if isinstance(node, ast.BinOp):
        if isinstance(node.op, ast.Div):
            return f"{_text(node.left, constants)}/{_text(node.right, constants)}"
        if isinstance(node.op, ast.Add):
            return _text(node.left, constants) + _text(node.right, constants)
        if isinstance(node.op, ast.Mod) and isinstance(node.left, ast.Constant) and isinstance(node.left.value, str):
            return re.sub(r"%[-#0 +]*\d*(?:\.\d+)?[a-zA-Z]", _UNKNOWN, node.left.value)
        return _UNKNOWN
    if isinstance(node, ast.Call):
        name = _dotted(node.func)
        if name in _JOINS or name.endswith(".joinpath"):
            parts = [_text(arg, constants) for arg in node.args]
            if name.endswith(".joinpath"):
                parts.insert(0, _text(node.func.value, constants))
            return "/".join(parts)
        if name in _PASS_THROUGH and node.args:
            return _text(node.args[0], constants)
        if isinstance(node.func, ast.Attribute) and node.func.attr == "format":
            base = node.func.value
            if isinstance(base, ast.Constant) and isinstance(base.value, str):
                return re.sub(r"\{[^{}]*\}", _UNKNOWN, base.value)
        return _UNKNOWN
    return _UNKNOWN


def _component_matches(component: str, pattern: str) -> bool:
    # An unknown part stands for some text: "x" fills it, so "\0.jsonl" reads as a .jsonl name.
    return fnmatch.fnmatchcase(component.replace(_UNKNOWN, "x"), pattern)


def _matches(components: list[str], pattern: tuple[str, ...]) -> bool:
    width = len(pattern)
    return any(
        all(_component_matches(components[start + i], pattern[i]) for i in range(width))
        for start in range(len(components) - width + 1)
    )


def _docstrings(tree: ast.AST) -> set[int]:
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                found.add(id(first.value))
    return found


def _record_path_findings_in_text(source: str, name: str) -> list[str]:
    tree = ast.parse(source, filename=name)
    constants = _constants(tree)
    skip = _docstrings(tree)
    findings = set()
    for node in ast.walk(tree):
        if id(node) in skip or not isinstance(node, (ast.Constant, ast.JoinedStr, ast.BinOp, ast.Call)):
            continue
        if isinstance(node, ast.Constant) and not isinstance(node.value, str):
            continue
        text = _text(node, constants)
        if _BASE_VARIABLE in text:
            findings.add(f"{name}:{node.lineno}: reads {_BASE_VARIABLE}")
            continue
        components = [part for part in text.split("/") if part]
        for pattern in _RECORD_PATH_PATTERNS:
            if _matches(components, pattern):
                findings.add(f"{name}:{node.lineno}: builds {'/'.join(pattern)}")
                break
    return sorted(findings)


def _record_path_findings(root: Path, resolver: Path | None) -> list[str]:
    """Every record path a Python file under `root` builds, the resolver's own file and tests left out."""
    findings = []
    for path in sorted(root.rglob("*.py")):
        relative = path.relative_to(root)
        if "tests" in relative.parts[:-1] or (resolver is not None and path == resolver):
            continue
        findings += _record_path_findings_in_text(path.read_text(encoding="utf-8"), relative.as_posix())
    return findings


# Lines a seeded copy of a script gains, each building a record path itself.
_SEEDED_BUILDS = {
    "seeded-state-root-from-the-account-home": (
        "def _sample_state_root(key):\n"
        "    import pwd\n"
        "    return Path(pwd.getpwuid(os.getuid()).pw_dir) / '.ultracode-goal' / 'repos' / key\n"
    ),
    "seeded-step-log-joined-with-os-path": (
        "def _sample_step_log(root):\n"
        "    return os.path.join(root, 'resolve', 'step-log.jsonl')\n"
    ),
    "seeded-tip-record-in-an-f-string": (
        "def _sample_tip(root, segment):\n"
        "    return f'{root}/tip/{segment}.jsonl'\n"
    ),
    "seeded-guard-log-through-a-module-constant": (
        "_SAMPLE_LOG = 'guard.jsonl'\n"
        "def _sample_guard_log(root):\n"
        "    return Path(root) / 'logs' / _SAMPLE_LOG\n"
    ),
    "seeded-base-read-from-the-state-root-variable": (
        "def _sample_base():\n"
        "    return os.environ.get('ULTRACODE_STATE_ROOT')\n"
    ),
    "seeded-pin-copy-in-the-common-dir": (
        "def _sample_pin(common_dir):\n"
        "    return Path(common_dir).joinpath('ucg', 'pin.json')\n"
    ),
}


@pytest.mark.parametrize("case", ["the-real-tree", *_SEEDED_BUILDS])
def test_no_script_builds_record_paths(case, tmp_path):
    if case == "the-real-tree":
        findings = _record_path_findings(_SKILLS, _RESOLVER_FILE)
        assert findings == [], "a record path built outside lib/ucg_records.py:\n" + "\n".join(findings)
        # The scan reads the scripts: it is not passing on an empty folder.
        assert (_SKILLS / "ultracode-goal" / "scripts" / "red_ids.py").is_file()
        return
    copy_root = tmp_path / "skills"
    copy = copy_root / "ultracode-goal" / "scripts" / "red_ids.py"
    copy.parent.mkdir(parents=True)
    original = (_SCRIPTS / "red_ids.py").read_text(encoding="utf-8")
    assert _record_path_findings_in_text(original, "red_ids.py") == []
    copy.write_text(original + "\n\n" + _SEEDED_BUILDS[case], encoding="utf-8")
    added_from = original.count("\n") + 3
    findings = _record_path_findings(copy_root, None)
    assert findings, f"the scan misses {case}"
    lines = {int(finding.split(":")[1]) for finding in findings}
    assert all(line >= added_from for line in lines), findings
    assert all(finding.startswith("ultracode-goal/scripts/red_ids.py:") for finding in findings), findings
