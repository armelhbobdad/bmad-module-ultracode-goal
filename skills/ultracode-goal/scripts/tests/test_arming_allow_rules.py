#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the allow rules the arming writes for the commands of `allowlist_commands`: one `Bash(<entry>:*)` for each
entry, in the same write as UCG's hooks, at a segment launch, at a pin break and in `rearm.py`.

- `test_launch_writes_a_rule_for_each_entry`: the whole settings file after a first
  launch, for entries of every kind of character, and the one write it is made in; the
  segment record, which holds the entries as they were given; the rules the report lists;
  and the next story start, which finds nothing wrong. Its two seeded cases are launches of a kernel that writes a
  rule no entry names, and of one that arms the hooks in a write of their own first.
- `test_each_arming_writes_the_recorded_entries`: a rule taken out by hand stands again
  after the next segment launch, pin break and re-arm, in a moved folder and in each file
  of a linked worktree too, from the entries the segment record holds.
- `test_launch_with_no_entries`: a segment launch whose run values hold no such key, or no
  list of texts under it, writes the kernel rule alone and says so in one line.
- `test_a_pin_break_and_a_re_arm_with_no_entries`: the same of the two other armings, with
  each source their entries come from.
- `test_run_values_no_launch_takes`: an entry that is empty or blank or holds a `*`, and a
  run value of any name with a lone surrogate, refused in one line that names it, with
  nothing written, whether the option holds it or the record;
  `test_an_allow_list_no_launch_takes`: the same of a settings file whose allow list holds
  one, in a line that names the file.
- `test_a_re_arm_shows_each_rule_before_the_word`: `rearm.py` lists the rules it will write,
  each on a line of its own, and writes none of them on another word.
- `test_an_arming_made_again_leaves_the_file_as_it_was`: byte for byte, also where an entry
  has the text of the kernel's own rule.
- `test_a_launch_that_stopped_once_it_armed_needs_no_ruling`: the rules an arming writes
  change nothing the pin holds.
- `test_the_rules_ucgs_arming_wrote`, `test_run_values_that_are_no_object_give_no_entry`:
  the rules the segment records tell as UCG's own, which the listings of saved approvals
  leave out, and those of no record that does not read.
- `test_each_reader_of_the_run_values_beside_the_entries`: every other reader of a segment
  record's run values, on a record that holds the entries beside the value it reads.

Every launch, pin break, re-arm and story start is a real one, on the shared launch
fixture and in a stand-in session, as `launched_run.py` says. Each script that arms runs
under an audit hook that writes down every change of a local settings file as it is made
(`_Watched`), so a file that held UCG's hooks for a moment without the rules shows. The
rules expected are written out, never built by the kernel's own function. Every name, key
and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest

import ucg_git
from launched_run import _SCRIPTS, _append, _copy_of_scripts, _Pinned, _stand_in
from test_broken_state import _common, _elsewhere
from test_moved_folder import _past_the_second_of
from test_pin_break import _change_a_pinned_input, _recorded, _segment_file
from test_pin_check import _passes
from test_rearm import _TYPED, _break, _kernel_form, _read, _rearm, _rule, _with_found, _without_run_values, _write
from test_resolve_write import _TAKEN, _by_hand, _declaration, _entries, _log
from test_run_beside_run import _kernel
from test_saved_approvals import _story_start
from test_worktree_settings_file import _Linked

_SETTINGS = Path(".claude") / "settings.local.json"
_GUARD, _STOP = "guard_pretooluse.py", "budget_stop.py"
_KEY = "allowlist_commands"
# The member of a launch's report, and of what `rearm.py` prints, that holds the line where no entry was found.
_LINE = "allowlist_commands_fallback"
_ENDS = (
    ", so the arming writes only the allow rule of UCG's own kernel calls, and Claude Code asks before the project's other "
    "commands where no other rule allows them."
)
# What the operator keeps in the file: approvals, one of them of the kernel start form for an interpreter no launch
# recorded, and a value under every other key UCG leaves alone.
_READS, _OPERATORS, _RUNS = "Read(//sample/**)", "Bash('/sample/operator python/python3' -I -S -B:*)", "Bash(sample-runs:*)"
_BEFORE = {
    "env": {"SAMPLE_VARIABLE": "sample"},
    "permissions": {
        "allow": [_READS, _OPERATORS, _RUNS],
        "deny": ["Read(//sample-private/**)"],
        "ask": ["Bash(sample-ask:*)"],
        "defaultMode": "default",
    },
    "hooks": {"PostToolUse": [{"matcher": "Edit", "hooks": [{"type": "command", "command": "echo sample-hook"}]}]},
}
_GIVEN, _RULES = ["sample-two --all", "sample-one"], ["Bash(sample-two --all:*)", "Bash(sample-one:*)"]
_OTHERS, _OTHER_RULES = ["sample-three", "sample-one"], ["Bash(sample-three:*)", "Bash(sample-one:*)"]
# Another run value, for an option or a record that holds values and not the key.
_ELSE = {"max_turns_per_story": 61}


# ---------------------------------------------------------------------------
# What the launches and the re-arms do, and what they leave
# ---------------------------------------------------------------------------

# Starts a script under an audit hook that writes down each change of a local settings file as it is made: what is
# renamed onto one, with what the new file holds, and anything else that opens one to write, links, removes or cuts it.
_DRIVER = """\
import json
import os
import runpy
import sys

TARGET, LOG = {target!r}, {log!r}
WRITES = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
OF_TWO = ("os.rename", "os.link", "os.symlink")


def told(event, args):
    if event not in (*OF_TWO, "open", "os.remove", "os.truncate"):
        return
    named = [each for each in args[: 2 if event in OF_TWO else 1] if not isinstance(each, int)]
    changed = [each for each in map(os.fsdecode, named) if os.path.basename(each) == "settings.local.json"]
    if not changed or (event == "open" and not args[2] & WRITES):
        return
    line = {{"file": os.path.realpath(changed[-1]), "how": event}}
    if event == "os.rename":
        with open(args[0], encoding="utf-8") as new:
            line["content"] = new.read()
    with open(LOG, "a", encoding="utf-8") as log:
        log.write(json.dumps(line) + "\\n")


sys.addaudithook(told)
sys.argv[0] = TARGET
runpy.run_path(TARGET, run_name="__main__")
"""


class _Watched:
    """The changes the scripts of the launch fixture `fixture` make in a local settings file: every start of preflight by
    `fixture.run` goes through a driver that writes them down, and so does each script `driver` is asked for."""

    def __init__(self, fixture, tmp_path: Path):
        self.folder, self.log, self._run = tmp_path / "sample-drivers", tmp_path / "sample-changes.jsonl", fixture.run
        self.folder.mkdir()
        self.done: list[subprocess.CompletedProcess] = []
        fixture.run = self.run

    def driver(self, script: Path) -> Path:
        path = self.folder / f"{len(list(self.folder.iterdir()))}-{script.name}"
        path.write_text(_DRIVER.format(target=str(script), log=str(self.log)), encoding="utf-8")
        return path

    def run(self, *, script: Path, **options) -> subprocess.CompletedProcess:
        self.done.append(self._run(script=self.driver(script), **options))
        return self.done[-1]

    def changes(self) -> list[tuple[str, str, str | None]]:
        """Each change since the last look, in order: the file, how it was changed, and what it held from then on."""
        lines = [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()] if self.log.exists() else []
        self.log.unlink(missing_ok=True)
        return [(line["file"], line["how"], line.get("content")) for line in lines]


