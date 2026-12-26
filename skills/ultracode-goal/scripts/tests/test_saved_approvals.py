#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the approvals saved since the segment's launch, as `preflight_check.py --assert-armed` lists them.

Claude Code saves an approval as an entry of `permissions.allow` in the local
settings file. At every story start on a repository a segment launch pinned,
the assertion lists each entry added to that list and each one removed from it
since that launch, and fails for none of them.

- `test_saved_approval_listed_not_red`: each change of the list, and each
  spelling of it that is no change, at a start with no RED and no reason.
- `test_other_keys_red`: a hook group and each other key of `permissions`
  changed in the same file, each a RED of the pin check that says nothing of
  the approval saved beside it.
- `test_ucgs_own_rules_left_out`: the allow rules UCG's arming wrote, which no person
  approved, are in neither list, in the main checkout's file, in a linked worktree's own
  and in both, whatever changed them; and the rules a person approved beside them are,
  those written like UCG's among them.
- `test_baseline_kept_across_break`: after a pin break and after a re-arm the
  list is still told against the launch's, and after the launch of a later
  segment against that one's.
- `test_what_changed_is_not_known`: each state of the settings file and of the
  segment record in which it cannot be told, never read as a list with no
  change nor as one with every entry removed.
- `test_where_nothing_is_compared`: a repository with no pin, and one of which
  that cannot be told.
- `test_the_allow_list_of_a_settings_file` and
  `test_the_segments_own_launch_is_the_baseline`: the two readings themselves,
  which the boundary summary takes from the same functions.

Each start is a call of a stand-in session through the guard the launch armed,
by the helpers of `launched_run.py`. What the listing adds to the kernel is read
inside the tests alone. Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import shlex
from pathlib import Path

import pytest

import summary_records
from launched_run import _FIRST, _SCRIPTS, _SECOND, _append, _Pinned, _records
from test_broken_state import _common, _is_a_pipe
from test_pin_break import _broken, _in_a_new_segment, _segment_file
from test_pin_check import _NESTED, _SETTINGS, _passes, _Seen
from test_rearm import _TYPED, _break, _rearm, _rule, _with_found, _without_run_values
from test_resolve_write import _declaration

_CHECK = "saved_approvals"
# What the local settings file holds before the launch: two approvals, not in the order of their text, a value under each
# other key of `permissions` a case changes, and a hook group of the operator's own.
_READS, _RUNS = "Read(//sample/**)", "Bash(sample-tool:*)"
_BEFORE = {
    "permissions": {
        "allow": [_READS, _RUNS],
        "deny": ["Read(//sample-private/**)"],
        "ask": ["Bash(sample-ask:*)"],
        "defaultMode": "default",
        "additionalDirectories": ["/sample/another"],
    },
    "hooks": {"PostToolUse": [{"matcher": "Edit", "hooks": [{"type": "command", "command": "echo sample-hook"}]}]},
}
_SAVED, _LATER_SAVED = "Bash(sample-saved --all:*)", "Bash(sample-later:*)"
# A text no terminal and no line of a listing takes as it stands, and a half of a character no UTF-8 file can hold.
_ANY = 'Bash(sample "quoted"\n- added to permissions.allow: \x1b[2J\u2028\x00 \\ \ud800:*)'


def _story_start(pinned: _Pinned, *more: str, story: str = _FIRST, **changed) -> _Seen:
    """A start of `story` as a session makes it, the guard the launch armed before the call, its hook input changed by
    `changed`."""
    named = ["--project-root", str(pinned.repo), "--impl-artifacts", "{project-root}/_bmad-output/implementation-artifacts"]
    words = [str(pinned.script.with_name("preflight_check.py")), *named, "--assert-armed", "--story", story, *more]
    done = pinned.session(pinned.call(words, **changed)).done
    assert "Traceback" not in done.stderr, done.stderr
    return _Seen(done.returncode, json.loads(done.stdout) if done.stdout else None, done.stderr)


def _settings(pinned: _Pinned) -> Path:
    return pinned.repo / _SETTINGS


