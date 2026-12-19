#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for tests/ucg_git.py, the shared helper that makes real git repositories for the tests.

The helper starts git with no global and no system configuration: it drops every
`GIT_*` variable a test inherits, points `GIT_CONFIG_GLOBAL` at the null device
and sets `GIT_CONFIG_NOSYSTEM`. It gives `core.excludesFile` and
`core.attributesFile` as the null device too, so the account's own ignore and
attributes files, which git reads under XDG_CONFIG_HOME when those are unset,
reach no repository it makes, and turns git's automatic maintenance off, so no
git it starts leaves a maintenance job running in the background. A kernel git call drops those settings with
every other `GIT_*` variable, so a process that runs a kernel script gets HOME
and XDG_CONFIG_HOME pointed at an empty folder instead, and its state root moved
off the account home.

Each test plants a global configuration (in the home folder) and a system one
(the file `GIT_CONFIG_SYSTEM` names), each holding one entry, and an ignore and
an attributes file under XDG_CONFIG_HOME, then reads what
`git config --show-origin --list` shows, or what a commit takes in. A case whose id starts with `seeded`
starts the same git with the planted settings live, and the check must see the
planted entries there.

The helper and the entry point are loaded inside each test's body. Every value
here is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import importlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_TESTS = _SCRIPTS / "tests"
_GIT_CALL_FILE = _SCRIPTS / "lib" / "git_call.py"

# One entry in each planted configuration.
_GLOBAL_ENTRY = ("sample.plantedglobal", "global-sample-value")
_SYSTEM_ENTRY = ("sample.plantedsystem", "system-sample-value")


def _helper():
    """The shared helper, loaded inside a test's body."""
    if str(_TESTS) not in sys.path:
        sys.path.insert(0, str(_TESTS))
    return importlib.import_module("ucg_git")


def _config_text(entry: tuple[str, str]) -> str:
    section, _, key = entry[0].partition(".")
    return f"[{section}]\n\t{key} = {entry[1]}\n"


def _plant(tmp_path: Path, monkeypatch) -> tuple[Path, Path]:
    """A global configuration in the home folder and a system one, each holding one entry.

    The test's own environment is left as a host's would be: HOME holds the
    global file, `GIT_CONFIG_SYSTEM` names the system file, and no `GIT_*`
    variable turns either off.
    """
    home = tmp_path / "planted-home"
    home.mkdir()
    planted_global = home / ".gitconfig"
    planted_global.write_text(_config_text(_GLOBAL_ENTRY), encoding="utf-8")
    xdg = tmp_path / "planted-xdg"
    xdg.mkdir()
    planted_system = tmp_path / "planted-system-config"
    planted_system.write_text(_config_text(_SYSTEM_ENTRY), encoding="utf-8")
    # The account's own ignore and attributes files, which git reads when no setting names others.
    (xdg / "git").mkdir()
    (xdg / "git" / "ignore").write_text("*.sample\n", encoding="utf-8")
    (xdg / "git" / "attributes").write_text("*.txt diff=planted\n", encoding="utf-8")
    for name in [name for name in os.environ if name.startswith("GIT_")]:
        monkeypatch.delenv(name)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg))
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", str(planted_system))
    return planted_global, planted_system


def _outside_entries(listing: str, repo: Path) -> list[str]:
    """The lines of `git config --show-origin --list` that come from neither the
    repository's own configuration nor the command line: a global or a system entry."""
    own = (repo / ".git").resolve()
    found = []
    for line in listing.splitlines():
        origin, _, _entry = line.partition("\t")
        kind, _, where = origin.partition(":")
        if kind == "command line":
            continue
        if kind == "file" and (repo / where).resolve().is_relative_to(own):
            continue
        found.append(line)
    return found


@pytest.mark.parametrize(
    "live",
    [
        pytest.param(False, id="repository-the-helper-creates"),
        pytest.param(True, id="seeded-planted-configuration-read-when-not-nulled"),
    ],
)
def test_null_global_and_system_config(tmp_path, monkeypatch, live):
    ucg_git = _helper()
    planted_global, planted_system = _plant(tmp_path, monkeypatch)
    repo = ucg_git.init(tmp_path / "sample-repo")
    # The twin turns the two layers back on, as an inherited environment would.
    extra = (
        {"GIT_CONFIG_GLOBAL": str(planted_global), "GIT_CONFIG_SYSTEM": str(planted_system), "GIT_CONFIG_NOSYSTEM": "0"}
        if live
        else None
    )
    listing = ucg_git.git(repo, "config", "--show-origin", "--list", extra=extra)
    found = _outside_entries(listing, repo)
    if live:
        assert any(f"{_GLOBAL_ENTRY[0]}={_GLOBAL_ENTRY[1]}" in line for line in found), listing
        assert any(f"{_SYSTEM_ENTRY[0]}={_SYSTEM_ENTRY[1]}" in line for line in found), listing
        return
    assert found == [], listing
    assert "sample.planted" not in listing
    # The repository is a real one, its author in its own configuration.
    assert "user.name=" in listing and "user.email=" in listing
    # The settings that keep both layers out, whatever the host has at /etc.
    env = ucg_git.env()
    assert env["GIT_CONFIG_GLOBAL"] == os.devnull
    assert env["GIT_CONFIG_NOSYSTEM"] == "1"
    assert "GIT_CONFIG_SYSTEM" not in env