def _pinned(fixture, tmp_path: Path, scripts: Path = _SCRIPTS, *, before: dict = _BEFORE, values: dict | None = None) -> tuple[_Pinned, _Watched]:
    """A repository pinned while its local settings file held `before`, by a launch given `values`, and what was changed."""
    _write(fixture.repo / _SETTINGS, before)
    watched = _Watched(fixture, tmp_path)
    return _Pinned(fixture, tmp_path, scripts, values=values), watched


def _armed(held: dict, start: str, common: Path, scripts: Path, rules: list[str]) -> str:
    """What a local settings file that held `held`, nothing of UCG's in it, holds once armed on the start path `start`: the
    whole text, with `rules` after every rule it held and the kernel's last."""
    guard, stop = (_kernel_form(start, hook, str(common), scripts) for hook in (_GUARD, _STOP))
    armed = {
        "PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": guard, "onFailure": "block"}]}],
        "Stop": [{"hooks": [{"type": "command", "command": stop}]}],
    }
    permissions = {**held["permissions"], "allow": [*held["permissions"]["allow"], *rules, _rule(start)]}
    return json.dumps({**held, "permissions": permissions, "hooks": {**held["hooks"], **armed}}, indent=2) + "\n"


def _write_problems(watched: _Watched, *files: tuple[Path, str]) -> list[str]:
    """What is wrong with the changes of the last arming, which has to write each of `files` once, in their order, its whole
    text at once: nothing stands in a file in between."""
    changes, problems = watched.changes(), []
    if any(path.read_text(encoding="utf-8") != text for path, text in files):
        problems.append("a file holds something else")
    if len(changes) != len(files):
        problems.append(f"{len(files)} files were changed {len(changes)} times")
    elif changes != [(os.path.realpath(path), "os.rename", text) for path, text in files]:
        problems.append("a change put something else in a file")
    return problems


def _once(watched: _Watched, *files: tuple[Path, str]) -> None:
    problems = _write_problems(watched, *files)
    assert problems == [], [path.read_text(encoding="utf-8") for path, _ in files]


def _armed_there(pinned: _Pinned, rules: list[str], held: dict = _BEFORE) -> tuple[Path, str]:
    """The settings file of `pinned`, and what it holds armed with `rules`."""
    return pinned.repo / _SETTINGS, _armed(held, pinned.start, _common(pinned), pinned.script.parent, rules)


def _named_again(pinned: _Pinned) -> None:
    """`pinned` calls the guard the last arming wrote, on the start path that one names."""
    [pinned.hook] = [item["command"] for group in _read(pinned.repo / _SETTINGS)["hooks"]["PreToolUse"] for item in group["hooks"]]
    pinned.start = shlex.split(pinned.hook)[0]


def _launch(pinned: _Pinned, values: dict | None = None, *, ruling: bool = False, **options) -> dict:
    """What the segment launch given `values` prints (no option where it is None), and nothing on stderr: the one that
    consumes a boundary declaration, or with `ruling` a pin break over a pinned input that changed."""
    if ruling:
        _change_a_pinned_input(pinned, 62)
        _recorded(pinned)
    else:
        _by_hand(pinned, json.dumps(_declaration(len(_entries(_log(pinned))) + 5)) + "\n")
    args = () if values is None else ("--workflow-values", json.dumps(values))
    given = {"kernel_form": True, "stdin": subprocess.DEVNULL, **options}
    done = pinned.fixture.run(script=pinned.script.with_name("preflight_check.py"), args=args, **given)
    assert (done.returncode, done.stderr) == (0, ""), done.stderr
    launch = json.loads(done.stdout)["launch"]
    assert launch["reason"] == ("pin-break" if ruling else "boundary-re-pin")
    pinned.segment = launch["segment"]
    _named_again(pinned)
    return launch


def _re_armed(pinned: _Pinned, watched: _Watched, broken: str = "hook-command-not-in-the-kernel-start-form") -> subprocess.CompletedProcess:
    """`rearm.py` typed with its word over hooks broken as `broken` says, both commands in the form 8.0.0 armed unless given."""
    fixture = pinned.fixture
    _break(fixture, pinned.tmp_path, broken, pinned.start, str(_common(pinned)))
    script = watched.driver(pinned.script.with_name("rearm.py"))
    done = _rearm(fixture, script=script, env=_without_run_values(fixture.env), answer=_TYPED)
    assert done.returncode == 0 and "Traceback" not in done.stderr, done.stderr
    _named_again(pinned)
    return done


def _taken_out(path: Path, rules: list[str]) -> None:
    """Take `rules` out of the allow list of the settings file at `path` by hand: they stand there first, and then do not."""
    settings = _read(path)
    allow = settings["permissions"]["allow"]
    assert [rule for rule in allow if rule in rules] == rules, allow
    settings["permissions"]["allow"] = [rule for rule in allow if rule not in rules]
    _write(path, settings)
    assert not set(rules) & set(_read(path)["permissions"]["allow"])


def _held(record: Path) -> list:
    """Every value the entries of the segment record at `record` hold under the key, in order."""
    values = [json.loads(line).get("workflow_values") for line in record.read_text(encoding="utf-8").splitlines()]
    return [value[_KEY] for value in values if value is not None and _KEY in value]


# ---------------------------------------------------------------------------
# A segment launch given the entries
# ---------------------------------------------------------------------------

# Each case: the entries, and the rules the launch adds for them, in the order it writes them.
_ENTRIES = {
    "one-entry": (["sample-tool"], ["Bash(sample-tool:*)"]),
    "several-in-their-own-order": (["sample-z --all", "sample-a", "sample-m run"], ["Bash(sample-z --all:*)", "Bash(sample-a:*)", "Bash(sample-m run:*)"]),
    "a-single-quote": (["sample 'two words'"], ["Bash(sample 'two words':*)"]),
    "a-double-quote": (['sample "two words"'], ['Bash(sample "two words":*)']),
    "parentheses": (["sample (one) two)"], ["Bash(sample (one) two):*)"]),
    "characters-past-ascii": (["sample-\u00e9\u9879 1"], ["Bash(sample-\u00e9\u9879 1:*)"]),
    "characters-a-shell-reads": (["sample $HOME \\ `x` && ? ; > | #"], ["Bash(sample $HOME \\ `x` && ? ; > | #:*)"]),
    "an-entry-that-ends-in-a-colon": (["sample-tool:"], ["Bash(sample-tool::*)"]),
    "entries-that-differ-in-a-blank": (["sample-tool", "sample-tool ", " sample-tool"], ["Bash(sample-tool:*)", "Bash(sample-tool :*)", "Bash( sample-tool:*)"]),

    "the-same-entry-twice": (["sample-two", "sample-one", "sample-two"], ["Bash(sample-two:*)", "Bash(sample-one:*)"]),
    "an-entry-whose-rule-the-file-holds": (["sample-new", "sample-runs", "sample-last"], ["Bash(sample-new:*)", "Bash(sample-last:*)"]),
    **{f"{kind}-at-the-start": ([f"{text}sample-tool"], [f"Bash({text}sample-tool:*)"]) for kind, text in _TAKEN.items()},
    **{f"{kind}-at-the-end": ([f"sample-tool{text}"], [f"Bash(sample-tool{text}:*)"]) for kind, text in _TAKEN.items()},
}
_ANOTHER_INTERPRETER, _GIVEN_OTHERS = "after-a-launch-on-another-interpreter", "after-a-launch-that-was-given-others"
# Each seeded case, a kernel that writes the file otherwise: the change in its writer, and what it comes to.
_REPLACED = "        os.replace(new_file, settings_file)\n"
_WRITTEN_OTHERWISE = {
    "seeded-a-rule-no-entry-names": (
        ('stream.write(json.dumps(settings, indent=2) + "\\n")', 'settings["permissions"]["allow"].insert(0, "Bash(sample-of-no-entry:*)")\n' + " " * 12 + 'stream.write(json.dumps(settings, indent=2) + "\\n")'),
        ["a file holds something else", "a change put something else in a file"],
    ),
    "seeded-the-hooks-in-a-write-of-their-own": (
        (_REPLACED, '        Path(new_file + ".first").write_text(json.dumps({"hooks": settings["hooks"]}))\n        os.replace(new_file + ".first", settings_file)\n' + _REPLACED),
        ["1 files were changed 2 times"],
    ),
}


