#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the commit a run makes before its first story, `remediation_commit.py`.

On a repository a segment launch pinned, the script takes the handoff slot
UCG's guard wrote for its own call, commits every tracked change there is and
records the move of the branch in the segment's tip record.

- `test_commits_and_explains`: after a launch, and before any story start, one
  commit takes every tracked change: the settings file the segment launch armed
  the hooks in, a changed, a deleted, a moved and a newly staged file. One entry
  holds the branch, its old and new tip and the paths, as the JSON it prints
  does. A file git does not track stays as it is.
- `test_paths_are_the_whole_commits`: called from a subfolder, it takes the
  whole checkout's changes, and its entry names each path from the top, a name
  with a space, a quote, a line end or a byte that is no UTF-8 among them.
- `test_entry_names_what_git_committed`: a path the repository's own hook adds to
  the commit and a submodule at another commit, one set to be ignored too, are in
  the commit and in the entry.
- `test_commits_a_merge_and_a_change_of_mode`: a merge not committed yet is
  committed with both its parents, and a file whose mode alone changed is one of
  the paths.
- `test_commit_is_made_as_the_environment_names`: the commit's author and
  committer are the ones the environment names, where git's configuration names
  another and where it names none; what the environment leaves unset or empty is
  the configuration's.
- `test_closing_check_after_the_commit`: preflight's check finds the tree clean
  after the commit, and dirty where a file git does not track is left.
- `test_nothing_to_commit`: with no tracked change, beside an untracked file, a
  submodule that is changed inside only or a file staged new and deleted since,
  it exits 0 and leaves no commit and no entry.
- `test_message`: the commit's message is the script's own, or the one
  `--message` gives; a blank one is refused with exit 2.
- `test_protected_branch_refused`: on a protected branch, the recorded ones and
  the default ones, it exits 1 and commits nothing.
- `test_protected_branch_twin`: a copy of the script with that test taken out
  commits there, and the check above fails for it, where it holds for the copy
  as it was.
- `test_protected_branch_says_launch_first`: the refusal names the launch as the
  way out, and the same call goes through once it was made.
- `test_after_story_start_refused`: it exits 1 and commits nothing where a run of
  the segment that names the calling session, by its session id alone or by its
  process alone, has a story start: the latest run or an earlier one, read from
  its record or, where that is gone, from its launch entry, and the other way
  round.
- `test_after_story_start_twin`: a copy with that test taken out commits there.
- `test_second_epic_in_the_same_session`: once the first Epic is closed, the
  second one's first commit goes through, on a changed tree and on a clean one;
  while it is not closed, or was launched again after its close, a story start
  of it still refuses.
- `test_a_start_that_is_not_the_sessions_own`: a start of another session's run,
  one made in no run and one of this session's run in another segment refuse
  nothing, and neither does the closing entry of a run that started none.
- `test_a_process_is_its_pid_and_its_start_time`: a run names the session by its
  process only where both are the same.
- `test_a_start_made_in_this_segment_by_a_run_of_another`: one this session made
  in the current segment refuses, whichever segment its run was launched in.
- `test_after_story_start_names_exits`: the refusal names a new Claude Code
  session in the repository, and prints commands for a terminal which, run
  there, commit the named paths and nothing else, a path taken out of the index
  and kept, one that became a folder, a name that is no UTF-8 and a merge not
  committed yet among them, also in a checkout whose path holds a space; with
  nothing to commit it prints none. `test_remediation_terminal.py` holds
  the commands against the script's own commit in each state of a path.
- `test_a_path_left_out_of_the_commands`: a story's own path, left out of them
  and unstaged as the refusal says, is in no commit and keeps its change.
- `test_after_story_start_with_another_reason`: on a protected branch, on no
  branch and with a conflict, that refusal names the new session and the way out
  of the other reason, and prints no command.
- `test_refused_where_no_commit_can_be_explained`: no branch, no commit, a path
  with a conflict of each kind that leaves no side marked, no segment, a tip
  record that does not read, one that cannot be written and one that is gone, and
  a run history that does not read each exit 1 with nothing committed.
- `test_refused_where_git_cannot_read_the_tree` and
  `test_a_state_root_that_cannot_be_made`: so do these.
- `test_failing_hook_leaves_the_tree_as_it_was`: where the repository's own hook
  refuses the commit, the script exits 1 with the hook's words, or says that git
  gave none, the index and the record stay as they were, and the same call goes
  through once the hook passes.
- `test_commit_git_failed_after_keeps_its_entry`: where git fails once the
  branch has moved, the move has its entry, and the script exits 1 and says so.
- `test_commit_without_its_entry_is_named`: where the entry cannot be written
  once git made the commit, the script exits 1 and names the branch and both
  commits.
- `test_waits_for_a_launch`: it waits for the launch lock.
- `test_aged_slot_refused`: a handoff slot older than one counts for is none, and
  nothing is committed.
- `test_arguments_it_does_not_take`: a session id and a path are refused.

A process named `claude` that the test starts stands in for Claude Code
(`stand_in_claude.py`), and each call goes through the guard the segment launch
armed. Every launch runs on the shared launch fixture, `launch_repository` in
`conftest.py`; a mutated copy of the kernel is built in a temporary folder.
Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import importlib
import json
import os
import shlex
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_TESTS = _SCRIPTS / "tests"
_SCRIPT = "remediation_commit.py"
_KERNEL_FLAGS = ("-I", "-S", "-B")
_EPIC = "61"
_BRANCH = f"ultracode/epic-{_EPIC}"
_STORY = "61-1-sample-story"
_OTHER_SESSION = "another-session"
_SETTINGS = ".claude/settings.local.json"
_UTC = "%Y-%m-%dT%H:%M:%SZ"
_MESSAGE = "chore: commit the tracked changes made before the first story"
# The script's two tests a twin takes out.
_PROTECTED_TEST = "    if branch in protected:\n"
_STARTED_TEST = "        if not lost and _story_started(common_dir, segment, session_id, claude):\n"
_STILL_REFUSED = "the copy with that test taken out refuses as the script does, so something else refuses too"


def _helper(name: str):
    if str(_TESTS) not in sys.path:
        sys.path.insert(0, str(_TESTS))
    return __import__(name)


def _append(path: Path, entry: dict) -> None:
    """An entry written as the kernel writes one."""
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from lib import record_io

    record_io.append(path, {"schema": 1, **entry})


def _loaded():
    """The script as a module."""
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    return importlib.import_module("remediation_commit")


def _copy_of_scripts(root: Path) -> Path:
    copy = root / "scripts"
    shutil.copytree(_SCRIPTS, copy, ignore=shutil.ignore_patterns("__pycache__", "tests"))
    return copy


