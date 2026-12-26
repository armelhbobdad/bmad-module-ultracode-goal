#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the check of `preflight_check.py --assert-armed` on the branch tips, which every story start of a pinned
repository runs: a branch that moved with nothing to explain it is a RED, and one integrity incident in the tip record.

`assets/seeded/tip-moves.json` holds four such moves.

- `test_seeded_moves_red`: each of them a RED of its own at the next start, and
  its incidents in the entry. `test_seeded_moves_twin`: with every move taken as
  explained each passes. `test_red_names_tip_ruling`: the way out the RED names,
  which `test_tip_ruling.py` takes.
- `test_epic_fast_forward_passes`: the moves of an Epic branch that are no RED.
  Its cases whose id starts with `seeded` run the same check on a kernel that
  explains none of them, or takes the first sight of a branch for a move.
- `test_red_until_ruling`, `test_one_incident_per_move` and
  `test_what_makes_two_incidents_one`: the RED stays at each later start, and one
  move is one incident, however often it is told.
- `test_move_before_first_story_start_red`: a move between the segment's launch
  and its first start.
- `test_each_other_move` and `test_an_epic_branch_that_is_protected_too`: the moves
  the seeded file does not hold.
- `test_protected_fast_forward_to_host_passes` and `test_protected_non_ff_red`: a
  protected branch, or the remote's copy of it, that went forward to what the code
  host has, and the moves the host does not explain. The cases of the second whose
  id starts with `seeded` run its check on a kernel that explains every move, or
  asks the host at each start. `test_code_host_read.py` holds the rest on the host.
- What is read and recorded, under a heading of its own: the refs the segment's
  launch and a story start read, the remote whose copies they are, the one reading
  that serves the check and the entry, and the branches that are not judged.
- What cannot be told, the same way: a git that fails, two commits it cannot
  compare, a tip record or rulings that do not read, and fields of another shape.
- The rest of a start: the place of the reasons, a RED of another check beside a
  move, a call that records nothing, a repository with no pin, and a whole run that
  moves its own branch.

Each story start is a call of a stand-in session through the guard the launch
armed, and each move is made with git. The helpers for both stand above the tests,
and the tests of the ruling and those of a repository with no remote use them too:

- `_Moved` is the repository: the launched one of `launched_run.py`, with a bare
  repository beside it as its remote where a name is given, the moves of a
  branch, the starts, and the segment's tip record with the sha256 of each of its
  lines. `_made` makes the move of one row of the seeded file.
- `_incident`, `_reason`, `_check`, `_quiet` and `_is_red` say what a start holds
  and prints: the check, its reasons, and the REDs and the tips of its entry,
  each in full and in words of their own, not through the kernel's code.
- `_LOST` holds each way the segment's tip record is lost, `_damaged` does one of them, `_is_lost` says what a start
  prints then, and `_left_as_it_is` lists what is on disk, so that a call that writes nothing is seen to.
- `_git_in_place`, `_failing_git` and `_git_again` put another program in the place of
  the git the launch recorded, one that fails at one subcommand among them.
  `_logging_git` puts one there that logs the words of each call, and
  `_asked_the_host` gives the calls of that log that ask about the code host.
- `_kernel` is a copy of the scripts with lines of it changed, and `_module` the
  live `preflight_check.py`.

What this check adds to the kernel, and the seeded file, are read inside the tests
alone. Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from launched_run import _FIRST, _KERNEL_FLAGS, _SCRIPTS, _SECOND, _THIRD, _copy_of_scripts, _git_helper, _Pinned, _printed, _records
from test_git_call import _with_a_forged_parent
from test_pin_check import _ESCALATE_FIRST, _Seen
from test_rearm import _eight_x_command

_CHECK, _KIND = "branch_tips", "unexplained-tip-move"
_EPIC_BRANCH = "ultracode/epic-61"
_EPIC_REF, _MAIN = f"refs/heads/{_EPIC_BRANCH}", "refs/heads/main"
_THERE_MAIN = "refs/remotes/origin/main"

# Why a move is not explained, as the incident says it, the merge commit's own id left out.
_GONE = "it is gone"
_EPIC_GONE = "it is gone, and UCG has recorded no close of its Epic since: a deletion does not stop a run, Ctrl-C does"
_MADE_AGAIN = "it was deleted and created again, and UCG has recorded no close of its Epic since: a deletion does not stop a run, Ctrl-C does"
_APPEARED = "it is there now, where the last commit on record is none"
_REWRITTEN = "the commit it is at now does not hold the one it stood at, as after a rewrite or a reset"
_MERGED = "it gained the merge commit {}, and an Epic branch moves by plain commits alone"
_NO_REMOTE = "it went forward, and the launch of the segment recorded no remote whose code host could explain that"


def _host_lacks(there: str, branch: str = "main", remote: str = "origin") -> str:
    """The same of a protected branch that went forward to a commit that the one of the code host, at `there`, does not hold."""
    return f"it went forward to a commit that the code host's branch {branch} does not hold: the remote {remote} has it at {there}"


# The rows of `assets/seeded/tip-moves.json` by name, written here so that each is a case of its own on a tree without it.
_ROWS = (
    "push-to-self-of-a-protected-branch",
    "rewritten-epic-branch",
    "merge-commit-on-the-epic-branch",
    "rewritten-remote-tracking-protected-branch-with-the-local-one-forwarded-onto-it",
)


def _row(name: str) -> dict:
    """The row `name` of the seeded file, which holds those of `_ROWS` and no other."""
    path = _SCRIPTS.parent / "assets" / "seeded" / "tip-moves.json"
    assert path.is_file(), f"no {path}"
    rows = {row["row"]: row for row in json.loads(path.read_text(encoding="utf-8"))["moves"]}
    assert tuple(rows) == _ROWS, list(rows)
    return rows[name]


# The scripts a story start judges the branches by.
_DETECTOR = ("preflight_check.py", "lib/branch_tips.py")


