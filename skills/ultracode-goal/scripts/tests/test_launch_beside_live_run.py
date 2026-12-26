#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the launch of a UCG run in a checkout where another session's run of another Epic is live.

`run_launch.py` refuses that launch before it writes or moves anything, and
names two ways on: a folder of its own for the second Epic, or this folder once
the first run has ended.

- `test_another_epic_refused`: from the top of the checkout, from a folder below
  it and through a link to it, with staged, unstaged, untracked and stashed work
  there and a run whose process is gone open in the chain. No file of the
  repository or of the state root changes, and the same call goes through once
  the live run has ended. `test_another_epic_twin`: with the comparison removed,
  the launch switches the checkout and takes that work along.
- `test_two_launches_at_once`: of two launches for two Epics made at the same
  time one goes through, and a launch that waited for the lock judges the chain
  as it stands then.
- `test_each_way_on_holds`: each command the refusal prints, run in a shell as
  printed, gives a folder where the second Epic launches on its own branch while
  the first checkout stays as it is; and this folder takes the launch once the
  first run has ended, and once its process is gone.
  `test_names_the_folder_that_is_there`: the folder in place of a command, where
  it is a checkout of this repository already, with the commands that clear a
  gone worktree git still counts the Epic's branch as checked out in.
  `test_a_base_that_names_no_commit_is_refused_first`: no words hold such a base.
  `test_names_a_clone_where_a_worktree_is_no_way_out`: a separate clone, made
  with the commands of the documentation's own section;
  `test_a_clone_takes_the_commits_of_an_epic_already_begun`: with the section's
  command for that Epic's branch, and without it a branch with none of them.
- `test_not_refused`: each launch that goes through beside another run, and, for
  each, a kernel without that comparison, which refuses it.
  `test_a_run_passed_over_hides_no_other`: such a run hides no live one, launched
  before it or after it.
- `test_undecided_reading_goes_on`: a run that cannot be judged refuses nothing,
  and the launch names it in one line.
- `test_lost_record_still_refuses`: no lost, changed or unreadable record opens a
  way past the refusal.
- `test_resumed_run_is_live`: a run resumed in another process is judged by that
  process from its next story start on, also one that had launched another run
  before, and no launch closes it as gone.
  `test_a_launch_takes_a_process_on_once_it_comes_after_the_story_start`: when a
  process went on to another run. `test_which_process_judges_a_run` and
  `test_which_process_ends_a_run`: which of the recorded processes that is, and
  what each launch that ends runs does by it.
- `test_a_lost_tip_record_hides_a_resumed_run`: the one lost record that opens a way,
  with the words the documentation says so in, until the run starts its next story.
- `test_a_closed_run_starts_no_story`: a run a launch closed as gone starts none in
  its resumed session until that session launches again.

The sessions are stand-in `claude` processes (`stand_in_claude.py`), the first one
alive while the second makes its calls (`_Open`); each call goes through the guard
the segment launch armed. A mutated copy of the kernel is built in a temporary
folder. Every name, key and value is invented, and every remote is a local path.

Stdlib + pytest only.
"""

from __future__ import annotations

import contextlib
import functools
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time
import types
from pathlib import Path
from typing import NamedTuple

import pytest
import summary_records
from launched_run import (
    _Driven,
    _EPIC,
    _FIRST,
    _HELD,
    _KERNEL_FLAGS,
    _OTHER_SESSION,
    _Pinned,
    _SCRIPT,
    _SCRIPTS,
    _SECOND,
    _append,
    _changed_files,
    _git_helper,
    _printed,
    _records,
    _run_ends,
    _stand_in,
)
from test_resolve_write import _write
from test_run_beside_run import _BELOW, _LOCAL_SETTINGS, _kernel

_OTHER, _THIRD_EPIC = "62", "55"
_DOCS = _SCRIPTS.parents[2] / "docs" / "troubleshooting.md"
_SECTION = "A second Epic beside a live run"
_SECTION_ADDRESS = "https://armelhbobdad.github.io/bmad-module-ultracode-goal/troubleshooting/#a-second-epic-beside-a-live-run"
_LIBRARY = "lib/ucg_records.py"
# The words of the refusal, as the launch prints them for the Epic 62 beside a run of the Epic 61.
_WORDS = (
    "Epic 61 is being run in this checkout, {checkout}, by another Claude Code session that is still open (process {pid}, run "
    "{run_id}). Starting Epic 62 here would switch the checkout to {branch} and take that run's uncommitted work along. No "
    "branch, file or commit was changed. There are two ways on. {folder_way} Or use this folder once that run has ended or its "
    "session is closed: first commit or stash, in a terminal, whatever `git status` still shows here."
)
_COMMAND_WAY = (
    "Run Epic 62 in a folder of its own: in a terminal, inside this checkout, `git worktree add --detach {folder} {base}`, copy in "
    "what this project keeps out of git, then start Claude Code in that folder and start the Epic there{with_base}."
)
_REFUSED = "UltraCode-Goal: run_launch.py could not launch the run: {words}. Then run the launch again."
_NO_BASE_KNOWN = "<branch the Epic starts from>"
# What the start in the new folder is given: the branch that took the place of those words, and the base of this launch.
_THAT_BRANCH, _THE_BASE = " with that branch as its `--base`", " with `--base {}` again"
_LISTED = "since git still lists a worktree whose folder is gone"


# ---------------------------------------------------------------------------
# Sessions that stay open, and the repository they work in
# ---------------------------------------------------------------------------

# Runs each text it is given in a shell of its own, one after the other, as Claude Code runs its Bash calls.
_STAYS = """\
folder=$1 count=0
while [ -d "$folder" ] && [ ! -e "$folder/leave" ] && [ "$SECONDS" -lt 900 ]; do
  if [ -e "$folder/$count.sh" ]; then
    /bin/bash --norc --noprofile "$folder/$count.sh" > "$folder/$count.out" 2> "$folder/$count.err"
    echo "$?" > "$folder/$count.part"
    /bin/mv "$folder/$count.part" "$folder/$count.code"
    count=$((count + 1))
  else
    /bin/sleep 0.03
  fi