class _Pinned:
    """A repository a segment launch pinned from the scripts folder `scripts`, holding tracked files a test changes, on
    the Epic branch (on `main`, with no Epic branch, where `branch` is false), and the calls its sessions make there.
    `values` are the run values the segment launch recorded, none where it is None."""

    def __init__(self, fixture, tmp_path: Path, scripts: Path = _SCRIPTS, *, branch: bool = True, values: dict | None = None):
        self.repo, self.tmp_path, self.env, self.scripts = fixture.repo, tmp_path, fixture.env, scripts
        # The hooks the segment launch arms dirty this one: it is tracked here.
        self.write(_SETTINGS, "{}\n")
        for name in ("changed.txt", "deleted.txt", "moved.txt", "kept.txt"):
            self.write(name, f"{name} as it was\n" * 4)
        self.git("add", "-f", _SETTINGS, "changed.txt", "deleted.txt", "moved.txt", "kept.txt")
        self.git("commit", "-q", "-m", "Sample files")
        args = () if values is None else ("--workflow-values", json.dumps(values))
        done = fixture.run(script=scripts / "preflight_check.py", args=args)
        assert done.returncode == 0, done.stderr
        launch = json.loads(done.stdout)["launch"]
        self.start_path, self.segment = launch["interpreter"]["start_path"], launch["segment"]
        self.copies = fixture.repo / ".git" / "ucg"
        pin = json.loads((self.copies / "pin.json").read_text(encoding="utf-8"))
        self.state_root = Path(pin["state_root"])
        self.runs = self.state_root / "runs"
        settings = json.loads((self.repo / _SETTINGS).read_text(encoding="utf-8"))
        self.hook = settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        if branch:
            self.git("switch", "-q", "-c", _BRANCH)

    def write(self, name: str, text: str) -> None:
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def git(self, *words: str) -> str:
        return _helper("ucg_git").git(self.repo, *words)

    def head(self) -> str:
        return self.git("rev-parse", "HEAD").strip()

    # The calls.

    def call(self, script: str, *words: str, cwd: Path | None = None, **changed) -> str:
        """The shell text of one tool call of a session: the armed guard on the call's hook input, `changed` in place,
        then the call, from `cwd` (the repository's top when None)."""
        command = shlex.join([self.start_path, *_KERNEL_FLAGS, str(self.scripts / script), *words])
        event = self.tmp_path / f"sample-event-{len(list(self.tmp_path.glob('sample-event-*')))}"
        where = cwd or self.repo
        event.write_text(json.dumps(_helper("stand_in_claude").hook_input(command, where, **changed)), encoding="utf-8")
        guard = f"CLAUDE_PID=$PPID /bin/sh -c {shlex.quote(self.hook)} < {shlex.quote(str(event))}"
        return f"{guard} && (cd {shlex.quote(str(where))} && {command})"

    def launch(self, epic: str = _EPIC, **changed) -> str:
        return self.call("run_launch.py", "--epic", epic, "--profile", "light", "--mode", "attended", **changed)

    def start(self, **changed) -> str:
        artifacts = str(self.repo / "_bmad-output" / "implementation-artifacts")
        words = ("--project-root", str(self.repo), "--impl-artifacts", artifacts, "--assert-armed", "--story", _STORY)
        return self.call("preflight_check.py", *words, **changed)

    def remediate(self, *words: str, **changed) -> str:
        return self.call(_SCRIPT, *words, **changed)

    def session(self, *texts: str, edit: str = "") -> subprocess.CompletedProcess:
        """One session that makes the calls `texts` one after the other, while each succeeds, and ends."""
        return _helper("stand_in_claude").session(self.tmp_path, self.repo, self.env, " && ".join(texts), edit=edit).done

    def made(self, *texts: str) -> list[dict]:
        """What each call of `session` printed, every one of which must succeed."""
        done = self.session(*texts)
        assert done.returncode == 0, (done.stdout, done.stderr)
        decoder, found, rest = json.JSONDecoder(), [], done.stdout.strip()
        while rest:
            value, end = decoder.raw_decode(rest)
            found.append(value)
            rest = rest[end:].strip()
        return found

    # The records.

    @property
    def tip_file(self) -> Path:
        return self.state_root / "tip" / f"{self.segment}.jsonl"

    def entries(self, kind: str) -> list[dict]:
        """Every entry of the kind `kind` in the segment's tip record."""
        lines = self.tip_file.read_text(encoding="utf-8").splitlines()
        return [entry for entry in map(json.loads, lines) if entry["entry"] == kind]

    # What a refusal leaves as it was.

    def state(self) -> dict:
        """Where every branch and HEAD stand, what git says of each changed path, staged or not, and the tip record."""
        refs = _helper("ucg_git").run(self.repo, "for-each-ref", "--format=%(refname) %(objectname)").stdout
        head = _helper("ucg_git").run(self.repo, "log", "-1", "--format=%H %D").stdout
        paths = _helper("ucg_git").run(self.repo, "status", "--porcelain", "--untracked-files=all", "-z", text=False).stdout
        return {"refs": refs, "head": head, "paths": paths, "tip": self.tip_file.read_bytes() if self.tip_file.exists() else None}


def _dirty(pinned: _Pinned) -> list[str]:
    """One tracked change of each kind beside the settings file the launch armed, and a file git does not track; the
    path of each tracked one."""
    pinned.write("changed.txt", "changed\n")
    (pinned.repo / "deleted.txt").unlink()
    pinned.git("mv", "moved.txt", "moved-there.txt")
    pinned.write("scaffolded/sample.ini", "[sample]\n")
    pinned.git("add", "--", "scaffolded/sample.ini")
    pinned.write("untracked.txt", "nobody added this one\n")
    return sorted([_SETTINGS, "changed.txt", "deleted.txt", "moved-there.txt", "moved.txt", "scaffolded/sample.ini"])


def _refusal_problems(pinned: _Pinned, *texts: str) -> tuple[list[str], subprocess.CompletedProcess]:
    """How the last call of a session that makes the calls `texts` differs from a refusal that exits 1, prints nothing
    on stdout and changes nothing; and the finished session."""
    before = pinned.state()
    done = pinned.session(*texts)
    after = pinned.state()
    problems = [] if (done.returncode, done.stdout) == (1, "") else [f"exit {done.returncode}, printed {done.stdout!r}"]
    if "Traceback" in done.stderr or _SCRIPT not in done.stderr:
        problems.append(f"said {done.stderr[-600:]!r}")
    return problems + [f"changed {name}" for name in before if before[name] != after[name]], done


# ---------------------------------------------------------------------------
# The commit and its entry
# ---------------------------------------------------------------------------


