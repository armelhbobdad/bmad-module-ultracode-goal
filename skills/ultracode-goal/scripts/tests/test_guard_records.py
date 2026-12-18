#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the guard's rule that refuses a session's call that names UCG's records, on a repository a segment launch
pinned.

The guard takes its run values (the protected branches, the implementation-artifacts folder, TEA's test-artifacts
root, the `git` path) from the current segment's record under the state root, and finds the state root through pin
copy 1 in `<git common dir>/ucg/`. On a pinned repository it refuses, with the rule id `G-protected-record-01`, a
Write, Edit, MultiEdit or NotebookEdit call whose path lies under either folder, and a Bash command, other than one
kernel call in the kernel start form, with a segment that names a path under either where a command bash runs names
it, a read included. It reads a path as the latch rule reads the latch, and a name on its own counts (the repository
key, `pin-history.jsonl`, `run-history.jsonl`, `.git/ucg/pin.json`). A Monitor call's command is a Bash command to
it.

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
  than a reading that is not bash's, a read of a record by Bash, by Bash and by Monitor, the file tools) are refused,
  and what reads them or leaves them alone (a Read, Grep and Glob call, a kernel call in the kernel start form that
  names a path there, a record named only in a comment, a listing of a folder above them, the build's own searches,
  regular expressions and globs, commands that name none) is let through.
- `test_the_spellings_bash_reads`: a command that removes a record, or the segment folders, through each spelling bash
  reads that the guard's closed list names (a `**` glob, a bracket expression, a name split by a line continuation, a brace sequence with a sign or leading zeros, a
  locale quote `$"..."`, and an ANSI-C quote that a NUL ends), written from `/`, from `~` and against the working
  folder, is refused; a seeded copy of the guard with each spelling's reading taken out lets one of its cases through.
- `test_a_payload_handed_to_a_shell_is_read_as_that_shell_reads_it`: pin copy 1, or the state root's pin copy by its
  key, spelled with a quote beside a glob in text a command hands to a shell (`eval`, `bash -c`, `sh -c`, a
  here-string into a shell, a pipe into a shell; a separator `;`, `&&`, `||` or `|` inside the payload or inside
  another quoted argument, a `find -exec sh -c ... \\;`, a trailing comment holding an apostrophe, a variable handed
  to `eval`) is one the inner shell reaches, as bash shows on a tree of the same shape, and the guard refuses each, by
  Bash and by Monitor, while the same spelling handed to no shell, which names no record, and a command naming none
  are let through. A seeded copy of the guard that reads no word a second time lets one of them through.
- `test_each_way_a_command_hands_text_to_a_shell_is_read`: pin copy 1 spelled with a quote beside a glob in text
  handed to a shell by a wrapper (`chrt`, `taskset`, `prlimit`, `setpriv`, `nice`, `uv run`), `env -S` and
  `--split-string`, a command word the reading cannot name (`$BASH`, `/bin/ba[s]h`, `{bash,}`), a backquote
  substitution, a `trap` action or a `mapfile -C` callback is removed by bash (each wrapper found on the machine) and
  refused by the guard; a fourth shell or `eval` nested in the text three shells run is refused, while three, a third
  level that only still holds a `$` or a quote, and payloads holding separators a split blind to quotes cannot read
  (`bash -c 'cd docs && ls'`, `timeout 60 bash -c 'ls; echo done'`, a `find -exec sh -c`) are let through, as is a
  Python heredoc body whose quoting bash cannot read beside a later command that may hand text to a shell (`uv run`
  with a parameter among its words, `bash -c`, a parameter as the command word), the same body refused where a shell
  runs it (`bash <<'EOF'`, a pipe into `bash`), and one beside a `cat` heredoc whose body is data, while a
  substitution in an unquoted data body is refused. A seeded
  copy of the guard that refuses no hand-off it cannot read lets the fourth shell through.
- `test_ways_around_the_rule`: a path written through a link the same command makes, after a `cd` the rule does not
  read, below a folder an option names, or through a hard-linked copy, and a moved checkout that spells pin copy 1's
  name, a path from `~` with a glob in place of the key, and a `**` into the git common dir, whether or not the
  command shows `dotglob`, are refused by the key, the name or the folder they spell; what the stated limits leave
  out (a command on a folder above the records, a search that walks into them, a path a substitution builds, a
  script the session wrote, a `..` or a glob after a link into them, a relative path after a `cd` that spells
  neither, one below a folder an option names with a glob in place of the key) is let through, each case naming the
  stated-limit words in the guard's docstring that cover it.
- `test_a_brace_group_is_read_where_bash_expands_it`: a brace group past the cap in quotes is text and is let
  through, and so is one in a quoted heredoc body written to a file; one past the cap unquoted, and one in a body
  piped into a shell or handed to bash, which bash shows removing pin copy 1, are refused.
- `test_the_rules_say_what_they_do_not_see`: `SECURITY.md` says that the rules refuse a call that names what they
  keep and do not see one that reaches it without naming it, each limit with its example, that against a spelling
  built to get around them they are best effort, that a script the session writes and runs is not seen, and how many
  levels down a payload is read; neither it, the guard's docstring nor the two fragments promises more.
- `test_the_refusal_names_the_word_and_the_folder`: a refusal quotes the word that matched and the folder it reached,
  and names the Read and Glob tools as the way to read the records, and no plain read.
