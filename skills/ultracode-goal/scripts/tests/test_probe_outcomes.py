#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""The outcome a probe record states, read as the rules the launch writes need it.

The segment launch writes an allow rule for the kernel start form in the form
the allow-rule probe recorded as matching: the recorded start path, written as
`shlex.quote` writes it, then `-I -S -B`. The probe's record,
`fixtures/probes/allowlist-absolute-path-rule.json`, made in a real session,
must therefore read `matches-without-prompt` for both its cells, the bare path
and the single-quoted path that holds a space, in default and in acceptEdits
mode: in the outcome table and in each cell's own row alike.

- `test_allowlist_rule_matches_without_prompt`: the real record reads so. Its
  case whose id starts with `seeded` reads a copy of the record, written to a
  temporary folder at test time, whose quoted cell in acceptEdits mode reads
  `prompts`, and the same check reports that cell. The record itself is never
  changed.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

_PROBES = Path(__file__).resolve().parent / "fixtures" / "probes"
_RECORD = _PROBES / "allowlist-absolute-path-rule.json"

_MODES = ("default", "acceptEdits")
_CELLS = ("bare", "quoted")
_MATCHES = "matches-without-prompt"


def _outcome_problems(record: dict) -> list[str]:
    """Each mode and cell whose outcome is not `matches-without-prompt`, in the table or in the cell's row."""
    problems = []
    table = record.get("outcome")
    rows = record.get("cells")
    for mode in _MODES:
        for cell in _CELLS:
            stated = (table.get(mode) or {}).get(cell) if isinstance(table, dict) else None
            if stated != _MATCHES:
                problems.append(f"the outcome table reads {stated!r} for {mode} {cell}")
            found = [row for row in rows or () if isinstance(row, dict) and (row.get("mode"), row.get("cell")) == (mode, cell)]
            if len(found) != 1:
                problems.append(f"{len(found)} rows for {mode} {cell}, not one")
            elif found[0].get("outcome") != _MATCHES:
                problems.append(f"the row for {mode} {cell} reads {found[0].get('outcome')!r}")
    return problems


@pytest.mark.parametrize("case", ["the-probe-record", "seeded-quoted-cell-prompting-in-accept-edits-mode"])
def test_allowlist_rule_matches_without_prompt(case, tmp_path):
    record = json.loads(_RECORD.read_text(encoding="utf-8"))
    if case == "the-probe-record":
        assert _outcome_problems(record) == []
        return
    record["outcome"]["acceptEdits"]["quoted"] = "prompts"
    for row in record["cells"]:
        if (row["mode"], row["cell"]) == ("acceptEdits", "quoted"):
            row["outcome"] = "prompts"
    copy = tmp_path / _RECORD.name
    copy.write_text(json.dumps(record, indent=2), encoding="utf-8")
    problems = _outcome_problems(json.loads(copy.read_text(encoding="utf-8")))
    assert problems == [
        "the outcome table reads 'prompts' for acceptEdits quoted",
        "the row for acceptEdits quoted reads 'prompts'",
    ]
