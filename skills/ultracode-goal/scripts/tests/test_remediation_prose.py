#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""The Preflight stage commits its own changes through `remediation_commit.py` alone, with UCG's hooks armed.

- `test_order_and_no_disarm`: for each kind of run, what
  `references/preflight.md` says of the order: the launch call, then the
  remediation commit, then the closing check, all in the remediation pass, so
  before any story start, and the launch call only after a check that launched
  the segment or that waits on no blocker. Where a missing test framework held
  the launch, on a first run and on a re-pin, the scaffold and the check that
  launches come first, and the count of re-runs allows that check. No text of
  the stage takes the hooks out for a commit, empties their key, moves the
  settings file aside or turns them off, and none puts the commit before the
  pass's other writes. Each seeded case changes one of these, and the check of
  that kind of run reports it.
- `test_the_call_is_the_only_commit`: the stage makes the call once, says that
  the hooks stay armed for it, and names no other way to commit. Each seeded
  case puts one back or takes one of these sentences out.
- `test_new_files_are_staged_by_their_path`: what the script leaves out, a file
  git does not track, the stage stages by name where the run wrote it, and the
  log line on the commit, which would leave the tree dirty, waits for the check.
- `test_the_dirty_tree_of_step_5_takes_the_same_call`.
- `test_step_5_writes_no_hook_entry_on_a_pinned_repository`: there the Hooks
  bullet asserts, and puts nothing back.

Every value here is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_PREFLIGHT = Path(__file__).resolve().parents[2] / "references" / "preflight.md"

_KERNEL = "<start path> -I -S -B {skill-root}/scripts/"
_LAUNCH = f"{_KERNEL}run_launch.py --epic <id> --profile <production|light> --mode <attended|headless>"
_COMMIT = f"{_KERNEL}remediation_commit.py"
_STEP_HEAD = "**The remediation commit.**"
_CLOSING_HEAD = "Log each remediation to `.decision-log.md`"

# The steps an order names, and the order of each kind of run.
_SCAFFOLD, _HELD_CHECK, _CLOSING = "the scaffold", "the check that launches", "the closing check"
_RUN_LAUNCH, _REMEDIATION = "`run_launch.py`", "`remediation_commit.py`"
_STEPS = re.compile("|".join(map(re.escape, (_SCAFFOLD, _HELD_CHECK, _CLOSING, _RUN_LAUNCH, _REMEDIATION))))
_AT_ONCE = [_RUN_LAUNCH, _REMEDIATION, _CLOSING]
_HELD = [_SCAFFOLD, _HELD_CHECK, *_AT_ONCE]
_RUNS = {
    "a-first-run-whose-first-check-launches": ("A first run whose check launched the segment", _AT_ONCE),
    "a-first-run-a-missing-framework-held": ("A first run whose launch a missing test framework held", _HELD),
    "a-later-run-on-a-pinned-repository": (
        "A later run on a pinned repository whose check names no blocker the launch waits on",
        _AT_ONCE,
    ),
    "a-re-pin-a-missing-framework-held": ("A re-pin whose launch a missing test framework held", _HELD),
}

# What the branch step says of when the launch call is made, and the closing paragraph of the check beside its count.
_AFTER_A_LAUNCH = (
    "Make it only after a check that exited 0 and either launched the segment (its `launch` holds a `segment`) or ran on "
    "a pinned repository and names no blocker the launch waits on (no `launch`, or one with no `waits_on`)."
)
_SCAFFOLD_FIRST = (
    "Where `waits_on` names a blocker this pass clears (a missing test framework), clear it first, run the check again, "
    "which launches the segment, then make the call."
)
_COUNTED = (
    "The check that launches a held segment, before the branch step, is a run of its own that this count allows beside them."
)
_THEN_THE_CHECK = "After remediating, make the remediation commit, then run the script from step 1 again and read the new `budget`."

