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
walks up from the real path of the folder it starts from, takes its base from
the home folder of the OS account record (or ULTRACODE_STATE_ROOT, which must
be an absolute path), refuses a base it cannot place with a named error, and
never creates a folder. The layout refusal is also
shown to fail on copies of the resolver with one rule changed, each written
and loaded in a temporary folder.

Three tests here check that something stays as it is, and so run on a tree
that does not hold the resolver: the account-home guard of conftest.py (its
comparison on a stand-in home, and a child pytest session running conftest.py
itself with the account record's home a stand-in folder), its guard of the
folder of UCG's copies in the git common dir of the checkout the suite runs
from (the common dir it reads for each layout, and a child session in a
repository of its own), and the
source scan that finds a record path built outside the resolver, whose
patterns stand in this file; a name in a path stands for every value the file
binds it to. The scan leaves out the resolver's own file and, in each hook,
the text between the fence lines of the hook's copy of the resolver; a copy
of each hook that builds a record path outside those fences is reported.
Every other test loads the resolver inside its own body, never at import
time.

Once pin copy 1 exists, the state root is the one it names while it names the
current common dir; while it names another (a moved or a copied repository
folder), `<base>/repos/<key>/` for the current common dir, `<base>` being the
folder its state-root path lies under; and while it cannot be read, the base a
repository with no pin copy 1 gets. The refusals of the base name their way
out, which a copy of the resolver whose message drops it fails to.

One test is of no path: how deep a JSON text nests before a reader calls it
nested too deep, told by the text alone.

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
import types
from pathlib import Path

import pytest

# The guard of conftest.py is run in a child pytest session of its own.
pytest_plugins = ["pytester"]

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


def _stand_in_account(monkeypatch, home: Path | None) -> None:
    """The account database answers with a record whose home is `home`, or with no record when None."""
    import pwd

    def getpwuid(uid):
        if home is None:
            raise KeyError(f"getpwuid(): uid not found: {uid}")
        return types.SimpleNamespace(pw_dir=str(home), pw_uid=uid)

    monkeypatch.setattr(pwd, "getpwuid", getpwuid)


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
    if layout == "repository-reached-through-a-symlink":
        # repo_key resolves the path it is given: a common dir named through the symlink keys as the real one.
        link = starts[-1]
        assert link.is_symlink()
        assert _resolver().repo_key(link / ".git") == expected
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
    if layout in ("symlink-to-a-subfolder-under-an-outer-repository", "symlink-to-a-subfolder-outside-any-repository"):
        (source / "sample-package").mkdir()
        links = tmp_path / "links"
        if layout == "symlink-to-a-subfolder-under-an-outer-repository":
            links = _repository(tmp_path / "outer-repository")
        else:
            links.mkdir()
        link = links / "sample-project"
        link.symlink_to(source / "sample-package", target_is_directory=True)
        return link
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
    "symlink-to-a-subfolder-under-an-outer-repository",
    "symlink-to-a-subfolder-outside-any-repository",
]


@pytest.mark.parametrize("case", [*_KNOWN_LAYOUTS, "seeded-resolver-reading-every-gitdir-as-its-own-common-dir"])
def test_known_layouts_resolve_as_git_does(case, tmp_path):
    seeded = case.startswith("seeded-")
    layout = "linked-worktree-of-a-submodule" if seeded else case
    start = _known_layout(tmp_path / "layout", layout)
    git_reads = os.path.realpath(_git(start, "rev-parse", "--path-format=absolute", "--git-common-dir").strip())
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
    # The account record's home is a stand-in folder, never the real one.
    account = tmp_path / "account-home"
    _stand_in_account(monkeypatch, account)
    if case == "home-variable-pointing-elsewhere":
        monkeypatch.delenv("ULTRACODE_STATE_ROOT", raising=False)
        base = account / ".ultracode-goal"
    else:
        base = tmp_path / "state-root-base"
        monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(base))
    assert ucg_records.state_root_base() == base
    root = ucg_records.state_root(common_dir)
    assert root == base / "repos" / key
    assert not root.is_relative_to(elsewhere), "HOME does not choose the state root"
    assert list(elsewhere.iterdir()) == [], "resolving wrote nothing under HOME"
    assert not account.exists(), "resolving created the account home"


# Values of ULTRACODE_STATE_ROOT that are not absolute paths.
_NOT_ABSOLUTE = {"relative-path": "sample-state", "dot-relative-path": "./sample-state", "tilde-path": "~/sample-state"}


