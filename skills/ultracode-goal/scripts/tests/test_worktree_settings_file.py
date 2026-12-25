#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the local settings files of a linked worktree: Claude Code runs the hooks of the main checkout's and of the
worktree's own, and UCG reads and arms the same files.

A session of the worktree runs every guard Claude Code would run there on a call,
those of the main checkout's file and those of the worktree's own, one both hold
once, and each of them has to let the call through before it is made. Two guards
refuse each other's calls, so that a story start which tells of the two is made
with the main checkout's guard alone. The two files hold something different in
every case that says which of them was read.

- `test_story_start_reads_the_main_checkouts_file`: a worktree with no file of its
  own, and one whose file holds no hook of UCG's, reads armed by the main
  checkout's; once a hook group of that file that is not UCG's changed, the pin
  check names it.
- `test_two_guards_red`: a worktree whose own file holds a hook command of UCG's
  that the main checkout's lacks gives a RED that names that file; the same words
  quoted another way, and fewer of the same commands, give none. A file that is
  there and does not read, whichever of the two, gives one that names it.
  `test_two_guards_twin`: with the comparison taken out, none.
  `test_two_stop_hooks_count_a_turn_twice`: what the RED says of two Stop hooks.
- `test_two_guards_way_out`: that RED's way out, followed, ends it; and the guard's
  deny of a kernel call that names another skill copy says it too, and its deny of
  another wrong form does not. `test_the_way_out_is_one_text`: the guard's copy of
  the words is the kernel's. Where the two name one skill copy, the second guard's
  deny of the call the first let through says it, and tells of no wait.
- `test_every_reader_takes_the_same_files`: each reader of a local settings file,
  in a state where the two files give it different answers, and a scan of the
  sources for a place that puts the file's name below a folder for itself.
- `test_own_file_and_missing_slot`: what a story start reads as it did: the
  worktree's own file alone, both with the same commands, neither, and no handoff
  slot whichever file holds the hooks. Its seeded case is a story start that looks
  for the hooks in the main checkout alone.
- `test_arming_writes_the_files_that_are_read`: `rearm.py`, a segment launch and a
  pin break made in the worktree arm the files that hold UCG's hooks, and the next
  story start there finds nothing wrong with them; where the two files hold
  different commands the worktree's own stays as it is.
- `test_calls_name_the_guards_own_copy`: in a worktree with a skill copy of its own,
  a kernel call read as `SKILL.md` says passes the guard, and one that names the
  worktree's copy does not.
- `test_no_arming_of_the_main_checkouts_file_from_a_worktrees_copy`: a launch or a
  pin break that would write the scripts of the worktree's copy into the main
  checkout's file refuses, and names the main checkout's copy as the way on.
- `test_an_arming_stopped_between_its_two_writes`: a RED until the arming is made
  again, and `test_every_file_is_read_before_one_is_written`: none is written
  where one cannot be.
- `test_the_files_of_a_checkout`, `test_one_file_where_there_is_one`,
  `test_one_file_behind_two_paths`, `test_a_link_that_makes_no_one_file` and
  `test_a_file_that_does_not_read`: the one function itself, in each state, at the
  top of a checkout and below it, in each layout of a repository, behind links, and
  for each kind of file that is no settings file, over which nothing is armed.
- `test_the_launchs_message`, `test_the_writer_of_a_slot`,
  `test_the_hooks_are_off_where_one_file_says_so`,
  `test_approvals_where_a_file_does_not_read`,
  `test_no_arming_over_a_file_that_does_not_read` and
  `test_a_relaunch_after_a_launch_that_stopped`: what those readers and the
  arming do with the states above.
- `test_rearm_in_a_worktree`, `test_the_folder_rearm_works_on`,
  `test_no_witness_names_the_files_of_a_worktree`, `test_an_item_no_arming_reads`
  and `test_rearm_in_a_worktree_of_a_folder_that_moved`: where `rearm.py` works
  there, and what it shows, refuses and names.
  `test_an_approval_saved_while_rearm_waits`: a file changed before the word stays
  as it is, and is named.
- `test_where_the_guard_names_the_two`: which denies of a kernel call say the way
  out of two guards, and which do not.

A case whose id starts with `seeded` holds a violation, or a kernel changed for it,
that the check beside it has to find.

Every session is a stand-in one, as `launched_run.py` says; the repository, its
worktree and its commits are git's own. Every name, key and value is invented.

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
from pathlib import Path

import pytest

import summary_records
from launched_run import _KERNEL_FLAGS, _SCRIPTS, _append, _copy_of_scripts, _git_helper, _printed, _records
from test_assert_armed_kernel_form import _HOOK_ENV
from test_budget_stop import _AT, _RUN_SESSION, _STORY, _booked, launched, processes  # noqa: F401  (two of them are fixtures)
from test_budget_stop_runs import _armed
from test_pin_check import _ESCALATE_FIRST, _passes, _Seen
from test_rearm import (
    _TYPED,
    _eight_x_command,
    _kernel_form,
    _read,
    _rearm,
    _rule,
    _ucg_commands,
    _waiting_for_the_word,
    _with_found,
    _without_run_values,
    _words,
    _write,
)
from test_run_beside_run import _Beside, _Side, _kernel
from test_settings_layers import _below_a_folder
from test_silencers import _kernel as _kernel_with_its_own_managed_folder

_SETTINGS = Path(".claude") / "settings.local.json"
_GUARD, _STOP = "guard_pretooluse.py", "budget_stop.py"
_HOOKS = (("PreToolUse", _GUARD), ("Stop", _STOP))
# What the operator keeps in the main checkout's file, before UCG arms it, and what the worktree's own file holds beside.
_APPROVED, _HERE = "Bash(sample-approved:*)", "Bash(sample-of-the-worktree:*)"
_KEPT = {"permissions": {"allow": [_APPROVED]}, "hooks": {"PostToolUse": [{"matcher": "Edit", "hooks": [{"type": "command", "command": "echo sample"}]}]}}
_ITS_OWN = {"permissions": {"allow": [_HERE]}, "hooks": {"PostToolUse": [{"matcher": "Write", "hooks": [{"type": "command", "command": "echo here"}]}]}}
# The way out of two guards, as the RED and the guard's deny say it.
_WAY_OUT = "take UCG's hook entries out of that file by hand, in a terminal, and start a new session there"
_DECLARED = "2026-01-01T00:00:01Z"


def _commands(path: Path, event: str = "PreToolUse", hook: str = _GUARD) -> list[str]:
    """UCG's commands under `event` in the settings file at `path`; none where it is absent or does not read."""
    try:
        return _ucg_commands(_read(path), event, hook)
    except (OSError, ValueError):
        return []


def _without_ucg(settings: dict) -> dict:
    """`settings` with every hook item that names one of UCG's hook scripts taken out, as the operator edits the file."""
    hooks = {}
    for event, groups in settings.get("hooks", {}).items():
        left = [{**group, "hooks": [item for item in group["hooks"] if not any(hook in item["command"] for _, hook in _HOOKS)]} for group in groups]
        hooks[event] = [group for group in left if group["hooks"]]
    return {**settings, "hooks": {event: groups for event, groups in hooks.items() if groups}}


def _with_ucg(settings: dict, guard: str, stop: str) -> dict:
    """`settings` with UCG's two hooks beside what it holds, as a launch writes them."""
    hooks = {event: list(groups) for event, groups in _without_ucg(settings).get("hooks", {}).items()}
    hooks.setdefault("PreToolUse", []).append({"matcher": "*", "hooks": [{"type": "command", "command": guard, "onFailure": "block"}]})
    hooks.setdefault("Stop", []).append({"hooks": [{"type": "command", "command": stop}]})
    return {**settings, "hooks": hooks}


class _Linked(_Beside):
    """A repository a segment launch pinned in its main checkout, whose local settings file held `_KEPT` before, and a
    linked worktree of it that got no such file from git; `mains` and `own` are the paths of the two."""

    def __init__(self, fixture, tmp_path: Path, scripts: Path = _SCRIPTS, **options):
        _write(fixture.repo / _SETTINGS, _KEPT)
        super().__init__(fixture, tmp_path, scripts, **options)
        self.mains, self.own = (side.checkout / _SETTINGS for side in (self.main, self.worktree))
        # The one the shared fixture copied there; git gives a worktree none.
        self.own.unlink(missing_ok=True)
        assert "settings.local.json" not in self.git(self.main.checkout, "ls-files")
        [self.guard_command], [self.stop_command] = (_commands(self.mains, event, hook) for event, hook in _HOOKS)
        self.common, self.scripts = str(self.main.checkout / ".git"), scripts

    # The states of the two files.

    def of(self, start: str | None = None, common: str | None = None, scripts: Path | None = None) -> tuple[str, str]:
        """UCG's two commands as a launch arms them, but for what is given."""
        named = (start or self.start, common or self.common, scripts or self.scripts)
        return tuple(_kernel_form(named[0], hook, named[1], named[2]) for _, hook in _HOOKS)

    def spelled_otherwise(self) -> tuple[str, str]:
        """UCG's two commands with the common dir passed by a link to it, which both guards take for the same."""
        link = self.tmp_path / "sample-link-to-the-common-dir"
        if not link.is_symlink():
            link.symlink_to(self.common)
        return self.of(common=str(link))

    def put(self, state: str) -> None:
        """The two files in `state`, each with keys of its own; the worktree's own file alone is the pinned content."""
        held = _read(self.mains)
        if state == "the-worktrees-own-alone":
            _write(self.own, held)
            _write(self.mains, _without_ucg(held))
        elif state == "both-alike":
            _write(self.own, _with_ucg(_ITS_OWN, self.guard_command, self.stop_command))
        elif state == "both-different":
            _write(self.own, _with_ucg(_ITS_OWN, *self.spelled_otherwise()))
        elif state == "neither":
            _write(self.own, _ITS_OWN)
            _write(self.mains, _without_ucg(held))
        else:
            assert state == "the-main-checkouts-alone"

    def broken(self) -> None:
        """Every hook command of UCG's in both files in the form 8.0.0 armed, which no guard starts by on a pinned repository."""
        for path in (self.mains, self.own):
            if _commands(path):
                _write(path, _with_ucg(_read(path), *(_eight_x_command(hook) for _, hook in _HOOKS)))

    def held(self) -> tuple[bytes | None, bytes | None]:
        """What the main checkout's file and the worktree's own hold, None for an absent one."""
        return tuple(path.read_bytes() if path.exists() else None for path in (self.mains, self.own))

    # The calls of a session.

    def guards(self, side: _Side) -> list[str]:
        """The guards Claude Code runs on a call of a session in the checkout of `side`, an identical one once."""
        files = [self.mains] if side is self.main else [self.mains, self.own]
        return list(dict.fromkeys(command for path in files for command in _commands(path)))

    def called(self, words: list[str], side: _Side | None = None, guards: list[str] | None = None) -> _Seen:
        """The call `words` a session makes in the checkout of `side`, the worktree when None, after each of `guards`, those
        Claude Code runs there when None, let it through; what the last one of them printed."""
        side = self.worktree if side is None else side
        command, guards = shlex.join(words), self.guards(side) if guards is None else guards
        texts = [self.asked(command, side.checkout, side.session, hook=guard) for guard in guards]
        done = self.session(*texts, f"(cd {shlex.quote(str(side.checkout))} && {command})").done
        assert "Traceback" not in done.stderr, done.stderr
        printed = _printed(done.stdout)
        return _Seen(done.returncode, printed[-1] if printed else None, done.stderr)

    def start_words(self, side: _Side | None = None, command: str | None = None) -> list[str]:
        """The words of a story start in the checkout of `side`, on the start path and from the skill copy the guard command
        `command` names, the first of those Claude Code runs there when None."""
        side = self.worktree if side is None else side
        named = command or (self.guards(side) or [self.guard_command])[0]
        start, *flags, guard, _common = shlex.split(named)
        assert tuple(flags) == _KERNEL_FLAGS, named
        script = str(Path(guard).parents[1] / "preflight_check.py")
        artifacts = "{project-root}/_bmad-output/implementation-artifacts"
        return [start, *flags, script, "--project-root", str(side.root), "--impl-artifacts", artifacts, "--assert-armed", "--story", side.stories[0]]

    def started(self, side: _Side | None = None, command: str | None = None, guards: list[str] | None = None) -> _Seen:
        """A story start in the checkout of `side`, the worktree when None."""
        return self.called(self.start_words(side, command), side, guards)

    def started_by(self, command: str | None = None) -> _Seen:
        """A story start in the worktree in the words of the guard command `command`, that of the main checkout's file when
        None, with that guard alone asked: the other one refuses what the first let through."""
        [guard] = _commands(self.mains) if command is None else [command]
        return self.started(command=guard, guards=[guard])

    # What is written there outside a session.

    def rearmed(self, **options) -> subprocess.CompletedProcess:
        """`rearm.py` of the skill copy that armed the hooks, typed in the worktree with its word."""
        done = _rearm(self.fixture, script=self.scripts / "rearm.py", cwd=self.worktree.root, answer=_TYPED, **options)
        assert "Traceback" not in done.stderr, done.stderr
        return done

    def launched_again(self, entry: str, *more: str) -> dict:
        """What preflight prints of the launch it makes in the worktree for the step-log entry `entry`."""
        _append(self.state_root / "resolve" / "step-log.jsonl", {"entry": entry, "written_at": _DECLARED, "segment": self.record().parent.name})
        done = self.fixture.run(script=self.scripts / "preflight_check.py", project_root=self.worktree.root, args=more)
        assert done.returncode == 0, done.stderr
        return json.loads(done.stdout)["launch"]

    def arming(self) -> dict:
        """The latest entry of the current segment's record that names a checkout armed."""
        entries = [json.loads(line) for line in self.record().read_text(encoding="utf-8").splitlines()]
        return [entry for entry in entries if "armed_checkout" in entry][-1]


