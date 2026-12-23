"""Execute: the route for a row the operator asked to split.

Filed four separate times against one Epic, which took the decomposition path
SEVEN times and re-derived the reasoning from scratch on each, because the stage
file described no such route. The section says how a split is made. It decides
none: it once held a row against the per-story turn ceiling, and turns are a
record, so a row is driven whole unless the operator has asked for a split.

The conventions pinned here are PROPERTIES OF THE SHIPPED DRIVER, not taste, and
`test_drive_epic.py` exercises the driver side. They are asserted as prose here
because a run reads this file, not the driver.

Stdlib + pytest only.
"""

import ast
import hashlib
import re
from pathlib import Path

import pytest

_SKILL_ROOT = Path(__file__).resolve().parents[2]
_EXECUTE = _SKILL_ROOT / "references" / "execute.md"
_FINALIZE = _SKILL_ROOT / "references" / "finalize.md"
_GATE = _SKILL_ROOT / "references" / "gate.md"
_DEFINE_DONE = _SKILL_ROOT / "references" / "define-done.md"
_DRIVER = _SKILL_ROOT / "scripts" / "drive_epic.py"
_PREFLIGHT_CHECK = _SKILL_ROOT / "scripts" / "preflight_check.py"
_ESCALATIONS = _SKILL_ROOT / "scripts" / "lib" / "escalations.py"


def _sizing_section() -> str:
    text = _EXECUTE.read_text(encoding="utf-8")
    start = text.index("### Sizing: a story too large to drive")
    return text[start : text.index("\n### ", start + 1)]


_CHECKS = {
    "sizes the row BEFORE step 0 writes a marker": lambda s: bool(
        re.search(r"[Bb]efore step 0 writes any marker", s)
    ),
    "names what to count": lambda s: bool(
        re.search(r"acceptance criteria and tasks", s, re.I)
    ),
    # Nothing in the section decides a split: the count test against the turn
    # ceiling, its threshold, its tie-break and its override are gone.
    "drives the row whole unless the operator asked for a split": lambda s: bool(
        re.search(
            r"That count says what the story owes and decides no split: drive the row whole, however many criteria or "
            r"tasks it holds, unless the operator has asked for a split",
            s,
        )
    ),
    "says the sizing call's two fields decide nothing": lambda s: bool(
        re.search(r"returning `ratio` \(the criteria count over the value passed\) and `implausible` for the record", s)
        and re.search(r"Neither field asks for a split or rules one out", s)
    ),
    # #247: a row that is not a decomposed child and has no story file has no
    # criteria to count. A resume can meet one, and step 1's draft comes after
    # step 0's markers, so the section sends that row alone back to Stage 3,
    # resting on Stage 3's exit condition, which binds every profile (on a
    # non-web stack the preconditions above name nothing such a row fails).
    # "Any other" is read against the decomposed child, the one row that
    # legitimately has no story file, so the two sentences stay together.
    "sends an undrafted row alone back to Stage 3": lambda s: bool(
        re.search(
            r"A decomposed child has no story file of its own by the convention below, so its contract exists "
            r"solely as the criteria its row cites\. Any other row with no story file has not been drafted",
            s,
        )
        and re.search(r"Send that row alone back to Stage 3, never every in-scope story", s)
    ),
    "rests that route on Stage 3's exit condition, which binds every profile": lambda s: bool(
        re.search(
            r"Stage 3's exit condition, which binds every profile \(`references/define-done\.md`: "
            r"every in-scope story has a story file with clear acceptance criteria\)",
            s,
        )
    ),
    "drafts that row before step 0 and counts the draft's criteria": lambda s: bool(
        re.search(
            r"Stage 3's `ucg-create-story` drafts its story file[^.]*before step 0 writes any marker, "
            r"and the draft's criteria are then the set this section counts",
            s,
        )
    ),
    "calls decomposition a legitimate terminal": lambda s: bool(
        re.search(r"legitimate terminal for an invocation", s, re.I)
    ),
    "states that no marker is written": lambda s: bool(
        re.search(r"writes no baseline and no tests-ran marker", s, re.I)
    ),
    "orders children BEFORE the parent row": lambda s: bool(
        re.search(r"child rows BEFORE the parent row", s)
    ),
    "explains the row-order rule by pending\\[0\\] in FILE order": lambda s: bool(
        re.search(r"first not-`done` row in FILE order", s)
    ),
    "names the no-progress halt that results": lambda s: bool(
        re.search(r"halts with `no-progress`", s)
    ),
    "requires the parent row be set done": lambda s: bool(
        re.search(r"[Ss]et the parent row to `done`", s)
    ),
    "forbids editing the parent story file": lambda s: bool(
        re.search(r"[Dd]o not edit the parent story file", s)
    ),
    "says why: a second copy of the contract": lambda s: bool(
        re.search(r"second copy of the contract", s, re.I)
    ),
    "requires the AC mapping be checked mechanically": lambda s: bool(
        re.search(r"[Cc]heck that mapping mechanically", s)
    ),
    # The word alone was satisfiable by prose, and was: the section demanded a
    # mechanical check while the module shipped no tool to do it, so every
    # decomposition improvised a parser and one of them reported two false
    # double-claims. Naming the script is what makes the demand answerable.
    "names the script that performs the mechanical check": lambda s: bool(
        re.search(r"story_sizing\.py", s)
    ),
    "states that a failing check blocks the split": lambda s: bool(
        re.search(r"fixed before the child rows are written", s, re.I)
    ),
    "cites the false-double-claim that motivated it": lambda s: bool(
        re.search(r"REQ-1", s)
    ),
}