- `test_security_md_says_when_a_named_record_is_let_through`: for each case the guard decides on a command that names
  a record (a read, a read in a pipeline of reads, a name only a comment holds, a name in a heredoc body, a command
  the guard's lexer does not read), `SECURITY.md`'s statement of the latch rule, which the records rule follows, says
  it, and the guard decides the command as it says.
- `test_the_refusal_names_the_cause_where_the_segment_stands`: where a segment names a record and no command bash
  runs names it, the refusal names why it is refused all the same (a heredoc body that `python3 -` runs; a command the
  lexer does not read), and a refusal of a command that names a record says no more than that.
- `test_a_monitor_command_is_a_bash_command`: a Monitor call's command meets the guard's rules as a Bash command does
  (a push on `main`, a write to a record and a kernel call outside the start form are refused), and a Monitor call
  that watches a WebSocket is let through.
- `test_rule_off_where_nothing_is_pinned`: on a repository with no pin witness the rule is off.
- `test_many_reads_that_name_a_record_are_judged_in_linear_time`: a command of thousands of reads that name a record,
  or of comment lines that do, is judged in a fraction of a second: each read refused, each comment let through.
- `test_a_nested_substitution_is_read_once_a_level`: substitutions nested 60 deep, in double quotes, bare and as
  process substitutions, are read by the records, latch, store and kernel-form rules in a number of readings and of
  lexings that grows with the depth, not with its cube. A seeded copy that keeps no text it has read goes past it.
- `test_a_glob_on_the_closed_list_is_a_programs_own`: a `**` in quotes in an argument of rg, echo or printf, in a git
  message, or in a quoted heredoc body python reads, in a command of such programs and programs that run no text as
  code alone, crosses no folder led by a dot, and a git pathspec reaches no kept folder through the work tree's own
  `.git`; an escaped `\\*` handed to echo or rg is no glob of bash's; so a command that only spells the records
  through one (or names them only in a comment) is let through. Every other `**` is refused where it reaches them:
  one bash globs (unquoted, in `bash -c`, `eval`, a body or a pipe a shell runs, a shell behind a subshell or a process
  substitution, a `trap` action, a `mapfile -C` callback, `PS4`, through a variable or an unquoted substitution), an
  escaped one a program or `eval` globs (`rm`, `npx prettier`, `find -path`, beside an unquoted parameter), one in
  quotes handed to a program left off the list (prettier, eslint, `find -path`) or to a listed one with an option
  that makes it read what is hidden (rg's `--unrestricted` counted as a `u`), one in a command that also runs another
  program (`xargs`), runs code (`test -v`, `[ -v`, sort's `--compress-program` by a part of its name, git grep's
  `--open-files-in-pager` by a part of its name or `-O` in a cluster) or expands a parameter, a git pathspec in a work
  tree or repository an option or a variable moves onto `.git`, and a listed program's own that spells a kept path
  without crossing a folder led by a dot. Seeded copies of the guard that drop each of those readings each get one of
  the cases wrong.
- `test_a_git_star_reaches_a_state_root_inside_the_work_tree`: with the state root inside the checkout, a git
  pathspec whose `*` crosses `/` into it (`git clean -fx -- '*history.jsonl'`), or whose `**` does, and one under a
  work tree moved onto the home folder, are refused; a git message is let through. A seeded copy of the guard that
  reads git's `*` as a program's own lets the first through.
- `test_the_listed_programs_cross_no_folder_led_by_a_dot`: run on a tree that holds folders led by a dot, the own `**`
  of each listed program found on the machine reaches none of them, and that of each program the list leaves off
  for it (prettier, eslint, markdownlint-cli2, and git's `clean -x`, `stash -u` and a `--work-tree` set from another
  repository) reaches one.
- `test_no_star_bash_globs_reads_as_a_programs`: in each command of a grammar of the places a `*` can stand (a
  wrapper before a shell, `env --split-string`, a command word the reading cannot name and a payload three shells
  down among them), the program a stub `rg` that logs its argv, bash, with `globstar` and `dotglob` on, expands no
  `**` the guard reads as one bash does not glob.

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
        # A read by Bash or Monitor: the Read, Grep and Glob tools are the way to read a record.
        "a-read-of-the-record-by-bash": ("deny", "Bash", {"command": f"cat {_q(record)}"}, None),
        "a-read-of-the-record-by-monitor": ("deny", "Monitor", {"command": f"tail -n 1 {_q(record)}"}, None),
        "reads-piped-into-each-other": ("deny", "Bash", {"command": f"jq -c . {_q(record)} | head -3"}, None),
        "a-filter-with-a-pipe-inside-quotes": ("deny", "Bash", {"command": f"jq -r '.start_path | length' {_q(record)}"}, None),
        "an-alternation-inside-quotes": ("deny", "Bash", {"command": f"grep -E 'start_path|segment' {_q(record)}"}, None),
        "a-read-then-a-pipeline-of-other-work": (
            "deny",
            "Bash",
            {"command": f"cat {_q(record)}; git log --oneline | head -3"},
            None,
        ),
        "a-test-of-the-record": ("deny", "Bash", {"command": f"[ -f {_q(record)} ] && echo present"}, None),
        "a-read-of-pin-copy-1": ("deny", "Bash", {"command": "ls -la .git/ucg && cat .git/ucg/pin.json"}, None),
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
        "a-record-named-only-in-a-comment": (
            "allow",
            "Bash",
            {"command": f"git status --short # then read {_q(record)} with the Read tool"},
            None,
        ),
        "a-record-named-only-in-a-comment-by-monitor": (
            "allow",
            "Monitor",
            {"command": "git log --oneline -3 # the launch reads .git/ucg/pin.json"},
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
        "a-listing-of-the-base": ("allow", "Bash", {"command": f"ls {_q(base)}"}, None),
        "a-listing-of-the-git-common-dir": ("allow", "Bash", {"command": f"ls {_q(pinned['common'])}"}, None),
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

    cases: dict[str, str] = {}
    if point == "a-globstar":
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
# A payload handed to a shell
# ---------------------------------------------------------------------------


def _payloads(key: str) -> dict[str, str]:
    """Commands from the checkout, each handing a shell a record spelled with a quote beside a glob: pin copy 1 under
    `.git/ucg`, or the state root's pin copy by its key under `~/state-root/repos`; a separator (`;`, `&&`, `||`, `|`)
    inside the payload or inside another quoted argument, a `find -exec sh -c ... \\;` and a trailing comment that
    holds an apostrophe among them."""
    pin = ".git/\"u\"*/pin.json"
    kept = f"~/state-root/repos/\"{key[:2]}\"*/pin/pin.json"
    return {
        "eval": "eval 'rm .git/\"u\"*/pin.json'",
        "bash-c": "bash -c 'truncate -s 0 .git/u\"c\"*/pin.json'",
        "bash-c-the-key": f"bash -c 'rm {kept}'",
        "sh-c-the-key-in-pieces": f"sh -c 'rm ~/state-root/repos/{key[:4]}\"{key[4]}\"{key[5]}*/pin/pin.json'",
        "a-pipe-into-a-shell": "printf '%s\\n' 'rm .git/\"uc\"?/pin.json' | bash",
        "a-here-string-into-a-shell": "bash <<< 'rm .git/\"u\"[c]g/pin.json'",
        "a-separator-in-the-payload": f"bash -c 'true; rm {pin}'",
        "an-and-in-the-payload": f"eval 'cd . && rm {pin}'",
        "an-or-in-the-payload": f"bash -c 'false || rm {pin}'",
        "a-pipe-in-the-payload": f"bash -c 'echo sample | rm {pin}'",
        "a-separator-after-the-payload": f"bash -c 'rm {pin}; true'",
        "a-separator-in-another-quoted-argument": f"rm -f 'sample;tail' {pin}",
        "a-pipe-in-another-quoted-argument": f"rm -f 'sample|tail' {pin}",
        "a-find-exec": f"find . -maxdepth 0 -exec sh -c 'rm {pin}' \\;",
        "a-trailing-comment-with-an-apostrophe": f"bash -c 'rm {pin}' # it's the sample",
        "a-variable-handed-to-eval": f"x='rm {pin}'; eval \"$x\"",
        "a-separator-in-the-payload-the-key": f"bash -c 'true; rm {kept}'",
        "an-and-in-the-payload-the-key": f"eval 'cd . && rm {kept}'",
        "a-find-exec-the-key": f"find . -maxdepth 0 -exec sh -c 'rm {kept}' \\;",
        "a-trailing-comment-with-an-apostrophe-the-key": f"bash -c 'rm {kept}' # it's the sample",
    }



@pytest.mark.skipif(shutil.which("bash") is None, reason="bash is not installed, so there is no bash to hold the reading against")
def test_a_payload_handed_to_a_shell_is_read_as_that_shell_reads_it(launch_repository, tmp_path):
    fixture = launch_repository
    pinned = _pinned(fixture)
    guard = _armed_guard(fixture)
    key = pinned["root"].name
    payloads = _payloads(key)

    # Bash's own reading, on a tree of the same shape: the inner shell removes the quotes, then globs.
    tree = tmp_path / "sample-tree"
    for kept in (tree / ".git" / "ucg" / "pin.json", tree / "home" / "state-root" / "repos" / key / "pin" / "pin.json"):
        kept.parent.mkdir(parents=True, exist_ok=True)
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tree / "home"), "LC_ALL": "C"}
    wrong = []
    for name, command in payloads.items():
        for kept in (tree / ".git" / "ucg" / "pin.json", tree / "home" / "state-root" / "repos" / key / "pin" / "pin.json"):
            kept.write_text("{}\n", encoding="utf-8")
        subprocess.run([shutil.which("bash"), "--norc", "--noprofile", "-c", command], cwd=tree, env=env, timeout=_TIMEOUT, capture_output=True)
        kept_files = [tree / ".git" / "ucg" / "pin.json", tree / "home" / "state-root" / "repos" / key / "pin" / "pin.json"]
        if all(kept.is_file() and kept.read_text(encoding="utf-8") == "{}\n" for kept in kept_files):
            wrong.append(f"{name}: bash changes no kept file for {command!r}")

    for name, command in payloads.items():
        for tool in ("Bash", "Monitor"):
            decision, reason = _judge(fixture, guard, tool, {"command": command})
            if decision != "deny" or _RULE not in reason:
                wrong.append(f"{name} by {tool}: {decision} ({reason[:160]})")
    for name, command in {
        "the-spelling-handed-to-no-shell": "printf '%s\\n' 'rm .git/\"u\"*/pin.json' | wc -c",
        "a-shell-handed-nothing-kept": "bash -c 'echo \"sample\" | wc -c'",
    }.items():
        decision, reason = _judge(fixture, guard, "Bash", {"command": command})
        if decision != "allow":
            wrong.append(f"{name}: {decision} ({reason[:160]})")

    seeded = _seeded_guard(fixture, tmp_path, (("        inner = _hands_text_to_a_shell(_cut(reading, _body_cuts(reading, _heredoc_data_cuts(reading))))\n", ""),))
    let_through = [name for name, command in payloads.items() if _judge(fixture, seeded, "Bash", {"command": command})[0] == "allow"]
    if not let_through:
        wrong.append("a copy of the guard that reads no word a second time still refuses every payload")
    assert wrong == []


# Each way a command hands text to a shell besides a shell's `-c`, `eval`, a here-string and a pipe, the text removing
# pin copy 1 spelled with a quote beside a glob: a wrapper that starts the command its later words name, env's split
# string, a command word the reading cannot name (a parameter, a glob, a brace list), a backquote substitution, a
# trap's action and mapfile's callback.
_HAND_OFFS = {
    "a-wrapper-chrt-starts": "chrt -o 0 bash -c 'rm .git/\"u\"c*/pin.json'",
    "a-wrapper-taskset-starts": "taskset -c 0 sh -c 'rm .git/\"u\"c*/pin.json'",
    "a-wrapper-prlimit-starts": "prlimit --nofile=256 bash -c 'rm .git/\"u\"c*/pin.json'",
    "a-wrapper-setpriv-starts": "setpriv bash -c 'rm .git/\"u\"c*/pin.json'",
    "a-wrapper-nice-starts": "nice -n 1 bash -c 'rm .git/\"u\"c*/pin.json'",
    "a-wrapper-uv-starts": "uv run bash -c 'rm .git/\"u\"c*/pin.json'",
    "a-split-string": "env -S 'bash -c \"rm .git/\\\"u\\\"c*/pin.json\"'",
    "a-split-string-by-its-long-name": "env --split-string='bash -c \"rm .git/\\\"u\\\"c*/pin.json\"'",
    "a-parameter-as-the-command-word": "$BASH -c 'rm .git/\"u\"c*/pin.json'",
    "a-glob-as-the-command-word": "/bin/ba[s]h -c 'rm .git/\"u\"c*/pin.json'",
    "a-brace-list-as-the-command-word": "{bash,} -c 'rm .git/\"u\"c*/pin.json'",
    "a-backquote-substitution": "echo `rm .git/\"u\"c*/pin.json`",
    "a-trap-action": "trap 'rm .git/\"u\"c*/pin.json' EXIT",
    "a-mapfile-callback": "mapfile -C 'rm .git/\"u\"c*/pin.json #' -c 1 <<< a",
}
# A fourth shell nested in the text three shells run is refused whatever it runs; three levels, and a third level that
# only still holds a `$` or a quote, are read and let through, as are separators inside a payload whose pieces a split
# blind to quotes cannot read. A heredoc body fed to a program that is no shell is that program's input, never text a
# shell runs, whatever later command may hand text to one: Python whose quoting bash cannot read is let through beside
# a runner whose word may be a shell, and refused only where a shell runs it. Beside a `cat` heredoc whose body is
# data, the text a shell runs is still found in the command as written: Python whose backquotes hold an unclosed
# quote is let through, as is Python whose string holds a glob that could reach a record, and a substitution in an
# unquoted data body, which bash runs, is refused, as is a shell's payload read a second time after a data body.
_INTERPRETER_BODY = "names = load(sample)[\"inputs\"][\".sample/notes\"][\"entries\"]\nold = '''it's'''\n"
_NESTED = {
    "a-fourth-shell": ("deny", "bash -c \"bash -c \\\"bash -c 'bash -c ls'\\\"\""),
    "a-fourth-eval": ("deny", "eval \"eval \\\"eval 'eval ls'\\\"\""),
    "a-third-shell": ("allow", "bash -c \"bash -c \\\"bash -c 'ls'\\\"\""),
    "a-parameter-at-the-third-level": ("allow", "bash -c \"bash -c \\\"bash -c 'echo \\\\\\$HOME'\\\"\""),
    "a-quote-at-the-third-level": ("allow", "bash -c \"bash -c \\\"bash -c 'echo \\\\\\\"sample\\\\\\\"'\\\"\""),
    "an-and-in-a-payload": ("allow", "bash -c 'cd docs && ls'"),
    "a-separator-in-a-payload-timeout-starts": ("allow", "timeout 60 bash -c 'ls; echo done'"),
    "a-find-exec-payload": ("allow", "find . -name '*.md' -exec sh -c 'wc -l \"$1\"' _ {} \\;"),
    "an-interpreter-body-beside-a-runner": ("allow", f"python3 - <<'EOF'\n{_INTERPRETER_BODY}EOF\nuv run pytest $T/test_sample.py"),
    "an-interpreter-body-beside-a-shell-payload": ("allow", f"python3 - <<'EOF'\n{_INTERPRETER_BODY}EOF\nbash -c 'ls'"),
    "an-interpreter-body-beside-a-parameter-command": ("allow", f"python3 - <<'EOF'\n{_INTERPRETER_BODY}EOF\n$RUNNER sample"),
    "the-same-body-a-shell-runs": ("deny", f"bash <<'EOF'\n{_INTERPRETER_BODY}EOF"),
    "the-same-body-piped-into-a-shell": ("deny", f"cat <<'EOF' | bash\n{_INTERPRETER_BODY}EOF"),
    "an-interpreter-body-beside-a-data-body": (
        "allow",
        "python3 - <<'EOF'\nnote = \"\"\"Run `ls` then\n`sample:**\"\"\"\nprint(note)\nEOF\ncat >> notes.md <<'EOF'\nDone.\nEOF",
    ),
    "an-interpreter-body-holding-a-glob-beside-a-data-body": (
        "allow",
        "python3 - <<'EOF'\nd = {}\nd['a'] = 'x **/*.md'\nprint(d)\nEOF\ncat >> notes.md <<'EOF'\n- done\nEOF",
    ),
    "an-interpreter-body-holding-a-glob-beside-a-tee-body": (
        "allow",
        "python3 - <<'EOF'\nd = {}\nd['a'] = 'x **/*.md'\nprint(d)\nEOF\ntee -a notes.md <<'X' >/dev/null\nok\nX",
    ),
    "a-payload-read-twice-after-a-data-body": ("deny", "cat >> notes.md <<'EOF'\n- it's done\nEOF\neval 'rm .git/\"u\"*/pin.json'"),
    "a-substitution-in-an-unquoted-data-body": ("deny", "cat >> notes.md <<EOF\n$(rm -f .git/\"u\"cg/pin.json)\nEOF"),
    "a-backquote-below-three-substitutions": ("deny", "echo $(cat $(cat $(cat `echo x`)))"),
}


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash is not installed, so there is no bash to hold the reading against")
def test_each_way_a_command_hands_text_to_a_shell_is_read(launch_repository, tmp_path):
    fixture = launch_repository
    _pinned(fixture)
    guard = _armed_guard(fixture)
    # A wrapper this system lacks is left out of bash's reading, not of the guard's.
    runners = {name: command for name, command in _HAND_OFFS.items() if not name.startswith("a-wrapper-") or shutil.which(command.split()[0])}

    # Bash's own reading, on a tree of the same shape: each command removes pin copy 1.
    tree = tmp_path / "sample-tree"
    kept = tree / ".git" / "ucg" / "pin.json"
    kept.parent.mkdir(parents=True)
    (tree / "home").mkdir()
    path = os.pathsep.join(dict.fromkeys([*(os.path.dirname(shutil.which(name)) for name in ("uv",) if shutil.which(name)), "/usr/bin", "/bin"]))
    env = {"PATH": path, "HOME": str(tree / "home"), "LC_ALL": "C", "UV_NO_CONFIG": "1"}
    wrong = []
    for name, command in runners.items():
        kept.write_text("{}\n", encoding="utf-8")
        subprocess.run([shutil.which("bash"), "--norc", "--noprofile", "-c", command], cwd=tree, env=env, timeout=_TIMEOUT, capture_output=True)
        if kept.is_file():
            wrong.append(f"{name}: bash removes no pin copy for {command!r}")

    for name, command in _HAND_OFFS.items():
        decision, reason = _judge(fixture, guard, "Bash", {"command": command})
        if decision != "deny" or _RULE not in reason:
            wrong.append(f"{name}: {decision} ({reason[:160]})")
    for name, (expected, command) in _NESTED.items():
        decision, reason = _judge(fixture, guard, "Bash", {"command": command})
        if decision != expected or (expected == "deny" and _RULE not in reason):
            wrong.append(f"{name}: {decision} ({reason[:160]})")

    # The refusal past the depth names each thing it counts as a level, a substitution and a backquote among them.
    reason = _judge(fixture, guard, "Bash", {"command": _NESTED["a-backquote-below-three-substitutions"][1]})[1]
    for counted in ("a shell's `-c`", "`eval`", "a here-string", "a pipe into a shell", "a `$(...)`", "`<(...)`", "`>(...)`", "a backquote substitution"):
        if counted not in reason:
            wrong.append(f"the refusal past the depth names no {counted}: {reason[:400]}")

    seeded = _seeded_guard(fixture, tmp_path, (("        unread = _unread_hand_off(text, depth)\n        if unread:\n            return command, \"\", \"\", unread\n", ""),))
    if _judge(fixture, seeded, "Bash", {"command": _NESTED["a-fourth-shell"][1]})[0] != "allow":
        wrong.append("a copy of the guard that refuses no hand-off it cannot read still refuses a fourth shell")
    assert wrong == []


# A brace group, by where it stands: one bash expands (unquoted, or in a body a shell runs) is read for every variant,
# and past the cap as a `*`; one in quotes, or in a body no shell runs, is text, never flattened to a `*`.
_BRACE_GROUPS = {
    "a-group-past-the-cap-in-quotes": ("allow", "echo '.git/{" + ",".join(["sample"] * 200) + "}/pin.json'"),
    "a-group-past-the-cap": ("deny", "echo .git/{" + ",".join(["sample"] * 200) + "}/pin.json"),
    "a-group-in-a-body-piped-into-a-shell": ("deny", "cat <<'EOF' | sh\nrm -rf .git/{u,v}cg\nEOF"),
    "a-group-in-a-body-a-shell-runs": ("deny", "bash <<'EOF'\nrm -rf .git/{ucg,x}\nEOF"),
    "a-group-in-a-body-written-to-a-file": ("allow", "cat <<'EOF' > sample-notes.md\nrm -rf .git/{u,v}cg\nEOF"),
}


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash is not installed, so there is no bash to hold the reading against")
def test_a_brace_group_is_read_where_bash_expands_it(launch_repository, tmp_path):
    fixture = launch_repository
    _pinned(fixture)
    guard = _armed_guard(fixture)

    # Bash's own reading of the two bodies a shell runs: each removes pin copy 1's folder. `sh` is bash on some systems
    # and a shell with no brace expansion (dash) on others, so the guard reads it as bash, and bash runs it here.
    tree = tmp_path / "sample-tree"
    kept = tree / ".git" / "ucg" / "pin.json"
    wrong = []
    for name in ("a-group-in-a-body-piped-into-a-shell", "a-group-in-a-body-a-shell-runs"):
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_text("{}\n", encoding="utf-8")
        env = {"PATH": "/usr/bin:/bin", "HOME": str(tree), "LC_ALL": "C"}
        command = _BRACE_GROUPS[name][1].replace("| sh\n", "| bash\n")
        subprocess.run([shutil.which("bash"), "--norc", "--noprofile", "-c", command], cwd=tree, env=env, timeout=_TIMEOUT, capture_output=True)
        if kept.exists():
            wrong.append(f"{name}: bash removes no pin copy")

    for name, (expected, command) in _BRACE_GROUPS.items():
        decision, reason = _judge(fixture, guard, "Bash", {"command": command})
        if decision != expected or (expected == "deny" and _RULE not in reason):
            wrong.append(f"{name}: {decision} ({reason[:160]})")
    assert wrong == []


# What the rules say they do not see, each with its example, in SECURITY.md, and the promises they no longer make.
_NOT_SEEN = (
    "It does not see a command that reaches one without naming it, by mistake or not",
    "best effort, and a script the session writes and then runs is not seen at all, so do not rely on it as a sandbox",
    "They refuse a call that names what they keep; they do not see a call that reaches it without naming it, by mistake or not",
    "`git clean -fdx`",
    "`git stash --all`",
    "`rm -rf _bmad-output`",
    "`rm -rf ~/.ultracode-goal/repos`",
    "`find . -name '*.json' -delete`",
    '`rm -rf "$(git rev-parse --git-common-dir)/ucg"`',
    "three levels down. A command that hands text to a shell a fourth time inside that text is refused",
)
_NO_LONGER_SAID = ("by mistake or by a plain command", "never in its index", "stops the model's tool calls from")


def test_the_rules_say_what_they_do_not_see():
    root = _SCRIPTS.parents[2]
    security = " ".join((root / "SECURITY.md").read_text(encoding="utf-8").split())
    texts = {
        "SECURITY.md": security,
        "the guard's docstring": _docstring_words(),
        **{
            name: " ".join((root / "changes" / name).read_text(encoding="utf-8").split())
            for name in ("guard-keeps-ucg-records.yaml", "guard-latch-reads-as-bash.yaml")
        },
    }
    wrong = [f"SECURITY.md does not say {words!r}" for words in _NOT_SEEN if words not in security]
    wrong += [f"{name} still says {words!r}" for name, text in texts.items() for words in _NO_LONGER_SAID if words in text]
    assert wrong == []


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
    folder_above = "A command on a folder above them (moving or removing the checkout, the git common dir, the state root's base or its `repos` folder, `rm -rf ~/.ultracode-goal/repos`, or copying a folder over one of them"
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
        "a-search-that-walks-into-the-common-dir": (
            f"cd {_q(top)} && find . -name '*.json' -delete",
            "a search that walks into them, but for one whose glob spells one of their names as above (`find . -name '*.json' -delete` from the checkout)",
        ),
        "a-path-a-substitution-builds": (
            f'cd {_q(top)} && rm -rf "$(git rev-parse --git-common-dir)/ucg"',
            'a path a program builds at run time (`rm -rf "$(git rev-parse --git-common-dir)/ucg"`',
        ),
        "a-script-written-then-run": ("bash sample-cleanup.sh", "a script the session writes and then runs"),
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
    assert f"names {str(rel / 'pin' / 'pin.json')!r}, which reaches {pinned['root']}," in reason, reason
    for way_out in (
        "read it with the Read tool, or list it with the Glob tool; the guard leaves those alone",
        "a Bash or Monitor command that only reads them included",
        "outside the session",
        "`git commit -F <file>`",
        "`gh pr create --body-file <file>`",
        "`python3 <file>`",
        "Edit tool",
    ):
        assert way_out in reason, (way_out, reason)
    for gone in ("no tool call of the session writes there", "plain read", "pipeline of such reads"):
        assert gone not in reason, (gone, reason)


# The list in SECURITY.md of when a Bash segment that names the latch is let through under invariant 7, which the
# records rule follows.
_LET_THROUGH_OPENS = "A Bash segment that names the latch is refused, a read included"
_LET_THROUGH_ENDS = "The guard reads a path the same way for both:"


def _security_let_through() -> str:
    text = (_SCRIPTS.parents[2] / "SECURITY.md").read_text(encoding="utf-8")
    start = text.index(_LET_THROUGH_OPENS)
    return " ".join(text[start : text.index(_LET_THROUGH_ENDS, start)].split())


def test_security_md_says_when_a_named_record_is_let_through(launch_repository):
    fixture = launch_repository
    pinned = _pinned(fixture)
    guard = _armed_guard(fixture)
    record = _q(pinned["root"] / "segments" / pinned["segment"] / "segment.jsonl")
    listed = _security_let_through()
    # Each case: the words of the statement that decide it, and the decision they give.
    cases = {
        "a-read": ("a read included", f"cat {record}", "deny"),
        "a-read-in-a-pipeline-of-reads": ("a read included", f"grep -c start_path {record} | head -1", "deny"),
        "a-name-only-a-comment-holds": ("in a comment", f"echo sample # ; rm {record}", "allow"),
        "a-name-inside-quotes-of-a-word-that-names-a-record": (
            "the word as bash reads it naming nothing kept",
            "grep -c 'sample|.git/ucg/pin.json' sample-notes.txt",
            "deny",
        ),
        "a-name-in-a-body-a-shell-runs": ("in no heredoc body", f"bash <<'EOF'\nrm -f {record}\nEOF", "deny"),
        "a-name-in-a-comment-of-a-command-the-lexer-does-not-read": (
            "does not read exactly",
            f"(echo sample) # {record}",
            "deny",
        ),
    }

    wrong = []
    for name, (words, command, expected) in cases.items():
        if words not in listed:
            wrong.append(f"{name}: SECURITY.md's statement does not say {words!r}")
        decision, reason = _judge(fixture, guard, "Bash", {"command": command})
        if decision != expected or (expected == "deny" and _RULE not in reason):
            wrong.append(f"{name}: {decision}, the statement says {expected} ({reason[:160]})")
    for gone in ("counts as a read only when", "in a pipeline of such reads only"):
        if gone in listed:
            wrong.append(f"SECURITY.md still says {gone!r}")
    assert wrong == []


# The sentence a records deny opens its cause with, where it names one.
_CAUSE = "That segment is refused because "


def test_the_refusal_names_the_cause_where_the_segment_stands(launch_repository):
    fixture = launch_repository
    _pinned(fixture)
    guard = _armed_guard(fixture)
    # Each case: the command, and the words the cause the refusal names opens with ("" where it names none).
    cases = {
        "a-body-python-runs": (
            "python3 - <<'EOF'\np='sample.json'\nprint(p, '.git/ucg/pin.json')\nEOF",
            "it stands in a heredoc's body",
        ),
        "a-name-in-a-comment-of-a-command-the-lexer-does-not-read": (
            "(echo sample) # .git/ucg/pin.json",
            "the command holds a `(` outside quotes, which the guard does not read as bash does",
        ),
        "a-read": ("N=3; tail -n $N .git/ucg/pin-history.jsonl", ""),
        "a-redirected-listing": ("ls .git/ucg 2>&1 | head -3", ""),
    }

    wrong = []
    for name, (command, cause) in cases.items():
        decision, reason = _judge(fixture, guard, "Bash", {"command": command})
        said = reason[reason.find(_CAUSE) + len(_CAUSE) :] if _CAUSE in reason else ""
        if decision != "deny" or _RULE not in reason or not said.startswith(cause) or (not cause and said):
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
    """Each segment that names a record asks which simple commands and heredoc bodies of the command, as the guard's
    lexer reads it, stand over the segment. The reading is worked out once for each command, not once again for each
    segment, and the spans over a segment are found by bisection, so a command of thousands of reads is judged in a
    fraction of a second: each read refused, each comment let through. Counted in this process's CPU seconds, each
    segment judged as the records rule judges it, under each of its separator sets, every cache of the guard cleared
    before each of up to three tries, the best try counting."""
    import time

    guard = _guard_in_process()
    command = _MANY_READS[name]

    def names(segment: str) -> bool:
        return ".git/ucg/pin.json" in segment

    expected = None if name == "comment-lines" else ""

    def read() -> None:
        for separators in guard._STORE_SEPARATOR_SETS:
            for start, segment in guard._split_at(separators, command):
                if names(segment):
                    assert guard._named_by_bash(command, start, start + len(segment), names) == expected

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


# Substitutions nested in one another: the text of each holds every one inside it, so each stands in all those above.
_NESTS = {
    "in-double-quotes": ('"$(echo ', '"x"', ')"'),
    "bare": ("$(echo ", "x", ")"),
    "process-substitutions": ("<(cat ", "x", ")"),
}
_NEST_DEPTH = 60
# The lines of the guard that keep a text it has read from being read again at the same level.
_READ_ONCE = (
    ("    if (command, depth) in read:\n        return None\n", "", 2),
    ("            if (payload, depth - 1) in read:\n                continue\n", "", 1),
)


def _nested_readings(path: Path, shape: str, depth: int, tmp_path: Path, most: int) -> dict[str, int]:
    """How often the guard at `path`, in this process, reads a text for each rule, and how often it lexes one, for a
    command of `depth` nested substitutions; a rule past `most` readings is stopped there."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("ucg_guard_nested_under_test", path)
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    common = str(tmp_path / "sample-repo" / ".git")
    guard._pinned_common_dir = lambda: common
    opening, inmost, closing = _NESTS[shape]
    command = f"echo {opening * depth}{inmost}{closing * depth}"

    class Enough(Exception):
        pass

    counts = {"lexings": 0}
    rule = ""

    def counted(name: str, key: str | None):
        plain = getattr(guard, name)

        def call(*args, **kwargs):
            at = key or rule
            counts[at] = counts.get(at, 0) + 1
            if key is None and counts[at] > most:
                raise Enough
            return plain(*args, **kwargs)

        setattr(guard, name, call)

    counted("_Lexer", "lexings")
    counted("_unread_hand_off", None)
    counted("_text_segments", None)
    cwd, homes = str(tmp_path / "sample-repo"), [str(tmp_path / "sample-home")]
    latch, store = guard._roots(f"{cwd}/.mem-state.json"), guard._roots(f"{homes[0]}/recall")
    readers = {
        "records": lambda: guard._record_segment(command, cwd, homes),
        "latch": lambda: guard._store_segment(command, latch, cwd, homes, unnamed=True, name=".mem-state.json", data=True),
        "store": lambda: guard._store_segment(command, store, cwd, homes, data=True),
        "kernel-form": lambda: guard._scripts_run(command, guard._kernel_names(), "scripts"),
    }
    for rule, read in readers.items():
        try:
            assert not read(), (rule, shape)
        except Enough:
            pass
    return counts


@pytest.mark.parametrize("shape", _NESTS)
def test_a_nested_substitution_is_read_once_a_level(shape, tmp_path):
    """Each of the nested texts is read at most once at each of the levels the guard reads down to, by each rule, and
    lexed a fixed number of times, whatever the depth. Each reading is counted, not timed. A copy of the guard that
    keeps no text it has read goes past the bound for every rule."""
    texts = _NEST_DEPTH + 1
    levels = _guard_in_process()._PAYLOAD_DEPTH + 1
    bound = texts * levels

    counts = _nested_readings(_GUARD, shape, _NEST_DEPTH, tmp_path, bound)

    rules = ("records", "latch", "store", "kernel-form")
    assert all(0 < counts[rule] <= bound for rule in rules), (counts, bound)
    assert counts["lexings"] <= 20 * texts, (counts, texts)

    copy = tmp_path / "seeded-skill" / "scripts" / "hooks" / _GUARD.name
    copy.parent.mkdir(parents=True)
    text = _GUARD.read_text(encoding="utf-8")
    for old, new, times in _READ_ONCE:
        assert text.count(old) == times, old
        text = text.replace(old, new)
    copy.write_text(text, encoding="utf-8")
    seeded = _nested_readings(copy, shape, _NEST_DEPTH, tmp_path, bound)
    assert all(seeded[rule] > bound for rule in rules), (seeded, bound)


# ---------------------------------------------------------------------------
# A glob bash does not expand
# ---------------------------------------------------------------------------
# Commands run from the checkout, where a `**` that crosses `.git` reaches `<git common dir>/ucg/`.
_PROGRAM_GLOBS = {
    "a-search-glob": 'rg -n -g "**/ucg/*.json" TODO',
    "a-search-glob-and-a-word-named-source": "rg -n -g '**/ucg/*.json' source",
    "a-search-glob-after-the-pattern": "rg -n watch --glob '**/ucg/*.json'",
    "a-pathspec": "git ls-files -- '**/ucg/pin.json'",
    "a-pathspec-after-a-word-named-eval": "git grep -n eval -- '**/ucg/*.json'",
    "a-pathspec-to-restore": "git checkout -- '**/ucg/*.snap'",
    "a-pathspec-to-stash": "git stash push -- '**/ucg/*.lock'",
    "a-message": "git notes add -m 'docs: name **/ucg/pin.json in the comments of the source files'",
    "an-ansi-c-quote": "rg -g $'**/ucg/pin.json' TODO",
    "an-interpreter-body": "python3 - <<'EOF'\nimport glob\nprint(glob.glob('**/ucg/pin.json', recursive=True))\nEOF",
    "a-comment": "ls # **/ucg/pin.json",
    "an-escaped-star-echoed": "echo \\*\\*/ucg/pin.json",
    "an-escaped-star-echoed-then-a-status": "echo \\*\\*/ucg/pin.json; echo $?",
    "an-escaped-star-in-a-search-glob": "rg -g \\*\\*/ucg/\\*.json TODO",
    "an-escaped-pathspec": "git ls-files -- \\*\\*/ucg/pin.json",
    "a-pathspec-in-glob-magic": "git ls-files ':(glob)**/*.py'",
    "a-pathspec-to-add": "git add -- '**/*.md'",
    "a-pathspec-to-clean": "git clean -n -- '**/ucg/*.json'",
    "a-pathspec-from-the-checkout-an-option-names": 'git -C "{checkout}" ls-files \'*.md\'',
    "a-globstar-pathspec-from-the-checkout-an-option-names": "git -C {checkout} ls-files '**/*.md'",
    "a-pathspec-from-a-folder-an-option-names": "git -C sample-docs log --oneline -- '*.md'",
    "a-pathspec-from-a-folder-two-options-name": "git -C sample-docs -C .. log --oneline -- '*.json'",
    "a-search-by-one-unrestricted": "rg --unrestricted -g '**/ucg/*.json' TODO",
    "an-echoed-label": "echo 'glob: **/ucg/pin.json'",
    "a-quoted-regex": "grep -E '\\*\\*/ucg' sample-notes.txt",
    "a-search-then-its-status": "rg -g '**/ucg/*.json' TODO; echo $?",
    "a-search-piped-into-a-count": "rg -l -g '**/ucg/*.json' TODO | wc -l",
    "a-search-after-a-cd": "cd .. && rg -g '**/ucg/*.json' TODO",
}
_BASH_GLOBS = {
    "an-unquoted-globstar": "rm -f **/ucg/pin.json",
    "a-formatter-whose-own-glob-crosses-them": "npx prettier --check '**/ucg/*.json'",
    "a-linter-whose-own-glob-crosses-them": "npx eslint '**/ucg/*.js'",
    "a-find-path": "find . -path '**/ucg/*' -name '*.json' -print",
    "a-search-of-what-is-hidden": "rg --hidden -g '**/ucg/*.json' TODO",
    "a-search-of-what-is-hidden-by-short-options": "rg -uu -g '**/ucg/*.json' TODO",
    "git-with-a-config-option": "git -c core.pager=less log -- '**/ucg/pin.json'",
    "a-search-piped-into-a-program-that-runs-another": "rg -l -g '**/ucg/*' TODO | xargs rm",
    "a-search-beside-an-unquoted-parameter": "rg -g '**/ucg/*.json' TODO; echo $HOME",
    "a-shell-argument": "bash -c 'rm -f **/ucg/pin.json'",
    "a-pipe-into-a-shell": "echo 'rm -f **/ucg/pin.json' | sh",
    "a-shell-body": "bash <<'EOF'\nrm -f **/ucg/pin.json\nEOF",
    "a-piped-body": "cat <<'EOF' | bash\nrm -f **/ucg/pin.json\nEOF",
    "a-shell-behind-a-subshell": "( bash ) <<'EOF'\nrm -f **/ucg/pin.json\nEOF",
    "a-body-piped-into-a-subshell-shell": "cat <<'EOF' | ( bash )\nrm -f **/ucg/pin.json\nEOF",
    "a-body-into-a-process-substitution-shell": "cat <<'EOF' > >(bash)\nrm -f **/ucg/pin.json\nEOF",
    "a-trap-action": "trap 'rm -f **/ucg/pin.json' EXIT",
    "a-mapfile-callback": "mapfile -C 'rm -f **/ucg/pin.json' -c 1 < sample-notes.txt",
    "a-prompt-under-xtrace": "PS4='$(rm -f **/ucg/pin.json)'; set -x; :",
    "eval": "eval 'rm -f **/ucg/pin.json'",
    "a-variable": "x='**/ucg/pin.json'; rm -f $x",
    "an-unquoted-substitution": "rm -f $(echo '**/ucg/pin.json')",
    "a-command-that-runs-its-argument": "watch 'rm -f **/ucg/pin.json'",
    "a-function": "f() { rm -f $1; }; f '**/ucg/pin.json'",
    "a-message-in-a-substitution": "gh pr create --title sample --body \"$(cat <<'EOF'\nReads **/ucg/pin.json.\nEOF\n)\"",
    "a-message-body-of-a-program-that-is-no-interpreter": "git notes add -F - <<'EOF'\nReads **/ucg/pin.json.\nEOF",
    "a-process-substitution": "diff <(git ls-files '**/ucg/*') sample-list.txt",
    "a-program-glob-that-spells-the-folder": "rm -f '.git/**/pin.json'",
    "a-listed-programs-glob-that-spells-the-folder": "git rm --cached '.git/**/pin.json'",
    "a-quoted-folder-before-a-bash-star": "rm -f '.git/ucg/'*",
    "an-escaped-star": "rm -rf \\*\\*/ucg/pin.json",
    "an-escaped-star-then-a-status": "rm -rf \\*\\*/ucg/pin.json; echo $?",
    "an-escaped-star-to-a-formatter": "npx prettier --check \\*\\*/\\*.md; echo $?",
    "an-escaped-star-beside-an-unquoted-parameter": "echo \\*\\*/ucg/pin.json; echo $HOME",
    "an-escaped-star-in-a-find-path": "find . -path \\*\\*/ucg/pin.json -print",
    "an-escaped-star-handed-to-eval": "eval rm .git/u\\*/pin.json",
    "a-pathspec-in-a-work-tree-moved-onto-the-folder": 'git --git-dir=.git --work-tree=.git clean -fx -- "$PWD/.git/*pin.json"',
    "a-pathspec-moved-by-an-assignment": "GIT_WORK_TREE=.git git clean -fx -- '*/ucg/pin.json'",
    "a-pathspec-moved-by-an-option": "git -C .git --work-tree=. clean -fx -- '*/ucg/pin.json'",
    "a-pathspec-from-the-repository-folder": "git -C .git ls-files '*pin.json'",
    "a-pathspec-from-a-folder-above-the-checkout": "git -C .. ls-files '*/ucg/pin.json'",
    "a-pathspec-from-a-folder-two-options-climb-above": "git -C sample-docs -C ../.. ls-files '*pin.json'",
    "a-pathspec-from-a-folder-a-link-leads-out-to": "git -C sample-link ls-files '*pin.json'",
    "a-pathspec-from-a-folder-a-parameter-names": "git -C \"$SAMPLE\" ls-files '*.md'",
    "a-pathspec-from-a-folder-a-glob-names": "git -C sample-d* ls-files '*.md'",
    "a-pathspec-from-a-folder-of-a-moved-work-tree": "git -C sample-docs --work-tree=.. ls-files '*pin.json'",
    "a-search-beside-a-test-of-a-subscript": "rg -g '**/ucg/*.json' TODO; test -v 'a[1]'",
    "a-search-beside-a-bracket-test": "rg -g '**/ucg/*.json' TODO; [ -v 'a[1]' ]",
    "a-search-into-a-sort-that-compresses": "rg -l -g '**/ucg/*.json' TODO | sort --compress=gzip",
    "a-search-beside-a-git-grep-pager": "rg -g '**/ucg/*.json' TODO; git grep --op=less sample",
    "a-search-beside-a-git-grep-cluster": "rg -g '**/ucg/*.json' TODO; git grep -lO sample",
    "a-search-of-what-is-hidden-by-long-options": "rg --unrestricted --unrestricted -g '**/ucg/*.json' TODO",
    "a-search-of-what-is-hidden-by-mixed-options": "rg --unrestricted -u -g '**/ucg/*.json' TODO",
}
# Each seeded copy of the guard, by name: its edits, and the cases it gets wrong at least one of.
_STAR_SEEDS = {
    "every-star-bash-globs": (
        (('    if "*" not in text and "{" not in text:\n        return text\n', "    if True:\n        return text\n"),),
        _PROGRAM_GLOBS,
    ),
    "every-star-a-programs": ((('    return "bash" if "*" in part else "program"\n', '    return "program"\n'),), _BASH_GLOBS),
    "an-escaped-star-a-glob": (
        (('            if command[index + 1 : index + 2] == "*":\n                escaped.append(index + 1)\n', ""),),
        {"an-escaped-star-echoed", "an-escaped-star-in-a-search-glob"},
    ),
    "any-quoted-star-its-programs": (
        (
            ("            plain = plain and _plain_program(words)\n", ""),
            ("            elif words[0] in _GLOB_PROGRAMS:\n", "            elif True:\n"),
        ),
        _BASH_GLOBS,
    ),
    "any-escaped-star-a-literal": (
        (
            ("            plain = plain and _plain_program(words)\n", ""),
            ("            elif words[0] in _LITERAL_PROGRAMS:\n", "            elif True:\n"),
        ),
        {"an-escaped-star", "an-escaped-star-then-a-status", "an-escaped-star-in-a-find-path"},
    ),
    "an-escaped-star-a-literal-in-any-command": (
        (
            (
                "    if plain and not expands:\n        for at in escaped:\n            chars[at] = _LITERAL_STAR\n",
                "    for at in escaped:\n        chars[at] = _LITERAL_STAR\n    if plain and not expands:\n",
            ),
        ),
        {"an-escaped-star-beside-an-unquoted-parameter"},
    ),
    "a-git-star-crosses-no-slash": (
        (("                    gits.extend(stars[at][0] + stars[at][1])\n", "                    programs.extend(stars[at][0])\n"),),
        {"a-pathspec-in-a-work-tree-moved-onto-the-folder"},
    ),
    "a-git-star-never-moved": (
        (("    git_star = _GIT_STAR_MOVED if moved or _GIT_MOVED.search(text) else _GIT_STAR\n", "    git_star = _GIT_STAR\n"),),
        {"a-pathspec-moved-by-an-assignment", "a-pathspec-moved-by-an-option", "a-pathspec-from-the-repository-folder"},
    ),
    "any-folder-an-option-names-moves-git": (
        (('        if word == "-C":\n            value = ', '        if word == "-C":\n            return None\n            value = '),),
        {name for name in _PROGRAM_GLOBS if "an-option" in name or "two-options" in name},
    ),
    "no-folder-an-option-names-moves-git": (
        (
            (
                "            if real != top and not _in_work_tree(_fold(real), top):\n                return None\n",
                "            return cwd\n",
            ),
        ),
        {name for name in _BASH_GLOBS if name.startswith("a-pathspec-from-a-folder-") or name.endswith("-repository-folder")},
    ),
    "a-git-star-takes-the-repository-folder": (
        (('    if _GIT_STAR_MOVED not in part and name == ".git":\n        return []\n', ""),),
        {"a-pathspec", "a-pathspec-to-restore", "a-pathspec-to-stash", "a-pathspec-to-clean", "an-escaped-pathspec"},
    ),
    "test-runs-no-code": (
        (('     "jq", "basename", "dirname", "date"}\n', '     "jq", "basename", "dirname", "date", "test", "["}\n'),),
        {"a-search-beside-a-test-of-a-subscript", "a-search-beside-a-bracket-test"},
    ),
    "sort-compresses-by-its-whole-name-only": (
        (('_option_by_part(word, "--compress-program", 4)', 'word.startswith("--compress-program")'),),
        {"a-search-into-a-sort-that-compresses"},
    ),
    "git-runs-a-pager-by-its-whole-name-only": (
        (
            ('        return _option_by_part(word, "--open-files-in-pager", 4)\n', '        return word.startswith("--open-files-in-pager")\n'),
            ('    return word.startswith("-") and "O" in word\n', '    return word == "-O"\n'),
        ),
        {"a-search-beside-a-git-grep-pager", "a-search-beside-a-git-grep-cluster"},
    ),
    "unrestricted-counts-for-no-u": (
        (('        unrestricted = shorts.count("u") + rest.count("--unrestricted")\n', '        unrestricted = shorts.count("u")\n'),),
        {"a-search-of-what-is-hidden-by-long-options", "a-search-of-what-is-hidden-by-mixed-options"},
    ),
}


@pytest.mark.parametrize("seed", ["the-guard", *(f"seeded-{seed}" for seed in _STAR_SEEDS)])
def test_a_glob_on_the_closed_list_is_a_programs_own(seed, launch_repository, tmp_path):
    fixture = launch_repository
    _pinned(fixture)
    (fixture.repo / "sample-docs").mkdir()
    (fixture.repo / "sample-link").symlink_to(tmp_path)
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
            command = command.replace("{checkout}", str(fixture.repo))
            decision, reason = _judge(fixture, guard, "Bash", {"command": command})
            if decision != expected or (expected == "deny" and _RULE not in reason):
                wrong.append(f"{name}: {decision} ({reason[:160]})")

    if seed == "the-guard":
        assert wrong == []
    else:
        assert wrong, f"a copy of the guard {seed} should get one of its cases wrong"


def test_a_git_star_reaches_a_state_root_inside_the_work_tree(launch_repository, tmp_path):
    """git reads a pathspec's `*` across `/` and its `**` across folders led by a dot: with the state root inside
    the checkout, `git clean -fx -- '*history.jsonl'` reaches its pin history and is refused, and so is a `**` that
    reaches into the state root's folders (`git add -- '**/*.md'`); a work tree moved onto the home folder reaches a
    state root there. A pathspec is read from the folder `-C` names inside the checkout: from the state root's it
    reaches the history, from another folder it reaches none. A message git globs nothing in is let through; a copy of
    the guard that reads git's `*` as a program's own lets the first through, and one that reads every pathspec from
    the working folder gets a `-C` wrong."""
    fixture = launch_repository
    fixture.env["ULTRACODE_STATE_ROOT"] = str(fixture.repo / "sample-state")
    pinned = _pinned(fixture)
    assert Path(pinned["root"]).is_relative_to(fixture.repo / "sample-state"), pinned["root"]
    guard = _armed_guard(fixture)
    (fixture.repo / "sample-docs").mkdir()
    home_root = os.path.relpath(fixture.repo / "sample-state", fixture.home)
    refused = {
        "a-pathspec-to-clean-the-history": "git clean -fx -- '*history.jsonl'",
        "a-pathspec-to-clean-under-a-moved-work-tree": f'git --work-tree="$HOME" clean -fx -- "$HOME/{home_root}/repos/*pin.json"',
        "a-pathspec-in-glob-magic": "git ls-files ':(glob)**/*.py'",
        "a-pathspec-to-add": "git add -- '**/*.md'",
        "a-pathspec-from-the-state-root's-folder": "git -C sample-state clean -fx -- 'repos/*history.jsonl'",
    }
    let_through = {
        "a-message": "git tag -a -m 'reads *history.jsonl again' sample-tag",
        "a-pathspec-from-another-folder": "git -C sample-docs clean -fx -- '*history.jsonl'",
    }

    wrong = []
    for name, command in refused.items():
        decision, reason = _judge(fixture, guard, "Bash", {"command": command})
        if decision != "deny" or _RULE not in reason:
            wrong.append(f"{name}: {decision} ({reason[:160]})")
    for name, command in let_through.items():
        decision, reason = _judge(fixture, guard, "Bash", {"command": command})
        if decision != "allow":
            wrong.append(f"{name}: {decision} ({reason[:160]})")
    seeded = _seeded_guard(fixture, tmp_path, (("                    gits.extend(stars[at][0] + stars[at][1])\n", "                    programs.extend(stars[at][0])\n"),))
    if _judge(fixture, seeded, "Bash", {"command": refused["a-pathspec-to-clean-the-history"]})[0] != "allow":
        wrong.append("a copy of the guard that reads git's star as a program's own still refuses the history pathspec")
    edit = ("        base = (_git_folder(words, git, cwd) if git is not None else None) or cwd\n", "")
    seeded = _seeded_guard(fixture, tmp_path / "another-copy", (edit,))
    for name, command in {**refused, **let_through}.items():
        expected = "deny" if name in refused else "allow"
        if "another-folder" in name or "state-root's" in name:
            if _judge(fixture, seeded, "Bash", {"command": command})[0] == expected:
                wrong.append(f"a copy of the guard that reads every pathspec from the working folder still gets {name} right")
    assert wrong == []


