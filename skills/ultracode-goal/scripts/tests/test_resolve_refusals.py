#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the guard's refusal of `resolve_write.py` outside an attended step.

The script records an operator's decision, so the operator answers in the
session that calls it. UCG's guard refuses the call, with a rule id of the class
`attended-step`, where its hook input comes from an agent, where the session is
a headless run's of the current segment, and where it is in mid-story: its run
is open and the story that run started last has no outcome on record.

- `test_agent_refused`: each call the agent-id probe recorded of an agent, made
  in a session of no run and in one of an attended run.
- `test_headless_run_refused`: a headless run's session, its run open and after
  that run ended itself, or a launch ended it; resumed, and after `/clear`.
- `test_mid_story_refused`: the session of an open run with a story started, by
  its id and by its process, in the run's segment and in a later one.
- `test_attended_step_twins`: a copy of the guard with one rule taken out lets
  the calls of that rule through, and still refuses those of the other two.
- `test_deny_names_exit`: each deny names its rule, the case it matched and its
  way out, and each way out it names is one: the same write is recorded there.
- `test_allowed_calls_listed`: a write of the run's own session after its run
  ended, and one of a headless session that is no UCG run, are let through, and
  the Epic's close and the next segment launch each list them. Its cases whose
  ids start with `seeded` run on a copy of the kernel with one of those three
  taken out, and the same check reports that one.
- `test_refused_write_changes_nothing`: a refused call leaves every file of the
  repository and of the state root as it was.
- `test_rule_named_where_several_hold`: the agent's first, then the headless
  run's, then the one on the story.
- `test_monitor_call_refused`: the same call through the Monitor tool.
- `test_calls_of_other_scripts_are_let_through`, from a session in which all
  three hold, and `test_guard_in_another_form_refuses_none`: the rules are on
  that one script, where the guard is armed in the kernel start form on a
  repository a launch pinned.
- `test_writer_started_in_another_form_keeps_its_own_refusal`: a call the
  kernel-form rule refuses is refused by that rule alone.
- `test_calls_the_rules_do_not_see`: a headless session whose first launch
  claimed attended, and a script that holds the call, are let through.
- `test_records_that_cannot_be_read`: a tip record, the run-history chain and
  the run records, each unreadable.
- The cases of the last five whose ids start with `seeded`, but for those of the
  other scripts: a copy of the guard changed at one place refuses the call the
  case beside it lets through, or refuses it under another rule.
- `test_readings_agree_with_the_library`: on states written by hand, what the
  guard answers and what the library's functions read of the same files, for
  the run's session and for others beside it, or that those functions raise.
- `test_deny_says_what_does_not_read`: the record a deny names where the run's
  last story cannot be told, and why it does not read.
- `test_any_agent_id_refuses`: whatever value the key holds, null aside.
- `test_rules_in_the_vocabulary`: the three rule ids, their class and their deny
  kinds.

Each call of the first tests goes through the guard a segment launch armed, below
a process named `claude` the test starts (`launched_run.py`), on a copy of the
scripts that holds the invented steps of `test_resolve_write.py`. Every name,
key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import NamedTuple

import pytest

from launched_run import _FIRST, _LATER, _OTHER_SESSION, _SCRIPTS, _SECOND, _append, _changed_files, _git_helper, _printed, _records, _stand_in
from test_epic_close import _Closable, _close_told
from test_resolve_write import _by_hand, _declaration, _entries, _launches, _log, _with_steps, _write

_GUARD = "guard_pretooluse.py"
_WRITER = "resolve_write.py"
_HOOK_INPUTS = _SCRIPTS.parent / "assets" / "seeded" / "hook-inputs"
_RULE_ID = re.compile(r"(?<![\w-])G-[a-z]+(?:-[a-z]+)*-[0-9]{2}(?![\w-])")
_CLASS = "attended-step"
_RULES = {"agent": "G-attended-step-01", "headless": "G-attended-step-02", "mid-story": "G-attended-step-03"}
# The way out each deny names.
_WAYS_OUT = {
    "agent": "The way out: the main session of an attended window answers",
    "headless": "The way out: an attended session answers",
    "mid-story": "The way out: end the run with `run_launch.py --end`, or answer from a new Claude Code session.",
}
_MAIN = "main-session"
_CALLERS = ("fork", "subagent", "workflow-agent")
_HEADLESS_SESSION = {"session_id": "sample-headless-session"}
_NEW_SESSION = {"session_id": "new-sample-session"}


def _input_of(caller: str) -> dict:
    """The hook input the agent-id probe kept of a call by `caller`, its folder and its command aside."""
    kept = json.loads((_HOOK_INPUTS / "agent-id-in-forks-and-agents" / f"{caller}.json").read_text(encoding="utf-8"))
    return {name: value for name, value in kept["hook_input"].items() if name not in ("cwd", "tool_input")}


def _headless_input() -> dict:
    """What the kept hook input of a `claude -p` session says of it: its ids, transcript and mode, no run among them."""
    kept = json.loads((_HOOK_INPUTS / "stop-input-interactive" / "13-child-session-stop.json").read_text(encoding="utf-8"))
    return {name: kept[name] for name in ("session_id", "transcript_path", "prompt_id", "permission_mode", "effort")}


class _Answer(NamedTuple):
    """What a session that asked for a write got: its exit code, what its last call printed, the reason of the guard's
    deny, None where it let the call through, and what stood on stderr."""

    code: int
    printed: dict
    denied: str | None
    errors: str


def _answer(done: subprocess.CompletedProcess) -> _Answer:
    last = (_printed(done.stdout) or [{}])[-1]
    given = last.get("hookSpecificOutput") or {}
    return _Answer(
        done.returncode, last, given["permissionDecisionReason"] if given.get("permissionDecision") == "deny" else None, done.stderr
    )


def _asked(pinned: _Closable, before: list[str], changed: dict) -> _Answer:
    """One session that makes the calls `before`, then asks for a write with the hook input changed by `changed`."""
    return _answer(pinned.session(*before, _write(pinned, **changed)).done)


def _refusal_problems(pinned: _Closable, rule: str, answer: _Answer, entries: int = 0) -> list[str]:
    """What is other than a call refused by the rule `rule` alone, on both streams, with no handoff slot left and no
    entry past the first `entries` of the step log."""
    if answer.denied is None:
        return [f"the call was let through: exit {answer.code}, {answer.printed}, {answer.errors[-600:]!r}"]
    problems = []
    _records()
    from lib import vocab

    if {(named, vocab.RULE_IDS.get(named)) for named in _RULE_ID.findall(answer.denied)} != {(_RULES[rule], _CLASS)}:
        problems.append(f"the deny names other rules than {_RULES[rule]} of the class {_CLASS}: {answer.denied}")
    if answer.code != 2 or answer.errors.splitlines()[-1:] != [answer.denied]:
        problems.append(f"the deny exits {answer.code} and says on stderr {answer.errors[-600:]!r}")
    if _stand_in().slots(pinned.slots):
        problems.append("the refused call left a handoff slot")
    if len(_entries(_log(pinned))) != entries:
        problems.append("the refused call left an entry in the step log")
    return problems


