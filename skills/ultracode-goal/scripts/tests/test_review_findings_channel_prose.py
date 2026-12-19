#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Prose contract for the findings that pass between a run and its dev step, both ways (#333).

To the dev step: on a re-loop, Execute's step 1 handed `review_findings` only to
a decomposed child's `ucg-dev-story`. A story with a file got them only where a
review had written them into that file, and once every task was checked the
skill's task check went straight to completion, so a re-loop's findings could
close unread. Step 1 now hands them to every story's dev step, less each one
the re-loop's log entry names as prescribed, and the skill takes them for a
story with a file: at its task check (step 1), among the pending review items
(step 3), in the Dev Agent Record (step 8) and before completion (step 9).

The gaps the cycle's trace leaves on the story's criteria go with them, each one
an item like a finding: on a gate FAIL with clean reviews nothing else names the
open criterion. So do the two things the gate's `reloop` route counts among a
re-loop's findings beside these: the red that ended a cycle before trace, where no
review ran, and the open `gate-gap:` lines. Both are named by reference to that
route, which says which lines count. The verdict's reasons go along as context
and are no item, since a score that a prescribed finding holds down could never
be resolved; that red is the one exception, as it stands in a reason alone. A
finding already parked on the deferred-work ledger is left out, so no row stays
open for something that was fixed, unless it is behind the production signal that
failed: Execute parks every non-critical finding of a test review, those that hold
its score under the bar among them, and without them the re-loop has nothing to
fix.

From the dev step: a non-critical defect it finds outside the story's own
changes, in code an earlier story committed, reached only the run report, where
no later run reads it. The skill now lists it in its completion notes and fixes
none, Execute parks each one, and the deferred-work ledger's schema names the
`source` `dev` for it.

The skill's license file lists what UCG changed from upstream, the findings
input and that list among them.

A decomposed child has no story file, so each action that writes one keeps its
guard. The list of those actions and the reader of a guard are the ones
`test_story_skills.py` holds, loaded from there.

Each check is run on the live text and on one-clause mutants it must reject.
Stated limit: this is a presence proof over prose. It shows the instruction is
in the file, not that an executor obeys it.

Stdlib + pytest only.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
_SKILLS = _TESTS.parents[2]
_FILES = {
    "execute": _SKILLS / "ultracode-goal" / "references" / "execute.md",
    "gate": _SKILLS / "ultracode-goal" / "references" / "gate.md",
    "dev": _SKILLS / "ucg-dev-story" / "SKILL.md",
    "license": _SKILLS / "ucg-dev-story" / "LICENSE.md",
}
_NOT_A_CHILD = "{{parent_story_path}} is not provided"
_GIVEN = "{{review_findings}} is given AND " + _NOT_A_CHILD


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _live() -> dict[str, str]:
    return {name: _flat(path.read_text(encoding="utf-8")) for name, path in _FILES.items()}


def _story_skills():
    """The baseline's own test of a decomposed child, for its list of actions and its reader of a guard."""
    spec = importlib.util.spec_from_file_location("story_skills_contract", _TESTS / "test_story_skills.py")
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


def _workflow(dev: str) -> str:
    return dev[dev.index("<workflow>") :]


def _step(dev: str, number: int) -> str:
    workflow = _workflow(dev)
    start = workflow.index(f'<step n="{number}"')
    return workflow[start : workflow.index("</step>", start)]


def _guarded(dev: str, action: str, guard: str) -> bool:
    """`action` stands once in the workflow, and `guard` is the condition of the innermost check or action that
    holds it."""
    workflow = _workflow(dev)
    at = workflow.find(action)
    return at != -1 and workflow.count(action) == 1 and _story_skills()._guard_of(workflow, at) == guard


# --- to the dev step ---------------------------------------------------------------------

_CHILD_HANDED = "On a re-loop, also hand it `review_findings`"
_EVERY_STORY = (
    "A story with a file gets its cycle's findings too: on a re-loop, hand its `ucg-dev-story` the same "
    "`review_findings`, less the same prescribed and parked ones, beside its story path."
)
# What both sides say of the input: what is an item, what is left out, and what is context.
_RED, _LINES = " the red that ended a cycle before trace", " the `gate-gap:` lines"
_GAPS = "the findings of that cycle's reviews, the gaps its trace leaves on {},"
_THE_ROUTES = f" and{_RED} and{_LINES}, where {{}} counts them among that re-loop's findings, each one an item to work through, less"
_PARKED = " and each one already parked on the deferred-work ledger"
_BEHIND = (
    ", unless it is behind the production signal that failed (a violation the failed test review deducts for, a criterion "
    "the failed NFR assessment rates `FAIL`): that one is handed on, parked or not, unless it is prescribed"
)
_RED_APART = ", that red apart"
_RUNS_GATE = "the run's gate"
_CONTEXT = f"of the gate verdict that sent the {{}} back, as context: a reason is no item{_RED_APART}."
_AN_ITEM = "Where a step says finding, it means such an item, a gap included."


