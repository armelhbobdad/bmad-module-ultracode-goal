#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the launch of a UCG run, `run_launch.py`.

On a repository a segment launch pinned, the launch takes the handoff slot
UCG's guard wrote for its own call and records which session and which `claude`
process the run is: one run record, `runs/<run id>.json` under the state root,
and one launch entry in the run-history chain of the git common dir. It closes
each open run whose process is gone, and refuses with nothing written where it
finds no slot. Before it records the run it puts the checkout on the Epic
branch, which it creates where it is absent.

- `test_writes_run_record_and_chain`: every field of the record and of the
  launch entry, for each profile and each mode, and the JSON it prints.
- `test_checkout_is_the_top_of_the_one_it_ran_in`: launched from a subfolder of
  a linked worktree, the record names that worktree's top.
- `test_no_handoff_refused`: a launch the guard never saw exits 1, prints
  nothing on stdout and changes no file of the repository, its common dir
  among them, or under the state root's base.
- `test_no_handoff_twin`: a copy of the kernel with the slot test taken out
  writes a run record with an empty session id, and the check above fails for
  it, where it holds for the copy as it was.
- `test_no_argument_names_a_session`: a launch given a session id exits 2,
  writes nothing and leaves its slot.
- `test_arguments_it_does_not_take`: so does one with no Epic id, profile or
  mode, or with one of another name.
- `test_refusal_gives_both_ways_out`: one message holds both ways out, the
  cause of a launch sent through the `PowerShell` tool with its own, and
  everything the next test asks for.
- `test_refusal_prints_what_it_saw`: the platform, the Claude Code version, the
  pid and the name of each process walked, the keys of the fresh slots and of
  no stale one, where to report it and the way back; and, in the line it asks
  to report, no path and no word of a command line.
- `test_headless_sticky`: a session a run record of the segment names as
  headless, by its session id or by its process, is recorded headless by a
  later launch that claims attended.
- `test_headless_named_once_is_enough`: so it is where the run record alone, or
  the launch entry alone, still names it.
- `test_attended_where_no_record_of_the_segment_says_headless`: the session's
  own attended run, another session's headless run, a process that had the same
  pid or the same start time alone, and a headless run of another segment
  change nothing.
- `test_second_run_not_refused`: a launch while the process of another run still
  runs goes through, both records stand, and no run is closed.
- `test_gone_run_closed`: an open run whose process is gone, its pid used again
  by another process included, gets one run-end entry, reason `session-gone`.
- `test_record_lost_closed`: the same for a run whose record is missing, cannot
  be read or differs from its launch entry, reason `record-lost`, and the
  launch goes on.
- `test_nothing_else_is_closed`: a lost record whose process runs, a process
  that cannot be decided, and an entry that is no launch entry.
- `test_record_outside_tree_and_pin`: the record lies outside the work tree,
  and no manifest input reads otherwise after the launch.
- `test_creates_epic_branch_with_entry`: with no Epic branch, the launch
  creates it at the run's base, switches to it and appends one creation entry to
  the tip record, with the branch's name and tip. The base is the tip of the
  protected branch HEAD is on, the one protected branch the repository has where
  HEAD is on another branch or on none, or the branch `--base` names; never the
  other branch HEAD is on.
- `test_epic_branch_takes_the_default_name`: where the segment record holds no
  prefix, the branch has the default one.
- `test_epic_branch_that_exists_is_only_switched_to`: one that exists keeps its
  tip and gets no creation entry, whatever `--base` names; nor does one at the
  very commit the checkout is on, which the launch switches to all the same.
- `test_refused_where_the_base_is_not_known`: with HEAD on another branch and
  two protected branches, or none, or with a `--base` that names no commit, the
  launch exits 1, names `--base` and writes nothing.
- `test_refused_where_git_cannot_switch`: so does one whose checkout git cannot
  move, with git's own words.
- `test_branch_made_beside_a_failing_hook_keeps_its_entry`: where the
  repository's own hook fails after git made the branch, the branch has its
  entry and no run is recorded, and the same launch made again goes through.
- `test_branch_comes_before_the_run`: a launch that cannot write its launch
  entry leaves the branch with its entry, and no run.
- `test_launch_entry_comes_before_the_record`: a launch that cannot write its
  record exits 1, its launch entry written, and a later one closes that run.
- `test_refused_where_the_records_cannot_be_read`: no segment, no pin or no
  run-history chain that reads exits 1 and writes no record and no entry.
- `test_refused_where_no_record_can_lie`: so does a launch outside a repository,
  and one whose state root cannot be placed.
- `test_two_launches_in_one_second_get_two_ids` and
  `test_waits_for_another_launch`: two launches mix nothing up.
- `test_end_recomputes_outcome`: `--end` appends a closing entry to the tip
  record, with the outcome of the last story the session's run started, and a
  run-end entry to the chain, and writes nothing else. The outcome is the one
  the story's gate files give under the profile the run record holds,
  `unreadable` where they give none. One case each for the run it ends, the
  story it names, the segment it writes in and the project root it reads from.
- `test_end_records_what_a_story_start_would`: the same outcome, word for word,
  as the one a story start records.
- `test_end_without_run_is_noop`: from a session with no open run, on a
  repository no launch pinned and outside any, it exits 0 and changes no file.
- `test_end_names_new_session`: what it prints names the way out of the run
  rules, and that way leaves them, where a resumed or a cleared session stays.
- `test_end_refused_writes_nothing` and
  `test_end_refused_in_a_repository_it_cannot_read`: with no slot while a run is
  open, or with a record or a repository it cannot read, it exits 1.
- `test_end_cut_off_is_made_again`: the closing entry comes first, and an end
  made again after it ends the run.
- `test_end_takes_no_argument_of_a_launch`.
- `test_end_waits_for_a_launch_that_closes_its_run`: an end beside a launch that
  closes its run writes no second end.
- `test_gone_run_outcome_recomputed`: the launch that finds a run's process gone
  leaves the closing entry `--end` would have left, under the gone run's own
  profile, in the segment it was last in, read before the launch moves the
  checkout; a run whose record is lost has an unreadable outcome.
- `test_gone_runs_closed_by_one_launch`: each with its own story, and one that
  started none with no closing entry.
- `test_gone_run_whose_tip_record_does_not_read_is_closed`: that launch goes on,
  and says which run has no closing entry.
- `test_refused_launch_closes_no_gone_run`: a launch that refuses writes neither
  entry, and says nothing of a close. The seeded case is one that goes on.
- `test_preflight_stage_makes_the_launch_call`: the Preflight stage makes the
  call once, with the arguments the script takes, in its remediation pass.

A process named `claude` that the test starts stands in for Claude Code
(`stand_in_claude.py`), and each call goes through the guard the segment launch
armed. Every launch runs on the shared launch fixture, `launch_repository` in
`conftest.py`; a mutated copy of the kernel is built in a temporary folder.
Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_TESTS = _SCRIPTS / "tests"
_SCRIPT = "run_launch.py"
_KERNEL_FLAGS = ("-I", "-S", "-B")
_EPIC = "61"
_UTC = "%Y-%m-%dT%H:%M:%SZ"
_STAMP = "%Y%m%dT%H%M%SZ"
# The version the shared fixture's stand-in `claude` prints.
_CLAUDE_CODE = "2.1.295"
_RUN_ID = re.compile(r"epic-61-\d{8}T\d{6}Z")
# The consumer's test for a call with no slot to take, and the twin's, which finds one always.
_NO_SLOT_TEST = "    if not session_id:\n"
_ALWAYS_A_SLOT = "    if False:\n"
_TRACKER = "https://github.com/armelhbobdad/bmad-module-ultracode-goal/issues"


def _stand_in():
    if str(_TESTS) not in sys.path:
        sys.path.insert(0, str(_TESTS))
    import stand_in_claude

    return stand_in_claude


def _git_helper():
    if str(_TESTS) not in sys.path:
        sys.path.insert(0, str(_TESTS))
    import ucg_git

    return ucg_git


def _copy_of_scripts(root: Path) -> Path:
    copy = root / "scripts"
    shutil.copytree(_SCRIPTS, copy, ignore=shutil.ignore_patterns("__pycache__", "tests"))
    return copy


# Starts another stand-in session from inside a call, so the session around it stays alive meanwhile.
_ELSEWHERE = """\
import os
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
import stand_in_claude

done = stand_in_claude.session(Path(sys.argv[2]), Path(sys.argv[3]), dict(os.environ), sys.argv[4]).done
sys.stderr.write(done.stderr)
sys.exit(done.returncode)
"""


