#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the entry each story start leaves in the tip record, and for what reads it back.

On a repository a segment launch pinned, `preflight_check.py --assert-armed
--story <id>` appends one story-start entry to `tip/<segment id>.jsonl` under
the state root. `lib/ucg_records.py` reads the entries: the story a session is
on, the stories a segment gated, and the entry of each start of a run.

- `test_entry_fields`: every field of the entry, in a run told by the session's
  id, by its process after `/clear`, and beside a later run of another session;
  in no run, where the entry holds no run id and no outcome, whoever started a
  story before, and nothing turns RED; with another run, session and story named
  in the call's options, the environment and `.current-story`, none of which is
  read; and on a checkout that is not armed, each check that can turn RED, with
  what it read. It holds the `claude` process that made the call. The manifest it
  prints gains no key.
- `test_tips_of_each_branch`: each protected branch and the branch checked out,
  the Epic branch the launch named where the start is on no other, a branch that
  does not exist with no tip and a tag of a branch's name not read; a detached
  HEAD names none.
- `test_program_valued_git_keys`, `test_a_git_key_that_holds_a_line_end` and
  `test_git_keys_where_git_does_not_answer`:
  the keys of the repository's own configuration whose value is a program, each
  once, and no other, none of the account's own among them; none of them a RED;
  a key whose middle part holds a character some reader ends a line at, whole;
  null where git cannot read that configuration.
- `test_previous_outcome_recorded`: whose outcome a start records, by the order
  of the run's starts and the closing entries there are; that outcome under the
  profile the run record holds, on the gate files in the folders the current
  segment's record holds, whatever the default folders, an older segment's, the
  call's own option or another run's record names; and what cannot be
  recomputed, unreadable with its reason.
- `test_a_start_whose_run_record_was_changed`: with the run's record changed in
  its gate profile or its checkout, which its launch entry holds too, the start is
  RED for the record, and it names the run and the story before by that entry.
- `test_current_story_from_entry`: the latest start of the session's run,
  whatever `.current-story` says, and whatever another run, a session in no run
  or an older segment recorded.
- `test_gated_count_across_epic_close` and `test_gated_stories_of_a_segment`:
  one outcome per story, the latest, through the close of an Epic.
- `test_patch_update_no_red`: the recorded start path led to another real path
  gives no RED, and the entry holds the new one.
- `test_check_ran_at_every_start`: one entry for each start, a re-entered
  story's two among them, and the share of the starts that have one.
- `test_a_call_that_names_no_story_records_none` and
  `test_a_repository_with_no_pin_records_none`: no entry, the manifest as it is
  with one.
- `test_a_check_of_a_story_records_none`: with `--no-start` the call prints what
  a start of that story prints and records none, so the session stays on the
  story it is on; `test_no_start_belongs_to_the_armed_check`: without
  `--assert-armed` the option is refused.
- `test_refused_where_the_start_cannot_be_recorded`: one line on stderr that
  names the cause and the way out, nothing on stdout, exit 1 and no entry; where
  the cause is the tip record the entry would go to, which does not read, the
  start stops instead, its line in the manifest too, and nothing is appended.
- `test_a_damaged_record_the_run_has_no_part_in`: an older segment's record,
  and a file that is no segment's, stop no start.
- `test_each_reader_takes_an_entry_with_and_without_a_process`: each reader of the
  tip record makes the same of an entry that names its process, of one that holds
  null there, and of one an earlier build wrote with neither key; and the next
  start and the end of the run go through beside each.
- `test_a_start_that_cannot_tell_its_process_names_none`: null under both keys.
- `test_a_start_beside_a_lost_tip_record`: a start makes the record again.
- `test_gate_prose_names_assessment_paths`: `gate.md` says beside each of its
  production calls of the evaluator where the story's two assessments are kept.

A process named `claude` that the test starts stands in for Claude Code
(`stand_in_claude.py`), and each call goes through the guard the segment launch
armed, on the shared launch fixture in `conftest.py`. Every name, key and value
is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import functools
import importlib.util
import json
import os
import platform
import shlex
import shutil
import subprocess
import sys
import types
from datetime import datetime, timezone
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_TESTS = _SCRIPTS / "tests"
_GATE = _SCRIPTS.parent / "references" / "gate.md"
_KERNEL_FLAGS = ("-I", "-S", "-B")
_EPIC_BRANCH = "ultracode/epic-61"
# The run value that names the folder the sweep markers are in.
_IMPL = "implementation_artifacts"
_UTC = "%Y-%m-%dT%H:%M:%SZ"
_FIRST, _SECOND, _THIRD = "61-1-sample-story", "61-2-sample-story", "61-3-sample-story"
_OTHER_SESSION = "another-sample-session"
_MANIFEST_KEYS = {"armed", "checks", "reasons", "handoff"}
# An older segment than any a test launches, and a later one.
_OLDER, _LATER = "seg-20010101T000000Z", "seg-29990101T000000Z"


def _helper(name: str):
    if str(_TESTS) not in sys.path:
        sys.path.insert(0, str(_TESTS))
    return __import__(name)


def _records():
    """The record library, loaded inside a test's body."""
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from lib import ucg_records

    return ucg_records


def _append(path: Path, entry: dict) -> None:
    """An entry written as the kernel writes one."""
    _records()
    from lib import record_io

    path.parent.mkdir(parents=True, exist_ok=True)
    record_io.append(path, {"schema": 1, **entry})


class _Pinned:
    """A repository a segment launch pinned, its record holding the workflow values `values`, on its Epic branch, and
    the calls its sessions make there."""

    def __init__(self, fixture, tmp_path: Path, values: dict | None = None):
        self.repo, self.tmp_path, self.env = fixture.repo, tmp_path, fixture.env
        self.assessments = fixture.repo / "_bmad-output" / "test-artifacts"
        self.trace = self.assessments / "traceability"
        self.artifacts = fixture.repo / "_bmad-output" / "implementation-artifacts"
        if values is None:
            values = {"trace_output_dir": str(self.trace), "test_artifacts": str(self.assessments), _IMPL: str(self.artifacts)}
        done = fixture.run(args=("--workflow-values", json.dumps(values)))
        assert done.returncode == 0, done.stderr
        launch = json.loads(done.stdout)["launch"]
        self.git("checkout", "-q", "-b", _EPIC_BRANCH)
        self.start_path, self.segment = launch["interpreter"]["start_path"], launch["segment"]
        self.pin_file = fixture.repo / ".git" / "ucg" / "pin.json"
        self.pin = json.loads(self.pin_file.read_text(encoding="utf-8"))
        self.state_root = Path(self.pin["state_root"])
        self.settings_file = fixture.repo / ".claude" / "settings.local.json"
        settings = json.loads(self.settings_file.read_text(encoding="utf-8"))
        self.hook = settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
        self.common_dir = fixture.repo / ".git"

    def git(self, *args: str) -> str:
        return _helper("ucg_git").git(self.repo, *args).strip()

    def tip(self, branch: str) -> str:
        return self.git("rev-parse", branch)

    # The calls.

    def call(self, script: str, *args: str, **changed) -> str:
        """The shell text of one tool call of a session: the armed guard on the call's hook input, `changed` in place,
        then the call."""
        command = shlex.join([self.start_path, *_KERNEL_FLAGS, str(_SCRIPTS / script), *args])
        event = self.tmp_path / f"sample-event-{len(list(self.tmp_path.glob('sample-event-*')))}"
        event.write_text(json.dumps(_helper("stand_in_claude").hook_input(command, self.repo, **changed)), encoding="utf-8")
        return f"CLAUDE_PID=$PPID /bin/sh -c {shlex.quote(self.hook)} < {shlex.quote(str(event))} && {command}"

    def launch(self, profile: str = "light", epic: str = "61", **changed) -> str:
        return self.call("run_launch.py", "--epic", epic, "--profile", profile, "--mode", "attended", **changed)

    def start(self, story: str | None, *options: str, **changed) -> str:
        """A story start of `story`, with `options` beside the call's own; the same call with no story for None."""
        named = () if story is None else ("--story", story)
        project = ("--project-root", str(self.repo), "--impl-artifacts", str(self.artifacts))
        return self.call("preflight_check.py", *project, "--assert-armed", *named, *options, **changed)

    def named_elsewhere(self, run: dict, session: str, story: str) -> tuple[str, ...]:
        """Another run, session and story, each named where a start could take it from in place of its own source:
        `session` in the environment of every later call, `story` in `.current-story`, and the id of `run` in the
        options this returns, which the story loop's own call passes."""
        self.env = dict(self.env, CLAUDE_CODE_SESSION_ID=session)
        self.artifacts.mkdir(parents=True, exist_ok=True)
        (self.artifacts / ".current-story").write_text(story + "\n", encoding="utf-8")
        return ("--run-id", run["run_id"])

    def session(self, *texts: str):
        """One session that makes the calls `texts` one after the other, while each succeeds, and ends; kept as `seen`."""
        self.seen = _helper("stand_in_claude").session(self.tmp_path, self.repo, self.env, " && ".join(texts))
        return self.seen

    def made(self, *texts: str) -> list[dict]:
        """What each call of `session` printed, every one of which must succeed."""
        done = self.session(*texts).done
        assert done.returncode == 0, (done.stdout, done.stderr)
        return _printed(done.stdout)

    def launched(self, **options) -> dict:
        """The run record a launch in a session of its own printed."""
        [printed] = self.made(self.launch(**options))
        return printed["run"]

    # The records.

    def tip_file(self, segment: str | None = None) -> Path:
        return self.state_root / "tip" / f"{segment or self.segment}.jsonl"

    def damage(self, name: str) -> None:
        """A file `name` beside the tip record, that is no log: a line UCG did not write, before whole ones."""
        self.tip_file(name).write_text("sample\n" + self.tip_file().read_text(encoding="utf-8"), encoding="utf-8")

    def entries(self, segment: str | None = None) -> list[dict]:
        return [json.loads(line) for line in self.tip_file(segment).read_text(encoding="utf-8").splitlines()]

    def starts(self, segment: str | None = None) -> list[dict]:
        return [entry for entry in self.entries(segment) if entry["entry"] == "story-start"]

    def close(self, run: dict, story: str, outcome: str, segment: str | None = None) -> None:
        """The closing entry of `run`, with the outcome of `story`."""
        held = {"story": story, "outcome": outcome, "reasons": []}
        _append(self.tip_file(segment), {"entry": "closing", "run_id": run["run_id"], "story_outcome": held})

    # The gate files, in the default folders or in `folder`.

    def gate(self, story: str, status: object = "PASS", folder: Path | None = None) -> None:
        folder = folder or self.trace
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"gate-decision-{story}.json").write_text(json.dumps({"gate_status": status}), encoding="utf-8")

    def assess(self, story: str, nfr: str = "PASS", score: int = 92, folder: Path | None = None) -> None:
        folder = folder or self.assessments
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"nfr-assessment-{story}.md").write_text(f"# NFR\n\n**Overall Status:** {nfr}\n", encoding="utf-8")
        review = f"# Review\n\n**Quality Score**: {score}/100\n\n**Recommendation**: Approve\n"
        (folder / f"test-review-{story}.md").write_text(review, encoding="utf-8")

    def swept(self, story: str, scope: str = "scope=full", folder: Path | None = None) -> None:
        """The marker the story's sweep leaves, with the line `scope` of what it covered."""
        folder = folder or self.artifacts
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f".tests-ran-{story}").write_text(f"baseline=sample\n{scope}\n", encoding="utf-8")