def _unmet(section: str) -> list[str]:
    return sorted(name for name, check in _CHECKS.items() if not check(section))


def test_execute_states_the_decomposition_route():
    assert _unmet(_sizing_section()) == []


def test_the_sizing_rule_claims_no_turn_per_criterion():
    """The hook counts one turn per response, whatever the response did, so a
    rule that sizes on "a turn or more per acceptance criterion" sizes on a cost
    nothing measures: drives of 9 and 13 criteria took 6 and 7 turns, and a
    3-criterion row driven step by step passed the ceiling twice over."""
    text = _EXECUTE.read_text(encoding="utf-8")
    assert "a turn or more per acceptance criterion" not in text
    assert "AC count plus task count" not in text
    assert "`load`" not in text


# Every sentence of the section that speaks of a split, a size or a whole row,
# read and found to decide no split: each says what a row owes, how a split the
# operator asked for is made, or what a record of one holds.
_SIZES_OR_SPLITS = re.compile(
    r"\bsplit|decompos|implausib|oversized|too large|\bwhole\b|child rows|\bsize[sd]?\b|sizing|threshold|tie-break", re.I
)
_REVIEWED_SIZING = {
    ("### Sizing: a story too large to drive", "415b0273bed8"),
    ("**Before step 0 writes any marker, size the row.** Count its acceptance ", "12f2d3ac9a87"),
    ("**Take that set from the ROW, not from a neighbour's prose.** The `sprin", "01ac35986623"),
    ("A decomposed child has no story file of its own by the convention below,", "fbab8a9b6181"),
    ("Send that row alone back to Stage 3, never every in-scope story: Stage 3", "6b40971c8237"),
    ("That count says what the story owes and decides no split: drive the row ", "4c488880aba5"),
    ("Nothing else in this stage covers a split the operator asked for.", "9112d37c831f"),
    ("**A decomposition writes no baseline and no tests-ran marker at all**, s", "d5366f832ed9"),
    ("**Decomposition is a legitimate terminal for an invocation**, not a fail", "e6625070fa84"),
    ("- **Insert the child rows BEFORE the parent row in `sprint-status.yaml`.", "32876d5b4079"),
    ("The parent is now a container, and its contract lives in the child rows ", "d2634aa6c01e"),
    ("Editing it to match the split creates a second copy of the contract, and", "34eaeafbe09c"),
    ("Record the split in `.decision-log.md`: the parent, the children in orde", "3b05facfa2d1"),
    ("**Check that mapping mechanically with `scripts/story_sizing.py`**, ever", "42d27cbc79d4"),
    ("One improvised for this on a real run produced two false double-claims b", "496a34eace1a"),
    ("``` <start path> -I -S -B {skill-root}/scripts/story_sizing.py --parent ", "eb73ce2cca80"),
    ("It exits 0 when the map reconciles and 1 when it does not, printing `unc", "c65cf672ee21"),
    ("Before the split, call it with no `--child`, `--parent` or `--record`: `", "10c8ccaeddfb"),
    ("That call does the sizing half only, returning `ratio` (the criteria cou", "1d924d9f0e4b"),
    ("Neither field asks for a split or rules one out, and which child owns wh", "731ff1399ad2"),
    ("**The reconciling run records the split.** With `--parent` and `--record", "723aac66cd13"),
    ("It is the only evidence of the split the Epic-level `--rollup` reads, wh", "3f1b1410c74d"),
    ("The sizing call before the split leaves both flags off, since a record n", "cd08bb5ed251"),
    ("A parent split before the record existed gets one the same way: one reco", "add6b8532f37"),
}