@pytest.fixture
def linked(launch_repository, tmp_path) -> _Linked:
    return _Linked(launch_repository, tmp_path)


def _names(reason: str, path: Path) -> bool:
    """Whether `reason` names the file at `path`: neither path of the two is a part of the other."""
    return str(path) in reason


def _pin_reasons(seen: _Seen) -> list[str]:
    return [reason for reason in seen.out["reasons"] if reason.startswith("pin-mismatch")]


def _two_guards(seen: _Seen, world: _Linked) -> list[str]:
    """What the story start `seen` fails to say of two different guards, of which the worktree's own file holds the
    second."""
    problems, hooks = [], seen.out["checks"]["hooks"]
    if seen.code != 1 or seen.out["armed"] or hooks["ok"]:
        problems.append("the hooks read armed")
    if hooks.get("differing_file") != str(world.own):
        problems.append("the check does not name the worktree's own file")
    told = [reason for reason in seen.out["reasons"] if _WAY_OUT in reason]
    if len(told) != 1 or not _names(told[0], world.own) or not _names(told[0], world.mains) or not told[0].endswith(_ESCALATE_FIRST):
        problems.append("no reason names the two files and the way out")
    elif f"the worktree's own, {world.own}, holds" not in told[0] or f"The way out, for {world.own}: {_WAY_OUT}." not in told[0]:
        problems.append("the way out is not for the worktree's own file")
    return problems


_NONE_SAID = ["the check does not name the worktree's own file", "no reason names the two files and the way out"]


# ---------------------------------------------------------------------------
# The main checkout's file, read from the worktree
# ---------------------------------------------------------------------------

_NO_HOOK_OF_ITS_OWN = {"no-file-of-its-own": None, "an-allow-list-alone": {"permissions": {"allow": [_HERE]}}, "a-hook-that-is-not-ucgs": _ITS_OWN}


@pytest.mark.parametrize("held", _NO_HOOK_OF_ITS_OWN)
@pytest.mark.parametrize("case", ["unchanged", "a-hook-group-changed"])
def test_story_start_reads_the_main_checkouts_file(case, held, linked):
    assert not linked.own.exists()
    if _NO_HOOK_OF_ITS_OWN[held] is not None:
        _write(linked.own, _NO_HOOK_OF_ITS_OWN[held])
    seen = linked.started()
    _passes(seen)
    assert seen.out["checks"]["hooks"].get("settings_file") == str(linked.mains)
    if case == "unchanged":
        return
    settings = _read(linked.mains)
    settings["hooks"]["PostToolUse"][0]["matcher"] = "Edit|Write"
    _write(linked.mains, settings)
    changed = linked.started()
    [said] = _pin_reasons(changed)
    assert _names(said, linked.mains) and not _names(said, linked.own), said
    assert changed.code == 1 and changed.failing == ["pin"] and changed.out["reasons"] == [said]


# ---------------------------------------------------------------------------
# Two guards
# ---------------------------------------------------------------------------


def _with_guards(*commands: str, event: str = "PreToolUse") -> dict:
    """Settings that hold the guard commands `commands` under `event`, and no Stop hook."""
    return {"hooks": {event: [{"matcher": "*", "hooks": [{"type": "command", "command": each, "onFailure": "block"}]} for each in commands]}}


def _another_copy(world: _Linked) -> tuple[str, str]:
    return world.of(scripts=_copy_of_scripts(world.tmp_path / "sample-copy"))


def _another_start(world: _Linked) -> tuple[str, str]:
    other = world.tmp_path / "sample-python" / "python3"
    other.parent.mkdir()
    other.symlink_to(os.path.realpath(world.start))
    return world.of(start=str(other))


# Each worktree's own file that holds another command of UCG's: how it is made from the world, and the rule by which one of the
# two guards refuses a story start there, None where there is one guard, or a second that starts nothing.
_DIFFERENT = {
    "another-skill-copy": (lambda w: _with_ucg(_ITS_OWN, *_another_copy(w)), "G-kernel-form-02"),
    "the-common-dir-spelled-otherwise": (lambda w: _with_ucg(_ITS_OWN, *w.spelled_otherwise()), "G-kernel-form-04"),
    "another-start-path": (lambda w: _with_ucg(_ITS_OWN, *_another_start(w)), "G-kernel-form-04"),
    "another-guard-alone": (lambda w: _with_guards(w.spelled_otherwise()[0]), "G-kernel-form-04"),
    "the-same-guard-and-another-beside-it": (lambda w: _with_guards(w.guard_command, w.spelled_otherwise()[0]), "G-kernel-form-04"),
    "the-stop-hook-alone-another": (lambda w: _with_ucg(_ITS_OWN, w.guard_command, w.spelled_otherwise()[1]), None),
    "the-same-command-under-another-event": (lambda w: _with_guards(w.guard_command, event="PostToolUse"), None),
    "in-the-form-of-the-8.x-releases": (lambda w: _with_ucg(_ITS_OWN, *(_eight_x_command(hook) for _, hook in _HOOKS)), None),
    "a-command-the-shell-cannot-split": (lambda w: _with_ucg(_ITS_OWN, f"{w.guard_command} 'sample", w.stop_command), None),
}


def _quoted_whole(command: str) -> str:
    """`command` with every word in double quotes, which the shell splits into the same words."""
    words = [f'"{word}"' for word in shlex.split(command)]
    assert shlex.split(" ".join(words)) == shlex.split(command) and " ".join(words) != command
    return " ".join(words)


# Those of them whose two guards are of one skill copy, so that the second refuses the call the first wrote the slot of.
_ON_ANOTHER = [name for name, (_, rule) in _DIFFERENT.items() if rule == "G-kernel-form-04"]


# Each own file that holds nothing the main checkout's lacks.
_ALIKE = {
    "quoted-another-way": lambda w: _with_ucg(_ITS_OWN, _quoted_whole(w.guard_command), _quoted_whole(w.stop_command)),
    "the-guard-alone-of-the-two": lambda w: _with_guards(w.guard_command),
}


def _a_pipe(path: Path) -> None:
    os.mkfifo(path)


def _no_json(path: Path) -> None:
    path.write_text("{", encoding="utf-8")


def _closed(path: Path) -> None:
    path.write_text("{}", encoding="utf-8")
    path.chmod(0)


# Each file that is there and holds no settings object: how it is made, and why it does not read.
_UNREAD = {
    "no-json": (_no_json, "it holds no JSON UCG reads"),
    "no-object": (lambda path: path.write_text("[]", encoding="utf-8"), "it holds no JSON object"),
    "a-pipe": (_a_pipe, "it is no regular file"),
    "no-permission": (_closed, "it cannot be read (PermissionError)"),
}
_ON_NO_PIN = "on-a-repository-no-launch-pinned"


def _unread_problems(seen: _Seen, path: Path, why: str) -> list[str]:
    """What the story start `seen` fails to say of the file at `path`, which is there and does not read."""
    problems, hooks = [], seen.out["checks"]["hooks"]
    if seen.code != 1 or seen.out["armed"] or hooks["ok"]:
        problems.append("the hooks read armed")
    if hooks.get("unread_files") != [{"path": str(path), "reason": why}]:
        problems.append("the check does not name the file that does not read")
    told = [reason for reason in seen.out["reasons"] if _names(reason, path) and why in reason and "whether it holds" in reason]
    if len(told) != 1 or not told[0].endswith(_ESCALATE_FIRST):
        problems.append("no reason names the file that does not read")
    return problems


def _put_in_place(path: Path, make) -> None:
    path.unlink(missing_ok=True)
    make(path)


def _unpinned(fixture, tmp_path: Path, mains: dict, own: dict | None):
    """The launch fixture with no launch made, `mains` in its local settings file, and a linked worktree with `own` in its
    own; and what a story start in that worktree prints."""
    worktree = Path(os.path.realpath(tmp_path)) / "sample-worktree"
    _git_helper().git(fixture.repo, "worktree", "add", "-q", "-b", "ultracode/epic-62", str(worktree), "HEAD")
    _write(fixture.repo / _SETTINGS, mains)
    assert not (worktree / _SETTINGS).exists()
    if own is not None:
        _write(worktree / _SETTINGS, own)
    return worktree, _started_unpinned(fixture, worktree)


def _started_unpinned(fixture, worktree: Path) -> _Seen:
    """What a story start in the linked worktree `worktree` of a repository no launch pinned prints."""
    done = fixture.run(env=_without_run_values(fixture.env), project_root=worktree, args=("--assert-armed", "--story", "62-1-sample-story"))
    assert "Traceback" not in done.stderr, done.stderr
    return _Seen(done.returncode, json.loads(done.stdout), done.stderr)


def _of_8x(folder: str, names=_HOOK_ENV) -> tuple[str, str]:
    """UCG's two commands as an 8.x release armed them, from the skill copy under `folder`, with the run's values `names`."""
    values = " ".join(f"{name}='sample'" for name in names)
    return tuple(f"{values} uv run '{folder}/scripts/hooks/{hook}'" for _, hook in _HOOKS)


_THAT_DO_NOT_READ = [f"{side}-with-{state}" for state in _UNREAD for side in ("its-own-file", "the-main-checkouts")]


