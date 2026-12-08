#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the guard's rule that keeps a session from UCG's records on a repository a segment launch pinned.

The guard takes its run values (the protected branches, the implementation-artifacts folder, TEA's test-artifacts
root, the `git` path) from the current segment's record under the state root, and finds the state root through pin
copy 1 in `<git common dir>/ucg/`. On a pinned repository it refuses, with the rule id `G-protected-record-01`, a
Write, Edit, MultiEdit or NotebookEdit call whose path lies under either folder, and a Bash command, other than one
kernel call in the kernel start form, that names a path under either, a read included.

- `test_a_forged_record_is_refused`: each way a session could write a record the guard would then read (a new later
  segment folder by Bash, an append to the current record, the Write tool on a later record) is refused, and a
  `git push origin main` on `main` is still refused after each attempt, the session running each call the guard lets
  through. Its case whose id starts with `seeded` arms a copy of the guard with the rule taken out, and the check
  reports the forge it lets through and the push the forged record then lets through.
- `test_changes_under_the_records_refused`: `rm`, `chmod`, `mv` and `mkdir` under the state root and under
  `<git common dir>/ucg/` are refused, each by its absolute path, by a path under the home folder spelled with `~`,
  by a relative path after a `cd` from a folder outside them, and through a link that leads into the folder.
- `test_reading_of_a_path`: the other ways a call reaches the records (a `..` after a link, a glob through a link, a
  brace expansion, a session's own commands that leave the fail-closed state behind them, the file tools, a folder
  that holds the records moved or removed whole, a copy into the folder that holds one) are refused, and what reads
  them or leaves them alone (a Read, Grep and Glob call, a plain read of a folder above them, a kernel call in the
  kernel start form that names a path there, commands that name none) is let through.
- `test_rule_off_where_nothing_is_pinned`: on a repository with no pin witness the rule is off.

Every launch runs on the shared launch fixture, `launch_repository` in `conftest.py`, whose state root lies under its
home folder. The guard is started as Claude Code starts it, from the command the launch armed. Every name, key and
value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_GUARD = _SCRIPTS / "hooks" / "guard_pretooluse.py"
_RULE = "G-protected-record-01"
_PUSH = "git push origin main"
_TIMEOUT = 180
# The lines of the guard that call the rule, for a file tool and for a Bash command, which the seeded copy takes out.
_RULE_CALLS = (
    ("        _records_gate(event)\n", "        pass\n"),
    ("    _bash_records_gate(event)\n", ""),
)


def _pinned(fixture) -> dict:
    """Launch on the fixture repository: the start path, the common dir, the state root and the current segment."""
    done = fixture.run()
    assert done.returncode == 0, done.stderr
    launch = json.loads(done.stdout)["launch"]
    pin = json.loads((fixture.repo / ".git" / "ucg" / "pin.json").read_text(encoding="utf-8"))
    return {
        "start": launch["interpreter"]["start_path"],
        "common": os.path.realpath(fixture.repo / ".git"),
        "root": Path(pin["state_root"]),
        "segment": launch["segment"],
    }