@pytest.mark.parametrize("case", [*_NOT_ABSOLUTE, "no-account-record"])
def test_state_root_base_refused(case, tmp_path, monkeypatch):
    """A base that would land somewhere else for each process, or nowhere, is refused with a named error."""
    ucg_records = _resolver()
    common_dir = ucg_records.find_common_dir(_repository(tmp_path / "repository"))
    monkeypatch.chdir(tmp_path)
    if case == "no-account-record":
        monkeypatch.delenv("ULTRACODE_STATE_ROOT", raising=False)
        _stand_in_account(monkeypatch, None)
        words = [f"user id {os.getuid()}", "run UCG as a user the account database holds"]
        with pytest.raises(ucg_records.StateRootError) as refusal:
            ucg_records.account_home()
        assert all(word in str(refusal.value) for word in words), refusal.value
    else:
        value = _NOT_ABSOLUTE[case]
        monkeypatch.setenv("ULTRACODE_STATE_ROOT", value)
        words = ["ULTRACODE_STATE_ROOT", repr(value), "not an absolute path"]
    for resolve in (ucg_records.state_root_base, lambda: ucg_records.state_root(common_dir), lambda: ucg_records.record_path("guard-log", common_dir)):
        with pytest.raises(ucg_records.StateRootError) as refusal:
            resolve()
        assert all(word in str(refusal.value) for word in words), refusal.value
    # Records in the common dir's own folder need no base.
    assert ucg_records.record_path("pin-copy-1", common_dir) == common_dir / "ucg" / "pin.json"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["repository"], "a refused base created a folder"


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


# A test the child session runs: it writes under the stand-in home's owned folder, or beside it, or nothing.
_CHILD_TEST = """
from pathlib import Path

HOME = Path({home!r})


def test_sample():
    owned = HOME / ".ultracode-goal" / "repos"
    if {write!r} == "a-record":
        path = owned / "fedcba9876543210" / "resolve" / "sample.jsonl"
        path.parent.mkdir(parents=True)
        path.write_bytes(b'{{"schema":1}}\\n')
    elif {write!r} == "beside-the-owned-folder":
        (HOME / ".ultracode-goal").mkdir()
        (HOME / ".ultracode-goal" / "health-check-seen.json").write_text("{{}}\\n", encoding="utf-8")
"""

# Each case: what the child's test writes, and whether the account database holds a record for the user.
_SESSION_CASES = {
    "child-session-writing-nothing": ("nothing", True),
    "child-session-writing-beside-the-owned-folder": ("beside-the-owned-folder", True),
    "child-session-with-no-account-record": ("a-record", False),
    "seeded-child-session-writing-a-record-under-the-stand-in-home": ("a-record", True),
}


@pytest.mark.parametrize("case", list(_SESSION_CASES))
def test_session_guard_fails_a_run_that_writes_under_the_account_home(case, tmp_path, monkeypatch, pytester):
    """The real conftest.py, in a child session whose account record's home is a stand-in folder."""
    write, has_record = _SESSION_CASES[case]
    home = tmp_path / "stand-in-home"
    home.mkdir()
    _stand_in_account(monkeypatch, home if has_record else None)
    pytester.makeconftest((Path(__file__).resolve().parent / "conftest.py").read_text(encoding="utf-8"))
    pytester.makepyfile(test_sample=_CHILD_TEST.format(home=str(home), write=write))
    result = pytester.runpytest_inprocess("-p", "no:cacheprovider")
    output = result.stdout.str()
    if case.startswith("seeded-"):
        written = home / ".ultracode-goal" / "repos" / "fedcba9876543210" / "resolve" / "sample.jsonl"
        result.assert_outcomes(passed=1, errors=1)
        assert str(written) in output and "another session on this machine may have written it" in output, output
    else:
        # No record: no account home to compare, so the run passes whatever it writes.
        result.assert_outcomes(passed=1)
        assert result.ret == 0, output


# ---------------------------------------------------------------------------
# The checkout's guard of conftest.py
# ---------------------------------------------------------------------------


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
def test_checkout_guard_reads_the_common_dir(layout, tmp_path, checkout_guard):
    """The guard reads the common dir git reads, from the main checkout and from each linked worktree's folder."""
    common_dir, starts = _linked_worktree(tmp_path, layout)
    for start in starts:
        git_reads = os.path.realpath(_git(start, "rev-parse", "--path-format=absolute", "--git-common-dir").strip())
        assert os.path.realpath(common_dir) == git_reads, start
        assert os.path.realpath(checkout_guard.common_dir(start)) == git_reads, start
    outside = tmp_path / "not-a-checkout"
    outside.mkdir()
    assert checkout_guard.common_dir(outside) is None


