#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Prose contract for the calls that open a fix round, and for the stop at the limit on failed rounds.

`preflight_check.py --assert-armed --story <id> --fix-round <loop>` counts a story's failed checks in a row and stops
the story at `max_failed_rounds`. The script counts and stops; the stage text says where a run makes the call and what
it does with the answer, and no script test reaches that. These tests hold the text to it: the launch passes the key,
the briefing shows the limit, every gate cycle leaves the entry the count reads, the `reloop` route of `gate.md` and
step 3 of `execute.md` make the call before their fix, no other passage makes one, and the stop writes its escalation.

The option, its loops, the route, the key and the escalation kind are read from the scripts, never spelled here. Each
check reads one passage, found by its own opening words. A control (a passage that makes no call) has a case beside it
whose id starts with `seeded`: a copy of the text with the call placed there, which the same check reports.

Stdlib + pytest only.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import re
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_REFERENCES = _SCRIPTS.parent / "references"
_SKILLS = _SCRIPTS.parents[1]


def _read(name: str) -> str:
    path = _SKILLS / "ucg-dev-story" / "SKILL.md" if name == "ucg-dev-story" else _REFERENCES / name
    return path.read_text(encoding="utf-8")


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _between(text: str, start: str, end: str) -> str:
    """The passage of `text` from `start` up to `end`, each found once and in that order. A passage that is gone fails."""
    text = _flat(text)
    assert text.count(start) == 1, f"the passage opens {text.count(start)} times: {start}"
    rest = text[text.index(start) :]
    assert end in rest[len(start) :], f"the passage never ends at: {end}"
    return rest[: rest.index(end, len(start))]


def _replaced(text: str, old: str, new: str) -> str:
    text = _flat(text)
    assert text.count(old) == 1, f"the copy must change the one place it names: {old}"
    return text.replace(old, new)


def _unmet(checks: dict, passage: str) -> list[str]:
    return [name for name, check in checks.items() if not check(passage)]


def _in_order(passage: str, *words: str) -> bool:
    """Each of `words` stands in the passage, one after the other."""
    at = 0
    for word in words:
        found = passage.find(word, at)
        if found == -1:
            return False
        at = found + len(word)
    return True


# --- what the scripts hold ----------------------------------------------------------


def _script(name: str):
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    spec = importlib.util.spec_from_file_location(f"failed_round_prose_{name}", _SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


def _help(module, *words: str) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out), pytest.raises(SystemExit):
        module.main([*words, "--help"])
    return _flat(out.getvalue())


_PREFLIGHT = _script("preflight_check")
_ROUTE = _PREFLIGHT._LIMIT_ROUTE
_KEY = _PREFLIGHT.ucg_records.LIMIT_KEY
_GATE_LOOP, _REVIEW_LOOP = _PREFLIGHT.ucg_records.GATE_LOOP, _PREFLIGHT.ucg_records.REVIEW_LOOP
# The option of a start that opens a fix round, as the script's own usage shows it beside the loops it takes.
[_OPTION] = set(re.findall(r"(--[a-z-]+) \{%s\}" % ",".join(_PREFLIGHT.ucg_records.FIX_ROUND_LOOPS), _help(_PREFLIGHT)))
[_AMENDMENT] = [kind for kind in _PREFLIGHT.ESCALATION_KINDS if kind.startswith("ac-amendment")]


def _call(loop: str) -> str:
    return f"`--assert-armed --story <id> {_OPTION} {loop}`"


# --- the passages -------------------------------------------------------------------

_SWEEP_NAME = '"The re-assertion sweep is one script call"'
_GENERALIZE = "take the verdict's `reasons` and the review's findings and, for each finding:"
_CAP_ONLY = "**A cap-only re-loop skips the ceremony.**"
_DOWNGRADE = "A downgrade the story's own AC prescribes is not a re-loop"
_PRESCRIBED = "A finding an AC prescribes stays unfixed on a gate FAIL too"
_FIFTH_SECOND_FORM = "- **A re-loop that ended its cycle before trace.**"
_FIFTH_END = "- **An automate pass with no verdict after it.**"


def _route(gate: str) -> str:
    """The first paragraph of the `reloop` route."""
    return _between(gate, "- **`reloop`** (gate_status FAIL", f"**{_DOWNGRADE}.**")


def _opening(gate: str) -> str:
    """What the route says before its generalize step."""
    return _between(_route(gate), "**generalize before fixing.**", _GENERALIZE)