def _edit(pinned: _Pinned, change) -> None:
    """The local settings file, its object changed in place by `change`."""
    settings = json.loads(_settings(pinned).read_text(encoding="utf-8"))
    change(settings)
    _settings(pinned).write_text(json.dumps(settings), encoding="utf-8")


def _save(pinned: _Pinned, *rules: str) -> None:
    """Each of `rules` at the end of the allow list, where Claude Code saves an approval."""
    _edit(pinned, lambda settings: settings["permissions"]["allow"].extend(rules))


def _listing(seen: _Seen) -> dict:
    assert _CHECK in seen.out["checks"], "the manifest lists no saved approval"
    return seen.out["checks"][_CHECK]


def _listed(pinned: _Pinned, added: list | None, removed: list | None, unread: str | None = None) -> dict:
    """The whole listing of a start on `pinned`."""
    named = {"asked": True, "segment": pinned.segment, "paths": [str(_settings(pinned))]}
    return {**named, "added": added, "removed": removed, "unread": unread}


@pytest.fixture
def approved(launch_repository, tmp_path) -> _Pinned:
    """A repository pinned while its local settings file held what _BEFORE says."""
    settings = launch_repository.repo / _SETTINGS
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text(json.dumps(_BEFORE), encoding="utf-8")
    return _Pinned(launch_repository, tmp_path)


def _start_entry(pinned: _Pinned) -> dict:
    """The entry the latest story start left."""
    return [entry for entry in pinned.created() if entry["entry"] == "story-start"][-1]


# ---------------------------------------------------------------------------
# Listed, and no RED
# ---------------------------------------------------------------------------

# Each case: the list after it, from the one before, then what is added and what is removed.
_CHANGES = {
    "an-entry-added": (lambda allow: [*allow, _SAVED], [_SAVED], []),
    "an-entry-removed": (lambda allow: [rule for rule in allow if rule != _RUNS], [], [_RUNS]),
    "an-entry-added-and-one-removed": (lambda allow: [_SAVED, *allow[1:]], [_SAVED], [_READS]),
    "several-of-each-in-the-order-of-their-own-list": (lambda allow: [_SAVED, *allow[2:], _LATER_SAVED], [_SAVED, _LATER_SAVED], [_READS, _RUNS]),
    "an-entry-that-differs-in-white-space-alone": (lambda allow: [allow[0], f"{_RUNS} ", *allow[2:]], [f"{_RUNS} "], [_RUNS]),
    "an-entry-that-differs-in-case-alone": (lambda allow: [allow[0], _RUNS.upper(), *allow[2:]], [_RUNS.upper()], [_RUNS]),
    "an-entry-added-twice": (lambda allow: [_SAVED, *allow, _SAVED], [_SAVED], []),
    "an-entry-of-any-characters": (lambda allow: [*allow, _ANY], [_ANY], []),
    "an-entry-held-twice": (lambda allow: [*allow, _RUNS], [], []),
    "the-same-entries-in-another-order": (lambda allow: allow[::-1], [], []),
    "nothing-changed": (lambda allow: allow, [], []),
}


@pytest.mark.parametrize("case", list(_CHANGES))
def test_saved_approval_listed_not_red(case, approved):
    pinned, (change, added, removed) = approved, _CHANGES[case]
    first = _story_start(pinned)
    _passes(first)
    assert _listing(first) == _listed(pinned, [], [])
    _edit(pinned, lambda settings: settings["permissions"].update(allow=change(settings["permissions"]["allow"])))
    seen = _story_start(pinned, story=_SECOND)
    # No RED, no reason and nothing said beside the manifest: nothing stops the story.
    _passes(seen)
    assert (seen.err, _listing(seen)) == ("", _listed(pinned, added, removed))
    entry = _start_entry(pinned)
    assert (entry["story"], entry["reds"]) == (_SECOND, [])


