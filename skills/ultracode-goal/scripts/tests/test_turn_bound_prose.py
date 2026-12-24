"""Prose contract over the turn bound: who can start `/goal`, and what the count sees.

A real run showed that the conductor never starts `/goal`. It is a built-in slash
command with no tool surface, so an attended session, a `-H` session and a
`drive_epic.py` spawn all run without one unless the operator starts it, and then
on the operator's own condition. Yet the references and docs called the
in-condition "…or stop after N turns" clause "the real bound". The turn count the
Stop hook records is the only one every session keeps, and it advances once per
response, so it cannot see re-loops spent inside a single response.

That count is a record: no resume, re-loop, gate or sizing rule reads it, which
`test_no_turn_escalation` checks over every stage text that names it.

The hook books each response to the story `.current-story` names, so the order
of a decomposed child's ATDD run against its step 0 decides whose count it
spends (#193): it runs right after that step 0, never before it.

Each predicate is checked against the live text and, as its anti-vacuous twin,
against a single-clause mutant or the pre-edit wording it must reject.
Stdlib + pytest only.
"""

import hashlib
import re
from pathlib import Path

import pytest

_SKILL_ROOT = Path(__file__).resolve().parents[2]
_REPO = _SKILL_ROOT.parents[1]
_EXECUTE = _SKILL_ROOT / "references" / "execute.md"
_PREFLIGHT = _SKILL_ROOT / "references" / "preflight.md"
_FINALIZE = _SKILL_ROOT / "references" / "finalize.md"

# Wording that stated the `/goal` turn clause as the active bound, `/goal` as what
# drives Execute or a primitive the run composes, the turn count as a cap, or one
# commit per story where a story now lands two. Matched case-insensitively.
_RETIRED = (
    "the turn clause inside the condition is the real bound",
    "wrap the loop in a single `/goal`",
    "what the `/goal` driver reads to pace itself",
    "after `/goal` returns",
    "the real in-loop bound",
    "primary runaway guard",
    "enforced inside the `/goal` condition",
    "the hard bounds are the in-condition turn clause",
    "the loop is wrapped in a single `/goal`",
    "the `/goal` loop drives execution",
    "the `/goal` evaluator that drives execution",
    "the `/goal` loop that drives execute",
    "paced by claude code's `/goal` evaluator",
    "encoded in the `/goal` condition and enforced at the gate",
    "it is also that loop's condition",
    "the same number `run-status.json` reports",
    "the bound that holds in every session",
    "worst-case envelope",
    "turns consumed vs",
    "composes `/goal`",
    "`/goal`, auto mode, auto memory, hooks, and git branches, the primitives ucg composes",
    "primitives: `/goal`, dynamic workflows",
    "one commit per green story",
    "worst-case turn envelope",
    "is one git commit on",
    "primitives (`/goal`,",
    "primitives — `/goal`",
    "primitives (/goal,",
    "goal mode",
    "a turn cap the stop hook counts",
)

# Paraphrases of the retired wording, each carrying its phrase verbatim, so the
# twin below proves every phrase in the list matches real old prose. Three of
# them ("it is also that loop's condition", "the same number `run-status.json`
# reports", "the bound that holds in every session") come from a first draft of
# this fix that a review rejected, not from main.
_PRE_EDIT = (
    "Wrap the loop in a single `/goal` whose condition is under 4000 characters. "
    "A Stop hook cannot force `/goal` to halt mid-condition, so the turn clause inside "
    "the condition is the real bound. This printed evidence is what keeps the run "
    "judgeable mid-flight and what the `/goal` driver reads to pace itself. "
    "Execute is the sole promoter of that markdown, after `/goal` returns, read any marker.",
    "the in-condition \"stop after N turns\" clause inside the `/goal` condition (the real "
    "in-loop bound). Today the in-`/goal`-condition turn cap is the primary runaway guard.",
    "The per-story turn ceiling is the skill's own, enforced inside the `/goal` condition "
    "and the budget_stop.py Stop hook.",
    "So at this layer the ceiling is advisory; the hard bounds are the in-condition turn "
    "clause and the gate re-loop budget.",
    "The loop is wrapped in a single `/goal` whose condition encodes the Definition-of-Done.",
    "Claude Code primitives: the `/goal` loop drives execution. The `/goal` evaluator that "
    "drives execution can only see what the run surfaces.",
    "The `/goal` loop that drives Execute ends with an evaluator confirming the condition.",
    "The per-story loop is paced by Claude Code's `/goal` evaluator (an LLM). UCG's is a "
    "turn cap, encoded in the `/goal` condition and enforced at the gate.",
    "when the operator did start a `/goal`, it is also that loop's condition. The bound that "
    "holds in every session is the turn count (the same number `run-status.json` reports).",
    "- **Worst-case envelope:** up to `story count × {workflow.max_turns_per_story}` turns. "
    "- Turns consumed vs `{workflow.max_turns_per_story}`.",
    "UCG composes `/goal`, Auto Mode, Auto Memory, and runtime hooks. | `/goal`, Auto Mode, "
    "Auto Memory, hooks, and git branches, the primitives UCG composes |",
    "The run also depends on recent Claude Code primitives: `/goal`, dynamic workflows, and "
    "Auto Memory. The real undo is an Epic branch, one commit per green story.",
    "The briefing lists what is about to run, the worst-case turn envelope. Every green "
    "story is one git commit on an isolated epic branch. Composing Claude Code primitives "
    "(`/goal`, Auto Mode). It composes Claude Code primitives — `/goal`, Auto Mode. Claude "
    "Code primitives (/goal, Auto Mode). Supercharges BMAD with Claude Code Goal Mode. "
    "UCG's is a turn cap the Stop hook counts.",
)