@pytest.mark.parametrize("case", [*_ENTRIES, _ANOTHER_INTERPRETER, _GIVEN_OTHERS, "an-empty-list", *_WRITTEN_OTHERWISE])
def test_launch_writes_a_rule_for_each_entry(case, launch_repository, tmp_path):
    if case in _WRITTEN_OTHERWISE:
        change, found = _WRITTEN_OTHERWISE[case]
        pinned, watched = _pinned(launch_repository, tmp_path, _kernel(tmp_path, change, script="lib/launch_steps.py"), values={_KEY: []})
        assert _write_problems(watched, _armed_there(pinned, [])) == found
        return
    # The rule of an entry a later launch is not given stays where it is.
    others = (_OTHERS, [*_RULES, _OTHER_RULES[0]])
    entries, rules = {**_ENTRIES, _ANOTHER_INTERPRETER: (_GIVEN, _RULES), _GIVEN_OTHERS: others, "an-empty-list": ([], [])}[case]
    if case == _ANOTHER_INTERPRETER:
        pinned, watched = _pinned(launch_repository, tmp_path)
        _once(watched, _armed_there(pinned, []))
        old = pinned.start
        os.unlink(old)
        env, found = _with_found(pinned.fixture, tmp_path, pinned.fixture.env)
        launch = _launch(pinned, {_KEY: entries}, env=env, kernel_form=False)
        # The rule of the start path the first launch recorded goes; the operator's, which no launch recorded, stays.
        assert launch["interpreter"]["start_path"] == pinned.start == str(found) != old
        pinned.env = dict(env, CLAUDE_CODE_SESSION_ID="another-session")
    elif case == _GIVEN_OTHERS:
        pinned, watched = _pinned(launch_repository, tmp_path, values={_KEY: _GIVEN})
        watched.changes()
        launch = _launch(pinned, {_KEY: entries})
    else:
        pinned, watched = _pinned(launch_repository, tmp_path, values={_KEY: entries})
        launch = json.loads(watched.done[-1].stdout)["launch"]
    _once(watched, _armed_there(pinned, rules))
    assert _LINE not in launch and watched.done[-1].stderr == ""
    # Each entry's own, one the file held before too.
    assert launch["entry_rules"] == list(dict.fromkeys(f"Bash({entry}:*)" for entry in entries))
    assert _held(_segment_file(pinned)) == [entries]
    _passes(_story_start(pinned))


# ---------------------------------------------------------------------------
# A rule taken out by hand, before each arming
# ---------------------------------------------------------------------------


def _by_a_launch(values: dict | None = None):
    return lambda pinned, _watched: _launch(pinned, values)


def _by_a_pin_break(values: dict | None = None):
    return lambda pinned, _watched: _launch(pinned, values, ruling=True)


_GIVES_OTHERS = _by_a_pin_break({_KEY: _OTHERS})
# Each case: an arming made between the first launch, which was given _GIVEN, and the hand that takes the rules out; the
# rules that stand then; the arming under test; and the entries it finds, whose rules it writes.
_ARMED_AGAIN = {
    "a-segment-launch-given-no-option": (None, _RULES, _by_a_launch(), _GIVEN, _RULES),
    "a-segment-launch-given-no-option-after-a-pin-break-gave-others": (_GIVES_OTHERS, [*_RULES, _OTHER_RULES[0]], _by_a_launch(), _OTHERS, _OTHER_RULES),
    "a-pin-break-given-no-option": (None, _RULES, _by_a_pin_break(), _GIVEN, _RULES),
    "a-pin-break-given-the-key": (None, _RULES, _GIVES_OTHERS, _OTHERS, _OTHER_RULES),
    "a-pin-break-given-an-option-without-the-key": (None, _RULES, _by_a_pin_break(_ELSE), _GIVEN, _RULES),
    "a-re-arm": (None, _RULES, _re_armed, _GIVEN, _RULES),
    "a-re-arm-after-a-pin-break-gave-others": (_GIVES_OTHERS, [*_RULES, _OTHER_RULES[0]], _re_armed, _OTHERS, _OTHER_RULES),
    "a-re-arm-after-a-pin-break-given-an-option-without-the-key": (_by_a_pin_break(_ELSE), _RULES, _re_armed, _GIVEN, _RULES),
}
_MOVED = "a-re-arm-in-a-moved-folder"
# Each state of the two files of a linked worktree with those an arming made in the worktree writes, in their order.
_FILES = {"the-main-checkouts-alone": ("mains",), "the-worktrees-own-alone": ("own",), "both-alike": ("own", "mains")}
_IN_A_WORKTREE = {f"{arming}-in-a-worktree-{state}": (arming, state) for arming in ("a-segment-launch", "a-pin-break", "a-re-arm") for state in _FILES}


def _moved(fixture, tmp_path: Path, monkeypatch, values: dict | None, broken: dict | None = None) -> tuple[_Pinned, _Watched]:
    """A repository a launch given `values` pinned from the skill copy that lies in it, and after a pin break given `broken`,
    where that is not None, moved: UCG's hooks there name a skill folder that is gone, and its records lie under the state
    root it left behind, `old_root`."""
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(fixture.state_base))
    scripts = _copy_of_scripts(fixture.repo / ".claude" / "skills" / "ultracode-goal")
    pinned, watched = _pinned(fixture, tmp_path, scripts, values=values)
    if broken is not None:
        _launch(pinned, broken, ruling=True)
    monkeypatch.setattr(_stand_in(), "slots_folder", lambda _repo: pinned.slots)
    moved = _elsewhere(pinned, "moved")
    moved.old_common = _common(pinned)
    watched.changes()
    return moved, watched


def _re_armed_there(moved: _Pinned, watched: _Watched, **options) -> subprocess.CompletedProcess:
    given = {"env": _without_run_values(moved.fixture.env), "answer": _TYPED, **options}
    done = _rearm(moved.fixture, script=watched.driver(moved.script.with_name("rearm.py")), cwd=moved.repo, **given)
    assert "Traceback" not in done.stderr, done.stderr
    return done