@pytest.mark.parametrize("case", [*_DIFFERENT, _ON_NO_PIN, *_ALIKE, *_THAT_DO_NOT_READ])
def test_two_guards_red(case, launch_repository, tmp_path):
    if case == _ON_NO_PIN:
        kept, other = _with_ucg(_KEPT, *_of_8x("/sample/skill")), _with_ucg({}, *_of_8x("/sample/other"))
        worktree, seen = _unpinned(launch_repository, tmp_path, kept, other)
        [said] = [reason for reason in seen.out["reasons"] if _WAY_OUT in reason]
        assert _names(said, worktree / _SETTINGS) and _names(said, launch_repository.repo / _SETTINGS), said
        assert not seen.out["checks"]["hooks"]["ok"]
        return
    world = _Linked(launch_repository, tmp_path)
    if case in _ALIKE:
        _write(world.own, _ALIKE[case](world))
        _passes(world.started_by())
        return
    if case in _DIFFERENT:
        make, rule = _DIFFERENT[case]
        _write(world.own, make(world))
        if rule is not None:
            # Claude Code runs both guards, and one of them refuses the very call that would tell of the two.
            assert rule in _denied(world.started())
        seen = world.started_by()
        assert _two_guards(seen, world) == []
        # The main checkout's file is still the one that is read, and nothing is wrong with it.
        assert seen.failing == ["hooks"] and len(seen.out["reasons"]) == 1, seen.out["reasons"]
        assert seen.out["checks"]["hooks"]["settings_file"] == str(world.mains)
        return
    side, _, state = case.partition("-with-")
    make, why = _UNREAD[state]
    if state == "no-permission" and os.geteuid() == 0:
        pytest.skip("the superuser reads a file whatever its mode is")
    world.put("both-alike")
    path = world.own if side == "its-own-file" else world.mains
    _put_in_place(path, make)
    with summary_records.within(100):
        seen = world.started_by(world.guard_command)
    assert _unread_problems(seen, path, why) == []
    # A file broken after the launch pinned it is another input than the pinned one too.
    assert [reason for reason in _pin_reasons(seen) if _names(reason, world.mains)] == (_pin_reasons(seen) if path == world.mains else [])
    assert bool(_pin_reasons(seen)) is (path == world.mains)
    if path == world.mains:
        # In the main checkout there is one file, whose own reasons tell of it: none speaks of a linked worktree.
        with summary_records.within(100):
            seen = world.started(world.main, world.guard_command, [world.guard_command])
        assert seen.failing == ["hooks", "pin"] and not any("linked worktree" in reason for reason in seen.out["reasons"]), seen.out["reasons"]


# The comparison of the two files' commands, and what a kernel that makes none has there.
_COMPARED = ("    others = held[own] - held[main]\n", "    others = frozenset()\n")


def test_two_guards_twin(launch_repository, tmp_path):
    world = _Linked(launch_repository, tmp_path, _kernel(tmp_path, _COMPARED, script="lib/settings_layers.py"))
    world.put("both-different")
    seen = world.started_by()
    assert _two_guards(seen, world) == ["the hooks read armed", *_NONE_SAID]
    # Nor does the pin check name the worktree's own file there, in the place of the RED that is gone.
    _passes(seen)
    assert not any(_names(reason, world.own) for reason in seen.out["reasons"])


@pytest.mark.parametrize("case", ["two-stop-hooks", "seeded-one-stop-hook"])
def test_two_stop_hooks_count_a_turn_twice(case, launched, processes, tmp_path):  # noqa: F811
    """What the RED says of two Stop hooks: each one Claude Code runs at the end of one turn counts it."""
    repository, (own, _other) = _armed(launched, tmp_path), processes
    repository.runs.launch(_AT[0], session=_RUN_SESSION, process=own)
    for _ in range(1 if case.startswith("seeded") else 2):
        assert repository.stop_of(_RUN_SESSION, own[0]).stderr == b""
    assert (_booked(repository.impl) == {f".budget-{_STORY}.json": 2}) is (case == "two-stop-hooks")


# ---------------------------------------------------------------------------
# The way out
# ---------------------------------------------------------------------------


def _denied(seen: _Seen) -> str:
    """The reason the guard refused the call `seen` for."""
    assert seen.code == 2, seen
    return " ".join(seen.out["hookSpecificOutput"]["permissionDecisionReason"].split())


@pytest.mark.parametrize("case", ["the-edit-the-red-names", "the-guards-deny-of-another-skill-copy", *(f"the-guards-deny-of-{name}" for name in _ON_ANOTHER)])
def test_two_guards_way_out(case, linked):
    world = linked
    if case == "the-edit-the-red-names":
        world.put("both-different")
        assert _two_guards(world.started_by(), world) == []
        # The edit, and nothing beside it: what else the file holds stays.
        settings = _read(world.own)
        _write(world.own, _without_ucg(settings))
        assert _commands(world.own) == [] and _read(world.own) == {**settings, "hooks": _ITS_OWN["hooks"]}
        _passes(world.started())
        return
    if (name := case.removeprefix("the-guards-deny-of-")) in _ON_ANOTHER:
        _write(world.own, _DIFFERENT[name][0](world))
        said = _denied(world.started())
        assert "G-kernel-form-04" in said and "let this very call" in said and f"The way out is the operator's: {_WAY_OUT}" in said, said
        # Nothing is waited for, and the script that names both files is typed in the worktree.
        assert "run it again" not in said and f"`uv run --no-config {world.scripts}/rearm.py`" in said, said
        assert "Two guards in a linked worktree" in said and "troubleshooting" in said, said
        return
    _write(world.own, _with_ucg(_ITS_OWN, *_another_copy(world)))
    first, second = world.guards(world.worktree)
    # Each guard refuses the scripts of the other's copy, so no story start gets through, whichever copy it names.
    for named, refusing in ((first, second), (second, first)):
        words = world.start_words(command=named)
        assert world.called(words, guards=[named]).code == 1
        said = _denied(world.called(words, guards=[refusing]))
        assert _denied(world.called(words)) == said
        assert _WAY_OUT in said and "two guards refuse each other's scripts" in said and "linked worktree" in said, said
    # Another wrong form names no other copy, and its deny says nothing of two guards.
    start, _isolated, *rest = world.start_words(command=first)
    said = _denied(world.called([start, *rest], guards=[first]))
    assert "The way out: " in said and "two guards" not in said and _WAY_OUT not in said, said


def _lib(name: str):
    """A module of the kernel's `lib`, loaded inside a test's body."""
    _records()
    return importlib.import_module(f"lib.{name}")


def test_the_way_out_is_one_text():
    guard = (_SCRIPTS / "hooks" / "guard_pretooluse.py").read_text(encoding="utf-8")
    assert _lib("settings_layers").TWO_GUARDS_WAY_OUT == _WAY_OUT
    assert f'TWO_GUARDS_WAY_OUT = "{_WAY_OUT}"\n' in guard
    others = [path for path in _SCRIPTS.rglob("*.py") if "tests" not in path.parts and "hook entries out of that file" in path.read_text(encoding="utf-8")]
    assert sorted(path.name for path in others) == ["guard_pretooluse.py", "settings_layers.py"]


# ---------------------------------------------------------------------------
# Every reader
# ---------------------------------------------------------------------------


def _the_arming_check(world: _Linked) -> None:
    for state, read in (("the-main-checkouts-alone", world.mains), ("both-alike", world.mains), ("the-worktrees-own-alone", world.own)):
        world.put(state)
        hooks = world.started().out["checks"]["hooks"]
        assert (hooks["ok"], hooks["settings_file"], hooks["differing_file"], hooks["unread_files"]) == (True, str(read), None, []), state
        assert hooks["settings_files"] == [str(world.mains), str(world.own)]


def _the_pin_check(world: _Linked) -> None:
    # The worktree's own file holds the same commands beside another hook group, which would be another hash.
    world.put("both-alike")
    seen = world.started()
    _passes(seen)
    settings = _read(world.mains)
    _write(world.mains, {**settings, "hooks": {**settings["hooks"], "PostToolUse": []}})
    [said] = _pin_reasons(world.started())
    assert _names(said, world.mains) and not _names(said, world.own), said


def _the_message_of_a_launch(world: _Linked) -> None:
    # Armed by the main checkout's file, a launch no guard saw is refused with no word on the hooks.
    said = _words(world.called(shlex.split(world.command(world.of_epic("62"))), guards=[]).err)
    assert "handoff slot" in said and "hooks are not armed" not in said, said
    # And so armed by the worktree's own file alone.
    held = world.held()
    world.put("the-worktrees-own-alone")
    said = _words(world.called(shlex.split(world.command(world.of_epic("62"))), guards=[]).err)
    assert "handoff slot" in said and "hooks are not armed" not in said, said
    world.mains.write_bytes(held[0])
    world.put("neither")
    said = _words(world.called(shlex.split(world.command(world.of_epic("62"))), guards=[]).err)
    assert f"UCG's hooks are not armed in {world.mains} or in {world.own} in the form" in said, said


_FIRST_SAVED, _THEN_SAVED = "Bash(sample-saved:*)", "Bash(sample-saved-here:*)"


def _allowing(path: Path, *rules: str) -> None:
    """`rules` as the whole allow list of the settings file at `path`, beside what else it holds."""
    settings = _read(path) if path.exists() else {}
    _write(path, {**settings, "permissions": {**settings.get("permissions", {}), "allow": list(rules)}})


def _the_saved_approvals(world: _Linked) -> None:
    # A launch in the worktree, with a rule in both files, one in each and UCG's own.
    _allowing(world.own, _HERE, _APPROVED)
    launch = world.launched_again("boundary-declaration")
    entries = [json.loads(line) for line in world.record().read_text(encoding="utf-8").splitlines()]
    [held] = [entry["permissions_allow"] for entry in entries if entry["entry"] == "launch"]
    assert held == [_APPROVED, _rule(launch["interpreter"]["start_path"]), _HERE]
    listed = {"asked": True, "segment": launch["segment"], "paths": [str(world.mains), str(world.own)], "unread": None}
    assert world.started().out["checks"]["saved_approvals"] == {**listed, "added": [], "removed": []}
    # One approval saved in each file, and one taken out of each: what the other still holds is no change.
    _allowing(world.mains, _rule(launch["interpreter"]["start_path"]), _FIRST_SAVED)
    _allowing(world.own, _THEN_SAVED, _APPROVED)
    assert world.started().out["checks"]["saved_approvals"] == {**listed, "added": [_FIRST_SAVED, _THEN_SAVED], "removed": [_HERE]}


def _the_gh_rules(world: _Linked) -> None:
    first, second = "Bash(gh auth status:*)", "Bash(gh issue create:*)"
    _allowing(world.mains, first)
    _allowing(world.own, _HERE, second)
    done = world.fixture.run(project_root=world.worktree.root)
    assert done.returncode == 0, done.stderr
    told = [{"path": str(world.mains), "rules": [first], "unread": None}, {"path": str(world.own), "rules": [second], "unread": None}]
    assert json.loads(done.stdout)["checks"]["leftover_gh_rules"] == told


# Prints the lines of a segment's summary on the approvals saved in it.
_SUMMARY = """\
import json
import sys

sys.path.insert(0, sys.argv[1])
from lib import segment_summary

print(json.dumps([line for line in segment_summary.of_repository(sys.argv[2])["lines"] if "permissions.allow" in line.get("text", "")]))
"""