def _execute_hands_every_story(text: dict[str, str]) -> bool:
    execute = text["execute"]
    rule = execute[execute.index("**For a decomposed child row, skip `ucg-create-story` entirely**") :]
    child, every = rule.find(_CHILD_HANDED), rule.find(_EVERY_STORY)
    prescribed = rule.find("less each one the re-loop's `.decision-log.md` entry names as prescribed")
    return -1 < child < prescribed < every < rule.index("**On a stack where Stage 3 could not generate")


def _descriptions(text: dict[str, str]) -> list[tuple[str, str, str, str]]:
    """Each place that says what a re-loop hands on: its text, whose criteria its gaps lie on, whom it names, and what
    it calls the gate's `reloop` route."""
    execute, dev = text["execute"], text["dev"]
    handed = execute[execute.index("`review_findings`") : execute.index("A story with a file gets its cycle's findings too")]
    inputs = re.findall(r"- `\{\{review_findings\}\}`: on a re-loop only, .*?(?= When (?:`\{\{parent_story_path\}\}`|it) is provided)", dev)
    assert len(inputs) == 2, "the skill describes its input for a decomposed child and for a story with a file"
    return [
        (handed, "criteria the story builds", "child", "the `reloop` route in `references/gate.md`"),
        (inputs[0], "the claimed ACs", "child", _RUNS_GATE),
        (inputs[1], "criteria the story builds", "story", _RUNS_GATE),
    ]


def _the_traces_gaps_are_items(text: dict[str, str]) -> bool:
    described = _descriptions(text)
    return all(_GAPS.format(criteria) in place for place, criteria, *_ in described) and all(
        place.endswith(_AN_ITEM) for place, *_ in described[1:]
    )


def _what_else_the_route_counts_is_an_item(text: dict[str, str]) -> bool:
    """The red and the lines, where the gate's own route counts them, which is what says which of the lines do."""
    return all(
        _GAPS.format(criteria) + _THE_ROUTES.format(route) in place for place, criteria, _, route in _descriptions(text)
    ) and "with its red and every open `gate-gap:` line of its cycle that is neither" in text["gate"]


def _a_reason_is_context(text: dict[str, str]) -> bool:
    return all(_CONTEXT.format(whom) in place and place.count("reasons") == 1 for place, _, whom, _ in _descriptions(text))


def _a_parked_finding_is_left_out(text: dict[str, str]) -> bool:
    return all(_PARKED in place for place, *_ in _descriptions(text)) and _EVERY_STORY in text["execute"]


def _a_parked_finding_behind_the_failed_signal_is_handed_on(text: dict[str, str]) -> bool:
    return all(f"{_PARKED}{_BEHIND}." in place for place, *_ in _descriptions(text))


_INPUT = (
    "- `{{review_findings}}`: on a re-loop only, "
    + _GAPS.format("criteria the story builds")
    + _THE_ROUTES.format(_RUNS_GATE)
    + f" each one the run's log names as prescribed by an acceptance criterion{_PARKED}{_BEHIND}. The run leaves the "
    "prescribed ones unfixed, since a fix would break the criterion."
)
_WORKS_THROUGH = (
    "Each finding is a review follow-up: steps 5 to 8 work through it as through a task, beside the review items the "
    "story file holds, and step 1 goes to completion only when no task is open and no finding was given."
)
_RECORDS = (
    "Step 8 names each resolved finding and its fix in the Dev Agent Record, and step 9 checks that every one is "
    "resolved. A finding has no checkbox in the story file: add none."
)


def _skill_describes_the_input_for_every_story(text: dict[str, str]) -> bool:
    dev = text["dev"]
    at = dev.find(" ## Review Findings ")
    section = dev[at : dev.find(" ## ", at + 4)] if at != -1 else ""
    return (
        "with a story path or with a decomposed child's inputs" in section
        and _INPUT in section
        and _WORKS_THROUGH in section
        and _RECORDS in section
        # Step 5 bars work no task names: a finding is the one exception.
        and "not mapped to a specific task/subtask in the story file or to a finding in {{review_findings}}<"
        in _step(dev, 5)
    )


_TASK_CHECK = (
    '<action if="no incomplete tasks AND no finding given in {{review_findings}}"> '
    '<goto step="9">Completion sequence</goto> </action>'
)