def _step_3(execute: str) -> str:
    return _between(execute, "3. **Production profile only:**", " 4. **Commit at green**")


def _step_3_call(execute: str) -> str:
    """What step 3 says between its opening words and its two pointers."""
    return _between(_step_3(execute), "re-loop or escalate.", "Hand the test reviewer only what")


def _limit_stop(execute: str) -> str:
    """The paragraph on the route of the limit, which its callers name by its opening words."""
    execute = _flat(execute)
    found = re.search(r"\*\*A story at the limit on failed rounds stops\.\*\* .*?(?= \*\*A third case:)", execute)
    return found.group(0) if found else ""


def _names_the_call(passage: str, loop: str) -> bool:
    """The passage makes the call with the loop's own option, once, and points at the full call for the rest of it."""
    return passage.count(_OPTION) == 1 and _in_order(passage, _call(loop), _SWEEP_NAME, "with that option added")


def _keyed_on_exit_and_route(passage: str) -> bool:
    """The stop's route is taken on exit 1 with that route, both, and never on the exit code alone."""
    exits = re.findall(r"exit 1(.{0,60})", passage)
    return len(exits) == 1 and exits[0].startswith(f" with the route `{_ROUTE}`, take that route (")


def _other_failures_as_a_start(passage: str) -> bool:
    return "any other failed assertion takes the route a story start takes for it" in passage


# A copy whose call reads the exit code and not the route.
_ON_THE_EXIT_CODE_ALONE = f"on exit 1 take the route `{_ROUTE}`"


def _whole_call(loop: str, stop: str) -> str:
    return (
        f"Run {_call(loop)}, the call of {_SWEEP_NAME} with that option added: {stop} (above); any other failed "
        "assertion takes the route a story start takes for it."
    )


_CALL_CHECKS = {
    "keyed on exit 1 with the route": _keyed_on_exit_and_route,
    "any other failure as at a story start": _other_failures_as_a_start,
}


def _rejects_the_exit_code_alone(copy, passage) -> None:
    """`copy` places a call in a copy of the stage text and `passage` reads it back: the whole call passes, and the one
    that takes the stop's route on the exit code alone fails for that and nothing else."""
    whole = f"on exit 1 with the route `{_ROUTE}`, take that route"
    assert _unmet(_CALL_CHECKS, passage(copy(whole))) == []
    assert _unmet(_CALL_CHECKS, passage(copy(_ON_THE_EXIT_CODE_ALONE))) == ["keyed on exit 1 with the route"]


# --- the launch and its briefing ----------------------------------------------------


def _launch_call_passes_the_values(preflight: str) -> None:
    command = _between(preflight, "preflight_check.py --project-root {project-root} --epic <id>", "```")
    assert "--workflow-values" in command
    opens = "Pass `--workflow-values` on this call and on every re-run of it in step 2:"
    rule = _between(preflight, opens, "Any of these calls may launch")
    assert [key for key in (_KEY, "trace_output_dir") if f"(`{key}`)" not in rule] == []


_BRIEFING_CHECKS = {
    "the limit the launch printed": lambda s: f"the limit the launch printed under `{_KEY}`" in s,
    "stops before the next fix round is planned, and asks": lambda s: (
        "At the limit the story stops before its next fix round is planned, and asks" in s
    ),
    "with 3, the third in a row, from either loop, after two": lambda s: _in_order(
        s,
        "with 3, at its third failed check in a row",
        "from the gate or from the review step",
        "after two fix rounds have run",
    ),
    # A grant allows as many more as the limit, so "three" stands in the sentence that opens "with 3".
    "with 3, a grant allows three more": lambda s: bool(
        re.search(r"with 3, [^.]*, and a grant in `/ucg-resolve` then allows three more failures\.$", s)
    ),
}


def _briefing_prints_the_limit(preflight: str) -> None:
    lines = preflight[preflight.index("### Launch briefing (interactive only)") :].splitlines()
    [turns] = [number for number, line in enumerate(lines) if line.startswith("- **Turns:**")]
    assert lines[turns + 1].startswith("- **Failed rounds:** "), "the limit's line stands beside the Turns line"
    assert _unmet(_BRIEFING_CHECKS, lines[turns + 1]) == []


@pytest.mark.parametrize(
    "check",
    [
        pytest.param(_launch_call_passes_the_values, id="the-launch-call"),
        pytest.param(_briefing_prints_the_limit, id="the-briefing"),
    ],
)
def test_launch_passes_and_briefing_prints_limit(check):
    check(_read("preflight.md"))


