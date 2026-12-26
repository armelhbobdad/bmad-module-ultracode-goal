#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the close of an Epic at the end of its last run, `run_launch.py --end --epic-close`.

- `test_epic_close_record_on_pass`: `--end --epic-close` ends the run and, where
  the Epic's roll-up passes, appends the Epic-close record; where it fails,
  cannot be had or finds a story not done, it appends none and says why, the run
  ended all the same. `test_epic_close_takes_the_roll_ups_own_answer` puts a
  stand-in in the place of `gate_eval.py`: the roll-up is a process of its own,
  its answer decides, and an answer that is none refuses the close.
  `test_epic_close_reads_the_folders_of_the_runs_checkout`: a linked worktree.
- `test_epic_close_lists_step_log`: every step-log entry since the last pin, and
  none before it, beside a close and beside a refusal.
- `test_epic_close_after_remediation_refused`: a remediation commit of the Epic
  branch with no start of a story of the Epic after it refuses the close, unless
  what it changed was taken back. `test_epic_close_after_remediation_twin`: a
  copy of the kernel with that test taken out closes the Epic, and the check
  fails for it. `test_epic_close_after_remediation_exits`: the refusal names its
  two ways out, and each leads to the close.
  `test_epic_close_names_the_commits_that_still_stand`: of several, the refusal
  names each that was not taken back, and a revert that a later commit hides
  clears nothing. `test_epic_close_refused_where_git_cannot_compare`: with the
  Epic branch gone.
- `test_epic_close_refused_beside_the_end_of_a_run_with_a_story`: beside a
  refusal after a remediation commit stand the closing and run-end entries.
- `test_epic_close_lists_remediation`: every remediation commit of the branch,
  with its paths, in each segment, and none of another Epic's branch.
- `test_epic_close_says_which_remediation_is_not_known`: where a tip ruling wrote
  the tip record of a segment of the Epic anew, the close names that record.
- `test_epic_close_record_single_writer`: `--end` alone appends no record, and no
  other code of the module does. Each seeded case adds a second writer.
- `test_epic_close_of_a_closed_epic_writes_nothing`,
  `test_epic_close_comes_after_the_launchs_own_second`,
  `test_epic_close_without_run_is_noop`,
  `test_epic_close_with_no_slot_is_refused_after_the_run_ended`,
  `test_epic_close_refused_where_a_record_does_not_read`,
  `test_epic_close_names_each_reason_it_is_refused_for` and
  `test_epic_close_goes_with_the_end_alone`: the edges of the call.

Each call is made as `launched_run.py` says. Every name, key and value is
invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import ast
import json
import os
import re
import shlex
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import summary_records
from launched_run import (
    _Driven,
    _EPIC,
    _FIRST,
    _GATES,
    _KERNEL_FLAGS,
    _LATER,
    _LOST_RECORDS,
    _OTHER_SESSION,
    _Pinned,
    _SCRIPT,
    _SCRIPTS,
    _SECOND,
    _THIRD,
    _UTC,
    _append,
    _bad_profile,
    _changed_files,
    _copy_of_scripts,
    _entry_of_the_end,
    _git_helper,
    _no_checkout,
    _plain_start,
    _printed,
    _records,
    _time_in,
)

_OTHER_EPIC = "62"
# The calls of a second session, which a run whose story started keeps no remediation commit from.
_ELSE = {"session_id": _OTHER_SESSION}
_NOT_KNOWN = "remediation_commits_not_known"
_CLOSE_KEYS = {"epic", "closed", "refused", "rollup", "remediation_commits", _NOT_KNOWN, "step_log_entries", "breaks_and_rearms"}


class _Closable(_Driven):
    """A pinned repository whose Epic can close: each of its stories done in the sprint file and passed at its gate, and
    two tracked files for a remediation commit to take. `values` go over the run values the segment launch recorded."""

    def __init__(self, fixture, tmp_path: Path, scripts: Path = _SCRIPTS, **values):
        self.assessments = fixture.repo / "_bmad-output" / "test-artifacts"
        self.trace, self.impl = self.assessments / "traceability", fixture.repo / "_bmad-output" / "implementation-artifacts"
        git = _git_helper().git
        for name in ("sample.txt", "sample-other.txt"):
            (fixture.repo / name).write_text("as it was\n", encoding="utf-8")
            git(fixture.repo, "add", name)
        git(fixture.repo, "commit", "-q", "-m", "Sample files")
        folders = {"trace_output_dir": str(self.trace), "test_artifacts": str(self.assessments), "implementation_artifacts": str(self.impl)}
        _Pinned.__init__(self, fixture, tmp_path, scripts, values={**folders, **values})
        for story in _GATES:
            self.gate(story, "PASS")
            self.assess(story)
            self.swept(story)
        self.sprint()
        self.close_file = self.state_root / "logs" / "epic-close.jsonl"

    def sprint(self, folder: Path | None = None, third: str = "done") -> None:
        """A sprint file in `folder`, every story of the Epic done but the third one, whose status is `third`."""
        rows = [f"  {story}: {third if story == _THIRD else 'done'}\n" for story in _GATES]
        path = (folder or self.impl) / "sprint-status.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"development_status:\n  epic-{_EPIC}: in-progress\n{''.join(rows)}  62-1-sample-story: backlog\n", encoding="utf-8")

    def close(self, cwd: Path | None = None, **changed) -> str:
        """The end of the session's run, and the close of its Epic."""
        return self.call([str(self.script), "--end", "--epic-close"], cwd, **changed)

    def remediate(self, text: str, *names: str, **changed) -> str:
        """A remediation commit of `sample.txt`, or of the files `names`, each holding `text` now."""
        written = [f"echo {shlex.quote(text)} > {shlex.quote(str(self.repo / name))}" for name in names or ("sample.txt",)]
        return " && ".join([*written, self.call([str(self.script.with_name("remediation_commit.py"))], **changed)])

    def closes(self) -> list[dict]:
        """Every entry of the Epic-close log."""
        if not self.close_file.is_file():
            return []
        return [json.loads(line) for line in self.close_file.read_text(encoding="utf-8").splitlines()]

    def tried(self, *texts: str) -> tuple[list[dict], subprocess.CompletedProcess]:
        """What each call of one session printed, the last of which may be refused, and the session's end."""
        done = self.session(*texts).done
        assert "Traceback" not in done.stderr, done.stderr
        return _printed(done.stdout), done

    def revert(self, commit: str) -> None:
        """Take `commit` back by hand, as an operator does in a terminal."""
        _git_helper().git(self.repo, "revert", "--no-edit", commit)