# The places a `**/x` can stand in a command, each a template whose `{s}` is `rg`, a listed program, a stub that logs
# its argv.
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
    "{s} '**/x'; echo $?",
    "{s} '**/x' | {s} -",
    "{s} '**/x' && {s} **/x",
    "bash -c '{s} **/x'",
    'sh -c "{s} **/x"',
    "echo '{s} **/x' | bash",
    "printf '%s\\n' '{s} **/x' | sh",
    "bash <<'EOF'\n{s} **/x\nEOF",
    "cat <<'EOF' | bash\n{s} **/x\nEOF",
    "( bash ) <<'EOF'\n{s} **/x\nEOF",
    "cat <<'EOF' | ( bash )\n{s} **/x\nEOF",
    "cat <<'EOF' > >(bash)\n{s} **/x\nEOF",
    "echo '{s} **/x' | (exec bash)",
    "echo '{s} **/x' | ( cat | bash )",
    "echo '{s} **/x' | tee >(bash) > /dev/null",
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
    "if true; then echo '{s} **/x'; fi | bash",
    "trap '{s} **/x' EXIT",
    "mapfile -C '{s} **/x' -c 1 <<< a",
    "PS4='$({s} **/x)'; set -x; :",
    "chrt -o 0 bash -c '{s} **/x'",
    "taskset -c 0 sh -c '{s} **/x'",
    "prlimit --nofile=256 bash -c '{s} **/x'",
    "setpriv bash -c '{s} **/x'",
    "env --split-string='bash -c \"{s} **/x\"'",
    "$BASH -c '{s} **/x'",
    "/bin/ba[s]h -c '{s} **/x'",
    "{{bash,}} -c '{s} **/x'",
    "bash -c \"bash -c \\\"bash -c '{s} **/x'\\\"\"",
)


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash is not installed, so there is no bash to hold the reading against")
def test_no_star_bash_globs_reads_as_a_programs(tmp_path):
    """Each command of _STAR_PLACES runs in bash, `globstar` and `dotglob` on in it and in each bash it starts
    (BASH_ENV), in a folder where `**/x` matches `a/x` and `.d/x`, its `{s}` a stub `rg` that logs its argv. Where bash
    hands the command an expansion of a `**/x`, the guard must leave at least one `*` of the command read as one bash
    globs (_star_marks); where it marks a `*` as a program's or a literal, bash must hand on the `**/x` as written. A
    count asserts that the guard reads some `*` as a program's, so the check is not empty."""
    guard = _guard_in_process()
    bash = shutil.which("bash")
    folder = tmp_path / "sample-tree"
    for path in ("a/x", ".d/x"):
        (folder / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / path).write_text("x\n", encoding="utf-8")
    log = tmp_path / "sample-argv.log"
    stub = tmp_path / "bin" / "rg"
    stub.parent.mkdir()
    stub.write_text(f"#!{bash}\nprintf '%s\\n' \"$@\" >> {shlex.quote(str(log))}\n", encoding="utf-8")
    stub.chmod(0o755)
    profile = tmp_path / "sample-profile.sh"
    profile.write_text("shopt -s globstar dotglob\n", encoding="utf-8")
    env = {"PATH": f"{stub.parent}:/usr/bin:/bin", "BASH_ENV": str(profile), "LC_ALL": "C", "HOME": str(tmp_path)}

    wrong = []
    programs = 0
    for template in _STAR_PLACES:
        command = template.format(s="rg")
        log.unlink(missing_ok=True)
        subprocess.run([bash, "--norc", "--noprofile", "-c", command], cwd=folder, env=env, timeout=_TIMEOUT, capture_output=True)
        logged = log.read_text(encoding="utf-8").split("\n") if log.exists() else []
        expanded = bool({"a/x", ".d/x"} & set(logged))
        marked = guard._star_marks(command, str(folder))
        programs += guard._PROGRAM_STAR in marked
        if expanded and "*" not in marked:
            wrong.append(f"bash expands a `**/x` the guard reads as no glob of bash's: {command!r}")
    assert wrong == [] and programs >= 8, (wrong, programs)