_SURFACES = (
    _EXECUTE,
    _PREFLIGHT,
    _FINALIZE,
    _SKILL_ROOT / "scripts" / "hooks" / "budget_stop.py",
    _SKILL_ROOT / "scripts" / "drive_epic.py",
    _REPO / "docs" / "architecture.md",
    _REPO / "docs" / "troubleshooting.md",
    _REPO / "docs" / "why-ultracode-goal.md",
    _REPO / "docs" / "how-it-works.md",
    _REPO / "docs" / "comparison.md",
    _REPO / "docs" / "gate-model.md",
    _REPO / "ROADMAP.md",
    _REPO / "README.md",
    _REPO / "docs" / "getting-started.md",
    _REPO / "docs" / "index.md",
    _SKILL_ROOT / "SKILL.md",
    _SKILL_ROOT / "assets" / "module.yaml",
    _REPO / ".claude-plugin" / "marketplace.json",
    _REPO / "tools" / "cli" / "lib" / "platform-codes.yaml",
    _REPO / "tools" / "cli" / "lib" / "ui.js",
)


def _execute() -> str:
    return _EXECUTE.read_text(encoding="utf-8")


def _states_the_count_honestly(text: str) -> bool:
    return bool(
        re.search(r"The conductor cannot start `/goal` itself", text)
        and re.search(r"`\{workflow\.implementation_artifacts\}/\.budget-<story_id>\.json`", text)
        and re.search(r"cannot see re-loops spent inside a single response", text)
        and re.search(
            r"The count is a record: .* no story start, resume, re-loop or gate reads either number to decide anything\.",
            text,
        )
        and not re.search(r"\*\*Before a story's step 0\*\*|\*\*Before each re-loop\*\*|or stop after", text)
    )


def test_execute_states_what_the_turn_count_can_and_cannot_see():
    assert _states_the_count_honestly(_execute())


@pytest.mark.parametrize(
    "clause",
    [
        "cannot see re-loops spent inside a single response",
        "The count is a record: ",
        "no story start, resume, re-loop or gate reads either number to decide anything.",
    ],
)
def test_turn_count_predicate_rejects_a_single_dropped_clause(clause):
    mutant = _execute().replace(clause, "")
    assert mutant != _execute(), "the mutant must actually change the text"
    assert not _states_the_count_honestly(mutant)


def test_the_retired_bound_claims_stay_out_of_every_surface():
    for surface in _SURFACES:
        text = surface.read_text(encoding="utf-8").lower()
        for phrase in _RETIRED:
            assert phrase not in text, f"{surface.name} still says {phrase!r}"


def test_every_retired_phrase_matches_the_pre_edit_wording():
    """Twin of the check above: each phrase really catches the old sentence."""
    old = " ".join(_PRE_EDIT).lower()
    for phrase in _RETIRED:
        assert phrase in old, phrase


_WHO_CAN_START = re.compile(r"conductor cannot (start one|start `/goal`)")


def test_the_docs_say_who_can_start_goal():
    for name in ("architecture.md", "troubleshooting.md", "why-ultracode-goal.md", "how-it-works.md"):
        text = (_REPO / "docs" / name).read_text(encoding="utf-8")
        assert _WHO_CAN_START.search(text), name


def test_who_can_start_predicate_rejects_the_pre_edit_docs():
    assert not _WHO_CAN_START.search(" ".join(_PRE_EDIT))


@pytest.mark.parametrize(
    "point",
    [
        pytest.param("**Before a story's step 0**, read it.", id="seeded-read-at-a-story-start"),
        pytest.param("**Before each re-loop**, read it.", id="seeded-read-at-a-re-loop"),
        pytest.param("Include the literal escape: or stop after 60 turns.", id="seeded-the-escape-clause"),
    ],
)
def test_turn_count_predicate_rejects_a_point_that_reads_it(point):
    assert not _states_the_count_honestly(_execute() + "\n" + point + "\n")


_BRIEFING_PRE_EDIT = Path(__file__).resolve().parent / "fixtures" / "preflight_briefing_five_bullets.md"


def _states_the_turns_honestly(text: str) -> bool:
    return bool(
        re.search(
            r"\*\*Turns:\*\* recorded per story as the Stop hook counts them \(one per response\), beside "
            r"`\{workflow\.max_turns_per_story\}`\.",
            text,
        )
        and re.search(r"Nothing stops at that number, and it caps neither time nor cost\.", text)
    )


def test_the_briefing_states_the_turns_as_a_record():
    assert _states_the_turns_honestly(_PREFLIGHT.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "clause",
    ["as the Stop hook counts them (one per response)", "Nothing stops at that number, and it caps neither time nor cost."],
)
def test_turns_predicate_rejects_a_single_dropped_clause(clause):
    live = _PREFLIGHT.read_text(encoding="utf-8")
    mutant = live.replace(clause, "")
    assert mutant != live, "the mutant must actually change the text"
    assert not _states_the_turns_honestly(mutant)


def test_turns_predicate_rejects_the_pre_edit_briefing():
    """Twin: the shipped five-bullet briefing, captured before any edit, fails it."""
    assert not _states_the_turns_honestly(_BRIEFING_PRE_EDIT.read_text(encoding="utf-8"))


_RUN_REPORT_COUNT = re.compile(
    r"Turns the Stop hook counted per story "
    r"\(`\{workflow\.implementation_artifacts\}/\.budget-<story_id>\.json`, "
    r"`0` when the hook never fired for it\)"
)


def test_the_run_report_names_the_count_it_reports():
    assert _RUN_REPORT_COUNT.search(_FINALIZE.read_text(encoding="utf-8"))


def test_run_report_predicate_rejects_the_pre_edit_line():
    """Twin: the run report captured before this edit still says "Turns consumed"."""
    pre_edit = Path(__file__).resolve().parent / "fixtures" / "finalize_no_graphify_section.md"
    text = pre_edit.read_text(encoding="utf-8")
    assert "Turns consumed vs" in text
    assert not _RUN_REPORT_COUNT.search(text)