# --- every gate cycle leaves its entry ----------------------------------------------


def test_every_gate_cycle_opens_with_gate_worktree():
    section = _between(_read("gate.md"), "## Measure the commit, not the working tree", "## Non-web stack")
    # `that add` is the call the section gives, by the script's own command.
    assert re.search(r"gate_worktree\.py add --project-root", section)
    assert "--impl-artifacts" in _help(_script("gate_worktree"), "add")
    opens = "Every gate cycle of a story opens with that `add`"
    found = [sentence for sentence in re.split(r"(?<=[.])\s", section) if sentence.startswith(opens)]
    assert len(found) == 1, "one sentence opens every gate cycle with the call"
    for clause in (
        "under `--light` as under production",
        "a cycle a red backfill sweep ends included",
        "so that each leaves its `gate-start` entry",
        "which the limit on failed rounds reads",
    ):
        assert clause in found[0], clause
    # A step that measures nothing: no worktree to measure in, and the cycle's entry all the same.
    step = _between(section, "A step that only authors an artifact from already-recorded evidence", "; the rule binds")
    assert _in_order(step, "needs no worktree to measure in", "its cycle still opens with that `add`, for its record")
    # No sentence of the file lets a cycle go without one.
    assert re.findall(r"needs? no worktree(?! to measure in)|without a (?:gate )?worktree", _flat(_read("gate.md"))) == []


# --- the reloop route ---------------------------------------------------------------


def _full_route(gate: str, execute: str) -> None:
    opening = _opening(gate)
    assert opening.startswith("**generalize before fixing.** First open the fix round: ")
    assert _names_the_call(opening, _GATE_LOOP)
    assert _unmet(_CALL_CHECKS, opening) == []
    # The route it takes is a paragraph `execute.md` holds under the name the call cites.
    assert '(`references/execute.md`, "A story at the limit on failed rounds stops")' in opening
    assert _limit_stop(execute)
    # The call, then the generalize step, then the fix.
    assert opening.endswith("Then, before any fix is written, ")
    assert _in_order(_route(gate), _call(_GATE_LOOP), _GENERALIZE, _CAP_ONLY, "Otherwise, run the fix")
    # A cap-only re-loop is told apart where the call stands, too.
    assert "a cap-only one (below) does not" in opening


def _red_backfill(gate: str, execute: str) -> None:
    assert "The re-loop of a red backfill sweep runs it as the full route does" in _opening(gate)
    # The two paragraphs that send such a re-loop here still do.
    ends = _between(gate, "**A red backfill sweep ends the cycle at a re-loop.**", "**A resume after a backfill")
    assert 'Then take the `reloop` route under "Route on the verdict"' in ends
    route = _between(gate, "**A red backfill sweep and the `gate-gap:` lines take this route", "On a `reloop` from")
    assert "takes the full route above" in route


def _resume_of_an_uncommitted_reloop(gate: str, execute: str) -> None:
    form = _between(execute, _FIFTH_SECOND_FORM, _FIFTH_END)
    makes = f"This resume makes that route's `{_OPTION} {_GATE_LOOP}` call before the generalize step: a repeat of a counted call counts nothing."
    assert makes in form
    assert form.count(_OPTION) == 1
    # The two starts that make no such call, and what each does instead.
    [said] = [sentence for sentence in re.split(r"(?<=[.])\s", form) if sentence.startswith("Two starts make no such call,")]
    assert _in_order(
        said,
        "each a plain start that goes on at the generalize step:",
        "the story's first start after a grant",
        "and the next resume once the operator has closed a stop that found no gate cycle on record",
        f"(`{_PREFLIGHT.ucg_records.NO_GATE_CYCLE_STOP}`)",
        "as the third way out of that stop's line says",
    )


def _after_a_gate_grant(gate: str, execute: str) -> None:
    opens = r"A story's first start after a grant whose stop this loop recorded ([^.]*)\."
    [said] = re.findall(opens, _opening(gate)) or [""]
    assert _in_order(said, "is a plain start, with no such call", "it resumes this route at the generalize step")
    _names_the_loop(execute, _GATE_LOOP, "the `reloop` route of `references/gate.md`")