def _in_a_worktree(arming: str, state: str, fixture, tmp_path: Path) -> None:
    world, watched = _Linked(fixture, tmp_path), _Watched(fixture, tmp_path)
    world.put(state)
    world.launched_again("boundary-declaration", "--workflow-values", json.dumps({**world.main.folders, _KEY: _GIVEN}))
    written = [getattr(world, name) for name in _FILES[state]]
    launched = [(path, path.read_text(encoding="utf-8")) for path in written]
    _once(watched, *launched)
    for path in written:
        _taken_out(path, _RULES)
    before = world.held()
    if arming == "a-re-arm":
        world.broken()
        done = _rearm(fixture, script=watched.driver(world.scripts / "rearm.py"), cwd=world.worktree.root, answer=_TYPED)
        assert done.returncode == 0, done.stderr
    else:
        world.launched_again({"a-segment-launch": "boundary-declaration", "a-pin-break": "pin-break-ruling"}[arming])
    # Each file the arming writes holds the rules again, and the other one, where there is one, is as it was.
    _once(watched, *launched)
    assert [now for now, path in zip(world.held(), (world.mains, world.own)) if path not in written] == [
        held for held, path in zip(before, (world.mains, world.own)) if path not in written
    ]
    _passes(world.started())


@pytest.mark.parametrize("case", [*_ARMED_AGAIN, _MOVED, *_IN_A_WORKTREE])
def test_each_arming_writes_the_recorded_entries(case, launch_repository, tmp_path, monkeypatch):
    if case in _IN_A_WORKTREE:
        _in_a_worktree(*_IN_A_WORKTREE[case], launch_repository, tmp_path)
        return
    if case == _MOVED:
        moved, watched = _moved(launch_repository, tmp_path, monkeypatch, {**_ELSE, _KEY: _GIVEN})
        path = moved.repo / _SETTINGS
        _taken_out(path, _RULES)
        done = _re_armed_there(moved, watched)
        assert done.returncode == 0, done.stderr
        _once(watched, (path, _armed(_BEFORE, moved.start, moved.old_common, moved.script.parent, _RULES)))
        return
    earlier, stand, arming, entries, rules = _ARMED_AGAIN[case]
    pinned, watched = _pinned(launch_repository, tmp_path, values={**_ELSE, _KEY: _GIVEN})
    if earlier is not None:
        earlier(pinned, watched)
    _taken_out(pinned.repo / _SETTINGS, stand)
    watched.changes()
    done = arming(pinned, watched)
    _once(watched, _armed_there(pinned, rules))
    assert _held(_segment_file(pinned))[-1] == entries
    if arming is _re_armed:
        # The pin leaves the allow list out, so a re-arm that writes the rules again still pins what it armed.
        assert json.loads(done.stdout)["rearmed"]["new_pin_digest"] is not None
    _passes(_story_start(pinned))


# ---------------------------------------------------------------------------
# No entries
# ---------------------------------------------------------------------------

_NO_KEY, _NO_LIST = f"UltraCode-Goal: no {_KEY} in {{}}{_ENDS}", f"UltraCode-Goal: {_KEY} in {{}} is {{}}, not a list of texts{_ENDS}"
_OPTION = "the --workflow-values object of this segment launch"
_CARRIED = "the run values this segment launch carries forward from the record of {}"
_NONE_CARRIED = "the run values of this segment launch, which was given no --workflow-values and found none to carry forward"
# Each value that is no list of texts, and what the line calls it.
_VALUES = {
    "null": (None, "null"),
    "true": (True, "true or false"),
    "a-number": (61, "a number"),
    "a-number-with-a-fraction": (6.5, "a number"),
    "a-text": ("sample-tool", "a text"),
    "an-object": ({"sample-tool": True}, "an object"),
    "a-list-that-holds-a-number": (["sample-tool", 61], "a list with a member that is no text"),
    "a-list-that-holds-a-list": ([["sample-tool"], "sample-tool"], "a list with a member that is no text"),
    "a-list-that-holds-a-null": (["sample-tool", None], "a list with a member that is no text"),
    "a-list-that-holds-an-object": ([{"sample-tool": "sample"}], "a list with a member that is no text"),
}
# Each case: what each launch before the one under test was given, None for no option; what that one is given; and the
# line it prints, None for none.
_WITH_NO_ENTRIES = {
    "no-option-at-a-first-launch": ([], None, _NO_KEY.format(_NONE_CARRIED)),
    "no-option-over-a-record-with-no-run-values": ([None], None, _NO_KEY.format(_NONE_CARRIED)),
    "no-option-over-a-record-without-the-key": ([_ELSE], None, _NO_KEY.format(_CARRIED)),
    "no-option-over-a-record-that-holds-the-key": ([{_KEY: _GIVEN}], None, None),
    "an-option-without-the-key-at-a-first-launch": ([], _ELSE, _NO_KEY.format(_OPTION)),
    "an-option-that-holds-nothing-at-a-first-launch": ([], {}, _NO_KEY.format(_OPTION)),
    "an-option-without-the-key-over-a-record-that-holds-it": ([{_KEY: _GIVEN}], _ELSE, _NO_KEY.format(_OPTION)),
    "an-empty-list": ([{_KEY: _GIVEN}], {_KEY: []}, None),
    "an-empty-list-carried-forward": ([{_KEY: _GIVEN}, {_KEY: []}], None, None),
    **{f"{kind}-given": ([{_KEY: _GIVEN}], {_KEY: value}, _NO_LIST.format(_OPTION, called)) for kind, (value, called) in _VALUES.items()},
    **{f"{kind}-carried-forward": ([{_KEY: value}], None, _NO_LIST.format(_CARRIED, called)) for kind, (value, called) in _VALUES.items()},
}


def _said_once(launch: dict, printed: str, line: str | None, rules: list[str]) -> None:
    """The check that the report `printed` of the launch `launch` holds `line`, one line, once and nowhere else, or that it
    says nothing of the entries where that is None; and that it lists `rules` as those of the entries."""
    assert launch.get(_LINE) == line and launch["entry_rules"] == rules
    assert printed.count(_KEY) == (0 if line is None else 2) and printed.count("the arming writes only") == (0 if line is None else 1), printed
    assert line is None or "\n" not in line


@pytest.mark.parametrize("case", list(_WITH_NO_ENTRIES))
def test_launch_with_no_entries(case, launch_repository, tmp_path):
    earlier, given, line = _WITH_NO_ENTRIES[case]
    pinned, watched = _pinned(launch_repository, tmp_path, values=[*earlier, given][0])
    launch, before = json.loads(watched.done[-1].stdout)["launch"], None
    for values in [*earlier, given][1:]:
        if {_KEY: _GIVEN} in earlier:
            # What an earlier launch wrote for the entries it was given is out of the way before the one under test.
            _taken_out(pinned.repo / _SETTINGS, _RULES)
            earlier = [each for each in earlier if each != {_KEY: _GIVEN}]
        watched.changes()
        before, launch = pinned.segment, _launch(pinned, values)
    rules = _RULES if case == "no-option-over-a-record-that-holds-the-key" else []
    _once(watched, _armed_there(pinned, rules))
    _said_once(launch, watched.done[-1].stdout, None if line is None else line.replace("{}", str(before)), rules)
    assert watched.done[-1].stderr == ""
    _passes(_story_start(pinned))


