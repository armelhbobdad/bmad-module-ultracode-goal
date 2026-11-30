#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Prose contract for a row Execute's sizing sends back to be drafted (issue #298).

Execute's sizing section sends a row that is not a decomposed child and has no
story file alone back to Stage 3 to be drafted. Its sentence had Stage 3's
`ucg-create-story` draft the file "(and, in production on a stack ATDD can run
on, `bmad-testarch-atdd` scaffolds its red phase)" before step 0, and the draft's
criteria were counted after that. A row sizing then split had a red phase
scaffolded under a key no child drives: each child runs ATDD under its own key,
after its own step 0, so the parent's checklist was work the split orphaned.

Now:

- `references/execute.md`'s sizing sentence says, inside that parenthetical,
  that ATDD scaffolds the red phase only after, as for a decomposed child, the
  sizing section has sized the row from its draft and kept it whole. The run of
  a kept row stays before step 0, as the sentence had it. Stage 3's flow no
  longer runs it, so the same clause names who does and by which rules: Stage
  3's step 2 runs it for this row, by that step's directions (the `Planned test`
  header, no scaffold for an operator-evidence AC, the loop back to
  `ucg-create-story` on a halt over vague criteria), each of which this file
  checks is still in define-done.md's step 2. That loop can change the draft's
  criteria after sizing counted them, so the clause has the section size the
  new draft again before ATDD runs again.
- The Preconditions paragraph's route for "a genuinely missing atdd-checklist"
  says such a row is not missing one until sizing keeps it whole, so the
  precondition does not send the drafted, unsized row back to Stage 3 for a
  checklist Stage 3 now withholds (a loop). Its "Two legitimate ways" sentence
  is left as it was.
- `references/define-done.md`'s per-story intro says such a row takes step 2
  (ATDD) only once that sizing keeps it whole, and a row it splits never does,
  its children getting their own run after their step 0; and the exit
  condition's checklist bullet says such a row is not missing its checklist
  until then, the word the closing "missing its atdd-checklist" paragraph keys
  on.

Each predicate is checked against the live text and, as its anti-vacuous twin,
against the text without the new clause (the files as 8.1.2 shipped them) and
one-clause mutants it must reject. The child-run sentences the comparison "as
for a decomposed child" rests on are pinned whole by `test_turn_bound_prose.py`;
this file checks only that they still say sizing comes first.

Stated limits: this is a presence proof over prose. It shows the order is in
the files, not that a conductor keeps it. A kept row's ATDD run still comes
before its step 0, while `.current-story` names another story; this file does
not pin who those turns are booked to.

Stdlib + pytest only.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_SKILL_ROOT = Path(__file__).resolve().parents[2]
EXECUTE = (_SKILL_ROOT / "references" / "execute.md").read_text(encoding="utf-8")
DEFINE_DONE = (_SKILL_ROOT / "references" / "define-done.md").read_text(encoding="utf-8")


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _paragraph(text: str, opener: str) -> str:
    """The one paragraph that opens on `opener`, flattened, or '' when there is not exactly one."""
    found = [p for p in text.split("\n\n") if p.startswith(opener)]
    return _flat(found[0]).strip() if len(found) == 1 else ""


def _line(text: str, opener: str) -> str:
    """The one line that opens on `opener`, or '' when there is not exactly one."""
    found = [ln for ln in text.splitlines() if ln.startswith(opener)]
    return found[0] if len(found) == 1 else ""


def _without(text: str, clause: str) -> str:
    """The text before the edit: the clause removed."""
    assert text.count(clause) == 1, "the live text must hold the clause once"
    return text.replace(clause, "", 1)


def _mutant(text: str, old: str, new: str) -> str:
    assert text.count(old) == 1, "the mutant must change the one place it names"
    return text.replace(old, new, 1)


# --- execute.md: the sizing sentence sizes the draft before any ATDD run -----------------

