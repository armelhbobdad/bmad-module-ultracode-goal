#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the refusal of a launch of a UCG run, `run_launch.py`, that finds no handoff slot.

- `test_no_handoff_refused`: a launch the guard never saw exits 1, prints
  nothing on stdout and changes no file of the repository, its common dir
  among them, or under the state root's base.
- `test_no_handoff_twin`: a copy of the kernel with the slot test taken out
  writes a run record with an empty session id, and the check above fails for
  it, where it holds for the copy as it was.
- `test_refusal_gives_both_ways_out`: one message holds both ways out, the
  cause of a launch sent through the `PowerShell` tool with its own, and
  everything the next test asks for.
- `test_refusal_prints_what_it_saw`: the platform, the Claude Code version, the
  pid and the name of each process walked, the keys of the fresh slots and of
  no stale one, where to report it and the way back; and, in the line it asks
  to report, no path and no word of a command line.
- `test_refusal_with_no_claude_process_above`: a launch below no `claude` process
  exits 1 with nothing written, and names the processes it walked once, in the
  line it asks to report: of each name the letters, digits and few other
  characters a program's name has, cut short.
- `test_refusal_names_hooks_that_are_not_armed_here`: where this checkout's hook
  entries are not in the kernel start form, the refusal says so first, with the
  command that arms them again, or with the checkout a launch armed where none
  armed this one.
- `test_hooks_not_armed_names_no_checkout_of_a_live_run`: that refusal names no
  checkout where a live session runs another Epic, but another one a launch
  armed, or a separate clone where none is left. Beside any other run it names
  the armed checkout as before.

Each call is made as `launched_run.py` says. Every name, key and value is
invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from launched_run import (
    _CLAUDE_CODE,
    _Pinned,
    _SCRIPT,
    _SCRIPTS,
    _UTC,
    _append,
    _copy_of_scripts,
    _git_helper,
    _records,
    _stand_in,
)
from test_launch_beside_live_run import (
    _GOES_THROUGH,
    _LIBRARY,
    _LOCAL_SETTINGS,
    _OTHER,
    _SECTION,
    _SECTION_ADDRESS,
    _World,
    _declaration,
    _open,
    _project_below_the_top,
    _state,
)
from test_run_beside_run import _kernel

# The consumer's test for a call with no slot to take, and the twin's, which finds one always.
_NO_SLOT_TEST = "    if not session_id:\n"
_ALWAYS_A_SLOT = "    if False:\n"
_TRACKER = "https://github.com/armelhbobdad/bmad-module-ultracode-goal/issues"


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


# The name of a process above the launch, and what the refusal prints of it.
_NAMES = {
    "a-plain-name": ("sample-shell", "sample-shell"),
    "a-name-with-other-characters": ("tmux: [x](http://a)\n@b \u00e9+1_.-", "tmux???x??http???a???b??+1_.-"),
    "a-long-name": ("s" * 40, "s" * 32),
}


@pytest.mark.parametrize("case", list(_NAMES))
def test_refusal_with_no_claude_process_above(case, launch_repository, tmp_path, monkeypatch, capsys):
    pinned = _Pinned(launch_repository, tmp_path)
    library = _records()
    import preflight_check  # noqa: F401  (loaded here: started this way on a pinned repository, it refuses)
    import run_launch

    name, shown = _NAMES[case]
    chain = (library.Process(4242, 4241, "python3.11", 7), library.Process(4241, 4240, name, 5))
    monkeypatch.setattr(os, "environ", pinned.env)
    monkeypatch.chdir(pinned.repo)
    monkeypatch.setattr(library, "walk_to_claude", lambda: library.ProcessWalk(chain, None))
    before = pinned.files()
    assert run_launch.main(pinned.words()[1:]) == 1
    assert pinned.files() == before
    printed = capsys.readouterr()
    assert printed.out == ""
    message = " ".join(printed.err.split())
    assert "no `claude` process runs above this one" in message
    line = printed.err.splitlines()[-1]
    walked = f"4242 python3.11, 4241 {shown}"
    assert line == (
        f"What the launch saw: platform {sys.platform}, Claude Code {_CLAUDE_CODE}, processes walked {walked}; "
        "keys of the fresh slots none."
    )
    assert message.count("4242 ") == 1
    # The person who posts the line is told to read it first.
    assert f"report it at {_TRACKER} with the line below, once you have read it" in message


# How the hooks of the checkout the launch runs in stand, and what the refusal's first line names.
_UNARMED = ("the-form-of-the-8.x-releases", "no-settings-file", "a-linked-worktree")
# The same where the hooks run: in the armed checkout, and in a linked worktree, where Claude Code runs the main checkout's.
_ARMED = ("armed", "a-linked-worktree-of-the-armed-checkout")


