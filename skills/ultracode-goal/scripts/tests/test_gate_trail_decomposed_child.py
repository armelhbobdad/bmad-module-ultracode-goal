#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Contract: a decomposed child's gate-trail section shows only its own criteria (issue #306).

Define-done has ATDD build a decomposed child's checklist from the parent's
whole AC list and scaffold the ids the child claims, so
`atdd-checklist-<child key>.md` lists its siblings' criteria too. `gate_trail.py`
rendered every listed criterion as a row, each beside the child's own verdict:
a sibling's criterion that no gate of this story decided read `advance`, the
misreading the trail exists to prevent.

The authority on which criteria a story owes is its `sprint-status.yaml` row
(`references/execute.md`, sizing). The row's AC citation is free text; its
machine record is the split record `.split-<parent key>.json` beside
`sprint-status.yaml`, which `story_sizing.py --parent --record` writes once the
claim map reconciles, and whose `claims` map gives each child's ids. No stage
text defines a `claimed` flag in the checklist, so none is read.

The contract, checked here on trails rendered from a temp tree whose split
record the real `story_sizing.py` writes, or one written in its shape:

- A story that one well-formed split record names as a child shows only the
  rows whose criterion cell opens with an id the record gives it, whatever the
  rows' source (its checklist, or its trace report under `--light`), and one
  `- Claimed criteria:` line names those ids, the record and how many other
  listed criteria were left out: a criterion counts once however many rows
  trace it, and a row with no id counts as one. The records are read beside
  the `sprint-status.yaml` the trail locates, in impl-artifacts or under
  `_bmad-output`. A child one record names twice is named once.
- Ids compare whole: `AC-1`, `AC1`, `AC 1`, `AC #1` and `1` are one id,
  `REQ-1` is another, `AC-10`, `AC-1-2` and `AC-1.2a` are not `AC-1`, and a
  cell that names an id after other text does not open with it. Numbers
  compare as integers, so `AC-01` is `AC-1`. A sub-numbered `AC-1.2` is the
  criterion of a claim of `AC-1`, unless the record claims `AC-1.2` itself.
- When no row ties to an id the child claims (claims spelled `REQ-<n>`
  against `AC-<n>` cells, a table whose criterion column holds text), no row
  is shown: the section renders its one `n/a` row, and the line says that
  none of the listed criteria matched the claimed ids. With no criteria
  listed at all, the section renders its one `n/a` row and the line.
- Every other section renders byte for byte as with no split record: a story
  no record names, and a child whose record does not parse, is not a split
  record of its own file's key, or gives it no claims or claims that are not
  ids as `story_sizing.py` writes them, a child two records name, and a tree
  with no `sprint-status.yaml`.
