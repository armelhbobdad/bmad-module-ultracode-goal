#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for two runs of two Epics at once, one in the main checkout and one in a linked worktree of it.

The segment record holds the folders of one checkout, the one its hooks were
armed in. Each run is judged by the files of its own checkout all the same: the
folders are read at their place there. The two checkouts hold opposite states
for the same story in every case, so a read of the wrong one gives another
outcome.

- `test_commit_judged_by_own_story`: a commit in either checkout is judged by
  the story pointer, the tests-ran marker, the recorded baseline and the
  acceptance-test checklist of its own run, each of them deciding alone in a
  case each way. The seeded cases are a guard that leaves the run's checkout
  out, with the folders of either checkout recorded last.
  `test_the_run_a_commit_is_judged_for`: whose run that is, after a `/clear`,
  after the run's end, made in the other checkout, and with the run's checkout
  gone, which the refusal then names. Its seeded case is a guard that takes the
  checkout of the working folder.
- `test_the_chain_is_read_once_in_a_call`: to know the run, the guard opens the
  run-history chain once for a commit, a kernel call, a file tool's call and a
  claude-mem call; its seeded case reads it anew at each question.
  `test_no_value_is_read_before_the_run_is_known`: a guard that asks for a
  folder before it knows whose call it is refuses the call, as its seeded case
  shows. `test_no_run_is_looked_for_in_the_eight_x_form`: armed as 8.0.0 armed
  it, the guard never opens the chain.
- `test_latch_of_own_checkout`: each session is held to the recall latch of its
  own run's checkout, on a claude-mem call and on a command that names the
  store, wherever it works. The seeded cases are the same two guards.
  `test_latch_of_the_other_checkout`: no session writes, removes or names in a
  command the latch of a checkout a run of the segment was launched in, its own
  latch there or not, and each may read it. Its seeded case is a guard that
  holds a session to every rule of that latch.
- `test_later_record_of_the_other_checkout`: the same outcomes for each run once
  the segment record names the other checkout's folders last, once that checkout
  is gone, after a segment launch in the worktree that was given no run values,
  and with the project below the top of its checkout. Its seeded case is a guard
  that reads every folder at another place.
- `test_the_end_rows_of_each_run`: the end plan rows of the segment two runs were
  launched in, from the sprint status of the checkout the Epic's own run was
  launched in, whichever checkout was armed last.
- `test_outcome_from_own_checkout`: the outcome of a worktree run's last story,
  from the files there, as each of its four readers takes it.
  `test_outcome_after_a_launch_with_no_values`,
  `test_outcome_of_a_run_whose_worktree_is_gone` and
  `test_outcome_after_a_stopped_start`: its edges.
- `test_a_launch_entry_of_the_older_shape`: a run whose launch entry repeats
  neither its Epic, its checkout nor its gate profile reads as one whose record
  is lost, at a story start, at its end and at the next launch.
- `test_two_epics_from_launch_to_close`: both runs, taking turns, from the
  launch through a story start, a commit and a gate to the close of the Epic,
  with UCG's hooks in the local settings files of both checkouts.
  `test_two_epics_on_the_main_checkouts_hooks`: the same with those hooks in the
  main checkout's file alone, which a worktree with no such file, and one whose
  file holds none of UCG's, run on.

Every session is a stand-in one and every call goes through the armed guard, as
`launched_run.py` says; the worktree and the commits are git's own. Every name,
key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NamedTuple

import pytest
from launched_run import (
    _Driven,
    _EPIC,
    _FIRST,
    _OTHER_SESSION,
    _Pinned,
    _SCRIPTS,
    _append,
    _copy_of_scripts,
    _git_helper,
    _printed,
    _records,
    _stand_in,
)

_OTHER_EPIC, _SESSION = "62", "sample-session"
# The story current in both checkouts, and one that no checkout has swept.
_STORY, _UNSWEPT = _FIRST, "61-9-sample-story"
_ACCEPTANCE = "tests/acceptance/sample.spec.ts"
_COMMIT = "git commit -q -m 'Sample work'"
_BELOW = "sample-project"
_LOCAL_SETTINGS = Path(".claude") / "settings.local.json"


class _Side:
    """One checkout of the repository and the run made there: its Epic, its session, and the folders of its project, which
    lies at the top of the checkout until `in_project` names a place below it."""

    gate, assess, swept = _Driven.gate, _Driven.assess, _Driven.swept

    def __init__(self, checkout: Path, epic: str, session: str):
        self.checkout, self.epic, self.session = checkout, epic, session
        self.in_project("")

    def in_project(self, place: str) -> None:
        self.root = self.checkout / place
        self.impl, self.assessments = (self.root / "_bmad-output" / name for name in ("implementation-artifacts", "test-artifacts"))
        self.trace = self.assessments / "traceability"

    @property
    def folders(self) -> dict[str, str]:
        """The run values a launch in this checkout records."""
        return {"implementation_artifacts": str(self.impl), "test_artifacts": str(self.assessments), "trace_output_dir": str(self.trace)}

    @property
    def stories(self) -> list[str]:
        return [f"{self.epic}-{number}-sample-story" for number in (1, 2, 3)]

    def sprint(self, epic: str, **statuses: str) -> None:
        """A sprint file that holds the first stories of `epic`, one for each of `statuses`."""
        rows = "".join(f"  {epic}-{number}-sample-story: {status}\n" for number, status in enumerate(statuses.values(), 1))
        self.impl.mkdir(parents=True, exist_ok=True)
        (self.impl / "sprint-status.yaml").write_text(f"development_status:\n  epic-{epic}: in-progress\n{rows}", encoding="utf-8")


class _Seen(NamedTuple):
    """One call a session made through the armed guard: its exit code, the reason of a deny, and whether HEAD moved."""

    code: int
    reason: str
    moved: bool

    @property
    def outcome(self) -> str:
        """`refused` or `committed`: anything between the two fails the test."""
        assert (self.code, bool(self.reason), self.moved) in ((2, True, False), (0, False, True)), self
        return "committed" if self.moved else "refused"