def _task_check_waits_for_the_findings(text: dict[str, str]) -> bool:
    step = _step(text["dev"], 1)
    return (
        _TASK_CHECK in step
        and step.count('<goto step="9">') == 1
        and _guarded(
            text["dev"], '<goto step="9">Completion sequence</goto>',
            "no incomplete tasks AND no finding given in {{review_findings}}",
        )
    )


_SET = "Set review_continuation = true, whether or not the story file holds a review section"
_ADD = (
    "Add each finding in {{review_findings}} to {{pending_review_items}}, beside the items the file's own review "
    "section gave"
)


def _step_3_adds_the_findings(text: dict[str, str]) -> bool:
    step = _step(text["dev"], 3)
    child = step.find('<check if="{{parent_story_path}} is provided">')
    first = step.find("<check ")
    # After the two branches on the file's own section, which set both variables: an earlier add would be lost.
    last_set = max(step.find("Store list of unchecked review items as {{pending_review_items}}"),
                   step.find("Set {{pending_review_items}} = empty"))
    return (
        child == first != -1
        and "Set review_continuation = true when {{review_findings}} is given" in step[child : step.find("</check>", child)]
        and all(_guarded(text["dev"], action, _GIVEN) for action in (_SET, _ADD))
        and -1 < last_set < step.find(_SET) < step.find(_ADD)
    )


_RECORDED = 'Add to Dev Agent Record → Completion Notes: "✅ Resolved given finding: {{description}}", with its fix'


def _step_8_records_the_fix(text: dict[str, str]) -> bool:
    step = _step(text["dev"], 8)
    guard = "the work item is a finding from {{review_findings}} AND " + _NOT_A_CHILD
    remaining = "Determine if more incomplete tasks remain, counting each finding in {{review_findings}} not yet resolved as one"
    return _RECORDED in step and _guarded(text["dev"], _RECORDED, guard) and remaining in step


_VERIFIED = (
    "Verify every finding in {{review_findings}} is resolved, its fix tested and recorded in the Dev Agent Record: go "
    "back to step 5 for one that is not"
)


def _step_9_checks_every_finding(text: dict[str, str]) -> bool:
    step = _step(text["dev"], 9)
    return (
        _guarded(text["dev"], _VERIFIED, _GIVEN)
        and -1 < step.find(_VERIFIED) < step.find("Run the full regression suite")
        # The child's own check, for a child's findings.
        and "Verify every AC in {{claimed_acs}} is implemented and tested, and every finding in {{review_findings}} "
        "resolved" in step
    )


def _story_file_actions_keep_their_guard(text: dict[str, str]) -> bool:
    contract, workflow = _story_skills(), _workflow(text["dev"])
    return all(
        workflow.count(action) == 1
        and contract._NOT_A_CHILD in contract._guard_of(workflow, workflow.index(action))
        for action in contract._STORY_FILE_ONLY
    )


# --- from the dev step --------------------------------------------------------------------

_DEV_SOURCE = (
    "`code-review` (non-critical finding), `dev` (a non-critical defect the dev step reports outside the story's own "
    "changes, in code an earlier story committed, which the run parks as a row of this source), `nfr` (non-FAIL finding),"
)


def _ledger_names_the_source_dev(text: dict[str, str]) -> bool:
    gate = text["gate"]
    schema = gate[gate.index("## Deferred-work ledger schema") :]
    bullet = schema[schema.index("- `source` ∈ ") : schema.index("- `severity` ∈ ")]
    return _DEV_SOURCE in bullet and gate.count("`dev` (") == 1


_LISTED = (
    "List in the completion notes (step 10's summary for a decomposed child) each non-critical defect found outside this "
    "story's own changes, in an earlier story's code, and fix none of them: the run parks each one"
)


def _skill_lists_an_earlier_storys_defects(text: dict[str, str]) -> bool:
    """Step 9 lists them, for every story, ahead of the story's status."""
    step = _step(text["dev"], 9)
    return f"<action>{_LISTED}</action>" in step and step.find(_LISTED) < step.find('Update the story Status to: "review"')


_PARKS = (
    "Once `ucg-dev-story` returns, append a row of `source` `dev` to `{workflow.deferred_work_path}` "
    '(`references/gate.md`, "Deferred-work ledger schema") for each non-critical defect its completion notes list in code '
    "an earlier story committed, unless an open row already holds it."
)


def _execute_parks_each_one(text: dict[str, str]) -> bool:
    execute = text["execute"]
    return execute.count(_PARKS) == 1 and execute.index(_EVERY_STORY) < execute.index(_PARKS) < execute.index(" 2. ")


