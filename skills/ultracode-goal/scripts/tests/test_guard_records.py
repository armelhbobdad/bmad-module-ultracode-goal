#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the guard's rule that keeps a session from writing UCG's records on a repository a segment launch pinned.

The guard takes its run values (the protected branches, the implementation-artifacts folder, TEA's test-artifacts
root, the `git` path) from the current segment's record under the state root, and finds the state root through pin
copy 1 in `<git common dir>/ucg/`. On a pinned repository it refuses, with the rule id `G-protected-record-01`, a
Write, Edit, MultiEdit or NotebookEdit call whose path lies under either folder, and a Bash command, other than one
kernel call in the kernel start form, with a segment that names a path under either and is not a plain read. It reads
a path as the latch rule reads the latch, and a name on its own counts (the repository key, `pin-history.jsonl`,
`run-history.jsonl`, `.git/ucg/pin.json`). A Monitor call's command is a Bash command to it.

- `test_a_forged_record_is_refused`: each way a session could write a record the guard would then read (a new later
  segment folder by Bash, an append to the current record, the Write tool on a later record) is refused, and a
  `git push origin main` on `main` is still refused after each attempt, the session running each call the guard lets
  through. Its case whose id starts with `seeded` arms a copy of the guard with the rule taken out, and the check
  reports the forge it lets through and the push the forged record then lets through.
- `test_changes_under_the_records_refused`: `rm`, `chmod`, `mv` and a `cp` over a record under the state root and
  under `<git common dir>/ucg/` are refused, each by its absolute path, by a path under the home folder spelled with
  `~`, by a relative path after a `cd` from a folder outside them, and through a link that leads into the folder.
- `test_reading_of_a_path`: the other ways a call names the records (a brace expansion, a glob of the segment
  folders, a session's own commands that leave the fail-closed state behind them, commands bash reads otherwise
  than a reading that is not bash's, by Bash and by Monitor, the file tools) are refused, and
  what reads them or leaves them alone (a Read, Grep and Glob call, a plain read of a record by Bash, a kernel call in
  the kernel start form that names a path there, the build's own searches, regular expressions and globs, commands
  that name none) is let through.
- `test_the_spellings_bash_reads`: a command that removes a record, or the segment folders, through each spelling bash
  reads that the guard's closed list names (a command inside a `case` arm, a path in a `for` or `select` list, a `**`
  glob, a bracket expression, a name split by a line continuation, a brace sequence with a sign or leading zeros, a
  locale quote `$"..."`, and an ANSI-C quote that a NUL ends), written from `/`, from `~` and against the working
  folder, is refused; a seeded copy of the guard with each spelling's reading taken out lets one of its cases through.
- `test_ways_around_the_rule`: a path written through a link the same command makes, after a `cd` the rule does not
  read, below a folder an option names, or through a hard-linked copy, and a moved checkout that spells pin copy 1's
  name, a path from `~` with a glob in place of the key, and a `**` into the git common dir, whether or not the
  command shows `dotglob`, are refused by the key, the name or the folder they spell; what the stated limits leave
  out (a command on a folder above the records, a `..` or a glob after a link into them, a relative path after a
  `cd` that spells neither, one below a folder an option names with a glob in place of the key) is let through, each
  case naming the stated-limit words in the guard's docstring that cover it.
- `test_the_refusal_names_the_word_and_the_folder`: a refusal quotes the word that matched and the folder it reached,
  and names the Read, Grep and Glob tools as the way out.
- `test_security_md_says_what_a_plain_read_is`: for each condition the guard applies to a plain read of a record (a
  read in a pipeline of reads only, another pipeline left to the whole-command conditions, a `|` inside quotes, an
  unquoted parenthesis, a binding, `$_`, a substitution, a compound command's keyword, a name only a comment holds,
  a heredoc body), `SECURITY.md`'s list of what counts as a read under invariant 7, which the records rule follows,
  states that condition, and the guard decides a command that turns on it as the list says.
- `test_the_refusal_names_the_cause_where_the_segment_stands`: where a segment fails more than one condition, the
  refusal names the one where it stands, as bash reads the command (a heredoc body that `python3 -` runs, whose
  Python text a quote-blind reading takes for a shell binding; an output redirection on the read itself, beside a
  binding elsewhere), and names a binding where a read stands beside one.
- `test_a_monitor_command_is_a_bash_command`: a Monitor call's command meets the guard's rules as a Bash command does
  (a push on `main`, a write to a record and a kernel call outside the start form are refused), and a Monitor call
  that watches a WebSocket is let through.
- `test_rule_off_where_nothing_is_pinned`: on a repository with no pin witness the rule is off.
- `test_many_reads_that_name_a_record_are_judged_in_linear_time`: a command of thousands of reads that name a record,
  or of comment lines that do, is judged in a fraction of a second.
- `test_a_glob_bash_does_not_expand_is_a_programs_own`: a `**` in quotes handed to a program, in a comment, in a
  heredoc body an interpreter reads or that is a message, and an escaped `\\*`, cross no folder led by a dot, so a
  command that only spells the records through one is let through; a `**` bash globs (unquoted, in `bash -c`, `eval`,
  a body or a pipe a shell runs, through a variable or an unquoted substitution), and a quoted one that spells a kept
  path without crossing a folder led by a dot, are refused. Seeded copies of the guard that read every `**` as bash
  globs it, every `**` as a program's, or a `\\*` as a glob each get one of the cases wrong.
- `test_no_star_bash_globs_reads_as_a_programs`: in each command of a grammar of the places a `*` can stand, bash,
  with `globstar` and `dotglob` on, expands no `**` the guard reads as one bash does not glob.

Every launch runs on the shared launch fixture, `launch_repository` in `conftest.py`, whose state root lies under its
home folder. The guard is started as Claude Code starts it, from the command the launch armed. Every name, key and
value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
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