def test_a_list_that_is_gone_lists_every_entry_as_removed(approved):
    """Every one a person approved: the kernel's own rule, which the launch wrote beside them, is not listed."""
    assert json.loads(_settings(approved).read_bytes())["permissions"]["allow"] == [_READS, _RUNS, _rule(approved.start)]
    _edit(approved, lambda settings: settings["permissions"].pop("allow"))
    seen = _story_start(approved)
    _passes(seen)
    assert _listing(seen) == _listed(approved, [], [_READS, _RUNS])


# ---------------------------------------------------------------------------
# The rules UCG's own arming wrote
# ---------------------------------------------------------------------------

_KEY = "allowlist_commands"
# The entries the launch of the current segment is given, the rules it writes for them, and those of a later arming.
_GIVEN, _RULES = ["sample-two --all", "sample-one"], ["Bash(sample-two --all:*)", "Bash(sample-one:*)"]
_OTHERS, _OTHER_RULE = ["sample-three", "sample-one"], "Bash(sample-three:*)"
# What the launch before it was given: no list of texts, so UCG wrote no rule for the text it holds.
_NO_TEXTS = ["sample-listed", 61]
# What a person approves beside them: a command of their own; a rule in the form of UCG's for an entry no record holds, and
# for one a record holds in a value that is no list of texts; one that differs from a rule of UCG's by a blank, and one by
# letter case; and one of the kernel start form for an interpreter no launch recorded.
_PERSONS = [
    _SAVED,
    "Bash(sample-of-no-entry:*)",
    "Bash(sample-listed:*)",
    "Bash(sample-one :*)",
    "Bash(Sample-One:*)",
    "Bash('/sample/operator python/python3' -I -S -B:*)",
]


class _Checkout:
    """A checkout whose current segment was launched with the entries _GIVEN, one before it with a value that is no list of
    texts. Its local settings files, `read`, are the main checkout's alone, or in a linked worktree that one and the
    worktree's own; `armed` are those that hold UCG's hooks and rules, as `place` says."""

    def __init__(self, place: str, fixture, tmp_path: Path):
        # Not at the top of the file: that module takes helpers from here.
        from test_worktree_settings_file import _Linked

        self.fixture, self.tmp_path, self.linked = fixture, tmp_path, place != "the-main-checkouts-file"
        if self.linked:
            self.world = _Linked(fixture, tmp_path)
            self.world.put({"the-worktrees-own-file": "the-worktrees-own-alone", "both-files": "both-alike"}[place])
            self.root, self.values = self.world.worktree.root, self.world.main.folders
            self.read = [self.world.mains, self.world.own]
            self.armed = self.read if place == "both-files" else [self.world.own]
            if place != "both-files":
                # UCG's hooks left the main checkout's file above, and the kernel's rule with them.
                self.edit(self.world.mains, lambda allow: [rule for rule in allow if rule != _rule(self.world.start)])
        else:
            settings = fixture.repo / _SETTINGS
            settings.parent.mkdir(parents=True, exist_ok=True)
            settings.write_text(json.dumps(_BEFORE), encoding="utf-8")
            self.world = _Pinned(fixture, tmp_path)
            self.root, self.values, self.read, self.armed = fixture.repo, {}, [settings], [settings]
        self.segment = self.world.segment
        self.launch(_NO_TEXTS)
        self.launch(_GIVEN)

    def launch(self, entries: list, kind: str = "boundary-declaration") -> None:
        """The launch made here that consumes a step-log entry of `kind`, given `entries`."""
        entry = {"entry": kind, "written_at": "2026-01-02T03:04:05Z", "segment": self.segment}
        _append(self.world.state_root / "resolve" / "step-log.jsonl", entry)
        args = ("--workflow-values", json.dumps({**self.values, _KEY: entries}))
        done = self.fixture.run(script=_SCRIPTS / "preflight_check.py", project_root=self.root, args=args)
        assert done.returncode == 0, done.stderr
        self.segment = json.loads(done.stdout)["launch"]["segment"]

    def allowed(self) -> list[str]:
        """Every rule the files hold, each once, the main checkout's first."""
        return list(dict.fromkeys(rule for path in self.read for rule in json.loads(path.read_bytes())["permissions"]["allow"]))

    def launched(self) -> list[str]:
        """The list the launch of the current segment recorded."""
        record = self.world.state_root / "segments" / self.segment / "segment.jsonl"
        entries = [json.loads(line) for line in record.read_text(encoding="utf-8").splitlines()]
        return [entry["permissions_allow"] for entry in entries if entry["entry"] == "launch"][0]

    def edit(self, path: Path, change) -> None:
        """The allow list of the file at `path`, as `change` makes it."""
        settings = json.loads(path.read_bytes())
        settings["permissions"]["allow"] = change(settings["permissions"]["allow"])
        path.write_text(json.dumps(settings), encoding="utf-8")

    def take_out(self, *rules: str) -> None:
        """Each of UCG's `rules` taken out by hand of each file that holds it."""
        for path in self.armed:
            held = json.loads(path.read_bytes())["permissions"]["allow"]
            assert set(rules) <= set(held), held
            self.edit(path, lambda allow: [rule for rule in allow if rule not in rules])

    def re_arm(self) -> str:
        """`rearm.py` typed here where the recorded start path is gone; the start path it armed the hooks on."""
        os.unlink(self.world.start)
        env, found = _with_found(self.fixture, self.tmp_path, _without_run_values(self.fixture.env))
        done = _rearm(self.fixture, cwd=self.root, env=env, answer=_TYPED)
        assert done.returncode == 0, done.stderr
        self.world.env = dict(self.world.env, PATH=env["PATH"])
        return str(found)

    def started(self) -> _Seen:
        """A story start here, the guard armed last before it."""
        if self.linked:
            return self.world.started()
        [self.world.hook] = [item["command"] for group in json.loads(self.read[0].read_bytes())["hooks"]["PreToolUse"] for item in group["hooks"]]
        self.world.start = shlex.split(self.world.hook)[0]
        return _story_start(self.world)