_SIZING_HEAD = "**Before step 0 writes any marker, size the row.**"
_UNDRAFTED = "Any other row with no story file has not been drafted, so it has no criteria to count yet"
_KEPT_WHOLE = (
    " only after, as for a decomposed child, this section has sized the row from its draft and kept it whole"
)
# Stage 3's flow no longer runs ATDD for this row, so the clause names who does, and by which rules.
_STEP_2_RUNS = (
    "; Stage 3's step 2 then runs it for this row, still before step 0, by that step's directions: the "
    "`Planned test` header, no scaffold for an operator-evidence AC, and on a halt over vague criteria the loop back "
    "to `ucg-create-story`"
)
# That loop can change the draft's criteria after this section counted them.
_SIZED_AGAIN = ", after which this section sizes the new draft again before ATDD runs again"
_SIZING_CLAUSE = _KEPT_WHOLE + _STEP_2_RUNS + _SIZED_AGAIN
_ROUTE = (
    "Send that row alone back to Stage 3, never every in-scope story: Stage 3's `ucg-create-story` drafts its story "
    "file (and, in production on a stack ATDD can run on, `bmad-testarch-atdd` scaffolds its red phase"
    + _SIZING_CLAUSE
    + ") before step 0 writes any marker, and the draft's criteria are then the set this section counts."
)
_PRE_EDIT_PARENTHETICAL = "`bmad-testarch-atdd` scaffolds its red phase) before step 0 writes any marker"
_CHILD_HEAD = "**A decomposed child's ATDD run**"
_CHILD_SIZING_FIRST = (
    "Sizing still comes first (\"Sizing: a story too large to drive\" sizes the row ahead of step 0), so a child "
    "that is split again gets no run."
)


def _sizing_section(text: str) -> str:
    if text.count("### Sizing: a story too large to drive") != 1:
        return ""
    start = text.index("### Sizing: a story too large to drive")
    end = text.find("\n### ", start + 1)
    return text[start : end if end != -1 else len(text)]


def _sizes_the_draft_first(text: str) -> bool:
    """The sizing paragraph sends the undrafted row to Stage 3 with the ATDD run held until this section has
    sized the row from its draft and kept it whole, still before step 0; the run is in that sentence and in no
    other order anywhere in the file; and the decomposed child the clause compares with is still sized first."""
    paragraph = _paragraph(_sizing_section(text), _SIZING_HEAD)
    child = _paragraph(text, _CHILD_HEAD)
    return bool(
        paragraph
        and paragraph.count(_ROUTE) == 1
        and paragraph.index(_UNDRAFTED) < paragraph.index(_ROUTE)
        and _PRE_EDIT_PARENTHETICAL not in _flat(text)
        and _CHILD_SIZING_FIRST in child
    )


def test_the_sizing_sentence_sizes_the_draft_before_any_atdd_run():
    assert _sizes_the_draft_first(EXECUTE)


def test_sizing_predicate_rejects_the_text_without_the_clause():
    assert not _sizes_the_draft_first(_without(EXECUTE, _SIZING_CLAUSE))


@pytest.mark.parametrize(
    ("old", "new"),
    [
        # The order the issue names: the red phase scaffolded before the count.
        pytest.param(" only after, as for a decomposed child, this section has sized",
                     " before, unlike a decomposed child, this section has sized", id="atdd-before-sizing"),
        # Sized, but whatever the verdict: a split row still gets a run.
        pytest.param(" and kept it whole;", ";", id="split-row-still-run"),
        pytest.param("kept it whole;", "split it;", id="run-on-a-split"),
        # Sized from something other than the draft the criteria live in.
        pytest.param("sized the row from its draft", "sized the row from its sprint-status comment",
                     id="sized-off-the-draft"),
        # The run moved after step 0: the kept row's timing stays as the text had it.
        pytest.param("runs again) before step 0 writes any marker", "runs again) after step 0 writes its marker",
                     id="run-after-step-0"),
        # The comparison's referent gone: the child paragraph no longer says sizing comes first.
        pytest.param(_CHILD_SIZING_FIRST, "A child's run comes before its sizing.", id="child-sized-after"),
        # The order left to the reader: the run's place in the route unsaid.
        pytest.param(_SIZING_CLAUSE, " when the conductor chooses", id="order-unsaid"),
    ],
)
def test_sizing_predicate_rejects_a_one_clause_mutant(old, new):
    assert not _sizes_the_draft_first(_mutant(EXECUTE, old, new))