# A test the child session runs: it writes under the common dir's `ucg/` folder, beside it, or nothing.
_CHECKOUT_CHILD_TEST = """
from pathlib import Path

COMMON = Path({common!r})


def test_sample():
    if {write!r} == "a-pin-copy":
        (COMMON / "ucg").mkdir(exist_ok=True)
        (COMMON / "ucg" / "pin.json").write_text("{{}}\\n", encoding="utf-8")
    elif {write!r} == "an-append":
        with (COMMON / "ucg" / "pin-history.jsonl").open("a", encoding="utf-8") as history:
            history.write('{{"schema":1,"note":"appended"}}\\n')
    elif {write!r} == "beside-the-ucg-folder":
        (COMMON / "sample-beside.txt").write_text("sample\\n", encoding="utf-8")
"""

# Each case: what the child's test writes, whether its folder is a checkout, and whether the common dir's `ucg` is a
# link to a folder elsewhere, through which the pin library writes.
_CHECKOUT_SESSION_CASES = {
    "child-session-writing-nothing": ("nothing", True, False),
    "child-session-writing-beside-the-ucg-folder": ("beside-the-ucg-folder", True, False),
    "child-session-outside-a-checkout": ("a-pin-copy", False, False),
    "child-session-writing-nothing-with-a-linked-ucg-folder": ("nothing", True, True),
    "seeded-child-session-writing-a-pin-copy": ("a-pin-copy", True, False),
    "seeded-child-session-appending-to-the-pin-history": ("an-append", True, False),
    "seeded-child-session-writing-a-pin-copy-through-a-linked-ucg-folder": ("a-pin-copy", True, True),
    "seeded-child-session-appending-through-a-linked-ucg-folder": ("an-append", True, True),
}


@pytest.mark.parametrize("case", list(_CHECKOUT_SESSION_CASES))
def test_session_guard_fails_a_run_that_writes_under_the_checkouts_common_dir(case, tmp_path, monkeypatch, pytester):
    """The real conftest.py, in a child session whose folder is a repository of its own, or no checkout."""
    write, checkout, linked = _CHECKOUT_SESSION_CASES[case]
    home = tmp_path / "stand-in-home"
    home.mkdir()
    _stand_in_account(monkeypatch, home)
    if checkout:
        _git(pytester.path, "init", "-q")
        common = pytester.path / ".git"
        folder = tmp_path / "sample-ucg-elsewhere" if linked else common / "ucg"
        folder.mkdir()
        (folder / "pin-history.jsonl").write_text('{"schema":1}\n', encoding="utf-8")
        if linked:
            os.symlink(folder, common / "ucg")
    else:
        common = pytester.path / "a-folder-of-no-checkout"
        common.mkdir()
    pytester.makeconftest((Path(__file__).resolve().parent / "conftest.py").read_text(encoding="utf-8"))
    pytester.makepyfile(test_sample=_CHECKOUT_CHILD_TEST.format(common=str(common), write=write))
    result = pytester.runpytest_inprocess("-p", "no:cacheprovider")
    output = result.stdout.str()
    if case.startswith("seeded-"):
        written = common / "ucg" / ("pin.json" if write == "a-pin-copy" else "pin-history.jsonl")
        result.assert_outcomes(passed=1, errors=1)
        assert str(written) in output and "another session on this machine may have written it" in output, output
    else:
        result.assert_outcomes(passed=1)
        assert result.ret == 0, output


# ---------------------------------------------------------------------------
# Every record kind the resolver serves, and nothing created
# ---------------------------------------------------------------------------