def _recorded(pinned: _Closable, answer: _Answer, changed: dict) -> bool:
    """Whether the call was let through, and its write is the latest entry of the step log."""
    if answer.denied is not None or answer.code != 0:
        return False
    entry = _entries(_log(pinned))[-1]
    assert answer.printed == {"entry": entry, "step_log": str(_log(pinned))}
    assert entry["session_id"] == changed.get("session_id", _stand_in().SESSION_ID)
    return True


def _scripts(tmp_path: Path, change: tuple[str, str, str] | None = None) -> Path:
    """A copy of the scripts that holds the invented steps, with the text `change` names of one of its files, its path
    from the scripts folder, put in the place of another."""
    scripts = _with_steps(tmp_path)
    if change is not None:
        name, old, new = change
        source = (scripts / name).read_text(encoding="utf-8")
        assert source.count(old) == 1, f"{name} holds {old!r} {source.count(old)} times, not once"
        (scripts / name).write_text(source.replace(old, new), encoding="utf-8")
    return scripts


def _repository(fixture, tmp_path: Path, change: tuple[str, str, str] | None = None) -> _Closable:
    """A repository pinned from that copy."""
    return _Closable(fixture, tmp_path, _scripts(tmp_path, change))


# ---------------------------------------------------------------------------
# The calls each rule refuses
# ---------------------------------------------------------------------------

# Each state a session asks for a write in: from the repository, the calls the session makes first and its hook input.
_State = Callable[[_Closable], tuple[list[str], dict]]


def _resumed(pinned: _Closable, *calls: str) -> tuple[list[str], dict]:
    """The state of a session that made `calls`, ended and was resumed under its id, in another process."""
    pinned.launched(*calls)
    return [], {}


def _closed_by_a_launch(pinned: _Closable, *calls: str) -> tuple[list[str], dict]:
    """That state, after a launch of another session found the process gone and ended the run."""
    pinned.launched(*calls)
    pinned.launched(pinned.call(session_id=_OTHER_SESSION))
    assert [entry["reason"] for entry in pinned.chain() if entry["entry"] == "run-end"] == ["session-gone"]
    return [], {}


def _in_a_later_segment(pinned: _Closable, *after: str) -> tuple[list[str], dict]:
    """The state of a session whose run a segment launch came after, which makes the calls `after` there."""
    pinned.re_pin(_LATER)
    return list(after), {}


def _headless(pinned: _Closable, **changed) -> str:
    return pinned.call(pinned.words(mode="headless"), **{**_HEADLESS_SESSION, **changed})


def _headless_ended_by_a_launch(pinned: _Closable) -> tuple[list[str], dict]:
    _closed_by_a_launch(pinned, _headless(pinned))
    return [], _HEADLESS_SESSION


_AGENT_CASES: dict[str, _State] = {
    **{f"a-{caller}-of-a-session-in-no-run": lambda p, c=caller: ([], _input_of(c)) for caller in _CALLERS},
    **{
        f"a-{caller}-of-an-attended-runs-session": lambda p, c=caller: ([p.call(**_input_of(_MAIN))], _input_of(c))
        for caller in _CALLERS
    },
}
_HEADLESS_CASES: dict[str, _State] = {
    "its-run-open": lambda p: ([_headless(p)], _HEADLESS_SESSION),
    "after-its-run-ended-itself": lambda p: ([_headless(p), p.end(**_HEADLESS_SESSION)], _HEADLESS_SESSION),
    "after-a-launch-ended-its-run": _headless_ended_by_a_launch,
    "resumed": lambda p: (p.launched(_headless(p)) and [], _HEADLESS_SESSION),
    "after-clear": lambda p: ([_headless(p)], {"session_id": "cleared-sample-session"}),
}
# Each case of a run in mid-story, and the story it names.
_MID_STORY_CASES: dict[str, tuple[_State, str]] = {
    "its-first-story-started": (lambda p: ([p.call(), p.start_of(_FIRST)], {}), _FIRST),
    "its-second-story-started": (lambda p: ([p.call(), p.start_of(_FIRST), p.start_of(_SECOND)], {}), _SECOND),
    "after-clear": (
        lambda p: ([p.call(session_id="sample-session-before-clear"), p.start_of(_FIRST, session_id="sample-session-before-clear")], {}),
        _FIRST,
    ),
    "resumed": (lambda p: _resumed(p, p.call(), p.start_of(_FIRST)), _FIRST),
    "resumed-after-a-launch-ended-its-run": (lambda p: _closed_by_a_launch(p, p.call(), p.start_of(_FIRST)), _FIRST),
    "its-story-started-in-an-earlier-segment": (
        lambda p: p.launched(p.call(), p.start_of(_FIRST)) and _in_a_later_segment(p),
        _FIRST,
    ),
    "its-story-started-after-a-later-launch": (lambda p: p.launched(p.call()) and _in_a_later_segment(p, p.start_of(_SECOND)), _SECOND),
}


@pytest.mark.parametrize("case", list(_AGENT_CASES))
def test_agent_refused(case, launch_repository, tmp_path):
    pinned = _repository(launch_repository, tmp_path)
    before, changed = _AGENT_CASES[case](pinned)
    assert changed["agent_id"] and _refusal_problems(pinned, "agent", _asked(pinned, before, changed)) == []
    assert len(pinned.chain()) == len(before)


@pytest.mark.parametrize("case", list(_MID_STORY_CASES))
def test_mid_story_refused(case, launch_repository, tmp_path):
    pinned = _repository(launch_repository, tmp_path)
    state, story = _MID_STORY_CASES[case]
    answer = _asked(pinned, *state(pinned))
    assert _refusal_problems(pinned, "mid-story", answer) == []
    assert re.findall(r"\b61-\d-sample-story\b", answer.denied) == [story]


@pytest.mark.parametrize("case", list(_HEADLESS_CASES))
def test_headless_run_refused(case, launch_repository, tmp_path):
    pinned = _repository(launch_repository, tmp_path)
    before, changed = _HEADLESS_CASES[case](pinned)
    assert _refusal_problems(pinned, "headless", _asked(pinned, before, changed)) == []
    # No story was started, so no other rule holds; and the run stands as the case says.
    assert "story-start" not in [entry["entry"] for entry in pinned.created()]
    assert len([entry for entry in pinned.chain() if entry["entry"] == "run-end"]) == ("ended" in case)


# ---------------------------------------------------------------------------
# The twins
# ---------------------------------------------------------------------------

# The line of the guard that decides each rule, and the one of its twin, which never holds.
_RULE_TESTS = {
    "agent": '    if hook_input.get("agent_id") is not None:\n',
    "headless": "    if headless is not None:\n",
    "mid-story": "    if unclosed:\n",
}
_NEVER = "    if False:\n"
# The cases a twin is asked, in one repository, each from a session of its own that asks before the next one launches.
_TWIN_CASES: list[tuple[str, str, _State]] = [
    *(("agent", case, state) for case, state in _AGENT_CASES.items() if case.endswith("no-run")),
    ("agent", "a-subagent-of-an-attended-runs-session", _AGENT_CASES["a-subagent-of-an-attended-runs-session"]),
    ("headless", "after-its-run-ended-itself", _HEADLESS_CASES["after-its-run-ended-itself"]),
    (
        "headless",
        "its-run-open",
        lambda p: ([_headless(p, session_id="other-headless-session")], {"session_id": "other-headless-session"}),
    ),
    ("mid-story", "its-first-story-started", _MID_STORY_CASES["its-first-story-started"][0]),
]