def _a_new_start_path(there: _Checkout) -> tuple[list[str], list[str]]:
    old = there.world.start
    return [_rule(there.re_arm())], [_rule(old)]


def _the_kernel_rule_out(there: _Checkout) -> tuple[list[str], list[str]]:
    there.take_out(_rule(there.world.start))
    return [], [_rule(there.world.start)]


def _an_entrys_rule_out(there: _Checkout) -> tuple[list[str], list[str]]:
    there.take_out(_RULES[1])
    return [], [_RULES[1]]


def _every_entrys_rule_out_and_back(there: _Checkout) -> tuple[list[str], list[str]]:
    there.take_out(*_RULES)
    assert not set(_RULES) & set(there.allowed())
    there.launch(_GIVEN, "pin-break-ruling")
    assert set(_RULES) <= set(there.allowed())
    return [], []


def _a_new_entry_at_a_pin_break(there: _Checkout) -> tuple[list[str], list[str]]:
    there.launch(_OTHERS, "pin-break-ruling")
    return [_OTHER_RULE], []


def _the_rule_of_an_entry_since_dropped_out(there: _Checkout) -> tuple[list[str], list[str]]:
    there.launch(_OTHERS)
    there.take_out(_RULES[0])
    return [], [_RULES[0]]


# Each change of UCG's own rules since the launch of the current segment: what makes it, which gives the rules of UCG's that
# are in the files now and not in the launch's list, and those that are in that list and no longer in the files.
_OWN_RULES = {
    "a-new-start-path-after-a-re-arm": _a_new_start_path,
    "the-kernel-rule-taken-out": _the_kernel_rule_out,
    "an-entrys-rule-taken-out": _an_entrys_rule_out,
    "every-entrys-rule-taken-out-and-back-after-a-pin-break": _every_entrys_rule_out_and_back,
    "a-new-entry-at-a-pin-break": _a_new_entry_at_a_pin_break,
    "the-rule-of-an-entry-an-earlier-segment-alone-holds-taken-out": _the_rule_of_an_entry_since_dropped_out,
}
_PLACES = ("the-main-checkouts-file", "the-worktrees-own-file", "both-files")