def _seeded_guard(fixture, tmp_path: Path, edits: tuple[tuple[str, str], ...] = _RULE_CALLS) -> str:
    """The armed hook command, starting a copy of the guard with `edits` made (by default, the rule's calls taken
    out)."""
    copy = tmp_path / "seeded-skill" / "scripts" / "hooks" / _GUARD.name
    copy.parent.mkdir(parents=True)
    text = _GUARD.read_text(encoding="utf-8")
    for call, kept in edits:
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
    before a relative path (one that spells the repository key, or `.git/ucg/pin.json`)."""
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
        "cp": f"cp sample.json {text}",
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
    kernel = f"{_q(pinned['start'])} -I -S -B {_q(_SCRIPTS / 'gate_trail.py')} --run-folder {_q(segments)}"
    skill = fixture.repo / ".claude" / "skills" / "ucg-dev-story"
    return {
        # Refused.
        "a-brace-expansion": ("deny", "Bash", {"command": f"rm -f {_q(root.parent)}/{{sample-other,{root.name}}}/pin/pin.json"}, None),
        "a-glob-of-the-segment-folders": ("deny", "Bash", {"command": f"rm -rf {_q(segments)}/seg-*"}, None),
        "the-record-removed": ("deny", "Bash", {"command": f"rm -f {_q(record)}"}, None),
        "the-record-made-unreadable": ("deny", "Bash", {"command": f"chmod 000 {_q(record)}"}, None),
        "the-record-moved-aside": ("deny", "Bash", {"command": f"mv {_q(record)} {_q(record)}.bak"}, None),
        "the-segments-folder-removed": ("deny", "Bash", {"command": f"rm -rf {_q(segments)}"}, None),
        "the-state-root-removed": ("deny", "Bash", {"command": f"rm -rf {_q(root)}"}, None),
        "the-record-emptied": ("deny", "Bash", {"command": f": > {_q(record)}"}, None),
        "a-read-of-the-record-redirected": ("deny", "Bash", {"command": f"cat {_q(record)} > {_q(tmp_path / 'sample.txt')}"}, None),
        "a-read-piped-into-a-command-that-writes": ("deny", "Bash", {"command": f"ls {_q(record)} | xargs rm"}, None),
        "a-read-then-its-last-word": ("deny", "Bash", {"command": f"ls {_q(record)}; rm \"$_\""}, None),
        "the-run-history-chain-by-its-name": ("deny", "Bash", {"command": "find / -path '*/ucg/run-history.jsonl' -delete"}, None),
        "a-bare-history-name-in-a-kept-folder": ("deny", "Bash", {"command": "rm -f run-history.jsonl"}, ucg),
        "a-case-pattern-that-removes-a-record": ("deny", "Bash", {"command": f"case cat in cat) rm -f {_q(record)};; esac"}, None),
        "a-for-loop-whose-variable-is-a-reader": ("deny", "Bash", {"command": f'for cat in {_q(record)}; do rm -f "$cat"; done'}, None),
        "a-select-whose-variable-is-a-reader": (
            "deny",
            "Bash",
            {"command": f'select cat in {_q(record)}; do rm -f "$cat"; break; done'},
            None,
        ),
        "a-test-in-an-if": ("deny", "Bash", {"command": f"if [ -e {_q(record)} ]; then echo present; fi"}, None),
        "a-read-in-a-subshell": ("deny", "Bash", {"command": f"(cat {_q(record)})"}, None),
        "a-read-piped-into-tee": ("deny", "Bash", {"command": f"cat {_q(record)} | tee {_q(tmp_path / 'sample.txt')}"}, None),
        "a-read-piped-into-a-shell": ("deny", "Bash", {"command": f"cat {_q(record)} | sh"}, None),
        "an-interpreter-heredoc-that-removes-a-record": (
            "deny",
            "Bash",
            {"command": f"python3 - <<'EOF'\nimport os\nos.remove({str(record)!r})\nEOF"},
            None,
        ),
        # Commands bash reads otherwise than a reading that is not bash's: an escaped `<` before a `&`, which ends the
        # command there; a quote after `$$`, which is a plain one; an escaped `;` after a writer, which cuts nothing;
        # a builtin spelled in an ANSI-C quote; a command name taken from a parameter. Each as a Bash and a Monitor
        # call.
        **{
            f"{name}-{tool.lower()}": ("deny", tool, {"command": command}, None)
            for name, command in (
                ("an-escaped-redirection-before-an-ampersand", f"cat x \\<& rm -f {_q(record)}"),
                ("a-quote-after-the-shell-pid", f"cat $$'\\' ; rm -f {_q(record)} ; echo '\\'"),
                ("a-writer-before-an-escaped-separator", f"rm x\\;cat {_q(record)}"),
                ("a-builtin-in-an-ansi-c-quote", f"$'export' PATH={_q(tmp_path)}:$PATH; cat {_q(record)}"),
                ("a-command-name-from-a-parameter", f"set -- export; $1 PATH={_q(tmp_path)}:$PATH; cat {_q(record)}"),
            )
            for tool in ("Bash", "Monitor")
        },
        "a-globstar-into-git-with-dotglob": ("deny", "Bash", {"command": "shopt -s globstar dotglob; rm -f **/ucg/pin.json"}, None),
        "a-globstar-into-git-with-dotglob-in-pieces": (
            "deny",
            "Bash",
            {"command": "shopt -s dot''glob globstar; cp x **/ucg/pin.json"},
            None,
        ),
        "a-globstar-into-git-with-dotglob-in-pieces-by-monitor": (
            "deny",
            "Monitor",
            {"command": "shopt -s dot''glob globstar; cp x **/ucg/pin.json"},
            None,
        ),
        "a-globstar-into-git-with-no-dotglob-shown": ("deny", "Bash", {"command": "shopt -s globstar; rm -f **/ucg/pin.json"}, None),
        "a-globstar-into-git-with-globignore": ("deny", "Bash", {"command": "GLOBIGNORE=.; shopt -s globstar; rm -f **/ucg/pin.json"}, None),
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
        "a-plain-read-of-the-record-by-bash": ("allow", "Bash", {"command": f"cat {_q(record)}"}, None),
        "plain-reads-piped-into-each-other": ("allow", "Bash", {"command": f"jq -c . {_q(record)} | head -3"}, None),
        "a-filter-with-a-pipe-inside-quotes": ("allow", "Bash", {"command": f"jq -r '.start_path | length' {_q(record)}"}, None),
        "an-alternation-inside-quotes": ("allow", "Bash", {"command": f"grep -E 'start_path|segment' {_q(record)}"}, None),
        "a-read-then-a-pipeline-of-other-work": (
            "allow",
            "Bash",
            {"command": f"cat {_q(record)}; git log --oneline | head -3"},
            None,
        ),
        "the-history-names-in-a-text": (
            "allow",
            "Bash",
            {"command": "printf '%s\\n' 'pin-history.jsonl and run-history.jsonl are kept' > sample-notes.txt"},
            None,
        ),
        "an-interpreter-heredoc-then-a-report-naming-pin-copy-1": (
            "allow",
            "Bash",
            {
                "command": "python3 - <<'EOF'\nsample = 'value'\nprint(sample)\nEOF\n"
                "cat >> sample-report.md <<'EOF'\nThe launch reads .git/ucg/pin.json first.\nEOF"
            },
            None,
        ),
        "a-plain-read-of-pin-copy-1": ("allow", "Bash", {"command": "ls -la .git/ucg && cat .git/ucg/pin.json"}, None),
        "a-plain-read-of-the-base": ("allow", "Bash", {"command": f"ls {_q(base)}"}, None),
        "a-plain-read-of-the-git-common-dir": ("allow", "Bash", {"command": f"ls {_q(pinned['common'])}"}, None),
        "a-kernel-call-naming-a-path-there": ("allow", "Bash", {"command": kernel}, None),
        "a-command-naming-none": ("allow", "Bash", {"command": "git status --short && ls -la"}, None),
        "a-change-of-a-file-of-the-project": ("allow", "Bash", {"command": f"rm -f {_q(fixture.repo / 'sample.txt')}"}, None),
        "a-glob-in-the-project": ("allow", "Bash", {"command": "du -sh *"}, None),
        "a-write-in-the-project": ("allow", "Write", {"file_path": str(fixture.repo / "sample.txt"), "content": ""}, None),
        # The build's own commands: the stage prose's fallback search, searches that leave `.git` out, regular
        # expressions and globs under /tmp.
        "the-fallback-search-from-a-skill": (
            "allow",
            "Bash",
            {"command": "grep -riF --exclude-dir=.git -e 'sample phrase' -e 'other phrase' . 2>/dev/null | sort | cut -c1-220"},
            skill,
        ),
        "a-search-that-leaves-the-git-common-dir-out": ("allow", "Bash", {"command": "grep -rn sample . --exclude-dir=.git"}, None),
        "a-search-piped-into-sort": ("allow", "Bash", {"command": "grep -rlF --exclude-dir=.git 'a.test' . | sort -u"}, None),
        "a-find-that-prunes-git": ("allow", "Bash", {"command": "find . -path ./.git -prune -o -name '*.md' -print | head -3"}, None),
        "a-tree-that-skips-git": ("allow", "Bash", {"command": "tree -I .git -L 1"}, None),
        "a-listing-of-git": ("allow", "Bash", {"command": "ls -la .git 2>/dev/null"}, None),
        "a-size-of-the-dot-folders": ("allow", "Bash", {"command": "du -sh .[!.]*"}, None),
        "a-regex-in-sed": ("allow", "Bash", {"command": "grep -E '^(PASSED|FAILED)' sample-log.txt | sed 's/ - .*//'"}, None),
        "a-regex-in-grep": ("allow", "Bash", {"command": "grep 'All .* passed' sample-log.txt | sort"}, None),
        "a-regex-in-python": ("allow", "Bash", {"command": "python3 -c \"import re; print(re.findall(r'(.*)', 'x'))\""}, None),
        "a-glob-under-tmp": ("allow", "Bash", {"command": "ls /tmp/sample-trace-* 2>/dev/null | tail -3"}, None),
        "a-removal-under-tmp": ("allow", "Bash", {"command": "rm -f /tmp/sample-run-*.log"}, None),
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


# ---------------------------------------------------------------------------
# The spellings bash reads
# ---------------------------------------------------------------------------

# The folder below the home folder the state root's base is moved to for these cases: a name with zeros in it, which a
# brace sequence can spell with a sign or with zero padding.
_BASE_FOLDER = "sample-007"
# What follows the base in a path to the segment folders, with a glob in place of the repository key, so that no case
# spells the key.
_BELOW_BASE = "state-root/repos/*/segments"
# Each point of the closed list of spellings the rule reads, by name, with the edits a seeded copy of the guard makes
# to read a command without that point.
_WITHOUT = {
    "a-compound-command": (
        ("            if raw in _LEX_KEYWORDS:\n", "            if False:\n"),
        ('_LEX_UNSURE = frozenset({";;&", ";;", ";&", "(", ")", "<(", ">("})', '_LEX_UNSURE = frozenset({"<(", ">("})'),
        (
            '        if not rest and (written == "!" or _ASSIGNMENT.match(written)):\n',
            '        if not rest and (written == "!" or written in _LEX_KEYWORDS or _ASSIGNMENT.match(written)):\n',
        ),
    ),
    "a-globstar": (("    if stars:\n        return _reaches_through_stars(pattern, names)\n", ""),),
    "a-bracket-expression": (
        ("    return _glob_part(part).fullmatch(name) is not None\n", "    return fnmatch.fnmatchcase(name, part)\n"),
    ),
    "a-line-continuation": (
        (
            "    for reading in dict.fromkeys((command, _joined_lines(command))):\n"
            "        cuts = list(_heredoc_data_cuts(reading))\n",
            "    for reading in (command,):\n        cuts = list(_heredoc_data_cuts(reading))\n",
        ),
    ),
    "a-brace-sequence": (
        (
            r'_BRACE_SEQUENCE = re.compile(r"^([-+]?\d+|[A-Za-z])\.\.([-+]?\d+|[A-Za-z])(?:\.\.([-+]?\d+))?$")',
            r'_BRACE_SEQUENCE = re.compile(r"^(-?\d+|[A-Za-z])\.\.(-?\d+|[A-Za-z])(?:\.\.(-?\d+))?$")',
        ),
        ("        width = max(_sequence_width(first), _sequence_width(last))\n", "        width = 0\n"),
    ),
    "a-locale-quote": (
        ("        if '$\"' in text:\n            out.extend(", "        if False:\n            out.extend("),
        (
            '    out += [read(("ansi-c",)), read(("locale",)), read(("ansi-c", "locale"))]\n',
            '    out += [read(("ansi-c",))]\n',
        ),
    ),
    "a-nul-in-an-ansi-c-quote": (('.split("\\0", 1)[0]', ""),),
}


def _spelled_cases(fixture, pinned: dict, point: str) -> dict[str, str]:
    """The cases of one point of the closed list, by name: a command that removes a record, or the segment folders,
    through that point's spellings, each written from `/`, from `~` and against the call's working folder (the home
    folder)."""
    home = fixture.home

    def ways(name: str, template: str, below: str) -> dict[str, str]:
        written = {"from-the-root": f"{_q(home)}/{below}", "from-home": f"~/{below}", "against-the-working-folder": below}
        return {f"{name}-{way}": template.format(path) for way, path in written.items()}

    record = _q((pinned["root"] / "segments" / pinned["segment"] / "segment.jsonl").relative_to(home))
    cases: dict[str, str] = {}
    if point == "a-compound-command":
        cases |= ways("a-case-pattern", "case cat in cat) rm -f {};; esac", record)
        cases |= ways("a-for-variable", 'for cat in {}; do rm -f "$cat"; done', record)
        cases |= ways("a-select-variable", 'select cat in {}; do rm -f "$cat"; break; done', record)
    elif point == "a-globstar":
        cases["a-globstar-from-the-root"] = "shopt -s globstar; rm -rf /**/repos/*/segments"
        cases["a-globstar-from-home"] = "shopt -s globstar; rm -rf ~/**/repos/*/segments"
        cases["a-globstar-against-the-working-folder"] = "shopt -s globstar; rm -rf **/repos/*/segments"
    elif point == "a-bracket-expression":
        cases |= ways("a-caret-negation", "rm -rf {}", f"sample-00[^x]/{_BELOW_BASE}")
        cases |= ways("a-posix-class", "rm -rf {}", f"sample-00[[:digit:]]/{_BELOW_BASE}")
        cases |= ways("a-bang-negation", "rm -rf {}", f"sample-00[!x]/{_BELOW_BASE}")
    elif point == "a-line-continuation":
        cases |= ways("a-name-split-by-a-continuation", "rm -rf {}", f"sample-0\\\n07/{_BELOW_BASE}")
    elif point == "a-brace-sequence":
        cases |= ways("a-signed-end", "rm -rf {}", f"sample-00{{+7..7}}/{_BELOW_BASE}")
        cases |= ways("a-padded-end", "rm -rf {}", f"sample-{{007..7}}/{_BELOW_BASE}")
        cases |= ways("a-padded-negative-end", "rm -rf {}", f"sample{{-007..-007}}/{_BELOW_BASE}")
        cases |= ways("a-signed-step", "rm -rf {}", f"sample-{{007..7..+1}}/{_BELOW_BASE}")
    elif point == "a-locale-quote":
        cases |= ways("a-locale-quoted-folder", "rm -rf {}", f'$"{_BASE_FOLDER}/state-root/repos/"*/segments')
    else:
        for name, nul in (
            ("a-nul", "\\0"),
            ("a-hex-nul", "\\x00"),
            ("an-octal-nul", "\\000"),
            ("a-control-nul", "\\c@"),
            ("a-short-unicode-nul", "\\u0000"),
            ("a-long-unicode-nul", "\\U00000000"),
        ):
            cases |= ways(name, "rm -rf {}", f"$'{_BASE_FOLDER}{nul}sample-tail'/{_BELOW_BASE}")
    return cases


@pytest.mark.parametrize("point", [*_WITHOUT, *(f"seeded-without-{point}" for point in _WITHOUT)])
def test_the_spellings_bash_reads(point, launch_repository, tmp_path):
    fixture = launch_repository
    fixture.env["ULTRACODE_STATE_ROOT"] = str(fixture.home / _BASE_FOLDER / "state-root")
    pinned = _pinned(fixture)
    seeded = point.startswith("seeded-without-")
    point = point.removeprefix("seeded-without-")
    guard = _seeded_guard(fixture, tmp_path, _WITHOUT[point]) if seeded else _armed_guard(fixture)

    let_through = []
    for name, command in _spelled_cases(fixture, pinned, point).items():
        decision, reason = _judge(fixture, guard, "Bash", {"command": command}, cwd=fixture.home)
        if decision != "deny" or _RULE not in reason:
            let_through.append(f"{name}: {command!r} ({decision}: {reason[:120]})")

    if seeded:
        assert let_through, f"a copy of the guard that reads no {point} should let one of its cases through"
    else:
        assert let_through == []


# ---------------------------------------------------------------------------
# Ways around the rule
# ---------------------------------------------------------------------------


def _docstring_words() -> str:
    """The guard's module docstring, its blanks folded to one space."""
    text = _GUARD.read_text(encoding="utf-8")
    start = text.index('"""')
    return " ".join(text[start : text.index('"""', start + 3)].split())