# --- the license file's list of changes ---------------------------------------------------


def _license_lists_the_input(text: dict[str, str]) -> bool:
    changes = text["license"]
    changes = changes[changes.index("The changes from upstream are limited to:") : changes.index("The workflow steps are otherwise")]
    return (
        'a review-findings input (the "Review Findings" section and its routes in steps 1, 3, 5, 8 and 9), under which a '
        "story with a file works through a re-loop's findings and gaps too;" in changes
        and "an action in step 9 that lists the defects found in an earlier story's code;" in changes
    )


# --- seeded copies ------------------------------------------------------------------------


def _completes_with_findings_open(text: dict[str, str]) -> dict[str, str]:
    """A copy of the skill whose task check goes to completion on no open task, findings given or not."""
    dev, changed = re.subn(r'<action if="no incomplete tasks[^"]*">', '<action if="no incomplete tasks">', text["dev"])
    assert changed == 1
    return {**text, "dev": dev}


def _story_file_saved_for_a_child(text: dict[str, str]) -> dict[str, str]:
    """A copy of the skill whose step 8 saves a story file for a child too."""
    old = f'<action if="{_NOT_A_CHILD}">Save the story file</action>'
    assert text["dev"].count(old) == 1
    return {**text, "dev": text["dev"].replace(old, "<action>Save the story file</action>")}


@pytest.mark.parametrize(
    ("check", "seeded"),
    [
        pytest.param(_execute_hands_every_story, None, id="step-1-of-execute-hands-every-story"),
        pytest.param(_skill_describes_the_input_for_every_story, None, id="the-skill-describes-the-input"),
        pytest.param(_task_check_waits_for_the_findings, None, id="the-task-check"),
        pytest.param(_step_3_adds_the_findings, None, id="the-pending-review-items"),
        pytest.param(_step_8_records_the_fix, None, id="the-dev-agent-record"),
        pytest.param(_step_9_checks_every_finding, None, id="the-completion-check"),
        pytest.param(_ledger_names_the_source_dev, None, id="the-ledger-source-dev"),
        pytest.param(_the_traces_gaps_are_items, None, id="the-traces-gaps"),
        pytest.param(_a_reason_is_context, None, id="the-verdicts-reasons"),
        pytest.param(_a_parked_finding_is_left_out, None, id="a-parked-finding"),
        pytest.param(_a_parked_finding_behind_the_failed_signal_is_handed_on, None, id="a-parked-finding-behind-the-signal"),
        pytest.param(_what_else_the_route_counts_is_an_item, None, id="the-red-and-the-open-lines"),
        pytest.param(_skill_lists_an_earlier_storys_defects, None, id="the-dev-step-lists-defects"),
        pytest.param(_execute_parks_each_one, None, id="execute-parks-them"),
        pytest.param(_license_lists_the_input, None, id="the-license-list"),
        pytest.param(_story_file_actions_keep_their_guard, None, id="a-child-meets-no-story-file-action"),
        pytest.param(
            _task_check_waits_for_the_findings, _completes_with_findings_open,
            id="seeded-completion-with-findings-open",
        ),
        pytest.param(
            _story_file_actions_keep_their_guard, _story_file_saved_for_a_child,
            id="seeded-a-story-file-saved-for-a-child",
        ),
    ],
)
def test_findings_pass_between_the_run_and_every_dev_step(check, seeded):
    text = _live()
    if seeded is None:
        assert check(text)
    else:
        assert not check(seeded(text))