@pytest.mark.parametrize("place", _PLACES)
@pytest.mark.parametrize("change", list(_OWN_RULES))
def test_ucgs_own_rules_left_out(change, place, launch_repository, tmp_path):
    there = _Checkout(place, launch_repository, tmp_path)
    added, removed = _OWN_RULES[change](there)
    held, launched = there.allowed(), there.launched()
    assert ([rule for rule in held if rule not in launched], [rule for rule in launched if rule not in held]) == (added, removed)
    # A person's own approvals in each file that holds UCG's rules, and the first rule each held before UCG taken out.
    gone = {json.loads(path.read_bytes())["permissions"]["allow"][0] for path in there.armed}
    assert not gone & {*_RULES, _OTHER_RULE, _rule(there.world.start)}
    for path in there.read:
        there.edit(path, lambda allow: [rule for rule in allow if rule not in gone])
    persons = {path: _PERSONS[number :: len(there.armed)] for number, path in enumerate(there.armed)}
    for path, rules in persons.items():
        assert rules and not set(rules) & set(there.allowed())
        there.edit(path, lambda allow, rules=rules: [*allow, *rules])
    seen = there.started()
    _passes(seen)
    assert seen.out["checks"][_CHECK] == {
        "asked": True,
        "segment": there.segment,
        "paths": [str(path) for path in there.read],
        "added": [rule for path in there.read for rule in persons.get(path, [])],
        "removed": [rule for rule in launched if rule in gone],
        "unread": None,
    }
    assert seen.out["checks"][_CHECK]["removed"] != []


# ---------------------------------------------------------------------------
# Every other key of the file
# ---------------------------------------------------------------------------


def _own_hook_group(settings: dict) -> None:
    settings["hooks"]["PostToolUse"][0]["hooks"][0]["command"] = "echo sample-changed"


def _the_guards_hook_group(settings: dict) -> None:
    settings["hooks"]["PreToolUse"][0]["hooks"][0]["timeout"] = 61


# Each case: the change, and a word it puts in the file that the listing must not hold.
_OTHER_KEYS = {
    "the-operators-own-hook-group": (_own_hook_group, "sample-changed"),
    "the-guards-hook-group": (_the_guards_hook_group, "timeout"),
    "deny": (lambda settings: settings["permissions"]["deny"].append("Read(//sample-changed/**)"), "sample-changed"),
    "ask": (lambda settings: settings["permissions"]["ask"].append("Bash(sample-changed:*)"), "sample-changed"),
    "default-mode": (lambda settings: settings["permissions"].update(defaultMode="acceptEdits"), "acceptEdits"),
    "additional-directories": (lambda settings: settings["permissions"]["additionalDirectories"].append("/sample-changed"), "sample-changed"),
}


@pytest.mark.parametrize("case", list(_OTHER_KEYS))
def test_other_keys_red(case, approved):
    change, word = _OTHER_KEYS[case]
    _save(approved, _SAVED)
    _edit(approved, change)
    seen = _story_start(approved)
    assert (seen.code, seen.out["armed"], seen.failing) == (1, False, ["pin"]), seen.out["reasons"]
    # The reason names the settings file, and nothing of the approval.
    [said] = seen.out["reasons"]
    assert said.startswith("pin-mismatch: ") and str(_settings(approved)) in said and _SAVED not in said, said
    [difference] = seen.check["differences"]
    assert difference["path"] == str(_settings(approved)) and _SAVED not in json.dumps(seen.check)
    # The listing names the approval, and nothing of the other change.
    assert _listing(seen) == _listed(approved, [_SAVED], []) and word not in json.dumps(_listing(seen))
    assert [red["check"] for red in _start_entry(approved)["reds"]] == ["pin"]


# ---------------------------------------------------------------------------
# The baseline
# ---------------------------------------------------------------------------


def _after_a_pin_break(pinned: _Pinned) -> list[str]:
    _broken(pinned)
    return ["pin-break", "pin-write", "pin-break-consumed"]