- A cell of `AC`, a long run of blanks and no number is read in linear time.
- `references/finalize.md`'s Gate trail section says so in one sentence, on
  the line of the property it applies ("It renders verdicts, it never forms
  one."), and names the line the script writes.

Anti-vacuous twins: each predicate rejects a one-statement mutant of the script
that breaks the rule it checks: one that reads no claims (the pre-edit
behaviour), one that filters every story, one that ties a row to a claim found
anywhere in its cell, one that reads an id anywhere in the cell, one that
counts rows, one that reads the records from impl-artifacts alone, one that
counts each naming of a child, and one each that compares digits as text,
compares ids exactly, reads no sibling's claims or never fails soft. The prose
predicate rejects the pre-edit section (the live text with the sentence taken
out), one-clause mutants and the sentence moved to another paragraph. Stated
limit: the trail shows what the split record says; whether the record agrees
with the row's free-text AC citation is the writer's to keep.

Stdlib + pytest only.
"""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
import time
import types
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_SCRIPT = _SCRIPTS / "gate_trail.py"
_SIZING = _SCRIPTS / "story_sizing.py"
_FINALIZE = _SCRIPTS.parent / "references" / "finalize.md"

_PARENT = "61-1-sample-story"
_FIRST = "61-1a-sample-child"
_SECOND = "61-1b-sample-child"
_OTHER = "61-2-sample-story"
_STORIES = [_PARENT, _FIRST, _SECOND, _OTHER]
_PARENT_IDS = ("AC-1", "AC-2", "AC-3", "AC-4", "AC-5")
_CLAIMS = {_FIRST: ["AC-1", "AC-3"], _SECOND: ["AC-2", "AC-4", "AC-5"]}
_RECORD = f".split-{_PARENT}.json"

# The statements of `gate_trail.py` the mutants replace, as the script spells them.
_CLAIM_READ = "claimed = (claims or {}).get(story)"
_TIES = "ties = [_claim_of(_criterion_id(row[0]), claimed, longest) in owned for row in rows]"
_COUNT = "return kept, len(set(left) - {None}) + left.count(None)"
_SIBLING_IDS = "claimed = owned | {ident for ident in map(_criterion_id, record_ids) if ident is not None}"
_FAIL_SOFT = "if rows and not kept:"
_INTEGERS = 'part.lstrip("0") or "0"'
_OPENS = "_CELL_ID.match("
_RECORDS_DIR = 'sprint_status.parent.glob(".split-*.json")'
_NAMED_ONCE = "for child in dict.fromkeys(children or []):"


# --------------------------------------------------------------------------
# the tree a finalize reads
# --------------------------------------------------------------------------


def _checklist(rows: list[tuple[str, str]]) -> str:
    """A checklist holding TEA's AC table with a `Planned test` column: one
    row per (id cell, planned test cell)."""
    body = "".join(f"| {ident} | parent | criterion {ident} | {planned} |\n" for ident, planned in rows)
    return (
        "---\nworkflowType: 'testarch-atdd'\n---\n\n# ATDD Checklist\n\n## Acceptance Criteria\n\n"
        "| ID | ID source | Acceptance criterion | Planned test |\n"
        "| -- | --------- | -------------------- | ------------ |\n" + body
    )


def _child_checklist(story: str) -> str:
    """The checklist define-done has ATDD write for a child: the parent's
    whole AC list, a planned test for the claimed ids only."""
    return _checklist(
        [(ident, f"`tests/acceptance/{ident.lower()}.spec.ts`" if ident in _CLAIMS[story] else "")
         for ident in _PARENT_IDS]
    )


def _trace(ids: tuple[str, ...]) -> str:
    rows = "".join(f"| {ident} | `test_{ident.lower()}` | PASS |\n" for ident in ids)
    return (
        "---\nworkflowType: 'testarch-trace'\n---\n\n"
        "| AC | Test | Result |\n| -- | ---- | ------ |\n" + rows
    )


def _write_split_record(folder: Path) -> None:
    """The split record, written by the script execute.md has write it."""
    cmd = [sys.executable, str(_SIZING), "--parent-acs", ",".join(_PARENT_IDS)]
    for child, ids in _CLAIMS.items():
        cmd += ["--child", f"{child}={','.join(ids)}"]
    cmd += ["--parent", _PARENT, "--record", str(folder)]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert (folder / _RECORD).is_file()


def _tree(
    tmp_path: Path,
    *,
    record: bool = True,
    sprint_status: bool = True,
    output_tree: bool = False,
    checklists: dict[str, str] | None = None,
    traces: dict[str, tuple[str, ...]] | None = None,
) -> dict[str, Path]:
    """A run's artifacts: sprint-status.yaml with every story `done`, the split
    record beside it, each story's checklist (by default the children's as
    define-done has ATDD write them), any trace report, and a PASS gate file
    per story. sprint-status.yaml and the record sit in impl-artifacts, or,
    with `output_tree`, under `_bmad-output`, the other place a resume finds
    sprint-status.yaml."""
    impl = tmp_path / "impl-artifacts"
    test_artifacts = tmp_path / "test-artifacts"
    trace = test_artifacts / "traceability"
    trace.mkdir(parents=True)
    impl.mkdir()
    status = tmp_path / "_bmad-output" if output_tree else impl
    status.mkdir(exist_ok=True)
    if sprint_status:
        (status / "sprint-status.yaml").write_text(
            "development_status:\n  epic-61: in-progress\n"
            + "".join(f"  {story}: done\n" for story in _STORIES),
            encoding="utf-8",
        )
    if record:
        _write_split_record(status)
    if checklists is None:
        checklists = {
            _FIRST: _child_checklist(_FIRST),
            _SECOND: _child_checklist(_SECOND),
            _OTHER: _checklist([("AC-1", "`tests/acceptance/other-1.spec.ts`"), ("AC-2", "")]),
        }
    for story, text in checklists.items():
        (test_artifacts / f"atdd-checklist-{story}.md").write_text(text, encoding="utf-8")
    for story, ids in (traces or {}).items():
        (trace / f"trace-{story}.md").write_text(_trace(ids), encoding="utf-8")
    for story in _STORIES:
        gate = json.dumps({"gate_status": "PASS"})
        (trace / f"gate-decision-{story}.json").write_text(gate, encoding="utf-8")
    return {"impl": impl, "status": status, "test_artifacts": test_artifacts, "trace": trace, "repo": tmp_path}


def _record(parent: str, claims: dict[str, list[str]]) -> str:
    """A split record in the shape `story_sizing.py` writes."""
    parent_acs = [ident for ids in claims.values() for ident in ids]
    record = {"parent": parent, "children": list(claims), "parent_acs": parent_acs, "claims": claims}
    return json.dumps(record)


def _put_record(paths: dict[str, Path], claims: dict[str, list[str]], parent: str = _PARENT) -> None:
    (paths["status"] / f".split-{parent}.json").write_text(_record(parent, claims), encoding="utf-8")


def _load_live() -> types.ModuleType:
    spec = importlib.util.spec_from_file_location("gate_trail_decomposed_child_live", _SCRIPT)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


def _mutant(old: str, new: str) -> types.ModuleType:
    """gate_trail.py with one statement replaced, loaded as a module of its own."""
    source = _SCRIPT.read_text(encoding="utf-8")
    assert source.count(old) == 1, f"the mutated statement moved: {old!r}"
    module = types.ModuleType("gate_trail_decomposed_child_mutant")
    module.__file__ = str(_SCRIPT)
    exec(compile(source.replace(old, new), str(_SCRIPT), "exec"), module.__dict__)  # noqa: S102
    return module


# The pre-edit behaviour: no story's claims are read.
_PRE_EDIT = (_CLAIM_READ, "claimed = None")
# A trail that filters every story, named by a record or not.
_FILTERS_EVERY_STORY = (_CLAIM_READ, 'claimed = (claims or {}).get(story) or ("none", [], [])')
# A trail that ties a row to a claim when the claim occurs anywhere in its cell.
_SUBSTRING = (_TIES, "ties = [any(ident in row[0] for ident in claimed_ids) for row in rows]")
# A trail that reads a cell's id wherever in the cell it first finds one.
_ANYWHERE = (_OPENS, "_CELL_ID.search(")
# A trail that counts the rows it leaves out, not the criteria.
_COUNTS_ROWS = (_COUNT, "return kept, len(rows) - len(kept)")
# A trail that compares an id's numbers as text, so `AC-01` is not `AC-1`.
_DIGITS_AS_TEXT = (_INTEGERS, "part")
# A trail that ties a row only to the claimed id it spells, so `AC-1.2` is no claim's.
_EXACT_ONLY = (_TIES, "ties = [_criterion_id(row[0]) in owned for row in rows]")
# A trail that reads no sibling's claims, so it hands a claimed `AC-1.2` to `AC-1`.
_SIBLINGS_UNREAD = (_SIBLING_IDS, "claimed = owned")
# A trail that leaves out every row that ties to no claimed id, even all of them.
_NEVER_FAILS_SOFT = (_FAIL_SOFT, "if False:")
# A trail that, when no row ties to a claim, shows every listed row as before.
_SHOWS_EVERY_ROW = ("        return [], None\n", "        return rows, None\n")
# A trail that reads the records from impl-artifacts, wherever sprint-status.yaml is.
_IMPL_ONLY = (_RECORDS_DIR, 'impl_artifacts.glob(".split-*.json")')
# A trail that counts each naming of a child in a record as one more record.
_EACH_NAMING = (_NAMED_ONCE, "for child in children or []:")


def _render(paths: dict[str, Path], *, profile: str = "production", stories=None, trail=None) -> str:
    return (trail or _load_live()).render(
        list(stories or _STORIES),
        epic="61",
        profile=profile,
        impl_artifacts=paths["impl"],
        test_artifacts=paths["test_artifacts"],
        trace_output=paths["trace"],
        decision_log=None,
        repo=paths["repo"],
    )


def _section(trail: str, story: str) -> str:
    match = re.search(rf"^## Story {re.escape(story)}\n(.*?)(?=^## |\Z)", trail, re.MULTILINE | re.DOTALL)
    assert match, f"no section for {story} in:\n{trail}"
    return match.group(0)


def _rows(body: str) -> list[list[str]]:
    table = [line for line in body.splitlines() if line.startswith("| ")]
    return [[cell.strip() for cell in line.strip().strip("|").split("|")] for line in table[2:]]


def _claimed_lines(body: str) -> list[str]:
    return [line for line in body.splitlines() if line.startswith("- Claimed criteria:")]


def _claimed_line(ids: list[str], left_out: int | None) -> str:
    """The line, for `left_out` other listed criteria, or for none matched when None."""
    if left_out is None:
        tail = "none of the listed criteria matched the claimed ids, so none is shown"
    else:
        tail = f"{left_out} other listed {'criterion is' if left_out == 1 else 'criteria are'} left out"
    return f"- Claimed criteria: {', '.join(ids)}, from the split record `{_RECORD}`; {tail}"


def _child_failures(
    trail: str, story: str, kept: list[str], left_out: int | None, claims: list[str] | None = None
) -> list[str]:
    """What the child's section lacks: rows for `kept` alone, each with the
    gate's verdict, and the one line naming the claims (by default the
    child's in `_CLAIMS`), the record and the count, among the lines above
    the table."""
    body = _section(trail, story)
    found = []
    rows = _rows(body)
    if [row[0] for row in rows] != (kept or ["n/a"]):
        found.append(f"rows {[row[0] for row in rows]}, not {kept or ['n/a']}")
    if {row[3] for row in rows} != {"advance"}:
        found.append("a verdict cell is not the gate's")
    lines = _claimed_lines(body)
    if lines != [_claimed_line(claims or _CLAIMS[story], left_out)]:
        found.append(f"claimed lines {lines}")
    elif body.index(lines[0]) > body.index("\n| "):
        found.append("the claimed line is not above the table")
    return found


# --------------------------------------------------------------------------
# a child's section: its own criteria, and a line that says so
# --------------------------------------------------------------------------


def test_the_cli_renders_each_child_with_its_claimed_criteria_only(tmp_path):
    """Rendered as finalize runs it, each child keeps its claimed rows and
    names its claims; its siblings' criteria are left out."""
    paths = _tree(tmp_path / "tree")
    run_dir = tmp_path / "run"
    cmd = [sys.executable, str(_SCRIPT), "--run-dir", str(run_dir), "--profile", "production", "--epic", "61"]
    for story in _STORIES:
        cmd += ["--story", story]
    cmd += [
        "--impl-artifacts", str(paths["impl"]),
        "--trace-output", str(paths["trace"]),
        "--test-artifacts", str(paths["test_artifacts"]),
        "--repo", str(paths["repo"]),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    trail = (run_dir / "gate-trail.md").read_text(encoding="utf-8")
    assert _child_failures(trail, _FIRST, ["AC-1", "AC-3"], 3) == []
    assert _child_failures(trail, _SECOND, ["AC-2", "AC-4", "AC-5"], 2) == []
    planned = [row[1] for row in _rows(_section(trail, _FIRST))]
    assert planned == ["`tests/acceptance/ac-1.spec.ts`", "`tests/acceptance/ac-3.spec.ts`"]


def test_the_claimed_line_sits_beside_the_other_source_lines(tmp_path):
    body = _section(_render(_tree(tmp_path)), _FIRST)
    bullets = [line.split(":", 1)[0] for line in body.splitlines() if line.startswith("- ")]
    assert bullets == [
        "- Criteria and planned tests",
        "- Claimed criteria",
        "- Gate artifact",
        "- Verdict source",
        "- Baseline",
    ]


def test_the_child_predicate_rejects_the_pre_edit_trail(tmp_path):
    """Twin: the trail that reads no claims renders every listed criterion
    beside the child's verdict, with no line, as #306 found it."""
    trail = _render(_tree(tmp_path), trail=_mutant(*_PRE_EDIT))
    rows = _rows(_section(trail, _FIRST))
    assert [row[0] for row in rows] == list(_PARENT_IDS)
    assert {row[3] for row in rows} == {"advance"}
    assert _child_failures(trail, _FIRST, ["AC-1", "AC-3"], 3) == [
        f"rows {list(_PARENT_IDS)}, not ['AC-1', 'AC-3']",
        "claimed lines []",
    ]


def test_a_child_with_no_criteria_listed_renders_one_n_a_row_and_the_line(tmp_path):
    """No checklist and no trace report: nothing is listed, so nothing is
    left out, and the section keeps its one `n/a` row."""
    trail = _render(_tree(tmp_path, checklists={}), stories=[_FIRST])
    assert _child_failures(trail, _FIRST, [], 0) == []
    assert _rows(_section(trail, _FIRST)) == [["n/a", "n/a", "n/a", "advance", "n/a"]]


def test_the_records_are_read_beside_a_sprint_status_under_the_output_tree(tmp_path):
    """A resume finds sprint-status.yaml under `_bmad-output` when
    impl-artifacts holds none, and `story_sizing.py --record` writes the
    record beside it there: that is where the trail reads it."""
    paths = _tree(tmp_path, output_tree=True)
    assert not (paths["impl"] / "sprint-status.yaml").exists()
    assert not (paths["impl"] / _RECORD).exists()
    assert (tmp_path / "_bmad-output" / _RECORD).is_file()
    trail = _render(paths)
    assert _child_failures(trail, _FIRST, ["AC-1", "AC-3"], 3) == []
    assert _child_failures(trail, _SECOND, ["AC-2", "AC-4", "AC-5"], 2) == []


def test_the_output_tree_predicate_rejects_a_trail_that_reads_impl_artifacts(tmp_path):
    """Twin: a trail that looks for the records in impl-artifacts finds none
    there, and renders each child as before."""
    trail = _render(_tree(tmp_path, output_tree=True), trail=_mutant(*_IMPL_ONLY))
    assert _child_failures(trail, _FIRST, ["AC-1", "AC-3"], 3) != []
    assert _claimed_lines(_section(trail, _FIRST)) == []


# --------------------------------------------------------------------------
# the line counts criteria, not rows
# --------------------------------------------------------------------------


def test_the_light_profile_filters_the_trace_reports_rows(tmp_path):
    """Under `--light` the criteria come from the trace report; the rule is
    about which criteria the section shows, so it holds there too."""
    paths = _tree(tmp_path, traces={_FIRST: _PARENT_IDS, _OTHER: ("AC-1", "AC-2")})
    trail = _render(paths, profile="light")
    assert _child_failures(trail, _FIRST, ["AC-1", "AC-3"], 3) == []
    assert f"- Criteria and planned tests: trace-{_FIRST}.md" in _section(trail, _FIRST)
    assert [row[1] for row in _rows(_section(trail, _FIRST))] == ["`test_ac-1`", "`test_ac-3`"]
    assert [row[0] for row in _rows(_section(trail, _OTHER))] == ["AC-1", "AC-2"]


def test_the_light_profile_predicate_rejects_the_pre_edit_trail(tmp_path):
    paths = _tree(tmp_path, traces={_FIRST: _PARENT_IDS})
    trail = _render(paths, profile="light", trail=_mutant(*_PRE_EDIT))
    assert _child_failures(trail, _FIRST, ["AC-1", "AC-3"], 3) != []


# A trace report with several rows per criterion, as TEA writes one per test,
# and two rows that open with no id.
_SEVERAL_ROWS = ("AC-1", "AC-1", "AC-2", "AC-2", "AC-2", "AC-3", "AC-4", "AC-5", "AC-5", "Overall", "Overall")


def test_the_line_counts_each_left_out_criterion_once(tmp_path):
    """Eight rows are left out, but they trace three criteria (`AC-2`,
    `AC-4`, `AC-5`) and two rows with no id, each one of its own: five."""
    trail = _render(_tree(tmp_path, traces={_FIRST: _SEVERAL_ROWS}), profile="light", stories=[_FIRST])
    assert _child_failures(trail, _FIRST, ["AC-1", "AC-1", "AC-3"], 5) == []


def test_the_count_predicate_rejects_a_trail_that_counts_rows(tmp_path):
    trail = _render(
        _tree(tmp_path, traces={_FIRST: _SEVERAL_ROWS}), profile="light", stories=[_FIRST],
        trail=_mutant(*_COUNTS_ROWS),
    )
    assert _claimed_lines(_section(trail, _FIRST)) == [_claimed_line(_CLAIMS[_FIRST], 8)]
    assert _child_failures(trail, _FIRST, ["AC-1", "AC-1", "AC-3"], 5) != []


# --------------------------------------------------------------------------
# ids compare whole
# --------------------------------------------------------------------------

# (claimed id, the criterion cell's id, whether the row is the claim's)
_ID_FORMS = [
    ("AC-1", "AC-1", True),
    ("AC-1", "AC1", True),
    ("AC-1", "AC 1", True),
    ("AC-1", "AC #1", True),
    ("AC-1", "ac-1", True),
    ("AC-1", "1", True),
    ("1", "AC-1", True),
    ("1", "1", True),
    ("AC-1", "**AC-1**", True),
    ("AC-1", "`AC-1`", True),
    ("AC-1", "AC-1: the first criterion", True),
    ("REQ-1", "REQ-1", True),
    ("REQ-1", "req-1", True),
    ("AC-1", "AC-01", True),
    ("AC-01", "AC-1", True),
    ("1", "001", True),
    ("REQ-01", "REQ-1", True),
    ("AC-1.2", "AC-1.02", True),
    ("AC-1", "AC-1.2", True),
    ("1", "REQ-1", False),
    ("AC-1", "REQ-1", False),
    ("REQ-1", "1", False),
    ("REQ-1", "AC-1", False),
    ("AC-1", "AC-10", False),
    ("AC-1", "11", False),
    ("1", "11", False),
    ("AC-10", "AC-1", False),
    ("AC-1", "AC-1a", False),
    ("AC-1", "AC-1-2", False),
    ("AC-1", "AC-1.2a", False),
    ("AC-1.2", "AC-1", False),
    ("REQ-1", "REQ-10", False),
    ("AC-1", "the first criterion", False),
    ("2", "responds within 2 seconds", False),
    ("AC-1", "see AC-1", False),
]

# A criterion the child also claims, listed first, so a row is kept whatever
# the cell under test is, and the filter is not failing soft.
_ANCHOR = "AC-9"


def _form_trail(tmp_path: Path, claim: str, cell: str, *, anchored: bool = True, trail=None) -> str:
    """A child claiming `claim` whose checklist lists `cell`, after the
    anchor's row and with the anchor claimed too when `anchored`."""
    rows = [(_ANCHOR, "`a`"), (cell, "`t`")] if anchored else [(cell, "`t`")]
    paths = _tree(tmp_path, record=False, checklists={_FIRST: _checklist(rows)})
    _put_record(paths, {_FIRST: [claim, _ANCHOR] if anchored else [claim]})
    return _render(paths, stories=[_FIRST], trail=trail)


def _form_ids(forms) -> list[str]:
    return [f"{claim}~{cell}" for claim, cell, *_ in forms]


@pytest.mark.parametrize(("claim", "cell", "owned"), _ID_FORMS, ids=_form_ids(_ID_FORMS))
def test_a_row_is_the_childs_when_its_id_is_a_claimed_id_whole(tmp_path, claim, cell, owned):
    body = _section(_form_trail(tmp_path, claim, cell), _FIRST)
    assert [row[0] for row in _rows(body)] == ([_ANCHOR, cell] if owned else [_ANCHOR])
    assert _claimed_lines(body) == [_claimed_line([claim, _ANCHOR], 0 if owned else 1)]


@pytest.mark.parametrize(("claim", "cell", "owned"), _ID_FORMS, ids=_form_ids(_ID_FORMS))
def test_a_row_alone_is_shown_only_when_it_is_the_claims(tmp_path, claim, cell, owned):
    """A row the child's claim does not tie to, alone in its table, ties no
    row to a claimed id, so no row is shown, and the line says that none of
    the listed criteria matched."""
    body = _section(_form_trail(tmp_path, claim, cell, anchored=False), _FIRST)
    assert [row[0] for row in _rows(body)] == ([cell] if owned else ["n/a"])
    assert _claimed_lines(body) == [_claimed_line([claim], 0 if owned else None)]


_SUBSTRING_FORMS = [("1", "REQ-1"), ("AC-1", "AC-10"), ("1", "11")]


@pytest.mark.parametrize(("claim", "cell"), _SUBSTRING_FORMS, ids=_form_ids(_SUBSTRING_FORMS))
def test_the_id_predicate_rejects_a_substring_match(tmp_path, claim, cell):
    """Twin: a trail that ties a row to a claim found anywhere in its cell
    shows `REQ-1` as the child's `1`, the confusion story_sizing.py retires."""
    body = _section(_form_trail(tmp_path, claim, cell, trail=_mutant(*_SUBSTRING)), _FIRST)
    assert [row[0] for row in _rows(body)] == [_ANCHOR, cell]


_ANYWHERE_FORMS = [("2", "responds within 2 seconds"), ("AC-1", "see AC-1")]


@pytest.mark.parametrize(("claim", "cell"), _ANYWHERE_FORMS, ids=_form_ids(_ANYWHERE_FORMS))
def test_the_id_predicate_rejects_an_id_read_anywhere_in_the_cell(tmp_path, claim, cell):
    """Twin: a trail that reads the first id it finds anywhere in a cell
    takes a number in a criterion's text, or a cross-reference, for its id."""
    body = _section(_form_trail(tmp_path, claim, cell, trail=_mutant(*_ANYWHERE)), _FIRST)
    assert [row[0] for row in _rows(body)] == [_ANCHOR, cell]


_PADDED_FORMS = [("AC-1", "AC-01"), ("AC-01", "AC-1"), ("1", "001")]


@pytest.mark.parametrize(("claim", "cell"), _PADDED_FORMS, ids=_form_ids(_PADDED_FORMS))
def test_the_id_predicate_rejects_digits_compared_as_text(tmp_path, claim, cell):
    body = _section(_form_trail(tmp_path, claim, cell, trail=_mutant(*_DIGITS_AS_TEXT)), _FIRST)
    assert [row[0] for row in _rows(body)] == [_ANCHOR]


def test_zero_padded_cells_are_the_criteria_they_number(tmp_path):
    """A checklist that numbers `AC-01` to `AC-05` under a record that claims
    `AC-1` and `AC-3` for the child: the child keeps its own two rows."""
    padded = _checklist([(f"AC-0{n}", f"`t{n}`") for n in range(1, 6)])
    trail = _render(_tree(tmp_path, checklists={_FIRST: padded}), stories=[_FIRST])
    assert _child_failures(trail, _FIRST, ["AC-01", "AC-03"], 3) == []


def test_the_padding_predicate_rejects_digits_compared_as_text(tmp_path):
    """Twin: comparing digits as text ties no `AC-0<n>` cell to a claim."""
    padded = _checklist([(f"AC-0{n}", f"`t{n}`") for n in range(1, 6)])
    paths = _tree(tmp_path, checklists={_FIRST: padded})
    trail = _render(paths, stories=[_FIRST], trail=_mutant(*_DIGITS_AS_TEXT))
    assert _child_failures(trail, _FIRST, ["AC-01", "AC-03"], 3) != []


# Sub-numbered criteria of `AC-1`, and a sibling's `AC-3`.
_SUB_NUMBERED = _checklist([("AC-1.1", "`a`"), ("AC-1.2", "`b`"), ("AC-3", "`c`")])


def _sub_numbered_trail(tmp_path: Path, claims: dict[str, list[str]], trail=None) -> str:
    paths = _tree(tmp_path, record=False, checklists={_FIRST: _SUB_NUMBERED, _SECOND: _SUB_NUMBERED})
    _put_record(paths, claims)
    return _render(paths, stories=[_FIRST, _SECOND], trail=trail)


_CLAIMS_AC_1 = {_FIRST: ["AC-1"], _SECOND: ["AC-2", "AC-3"]}
_CLAIMS_AC_1_2 = {_FIRST: ["AC-1"], _SECOND: ["AC-1.2", "AC-3"]}


def test_a_sub_numbered_cell_is_the_criterion_of_the_claim_it_extends(tmp_path):
    """A child claiming `AC-1` keeps `AC-1.1` and `AC-1.2`, and leaves out
    its sibling's `AC-3`."""
    trail = _sub_numbered_trail(tmp_path, _CLAIMS_AC_1)
    assert _child_failures(trail, _FIRST, ["AC-1.1", "AC-1.2"], 1, claims=["AC-1"]) == []
    assert _child_failures(trail, _SECOND, ["AC-3"], 2, claims=["AC-2", "AC-3"]) == []


def test_a_sub_numbered_cell_the_record_claims_is_that_claims(tmp_path):
    """The record claims `AC-1.2` itself for the sibling, so `AC-1.2` is the
    sibling's and `AC-1.1` stays with `AC-1`."""
    trail = _sub_numbered_trail(tmp_path, _CLAIMS_AC_1_2)
    assert _child_failures(trail, _FIRST, ["AC-1.1"], 2, claims=["AC-1"]) == []
    assert _child_failures(trail, _SECOND, ["AC-1.2", "AC-3"], 1, claims=["AC-1.2", "AC-3"]) == []


def test_the_sub_number_predicate_rejects_a_trail_that_compares_ids_exactly(tmp_path):
    """Twin: matching the claimed id exactly ties none of `AC-1`'s
    sub-numbered rows to it, and its sibling's `AC-3` does not tie either."""
    trail = _sub_numbered_trail(tmp_path, _CLAIMS_AC_1, trail=_mutant(*_EXACT_ONLY))
    assert _child_failures(trail, _FIRST, ["AC-1.1", "AC-1.2"], 1, claims=["AC-1"]) != []


def test_the_sub_number_predicate_rejects_a_trail_that_reads_no_siblings_claims(tmp_path):
    """Twin: with the sibling's claims unread, `AC-1.2` is taken for a
    criterion of the child's `AC-1`."""
    trail = _sub_numbered_trail(tmp_path, _CLAIMS_AC_1_2, trail=_mutant(*_SIBLINGS_UNREAD))
    assert [row[0] for row in _rows(_section(trail, _FIRST))] == ["AC-1.1", "AC-1.2"]
    assert _child_failures(trail, _FIRST, ["AC-1.1"], 2, claims=["AC-1"]) != []


# --------------------------------------------------------------------------
# fail-soft: no row tied to a claimed id hides none
# --------------------------------------------------------------------------

_REQ_CLAIMS = {_FIRST: ["REQ-1", "REQ-3"], _SECOND: ["REQ-2", "REQ-4", "REQ-5"]}
_TEXT_FIRST = (
    "---\nworkflowType: 'testarch-atdd'\n---\n\n# ATDD Checklist\n\n"
    "| Acceptance criterion | Planned test |\n| -------------------- | ------------ |\n"
    "| The reader signs in with a passkey | `tests/acceptance/sign-in.spec.ts` |\n"
    "| A failed sign-in names its reason | `tests/acceptance/sign-in-failure.spec.ts` |\n"
)
_TEXT_ROWS = ["The reader signs in with a passkey", "A failed sign-in names its reason"]


_FAIL_SOFT_CASES = ("req-claims-against-ac-cells", "a-text-first-table", "claims-the-checklist-does-not-list")


def _fail_soft_case(tmp_path: Path, case: str) -> tuple[dict[str, Path], list[str], list[str]]:
    """A tree whose child's criteria no claimed id ties to, with the child's
    claims and the rows its section shows: claims spelled `REQ-<n>` against
    the `AC-<n>` cells of the checklist define-done has ATDD write, a
    checklist whose criterion column holds text, and claims the checklist
    does not list."""
    if case == "req-claims-against-ac-cells":
        paths = _tree(tmp_path, record=False)
        _put_record(paths, _REQ_CLAIMS)
        return paths, _REQ_CLAIMS[_FIRST], list(_PARENT_IDS)
    if case == "a-text-first-table":
        return _tree(tmp_path, checklists={_FIRST: _TEXT_FIRST}), _CLAIMS[_FIRST], _TEXT_ROWS
    unlisted = _checklist([("AC-6", "`a`"), ("AC-7", "`b`")])
    return _tree(tmp_path, checklists={_FIRST: unlisted}), _CLAIMS[_FIRST], ["AC-6", "AC-7"]


@pytest.mark.parametrize("case", _FAIL_SOFT_CASES)
def test_a_child_no_row_of_which_ties_to_a_claim_shows_none_of_them(tmp_path, case):
    """When the claims and the cells share no id, no listed criterion stands
    beside the child's verdict: the section renders its one `n/a` row, and
    the line says that none of the listed criteria matched the claimed ids."""
    paths, claims, shown = _fail_soft_case(tmp_path, case)
    trail = _render(paths, stories=[_FIRST])
    assert shown
    assert _child_failures(trail, _FIRST, [], None, claims=claims) == []


@pytest.mark.parametrize("case", _FAIL_SOFT_CASES)
def test_the_no_match_predicate_rejects_a_trail_that_shows_every_row(tmp_path, case):
    """Twin: a trail that falls back to every listed row puts each of them,
    a sibling's among them, beside the child's verdict."""
    paths, claims, shown = _fail_soft_case(tmp_path, case)
    trail = _render(paths, stories=[_FIRST], trail=_mutant(*_SHOWS_EVERY_ROW))
    assert [row[0] for row in _rows(_section(trail, _FIRST))] == shown
    assert _child_failures(trail, _FIRST, [], None, claims=claims) != []


@pytest.mark.parametrize("case", _FAIL_SOFT_CASES)
def test_the_no_match_predicate_rejects_a_trail_that_counts_every_row_out(tmp_path, case):
    """Twin: a trail with no case for a claim no row ties to renders the one
    `n/a` row too, but its line counts every listed criterion as left out and
    never says that none of them matched."""
    paths, claims, shown = _fail_soft_case(tmp_path, case)
    trail = _render(paths, stories=[_FIRST], trail=_mutant(*_NEVER_FAILS_SOFT))
    assert _rows(_section(trail, _FIRST)) == [["n/a", "n/a", "n/a", "advance", "n/a"]]
    assert _child_failures(trail, _FIRST, [], None, claims=claims) != []


# --------------------------------------------------------------------------
# a long cell is read in linear time
# --------------------------------------------------------------------------

# A blank run this long takes a backtracking read several CPU seconds (cubic in
# the run: about 6 s at 1,000 on Python 3.11), so a regression fails here at the
# first cell instead of hanging the suite; a linear read takes microseconds.
_BLANK_RUN = 1_000
# A dotted id this long costs a linear read a few milliseconds.
_LONG = 100_000
# CPU seconds, per cell.
_CPU_BOUND = 0.5


def test_a_long_cell_of_ac_and_blanks_is_read_in_linear_time():
    """A cell of `AC`, a run of spaces or tabs (with or without the `-` or
    `#` an id may hold) and no number: a backtracking read split the run
    among its blank repeats every way there is, in time cubic in the run. A
    cell of many dotted parts costs no more than a short one when tied to a
    claim. Timed in CPU, as the suite's other timing checks are, one cell at a
    time, so a backtracking read fails on the first cell it meets."""
    trail = _load_live()
    cells = [("AC" + run * _BLANK_RUN)[: _BLANK_RUN - 1] + "x" for run in (" ", "\t", " \t", " -", " #", " - # ")]
    assert {len(cell) for cell in cells} == {_BLANK_RUN}
    for cell in cells:
        start = time.process_time()
        read = trail._criterion_id(cell)
        cpu = time.process_time() - start
        assert read is None, repr(cell[:12])
        assert cpu < _CPU_BOUND, f"{cell[:12]!r}... took {cpu:.2f}s of CPU"
    dotted = ("1." * _LONG)[:_LONG]
    assert len(dotted) == _LONG
    start = time.process_time()
    kept, left_out = trail._claimed_rows([(dotted, "n/a", "n/a")], ["AC-1"], ["AC-1", "AC-2"])
    cpu = time.process_time() - start
    assert (len(kept), left_out) == (1, 0)
    assert cpu < _CPU_BOUND, f"the dotted cell took {cpu:.2f}s of CPU"


# --------------------------------------------------------------------------
# every other story renders as it did
# --------------------------------------------------------------------------


def test_a_story_no_record_names_renders_byte_identical(tmp_path):
    """The parent and an unrelated story, and the header, read the same with
    the split record beside sprint-status.yaml as without it."""
    with_record = _render(_tree(tmp_path / "with"))
    without = _render(_tree(tmp_path / "without", record=False))
    assert with_record != without, "control: the record changes the children's sections"
    for story in (_PARENT, _OTHER):
        assert _section(with_record, story) == _section(without, story)
    assert with_record.split("\n## ")[0] == without.split("\n## ")[0]


def test_the_byte_identity_predicate_rejects_a_trail_that_filters_every_story(tmp_path):
    trail = _mutant(*_FILTERS_EVERY_STORY)
    with_record = _render(_tree(tmp_path / "with"), trail=trail)
    without = _render(_tree(tmp_path / "without", record=False))
    assert _section(with_record, _OTHER) != _section(without, _OTHER)


def _record_variants() -> dict[str, object]:
    record = json.loads(_record(_PARENT, _CLAIMS))
    return {
        "not-json": "{not json",
        "a-json-array": [record],
        "another-parent": {**record, "parent": "61-9-sample-story"},
        "no-children": {**record, "children": []},
        "children-not-a-list": {**record, "children": _FIRST},
        "no-claims": {key: value for key, value in record.items() if key != "claims"},
        "claims-not-a-map": {**record, "claims": [["AC-1"]]},
        "no-claim-for-the-child": {**record, "claims": {_SECOND: _CLAIMS[_SECOND]}},
        "an-empty-claim": {**record, "claims": {**_CLAIMS, _FIRST: []}},
        # Digits alone, so a string read as the list of its characters would be ids.
        "a-claim-not-a-list": {**record, "claims": {**_CLAIMS, _FIRST: "13"}},
        "a-claim-not-an-id": {**record, "claims": {**_CLAIMS, _FIRST: ["AC-1", "AC 3"]}},
        "a-claim-with-a-line-break": {**record, "claims": {**_CLAIMS, _FIRST: ["AC-1", "AC-3\n"]}},
    }


@pytest.mark.parametrize("variant", sorted(_record_variants()))
def test_a_child_whose_record_gives_no_claims_renders_as_today(tmp_path, variant):
    paths = _tree(tmp_path / "bad", record=False)
    value = _record_variants()[variant]
    text = value if isinstance(value, str) else json.dumps(value)
    (paths["status"] / _RECORD).write_text(text, encoding="utf-8")
    without = _render(_tree(tmp_path / "none", record=False))
    assert _section(_render(paths), _FIRST) == _section(without, _FIRST)


def test_a_record_under_another_keys_file_name_is_not_read(tmp_path):
    """A record is read as the split of the key its file name gives, as the
    roll-up reads it: one moved to another key's name is not that split."""
    paths = _tree(tmp_path / "moved")
    (paths["status"] / _RECORD).rename(paths["status"] / ".split-61-9-sample-story.json")
    without = _render(_tree(tmp_path / "none", record=False))
    assert _section(_render(paths), _FIRST) == _section(without, _FIRST)


def test_a_child_two_records_name_renders_as_today(tmp_path):
    """Two records naming one child give it two claim maps; neither is read
    for it, and its sibling, named once, still is."""
    paths = _tree(tmp_path / "two")
    _put_record(paths, {_FIRST: ["AC-1"]}, parent="61-9-sample-story")
    trail = _render(paths)
    without = _render(_tree(tmp_path / "none", record=False))
    assert _section(trail, _FIRST) == _section(without, _FIRST)
    assert _child_failures(trail, _SECOND, ["AC-2", "AC-4", "AC-5"], 2) == []


def _named_twice(tmp_path: Path) -> dict[str, Path]:
    """A tree whose one record lists the first child twice among its children."""
    paths = _tree(tmp_path, record=False)
    record = json.loads(_record(_PARENT, _CLAIMS))
    record["children"] = [_FIRST, _FIRST, _SECOND]
    (paths["status"] / _RECORD).write_text(json.dumps(record), encoding="utf-8")
    return paths


def test_a_child_one_record_names_twice_is_named_once(tmp_path):
    """The record `gate_eval._split_record` reads as well-formed, so it is one
    record naming the child, not two: the child keeps its claimed rows."""
    trail = _render(_named_twice(tmp_path))
    assert _child_failures(trail, _FIRST, ["AC-1", "AC-3"], 3) == []
    assert _child_failures(trail, _SECOND, ["AC-2", "AC-4", "AC-5"], 2) == []


def test_the_named_once_predicate_rejects_a_trail_that_counts_each_naming(tmp_path):
    trail = _render(_named_twice(tmp_path), trail=_mutant(*_EACH_NAMING))
    assert _child_failures(trail, _FIRST, ["AC-1", "AC-3"], 3) != []


def test_no_sprint_status_renders_as_today(tmp_path):
    """The records are read beside the sprint-status.yaml the trail locates;
    with none located, none is read."""
    paths = _tree(tmp_path / "bare", sprint_status=False)
    assert (paths["impl"] / _RECORD).is_file()
    without = _render(_tree(tmp_path / "none", record=False, sprint_status=False))
    assert _render(paths) == without


def test_the_as_today_predicate_rejects_a_trail_that_reads_the_claims(tmp_path):
    """Twin: the live trail, given a well-formed record, does not render the
    child as it did, so the byte-identity checks above can fail."""
    without = _render(_tree(tmp_path / "none", record=False))
    assert _section(_render(_tree(tmp_path / "with")), _FIRST) != _section(without, _FIRST)


# --------------------------------------------------------------------------
# finalize.md says which form the trail takes, and why
# --------------------------------------------------------------------------

_LEAD = "- **It renders verdicts, it never forms one.**"
_CLAUSES = (
    "A decomposed child's section traces only the criteria its split record "
    "(`.split-<parent key>.json` beside `sprint-status.yaml`) gives it,",
    "and a `Claimed criteria:` line names them and counts the other listed criteria it leaves out,",
    "rather than marking those in its table, since a mark would let the gate verdict column "
    "every story's table carries hold a cell no gate decided;",
    "a story named by no well-formed split record, or by more than one, renders as before,",
    "and a child none of whose listed criteria matches a claimed id shows none of them, its line saying so.",
)
_SENTENCE = " ".join(_CLAUSES)


def _gate_trail_section(text: str) -> str:
    match = re.search(r"^## Gate trail\s*$(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    assert match, "finalize.md has no `## Gate trail` section"
    return match.group(1)


def _finalize_failures(text: str) -> list[str]:
    """What the Gate trail section lacks: each clause of the sentence, on the
    line of the property it applies, that the trail renders verdicts and
    never forms one."""
    home = [line for line in _gate_trail_section(text).splitlines() if line.startswith(_LEAD)]
    if len(home) != 1:
        return ["no line states that the trail never forms a verdict"]
    return [clause for clause in _CLAUSES if clause not in home[0]]


def test_finalize_says_a_child_shows_its_claimed_criteria_and_why():
    assert _finalize_failures(_FINALIZE.read_text(encoding="utf-8")) == []


def test_the_finalize_predicate_rejects_the_pre_edit_section():
    text = _FINALIZE.read_text(encoding="utf-8")
    pre_edit = text.replace(" " + _SENTENCE, "")
    assert pre_edit != text
    assert _finalize_failures(pre_edit) == list(_CLAUSES)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        pytest.param("traces only the criteria", "traces every criterion", id="every-criterion"),
        pytest.param("its split record (`.split-<parent key>.json` beside `sprint-status.yaml`)",
                     "its checklist's `claimed` flag", id="a-checklist-flag"),
        pytest.param("rather than marking those in its table", "and marks those in its table", id="marked"),
        pytest.param("since a mark would let", "since a line would let", id="another-reason"),
        pytest.param(", or by more than one,", "", id="two-records-dropped"),
        pytest.param("shows none of them", "keeps every row", id="every-row-kept"),
        pytest.param(", its line saying so", "", id="no-line-for-no-match"),
    ],
)
def test_the_finalize_predicate_rejects_a_one_clause_mutant(old, new):
    text = _FINALIZE.read_text(encoding="utf-8")
    assert text.count(old) == 1, old
    assert _finalize_failures(text.replace(old, new)) != []


def test_the_finalize_predicate_rejects_the_sentence_on_another_line():
    """Twin: the sentence moved to the section's opening paragraph no longer
    reads as the verdict property it applies."""
    text = _FINALIZE.read_text(encoding="utf-8")
    opening = "acceptance criterion → planned test → result → gate verdict → commit."
    assert text.count(opening) == 1
    moved = text.replace(" " + _SENTENCE, "").replace(opening, opening + " " + _SENTENCE)
    assert _SENTENCE in moved
    assert _finalize_failures(moved) == list(_CLAUSES)


def test_the_line_finalize_names_is_the_line_the_script_writes(tmp_path):
    """The label finalize.md gives is the one each child's section carries,
    so the prose and the script cannot drift apart alone."""
    section = _gate_trail_section(_FINALIZE.read_text(encoding="utf-8"))
    label = re.search(r"a `([^`]+)` line names them", section)
    assert label and label.group(1) == "Claimed criteria:"
    body = _section(_render(_tree(tmp_path)), _FIRST)
    labelled = [line for line in body.splitlines() if line.startswith(f"- {label.group(1)} ")]
    assert labelled == _claimed_lines(body)
    assert len(labelled) == 1