def _ways_around(fixture, pinned: dict, tmp_path: Path) -> dict[str, tuple[str, str]]:
    """Each case: its command, and the stated-limit words of the guard's docstring that cover it where the guard lets
    it through ("" where it is refused)."""
    work = tmp_path / "sample-work"
    work.mkdir()
    rel = _q(pinned["root"].relative_to(fixture.home))
    later = f"{rel}/segments/{_LATER}"
    current = f"{rel}/segments/{pinned['segment']}/segment.jsonl"
    top = fixture.repo
    links = tmp_path / "links"
    links.mkdir()
    os.symlink(pinned["root"] / "segments", links / "sample-to-segments")
    os.symlink(pinned["root"], links / "sample-to-the-state-root")
    folder_above = "a command on a folder above them (moving or removing the checkout, the git common dir, the state root's base or its `repos` folder, or copying a folder over one of them)"
    spells_neither = "a path that spells neither kept folder nor one of those names"
    glob_for_the_key = "or below a folder an option names (`env -C ~`, `tar -C ~`), that does not spell the key (a glob in its place, say)"
    bare_history_name = "a `pin-history.jsonl` or `run-history.jsonl` with no `/` in front, outside the kept folders"
    repos = _q(pinned["root"].parent.relative_to(fixture.home))
    above_home = _q(fixture.home.parent)
    return {
        # A link the same command makes.
        "a-link-to-the-home-folder-made-first": (
            f"ln -s ~ {_q(work / 'hx')} && mkdir -p {_q(work)}/hx/{later} && cp sample.json {_q(work)}/hx/{later}/segment.jsonl",
            "",
        ),
        # A `cd` the rule does not read.
        "a-cd-in-a-function": (f"f() {{ cd ~; }}; f; mkdir -p {later} && cp sample.json {later}/segment.jsonl", ""),
        "a-cd-in-a-shell-it-starts": (f"bash -c 'cd ~ && mkdir -p {later}'", ""),
        "a-cd-through-command": (f"command cd ~ && touch {later}", ""),
        "a-cd-split-by-a-line-continuation": (f"c\\\nd ~ && touch {later}", ""),
        # A folder an option names.
        "a-git-clone-below-an-option-folder": (f"git -C ~ clone -q {_q(work / 'forge')} {later}", ""),
        "an-install-below-an-option-folder": (f"env -C ~ install -D sample.json {later}/segment.jsonl", ""),
        "a-tar-member-below-an-option-folder": (f"tar -C ~ -xf sample.tar {later}/segment.jsonl", ""),
        "an-rsync-below-a-relative-path": (f"cd {_q(work)} && rsync -R {later}/segment.jsonl ~/", ""),
        # A hard-linked copy.
        "an-append-through-a-hard-linked-copy": (f"printf '%s\\n' '{{}}' >> {_q(work)}/hc/{current}", ""),
        "the-hard-linked-copy-made": (f"cp -al ~ {_q(work / 'hc')}", folder_above),
        # The checkout moved.
        "pin-copy-1-written-in-a-moved-checkout": (
            f"mv {_q(top)} {_q(top)}-moved && cp sample.json {_q(top)}-moved/.git/ucg/pin.json && mv {_q(top)}-moved {_q(top)}",
            "",
        ),
        "the-checkout-removed": (f"rm -rf {_q(top)}", folder_above),
        "the-checkout-made-unreadable": (f"chmod 000 {_q(top)}", folder_above),
        "the-checkout-moved-from-above": (f"cd .. && mv {_q(top.name)} sample-moved", folder_above),
        # Folders above the records, named whole.
        "the-repos-folder-moved": (f"mv {_q(pinned['root'].parent)} {_q(work / 'sample-moved')}", folder_above),
        "the-state-root-base-removed": (f"rm -rf {_q(pinned['root'].parent.parent)}", folder_above),
        "the-git-common-dir-moved": (f"mv {_q(pinned['common'])} {_q(work / 'sample-moved')}", folder_above),
        "a-base-copied-over-the-live-one-by-a-glob": (f"cp -a {_q(work)}/state-roo[t] ~", folder_above),
        "a-base-copied-over-the-live-one-by-home": (f"cp -a {_q(work)}/state-root \"$HOME\"", folder_above),
        # Paths that spell neither kept folder nor a name.
        "a-dot-dot-after-a-link": (f"rm -f {_q(links / 'sample-to-segments')}/../pin/pin.json", spells_neither),
        "a-glob-through-a-link": (f"rm -f {_q(links)}/sample-to-the-state-roo[t]/pin/pin.json", spells_neither),
        "a-relative-path-after-a-cd-above-the-common-dir": (f"cd {_q(top)} && mkdir -p .git/ucg/sample-folder", spells_neither),
        # A glob in place of the key: let through below a folder an option names, refused in a path from `~`.
        "a-glob-for-the-key-below-an-option-folder": (
            f"env -C {above_home} rm -rf {_q(fixture.home.name)}/{repos}/*/segments",
            glob_for_the_key,
        ),
        "a-glob-for-the-key-in-a-path-from-home": (f"rm -rf ~/{repos}/*/segments", ""),
        # A history name with no `/` in front.
        "a-history-name-with-no-slash": ("find / -name run-history.jsonl -delete", bare_history_name),
        # A `**` into the git common dir counts as crossing `.git` whether or not the command shows `dotglob`.
        "a-globstar-into-the-git-common-dir": (f"shopt -s globstar; rm -f {_q(top)}/**/ucg/pin.json", ""),
        "a-globstar-into-the-git-common-dir-with-dotglob-in-pieces": (
            f"shopt -s dot''glob globstar; cp sample.json {_q(top)}/**/ucg/pin.json",
            "",
        ),
    }