def _close_told(told: dict, done: subprocess.CompletedProcess, closed: bool) -> dict:
    """What a call that could judge the Epic says of its close, once the check that it agrees with itself and with the
    exit code holds."""
    assert set(told) == {"ended", "story_outcome", "way_out", "epic_close"}, (told, done.stderr)
    close = told["epic_close"]
    assert set(close) == _CLOSE_KEYS
    assert (close["epic"], close["closed"], done.returncode) == (_EPIC, closed, 0 if closed else 1), (close, done.stderr)
    assert bool(close["refused"]) is not closed
    assert ("no longer apply" in told["way_out"]) is closed
    assert all(reason in done.stderr for reason in close["refused"]) and (done.stderr == "") is closed
    return close


# Each state of the Epic's roll-up: the run's profile, what happens after the story's start, the roll-up's verdict and
# the status it read, None where no roll-up could be had, and what the refusal must name, None where the Epic closes.
_ROLLUPS = {
    "every-story-passed": ("light", None, ("advance", "PASS"), None),
    "a-story-with-concerns": ("light", lambda p, run: p.gate(_THIRD, "CONCERNS"), ("defer", "CONCERNS"), None),
    "a-story-waived": ("light", lambda p, run: p.gate(_THIRD, "WAIVED"), ("advance", "WAIVED"), None),
    "a-production-run": ("production", None, ("advance", "PASS"), None),
    "a-story-that-failed": ("light", lambda p, run: p.gate(_THIRD, "FAIL"), ("reloop", "FAIL"), _THIRD),
    "a-story-not-done": ("light", lambda p, run: p.sprint(third="review"), ("escalate", "NOT_EVALUATED"), _THIRD),
    "a-story-no-gate-judged": (
        "light",
        lambda p, run: (p.trace / f"gate-decision-{_THIRD}.json").unlink(),
        ("escalate", "NOT_EVALUATED"),
        _THIRD,
    ),
    "no-sprint-file": ("light", lambda p, run: (p.impl / "sprint-status.yaml").unlink(), ("escalate", "NOT_EVALUATED"), "sprint-status"),
    "no-artifacts-folder-in-the-segment-record": (
        "light",
        lambda p, run: p.record_values(implementation_artifacts=""),
        None,
        "implementation_artifacts",
    ),
    "no-trace-folder-in-the-segment-record": ("light", lambda p, run: p.record_values(trace_output_dir=""), None, "trace_output_dir"),
    "a-run-that-names-no-checkout": ("light", _no_checkout, None, "checkout"),
    "a-run-of-no-profile-ucg-knows": ("light", _bad_profile, None, "sample-profile"),
}


@pytest.mark.parametrize("case", list(_ROLLUPS))
def test_epic_close_record_on_pass(case, launch_repository, tmp_path):
    profile, change, rollup, named = _ROLLUPS[case]
    pinned = _Closable(launch_repository, tmp_path)
    run = pinned.made(pinned.call(pinned.words(profile=profile)), pinned.start_of(_SECOND))[0]["run"]
    if change is not None:
        change(pinned, run)
    before, files = datetime.now(timezone.utc), pinned.files()
    [told], done = pinned.tried(pinned.close())
    close = _close_told(told, done, named is None)
    # The run ends, and its last story's outcome is recorded, whatever becomes of the Epic.
    assert told["ended"] == run["run_id"]
    _entry_of_the_end(pinned, run, before)
    [closing] = pinned.closings()
    held = {"run_id": run["run_id"], "story_outcome": told["story_outcome"]}
    assert closing == {"schema": 1, "entry": "closing", **held, "written_at": _time_in(closing, before)}
    assert told["story_outcome"]["story"] == _SECOND
    written = [str(pinned.state_root / "tip" / f"{pinned.segment}.jsonl"), str(pinned.chain_file)]
    if rollup is None:
        assert close["rollup"] is None
    else:
        assert (close["rollup"]["verdict"], close["rollup"]["gate_status"]) == rollup and close["rollup"]["reasons"]
    if named is None:
        [record] = pinned.closes()
        held = {"epic": _EPIC, "run_id": run["run_id"], "gate_status": rollup[1]}
        # A close in the launch's own second takes the next one as its time.
        next_second = datetime.strptime(run["written_at"], _UTC).replace(tzinfo=timezone.utc) + timedelta(seconds=1)
        assert record == {"schema": 1, "entry": "epic-close", **held, "written_at": _time_in(record, before, next_second)}
        written += [str(pinned.close_file.parent), str(pinned.close_file), f"{pinned.close_file}.lock"]
    else:
        assert pinned.closes() == []
        assert len(close["refused"]) == 1 and named in close["refused"][0]
    assert _changed_files(files, pinned.files(), pinned) == sorted(written)


# Stands in the place of the entry point of a copy's gate_eval.py: leaves its own words and folder beside the copy, then
# answers as the case says.
_ANSWER = """\
if __name__ == "__main__":
    import os

    with open(__file__ + ".started", "a", encoding="utf-8") as started:
        started.write(json.dumps([sys.orig_argv, os.getcwd()]) + "\\n")
"""
_SAYS = "print(json.dumps({{'verdict': '{}', 'gate_status': '{}', 'reasons': ['sample words']}}))"
# Each answer the roll-up's process gives, beside a story that failed or not, and what the refusal names, None where the
# Epic closes.
_ANSWERS = {
    "says-defer-where-a-story-failed": ("FAIL", _SAYS.format("defer", "CONCERNS"), None),
    "says-reloop-where-every-story-passed": ("PASS", _SAYS.format("reloop", "FAIL"), "sample words"),
    "exits-3-after-a-passing-verdict": (
        "PASS",
        _SAYS.format("advance", "PASS") + "; print('sample error words', file=sys.stderr); sys.exit(3)",
        "sample error words",
    ),
    "prints-no-json": ("PASS", "print('advance')", "gate_eval.py"),
    "prints-a-list": ("PASS", "print(json.dumps(['advance']))", "gate_eval.py"),
    "prints-no-verdict": ("PASS", "print(json.dumps({'gate_status': 'PASS', 'reasons': []}))", "gate_eval.py"),
    "never-ends": ("PASS", "import time; time.sleep(60)", "gate_eval.py"),
}
_BOUND = "_ROLLUP_TIMEOUT = 300"


