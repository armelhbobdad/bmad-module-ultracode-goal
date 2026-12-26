#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Prose contract for the reasons of a story start's check that are the operator's to fix.

The re-assertion sweep of `references/execute.md` sends a reason that is the
operator's down one route: the story about to be driven is escalated, and no
other reason is fixed before that.

- `test_execute_names_the_operators_reasons`: the sweep's paragraph counts the
  reasons on the pin, the hook silencers, a session's mods, the branch tips, the
  tip record, the run record and the code host among the operator's, sends each
  down the route it gives the story skills and the Claude Code version, and a
  code-host reason only once the same call, made again, gives it again.
- `test_a_text_that_says_less_is_reported`: the same reading of a text that
  leaves out one of them, or says it in another place, reports it.
- `test_step_5_amends_only_a_commit_since_the_start`: a red after the commit is
  mended by an amend only where the story's latest start did not find that commit
  made, since the next start would find the branch at a rewritten one. The same
  reading of a text that says less of it reports it.

Stated limit: this is a presence proof over prose. It shows that the
instruction is in the file, not that a conductor obeys it.

Stdlib + pytest only.
"""

from __future__ import annotations

from pathlib import Path

import pytest

_EXECUTE = Path(__file__).resolve().parents[2] / "references" / "execute.md"
_SWEEP = "**The re-assertion sweep is one script call, not a tool action per fact.**"
_SOME = "Some reasons are the operator's to fix, never a resume's. One is a skills failure"
_ROUTE = "take the sub-skill halt catch-all's route (below) for the story about to be driven"
_LAST = "The resume after the operator's fix meets the others again and fixes them then."
_KINDS = ("pin", "silencer", "session-mod", "tip", "tip-record", "run-record", "code-host")


def _named(kinds) -> str:
    """The words that count a reason of each of `kinds` among the operator's."""
    return f"A {', '.join(kinds[:-1])} or {kinds[-1]} reason is the operator's too, with the way out it names: "


_NAMED = _named(_KINDS)
_SAME_ROUTE = "take this same route for it, "
_ONCE_MORE = "a code-host reason only after the same call made once more gives it again."


def _problems(text: str) -> list[str]:
    """What the sweep's paragraph of `text` fails to say of the operator's reasons."""
    paragraph = text[text.index(_SWEEP) :].partition("\n\n")[0]
    said = {
        "the operator's reasons are not two alone": _SOME,
        "the route the others take": _ROUTE,
        "each kind of reason is the operator's": _NAMED,
        "the same route": f"{_NAMED}{_SAME_ROUTE}",
        "a code-host reason after one more call": f"{_SAME_ROUTE}{_ONCE_MORE}",
        "after the route it names": f"{_LAST} {_NAMED}",
    }
    problems = [f"not said: {name}" for name, words in said.items() if paragraph.count(words) != 1]
    if "Two reasons are the operator's to fix" in paragraph:
        problems.append("two reasons alone are the operator's")
    return problems


def test_execute_names_the_operators_reasons():
    assert _problems(_EXECUTE.read_text(encoding="utf-8")) == []


def _with(old: str, new: str):
    return lambda text: text.replace(old, new, 1)


# Each text that says less: what it changes of the live one, and the first problem it must raise.
_LESS = {
    "two-reasons-alone": (_with("Some reasons are the operator's", "Two reasons are the operator's"), "not said: the operator's reasons are not two alone"),
    **{
        f"no-{kind}-reason": (_with(_NAMED, _named([each for each in _KINDS if each != kind])), "not said: each kind of reason is the operator's")
        for kind in _KINDS
    },
    "another-route": (_with(_SAME_ROUTE, "fix it in place, "), "not said: the same route"),
    "a-code-host-reason-taken-at-once": (_with(_ONCE_MORE, "a code-host reason included."), "not said: a code-host reason after one more call"),
    "before-the-route": (
        lambda text: text.replace(f" {_NAMED}{_SAME_ROUTE}{_ONCE_MORE}", "", 1).replace(_SOME, f"{_NAMED}{_SAME_ROUTE}{_ONCE_MORE} {_SOME}", 1),
        "not said: after the route it names",
    ),
}


@pytest.mark.parametrize("case", list(_LESS))
def test_a_text_that_says_less_is_reported(case):
    change, problem = _LESS[case]
    live = _EXECUTE.read_text(encoding="utf-8")
    less = change(live)
    assert less != live and _problems(live) == [] and _problems(less)[0] == problem


_STEP_5 = "\n5. **Re-verify on the committed HEAD.**"
_RED = (
    "A red means the story is **not** done: remediate, write a fresh `.tests-ran-<story_id>` marker, and re-commit (amend or a "
    "follow-up within the story boundary) until the committed HEAD is green, and only then advance."
)
_AMEND = "Amend only a commit made since this story's latest start;"
_FOLLOW_UP = "where that start found the commit already made (the third and fourth cases), re-commit as a follow-up."
_NEXT = "**That fresh marker carries the same `baseline=<sha>` line as step 2's**"
# The two cases it counts by their place in the text, each by the words its paragraph opens with.
_CASES = ("\n**A third case: a story already committed, green and un-gated.**", "\n**A fourth case: a closed `operator-evidence-owed` story owes a re-gate")


def _amend_problems(text: str) -> list[str]:
    """What step 5 of `text` fails to say of the commit a red after it may be mended in."""
    start = text.index(_STEP_5)
    step = text[start : text.index("\n\n", start)]
    said = {
        "which commit may be amended": f" {_AMEND} ",
        "a follow-up where the start found the commit": f"; {_FOLLOW_UP} ",
        "right after what a red means": f" {_RED} {_AMEND} {_FOLLOW_UP} {_NEXT}",
    }
    problems = [f"not said: {name}" for name, words in said.items() if step.count(words) != 1]
    return problems + [f"no such case: {words.strip()}" for words in _CASES if text[:start].count(words) != 1]


# Each text that says less of it: what it changes of the live one, and the first problem it must raise.
_LESS_OF_AN_AMEND = {
    "seeded-no-such-sentence": (_with(f" {_AMEND} {_FOLLOW_UP}", ""), "not said: which commit may be amended"),
    "seeded-any-commit-amended": (_with(_AMEND, "Amend the story's commit;"), "not said: which commit may be amended"),
    "seeded-no-word-of-a-follow-up": (_with(f"since this story's latest start; {_FOLLOW_UP}", "since this story's latest start;"), "not said: a follow-up where the start found the commit"),
    "seeded-in-another-place": (
        lambda text: text.replace(f" {_AMEND} {_FOLLOW_UP}", "", 1).replace(_RED, f"{_AMEND} {_FOLLOW_UP} {_RED}", 1),
        "not said: right after what a red means",
    ),
    "seeded-in-another-step": (
        lambda text: text.replace(f" {_AMEND} {_FOLLOW_UP}", "", 1).replace(_STEP_5, f"\n{_AMEND} {_FOLLOW_UP}\n{_STEP_5}", 1),
        "not said: which commit may be amended",
    ),
    "seeded-a-case-that-is-not-there": (_with("**A fourth case: a closed", "**Another case: a closed"), f"no such case: {_CASES[1].strip()}"),
}


@pytest.mark.parametrize("case", ["the-shipped-text", *_LESS_OF_AN_AMEND])
def test_step_5_amends_only_a_commit_since_the_start(case):
    live = _EXECUTE.read_text(encoding="utf-8")
    assert _amend_problems(live) == []
    if case in _LESS_OF_AN_AMEND:
        change, problem = _LESS_OF_AN_AMEND[case]
        less = change(live)
        assert less != live and _amend_problems(less)[0] == problem