@pytest.mark.parametrize("case", [*_UNARMED, *_ARMED])
def test_refusal_names_hooks_that_are_not_armed_here(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    settings, here = pinned.repo / ".claude" / "settings.local.json", pinned.repo
    if case == "the-form-of-the-8.x-releases":
        held = json.loads(settings.read_text(encoding="utf-8"))
        for event, hook in (("PreToolUse", "guard_pretooluse.py"), ("Stop", "budget_stop.py")):
            held["hooks"][event][0]["hooks"][0]["command"] = f"ULTRACODE_MAX_TURNS='25' uv run '{_SCRIPTS}/hooks/{hook}'"
        settings.write_text(json.dumps(held), encoding="utf-8")
    elif case == "no-settings-file":
        settings.unlink()
    elif case.startswith("a-linked-worktree"):
        here = tmp_path / "sample-worktree"
        _git_helper().git(pinned.repo, "worktree", "add", "-q", "--detach", str(here))
        if case not in _ARMED:
            settings.unlink()
    done = pinned.session(f"cd {shlex.quote(str(here))} && {pinned.command(pinned.words())}").done
    assert (done.returncode, done.stdout) == (1, ""), done.stderr
    first, *rest = done.stderr.splitlines()
    # The shared message and the line to report stand below it, as they are.
    assert "found no fresh handoff slot" in (first if case in _ARMED else rest[0]) and "What the launch saw: " in rest[-1]
    if case in _ARMED:
        assert "rearm.py" not in done.stderr
        return
    assert os.path.realpath(here / ".claude" / "settings.local.json") in first and "not armed" in first
    command = f"uv run --no-config {_SCRIPTS.parent}/scripts/rearm.py"
    if case == "a-linked-worktree":
        assert os.path.realpath(settings) in first
        assert command not in done.stderr and first.endswith(f"in {os.path.realpath(pinned.repo)}, the checkout a segment launch armed.")
    else:
        assert f"`{command}`" in first


def _unguarded(world: _World, here: Path, *more: str, epic: str = _OTHER) -> str:
    """The launch of the Epic `epic` in the checkout `here`, which no guard saw."""
    return f"(cd {shlex.quote(str(here))} && {world.command(world.of_epic(epic, *more))})"


def _said_first(done: subprocess.CompletedProcess) -> str:
    """The line on the hooks of the refusal of the finished launch `done`; the shared message stands right below it."""
    assert (done.returncode, done.stdout) == (1, ""), (done.stdout, done.stderr)
    first, second, *_ = done.stderr.splitlines()
    assert "not armed" in first and "found no fresh handoff slot" in second, done.stderr
    return first


def _names_a_clone(line: str, world: _World, *checkouts: Path) -> None:
    """The check that `line` names a separate clone and the documentation's section as the way out, no command, no remote's
    address and none of `checkouts`."""
    assert "a separate clone" in line and f'"{_SECTION}"' in line and _SECTION_ADDRESS in line, line
    for word in ("rearm.py", "git clone", "git worktree", world.remote, "\u2014"):
        assert word not in line, (word, line)
    # The path of a worktree beside a checkout begins with the checkout's own.
    named = [str(checkout) for checkout in checkouts if re.search(rf"{re.escape(os.path.realpath(checkout))}(?![-\w])", line)]
    assert named == [], line


_ARMED_ELSEWHERE = ("a-live-run-in-the-armed-checkout", "with-a-base", "launched-from-a-folder-below", "no-claude-process-of-its-own")
_CLONE_NAMED = (*_ARMED_ELSEWHERE, "an-armed-project-below-the-top", "in-that-very-checkout")
_UNREAD = "    except (record_io.RecordError, OSError):  # the launch itself refuses such a chain\n        return False\n"
# Each state in which the launch names the armed checkout as before, in place of a clone, and the change of the kernel
# without which it names the clone. (In a linked worktree the live run is in the armed checkout, which is the first case.)
_AS_BEFORE = {name: (_LIBRARY, *state[1:]) for name, state in _GOES_THROUGH.items() if name != "in-a-linked-worktree"}
_AS_BEFORE["beside-a-run-that-cannot-be-judged"] = (_LIBRARY, "        if untold:\n", "        if False:\n")
_AS_BEFORE["beside-a-history-that-does-not-read"] = (_SCRIPT, _UNREAD, _UNREAD.replace("return False", "return True"))
# The checkouts the records name as armed, and a launch that finds none there.
_ARMED_ONES = "    named = {os.path.realpath(armed) for armed in launch_steps._recorded(common_dir, launch_steps.ARMED_CHECKOUT_KEY)}\n"
_SEEN_AS = [f"{kernel}{case}" for kernel in ("", "seeded-", "uncompared-") for case in _AS_BEFORE]


@pytest.mark.parametrize("case", [*_CLONE_NAMED, "one-of-two-armed-checkouts-free", "hooks-of-another-form", "hooks-of-two-guards", *_SEEN_AS])
def test_hooks_not_armed_names_no_checkout_of_a_live_run(case, launch_repository, tmp_path, monkeypatch, capsys):
    kind, make = case.removeprefix("seeded-").removeprefix("uncompared-"), None
    if kind in _AS_BEFORE:
        changes = {"seeded": (_SCRIPT, _ARMED_ONES, "    named = set()\n"), "uncompared": _AS_BEFORE[kind]}
        script, *change = changes.get(case.partition("-")[0], (_SCRIPT,))
        if kind in _GOES_THROUGH:
            world, make = _state(kind, launch_repository, tmp_path, *change, script=script)
        else:
            world = _World(launch_repository, tmp_path, _kernel(tmp_path, change, script=script) if change else _SCRIPTS)
    elif case == "an-armed-project-below-the-top":
        world, _ = _project_below_the_top(launch_repository, tmp_path, monkeypatch)
    else:
        world = _World(launch_repository, tmp_path)
    armed = world.repo / _LOCAL_SETTINGS
    with _open(world) as first, _open(world) as second:
        epic, by = _OTHER, second
        if make is None:
            first.made(world.call())
        else:
            beside = make(world, first)
            epic, by = beside.epic, first if beside.by_first else second
        if kind == "beside-a-run-that-cannot-be-judged":
            world.change(pid=0)
        elif kind == "beside-a-history-that-does-not-read":
            world.chain_file.write_text("sample\n" + world.chain_file.read_text(encoding="utf-8"), encoding="utf-8")
        here = world.repo if case == "in-that-very-checkout" else world.worktree("sample-place-of-the-launch")
        if case in ("hooks-of-another-form", "hooks-of-two-guards"):
            armed_as_launched = armed.read_text(encoding="utf-8")
            held = json.loads(armed_as_launched)
            for event, hook in (("PreToolUse", "guard_pretooluse.py"), ("Stop", "budget_stop.py")):
                held["hooks"][event][0]["hooks"][0]["command"] = f"uv run '{_SCRIPTS}/hooks/{hook}'"
            armed.write_text(json.dumps(held), encoding="utf-8")
            if case == "hooks-of-two-guards":
                (here / _LOCAL_SETTINGS).parent.mkdir(exist_ok=True)
                (here / _LOCAL_SETTINGS).write_text(armed_as_launched, encoding="utf-8")
            line = _said_first(by.does(_unguarded(world, here)))
            # The live run's checkout is named nowhere, and the way out is the one that arms the hooks this checkout runs.
            command = f"uv run --no-config {_SCRIPTS.parent}/scripts/rearm.py"
            assert f"`{command}`" in line and f"typed in {here} in a terminal" in line
            assert not re.search(rf"{re.escape(world.top)}(?![-\w])", line), line
            # With the run there ended, its settings file is named, as before.
            first.made(world.end())
            line = _said_first(by.does(_unguarded(world, here)))
            assert str(armed) in line and ("Two guards refuse" in line) == (case == "hooks-of-two-guards"), line
            return
        armed.unlink()
        if case == "an-armed-project-below-the-top":
            (world.repo / "sample-project" / _LOCAL_SETTINGS).unlink()
        elif case == "one-of-two-armed-checkouts-free":
            free = world.worktree("sample-free-checkout")
            _append(world.state_root / "resolve" / "step-log.jsonl", _declaration(world.segment))
            done = world.fixture.run(project_root=free)
            assert done.returncode == 0 and (free / _LOCAL_SETTINGS).is_file(), done.stderr
            line = _said_first(by.does(_unguarded(world, here)))
            assert line.endswith(f"start Claude Code and the run in {free}, the checkout a segment launch armed.")
            assert not re.search(rf"{re.escape(world.top)}(?![-\w])", line), line
            # So it is in that very checkout, where no arming would make the launch go through.
            line = _said_first(by.does(_unguarded(world, world.repo)))
            assert line.endswith(f"start Claude Code and the run in {free}, the checkout a segment launch armed.")
            # With the run there ended, both are named, as before.
            first.made(world.end())
            line = _said_first(by.does(_unguarded(world, here)))
            assert line.endswith(f"start Claude Code and the run in {', or in '.join(sorted([world.top, str(free)]))}, the checkout a segment launch armed.")
            return
        if case == "no-claude-process-of-its-own":
            library = _records()
            import preflight_check  # noqa: F401  (loaded here: started this way on a pinned repository, it refuses)
            import run_launch

            monkeypatch.setattr(os, "environ", world.env)
            monkeypatch.chdir(here)
            monkeypatch.setattr(library, "walk_to_claude", lambda: library.ProcessWalk((), None))
            assert run_launch.main(world.of_epic(_OTHER)[1:]) == 1
            line = capsys.readouterr().err.splitlines()[0]
            assert "not armed" in line
        else:
            below = here / "sample-folder"
            below.mkdir()
            options = ("--base", "main") if case == "with-a-base" else ()
            where = below if case == "launched-from-a-folder-below" else here
            line = _said_first(by.does(_unguarded(world, where, *options, epic=epic)))
        if case in _CLONE_NAMED or case.startswith("uncompared-"):
            _names_a_clone(line, world, world.repo, *([world.repo / "sample-project"] if case == "an-armed-project-below-the-top" else []))
            assert f"start the Epic there{' with `--base main` again' if case == 'with-a-base' else ''}." in line
            return
        as_before = line.endswith(f"start Claude Code and the run in {world.top}, the checkout a segment launch armed.")
        assert as_before is not case.startswith("seeded-"), line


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