@pytest.mark.parametrize("case", list(_ANSWERS))
def test_epic_close_takes_the_roll_ups_own_answer(case, launch_repository, tmp_path):
    status, answer, named = _ANSWERS[case]
    scripts = _copy_of_scripts(tmp_path / "sample-skill-root")
    gate_eval, launch = scripts / "gate_eval.py", scripts / _SCRIPT
    source, entry = gate_eval.read_text(encoding="utf-8"), 'if __name__ == "__main__":\n    sys.exit(main())\n'
    assert source.count(entry) == 1 and launch.read_text(encoding="utf-8").count(_BOUND) == 1
    gate_eval.write_text(source.replace(entry, f"{_ANSWER}    {answer}\n"), encoding="utf-8")
    if case == "never-ends":
        launch.write_text(launch.read_text(encoding="utf-8").replace(_BOUND, "_ROLLUP_TIMEOUT = 2"), encoding="utf-8")
    pinned = _Closable(launch_repository, tmp_path, scripts)
    pinned.gate(_THIRD, status)
    [run, told], done = pinned.tried(pinned.call(), pinned.close())
    close = _close_told(told, done, named is None)
    assert told["ended"] == run["run"]["run_id"] == pinned.chain()[-1]["run_id"]
    assert len(pinned.closes()) == (1 if named is None else 0)
    if named is not None:
        assert len(close["refused"]) == 1 and named in close["refused"][0]
    # One process of its own, in the kernel start form, on the folders the segment record holds and the run's Epic.
    [[argv, cwd]] = [json.loads(line) for line in Path(f"{gate_eval}.started").read_text(encoding="utf-8").splitlines()]
    gate = ["--trace-output", str(pinned.trace), "--story", _EPIC, "--profile", "light", "--epic-level", "--rollup"]
    assert argv[1:] == [*_KERNEL_FLAGS, str(gate_eval), *gate, "--sprint-status", str(pinned.impl / "sprint-status.yaml")]
    assert os.path.realpath(argv[0]) == os.path.realpath(pinned.start) and os.path.samefile(cwd, pinned.repo)


@pytest.mark.parametrize("case", ["a-linked-worktree", "a-project-below-the-top-of-its-checkout"])
def test_epic_close_reads_the_folders_of_the_runs_checkout(case, launch_repository, tmp_path):
    # On a segment launched with its folders named from the root of the project.
    root = "{project-root}" if case == "a-linked-worktree" else "{project-root}/sample-project"
    folders = {"trace_output_dir": f"{root}/sample-kept", "implementation_artifacts": f"{root}/sample-impl"}
    pinned = _Closable(launch_repository, tmp_path, **folders)
    if case == "a-linked-worktree":
        _git_helper().git(pinned.repo, "switch", "-q", "main")
        checkout = project = tmp_path / "sample-worktree"
        _git_helper().git(pinned.repo, "worktree", "add", "-q", str(checkout), f"ultracode/epic-{_EPIC}")
    else:
        checkout, project = pinned.repo, pinned.repo / "sample-project"
        arming = {"entry": "sample-arming", "armed_checkout": os.path.realpath(project), "skill_root": str(_SCRIPTS.parent)}
        _append(pinned.state_root / "segments" / pinned.segment / "segment.jsonl", arming)
    for root, status in ((pinned.repo, "FAIL"), (project, "PASS")):
        for story in _GATES:
            pinned.gate(story, status, root / "sample-kept")
        pinned.sprint(root / "sample-impl")
    (checkout / "sample-folder").mkdir()
    [_, told], done = pinned.tried(pinned.call(cwd=checkout), pinned.close(checkout / "sample-folder"))
    assert _close_told(told, done, True)["rollup"]["gate_status"] == "PASS"
    assert len(pinned.closes()) == 1


# What an operator's steps left in the step log since the last pin.
_STEPS = [
    {"schema": 1, "entry": "sample-step", "written_at": "2026-01-02T03:04:05Z", "answer": "sample words"},
    {"schema": 1, "entry": "boundary-declaration", "written_at": "2026-01-02T03:04:06Z", "reason": "sample reason"},
]


@pytest.mark.parametrize("case", ["beside-a-close", "beside-a-refusal", "none-since-the-pin", "after-a-later-pin"])
def test_epic_close_lists_step_log(case, launch_repository, tmp_path, monkeypatch):
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", launch_repository.env["ULTRACODE_STATE_ROOT"])
    step_log = _records().record_path("step-log", Path(os.path.realpath(launch_repository.repo / ".git")))
    earlier = {"entry": "sample-step", "written_at": "2026-01-01T00:00:00Z", "answer": "before the pin"}
    _append(step_log, earlier)
    pinned = _Closable(launch_repository, tmp_path)
    assert step_log.is_relative_to(pinned.state_root)
    for step in _STEPS[: 0 if case == "none-since-the-pin" else 2]:
        with open(step_log, "a", encoding="utf-8") as log:
            log.write(json.dumps(step) + "\n")
    later = dict(earlier, answer="after the later pin")
    if case == "after-a-later-pin":
        # The launch the second entry lets through lists all there is, and opens a segment of its own.
        done = launch_repository.run(kernel_form=True)
        assert done.returncode == 0, done.stderr
        assert json.loads(done.stdout)["launch"]["segment"] != pinned.segment
        _append(step_log, later)
    pinned.gate(_THIRD, "FAIL" if case == "beside-a-refusal" else "PASS")
    [_, told], done = pinned.tried(pinned.call(), pinned.close())
    expected = {"none-since-the-pin": [], "after-a-later-pin": [{"schema": 1, **later}]}.get(case, _STEPS)
    assert _close_told(told, done, case != "beside-a-refusal")["step_log_entries"] == expected