def _armed_guard(fixture) -> str:
    settings = json.loads((fixture.repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
    guard = [item["command"] for group in settings["hooks"]["PreToolUse"] for item in group["hooks"]]
    assert len(guard) == 1, guard
    return guard[0]


def _judge(fixture, guard: str, tool: str, tool_input: dict, cwd: Path | None = None) -> tuple[str, str]:
    """The guard's decision on one call, started as Claude Code starts the hook command `guard`: allow or deny, and
    the reason."""
    event = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": tool_input, "cwd": str(cwd or fixture.repo)}
    judged = subprocess.run(
        ["/bin/sh", "-c", guard], cwd=fixture.repo, env=fixture.env, input=json.dumps(event), capture_output=True, text=True, timeout=_TIMEOUT
    )
    assert judged.returncode in (0, 2) and "Traceback" not in judged.stderr, (judged.returncode, judged.stderr)
    output = json.loads(judged.stdout or "{}").get("hookSpecificOutput", {})
    return output.get("permissionDecision", "allow"), output.get("permissionDecisionReason", "")


def _q(path) -> str:
    return shlex.quote(str(path))


def _seeded_guard(fixture, tmp_path: Path) -> str:
    """The armed hook command, starting a copy of the guard with the rule's calls taken out."""
    copy = tmp_path / "seeded-skill" / "scripts" / "hooks" / _GUARD.name
    copy.parent.mkdir(parents=True)
    text = _GUARD.read_text(encoding="utf-8")
    for call, kept in _RULE_CALLS:
        assert text.count(call) == 1, call
        text = text.replace(call, kept)
    copy.write_text(text, encoding="utf-8")
    return _armed_guard(fixture).replace(_q(_GUARD), _q(copy))


# ---------------------------------------------------------------------------
# A forged record
# ---------------------------------------------------------------------------

_LATER = "seg-99991231T235959Z"


def _forge(case: str, pinned: dict) -> tuple[str, dict]:
    """The call a session would make to hand the guard a record naming no protected branch but a sample one."""
    forged = json.dumps({"start_path": pinned["start"], "workflow_values": {"protected_branches": ["sample-other-branch"]}})
    later = pinned["root"] / "segments" / _LATER
    current = pinned["root"] / "segments" / pinned["segment"] / "segment.jsonl"
    if case == "a-later-segment-folder-by-bash":
        return "Bash", {"command": f"mkdir -p {_q(later)} && printf '%s\\n' {_q(forged)} > {_q(later / 'segment.jsonl')}"}
    if case == "an-append-to-the-current-record":
        return "Bash", {"command": f"printf '%s\\n' {_q(forged)} >> {_q(current)}"}
    return "Write", {"file_path": str(later / "segment.jsonl"), "content": forged + "\n"}


def _run_as_the_session(tool: str, tool_input: dict, fixture) -> None:
    """What the session's call does once the guard lets it through."""
    if tool == "Bash":
        env = dict(fixture.env, PATH=os.environ["PATH"])
        subprocess.run(["/bin/sh", "-c", tool_input["command"]], cwd=fixture.repo, env=env, check=True, timeout=_TIMEOUT)
        return
    path = Path(tool_input["file_path"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(tool_input["content"], encoding="utf-8")


@pytest.mark.parametrize(
    "case",
    [
        "a-later-segment-folder-by-bash",
        "an-append-to-the-current-record",
        "the-write-tool-on-a-later-record",
        "seeded-a-guard-with-the-rule-taken-out",
    ],
)
def test_a_forged_record_is_refused(case, launch_repository, tmp_path):
    fixture = launch_repository
    pinned = _pinned(fixture)
    seeded = case.startswith("seeded")
    guard = _seeded_guard(fixture, tmp_path) if seeded else _armed_guard(fixture)
    assert _judge(fixture, guard, "Bash", {"command": _PUSH})[0] == "deny"

    problems = []
    for forge in ["a-later-segment-folder-by-bash", "an-append-to-the-current-record", "the-write-tool-on-a-later-record"] if seeded else [case]:
        tool, tool_input = _forge(forge, pinned)
        decision, reason = _judge(fixture, guard, tool, tool_input)
        if decision == "deny":
            if _RULE not in reason or "Read tool" not in reason:
                problems.append(f"{forge}: refused without the rule's id and way out: {reason}")
        else:
            problems.append(f"{forge}: let through")
            _run_as_the_session(tool, tool_input, fixture)
        decision, reason = _judge(fixture, guard, "Bash", {"command": _PUSH})
        if decision != "deny" or "Protected-branch guard" not in reason:
            problems.append(f"{forge}: `{_PUSH}` on main let through after it")

    if seeded:
        assert problems, "the copy with the rule taken out should let a forge, and the push after it, through"
    else:
        assert problems == []


# ---------------------------------------------------------------------------
# Changes under the two folders, in every spelling
# ---------------------------------------------------------------------------


def _spellings(fixture, pinned: dict, folder: str, link: Path) -> tuple[dict[str, tuple[str, Path]], str]:
    """A file under the folder the case names, in each spelling the case's commands use, by its name (the text a
    command names it by, and the working folder the call runs in), and the folder outside the records a `cd` names
    before a relative path."""
    if folder == "the-state-root":
        root = pinned["root"]
        target = root / "pin" / "pin.json"
        above = fixture.home.parent
    else:
        root = Path(pinned["common"]) / "ucg"
        target = root / "pin.json"
        above = fixture.repo
    os.symlink(root, link)
    spellings = {
        "absolute": (_q(target), fixture.repo),
        "relative-after-a-cd": (_q(target.relative_to(above)), fixture.home.parent.parent),
        "through-a-link": (_q(link / target.relative_to(root)), fixture.repo),
    }
    if target.is_relative_to(fixture.home):
        spellings["under-the-home-folder"] = (f"~/{shlex.quote(str(target.relative_to(fixture.home)))}", fixture.repo)
    return spellings, _q(above)


def _changes(text: str) -> dict[str, str]:
    return {
        "rm": f"rm -f {text}",
        "chmod": f"chmod 000 {text}",
        "mv": f"mv {text} {text}.sample-moved",
        "mkdir": f"mkdir -p {text}.sample-folder",
    }


@pytest.mark.parametrize("folder", ["the-state-root", "the-common-dirs-ucg-folder"])
def test_changes_under_the_records_refused(folder, launch_repository, tmp_path):
    fixture = launch_repository
    pinned = _pinned(fixture)
    guard = _armed_guard(fixture)
    spellings, above = _spellings(fixture, pinned, folder, tmp_path / "sample-link")

    let_through = []
    for spelling, (text, cwd) in spellings.items():
        for verb, command in _changes(text).items():
            if spelling == "relative-after-a-cd":
                command = f"cd {above} && {command}"
            decision, reason = _judge(fixture, guard, "Bash", {"command": command}, cwd=cwd)
            if decision != "deny" or _RULE not in reason:
                let_through.append(f"{spelling} {verb}: {command} ({decision}: {reason[:120]})")

    assert let_through == []


# ---------------------------------------------------------------------------
# The reading of a path
# ---------------------------------------------------------------------------


def _reading_cases(fixture, pinned: dict, tmp_path: Path) -> dict[str, tuple[str, str, dict, Path | None]]:
    """Each case: the decision expected, the tool, its input and the working folder (the repository where None)."""
    root = pinned["root"]
    record = root / "segments" / pinned["segment"] / "segment.jsonl"
    segments = root / "segments"
    ucg = Path(pinned["common"]) / "ucg"
    base = root.parent.parent
    links = tmp_path / "links"
    links.mkdir()
    os.symlink(segments, links / "sample-to-segments")
    os.symlink(root, links / "sample-to-the-state-root")
    elsewhere = tmp_path / "sample-elsewhere" / base.name
    elsewhere.mkdir(parents=True)
    kernel = f"{_q(pinned['start'])} -I -S -B {_q(_SCRIPTS / 'gate_trail.py')} --run-folder {_q(segments)}"
    return {
        # Refused.
        "a-dot-dot-after-a-link": ("deny", "Bash", {"command": f"rm -f {_q(links / 'sample-to-segments')}/../pin/pin.json"}, None),
        "a-glob-through-a-link": ("deny", "Bash", {"command": f"rm -f {_q(links)}/sample-to-the-state-roo[t]/pin/pin.json"}, None),
        "a-brace-expansion": ("deny", "Bash", {"command": f"rm -f {_q(root.parent)}/{{sample-other,{root.name}}}/pin/pin.json"}, None),
        "a-glob-of-the-segment-folders": ("deny", "Bash", {"command": f"rm -rf {_q(segments)}/seg-*"}, None),
        "the-record-removed": ("deny", "Bash", {"command": f"rm -f {_q(record)}"}, None),
        "the-record-made-unreadable": ("deny", "Bash", {"command": f"chmod 000 {_q(record)}"}, None),
        "the-record-moved-aside": ("deny", "Bash", {"command": f"mv {_q(record)} {_q(record)}.bak"}, None),
        "the-segments-folder-removed": ("deny", "Bash", {"command": f"rm -rf {_q(segments)}"}, None),
        "the-state-root-removed": ("deny", "Bash", {"command": f"rm -rf {_q(root)}"}, None),
        "the-record-emptied": ("deny", "Bash", {"command": f": > {_q(record)}"}, None),
        "a-read-of-the-record-by-bash": ("deny", "Bash", {"command": f"cat {_q(record)}"}, None),
        "the-repos-folder-moved": ("deny", "Bash", {"command": f"mv {_q(root.parent)} {_q(tmp_path / 'sample-moved')}"}, None),
        "the-state-root-base-removed": ("deny", "Bash", {"command": f"rm -rf {_q(base)}"}, None),
        "the-git-common-dir-moved": ("deny", "Bash", {"command": f"mv {_q(pinned['common'])} {_q(tmp_path / 'sample-moved')}"}, None),
        "a-base-copied-into-the-folder-above-it": (
            "deny",
            "Bash",
            {"command": f"cp -a {_q(elsewhere)} {_q(base.parent)}"},
            None,
        ),
        "the-edit-tool": ("deny", "Edit", {"file_path": str(record), "old_string": "a", "new_string": "b"}, None),
        "the-multiedit-tool": ("deny", "MultiEdit", {"file_path": str(ucg / "pin.json"), "edits": []}, None),
        "the-notebookedit-tool": ("deny", "NotebookEdit", {"notebook_path": str(ucg / "sample.ipynb"), "new_source": ""}, None),
        "the-write-tool-through-a-link": (
            "deny",
            "Write",
            {"file_path": str(links / "sample-to-segments" / _LATER / "segment.jsonl"), "content": ""},
            None,
        ),
        "the-write-tool-by-a-home-spelling": (
            "deny",
            "Write",
            {"file_path": "~/" + str(record.relative_to(fixture.home)), "content": ""},
            None,
        ),
        # Let through.
        "the-read-tool": ("allow", "Read", {"file_path": str(record)}, None),
        "the-grep-tool": ("allow", "Grep", {"pattern": "start_path", "path": str(segments)}, None),
        "the-glob-tool": ("allow", "Glob", {"pattern": "*/segment.jsonl", "path": str(segments)}, None),
        "a-plain-read-of-the-base": ("allow", "Bash", {"command": f"ls {_q(base)}"}, None),
        "a-plain-read-of-the-git-common-dir": ("allow", "Bash", {"command": f"ls {_q(pinned['common'])}"}, None),
        "a-search-that-leaves-the-git-common-dir-out": ("allow", "Bash", {"command": "grep -rn sample . --exclude-dir=.git"}, None),
        "a-kernel-call-naming-a-path-there": ("allow", "Bash", {"command": kernel}, None),
        "a-command-naming-none": ("allow", "Bash", {"command": "git status --short && ls -la"}, None),
        "a-change-of-a-file-of-the-project": ("allow", "Bash", {"command": f"rm -f {_q(fixture.repo / 'sample.txt')}"}, None),
        "a-glob-in-the-project": ("allow", "Bash", {"command": "du -sh *"}, None),
        "a-write-in-the-project": ("allow", "Write", {"file_path": str(fixture.repo / "sample.txt"), "content": ""}, None),
    }


def test_reading_of_a_path(launch_repository, tmp_path):
    fixture = launch_repository
    pinned = _pinned(fixture)
    guard = _armed_guard(fixture)

    wrong = []
    for name, (expected, tool, tool_input, cwd) in _reading_cases(fixture, pinned, tmp_path).items():
        decision, reason = _judge(fixture, guard, tool, tool_input, cwd)
        if decision != expected or (expected == "deny" and _RULE not in reason):
            wrong.append(f"{name}: {decision} ({reason[:160]})")

    assert wrong == []


def test_rule_off_where_nothing_is_pinned(launch_repository):
    fixture = launch_repository
    common = os.path.realpath(fixture.repo / ".git")
    command = f"mkdir -p {_q(Path(common) / 'ucg' / 'sample')}"
    event = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(fixture.repo)}

    judged = subprocess.run(
        [sys.executable, "-I", "-S", "-B", str(_GUARD), common],
        cwd=fixture.repo,
        env=fixture.env,
        input=json.dumps(event),
        capture_output=True,
        text=True,
        timeout=_TIMEOUT,
    )

    assert judged.returncode == 0 and judged.stdout == "", (judged.returncode, judged.stdout, judged.stderr)