def _after_a_grant_that_names_no_loop(gate: str, execute: str) -> None:
    """The stop came at a plain start, or no entry says where it came: the first start after the grant has no loop to
    resume at in either case, and only the first says where the stop came."""
    assert _in_order(
        _limit_stop(execute),
        "Where that line names no loop (the stop came at a plain start), or says that the loop is not known, the first "
        "start after the grant is a plain story start through step 1 below",
        "which reads the story's last gate artifacts as any start does",
    )
    line = _PREFLIGHT._grant_line("61-1-sample-story", _PREFLIGHT.ucg_records.Grant({}, True, None))
    assert line.endswith("recorded no fix-round loop.")
    line = _PREFLIGHT._grant_line("61-1-sample-story", _PREFLIGHT.ucg_records.Grant({}, False, None))
    assert line.endswith("the fix-round loop that entry recorded is not known.")


def _names_the_loop(execute: str, loop: str, place: str) -> None:
    """A resume reads where to go on from the line its start prints, and that line holds the loop."""
    assert _in_order(
        _limit_stop(execute),
        "After a grant, the story's first start, a plain one, prints on stderr the loop that stop recorded",
        f"`{loop}`, {place}",
    )
    line = _PREFLIGHT._grant_line("61-1-sample-story", _PREFLIGHT.ucg_records.Grant({}, True, loop))
    assert line.endswith(f"recorded the fix-round loop {loop}.")


# Words that place a call that opens a fix round, whether or not they give the option.
_MAKES_THE_CALL = re.compile(
    rf"{re.escape(_OPTION)}|\b(?:call|start) that opens (?:a|the|its) fix round|\bopens? the fix round"
)


def _no_call(name: str, start: str, end: str):
    """A control: the passage of `name` from `start` to `end` makes no such call."""

    def check(gate: str, execute: str) -> None:
        text = {"gate.md": gate, "execute.md": execute}.get(name) or _read(name)
        assert _MAKES_THE_CALL.findall(_between(text, start, end)) == []

    return check


def _with_the_call(name: str, start: str, end: str, loop: str):
    """Its seeded case: a copy of the text with the call placed right after `start`, which the control reports."""

    def check(gate: str, execute: str) -> None:
        text = {"gate.md": gate, "execute.md": execute}.get(name) or _read(name)
        copy = _replaced(text, start, f"{start} First run {_call(loop)}.")
        assert _MAKES_THE_CALL.findall(_between(copy, start, end)) == [_OPTION]

    return check


def _controls(passages: dict, loop: str) -> list:
    return [
        param
        for case, passage in passages.items()
        for param in (
            pytest.param(_no_call(*passage), id=f"no-call-{case}"),
            pytest.param(_with_the_call(*passage, loop), id=f"seeded-a-call-{case}"),
        )
    ]


_NO_GATE_CALL = {
    "in-the-cap-only-branch": ("gate.md", _CAP_ONLY, "Otherwise, run "),
    "in-the-re-gate-of-prescribed-findings": (
        "gate.md",
        "When a cap produced the re-loop,",
        "- **`escalate`** (gate_status",
    ),
}


def _gate_mutant(gate: str, execute: str) -> None:
    held = _between(_route(gate), "**generalize before fixing.**", _GENERALIZE)

    def copy(stop: str) -> str:
        return _replaced(gate, held, f"**generalize before fixing.** {_whole_call(_GATE_LOOP, stop)} Then ")

    _rejects_the_exit_code_alone(copy, _opening)


@pytest.mark.parametrize(
    "check",
    [
        pytest.param(_full_route, id="the-full-route"),
        pytest.param(_red_backfill, id="the-re-loop-of-a-red-backfill-sweep"),
        pytest.param(_resume_of_an_uncommitted_reloop, id="the-resume-of-a-re-loop-that-committed-nothing"),
        pytest.param(_after_a_gate_grant, id="the-first-start-after-a-grant"),
        pytest.param(_after_a_grant_that_names_no_loop, id="the-first-start-after-a-grant-that-names-no-loop"),
        *_controls(_NO_GATE_CALL, _GATE_LOOP),
        pytest.param(_gate_mutant, id="seeded-keyed-on-the-exit-code-alone"),
    ],
)
def test_reloop_route_opens_a_fix_round_before_the_fix(check):
    check(_read("gate.md"), _read("execute.md"))


# --- the review step ----------------------------------------------------------------