def _commits(printed: list[dict]) -> list[dict]:
    """What each remediation commit among the calls of a session printed of itself."""
    return [told for told in printed if "committed" in told]


# Each history of the Epic branch, and how many of its latest remediation commits still wait for a story start.
_HISTORIES = {
    "no-start-after-it": 1,
    "a-start-before-it": 1,
    "a-second-commit-after-a-start": 1,
    "a-start-of-another-epics-story-after-it": 1,
    "in-an-earlier-segment": 1,
    "the-checkout-on-another-branch": 1,
    "one-of-its-files-put-back": 1,
    "taken-back-and-made-again": 2,
    "no-commit": 0,
    "a-start-after-it": 0,
    "a-start-after-each": 0,
    "in-an-earlier-segment-with-a-start-in-a-later-one": 0,
    "on-another-epics-branch": 0,
}


def _history(case: str, pinned: _Closable) -> tuple[list[dict], list[str]]:
    """Bring the Epic branch to `case`: what each remediation commit on it printed, and the calls of the session that
    closes the Epic, the close last."""
    launch, start, commit, close = pinned.call(), pinned.start_of(_FIRST), pinned.remediate("one"), pinned.close()
    git = _git_helper().git
    if case == "no-commit":
        return [], [launch, close]
    if case == "on-another-epics-branch":  # of a file this Epic's own branch holds with another content
        made = _commits(pinned.made(launch, commit, start))
        pinned.made(pinned.call(pinned.of_epic(_OTHER_EPIC), **_ELSE), pinned.remediate("other", **_ELSE))
        return made, [launch, close]
    if case in ("a-start-before-it", "a-second-commit-after-a-start"):
        made = _commits(pinned.made(launch, *([commit] if case.startswith("a-second") else []), start))
        made += _commits(pinned.made(pinned.call(**_ELSE), pinned.remediate("two", **_ELSE)))
        return made, [pinned.call(**_ELSE), pinned.close(**_ELSE)]
    if case in ("a-start-after-it", "a-start-after-each"):
        made = _commits(pinned.made(launch, commit, start))
        if case == "a-start-after-each":
            made += _commits(pinned.made(pinned.call(**_ELSE), pinned.remediate("two", **_ELSE), pinned.start_of(_SECOND, **_ELSE)))
        return made, [launch, close]
    if case in ("one-of-its-files-put-back", "taken-back-and-made-again"):
        made = _commits(pinned.made(launch, pinned.remediate("one", "sample.txt", "sample-other.txt")))
        if case == "taken-back-and-made-again":
            pinned.revert(made[0]["new_tip"])
            made += _commits(pinned.made(launch, pinned.remediate("one")))
        else:
            git(pinned.repo, "checkout", "-q", made[0]["old_tip"], "--", "sample.txt")
            git(pinned.repo, "commit", "-q", "-m", "Sample half")
        return made, [launch, close]
    made = _commits(pinned.made(launch, commit))
    if case == "a-start-of-another-epics-story-after-it":
        pinned.made(pinned.call(pinned.of_epic(_OTHER_EPIC), **_ELSE), pinned.start_of(f"{_OTHER_EPIC}-1-sample-story", **_ELSE))
    elif case == "the-checkout-on-another-branch":  # whose files are as they were before the commit
        return made, [launch, shlex.join(["git", "-C", str(pinned.repo), "switch", "-q", "main"]), close]
    elif case.startswith("in-an-earlier-segment"):
        pinned.re_pin(_LATER)
        return made, [launch, *([start] if "with-a-start" in case else []), close]
    else:
        assert case == "no-start-after-it"
    return made, [launch, close]


def _close_problems(pinned: _Closable, made: list[dict], waiting: int, calls: list[str]) -> list[str]:
    """How the close that ends the calls `calls` differs from the one the branch's history asks for, where the last
    `waiting` of its remediation commits `made` have no story start after them."""
    printed, done = pinned.tried(*calls)
    told, problems = printed[-1], []
    close = _close_told(told, done, done.returncode == 0)
    if len(pinned.closes()) != (0 if waiting else 1):
        problems.append(f"{len(pinned.closes())} Epic-close records")
    if [len(close["refused"]), close["rollup"]["verdict"]] != [1 if waiting else 0, "advance"]:
        problems.append(f"refused for {close['refused']}")
    expected = [commit["new_tip"] for commit in made[len(made) - waiting :]]
    named = [commit["new_tip"] for commit in made if commit["new_tip"] in " ".join(close["refused"])]
    if named != expected:
        problems.append(f"the refusal names {named}, not {expected}")
    end = pinned.chain()[-1]
    if (end["entry"], end["run_id"]) != ("run-end", told["ended"]):
        problems.append("the run did not end")
    return problems


@pytest.mark.parametrize("case", list(_HISTORIES))
def test_epic_close_after_remediation_refused(case, launch_repository, tmp_path):
    pinned = _Closable(launch_repository, tmp_path)
    made, calls = _history(case, pinned)
    assert all(commit["committed"] for commit in made) and len(made) >= _HISTORIES[case]
    assert _close_problems(pinned, made, _HISTORIES[case], calls) == []


# The test of the rule, and the twin's, which no commit meets.
_STANDING_TEST = "    if standing:\n"
_NEVER_STANDING = "    if False:\n"


@pytest.mark.parametrize("kernel", ["the-kernel-as-it-is", "the-test-removed"])
def test_epic_close_after_remediation_twin(kernel, launch_repository, tmp_path):
    scripts = _copy_of_scripts(tmp_path / "sample-skill-root")
    source = (scripts / _SCRIPT).read_text(encoding="utf-8")
    assert source.count(_STANDING_TEST) == 1
    if kernel == "the-test-removed":
        (scripts / _SCRIPT).write_text(source.replace(_STANDING_TEST, _NEVER_STANDING), encoding="utf-8")
    pinned = _Closable(launch_repository, tmp_path, scripts)
    made, calls = _history("no-start-after-it", pinned)
    problems = _close_problems(pinned, made, 1, calls)
    if kernel == "the-kernel-as-it-is":
        assert problems == []
    else:
        assert problems[:2] == ["1 Epic-close records", "refused for []"], problems