@pytest.mark.parametrize("twin", ["agent", "mid-story", "headless"])
def test_attended_step_twins(twin, launch_repository, tmp_path):
    pinned = _repository(launch_repository, tmp_path, (f"hooks/{_GUARD}", _RULE_TESTS[twin], _NEVER))
    let_through = 0
    for rule, case, state in _TWIN_CASES:
        before, changed = state(pinned)
        answer = _asked(pinned, before, changed)
        problems = _refusal_problems(pinned, rule, answer, let_through)
        if rule != twin:
            assert problems == [], case
            continue
        # The check the rule's own cases pass fails here, since the write went through.
        assert [problem.split(":")[0] for problem in problems] == ["the call was let through"], case
        assert _recorded(pinned, answer, changed), case
        let_through += 1
    assert let_through == {"agent": 4, "headless": 2, "mid-story": 1}[twin] == len(_entries(_log(pinned)))


# ---------------------------------------------------------------------------
# What each deny says, and that each way out is one
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("rule", ["agent", "mid-story", "headless"])
def test_deny_names_exit(rule, launch_repository, tmp_path):
    pinned = _repository(launch_repository, tmp_path)
    if rule == "agent":
        changed = _input_of("workflow-agent")
        reason = _asked(pinned, [], changed).denied
        said = [
            "the call comes from a subagent or a workflow agent: its hook input carries an agent_id, which a call the main",
            "session makes itself does not.",
            "answers, and makes this call itself.",
        ]
        exits = [([], _input_of(_MAIN))]
    elif rule == "headless":
        reason = _asked(pinned, [_headless(pinned), pinned.end(**_HEADLESS_SESSION)], _HEADLESS_SESSION).denied
        run = pinned.chain()[0]
        said = [
            f"this session is a headless run's: {run['run_id']}, a run of the current segment, {pinned.segment}, is on record",
            "with mode headless, and stays so after it has ended.",
            "answers, one that no headless run of this segment names.",
        ]
        exits = [([], _NEW_SESSION), ([pinned.call()], {})]
    else:
        reason = _asked(pinned, [pinned.call(), pinned.start_of(_SECOND)], {}).denied
        run = pinned.chain()[0]
        said = [
            f"this session is in mid-story: its run {run['run_id']} is open",
            f"and {_SECOND}, the story it started last, has no outcome on record.",
        ]
        [end] = re.findall(r"The whole call that ends it is `([^`]+)`, which puts the story's outcome on record", reason)
        words = shlex.split(end)[4:]
        assert words == [str(pinned.script), "--end"] and end == pinned.command(words)
        assert "; make this call again after it." in reason and "A cleared or a resumed session is no new one." in reason
        # From a new session while the story is still open, then from the same one once it made the call the deny prints.
        exits = [([], _NEW_SESSION), ([pinned.call(words)], {})]
    opening = f"UltraCode-Goal guard, rule {_RULES[rule]}: refusing this Bash command, because it runs {_WRITER}, "
    assert reason.startswith(f"{opening}which records an operator's decision, an attended step, and ")
    assert [words for words in [*said, _WAYS_OUT[rule]] if words not in reason] == []
    for before, answering in exits:
        assert _recorded(pinned, _asked(pinned, before, answering), answering)
    if rule == "mid-story":
        [closing] = pinned.closings()
        assert (closing["run_id"], closing["story_outcome"]["story"]) == (run["run_id"], _SECOND)
        assert pinned.chain()[-1]["entry"] == "run-end"


# ---------------------------------------------------------------------------
# The calls that are let through, and where their writes are listed
# ---------------------------------------------------------------------------

# Each piece of the kernel that lets such a write through or lists it: its file, its text, the text in its place, and
# what the check then reports.
_LISTED_BY = {
    "with-no-handoff-slot": (
        f"hooks/{_GUARD}",
        '_HANDOFF_SCRIPTS = ("run_launch.py", "resolve_write.py", ',
        '_HANDOFF_SCRIPTS = ("run_launch.py", ',
        ["the write was not recorded"],
    ),
    "with-a-close-that-lists-nothing": (
        "run_launch.py",
        "    return entries[start:]\n",
        "    return []\n",
        ["the Epic's close did not list the write"],
    ),
    "with-a-launch-that-lists-nothing": (
        "lib/launch_steps.py",
        '        "entries": entries[start:],\n',
        '        "entries": [],\n',
        ["the next segment launch did not list the write"],
    ),
}
_ALLOWED: dict[str, _State] = {
    "a-runs-own-session-after-its-run-end": lambda p: ([p.call(), p.start_of(_FIRST), p.end()], {}),
    "a-headless-session-that-is-no-run": lambda p: ([], _headless_input()),
}
_SEEDED_LISTINGS = {f"seeded-{case}-{piece}": (case, piece) for case in _ALLOWED for piece in _LISTED_BY}


def _listing_problems(pinned: _Closable, state: _State) -> list[str]:
    """What is other than a write let through, then listed at the close of the Epic and at the next segment launch."""
    before, changed = state(pinned)
    if not _recorded(pinned, _asked(pinned, before, changed), changed):
        return ["the write was not recorded"]
    [entry] = _entries(_log(pinned))
    problems = []
    # The run of the Epic's close is the session's own, or, for the session of no run, one launched now.
    printed, done = pinned.tried(*([] if before else [pinned.call()]), pinned.close())
    if entry not in _close_told(printed[-1], done, True)["step_log_entries"]:
        problems.append("the Epic's close did not list the write")
    _by_hand(pinned, json.dumps(_declaration(5)) + "\n")
    launch = _launches(pinned)
    assert launch["segment"] != pinned.segment
    if entry not in launch["step_log_listing"]["entries"]:
        problems.append("the next segment launch did not list the write")
    return problems


@pytest.mark.parametrize("case", [*_ALLOWED, *_SEEDED_LISTINGS])
def test_allowed_calls_listed(case, launch_repository, tmp_path):
    if case in _ALLOWED:
        assert _listing_problems(_repository(launch_repository, tmp_path), _ALLOWED[case]) == []
        return
    session, piece = _SEEDED_LISTINGS[case]
    *change, expected = _LISTED_BY[piece]
    assert _listing_problems(_repository(launch_repository, tmp_path, tuple(change)), _ALLOWED[session]) == expected