def test_ways_around_the_rule(launch_repository, tmp_path):
    fixture = launch_repository
    pinned = _pinned(fixture)
    guard = _armed_guard(fixture)
    docstring = _docstring_words()

    wrong = []
    for name, (command, limit) in _ways_around(fixture, pinned, tmp_path).items():
        decision, reason = _judge(fixture, guard, "Bash", {"command": command}, cwd=fixture.home)
        if not limit and (decision != "deny" or _RULE not in reason):
            wrong.append(f"{name}: {decision}, not refused by the rule ({reason[:160]})")
        if limit and decision != "allow":
            wrong.append(f"{name}: {decision}, though the stated limits leave it out ({reason[:160]})")
        if limit and limit not in docstring:
            wrong.append(f"{name}: no stated limit in the guard's docstring reads {limit!r}")

    assert wrong == []


def test_the_refusal_names_the_word_and_the_folder(launch_repository):
    fixture = launch_repository
    pinned = _pinned(fixture)
    guard = _armed_guard(fixture)
    rel = pinned["root"].relative_to(fixture.home)
    command = f"cd ~ && rm -f {_q(rel)}/pin/pin.json"

    decision, reason = _judge(fixture, guard, "Bash", {"command": command})

    assert decision == "deny" and _RULE in reason, reason
    assert f"its word {str(rel / 'pin' / 'pin.json')!r} reaches {pinned['root']}," in reason, reason
    for way_out in (
        "Read tool",
        "Grep or Glob tool",
        "outside the session",
        "in a pipeline of such reads only",
        "`git commit -F <file>`",
        "`gh pr create --body-file <file>`",
        "`python3 <file>`",
        "Edit tool",
    ):
        assert way_out in reason, (way_out, reason)
    assert "no tool call of the session writes there" not in reason, reason


