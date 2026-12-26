#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for how a kernel script takes the handoff slot UCG's guard wrote for its call.

On a repository a segment launch pinned, a kernel script that needs the
session it runs in reads it from the slot the guard wrote for its own call
(`test_guard_handoff.py`): it finds its `claude` process above it in the
process table, hashes its own command line from the script path onward, takes
the fresh slot of that process and hash, and removes it. With none it refuses,
exit 1, and writes nothing. `preflight_check.py --assert-armed`, the story
start, is the script that takes one here; its other modes take one where there
is one.

- `test_consumes_slot_ignores_env`: in a stand-in session, the armed guard
  reads the call and the script the call starts takes the very slot the guard
  wrote from that hook input, while CLAUDE_CODE_SESSION_ID names another
  session: for a plain call, for one whose script path and one argument hold a
  space, written as `shlex.quote` writes them, and for one written over two
  lines, with a backslash before the newline. A call that passes a session id
  as an argument is refused, exit 2, and takes nothing.
- `test_no_slot_refused`: a call the guard never saw exits 1 and changes no file
  of the repository or under the state root: a story start, which prints its
  manifest, not armed, with the refusal as the first reason, and, each printing
  nothing on stdout, `remediation_commit.py` with a tracked change to commit and
  `resolve_write.py` with an answer to read.
- `test_no_slot_manifest`: that manifest of a story start, with sound hooks and
  with hooks in the command form of a release that pinned nothing: the checks
  as they read, and their reasons after the refusal. No start is recorded.
- `test_the_same_call_twice`: an ordinary call and a `--rollup` call take their
  slot too, so the guard lets the same call through again right after it, and
  both go on where there is none.
- `test_no_slot_twin`: a copy of the kernel with the no-slot test taken out
  goes on with an empty session id, and the check above fails for it, where it
  holds for the copy as it was.
- `test_no_slot_message`: the refusal names the key it looked for, and gives
  both ways out, run the command again, then a new Claude Code session at the
  root of a checkout UCG armed, and the cause of a call sent through the
  `PowerShell` tool, which UCG's guard does not read outside a run, with its way
  out, the `Bash` tool. It also names three causes it can tell: a walk that ends
  at process 1, whose call was typed in a terminal or a pipeline or ran inside a
  sandbox, a slots folder the guard cannot write, and a repository no launch
  pinned.
- `test_slot_near_the_end_of_its_time`: a script takes a slot written 90 seconds
  before it looks.
- `test_another_calls_slot_is_left`: the slot of another command, of another
  `claude` process and one that holds no session id are not taken.
- `test_one_slot_is_taken_once`: a script that read a fresh slot another one
  removed meanwhile refuses.
- `test_no_claude_process_above`: a call with no `claude` process above it is
  refused, and the refusal names the processes it walked.
- `test_an_unpinned_repository_needs_no_slot`: with no pin, a story start reads
  as it always has, takes nothing and names no session. Its case whose id
  starts with `seeded` reads a copy of preflight that refuses every story
  start, and the same check reports it.

A process named `claude` that the test starts stands in for Claude Code
(`stand_in_claude.py`). Every launch runs on the shared launch fixture,
`launch_repository` in `conftest.py`; a mutated copy of the kernel is built in
a temporary folder. Every name, key and value is invented.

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
_PREFLIGHT = "preflight_check.py"
_KERNEL_FLAGS = ("-I", "-S", "-B")
_EPIC_BRANCH = "ultracode/epic-61"
_TIMEOUT = 180
# The consumer's test for a call with no slot to take, and the twin's, which finds one always.
_NO_SLOT_TEST = "    if not session_id:\n"
_ALWAYS_A_SLOT = "    if False:\n"
# The one message every kernel script prints that refuses without a slot: its ways out.
_RUN_AGAIN = (
    "run the command again, and if it refuses again, start a new Claude Code session at the root of a checkout UCG "
    "armed and run it there"
)


def _tests_on_path() -> None:
    if str(_SCRIPTS / "tests") not in sys.path:
        sys.path.insert(0, str(_SCRIPTS / "tests"))


def _stand_in():
    _tests_on_path()
    import stand_in_claude

    return stand_in_claude


def _git_helper():
    _tests_on_path()
    import ucg_git

    return ucg_git


def _library():
    """The record resolver, loaded inside a test's body."""
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    return importlib.import_module("lib.ucg_records")


