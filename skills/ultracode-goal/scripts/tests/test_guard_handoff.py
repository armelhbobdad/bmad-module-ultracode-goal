#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the handoff slots UCG's guard writes for the kernel calls it lets through.

A kernel script needs the session it runs in, and only a hook's input names
it. So on a repository a segment launch pinned, when the guard lets through a
call, in the kernel start form, of a script that takes a slot, it writes one
record for it under the state root, `runs/handoff/<pid>-<start time>-<command
hash>.json`: the hook input's session id, tool call id and agent id, the
`claude` process CLAUDE_PID names in the guard's own environment, the hash of
the command's words from the script path onward, and the time. The script the
call starts takes that slot (`test_handoff_consume.py`). While a fresh one
nobody took is there, a second call with the same key is refused.

- `test_slot_written_from_hook_input`: the one slot of a call, with each of
  its values, for each script that takes one: an agent's call, but for the
  script that records an operator's decision, whose call by an agent the guard
  refuses (`test_resolve_refusals.py`).
- `test_slot_of_a_call_the_session_made_itself`: its agent id is null.
- `test_slot_key_and_hash`: the slot's name, for a command written bare, in
  quotes, over two lines and sent through the Monitor tool, with the process
  CLAUDE_PID names and not the one that started the guard.
- `test_another_key_gets_its_own_slot`: a call with another argument, and the
  same call from another `claude` process, are let through beside a fresh slot.
- `test_fresh_slot_denied`: the same call again, the slot fresh and still
  there, is refused with a rule id of the kernel-form class, and the slot stays
  as it was: right after the first call, and 90 seconds after it.
- `test_fresh_slot_twin`: a copy of the guard with the fresh-slot test taken
  out writes a second slot over the first, and the check above fails for it,
  where it holds for the copy as it was.
- `test_fresh_slot_says_run_again`: that deny says to run the call again and
  when at the latest, and the call runs once the slot was taken.
- `test_stale_slot_ignored`: a slot written 121 seconds ago, past the bound
  `lib/vocab.py` holds, does not stop the guard, which writes a new one in its
  place, and a kernel script does not take it.
- `test_two_guards_at_once_write_one_slot`: a guard that meets another one at
  work on the slots waits for it, then finds the slot that one wrote.
- `test_a_slot_that_reads_as_none_is_replaced`: a file under the slot's name
  that holds no slot stops no call.
- `test_calls_that_get_no_slot`: a kernel script that takes none, a command
  that runs none, the guard in 8.0.0's command form, a guard whose
  environment names no live `claude` process, a hook input with no session id
  and a slots folder that cannot be made are let through as before, with no
  slot; a call another rule refuses leaves none either. Its case whose id
  starts with `seeded` reads a copy of the guard that writes a file there for
  every command, and reports it.
- `test_a_repository_no_launch_pinned_gets_no_slot`: the guard in the kernel
  start form lets preflight through there and writes nothing under the state
  root's base; its case whose id starts with `seeded` reads that copy.
- `test_each_script_that_takes_a_slot_gets_one`: a copy of the guard that
  counts the three other scripts on its list as kernel scripts writes a slot
  for a call of each.
- `test_preflight_before_a_readable_record_gets_a_slot`: on a pinned repository
  with no readable segment record, where the guard lets through preflight on its
  own start path alone, that call gets its slot too.
- `test_expansion_denied`: a kernel call is refused, and leaves no slot, when one
  of its words from the script's path on holds an expansion as the command
  writes it, outside quotes or in double ones. The same characters in single
  quotes go through, and the script computes the slot's own hash. Its cases
  whose ids start with `seeded` read a copy of the guard that looks for an
  expansion in the words the shell's split leaves, and refuses those too.
- `test_expansion_twin`: a copy of the guard whose exact form refuses no
  expansion lets each such call through, with a slot no script ever takes.
- `test_expansion_deny_names_word`: the deny names each word of the call that
  holds an expansion, and no other word of the command, with the way out: write
  the command's words out in full. Its cases whose ids start with `seeded` read
  a copy of the guard that always names a word, where no word is to be named.

The guard runs as Claude Code starts it, in the kernel start form, with its
hook input on stdin; a process of the test's own stands in for `claude` as the
one CLAUDE_PID names. Every launch runs on the shared launch fixture,
`launch_repository` in `conftest.py`; a mutated copy of the guard is built in a
temporary folder. Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import ast
import fcntl
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_HOOKS = _SCRIPTS / "hooks"
_GUARD = "guard_pretooluse.py"
_PREFLIGHT = "preflight_check.py"
# The script whose call the guard lets through from the session itself alone, and what such a call's input leaves out.
_DECISION_WRITER = "resolve_write.py"
_NO_AGENT = {"agent_id": None, "agent_type": None}
_KERNEL_FLAGS = ("-I", "-S", "-B")
_TIMEOUT = 180
_UTC = "%Y-%m-%dT%H:%M:%SZ"
# A rule id as the guard writes one in a deny reason.
_RULE_ID = re.compile(r"(?<![\w-])G-[a-z]+(?:-[a-z]+)*-[0-9]{2}(?![\w-])")
# The line of the guard a seeded copy adds its own after: the command a Bash call runs, read from its input.
_COMMAND_READ = '    command = tool_input.get("command") or ""\n'
# The guard's test for a fresh slot nobody took, and the twin's, which finds none.
_FRESH_TEST = "            if held is not None:\n"
_NO_FRESH_TEST = "            if False:\n"


def _stand_in():
    if str(_SCRIPTS / "tests") not in sys.path:
        sys.path.insert(0, str(_SCRIPTS / "tests"))
    import stand_in_claude

    return stand_in_claude


def _library(name: str):
    """A module of the kernel's `lib/`, loaded inside a test's body."""
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    return importlib.import_module(f"lib.{name}")


@pytest.fixture
def process():
    """Start a process that stands in for the one CLAUDE_PID names; each one is ended and reaped when the test ends."""
    processes = []

    def start() -> subprocess.Popen:
        processes.append(subprocess.Popen(["/bin/sleep", str(2 * _TIMEOUT)], stdin=subprocess.DEVNULL))
        return processes[-1]

    yield start
    for started in processes:
        started.kill()
        started.wait()