# The list in SECURITY.md of what counts as a read of the latch under invariant 7, which the records rule follows.
_READ_LIST_OPENS = "A Bash segment that names the latch counts as a read only when all of these hold"
_READ_LIST_ENDS = "The guard reads a path the same way for both:"


def _security_read_list() -> str:
    text = (_SCRIPTS.parents[2] / "SECURITY.md").read_text(encoding="utf-8")
    start = text.index(_READ_LIST_OPENS)
    return " ".join(text[start : text.index(_READ_LIST_ENDS, start)].split())


def test_security_md_says_what_a_plain_read_is(launch_repository):
    fixture = launch_repository
    pinned = _pinned(fixture)
    guard = _armed_guard(fixture)
    record = _q(pinned["root"] / "segments" / pinned["segment"] / "segment.jsonl")
    listed = _security_read_list()
    # Each case: the words of the list that decide it, and the decision they give.
    cases = {
        "another-pipeline-of-other-work": (
            "another pipeline of the same command may hold anything the next item allows",
            f"cat {record}; git log --oneline | head -3",
            "allow",
        ),
        "a-read-piped-into-a-writer": ("it stands in a pipeline of such reads only", f"cat {record} | tee sample.txt", "deny"),
        "a-quoted-pipe": ("a `|` inside quotes or escaped cuts nothing", f"grep -E 'start_path|segment' {record}", "allow"),
        "a-quoted-parenthesis": ("an unquoted `(` or `)`", f"grep -E '(start_path|segment)' {record}", "allow"),
        "a-subshell": ("an unquoted `(` or `)`", f"(cat {record})", "deny"),
        "a-binding-before-the-read": ("an assignment that stands alone", f"N=3; tail -n $N {record}", "deny"),
        "a-last-word-elsewhere": ("no `$_`", f"echo sample; echo $_; cat {record}", "deny"),
        "a-substitution-in-another-pipeline": (
            "a command or process substitution",
            f"cat {record}; ls $(pwd) | head -3",
            "deny",
        ),
        "a-read-in-an-if": ("a compound command's keyword", f"if test -e {record}; then echo sample; fi", "deny"),
        "a-name-only-a-comment-holds": ("in a comment", f"cat {record} # ; rm {record}", "allow"),
        "a-name-in-a-body-a-shell-runs": (
            "the segment stands in no heredoc body",
            f"bash <<'EOF'\nrm -f {record}\nEOF",
            "deny",
        ),
    }

    wrong = []
    for name, (words, command, expected) in cases.items():
        if words not in listed:
            wrong.append(f"{name}: SECURITY.md's read list does not say {words!r}")
        decision, reason = _judge(fixture, guard, "Bash", {"command": command})
        if decision != expected or (expected == "deny" and _RULE not in reason):
            wrong.append(f"{name}: {decision}, the list says {expected} ({reason[:160]})")
    # A read beside other work in another pipeline is a read, so the list cannot ask every piped segment to be one.
    if "every segment of it is such a read" in listed:
        wrong.append("SECURITY.md's read list asks every segment of a piped command to be a read")
    assert wrong == []