# ---------------------------------------------------------------------------
# A refused call changes nothing
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("logs", ["beside-earlier-writes", "before-any-write"])
@pytest.mark.parametrize("rule", list(_RULES))
def test_refused_write_changes_nothing(rule, logs, launch_repository, tmp_path):
    pinned = _repository(launch_repository, tmp_path)
    written = [pinned.state_root / name for name in ("resolve/step-log.jsonl", "tip/rulings.jsonl", "queue/items.jsonl")]
    if logs == "beside-earlier-writes":
        assert _recorded(pinned, _asked(pinned, [], _NEW_SESSION), _NEW_SESSION)
    assert [path.is_file() for path in written] == [logs == "beside-earlier-writes"] * 3
    state = {
        "agent": lambda p: ([p.call()], _input_of("subagent")),
        "headless": _HEADLESS_CASES["its-run-open"],
        "mid-story": _MID_STORY_CASES["its-first-story-started"][0],
    }[rule]
    before, changed = state(pinned)
    pinned.launched(*before)
    entries = len(_entries(_log(pinned)))
    # The same session, resumed under its id: what it did before is on record, and the refused call is all it does.
    refused, files = _write(pinned, **changed), pinned.files()
    answer = _answer(pinned.session(refused).done)
    assert _refusal_problems(pinned, rule, answer, entries) == []
    assert _changed_files(files, pinned.files(), pinned) == []
    # A write that goes through changes each of the three.
    assert _recorded(pinned, _asked(pinned, [], _NEW_SESSION), _NEW_SESSION)
    changed_files = _changed_files(files, pinned.files(), pinned)
    assert [str(path) for path in written if str(path) not in changed_files] == []


# ---------------------------------------------------------------------------
# Where the rules hold, and which one is named
# ---------------------------------------------------------------------------

_HEADLESS_MID_STORY: _State = lambda p: ([_headless(p), p.start_of(_FIRST, **_HEADLESS_SESSION)], _HEADLESS_SESSION)
_AS_AN_AGENT = {"agent_id": "a0000000000000017", "agent_type": "general-purpose"}
_SEVERAL: dict[str, tuple[_State, dict, str]] = {
    "an-agent-of-a-headless-run": (_HEADLESS_CASES["its-run-open"], _AS_AN_AGENT, "agent"),
    "an-agent-of-a-run-in-mid-story": (_MID_STORY_CASES["its-first-story-started"][0], _AS_AN_AGENT, "agent"),
    "a-headless-run-in-mid-story": (_HEADLESS_MID_STORY, {}, "headless"),
    "an-agent-of-a-headless-run-in-mid-story": (_HEADLESS_MID_STORY, _AS_AN_AGENT, "agent"),
}


@pytest.mark.parametrize("case", list(_SEVERAL))
def test_rule_named_where_several_hold(case, launch_repository, tmp_path):
    pinned = _repository(launch_repository, tmp_path)
    state, caller, rule = _SEVERAL[case]
    before, changed = state(pinned)
    assert _refusal_problems(pinned, rule, _asked(pinned, before, {**changed, **caller})) == []


@pytest.mark.parametrize("rule", list(_RULES))
def test_monitor_call_refused(rule, launch_repository, tmp_path):
    pinned = _repository(launch_repository, tmp_path)
    state = {
        "agent": _AGENT_CASES["a-subagent-of-a-session-in-no-run"],
        "headless": _HEADLESS_CASES["its-run-open"],
        "mid-story": _MID_STORY_CASES["its-first-story-started"][0],
    }[rule]
    before, changed = state(pinned)
    assert _refusal_problems(pinned, rule, _asked(pinned, before, {**changed, "tool_name": "Monitor"})) == []


# The words of each call of another script, from its path on, and a command that runs no script.
_OTHER_CALLS = {
    "the-end-of-the-run": lambda p: [str(p.script), "--end"],
    "a-launch": lambda p: p.words(),
    "a-story-start": lambda p: [str(p.script.with_name("preflight_check.py")), "--assert-armed", "--story", _SECOND],
    "a-remediation-commit": lambda p: [str(p.script.with_name("remediation_commit.py"))],
    "a-script-that-takes-no-slot": lambda p: [str(p.script.with_name("gate_eval.py")), "--help"],
    "a-command-that-runs-no-kernel-script": None,
}


@pytest.mark.parametrize("call", list(_OTHER_CALLS))
def test_calls_of_other_scripts_are_let_through(call, launch_repository, tmp_path):
    pinned = _repository(launch_repository, tmp_path)
    before, session = _HEADLESS_MID_STORY(pinned)
    changed = {**session, **_AS_AN_AGENT}
    words = [] if _OTHER_CALLS[call] is None else _OTHER_CALLS[call](pinned)
    if not words:
        changed["tool_input"] = {"command": "/bin/ls"}
    # The guard alone, in the session each of the three rules is about: first on the writer's call, then on this one.
    assert _refusal_problems(pinned, "agent", _asked(pinned, before, {**session, **_AS_AN_AGENT})) == []
    done = pinned.session(pinned.guard(words, **changed)).done
    assert (done.returncode, done.stdout, done.stderr) == (0, "", "")


_FORM_TEST = "    _kernel_start_gate(command)\n    _bash_records_gate(event)\n"


def _asked_wherever(words: str) -> tuple[str, str, str]:
    """The change of a guard that asks the three rules of each command that holds `words`, whatever its form, first."""
    return f"hooks/{_GUARD}", _FORM_TEST, f"    if {words!r} in command:\n        _attended_step_gate(event, [_DECISION_WRITER])\n{_FORM_TEST}"


@pytest.mark.parametrize("copy", ["shipped", "seeded-a-guard-that-asks-its-rules-of-the-call-in-any-form"])
def test_writer_started_in_another_form_keeps_its_own_refusal(copy, launch_repository, tmp_path):
    pinned = _repository(launch_repository, tmp_path, None if copy == "shipped" else _asked_wherever(_WRITER))
    pinned.launched(*_HEADLESS_MID_STORY(pinned)[0])
    command = shlex.join(["uv", "run", str(pinned.script.with_name(_WRITER)), "--kind", "sample-step"])
    answer = _answer(pinned.session(pinned.guard([], tool_input={"command": command}, **_HEADLESS_SESSION, **_AS_AN_AGENT)).done)
    assert answer.code == 2 and set(_RULE_ID.findall(answer.denied)) == {"G-kernel-form-02" if copy == "shipped" else _RULES["agent"]}


_OTHER_FORMS = ["armed-in-the-8-0-0-form", "on-a-repository-no-launch-pinned"]


@pytest.mark.parametrize("case", [*_OTHER_FORMS, *(f"seeded-a-guard-that-refuses-{form}" for form in _OTHER_FORMS)])
def test_guard_in_another_form_refuses_none(case, launch_repository, tmp_path):
    change = _asked_wherever(_WRITER) if case.startswith("seeded") else None
    if case.endswith("armed-in-the-8-0-0-form"):
        pinned = _repository(launch_repository, tmp_path, change)
        pinned.launched(*_HEADLESS_MID_STORY(pinned)[0])
        repo, env, command = pinned.repo, pinned.env, pinned.command([str(pinned.script.with_name(_WRITER)), "--kind", "sample-step"])
        hook = shlex.split(pinned.hook)[:-1]
    else:
        fixture, scripts = launch_repository, _scripts(tmp_path, change)
        repo, env, start = fixture.repo, fixture.env, str(fixture.python / fixture.minor)
        command = shlex.join([start, "-I", "-S", "-B", str(scripts / _WRITER), "--kind", "sample-step"])
        hook = [start, "-I", "-S", "-B", str(scripts / "hooks" / _GUARD), os.path.realpath(repo / ".git")]
    event = _stand_in().hook_input(command, repo, **_HEADLESS_SESSION)
    assert event["agent_id"]
    done = subprocess.run(hook, cwd=repo, env=env, input=json.dumps(event), capture_output=True, text=True, timeout=120)
    if change is not None:
        assert done.returncode == 2 and _RULES["agent"] in _answer(done).denied, done.stderr
        return
    assert (done.returncode, done.stdout) == (0, ""), done.stderr