def _printed(text: str) -> list[dict]:
    """Every JSON object `text` holds, one after the other."""
    decoder, found, rest = json.JSONDecoder(), [], text.strip()
    while rest:
        value, end = decoder.raw_decode(rest)
        found.append(value)
        rest = rest[end:].strip()
    return found


def _told(outcome: dict | None) -> tuple[str, str] | None:
    """The story and the outcome a story-start entry records; None where it records none."""
    return None if outcome is None else (outcome["story"], outcome["outcome"])


# ---------------------------------------------------------------------------
# The entry
# ---------------------------------------------------------------------------


def _edit_guard_item(pinned: _Pinned, edit) -> None:
    """The armed guard item of the settings file, changed by `edit`."""
    settings = json.loads(pinned.settings_file.read_text(encoding="utf-8"))
    edit(settings["hooks"]["PreToolUse"][0]["hooks"][0])
    pinned.settings_file.write_text(json.dumps(settings), encoding="utf-8")


def _off_the_epic_branch_with_open_hooks(pinned: _Pinned, tools: Path) -> None:
    pinned.git("checkout", "-q", "main")
    _edit_guard_item(pinned, lambda item: item.pop("onFailure"))


def _hooks_of_another_form(pinned: _Pinned, tools: Path) -> None:
    """The guard in the command form of a release that pinned nothing, with none of the values it read injected."""
    _edit_guard_item(pinned, lambda item: item.update(command="uv run /sample/guard_pretooluse.py"))


def _a_story_skill_gone(pinned: _Pinned, tools: Path) -> None:
    shutil.rmtree(pinned.repo / ".claude" / "skills" / "ucg-dev-story")


def _an_old_claude_code(pinned: _Pinned, tools: Path) -> None:
    (tools / "claude").write_text("#!/bin/sh\necho '2.1.200 (Claude Code)'\n", encoding="utf-8")


# Each case of a start that is not armed: what is wrong, each check that is RED, in the manifest's order, and for each
# one thing its check read. Together they turn every check of the arming RED but the hook environment's, which no pinned
# repository is asked; an edit of the settings file and a skill that is gone change a pinned input too.
_NOT_ARMED = {
    "not-armed": (
        _off_the_epic_branch_with_open_hooks,
        {"branch": ("current", "main"), "hooks": ("guard_on_failure_block", False), "pin": ("faults", [])},
    ),
    "not-armed-by-hooks-of-another-form": (_hooks_of_another_form, {"hooks": ("commands_start_scripts", False), "pin": ("faults", [])}),
    "not-armed-by-a-story-skill-gone": (_a_story_skill_gone, {"skills": ("missing", ["ucg-dev-story"]), "pin": ("faults", [])}),
    "not-armed-by-an-old-claude-code": (_an_old_claude_code, {"cc_version": ("version", "2.1.200 (Claude Code)")}),
}
# Each case of a start in no run that another start came before, by the session that made that one.
_IN_NO_RUN_AFTER = {"in-no-run-after-its-own-story": "sample-session", "in-no-run-after-another-runs-story": _OTHER_SESSION}