_WAYS_OUT = ("the-words", "a-story-run-on-the-branch", "the-commit-reverted", "two-commits-reverted", "the-branch-set-back")


@pytest.mark.parametrize("way_out", _WAYS_OUT)
def test_epic_close_after_remediation_exits(way_out, launch_repository, tmp_path):
    pinned = _Closable(launch_repository, tmp_path)
    made = _commits(pinned.made(pinned.call(), pinned.remediate("one")))
    if way_out == "two-commits-reverted":
        made += _commits(pinned.made(pinned.call(), pinned.remediate("two", "sample.txt", "sample-other.txt")))
    [_, told], done = pinned.tried(pinned.call(), pinned.close())
    [reason] = _close_told(told, done, False)["refused"]
    if way_out == "the-words":
        assert f"ultracode/epic-{_EPIC}" in reason and made[0]["new_tip"] in reason
        assert "run a story on the branch, or revert" in reason and "by hand" in reason.split("or revert")[1]
        # Each way leads to this same call: that of the later run, or one made again in this session.
        assert "make this call again" in reason.split("by hand")[1]
        return
    if way_out == "a-story-run-on-the-branch":
        printed, done = pinned.tried(pinned.call(**_ELSE), pinned.start_of(_FIRST, **_ELSE), pinned.close(**_ELSE))
        assert printed[-1]["ended"] == printed[0]["run"]["run_id"]
        _close_told(printed[-1], done, True)
    else:
        chain, closings = pinned.chain(), pinned.closings()
        if way_out == "the-branch-set-back":
            _git_helper().git(pinned.repo, "reset", "-q", "--hard", made[0]["old_tip"])
        for index, commit in enumerate(reversed(made) if "reverted" in way_out else []):
            if index:  # the later one taken back alone
                [half], refused = pinned.tried(pinned.close())
                _close_told(half, refused, False)
            pinned.revert(commit["new_tip"])
        [again], done = pinned.tried(pinned.close())
        _close_told(again, done, True)
        # The run had ended: nothing but the Epic-close record is written now.
        assert again["ended"] is None and again["story_outcome"] is None
        assert (pinned.chain(), pinned.closings()) == (chain, closings)
    assert [record["epic"] for record in pinned.closes()] == [_EPIC]


# The files of each of two remediation commits, the commit an operator reverts first, and the one left standing then.
_REVERTS = {
    "each-on-a-path-of-its-own": (("sample.txt", "sample-other.txt"), 0, 1),
    "both-on-one-path": (("sample.txt", "sample.txt"), 1, 0),
}


@pytest.mark.parametrize("case", [*_REVERTS, "a-later-commit-on-a-reverted-path"])
def test_epic_close_names_the_commits_that_still_stand(case, launch_repository, tmp_path):
    pinned = _Closable(launch_repository, tmp_path)
    files, first, left = _REVERTS.get(case, (("sample.txt",), 0, 0))
    made = [_commits(pinned.made(pinned.call(), pinned.remediate(f"change {name} {index}", name)))[0] for index, name in enumerate(files)]
    tips = [commit["new_tip"] for commit in made]

    def refused() -> tuple[list[str], str]:
        [told], done = pinned.tried(pinned.close())
        [reason] = _close_told(told, done, False)["refused"]
        return [tip for tip in tips if tip in reason], reason

    assert refused()[0] == tips
    pinned.revert(tips[first])
    if case in _REVERTS:
        assert refused()[0] == [tips[left]]
        pinned.revert(tips[left])
        [told], done = pinned.tried(pinned.close())
    else:
        (pinned.repo / "sample.txt").write_text("by hand\n", encoding="utf-8")
        _git_helper().git(pinned.repo, "commit", "-q", "-a", "-m", "Sample change by hand")
        named, reason = refused()
        assert named == tips
        assert "Where a later commit changed a path it changed, a revert does not clear this, and a story on the branch does." in reason
        [*_, told], done = pinned.tried(pinned.call(**_ELSE), pinned.start_of(_FIRST, **_ELSE), pinned.close(**_ELSE))
    _close_told(told, done, True)


def test_epic_close_refused_where_git_cannot_compare(launch_repository, tmp_path):
    pinned, git = _Closable(launch_repository, tmp_path), _git_helper().git
    branch = f"ultracode/epic-{_EPIC}"
    [commit] = _commits(pinned.made(pinned.call(), pinned.remediate("one")))
    pinned.revert(commit["new_tip"])
    git(pinned.repo, "switch", "-q", "--detach")
    git(pinned.repo, "branch", "-q", "-D", branch)
    [told], done = pinned.tried(pinned.close())
    [reason] = _close_told(told, done, False)["refused"]
    assert commit["new_tip"] in reason and pinned.closes() == []
    # With the branch back, the revert on it reads, and clears the refusal.
    git(pinned.repo, "branch", branch)
    [told], done = pinned.tried(pinned.close())
    _close_told(told, done, True)


def test_epic_close_refused_beside_the_end_of_a_run_with_a_story(launch_repository, tmp_path):
    # The remediation commit is another session's, made while the run whose story started before it waits.
    pinned = _Closable(launch_repository, tmp_path)
    other = pinned.elsewhere(" && ".join([pinned.call(**_ELSE), pinned.remediate("one", **_ELSE)]))
    printed, done = pinned.tried(pinned.call(), pinned.start_of(_SECOND), other, pinned.close())
    run, told = printed[0]["run"], printed[-1]
    [commit] = told["epic_close"]["remediation_commits"]
    [reason] = _close_told(told, done, False)["refused"]
    assert commit["new_tip"] in reason and pinned.closes() == []
    [closing] = pinned.closings()
    assert told["ended"] == run["run_id"] == closing["run_id"]
    assert closing["story_outcome"] == told["story_outcome"] and told["story_outcome"]["story"] == _SECOND
    end = pinned.chain()[-1]
    assert (end["entry"], end["run_id"], "reason" in end) == ("run-end", run["run_id"], False)


