#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Prose contract for the one repair a low test review gets before the commit (#308).

In production, Execute's step 3 sent every non-critical test-review finding to
the deferred-work ledger and let the story go on to its commit, whatever the
review scored. Unless the gate runs a test review of its own, it reads that
review's Quality Score, and `gate_eval.py` downgrades an advance to `reloop`
on a score under its threshold, so a review held at 79 by one HIGH finding
committed a story the gate would send back whenever its trace advanced it.

`references/execute.md` step 3 now carries a sentence directly after the
pointer that says the gate reads this review's score, and before the pointer
that delegates the test review to an agent of its own: when the review scores
under the 80 `gate_eval.py` holds it to, the findings that hold it down are
repaired (other than any an AC prescribes, which `references/gate.md` leaves
unfixed since a fix would break the AC), and when the repair changes a file,
step 2's tests run over what it changed until they pass and the review runs
once more, before `bmad-code-review`, delegated and briefed as the first was,
with the first moved aside. A repair that changes no file, as when every
finding holding the score down is prescribed, gets no second review: an
independent assessor run again on unchanged tests would only re-roll a score
that `references/gate.md` lets nothing it hands the assessor raise, and could
hide the `ac-amendment-needed` escalation the gate takes when every finding
behind a failed signal is prescribed. Whatever the second scores, its findings, not
the first's, take the routes the step opens with, and its score sends the
story to no third review before the commit. A test review the gate runs of
its own gets no such repair. Step 3 cannot know what the trace will decide,
so the sentence applies whatever it later decides, a `defer` that
`gate_eval.py` leaves standing at any score included.

The number the sentence names is checked against `gate_eval.py`'s behaviour,
not its text: `apply_production_and` is called with a passing NFR file and a
test-review file at every score from 0 to 100, and the lowest score that keeps
an advance is the threshold, which must equal the number named. Its twins are
mutant copies of the script with another threshold, each loaded as a module of
its own, and mutant texts naming another number. No function of the script is
replaced. The bound and the condition the second review waits on are checked
clause by clause, the sentence's place in the step against the pointers
around it, and its antecedents against step 3's opening and
`references/gate.md`. Each predicate is checked against the live
text and, as its anti-vacuous twin, against the step without the sentence and
one-clause mutants it must reject. Step 3 is also pinned whole by
`test_gate_own_context_prose.py`, which now carries this sentence; that pin is
checked here to reject the step without it. Stated limit: this is a presence
proof over prose. It shows the instruction is in the file and names the
script's number, not that a conductor follows it or that a repair lifts a
score.

Stdlib + pytest only.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

_SKILL_ROOT = Path(__file__).resolve().parents[2]
_REFERENCES = _SKILL_ROOT / "references"
EXECUTE = (_REFERENCES / "execute.md").read_text(encoding="utf-8")
GATE = (_REFERENCES / "gate.md").read_text(encoding="utf-8")
SCRIPT = _SKILL_ROOT / "scripts" / "gate_eval.py"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


gate_eval = _load(SCRIPT, "gate_eval_review_repair_under_test")

_REPAIR = (
    "So when this review scores under the 80 `gate_eval.py` holds it to, repair the findings that hold it down, "
    "other than any an AC prescribes (`references/gate.md`), and when that changes a file, run step 2's tests over "
    "what it changed until they pass and the review once more before `bmad-code-review`, delegated and briefed as "
    "the first was, with the first moved aside: whatever the second scores, its findings, not the first's, take the "
    "routes above and its score sends the story to no third review before the commit, and a test review the gate "
    "runs of its own gets no such repair."
)
# The sentence before it, whose last clause the "So" builds on, and the one after
# it, which delegates each test review the step runs.
_SCORE_POINTER = (
    "Hand the test reviewer only what `references/gate.md`'s \"The test reviewer reads the tests, not the run's "
    "account of them\" lists, and move the story's earlier review aside as it says, on a re-loop's review too: unless "
    "the gate runs a test review of its own, it reads this one's score."
)
_FORK_POINTER = (
    "Run the test review in an agent you start for it, never a fork, as `references/gate.md`'s \"No test review and "
    "no NFR assessment is written in your own context\" says."
)
_STEP3_START = "3. **Production profile only:** `bmad-testarch-test-review`, then `bmad-code-review`."
_LEDGER_ROUTE = (
    "A `CONCERNS`-grade or non-critical finding appends to `{workflow.deferred_work_path}` and the story proceeds."
)
_CRITICAL_ROUTE = "A **P0 / critical FAIL never defers**: re-loop or escalate."


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _step3(text: str = EXECUTE) -> str:
    start = text.index("\n3. **Production profile only:**")
    return text[start + 1 : text.index("\n4. ", start)]