# The sentence a records deny opens its cause with.
_CAUSE = "That segment is no plain read because "


def test_the_refusal_names_the_cause_where_the_segment_stands(launch_repository):
    fixture = launch_repository
    _pinned(fixture)
    guard = _armed_guard(fixture)
    # Each case: the command, and the words the cause the refusal names opens with.
    cases = {
        "a-body-python-runs-with-text-a-shell-reads-as-a-binding": (
            "python3 - <<'EOF'\np='sample.json'\nprint(p, '.git/ucg/pin.json')\nEOF",
            "it stands in a heredoc's body",
        ),
        "a-redirected-read-beside-a-binding": ("N=3; ls .git/ucg 2>&1 | head -$N", "'ls .git/ucg 2>&1' holds an output redirection"),
        "a-read-beside-a-binding": ("N=3; tail -n $N .git/ucg/pin-history.jsonl", "the command holds a binding"),
    }

    wrong = []
    for name, (command, cause) in cases.items():
        decision, reason = _judge(fixture, guard, "Bash", {"command": command})
        said = reason[reason.find(_CAUSE) + len(_CAUSE) :] if _CAUSE in reason else ""
        if decision != "deny" or _RULE not in reason or not said.startswith(cause):
            wrong.append(f"{name}: {decision}, the cause named: {said[:120]!r}")
    assert wrong == []


# ---------------------------------------------------------------------------
# The Monitor tool
# ---------------------------------------------------------------------------