class _Armed:
    """A repository a launch pinned, and UCG's guard as Claude Code starts it there."""

    def __init__(self, fixture):
        done = fixture.run()
        assert done.returncode == 0, done.stderr
        self.repo = fixture.repo
        self.env = {name: value for name, value in fixture.env.items() if name != "CLAUDE_PID"}
        self.start = json.loads(done.stdout)["launch"]["interpreter"]["start_path"]
        self.common = os.path.realpath(fixture.repo / ".git")
        self.folder = _stand_in().slots_folder(fixture.repo)

    def words(self, *args: str, script: Path | None = None) -> list[str]:
        """The words of a call from the script path onward: a story start, or `script`, with `args` at its end."""
        given = ["--project-root", str(self.repo), "--impl-artifacts", "sample-artifacts", "--assert-armed"]
        return [str(script or _SCRIPTS / _PREFLIGHT), *given, *args]

    def command(self, words: list[str]) -> str:
        return shlex.join([self.start, *_KERNEL_FLAGS, *words])

    def argv(self, hooks: Path = _HOOKS, scalar: bool = True) -> list[str]:
        return [self.start, *_KERNEL_FLAGS, str(hooks / _GUARD), *([self.common] if scalar else [])]

    def guard(self, command: str, pid: int | str | None, *, hooks: Path = _HOOKS, scalar: bool = True, **changed):
        """The guard on a Bash call of `command`, with CLAUDE_PID `pid`, the hook input changed by `changed`."""
        return subprocess.run(
            self.argv(hooks, scalar),
            cwd=self.repo,
            env=self.environment(pid),
            input=json.dumps(_stand_in().hook_input(command, self.repo, **changed)),
            capture_output=True,
            text=True,
            timeout=_TIMEOUT,
        )

    def environment(self, pid: int | str | None) -> dict:
        return dict(self.env, **({} if pid is None else {"CLAUDE_PID": str(pid)}))

    def slots(self) -> dict[str, dict]:
        return _stand_in().slots(self.folder)


@pytest.fixture
def armed(launch_repository):
    return _Armed(launch_repository)


def _identity(pid: int) -> tuple[int, int]:
    """The pid and the start time of a live process."""
    entry = _library("ucg_records").process_entry(pid)
    return entry.pid, entry.start_time


def _ago(seconds: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(seconds=seconds)).strftime(_UTC)


def _write_slot(armed: _Armed, name: str, written_at: str, tool_use_id: str = "another-tool-use") -> None:
    """A slot under `name`, as the guard writes one, with its time set."""
    pid, start_time, command_hash = name.removesuffix(".json").split("-")
    armed.folder.mkdir(parents=True, exist_ok=True)
    record = {
        "schema": 1,
        "session_id": "sample-session",
        "tool_use_id": tool_use_id,
        "agent_id": None,
        "pid": int(pid),
        "start_time": int(start_time),
        "command_hash": command_hash,
        "written_at": written_at,
    }
    (armed.folder / name).write_text(json.dumps(record), encoding="utf-8")


def _decision(done: subprocess.CompletedProcess) -> tuple[str | None, str]:
    try:
        output = json.loads(done.stdout)["hookSpecificOutput"]
        return output["permissionDecision"], output["permissionDecisionReason"]
    except (ValueError, KeyError, TypeError):
        return None, ""


def _rule_classes() -> dict[str, str]:
    """The rule-id table of lib/vocab.py, read from its source."""
    for node in ast.parse((_SCRIPTS / "lib" / "vocab.py").read_text(encoding="utf-8")).body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == "RULE_IDS":
            return ast.literal_eval(node.value)
    raise AssertionError("lib/vocab.py holds no RULE_IDS")


def _not_denied(label: str, done: subprocess.CompletedProcess) -> list[str]:
    """What the guard did other than deny with a rule id of the kernel-form class."""
    decision, reason = _decision(done)
    if done.returncode != 2 or decision != "deny":
        return [f"{label}: exit {done.returncode}, decision {decision}: {done.stdout[:300]!r} {done.stderr[-300:]!r}"]
    classes = _rule_classes()
    if not [rule for rule in _RULE_ID.findall(reason) if classes.get(rule) == "kernel-form"]:
        return [f"{label}: the deny names no rule id of the kernel-form class: {reason[:600]!r}"]
    return []


def _not_allowed(label: str, done: subprocess.CompletedProcess) -> list[str]:
    """What the guard did other than let the call through, with nothing on stdout."""
    if done.returncode != 0 or done.stdout.strip():
        return [f"{label}: exit {done.returncode}: {done.stdout[:600]!r} {done.stderr[-300:]!r}"]
    return []


def _hooks_copy(root: Path) -> Path:
    """The hooks folder of a skill root at `root`: a copy of the guard, beside links to the skill's other scripts."""
    scripts = root / "scripts"
    (scripts / "hooks").mkdir(parents=True)
    shutil.copyfile(_HOOKS / _GUARD, scripts / "hooks" / _GUARD)
    os.symlink(_SCRIPTS / "lib", scripts / "lib", target_is_directory=True)
    for script in sorted(_SCRIPTS.glob("*.py")):
        os.symlink(script, scripts / script.name)
    return scripts / "hooks"


def _change_guard(hooks: Path, old: str, new: str) -> None:
    source = (hooks / _GUARD).read_text(encoding="utf-8")
    assert source.count(old) == 1, f"the guard holds {old!r} {source.count(old)} times, not once"
    (hooks / _GUARD).write_text(source.replace(old, new), encoding="utf-8")


# ---------------------------------------------------------------------------
# The slot, and its key
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "script",
    [
        pytest.param(_PREFLIGHT, id="preflight_check"),
        pytest.param("run_launch.py", id="run_launch"),
        pytest.param("remediation_commit.py", id="remediation_commit"),
        pytest.param(_DECISION_WRITER, id="resolve_write"),
    ],
)
def test_slot_written_from_hook_input(script, armed, process):
    stand_in, caller = _stand_in(), _NO_AGENT if script == _DECISION_WRITER else {}
    words = armed.words(script=_SCRIPTS / script)
    pid, start_time = _identity(process().pid)
    before = datetime.now(timezone.utc).replace(microsecond=0)
    done = armed.guard(armed.command(words), pid, **caller)
    after = datetime.now(timezone.utc)
    assert _not_allowed("the call", done) == []
    assert done.stderr == ""
    [(name, slot)] = armed.slots().items()
    assert name == stand_in.slot_name(pid, start_time, words)
    written = datetime.strptime(slot.pop("written_at"), _UTC).replace(tzinfo=timezone.utc)
    assert before <= written <= after
    assert slot == {
        "schema": 1,
        "session_id": stand_in.SESSION_ID,
        "tool_use_id": stand_in.TOOL_USE_ID,
        "agent_id": None if caller else stand_in.AGENT_ID,
        "pid": pid,
        "start_time": start_time,
        "command_hash": stand_in.words_hash(words),
    }