def test_sizing_predicate_rejects_the_clause_moved_to_another_paragraph():
    without = _without(EXECUTE, _SIZING_CLAUSE)
    tail = "**A decomposition writes no baseline and no tests-ran marker at all**"
    moved = _mutant(without, tail, "ATDD runs" + _SIZING_CLAUSE + ". " + tail)
    assert not _sizes_the_draft_first(moved)


# --- execute.md: the clause names who runs the kept row's ATDD, by which rules, and re-sizes after a halt ----

_STEP_2_HEAD = "2. **`bmad-testarch-atdd`**"
_LIGHT_HEAD = "**In `--light`:**"
# The three directions the clause names, as define-done.md's step 2 gives them.
_DIRECTIONS = (
    "**Have it head the checklist's test column `Planned test`.**",
    "**An operator-evidence AC gets no red-phase scaffold**",
    "if atdd halts anyway, the story's ACs are still too vague: loop back to `ucg-create-story` for that story and "
    "re-run atdd.",
)


def _define_done_step_2(define_done: str) -> str:
    """Define-done.md's step 2, from its numbered item to the `--light` note after it, flattened, or ''."""
    if define_done.count(_STEP_2_HEAD) != 1 or define_done.count(_LIGHT_HEAD) != 1:
        return ""
    start = define_done.index(_STEP_2_HEAD)
    end = define_done.index(_LIGHT_HEAD)
    return _flat(define_done[start:end]) if start < end else ""


def _names_who_runs_it(execute: str = EXECUTE, define_done: str = DEFINE_DONE) -> bool:
    """Inside the sizing parenthetical, after the kept-whole condition, Stage 3's step 2 runs ATDD for this row,
    still before step 0, by that step's three directions; the halt loop's new draft is sized again before ATDD runs
    again, ahead of the outer "before step 0 writes any marker"; and define-done.md's step 2 still gives each
    direction the clause names."""
    paragraph = _paragraph(_sizing_section(execute), _SIZING_HEAD)
    step_2 = _define_done_step_2(define_done)
    return bool(
        paragraph
        and paragraph.count(_KEPT_WHOLE + _STEP_2_RUNS + _SIZED_AGAIN + ") before step 0 writes any marker") == 1
        and step_2
        and all(step_2.count(direction) == 1 for direction in _DIRECTIONS)
    )


def test_the_clause_names_who_runs_the_kept_rows_atdd():
    assert _names_who_runs_it()


def test_who_runs_it_predicate_rejects_the_clause_without_step_2():
    """The staged fix before review: the run withheld until sizing keeps the row, with no step that runs it."""
    assert not _names_who_runs_it(_without(EXECUTE, _STEP_2_RUNS + _SIZED_AGAIN))


def test_who_runs_it_predicate_rejects_the_clause_without_the_new_sizing():
    assert not _names_who_runs_it(_without(EXECUTE, _SIZED_AGAIN))


