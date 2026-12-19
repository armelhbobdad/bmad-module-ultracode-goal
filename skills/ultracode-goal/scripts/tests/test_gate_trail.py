#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for gate_trail.py, the per-story evidence trail written at finalize.

Run: uv run --with pytest pytest scripts/tests/test_gate_trail.py

Two halves share this module because the behavior has two halves: the script
that synthesizes the trail, and the finalize reference that mandates the step and
pins where the file lands. Deleting either one has to red something here.

The fixtures are the oracle. A full production finalize cannot be reproduced in
CI (this repository runs the light profile), so the production path is proven
against a hand-built fixture run folder, and the light path against fixtures that
carry the exact shape a hand-authored trace report really has - including one
whose coverage table drops the house split column, which is what makes
"parse by header name" a testable claim rather than an intention.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
import types
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
SCRIPT = SCRIPTS / "gate_trail.py"
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "gate_trail"
FINALIZE = SCRIPTS.parent / "references" / "finalize.md"
GATE = SCRIPTS.parent / "references" / "gate.md"

PRODUCTION_STORIES = ["7-1", "7-2", "7-3", "7-4"]
LIGHT_STORIES = ["2-4", "2-6"]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    sys.modules[name] = module
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


gate_trail = _load("gate_trail", SCRIPT)
# The very module the trail defers its verdict mapping to: comparing against this
# object is what makes "the verdict cell is the gate's own map" a byte-level claim.
gate_eval = gate_trail.gate_eval


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def copy_fixture(name: str, tmp_path: Path) -> Path:
    """Copy a fixture run into tmp_path.

    Tests never read the fixtures in place, and never read a run's real output
    directory: the shipped fixtures are the only inputs, so the suite stays green
    on a clean checkout.
    """
    root = tmp_path / name
    shutil.copytree(FIXTURES / name, root)
    return root


def run_trail(
    *,
    run_dir: Path,
    profile: str,
    stories: list[str],
    impl_artifacts: Path | None = None,
    trace_output: Path | None = None,
    test_artifacts: Path | None = None,
    decision_log: Path | None = None,
    repo: Path | None = None,
    epic: str = "7",
    extra: list[str] | None = None,
    expect_ok: bool = True,
) -> subprocess.CompletedProcess:
    cmd = [
        sys.executable,
        str(SCRIPT),
        "--run-dir",
        str(run_dir),
        "--profile",
        profile,
        "--epic",
        epic,
    ]
    for story in stories:
        cmd += ["--story", story]
    if impl_artifacts is not None:
        cmd += ["--impl-artifacts", str(impl_artifacts)]
    if trace_output is not None:
        cmd += ["--trace-output", str(trace_output)]
    if test_artifacts is not None:
        cmd += ["--test-artifacts", str(test_artifacts)]
    if decision_log is not None:
        cmd += ["--decision-log", str(decision_log)]
    if repo is not None:
        cmd += ["--repo", str(repo)]
    cmd += extra or []
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if expect_ok:
        assert proc.returncode == 0, proc.stderr
    return proc


def production_trail(tmp_path: Path) -> str:
    root = copy_fixture("production", tmp_path)
    run_dir = tmp_path / "run"
    run_trail(
        run_dir=run_dir,
        profile="production",
        stories=PRODUCTION_STORIES,
        impl_artifacts=root / "impl-artifacts",
        trace_output=root / "test-artifacts" / "traceability",
        test_artifacts=root / "test-artifacts",
        decision_log=root / "decision-log.md",
        repo=tmp_path,
    )
    return (run_dir / "gate-trail.md").read_text(encoding="utf-8")


def light_trail(tmp_path: Path) -> str:
    root = copy_fixture("light", tmp_path)
    run_dir = tmp_path / "run"
    run_trail(
        run_dir=run_dir,
        profile="light",
        stories=LIGHT_STORIES,
        impl_artifacts=root / "impl-artifacts",
        trace_output=root / "test-artifacts" / "traceability",
        test_artifacts=root / "test-artifacts",
        decision_log=root / "decision-log.md",
        repo=tmp_path,
        epic="2",
    )
    return (run_dir / "gate-trail.md").read_text(encoding="utf-8")


def section(text: str, story: str) -> str:
    """The rendered section for one story."""
    match = re.search(
        rf"^## Story {re.escape(story)}\s*$(.*?)(?=^## |\Z)",
        text,
        re.MULTILINE | re.DOTALL,
    )
    assert match, f"no section for story {story} in:\n{text}"
    return match.group(1)


def rows(section_text: str) -> list[list[str]]:
    """The table's data rows, as lists of cells (header and rule excluded)."""
    table = [ln for ln in section_text.splitlines() if ln.strip().startswith("|")]
    assert len(table) >= 2, f"no table in section:\n{section_text}"
    out = []
    for line in table[2:]:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        out.append(cells)
    return out


def header_cells(section_text: str) -> list[str]:
    table = [ln for ln in section_text.splitlines() if ln.strip().startswith("|")]
    return [c.strip() for c in table[0].strip().strip("|").split("|")]


def _log_with_verdict(tmp_path: Path, heading_id: str, verdict: str) -> Path:
    """A decision log carrying one story heading and one fenced verdict block."""
    log = tmp_path / f"decision-log-{heading_id}.md"
    log.write_text(
        f"# Decision log\n\n### Story {heading_id} - some prose title\n\n```json\n"
        + json.dumps({"story": heading_id, "verdict": verdict})
        + "\n```\n",
        encoding="utf-8",
    )
    return log


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True
    )
    return proc.stdout.strip()


# ---------------------------------------------------------------------------
# A finalized Epic produces the trail, as a peer of the run report, with all
# five columns.
# ---------------------------------------------------------------------------


def test_production_fixture_renders_all_five_columns(tmp_path):
    """Every story section traces criterion, planned test, result, verdict, commit.

    Drop any one of the five from the renderer's column constant and this reds on
    the missing header. It cannot pass against an absent or empty trail either:
    it reads the file the synthesizer wrote and requires one section per story
    with a populated table under each.
    """
    text = production_trail(tmp_path)

    assert len(re.findall(r"^## Story ", text, re.MULTILINE)) == len(PRODUCTION_STORIES)
    for story in PRODUCTION_STORIES:
        body = section(text, story)
        assert header_cells(body) == [
            "Acceptance criterion",
            "Planned test",
            "Result",
            "Gate verdict",
            "Commit",
        ]
        data = rows(body)
        assert data, f"story {story} rendered no rows"
        for row in data:
            assert len(row) == 5, row


def test_trail_is_written_as_peer_of_run_report_in_the_run_folder(tmp_path):
    """The artifact lands in the run folder, named gate-trail.md, and prints its path."""
    root = copy_fixture("production", tmp_path)
    run_dir = tmp_path / "run"
    (run_dir).mkdir()
    (run_dir / "run-report.md").write_text("# Run report\n", encoding="utf-8")

    proc = run_trail(
        run_dir=run_dir,
        profile="production",
        stories=PRODUCTION_STORIES,
        impl_artifacts=root / "impl-artifacts",
        trace_output=root / "test-artifacts" / "traceability",
        decision_log=root / "decision-log.md",
        repo=tmp_path,
    )

    written = run_dir / "gate-trail.md"
    assert written.is_file()
    assert proc.stdout.strip() == str(written)
    # The peer relationship is the point: same folder as the run report, and not
    # under the implementation-artifacts directory.
    assert written.parent == (run_dir / "run-report.md").parent
    assert not (root / "impl-artifacts" / "gate-trail.md").exists()