def test_slot_of_a_call_the_session_made_itself(armed, process):
    done = armed.guard(armed.command(armed.words()), process().pid, **_NO_AGENT)
    assert _not_allowed("the call", done) == []
    [slot] = armed.slots().values()
    assert (slot["session_id"], slot["agent_id"]) == (_stand_in().SESSION_ID, None)


# Each spelling of one call: its arguments after the story start's own, and the command that writes the words.
_SPELLINGS = {
    "written-bare": ((), lambda armed, words: armed.command(words)),
    "arguments-in-quotes": (
        ("--run-id", "sample run", "--story", "it's \u9879\u76ee"),
        lambda armed, words: armed.command(words),
    ),
    "over-two-lines": (
        ("--run-id", "sample-run"),
        lambda armed, words: armed.command(words[:-2]) + " \\\n  " + shlex.join(words[-2:]),
    ),
    "double-quoted-and-escaped": (
        ("--run-id", "sample run", "--story", "a b"),
        lambda armed, words: armed.command(words[:-4]) + ' --run-id "sample run" --story a\\ b',
    ),
    "through-the-monitor-tool": ((), lambda armed, words: armed.command(words)),
}


@pytest.mark.parametrize("spelling", list(_SPELLINGS))
def test_slot_key_and_hash(spelling, armed, process):
    args, written = _SPELLINGS[spelling]
    words = armed.words(*args)
    changed = {"tool_name": "Monitor"} if spelling == "through-the-monitor-tool" else {}
    pid, start_time = _identity(process().pid)
    assert pid != os.getpid()  # the guard's own parent is this process
    assert _not_allowed("the call", armed.guard(written(armed, words), pid, **changed)) == []
    assert list(armed.slots()) == [_stand_in().slot_name(pid, start_time, words)]


@pytest.mark.parametrize("case", ["another-argument", "another-claude-process"])
def test_another_key_gets_its_own_slot(case, armed, process):
    stand_in = _stand_in()
    first, second = process().pid, process().pid
    words, others = armed.words(), armed.words("--run-id", "sample-run")
    calls = [(first, words), (first, others)] if case == "another-argument" else [(first, words), (second, words)]
    for pid, given in calls:
        assert _not_allowed(case, armed.guard(armed.command(given), pid)) == []
    assert sorted(armed.slots()) == sorted(stand_in.slot_name(*_identity(pid), given) for pid, given in calls)


# ---------------------------------------------------------------------------
# A fresh slot nobody took
# ---------------------------------------------------------------------------


def _second_call_problems(armed: _Armed, pid: int, hooks: Path, age: int = 0) -> tuple[list[str], list[dict]]:
    """How the guard in `hooks` differs from one that lets a kernel call through, then refuses the same call again
    while the slot of the first, written `age` seconds ago, is there, and leaves that slot as it was; and the slots
    after both calls."""
    command = armed.command(armed.words(script=hooks.parent / _PREFLIGHT))
    problems = _not_allowed("the first call", armed.guard(command, pid, hooks=hooks, tool_use_id="first-tool-use"))
    slots = armed.slots()
    if [slot["tool_use_id"] for slot in slots.values()] != ["first-tool-use"]:
        problems.append(f"the first call left {slots}")
    if age:
        for name in slots:
            _write_slot(armed, name, _ago(age), "first-tool-use")
        slots = armed.slots()
    second = armed.guard(command, pid, hooks=hooks, tool_use_id="second-tool-use")
    problems += _not_denied("the second call", second)
    after = armed.slots()
    if after != slots:
        problems.append(f"the second call left {after}, not {slots}")
    return problems, list(after.values())


@pytest.mark.parametrize("age", [pytest.param(0, id="written-by-the-last-call"), pytest.param(90, id="written-90-seconds-ago")])
def test_fresh_slot_denied(age, armed, process):
    problems, _ = _second_call_problems(armed, process().pid, _HOOKS, age)
    assert problems == []


def test_fresh_slot_twin(armed, process, tmp_path):
    hooks = _hooks_copy(tmp_path / "sample-skill-root")
    problems, _ = _second_call_problems(armed, process().pid, hooks)
    assert problems == []
    _change_guard(hooks, _FRESH_TEST, _NO_FRESH_TEST)
    problems, slots = _second_call_problems(armed, process().pid, hooks)
    # The second call went through and wrote its own slot under the same key.
    assert [problem.split(":")[0] for problem in problems if problem.startswith("the second call:")] == ["the second call"]
    assert "second-tool-use" in [slot["tool_use_id"] for slot in slots]


def test_fresh_slot_says_run_again(armed, process):
    pid = process().pid
    command = armed.command(armed.words())
    assert _not_allowed("the first call", armed.guard(command, pid)) == []
    denied = armed.guard(command, pid)
    assert _not_denied("the second call", denied) == []
    _, reason = _decision(denied)
    assert "run it again" in reason
    # When the slot stops counting at the latest, in seconds from now.
    left = re.search(r"in about (\d+) seconds", reason)
    assert left and _stand_in().FRESH_SECONDS - 60 < int(left[1]) <= _stand_in().FRESH_SECONDS + 1, reason
    # The way out is one: the first call's script took its slot, and the call runs.
    for name in armed.slots():
        (armed.folder / name).unlink()
    assert _not_allowed("the call run again", armed.guard(command, pid)) == []


# ---------------------------------------------------------------------------
# A slot past its time
# ---------------------------------------------------------------------------

# Sets back the time of every slot in the folder given.
_AGED = """\
import json
import sys
from pathlib import Path

for path in Path(sys.argv[1]).iterdir():
    path.write_text(json.dumps(dict(json.loads(path.read_text()), written_at="{written_at}")))
"""