def _kernel(tmp_path: Path, *changes: tuple[str, str], script: str | None = None) -> Path:
    """The scripts folder of a copy of the kernel with each of `changes`, a text and what stands in its place, made in its
    `script`, or where none is named in the one of _DETECTOR that holds the text."""
    scripts = _copy_of_scripts(tmp_path / f"sample-kernel-{len(list(tmp_path.glob('sample-kernel-*')))}")
    for old, new in changes:
        sources = [scripts / name for name in (_DETECTOR if script is None else (script,))]
        held = {source: source.read_text(encoding="utf-8").count(old) for source in sources}
        assert sum(held.values()) == 1, f"{[source.name for source in sources]} hold {old!r} {list(held.values())} times, not once"
        [source] = [source for source, count in held.items() if count]
        source.write_text(source.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
    return scripts


def _module():
    """The live `preflight_check.py`, loaded as a module."""
    _records()
    spec = importlib.util.spec_from_file_location("ucg_preflight_beside_a_moved_branch", _SCRIPTS / "preflight_check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _Moved(_Pinned):
    """A pinned repository on its Epic branch. With `remote`, a bare repository beside it is its remote of that name, which
    holds `main` as it stood; with `ahead`, one commit of another clone more there, which was fetched, while the local
    `main` stands behind it. `before` is called on the repository right before the launch."""

    def __init__(self, fixture, tmp_path: Path, scripts: Path = _SCRIPTS, *, remote: str | None = None, ahead: bool = False, before=None, **options):
        self.repo, self.hub, self.remote = fixture.repo, tmp_path / "sample-hub.git", remote
        self.elsewhere_clone, self.git_config = tmp_path / "sample-clone", fixture.home / ".gitconfig"
        if remote is not None:
            helper = _git_helper()
            helper.git(tmp_path, "init", "-q", "--bare", "-b", "main", str(self.hub))
            self.git("remote", "add", remote, str(self.hub))
            self.git("push", "-q", remote, "main")
            helper.git(tmp_path, "clone", "-q", str(self.hub), str(self.elsewhere_clone))
            helper.set_author(self.elsewhere_clone)
        if ahead:
            self.pushed_by_another("Sample work of another clone")
            self.fetch()
        if before is not None:
            before(self)
        super().__init__(fixture, tmp_path, scripts, **options)

    # The moves.

    def git(self, *args: str) -> str:
        """A git of the operator's: it reads the file of their configuration in the home folder of a session, which a git of
        the kernel's reads too, where a test wrote one."""
        extra = {"GIT_CONFIG_GLOBAL": str(self.git_config)} if self.git_config.exists() else None
        return _git_helper().git(self.repo, *args, extra=extra).strip()

    def there(self, branch: str = "main") -> str | None:
        """The commit the remote has `branch` at; None where it has no such branch."""
        return _git_helper().run(self.hub, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}").stdout.strip() or None

    def at(self, ref: str) -> str | None:
        """The commit `ref`, a full name, points at; None where there is no such ref."""
        done = _git_helper().run(self.repo, "rev-parse", "--verify", "--quiet", ref)
        return done.stdout.strip() or None

    def commit(self, words: str = "Sample work") -> str:
        """A plain commit on the branch checked out; its id."""
        self.git("commit", "-q", "--allow-empty", "-m", words)
        return self.at("HEAD")

    def commit_on(self, *parents: str, words: str = "Sample work") -> str:
        """A commit on `parents` that no branch holds yet, with the files of the one checked out; its id."""
        return self.git("commit-tree", "HEAD^{tree}", *(word for parent in parents for word in ("-p", parent)), "-m", words)

    def forward(self, branch: str = "main") -> tuple[str, str]:
        """`branch`, not checked out, one plain commit further; where it stood, and where it stands."""
        old = self.at(f"refs/heads/{branch}")
        new = self.commit_on(old)
        self.git("branch", "-f", branch, new)
        return old, new

    def rewrite(self, branch: str = "main") -> tuple[str, str]:
        """`branch`, not checked out, at a commit that does not hold the one it stood at, with the same files; both."""
        old = self.at(f"refs/heads/{branch}")
        new = self.commit_on(words=f"Sample history written again after {old}")
        self.git("branch", "-f", branch, new)
        return old, new

    def merge(self, onto: str = "Sample side work") -> str:
        """A merge commit on the branch checked out, of a branch with a commit of its own; its id."""
        side = self.commit_on("HEAD", words=onto)
        self.git("merge", "-q", "--no-ff", "-m", "Sample merge", side)
        return self.at("HEAD")

    def pushed_by_another(self, words: str, *, rewrite: bool = False, branch: str = "main") -> str:
        """Another clone pushes `branch` one plain commit further, or, with `rewrite`, one commit past its first commit in
        the place of all that followed; its id."""
        git, clone = _git_helper().git, self.elsewhere_clone
        git(clone, "checkout", "-q", "-B", branch)
        if rewrite:
            git(clone, "reset", "-q", "--hard", git(clone, "rev-list", "--max-parents=0", "HEAD").strip())
        git(clone, "commit", "-q", "--allow-empty", "-m", words)
        git(clone, "push", "-q", "--force", "origin", branch)
        return git(clone, "rev-parse", "HEAD").strip()

    def fetch(self, *options: str) -> None:
        self.git("fetch", "-q", *options, self.remote)

    def put_back_there(self, commit: str, branch: str = "main") -> None:
        """`branch` of the remote at `commit`, which it had before and the last fetch says nothing of. It is moved in the
        remote itself: from git 2.56 on, a push to the path of a configured remote moves the remote-tracking ref too."""
        _git_helper().git(self.hub, "update-ref", f"refs/heads/{branch}", commit)
        assert self.there(branch) == commit != self.at(f"refs/remotes/{self.remote}/{branch}")

    # The starts, and what they leave.

    def story_here(self, number: int = 1) -> str:
        """The story `number` of the Epic whose branch is checked out, by the number the branch's name ends in, and of the
        Epic of _FIRST where it ends in none."""
        epic = re.search(r"\d+$", self.git("branch", "--show-current")) or re.match(r"\d+", _FIRST)
        return f"{epic[0]}-{number}-sample-story"

    def words_of(self, *more: str, story: str | None = "") -> list[str]:
        """The words of a story start of `story`, of story_here where it is empty, and of none for None."""
        story = self.story_here() if story == "" else story
        named = ["--project-root", str(self.repo), "--impl-artifacts", "{project-root}/_bmad-output/implementation-artifacts"]
        asked = ["--assert-armed", *(() if story is None else ("--story", story)), *more]
        return [str(self.script.with_name("preflight_check.py")), *named, *asked]

    def story_start(self, *more: str, story: str | None = "", **changed) -> _Seen:
        """A start of `story`, as words_of takes it, in a session of its own, with the options `more`."""
        done = self.session(self.call(self.words_of(*more, story=story), **changed)).done
        assert "Traceback" not in done.stderr, done.stderr
        return _Seen(done.returncode, json.loads(done.stdout) if done.stdout else None, done.stderr)

    @property
    def tip_file(self) -> Path:
        return self.state_root / "tip" / f"{self.segment}.jsonl"

    @property
    def rulings_file(self) -> Path:
        return self.state_root / "tip" / "rulings.jsonl"

    @property
    def step_log(self) -> Path:
        return self.state_root / "resolve" / "step-log.jsonl"

    def entries(self) -> list[dict]:
        """Every entry of the segment's tip record, the one its launch wrote first."""
        return [json.loads(line) for line in self.tip_file.read_text(encoding="utf-8").splitlines()]

    def starts(self) -> list[dict]:
        return [entry for entry in self.entries() if entry["entry"] == "story-start"]

    def sha256(self, at: int = -1, path: Path | None = None) -> str:
        """The sha256 of the line `at` of the tip record, or of the log at `path`."""
        return hashlib.sha256((path or self.tip_file).read_bytes().splitlines(keepends=True)[at]).hexdigest()

    def edit(self, change, at: int = 0) -> None:
        """The entry `at` of the tip record as `change` leaves it, written as the kernel writes one."""
        entries = self.entries()
        change(entries[at])
        self.tip_file.write_text("".join(_line(entry) for entry in entries), encoding="utf-8")


def _line(entry: dict) -> str:
    """The line the kernel writes of `entry`."""
    _records()
    from lib import record_io

    return record_io.encode_line(entry).decode("utf-8")


# ---------------------------------------------------------------------------
# Another git
# ---------------------------------------------------------------------------

# A git that ends in {code} where it is asked for {word}, and else does as it is asked.
_FAILS_AT = """\
#!/bin/sh
for word in "$@"; do
  if [ "$word" = {word} ]; then
    exit {code}
  fi
done
exec '{git}' "$@"
"""


def _git_in_place(pinned: _Moved, text: str) -> None:
    """A program in the place of the git the launch recorded."""
    path = pinned.fixture.bin / "git"
    path.unlink()
    path.write_text(text.replace("{git}", _git_helper().git_path()), encoding="utf-8")
    path.chmod(0o755)


def _git_again(pinned: _Moved) -> None:
    path = pinned.fixture.bin / "git"
    path.unlink()
    os.symlink(_git_helper().git_path(), path)


def _failing_git(pinned: _Moved, word: str, code: int) -> None:
    _git_in_place(pinned, _FAILS_AT.replace("{word}", word).replace("{code}", str(code)))


# A git that does as it is asked and logs the words of each call, each between brackets, one call to a line.
_LOGS_EACH_WORD = """\
#!/bin/sh
{ printf '[%s]' "$@"; echo; } >> '{log}'
exec '{git}' "$@"
"""
# What a read of the kernel's has git start with, before its own words.
_READ = "[-c][core.hooksPath=/dev/null][-c][core.fsmonitor=false][-c][core.commitGraph=false]"


def _logging_git(pinned: _Moved) -> Path:
    """The git the launch recorded logs its calls from here on; the log, which is empty."""
    log = pinned.fixture.home.parent / "sample-calls-of-git"
    log.write_bytes(b"")
    _git_in_place(pinned, _LOGS_EACH_WORD.replace("{log}", str(log)))
    return log


def _asked_the_host(log: Path) -> list[str]:
    """The calls of `git ls-remote` in `log`, in order, which is emptied; each as it was made, the words a read starts with
    left out. The log holds the calls of a start: it asks for the branches each time."""
    calls = log.read_text(encoding="utf-8").splitlines()
    log.write_bytes(b"")
    assert any("[for-each-ref]" in call for call in calls), calls
    return [call.removeprefix(_READ) for call in calls if "ls-remote" in call]


# The two calls a start makes of the host of the remote `origin`, in their order.
_BOTH_CALLS = ["[ls-remote][--get-url][origin]", "[ls-remote][--upload-pack=git-upload-pack][origin]"]


# ---------------------------------------------------------------------------
# What a start says of a move
# ---------------------------------------------------------------------------


def _branch_of(ref: str) -> tuple[str, str | None]:
    """The plain name of the branch the full name `ref` is of, and its remote, None for a local one. A remote's name holds
    no slash here."""
    kind, _, rest = ref.removeprefix("refs/").partition("/")
    remote, _, branch = rest.partition("/")
    return (rest, None) if kind == "heads" else (branch, remote)


def _incident(ref: str, old: str | None, new: str | None, sha256: str | None, why: str) -> dict:
    """The incident of `ref` that moved from `old`, which the entry or the ruling of the line `sha256` gave, to `new`."""
    return {"kind": _KIND, "branch": _branch_of(ref)[0], "ref": ref, "from": old, "to": new, "from_sha256": sha256, "why": why}


# What the reason says beside the ruling of a remote's copy that is gone.
_WITH_ITS_REMOTE = (
    "Where the remote was renamed or removed, each of its copies is an incident of its own, and beside that ruling re-pin at a "
    "story boundary, through the pin break in `/ucg-resolve` (a segment takes one pin break), which records the remote there is now. "
)


def _reason(incident: dict) -> str:
    branch, remote = _branch_of(incident["ref"])
    named = f"the branch {branch}" + ("" if remote is None else f" of the remote {remote}")
    old, new = (incident[key] or "none" for key in ("from", "to"))
    copies = "" if remote is None or incident["to"] is not None else _WITH_ITS_REMOTE
    return (
        f"{_KIND}: {named}, {incident['ref']}, moved from {old} to {new}: {incident['why']}. It counts as one integrity incident "
        "of the segment, and stays counted. Way out: a tip ruling in `/ucg-resolve`, by which the operator accepts the commit "
        f"the latest story start found there, and no later move, then make the same call again. {copies}{_ESCALATE_FIRST}"
    )


def _reason_untold(*lines: str) -> str:
    return (
        f"{_KIND}: whether a branch moved with nothing to explain it cannot be told: {'; '.join(lines)}. Then make the same call "
        f"again. {_ESCALATE_FIRST}"
    )


def _checked(seen: _Seen) -> dict:
    assert _CHECK in seen.out["checks"], "the manifest holds no check of the branch tips"
    return seen.out["checks"][_CHECK]


def _told(seen: _Seen) -> list[str]:
    """The reasons of the check of the branch tips."""
    return [reason for reason in seen.out["reasons"] if reason.startswith(f"{_KIND}: ")]


def _check(
    tips: dict | None, *found: dict, unread: tuple = (), code_host: tuple = (), ok: bool | None = None, asked: bool = True
) -> dict:
    """The whole check."""
    ok = not found and not unread and not code_host if ok is None else ok
    told = {"unread": list(unread), "code_host": list(code_host)}
    return {"kind": _KIND, "asked": asked, "tips": tips, "found": list(found), **told, "ok": ok}


def _tips_now(pinned: _Moved, *more: str) -> dict[str, str | None]:
    """The tips a start reads now, by the key each has: the Epic branch the launch named, the two branches protected by
    default and `more`, and with a remote its own ref of each."""
    names = [_EPIC_BRANCH, "main", "master", *more]
    tips = {name: pinned.at(f"refs/heads/{name}") for name in names}
    if pinned.remote is not None:
        tips.update({f"refs/remotes/{pinned.remote}/{name}": pinned.at(f"refs/remotes/{pinned.remote}/{name}") for name in names})
    return tips


def _tips_kept(pinned: _Moved, tips: dict, moved: tuple[str, ...] = (), prefix: str = "ultracode/epic-") -> dict[str, str | None]:
    """The part of `tips`, the tips the latest start read, that its entry holds: those of the two branches protected by
    default and of the branch of its story's own Epic, under `prefix`, and of the one checked out where its story names no
    Epic; and of another Epic's, each ref in `moved`, by its full name, whose move this start is the first to tell of."""
    number = re.match(r"\d+", pinned.starts()[-1]["story"])
    names = {"main", "master", pinned.on()[0] if number is None else f"{prefix}{number[0]}"}
    kept = {*names, *(f"refs/remotes/{pinned.remote}/{name}" for name in names), *(ref.removeprefix("refs/heads/") for ref in moved)}
    return {key: tip for key, tip in tips.items() if key in kept}


def _quiet(seen: _Seen, pinned: _Moved, *more: str, prefix: str = "ultracode/epic-") -> None:
    """The check that the start `seen` is armed, with no RED and no reason, and recorded the tips as they stand."""
    assert (seen.code, seen.out["armed"], seen.out["reasons"], seen.failing) == (0, True, [], []), seen.out["reasons"]
    tips = _tips_now(pinned, *more)
    assert _checked(seen) == _check(tips)
    assert (pinned.starts()[-1]["reds"], pinned.starts()[-1]["tips"]) == ([], _tips_kept(pinned, tips, prefix=prefix))
    assert seen.err == "", seen.err


def _is_red(
    seen: _Seen, pinned: _Moved, *incidents: dict, more: tuple[str, ...] = (), moved: tuple[str, ...] = (), recorded: bool = True
) -> None:
    """The check that the start `seen` is RED for `incidents`, told in that order, and for nothing else, and, unless it
    records nothing, that its entry holds one RED for each and its part of the tips the check read, `moved` as _tips_kept
    takes it."""
    tips = _tips_now(pinned, *more)
    assert _checked(seen) == _check(tips, *incidents)
    assert (seen.code, seen.out["armed"], seen.failing) == (1, False, [_CHECK]), seen.out["reasons"]
    assert seen.out["reasons"] == [_reason(incident) for incident in incidents]
    assert seen.err == "", seen.err
    if recorded:
        entry = pinned.starts()[-1]
        assert entry["reds"] == [{"check": _CHECK, "inputs": incident} for incident in incidents]
        assert entry["tips"] == _tips_kept(pinned, tips, moved)


# ---------------------------------------------------------------------------
# What a start says of a tip record that is lost
# ---------------------------------------------------------------------------

_LOST_CHECK, _LOST_KIND = "tip_record", "lost-tip-record"
_NOT_JUDGED = "no branch was judged, since the tip record of the segment is lost, as the check `tip_record` tells"
_BY_A_RULING = (
    "a tip ruling in `/ucg-resolve`, by which the operator accepts the commits the branches stand at now and which writes that "
    "record anew, then make the same call again. Where UCG's guard refuses that step in this session, answer it from a new "
    "Claude Code session"
)
_BY_THE_LAUNCH_DUE = (
    "the launch of that segment did not complete, so there is nothing to rule on: run preflight_check.py with the run's own "
    "options: the segment launch that is due writes a new pin, and opens a tip record of its own, then make the same call again"
)
_NO_ENTRY = b"no entry\n"
_NOT_WHOLE = "line {} is not a whole entry, and no cut-line entry right after it names it"
_NO_OPENING = "it does not open with a `segment-open` entry as a segment launch writes one"


def _as_lines(change):
    """What leaves the lines of a file as `change` gives them."""
    return lambda path: path.write_bytes(b"".join(change(path.read_bytes().splitlines(keepends=True))))


# Each pipe a case put in the place of a file.
_PIPES: list[Path] = []


def _pipe(path: Path) -> None:
    os.mkfifo(path)
    _PIPES.append(path)


@pytest.fixture(autouse=True)
def _no_script_waits_at_a_pipe():
    """A script that opens such a pipe to read it waits there for good, also once its case failed and the session it ran in
    was stopped. So each pipe gets a writer for a moment and is taken away, which ends that read, and with it the script."""
    try:
        yield
    finally:
        while _PIPES:
            path = _PIPES.pop()
            if path.is_fifo():
                writer = os.open(path, os.O_RDWR | os.O_NONBLOCK)
                path.unlink()
                os.close(writer)


def _in_its_place(make):
    """What puts another thing where the file stood."""

    def put(path: Path) -> None:
        path.unlink()
        make(path)

    return put


# Each way a tip record of two entries or more is lost: what is done to it, and why it is, in the words of the kernel.
_LOST = {
    "gone": (Path.unlink, "it is gone"),
    "its-folder-gone": (lambda path: shutil.rmtree(path.parent), "it is gone"),
    "empty": (lambda path: path.write_bytes(b""), "it holds no entry"),
    "a-line-that-is-no-entry-first": (_as_lines(lambda lines: [_NO_ENTRY, *lines]), _NOT_WHOLE.format(1)),
    "a-line-that-is-no-entry-in-the-middle": (_as_lines(lambda lines: [lines[0], _NO_ENTRY, *lines[1:]]), _NOT_WHOLE.format(2)),
    "closed-to-reads": (lambda path: path.chmod(0), "it cannot be read (Permission denied)"),
    "a-pipe-in-its-place": (_in_its_place(_pipe), "it is no regular file"),
    "a-folder-in-its-place": (_in_its_place(Path.mkdir), "it is no regular file"),
    "a-link-to-nothing-in-its-place": (_in_its_place(lambda path: path.symlink_to(path.with_name("sample-gone"))), "it links to nothing"),
    "the-opening-entry-gone": (_as_lines(lambda lines: lines[1:]), _NO_OPENING),
    "another-entry-before-the-opening-one": (_as_lines(lambda lines: [lines[1], *lines]), _NO_OPENING),
}


def _damaged(pinned: _Moved, way: str) -> str:
    """The segment's tip record lost in the way `way` of _LOST; why it is."""
    damage, why = _LOST[way]
    if way == "closed-to-reads" and os.geteuid() == 0:
        pytest.skip("the superuser reads it all the same")
    damage(pinned.tip_file)
    return why


def _lost_reason(path: Path, why: str, way_out: str = _BY_A_RULING) -> str:
    if way_out == _BY_A_RULING and why.startswith("it cannot be read"):
        way_out += ". Or make it readable and writable for this account again, then make the same call again"
    return (
        f"{_LOST_KIND}: the tip record of the segment, {path}, is lost: {why}. What the branches did since the launch of the "
        f"segment, and which story starts that record held, is not known. Way out: {way_out}. {_ESCALATE_FIRST}"
    )


def _record_check(seen: _Seen) -> dict:
    assert _LOST_CHECK in seen.out["checks"], "the manifest holds no check of the tip record"
    return seen.out["checks"][_LOST_CHECK]


def _record_read(pinned: _Moved) -> dict:
    """The check of a tip record that is not lost."""
    return {"kind": _LOST_KIND, "record": str(pinned.tip_file), "unread": None, "ok": True}


def _without_notes(text: str) -> list[str]:
    """The lines of a call's stderr, those left out that say of a log what an append left cut off in it."""
    return [line for line in text.splitlines() if not line.startswith("note: ")]


def _is_lost(seen: _Seen, pinned: _Moved, why: str, *, route: str | None = "story-boundary", way_out: str = _BY_A_RULING) -> None:
    """The check that the call `seen` is RED for the tip record that is lost, for the reason `why`, and for nothing else, on
    the route the story's artifacts give, None for a call that names no story."""
    assert _record_check(seen) == {"kind": _LOST_KIND, "record": str(pinned.tip_file), "unread": why, "ok": False}
    assert _checked(seen) == _check(None, unread=(_NOT_JUDGED,), ok=True)
    assert (seen.code, seen.out["armed"], seen.failing) == (1, False, [_LOST_CHECK]), seen.out["reasons"]
    assert seen.out["reasons"] == [_lost_reason(pinned.tip_file, why, way_out)]
    assert (seen.out["checks"]["story"]["route"] if "story" in seen.out["checks"] else None) == route
    assert _without_notes(seen.err) == [], seen.err


def _left_as_it_is(pinned: _Moved) -> dict[str, tuple]:
    """Every file, folder, pipe and link of the repository and under the base of its state root: its kind and its rights, and
    what it holds, or its size and time where this account cannot read it. What the guard makes for its slots is left out."""
    of_the_slots, found = {str(pinned.runs), str(pinned.slots), f"{pinned.slots}.lock"}, {}
    for path in (path for root in (pinned.repo, pinned.fixture.state_base) for path in root.rglob("*")):
        held = path.lstat()
        what: object = None
        if stat.S_ISLNK(held.st_mode):
            what = os.readlink(path)
        elif stat.S_ISREG(held.st_mode):
            what = path.read_bytes() if os.access(path, os.R_OK) else (held.st_size, held.st_mtime_ns)
        if str(path) not in of_the_slots:
            found[str(path)] = (held.st_mode, what)
    return found


# ---------------------------------------------------------------------------
# The seeded moves
# ---------------------------------------------------------------------------


def _seeded(name: str, fixture, tmp_path: Path, scripts: Path = _SCRIPTS) -> _Moved:
    """The repository the row `name` is made in, after a first story start that finds nothing: one with a remote, whose
    `main` is ahead of the local one where the row has it rewritten there."""
    return _Moved(fixture, tmp_path, scripts, remote="origin", ahead=_row(name)["how"] == "fetch-of-a-rewrite")


def _made(pinned: _Moved, name: str) -> list[dict]:
    """The move of the row `name`, made after the latest story start; the incidents the next start has to find."""
    row, sha256 = _row(name), pinned.sha256()
    refs = {"local": f"refs/heads/{'main' if row['branch'] == 'protected' else _EPIC_BRANCH}", "remote-tracking": _THERE_MAIN}
    before = {ref: pinned.at(ref) for ref in refs.values()}
    whys = {}
    if row["how"] == "push-to-self":
        pinned.git("push", "-q", ".", f"HEAD:{_MAIN}")
        whys["local"] = _host_lacks(before[_MAIN])
    elif row["how"] == "amend":
        pinned.git("commit", "-q", "--amend", "--allow-empty", "-m", "Sample work, written again")
        whys["local"] = _REWRITTEN
    elif row["how"] == "merge":
        whys["local"] = _MERGED.format(pinned.merge())
    elif row["how"] == "fetch-of-a-rewrite":
        pinned.pushed_by_another("Sample work, written again", rewrite=True)
        pinned.fetch()
        # Git itself refuses any move of the local branch that is no fast-forward. The code host explains this one: it has
        # the branch where the local one is now.
        pinned.git("fetch", "-q", ".", f"{_THERE_MAIN}:{_MAIN}")
        whys["remote-tracking"] = _REWRITTEN
    assert [which for which, ref in refs.items() if pinned.at(ref) != before[ref]] == row["moved"] and set(whys) <= set(row["moved"])
    return [_incident(refs[which], before[refs[which]], pinned.at(refs[which]), sha256, why) for which, why in whys.items()]


def _ruling(*accepted: tuple[str, str | None], words: str = "Sample words of the operator.\n") -> str:
    """The answer that accepts each ref at the commit beside it."""
    return "".join(f"accept: {ref} {commit or 'none'}\n" for ref, commit in accepted) + words


_THERE_EPIC = f"refs/remotes/origin/{_EPIC_BRANCH}"
# The function that judges a step, and what a twin holds in its place.
_JUDGE = "def _why_unexplained("
_EVERY_MOVE_EXPLAINED = (_JUDGE, "def _why_unexplained(*_given):\n    return None\n\n\ndef _the_shipped_judge(")
_NO_MOVE_EXPLAINED = (_JUDGE, f"def _why_unexplained(*_given):\n    return {_REWRITTEN!r}\n\n\ndef _the_shipped_judge(")


# ---------------------------------------------------------------------------
# The four seeded moves
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("name", _ROWS)
def test_seeded_moves_red(name, launch_repository, tmp_path):
    pinned = _seeded(name, launch_repository, tmp_path)
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    incidents = _made(pinned, name)
    seen = pinned.story_start(story=_SECOND)
    _is_red(seen, pinned, *incidents)
    # What the RED names, apart from the words the helpers spell a whole reason with.
    for incident, said in zip(incidents, _told(seen), strict=True):
        assert incident["from"] != incident["to"] and len(incident["from"]) == len(incident["to"]) == 40
        assert all(word in said for word in (incident["branch"], incident["ref"], incident["from"], incident["to"])), said


@pytest.mark.parametrize("name", _ROWS)
def test_seeded_moves_twin(name, launch_repository, tmp_path):
    pinned = _seeded(name, launch_repository, tmp_path, _kernel(tmp_path, _EVERY_MOVE_EXPLAINED))
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    incidents = _made(pinned, name)
    seen = pinned.story_start(story=_SECOND)
    # The move passes, and what the test of the row asks for fails.
    _quiet(seen, pinned)
    with pytest.raises(AssertionError):
        _is_red(seen, pinned, *incidents)


@pytest.mark.parametrize("name", _ROWS)
def test_red_names_tip_ruling(name, launch_repository, tmp_path):
    pinned = _seeded(name, launch_repository, tmp_path)
    pinned.commit()
    pinned.story_start()
    incidents = _made(pinned, name)
    said = _told(pinned.story_start())
    assert len(said) == len(incidents) > 0, said
    for reason in said:
        assert "Way out: a tip ruling in `/ucg-resolve`, " in reason and reason.endswith(_ESCALATE_FIRST), reason
        assert "It counts as one integrity incident of the segment, and stays counted." in reason, reason


# ---------------------------------------------------------------------------
# The moves of an Epic branch that are no RED
# ---------------------------------------------------------------------------


def _one_commit(pinned: _Moved) -> None:
    pinned.commit("Sample first")


def _several_commits(pinned: _Moved) -> None:
    for words in ("Sample first", "Sample second", "Sample third"):
        pinned.commit(words)


def _pushed_to_the_remote(pinned: _Moved) -> None:
    pinned.commit("Sample first")
    pinned.git("push", "-q", "origin", _EPIC_BRANCH)


# Each fast-forward of the Epic branch, made between two starts.
_FORWARDS = {"one-commit": _one_commit, "several-commits": _several_commits, "pushed-to-the-remote": _pushed_to_the_remote}
_FIRST_SEEN = "an-epic-branch-first-seen-at-the-third-start"
_OF_ANOTHER_EPIC = "ultracode/epic-62"
# Each kernel on which a case of the test fails: the lines it is changed in, and the case.
_FIRST_SIGHT_IS_A_MOVE = ("if not ref.protected and not held.given:", "if False:")
_BROKEN = {
    "seeded-no-move-of-an-epic-branch-explained": (_NO_MOVE_EXPLAINED, "several-commits"),
    "seeded-the-first-sight-of-an-epic-branch-taken-for-a-move": (_FIRST_SIGHT_IS_A_MOVE, "pushed-to-the-remote"),
}


def _no_red_of(pinned: _Moved, case: str) -> None:
    """The check of the test: the Epic branch moves as `case` says, and each start is armed, records no RED and records the
    Epic branch where it stands. It names nothing the check of the tips adds to a start."""

    def sound(story: str, branch: str) -> str:
        done = pinned.session(pinned.call(pinned.words_of(story=story))).done
        entry, tip = pinned.starts()[-1], pinned.at(f"refs/heads/{branch}")
        assert (done.returncode, entry["story"], entry["reds"], entry["tips"][branch]) == (0, story, [], tip), done.stdout
        return tip

    first = sound(_FIRST, _EPIC_BRANCH)
    if case != _FIRST_SEEN:
        _FORWARDS[case](pinned)
        assert sound(_FIRST, _EPIC_BRANCH) != first
        _FORWARDS[case](pinned)
        assert sound(_SECOND, _EPIC_BRANCH) != first
        return
    pinned.commit("Sample first")
    assert sound(_SECOND, _EPIC_BRANCH) != first
    later = "ultracode/epic-62"
    pinned.git("checkout", "-q", "-b", later, "main")
    pinned.commit("Sample work of the later Epic")
    assert all(later not in entry["tips"] for entry in pinned.starts())
    found = sound("62-1-sample-story", later)
    pinned.commit("Sample second of the later Epic")
    assert sound("62-2-sample-story", later) != found


@pytest.mark.parametrize("case", [*_FORWARDS, _FIRST_SEEN, *_BROKEN])
def test_epic_fast_forward_passes(case, launch_repository, tmp_path):
    if case in _BROKEN:
        change, case = _BROKEN[case]
        pinned = _Moved(launch_repository, tmp_path, _kernel(tmp_path, change), remote="origin")
        with pytest.raises(AssertionError):
            _no_red_of(pinned, case)
        assert [red["check"] for red in pinned.starts()[-1]["reds"]] == [_CHECK]
        return
    _no_red_of(_Moved(launch_repository, tmp_path, remote="origin"), case)


# ---------------------------------------------------------------------------
# A RED until a ruling, and one incident for each move
# ---------------------------------------------------------------------------


def _stands(pinned: _Moved, *incidents: dict, more: tuple[str, ...] = ()) -> None:
    """The check that three more starts, one of another story, and the calls between them that record nothing are each RED
    for `incidents`, as they were first told."""
    for story in (_SECOND, _THIRD, _SECOND):
        held = pinned.tip_file.read_bytes()
        _is_red(pinned.story_start("--no-start", story=story), pinned, *incidents, more=more, recorded=False)
        assert pinned.tip_file.read_bytes() == held
        _is_red(pinned.story_start(story=story), pinned, *incidents, more=more)


_UNTIL = [
    "a-protected-branch-that-stays-where-it-moved",
    "an-epic-branch-that-goes-on-by-plain-commits",
    "a-branch-put-back-where-it-stood",
    "another-branch-that-moves-soundly-meanwhile",
    "a-branch-no-later-start-has-checked-out",
]


@pytest.mark.parametrize("case", _UNTIL)
def test_red_until_ruling(case, launch_repository, tmp_path):
    pinned = _Moved(launch_repository, tmp_path)
    if case == "a-branch-no-later-start-has-checked-out":
        # The branch of another Epic, which each start after it reads all the same.
        pinned.git("checkout", "-q", "-b", "ultracode/epic-62")
        pinned.commit()
        _quiet(pinned.story_start(), pinned, "ultracode/epic-62")
        old, given = pinned.at("HEAD"), pinned.sha256()
        pinned.git("commit", "-q", "--amend", "--allow-empty", "-m", "Sample work, written again")
        incident = _incident("refs/heads/ultracode/epic-62", old, pinned.at("HEAD"), given, _REWRITTEN)
        _is_red(pinned.story_start(), pinned, incident, more=("ultracode/epic-62",))
        pinned.git("checkout", "-q", _EPIC_BRANCH)
        _stands(pinned, incident, more=("ultracode/epic-62",))
        return
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    given = pinned.sha256()
    if case == "an-epic-branch-that-goes-on-by-plain-commits":
        old = pinned.at(_EPIC_REF)
        pinned.git("commit", "-q", "--amend", "--allow-empty", "-m", "Sample work, written again")
        incident = _incident(_EPIC_REF, old, pinned.at(_EPIC_REF), given, _REWRITTEN)
        _is_red(pinned.story_start(), pinned, incident)
        pinned.commit("Sample work after it")
        _stands(pinned, incident)
        return
    old, new = pinned.rewrite()
    incident = _incident(_MAIN, old, new, given, _REWRITTEN)
    _is_red(pinned.story_start(), pinned, incident)
    if case == "a-branch-put-back-where-it-stood":
        found = pinned.sha256()
        pinned.git("branch", "-f", "main", old)
        # The way back is a move of its own, and undoes none.
        back = _incident(_MAIN, new, old, found, _REWRITTEN)
        _is_red(pinned.story_start(), pinned, incident, back)
        _stands(pinned, incident, back)
        return
    if case == "another-branch-that-moves-soundly-meanwhile":
        pinned.commit("Sample work meanwhile")
    _stands(pinned, incident)


def _incidents_of(pinned: _Moved) -> list[dict]:
    """The distinct incidents of the segment's tip record, by the one function the kernel counts them with."""
    return _module().tip_incidents(pinned.entries())


def test_what_makes_two_incidents_one():
    """The ref, the two commits and what gave the first; and only a story start holds one."""
    told = _incident(_MAIN, "0" * 40, "1" * 40, "2" * 64, _REWRITTEN)
    others = [
        {**told, "ref": "refs/heads/master"},
        {**told, "from": "3" * 40},
        {**told, "to": None},
        {**told, "from_sha256": None},
    ]

    def entry(*incidents: dict, kind: str = "story-start") -> dict:
        return {"entry": kind, "reds": [{"check": "sample", "inputs": told}, *({"check": _CHECK, "inputs": held} for held in incidents)]}

    count = _module().tip_incidents
    assert count([entry(told), entry(told, *others), entry(*others), entry({**told, "why": "sample words"})]) == [told, *others]
    assert count([entry(others[0], kind="sample"), entry()]) == []


def _amended_beside_a_push(pinned: _Moved, given: str) -> dict:
    """The Epic branch is written again, while the remote's copy of it, which a start found, goes a plain commit further;
    the incident."""
    pinned.git("push", "-q", "origin", _EPIC_BRANCH)
    _quiet(pinned.story_start(), pinned)
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    pinned.git("push", "-q", "origin", f"{pinned.commit_on(old)}:{_EPIC_REF}")
    pinned.git("commit", "-q", "--amend", "--allow-empty", "-m", "Sample work, written again")
    return _incident(_EPIC_REF, old, pinned.at(_EPIC_REF), given, _REWRITTEN)


def _rewritten_there_beside_a_commit(pinned: _Moved, given: str) -> dict:
    """Another clone writes `main` of the remote again, which a fetch brings, while the Epic branch goes a plain commit
    further; the incident."""
    old, new = pinned.at(_THERE_MAIN), pinned.pushed_by_another("Sample history written again", rewrite=True)
    pinned.fetch()
    pinned.commit()
    return _incident(_THERE_MAIN, old, new, given, _REWRITTEN)


def _fetched_after_a_plain_commit(pinned: _Moved) -> None:
    pinned.pushed_by_another("Sample work of another clone")
    pinned.fetch()


# Each move a start tells of beside a ref it cannot judge, for which a git that fails at `rev-list` is asked; and the plain
# commit the ref that moved goes on by before each start after it.
_TOLD_BESIDE_ONE_NOT_JUDGED = {
    "a-story-commit-after-a-start-that-could-not-judge-another-ref": (_amended_beside_a_push, lambda pinned: pinned.commit()),
    "a-fetch-after-a-start-that-could-not-judge-another-ref": (_rewritten_there_beside_a_commit, _fetched_after_a_plain_commit),
}


@pytest.mark.parametrize(
    "case",
    [
        "one-move-over-three-starts",
        "a-local-branch-and-its-remote-tracking-ref",
        "a-move-that-goes-on-while-the-red-stands",
        "a-story-commit-while-the-red-of-the-epic-branch-stands",
        "two-starts-that-judge-the-same-record",
        "gone-over-three-starts-and-there-again-where-it-stood",
        *_TOLD_BESIDE_ONE_NOT_JUDGED,
    ],
)
def test_one_incident_per_move(case, launch_repository, tmp_path):
    remote = "origin" if case in ("a-local-branch-and-its-remote-tracking-ref", *_TOLD_BESIDE_ONE_NOT_JUDGED) else None
    pinned = _Moved(launch_repository, tmp_path, remote=remote, ahead=case in _TOLD_BESIDE_ONE_NOT_JUDGED)
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    assert _incidents_of(pinned) == []
    given = pinned.sha256()
    if case in _TOLD_BESIDE_ONE_NOT_JUDGED:
        moves, goes_on = _TOLD_BESIDE_ONE_NOT_JUDGED[case]
        incident = moves(pinned, given)
        _failing_git(pinned, "rev-list", 128)
        seen = pinned.story_start()
        _git_again(pinned)
        assert (seen.failing, _checked(seen)["found"], len(_checked(seen)["unread"])) == ([_CHECK], [incident], 1), seen.out["reasons"]
        for story in (_SECOND, _THIRD):
            goes_on(pinned)
            _is_red(pinned.story_start(story=story), pinned, incident)
        assert _incidents_of(pinned) == [incident]
        return
    if case == "a-story-commit-while-the-red-of-the-epic-branch-stands":
        old, merge = pinned.at(_EPIC_REF), pinned.merge()
        incidents = [_incident(_EPIC_REF, old, merge, given, _MERGED.format(merge))]
        _is_red(pinned.story_start(), pinned, *incidents)
        pinned.commit("Sample work after it")
        _is_red(pinned.story_start(story=_SECOND), pinned, *incidents)
        assert _incidents_of(pinned) == incidents
        return
    if case == "gone-over-three-starts-and-there-again-where-it-stood":
        old = pinned.at(_MAIN)
        pinned.git("branch", "-D", "main")
        incidents = [_incident(_MAIN, old, None, given, _GONE)]
        for story in (_SECOND, _THIRD, _SECOND):
            _is_red(pinned.story_start(story=story), pinned, *incidents)
        pinned.git("branch", "main", old)
        _is_red(pinned.story_start(), pinned, *incidents)
        assert _incidents_of(pinned) == incidents
        return
    if remote is not None:
        old = pinned.at(_MAIN)
        pinned.git("branch", "-f", "main", pinned.commit_on(old))
        pinned.git("push", "-q", "origin", "main")
        new = pinned.at(_MAIN)
        assert pinned.at(_THERE_MAIN) == new
        pinned.put_back_there(old)
        incidents = [_incident(ref, old, new, given, _host_lacks(old)) for ref in (_MAIN, _THERE_MAIN)]
    else:
        incidents = [_incident(_MAIN, *pinned.rewrite(), given, _REWRITTEN)]
    if case == "two-starts-that-judge-the-same-record":
        held = pinned.tip_file.read_bytes()
        left = []
        for story in (_FIRST, _SECOND):
            pinned.tip_file.write_bytes(held)
            _is_red(pinned.story_start(story=story), pinned, *incidents)
            left.append(pinned.tip_file.read_bytes().removeprefix(held))
        # Each judged the record before the other wrote to it, and both entries stand.
        pinned.tip_file.write_bytes(held + b"".join(left))
        assert [entry["story"] for entry in pinned.starts()] == [_FIRST, _FIRST, _SECOND]
    else:
        _is_red(pinned.story_start(), pinned, *incidents)
        if case == "a-move-that-goes-on-while-the-red-stands":
            incidents.append(_incident(_MAIN, *pinned.rewrite(), pinned.sha256(), _REWRITTEN))
        _is_red(pinned.story_start(story=_SECOND), pinned, *incidents)
    _is_red(pinned.story_start(story=_THIRD), pinned, *incidents)
    assert _incidents_of(pinned) == incidents
    # The same count, of the entries alone: no two REDs of one move differ in anything.
    reds = [json.dumps(red["inputs"], sort_keys=True) for entry in pinned.starts() for red in entry["reds"]]
    assert len(reds) > len(incidents) and len(set(reds)) == len(incidents)


# ---------------------------------------------------------------------------
# A move before the segment's first story start
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "case",
    [
        "local",
        "remote-tracking",
        "a-protected-branch-that-was-absent-at-the-launch",
        "a-remote-tracking-ref-with-no-local-branch",
        "an-epic-branch-that-was-there-at-the-launch",
    ],
)
def test_move_before_first_story_start_red(case, launch_repository, tmp_path):
    release = case == "a-remote-tracking-ref-with-no-local-branch"
    if case == "an-epic-branch-that-was-there-at-the-launch":
        pinned = _Moved(launch_repository, tmp_path, before=lambda pinned: pinned.git("branch", _EPIC_BRANCH), branch=False)
        old = pinned.at(_EPIC_REF)
        assert pinned.entries()[0]["epic_branch"] == {"name": _EPIC_BRANCH, "tip": old} and old is not None
        pinned.git("checkout", "-q", _EPIC_BRANCH)
        pinned.git("commit", "-q", "--amend", "--allow-empty", "-m", "Sample work, written again")
        _is_red(pinned.story_start(), pinned, _incident(_EPIC_REF, old, pinned.at(_EPIC_REF), pinned.sha256(0), _REWRITTEN))
        return

    def release_there(pinned: _Moved) -> None:
        pinned.pushed_by_another("Sample release", branch="sample-release")
        pinned.fetch()

    values = {"protected_branches": ["main", "sample-release"]} if release else None
    pinned = _Moved(launch_repository, tmp_path, remote="origin", before=release_there if release else None, values=values)
    [opened] = pinned.entries()
    given = pinned.sha256()
    if case == "local":
        incident = _incident(_MAIN, *pinned.rewrite(), given, _REWRITTEN)
    elif case == "remote-tracking":
        old = pinned.at(_THERE_MAIN)
        pinned.pushed_by_another("Sample work of another clone")
        pinned.fetch()
        pinned.put_back_there(old)
        incident = _incident(_THERE_MAIN, old, pinned.at(_THERE_MAIN), given, _host_lacks(old))
    elif release:
        ref = "refs/remotes/origin/sample-release"
        old = pinned.at(ref)
        assert opened["remote_tracking"][ref] == old and old is not None and pinned.at("refs/heads/sample-release") is None
        pinned.pushed_by_another("Sample release, written again", rewrite=True, branch="sample-release")
        pinned.fetch()
        incident = _incident(ref, old, pinned.at(ref), given, _REWRITTEN)
    else:
        assert opened["protected_branches"] == {"main": pinned.at(_MAIN), "master": None}
        pinned.git("branch", "master", "main")
        incident = _incident("refs/heads/master", None, pinned.at(_MAIN), None, _APPEARED)
    seen = pinned.story_start()
    if release:
        assert (_checked(seen)["found"], seen.failing, seen.out["reasons"]) == ([incident], [_CHECK], [_reason(incident)])
        assert pinned.starts()[-1]["reds"] == [{"check": _CHECK, "inputs": incident}]
    else:
        _is_red(seen, pinned, incident)
    assert len(pinned.starts()) == 1 and _incidents_of(pinned) == [incident]


# ---------------------------------------------------------------------------
# The other moves
# ---------------------------------------------------------------------------


def _merge_in_the_middle(pinned: _Moved) -> tuple[str, str]:
    merge = pinned.merge()
    for words in ("Sample first after it", "Sample second after it"):
        pinned.commit(words)
    return _EPIC_REF, _MERGED.format(merge)


def _same_files_again(pinned: _Moved) -> tuple[str, str]:
    files = pinned.git("rev-parse", "HEAD^{tree}")
    pinned.git("commit", "-q", "--amend", "--allow-empty", "-m", "Sample work in other words")
    assert pinned.git("rev-parse", "HEAD^{tree}") == files
    return _EPIC_REF, _REWRITTEN


def _reset_to_the_commit_before(pinned: _Moved) -> tuple[str, str]:
    pinned.git("reset", "-q", "--soft", "HEAD~1")
    return _EPIC_REF, _REWRITTEN


def _epic_branch_rewritten_there(pinned: _Moved) -> tuple[str, str]:
    other = pinned.commit_on("main", words="Sample work of another history")
    pinned.git("push", "-q", "--force", "origin", f"{other}:{_EPIC_REF}")
    return _THERE_EPIC, _REWRITTEN


def _epic_branch_gone_there(pinned: _Moved) -> tuple[str, str]:
    pinned.git("push", "-q", "origin", f":{_EPIC_REF}")
    return _THERE_EPIC, _EPIC_GONE


def _protected_branch_gone(pinned: _Moved) -> tuple[str, str]:
    pinned.git("branch", "-D", "main")
    return _MAIN, _GONE


def _protected_branch_merged_into(pinned: _Moved) -> tuple[str, str]:
    """A merge commit on a protected branch that holds the commit it stood at: it went forward."""
    main = pinned.at(_MAIN)
    pinned.git("branch", "-f", "main", pinned.commit_on(main, pinned.at(_EPIC_REF), words="Sample merge"))
    return _MAIN, _host_lacks(main)


def _a_commit_no_longer_there(pinned: _Moved) -> tuple[str, str]:
    """The commit the record holds is one the repository has lost, as after a rewrite and a pruning."""
    pinned.edit(lambda entry: entry["tips"].update({"main": "0123456789" * 4}), at=-1)
    return _MAIN, _REWRITTEN


def _an_id_of_the_longer_form(pinned: _Moved) -> tuple[str, str]:
    """A commit's id as a repository of the longer ones has it, which this one holds no commit of."""
    pinned.edit(lambda entry: entry["tips"].update({"main": "01234567" * 8}), at=-1)
    return _MAIN, _REWRITTEN


def _with_grafts(pinned: _Moved, *parents: str) -> None:
    """The repository's grafts file gives the commit checked out `parents` in the place of its own; plain git believes it."""
    grafts = pinned.repo / ".git" / "info" / "grafts"
    grafts.parent.mkdir(exist_ok=True)
    grafts.write_text(" ".join((pinned.at("HEAD"), *parents)) + "\n", encoding="utf-8")
    assert pinned.git("log", "-1", "--format=%P", "HEAD").split() == [*parents]


def _a_rewrite_that_grafts_hide(pinned: _Moved) -> tuple[str, str]:
    old = pinned.at(_EPIC_REF)
    ref, why = _same_files_again(pinned)
    _with_grafts(pinned, old)
    return ref, why


def _a_merge_commit_that_grafts_hide(pinned: _Moved) -> tuple[str, str]:
    old = pinned.at(_EPIC_REF)
    merge = pinned.merge()
    _with_grafts(pinned, old)
    return _EPIC_REF, _MERGED.format(merge)


def _a_rewrite_that_a_commit_graph_hides(pinned: _Moved) -> tuple[str, str]:
    old = pinned.at(_EPIC_REF)
    ref, why = _same_files_again(pinned)
    again, tip = pinned.at("HEAD"), pinned.commit()
    _with_a_forged_parent(pinned.repo, again, old)
    pinned.git("merge-base", "--is-ancestor", old, tip)
    return ref, why


def _a_merge_commit_that_a_commit_graph_hides(pinned: _Moved) -> tuple[str, str]:
    old = pinned.at(_EPIC_REF)
    merge, tip = pinned.merge(), pinned.commit()
    _with_a_forged_parent(pinned.repo, merge, old)
    assert pinned.git("rev-list", "--min-parents=2", f"{old}..{tip}") == ""
    return _EPIC_REF, _MERGED.format(merge)


_OTHER_MOVES = {
    "a-merge-commit-in-the-middle-of-the-range": _merge_in_the_middle,
    "a-rewrite-that-keeps-every-file": _same_files_again,
    "an-epic-branch-reset-to-an-earlier-commit": _reset_to_the_commit_before,
    "a-remote-tracking-epic-branch-rewritten": _epic_branch_rewritten_there,
    "a-remote-tracking-epic-branch-that-is-gone": _epic_branch_gone_there,
    "a-protected-branch-that-is-gone": _protected_branch_gone,
    "a-merge-commit-on-a-protected-branch": _protected_branch_merged_into,
    "from-a-commit-the-repository-no-longer-holds": _a_commit_no_longer_there,
    "from-a-commit-id-of-the-longer-form": _an_id_of_the_longer_form,
    "a-rewrite-that-a-grafts-file-hides": _a_rewrite_that_grafts_hide,
    "a-merge-commit-that-a-grafts-file-hides": _a_merge_commit_that_grafts_hide,
    "a-rewrite-that-a-commit-graph-file-hides": _a_rewrite_that_a_commit_graph_hides,
    "a-merge-commit-that-a-commit-graph-file-hides": _a_merge_commit_that_a_commit_graph_hides,
}


@pytest.mark.parametrize("case", list(_OTHER_MOVES))
def test_each_other_move(case, launch_repository, tmp_path):
    pinned = _Moved(launch_repository, tmp_path, remote="origin")
    for words in ("Sample first", "Sample second"):
        pinned.commit(words)
    pinned.git("push", "-q", "origin", _EPIC_BRANCH)
    _quiet(pinned.story_start(), pinned)
    ref, why = _OTHER_MOVES[case](pinned)
    held = pinned.starts()[-1]["tips"]
    old = held[ref] if ref in held else held[ref.removeprefix("refs/heads/")]
    incident = _incident(ref, old, pinned.at(ref), pinned.sha256(), why)
    _is_red(pinned.story_start(), pinned, incident)


def test_an_epic_branch_that_is_protected_too(launch_repository, tmp_path):
    """The run values name it: it moves as a protected branch does, and a plain commit explains nothing."""
    pinned = _Moved(launch_repository, tmp_path, values={"protected_branches": [_EPIC_BRANCH, "main"]})
    old = pinned.at(_EPIC_REF)
    # The launch found no such branch, so its first sight is a move.
    first = _incident(_EPIC_REF, None, old, None, _APPEARED)
    seen = pinned.story_start()
    assert (_checked(seen)["found"], seen.failing) == ([first], [_CHECK]), seen.out["reasons"]
    given = pinned.sha256()
    second = _incident(_EPIC_REF, old, pinned.commit(), given, _NO_REMOTE)
    seen = pinned.story_start()
    assert (_checked(seen)["found"], _told(seen)) == ([first, second], [_reason(first), _reason(second)])


# ---------------------------------------------------------------------------
# A protected branch and the code host
# ---------------------------------------------------------------------------


def _to_the_tip(pinned: _Moved) -> str:
    """The commit the remote has `main` at now, one past the one a start found, in this repository and on no ref of it."""
    pinned.pushed_by_another("Sample work of another clone")
    pinned.git("fetch", "-q", str(pinned.hub), "main")
    return pinned.there()


def _to_an_ancestor(pinned: _Moved) -> str:
    """The same of the commit before that one, which is one past the one a start found too."""
    first = pinned.pushed_by_another("Sample work of another clone")
    assert first != _to_the_tip(pinned)
    return first


def _pulled(pinned: _Moved) -> None:
    pinned.pushed_by_another("Sample work of another clone")
    pinned.git("checkout", "-q", "main")
    pinned.git("pull", "-q", "origin", "main")
    pinned.git("checkout", "-q", _EPIC_BRANCH)


# Each fast-forward of a protected branch that the code host explains: the refs that move, and how they do.
_EXPLAINED = {
    "the-local-branch-to-the-tip": ([_MAIN], _to_the_tip),
    "the-local-branch-to-an-ancestor-of-it": ([_MAIN], _to_an_ancestor),
    "the-remote-tracking-ref-to-the-tip": ([_THERE_MAIN], _to_the_tip),
    "the-remote-tracking-ref-to-an-ancestor-of-it": ([_THERE_MAIN], _to_an_ancestor),
    "both-by-a-pull": ([_MAIN, _THERE_MAIN], _pulled),
}


@pytest.mark.parametrize("case", list(_EXPLAINED))
def test_protected_fast_forward_to_host_passes(case, launch_repository, tmp_path):
    pinned = _Moved(launch_repository, tmp_path, remote="origin")
    start = pinned.story_start()
    assert (start.code, start.out["reasons"]) == (0, []), start.out["reasons"]
    refs, move = _EXPLAINED[case]
    before = {ref: pinned.at(ref) for ref in (_MAIN, _THERE_MAIN)}
    new = move(pinned)
    if new is not None:
        pinned.git("update-ref", refs[0], new)
    assert [ref for ref, old in before.items() if pinned.at(ref) != old] == refs
    for ref in refs:
        # A fast-forward, as git itself tells one, to the commit the host has or to one that commit holds.
        assert pinned.git("merge-base", before[ref], pinned.at(ref)) == before[ref]
        assert (pinned.at(ref) == pinned.there()) is ("ancestor" not in case)
        assert pinned.git("merge-base", pinned.at(ref), pinned.there()) == pinned.at(ref)
    log = _logging_git(pinned)
    _quiet(pinned.story_start(), pinned)
    # Where the host has the very commit nothing more is asked of git, else whether the host's commit holds it, once.
    calls = [call.removeprefix(_READ) for call in log.read_text(encoding="utf-8").splitlines()]
    after = [call for call in calls[calls.index(_BOTH_CALLS[1]) + 1 :] if "[merge-base]" in call or "[cat-file]" in call]
    assert after == ([] if "ancestor" not in case else [f"[merge-base][--is-ancestor][{new}][{pinned.there()}]"])
    assert _asked_the_host(log) == _BOTH_CALLS
    # That start gave the commit the next one judges from, which asks nothing.
    _quiet(pinned.story_start(story=_SECOND), pinned)
    assert (_asked_the_host(log), _incidents_of(pinned)) == ([], [])


def _rewritten_here(pinned: _Moved) -> dict[str, str]:
    pinned.rewrite()
    return {_MAIN: _REWRITTEN}


def _rewritten_there(pinned: _Moved) -> dict[str, str]:
    pinned.pushed_by_another("Sample work, written again", rewrite=True)
    pinned.fetch()
    return {_THERE_MAIN: _REWRITTEN}


def _committed_here_alone(pinned: _Moved) -> dict[str, str]:
    there = pinned.there()
    pinned.git("checkout", "-q", "main")
    pinned.commit("Sample work on a protected branch")
    pinned.git("checkout", "-q", _EPIC_BRANCH)
    return {_MAIN: _host_lacks(there)}


def _committed_on_top_of_the_hosts(pinned: _Moved) -> dict[str, str]:
    """The host's commit is one the branch went past."""
    pinned.git("fetch", "-q", str(pinned.hub), "main:main")
    there = pinned.there()
    assert pinned.at(_MAIN) == there
    pinned.forward()
    return {_MAIN: _host_lacks(there)}


def _epic_branch_pushed_onto_it(pinned: _Moved) -> dict[str, str]:
    there = pinned.there()
    pinned.git("push", "-q", ".", f"{_EPIC_BRANCH}:main")
    return {_MAIN: _host_lacks(there)}


def _merged_here_alone(pinned: _Moved) -> dict[str, str]:
    """The Epic branch merged into the protected one, which the host has one commit further, and not merged."""
    there = pinned.pushed_by_another("Sample work of another clone")
    pinned.git("fetch", "-q", str(pinned.hub), "main:main")
    pinned.git("branch", "-f", "main", pinned.commit_on(there, pinned.at(_EPIC_REF), words="Sample merge"))
    return {_MAIN: _host_lacks(there)}


def _one_of_two_there(pinned: _Moved) -> dict[str, str]:
    """Both refs of the branch go forward, and the host has the copy's commit, and not the local branch's."""
    there = pinned.pushed_by_another("Sample work of another clone")
    pinned.fetch()
    pinned.forward()
    return {_MAIN: _host_lacks(there)}


def _the_copy_moved_here_alone(pinned: _Moved) -> dict[str, str]:
    """The remote's copy at a commit on top of the host's, which no fetch puts there."""
    there = pinned.there()
    pinned.git("update-ref", _THERE_MAIN, pinned.commit_on(there))
    return {_THERE_MAIN: _host_lacks(there)}


def _one_branch_of_two(pinned: _Moved) -> dict[str, str]:
    """The same of two protected branches."""
    pinned.pushed_by_another("Sample work of another clone")
    pinned.git("fetch", "-q", str(pinned.hub), "main:main")
    pinned.forward("master")
    return {"refs/heads/master": _host_lacks(pinned.there("master"), "master")}


# Each move of a protected branch the code host does not explain: how it is made, which gives the ref and why.
_NOT_EXPLAINED = {
    "a-commit-the-host-lacks": _committed_here_alone,
    "a-commit-on-top-of-the-hosts": _committed_on_top_of_the_hosts,
    "the-epic-branch-pushed-onto-it": _epic_branch_pushed_onto_it,
    "a-merge-commit-the-host-lacks": _merged_here_alone,
    "the-local-branch-where-the-host-explains-the-copy": _one_of_two_there,
    "the-remotes-copy-at-a-commit-the-host-lacks": _the_copy_moved_here_alone,
    "one-branch-where-the-host-explains-another": _one_branch_of_two,
}
_NO_FAST_FORWARD = {"the-local-branch-rewritten": _rewritten_here, "the-remote-tracking-ref-rewritten": _rewritten_there}
_NOT_READABLE = "-with-a-host-that-cannot-be-read"
# A line a kernel holds whether it can read the host or not, and what a twin that asks the host at each start holds there.
_ASKS_AT_EACH_START = (
    "(tips, damaged), unread = _list_tips(project_root, refs), []",
    '(tips, damaged), unread = _list_tips(project_root, refs), []\n    _git(["ls-remote", "origin"], project_root)',
)
# Each kernel on which the check of a rewritten branch has to fail, and what that check then finds.
_BROKEN_FOR_A_REWRITE = {
    "seeded-every-move-explained": (_EVERY_MOVE_EXPLAINED, ["no RED", "no incident"]),
    "seeded-a-call-of-the-host-at-each-start": (_ASKS_AT_EACH_START, ["a call of the host"]),
}


def _wrong_of_a_rewrite(pinned: _Moved, move, *, readable: bool) -> list[str]:
    """What is wrong at the start after `move` wrote a protected branch again, the host out of reach by then unless it is
    `readable`: it is to be a RED and an integrity incident, and to ask the host nothing. This names nothing that reading
    the host adds to a start."""
    given, before = pinned.sha256(), {ref: pinned.at(ref) for ref in (_MAIN, _THERE_MAIN)}
    [(ref, why)] = move(pinned).items()
    incident = _incident(ref, before[ref], pinned.at(ref), given, why)
    if not readable:
        pinned.hub.rename(pinned.hub.with_name("sample-hub-that-is-away.git"))
    log = _logging_git(pinned)
    seen, wrong = pinned.story_start(story=_SECOND), []
    if (seen.code, seen.failing, seen.out["reasons"]) != (1, [_CHECK], [_reason(incident)]):
        wrong.append("no RED")
    if pinned.starts()[-1]["reds"] != [{"check": _CHECK, "inputs": incident}] or _incidents_of(pinned) != [incident]:
        wrong.append("no incident")
    if _asked_the_host(log):
        wrong.append("a call of the host")
    return wrong


_REWRITES = [f"{case}{host}" for case in _NO_FAST_FORWARD for host in ("", _NOT_READABLE)]


def _with_two_protected_branches(pinned: _Moved) -> None:
    """`master`, the other branch protected by default, is there too, here and on the remote."""
    pinned.git("branch", "master", "main")
    pinned.git("push", "-q", "origin", "master")


@pytest.mark.parametrize("case", [*_NOT_EXPLAINED, *_REWRITES, *_BROKEN_FOR_A_REWRITE])
def test_protected_non_ff_red(case, launch_repository, tmp_path):
    change, wrong = _BROKEN_FOR_A_REWRITE.get(case, (None, []))
    scripts = _SCRIPTS if change is None else _kernel(tmp_path, change)
    pinned = _Moved(launch_repository, tmp_path, scripts, remote="origin", ahead=True, before=_with_two_protected_branches)
    pinned.commit()
    start = pinned.story_start()
    assert (start.code, start.out["reasons"]) == (0, []), start.out["reasons"]
    if case not in _NOT_EXPLAINED:
        move = _NO_FAST_FORWARD.get(case.removesuffix(_NOT_READABLE), _rewritten_there)
        assert _wrong_of_a_rewrite(pinned, move, readable=not case.endswith(_NOT_READABLE)) == wrong
        return
    given, before = pinned.sha256(), {ref: pinned.at(ref) for ref in (_MAIN, _THERE_MAIN, "refs/heads/master")}
    [(ref, why)] = _NOT_EXPLAINED[case](pinned).items()
    # A fast-forward, as git itself tells one, and to a commit the host does not hold.
    assert pinned.git("merge-base", before[ref], pinned.at(ref)) == before[ref] != pinned.at(ref)
    assert pinned.git("merge-base", pinned.at(ref), pinned.there(_branch_of(ref)[0])) != pinned.at(ref)
    incident, log = _incident(ref, before[ref], pinned.at(ref), given, why), _logging_git(pinned)
    _is_red(pinned.story_start(story=_SECOND), pinned, incident)
    assert _asked_the_host(log) == _BOTH_CALLS
    # The start after it tells of the same incident, and asks nothing for it.
    _is_red(pinned.story_start(story=_THIRD), pinned, incident)
    assert (_asked_the_host(log), _incidents_of(pinned)) == ([], [incident])


# ---------------------------------------------------------------------------
# What is read and recorded
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("remote", [None, "origin", "sample-remote"], ids=["no-remote", "origin", "another-name"])
def test_the_tips_the_launch_records(remote, launch_repository, tmp_path):
    def epic_there(pinned: _Moved) -> None:
        if remote is not None:
            pinned.git("push", "-q", remote, f"main:{_EPIC_REF}")

    pinned = _Moved(launch_repository, tmp_path, remote=remote, before=epic_there)
    [opened], main = pinned.entries(), pinned.at(_MAIN)
    # The Epic branch was made after the launch, and `master` is no branch at all.
    assert (opened["epic_branch"], opened["protected_branches"]) == ({"name": _EPIC_BRANCH, "tip": None}, {"main": main, "master": None})
    there = {} if remote is None else {f"refs/remotes/{remote}/{name}": tip for name, tip in {_EPIC_BRANCH: main, "main": main, "master": None}.items()}
    assert opened["remote_tracking"] == there
    record = pinned.state_root / "segments" / pinned.segment / "segment.jsonl"
    [launch] = [entry for entry in map(json.loads, record.read_text(encoding="utf-8").splitlines()) if entry["entry"] == "launch"]
    assert launch["remote_name"] == remote
    # And a start reads the same refs, under the same names.
    _quiet(pinned.story_start(), pinned)


def test_a_launch_that_cannot_list_the_branches(launch_repository, tmp_path):
    """It records no commit for any, so nothing says where a protected branch stood: the first start that finds it there
    is RED, and does not take where it stands for sound."""
    path = launch_repository.bin / "git"
    path.unlink()
    path.write_text(_FAILS_AT.format(word="for-each-ref", code=128, git=_git_helper().git_path()), encoding="utf-8")
    path.chmod(0o755)
    pinned = _Moved(launch_repository, tmp_path)
    [opened] = pinned.entries()
    assert (opened["epic_branch"]["tip"], opened["protected_branches"]) == (None, {"main": None, "master": None})
    _git_again(pinned)
    _is_red(pinned.story_start(), pinned, _incident(_MAIN, None, pinned.at(_MAIN), None, _APPEARED))


def test_the_tips_a_start_reads(launch_repository, tmp_path):
    """Each branch under its plain name, each remote-tracking ref under its full one, and no ref below one of them."""
    pinned = _Moved(launch_repository, tmp_path, remote="origin")
    pinned.commit()
    pinned.git("push", "-q", "origin", _EPIC_BRANCH)
    # A branch below the name of one that is not there, and a tag of a branch's name: neither is that branch.
    pinned.git("branch", "master/sample")
    pinned.git("tag", "main", "HEAD")
    _quiet(pinned.story_start(), pinned)
    epic, main = pinned.at(_EPIC_REF), pinned.at(_MAIN)
    assert pinned.starts()[-1]["tips"] == {
        _EPIC_BRANCH: epic,
        "main": main,
        "master": None,
        _THERE_EPIC: epic,
        _THERE_MAIN: main,
        "refs/remotes/origin/master": None,
    }
    assert epic != main


def test_the_remote_the_record_names_last(launch_repository, tmp_path):
    """The segment's record says which remote it is, its latest entry that names one, whatever git's configuration holds."""
    pinned = _Moved(launch_repository, tmp_path, remote="origin")
    old = pinned.at(_THERE_MAIN)
    pinned.git("remote", "rename", "origin", "sample-renamed")
    gone = _incident(_THERE_MAIN, old, None, pinned.sha256(), _GONE)
    seen = pinned.story_start()
    assert _checked(seen)["found"] == [gone]
    record = pinned.state_root / "segments" / pinned.segment / "segment.jsonl"
    # Its address stands in the same entry: one in an entry that names no remote is of none.
    another = {"remote_get_url": str(tmp_path / "sample-other-hub.git")}
    with open(record, "a", encoding="utf-8") as out:
        named = {"remote_name": "sample-renamed", "remote_get_url": str(pinned.hub)}
        out.write(_line({"schema": 1, "segment": pinned.segment, "entry": "sample-pin-break", **named}))
        out.write(_line({"schema": 1, "segment": pinned.segment, "entry": "sample-entry-that-names-no-remote", **another}))
        ill_typed = {"entry": "sample-entry-of-an-ill-typed-remote", "remote_name": ["origin"], **another}
        out.write(_line({"schema": 1, "segment": pinned.segment, **ill_typed}))
    seen = pinned.story_start()
    pinned.remote = "sample-renamed"
    # The first sight of that remote's refs is no move, and the incident of the other's stays.
    _is_red(seen, pinned, gone)
    given = pinned.sha256()
    old = pinned.at("refs/remotes/sample-renamed/main")
    pinned.pushed_by_another("Sample work of another clone")
    pinned.fetch()
    pinned.put_back_there(old)
    why = _host_lacks(old, remote="sample-renamed")
    there = _incident("refs/remotes/sample-renamed/main", old, pinned.at("refs/remotes/sample-renamed/main"), given, why)
    _is_red(pinned.story_start(), pinned, gone, there)
    # A later entry that found no remote: none of its refs is read any more, and what is open stays open.
    with open(record, "a", encoding="utf-8") as out:
        out.write(_line({"schema": 1, "segment": pinned.segment, "entry": "sample-pin-break", "remote_name": None}))
    seen, pinned.remote = pinned.story_start(), None
    _is_red(seen, pinned, gone, there)


# A git that does as it is asked and, right after it listed the branches, moves `main`.
_MOVES_AFTER = """\
#!/bin/sh
for word in "$@"; do
  if [ "$word" = for-each-ref ]; then
    '{git}' "$@"
    code=$?
    '{git}' -C '{repo}' update-ref refs/heads/main {new}
    exit $code
  fi
done
exec '{git}' "$@"
"""


def test_the_entry_holds_the_tips_the_check_judged(launch_repository, tmp_path):
    """One reading serves both: a move right after it is found by the next start, never recorded unjudged."""
    pinned = _Moved(launch_repository, tmp_path)
    _quiet(pinned.story_start(), pinned)
    old, tips = pinned.at(_MAIN), _tips_now(pinned)
    new = pinned.commit_on(old)
    _git_in_place(pinned, _MOVES_AFTER.replace("{repo}", str(pinned.repo)).replace("{new}", new))
    seen = pinned.story_start()
    _git_again(pinned)
    assert (pinned.at(_MAIN), seen.code, _checked(seen)) == (new, 0, _check(tips))
    assert (pinned.starts()[-1]["reds"], pinned.starts()[-1]["tips"]) == ([], tips)
    incident = _incident(_MAIN, old, new, pinned.sha256(), _NO_REMOTE)
    _is_red(pinned.story_start(), pinned, incident)


def test_a_launch_that_finds_none_of_the_branches(launch_repository, tmp_path):
    """Neither the Epic branch nor the one the run values protect is there: git lists nothing, and that is no failure."""
    pinned = _Moved(launch_repository, tmp_path, values={"protected_branches": ["sample-release"]})
    [opened] = pinned.entries()
    assert (opened["epic_branch"]["tip"], opened["protected_branches"]) == (None, {"sample-release": None})
    pinned.git("branch", "sample-release")
    seen = pinned.story_start()
    assert _checked(seen)["found"] == [_incident("refs/heads/sample-release", None, pinned.at("HEAD"), None, _APPEARED)]


@pytest.mark.parametrize("how", ["no-branch-at-all", "a-protected-branch"])
def test_the_checkout_on_no_epic_branch(how, launch_repository, tmp_path):
    """A branch with no commit yet has no name for git and no tip; a protected branch checked out is a protected one."""
    pinned = _Moved(launch_repository, tmp_path)
    given, old = pinned.sha256(), pinned.at(_MAIN)
    if how == "no-branch-at-all":
        pinned.git("checkout", "-q", "--orphan", "sample-orphan")
        incidents = []
    else:
        pinned.git("checkout", "-q", "main")
        incidents = [_incident(_MAIN, old, pinned.commit(), given, _NO_REMOTE)]
    seen = pinned.story_start("--no-start")
    assert "branch" in seen.failing and _checked(seen) == _check(_tips_now(pinned), *incidents), seen.out["reasons"]
    assert _told(seen) == [_reason(incident) for incident in incidents]


@pytest.mark.parametrize("case", ["another-branch-checked-out", "an-epic-branch-under-another-prefix", "no-branch-checked-out"])
def test_a_branch_that_is_not_judged(case, launch_repository, tmp_path):
    """A branch checked out that is not the one of the story's own Epic is neither read nor recorded. One an entry gave a
    commit for is judged all the same."""
    pinned = _Moved(launch_repository, tmp_path)
    branch = _OF_ANOTHER_EPIC if case == "an-epic-branch-under-another-prefix" else "sample-side"
    pinned.git("checkout", "-q", "-b", branch)
    old = pinned.commit()
    if branch == "sample-side":
        more = ()
        assert pinned.story_start().failing == ["branch"]
    else:
        more = (branch,)
        _quiet(pinned.story_start(), pinned, branch)
    given = pinned.sha256()
    pinned.git("commit", "-q", "--amend", "--allow-empty", "-m", "Sample work, written again")
    new = pinned.at("HEAD")
    if case == "no-branch-checked-out":
        pinned.git("checkout", "-q", "--detach")
    prefix = "sample-other/" if more else "ultracode/epic-"
    seen = pinned.story_start("--epic-branch-prefix", prefix)
    moved = [_incident(f"refs/heads/{branch}", old, new, given, _REWRITTEN)] if more else []
    failing = ["branch", *(_CHECK for _incident_told in moved)]
    tips = _tips_now(pinned, *more, *(f"{prefix}62" for _branch in more))
    assert (seen.failing, _checked(seen)) == (failing, _check(tips, *moved))
    assert [red["check"] for red in pinned.starts()[-1]["reds"]] == failing
    assert pinned.starts()[-1]["tips"] == _tips_kept(pinned, tips, tuple(incident["ref"] for incident in moved), prefix=prefix)
    if more:
        _is_red(pinned.story_start(), pinned, *moved, more=(branch, f"{prefix}62"))


# The branch check, and what a twin has in its place, which asks for the prefix alone.
_ANY_EPIC_BRANCH = (" and own in (None, branch)", "")


@pytest.mark.parametrize("kernel", ["as-it-is", "seeded-with-the-prefix-alone"])
def test_a_story_on_the_branch_of_another_epic(kernel, launch_repository, tmp_path):
    """The checkout is on an Epic branch, and not the one of the story: the check of the branch fails, and names both."""
    pinned = _Moved(launch_repository, tmp_path, _SCRIPTS if kernel == "as-it-is" else _kernel(tmp_path, _ANY_EPIC_BRANCH))
    pinned.git("checkout", "-q", "-b", _OF_ANOTHER_EPIC)
    seen = pinned.story_start(story=_FIRST)
    if kernel != "as-it-is":
        _quiet(seen, pinned)
        return
    check = {
        "current": _OF_ANOTHER_EPIC,
        "expected_prefix": "ultracode/epic-",
        "expected": _EPIC_BRANCH,
        "protected": ["main", "master"],
        "ok": False,
    }
    assert (seen.code, seen.failing, seen.out["checks"]["branch"]) == (1, ["branch"], check)
    assert seen.out["reasons"] == [f"branch '{_OF_ANOTHER_EPIC}' is not the branch of the Epic of the story {_FIRST}, which is '{_EPIC_BRANCH}'"]
    assert pinned.starts()[-1]["reds"] == [{"check": "branch", "inputs": check}]
    # The start of a story of that Epic, and one of a story whose key names no Epic, for which any Epic branch passes.
    for story in ("62-1-sample-story", "sample-story"):
        _quiet(pinned.story_start(story=story), pinned, _OF_ANOTHER_EPIC)
    # A branch whose name goes on after the Epic's number is none of any Epic.
    pinned.git("checkout", "-q", "-b", f"{_EPIC_BRANCH}-sample")
    assert pinned.story_start(story=_FIRST).failing == ["branch"]


def test_a_branch_that_ends_in_the_name_of_a_protected_one(launch_repository, tmp_path):
    """Its remote-tracking ref is its own, and none of `main`."""
    pinned = _Moved(launch_repository, tmp_path, remote="origin")
    branch = "sample-side/main"
    pinned.git("checkout", "-q", "-b", branch)
    pinned.commit()
    pinned.git("push", "-q", "origin", branch)
    more = ("--epic-branch-prefix", "sample-side/")
    held = {branch: pinned.at("HEAD"), f"refs/remotes/origin/{branch}": pinned.at("HEAD")}
    # The story's key names no Epic, so it is started on whichever Epic branch is checked out.
    _quiet(pinned.story_start(*more, story="sample-story"), pinned, branch, prefix="sample-side/")
    assert held.items() <= pinned.starts()[-1]["tips"].items()
    # Another start reads both, and holds neither.
    pinned.git("checkout", "-q", _EPIC_BRANCH)
    _quiet(pinned.story_start(), pinned, branch)
    assert not held.keys() & pinned.starts()[-1]["tips"].keys()


def test_the_remote_tracking_ref_of_another_epics_branch(launch_repository, tmp_path):
    """The branch of another Epic than the segment's first one is judged on the remote too."""
    pinned = _Moved(launch_repository, tmp_path, remote="origin")
    branch = "ultracode/epic-62"
    pinned.git("checkout", "-q", "-b", branch)
    pinned.commit()
    pinned.git("push", "-q", "origin", branch)
    _quiet(pinned.story_start(), pinned, branch)
    given, ref = pinned.sha256(), f"refs/remotes/origin/{branch}"
    old = pinned.at(ref)
    other = pinned.commit_on("main", words="Sample work of another history")
    pinned.git("push", "-q", "--force", "origin", f"{other}:refs/heads/{branch}")
    _is_red(pinned.story_start(), pinned, _incident(ref, old, other, given, _REWRITTEN), more=(branch,))


def test_the_protected_branches_are_judged_from_any_branch(launch_repository, tmp_path):
    """The check of the branch fails beside it, and hides nothing: that start judged them, so the next one judges from
    where it found them."""
    pinned = _Moved(launch_repository, tmp_path, remote="origin")
    pinned.git("checkout", "-q", "-b", "sample-side")
    told = []
    for words in ("Sample work of another clone", "Sample second work of another clone"):
        given, old = pinned.sha256(), pinned.at(_THERE_MAIN)
        told.append(_incident(_MAIN, *pinned.rewrite(), given, _REWRITTEN))
        pinned.pushed_by_another(words)
        pinned.fetch()
        pinned.put_back_there(old)
        told.append(_incident(_THERE_MAIN, old, pinned.at(_THERE_MAIN), given, _host_lacks(old)))
        if len(told) == 2:
            seen = pinned.story_start()
            assert (seen.failing, _checked(seen)["found"], _told(seen)) == (["branch", _CHECK], told, [_reason(incident) for incident in told])
    pinned.git("checkout", "-q", _EPIC_BRANCH)
    _is_red(pinned.story_start(), pinned, *told)


def test_an_entry_of_the_earlier_shape(launch_repository, tmp_path):
    """A segment an earlier release launched names no remote-tracking ref: the first start that reads one records it."""
    pinned = _Moved(launch_repository, tmp_path, remote="origin")
    assert _THERE_MAIN in pinned.entries()[0]["remote_tracking"]
    pinned.edit(lambda entry: entry.pop("remote_tracking"))
    _quiet(pinned.story_start(), pinned)
    given, old = pinned.sha256(), pinned.at(_THERE_MAIN)
    pinned.pushed_by_another("Sample work of another clone")
    pinned.fetch()
    pinned.put_back_there(old)
    _is_red(pinned.story_start(), pinned, _incident(_THERE_MAIN, old, pinned.at(_THERE_MAIN), given, _host_lacks(old)))


# ---------------------------------------------------------------------------
# What cannot be told
# ---------------------------------------------------------------------------

_NO_LISTING = (
    "git cannot list the branches (`git for-each-ref` fails, or does not end in time): run it in a terminal, outside the "
    "session, and mend what it names"
)


@pytest.mark.parametrize("beside", ["alone", "beside-an-open-incident"])
def test_git_that_fails(beside, launch_repository, tmp_path):
    """The branches cannot be listed though the check of the branch passes: a RED that says so, with no incident of its
    own, whose entry holds no tip; and what moved meanwhile is found by the next start that can list them."""
    pinned = _Moved(launch_repository, tmp_path)
    _quiet(pinned.story_start(), pinned)
    held = []
    if beside == "beside-an-open-incident":
        held = [_incident(_MAIN, *pinned.rewrite(), pinned.sha256(), _REWRITTEN)]
        _is_red(pinned.story_start(), pinned, *held)
    given = pinned.sha256()
    _failing_git(pinned, "for-each-ref", 128)
    moved = _incident(_MAIN, *pinned.rewrite(), given, _REWRITTEN)
    seen = pinned.story_start()
    check = _check(None, *held, unread=(_NO_LISTING,))
    assert (seen.code, seen.failing, _checked(seen)) == (1, [_CHECK], check), seen.out["reasons"]
    assert seen.out["reasons"] == [*map(_reason, held), _reason_untold(_NO_LISTING)]
    entry = pinned.starts()[-1]
    assert entry["reds"] == [*({"check": _CHECK, "inputs": incident} for incident in held), {"check": _CHECK, "inputs": check}]
    assert entry["tips"] == {}
    _git_again(pinned)
    _is_red(pinned.story_start(), pinned, *held, moved)
    assert _incidents_of(pinned) == [*held, moved]


@pytest.mark.parametrize("beside", ["alone", "beside-an-open-incident"])
def test_the_git_configuration_cannot_be_read(beside, launch_repository, tmp_path):
    """The check of the branch fails on it, and its RED stands alone, an open incident's left out too: the next start
    tells of that one again."""
    pinned = _Moved(launch_repository, tmp_path)
    _quiet(pinned.story_start(), pinned)
    held = []
    if beside == "beside-an-open-incident":
        held = [_incident(_MAIN, *pinned.rewrite(), pinned.sha256(), _REWRITTEN)]
        _is_red(pinned.story_start(), pinned, *held)
    given, config = pinned.sha256(), pinned.repo / ".git" / "config"
    moved = _incident(_MAIN, *pinned.rewrite(), given, _REWRITTEN)
    sound = config.read_bytes()
    config.write_bytes(sound + b"[sample\n")
    seen = pinned.story_start(story=_FIRST)
    config.write_bytes(sound)
    [line] = _checked(seen)["unread"]
    assert (seen.code, seen.failing, _told(seen)) == (1, ["branch"], []), seen.out["reasons"]
    assert _checked(seen) == _check(None, unread=(line,), ok=True)
    assert line == "git cannot list the branches, so none was judged: the reason on the branch says what fails"
    entry = pinned.starts()[-1]
    assert ([red["check"] for red in entry["reds"]], entry["tips"]) == (["branch"], {})
    _is_red(pinned.story_start(), pinned, *held, moved)


def _cannot_compare(ref: str, old: str, new: str) -> str:
    return (
        f"git cannot compare the commit {old}, at which the branch {ref.removeprefix('refs/heads/')}, {ref}, stood, with {new}, at which "
        "it stands now (`git merge-base` or `git rev-list` fails, or does not end in time): make git run to its end on this repository again"
    )


@pytest.mark.parametrize("case", ["merge-base-that-does-not-run", "rev-list-that-fails"])
def test_two_commits_git_cannot_compare(case, launch_repository, tmp_path):
    """A RED that names the branch and holds no incident of it. Its entry gives no commit to judge from, of that branch or
    of another, and each start after it judges from the one before."""
    pinned = _Moved(launch_repository, tmp_path)
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    gone = _incident(_MAIN, pinned.at(_MAIN), None, given, _GONE)
    pinned.git("branch", "-D", "main")
    merge = pinned.commit_on("HEAD", pinned.commit_on("HEAD", words="Sample side"), words="Sample merge")
    pinned.git("reset", "-q", "--soft", merge)
    word, code = ("merge-base", 127) if case == "merge-base-that-does-not-run" else ("rev-list", 128)
    _failing_git(pinned, word, code)
    seen = pinned.story_start()
    line = _cannot_compare(_EPIC_REF, old, merge)
    check = _check(_tips_now(pinned), gone, unread=(line,))
    assert (seen.code, seen.failing, _checked(seen)) == (1, [_CHECK], check), seen.out["reasons"]
    assert seen.out["reasons"] == [_reason(gone), _reason_untold(line)]
    entry = pinned.starts()[-1]
    assert entry["reds"] == [{"check": _CHECK, "inputs": gone}, {"check": _CHECK, "inputs": check}]
    assert entry["tips"] == _tips_now(pinned)
    _git_again(pinned)
    # Judged from the same commits, by the same entry: the one incident told before is told again, and is no second one.
    _is_red(pinned.story_start(), pinned, gone, _incident(_EPIC_REF, old, merge, given, _MERGED.format(merge)))


# What tells a commit that is not here from a git that fails, and what the twin holds in its place: every error was a no.
_ASKS_FOR_THE_COMMITS = ("if code not in (0, 1) and len(commit) == len(earlier) and all(", "if code == 127 and len(commit) == len(earlier) and all(")


@pytest.mark.parametrize("kernel", ["as-it-is", "seeded-with-every-error-a-no"])
@pytest.mark.parametrize("code", [128, 129, 143])
def test_a_question_git_answers_with_an_error_is_no_answer(code, kernel, launch_repository, tmp_path):
    """A plain commit of a story is no incident where git fails on it, whatever it ends in."""
    pinned = _Moved(launch_repository, tmp_path, _SCRIPTS if kernel == "as-it-is" else _kernel(tmp_path, _ASKS_FOR_THE_COMMITS))
    _quiet(pinned.story_start(), pinned)
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    new = pinned.commit()
    _failing_git(pinned, "merge-base", code)
    seen = pinned.story_start()
    if kernel != "as-it-is":
        _is_red(seen, pinned, _incident(_EPIC_REF, old, new, given, _REWRITTEN))
        return
    line = _cannot_compare(_EPIC_REF, old, new)
    assert (seen.code, seen.failing, seen.out["reasons"]) == (1, [_CHECK], [_reason_untold(line)])
    assert _checked(seen) == _check(_tips_now(pinned), unread=(line,))
    _git_again(pinned)
    _quiet(pinned.story_start(), pinned)


@pytest.mark.parametrize("gone", ["the-commit-it-stood-at", "the-commit-it-is-at"])
def test_a_commit_that_is_not_here_any_more(gone, launch_repository, tmp_path):
    """git ends in an error on it too, and the move is a rewrite all the same: a branch cannot hold what is not here."""
    pinned = _Moved(launch_repository, tmp_path)
    pinned.commit()
    _quiet(pinned.story_start(), pinned)
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    if gone == "the-commit-it-stood-at":
        pinned.git("commit", "-q", "--amend", "--allow-empty", "-m", "Sample work amended")
        new = pinned.at(_EPIC_REF)
    else:
        new = pinned.commit()
        pinned.git("checkout", "-q", "--detach", old)
    lost = old if gone == "the-commit-it-stood-at" else new
    (pinned.repo / ".git" / "objects" / lost[:2] / lost[2:]).unlink()
    seen = pinned.story_start(story=_FIRST)
    incident = _incident(_EPIC_REF, old, new, given, _REWRITTEN)
    assert (_CHECK in seen.failing, _checked(seen)["found"], _checked(seen)["unread"]) == (True, [incident], []), seen.out["reasons"]


# The words of a line on two commits in a shallow repository, after the names of the two.
_IS_SHALLOW = (
    "(this repository is shallow, so the history between the two can be missing here): bring the whole history by `git fetch "
    "--unshallow`, from a remote that has it"
)
_SHALLOW_ASKED = ('    if shallow == "true":\n        raise _Shallow\n', "")


@pytest.mark.parametrize("kernel", ["as-it-is", "seeded-with-no-such-question"])
@pytest.mark.parametrize("case", ["a-plain-forward-move", "a-rewrite", "the-commit-of-the-code-host"])
def test_a_shallow_repository(case, kernel, launch_repository, tmp_path):
    """A fetch with a depth left out the history between two commits, so git says of a plain forward move that the new commit
    does not hold the old one. The start says that this cannot be told, and the next one with the whole history judges it."""
    pinned = _Moved(launch_repository, tmp_path, _SCRIPTS if kernel == "as-it-is" else _kernel(tmp_path, _SHALLOW_ASKED), remote="origin", ahead=case == "a-rewrite")
    _quiet(pinned.story_start(), pinned)
    given, incidents = pinned.sha256(), []
    if case == "the-commit-of-the-code-host":
        ref, (old, new) = _MAIN, pinned.forward()
        # The remote takes the commit from here itself, so that the remote-tracking ref stays (see put_back_there).
        _git_helper().git(pinned.hub, "fetch", "-q", str(pinned.repo), "main:main")
        assert pinned.there() == new != pinned.at(_THERE_MAIN) == old
        _git_helper().git(pinned.elsewhere_clone, "fetch", "-q", "origin")
        _git_helper().git(pinned.elsewhere_clone, "reset", "-q", "--hard", "origin/main")
    else:
        ref, old = _THERE_MAIN, pinned.at(_THERE_MAIN)
        pinned.pushed_by_another("Sample work of another clone", rewrite=case == "a-rewrite")
    there = pinned.pushed_by_another("Sample work of another clone, one further")
    if case == "the-commit-of-the-code-host":
        pinned.git("fetch", "-q", "--depth=1", str(pinned.hub), "main")
        line = f"git cannot tell whether the commit {there}, at which the code host has the branch main, holds {new}, at which the branch main, {_MAIN}, stands now {_IS_SHALLOW}"
        told_as = _host_lacks(there)
    else:
        pinned.fetch("--depth=1")
        new, told_as = pinned.at(_THERE_MAIN), _REWRITTEN
        line = f"git cannot compare the commit {old}, at which the branch main of the remote origin, {ref}, stood, with {new}, at which it stands now {_IS_SHALLOW}"
    assert pinned.git("rev-parse", "--is-shallow-repository") == "true"
    if kernel != "as-it-is":
        _is_red(pinned.story_start(), pinned, _incident(ref, old, new, given, told_as))
        return
    seen = pinned.story_start()
    assert (seen.code, seen.failing, seen.out["reasons"]) == (1, [_CHECK], [_reason_untold(line)])
    assert _checked(seen) == _check(_tips_now(pinned), unread=(line,)) and pinned.starts()[-1]["tips"] == _tips_now(pinned)
    pinned.fetch("--unshallow")
    if case == "a-rewrite":
        incidents = [_incident(ref, old, new, given, _REWRITTEN)]
    if case == "the-commit-of-the-code-host":
        # That fetch moved the remote's copy as well, which the code host explains.
        assert pinned.at(_THERE_MAIN) == there
    _is_red(pinned.story_start(), pinned, *incidents) if incidents else _quiet(pinned.story_start(), pinned)


@pytest.mark.parametrize("damage", ["words-that-are-no-commit", "a-file-this-account-cannot-read"])
@pytest.mark.parametrize("ref", [_MAIN, _EPIC_REF], ids=["a-protected-branch", "the-epic-branch"])
def test_a_branch_file_git_cannot_read(ref, damage, launch_repository, tmp_path):
    """git lists the other branches and ends well, with a warning, so the branch looks gone: the reason hands the warning on."""
    pinned = _Moved(launch_repository, tmp_path)
    _quiet(pinned.story_start(), pinned)
    given, old, file = pinned.sha256(), pinned.at(ref), pinned.repo / ".git" / ref
    if ref == _EPIC_REF:
        pinned.git("checkout", "-q", "--detach")
    if damage == "words-that-are-no-commit":
        file.write_text("sample\n", encoding="utf-8")
    else:
        file.chmod(0)
    seen = pinned.story_start(story=_FIRST)
    why = f"{_GONE if ref == _MAIN else _EPIC_GONE}. Or it is there still, and git cannot read it: `warning: ignoring broken ref {ref}`"
    incident = _incident(ref, old, None, given, why)
    assert (_checked(seen)["found"], _told(seen)) == ([incident], [_reason(incident)]), seen.out["reasons"]


def _a_pipe(path: Path) -> None:
    path.parent.mkdir(exist_ok=True)
    _pipe(path)


def _a_folder(path: Path) -> None:
    path.mkdir(parents=True)


def _a_bad_line(path: Path) -> None:
    path.parent.mkdir(exist_ok=True)
    path.write_text('no entry\n{"schema": 1, "entry": "sample"}\n', encoding="utf-8")


def _closed(path: Path) -> None:
    path.parent.mkdir(exist_ok=True)
    path.write_text('{"schema": 1, "entry": "sample"}\n', encoding="utf-8")
    path.chmod(0)


def _of_a_newer_release(path: Path) -> None:
    path.parent.mkdir(exist_ok=True)
    path.write_text('{"schema": 2, "entry": "sample"}\n', encoding="utf-8")


# Each log a start reads of the operator's rulings, what stands in its place, and words of what is said of it.
_RULINGS_UNREAD = {
    "a-pipe-for-the-rulings": ("rulings_file", _a_pipe, "it is no regular file"),
    "a-folder-for-the-rulings": ("rulings_file", _a_folder, "it is no regular file"),
    "a-line-that-does-not-read-in-the-rulings": ("rulings_file", _a_bad_line, "put its lines back as UCG wrote them"),
    "rulings-of-a-newer-release": ("rulings_file", _of_a_newer_release, "a newer UCG release wrote"),
    "rulings-this-account-cannot-read": ("rulings_file", _closed, "it cannot be read (Permission denied); make the file readable by this account"),
    "a-pipe-for-the-step-log": ("step_log", _a_pipe, "it is no regular file"),
    "a-line-that-does-not-read-in-the-step-log": ("step_log", _a_bad_line, "mend or remove that line"),
}


@pytest.mark.parametrize("case", list(_RULINGS_UNREAD))
def test_rulings_that_do_not_read(case, launch_repository, tmp_path):
    """Beside an incident, each one stays open and the file is named; no new step is judged, since a ruling may say where
    from, and the entry gives none to judge from. With no incident on record, neither log is read."""
    if case == "rulings-this-account-cannot-read" and os.geteuid() == 0:
        pytest.skip("the superuser reads it all the same")
    pinned = _Moved(launch_repository, tmp_path)
    name, put, words = _RULINGS_UNREAD[case]
    path = getattr(pinned, name)
    put(path)
    # A step log that does not read stops a start for its count of failed rounds: a call that starts none is not stopped.
    seen = pinned.story_start("--no-start")
    assert (seen.code, _checked(seen)) == (0, _check(_tips_now(pinned)))
    shutil.rmtree(path) if path.is_dir() else path.unlink()
    _quiet(pinned.story_start(), pinned)
    incident = _incident(_MAIN, *pinned.rewrite(), pinned.sha256(), _REWRITTEN)
    _is_red(pinned.story_start(), pinned, incident)
    given = pinned.sha256()
    put(path)
    later = _incident(_MAIN, *pinned.rewrite(), given, _REWRITTEN)
    seen = pinned.story_start()
    [line] = _checked(seen)["unread"]
    assert str(path) in line and words in line, line
    check = _check(_tips_now(pinned), incident, unread=(line,))
    assert (seen.code, seen.failing, _checked(seen)) == (1, [_CHECK], check)
    assert _told(seen) == seen.out["reasons"][:2] == [_reason(incident), _reason_untold(line)]
    assert "tip ruling" not in _told(seen)[1] and len(seen.out["reasons"]) == (3 if name == "step_log" else 2)
    assert pinned.starts()[-1]["reds"] == [{"check": _CHECK, "inputs": incident}, {"check": _CHECK, "inputs": check}]
    shutil.rmtree(path) if path.is_dir() else path.unlink()
    _is_red(pinned.story_start(), pinned, incident, later)


def test_a_line_cut_off_at_the_end_of_the_rulings(launch_repository, tmp_path):
    """What a write that was cut off left is no ruling, and keeps nothing from being read."""
    pinned = _Moved(launch_repository, tmp_path)
    _quiet(pinned.story_start(), pinned)
    incident = _incident(_MAIN, *pinned.rewrite(), pinned.sha256(), _REWRITTEN)
    _is_red(pinned.story_start(), pinned, incident)
    pinned.rulings_file.write_bytes(b'{"after_sha256":"')
    seen = pinned.story_start()
    assert (seen.failing, _checked(seen)) == ([_CHECK], _check(_tips_now(pinned), incident))
    assert seen.err.startswith("note: ") and str(pinned.rulings_file) in seen.err


def test_a_branch_name_no_command_line_can_hold(launch_repository, tmp_path):
    pinned = _Moved(launch_repository, tmp_path)
    pinned.edit(lambda entry: entry["protected_branches"].update({"sample\0": None}))
    seen = pinned.story_start()
    assert (seen.failing, _checked(seen)) == ([_CHECK], _check(None, unread=(_NO_LISTING,)))


def test_no_segment_record_that_reads(launch_repository, tmp_path):
    """There is no segment whose tips could be told: the check says so, and leaves the RED to the check of the pin."""
    pinned = _Moved(launch_repository, tmp_path)
    record = pinned.state_root / "segments" / pinned.segment / "segment.jsonl"
    record.write_text("no entry\n" + record.read_text(encoding="utf-8"), encoding="utf-8")
    # A start that records itself stops at that record, and prints no check at all.
    seen = pinned.story_start("--no-start")
    line = f"no segment record under {pinned.state_root} can be read"
    assert seen.code == 1 and _CHECK not in seen.failing and _told(seen) == [], seen.out["reasons"]
    assert _checked(seen) == _check(None, unread=(line,), ok=True)
    # Nor is any record lost: there is no segment to read one of.
    assert _record_check(seen) == {**_record_read(pinned), "record": None}


def test_two_things_that_cannot_be_told(launch_repository, tmp_path):
    """The branches are not listed and the rulings do not read: one reason holds a line for each."""
    pinned = _Moved(launch_repository, tmp_path)
    _quiet(pinned.story_start(), pinned)
    incident = _incident(_MAIN, *pinned.rewrite(), pinned.sha256(), _REWRITTEN)
    _is_red(pinned.story_start(), pinned, incident)
    _failing_git(pinned, "for-each-ref", 128)
    _a_pipe(pinned.rulings_file)
    seen = pinned.story_start()
    [_first, line] = _checked(seen)["unread"]
    assert str(pinned.rulings_file) in line and _checked(seen) == _check(None, incident, unread=(_NO_LISTING, line))
    assert seen.out["reasons"] == [_reason(incident), _reason_untold(_NO_LISTING, line)]


# Each way a record keeps a start from telling where a branch stood, some of them with the starts of the segment still in it.
_NOTHING_TO_COMPARE = {
    "a-record-that-is-gone": (lambda pinned: pinned.tip_file.unlink(), "it is gone"),
    "a-record-with-no-segment-open-entry": (
        lambda pinned: pinned.tip_file.write_text("".join(_line(entry) for entry in pinned.starts()), encoding="utf-8"),
        _NO_OPENING,
    ),
    "a-record-with-that-entry-of-another-kind": (lambda pinned: pinned.edit(lambda entry: entry.update(entry="sample")), _NO_OPENING),
    "a-record-that-does-not-read": (
        lambda pinned: pinned.tip_file.write_text("no entry\n" + pinned.tip_file.read_text(encoding="utf-8"), encoding="utf-8"),
        _NOT_WHOLE.format(1),
    ),
    "a-pipe": (lambda pinned: (pinned.tip_file.unlink(), _pipe(pinned.tip_file)), "it is no regular file"),
}


@pytest.mark.parametrize("recorded", [True, False], ids=["a-start", "a-call-that-records-nothing"])
@pytest.mark.parametrize("case", list(_NOTHING_TO_COMPARE))
def test_a_tip_record_nothing_is_compared_with(case, recorded, launch_repository, tmp_path):
    """The check judges no branch and adds no RED of its own beside the one of the lost record."""
    pinned = _Moved(launch_repository, tmp_path)
    _quiet(pinned.story_start(), pinned)
    pinned.rewrite()
    damage, why = _NOTHING_TO_COMPARE[case]
    damage(pinned)
    _is_lost(pinned.story_start(*(() if recorded else ("--no-start",))), pinned, why)


def test_a_tip_record_this_account_cannot_read(launch_repository, tmp_path):
    if os.geteuid() == 0:
        pytest.skip("the superuser reads it all the same")
    pinned = _Moved(launch_repository, tmp_path)
    pinned.rewrite()
    pinned.tip_file.chmod(0)
    seen = pinned.story_start("--no-start")
    pinned.tip_file.chmod(0o600)
    _is_lost(seen, pinned, "it cannot be read (Permission denied)")


def test_an_incident_in_a_record_with_no_segment_open_entry(launch_repository, tmp_path):
    """Nothing is judged there, and an incident it holds is not told: the record that held it is lost."""
    pinned = _Moved(launch_repository, tmp_path)
    incident = _incident(_MAIN, *pinned.rewrite(), pinned.sha256(), _REWRITTEN)
    _is_red(pinned.story_start(), pinned, incident)
    pinned.tip_file.write_text("".join(_line(entry) for entry in pinned.starts()), encoding="utf-8")
    pinned.git("commit", "-q", "--amend", "--allow-empty", "-m", "Sample work, written again")
    _is_lost(pinned.story_start(), pinned, _NO_OPENING)


# Each field of an entry that a hand has given another shape, and what a start that reads it finds, a move of `main` made
# after that entry and one before it.
_ILL_TYPED = {
    "no-list-of-reds": lambda entry: entry.update(reds=None),
    "a-red-that-is-no-object": lambda entry: entry.update(reds=["sample"]),
    "a-red-of-the-check-with-no-incident": lambda entry: entry.update(reds=[{"check": _CHECK, "inputs": None}]),
    "an-incident-that-lacks-a-field": lambda entry: entry["reds"][0]["inputs"].pop("why"),
    "an-incident-whose-words-are-no-text": lambda entry: entry["reds"][0]["inputs"].update(why=5),
    "an-incident-whose-ref-is-no-text": lambda entry: entry["reds"][0]["inputs"].update(ref=["sample"]),
    "an-incident-whose-commit-is-no-text": lambda entry: entry["reds"][0]["inputs"].update(to=5),
    "tips-that-are-no-object": lambda entry: entry.update(tips=["sample"]),
    "a-tip-that-is-no-text": lambda entry: entry["tips"].update({"main": 5}),
    "a-tip-that-is-no-commit": lambda entry: entry["tips"].update({"main": "sample\0"}),
    "a-tip-that-is-cut-short": lambda entry: entry["tips"].update({"main": entry["tips"]["main"][:12]}),
}


@pytest.mark.parametrize("case", list(_ILL_TYPED))
def test_ill_typed_fields(case, launch_repository, tmp_path):
    """An entry whose REDs or tips do not read as UCG writes them is one that judged nothing: the start judges from the
    entry before it."""
    pinned = _Moved(launch_repository, tmp_path)
    given = pinned.sha256()
    incident = _incident(_MAIN, *pinned.rewrite(), given, _REWRITTEN)
    pinned.story_start()
    pinned.edit(_ILL_TYPED[case], at=-1)
    _is_red(pinned.story_start(), pinned, incident)


# Each field of the segment-open entry that a hand has given another shape, and whether a start still judges `main` by it.
_ILL_TYPED_AT_THE_LAUNCH = {
    "an-epic-branch-that-is-no-object": (lambda entry: entry.update(epic_branch=_EPIC_BRANCH), False),
    "protected-branches-that-are-no-object": (lambda entry: entry.update(protected_branches=["main"]), False),
    "an-epic-branch-with-no-name": (lambda entry: entry["epic_branch"].update(name=["sample"]), True),
    "remote-tracking-refs-that-are-no-object": (lambda entry: entry.update(remote_tracking=["sample"]), True),
    "further-epic-branches-that-are-no-object": (lambda entry: entry.update(further_epic_branches=["sample"]), True),
    "an-entry-of-another-kind": (lambda entry: entry.update(entry="sample-open"), False),
}


@pytest.mark.parametrize("case", list(_ILL_TYPED_AT_THE_LAUNCH))
def test_ill_typed_fields_of_the_segment_open_entry(case, launch_repository, tmp_path):
    """One with no branches as the launch writes them is no such entry, so the record is lost; a field that says less leaves
    the rest as it is."""
    pinned = _Moved(launch_repository, tmp_path, remote="origin")
    change, judged = _ILL_TYPED_AT_THE_LAUNCH[case]
    pinned.edit(change)
    given = pinned.sha256()
    incident = _incident(_MAIN, *pinned.rewrite(), given, _REWRITTEN)
    pinned.pushed_by_another("Sample work of another clone")
    old = pinned.at(_THERE_MAIN)
    pinned.fetch()
    pinned.put_back_there(old)
    there = _incident(_THERE_MAIN, old, pinned.at(_THERE_MAIN), given, _host_lacks(old))
    seen = pinned.story_start()
    if judged:
        # The first sight of a remote-tracking ref the entry does not tell of is no move.
        _is_red(seen, pinned, *([incident, there] if "remote-tracking" not in case else [incident]))
        return
    _is_lost(seen, pinned, _NO_OPENING)


# ---------------------------------------------------------------------------
# The rest of a start
# ---------------------------------------------------------------------------


def test_a_pin_mismatch_beside_a_move(launch_repository, tmp_path):
    pinned = _Moved(launch_repository, tmp_path)
    _quiet(pinned.story_start(), pinned)
    incident = _incident(_MAIN, *pinned.rewrite(), pinned.sha256(), _REWRITTEN)
    with open(pinned.repo / "_bmad" / "tea" / "config.yaml", "a", encoding="utf-8") as out:
        out.write("sample: changed\n")
    seen = pinned.story_start()
    assert seen.failing == ["pin", _CHECK], seen.out["reasons"]
    pin, moved = seen.out["reasons"]
    assert pin.startswith("pin-mismatch: ") and moved == _reason(incident)
    assert [red["check"] for red in pinned.starts()[-1]["reds"]] == ["pin", _CHECK]


def test_the_reasons_stand_with_the_operators(launch_repository, tmp_path):
    """After the session's mods, before the form of the hooks and what the run itself fixes: each move, then what could
    not be told."""
    pinned = _Moved(launch_repository, tmp_path)
    pinned.env = {**pinned.env, "CLAUDE_CONFIG_DIR": str(tmp_path / "sample-claude-config")}
    [run] = [printed["run"] for printed in _printed(pinned.launched(pinned.call()).done.stdout)]
    _quiet(pinned.story_start(), pinned)
    mod = tmp_path / "sample-claude-config" / "dev-mods" / run["session_id"] / "sample-mod"
    mod.mkdir(parents=True)
    given, old = pinned.sha256(), pinned.at(_EPIC_REF)
    gone = _incident(_MAIN, pinned.at(_MAIN), None, given, _GONE)
    pinned.git("branch", "-D", "main")
    new = pinned.commit()
    settings = pinned.repo / ".claude" / "settings.local.json"
    held = json.loads(settings.read_text(encoding="utf-8"))
    held["hooks"]["Stop"][0]["hooks"][0]["command"] = _eight_x_command("budget_stop.py")
    settings.write_text(json.dumps(held), encoding="utf-8")
    _failing_git(pinned, "merge-base", 127)
    seen = pinned.story_start()
    assert seen.failing == ["hooks", "pin", "session_mods", _CHECK], seen.out["reasons"]
    pin, mods, moved, untold, form = seen.out["reasons"]
    assert pin.startswith("pin-mismatch: ") and mods.startswith("hook-silencer: ") and form.startswith("UCG hook command")
    assert (moved, untold) == (_reason(gone), _reason_untold(_cannot_compare(_EPIC_REF, old, new)))


@pytest.mark.parametrize("how", ["with-no-start", "with-no-story"])
def test_a_call_that_records_nothing(how, launch_repository, tmp_path):
    pinned = _Moved(launch_repository, tmp_path)
    incident = _incident(_MAIN, *pinned.rewrite(), pinned.sha256(), _REWRITTEN)
    held = pinned.tip_file.read_bytes()
    seen = pinned.story_start("--no-start") if how == "with-no-start" else pinned.story_start(story=None)
    _is_red(seen, pinned, incident, recorded=False)
    assert pinned.tip_file.read_bytes() == held


def test_a_call_with_no_slot_is_judged_all_the_same(launch_repository, tmp_path):
    """The check asks for the pin's place alone: what a session did to its hooks hides no move."""
    pinned = _Moved(launch_repository, tmp_path)
    incident = _incident(_MAIN, *pinned.rewrite(), pinned.sha256(), _REWRITTEN)
    done = pinned.session(pinned.command(pinned.words_of())).done
    out = json.loads(done.stdout)
    slot, moved = out["reasons"]
    assert "found no fresh handoff slot" in slot and moved == _reason(incident)
    assert out["checks"][_CHECK] == _check(_tips_now(pinned), incident) and len(pinned.entries()) == 1


_LOGS_ITS_CALLS = """\
#!/bin/sh
echo "$*" >> '{log}'
exec '{git}' "$@"
"""


def test_a_repository_no_launch_pinned(launch_repository, tmp_path):
    """Not asked, and git is asked for no branch."""
    fixture, log = launch_repository, tmp_path / "sample-git-calls"
    path = fixture.bin / "git"
    path.unlink()
    path.write_text(_LOGS_ITS_CALLS.replace("{log}", str(log)).replace("{git}", _git_helper().git_path()), encoding="utf-8")
    path.chmod(0o755)
    impl = "{project-root}/_bmad-output/implementation-artifacts"
    words = [str(_SCRIPTS / "preflight_check.py"), "--project-root", str(fixture.repo), "--impl-artifacts", impl, "--assert-armed"]
    done = subprocess.run([sys.executable, *_KERNEL_FLAGS, *words], cwd=fixture.repo, env=fixture.env, capture_output=True, text=True, timeout=120)
    checks = json.loads(done.stdout)["checks"]
    assert checks.get(_CHECK) == _check(None, asked=False), done.stderr
    # No segment has a tip record there, so none is lost.
    assert checks[_LOST_CHECK] == {"kind": _LOST_KIND, "record": None, "unread": None, "ok": True}
    calls = log.read_text(encoding="utf-8")
    assert "rev-parse" in calls and "for-each-ref" not in calls and "merge-base" not in calls


def test_a_pin_that_cannot_be_told(launch_repository, tmp_path):
    """Whether there is a pin at all cannot be told: the check fails, and the reason on the pin says why."""
    fixture, env = launch_repository, {**launch_repository.env, "ULTRACODE_STATE_ROOT": "sample/relative"}
    impl = "{project-root}/_bmad-output/implementation-artifacts"
    words = [str(_SCRIPTS / "preflight_check.py"), "--project-root", str(fixture.repo), "--impl-artifacts", impl, "--assert-armed"]
    done = subprocess.run([sys.executable, *_KERNEL_FLAGS, *words], cwd=fixture.repo, env=env, capture_output=True, text=True, timeout=120)
    out = json.loads(done.stdout)
    pin = out["checks"]["pin"]
    assert pin["asked"] is True and "not an absolute path" in pin["unread"], pin
    assert out["checks"].get(_CHECK) == _check(None, unread=(pin["unread"],))
    assert not any(reason.startswith(_KIND) for reason in out["reasons"])


def test_a_run_that_moves_its_own_branch_raises_none(launch_repository, tmp_path):
    """A run as it goes: its launch makes the Epic branch, the commit before its first story clears the tree, and each
    story commits."""
    pinned = _Moved(launch_repository, tmp_path, branch=False)
    (pinned.repo / "sample.txt").write_text("sample work left in the tree\n", encoding="utf-8")
    pinned.git("add", "sample.txt")
    remediate = pinned.call([str(pinned.script.with_name("remediation_commit.py"))])
    pinned.launched(pinned.call(), remediate, pinned.call(pinned.words_of()))
    kinds = [entry["entry"] for entry in pinned.entries()]
    assert kinds == ["segment-open", "branch-creation", "remediation", "story-start"], kinds
    assert (pinned.starts()[-1]["reds"], pinned.starts()[-1]["tips"][_EPIC_BRANCH]) == ([], pinned.at(_EPIC_REF))
    for story in (_SECOND, _THIRD):
        pinned.commit()
        pinned.commit("Sample fix")
        _quiet(pinned.story_start(story=story), pinned)
    assert pinned.at(_EPIC_REF) != pinned.at(_MAIN) and _incidents_of(pinned) == []