@pytest.mark.parametrize("case", ["none", "each-in-order", "beside-a-refusal", "one-taken-back", "in-two-segments"])
def test_epic_close_lists_remediation(case, launch_repository, tmp_path):
    pinned = _Closable(launch_repository, tmp_path)
    # One on the branch of another Epic, which is never listed.
    third = {"session_id": "third-sample-session"}
    pinned.made(pinned.call(pinned.of_epic(_OTHER_EPIC), **third), pinned.remediate("other", **third))
    expected = []
    if case != "none":
        expected += _commits(pinned.made(pinned.call(), pinned.remediate("one", "sample.txt", "sample-other.txt")))
        if case == "in-two-segments":
            pinned.re_pin(_LATER)
        if case == "one-taken-back":
            pinned.revert(expected[0]["new_tip"])
        start = [] if case == "beside-a-refusal" else [pinned.start_of(_FIRST, **_ELSE)]
        expected += _commits(pinned.made(pinned.call(**_ELSE), pinned.remediate("two", **_ELSE), *start))
    [_, told], done = pinned.tried(pinned.call(), pinned.close())
    listed = _close_told(told, done, case != "beside-a-refusal")["remediation_commits"]
    assert told["epic_close"][_NOT_KNOWN] == []
    names = ("branch", "old_tip", "new_tip", "paths")
    assert [{name: commit[name] for name in names} for commit in listed] == [{name: commit[name] for name in names} for commit in expected]
    assert all(set(commit) == {*names, "written_at"} for commit in listed)
    if case != "none":
        assert [commit["paths"] for commit in listed] == [["sample-other.txt", "sample.txt"], ["sample.txt"]]
        assert {commit["branch"] for commit in listed} == {f"ultracode/epic-{_EPIC}"}


def _write_anew(pinned: _Closable, tip: Path) -> None:
    """The tip record `tip` as a tip ruling writes it anew: its opening entry alone, with what was lost, and the step-log
    entry that names it."""
    launch_steps = summary_records.library().launch_steps
    opened = json.loads(tip.read_text(encoding="utf-8").splitlines()[0])
    lost = {"record": str(tip), "why": "it is gone", "kept": None, "story_starts": "sample words"}
    written = {**opened, "opened_at": "2026-01-02T03:04:05Z", "further_epic_branches": {}, "tip_ruling": lost}
    tip.write_text(json.dumps(written) + "\n", encoding="utf-8")
    told = {"segment": opened["segment"], "tips": launch_steps.opened_tips(written), "lost_record": lost}
    named = launch_steps.named_record(pinned.repo / ".git", tip, written)
    of_the_step = {"written_at": "2026-01-02T03:04:05Z", "session_id": "sample-session", "records": [named], "answer": "Sample.\n"}
    (pinned.state_root / "resolve").mkdir(exist_ok=True)
    _append(pinned.state_root / "resolve" / "step-log.jsonl", {"entry": "tip-ruling", **told, **of_the_step})


@pytest.mark.parametrize("commit_since", [False, True], ids=["with-no-commit-since", "with-a-commit-since"])
@pytest.mark.parametrize("where", ["in-the-current-segment", "in-an-earlier-segment-of-the-epic", "in-a-segment-of-another-epic"])
def test_epic_close_says_which_remediation_is_not_known(where, commit_since, launch_repository, tmp_path):
    """The commit the lost record held is on no list, so the close names the record in place of `none`."""
    pinned = _Closable(launch_repository, tmp_path)
    epic = pinned.of_epic(_OTHER_EPIC) if where == "in-a-segment-of-another-epic" else None
    pinned.made(pinned.call(*filter(None, [epic]), **_ELSE), pinned.remediate("one", **_ELSE))
    tip = pinned.state_root / "tip" / f"{pinned.segment}.jsonl"
    if where != "in-the-current-segment":
        pinned.re_pin(_LATER)
    _write_anew(pinned, tip)
    more = _commits(pinned.made(pinned.call(**_ELSE), pinned.remediate("two", **_ELSE), pinned.start_of(_FIRST, **_ELSE))) if commit_since else []
    printed, done = pinned.tried(pinned.call(), pinned.close())
    close = _close_told(printed[-1], done, True)
    assert [commit["new_tip"] for commit in close["remediation_commits"]] == [commit["new_tip"] for commit in more]
    said = f"a tip ruling wrote the tip record of {tip.stem} anew at 2026-01-02T03:04:05Z: which remediation commits the lost record held is not known"
    assert close[_NOT_KNOWN] == ([] if where == "in-a-segment-of-another-epic" else [f"{tip}: {said}"])


# Where the shipped code names the Epic-close log: the record library and its copies in the two hooks, which place the
# log and, in two of them, read it, and the one function that appends to it.
_CLOSE_WRITER = ("ultracode-goal/scripts/run_launch.py", "_append_close")
_CLOSE_PLACES = {
    ("ultracode-goal/scripts/lib/ucg_records.py", "the module"),
    ("ultracode-goal/scripts/lib/ucg_records.py", "_epic_closed"),
    ("ultracode-goal/scripts/hooks/guard_pretooluse.py", "the module"),
    ("ultracode-goal/scripts/hooks/guard_pretooluse.py", "_epic_closed"),
    ("ultracode-goal/scripts/hooks/budget_stop.py", "the module"),
    # A story start reads the closes where the move of an Epic branch depends on one.
    ("ultracode-goal/scripts/preflight_check.py", "_epic_closes"),
    _CLOSE_WRITER,
}
# The one function that has the writer called.
_CLOSE_CALLER = ("ultracode-goal/scripts/run_launch.py", "_close_epic")
# The kind of the log, or its file's name or path, as a whole string: neither the option nor a sentence.
_CLOSE_NAMED = re.compile(r"(?:\S*/)?epic-close(?:\.jsonl)?")
_WRITING = {"append", "replace", "write", "write_text", "write_bytes", "writelines", "rename", "open"}


def _names_the_log(node: ast.AST | None) -> bool:
    return isinstance(node, ast.Constant) and isinstance(node.value, str) and bool(_CLOSE_NAMED.fullmatch(node.value))