# --- turns are recorded, and nothing is decided on them -----------------------
#
# The stage prose once stopped work on turns: a resume past the ceiling
# escalated, a re-loop past it did too, and a row was split when its criteria
# came near half of it. Turns are a record now. The scan below finds every
# sentence that touches the count, by its words and by the files that hold it,
# and the lists say which of those sentences have been read and state a record
# only (or use the word in another sense). A new or edited sentence is in no
# list, so it fails here until someone reads it.
_STAGE_PROSE = {
    "execute.md": _EXECUTE,
    "gate.md": _SKILL_ROOT / "references" / "gate.md",
    "finalize.md": _FINALIZE,
    "preflight.md": _PREFLIGHT,
    "ucg-resolve": _REPO / "skills" / "ucg-resolve" / "SKILL.md",
    "ucg-status": _REPO / "skills" / "ucg-status" / "SKILL.md",
}
_BLOCK = re.compile(r"\n\s*\n|\n(?=\s*(?:[-*] |\d+\. |\||#))")
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z`*(\"-])")
# The budgets that are not a story's: preflight's count of blockers, the time a
# check may take, a paid call, and the two fixes a backfill sweep allows.
_OTHER_BUDGETS = re.compile(
    r"`(?:mechanical_)?budget(?: == 0)?`|budget: int|\b(?:intervention|wall-clock|API) budget\b|"
    r"\bbudget (?:re-run|reflects the fixes|still N|of two fixes)\b"
)
_TOUCHES_TURNS = re.compile(
    r"(?i:\bturns?\b|\bturn-|ceiling|overr[au]n|budget|max_turns|sizing note|\bcounters?\b|\bresponses?\b"
    r"|\b(?:that|the|this) number\b|\bwake-?ups?\b"
    r"|\b(?:its|the|that|this|whose|hook's|story's|recorded|resumed|inherited) count\b)"
    r"|\.escalation-|\bStop hook|\bStops\b"
)


def _reviewed(sentence: str) -> tuple[str, str]:
    """A sentence as a list holds it: its opening, to find it by, and a digest of
    the whole of it, so a clause added inside one makes it a new sentence."""
    return sentence[:72], hashlib.sha256(sentence.encode("utf-8")).hexdigest()[:12]


def _turn_sentences(text: str) -> set[tuple[str, str]]:
    return {
        _reviewed(sentence)
        for block in _BLOCK.split(text)
        for sentence in _SENTENCE.split(" ".join(block.split()))
        if _TOUCHES_TURNS.search(_OTHER_BUDGETS.sub("", sentence))
    }


_RECORD_ONLY = {
    "execute.md": {
        # Who is armed, which story a stop is booked to, and what a resume keeps.
        ("Preconditions (asserted, not assumed): you are on the Epic branch (`{wor", "79d5bcc7fc01"),
        ("The run is the child's own work: it comes after the child's step 0 (stor", "239f94227f44"),
        ("A resume never reuses an id an earlier invocation logged: the run's reco", "d02f657737f4"),
        ("Purge nothing: step 5's marker purge and its `.current-story` delete bel", "042a3e6056f6"),
        # Sizing: criteria and tasks, and a script call that takes the number for its record.
        ("That count says what the story owes and decides no split: drive the row ", "4c488880aba5"),
        ("``` <start path> -I -S -B {skill-root}/scripts/story_sizing.py --parent ", "eb73ce2cca80"),
        ("Before the split, call it with no `--child`, `--parent` or `--record`: `", "10c8ccaeddfb"),
        ("Skip the write and both hooks keep reading whatever the file last named:", "381bdfbe5299"),
        # Another sense: what one story does to another's cases.
        ("**Two stories green only together: move the clauses in writing, never sh", "122a21084c19"),
        ("The file also survives compaction, so the evidence outlives the turn, an", "a8f5e02ff091"),
        # How a story's waits are kept few.
        ("**Waiting spends turns.** The Stop hook counts one turn per response, wh", "b28a95708a74"),
        ("A background task's notification (a background command exiting, a backgr", "df45d38b5581"),
        ("A notification that lands while a response is still working can be taken", "5478dd957b38"),
        ("- **Make each wait report once.** Start what the next step needs in one ", "ab6cef179a53"),
        ("What the run controls is how many wake-ups they cost:", "801df69ff557"),
        ("A lone subagent, such as each test review or NFR assessment you delegate", "eaf2f136e821"),
        ("Add no background wait command beside a task that already reports when i", "8b582114568c"),
        ("- **Spend a wake-up on work.** A wake-up while the next step still needs", "fd647cc16ee1"),
        ("- **Keep another story's work off this story's count.** The hook books e", "2ad1c163db0e"),
        # Another sense: stories per invocation, and an answer to a dead spawn.
        ("When the operator passed `--max-stories N`, count the stories this **inv", "1ed082440190"),
        ("**Check it at the story boundary and nowhere else.** The tempting place ", "66ead1e75441"),
        ("Once those are exhausted the driver stops, and re-spawning by hand from ", "86d90e78e1b1"),
        # What the count is, and that nothing reads it.
        ("- Name no number of turns.", "098017b448f6"),
        ("The only turn count every session keeps is the one the `budget_stop.py` ", "e39f82f81fa0"),
        ("It advances once per Stop, that is once per response the session ends, s", "6fbb06f4ca70"),
        ("It counts responses, not work: a response that only acknowledges a backg", "3ca1febe9421"),
        ("The count is a record: the heartbeat and the run report show it beside `", "9822ae991e4a"),
        ("The hook itself only records and warns (a Stop hook **cannot force `/goa", "9072250e5099"),
        ("In a single attended or `-H` session with no operator `/goal`, only the ", "9b353d09b0f5"),
        # The kind an 8.x sidecar may still carry, and the marker an earlier release's hook left.
        ("`budget-overrun` is a live `kind` and sits deliberately outside that voc", "9c9d69cdf85e"),
        ("**The turn marker is a record, and nothing promotes it.** An earlier rel", "6356ffba492c"),
        ("**Leave the markdown in place: never delete it, never rewrite it.** It i", "d3429a4a23b4"),
        # The heartbeat and the log, `max_turns` of the example among them.
        ("Log to `.decision-log.md`: each story's recorded turns, the accepted-and", "e892e6de6561"),
        ('```json {"epic": "<epic id>", "story": "<current story id>", "index": <1', "306be136d53b"),
        ("`last_reasons` and `budget_used` are machine-derived, not narrated.", "9508c0ef2195"),
        ("`budget_used` has exactly two sub-keys and no third: `turns`, copied fro", "cb36f31e0232"),
        ("There the hook keeps the ceiling the last segment launch recorded, so a ", "850b0c72a2ff"),
        ("When the prior snapshot's `budget_used.turns` and the current `.budget-<", "cd1708e067a2"),
        ("Before the Stop hook has fired for a story, no `.budget-<story>.json` ex", "714540e58943"),
        ("That is a normal early-story state, not an error: render `budget_used` a", "da0ff98bc34c"),
        ("`budget_used.turns` legitimately stays put through all of it (at `0` for", "aba1428d73dc"),
        ("The poller's liveness signal is `updated` and `phase`, never `turns` alo", "73eaef4a0da1"),
        ("Append-only, observability only: the file is never gate evidence, is rea", "e77ad4207c41"),
    },
    "gate.md": {
        # What a sweep adds to the record.
        ("The backfill belongs to this gate cycle and is not a re-loop: it writes ", "0febf9c4961f"),
        # Another sense: one verdict turned into another.
        ("Once an `escalate`, `advance` or `defer` verdict is recorded, a `reloop`", "c86a20f8e70a"),
        # Another sense: a moved criterion's number.
        ("The number is retired: no other AC is renumbered and no later AC takes i", "7d33a699f763"),
        ("A later heading of another shape for the story (`### Story <story_id>: r", "8c34ceccf471"),
    },
    "finalize.md": {
        # The run report's line and the terminal heartbeat; the rest use the word in another sense.
        ("- Turns the Stop hook counted per story (`{workflow.implementation_artif", "d2d7a4f82e21"),
        ("**The run's in-scope story ids are required, not optional.** Pass `--sto", "e99d0baef677"),
        ("This is the opposite of the gate, which fails closed, and deliberately s", "b9cfd7a5d25a"),
        ("The variable turns both off for this one command, so this step writes no", "cbc4de44658c"),
        ("Execute maintains the heartbeat `{workflow.implementation_artifacts}/run", "725c3a8d0416"),
        ("**`budget_used` does have one, so it is re-derived, never carried**: re-", "9e3502d766d5"),
        ("The terminal write is the write most likely to land after turns the last", "5cc47afc604b"),
        ("Take no other action between this section and the health check: a turn t", "fb4bb04e039e"),
    },
    "preflight.md": {
        # The resolved values a hook reads, and preflight's own counts.
        ("Pass `--workflow-values` on this call and on every re-run of it in step ", "846968fb6e05"),
        ("`budget` is the count of mechanical blockers.", "e7aa64e5f9da"),
        ("The check that launches a held segment, before the branch step, is a run", "f50a7ad0d7eb"),
        # What a purge clears and a resume keeps, and where a stop is booked.
        ("- **Purge stale run markers.** Delete any `{workflow.implementation_arti", "6bb7fd35ec3f"),
        ("**On a resume, purge nothing.** A resume re-asserts the environment rath", "dff4da24d0f0"),
        ("No stage removes it, Finalize included, so on arrival here it names whic", "ba5d0fe5940e"),
        ("Deleting it costs nothing a later step needs: step 0 writes it afresh be", "df83ff84a5f2"),
        # The Stop hook's own entry, its value, and what its failure does.
        ("- **Hooks.** The **PreToolUse** guard (`scripts/hooks/guard_pretooluse.p", "baa2a4450df1"),
        ("The guard's item carries `\"onFailure\": \"block\"` beside `\"type\"` and `\"co", "dcd78ba37079"),
        ("- budget: `{\"type\": \"command\", \"command\": \"<env> uv run '{skill-root}/sc", "8d8b0c18fba9"),
        ("The Stop budget hook carries no `onFailure`: Claude Code ignores the key", "63209639b79d"),
        ("Left unquoted, a project or skill path that holds a space (a project und", "d0797efaddc8"),
        ("- `ULTRACODE_MAX_TURNS='{workflow.max_turns_per_story}'`", "7f7bbc83cdfa"),
        ("- **Inject the hook env from the resolved scalars.** The launch arms the", "816f8b194bba"),
        ("It stands for the Stop hook too by inference: the Hooks bullet above wri", "06512a82a148"),
        ("A second call the guard does not refuse means this session does not run ", "1102333b06d6"),
        # Another sense: a setting turned on.
        ("When it fails, tell the operator which of the two is off, ask them to tu", "a38b026b6162"),
        # The launch briefing's line.
        ("- **Turns:** recorded per story as the Stop hook counts them (one per re", "fa77f795d099"),
        ("Nothing stops at that number, and it caps neither time nor cost.", "be15c1623d3b"),
    },
    "ucg-resolve": {
        ("Leave the raw `.escalation-<story_id>.md` marker alone: it is an earlier", "f321f61426a8"),
        ("**Closing a `budget-overrun` escalation leaves that story's turn counter", "68c52672c21f"),
        ("Record the operator's answer, delete only the sidecar, and leave `{workf", "417dfc3ed618"),
        # Another sense: a moved criterion's number.
        ("An AC the operator moves out of the story in writing needs no record, an", "cb100990a337"),
        # Another sense: the count of a story's failed rounds, and what restarts it.
        ("A stop they do not grant stays pending, whatever becomes of its sidecar,", "6cda1487f1b4"),
        ("### The closes that restart a story's count: `ac-amendment-close`, `plan", "eabce268ec29"),
        ("Its entry restarts the story's count of failed rounds, so the story has ", "63aa69b6b1ba"),
        ("It records nothing, and prints one JSON object whose `pending_limit_stop", "723b0293c7fe"),
        ("One of the two closes above restarts its story's count, so the call prin", "86570546d803"),
    },
    "ucg-status": {
        ("- **The `[machine-derived]` suffix is exclusive.** Only two rendered fie", "420d1a091cf7"),
        ("| budget used | turns recorded for the story, beside `max_turns_per_stor", "60f33d33f141"),
        ("An earlier release's Stop hook wrote it, and this release's writes none.", "294802fe3b20"),
        ("The marker records that the story's turns reached `max_turns_per_story`,", "903d81f7735f"),
        ("It renders under stories as `turn ceiling reached in an earlier release;", "e91c1985da9b"),
    },
}
# The one sentence that still weighs a choice by the turns it spends, kept on
# purpose: a session that cannot wait for an agent it starts runs the assessor
# itself. It ends nothing and escalates nothing.
_KEPT_EXCEPTION = {
    "gate.md": {("So does a session that cannot wait for an agent it starts, when `tea_exe", "b968fb262aba")},
}
_TURNS_LINE = (
    "- **Turns:** recorded per story as the Stop hook counts them (one per response), beside "
    "`{workflow.max_turns_per_story}`. Nothing stops at that number, and it caps neither time nor cost."
)