@pytest.mark.parametrize("reader", ["guard", "kernel-script"])
def test_stale_slot_ignored(reader, armed, process, tmp_path):
    words = armed.words()
    command = armed.command(words)
    stale = _ago(_stand_in().FRESH_SECONDS + 1)
    if reader == "guard":
        pid, start_time = _identity(process().pid)
        name = _stand_in().slot_name(pid, start_time, words)
        _write_slot(armed, name, stale)
        assert _not_allowed("the call", armed.guard(command, pid)) == []
        [(found, slot)] = armed.slots().items()
        assert (found, slot["tool_use_id"]) == (name, _stand_in().TOOL_USE_ID)
        assert slot["written_at"] > stale
        assert _library("vocab").HANDOFF_FRESH_SECONDS == _stand_in().FRESH_SECONDS
        return
    seen = _stand_in().session(
        tmp_path, armed.repo, armed.env, command, guard=shlex.join(armed.argv()), edit=_AGED.format(written_at=stale)
    )
    assert seen.guard_exit == 0
    assert list(seen.slots) == [_stand_in().slot_name(seen.pid, seen.start_time, words)]
    printed = json.loads(seen.done.stdout)
    assert (seen.done.returncode, printed["armed"]) == (1, False) and "handoff" not in printed
    assert "found no fresh handoff slot" in printed["reasons"][0]
    assert armed.slots() == seen.slots


# ---------------------------------------------------------------------------
# Two guards on one key, and slots that are none
# ---------------------------------------------------------------------------


def _wait_for_the_lock(waiting: subprocess.Popen, lock: Path) -> None:
    """Return once the process `waiting` holds the file `lock` open, or ended."""
    deadline = time.monotonic() + 60
    if sys.platform != "linux":  # no table of a process's open files to read
        deadline = time.monotonic() + 3
    while waiting.poll() is None and time.monotonic() < deadline:
        try:
            opened = [os.readlink(entry) for entry in Path(f"/proc/{waiting.pid}/fd").iterdir()]
        except OSError:
            opened = []
        if str(lock) in opened:
            return
        time.sleep(0.01)