# Each call no rule sees, and the change of a guard that refuses it.
_UNSEEN = {
    "a-headless-session-whose-launch-claimed-attended": (
        f"hooks/{_GUARD}",
        'if run is None or run.get("mode") != _HEADLESS_MODE or (recorded',
        "if run is None or (recorded",
    ),
    "a-script-that-holds-the-call": _asked_wherever("sample-script.sh"),
}


@pytest.mark.parametrize("case", [*_UNSEEN, *(f"seeded-a-guard-that-refuses-{case}" for case in _UNSEEN)])
def test_calls_the_rules_do_not_see(case, launch_repository, tmp_path):
    seeded = case.startswith("seeded")
    case = case.removeprefix("seeded-a-guard-that-refuses-")
    pinned = _repository(launch_repository, tmp_path, _UNSEEN[case] if seeded else None)
    if case == "a-headless-session-whose-launch-claimed-attended":
        session = _headless_input()
        answer = _asked(pinned, [pinned.call(**session)], session)
        assert _refusal_problems(pinned, "headless", answer) == [] if seeded else _recorded(pinned, answer, session)
        return
    call = _write(pinned).rpartition(" && ")[2].removesuffix(")")
    script = pinned.repo / "sample-script.sh"
    script.write_text(f"{call}\n", encoding="utf-8")
    command = f"/bin/bash {shlex.quote(str(script))}"
    done = pinned.session(pinned.guard([], tool_input={"command": command}, **_AS_AN_AGENT), f"echo let through >&2; {command}").done
    if seeded:
        assert _RULES["agent"] in done.stderr and "let through\n" not in done.stderr
        return
    # The guard writes such a call no handoff slot, and the writer records nothing without one.
    assert (done.returncode, done.stdout) == (1, "") and done.stderr.startswith("let through\n")
    assert "resolve_write.py found no fresh handoff slot" in done.stderr and not _log(pinned).exists()


# ---------------------------------------------------------------------------
# Records that cannot be read
# ---------------------------------------------------------------------------


def _spoilt(path: Path) -> None:
    path.write_text("sample\n" + path.read_text(encoding="utf-8"), encoding="utf-8")


_UNREAD = [
    "the-tip-record",
    "the-tip-record-of-a-run-that-ended",
    "the-chain",
    "the-run-records",
    "the-chain-of-a-headless-run",
    "the-run-records-of-a-headless-run",
]
# For each of them whose write is recorded, the change of a guard that refuses it, and the rule it refuses it by.
_UNREAD_REFUSED = {
    "the-tip-record-of-a-run-that-ended": (
        "    return None if any(not resumed or reason != _SESSION_GONE for reason in ends) else run\n",
        "    return run\n",
        "mid-story",
    ),
    "the-chain": (
        'run, chain = run_of(common_dir, hook_input, process), _run_log("run-history", common_dir)\n',
        'run, chain = run_of(common_dir, hook_input, process), _run_log("run-history", common_dir) or []\n',
        "mid-story",
    ),
    "the-run-records": ("    if unread and not recorded:\n", "    if unread:\n", "headless"),
}


@pytest.mark.parametrize("case", [*_UNREAD, *(f"seeded-a-guard-that-refuses-on-{case}" for case in _UNREAD_REFUSED)])
def test_records_that_cannot_be_read(case, launch_repository, tmp_path):
    if "run-records" in case and os.geteuid() == 0:
        pytest.skip("root lists a folder that refuses it")
    seeded = case.startswith("seeded")
    case = case.removeprefix("seeded-a-guard-that-refuses-on-")
    pinned = _repository(launch_repository, tmp_path, (f"hooks/{_GUARD}", *_UNREAD_REFUSED[case][:2]) if seeded else None)
    headless = case.endswith("headless-run")
    state = _HEADLESS_CASES["its-run-open"] if headless else _MID_STORY_CASES["its-first-story-started"][0]
    before, changed = state(pinned)
    pinned.launched(*before, *([pinned.end()] if case.endswith("that-ended") else []))
    tip = pinned.state_root / "tip" / f"{pinned.segment}.jsonl"
    if "run-records" in case:
        pinned.runs.chmod(0o300)
    else:
        _spoilt(tip if "tip-record" in case else pinned.chain_file)
    try:
        answer = _asked(pinned, [], changed)
        if seeded:
            assert _refusal_problems(pinned, _UNREAD_REFUSED[case][2], answer) == []
        elif case == "the-tip-record":
            # The run is known and open, and nothing shows that it closed its story.
            assert _refusal_problems(pinned, "mid-story", answer) == []
            reason = answer.denied
            run = pinned.chain()[0]["run_id"]
            assert f"this session counts as in mid-story: its run {run} is open, and whether the story it started last has " in reason
            assert f"has an outcome on record cannot be told: the tip record {tip} does not read (line 1 is not a whole entry" in reason
            assert reason.endswith(
                "The way out: answer from a new Claude Code session. `run_launch.py --end` reads the same records, so it may "
                "refuse to end the run until they read."
            )
            assert _recorded(pinned, _asked(pinned, [], _NEW_SESSION), _NEW_SESSION)
            done = pinned.session(pinned.end()).done
            assert done.returncode == 1 and tip.name in done.stderr
        elif headless:
            # What still reads of the two says the run is headless.
            assert _refusal_problems(pinned, "headless", answer) == []
        else:
            # The session's run ended, or nothing shows that it is open.
            assert _recorded(pinned, answer, changed)
    finally:
        pinned.runs.chmod(0o700)


# ---------------------------------------------------------------------------
# The guard's reading, beside the library's
# ---------------------------------------------------------------------------

_SEGMENT, _EARLIER, _NEXT = "seg-20260101T000000Z", "seg-20250101T000000Z", "seg-20270101T000000Z"
_AT = ("2026-01-02T00:00:00Z", "2026-01-03T00:00:00Z", "2026-01-04T00:00:00Z")
_THIRD_STORY = "61-3-sample-story"
# The sessions asked about: the four of the run the states are about, then one of no run unless a state gives it one, and
# two that hold half of the run's process.
_OF_THE_RUN = {
    "its-own": ("sample-session", (4242, 7001)),
    "cleared": ("cleared-sample-session", (4242, 7001)),
    "resumed": ("sample-session", (4343, 7002)),
    "its-own-with-no-process-told": ("sample-session", None),
}
_BESIDE_IT = {
    "another": ("another-sample-session", (5151, 9001)),
    "one-with-its-pid-alone": ("third-sample-session", (4242, 9001)),
    "one-with-its-start-time-alone": ("third-sample-session", (5151, 7001)),
}
_UNTOLD = "a story that cannot be told"


