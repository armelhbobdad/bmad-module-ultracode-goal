#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Prose contract for the fix of a re-loop: the run works it out and makes it, with nobody there.

The `reloop` route of `gate.md` used to run `bmad-correct-course`, which asks for a mode, stops for approval and writes
planning documents. It now works the fix out from what step 1 of `execute.md` hands the dev step and from the
generalize step's answers, and stops for the operator only where the cause is in the planning documents, which no
change to code or tests clears.

Each check reads one passage, found by its own opening words. The case whose id starts with `seeded` is a copy of
`gate.md` whose route still runs `bmad-correct-course` before the fix, which the check that finds none reports.

Stdlib + pytest only.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_REFERENCES = _SCRIPTS.parent / "references"
_SKILL = "`bmad-correct-course`"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


_VOCAB = _load(_SCRIPTS / "lib" / "vocab.py", "reloop_fix_prose_vocab")
[_KIND] = [kind for kind in _VOCAB.ESCALATION_KINDS if kind.startswith("planning-change")]


def _read(name: str) -> str:
    return re.sub(r"\s+", " ", (_REFERENCES / name).read_text(encoding="utf-8"))


def _between(text: str, start: str, end: str) -> str:
    """The passage of `text` from `start` up to `end`, each found once and in that order. A passage that is gone fails."""
    assert text.count(start) == 1, f"the passage opens {text.count(start)} times: {start}"
    rest = text[text.index(start) :]
    assert end in rest[len(start) :], f"the passage never ends at: {end}"
    return rest[: rest.index(end, len(start))]


def _in_order(passage: str, *words: str) -> bool:
    """Each of `words` stands in the passage, one after the other."""
    at = 0
    for word in words:
        found = passage.find(word, at)
        if found == -1:
            return False
        at = found + len(word)
    return True


def _unmet(checks: dict, passage: str) -> list[str]:
    return [name for name, check in checks.items() if not check(passage)]


def _route(gate: str) -> str:
    return _between(gate, "- **`reloop`** (gate_status FAIL", "- **`escalate`** (gate_status")


def _fix(gate: str) -> str:
    """What the route's first paragraph says once its cap-only branch is told apart."""
    end = "**A downgrade the story's own AC prescribes is not a re-loop.**"
    first = _between(gate, "- **`reloop`** (gate_status FAIL", end)
    return first[first.index("Otherwise, run ") :]


def _planning_stop(gate: str) -> str:
    """The paragraph on a cause in the planning documents, one of the route's own, or ''."""
    opens, end = r"\*\*A cause in the planning documents stops the story\.\*\* ", r" \*\*A finding an AC prescribes stays"
    found = re.search(rf"{opens}.*?(?={end})", _route(gate))
    return found.group(0) if found else ""


_FIX_CHECKS = {
    "from the items step 1 hands, and the generalize step's answers": lambda s: _in_order(
        s,
        "work it out from the items step 1 of `references/execute.md` hands a re-loop's dev step",
        "from the generalize step's answers",
    ),
    "the reasons are context, that red apart": lambda s: (
        "the verdict's `reasons` being context and no item, the red that ended a cycle before trace apart" in s
    ),
    "handed on through that channel": lambda s: (
        "hand them to `ucg-dev-story` as `review_findings`, through that step's hand-off" in s
    ),
    "fixes code and tests, and no planning document": lambda s: (
        "to fix code and tests and change nothing in the planning documents" in s
    ),
    "then re-runs the story through Execute, and the gate": lambda s: _in_order(
        s,
        "`review_findings`",
        "then re-run the story (back through Execute, `references/execute.md`).",
        "Re-run the gate after.",
    ),
    # What is handed on and what is left out is step 1's list, and stands there alone.
    "holds no second list": lambda s: (
        re.findall(r"prescribe|deferred|ledger|gate-gap|\bgaps?\b|parked|test review|NFR", s) == []
    ),
}


def _fix_from_the_hand_off(gate: str, execute: str) -> None:
    assert _unmet(_FIX_CHECKS, _fix(gate)) == []
    # The hand-off it names is there, for a story with a file as for a decomposed child.
    step_1 = _between(execute, "1. `ucg-create-story` as a refinement", "2. Run the tests, lint, and build")
    assert "On a re-loop, also hand it `review_findings`" in step_1
    assert "on a re-loop, hand its `ucg-dev-story` the same `review_findings`" in step_1


# A mention that runs nothing: the skill named as left out, or as the operator's own way to change a planning document.
_RUNS_NOTHING = re.compile(rf"(?:skipping|start no|run no|the operator makes the change through) {_SKILL}")


def _runs_it(text: str) -> int:
    """The mentions of the skill that are not one of those."""
    return text.count(_SKILL) - len(_RUNS_NOTHING.findall(text))