def test_two_guards_at_once_write_one_slot(armed, process):
    words = armed.words()
    pid, start_time = _identity(process().pid)
    name = _stand_in().slot_name(pid, start_time, words)
    armed.folder.mkdir(parents=True)
    lock = armed.folder.with_name(armed.folder.name + ".lock")
    # This process is the other guard: it holds the lock, and writes its slot before it lets go.
    with open(lock, "w") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        waiting = subprocess.Popen(
            armed.argv(),
            cwd=armed.repo,
            env=armed.environment(pid),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        waiting.stdin.write(json.dumps(_stand_in().hook_input(armed.command(words), armed.repo)))
        waiting.stdin.close()
        waiting.stdin = None
        _wait_for_the_lock(waiting, lock)
        _write_slot(armed, name, _ago(0))
    out, err = waiting.communicate(timeout=_TIMEOUT)
    assert _not_denied("the guard that waited", subprocess.CompletedProcess([], waiting.returncode, out, err)) == []
    assert [slot["tool_use_id"] for slot in armed.slots().values()] == ["another-tool-use"]


_NO_SLOTS = {
    "an-empty-file": "",
    "no-json": "{",
    "no-object": "[]",
    "no-time": '{"schema": 1}',
    "a-time-that-is-none": '{"schema": 1, "written_at": "sample"}',
    "a-time-with-no-zone": '{"schema": 1, "written_at": "2026-12-18T14:02:03"}',
    "a-time-to-come": '{"schema": 1, "written_at": "2999-12-18T14:02:03Z"}',
}


@pytest.mark.parametrize("content", list(_NO_SLOTS))
def test_a_slot_that_reads_as_none_is_replaced(content, armed, process):
    words = armed.words()
    pid, start_time = _identity(process().pid)
    path = armed.folder / _stand_in().slot_name(pid, start_time, words)
    armed.folder.mkdir(parents=True)
    path.write_text(_NO_SLOTS[content], encoding="utf-8")
    assert _not_allowed("the call", armed.guard(armed.command(words), pid)) == []
    assert [slot["tool_use_id"] for slot in armed.slots().values()] == [_stand_in().TOOL_USE_ID]


# ---------------------------------------------------------------------------
# Calls that get no slot
# ---------------------------------------------------------------------------

# What a seeded copy of the guard does with every Bash command: write a file where the slots lie.
_SEEDED_WRITE = """\
    Path(os.environ["SAMPLE_SLOTS"]).mkdir(parents=True, exist_ok=True)
    (Path(os.environ["SAMPLE_SLOTS"]) / "sample.json").write_text("{}", encoding="utf-8")
"""
_SEEDED_SLOT = "seeded-guard-that-writes-a-file-for-every-command"
_NO_SLOT_CASES = (
    "a-kernel-script-that-takes-none",
    "a-command-that-runs-no-kernel-script",
    "the-guard-in-the-8-0-0-form",
    "no-claude-pid",
    "a-claude-pid-that-is-no-number",
    "a-claude-pid-that-is-no-process-id",
    "a-claude-process-that-is-gone",
    "a-hook-input-with-no-session-id",
    "a-hook-input-with-an-empty-session-id",
    "a-hook-input-whose-session-id-is-no-text",
    "a-slots-folder-that-cannot-be-made",
    "a-call-another-rule-refuses",
)


def _left(label: str, folder: Path) -> list[str]:
    """What the guard left where the slots lie."""
    left = sorted(path.name for path in folder.iterdir()) if folder.is_dir() else []
    return [f"{label}: the guard left {left}"] if left else []


@pytest.mark.parametrize("case", [*_NO_SLOT_CASES, _SEEDED_SLOT])
def test_calls_that_get_no_slot(case, armed, process, tmp_path):
    pid: int | str | None = process().pid
    hooks, options = _HOOKS, {}
    command = armed.command(armed.words())
    if case in ("a-kernel-script-that-takes-none", _SEEDED_SLOT):
        command = armed.command([str(_SCRIPTS / "gate_eval.py"), "--help"])
    elif case == "a-command-that-runs-no-kernel-script":
        command = "ls sample-folder"
    elif case == "the-guard-in-the-8-0-0-form":
        options = {"scalar": False}
    elif case == "no-claude-pid":
        pid = None
    elif case == "a-claude-pid-that-is-no-number":
        pid = "sample"
    elif case == "a-claude-pid-that-is-no-process-id":
        pid = 0
    elif case == "a-claude-process-that-is-gone":
        ended = subprocess.Popen([sys.executable, "-c", ""])
        ended.wait()
        pid = ended.pid
    elif case == "a-hook-input-with-no-session-id":
        options = {"session_id": None}
    elif case == "a-hook-input-with-an-empty-session-id":
        options = {"session_id": ""}
    elif case == "a-hook-input-whose-session-id-is-no-text":
        options = {"session_id": 7}
    elif case == "a-slots-folder-that-cannot-be-made":
        armed.folder.parent.parent.mkdir(parents=True, exist_ok=True)
        armed.folder.parent.write_text("a file where a folder goes", encoding="utf-8")
    elif case == "a-call-another-rule-refuses":  # the script started in another form than the kernel's
        command = shlex.join(["uv", "run", *armed.words()])
    if case == _SEEDED_SLOT:
        hooks = _hooks_copy(tmp_path / "sample-skill-root")
        _change_guard(hooks, _COMMAND_READ, _COMMAND_READ + _SEEDED_WRITE)
        command = armed.command([str(hooks.parent / "gate_eval.py"), "--help"])
        armed.env["SAMPLE_SLOTS"] = str(armed.folder)
    answered = _not_denied if case == "a-call-another-rule-refuses" else _not_allowed
    problems = [*answered(case, armed.guard(command, pid, hooks=hooks, **options)), *_left(case, armed.folder)]
    assert problems == ([f"{case}: the guard left ['sample.json']"] if case == _SEEDED_SLOT else [])


@pytest.mark.parametrize("case", ["no-pin-witness", _SEEDED_SLOT])
def test_a_repository_no_launch_pinned_gets_no_slot(case, launch_repository, process, tmp_path):
    fixture = launch_repository
    common = os.path.realpath(fixture.repo / ".git")
    hooks, seeded = _HOOKS, case != "no-pin-witness"
    if seeded:
        hooks = _hooks_copy(tmp_path / "sample-skill-root")
        _change_guard(hooks, _COMMAND_READ, _COMMAND_READ + _SEEDED_WRITE)
    start = str(fixture.python / fixture.minor)
    words = [str(hooks.parent / _PREFLIGHT), "--project-root", str(fixture.repo), "--impl-artifacts", "sample", "--assert-armed"]
    before = sorted(str(path) for path in fixture.state_base.rglob("*"))
    done = subprocess.run(
        [start, *_KERNEL_FLAGS, str(hooks / _GUARD), common],
        cwd=fixture.repo,
        env=dict(fixture.env, CLAUDE_PID=str(process().pid), SAMPLE_SLOTS=str(fixture.state_base / "runs" / "handoff")),
        input=json.dumps(_stand_in().hook_input(shlex.join([start, *_KERNEL_FLAGS, *words]), fixture.repo)),
        capture_output=True,
        text=True,
        timeout=_TIMEOUT,
    )
    assert _not_allowed(case, done) == []
    written = [path for path in sorted(str(path) for path in fixture.state_base.rglob("*")) if path not in before]
    assert bool(written) == seeded, written


# ---------------------------------------------------------------------------
# The scripts that take one, and the two start paths
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("script", ["run_launch.py", _DECISION_WRITER, "remediation_commit.py"])
def test_each_script_that_takes_a_slot_gets_one(script, armed, process, tmp_path):
    hooks = _hooks_copy(tmp_path / "sample-skill-root")
    # The guard counts as a kernel script what the skill ships: this copy counts the sample script among them.
    _change_guard(hooks, '    "red_ids.py",\n', f'    "red_ids.py",\n    "{script}",\n')
    words = [str(hooks.parent / script), "--sample-option"]
    pid, start_time = _identity(process().pid)
    caller = _NO_AGENT if script == _DECISION_WRITER else {}
    assert _not_allowed(script, armed.guard(armed.command(words), pid, hooks=hooks, **caller)) == []
    assert list(armed.slots()) == [_stand_in().slot_name(pid, start_time, words)]


def test_preflight_before_a_readable_record_gets_a_slot(armed, process):
    shutil.rmtree(armed.folder.parents[1] / "segments")
    words = armed.words()
    pid, start_time = _identity(process().pid)
    assert _not_allowed("preflight", armed.guard(armed.command(words), pid)) == []
    assert list(armed.slots()) == [_stand_in().slot_name(pid, start_time, words)]


# ---------------------------------------------------------------------------
# A word that holds an expansion
# ---------------------------------------------------------------------------

# Each expansion, as a command writes the word that holds it. No two come to the same words once their quotes are off,
# so no call meets the slot of another.
_EXPANSIONS = {
    "an-unquoted-variable": "$SAMPLE_VALUE",
    "a-double-quoted-variable": '"$SAMPLE_QUOTED"',
    "a-command-substitution": '"$(printf quoted)"',
    "a-command-substitution-outside-quotes": "$(printf sample)",
    "a-backquote-substitution": "`printf sample`",
    "a-double-quoted-backquote-substitution": '"`printf quoted`"',
    "an-unquoted-tilde": "~/sample",
    "an-unquoted-star": "sample*",
    "an-unquoted-question-mark": "sampl?",
    "an-unquoted-bracket": "sample[12]",
    "an-unquoted-brace": "{sample,other}",
}
# A star alone may also stand for a hook script's path, so the guard's rule on those scripts refuses the call first.
_STAR_ALONE = "an-unquoted-star-alone"
# The script's path with an expansion in it, given the path in full.
_EXPANDED_PATHS = {
    "a-variable-in-the-script-path": lambda script: f'"$SAMPLE_ROOT"/{script.name}',
    "a-star-in-the-script-path": lambda script: f"{script.parent}/preflight_chec*.py",
}
# An option and a value the shell expands nothing of once it stands in single quotes.
_LITERALS = {
    "a-single-quoted-dollar-and-backquote": ("--run-id", "$SAMPLE_VALUE `printf sample`"),
    "a-single-quoted-json-object": (
        "--workflow-values",
        '{"protected_branches": ["main", "sample/*"], "epic_branch_prefix": "ultracode/epic-"}',
    ),
}
# The guard's test for the exact form, and a seeded copy's, which also looks for an expansion in the words the shell's
# split leaves, where no quote tells plain text from an expansion.
_EXACT_TEST = "    if _exact_kernel_call(command, start):\n        return\n"
_SPLIT_WORDS_TEST = (
    '    if _exact_kernel_call(command, start) and not re.search(r"[$`~*?\\[{]", " ".join(_exact_words(command)[4:])):\n'
    "        return\n"
)
_SEEDED_SPLIT = "seeded-guard-that-judges-the-split-words-of-"
# The exact form's refusal of an expansion, outside quotes and in double ones, and the twin's reading without it.
_NO_EXPANSION_REFUSAL = (
    (
        r'''_EXACT_WORD = re.compile(r"""(?:[A-Za-z0-9_@%+=:,./''',
        r'''_EXACT_WORD = re.compile(r"""(?:\$\([^()]*\)|[$`~*?\[\]{}A-Za-z0-9_@%+=:,./''',
    ),
    (r'''"[^"$`\\\n\r]*"''', r'''"[^"\\\n\r]*"'''),
)


def _written(armed: _Armed, *last: str, script: Path | None = None, path: str | None = None) -> str:
    """A call in the kernel start form, `last` at its end as the command writes it, with `path` for the script's."""
    words = armed.words(script=script)
    return " ".join([shlex.join([armed.start, *_KERNEL_FLAGS]), path or shlex.quote(words[0]), shlex.join(words[1:]), *last])


def _expansion_problems(case: str, armed: _Armed, pid: int, hooks: Path = _HOOKS) -> list[str]:
    """How the guard in `hooks` differs from one that refuses the case's call and leaves no slot for it."""
    script = hooks.parent / _PREFLIGHT
    if case in _EXPANSIONS or case == _STAR_ALONE:
        command = _written(armed, "--run-id", _EXPANSIONS.get(case, "*"), script=script)
    else:
        command = _written(armed, path=_EXPANDED_PATHS[case](script))
    before = set(armed.slots())
    problems = _not_denied(case, armed.guard(command, pid, hooks=hooks))
    left = sorted(set(armed.slots()) - before)
    return problems + ([f"{case}: the guard left {left}"] if left else [])


def _literal_problems(case: str, armed: _Armed, folder: Path, hooks: Path = _HOOKS) -> list[str]:
    """How the case's call, one tool call of a stand-in session, differs from one the guard in `hooks` lets through and
    whose script takes the slot the guard wrote, by the hash it computes of its own command line."""
    words = armed.words(*_LITERALS[case], script=hooks.parent / _PREFLIGHT)
    command = armed.command(words)
    assert command.endswith(f" '{_LITERALS[case][1]}'"), command
    seen = _stand_in().session(folder, armed.repo, armed.env, command, guard=shlex.join(armed.argv(hooks)))
    problems = _not_allowed(case, subprocess.CompletedProcess([], seen.guard_exit, seen.guard_output, ""))
    expected = [_stand_in().slot_name(seen.pid, seen.start_time, words)]
    if list(seen.slots) != expected:
        problems.append(f"{case}: the guard left {list(seen.slots)}, not {expected}")
    if armed.slots():
        problems.append(f"{case}: the script took no slot: {seen.done.stderr[-600:]!r}")
    return problems


@pytest.mark.parametrize(
    "case",
    [*_EXPANSIONS, _STAR_ALONE, *_EXPANDED_PATHS, *_LITERALS, *(_SEEDED_SPLIT + case for case in _LITERALS)],
)
def test_expansion_denied(case, armed, process, tmp_path):
    if case in _LITERALS:
        assert _literal_problems(case, armed, tmp_path) == []
        return
    if not case.startswith("seeded"):
        assert _expansion_problems(case, armed, process().pid) == []
        return
    literal = case.removeprefix(_SEEDED_SPLIT)
    hooks = _hooks_copy(tmp_path / "sample-skill-root")
    assert _literal_problems(literal, armed, tmp_path, hooks) == []
    _change_guard(hooks, _EXACT_TEST, _SPLIT_WORDS_TEST)
    problems = _literal_problems(literal, armed, tmp_path, hooks)
    # The copy refuses the call by the rule itself, not because it fails.
    assert problems and problems[0].startswith(f"{literal}: exit 2: "), problems
    assert [_rule_classes().get(rule) for rule in _RULE_ID.findall(problems[0])] == ["kernel-form"], problems


def test_expansion_twin(armed, process, tmp_path):
    hooks, pid = _hooks_copy(tmp_path / "sample-skill-root"), process().pid
    assert [problem for case in _EXPANSIONS for problem in _expansion_problems(case, armed, pid, hooks)] == []
    for old, new in _NO_EXPANSION_REFUSAL:
        _change_guard(hooks, old, new)
    problems = {case: _expansion_problems(case, armed, pid, hooks) for case in _EXPANSIONS}
    # Each call went through, and left a slot whose hash rests on text the shell replaces.
    for case, found in problems.items():
        starts = [f"{case}: exit 0, decision None: ", f"{case}: the guard left ["]
        assert [problem[: len(start)] for problem, start in zip(found, starts)] == starts, (case, found)


# Each call beside those above, in the kernel start form or not: the command, given the script's accepted command and
# its path, and the words its deny names, in order. No word holds the script's path: the deny cuts a long word, and how
# long that path is hangs on the folder of the checkout.
_NAMED_WORDS = {
    "two-words-beside-plain-text": (
        lambda accepted, script: (
            rf"""{accepted} --story '$SAMPLE' --run-id $SAMPLE_A "sample*~" \* --profile "${{SAMPLE_B}}" $SAMPLE_A"""
        ),
        ["$SAMPLE_A", '"${SAMPLE_B}"'],
    ),
    "a-substitution-that-holds-blanks-and-quotes": (
        lambda accepted, script: f"""{accepted} --run-id "$(printf '%s' "sample text")" --story sample""",
        ['''"$(printf '%s' "sample text")"'''],
    ),
    "a-parameter-whose-default-holds-a-blank": (
        lambda accepted, script: f"{accepted} --run-id ${{SAMPLE:-sample text}} --story sample",
        ["${SAMPLE:-sample text}"],
    ),
    "a-backslash-in-single-quotes": (lambda accepted, script: rf"{accepted} --run-id 'sample\'$SAMPLE", [r"'sample\'$SAMPLE"]),
    "an-ansi-c-quote": (lambda accepted, script: f"{accepted} --run-id $'sample text'", ["$'sample text'"]),
    "an-escaped-dollar": (lambda accepted, script: rf"{accepted} --run-id \$SAMPLE", [r"\$SAMPLE"]),
    "an-escaped-backquote-in-double-quotes": (lambda accepted, script: rf'{accepted} --run-id "\`sample"', [r'"\`sample"']),
    "a-word-over-two-lines": (lambda accepted, script: f'{accepted} --run-id "$SAMPLE\\\n_VALUE"', ['"$SAMPLE_VALUE"']),
    "a-json-object-outside-quotes": (
        lambda accepted, script: f'{accepted} --workflow-values {{"protected_branches":["main"]}}',
        ['{"protected_branches":["main"]}'],
    ),
    "a-star-after-quoted-text": (lambda accepted, script: f"{accepted} --run-id 'sample text'*", ["'sample text'*"]),
    "the-script-path": (
        lambda accepted, script: f'{accepted.removesuffix(str(script))}"$SAMPLE_ROOT"/{script.name} --story sample',
        [f'"$SAMPLE_ROOT"/{_PREFLIGHT}'],
    ),
    "a-script-name-split-by-quotes": (
        lambda accepted, script: f"{accepted.removesuffix(script.name)}pre'flight'_\"check\".py --story $SAMPLE",
        ["$SAMPLE"],
    ),
    "another-form-and-an-expansion": (
        lambda accepted, script: f'uv run {script} --project-root "$PWD" --story sample',
        ['"$PWD"'],
    ),
    # Only the words from the script's path on are the call's: not the folder another command enters, a file the output
    # goes to, the next command's words or a comment's.
    "an-expansion-on-each-side-of-the-call": (
        lambda accepted, script: (
            f'cd "$SAMPLE_A" && {accepted} --run-id "$SAMPLE_B" 2>&1 > "$SAMPLE_C" --story ~ | tee "$SAMPLE_D" # $SAMPLE_E'
        ),
        ['"$SAMPLE_B"', "~"],
    ),
    "an-expansion-ahead-of-the-script": (
        lambda accepted, script: f"SAMPLE=\"$SAMPLE_A\" python3 -W '*' -X \"$SAMPLE_B\" {script} --story $SAMPLE_C",
        ["$SAMPLE_C"],
    ),
    "a-word-past-a-process-substitution": (
        lambda accepted, script: f"{accepted} --run-id <(printf sample) --story $SAMPLE",
        ["$SAMPLE"],
    ),
    "a-loop-over-a-variable": (
        lambda accepted, script: f'for sample in "$SAMPLE_A"; do python3 {script} --story "$sample"; done',
        ['"$sample"'],
    ),
    "a-payload-in-double-quotes": (
        lambda accepted, script: f'bash -c "python3 {script.name} --story $SAMPLE"',
        [f'"python3 {_PREFLIGHT} --story $SAMPLE"'],
    ),
    "two-calls-in-one-command": (
        lambda accepted, script: f"{accepted} --story $SAMPLE_A; {accepted} --story $SAMPLE_B",
        ["$SAMPLE_A", "$SAMPLE_B"],
    ),
    "a-call-in-a-substitution": (
        lambda accepted, script: f'sample="$(python3 {script} --story "$SAMPLE_A")" && printf "$SAMPLE_B"',
        ['"$SAMPLE_A"'],
    ),
    "a-call-in-backquotes": (lambda accepted, script: f"sample=`python3 {script} --story $SAMPLE`", ["$SAMPLE"]),
    "a-call-in-a-word-of-another": (
        lambda accepted, script: f"{accepted} --story $(uv run $(printf sample) {script.name} --run-id ~)",
        [f"$(uv run $(printf sample) {_PREFLIGHT} --run-id ~)", "~"],
    ),
    "a-call-three-substitutions-down": (
        lambda accepted, script: f"{'printf $(' * 3}python3 {script} --story ~{')' * 3}",
        ["~"],
    ),
    "a-call-in-a-group": (lambda accepted, script: f"(cd sample; {script.name} --story $SAMPLE)", ["$SAMPLE"]),
    "a-call-past-a-comment-and-a-heredoc": (
        lambda accepted, script: (
            f"# {script} $SAMPLE_A\npython3 {script} --story $SAMPLE_B << 'EOF' --run-id $SAMPLE_C\n"
            f"python3 {script} $SAMPLE_D\nEOF\npython3 {script} <<< $SAMPLE_E --story $SAMPLE_F # $SAMPLE_G"
        ),
        ["$SAMPLE_B", "$SAMPLE_C", "$SAMPLE_F"],
    ),
    "a-call-past-an-indented-heredoc": (
        lambda accepted, script: (
            f"python3 {script} <<- EOF\n\tpython3 {script} $SAMPLE_A\n\tEOF\npython3 {script} --story $SAMPLE_B"
        ),
        ["$SAMPLE_B"],
    ),
    # Text the reading gives up on, read by its plain quotes from there on.
    "a-quote-nothing-closes": (
        lambda accepted, script: f"{accepted} --run-id $SAMPLE_A --story 'sample $SAMPLE_B",
        ["$SAMPLE_A"],
    ),
    "a-word-past-text-that-cannot-be-read": (
        lambda accepted, script: f"{accepted} --run-id $((printf a); (printf b)) --story $SAMPLE",
        ["$((printf", "$SAMPLE"],
    ),
    # A word of 160 characters is shown whole, a longer one by 160 of them, with at most 80 ahead of its expansion.
    "words-of-160-characters-and-of-more": (
        lambda accepted, script: (
            f'{accepted} --run-id "{"a" * 151}$SAMPLE" --story "$SAMPLE{"b" * 152}" '
            f"--profile {'c' * 200}~{'d' * 200} --sample {'e' * 81}*{'f' * 79}"
        ),
        [
            f'"{"a" * 151}$SAMPLE"',
            f'"$SAMPLE{"b" * 152}...',
            f"...{'c' * 80}~{'d' * 79}...",
            f"...{'e' * 80}*{'f' * 79}",
        ],
    ),
    # Nothing to name: no word of the call holds an expansion, whatever stands beside it.
    "none-in-another-form": (lambda accepted, script: rf"""uv run {script} --run-id '$SAMPLE' "a's*b" \~""", []),
    "none-beside-one-in-another-command": (
        lambda accepted, script: f"python3 sample.py $SAMPLE_A; {accepted} --story sample; python3 sample.py $SAMPLE_B",
        [],
    ),
    "none-beside-one-on-the-next-line": (
        lambda accepted, script: f"{accepted} --story sample\npython3 sample.py $SAMPLE",
        [],
    ),
    # The reading goes three substitutions down.
    "none-in-a-call-four-substitutions-down": (
        lambda accepted, script: f"{'printf $(' * 4}python3 {script} --story ~{')' * 4}",
        [],
    ),
    "none-beside-an-output-file-a-variable-names": (lambda accepted, script: f'{accepted} --story sample > "$SAMPLE"', []),
    "none-in-a-message-that-names-the-script": (
        lambda accepted, script: (
            f"uv run sample.py && git commit -m \"$(cat <<'EOF'\nfix(sample): {script.name} reads $SAMPLE once\nEOF\n)\""
        ),
        [],
    ),
}
_EVERY_SCRIPT = "every-kernel-script"
_NO_RECORD = "no-readable-segment-record"
_A_DIGIT_PAIR_TOO = "a-digit-after-a-character-past-ascii-too"
_NESTED_TOO_DEEP = "a-word-past-text-nested-too-deep"
# A copy of the guard whose deny always says that a word holds an expansion: each case that names none reports it.
_SEEDED_NAMING = "seeded-guard-that-always-names-a-word-in-"
_DENY_TEXT = '"statement or substitution). "'
_ALWAYS_NAMED = '"statement or substitution). The command holds an expansion in the word `sample`. "'
_INSTALL_TIME = {"merge_config.py", "merge_customization.py", "merge_help_csv.py"}


def _names(words: list[str]) -> str:
    """What a deny says of the words that hold an expansion, `words`, and of the way out."""
    shown = ", ".join(f"`{word}`" for word in words)
    return (
        f"The command holds an expansion in the word{'s' if len(words) > 1 else ''} {shown}. The shell may put other "
        "text in place of one before the script starts, so the guard lets through no kernel call that holds a `$` or a "
        "backquote outside single quotes, or a `~`, `*`, `?`, `[` or `{` outside quotes. The way out of an expansion: "
        "write the command's words out in full, each as the text the script is to get, in single quotes where that text "
        "holds such a character. "
    )


def _naming_problems(label: str, done: subprocess.CompletedProcess, words: list[str], accepted: str) -> list[str]:
    """How the guard's answer differs from a kernel-form deny that names `words`, and no other word, as holding an
    expansion, with the way out, beside the command `accepted`."""
    problems = _not_denied(label, done)
    _, reason = _decision(done)
    if reason.count("holds an expansion") != bool(words) or (words and _names(words) not in reason):
        problems.append(f"{label}: the deny does not name {words} alone: {reason!r}")
    if f"`{accepted}`" not in reason:
        problems.append(f"{label}: the deny does not print {accepted!r}: {reason!r}")
    return problems


@pytest.mark.parametrize(
    "case",
    [
        *_EXPANSIONS,
        *_NAMED_WORDS,
        *(_SEEDED_NAMING + case for case, (_, words) in _NAMED_WORDS.items() if not words),
        _NESTED_TOO_DEEP,
        _A_DIGIT_PAIR_TOO,
        _NO_RECORD,
        _EVERY_SCRIPT,
    ],
)
def test_expansion_deny_names_word(case, armed, process, tmp_path):
    pid, script = process().pid, _SCRIPTS / _PREFLIGHT
    accepted = armed.command([str(script)])
    if case.startswith("seeded"):
        hooks = _hooks_copy(tmp_path / "sample-skill-root")
        script = hooks.parent / _PREFLIGHT
        accepted = armed.command([str(script)])
        command = _NAMED_WORDS[case.removeprefix(_SEEDED_NAMING)][0](accepted, script)
        assert _naming_problems(case, armed.guard(command, pid, hooks=hooks), [], accepted) == []
        _change_guard(hooks, _DENY_TEXT, _ALWAYS_NAMED)
        problems = _naming_problems(case, armed.guard(command, pid, hooks=hooks), [], accepted)
        assert [problem.split(": ")[1] for problem in problems] == ["the deny does not name [] alone"], problems
    elif case in _EXPANSIONS:
        word = _EXPANSIONS[case]
        assert _naming_problems(case, armed.guard(_written(armed, "--run-id", word), pid), [word], accepted) == []
        # The way out holds: the same call with the text the shell would give, and with the word as plain text.
        for written in ("sample", f"'{word}'"):
            assert _not_allowed(written, armed.guard(_written(armed, "--run-id", written), pid)) == []
    elif case in _NAMED_WORDS:
        command, words = _NAMED_WORDS[case]
        assert _naming_problems(case, armed.guard(command(accepted, script), pid), words, accepted) == []
    elif case == _NESTED_TOO_DEEP:
        # Read by the one function: what the guard reads ahead of it takes minutes on text nested this deep.
        spec = importlib.util.spec_from_file_location("guard_that_names_expansions", _HOOKS / _GUARD)
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        command = f"{accepted} --run-id {'$(' * 400}{')' * 400} --story $SAMPLE"
        assert guard._expansion_text(command) == _names(["$(" * 80 + "...", "$SAMPLE"])
    elif case == _A_DIGIT_PAIR_TOO:
        done = armed.guard(_written(armed, "--run-id", "\u9879\u76ee2", "--story", "$SAMPLE"), pid)
        assert _naming_problems(case, done, ["$SAMPLE"], accepted) == []
        assert "written `\u9879\u76ee''2`" in _decision(done)[1]
    elif case == _NO_RECORD:
        shutil.rmtree(armed.folder.parents[1] / "segments")
        for name in (_PREFLIGHT, "gate_eval.py"):
            # The one call let through without a record is preflight's, so each deny prints that one.
            command = f"{armed.command([str(_SCRIPTS / name)])} --sample $SAMPLE"
            assert _naming_problems(name, armed.guard(command, pid), ["$SAMPLE"], accepted) == []
    else:
        # Every script at the top of the scripts folder but the three the installer runs.
        scripts = sorted({path.name for path in _SCRIPTS.glob("*.py")} - _INSTALL_TIME)
        assert "rearm.py" in scripts and len(scripts) > 20
        problems = []
        for name in scripts:
            own = armed.command([str(_SCRIPTS / name)])
            # rearm.py is the operator's, in a terminal: its deny prints that command in place of an accepted one.
            shown = f"uv run --no-config {shlex.quote(str(_SCRIPTS.parent))}/scripts/rearm.py" if name == "rearm.py" else own
            problems += _naming_problems(name, armed.guard(f"{own} --sample $SAMPLE", pid), ["$SAMPLE"], shown)
        assert problems == []