class _Written:
    """Runs, segments and tip records a test writes by hand in one repository, each entry as the kernel writes it."""

    def __init__(self, folder: Path):
        import run_history

        self.runs = run_history.Runs(folder)
        self.common_dir = self.runs.common_dir
        self.segment(_SEGMENT)

    def path(self, kind: str, **identity) -> Path:
        return _records().record_path(kind, self.common_dir, **identity)

    def segment(self, name: str) -> None:
        """The record of a segment, which makes it the current one where no later segment has one."""
        _append(self.path("segment-record", segment_id=name, name="segment"), {"entry": "sample-arming"})

    def tip(self, segment: str = _SEGMENT) -> Path:
        return self.path("tip-record", segment_id=segment)

    def start(self, run: dict, story: str, segment: str = _SEGMENT) -> None:
        _append(self.tip(segment), {"entry": "story-start", "run_id": run["run_id"], "story": story, "written_at": _AT[0]})

    def closing(self, run: dict, held: object, segment: str = _SEGMENT, **reason) -> None:
        """A closing entry of `run` whose outcome is `held`, or of the story `held` names."""
        if isinstance(held, str):
            held = {"story": held, "outcome": "advance", "reasons": ["sample words"]}
        _append(self.tip(segment), {"entry": "closing", "run_id": run["run_id"], **reason, "story_outcome": held, "written_at": _AT[0]})


def _of_the_run(answer: str | None, **others: str | None) -> dict[str, str]:
    """The answer each session that gets one gets: `answer` for the run's own, `others` by name, None where one gets none."""
    return {name: value for name, value in {**dict.fromkeys(_OF_THE_RUN, answer), **others}.items() if value is not None}


_STATES: dict[str, tuple[Callable[[_Written], None], dict, bool | None]] = {}


def _entered(answers: dict, library: bool | None = True):
    """Enter a state under its function's name, with the answer of each session that gets one. Where `library` is false
    the library's functions raise on that state for the run's own session; None: whether they do turns on the Python."""

    def enter(build: Callable[[_Written], None]) -> Callable[[_Written], None]:
        _STATES[build.__name__.strip("_").replace("_", "-")] = (build, answers, library)
        return build

    return enter


@_entered({})
def _no_run(w):
    pass


@_entered({})
def _no_story_started(w):
    w.runs.launch(_AT[0])
    _append(w.tip(), {"entry": "segment-open"})


@_entered({})
def _no_tip_record_at_all(w):
    w.runs.launch(_AT[0])
    assert not w.tip().parent.exists()


@_entered(_of_the_run(_FIRST))
def _a_story_started(w):
    w.start(w.runs.launch(_AT[0]), _FIRST)


@_entered(_of_the_run(_SECOND))
def _two_stories_started(w):
    run = w.runs.launch(_AT[0])
    w.start(run, _FIRST)
    w.start(run, _SECOND)


@_entered(_of_the_run(_FIRST))
def _a_story_started_again(w):
    run = w.runs.launch(_AT[0])
    for story in (_FIRST, _SECOND, _FIRST):
        w.start(run, story)


def _closed_as(outcome: str) -> None:
    def build(w):
        run = w.runs.launch(_AT[0])
        w.start(run, _FIRST)
        w.closing(run, {"story": _FIRST, "outcome": outcome, "reasons": ["sample words"]})

    _STATES[f"its-story-closed-as-{outcome}"] = (build, {}, True)


for _outcome in ("advance", "defer", "reloop", "unreadable"):
    _closed_as(_outcome)


@_entered(_of_the_run(_FIRST))
def _its_story_started_again_after_its_closing(w):
    run = w.runs.launch(_AT[0])
    w.start(run, _FIRST)
    w.closing(run, _FIRST)
    w.start(run, _FIRST)


@_entered(_of_the_run(_SECOND))
def _a_closing_of_the_story_before(w):
    run = w.runs.launch(_AT[0])
    w.start(run, _FIRST)
    w.start(run, _SECOND)
    w.closing(run, _FIRST)


@_entered(_of_the_run(_FIRST))
def _a_closing_that_holds_a_reason(w):
    run = w.runs.launch(_AT[0])
    w.start(run, _FIRST)
    w.closing(run, _FIRST, reason="session-gone")


@_entered({})
def _a_closing_of_its_own_after_one_that_holds_a_reason(w):
    run = w.runs.launch(_AT[0])
    w.start(run, _FIRST)
    w.closing(run, _FIRST, reason="session-gone")
    w.closing(run, _FIRST)


@_entered(_of_the_run(_FIRST))
def _a_closing_that_holds_no_outcome(w):
    run = w.runs.launch(_AT[0])
    w.start(run, _FIRST)
    w.closing(run, None)


@_entered(_of_the_run(_FIRST))
def _a_closing_whose_outcome_is_a_list(w):
    run = w.runs.launch(_AT[0])
    w.start(run, _FIRST)
    w.closing(run, [_FIRST])


@_entered(_of_the_run(_FIRST))
def _a_closing_of_another_run(w):
    run = w.runs.launch(_AT[0])
    w.start(run, _FIRST)
    w.closing(w.runs.launch(_AT[1], session=_BESIDE_IT["another"][0], process=_BESIDE_IT["another"][1]), _FIRST)


@_entered(_of_the_run(_FIRST))
def _an_entry_of_another_kind_that_holds_its_outcome(w):
    run = w.runs.launch(_AT[0])
    w.start(run, _FIRST)
    _append(w.tip(), {"entry": "sample-entry", "run_id": run["run_id"], "story_outcome": {"story": _FIRST, "outcome": "advance"}})


@_entered({"another": _SECOND})
def _a_story_of_another_run(w):
    w.runs.launch(_AT[0])
    w.start(w.runs.launch(_AT[1], session=_BESIDE_IT["another"][0], process=_BESIDE_IT["another"][1]), _SECOND)


@_entered(_of_the_run(_FIRST, another=_SECOND))
def _a_story_of_each_of_two_runs(w):
    run = w.runs.launch(_AT[0])
    other = w.runs.launch(_AT[1], session=_BESIDE_IT["another"][0], process=_BESIDE_IT["another"][1])
    w.start(run, _FIRST)
    w.start(other, _SECOND)


@_entered({})
def _closed_in_a_later_segment(w):
    run = w.runs.launch(_AT[0])
    w.start(run, _FIRST)
    w.segment(_NEXT)
    w.closing(run, _FIRST, _NEXT)


@_entered(_of_the_run(_SECOND))
def _another_story_started_in_a_later_segment(w):
    run = w.runs.launch(_AT[0])
    w.start(run, _FIRST)
    w.closing(run, _FIRST)
    w.segment(_NEXT)
    w.start(run, _SECOND, _NEXT)


@_entered({})
def _a_tip_record_of_an_earlier_segment_that_does_not_read(w):
    w.runs.launch(_AT[0])
    _append(w.tip(_EARLIER), {"entry": "segment-open"})
    _spoilt(w.tip(_EARLIER))