def _after_a_re_arm(pinned: _Pinned) -> list[str]:
    fixture = pinned.fixture
    _break(fixture, pinned.tmp_path, "hook-command-not-in-the-kernel-start-form", pinned.start, str(_common(pinned)))
    done = _rearm(fixture, env=_without_run_values(fixture.env), answer=_TYPED)
    assert done.returncode == 0, done.stderr
    settings = json.loads(_settings(pinned).read_bytes())
    [pinned.hook] = [item["command"] for group in settings["hooks"]["PreToolUse"] for item in group["hooks"]]
    return ["rearm"]


def _after_both(pinned: _Pinned) -> list[str]:
    return [*_after_a_pin_break(pinned), *_after_a_re_arm(pinned)]


_KEPT = {"a-pin-break": _after_a_pin_break, "a-re-arm": _after_a_re_arm, "a-pin-break-and-a-re-arm": _after_both}


@pytest.mark.parametrize("case", [*_KEPT, "the-launch-of-a-later-segment"])
def test_baseline_kept_across_break(case, approved):
    segment, held = approved.segment, [json.loads(line)["entry"] for line in _segment_file(approved).read_text(encoding="utf-8").splitlines()]
    _save(approved, _SAVED)
    _edit(approved, lambda settings: settings["permissions"]["allow"].remove(_READS))
    if case in _KEPT:
        written = _KEPT[case](approved)
        # The same segment, and the entries of the pin break or the re-arm, which name no list, after the launch's.
        assert approved.segment == segment
        entries = [json.loads(line) for line in _segment_file(approved).read_text(encoding="utf-8").splitlines()]
        assert [entry["entry"] for entry in entries] == [*held, *written]
        assert [entry["entry"] for entry in entries if "permissions_allow" in entry] == ["launch"]
        added, removed = [_SAVED, _LATER_SAVED], [_READS]
    else:
        # The later segment's launch holds a list of its own, and the earlier one's is told against no more.
        _in_a_new_segment(approved, _declaration(5))
        assert approved.segment > segment
        added, removed = [_LATER_SAVED], []
    _save(approved, _LATER_SAVED)
    seen = _story_start(approved)
    _passes(seen)
    assert _listing(seen) == _listed(approved, added, removed)


# ---------------------------------------------------------------------------
# What changed is not known
# ---------------------------------------------------------------------------


def _holds(content: str | bytes):
    """The change that puts `content` in the place of what the settings file holds."""
    data = content.encode("utf-8") if isinstance(content, str) else content
    return lambda pinned: _settings(pinned).write_bytes(data)


def _is_a_folder(pinned: _Pinned) -> None:
    _settings(pinned).unlink()
    _settings(pinned).mkdir()


def _with_allow(value: object):
    return lambda pinned: _edit(pinned, lambda settings: settings["permissions"].update(allow=value))


def _with_permissions(value: object):
    return lambda pinned: _edit(pinned, lambda settings: settings.update(permissions=value))


# Each state of the settings file: the change, and what the listing says of it.
_FILE_STATES = {
    "absent": (lambda pinned: _settings(pinned).unlink(), "it is absent"),
    "a-pipe": (lambda pinned: _is_a_pipe(_settings(pinned)), "it is no regular file"),
    "a-folder": (_is_a_folder, "it is no regular file"),
    "no-utf-8": (_holds(b'{"permissions": {"allow": ["\xff"]}}'), "it is no UTF-8 text"),
    "no-json": (_holds("{"), "it holds no JSON UCG reads"),
    "nested-too-deep": (_holds(_NESTED), "its JSON is nested too deep to read"),
    "no-json-object": (_holds("[]"), "it holds no JSON object"),
    "permissions-that-is-no-object": (_with_permissions(["sample"]), "its permissions is no JSON object"),
    "permissions-that-is-null": (_with_permissions(None), "its permissions is no JSON object"),
    "an-allow-that-is-a-text": (_with_allow("sample"), "its permissions.allow is no list"),
    "an-allow-that-is-an-object": (_with_allow({_RUNS: True}), "its permissions.allow is no list"),
    "an-allow-that-is-null": (_with_allow(None), "its permissions.allow is no list"),
    "an-entry-that-is-no-text": (_with_allow([_READS, 61]), "its permissions.allow holds an entry that is no text"),
}
# The states in which nothing but the allow list differs, which the pin check leaves out.
_ALLOW_ALONE = [name for name in _FILE_STATES if name.startswith("an-")]