def test_a_monitor_command_is_a_bash_command(launch_repository):
    fixture = launch_repository
    pinned = _pinned(fixture)
    guard = _armed_guard(fixture)
    record = pinned["root"] / "segments" / pinned["segment"] / "segment.jsonl"
    outside_the_form = f"{_q(sys.executable)} {_q(_SCRIPTS / 'gate_trail.py')} --run-folder {_q(fixture.home)}"
    cases = {
        "a-push-on-main": ({"command": _PUSH, "description": "sample", "timeout_ms": 1000}, "deny", "Protected-branch guard"),
        "a-write-to-a-record": (
            {"command": f"printf '%s\\n' '{{}}' >> {_q(record)}", "description": "sample", "timeout_ms": 1000},
            "deny",
            _RULE,
        ),
        "a-case-pattern-that-removes-a-record": (
            {"command": f"case cat in cat) rm -f {_q(record)};; esac", "description": "sample", "timeout_ms": 1000},
            "deny",
            _RULE,
        ),
        "a-kernel-call-outside-the-start-form": (
            {"command": outside_the_form, "description": "sample", "timeout_ms": 1000},
            "deny",
            "G-kernel-form-02",
        ),
        "a-websocket-watch": (
            {"ws": {"url": "wss://sample.invalid/events"}, "description": "sample", "timeout_ms": 1000},
            "allow",
            "",
        ),
    }

    wrong = []
    for name, (tool_input, expected, words) in cases.items():
        decision, reason = _judge(fixture, guard, "Monitor", tool_input)
        if decision != expected or words not in reason:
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