def _sizing_sentences(section: str) -> set[tuple[str, str]]:
    blocks = re.split(r"\n\s*\n|\n(?=\s*(?:[-*] |\d+\. |\||#))", section)
    flat = (s for block in blocks for s in re.split(r"(?<=[.!?])\s+(?=[A-Z`*(\"-])", " ".join(block.split())))
    return {(s[:72], hashlib.sha256(s.encode("utf-8")).hexdigest()[:12]) for s in flat if _SIZES_OR_SPLITS.search(s)}


def test_the_section_decides_no_split():
    assert _sizing_sentences(_sizing_section()) == _REVIEWED_SIZING


@pytest.mark.parametrize(
    "rule",
    [
        pytest.param(
            "When the count is implausible against `{workflow.max_turns_per_story}`, decompose the row.",
            id="seeded-the-count-test",
        ),
        pytest.param(
            "When the row's acceptance-criteria count reaches roughly half of the ceiling, treat the row as implausible.",
            id="seeded-the-threshold",
        ),
        pytest.param(
            "Tie-break against this Epic's own record: rows already driven cleanly versus rows already split.",
            id="seeded-the-tie-break",
        ),
        pytest.param("A row of more than thirteen criteria is two rows: split it.", id="seeded-a-count-in-other-words"),
        pytest.param("A row too large to finish goes back to the operator.", id="seeded-a-size"),
    ],
)
def test_the_sizing_list_rejects_a_rule_that_decides_a_split(rule):
    section = _sizing_section().rstrip("\n")
    for mutant in (f"{section} {rule}\n", f"{section}\n\n{rule}\n"):
        extra = _sizing_sentences(mutant) - _REVIEWED_SIZING
        assert {opening for opening, _ in extra} == {rule[:72]}


_RECORD_TURNS_FOR_THE_TIE_BREAK = (
    "per-story turn-budget outcomes (beside each gate verdict, the story's `turns` from its "
    "`.budget-<story_id>.json` against `{workflow.max_turns_per_story}`, which the sizing tie-break reads back "
    "once the story is driven)"
)
_SIZING_FRAGMENT = _SKILL_ROOT.parents[1] / "changes" / "sizing-counts-criteria.yaml"


def _says_the_tie_break_reads_turns(text: str) -> bool:
    flat = re.sub(r"\s+", " ", text)
    return any(
        claim in flat
        for claim in (
            "which the sizing tie-break reads back",
            "the tie-break now also reads the turns",
            "with the turns each one used",
        )
    )


def test_no_surface_says_the_tie_break_reads_turns():
    """The Record section and the change fragment (the CHANGELOG to be) said
    the tie-break reads a driven row's logged turns, for the very rows whose
    close reset the counter the log copies."""
    execute = _EXECUTE.read_text(encoding="utf-8")
    fragment = _SIZING_FRAGMENT.read_text(encoding="utf-8")
    assert not _says_the_tie_break_reads_turns(execute)
    assert not _says_the_tie_break_reads_turns(fragment)
    assert "reads no turn counts" in re.sub(r"\s+", " ", fragment)
    # Twins: the Record line and the fragment as b753d15 left them.
    record = execute.replace("each story's recorded turns,", _RECORD_TURNS_FOR_THE_TIE_BREAK + ",", 1)
    assert record != execute
    assert _says_the_tie_break_reads_turns(record)
    old_fragment = fragment.replace(
        "and the tie-break reads no turn counts:",
        "and the tie-break now also reads the turns this Epic's driven rows used:",
        1,
    )
    assert old_fragment != fragment
    assert _says_the_tie_break_reads_turns(old_fragment)


def test_the_route_precedes_the_loop_it_is_an_alternative_to():
    """A sizing rule placed after the loop is a rule nobody reaches in time."""
    text = _EXECUTE.read_text(encoding="utf-8")
    assert text.index("### Sizing: a story too large to drive") < text.index("\n0. "), (
        "the sizing section must come before step 0"
    )


def test_step_1_drafts_no_missing_story_file():
    """#247: "`ucg-create-story` (if not already current)" read as drafting a
    row's missing story file at step 1, after step 0 had written the
    `.current-story` pointer and the baseline marker, leaving a baseline behind
    a story sizing might then decompose. Step 1 now refines the file Stage 3
    drafted and points a missing one back at sizing's route."""
    text = _EXECUTE.read_text(encoding="utf-8")
    step1 = next(ln for ln in text.splitlines() if ln.startswith("1. `ucg-create-story`"))
    assert "`ucg-create-story` (if not already current)" not in step1
    assert "as a refinement of the story file Stage 3 drafted" in step1
    assert (
        "never to draft a missing one: sizing, above, sends a row with no story file back to Stage 3 before step 0"
        in step1
    )