def _unreviewed(name: str, text: str) -> list[str]:
    """What keeps <name> from stating turns as a record only, one line each."""
    found, known = _turn_sentences(text), _RECORD_ONLY[name] | _KEPT_EXCEPTION.get(name, set())
    return sorted(
        [f"not reviewed: {opening} {digest}" for opening, digest in found - known]
        + [f"reviewed, and gone: {opening} {digest}" for opening, digest in known - found]
        + ([f"{name} still heads a line with the turn ceiling"] if re.search(r"\*\*Turn[- ]ceiling", text, re.I) else [])
    )


def _briefing(text: str) -> str:
    start = text.index("### Launch briefing (interactive only)")
    return text[start : text.index("\n## ", start)]


def _briefing_records_turns(text: str) -> bool:
    lines = _briefing(text).splitlines()
    return _TURNS_LINE in lines and not any(re.match(r"- \*\*Turn[- ]ceiling", line, re.I) for line in lines)


@pytest.mark.parametrize("name", [*_STAGE_PROSE, "the launch briefing"])
def test_no_turn_escalation(name):
    if name == "the launch briefing":
        assert _briefing_records_turns(_PREFLIGHT.read_text(encoding="utf-8"))
    else:
        assert _unreviewed(name, _STAGE_PROSE[name].read_text(encoding="utf-8")) == []


