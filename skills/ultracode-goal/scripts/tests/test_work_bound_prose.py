#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Prose contract for what an Epic run in several bounded invocations counts (issues #323 and #335).

`--max-stories N` ends an invocation after N stories reached a Stage-5 verdict.
The text did not say that a `reloop` is a verdict that ends nothing, so an
invocation could count one, stop, and leave the story between its gate and its
re-gate. And each invocation filled the run-status heartbeat from its own
in-scope stories, so the position `/ucg-status` shows went back and the total
shrank from one invocation to the next, and the stories an earlier one had
driven went from the list.

- `test_what_a_work_bounded_epic_counts`: `the-work-bound-clause` reads the
  clause of the section on `--max-stories N` and, with it taken out, the
  section as it stood before; `the-heartbeat-sentence` reads the sentence after
  the heartbeat's block, and the block as it stood before. Each seeded case is
  the live text with one clause turned round or one other word of the section or
  the block changed, which the same reading must report.

Stated limit: this is a presence proof over prose. It shows that the rule is in
the file, not that a conductor obeys it.

Stdlib + pytest only.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

_EXECUTE = Path(__file__).resolve().parents[2] / "references" / "execute.md"
_BOUND_HEAD = "### The per-invocation work bound (`--max-stories N`)"
_BOUND_OPENING = "count the stories this **invocation** has taken all the way to a Stage-5 verdict"
_TERMINAL = "only a story's terminal verdict, `advance`, `defer` or `escalate`, counts toward N"
_RELOOP = "a `reloop` runs to its re-gate inside the same invocation before the bound is checked"
_CLAUSE = f" ({_TERMINAL}, and {_RELOOP})"
# The section as it stood before the clause: the sha256 of its text.
_BOUND_SECTION = "4ac3f4b6962133c4f94fbc4b40f86278666144da73619ca1f3dfc7f3ff106b0e"

_HEARTBEAT_HEAD = "## Run-status heartbeat"
_NEXT_PARAGRAPH = "`last_reasons` and `budget_used` are machine-derived, not narrated."
# The section's block of keys and value texts, as it stood before the sentence: the sha256 of its text.
_BLOCK = "d384b8687749025924db8ad1c3ca8a8fee1252c8f29f00c7f9b7366a3be329d2"
_NAMES = "`<in-scope story count>` for `total`, and the position for `index`, "
_COUNTS = "count the Epic's story rows in sprint order, not this invocation's in-scope stories, the same in every invocation of a work-bounded Epic"
_ONE_ENTRY = "`stories` holds at most one entry per story id"
_OWN = "this invocation's are the one entry per in-scope story that the next paragraph gives it"
_KEPT = "an entry for another of the Epic's stories that the heartbeat it found already held stays until this invocation reaches that story"
_REPLACED = "whose new entry then takes the earlier one's place, in the same position"
_SPLIT = (
    "save an earlier invocation's entry for a story whose split is recorded, which this invocation's first heartbeat "
    "write drops"
)


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _section(text: str, head: str) -> str:
    start = text.index(head)
    ends = [text.find(mark, start + len(head)) for mark in ("\n## ", "\n### ")]
    return text[start : min((end for end in ends if end != -1), default=len(text))]


def _bound_problems(text: str) -> list[str]:
    """What the section on the work bound fails to say, and whether the rest of it reads as it did."""
    section = _section(text, _BOUND_HEAD)
    first = section.split("\n\n")[1]
    problems = [f"not said: {words}" for words in (_TERMINAL, _RELOOP) if words not in first]
    if _BOUND_OPENING + _CLAUSE + "," not in first:
        problems.append("the clause does not stand where the verdict is counted")
    if _digest(section.replace(_CLAUSE, "", 1)) != _BOUND_SECTION:
        problems.append("another sentence of the section changed")
    return problems


def _heartbeat_problems(text: str) -> list[str]:
    """What the sentence after the heartbeat's block fails to say, and whether the block reads as it did."""
    section = _section(text, _HEARTBEAT_HEAD)
    opening = section.index("```json\n")
    end = section.index("\n```\n", opening) + len("\n```\n")
    between, found, _ = section[end:].partition(_NEXT_PARAGRAPH)
    said = " ".join(between.split())
    problems = [f"not said: {words}" for words in (_NAMES + _COUNTS, _ONE_ENTRY, _OWN, _KEPT, _REPLACED, _SPLIT) if words not in said]
    if not found or said.count(". ") or not said.endswith("."):
        problems.append("it is no one sentence between the block and the paragraph after it")
    if _digest(section[opening:end]) != _BLOCK:
        problems.append("a value text of the block changed")
    return problems


# Each seeded text: the words it changes of the live one, what it puts there, the reading it fails and the problem.
_SEEDED = {
    "seeded-a-reloop-counted": (_TERMINAL, "any verdict a story's gate gives counts toward N", _bound_problems, _TERMINAL),
    "seeded-the-bound-checked-at-a-reloop": (_RELOOP, "a `reloop` is the next invocation's", _bound_problems, _RELOOP),
    "seeded-another-sentence-of-the-bound-changed": (
        "**It bounds work, not scope.**",
        "**It bounds scope.**",
        _bound_problems,
        "another sentence",
    ),
    "seeded-the-position-counts-this-invocations-stories": (
        _COUNTS,
        "count this invocation's in-scope stories",
        _heartbeat_problems,
        _COUNTS,
    ),
    "seeded-a-re-entered-storys-earlier-entry-kept-beside-its-new-one": (
        f"{_REPLACED}",
        "whose new entry then follows the earlier one, which stays",
        _heartbeat_problems,
        _REPLACED,
    ),
    "seeded-a-split-storys-entry-kept": (
        _SPLIT,
        "an earlier invocation's entry for a story whose split is recorded included",
        _heartbeat_problems,
        _SPLIT,
    ),
    "seeded-an-earlier-invocations-entries-dropped": (
        _KEPT,
        "an entry for another of the Epic's stories is dropped",
        _heartbeat_problems,
        _KEPT,
    ),
    "seeded-a-value-text-of-the-block-changed": (
        '"total": <in-scope story count>',
        '"total": <the Epic\'s story count>',
        _heartbeat_problems,
        "a value text",
    ),
}
_LIVE = {"the-work-bound-clause": _bound_problems, "the-heartbeat-sentence": _heartbeat_problems}


@pytest.mark.parametrize("case", [*_LIVE, *_SEEDED])
def test_what_a_work_bounded_epic_counts(case):
    live = _EXECUTE.read_text(encoding="utf-8")
    if case in _LIVE:
        assert _LIVE[case](live) == []
        return
    words, put, read, problem = _SEEDED[case]
    assert live.count(words) == 1, words
    found = read(live.replace(words, put, 1))
    assert read(live) == [] and any(problem in line for line in found), found