_AT_THE_BREAK = "the --workflow-values object of this pin break"
_ON_RECORD = "the record of {}"
_IN_NEITHER = f"{_AT_THE_BREAK} or in {_ON_RECORD}"
# Each pin break: what the segment launch was given, None for no option; what the pin break is given; the rules it writes;
# and the line it prints, None for none.
_BREAKS = {
    "no-option-over-no-run-values": (None, None, [], _NO_KEY.format(_ON_RECORD)),
    "no-option-over-a-record-without-the-key": (_ELSE, None, [], _NO_KEY.format(_ON_RECORD)),
    "an-option-without-the-key-over-a-record-without-it": (_ELSE, {"epic_branch_prefix": "ultracode/epic-"}, [], _NO_KEY.format(_IN_NEITHER)),
    "an-option-that-holds-nothing-over-no-run-values": (None, {}, [], _NO_KEY.format(_IN_NEITHER)),
    "an-option-without-the-key-over-a-text": ({_KEY: "sample-tool"}, _ELSE, [], _NO_LIST.format(_ON_RECORD, "a text")),
    "an-option-that-holds-nothing-over-a-list": ({_KEY: _GIVEN}, {}, _RULES, None),
    "a-list-given-over-a-text": ({_KEY: "sample-tool"}, {_KEY: _GIVEN}, _RULES, None),
    "an-empty-list-given-over-a-list": ({_KEY: _GIVEN}, {_KEY: []}, [], None),
    "no-option-over-an-empty-list": ({_KEY: []}, None, [], None),
    **{f"{kind}-given-over-a-list": ({_KEY: _GIVEN}, {_KEY: value}, [], _NO_LIST.format(_AT_THE_BREAK, called)) for kind, (value, called) in _VALUES.items()},
    **{f"{kind}-on-record": ({_KEY: value}, None, [], _NO_LIST.format(_ON_RECORD, called)) for kind, (value, called) in _VALUES.items()},
}
# Each re-arm: what the segment launch was given; what a pin break after it was, None for no pin break; and the line, None
# for none. None of them writes a rule beside the kernel's.
_RE_ARMS = {
    "over-no-run-values": (None, None, _NO_KEY.format(_ON_RECORD)),
    "over-a-record-without-the-key": (_ELSE, None, _NO_KEY.format(_ON_RECORD)),
    "over-an-empty-list-that-took-the-place-of-a-list": ({_KEY: _GIVEN}, {_KEY: []}, None),
    "over-a-text-that-took-the-place-of-a-list": ({_KEY: _GIVEN}, {_KEY: "sample-tool"}, _NO_LIST.format(_ON_RECORD, "a text")),
    **{f"over-{kind}": ({_KEY: value}, None, _NO_LIST.format(_ON_RECORD, called)) for kind, (value, called) in _VALUES.items()},
}
_NO_RECORD = "over-no-record-that-reads"
_WITH_NONE = [
    *((f"a-pin-break-{case}", _BREAKS[case]) for case in _BREAKS),
    *((f"a-re-arm-{case}", _RE_ARMS[case]) for case in _RE_ARMS),
    *((f"a-re-arm-in-a-moved-folder-{case}", _RE_ARMS[case]) for case in _RE_ARMS),
    (f"a-re-arm-{_NO_RECORD}", None),
    (f"a-re-arm-in-a-moved-folder-{_NO_RECORD}", None),
]


def _said_by_the_re_arm(done: subprocess.CompletedProcess, line: str | None) -> None:
    """The check that `rearm.py`, `done`, says `line` three times: before the word and right before its closing line, which
    is the last one, each a line of its own, and in the JSON it prints; or that it says nothing of the entries where that is
    None."""
    told, asks = json.loads(done.stdout)["rearmed"], "writes nothing until you type the word"
    lines = done.stderr.splitlines()
    assert told["entry_rules"] == [] and told.get(_LINE) == line
    about = [number for number, each in enumerate(lines) if _KEY in each or "the arming writes only" in each]
    [word] = [number for number, each in enumerate(lines) if asks in each]
    assert done.stdout.count(_KEY) == (0 if line is None else 2), done.stdout
    if line is None:
        assert about == [], done.stderr
        return
    assert [lines[number] for number in about] == [line, line] and about == [word - 2, len(lines) - 2], done.stderr
    assert lines[-1].startswith("UltraCode-Goal: rearm.py re-armed UCG's hooks ")


@pytest.mark.parametrize(("case", "values"), _WITH_NONE, ids=[case for case, _ in _WITH_NONE])
def test_a_pin_break_and_a_re_arm_with_no_entries(case, values, launch_repository, tmp_path, monkeypatch):
    if case.startswith("a-pin-break"):
        launched, given, rules, line = values
        pinned, watched = _pinned(launch_repository, tmp_path, values=launched)
        if (launched or {}).get(_KEY) == _GIVEN:
            _taken_out(pinned.repo / _SETTINGS, _RULES)
        watched.changes()
        launch = _launch(pinned, given, ruling=True)
        _once(watched, _armed_there(pinned, rules))
        _said_once(launch, watched.done[-1].stdout, None if line is None else line.replace("{}", pinned.segment), rules)
        _passes(_story_start(pinned))
        return
    elsewhere = "in-a-moved-folder" in case
    # Where no record reads, the one that is gone held a list.
    launched, given, line = values or ({_KEY: _GIVEN}, None, _NO_KEY.format("a segment record, since none under {} reads"))
    pinned, watched = _moved(launch_repository, tmp_path, monkeypatch, launched, given) if elsewhere else _pinned(launch_repository, tmp_path, values=launched)
    if given is not None and not elsewhere:
        _launch(pinned, given, ruling=True)
    path, segments = pinned.repo / _SETTINGS, (pinned.old_root if elsewhere else pinned.state_root) / "segments"
    if (launched or {}).get(_KEY) == _GIVEN:
        _taken_out(path, _RULES)
    if values is None:
        shutil.rmtree(segments)
    watched.changes()
    # With no record, the hook command that names this repository's common dir is what tells its hooks.
    broken = {} if values else {"broken": "second-stop-entry-beside-it"}
    done = _re_armed_there(pinned, watched) if elsewhere else _re_armed(pinned, watched, **broken)
    assert done.returncode == 0, done.stderr
    _once(watched, (path, _armed(_BEFORE, pinned.start, pinned.old_common if elsewhere else _common(pinned), pinned.script.parent, [])))
    record = str(segments) if values is None else f"{pinned.segment} under {pinned.old_root}" if elsewhere else pinned.segment
    _said_by_the_re_arm(done, None if line is None else line.replace("{}", record))


# ---------------------------------------------------------------------------
# Run values that are refused before anything is written
# ---------------------------------------------------------------------------

