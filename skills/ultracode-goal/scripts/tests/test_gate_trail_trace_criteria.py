#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Which criteria `gate_trail.py` takes from a trace report.

- `test_a_total_row_is_no_criterion`: the row that closes a matrix, from a
  trace report or an acceptance checklist, is left out, and a criterion whose
  text only speaks of a total stays.
- `test_headings_of_the_template_are_criteria`: a report in the layout of TEA's
  trace template, one heading for each criterion with its `Coverage` and
  `Tests` entries, gives each of them to the story's section.
- `test_a_heading_is_a_criterion_only_where_coverage_stands_under_it`: the
  template's other headings, its samples and a fenced copy give none, and a
  report with a criterion table is read by that table.
- `test_a_report_that_gives_no_criterion_says_so`: the section names the report
  on one line, and no other section gains that line.

Each report is written here, into a run folder under the test's own temporary
one, and every criterion, test and path in it is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[1] / "gate_trail.py"
_STORY = "57-1-sample-story"
_NOTE = "- Criteria: none read. The trace report trace-57-1.md was read, and gives no criterion"


def _module():
    spec = importlib.util.spec_from_file_location("gate_trail_criteria", _SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _section(tmp_path: Path, report: str | None, checklist: str | None = None) -> tuple[list[str], list[list[str]]]:
    """The lines and the table rows of the story's section, the trail written by the script itself."""
    tests, run = tmp_path / "tests", tmp_path / "run"
    trace = tests / "traceability"
    trace.mkdir(parents=True)
    if report is not None:
        (trace / "trace-57-1.md").write_text(report, encoding="utf-8")
    (trace / "gate-decision-57-1.json").write_text(json.dumps({"gate_status": "PASS"}), encoding="utf-8")
    if checklist is not None:
        (tests / f"atdd-checklist-{_STORY}.md").write_text(checklist, encoding="utf-8")
    done = subprocess.run(
        [
            sys.executable, "-I", "-S", "-B", str(_SCRIPT), "--run-dir", str(run), "--epic", "57", "--story", _STORY,
            "--profile", "light" if checklist is None else "production", "--trace-output", str(trace),
            "--test-artifacts", str(tests), "--impl-artifacts", str(tmp_path), "--repo", str(tmp_path),
        ],
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr
    text = (run / "gate-trail.md").read_text(encoding="utf-8")
    lines = text[text.index(f"## Story {_STORY}") :].splitlines()
    table = [line for line in lines if line.startswith("|")]
    return lines, [[cell.strip() for cell in line.strip("|").split("|")] for line in table[2:]]


_MATRIX = """# Trace report

| AC | Test | Status |
| --- | --- | --- |
| AC-1 | `test_reads_a_row` | PASS |
| AC-2: the total is shown | `test_shows_the_total` | PASS |
"""


@pytest.mark.parametrize("source", ["trace-report", "checklist"])
@pytest.mark.parametrize("cell", ["Total", "**Total**", "totals", "_TOTALS_", "`total`"])
def test_a_total_row_is_no_criterion(tmp_path, cell, source):
    text = f"{_MATRIX}| {cell} | 2 | 2/2 |\n"
    _, rows = _section(tmp_path, *((text, None) if source == "trace-report" else (None, text)))
    assert [row[0] for row in rows] == ["AC-1", "AC-2: the total is shown"]


def _criterion(heading: str, coverage: str = "- **Coverage:** FULL \u2705", tests: str = "", more: str = "") -> str:
    return f"#### {heading}\n\n{coverage}\n{tests}{more}\n---\n\n"


_TWO_TESTS = (
    "- **Tests:**\n"
    "  - `57.1-UNIT-001` - tests/rows.py:12\n"
    "    - **Given:** a sample file\n"
    "    - **When:** it is read\n"
    "    - **Then:** each row is kept\n"
    "  - `57.1-UNIT-002` - tests/rows.py:30\n"
)
_GAPS = "\n- **Gaps:**\n  - Missing: an empty file\n\n- **Recommendation:** add `57.1-UNIT-003`\n"
_TEMPLATE = (
    "# Traceability Matrix & Gate Decision - Story 57.1\n\n### Coverage Summary\n\n"
    "| Priority | Total Criteria | FULL Coverage | Coverage % | Status |\n| --- | --- | --- | --- | --- |\n"
    "| P0 | 1 | 1 | 100% | PASS |\n| **Total** | **2** | **1** | **50%** | **WARN** |\n\n### Detailed Mapping\n\n"
    + _criterion("AC-1: a row is read (P0)", tests=_TWO_TESTS)
    + _criterion("AC-2: an empty file is refused (P1)", "- **Coverage**: PARTIAL", "- **Tests:** none yet\n", _GAPS)
)
_HEADING_ROWS = [
    ["AC-1: a row is read (P0)", "`57.1-UNIT-001` - tests/rows.py:12; `57.1-UNIT-002` - tests/rows.py:30", "coverage: FULL \u2705"],
    ["AC-2: an empty file is refused (P1)", "none yet", "coverage: PARTIAL"],
]


def test_headings_of_the_template_are_criteria(tmp_path):
    lines, rows = _section(tmp_path, _TEMPLATE)
    assert [row[:3] for row in rows] == _HEADING_ROWS
    assert "- Criteria and planned tests: trace-57-1.md" in lines
    assert not any(line.startswith("- Criteria:") for line in lines)


_OTHER_HEADINGS = {
    "a-heading-with-no-coverage": "#### High Priority Gaps (PR BLOCKER)\n\n1 gap found.\n\n1. **AC-2** (P1)\n   - Current Coverage: PARTIAL\n",
    "a-sample-of-the-template": _criterion("Example: AC-1: User can login with email and password (P0)", tests=_TWO_TESTS),
    "a-fenced-copy": f"```markdown\n{_criterion('AC-9: in a fence (P3)')}```\n",
    "another-level": _criterion("AC-9: one level up (P3)").replace("#### ", "### "),
}


@pytest.mark.parametrize("other", _OTHER_HEADINGS)
def test_a_heading_is_a_criterion_only_where_coverage_stands_under_it(other):
    trail = _module()
    assert [list(row) for row in trail._criterion_headings(f"{_TEMPLATE}{_OTHER_HEADINGS[other]}")] == _HEADING_ROWS
    assert trail._criterion_headings(_OTHER_HEADINGS[other]) == []


def test_a_criterion_table_is_read_before_the_headings(tmp_path):
    _, rows = _section(tmp_path, _MATRIX + "\n" + _criterion("AC-9: in a heading (P3)"))
    assert [row[0] for row in rows] == ["AC-1", "AC-2: the total is shown"]


_NO_CRITERION = {
    "prose-alone": "# Trace report\n\nEvery criterion is covered by the two tests of rows.py.\n",
    "thresholds-alone": "| Criterion | Threshold | Actual | Status |\n| --- | --- | --- | --- |\n| P0 Coverage | 100% | 100% | MET |\n",
    "headings-with-no-coverage": "#### AC-1: a row is read (P0)\n\n- Tests: `57.1-UNIT-001`\n",
}


@pytest.mark.parametrize("report", _NO_CRITERION)
def test_a_report_that_gives_no_criterion_says_so(tmp_path, report):
    lines, rows = _section(tmp_path, _NO_CRITERION[report])
    assert [row[:3] for row in rows] == [["n/a"] * 3]
    assert len([line for line in lines if line.startswith(_NOTE)]) == 1


@pytest.mark.parametrize("report", [None, "", _MATRIX], ids=["no-report", "an-empty-report", "a-report-with-a-table"])
def test_no_other_section_carries_that_line(tmp_path, report):
    lines, _ = _section(tmp_path, report)
    assert not any(line.startswith("- Criteria:") for line in lines)


def test_a_long_run_of_blanks_is_read_at_once():
    blanks = " " * 60_000
    text = f"#### AC-1: a{blanks}b\n- **Coverage:**{blanks}FULL\n- **Tests:**\n  -{blanks}x\n  - y{blanks}\n"
    assert _module()._criterion_headings(text) == [(f"AC-1: a{blanks}b", "x; y", "coverage: FULL")]