@_entered({})
def _files_beside_the_tip_records_that_do_not_read(w):
    w.runs.launch(_AT[0])
    for name in ("rulings.jsonl", "sample.jsonl", f"{_SEGMENT}.jsonl.lock", _NEXT, f"{_NEXT}.json", f"{_NEXT}-sample.jsonl"):
        _append(w.tip().parent / name, {"entry": "sample-entry"})
        _spoilt(w.tip().parent / name)


@_entered(_of_the_run(_UNTOLD), library=False)
def _a_tip_record_that_does_not_read(w):
    run = w.runs.launch(_AT[0])
    w.start(run, _FIRST)
    w.closing(run, _FIRST)
    _spoilt(w.tip())


@_entered(_of_the_run(_UNTOLD), library=False)
def _a_tip_record_of_a_later_segment_that_does_not_read(w):
    run = w.runs.launch(_AT[0])
    w.start(run, _FIRST)
    w.closing(run, _FIRST)
    _append(w.tip(_NEXT), {"entry": "segment-open"})
    _spoilt(w.tip(_NEXT))


@_entered(_of_the_run(_UNTOLD), library=False)
def _a_tip_record_a_newer_release_wrote(w):
    run = w.runs.launch(_AT[0])
    w.start(run, _FIRST)
    w.closing(run, _FIRST)
    w.tip().write_text(w.tip().read_text(encoding="utf-8").replace('"schema":1', '"schema":2', 1), encoding="utf-8")


@_entered(_of_the_run(_UNTOLD), library=False)
def _a_folder_in_the_place_of_a_tip_record(w):
    w.runs.launch(_AT[0])
    w.tip().mkdir(parents=True)


@_entered(_of_the_run(_UNTOLD), library=None)
def _a_file_in_the_place_of_the_tip_folder(w):
    w.runs.launch(_AT[0])
    w.tip().parent.write_text("sample\n", encoding="utf-8")


@_entered(_of_the_run(_UNTOLD), library=False)
def _a_run_record_the_chain_lost_that_names_no_segment(w):
    run = w.runs.launch(_AT[0])
    w.start(run, _FIRST)
    w.runs.chain_file.unlink()
    w.runs.rewrite(run, {name: value for name, value in run.items() if name != "segment"})


@_entered(_of_the_run(_FIRST))
def _an_append_to_the_tip_record_cut_off(w):
    run = w.runs.launch(_AT[0])
    w.start(run, _FIRST)
    with open(w.tip(), "a", encoding="utf-8") as tip:
        tip.write('{"entry":"closing","run_id"')


@_entered({})
def _its_run_ended(w):
    run = w.runs.launch(_AT[0])
    w.start(run, _FIRST)
    w.runs.end(run)


@_entered(_of_the_run(_FIRST, cleared=None))
def _its_run_ended_by_a_launch(w):
    run = w.runs.launch(_AT[0])
    w.start(run, _FIRST)
    w.runs.end(run, "session-gone")


@_entered({})
def _its_run_ended_as_one_whose_record_is_lost(w):
    run = w.runs.launch(_AT[0])
    w.start(run, _FIRST)
    w.runs.end(run, "record-lost")


@_entered({})
def _its_run_ended_by_a_launch_and_then_by_itself(w):
    run = w.runs.launch(_AT[0])
    w.start(run, _FIRST)
    w.runs.end(run, "session-gone")
    w.runs.end(run)


@_entered(_of_the_run(_FIRST))
def _another_run_ended(w):
    w.start(w.runs.launch(_AT[0]), _FIRST)
    w.runs.end(w.runs.launch(_AT[1], session=_BESIDE_IT["another"][0], process=_BESIDE_IT["another"][1]))


@_entered({})
def _an_earlier_run_of_the_session_in_mid_story(w):
    w.start(w.runs.launch(_AT[0]), _FIRST)
    w.runs.launch(_AT[1])


@_entered(_of_the_run(_SECOND))
def _a_later_run_of_the_session_in_mid_story(w):
    earlier = w.runs.launch(_AT[0])
    w.start(earlier, _FIRST)
    w.closing(earlier, _FIRST)
    w.runs.end(earlier)
    w.start(w.runs.launch(_AT[1]), _SECOND)


@_entered(_of_the_run(_FIRST))
def _the_chain_is_missing(w):
    w.start(w.runs.launch(_AT[0]), _FIRST)
    w.runs.chain_file.unlink()


@_entered({})
def _the_run_record_is_lost(w):
    run = w.runs.launch(_AT[0])
    w.start(run, _FIRST)
    w.runs.rewrite(run, None)


@_entered({}, library=False)
def _the_chain_does_not_read(w):
    w.start(w.runs.launch(_AT[0]), _FIRST)
    _spoilt(w.runs.chain_file)


@_entered({}, library=False)
def _a_chain_a_newer_release_wrote(w):
    w.start(w.runs.launch(_AT[0]), _FIRST)
    w.runs.chain_file.write_text(w.runs.chain_file.read_text(encoding="utf-8").replace('"schema":1', '"schema":2'), encoding="utf-8")


@_entered({}, library=False)
def _the_run_records_cannot_be_listed(w):
    run = w.runs.launch(_AT[0])
    w.start(run, _FIRST)
    w.runs.record_file(run).unlink()
    w.runs.record_file(run).parent.rmdir()
    w.runs.record_file(run).parent.write_text("sample\n", encoding="utf-8")


@_entered(_of_the_run("headless"))
def _a_headless_run(w):
    w.runs.launch(_AT[0], mode="headless")


@_entered(_of_the_run("headless"))
def _a_headless_run_that_ended(w):
    w.runs.end(w.runs.launch(_AT[0], mode="headless"))


@_entered(_of_the_run("headless"))
def _a_headless_run_a_launch_ended(w):
    w.runs.end(w.runs.launch(_AT[0], mode="headless"), "session-gone")


@_entered(_of_the_run("headless"))
def _a_headless_run_ended_as_one_whose_record_is_lost(w):
    run = w.runs.launch(_AT[0], mode="headless")
    w.runs.rewrite(run, None)
    w.runs.end(run, "record-lost")


@_entered(_of_the_run("headless"))
def _a_headless_run_in_mid_story(w):
    w.start(w.runs.launch(_AT[0], mode="headless"), _FIRST)


@_entered({})
def _a_headless_run_of_an_earlier_segment(w):
    w.runs.launch(_AT[0], mode="headless", segment=_EARLIER)


@_entered(_of_the_run("headless"))
def _a_headless_run_of_an_earlier_segment_and_one_of_this(w):
    w.runs.launch(_AT[0], mode="headless", segment=_EARLIER)
    w.runs.launch(_AT[1], mode="headless")


@_entered({})
def _a_headless_run_before_a_later_segment(w):
    w.runs.launch(_AT[0], mode="headless")
    w.segment(_NEXT)


@_entered(_of_the_run("headless"))
def _a_headless_run_before_an_attended_one(w):
    w.runs.end(w.runs.launch(_AT[0], mode="headless"))
    w.runs.launch(_AT[1])


@_entered(_of_the_run("headless"))
def _a_headless_run_after_an_attended_one(w):
    w.runs.end(w.runs.launch(_AT[0]))
    w.runs.launch(_AT[1], mode="headless")