def test_commits_and_explains(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path, branch=False)
    # What the segment launch wrote itself: a first run's hooks, in a file this repository tracks.
    assert pinned.git("status", "--porcelain", "--", _SETTINGS).strip() == f"M {_SETTINGS}"
    armed = (pinned.repo / _SETTINGS).read_text(encoding="utf-8")
    paths = _dirty(pinned)
    old = pinned.head()
    before = datetime.now(timezone.utc).replace(microsecond=0)
    launched, printed = pinned.made(pinned.launch(), pinned.remediate())
    assert launched["epic_branch"] == {"name": _BRANCH, "tip": old, "created": True}
    new = pinned.git("rev-parse", f"refs/heads/{_BRANCH}").strip()
    assert new == pinned.head() and pinned.git("rev-parse", "main").strip() == old
    # One commit, right on the old tip, that holds every tracked change and leaves none behind.
    assert pinned.git("rev-list", "--parents", f"{old}..{new}").split() == [new, old]
    assert sorted(pinned.git("diff", "--name-only", "--no-renames", old, new).splitlines()) == paths
    assert pinned.git("show", f"{new}:{_SETTINGS}") == armed
    assert pinned.git("show", f"{new}:changed.txt") == "changed\n"
    assert pinned.git("show", f"{new}:kept.txt") == "kept.txt as it was\n" * 4
    assert pinned.git("status", "--porcelain").splitlines() == ["?? untracked.txt"]
    [entry] = pinned.entries("remediation")
    written = datetime.strptime(entry.pop("written_at"), _UTC).replace(tzinfo=timezone.utc)
    assert before <= written <= datetime.now(timezone.utc)
    told = {"branch": _BRANCH, "old_tip": old, "new_tip": new, "paths": paths}
    assert entry == {"schema": 1, "entry": "remediation", **told}
    assert printed == {"committed": True, **told}
    # The whole record, in order: what the segment's launch wrote, the branch's creation, then this entry.
    kinds = [json.loads(line)["entry"] for line in pinned.tip_file.read_text(encoding="utf-8").splitlines()]
    assert kinds == ["segment-open", "branch-creation", "remediation"]