def _called_names(node: ast.AST) -> set[str]:
    """Every name `node` holds, at any depth: a variable's, or an attribute's of whatever it is one."""
    return {getattr(part, "attr", getattr(part, "id", "")) for part in ast.walk(node) if isinstance(part, (ast.Name, ast.Attribute))}


def _close_scan(skills: Path) -> tuple[set, set, set]:
    """Each place in the Python code under `skills`, tests aside, that names the Epic-close log, by its file and its
    outermost function: by a string, or by a module-level constant of any file that holds one. Those of them that call
    something that writes. And each place that names the function that appends to the log."""
    trees = {path.relative_to(skills).as_posix(): ast.parse(path.read_text(encoding="utf-8")) for path in sorted(skills.rglob("*.py"))}
    parts = [(file, node) for file, tree in trees.items() if "/tests/" not in file for node in tree.body]
    bound = [node for _, node in parts if isinstance(node, (ast.Assign, ast.AnnAssign)) and _names_the_log(node.value)]
    constants = set().union(*(_called_names(target) for node in bound for target in getattr(node, "targets", [getattr(node, "target", None)])))
    places, writers, callers = set(), set(), set()
    for file, node in parts:
        place, names = (file, getattr(node, "name", "the module")), _called_names(node)
        if _CLOSE_WRITER[1] in names:
            callers.add(place)
        if not names & constants and not any(map(_names_the_log, ast.walk(node))):
            continue
        places.add(place)
        called = [call.func for call in ast.walk(node) if isinstance(call, ast.Call)]
        if any(getattr(func, "attr", getattr(func, "id", "")) in _WRITING for func in called):
            writers.add(place)
    return places, writers, callers


_APPENDS = "\n\ndef _sample(common_dir):\n    record_io.append({}record_path('epic-close', common_dir), {{'schema': 1, 'epic': '61'}})\n"
# A second writer put into a copy of the kernel: its file, and its code.
_CLOSE_SEEDS = {
    "seeded-another-script-appends-one": ("gate_trail.py", _APPENDS.format("ucg_records.")),
    "seeded-the-library-appends-one": ("lib/pin_common.py", _APPENDS.format("")),
    "seeded-a-hook-writes-the-file-by-its-path": (
        "hooks/budget_stop.py",
        "\n\ndef _sample(root):\n    (root / 'logs' / 'epic-close.jsonl').write_text('{}')\n",
    ),
    "seeded-a-second-function-of-the-launch-script": ("run_launch.py", _APPENDS.format("ucg_records.")),
    "seeded-a-module-level-constant-holds-the-kind": (  # in a module whose own level names the log already
        "hooks/budget_stop.py",
        "\n\n_SAMPLE_KIND = 'epic-close'\n" + _APPENDS.format("ucg_records.").replace("'epic-close'", "_SAMPLE_KIND"),
    ),
    "seeded-another-script-calls-the-one-writer": (
        "gate_trail.py",
        "\n\ndef _sample(common_dir, run):\n    import run_launch\n\n    run_launch._append_close(common_dir, run, 'PASS')\n",
    ),
}


@pytest.mark.parametrize("case", ["the-end-alone", "the-shipped-code", *_CLOSE_SEEDS])
def test_epic_close_record_single_writer(case, request, tmp_path):
    if case == "the-end-alone":
        pinned = _Closable(request.getfixturevalue("launch_repository"), tmp_path)
        *_, told = pinned.made(pinned.call(), pinned.start_of(_SECOND), pinned.end())
        assert told["ended"] is not None and "epic_close" not in told
        assert not pinned.close_file.exists()
        # The Epic could close: nothing but the missing option kept the record out.
        [again], done = pinned.tried(pinned.close())
        assert _close_told(again, done, True) and len(pinned.closes()) == 1
    elif case in _CLOSE_SEEDS:
        file, added = _CLOSE_SEEDS[case]
        scripts = _copy_of_scripts(tmp_path / "ultracode-goal")
        seeded = scripts / file
        seeded.write_text(seeded.read_text(encoding="utf-8") + added, encoding="utf-8")
        places, writers, callers = _close_scan(tmp_path)
        place = (f"ultracode-goal/scripts/{file}", "_sample")
        if case.endswith("calls-the-one-writer"):
            assert callers == {_CLOSE_CALLER, place}
        else:
            assert place in writers and place not in _CLOSE_PLACES and place in places
    else:
        assert _close_scan(_SCRIPTS.parents[1]) == (_CLOSE_PLACES, {_CLOSE_WRITER}, {_CLOSE_CALLER})
        # It has one caller, which only the option reaches.
        source = (_SCRIPTS / _SCRIPT).read_text(encoding="utf-8")
        assert [len(re.findall(rf"\b{name}\b", source)) for name in ("_append_close", "_close_epic")] == [2, 2]


@pytest.mark.parametrize("case", ["made-twice", "after-another-runs-close"])
def test_epic_close_of_a_closed_epic_writes_nothing(case, launch_repository, tmp_path):
    pinned = _Closable(launch_repository, tmp_path)
    pinned.made(pinned.call())
    pinned.tried(*([pinned.close()] if case == "made-twice" else [pinned.call(**_ELSE), pinned.close(**_ELSE)]))
    held = pinned.closes()
    assert len(held) == 1
    pinned.gate(_THIRD, "FAIL")  # which no roll-up reads now
    before = pinned.files()
    [told], done = pinned.tried(pinned.close())
    assert _close_told(told, done, True)["rollup"] is None and pinned.closes() == held
    # The run the other launch closed is this session's own, which the call still ends.
    own = case == "after-another-runs-close"
    assert (told["ended"] is not None) is own
    assert _changed_files(before, pinned.files(), pinned) == [str(pinned.chain_file)] * own


def test_epic_close_comes_after_the_launchs_own_second(launch_repository, tmp_path):
    # A record of the launch's own second is not known to come after it, and would lift nothing.
    pinned = _Closable(launch_repository, tmp_path)
    pinned.made(pinned.call())
    launched = datetime.now(timezone.utc).replace(microsecond=0) + timedelta(seconds=90)
    pinned.change(written_at=launched.strftime(_UTC))
    [told], done = pinned.tried(pinned.close())
    _close_told(told, done, True)
    assert [record["written_at"] for record in pinned.closes()] == [(launched + timedelta(seconds=1)).strftime(_UTC)]