def _replaced(text: str, old: str, new: str) -> str:
    mutant = text.replace(old, new, 1)
    assert mutant != text, "the mutant must actually change the text"
    return mutant


def _without_the_sentence(text: str = EXECUTE) -> str:
    """The execute text without the sentence: the state before the edit."""
    return _replaced(text, " " + _REPAIR, "")


# --- the sentence, in its place in step 3 -----------------------------------------


def _step3_holds_the_repair(text: str = EXECUTE) -> bool:
    """Step 3 holds the sentence directly after the pointer that says the gate
    reads this review's score, and directly before the pointer that delegates
    each test review, inside the step and not at its end, and no other place in
    the file holds it."""
    step = _flat(_step3(text)).strip()
    return (
        step.startswith(_STEP3_START)
        and _SCORE_POINTER + " " + _REPAIR + " " + _FORK_POINTER in step
        and _flat(text).count(_REPAIR) == 1
    )


def test_step_3_repairs_a_low_review_once_before_the_commit():
    assert _step3_holds_the_repair()


def test_repair_predicate_rejects_the_step_without_the_sentence():
    assert not _step3_holds_the_repair(_without_the_sentence())


@pytest.mark.parametrize(
    ("old", "new"),
    [
        pytest.param("and the review once more before", "and the review again, until it scores 80, before",
                     id="a-loop"),
        pytest.param("its score sends the story to no third review before the commit",
                     "a score still under 80 sends it back to the repair", id="a-third-review"),
        pytest.param("whatever the second scores,", "when the second scores 80 or more,", id="only-a-passing-second"),
        pytest.param("once more before `bmad-code-review`", "once more after `bmad-code-review`",
                     id="code-review-before-the-second"),
        pytest.param("delegated and briefed as the first was", "in your own context", id="own-context"),
        pytest.param(", with the first moved aside:", ":", id="first-not-moved-aside"),
        pytest.param("its findings, not the first's,", "the first's findings,", id="first-review-to-the-ledger"),
        pytest.param("run step 2's tests over what it changed until they pass and the review once more",
                     "run the review once more", id="repair-untested"),
        pytest.param(", and when that changes a file, run", ", and run", id="second-review-unconditional"),
        pytest.param(" other than any an AC prescribes (`references/gate.md`),", "", id="prescribed-repaired"),
        pytest.param("a test review the gate runs of its own gets no such repair",
                     "so does a test review the gate runs of its own", id="gate-review-repaired"),
        pytest.param("under the 80 `gate_eval.py`", "under the 70 `gate_eval.py`", id="another-number"),
        pytest.param("So when this review scores under", "When this review fails", id="any-failure"),
    ],
)
def test_repair_predicate_rejects_a_one_clause_mutant(old, new):
    assert not _step3_holds_the_repair(_replaced(EXECUTE, old, new))


def test_repair_predicate_rejects_the_sentence_moved():
    without = _without_the_sentence()
    # After the fork pointer: the delegation it carries no longer follows it.
    after = _replaced(without, _FORK_POINTER, _FORK_POINTER + " " + _REPAIR)
    assert not _step3_holds_the_repair(after)
    # Ahead of the score pointer, before the clause its "So" builds on.
    ahead = _replaced(without, _SCORE_POINTER, _REPAIR + " " + _SCORE_POINTER)
    assert not _step3_holds_the_repair(ahead)
    # Into step 4, the commit step.
    into_4 = _replaced(without, "\n4. **Commit at green**", "\n4. **Commit at green** " + _REPAIR)
    assert not _step3_holds_the_repair(into_4)


def test_repair_predicate_rejects_a_second_copy_in_step_4():
    """Twin for the clause that no other place holds the sentence: step 3 keeps
    it, so only that clause can reject the copy added to step 4."""
    copied = _replaced(EXECUTE, "\n4. **Commit at green**", "\n4. **Commit at green** " + _REPAIR)
    assert _SCORE_POINTER + " " + _REPAIR + " " + _FORK_POINTER in _flat(_step3(copied))
    assert not _step3_holds_the_repair(copied)


# --- the one-repair bound ---------------------------------------------------------

_ONE_MORE_REVIEW = "and the review once more before `bmad-code-review`"
_NO_THIRD_REVIEW = (
    "whatever the second scores, its findings, not the first's, take the routes above and its score sends the "
    "story to no third review before the commit"
)


_OPENER = "So when this review scores under"


