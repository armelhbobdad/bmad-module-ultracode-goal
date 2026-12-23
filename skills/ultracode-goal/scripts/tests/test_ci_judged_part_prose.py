#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Prose contract for the part of an acceptance criterion that only CI can judge on a later pull request.

A criterion can hold a part no run on this machine judges, such as a check on another operating system. Trace scored it
as uncovered. `gate.md` now says that trace does not score such a part, that the run tells trace so, and that the part
is parked as a deferred-work row, read on the Epic's pull request, with no stop added. The rule stands outside
"Run the gate", and the ledger schema names the row.

The cases whose ids start with `seeded` are copies of `gate.md` the same check reports: one without the paragraph, one
whose paragraph has trace score the part.

Stdlib + pytest only.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_GATE = Path(__file__).resolve().parents[2] / "references" / "gate.md"
_HEAD = "**A part only CI can judge is parked, not scored, in either profile.**"
_PLACE = "\n\n## Measure the commit, not the working tree"


def _in_order(passage: str, *words: str) -> bool:
    """Each of `words` stands in the passage, one after the other."""
    at = 0
    for word in words:
        found = passage.find(word, at)
        if found == -1:
            return False
        at = found + len(word)
    return True


_CHECKS = {
    "which part": lambda s: _in_order(
        s,
        "a part of an acceptance criterion that only CI can judge on a later pull request",
        "another operating system",
        "a matrix leg",
    ),
    "trace does not score it": lambda s: "Trace does not score a part" in s,
    "the rest is scored": lambda s: "it scores the rest of the criterion as any other" in s,
    "the run tells trace": lambda s: "Tell trace so when you run it, naming the criterion and the part" in s,
    "one more beside the list": lambda s: 'that is one more beside what "Run the gate" lists' in s,
    "the row": lambda s: _in_order(
        s,
        "On `advance` or `defer`, park the part as a deferred-work row",
        "`source` `gate`",
        "`severity` `med`",
        "names the criterion and the part",
    ),
    "where it is read": lambda s: "whose result is read on the Epic's pull request" in s,
    "no stop": lambda s: s.endswith("It adds no stop."),
}


def _paragraph(gate: str) -> str:
    """The rule's paragraph, or '' where the file does not hold it once."""
    held = [block for block in gate.split("\n\n") if block.startswith(_HEAD)]
    return held[0] if len(held) == 1 else ""


def _without(gate: str) -> str:
    held = _paragraph(gate)
    return gate.replace(f"\n\n{held}", "") if held else gate


def _unmet(gate: str) -> list[str]:
    paragraph = _paragraph(gate)
    return [name for name, check in _CHECKS.items() if not check(paragraph)]


def _states_the_rule(gate: str) -> None:
    assert _unmet(gate) == []
    # Outside the section trace's names are listed in, which stays as it was.
    section = gate[gate.index("\n## Run the gate\n") : gate.index("\n## Route on the verdict\n")]
    assert "only CI can judge" not in section


def _names_the_row(gate: str) -> None:
    schema = gate[gate.index("\n## Deferred-work ledger schema\n") :].splitlines()
    bullets = [line for line in schema if line.startswith("- ")]
    [source] = [number for number, line in enumerate(bullets) if line.startswith("- `source` ∈")]
    row = bullets[source + 1]
    assert row.startswith("- A part of an acceptance criterion that only CI can judge takes a row of ")
    assert _in_order(row, "`source` `gate` and `severity` `med`", "names the criterion and the part")
    assert f'("{_HEAD.strip("*").rstrip(".")}", under "Backfill the gate evidence")' in row


def _no_paragraph(gate: str) -> None:
    assert _unmet(_without(gate)) == list(_CHECKS)


# The rule in full, for a copy that changes one clause of it, whatever the file holds.
_RULE = (
    f"{_HEAD} Trace does not score a part of an acceptance criterion that only CI can judge on a later pull request "
    "(another operating system, a matrix leg); it scores the rest of the criterion as any other. Tell trace so when you "
    'run it, naming the criterion and the part: that is one more beside what "Run the gate" lists. On `advance` or '
    "`defer`, park the part as a deferred-work row of `source` `gate` and `severity` `med` that names the criterion and "
    "the part, whose result is read on the Epic's pull request. It adds no stop."
)


def _trace_scores_it(gate: str) -> None:
    bare = _without(gate)
    assert bare.count(_PLACE) == 1
    assert _unmet(bare.replace(_PLACE, f"\n\n{_RULE}{_PLACE}")) == []
    scored = _RULE.replace("Trace does not score a part", "Trace scores a part")
    assert _unmet(bare.replace(_PLACE, f"\n\n{scored}{_PLACE}")) == ["trace does not score it"]


@pytest.mark.parametrize(
    "check",
    [
        pytest.param(_states_the_rule, id="the-rule"),
        pytest.param(_names_the_row, id="the-ledger-row"),
        pytest.param(_no_paragraph, id="seeded-without-the-paragraph"),
        pytest.param(_trace_scores_it, id="seeded-trace-scores-the-part"),
    ],
)
def test_a_part_only_ci_judges_is_parked_not_scored(check):
    gate = _GATE.read_text(encoding="utf-8")
    assert re.search(r"^## Run the gate$", gate, re.M)
    check(gate)
