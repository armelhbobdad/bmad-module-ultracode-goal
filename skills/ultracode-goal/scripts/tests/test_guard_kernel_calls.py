#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for how UCG's guard finds a script's name in a command, and for what it names and leaves where it refuses.

On a repository a segment launch pinned, the guard lets a kernel script run in
the kernel start form alone, and no script under `scripts/hooks/` at all. The
slots it writes, and the words it names in the refusal of a kernel call, have
their tests in `test_guard_handoff.py`; these are the cases beside them.

- `test_a_name_split_over_two_lines`: a script's name with a backslash and a
  line break in it, which bash takes out, is found as if it stood on one line:
  a kernel script's before a pipe, under `uv run` and in text a shell is handed
  in single quotes, and a hook script's. An apostrophe in a comment above the
  command, which bash reads past, hides neither. A kernel call in the kernel start form
  with its name split so, and nothing else in the command, is let through with
  its slot, and so is a command that only writes such a name to a file.
- `test_hook_script_refusal_names_the_expansion`: where a glob matches a hook
  script's name, the refusal for hook scripts comes first, and it names each
  word of a kernel call that holds an expansion, with the way out; a command
  that holds no kernel call gets no such sentence.
- `test_expansion_of_a_kernel_call`: the refusal of a kernel call names a bare
  `~` for a script other than preflight, and a word right after the script's
  path; a bare `]` or `}`, which no shell expands, is refused and not named.
- `test_refusal_names_the_seconds_left`: of a slot part-way through its time,
  the refusal names the seconds left of it.
- `test_call_a_later_rule_refuses_leaves_no_slot`: a kernel call in the kernel
  start form whose argument holds a commit command is refused by the rule on
  protected branches, after the rule on kernel calls let it through, and leaves
  no slot.

The guard runs as Claude Code starts it, in the kernel start form, with its
hook input on stdin. Every launch runs on the shared launch fixture,
`launch_repository` in `conftest.py`. Every name and value is invented.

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

_SCRIPTS = Path(__file__).resolve().parents[1]
_GUARD = _SCRIPTS / "hooks" / "guard_pretooluse.py"
_PREFLIGHT = "preflight_check.py"
_KERNEL_FORM, _HOOK_SCRIPT, _HANDOFF = "G-kernel-form-02", "G-kernel-form-03", "G-kernel-form-04"
_TIMEOUT = 180
_UTC = "%Y-%m-%dT%H:%M:%SZ"
# A backslash and a line break, which bash takes out before it splits words.
_SPLIT = "\\\n"


def _stand_in():
    if str(_SCRIPTS / "tests") not in sys.path:
        sys.path.insert(0, str(_SCRIPTS / "tests"))
    import stand_in_claude

    return stand_in_claude


class _Armed:
    """A repository a launch pinned, and UCG's guard as Claude Code starts it there, under this very process."""

    def __init__(self, fixture):
        done = fixture.run()
        assert done.returncode == 0, done.stderr
        self.repo = fixture.repo
        self.env = dict(fixture.env, CLAUDE_PID=str(os.getpid()))
        self.start = json.loads(done.stdout)["launch"]["interpreter"]["start_path"]
        self.folder = _stand_in().slots_folder(fixture.repo)
        self.form = shlex.join([self.start, "-I", "-S", "-B"])

    def call(self, script: str = _PREFLIGHT) -> str:
        """The call of a top-level kernel script in the kernel start form, with no argument."""
        return f"{self.form} {shlex.quote(str(_SCRIPTS / script))}"

    def guard(self, command: str) -> tuple[int, str]:
        """The guard's exit code on a Bash call of `command`, and the reason of its deny, empty for none."""
        done = subprocess.run(
            [self.start, "-I", "-S", "-B", str(_GUARD), os.path.realpath(self.repo / ".git")],
            cwd=self.repo,
            env=self.env,
            input=json.dumps(_stand_in().hook_input(command, self.repo)),
            capture_output=True,
            text=True,
            timeout=_TIMEOUT,
        )
        if not done.stdout.strip():
            return done.returncode, ""
        output = json.loads(done.stdout)["hookSpecificOutput"]
        assert output["permissionDecision"] == "deny", output
        return done.returncode, output["permissionDecisionReason"]

    def slots(self) -> dict[str, dict]:
        return _stand_in().slots(self.folder)


@pytest.fixture
def armed(launch_repository):
    return _Armed(launch_repository)


def _rules(reason: str) -> list[str]:
    """The rule ids a deny names, in order."""
    return re.findall(r"(?<![\w-])G-[a-z]+(?:-[a-z]+)*-[0-9]{2}(?![\w-])", reason)


def _named(reason: str) -> list[str]:
    """The words a deny names as holding an expansion, which it names with the way out; none where it names none."""
    found = re.findall(r"holds an expansion in the words? (.*?)\. The shell may put other text in place of one", reason, re.S)
    assert len(found) <= 1 and reason.count("The way out of an expansion: write the command's words out in full") == len(found)
    return re.findall(r"`([^`]*)`", found[0]) if found else []


# ---------------------------------------------------------------------------
# A script's name split over two lines
# ---------------------------------------------------------------------------