# Words that take UCG's hooks out of the settings, or put back what was taken out.
_DISARM = re.compile(r"disarm|un-?arm|put-?back|puts? back|(?:remove|take out) (?:those|the) inner items|runs with neither hook", re.I)
# A disarm in any other words: a sentence that takes away what holds a hook. Each the stage has is reviewed: the commit
# that takes none out, the arming that replaces its own entries, and the operator's way out of a guard that cannot start.
_TAKES_AWAY = re.compile(r"\b(?:remov|delet|tak|strip|drop|clear|cut|eras|disabl|unset|comment|empt|lift)(?:e|es|s|ed|ing|ping|ting|en|y)?\b", re.I)
_HOOK_ENTRY = re.compile(r"\bhooks?(?:'s)? (?:entr|item|command)|\binner items?\b|\bguard item\b|\bboth (?:UCG )?hooks\b", re.I)
_REVIEWED = (
    "So take no hook entry out of `.claude/settings.local.json` for it",
    "it first removes every inner item whose `command` names either script, and then adds this run's",
    "or remove the guard item from `.claude/settings.local.json` by hand as SECURITY.md describes",
)
_STAYS_ARMED = "UCG's hooks stay armed for it"
# A disarm that takes no entry out by name: the key emptied, the settings file moved aside, the hooks turned off.
_OTHER_DISARM = re.compile(
    r"\b(?:empt|blank|clear|reset|set)\w*\b.*\bhooks`? key|\bhooks`? key\b.*(?:\b(?:empt|blank|clear)|\{\})"
    r"|\b(?:mov|renam|put|set)\w*\b.*\bsettings(?:\.local\.json|\s+file)\b.*\b(?:aside|away|elsewhere|out of the way|another name)\b"
    r"|\bhooks?\b.*\b(?:off|disabled?)\b|\b(?:turn|switch)\w*\b.*\boff\b.*\bhooks?\b|disableAllHooks",
    re.I,
)
# A sentence that puts the commit before what else the pass writes, in either order of its words.
_COMMIT_FIRST = re.compile(
    r"\bcommit\b[^,:;]*\b(?:before|ahead of)\b[^,:;]*\b(?:writes\b|other remediations?\b)"
    r"|\bother (?:remediations?|writes?)\b[^,:;]*\bafter\b[^,:;]*(?:\bcommit|remediation_commit\.py)",
    re.I,
)


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _section(text: str, start: str, end: str) -> str:
    at = text.index(start)
    return text[at : text.index(end, at)]


def _remediation(text: str) -> str:
    return _section(text, "## 2. Auto-remediation pass", "\n## 3. ")


def _step(text: str) -> str:
    """The remediation commit's own part of the pass: from its head to the next bold head; empty where it has none."""
    pass_ = _remediation(text)
    if pass_.count(_STEP_HEAD) != 1:
        return ""
    at = pass_.index(_STEP_HEAD)
    return pass_[at : pass_.index("\n**", at)]


def _order_problems(text: str, run: str) -> list[str]:
    """How the order the Preflight stage `text` gives the run `run` differs from the run's own."""
    head, steps = _RUNS[run]
    problems = []
    pass_ = _remediation(text)
    lines = [line.strip() for line in _step(text).splitlines() if line.strip().startswith(f"- {head}:")]
    if len(lines) != 1 or _STEPS.findall(lines[0]) != steps:
        problems.append(f"the order of {run}: {lines}")
    places = [pass_.find(_LAUNCH), pass_.find(_COMMIT), pass_.find(f"\n{_CLOSING_HEAD}")]
    if -1 in places or places != sorted(places):
        problems.append(f"the launch, the commit and the closing check stand at {places}")
    branch = _flat(_section(pass_, "**The branch step: launch the run.**", "\n**"))
    closing = _flat(pass_[pass_.find(f"\n{_CLOSING_HEAD}") :])
    if _AFTER_A_LAUNCH not in branch:
        problems.append("the launch call is made after any check")
    if _THEN_THE_CHECK not in closing:
        problems.append("the commit is not made before the closing check")
    if _HELD_CHECK in steps:
        problems += [f"missing: {rule}" for rule, where in ((_SCAFFOLD_FIRST, branch), (_COUNTED, closing)) if rule not in where]
    problems += [f"the commit first: {sentence}" for sentence in _sentences(text) if _COMMIT_FIRST.search(sentence)]
    return problems + [f"a disarm: {found}" for found in [*_DISARM.findall(text), *_taken_away(text)]]


def _sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.:;])\s+|\n", text)