@pytest.mark.parametrize(
    "live",
    [
        pytest.param(False, id="commit-the-helper-makes"),
        pytest.param(True, id="seeded-planted-ignore-and-attributes-read-when-not-nulled"),
    ],
)
def test_account_ignore_and_attributes_files_reach_no_repository(tmp_path, monkeypatch, live):
    """A commit takes in a file the account's ignore file matches, and no attribute of the account's applies."""
    ucg_git = _helper()
    _plant(tmp_path, monkeypatch)
    repo = ucg_git.init(tmp_path / "sample-repo")
    (repo / "kept.txt").write_text("sample\n", encoding="utf-8")
    (repo / "data.sample").write_text("sample\n", encoding="utf-8")
    # The twin drops the helper's settings, as a git started outside it would.
    extra = {"GIT_CONFIG_COUNT": "0"} if live else None
    if live:
        ucg_git.git(repo, "add", "-A", extra=extra)
    else:
        ucg_git.commit(repo, "a sample commit")
    tracked = ucg_git.git(repo, "ls-files", extra=extra).split()
    attribute = ucg_git.git(repo, "check-attr", "diff", "--", "kept.txt", extra=extra).strip()
    if live:
        assert tracked == ["kept.txt"], tracked
        assert attribute == "kept.txt: diff: planted", attribute
        return
    assert tracked == ["data.sample", "kept.txt"], tracked
    assert attribute == "kept.txt: diff: unspecified", attribute
    env = ucg_git.env()
    settings = {env[f"GIT_CONFIG_KEY_{index}"]: env[f"GIT_CONFIG_VALUE_{index}"] for index in range(int(env["GIT_CONFIG_COUNT"]))}
    assert settings == {
        "core.excludesFile": os.devnull,
        "core.attributesFile": os.devnull,
        "maintenance.auto": "false",
        "user.useConfigOnly": "true",
    }