# The registry's rows the resolver serves, by kind: the home each lies in (the
# state root, or the common dir's `ucg/` folder) and its path below that home,
# with the invented parts below filled in.
_SERVED = {
    "pin-copy-1": ("common-dir", "pin.json"),
    "pin-history-copy": ("common-dir", "pin-history.jsonl"),
    "old-pin-history-copy": ("common-dir", "pin-history-20260101.jsonl"),
    "run-history": ("common-dir", "run-history.jsonl"),
    "pin-copy-2": ("state-root", "pin/pin.json"),
    "pin-history": ("state-root", "pin/history.jsonl"),
    "old-pin-history": ("state-root", "pin/history-20260101.jsonl"),
    "run-record": ("state-root", "runs/epic-61-20260101T000000Z.json"),
    "handoff-slot": ("state-root", "runs/handoff/4242-1767225600-0123456789abcdef.json"),
    "segment-record": ("state-root", "segments/seg-20260101T000000Z/sample-entries.jsonl"),
    "tip-record": ("state-root", "tip/seg-20260101T000000Z.jsonl"),
    "tip-rulings": ("state-root", "tip/rulings.jsonl"),
    "gate-worktrees": ("state-root", "tip/gate-worktrees.jsonl"),
    "epic-close": ("state-root", "logs/epic-close.jsonl"),
    "step-log": ("state-root", "resolve/step-log.jsonl"),
    "guard-log": ("state-root", "logs/guard.jsonl"),
    "queue": ("state-root", "queue/items.jsonl"),
    "metrics": ("state-root", "metrics/rows.jsonl"),
    "folder-register": ("state-root", "privacy/folders.jsonl"),
    "key-source-cache": ("state-root", "privacy/key-sources.jsonl"),
    "privacy-terms": ("state-root", "privacy-terms.txt"),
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
        # The account record's home is the empty stand-in: a resolver that creates folders writes them there.
        monkeypatch.delenv("ULTRACODE_STATE_ROOT", raising=False)
        _stand_in_account(monkeypatch, home)
    before = _tree(tmp_path)
    common_dir = ucg_records.find_common_dir(repository)
    root = ucg_records.state_root(common_dir)
    copies = ucg_records.common_dir_home(common_dir)
    assert copies == common_dir / "ucg"
    assert set(ucg_records.RECORD_KINDS) == set(_SERVED)
    paths = {}
    for kind, (home_name, relative) in _SERVED.items():
        path = ucg_records.record_path(kind, common_dir, **_PARTS)
        paths[kind] = path
        under = root if home_name == "state-root" else copies
        assert path == under / relative, f"{kind} resolves to {path}, not to {relative} under {under}"
        assert "{" not in str(path) and "}" not in str(path), path
        # The rows marked as today stay outside the resolver.
        assert path.name != "health-check-seen.json" and not path.name.startswith(".split-"), path
    assert len(set(paths.values())) == len(paths), "two kinds share one path"
    assert _tree(tmp_path) == before, "resolving created a file or a folder"
    assert not root.exists() and not copies.exists()
    if base == "base-under-the-account-home":
        assert root == home / ".ultracode-goal" / "repos" / _expected_key(repository / ".git")
    # A part that names another record's fixed path is refused: a tip record named like the rulings.
    with pytest.raises(ValueError, match="another record's path"):
        ucg_records.record_path("tip-record", common_dir, segment_id="rulings")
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
_PASS_THROUGH = {
    "str",
    "os.fspath",
    "os.path.abspath",
    "os.path.normpath",
    "os.path.realpath",
    "os.path.expanduser",
    "Path.resolve",
    "Path.expanduser",
}
# A method that hands back the path it is called on, absolute or with `~` expanded.
_SAME_PATH_METHODS = {"resolve", "expanduser", "absolute", "as_posix"}
# A separator whose `join` builds a path: "/" or the system's.
_SEPARATORS = {"os.sep", "os.path.sep", "posixpath.sep"}
# At most this many texts are kept for one expression: enough for every binding of a name in a script.
_MOST_TEXTS = 64


def _dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return f"{_dotted(node.value)}.{node.attr}"
    return ""


def _product(*choices: set[str], join: str = "") -> set[str]:
    """Each way of picking one text from each set, joined by `join`, at most `_MOST_TEXTS` of them."""
    found = {join.join(parts) for parts in itertools.islice(itertools.product(*map(sorted, choices)), _MOST_TEXTS)}
    return found or {_UNKNOWN}


class _Paths:
    """The paths an expression of one file can build: a name stands for every value it is bound to in the file."""

    def __init__(self, tree: ast.AST):
        self.bound: dict[str, list[ast.AST]] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                targets, value = node.targets, node.value
            elif isinstance(node, (ast.AnnAssign, ast.NamedExpr)) and node.value is not None:
                targets, value = [node.target], node.value
            else:
                continue
            for target in targets:
                if isinstance(target, ast.Name):
                    self.bound.setdefault(target.id, []).append(value)
        self.names: dict[str, set[str]] = {}

    def name(self, name: str) -> set[str]:
        if name not in self.names:
            # A name met again while its own values are worked out stands for some text.
            self.names[name] = {_UNKNOWN}
            found: set[str] = set()
            for value in self.bound.get(name, ()):
                found |= self.texts(value)
            self.names[name] = set(sorted(found)[:_MOST_TEXTS]) or {_UNKNOWN}
        return self.names[name]

    def texts(self, node: ast.AST) -> set[str]:
        """Every path the expression can build, with `_UNKNOWN` for each part not known from the source."""
        if isinstance(node, ast.Constant):
            return {node.value if isinstance(node.value, str) else _UNKNOWN}
        if isinstance(node, ast.JoinedStr):
            return _product(*({part.value} if isinstance(part, ast.Constant) else self.texts(part.value) for part in node.values))
        if isinstance(node, ast.Name):
            return self.name(node.id)
        if isinstance(node, (ast.Tuple, ast.List)):
            return _product(*(self.texts(item) for item in node.elts), join="/")
        if isinstance(node, ast.Starred):
            return self.texts(node.value)
        if isinstance(node, ast.BinOp):
            if isinstance(node.op, ast.Div):
                return _product(self.texts(node.left), self.texts(node.right), join="/")
            if isinstance(node.op, ast.Add):
                return _product(self.texts(node.left), self.texts(node.right))
            if isinstance(node.op, ast.Mod) and isinstance(node.left, ast.Constant) and isinstance(node.left.value, str):
                return {re.sub(r"%[-#0 +]*\d*(?:\.\d+)?[a-zA-Z]", _UNKNOWN, node.left.value)}
            return {_UNKNOWN}
        if isinstance(node, ast.Call):
            return self._call(node)
        return {_UNKNOWN}

    def _call(self, node: ast.Call) -> set[str]:
        name = _dotted(node.func)
        if name in _JOINS or name.endswith(".joinpath"):
            parts = [self.texts(arg) for arg in node.args]
            if name.endswith(".joinpath"):
                parts.insert(0, self.texts(node.func.value))
            return _product(*parts, join="/")
        if name in _PASS_THROUGH and node.args:
            return self.texts(node.args[0])
        if not isinstance(node.func, ast.Attribute):
            return {_UNKNOWN}
        method, owner = node.func.attr, node.func.value
        if method in _SAME_PATH_METHODS and not node.args:
            return self.texts(owner)
        if method == "join" and len(node.args) == 1:
            separator = "/" if _dotted(owner) in _SEPARATORS else None
            if isinstance(owner, ast.Constant) and isinstance(owner.value, str):
                separator = owner.value
            if separator is not None:
                items = node.args[0]
                if isinstance(items, (ast.Tuple, ast.List)):
                    return _product(*(self.texts(item) for item in items.elts), join=separator)
                return self.texts(items) if separator == "/" else {_UNKNOWN}
        if method == "format" and isinstance(owner, ast.Constant) and isinstance(owner.value, str):
            return {re.sub(r"\{[^{}]*\}", _UNKNOWN, owner.value)}
        return {_UNKNOWN}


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


def _record_path_finding(texts: set[str]) -> str | None:
    """What a path among `texts` does that only the resolver does, or None."""
    for text in sorted(texts):
        if _BASE_VARIABLE in text:
            return f"reads {_BASE_VARIABLE}"
        components = [part for part in text.split("/") if part]
        for pattern in _RECORD_PATH_PATTERNS:
            if _matches(components, pattern):
                return f"builds {'/'.join(pattern)}"
    return None


def _record_path_findings_in_text(source: str, name: str) -> list[str]:
    tree = ast.parse(source, filename=name)
    paths = _Paths(tree)
    skip = _docstrings(tree)
    findings = set()
    for node in ast.walk(tree):
        if id(node) in skip or not isinstance(node, (ast.Constant, ast.JoinedStr, ast.BinOp, ast.Call)):
            continue
        if isinstance(node, ast.Constant) and not isinstance(node.value, str):
            continue
        finding = _record_path_finding(paths.texts(node))
        if finding is not None:
            findings.add(f"{name}:{node.lineno}: {finding}")
    return sorted(findings)


# The fence lines between which each hook holds its copy of the resolver, which imports nothing of UCG's.
_COPY_BEGIN = "# --- ucg_records copy begin"
_COPY_END = "# --- ucg_records copy end"


def _without_resolver_copy(source: str) -> str:
    """A hook's source with each line between its resolver fences left empty, so every other line keeps its number."""
    kept, inside = [], False
    for line in source.split("\n"):
        if line.startswith(_COPY_END):
            inside = False
        kept.append("" if inside else line)
        if line.startswith(_COPY_BEGIN):
            inside = True
    return "\n".join(kept)


def _record_path_findings(root: Path, resolver: Path | None) -> list[str]:
    """Every record path a Python file under `root` builds, the resolver's own file, each hook's copy of it and tests
    left out."""
    findings = []
    for path in sorted(root.rglob("*.py")):
        relative = path.relative_to(root)
        if "tests" in relative.parts[:-1] or (resolver is not None and path == resolver):
            continue
        source = path.read_text(encoding="utf-8")
        if relative.parts[-2:-1] == ("hooks",):
            source = _without_resolver_copy(source)
        findings += _record_path_findings_in_text(source, relative.as_posix())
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
    "seeded-step-log-built-over-two-statements": (
        "def _sample_step_log(root):\n"
        "    resolve = root / 'resolve'\n"
        "    return resolve / 'step-log.jsonl'\n"
    ),
    "seeded-state-roots-built-over-two-statements": (
        "def _sample_state_root(home, key):\n"
        "    base = home / '.ultracode-goal'\n"
        "    return base / 'repos' / key\n"
    ),
    "seeded-guard-log-joined-with-a-slash": (
        "def _sample_guard_log(root):\n"
        "    return '/'.join([root, 'logs', 'guard.jsonl'])\n"
    ),
    "seeded-guard-log-joined-with-the-system-separator": (
        "def _sample_guard_log(root):\n"
        "    return os.sep.join([root, 'logs', 'guard.jsonl'])\n"
    ),
    "seeded-state-roots-under-an-expanded-home": (
        "def _sample_state_roots():\n"
        "    return Path('~/.ultracode-goal').expanduser() / 'repos'\n"
    ),
}