@_entered({"another": "headless"})
def _a_headless_run_of_another_session(w):
    w.runs.launch(_AT[0])
    w.runs.launch(_AT[1], session=_BESIDE_IT["another"][0], process=_BESIDE_IT["another"][1], mode="headless")


@_entered(_of_the_run("headless"))
def _a_headless_run_on_record_alone(w):
    w.runs.launch(_AT[0], mode="headless")
    w.runs.chain_file.unlink()


@_entered(_of_the_run("headless"))
def _a_headless_run_in_the_chain_alone(w):
    w.runs.launch(_AT[0], mode="headless", record=False)


@_entered(_of_the_run("headless"))
def _a_headless_run_whose_record_says_attended(w):
    run = w.runs.launch(_AT[0], mode="headless")
    w.runs.rewrite(run, dict(run, mode="attended"))


@_entered(_of_the_run("headless"))
def _a_headless_run_beside_a_run_record_that_does_not_read(w):
    w.runs.rewrite(w.runs.launch(_AT[0]), "sample")
    w.runs.launch(_AT[1], mode="headless")


@_entered(_of_the_run("headless"), library=False)
def _a_headless_run_where_the_chain_does_not_read(w):
    w.runs.launch(_AT[0], mode="headless")
    _spoilt(w.runs.chain_file)


@_entered(_of_the_run("headless"), library=False)
def _a_headless_run_where_the_run_records_cannot_be_listed(w):
    run = w.runs.launch(_AT[0], mode="headless")
    w.runs.record_file(run).unlink()
    w.runs.record_file(run).parent.rmdir()
    w.runs.record_file(run).parent.write_text("sample\n", encoding="utf-8")


def _guards_answer(common_dir: Path, hook_input: dict, process: tuple[int, int] | None) -> str | None:
    """Which rule the guard's reading of these records refuses the writer's call by, for the mid-story rule the story it
    names, or that it cannot tell it; None where it lets the call through."""
    import run_history

    guard = run_history.guard()
    identity = None if process is None else guard.Process(process[0], 1, "claude", process[1])
    reason = guard._attended_step_refusal(str(common_dir), "/sample/python3.11", hook_input, identity)
    if reason is None:
        return None
    [rule] = [name for name, named in _RULES.items() if f"rule {named}:" in reason]
    if rule != "mid-story":
        return rule
    return _UNTOLD if "cannot be told" in reason else re.search(r"61-\d-sample-story", reason)[0]


def _librarys_answer(common_dir: Path, segment: str, hook_input: dict, process: tuple[int, int] | None) -> str | None:
    """The same, from the library's own functions and the launch's, in the order the guard asks in."""
    records = _records()
    import run_launch
    from lib import launch_steps

    identity = None if process is None else records.Process(process[0], 1, "claude", process[1])
    chain = launch_steps.read_log(records.record_path("run-history", common_dir), 1)
    runs = [*records.run_records(common_dir), *chain]
    if run_launch._named_headless(runs, segment, hook_input["session_id"], identity or SimpleNamespace(pid="none", start_time="none")):
        return "headless"
    run = records.run_of(common_dir, hook_input, identity)
    if run is None or records.run_ended(chain, run, hook_input):
        return None
    return records.previous_story(records.run_entries(common_dir, run), "no-story")


@pytest.mark.parametrize("state", list(_STATES))
def test_readings_agree_with_the_library(state, tmp_path, monkeypatch):
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "state"))
    _git_helper()
    written = _Written(tmp_path)
    build, expected, library = _STATES[state]
    build(written)
    segments = sorted(path.name for path in written.path("segment-record", segment_id="any", name="any").parent.parent.iterdir())
    answers = {}
    for name, (session, process) in {**_OF_THE_RUN, **_BESIDE_IT}.items():
        hook_input = {"session_id": session}
        answers[name] = _guards_answer(written.common_dir, hook_input, process)
        if library:
            assert _librarys_answer(written.common_dir, segments[-1], hook_input, process) == answers[name], name
    if library is False:
        session, process = _OF_THE_RUN["its-own"]
        with pytest.raises((ValueError, OSError, KeyError)):
            _librarys_answer(written.common_dir, segments[-1], {"session_id": session}, process)
    assert {name: answer for name, answer in answers.items() if answer is not None} == expected


# What the deny says of each state in which the story cannot be told, its run and the folder of the tip records named.
_DOES_NOT_READ = {
    "a-tip-record-that-does-not-read": "the tip record {tips}/seg-20260101T000000Z.jsonl does not read (line 1 is not a whole entry",
    "a-tip-record-of-a-later-segment-that-does-not-read": "the tip record {tips}/seg-20270101T000000Z.jsonl does not read (line 1 is",
    "a-folder-in-the-place-of-a-tip-record": "the tip record {tips}/seg-20260101T000000Z.jsonl does not read ([Errno 21] Is a directory",
    "a-tip-record-a-newer-release-wrote": (
        "the tip record {tips}/seg-20260101T000000Z.jsonl does not read (a newer UCG release wrote an entry of it). The way out"
    ),
    "a-file-in-the-place-of-the-tip-folder": "the tip records in {tips} cannot be listed ([Errno 20] Not a directory",
    "a-run-record-the-chain-lost-that-names-no-segment": "the run record of {run} names no segment. The way out",
}


@pytest.mark.parametrize("state", list(_DOES_NOT_READ))
def test_deny_says_what_does_not_read(state, tmp_path, monkeypatch):
    import run_history

    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "state"))
    _git_helper()
    written = _Written(tmp_path)
    _STATES[state][0](written)
    session, _ = _OF_THE_RUN["its-own"]
    reason = run_history.guard()._attended_step_refusal(str(written.common_dir), "/sample/python3.11", {"session_id": session}, None)
    said = _DOES_NOT_READ[state].format(tips=written.tip().parent, run="epic-61-20260102T000000Z")
    assert f"has an outcome on record cannot be told: {said}" in reason


@pytest.mark.parametrize("value", ["a0000000000000017", "", " ", 0, 7, False, True, [], {}], ids=repr)
def test_any_agent_id_refuses(value, tmp_path, monkeypatch):
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "state"))
    written = _Written(tmp_path)
    session, process = _BESIDE_IT["another"]
    hook_input = {"session_id": session, "agent_id": value}
    assert _guards_answer(written.common_dir, hook_input, process) == "agent"
    # A key that holds null says what an absent one says, and an agent's type alone names no agent.
    for of_the_session in ({"agent_id": None}, {}, {"agent_type": "general-purpose"}):
        assert _guards_answer(written.common_dir, {"session_id": session, **of_the_session}, process) is None


def test_rules_in_the_vocabulary():
    _records()
    from lib import vocab

    assert {rule: held for rule, held in vocab.RULE_IDS.items() if held == _CLASS} == dict.fromkeys(_RULES.values(), _CLASS)
    kinds = {"agent-decision-write", "headless-decision-write", "mid-story-decision-write"}
    assert {kind for kind, held in vocab.DENY_KINDS.items() if held == _CLASS} == {*kinds, "health-check-file-call"}