_IN_OPTION = "the --workflow-values object"
_A_SURROGATE = "holds a lone surrogate (an escape such as \\ud800 with no pair), which no record can hold. The way on: give it without one"
_WIDE = "could allow far more than one command. The way on: give each command as its own words, with no `*`, since its rule allows whatever follows them"
# Each refused object of run values, and what the line says of it, `{}` being where the values are read from.
_REFUSED = {
    "an-empty-entry": ({_KEY: ["sample-one", ""]}, f'entry 2 of {_KEY} in {{}}, "", is empty, so its allow rule, "Bash(:*)", {_WIDE}'),
    "a-blank-entry": ({_KEY: [" \t"]}, f'entry 1 of {_KEY} in {{}}, " \\t", is blank, so its allow rule, "Bash( \\t:*)", {_WIDE}'),
    "a-star-alone": ({_KEY: ["*"]}, f'entry 1 of {_KEY} in {{}}, "*", holds a `*`, so its allow rule, "Bash(*:*)", {_WIDE}'),
    "a-star-in-an-entry": ({_KEY: ["sample-one", "sample * --all"]}, f'entry 2 of {_KEY} in {{}}, "sample * --all", holds a `*`, so its allow rule, "Bash(sample * --all:*)", {_WIDE}'),
    "an-entry-that-ends-as-a-rule-does": ({_KEY: ["sample-tool:*"]}, f'entry 1 of {_KEY} in {{}}, "sample-tool:*", holds a `*`, so its allow rule, "Bash(sample-tool:*:*)", {_WIDE}'),
    "a-surrogate-in-an-entry": ({_KEY: ["sample \ud800"]}, f'the run value "{_KEY}" in {{}} {_A_SURROGATE}'),
    "a-surrogate-in-a-text": ({"sample_value": "sample \udfff"}, f'the run value "sample_value" in {{}} {_A_SURROGATE}'),
    "a-surrogate-further-in": ({"sample_value": [{"sample": ["\ud800"]}]}, f'the run value "sample_value" in {{}} {_A_SURROGATE}'),
    "a-surrogate-in-a-key-further-in": ({"sample_value": {"\ud800": 61}}, f'the run value "sample_value" in {{}} {_A_SURROGATE}'),
    "a-surrogate-in-a-key": ({"sample \ud800": 61}, f'the run value "sample \\ud800" in {{}} {_A_SURROGATE}'),
}
_WIDE_ENTRIES = [case for case in _REFUSED if "surrogate" not in case]
# Where the values come from: the option, at each kind of launch and where none is due, and the record, which no launch
# leaves such a value on; a value of either is taken by none.
_FROM_THE_OPTION = ("a-first-launch", "a-segment-launch", "a-pin-break", "no-launch-due")
_FROM_THE_RECORD = ("carried-forward", "on-record-at-a-pin-break")


def _files_under(*folders: Path) -> dict[str, bytes]:
    """Every file under `folders` but the lock files, which hold nothing, with what it holds."""
    return {str(path): path.read_bytes() for folder in folders for path in folder.rglob("*") if path.is_file() and path.suffix != ".lock"}


@pytest.mark.parametrize(
    ("where", "case"), [*((where, case) for where in _FROM_THE_OPTION for case in _REFUSED), *((where, case) for where in _FROM_THE_RECORD for case in _WIDE_ENTRIES)]
)
def test_run_values_no_launch_takes(where, case, launch_repository, tmp_path):
    values, words = _REFUSED[case]
    fixture, option = launch_repository, ("--workflow-values", json.dumps(values))
    if where == "a-first-launch":
        _write(fixture.repo / _SETTINGS, _BEFORE)
        script, source = _SCRIPTS / "preflight_check.py", _IN_OPTION
    else:
        pinned, _watched = _pinned(fixture, tmp_path, values={_KEY: _GIVEN})
        script, source = pinned.script.with_name("preflight_check.py"), _IN_OPTION
        if where in _FROM_THE_RECORD:
            _append(_segment_file(pinned), {"entry": "workflow-values", "workflow_values": values})
            option, source = (), f"the record of {pinned.segment}"
            if where == "carried-forward":
                source = f"the run values this segment launch carries forward from {source}"
        if "pin-break" in where:
            _change_a_pinned_input(pinned, 62)
            _recorded(pinned)
        elif where != "no-launch-due":
            _by_hand(pinned, json.dumps(_declaration(len(_entries(_log(pinned))) + 5)) + "\n")
    folders = (fixture.repo, fixture.state_base)
    before = _files_under(*folders)
    done = fixture.run(script=script, args=option, stdin=subprocess.DEVNULL, **({} if where == "a-first-launch" else {"kernel_form": True}))
    line = f"UCG refuses the run values and wrote nothing: {words.replace('{}', source)}, then run preflight again.\n"
    assert (done.returncode, done.stdout, done.stderr) == (1, "", line)
    assert _files_under(*folders) == before


# The files a launch's record repeats the allow list of: the one of a checkout, and the two of a linked worktree.
_LISTS = ("the-one-file", "the-main-checkouts-file", "the-worktrees-own-file")


@pytest.mark.parametrize("held_in", _LISTS)
def test_an_allow_list_no_launch_takes(held_in, launch_repository, tmp_path):
    """A rule with a lone surrogate in the file, which the arming itself could give back as it stood."""
    fixture = launch_repository
    pinned = _Pinned(fixture, tmp_path) if held_in == "the-one-file" else _Linked(fixture, tmp_path)
    if held_in == "the-one-file":
        path, root = pinned.repo / _SETTINGS, pinned.repo
    else:
        pinned.put("both-alike")
        path, root = (pinned.mains if held_in == "the-main-checkouts-file" else pinned.own), pinned.worktree.root
    settings = _read(path)
    settings["permissions"].setdefault("allow", []).insert(0, "Bash(sample \ud800:*)")
    _write(path, settings)
    declared = {"entry": "boundary-declaration", "written_at": "2026-01-02T00:00:00Z", "segment": pinned.record().parent.name if root != fixture.repo else pinned.segment}
    _append(pinned.state_root / "resolve" / "step-log.jsonl", declared)
    before = _files_under(fixture.repo, fixture.state_base)
    done = fixture.run(script=_SCRIPTS / "preflight_check.py", project_root=root, stdin=subprocess.DEVNULL)
    assert (done.returncode, done.stdout) == (1, "") and "Traceback" not in done.stderr, done.stderr
    assert done.stderr == (
        f'UCG could not launch the segment and wrote nothing: the permissions.allow list of {path} holds the rule "Bash(sample \\ud800:*)", '
        "with a lone surrogate (an escape such as \\ud800 with no pair), and the launch's record, which repeats that list, can hold none. "
        "The way on: take that rule out of the file by hand, outside the session, then run preflight again.\n"
    )
    assert _files_under(fixture.repo, fixture.state_base) == before


# ---------------------------------------------------------------------------
# What a re-arm says it will write
# ---------------------------------------------------------------------------

# Entries whose characters break a line, clear a screen or lie past ASCII, and one that comes twice, with their rules as
# `rearm.py` shows them before the word.
_AS_SHOWN = ["sample-one", "sample\nof two lines", "sample \x1b[2J 'cleared'", "sample-\u00e9", "sample-one"]
_SHOWN = ['"Bash(sample-one:*)"', '"Bash(sample\\nof two lines:*)"', "\"Bash(sample \\u001b[2J 'cleared':*)\"", '"Bash(sample-\\u00e9:*)"']


@pytest.mark.parametrize("where", ["in-its-place", "in-a-moved-folder"])
def test_a_re_arm_shows_each_rule_before_the_word(where, launch_repository, tmp_path, monkeypatch):
    elsewhere = where == "in-a-moved-folder"
    given = {_KEY: _AS_SHOWN}
    pinned, watched = _moved(launch_repository, tmp_path, monkeypatch, given) if elsewhere else _pinned(launch_repository, tmp_path, values=given)
    if not elsewhere:
        _break(pinned.fixture, tmp_path, "hook-command-not-in-the-kernel-start-form", pinned.start, str(_common(pinned)))
    path, record = pinned.repo / _SETTINGS, f"the record of {pinned.segment}{f' under {pinned.old_root}' if elsewhere else ''}"
    held, rules = path.read_bytes(), [json.loads(rule) for rule in _SHOWN]
    assert set(rules) <= set(_read(path)["permissions"]["allow"])
    watched.changes()
    done = _re_armed_there(pinned, watched, answer="sample\n")
    assert done.returncode == 1 and done.stdout == "" and watched.changes() == [] and path.read_bytes() == held, done.stderr
    lines = done.stderr.splitlines()
    start = lines.index(f"  the allow rule of each entry of {_KEY} in {record}, in each file that does not hold it yet:")
    assert lines[start - 1].startswith("  UCG's hooks and the allow rule, in the kernel start form, on ")
    assert lines[start + 1 : start + 5] == [f"    {rule}" for rule in _SHOWN] and not lines[start + 5].startswith("    ")
    assert "\x1b" not in done.stderr and done.stderr.count(_KEY) == 1
    done = _re_armed_there(pinned, watched)
    assert done.returncode == 0 and json.loads(done.stdout)["rearmed"]["entry_rules"] == rules, done.stderr