def _summarized(world: _Linked) -> list[dict]:
    given = [sys.executable, *_KERNEL_FLAGS, "-c", _SUMMARY, str(world.scripts), world.common]
    done = subprocess.run(given, env=world.env, cwd=world.main.checkout, capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _the_boundary_summary(world: _Linked) -> None:
    _allowing(world.own, _HERE)
    launch = world.launched_again("boundary-declaration")
    _allowing(world.mains, _APPROVED, _rule(launch["interpreter"]["start_path"]), _FIRST_SAVED)
    _allowing(world.own, _THEN_SAVED)
    lines = _summarized(world)
    told = [("added to", _FIRST_SAVED), ("added to", _THEN_SAVED), ("removed from", _HERE)]
    assert [line["text"] for line in lines] == [f"{what} permissions.allow since the launch: {json.dumps(rule)}" for what, rule in told]
    assert all(line["sources"] == [str(world.record()), str(world.mains), str(world.own)] for line in lines), lines
    # Where the worktree's own file is gone, the other is read alone.
    world.own.unlink()
    assert [(line["sources"][1:], json.dumps(_THEN_SAVED) in line["text"]) for line in _summarized(world)] == [([str(world.mains)], False)] * 2


def _the_silencer_layers(world: _Linked) -> None:
    world.put("both-alike")
    _write(world.mains, {**_read(world.mains), "disableAllHooks": True})
    in_mains = {"setting": "disableAllHooks", "layer": "local", "path": str(world.mains)}
    assert world.started().out["checks"]["hook_silencers"]["found"] == [in_mains]
    _write(world.own, {**_read(world.own), "allowManagedHooksOnly": True})
    in_its_own = {"setting": "allowManagedHooksOnly", "layer": "local", "path": str(world.own)}
    assert world.started().out["checks"]["hook_silencers"]["found"] == [in_mains, in_its_own]


# Each reader, with the kernel its case needs, this one when None.
_READERS = {
    "the-arming-check": _the_arming_check,
    "the-pin-check": _the_pin_check,
    "the-message-of-a-launch": _the_message_of_a_launch,
    "the-saved-approvals-and-their-baseline": _the_saved_approvals,
    "the-gh-rules": _the_gh_rules,
    "the-boundary-summary": _the_boundary_summary,
    "the-silencer-layers": _the_silencer_layers,
}
_THE_HOOK_ENVIRONMENT, _THE_SOURCES = "the-hook-environment-check", "no-other-place-in-the-sources"
_ONE_PLACE = {("lib/settings_layers.py", "local_files")}
# A reader that looks for the file by itself, for a copy of the kernel.
_ADDED = '\n\ndef _sample(folder):\n    return os.path.join(folder, pin_common.LOCAL_SETTINGS)\n'


@pytest.mark.parametrize("reader", [*_READERS, _THE_HOOK_ENVIRONMENT, _THE_SOURCES])
def test_every_reader_takes_the_same_files(reader, launch_repository, tmp_path):
    if reader == _THE_SOURCES:
        assert _below_a_folder(_SCRIPTS) == _ONE_PLACE
        scripts = _copy_of_scripts(tmp_path)
        with open(scripts / "rearm.py", "a", encoding="utf-8") as source:
            source.write(_ADDED)
        assert _below_a_folder(scripts) == {*_ONE_PLACE, ("rearm.py", "_sample")}
        return
    if reader == _THE_HOOK_ENVIRONMENT:
        # The values stand in the commands of the main checkout's file, and in no other place.
        worktree, seen = _unpinned(launch_repository, tmp_path, _with_ucg(_KEPT, *_of_8x("/sample/skill")), _ITS_OWN)
        assert seen.out["checks"]["hook_env"] == {"asked": True, "sources": dict.fromkeys(_HOOK_ENV, "settings"), "missing": [], "ok": True}
        # Then in those of the worktree's own alone.
        mains, own = launch_repository.repo / _SETTINGS, worktree / _SETTINGS
        _write(mains, _KEPT)
        _write(own, _with_ucg(_ITS_OWN, *_of_8x("/sample/skill")))
        assert _started_unpinned(launch_repository, worktree).out["checks"]["hook_env"]["missing"] == []
        # Where both hold commands, those of the main checkout's file count: neither the worktree's own nor both together.
        *first, last = _HOOK_ENV
        _write(mains, _with_ucg(_KEPT, *_of_8x("/sample/skill", first)))
        _write(own, _with_ucg(_ITS_OWN, *_of_8x("/sample/skill", [last])))
        seen = _started_unpinned(launch_repository, worktree)
        sources = {**dict.fromkeys(first, "settings"), last: "absent"}
        assert seen.out["checks"]["hook_env"] == {"asked": True, "sources": sources, "missing": [last], "ok": False}
        return
    scripts = _SCRIPTS
    if reader == "the-silencer-layers":
        scripts = _kernel_with_its_own_managed_folder(tmp_path)
    elif reader == "the-boundary-summary":
        # The summary reads its lines of a pin the release that first ships them wrote, or a later one.
        scripts = summary_records.installed(launch_repository, "9.0.0")
    _READERS[reader](_Linked(launch_repository, tmp_path, scripts))


# ---------------------------------------------------------------------------
# What reads as it did
# ---------------------------------------------------------------------------

# Each state of the two files, and whether a story start with a handoff slot reads armed. The main checkout's alone is in no
# place here but with no slot: with one it is what `test_story_start_reads_the_main_checkouts_file` holds.
_AS_IT_DID = {"the-worktrees-own-alone": True, "both-alike": True, "both-different": False, "neither": False}
_STATES = ("the-main-checkouts-alone", *_AS_IT_DID)
_IN_THE_MAIN_CHECKOUT_ALONE = (
    "    hooks = _assert_hooks(project_root, place)\n",
    "    hooks = _assert_hooks(Path(place.common_dir).parent, place)\n",
)


def _reads_armed(seen: _Seen) -> bool:
    """Whether the story start `seen` read as armed; one the kernel refused, printing no manifest, did not."""
    assert (seen.code == 0) is (seen.out is not None and seen.out["armed"]), seen
    return seen.code == 0


def _put_as_it_was(world: _Linked, state: str) -> None:
    """The two files in `state`, where both hold the same, the same bytes, as a worktree was given a copy."""
    world.put(state)
    if state == "both-alike":
        world.own.write_bytes(world.mains.read_bytes())


@pytest.mark.parametrize("case", [*_AS_IT_DID, *(f"{state}-and-no-slot" for state in _STATES), "seeded-the-hooks-looked-for-in-the-main-checkout"])
def test_own_file_and_missing_slot(case, launch_repository, tmp_path):
    if case.startswith("seeded"):
        world = _Linked(launch_repository, tmp_path, _kernel(tmp_path, _IN_THE_MAIN_CHECKOUT_ALONE, script="preflight_check.py"))
        _put_as_it_was(world, "the-worktrees-own-alone")
        seen = world.started()
        assert not _reads_armed(seen) and seen.failing == ["hooks"]
        return
    world = _Linked(launch_repository, tmp_path)
    state = case.removesuffix("-and-no-slot")
    _put_as_it_was(world, state)
    if case == state:
        seen = world.started_by() if state == "both-different" else world.started()
        assert _reads_armed(seen) is _AS_IT_DID[state]
        return
    # The same call in a session no guard ran in.
    assert not _reads_armed(world.started(guards=[]))


# ---------------------------------------------------------------------------
# What an arming writes
# ---------------------------------------------------------------------------

# Each state of the two files with those an arming made in the worktree writes, in the order it writes them.
_WRITTEN = {
    "the-main-checkouts-alone": ("mains",),
    "the-worktrees-own-alone": ("own",),
    "both-alike": ("own", "mains"),
    "both-different": ("mains",),
    "neither": ("own",),
}
_ARMINGS = [
    *(("rearm", state) for state in _WRITTEN if state != "neither"),
    *(("segment-launch", state) for state in _WRITTEN),
    *(("pin-break", state) for state in _WRITTEN),
]


def _armed_alone(world: _Linked, state: str, start: str, before: tuple) -> None:
    """The check that an arming on `start` wrote UCG's hooks in the files of `state`, and in no other, and kept there what
    else each held."""
    for path, held in zip((world.mains, world.own), before):
        name = "mains" if path == world.mains else "own"
        if name not in _WRITTEN[state]:
            assert (path.read_bytes() if path.exists() else None) == held, f"the arming wrote {path}"
            continue
        now = _read(path)
        guard, stop = world.of(start=start)
        assert (_commands(path), _commands(path, "Stop", _STOP)) == ([guard], [stop]), path
        assert now["hooks"]["PreToolUse"][-1]["matcher"] == "*" and now["hooks"]["PreToolUse"][-1]["hooks"][0]["onFailure"] == "block"
        kept = json.loads(held)
        assert now["hooks"]["PostToolUse"] == kept["hooks"]["PostToolUse"]
        assert [rule for rule in now["permissions"]["allow"] if rule != _rule(start)] == [r for r in kept["permissions"]["allow"] if r != _rule(world.start)]
        assert _rule(start) in now["permissions"]["allow"]


@pytest.mark.parametrize(("arming", "state"), _ARMINGS, ids=[f"{arming}-{state}" for arming, state in _ARMINGS])
def test_arming_writes_the_files_that_are_read(arming, state, launch_repository, tmp_path):
    world = _Linked(launch_repository, tmp_path)
    world.put(state)
    before = world.held()
    if arming == "rearm":
        env, found = _with_found(world.fixture, tmp_path, _without_run_values(world.fixture.env))
        os.unlink(world.start)
        done = world.rearmed(env=env)
        assert done.returncode == 0, done.stderr
        printed, start = json.loads(done.stdout)["rearmed"], str(found)
        assert (printed["settings"], printed["pin_history_entry"]["reason"]) == (str(getattr(world, _WRITTEN[state][-1])), "interpreter-gone")
        assert printed.get("written") == [str(getattr(world, name)) for name in _WRITTEN[state]]
        # The entry names the checkout whose file was written, the main one where both were.
        checkout = world.worktree if state == "the-worktrees-own-alone" else world.main
        world.env = dict(world.env, PATH=env["PATH"])
    else:
        # In a form no guard starts by, so that a file the arming leaves alone shows; the pin holds the commands left out.
        if state != "both-different":
            world.broken()
        printed = world.launched_again({"segment-launch": "boundary-declaration", "pin-break": "pin-break-ruling"}[arming])
        assert printed["reason"] == {"segment-launch": "boundary-re-pin", "pin-break": "pin-break"}[arming]
        start, checkout = printed["interpreter"]["start_path"], world.worktree
    _armed_alone(world, state, start, before)
    entry = world.arming()
    assert (entry["armed_checkout"], entry["armed_place"]) == (str(checkout.checkout), ".")
    if state != "both-different":
        seen = world.started()
        _passes(seen)
        assert seen.out["checks"]["hooks"].get("settings_file") == str(getattr(world, _WRITTEN[state][-1]))
        return
    # The worktree's own file stays the second guard's, until the operator follows the way out.
    if arming == "rearm":
        assert _WAY_OUT in _words(done.stderr) and _names(_words(done.stderr), world.own), done.stderr
    assert _two_guards(world.started_by(), world) == []
    _write(world.own, _without_ucg(_read(world.own)))
    _passes(world.started())


def test_an_arming_stopped_between_its_two_writes(launch_repository, tmp_path):
    if os.geteuid() == 0:
        pytest.skip("the superuser writes in a folder whatever its mode is")
    world = _Linked(launch_repository, tmp_path)
    world.put("both-alike")
    world.broken()
    # The main checkout's file, the last one written, in a folder that takes no new file.
    folder, mode, before = world.mains.parent, world.mains.parent.stat().st_mode, world.held()
    folder.chmod(0o555)
    try:
        stopped = world.rearmed()
    finally:
        folder.chmod(mode)
    assert stopped.returncode == 1 and str(world.mains) in _words(stopped.stderr), stopped.stderr
    assert world.held()[0] == before[0] and _commands(world.own) == [world.guard_command]
    assert _two_guards(world.started_by(world.guard_command), world) == []
    # The same arming again writes the main checkout's, and the two hold the same commands.
    again = world.rearmed()
    assert again.returncode == 0, again.stderr
    assert json.loads(again.stdout)["rearmed"]["written"] == [str(world.mains)]
    _passes(world.started())


# ---------------------------------------------------------------------------
# Which copy a kernel call names
# ---------------------------------------------------------------------------


def _as_the_skill_says(checkout: Path, mains: Path) -> tuple[str, Path]:
    """The start path and the scripts folder a session in `checkout`, a linked worktree with a skill copy of its own, takes
    for its kernel calls, by the words of the paragraph on them in `SKILL.md`."""
    [said] = [" ".join(line.split()) for line in (_SCRIPTS.parent / "SKILL.md").read_text(encoding="utf-8").splitlines() if line.startswith("- `<start path>` begins")]
    assert "read it from the first word of UCG's guard hook command in `{project-root}/.claude/settings.local.json`" in said
    commands = _commands(checkout / _SETTINGS)
    if not commands and "whose own file holds no such command, read it from the main checkout's" in said:
        commands = _commands(mains)
    start, *_, guard, _common = shlex.split(commands[0])
    if "the `{skill-root}` of every kernel call is the folder whose scripts that command names" in said:
        return start, Path(guard).parents[1]
    return start, checkout / ".claude" / "skills" / "ultracode-goal" / "scripts"


@pytest.mark.parametrize("held", ["no-settings-file-there", "a-copy-of-the-main-checkouts"])
def test_calls_name_the_guards_own_copy(held, launch_repository, tmp_path):
    # The skill installed in the project and committed there, so git gives the worktree a copy of its own.
    installed = Path(".claude") / "skills" / "ultracode-goal"
    scripts = _copy_of_scripts(launch_repository.repo / installed)
    # What a linter left beside the sources, which git takes into no commit and so into no worktree.
    shutil.rmtree(scripts / ".ruff_cache", ignore_errors=True)
    _git_helper().commit(launch_repository.repo, "Sample install of the skill")
    world = _Linked(launch_repository, tmp_path, scripts)
    of_its_own = world.worktree.checkout / installed / "scripts"
    assert (of_its_own / "preflight_check.py").is_file() and str(scripts) in world.guard_command
    if held == "a-copy-of-the-main-checkouts":
        world.own.write_bytes(world.mains.read_bytes())
    assert world.own.exists() is (held == "a-copy-of-the-main-checkouts")
    start, _isolated, *rest = world.start_words()
    in_its_own = [start, _isolated, *(word.replace(str(scripts), str(of_its_own)) for word in rest)]
    denied = _denied(world.called(in_its_own))
    assert "G-kernel-form-02" in denied and str(scripts) in denied, denied
    said, taken = _as_the_skill_says(world.worktree.checkout, world.mains)
    assert (said, taken) == (start, scripts)
    _passes(world.called([said, *_KERNEL_FLAGS, str(taken / "preflight_check.py"), *world.start_words()[5:]]))


# ---------------------------------------------------------------------------
# From which copy a launch arms the main checkout's file
# ---------------------------------------------------------------------------

_ENTRIES = {"segment-launch": "boundary-declaration", "pin-break": "pin-break-ruling"}
_FROM_ITS_OWN_COPY = {
    # The state of the two files, and whether the arming is refused.
    "segment-launch": ("the-main-checkouts-alone", True),
    "pin-break": ("the-main-checkouts-alone", True),
    "segment-launch-in-both-files": ("both-alike", True),
    "segment-launch-from-a-copy-linked-into-the-worktree": ("the-main-checkouts-alone", True),
    "segment-launch-beside-a-main-checkout-with-no-copy": ("the-main-checkouts-alone", True),
    "segment-launch-in-its-own-file-alone": ("the-worktrees-own-alone", False),
    "first-launch": ("the-main-checkouts-alone", True),
}


@pytest.mark.parametrize("case", list(_FROM_ITS_OWN_COPY))
def test_no_arming_of_the_main_checkouts_file_from_a_worktrees_copy(case, launch_repository, tmp_path):
    """Once the worktree is removed, a guard whose script lay there cannot start, and refuses every call of the main checkout."""
    state, refused = _FROM_ITS_OWN_COPY[case]
    installed = Path(".claude") / "skills" / "ultracode-goal"
    scripts = _copy_of_scripts(launch_repository.repo / installed)
    shutil.rmtree(scripts / ".ruff_cache", ignore_errors=True)
    _git_helper().commit(launch_repository.repo, "Sample install of the skill")
    if case == "first-launch":
        worktree, _seen = _unpinned(launch_repository, tmp_path, _with_ucg(_KEPT, *_of_8x(str(scripts.parent))), None)
        paths, records = (launch_repository.repo / _SETTINGS, worktree / _SETTINGS), launch_repository.state_base
    else:
        world = _Linked(launch_repository, tmp_path, scripts)
        world.put(state)
        worktree, paths, records = world.worktree.checkout, (world.mains, world.own), world.state_root / "segments"
        [entry] = [entry for name, entry in _ENTRIES.items() if case.startswith(name)]
        _append(world.state_root / "resolve" / "step-log.jsonl", {"entry": entry, "written_at": _DECLARED, "segment": world.record().parent.name})
    own_copy = worktree / installed
    if "linked-into" in case:
        shutil.move(own_copy, tmp_path / "sample-linked-copy")
        own_copy.symlink_to(tmp_path / "sample-linked-copy")
    if "with-no-copy" in case:
        shutil.move(scripts.parent, tmp_path / "sample-taken-away")

    def held() -> list:
        return [path.read_bytes() if path.exists() else None for path in [*paths, *sorted(records.rglob("*.jsonl"))]]

    def launched_from(copy: Path) -> subprocess.CompletedProcess:
        done = launch_repository.run(script=copy / "scripts" / "preflight_check.py", project_root=worktree)
        assert "Traceback" not in done.stderr, done.stderr
        return done

    before, done = held(), launched_from(own_copy)
    if not refused:
        assert done.returncode == 0 and str(own_copy) in _commands(paths[1])[0] and paths[0].read_bytes() == before[0], done.stderr
        return
    said = _words(done.stderr)
    assert done.returncode == 1 and held() == before, done.stderr
    assert f"made in the linked worktree {worktree}, this launch would arm {paths[0]}" in said and f"of {own_copy}, a skill copy inside" in said, said
    main = launch_repository.repo / installed
    if "with-no-copy" in case:
        assert f"The way on: the main checkout, {os.path.realpath(launch_repository.repo)}, holds no copy of the skill" in said, said
        return
    assert f"The way on: make the same call from the main checkout's copy, with {os.path.realpath(main)} in the place of {own_copy}." in said, said
    # The way on, taken.
    again = launched_from(Path(os.path.realpath(main)))
    assert again.returncode == 0 and json.loads(again.stdout)["launch"]["segment"], again.stderr
    assert all(str(worktree) not in command for command in _commands(paths[0])) and _commands(paths[0]) != []


# ---------------------------------------------------------------------------
# The one function: which files, which of them holds the hooks, and what is written
# ---------------------------------------------------------------------------


def _made_up(start: str) -> tuple[str, str]:
    """UCG's two commands on the start path `start`, in a skill copy and a repository that are nowhere."""
    return tuple(_kernel_form(start, hook, "/sample common/.git", Path("/sample/skill/scripts")) for _, hook in _HOOKS)


_A, _B = _made_up("/sample/python3"), _made_up("/sample/other/python3")
_ARMED, _OTHERS = _with_ucg(_KEPT, *_A), _with_ucg(_ITS_OWN, *_B)
_CUT = f"{_A[0]} 'sample"
# What the main checkout's file and the worktree's own hold, None for an absent one; the state; the file that is read; those an
# arming writes, in their order.
_PAIRS = {
    "no-file-of-its-own": (_ARMED, None, "main", "mains", ("mains",)),
    "an-own-file-with-no-hook": (_ARMED, {"model": "sample"}, "main", "mains", ("mains",)),
    "an-own-file-with-another-hook": (_ARMED, _ITS_OWN, "main", "mains", ("mains",)),
    "the-own-file-and-no-main-one": (None, _ARMED, "own", "own", ("own",)),
    "the-own-file-and-a-main-one-with-another-hook": (_KEPT, _ARMED, "own", "own", ("own",)),
    "the-same-in-both": (_ARMED, _with_ucg(_ITS_OWN, *_A), "alike", "mains", ("own", "mains")),
    "the-same-quoted-another-way": (_ARMED, _with_ucg(_ITS_OWN, *map(_quoted_whole, _A)), "alike", "mains", ("own", "mains")),
    "fewer-of-the-same": (_ARMED, _with_guards(_A[0]), "alike", "mains", ("own", "mains")),
    "a-text-the-shell-cannot-split-in-both": (_with_guards(_CUT), _with_guards(_CUT), "alike", "mains", ("own", "mains")),
    "others": (_ARMED, _OTHERS, "different", "mains", ("mains",)),
    "the-same-and-one-more": (_ARMED, _with_guards(_A[0], _B[0]), "different", "mains", ("mains",)),
    "more-in-the-main-one-and-another": (_with_guards(_A[0], _B[0]), _with_guards(_made_up("/sample/third/python3")[0]), "different", "mains", ("mains",)),
    "the-same-under-another-event": (_ARMED, _with_guards(_A[0], event="Stop"), "different", "mains", ("mains",)),
    "a-text-the-shell-cannot-split-in-one": (_ARMED, _with_guards(_CUT), "different", "mains", ("mains",)),
    "no-file": (None, None, "neither", "own", ("own",)),
    "no-hook-in-either": (_KEPT, _ITS_OWN, "neither", "own", ("own",)),
}
# What names a hook script of UCG's in a place no hook item stands in, by Claude Code's shape of the file.
_NO_ITEM = {
    "hooks-that-are-a-list": {"hooks": [_GUARD]},
    "an-event-that-is-an-object": {"hooks": {"PreToolUse": {"command": _GUARD}}},
    "a-group-that-is-a-text": {"hooks": {"PreToolUse": [_GUARD]}},
    "an-event-that-is-a-number": {"hooks": {"PreToolUse": 1, "Stop": [{"hooks": 1}]}, "command": _GUARD},
    "items-that-are-a-text": {"hooks": {"PreToolUse": [{"hooks": _GUARD}]}},
    "an-item-that-is-a-text": {"hooks": {"PreToolUse": [{"hooks": [_GUARD]}]}},
    "a-command-that-is-a-list": {"hooks": {"PreToolUse": [{"hooks": [{"command": [_GUARD]}]}]}},
    "a-command-under-another-key": {"hooks": {"PreToolUse": [{"command": _GUARD, "hooks": [{"type": _GUARD}]}]}},
}


def _repository(tmp_path: Path) -> Path:
    """A repository with one commit, at its real path."""
    repo = _git_helper().init(Path(os.path.realpath(tmp_path)) / "sample-repository")
    (repo / "sample.txt").write_text("sample\n", encoding="utf-8")
    _git_helper().commit(repo, "Sample start")
    return repo


def _worktree_of(repo: Path, name: str = "sample-worktree") -> Path:
    worktree = repo.parent / name
    _git_helper().git(repo, "worktree", "add", "-q", "--detach", str(worktree))
    return worktree


def _two(tmp_path: Path, mains, own, place: str = "") -> tuple[Path, Path]:
    """The local settings files of a main checkout and of a linked worktree of it, for a project at `place` below the top
    of each, holding `mains` and `own`, None for an absent one."""
    repo = _repository(tmp_path)
    paths = tuple(checkout / place / _SETTINGS for checkout in (repo, _worktree_of(repo)))
    for path, held in zip(paths, (mains, own)):
        if held is not None:
            _write(path, held)
    return paths


def _root(path: Path) -> Path:
    """The project root whose local settings file is at `path`."""
    return path.parents[1]


@pytest.mark.parametrize("place", ["", "sample-project/sample-part"], ids=["at-the-top", "below-the-top"])
@pytest.mark.parametrize("case", [*_PAIRS, *_NO_ITEM])
def test_the_files_of_a_checkout(case, place, tmp_path):
    held, own_held, state, read, written = _PAIRS.get(case) or (_ARMED, _NO_ITEM[case], "main", "mains", ("mains",))
    mains, own = _two(tmp_path, held, own_held, place)
    if place:
        # What the tops hold is no answer for a project below them.
        for path in (mains, own):
            _write(Path(str(path).replace(f"{place}/", "")), _OTHERS if path == own else _with_guards("echo guard_pretooluse.py"))
    layers, named = _lib("settings_layers"), {"mains": mains, "own": own}
    files = layers.local_files(_root(own))
    assert files == ((mains, own), state, named[read], tuple(named[name] for name in written), ())
    assert files.root == _root(named[read])
    assert files.there == (tuple(path for path in (mains, own) if path.exists()) or (own,))
    assert bool(layers.two_guards(files)) is (state == "different")
    # A session of the main checkout reads its own file alone, whatever the worktree's holds.
    alone = layers.local_files(_root(mains))
    assert alone[:4] == ((mains,), "own" if layers._ucg_commands(held or {}) else "neither", mains, (mains,))
    # The same through a link that leads to the project from a folder of no repository.
    outside = tmp_path / "sample-outside"
    outside.symlink_to(_root(own))
    through = layers.local_files(outside)
    assert (through.files, through.state) == ((mains, outside / _SETTINGS), state)
    # The pin names the file it hashed by the same choice.
    assert _lib("pin_common").input_path(_root(own), _lib("pin_common").LOCAL_SETTINGS, "") == named[read]


def _outside(tmp_path: Path) -> Path:
    return tmp_path


def _a_git_file(text: str):
    def made(tmp_path: Path) -> Path:
        (tmp_path / "sample-checkout").mkdir()
        (tmp_path / "sample-checkout" / ".git").write_text(text, encoding="utf-8")
        return tmp_path / "sample-checkout"

    return made


def _a_git_file_no_one_reads(tmp_path: Path) -> Path:
    if os.geteuid() == 0:
        pytest.skip("the superuser reads a file whatever its mode is")
    root = _a_git_file("sample\n")(tmp_path)
    (root / ".git").chmod(0)
    return root


def _a_submodule(tmp_path: Path) -> Path:
    repo, part = _repository(tmp_path), _git_helper().init(tmp_path / "sample-part")
    (part / "part.txt").write_text("sample\n", encoding="utf-8")
    _git_helper().commit(part, "Sample part")
    _git_helper().git(repo, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(part), "sample-part")
    return repo / "sample-part"


def _of_a_bare_repository(tmp_path: Path) -> Path:
    bare = tmp_path / "sample-bare.git"
    _git_helper().git(_repository(tmp_path), "clone", "-q", "--bare", ".", str(bare))
    return _worktree_of(bare)


def _with_a_separate_git_dir(tmp_path: Path, name: str = "sample.git") -> Path:
    checkout = tmp_path / "sample-checkout"
    (tmp_path / name).parent.mkdir(exist_ok=True)
    _git_helper().git(_repository(tmp_path), "clone", "-q", f"--separate-git-dir={tmp_path / name}", ".", str(checkout))
    return checkout


# Each layout with one local settings file: the project root in it.
_LAYOUTS = {
    "the-main-checkout": _repository,
    "a-folder-below-the-top-of-the-main-checkout": lambda tmp_path: _repository(tmp_path) / "sample-project",
    "outside-a-repository": _outside,
    "a-git-file-that-names-no-git-dir": _a_git_file("sample\n"),
    "a-git-file-that-cannot-be-read": _a_git_file_no_one_reads,
    "a-git-file-whose-git-dir-is-gone": _a_git_file("gitdir: /sample/nowhere/.git/worktrees/sample\n"),
    "a-submodule": _a_submodule,
    "a-worktree-of-a-bare-repository": _of_a_bare_repository,
    "a-checkout-with-a-separate-git-dir": _with_a_separate_git_dir,
    "a-checkout-with-a-separate-git-dir-named-as-the-usual-one": lambda tmp_path: _with_a_separate_git_dir(tmp_path, "sample-place/.git"),
    "a-worktree-of-one-with-a-separate-git-dir": lambda tmp_path: _worktree_of(_with_a_separate_git_dir(tmp_path)),
}


@pytest.mark.parametrize("held", ["ucgs-hooks", "none"])
@pytest.mark.parametrize("layout", _LAYOUTS)
def test_one_file_where_there_is_one(layout, held, tmp_path):
    tmp_path = Path(os.path.realpath(tmp_path))
    root = _LAYOUTS[layout](tmp_path)
    own = root / _SETTINGS
    if held == "ucgs-hooks":
        _write(own, _ARMED)
    # A file in each folder around it, which would answer otherwise.
    for folder in {tmp_path, tmp_path / "sample-place", *(git.parent for git in tmp_path.rglob("*.git"))} - {root}:
        _write(folder / _SETTINGS, _OTHERS)
    files = _lib("settings_layers").local_files(root)
    assert files == ((own,), "own" if held == "ucgs-hooks" else "neither", own, (own,), ()) and files.root == root


# Each way the two paths lead to one file, of which `mains` and `own` are the two: how the link is made.
_LINKS = {
    "the-worktrees-folder-a-link": lambda mains, own: own.parent.symlink_to(mains.parent),
    "the-worktrees-file-a-link": lambda mains, own: _link(own, mains),
    "the-main-checkouts-file-a-link": lambda mains, own: (_write(own, _read(mains)), mains.unlink(), mains.symlink_to(own)),
    "the-main-checkouts-folder-a-link": lambda mains, own: (mains.parent.rename(own.parent), mains.parent.symlink_to(own.parent)),
}


def _link(path: Path, target: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.symlink_to(target)


@pytest.mark.parametrize("case", _LINKS)
def test_one_file_behind_two_paths(case, tmp_path):
    mains, own = _two(tmp_path, _ARMED, None)
    _LINKS[case](mains, own)
    links = {path: os.readlink(path) for path in (mains, mains.parent, own, own.parent) if path.is_symlink()}
    assert len(links) == 1 and mains.samefile(own)
    layers, steps = _lib("settings_layers"), _lib("launch_steps")
    target = Path(os.path.realpath(mains))
    assert layers.local_files(_root(own)) == ((mains,), "own", mains, (target,), ())
    armed = steps.arm(_root(own), "/sample common/.git", "/sample/new/python3", None, "/sample/skill")
    assert (armed["settings"], armed["written"]) == (str(mains), [str(target)])
    # The link is still one, and leads to the file that was armed, whose other keys are what they were.
    assert {path: os.readlink(path) for path in links} == links and not target.is_symlink()
    assert (_commands(own), _commands(mains, "Stop", _STOP)) == ([_made_up("/sample/new/python3")[0]], [_made_up("/sample/new/python3")[1]])
    assert _without_ucg(_read(own)) == {**_KEPT, "permissions": {"allow": [_APPROVED, _rule("/sample/new/python3")]}}


@pytest.mark.parametrize("case", ["a-link-that-leads-nowhere", "one-file-under-two-names", "the-only-file-a-link"])
def test_a_link_that_makes_no_one_file(case, tmp_path):
    mains, own = _two(tmp_path, _ARMED, None)
    if case == "the-only-file-a-link":
        # One path, whatever it leads to: an arming writes a file of the checkout's own in the link's place, as it did.
        mains.rename(tmp_path / "sample-kept.json")
        mains.symlink_to(tmp_path / "sample-kept.json")
        assert _lib("settings_layers").local_files(_root(mains)) == ((mains,), "own", mains, (mains,), ())
        return
    own.parent.mkdir()
    if case == "a-link-that-leads-nowhere":
        # It holds no hook, and something stands there all the same.
        own.symlink_to(tmp_path / "sample-nowhere")
        files = _lib("settings_layers").local_files(_root(own))
        assert files == ((mains, own), "main", mains, (mains,), ()) and files.there == (mains, own)
        return
    # Two names of one file on the disk are two files: each is written, through a new file of its own.
    os.link(mains, own)
    assert _lib("settings_layers").local_files(_root(own)) == ((mains, own), "alike", mains, (own, mains), ())


_FOLDER_IN_PLACE = {"a-folder": (Path.mkdir, "it is no regular file"), "nested-too-deep": (lambda path: path.write_text("[" * 200_000, encoding="utf-8"), None)}


@pytest.mark.parametrize("beside", ["ucgs-hooks-in-the-other", "none-in-the-other", "no-other-file"])
@pytest.mark.parametrize("side", ["its-own-file", "the-main-checkouts"])
@pytest.mark.parametrize("kind", [*_UNREAD, *_FOLDER_IN_PLACE])
def test_a_file_that_does_not_read(kind, side, beside, tmp_path):
    make, why = {**_UNREAD, **_FOLDER_IN_PLACE}[kind]
    if kind == "no-permission" and os.geteuid() == 0:
        pytest.skip("the superuser reads a file whatever its mode is")
    other = {"ucgs-hooks-in-the-other": _ARMED, "none-in-the-other": _KEPT, "no-other-file": None}[beside]
    mains, own = _two(tmp_path, other, None) if side == "its-own-file" else _two(tmp_path, None, other)
    path = own if side == "its-own-file" else mains
    path.parent.mkdir(exist_ok=True)
    make(path)
    before = {each: each.read_bytes() if each.is_file() and os.access(each, os.R_OK) else None for each in (mains, own)}
    with summary_records.within(20):
        files = _lib("settings_layers").local_files(_root(own))
        [(unread, said)] = files.unread
        assert unread == path and said and why in (said, None)
        # What it holds is not known, so neither is what to write; the main checkout's is the one read where it may hold them.
        read = mains if path == mains or other == _ARMED else own
        assert files[:4] == ((mains, own), "untold", read, ())
        steps = _lib("launch_steps")
        with pytest.raises(steps.ArmingError) as refused:
            steps.arm(_root(own), "/sample common/.git", "/sample/python3")
    assert f"UCG cannot arm its hooks in {path}: " in str(refused.value)
    assert {each: each.read_bytes() if each.is_file() and os.access(each, os.R_OK) else None for each in (mains, own)} == before


def test_every_file_is_read_before_one_is_written(tmp_path):
    """The main checkout's file, the last one written, holds the hooks and an allow list no arming can add a rule to."""
    mains, own = _two(tmp_path, {**_ARMED, "permissions": {"allow": "sample"}}, _with_ucg(_ITS_OWN, *_A))
    layers, steps = _lib("settings_layers"), _lib("launch_steps")
    assert layers.local_files(_root(own)).written == (own, mains)
    before = (mains.read_bytes(), own.read_bytes())
    with pytest.raises(steps.ArmingError, match="its permissions.allow is no list of strings") as refused:
        steps.arm(_root(own), "/sample common/.git", "/sample/new/python3")
    assert str(mains) in str(refused.value) and (mains.read_bytes(), own.read_bytes()) == before


# ---------------------------------------------------------------------------
# What the other readers make of each state
# ---------------------------------------------------------------------------

_NOT_IN_THE_FORM = "in the form a segment launch arms them in, so no guard wrote a handoff slot for this launch"


_LAUNCHED_IN = (
    "both-different",
    "both-different-and-the-main-checkouts-in-no-form",
    "the-main-checkouts-alone-in-no-form",
    "the-worktrees-own-alone",
    "the-worktrees-own-alone-in-no-form",
    "a-worktree-the-record-names-in-no-form",
)


@pytest.mark.parametrize("case", _LAUNCHED_IN)
def test_the_launchs_message(case, linked):
    here = os.path.realpath(linked.worktree.root)
    if case.startswith(("both-different", "the-worktrees-own-alone")):
        linked.put(case.removesuffix("-in-no-form").removesuffix("-and-the-main-checkouts"))
    if case == "a-worktree-the-record-names-in-no-form":
        # The one launch on record is the worktree's: the main checkout's file is armed, and no entry names that checkout.
        first = linked.record().parent
        linked.launched_again("boundary-declaration")
        shutil.rmtree(first)
    if case.endswith("in-no-form"):
        armed = linked.own if case.startswith("the-worktrees-own-alone") else linked.mains
        _write(armed, _with_ucg(_read(armed), *(_eight_x_command(hook) for _, hook in _HOOKS)))
    err = linked.called(shlex.split(linked.command(linked.of_epic("62"))), guards=[]).err
    first = _words(err).split(" UltraCode-Goal: ")[0]
    # The two guards are told where there are two, with the way out, and first.
    assert (_WAY_OUT in first and str(linked.own) in first) is case.startswith("both-different"), err
    assert first.startswith("UltraCode-Goal: In a linked worktree Claude Code runs the hooks of both") is case.startswith("both-different")
    assert "handoff slot" in err
    if not case.endswith("in-no-form"):
        assert "not armed" not in err and "rearm.py" not in err
        return
    assert f"UCG's hooks are not armed in {linked.mains} or in {linked.own} {_NOT_IN_THE_FORM}" in first, err
    if case.startswith("the-worktrees-own-alone"):
        # The record names the main checkout alone as armed.
        assert f"start Claude Code and the run in {linked.main.checkout}, the checkout a segment launch armed" in first, err
        return
    assert f"rearm.py, typed in {here} in a terminal outside the session" in first and "start Claude Code" not in first, err


_WRITERS = {"the-main-checkouts-alone": True, "the-worktrees-own-alone": True, "both-alike": True, "both-different": False, "neither": False}


_NO_WRITER = ("a-file-that-does-not-read", "both-alike-and-one-on-one-tool-alone", "hooks-off-in-one", "seeded-both-alike-and-the-start-path-gone")


@pytest.mark.parametrize("case", [*_WRITERS, *_NO_WRITER])
def test_the_writer_of_a_slot(case, linked, monkeypatch):
    """Whether a session opened in the worktree can answer a step, which a refusal names the checkout by. The seeded case
    is the two files alike with a guard that cannot start."""
    linked.put(case if case in _WRITERS else "both-alike")
    if case == "a-file-that-does-not-read":
        _write(linked.own, {})
        linked.own.write_text("{", encoding="utf-8")
    elif case == "both-alike-and-one-on-one-tool-alone":
        settings = _read(linked.own)
        settings["hooks"]["PreToolUse"][-1]["matcher"] = "Bash"
        _write(linked.own, settings)
    elif case == "hooks-off-in-one":
        _write(linked.own, {**_read(linked.own), "disableAllHooks": True})
    elif case.startswith("seeded"):
        os.unlink(linked.start)
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(linked.fixture.state_base))
    steps = _lib("launch_steps")
    assert steps._armed_guard_writes_slots(linked.worktree.root, linked.common) is _WRITERS.get(case, False)
    named = steps.slot_writer(linked.common, [linked.worktree.root])
    if _WRITERS.get(case, False):
        assert named == str(linked.worktree.root)
    elif case != "neither" and not case.startswith("seeded"):
        # The main checkout's own session reads its own file alone, whose guard writes a slot.
        assert named == str(linked.main.root)


# What the main checkout's file, the worktree's own and its project file hold under `disableAllHooks`, None for a file that
# holds no such key and "absent" for no file; and whether the hooks of the worktree are off.
_SWITCHES = {
    "on-in-the-main-checkouts": (True, None, None, True),
    "on-in-its-own": (None, True, None, True),
    "on-in-one-and-off-in-the-other": (True, False, None, True),
    "off-in-one-and-on-in-the-other": (False, True, None, True),
    "off-in-the-main-checkouts-over-the-project-file": (False, None, True, False),
    "off-in-its-own-over-the-project-file": (None, False, True, False),
    "in-the-project-file-alone": (None, None, True, True),
    "in-the-project-file-with-no-local-one": ("absent", "absent", True, True),
    "in-none": (None, None, None, False),
    "on-in-its-own-beside-one-that-does-not-read": ("unread", True, None, True),
    "in-the-project-file-beside-one-that-does-not-read": ("unread", None, True, True),
}


@pytest.mark.parametrize("case", [*_SWITCHES, "seeded-another-key-looked-for"])
def test_the_hooks_are_off_where_one_file_says_so(case, tmp_path, monkeypatch):
    if case.startswith("seeded"):
        # The module looking for another key finds the hooks on where they are off.
        monkeypatch.setattr(_lib("settings_layers"), "_EVERY_HOOK_OFF", "sampleKey")
        *values, off = *_SWITCHES["on-in-its-own"][:-1], False
    else:
        *values, off = _SWITCHES[case]
    mains, own = _two(tmp_path, None, None)
    for path, value in zip((mains, own, own.with_name("settings.json")), values):
        if value == "absent":
            continue
        _write(path, {"model": "sample"} if value in (None, "unread") else {"disableAllHooks": value})
        if value == "unread":
            path.write_text("{", encoding="utf-8")
    assert _lib("settings_layers").hooks_disabled(_root(own)) is off


@pytest.mark.parametrize("case", ["its-own-file", "the-main-checkouts", "a-list-that-is-none", "no-file-of-its-own"])
def test_approvals_where_a_file_does_not_read(case, linked):
    """What was approved since the launch is not known where one of the two files does not read, and that file is named; a
    file that is not there takes nothing from the other's list."""
    _allowing(linked.own, _HERE)
    if case == "a-list-that-is-none":
        # A launch that writes the main checkout's file alone takes its list for its baseline, and arms.
        _write(linked.own, {"permissions": {"allow": "sample"}})
        assert linked.launched_again("boundary-declaration")["reason"] == "boundary-re-pin"
        entries = [json.loads(line) for line in linked.record().read_text(encoding="utf-8").splitlines()]
        [held] = [entry["permissions_allow"] for entry in entries if entry["entry"] == "launch"]
        assert held == [_APPROVED, _rule(entries[-1].get("start_path") or linked.start)]
    elif case == "no-file-of-its-own":
        linked.own.unlink()
        _allowing(linked.mains, _APPROVED, _rule(linked.start), _FIRST_SAVED)
    else:
        (linked.own if case == "its-own-file" else linked.mains).write_text("{", encoding="utf-8")
    seen = linked.started_by(linked.guard_command)
    check = seen.out["checks"]["saved_approvals"]
    if case == "no-file-of-its-own":
        assert (check["paths"], check["added"], check["removed"], check["unread"]) == ([str(linked.mains)], [_FIRST_SAVED], [], None)
        return
    assert check["paths"] == [str(linked.mains), str(linked.own)] and (check["added"], check["removed"]) == (None, None)
    named = linked.mains if case == "the-main-checkouts" else linked.own
    assert check["unread"].startswith(f"{named}: "), check


_OVER = [f"{arming}-over-{side}" for arming in ("rearm", "segment-launch") for side in ("its-own-file", "the-main-checkouts")]


@pytest.mark.parametrize("case", [*_OVER, "seeded-segment-launch-over-its-own-file-that-reads"])
def test_no_arming_over_a_file_that_does_not_read(case, linked):
    linked.put("both-alike")
    arming, side = case.removeprefix("seeded-").removesuffix("-that-reads").split("-over-")
    path = linked.own if side == "its-own-file" else linked.mains
    path.write_text("{}" if case.startswith("seeded") else "{", encoding="utf-8")
    before, record = linked.held(), linked.record().read_bytes()
    if arming == "rearm":
        os.unlink(linked.start)
        done = linked.rearmed(env=_with_found(linked.fixture, linked.tmp_path, _without_run_values(linked.fixture.env))[0])
    else:
        _append(linked.state_root / "resolve" / "step-log.jsonl", {"entry": "boundary-declaration", "written_at": _DECLARED, "segment": linked.segment})
        done = linked.fixture.run(script=linked.scripts / "preflight_check.py", project_root=linked.worktree.root)
    refused = (done.returncode, done.stdout) == (1, "") and f"UCG cannot arm its hooks in {path}: it is no JSON" in _words(done.stderr)
    untouched = linked.held() == before and linked.record().read_bytes() == record and len(list((linked.state_root / "segments").iterdir())) == 1
    assert "Traceback" not in done.stderr and (refused, untouched) == ((False, False) if case.startswith("seeded") else (True, True)), done


def test_a_relaunch_after_a_launch_that_stopped(linked, tmp_path):
    """A launch in the worktree that armed both files on another interpreter, and stopped there, changed no pinned input but
    UCG's own hooks, by the file the pin hashed: the next one needs no ruling."""
    if os.geteuid() == 0:
        pytest.skip("the superuser writes in a folder whatever its mode is")
    linked.put("both-alike")
    linked.record().unlink()
    env, found = _with_found(linked.fixture, tmp_path, linked.fixture.env)
    segments = linked.state_root / "segments"
    given = {"script": linked.scripts / "preflight_check.py", "project_root": linked.worktree.root, "env": env}
    segments.chmod(0o555)
    try:
        stopped = linked.fixture.run(**given)
    finally:
        segments.chmod(0o755)
    assert stopped.returncode == 1 and _commands(linked.mains) == _commands(linked.own) == [linked.of(start=str(found))[0]], stopped.stderr
    again = linked.fixture.run(**given)
    assert again.returncode == 0 and json.loads(again.stdout)["launch"]["segment"], again.stderr


# ---------------------------------------------------------------------------
# What rearm.py says there
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("state", ["both-alike", "both-different", "the-main-checkouts-alone", "the-worktrees-own-alone"])
def test_rearm_in_a_worktree(state, linked, tmp_path):
    """Where the hooks are sound it refuses, naming the file it judged; where the start path is gone it shows what it will
    write before the word. In both it says of two guards that there are two, and says nothing of them elsewhere."""
    linked.put(state)
    before, judged = linked.held(), linked.own if state == "the-worktrees-own-alone" else linked.mains
    sound = linked.rearmed()
    said = _words(sound.stderr)
    assert sound.returncode == 1 and "the hooks are sound" in said and str(judged) in said, sound.stderr
    assert (_WAY_OUT in said and str(linked.own) in said) is (state == "both-different"), said
    assert linked.held() == before
    env, _found = _with_found(linked.fixture, tmp_path, _without_run_values(linked.fixture.env))
    os.unlink(linked.start)
    done = linked.rearmed(env=env)
    assert done.returncode == 0, done.stderr
    shown, closing = _words(done.stderr).split("Before it writes anything, here is what it found.")
    files = " and in ".join(str(getattr(linked, name)) for name in _WRITTEN[state])
    assert f"re-arms UCG's hooks in {files}: " in shown, shown
    assert json.loads(done.stdout)["rearmed"]["written"] == files.split(" and in ")
    assert ("It leaves the worktree's own file as it is. In a linked worktree" in closing) is (state == "both-different"), closing
    assert closing.count(_WAY_OUT) == (2 if state == "both-different" else 0), closing


_WORKED_ON = (
    "a-launch-of-another-worktree-armed",
    "in-the-form-of-the-8.x-releases",
    "in-the-form-of-the-8.x-releases-in-a-checkout-no-entry-names",
    "a-main-checkouts-file-that-does-not-read",
    "no-hook-in-either-file",
    "a-checkout-on-record-that-runs-no-hook",
)


@pytest.mark.parametrize("case", [*_WORKED_ON, "seeded-no-hook-in-either-file-and-an-entry-that-names-it"])
def test_the_folder_rearm_works_on(case, linked, tmp_path):
    """The worktree it is typed in, where the main checkout's hooks run there: whatever checkout the records name as armed
    where they pass this repository's common dir, and in any form, or where that file does not read, where the records name
    the main checkout. With no hook in either file it works on none, but in a checkout an entry names."""
    typed_in, written = linked.worktree.root, [str(linked.mains)]
    armed_checkout = linked.main.checkout
    if case in ("a-launch-of-another-worktree-armed", "in-the-form-of-the-8.x-releases-in-a-checkout-no-entry-names"):
        first = linked.record().parent
        linked.launched_again("boundary-declaration")
        shutil.rmtree(first)
        typed_in, armed_checkout = _worktree_of(linked.main.checkout, "sample-other-worktree"), linked.worktree.checkout
        if case == "a-launch-of-another-worktree-armed":
            os.unlink(linked.start)
        else:
            linked.broken()
    elif case == "a-checkout-on-record-that-runs-no-hook":
        # The records name the main checkout and the worktree, and the worktree's own file alone holds the hooks.
        _append(linked.record(), {"entry": "rearm", "armed_checkout": str(typed_in), "armed_place": ".", "skill_root": str(linked.scripts.parent)})
        linked.put("the-worktrees-own-alone")
        typed_in, armed_checkout = _worktree_of(linked.main.checkout, "sample-other-worktree"), linked.worktree.checkout
    elif case == "in-the-form-of-the-8.x-releases":
        linked.broken()
    elif case == "a-main-checkouts-file-that-does-not-read":
        linked.mains.write_text("{", encoding="utf-8")
    else:
        linked.put("neither")
        if case.startswith("seeded"):
            _append(linked.record(), {"entry": "rearm", "armed_checkout": str(typed_in), "armed_place": ".", "skill_root": str(linked.scripts.parent)})
            written = [str(linked.own)]
    before = linked.held()
    env, _found = _with_found(linked.fixture, tmp_path, _without_run_values(linked.fixture.env))
    done = _rearm(linked.fixture, script=linked.scripts / "rearm.py", cwd=typed_in, answer=_TYPED, env=env)
    said = _words(done.stderr)
    elsewhere = f"UCG's hooks run in {armed_checkout}, the checkout a segment launch armed"
    refusals = {
        "in-the-form-of-the-8.x-releases-in-a-checkout-no-entry-names": elsewhere,
        "a-main-checkouts-file-that-does-not-read": f"UCG cannot arm its hooks in {linked.mains}: it is no JSON",
        "no-hook-in-either-file": (
            f"A segment launch armed UCG's hooks in {armed_checkout}, as the segment records name it, and no local settings file "
            "Claude Code reads there holds them now, or one does not read. The way out: type rearm.py again from that folder"
        ),
        "a-checkout-on-record-that-runs-no-hook": elsewhere,
    }
    if case in refusals:
        assert (done.returncode, done.stdout, linked.held()) == (1, "", before) and refusals[case] in said, done
        # It says that UCG's hooks run in a checkout only where they do.
        assert ("UCG's hooks run in" in said) is (refusals[case] == elsewhere), said
        return
    assert done.returncode == 0 and json.loads(done.stdout)["rearmed"]["written"] == written, done.stderr


@pytest.mark.parametrize("held", ["in-both", "in-the-main-checkouts-alone", "in-neither", "seeded-in-its-own-alone"])
def test_no_witness_names_the_files_of_a_worktree(held, launch_repository, tmp_path):
    """On a repository no launch pinned, the files to take an 8.x release's hooks out of by hand. The seeded case holds them
    in a file where the case with none holds none."""
    fixture, eight_x = launch_repository, _of_8x("/sample/skill")
    worktree = _worktree_of(Path(os.path.realpath(fixture.repo)))
    mains, own = Path(os.path.realpath(fixture.repo)) / _SETTINGS, worktree / _SETTINGS
    _write(mains, _with_ucg(_KEPT, *eight_x) if held in ("in-both", "in-the-main-checkouts-alone") else _KEPT)
    _write(own, _with_ucg(_ITS_OWN, *eight_x) if held in ("in-both", "seeded-in-its-own-alone") else _ITS_OWN)
    done = _rearm(fixture, cwd=worktree)
    said = _words(done.stderr)
    assert done.returncode == 1 and "no 9.0.0 launch has pinned this repository" in said, done.stderr
    none = f"none from {worktree} up to the top of its checkout, {worktree}, holds"
    files = {"in-both": f"{mains} and from {own}", "in-the-main-checkouts-alone": mains, "seeded-in-its-own-alone": own}
    assert (none in said) is (held == "in-neither"), said
    assert held == "in-neither" or f"by hand from {files[held]}, outside the session" in said, said


@pytest.mark.parametrize("case", ["in-its-own-file", "in-the-main-checkouts", "seeded-an-item-whose-command-is-a-text"])
def test_an_item_no_arming_reads(case, linked, tmp_path):
    """A hook item of UCG's whose command is no text, in either of the two files a re-arm would write."""
    linked.put("both-alike")
    path = linked.mains if case == "in-the-main-checkouts" else linked.own
    settings = _read(path)
    command = linked.guard_command if case.startswith("seeded") else [_GUARD]
    settings["hooks"]["PreToolUse"].append({"matcher": "*", "hooks": [{"type": "command", "command": command}]})
    _write(path, settings)
    before = linked.held()
    os.unlink(linked.start)
    done = linked.rearmed(env=_with_found(linked.fixture, tmp_path, _without_run_values(linked.fixture.env))[0])
    refused = done.returncode == 1 and f"a PreToolUse hook item in {path} names {_GUARD} in a command that is no string" in _words(done.stderr)
    assert (refused, linked.held() == before) == ((False, False) if case.startswith("seeded") else (True, True)), done.stderr


@pytest.mark.parametrize("case", ["the-main-checkouts-alone", "both-alike", "both-different", "both-alike-and-the-start-path-gone"])
def test_rearm_in_a_worktree_of_a_folder_that_moved(case, launch_repository, tmp_path):
    """The main checkout moved, with the skill copy its hooks name, and git's own command put the worktree's pointer right.
    `rearm.py`, typed in the worktree, arms the files a launch there would arm, and an entry it writes names the main
    checkout."""
    state = case.removesuffix("-and-the-start-path-gone")
    world = _Linked(launch_repository, tmp_path, _copy_of_scripts(launch_repository.repo / ".claude" / "skills" / "ultracode-goal"))
    world.put(state)
    moved = tmp_path / "sample-elsewhere" / "repository"
    moved.parent.mkdir()
    world.main.checkout.rename(moved)
    moved = Path(os.path.realpath(moved))
    world.git(moved, "worktree", "repair")
    world.mains, before = moved / _SETTINGS, world.held()[1]
    scripts = moved / ".claude" / "skills" / "ultracode-goal" / "scripts"
    env, start, record = _without_run_values(world.fixture.env), world.start, world.record()
    entries = record.read_text(encoding="utf-8").splitlines()
    if case != state:
        env, start = _with_found(world.fixture, tmp_path, env)
        os.unlink(world.start)
    done = _rearm(world.fixture, script=scripts / "rearm.py", cwd=world.worktree.root, answer=_TYPED, env=env)
    assert done.returncode == 0, done.stderr
    added = [json.loads(line) for line in record.read_text(encoding="utf-8").splitlines()[len(entries) :]]
    assert [(entry["entry"], entry["armed_checkout"]) for entry in added] == ([] if case == state else [("rearm", str(moved))])
    written = [str(getattr(world, name)) for name in _WRITTEN[state]]
    assert f"re-armed UCG's hooks in {' and in '.join(written)} on " in _words(done.stderr), done.stderr
    # The commands name the copy that moved, and pass the common dir the pin still holds, whose records the guard reads.
    armed = _kernel_form(str(start), _GUARD, world.common, scripts)
    assert _commands(world.mains) == [armed] and (_commands(world.own) == [armed]) is (state == "both-alike")
    assert (world.own.read_bytes() if world.own.exists() else None) == before or state == "both-alike"
    assert _words(done.stderr).count(_WAY_OUT) == (2 if state == "both-different" else 0), done.stderr


# Each file that takes an approval while `rearm.py` waits for the word: the state of the two, and whether it writes that file.
_WHILE_IT_WAITS = {
    "the-main-checkouts": ("the-main-checkouts-alone", True),
    "its-own-file": ("both-alike", True),
    "its-own-file-that-it-leaves-as-it-is": ("the-main-checkouts-alone", False),
    "the-main-checkouts-in-a-folder-that-moved": ("the-main-checkouts-alone", True),
}


@pytest.mark.parametrize("case", list(_WHILE_IT_WAITS))
def test_an_approval_saved_while_rearm_waits(case, launch_repository, tmp_path):
    """A session of the main checkout, or of the worktree, saves an approval between what `rearm.py` shows and the word: it
    writes no file from what it read before, so the approval stays."""
    state, written = _WHILE_IT_WAITS[case]
    world = _Linked(launch_repository, tmp_path, _copy_of_scripts(launch_repository.repo / ".claude" / "skills" / "ultracode-goal"))
    world.put(state)
    scripts, env = world.scripts, _without_run_values(world.fixture.env)
    if case.endswith("that-moved"):
        moved = Path(os.path.realpath(tmp_path)) / "sample-elsewhere" / "repository"
        moved.parent.mkdir()
        world.main.checkout.rename(moved)
        world.git(moved, "worktree", "repair")
        world.mains, scripts = moved / _SETTINGS, moved / ".claude" / "skills" / "ultracode-goal" / "scripts"
    else:
        world.broken()
    changed = world.own if case.startswith("its-own") else world.mains
    process, master = _waiting_for_the_word(world.fixture, env, script=scripts / "rearm.py", cwd=world.worktree.root)
    try:
        _allowing(changed, *_read(changed).get("permissions", {}).get("allow", []) if changed.exists() else (), _FIRST_SAVED)
        before, record = world.held(), world.record().read_bytes()
        os.write(master, _TYPED.encode())
        _out, err = process.communicate(timeout=60)
    finally:
        os.close(master)
    said = _words(err.decode(errors="replace"))
    assert "Traceback" not in said, said
    assert _FIRST_SAVED in _read(changed)["permissions"]["allow"]
    if not written:
        assert process.returncode == 0 and changed.read_bytes() == before[1], said
        return
    assert process.returncode == 1 and (world.held(), world.record().read_bytes()) == (before, record), said
    assert f"the local settings file {changed} changed while it waited for the word rearm" in said, said
    assert "/scripts/rearm.py" in said.rpartition("The next step:")[2], said
    # The next step, taken.
    again = _rearm(world.fixture, script=scripts / "rearm.py", cwd=world.worktree.root, answer=_TYPED, env=env)
    assert again.returncode == 0 and _FIRST_SAVED in _read(changed)["permissions"]["allow"], again.stderr


# ---------------------------------------------------------------------------
# Where the guard says it
# ---------------------------------------------------------------------------

_SAYS = ("another-copy", "another-copy-by-a-dotted-path", "another-copy-where-no-record-holds-a-start-path")
_SAYS_NOTHING = (
    "its-own-copy-by-a-dotted-path",
    "a-folder-of-another-name",
    "another-copy-in-another-form",
    "another-copy-and-a-second-command",
    "another-copys-script-as-an-argument",
    "a-script-run-on-the-flags-by-itself",
)
# The last words of the deny of a kernel call, and what a guard has there that says them in every one.
_LAST_WORDS = (
    '            + _message_way("a kernel script")\n',
    f'            + "Where two guards refuse each other\'s scripts: {_WAY_OUT}. "\n            + _message_way("a kernel script")\n',
)


@pytest.mark.parametrize("case", [*_SAYS, *_SAYS_NOTHING, "seeded-said-in-every-deny"])
def test_where_the_guard_names_the_two(case, launch_repository, tmp_path):
    """The guard's deny of a kernel call says the way out of two guards where the call, in the kernel start form but for
    the skill copy it names, comes from the words of another guard's command, and in no other deny."""
    seeded = case.startswith("seeded")
    linked = _Linked(launch_repository, tmp_path, _kernel(tmp_path, _LAST_WORDS, script="hooks/guard_pretooluse.py") if seeded else _SCRIPTS)
    other = _copy_of_scripts(tmp_path / "sample-copy")
    given = linked.start_words()
    start, name, rest = given[0], Path(given[4]).name, given[5:]
    scripts = {
        "another-copy-by-a-dotted-path": other / "lib" / ".." / name,
        "its-own-copy-by-a-dotted-path": linked.scripts / ".." / linked.scripts.name / name,
        "a-folder-of-another-name": other.parent / "sample" / name,
    }
    flags = _KERNEL_FLAGS[::-1] if seeded or case == "another-copy-in-another-form" else _KERNEL_FLAGS
    words = [start, *flags, str(scripts.get(case, other / name)), *rest]
    if case == "another-copys-script-as-an-argument":
        words[4:5] = [str(other / "sample.py"), str(other / name)]
    elif case == "a-script-run-on-the-flags-by-itself":
        words = [str(linked.scripts / name), *flags]
    if case == "another-copy-where-no-record-holds-a-start-path":
        record = linked.record()
        entries = [{key: value for key, value in json.loads(line).items() if key != "start_path"} for line in record.read_text(encoding="utf-8").splitlines()]
        record.write_text("".join(f"{json.dumps(entry)}\n" for entry in entries), encoding="utf-8")
    command = f"{shlex.join(words)} && true" if case == "another-copy-and-a-second-command" else shlex.join(words)
    [guard] = linked.guards(linked.worktree)
    done = linked.session(linked.asked(command, linked.worktree.checkout, linked.worktree.session, hook=guard)).done
    said = _denied(_Seen(done.returncode, _printed(done.stdout)[-1], done.stderr))
    assert "G-kernel-form-02" in said and "The way out: " in said, said
    assert (_WAY_OUT in said) is ("two guards refuse each other's scripts" in said) is (seeded or case in _SAYS), said
    assert ("holds a readable segment record with a start path" in said) is case.endswith("holds-a-start-path"), said


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