# Each hook's seeded copy, which builds the segment record's path outside its resolver fences.
_SEEDED_HOOK_BUILDS = {
    "seeded-guard-building-a-segment-record-path-outside-its-resolver-copy": "hooks/guard_pretooluse.py",
    "seeded-stop-hook-building-a-segment-record-path-outside-its-resolver-copy": "hooks/budget_stop.py",
}
_HOOK_BUILD = (
    "def _sample_segment_record(state_root, segment):\n"
    "    return Path(state_root) / 'segments' / segment / 'segment.jsonl'\n"
)


@pytest.mark.parametrize("case", ["the-real-tree", *_SEEDED_BUILDS, *_SEEDED_HOOK_BUILDS])
def test_no_script_builds_record_paths(case, tmp_path):
    if case == "the-real-tree":
        findings = _record_path_findings(_SKILLS, _RESOLVER_FILE)
        assert findings == [], "a record path built outside lib/ucg_records.py:\n" + "\n".join(findings)
        # The scan reads the scripts: it is not passing on an empty folder.
        assert (_SKILLS / "ultracode-goal" / "scripts" / "red_ids.py").is_file()
        return
    script = _SEEDED_HOOK_BUILDS.get(case, "red_ids.py")
    copy_root = tmp_path / "skills"
    copy = copy_root / "ultracode-goal" / "scripts" / script
    copy.parent.mkdir(parents=True)
    original = (_SCRIPTS / script).read_text(encoding="utf-8")
    copy.write_text(original, encoding="utf-8")
    assert _record_path_findings(copy_root, None) == []
    copy.write_text(original + "\n\n" + _SEEDED_BUILDS.get(case, _HOOK_BUILD), encoding="utf-8")
    added_from = original.count("\n") + 3
    findings = _record_path_findings(copy_root, None)
    assert findings, f"the scan misses {case}"
    lines = {int(finding.split(":")[1]) for finding in findings}
    assert all(line >= added_from for line in lines), findings
    assert all(finding.startswith(f"ultracode-goal/scripts/{script}:") for finding in findings), findings