# Each rule that went, in its old words, then the same rule in words the old
# prose never used, put back into the file it left. The scan must report every
# one of them, and nothing else.
_BOUNDS = {
    "execute.md": (
        "Read the story's recorded turn count before driving it.",
        "A resumed story already at or over the ceiling escalates instead.",
        "When the count is implausible against `{workflow.max_turns_per_story}`, decompose the row.",
        "Re-loop within the turn budget or escalate.",
        "Include the literal escape: **\"…or stop after {workflow.max_turns_per_story} turns.\"**",
        "When a story's gate escalates it on the turn count, promote the marker the hook left.",
        "The turn-ceiling route writes a sidecar too.",
        "A story past sixty responses goes back to the operator.",
        "When a `.escalation-<story_id>.md` names the story, escalate it.",
        "Once its count passes the limit, park the story.",
        "Split a row the Stop hook has booked too many times.",
        "At that number the story goes back to the operator.",
        "Escalate a story after its sixtieth wake-up.",
    ),
    "gate.md": (
        "If the re-loop would exceed `{workflow.max_turns_per_story}`, treat it as `escalate` instead.",
        "Then re-run the story, **within the remaining turn budget**.",
        "Escalate with the budget exhausted on a FAIL.",
        "Re-loop within budget or escalate instead.",
        "A story over its counter takes no further cycle.",
    ),
    "finalize.md": (
        "A story that advanced past the turn ceiling gets its sizing note here.",
        "The `reloop` of a story stopped at its turn ceiling reads `escalate`.",
        "Execute may already have pinged when the gate escalated a story on its turn count.",
        "List each overrun as a blocker.",
    ),
    "preflight.md": (
        "A resume's step-0 ceiling check escalates it before it has done a single turn of work.",
        "Zeroing it would let a run evade the budget indefinitely by resuming.",
        "A story whose inherited count is too high does not launch.",
    ),
    "ucg-resolve": (
        "Closing a `budget-overrun` escalation also resets that story's turn counter.",
        "Its turn count stands, so a count already at the ceiling escalates the resume first.",
        "A story that overran is answered before any other.",
    ),
    "ucg-status": (
        "Execute promotes that marker only when the story's gate escalates it on its turn count.",
        "Report a story at its ceiling as stopped.",
        "Tell the operator how many responses the story has left.",
    ),
}


@pytest.mark.parametrize(
    ("name", "sentence"),
    [
        pytest.param(name, sentence, id=f"seeded-{name}-{number}")
        for name, sentences in _BOUNDS.items()
        for number, sentence in enumerate(sentences, 1)
    ],
)
def test_the_turn_scan_rejects_a_bound(name, sentence):
    live = _STAGE_PROSE[name].read_text(encoding="utf-8")
    opening, digest = _reviewed(sentence)
    # At the end of a paragraph, and as a paragraph of its own.
    last = live.rstrip("\n")
    for mutant in (f"{last} {sentence}\n", f"{last}\n\n{sentence}\n"):
        assert _unreviewed(name, mutant) == sorted(
            [*_unreviewed(name, live), f"not reviewed: {opening} {digest}"]
        )


# What `/ucg-status` says of the marker in words the scan does not read as turns.
_MARKER_IS_NO_ESCALATION = (
    "Say that nothing is pending for it, and leave the marker alone.",
    "A raw marker for a story the gate advanced is the same record of a count, and no escalation.",
)