def _sentence(text: str = EXECUTE) -> str:
    """The sentence of step 3 that opens with the low score, as the live text
    has it, or "" when the step holds none."""
    step = _flat(_step3(text))
    start = step.find(_OPENER)
    if start == -1:
        return ""
    end = step.find(". ", start)
    return step[start : end + 1 if end != -1 else len(step)]


def _holds_the_one_repair_bound(text: str = EXECUTE) -> bool:
    """In step 3, a low review gets one repair and at most one more review,
    before the code review, and whatever that second review scores, its score
    sends the story to no third review before the commit. The step says "once
    more" in this sentence only, so no other clause adds a round."""
    sentence = _sentence(text)
    if not sentence or _flat(_step3(text)).count("once more") != 1:
        return False
    return (
        _ONE_MORE_REVIEW in sentence
        and _NO_THIRD_REVIEW in sentence
        and sentence.index(_ONE_MORE_REVIEW) < sentence.index(_NO_THIRD_REVIEW)
    )


def test_step_3_holds_the_one_repair_bound():
    assert _sentence() == _REPAIR
    assert _holds_the_one_repair_bound()


def test_bound_predicate_rejects_the_step_without_the_sentence():
    assert not _holds_the_one_repair_bound(_without_the_sentence())


@pytest.mark.parametrize(
    ("old", "new"),
    [
        pytest.param(_ONE_MORE_REVIEW, "and the review until it scores 80 before `bmad-code-review`",
                     id="until-it-passes"),
        pytest.param("no third review", "a third review", id="third-review-allowed"),
        pytest.param("whatever the second scores", "when the second scores 80", id="bound-on-a-pass-only"),
        pytest.param(_REPAIR, _REPAIR + " Repair a second review under 80 once more.", id="taken-back"),
    ],
)
def test_bound_predicate_rejects_a_one_clause_mutant(old, new):
    assert not _holds_the_one_repair_bound(_replaced(EXECUTE, old, new))


# --- the second review waits on a changed file ------------------------------------

_REPAIR_CLAUSE = "repair the findings that hold it down"
_ON_A_CHANGED_FILE = (
    "and when that changes a file, run step 2's tests over what it changed until they pass and the review once more "
    "before `bmad-code-review`"
)


def _second_review_waits_on_a_change(text: str = EXECUTE) -> bool:
    """In the sentence, the tests and the second review both wait on the repair
    having changed a file: a clause after the repair opens with that condition
    and names the tests, then the review, joined by a bare "and" that keeps
    both under it. So a repair that changed nothing, as when every finding
    holding the score down is prescribed, re-rolls no review, and the first
    review's score goes on to the gate."""
    sentence = _sentence(text)
    return (
        _REPAIR_CLAUSE in sentence
        and _ON_A_CHANGED_FILE in sentence
        and sentence.index(_REPAIR_CLAUSE) < sentence.index(_ON_A_CHANGED_FILE)
    )


def test_the_second_review_waits_on_a_changed_file():
    assert _second_review_waits_on_a_change()


def test_change_predicate_rejects_the_step_without_the_sentence():
    assert not _second_review_waits_on_a_change(_without_the_sentence())


_REPAIR_THEN_CONDITION = (
    "repair the findings that hold it down, other than any an AC prescribes (`references/gate.md`), "
    + _ON_A_CHANGED_FILE
)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        pytest.param(", and when that changes a file, run", ", and run", id="unconditional"),
        pytest.param("when that changes a file", "whether or not that changes a file", id="whether-or-not"),
        pytest.param("when that changes a file", "when that changes no file", id="inverted"),
        pytest.param("until they pass and the review once more", "until they pass, and run the review once more",
                     id="review-outside-the-condition"),
        pytest.param(_REPAIR_THEN_CONDITION,
                     _ON_A_CHANGED_FILE + ", repair the findings that hold it down, other than any an AC prescribes "
                     "(`references/gate.md`)", id="condition-before-the-repair"),
    ],
)
def test_change_predicate_rejects_a_one_clause_mutant(old, new):
    assert not _second_review_waits_on_a_change(_replaced(EXECUTE, old, new))


# --- the number it names is the script's threshold --------------------------------

_NAMED = re.compile(r"scores under the (\d+) `gate_eval\.py` holds it to")
_THRESHOLD_ANCHOR = "            elif review_score < 80:\n"


def _named_threshold(text: str = EXECUTE) -> int | None:
    """The one number step 3 says `gate_eval.py` holds a review's score to."""
    found = _NAMED.findall(_flat(_step3(text)))
    return int(found[0]) if len(found) == 1 else None