@pytest.mark.parametrize(
    ("old", "new"),
    [
        # Who runs it left unsaid, or the wrong step named.
        pytest.param("Stage 3's step 2 then runs it for this row", "it then runs for this row", id="who-unsaid"),
        pytest.param("Stage 3's step 2 then runs it", "Stage 3's step 1 then runs it", id="wrong-step"),
        # The kept row's run moved past step 0, where `.current-story` names it and step 1 begins.
        pytest.param("still before step 0, by that step's", "after step 0, by that step's", id="after-step-0"),
        # One of the three directions dropped from the clause.
        pytest.param(" the `Planned test` header,", "", id="header-dropped"),
        pytest.param(" no scaffold for an operator-evidence AC,", "", id="operator-evidence-dropped"),
        pytest.param(", and on a halt over vague criteria the loop back to `ucg-create-story`", "",
                     id="halt-loop-dropped"),
        # The halt loop's new draft not counted again, or counted only after ATDD ran on it.
        pytest.param("sizes the new draft again before ATDD runs again", "keeps its first count",
                     id="first-count-kept"),
        pytest.param("again before ATDD runs again", "again after ATDD runs again", id="sized-after-the-rerun"),
    ],
)
def test_who_runs_it_predicate_rejects_a_one_clause_mutant(old, new):
    assert not _names_who_runs_it(_mutant(EXECUTE, old, new))


@pytest.mark.parametrize(
    ("old", "new"),
    [
        # The direction the clause names is gone from define-done.md's step 2: the clause then cites nothing.
        pytest.param("test column `Planned test`.**", "test column `Scaffold`.**", id="header-renamed"),
        pytest.param("**An operator-evidence AC gets no red-phase scaffold**",
                     "**An operator-evidence AC is scaffolded**", id="operator-evidence-scaffolded"),
        pytest.param("loop back to `ucg-create-story` for that story and re-run atdd.", "escalate for that story.",
                     id="halt-escalates"),
    ],
)
def test_who_runs_it_predicate_rejects_a_define_done_mutant(old, new):
    assert not _names_who_runs_it(EXECUTE, _mutant(DEFINE_DONE, old, new))


def test_the_new_clause_keeps_the_existing_sizing_pins():
    """`test_execute_undrivable_row.py` reads the route with `[^.]*` between "drafts its story file" and
    "before step 0 writes any marker", so the clause holds no full stop; and `test_turn_bound_prose.py` refuses
    any sentence that orders ATDD before a story's own step 0."""
    assert "." not in _SIZING_CLAUSE
    assert re.search(
        r"Stage 3's `ucg-create-story` drafts its story file[^.]*before step 0 writes any marker, "
        r"and the draft's criteria are then the set this section counts",
        _sizing_section(EXECUTE),
    )
    assert not re.search(r"atdd[^.]*before (?:its|the child's) step 0", _flat(EXECUTE), re.I)


# --- execute.md: the precondition does not bounce the drafted, unsized row ----------------

_PRE_HEAD = "Preconditions (asserted, not assumed)"
_PRE_CLAUSE = "; a row that sizing, below, sent there to be drafted is not missing one until sizing keeps it whole"
_PRE_ROUTE = (
    "a genuinely missing atdd-checklist to **Stage 3** (define-done, the only stage that generates it; Stage 2 cannot"
    + _PRE_CLAUSE
    + "). Two legitimate ways a story reaches this stage checklist-less, neither of which is a bounce:"
)


def _precondition_waits_for_sizing(text: str) -> bool:
    """The Stage 3 route for a missing checklist excepts a row sizing sent there to be drafted until sizing keeps
    it whole, ahead of the unchanged "Two legitimate ways" sentence, and the sizing section it points "below" at
    comes after the Preconditions paragraph."""
    paragraph = _paragraph(text, _PRE_HEAD)
    return bool(
        paragraph
        and paragraph.count(_PRE_ROUTE) == 1
        and _sizing_section(text)
        and text.index(_PRE_HEAD) < text.index("### Sizing: a story too large to drive")
    )


def test_the_precondition_leaves_a_drafted_row_to_sizing():
    assert _precondition_waits_for_sizing(EXECUTE)


def test_precondition_predicate_rejects_the_text_without_the_clause():
    assert not _precondition_waits_for_sizing(_without(EXECUTE, _PRE_CLAUSE))