@pytest.mark.parametrize(
    ("check", "file", "old", "new"),
    [
        pytest.param(_execute_hands_every_story, "execute", _EVERY_STORY, "", id="handed-to-a-child-alone"),
        pytest.param(_execute_hands_every_story, "execute", _CHILD_HANDED, "On a re-loop, hand it `review_findings`",
                     id="the-childs-sentence-reworded"),
        pytest.param(_execute_hands_every_story, "execute", ", less the same prescribed and parked ones,", "",
                     id="a-prescribed-finding-handed-on"),
        *(
            pytest.param(check, file, old, new, id=f"{lost}-{where}")
            for where, file, criteria, whom, then in (
                ("handed-by-execute", "execute", "criteria the story builds", "child", ". Beside"),
                ("described-for-a-child", "dev", "the claimed ACs", "child", ". Beside"),
                ("described-for-a-story", "dev", "criteria the story builds", "story", ". The run leaves"),
            )
            for check, old, new, lost in (
                (_the_traces_gaps_are_items, f", the gaps its trace leaves on {criteria}, and the red", ", and the red", "gaps-not"),
                (
                    _a_reason_is_context,
                    f"of the gate verdict that sent the {whom} back, as context: a reason is no item{_RED_APART}.",
                    f"of the gate verdict that sent the {whom} back, each one an item too.",
                    "reasons-as-items",
                ),
                (
                    _a_reason_is_context,
                    f"that sent the {whom} back, as context: a reason is no item{_RED_APART}.",
                    f"that sent the {whom} back, as context: a reason is no item.",
                    "the-red-as-context",
                ),
                (
                    _what_else_the_route_counts_is_an_item,
                    f"leaves on {criteria}, and{_RED} and{_LINES}, where",
                    f"leaves on {criteria}, and{_LINES}, where",
                    "the-red-not",
                ),
                (
                    _what_else_the_route_counts_is_an_item,
                    f"leaves on {criteria}, and{_RED} and{_LINES}, where",
                    f"leaves on {criteria}, and{_RED}, where",
                    "the-open-lines-not",
                ),
                (_a_parked_finding_is_left_out, f"{_PARKED}{_BEHIND}{then}", then, "a-parked-finding"),
                (
                    _a_parked_finding_behind_the_failed_signal_is_handed_on,
                    f"{_PARKED}{_BEHIND}{then}",
                    f"{_PARKED}{then}",
                    "left-out-behind-the-failed-signal",
                ),
            )
        ),
        pytest.param(_skill_describes_the_input_for_every_story, "dev", "only when no task is open and no finding was given",
                     "once no task is open", id="step-1-told-to-complete"),
        pytest.param(_skill_describes_the_input_for_every_story, "dev", "Step 8 names each resolved finding and its fix in",
                     "Step 8 leaves each resolved finding out of", id="step-8-told-to-record-nothing"),
        pytest.param(_skill_describes_the_input_for_every_story, "dev", "step 9 checks that every one is resolved",
                     "step 9 checks none of them", id="step-9-told-to-check-nothing"),
        pytest.param(_skill_lists_an_earlier_storys_defects, "dev", f"<action>{_LISTED}</action>", "", id="no-defect-listed"),
        pytest.param(_skill_lists_an_earlier_storys_defects, "dev", ", and fix none of them: the run parks each one",
                     ", and fix each one", id="an-earlier-storys-defect-fixed"),
        pytest.param(_execute_parks_each_one, "execute", _PARKS, "", id="no-defect-parked"),
        pytest.param(_license_lists_the_input, "license", 'a review-findings input (the "Review Findings" section', "a section (",
                     id="the-input-left-out-of-the-license"),
        pytest.param(_skill_describes_the_input_for_every_story, "dev", "with a story path or with a decomposed "
                     "child's inputs: - `{{review_findings}}`", "with a decomposed child's inputs: - `{{review_findings}}`",
                     id="described-for-a-child-alone"),
        pytest.param(_task_check_waits_for_the_findings, "dev", "no incomplete tasks AND no finding given",
                     "no incomplete tasks OR no finding given", id="either-one-completes"),
        pytest.param(_step_3_adds_the_findings, "dev", f"<action>{_ADD}</action>", "", id="findings-not-added"),
        pytest.param(_step_3_adds_the_findings, "dev", f"<action>{_SET}</action>", "", id="no-continuation-set"),
        pytest.param(_step_3_adds_the_findings, "dev", "Add each finding in {{review_findings}} to "
                     "{{pending_review_items}}, beside", "Set {{pending_review_items}} to {{review_findings}}, not",
                     id="the-files-own-items-lost"),
        pytest.param(_step_8_records_the_fix, "dev", f"<action>{_RECORDED}</action>", "", id="fix-not-recorded"),
        pytest.param(_step_8_records_the_fix, "dev", ", counting each finding in {{review_findings}} not yet resolved "
                     "as one", "", id="the-loop-ends-with-findings-open"),
        pytest.param(_step_9_checks_every_finding, "dev", _VERIFIED, "Verify the tasks again", id="findings-not-checked"),
        pytest.param(_ledger_names_the_source_dev, "gate", "`dev` (a non-critical defect", "`dev` (a defect",
                     id="a-critical-defect-parked"),
        pytest.param(_ledger_names_the_source_dev, "gate", ", in code an earlier story committed,", "",
                     id="the-storys-own-code-parked"),
    ],
)
def test_the_channel_checks_reject_a_mutant(check, file, old, new):
    text = _live()
    assert check(text)
    assert text[file].count(old) == 1, "the mutant must change the one clause it names"
    assert not check({**text, file: text[file].replace(old, new)})