def _review_reloop(gate: str, execute: str) -> None:
    said = _step_3_call(execute)
    assert said.startswith("re-loop or escalate. Before the fix of a re-loop on a P0 or critical review finding, run ")
    assert _names_the_call(said, _REVIEW_LOOP)
    assert _unmet(_CALL_CHECKS, said) == []
    # Every mention of the option in the stage text and the story skills stands in a passage that makes the call.
    makers = _opening(gate) + _between(execute, _FIFTH_SECOND_FORM, _FIFTH_END) + said
    texts = [_read(path.name) for path in sorted(_REFERENCES.glob("*.md"))]
    skills = ("ultracode-goal", "ucg-create-story", "ucg-dev-story")
    texts += [(_SKILLS / name / "SKILL.md").read_text(encoding="utf-8") for name in skills]
    assert sum(text.count(_OPTION) for text in texts) == makers.count(_OPTION) == 3


def _after_a_review_grant(gate: str, execute: str) -> None:
    opens = r"a story's first start after a grant whose stop this loop recorded, ([^.]*)\."
    [said] = re.findall(opens, _step_3_call(execute)) or [""]
    assert _in_order(said, "a plain start with no such call", "resumes at that fix")
    _names_the_loop(execute, _REVIEW_LOOP, "step 3 below")


_NO_REVIEW_CALL = {
    "in-the-sweep-before-the-commit": (
        "execute.md",
        "2. Run the tests, lint, and build, and",
        " 3. **Production profile only:**",
    ),
    "on-a-commit-a-hook-rejects": (
        "execute.md",
        "**A commit can also be rejected by something that is NOT the guard",
        "**Append `.decision-log.md` with Write/Edit",
    ),
    "in-the-claim-check": (
        "execute.md",
        "**Check the record's claims before the commit.**",
        " 5. **Re-verify on the committed HEAD.**",
    ),
    "in-the-re-verification": (
        "execute.md",
        "5. **Re-verify on the committed HEAD.**",
        "**Sub-skill halt catch-all.**",
    ),
    "in-the-story-skill-s-own-fix": ("ucg-dev-story", "## Declared Gates", "</workflow>"),
    "in-the-hand-off-of-the-declared-gates": (
        "execute.md",
        "**Hand `ucg-dev-story` the declared gates step 2 will run.**",
        "**Get an AC narrowed in writing",
    ),
    "in-the-repair-of-a-test-review": (
        "execute.md",
        "So when this review scores under the 80",
        "Run the test review in an agent you start for it",
    ),
    "on-a-fail-only-operator-evidence-can-change": (
        "gate.md",
        "- **A FAIL only operator evidence can change is not a re-loop.**",
        "**A moved AC leaves the story's list.**",
    ),
    "on-a-downgrade-the-ac-prescribes": (
        "gate.md",
        f"**{_DOWNGRADE}.**",
        "**A red backfill sweep and the `gate-gap:` lines",
    ),
}


def _review_mutant(gate: str, execute: str) -> None:
    held = _step_3_call(execute)

    def copy(stop: str) -> str:
        call = f"re-loop or escalate. {_whole_call(_REVIEW_LOOP, stop)} Hand the test"
        return _replaced(execute, held + "Hand the test", call)

    _rejects_the_exit_code_alone(copy, _step_3_call)


@pytest.mark.parametrize(
    "check",
    [
        pytest.param(_review_reloop, id="a-re-loop-on-a-critical-review-finding"),
        pytest.param(_after_a_review_grant, id="the-first-start-after-a-grant"),
        *_controls(_NO_REVIEW_CALL, _REVIEW_LOOP),
        pytest.param(_review_mutant, id="seeded-keyed-on-the-exit-code-alone"),
    ],
)
def test_review_step_reloop_opens_a_fix_round(check):
    check(_read("gate.md"), _read("execute.md"))


# --- the route of the limit ---------------------------------------------------------


def _stops_at_the_limit(stop: str) -> None:
    assert _ROUTE in _PREFLIGHT.ESCALATION_KINDS
    checks = {
        "on exit 1 with the route": lambda s: f"On exit 1 of an `--assert-armed` call with the route `{_ROUTE}`," in s,
        "first of the story's own routes": lambda s: "take this route first of the story's own routes." in s,
        "after a reason that is the operator's to fix": lambda s: _in_order(
            s,
            "Where a reason that is the operator's to fix (a skills failure, or a Claude Code below the minimum) stands "
            "beside it, that one goes first, by the sweep paragraph above:",
            "nothing runs until it is fixed",
            "the stop's entry stays on record for the story's next start",
        ),
        "ahead of any other reason": lambda s: "Whatever other reasons stand beside it, fix nothing and write" in s,
        "the vocabulary's kind": lambda s: f"escalation sidecar with `kind` `{_ROUTE}`" in s,
        "the printed line, word for word": lambda s: _in_order(
            s,
            "`decision_needed` that copies the stop's printed line",
            "the last of the manifest's `reasons`",
            "word for word",
        ),
        "stops the story in both modes": lambda s: _in_order(
            s,
            "Then stop the story as `references/gate.md`'s `escalate` does",
            "surfaced in an attended run",
            "`blocked` in a headless one",
        ),
    }
    assert _unmet(checks, stop) == []