_NAME = f"preflight_{_SPLIT}check.py"
# Each command, and the rule that refuses it; None for one that is let through.
_SPLIT_NAMES = {
    "before-a-pipe": (lambda armed: f"{armed.form} {_SCRIPTS}/{_NAME} --sample | cat", _KERNEL_FORM),
    "under-uv-run": (lambda armed: f"uv run {_SCRIPTS}/{_NAME} --sample", _KERNEL_FORM),
    "in-text-a-shell-is-handed": (lambda armed: f"bash -c 'python3 {_SCRIPTS}/{_NAME} --sample'", _KERNEL_FORM),
    "a-hook-script": (lambda armed: f"python3 {_SCRIPTS}/hooks/guard_{_SPLIT}pretooluse.py", _HOOK_SCRIPT),
    "under-a-comment-with-an-apostrophe": (
        lambda armed: f"# don't stop\npython3 {_SCRIPTS}/{_NAME} --sample | cat",
        _KERNEL_FORM,
    ),
    "a-hook-script-under-such-a-comment": (
        lambda armed: f"# don't stop\npython3 {_SCRIPTS}/hooks/guard_{_SPLIT}pretooluse.py",
        _HOOK_SCRIPT,
    ),
    "the-kernel-call-alone": (lambda armed: f"{armed.form} {_SCRIPTS}/{_NAME} --sample", None),
    "in-text-a-file-gets": (
        lambda armed: f"cat > sample-notes.txt << 'EOF'\nuv run {_SCRIPTS}/{_NAME} --sample\nEOF",
        None,
    ),
}


@pytest.mark.parametrize("case", list(_SPLIT_NAMES))
def test_a_name_split_over_two_lines(case, armed):
    written, rule = _SPLIT_NAMES[case]
    command = written(armed)
    assert _SPLIT in command and shlex.quote(str(_SCRIPTS)) == str(_SCRIPTS)
    code, reason = armed.guard(command)
    assert (code, _rules(reason)) == ((2, [rule]) if rule else (0, [])), reason
    if rule:
        assert ("guard_pretooluse.py" if rule == _HOOK_SCRIPT else _PREFLIGHT) in reason
    assert len(armed.slots()) == (case == "the-kernel-call-alone")


# ---------------------------------------------------------------------------
# The words a refusal names
# ---------------------------------------------------------------------------

# Each command, given a kernel call, and the words its refusal names.
_HOOK_SCRIPT_REFUSALS = {
    "a-bare-star-in-a-kernel-call": (lambda call: f"{call} --run-id *", ["*"]),
    "a-glob-of-another-command-ahead-of-a-kernel-call": (lambda call: f"ls *.py; {call} --run-id $SAMPLE", ["$SAMPLE"]),
    "no-kernel-call": (lambda call: f'python3 {_SCRIPTS}/hooks/guard_pretooluse.py "$SAMPLE"', []),
}


@pytest.mark.parametrize("case", list(_HOOK_SCRIPT_REFUSALS))
def test_hook_script_refusal_names_the_expansion(case, armed):
    written, words = _HOOK_SCRIPT_REFUSALS[case]
    code, reason = armed.guard(written(armed.call()))
    assert (code, _rules(reason), _named(reason)) == (2, [_HOOK_SCRIPT], words), reason


# Each kernel call: its script, what stands after the script's path, and the words its refusal names.
_KERNEL_CALLS = {
    "a-bare-tilde-for-another-script": ("gate_eval.py", "--sample ~", ["~"]),
    "right-after-the-script-path": (_PREFLIGHT, '"$SAMPLE" --story sample', ['"$SAMPLE"']),
    "a-bare-closing-bracket": (_PREFLIGHT, "--run-id sample]", []),
    "a-bare-closing-brace": (_PREFLIGHT, "--run-id sample}", []),
}


@pytest.mark.parametrize("case", list(_KERNEL_CALLS))
def test_expansion_of_a_kernel_call(case, armed):
    script, rest, words = _KERNEL_CALLS[case]
    code, reason = armed.guard(f"{armed.call(script)} {rest}")
    assert (code, _rules(reason), _named(reason)) == (2, [_KERNEL_FORM], words), reason
    assert f"`{armed.call(script)}`" in reason


# ---------------------------------------------------------------------------
# The slot of a call the guard refuses
# ---------------------------------------------------------------------------


def test_refusal_names_the_seconds_left(armed):
    command = f"{armed.call()} --sample"
    assert armed.guard(command) == (0, "")
    [(name, slot)] = armed.slots().items()
    written = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(seconds=50)
    # The slot is an earlier call's, which has a tool call id of its own.
    earlier = dict(slot, written_at=written.strftime(_UTC), tool_use_id="earlier-tool-use")
    (armed.folder / name).write_text(json.dumps(earlier), encoding="utf-8")
    before = datetime.now(timezone.utc)
    code, reason = armed.guard(command)
    after = datetime.now(timezone.utc)
    assert (code, _rules(reason)) == (2, [_HANDOFF]), reason
    [left] = re.findall(r"in about (\d+) seconds", reason)
    latest, earliest = (_stand_in().FRESH_SECONDS - (now - written).total_seconds() for now in (before, after))
    # Whole seconds, the one that has begun counted.
    assert int(earliest) + 1 <= int(left) <= int(latest) + 1, reason


def test_call_a_later_rule_refuses_leaves_no_slot(armed):
    _stand_in()
    import ucg_git

    ucg_git.git(armed.repo, "switch", "-q", "-C", "main")
    call = armed.call("remediation_commit.py")
    # The guard reads the text of the argument as a command that commits.
    code, reason = armed.guard(f"{call} --message 'chore(sample): tidy; git commit'")
    assert (code, _rules(reason)) == (2, []), reason
    assert reason.startswith("Protected-branch guard: refusing `git commit` on 'main'."), reason
    assert armed.slots() == {}
    # The same call with a message that holds no such text gets its slot.
    assert armed.guard(f"{call} --message 'chore(sample): tidy'") == (0, "")
    assert len(armed.slots()) == 1
