"""Prose contract: the gate decides a story, and its turn count decides nothing.

The Stop hook writes a marker, `.escalation-<story_id>.md`, once a story's count
reaches `max_turns_per_story`. Execute first promoted that marker to a
`budget-overrun` escalation as soon as the story's drive ended, then only when
the gate escalated the story on its count. No step does either now: the marker
records a count, and no route of the gate, of a resume or of the report reads
it.

Each predicate is checked against the live text and, as its anti-vacuous twin,
against a single-clause mutant or the rule it replaced, put back.
Stdlib + pytest only.
"""

import re
from pathlib import Path

import pytest

_REFS = Path(__file__).resolve().parents[2] / "references"


def _read(name: str) -> str:
    return (_REFS / name).read_text(encoding="utf-8")


# --- the marker records a count ----------------------------------------------

_MARKER_HEAD = "**The turn marker is a record, and nothing promotes it.**"
_MARKER_CLAUSES = (
    _MARKER_HEAD,
    "`{workflow.implementation_artifacts}/.escalation-<story_id>.md`",
    "An earlier release's `budget_stop.py` Stop hook wrote",
    "This release's hook writes none.",
    "Despite its name it is no escalation",
    "starts no process and stops nothing",
    "Write no typed sidecar from it, escalate no story for it,",
    "and drive, re-loop and gate the story as if it were not there.",
)
_PROMOTION = re.compile(r"\bpromot(?:e|es|ed|ing|ion)\b[^.]*\bmarker\b|\bmarker\b[^.]*\bpromot(?:e|es|ed|ing|ion)\b", re.I)


def _marker_decides_nothing(execute: str) -> bool:
    """One paragraph states it, and no other sentence of the file has a marker promoted."""
    start = execute.find(_MARKER_HEAD)
    if start < 0:
        return False
    paragraph = execute[start : execute.index("\n\n", start)]
    return all(clause in paragraph for clause in _MARKER_CLAUSES) and not _PROMOTION.search(
        execute.replace(_MARKER_HEAD, "")
    )


def test_the_marker_is_promoted_by_no_step():
    assert _marker_decides_nothing(_read("execute.md"))


@pytest.mark.parametrize(
    "clause", [pytest.param(clause, id=f"seeded-clause-{n}") for n, clause in enumerate(_MARKER_CLAUSES, 1)]
)
def test_marker_predicate_rejects_a_single_dropped_clause(clause):
    live = _read("execute.md")
    assert clause in live
    assert not _marker_decides_nothing(live.replace(clause, ""))


@pytest.mark.parametrize(
    "rule",
    [
        pytest.param(
            "**When the gate escalates the story on the turn count**, promote the marker as that escalation's sidecar.",
            id="seeded-promoted-at-the-gate",
        ),
        pytest.param("After the spine, read any marker and promote it to a typed sidecar.", id="seeded-promoted-after"),
        pytest.param("The marker's promotion is Execute's alone.", id="seeded-promoted-in-other-words"),
    ],
)
def test_marker_predicate_rejects_the_rule_it_replaced(rule):
    live = _read("execute.md")
    assert not _marker_decides_nothing(live + "\n" + rule + "\n")


# --- no route reads the marker or the count ----------------------------------

_READS_THE_MARKER = re.compile(r"turn-budget marker|\.escalation-<story_id>\.md|sizing note")


def _route(text: str, opening: str) -> str:
    found = re.search(re.escape(opening) + r"[^\n]*", text)
    assert found, f"{opening} must be present"
    return found.group(0)


_ROUTES = {
    "the-advance-route": ("gate.md", "- **`advance`**"),
    "the-reloop-route": ("gate.md", "- **`reloop`**"),
    "the-escalate-route": ("gate.md", "- **`escalate`**"),
    "the-run-report": ("finalize.md", "- Per-story outcome:"),
}


@pytest.mark.parametrize("name", _ROUTES)
def test_no_route_reads_the_marker(name):
    file, opening = _ROUTES[name]
    route = _route(_read(file), opening)
    assert not _READS_THE_MARKER.search(route)
    # Twins: the step each one held, put back at its end.
    for step in (
        " If the Stop hook left a turn-budget marker for this story, log it.",
        " Read `{workflow.implementation_artifacts}/.escalation-<story_id>.md` first.",
        " For a story past the ceiling, its sizing note.",
    ):
        assert _READS_THE_MARKER.search(route + step)


# --- the terminal count ------------------------------------------------------

# Finalize re-derives the terminal `budget_used` so a reader of run-status.json
# sees the turns the run spent. The reason it gives is the record itself: no
# sizing decision and no headroom hangs on the figure.
_RECORD_NOW = "the run's last record would show fewer turns than the run took."
_RECORD_BEFORE = (
    "a run that ran close to its ceiling reports headroom, and that figure feeds the sizing decisions the next "
    "Epic makes.",
    "a run that ran close to its ceiling reports headroom it did not have.",
)


def _budget_reason_is_the_record(finalize: str) -> bool:
    return _RECORD_NOW in finalize and not re.search(r"sizing decisions|feeds the sizing|headroom", finalize)


def test_the_terminal_budget_reason_ties_no_turns_to_sizing():
    assert _budget_reason_is_the_record(_read("finalize.md"))


def test_the_budget_reason_pin_reds_on_the_reason_that_fed_sizing():
    """Twin: the reason as it read while sizing weighed turns, and as it read after."""
    text = _read("finalize.md")
    assert text.count(_RECORD_NOW) == 1
    for before in _RECORD_BEFORE:
        assert not _budget_reason_is_the_record(text.replace(_RECORD_NOW, before))
        assert not _budget_reason_is_the_record(text + before)