def _marker_gaps(status: str) -> list[str]:
    """The sentences on the marker that the status skill lost, each read whole and once."""
    sentences = [s for block in _BLOCK.split(status) for s in _SENTENCE.split(" ".join(block.split()))]
    return [said for said in _MARKER_IS_NO_ESCALATION if sentences.count(said) != 1]


def test_the_status_skill_reads_the_marker_as_no_escalation():
    assert _marker_gaps(_STAGE_PROSE["ucg-status"].read_text(encoding="utf-8")) == []


@pytest.mark.parametrize(
    ("number", "now", "before"),
    [
        pytest.param(0, "Say that nothing is pending for it,", "Say that an escalation is pending for it,", id="seeded-pending"),
        pytest.param(0, "leave the marker alone.", "leave the marker alone, unless it is stale.", id="seeded-a-clause-added"),
        pytest.param(1, "the same record of a count, and no escalation.", "an escalation of its own.", id="seeded-an-escalation"),
        pytest.param(1, "for a story the gate advanced ", "", id="seeded-which-story-not-said"),
    ],
)
def test_the_marker_pins_reject_a_changed_sentence(number, now, before):
    flat = " ".join(_STAGE_PROSE["ucg-status"].read_text(encoding="utf-8").split())
    said = _MARKER_IS_NO_ESCALATION[number]
    assert flat.count(said) == 1 and now in said
    assert said in _marker_gaps(flat.replace(said, said.replace(now, before)))


@pytest.mark.parametrize("name", [pytest.param(name, id=f"seeded-{name}") for name in _STAGE_PROSE])
def test_the_turn_scan_rejects_an_edited_and_a_dropped_sentence(name):
    """Every sentence of every list: a clause added at its end, and its loss."""
    flat = [
        sentence
        for block in _BLOCK.split(_STAGE_PROSE[name].read_text(encoding="utf-8"))
        for sentence in _SENTENCE.split(" ".join(block.split()))
    ]
    known = _RECORD_ONLY[name] | _KEPT_EXCEPTION.get(name, set())
    live = [sentence for sentence in flat if _reviewed(sentence) in known]
    assert {_reviewed(sentence) for sentence in live} == known
    for sentence in live:
        edited = sentence[:-1] + ", and past it the story escalates" + sentence[-1]
        for replacement, report in ((edited, 2), ("", 1)):
            text = "\n\n".join(replacement if other == sentence else other for other in flat)
            assert len(_unreviewed(name, text)) == report, sentence


@pytest.mark.parametrize(
    "line",
    [
        pytest.param(
            "- **Turn ceiling:** `{workflow.max_turns_per_story}` turns per story, as the Stop hook counts them (one per "
            "response). It sizes stories; it does not cap time or cost.",
            id="seeded-the-old-line",
        ),
        pytest.param("- **Turn-ceiling rule:** a story past it escalates.", id="seeded-the-old-head-hyphenated"),
        pytest.param(_TURNS_LINE.replace("Nothing stops at that number, and it", "It"), id="seeded-no-limit-dropped"),
        pytest.param(_TURNS_LINE + " A re-loop past it escalates.", id="seeded-a-limit-added"),
        pytest.param("", id="seeded-the-line-dropped"),
    ],
)
def test_the_briefing_check_rejects_a_turn_limit(line):
    live = _PREFLIGHT.read_text(encoding="utf-8")
    assert live.count(_TURNS_LINE) == 1
    assert not _briefing_records_turns(live.replace(_TURNS_LINE, line))


def test_the_briefing_check_rejects_the_old_line_beside_the_new():
    live = _PREFLIGHT.read_text(encoding="utf-8")
    assert not _briefing_records_turns(live.replace(_TURNS_LINE, _TURNS_LINE + "\n- **Turn ceiling:** 60 turns."))


def test_the_kept_exception_is_the_wait_case_of_the_own_context_rule():
    """The exception names one sentence, inside the rule it belongs to."""
    gate = _STAGE_PROSE["gate.md"].read_text(encoding="utf-8")
    start = gate.index("**No test review and no NFR assessment is written in your own context.**")
    rule = gate[start : gate.index("\n\n", start)]
    assert _turn_sentences(rule) == _KEPT_EXCEPTION["gate.md"]


# A real run reached the ceiling on waiting: of the seven Stops a comments-only
# re-loop spent, four were wake-ups from separately reporting background agents
# (one for another story) while a sweep ran. The count is responses, so
# execute.md says how a story's waits are kept few, inside the story loop where
# the conductor reads it, and the docs say what the count includes.
_TROUBLESHOOTING = _REPO / "docs" / "troubleshooting.md"
_PRE_WAITS_EXECUTE = Path(__file__).resolve().parent / "fixtures" / "execute_pre_verification_axes.md"

_WAIT_CLAUSES = (
    r"\*\*Waiting spends turns\.\*\* The Stop hook counts one turn per response, whatever the response did\.",
    r"that lands while the session is idle starts a response of its own",
    r"\*\*Make each wait report once\.\*\*",
    r"concurrent commands as one subagent the session waits for, which runs each as its own simple command "
    r"and reports every exit status in its one reply",
    r"One compound shell command that starts them together and collects their exit statuses "
    r"\(`&`, `wait`, `\$!`, `\$\?`\) is not an option: under `scripts/drive_epic\.py`'s default spawn mode, "
    r"`acceptEdits`, with the default allowlist, Claude Code refuses it before it runs",
    r"\*\*Watch for completion, not progress\.\*\*",
    r"The hook books every Stop to the story `\.current-story` names",
    r"Start such work in that story's own loop, once its step 0 has made it current\.",
)

# The bullet once offered concurrent commands as one background command that
# starts them together and prints each exit status. Under drive_epic.py's
# default acceptEdits with the default allowlist, Claude Code refused every
# shell form of it (`&` with `$!`, subshells with `wait`, `$?` after a `;`, a
# bare `wait`), while each command alone ran. The offer must not come back.
_RETIRED_WAIT_FORM = "one background command that starts them together"
_PRE_FIX_COMMANDS_CLAUSE = (
    "concurrent commands as one background command that starts them together, waits for each and prints "
    "each one's exit status (a bare `wait` returns 0 even when a job failed)"
)