def _copy_of_scripts(root: Path) -> Path:
    copy = root / "scripts"
    shutil.copytree(_SCRIPTS, copy, ignore=shutil.ignore_patterns("__pycache__", "tests"))
    return copy


class _Pinned:
    """A repository a launch pinned from the scripts folder `scripts`, on the Epic branch, so a story start reads
    armed there."""

    def __init__(self, fixture, scripts: Path = _SCRIPTS, script: str = _PREFLIGHT):
        done = fixture.run(script=scripts / _PREFLIGHT)
        assert done.returncode == 0, done.stderr
        _git_helper().git(fixture.repo, "checkout", "-q", "-b", _EPIC_BRANCH)
        self.repo = fixture.repo
        self.script = scripts / script
        self.start = json.loads(done.stdout)["launch"]["interpreter"]["start_path"]
        self.folder = _stand_in().slots_folder(fixture.repo)
        # The variable a kernel script never reads, naming another session.
        self.env = dict(fixture.env, CLAUDE_CODE_SESSION_ID="another-session")
        settings = json.loads((fixture.repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
        self.hook = settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"]

    def words(self, *args: str) -> list[str]:
        """The words of a story start, or of the call of another script, from the script path onward, with `args` at
        its end."""
        if self.script.name != _PREFLIGHT:
            return [str(self.script), *args]
        artifacts = "{project-root}/_bmad-output/implementation-artifacts"
        return [str(self.script), "--project-root", str(self.repo), "--impl-artifacts", artifacts, "--assert-armed", *args]

    def command(self, words: list[str]) -> str:
        return shlex.join([self.start, *_KERNEL_FLAGS, *words])

    def files(self) -> dict[str, bytes]:
        """Every file and folder of the repository and under the state root, with what each file holds."""
        roots = (self.repo, self.folder.parents[1])
        paths = [path for root in roots for path in [root, *sorted(root.rglob("*"))]]
        return {str(path): path.read_bytes() if path.is_file() else b"" for path in paths}


# ---------------------------------------------------------------------------
# The slot the guard wrote is the one the script takes
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "case",
    ["a-plain-call", "script-path-and-argument-with-a-space", "over-two-lines", "session-id-as-an-argument"],
)
def test_consumes_slot_ignores_env(case, launch_repository, tmp_path):
    stand_in = _stand_in()
    scripts = _copy_of_scripts(tmp_path / "sample skill root") if case.startswith("script-path") else _SCRIPTS
    pinned = _Pinned(launch_repository, scripts)
    args = {
        "script-path-and-argument-with-a-space": ("--trace-output", "sample trace folder"),
        "over-two-lines": ("--run-id", "sample-run"),
        "session-id-as-an-argument": ("--session-id", "another-session"),
    }.get(case, ())
    words = pinned.words(*args)
    command = pinned.command(words)
    if case == "over-two-lines":
        command = pinned.command(words[:-2]) + " \\\n  " + shlex.join(words[-2:])
    assert (" 'sample trace folder'" in command) == case.startswith("script-path"), command
    seen = stand_in.session(tmp_path, pinned.repo, pinned.env, command, guard=pinned.hook)
    assert (seen.guard_exit, seen.guard_output) == (0, "")
    # One slot stood there when the script started: the guard's, under the key of the stand-in and this call.
    name = stand_in.slot_name(seen.pid, seen.start_time, words)
    assert list(seen.slots) == [name]
    if case == "session-id-as-an-argument":
        assert (seen.done.returncode, seen.done.stdout) == (2, "")
        assert "--session-id" in seen.done.stderr
        assert stand_in.slots(pinned.folder) == seen.slots
        return
    assert seen.done.returncode == 0, (seen.done.stdout, seen.done.stderr)
    assert json.loads(seen.done.stdout)["handoff"] == {
        "session_id": stand_in.SESSION_ID,
        "tool_use_id": stand_in.TOOL_USE_ID,
        "agent_id": stand_in.AGENT_ID,
    }
    assert stand_in.slots(pinned.folder) == {}


# ---------------------------------------------------------------------------
# No slot to take
# ---------------------------------------------------------------------------


def _refusal_manifest_problems(done: subprocess.CompletedProcess) -> list[str]:
    """How what a story start printed differs from the manifest of one that found no slot: not armed, naming no
    session, the refusal on stderr its first reason."""
    try:
        manifest = json.loads(done.stdout)
    except ValueError:
        return [f"printed {done.stdout!r}"]
    if manifest.get("armed") is not False or set(manifest) != {"armed", "checks", "reasons"}:
        return [f"printed {manifest}"]
    if not done.stderr.strip() or manifest["reasons"][:1] != [done.stderr.strip()]:
        return [f"the reasons {manifest['reasons']} do not start with {done.stderr!r}"]
    return []


def _refusal_problems(pinned: _Pinned, folder: Path, args: tuple = (), **session) -> tuple[list[str], subprocess.CompletedProcess]:
    """How a call that left no slot to take differs from a refusal that exits 1, prints the manifest of one for a
    story start and nothing on stdout for another script, and changes no file; and the finished command."""
    before = pinned.files()
    done = _stand_in().session(folder, pinned.repo, pinned.env, pinned.command(pinned.words(*args)), **session).done
    after = pinned.files()
    problems = []
    if done.returncode != 1 or not done.stderr.strip():
        problems.append(f"exit {done.returncode}: {done.stderr[-600:]!r}")
    if pinned.script.name == _PREFLIGHT:
        problems.extend(_refusal_manifest_problems(done))
    elif done.stdout:
        problems.append(f"printed {done.stdout}")
    changed = sorted(path for path in before.keys() | after.keys() if before.get(path) != after.get(path))
    if changed:
        problems.append(f"changed {changed}")
    return problems, done


@pytest.mark.parametrize(
    "script",
    [
        pytest.param(_PREFLIGHT, id="preflight_check--assert-armed"),
        pytest.param("remediation_commit.py", id="remediation_commit"),
        pytest.param("resolve_write.py", id="resolve_write"),
    ],
)
def test_no_slot_refused(script, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, script=script)
    # A tracked change, which a commit would take along.
    (pinned.repo / "pytest.ini").write_text("[pytest]\naddopts = -q\n", encoding="utf-8")
    args = ()
    if script == "resolve_write.py":
        # The call of a decision whose answer is there to read.
        (pinned.repo / ".sample-answer.txt").write_text("sample words", encoding="utf-8")
        args = ("--kind", "sample-step", "--answer-file", str(pinned.repo / ".sample-answer.txt"))
    problems, done = _refusal_problems(pinned, tmp_path, args)
    assert problems == []
    assert f"{script} found no fresh handoff slot" in done.stderr
    assert not pinned.folder.exists()


@pytest.mark.parametrize("case", ["sound-hooks", "hooks-in-the-form-of-a-release-that-pinned-nothing"])
def test_no_slot_manifest(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository)
    if case != "sound-hooks":
        settings_file = pinned.repo / ".claude" / "settings.local.json"
        settings = json.loads(settings_file.read_text(encoding="utf-8"))
        settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"] = "uv run /sample/guard_pretooluse.py"
        settings_file.write_text(json.dumps(settings), encoding="utf-8")
    # Both files under the state root and the repository stay as they are, so no start is recorded.
    problems, done = _refusal_problems(pinned, tmp_path, ("--story", "61-1"))
    assert problems == []
    manifest = json.loads(done.stdout)
    checks, after = manifest["checks"], manifest["reasons"][1:]
    assert checks["story"]["route"] == "story-boundary"
    assert all(checks[name]["ok"] for name in ("branch", "skills", "cc_version"))
    if case == "sound-hooks":
        assert checks["hooks"]["ok"] and checks["hook_env"]["ok"] and checks["pin"]["ok"] and after == []
    else:
        # A guard command in that form is not armed on a pinned repository, and the settings file it was written in is
        # not the pinned one.
        assert not checks["hooks"]["ok"] and not checks["pin"]["ok"], checks
        assert len(after) == 2 and str(settings_file) in after[0] and "kernel start form" in after[1], after


# What each mode of preflight beside the story start prints, by one key of it.
_OTHER_MODES = {"an-ordinary-call": "blockers", "a-rollup": "epics"}


@pytest.mark.parametrize("slot", ["a-slot-each-time", "no-slot"])
@pytest.mark.parametrize("mode", list(_OTHER_MODES))
def test_the_same_call_twice(mode, slot, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository)
    artifacts = "{project-root}/_bmad-output/implementation-artifacts"
    words = [str(pinned.script), "--project-root", str(pinned.repo), "--impl-artifacts", artifacts]
    words += ["--rollup"] if mode == "a-rollup" else ["--epic", "61", "--tea-config", "{project-root}/_bmad/tea/config.yaml"]
    command = pinned.command(words)
    event = tmp_path / "sample-event"
    event.write_text(json.dumps(_stand_in().hook_input(command, pinned.repo)), encoding="utf-8")
    guard = f"CLAUDE_PID=$PPID /bin/sh -c {shlex.quote(pinned.hook)} < {shlex.quote(str(event))} && "
    once = command if slot == "no-slot" else guard + command
    done = _stand_in().session(tmp_path, pinned.repo, pinned.env, f"{once} && {once}").done
    assert done.returncode == 0, (done.stdout, done.stderr)
    first, end = json.JSONDecoder().raw_decode(done.stdout)
    second = json.loads(done.stdout[end:])
    for printed in (first, second):
        assert _OTHER_MODES[mode] in printed and "handoff" not in printed
    assert _stand_in().slots(pinned.folder) == {}


@pytest.mark.parametrize("kernel", ["the-kernel-as-it-is", "the-no-slot-test-removed"])
def test_no_slot_twin(kernel, launch_repository, tmp_path):
    scripts = _copy_of_scripts(tmp_path / "sample-skill-root")
    library = scripts / "lib" / "ucg_records.py"
    source = library.read_text(encoding="utf-8")
    assert source.count(_NO_SLOT_TEST) == 1, "the no-slot test is no longer one line of the resolver"
    if kernel == "the-no-slot-test-removed":
        library.write_text(source.replace(_NO_SLOT_TEST, _ALWAYS_A_SLOT), encoding="utf-8")
    problems, done = _refusal_problems(_Pinned(launch_repository, scripts), tmp_path)
    if kernel == "the-kernel-as-it-is":
        assert problems == []
        return
    assert problems and problems[0].startswith("exit 0"), problems
    assert json.loads(done.stdout)["handoff"]["session_id"] == ""


# Runs a command in a process table of its own, whose first process it is, as Claude Code's sandbox does on Linux.
_SANDBOX = ("--user", "--map-current-user", "--pid", "--fork", "--mount-proc")
# What the refusal says of each cause it can tell, and of no other.
_CAUSES = {
    "a-call-in-a-sandbox": "The walk ended at process 1: the call was typed in a terminal or a pipeline, or it ran in Claude "
    "Code's sandbox or another container. Make it as a `Bash` tool call of the session, outside the sandbox.",
    "a-slots-folder-the-guard-cannot-write": "cannot be written by this account, so UCG's guard could not write the slot there",
    "a-repository-no-launch-pinned": "No segment launch has pinned this repository, and UCG's guard writes no slot before one has: "
    "run preflight_check.py first",
}


def _sandboxed(command: str) -> str:
    """`command` started as the first process of a table of its own; the test is skipped where that is not allowed."""
    unshare = shutil.which("unshare")
    if unshare is None or subprocess.run([unshare, *_SANDBOX, "true"], capture_output=True, timeout=_TIMEOUT).returncode != 0:
        pytest.skip("this system lets no account start a process table of its own")
    return f"{shlex.join([unshare, *_SANDBOX])} {command}"


@pytest.mark.parametrize("says", ["the-key-it-looked-for", "both-ways-out", "a-call-sent-through-powershell", *_CAUSES])
def test_no_slot_message(says, launch_repository, tmp_path):
    if says == "a-repository-no-launch-pinned":
        given = [sys.executable, *_KERNEL_FLAGS, str(_SCRIPTS / "remediation_commit.py")]
        done = subprocess.run(
            given, cwd=launch_repository.repo, env=launch_repository.env, capture_output=True, text=True, timeout=_TIMEOUT
        )
    else:
        pinned = _Pinned(launch_repository)
        words = pinned.words()
        command, guard = pinned.command(words), ""
        if says == "a-call-in-a-sandbox":
            command = _sandboxed(command)
        elif says == "a-slots-folder-the-guard-cannot-write":
            if os.geteuid() == 0:
                pytest.skip("root writes in a folder that refuses writes")
            guard = pinned.hook
            pinned.folder.parent.mkdir()
            pinned.folder.parent.chmod(0o500)
        seen = _stand_in().session(tmp_path, pinned.repo, pinned.env, command, guard=guard)
        assert seen.slots == {}
        done = seen.done
    assert done.returncode == 1
    message = " ".join(done.stderr.split())
    assert [cause for cause, words_of_it in _CAUSES.items() if words_of_it in message] == [says] * (says in _CAUSES)
    if says in _CAUSES:
        # The ways out every such refusal gives stay beside it.
        assert _RUN_AGAIN in message
        if says == "a-slots-folder-the-guard-cannot-write":
            pinned.folder.parent.chmod(0o700)
            assert f"{pinned.folder.parent} cannot be written" in message
    elif says == "the-key-it-looked-for":
        assert _stand_in().slot_name(seen.pid, seen.start_time, words).removesuffix(".json") in message
        assert str(pinned.folder) in message
        assert f"{_stand_in().FRESH_SECONDS} seconds" in message
    elif says == "both-ways-out":
        assert _RUN_AGAIN in message
    else:
        assert "`PowerShell` tool" in message and "send it through the `Bash` tool" in message
        assert "has no slot outside a run, since the guard does not read that tool there" in message


# Puts the time of every slot in the folder back by 90 seconds.
_AGED = """\
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

for path in Path(sys.argv[1]).iterdir():
    slot = json.loads(path.read_text())
    written = datetime.fromisoformat(slot["written_at"]) - timedelta(seconds=90)
    path.write_text(json.dumps(dict(slot, written_at=written.strftime("%Y-%m-%dT%H:%M:%SZ"))))
"""


def test_slot_near_the_end_of_its_time(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository)
    seen = _stand_in().session(tmp_path, pinned.repo, pinned.env, pinned.command(pinned.words()), guard=pinned.hook, edit=_AGED)
    [slot] = seen.slots.values()
    assert datetime.now(timezone.utc) - datetime.fromisoformat(slot["written_at"]) >= timedelta(seconds=90)
    assert seen.done.returncode == 0, seen.done.stderr
    assert json.loads(seen.done.stdout)["handoff"]["session_id"] == _stand_in().SESSION_ID
    assert _stand_in().slots(pinned.folder) == {}


# Gives every slot in the folder another name or another content: `name` picks which.
_EDITED = """\
import json
import sys
from pathlib import Path

for path in Path(sys.argv[1]).iterdir():
    slot = json.loads(path.read_text())
    pid, start_time, command_hash = path.stem.split("-")
    if "{change}" == "another-command":
        path.rename(path.with_name(f"{{pid}}-{{start_time}}-{{'0' * 64}}.json"))
    elif "{change}" == "another-claude-process":
        path.rename(path.with_name(f"{{pid}}-{{int(start_time) + 1}}-{{command_hash}}.json"))
    elif "{change}" == "no-session-id":
        path.write_text(json.dumps(dict(slot, session_id=None)))
"""


@pytest.mark.parametrize("change", ["another-command", "another-claude-process", "no-session-id"])
def test_another_calls_slot_is_left(change, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository)
    seen = _stand_in().session(
        tmp_path, pinned.repo, pinned.env, pinned.command(pinned.words()), guard=pinned.hook, edit=_EDITED.format(change=change)
    )
    assert seen.guard_exit == 0 and len(seen.slots) == 1
    assert seen.done.returncode == 1 and _refusal_manifest_problems(seen.done) == []
    assert _RUN_AGAIN in " ".join(seen.done.stderr.split())
    if change != "no-session-id":
        assert _stand_in().slots(pinned.folder) == seen.slots


# ---------------------------------------------------------------------------
# The consumer alone, in this process
# ---------------------------------------------------------------------------


def _handed_here(library, monkeypatch, tmp_path: Path) -> tuple[Path, Path]:
    """The common dir of a repository and the fresh slot of this very process's call, a live process standing in for
    the `claude` above it."""
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "base"))
    common = tmp_path / "sample-common-dir"
    common.mkdir(parents=True)
    above = library.process_entry(os.getppid())
    monkeypatch.setattr(library, "walk_to_claude", lambda: library.ProcessWalk((above,), above))
    words = sys.orig_argv[-len(sys.argv) :]
    name = _stand_in().slot_name(above.pid, above.start_time, words)
    path = library.record_path("handoff-slot", common, pid=1, start_time=1, command_hash="sample").with_name(name)
    path.parent.mkdir(parents=True)
    from lib import record_io

    record = {"schema": 1, "session_id": "sample-session", "tool_use_id": "sample-tool-use", "written_at": record_io.utc_time()}
    path.write_text(json.dumps(record), encoding="utf-8")
    return common, path