@pytest.mark.parametrize(
    "case",
    [
        "in-a-run",
        "after-clear-by-its-process",
        "beside-a-later-run",
        "in-a-run-with-another-named-elsewhere",
        "in-no-run",
        *_IN_NO_RUN_AFTER,
        "in-no-run-with-a-run-named-elsewhere",
        *_NOT_ARMED,
    ],
)
def test_entry_fields(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.git("config", "alias.sample", "!true")
    before, opened = datetime.now(timezone.utc).replace(microsecond=0), pinned.entries()
    run_id, reds, exit_code = None, [], 0
    if case == "in-a-run":
        run, manifest = pinned.made(pinned.launch(), pinned.start(_FIRST))
        run_id = run["run"]["run_id"]
    elif case == "after-clear-by-its-process":
        # The session id the launch recorded is another one; the process is the same.
        run, manifest = pinned.made(pinned.launch(session_id="sample-session-before-clear"), pinned.start(_FIRST))
        run_id = run["run"]["run_id"]
    elif case == "beside-a-later-run":
        # One process launched the two, so the later launch closed neither: the session id tells whose start this is.
        run, later, manifest = pinned.made(pinned.launch(), pinned.launch(session_id=_OTHER_SESSION), pinned.start(_FIRST))
        run_id = run["run"]["run_id"]
        assert later["run"]["run_id"] != run_id and later["closed"] == []
    elif case.endswith("-named-elsewhere"):
        # The session of the call alone says which run the start is in: its own, or none.
        own = [pinned.launch()] if case.startswith("in-a-run") else []
        *mine, other = (printed["run"] for printed in pinned.made(*own, pinned.launch(session_id=_OTHER_SESSION)))
        run_id = mine[0]["run_id"] if mine else None
        options = pinned.named_elsewhere(other, _OTHER_SESSION, _THIRD)
        [manifest] = pinned.made(pinned.start(_FIRST, *options))
    elif case == "in-no-run":
        pinned.launched(session_id=_OTHER_SESSION)
        [manifest] = pinned.made(pinned.start(_FIRST))
    elif case in _IN_NO_RUN_AFTER:
        # The story started before has passed its gate, so there is an outcome a start in no run could record.
        run = pinned.launched(session_id=_OTHER_SESSION)
        pinned.gate(_SECOND)
        pinned.swept(_SECOND)
        pinned.made(pinned.start(_SECOND, session_id=_IN_NO_RUN_AFTER[case]))
        opened = pinned.entries()
        assert opened[-1]["story"] == _SECOND
        assert opened[-1]["run_id"] == (run["run_id"] if _IN_NO_RUN_AFTER[case] == _OTHER_SESSION else None)
        [manifest] = pinned.made(pinned.start(_FIRST))
    else:
        run_id = pinned.launched()["run_id"]
        break_it, failing = _NOT_ARMED[case]
        break_it(pinned, launch_repository.bin)
        done = pinned.session(pinned.start(_FIRST)).done
        [manifest] = _printed(done.stdout)
        exit_code = 1
        checks = manifest["checks"]
        assert [name for name, check in checks.items() if isinstance(check, dict) and check.get("ok") is False] == list(failing)
        for name, (key, read) in failing.items():
            assert checks[name][key] == read, checks[name]
        reds = [{"check": name, "inputs": checks[name]} for name in failing]
        assert done.returncode == exit_code
    assert set(manifest) == _MANIFEST_KEYS and manifest["armed"] is (exit_code == 0)

    *held, entry = pinned.entries()
    assert held == opened, "the start left more than one entry"
    written = datetime.strptime(entry["written_at"], _UTC).replace(tzinfo=timezone.utc)
    assert before <= written <= datetime.now(timezone.utc)
    commit = pinned.tip("main")
    assert entry == {
        "schema": 1,
        "entry": "story-start",
        "segment": pinned.segment,
        "run_id": run_id,
        "story": _FIRST,
        "session_id": "sample-session",
        "pid": pinned.seen.pid,
        "start_time": pinned.seen.start_time,
        "written_at": entry["written_at"],
        "pin_digest": pinned.pin["pin_digest"],
        "tips": {_EPIC_BRANCH: commit, "main": commit, "master": None},
        "reds": reds,
        "program_valued_git_keys": ["alias.sample"],
        "interpreter": {"real_path": os.path.realpath(pinned.start_path), "version": platform.python_version()},
        "story_outcome": None,
        "failed_rounds": {"fix_round": None, "count": 0, "counted": False, "repeat": False, "gate_starts": 0, "resets": 0},
        "failed_rounds_carried": {"counted_gate_starts": None, "counted_tip": None, "most_gate_starts": 0, "step_resets": 0},
        "failed_round_stop": None,
    }


def test_tips_of_each_branch(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path, {"protected_branches": ["main", "sample-release"]})
    helper = _helper("ucg_git")
    main, first = pinned.tip("main"), helper.commit(_touched(pinned.repo, "sample-first.txt"), "Sample first")
    pinned.git("checkout", "-q", "-b", "ultracode/epic-62")
    second = helper.commit(_touched(pinned.repo, "sample-second.txt"), "Sample second")
    # A tag may bear a branch's name: the tip is the branch's.
    pinned.git("tag", "main")
    pinned.made(pinned.start("62-1-sample-story"))
    protected = {"main": main, "sample-release": None}
    assert len({main, first, second}) == 3
    # The branch of the other Epic, which the launch named, is another run's: this start holds no tip of it.
    assert pinned.starts()[-1]["tips"] == {**protected, "ultracode/epic-62": second}
    # Nor does a start of each Epic hold a tip of the other's from another branch, or from a detached HEAD, whose name
    # stands for no branch.
    for where in (("main", "--"), ("--detach", "ultracode/epic-62")):
        pinned.git("checkout", "-q", *where)
        for story, own in ((_FIRST, {_EPIC_BRANCH: first}), ("62-1-sample-story", {"ultracode/epic-62": second})):
            assert pinned.session(pinned.start(story)).done.returncode == 1
            assert pinned.starts()[-1]["tips"] == {**protected, **own}


def _touched(repo: Path, name: str) -> Path:
    (repo / name).write_text("sample\n", encoding="utf-8")
    return repo


# Keys whose value git runs, starts as a tool, or reads further keys from, as a configuration file writes them; the
# spelling git prints lowers the section and the name, and leaves the part between them.
_PROGRAMS = (
    "alias.Sample",
    "browser.sample.cmd",
    "browser.sample.path",
    "core.alternateRefsCommand",
    "core.askPass",
    "core.editor",
    "core.fsmonitor",
    "core.gitProxy",
    "core.hooksPath",
    "core.pager",
    "core.sshCommand",
    "credential.helper",
    "credential.https://example.invalid.helper",
    "diff.external",
    "diff.guitool",
    "diff.Sample.command",
    "diff.Sample.textconv",
    "diff.tool",
    "difftool.sample.cmd",
    "difftool.sample.path",
    "filter.Sample.Driver.clean",
    "filter.Sample.Driver.process",
    "filter.Sample.Driver.smudge",
    "gc.recentObjectsHook",
    "gpg.program",
    "gpg.ssh.defaultKeyCommand",
    "gpg.x509.program",
    "guitool.sample.cmd",
    "help.browser",
    "hook.sample.command",
    "imap.tunnel",
    "include.path",
    "includeIf.gitdir:/sample/.path",
    "instaweb.browser",
    "instaweb.httpd",
    "interactive.diffFilter",
    "man.sample.cmd",
    "man.sample.path",
    "man.viewer",
    "merge.guitool",
    "merge.sample.driver",
    "merge.tool",
    "mergetool.sample.cmd",
    "mergetool.sample.path",
    "pager.log",
    "remote.sample.receivepack",
    "remote.sample.uploadpack",
    "remote.sample.vcs",
    "sendemail.ccCmd",
    "sendemail.headerCmd",
    "sendemail.Sample.ccCmd",
    "sendemail.Sample.headerCmd",
    "sendemail.Sample.sendmailCmd",
    "sendemail.Sample.smtpServer",
    "sendemail.Sample.toCmd",
    "sendemail.sendmailCmd",
    "sendemail.smtpServer",
    "sendemail.toCmd",
    "sequence.editor",
    "submodule.sample.update",
    "svn.authorsProg",
    "tar.tar.gz.command",
    "trailer.sample.cmd",
    "trailer.sample.command",
    "uploadpack.packObjectsHook",
    "web.browser",
)
# Keys beside them whose value git does not run, two of which end as one of the others does.
_OTHERS = (
    "color.pager",
    "core.quotePath",
    "diff.Sample.wordRegex",
    "imap.host",
    "merge.sample.name",
    "remote.sample.url",
    "sample.command",
    "sendemail.Sample.smtpUser",
    "sendemail.smtpServerPort",
    "svn.authorsFile",
)
# The keys of both lists git reads as a yes or a no.
_BOOLEANS = ("color.pager", "core.fsmonitor", "core.quotePath")


def _set(repo: Path, key: str) -> str:
    """Write `key` into the repository's own configuration file, as a person would; the key as git prints it."""
    section, _, rest = key.partition(".")
    middle, _, name = rest.rpartition(".")
    head = f'[{section} "{middle}"]' if middle else f"[{section}]"
    with open(repo / ".git" / "config", "a", encoding="utf-8") as file:
        file.write(f"{head}\n\t{name} = {'false' if key in _BOOLEANS else 'sample-value'}\n")
    return ".".join([section.lower(), *([middle] if middle else []), name.lower()])


def test_program_valued_git_keys(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    for key in _OTHERS:
        _set(pinned.repo, key)
    expected = [_set(pinned.repo, key) for key in _PROGRAMS]
    # A key of the account's own configuration is none of the repository's.
    (Path(pinned.env["HOME"]) / ".gitconfig").write_text("[alias]\n\tsample-account = status\n", encoding="utf-8")
    # One key set twice is one key; a name that is no UTF-8 is written with its bytes escaped.
    _set(pinned.repo, "credential.helper")
    config = pinned.common_dir / "config"
    config.write_bytes(config.read_bytes() + b'[filter "sample-\xff"]\n\tclean = sample-value\n')
    [manifest] = pinned.made(pinned.start(_FIRST))
    entry = pinned.starts()[-1]
    assert entry["program_valued_git_keys"] == sorted([*expected, "filter.sample-\\xff.clean"])
    assert (manifest["armed"], entry["reds"]) == (True, [])
    # A configuration git cannot read says nothing of its keys.
    config.write_bytes(config.read_bytes() + b"[sample\n")
    assert pinned.session(pinned.start(_FIRST)).done.returncode == 1
    entry = pinned.starts()[-1]
    assert entry["program_valued_git_keys"] is None
    assert [red["check"] for red in entry["reds"]] == ["branch"]


# The characters text is split into lines at that git takes in a key's middle part; it takes no line feed there.
_LINE_ENDS = {"form-feed": "\f", "carriage-return": "\r", "line-separator": "\u2028"}


@pytest.mark.parametrize("name", [*_LINE_ENDS, "line-feed"])
def test_a_git_key_that_holds_a_line_end(name, tmp_path):
    _records()
    import preflight_check

    helper = _helper("ucg_git")
    repo = helper.init(tmp_path / "sample-repository")
    if name == "line-feed":
        with pytest.raises(AssertionError, match="invalid key"):
            helper.git(repo, "config", "--local", "filter.sample\nname.clean", "sample-value")
        assert preflight_check._program_valued_git_keys(repo) == []
        return
    key = f"filter.sample{_LINE_ENDS[name]}name.clean"
    helper.git(repo, "config", "--local", key, "sample-value")
    assert preflight_check._program_valued_git_keys(repo) == [key]


@pytest.mark.parametrize("error", [FileNotFoundError("sample"), subprocess.TimeoutExpired(["git"], 30)], ids=["not-started", "timed-out"])
def test_git_keys_where_git_does_not_answer(error, tmp_path, monkeypatch):
    _records()
    import preflight_check

    def unanswered(*_args, **_options):
        raise error

    monkeypatch.setattr(preflight_check, "git_call", unanswered)
    assert preflight_check._program_valued_git_keys(tmp_path) is None


# ---------------------------------------------------------------------------
# The previous story's outcome
# ---------------------------------------------------------------------------

# What the gate files of the three stories give, under the light profile.
_GATES = {_FIRST: "PASS", _SECOND: "CONCERNS", _THIRD: "FAIL"}
_AFTER_FIRST, _AFTER_SECOND = (_FIRST, "advance"), (_SECOND, "defer")
# The stories a run starts, in order, and the outcome its last start records.
_ORDERS = {
    "the-story-before-a-new-story": ((_FIRST, _SECOND), _AFTER_FIRST),
    "a-storys-start-right-after-its-own-earlier-start": ((_FIRST, _FIRST), None),
    "the-first-start-of-a-run": ((_FIRST,), None),
    "the-latest-of-two-stories-before": ((_FIRST, _SECOND, _THIRD), _AFTER_SECOND),
    "a-story-re-entered-after-another": ((_FIRST, _SECOND, _FIRST), _AFTER_SECOND),
    "a-story-started-twice-after-another": ((_FIRST, _SECOND, _SECOND), _AFTER_FIRST),
    "after-a-story-whose-gate-failed": ((_FIRST, _THIRD, _SECOND), (_THIRD, "reloop")),
}


def _closed_before(pinned: _Pinned, run: dict) -> None:
    """The run's closing entry with the first story's outcome, then one with the second's."""
    pinned.close(run, _FIRST, "advance")
    pinned.close(run, _SECOND, "defer")


# What stands in the record between the first story's start and the second's, and what the second then records: a
# closing entry of the run that holds the first story's outcome leaves none to record, and no other does.
_CLOSINGS = {
    "a-closing-entry-carries-it": (_closed_before, None),
    "a-closing-entry-carries-another-storys": (lambda pinned, run: pinned.close(run, _THIRD, "advance"), _AFTER_FIRST),
    "a-closing-entry-with-no-outcome": (
        lambda pinned, run: _append(pinned.tip_file(), {"entry": "closing", "run_id": run["run_id"]}),
        _AFTER_FIRST,
    ),
    "another-runs-closing-entry-carries-it": (
        lambda pinned, run: pinned.close({"run_id": "epic-61-20010101T000000Z"}, _FIRST, "advance"),
        _AFTER_FIRST,
    ),
    "the-story-started-again-after-the-closing-entry": (
        lambda pinned, run: (pinned.close(run, _FIRST, "reloop"), pinned.made(pinned.start(_FIRST))),
        _AFTER_FIRST,
    ),
    "a-closing-entry-in-a-later-segment": (lambda pinned, run: pinned.close(run, _FIRST, "advance", _LATER), None),
    "another-runs-later-story": (
        lambda pinned, run: _append(pinned.tip_file(), {**pinned.starts()[-1], "run_id": "epic-61-29990101T000000Z", "story": _THIRD}),
        _AFTER_FIRST,
    ),
    "a-later-story-started-in-no-run": (
        lambda pinned, run: pinned.made(pinned.start(_THIRD, session_id=_OTHER_SESSION)),
        _AFTER_FIRST,
    ),
}


def _without(*names: str):
    """The default workflow values without those named."""
    return lambda pinned_values: {name: value for name, value in pinned_values.items() if name not in names}


def _rewritten(pinned: _Pinned, run: dict, *left_out: str, alike: bool, **fields) -> None:
    """Change the record of `run` and, with `alike`, its launch entry too (launched_run.py)."""
    chain_file = pinned.common_dir / "ucg" / "run-history.jsonl"
    _helper("launched_run")._rewritten(pinned.state_root / "runs", chain_file, run, *left_out, alike=alike, **fields)


def _bad_profile(pinned: _Pinned, run: dict) -> None:
    _rewritten(pinned, run, alike=True, gate_profile="sample-profile")


def _no_checkout(pinned: _Pinned, run: dict) -> None:
    _rewritten(pinned, run, "checkout", alike=True)


def _not_json(pinned: _Pinned, run: dict) -> None:
    (pinned.trace / f"gate-decision-{_FIRST}.json").write_text('{"gate_status": ', encoding="utf-8")


# Each case that recomputes the first story's outcome: the run's profile, what happens to the files or the records
# after the launch, the outcome, and for an unreadable one what its reasons must name.
_RECOMPUTED = {
    "production-with-both-signals-passing": ("production", None, "advance", ""),
    "production-with-a-failed-assessment": ("production", lambda p, run: p.assess(_FIRST, nfr="FAIL"), "reloop", ""),
    "production-with-a-low-review": ("production", lambda p, run: p.assess(_FIRST, score=70), "reloop", ""),
    "light-beside-a-failed-assessment": ("light", lambda p, run: p.assess(_FIRST, nfr="FAIL"), "advance", ""),
    # The gate's own call reads the scope of the story's sweep, and holds back a verdict that moves the story on.
    "light-after-a-full-sweep": ("light", None, "advance", ""),
    "light-after-a-scoped-sweep": ("light", lambda p, run: p.swept(_FIRST, "scope=scoped"), "reloop", "sweep scope is scoped"),
    "production-after-a-scoped-sweep": ("production", lambda p, run: p.swept(_FIRST, "scope=scoped"), "reloop", "sweep scope is scoped"),
    "a-sweep-marker-of-no-scope": ("light", lambda p, run: p.swept(_FIRST, "sample"), "reloop", "carries no scope= line"),
    "no-sweep-marker": ("light", lambda p, run: (p.artifacts / f".tests-ran-{_FIRST}").unlink(), "reloop", "missing or unreadable"),
    "no-gate-decision": (
        "light",
        lambda p, run: (p.trace / f"gate-decision-{_FIRST}.json").unlink(),
        "unreadable",
        "NOT_EVALUATED",
    ),
    "a-gate-decision-that-is-no-json": ("light", _not_json, "unreadable", "NOT_EVALUATED"),
    "a-gate-status-no-release-knows": ("light", lambda p, run: p.gate(_FIRST, "SAMPLE"), "unreadable", "'SAMPLE'"),
    "a-gate-status-that-is-no-text": ("light", lambda p, run: p.gate(_FIRST, 5), "unreadable", "AttributeError"),
    "a-gate-decision-of-no-story-of-the-folder": ("light", lambda p, run: shutil.rmtree(p.trace), "unreadable", "NOT_EVALUATED"),
    "production-with-no-assessment-of-the-story": (
        "production",
        lambda p, run: (p.assessments / f"nfr-assessment-{_FIRST}.md").unlink(),
        "unreadable",
        f"nfr-assessment-{_FIRST}.md",
    ),
    "production-with-no-review-of-the-story": (
        "production",
        lambda p, run: (p.assessments / f"test-review-{_FIRST}.md").unlink(),
        "unreadable",
        f"test-review-{_FIRST}.md",
    ),
    "a-run-of-no-profile-ucg-knows": ("light", _bad_profile, "unreadable", "'sample-profile'"),
    # The start reads its own project's files, and the folders as the segment record holds them.
    "a-run-that-names-no-checkout": ("light", _no_checkout, "advance", ""),
}
# Each case of what the segment record holds: the workflow values the launch recorded, the profile, the outcome and
# what its reasons must name.
_VALUES = {
    "no-trace-folder-in-the-segment-record": (_without("trace_output_dir"), "light", "unreadable", "trace_output_dir"),
    "no-values-in-the-segment-record": (_without("trace_output_dir", "test_artifacts"), "light", "unreadable", "trace_output_dir"),
    "a-trace-folder-that-is-no-text": (lambda values: dict(values, trace_output_dir=["sample"]), "light", "unreadable", "trace_output_dir"),
    "an-empty-trace-folder": (lambda values: dict(values, trace_output_dir=""), "light", "unreadable", "trace_output_dir"),
    "production-with-no-test-artifacts-in-the-segment-record": (_without("test_artifacts"), "production", "unreadable", "test_artifacts"),
    "light-with-no-test-artifacts-in-the-segment-record": (_without("test_artifacts"), "light", "advance", ""),
    "no-implementation-artifacts-in-the-segment-record": (_without(_IMPL), "light", "unreadable", _IMPL),
    "folders-named-from-the-project-root": (
        lambda values: {
            "trace_output_dir": "{project-root}/_bmad-output/test-artifacts/traceability",
            "test_artifacts": "{project-root}/_bmad-output/test-artifacts",
            _IMPL: "{project-root}/_bmad-output/implementation-artifacts",
        },
        "production",
        "advance",
        "",
    ),
}


# Each case where more than the record that decides names a folder or a profile: the profile of the run. The first
# story's outcome is `advance` by the record, and another one by each other source.
_OTHER_SOURCES = {
    "folders-recorded-away-from-the-default-ones": "light",
    "production-with-folders-recorded-away-from-the-default-ones": "production",
    "production-after-a-segment-that-recorded-other-folders": "production",
    "light-between-two-production-runs": "light",
}


def _away(repo: Path) -> dict:
    """The workflow values that name three folders away from the default ones."""
    kept = repo / "sample-kept"
    return {"trace_output_dir": str(kept / "trace"), "test_artifacts": str(kept / "assessments"), _IMPL: str(kept / "sweeps")}


def _start_beside_other_sources(case: str, pinned: _Pinned) -> dict:
    """The entry of the second story's start in the run of `case`, after the first story's."""
    segment, between = pinned.segment, case == "light-between-two-production-runs"
    pinned.assess(_FIRST, nfr="FAIL")
    if not between:
        away = _away(pinned.repo)
        pinned.gate(_FIRST, "FAIL")
        pinned.swept(_FIRST, "scope=scoped")
        pinned.swept(_FIRST, folder=Path(away[_IMPL]))
        pinned.gate(_FIRST, folder=Path(away["trace_output_dir"]))
        pinned.assess(_FIRST, folder=Path(away["test_artifacts"]))
    own = pinned.launch(profile=_OTHER_SOURCES[case])
    # One process launches the three, so no launch closes another's run.
    others = [pinned.launch(profile="production", session_id=session) for session in (_OTHER_SESSION, "third-sample-session")] if between else []
    pinned.made(*others[:1], own, *others[1:])
    pinned.made(pinned.start(_FIRST))
    if case == "production-after-a-segment-that-recorded-other-folders":
        # A re-pin inside the run opens the next segment, whose record names folders of its own.
        segment, segments = _LATER, pinned.state_root / "segments"
        shutil.copytree(segments / pinned.segment, segments / segment)
        _append(segments / segment / "segment.jsonl", {"entry": "workflow-values", "workflow_values": away})
        _append(pinned.state_root / "tip" / f"{segment}.jsonl", {**pinned.entries()[0], "segment": segment})
    # The story loop's own call names a trace output folder too, and `.current-story` a story.
    named = pinned.repo / "sample-named-in-the-call"
    pinned.gate(_FIRST, "CONCERNS", folder=named)
    options = pinned.named_elsewhere({"run_id": "epic-61-20010101T000000Z"}, _OTHER_SESSION, _THIRD)
    pinned.made(pinned.start(_SECOND, *options, "--trace-output", str(named)))
    return pinned.starts(segment)[-1]


@pytest.mark.parametrize("case", [*_ORDERS, *_CLOSINGS, *_RECOMPUTED, *_VALUES, *_OTHER_SOURCES])
def test_previous_outcome_recorded(case, launch_repository, tmp_path):
    changed, profile, named = (lambda values: values), "light", ""
    if case in _VALUES:
        changed, profile, outcome, named = _VALUES[case]
    output = launch_repository.repo / "_bmad-output"
    artifacts, sweeps = output / "test-artifacts", str(output / "implementation-artifacts")
    recorded = changed({"trace_output_dir": str(artifacts / "traceability"), "test_artifacts": str(artifacts), _IMPL: sweeps})
    if case.endswith("-away-from-the-default-ones"):
        recorded = _away(launch_repository.repo)
    pinned = _Pinned(launch_repository, tmp_path, recorded)
    for story, status in _GATES.items():
        pinned.gate(story, status)
        pinned.assess(story)
        pinned.swept(story)

    if case in _ORDERS:
        stories, expected = _ORDERS[case]
        pinned.made(pinned.launch(), *(pinned.start(story) for story in stories))
        assert [entry["story"] for entry in pinned.starts()] == list(stories)
        assert pinned.starts()[0]["story_outcome"] is None
    elif case in _CLOSINGS:
        between, expected = _CLOSINGS[case]
        run = pinned.launched()
        pinned.made(pinned.start(_FIRST))
        between(pinned, run)
        pinned.made(pinned.start(_SECOND))
    elif case in _OTHER_SOURCES:
        last, expected = _start_beside_other_sources(case, pinned), _AFTER_FIRST
    else:
        between = None
        if case in _RECOMPUTED:
            profile, between, outcome, named = _RECOMPUTED[case]
        run = pinned.launched(profile=profile)
        if between is not None:
            between(pinned, run)
        pinned.made(pinned.start(_FIRST), pinned.start(_SECOND))
        expected = (_FIRST, outcome)

    entry = last if case in _OTHER_SOURCES else pinned.starts()[-1]
    held = entry["story_outcome"]
    assert _told(held) == expected, held
    if expected is not None:
        # A story that passed its gate holds the number of its gate-start entries too.
        assert set(held) == {"story", "outcome", "reasons", *(("gate_starts",) if held["outcome"] in ("advance", "defer") else ())}
        assert held["reasons"] and all(isinstance(reason, str) for reason in held["reasons"])
        assert named in " ".join(held["reasons"]), held
    # Whatever the outcome reads, the start stands and turns no RED.
    assert entry["reds"] == []


# Each change of a run's record that its launch entry does not hold: the fields left out and those that change.
_LOST_RECORDS = {
    "a-run-record-of-no-profile-ucg-knows": ((), {"gate_profile": "sample-profile"}),
    "a-run-record-that-names-no-checkout": (("checkout",), {}),
}


@pytest.mark.parametrize("case", list(_LOST_RECORDS))
def test_a_start_whose_run_record_was_changed(case, launch_repository, tmp_path):
    output = launch_repository.repo / "_bmad-output"
    artifacts = output / "test-artifacts"
    values = {"trace_output_dir": str(artifacts / "traceability"), "test_artifacts": str(artifacts), _IMPL: str(output / "implementation-artifacts")}
    pinned = _Pinned(launch_repository, tmp_path, values)
    pinned.gate(_FIRST)
    pinned.swept(_FIRST)
    run = pinned.launched()
    pinned.made(pinned.start(_FIRST))
    [first] = pinned.starts()
    assert (first["run_id"], first["reds"]) == (run["run_id"], [])
    left_out, fields = _LOST_RECORDS[case]
    _rewritten(pinned, run, *left_out, alike=False, **fields)
    pinned.session(pinned.start(_SECOND))
    second = pinned.starts()[-1]
    # The launch entry says whose run it is and how its stories are judged, and what the start is RED for is the record.
    assert (second["story"], second["run_id"]) == (_SECOND, run["run_id"])
    assert (second["story_outcome"]["story"], second["story_outcome"]["outcome"]) == (_FIRST, "advance"), second["story_outcome"]
    [red] = second["reds"]
    [field] = [*left_out, *fields]
    assert red["check"] == "run_record" and [told["field"] for told in red["inputs"]["differences"]] == [field]


# ---------------------------------------------------------------------------
# What reads the entries
# ---------------------------------------------------------------------------


def _current(pinned: _Pinned, session: str = "sample-session", process=None) -> str | None:
    return _records().current_story(pinned.common_dir, {"session_id": session}, process)


@pytest.mark.parametrize(
    "case",
    ["the-latest-of-several", "a-story-re-entered", "by-its-process", "another-runs-later-start", "a-later-segment", "no-start-yet", "in-no-run"],
)
def test_current_story_from_entry(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    session, process = "sample-session", None
    if case == "no-start-yet":
        pinned.launched()
        # A start another session made, in no run, is no start of this run.
        pinned.made(pinned.start(_FIRST, session_id=_OTHER_SESSION))
        expected = None
    elif case == "in-no-run":
        pinned.made(pinned.launch(), pinned.start(_FIRST))
        session, expected = _OTHER_SESSION, None
    elif case == "a-story-re-entered":
        pinned.made(pinned.launch(), pinned.start(_FIRST), pinned.start(_SECOND), pinned.start(_FIRST))
        expected = _FIRST
    else:
        run = pinned.made(pinned.launch(), pinned.start(_FIRST), pinned.start(_SECOND))[0]["run"]
        expected = _SECOND
        # A closing entry is no start.
        pinned.close(run, _THIRD, "advance")
        if case == "by-its-process":
            session, process = "cleared-sample-session", _records().Process(run["pid"], 1, "claude", run["start_time"])
        elif case == "another-runs-later-start":
            other = {"session_id": _OTHER_SESSION}
            pinned.made(pinned.launch(**other), pinned.start(_THIRD, **other))
            pinned.made(pinned.start(_FIRST, session_id="third-sample-session"))
            assert [entry["run_id"] is None for entry in pinned.starts()] == [False, False, False, True]
            assert _current(pinned, _OTHER_SESSION) == _THIRD
        elif case == "a-later-segment":
            # A start the run makes after a re-pin lies in the next segment's record; a story before the run, in none.
            expected = _THIRD
            for segment, story in ((_LATER, _THIRD), (_OLDER, _FIRST)):
                _append(pinned.tip_file(segment), dict(pinned.starts()[-1], segment=segment, story=story))
            pinned.damage(_OLDER)
    assert _current(pinned, session, process) == expected
    pinned.artifacts.mkdir(parents=True, exist_ok=True)
    for written in ("61-9-another-story\n", _FIRST + "\n", ""):
        (pinned.artifacts / ".current-story").write_text(written, encoding="utf-8")
        assert _current(pinned, session, process) == expected


def test_gated_count_across_epic_close(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    records = _records()
    next_first, next_second = "62-1-sample-story", "62-2-sample-story"
    for story in (_FIRST, _SECOND, next_first):
        pinned.gate(story)
        pinned.swept(story)
    run = pinned.made(pinned.launch(), pinned.start(_FIRST), pinned.start(_SECOND))[0]["run"]
    assert records.gated_stories(pinned.common_dir, pinned.segment) == {_FIRST: "advance"}
    pinned.close(run, _SECOND, "advance")
    _append(records.record_path("epic-close", pinned.common_dir), {"epic": "61", "written_at": "2026-01-02T03:04:05Z"})
    assert list(records.gated_stories(pinned.common_dir, pinned.segment)) == [_FIRST, _SECOND]
    # The next Epic's first story, gated in the same segment, is the segment's third.
    pinned.git("checkout", "-q", "-b", "ultracode/epic-62")
    pinned.made(pinned.launch(epic="62"), pinned.start(next_first), pinned.start(next_second))
    gated = records.gated_stories(pinned.common_dir, pinned.segment)
    assert gated == {_FIRST: "advance", _SECOND: "advance", next_first: "advance"}
    assert list(gated)[2] == next_first and pinned.starts()[-1]["segment"] == pinned.segment


# The outcomes a segment's record holds, in order, and the stories it gated.
_OUTCOMES = {
    "a-story-gated-twice-counts-once-by-its-latest": ([(_FIRST, "reloop"), (_SECOND, "defer"), (_FIRST, "advance")], {_FIRST: "advance", _SECOND: "defer"}),
    "a-story-sent-back-after-it-advanced": ([(_FIRST, "advance"), (_FIRST, "reloop")], {_FIRST: "reloop"}),
    "an-unreadable-outcome-is-no-gate-verdict": ([(_FIRST, "unreadable"), (_SECOND, "advance")], {_SECOND: "advance"}),
    "a-latest-outcome-that-is-unreadable": ([(_FIRST, "advance"), (_SECOND, "advance"), (_FIRST, "unreadable")], {_SECOND: "advance"}),
    "an-unreadable-outcome-before-a-readable-one": ([(_FIRST, "unreadable"), (_FIRST, "defer")], {_FIRST: "defer"}),
    "no-outcome-at-all": ([], {}),
}


@pytest.mark.parametrize("case", list(_OUTCOMES))
def test_gated_stories_of_a_segment(case, tmp_path, monkeypatch):
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "sample-state"))
    common_dir, records = _helper("run_history").Runs(tmp_path).common_dir, _records()
    segment = "seg-20260101T000000Z"
    path = records.record_path("tip-record", common_dir, segment_id=segment)
    held, expected = _OUTCOMES[case]
    _append(path, {"entry": "segment-open", "segment": segment})
    for index, (story, outcome) in enumerate(held):
        told = {"story": story, "outcome": outcome, "reasons": []}
        kind = {"entry": "closing"} if index % 2 else {"entry": "story-start", "story": "61-8-sample-story"}
        _append(path, {**kind, "run_id": "epic-61-20260101T000001Z", "story_outcome": told})
        _append(path, {"entry": "story-start", "story": "61-9-sample-story", "run_id": None, "story_outcome": None})
    # Another segment's outcomes, before it and after it, are not this one's.
    for other in (_OLDER, _LATER):
        told = {"story": "61-7-sample-story", "outcome": "advance", "reasons": []}
        _append(records.record_path("tip-record", common_dir, segment_id=other), {"entry": "closing", "story_outcome": told})
    assert records.gated_stories(common_dir, segment) == expected


def test_patch_update_no_red(launch_repository, tmp_path):
    fixture = launch_repository
    pinned = _Pinned(fixture, tmp_path)
    folder, base = tmp_path / "sample-patched-python", Path(fixture.interpreter)
    (folder / "bin").mkdir(parents=True)
    updated = folder / "bin" / base.name
    shutil.copy2(base, updated)
    (folder / "lib").symlink_to(base.parent.parent / "lib")
    pinned.made(pinned.launch(), pinned.start(_FIRST))
    link = fixture.python / fixture.minor
    assert pinned.start_path == str(link)
    link.unlink()
    link.symlink_to(updated)

    [manifest] = pinned.made(pinned.start(_SECOND))

    before, after = pinned.starts()
    assert (before["interpreter"]["real_path"], after["interpreter"]["real_path"]) == (fixture.interpreter, os.path.realpath(updated))
    assert after["reds"] == [] and manifest["reasons"] == [] and manifest["armed"]
    assert after["interpreter"]["version"] == platform.python_version()


def test_check_ran_at_every_start(launch_repository, tmp_path):
    pinned, records = _Pinned(launch_repository, tmp_path), _records()
    made = [_FIRST, _SECOND, _FIRST]
    run = pinned.made(pinned.launch(), *(pinned.start(story) for story in made))[0]["run"]
    # A start of another session, in no run, is none of this run's.
    pinned.made(pinned.start(_THIRD, session_id=_OTHER_SESSION))
    first, second, again, _ = pinned.starts()
    # An entry of the run that is no start stands for none.
    _append(pinned.tip_file(), {"entry": "sample-entry", "run_id": run["run_id"], "story": _THIRD})
    found = records.starts_with_entries(pinned.common_dir, run, made)
    assert found.entries == [first, second, again] and found.ratio == 1.0
    # A start that left no entry: of a story with none, of one with fewer than its starts, and of another session.
    for starts, entries, ratio in (
        ([_FIRST, _SECOND, _FIRST, _THIRD], [first, second, again, None], 0.75),
        ([_FIRST, _FIRST, _FIRST, _SECOND], [first, again, None, second], 0.75),
        ([_THIRD], [None], 0.0),
        ([], [], None),
    ):
        found = records.starts_with_entries(pinned.common_dir, run, starts)
        assert (found.entries, found.ratio) == (entries, ratio)


# ---------------------------------------------------------------------------
# No entry
# ---------------------------------------------------------------------------


def test_a_call_that_names_no_story_records_none(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    run = pinned.launched()
    held = pinned.tip_file().read_bytes()
    [manifest] = pinned.made(pinned.start(None))
    assert manifest["armed"] and set(manifest) == _MANIFEST_KEYS
    assert pinned.tip_file().read_bytes() == held
    # The call that names one, beside it, is a start.
    pinned.made(pinned.start(_FIRST), pinned.start(None))
    assert [(entry["run_id"], entry["story"]) for entry in pinned.starts()] == [(run["run_id"], _FIRST)]


def test_a_check_of_a_story_records_none(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.made(pinned.launch(), pinned.start(_FIRST), pinned.start(_SECOND))
    held, count = pinned.tip_file().read_bytes(), len(pinned.entries())
    (pinned.artifacts).mkdir(parents=True, exist_ok=True)
    owed = {"kind": "evidence-commit-rejected", "story_id": _FIRST, "source": "sample", "decision_needed": "sample"}
    (pinned.artifacts / f"escalation-{_FIRST}.json").write_text(json.dumps(owed), encoding="utf-8")
    [checked] = pinned.made(pinned.start(_FIRST, "--no-start"))
    assert checked["checks"]["story"]["escalation"]["state"] == "open" and set(checked) == _MANIFEST_KEYS
    assert pinned.tip_file().read_bytes() == held and len(pinned.entries()) == count
    assert _current(pinned) == _SECOND
    # The same call without the option is a start, and prints the same.
    [started] = pinned.made(pinned.start(_FIRST))
    assert started == checked and len(pinned.entries()) == count + 1
    assert _current(pinned) == _FIRST


@pytest.mark.parametrize("mode", ["an-ordinary-call", "a-rollup"])
def test_no_start_belongs_to_the_armed_check(mode, launch_repository):
    done = launch_repository.run(args=("--no-start", *(("--rollup",) if mode == "a-rollup" else ())))
    assert (done.returncode, done.stdout) == (2, "")
    assert "--no-start goes with --assert-armed alone" in done.stderr


# The line of preflight_check.py the armed check starts at, and the seeded copy's: one that leaves a tip record first.
_ARMED_CHECK = "    if args.assert_armed:\n"
_LEAVES_A_RECORD = (
    _ARMED_CHECK
    + """\
        left = ucg_records.record_path("tip-record", ucg_records.find_common_dir(project_root), segment_id="any")
        left.parent.mkdir(parents=True)
        left.write_text("sample")
"""
)


@pytest.mark.parametrize("case", ["the-kernel-as-it-is", "seeded-a-record-left-on-every-repository"])
def test_a_repository_with_no_pin_records_none(case, launch_repository, tmp_path):
    fixture, script = launch_repository, _SCRIPTS / "preflight_check.py"
    seeded = case.startswith("seeded")
    if seeded:
        copy = shutil.copytree(_SCRIPTS, tmp_path / "scripts", ignore=shutil.ignore_patterns("__pycache__", "tests"))
        script = copy / "preflight_check.py"
        source = script.read_text(encoding="utf-8")
        assert source.count(_ARMED_CHECK) == 1
        script.write_text(source.replace(_ARMED_CHECK, _LEAVES_A_RECORD), encoding="utf-8")
    done = fixture.run(script=script, args=("--assert-armed", "--story", _FIRST))
    assert done.returncode == 1 and set(json.loads(done.stdout)) == _MANIFEST_KEYS - {"handoff"}, done.stderr
    left = [path for root in (fixture.state_base, fixture.repo / ".git" / "ucg") for path in root.rglob("*") if path.is_file()]
    assert bool(left) is seeded, left


def _no_segment_record(pinned: _Pinned) -> Path:
    path = pinned.state_root / "segments" / pinned.segment / "segment.jsonl"
    path.unlink()
    return path


def _in_tip_record(line: bytes):
    """What puts `line` before the tip record's entries."""

    def put(pinned: _Pinned) -> Path:
        path = pinned.tip_file()
        path.write_bytes(line + path.read_bytes())
        return path

    return put


def _folder_in_its_place(pinned: _Pinned) -> Path:
    path = pinned.tip_file()
    path.unlink()
    path.mkdir()
    return path


def _newer_pin(pinned: _Pinned) -> Path:
    pinned.pin_file.write_text(json.dumps(dict(pinned.pin, schema=2)), encoding="utf-8")
    return pinned.pin_file


# Each thing that keeps a start from being recorded, and what the refusal must say beside the file it names.
_STOPPED = {
    "no-current-segment": (_no_segment_record, "run preflight_check.py"),
    "a-tip-record-that-is-no-log": (_in_tip_record(b"sample\n"), "is lost: line 1 is not a whole entry"),
    "a-tip-record-of-a-newer-release": (_in_tip_record(b'{"schema":2}\n'), "install that release or a later one"),
    "a-tip-record-that-is-a-folder": (_folder_in_its_place, "is lost: it is no regular file"),
    "a-pin-of-a-newer-release": (_newer_pin, "install that release or a later one"),
    "a-story-id-no-record-can-hold": (None, "'utf-8' codec can't encode"),
}
# Those that keep the start from being armed too, and words of each reason it then gives.
_REASONS_BESIDE = {
    "no-current-segment": ["pin-mismatch: the pin is not the one UCG's records say was written", "UCG hook command is not in the kernel start form"],
    "a-pin-of-a-newer-release": ["a newer UCG release wrote this record"],
}
# The cases whose cause is the tip record the entry would go to. One a newer release wrote in stops the start for the count of
# failed rounds, whose line names the record and its restore; the others are lost, which is a RED of its own.
_STOPS_THE_START = ("a-tip-record-of-a-newer-release",)
_LOSES_THE_RECORD = ("a-tip-record-that-is-no-log", "a-tip-record-that-is-a-folder")


@pytest.mark.parametrize("case", list(_STOPPED))
def test_refused_where_the_start_cannot_be_recorded(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    run = pinned.launched()
    stop, says = _STOPPED[case]
    path = stop(pinned) if stop is not None else None
    held = pinned.tip_file().read_bytes() if pinned.tip_file().is_file() else None
    done = pinned.session(pinned.start(_FIRST if stop is not None else _FIRST + "-\udcff")).done
    said = [line for line in done.stderr.splitlines() if not line.startswith("note: ")]
    if case in _STOPS_THE_START:
        manifest = json.loads(done.stdout)
        assert (done.returncode, manifest["armed"], manifest["checks"]["story"]["route"]) == (1, False, "failed-round-limit"), done.stderr
        assert len(said) == 1 and said[0] == manifest["reasons"][-1], done.stderr
        assert said[0].startswith(f"UltraCode-Goal: the story {_FIRST} stops: ") and said[0].endswith("then make the same call again."), said[0]
        assert says in said[0] and str(path) in said[0], said[0]
        assert (pinned.tip_file().read_bytes() if pinned.tip_file().is_file() else None) == held
        return
    if case in _LOSES_THE_RECORD:
        manifest = json.loads(done.stdout)
        [reason] = manifest["reasons"]
        assert (done.returncode, manifest["armed"], manifest["checks"]["story"]["route"]) == (1, False, "story-boundary"), done.stderr
        assert said == [] and reason.startswith(f"lost-tip-record: the tip record of the segment, {path}, {says}"), reason
        assert "a tip ruling in `/ucg-resolve`" in reason, reason
        assert (pinned.tip_file().read_bytes() if pinned.tip_file().is_file() else None) == held
        return
    assert (done.returncode, done.stdout) == (1, ""), done.stderr
    # Beside that line, each reason the start is not armed for, which no manifest on stdout gives.
    reasons = _REASONS_BESIDE.get(case, [])
    assert len(said) == 1 + len(reasons) and all(words in line for line, words in zip(said[1:], reasons)), done.stderr
    assert said[0].startswith("UltraCode-Goal: preflight_check.py could not record the story start: "), done.stderr
    assert says in said[0] and said[0].endswith("Then make the same call again."), said[0]
    if case not in ("no-current-segment", "a-story-id-no-record-can-hold"):
        assert str(path) in said[0], said[0]
    assert (pinned.tip_file().read_bytes() if pinned.tip_file().is_file() else None) == held
    if held is not None and case == "a-story-id-no-record-can-hold":
        pinned.made(pinned.start(_FIRST))
        assert pinned.starts()[-1]["run_id"] == run["run_id"]


def test_a_damaged_record_the_run_has_no_part_in(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.gate(_FIRST)
    pinned.swept(_FIRST)
    for name in (_OLDER, "segment-notes"):
        pinned.damage(name)
    pinned.made(pinned.launch(), pinned.start(_FIRST), pinned.start(_SECOND))
    assert _told(pinned.starts()[-1]["story_outcome"]) == _AFTER_FIRST


def _guard():
    """The guard hook's module, loaded inside a test's body."""
    spec = importlib.util.spec_from_file_location("sample_guard", _SCRIPTS / "hooks" / "guard_pretooluse.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _plain(held):
    """`held` with no process of an entry in it."""
    if isinstance(held, dict):
        return {name: _plain(value) for name, value in held.items() if name not in ("pid", "start_time")}
    return [_plain(value) for value in held] if isinstance(held, (list, tuple)) else held


def _readings(pinned: _Pinned, run: dict, guard) -> dict:
    """What each reader of the tip record makes of it, the process of each entry aside."""
    records = _records()
    import remediation_commit
    import resolve_write
    import run_launch
    from lib import boundary, branch_tips, launch_steps, segment_summary

    common, segment = Path(os.path.realpath(pinned.common_dir)), pinned.segment
    entries, whole = records.run_entries(common, run), launch_steps.tip_record(common, segment)
    stands, open_incidents = branch_tips.tip_stands(whole.entries, [])
    [launch] = [json.loads(line) for line in (common / "ucg" / "run-history.jsonl").read_text(encoding="utf-8").splitlines()]
    seen = {
        "tip-entries": records.tip_entries(common, segment),
        "run-entries": entries,
        "current-story": records.current_story(common, {"session_id": "sample-session"}, None),
        "stories-started": records.stories_started(entries),
        "previous-story": [records.previous_story(entries, story) for story in (_FIRST, _SECOND, _THIRD)],
        "gated-stories": records.gated_stories(common, segment),
        "starts-with-entries": list(records.starts_with_entries(common, run, [_FIRST, _SECOND, _THIRD])),
        "failed-rounds": [
            list(records.failed_rounds(common, segment, story, fix_round="review", route="IMPLEMENT", epic_tip=None)[:3]) for story in (_FIRST, _SECOND)
        ],
        "the-guards-open-story": guard._unclosed_story(guard._run_entries(str(common), run)),
        "tip-record": [whole.entries, whole.lost, whole.untold],
        "tip-incidents": [branch_tips.tip_incidents(whole.entries), open_incidents],
        "tip-stands": {ref: [stand.base, stand.seen, stand.there] for ref, stand in stands.items()},
        "judged-tips": [branch_tips.judged_tips(entry) for entry in whole.entries],
        "starts-of-the-listing": [[start.segment, start.entry, start.rounds] for start in resolve_write._starts_in(common, segment)],
        "closing-of-the-run": run_launch._closing(common, launch, run),
        "starts-of-the-epic": [run_launch._starts_a_story_of("61", entry) for entry in whole.entries],
        "remediation": run_launch._remediation(common, segment, "61"),
        "breaks-and-rearms": run_launch._breaks_and_rearms(common, segment, "61"),
        "a-start-of-the-session": remediation_commit._story_started(common, segment, "sample-session", records.Process(1, 1, "claude", 1)),
        "open-story-of-the-declaration": boundary._open_story(common, launch),
        "count-of-the-declaration": boundary._counted(common, segment),
        "keys-found": segment_summary._keys_found(segment_summary._told_by(common, segment)[0]),
    }
    return {name: _plain(value) for name, value in seen.items()}


@pytest.mark.parametrize("case", ["null", "neither-key"])
def test_each_reader_takes_an_entry_with_and_without_a_process(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.gate(_FIRST)
    pinned.swept(_FIRST)
    printed = pinned.made(pinned.launch(), pinned.start(_FIRST), pinned.start(_SECOND), pinned.start(_SECOND, "--fix-round", "review"))
    run, process = printed[0]["run"], {"pid": pinned.seen.pid, "start_time": pinned.seen.start_time}
    assert [{name: entry.get(name) for name in process} for entry in pinned.starts()] == [process] * 3
    guard = _guard()
    told = _readings(pinned, run, guard)
    # No reader passed them over.
    assert told["current-story"] == told["the-guards-open-story"] == told["open-story-of-the-declaration"] == _SECOND
    assert told["gated-stories"] == {_FIRST: "advance"} and len(told["keys-found"]) == len(told["starts-of-the-listing"]) == 3
    # The same record with entries that name no process, as an earlier build wrote them or a start that cannot tell it does.
    entries = [{**entry, "pid": None, "start_time": None} if entry["entry"] == "story-start" else entry for entry in pinned.entries()]
    if case == "neither-key":
        entries = [_plain(entry) for entry in entries]
    pinned.tip_file().write_text("".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8")
    assert _readings(pinned, run, guard) == told
    assert _records().latest_process(pinned.common_dir, run) == (run["pid"], run["start_time"])
    # And the calls that read the record go through beside them.
    pinned.made(pinned.start(_THIRD), pinned.call("run_launch.py", "--end"))
    last, closing = [entry for entry in pinned.entries() if entry["entry"] in ("story-start", "closing")][-2:]
    assert (last["story"], last["pid"], closing["entry"], closing["run_id"]) == (_THIRD, pinned.seen.pid, "closing", run["run_id"])


# A call whose slot is there and whose `claude` process is not known.
_TELLS = "    return _Call(common_dir, ucg_records.take_handoff(common_dir, walk, old=True), walk.ancestor)\n"
_TELLS_NONE = "    return _Call(common_dir, ucg_records.take_handoff(common_dir, walk, old=True), None)\n"


def test_a_start_that_cannot_tell_its_process_names_none(launch_repository, tmp_path, monkeypatch):
    scripts = tmp_path / "sample-kernel" / "scripts"
    shutil.copytree(_SCRIPTS, scripts, ignore=shutil.ignore_patterns("__pycache__", "tests"))
    source = (scripts / "preflight_check.py").read_text(encoding="utf-8")
    assert source.count(_TELLS) == 1
    (scripts / "preflight_check.py").write_text(source.replace(_TELLS, _TELLS_NONE), encoding="utf-8")
    monkeypatch.setitem(globals(), "_SCRIPTS", scripts)
    launch = functools.partial(launch_repository.run, script=scripts / "preflight_check.py")
    pinned = _Pinned(types.SimpleNamespace(**{**vars(launch_repository), "run": launch}), tmp_path)
    pinned.launched()
    done = pinned.session(pinned.start(_FIRST)).done
    entry = pinned.starts()[-1]
    assert (entry["story"], entry["pid"], entry["start_time"]) == (_FIRST, None, None), done.stderr


def test_a_start_beside_a_lost_tip_record(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    shutil.rmtree(pinned.tip_file().parent)
    done = pinned.session(pinned.start(_FIRST)).done
    [manifest] = _printed(done.stdout)
    [reason] = manifest["reasons"]
    assert (done.returncode, manifest["armed"]) == (1, False) and reason.startswith("lost-tip-record: "), done.stderr
    # No record is begun in its place: one that knows nothing of what the branches did would pass at the next start.
    assert not pinned.tip_file().parent.exists()


def test_a_pin_that_cannot_be_read_is_recorded_as_none(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.pin_file.write_text(json.dumps(dict(pinned.pin, manifest="sample")), encoding="utf-8")
    done = pinned.session(pinned.start(_FIRST)).done
    # The start is not armed, for the pin alone, whose copy 1 the pin library reads as broken, and still leaves its entry.
    [manifest] = _printed(done.stdout)
    assert (done.returncode, manifest["armed"]) == (1, False), done.stderr
    entry = pinned.starts()[-1]
    assert entry["pin_digest"] is None and [red["check"] for red in entry["reds"]] == ["pin", "damaged_pin"], entry


# ---------------------------------------------------------------------------
# The gate's sentence
# ---------------------------------------------------------------------------

_KEPT = (
    "Keep each story's NFR assessment and test review in TEA's test-artifacts folder as `nfr-assessment-<story_id>.md` "
    "and `test-review-<story_id>.md`, the paths this call passes, so the next story start can recompute this story's "
    "outcome."
)
_EVALUATOR_CALL = (
    "run `gate_eval.py --profile production --story <story_id> --nfr <…/nfr-assessment-<story_id>.md> --test-review "
    "<…/test-review-<story_id>.md> --tests-ran {workflow.implementation_artifacts}/.tests-ran-<story_id>`."
)


_RESOLVED = (
    "Resolve `{nfr-assessment.md}` and `{test-review.md}` to this story's `nfr-assessment-<story_id>.md` and "
    "`test-review-<story_id>.md` in TEA's test-artifacts folder, where the next story start reads them, and move there "
    "what TEA wrote under another name or in `{workflow.trace_output_dir}`;"
)


def test_gate_prose_names_assessment_paths():
    text = _GATE.read_text(encoding="utf-8")
    assert text.count(_EVALUATOR_CALL) == 1
    # Once, in the paragraph of the production call, right after it.
    assert text.count(_KEPT) == 1 and f"{_EVALUATOR_CALL} {_KEPT} " in text
    # And in the sentence that resolves the two paths of the call the section spells out.
    call = text.index("--profile production --nfr {nfr-assessment.md} --test-review {test-review.md}")
    assert text.count(_RESOLVED) == 1 and call < text.index(_RESOLVED) < text.index("**`--story` in a shared multi-story trace dir.**")