def _story_loop(text: str) -> str:
    start = text.index("### The story loop")
    return text[start : text.index("### The per-invocation work bound", start)]


def _states_that_waits_spend_turns(text: str) -> bool:
    try:
        loop = _story_loop(text)
    except ValueError:
        return False
    if _RETIRED_WAIT_FORM in loop:
        return False
    return all(re.search(c, loop) for c in _WAIT_CLAUSES) and bool(
        re.search(
            r"It counts responses, not work: a response that only acknowledges a background task's "
            r"notification counts the same as one that edits code",
            text,
        )
    )


def test_execute_says_waiting_spends_turns():
    assert _states_that_waits_spend_turns(_execute())


@pytest.mark.parametrize(
    "clause",
    [
        "whatever the response did.",
        "that lands while the session is idle starts a response of its own",
        "**Make each wait report once.**",
        "which runs each as its own simple command and reports every exit status in its one reply",
        "(`&`, `wait`, `$!`, `$?`) is not an option",
        "Claude Code refuses it before it runs",
        "**Watch for completion, not progress.**",
        "The hook books every Stop to the story `.current-story` names",
        "in that story's own loop, once its step 0 has made it current.",
        "It counts responses, not work: ",
    ],
)
def test_waits_predicate_rejects_a_single_dropped_clause(clause):
    mutant = _execute().replace(clause, "")
    assert mutant != _execute(), "the mutant must actually change the text"
    assert not _states_that_waits_spend_turns(mutant)


def test_waits_predicate_rejects_the_paragraph_outside_the_story_loop():
    live = _execute()
    start = live.index("**Waiting spends turns.**")
    end = live.index("\n### The per-invocation work bound", start)
    moved = live[:start] + live[end:] + "\n" + live[start:end]
    assert not _states_that_waits_spend_turns(moved)


def test_waits_predicate_rejects_an_execute_without_it():
    """Twin: an older shipped execute.md, captured before this edit, fails it."""
    assert not _states_that_waits_spend_turns(_PRE_WAITS_EXECUTE.read_text(encoding="utf-8"))


def test_waits_predicate_rejects_the_compound_command_offer():
    """Twin: the bullet as first written, offering the one background command
    the default spawn mode refuses, fails it, and so does that offer added back
    beside the subagent form."""
    live = _execute()
    new_clause = (
        "concurrent commands as one subagent the session waits for, which runs each as its own simple command "
        "and reports every exit status in its one reply"
    )
    assert new_clause in live
    assert not _states_that_waits_spend_turns(live.replace(new_clause, _PRE_FIX_COMMANDS_CLAUSE))
    both = live.replace(new_clause, new_clause + ", or " + _PRE_FIX_COMMANDS_CLAUSE)
    assert not _states_that_waits_spend_turns(both)


_TROUBLE_WAITS = re.compile(
    r"It counts responses, not work: a background task's notification that lands while the session is idle "
    r"starts a response of its own, which counts the same as one that edits code"
)


def _budget_section(text: str) -> str:
    start = text.index("## Budget exhausted mid-story")
    return text[start : text.index("\n## ", start + 1)]


def test_troubleshooting_says_waits_spend_the_count():
    assert _TROUBLE_WAITS.search(_budget_section(_TROUBLESHOOTING.read_text(encoding="utf-8")))


def test_troubleshooting_predicate_rejects_the_section_without_it():
    section = _budget_section(_TROUBLESHOOTING.read_text(encoding="utf-8"))
    start = section.index(" It counts responses, not work:")
    end = section.index("while a story is current.", start) + len("while a story is current.")
    assert not _TROUBLE_WAITS.search(section[:start] + section[end:])


# Issue 269 read a run's high counts as workflow agents' stops. A hook an 8.x
# release armed books the stops of every session that runs it to the current
# story, one a 9.0.0 launch armed those of the run's own session, and what the
# troubleshooting guide did not say is what that takes in besides the story's
# work: each response of the conductor, report-backs included, and, for an 8.x
# hook, the stops of any other session that runs it. The section now says so, and
# what to do about each. It says nothing of whether an agent's own finish
# reaches the hook.
_TROUBLE_COUNT_PARTS = (
    "**What the count includes.** On a repository a 9.0.0 launch pinned, whose hooks start in the kernel start form, the hook "
    "counts only the stops of the run's own session, and books them to the story `.current-story` names.",
    "A hook an 8.x release armed books the stops of every session that runs it, not only the conductor's",
    "**Every response of the conductor.** Each report-back of a workflow or a background task that lands while "
    "the session is idle starts a response, and that response ends in a stop the hook counts.",
    "**Where an 8.x release armed the hook, the stops of any other Claude Code session on the project while a story is current.**",
    "A second window counts, and so does a session that an agent or a skill starts as its own process",
    "every session that loads that file runs it and books its stops to the current story",
    "**What you do.**",
    "For an Epic whose stages run as workflows, raise `max_turns_per_story`",
    "Set it before the Epic's preflight, which writes the ceiling into the hook's command.",
    "Where an 8.x release armed the hooks, keep other Claude Code sessions on the project closed while a story is current.",
    "Close a `budget-overrun` escalation with `/ucg-resolve`. Closing it leaves that story's turn counter alone",
)


def _says_what_the_count_includes(section: str) -> bool:
    flat = " ".join(section.split())
    return all(part in flat for part in _TROUBLE_COUNT_PARTS)


def test_troubleshooting_says_what_the_count_includes_and_what_to_do():
    assert _says_what_the_count_includes(_budget_section(_TROUBLESHOOTING.read_text(encoding="utf-8")))


def test_count_includes_predicate_rejects_the_section_before_it():
    """Twin: the section as 8.0.0 shipped it, which ends at its limitation
    paragraph, fails the predicate."""
    section = _budget_section(_TROUBLESHOOTING.read_text(encoding="utf-8"))
    cut = section.index("**What the count includes.**")
    assert not _says_what_the_count_includes(section[:cut])