# ---------------------------------------------------------------------------
# The state root read from pin copy 1
# ---------------------------------------------------------------------------

# An invented segment id, as pin copy 1 records the segment that wrote it.
_PINNED_SEGMENT = "seg-20260101T000000Z"


def _write_pin_copy_1(common_dir: Path, fields: dict) -> Path:
    """Pin copy 1 as the segment launch writes it, in the common dir's own folder: `fields` among its keys."""
    path = _resolver().record_path("pin-copy-1", common_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"schema": 1, "segment": _PINNED_SEGMENT, **fields}) + "\n", encoding="utf-8")
    return path


# Pin copy 1 readable and naming the current common dir: what ULTRACODE_STATE_ROOT says then.
_CURRENT_PIN = {
    "pin-copy-1-naming-the-current-common-dir-the-variable-naming-another-base": "another-base",
    "pin-copy-1-naming-the-current-common-dir-the-variable-unset": None,
    "pin-copy-1-naming-the-current-common-dir-the-variable-not-absolute": "sample-state",
}
# Pin copy 1 that cannot be read, by what stands there; the base is then the variable's.
_UNREADABLE_PIN = [
    "pin-copy-1-not-json",
    "pin-copy-1-no-json-object",
    "pin-copy-1-a-folder",
    "pin-copy-1-without-a-state-root",
    "pin-copy-1-naming-a-state-root-that-is-not-absolute",
    "pin-copy-1-without-the-common-dir-it-serves",
]
# A copy of the resolver with one rule changed, and the case it runs.
_SEEDED_PIN_READS = {
    "seeded-resolver-taking-the-account-home-while-pin-copy-1-cannot-be-read": (
        (("moved = os.environ.get(STATE_ROOT_VARIABLE)", "moved = None"),),
        "pin-copy-1-not-json",
    ),
}