class _Pinned:
    """A repository a segment launch pinned from the scripts folder `scripts`, on its Epic branch (on `main`, with no
    Epic branch, where `branch` is false), and the calls a session makes there. `values` are the run values the segment
    launch recorded, none where it is None."""

    def __init__(self, fixture, tmp_path: Path, scripts: Path = _SCRIPTS, *, branch: bool = True, values: dict | None = None):
        args = () if values is None else ("--workflow-values", json.dumps(values))
        done = fixture.run(script=scripts / "preflight_check.py", args=args)
        assert done.returncode == 0, done.stderr
        launch = json.loads(done.stdout)["launch"]
        if branch:
            _git_helper().git(fixture.repo, "checkout", "-q", "-b", f"ultracode/epic-{_EPIC}")
        self.fixture, self.repo, self.tmp_path = fixture, fixture.repo, tmp_path
        self.script = scripts / _SCRIPT
        self.start, self.segment = launch["interpreter"]["start_path"], launch["segment"]
        self.slots = _stand_in().slots_folder(fixture.repo)
        self.runs, self.state_root = self.slots.parent, self.slots.parents[1]
        self.copies = fixture.repo / ".git" / "ucg"
        self.chain_file = self.copies / "run-history.jsonl"
        # The variable a kernel script never reads, naming another session.
        self.env = dict(fixture.env, CLAUDE_CODE_SESSION_ID="another-session")
        settings = json.loads((fixture.repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
        self.hook = settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"]

    def words(self, *more: str, mode: str = "attended", profile: str = "light") -> list[str]:
        """The words of a launch from the script path onward, `more` last."""
        return [str(self.script), "--epic", _EPIC, "--profile", profile, "--mode", mode, *more]

    def command(self, words: list[str]) -> str:
        return shlex.join([self.start, *_KERNEL_FLAGS, *words])

    def guard(self, words: list[str], cwd: Path | None = None, **changed) -> str:
        """The shell text that runs the armed guard on a Bash call of the launch `words`, as Claude Code does before
        the call: CLAUDE_PID names the process the shell that runs this text was started by."""
        event = self.tmp_path / f"sample-event-{len(list(self.tmp_path.glob('sample-event-*')))}"
        event.write_text(json.dumps(_stand_in().hook_input(self.command(words), cwd or self.repo, **changed)), encoding="utf-8")
        return f"CLAUDE_PID=$PPID /bin/sh -c {shlex.quote(self.hook)} < {shlex.quote(str(event))}"

    def call(self, words: list[str] | None = None, cwd: Path | None = None, **changed) -> str:
        """The shell text of one tool call of a session: the guard on the launch `words`, its hook input changed by
        `changed`, then the launch, from `cwd` (the repository's top when None)."""
        words = self.words() if words is None else words
        where = shlex.quote(str(cwd or self.repo))
        return f"{self.guard(words, cwd, **changed)} && (cd {where} && {self.command(words)})"

    def elsewhere(self, text: str) -> str:
        """The shell text that runs `text` in another session, while the session this runs in waits for it."""
        return shlex.join([sys.executable, "-c", _ELSEWHERE, str(_TESTS), str(self.tmp_path), str(self.repo), text])

    def session(self, *texts: str, edit: str = ""):
        """One session that makes the calls `texts` one after the other, and ends."""
        return _stand_in().session(self.tmp_path, self.repo, self.env, " && ".join(texts), edit=edit)

    def launched(self, *texts: str, **options):
        """`session`, every call of which must succeed."""
        seen = self.session(*texts, **options)
        assert seen.done.returncode == 0, (seen.done.stdout, seen.done.stderr)
        return seen

    def records(self) -> dict[str, dict]:
        """Every run record by its file's name."""
        if not self.runs.is_dir():
            return {}
        return {path.name: json.loads(path.read_text(encoding="utf-8")) for path in sorted(self.runs.glob("*.json"))}

    def chain(self) -> list[dict]:
        """Every entry of the run-history chain, in order."""
        if not self.chain_file.exists():
            return []
        return [json.loads(line) for line in self.chain_file.read_text(encoding="utf-8").splitlines()]

    def created(self) -> list[dict]:
        """Every entry of the segment's tip record after the one the segment launch wrote."""
        lines = (self.state_root / "tip" / f"{self.segment}.jsonl").read_text(encoding="utf-8").splitlines()
        opened, *rest = [json.loads(line) for line in lines]
        assert opened["entry"] == "segment-open"
        return rest

    def on(self) -> tuple[str, str]:
        """The branch the checkout is on, `HEAD` where it is on none, and the commit."""
        git = _git_helper().git
        return git(self.repo, "rev-parse", "--abbrev-ref", "HEAD").strip(), git(self.repo, "rev-parse", "HEAD").strip()

    def tips(self) -> dict[str, str]:
        """The commit each branch of the repository points at."""
        lines = _git_helper().git(self.repo, "for-each-ref", "--format=%(refname:lstrip=2) %(objectname)", "refs/heads").splitlines()
        return dict(line.split(" ") for line in lines)

    def branch_of_its_own(self, name: str) -> str:
        """Make the branch `name` off the commit the checkout is on, with one commit of its own that holds `sample.txt`
        alone, and stay on it; that commit."""
        git = _git_helper().git
        git(self.repo, "switch", "-q", "-c", name)
        (self.repo / "sample.txt").write_text(f"on {name}\n", encoding="utf-8")
        git(self.repo, "add", "sample.txt")
        git(self.repo, "commit", "-q", "-m", f"Sample work on {name}")
        return self.on()[1]

    def checkout_hook(self, log: Path, exit_code: int) -> None:
        """A `post-checkout` hook that appends a line to `log`, then exits `exit_code`."""
        hook = self.repo / ".git" / "hooks" / "post-checkout"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text(f"#!/bin/sh\necho ran >> '{log}'\necho sample hook words >&2\nexit {exit_code}\n", encoding="utf-8")
        hook.chmod(0o755)

    def change(self, *, record: bool = True, **fields) -> None:
        """Set `fields` in every entry of the chain that has them and, with `record`, in every run record."""
        if record:
            for name, held in self.records().items():
                (self.runs / name).write_text(json.dumps(dict(held, **fields)), encoding="utf-8")
        entries = [{key: fields.get(key, value) for key, value in entry.items()} for entry in self.chain()]
        self.chain_file.write_text("".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8")

    def files(self) -> dict[str, bytes]:
        """Every file and folder of the repository, its common dir among them, and under the state root's base, with
        what each file holds."""
        paths = [path for root in (self.repo, self.fixture.state_base) for path in [root, *sorted(root.rglob("*"))]]
        return {str(path): path.read_bytes() if path.is_file() else b"" for path in paths}


def _time_in(record: dict, before: datetime) -> str:
    """The time `record` carries, which must lie between `before` and now."""
    written = datetime.strptime(record["written_at"], _UTC).replace(tzinfo=timezone.utc)
    assert before.replace(microsecond=0) <= written <= datetime.now(timezone.utc)
    return record["written_at"]


def _run_ends(chain: list[dict]) -> list[tuple[str, str]]:
    """The run and the reason of each run-end entry of `chain`."""
    return [(entry["run_id"], entry["reason"]) for entry in chain if entry["entry"] == "run-end"]


# ---------------------------------------------------------------------------
# The run record and the launch entry
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(("profile", "mode"), [("light", "attended"), ("production", "headless")])
def test_writes_run_record_and_chain(profile, mode, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    before = datetime.now(timezone.utc)
    seen = pinned.launched(pinned.call(pinned.words(mode=mode, profile=profile)))
    [(name, record)] = pinned.records().items()
    run_id = record["run_id"]
    assert _RUN_ID.fullmatch(run_id) and name == f"{run_id}.json"
    assert before.strftime(_STAMP) <= run_id.rpartition("-")[2] <= datetime.now(timezone.utc).strftime(_STAMP)
    written_at = _time_in(record, before)
    assert record == {
        "schema": 1,
        "run_id": run_id,
        "segment": pinned.segment,
        "epic": _EPIC,
        "session_id": _stand_in().SESSION_ID,
        "pid": seen.pid,
        "start_time": seen.start_time,
        "checkout": os.path.realpath(pinned.repo),
        "mode": mode,
        "claude_code_version": _CLAUDE_CODE,
        "gate_profile": profile,
        "written_at": written_at,
    }
    assert pinned.chain() == [
        {
            "schema": 1,
            "entry": "run-launch",
            "run_id": run_id,
            "segment": pinned.segment,
            "session_id": _stand_in().SESSION_ID,
            "pid": seen.pid,
            "start_time": seen.start_time,
            "mode": mode,
            "pin_digest": json.loads((pinned.copies / "pin.json").read_text(encoding="utf-8"))["pin_digest"],
            "written_at": written_at,
        }
    ]
    name, tip = pinned.on()
    branch = {"name": name, "tip": tip, "created": False}
    assert json.loads(seen.done.stdout) == {"run": record, "closed": [], "epic_branch": branch}
    assert _stand_in().slots(pinned.slots) == {}


def test_checkout_is_the_top_of_the_one_it_ran_in(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    # One checkout at a time can be on the Epic branch, and this run's is the worktree.
    _git_helper().git(pinned.repo, "switch", "-q", "main")
    worktree = tmp_path / "sample-worktree"
    _git_helper().git(pinned.repo, "worktree", "add", "-q", "--detach", str(worktree))
    subfolder = worktree / "sample-folder"
    subfolder.mkdir()
    pinned.launched(pinned.call(cwd=subfolder))
    [record] = pinned.records().values()
    assert record["checkout"] == os.path.realpath(worktree)


# ---------------------------------------------------------------------------
# The Epic branch
# ---------------------------------------------------------------------------

# The run values the segment record holds in these cases: neither is the default.
_VALUES = {"epic_branch_prefix": "sample-epic/", "protected_branches": ["main", "sample-release"]}
_BRANCH = f"sample-epic/{_EPIC}"

# The branch the checkout is on when the launch starts (None for none), whether the repository holds the second
# protected branch, the branch `--base` names, and the branch whose tip the Epic branch starts at.
_STARTS = {
    "on-a-protected-branch": ("main", False, None, "main"),
    "on-the-second-protected-branch": ("sample-release", True, None, "sample-release"),
    "on-another-branch": ("sample-work", False, None, "main"),
    "on-no-branch": (None, False, None, "main"),
    "on-another-branch-with-a-base-named": ("sample-work", True, "sample-release", "sample-release"),
    "on-a-protected-branch-with-another-base-named": ("main", False, "sample-base", "sample-base"),
}


def _start(pinned: _Pinned, at: str | None, second: bool) -> dict[str, str]:
    """Give the repository the branches `sample-work` and `sample-base`, with `second` the second protected branch too,
    each at a commit of its own, and put the checkout on the branch `at`, or on the commit of `sample-work` and no
    branch where it is None; the commit of every branch, no two of them the same."""
    git = _git_helper().git
    for name in ["sample-work", "sample-base", *(["sample-release"] if second else [])]:
        git(pinned.repo, "switch", "-q", "main")
        pinned.branch_of_its_own(name)
    git(pinned.repo, "switch", "-q", *(["--detach", "sample-work"] if at is None else [at]))
    tips = pinned.tips()
    assert len(set(tips.values())) == len(tips)
    return tips


@pytest.mark.parametrize("case", list(_STARTS))
def test_creates_epic_branch_with_entry(case, launch_repository, tmp_path):
    at, second, base, expected = _STARTS[case]
    pinned = _Pinned(launch_repository, tmp_path, branch=False, values=_VALUES)
    before = _start(pinned, at, second)
    # Work nobody committed goes with the checkout.
    (pinned.repo / "pytest.ini").write_text("[pytest]\n# a sample change\n", encoding="utf-8")
    (pinned.repo / "sample-new.txt").write_text("new\n", encoding="utf-8")
    started = datetime.now(timezone.utc)
    seen = pinned.launched(pinned.call(pinned.words(*([] if base is None else ["--base", base]))))
    assert pinned.on() == (_BRANCH, before[expected])
    assert pinned.tips() == {**before, _BRANCH: before[expected]}
    [entry] = pinned.created()
    branch = {"name": _BRANCH, "tip": before[expected]}
    assert entry == {"schema": 1, "entry": "branch-creation", "epic_branch": branch, "written_at": _time_in(entry, started)}
    assert json.loads(seen.done.stdout)["epic_branch"] == {**branch, "created": True}
    assert len(pinned.records()) == 1 and len(pinned.chain()) == 1
    assert (pinned.repo / "pytest.ini").read_text(encoding="utf-8").endswith("# a sample change\n")
    assert (pinned.repo / "sample-new.txt").is_file()


def test_epic_branch_takes_the_default_name(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path, branch=False)
    tip = pinned.tips()["main"]
    pinned.launched(pinned.call())
    assert pinned.on() == (f"ultracode/epic-{_EPIC}", tip)
    [entry] = pinned.created()
    assert entry["epic_branch"] == {"name": f"ultracode/epic-{_EPIC}", "tip": tip}


@pytest.mark.parametrize("at", ["main", "sample-work", _BRANCH])
def test_epic_branch_that_exists_is_only_switched_to(at, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path, branch=False, values=_VALUES)
    tip = pinned.branch_of_its_own(_BRANCH)
    before = _start(pinned, at, False)
    log = tmp_path / "hook-log"
    pinned.checkout_hook(log, 0)
    seen = pinned.launched(pinned.call(pinned.words("--base", "sample-base")))
    assert pinned.on() == (_BRANCH, tip)
    # The switch runs the repository's own hook; where the checkout is on the branch, git moves nothing.
    assert log.exists() is (at != _BRANCH)
    assert pinned.tips() == before
    assert pinned.created() == []
    assert json.loads(seen.done.stdout)["epic_branch"] == {"name": _BRANCH, "tip": tip, "created": False}
    assert len(pinned.records()) == 1


def test_epic_branch_at_the_commit_the_checkout_is_on_is_switched_to(launch_repository, tmp_path):
    # A launch cut off after git made the branch leaves one with no commit of its own.
    pinned = _Pinned(launch_repository, tmp_path, branch=False, values=_VALUES)
    tip = pinned.tips()["main"]
    _git_helper().git(pinned.repo, "branch", _BRANCH, "main")
    pinned.launched(pinned.call())
    assert pinned.on() == (_BRANCH, tip)
    assert pinned.created() == []


def test_another_epics_branch_is_not_this_ones(launch_repository, tmp_path):
    # Its name starts with this Epic's branch, and the checkout is on it.
    pinned = _Pinned(launch_repository, tmp_path, branch=False, values=_VALUES)
    other = pinned.branch_of_its_own(f"{_BRANCH}2")
    tip = pinned.tips()["main"]
    pinned.launched(pinned.call())
    assert pinned.on() == (_BRANCH, tip)
    assert pinned.tips()[f"{_BRANCH}2"] == other
    assert [entry["epic_branch"] for entry in pinned.created()] == [{"name": _BRANCH, "tip": tip}]


def _changed_by_a_refused_launch(pinned: _Pinned, *more: str) -> tuple[list[str], str]:
    """The files of the repository, its common dir among them, and of the state root that a launch with the words `more`
    changed, what the guard makes for its slot aside, and what it said: it must exit 1."""
    before = pinned.files()
    done = pinned.session(pinned.call(pinned.words(*more))).done
    after = pinned.files()
    assert (done.returncode, done.stdout) == (1, ""), done.stderr
    assert _SCRIPT in done.stderr and "Traceback" not in done.stderr
    changed = {path for path in before.keys() | after.keys() if before.get(path) != after.get(path)}
    return sorted(changed - {str(pinned.runs), str(pinned.slots), f"{pinned.slots}.lock"}), done.stderr


@pytest.mark.parametrize("case", ["two-protected-branches", "no-protected-branch", "a-base-that-names-nothing"])
def test_refused_where_the_base_is_not_known(case, launch_repository, tmp_path):
    values = dict(_VALUES, protected_branches=["sample-trunk"]) if case == "no-protected-branch" else _VALUES
    pinned = _Pinned(launch_repository, tmp_path, branch=False, values=values)
    _start(pinned, "main" if case == "a-base-that-names-nothing" else "sample-work", True)
    more = ["--base", "sample-nowhere"] if case == "a-base-that-names-nothing" else []
    changed, said = _changed_by_a_refused_launch(pinned, *more)
    assert changed == []
    named = {"two-protected-branches": ["main", "sample-release"], "no-protected-branch": ["sample-trunk"]}
    assert [name for name in ["--base", *named.get(case, ["sample-nowhere"])] if name not in said] == []


def test_refused_where_git_cannot_switch(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path, branch=False, values=_VALUES)
    before = _start(pinned, "main", False)
    # The base holds another file at this path, which git will not write over.
    (pinned.repo / "sample.txt").write_text("nobody committed this\n", encoding="utf-8")
    changed, said = _changed_by_a_refused_launch(pinned, "--base", "sample-base")
    assert changed == []
    assert "sample.txt" in said
    assert pinned.on() == ("main", before["main"])


def test_branch_made_beside_a_failing_hook_keeps_its_entry(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path, branch=False, values=_VALUES)
    tip = pinned.tips()["main"]
    pinned.checkout_hook(tmp_path / "hook-log", 3)
    done = pinned.session(pinned.call()).done
    assert (done.returncode, done.stdout) == (1, "")
    assert "sample hook words" in done.stderr and "Traceback" not in done.stderr
    assert pinned.on() == (_BRANCH, tip)
    assert [entry["epic_branch"] for entry in pinned.created()] == [{"name": _BRANCH, "tip": tip}]
    assert pinned.records() == {} and pinned.chain() == []
    pinned.launched(pinned.call())
    assert len(pinned.created()) == 1 and len(pinned.records()) == 1
    # The checkout was on the branch already, so git moved nothing and ran no hook.
    assert (tmp_path / "hook-log").read_text(encoding="utf-8") == "ran\n"


def test_branch_comes_before_the_run(launch_repository, tmp_path):
    if os.geteuid() == 0:
        pytest.skip("root writes to a file that refuses writes")
    pinned = _Pinned(launch_repository, tmp_path, branch=False, values=_VALUES)
    tip = pinned.tips()["main"]
    pinned.chain_file.touch()
    pinned.chain_file.chmod(0o444)
    done = pinned.session(pinned.call()).done
    assert (done.returncode, done.stdout) == (1, "")
    assert pinned.records() == {} and pinned.chain() == []
    assert pinned.on() == (_BRANCH, tip)
    assert [entry["epic_branch"] for entry in pinned.created()] == [{"name": _BRANCH, "tip": tip}]


# ---------------------------------------------------------------------------
# No slot to take
# ---------------------------------------------------------------------------


def _refusal_problems(pinned: _Pinned) -> tuple[list[str], subprocess.CompletedProcess]:
    """How a launch whose call left no slot to take differs from a refusal that exits 1, prints nothing on stdout and
    changes no file; and the finished command."""
    before = pinned.files()
    done = pinned.session(pinned.command(pinned.words())).done
    after = pinned.files()
    problems = []
    if done.returncode != 1 or _SCRIPT not in done.stderr:
        problems.append(f"exit {done.returncode}: {done.stderr[-600:]!r}")
    if done.stdout:
        problems.append(f"printed {done.stdout}")
    changed = sorted(path for path in before.keys() | after.keys() if before.get(path) != after.get(path))
    if changed:
        problems.append(f"changed {changed}")
    return problems, done


def test_no_handoff_refused(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    problems, _ = _refusal_problems(pinned)
    assert problems == []
    assert not pinned.runs.exists()


@pytest.mark.parametrize("kernel", ["the-kernel-as-it-is", "the-slot-test-removed"])
def test_no_handoff_twin(kernel, launch_repository, tmp_path):
    scripts = _copy_of_scripts(tmp_path / "sample-skill-root")
    library = scripts / "lib" / "ucg_records.py"
    source = library.read_text(encoding="utf-8")
    assert source.count(_NO_SLOT_TEST) == 1, "the slot test is no longer one line of the resolver"
    if kernel == "the-slot-test-removed":
        library.write_text(source.replace(_NO_SLOT_TEST, _ALWAYS_A_SLOT), encoding="utf-8")
    pinned = _Pinned(launch_repository, tmp_path, scripts)
    problems, _ = _refusal_problems(pinned)
    if kernel == "the-kernel-as-it-is":
        assert problems == []
        return
    assert [problem.split()[0] for problem in problems] == ["exit", "printed", "changed"], problems
    assert problems[0].startswith("exit 0"), problems
    [record] = pinned.records().values()
    assert record["session_id"] == ""


def test_no_argument_names_a_session(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    before = pinned.files()
    done = pinned.session(pinned.call([*pinned.words(), "--session-id", "another-session"])).done
    assert (done.returncode, done.stdout) == (2, "")
    assert "--session-id" in done.stderr
    # The slot the guard wrote, its folders and its lock: nothing of the script's.
    assert len(_stand_in().slots(pinned.slots)) == 1
    added = [Path(path) for path in pinned.files().keys() - before.keys()]
    assert [path for path in added if not path.is_relative_to(pinned.runs)] == []
    assert pinned.records() == {}


# Each option a launch takes, and the value another name gives it: None where the option is left out.
_ARGUMENTS = [
    (option, value)
    for option, name in (("--epic", "../sample"), ("--profile", "sample-profile"), ("--mode", "sample-mode"))
    for value in (None, name)
]


def _plain_start(words: list[str], folder: Path, **variables) -> subprocess.CompletedProcess:
    """A launch started in `folder`, on a repository no segment launch pinned or on none."""
    env = dict(_git_helper().kernel_env(folder / "home"), **variables)
    given = [sys.executable, *_KERNEL_FLAGS, str(_SCRIPTS / _SCRIPT), *words]
    return subprocess.run(given, cwd=folder, env=env, capture_output=True, text=True, timeout=120)


@pytest.mark.parametrize(
    ("option", "value"), _ARGUMENTS, ids=[f"{option[2:]}-{'left-out' if value is None else 'of-another-name'}" for option, value in _ARGUMENTS]
)
def test_arguments_it_does_not_take(option, value, tmp_path):
    given = {"--epic": _EPIC, "--profile": "light", "--mode": "attended", option: value}
    done = _plain_start([word for name, held in given.items() if held is not None for word in (name, held)], tmp_path)
    assert (done.returncode, done.stdout) == (2, ""), done.stderr
    assert option in done.stderr.splitlines()[-1] and "Traceback" not in done.stderr


# ---------------------------------------------------------------------------
# What the refusal says
# ---------------------------------------------------------------------------

_AGED = """\
import json
import sys
from pathlib import Path

folder = Path(sys.argv[1])
folder.mkdir(parents=True, exist_ok=True)
now = {now!r}
for name, written_at in {slots!r}.items():
    (folder / (name + ".json")).write_text(json.dumps({{"schema": 1, "session_id": "sample-session", "written_at": written_at}}))
"""
_FRESH_KEY, _OTHER_FRESH_KEY, _STALE_KEY = (f"4242-{start}-{digit * 64}" for start, digit in ((7, "a"), (8, "b"), (9, "c")))


def _slots_text(*names_and_ages) -> str:
    """The program that leaves a slot under each name, written that many seconds ago."""
    now = datetime.now(timezone.utc)
    return _AGED.format(now=now.strftime(_UTC), slots={name: (now - timedelta(seconds=age)).strftime(_UTC) for name, age in names_and_ages})


def _refused(pinned: _Pinned, *, slots: tuple = (), private: str = "sample-private-word"):
    """A refused launch, sent by a shell whose command line holds the word `private`: the message, its runs of
    whitespace one space each, the line it asks to report, the stand-in's pid and the shell's."""
    shell = pinned.tmp_path / "sample-shell-pid"
    text = f": {private}; echo $$ > {shlex.quote(str(shell))}; {pinned.command(pinned.words())}; exit $?"
    seen = pinned.session(text, edit=_slots_text(*slots) if slots else "")
    assert (seen.done.returncode, seen.done.stdout) == (1, "")
    lines = [line for line in seen.done.stderr.splitlines() if "platform" in line]
    assert len(lines) == 1, seen.done.stderr
    return " ".join(seen.done.stderr.split()), lines[0], seen.pid, int(shell.read_text())


def _saw_problems(message: str, pid: int, shell: int, version: str, fresh: list[str]) -> list[str]:
    """What the refusal `message` leaves out of what the launch saw, where to report it and the way back."""
    problems = [] if f"platform {sys.platform}," in message else ["the platform"]
    if f"Claude Code {version}," in message:
        pass
    else:
        problems.append("the Claude Code version")
    walked = re.search(r"processes walked (.*?); ", message)
    chain = walked[1].split(", ") if walked else []
    if len(chain) != 3 or not re.fullmatch(r"\d+ [Pp]ython[\d.]*", chain[0]) or chain[1:] != [f"{shell} bash", f"{pid} claude"]:
        problems.append(f"the processes walked, which it gives as {chain}")
    keys = re.search(r"fresh slots (.*?)\.(?: |$)", message)
    if keys is None or keys[1].split(", ") != (sorted(fresh) or ["none"]):
        problems.append(f"the keys of the fresh slots, which it gives as {keys and keys[1]}")
    if f"report it at {_TRACKER}" not in message:
        problems.append("where to report it")
    if "install the last 8.x release, `npx bmad-module-ultracode-goal@8 install`" not in message:
        problems.append("the way back")
    return problems


def test_refusal_gives_both_ways_out(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    message, _, pid, shell = _refused(pinned)
    clauses = {
        "the first way out": "run the command again, and if it refuses again,",
        "the second way out": "start a new Claude Code session at the root of a checkout UCG armed and run it there",
        "the cause of a PowerShell call": "A call sent through the `PowerShell` tool has no slot outside a run, since the "
        "guard does not read that tool there",
        "the way out of a PowerShell call": "send it through the `Bash` tool",
    }
    assert [name for name, words in clauses.items() if words not in message] == []
    assert _saw_problems(message, pid, shell, _CLAUDE_CODE, []) == []


@pytest.mark.parametrize("case", ["a-version-and-fresh-slots", "a-version-command-that-fails", "a-version-command-that-hangs", "no-version-command"])
def test_refusal_prints_what_it_saw(case, launch_repository, tmp_path):
    scripts = _SCRIPTS
    if case == "a-version-command-that-hangs":  # a copy of the kernel that waits for one second
        scripts = _copy_of_scripts(tmp_path / "sample-skill-root")
        source = (scripts / _SCRIPT).read_text(encoding="utf-8")
        assert source.count("_VERSION_TIMEOUT = 30 ") == 1
        (scripts / _SCRIPT).write_text(source.replace("_VERSION_TIMEOUT = 30 ", "_VERSION_TIMEOUT = 1 "), encoding="utf-8")
    pinned = _Pinned(launch_repository, tmp_path, scripts)
    fresh, version, slots = [_OTHER_FRESH_KEY, _FRESH_KEY], _CLAUDE_CODE, ()
    if case != "a-version-and-fresh-slots":
        fresh, version = [], "(version unreadable)"
        then = "exec /bin/sleep 60" if case == "a-version-command-that-hangs" else "exit 1"
        (launch_repository.bin / "claude").write_text(f"#!/bin/sh\necho 9.9.9\n{then}\n", encoding="utf-8")
        if case == "no-version-command":
            (launch_repository.bin / "claude").unlink()
    else:
        slots = ((_OTHER_FRESH_KEY, 60), (_FRESH_KEY, 1), (_STALE_KEY, _stand_in().FRESH_SECONDS + 1))
    message, line, pid, shell = _refused(pinned, slots=slots)
    assert _saw_problems(message, pid, shell, version, fresh) == []
    assert _STALE_KEY not in message
    # The line goes into a public report: ids and names alone, with no path and no word of a command line.
    assert "sample-private-word" not in message
    assert "/" not in line.replace(_TRACKER, "") and _SCRIPT not in line


# ---------------------------------------------------------------------------
# Headless stays headless
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("named", ["by-session-id", "by-process"])
def test_headless_sticky(named, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    headless, attended = pinned.words(mode="headless"), pinned.words(mode="attended")
    if named == "by-session-id":  # the session resumed: its id in another process
        pinned.launched(pinned.call(headless))
        seen = pinned.launched(pinned.call(attended))
    else:  # one process whose session id is another one by the second call
        seen = pinned.launched(pinned.call(headless), pinned.call(attended, session_id="another-sample-session"))
    records = list(pinned.records().values())
    assert len(records) == 2
    assert (records[0]["session_id"] == records[1]["session_id"]) == (named == "by-session-id")
    assert (records[0]["pid"] == records[1]["pid"]) == (named == "by-process")
    assert [record["mode"] for record in records] == ["headless", "headless"]
    assert [entry["mode"] for entry in pinned.chain() if entry["entry"] == "run-launch"] == ["headless", "headless"]
    assert json.loads(seen.done.stdout.partition("\n}\n")[2] or seen.done.stdout)["run"]["mode"] == "headless"


@pytest.mark.parametrize("named_by", ["the-launch-entry-alone", "the-run-record-alone"])
def test_headless_named_once_is_enough(named_by, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.launched(pinned.call(pinned.words(mode="headless")))
    [name] = pinned.records()
    (pinned.runs / name if named_by == "the-launch-entry-alone" else pinned.chain_file).unlink()
    seen = pinned.launched(pinned.call(pinned.words(mode="attended")))
    assert json.loads(seen.done.stdout)["run"]["mode"] == "headless"


# An earlier run that is no reason to record the next launch headless, and the mode it had.
_EARLIER = {
    "this-session-attended": "attended",
    "another-session": "headless",
    "another-process-of-the-same-pid": "headless",
    "another-process-of-the-same-start-time": "headless",
    "another-segment": "headless",
}
# Gives the one run on record one field of the `claude` process of the session about to launch.
_SHARED_FIELD = """\
import json
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[2])
from lib import ucg_records

claude = ucg_records.process_entry(int(sys.argv[3]))
for path in [Path({chain!r}), *Path(sys.argv[1]).parent.glob("*.json")]:
    held = json.loads(path.read_text())
    assert held[{field!r}] != getattr(claude, {field!r})
    path.write_text(json.dumps(dict(held, {field}=getattr(claude, {field!r}))) + "\\n")
"""


@pytest.mark.parametrize("earlier", list(_EARLIER))
def test_attended_where_no_record_of_the_segment_says_headless(earlier, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    changed = {} if earlier in ("this-session-attended", "another-segment") else {"session_id": "another-sample-session"}
    pinned.launched(pinned.call(pinned.words(mode=_EARLIER[earlier]), **changed))
    edit = ""
    if earlier == "another-segment":
        pinned.change(segment="seg-20260101T000000Z")
    elif earlier.startswith("another-process-of"):
        field = "pid" if earlier.endswith("pid") else "start_time"
        edit = _SHARED_FIELD.format(chain=str(pinned.chain_file), field=field)
    seen = pinned.launched(pinned.call(pinned.words(mode="attended")), edit=edit)
    assert json.loads(seen.done.stdout)["run"]["mode"] == "attended"
    assert sorted(record["mode"] for record in pinned.records().values()) == sorted([_EARLIER[earlier], "attended"])


# ---------------------------------------------------------------------------
# Other runs
# ---------------------------------------------------------------------------


def test_second_run_not_refused(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    # The second session starts, launches and ends while the first one's process still runs.
    pinned.launched(pinned.call(), pinned.elsewhere(pinned.call(session_id="another-sample-session")))
    records = list(pinned.records().values())
    assert sorted(record["session_id"] for record in records) == ["another-sample-session", "sample-session"]
    assert records[0]["pid"] != records[1]["pid"]
    chain = pinned.chain()
    assert sorted(entry["run_id"] for entry in chain) == sorted(record["run_id"] for record in records)
    assert [entry["entry"] for entry in chain] == ["run-launch", "run-launch"]


@pytest.mark.parametrize("gone", ["its-process-ended", "its-pid-used-again"])
def test_gone_run_closed(gone, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.launched(pinned.call())
    [first] = [entry["run_id"] for entry in pinned.chain()]
    if gone == "its-pid-used-again":  # this process has the pid, and another start time
        pinned.change(pid=os.getpid(), start_time=1)
    before = datetime.now(timezone.utc)
    seen = pinned.launched(pinned.call())
    chain = pinned.chain()
    assert [entry["entry"] for entry in chain] == ["run-launch", "run-end", "run-launch"]
    written_at = _time_in(chain[1], before)
    assert chain[1] == {"schema": 1, "entry": "run-end", "run_id": first, "reason": "session-gone", "written_at": written_at}
    assert json.loads(seen.done.stdout)["closed"] == [{"run_id": first, "reason": "session-gone"}]
    # A third launch closes the second run alone.
    second = chain[2]["run_id"]
    pinned.launched(pinned.call())
    assert _run_ends(pinned.chain()) == [(first, "session-gone"), (second, "session-gone")]
    assert len(pinned.records()) == 3


# What becomes of the first run's record: None where it is gone, else the content it holds then.
_LOST = {
    "missing": lambda record: None,
    "unreadable": lambda record: "{",
    "of-no-schema": lambda record: json.dumps({name: value for name, value in record.items() if name != "schema"}),
    "naming-another-session": lambda record: json.dumps(dict(record, session_id="another-sample-session")),
    "naming-another-process": lambda record: json.dumps(dict(record, pid=record["pid"] + 1)),
    "naming-another-start-time": lambda record: json.dumps(dict(record, start_time=record["start_time"] + 1)),
    "naming-another-mode": lambda record: json.dumps(dict(record, mode="headless")),
    "naming-another-segment": lambda record: json.dumps(dict(record, segment="seg-20260101T000000Z")),
    "naming-another-run": lambda record: json.dumps(dict(record, run_id="epic-61-20260101T000000Z")),
    "naming-another-time": lambda record: json.dumps(dict(record, written_at="2026-01-01T00:00:00Z")),
}


@pytest.mark.parametrize("lost", list(_LOST))
def test_record_lost_closed(lost, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.launched(pinned.call())
    [(name, record)] = pinned.records().items()
    content = _LOST[lost](record)
    (pinned.runs / name).unlink()
    if content is not None:
        (pinned.runs / name).write_text(content, encoding="utf-8")
    seen = pinned.launched(pinned.call(session_id="later-sample-session"))
    assert [entry["entry"] for entry in pinned.chain()] == ["run-launch", "run-end", "run-launch"]
    assert _run_ends(pinned.chain()) == [(record["run_id"], "record-lost")]
    output = json.loads(seen.done.stdout)
    assert output["closed"] == [{"run_id": record["run_id"], "reason": "record-lost"}]
    written = json.loads((pinned.runs / f"{output['run']['run_id']}.json").read_text(encoding="utf-8"))
    assert written["session_id"] == "later-sample-session"


@pytest.mark.parametrize("case", ["a-lost-record-whose-process-runs", "a-process-that-cannot-be-decided", "an-entry-of-another-kind"])
def test_nothing_else_is_closed(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    if case == "a-lost-record-whose-process-runs":
        remove = f"/bin/rm {shlex.quote(str(pinned.runs))}/*.json"
        pinned.launched(pinned.call(), remove, pinned.elsewhere(pinned.call(session_id="another-sample-session")))
    else:
        pinned.launched(pinned.call())
        changed = {"pid": None} if case == "a-process-that-cannot-be-decided" else {"entry": "sample-entry"}
        pinned.change(**changed, record=False)
        pinned.launched(pinned.call(session_id="another-sample-session"))
    first, second = pinned.chain()
    assert (first["entry"] == "sample-entry") == (case == "an-entry-of-another-kind")
    assert second["entry"] == "run-launch" and second["session_id"] == "another-sample-session"


# ---------------------------------------------------------------------------
# Where the record lies
# ---------------------------------------------------------------------------

# Prints the hash of each manifest input of the project and the segment it is given.
_MANIFEST = """\
import json
import sys

sys.path.insert(0, sys.argv[1])
from lib import pin_common

print(json.dumps({name: held["sha256"] for name, held in pin_common.manifest(sys.argv[2], sys.argv[3])["inputs"].items()}))
"""


def test_record_outside_tree_and_pin(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)

    def inputs() -> dict:
        given = [sys.executable, "-c", _MANIFEST, str(_SCRIPTS), str(pinned.repo), pinned.segment]
        done = subprocess.run(given, env=pinned.env, capture_output=True, text=True, timeout=120)
        assert done.returncode == 0, done.stderr
        return json.loads(done.stdout)

    before = inputs()
    seen = pinned.launched(pinned.call())
    run_id = json.loads(seen.done.stdout)["run"]["run_id"]
    # The temporary folder holds the repository, the home folder and the state root.
    [written] = {os.path.realpath(path) for path in tmp_path.rglob(f"{run_id}.json")}
    assert not Path(written).is_relative_to(os.path.realpath(pinned.repo))
    # Every file of a folder the manifest hashes counts in that input's hash, so one written there would change it.
    after = inputs()
    assert before and [name for name in before.keys() | after.keys() if before.get(name) != after.get(name)] == []


# ---------------------------------------------------------------------------
# A launch cut off, refused, or beside another one
# ---------------------------------------------------------------------------


def test_launch_entry_comes_before_the_record(launch_repository, tmp_path):
    if os.geteuid() == 0:
        pytest.skip("root writes in a folder that refuses writes")
    pinned = _Pinned(launch_repository, tmp_path)
    words = pinned.words()
    # The folder of the run records takes no new file once the guard has written the slot below it.
    closed = f"/bin/chmod 555 {shlex.quote(str(pinned.runs))}"
    done = pinned.session(pinned.guard(words), closed, pinned.command(words)).done
    pinned.runs.chmod(0o755)
    assert (done.returncode, done.stdout) == (1, "")
    assert "Traceback" not in done.stderr and "run the launch again" in done.stderr
    assert pinned.records() == {}
    [entry] = pinned.chain()
    assert entry["entry"] == "run-launch"
    pinned.launched(pinned.call())
    assert _run_ends(pinned.chain()) == [(entry["run_id"], "record-lost")]


# What cannot be read when the launch starts: the program run before it, on the slots folder.
_UNREADABLE = {
    "no-segment": ("shutil.rmtree(state / 'segments')", "preflight_check.py"),
    "no-pin": ("(copies / 'pin.json').write_text('{')", "preflight_check.py"),
    "no-chain": ("(copies / 'run-history.jsonl').write_text('sample\\n{\"schema\": 1}\\n')", "run-history.jsonl"),
}


@pytest.mark.parametrize("case", list(_UNREADABLE))
def test_refused_where_the_records_cannot_be_read(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    words = pinned.words()
    damage, named = _UNREADABLE[case]
    program = (
        f"import shutil; from pathlib import Path; state, copies = Path({str(pinned.state_root)!r}), Path({str(pinned.copies)!r}); {damage}"
    )
    done = pinned.session(pinned.guard(words), shlex.join([sys.executable, "-c", program]), pinned.command(words)).done
    assert (done.returncode, done.stdout) == (1, ""), done.stderr
    assert named in done.stderr and "Traceback" not in done.stderr
    assert "run the launch again" in done.stderr
    assert pinned.records() == {}
    if case == "no-chain":
        assert pinned.chain_file.read_text(encoding="utf-8") == 'sample\n{"schema": 1}\n'
    else:
        assert not pinned.chain_file.exists()


@pytest.mark.parametrize("case", ["outside-a-repository", "a-state-root-that-cannot-be-placed"])
def test_refused_where_no_record_can_lie(case, tmp_path):
    folder, variables, said = tmp_path, {}, "no .git at or above"
    if case == "a-state-root-that-cannot-be-placed":
        folder = _git_helper().init(tmp_path / "sample-repository")
        variables, said = {"ULTRACODE_STATE_ROOT": "sample-folder"}, "not an absolute path"
    done = _plain_start(["--epic", _EPIC, "--profile", "light", "--mode", "attended"], folder, **variables)
    assert (done.returncode, done.stdout) == (1, "")
    assert said in done.stderr and "Traceback" not in done.stderr


@pytest.mark.parametrize("held_by", ["the-run-records", "the-chain"])
def test_two_launches_in_one_second_get_two_ids(held_by, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.launched(pinned.call())
    [record] = pinned.records().values()
    now = datetime.now(timezone.utc)
    taken = [f"epic-{_EPIC}-{(now + timedelta(seconds=more)).strftime(_STAMP)}" for more in range(120)]
    if held_by == "the-run-records":
        for run_id in taken:
            (pinned.runs / f"{run_id}.json").write_text(json.dumps(dict(record, run_id=run_id)), encoding="utf-8")
    else:
        with open(pinned.chain_file, "a", encoding="utf-8") as chain:
            chain.writelines(json.dumps({"schema": 1, "entry": "run-end", "run_id": run_id}) + "\n" for run_id in taken)
    seen = pinned.launched(pinned.call())
    last = now + timedelta(seconds=120)
    assert json.loads(seen.done.stdout)["run"]["run_id"] == f"epic-{_EPIC}-{last.strftime(_STAMP)}"


# Holds the launch lock while the command it is given starts and waits for it, then says what the chain held.
_HELD = """\
import fcntl
import os
import subprocess
import sys
import time

lock, chain, argv = sys.argv[1], sys.argv[2], sys.argv[3:]
with open(lock, "r+") as held:
    fcntl.flock(held, fcntl.LOCK_EX)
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
    print("the chain is there" if os.path.exists(chain) else "no chain yet", file=sys.stderr)
sys.exit(waiting.wait())
"""


def test_waits_for_another_launch(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    words = pinned.words()
    files = [str(pinned.state_root / "launch.lock"), str(pinned.chain_file)]
    holding = shlex.join([sys.executable, "-c", _HELD, *files, pinned.start, *_KERNEL_FLAGS, *words])
    seen = pinned.launched(pinned.guard(words), holding)
    assert "no chain yet" in seen.done.stderr
    assert len(pinned.chain()) == 1


# ---------------------------------------------------------------------------
# The end of a run
# ---------------------------------------------------------------------------

_FIRST, _SECOND, _THIRD = "61-1-sample-story", "61-2-sample-story", "61-3-sample-story"
_OTHER_SESSION = "another-sample-session"
# The gate status of each story before a case changes one, and the outcome it makes: no two of them the same.
_GATES = {_FIRST: "FAIL", _SECOND: "PASS", _THIRD: "CONCERNS"}
# Two segments a re-pin opens after any a test launches, the later one last.
_LATER, _LATEST = "seg-29980101T000000Z", "seg-29990101T000000Z"


def _records():
    """The record library, loaded inside a test's body."""
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from lib import ucg_records

    return ucg_records


def _append(path: Path, entry: dict) -> None:
    """An entry written as the kernel writes one."""
    _records()
    from lib import record_io

    path.parent.mkdir(parents=True, exist_ok=True)
    record_io.append(path, {"schema": 1, **entry})


class _Driven(_Pinned):
    """A pinned repository whose segment record names the folders a gate leaves its files in (`values`, the two below
    the repository when None), each story gated there, and the calls that start a story and end a run."""

    def __init__(self, fixture, tmp_path: Path, values: dict | None = None):
        self.assessments = fixture.repo / "_bmad-output" / "test-artifacts"
        self.trace = self.assessments / "traceability"
        folders = {"trace_output_dir": str(self.trace), "test_artifacts": str(self.assessments)}
        super().__init__(fixture, tmp_path, values=folders if values is None else values)
        for story, status in _GATES.items():
            self.gate(story, status)
            self.assess(story)

    def start_of(self, story: str, cwd: Path | None = None, **changed) -> str:
        """A start of `story` from the checkout `cwd`. Its entry stands whether the checkout is armed or not."""
        project = cwd or self.repo
        named = ("--project-root", str(project), "--impl-artifacts", str(project / "_bmad-output" / "implementation-artifacts"))
        words = [str(self.script.with_name("preflight_check.py")), *named, "--assert-armed", "--story", story]
        return f"{{ {self.call(words, cwd, **changed)} || test $? = 1; }}"

    def end(self, cwd: Path | None = None, **changed) -> str:
        """The end of the run of the session that makes the call."""
        return self.call([str(self.script), "--end"], cwd, **changed)

    def of_epic(self, epic: str, *more: str, **options) -> list[str]:
        """The words of a launch of the Epic `epic`."""
        return [epic if word == _EPIC else word for word in self.words(*more, **options)]

    def made(self, *texts: str, **options) -> list[dict]:
        """What each call of one session printed, each of which must succeed."""
        return _printed(self.launched(*texts, **options).done.stdout)

    def closings(self, segment: str | None = None) -> list[dict]:
        """Every closing entry of the tip record of `segment`, the one launched when None."""
        path = self.state_root / "tip" / f"{segment or self.segment}.jsonl"
        lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
        return [entry for entry in map(json.loads, lines) if entry["entry"] == "closing"]

    def re_pin(self, segment: str, **values) -> None:
        """The records of a later segment, with `values` in place of the run values the one launched holds."""
        segments = self.state_root / "segments"
        shutil.copytree(segments / self.segment, segments / segment)
        _append(segments / segment / "segment.jsonl", {"entry": "workflow-values", "workflow_values": values})

    def record_values(self, **values) -> None:
        """`values` in place of the run values the record of the segment launched holds."""
        path = self.state_root / "segments" / self.segment / "segment.jsonl"
        _append(path, {"entry": "workflow-values", "workflow_values": values})

    def gate(self, story: str, status: str, folder: Path | None = None) -> None:
        folder = folder or self.trace
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"gate-decision-{story}.json").write_text(json.dumps({"gate_status": status}), encoding="utf-8")

    def assess(self, story: str, nfr: str = "PASS") -> None:
        self.assessments.mkdir(parents=True, exist_ok=True)
        (self.assessments / f"nfr-assessment-{story}.md").write_text(f"# NFR\n\n**Overall Status:** {nfr}\n", encoding="utf-8")
        review = "# Review\n\n**Quality Score**: 92/100\n\n**Recommendation**: Approve\n"
        (self.assessments / f"test-review-{story}.md").write_text(review, encoding="utf-8")


def _printed(text: str) -> list[dict]:
    """Every JSON object `text` holds, one after the other."""
    decoder, found, rest = json.JSONDecoder(), [], text.strip()
    while rest:
        value, end = decoder.raw_decode(rest)
        found.append(value)
        rest = rest[end:].strip()
    return found


def _told(closing: dict) -> tuple[str, str, str]:
    """The run, the story and the outcome a closing entry names."""
    return closing["run_id"], closing["story_outcome"]["story"], closing["story_outcome"]["outcome"]


def _changed_files(before: dict[str, bytes], after: dict[str, bytes], pinned: _Pinned) -> list[str]:
    """The files that differ, what the guard makes for its slots aside."""
    changed = {path for path in before.keys() | after.keys() if before.get(path) != after.get(path)}
    return sorted(changed - {str(pinned.runs), str(pinned.slots), f"{pinned.slots}.lock"})


def _bad_profile(pinned: _Driven, run: dict) -> None:
    (pinned.runs / f"{run['run_id']}.json").write_text(json.dumps(dict(run, gate_profile="sample-profile")), encoding="utf-8")


def _no_checkout(pinned: _Driven, run: dict) -> None:
    held = {name: value for name, value in run.items() if name != "checkout"}
    (pinned.runs / f"{run['run_id']}.json").write_text(json.dumps(held), encoding="utf-8")


# Each case of the outcome a run leaves of its last story, the second one, at its end and where a later launch finds its
# process gone: the run's profile, what happens after the story's start, the outcome, and what its reasons must name.
_OUTCOMES = {
    "light-passed": ("light", None, "advance", ""),
    "light-with-concerns": ("light", lambda p, run: p.gate(_SECOND, "CONCERNS"), "defer", ""),
    "light-failed": ("light", lambda p, run: p.gate(_SECOND, "FAIL"), "reloop", ""),
    "light-beside-a-failed-assessment": ("light", lambda p, run: p.assess(_SECOND, "FAIL"), "advance", ""),
    "production-passed": ("production", None, "advance", ""),
    "production-with-a-failed-assessment": ("production", lambda p, run: p.assess(_SECOND, "FAIL"), "reloop", ""),
    "production-with-no-assessment": (
        "production",
        lambda p, run: (p.assessments / f"nfr-assessment-{_SECOND}.md").unlink(),
        "unreadable",
        f"nfr-assessment-{_SECOND}.md",
    ),
    "no-gate-decision": ("light", lambda p, run: (p.trace / f"gate-decision-{_SECOND}.json").unlink(), "unreadable", "NOT_EVALUATED"),
    "no-trace-folder-in-the-segment-record": ("light", lambda p, run: p.record_values(trace_output_dir=""), "unreadable", "trace_output_dir"),
    "a-run-record-of-no-profile-ucg-knows": ("light", _bad_profile, "unreadable", "'sample-profile'"),
    "a-run-record-that-names-no-checkout": ("light", _no_checkout, "unreadable", "checkout"),
}


def _is_the_outcome(held: dict, story: str, outcome: str, named: str = "") -> None:
    """The check that `held` is what a closing entry holds of `story`."""
    assert (held["story"], held["outcome"]) == (story, outcome), held
    assert set(held) == {"story", "outcome", "reasons"}
    assert held["reasons"] and all(isinstance(reason, str) for reason in held["reasons"])
    assert named in " ".join(held["reasons"]), held


def _entry_of_the_end(pinned: _Pinned, run: dict, before: datetime) -> None:
    """The check that the latest entry of the chain is the end `--end` writes of `run`."""
    end = pinned.chain()[-1]
    assert end == {"schema": 1, "entry": "run-end", "run_id": run["run_id"], "written_at": _time_in(end, before)}


# Each case of which run the session ends and which story is that run's last, where the files of every story stand.
_WHICH = {
    "a-story-re-entered": (_FIRST, "reloop"),
    "by-its-process-after-clear": (_SECOND, "advance"),
    "between-two-other-runs": (_SECOND, "advance"),
    "after-a-re-pin-inside-the-run": (_SECOND, "defer"),
    "a-project-below-the-top-of-its-checkout": (_SECOND, "defer"),
    "a-segment-record-that-names-no-checkout": (_SECOND, "reloop"),
    "a-segment-record-whose-checkout-is-gone": (_SECOND, "reloop"),
    "from-a-linked-worktree": (_SECOND, "defer"),
    "no-story-started": None,
}


def _end_of(case: str, pinned: _Driven, tmp_path: Path) -> tuple[dict, dict]:
    """Drive the run of `case` and end it: its record, and what the end printed."""
    if case == "a-story-re-entered":
        run, *_, told = pinned.made(pinned.call(), *map(pinned.start_of, (_FIRST, _SECOND, _FIRST)), pinned.end())
    elif case == "by-its-process-after-clear":
        run, *_, told = pinned.made(pinned.call(session_id="sample-session-before-clear"), pinned.start_of(_SECOND), pinned.end())
    elif case == "between-two-other-runs":
        # The first run's session waits while the second one's launches, drives and ends, with a third run inside it.
        inner = {"session_id": "third-sample-session"}
        third = pinned.elsewhere(" && ".join([pinned.call(**inner), pinned.start_of(_THIRD, **inner)]))
        own = [pinned.call(), pinned.start_of(_FIRST), f"{third} > /dev/null", pinned.start_of(_SECOND), pinned.end()]
        kept = tmp_path / "sample-printed"
        outer, other = pinned.words(profile="production"), {"session_id": _OTHER_SESSION}
        waiting = pinned.elsewhere(f"( {' && '.join(own)} ) > {shlex.quote(str(kept))}") + f" && /bin/cat {shlex.quote(str(kept))}"
        _, _, run, _, _, told = pinned.made(pinned.call(outer, **other), pinned.start_of(_THIRD, **other), waiting)
        # The second story's start, too, records the story before it in its own run, not the third run's later one.
        assert [entry["story_outcome"] for entry in pinned.created() if entry.get("story") == _SECOND][0]["story"] == _FIRST
    elif case == "after-a-re-pin-inside-the-run":
        [run, _] = pinned.made(pinned.call(), pinned.start_of(_SECOND))
        away = pinned.repo / "sample-kept"
        pinned.gate(_SECOND, "CONCERNS", away)
        pinned.re_pin(_LATER, trace_output_dir=str(away))
        [told] = pinned.made(pinned.end())
    elif case == "from-a-linked-worktree":
        _git_helper().git(pinned.repo, "switch", "-q", "main")
        worktree = tmp_path / "sample-worktree"
        _git_helper().git(pinned.repo, "worktree", "add", "-q", str(worktree), f"ultracode/epic-{_EPIC}")
        pinned.gate(_SECOND, "CONCERNS", worktree / "sample-kept")
        (worktree / "sample-folder").mkdir()
        calls = [pinned.call(cwd=worktree), pinned.start_of(_SECOND, worktree), pinned.end(worktree / "sample-folder")]
        run, *_, told = pinned.made(*calls)
    elif case == "a-project-below-the-top-of-its-checkout":
        project = pinned.repo / "sample-project"
        pinned.gate(_SECOND, "CONCERNS", project / "sample-kept")
        arming = {"entry": "sample-arming", "armed_checkout": os.path.realpath(project), "skill_root": str(_SCRIPTS.parent)}
        _append(pinned.state_root / "segments" / pinned.segment / "segment.jsonl", arming)
        run, *_, told = pinned.made(pinned.call(), pinned.start_of(_SECOND), pinned.end())
    elif case.startswith("a-segment-record-"):
        [run, _] = pinned.made(pinned.call(), pinned.start_of(_SECOND))
        path = pinned.state_root / "segments" / pinned.segment / "segment.jsonl"
        if case == "a-segment-record-that-names-no-checkout":
            entries = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            assert any("armed_checkout" in entry for entry in entries)
            kept = [{name: value for name, value in entry.items() if name != "armed_checkout"} for entry in entries]
            path.write_text("".join(json.dumps(entry) + "\n" for entry in kept), encoding="utf-8")
        else:
            gone = {"entry": "sample-arming", "armed_checkout": str(tmp_path / "sample-gone" / "sample-project")}
            _append(path, dict(gone, skill_root=str(_SCRIPTS.parent)))
        [told] = pinned.made(pinned.end())
    else:
        run, told = pinned.made(pinned.call(), pinned.end())
    return run["run"], told


@pytest.mark.parametrize("case", [*_OUTCOMES, *_WHICH])
def test_end_recomputes_outcome(case, launch_repository, tmp_path):
    relative = case == "from-a-linked-worktree" or "checkout" in case and case in _WHICH
    values = {"trace_output_dir": "{project-root}/sample-kept"} if relative else None
    pinned = _Driven(launch_repository, tmp_path, values)
    segment, before = pinned.segment, datetime.now(timezone.utc)
    if case in _WHICH:
        if relative:  # the same name below the top of the main checkout, with another outcome
            pinned.gate(_SECOND, "FAIL", pinned.repo / "sample-kept")
        run, told = _end_of(case, pinned, tmp_path)
        expected = None if _WHICH[case] is None else (*_WHICH[case], "")
        segment = _LATER if case == "after-a-re-pin-inside-the-run" else segment
    else:
        profile, change, outcome, named = _OUTCOMES[case]
        run = pinned.made(pinned.call(pinned.words(profile=profile)), pinned.start_of(_FIRST), pinned.start_of(_SECOND))[0]["run"]
        if change is not None:
            change(pinned, run)
        files = pinned.files()
        [told] = pinned.made(pinned.end())
        expected = (_SECOND, outcome, named)
        # The two entries, and nothing else.
        tip = pinned.state_root / "tip" / f"{segment}.jsonl"
        assert _changed_files(files, pinned.files(), pinned) == sorted([str(tip), str(pinned.chain_file)])
    _entry_of_the_end(pinned, run, before)
    assert [entry["run_id"] for entry in pinned.chain() if entry["entry"] == "run-end"] == [run["run_id"]]
    assert told["ended"] == run["run_id"]
    if expected is None:
        assert told["story_outcome"] is None and pinned.closings() == []
        return
    [closing] = pinned.closings(segment)
    _is_the_outcome(closing["story_outcome"], *expected)
    held = {"run_id": run["run_id"], "story_outcome": told["story_outcome"]}
    assert closing == {"schema": 1, "entry": "closing", **held, "written_at": _time_in(closing, before)}
    if segment != pinned.segment:
        assert pinned.closings() == []


def test_end_records_what_a_story_start_would(launch_repository, tmp_path):
    pinned = _Driven(launch_repository, tmp_path)
    run = pinned.made(pinned.call(), pinned.start_of(_FIRST))[0]["run"]
    pinned.made(pinned.start_of(_SECOND))
    started = pinned.created()[-1]
    assert started["entry"] == "story-start" and started["story_outcome"]["story"] == _FIRST
    pinned.made(pinned.start_of(_FIRST), pinned.end())
    [closing] = pinned.closings()
    assert closing["run_id"] == run["run_id"] and closing["story_outcome"] == started["story_outcome"]


# Each case of a session with no open run, or with no run that can be told: how it comes there, and its call.
_NO_OPEN_RUN = (
    "another-sessions-run-is-open",
    "its-run-has-ended",
    "its-run-was-closed-by-a-later-launch",
    "its-earlier-run-is-still-open",
    "its-record-is-lost",
    "no-run-was-launched",
    "no-slot-and-no-run-was-launched",
    "no-slot-and-every-run-has-ended",
    "on-a-repository-no-launch-pinned",
    "outside-any-repository",
)


def _no_open_run(case: str, pinned: _Driven) -> tuple[str, int]:
    """Bring the repository to `case`; the call of the session that has no open run, and the runs left open."""
    if case == "another-sessions-run-is-open":
        pinned.made(pinned.call(session_id=_OTHER_SESSION), pinned.start_of(_SECOND, session_id=_OTHER_SESSION))
    elif case == "its-run-was-closed-by-a-later-launch":
        pinned.made(pinned.call(), pinned.start_of(_SECOND))
        pinned.made(pinned.call(session_id=_OTHER_SESSION))
    elif case == "its-earlier-run-is-still-open":
        pinned.made(pinned.call(), pinned.start_of(_FIRST), pinned.call(), pinned.start_of(_SECOND), pinned.end())
    elif case == "its-record-is-lost":
        run = pinned.made(pinned.call(), pinned.start_of(_SECOND))[0]["run"]
        (pinned.runs / f"{run['run_id']}.json").unlink()
    elif case in ("its-run-has-ended", "no-slot-and-every-run-has-ended"):
        pinned.made(pinned.call(), pinned.start_of(_SECOND), pinned.end())
    still_open = len(pinned.chain()) - 2 * len([entry for entry in pinned.chain() if entry["entry"] == "run-end"])
    if case.startswith("no-slot"):
        return pinned.command([str(pinned.script), "--end"]), still_open
    return pinned.end(), still_open


@pytest.mark.parametrize("case", _NO_OPEN_RUN)
def test_end_without_run_is_noop(case, request, tmp_path):
    if case in ("on-a-repository-no-launch-pinned", "outside-any-repository"):
        folder = tmp_path / "sample-folder"
        folder.mkdir()
        if case == "on-a-repository-no-launch-pinned":
            _git_helper().init(folder)
        (tmp_path / "sample-folder" / "home").mkdir()
        before = {str(path) for path in tmp_path.rglob("*")}
        done = _plain_start(["--end"], folder)
        assert {str(path) for path in tmp_path.rglob("*")} == before
    else:
        pinned = _Driven(request.getfixturevalue("launch_repository"), tmp_path)
        call, still_open = _no_open_run(case, pinned)
        expected = {"another-sessions-run-is-open": 1, "its-run-was-closed-by-a-later-launch": 1, "its-earlier-run-is-still-open": 1}
        assert still_open == {**expected, "its-record-is-lost": 1}.get(case, 0)
        before = pinned.files()
        done = pinned.session(call).done
        assert _changed_files(before, pinned.files(), pinned) == []
        assert _stand_in().slots(pinned.slots) == {}
    assert (done.returncode, done.stderr) == (0, "")
    [told] = _printed(done.stdout)
    assert (told["ended"], told["story_outcome"]) == (None, None)


@pytest.mark.parametrize("case", ["a-run-ended", "no-run-to-end"])
def test_end_names_new_session(case, launch_repository, tmp_path, monkeypatch):
    pinned = _Driven(launch_repository, tmp_path)
    if case == "no-run-to-end":
        [told] = pinned.made(pinned.end())
        assert told["ended"] is None
    else:
        seen = pinned.launched(pinned.call(), pinned.start_of(_SECOND), pinned.end())
        run, *_, told = _printed(seen.done.stdout)
        assert told["ended"] == run["run"]["run_id"]
    assert set(told) == {"ended", "story_outcome", "way_out"}
    said = told["way_out"]
    assert "start a new Claude Code session" in said and "\n" not in said
    # What leaves the session under the rules is named too, since each of the two looks like a new one.
    assert "`/clear`" in said and "`--resume`" in said and "`--continue`" in said
    if case == "no-run-to-end":
        return
    # And each of these is so: the run rules go on for the session, resumed or cleared, and for no new one.
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", pinned.env["ULTRACODE_STATE_ROOT"])
    import run_history

    common_dir, resumed, process = Path(os.path.realpath(pinned.repo / ".git")), (1, 2), (seen.pid, seen.start_time)

    def rules(session: str, identity: tuple[int, int]) -> bool:
        return run_history.ask("run_rules_apply", common_dir, run_history.hook_input(session), identity)

    assert [rules("sample-session", resumed), rules("cleared-sample-session", process)] == [True, True]
    assert rules("new-sample-session", resumed) is False


# ---------------------------------------------------------------------------
# An end that cannot go on
# ---------------------------------------------------------------------------


def _end_damaged(case: str, pinned: _Driven) -> tuple[str, str]:
    """Break what the case names after a story start; the call that ends the run, and what its refusal must name."""
    if case == "no-slot-while-a-run-is-open":
        return pinned.command([str(pinned.script), "--end"]), "found no fresh handoff slot"
    path = pinned.chain_file if case == "a-chain-that-does-not-read" else pinned.state_root / "tip" / f"{pinned.segment}.jsonl"
    path.write_text("sample\n" + path.read_text(encoding="utf-8"), encoding="utf-8")
    return pinned.end(), path.name


@pytest.mark.parametrize("case", ["no-slot-while-a-run-is-open", "a-chain-that-does-not-read", "a-tip-record-that-does-not-read"])
def test_end_refused_writes_nothing(case, launch_repository, tmp_path):
    pinned = _Driven(launch_repository, tmp_path)
    pinned.made(pinned.call(), pinned.start_of(_SECOND))
    call, named = _end_damaged(case, pinned)
    before = pinned.files()
    done = pinned.session(call).done
    assert (done.returncode, done.stdout) == (1, ""), done.stderr
    assert _changed_files(before, pinned.files(), pinned) == []
    assert named in done.stderr and "Traceback" not in done.stderr
    # What becomes of the run all the same.
    assert "could not end the run" in done.stderr and "a later launch closes it" in done.stderr


@pytest.mark.parametrize("case", ["a-git-file-of-no-layout", "a-git-link-to-nothing", "a-state-root-that-cannot-be-placed"])
def test_end_refused_in_a_repository_it_cannot_read(case, tmp_path):
    folder, variables, said = tmp_path, {}, "is not a .git layout UCG knows"
    if case == "a-git-file-of-no-layout":
        (folder / ".git").write_text("sample\n", encoding="utf-8")
    elif case == "a-git-link-to-nothing":
        (folder / ".git").symlink_to(tmp_path / "sample-nowhere")
    else:
        folder = _git_helper().init(tmp_path / "sample-repository")
        variables, said = {"ULTRACODE_STATE_ROOT": "sample-folder"}, "not an absolute path"
    done = _plain_start(["--end"], folder, **variables)
    assert (done.returncode, done.stdout) == (1, "")
    assert said in done.stderr and "could not end the run" in done.stderr and "Traceback" not in done.stderr


def test_end_cut_off_is_made_again(launch_repository, tmp_path):
    if os.geteuid() == 0:
        pytest.skip("root writes to a file that refuses writes")
    pinned = _Driven(launch_repository, tmp_path)
    run = pinned.made(pinned.call(), pinned.start_of(_SECOND))[0]["run"]
    pinned.chain_file.chmod(0o444)
    done = pinned.session(pinned.end()).done
    pinned.chain_file.chmod(0o600)
    assert (done.returncode, done.stdout) == (1, "") and "Traceback" not in done.stderr
    # The closing entry comes first, so a run that reads as ended has its last story's outcome.
    assert len(pinned.closings()) == 1 and [entry["entry"] for entry in pinned.chain()] == ["run-launch"]
    pinned.gate(_SECOND, "FAIL")
    [told] = pinned.made(pinned.end())
    assert told["ended"] == run["run_id"] and pinned.chain()[-1]["entry"] == "run-end"
    assert [_told(closing)[2] for closing in pinned.closings()] == ["advance", "reloop"]


@pytest.mark.parametrize("option", ["--epic", "--profile", "--mode", "--base"])
def test_end_takes_no_argument_of_a_launch(option, launch_repository, tmp_path):
    pinned = _Driven(launch_repository, tmp_path)
    pinned.made(pinned.call())
    value = {"--epic": _EPIC, "--profile": "light", "--mode": "attended", "--base": "main"}[option]
    before = pinned.chain()
    done = pinned.session(pinned.call([str(pinned.script), "--end", option, value])).done
    assert (done.returncode, done.stdout) == (2, "")
    assert option in done.stderr.splitlines()[-1] and "--end" in done.stderr.splitlines()[-1]
    assert pinned.chain() == before


# Holds the launch lock while the end it is given starts and waits for it, and closes the run meanwhile, as a launch of
# another session does that finds the process of a resumed run gone.
_CLOSED_MEANWHILE = _HELD.replace(
    '    print("the chain is there" if os.path.exists(chain) else "no chain yet", file=sys.stderr)\n',
    "    import json\n"
    "    with open(chain, 'r+') as entries:\n"
    "        [launch] = map(json.loads, entries.read().splitlines())\n"
    "        entries.write(json.dumps({'schema': 1, 'entry': 'run-end', 'run_id': launch['run_id'], 'reason': 'session-gone'}) + '\\n')\n",
)


def test_end_waits_for_a_launch_that_closes_its_run(launch_repository, tmp_path):
    assert _CLOSED_MEANWHILE != _HELD
    pinned = _Driven(launch_repository, tmp_path)
    pinned.made(pinned.call(), pinned.start_of(_SECOND))
    words = [str(pinned.script), "--end"]
    files = [str(pinned.state_root / "launch.lock"), str(pinned.chain_file)]
    holding = shlex.join([sys.executable, "-c", _CLOSED_MEANWHILE, *files, pinned.start, *_KERNEL_FLAGS, *words])
    [told] = pinned.made(pinned.guard(words), holding)
    assert told["ended"] is None and pinned.closings() == []
    assert [(entry["entry"], entry.get("reason")) for entry in pinned.chain()] == [("run-launch", None), ("run-end", "session-gone")]


# ---------------------------------------------------------------------------
# The closing entry of a run whose process is gone
# ---------------------------------------------------------------------------

# Each case of a gone run apart from the outcomes above: the story and the outcome its closing entry names, and what its
# reasons must name.
_GONE = {
    "its-record-lost": (_SECOND, "unreadable", "record"),
    "of-an-earlier-segment": (_SECOND, "advance", ""),
    "of-a-segment-it-was-re-pinned-into": (_SECOND, "defer", ""),
    "an-earlier-segment-whose-record-does-not-read": (_SECOND, "unreadable", "segment.jsonl"),
    "an-earlier-segment-whose-record-does-not-open": (_SECOND, "unreadable", "segment.jsonl"),
    "its-files-on-its-own-branch": (_SECOND, "advance", ""),
    "in-a-linked-worktree": (_SECOND, "defer", ""),
    "in-a-worktree-that-was-removed": (_SECOND, "unreadable", "NOT_EVALUATED"),
}


def _leave(case: str, pinned: _Driven, tmp_path: Path) -> tuple[dict, str, list[str]]:
    """Make the run of `case`, whose process ends; its record, the segment whose tip record its closing entry belongs
    in, and the words of the launch that finds it gone."""
    later, git = pinned.words(profile="production"), _git_helper().git
    if "worktree" in case:
        git(pinned.repo, "switch", "-q", "main")
        worktree = tmp_path / "sample-worktree"
        git(pinned.repo, "worktree", "add", "-q", str(worktree), f"ultracode/epic-{_EPIC}")
        pinned.gate(_SECOND, "CONCERNS", worktree / "sample-kept")
        pinned.gate(_SECOND, "FAIL", pinned.repo / "sample-kept")
        run = pinned.made(pinned.call(cwd=worktree), pinned.start_of(_SECOND, worktree))[0]["run"]
        if case == "in-a-worktree-that-was-removed":
            git(pinned.repo, "worktree", "remove", "--force", str(worktree))
        return run, pinned.segment, pinned.of_epic("62", profile="production")
    if case == "its-files-on-its-own-branch":
        git(pinned.repo, "add", "-f", "_bmad-output")
        git(pinned.repo, "commit", "-q", "-m", "Sample gate files")
    away = pinned.repo / "sample-kept"
    if case == "of-a-segment-it-was-re-pinned-into":
        run = pinned.made(pinned.call(), pinned.start_of(_FIRST))[0]["run"]
        pinned.gate(_SECOND, "CONCERNS", away)
        pinned.re_pin(_LATER, trace_output_dir=str(away))
        pinned.made(pinned.start_of(_SECOND))
        pinned.re_pin(_LATEST, trace_output_dir=str(pinned.trace))
        return run, _LATER, later
    run = pinned.made(pinned.call(), pinned.start_of(_FIRST), pinned.start_of(_SECOND))[0]["run"]
    if "earlier-segment" in case:
        pinned.gate(_SECOND, "CONCERNS", away)
        pinned.re_pin(_LATER, trace_output_dir=str(away))
    if case == "an-earlier-segment-whose-record-does-not-read":
        path = pinned.state_root / "segments" / pinned.segment / "segment.jsonl"
        path.write_text("sample\n" + path.read_text(encoding="utf-8"), encoding="utf-8")
    elif case == "an-earlier-segment-whose-record-does-not-open":
        path = pinned.state_root / "segments" / pinned.segment / "segment.jsonl"
        path.unlink()
        path.mkdir()
    elif case == "its-record-lost":
        (pinned.runs / f"{run['run_id']}.json").unlink()
    return run, pinned.segment, pinned.of_epic("62", profile="production") if case == "its-files-on-its-own-branch" else later


@pytest.mark.parametrize("case", [*_OUTCOMES, *_GONE])
def test_gone_run_outcome_recomputed(case, launch_repository, tmp_path):
    values = {"trace_output_dir": "{project-root}/sample-kept"} if "worktree" in case else None
    pinned = _Driven(launch_repository, tmp_path, values)
    if case in _GONE:
        run, segment, words = _leave(case, pinned, tmp_path)
        expected = _GONE[case]
    else:
        profile, change, outcome, named = _OUTCOMES[case]
        run = pinned.made(pinned.call(pinned.words(profile=profile)), pinned.start_of(_FIRST), pinned.start_of(_SECOND))[0]["run"]
        if change is not None:
            change(pinned, run)
        # The launch that closes the run has the other profile: the run's own record gives the one that counts.
        segment, words = pinned.segment, pinned.words(profile="production" if profile == "light" else "light")
        expected = (_SECOND, outcome, named)
    before = datetime.now(timezone.utc)
    [printed] = pinned.made(pinned.call(words, session_id="later-sample-session"))
    reason = "record-lost" if case == "its-record-lost" else "session-gone"
    assert printed["closed"] == [{"run_id": run["run_id"], "reason": reason}]
    assert _run_ends(pinned.chain()) == [(run["run_id"], reason)]
    if case == "its-files-on-its-own-branch":  # the launch took the files with the branch it left
        assert not pinned.trace.exists()
    assert [found for name in (pinned.segment, _LATER, _LATEST) if name != segment for found in pinned.closings(name)] == []
    [closing] = pinned.closings(segment)
    _is_the_outcome(closing["story_outcome"], *expected)
    held = {"run_id": run["run_id"], "story_outcome": closing["story_outcome"]}
    assert closing == {"schema": 1, "entry": "closing", **held, "written_at": _time_in(closing, before)}


def test_gone_runs_closed_by_one_launch(launch_repository, tmp_path):
    pinned = _Driven(launch_repository, tmp_path)
    # Each later run lives inside the session of the one before, so the three are open until every process has ended.
    # The last of them started no story.
    inner, idle = {"session_id": _OTHER_SESSION}, {"session_id": "idle-sample-session"}
    none = f"{pinned.elsewhere(pinned.call(**idle))} > /dev/null"
    second = " && ".join([pinned.call(pinned.words(profile="production"), **inner), pinned.start_of(_SECOND, **inner), none])
    pinned.made(pinned.call(), pinned.start_of(_FIRST), f"{pinned.elsewhere(second)} > /dev/null")
    first_id, second_id, idle_id = [entry["run_id"] for entry in pinned.chain()]
    pinned.assess(_SECOND, "FAIL")
    outer, later = {"session_id": "third-sample-session"}, {"session_id": "later-sample-session"}
    living = f"{pinned.call(**outer)} > /dev/null"
    # The next launch closes the three; the one after it, made while that run lives, closes none.
    pinned.made(living, f"{pinned.start_of(_THIRD, **outer)} > /dev/null", f"{pinned.elsewhere(pinned.call(**later))} > /dev/null")
    assert _run_ends(pinned.chain()) == [(run_id, "session-gone") for run_id in (first_id, second_id, idle_id)]
    assert [_told(closing) for closing in pinned.closings()] == [(first_id, _FIRST, "reloop"), (second_id, _SECOND, "reloop")]
    reasons = [" ".join(closing["story_outcome"]["reasons"]) for closing in pinned.closings()]
    assert reasons[0] != reasons[1], "the two outcomes were read from one story or under one profile"
    assert [entry["entry"] for entry in pinned.chain()] == ["run-launch"] * 3 + ["run-end"] * 3 + ["run-launch"] * 2


def test_gone_run_whose_tip_record_does_not_read_is_closed(launch_repository, tmp_path):
    pinned = _Driven(launch_repository, tmp_path)
    run = pinned.made(pinned.call(), pinned.start_of(_SECOND))[0]["run"]
    tip = pinned.state_root / "tip" / f"{pinned.segment}.jsonl"
    tip.write_text("sample\n" + tip.read_text(encoding="utf-8"), encoding="utf-8")
    held = tip.read_bytes()
    seen = pinned.launched(pinned.call(session_id="later-sample-session"))
    [printed] = _printed(seen.done.stdout)
    assert printed["closed"] == [{"run_id": run["run_id"], "reason": "session-gone"}]
    assert tip.read_bytes() == held
    # The launch says which run has no closing entry, and why.
    assert "is closed with no closing entry" in seen.done.stderr
    assert run["run_id"] in seen.done.stderr and tip.name in seen.done.stderr and "Traceback" not in seen.done.stderr


@pytest.mark.parametrize("case", ["its-tip-record-reads", "its-tip-record-does-not-read", "seeded-a-launch-that-goes-on"])
def test_refused_launch_closes_no_gone_run(case, launch_repository, tmp_path):
    pinned = _Driven(launch_repository, tmp_path)
    pinned.made(pinned.call(), pinned.start_of(_SECOND))
    if case == "its-tip-record-does-not-read":
        tip = pinned.state_root / "tip" / f"{pinned.segment}.jsonl"
        tip.write_text("sample\n" + tip.read_text(encoding="utf-8"), encoding="utf-8")
    before = pinned.files()
    goes_on = case.startswith("seeded-")
    done = pinned.session(pinned.call(pinned.of_epic("62", "--base", "main" if goes_on else "sample-nowhere"))).done
    changed = _changed_files(before, pinned.files(), pinned)
    if goes_on:
        assert done.returncode == 0 and str(pinned.chain_file) in changed, "a launch that closes the run changes no file"
        return
    assert (done.returncode, done.stdout) == (1, "") and "sample-nowhere" in done.stderr
    assert changed == []
    assert "closed" not in done.stderr


# ---------------------------------------------------------------------------
# The stage that launches a run
# ---------------------------------------------------------------------------


def test_preflight_stage_makes_the_launch_call():
    text = (_SCRIPTS.parent / "references" / "preflight.md").read_text(encoding="utf-8")
    call = (
        "<start path> -I -S -B {skill-root}/scripts/run_launch.py --epic <id> --profile <production|light> "
        "--mode <attended|headless>"
    )
    assert text.count("/scripts/run_launch.py") == 1
    assert text.index("## 2. Auto-remediation pass") < text.index(f"\n{call}") < text.index("## 3. ")