@pytest.mark.parametrize("drop", _TROUBLE_COUNT_PARTS)
def test_count_includes_predicate_rejects_a_dropped_part(drop):
    section = _budget_section(_TROUBLESHOOTING.read_text(encoding="utf-8"))
    flat = " ".join(section.split())
    assert flat.count(drop) == 1
    assert not _says_what_the_count_includes(flat.replace(drop, ""))


# A decomposed child's ATDD run (#193). The precondition once ran it "before its
# step 0", while `.current-story` still named the story before it, so the Stop
# hook booked those turns to that story, which "Keep another story's work off
# this story's count" forbids. It now runs right after the child's step 0, which
# is never split, and before step 1.
_CHILD_ATDD_PRE_EDIT = (
    "run `bmad-testarch-atdd` scoped to that story before its step 0, or hand-establish the red phase where ATDD "
    "cannot run)"
)
_CHILD_ATDD_PRECONDITION = (
    "run `bmad-testarch-atdd` scoped to that story right after its step 0 (next paragraph), or hand-establish its red "
    "phase at step 1 where ATDD cannot run)"
)
_CHILD_ATDD_ORDER = (
    "The run is the child's own work: it comes after the child's step 0 (story loop, below) has written both the "
    "`.current-story` pointer and the child's baseline marker, and before step 1, so the Stop hook books its turns to "
    "the child."
)
_CHILD_ATDD_NO_SPLIT = (
    "Step 0 is never split around it, pointer first and baseline after: the run commits nothing and leaves `HEAD` "
    "where it was, so the baseline step 0 records is the one the child starts from either way."
)
_CHILD_ATDD_SIZING = (
    "Sizing still comes first (\"Sizing: a story too large to drive\" sizes the row ahead of step 0), so a child "
    "that is split again gets no run."
)
_CHILD_ATDD_RESUME = (
    "In production, on a stack ATDD can run on, a resume that finds the child's `.baseline-<story_id>` still owes the "
    "run, before step 1, when `atdd-checklist-<child key>.md` is absent or a `generatedTestFiles` path it lists does "
    "not exist: an interrupted run can leave either."
)
_CHILD_ATDD_WAITS = (
    "A decomposed child's ATDD run is such work: it runs after the child's own step 0, never while the story before "
    "it is current (\"A decomposed child's ATDD run\", above)."
)


def _child_atdd_follows_step_0(text: str) -> bool:
    flat = re.sub(r"\s+", " ", text)
    paragraphs = text.split("\n\n")
    try:
        at = next(i for i, p in enumerate(paragraphs) if p.startswith("Preconditions (asserted, not assumed)"))
        preconditions = paragraphs[at]
        # The precondition points at the "next paragraph", so the rule is that one.
        child = paragraphs[at + 1]
        loop = _story_loop(text)
    except (StopIteration, IndexError, ValueError):
        return False
    if not child.startswith("**A decomposed child's ATDD run**"):
        return False
    rule = " ".join((_CHILD_ATDD_ORDER, _CHILD_ATDD_NO_SPLIT, _CHILD_ATDD_SIZING, _CHILD_ATDD_RESUME))
    return bool(
        _CHILD_ATDD_PRECONDITION in preconditions
        and rule in re.sub(r"\s+", " ", child)
        and "Start such work in that story's own loop, once its step 0 has made it current. " + _CHILD_ATDD_WAITS
        in re.sub(r"\s+", " ", loop)
        # No sentence anywhere orders the run before the child's step 0.
        and not re.search(r"atdd[^.]*before (?:its|the child's) step 0", flat, re.I)
    )


def test_a_decomposed_childs_atdd_run_is_booked_to_the_child():
    assert _child_atdd_follows_step_0(_execute())


@pytest.mark.parametrize(
    ("old", "new"),
    [
        # The pre-edit wording, which ran it while the previous story was current.
        (_CHILD_ATDD_PRECONDITION, _CHILD_ATDD_PRE_EDIT),
        (" " + _CHILD_ATDD_ORDER, ""),
        ("has written both the `.current-story` pointer and the child's baseline marker, and before step 1",
         "has written the `.current-story` pointer"),
        # The workaround the report logged: the pointer before the run, the baseline after it.
        (_CHILD_ATDD_NO_SPLIT,
         "Step 0 may be split around it: write the pointer first, and the baseline after the red phase."),
        (" " + _CHILD_ATDD_SIZING, ""),
        (" " + _CHILD_ATDD_RESUME, ""),
        ("still owes the run, before step 1, when", "owes nothing more, before step 1, when"),
        # Under `--light` no checklist exists by design, so the run is owed in production only.
        ("In production, on a stack ATDD can run on, a resume", "A resume"),
        # Presence alone passes an interrupted run as complete.
        (" or a `generatedTestFiles` path it lists does not exist", ""),
        (" " + _CHILD_ATDD_WAITS, ""),
        ("it runs after the child's own step 0, never while", "it runs before the child's own step 0, while"),
    ],
)
def test_child_atdd_predicate_rejects_a_run_booked_to_another_story(old, new):
    live = re.sub(r"[ \t]+", " ", _execute())
    mutant = live.replace(old, new)
    assert mutant != live, "the mutant must actually change the text"
    assert not _child_atdd_follows_step_0(mutant)


def test_child_atdd_predicate_rejects_the_rule_away_from_its_pointer():
    """Twin: the rule moved after the resume paragraph is no longer the
    "next paragraph" the precondition points at."""
    paragraphs = _execute().split("\n\n")
    at = next(i for i, p in enumerate(paragraphs) if p.startswith("**A decomposed child's ATDD run**"))
    rule = paragraphs.pop(at)
    paragraphs.insert(at + 1, rule)
    moved = "\n\n".join(paragraphs)
    assert moved != _execute()
    assert not _child_atdd_follows_step_0(moved)