def test_the_exit_condition_the_sizing_route_cites_is_stage_3s():
    """The sizing route for an undrafted row rests on define-done.md's exit
    condition, so that condition must still say what the route quotes, for
    every profile."""
    text = _DEFINE_DONE.read_text(encoding="utf-8")
    start = text.index("## Exit condition")
    end = text.find("\n## ", start + 1)
    exit_condition = text[start:] if end == -1 else text[start:end]
    bullet = (
        "- **Every in-scope story** has a story file with clear acceptance criteria. A recorded decomposed child, "
        "which has none of its own, meets this through its parent's story file, which holds the parent ACs it claims."
    )
    assert bullet in exit_condition.splitlines()


def test_the_checks_are_anchored_to_the_sizing_section():
    """Locality: the same words elsewhere in the file must not satisfy them.

    Without this the checks are file-wide greps, and prose relocated out of the
    section would keep them green - the defect found in the previous batch.
    """
    text = _EXECUTE.read_text(encoding="utf-8")
    section = _sizing_section()
    without = text.replace(section, "### Sizing: a story too large to drive\n\n")
    assert sorted(_unmet(without)) == sorted(_CHECKS), (
        "these checks pass on a file whose sizing section was emptied, so they "
        "are searching the wrong text"
    )


def test_the_terminal_is_representable_and_named():
    """Durable work with no row advanced must be sayable, not improvised."""
    text = _EXECUTE.read_text(encoding="utf-8")
    assert re.search(r"durable work and advanced no row", text, re.I)
    for kind in ('"story-decomposed"', '"defined-not-driven"'):
        assert kind in text, f"the sidecar kind {kind} is not named"
    # It is `blocked`, and the reason it cannot be `complete` is stated.
    assert re.search(r"no story reached a Stage-5 verdict", text)
    assert re.search(r"indistinguishable in the envelope from a run that drove", text, re.I)


def _handoff_kinds(script: Path) -> set[str]:
    """The `HANDOFF_KINDS` of `script`, read from its source rather than from a list here.

    A list written in this file passed while the driver gained a kind the doc
    never named: the regex only looked for the kinds it already knew.
    """
    tree = ast.parse(script.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "HANDOFF_KINDS" for t in node.targets
        ):
            call = node.value
            assert isinstance(call, ast.Call) and call.func.id == "frozenset"
            return set(ast.literal_eval(call.args[0]))
    raise AssertionError(f"{script.name} defines no HANDOFF_KINDS")


def _driver_handoff_kinds() -> set[str]:
    return _handoff_kinds(_DRIVER)


def test_the_handoff_kinds_agree_with_the_driver():
    """The doc and the driver must name the SAME kinds, or the branch never fires."""
    text = _EXECUTE.read_text(encoding="utf-8")
    in_driver = _driver_handoff_kinds()
    assert in_driver == {"story-decomposed", "defined-not-driven", "operator-evidence-owed"}
    undocumented = sorted(k for k in in_driver if not re.search(rf"[`\"]{re.escape(k)}[`\"]", text))
    assert undocumented == [], f"execute.md does not name the handoff kind(s) {undocumented}"
    # The gate writes the third kind, so the gate names it too.
    assert "`operator-evidence-owed`" in _GATE.read_text(encoding="utf-8")


def test_a_resume_stops_on_every_open_sidecar_but_the_two_handoffs():
    """The resume manifest routes the two handoffs whose work the next
    invocation picks up (`story-decomposed`, `defined-not-driven`) as `handoff`,
    and every other open sidecar as `decision-pending`. `operator-evidence-owed`
    is a handoff to the driver, but not to a resume: re-driving the story cannot
    record the evidence an operator owes, so the resume stops until
    `/ucg-resolve` closes it.

    The manifest takes its sidecar reader, and so the kinds, from
    `lib/escalations.py`, and names none of them itself."""
    manifest = _PREFLIGHT_CHECK.read_text(encoding="utf-8")
    assert re.search(r"^from lib\.escalations import .*\bescalation_of as _escalation_of\b", manifest, re.M)
    assert re.findall(r'"(story-decomposed|defined-not-driven|operator-evidence-owed)"', manifest) == []
    exempt = _handoff_kinds(_ESCALATIONS)
    assert exempt == {"story-decomposed", "defined-not-driven"}
    assert exempt < _driver_handoff_kinds()


def test_finalize_names_the_handoff_as_a_terminal_route():
    text = _FINALIZE.read_text(encoding="utf-8")
    assert re.search(r"advanced \*\*no row at all\*\*", text)
    assert re.search(r"reached by one of five routes", text), (
        "the route count must move with the route, or the enumeration lies"
    )
    # And the trap: it resembles the work bound but emits the other status.
    assert re.search(r"a handoff took \*\*zero\*\*", text)
