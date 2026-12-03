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

Stdlib + pytest only.
"""

from __future__ import annotations

import hashlib
import os
import stat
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
    folder = owned_folder(home)
    try:
        info = os.lstat(folder)
    except FileNotFoundError:
        return {}
    entries = {".": _entry(folder, info)}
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