# ---------------------------------------------------------------------------
# An arming made again, and one that stopped
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("case", ["entries-of-every-kind", "an-entry-with-the-rule-of-the-start-path", "an-entry-with-the-rule-of-an-earlier-start-path"])
def test_an_arming_made_again_leaves_the_file_as_it_was(case, launch_repository, tmp_path):
    """Byte for byte, at a segment launch, a pin break and a re-arm."""
    pinned, watched = _pinned(launch_repository, tmp_path, values={_KEY: []})
    kernels, held, options = f"{_rule(pinned.start)[len('Bash(') : -len(':*)')]}", _BEFORE, {}
    if case == "entries-of-every-kind":
        entries, rules = ["sample-one", " sample", "sample-runs", "sample-one", "sample 'two'"], ["Bash(sample-one:*)", "Bash( sample:*)", "Bash(sample 'two':*)"]
    else:
        entries, rules = [kernels, "sample-one"], ["Bash(sample-one:*)"]
    if case == "an-entry-with-the-rule-of-an-earlier-start-path":
        # That rule stands before the entries' own, where the first arming left it, and stays: an entry has it written.
        held = {**_BEFORE, "permissions": {**_BEFORE["permissions"], "allow": [*_BEFORE["permissions"]["allow"], _rule(pinned.start)]}}
        os.unlink(pinned.start)
        env, _found = _with_found(pinned.fixture, tmp_path, pinned.fixture.env)
        options = {"env": env, "kernel_form": False}
    watched.changes()
    _launch(pinned, {_KEY: entries}, **options)
    armed = _armed_there(pinned, rules, held)
    _once(watched, armed)
    for arming in (_launch, lambda pinned, **options: _launch(pinned, ruling=True, **options)):
        arming(pinned, **options)
        _once(watched, armed)
    if not options:
        _re_armed(pinned, watched)
        _once(watched, armed)


def test_a_launch_that_stopped_once_it_armed_needs_no_ruling(launch_repository, tmp_path):
    """The next one, with no entry of the step log to consume, refuses a file that differs from the pinned one in more than
    UCG's hook commands. It takes this one, though it names another interpreter and holds the rules of other entries: the pin
    leaves the allow list out."""
    pinned, watched = _pinned(launch_repository, tmp_path, values={_KEY: _GIVEN})
    # With no record the launch is due and takes the first interpreter on PATH, another one now.
    _segment_file(pinned).unlink()
    env, found = _with_found(pinned.fixture, tmp_path, pinned.fixture.env)
    script, given = pinned.script.with_name("preflight_check.py"), ("--workflow-values", json.dumps({_KEY: _OTHERS}))
    watched.changes()
    segments = pinned.state_root / "segments"
    segments.chmod(0o555)
    try:
        stopped = pinned.fixture.run(script=script, args=given, env=env)
    finally:
        segments.chmod(0o755)
    assert stopped.returncode == 1 and "Traceback" not in stopped.stderr, stopped.stderr
    # The rule of the interpreter pinned before stays: no record tells that an arming of UCG's wrote it.
    rules = [*_RULES, _rule(pinned.start), _OTHER_RULES[0]]
    armed = (pinned.repo / _SETTINGS, _armed(_BEFORE, str(found), _common(pinned), pinned.script.parent, rules))
    _once(watched, armed)
    done = pinned.fixture.run(script=script, args=given, env=env)
    assert (done.returncode, done.stderr) == (0, ""), done.stderr
    launch = json.loads(done.stdout)["launch"]
    assert launch["consumed"] == [] and launch["interpreter"]["start_path"] == str(found)
    _once(watched, armed)


# ---------------------------------------------------------------------------
# The rules the records hold, for the listings that leave them out
# ---------------------------------------------------------------------------


def _launch_steps():
    import run_history

    run_history.library()
    from lib import launch_steps

    return launch_steps


# Each record of the first segment that does not read: what stands in its place.
_UNREAD = {
    "a-record-that-is-gone": Path.unlink,
    "a-record-of-a-later-schema": lambda path: path.write_text('{"schema": 99, "entry": "sample"}\n', encoding="utf-8"),
    "a-record-that-is-no-json": lambda path: path.write_text("sample\nsample\n", encoding="utf-8"),
    "a-record-with-a-line-that-is-no-json": lambda path: path.write_text("sample\n" + path.read_text(encoding="utf-8"), encoding="utf-8"),
    "a-folder-in-its-place": lambda path: (path.unlink(), path.mkdir()),
    "a-pipe-in-its-place": lambda path: (path.unlink(), os.mkfifo(path)),
}


@pytest.mark.parametrize("case", ["every-record", *_UNREAD, "a-moved-folder"])
def test_the_rules_ucgs_arming_wrote(case, launch_repository, tmp_path, monkeypatch):
    """Of each start path and of each entry any record holds, in any segment, one a later value took the place of too."""
    rules = _launch_steps().arming_rules
    if case == "a-moved-folder":
        # What the records left behind hold, and with it what those under its own state root do.
        moved, _watched = _moved(launch_repository, tmp_path, monkeypatch, {_KEY: _GIVEN}, {_KEY: ["sample-four"]})
        left = {*_RULES, "Bash(sample-four:*)", _rule(moved.start)}
        assert rules(_common(moved)) == left
        own = moved.state_root / "segments" / "seg-20260102T030405Z" / "segment.jsonl"
        _append(own, {"entry": "sample", "start_path": "/sample/python", "workflow_values": {_KEY: _OTHERS}})
        assert rules(_common(moved)) == {*left, _OTHER_RULES[0], "Bash(/sample/python -I -S -B:*)"}
        return
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(launch_repository.state_base))
    pinned, _watched = _pinned(launch_repository, tmp_path, values={_KEY: ["sample-four"]})
    first, start = _segment_file(pinned), pinned.start
    _launch(pinned, {_KEY: _GIVEN})
    _launch(pinned, {_KEY: _OTHERS}, ruling=True)
    _launch(pinned, {_KEY: ["sample-five", 61]})
    if case in _UNREAD:
        _UNREAD[case](first)
    earlier = set() if case in _UNREAD else {"Bash(sample-four:*)"}
    assert rules(_common(pinned)) == {*_RULES, *_OTHER_RULES, *earlier, _rule(start)}


def test_run_values_that_are_no_object_give_no_entry():
    entries = _launch_steps().allowlist_entries
    assert [entries(values) for values in (None, [], [_GIVEN], "sample-tool", 61, {})] == [()] * 6
    assert entries({_KEY: _GIVEN}) == tuple(_GIVEN)


# ---------------------------------------------------------------------------
# Every other reader of the run values, beside a list under this key
# ---------------------------------------------------------------------------


def _armed_with_the_rules(pinned: _Pinned) -> _Pinned:
    """`pinned`, whose record holds the entries and whose settings file holds their rules."""
    assert _held(_segment_file(pinned)) == [_GIVEN]
    assert set(_RULES) <= set(_read(pinned.repo / _SETTINGS)["permissions"]["allow"])
    return pinned