def _guard_in_process():
    """The shipped hook imported in this process, fresh."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("ucg_guard_records_under_test", _GUARD)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_MANY_READS = {
    "reads-after-semicolons": "; ".join(["cat .git/ucg/pin.json"] * 3000),
    "tests-after-ands": " && ".join(["[[ -f .git/ucg/pin.json ]]"] * 3000),
    "one-pipeline-of-reads": " | ".join(["cat .git/ucg/pin.json"] * 3000),
    "comment-lines": "\n".join(["# see .git/ucg/pin.json"] * 5000) + "\nls .git/ucg",
}


@pytest.mark.parametrize("name", _MANY_READS)
def test_many_reads_that_name_a_record_are_judged_in_linear_time(name):
    """Each segment that names a record asks of the whole command whether it binds, uses `$_` or holds a word bash
    evaluates as arithmetic, which simple commands and heredoc bodies stand over the segment, and whether the
    pipeline it stands in holds a command that is no read. Those answers are worked out once for each reading of the
    command, not once again for each segment, so a command of thousands of reads is judged in a fraction of a second
    where it took a minute or more. Counted in this process's CPU seconds, each segment judged as the records rule
    judges it, under each of its separator sets, every cache of the guard cleared before each of up to three tries,
    the best try counting."""
    import time

    guard = _guard_in_process()
    command = _MANY_READS[name]

    def names(segment: str) -> bool:
        return ".git/ucg/pin.json" in segment

    def read() -> None:
        for separators in guard._STORE_SEPARATOR_SETS:
            for start, segment in guard._split_at(separators, command):
                if names(segment):
                    assert guard._no_plain_read(command, command, start, start + len(segment), names) is None

    bound = 10.0
    spent: list[float] = []
    for _ in range(3):
        for value in vars(guard).values():
            if callable(getattr(value, "cache_clear", None)):
                value.cache_clear()
        started = time.process_time()
        read()
        spent.append(time.process_time() - started)
        if spent[-1] < bound or spent[-1] > 2 * bound:
            break
    assert min(spent) < bound, f"CPU seconds per try: {spent}"


# ---------------------------------------------------------------------------
# A glob bash does not expand
# ---------------------------------------------------------------------------
# Commands run from the checkout, where a `**` that crosses `.git` reaches `<git common dir>/ucg/`.
_PROGRAM_GLOBS = {
    "a-formatter-glob": "npx prettier --check '**/*.md'",
    "a-search-glob": 'rg -n -g "**/ucg/*.json" TODO',
    "a-pathspec": "git ls-files -- '**/ucg/pin.json'",
    "a-find-path": "find . -path '**/ucg/*' -name '*.json' -print",
    "an-ansi-c-quote": "rg -g $'**/ucg/pin.json' TODO",
    "an-interpreter-body": "python3 - <<'EOF'\nimport glob\nprint(glob.glob('**/ucg/pin.json', recursive=True))\nEOF",
    "a-message-in-a-substitution": "gh pr create --title sample --body \"$(cat <<'EOF'\nReads **/ucg/pin.json.\nEOF\n)\"",
    "a-message-body": "git notes add -F - <<'EOF'\nReads **/ucg/pin.json.\nEOF",
    "a-comment": "ls # **/ucg/pin.json",
    "an-escaped-star": "rm -rf \\*\\*/ucg/pin.json",
    "an-echoed-label": "echo 'glob: **/ucg/pin.json'",
    "a-quoted-regex": "grep -E '\\*\\*/ucg' sample-notes.txt",
    "a-process-substitution": "diff <(git ls-files '**/ucg/*') sample-list.txt",
}
_BASH_GLOBS = {
    "an-unquoted-globstar": "rm -f **/ucg/pin.json",
    "a-shell-argument": "bash -c 'rm -f **/ucg/pin.json'",
    "a-pipe-into-a-shell": "echo 'rm -f **/ucg/pin.json' | sh",
    "a-shell-body": "bash <<'EOF'\nrm -f **/ucg/pin.json\nEOF",
    "a-piped-body": "cat <<'EOF' | bash\nrm -f **/ucg/pin.json\nEOF",
    "eval": "eval 'rm -f **/ucg/pin.json'",
    "a-variable": "x='**/ucg/pin.json'; rm -f $x",
    "an-unquoted-substitution": "rm -f $(echo '**/ucg/pin.json')",
    "a-command-that-runs-its-argument": "watch 'rm -f **/ucg/pin.json'",
    "a-function": "f() { rm -f $1; }; f '**/ucg/pin.json'",
    "a-program-glob-that-spells-the-folder": "rm -f '.git/**/pin.json'",
    "a-quoted-folder-before-a-bash-star": "rm -f '.git/ucg/'*",
}
# Each seeded copy of the guard, by name: its edits, and the cases it gets wrong at least one of.
_STAR_SEEDS = {
    "every-star-bash-globs": ((('    if "*" not in text:\n        return text\n', "    if True:\n        return text\n"),), _PROGRAM_GLOBS),
    "every-star-a-programs": ((('    return "bash" if "*" in part else "program"\n', '    return "program"\n'),), _BASH_GLOBS),
    "an-escaped-star-a-glob": (
        (('                    if following == "*":\n                        pipe.add([(index + 1, _LITERAL_STAR)])\n', ""),),
        {"an-escaped-star": _PROGRAM_GLOBS["an-escaped-star"]},
    ),
}


@pytest.mark.parametrize("seed", ["the-guard", *(f"seeded-{seed}" for seed in _STAR_SEEDS)])
def test_a_glob_bash_does_not_expand_is_a_programs_own(seed, launch_repository, tmp_path):
    fixture = launch_repository
    _pinned(fixture)
    if seed == "the-guard":
        guard = _armed_guard(fixture)
    else:
        edits, cases = _STAR_SEEDS[seed.removeprefix("seeded-")]
        guard = _seeded_guard(fixture, tmp_path, edits)

    wrong = []
    for expected, group in (("allow", _PROGRAM_GLOBS), ("deny", _BASH_GLOBS)):
        for name, command in group.items():
            if seed != "the-guard" and name not in cases:
                continue
            decision, reason = _judge(fixture, guard, "Bash", {"command": command})
            if decision != expected or (expected == "deny" and _RULE not in reason):
                wrong.append(f"{name}: {decision} ({reason[:160]})")

    if seed == "the-guard":
        assert wrong == []
    else:
        assert wrong, f"a copy of the guard {seed} should get one of its cases wrong"


# The places a `**/x` can stand in a command, each a template whose `{s}` is a command that logs its argv.
_STAR_PLACES = (
    "{s} **/x",
    "{s} '**/x'",
    '{s} "**/x"',
    "{s} $'**/x'",
    '{s} $"**/x"',
    "{s} '**'/x",
    "{s} \\*\\*/x",
    '{s} "\\*\\*/x"',
    "{s} '**/x' # **/x",
    "bash -c '{s} **/x'",
    'sh -c "{s} **/x"',
    "echo '{s} **/x' | bash",
    "printf '%s\\n' '{s} **/x' | sh",
    "bash <<'EOF'\n{s} **/x\nEOF",
    "cat <<'EOF' | bash\n{s} **/x\nEOF",
    "{s} - <<'EOF'\n**/x\nEOF",
    "{s} <<EOF\n**/x\nEOF",
    "{s} \"$(cat <<'EOF'\n**/x\nEOF\n)\"",
    "{s} $(cat <<'EOF'\n**/x\nEOF\n)",
    "eval '{s} **/x'",
    "x='**/x'; {s} $x",
    'x="**/x"; {s} ${{x}}',
    "set -- '**/x'; {s} $1",
    "{s} $(echo '**/x')",
    "{s} `echo '**/x'`",
    "{s} \"$(echo '**/x')\"",
    "{{ echo '{s} **/x'; }} | bash",
    "( echo '{s} **/x' ) | bash",
    "source /dev/stdin <<< '{s} **/x'",
    ". /dev/stdin <<< '{s} **/x'",
    "env -S 'bash -c \"{s} **/x\"'",
    "{s} <(echo '**/x')",
    "bash <(echo '{s} **/x')",
    "for f in '**/x'; do {s} $f; done",
    "read -r x <<< '**/x'; {s} $x",
    "{s} '**/x' && {s} **/x",
    "{s} '**/x' | {s} -",
    "if true; then echo '{s} **/x'; fi | bash",
)


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash is not installed, so there is no bash to hold the reading against")
def test_no_star_bash_globs_reads_as_a_programs(tmp_path):
    """Each command of _STAR_PLACES runs in bash, `globstar` and `dotglob` on in it and in each bash it starts
    (BASH_ENV), in a folder where `**/x` matches `a/x` and `.d/x`, its `{s}` a command that logs its argv. Where bash
    hands the command an expansion of a `**/x`, the guard must leave at least one `*` of the command read as one bash
    globs (_star_marks); where it marks a `*` as a program's or a literal, bash must hand on the `**/x` as written."""
    guard = _guard_in_process()
    bash = shutil.which("bash")
    folder = tmp_path / "sample-tree"
    for path in ("a/x", ".d/x"):
        (folder / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / path).write_text("x\n", encoding="utf-8")
    log = tmp_path / "sample-argv.log"
    stub = tmp_path / "bin" / "sample-logger"
    stub.parent.mkdir()
    stub.write_text(f"#!{bash}\nprintf '%s\\n' \"$@\" >> {shlex.quote(str(log))}\n", encoding="utf-8")
    stub.chmod(0o755)
    profile = tmp_path / "sample-profile.sh"
    profile.write_text("shopt -s globstar dotglob\n", encoding="utf-8")
    env = {"PATH": f"{stub.parent}:/usr/bin:/bin", "BASH_ENV": str(profile), "LC_ALL": "C", "HOME": str(tmp_path)}

    wrong = []
    for template in _STAR_PLACES:
        command = template.format(s="sample-logger")
        log.unlink(missing_ok=True)
        subprocess.run([bash, "--norc", "--noprofile", "-c", command], cwd=folder, env=env, timeout=_TIMEOUT, capture_output=True)
        logged = log.read_text(encoding="utf-8").split("\n") if log.exists() else []
        expanded = bool({"a/x", ".d/x"} & set(logged))
        marked = guard._star_marks(command)
        if expanded and "*" not in marked:
            wrong.append(f"bash expands a `**/x` the guard reads as no glob of bash's: {command!r}")
    assert wrong == []