def test_finalize_mandates_gate_trail_peer_of_run_report():
    """The finalize reference mandates the step and pins where the file goes.

    Delete the section and this reds: the section regex finds nothing.
    """
    text = FINALIZE.read_text(encoding="utf-8")
    match = re.search(r"^## Gate trail\s*$(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    assert match, "finalize.md has no `## Gate trail` section"
    body = match.group(1)

    assert "gate-trail.md" in body
    assert "run-report.md" in body, "the section must pin the trail as a peer of the run report"
    assert "peer" in body.lower()
    assert "scripts/gate_trail.py" in body
    for column in ("acceptance criterion", "planned test", "result", "gate verdict", "commit"):
        assert column in body.lower(), f"the section does not name the {column} column"
    # Ordering: the trail is written after the run report and before the recall write.
    assert text.index("## Run report") < text.index("## Gate trail")
    assert text.index("## Gate trail") < text.index("## Cross-Session Recall write")
    # The health check stays the terminal action.
    assert text.index("## Gate trail") < text.index("## Workflow health check")


# ---------------------------------------------------------------------------
# Pure synthesis: no new judgment, no new verdict.
# ---------------------------------------------------------------------------


def test_verdict_cell_is_gate_eval_verdict_map(tmp_path):
    """Each verdict cell is byte-traceable to the gate's own status map.

    Comparison is against gate_eval.GATE_VERDICT itself, so replacing the lookup
    with any constant reds at least one story here.
    """
    text = production_trail(tmp_path)
    expected = {
        "7-1": gate_eval.GATE_VERDICT["PASS"],
        "7-2": gate_eval.GATE_VERDICT["FAIL"],
        "7-3": gate_eval.GATE_VERDICT["NOT_EVALUATED"],
    }
    for story, verdict in expected.items():
        cells = {row[3] for row in rows(section(text, story))}
        assert cells == {verdict}, f"story {story} rendered {cells}, expected {verdict}"


def test_unknown_gate_status_renders_verbatim(tmp_path):
    """An unrecognized gate status is shown as recorded, not re-classified.

    Defaulting the lookup (for instance to `escalate`) would be the synthesizer
    forming a classification of its own, and reds here.
    """
    text = production_trail(tmp_path)
    body = section(text, "7-4")
    assert "WOBBLE" not in gate_eval.GATE_VERDICT
    cells = {row[3] for row in rows(body)}
    assert cells == {"WOBBLE"}
    for verdict in gate_eval.GATE_VERDICT.values():
        assert verdict not in cells


def test_trail_never_reapplies_production_and(tmp_path, monkeypatch):
    """The production AND is not re-run at finalize: it already ran at the gate.

    Two independent alarms. First, the AND helper is replaced with a detonator:
    calling it at all fails the test. Second, the command line offers no way to
    hand this script the two signals the AND consumes, so it cannot be re-applied
    even by a caller.
    """
    called: list[str] = []

    def detonate(*args, **kwargs):
        called.append("apply_production_and")
        raise AssertionError("the trail re-applied the production AND")

    monkeypatch.setattr(gate_trail.gate_eval, "apply_production_and", detonate)

    root = copy_fixture("production", tmp_path)
    text = gate_trail.render(
        PRODUCTION_STORIES,
        epic="7",
        profile="production",
        impl_artifacts=root / "impl-artifacts",
        test_artifacts=root / "test-artifacts",
        trace_output=root / "test-artifacts" / "traceability",
        decision_log=root / "decision-log.md",
        repo=tmp_path,
    )

    assert called == []
    # The passing story stays advance. Re-running the AND here would find neither
    # signal file and, being fail-closed, would downgrade it to reloop.
    assert {row[3] for row in rows(section(text, "7-1"))} == {"advance"}

    for flag in ("--nfr", "--test-review"):
        proc = run_trail(
            run_dir=tmp_path / "rejected",
            profile="production",
            stories=["7-1"],
            extra=[flag, "whatever"],
            expect_ok=False,
        )
        assert proc.returncode != 0, f"{flag} must not be accepted by the trail"


# ---------------------------------------------------------------------------
# A story whose verdict was not advance is rendered as such.
# ---------------------------------------------------------------------------


def test_fail_fixture_renders_reloop_not_advance(tmp_path):
    text = production_trail(tmp_path)
    body = section(text, "7-2")
    cells = {row[3] for row in rows(body)}
    assert cells == {"reloop"}
    assert "advance" not in body
    assert "`FAIL`" in body, "the section must name the gate status it rendered from"


def test_not_evaluated_fixture_renders_escalate(tmp_path):
    text = production_trail(tmp_path)
    body = section(text, "7-3")
    cells = {row[3] for row in rows(body)}
    assert cells == {"escalate"}
    assert "advance" not in body


def test_a_story_with_no_gate_artifact_is_not_given_another_storys_verdict(tmp_path):
    """An unevaluated story renders n/a, never a neighbour's verdict.

    Found by running the synthesizer against a real multi-story artifact
    directory: a story that had written nothing yet was handed the first
    story's gate file by the shared resolver's unscoped fallback and rendered
    green. A story that was never gated must never look gated.
    """
    root = copy_fixture("production", tmp_path)
    run_dir = tmp_path / "run"
    run_trail(
        run_dir=run_dir,
        profile="production",
        # 7-5 has no trace report, no gate file and no baseline in the fixture.
        stories=[*PRODUCTION_STORIES, "7-5"],
        impl_artifacts=root / "impl-artifacts",
        trace_output=root / "test-artifacts" / "traceability",
        decision_log=root / "decision-log.md",
        repo=tmp_path,
    )
    text = (run_dir / "gate-trail.md").read_text(encoding="utf-8")
    body = section(text, "7-5")

    assert {row[3] for row in rows(body)} == {"n/a"}
    assert "advance" not in body
    for other in PRODUCTION_STORIES:
        assert f"gate-decision-{other}.json" not in body
    # The neighbours still resolve their own gates.
    assert {row[3] for row in rows(section(text, "7-1"))} == {"advance"}


def test_recorded_verdict_in_the_decision_log_wins_over_the_mapped_one(tmp_path):
    """A verdict the run recorded is what the trail renders.

    The gate's status map is the fallback, not an override: a run that recorded
    its own verdict (a downgrade, for instance) must not be re-rendered green by
    a later reading of the raw gate status.
    """
    root = copy_fixture("production", tmp_path)
    log = root / "decision-log.md"
    log.write_text(
        log.read_text(encoding="utf-8")
        + "\n### Story 7-1 - recorded verdict\n\n```json\n"
        + json.dumps({"story": "7-1", "gate_status": "PASS", "verdict": "reloop"})
        + "\n```\n",
        encoding="utf-8",
    )
    run_dir = tmp_path / "run"
    run_trail(
        run_dir=run_dir,
        profile="production",
        stories=PRODUCTION_STORIES,
        impl_artifacts=root / "impl-artifacts",
        trace_output=root / "test-artifacts" / "traceability",
        decision_log=log,
        repo=tmp_path,
    )
    text = (run_dir / "gate-trail.md").read_text(encoding="utf-8")
    assert {row[3] for row in rows(section(text, "7-1"))} == {"reloop"}
    # Unrecorded stories still come from the gate artifact.
    assert {row[3] for row in rows(section(text, "7-3"))} == {"escalate"}


def test_a_recorded_verdict_without_a_gate_artifact_is_not_rendered(tmp_path):
    """A decision-log verdict is honoured only when the story's gate artifact resolved.

    Measured on a real epic: a story with a `.baseline-<id>` from an earlier
    invocation but no resolvable per-story gate artifact fell through to the
    decision-log verdict and rendered `advance` beside `Gate artifact: n/a` —
    while `gate_eval.py` on the same story returns NOT_EVALUATED -> escalate.
    The trail must not out-vote the gate in the gate's own column: no artifact,
    no rendered verdict, and the source line says why.
    """
    root = copy_fixture("production", tmp_path)
    log = root / "decision-log.md"
    log.write_text(
        log.read_text(encoding="utf-8")
        + "\n### Story 7-5 - recorded but artifact-less\n\n```json\n"
        + json.dumps({"story": "7-5", "gate_status": "PASS", "verdict": "advance"})
        + "\n```\n",
        encoding="utf-8",
    )
    run_dir = tmp_path / "run"
    run_trail(
        run_dir=run_dir,
        profile="production",
        # 7-5 has no trace report and no gate file in the fixture.
        stories=[*PRODUCTION_STORIES, "7-5"],
        impl_artifacts=root / "impl-artifacts",
        trace_output=root / "test-artifacts" / "traceability",
        decision_log=log,
        repo=tmp_path,
    )
    text = (run_dir / "gate-trail.md").read_text(encoding="utf-8")
    body = section(text, "7-5")

    assert {row[3] for row in rows(body)} == {"n/a"}
    assert "advance" not in body
    assert "no gate artifact resolved" in body
    # A story whose artifact DID resolve still renders its verdict normally.
    assert {row[3] for row in rows(section(text, "7-1"))} == {"advance"}


def test_alphanumeric_sibling_ids_do_not_share_one_recorded_verdict(tmp_path):
    """One driven story's verdict must not bleed onto undriven siblings.

    The recorded-verdict map used to be keyed by `numeric_prefix`, which keeps
    only the LEADING numeric components, so `52-0a`, `52-3b` and `52-7f` all
    collapsed to the bucket `52` and every sibling in the `--story` list rendered
    whatever verdict the log last recorded. Measured against a real epic's
    artifacts: 63 of 76 stories rendered a `defer` that only one of them had
    actually reached.

    The `52-8` control matters. Its second component IS numeric, so it never
    collided and always rendered correctly — which is why the defect read as
    "sometimes" and was twice diagnosed wrongly.
    """
    stories = ["52-0a-alpha", "52-3b-beta", "52-7f-gamma", "52-8-numeric"]
    recorded = gate_trail.recorded_verdicts(_log_with_verdict(tmp_path, "52-3b", "defer"))

    assert recorded == {"52-3b": "defer"}, "the heading id is keyed verbatim"
    resolved = gate_trail.resolve_recorded_verdicts(recorded, stories)
    assert resolved == {"52-3b-beta": "defer"}, "exactly the story that was driven"


def test_a_heading_matching_every_story_records_none_of_them(tmp_path):
    """An epic-wide heading names no single story, so no story inherits it.

    This is the uniqueness rule doing its job: rendering `## Story 52`'s verdict
    on all of 52's children is the fabrication the trail's `n/a` promise forbids.
    """
    stories = ["52-1-one", "52-2-two", "52-3-three"]
    recorded = gate_trail.recorded_verdicts(_log_with_verdict(tmp_path, "52", "advance"))

    assert recorded == {"52": "advance"}
    assert gate_trail.resolve_recorded_verdicts(recorded, stories) == {}


def test_a_short_heading_id_still_matches_its_full_slugged_story(tmp_path):
    """Headings carry the short id; `--story` carries the full slug.

    A real log writes `### Story 52-0a - the first batch` while the
    trail is invoked with `52-0a-the-first-batch`. Requiring equality
    would blank the verdict column on every real run, which is the failure mode
    the obvious "key it by the full id" fix would have introduced.
    """
    recorded = gate_trail.recorded_verdicts(_log_with_verdict(tmp_path, "52-0a", "defer"))
    resolved = gate_trail.resolve_recorded_verdicts(
        recorded, ["52-0a-the-first-batch"]
    )
    assert resolved == {"52-0a-the-first-batch": "defer"}


def test_gate_artifact_resolves_for_an_alphanumeric_story_id(tmp_path):
    """The trail resolves the same gate file `gate_eval.py` resolves.

    `gate_status_for` scoped by `numeric_prefix`, so `52-3b-…` truncated to `52`,
    nothing in a per-story directory is named `52`, and the cell read
    `Gate artifact: n/a` for a file sitting right there under its correct name.
    Reported at least six times across one epic. The assertion that matters is
    the AGREEMENT: both readers, same directory, same id, same file.

    NO TRACE REPORT HERE, DELIBERATELY. Every prior sighting was worked around by
    authoring `trace-<id>.md` with a `gateDecisionFile:` hint, and that hint
    rescues resolution even under the truncated scope — so a fixture carrying one
    reproduces the workaround, not the defect. The story's own slim gate file,
    standing alone, is the case that failed.
    """
    trace = tmp_path / "traceability"
    trace.mkdir()
    story = "52-3b-the-export-step-and-its-retries"
    (trace / f"gate-decision-{story}.json").write_text(
        json.dumps({"gate_status": "CONCERNS"}), encoding="utf-8"
    )

    status, source = gate_trail.gate_status_for(trace, story)
    assert (status, source) == ("CONCERNS", f"gate-decision-{story}.json")

    reasons: list[str] = []
    assert gate_eval.load_gate(trace, reasons, story)["gate_status"] == "CONCERNS"
    assert any(f"gate-decision-{story}.json" in r for r in reasons)


def test_a_story_with_its_own_gate_never_renders_a_neighbours_status(tmp_path):
    """The truncated scope did not only under-report; it could report a PASS.

    With the scope collapsed to the bare epic number, `_resolve_gate_file` matched
    nothing by id and fell through to the FIRST sorted trace report's hint - a
    neighbour's. `belongs()` then accepted it anyway, because `own_trace` is true
    whenever this story has any matching `.md` in the directory, which disarms
    the very narrowing whose docstring promises to stop "an unevaluated story
    with someone else's verdict - silently green".

    So a CONCERNS story rendered its neighbour's PASS. That is the direction that
    matters: a spurious PASS is the verdict nobody re-reads.
    """
    trace = tmp_path / "traceability"
    trace.mkdir()
    for story, status in (
        ("52-1a-the-sample-story", "PASS"),
        ("52-9a-the-login-form", "CONCERNS"),
    ):
        (trace / f"trace-{story}.md").write_text(
            f"---\nworkflowType: testarch-trace\ngateDecisionFile: gate-decision-{story}.json\n---\n# t\n",
            encoding="utf-8",
        )
        (trace / f"gate-decision-{story}.json").write_text(
            json.dumps({"gate_status": status}), encoding="utf-8"
        )

    status, source = gate_trail.gate_status_for(trace, "52-9a-the-login-form")
    assert (status, source) == (
        "CONCERNS",
        "gate-decision-52-9a-the-login-form.json",
    )
    # The oracle is agreement with the reader that actually decides.
    reasons: list[str] = []
    assert (
        gate_eval.load_gate(trace, reasons, "52-9a-the-login-form")["gate_status"]
        == status
    )


def test_gate_artifact_resolves_when_the_trace_report_carries_a_hint(tmp_path):
    """The hint path that every field workaround relied on still resolves."""
    trace = tmp_path / "traceability"
    trace.mkdir()
    story = "52-3b-the-export-step-and-its-retries"
    (trace / f"trace-{story}.md").write_text(
        f"---\nworkflowType: testarch-trace\ngateDecisionFile: gate-decision-{story}.json\n---\n# t\n",
        encoding="utf-8",
    )
    (trace / f"gate-decision-{story}.json").write_text(
        json.dumps({"gate_status": "PASS"}), encoding="utf-8"
    )
    assert gate_trail.gate_status_for(trace, story) == (
        "PASS",
        f"gate-decision-{story}.json",
    )


def test_trace_report_is_the_declared_one_not_the_alphabetical_first(tmp_path):
    """`nfr-assessment-<id>.md` sorts first and is not the trace report.

    `references/gate.md`'s non-web-stack path puts `nfr-assessment-`,
    `test-review-` and `trace-` files for one story in one directory. Selecting
    the first sorted id-match returned the NFR file, which carries no
    `gateDecisionFile` hint, so no gate resolved and the per-AC table vanished.
    """
    trace = tmp_path / "traceability"
    trace.mkdir()
    story = "52-3b-the-export"
    (trace / f"nfr-assessment-{story}.md").write_text(
        "# NFR\n\n**Overall Status:** CONCERNS\n", encoding="utf-8"
    )
    (trace / f"test-review-{story}.md").write_text("# Review\n", encoding="utf-8")
    (trace / f"trace-{story}.md").write_text(
        f"---\nworkflowType: testarch-trace\ngateDecisionFile: gate-decision-{story}.json\n---\n# t\n",
        encoding="utf-8",
    )
    (trace / f"gate-decision-{story}.json").write_text(
        json.dumps({"gate_status": "PASS"}), encoding="utf-8"
    )

    assert gate_trail.trace_report_path(trace, story).name == f"trace-{story}.md"
    assert gate_trail.gate_status_for(trace, story)[0] == "PASS"


def test_generic_named_single_story_dir_resolves_its_gate(tmp_path):
    """The documented isolate-into-a-fresh-dir workaround must actually work.

    `references/gate.md` sanctions isolating one story's artifacts under the
    generic names `trace.md` / `gate-decision.json`, and `gate_eval.py` resolves
    them. The trail rejected the resolved file afterwards, because a generic stem
    matches no story id - so the workaround recovered nothing and a third
    sighting reported byte-equal output to the un-worked-around render.
    """
    trace = tmp_path / "isolated"
    trace.mkdir()
    (trace / "trace.md").write_text(
        "---\nworkflowType: testarch-trace\ngateDecisionFile: gate-decision.json\n---\n# t\n",
        encoding="utf-8",
    )
    (trace / "gate-decision.json").write_text(
        json.dumps({"gate_status": "CONCERNS"}), encoding="utf-8"
    )
    assert gate_trail.gate_status_for(trace, "52-9a-the-login-form") == (
        "CONCERNS",
        "gate-decision.json",
    )


def test_a_shared_generic_summary_is_not_inherited_by_an_undriven_story(tmp_path):
    """The generic-name allowance must not fire in a per-story directory.

    `e2e-trace-summary.json` is written unconditionally and carries no story id.
    Accepting a generic name on the filename alone therefore hands its status to
    every story in the directory that wrote nothing - which is the exact
    fail-open the id-keying fixes exist to close, re-entering through the door
    opened for the isolated-directory workaround.

    The oracle is AGREEMENT: `gate_eval.py` fails closed for this story, so the
    trail must render `n/a`, not the summary's PASS.
    """
    trace = tmp_path / "traceability"
    trace.mkdir()
    (trace / "trace-52-1.md").write_text(
        "---\nworkflowType: testarch-trace\ngateDecisionFile: gate-decision-52-1.json\n---\n# t\n",
        encoding="utf-8",
    )
    (trace / "gate-decision-52-1.json").write_text(
        json.dumps({"gate_status": "PASS"}), encoding="utf-8"
    )
    (trace / "e2e-trace-summary.json").write_text(
        json.dumps({"gate_status": "PASS"}), encoding="utf-8"
    )

    assert gate_trail.gate_status_for(trace, "52-2-never-driven") == (None, None)
    reasons: list[str] = []
    assert gate_eval.load_gate(trace, reasons, "52-2-never-driven")["gate_status"] == "NOT_EVALUATED"
    # The story that DID write artifacts still resolves its own.
    assert gate_trail.gate_status_for(trace, "52-1")[1] == "gate-decision-52-1.json"


def test_a_scopes_summary_fallback_never_preempts_another_scopes_gate_file(tmp_path):
    """Every scope's gate file is tried before any scope's summary.

    Resolving each scope completely in turn let the FULL id's summary fallback
    answer first: `_resolve_gate_file` found nothing under `4-1-some-slug`, the
    same iteration fell to the epic-wide `e2e-trace-summary.json`, and the story's
    own `gate-decision-4-1.json` - reachable under the numeric prefix - was never
    read. CONCERNS rendered as PASS, which is a downgrade in the unsafe direction.
    """
    trace = tmp_path / "traceability"
    trace.mkdir()
    (trace / "trace-4-1.md").write_text(
        "---\nworkflowType: testarch-trace\ngateDecisionFile: gate-decision-4-1.json\n---\n# t\n",
        encoding="utf-8",
    )
    (trace / "gate-decision-4-1.json").write_text(
        json.dumps({"gate_status": "CONCERNS"}), encoding="utf-8"
    )
    (trace / "e2e-trace-summary.json").write_text(
        json.dumps({"gate_status": "PASS"}), encoding="utf-8"
    )

    assert gate_trail.gate_status_for(trace, "4-1-some-slug") == (
        "CONCERNS",
        "gate-decision-4-1.json",
    )


def test_reports_declaring_no_workflow_type_keep_sorted_first(tmp_path):
    """The workflowType preference must not resolve NOTHING for an old dir."""
    trace = tmp_path / "traceability"
    trace.mkdir()
    (trace / "trace-4-1.md").write_text("# plain trace report, no frontmatter\n", encoding="utf-8")
    assert gate_trail.trace_report_path(trace, "4-1").name == "trace-4-1.md"


# ---------------------------------------------------------------------------
# The light path: no acceptance checklist, and every source optional.
# ---------------------------------------------------------------------------


def test_light_story_section_from_trace_coverage_table(tmp_path):
    """With no acceptance checklist, the section is built from the trace report."""
    text = light_trail(tmp_path)
    body = section(text, "2-4")
    data = rows(body)

    assert [row[0] for row in data] == ["1", "2", "3", "4"]
    assert [row[1] for row in data] == [
        "`test_step4_has_four_and_clauses`",
        "`test_reds_unioned_not_new_authority`",
        "`test_formalize_clause_fail_closed`",
        "`test_clause_reuses_post_remediation_kernel`",
    ]
    assert {row[2] for row in data} == {"COVERED"}
    assert {row[3] for row in data} == {gate_eval.GATE_VERDICT["PASS"]}
    assert "trace-2-4.md" in body, "the section must name the artifact it synthesized from"


def test_light_trace_table_parsed_by_header_not_index(tmp_path):
    """A trace table without the house split column still yields the planned test.

    The fixture's columns are `AC | Verification | Status`, so a parser that
    indexes by position (the planned test is the third column in the house shape)
    reads the coverage status instead. Reading by header name is what keeps the
    planned-test cell correct.
    """
    fixture = (
        FIXTURES / "light" / "test-artifacts" / "traceability" / "trace-2-6.md"
    ).read_text(encoding="utf-8")
    header = next(ln for ln in fixture.splitlines() if ln.strip().startswith("| AC"))
    assert "Split" not in header, "the twin fixture must NOT carry the split column"

    text = light_trail(tmp_path)
    data = rows(section(text, "2-6"))
    assert [row[1] for row in data] == [
        "`test_ac1_same_line_conjunction`",
        "`test_ac2_exact_verdict_token`",
        "`test_ac3_single_bullet_scope_no_time_number`",
        "`test_ac4_cross_file_verdict_equality`",
    ]
    assert "COVERED" not in {row[1] for row in data}
    assert {row[2] for row in data} == {"COVERED"}


# TEA-authored trace reports, in the two shapes a real 1.27.2 run wrote. TEA's
# template defines no single matrix table, so the parser has to find the
# criterion-keyed table that names a planned test, and must never mistake TEA's
# gate-threshold tables (`| Criterion | Threshold | Actual | Status |`) for
# acceptance criteria.
_TEA_THRESHOLDS = """
| Criterion             | Threshold | Actual | Status  |
| --------------------- | --------- | ------ | ------- |
| P0 Coverage           | 100%      | 100%   | ✅ PASS |
| P1 Coverage           | 90%       | 100%   | ✅ PASS |
"""

_TEA_DESIGN_FIRST = (
    """
| AC | FRs | Test design ID | Priority | Risk links (test design) |
| -- | --- | -------------- | -------- | ------------------------ |
| AC1 | FR1 | 1.1-UNIT-001 | P0 | R-001 (6) |
| AC2 | FR2 | 1.1-UNIT-002 | P0 | R-001 (6) |

| Criterion | Description | Priority | Test ID | Test (node) | File:Line | Level | Cases | Result | Coverage |
| --------- | ----------- | -------- | ------- | ----------- | --------- | ----- | ----- | ------ | -------- |
| AC1 (FR1) | example | P0 | 1.1-UNIT-001 | `test_prd_example` | tests/test_core.py:8 | unit | 1 | 1/1 passed | FULL |
| AC2 (FR2) | folding | P0 | 1.1-UNIT-002 | `test_accents_fold` | tests/test_core.py:20 | unit | 3 | 3/3 passed | FULL |
"""
    + _TEA_THRESHOLDS
)

_TEA_MATRIX_FIRST = (
    """
| Criterion | Description | Priority | Test ID | Test file:line | Level | Pytest items (passed) | Coverage |
| --------- | ----------- | -------- | ------- | -------------- | ----- | --------------------- | -------- |
| AC1 | prints the slug | P1 | 1.2-INT-001 | `tests/test_cli.py:22` | integration | 4/4 | FULL ✅ |
| AC2 | empty slug | P1 | 1.2-INT-002 | `tests/test_cli.py:35` | integration | 3/3 | FULL ✅ |
"""
    + _TEA_THRESHOLDS
    + """
| AC | FRs | Test design ID | Priority | Risk links (test design) |
| -- | --- | -------------- | -------- | ------------------------ |
| AC1 | FR7 | 1.2-INT-001 | P1 | R-004 (4) |
"""
)


def test_tea_report_with_a_design_table_first_reads_the_matrix():
    rows_ = gate_trail.criterion_rows(_TEA_DESIGN_FIRST, prefer_tested=True)
    assert rows_ == [
        ("AC1 (FR1)", "`test_prd_example`", "1/1 passed"),
        ("AC2 (FR2)", "`test_accents_fold`", "3/3 passed"),
    ]


def test_tea_report_with_the_matrix_first_reads_tea_column_names():
    """`Test file:line` is the planned test, and with no `Result` header the
    pass count (`Pytest items (passed)`) is the result, never the coverage."""
    rows_ = gate_trail.criterion_rows(_TEA_MATRIX_FIRST, prefer_tested=True)
    assert rows_ == [
        ("AC1", "`tests/test_cli.py:22`", "4/4"),
        ("AC2", "`tests/test_cli.py:35`", "3/3"),
    ]


def test_no_test_column_anywhere_falls_back_and_never_reads_thresholds():
    """With no planned-test column anywhere, the trail must not render a gate
    threshold as a criterion with a PASS beside it."""
    design_only = _TEA_DESIGN_FIRST.split("| Criterion | Description")[0] + _TEA_THRESHOLDS
    for prefer_tested in (False, True):
        rows_ = gate_trail.criterion_rows(design_only, prefer_tested=prefer_tested)
        assert rows_ == [("AC1", "n/a", "n/a"), ("AC2", "n/a", "n/a")]


def test_a_report_with_only_threshold_tables_yields_no_criteria():
    assert gate_trail.criterion_rows(_TEA_THRESHOLDS, prefer_tested=True) == []


def test_tea_columns_are_picked_by_name_not_position():
    """Swap `Test ID` and `Test (node)`, and `Result` and `Coverage`: the same
    columns must be picked, the test node over the bare id and the result over
    the coverage status."""
    swapped = (
        "| Criterion | Test (node) | Test ID | Coverage | Result |\n"
        "| --------- | ----------- | ------- | -------- | ------ |\n"
        "| AC1 | `test_prd_example` | 1.1-UNIT-001 | FULL | 1/1 passed |\n"
    )
    assert gate_trail.criterion_rows(swapped, prefer_tested=True) == [
        ("AC1", "`test_prd_example`", "1/1 passed")
    ]


# Production acceptance checklists keep "the first criterion-keyed table wins":
# their first such table is the AC table, and later tables are inventories or
# case lists. Both shapes below are those of real checklists the tested-table
# preference misread when it applied to checklists too.
_CHECKLIST_WITH_INVENTORY = """
| AC | Pri | Risk ids | Level | Acceptance test file(s) |
|----|-----|----------|-------|--------------------------|
| 1. the export keeps its filter | P1 | R-01 | unit | `export-filter.test.ts` |

| # | File | Tests | Level | ACs |
|---|------|-------|-------|-----|
| 1 | `export-filter.test.ts` | 7 | unit | 1 |
"""

_CHECKLIST_WITH_CASE_TABLES = """
| AC | Claim | Priority | Planned assertion | Where |
|---|---|---|---|---|
| 1 | both formats offered | **P0** | unit test + fixture | C1.1, C1.2 |

| id | Test | Pri | RED because |
|---|---|---|---|
| C1.1 | the export lists every format | **P0** | the exporter does not exist |
"""


def test_a_checklist_keeps_its_ac_table_over_an_inventory():
    assert gate_trail.criterion_rows(_CHECKLIST_WITH_INVENTORY) == [
        ("1. the export keeps its filter", "n/a", "n/a")
    ]


def test_a_checklist_keeps_its_ac_table_over_a_case_table():
    assert gate_trail.criterion_rows(_CHECKLIST_WITH_CASE_TABLES) == [("1", "n/a", "n/a")]


def test_a_trace_never_lets_a_case_list_or_inventory_replace_its_ac_table():
    """The fail-open: an AC table with no recognised test column, followed by a
    case list marked PASS, rendered the case ids as criteria and dropped the AC."""
    case_list = (
        "| AC | Claim |\n| -- | ----- |\n| AC1 | import | \n| AC2 | fold |\n| AC3 | untested |\n\n"
        "| ID | Test | Status |\n| -- | ---- | ------ |\n"
        "| T1 | test_import | PASS |\n| T2 | test_fold | PASS |\n"
    )
    rows_ = gate_trail.criterion_rows(case_list, prefer_tested=True)
    assert [row[0] for row in rows_] == ["AC1", "AC2", "AC3"]
    assert gate_trail.criterion_rows(_CHECKLIST_WITH_INVENTORY, prefer_tested=True) == [
        ("1. the export keeps its filter", "n/a", "n/a")
    ]


def _tea_atdd_ac_table() -> str:
    """TEA 1.27.2's ATDD checklist AC table, as its template writes it. The ids
    are built rather than spelled, so this file carries no planning-style id."""
    rows = "".join(
        f"| AC-{n} | supplied/generated | criterion {n} |\n" for n in (1, 2, 3)
    )
    return (
        "| ID   | ID source          | Acceptance criterion     |\n"
        "| ---- | ------------------ | ------------------------ |\n" + rows
    )


def test_tea_atdd_checklist_ac_table_is_read_in_both_modes():
    """Its first criterion-like header is `ID`, which alone is ambiguous: the
    table's keys are all its criterion-like headers, `Acceptance criterion` too."""
    for prefer_tested in (False, True):
        rows_ = gate_trail.criterion_rows(_tea_atdd_ac_table(), prefer_tested=prefer_tested)
        assert [row[0] for row in rows_] == [f"AC-{n}" for n in (1, 2, 3)]


def test_tea_atdd_ac_table_is_not_replaced_by_a_following_case_list():
    case_list = "\n| ID | Test | Status |\n| -- | ---- | ------ |\n| T1 | test_login | PASS |\n"
    for prefer_tested in (False, True):
        rows_ = gate_trail.criterion_rows(_tea_atdd_ac_table() + case_list, prefer_tested=prefer_tested)
        assert [row[0] for row in rows_] == [f"AC-{n}" for n in (1, 2, 3)]


def test_a_case_list_never_stands_in_for_a_skipped_criterion_table():
    """`| Criterion | Description | Priority |` names no test, so it is set aside;
    a following `| ID | Test | Status |` case list must not take its place."""
    text = (
        "| Criterion | Description | Priority |\n| --------- | ----------- | -------- |\n"
        "| AC1 | import | P0 |\n| AC2 | fold | P1 |\n\n"
        "| ID | Test | Status |\n| -- | ---- | ------ |\n| T1 | test_import | PASS |\n"
    )
    for prefer_tested in (False, True):
        rows_ = gate_trail.criterion_rows(text, prefer_tested=prefer_tested)
        assert all(not row[0].startswith("T") for row in rows_), rows_


def test_coverage_standing_in_for_a_result_is_labelled():
    text = (
        "| Criterion | Test file:line | Coverage |\n| --------- | -------------- | -------- |\n"
        "| AC1 | `tests/test_cli.py:22` | FULL |\n"
    )
    assert gate_trail.criterion_rows(text, prefer_tested=True) == [
        ("AC1", "`tests/test_cli.py:22`", "coverage: FULL")
    ]


def test_light_profile_ignores_a_checklist_that_happens_to_exist(tmp_path):
    """The acceptance checklist is a production source only.

    A light run has none by design; if a stale one is lying around, the trace
    report - the light profile's actual oracle - still decides what is rendered.
    """
    root = copy_fixture("light", tmp_path)
    (root / "test-artifacts" / "atdd-checklist-2-4.md").write_text(
        "| AC | Planned test | Result |\n|---|---|---|\n| 99 | `stale_test` | STALE |\n",
        encoding="utf-8",
    )
    run_dir = tmp_path / "run"
    run_trail(
        run_dir=run_dir,
        profile="light",
        stories=["2-4"],
        impl_artifacts=root / "impl-artifacts",
        trace_output=root / "test-artifacts" / "traceability",
        test_artifacts=root / "test-artifacts",
        decision_log=root / "decision-log.md",
        repo=tmp_path,
        epic="2",
    )
    body = section((run_dir / "gate-trail.md").read_text(encoding="utf-8"), "2-4")
    assert "stale_test" not in body
    assert "`test_step4_has_four_and_clauses`" in body


# ---------------------------------------------------------------------------
# A checklist test column the trail cannot read (#284). `references/define-done.md`
# has ATDD head the column `Planned test`. The trail also reads define-done's own
# wording, `Planned test(s)`, and when a production story's criteria come from a
# checklist table with no test column it reads, the story's section says so on
# one line instead of leaving `n/a` in every planned-test cell unexplained.
# ---------------------------------------------------------------------------

# Define-done's ATDD step is read through the one reader its own prose test
# keeps, loaded under a name of its own, so the step's boundary is spelled once.
_DEFINE_DONE_PROSE = _load(
    "define_done_checklist_header_for_gate_trail",
    Path(__file__).resolve().parent / "test_define_done_checklist_header.py",
)
_NOTE_PREFIX = "- Planned tests:"
_UNREAD_STORY = "61-1-sample-story"
_READ_STORY = "61-2-sample-story"
_PLANNED = (
    "`tests/acceptance/sb-1.spec.ts` -> `the first criterion holds`",
    "`tests/acceptance/sb-2.spec.ts` -> `the second criterion holds`",
)
# The statement in `story_section` that decides the note, as the script spells
# it. The twins replace it to build a trail that never notes, or always does.
_NOTE_RULE = "unread_test_column = bool(criteria_source) and not reads_tests"


def _checklist_with(header: str | None, cells: tuple[str, str] = _PLANNED) -> str:
    """A checklist holding TEA 1.27.2's AC table (`| ID | ID source |
    Acceptance criterion |`), with a fourth column headed `header`, or none
    when `header` is None. Ids are built, not spelled."""
    head = "| ID | ID source | Acceptance criterion |"
    rule = "| -- | --------- | -------------------- |"
    if header is not None:
        head += f" {header} |"
        rule += " --- |"
    body = ""
    for n, cell in zip((1, 2), cells):
        body += f"| AC-{n} | supplied | criterion {n} |" + (f" {cell} |" if header is not None else "") + "\n"
    return (
        "---\nworkflowType: 'testarch-atdd'\n---\n\n# ATDD Checklist\n\n"
        f"## Acceptance Criteria\n\n{head}\n{rule}\n{body}"
    )


def _later_table() -> str:
    rows_ = "".join(f"| AC-{n} | {cell} |\n" for n, cell in zip((1, 2), _PLANNED))
    return "\n## Acceptance Criteria Coverage\n\n| AC | Planned test |\n| -- | ------------ |\n" + rows_


def _later_list() -> str:
    return "\n## Red-Phase Test Scaffolds Created\n\n" + "".join(f"- {cell}\n" for cell in _PLANNED)


def _write_trace(trace: Path, story: str) -> None:
    rows_ = "".join(f"| AC-{n} | `test_trace_{n}` | PASS |\n" for n in (1, 2))
    (trace / f"trace-{story}.md").write_text(
        "---\nworkflowType: 'testarch-trace'\n---\n\n| AC | Test | Result |\n| -- | ---- | ------ |\n" + rows_,
        encoding="utf-8",
    )


def _render_stories(
    tmp_path: Path,
    checklists: dict[str, str | None],
    *,
    traced: tuple[str, ...] = (),
    profile: str = "production",
    trail=None,
) -> str:
    """Render, in process, one section per story in `checklists`: its checklist
    text, or no checklist for None, and a trace report for each `traced` id.
    `trail` is the module to render with, a mutant in the twins."""
    test_artifacts = tmp_path / "test-artifacts"
    trace = test_artifacts / "traceability"
    impl = tmp_path / "impl-artifacts"
    trace.mkdir(parents=True)
    impl.mkdir()
    for story, text in checklists.items():
        if text is not None:
            (test_artifacts / f"atdd-checklist-{story}.md").write_text(text, encoding="utf-8")
    for story in traced:
        _write_trace(trace, story)
    return (trail or gate_trail).render(
        list(checklists),
        epic="61",
        profile=profile,
        impl_artifacts=impl,
        test_artifacts=test_artifacts,
        trace_output=trace,
        decision_log=None,
        repo=tmp_path,
    )


def _mutant(old: str, new: str) -> types.ModuleType:
    """gate_trail.py with one statement replaced, loaded as a module of its own."""
    source = SCRIPT.read_text(encoding="utf-8")
    assert source.count(old) == 1, f"the mutated statement moved: {old!r}"
    module = types.ModuleType("gate_trail_mutant")
    module.__file__ = str(SCRIPT)
    exec(compile(source.replace(old, new), str(SCRIPT), "exec"), module.__dict__)  # noqa: S102
    return module


def _notes(body: str) -> list[str]:
    return [line for line in body.splitlines() if line.startswith(_NOTE_PREFIX)]


def _define_done_headers() -> list[str]:
    """The test-column headers define-done's ATDD step names."""
    return _DEFINE_DONE_PROSE._named_headers(_DEFINE_DONE_PROSE._text())


def _note_failures(text: str, story: str) -> list[str]:
    """What the story's section lacks of the note: exactly one note line, alone
    on its line, saying every row reads `n/a` and why, naming the checklist and
    the header define-done asks for, over rows whose planned-test cells all
    read `n/a`."""
    body = section(text, story)
    notes = _notes(body)
    if len(notes) != 1:
        return [f"{len(notes)} note lines, not one"]
    note = notes[0]
    found = []
    lines = body.splitlines()
    if not lines[lines.index(note) + 1].startswith("- Gate artifact:"):
        found.append("the note is not one line of its own")
    if not note.startswith(f"{_NOTE_PREFIX} {gate_trail.NA} in every row, because "):
        found.append("the note does not say every planned-test cell reads n/a")
    if "has no test column under a header this trail reads" not in note:
        found.append("the note does not say why")
    if f"atdd-checklist-{story}.md" not in note:
        found.append("the note does not name the checklist")
    if f"`{gate_trail.CHECKLIST_TEST_HEADER}`" not in note:
        found.append("the note does not name the header the trail reads")
    if [f"`{header}`" in note for header in _define_done_headers()] != [True]:
        found.append("the note does not name the one header define-done asks for")
    if [row[0] for row in rows(body)] != [f"AC-{n}" for n in (1, 2)]:
        found.append("the criteria are not the checklist's")
    if any(row[1] != "n/a" for row in rows(body)):
        found.append("a planned-test cell reads other than n/a")
    return found


@pytest.mark.parametrize("header", ["Planned test(s)", "**Planned test(s)**", "`Planned Test(s)`"])
def test_define_dones_own_wording_is_a_test_header_the_trail_reads(header):
    rows_ = gate_trail.criterion_rows(_checklist_with(header))
    assert rows_ == [(f"AC-{n}", cell, "n/a") for n, cell in zip((1, 2), _PLANNED)]


def test_the_planned_tests_wording_pin_reds_on_the_header_list_before_it(monkeypatch):
    """Twin: without `planned test(s)` in the list, the same table reads `n/a`."""
    assert "planned test(s)" in gate_trail._TEST_HEADER_PREFERENCE
    monkeypatch.setattr(
        gate_trail,
        "_TEST_HEADER_PREFERENCE",
        tuple(h for h in gate_trail._TEST_HEADER_PREFERENCE if h != "planned test(s)"),
    )
    rows_ = gate_trail.criterion_rows(_checklist_with("Planned test(s)"))
    assert [row[1] for row in rows_] == ["n/a", "n/a"]


def test_the_note_names_a_header_the_trail_reads():
    assert gate_trail._normalize_header(gate_trail.CHECKLIST_TEST_HEADER) in gate_trail._TEST_HEADER_PREFERENCE
    assert gate_trail.CHECKLIST_TEST_HEADER in _define_done_headers()


def _threshold_table_first(text: str) -> str:
    """`text` with TEA's gate-threshold table ahead of its AC table: keyed by a
    bare `Criterion` and naming no test, the trail skips it."""
    threshold = (
        "## Gate Thresholds\n\n| Criterion | Threshold | Actual | Status |\n"
        "| -- | -- | -- | -- |\n| P0 coverage | 100% | 100% | PASS |\n\n"
    )
    return text.replace("## Acceptance Criteria\n\n", threshold + "## Acceptance Criteria\n\n", 1)


def _bare_keyed_checklist() -> str:
    """A checklist whose AC table is keyed only by bare `ID` and `Criterion`
    headers and names its tests under a header the trail does not read."""
    rows_ = "".join(f"| AC-{n} | criterion {n} | {cell} |\n" for n, cell in zip((1, 2), _PLANNED))
    return (
        "# ATDD Checklist\n\n## Acceptance Criteria\n\n"
        "| ID | Criterion | Primary red-phase leaf |\n| -- | -- | -- |\n" + rows_
    )


_UNREAD_LAYOUTS = {
    "another-header": _checklist_with("Primary red-phase leaf"),
    "tea-table-alone": _checklist_with(None),
    "tea-table-then-a-later-table": _checklist_with(None) + _later_table(),
    "tea-table-then-a-list": _checklist_with(None) + _later_list(),
    "gate-threshold-table-then-tea-table": _threshold_table_first(_checklist_with(None)),
}


@pytest.mark.parametrize("layout", sorted(_UNREAD_LAYOUTS))
def test_a_checklist_whose_test_column_the_trail_cannot_read_says_so(tmp_path, layout):
    """The note is in that story's section alone: a story beside it whose
    checklist heads the column `Planned test` shows its tests and no note."""
    text = _render_stories(
        tmp_path, {_UNREAD_STORY: _UNREAD_LAYOUTS[layout], _READ_STORY: _checklist_with("Planned test")}
    )
    assert _note_failures(text, _UNREAD_STORY) == []
    read = section(text, _READ_STORY)
    assert _notes(read) == []
    assert [row[1] for row in rows(read)] == list(_PLANNED)


@pytest.mark.parametrize("layout", sorted(_UNREAD_LAYOUTS))
def test_the_note_pin_reds_on_a_trail_that_prints_no_note(tmp_path, layout):
    """Twin: a trail that never notes fails the pin on every layout."""
    never = _mutant(_NOTE_RULE, "unread_test_column = False")
    text = _render_stories(tmp_path, {_UNREAD_STORY: _UNREAD_LAYOUTS[layout]}, trail=never)
    assert _note_failures(text, _UNREAD_STORY) == ["0 note lines, not one"]


# One clause of the note's reason each: (what the script spells, the mutant's
# spelling, the failure the pin must report).
_NOTE_REASON_MUTANTS = {
    "some-rows": (
        "in every row, because",
        "in some rows, because",
        "the note does not say every planned-test cell reads n/a",
    ),
    "another-reason": (
        "has no test column under a header this trail ",
        "has its tests under a header this trail ",
        "the note does not say why",
    ),
}


@pytest.mark.parametrize("mutant", sorted(_NOTE_REASON_MUTANTS))
def test_the_note_pin_reds_on_a_note_that_misstates_its_reason(tmp_path, mutant):
    """Twin: a note that says less than every row, or gives another reason,
    fails the pin on exactly that clause."""
    old, new, failure = _NOTE_REASON_MUTANTS[mutant]
    text = _render_stories(tmp_path, {_UNREAD_STORY: _UNREAD_LAYOUTS["another-header"]}, trail=_mutant(old, new))
    assert _note_failures(text, _UNREAD_STORY) == [failure]


_NO_NOTE_CASES = {
    # A column the trail reads, one cell left empty (an operator-evidence AC).
    "planned-test-with-an-empty-cell": (
        {_UNREAD_STORY: _checklist_with("Planned test", (_PLANNED[0], ""))},
        (),
        "production",
    ),
    "planned-test-s": ({_UNREAD_STORY: _checklist_with("Planned test(s)")}, (), "production"),
    "no-checklist-trace-report": ({_UNREAD_STORY: None}, (_UNREAD_STORY,), "production"),
    "checklist-without-a-criteria-table": (
        {_UNREAD_STORY: "# ATDD Checklist\n\n1. criterion one\n2. criterion two\n"},
        (_UNREAD_STORY,),
        "production",
    ),
    "light-profile-ignores-the-checklist": (
        {_UNREAD_STORY: _checklist_with("Primary red-phase leaf")},
        (_UNREAD_STORY,),
        "light",
    ),
    "nothing-at-all": ({_UNREAD_STORY: None}, (), "production"),
    # Keyed only by bare headers with no test column it reads: skipped, so the
    # criteria come from the trace report.
    "bare-keyed-table-falls-to-the-trace-report": (
        {_UNREAD_STORY: _bare_keyed_checklist()},
        (_UNREAD_STORY,),
        "production",
    ),
}


@pytest.mark.parametrize("case", sorted(_NO_NOTE_CASES))
def test_no_note_where_the_planned_tests_were_read_or_not_sought_in_a_checklist(tmp_path, case):
    checklists, traced, profile = _NO_NOTE_CASES[case]
    text = _render_stories(tmp_path, checklists, traced=traced, profile=profile)
    assert _notes(section(text, _UNREAD_STORY)) == []


def test_an_empty_cell_under_a_column_the_trail_reads_is_its_only_n_a(tmp_path):
    checklists, traced, profile = _NO_NOTE_CASES["planned-test-with-an-empty-cell"]
    body = section(_render_stories(tmp_path, checklists, traced=traced, profile=profile), _UNREAD_STORY)
    assert [row[1] for row in rows(body)] == [_PLANNED[0], "n/a"]


@pytest.mark.parametrize("case", sorted(_NO_NOTE_CASES))
def test_the_no_note_pin_reds_on_a_trail_that_notes_every_story(tmp_path, case):
    """Twin: a trail that prints the note on every story fails the pin above."""
    always = _mutant(_NOTE_RULE, "unread_test_column = True")
    checklists, traced, profile = _NO_NOTE_CASES[case]
    text = _render_stories(tmp_path, checklists, traced=traced, profile=profile, trail=always)
    assert len(_notes(section(text, _UNREAD_STORY))) == 1


# A checklist that gives the trail no criteria: define-done says they then come
# from the trace report, with no note.
_NO_CRITERIA_LAYOUTS = {
    "a-list": "# ATDD Checklist\n\n## Acceptance Criteria\n\n" + "".join(f"{n}. criterion {n}\n" for n in (1, 2)),
    "a-bare-keyed-table": _bare_keyed_checklist(),
}
# The trail's fallback to the trace report, and its skip of a bare-keyed table
# that names no test it reads, each as the script spells it.
_TRACE_FALLBACK = "rows = criterion_rows(trace_text, prefer_tested=True)"
_BARE_SKIP = '_AMBIGUOUS_AC_HEADERS = frozenset({"id", "criterion", "criteria"})'


def _trace_fallback_failures(text: str, story: str) -> list[str]:
    """What the story's section lacks of criteria taken from its trace report:
    the trace report named as their source, its rows and tests, and no note."""
    body = section(text, story)
    found = []
    if f"- Criteria and planned tests: trace-{story}.md" not in body.splitlines():
        found.append("the criteria do not come from the trace report")
    if [row[:2] for row in rows(body)] != [[f"AC-{n}", f"`test_trace_{n}`"] for n in (1, 2)]:
        found.append("the rows are not the trace report's")
    if _notes(body):
        found.append("a note line")
    return found


@pytest.mark.parametrize("layout", sorted(_NO_CRITERIA_LAYOUTS))
def test_a_checklist_that_gives_no_criteria_leaves_them_to_the_trace_report(tmp_path, layout):
    text = _render_stories(tmp_path, {_UNREAD_STORY: _NO_CRITERIA_LAYOUTS[layout]}, traced=(_UNREAD_STORY,))
    assert _trace_fallback_failures(text, _UNREAD_STORY) == []


@pytest.mark.parametrize(
    "layout, old, new",
    [
        ("a-list", _TRACE_FALLBACK, "rows = []"),
        ("a-bare-keyed-table", _TRACE_FALLBACK, "rows = []"),
        ("a-bare-keyed-table", _BARE_SKIP, "_AMBIGUOUS_AC_HEADERS = frozenset()"),
    ],
)
def test_the_trace_fallback_pin_reds_on_a_trail_that_keeps_the_checklist(tmp_path, layout, old, new):
    """Twin: a trail with no fallback, or one that takes a bare-keyed table as
    the criteria, fails the pin."""
    text = _render_stories(
        tmp_path, {_UNREAD_STORY: _NO_CRITERIA_LAYOUTS[layout]}, traced=(_UNREAD_STORY,), trail=_mutant(old, new)
    )
    assert "the criteria do not come from the trace report" in _trace_fallback_failures(text, _UNREAD_STORY)


def _untested_summary() -> str:
    return "| AC | Description |\n| -- | -- |\n" + "".join(f"| AC-{n} | criterion {n} |\n" for n in (1, 2))


def _tested_table(key: str) -> str:
    return f"| {key} | Test | Result |\n| -- | -- | -- |\n" + "".join(f"| AC-{n} | `t{n}` | PASS |\n" for n in (1, 2))


_UNTESTED_ROWS = [(f"AC-{n}", "n/a", "n/a") for n in (1, 2)]
_TESTED_ROWS = [(f"AC-{n}", f"`t{n}`", "PASS") for n in (1, 2)]
# The trace-report mode (`prefer_tested`): its rows, and whether the table they
# came from carries a test column the trail reads.
_PREFER_TESTED_CASES = {
    "an-untested-table-alone": (_untested_summary(), _UNTESTED_ROWS, False),
    "a-tested-id-table-alone": (_tested_table("ID"), _TESTED_ROWS, True),
    "an-untested-summary-then-an-id-case-list": (
        _untested_summary() + "\n" + _tested_table("ID"),
        _UNTESTED_ROWS,
        False,
    ),
    "an-untested-summary-then-a-matrix": (_untested_summary() + "\n" + _tested_table("AC"), _TESTED_ROWS, True),
}


@pytest.mark.parametrize("case", sorted(_PREFER_TESTED_CASES))
def test_the_test_column_flag_in_trace_report_mode(case):
    text, expected, tested = _PREFER_TESTED_CASES[case]
    assert gate_trail._criterion_table(text, prefer_tested=True) == (expected, tested)
    assert gate_trail.criterion_rows(text, prefer_tested=True) == expected


@pytest.mark.parametrize("new", ["first_tested = True", "first_tested = False"])
def test_the_test_column_flag_pin_reds_on_a_constant_flag(new):
    """Twin: a flag that ignores the first table's test column fails a case."""
    trail = _mutant("first_tested = test_at is not None", new)
    assert any(
        trail._criterion_table(text, prefer_tested=True) != (expected, tested)
        for text, expected, tested in _PREFER_TESTED_CASES.values()
    )


def test_missing_source_renders_na_without_raising(tmp_path):
    """A story with every optional source missing renders, it does not fail.

    Strip the fail-soft read wrapper and the missing checklist and baseline
    propagate an OSError instead: the synthesizer raises where it should have
    rendered a cell, and this reds on the non-zero exit.
    """
    empty_impl = tmp_path / "impl-artifacts"
    empty_trace = tmp_path / "traceability"
    empty_impl.mkdir()
    empty_trace.mkdir()
    run_dir = tmp_path / "run"

    proc = run_trail(
        run_dir=run_dir,
        profile="production",
        stories=["9-9"],
        impl_artifacts=empty_impl,
        trace_output=empty_trace,
        decision_log=tmp_path / "nowhere" / "decision-log.md",
        repo=tmp_path,
        epic="9",
    )
    assert "Traceback" not in proc.stderr

    body = section((run_dir / "gate-trail.md").read_text(encoding="utf-8"), "9-9")
    data = rows(body)
    assert len(data) == 1
    assert data[0] == ["n/a", "n/a", "n/a", "n/a", "n/a"]


def test_missing_baseline_renders_na_commit_cell(tmp_path):
    """A story whose baseline was never recorded renders n/a for its commit.

    It must not abort the trail: the stories around it still render their own
    commit ranges.
    """
    text = production_trail(tmp_path)

    without_baseline = rows(section(text, "7-4"))
    assert {row[4] for row in without_baseline} == {"n/a"}

    with_baseline = rows(section(text, "7-1"))
    assert {row[4] for row in with_baseline} != {"n/a"}
    assert all(row[4].startswith("`") for row in with_baseline)


def test_commit_cell_lists_shas_from_the_recorded_baseline_range(tmp_path):
    """The commit column is the real git range between recorded baselines.

    The last story's range ends at HEAD, and a range with nothing in it is
    reported as such - an observation for the reader, never a verdict.
    """
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@t")
    _git(repo, "config", "user.name", "t")
    shas = []
    for index in range(3):
        (repo / f"f{index}.txt").write_text(f"{index}\n", encoding="utf-8")
        _git(repo, "add", ".")
        _git(repo, "-c", "commit.gpgsign=false", "commit", "-q", "-m", f"change {index}")
        shas.append(_git(repo, "rev-parse", "HEAD"))

    impl = tmp_path / "impl-artifacts"
    impl.mkdir()
    (impl / ".baseline-9-1").write_text(shas[0] + "\n", encoding="utf-8")
    (impl / ".baseline-9-2").write_text(shas[2] + "\n", encoding="utf-8")

    run_dir = tmp_path / "run"
    run_trail(
        run_dir=run_dir,
        profile="light",
        stories=["9-1", "9-2"],
        impl_artifacts=impl,
        repo=repo,
        epic="9",
    )
    text = (run_dir / "gate-trail.md").read_text(encoding="utf-8")

    first = rows(section(text, "9-1"))[0][4]
    assert shas[1][:7] in first and shas[2][:7] in first
    assert shas[0][:7] not in first, "the baseline itself is the range start, not a story commit"

    last = rows(section(text, "9-2"))[0][4]
    assert "no commits in range" in last


def _commit_range_repo(tmp_path):
    """A three-commit repo plus an impl-artifacts dir, for the range tests below."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@t")
    _git(repo, "config", "user.name", "t")
    shas = []
    for index in range(3):
        (repo / f"f{index}.txt").write_text(f"{index}\n", encoding="utf-8")
        _git(repo, "add", ".")
        _git(repo, "-c", "commit.gpgsign=false", "commit", "-q", "-m", f"change {index}")
        shas.append(_git(repo, "rev-parse", "HEAD"))
    impl = tmp_path / "impl-artifacts"
    impl.mkdir()
    return repo, impl, shas


def test_a_story_that_committed_is_not_rendered_as_having_committed_nothing(tmp_path):
    """The `.commit-<story>` marker closes a story's range without a neighbour.

    THE DEFECT THIS PINS, observed in the field: story 9-1 committed, and the
    NEXT story's baseline marker was residue anchored at 9-1's own head sha. The
    range end was inferred from that neighbour, so it collapsed to `X..X` and the
    trail rendered `(no commits in range)` for a story with a commit sitting in
    the log. Inference from baselines alone could not tell that apart from a story
    that legitimately committed nothing, which is why the end sha is now recorded
    by the step that makes the commit instead of guessed afterwards.
    """
    repo, impl, shas = _commit_range_repo(tmp_path)
    (impl / ".baseline-9-1").write_text(shas[0] + "\n", encoding="utf-8")
    # residue: the later story is anchored at 9-1's OWN head, collapsing 9-1's
    # inferred range to shas[2]..shas[2]
    (impl / ".baseline-9-2").write_text(shas[2] + "\n", encoding="utf-8")
    (impl / ".commit-9-1").write_text(shas[2] + "\n", encoding="utf-8")

    run_dir = tmp_path / "run"
    run_trail(
        run_dir=run_dir,
        profile="light",
        stories=["9-1", "9-2"],
        impl_artifacts=impl,
        repo=repo,
        epic="9",
    )
    cell = rows(section((run_dir / "gate-trail.md").read_text(encoding="utf-8"), "9-1"))[0][4]

    assert "no commits in range" not in cell, cell
    assert shas[1][:7] in cell and shas[2][:7] in cell, cell
    assert shas[0][:7] not in cell, "the baseline is the range start, not a story commit"


def test_a_story_that_really_committed_nothing_still_says_so(tmp_path):
    """The marker must not manufacture commits for a story that made none.

    An escalated story leaves a baseline (step 0 writes it before any
    implementation) and no `.commit-` marker, because step 4 never ran. It falls
    back to the old inference and still reports an empty range - the observation
    the commit cell is documented to make, and the false-positive direction the
    previous comment refused to trade for.
    """
    repo, impl, shas = _commit_range_repo(tmp_path)
    (impl / ".baseline-9-1").write_text(shas[2] + "\n", encoding="utf-8")

    run_dir = tmp_path / "run"
    run_trail(
        run_dir=run_dir,
        profile="light",
        stories=["9-1"],
        impl_artifacts=impl,
        repo=repo,
        epic="9",
    )
    cell = rows(section((run_dir / "gate-trail.md").read_text(encoding="utf-8"), "9-1"))[0][4]

    assert "no commits in range" in cell, cell


def test_execute_orders_the_end_sha_marker_to_be_written_and_refreshed():
    """The reader is only correct if the step that commits actually writes it.

    `.commit-<story>` is the one step-0-family marker whose rule is refresh
    rather than keep, so both halves have to be ordered: written at step 4, and
    rewritten at step 5 after an amend or a remediation re-commit. A reader
    pointed at a marker nobody writes silently falls back forever.
    """
    execute = (SCRIPTS.parent / "references" / "execute.md").read_text(encoding="utf-8")

    assert ".commit-<story_id>" in execute
    assert execute.count(".commit-<story_id>") >= 2, "step 4 writes it; step 5 must refresh it"
    assert re.search(r"refreshed, not preserved", execute), (
        "the refresh rule must be stated, or a reader keeps a stale end sha after an amend"
    )


# ---------------------------------------------------------------------------
# The story list is an argument, not a source: fail-soft does not cover it.
# ---------------------------------------------------------------------------


def test_zero_stories_is_refused_and_nothing_is_written(tmp_path):
    # The fail-open this closes: naming no story used to exit 0 and write a
    # well-formed trail of zero sections - an evidence artifact that traces
    # nothing, which the stage then names in the run report as delivered
    # evidence. Refusal must happen before anything lands on disk.
    run_dir = tmp_path / "run"
    proc = run_trail(run_dir=run_dir, profile="light", stories=[], expect_ok=False)

    assert proc.returncode == 2
    assert "--story" in proc.stderr
    assert not (run_dir / "gate-trail.md").exists()
    # Refused up front, so not even the run folder is created.
    assert not run_dir.exists()


def test_blank_story_id_is_refused(tmp_path):
    # The same error wearing a value: a blank id otherwise renders an anonymous
    # section of nothing but `n/a`, which reads as a story that was gated and
    # came back empty rather than one that was never named.
    run_dir = tmp_path / "run"
    proc = run_trail(run_dir=run_dir, profile="light", stories=[""], expect_ok=False)

    assert proc.returncode == 2
    assert "--story values must be non-empty story ids" in proc.stderr
    assert not (run_dir / "gate-trail.md").exists()


def test_one_story_still_renders(tmp_path):
    # Anti-vacuous twin: the guard keys on the EMPTY/blank list and nothing
    # else, so the ordinary single-story invocation is untouched.
    run_dir = tmp_path / "run"
    # repo is pinned to tmp_path so the commit-range lookup can never shell out
    # against the runner's CWD; hermetic by construction, not by the accident of
    # --impl-artifacts being absent.
    proc = run_trail(run_dir=run_dir, profile="light", stories=["4-1"], repo=tmp_path)

    assert proc.returncode == 0
    assert (run_dir / "gate-trail.md").exists()


def test_finalize_states_the_story_ids_are_required():
    """The stage must say the ids are required and that refusal is not a halt.

    Without this the section reads as best-effort: it sits under a paragraph
    promising every source is optional, so a conductor can reasonably take the
    whole invocation as fail-soft.
    """
    text = FINALIZE.read_text(encoding="utf-8")
    match = re.search(r"^## Gate trail\s*$(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    assert match, "finalize.md has no `## Gate trail` section"
    body = match.group(1)

    assert "required" in body.lower(), "the section must state the story ids are required"
    # The refusal must be classified, or a hard exit at the SECOND of finalize's
    # sections reads as an escalation and strands every step after it.
    assert "invocation error" in body.lower()
    assert "not a gate verdict" in body.lower()
    assert re.search(r"continue through the remaining finalize steps", body, re.I), (
        "the section must tell the conductor to finish the remaining finalize steps"
    )


# ---------------------------------------------------------------------------
# House rules: the shipped surfaces describe behavior, never a plan identifier.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "path",
    [
        SCRIPT,
        FINALIZE,
        Path(__file__),
        # The resolution property file builds artifact fixtures with a criterion
        # table, which is exactly where an `AC-<n>` reaches a shipped surface by
        # habit. It was in the list of files that could drift before it was in
        # the list of files this checks.
        Path(__file__).resolve().parent / "test_artifact_resolution_property.py",
    ],
)
def test_shipped_surfaces_cite_no_plan_identifiers(path: Path):
    text = path.read_text(encoding="utf-8")
    if path == Path(__file__):
        # This test names the patterns it forbids; skip its own definition lines.
        text = text.split("# House rules:")[0]
    for pattern in (r"\bFR-\d", r"\bAD-\d", r"\bNFR-\d", r"\bOQ-\d", r"\bINV-\d", r"\bAC-\d"):
        assert not re.search(pattern, text), f"{path.name} cites {pattern}"


# ---------------------------------------------------------------------------
# The two remaining ways `belongs()` could be disarmed, both of which handed an
# undriven story somebody else's PASS.
# ---------------------------------------------------------------------------


def _declared_trace(trace: Path, story: str) -> None:
    (trace / f"trace-{story}.md").write_text(
        "---\nworkflowType: testarch-trace\n"
        f"gateDecisionFile: gate-decision-{story}.json\n---\n# t\n",
        encoding="utf-8",
    )


def _slim(trace: Path, story: str, status: str) -> None:
    (trace / f"gate-decision-{story}.json").write_text(
        json.dumps({"gate_status": status}), encoding="utf-8"
    )


def test_alphanumeric_child_story_never_inherits_the_epic_rollups_pass(tmp_path):
    """`numeric_prefix('52-7f-never-driven')` is `52`: the EPIC id, not a shorter
    spelling of the story.

    The epic roll-up writes `trace-52.md` / `gate-decision-52.json` into the same
    shared directory, so the truncated scope matched a real artifact set and a
    story nobody ever drove rendered the epic's PASS as its own verdict.
    """
    trace = tmp_path / "traceability"
    trace.mkdir()
    # the epic roll-up, PASS
    _declared_trace(trace, "52")
    _slim(trace, "52", "PASS")
    # a genuinely driven sibling, so the directory is per-story-named
    _declared_trace(trace, "52-1a")
    _slim(trace, "52-1a", "CONCERNS")

    status, source = gate_trail.gate_status_for(trace, "52-7f-never-driven")

    assert (status, source) == (None, None), (
        "an undriven child story resolved %r from %r" % (status, source)
    )


def test_the_epic_rollup_still_resolves_its_own_gate(tmp_path):
    """Control for the test above. Narrowing the prefix scope must not make the
    epic's own roll-up unresolvable — without this, the assertion above would
    also pass on a build that simply stopped resolving anything."""
    trace = tmp_path / "traceability"
    trace.mkdir()
    _declared_trace(trace, "52")
    _slim(trace, "52", "PASS")
    _declared_trace(trace, "52-1a")
    _slim(trace, "52-1a", "CONCERNS")

    assert gate_trail.gate_status_for(trace, "52") == ("PASS", "gate-decision-52.json")
    assert gate_trail.gate_status_for(trace, "52-1a") == (
        "CONCERNS",
        "gate-decision-52-1a.json",
    )


def test_slug_suffixed_story_still_resolves_through_the_prefix_fallback(tmp_path):
    """The fallback the prefix scope exists FOR must survive the narrowing.

    `4-1-some-slug` keeps a complete `<epic>-<story>` prefix, so it still resolves
    `gate-decision-4-1.json`. This is the case the scope was added for.
    """
    trace = tmp_path / "traceability"
    trace.mkdir()
    _declared_trace(trace, "4-1")
    _slim(trace, "4-1", "PASS")

    assert gate_trail.gate_status_for(trace, "4-1-some-slug") == (
        "PASS",
        "gate-decision-4-1.json",
    )


def test_a_story_with_only_an_nfr_file_does_not_claim_a_trace_report(tmp_path):
    """`own_trace` disarms `belongs()` entirely, so it must mean what it says.

    `references/gate.md` ORDERS the non-web author to write `nfr-assessment-<id>.md`
    into this same directory. Computed from any id-matching `*.md`, `own_trace`
    was true for a story that produced only that file — and the always-written
    `e2e-trace-summary.json` was then accepted as its gate.
    """
    trace = tmp_path / "traceability"
    trace.mkdir()
    (trace / "e2e-trace-summary.json").write_text(
        json.dumps({"gate_status": "PASS"}), encoding="utf-8"
    )
    # a driven sibling, so the directory is not the isolated single-story shape
    _declared_trace(trace, "52-1a")
    _slim(trace, "52-1a", "CONCERNS")
    # the undriven story wrote ONLY its NFR file - no workflowType frontmatter
    (trace / "nfr-assessment-52-7f.md").write_text(
        "# NFR\n\n**Overall Status:** PASS\n", encoding="utf-8"
    )

    status, source = gate_trail.gate_status_for(trace, "52-7f")

    assert (status, source) == (None, None), (
        "a story with only an NFR file resolved %r from %r" % (status, source)
    )


def test_a_trace_report_does_not_buy_a_story_the_shared_summarys_verdict(tmp_path):
    """A DECLARED trace report is not a gate artifact, and does not reach the shared summary.

    THIS TEST PREVIOUSLY ASSERTED THE OPPOSITE, as a control proving a narrowing
    had removed only the NFR-only case "and not the mechanism". The mechanism was
    the defect. `gate_status_for` reaches `e2e-trace-summary.json` through
    `gate_eval._resolve_summary_file`, which bypasses `gate_eval.load_gate` - and
    `load_gate` REFUSES this exact read, in a per-story-named directory, with a
    comment naming it "the neighbour's-verdict fail-open wearing a different
    filename". So the two readers disagreed about one file, which this module's
    own `gate_status_for` docstring calls a defect, and the disagreement ran in
    the dangerous direction: measured on this very fixture, `gate_eval` returned
    `escalate` for 52-7f while the rendered trail printed `advance`.

    The directory here is the reason. It holds 52-1a's per-story artifacts too,
    so `e2e-trace-summary.json` is the run-wide file and provably not 52-7f's
    alone - and 52-7f, which wrote no gate artifact, would otherwise outrank
    52-1a, which wrote its own CONCERNS. The isolated all-generic directory,
    where a generic summary DOES belong to the one story being driven, is
    unaffected and keeps its own test.
    """
    trace = tmp_path / "traceability"
    trace.mkdir()
    (trace / "e2e-trace-summary.json").write_text(
        json.dumps({"gate_status": "PASS"}), encoding="utf-8"
    )
    _declared_trace(trace, "52-1a")
    _slim(trace, "52-1a", "CONCERNS")
    # this story DID write a declared trace report, but no slim gate file
    (trace / "trace-52-7f.md").write_text(
        "---\nworkflowType: testarch-trace\n---\n# t\n", encoding="utf-8"
    )

    status, source = gate_trail.gate_status_for(trace, "52-7f")

    assert (status, source) == (None, None), (
        "a story with a trace report but no gate artifact resolved %r from %r" % (status, source)
    )

    # The two readers now agree about this file, which is the whole point.
    reasons: list[str] = []
    assert gate_eval.load_gate(trace, reasons, "52-7f")["gate_status"] == "NOT_EVALUATED", reasons


# ---------------------------------------------------------------------------
# A story the run escalated renders `escalate`, never the verdict it escalated
# from. The `escalate` route stops after logging `gate_eval.py`'s `reloop` (a
# FAIL only operator evidence can change, or a finding the story's own
# criterion prescribes), and FAIL maps to `reloop` too.
# ---------------------------------------------------------------------------


def _sidecar(impl: Path, story: str, kind: str) -> Path:
    path = impl / f"escalation-{story}.json"
    path.write_text(
        json.dumps(
            {
                "source": f"trace-{story}.md",
                "kind": kind,
                "decision_needed": "record the live result the criterion owes",
                "evidence": "no record exists",
            }
        ),
        encoding="utf-8",
    )
    return path


def _sprint(impl: Path, rows_by_key: dict[str, str]) -> None:
    (impl / "sprint-status.yaml").write_text(
        "development_status:\n" + "".join(f"  {k}: {v}\n" for k, v in rows_by_key.items()),
        encoding="utf-8",
    )


def _escalation_trail(tmp_path: Path, root: Path, stories: list[str]) -> str:
    run_dir = tmp_path / "run"
    run_trail(
        run_dir=run_dir,
        profile="production",
        stories=stories,
        impl_artifacts=root / "impl-artifacts",
        trace_output=root / "test-artifacts" / "traceability",
        decision_log=root / "decision-log.md",
        repo=tmp_path,
    )
    return (run_dir / "gate-trail.md").read_text(encoding="utf-8")


def _source_line(body: str) -> str:
    return next(ln for ln in body.splitlines() if ln.startswith("- Verdict source:"))


def test_an_open_operator_evidence_escalation_renders_escalate_not_reloop(tmp_path):
    """Measured on a real run: every row of a story that escalated
    `operator-evidence-owed` read `reloop`, telling the reader it owed a code fix
    when it owed only an operator's record."""
    root = copy_fixture("production", tmp_path)
    impl = root / "impl-artifacts"
    _sidecar(impl, "7-2", "operator-evidence-owed")
    _sprint(impl, {"7-1": "done", "7-2": "review", "7-3": "review", "7-4": "review"})
    log = root / "decision-log.md"
    log.write_text(
        log.read_text(encoding="utf-8")
        + "\n### Story 7-2: gate\n\n```json\n"
        + json.dumps({"verdict": "reloop", "gate_status": "FAIL", "reasons": ["gate_status FAIL -> reloop"]})
        + "\n```\n",
        encoding="utf-8",
    )
    text = _escalation_trail(tmp_path, root, PRODUCTION_STORIES)
    body = section(text, "7-2")
    assert {row[3] for row in rows(body)} == {"escalate"}
    assert _source_line(body) == (
        "- Verdict source: the open escalation `escalation-7-2.json` (kind `operator-evidence-owed`)"
    )
    assert "reloop" not in body
    assert {row[3] for row in rows(section(text, "7-1"))} == {"advance"}


def test_an_open_escalation_with_no_gate_artifact_renders_escalate(tmp_path):
    """`gate_eval.py` returns NOT_EVALUATED -> escalate for a story with no gate
    artifact, so an open escalation there reads `escalate` too, never `n/a`, and
    a verdict the log records for it still does not reach the cell."""
    root = copy_fixture("production", tmp_path)
    impl = root / "impl-artifacts"
    _sidecar(impl, "7-5", "budget-overrun")
    _sprint(impl, {"7-5": "in-progress"})
    log = root / "decision-log.md"
    log.write_text(
        log.read_text(encoding="utf-8")
        + "\n### Story 7-5: gate\n\n```json\n"
        + json.dumps({"verdict": "advance", "gate_status": "PASS"})
        + "\n```\n",
        encoding="utf-8",
    )
    text = _escalation_trail(tmp_path, root, [*PRODUCTION_STORIES, "7-5"])
    body = section(text, "7-5")
    assert {row[3] for row in rows(body)} == {"escalate"}
    assert _source_line(body) == (
        "- Verdict source: the open escalation `escalation-7-5.json` (kind `budget-overrun`), "
        "and no gate artifact resolved for this story"
    )
    assert "Gate artifact: n/a" in body


def test_an_unreadable_sidecar_is_an_open_escalation(tmp_path):
    """Read as a resume reads it: something escalated, and nothing on disk says it
    was answered."""
    root = copy_fixture("production", tmp_path)
    impl = root / "impl-artifacts"
    (impl / "escalation-7-2.json").write_text("{not json", encoding="utf-8")
    text = _escalation_trail(tmp_path, root, PRODUCTION_STORIES)
    body = section(text, "7-2")
    assert {row[3] for row in rows(body)} == {"escalate"}
    assert "(kind `unreadable`)" in _source_line(body)


@pytest.mark.parametrize("row", ["done", None], ids=["done-row", "no-sprint-status"])
def test_an_open_evidence_commit_rejected_escalation_keeps_advance_and_is_named(tmp_path, row):
    """The advance route writes this kind after the story advanced: only the
    evidence commit is owed, so the cell keeps `advance` and the source line
    names the escalation. Keyed on the kind, not on the row, so an unreadable
    sprint-status still keeps it green."""
    root = copy_fixture("production", tmp_path)
    impl = root / "impl-artifacts"
    _sidecar(impl, "7-1", "evidence-commit-rejected")
    if row is not None:
        _sprint(impl, {"7-1": row, "7-2": "review", "7-3": "review", "7-4": "review"})
    text = _escalation_trail(tmp_path, root, PRODUCTION_STORIES)
    body = section(text, "7-1")
    assert {cells[3] for cells in rows(body)} == {"advance"}
    assert _source_line(body) == (
        "- Verdict source: the gate artifact's status, mapped by the gate's own table; the "
        "escalation `escalation-7-1.json` (kind `evidence-commit-rejected`) is still open, and "
        "owes the evidence commit, not a verdict"
    )


def test_an_open_evidence_commit_rejected_escalation_keeps_a_defer(tmp_path):
    """Guard (passes before the fix too): the `defer` route advances anyway, so
    its evidence commit can be rejected as well, and the cell keeps `defer`,
    as finalize.md says, not `advance`."""
    root = copy_fixture("production", tmp_path)
    impl = root / "impl-artifacts"
    gate = root / "test-artifacts" / "traceability" / "gate-decision-7-1.json"
    gate.write_text(json.dumps({**json.loads(gate.read_text(encoding="utf-8")), "gate_status": "CONCERNS"}))
    (root / "decision-log.md").write_text(
        "# Decision log\n\n### Story 7-1: gate\n\n"
        + _fenced({"verdict": "defer", "gate_status": "CONCERNS", "reasons": ["gate_status CONCERNS -> defer"]}),
        encoding="utf-8",
    )
    _sidecar(impl, "7-1", "evidence-commit-rejected")
    _sprint(impl, {"7-1": "done", "7-2": "review", "7-3": "review", "7-4": "review"})
    body = section(_escalation_trail(tmp_path, root, PRODUCTION_STORIES), "7-1")
    assert {cells[3] for cells in rows(body)} == {"defer"}
    assert _source_line(body) == (
        "- Verdict source: recorded in the decision log; the escalation `escalation-7-1.json` "
        "(kind `evidence-commit-rejected`) is still open, and owes the evidence commit, not a verdict"
    )


def test_a_done_story_ignores_a_leftover_sidecar(tmp_path):
    """A `done` row advanced, so a sidecar an older run left beside it is residue,
    not where the story stopped. Measured on a real project: five `done` stories
    whose gates resolve sat beside open sidecars."""
    root = copy_fixture("production", tmp_path)
    impl = root / "impl-artifacts"
    _sidecar(impl, "7-2", "budget-overrun")
    _sprint(impl, {"7-1": "done", "7-2": "done", "7-3": "review", "7-4": "review"})
    text = _escalation_trail(tmp_path, root, PRODUCTION_STORIES)
    body = section(text, "7-2")
    assert {row[3] for row in rows(body)} == {"reloop"}
    assert "escalation-7-2.json" not in body


def test_a_closed_or_handoff_sidecar_is_not_an_open_escalation(tmp_path):
    """Read as a resume reads it: a closed id is an answered decision's residue,
    and a handoff hands work over rather than escalating a verdict."""
    sys.path.insert(0, str(SCRIPTS))
    import red_ids  # noqa: PLC0415

    root = copy_fixture("production", tmp_path)
    impl = root / "impl-artifacts"
    closed = _sidecar(impl, "7-2", "budget-overrun")
    data = json.loads(closed.read_text(encoding="utf-8"))
    (impl / ".decisions.json").write_text(
        json.dumps(
            {
                "decisions": [
                    {
                        "id": red_ids.mint_id(data["kind"], data["source"], data["decision_needed"]),
                        "action": "close",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    _sidecar(impl, "7-4", "story-decomposed")
    _sprint(impl, {"7-1": "done", "7-2": "review", "7-3": "review", "7-4": "review"})
    text = _escalation_trail(tmp_path, root, PRODUCTION_STORIES)
    assert {row[3] for row in rows(section(text, "7-2"))} == {"reloop"}
    assert "escalation-" not in text


def test_a_story_heading_never_lends_a_later_storys_verdict(tmp_path):
    """The FIRST verdict object under a story heading is the story's own.

    A heading's span runs to the next heading the reader matches, and a log whose
    later stories are headed without the word `Story` puts their verdicts in the
    earlier story's span. Measured on a real epic: taking the LAST object there
    rendered one story `advance` on a later story's gate, where its own was
    `defer`.
    """
    log = tmp_path / "decision-log.md"
    log.write_text(
        "# Decision log\n\n### Story 7-1 - first\n\n```json\n"
        + json.dumps({"verdict": "defer", "gate_status": "CONCERNS"})
        + "\n```\n\n## Session 2\n\n### 7-2 - a later story, headed without the word\n\n```json\n"
        + json.dumps({"verdict": "advance", "gate_status": "PASS"})
        + "\n```\n",
        encoding="utf-8",
    )
    recorded = gate_trail.resolve_recorded_verdicts(gate_trail.recorded_verdicts(log), ["7-1", "7-2"])
    assert recorded == {"7-1": "defer"}


# ---------------------------------------------------------------------------
# Under the prescribed heading, the trail shows the story's own latest verdict
# object: not an earlier cycle's, and not the Epic-level roll-up's. A real
# project's conductor logged `gate_eval.py`'s result inline in backticks in five
# of seven gate cycles of one epic, which gate.md's "Record the full verdict
# JSON" allows, and a reader of fenced objects alone kept the cycle before.
# ---------------------------------------------------------------------------


def _fenced(payload: dict) -> str:
    return "```json\n" + json.dumps(payload) + "\n```\n\n"


def _inline(payload: dict) -> str:
    """`gate_eval.py`'s result as that project's log holds it: inside a sentence,
    wrapped mid-string."""
    raw = json.dumps(payload).replace("gate_status PASS", "gate_status\nPASS")
    return f"**gate_eval.py (production):** `{raw}`. `gate-provenance: tea`.\n\n"


_PASS = {"verdict": "advance", "gate_status": "PASS", "epic_level": False, "reasons": ["gate_status PASS -> advance"]}
_FAIL = {"verdict": "reloop", "gate_status": "FAIL", "epic_level": False, "reasons": ["gate_status FAIL -> reloop"]}


def _trail_over(tmp_path: Path, log_text: str, story: str = "7-1") -> str:
    """One story of the production fixture (7-1's gate file reads PASS, 7-2's
    FAIL) under `log_text`."""
    root = copy_fixture("production", tmp_path)
    log = root / "decision-log.md"
    log.write_text(log_text, encoding="utf-8")
    run_dir = tmp_path / "run"
    run_trail(
        run_dir=run_dir,
        profile="production",
        stories=[story],
        impl_artifacts=root / "impl-artifacts",
        trace_output=root / "test-artifacts" / "traceability",
        decision_log=log,
        repo=tmp_path,
    )
    return section((run_dir / "gate-trail.md").read_text(encoding="utf-8"), story)


def test_a_later_cycle_logged_inline_replaces_the_earlier_cycles_verdict(tmp_path):
    """Measured on a real epic: cycle 1 fenced its `reloop`, cycles 2 and 3
    logged theirs inline, and cycle 3 advanced. Every row read cycle 1's
    `reloop` once the prescribed heading stood before each cycle."""
    heading = "### Story 7-1: gate\n\n"
    body = _trail_over(
        tmp_path,
        "# Decision log\n\n" + heading + _fenced(_FAIL) + heading + _inline(_FAIL) + heading + _inline(_PASS),
    )
    assert {row[3] for row in rows(body)} == {"advance"}
    assert _source_line(body) == "- Verdict source: recorded in the decision log"


def test_an_inline_downgrade_is_the_verdict_shown(tmp_path):
    """The case the heading was prescribed for: a `PASS` the production signals
    downgraded to `reloop` must not read `advance` because it was logged
    inline."""
    downgraded = {"verdict": "reloop", "gate_status": "PASS", "nfr_status": "FAIL", "reasons": ["nfr FAIL"]}
    body = _trail_over(tmp_path, "# Decision log\n\n### Story 7-1: gate\n\n" + _inline(downgraded))
    assert {row[3] for row in rows(body)} == {"reloop"}
    assert _source_line(body) == "- Verdict source: recorded in the decision log"


@pytest.mark.parametrize(
    ("own", "shown", "source"),
    [
        (_inline(_PASS), "advance", "recorded in the decision log"),
        ("Gate: PASS, verdict advance.\n\n", "advance", "the gate artifact's status, mapped by the gate's own table"),
    ],
    ids=["own-verdict-inline", "own-verdict-as-prose"],
)
def test_the_epic_level_rollup_is_never_a_storys_verdict(tmp_path, own, shown, source):
    """The Epic-level gate runs after the last story's cycle under no story
    heading, so its fenced roll-up falls in that story's entries."""
    rollup = {"verdict": "defer", "gate_status": "CONCERNS", "epic_level": True, "reasons": ["roll-up"]}
    body = _trail_over(
        tmp_path,
        "# Decision log\n\n### Story 7-1: gate\n\n" + own + "### Stage 5: Epic-level gate\n\n" + _fenced(rollup),
    )
    assert {row[3] for row in rows(body)} == {shown}
    assert _source_line(body) == f"- Verdict source: {source}"


def test_a_later_cycle_with_no_readable_verdict_drops_the_earlier_one(tmp_path):
    """A later `### Story <key>: gate` heading is a later cycle: with no verdict
    object under it, the trail falls back to the gate file rather than show the
    earlier cycle's verdict as the story's. Twin of
    `test_a_later_heading_that_is_no_gate_cycle_keeps_the_recorded_verdict`:
    a reader that never drops reds here, one that drops on every heading there."""
    body = _trail_over(
        tmp_path,
        "# Decision log\n\n### Story 7-1: gate\n\n"
        + _fenced(_FAIL)
        + "### Story 7-1: gate\n\nGate: PASS, verdict advance.\n",
    )
    assert {row[3] for row in rows(body)} == {"advance"}
    assert _source_line(body) == "- Verdict source: the gate artifact's status, mapped by the gate's own table"


@pytest.mark.parametrize(
    "later",
    [
        "## Story 7-1: gate",
        "#### Story 7-1: gate",
        "### Story 7-1: gate (cycle 2)",
        "## Story 7-1: Gate (re-gate at the assessed commit)",
        "### Story 7-1: gate cycle 2",
        "### Story 7-1: gate, cycle 2",
        "### Story 7-1: gate #2",
        "### Story 7-1: gate - cycle 2",
        "### Story 7-1: gate \u2013 cycle 2",
        "### Story 7-1: gate \u2014 cycle 2",
        "### Story 7-1: gate: cycle 2",
        "### Story 7-1: gate 2 (after the NFR fix)",
        "### Story 7-1: gate (2)",
        "### Story 7-1: re-gate",
        "## Story 7-1: Regate (cycle 3)",
    ],
    ids=[
        "level-2",
        "level-4",
        "parenthesis",
        "level-2-parenthesis",
        "cycle-word",
        "comma-cycle",
        "number",
        "dash-cycle",
        "en-dash-cycle",
        "em-dash-cycle",
        "colon-cycle",
        "number-then-note",
        "number-in-parenthesis",
        "re-gate-alone",
        "regate-parenthesis",
    ],
)
def test_an_off_shape_later_cycle_heading_drops_the_earlier_verdict(tmp_path, later):
    """A later cycle written at another heading level, as `re-gate`, or with a
    cycle number or a note that names a cycle after `gate`, is still a later
    cycle. Read as no cycle, it kept the earlier cycle's `reloop` under a cycle
    that logged no verdict object, so a story whose last cycle advanced read
    `reloop`."""
    body = _trail_over(
        tmp_path,
        "# Decision log\n\n### Story 7-1: gate\n\n" + _fenced(_FAIL) + later + "\n\nGate: PASS, verdict advance.\n",
    )
    assert {row[3] for row in rows(body)} == {"advance"}
    assert _source_line(body) == "- Verdict source: the gate artifact's status, mapped by the gate's own table"


@pytest.mark.parametrize(
    "later",
    [
        "### Story 7-1: gate-gap",
        "### Story 7-1: gate-gap: AC-3 has no test",
        "### Story 7-1: gate-automate",
        "#### Story 7-1: gate notes",
        "### Story 7-1: gated work the re-loop owes",
        "### Story 7-1: re-gate owed",
        "### Story 7-1: gate (cycle 2",
        "### Story 7-2: gate (cycle 2)",
        "## Story 7-2: gate",
        "### Story 7-1: gate (skipped)",
        "### Story 7-1: gate (re-loop notes)",
        "#### Story 7-1: gate (evidence commit)",
        "### Story 7-1: gate (not re-run yet: NFR fix owed)",
        "### Story 7-1: gate (AC-3 waived)",
        "### Story 7-1: gate: 2 ACs still red",
    ],
    ids=[
        "gate-gap",
        "gate-gap-line",
        "gate-automate",
        "gate-notes",
        "gated",
        "re-gate",
        "unclosed-parenthesis",
        "another-story-annotated",
        "another-story-level-2",
        "note-skipped",
        "note-re-loop",
        "note-evidence-commit",
        "note-not-re-run",
        "note-with-an-ac-number",
        "number-then-text",
    ],
)
def test_a_heading_that_only_starts_like_a_gate_cycle_keeps_the_verdict(tmp_path, later):
    """Twin of `test_an_off_shape_later_cycle_heading_drops_the_earlier_verdict`:
    a reader that took any tail starting with `gate`, any note in parentheses
    after it, or any story's cycle heading, as this story's later cycle reds
    here. Each heading is no cycle of 7-1's, so the downgraded `reloop` before
    it stands: read as a cycle with no verdict object under it, the heading
    would turn that `reloop` into the gate file's mapped `advance`."""
    body = _trail_over(
        tmp_path,
        "# Decision log\n\n### Story 7-1: gate\n\n" + _fenced(_DOWNGRADED) + later + "\n\nNotes only.\n",
    )
    assert {row[3] for row in rows(body)} == {"reloop"}
    assert _source_line(body) == "- Verdict source: recorded in the decision log"


def test_a_note_heading_after_a_defer_keeps_the_defer(tmp_path):
    """A `defer` advances the story on a gate file the gate table maps to
    `advance`, and the evidence commit that follows can be logged under a note
    heading. Read as a cycle, that heading turned the recorded `defer` into the
    mapped `advance`."""
    deferred = {"verdict": "defer", "gate_status": "PASS", "reasons": ["a non-critical review finding deferred"]}
    body = _trail_over(
        tmp_path,
        "# Decision log\n\n### Story 7-1: gate\n\n"
        + _fenced(deferred)
        + "#### Story 7-1: gate (evidence commit)\n\nCommitted the gate evidence as abc1234.\n",
    )
    assert {row[3] for row in rows(body)} == {"defer"}
    assert _source_line(body) == "- Verdict source: recorded in the decision log"


# Seconds of CPU the long blank run below may take. CPU time, not wall time: the suite runs under pytest-xdist beside
# other jobs, and a loaded machine stretches a read's wall time far more than its CPU time. The match is a plain regex
# call in this process, so this process's CPU time sees all of it.
_BLANK_RUN_CPU_BOUND = 1.0
# Tries the run gets, so that a single try slowed by load does not fail the test. A try past twice the bound is no
# slowed linear read, so it is not tried again: a quadratic read fails after one try, not three.
_BLANK_RUN_TRIES = 3


def test_the_cycle_tail_reads_a_long_blank_run_in_linear_time():
    """The tail is matched against every story heading of a run's own log. Two
    blank runs in sequence around an optional separator split a run of n blanks
    in n ways before failing: 16,000 blanks took 8 s, measured. Read once, the
    same run takes milliseconds. The read is timed in this process's CPU
    seconds, and the best of a few tries counts."""
    tail = ": gate" + " " * 16_000 + "x"
    spent = []
    for _ in range(_BLANK_RUN_TRIES):
        started = time.process_time()
        assert gate_trail._GATE_CYCLE_TAIL.fullmatch(tail) is None
        spent.append(time.process_time() - started)
        if spent[-1] < _BLANK_RUN_CPU_BOUND or spent[-1] > 2 * _BLANK_RUN_CPU_BOUND:
            break
    assert min(spent) < _BLANK_RUN_CPU_BOUND, f"CPU seconds per try: {spent}"


@pytest.mark.parametrize(
    ("later", "shown"),
    [
        ("### Story 7-1: gate", "advance"),
        ("## Story 7-1: gate (cycle 2)", "advance"),
        ("### Story 7-1: re-loop 1", "reloop"),
        ("### Story 7-1: gate-gap", "reloop"),
    ],
    ids=["prescribed", "off-shape", "re-loop", "gate-gap"],
)
def test_a_crlf_log_reads_its_cycle_headings_as_an_lf_log_does(tmp_path, later, shown):
    """Guard (passes before the fix for the prescribed and the no-cycle
    shapes): the log is read in text mode, which turns `\\r\\n` into `\\n`, so a
    log written with Windows line endings reads every heading as the same log
    with `\\n` endings would."""
    root = copy_fixture("production", tmp_path)
    log = root / "decision-log.md"
    text = "# Decision log\n\n### Story 7-1: gate\n\n" + _fenced(_DOWNGRADED) + later + "\n\nNotes only.\n"
    log.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
    assert gate_trail.recorded_verdicts(log, {"7-1"}) == ({} if shown == "advance" else {"7-1": "reloop"})
    run_dir = tmp_path / "run"
    run_trail(
        run_dir=run_dir,
        profile="production",
        stories=["7-1"],
        impl_artifacts=root / "impl-artifacts",
        trace_output=root / "test-artifacts" / "traceability",
        decision_log=log,
        repo=tmp_path,
    )
    body = section((run_dir / "gate-trail.md").read_text(encoding="utf-8"), "7-1")
    assert {row[3] for row in rows(body)} == {shown}


_DOWNGRADED = {
    "verdict": "reloop",
    "gate_status": "PASS",
    "nfr_status": "FAIL",
    "epic_level": False,
    "reasons": ["gate read from gate-decision-7-1.json", "nfr overallStatus is FAIL", "advance downgraded to reloop"],
}
_CAPPED = {
    "verdict": "reloop",
    "gate_status": "PASS",
    "sweep_scope": "scoped",
    "epic_level": False,
    "reasons": ["gate read from gate-decision-7-1.json", "sweep scope scoped: verdict capped at reloop"],
}


@pytest.mark.parametrize("recorded", [_DOWNGRADED, _CAPPED], ids=["nfr-downgrade", "sweep-cap"])
@pytest.mark.parametrize(
    "later",
    [
        "### Story 7-1: re-loop 1\n\nWork bound reached (--max-stories 1): carried over 7-1.\n",
        "### Story 7-1 re-loop 1 step 0\n\nRe-anchored on the baseline.\n",
        "#### Story 7-1 - what the re-loop owes\n\n- NFR R-001\n",
    ],
    ids=["re-loop-heading", "step-0-heading", "owed-note-heading"],
)
def test_a_later_heading_that_is_no_gate_cycle_keeps_the_recorded_verdict(tmp_path, recorded, later):
    """Only a later `### Story <key>: gate` heading is a later cycle. A re-loop's
    own heading for the same key, with no verdict object under it, dropped the
    downgraded or capped `reloop` before it, and the trail showed 7-1's `PASS`
    gate file mapped to `advance` for a story that had not advanced."""
    body = _trail_over(tmp_path, "# Decision log\n\n### Story 7-1: gate\n\n" + _fenced(recorded) + later)
    assert {row[3] for row in rows(body)} == {"reloop"}
    assert _source_line(body) == "- Verdict source: recorded in the decision log"


def test_a_later_heading_that_is_no_gate_cycle_replaces_the_verdict_with_its_own(tmp_path):
    """Guard (passes before the fix too): a heading of another shape still ends
    the cycle's entries, so a verdict object under it is the story's latest
    verdict, as gate.md says."""
    body = _trail_over(
        tmp_path,
        "# Decision log\n\n### Story 7-1: gate\n\n"
        + _fenced(_PASS)
        + "### Story 7-1: re-gate after the NFR fix\n\n"
        + _fenced(_DOWNGRADED),
    )
    assert {row[3] for row in rows(body)} == {"reloop"}
    assert _source_line(body) == "- Verdict source: recorded in the decision log"


def test_an_unchanged_later_cycle_still_reads_its_own_fenced_verdict(tmp_path):
    """Control: a log in the shape gate.md prescribes reads the last cycle."""
    heading = "### Story 7-1: gate\n\n"
    body = _trail_over(tmp_path, "# Decision log\n\n" + heading + _fenced(_PASS) + heading + _fenced(_FAIL))
    assert {row[3] for row in rows(body)} == {"reloop"}


def _read_from(gate_file: str, payload: dict) -> dict:
    return {**payload, "reasons": [f"gate read from {gate_file}", *payload["reasons"]]}


def test_a_verdict_naming_another_storys_gate_file_is_not_this_storys(tmp_path):
    """Measured on a real epic: a planning note headed `### Story 52-3b` opened a
    span nine thousand lines long, whose first verdict objects were two later
    stories' gates (`gate read from gate-decision-52-8d-...json`), and the trail
    showed one of them as the story's. 7-2's own gate file reads FAIL."""
    body = _trail_over(
        tmp_path,
        "# Decision log\n\n### Story 7-2 - scope notes before the drafting pass\n\nNotes only.\n\n"
        "### Stage 5: Gate, 7-8\n\nVerdict JSON:\n"
        + _inline(_read_from("gate-decision-7-8-...json", _PASS)).replace("gate read from ", "gate read from\n")
        + "### Stage 5: Gate, 7-9\n\n"
        + _fenced(_read_from("gate-decision-7-9-a-later-story.json", _PASS)),
        story="7-2",
    )
    assert {row[3] for row in rows(body)} == {"reloop"}
    assert _source_line(body) == "- Verdict source: the gate artifact's status, mapped by the gate's own table"


@pytest.mark.parametrize(
    "gate_file",
    ["gate-decision-7-1.json", "gate-decision-7-1-a-slug.json", "gate-decision.json", "gate-decision-...json"],
)
def test_a_verdict_naming_the_storys_own_gate_file_is_read(tmp_path, gate_file):
    """Control: the story's own file, short or slugged, and a file that names
    no story (generic, or its id elided), leave the object the story's."""
    downgraded = {**_FAIL, "verdict": "reloop", "gate_status": "PASS"}
    body = _trail_over(tmp_path, "# Decision log\n\n### Story 7-1: gate\n\n" + _fenced(_read_from(gate_file, downgraded)))
    assert {row[3] for row in rows(body)} == {"reloop"}
    assert _source_line(body) == "- Verdict source: recorded in the decision log"


# ---------------------------------------------------------------------------
# A letter-prefixed sprint key (`ex-0-1-...`) names a story as a numeric one
# does, while a heading that only starts with the word `Story` stays prose.
# ---------------------------------------------------------------------------


def test_a_letter_prefixed_key_under_the_prescribed_heading_is_read(tmp_path):
    log = tmp_path / "decision-log.md"
    log.write_text(
        "# Decision log\n\n### Story 7-1: gate\n\n"
        + _fenced(_PASS)
        + "### Story ex-7-2-a-letter-key: gate\n\n"
        + _fenced(_FAIL),
        encoding="utf-8",
    )
    assert gate_trail.recorded_verdicts(log) == {"7-1": "advance", "ex-7-2-a-letter-key": "reloop"}


def test_a_heading_naming_a_listed_letter_key_is_read(tmp_path):
    """Read only when sprint-status lists the key: unlisted, the same heading is
    prose, and its verdict stays in the previous story's entries."""
    log = tmp_path / "decision-log.md"
    log.write_text(
        "# Decision log\n\n### Story 7-1 - a numeric key\n\nGate notes only.\n\n"
        "### Story ex-7-2-a-letter-key - a letter key\n\n" + _fenced(_FAIL),
        encoding="utf-8",
    )
    assert gate_trail.recorded_verdicts(log, {"7-1", "ex-7-2-a-letter-key"}) == {"ex-7-2-a-letter-key": "reloop"}
    assert gate_trail.recorded_verdicts(log) == {"7-1": "reloop"}


def test_the_render_reads_letter_keys_from_sprint_status(tmp_path):
    """End to end. A listed key's heading is read as its story's, and the keys
    come from sprint-status.yaml, not from `--story` alone: the heading of a
    story the invocation does not render still ends the entries of the story
    before it, whose own gate logged no verdict object."""
    trace = tmp_path / "traceability"
    trace.mkdir()
    impl = tmp_path / "impl"
    impl.mkdir()
    first, second, third, fourth = (f"ex-7-{n}-story-{n}" for n in range(1, 5))
    for story in (first, third):
        (trace / f"gate-decision-{story}.json").write_text(json.dumps({"gate_status": "PASS"}), encoding="utf-8")
    _sprint(impl, {key: "done" for key in (first, second, third, fourth)})
    log = tmp_path / "decision-log.md"
    log.write_text(
        f"# Decision log\n\n### Story {first} - downgraded at its gate\n\n"
        + _fenced({**_PASS, "verdict": "reloop", "nfr_status": "FAIL"})
        + f"### Story {third} - its gate logged as prose\n\nGate: PASS, verdict advance.\n\n"
        f"### Story {fourth} - not rendered by this invocation\n\n" + _fenced(_FAIL),
        encoding="utf-8",
    )
    run_dir = tmp_path / "run"
    run_trail(
        run_dir=run_dir,
        profile="production",
        stories=[first, third],
        impl_artifacts=impl,
        trace_output=trace,
        decision_log=log,
        repo=tmp_path,
    )
    text = (run_dir / "gate-trail.md").read_text(encoding="utf-8")
    assert {row[3] for row in rows(section(text, first))} == {"reloop"}
    assert _source_line(section(text, first)) == "- Verdict source: recorded in the decision log"
    assert {row[3] for row in rows(section(text, third))} == {"advance"}
    assert _source_line(section(text, third)) == (
        "- Verdict source: the gate artifact's status, mapped by the gate's own table"
    )


@pytest.mark.parametrize(
    "prose",
    [
        "### Story checks rerun after the fix",
        "### Story SCOPE: one step moved to a later pass, and why",
        "#### Story ex-7-2-a-letter-key: gate",
        "### Story notes on `epics.md` (for the review pass)",
    ],
)
def test_a_prose_heading_ends_no_storys_entries(tmp_path, prose):
    """Headings like those a real project's logs hold under the word `Story`.
    Between a story's heading and its verdict, each leaves the verdict the
    story's. The third is the prescribed heading at another level, for a key
    sprint-status does not list."""
    log = tmp_path / "decision-log.md"
    log.write_text(
        "# Decision log\n\n### Story 7-1: gate\n\n" + prose + "\n\n" + _fenced(_FAIL),
        encoding="utf-8",
    )
    assert gate_trail.recorded_verdicts(log, {"7-1"}) == {"7-1": "reloop"}


def _finalize_escalation_failures(text: str) -> list[str]:
    match = re.search(r"^## Gate trail\s*$(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    assert match, "finalize.md has no `## Gate trail` section"
    body = match.group(1)
    clauses = (
        "A story whose escalation is still open (`escalation-<story_id>.json` on disk, neither "
        "closed nor a handoff, beside a `sprint-status.yaml` row that is not `done`) reads "
        "`escalate` instead, gate artifact or not",
        "because the `escalate` route stops after logging the verdict it escalated from",
        "an `evidence-commit-rejected` escalation `/ucg-resolve` has not closed keeps the verdict the "
        "story advanced on (`advance`, or `defer`), whatever its row reads, and is named on its "
        "verdict-source line",
    )
    return [clause for clause in clauses if clause not in body]


def test_finalize_says_an_open_escalation_reads_escalate():
    assert _finalize_escalation_failures(FINALIZE.read_text(encoding="utf-8")) == []


def test_the_finalize_pin_reds_on_an_evidence_clause_that_names_advance_alone():
    """Twin: the clause as it read when it named `advance` alone, though the
    `defer` route advances too and its evidence commit can be rejected."""
    text = FINALIZE.read_text(encoding="utf-8")
    old = text.replace(
        "an `evidence-commit-rejected` escalation `/ucg-resolve` has not closed keeps the verdict the "
        "story advanced on (`advance`, or `defer`), whatever its row reads,",
        "an open `evidence-commit-rejected` escalation keeps the story's `advance`",
    )
    assert old != text
    assert len(_finalize_escalation_failures(old)) == 1


def test_the_finalize_pin_reds_without_the_sentence():
    """Twin: the same check over finalize.md with the sentence cut out."""
    text = FINALIZE.read_text(encoding="utf-8")
    start = text.index("A story whose escalation is still open")
    end = text.index("The production AND ran once", start)
    assert len(_finalize_escalation_failures(text[:start] + text[end:])) == 3


# The run-status and the gate's own route say what the trail says: a story whose
# evidence commit was rejected keeps the verdict it advanced on, which the
# `defer` route reaches too, so neither may name `advance` alone.
_LAST_VERDICT_CLAUSE = (
    "A run that stopped on an `evidence-commit-rejected` escalation keeps the verdict that story advanced on "
    "(`advance`, or `defer`) as `last_verdict`, since the story advanced"
)
_GATE_KEEPS_CLAUSE = (
    "The story keeps the verdict it advanced on (`advance`, or `defer`, whose route advances anyway), and its "
    "evidence stays staged for the commit a resume makes."
)


def _evidence_verdict_failures(finalize: str, gate: str) -> list[str]:
    failures = []
    if _LAST_VERDICT_CLAUSE not in re.sub(r"\s+", " ", finalize):
        failures.append("finalize.md")
    if _GATE_KEEPS_CLAUSE not in re.sub(r"\s+", " ", gate):
        failures.append("gate.md")
    return failures


def test_a_rejected_evidence_commit_keeps_the_verdict_the_story_advanced_on():
    finalize, gate = FINALIZE.read_text(encoding="utf-8"), GATE.read_text(encoding="utf-8")
    assert _evidence_verdict_failures(finalize, gate) == []


def test_the_evidence_verdict_pin_reds_on_the_wording_that_named_advance_alone():
    """Twin: each text as it read before, naming `advance` alone."""
    finalize, gate = FINALIZE.read_text(encoding="utf-8"), GATE.read_text(encoding="utf-8")
    old_finalize = finalize.replace(
        "keeps the verdict that story advanced on (`advance`, or `defer`) as `last_verdict`",
        "keeps that story's `advance` as `last_verdict`",
    )
    old_gate = gate.replace(
        "The story keeps the verdict it advanced on (`advance`, or `defer`, whose route advances anyway), and",
        "The story keeps its `advance` verdict, and",
    )
    assert old_finalize != finalize and old_gate != gate
    assert _evidence_verdict_failures(old_finalize, gate) == ["finalize.md"]
    assert _evidence_verdict_failures(finalize, old_gate) == ["gate.md"]


# ---------------------------------------------------------------------------
# The heading the trail reads a recorded verdict under is one gate.md has the
# run write. No reference named it before, and a real project's logs matched
# the reader's heading in none of 118 headings of one epic, so the reader found
# no recorded verdict at all.
# ---------------------------------------------------------------------------

_HEADING_RULE = "**Head each gate cycle's entries with the story's key.**"


def _run_the_gate(text: str) -> str:
    start = text.index("## Run the gate")
    return text[start : text.index("## Route on the verdict", start)]


def _heading_paragraph(text: str) -> str | None:
    return next((p for p in _run_the_gate(text).split("\n\n") if p.startswith(_HEADING_RULE)), None)


def _prescribed_heading(text: str) -> str | None:
    """The heading gate.md's "Run the gate" has the run write before a cycle."""
    paragraph = _heading_paragraph(text)
    if paragraph is None:
        return None
    match = re.search(r"write the heading `(#{2,4} [^`]*<story_id>[^`]*)`", paragraph)
    return match.group(1) if match else None


def _log_in_the_prescribed_shape(template: str, path: Path) -> Path:
    """Three stories logged as gate.md prescribes: a re-looped story's two
    cycles, with Execute's entries between them, then a story whose red backfill
    sweep re-looped it, then a letter-prefixed key, then the epic roll-up, which
    takes no story heading. The stories' own section headings are the shape a
    real project's logs use."""
    first, second, third = "7-2-the-slugged-key", "7-3-another-key", "ex-7-4-a-letter-key"

    def fence(payload: dict) -> str:
        return "```json\n" + json.dumps(payload) + "\n```\n\n"

    path.write_text(
        "# Decision log\n\n## Session 1\n\n### 7-2-the-slugged-key (story 1 of 3)\n\n"
        + template.replace("<story_id>", first)
        + "\n\ngate-automate: abc1234\n\n"
        + fence({"verdict": "reloop", "gate_status": "FAIL", "reasons": ["FAIL"]})
        + "#### Route: reloop\n\n#### Step 0 (re-loop)\n\n"
        + template.replace("<story_id>", first)
        + "\n\n"
        + fence({"verdict": "advance", "gate_status": "PASS", "reasons": []})
        + "### 7-3-another-key (story 2 of 3)\n\n"
        + template.replace("<story_id>", second)
        + "\n\n"
        + fence({"verdict": "reloop", "reasons": ["the backfill sweep went red"]})
        + "### ex-7-4-a-letter-key (story 3 of 3)\n\n"
        + template.replace("<story_id>", third)
        + "\n\n"
        + fence({"verdict": "defer", "gate_status": "CONCERNS", "reasons": []})
        + "### Stage 5: Epic-level gate\n\n"
        + fence({"verdict": "advance", "gate_status": "PASS", "epic_level": True}),
        encoding="utf-8",
    )
    return path


def _heading_rule_failures(text: str, tmp_path: Path) -> list[str]:
    template = _prescribed_heading(text)
    if template is None:
        return ["gate.md names no heading to write before a gate cycle"]
    failures = []
    log = _log_in_the_prescribed_shape(template, tmp_path / "prescribed-log.md")
    stories = ["7-2-the-slugged-key", "7-3-another-key", "ex-7-4-a-letter-key"]
    # No sprint-status keys: the prescribed shape alone names the letter key.
    recorded = gate_trail.resolve_recorded_verdicts(gate_trail.recorded_verdicts(log), stories)
    if recorded != {"7-2-the-slugged-key": "advance", "7-3-another-key": "reloop", "ex-7-4-a-letter-key": "defer"}:
        failures.append(f"the trail reads {recorded} from a log in the prescribed shape")
    paragraph = _heading_paragraph(text)
    for clause in (
        "with `<story_id>` the sprint-status key copied verbatim",
        "Write it again before each later cycle of the story, a re-gate included.",
        "Under it, log the cycle's verdict JSON as a fenced JSON object on lines of its own",
        "fenced or inline in backticks, and never from one carrying `\"epic_level\": true`, the Epic-level "
        "gate's roll-up",
        "or from one whose `reasons` say it read another story's gate file",
        "one whose id is a key `sprint-status.yaml` lists, so a prose heading such as `### Story order` ends none",
        "A later heading in this shape for the story replaces what an earlier one's entries recorded, even "
        "when no verdict object follows it",
        "The trail reads a later heading for the story as a later cycle too when only its level differs "
        "(`## Story <story_id>: gate`), or when it says `re-gate` or `regate` for `gate`",
        "The same holds when `gate` is followed by a cycle number (`2`, `#2` or `cycle 2`) after a blank, a comma, "
        "a semicolon, a colon or a dash, which a note in parentheses may follow",
        "and when `gate` is followed by a note in parentheses that says `cycle` or `re-gate`, or holds only a number",
        "Any other text after `gate` makes the heading no cycle, a note that names no cycle included",
        "A later heading of another shape for the story (`### Story <story_id>: re-loop 1`) is no cycle: it "
        "replaces that verdict only with a verdict object of its own",
        "never an earlier cycle's verdict",
        "never a position such as `Story 2 of 5`",
    ):
        if clause not in paragraph:
            failures.append(f"the rule does not say {clause!r}")
    return failures


def test_gate_prescribes_the_story_heading_the_trail_reads(tmp_path):
    text = GATE.read_text(encoding="utf-8")
    assert _prescribed_heading(text) == "### Story <story_id>: gate"
    assert _heading_rule_failures(text, tmp_path) == []


def test_the_heading_pin_reds_when_the_rule_is_removed_or_reshaped(tmp_path):
    """Twin: the same check reds on gate.md without the rule, and on a rule whose
    heading drops the word `Story`, the shape a real project's logs used."""
    text = GATE.read_text(encoding="utf-8")
    removed = text.replace(_heading_paragraph(text) + "\n\n", "")
    assert _heading_rule_failures(removed, tmp_path) == [
        "gate.md names no heading to write before a gate cycle"
    ]
    reshaped = text.replace("`### Story <story_id>: gate`", "`### <story_id>: gate`")
    failures = _heading_rule_failures(reshaped, tmp_path)
    assert len(failures) == 1 and failures[0].startswith("the trail reads {}"), failures


def test_the_heading_pin_reds_on_a_heading_only_a_numeric_key_survives(tmp_path):
    """Twin: without its `: gate` tail, the heading still names a numeric key,
    but a letter-prefixed key sprint-status is not asked for reads as prose."""
    text = GATE.read_text(encoding="utf-8")
    reshaped = text.replace("`### Story <story_id>: gate`", "`### Story <story_id>`")
    failures = _heading_rule_failures(reshaped, tmp_path)
    assert failures == [
        "the trail reads {'7-2-the-slugged-key': 'advance', '7-3-another-key': 'reloop'} "
        "from a log in the prescribed shape"
    ], failures


@pytest.mark.parametrize(
    "sentence",
    [
        "Under it, log the cycle's verdict JSON as a fenced JSON object on lines of its own, as a red "
        "backfill sweep logs its re-loop. ",
        "`scripts/gate_trail.py` reads the verdict the run acted on from the first JSON object carrying "
        "`verdict` after such a heading, ",
        "The heading's entries run to the next heading the trail reads as a story's: ",
        "A later heading in this shape for the story replaces what an earlier one's entries recorded, ",
        "The trail reads a later heading for the story as a later cycle too when only its level differs ",
        "The same holds when `gate` is followed by a cycle number ",
        "Any other text after `gate` makes the heading no cycle, ",
        "A later heading of another shape for the story (`### Story <story_id>: re-loop 1`) is no cycle: ",
    ],
)
def test_the_heading_pin_reds_without_each_reader_sentence(tmp_path, sentence):
    """Twin: each sentence that tells the conductor how the trail reads its log
    is pinned; cutting one reds the pin."""
    text = GATE.read_text(encoding="utf-8")
    paragraph = _heading_paragraph(text)
    start = paragraph.index(sentence)
    end = paragraph.find(". ", start + len(sentence) - 2)
    cut = paragraph[:start] + paragraph[end + 2 :]
    assert cut != paragraph
    failures = _heading_rule_failures(text.replace(paragraph, cut), tmp_path)
    assert failures and all(f.startswith("the rule does not say") for f in failures), failures


def _gate_md_heading_examples() -> tuple[list[str], list[str]]:
    """The headings gate.md gives as a later cycle in another shape, and the
    ones it gives as no cycle."""
    paragraph = _heading_paragraph(GATE.read_text(encoding="utf-8"))
    start = paragraph.index("The trail reads a later heading for the story as a later cycle too")
    other = paragraph.index("Any other text after `gate` makes the heading no cycle", start)
    end = paragraph.index(". ", other)
    pattern = r"`(#{2,4} Story <story_id>: [^`]*)`"
    return re.findall(pattern, paragraph[start:other]), re.findall(pattern, paragraph[other:end])


def _read_under(tmp_path: Path, heading: str) -> dict[str, str]:
    log = tmp_path / "decision-log.md"
    log.write_text(
        "### Story 7-1: gate\n\n" + _fenced(_FAIL) + heading.replace("<story_id>", "7-1") + "\n\nNo verdict.\n",
        encoding="utf-8",
    )
    return gate_trail.recorded_verdicts(log)


def test_each_off_shape_heading_gate_md_names_is_read_as_a_later_cycle(tmp_path):
    """The examples gate.md gives of a later cycle in another shape are ones the
    trail reads that way: under each, with no verdict object, the earlier
    cycle's `reloop` is dropped."""
    cycles, _ = _gate_md_heading_examples()
    assert cycles == [
        "## Story <story_id>: gate",
        "### Story <story_id>: re-gate",
        "### Story <story_id>: gate - cycle 2",
        "### Story <story_id>: gate (cycle 2)",
    ]
    for example in cycles:
        assert _read_under(tmp_path, example) == {}, example


def test_each_heading_gate_md_names_as_no_cycle_keeps_the_verdict(tmp_path):
    """Twin: the note gate.md gives as no cycle is read that way, so the earlier
    cycle's `reloop` stands under it. A reader that took any note in
    parentheses as a cycle reds here."""
    _, others = _gate_md_heading_examples()
    assert others == ["### Story <story_id>: gate (skipped)"]
    for example in others:
        assert _read_under(tmp_path, example) == {"7-1": "reloop"}, example


# ---------------------------------------------------------------------------
# The release notes. A change fragment becomes the CHANGELOG, so the two the
# trail's fixes added say what it reads, and what it read before, no more. The
# 4.0.0 one is read from that release's block of CHANGELOG.md, which holds its
# sentences verbatim: its fragment, `changes/gate-story-heading.yaml`, was
# removed after the release. The block is read at test time, never copied here.
# ---------------------------------------------------------------------------

_CHANGES = SCRIPTS.parents[2] / "changes"
_CHANGELOG = SCRIPTS.parents[2] / "CHANGELOG.md"
# The 4.0.0 entry, keyed like a fragment but read from CHANGELOG.md.
_RELEASE_4_0_0 = "CHANGELOG.md [4.0.0]"
_FRAGMENT_CLAUSES = {
    _RELEASE_4_0_0: (
        # Main read any `Story` heading with a digit-led id, at levels 2 to 4.
        "the trail found no recorded verdict for a story whose verdict JSON stood under no heading of its own "
        "reading `Story` and then an id starting with a digit",
        "A later `### Story <story_id>: gate` heading for the same story replaces what an earlier one recorded",
        "Any other later heading for the story, such as `### Story <story_id>: re-loop 1`, is no gate cycle, and "
        "replaces that verdict only with a verdict object of its own.",
    ),
    "gate-trail-open-escalation.yaml": (
        "keeps the verdict the story advanced on (`advance`, or `defer`), whatever its row reads",
    ),
}


def _release_notes(name: str) -> str:
    """The text a pin reads: the fragment `name` in `changes/`, or, for the
    4.0.0 entry, that release's block of CHANGELOG.md, from its heading to the
    next release's."""
    if name != _RELEASE_4_0_0:
        return (_CHANGES / name).read_text(encoding="utf-8")
    text = _CHANGELOG.read_text(encoding="utf-8")
    block = re.search(r"^## \[4\.0\.0\].*?(?=^## \[|\Z)", text, re.MULTILINE | re.DOTALL)
    assert block, "CHANGELOG.md has no `## [4.0.0]` block"
    return block.group(0)


def _fragment_failures(name: str, text: str) -> list[str]:
    flat = re.sub(r"\s+", " ", text)
    return [clause for clause in _FRAGMENT_CLAUSES[name] if clause not in flat]


@pytest.mark.parametrize("name", sorted(_FRAGMENT_CLAUSES))
def test_the_trail_fragments_say_what_the_trail_reads(name):
    assert _fragment_failures(name, _release_notes(name)) == []


@pytest.mark.parametrize(
    ("name", "claim", "replaced"),
    [
        (
            _RELEASE_4_0_0,
            "the trail found no recorded verdict for a story whose verdict JSON stood under no heading of its own "
            "reading `Story` and then an id starting with a digit",
            "a log whose stories were headed any other way gave the trail no recorded verdict at all",
        ),
        (
            _RELEASE_4_0_0,
            "A later `### Story <story_id>: gate` heading for the same story",
            "A later cycle's heading for the same story",
        ),
        (
            "gate-trail-open-escalation.yaml",
            "keeps the verdict the story advanced on (`advance`, or `defer`), whatever its row reads",
            "keeps the story's `advance`",
        ),
    ],
    ids=["no-verdict-before", "drop-on-gate-heading", "evidence-keeps-defer"],
)
def test_the_fragment_pin_reds_on_the_claim_it_replaced(name, claim, replaced):
    """Twin: each fragment with the claim it carried before reds the pin."""
    text = _release_notes(name)
    assert claim in text
    assert _fragment_failures(name, text.replace(claim, replaced))


# The lock file invocations on one run folder take turns under. It stays behind, so a listing of the run folder
# leaves it out, by this name alone: a lock under any other name shows up among the trails.
_LOCK = ".gate-trail.md.lock"


def _run_folder(run_dir: Path) -> dict[str, bytes]:
    """Each file of the run folder, by name, with its bytes, the lock file left out."""
    return {path.name: path.read_bytes() for path in run_dir.iterdir() if path.name != _LOCK}


@pytest.mark.parametrize(
    "case",
    [
        "a-second-invocation",
        "a-third-invocation",
        "a-folder-holding-the-first-and-the-third",
        "an-invocation-that-fails",
        "seeded-a-copy-that-writes-over-the-trail",
        "seeded-a-copy-that-prints-the-moved-path-too",
        "seeded-a-copy-that-moves-the-trail-before-it-fails",
    ],
)
def test_a_second_invocation_keeps_the_first_trail(case, tmp_path):
    """Once it has built the trail, and before it writes `gate-trail.md`, the
    script moves a trail already there to `gate-trail-<n>.md` in the same
    folder, `<n>` one past the highest number such a file there carries, from
    1, and prints only the path it wrote: a second invocation leaves the first
    trail in `gate-trail-1.md`, a third the second in `gate-trail-2.md`, and in
    a folder holding `gate-trail-1.md` and `gate-trail-3.md` the trail moves to
    `gate-trail-4.md`. An invocation that fails moves nothing and writes
    nothing. Each seeded case runs a copy of the scripts whose `gate_trail.py`
    writes over the trail, prints the moved trail's path too, or moves the
    trail before it fails, and is reported."""
    # Each seeded copy: the statement of gate_trail.py it changes, and what it becomes.
    seeds = {
        "seeded-a-copy-that-writes-over-the-trail": (
            'if __name__ == "__main__":',
            '_keep_earlier_trail = lambda out: None\n\n\nif __name__ == "__main__":',
        ),
        "seeded-a-copy-that-prints-the-moved-path-too": (
            "    print(str(out))\n",
            '    print(str(out))\n    print(str(out.with_name("gate-trail-1.md")))\n',
        ),
        "seeded-a-copy-that-moves-the-trail-before-it-fails": (
            "    args = parser.parse_args(argv)\n",
            "    args = parser.parse_args(argv)\n"
            '    _trail = Path(args.run_dir) / "gate-trail.md"\n'
            "    if _trail.exists():\n"
            '        _trail.replace(_trail.with_name("gate-trail-1.md"))\n',
        ),
    }
    script = SCRIPT
    if case in seeds:
        copy = tmp_path / "scripts"
        shutil.copytree(SCRIPTS, copy, ignore=shutil.ignore_patterns("__pycache__", "tests"))
        script = copy / "gate_trail.py"
        source = script.read_text(encoding="utf-8")
        old, new = seeds[case]
        assert source.count(old) == 1, old
        script.write_text(source.replace(old, new), encoding="utf-8")
    run_dir = tmp_path / "run"

    def invoke(folder: Path, *stories: str) -> subprocess.CompletedProcess:
        argv = [sys.executable, str(script), "--run-dir", str(folder), "--profile", "light", "--epic", "61"]
        for story in stories:
            argv += ["--story", story]
        return subprocess.run([*argv, "--repo", str(tmp_path)], capture_output=True, text=True, cwd=tmp_path, check=False)

    def trail(*stories: str) -> bytes:
        """The trail an invocation with `stories` writes into an empty folder."""
        folder = tmp_path / ("reference-" + "-".join(stories))
        assert invoke(folder, *stories).returncode == 0
        return (folder / "gate-trail.md").read_bytes()

    def problems(done: subprocess.CompletedProcess, wrote: bool, expected: dict[str, bytes]) -> list[str]:
        """What the invocation `done` and the run folder lack: the path written alone on stdout (nothing when it
        wrote nothing), and each file of `expected` with its bytes, and no other file."""
        found = _run_folder(run_dir)
        out = []
        if done.stdout != (f"{run_dir / 'gate-trail.md'}\n" if wrote else ""):
            out.append(f"stdout {done.stdout!r}, stderr {done.stderr!r}")
        if found != expected:
            out.append(f"the run folder holds {sorted(found)}, with these bytes, not {sorted(expected)}")
        return out

    first, second, third = (f"61-{n}-sample-story" for n in (1, 2, 3))
    if case == "a-third-invocation":
        assert invoke(run_dir, first).returncode == 0
        assert invoke(run_dir, second).returncode == 0
        expected = {"gate-trail-1.md": trail(first), "gate-trail-2.md": trail(second), "gate-trail.md": trail(third)}
        found = problems(invoke(run_dir, third), True, expected)
    elif case == "a-folder-holding-the-first-and-the-third":
        run_dir.mkdir()
        earlier = {"gate-trail-1.md": b"# Gate trail: a first sample\n", "gate-trail-3.md": b"# Gate trail: a third sample\n"}
        for name, text in earlier.items():
            (run_dir / name).write_bytes(text)
        assert invoke(run_dir, first).returncode == 0
        expected = {**earlier, "gate-trail-4.md": trail(first), "gate-trail.md": trail(second)}
        found = problems(invoke(run_dir, second), True, expected)
    elif case in ("an-invocation-that-fails", "seeded-a-copy-that-moves-the-trail-before-it-fails"):
        assert invoke(run_dir, first).returncode == 0
        found = problems(invoke(run_dir, " "), False, {"gate-trail.md": trail(first)})
    else:
        assert invoke(run_dir, first).returncode == 0
        found = problems(invoke(run_dir, second), True, {"gate-trail-1.md": trail(first), "gate-trail.md": trail(second)})
    if case in seeds:
        assert found, case
    else:
        assert found == []


@pytest.mark.parametrize(
    "fails",
    [
        "the-write-of-the-new-trail",
        "the-rename-onto-the-trail",
        "a-trail-text-utf-8-cannot-encode",
        "seeded-a-write-after-the-earlier-trail-moved",
        "seeded-a-copy-that-cleans-up-after-an-os-error-only",
    ],
)
def test_a_write_that_fails_keeps_the_earlier_trail(fails, tmp_path, monkeypatch, capsys):
    """Past argument checking and rendering, a write that fails leaves the
    run folder as it was: the earlier `gate-trail.md` where it was, no
    `gate-trail-1.md`, no temporary file; the script prints one line on stderr,
    no traceback, nothing on stdout, and exits 1. The write fails as a full
    disk fails it, every file opened for writing in the run folder refused, at
    the move that puts the new trail in place, or on a trail text UTF-8
    cannot encode (a value argv decoded from a byte that is no UTF-8). `main`
    runs in this process, `render` answering a sample trail. Its seeded cases,
    the earlier trail moved aside before the new one is written, as the script
    once did, and a copy that removes its temporary file after an OSError
    alone, are reported."""
    import builtins
    import errno
    import io

    run_dir = tmp_path / "run"
    run_dir.mkdir()
    earlier = b"# Gate trail: an earlier sample\n"
    (run_dir / "gate-trail.md").write_bytes(earlier)
    later = "# Gate trail: a later sample\n"
    if fails in ("a-trail-text-utf-8-cannot-encode", "seeded-a-copy-that-cleans-up-after-an-os-error-only"):
        later = "# Gate trail: 61-1-sample-\udcff\n"
    monkeypatch.setattr(gate_trail, "render", lambda *args, **kwargs: later)
    if fails == "seeded-a-copy-that-cleans-up-after-an-os-error-only":

        def write_trail(out, text):
            temporary = out.with_name(f".{out.name}.sample.tmp")
            try:
                with open(temporary, "x", encoding="utf-8") as handle:
                    handle.write(text)
                os.replace(temporary, out)
            except OSError:
                temporary.unlink()
                raise

        monkeypatch.setattr(gate_trail, "_write_trail", write_trail)
    elif fails == "a-trail-text-utf-8-cannot-encode":
        pass
    elif fails == "the-rename-onto-the-trail":
        real_rename = os.rename

        def rename(source, target, *args, **kwargs):
            # The rename that puts the temporary trail in place is refused; the one that keeps the earlier trail is not.
            if Path(source).name.endswith(".tmp"):
                raise OSError(errno.EXDEV, "the sample rename is refused")
            return real_rename(source, target, *args, **kwargs)

        monkeypatch.setattr(gate_trail.os, "rename", rename)
    else:
        real = io.open

        def refusing(file, mode="r", *args, **kwargs):
            # A path in the run folder, or a descriptor a temporary file was made under, opened for writing.
            named = isinstance(file, (str, Path)) and Path(file).parent == run_dir
            if (named or isinstance(file, int)) and any(flag in mode for flag in "wax+"):
                raise OSError(errno.ENOSPC, "No space left on device (sample)")
            return real(file, mode, *args, **kwargs)

        monkeypatch.setattr(builtins, "open", refusing)
        monkeypatch.setattr(io, "open", refusing)
        if fails.startswith("seeded-"):
            monkeypatch.setattr(
                gate_trail,
                "_write_trail",
                lambda out, text: (gate_trail._keep_earlier_trail(out), out.write_text(text, encoding="utf-8")),
            )

    try:
        code = gate_trail.main(
            ["--run-dir", str(run_dir), "--profile", "light", "--epic", "61", "--story", "61-1-sample-story", "--repo", str(tmp_path)]
        )
    except UnicodeError as error:
        code = f"raised {error!r}"
    said = capsys.readouterr()
    found = _run_folder(run_dir)
    problems = []
    if found != {"gate-trail.md": earlier}:
        problems.append(f"the run folder holds {sorted(found)}, not the earlier trail alone")
    if code != 1 or said.out or "Traceback" in said.err or len(said.err.strip().splitlines()) != 1:
        problems.append(f"exit {code}, stdout {said.out!r}, stderr {said.err!r}")
    elif "could not write the gate trail" not in said.err:
        problems.append(f"stderr does not say the trail could not be written: {said.err!r}")
    if fails.startswith("seeded-"):
        assert problems, fails
    else:
        assert problems == []


@pytest.mark.parametrize("stopped_by", ["an-interrupt", "an-error-of-another-kind"])
def test_a_stopped_write_leaves_no_temporary_file(stopped_by, tmp_path, monkeypatch):
    """An invocation stopped while it writes the new trail, by an interrupt or
    by an error that is no OSError, raises it again with no temporary file
    left in the run folder and the earlier trail where it was."""
    import io

    run_dir = tmp_path / "run"
    run_dir.mkdir()
    earlier = b"# Gate trail: an earlier sample\n"
    (run_dir / "gate-trail.md").write_bytes(earlier)
    monkeypatch.setattr(gate_trail, "render", lambda *args, **kwargs: "# Gate trail: a later sample\n")
    stop = KeyboardInterrupt() if stopped_by == "an-interrupt" else RuntimeError("a sample stop")

    class Stopping:
        """The file the temporary trail is written to, stopped at its first write."""

        def __init__(self, handle):
            self.handle = handle

        def __enter__(self):
            return self

        def __exit__(self, *raised):
            self.handle.close()
            return False

        def write(self, text):
            raise stop

    def stopping_open(file, mode="r", *args, **kwargs):
        handle = io.open(file, mode, *args, **kwargs)
        # A descriptor a temporary file was made under, or a path in the run folder, opened for writing.
        named = isinstance(file, (str, Path)) and Path(file).parent == run_dir
        return Stopping(handle) if (named or isinstance(file, int)) and any(flag in mode for flag in "wx") else handle

    monkeypatch.setattr(gate_trail, "open", stopping_open, raising=False)

    with pytest.raises(type(stop)):
        gate_trail.main(
            ["--run-dir", str(run_dir), "--profile", "light", "--epic", "61", "--story", "61-1-sample-story", "--repo", str(tmp_path)]
        )

    assert {path.name: path.read_bytes() for path in run_dir.iterdir()} == {"gate-trail.md": earlier}


@pytest.mark.skipif(os.name == "nt", reason="the mode bits a umask sets are POSIX ones")
@pytest.mark.parametrize(("umask", "mode"), [pytest.param(0o022, 0o644, id="umask-022"), pytest.param(0o027, 0o640, id="umask-027")])
def test_the_trail_takes_the_mode_the_umask_gives_a_new_file(umask, mode, tmp_path, monkeypatch, capsys):
    """The trail an invocation writes over an earlier one takes the mode the
    umask gives a file `open` creates, `0o666` less the umask, not the
    owner-only mode of the temporary file it is first written to; the earlier
    trail, kept beside it, keeps its own mode. `main` runs in this process,
    `render` answering a sample trail."""
    import stat

    run_dir = tmp_path / "run"
    run_dir.mkdir()
    earlier = run_dir / "gate-trail.md"
    earlier.write_bytes(b"# Gate trail: an earlier sample\n")
    earlier.chmod(0o604)
    monkeypatch.setattr(gate_trail, "render", lambda *args, **kwargs: "# Gate trail: a later sample\n")
    previous = os.umask(umask)
    try:
        code = gate_trail.main(
            ["--run-dir", str(run_dir), "--profile", "light", "--epic", "61", "--story", "61-1-sample-story", "--repo", str(tmp_path)]
        )
    finally:
        os.umask(previous)
    assert code == 0, capsys.readouterr().err
    modes = {path.name: stat.S_IMODE(path.stat().st_mode) for path in run_dir.iterdir() if path.name != _LOCK}
    assert modes == {"gate-trail.md": mode, "gate-trail-1.md": 0o604}, {name: oct(found) for name, found in modes.items()}


@pytest.mark.parametrize("standing", ["a-folder", "a-link-to-no-file"])
def test_something_that_is_no_trail_at_the_trail_name_ends_the_write_cleanly(standing, tmp_path, monkeypatch, capsys):
    """Something that is no trail standing at `gate-trail.md`, a folder or a
    link to no file, is neither kept aside nor written over: the script
    prints one line on stderr, nothing on stdout, exits 1, and leaves it as
    it was and no temporary file. `main` runs in this process, `render`
    answering a sample trail."""
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    there = run_dir / "gate-trail.md"
    nowhere = run_dir / "no-such-sample.md"
    if standing == "a-folder":
        there.mkdir()
    else:
        there.symlink_to(nowhere)
    monkeypatch.setattr(gate_trail, "render", lambda *args, **kwargs: "# Gate trail: a later sample\n")

    code = gate_trail.main(
        ["--run-dir", str(run_dir), "--profile", "light", "--epic", "61", "--story", "61-1-sample-story", "--repo", str(tmp_path)]
    )

    said = capsys.readouterr()
    assert code == 1 and said.out == "" and len(said.err.strip().splitlines()) == 1, (code, said.out, said.err)
    assert [path.name for path in run_dir.iterdir() if path.name != _LOCK] == ["gate-trail.md"]
    if standing == "a-folder":
        assert there.is_dir() and not there.is_symlink()
    else:
        assert there.is_symlink() and os.readlink(there) == str(nowhere)


# ---------------------------------------------------------------------------
# Invocations in processes of their own, one paused at a step of its write
# ---------------------------------------------------------------------------

# A process that runs, once, the `_write_trail` of the gate_trail.py in the scripts folder it is given, writing the
# trail text it is given into the run folder. Each call that gives a file a name or takes one away (a rename, a
# replace, a link, an unlink) is a move. With a step from 0 the process pauses before its first move (step 0) or
# right after the move of that number, marks that in its marks folder and reads one byte from stdin: the test then
# lets it go on, or kills it. Where it finds the run folder's lock held, it marks that before it waits for the lock.
_PAUSING_WRITE = r'''
import fcntl
import importlib.util
import os
import sys
from pathlib import Path

scripts, run_dir, text, step, marks = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]), Path(sys.argv[5])
sys.path.insert(0, str(scripts))
spec = importlib.util.spec_from_file_location("gate_trail", scripts / "gate_trail.py")
gate_trail = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate_trail)
moves = 0


def pause():
    (marks / "paused").touch()
    sys.stdin.buffer.read(1)


def counted(real):
    def move(*args, **kwargs):
        global moves
        if step == 0 and moves == 0:
            pause()
        done = real(*args, **kwargs)
        moves += 1
        if moves == step:
            pause()
        return done

    return move


for name in ("rename", "replace", "link", "unlink"):
    setattr(os, name, counted(getattr(os, name)))
real_flock = fcntl.flock


def flock(handle, operation):
    try:
        real_flock(handle, operation | fcntl.LOCK_NB)
    except BlockingIOError:
        (marks / "waiting").touch()
        real_flock(handle, operation)


fcntl.flock = flock
gate_trail._write_trail(run_dir / "gate-trail.md", text)
'''
# The step of a process that never pauses.
_NO_PAUSE = -1

# Each seeded copy of gate_trail.py the process tests run: the statements it changes, and what each becomes.
_MOVE_SEEDS = {
    # The lock taken out: invocations at once no longer take turns.
    "seeded-a-copy-with-the-lock-taken-out": (
        ("record_io.held_lock(out.with_name(_LOCK_NAME))", '__import__("contextlib").nullcontext()'),
    ),
    # Each move a hard link and then the old name removed: a kill between the two leaves one trail under two names.
    "seeded-a-copy-whose-moves-link-then-unlink": (
        ("    os.rename(out, target)\n", "    os.link(out, target)\n    os.unlink(out)\n"),
        (
            "                os.rename(temporary, out)\n",
            "                os.link(temporary, out)\n                os.unlink(temporary)\n",
        ),
    ),
}


def _scripts_for(case: str, tmp_path: Path) -> Path:
    """The scripts folder a case runs: the real one, or for a seeded case a copy whose gate_trail.py its seed changes."""
    seed = next((changes for name, changes in _MOVE_SEEDS.items() if case.startswith(name)), None)
    if seed is None:
        return SCRIPTS
    copy = tmp_path / "scripts"
    shutil.copytree(SCRIPTS, copy, ignore=shutil.ignore_patterns("__pycache__", "tests"))
    script = copy / "gate_trail.py"
    source = script.read_text(encoding="utf-8")
    for old, new in seed:
        assert source.count(old) == 1, old
        source = source.replace(old, new)
    script.write_text(source, encoding="utf-8")
    return copy


def _start_write(tmp_path: Path, scripts: Path, run_dir: Path, text: bytes, step: int, name: str):
    """Start the pausing write of `text` in a process of its own, from the wrapper in `tmp_path`; return the process
    and its marks folder."""
    wrapper = tmp_path / "pausing_write.py"
    if not wrapper.exists():
        wrapper.write_text(_PAUSING_WRITE, encoding="utf-8")
    marks = tmp_path / f"marks-{name}"
    marks.mkdir()
    process = subprocess.Popen(
        [sys.executable, "-I", str(wrapper), str(scripts), str(run_dir), text.decode("utf-8"), str(step), str(marks)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=tmp_path,
    )
    return process, marks


def _until(mark: Path, process: subprocess.Popen) -> bool:
    """Wait until `mark` exists, True, or until `process` has ended without it, False."""
    for _ in range(120_000):
        if mark.exists():
            return True
        if process.poll() is not None:
            return mark.exists()
        time.sleep(0.001)
    return mark.exists()


def _layout(run_dir: Path, texts: dict[str, bytes]) -> tuple[list[tuple[str, str]], list[list[str]]]:
    """The run folder, the lock file left out: each file's name (`<temporary>` for a temporary trail's) beside the
    key in `texts` of the trail it holds (`<other>` for none), and each group of names that hold one file."""
    layout, names_of = [], {}
    for path in run_dir.iterdir():
        if path.name == _LOCK:
            continue
        data = path.read_bytes()
        held = next((key for key, text in texts.items() if text == data), "<other>")
        temporary = path.name.startswith(".gate-trail.md.") and path.name.endswith(".tmp")
        layout.append(("<temporary>" if temporary else path.name, held))
        names_of.setdefault(path.stat().st_ino, []).append(path.name)
    return sorted(layout), sorted(sorted(names) for names in names_of.values() if len(names) > 1)


def _ended(process: subprocess.Popen | None) -> None:
    """Kill `process` where it still runs."""
    if process is not None and process.poll() is None:
        process.kill()
        process.communicate()


@pytest.mark.skipif(os.name == "nt", reason="the lock is a POSIX flock")
@pytest.mark.parametrize(
    ("case", "step"),
    [
        pytest.param("paused-before-anything-moved", 0, id="paused-before-anything-moved"),
        pytest.param("paused-between-the-two-moves", 1, id="paused-between-the-two-moves"),
        pytest.param("paused-after-its-trail-is-in-place", 2, id="paused-after-its-trail-is-in-place"),
        pytest.param("seeded-a-copy-with-the-lock-taken-out", 0, id="seeded-a-copy-with-the-lock-taken-out"),
    ],
)
def test_an_invocation_started_inside_anothers_lock_waits_its_turn(case, step, tmp_path):
    """A second invocation started while a first one holds the run folder's
    lock, paused before anything moved, between its two moves or after its
    trail is in place, waits for that lock, and once the first one ends keeps
    the first one's trail aside: the earlier trail, the first one's and the
    second one's are each kept once, under names of their own, the second
    one's at `gate-trail.md`, and the lock file stays behind. Each invocation
    runs the script's own `_write_trail` in a process of its own. Its seeded
    case, a copy with the lock taken out, whose second invocation goes ahead
    and whose first one then moves the second one's trail over the earlier
    one, is reported."""
    scripts = _scripts_for(case, tmp_path)
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    texts = {
        "earlier": b"# Gate trail: an earlier sample\n",
        "first": b"# Gate trail: a first invocation's sample\n",
        "second": b"# Gate trail: a second invocation's sample\n",
    }
    (run_dir / "gate-trail.md").write_bytes(texts["earlier"])
    problems = []
    first, first_marks = _start_write(tmp_path, scripts, run_dir, texts["first"], step, "first")
    second = None
    try:
        assert _until(first_marks / "paused", first), first.communicate(timeout=60)
        second, second_marks = _start_write(tmp_path, scripts, run_dir, texts["second"], _NO_PAUSE, "second")
        if not _until(second_marks / "waiting", second) or second.poll() is not None:
            problems.append("the second invocation went ahead while the first one held the lock")
        _, first_err = first.communicate(b"g", timeout=60)
        _, second_err = second.communicate(timeout=60)
    finally:
        _ended(first)
        _ended(second)
    for name, process, err in (("first", first, first_err), ("second", second, second_err)):
        if process.returncode != 0:
            problems.append(f"the {name} invocation exited {process.returncode}: {err.decode('utf-8', 'replace')}")
    layout, shared = _layout(run_dir, texts)
    expected = [("gate-trail-1.md", "earlier"), ("gate-trail-2.md", "first"), ("gate-trail.md", "second")]
    if layout != expected or shared:
        problems.append(f"the run folder holds {layout}, names sharing one file {shared}, not {expected}")
    if case.startswith("seeded-"):
        assert problems, case
    else:
        assert problems == [], problems
        assert (run_dir / _LOCK).is_file()


# What a kill at each step leaves in the run folder, and what the next invocation then leaves there: each file's
# name (`<temporary>` for a temporary trail's) beside the trail it holds. The step is the one the killed process
# pauses at.
_KILLS = {
    "killed-before-anything-moved": (
        0,
        [("<temporary>", "killed"), ("gate-trail.md", "earlier")],
        [("<temporary>", "killed"), ("gate-trail-1.md", "earlier"), ("gate-trail.md", "next")],
    ),
    "killed-after-the-earlier-trail-moved-aside": (
        1,
        [("<temporary>", "killed"), ("gate-trail-1.md", "earlier")],
        [("<temporary>", "killed"), ("gate-trail-1.md", "earlier"), ("gate-trail.md", "next")],
    ),
    "killed-after-its-trail-is-in-place": (
        2,
        [("gate-trail-1.md", "earlier"), ("gate-trail.md", "killed")],
        [("gate-trail-1.md", "earlier"), ("gate-trail-2.md", "killed"), ("gate-trail.md", "next")],
    ),
}
_KILLS["seeded-a-copy-whose-moves-link-then-unlink-killed-between-the-two"] = _KILLS[
    "killed-after-the-earlier-trail-moved-aside"
]


@pytest.mark.skipif(os.name == "nt", reason="SIGKILL and the lock are POSIX ones")
@pytest.mark.parametrize("case", list(_KILLS))
def test_a_killed_invocation_leaves_every_trail_under_one_name(case, tmp_path):
    """An invocation killed with SIGKILL at any step of its write, before
    anything moved, after the earlier trail moved aside or after its own
    trail is in place, leaves every trail under one name: no two names hold
    one file, the earlier trail is kept once, and its own trail once, in
    place or in its temporary file. Its lock goes with its process, so the
    next invocation then runs to its end and keeps each trail once. The
    killed invocation runs the script's own `_write_trail` in a process of
    its own, paused at that step. Its seeded case, a copy whose moves are a
    hard link and then the old name removed, killed between the two, is
    reported."""
    step, after_kill, after_next = _KILLS[case]
    scripts = _scripts_for(case, tmp_path)
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    texts = {
        "earlier": b"# Gate trail: an earlier sample\n",
        "killed": b"# Gate trail: a killed invocation's sample\n",
        "next": b"# Gate trail: the next invocation's sample\n",
    }
    (run_dir / "gate-trail.md").write_bytes(texts["earlier"])
    killed, marks = _start_write(tmp_path, scripts, run_dir, texts["killed"], step, "killed")
    try:
        paused = _until(marks / "paused", killed)
    finally:
        _ended(killed)
    assert paused, "the invocation ended before it reached the step"
    problems = []
    layout, shared = _layout(run_dir, texts)
    if layout != after_kill or shared:
        problems.append(f"after the kill the run folder holds {layout}, names sharing one file {shared}, not {after_kill}")
    following, _ = _start_write(tmp_path, scripts, run_dir, texts["next"], _NO_PAUSE, "next")
    try:
        _, err = following.communicate(timeout=60)
    except subprocess.TimeoutExpired:
        problems.append("the next invocation never ended: the killed invocation's lock outlived its process")
        err = b""
    finally:
        _ended(following)
    if following.returncode != 0:
        problems.append(f"the next invocation exited {following.returncode}: {err.decode('utf-8', 'replace')}")
    layout, shared = _layout(run_dir, texts)
    if layout != after_next or shared:
        problems.append(f"after the next invocation the run folder holds {layout}, names sharing one file {shared}")
    if case.startswith("seeded-"):
        assert problems, case
    else:
        assert problems == [], problems


# Each leftover temporary trail an invocation killed before its clean-up could leave: its name, beside the trail.
_LEFTOVERS = {
    "one-named-by-this-process-id": lambda: f".gate-trail.md.{os.getpid()}.tmp",
    "one-named-as-a-temporary-file-is-now": lambda: ".gate-trail.md.sampleab.tmp",
}


@pytest.mark.parametrize("leftover", list(_LEFTOVERS))
def test_a_leftover_temporary_trail_neither_blocks_nor_is_read(leftover, tmp_path, monkeypatch, capsys):
    """A temporary trail an earlier invocation left behind when it was killed
    stays as it was: the next invocation writes its own trail, under a name of
    its own, moves the earlier trail aside and exits 0, and the trail it writes
    holds nothing of the leftover."""
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    earlier = b"# Gate trail: an earlier sample\n"
    (run_dir / "gate-trail.md").write_bytes(earlier)
    stale = b"# Gate trail: a sample left half-written"
    (run_dir / _LEFTOVERS[leftover]()).write_bytes(stale)
    later = "# Gate trail: a later sample\n"
    monkeypatch.setattr(gate_trail, "render", lambda *args, **kwargs: later)

    code = gate_trail.main(
        ["--run-dir", str(run_dir), "--profile", "light", "--epic", "61", "--story", "61-1-sample-story", "--repo", str(tmp_path)]
    )

    said = capsys.readouterr()
    assert code == 0 and said.err == "", (code, said.err)
    found = _run_folder(run_dir)
    assert found == {
        "gate-trail.md": later.encode("utf-8"),
        "gate-trail-1.md": earlier,
        _LEFTOVERS[leftover](): stale,
    }, sorted(found)


@pytest.mark.parametrize(
    "case",
    [
        "a-header-with-a-suffix",
        "a-header-it-reads-with-no-suffix",
        "a-header-it-does-not-read-with-a-suffix",
        "a-bold-header-with-a-suffix",
        "a-node-header-beside-a-tests-header",
        "seeded-a-copy-that-matches-whole-headers-only",
        "seeded-a-copy-that-reads-no-tests-header",
        "seeded-a-copy-that-reads-every-suffixed-header-as-tests",
        "seeded-a-copy-that-reads-the-node-header-as-test",
    ],
)
def test_a_test_header_with_a_suffix_is_read(case, tmp_path):
    """A matrix's test column is read under a header whose name before a
    parenthesized suffix is one the trail reads: ``Tests (`path:line`)``
    gives the trail its planned tests, and so does ``**Tests** (`path:line`)``;
    `Tests`, with no suffix, still does (a control); ``Notes (`path:line`)``,
    whose name is none the trail reads, gives no test column, every
    planned-test cell `n/a`, as before (a control); and a header the trail
    reads whole keeps its own place in the preference, so `Test (node)` beside
    `Tests` leaves `Tests` the test column, as before (a control). Each seeded
    case renders with a copy of the script, one that matches whole headers
    only, one that reads no `tests` header, one that reads every suffixed
    header as `tests` and one that reads `Test (node)` as `test`, and is
    reported."""
    # Each case: the headers between the criterion and the result, the one the trail reads as the test column
    # (None for none), and the copy's change, if any.
    cases = {
        "a-header-with-a-suffix": (("Tests (`path:line`)",), 0, None),
        "a-header-it-reads-with-no-suffix": (("Tests",), 0, None),
        "a-header-it-does-not-read-with-a-suffix": (("Notes (`path:line`)",), None, None),
        "a-bold-header-with-a-suffix": (("**Tests** (`path:line`)",), 0, None),
        "a-node-header-beside-a-tests-header": (("Test (node)", "Tests"), 1, None),
        "seeded-a-copy-that-matches-whole-headers-only": (
            ("Tests (`path:line`)",),
            0,
            "_header_name = lambda header: header",
        ),
        "seeded-a-copy-that-reads-no-tests-header": (
            ("Tests",),
            0,
            '_TEST_HEADER_PREFERENCE = tuple(name for name in _TEST_HEADER_PREFERENCE if name != "tests")',
        ),
        "seeded-a-copy-that-reads-every-suffixed-header-as-tests": (
            ("Notes (`path:line`)",),
            None,
            '_normalize_header = lambda cell, _read=_normalize_header: "tests" if "(" in cell else _read(cell)',
        ),
        "seeded-a-copy-that-reads-the-node-header-as-test": (
            ("Test (node)", "Tests"),
            1,
            '_normalize_header = lambda cell, _read=_normalize_header: "test" if _read(cell) == "test (node)" else _read(cell)',
        ),
    }
    headers, read, change = cases[case]
    module = gate_trail
    if change is not None:
        module = _mutant('if __name__ == "__main__":', change + '\n\n\nif __name__ == "__main__":')
    story = "61-1-sample-story"
    trace = tmp_path / "test-artifacts" / "traceability"
    trace.mkdir(parents=True)
    columns = [[f"`tests/test_sample.py:{n}{at}`" for n in (1, 2)] for at in range(len(headers))]
    body = "".join(f"| AC-{n} | " + " | ".join(column[n - 1] for column in columns) + " | PASS |\n" for n in (1, 2))
    (trace / f"trace-{story}.md").write_text(
        "---\nworkflowType: 'testarch-trace'\n---\n\n"
        f"| AC | {' | '.join(headers)} | Result |\n|{' -- |' * (len(headers) + 2)}\n{body}",
        encoding="utf-8",
    )
    text = module.render(
        [story],
        epic="61",
        profile="light",
        impl_artifacts=tmp_path / "impl-artifacts",
        test_artifacts=trace.parent,
        trace_output=trace,
        decision_log=None,
        repo=tmp_path,
    )
    planned = [row[1] for row in rows(section(text, story))]
    reported = planned != (columns[read] if read is not None else ["n/a", "n/a"])
    assert reported == case.startswith("seeded"), (case, planned)