def test_inherited_git_variables_steer_no_helper_call(tmp_path, monkeypatch):
    """A `GIT_DIR` or `GIT_WORK_TREE` a test inherits reaches no git the helper starts."""
    ucg_git = _helper()
    _plant(tmp_path, monkeypatch)
    repo = ucg_git.init(tmp_path / "sample-repo")
    other = ucg_git.init(tmp_path / "other-repo")
    monkeypatch.setenv("GIT_DIR", str(other / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(other))
    top = ucg_git.git(repo, "rev-parse", "--show-toplevel").strip()
    assert os.path.realpath(top) == os.path.realpath(repo)
    assert not any(name.startswith("GIT_") and name not in ucg_git.NULL_SETTINGS for name in ucg_git.env())


def test_commit_in_a_clone_needs_an_author_of_its_own(tmp_path):
    """Git makes up no author from the machine's name, so a commit in a clone fails on every machine until it has one."""
    ucg_git = _helper()
    source = ucg_git.init(tmp_path / "sample-source")
    (source / "sample.txt").write_text("sample\n", encoding="utf-8")
    ucg_git.commit(source, "a sample commit")
    ucg_git.git(tmp_path, "clone", "-q", str(source), "sample-clone")
    clone = tmp_path / "sample-clone"
    (clone / "sample.txt").write_text("changed\n", encoding="utf-8")
    with pytest.raises(AssertionError, match="identity unknown"):
        ucg_git.commit(clone, "a sample change")
    ucg_git.set_author(clone)
    ucg_git.commit(clone, "a sample change")
    assert ucg_git.git(clone, "log", "-1", "--format=%an|%s").strip() == "Sample Author|a sample change"


def test_commit_in_a_new_repository(tmp_path, monkeypatch):
    """A repository the helper creates takes a commit, by the author it holds."""
    ucg_git = _helper()
    _plant(tmp_path, monkeypatch)
    repo = ucg_git.init(tmp_path / "sample-repo")
    (repo / "sample.txt").write_text("sample\n", encoding="utf-8")
    head = ucg_git.commit(repo, "a sample commit")
    assert ucg_git.git(repo, "rev-parse", "HEAD").strip() == head
    assert ucg_git.git(repo, "log", "-1", "--format=%an|%s").strip() == "Sample Author|a sample commit"
    assert ucg_git.git(repo, "branch", "--show-current").strip() == "main"
    failed = ucg_git.run(repo, "rev-parse", "--verify", "--quiet", "refs/heads/sample-missing")
    assert failed.returncode != 0
    with pytest.raises(AssertionError):
        ucg_git.git(repo, "rev-parse", "--verify", "--quiet", "refs/heads/sample-missing")


@pytest.mark.parametrize(
    "live",
    [
        pytest.param(False, id="commit-through-the-helper"),
        pytest.param(True, id="seeded-maintenance-started-when-not-turned-off"),
    ],
)
def test_a_commit_starts_no_background_maintenance(tmp_path, monkeypatch, live):
    """A commit through the helper starts no `git maintenance run --auto`, which git leaves running in the
    background after the commit returns, holding a lock file under `.git/objects/` while it runs."""
    ucg_git = _helper()
    _plant(tmp_path, monkeypatch)
    repo = ucg_git.init(tmp_path / "sample-repo")
    (repo / "sample.txt").write_text("sample\n", encoding="utf-8")
    trace = tmp_path / "trace.txt"
    extra = {"GIT_TRACE": str(trace)}
    if live:
        # The twin puts another setting in the third place, so maintenance runs, and in the foreground,
        # so the test leaves no job behind.
        extra.update({"GIT_CONFIG_KEY_2": "maintenance.autoDetach", "GIT_CONFIG_VALUE_2": "false"})
    ucg_git.git(repo, "add", "-A", extra=extra)
    ucg_git.git(repo, "commit", "-q", "-m", "a sample commit", extra=extra)
    started = [line for line in trace.read_text(encoding="utf-8").splitlines() if "maintenance run --auto" in line]
    if live:
        assert started, "the commit started no maintenance with the setting taken out"
        return
    assert started == [], started
    assert ucg_git.env()["GIT_CONFIG_KEY_2"] == "maintenance.auto"


_KERNEL_READ = r"""
import importlib.util, os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(sys.argv[1]))))
spec = importlib.util.spec_from_file_location("git_call_under_test", sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
done = module.git_call(["git", "config", "--show-origin", "--list"], cwd=sys.argv[2], write=False, text=True)
sys.stdout.write(done.stdout)
"""


@pytest.mark.parametrize(
    "through",
    [
        pytest.param("kernel", id="kernel-process-in-the-helper-environment"),
        pytest.param("inherited", id="seeded-kernel-process-in-the-inherited-environment"),
    ],
)
def test_kernel_process_reads_no_home_configuration(tmp_path, monkeypatch, through):
    """A kernel git call drops every `GIT_*` variable, so only an empty home keeps the global layer out."""
    ucg_git = _helper()
    planted_global, _planted_system = _plant(tmp_path, monkeypatch)
    repo = ucg_git.init(tmp_path / "sample-repo")
    folder = tmp_path / "kernel-home"
    env = ucg_git.kernel_env(folder) if through == "kernel" else dict(os.environ)
    done = subprocess.run(
        [sys.executable, "-I", "-c", _KERNEL_READ, str(_GIT_CALL_FILE), str(repo)],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert done.returncode == 0, done.stderr
    planted = [line for line in done.stdout.splitlines() if str(planted_global) in line or _GLOBAL_ENTRY[0] in line]
    if through == "inherited":
        assert planted, done.stdout
        return
    assert planted == [], done.stdout
    assert env["HOME"] == env["XDG_CONFIG_HOME"] == str(folder)
    assert folder.is_dir() and [path.name for path in folder.iterdir() if path.name != "state-root"] == []
    assert Path(env["ULTRACODE_STATE_ROOT"]).parent == folder
    assert not any(name.startswith("GIT_") for name in env)


@pytest.mark.parametrize(
    "extra",
    [
        pytest.param({}, id="kernel-environment-alone"),
        pytest.param({"SAMPLE_SETTING": "sample-value"}, id="kernel-environment-with-a-test-setting"),
    ],
)
def test_kernel_environment_takes_a_test_setting(tmp_path, monkeypatch, extra):
    ucg_git = _helper()
    _plant(tmp_path, monkeypatch)
    env = ucg_git.kernel_env(tmp_path / "kernel-home", extra)
    for name, value in extra.items():
        assert env[name] == value
    assert env["PATH"] == os.environ["PATH"]