def _taken_away(text: str) -> list[str]:
    """Each sentence of `text` that takes a hook entry away, the reviewed ones apart, or all of them at once."""
    sentences = _sentences(text)
    found = [sentence for sentence in sentences if _TAKES_AWAY.search(sentence) and _HOOK_ENTRY.search(sentence)]
    found = [sentence for sentence in found if not any(reviewed in sentence for reviewed in _REVIEWED)]
    return found + [sentence for sentence in sentences if sentence not in found and _OTHER_DISARM.search(sentence)]


_LATER = "a-later-run-on-a-pinned-repository"
_FIRST_HELD = "a-first-run-a-missing-framework-held"
_REPIN_HELD = "a-re-pin-a-missing-framework-held"
_FIRST = "a-first-run-whose-first-check-launches"
_SEEDED_ORDER = {
    "seeded-commit-before-the-launch": (
        _FIRST,
        f"{_RUNS[_FIRST][0]}: `run_launch.py`, then `remediation_commit.py`",
        f"{_RUNS[_FIRST][0]}: `remediation_commit.py`, then `run_launch.py`",
    ),
    "seeded-later-run-with-no-launch": (_LATER, f"{_RUNS[_LATER][0]}: `run_launch.py`, then", f"{_RUNS[_LATER][0]}:"),
    "seeded-launch-before-the-scaffold": (
        _FIRST_HELD,
        f"{_RUNS[_FIRST_HELD][0]}: the scaffold, then the check that launches, then `run_launch.py`",
        f"{_RUNS[_FIRST_HELD][0]}: `run_launch.py`, then the scaffold, then the check that launches",
    ),
    "seeded-re-pin-with-no-check-that-launches": (
        _REPIN_HELD,
        f"{_RUNS[_REPIN_HELD][0]}: the scaffold, then the check that launches",
        f"{_RUNS[_REPIN_HELD][0]}: the scaffold",
    ),
    "seeded-re-pin-left-out": (_REPIN_HELD, f"- {_RUNS[_REPIN_HELD][0]}:", "- Any other run:"),
    "seeded-uncounted-check": (_FIRST_HELD, _COUNTED, ""),
    "seeded-call-after-any-check": (_LATER, " (no `launch`, or one with no `waits_on`)", ""),
    "seeded-commit-after-the-closing-check": (
        _FIRST,
        _THEN_THE_CHECK,
        "After remediating, run the script from step 1 again and read the new `budget`, then make the remediation commit.",
    ),
    "seeded-call-in-step-5": (_FIRST, f"```\n{_COMMIT}\n```", ""),
    "seeded-disarm": (_FIRST, f"{_STAYS_ARMED}", "Disarm UCG's hooks for it"),
    "seeded-hook-entries-deleted": (_FIRST, "\n**Ordering.**", "\nDelete UCG's two hook entries before it.\n\n**Ordering.**"),
    "seeded-hook-items-taken-out": (_LATER, "\n**Ordering.**", "\nTake both UCG hook items out first.\n\n**Ordering.**"),
    "seeded-hooks-key-emptied": (_FIRST, "\n**Ordering.**", "\nEmpty the `hooks` key of the settings first.\n\n**Ordering.**"),
    "seeded-hooks-key-set-to-nothing": (_LATER, "\n**Ordering.**", "\nWrite the `hooks` key as `{}` first.\n\n**Ordering.**"),
    "seeded-settings-file-moved-aside": (
        _FIRST,
        "\n**Ordering.**",
        "\nMove `.claude/settings.local.json` aside first.\n\n**Ordering.**",
    ),
    "seeded-hooks-turned-off": (_LATER, "\n**Ordering.**", "\nTurn UCG's hooks off for it.\n\n**Ordering.**"),
    "seeded-commit-before-the-other-writes": (
        _FIRST,
        "\n**Ordering.**",
        "\nMake the commit before the pass's other writes.\n\n**Ordering.**",
    ),
    "seeded-other-remediations-after-the-commit": (
        _LATER,
        "Every other remediation comes before `remediation_commit.py`",
        "Every other remediation comes after `remediation_commit.py`",
    ),
    "seeded-put-back": (_LATER, "\n### Launch briefing", "\nPut back each entry step 2 took out.\n\n### Launch briefing"),
}