done
"""


class _Open:
    """A session that stays open, so that its run is live: a stand-in `claude` process, started in `start` (the top of the
    repository when None), that makes each call it is given until it is left."""

    def __init__(self, world: _Pinned, start: Path | None = None):
        self.folder = world.tmp_path / f"sample-session-{len(list(world.tmp_path.glob('sample-session-*')))}"
        self.folder.mkdir()
        self.count = 0
        argv = [_stand_in()._claude(world.tmp_path), "--norc", "--noprofile", "-c", _STAYS, "claude", str(self.folder)]
        env = {name: value for name, value in world.env.items() if name != "CLAUDE_PID"}
        self.process = subprocess.Popen(argv, cwd=start or world.repo, env=env, stdin=subprocess.DEVNULL)
        self.pid = self.process.pid
        self.start_time = _records().process_entry(self.pid).start_time

    def does(self, *texts: str) -> subprocess.CompletedProcess:
        """The calls `texts` made one after the other, as one tool call each; the finished shell of them all."""
        place, text = self.folder / str(self.count), " && ".join(texts)
        self.count += 1
        place.with_suffix(".text").write_text(text, encoding="utf-8")
        os.replace(place.with_suffix(".text"), place.with_suffix(".sh"))
        deadline = time.monotonic() + 180
        while not place.with_suffix(".code").exists():
            assert self.process.poll() is None and time.monotonic() < deadline, f"the session made no such call: {text[:400]}"
            time.sleep(0.02)
        code, *said = (place.with_suffix(suffix).read_text(encoding="utf-8") for suffix in (".code", ".out", ".err"))
        return subprocess.CompletedProcess(text, int(code), *said)

    def made(self, *texts: str) -> list[dict]:
        """What each of the calls `texts` printed, each of which must succeed."""
        done = self.does(*texts)
        assert done.returncode == 0, (done.stdout, done.stderr)
        return _printed(done.stdout)

    def leave(self) -> None:
        """The session closed: its process is gone when this returns."""
        (self.folder / "leave").touch()
        try:
            self.process.wait(timeout=60)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
            raise


@contextlib.contextmanager
def _open(world: _Pinned, start: Path | None = None):
    """A session of `world` that stays open until the block ends, or it is left."""
    session = _Open(world, start)
    try:
        yield session
    finally:
        session.leave()


def _on(fixture, repo: Path):
    """The shared launch fixture with the repository at `repo` in the place of its own."""
    return types.SimpleNamespace(**{**vars(fixture), "repo": repo, "run": functools.partial(fixture.run, project_root=repo)})


def _named(fixture, name: str):
    """The shared launch fixture, whose repository is moved to a folder of the name `name` before any launch."""
    repo = fixture.repo.rename(fixture.repo.with_name(name))
    return _on(fixture, repo)


class _World(_Driven):
    """A repository a segment launch pinned, with `values` over the run values it records, on the branch of the Epic 61, and
    a remote whose address no message may hold."""

    remote = "sample-remote-of-the-project.git"

    def __init__(self, fixture, tmp_path: Path, scripts: Path = _SCRIPTS, *, branch: bool = True, **values):
        self.assessments = fixture.repo / "_bmad-output" / "test-artifacts"
        self.trace, self.impl = self.assessments / "traceability", fixture.repo / "_bmad-output" / "implementation-artifacts"
        folders = {"trace_output_dir": str(self.trace), "test_artifacts": str(self.assessments), "implementation_artifacts": str(self.impl)}
        self.git = _git_helper().git
        self.git(fixture.repo, "remote", "add", "origin", str(tmp_path / self.remote))
        _Pinned.__init__(self, fixture, tmp_path, scripts, branch=branch, values={**folders, **values})
        self.top = os.path.realpath(fixture.repo)
        self.common = Path(self.top, ".git")

    def launch(self, *more: str, epic: str = _OTHER, cwd: Path | None = None, session_id: str = _OTHER_SESSION) -> str:
        """The launch of the Epic `epic` from the checkout `cwd`, by another session than the first run's."""
        return self.call(self.of_epic(epic, *more), cwd, session_id=session_id)

    def worktree(self, name: str, *words: str) -> Path:
        """A linked worktree in the folder `name` beside the repository, on no branch unless `words` say otherwise."""
        folder = Path(self.top).with_name(name)
        self.git(self.repo, "worktree", "add", "-q", *(words or ("--detach",)), str(folder), "main")
        return folder

    def head(self, checkout: Path | None = None) -> str:
        """The branch the checkout `checkout` is on, the first one when None."""
        return self.git(checkout or self.repo, "symbolic-ref", "--short", "HEAD").strip()

    def tip_file(self) -> Path:
        return self.state_root / "tip" / f"{self.segment}.jsonl"

    def starts_retold(self, **fields) -> None:
        """Every story-start entry of the segment launched, with `fields` over its own; one given as `...` is taken out."""
        entries = [json.loads(line) for line in self.tip_file().read_text(encoding="utf-8").splitlines()]
        for entry in entries:
            if entry["entry"] == "story-start":
                entry.update(fields)
                for name in [name for name, value in fields.items() if value is ...]:
                    del entry[name]
        self.tip_file().write_text("".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8")


def _live_process() -> dict:
    """The pid and the start time of the process this test runs in, which is live."""
    found = _records().process_entry(os.getpid())
    return {"pid": found.pid, "start_time": found.start_time}


def _words(world: _World, run: dict, folder_way: str, *, pid: int | None = None, checkout: str | None = None, branch: str | None = None) -> str:
    """The words of the refusal beside the run whose launch entry is `run`, with `folder_way` as the first way on."""
    told = {"checkout": shlex.quote(checkout or world.top), "pid": pid or run["pid"], "run_id": run["run_id"]}
    return _WORDS.format(**told, branch=branch or f"ultracode/epic-{_OTHER}", folder_way=folder_way)


def _command_way(folder: str, base: str = "main", with_base: str = "") -> str:
    return _COMMAND_WAY.format(folder=shlex.quote(folder), base=base, with_base=with_base)


def _refused(done: subprocess.CompletedProcess) -> str:
    """The words of the refusal the finished launch `done` printed, and nothing else."""
    assert (done.returncode, done.stdout) == (1, ""), (done.stdout, done.stderr)
    head, tail = _REFUSED.split("{words}")
    assert done.stderr.startswith(head) and done.stderr.endswith(tail + "\n") and done.stderr.count("\n") == 1, done.stderr
    return done.stderr[len(head) : -len(tail) - 1] + "."


def _commands(words: str) -> list[str]:
    """Each git command the refusal gives to run, as printed."""
    return re.findall(r"`(git worktree [^`]*)`", words)


def _typed(world: _World, commands: list[str]) -> None:
    """Each of `commands` typed in a terminal in the first checkout."""
    for command in commands:
        done = subprocess.run(command, shell=True, cwd=world.repo, env=world.env, capture_output=True, text=True, timeout=120)
        assert done.returncode == 0, (command, done.stderr)


def _first_checkout(world: _World) -> dict[str, bytes]:
    """What the first checkout holds: each file of its tree, its index, where its HEAD is, and its branch."""
    held = {path: data for path, data in world.files().items() if path.startswith(f"{world.repo}/") and f"{world.repo}/.git/" not in path}
    kept = ("HEAD", "index", f"refs/heads/ultracode/epic-{_EPIC}")
    return {**held, **{name: (world.repo / ".git" / name).read_bytes() for name in kept}}


def _launches_in(world: _World, folder: Path, *more: str) -> dict:
    """The launch of the Epic 62 in the checkout `folder` by a session of its own started there, through the hooks that run
    there, while the first run goes on: it goes through on its own branch and leaves the first checkout as it is."""
    before = _first_checkout(world)
    with _open(world, folder) as there:
        [printed] = there.made(world.launch(*more, cwd=folder, session_id="third-sample-session"))
    assert printed["run"]["checkout"] == os.path.realpath(folder) and printed["closed"] == []
    assert world.head(folder) == printed["epic_branch"]["name"] == f"ultracode/epic-{_OTHER}"
    assert _first_checkout(world) == before
    return printed


# ---------------------------------------------------------------------------
# The refusal
# ---------------------------------------------------------------------------


def _work_in_progress(world: _World) -> None:
    """Work nobody committed: a stash, a staged file, a changed tracked one and one git does not track."""
    (world.repo / "sample-stashed.txt").write_text("stashed\n", encoding="utf-8")
    world.git(world.repo, "add", "sample-stashed.txt")
    world.git(world.repo, "stash", "push", "-q", "-m", "Sample stash")
    (world.repo / "sample-staged.txt").write_text("staged\n", encoding="utf-8")
    world.git(world.repo, "add", "sample-staged.txt")
    (world.repo / "pytest.ini").write_text("[pytest]\n# changed and not staged\n", encoding="utf-8")
    (world.repo / "sample-folder").mkdir()
    (world.repo / "sample-folder" / "sample-untracked.txt").write_text("untracked\n", encoding="utf-8")
    listed = world.git(world.repo, "status", "--porcelain", "--untracked-files=all")
    assert {line[:2] for line in listed.splitlines()} == {"A ", " M", "??"} and world.git(world.repo, "stash", "list")


def _live_and_gone(world: _World, first: _Open) -> tuple[dict, dict]:
    """The launch entry of the run of the Epic 61 the session `first` makes, and that of one of the same Epic, launched
    beside it, whose process is gone: both open."""
    first.made(world.call())
    world.launched(world.call(session_id="gone-sample-session"))
    live, gone = world.chain()
    assert (live["pid"], live["epic"], gone["epic"]) == (first.pid, _EPIC, _EPIC) and gone["pid"] != first.pid
    return live, gone


def _refusal_problems(world: _World, second: _Open, call: str) -> tuple[list[str], subprocess.CompletedProcess]:
    """How the launch `call` differs from a refusal that exits 1, prints nothing on stdout and changes no file; and the
    finished call."""
    before, refs = world.files(), world.git(world.repo, "for-each-ref")
    done = second.does(call)
    changed = _changed_files(before, world.files(), world)
    problems = [f"exit {done.returncode}: {done.stderr[-600:]!r}"] if done.returncode != 1 else []
    problems += [f"printed {done.stdout}"] if done.stdout else []
    problems += [f"changed {changed}"] if changed or world.git(world.repo, "for-each-ref") != refs else []
    return problems, done


@pytest.mark.parametrize("where", ["from-the-top", "from-a-folder-below", "through-a-link"])
def test_another_epic_refused(where, launch_repository, tmp_path):
    world = _World(launch_repository, tmp_path)
    cwd = world.repo
    if where == "from-a-folder-below":
        cwd = world.repo / "sample-folder"
    elif where == "through-a-link":
        cwd = tmp_path / "sample-link"
        cwd.symlink_to(world.repo)
    with _open(world) as first, _open(world) as second:
        live, gone = _live_and_gone(world, first)
        _work_in_progress(world)
        problems, done = _refusal_problems(world, second, world.launch(cwd=cwd))
        assert problems == []
        assert _refused(done) == _words(world, live, _command_way(f"{world.top}-{_OTHER}"))
        assert world.remote not in done.stderr
        assert world.head() == f"ultracode/epic-{_EPIC}" and [entry["entry"] for entry in world.chain()] == ["run-launch"] * 2
        # The same call once the live run has ended: it goes through, and only then closes the run whose process is gone.
        first.made(world.end())
        [printed] = second.made(world.launch(cwd=cwd))
        assert printed["closed"] == [{"run_id": gone["run_id"], "reason": "session-gone"}]
        assert world.head() == f"ultracode/epic-{_OTHER}"


# The launch's own test of what the finder gives it, and a launch that asks nothing.
_COMPARED, _NOT_COMPARED = "        if live is not None:\n", "        if False:\n"


@pytest.mark.parametrize("kernel", ["the-kernel-as-it-is", "the-comparison-removed"])
def test_another_epic_twin(kernel, launch_repository, tmp_path):
    change = (_COMPARED, _COMPARED if kernel == "the-kernel-as-it-is" else _NOT_COMPARED)
    world = _World(launch_repository, tmp_path, _kernel(tmp_path, change, script=_SCRIPT))
    with _open(world) as first, _open(world) as second:
        _live_and_gone(world, first)
        _work_in_progress(world)
        problems, _ = _refusal_problems(world, second, world.launch())
        if kernel == "the-kernel-as-it-is":
            assert problems == []
            return
        assert [problem.split()[0] for problem in problems] == ["exit", "printed", "changed"], problems
        assert world.head() == f"ultracode/epic-{_OTHER}"
        # The first run's work went along.
        assert "A  sample-staged.txt" in world.git(world.repo, "status", "--porcelain")


# Holds the launch lock while the call it is given starts and waits for it, and puts the first run's launch entry back into
# the chain before it lets go, as a launch that held the lock would leave it.
_LAUNCHED_MEANWHILE = _HELD.replace("    print(", "    os.replace(chain + '.sample', chain)\n    print(")


@pytest.mark.parametrize("case", ["both-as-they-come", "one-that-waited-for-the-lock"])
def test_two_launches_at_once(case, launch_repository, tmp_path):
    world = _World(launch_repository, tmp_path)
    with _open(world) as first, _open(world) as second:
        if case == "one-that-waited-for-the-lock":
            assert _LAUNCHED_MEANWHILE != _HELD
            first.made(world.call())
            world.chain_file.rename(f"{world.chain_file}.sample")
            files, words = [str(world.state_root / "launch.lock"), str(world.chain_file)], world.of_epic(_OTHER)
            holding = [sys.executable, "-c", _LAUNCHED_MEANWHILE, *files, world.start, *_KERNEL_FLAGS, *words]
            done = second.does(world.guard(words, session_id=_OTHER_SESSION), shlex.join(holding))
            assert (done.returncode, done.stdout) == (1, "") and f"(process {first.pid}, run " in done.stderr, done.stderr
            assert len(world.chain()) == 1 and world.head() == f"ultracode/epic-{_EPIC}"
            return
        seen: dict[str, subprocess.CompletedProcess] = {}
        calls = {_EPIC: (first, world.call()), _OTHER: (second, world.launch())}
        threads = [
            threading.Thread(target=lambda epic=epic, by=by, call=call: seen.__setitem__(epic, by.does(call)))
            for epic, (by, call) in calls.items()
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        [won] = [epic for epic, done in seen.items() if done.returncode == 0]
        [lost] = calls.keys() - {won}
        assert (seen[lost].returncode, seen[lost].stdout) == (1, ""), seen
        assert f"Epic {won} is being run in this checkout" in seen[lost].stderr
        assert [entry["epic"] for entry in world.chain()] == [won] and world.head() == f"ultracode/epic-{won}"


# ---------------------------------------------------------------------------
# The two ways on
# ---------------------------------------------------------------------------


class _Way(NamedTuple):
    """A case of the first way on where it is a command: what the repository holds, the words of the launch after its
    Epic, the values a segment launch records, the folder and the base the command names, and the commands before it."""

    options: tuple[str, ...] = ()
    values: dict = {}
    after: str = ""
    base: str = "main"
    before: tuple[str, ...] = ()


_AWAY = "sample-place-of-the-epic"
_COMMANDS = {
    "the-one-protected-branch": _Way(),
    "a-base": _Way(options=("--base", "sample-base"), base="sample-base"),
    "a-base-whose-name-needs-quoting": _Way(options=("--base", "sample's-$base"), base="sample's-$base"),
    "several-protected-branches": _Way(options=(), values={"protected_branches": ["main", "sample-base"]}, base=_NO_BASE_KNOWN),
    "several-protected-branches-and-a-base": _Way(
        options=("--base", "sample-base"), values={"protected_branches": ["main", "sample-base"]}, base="sample-base"
    ),
    "one-of-two-protected-branches-there": _Way(values={"protected_branches": ["sample-absent", "sample-base"]}, base="sample-base"),
    "no-protected-branch": _Way(values={"protected_branches": ["sample-absent"]}, base=_NO_BASE_KNOWN),
    "one-protected-branch-named-twice": _Way(values={"protected_branches": ["main", "main"]}),
    "a-prefix-of-the-projects-own": _Way(values={"epic_branch_prefix": "sample/epic-"}),
    "a-folder-that-is-there": _Way(after="-2"),
    "a-folder-that-holds-a-repository-of-its-own": _Way(after="-2"),
    "a-folder-and-the-next-one-there": _Way(after="-3"),
    "a-folder-there-and-the-next-one-listed": _Way(after="-3"),
    "a-worktree-listed-there-and-gone": _Way(before=("git worktree prune",)),
    "a-worktree-listed-there-gone-and-locked": _Way(before=("git worktree unlock {folder}", "git worktree prune")),
    "a-worktree-listed-there-and-another-folder-in-its-place": _Way(after="-2"),
    "the-epics-branch-in-a-worktree-that-is-gone": _Way(before=("git worktree prune",)),
    "the-epics-branch-in-a-locked-worktree-that-is-gone": _Way(before=(f"git worktree unlock {{beside}}/{_AWAY}", "git worktree prune")),
    "the-epics-branch-in-a-gone-worktree-listed-there": _Way(options=("--base", "sample-base"), base="sample-base", before=("git worktree prune",)),
}


def _set_up(case: str, world: _World) -> None:
    """What `case` finds beside the first checkout."""
    folder, epic_branch = Path(f"{world.top}-{_OTHER}"), ("-b", f"ultracode/epic-{_OTHER}")
    if case.startswith("a-folder"):
        folder.mkdir()
        (folder / "sample-notes.txt").write_text("the operator's own\n", encoding="utf-8")
        if case == "a-folder-and-the-next-one-there":
            Path(f"{folder}-2").write_text("a file of the operator's\n", encoding="utf-8")
        elif case == "a-folder-there-and-the-next-one-listed":
            shutil.rmtree(world.worktree(f"{folder.name}-2"))
        elif case == "a-folder-that-holds-a-repository-of-its-own":
            world.git(folder, "init", "-q")
    elif case.startswith("a-worktree-listed-there"):
        world.worktree(folder.name)
        if case.endswith("-locked"):
            world.git(world.repo, "worktree", "lock", str(folder))
        shutil.rmtree(folder)
        if case.endswith("-in-its-place"):
            folder.mkdir()
    elif case.startswith("the-epics-branch"):
        gone = world.worktree(folder.name if case.endswith("-listed-there") else _AWAY, *epic_branch)
        if "-locked-" in case:
            world.git(world.repo, "worktree", "lock", str(gone))
        shutil.rmtree(gone)


# The checkout's own name holds a blank and a single quote in these.
_ODDLY_NAMED = ("the-one-protected-branch", "a-base-whose-name-needs-quoting", "a-folder-that-is-there", "a-worktree-listed-there-gone-and-locked")
_ENDS = ("this-folder-once-the-run-has-ended", "this-folder-once-its-process-is-gone")


@pytest.mark.parametrize("case", [*_COMMANDS, *_ENDS])
def test_each_way_on_holds(case, launch_repository, tmp_path):
    fixture = _named(launch_repository, "sample's checkout") if case in _ODDLY_NAMED else launch_repository
    way = _COMMANDS.get(case, _Way())
    for branch in ("sample-base", "sample's-$base"):  # each a commit ahead of `main`
        _git_helper().git(fixture.repo, "branch", branch)
    _git_helper().git(fixture.repo, "commit", "-q", "--allow-empty", "-m", "Sample later work on main")
    world = _World(fixture, tmp_path, **way.values)
    with _open(world) as first, _open(world) as second:
        first.made(world.call())
        [run] = world.chain()
        _work_in_progress(world)
        if case in _ENDS:
            assert _refused(second.does(world.launch())) == _words(world, run, _command_way(f"{world.top}-{_OTHER}"))
            # The refusal's other way on, as it says: the work of the first run is stashed, and the session closed or its run ended.
            work = ("sample-staged.txt", "pytest.ini", "sample-folder")
            world.git(world.repo, "stash", "push", "-q", "--include-untracked", "-m", "Sample work of the first run", "--", *work)
            if case == "this-folder-once-the-run-has-ended":
                first.made(world.end())
            else:
                first.leave()
            [printed] = second.made(world.launch())
            assert printed["closed"] == ([] if case == "this-folder-once-the-run-has-ended" else [{"run_id": run["run_id"], "reason": "session-gone"}])
            left = world.git(world.repo, "status", "--porcelain", "--untracked-files=all")
            assert world.head() == f"ultracode/epic-{_OTHER}" and not [name for name in work if name in left]
            return
        _set_up(case, world)
        words = _refused(second.does(world.launch(*way.options)))
        folder = f"{world.top}-{_OTHER}{way.after}"
        shown = way.base if way.base == _NO_BASE_KNOWN else shlex.quote(way.base)
        with_base = _THE_BASE.format(shown) if way.options else _THAT_BRANCH if way.base == _NO_BASE_KNOWN else ""
        given = {"folder": shlex.quote(f"{world.top}-{_OTHER}"), "beside": Path(world.top).parent}
        before = [command.format(**given) for command in way.before]
        commands = [*before, f"git worktree add --detach {shlex.quote(folder)} {shown}"]
        assert _commands(words) == commands and world.remote not in words
        assert f"start the Epic there{with_base}. Or use this folder" in words and (_LISTED in words) == bool(before)
        if not before:
            branch = f"{way.values.get('epic_branch_prefix', 'ultracode/epic-')}{_OTHER}"
            assert words == _words(world, run, _command_way(folder, shown, with_base), branch=branch)
        if case == "a-prefix-of-the-projects-own":
            return
        # Run as printed; the operator puts the branch in the place of the words that stand for it.
        held = _first_checkout(world)
        _typed(world, [command.replace(_NO_BASE_KNOWN, "main") for command in commands])
        assert _first_checkout(world) == held
        there = way.options or (("--base", "main") if way.base == _NO_BASE_KNOWN else ())
        printed = _launches_in(world, Path(folder), *there)
        base = way.base if way.base != _NO_BASE_KNOWN else "main"
        if not case.startswith("the-epics-branch"):
            assert printed["epic_branch"]["created"] is True
            assert printed["epic_branch"]["tip"] == world.git(world.repo, "rev-parse", f"refs/heads/{base}").strip()


def _the_folder_a_worktree(world: _World) -> Path:
    return world.worktree(f"{Path(world.top).name}-{_OTHER}")


def _the_branch_in_a_worktree(world: _World) -> Path:
    return world.worktree(_AWAY, "-b", f"ultracode/epic-{_OTHER}")


def _both(world: _World) -> Path:
    _the_folder_a_worktree(world)
    return _the_branch_in_a_worktree(world)


def _the_folder_beside_one_on_another_branch(world: _World) -> Path:
    world.worktree(_AWAY, "-b", f"sample/ultracode/epic-{_OTHER}")
    return _the_folder_a_worktree(world)


def _the_branch_and_a_folder_that_is_there(world: _World) -> Path:
    Path(f"{world.top}-{_OTHER}").mkdir()
    return _the_branch_in_a_worktree(world)


def _the_folder_a_link_to_a_worktree(world: _World) -> Path:
    folder = Path(f"{world.top}-{_OTHER}")
    folder.symlink_to(world.worktree(_AWAY))
    return folder


def _the_folder_and_the_branch_in_a_gone_worktree(world: _World) -> Path:
    shutil.rmtree(_the_branch_in_a_worktree(world))
    return _the_folder_a_worktree(world)


def _the_folder_and_the_branch_in_a_gone_locked_worktree(world: _World) -> Path:
    gone = _the_branch_in_a_worktree(world)
    world.git(world.repo, "worktree", "lock", str(gone))
    shutil.rmtree(gone)
    return _the_folder_a_worktree(world)


def _the_folder_and_another_gone_worktree(world: _World) -> Path:
    shutil.rmtree(world.worktree(_AWAY, "-b", "sample-branch"))
    return _the_folder_a_worktree(world)


# The commands the refusal gives beside the folder it names, where git lists the Epic's branch in a worktree that is gone: git
# would let no other checkout switch to it. One of another branch is in nobody's way.
_CLEARED = {
    "the-folder-is-a-worktree-and-the-branch-in-a-gone-one": ("git worktree prune",),
    "the-folder-is-a-worktree-and-the-branch-in-a-gone-locked-one": (f"git worktree unlock {{beside}}/{_AWAY}", "git worktree prune"),
}
# What is there for the second Epic, and the folder the refusal names.
_THERE = {
    "the-folder-is-a-worktree-and-the-branch-in-a-gone-one": _the_folder_and_the_branch_in_a_gone_worktree,
    "the-folder-is-a-worktree-and-the-branch-in-a-gone-locked-one": _the_folder_and_the_branch_in_a_gone_locked_worktree,
    "the-folder-is-a-worktree-beside-a-gone-one-on-another-branch": _the_folder_and_another_gone_worktree,
    "the-folder-is-a-worktree": _the_folder_a_worktree,
    "the-epics-branch-is-in-a-worktree": _the_branch_in_a_worktree,
    "the-folder-is-a-worktree-and-the-branch-in-another": _both,
    "the-folder-is-a-worktree-beside-one-on-another-branch": _the_folder_beside_one_on_another_branch,
    "the-branch-in-a-worktree-and-another-folder-in-the-way": _the_branch_and_a_folder_that_is_there,
    "the-folder-is-a-link-to-a-worktree": _the_folder_a_link_to_a_worktree,
}


@pytest.mark.parametrize("base", ["with-no-base", "with-a-base"])
@pytest.mark.parametrize("case", list(_THERE))
def test_names_the_folder_that_is_there(case, base, launch_repository, tmp_path):
    fixture = _named(launch_repository, "sample's checkout")
    world = _World(fixture, tmp_path)
    options = ("--base", "main") if base == "with-a-base" else ()
    with _open(world) as first, _open(world) as second:
        first.made(world.call())
        folder = _THERE[case](world)
        words = _refused(second.does(world.launch(*options)))
        commands = [command.format(beside=Path(world.top).parent) for command in _CLEARED.get(case, ())]
        assert _commands(words) == commands and "git clone" not in words and world.remote not in words
        assert f"{shlex.quote(str(folder))} is a checkout of this repository" in words and (_LISTED in words) == bool(commands)
        assert ("In a terminal, inside this checkout, run `git worktree" in words) == bool(commands)
        named = Path(f"{world.top}-{_OTHER}")
        assert (shlex.quote(str(named)) in words) == (folder == named), "the refusal names another folder too"
        assert f"start the Epic there{_THE_BASE.format('main') if options else ''}. Or use this folder once" in words
        _typed(world, commands)
        _launches_in(world, folder, *options)


def test_names_the_main_checkout_that_holds_the_branch(launch_repository, tmp_path):
    """The first run is in a linked worktree, and the main checkout is on the second Epic's branch: git checks no branch out
    twice, so no other folder is a way on."""
    world = _World(launch_repository, tmp_path, branch=False)
    world.git(world.repo, "switch", "-q", "-c", f"ultracode/epic-{_OTHER}")
    beside = world.worktree("sample-worktree")
    with _open(world, beside) as first, _open(world, beside) as second:
        first.made(world.call(cwd=beside))
        words = _refused(second.does(world.launch(cwd=beside)))
        assert _commands(words) == [] and f"{shlex.quote(world.top)} is a checkout of this repository" in words
        with _open(world) as third:
            [printed] = third.made(world.launch(session_id="third-sample-session"))
        assert printed["run"]["checkout"] == world.top and world.head(beside) == f"ultracode/epic-{_EPIC}"


def test_names_no_way_on_into_the_first_checkout_itself(launch_repository, tmp_path):
    """The operator has put the first checkout on the second Epic's branch, under the live run."""
    world = _World(launch_repository, tmp_path)
    with _open(world) as first, _open(world) as second:
        first.made(world.call())
        world.git(world.repo, "switch", "-q", "-c", f"ultracode/epic-{_OTHER}")
        words = _refused(second.does(world.launch()))
        assert words == _words(world, world.chain()[0], _command_way(f"{world.top}-{_OTHER}"))


@pytest.mark.parametrize("case", ["a-list-git-does-not-give", "no-git-to-ask"])
def test_goes_by_this_checkout_alone_where_git_lists_none(case, launch_repository, tmp_path):
    """A git that fails lists nothing, whatever it printed before. With no git to ask, no branch is found either, so the
    command holds what stands for the base."""
    listing = '_git_reads(top, "worktree", "list", "--porcelain")'
    asking = '        done = git_call(["git", *words], cwd=top,'
    failing = '_git_reads(top, "-c", "alias.sample=!git worktree list --porcelain; exit 3", "sample")'
    change = {
        "a-list-git-does-not-give": (listing, failing),
        "no-git-to-ask": (asking, f'        raise FileNotFoundError("git")\n{asking}'),
    }[case]
    world = _World(launch_repository, tmp_path, _kernel(tmp_path, change, script=_LIBRARY))
    with _open(world) as first, _open(world) as second:
        first.made(world.call())
        _the_branch_in_a_worktree(world)
        words = _refused(second.does(world.launch()))
        base, with_base = ("main", "") if case == "a-list-git-does-not-give" else (_NO_BASE_KNOWN, _THAT_BRANCH)
        assert words == _words(world, world.chain()[0], _command_way(f"{world.top}-{_OTHER}", base, with_base))


@pytest.mark.parametrize("case", ["beside-the-live-run", "with-the-epics-branch-there-already", "in-a-separate-clone"])
def test_a_base_that_names_no_commit_is_refused_first(case, launch_repository, tmp_path, monkeypatch):
    """The words would hold it in a command git refuses."""
    if case == "in-a-separate-clone":
        world, checkout = _hooks_in_the_worktree_alone(launch_repository, tmp_path, monkeypatch)
    else:
        world, checkout = _World(launch_repository, tmp_path), None
    if case == "with-the-epics-branch-there-already":
        world.git(world.repo, "branch", f"ultracode/epic-{_OTHER}")
    with _open(world, checkout) as first, _open(world, checkout) as second:
        first.made(world.call(cwd=checkout))
        before = world.files()
        words = _refused(second.does(world.launch("--base", "sample-nowhere", cwd=checkout)))
        assert words == f"--base sample-nowhere names no commit of this repository, so the Epic branch ultracode/epic-{_OTHER} cannot start there."
        assert _changed_files(before, world.files(), world) == []


# ---------------------------------------------------------------------------
# A separate clone
# ---------------------------------------------------------------------------


def _slots_folder(repo: Path) -> Path:
    """What `stand_in_claude.slots_folder` gives, also where the `.git` of `repo` is a file that names the git folder."""
    dot_git = repo / ".git"
    gitdir = dot_git if dot_git.is_dir() else Path(dot_git.read_text(encoding="utf-8").removeprefix("gitdir: ").strip())
    pin = json.loads((gitdir / "ucg" / "pin.json").read_text(encoding="utf-8"))
    return Path(pin["state_root"]) / "runs" / "handoff"


def _project_below_the_top(fixture, tmp_path: Path, monkeypatch) -> tuple[_World, Path]:
    for name in (".claude/skills", "_bmad"):
        shutil.copytree(fixture.repo / name, fixture.repo / _BELOW / name)
    (fixture.repo / _BELOW / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    _git_helper().commit(fixture.repo, "Sample project below the top")
    world = _World(fixture, tmp_path)
    # The segment a launch in the project below opens is the one that counts from then on.
    _append(world.state_root / "resolve" / "step-log.jsonl", _declaration(world.segment))
    done = fixture.run(project_root=fixture.repo / _BELOW)
    assert done.returncode == 0 and json.loads(done.stdout)["launch"]["reason"] == "boundary-re-pin", done.stderr
    world.segment = json.loads(done.stdout)["launch"]["segment"]
    return world, world.repo


def _declaration(segment: str) -> dict:
    return {"entry": "boundary-declaration", "written_at": "2026-01-01T00:00:01Z", "segment": segment}


def _separate_git_folder(fixture, tmp_path: Path, monkeypatch) -> tuple[_World, Path]:
    gitdir = tmp_path / "sample-git-folder"
    _git_helper().git(fixture.repo, "init", "-q", f"--separate-git-dir={gitdir}")
    assert (fixture.repo / ".git").is_file()
    monkeypatch.setattr(_stand_in(), "slots_folder", _slots_folder)
    world = _World(fixture, tmp_path)
    world.copies = gitdir / "ucg"
    world.chain_file, world.common = world.copies / "run-history.jsonl", gitdir
    return world, world.repo


def _hooks_in_the_worktree_alone(fixture, tmp_path: Path, monkeypatch) -> tuple[_World, Path]:
    world = _World(fixture, tmp_path, branch=False)
    beside = world.worktree("sample-worktree")
    (beside / _LOCAL_SETTINGS).parent.mkdir(exist_ok=True)
    (world.repo / _LOCAL_SETTINGS).rename(beside / _LOCAL_SETTINGS)
    return world, beside


# Each state in which a linked worktree is no way out: what makes it, and what the refusal says of it.
_NO_WORKTREE = {
    "the-project-below-the-top": (_project_below_the_top, "this project lies below the top of its checkout"),
    "the-git-folder-elsewhere": (_separate_git_folder, "this repository's git folder is not the `.git` of its main checkout"),
    "the-hooks-in-the-worktrees-own-file-alone": (_hooks_in_the_worktree_alone, "only this linked worktree holds UCG's hooks"),
}


def _section() -> str:
    """The documentation's section on a second Epic beside a live run."""
    text = _DOCS.read_text(encoding="utf-8")
    assert text.count(f"\n## {_SECTION}\n") == 1, f"{_DOCS} has no section {_SECTION}"
    return text.split(f"\n## {_SECTION}\n")[1].split("\n## ")[0]


def _clone_commands(**given: str) -> list[str]:
    """The commands the section gives for a clone, each placeholder replaced by what `given` holds for it."""
    [block] = [block for block in re.findall(r"```bash\n(.*?)```", _section(), re.DOTALL) if "git clone" in block]
    lines = [line for line in block.splitlines() if line.strip() and not line.startswith("#")]
    for name, value in given.items():
        assert f"<{name}>" in block, f"the commands name no <{name}>"
        lines = [line.replace(f"<{name}>", shlex.quote(value)) for line in lines]
    assert not re.search(r"<[a-z ]+>", " ".join(lines)), lines
    return lines


def _launched_in_a_clone(world: _World, checkout: Path, tmp_path: Path, *more: str) -> tuple[Path, dict]:
    """The clone made as the section says, on the machine's own git, with the commands `more` of the section typed after, each
    of the placeholders in them replaced; and what the launch of the second Epic prints there."""
    clone, remote = tmp_path / "sample-clone", str(tmp_path / world.remote)
    commands, printed = _clone_commands(**{"protected branch": "main", "this folder": str(checkout), "clone": str(clone), "address": remote}), []
    named = {"<clone>": shlex.quote(str(clone)), "<Epic branch>": f"ultracode/epic-{_OTHER}"}
    commands += [functools.reduce(lambda command, name: command.replace(name, named[name]), named, command) for command in more]
    for command in commands:
        done = subprocess.run(command, shell=True, cwd=tmp_path, env=world.env, capture_output=True, text=True, timeout=120)
        assert done.returncode == 0, (command, done.stderr)
        printed.append(done.stdout.strip())
    # The section has the operator read the address there, and point the clone at it.
    assert remote in printed and world.git(clone, "remote", "get-url", "origin").strip() == remote
    assert not (clone / _LOCAL_SETTINGS).exists() and world.git(clone, "symbolic-ref", "--short", "HEAD").strip() == "main"
    _git_helper().set_author(clone)
    calls = tmp_path / "sample-calls-of-the-clone"
    calls.mkdir()
    # Preflight launches a segment there and arms the clone's own hooks; the Epic launches through them.
    there = _Pinned(_on(world.fixture, clone), calls, branch=False)
    assert there.state_root != world.state_root and str(clone) in there.hook and world.top not in there.hook.replace(str(clone), "")
    with _open(there) as third:
        [printed] = third.made(there.call([_OTHER if word == _EPIC else word for word in there.words()]))
    assert printed["run"]["checkout"] == os.path.realpath(clone) and printed["epic_branch"]["name"] == f"ultracode/epic-{_OTHER}"
    return clone, printed


@pytest.mark.parametrize("case", ["with-its-branch-as-the-section-says", "seeded-with-no-branch-of-its-own"])
def test_a_clone_takes_the_commits_of_an_epic_already_begun(case, launch_repository, tmp_path, monkeypatch):
    world, checkout = _hooks_in_the_worktree_alone(launch_repository, tmp_path, monkeypatch)
    branch = f"ultracode/epic-{_OTHER}"
    begun = world.worktree(_AWAY, "-b", branch)
    world.git(begun, "commit", "-q", "--allow-empty", "-m", "Sample work of the second Epic")
    world.git(world.repo, "worktree", "remove", "--force", str(begun))
    [command] = re.findall(r"`(git -C <clone> branch <Epic branch> [^`]*)`", _section())
    clone, printed = _launched_in_a_clone(world, checkout, tmp_path, *([] if case.startswith("seeded-") else [command]))
    tips = [world.git(folder, "rev-parse", f"refs/heads/{name}").strip() for folder, name in ((world.repo, branch), (world.repo, "main"), (clone, branch))]
    assert tips[0] != tips[1] and tips[2] == printed["epic_branch"]["tip"] == tips[1 if case.startswith("seeded-") else 0]
    assert printed["epic_branch"]["created"] is case.startswith("seeded-")


@pytest.mark.parametrize("beside", ["with-nothing-beside-it", "with-the-epics-branch-in-a-worktree"])
@pytest.mark.parametrize("case", list(_NO_WORKTREE))
def test_names_a_clone_where_a_worktree_is_no_way_out(case, beside, launch_repository, tmp_path, monkeypatch):
    make, why = _NO_WORKTREE[case]
    world, checkout = make(launch_repository, tmp_path, monkeypatch)
    options = () if beside == "with-nothing-beside-it" else ("--base", "main")
    with _open(world, checkout) as first, _open(world, checkout) as second:
        first.made(world.call(cwd=checkout))
        if options:
            _the_branch_in_a_worktree(world)
        words = _refused(second.does(world.launch(*options, cwd=checkout)))
        assert why in words and "a separate clone" in words and f'"{_SECTION}"' in words and _SECTION_ADDRESS in words
        # No command and no remote's address.
        assert _commands(words) == [] and "git clone" not in words and "git remote" not in words and world.remote not in words
        assert f"start the Epic there{_THE_BASE.format('main') if options else ''}. Or use this folder once" in words
        assert _refused(second.does(world.launch(*options, cwd=checkout))) == words
        if options:
            return
        _launched_in_a_clone(world, checkout, tmp_path)
        assert world.head(checkout) == f"ultracode/epic-{_EPIC}" and len(world.chain()) == 1


# ---------------------------------------------------------------------------
# What refuses no launch
# ---------------------------------------------------------------------------


class _Beside(NamedTuple):
    """What a launch finds and is: its Epic, the checkout it is made in (the first one when None), whether the first
    session makes it, and the runs it closes as gone."""

    epic: str = _OTHER
    cwd: Path | None = None
    by_first: bool = False
    closes: int = 0


def _the_same_epic(world: _World, first: _Open) -> _Beside:
    first.made(world.call())
    return _Beside(epic=_EPIC)


def _in_a_linked_worktree(world: _World, first: _Open) -> _Beside:
    first.made(world.call())
    return _Beside(cwd=world.worktree("sample-worktree", "-b", "sample-branch"))


def _beside_a_run_in_a_linked_worktree(world: _World, first: _Open) -> _Beside:
    world.git(world.repo, "switch", "-q", "main")
    first.made(world.call(cwd=world.worktree("sample-worktree")))
    return _Beside()


def _the_same_process(world: _World, first: _Open) -> _Beside:
    first.made(world.call())
    return _Beside(by_first=True)


def _an_ended_run(world: _World, first: _Open) -> _Beside:
    first.made(world.call(), world.end())
    return _Beside()


def _a_gone_run(world: _World, first: _Open) -> _Beside:
    """Its story starts name no process, as the entries of an earlier build hold none."""
    first.made(world.call(), world.start_of(_FIRST))
    world.starts_retold(pid=..., start_time=...)
    first.leave()
    return _Beside(closes=1)


def _a_process_id_used_again(world: _World, first: _Open) -> _Beside:
    first.made(world.call())
    world.change(pid=os.getpid(), start_time=1)
    return _Beside(closes=1)


def _an_epic_closed_since(world: _World, first: _Open) -> _Beside:
    first.made(world.call())
    close = {"schema": 1, "entry": "epic-close", "epic": _EPIC, "written_at": "2999-01-01T00:00:00Z"}
    log = world.state_root / "logs" / "epic-close.jsonl"
    log.parent.mkdir(exist_ok=True)
    log.write_text(json.dumps(close) + "\n", encoding="utf-8")
    return _Beside()


def _an_earlier_launch_of_a_process(world: _World, first: _Open) -> _Beside:
    """The process launched a second run and ended that one: its first launch entry is open still."""
    first.made(world.call(), world.launch(epic=_THIRD_EPIC, session_id="sample-session"), world.end())
    launches = [entry["epic"] for entry in world.chain() if entry["entry"] == "run-launch"]
    assert launches == [_EPIC, _THIRD_EPIC] and len(_ended(world)) == 1
    return _Beside()


def _an_earlier_launch_of_a_process_that_started_a_story(world: _World, first: _Open) -> _Beside:
    """The same, once the first run started a story there: the second launch came after that start."""
    first.made(world.call(), world.start_of(_FIRST))
    world.starts_retold(written_at="2026-01-01T00:00:00Z")
    first.made(world.launch(epic=_THIRD_EPIC, session_id="sample-session"), world.end())
    assert [entry["pid"] for entry in world.chain() if entry["entry"] == "run-launch"] == [first.pid] * 2
    return _Beside()


def _ended(world: _World) -> list[str]:
    return [entry["run_id"] for entry in world.chain() if entry["entry"] == "run-end"]


_NEVER = "        if False:\n"
# Each launch that goes through, and the line of the library that lets it, without which it is refused.
_GOES_THROUGH = {
    "for-the-same-epic": (_the_same_epic, "        if named == epic:\n", _NEVER),
    "in-a-linked-worktree": (_in_a_linked_worktree, "        if checkout is not None and checkout != Path(top):\n", _NEVER),
    "beside-a-run-in-a-linked-worktree": (
        _beside_a_run_in_a_linked_worktree,
        "        if checkout is not None and checkout != Path(top):\n",
        _NEVER,
    ),
    "by-the-same-process": (
        _the_same_process,
        "    if claude is not None and process == (claude.pid, claude.start_time):\n",
        "    if False:\n",
    ),
    "beside-a-run-that-has-ended": (_an_ended_run, '        if launch.get("run_id") in ended:\n', _NEVER),
    "beside-a-run-whose-process-is-gone": (_a_gone_run, "        if running is False:\n", _NEVER),
    "beside-a-process-id-used-again": (
        _a_process_id_used_again,
        "    return None if type(start_time) is not int else entry.start_time == start_time\n",
        "    return None if type(start_time) is not int else True\n",
    ),
    "beside-a-run-whose-epic-was-closed-since": (
        _an_epic_closed_since,
        "        if known and _written_at(launch) is not None and _epic_closed(common_dir, launch):\n",
        _NEVER,
    ),
    "beside-an-earlier-launch-of-a-process": (_an_earlier_launch_of_a_process, "    if not starts:\n        return None\n", "    if not starts:\n        return process\n"),
    "beside-an-earlier-launch-of-a-process-that-started-a-story": (
        _an_earlier_launch_of_a_process_that_started_a_story,
        "    return None if after else process\n",
        "    return process\n",
    ),
}


def _state(case: str, launch_repository, tmp_path: Path, *change: str, script: str = _LIBRARY) -> tuple:
    """The repository of `case`, its kernel with `change`, a text of its `script` and what stands in its place, where one is
    given; and what makes the state of the case."""
    scripts = _kernel(tmp_path, change, script=script) if change else _SCRIPTS
    return _World(launch_repository, tmp_path, scripts), _GOES_THROUGH[case][0]


@pytest.mark.parametrize("case", [*_GOES_THROUGH, *(f"seeded-{case}" for case in _GOES_THROUGH)])
def test_not_refused(case, launch_repository, tmp_path):
    kind = case.removeprefix("seeded-")
    world, make = _state(kind, launch_repository, tmp_path, *(() if case == kind else _GOES_THROUGH[kind][1:]))
    with _open(world) as first, _open(world) as second:
        beside = make(world, first)
        open_before = len(_ended(world))
        call = world.launch(epic=beside.epic, cwd=beside.cwd)
        if beside.by_first:
            call = world.launch(epic=beside.epic, cwd=beside.cwd, session_id="sample-session")
        head, held = world.head(), len(world.chain())
        done = (first if beside.by_first else second).does(call)
        if case.startswith("seeded-"):
            assert (done.returncode, done.stdout) == (1, "") and "is being run in this checkout" in done.stderr, done.stderr
            assert len(world.chain()) == held and world.head() == head
            return
        assert (done.returncode, done.stderr) == (0, ""), done.stderr
        printed = json.loads(done.stdout)
        assert world.head(beside.cwd) == printed["epic_branch"]["name"] == f"ultracode/epic-{beside.epic}"
        assert [end["reason"] for end in printed["closed"]] == ["session-gone"] * beside.closes
        assert len(_ended(world)) == open_before + beside.closes


# ---------------------------------------------------------------------------
# What cannot be told
# ---------------------------------------------------------------------------

_NO_PROCESS, _NO_EPIC, _NO_CHECKOUT = "whether its process still runs", "its Epic", "its checkout"
# Each reading that decides nothing: what the launch entry holds, what the run's story start holds, and what the line names.
_UNDECIDED = {
    "a-pid-that-is-no-process-id": ({"pid": 0}, None, (_NO_PROCESS,)),
    "a-start-time-that-is-no-number": ({"start_time": "sample-time"}, None, (_NO_PROCESS,)),
    "a-process-table-that-does-not-read-for-the-pid": ({}, None, (_NO_PROCESS,)),
    "an-entry-with-no-epic": ({"epic": None}, None, (_NO_EPIC,)),
    "an-entry-with-an-empty-epic": ({"epic": ""}, None, (_NO_EPIC,)),
    "an-entry-whose-epic-is-no-text": ({"epic": 61}, None, (_NO_EPIC,)),
    "an-entry-with-no-checkout": ({"checkout": None}, None, (_NO_CHECKOUT,)),
    "an-entry-whose-checkout-is-no-absolute-path": ({"checkout": "sample-place"}, None, (_NO_CHECKOUT,)),
    "an-entry-that-names-none-of-the-three": ({"pid": None, "epic": None, "checkout": None}, None, (_NO_PROCESS, _NO_EPIC, _NO_CHECKOUT)),
    "a-story-start-whose-pid-is-no-process-id": ({}, {"pid": 0}, (_NO_PROCESS,)),
    "a-story-start-whose-start-time-is-no-number": ({}, {"start_time": None}, (_NO_PROCESS,)),
    "a-story-start-whose-process-the-table-does-not-read": ({}, {}, (_NO_PROCESS,)),
}
# A process table that does not read for the pid the environment names.
_READS_ALL = "    return _process_reader()(pid)\n"
_READS_NOT_ONE = f"""\
    if str(pid) == os.environ.get("SAMPLE_UNREAD_PID"):
        raise ProcessTableError("sample")
{_READS_ALL}"""


def _undecided(case: str, launch_repository, tmp_path: Path) -> tuple:
    """The repository of `case`, whose kernel cannot read one process where the case says so, and what makes its state."""
    launch, start, _ = _UNDECIDED[case]
    unread = "table" in case
    world = _World(launch_repository, tmp_path, _kernel(tmp_path, (_READS_ALL, _READS_NOT_ONE), script=_LIBRARY) if unread else _SCRIPTS)

    def make(first: _Open, resumed: _Open) -> dict:
        """The run, live, whose records hold what the case says; its launch entry."""
        first.made(world.call())
        if start is not None:  # its session goes on in another process, which starts a story
            resumed.made(world.start_of(_FIRST))
            world.starts_retold(**start)
        if launch:
            world.change(**launch)
        if unread:
            world.env["SAMPLE_UNREAD_PID"] = str((first if start is None else resumed).pid)
        [run] = world.chain()
        return run

    return world, make


def _names_it_once(stderr: str, run: dict, untold: tuple[str, ...]) -> None:
    """The check that `stderr` holds one line, which names `run` and what of it cannot be told."""
    [line] = stderr.splitlines()
    assert run["run_id"] in line and "stops nothing" in line and "\u2014" not in line, line
    assert [words for words in (_NO_PROCESS, _NO_EPIC, _NO_CHECKOUT) if words in line] == list(untold), line


@pytest.mark.parametrize("case", list(_UNDECIDED))
def test_undecided_reading_goes_on(case, launch_repository, tmp_path):
    world, make = _undecided(case, launch_repository, tmp_path)
    with _open(world) as first, _open(world) as resumed:
        run = make(first, resumed)
        with _open(world) as third:
            done = third.does(world.launch())
        assert done.returncode == 0, done.stderr
        _names_it_once(done.stderr, run, _UNDECIDED[case][2])
        assert json.loads(done.stdout)["closed"] == [] and _ended(world) == [] and world.head() == f"ultracode/epic-{_OTHER}"


@pytest.mark.parametrize("case", ["two-runs-that-name-no-process", "a-run-of-no-epic-where-an-epic-was-closed"])
def test_names_each_run_it_cannot_judge(case, launch_repository, tmp_path):
    """Two runs that name no process are not runs of one process, and no Epic-close record closes a run that names no Epic."""
    world = _World(launch_repository, tmp_path)
    with _open(world) as first, _open(world) as second, _open(world) as third:
        if case == "two-runs-that-name-no-process":
            first.made(world.call())
            second.made(world.call(session_id="second-sample-session"))
            world.change(pid=None, start_time=None)
        else:
            _an_epic_closed_since(world, first)
            entries = [{name: value for name, value in entry.items() if name != "epic"} for entry in world.chain()]
            world.chain_file.write_text("".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8")
        held = [entry["run_id"] for entry in world.chain()]
        done = third.does(world.launch())
        assert done.returncode == 0, done.stderr
        lines, untold = done.stderr.splitlines(), _NO_PROCESS if case == "two-runs-that-name-no-process" else _NO_EPIC
        assert [run in line and untold in line for run, line in zip(held, lines, strict=True)] == [True] * len(held), done.stderr


_READS_THE_CHAIN = '                "writes both"\n            )\n        chain = launch_steps.read_log(chain_file, _CHAIN_SCHEMA)\n'
_NAMES_EACH_RUN = f"{_READS_THE_CHAIN}        print(*(entry.get('run_id') for entry in chain), file=sys.stderr)\n"


@pytest.mark.parametrize("case", ["another-epic-refused", "a-base-that-names-nothing", "seeded-a-base-that-names-nothing"])
def test_a_refused_launch_names_no_undecided_run(case, launch_repository, tmp_path):
    """The refusal stands alone: a run that cannot be judged is named by a launch that goes on."""
    seeded, options = case.startswith("seeded-"), () if case == "another-epic-refused" else ("--base", "sample-nowhere")
    scripts = _kernel(tmp_path, (_READS_THE_CHAIN, _NAMES_EACH_RUN), script=_SCRIPT) if seeded else _SCRIPTS
    world = _World(launch_repository, tmp_path, scripts)
    with _open(world) as first, _open(world) as second:
        first.made(world.call())
        world.change(pid=0)
        if not options:
            second.made(world.call(session_id="second-sample-session"))
        undecided = world.chain()[0]
        with _open(world) as third:
            before = world.files()
            done = third.does(world.launch(*options))
        assert (done.returncode, done.stdout) == (1, "") and _changed_files(before, world.files(), world) == []
        assert (done.stderr.count("\n") == 1 and undecided["run_id"] not in done.stderr) is not seeded, done.stderr
        assert ("sample-nowhere" if options else "is being run in this checkout") in done.stderr


def test_names_the_latest_launched_of_several_live_runs(launch_repository, tmp_path):
    world = _World(launch_repository, tmp_path)
    with _open(world) as first, _open(world) as second, _open(world) as third:
        first.made(world.call())
        second.made(world.call(session_id="second-sample-session"))
        latest = world.chain()[-1]
        assert latest["pid"] == second.pid
        assert _refused(third.does(world.launch())) == _words(world, latest, _command_way(f"{world.top}-{_OTHER}"))


def _a_run_that_cannot_be_judged(world: _World, first: _Open) -> _Beside:
    first.made(world.call())
    world.change(pid=0)
    return _Beside()


# Each state in which the launch goes through beside a run.
_PASSED_OVER = {**{name: state[0] for name, state in _GOES_THROUGH.items()}, "beside-a-run-that-cannot-be-judged": _a_run_that_cannot_be_judged}


@pytest.mark.parametrize("side", ["launched-before-it", "launched-after-it"])
@pytest.mark.parametrize("case", list(_PASSED_OVER))
def test_a_run_passed_over_hides_no_other(case, side, launch_repository, tmp_path):
    """Beside such a run and a live one of a third Epic in the checkout, the live one refuses the launch, on either side of
    the other in the chain."""
    world = _World(launch_repository, tmp_path)
    with _open(world) as first, _open(world) as second:
        beside = _PASSED_OVER[case](world, first)
        held = world.chain()
        own = {"run_id": f"epic-{_THIRD_EPIC}-20260101T000000Z", "session_id": "third-sample-session", "epic": _THIRD_EPIC}
        live = {**held[0], **own, "checkout": os.path.realpath(beside.cwd or world.repo), **_live_process()}
        chain = [live, *held] if side == "launched-before-it" else [*held, live]
        world.chain_file.write_text("".join(json.dumps(entry) + "\n" for entry in chain), encoding="utf-8")
        session = "sample-session" if beside.by_first else _OTHER_SESSION
        done = (first if beside.by_first else second).does(world.launch(epic=beside.epic, cwd=beside.cwd, session_id=session))
        assert (done.returncode, done.stdout, done.stderr.count("\n")) == (1, "", 1), done.stderr
        assert f"Epic {_THIRD_EPIC} is being run in this checkout" in done.stderr and f"run {live['run_id']})" in done.stderr
        assert world.chain() == chain


# Entries of a launch whose own time does not read: no Epic-close record is known to come after such a launch.
_NO_TIMES = {"no-time": None, "a-time-that-does-not-read": "sample-time", "a-time-of-no-zone": "2026-01-01T00:00:00"}


@pytest.mark.parametrize("case", list(_NO_TIMES))
def test_a_launch_of_no_time_is_closed_by_no_record(case, launch_repository, tmp_path):
    world = _World(launch_repository, tmp_path)
    with _open(world) as first, _open(world) as second:
        _an_epic_closed_since(world, first)
        world.change(written_at=_NO_TIMES[case])
        assert f"(process {first.pid}, run " in _refused(second.does(world.launch()))


# ---------------------------------------------------------------------------
# Lost, changed and unreadable records
# ---------------------------------------------------------------------------

# What becomes of the live run's own record: None where it is gone, else what it holds then.
_RECORDS = {
    "a-missing-record": lambda record: None,
    "a-record-that-does-not-read": lambda record: "{",
    "a-record-of-another-epic": lambda record: json.dumps({**record, "epic": _OTHER}),
    "a-record-of-another-checkout": lambda record: json.dumps({**record, "checkout": "/sample/checkout"}),
    "a-record-of-another-process": lambda record: json.dumps({**record, "pid": 2**31 - 1}),
    "a-record-of-another-start-time": lambda record: json.dumps({**record, "start_time": 1}),
    "a-record-of-another-session": lambda record: json.dumps({**record, "session_id": _OTHER_SESSION}),
    "a-record-of-another-time": lambda record: json.dumps({**record, "written_at": "2026-01-01T00:00:00Z"}),
}


def _a_folder_there(tip: Path) -> None:
    tip.unlink()
    tip.mkdir()


# What becomes of the tip record.
_TIP_RECORDS = {
    "a-tip-record-with-a-damaged-line": lambda tip: tip.write_text("sample\n" + tip.read_text(encoding="utf-8"), encoding="utf-8"),
    "a-folder-in-the-place-of-the-tip-record": _a_folder_there,
    "a-tip-record-a-newer-release-wrote": lambda tip: _append(tip, {"schema": 99, "entry": "sample-entry"}),
}


@pytest.mark.parametrize("case", [*_RECORDS, *_TIP_RECORDS])
def test_lost_record_still_refuses(case, launch_repository, tmp_path):
    world = _World(launch_repository, tmp_path)
    with _open(world) as first, _open(world) as second:
        first.made(world.call())
        [run] = world.chain()
        if case in _RECORDS:
            [(name, record)] = world.records().items()
            content = _RECORDS[case](record)
            (world.runs / name).write_text(content, encoding="utf-8") if content is not None else (world.runs / name).unlink()
        else:
            # The latest story start names a process that is gone: only the launch entry tells of one that runs.
            with _open(world) as resumed:
                resumed.made(world.start_of(_FIRST))
            _TIP_RECORDS[case](world.tip_file())
        problems, done = _refusal_problems(world, second, world.launch())
        assert problems == []
        assert _refused(done) == _words(world, run, _command_way(f"{world.top}-{_OTHER}"), pid=first.pid)


# ---------------------------------------------------------------------------
# A run whose session was resumed in another process
# ---------------------------------------------------------------------------

# A process table that tells of no process whether it is gone.
_TELLS_OF_NONE_GONE = """\
    found = _process_reader()(pid)
    if found is None:
        raise ProcessTableError("sample")
    return found
"""


def _launches_and_ends_one_of_the_same_epic(world: _World, resumed: _Open) -> None:
    own = {"session_id": "second-sample-session"}
    resumed.made(world.call(**own), world.end(**own))


def _launches_and_ends_one_elsewhere(world: _World, resumed: _Open) -> None:
    where, own = _launches_one_elsewhere(world, resumed), {"session_id": "second-sample-session"}
    resumed.made(world.end(cwd=where, **own))


def _launches_one_elsewhere(world: _World, resumed: _Open) -> Path:
    where = world.worktree("sample-worktree")
    resumed.made(world.launch(epic=_THIRD_EPIC, cwd=where, session_id="second-sample-session"))
    return where


# What the process the session is resumed in did before: it launched another run, by another session, after the first one.
_LAUNCHED_BEFORE = {
    "in-a-process-that-launched-the-same-epic-and-ended-it": _launches_and_ends_one_of_the_same_epic,
    "in-a-process-that-launched-one-elsewhere-and-ended-it": _launches_and_ends_one_elsewhere,
    "in-a-process-that-launched-one-elsewhere": _launches_one_elsewhere,
}


@pytest.mark.parametrize(
    "case",
    ["another-epic", "the-same-epic", "after-a-declared-segment-launch", *_LAUNCHED_BEFORE, "before-its-story-start", "seeded-before-its-story-start"],
)
def test_resumed_run_is_live(case, launch_repository, tmp_path):
    scripts = _kernel(tmp_path, (_READS_ALL, _TELLS_OF_NONE_GONE), script=_LIBRARY) if case.startswith("seeded-") else _SCRIPTS
    world = _World(launch_repository, tmp_path, scripts)
    with _open(world) as first, _open(world) as resumed, _open(world) as third:
        first.made(world.call())
        [run] = world.chain()
        if case in _LAUNCHED_BEFORE:
            _LAUNCHED_BEFORE[case](world, resumed)
        ended = _ended(world)
        if not case.endswith("before-its-story-start"):
            # The session keeps its id: `claude --resume` in a new process.
            resumed.made(world.start_of(_FIRST))
        first.leave()
        gone = [{"run_id": run["run_id"], "reason": "session-gone"}]
        if case.endswith("before-its-story-start"):
            # Until then nothing says that the run goes on: it reads as gone, and is closed.
            done = third.does(world.launch())
            closed = done.returncode == 0 and json.loads(done.stdout)["closed"] == gone and world.head() == f"ultracode/epic-{_OTHER}"
            assert closed is not case.startswith("seeded-"), done.stderr
            return
        if case == "after-a-declared-segment-launch":
            _append(world.state_root / "resolve" / "step-log.jsonl", _declaration(world.segment))
            done = world.fixture.run(script=world.script.with_name("preflight_check.py"), kernel_form=True)
            assert done.returncode == 0 and json.loads(done.stdout)["launch"]["reason"] == "boundary-re-pin", done.stderr
            assert run["run_id"] not in done.stderr and _run_ends(world.chain()) == []
        problems, done = _refusal_problems(world, third, world.launch())
        assert problems == []
        assert _refused(done) == _words(world, run, _command_way(f"{world.top}-{_OTHER}"), pid=resumed.pid)
        # A launch for the same Epic goes through beside it, and closes nothing.
        [printed] = third.made(world.launch(epic=_EPIC))
        assert printed["closed"] == [] and _ended(world) == ended
        if case == "another-epic":
            # The process the session was resumed in is the run's own: its launch of the next Epic is refused by no run of its own.
            third.made(world.end(session_id=_OTHER_SESSION))
            [printed] = resumed.made(world.launch(epic=_OTHER, session_id="sample-session"))
            assert printed["closed"] == [] and printed["epic_branch"]["name"] == f"ultracode/epic-{_OTHER}"


_HIDDEN = (
    "A tip record that is lost does, for a run whose session you resumed: only the story starts in that record name the session's new "
    "process, so UCG judges the run by the process that launched it, which is gone, and a launch of another Epic closes the run as ended."
)


@pytest.mark.parametrize("case", ["while-it-is-lost", "after-a-ruling", "after-a-ruling-and-a-story-start"])
def test_a_lost_tip_record_hides_a_resumed_run(case, launch_repository, tmp_path):
    assert _DOCS.read_text(encoding="utf-8").count(_HIDDEN) == 1
    world = _World(launch_repository, tmp_path)
    # A launch makes no branch while the record is lost, and switches to one that is there.
    world.git(world.repo, "branch", f"ultracode/epic-{_OTHER}", "main")
    with _open(world) as first, _open(world) as resumed, _open(world) as third:
        first.made(world.call())
        [run] = world.chain()
        resumed.made(world.start_of(_FIRST))
        first.leave()
        world.tip_file().write_text("sample\n" + world.tip_file().read_text(encoding="utf-8"), encoding="utf-8")
        if case != "while-it-is-lost":
            asked = third.does(_write(world, "Sample words.\n", kind="tip-ruling", session_id=_OTHER_SESSION))
            lines = [line for line in asked.stderr.splitlines() if line.startswith("accept: ")]
            assert asked.returncode == 2 and lines, asked.stderr
            third.made(_write(world, "\n".join([*lines, "Sample words.\n"]), kind="tip-ruling", session_id=_OTHER_SESSION))
        if case == "after-a-ruling-and-a-story-start":
            resumed.made(world.start_of(_SECOND))
            problems, done = _refusal_problems(world, third, world.launch())
            assert problems == [] and f"(process {resumed.pid}, run {run['run_id']})" in done.stderr, done.stderr
            return
        [printed] = third.made(world.launch())
        assert printed["closed"] == [{"run_id": run["run_id"], "reason": "session-gone"}] and resumed.process.poll() is None
        assert world.head() == f"ultracode/epic-{_OTHER}"


# The time of the run's story start and that of a later launch of the same process, and whether that process went on to
# the launched run.
_STARTED = "2026-01-01T00:00:01Z"
_LAUNCHED_AT = {
    "a-launch-after-it": (_STARTED, "2026-01-01T00:00:02Z", True),
    "a-launch-in-its-second": (_STARTED, _STARTED, False),
    "a-launch-before-it": (_STARTED, "2026-01-01T00:00:00Z", False),
    "a-launch-of-no-time": (_STARTED, None, False),
    "a-start-of-no-time": (None, "2026-01-01T00:00:02Z", False),
    "a-run-that-started-no-story": (..., "2026-01-01T00:00:00Z", True),
}


@pytest.mark.parametrize("case", list(_LAUNCHED_AT))
def test_a_launch_takes_a_process_on_once_it_comes_after_the_story_start(case, launch_repository, tmp_path):
    started, launched, went_on = _LAUNCHED_AT[case]
    world = _World(launch_repository, tmp_path)
    run = {"run_id": f"epic-{_EPIC}-20260101T000000Z", "segment": world.segment, **_LAUNCH}
    if started is not ...:
        _tip_of(world, [{**_START, "written_at": started}], run["run_id"])
    judged = _LAUNCH if started is ... else _START
    other = {"run_id": f"epic-{_THIRD_EPIC}-20260101T000000Z", "written_at": launched}
    asks = functools.partial(_records().process_of_another, world.common, run)
    process = (judged["pid"], judged["start_time"])
    assert asks([{**other, **judged}], None) == (None if went_on else process)
    # A launch of another process takes nothing on, and the process that asks is no other one.
    assert asks([{**other, **_LATER_START}], None) == process
    assert asks([], types.SimpleNamespace(**judged)) is None


@pytest.mark.parametrize("case", ["closed-by-a-launch", "seeded-closed-by-a-launch"])
def test_a_closed_run_starts_no_story(case, launch_repository, tmp_path):
    """Its session goes on in another process after a launch closed the run as gone: the start says so and records nothing,
    and once that session launched again its stories go on in the new run."""
    scripts = _kernel(tmp_path, ("    if run_closed is not None:\n", "    if False:\n"), script="preflight_check.py") if case.startswith("seeded-") else _SCRIPTS
    world = _World(launch_repository, tmp_path, scripts)
    with _open(world) as first, _open(world) as resumed, _open(world) as third:
        first.made(world.call())
        [run] = world.chain()
        first.leave()
        [printed] = third.made(world.launch())
        assert printed["closed"] == [{"run_id": run["run_id"], "reason": "session-gone"}]
        third.made(world.end(session_id=_OTHER_SESSION))
        world.git(world.repo, "switch", "-q", f"ultracode/epic-{_EPIC}")
        tip, chain = world.tip_file().read_bytes(), world.chain()
        done = resumed.does(world.start_of(_FIRST))
        [manifest] = _printed(done.stdout)
        if case.startswith("seeded-"):
            assert manifest["armed"] and world.tip_file().read_bytes() != tip
            return
        [line] = done.stderr.splitlines()
        assert manifest["armed"] is False and manifest["reasons"] == [line]
        assert f"the run {run['run_id']} of this session was closed by a later launch" in line and f"the story {_FIRST} is not started" in line
        again = shlex.join([world.start, *_KERNEL_FLAGS, str(world.script), "--epic", _EPIC, "--profile", "light", "--mode", "attended"])
        assert f"`{again}`" in line and "\u2014" not in line
        assert (world.tip_file().read_bytes(), world.chain()) == (tip, chain)
        # The way out: the session launches again, and starts the story in the run that opens.
        [opened, started] = resumed.made(world.call(), world.start_of(_FIRST))
        assert started["armed"] and started["reasons"] == []
        entry = json.loads(world.tip_file().read_text(encoding="utf-8").splitlines()[-1])
        assert (entry["entry"], entry["run_id"], entry["pid"]) == ("story-start", opened["run"]["run_id"], resumed.pid) and entry["run_id"] != run["run_id"]


_LAUNCH, _START, _LATER_START = {"pid": 11, "start_time": 12}, {"pid": 21, "start_time": 22}, {"pid": 31, "start_time": 32}
_NAMES_NONE, _OLDER = {"pid": None, "start_time": None}, {}
_LATER_SEGMENT = "seg-29980101T000000Z"


def _a_pipe_there(tip: Path) -> None:
    tip.unlink()
    os.mkfifo(tip)


# The processes the story starts of a run name, in order, and the one it is judged by.
_JUDGED = {
    "no-story-start": ([], _LAUNCH),
    "one-story-start": ([_START], _START),
    "the-latest-of-two": ([_START, _LATER_START], _LATER_START),
    "a-later-start-that-names-none": ([_START, _NAMES_NONE], _START),
    "a-later-start-of-an-earlier-build": ([_START, _OLDER], _START),
    "starts-that-name-none": ([_NAMES_NONE, _OLDER], _LAUNCH),
    "a-pid-with-no-start-time": ([{"pid": 21}], {"pid": 21, "start_time": None}),
}


def _tip_of(world: _World, starts: list[dict], run_id: str, segment: str | None = None) -> Path:
    """Story-start entries of the run `run_id`, one for each of `starts`, at the end of a segment's tip record."""
    path = world.tip_file().with_name(f"{segment or world.segment}.jsonl")
    for held in starts:
        _append(path, {"entry": "story-start", "segment": segment or world.segment, "run_id": run_id, "story": _FIRST, **held})
    return path


_OTHER_ENTRIES = ("a-start-in-a-later-segment", "a-start-of-another-run", "an-entry-of-another-kind")
_UNREAD_ENTRIES = (
    "a-pipe-in-the-place-of-the-tip-record",
    "a-file-in-the-place-of-the-tip-records-folder",
    "an-entry-with-no-segment",
    "an-entry-with-no-run-id",
)


@pytest.mark.parametrize("case", [*_JUDGED, *_OTHER_ENTRIES, *_TIP_RECORDS, *_UNREAD_ENTRIES])
def test_which_process_judges_a_run(case, launch_repository, tmp_path):
    world = _World(launch_repository, tmp_path)
    launch = {"run_id": "epic-61-20260101T000000Z", "segment": world.segment, **_LAUNCH}
    starts, judged = _JUDGED.get(case, ([_START], _LAUNCH))
    path = _tip_of(world, starts, launch["run_id"])
    if case == "a-start-in-a-later-segment":
        _tip_of(world, [_LATER_START], launch["run_id"], _LATER_SEGMENT)
        judged = _LATER_START
    elif case == "a-start-of-another-run":
        _tip_of(world, [_LATER_START], "epic-61-20260101T000001Z")
        judged = _START
    elif case == "an-entry-of-another-kind":
        _append(path, {"entry": "closing", "run_id": launch["run_id"], **_LATER_START})
        judged = _START
    elif case == "a-pipe-in-the-place-of-the-tip-record":
        _a_pipe_there(path)
    elif case == "a-file-in-the-place-of-the-tip-records-folder":
        # The system refuses to list it, which no reader of a record turns into a refusal of its own.
        shutil.rmtree(path.parent)
        path.parent.write_text("")
    elif case in _TIP_RECORDS:
        _TIP_RECORDS[case](path)
    elif case in ("an-entry-with-no-segment", "an-entry-with-no-run-id"):
        del launch["segment" if case.endswith("segment") else "run_id"]
    with summary_records.within(60):
        assert _records().latest_process(world.common, launch) == (judged["pid"], judged["start_time"])


_GONE_PROCESS, _UNTOLD_PROCESS = {"pid": 2**31 - 1, "start_time": 1}, {"pid": 0, "start_time": 1}
_ENDERS = ("a-launch", "a-declared-segment-launch")
# What a run is judged by, the launch entry's process, the story start's (None for a start that names none), whether the
# tip record reads, and which of the two that end runs ends it.
_ENDED_BY = {
    "the-launch-entry-gone": (_GONE_PROCESS, None, True, "a-launch"),
    "the-launch-entry-live": ("live", None, True, None),
    "the-launch-entry-untold": (_UNTOLD_PROCESS, None, True, "a-declared-segment-launch"),
    "a-story-start-gone": ("live", _GONE_PROCESS, True, "a-launch"),
    "a-story-start-live": (_GONE_PROCESS, "live", True, None),
    "a-story-start-live-beside-an-untold-launch": (_UNTOLD_PROCESS, "live", True, None),
    "a-story-start-untold": (_GONE_PROCESS, _UNTOLD_PROCESS, True, "a-declared-segment-launch"),
    "none-that-reads-beside-a-gone-launch": (_GONE_PROCESS, "live", False, "a-launch"),
    "none-that-reads-beside-a-live-launch": ("live", _GONE_PROCESS, False, None),
    "none-that-reads-beside-an-untold-launch": (_UNTOLD_PROCESS, "live", False, "a-declared-segment-launch"),
}


@pytest.mark.parametrize("ender", _ENDERS)
@pytest.mark.parametrize("case", list(_ENDED_BY))
def test_which_process_ends_a_run(case, ender, launch_repository, tmp_path):
    launch, start, reads, ends = _ENDED_BY[case]
    world = _World(launch_repository, tmp_path)
    world.launched(world.call(), world.start_of(_SECOND))
    [run] = world.chain()
    assert {"pid", "start_time"} <= world.created()[-1].keys(), "the start names no process"
    world.change(**(_live_process() if launch == "live" else launch))
    world.starts_retold(**(_NAMES_NONE if start is None else _live_process() if start == "live" else start))
    if not reads:
        world.tip_file().write_text("sample\n" + world.tip_file().read_text(encoding="utf-8"), encoding="utf-8")
    if ender == "a-launch":
        world.launched(world.launch(epic=_EPIC))
    else:
        _append(world.state_root / "resolve" / "step-log.jsonl", _declaration(world.segment))
        done = world.fixture.run(script=world.script.with_name("preflight_check.py"), kernel_form=True)
        assert done.returncode == 0 and json.loads(done.stdout)["launch"]["reason"] == "boundary-re-pin", done.stderr
    assert _run_ends(world.chain()) == ([(run["run_id"], "session-gone")] if ends == ender else [])


def test_a_resumed_process_that_launches_ends_its_own_lost_run(launch_repository, tmp_path):
    """The process that launches now is compared with the run's latest one: a run whose record is lost, and which that process
    took over, is closed by its launch, though the process that launched the run lives on. While the record stands, it is not."""
    world = _World(launch_repository, tmp_path)
    with _open(world) as first, _open(world) as resumed:
        first.made(world.call())
        [run] = world.chain()
        again = world.launch(epic=_EPIC, session_id="sample-session")
        assert resumed.made(world.start_of(_FIRST), again)[-1]["closed"] == []
        (world.runs / f"{run['run_id']}.json").unlink()
        [printed] = resumed.made(again)
        assert printed["closed"] == [{"run_id": run["run_id"], "reason": "record-lost"}]