@pytest.mark.parametrize(
    ("old", "new"),
    [
        # The loop: Stage 3 withholds the run, and the precondition sends the row straight back for it.
        pytest.param("is not missing one until sizing keeps it whole", "is missing one until sizing keeps it whole",
                     id="missing-at-once"),
        pytest.param("until sizing keeps it whole", "until Stage 3 drafts it", id="owed-once-drafted"),
        pytest.param("until sizing keeps it whole", "until sizing splits it", id="owed-on-a-split"),
        pytest.param("sent there to be drafted", "sent there after drafting", id="other-row"),
        # The sentence the maintainer keeps: not rewritten to count a third way.
        pytest.param("Two legitimate ways", "Three legitimate ways", id="two-rewritten"),
        pytest.param(_PRE_CLAUSE, "", id="clause-dropped"),
    ],
)
def test_precondition_predicate_rejects_a_one_clause_mutant(old, new):
    assert not _precondition_waits_for_sizing(_mutant(EXECUTE, old, new))


def test_precondition_predicate_rejects_the_clause_moved_after_the_two_ways():
    without = _without(EXECUTE, _PRE_CLAUSE)
    tail = "Record which case it was, and what replaced the checklist, in `.decision-log.md`."
    moved = _mutant(without, tail, tail + " A row that sizing, below, sent there to be drafted is not missing one "
                    "until sizing keeps it whole.")
    assert not _precondition_waits_for_sizing(moved)


# --- define-done.md: step 2 waits for Execute's sizing, and a split row never takes it ----

_PER_STORY_HEAD = "For every **in-scope** story, in sprint order ("
_PER_STORY_CLAUSE = (
    "; a row Execute's sizing sent back to be drafted takes step 2 below only once that sizing keeps it whole, "
    "and a row it splits never does: its children get their own run after their step 0"
)
_PER_STORY = (
    _PER_STORY_HEAD + "leave out a parent that preflight step 2 set `done` as a container" + _PER_STORY_CLAUSE + "):"
)
_CHILD_AFTER_STEP_0 = "it comes after the child's step 0"


def _step_2_waits_for_sizing(define_done: str, execute: str = EXECUTE) -> bool:
    """The per-story intro, ahead of steps 1 and 2, holds step 2 for a row Execute's sizing sent back until that
    sizing keeps it whole and gives a split row none, its children's own run coming after their step 0, which is
    where Execute's child paragraph puts it."""
    line = _line(define_done, _PER_STORY_HEAD)
    return bool(
        line == _PER_STORY
        and define_done.index(line) < define_done.index("1. **`ucg-create-story`**")
        and define_done.index(line) < define_done.index("2. **`bmad-testarch-atdd`**")
        and _CHILD_AFTER_STEP_0 in _paragraph(execute, _CHILD_HEAD)
    )


def test_define_done_holds_step_2_for_a_sent_back_row():
    assert _step_2_waits_for_sizing(DEFINE_DONE)


def test_step_2_predicate_rejects_the_text_without_the_clause():
    assert not _step_2_waits_for_sizing(_without(DEFINE_DONE, _PER_STORY_CLAUSE))


@pytest.mark.parametrize(
    ("old", "new"),
    [
        pytest.param("takes step 2 below only once that sizing keeps it whole",
                     "takes step 2 below before that sizing counts it", id="run-before-sizing"),
        pytest.param(", and a row it splits never does: its children get their own run after their step 0", "",
                     id="split-row-unsaid"),
        pytest.param("a row it splits never does", "a row it splits does too", id="split-row-run"),
        pytest.param("own run after their step 0", "own run before their step 0", id="children-before-step-0"),
        pytest.param("takes step 2 below", "takes step 1 below", id="wrong-step"),
    ],
)
def test_step_2_predicate_rejects_a_one_clause_mutant(old, new):
    assert not _step_2_waits_for_sizing(_mutant(DEFINE_DONE, old, new))