def _script_threshold(module, folder: Path) -> int:
    """The lowest Quality Score `apply_production_and` keeps an advance on, read
    from its behaviour: a passing NFR file beside a test-review file at each
    score from 0 to 100. Every score from it up advances, and every score under
    it is downgraded to reloop on a reason naming that score."""
    nfr = folder / "nfr-assessment-61-1-sample-story.md"
    nfr.write_text("**Overall Status:** PASS\n", encoding="utf-8")
    review = folder / "test-review-61-1-sample-story.md"
    advancing = []
    for score in range(101):
        review.write_text(f"**Quality Score**: {score}/100\n**Recommendation**: Approve\n", encoding="utf-8")
        reasons: list[str] = []
        verdict, _, read = module.apply_production_and("advance", nfr, review, reasons)
        assert read == score
        if verdict == "advance":
            assert reasons == []
            advancing.append(score)
        else:
            assert verdict == "reloop"
            assert any(reason.startswith(f"test-review score {score} ") for reason in reasons)
    assert advancing, "some score must keep the advance"
    threshold = advancing[0]
    assert advancing == list(range(threshold, 101)), "the scores kept must run from the threshold to 100"
    return threshold


def _names_the_scripts_threshold(text: str, threshold: int) -> bool:
    return _named_threshold(text) == threshold


def test_the_number_step_3_names_is_the_threshold_gate_eval_applies(tmp_path):
    threshold = _script_threshold(gate_eval, tmp_path)
    assert _names_the_scripts_threshold(EXECUTE, threshold)


def test_the_review_is_downgraded_exactly_below_the_named_number(tmp_path):
    """The maintainer's form of the check: at the named number the advance
    stands, one below it the review alone downgrades it."""
    named = _named_threshold()
    assert named is not None
    nfr = tmp_path / "nfr-assessment-61-1-sample-story.md"
    nfr.write_text("**Overall Status:** PASS\n", encoding="utf-8")
    at, below = tmp_path / "test-review-at.md", tmp_path / "test-review-below.md"
    at.write_text(f"**Quality Score**: {named}/100\n**Recommendation**: Approve\n", encoding="utf-8")
    below.write_text(f"**Quality Score**: {named - 1}/100\n**Recommendation**: Approve\n", encoding="utf-8")
    at_reasons: list[str] = []
    below_reasons: list[str] = []
    assert gate_eval.apply_production_and("advance", nfr, at, at_reasons)[0] == "advance"
    assert gate_eval.apply_production_and("advance", nfr, below, below_reasons)[0] == "reloop"
    assert at_reasons == []
    assert below_reasons[0].startswith(f"test-review score {named - 1} ")


@pytest.mark.parametrize("number", ["79", "81", "70", "90"])
def test_threshold_predicate_rejects_another_number_named(tmp_path, number):
    threshold = _script_threshold(gate_eval, tmp_path)
    mutant = _replaced(EXECUTE, "under the 80 `gate_eval.py`", f"under the {number} `gate_eval.py`")
    assert not _names_the_scripts_threshold(mutant, threshold)


def test_threshold_predicate_rejects_the_step_without_the_sentence(tmp_path):
    threshold = _script_threshold(gate_eval, tmp_path)
    assert not _names_the_scripts_threshold(_without_the_sentence(), threshold)


@pytest.mark.parametrize(
    ("new", "expected"),
    [
        pytest.param("            elif review_score < 75:\n", 75, id="lowered"),
        pytest.param("            elif review_score <= 80:\n", 81, id="inclusive"),
        pytest.param("            elif review_score < 85:\n", 85, id="raised"),
    ],
)
def test_a_script_with_another_threshold_no_longer_matches_the_text(tmp_path, new, expected):
    """Twin for the script side: a copy of the script with another threshold,
    loaded as a module of its own, reads as that threshold, and the text's
    number no longer matches it. So the two cannot drift apart unseen."""
    source = SCRIPT.read_text(encoding="utf-8")
    assert source.count(_THRESHOLD_ANCHOR) == 1, "the threshold anchor drifted out of gate_eval.py"
    path = tmp_path / f"mutant_threshold_{expected}.py"
    path.write_text(source.replace(_THRESHOLD_ANCHOR, new, 1), encoding="utf-8")
    mutant = _load(path, f"gate_eval_review_repair_mutant_{expected}")
    folder = tmp_path / "files"
    folder.mkdir()
    assert _script_threshold(mutant, folder) == expected
    assert _named_threshold() is not None, "the text must name a number for the mismatch to mean anything"
    assert not _names_the_scripts_threshold(EXECUTE, expected)


# --- what the sentence rests on ---------------------------------------------------