def test_one_slot_is_taken_once(monkeypatch, tmp_path):
    library = _library()
    common, path = _handed_here(library, monkeypatch, tmp_path)
    assert library.take_handoff(common) == library.Handoff("sample-session", "sample-tool-use", None)
    assert not path.exists()
    common_again, path = _handed_here(library, monkeypatch, tmp_path / "again")
    read = library.fresh_handoff

    def read_then_taken(slot, bound):
        found = read(slot, bound)
        assert found is not None
        os.unlink(slot)  # another script of the same key takes it between this one's reading and its removal
        return found

    monkeypatch.setattr(library, "fresh_handoff", read_then_taken)
    with pytest.raises(library.HandoffMissing):
        library.take_handoff(common_again)


def test_the_slot_below_the_old_state_root_is_taken_first(monkeypatch, tmp_path):
    """Where pin copy 1 names another place, a guard armed there writes the slot below the state root of that place: it is
    taken before one of the same key below the current one, which a later call finds."""
    library = _library()
    common, path = _handed_here(library, monkeypatch, tmp_path)
    current = library.state_root(common)
    # Beside the current one, under the one base: where pin copy 1 reads, the base is the one its state root lies under.
    old = current.with_name("sample-old-root")
    below = old / path.relative_to(current)
    below.parent.mkdir(parents=True)
    below.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), "session_id": "sample-session-there"}), encoding="utf-8")
    pin = {"schema": 1, "common_dir": str(tmp_path / "sample-old-common-dir"), "state_root": str(old), "manifest": {}}
    copy = library.record_path("pin-copy-1", common)
    copy.parent.mkdir(parents=True)
    copy.write_text(json.dumps(pin), encoding="utf-8")
    assert (library.old_root(common), library.state_root(common)) == (old, current)
    assert library.take_handoff(common, old=True).session_id == "sample-session-there"
    assert not below.exists() and path.exists()
    assert library.take_handoff(common, old=True).session_id == "sample-session"
    assert not path.exists()