@pytest.mark.parametrize("case", [*_RUNS, *_SEEDED_ORDER])
def test_order_and_no_disarm(case):
    text = _PREFLIGHT.read_text(encoding="utf-8")
    if case in _SEEDED_ORDER:
        run, old, new = _SEEDED_ORDER[case]
        assert text.count(old) == 1, f"preflight.md no longer holds {old!r} once"
        assert len(_order_problems(text.replace(old, new), run)) == 1
        return
    assert _order_problems(text, case) == []


# ---------------------------------------------------------------------------
# The one commit, and how it is made
# ---------------------------------------------------------------------------

_LETS_THROUGH = (
    "the guard lets a kernel script's call through, and refuses the same commit in words of your own while no story is "
    "current"
)
_NO_OTHER_WAY = (
    "take no hook entry out of `.claude/settings.local.json` for it, write no tests-ran marker, and hand the operator no "
    "commit in its place"
)
_BEFORE_A_START = "It is the one commit a run makes before its first story starts."
# A git commit the stage would have the session make, the probe of step 5 and the words on the guard's rules apart.
_BY_HAND = re.compile(r"(?:make|run|with|call) `g[i]t commit(?! --dry-run)[^`]*`|stages the named remediation paths")


def _commit_problems(text: str) -> list[str]:
    """Each way the Preflight stage `text` makes its commit by anything but one call of the script, the hooks armed."""
    step = _flat(_step(text))
    problems = [] if text.count(_COMMIT) == 1 and _COMMIT in step else ["the call does not stand once, in its own step"]
    problems += [f"missing: {rule}" for rule in (_BEFORE_A_START, _STAYS_ARMED, _LETS_THROUGH, _NO_OTHER_WAY) if rule not in step]
    return problems + [f"another commit: {found}" for found in _BY_HAND.findall(_flat(text))]


_SEEDED_COMMIT = {
    "seeded-second-call": ("## Progression\n", f"```\n{_COMMIT}\n```\n\n## Progression\n"),
    "seeded-commit-at-any-time": (_BEFORE_A_START, "It is a commit a run makes at any time, after a story start too."),
    "seeded-hooks-not-named": (_STAYS_ARMED, "It is made then"),
    "seeded-marker": ("write no tests-ran marker", "write a tests-ran marker first"),
    "seeded-commit-by-hand": (_NO_OTHER_WAY, f"{_NO_OTHER_WAY}; or make `git commit -a`"),
    "seeded-terminal-command": (
        "**Ordering.**",
        "Hand the operator one command that stages the named remediation paths.\n\n**Ordering.**",
    ),
}


@pytest.mark.parametrize("case", ["the-stage-as-it-is", *_SEEDED_COMMIT])
def test_the_call_is_the_only_commit(case):
    text = _PREFLIGHT.read_text(encoding="utf-8")
    if case in _SEEDED_COMMIT:
        old, new = _SEEDED_COMMIT[case]
        assert text.count(old) == 1, f"preflight.md no longer holds {old!r} once"
        assert len(_commit_problems(text.replace(old, new))) == 1
        return
    assert _commit_problems(text) == []


def test_new_files_are_staged_by_their_path():
    step = _flat(_step(_PREFLIGHT.read_text(encoding="utf-8")))
    assert "The script adds no file git does not track" in step
    assert "stage each new file this run wrote, by its path (`git add -- <path>`), one git ignores apart" in step
    assert "A file this run did not write stays as it is" in step
    assert "after the closing check where git does not ignore the run folder" in step
    assert not re.search(r"`g[i]t add (?:-A|--all|\.|-u)", step)


def test_the_dirty_tree_of_step_5_takes_the_same_call():
    text = _PREFLIGHT.read_text(encoding="utf-8")
    bullet = next(line for line in text.splitlines() if line.startswith("- **Epic branch.**"))
    assert (
        "If the tree is dirty (`git_clean: false`), resolve it on this branch, before the hooks below, with step 2's "
        "remediation commit, made once more" in bullet
    )


def test_step_5_writes_no_hook_entry_on_a_pinned_repository():
    text = _PREFLIGHT.read_text(encoding="utf-8")
    hooks = _section(text, "- **Hooks.**", "\n- **Allowlist.**")
    pinned = [line.strip() for line in hooks.splitlines() if line.strip().startswith("**On a repository a 9.0.0 launch has pinned,**")]
    assert len(pinned) == 1
    assert "this bullet writes no hook entry" in pinned[0] and "asserts instead" in pinned[0]
    assert "word for word" not in hooks
