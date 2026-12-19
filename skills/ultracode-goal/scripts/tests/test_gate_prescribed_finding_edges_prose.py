#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Prose contract for a finding an acceptance criterion prescribes, where no downgrade reason is printed (#282).

gate.md's "A downgrade the story's own AC prescribes is not a re-loop" keys on
the downgrade's own reason, `production signal failed; advance downgraded to
reloop`, which `gate_eval.py` prints only for a passing gate. Two re-loops
carry a prescribed finding and never print it: one from a gate FAIL, and one a
sweep-scope or delta-profile cap produced on a CONCERNS gate beside a failed
production signal. There the fix round took the prescribed finding with the
rest, and its fix broke the criterion the story is gated against.

A paragraph at the end of the `reloop` route now reads those findings by the
same test and leaves each prescribed one unfixed, named in the decision log
with no `class:` line, while the route stands for the FAIL and every other
finding. Execute's step 1 hands a decomposed child's dev step the cycle's
findings less those, and `ucg-dev-story` describes its input so.

Each predicate is checked on the live text and, as its anti-vacuous twins, on
the text without the paragraph and on one-clause mutants it must reject. One
test runs the live `gate_eval.py`: it shows on which gates the downgrade reason
is printed, which is why the new paragraph and not the older one reads these
findings.

Stated limit: this is a presence proof over prose. It shows the instruction is
in the file, not that a conductor obeys it.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

_SKILL_ROOT = Path(__file__).resolve().parents[2]
_REPO_ROOT = _SKILL_ROOT.parents[1]
_GATE = _SKILL_ROOT / "references" / "gate.md"
_EXECUTE = _SKILL_ROOT / "references" / "execute.md"
_DEV_STORY = _SKILL_ROOT.parent / "ucg-dev-story" / "SKILL.md"
_GATE_EVAL = _SKILL_ROOT / "scripts" / "gate_eval.py"
_FRAGMENT = _REPO_ROOT / "changes" / "gate-prescribed-finding-on-fail.yaml"

_DOWNGRADE_HEAD = "**A downgrade the story's own AC prescribes is not a re-loop.**"
_DOWNGRADE_CITED = '"A downgrade the story\'s own AC prescribes is not a re-loop"'
_FAIL_HEAD = "**A finding an AC prescribes stays unfixed on a gate FAIL too.**"
_DOWNGRADE_REASON = "production signal failed; advance downgraded to reloop"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _reloop_bullet(gate: str) -> str:
    start = gate.index("- **`reloop`**")
    return gate[start : gate.index("- **`escalate`**", start)]


def _raw(gate: str, head: str) -> str:
    """The indented paragraph that opens with `head`, its two-space indent included, or ''."""
    if gate.count(head) != 1:
        return ""
    start = gate.index(head) - 2
    return gate[start : gate.index("\n\n", start)]


def _paragraph(gate: str, head: str) -> str:
    return _flat(_raw(gate, head)).strip()


def _without(gate: str, head: str) -> str:
    """gate.md with the paragraph that opens with `head` taken out, as it stood before it."""
    raw = _raw(gate, head)
    assert raw, head
    return gate.replace("\n\n" + raw, "", 1)


def _mutant(text: str, old: str, new: str) -> str:
    assert text.count(old) == 1, f"the mutant must change the one clause it names: {old}"
    return text.replace(old, new)


# --- gate.md: what the paragraph says on a gate FAIL --------------------------------

_KEYED = "keys on a re-loop from a gate FAIL, before the generalize step"
_READS = "reads the review's and the NFR assessment's findings against the criteria"
_SAME_TEST = "uses the downgrade paragraph's test, the operator's ruling included"
_LEAVES = "names a prescribed finding, gives it no class line and leaves it unfixed"
_ROUTE = "keeps the route for the FAIL and every other finding"
_LATER = "leaves the stop to a later gate with no FAIL whose downgrade still stands"
_NO_STOP = "holds neither the kind's name nor any form of the word"

_FAIL_CHECKS = {
    _KEYED: lambda s: (
        s.startswith(_FAIL_HEAD + " On a `reloop` from a gate FAIL, or on one ")
        and ", before the generalize step starts, read each finding" in s
    ),
    _READS: lambda s: (
        "read each finding it takes from the test review or the NFR assessment against the story's acceptance "
        "criteria," in s
    ),
    # The downgrade paragraph's test, so the definition and the operator's ruling are one rule in both.
    _SAME_TEST: lambda s: (
        f"by the test {_DOWNGRADE_CITED} above gives (a finding the operator has ruled not prescribed is not one)" in s
    ),
    _LEAVES: lambda s: (
        "name each prescribed finding in this re-loop's `.decision-log.md` entry, give it no `class:` line and leave "
        "it unfixed, since a fix would break the AC." in s
    ),
    _ROUTE: lambda s: "The route above stands for the FAIL and for every other finding." in s,
    _LATER: lambda s: (
        "The stop is not this re-loop's: a later gate with no FAIL takes that paragraph if its downgrade still stands" in s
    ),
    # A FAIL is still a re-loop: the stop needs a gate with no FAIL.
    _NO_STOP: lambda s: "escalat" not in s.lower() and "ac-amendment-needed" not in s,
}


def _unmet(checks: dict, paragraph: str) -> list[str]:
    if not paragraph.startswith(_FAIL_HEAD):
        return sorted(checks)
    return sorted(name for name, check in checks.items() if not check(paragraph))


def test_the_fail_paragraph_states_its_contract():
    gate = _read(_GATE)
    assert _unmet(_FAIL_CHECKS, _paragraph(gate, _FAIL_HEAD)) == []
    # Twin: gate.md without it holds no such paragraph.
    assert _unmet(_FAIL_CHECKS, _paragraph(_without(gate, _FAIL_HEAD), _FAIL_HEAD)) == sorted(_FAIL_CHECKS)


@pytest.mark.parametrize(
    ("old", "new", "lost"),
    [
        pytest.param(
            "On a `reloop` from a gate FAIL, or on one ", "On a `reloop` from a downgrade, or on one ",
            _KEYED, id="downgrade-only",
        ),
        pytest.param(
            ", before the generalize step starts,", ", once the fix is written,", _KEYED, id="read-after-the-fix",
        ),
        pytest.param(
            "from the test review or the NFR assessment", "from the test review", _READS, id="nfr-findings-skipped",
        ),
        pytest.param(
            " (a finding the operator has ruled not prescribed is not one)", "", _SAME_TEST, id="ruling-ignored",
        ),
        pytest.param(
            f"by the test {_DOWNGRADE_CITED} above gives", "by your own reading", _SAME_TEST, id="a-test-of-its-own",
        ),
        pytest.param(
            "give it no `class:` line and leave it unfixed", "give it a `class:` line and fix it",
            _LEAVES, id="fixed-anyway",
        ),
        pytest.param(
            "name each prescribed finding in this re-loop's `.decision-log.md` entry, ", "", _LEAVES, id="not-logged",
        ),
        pytest.param(
            "The route above stands for the FAIL and for every other finding.",
            "Take `escalate` for the FAIL. The route above stands for every other finding.",
            _ROUTE, id="fail-escalates",
        ),
        pytest.param(
            "a later gate with no FAIL takes that paragraph if its downgrade still stands",
            "a later gate re-loops on the prescribed findings",
            _LATER, id="re-looped-for-ever",
        ),
        pytest.param("The stop is not this re-loop's: ", "The stop is this re-loop's: ", _LATER, id="stopped-at-once"),
        pytest.param(
            "since a fix would break the AC.",
            "since a fix would break the AC, and take `escalate` with `kind` `ac-amendment-needed` when every "
            "finding is prescribed.",
            _NO_STOP, id="escalates-on-the-fail",
        ),
    ],
)
def test_the_fail_pin_rejects_a_mutant(old, new, lost):
    paragraph = _paragraph(_read(_GATE), _FAIL_HEAD)
    assert lost in _unmet(_FAIL_CHECKS, _mutant(paragraph, old, new))


def _cites_the_downgrade_test(gate: str) -> bool:
    """The paragraph cites the downgrade paragraph by a head the file holds once."""
    return (
        gate.count(_DOWNGRADE_HEAD) == 1
        and _DOWNGRADE_HEAD.strip("*").rstrip(".") == _DOWNGRADE_CITED.strip('"')
        and _DOWNGRADE_CITED in _paragraph(gate, _FAIL_HEAD)
    )


def test_the_fail_paragraph_cites_the_downgrade_paragraph_by_its_head():
    gate = _read(_GATE)
    assert _cites_the_downgrade_test(gate)
    # Twins: the head renamed or held twice, so the citation points at nothing or at two, and the citation gone.
    assert not _cites_the_downgrade_test(_mutant(gate, _DOWNGRADE_HEAD, "**A prescribed downgrade stops.**"))
    assert not _cites_the_downgrade_test(gate + "\n" + _DOWNGRADE_HEAD + "\n")
    raw = _raw(gate, _FAIL_HEAD)
    assert not _cites_the_downgrade_test(gate.replace(raw, _mutant(raw, _DOWNGRADE_CITED, '"The test"'), 1))


# --- gate.md: the capped CONCERNS case ----------------------------------------------

_CAPPED_KEY = (
    ", or on one the sweep-scope or delta-profile cap produced on a gate whose `reasons` hold a failed production "
    "signal and no downgrade reason"
)
_FULL_REGATE = (
    "When a cap produced the re-loop, each failed signal lists its findings and every finding left of the test review "
    "and the NFR assessment is prescribed, there is nothing to fix (a `CONCERNS` gate's own gap is no finding left: the "
    "`defer` route parks it): instead of a fix round, do as a cap-only re-loop does, the full three-axis sweep where "
    "the sweep cap fired, the marker refreshed with `scope=full`, and the gate re-run as the full instrument, without "
    "`--cycle-profile`."
)
_CAPPED_CHECKS = {
    "keys on either cap, beside a failed signal and no downgrade reason": lambda s: (
        "On a `reloop` from a gate FAIL" + _CAPPED_KEY + "," in s
    ),
    # One sentence for both keys, so the capped case gets the same reading, naming and leaving unfixed.
    "reads, names and leaves unfixed as on a FAIL": lambda s: (
        _CAPPED_KEY + ", before the generalize step starts, read each finding" in s
        and _FAIL_CHECKS[_READS](s)
        and _FAIL_CHECKS[_SAME_TEST](s)
        and _FAIL_CHECKS[_LEAVES](s)
    ),
    "re-runs the gate as the full instrument when every finding left is prescribed": lambda s: _FULL_REGATE in s,
}


def test_the_capped_concerns_case_states_its_contract():
    gate = _read(_GATE)
    assert _unmet(_CAPPED_CHECKS, _paragraph(gate, _FAIL_HEAD)) == []
    # What the paragraph borrows is in the route it cites: the cap-only branch is the one that lifts each cap so.
    bullet = _flat(_reloop_bullet(gate))
    cap_only = bullet[bullet.index("**A cap-only re-loop skips the ceremony.**") : bullet.index("Otherwise, run ")]
    assert "with no gate FAIL and no failed production signal" in cap_only
    assert "re-run the full three-axis sweep where the sweep cap fired and refresh the marker with `scope=full`" in cap_only
    assert "re-run the gate as the FULL instrument (**dropping `--cycle-profile`**" in cap_only


def test_the_capped_concerns_mutant_fails():
    """The paragraph keyed on a gate FAIL alone keeps its FAIL contract and loses the capped one."""
    paragraph = _paragraph(_read(_GATE), _FAIL_HEAD)
    fail_alone = _mutant(_mutant(paragraph, _CAPPED_KEY, ""), " " + _FULL_REGATE, "")
    assert _unmet(_CAPPED_CHECKS, fail_alone) == sorted(_CAPPED_CHECKS)
    assert _unmet({_LEAVES: _FAIL_CHECKS[_LEAVES], _ROUTE: _FAIL_CHECKS[_ROUTE]}, fail_alone) == []


@pytest.mark.parametrize(
    ("old", "new"),
    [
        pytest.param("the sweep-scope or delta-profile cap", "the sweep-scope cap", id="delta-cap-left-out"),
        pytest.param("the sweep-scope or delta-profile cap", "the delta-profile cap", id="sweep-cap-left-out"),
        pytest.param(" hold a failed production signal and", " hold", id="no-failed-signal-asked"),
        pytest.param(" and no downgrade reason", "", id="downgrade-reason-not-ruled-out"),
        pytest.param("each failed signal lists its findings and ", "", id="a-signal-with-nothing-to-read-passes"),
        pytest.param("every finding left of", "a finding left of", id="one-prescribed-is-enough"),
        pytest.param("is no finding left: the", "is a finding left, though the", id="the-gates-own-gap-counted"),
        pytest.param(" of the test review and the NFR assessment is prescribed", " is prescribed", id="which-findings-not-said"),
        pytest.param("instead of a fix round", "after a fix round", id="a-fix-round-first"),
        pytest.param(", the marker refreshed with `scope=full`,", "", id="marker-not-refreshed"),
        pytest.param(", without `--cycle-profile`", "", id="delta-cap-kept"),
    ],
)
def test_the_capped_concerns_pin_rejects_a_mutant(old, new):
    paragraph = _paragraph(_read(_GATE), _FAIL_HEAD)
    assert _unmet(_CAPPED_CHECKS, _mutant(paragraph, old, new)) != []


# --- gate.md: the way out -------------------------------------------------------------

_WAY_OUT = "the way out of that stop is an amendment of the criterion, answered in `/ucg-resolve`."


def test_the_paragraph_names_the_amendment_way_out():
    paragraph = _paragraph(_read(_GATE), _FAIL_HEAD)
    assert paragraph.endswith(_WAY_OUT)
    # It is named for the stop a later gate makes, whichever of the two re-loops came before.
    assert paragraph.index("a later gate with no FAIL takes that paragraph") < paragraph.index(_WAY_OUT)
    # Twins: the amendment gone, and the place that answers it gone.
    assert not _mutant(paragraph, "an amendment of the criterion", "a decision").endswith(_WAY_OUT)
    assert not _mutant(paragraph, ", answered in `/ucg-resolve`", "").endswith(_WAY_OUT)


# --- gate.md: placement ---------------------------------------------------------------


def _placed(gate: str) -> bool:
    """The paragraph sits inside the reloop route as an indented paragraph of its own, after the downgrade
    paragraph it calls "above", and is the route's last paragraph before the `escalate` bullet."""
    if any(gate.count(head) != 1 for head in (_DOWNGRADE_HEAD, _FAIL_HEAD)):
        return False
    reloop = _reloop_bullet(gate)
    if "\n\n  " + _FAIL_HEAD not in reloop:
        return False
    if not reloop.endswith("\n\n" + _raw(gate, _FAIL_HEAD) + "\n\n"):
        return False
    return reloop.index(_DOWNGRADE_HEAD) < reloop.index(_FAIL_HEAD)


def test_the_fail_paragraph_sits_last_in_the_reloop_route():
    assert _placed(_read(_GATE))


@pytest.mark.parametrize(
    "move",
    [
        pytest.param(
            lambda g, raw: g.replace("\n\n" + raw, "", 1).replace(
                "\n\n  " + _DOWNGRADE_HEAD, "\n\n" + raw + "\n\n  " + _DOWNGRADE_HEAD, 1
            ),
            id="before-the-downgrade-paragraph",
        ),
        pytest.param(
            lambda g, raw: g.replace("\n\n  " + _FAIL_HEAD, "\n\n- " + _FAIL_HEAD, 1), id="a-route-of-its-own"
        ),
        pytest.param(
            lambda g, raw: g.replace("\n\n" + raw, "", 1).replace(
                "\n\n**INVARIANT", "\n\n" + raw + "\n\n**INVARIANT", 1
            ),
            id="after-the-escalate-bullet",
        ),
        pytest.param(
            lambda g, raw: g.replace(
                raw + "\n\n- **`escalate`**", raw + "\n\n  **A later rule.** It follows.\n\n- **`escalate`**", 1
            ),
            id="not-the-last-of-the-route",
        ),
    ],
)
def test_the_placement_pin_rejects_a_moved_fail_paragraph(move):
    gate = _read(_GATE)
    assert _placed(gate)
    mutant = move(gate, _raw(gate, _FAIL_HEAD))
    assert mutant != gate
    assert not _placed(mutant)


# --- execute.md and ucg-dev-story: what a decomposed child is handed --------------------

_CHILD_RULE = "**For a decomposed child row, skip `ucg-create-story` entirely**"
_CHILD_HANDED = (
    "On a re-loop, also hand it `review_findings`, which no review can write into a story file the child does not have: "
    "the findings of that cycle's reviews, the gaps its trace leaves on criteria the story builds, and the red that ended "
    "a cycle before trace and the `gate-gap:` lines, where the `reloop` route in `references/gate.md` counts them among "
    "that re-loop's findings, each one an item to work through, less each one the re-loop's `.decision-log.md` entry names "
    "as prescribed (`references/gate.md`) and each one already parked on the deferred-work ledger, unless it is behind the "
    "production signal that failed (a violation the failed test review deducts for, a criterion the failed NFR assessment "
    "rates `FAIL`): that one is handed on, parked or not, unless it is prescribed. Beside them go the `reasons` of the gate "
    "verdict that sent the child back, as context: a reason is no item, that red apart."
)
_INPUT_DESCRIBED = (
    "- `{{review_findings}}`: on a re-loop only, the findings of that cycle's reviews, the gaps its trace leaves on the "
    "claimed ACs, and the red that ended a cycle before trace and the `gate-gap:` lines, where the run's gate counts them "
    "among that re-loop's findings, each one an item to work through, less each one the run's log names as prescribed by "
    "an acceptance criterion and each one already parked on the deferred-work ledger, unless it is behind the production "
    "signal that failed (a violation the failed test review deducts for, a criterion the failed NFR assessment rates "
    "`FAIL`): that one is handed on, parked or not, unless it is prescribed. Beside them come the reasons of the gate "
    "verdict that sent the child back, as context: a reason is no item, that red apart. Where a step says finding, it "
    "means such an item, a gap included."
)


def _step_1_rule(execute: str) -> str:
    """Step 1's rule on a decomposed child, to the end of its paragraph."""
    at = execute.index(_CHILD_RULE)
    return _flat(execute[at : execute.index("\n\n", at)])


def _child_section(dev_story: str) -> str:
    at = dev_story.index("\n## Decomposed Child\n")
    return _flat(dev_story[at : dev_story.index("\n## ", at + 4)])


def _child_gets_no_prescribed_finding(execute: str, dev_story: str) -> bool:
    return _CHILD_HANDED in _step_1_rule(execute) and _INPUT_DESCRIBED in _child_section(dev_story)


def test_child_dev_step_gets_no_prescribed_finding():
    execute, dev_story = _read(_EXECUTE), _read(_DEV_STORY)
    assert _child_gets_no_prescribed_finding(execute, dev_story)
    # Twins: the exception gone from either side, so a child's dev step fixes a prescribed finding again.
    handed = "each one the re-loop's `.decision-log.md` entry names as prescribed (`references/gate.md`) and "
    described = "each one the run's log names as prescribed by an acceptance criterion and "
    assert handed in execute and described in dev_story
    assert not _child_gets_no_prescribed_finding(execute.replace(handed, ""), dev_story)
    assert not _child_gets_no_prescribed_finding(execute, dev_story.replace(described, ""))


# --- gate_eval.py: which gates print the reason the downgrade paragraph keys on -----------

_STORY = "61-1-sample-story"


def _reasons(folder: Path, gate_status: str, failed: str, scope: str, cycle_profile: str | None) -> tuple[str, list[str]]:
    """The verdict and the reasons the live script prints for one gate on which the `failed` signal failed."""
    folder.mkdir()
    met = "NOT_MET" if gate_status == "FAIL" else "MET"
    decision = {"schema_version": "0.1.0", "gate_status": gate_status, "p0_status": met, "p1_status": "MET"}
    (folder / "gate-decision.json").write_text(json.dumps({**decision, "overall_status": "MET"}), encoding="utf-8")
    review, nfr, marker = (folder / name for name in ("test-review.md", "nfr-assessment.md", ".tests-ran"))
    score = 74 if failed == "test review" else 92
    review.write_text(f"**Quality Score**: {score}/100\n**Recommendation**: Approve\n", encoding="utf-8")
    status = "FAIL" if failed == "nfr" else "PASS"
    nfr.write_text(f"**Overall Status:** {status}\n", encoding="utf-8")
    marker.write_text(f"baseline=0000000\nscope={scope}\n", encoding="utf-8")
    command = [sys.executable, str(_GATE_EVAL), "--trace-output", str(folder), "--profile", "production"]
    command += ["--story", _STORY, "--nfr", str(nfr), "--test-review", str(review), "--tests-ran", str(marker)]
    if cycle_profile is not None:
        command += ["--cycle-profile", cycle_profile]
    done = subprocess.run(command, capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    printed = json.loads(done.stdout)
    return printed["verdict"], printed["reasons"]


_SIGNAL_REASON = {"test review": "test-review score 74 < 80", "nfr": "nfr overallStatus is FAIL"}


@pytest.mark.parametrize(
    ("gate_status", "scope", "cycle_profile", "why", "reported"),
    [
        pytest.param("FAIL", "full", None, "gate_status FAIL -> reloop", [], id="a-gate-fail"),
        pytest.param(
            "CONCERNS", "scoped", None, "defer capped at reloop: a story only advances off a full-scope sweep", [],
            id="concerns-capped-by-a-scoped-sweep",
        ),
        pytest.param(
            "CONCERNS", "full", "delta", "defer capped at reloop: a delta-profile gate", [],
            id="concerns-capped-by-the-delta-profile",
        ),
        pytest.param(
            "PASS", "full", None, "gate_status PASS -> advance", ["test review", "nfr"], id="seeded-a-passing-gate",
        ),
    ],
)
def test_gate_eval_prints_no_downgrade_reason_on_a_gate_fail(
    tmp_path, gate_status, scope, cycle_profile, why, reported
):
    """Each gate re-loops with a failed production signal among its reasons. The check reports each signal whose
    failure came with the downgrade reason, which the downgrade paragraph would then read in the new one's place."""
    found = []
    for failed, signal_reason in _SIGNAL_REASON.items():
        verdict, reasons = _reasons(tmp_path / failed.replace(" ", "-"), gate_status, failed, scope, cycle_profile)
        assert verdict == "reloop"
        assert signal_reason in reasons
        assert any(reason.startswith(why) for reason in reasons), reasons
        if _DOWNGRADE_REASON in reasons:
            found.append(failed)
    assert found == reported


# --- the change fragment ----------------------------------------------------------------


def _fragment_parts(text: str) -> dict[str, str]:
    """The fragment's keys, each with its text on one line."""
    parts = re.split(r"(?m)^([a-z_]+):", text)
    return {key: _flat(value).strip(" |") for key, value in zip(parts[1::2], parts[2::2])}


_FRAGMENT_CHECKS = {
    "is breaking": lambda p: p["type"] == "breaking",
    "cites the issue": lambda p: p["issues"] == "[282]",
    "says in the migration that a story can now stop": lambda p: "can now stop" in p["migration"],
    "names the condition of the stop": lambda p: (
        "when, at a later gate that would otherwise pass, the finding still fails the test review or the NFR "
        "assessment" in p["migration"]
    ),
    "names both re-loops": lambda p: (
        "On a re-loop from a gate `FAIL`, or on one a cap produced beside a failed production signal," in p["migration"]
    ),
    "names the way out": lambda p: "an amendment of that criterion" in p["migration"] and "`/ucg-resolve`" in p["migration"],
    "names the decomposed child's dev step": lambda p: "a decomposed child's dev step" in p["migration"],
    "states the stage-prose growth": lambda p: re.search(r"stage prose of [^.]* grows", p["summary"]) is not None,
    "names the script the fix rejected": lambda p: (
        "no script reads a criterion's words against a finding" in p["summary"]
    ),
}


def _fragment_unmet(text: str) -> list[str]:
    parts = _fragment_parts(text)
    if list(parts) != ["type", "scope", "summary", "migration", "issues"]:
        return sorted(_FRAGMENT_CHECKS)
    return sorted(name for name, check in _FRAGMENT_CHECKS.items() if not check(parts))


def test_the_fragment_is_typed_breaking_with_migration():
    fragment = _read(_FRAGMENT)
    assert _fragment_unmet(fragment) == []
    assert chr(0x2014) not in fragment and chr(0xA7) not in fragment
    # Twins: retyped, with no migration, and with each thing it must name gone.
    assert _fragment_unmet(_mutant(fragment, "type: breaking", "type: fixed")) == ["is breaking"]
    assert _fragment_unmet(_mutant(fragment, "\nmigration: |", "\nnote: |")) == sorted(_FRAGMENT_CHECKS)
    for words, lost in (
        ("can now stop", "says in the migration that a story can now stop"),
        ("when, at a later gate that would otherwise pass,", "names the condition of the stop"),
        ("no script reads a criterion's words against a finding", "names the script the fix rejected"),
    ):
        assert _fragment_unmet(_mutant(fragment, words, "(left out)")) == [lost]