def _pin_copy_1_scenario(ucg_records, case: str, tmp_path: Path, monkeypatch) -> tuple[Path, Path]:
    """Set the case up: the common dir to resolve, and the state root it must resolve to."""
    first_base = tmp_path / "first-launch-base"
    variable_base = tmp_path / "another-base"
    account = tmp_path / "account-home"
    _stand_in_account(monkeypatch, account)
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(variable_base))
    repository = _repository(tmp_path / "first-folder")
    common_dir = ucg_records.find_common_dir(repository)
    recorded = first_base / "repos" / _expected_key(common_dir)
    if case in _CURRENT_PIN:
        # The state root pin copy 1 names, taken as it is: not the key's folder under the base it lies under.
        named = first_base / "repos" / "sample-recorded-key"
        _write_pin_copy_1(common_dir, {"common_dir": str(common_dir), "state_root": str(named)})
        value = _CURRENT_PIN[case]
        if value is None:
            monkeypatch.delenv("ULTRACODE_STATE_ROOT")
        elif value != "another-base":
            monkeypatch.setenv("ULTRACODE_STATE_ROOT", value)
        return common_dir, named
    if case in ("moved-repository-folder", "copied-repository-folder"):
        _write_pin_copy_1(common_dir, {"common_dir": str(common_dir), "state_root": str(recorded)})
        other = tmp_path / "second-folder"
        if case == "moved-repository-folder":
            repository.rename(other)
        else:
            shutil.copytree(repository, other, symlinks=True)
        current = ucg_records.find_common_dir(other)
        assert current != common_dir
        # The base pin copy 1's state-root path lies under, the key the current common dir's.
        return current, first_base / "repos" / _expected_key(current)
    path = ucg_records.record_path("pin-copy-1", common_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    if case == "pin-copy-1-not-json":
        path.write_bytes(b"{this is no record\n")
    elif case == "pin-copy-1-no-json-object":
        path.write_text(json.dumps([str(common_dir), str(recorded)]) + "\n", encoding="utf-8")
    elif case == "pin-copy-1-a-folder":
        path.mkdir()
    elif case == "pin-copy-1-without-a-state-root":
        _write_pin_copy_1(common_dir, {"common_dir": str(common_dir)})
    elif case == "pin-copy-1-naming-a-state-root-that-is-not-absolute":
        _write_pin_copy_1(common_dir, {"common_dir": str(common_dir), "state_root": f"repos/{_expected_key(common_dir)}"})
    elif case == "pin-copy-1-without-the-common-dir-it-serves":
        _write_pin_copy_1(common_dir, {"state_root": str(recorded)})
    else:  # pragma: no cover - a table typo
        raise AssertionError(case)
    return common_dir, variable_base / "repos" / _expected_key(common_dir)


def _pin_copy_1_problems(ucg_records, case: str, tmp_path: Path, monkeypatch) -> list[str]:
    """How the state root the resolver gives on the case differs from the one it must give."""
    common_dir, expected = _pin_copy_1_scenario(ucg_records, case, tmp_path, monkeypatch)
    problems = []
    found = ucg_records.state_root(common_dir)
    if found != expected:
        problems.append(f"state root {found}, not {expected}")
    pin_copy_2 = ucg_records.record_path("pin-copy-2", common_dir)
    if pin_copy_2.parent.parent != expected:
        problems.append(f"pin copy 2 at {pin_copy_2}, outside {expected}")
    if found.is_relative_to(tmp_path / "account-home"):
        problems.append(f"state root {found} under the account home")
    return problems


@pytest.mark.parametrize(
    "case", [*_CURRENT_PIN, "moved-repository-folder", "copied-repository-folder", *_UNREADABLE_PIN, *_SEEDED_PIN_READS]
)
def test_state_root_from_pin_copy_1(case, tmp_path, monkeypatch):
    if case in _SEEDED_PIN_READS:
        mutations, scenario = _SEEDED_PIN_READS[case]
        copy = _resolver_copy(tmp_path / "copy", mutations)
        problems = _pin_copy_1_problems(copy, scenario, tmp_path / "seeded", monkeypatch)
        assert problems, "the check reported nothing on a resolver that takes the account home over the variable"
        return
    assert _pin_copy_1_problems(_resolver(), case, tmp_path, monkeypatch) == []


# ---------------------------------------------------------------------------
# The refusals of the state root's base name their way out
# ---------------------------------------------------------------------------

# Each refusal: the value of ULTRACODE_STATE_ROOT, or None for an account the account database holds no record for.
_BASE_REFUSALS = {
    "relative-path": "sample-state",
    "dot-relative-path": "./sample-state",
    "tilde-path": "~/sample-state",
    "no-account-record": None,
}
# A copy of the resolver whose refusal drops its way out, and the refusal it runs.
_SEEDED_WAYS_OUT = {
    "seeded-not-absolute-refusal-without-its-way-out": (
        (
            (
                'f"worktrees would get two state roots. Set {STATE_ROOT_VARIABLE} to an absolute path, or unset it"',
                'f"worktrees would get two state roots."',
            ),
        ),
        "relative-path",
    ),
    "seeded-no-account-refusal-without-its-way-out": (
        (('"its state root under: run UCG as a user the account database holds"', '"its state root under."'),),
        "no-account-record",
    ),
}


def _refusal_problems(ucg_records, case: str, tmp_path: Path, monkeypatch) -> list[str]:
    """What each refusal of the base on the case fails to name: what it refused, and the way out."""
    common_dir = ucg_records.find_common_dir(_repository(tmp_path / "repository"))
    value = _BASE_REFUSALS[case]
    if value is None:
        monkeypatch.delenv("ULTRACODE_STATE_ROOT", raising=False)
        _stand_in_account(monkeypatch, None)
        named, way_out = f"user id {os.getuid()}", "run UCG as a user the account database holds"
    else:
        monkeypatch.setenv("ULTRACODE_STATE_ROOT", value)
        named, way_out = repr(value), "Set ULTRACODE_STATE_ROOT to an absolute path, or unset it"
    problems = []
    resolves = {
        "the base": ucg_records.state_root_base,
        "the state root": lambda: ucg_records.state_root(common_dir),
        "a record path": lambda: ucg_records.record_path("guard-log", common_dir),
    }
    for name, resolve in resolves.items():
        try:
            resolve()
        except ucg_records.StateRootError as refusal:
            message = str(refusal)
        else:
            problems.append(f"{name}: nothing refused")
            continue
        if named not in message:
            problems.append(f"{name}: the refusal does not name {named}: {message}")
        if way_out.lower() not in message.lower():
            problems.append(f"{name}: the refusal names no way out: {message}")
    return problems


@pytest.mark.parametrize("case", [*_BASE_REFUSALS, *_SEEDED_WAYS_OUT])
def test_state_root_refusals_name_the_way_out(case, tmp_path, monkeypatch):
    if case in _SEEDED_WAYS_OUT:
        mutations, refusal = _SEEDED_WAYS_OUT[case]
        copy = _resolver_copy(tmp_path / "copy", mutations)
        problems = _refusal_problems(copy, refusal, tmp_path / "seeded", monkeypatch)
        assert problems, "the check reported nothing on a resolver whose refusal names no way out"
        return
    assert _refusal_problems(_resolver(), case, tmp_path, monkeypatch) == []


# ---------------------------------------------------------------------------
# A JSON text nested too deep
# ---------------------------------------------------------------------------

# Each text, and whether it nests deeper than the 500 levels a reader takes.
_NESTED_TEXTS = {
    "lists-to-the-bound": ("[" * 500 + "]" * 500, False),
    "lists-one-deeper": ("[" * 501 + "]" * 501, True),
    "objects-to-the-bound": ('{"a": ' * 500 + "0" + "}" * 500, False),
    "objects-one-deeper": ('{"a": ' * 501 + "0" + "}" * 501, True),
    "both-in-turn-one-deeper": ('[{"a": ' * 250 + "[]" + "}]" * 250, True),
    "one-deeper-and-cut-short": ("[" * 501, True),
    "many-side-by-side": ("[" + "[], " * 2000 + "[]]", False),
    "brackets-in-a-string": ('["' + "[{" * 1000 + '"]', False),
    "brackets-in-a-string-after-a-quotation-mark": ('["\\"' + "[{" * 1000 + '"]', False),
    "one-deeper-after-a-string-that-ends-in-a-backslash": ('["\\\\", ' + "[" * 500 + "]" * 500 + "]", True),
}


@pytest.mark.parametrize("case", list(_NESTED_TEXTS))
def test_how_deep_a_text_nests_is_told_by_its_brackets(case):
    text, too_deep = _NESTED_TEXTS[case]
    assert _resolver().text_nested_too_deep(text) is too_deep
    if not too_deep:
        # Python's own reader takes each such text, on every version and stack.
        assert isinstance(json.loads(text), (list, dict))