def _the_library_and_both_hooks(fixture, tmp_path: Path) -> None:
    from test_run_folders import _alike, _values

    pinned = _armed_with_the_rules(_Pinned(fixture, tmp_path, values={**_ELSE, _KEY: _GIVEN}))
    entries = [json.loads(line) for line in _segment_file(pinned).read_text(encoding="utf-8").splitlines()]
    for checkout in (None, str(tmp_path / "sample-checkout")):
        assert _values(entries, checkout) == _alike({**_ELSE, _KEY: _GIVEN})


def _closable(fixture, tmp_path: Path, **values):
    from test_epic_close import _Closable

    return _armed_with_the_rules(_Closable(fixture, tmp_path, **values, **{_KEY: _GIVEN}))


def _a_run_from_its_launch_to_the_close_of_its_epic(fixture, tmp_path: Path) -> None:
    """The Epic branch at the launch, the outcome of the story that was current, the remediation commits and the roll-up."""
    from launched_run import _SECOND

    pinned = _closable(fixture, tmp_path, epic_branch_prefix="sample/epic-")
    [launched, _started] = pinned.made(pinned.call(), pinned.start_of(_SECOND))
    assert launched["epic_branch"]["name"] == pinned.on()[0] == "sample/epic-61"
    # A close in the second of the story's start is not known to come after it.
    _past_the_second_of("seg-" + pinned.created()[-1]["written_at"].replace("-", "").replace(":", ""))
    [told], done = pinned.tried(pinned.close())
    assert done.returncode == 0, done.stderr
    assert told["story_outcome"]["story"] == _SECOND and told["story_outcome"]["outcome"] == "advance", told
    assert told["epic_close"]["rollup"]["gate_status"] == "PASS" and len(pinned.closes()) == 1
    # A story start of another Epic after it, which reads that close of the branch that is gone since.
    ucg_git.git(fixture.repo, "switch", "-q", "main")
    ucg_git.git(fixture.repo, "branch", "-q", "-D", "sample/epic-61")
    named = ["--project-root", str(pinned.repo), "--impl-artifacts", str(pinned.impl), "--epic-branch-prefix", "sample/epic-"]
    start = [str(pinned.script.with_name("preflight_check.py")), *named, "--assert-armed", "--story", "62-1-sample-story"]
    [_launched, started] = pinned.made(pinned.call(pinned.of_epic("62")), pinned.call(start))
    assert (started["armed"], started["reasons"]) == (True, [])


def _the_plan_rows_of_a_boundary(fixture, tmp_path: Path) -> None:
    """From the sprint file in the recorded folder."""
    pinned = _closable(fixture, tmp_path)
    ended = pinned.segment
    _launch(pinned)
    [rows] = _entries(pinned.state_root / "segments" / ended / "plan-rows-end.jsonl")
    assert "sprint_status_unread" not in rows and {row["status"] for row in rows["rows"]} == {"done"}


def _a_remediation_commit(fixture, tmp_path: Path) -> None:
    """Refused on the branch the record names, and made on another one."""
    pinned = _closable(fixture, tmp_path, protected_branches=["sample-kept"])
    git = ucg_git.git
    git(fixture.repo, "switch", "-q", "-c", "sample-kept")
    done = pinned.session(pinned.remediate("one")).done
    assert done.returncode != 0 and "sample-kept" in done.stderr, done.stderr
    git(fixture.repo, "switch", "-q", "main")
    [made] = pinned.made(pinned.remediate("two"))
    assert (made["committed"], made["branch"]) == (True, "main")


def _a_ruling_on_a_lost_tip_record(fixture, tmp_path: Path) -> None:
    from test_tip_detector import _damaged, _Moved
    from test_tip_ruling import _written_anew

    pinned = _armed_with_the_rules(_Moved(fixture, tmp_path, values={"protected_branches": ["main", "master"], _KEY: _GIVEN}))
    _written_anew(pinned, _damaged(pinned, "gone"))
    assert set(pinned.entries()[0]["protected_branches"]) == {"main", "master"}


def _the_close_of_an_escalation(fixture, tmp_path: Path) -> None:
    """Read in the recorded folder."""
    from test_resolve_write import _AMENDMENT, _AMENDMENT_CLOSE, _close_of, _Limited
    from test_resolve_write import _write as _answered

    pinned = _closable(fixture, tmp_path)
    _Limited.sidecar(pinned, _AMENDMENT)
    pinned.launched(_answered(pinned, _close_of(), kind=_AMENDMENT_CLOSE))
    assert _entries(_log(pinned))[-1]["entry"] == _AMENDMENT_CLOSE


def _the_guard(fixture, tmp_path: Path) -> None:
    """On the protected branches the record holds, and no other."""
    pinned = _closable(fixture, tmp_path, protected_branches=["sample-kept"])
    pinned.launched(pinned.call())
    refused = []
    for branch in ("sample-kept", "main"):
        ucg_git.git(fixture.repo, "switch", "-q", *(["-c"] if branch == "sample-kept" else []), branch)
        event = tmp_path / f"sample-commit-on-{branch}.json"
        event.write_text(json.dumps(_stand_in().hook_input("git commit -m sample", fixture.repo, agent_id=None, agent_type=None)), encoding="utf-8")
        done = pinned.session(f"CLAUDE_PID=$PPID /bin/sh -c {shlex.quote(pinned.hook)} < {shlex.quote(str(event))}").done
        refused.append("Protected-branch guard: refusing" in done.stdout + done.stderr)
    assert refused == [True, False]


def _the_stop_hook(fixture, tmp_path: Path) -> None:
    """The turn ceiling and the folder the record holds."""
    from launched_run import _SECOND

    pinned = _closable(fixture, tmp_path, max_turns_per_story=2)
    pinned.launched(pinned.call())
    (pinned.impl / ".current-story").write_text(f"{_SECOND}\n", encoding="utf-8")
    [stop] = [item["command"] for group in _read(fixture.repo / _SETTINGS)["hooks"]["Stop"] for item in group["hooks"]]
    event = tmp_path / "sample-stop.json"
    event.write_text(json.dumps({"hook_event_name": "Stop", "session_id": _stand_in().SESSION_ID, "cwd": str(fixture.repo)}), encoding="utf-8")
    turn = f"CLAUDE_PID=$PPID /bin/sh -c {shlex.quote(stop)} < {shlex.quote(str(event))}"
    done = pinned.launched(turn, turn).done
    assert f"the turns recorded for story {_SECOND} have reached max_turns_per_story (turns 2/2)" in done.stdout, (done.stdout, done.stderr)


_READERS = {
    "the-library-and-both-hooks": _the_library_and_both_hooks,
    "a-run-from-its-launch-to-the-close-of-its-epic": _a_run_from_its_launch_to_the_close_of_its_epic,
    "the-plan-rows-of-a-boundary": _the_plan_rows_of_a_boundary,
    "a-remediation-commit": _a_remediation_commit,
    "a-ruling-on-a-lost-tip-record": _a_ruling_on_a_lost_tip_record,
    "the-close-of-an-escalation": _the_close_of_an_escalation,
    "the-guard": _the_guard,
    "the-stop-hook": _the_stop_hook,
}


@pytest.mark.parametrize("reader", list(_READERS))
def test_each_reader_of_the_run_values_beside_the_entries(reader, launch_repository, tmp_path):
    _READERS[reader](launch_repository, tmp_path)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