def test_step_2_predicate_rejects_a_child_run_moved_before_step_0_in_execute():
    """The clause's "after their step 0" is Execute's child rule; a child paragraph that moved the run would
    leave define-done promising an order Execute no longer keeps."""
    moved = _mutant(EXECUTE, _CHILD_AFTER_STEP_0, "it comes before the child's step 0")
    assert not _step_2_waits_for_sizing(DEFINE_DONE, moved)


def test_step_2_predicate_rejects_the_clause_moved_below_the_steps():
    without = _without(DEFINE_DONE, _PER_STORY_CLAUSE)
    tail = "Force **Create** mode (not Resume/Validate/Edit) for the same unattended reason."
    moved = _mutant(without, tail, tail + " A row Execute's sizing sent back to be drafted takes step 2 only once "
                    "that sizing keeps it whole.")
    assert not _step_2_waits_for_sizing(moved)


# --- define-done.md: the exit condition does not owe the checklist before that -------------

_EXIT_BULLET_HEAD = "- **Every in-scope story** has a generated `atdd-checklist-{story_key}.md`"
_EXIT_CLAUSE = " A row Execute's sizing sent back to be drafted is not missing them until that sizing keeps it whole."
_EXIT_ORDER = "An operator-evidence AC needs no scaffold (step 2)." + _EXIT_CLAUSE + " Under `--light`"
_NOT_DONE = "In production, if any in-scope story is missing its atdd-checklist, this stage is not done"


def _exit_waits_for_sizing(define_done: str) -> bool:
    """The checklist bullet of the exit condition says the sent-back row is not missing its checklist until
    Execute's sizing keeps it whole, and the closing paragraph still keys "not done" on a story *missing* one,
    the word the clause answers."""
    exit_section = define_done[define_done.find("## Exit condition") :] if "## Exit condition" in define_done else ""
    bullet = _line(exit_section, _EXIT_BULLET_HEAD)
    return bool(bullet and bullet.count(_EXIT_ORDER) == 1 and _NOT_DONE in _flat(exit_section))


def test_the_exit_condition_owes_no_checklist_before_sizing_keeps_the_row():
    assert _exit_waits_for_sizing(DEFINE_DONE)


def test_exit_predicate_rejects_the_text_without_the_clause():
    assert not _exit_waits_for_sizing(_without(DEFINE_DONE, _EXIT_CLAUSE))


@pytest.mark.parametrize(
    ("old", "new"),
    [
        pytest.param("is not missing them until that sizing keeps it whole",
                     "is not missing them until it is drafted", id="owed-once-drafted"),
        pytest.param("is not missing them until that sizing keeps it whole",
                     "is missing them until that sizing keeps it whole", id="missing-at-once"),
        pytest.param("sent back to be drafted is not missing", "is not missing", id="any-row"),
        # The closing paragraph rekeyed on another word: "not missing" then answers nothing.
        pytest.param("is missing its atdd-checklist, this stage is not done",
                     "has no atdd-checklist, this stage is not done", id="closing-word-changed"),
    ],
)
def test_exit_predicate_rejects_a_one_clause_mutant(old, new):
    assert not _exit_waits_for_sizing(_mutant(DEFINE_DONE, old, new))


# --- the four clauses name one condition -----------------------------------------------


def test_every_clause_names_the_same_condition():
    """Execute's sizing keeping the row whole is the one condition all four clauses wait on; none of them
    waits on the draft alone."""
    for clause in (_SIZING_CLAUSE, _PRE_CLAUSE, _PER_STORY_CLAUSE, _EXIT_CLAUSE):
        assert re.search(r"\bkeeps? it whole\b|\bkept it whole\b", clause), clause
    for text in (EXECUTE, DEFINE_DONE):
        flat = _flat(text)
        assert flat.count("until it is drafted") == 0, "a clause waits on the draft alone"
        assert flat.count(_PRE_EDIT_PARENTHETICAL) == 0, "the ATDD run is back ahead of sizing, as 8.1.2 had it"