def _no_correct_course(gate: str, execute: str) -> None:
    assert _runs_it(_route(gate)) == 0
    assert _runs_it(gate) == _runs_it(execute) == 0


def _still_runs_it(gate: str, execute: str) -> None:
    copy = gate.replace("Otherwise, run ", f"Otherwise, run {_SKILL} to diagnose and adjust, then run ", 1)
    assert copy != gate
    assert _runs_it(copy) == _runs_it(gate) + 1
    assert _runs_it(_route(copy)) == _runs_it(_route(gate)) + 1


_STOP_CHECKS = {
    "after the generalize step": lambda s: (
        "Where, once the generalize step is done, the cause of the items the fix works from is in" in s
    ),
    "names the planning documents": lambda s: _in_order(
        s,
        "is in the planning documents (a criterion or the Dev Notes of the story file",
        "the Epic's part of the plan",
        "the PRD or the architecture)",
    ),
    "that no change to code or tests can clear": lambda s: "so that no change to code or tests can clear it" in s,
    "writes no fix and hands nothing on": lambda s: "write no fix and hand nothing to the dev step" in s,
    "takes the vocabulary's kind": lambda s: f"take `escalate` with `kind` `{_KIND}`" in s,
    "stops for some of the items too, and fixes none of the others first": lambda s: (
        "Where only some of the items have such a cause, the story stops for those all the same, and none of the others is "
        "fixed first." in s
    ),
    "names the document, the change and the commit": lambda s: _in_order(
        s,
        "Its `decision_needed` names the document",
        "the change you propose",
        "the commit under assessment, in full as `git rev-parse` prints it",
    ),
    "names the way out": lambda s: _in_order(
        s,
        "and the way out: the operator makes the change through",
        _SKILL,
        "run attended",
        "or by hand",
        "then closes the escalation in `/ucg-resolve`",
    ),
    "says the close starts the count again": lambda s: (
        "a close after which the story's failed rounds count from 0 again" in s
    ),
}


def _planning_change(gate: str, execute: str) -> None:
    assert _unmet(_STOP_CHECKS, _planning_stop(gate)) == []
    assert _fix(gate).startswith("Otherwise, run the fix, unless its cause is in the planning documents (below):")
    # The close it names restarts the count: the vocabulary's list of those holds it.
    assert _KIND.replace("-needed", "-close") in _VOCAB.COUNT_RESTART_STEP_KINDS


def _later_cycles(gate: str, execute: str) -> None:
    stop = _planning_stop(gate)
    assert "Log that `decision_needed` in `.decision-log.md` under the story's key." in stop
    assert _in_order(
        stop,
        "On every gate cycle of the story after that close, name to trace, absolute in the main tree,",
        "the story file (a decomposed child's parent's)",
        "and each document the escalation named",
        "as a cycle after an amendment does",
        "the resume after that close drives the story again and gates it as the full instrument, as after an amendment too",
    )
    # What the pointer leads to: the amendment paragraph sends the story back to the full instrument.
    amendment = _between(gate, "**A downgrade the story's own AC prescribes is not a re-loop.**", "**A red backfill sweep and")
    assert "full instrument" in amendment


def _escalate_bullet(gate: str, execute: str) -> None:
    bullet = _between(gate, "- **`escalate`** (gate_status", "**INVARIANT")
    assert _in_order(
        bullet,
        "; a downgrade the story's own AC prescribes, above; "
        "a re-loop whose cause is in the planning documents, above; a FAIL only",
    )


def _resume_steps(gate: str, execute: str) -> None:
    opens = "- **A re-loop that ended its cycle before trace.**"
    form = _between(execute, opens, "- **An automate pass with no verdict after it.**")
    steps = _between(form, "resume gate.md's `reloop` route where the log stopped (", ").")
    assert _in_order(steps, "the generalize step", "then the fix handed to `ucg-dev-story`", "then the story's re-run")
    assert _SKILL not in form


@pytest.mark.parametrize(
    "check",
    [
        pytest.param(_fix_from_the_hand_off, id="the-fix-comes-from-the-hand-off"),
        pytest.param(_no_correct_course, id="nothing-runs-correct-course"),
        pytest.param(_planning_change, id="a-cause-in-the-planning-documents-stops"),
        pytest.param(_later_cycles, id="later-cycles-name-those-documents-to-trace"),
        pytest.param(_escalate_bullet, id="the-escalate-bullet-names-the-case"),
        pytest.param(_resume_steps, id="the-resume-of-a-re-loop-that-committed-nothing"),
        pytest.param(_still_runs_it, id="seeded-the-route-still-runs-correct-course"),
    ],
)
def test_reloop_route_fixes_code_and_tests_unattended(check):
    check(_read("gate.md"), _read("execute.md"))