def _launch_entry(change):
    """The change that makes `change` in the launch entry of the segment record."""

    def made(pinned: _Pinned) -> None:
        entries = [json.loads(line) for line in _segment_file(pinned).read_text(encoding="utf-8").splitlines()]
        [launch] = [entry for entry in entries if entry["entry"] == "launch"]
        change(launch)
        _segment_file(pinned).write_text("".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8")

    return made


_NO_LIST = "its launch entry holds no list of texts under permissions_allow"
# Each state of the launch entry, as the file states above.
_BASELINE_STATES = {
    "a-launch-entry-with-no-list": (_launch_entry(lambda launch: launch.pop("permissions_allow")), _NO_LIST),
    "a-launch-entry-whose-list-is-null": (_launch_entry(lambda launch: launch.update(permissions_allow=None)), _NO_LIST),
    "a-launch-entry-whose-list-is-a-text": (_launch_entry(lambda launch: launch.update(permissions_allow=_RUNS)), _NO_LIST),
    "a-launch-entry-that-holds-no-text": (_launch_entry(lambda launch: launch.update(permissions_allow=[_RUNS, 61])), _NO_LIST),
}


@pytest.mark.parametrize("case", [*_FILE_STATES, *_BASELINE_STATES])
def test_what_changed_is_not_known(case, approved):
    change, words = {**_FILE_STATES, **_BASELINE_STATES}[case]
    change(approved)
    seen = _story_start(approved)
    at = _settings(approved) if case in _FILE_STATES else _segment_file(approved)
    assert _listing(seen) == _listed(approved, None, None, f"{at}: {words}")
    # The listing itself fails nothing: what fails beside it is what the pin and the hooks read of the same file.
    if case in _ALLOW_ALONE or case in _BASELINE_STATES:
        _passes(seen)
    else:
        assert "pin" in seen.failing and set(seen.failing) <= {"pin", "hooks"}, seen.failing
    assert not any("permissions.allow" in reason or "permissions_allow" in reason for reason in seen.out["reasons"])


def _module(name: str):
    """A module of the kernel's `lib`, loaded inside a test's body."""
    _records()
    import importlib

    return importlib.import_module(f"lib.{name}")


@pytest.fixture
def preflight(monkeypatch):
    """`preflight_check.py`, loaded as a module."""
    import importlib.util

    _records()
    spec = importlib.util.spec_from_file_location("ucg_preflight_of_the_saved_approvals", _SCRIPTS / "preflight_check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_where_nothing_is_compared(preflight, launch_repository, tmp_path):
    # A repository no launch pinned holds no list to compare with: nothing is asked, whatever its settings file holds.
    fixture = launch_repository
    settings = fixture.repo / _SETTINGS
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text(json.dumps(_BEFORE), encoding="utf-8")
    done = fixture.run(args=("--assert-armed", "--story", _FIRST))
    nothing = {"segment": None, "paths": [str(settings)], "added": None, "removed": None}
    assert json.loads(done.stdout)["checks"][_CHECK] == {"asked": False, **nothing, "unread": None}
    # Where it cannot be told whether a repository is pinned, what changed is not known.
    untold = preflight._assert_saved_approvals(fixture.repo, preflight._Place(None, untold="sample words"))
    assert untold == {"asked": True, **nothing, "unread": "sample words"}


@pytest.mark.parametrize("error", [PermissionError(13, "sample reason", "/sample/segments"), ValueError("sample words")], ids=["of-the-system", "of-a-record"])
def test_an_error_on_the_way_ends_in_the_listing(error, approved, preflight, monkeypatch):
    def failing(*_args):
        raise error

    monkeypatch.setattr(preflight.pin_common, "current_segment", failing)
    seen = preflight._assert_saved_approvals(approved.repo, preflight._Place(_common(approved)))
    assert (seen["added"], seen["removed"], seen["segment"]) == (None, None, None)
    assert seen["unread"] == ("/sample/segments cannot be read or written (sample reason); make it readable and writable for this account again" if isinstance(error, OSError) else "sample words")


# ---------------------------------------------------------------------------
# The two readings
# ---------------------------------------------------------------------------

_LISTS = {
    "a-list-as-it-stands": ({"permissions": {"allow": [_RUNS, _READS, _RUNS, _ANY]}}, [_RUNS, _READS, _RUNS, _ANY]),
    "an-empty-list": ({"permissions": {"allow": []}}, []),
    "permissions-with-no-allow": ({"permissions": {"deny": [_RUNS]}}, []),
    "no-permissions": ({"allow": [_RUNS], "hooks": {}}, []),
}


@pytest.mark.parametrize("case", list(_LISTS))
def test_the_allow_list_of_a_settings_file(case, tmp_path):
    content, held = _LISTS[case]
    path = tmp_path / "settings.local.json"
    path.write_text(json.dumps(content), encoding="utf-8")
    assert _module("settings_layers").allow_list(path) == held


def test_a_settings_file_closed_to_reads(tmp_path):
    if os.geteuid() == 0:
        pytest.skip("the superuser reads a file whatever its mode is")
    path = tmp_path / "settings.local.json"
    path.write_text("{}", encoding="utf-8")
    path.chmod(0)
    with pytest.raises(PermissionError) as refused:
        _module("settings_layers").allow_list(path)
    assert _module("segment_summary")._why(refused.value, path) == "it cannot be read (PermissionError)"


@pytest.fixture
def records(tmp_path, monkeypatch):
    """A repository whose records the test writes."""
    return summary_records.Records(tmp_path, monkeypatch)


def test_the_segments_own_launch_is_the_baseline(records):
    told = _module("segment_summary").saved_approvals
    first, second, third = summary_records.FIRST, summary_records.SECOND, summary_records.THIRD
    records.launch(first, 1, reason="first-launch")
    records.approve(_SAVED)
    records.launch(second, 2)
    settings = records.approve(_LATER_SAVED)
    # Each segment's own launch entry, the first one it holds, and no other segment's.
    assert told(records.common, first, settings) == ([_LATER_SAVED], [summary_records.APPROVED], None)
    records.append(records.record(second), {"entry": "launch", "permissions_allow": [_LATER_SAVED]})
    assert told(records.common, second, settings) == ([_LATER_SAVED], [_SAVED], None)
    # An entry the launch found twice there is removed once.
    twice = {"entry": "launch", "permissions_allow": [_SAVED, _LATER_SAVED, _SAVED]}
    fourth = "seg-20260104T000000Z"
    records.append(records.record(fourth), twice)
    assert told(records.common, fourth, settings) == ([], [_SAVED], None)
    # A segment whose launch stopped holds none, and what changed is then not known.
    records.launch(third, 3, stops="launch")
    said = f"it holds no launch entry, so the launch of {third} did not complete"
    assert told(records.common, third, settings) == (None, None, (records.record(third), said))
    records.record(third).unlink()
    assert told(records.common, third, settings) == (None, None, (records.record(third), "it is absent"))
    # A record that lost entries a pin copy shows it held says nothing of whether the launch completed.
    fifth = "seg-20260105T000000Z"
    records.launch(fifth, 5)
    kept = [line for line in records.record(fifth).read_text(encoding="utf-8").splitlines(True) if json.loads(line)["entry"] not in ("pin-write", "launch")]
    records.record(fifth).write_text("".join(kept), encoding="utf-8")
    lost = f"it no longer holds an entry another record shows that it held, so whether the launch of {fifth} completed is not known"
    assert told(records.common, fifth, settings) == (None, None, (records.record(fifth), lost))
    # And no segment at all, where no record reads.
    assert told(records.common, None, settings) == (None, None, (records.segments, "no segment record under it reads"))
    # Both the record and the file do not read: the record is named, since without it there is nothing to compare with.
    settings.unlink()
    assert told(records.common, third, settings).unread[0] == records.record(third)
    assert told(records.common, second, settings) == (None, None, (settings, "it is absent"))


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