def test_paths_are_the_whole_commits(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    names = ["a name with spaces.txt", "a 'quoted' \"name\".txt", "a-line\nend.txt", "caf\u00e9.txt", "folder/below.txt"]
    for name in names:
        pinned.write(name, "new\n")
    not_text = os.path.join(os.fsencode(pinned.repo), b"not-text-\xff.txt")
    try:
        with open(not_text, "wb") as out:
            out.write(b"new\n")
        names.append("not-text-\\xff.txt")
    except OSError:
        pass  # A filesystem that takes UTF-8 names only.
    pinned.git("add", "--all")
    [printed] = pinned.made(pinned.remediate(cwd=pinned.repo / "folder"))
    assert printed["paths"] == sorted([_SETTINGS, *names])
    [entry] = pinned.entries("remediation")
    assert entry["paths"] == printed["paths"]
    assert pinned.git("status", "--porcelain") == ""


def _hook_adds_a_path(pinned: _Pinned) -> list[str]:
    _commit_hook(pinned, "echo new > hooked.txt && git add -- hooked.txt")
    return [_SETTINGS, "hooked.txt"]


def _submodule_moved(pinned: _Pinned) -> list[str]:
    """The one change there is."""
    pinned.git("commit", "-q", "-a", "-m", "Sample hooks")
    _submodule(pinned)
    _helper("ucg_git").git(pinned.repo / "sample-module", "checkout", "-q", "--detach", "HEAD~1")
    return ["sample-module"]


def _ignored_submodule_moved(pinned: _Pinned) -> list[str]:
    paths = _submodule_moved(pinned)
    pinned.git("config", "submodule.sample-module.ignore", "all")
    return paths


@pytest.mark.parametrize(
    "change",
    [_hook_adds_a_path, _submodule_moved, _ignored_submodule_moved],
    ids=["a-path-the-hook-adds", "a-moved-submodule", "a-moved-submodule-set-to-be-ignored"],
)
def test_entry_names_what_git_committed(change, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    paths, old = change(pinned), pinned.head()
    [printed] = pinned.made(pinned.remediate())
    assert (printed["committed"], printed["paths"]) == (True, paths)
    committed = pinned.git("diff", "--name-only", "--ignore-submodules=none", old, "HEAD").splitlines()
    [entry] = pinned.entries("remediation")
    assert committed == entry["paths"] == printed["paths"]


@pytest.mark.parametrize("change", ["a-merge-not-committed", "a-change-of-mode-alone"])
def test_commits_a_merge_and_a_change_of_mode(change, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.git("commit", "-q", "-a", "-m", "Sample hooks")
    old, merged, paths = pinned.head(), [], ["kept.txt"]
    if change == "a-merge-not-committed":
        _side_branch(pinned)
        pinned.git("merge", "-q", "--no-commit", "--no-ff", "sample-side")
        merged, paths = [pinned.git("rev-parse", "sample-side").strip()], ["side.txt"]
    else:
        (pinned.repo / "kept.txt").chmod(0o755)
    [printed] = pinned.made(pinned.remediate())
    assert (printed["committed"], printed["paths"]) == (True, paths)
    assert pinned.git("log", "-1", "--format=%P").split() == [old, *merged]
    assert pinned.git("status", "--porcelain") == ""
    if not merged:
        assert pinned.git("ls-tree", "HEAD", "--", "kept.txt").startswith("100755 ")
    [entry] = pinned.entries("remediation")
    assert (entry["old_tip"], entry["new_tip"], entry["paths"]) == (old, pinned.head(), paths)


_CONFIGURED = ["Sample Author", "author@example.invalid"]
_NAMED = {
    "GIT_AUTHOR_NAME": "Sample Worker",
    "GIT_AUTHOR_EMAIL": "worker@example.invalid",
    "GIT_COMMITTER_NAME": "Sample Committer",
    "GIT_COMMITTER_EMAIL": "committer@example.invalid",
}
# The variables set, whether git's configuration names an identity, and who the commit is by then.
_IDENTITIES = {
    "another-than-the-configured-one": (_NAMED, True, list(_NAMED.values())),
    "in-the-environment-alone": (_NAMED, False, list(_NAMED.values())),
    "one-set-and-one-empty": (
        {"GIT_AUTHOR_EMAIL": _NAMED["GIT_AUTHOR_EMAIL"], "GIT_COMMITTER_NAME": ""},
        True,
        [_CONFIGURED[0], _NAMED["GIT_AUTHOR_EMAIL"], *_CONFIGURED],
    ),
}


@pytest.mark.parametrize("identity", list(_IDENTITIES))
def test_commit_is_made_as_the_environment_names(identity, launch_repository, tmp_path):
    variables, configured, expected = _IDENTITIES[identity]
    pinned = _Pinned(launch_repository, tmp_path)
    if not configured:
        pinned.git("config", "--remove-section", "user")
        # git makes up no identity of its own from the account and the host then.
        pinned.git("config", "user.useConfigOnly", "true")
    pinned.env = {**pinned.env, **variables}
    [printed] = pinned.made(pinned.remediate())
    assert printed["committed"] is True
    assert pinned.git("log", "-1", "--format=%an%n%ae%n%cn%n%ce").splitlines() == expected


@pytest.mark.parametrize("left", ["nothing", "an-untracked-file"])
def test_closing_check_after_the_commit(left, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    _dirty(pinned)
    if left == "nothing":
        (pinned.repo / "untracked.txt").unlink()
    pinned.made(pinned.remediate())
    checked = launch_repository.run(kernel_form=True)
    assert checked.returncode == 0, checked.stderr
    report = json.loads(checked.stdout)
    assert report["checks"]["git_clean"] is (left == "nothing")
    assert [blocker["id"] for blocker in report["blockers"]] == ([] if left == "nothing" else ["git_clean"])


def _untracked_only(pinned: _Pinned) -> list[str]:
    pinned.write("untracked.txt", "nobody added this one\n")
    return ["?? untracked.txt"]


def _submodule(pinned: _Pinned) -> None:
    """A submodule of two commits, at the second one."""
    other = _helper("ucg_git").init(pinned.tmp_path / "sample-other")
    for text in ("before\n", "as it was\n"):
        (other / "inner.txt").write_text(text, encoding="utf-8")
        _helper("ucg_git").commit(other, "Sample inner file")
    pinned.git("-c", "protocol.file.allow=always", "submodule", "--quiet", "add", str(other), "sample-module")
    pinned.git("commit", "-q", "-m", "Sample submodule")


def _submodule_changed_inside(pinned: _Pinned) -> list[str]:
    """A submodule whose own tree is dirty, at the commit the repository holds: git has nothing of it to commit."""
    _submodule(pinned)
    pinned.write("sample-module/inner.txt", "changed inside\n")
    return [" M sample-module"]


def _staged_new_and_gone(pinned: _Pinned) -> list[str]:
    """A new file that was staged and deleted since: no commit of the whole tree holds it."""
    pinned.write("gone.txt", "new\n")
    pinned.git("add", "--", "gone.txt")
    (pinned.repo / "gone.txt").unlink()
    return ["AD gone.txt"]


@pytest.mark.parametrize(
    "left",
    [None, _untracked_only, _submodule_changed_inside, _staged_new_and_gone],
    ids=["a-clean-tree", "an-untracked-file", "a-dirty-submodule", "a-staged-file-deleted-since"],
)
def test_nothing_to_commit(left, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.git("commit", "-q", "-a", "-m", "Sample hooks")
    seen = left(pinned) if left else []
    tip, before = pinned.head(), pinned.state()
    assert pinned.git("status", "--porcelain").splitlines() == seen
    [printed] = pinned.made(pinned.remediate())
    assert printed == {"committed": False, "branch": _BRANCH, "old_tip": tip, "new_tip": tip, "paths": []}
    assert pinned.state() == before and pinned.entries("remediation") == []


@pytest.mark.parametrize(
    "given", [None, "docs(sample): a subject of the repository's own", "  "], ids=["its-own", "the-one-given", "a-blank-one"]
)
def test_message(given, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    before = pinned.state()
    done = pinned.session(pinned.remediate(*(() if given is None else ("--message", given))))
    if given is not None and not given.strip():
        assert (done.returncode, done.stdout) == (2, "") and "--message" in done.stderr
        assert pinned.state() == before
        return
    assert done.returncode == 0, done.stderr
    assert pinned.git("log", "-1", "--format=%B").strip() == (given or _MESSAGE)


# ---------------------------------------------------------------------------
# A protected branch
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("held", ["the-default-branches", "the-recorded-branches"])
def test_protected_branch_refused(held, launch_repository, tmp_path):
    recorded = held == "the-recorded-branches"
    values = {"protected_branches": ["trunk", "release"]} if recorded else None
    pinned = _Pinned(launch_repository, tmp_path, branch=False, values=values)
    if recorded:
        pinned.git("switch", "-q", "-c", "release")
    _dirty(pinned)
    problems, done = _refusal_problems(pinned, pinned.remediate())
    assert problems == []
    assert ("release" if recorded else "main") in done.stderr
    if recorded:
        # The record alone says which branches are protected: `main` is none of them here.
        pinned.git("switch", "-q", "main")
        [printed] = pinned.made(pinned.remediate())
        assert (printed["committed"], printed["branch"]) == (True, "main")


def _without(scripts: Path, test: str) -> None:
    """Take the line `test` out of the copy `scripts` of the script: what it guards is never refused."""
    script = scripts / _SCRIPT
    source = script.read_text(encoding="utf-8")
    assert source.count(test) == 1, f"{test!r} is no longer one line of the script"
    script.write_text(source.replace(test, f"{test[: test.index('if ')]}if False:\n"), encoding="utf-8")


@pytest.mark.parametrize("kernel", ["the-kernel-as-it-is", "the-protected-branch-test-removed"])
def test_protected_branch_twin(kernel, launch_repository, tmp_path):
    scripts = _copy_of_scripts(tmp_path / "sample-skill-root")
    removed = kernel == "the-protected-branch-test-removed"
    if removed:
        _without(scripts, _PROTECTED_TEST)
    pinned = _Pinned(launch_repository, tmp_path, scripts, branch=False)
    paths, old = _dirty(pinned), pinned.head()
    problems, done = _refusal_problems(pinned, pinned.remediate())
    if not removed:
        assert problems == []
        return
    assert problems and problems[0].startswith("exit 0"), problems or _STILL_REFUSED
    assert {"changed refs", "changed head", "changed tip"} <= set(problems), problems
    assert json.loads(done.stdout)["branch"] == "main"
    assert sorted(pinned.git("diff", "--name-only", "--no-renames", old, "main").splitlines()) == paths


def test_protected_branch_says_launch_first(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path, branch=False)
    _, done = _refusal_problems(pinned, pinned.remediate())
    assert done.returncode == 1
    said = " ".join(done.stderr.split())
    assert "run the launch first" in said and "run_launch.py" in said
    assert "creates the Epic branch where it is absent and switches to it" in said
    [_, printed] = pinned.made(pinned.launch(), pinned.remediate())
    assert (printed["committed"], printed["branch"], printed["paths"]) == (True, _BRANCH, [_SETTINGS])


# ---------------------------------------------------------------------------
# After a story start
# ---------------------------------------------------------------------------


def _forget_records(pinned: _Pinned) -> None:
    for record in pinned.runs.glob("*.json"):
        record.unlink()


def _forget_chain(pinned: _Pinned) -> None:
    (pinned.copies / "run-history.jsonl").unlink()


# Each case: the calls of the sessions before the one that commits, what is gone by then, the calls before its own
# commit in the same process, and the session id its commit call carries.
_STARTED = {
    "in-the-same-session": lambda pinned: ([], None, [pinned.launch(), pinned.start()], {}),
    # Resumed under another process: the session id alone says whose run it is.
    "by-its-session-id-alone": lambda pinned: ([pinned.launch(), pinned.start()], None, [], {}),
    # After /clear: the process alone says it.
    "by-its-process-alone": lambda pinned: ([], None, [pinned.launch(), pinned.start()], {"session_id": "session-after-clear"}),
    "in-the-earlier-of-its-two-runs": lambda pinned: ([pinned.launch(), pinned.start()], None, [pinned.launch()], {}),
    "in-the-later-of-its-two-runs": lambda pinned: ([pinned.launch()], None, [pinned.launch(), pinned.start()], {}),
    "its-run-record-gone": lambda pinned: ([pinned.launch(), pinned.start()], _forget_records, [], {}),
    "the-run-history-gone": lambda pinned: ([pinned.launch(), pinned.start()], _forget_chain, [], {}),
}


@pytest.mark.parametrize("case", list(_STARTED))
def test_after_story_start_refused(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    earlier, forget, calls, changed = _STARTED[case](pinned)
    if earlier:
        pinned.made(*earlier)
    if forget:
        forget(pinned)
    _dirty(pinned)
    # What a refusal must leave is read once the calls before the commit are made.
    if calls:
        before = pinned.head()
        done = pinned.session(*calls, pinned.remediate(**changed))
        problems = [] if done.returncode == 1 and _SCRIPT in done.stderr and "Traceback" not in done.stderr else [done.stderr]
        assert '"committed"' not in done.stdout
        assert pinned.head() == before and "M  " not in pinned.git("status", "--porcelain", "--", "changed.txt")
    else:
        problems, done = _refusal_problems(pinned, pinned.remediate(**changed))
    assert problems == []
    assert pinned.entries("remediation") == [] and len(pinned.entries("story-start")) == 1
    assert "story" in done.stderr


@pytest.mark.parametrize("kernel", ["the-kernel-as-it-is", "the-story-start-test-removed"])
def test_after_story_start_twin(kernel, launch_repository, tmp_path):
    scripts = _copy_of_scripts(tmp_path / "sample-skill-root")
    removed = kernel == "the-story-start-test-removed"
    if removed:
        _without(scripts, _STARTED_TEST)
    pinned = _Pinned(launch_repository, tmp_path, scripts)
    pinned.made(pinned.launch(), pinned.start())
    _dirty(pinned)
    problems, done = _refusal_problems(pinned, pinned.remediate())
    if not removed:
        assert problems == []
        return
    assert problems and problems[0].startswith("exit 0"), problems or _STILL_REFUSED
    assert {"changed refs", "changed head", "changed tip"} <= set(problems), problems
    assert json.loads(done.stdout)["committed"] is True


def _close_the_epic(pinned: _Pinned, run: dict) -> None:
    """The Epic-close record of the run `run`, with the time its writer gives it, and a clock that has reached it."""
    history = _helper("run_history")
    closed = datetime.fromisoformat(run["written_at"]) + timedelta(seconds=1)
    history.Runs(pinned.tmp_path, pinned.repo).close(run["epic"], closed.strftime(_UTC))
    history.after_the_close(pinned.repo / ".git")


@pytest.mark.parametrize("tree", ["a-changed-tree", "a-clean-tree"])
@pytest.mark.parametrize("first", ["closed", "not-closed", "launched-again-after-its-close"])
def test_second_epic_in_the_same_session(first, tree, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path, branch=False)
    # The hooks the segment launch armed are left out of every tree git compares: a commit of them here would move `main`,
    # a protected branch, after that launch.
    pinned.git("update-index", "--skip-worktree", _SETTINGS)
    launched, _ = pinned.made(pinned.launch(), pinned.start())
    if first != "not-closed":
        _close_the_epic(pinned, launched["run"])
    if first == "launched-again-after-its-close":
        pinned.made(pinned.launch(), pinned.start())
    pinned.git("switch", "-q", "main")
    [second] = pinned.made(pinned.launch(epic="62"))
    branch = second["epic_branch"]["name"]
    assert branch == "ultracode/epic-62"
    paths = ["changed.txt"] if tree == "a-changed-tree" else []
    for path in paths:
        pinned.write(path, "changed\n")
    if first == "closed":
        [printed] = pinned.made(pinned.remediate())
        assert (printed["committed"], printed["branch"], printed["paths"]) == (bool(paths), branch, paths)
        assert pinned.git("status", "--porcelain") == ""
        return
    problems, done = _refusal_problems(pinned, pinned.remediate())
    assert problems == []
    assert "a story was started in a run of this session already" in done.stderr


def _started_by_another_session(pinned: _Pinned) -> None:
    pinned.made(pinned.launch(session_id=_OTHER_SESSION), pinned.start(session_id=_OTHER_SESSION))


def _started_in_no_run(pinned: _Pinned) -> None:
    pinned.made(pinned.start())
    assert [entry["run_id"] for entry in pinned.entries("story-start")] == [None]


def _closed_with_no_start(pinned: _Pinned) -> None:
    """A run of the session that ended before it started a story."""
    [launched] = pinned.made(pinned.launch())
    _append(pinned.tip_file, {"entry": "closing", "run_id": launched["run"]["run_id"], "story_outcome": None})


def _run_of_another_segment(pinned: _Pinned) -> tuple[str, str]:
    """The session's run, as one a segment before this one launched; its id and that segment."""
    [launched] = pinned.made(pinned.launch())
    run, segment = launched["run"], "seg-20260101T000000Z"
    record = pinned.runs / f"{run['run_id']}.json"
    record.write_text(json.dumps(dict(run, segment=segment)), encoding="utf-8")
    chain = pinned.copies / "run-history.jsonl"
    chain.write_text(chain.read_text(encoding="utf-8").replace(pinned.segment, segment), encoding="utf-8")
    return run["run_id"], segment


def _started_in_another_segment(pinned: _Pinned) -> None:
    """The session's run of a segment before this one, with the start that run made there."""
    run_id, segment = _run_of_another_segment(pinned)
    start = {"entry": "story-start", "run_id": run_id, "story": _STORY, "segment": segment}
    _append(pinned.state_root / "tip" / f"{segment}.jsonl", start)


def test_a_start_made_in_this_segment_by_a_run_of_another(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    run_id, _ = _run_of_another_segment(pinned)
    pinned.made(pinned.start())
    assert [entry["run_id"] for entry in pinned.entries("story-start")] == [run_id]
    problems, _ = _refusal_problems(pinned, pinned.remediate())
    assert problems == []


@pytest.mark.parametrize(
    "start",
    [_started_by_another_session, _started_in_no_run, _started_in_another_segment, _closed_with_no_start],
    ids=["of-another-sessions-run", "in-no-run", "of-its-run-in-another-segment", "none-though-its-run-was-closed"],
)
def test_a_start_that_is_not_the_sessions_own(start, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    start(pinned)
    paths = _dirty(pinned)
    [_, printed] = pinned.made(pinned.launch(), pinned.remediate())
    assert (printed["committed"], printed["paths"]) == (True, paths)


@pytest.mark.parametrize(
    ("pid", "start_time", "refused"), [(7, 70, True), (7, 71, False), (8, 70, False)], ids=["both", "its-pid-alone", "its-start-time-alone"]
)
def test_a_process_is_its_pid_and_its_start_time(pid, start_time, refused, monkeypatch, tmp_path):
    script = _loaded()
    run = {"run_id": "sample-run", "session_id": _OTHER_SESSION, "pid": 7, "start_time": 70}
    monkeypatch.setattr(script.ucg_records, "run_records", lambda common_dir: [run])
    monkeypatch.setattr(script.launch_steps, "read_log", lambda *_: [])
    monkeypatch.setattr(script.ucg_records, "tip_entries", lambda *_: [{"entry": "story-start", "run_id": "sample-run"}])
    claude = script.ucg_records.Process(pid, 1, "claude", start_time)
    assert script._story_started(tmp_path, "sample-segment", "sample-session", claude) is refused


_LEFT = [
    "each-kind-of-change",
    "names-a-shell-or-git-would-read",
    "out-of-the-index-and-kept",
    "replaced-by-a-folder",
    "a-merge-not-committed",
    "in-a-checkout-whose-path-holds-a-space",
    "a-staged-name-that-is-no-utf-8",
    "nothing-to-commit",
]


def _side_branch(pinned: _Pinned) -> None:
    """A branch `sample-side` with one commit, which adds a file, beside the Epic branch HEAD stays on."""
    pinned.git("switch", "-q", "-c", "sample-side")
    pinned.write("side.txt", "one side\n")
    pinned.git("add", "--", "side.txt")
    pinned.git("commit", "-q", "-m", "Sample side")
    pinned.git("switch", "-q", _BRANCH)


def _run_in_a_terminal(commands: str, folder: Path) -> subprocess.CompletedProcess:
    """`commands`, run one after the other in `folder` as a person does in a terminal, until one fails."""
    argv = ["/bin/bash", "--norc", "--noprofile", "-e", "-c", commands]
    return subprocess.run(argv, cwd=folder, env=_helper("ucg_git").env(), capture_output=True, text=True)


def _committed_paths(pinned: _Pinned, old: str) -> list[str]:
    """Each path the commits after `old` changed, a byte that is no UTF-8 as Python names it."""
    done = _helper("ucg_git").run(pinned.repo, "diff", "--name-only", "--no-renames", "-z", old, "HEAD", text=False)
    assert done.returncode == 0, done.stderr
    return [os.fsdecode(path) for path in done.stdout.split(b"\0")[:-1]]


def _named(lines: list[str]) -> list[str]:
    """Each path the lines for a terminal name, as the shell reads it: those staged already, then those staged by name."""
    words = [line.split(" -- ", 1)[1] if " -- " in line else line.split(": ", 1)[1] for line in lines[:-1]]
    read = subprocess.run(["/bin/bash", "-c", f"printf '%s\\0' {' '.join(words)}"], capture_output=True)
    return [os.fsdecode(path) for path in read.stdout.split(b"\0")[:-1]]


@pytest.mark.parametrize("left", _LEFT)
def test_after_story_start_names_exits(left, launch_repository_under, tmp_path):
    folder = "sample folder" if left == "in-a-checkout-whose-path-holds-a-space" else "launch"
    pinned = _Pinned(launch_repository_under(folder), tmp_path)
    # Read as a pattern, the first names the second, which is to stay.
    for name in (":(top)gone.txt", "gone.txt"):
        pinned.write(name, "as it was\n")
    pinned.git("--literal-pathspecs", "add", "--", ":(top)gone.txt", "gone.txt")
    pinned.git("commit", "-q", "-a", "-m", "Sample hooks")
    if left == "a-merge-not-committed":
        _side_branch(pinned)
    pinned.made(pinned.launch(), pinned.start())
    paths, parents = [], []
    if left == "a-merge-not-committed":
        pinned.git("merge", "-q", "--no-commit", "--no-ff", "sample-side")
        paths, parents = ["side.txt"], [pinned.git("rev-parse", "sample-side").strip()]
    elif left == "out-of-the-index-and-kept":
        pinned.git("rm", "-q", "--cached", "kept.txt")
        paths = ["kept.txt"]
    elif left == "replaced-by-a-folder":
        (pinned.repo / "kept.txt").unlink()
        pinned.write("kept.txt/below.txt", "nobody added this one\n")
        paths = ["kept.txt"]
    elif left == "in-a-checkout-whose-path-holds-a-space":
        pinned.write("changed.txt", "changed\n")
        paths = ["changed.txt"]
    elif left == "a-staged-name-that-is-no-utf-8":
        paths = [os.fsdecode(b"not-text-\xff.txt")]
        try:
            pinned.write(paths[0], "new\n")
        except OSError:
            pytest.skip("a filesystem that takes UTF-8 names only")
        pinned.git("add", "--all")
    elif left == "each-kind-of-change":
        paths = [path for path in _dirty(pinned) if path != _SETTINGS]
        pinned.git("rm", "-q", "--cached", "kept.txt")
        (pinned.repo / "kept.txt").unlink()
        paths = sorted([*paths, "kept.txt"])
    elif left == "names-a-shell-or-git-would-read":
        # Read as a pattern, the first would take the file beside it along, which nobody is to commit.
        paths = ["-a b*.txt", ":(top)c.txt", "a 'quoted' $name.txt", "a 'line'\n\\end.txt"]
        for path in paths:
            pinned.write(path, "new\n")
        pinned.git("--literal-pathspecs", "add", "--", *paths)
        pinned.write(paths[0], "new, then changed\n")
        pinned.write("-a beside.txt", "nobody added this one\n")
        (pinned.repo / ":(top)gone.txt").unlink()
        paths.append(":(top)gone.txt")
        # A setting of the staging commands, which would change how the repository's own hook reads a path.
        _commit_hook(pinned, 'test -z "$GIT_LITERAL_PATHSPECS"')
    # From a subfolder in one case, and with a message of its own: the commands hold from any folder, with that message.
    below = {"cwd": pinned.repo / "scaffolded"} if left == "each-kind-of-change" else {}
    message = _MESSAGE if below else "docs(sample): it's a subject of its own"
    problems, done = _refusal_problems(pinned, pinned.remediate(*(() if below else ("--message", message)), **below))
    assert problems == []
    said = " ".join(done.stderr.split())
    assert "start a new Claude Code session in this repository" in said
    if not paths:
        assert "git -C" not in done.stderr and "nothing tracked" in said
        return
    assert "in a terminal outside the session" in said
    assert "These commands save the changes, and the run itself goes on in a new session." in said
    # A story's own path is the operator's to leave out, and the last command takes all that is staged.
    assert "leave it out of the commands, and where it is staged, unstage it with git restore --staged" in said
    # What is staged already and then the commands stand below the line that introduces them, each on one line that a
    # terminal shows as it is, whatever a path holds. Together they name each path once.
    lines = done.stderr.splitlines()[1:]
    assert [line for line in lines if not (line.startswith(("  git -C ", "  Staged already: ")) and line.isprintable())] == []
    assert sorted(_named(lines)) == sorted(paths)
    commands = "\n".join(line for line in lines if line.startswith("  git -C "))
    before, old = pinned.state()["paths"], pinned.head()
    ran = _run_in_a_terminal(commands, tmp_path)
    assert ran.returncode == 0, (commands, ran.stderr)
    assert pinned.git("log", "-1", "--format=%P").split() == [old, *parents]
    assert sorted(_committed_paths(pinned, old)) == sorted(paths)
    assert pinned.git("log", "-1", "--format=%s").strip() == message
    # What git did not track before, it does not track now; nothing else is left.
    untracked = [line for line in before.split(b"\0") if line.startswith(b"??")]
    assert [line for line in pinned.state()["paths"].split(b"\0") if line] == untracked


def test_a_path_left_out_of_the_commands(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.git("commit", "-q", "-a", "-m", "Sample hooks")
    pinned.made(pinned.launch(), pinned.start())
    # The operator's own changes, and a story's, one of each staged.
    for name in ("changed.txt", "kept.txt", "moved.txt", "deleted.txt"):
        pinned.write(name, "changed\n")
    pinned.git("add", "--", "kept.txt", "deleted.txt")
    _, done = _refusal_problems(pinned, pinned.remediate())
    lines = done.stderr.splitlines()[1:]
    assert lines[0] == "  Staged already: deleted.txt kept.txt"
    assert lines[1].endswith(" add -- changed.txt moved.txt")
    old = pinned.head()
    # As the refusal says: the story's two paths, one left out of the command and one unstaged.
    top = shlex.quote(str(pinned.repo))
    commands = [f"git -C {top} restore --staged deleted.txt", lines[1].removesuffix(" moved.txt"), *lines[2:]]
    ran = _run_in_a_terminal("\n".join(commands), tmp_path)
    assert ran.returncode == 0, (commands, ran.stderr)
    assert _committed_paths(pinned, old) == ["changed.txt", "kept.txt"]
    assert pinned.git("status", "--porcelain").splitlines() == [" M deleted.txt", " M moved.txt"]


@pytest.mark.parametrize("other", ["on-a-protected-branch", "on-no-branch", "with-a-conflict"])
def test_after_story_start_with_another_reason(other, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.made(pinned.launch(), pinned.start())
    if other == "with-a-conflict":
        _conflict(pinned)
    else:
        pinned.git("switch", "-q", *(["main"] if other == "on-a-protected-branch" else ["--detach"]))
    problems, done = _refusal_problems(pinned, pinned.remediate())
    assert problems == []
    said = " ".join(done.stderr.split())
    assert "start a new Claude Code session in this repository" in said and "git -C" not in said
    ways_out = {
        "on-a-protected-branch": "main is a protected branch, so run the launch first",
        "on-no-branch": "HEAD is on no branch, so run the launch first",
        "with-a-conflict": "a merge left a conflict in changed.txt. Once it is settled",
    }
    assert ways_out[other] in said


# ---------------------------------------------------------------------------
# No commit that could be explained
# ---------------------------------------------------------------------------


def _detached(pinned: _Pinned) -> None:
    pinned.git("switch", "-q", "--detach")


def _unborn(pinned: _Pinned) -> None:
    pinned.git("checkout", "-q", "--orphan", "sample-orphan")


def _conflict(pinned: _Pinned) -> None:
    """A merge that stopped on one path, which git would commit with its conflict marks."""
    pinned.git("commit", "-q", "-a", "-m", "Sample hooks")
    pinned.git("switch", "-q", "-c", "sample-side")
    pinned.write("changed.txt", "one side\n")
    pinned.git("commit", "-q", "-a", "-m", "Sample side")
    pinned.git("switch", "-q", _BRANCH)
    pinned.write("changed.txt", "the other side\n")
    pinned.git("commit", "-q", "-a", "-m", "Sample other side")
    assert _helper("ucg_git").run(pinned.repo, "merge", "sample-side").returncode != 0


def _stages(*stages: int):
    """The path `kept.txt` at the stages `stages` of a conflict alone, as a merge settled in part leaves it."""

    def make(pinned: _Pinned) -> None:
        blob = pinned.git("rev-parse", "HEAD:kept.txt").strip()
        lines = [f"0 {'0' * 40}\tkept.txt", *(f"100644 {blob} {stage}\tkept.txt" for stage in stages)]
        _helper("ucg_git").git(pinned.repo, "update-index", "--index-info", input="\n".join(lines) + "\n")

    return make


def _gone_tip_record(pinned: _Pinned) -> None:
    pinned.tip_file.unlink()


def _no_segment(pinned: _Pinned) -> None:
    """Nothing here: the test takes the record away between the guard and the call."""


def _unreadable_tip_record(pinned: _Pinned) -> None:
    pinned.tip_file.write_text("sample\n" + pinned.tip_file.read_text(encoding="utf-8"), encoding="utf-8")


def _empty_tip_record(pinned: _Pinned) -> None:
    pinned.tip_file.write_bytes(b"")


def _tip_record_of_a_newer_release(pinned: _Pinned) -> None:
    with open(pinned.tip_file, "a", encoding="utf-8") as log:
        log.write('{"schema": 99, "entry": "sample-entry"}\n')


def _unreadable_run_history(pinned: _Pinned) -> None:
    (pinned.copies / "run-history.jsonl").write_text('sample\n{"schema": 1}\n', encoding="utf-8")


def _closed_tip_record(pinned: _Pinned) -> None:
    if os.geteuid() == 0:
        pytest.skip("root writes to a file that refuses writes")
    pinned.tip_file.chmod(0o444)


# What the refusal says of a tip record that is lost, after why it is.
_RULING = ". Way out: a tip ruling in `/ucg-resolve`, by which"
_UNEXPLAINED = {
    "on-no-branch": (_detached, "HEAD is on no branch"),
    "no-commit-yet": (_unborn, "sample-orphan holds no commit"),
    "a-path-with-a-conflict": (_conflict, "changed.txt"),
    "a-path-both-sides-added": (_stages(2, 3), "kept.txt"),
    "a-path-both-sides-deleted": (_stages(1), "kept.txt"),
    "no-segment": (_no_segment, "preflight_check.py"),
    "a-tip-record-that-does-not-read": (_unreadable_tip_record, "is lost: line 1"),
    "an-empty-tip-record": (_empty_tip_record, f"is lost: it holds no entry{_RULING}"),
    "a-tip-record-a-newer-release-wrote": (_tip_record_of_a_newer_release, "newer"),
    "a-run-history-that-does-not-read": (_unreadable_run_history, "run-history.jsonl"),
    "a-tip-record-closed-to-writes": (_closed_tip_record, "Way out: make it readable and writable for this account again"),
    "a-tip-record-that-is-gone": (_gone_tip_record, f"is lost: it is gone{_RULING}"),
}


@pytest.mark.parametrize("case", list(_UNEXPLAINED))
def test_refused_where_no_commit_can_be_explained(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    break_it, says = _UNEXPLAINED[case]
    if case != "a-path-with-a-conflict":
        _dirty(pinned)
    break_it(pinned)
    # The guard refuses a call where no segment record reads, so that record goes once it let this one through.
    guard, _, call = pinned.remediate().partition(" && ")
    gone = [shlex.join(["/bin/rm", "-r", str(pinned.state_root / "segments")])] if case == "no-segment" else []
    problems, done = _refusal_problems(pinned, guard, *gone, call)
    assert problems == []
    assert says in " ".join(done.stderr.split())


def test_refused_where_this_account_cannot_read_the_tip_record(launch_repository, tmp_path):
    """The rights of the file are a way out there, beside the tip ruling, which stands first."""
    if os.geteuid() == 0:
        pytest.skip("root reads a file that refuses reads")
    pinned = _Pinned(launch_repository, tmp_path)
    _dirty(pinned)
    tip = pinned.head()
    pinned.tip_file.chmod(0o000)
    done = pinned.session(pinned.remediate())
    pinned.tip_file.chmod(0o600)
    assert (done.returncode, done.stdout, pinned.head(), pinned.entries("remediation")) == (1, "", tip, [])
    said = " ".join(done.stderr.split())
    ruling, _, rights = said.partition(". Or make it readable and writable for this account again, then make the same call again.")
    assert f"is lost: it cannot be read (Permission denied){_RULING}" in ruling and rights == "", said
    # And there it is, once the file reads again.
    pinned.made(pinned.remediate())


def test_refused_where_git_cannot_read_the_tree(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    index, aside = (shlex.quote(str(pinned.repo / ".git" / name)) for name in ("index", "sample-index"))
    guard, _, call = pinned.remediate().partition(" && ")
    broken = f"/bin/cp {index} {aside} && printf sample > {index}"
    problems, done = _refusal_problems(pinned, guard, broken, f"{{ {call}; code=$?; /bin/mv {aside} {index}; exit $code; }}")
    assert problems == []
    assert "committed nothing" in done.stderr and "index" in done.stderr


def test_a_state_root_that_cannot_be_made(monkeypatch, capsys, tmp_path):
    script = _loaded()
    claude = script.ucg_records.Process(4242, 1, "claude", 7)

    def unmade(common_dir):
        raise script.launch_steps.StateRootUnmade("the sample folder cannot be made.")

    monkeypatch.setattr(script.ucg_records, "find_common_dir", lambda: tmp_path)
    monkeypatch.setattr(script.ucg_records, "walk_to_claude", lambda: script.ucg_records.ProcessWalk((claude,), claude))
    monkeypatch.setattr(script.ucg_records, "take_handoff", lambda *_: script.ucg_records.Handoff("sample-session", None, None))
    monkeypatch.setattr(script.launch_steps, "launch_lock", unmade)
    assert script.main([]) == 1
    out, err = capsys.readouterr()
    assert out == "" and "committed nothing: the sample folder cannot be made. Once that is cleared" in err


def _commit_hook(pinned: _Pinned, body: str, name: str = "pre-commit") -> None:
    hook = pinned.repo / ".git" / "hooks" / name
    hook.parent.mkdir(exist_ok=True)
    hook.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    hook.chmod(0o755)


@pytest.mark.parametrize("hook", ["that-says-why", "that-says-nothing"])
def test_failing_hook_leaves_the_tree_as_it_was(hook, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    paths = _dirty(pinned)
    _commit_hook(pinned, "echo sample hook words >&2\nexit 3" if hook == "that-says-why" else "exit 3")
    problems, done = _refusal_problems(pinned, pinned.remediate())
    assert problems == []
    assert ("sample hook words" if hook == "that-says-why" else "git exited 1 and said nothing") in done.stderr
    assert "committed nothing" in done.stderr
    _commit_hook(pinned, "exit 0")
    [printed] = pinned.made(pinned.remediate())
    assert (printed["committed"], printed["paths"]) == (True, paths)


def test_commit_git_failed_after_keeps_its_entry(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    old = pinned.head()
    # git runs this hook once the branch has moved, and ends there.
    _commit_hook(pinned, "kill -9 $PPID", "post-commit")
    done = pinned.session(pinned.remediate())
    new = pinned.head()
    assert new != old
    assert (done.returncode, done.stdout) == (1, "") and "Traceback" not in done.stderr
    assert new in done.stderr and "recorded it" in done.stderr
    [entry] = pinned.entries("remediation")
    assert (entry["old_tip"], entry["new_tip"], entry["paths"]) == (old, new, [_SETTINGS])


def test_commit_without_its_entry_is_named(launch_repository, tmp_path):
    if os.geteuid() == 0:
        pytest.skip("root writes to a file that refuses writes")
    pinned = _Pinned(launch_repository, tmp_path)
    old = pinned.head()
    _commit_hook(pinned, f"exec /bin/chmod 444 {shlex.quote(str(pinned.tip_file))}")
    done = pinned.session(pinned.remediate())
    new = pinned.head()
    assert new != old and pinned.entries("remediation") == []
    assert (done.returncode, done.stdout) == (1, "") and "Traceback" not in done.stderr
    assert all(word in done.stderr for word in (_BRANCH, old, new, str(pinned.tip_file)))


# Holds the launch lock while it runs a command, until that command waits for the lock (on a system that shows no open
# files, for a few seconds), and says then whether the file of the branch still holds what it held.
_HELD = """\
import fcntl
import os
import subprocess
import sys
import time
from pathlib import Path

lock, branch, argv = sys.argv[1], Path(sys.argv[2]), sys.argv[3:]
with open(lock, "r+") as held:
    fcntl.flock(held, fcntl.LOCK_EX)
    tip = branch.read_text()
    waiting = subprocess.Popen(argv)
    deadline = time.monotonic() + (60 if sys.platform == "linux" else 3)
    while waiting.poll() is None and time.monotonic() < deadline:
        try:
            opened = [os.readlink(f"/proc/{waiting.pid}/fd/{entry}") for entry in os.listdir(f"/proc/{waiting.pid}/fd")]
        except OSError:
            opened = []
        if os.path.realpath(lock) in opened:
            break
        time.sleep(0.01)
    print("no commit yet" if branch.read_text() == tip else "the commit is there", file=sys.stderr)
sys.exit(waiting.wait())
"""


def test_waits_for_a_launch(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    guard, _, _ = pinned.remediate().partition(" && (cd ")
    files = [str(pinned.state_root / "launch.lock"), str(pinned.repo / ".git" / "refs" / "heads" / _BRANCH)]
    words = [pinned.start_path, *_KERNEL_FLAGS, str(pinned.scripts / _SCRIPT)]
    done = pinned.session(guard, shlex.join([sys.executable, "-c", _HELD, *files, *words]))
    assert done.returncode == 0, done.stderr
    assert "no commit yet" in done.stderr
    assert json.loads(done.stdout)["committed"] is True


# Puts the time of every slot of a folder back by a number of seconds.
_AGE = """\
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

[slot] = Path(sys.argv[1]).glob("*.json")
record = json.loads(slot.read_text())
written = datetime.fromisoformat(record["written_at"]) - timedelta(seconds=int(sys.argv[2]))
slot.write_text(json.dumps(dict(record, written_at=written.strftime("%Y-%m-%dT%H:%M:%SZ"))))
"""


def test_aged_slot_refused(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    _dirty(pinned)
    guard, _, call = pinned.remediate().partition(" && ")
    older = _helper("stand_in_claude").FRESH_SECONDS + 5
    aged = shlex.join([sys.executable, "-c", _AGE, str(pinned.runs / "handoff"), str(older)])
    problems, done = _refusal_problems(pinned, guard, aged, call)
    assert problems == []
    assert "found no fresh handoff slot" in done.stderr


@pytest.mark.parametrize("words", [("--session-id", "sample-session"), ("changed.txt",)], ids=["a-session-id", "a-path"])
def test_arguments_it_does_not_take(words, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    before = pinned.state()
    done = pinned.session(pinned.remediate(*words))
    assert (done.returncode, done.stdout) == (2, "") and "unrecognized arguments" in done.stderr
    assert pinned.state() == before