class _Beside(_Pinned):
    """A repository a segment launch pinned in its main checkout, `main`, whose folders it recorded, and a linked worktree
    of it, `worktree`, on the branch of another Epic, whose local settings file holds the same hooks. With `below`, a
    project lies below the top of each checkout too. With `armed` false, the worktree is on no branch and has no such
    file, and the main checkout is on `main`."""

    of_epic, start_of, end, made, closings = _Driven.of_epic, _Driven.start_of, _Driven.end, _Driven.made, _Driven.closings

    def __init__(self, fixture, tmp_path: Path, scripts: Path = _SCRIPTS, *, below: bool = False, armed: bool = True):
        self.git = _git_helper().git
        self.main = _Side(Path(os.path.realpath(fixture.repo)), _EPIC, _SESSION)
        if below:
            for name in (".claude/skills", "_bmad"):
                shutil.copytree(fixture.repo / name, fixture.repo / _BELOW / name)
            (fixture.repo / _BELOW / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
            _git_helper().commit(fixture.repo, "Sample project below the top")
        super().__init__(fixture, tmp_path, scripts, branch=armed, values=self.main.folders)
        self.common_dir = fixture.repo / ".git"
        self.worktree = _Side(Path(os.path.realpath(tmp_path)) / "sample-worktree", _OTHER_EPIC, _OTHER_SESSION)
        branch = ("-b", f"ultracode/epic-{_OTHER_EPIC}") if armed else ("--detach",)
        self.git(fixture.repo, "worktree", "add", "-q", *branch, str(self.worktree.checkout), "main")
        if armed:
            settings = Path(".claude") / "settings.local.json"
            shutil.copy(fixture.repo / settings, self.worktree.checkout / settings)
        self.base = self.head(self.main.checkout)

    def beside(self, side: _Side) -> _Side:
        """The other one of the two."""
        return self.worktree if side is self.main else self.main

    def head(self, checkout: Path) -> str:
        return self.git(checkout, "rev-parse", "HEAD").strip()

    # The calls of the sessions.

    def launch_of(self, side: _Side, **options) -> str:
        """The launch of the Epic of `side`, from its checkout, by its session."""
        return self.call(self.of_epic(side.epic, **options), side.checkout, session_id=side.session)

    def both_launched(self) -> None:
        """The run of each checkout, the worktree's launched while the session of the main checkout's goes on."""
        self.launched(self.launch_of(self.main), self.elsewhere(self.launch_of(self.worktree)))
        assert [entry["entry"] for entry in self.chain()] == ["run-launch", "run-launch"]

    def tool(self, command: str, cwd: Path, session: str, *, hook: str | None = None, **changed) -> str:
        """The shell text of a Bash call of `command` that the session `session` makes in `cwd`: the armed guard on it, then
        the command where the guard lets it through."""
        return f"{self.asked(command, cwd, session, hook=hook, **changed)} && (cd {shlex.quote(str(cwd))} && {command})"

    def asked(self, command: str, cwd: Path, session: str, *, hook: str | None = None, **changed) -> str:
        """The shell text that runs the armed guard on a call, a Bash call of `command` unless `changed` names a tool."""
        event = self.tmp_path / f"sample-event-{len(list(self.tmp_path.glob('sample-event-*')))}"
        given = {"session_id": session, "agent_id": None, "agent_type": None, **changed}
        event.write_text(json.dumps(_stand_in().hook_input(command, cwd, **given)), encoding="utf-8")
        return f"CLAUDE_PID=$PPID /bin/sh -c {shlex.quote(hook or self.hook)} < {shlex.quote(str(event))}"

    def tried(self, text: str, cwd: Path) -> _Seen:
        """The last call of the session that makes the calls `text`, whose commits are made in `cwd`."""
        before = self.head(cwd)
        done = self.session(text).done
        assert "Traceback" not in done.stderr, done.stderr
        denied = _printed(done.stdout) if done.returncode else []
        reason = denied[-1]["hookSpecificOutput"]["permissionDecisionReason"] if denied else ""
        return _Seen(done.returncode, reason, self.head(cwd) != before)

    def commit(self, session: str, cwd: Path) -> _Seen:
        """A commit of a change staged in the checkout `cwd`, as the session `session` makes it."""
        self.stage(cwd)
        return self.tried(self.tool(_COMMIT, cwd, session), cwd)

    def stage(self, checkout: Path) -> None:
        """A change of the checkout, staged, beside an acceptance test that is still skipped."""
        change, test = checkout / "sample-change.txt", checkout / _ACCEPTANCE
        change.write_text(f"a change on {self.head(checkout)}\n", encoding="utf-8")
        test.parent.mkdir(parents=True, exist_ok=True)
        test.write_text('test.skip("signs the sample user in", () => {});\n', encoding="utf-8")
        self.git(checkout, "add", "--", change.name, _ACCEPTANCE)

    def ends(self) -> list[tuple[str, str | None]]:
        """The run each run-end entry of the chain names and the reason it holds, None for the run's own."""
        return [(entry["run_id"], entry.get("reason")) for entry in self.chain() if entry["entry"] == "run-end"]

    # The segment record.

    def record(self) -> Path:
        """The record of the current segment, the latest there is."""
        return max((self.state_root / "segments").glob("seg-*")) / "segment.jsonl"

    def recorded_in(self, side: _Side) -> None:
        """An entry that arms the hooks in the project of `side` and records the folders there, as a pin break writes one."""
        _records()
        from lib import launch_steps

        armed = launch_steps.armed_fields(side.root, "/sample/skill")
        _append(self.record(), {"entry": "pin-break", **armed, "workflow_values": side.folders})

    def segment_launch(self, side: _Side, *more: str) -> dict:
        """A segment launch in the project of `side`, for a boundary declaration, with the options `more`; what it printed."""
        declared = {"entry": "boundary-declaration", "written_at": "2026-01-01T00:00:01Z", "segment": self.record().parent.name}
        _append(self.state_root / "resolve" / "step-log.jsonl", declared)
        done = self.fixture.run(script=self.script.with_name("preflight_check.py"), project_root=side.root, args=more)
        assert done.returncode == 0, done.stderr
        launch = json.loads(done.stdout)["launch"]
        assert launch["reason"] == "boundary-re-pin" and self.record().parent.name == launch["segment"] != self.segment
        return launch

    def remove(self, side: _Side) -> None:
        """The checkout of `side` gone: the worktree whole, and every file of the main checkout but what git keeps of the
        repository in it, without which there is no worktree."""
        if side is self.worktree:
            self.git(self.main.checkout, "worktree", "remove", "--force", str(side.checkout))
            assert not side.checkout.exists()
            return
        for path in side.checkout.iterdir():
            if path.name != ".git":
                shutil.rmtree(path) if path.is_dir() and not path.is_symlink() else path.unlink()
        assert not side.impl.exists() and os.listdir(side.checkout) == [".git"]


# ---------------------------------------------------------------------------
# What judges a commit
# ---------------------------------------------------------------------------

# Each thing that judges a commit: the folder its file is in, the file, its text where the story is not ready, None for no
# such file, how the deny starts, and the file of the checkout it names, None where that rule names none.
_THINGS = {
    "marker": ("impl", f".tests-ran-{_STORY}", None, "Tests-ran guard", f".tests-ran-{_STORY}"),
    "pointer": ("impl", ".current-story", f"{_UNSWEPT}\n", "Tests-ran guard", f".tests-ran-{_UNSWEPT}"),
    "baseline": ("impl", f".baseline-{_STORY}", "0" * 40 + "\n", "Marker-freshness guard", f".baseline-{_STORY}"),
    "checklist": ("assessments", f"atdd-checklist-{_STORY}.md", f"- criterion 1 -> `{_ACCEPTANCE}`\n", "Un-skip proof", None),
}


def _files_of(world: _Beside, not_ready: str | None) -> dict[tuple[str, str], str | None]:
    """The text of each file that judges a commit, the one of the thing `not_ready` as an unready story has it."""
    ready = {
        "marker": f"baseline={world.base}\nscope=full\n",
        "pointer": f"{_STORY}\n",
        "baseline": f"{world.base}\n",
        "checklist": "# Acceptance checklist, of a story with no acceptance test\n",
    }
    return {(folder, name): text if thing == not_ready else ready[thing] for thing, (folder, name, text, *_) in _THINGS.items()}


def _put(world: _Beside, side: _Side, not_ready: str | None) -> None:
    """The files that judge a commit in the folders of `side`, the story there ready but for the thing `not_ready`."""
    for (folder, name), text in _files_of(world, not_ready).items():
        path = getattr(side, folder) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8") if text is not None else path.unlink(missing_ok=True)


def _held(side: _Side) -> dict[str, str | None]:
    """What each thing's file holds in the folders of `side`, None for no file."""
    paths = {thing: getattr(side, folder) / name for thing, (folder, name, *_) in _THINGS.items()}
    return {thing: path.read_text(encoding="utf-8") if path.is_file() else None for thing, path in paths.items()}


def _refused_for(seen: _Seen, thing: str, side: _Side) -> None:
    """The check that `seen` was refused for the thing `thing` as the folders of `side` hold it."""
    folder, _name, _text, rule, named = _THINGS[thing]
    assert seen.outcome == "refused" and seen.reason.startswith(rule), seen
    assert named is None or str(getattr(side, folder) / named) in seen.reason, seen


def _outcomes(world: _Beside, thing: str, not_ready: _Side) -> dict[str, _Seen]:
    """A commit in each of the two checkouts, each by the session of the run there, with the thing `thing` alone not ready
    in the checkout of `not_ready` and the same story ready in the other."""
    _put(world, not_ready, thing)
    _put(world, world.beside(not_ready), None)
    here, there = _held(not_ready), _held(world.beside(not_ready))
    assert {name for name in _THINGS if here[name] != there[name]} == {thing}
    return {name: world.commit(side.session, side.checkout) for name, side in (("main", world.main), ("worktree", world.worktree))}


_IN = {"in-the-worktree": "worktree", "in-the-main-checkout": "main"}
_JUDGED = {f"no-{thing}-of-a-ready-story-{where}": (thing, side) for thing in _THINGS for where, side in _IN.items()}
# The guard's own line that gives the values the run's checkout, and what a guard that leaves it out has there.
_WITH_THE_CHECKOUT = "    return workflow_values(_record_entries(_pinned_common_dir()), _run_checkout())\n"
_WITHOUT_IT = "    return workflow_values(_record_entries(_pinned_common_dir()), None)\n"


def _kernel(tmp_path: Path, *changes: tuple[str, str], script: str = "hooks/guard_pretooluse.py") -> Path:
    """The scripts folder of a copy of the kernel with each of `changes` made in its `script`."""
    scripts = _copy_of_scripts(tmp_path / "sample-kernel")
    source = scripts / script
    text = source.read_text(encoding="utf-8")
    for old, new in changes:
        assert text.count(old) == 1, f"{script} holds {old!r} {text.count(old)} times, not once"
        text = text.replace(old, new)
    source.write_text(text, encoding="utf-8")
    return scripts


# The guard's own line that names the run's checkout, and one that takes the checkout of the call's working folder for it.
_OF_THE_RUN = '    return None if run is None else run.get("checkout")\n'
_OF_THE_WORKING_FOLDER = '    return None if run is None else str(checkout_top(_judged_events[-1].get("cwd"), None))\n'


@pytest.mark.parametrize(
    "case", [*_JUDGED, "seeded-the-runs-checkout-left-out", "seeded-the-runs-checkout-left-out-with-the-worktrees-folders-recorded-last"]
)
def test_commit_judged_by_own_story(case, launch_repository, tmp_path):
    if case.startswith("seeded"):
        world = _Beside(launch_repository, tmp_path, _kernel(tmp_path, (_WITH_THE_CHECKOUT, _WITHOUT_IT)))
        world.both_launched()
        recorded = world.main
        if case.endswith("recorded-last"):
            recorded = world.worktree
            world.recorded_in(recorded)
        # The two outcomes of the other checkout's run turn over, and those of the run of the recorded folders stay.
        for not_ready, outcome in ((world.beside(recorded), "committed"), (recorded, "refused")):
            seen = _outcomes(world, "marker", not_ready)
            assert (seen["worktree"].outcome, seen["main"].outcome) == (outcome, outcome)
        return
    thing, where = _JUDGED[case]
    world = _Beside(launch_repository, tmp_path)
    world.both_launched()
    not_ready = getattr(world, where)
    seen = _outcomes(world, thing, not_ready)
    _refused_for(seen.pop(where), thing, not_ready)
    [other] = seen.values()
    assert other.outcome == "committed", other


_JUDGED_FOR = ["cleared-in-the-runs-process", "after-the-runs-end", "made-in-the-other-checkout", "with-the-runs-checkout-gone"]


@pytest.mark.parametrize("case", [*_JUDGED_FOR, "seeded-the-checkout-of-the-working-folder"])
def test_the_run_a_commit_is_judged_for(case, launch_repository, tmp_path):
    seeded = case.startswith("seeded")
    world = _Beside(launch_repository, tmp_path, _kernel(tmp_path, (_OF_THE_RUN, _OF_THE_WORKING_FOLDER)) if seeded else _SCRIPTS)
    side = world.worktree
    if seeded or case == "made-in-the-other-checkout":
        world.both_launched()
        for own in (world.main, world.worktree):
            other = world.beside(own)
            for not_ready, outcome in ((own, "committed" if seeded else "refused"), (other, "refused" if seeded else "committed")):
                _put(world, not_ready, "marker")
                _put(world, world.beside(not_ready), None)
                seen = world.commit(own.session, other.checkout)
                assert seen.outcome == outcome, (not_ready.checkout, seen)
                if outcome == "refused":
                    _refused_for(seen, "marker", not_ready)
        return
    if case == "cleared-in-the-runs-process":
        # Another session id in the process that launched the run: still its run, by the process.
        _put(world, side, None)
        _put(world, world.main, "marker")
        world.stage(side.checkout)
        launched, commit = world.launch_of(side), world.tool(_COMMIT, side.checkout, "cleared-sample-session")
        assert world.tried(f"{launched} >&2 && {commit}", side.checkout).outcome == "committed"
        return
    world.both_launched()
    if case == "after-the-runs-end":
        world.launched(world.end(side.checkout, session_id=side.session))
        assert [reason for _run, reason in world.ends()] == [None]
        for not_ready, outcome in ((side, "refused"), (world.main, "committed")):
            assert _outcomes(world, "marker", not_ready)["worktree"].outcome == outcome
        return
    # Its folders are read where they were, and never in the checkout that is left.
    world.remove(side)
    _put(world, world.main, None)
    seen = world.commit(side.session, world.main.checkout)
    assert seen.outcome == "refused" and "no tests-ran marker for the current story (unknown)" in " ".join(seen.reason.split()), seen
    [run_id] = [record["run_id"] for record in world.records().values() if record["session_id"] == side.session]
    assert f"The checkout this session's run {run_id} was launched in, {side.checkout}, is gone" in " ".join(seen.reason.split()), seen
    assert not side.checkout.exists()
    assert world.commit(world.main.session, world.main.checkout).outcome == "committed"


# ---------------------------------------------------------------------------
# What the guard reads to know the run
# ---------------------------------------------------------------------------

# The guard's entry point, and one that first has the process write a line for each time it opens the run-history chain:
# a line that names the mode for `open`, one that names none for `os.open`, both where the first is given an opener.
_ENTRY_POINT = 'if __name__ == "__main__":\n    main()\n'
_COUNTING = """\
def _sample_count(event, given):
    if event == "open" and str(given[0]).endswith("run-history.jsonl"):
        with open({!r}, "a", encoding="utf-8") as counted:
            counted.write(f"{{given[1]}}\\n")


if __name__ == "__main__":
    sys.addaudithook(_sample_count)
    main()
"""
# The guard's own line that takes a log it has read already, and one that reads it anew.
_READ_ONCE = "    return _read_run_log(kind, common_dir) if _armed_scalar() is None else _run_log_once(kind, str(common_dir))\n"
_READ_ANEW = "    return _read_run_log(kind, common_dir)\n"
# The kinds of call, each of the worktree's run: the text that asks the guard about it.
_ASKS = {
    "a-commit": lambda world, side: world.asked(_COMMIT, side.checkout, side.session),
    "a-kernel-call": lambda world, side: world.guard([str(world.script), "--end"], side.checkout, session_id=side.session),
    "a-kernel-call-of-an-attended-step": lambda world, side: world.guard(
        [str(world.script.with_name("resolve_write.py")), "--kind", "red-close", "--answer-file", "/sample/answer.txt"],
        side.checkout,
        session_id=side.session,
    ),
    "a-call-of-a-file-tool": lambda world, side: world.asked(
        "", side.checkout, side.session, tool_name="Write", tool_input={"file_path": str(side.checkout / "sample.txt"), "content": "sample\n"}
    ),
    "a-call-of-claude-mem": lambda world, side: world.asked(
        "", side.checkout, side.session, tool_name="mcp__plugin_claude-mem_mcp-search__search", tool_input={"query": "sample"}
    ),
}


def _reads(world: _Beside, kept: Path, text: str) -> int:
    """How often the guard opens the run-history chain to answer the call `text`, which it lets through."""
    kept.write_text("", encoding="utf-8")
    done = world.session(text).done
    assert (done.returncode, done.stderr) == (0, ""), done
    opened = kept.read_text(encoding="utf-8").splitlines()
    return max(opened.count("None"), len(opened) - opened.count("None"))


@pytest.mark.parametrize("kind", [*_ASKS, "seeded-each-log-read-anew"])
def test_the_chain_is_read_once_in_a_call(kind, launch_repository, tmp_path):
    kept = tmp_path / "sample-counted"
    seeded = kind.startswith("seeded")
    changes = [(_ENTRY_POINT, _COUNTING.format(str(kept))), *([(_READ_ONCE, _READ_ANEW)] if seeded else [])]
    world = _Beside(launch_repository, tmp_path, _kernel(tmp_path, *changes))
    world.both_launched()
    side = world.worktree
    _put(world, side, None)
    world.stage(side.checkout)
    counts = {name: _reads(world, kept, ask(world, side)) for name, ask in _ASKS.items() if seeded or name == kind}
    if not seeded:
        assert counts == {kind: 1}
        return
    # A call that asks for the run alone reads the chain once either way; one that may change a latch asks whose runs' latches
    # there are too, and an attended step for more than that.
    assert counts.pop("a-call-of-claude-mem") == 1 and all(count > 1 for count in counts.values()), counts


# The guard's own line that learns whose call it is, and one that reads the values before it does.
_LEARNED = "    _judged_events.append(event)\n"


@pytest.mark.parametrize("case", ["the-guard-as-it-is", "seeded-the-values-read-before-the-call"])
def test_no_value_is_read_before_the_run_is_known(case, launch_repository, tmp_path):
    """A guard that asks for a value before it has read whose call it is refuses the call: it takes no folder of another
    checkout in its place."""
    changes = [(_LEARNED, f"    _kernel_values()\n{_LEARNED}")] if case.startswith("seeded") else []
    world = _Beside(launch_repository, tmp_path, _kernel(tmp_path, *changes) if changes else _SCRIPTS)
    # A session of no run, whose commit no folder on record refuses.
    side = world.worktree
    _put(world, side, None)
    _put(world, world.main, None)
    seen = world.commit(side.session, side.checkout)
    if not changes:
        assert seen.outcome == "committed", seen
        return
    assert seen.outcome == "refused" and "a value of the segment record was asked for before the hook input was read" in " ".join(seen.reason.split()), seen


def test_no_run_is_looked_for_in_the_eight_x_form(launch_repository, tmp_path):
    """The guard armed as 8.0.0 armed it takes its folders from its environment, on a pinned repository too."""
    kept = tmp_path / "sample-counted"
    world = _Beside(launch_repository, tmp_path, _kernel(tmp_path, (_ENTRY_POINT, _COUNTING.format(str(kept)))))
    world.both_launched()
    side = world.worktree
    _put(world, side, None)
    _put(world, world.main, "marker")
    guard = world.script.with_name("hooks") / "guard_pretooluse.py"
    given = {"ULTRACODE_IMPL_ARTIFACTS": str(world.main.impl), "ULTRACODE_TEST_ARTIFACTS": str(world.main.assessments)}
    hook = " ".join([*(f"{name}={shlex.quote(value)}" for name, value in given.items()), shlex.quote(sys.executable), shlex.quote(str(guard))])
    world.stage(side.checkout)
    kept.write_text("", encoding="utf-8")
    seen = world.tried(world.tool(_COMMIT, side.checkout, side.session, hook=hook), side.checkout)
    _refused_for(seen, "marker", world.main)
    assert kept.read_text(encoding="utf-8") == ""


# ---------------------------------------------------------------------------
# The recall latch
# ---------------------------------------------------------------------------


def _latch(side: _Side) -> Path:
    import run_history

    return side.impl / run_history.guard()._MEM_STATE_FILENAME


def _latched_in(world: _Beside, side: _Side) -> Path:
    """A green recall latch in the checkout of `side` and none in the other; a file of the store it names."""
    store = world.tmp_path / "sample-store"
    store.mkdir(exist_ok=True)
    held = {"latch_version": 2, "store_ok": True, "backend": "jsonl", "recall": "on", "store": str(store), "run_id": "sample-run"}
    _latch(side).parent.mkdir(parents=True, exist_ok=True)
    _latch(side).write_text(json.dumps(held), encoding="utf-8")
    _latch(world.beside(side)).unlink(missing_ok=True)
    (store / "sample.jsonl").write_text("{}\n", encoding="utf-8")
    return store / "sample.jsonl"


def _held_to_a_latch(world: _Beside, side: _Side, held_in: _Side, *kinds: str, at: _Side | None = None) -> set[bool]:
    """Whether the guard refuses each call of `kinds` that the session of the run of `side` makes, in the checkout of `at` or
    its own when None, while the checkout of `held_in` alone holds a latch. A deny must name that latch."""
    kept, answers = _latched_in(world, held_in), set()
    calls = {
        "claude-mem": ("", {"tool_name": "mcp__plugin_claude-mem_mcp-search__search", "tool_input": {"query": "sample"}}),
        "store": (f"/bin/cat {shlex.quote(str(kept))}", {}),
    }
    own = side if at is None else at
    where = own.checkout if own.checkout.exists() else world.main.checkout
    for kind in kinds:
        command, changed = calls[kind]
        done = world.session(world.asked(command, where, side.session, **changed)).done
        assert done.returncode in (0, 2) and "Traceback" not in done.stderr, done.stderr
        if done.returncode == 2:
            reason = _printed(done.stdout)[-1]["hookSpecificOutput"]["permissionDecisionReason"]
            assert "Cross-Session Recall guard" in reason and str(_latch(held_in)) in reason, reason
        answers.add(done.returncode == 2)
    return answers


_LATCHED = {f"{kind}-with-the-latch-{where}": (kind, side) for kind in ("claude-mem", "store") for where, side in _IN.items()}


@pytest.mark.parametrize(
    "case", [*_LATCHED, "seeded-the-runs-checkout-left-out", "made-in-the-other-checkout", "seeded-the-checkout-of-the-working-folder"]
)
def test_latch_of_own_checkout(case, launch_repository, tmp_path):
    if case.endswith(("other-checkout", "working-folder")):
        seeded = case.startswith("seeded")
        world = _Beside(launch_repository, tmp_path, _kernel(tmp_path, (_OF_THE_RUN, _OF_THE_WORKING_FOLDER)) if seeded else _SCRIPTS)
        world.both_launched()
        for own in (world.main, world.worktree):
            other = world.beside(own)
            assert _held_to_a_latch(world, own, own, "claude-mem", "store", at=other) == {not seeded}
            assert _held_to_a_latch(world, own, other, "claude-mem", "store", at=other) == {seeded}
        return
    if case.startswith("seeded"):
        world = _Beside(launch_repository, tmp_path, _kernel(tmp_path, (_WITH_THE_CHECKOUT, _WITHOUT_IT)))
        world.both_launched()
        for held_in, held in ((world.worktree, False), (world.main, True)):
            assert _held_to_a_latch(world, world.worktree, held_in, "claude-mem", "store") == {held}
            assert _held_to_a_latch(world, world.main, held_in, "claude-mem", "store") == {held}
        return
    kind, where = _LATCHED[case]
    world = _Beside(launch_repository, tmp_path)
    world.both_launched()
    held_in = getattr(world, where)
    assert _held_to_a_latch(world, held_in, held_in, kind) == {True}
    assert _held_to_a_latch(world, world.beside(held_in), held_in, kind) == {False}


# Each call that names the latch `path` and may change it.
_CHANGES = {
    "a-write": lambda path: ("", {"tool_name": "Write", "tool_input": {"file_path": path, "content": "{}\n"}}),
    "an-edit": lambda path: ("", {"tool_name": "Edit", "tool_input": {"file_path": path, "old_string": "on", "new_string": "off"}}),
    "a-multi-edit": lambda path: (
        "",
        {"tool_name": "MultiEdit", "tool_input": {"file_path": path, "edits": [{"old_string": "on", "new_string": "off"}]}},
    ),
    "a-notebook-edit": lambda path: ("", {"tool_name": "NotebookEdit", "tool_input": {"notebook_path": path, "new_source": "sample"}}),
    "a-command": lambda path: (f"rm -f {shlex.quote(path)}", {}),
}
# Whose session makes it: the run's of the other checkout, that one's once its run has ended, or one of no run.
_CALLERS = ("the-other-run", "the-other-run-with-a-latch-of-its-own", "the-other-run-after-its-end", "no-run")
_BOTH_WAYS = {f"{kind}-of-{caller}": (kind, caller) for kind in ("a-write", "a-command") for caller in _CALLERS}
_BOTH_WAYS |= {f"{kind}-of-the-other-run": (kind, "the-other-run") for kind in ("an-edit", "a-multi-edit", "a-notebook-edit")}
# A command that holds the file name alone names the latch of any checkout, the session's own first.
del _BOTH_WAYS["a-command-of-the-other-run-with-a-latch-of-its-own"]
_ONE_RULE = "            _held_to(event, latch, _latch_path_gate)\n"
_EVERY_RULE = "            _held_to(event, latch, _latch_gate)\n"


def _asks(world: _Beside, side: _Side, session: str, command: str, changed: dict) -> tuple[bool, str]:
    """Whether the guard refuses the call that the session `session` makes in the checkout of `side`, and what it says."""
    done = world.session(world.asked(command, side.checkout, session, **changed)).done
    assert done.returncode in (0, 2) and "Traceback" not in done.stderr, done.stderr
    return done.returncode == 2, _printed(done.stdout)[-1]["hookSpecificOutput"]["permissionDecisionReason"] if done.returncode else ""


@pytest.mark.parametrize("case", [*_BOTH_WAYS, "seeded-every-rule-of-that-latch"])
def test_latch_of_the_other_checkout(case, launch_repository, tmp_path):
    if case.startswith("seeded"):
        world = _Beside(launch_repository, tmp_path, _kernel(tmp_path, (_ONE_RULE, _EVERY_RULE)))
        world.both_launched()
        # The store that latch names is then kept from the other run too.
        assert _held_to_a_latch(world, world.main, world.worktree, "store") == {True}
        return
    kind, caller = _BOTH_WAYS[case]
    world = _Beside(launch_repository, tmp_path)
    world.both_launched()
    for held_in in (world.worktree, world.main):
        side = world.beside(held_in)
        _latched_in(world, held_in)
        path, session = _latch(held_in), "sample-session-of-no-run" if caller == "no-run" else side.session
        if caller.endswith("after-its-end"):
            world.launched(world.end(side.checkout, session_id=session))
        if caller.endswith("of-its-own"):
            _latch(side).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(path, _latch(side))
        denied, reason = _asks(world, side, session, *_CHANGES[kind](str(path)))
        assert denied and f"The run latch {path} is present" in reason and "Cross-Session Recall guard" in reason, reason
        read = {"tool_name": "Read", "tool_input": {"file_path": str(path)}}
        assert _asks(world, side, session, "", read) == (False, "")
        # Once that checkout holds none, its place is a path like any other.
        path.unlink()
        if caller == "the-other-run":
            assert _asks(world, side, session, *_CHANGES[kind](str(path))) == (False, "")


# ---------------------------------------------------------------------------
# A later record of the other checkout
# ---------------------------------------------------------------------------


def _later_record(world: _Beside, own: _Side, other: _Side) -> None:
    """The folders of the run's own checkout, then those of the other, each recorded with that checkout armed."""
    world.recorded_in(own)
    world.recorded_in(other)


def _later_record_and_gone(world: _Beside, own: _Side, other: _Side) -> None:
    _later_record(world, own, other)
    world.remove(other)


def _launch_with_no_values(world: _Beside, own: _Side, other: _Side) -> None:
    world.segment_launch(world.worktree)
    assert json.loads(world.record().read_text(encoding="utf-8").splitlines()[0])["armed_checkout"] == str(world.worktree.checkout)


def _launch_below_the_top_and_gone(world: _Beside, own: _Side, other: _Side) -> None:
    for side in (own, other):
        side.in_project(_BELOW)
    world.segment_launch(other, "--workflow-values", json.dumps(other.folders))
    world.remove(other)


def _older_entry_below_the_top(world: _Beside, own: _Side, other: _Side) -> None:
    """The same launch, its entry with no place of the project, as one written before entries held it, and its checkout there."""
    for side in (own, other):
        side.in_project(_BELOW)
    world.segment_launch(other, "--workflow-values", json.dumps(other.folders))
    held = [json.loads(line) for line in world.record().read_text(encoding="utf-8").splitlines()]
    known = {"armed_checkout", "skill_root"}
    kept = [{name: value for name, value in entry.items() if not name.startswith("armed_") or name in known} for entry in held]
    assert kept != held, "the arming entry holds no place"
    world.record().write_text("".join(json.dumps(entry) + "\n" for entry in kept), encoding="utf-8")


def _re_arm_in_the_worktree(world: _Beside, own: _Side, other: _Side) -> None:
    """An entry that arms the worktree and records no folder, as `rearm.py` typed there writes one: the folders on record
    stay those of the main checkout."""
    world.recorded_in(world.worktree)
    armed = json.loads(world.record().read_text(encoding="utf-8").splitlines()[-1])
    world.recorded_in(world.main)
    del armed["workflow_values"]
    _append(world.record(), {**armed, "entry": "re-arm"})


def _each_folder_from_another_checkout(world: _Beside, own: _Side, other: _Side) -> None:
    """The implementation-artifacts folder recorded with the run's own checkout armed, the others with the other one."""
    world.recorded_in(other)
    world.recorded_in(own)
    held = [json.loads(line) for line in world.record().read_text(encoding="utf-8").splitlines()]
    held[-1]["workflow_values"] = {"implementation_artifacts": str(own.impl)}
    world.record().write_text("".join(json.dumps(entry) + "\n" for entry in held), encoding="utf-8")


_LATER = {
    "after-a-later-record-of-the-other-checkout": _later_record,
    "after-that-checkout-was-removed": _later_record_and_gone,
    "after-a-segment-launch-in-the-worktree-with-no-values": _launch_with_no_values,
    "with-the-project-below-the-top-and-the-armed-checkout-removed": _launch_below_the_top_and_gone,
    "with-the-project-below-the-top-and-an-entry-of-no-place": _older_entry_below_the_top,
    "after-a-re-arm-in-the-worktree": _re_arm_in_the_worktree,
    "with-each-folder-recorded-from-another-checkout": _each_folder_from_another_checkout,
}
_RUNS = {"the-main-checkouts-run": "main", "the-worktrees-run": "worktree"}
_AFTER = [pytest.param(run, later, id=f"{run}-{later}") for run in _RUNS for later in _LATER]
# The guard's own line that takes a folder from the values, and one that moves each folder it takes.
_TAKEN = "    return Path(folder) if isinstance(folder, str) and os.path.isabs(folder) else None\n"
_MOVED = '    return Path(folder, "sample-moved") if isinstance(folder, str) and os.path.isabs(folder) else None\n'


@pytest.mark.parametrize("run, later", [*_AFTER, pytest.param("the-main-checkouts-run", "seeded", id="seeded-every-folder-moved")])
def test_later_record_of_the_other_checkout(run, later, launch_repository, tmp_path):
    if later == "seeded":
        world = _Beside(launch_repository, tmp_path, _kernel(tmp_path, (_TAKEN, _MOVED)))
        world.both_launched()
        _re_arm_in_the_worktree(world, world.main, world.worktree)
        _put(world, world.main, None)
        _put(world, world.worktree, None)
        assert world.commit(world.main.session, world.main.checkout).outcome == "refused"
        assert _held_to_a_latch(world, world.main, world.main, "claude-mem", "store") == {False}
        return
    world = _Beside(launch_repository, tmp_path, below="below-the-top" in later)
    world.both_launched()
    own = getattr(world, _RUNS[run])
    other = world.beside(own)
    _LATER[later](world, own, other)
    # The folders of a checkout that is gone stay gone; those of one still there hold the opposite state.
    gone = not other.impl.exists() and "removed" in later
    for thing in ("marker", "checklist"):
        _put(world, own, thing)
        if not gone:
            _put(world, other, None)
        _refused_for(world.commit(own.session, own.checkout), thing, own)
        _put(world, own, None)
        if not gone:
            _put(world, other, thing)
        seen = world.commit(own.session, own.checkout)
        assert seen.outcome == "committed", seen
    assert _held_to_a_latch(world, own, own, "claude-mem", "store") == {True}
    if not gone:
        assert _held_to_a_latch(world, own, other, "claude-mem", "store") == {False}
    assert not gone or not other.impl.exists()


# ---------------------------------------------------------------------------
# The end plan rows of a segment two runs were launched in
# ---------------------------------------------------------------------------


def _rows_of_both(world: _Beside) -> None:
    """The sprint status of each checkout: the first story of its own Epic done there, that of the other Epic not."""
    for side in (world.main, world.worktree):
        rows = "".join(f"  {of.stories[0]}: {'done' if of is side else 'backlog'}\n" for of in (world.main, world.worktree))
        side.impl.mkdir(parents=True, exist_ok=True)
        (side.impl / "sprint-status.yaml").write_text(f"development_status:\n{rows}", encoding="utf-8")


def _armed_last(world: _Beside, side: _Side) -> None:
    world.recorded_in(side)


def _record_lost(world: _Beside, side: _Side) -> None:
    """The record of the run of the Epic of `side` missing, with the other checkout armed last."""
    world.recorded_in(world.beside(side))
    [name] = [name for name, record in world.records().items() if record["epic"] == side.epic]
    (world.runs / name).unlink()


# Each case: what is done of the Epic whose rows are asked for, and whose checkout they then come from, its own or the
# other's; "gone" for its own once that is gone.
_ROWS = {
    "its-own-checkout-armed-last": (_armed_last, "own"),
    "the-other-checkout-armed-last": (lambda world, side: _armed_last(world, world.beside(side)), "own"),
    "its-own-checkout-gone": (lambda world, side: (_armed_last(world, world.beside(side)), world.remove(side)), "gone"),
    "its-run-record-lost": (_record_lost, "other"),
}


@pytest.mark.parametrize("epic", ["the-main-checkouts-epic", "the-worktrees-epic"])
@pytest.mark.parametrize("case", [*_ROWS, "seeded-no-row-read"])
def test_the_end_rows_of_each_run(case, epic, launch_repository, tmp_path, monkeypatch):
    world = _Beside(launch_repository, tmp_path)
    world.both_launched()
    side = world.main if epic.startswith("the-main") else world.worktree
    change, source = _ROWS["its-own-checkout-armed-last" if case.startswith("seeded") else case]
    _rows_of_both(world)
    change(world, side)
    _records()
    import preflight_check

    monkeypatch.setenv("ULTRACODE_STATE_ROOT", world.env["ULTRACODE_STATE_ROOT"])
    if case.startswith("seeded"):
        monkeypatch.setattr(preflight_check, "_plan_rows", lambda *given: [])
        assert preflight_check.end_plan_rows(world.common_dir, world.segment, side.epic, side.checkout)["rows"] == []
        return
    asked = [preflight_check.end_plan_rows(world.common_dir, world.segment, side.epic, of.checkout) for of in (world.main, world.worktree)]
    assert asked[0] == asked[1]
    if source == "gone":
        assert asked[0]["rows"] == []
        assert asked[0]["sprint_status_unread"] == {"path": str(side.impl / "sprint-status.yaml"), "reason": "it is absent"}
        return
    assert asked[0]["rows"] == [{"story": side.stories[0], "status": "done" if source == "own" else "backlog"}]


def test_a_launch_records_the_end_rows_of_the_run(launch_repository, tmp_path):
    """The segment launch in the main checkout ends the segment whose hooks were armed last in the worktree."""
    world = _Beside(launch_repository, tmp_path)
    world.both_launched()
    _rows_of_both(world)
    world.recorded_in(world.worktree)
    ended = world.record().parent
    world.segment_launch(world.main)
    [rows] = [json.loads(line) for line in (ended / "plan-rows-end.jsonl").read_text(encoding="utf-8").splitlines()]
    assert (rows["epic"], rows["rows"]) == (_EPIC, [{"story": world.main.stories[0], "status": "done"}])


# ---------------------------------------------------------------------------
# The outcome of a worktree run's last story
# ---------------------------------------------------------------------------


def _gated(world: _Beside, own: _Side, passed: bool) -> None:
    """The gate files of the stories of `own`: passed there and failed in the other checkout, or the other way round."""
    for side, good in ((own, passed), (world.beside(own), not passed)):
        for story in own.stories:
            side.gate(story, "PASS" if good else "FAIL")
            side.assess(story, "PASS" if good else "FAIL")
            side.swept(story, "scope=full" if good else "scope=scoped")
        side.sprint(own.epic, first="done" if good else "backlog")


def _start(world: _Beside, side: _Side, story: str) -> str:
    return world.start_of(story, side.checkout, session_id=side.session)


def _starts(world: _Beside) -> list[dict]:
    """Every story-start entry of the tip records, in order."""
    lines = [line for path in sorted((world.state_root / "tip").glob("seg-*.jsonl")) for line in path.read_text(encoding="utf-8").splitlines()]
    return [entry for entry in map(json.loads, lines) if entry["entry"] == "story-start"]


def _next_start(world: _Beside, side: _Side) -> dict:
    """What the start of the second story records of the first."""
    world.launched(_start(world, side, side.stories[1]))
    return _starts(world)[-1]["story_outcome"]


def _end_of_the_run(world: _Beside, side: _Side) -> dict:
    """What the closing entry the run's end writes holds."""
    where = side.checkout if side.checkout.exists() else world.main.checkout
    [told] = world.made(world.end(where, session_id=side.session))
    [closing] = world.closings(world.record().parent.name) or world.closings()
    assert told["story_outcome"] == closing["story_outcome"] and "reason" not in closing
    return closing["story_outcome"]


def _next_launch(world: _Beside, side: _Side) -> dict:
    """What the closing entry holds that the launch of the other Epic, in the main checkout, writes of the run, whose
    process is gone."""
    world.launched(world.launch_of(world.main))
    [closing] = world.closings()
    assert closing["reason"] == "session-gone"
    return closing["story_outcome"]


def _roll_up(world: _Beside, side: _Side) -> dict:
    """What the run's end holds of the story, which the roll-up of the Epic, whose one story done it is, must agree with."""
    words = [str(world.script), "--end", "--epic-close"]
    done = world.session(world.call(words, side.checkout, session_id=side.session)).done
    assert "Traceback" not in done.stderr, done.stderr
    [told] = _printed(done.stdout)
    close, story = told["epic_close"], told["story_outcome"]
    assert close["closed"] is (close["refused"] == []), close
    assert close["closed"] or "the Epic's roll-up did not pass" in " ".join(close["refused"]), close
    assert close["rollup"]["verdict"] == ("advance" if close["closed"] else "escalate"), close
    assert (story["outcome"] == "advance") is close["closed"], told
    return story


_READERS = {
    "the-next-story-start": _next_start,
    "the-runs-end": _end_of_the_run,
    "the-launch-that-finds-its-process-gone": _next_launch,
    "the-epic-closes-roll-up": _roll_up,
}
_READ = [(reader, profile, passed) for reader in _READERS for profile in ("light", "production") for passed in (True, False)]


@pytest.mark.parametrize(
    ("reader", "profile", "passed"), _READ, ids=[f"{reader}-{profile}-{'passed' if passed else 'failed'}" for reader, profile, passed in _READ]
)
def test_outcome_from_own_checkout(reader, profile, passed, launch_repository, tmp_path):
    world = _Beside(launch_repository, tmp_path)
    side = world.worktree
    _gated(world, side, passed)
    world.launched(world.launch_of(side, profile=profile), _start(world, side, side.stories[0]))
    held = _READERS[reader](world, side)
    assert held["story"] == side.stories[0], held
    assert held["outcome"] == ("advance" if passed else "reloop"), held


@pytest.mark.parametrize("reader", ["the-next-story-start", "the-runs-end"])
def test_outcome_after_a_launch_with_no_values(reader, launch_repository, tmp_path):
    world = _Beside(launch_repository, tmp_path)
    side = world.worktree
    _gated(world, side, True)
    world.launched(world.launch_of(side, profile="production"), _start(world, side, side.stories[0]))
    world.segment_launch(side)
    if reader == "the-next-story-start":
        assert _next_start(world, side)["outcome"] == "advance"
        return
    # The run's end reads the story in the segment it was started in.
    [told] = world.made(world.end(side.checkout, session_id=side.session))
    assert told["story_outcome"]["outcome"] == "advance", told


def test_outcome_of_a_run_whose_worktree_is_gone(launch_repository, tmp_path):
    world = _Beside(launch_repository, tmp_path)
    side = world.worktree
    _gated(world, side, False)
    world.launched(world.launch_of(side, profile="production"), _start(world, side, side.stories[0]))
    world.remove(side)
    held = _end_of_the_run(world, side)
    # The main checkout's files say it passed.
    assert (held["story"], held["outcome"]) == (side.stories[0], "unreadable")
    assert str(side.assessments / f"nfr-assessment-{side.stories[0]}.md") in " ".join(held["reasons"]), held


@pytest.mark.parametrize("reader", ["the-next-story-start", "the-runs-end", "the-launch-that-finds-its-process-gone"])
def test_outcome_after_a_stopped_start(reader, launch_repository, tmp_path):
    """A start of the third story that a record which does not read stopped leaves the second story's outcome to whatever
    comes next: the same start made good, the run's end and the next launch agree on it."""
    world = _Beside(launch_repository, tmp_path)
    side = world.worktree
    _gated(world, side, True)
    first, second, third = side.stories
    side.gate(second, "CONCERNS")
    world.launched(world.launch_of(side), _start(world, side, first), _start(world, side, second))
    damaged = world.state_root / "tip" / "gate-worktrees.jsonl"
    held = damaged.read_bytes() if damaged.exists() else None
    damaged.write_text("sample\n" + json.dumps({"schema": 1, "entry": "gate-start", "story": _STORY}) + "\n", encoding="utf-8")
    world.launched(_start(world, side, third))
    stopped = _starts(world)[-1]
    assert (stopped["story"], stopped["story_outcome"], stopped["failed_round_stop"]["reason"]) == (third, None, "unreadable-record")
    damaged.unlink() if held is None else damaged.write_bytes(held)
    if reader == "the-next-story-start":
        world.launched(_start(world, side, third))
        outcome = _starts(world)[-1]["story_outcome"]
    else:
        outcome = _READERS[reader](world, side)
    assert (outcome["story"], outcome["outcome"]) == (second, "defer"), outcome


@pytest.mark.parametrize("reader", ["a-story-start", "the-runs-end", "the-next-launch"])
def test_a_launch_entry_of_the_older_shape(reader, launch_repository, tmp_path):
    world = _Beside(launch_repository, tmp_path)
    side = world.worktree
    _gated(world, side, True)
    world.launched(world.launch_of(side), _start(world, side, side.stories[0]))
    older = [{name: value for name, value in entry.items() if name not in ("epic", "checkout", "gate_profile")} for entry in world.chain()]
    world.chain_file.write_text("".join(json.dumps(entry) + "\n" for entry in older), encoding="utf-8")
    if reader == "a-story-start":
        world.launched(_start(world, side, side.stories[1]))
        entry = _starts(world)[-1]
        # It names the run by that entry, which holds no gate profile to judge the story before by.
        assert (entry["run_id"], entry["story_outcome"]["outcome"]) == (older[0]["run_id"], "unreadable"), entry
        assert "gate profile" in " ".join(entry["story_outcome"]["reasons"]), entry["story_outcome"]
        assert any("run" in red["check"] for red in entry["reds"]), entry["reds"]
    elif reader == "the-runs-end":
        [told] = world.made(world.end(side.checkout, session_id=side.session))
        assert (told["ended"], told["story_outcome"]) == (None, None) and world.ends() == []
    else:
        world.launched(world.launch_of(world.main))
        [closing] = world.closings()
        assert closing["story_outcome"]["outcome"] == "unreadable" and "lost" in " ".join(closing["story_outcome"]["reasons"])
        assert [reason for _run, reason in world.ends()] == ["record-lost"]


# ---------------------------------------------------------------------------
# Two Epics from the launch to the close
# ---------------------------------------------------------------------------

_TURN_LIMIT = 150  # seconds, below the time a stand-in session is given


class _Live:
    """A session that makes the calls `texts`, each when `turn` asks for the next one, and goes on until the last."""

    def __init__(self, world: _Beside, side: _Side, pool: ThreadPoolExecutor, *texts: str):
        self.folder, self.turns, self.asked = world.tmp_path / f"sample-live-{side.epic}", len(texts), 0
        self.folder.mkdir()
        here = shlex.quote(str(self.folder))
        steps = [
            f"until [ -e {here}/go-{turn} ]; do /bin/sleep 0.02; if [ $SECONDS -gt {_TURN_LIMIT} ]; then exit 96; fi; done; "
            f"( {text} ) > {here}/out-{turn} 2> {here}/err-{turn}; echo $? > {here}/code; /bin/mv {here}/code {here}/done-{turn}"
            for turn, text in enumerate(texts)
        ]
        # A folder of its own, since the stand-in numbers the calls of the one it is given.
        self.ends = pool.submit(_stand_in().session, self.folder / "session", world.repo, world.env, "; ".join(steps))

    def turn(self) -> tuple[int, list[dict]]:
        """The next call: its exit code and what it printed."""
        turn, self.asked = self.asked, self.asked + 1
        (self.folder / f"go-{turn}").touch()
        deadline, done = time.monotonic() + _TURN_LIMIT, self.folder / f"done-{turn}"
        while not done.exists():
            assert time.monotonic() < deadline and not self.ends.done(), (turn, self.ends)
            time.sleep(0.01)
        said = (self.folder / f"err-{turn}").read_text(encoding="utf-8")
        assert "Traceback" not in said, said
        return int(done.read_text()), _printed((self.folder / f"out-{turn}").read_text(encoding="utf-8"))

    def over(self) -> None:
        """Every call was asked for, and the session ended."""
        assert self.asked == self.turns
        self.ends.result(timeout=_TURN_LIMIT)

    def let_go(self) -> None:
        """Every call left to make, so the session ends whatever the test did."""
        for turn in range(self.turns):
            (self.folder / f"go-{turn}").touch()


def _guards_of(side: _Side) -> list[str]:
    """The guard's command in the local settings file of the checkout of `side`; none where that file is absent or holds no
    hook of UCG's."""
    path = side.checkout / _LOCAL_SETTINGS
    settings = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return [item["command"] for group in settings.get("hooks", {}).get("PreToolUse", []) for item in group["hooks"]]


def _calls_of(world: _Beside, side: _Side) -> list[str]:
    """The calls of one run, in order: its launch, the start of its first story, a commit before the story's sweep, the
    commit after it, the story's gate and the close of its Epic. The hook is the one of the checkout's own settings file, or
    of the main checkout's where the worktree's holds none."""
    [world.hook] = _guards_of(side) or _guards_of(world.main)
    scripts, story, own = world.script.parent, side.stories[0], {"session_id": side.session}
    named = ["--project-root", str(side.checkout), "--impl-artifacts", "{project-root}/_bmad-output/implementation-artifacts"]
    gate = [str(scripts / "gate_eval.py"), "--trace-output", str(side.trace), "--profile", "light", "--story", story]
    return [
        world.launch_of(side),
        world.call([str(scripts / "preflight_check.py"), *named, "--assert-armed", "--story", story], side.checkout, **own),
        world.tool(_COMMIT, side.checkout, side.session),
        world.tool(_COMMIT, side.checkout, side.session),
        world.call([*gate, "--tests-ran", str(side.impl / f".tests-ran-{story}")], side.checkout, **own),
        world.call([str(world.script), "--end", "--epic-close"], side.checkout, **own),
    ]


def _current(world: _Beside, side: _Side, *, swept: bool) -> None:
    """The first story of `side` current in its checkout, with its baseline, and swept there where `swept` says so."""
    story = side.stories[0]
    side.impl.mkdir(parents=True, exist_ok=True)
    (side.impl / ".current-story").write_text(f"{story}\n", encoding="utf-8")
    (side.impl / f".baseline-{story}").write_text(f"{world.base}\n", encoding="utf-8")
    marker = side.impl / f".tests-ran-{story}"
    marker.write_text(f"baseline={world.base}\nscope=full\n", encoding="utf-8") if swept else marker.unlink(missing_ok=True)


def _from_launch_to_close(world: _Beside) -> None:
    """The run of each of the two checkouts, the two taking turns, from its launch to the close of its Epic."""
    main, worktree = world.main, world.worktree
    for side in (main, worktree):
        # Each checkout holds its own Epic's story passed and done, and the other one's failed and not done.
        for good, whose in ((True, side), (False, world.beside(side))):
            side.gate(whose.stories[0], "PASS" if good else "FAIL")
        side.sprint(side.epic, first="done")
    with ThreadPoolExecutor(2) as pool:
        runs = [(side, _Live(world, side, pool, *_calls_of(world, side))) for side in (main, worktree)]
        try:
            for step in ("launch", "start"):
                for side, live in runs:
                    code, printed = live.turn()
                    assert code == 0, (step, side.epic, printed)
                    if step == "start":
                        assert (printed[-1]["armed"], printed[-1]["reasons"]) == (True, []), printed[-1]["reasons"]
            for side, live in runs:
                _current(world, side, swept=False)
                _current(world, world.beside(side), swept=True)
                world.stage(side.checkout)
                before = world.head(side.checkout)
                # What the other run's checkout would let through is refused here, and the other way round.
                code, printed = live.turn()
                assert code == 2 and str(side.impl) in printed[-1]["hookSpecificOutput"]["permissionDecisionReason"], printed
                assert world.head(side.checkout) == before
                _current(world, side, swept=True)
                _current(world, world.beside(side), swept=False)
                code, printed = live.turn()
                assert code == 0 and world.head(side.checkout) != before, printed
            for side, live in runs:
                _current(world, side, swept=True)
                _current(world, world.beside(side), swept=False)
                code, printed = live.turn()
                assert (code, printed[-1]["verdict"]) == (0, "advance"), printed
                code, printed = live.turn()
                assert code == 0 and printed[-1]["epic_close"]["closed"] is True, printed
                assert (printed[-1]["ended"] is not None, printed[-1]["story_outcome"]["outcome"]) == (True, "advance"), printed
            for _side, live in runs:
                live.over()
        finally:
            for _side, live in runs:
                live.let_go()
    closes = [json.loads(line) for line in (world.state_root / "logs" / "epic-close.jsonl").read_text(encoding="utf-8").splitlines()]
    records = {record["epic"]: record["run_id"] for record in world.records().values()}
    assert [(entry["epic"], entry["run_id"]) for entry in closes] == [(side.epic, records[side.epic]) for side, _live in runs]
    assert world.ends() == [(records[side.epic], None) for side, _live in runs]
    assert [(entry["story"], entry["reds"]) for entry in _starts(world)] == [(side.stories[0], []) for side, _live in runs]


def _allowed(path: Path) -> list[str]:
    """The allow rules of the settings file at `path`."""
    return json.loads(path.read_text(encoding="utf-8"))["permissions"]["allow"]


@pytest.mark.parametrize("last", ["the-worktrees-launch-last", "the-main-checkouts-launch-last"])
def test_two_epics_from_launch_to_close(last, launch_repository, tmp_path):
    world = _Beside(launch_repository, tmp_path, armed=False)
    files = [side.checkout / _LOCAL_SETTINGS for side in (world.main, world.worktree)]
    assert not files[1].exists()
    # The worktree's own file holds the main checkout's hooks, so a launch there arms both: UCG's allow rule, gone from each,
    # is in each again.
    held = json.loads(files[0].read_text(encoding="utf-8"))
    [rule] = held["permissions"]["allow"]
    for path in files:
        path.write_text(json.dumps({**held, "permissions": {"allow": []}}), encoding="utf-8")
    world.segment_launch(world.worktree)
    assert [_allowed(path) for path in files] == [[rule], [rule]]
    if last == "the-main-checkouts-launch-last":
        world.segment_launch(world.main)
    _from_launch_to_close(world)


@pytest.mark.parametrize("held", ["no-file-of-its-own", "a-file-with-no-hook-of-ucgs"])
def test_two_epics_on_the_main_checkouts_hooks(held, launch_repository, tmp_path):
    world = _Beside(launch_repository, tmp_path, armed=False)
    own = world.worktree.checkout / _LOCAL_SETTINGS
    assert not own.exists() and _guards_of(world.main)
    if held == "a-file-with-no-hook-of-ucgs":
        own.write_text(json.dumps({"permissions": {"allow": ["Bash(sample-of-the-worktree:*)"]}}), encoding="utf-8")
    before = own.read_bytes() if own.exists() else None
    world.segment_launch(world.worktree)
    _from_launch_to_close(world)
    # The run of the worktree went on the main checkout's hooks to its end, and nothing armed the worktree's own file.
    assert _guards_of(world.worktree) == [] and (own.read_bytes() if own.exists() else None) == before