@pytest.mark.parametrize(
    "case", ["no-run-was-launched", "its-record-is-lost", *_LOST_RECORDS, "on-a-repository-no-launch-pinned", "outside-any-repository"]
)
def test_epic_close_without_run_is_noop(case, request, tmp_path):
    if case in ("on-a-repository-no-launch-pinned", "outside-any-repository"):
        folder = tmp_path / "sample-folder"
        folder.mkdir()
        if case == "on-a-repository-no-launch-pinned":
            _git_helper().init(folder)
        (folder / "home").mkdir()
        before = {str(path) for path in tmp_path.rglob("*")}
        done = _plain_start(["--end", "--epic-close"], folder)
        assert {str(path) for path in tmp_path.rglob("*")} == before
    else:
        pinned = _Closable(request.getfixturevalue("launch_repository"), tmp_path)
        if case != "no-run-was-launched":
            run = pinned.made(pinned.call())[0]["run"]
            change = _LOST_RECORDS.get(case, lambda pinned, run: (pinned.runs / f"{run['run_id']}.json").unlink())
            change(pinned, run)
        files = pinned.files()
        done = pinned.session(pinned.close()).done
        assert _changed_files(files, pinned.files(), pinned) == []
    assert (done.returncode, done.stderr) == (0, "")
    [told] = _printed(done.stdout)
    assert (told["ended"], told["story_outcome"], told["epic_close"]) == (None, None, None) and "way_out" in told


def test_epic_close_with_no_slot_is_refused_after_the_run_ended(launch_repository, tmp_path):
    # The session cannot be told: `--end` alone has nothing left to do there, and a close may have.
    pinned = _Closable(launch_repository, tmp_path)
    pinned.made(pinned.call(), pinned.end())
    before = pinned.files()
    done = pinned.session(pinned.command([str(pinned.script), "--end", "--epic-close"])).done
    assert (done.returncode, done.stdout) == (1, "") and "found no fresh handoff slot" in done.stderr
    assert _changed_files(before, pinned.files(), pinned) == []


def _broken(case: str, pinned: _Closable) -> Path:
    """Break the file the case names, below the state root."""
    files = {"a-step-log": "resolve/step-log.jsonl", "an-earlier-tip-record": "tip/seg-20200101T000000Z.jsonl"}
    path = next((pinned.state_root / file for name, file in files.items() if case.startswith(name)), pinned.close_file)
    path.parent.mkdir(parents=True, exist_ok=True)
    if case == "an-epic-close-log-a-newer-release-wrote":
        path.write_text('{"schema":2,"epic":"71","written_at":"2026-01-02T03:04:05Z"}\n', encoding="utf-8")
    elif case == "an-epic-close-log-that-cannot-be-written":
        path.mkdir()
    else:
        path.write_text('sample\n{"schema":1}\n', encoding="utf-8")
    return path


# Each record that stands in the way of a close, and the lists the call cannot print then, each refused for its own reason.
_LISTS = ("remediation_commits", "step_log_entries", "breaks_and_rearms")
_BROKEN = {
    "a-step-log-that-does-not-read": ["step_log_entries"],
    "an-earlier-tip-record-that-does-not-read": ["remediation_commits", "breaks_and_rearms"],
    "an-epic-close-log-that-does-not-read": [],
    "an-epic-close-log-a-newer-release-wrote": [],
    "an-epic-close-log-that-cannot-be-written": [],
}


@pytest.mark.parametrize("case", list(_BROKEN))
def test_epic_close_refused_where_a_record_does_not_read(case, launch_repository, tmp_path):
    pinned = _Closable(launch_repository, tmp_path)
    pinned.made(pinned.call(), pinned.start_of(_SECOND))
    path = _broken(case, pinned)
    held = path.read_bytes() if path.is_file() else None
    [told], done = pinned.tried(pinned.close())
    close = _close_told(told, done, False)
    assert told["ended"] is not None and pinned.chain()[-1]["entry"] == "run-end" and len(pinned.closings()) == 1
    assert len(close["refused"]) == max(1, len(_BROKEN[case])) and all(path.name in reason for reason in close["refused"])
    assert (path.read_bytes() if path.is_file() else None) == held
    assert pinned.close_file.is_file() is (path == pinned.close_file and held is not None)
    assert [name for name in _LISTS if close[name] is None] == _BROKEN[case]
    assert close[_NOT_KNOWN] == (None if case == "an-earlier-tip-record-that-does-not-read" else [])


def test_epic_close_names_each_reason_it_is_refused_for(launch_repository, tmp_path):
    pinned = _Closable(launch_repository, tmp_path)
    pinned.gate(_THIRD, "FAIL")
    _broken("a-step-log-that-does-not-read", pinned)
    [_, commit, told], done = pinned.tried(pinned.call(), pinned.remediate("one"), pinned.close())
    refused = _close_told(told, done, False)["refused"]
    assert len(refused) == 3
    for named in (_THIRD, commit["new_tip"], "step-log.jsonl"):
        assert len([reason for reason in refused if named in reason]) == 1, (named, refused)


_LAUNCH_WORDS = ["--epic", _EPIC, "--profile", "light", "--mode", "attended"]


@pytest.mark.parametrize("words", [["--epic-close"], [*_LAUNCH_WORDS, "--epic-close"], ["--end", "--epic-close", "--epic", _EPIC]])
def test_epic_close_goes_with_the_end_alone(words, launch_repository, tmp_path):
    pinned = _Closable(launch_repository, tmp_path)
    pinned.made(pinned.call())
    before = pinned.chain()
    done = pinned.session(pinned.call([str(pinned.script), *words])).done
    assert (done.returncode, done.stdout) == (2, "")
    said = done.stderr.splitlines()[-1]
    assert "--end" in said and ("--epic" if "--end" in words else "--epic-close") in said
    assert pinned.chain() == before and pinned.closes() == []
