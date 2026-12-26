#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the end of a UCG run, `run_launch.py --end`.

- `test_end_recomputes_outcome`: `--end` appends a closing entry to the tip
  record, with the outcome of the last story the session's run started, and a
  run-end entry to the chain, and writes nothing else. The outcome is the one
  the story's gate files give under the profile the run record holds,
  `unreadable` where they give none. One case each for the run it ends, the
  story it names, the segment it writes in, which is the one the story was
  started in, and the project root it reads from.
- `test_end_records_what_a_story_start_would`: the same outcome, word for word,
  as the one a story start records.
- `test_end_without_run_is_noop`: from a session with no open run, on a
  repository no launch pinned and outside any, it exits 0 and changes no file.
- `test_end_names_new_session`: what it prints names the way out of the run
  rules, and that way leaves them, where a resumed or a cleared session stays.
  It says of those two only that neither is a new session: a resumed session
  that is cleared then has neither the id nor the process of the run.
- `test_end_refused_writes_nothing` and
  `test_end_refused_in_a_repository_it_cannot_read`: with no slot while a run is
  open, or with a record or a repository it cannot read, it exits 1.
- `test_end_cut_off_is_made_again`: the closing entry comes first, and an end
  made again after it ends the run.
- `test_end_takes_no_argument_of_a_launch`.
- `test_end_waits_for_a_launch_that_closes_its_run`: an end beside a launch that
  closes the resumed run of its session ends it after that launch, once.

Each call is made as `launched_run.py` says. Every name, key and value is
invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import shlex
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
from launched_run import (
    _Driven,
    _EPIC,
    _FIRST,
    _HELD,
    _KERNEL_FLAGS,
    _LATER,
    _LOST_RECORDS,
    _OTHER_SESSION,
    _OUTCOMES,
    _SCRIPTS,
    _SECOND,
    _THIRD,
    _append,
    _changed_files,
    _entry_of_the_end,
    _git_helper,
    _is_the_outcome,
    _plain_start,
    _printed,
    _records,
    _stand_in,
    _time_in,
    _told,
)

# ---------------------------------------------------------------------------
# The end of a run
# ---------------------------------------------------------------------------

# Each case of which run the session ends and which story is that run's last, where the files of every story stand.
_WHICH = {
    "a-story-re-entered": (_FIRST, "reloop"),
    "by-its-process-after-clear": (_SECOND, "advance"),
    "between-two-other-runs": (_SECOND, "advance"),
    "after-a-re-pin-inside-the-run": (_SECOND, "advance"),
    "started-after-a-re-pin-inside-the-run": (_SECOND, "defer"),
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
    elif case.endswith("after-a-re-pin-inside-the-run"):
        [run, *_] = pinned.made(pinned.call(), *[pinned.start_of(_SECOND)] * (not case.startswith("started")))
        away = pinned.repo / "sample-kept"
        pinned.gate(_SECOND, "CONCERNS", away)
        pinned.re_pin(_LATER, trace_output_dir=str(away))
        *_, told = pinned.made(*[pinned.start_of(_SECOND)] * case.startswith("started"), pinned.end())
    elif case == "from-a-linked-worktree":
        _git_helper().git(pinned.repo, "switch", "-q", "main")
        worktree = tmp_path / "sample-worktree"
        _git_helper().git(pinned.repo, "worktree", "add", "-q", str(worktree), f"ultracode/epic-{_EPIC}")
        pinned.gate(_SECOND, "CONCERNS", worktree / "sample-kept")
        # The marker is the worktree's own too: the main checkout's says that the sweep covered less.
        pinned.swept(_SECOND, checkout=worktree)
        pinned.swept(_SECOND, "scope=scoped")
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
def test_end_recomputes_outcome(case, launch_repository, tmp_path, monkeypatch):
    relative = case == "from-a-linked-worktree" or "checkout" in case and case in _WHICH
    # A segment launch records the folder resolved, so that of a project below the top is named as the project's own.
    root = "{project-root}/sample-project" if case == "a-project-below-the-top-of-its-checkout" else "{project-root}"
    values = {"trace_output_dir": f"{root}/sample-kept"} if relative else None
    pinned = _Driven(launch_repository, tmp_path, values)
    segment, before = pinned.segment, datetime.now(timezone.utc)
    if case in _WHICH:
        if relative:  # the same name below the top of the main checkout, with another outcome
            pinned.gate(_SECOND, "FAIL", pinned.repo / "sample-kept")
        run, told = _end_of(case, pinned, tmp_path)
        expected = None if _WHICH[case] is None else (*_WHICH[case], "")
        segment = _LATER if case == "started-after-a-re-pin-inside-the-run" else segment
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
    # The segment the story was started in, and no other, gated it.
    for name in {pinned.segment, _LATER} - {segment}:
        assert pinned.closings(name) == []
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", pinned.env["ULTRACODE_STATE_ROOT"])
    gated = [_records().gated_stories(pinned.repo / ".git", name).get(expected[0]) for name in (segment, _LATER)]
    assert gated == [None if expected[1] == "unreadable" else expected[1], gated[0] if segment == _LATER else None]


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
    "its-earlier-run-is-still-open",
    "its-record-is-lost",
    *_LOST_RECORDS,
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
    elif case == "its-earlier-run-is-still-open":
        pinned.made(pinned.call(), pinned.start_of(_FIRST), pinned.call(), pinned.start_of(_SECOND), pinned.end())
    elif case == "its-record-is-lost" or case in _LOST_RECORDS:
        run = pinned.made(pinned.call(), pinned.start_of(_SECOND))[0]["run"]
        change = _LOST_RECORDS.get(case, lambda pinned, run: (pinned.runs / f"{run['run_id']}.json").unlink())
        change(pinned, run)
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
        expected = ("another-sessions-run-is-open", "its-earlier-run-is-still-open", "its-record-is-lost", *_LOST_RECORDS)
        assert still_open == (1 if case in expected else 0)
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
    # What keeps the process or the id is named too, since a cleared and a resumed session each look like a new one.
    kept = "`/clear` keeps this session's process, and `--resume` and `--continue` keep its session id"
    assert said.endswith(f" {kept}, so neither a cleared nor a resumed session is a new one.")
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
    # A resume, then `/clear` in the process that resumed it.
    assert rules("cleared-sample-session", resumed) is False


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
    # The start check refuses it, before the script reads which run to end.
    assert said in done.stderr and "run_launch.py refuses to start" in done.stderr and "Traceback" not in done.stderr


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
    launch, *ends = pinned.chain()
    assert told["ended"] == launch["run_id"] and [_told(closing)[2] for closing in pinned.closings()] == ["advance"]
    assert [(entry["entry"], entry.get("reason")) for entry in ends] == [("run-end", "session-gone"), ("run-end", None)]