def test_the_routes_above_are_the_steps_opening_routes():
    """"take the routes above" names the two routes step 3 opens with: a
    non-critical finding to the ledger and on, a P0 or critical FAIL never
    deferred. Both come before the sentence, and before the code review it
    keeps after the second review."""
    step = _flat(_step3())
    assert step.startswith(_STEP3_START + " " + _LEDGER_ROUTE + " " + _CRITICAL_ROUTE + " ")
    assert _REPAIR in step
    assert step.index(_CRITICAL_ROUTE) < step.index(_REPAIR)


def test_the_gate_reads_this_review_unless_it_runs_its_own():
    """The "So" rests on the sentence before it, and the case the last clause
    names is the gate's own review, which it runs only without a current one:
    a review written before automate's backfill is not current."""
    assert _SCORE_POINTER + " " + _REPAIR in _flat(_step3())
    assert (
        "(`bmad-testarch-test-review` normally runs in Execute per story: run it here only if you lack a current "
        "`test-review.md` for the story. One written before automate's backfill is not current, since no review has "
        "read the tests the backfill added.)"
    ) in GATE


def test_the_earlier_review_is_moved_aside_before_every_review():
    """"with the first moved aside" is the rule the score pointer cites, which
    moves the story's earlier review aside before every test review but a delta
    gate's re-check."""
    assert (
        "So before every test review but that re-check, move the story's earlier `test-review-<story_id>.md`, when "
        "there is one, aside into `{workflow.implementation_artifacts}/evidence-<story_id>/`"
    ) in _flat(GATE)


def test_gate_md_leaves_a_prescribed_finding_unfixed():
    """"other than any an AC prescribes" follows the gate, which defines a
    prescribed finding and leaves it unfixed, since a fix would break the AC."""
    flat = _flat(GATE)
    assert "A finding is prescribed when an AC, as written, requires the very behaviour the finding faults" in flat
    assert "leave them unfixed, since a fix would break the AC" in flat


def test_gate_md_takes_a_repair_that_changed_nothing_from_there():
    """"when that changes a file" leaves a repair that changed nothing to the
    gate: run again on unchanged tests, an independent review could only
    re-roll a score that nothing it is handed may raise, and the gate escalates
    `ac-amendment-needed` when every finding behind a failed signal is
    prescribed, which such a re-roll could hide."""
    flat = _flat(GATE)
    assert "nothing it was handed waives a finding, lowers a severity or raises a score" in flat
    assert (
        "When every production signal that failed was read and has findings behind its failure, and every one of "
        "those findings is prescribed, no re-loop changes the verdict"
    ) in flat
    assert "take `escalate` with `kind` `ac-amendment-needed`" in flat


def test_a_defer_stands_at_any_review_score(tmp_path):
    """The sentence names no trace verdict because step 3 runs before the trace,
    so it applies whatever the trace later decides, a `defer` included, which
    `apply_production_and` leaves standing at every score: the repair reaches
    stories the gate would not have sent back."""
    for verdict in ("advance", "defer", "reloop", "escalate"):
        assert verdict not in _REPAIR
    nfr = tmp_path / "nfr-assessment-61-1-sample-story.md"
    nfr.write_text("**Overall Status:** PASS\n", encoding="utf-8")
    review = tmp_path / "test-review-61-1-sample-story.md"
    for score in range(101):
        review.write_text(f"**Quality Score**: {score}/100\n**Recommendation**: Approve\n", encoding="utf-8")
        assert gate_eval.apply_production_and("defer", nfr, review, [])[0] == "defer"


# --- the whole-step pin carries the sentence --------------------------------------


def _own_context_pins():
    """test_gate_own_context_prose.py, loaded under its own name, for its
    whole-step pin of step 3."""
    path = Path(__file__).with_name("test_gate_own_context_prose.py")
    return _load(path, "ucg_own_context_prose_pins_for_repair")


def test_the_whole_step_pin_holds_with_the_sentence_and_rejects_the_step_without_it():
    pins = _own_context_pins()
    assert pins._TEST_REVIEW_REPAIR == _REPAIR
    assert pins._step3_points_at_the_rule(_step3())
    assert not pins._step3_points_at_the_rule(_step3(_without_the_sentence()))


def test_the_step_without_the_sentence_is_the_step_before_the_edit():
    """Taking the sentence out leaves exactly the step the pin held before it:
    the opening, the call that opens a fix round, the two pointers and the
    code-review rider."""
    pins = _own_context_pins()
    held = (pins._STEP3_OPENING, pins._FIX_ROUND_CALL, pins._POINTER_8_1_0, pins._POINTER, pins._CODE_REVIEW_RIDER)
    before = " ".join(held)
    assert _flat(_step3(_without_the_sentence())).strip() == before