def test_no_claude_process_above(monkeypatch, tmp_path):
    library = _library()
    common, path = _handed_here(library, monkeypatch, tmp_path)
    chain = (library.Process(4242, 4241, "sample-python", 7), library.Process(4241, 1, "sample-shell", 5))
    monkeypatch.setattr(library, "walk_to_claude", lambda: library.ProcessWalk(chain, None))
    with pytest.raises(library.HandoffMissing) as refused:
        library.take_handoff(common)
    message = " ".join(str(refused.value).split())
    assert "4242 sample-python" in message and "4241 sample-shell" in message
    assert path.stem.split("-")[-1] in message
    assert _RUN_AGAIN in message
    assert path.exists()


# ---------------------------------------------------------------------------
# A repository no launch pinned
# ---------------------------------------------------------------------------

_STORY_START = "    if args.assert_armed:\n"
_SEEDED_REFUSAL = _STORY_START + '        print("sample refusal", file=sys.stderr)\n        return 1\n'


@pytest.mark.parametrize("case", ["no-pin", "no-repository", "seeded-preflight-that-refuses-every-story-start"])
def test_an_unpinned_repository_needs_no_slot(case, launch_repository, tmp_path):
    fixture = launch_repository
    script = _SCRIPTS / _PREFLIGHT
    if case.startswith("seeded"):
        script = _copy_of_scripts(tmp_path / "sample-skill-root") / _PREFLIGHT
        source = script.read_text(encoding="utf-8")
        assert source.count(_STORY_START) == 1
        script.write_text(source.replace(_STORY_START, _SEEDED_REFUSAL), encoding="utf-8")
    launch, root = fixture.repo.parent, fixture.repo
    if case == "no-repository":
        root = launch / "sample-plain-folder"
        root.mkdir()
    before = sorted(str(path) for path in launch.rglob("*"))
    done = fixture.run(script=script, project_root=root, args=("--assert-armed",))
    problems = []
    if not done.stdout or "handoff" in json.loads(done.stdout) or "armed" not in json.loads(done.stdout):
        problems.append(f"printed {done.stdout!r}, {done.stderr!r}")
    if sorted(str(path) for path in launch.rglob("*")) != before:
        problems.append("a file came or went")
    assert problems == (["printed '', 'sample refusal\\n'"] if case.startswith("seeded") else [])