def _stops_after_a_red_backfill(stop: str) -> None:
    said = [s for s in re.split(r"(?<=[.])\s", stop) if s.startswith("After a red backfill sweep,")]
    assert len(said) == 1
    assert _in_order(said[0], "its `evidence` names", "each backfilled file", "as staged for the story")


@pytest.mark.parametrize(
    "check",
    [
        pytest.param(_stops_at_the_limit, id="a-stop-at-the-limit"),
        pytest.param(_stops_after_a_red_backfill, id="a-stop-after-a-red-backfill-sweep"),
    ],
)
def test_route_writes_kind_and_stops(check):
    execute = _read("execute.md")
    stop = _limit_stop(execute)
    assert stop, "execute.md holds the route's paragraph"
    # A sidecar left open is not written over: the list of the routes that write one holds this one.
    opens = "**A re-entry story with an open escalation is not re-entered.**"
    pending = _between(execute, opens, "**A story at the limit")
    assert f"refused-write and `{_ROUTE}` routes in this file each write `escalation-<story_id>.json`" in pending
    check(stop)


# --- the routes a start can print ----------------------------------------------------


# Each list of `execute.md` that names what a start's route does, by its opening words, and what it says of the limit's.
_ROUTE_LISTS = {
    "the-sweep-s-list": (
        "**The re-assertion sweep is one script call, not a tool action per fact.**",
        "**A hooks reason is fixed in place",
        "`decision-pending` (the next paragraph), `failed-round-limit` (on exit 1, a start that stops: "
        '"A story at the limit on failed rounds stops", below), `story-boundary`, `mid-story`, or `gate-owed`',
    ),
    "the-loop-s-rule": (
        "**Every story start runs `--assert-armed`, not only a resume's.**",
        "0. **Set the current story",
        "The `route` it reports steers a resume alone, except `decision-pending` and `failed-round-limit`, each of which stops any start.",
    ),
}


@pytest.mark.parametrize("case", [*_ROUTE_LISTS, *(f"seeded-{case}-without-it" for case in _ROUTE_LISTS)])
def test_each_list_of_routes_holds_the_limit_s(case):
    opens, end, said = _ROUTE_LISTS[case.removeprefix("seeded-").removesuffix("-without-it")]
    execute = _flat(_read("execute.md"))
    if case.startswith("seeded"):
        execute = execute.replace(_ROUTE, "sample-route")
    assert (said in _between(execute, opens, end)) is not case.startswith("seeded")


# --- the readings that can end the route come first ---------------------------------


def _runs_after_the_readings(opening: str) -> bool:
    said = [s for s in re.split(r"(?<=[.])\s", opening) if s.startswith("It runs after the reading ")]
    return len(said) == 1 and _in_order(
        said[0],
        f'"{_DOWNGRADE}" asks for',
        f'"{_PRESCRIBED}" asks for',
        "and only when neither takes `escalate`",
        f"`kind` `{_AMENDMENT}`",
        "nor makes the re-loop a re-gate",
    )


def test_prescribed_route_before_the_call():
    gate = _read("gate.md")
    opening = _opening(gate)
    assert _runs_after_the_readings(opening)
    # The two names are the openers of the two paragraphs, each still read before the generalize step.
    for name, end in ((_DOWNGRADE, "**A red backfill sweep and"), (_PRESCRIBED, "- **`escalate`** (gate_status")):
        assert re.search(r"before the generalize step (?:above )?starts", _between(gate, f"**{name}.**", end)), name
    # The one-clause mutant: the call before the readings.
    assert not _runs_after_the_readings(_replaced(opening, "It runs after the reading ", "It runs before the reading "))


# --- the flat-score rule ------------------------------------------------------------


def test_no_score_read_is_no_movement():
    route = _route(_read("gate.md"))
    rule = _between(route, "when two consecutive gate evaluations of this story", "the generalize answers above")
    assert _in_order(
        rule,
        "have moved `review_score` by less than 3",
        "an evaluation with no score read counting as no movement",
        "(production;",
    )