# A tree that holds folders led by a dot, and what a `**` crossing none of them reaches there.
_DOT_TREE = ("x.md", "a/x.md", ".d/x.md", "a/.e/x.md")
_UNDOTTED = ["a/x.md", "x.md"]


def test_the_listed_programs_cross_no_folder_led_by_a_dot(tmp_path):
    """The facts the closed list of programs rests on, run on a tree that holds folders led by a dot: the own `**` of
    rg (by default) and of Python's glob.glob and Node's fs.globSync reaches none of them, and that of prettier,
    eslint and markdownlint-cli2, which the list leaves off for it, reaches one, as git's pathspec does (`git clean
    -x`, `git stash -u`, and a `--work-tree` set from another repository), which the guard reads as git's own glob
    (_GIT_STAR). Each program not on this machine is left out, saying so; Python's glob is this process's own."""
    import glob

    import ucg_git

    for name in _DOT_TREE:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("#  sample\n", encoding="utf-8")
        (tmp_path / name).with_suffix(".js").write_text("var sample = 1;\n", encoding="utf-8")
    (tmp_path / "eslint.config.js").write_text('export default [{ rules: { "no-var": "error" } }];\n', encoding="utf-8")
    bins = _SCRIPTS.parents[2] / "node_modules" / ".bin"
    reached: dict[str, list[str]] = {}
    skipped: list[str] = []

    def run(name: str, argv: list[str], pick) -> None:
        if not Path(argv[0]).exists() and shutil.which(argv[0]) is None:
            skipped.append(name)
            return
        done = subprocess.run(argv, cwd=tmp_path, capture_output=True, text=True, timeout=_TIMEOUT)
        reached[name] = sorted({line for line in pick(done.stdout + done.stderr) if line})

    def paths(text: str) -> list[str]:
        return [line.strip().removeprefix(str(tmp_path) + "/").split(":")[0] for line in text.splitlines()]

    run("rg", ["rg", "--files", "-g", "**/*.md"], paths)
    run("node", ["node", "-e", "require('fs').globSync('**/x.md').forEach((p) => console.log(p))"], paths)
    run("prettier", [str(bins / "prettier"), "--list-different", "**/*.md"], paths)
    run("eslint", [str(bins / "eslint"), "**/*.js"], lambda text: [p.replace(".js", ".md") for p in paths(text) if p.endswith(".js")])
    run("markdownlint-cli2", [str(bins / "markdownlint-cli2"), "**/*.md"], lambda text: [p for p in paths(text) if p.endswith(".md")])
    reached["python"] = sorted(glob.glob("**/x.md", root_dir=tmp_path, recursive=True))
    repo = ucg_git.init(tmp_path / "sample-repo")
    (repo / "sample.txt").write_text("sample\n", encoding="utf-8")
    ucg_git.commit(repo, "Sample baseline")
    for name in _DOT_TREE:
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text("#  sample\n", encoding="utf-8")
    removed = ucg_git.git(repo, "clean", "-nx", "--", "**/x.md").splitlines()
    reached["git-clean-x"] = sorted(line.removeprefix("Would remove ") for line in removed)
    ucg_git.git(repo, "stash", "push", "-q", "-u", "--", "**/x.md")
    reached["git-stash-u"] = sorted(name for name in _DOT_TREE if not (repo / name).exists())
    ucg_git.git(repo, "stash", "pop", "-q")
    other = ucg_git.init(tmp_path / "sample-other")
    moved = ucg_git.git(other, f"--work-tree={repo}", "clean", "-nx", "--", f"{repo}/**/x.md").splitlines()
    reached["git-work-tree"] = sorted(line.removeprefix("Would remove ") for line in moved)
    print("left out, not on this machine:", skipped)

    for name in ("rg", "node", "python"):
        if name in reached:
            assert reached[name] == _UNDOTTED, (name, reached[name])
    for name in ("prettier", "eslint", "markdownlint-cli2", "git-clean-x", "git-stash-u", "git-work-tree"):
        if name in reached:
            assert ".d/x.md" in reached[name], (name, reached[name])
