#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""Synthesize the per-story evidence trail a finished Epic leaves behind.

Writes `gate-trail.md` into the run folder (a peer of `run-report.md` and
`.decision-log.md`) so a reader can audit a green Epic without re-running it.
Each in-scope story gets a section whose table traces five columns:

    acceptance criterion -> planned test -> result -> gate verdict -> commit

PURE SYNTHESIS. Every cell is read out of an artifact the run already wrote;
this script forms no judgment of its own and produces no verdict:

    | column                | production source        | light source            |
    | acceptance criterion  | acceptance checklist     | trace report coverage   |
    | planned test          | acceptance checklist     | trace report coverage   |
    | result                | acceptance checklist     | trace report coverage   |
    | gate verdict          | `escalate` while its escalation is open, else   |
    |                       | the recorded verdict, else gate_status mapped   |
    |                       | through gate_eval.GATE_VERDICT                  |
    | commit                | git log over the story's baseline range         |

The verdict cell is `gate_eval.GATE_VERDICT[gate_status]` and nothing else. An
unrecognized gate_status is rendered verbatim rather than re-classified, and the
production AND is NEVER re-applied here: it already ran when the gate decided,
and re-running it at finalize would be a second, later judgment. When the run
recorded its own verdict for a story (a JSON object carrying a `verdict` key,
fenced or inline in backticks, under that story's heading in `.decision-log.md`,
which `references/gate.md` has the run write before each gate cycle as
`### Story <story_id>: gate`), that recorded verdict wins over the mapped one,
because it is what the run actually acted on - including any downgrade the gate
applied at decision time.

A story whose escalation is still open renders `escalate`, whatever verdict the
log or the gate artifact holds. The `escalate` route stops AFTER logging the
verdict it escalated from: a FAIL only operator evidence can change, or a
finding the story's own criterion prescribes, leaves `gate_eval.py`'s `reloop`
as the only verdict JSON in the log, and FAIL maps to `reloop` too, so without
this the trail showed a story waiting on the operator as one owing a code fix.
Open is read exactly as a resume reads it (`preflight_check._escalation_of`): the
typed sidecar `escalation-<story>.json` is on disk, its id is not closed, and
its kind is not a handoff. A story whose sprint-status row reads `done`
advanced, so a sidecar beside it is not where it stopped: one an older run left
beside a story that later advanced is residue, and is not rendered. The one
kind the advance route itself writes, `evidence-commit-rejected`, owes a commit
and not a verdict: the story keeps the verdict it advanced on, and its
verdict-source line names the open escalation.

The recorded verdict is honoured ONLY for a story whose own gate artifact
resolved. A verdict with no artifact behind it - recorded by an earlier
invocation whose artifacts are gone, or one this invocation cannot resolve -
would render `advance` beside `Gate artifact: n/a` while `gate_eval.py` itself
would refuse the same story with NOT_EVALUATED -> escalate. The trail must not
disagree with the gate in the gate's own column, so such a story renders `n/a`
and its verdict-source line says why. The decision log still holds the verdict;
what this report declines to do is present it as gated evidence. An open
escalation is not bound by this rule: with no artifact the gate returns
`escalate` too, so the story renders `escalate` and its verdict-source line
says that no gate artifact resolved.

FAIL-SOFT. Every source is optional. A missing, short or unparseable file
renders `n/a` in its cell and the synthesis continues. This is the opposite of
`gate_eval.py`, which fails closed, and the asymmetry is deliberate: the gate has
authority and must not advance on evidence it could not read, while this report
has none - failing closed here would turn a reporting bug into a blocked run.

A source that was read can render `n/a` too: an empty cell, or a column its
table does not carry. One such case gets a line of its own. When a production
story's criteria come from a checklist table that carries no test column under
a header this script reads, every planned-test cell reads `n/a`, so the
story's section says so on one `- Planned tests:` line naming
`CHECKLIST_TEST_HEADER`, the header `references/define-done.md` has ATDD
write. A column it reads with empty cells, and criteria taken from the trace
report, add no such line. A checklist that gives no criteria, because it lists
them or keys its table only by a bare `ID`, `Criterion` or `Criteria` with no
test column (a table `criterion_rows` skips), leaves them to the trace report,
so it adds none either.

TEA's own trace template maps each criterion under a heading of its own
(`#### <id>: <text> (<priority>)`) with a `- **Coverage:**` entry and a
`- **Tests:**` list. Where a trace report gives no criterion table, those
headings are the criteria: the tests are the first line of each item of that
list, and the coverage reads as a coverage column's does. A heading with no
coverage entry under it is none. When a trace report was read and gives no
criterion either way, the section says so on one `- Criteria:` line, so its
`n/a` row is not taken for a story with no trace.

A matrix may close with a total row. A row whose criterion cell reads `total`
or `totals`, its emphasis marks aside, is no criterion, from either source.

A table's test column is found by its header's name, never by its position,
the most preferred of the names `_TEST_HEADER_PREFERENCE` holds. A header that
is not itself one of them reads as its name before a parenthesized suffix set
apart from it by a blank, so ``Tests (`path:line`)`` reads as `tests`; one
whose name before the suffix is none of them gives no test column, and a
parenthesis that ends a word (`planned test(s)`) is part of the name.

A decomposed child's section keeps only the rows of the criteria it claims, as
the split record `.split-<parent key>.json` beside sprint-status.yaml gives
them (`story_sizing.py --record` writes it, the machine record of the row
`references/execute.md` makes the authority on which criteria a story owes),
since its checklist lists the parent's whole AC list. A row is kept when its
criterion cell, from either source, opens with a claimed id, compared whole:
`AC-<n>`, `AC<n>`, `AC <n>`, `AC #<n>` and a bare `<n>` are one id, `REQ-<n>`
another, and each number compares as an integer, so leading zeros change no
id. A cell id that extends a claimed id by dotted components (`AC-<n>.<m>`
under `AC-<n>`) is a criterion of that claim, unless the record claims the
cell id itself, or a longer id it extends, for some child. A `- Claimed
criteria:` line names the ids, the record and how many other listed criteria
were left out, each counted once however many rows trace it (a row with no id
counts as one). When no row ties to a claimed id (claims spelled `REQ-<n>`
against `AC-<n>` cells, or a table whose criterion column holds text), no row
is shown: the section renders its one `n/a` row and the line says that none of
the listed criteria matched the claimed ids, so no criterion the story may not
own reads as gated by its verdict. A story no well-formed record names, or
more than one, renders as before.

That covers the SOURCES, not the invocation. The story list is an argument, not
an artifact to be read: with no ids this script would write a well-formed
document carrying no sections at all, an evidence trail that traces nothing and
that the stage then names in the run report as delivered evidence. So the ids
are refused up front - exit 2, nothing written - which is the invocation-error
lane `--run-dir` and `--profile` already occupy, and costs a re-issued command
rather than a run.

A run folder can already hold the trail an earlier invocation wrote. Once the
new trail is built and written to a temporary file in the run folder, the
script takes an exclusive lock on `.gate-trail.md.lock` in that folder
(`record_io.held_lock`, a `fcntl.flock` it holds until the new trail is in
place, or until its process dies), moves the trail there to `gate-trail-<n>.md`
in the same folder, `<n>` one past the highest number such a file there
carries, from 1, and then renames the temporary file to `gate-trail.md`; it
prints only the path it wrote. Two invocations at once on one run folder take
turns under the lock, and each move is one rename to a name no file holds, so
no trail is lost, kept twice or written over, and an invocation killed at any
step leaves every trail under one name: its lock goes with its process, and
only its temporary file may stay. Where something that is no trail stands at
`gate-trail.md` (a folder, a dangling link), the write fails. The lock file's
name starts with a dot, so no reader takes it for a trail, and it stays
behind. The new trail takes the mode the umask gives a new file (`0o666` less
the umask), not the owner-only mode of the temporary file. An invocation
refused before that moves nothing and writes nothing. One that cannot write
the new trail, take the lock, move the earlier one or put the new one in
place, a trail text UTF-8 cannot encode among them, leaves the earlier trail
where it was, removes its temporary file, prints one line on stderr and exits
1; an invocation stopped by any other error or an interrupt removes its
temporary file too. The temporary file takes a name no other invocation holds
(`tempfile.mkstemp` in the run folder), so a leftover one, from an invocation
killed before it could remove it, neither blocks a later invocation nor is
read by it.

Gate-artifact resolution is imported from `gate_eval.py` rather than
re-implemented, so the trail always describes the same file that decided.

    <start path> -I -S -B <skill-root>/scripts/gate_trail.py --run-dir DIR \
        --impl-artifacts DIR --trace-output DIR --profile light \
        --story 61-1 --story 61-2
"""

from __future__ import annotations

import sys

# On native Windows the script refuses before anything else runs. Its own
# folder goes first on sys.path, from __file__ alone (left where it is when it
# is first already), so that `lib` is the kernel's own package wherever the
# script is started or loaded from.
if sys.path[:1] != [__file__.rpartition("\\" if __file__.rfind("\\") > __file__.rfind("/") else "/")[0]]:
    sys.path.insert(0, __file__.rpartition("\\" if __file__.rfind("\\") > __file__.rfind("/") else "/")[0])
from lib import native_windows

native_windows.refuse(1)

# Then it refuses on a Python outside the tested range and, on a repository
# a launch pinned, any start but the kernel start form (lib/start_check.py).
from lib import start_check

start_check.version(1, __file__)
start_check.self_check(1, __file__)

import argparse
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gate_eval  # noqa: E402  (sibling script, path set above)
from lib import record_io  # noqa: E402  (the scripts folder, set above)
from lib.git_call import git_call  # noqa: E402  (the scripts folder, set above)

OUTPUT_NAME = "gate-trail.md"
# The lock two invocations on one run folder take turns under, beside the trail. Its name starts with a dot, so no
# reader takes it for a trail, and it stays behind.
_LOCK_NAME = f".{OUTPUT_NAME}.lock"
# The name an earlier invocation's trail is moved to, beside the new one: `gate-trail-<n>.md`.
_KEPT_TRAIL = re.compile(r"gate-trail-(\d+)\.md")

# The five columns this trail exists to trace. Every rendered row carries all
# five: drop one and the trail stops being an audit trail.
COLUMNS = (
    "Acceptance criterion",
    "Planned test",
    "Result",
    "Gate verdict",
    "Commit",
)

# Rendered in a cell whose source artifact is absent or unreadable, and in one a read source leaves empty or
# whose table has no such column.
NA = "n/a"

# The un-suffixed artifact names `references/gate.md` documents for a directory
# holding a single story's artifacts. They carry no story id, so they can only be
# matched by name.
# The stems that carry NO story id, derived from the gate's own artifact-prefix
# table rather than restated. A hand-maintained copy drifted the moment that
# table learned a new prefix: `traceability-matrix` (TEA's own default trace
# report filename) was added there and not here, so TEA's real isolated
# single-story directory stopped counting as isolated on THIS side only -
# `gate_eval` read its `gate-decision.json` as PASS while the trail rendered
# `n/a` for the same file. Deriving it means the two readers cannot disagree
# about what "generically named" means, which is the property the trail's own
# `gate_status_for` docstring asks for.
GENERIC_ARTIFACT_STEMS = frozenset("-".join(prefix) for prefix in gate_eval._ARTIFACT_PREFIXES)

# Column headers are matched by NAME, never by position: the house trace table
# carries an extra split column that a future trace author may drop, and a
# positional parser would then read the wrong column as the planned test.
_AC_HEADERS = {"ac", "acs", "ac #", "id", "criterion", "criteria", "acceptance criterion", "criterion id"}
# Ordered by preference, because a TEA trace matrix can carry several matching
# columns (`Test ID` beside `Test (node)`, `Result` beside `Coverage`): the house
# names first, then TEA's node and file columns, and a bare test id last.
# `planned test(s)` is define-done's own wording for what the checklist maps
# each criterion to, so a checklist that took it as its header is read too.
_TEST_HEADER_PREFERENCE = (
    "verification",
    "planned test",
    "planned tests",
    "planned test(s)",
    "named verification",
    "test",
    "tests",
    "test (node)",
    "test file:line",
    "test file",
    "test id",
)
_RESULT_HEADER_PREFERENCE = ("result", "status", "outcome", "coverage", "coverage status")
# The test-column header `references/define-done.md` has ATDD write in the
# checklist's acceptance-criteria table, named by the note a story's section
# carries when its checklist's criteria table has no test column listed above.
CHECKLIST_TEST_HEADER = "Planned test"
# Bare criterion headers that also key tables that are not acceptance criteria:
# TEA's gate-threshold tables read `| Criterion | Threshold | Actual | Status |`.
# Keyed only by one of these, a table counts only when it names a planned test.
_AMBIGUOUS_AC_HEADERS = frozenset({"id", "criterion", "criteria"})
# Keys that may make a trace report's tested table win over its first one. A
# bare `ID` keys case lists (`| ID | Test | Status |`) and an `ACs` column is a
# cross-reference in a file inventory (`| # | File | Tests | Level | ACs |`):
# either would render test ids or file numbers as criteria.
_OVERRIDE_AC_HEADERS = frozenset(_AC_HEADERS - {"id", "acs"})
# The id a criterion cell opens with, after any Markdown emphasis or code mark:
# an acceptance criterion's number, bare or after `AC` (`AC-<n>`, `AC<n>`,
# `AC <n>`, `AC #<n>`), or another `<word>-<n>` id as `story_sizing.py` accepts
# one (`REQ-<n>`). It ends where its token ends: `AC-<n>0` and `AC-<n>.2` are
# other ids, and `AC-<n>-2`, `AC-<n>a` and `AC-<n>.2a` are none. Every repeat
# is possessive or atomic, since no character one takes can begin what follows
# it: backtracking ones split a cell of `AC`, a long run of blanks and no number
# among the three blank repeats every way there is, in time cubic in the run.
_CELL_ID = re.compile(
    r"[*_`\s]*+(?:ac[ \t]*+-?[ \t]*+#?[ \t]*+|(?P<word>[a-z][a-z0-9_]*+)-)?"
    r"(?P<number>\d++(?:\.\d++)*+)(?![a-z0-9]|[._-]\d)",
    re.IGNORECASE,
)

# A heading whose first word is `Story`, with the id after it and the rest of the
# line. Which of these name a story is `_story_heading_id`'s call: most are prose
# (`### Story SCOPE: one step moved`), and a prose heading must not end a story's
# entries.
_STORY_HEADING = re.compile(
    r"^(#{2,4})[ \t]+story[ \t]+([\w.\-]*\w)(.*)$", re.IGNORECASE | re.MULTILINE
)
# The rest of the line in the heading `references/gate.md` ("Run the gate") has
# the run write before each gate cycle: `### Story <story_id>: gate`.
_GATE_HEADING_TAIL = re.compile(r":[ \t]*gate\s*", re.IGNORECASE)
# The same tail as a later cycle's heading may carry it: `gate`, `re-gate` or
# `regate` alone, or followed by a cycle number (`2`, `#2` or `cycle 2`, after
# a blank, a comma, a semicolon, a colon or a dash: `: gate - cycle 2`), which a
# note in parentheses may follow (`: gate 2 (after the fix)`), or by a note in
# parentheses that says `cycle` or `re-gate`, or holds only a number
# (`: gate (cycle 2)`, `: gate (2)`). Anything else after `gate` is no cycle:
# `: gate-gap`, `: gate notes`, and a note that names no cycle, such as
# `: gate (skipped)` or `: gate (evidence commit)`. Read as a cycle with no
# verdict object under it, such a note would drop a recorded `reloop` or
# `defer` and show the gate file's mapped `advance`. No blank run stands beside
# another (the separator, or one blank, comes between them), so a long run of
# blanks is read once, not split every way it can be.
_GATE_CYCLE_TAIL = re.compile(
    r":[ \t]*(?:re-?)?gate"
    r"(?:"
    r"(?:[ \t]*[,;:\-\u2013\u2014]|[ \t])[ \t]*(?:cycle[ \t]*)?#?\d+(?:[ \t]*\([^()\r\n]*\))?"
    r"|[ \t]*\((?:(?=[^()\r\n]*\b(?:cycles?|re-?gate)\b)[^()\r\n]*|[ \t]*#?\d+[ \t]*)\)"
    r")?\s*",
    re.IGNORECASE,
)
_JSON_FENCE = re.compile(r"```(?:json)?\s*\n(\{.*?\})\s*\n```", re.DOTALL)
# A JSON object as a single-backtick code span, the way some runs log
# `gate_eval.py`'s result inside a sentence. `[^`]` keeps it inside one span.
_INLINE_JSON = re.compile(r"(?<!`)`(\{[^`]*\})`(?!`)")
# The per-story gate file a `gate_eval.py` result says it read, in its `reasons`
# (`gate read from gate-decision-<story>.json`). That wording is not a contract
# (docs/_internal/STABILITY.md), so it is used only to refuse a verdict object
# that names another story's file, never to accept one.
_GATE_READ_FROM = re.compile(
    r"gate\s+read\s+from\s+(?:gate-decision|e2e-trace-summary)-([\w.\-]+?)\.json"
)

# The one escalation kind the gate's advance route writes (references/gate.md,
# "Commit the gate's evidence before the next story starts"), which the `defer`
# route takes too: the story keeps the verdict it advanced on (`advance`, or
# `defer`), and only the evidence commit is owed.
EVIDENCE_COMMIT_REJECTED = "evidence-commit-rejected"


# --------------------------------------------------------------------------
# fail-soft reads
# --------------------------------------------------------------------------


def read_text(path: Path | None) -> str | None:
    """Return a file's text, or None when it is absent or unreadable.

    The fail-soft boundary for every source this script reads. Removing it turns
    a missing artifact into a raised error instead of an `n/a` cell.
    """
    if path is None:
        return None
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def read_json(path: Path | None) -> dict | None:
    """Return a JSON object from a file, or None when absent or unparseable."""
    text = read_text(path)
    if text is None:
        return None
    try:
        loaded = json.loads(text)
    except (ValueError, TypeError):
        return None
    return loaded if isinstance(loaded, dict) else None


# --------------------------------------------------------------------------
# markdown table parsing (by header name)
# --------------------------------------------------------------------------


def _cells(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [c.strip() for c in stripped.split("|")]


def _is_separator(line: str) -> bool:
    return bool(re.fullmatch(r"\|?[\s:|-]*-[\s:|-]*\|?", line.strip())) and "-" in line


def _normalize_header(cell: str) -> str:
    return cell.strip().strip("*`_").strip().lower()


def _tables(text: str) -> list[tuple[list[str], list[list[str]]]]:
    """Every pipe table in the text as (headers, rows)."""
    out: list[tuple[list[str], list[list[str]]]] = []
    lines = text.splitlines()
    index = 0
    while index < len(lines) - 1:
        line = lines[index]
        if line.strip().startswith("|") and _is_separator(lines[index + 1]):
            headers = [_normalize_header(c) for c in _cells(line)]
            rows: list[list[str]] = []
            cursor = index + 2
            while cursor < len(lines) and lines[cursor].strip().startswith("|"):
                rows.append(_cells(lines[cursor]))
                cursor += 1
            out.append((headers, rows))
            index = cursor
            continue
        index += 1
    return out


_TOTALS = frozenset({"total", "totals"})

# One criterion of TEA's trace template: a level-4 heading, and under it the two
# entries that say what covers it, each with its colon inside the emphasis marks
# or after them. The template's own samples open with `Example:`.
_CRITERION_LEVEL, _SAMPLE = "#### ", "example:"
_CRITERION_ENTRY = re.compile(r"[-*+][ \t]+\*\*(?P<name>coverage|tests)(?::\*\*|\*\*:)(?P<value>.*)", re.IGNORECASE)
_TEST_ITEM = re.compile(r"(?P<indent>[ \t]+)[-*+][ \t](?P<item>.*)")


def _criterion_headings(text: str | None) -> list[tuple[str, str, str]]:
    """(criterion, planned tests, result) of each heading that holds a `Coverage` entry, in TEA's trace template.

    A test is the first line of an item of the `Tests` list: the deeper items under it (the steps of the case) are not
    read, and neither is any other list of the heading, such as its gaps.
    """
    out: list[tuple[str, str, str]] = []
    criterion, coverage, tests, depth, in_tests, fenced = "", "", [], None, False, False

    def close() -> None:
        if criterion and coverage:
            out.append((criterion, "; ".join(tests) or NA, f"coverage: {coverage}"))

    for line in [*(text or "").splitlines(), "# "]:
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        if fenced:
            continue
        if line.startswith("#"):
            close()
            heading = line.removeprefix(_CRITERION_LEVEL).strip() if line.startswith(_CRITERION_LEVEL) else ""
            criterion = "" if heading.lower().startswith(_SAMPLE) else heading
            coverage, tests, in_tests = "", [], False
            continue
        entry = _CRITERION_ENTRY.fullmatch(line)
        if entry:
            in_tests, depth = entry.group("name").lower() == "tests", None
            value = entry.group("value").strip()
            if not in_tests:
                coverage = value
            elif value:
                tests.append(value)
            continue
        item = _TEST_ITEM.fullmatch(line)
        if item and in_tests:
            depth = len(item.group("indent")) if depth is None else depth
            if len(item.group("indent")) <= depth and item.group("item").strip():
                tests.append(item.group("item").strip())
        elif line.strip() and not line[0].isspace():
            in_tests = False
    return out


def _column(headers: list[str], preference: tuple[str, ...]) -> int | None:
    """The index of the most preferred header present, by name, never by position."""
    for name in preference:
        if name in headers:
            return headers.index(name)
    return None


# A header's name and a parenthesized suffix set apart from it by a blank: ``tests (`path:line`)``. A
# parenthesis that ends a word (`planned test(s)`) is part of the name.
_HEADER_SUFFIX = re.compile(r"(?P<name>.*?\S)\s+\([^()]*\)")


def _header_name(header: str) -> str:
    """The name a normalized header reads as for the test column: itself when `_TEST_HEADER_PREFERENCE` names it,
    else its name before a parenthesized suffix, else itself."""
    if header in _TEST_HEADER_PREFERENCE:
        return header
    suffixed = _HEADER_SUFFIX.fullmatch(header)
    return _normalize_header(suffixed.group("name")) if suffixed else header


def _test_column(headers: list[str]) -> int | None:
    """The test column: the most preferred header name present, each header read by `_header_name`."""
    return _column([_header_name(header) for header in headers], _TEST_HEADER_PREFERENCE)


def _result_column(headers: list[str]) -> int | None:
    """The result column: an exact result name, else a pass count, else coverage.

    A TEA matrix may name its pass count only as `Pytest items (passed)` or
    `Cases (passed)`; that is a result, while `Coverage` is not, so a header
    carrying "passed" is preferred before the coverage names.
    """
    exact = _column(headers, _RESULT_HEADER_PREFERENCE[:3])
    if exact is not None:
        return exact
    passed = next((i for i, h in enumerate(headers) if "passed" in h), None)
    if passed is not None:
        return passed
    return _column(headers, _RESULT_HEADER_PREFERENCE[3:])


def criterion_rows(text: str | None, *, prefer_tested: bool = False) -> list[tuple[str, str, str]]:
    """Extract (criterion, planned test, result) triples from a markdown table.

    By default the first criterion-keyed table wins: an acceptance checklist's
    first such table is its AC table, and a later one is an inventory or a
    case list whose first column is not an acceptance criterion. A trace
    report is different (`prefer_tested`): TEA puts an AC-to-design summary
    with no test column ahead of its matrix, so there the first criterion-keyed
    table that also names a planned test wins, and the first criterion-keyed
    table only when none does. A table keyed by a bare `ID`, or only by an
    `ACs` cross-reference column, never wins that way: a case list keyed
    `| ID | Test | Status |` would render its test ids as criteria with a PASS
    beside each, and a file inventory would render file numbers.

    In either mode, a table keyed only by a bare `Criterion`, `Criteria` or
    `ID` header counts only when it names a planned test, so TEA's
    gate-threshold tables never render as acceptance criteria. Columns are
    located by header name; any column the table does not carry renders `n/a`.
    """
    return _criterion_table(text, prefer_tested=prefer_tested)[0]


def _criterion_table(
    text: str | None, *, prefer_tested: bool = False
) -> tuple[list[tuple[str, str, str]], bool]:
    """`criterion_rows`' triples, and whether the table they came from carries a
    test column under a header `_TEST_HEADER_PREFERENCE` holds.

    The flag is what tells an absent test column from an empty one: either way
    a planned-test cell reads `n/a`, but only an absent column means the table
    was written under a header this trail does not read. It is False when no
    table yielded rows. `criterion_rows` keeps returning the triples alone.
    """
    if not text:
        return [], False
    first: list[tuple[str, str, str]] = []
    first_tested = False
    skipped_ambiguous = False
    for headers, rows in _tables(text):
        ac_cols = [i for i, h in enumerate(headers) if h in _AC_HEADERS]
        if not ac_cols:
            continue
        # The criterion text comes from the first criterion-like column, but the
        # table's KEYS are all of them: TEA 1.27.2's own checklist AC table reads
        # `| ID | ID source | Acceptance criterion |`, so judging it by `ID`
        # alone skipped the one table that names the acceptance criteria.
        ac_at = ac_cols[0]
        keys = {headers[i] for i in ac_cols}
        test_at = _test_column(headers)
        result_at = _result_column(headers)
        # Coverage is not a pass: where it is the only result-like column, its
        # cells are labelled so `FULL` cannot read as a passing result.
        coverage_only = result_at is not None and headers[result_at] in _RESULT_HEADER_PREFERENCE[3:]
        if test_at is None and keys <= _AMBIGUOUS_AC_HEADERS:
            skipped_ambiguous = True
            continue
        if skipped_ambiguous and keys <= {"id"}:
            # A criterion table was already set aside for naming no test, so a
            # later table keyed only by `ID` is a case list, never the criteria:
            # taking it would render test ids with a PASS beside each.
            continue

        def pick(row: list[str], at: int | None) -> str:
            if at is None or at >= len(row):
                return NA
            return row[at].strip() or NA

        extracted: list[tuple[str, str, str]] = []
        for row in rows:
            if ac_at >= len(row):
                continue
            criterion = row[ac_at].strip()
            if not criterion or _normalize_header(criterion) in _TOTALS:
                continue
            result = pick(row, result_at)
            if coverage_only and result != NA:
                result = f"coverage: {result}"
            extracted.append((criterion, pick(row, test_at), result))
        if not extracted:
            continue
        if not prefer_tested:
            return extracted, test_at is not None
        if test_at is not None and keys & _OVERRIDE_AC_HEADERS:
            return extracted, True
        if not first:
            first = extracted
            first_tested = test_at is not None
    return first, first_tested


def _criterion_id(cell: str) -> tuple[str, tuple[str, ...]] | None:
    """The id a criterion cell opens with, as its prefix and numeric parts, or None.

    An `AC` id and a bare number name the same acceptance criterion, so both
    read with no prefix; any other prefix is kept, in lower case, so `REQ-<n>`
    and `<n>` stay two ids. Each numeric part compares as an integer, so
    leading zeros change no id: they are dropped rather than the part
    converted, since a cell has no length bound and Python refuses to convert
    a long enough run of digits. Callers compare the result for equality,
    never with `in`: the `<n>` inside `REQ-<n>` is the confusion
    `story_sizing.py` retires.
    """
    match = _CELL_ID.match(cell or "")
    if match is None:
        return None
    word = (match.group("word") or "").lower()
    return word, tuple(part.lstrip("0") or "0" for part in match.group("number").split("."))


def _claim_of(
    ident: tuple[str, tuple[str, ...]] | None, claimed: set[tuple[str, tuple[str, ...]]], longest: int
) -> tuple[str, tuple[str, ...]] | None:
    """The claimed id a criterion id belongs to, or None.

    That is the id itself when the record claims it, else the longest claimed
    id it extends by dotted components: `AC-<n>.<m>` is a criterion of
    `AC-<n>`, unless the record claims `AC-<n>.<m>` for some child. `longest` is the most
    parts a claimed id has, so a cell with many parts costs no more than a
    short one.
    """
    if ident is None:
        return None
    word, parts = ident
    for end in range(min(len(parts), longest), 0, -1):
        if (word, parts[:end]) in claimed:
            return word, parts[:end]
    return None


def _claimed_rows(
    rows: list[tuple[str, str, str]], claimed_ids: list[str], record_ids: list[str]
) -> tuple[list[tuple[str, str, str]], int | None]:
    """A decomposed child's rows: those of the criteria it claims, and how many
    other listed criteria they leave out.

    `claimed_ids` are the child's ids and `record_ids` every id its split
    record claims for any child. A criterion is counted once however many rows
    trace it, and a row with no id counts as one. When no row ties to a
    claimed id, no row is returned and the count is None, so the line can say
    that none matched: a row the story may not own never stands beside its
    verdict.
    """
    owned = {ident for ident in map(_criterion_id, claimed_ids) if ident is not None}
    claimed = owned | {ident for ident in map(_criterion_id, record_ids) if ident is not None}
    longest = max((len(parts) for _, parts in claimed), default=0)
    ties = [_claim_of(_criterion_id(row[0]), claimed, longest) in owned for row in rows]
    kept = [row for row, tie in zip(rows, ties) if tie]
    if rows and not kept:
        return [], None
    left = [_criterion_id(row[0]) for row, tie in zip(rows, ties) if not tie]
    return kept, len(set(left) - {None}) + left.count(None)


# --------------------------------------------------------------------------
# per-story sources
# --------------------------------------------------------------------------


def numeric_prefix(story: str) -> str:
    """The leading numeric components of a story id (`4-1-some-slug` -> `4-1`)."""
    parts = [p for p in re.split(r"[-._]", (story or "").strip()) if p]
    lead = []
    for part in parts:
        if not part.isdigit():
            break
        lead.append(part)
    return "-".join(lead)


def checklist_path(test_artifacts: Path | None, story: str) -> Path | None:
    """The story's acceptance checklist, which exists in production runs only."""
    if test_artifacts is None:
        return None
    return test_artifacts / f"atdd-checklist-{story}.md"


def _only_generic_artifacts(trace_output: Path) -> bool:
    """True iff every trace / gate candidate here is generically named.

    That is the isolated single-story directory `references/gate.md` tells a run
    to build when its TEA output is not named per story. It is the ONLY place a
    generically-named artifact may be accepted without an id match, because it is
    the only place such a file provably belongs to the story being rendered.
    """
    candidates = list(trace_output.glob("*.md")) + list(trace_output.glob("*.json"))
    return bool(candidates) and all(path.stem in GENERIC_ARTIFACT_STEMS for path in candidates)


def _is_trace_report(report: Path) -> bool:
    """True iff a markdown file declares itself a trace report in its frontmatter.

    The same predicate `gate_eval._resolve_gate_file` applies before honoring a
    file's `gateDecisionFile` hint, so the two readers agree on what a trace
    report *is* rather than only on how a story id is spelled.
    """
    try:
        fm = gate_eval._frontmatter(report.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return False
    return fm.get("workflowType") in ("testarch-trace", "trace")


def _prefix_scope(story: str) -> str | None:
    """The numeric-prefix fallback scope, or None when it collapses to the epic.

    `numeric_prefix` keeps only LEADING numeric components, so it treats two very
    different ids identically. For `4-1-some-slug` it yields `4-1` — the same
    story minus a slug, which is the fallback this scope exists for. For
    `52-7f-never-driven`, whose SECOND component is alphanumeric (the shape every
    split story takes), it yields `52`: the bare EPIC id. That is not a shorter
    spelling of the story, it is a DIFFERENT artifact set — the epic roll-up —
    so a never-driven child story resolved the epic's PASS as its own verdict.

    The fallback is therefore offered only while it still carries an epic AND a
    story component.
    """
    prefix = numeric_prefix(story)
    if not prefix or prefix == story:
        return None
    if len(prefix.split("-")) < 2:
        return None
    return prefix


def _has_own_trace_report(trace_output: Path, story: str) -> bool:
    """True iff the story has its OWN declared trace report in this directory.

    Deliberately stricter than `trace_report_path`, which exists to RENDER a
    story's report and may fall back to any id-matching markdown. Here the answer
    authorizes accepting an artifact that is NOT named for this story, so every
    leniency fails the trail OPEN:

    - matching through `numeric_prefix` let a child story (`52-7f-…`) match the
      EPIC's `trace-52.md`; and
    - falling back to any id-matching `*.md` let a story that wrote only its
      `nfr-assessment-<id>.md` — which `references/gate.md` ORDERS the non-web
      author to write into this same directory — claim a trace report it never
      produced.

    Either one made `belongs()` return True unconditionally, so an undriven story
    rendered a neighbour's, or the epic roll-up's, PASS as its own.
    """
    return any(
        gate_eval._stem_matches_story(report.stem, story) and _is_trace_report(report)
        for report in sorted(trace_output.glob("*.md"))
    )


def trace_report_path(trace_output: Path | None, story: str) -> Path | None:
    """The story's trace report, matched by id components the way the gate does.

    Among the files whose id matches, a DECLARED trace report always wins over a
    merely alphabetical first match. The non-web-stack path in `references/gate.md`
    tells a run to author `nfr-assessment-<id>.md`, `test-review-<id>.md` and
    `trace-<id>.md` into one directory; all three carry the story id, and
    `nfr-assessment-` sorts first. Selecting by sort order therefore returned the
    NFR file as the trace report, which carries no `gateDecisionFile` hint, so no
    gate decision resolved and the whole per-AC table dropped out of the trail.

    A directory whose reports declare no `workflowType` at all keeps the previous
    sorted-first behaviour rather than resolving nothing.

    THE PREFIX FALLBACK IS `_prefix_scope`, NOT `numeric_prefix`, and the
    difference is the whole epic-versus-child distinction. `_has_own_trace_report`
    was fixed to make exactly this swap - raw `numeric_prefix('52-7f-...')` is
    `'52'`, the BARE EPIC id, so a never-driven child story matched the epic's
    roll-up report - but this function kept the raw call and stayed wrong in the
    same way. Measured: every child of epic 52 (`52-0a`, `52-4b-<slug>`,
    `52-7f-never-driven`) resolved `trace-52.md`, and `criterion_rows` then
    rendered the EPIC's per-AC row under the child story's own heading in the
    evidence trail. `_prefix_scope` offers the fallback only while it still
    carries an epic AND a story component, which is the slug-suffix case it
    exists for and not a collapse to the roll-up.
    """
    if trace_output is None or not trace_output.is_dir():
        return None
    scopes = [story]
    prefix = _prefix_scope(story)
    if prefix:
        scopes.append(prefix)
    candidates = [
        report
        for report in sorted(trace_output.glob("*.md"))
        if any(gate_eval._stem_matches_story(report.stem, scope) for scope in scopes)
    ]
    if not candidates:
        return None
    declared = [report for report in candidates if _is_trace_report(report)]
    return (declared or candidates)[0]


def gate_status_for(trace_output: Path | None, story: str) -> tuple[str | None, str | None]:
    """Return (gate_status, source filename) for a story, or (None, None).

    Resolution is delegated to the gate's own resolver so the trail can never
    describe a different file than the one that decided. A gate artifact that is
    absent yields None - the cell renders `n/a` rather than being classified.

    One narrowing on top of that resolver, and it is load-bearing. In a shared
    directory holding many stories' artifacts, the resolver's last-resort
    fallback is an unscoped one: for a story that wrote no artifacts at all it
    can hand back a DIFFERENT story's gate file, which would render an
    unevaluated story with someone else's verdict - silently green. So a
    resolved artifact is only accepted when it is named for this story, or when
    this story has its own trace report in the directory (a single-story
    directory, or a report that hints at the file by name). Anything else is
    read as absent.
    """
    if trace_output is None or not trace_output.is_dir():
        return None, None
    own_trace = _has_own_trace_report(trace_output, story)

    # Try the FULL story id before the numeric prefix, which is the order
    # `gate_eval.py` itself uses. The prefix stays only as a fallback for ids
    # that genuinely resolve that way — a slug suffix on an otherwise complete
    # `<epic>-<story>` id — because `gate_eval.py`, given the same id and
    # directory, reads such a file without difficulty and two readers
    # disagreeing about one file is a defect. `_prefix_scope` is what stops that
    # fallback from collapsing an alphanumeric child id to the bare epic number.
    scopes = [story]
    prefix = _prefix_scope(story)
    if prefix:
        scopes.append(prefix)

    # A generically-named artifact carries no id to match, so it can only be
    # accepted by name - and ONLY in the isolated single-story directory
    # `references/gate.md` sanctions, where every candidate is generic. Keying on
    # the filename alone fails the trail OPEN: a per-story directory usually also
    # holds the always-written `e2e-trace-summary.json`, and an undriven story
    # would then inherit ITS status and render `advance` for work nobody did.
    isolated = _only_generic_artifacts(trace_output)

    def belongs(path: Path, scope: str) -> bool:
        return (
            own_trace
            or (isolated and path.stem in GENERIC_ARTIFACT_STEMS)
            or gate_eval._stem_matches_story(path.stem, scope)
        )

    # TWO PASSES, and the order is load-bearing. A single pass per scope lets the
    # FULL id's summary fallback fire before the numeric prefix's real gate file
    # is ever looked for, so a story with `gate-decision-4-1.json` saying CONCERNS
    # rendered the epic-wide summary's PASS instead. Every scope's authoritative
    # gate file is tried before any scope's fallback summary.
    for scope in scopes:
        # The resolver itself returns None when this story is absent from a
        # per-story-named directory; that is already "absent", so it skips the read.
        gate_file = gate_eval._resolve_gate_file(trace_output, scope)
        if gate_file is not None and belongs(gate_file, scope):
            slim = read_json(gate_file)
            if slim is not None and gate_eval.names_another_story(slim, gate_file, scope):
                return None, None  # the gate reads no decision of this story there, and no summary in its place
            if slim is not None and slim.get("gate_status"):
                return str(slim["gate_status"]).strip(), gate_file.name

    # THE SUMMARY LANE DOES NOT GET `own_trace`, and that is the difference
    # between this reader and the gate's. `_resolve_summary_file` NEVER returns
    # None - with no per-story summary it hands back the generic
    # `e2e-trace-summary.json` unconditionally - and `belongs` was True for any
    # path at all whenever `own_trace` was set. So a story that wrote its own
    # trace report but no gate artifact read the SHARED, run-wide summary as its
    # own verdict. `gate_eval.load_gate` refuses precisely this read; going
    # through `_resolve_summary_file` directly walked around the refusal, and the
    # two readers then disagreed about one file, which this module's own
    # docstring calls a defect. Measured: `gate_eval` said `escalate` for a story
    # while the rendered trail said `advance` for the same story.
    #
    # A generic summary is therefore accepted only where a generic artifact
    # provably belongs to the story being rendered: the isolated single-story
    # directory. Anywhere else it must be named for the scope.
    def summary_belongs(path: Path, scope: str) -> bool:
        return (isolated and path.stem in GENERIC_ARTIFACT_STEMS) or gate_eval._stem_matches_story(
            path.stem, scope
        )

    for scope in scopes:
        summary_file = gate_eval._resolve_summary_file(trace_output, scope)
        if summary_belongs(summary_file, scope):
            summary = read_json(summary_file)
            if summary is not None and summary.get("gate_status"):
                return str(summary["gate_status"]).strip(), summary_file.name
    return None, None


def verdict_for(gate_status: str | None, recorded: str | None) -> str:
    """The verdict cell: recorded if the run wrote one, else the gate's own map.

    Never re-derived and never re-judged - an unrecognized gate_status renders
    verbatim instead of being defaulted into a classification this script would
    then own.
    """
    if recorded:
        return recorded
    if not gate_status:
        return NA
    return gate_eval.GATE_VERDICT.get(gate_status.upper(), gate_status)


def _is_gate_heading(match: re.Match[str]) -> bool:
    """True iff a `_STORY_HEADING` match is the heading `references/gate.md` has
    the run write before each gate cycle, `### Story <story_id>: gate`."""
    level, _, tail = match.groups()
    return level == "###" and bool(_GATE_HEADING_TAIL.fullmatch(tail))


def _is_gate_cycle_heading(match: re.Match[str]) -> bool:
    """True iff a story heading opens a gate cycle: the prescribed heading at
    any level `_STORY_HEADING` reads (`## Story 7-1: gate`), as `re-gate`, or
    with a cycle number or a note that names a cycle after `gate`
    (`### Story 7-1: gate - cycle 2`, `### Story 7-1: gate (cycle 2)`), as
    `_GATE_CYCLE_TAIL` reads it. A note that names no cycle
    (`### Story 7-1: gate (skipped)`) opens none.

    Only the cycle reading takes these shapes. Which headings name a story at
    all is still `_story_heading_id`'s call, where the shape that names any id,
    listed or not, is the prescribed one alone.
    """
    return bool(_GATE_CYCLE_TAIL.fullmatch(match.group(3)))


def _story_heading_id(match: re.Match[str], keys: set[str]) -> str | None:
    """The story id a `_STORY_HEADING` match names, or None for a prose heading.

    Three shapes name a story: an id that starts with a digit, as a numeric
    sprint key does (`7-1`, `52-0a`), the shape this reader has always read; an
    id that is one of `keys`, the keys sprint-status lists, so a letter-prefixed
    key (`ex-0-1-...`) is read too; and the gate-cycle heading
    (`_is_gate_heading`), whatever its id. Any other heading
    (`### Story checks rerun after the fix`) is prose, and ends no story's
    entries.
    """
    ident = match.group(2)
    if ident[0].isdigit() or ident in keys or _is_gate_heading(match):
        return ident
    return None


def _names_another_story(payload: dict, ident: str) -> bool:
    """True iff the object's `reasons` say it read another story's gate file.

    A heading's span can run far past its own entries in a log that heads its
    stories in another shape: measured on a real epic, one story's span held two
    later stories' verdicts and none of its own.
    """
    reasons = payload.get("reasons")
    if not isinstance(reasons, list):
        return False
    for named in _GATE_READ_FROM.findall(" ".join(str(reason) for reason in reasons)):
        if _components(named) and not (
            _heading_matches_story(ident, named) or _heading_matches_story(named, ident)
        ):
            return True
    return False


def _first_verdict(span: str, ident: str) -> str | None:
    """The verdict of the first JSON object in `span` that is story `ident`'s.

    Read fenced or inline, in the order they stand. An object carrying
    `"epic_level": true` is the Epic-level gate's roll-up, which follows the
    last story's entries under no story heading of its own, so it is never a
    story's verdict, and neither is one whose `reasons` name another story's
    gate file. `strict=False` lets a string a log wrapped across lines still
    parse.
    """
    found = sorted(
        [(m.start(), m.group(1)) for m in _JSON_FENCE.finditer(span)]
        + [(m.start(), m.group(1)) for m in _INLINE_JSON.finditer(span)]
    )
    for _, raw in found:
        try:
            payload = json.loads(raw, strict=False)
        except (ValueError, TypeError):
            continue
        if not isinstance(payload, dict) or not payload.get("verdict"):
            continue
        if payload.get("epic_level") or _names_another_story(payload, ident):
            continue
        return str(payload["verdict"])
    return None


def recorded_verdicts(decision_log: Path | None, keys: set[str] | None = None) -> dict[str, str]:
    """Verdicts the run recorded per story in its decision log.

    A story heading (`_story_heading_id`, with `keys` the sprint-status keys)
    followed by a JSON object carrying a `verdict` key, fenced or inline in
    backticks, is read as the verdict the run acted on. Prose headings without
    such an object contribute nothing, which is the common case.

    A heading's entries run to the next story heading, so the FIRST verdict
    object after it is its own: a log whose later stories are headed in another
    shape puts their verdicts in an earlier story's span, and the Epic-level
    roll-up follows the last story's (`_first_verdict` skips the roll-up, and
    any object whose `reasons` name another story's gate file). A later heading
    for the same id whose span holds a verdict object replaces the earlier
    verdict. `references/gate.md` ("Run the gate") has the run write
    `### Story <story_id>: gate` before each gate cycle, so a later heading in
    that shape is a later cycle, and when its span holds no verdict object it
    drops the earlier one: the trail falls back to the gate artifact rather
    than show an earlier cycle's verdict, and the story's last cycle decides.
    A later heading at another level (`## Story 7-1: gate`), as `re-gate`, or
    with a cycle number or a note that names a cycle after `gate`
    (`: gate (cycle 2)`) is a later cycle too (`_is_gate_cycle_heading`).
    Any other later heading for the id (`### Story 7-1: re-loop 1`, a note on
    what the re-loop owes, `: gate-gap`, `: gate (skipped)`) is no cycle, so
    with no verdict object of its own it keeps the verdict before it: a
    downgraded or capped `reloop` followed by a re-loop's notes must not read
    as the gate file's mapped `advance`.

    Keyed by the heading's id VERBATIM. It used to be keyed by
    `numeric_prefix(...)`, which collapsed every alphanumeric child id of one
    epic (`52-0a`, `52-3b`, `52-7f`) into the single bucket `52`, so one story's
    verdict was rendered as the verdict of every sibling in the `--story` list,
    including stories the invocation never drove. Matching a heading id to a
    story id is `resolve_recorded_verdicts`' job, because it needs the story list
    to tell an unambiguous match from a colliding one.
    """
    text = read_text(decision_log)
    if not text:
        return {}
    listed = keys or set()
    headings = [
        (match, ident)
        for match in _STORY_HEADING.finditer(text)
        if (ident := _story_heading_id(match, listed))
    ]
    out: dict[str, str] = {}
    for index, (match, ident) in enumerate(headings):
        end = headings[index + 1][0].start() if index + 1 < len(headings) else len(text)
        verdict = _first_verdict(text[match.end() : end], ident)
        if verdict:
            out[ident] = verdict
        elif _is_gate_cycle_heading(match):
            out.pop(ident, None)
    return out


def _components(story: str) -> list[str]:
    return [p for p in re.split(r"[-._]", (story or "").strip()) if p]


def _heading_matches_story(heading: str, story: str) -> bool:
    """True iff a decision-log heading id names this story.

    Headings in a real log carry the SHORT id (`### Story 52-0a - the first
    batch`) while `--story` carries the full slugged id
    (`52-0a-the-first-batch`), so an equality test would find nothing
    and blank the column. The heading's components must be a leading run of the
    story's.
    """
    head, tail = _components(heading), _components(story)
    return bool(head) and len(head) <= len(tail) and tail[: len(head)] == head


def resolve_recorded_verdicts(recorded: dict[str, str], stories: list[str]) -> dict[str, str]:
    """Map each story id to the verdict its OWN decision-log heading recorded.

    THE UNIQUENESS RULE IS THE WHOLE POINT, so do not "simplify" it away: a
    heading that matches more than one story in the list names none of them, and
    every story it touches renders `n/a`. A bare `## Story 52` heading in an epic
    of seventy-six children matches all of them, and rendering its verdict on all
    of them is exactly the fabrication this function exists to prevent — the
    trail's header promises that an absent verdict reads `n/a`, and a reader who
    trusts that promise therefore trusts every cell that is not `n/a`.

    Where several headings match one story, the most specific (longest component
    run) wins, since a run that logged both `52-3` and `52-3b` meant the latter
    for `52-3b-the-export-step`.
    """
    out: dict[str, str] = {}
    for story in stories:
        hits = [
            heading
            for heading in recorded
            if _heading_matches_story(heading, story)
            and sum(1 for other in stories if _heading_matches_story(heading, other)) == 1
        ]
        if hits:
            out[story] = recorded[max(hits, key=lambda h: len(_components(h)))]
    return out


def sprint_rows(impl_artifacts: Path | None, repo: Path) -> dict[str, str]:
    """sprint-status.yaml's rows, key to status, located and read as a resume
    reads them (`preflight_check`). Fail-soft: no impl-artifacts dir, or no
    readable file, reads as no rows."""
    if impl_artifacts is None:
        return {}
    import preflight_check  # noqa: PLC0415  (sibling script, path set above)

    text = read_text(preflight_check._locate_sprint_status(repo, impl_artifacts))
    return preflight_check._parse_development_status(text) if text else {}


def open_escalations(impl_artifacts: Path | None, stories: list[str], repo: Path) -> dict[str, str]:
    """Each story whose escalation is still open, mapped to its sidecar's kind.

    Imported from `preflight_check.py` rather than re-implemented, so the trail
    calls a sidecar open exactly when a resume would stop on it. A story whose
    sprint-status row reads `done` is left out (module docstring), unless its
    sidecar is the advance route's own `evidence-commit-rejected`. Fail-soft like
    every other source: no impl-artifacts dir reads as no escalation, and an
    unreadable sprint-status reads as no row, so an open sidecar still renders
    `escalate` (never quietly green). An unreadable sidecar is open, as the
    resume reads it, and its kind renders as `unreadable`.
    """
    if impl_artifacts is None:
        return {}
    import preflight_check  # noqa: PLC0415  (sibling script, path set above)

    rows = sprint_rows(impl_artifacts, repo)
    out: dict[str, str] = {}
    for story in stories:
        escalation = preflight_check._escalation_of(impl_artifacts, story, repo)
        if escalation is None or escalation["state"] != "open":
            continue
        kind = escalation["kind"] or "unreadable"
        if kind == EVIDENCE_COMMIT_REJECTED or rows.get(story) != "done":
            out[story] = kind
    return out


def split_claims(
    impl_artifacts: Path | None, stories: list[str], repo: Path
) -> dict[str, tuple[str, list[str], list[str]]]:
    """Each story one split record names as a child, mapped to the record's
    file name, the ids its claim map gives the story, and every id that map
    gives any child (`_claimed_rows` reads the last to tell whose a
    sub-numbered criterion is).

    The records are read beside the sprint-status.yaml a resume reads
    (`preflight_check._locate_sprint_status`), each as the split of the key
    its file name gives, and one counts only when it is well-formed by
    `gate_eval._split_record`'s rule. A child a record names twice is named
    once. Fail-soft: no impl-artifacts dir, no sprint-status.yaml, a record
    that rule refuses, a claim that is not a list of ids as `story_sizing.py`
    writes them, or a story two records name reads as no claims, and the
    story renders as before.
    """
    if impl_artifacts is None:
        return {}
    import preflight_check  # noqa: PLC0415  (sibling script, path set above)
    import story_sizing  # noqa: PLC0415  (sibling script, path set above)

    def ids_of(value: object) -> list[str] | None:
        if isinstance(value, list) and value and all(
            isinstance(ident, str) and story_sizing._ID.fullmatch(ident) for ident in value
        ):
            return value
        return None

    sprint_status = preflight_check._locate_sprint_status(repo, impl_artifacts)
    if sprint_status is None:
        return {}
    named: dict[str, list[tuple[str, list[str] | None, list[str]]]] = {}
    for path in sorted(sprint_status.parent.glob(".split-*.json")):
        children, _ = gate_eval._split_record(sprint_status, path.name[len(".split-") : -len(".json")])
        record = read_json(path) if children else None
        claims = record.get("claims") if record is not None else None
        claims = claims if isinstance(claims, dict) else {}
        record_ids = [ident for value in claims.values() for ident in ids_of(value) or []]
        for child in dict.fromkeys(children or []):
            if child in stories:
                named.setdefault(child, []).append((path.name, ids_of(claims.get(child)), record_ids))
    out: dict[str, tuple[str, list[str], list[str]]] = {}
    for story, found in named.items():
        if len(found) != 1:
            continue
        name, ids, record_ids = found[0]
        if ids is not None:
            out[story] = (name, ids, record_ids)
    return out


def _marker_sha(impl_artifacts: Path | None, name: str) -> str | None:
    """The first SHA-looking token in a marker file, or None when there is none."""
    if impl_artifacts is None:
        return None
    text = read_text(impl_artifacts / name)
    if not text:
        return None
    for line in text.splitlines():
        match = re.search(r"\b([0-9a-f]{7,40})\b", line.strip(), re.IGNORECASE)
        if match:
            return match.group(1)
    return None


def baseline_sha(impl_artifacts: Path | None, story: str) -> str | None:
    """The story's recorded baseline commit, or None when it was never written."""
    return _marker_sha(impl_artifacts, f".baseline-{story}")


def commit_sha(impl_artifacts: Path | None, story: str) -> str | None:
    """The story's recorded END commit, or None when the run wrote no such marker.

    `references/execute.md` step 4 writes `.commit-<story>` once the commit lands,
    step 5 refreshes it after any amend or remediation re-commit, the gate
    refreshes it after it commits a test `bmad-testarch-automate` backfilled
    (`references/gate.md`, "When automate backfills"), and the gate's advance
    route refreshes it after its evidence commit, so it names the story's LAST
    commit. Reading it is what lets the trail stop inferring a
    range end from the next story's baseline.

    The inference it replaces could not be made correct from baselines alone. Two
    stories share a SHA both when the later story's marker is residue AND when
    this story legitimately committed nothing (step 0 anchors before any
    implementation and never overwrites, so an escalated story leaves exactly
    that), and nothing in the baselines distinguishes them - so the range
    collapsed to `X..X` and a story that DID commit rendered
    `(no commits in range)`. This marker is the missing signal rather than a
    heuristic on top of the old one: it is written by the step that made the
    commit, so it is a statement about what this run drove, not a guess.
    """
    return _marker_sha(impl_artifacts, f".commit-{story}")


def _git_log(repo: Path, start: str, end: str) -> list[str] | None:
    try:
        proc = git_call(
            ["git", "-C", str(repo), "log", "--format=%h", f"{start}..{end}"],
            cwd=None,
            write=False,
            text=True,
            timeout=30,
        )
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def commit_cell(repo: Path, start: str | None, end: str | None) -> str:
    """The commits a story's baseline range contains.

    A story with no recorded baseline renders `n/a`. A readable but empty range
    is reported as such and nothing more: an observation for the reader, never a
    verdict and never a denial.
    """
    if not start:
        return NA
    end_ref = end or "HEAD"
    span = f"`{start[:7]}..{end[:7] if end else 'HEAD'}`"
    shas = _git_log(repo, start, end_ref)
    if shas is None:
        return span
    if not shas:
        return f"{span} (no commits in range)"
    return ", ".join(f"`{sha}`" for sha in shas)


# --------------------------------------------------------------------------
# rendering
# --------------------------------------------------------------------------


def _row(cells: list[str]) -> str:
    return "| " + " | ".join(cells) + " |"


def _escape(cell: str) -> str:
    return cell.replace("|", "\\|").strip() or NA


def story_section(
    story: str,
    *,
    profile: str,
    impl_artifacts: Path | None,
    test_artifacts: Path | None,
    trace_output: Path | None,
    repo: Path,
    recorded: dict[str, str],
    range_end: str | None,
    escalated: dict[str, str] | None = None,
    claims: dict[str, tuple[str, list[str], list[str]]] | None = None,
) -> str:
    checklist = checklist_path(test_artifacts, story) if profile == "production" else None
    checklist_text = read_text(checklist)
    trace = trace_report_path(trace_output, story)
    trace_text = read_text(trace)

    rows, reads_tests = _criterion_table(checklist_text)
    criteria_source = checklist.name if (rows and checklist is not None) else None
    # The checklist gave the criteria from a table with no test column this
    # trail reads, so every planned-test cell reads `n/a` from a source that was
    # read: the section says why, on one line (module docstring). An empty cell
    # under a column it reads, or criteria from the trace report, add no line.
    unread_test_column = bool(criteria_source) and not reads_tests
    if not rows:
        rows = criterion_rows(trace_text, prefer_tested=True) or _criterion_headings(trace_text)
        criteria_source = trace.name if (rows and trace is not None) else criteria_source
    # A report was read and gave none: the one `n/a` row alone would read as a
    # story with no trace at all.
    gave_none = trace.name if (not rows and trace is not None and trace_text) else None
    # A decomposed child keeps the rows of the criteria its split record gives
    # it, from either source, and leaves out the rest (module docstring): a
    # sibling's criterion beside this story's verdict reads as gated by it.
    # With no row tied to a claimed id it shows none (`left_out` None).
    claimed = (claims or {}).get(story)
    left_out: int | None = 0
    if claimed is not None:
        split_file, claimed_ids, record_ids = claimed
        rows, left_out = _claimed_rows(rows, claimed_ids, record_ids)

    gate_status, gate_source = gate_status_for(trace_output, story)
    # A recorded verdict is honoured only when this story's own gate artifact
    # resolved (module docstring): with no artifact the gate itself would refuse
    # the story, and the trail must not out-vote the gate in the gate's column.
    recorded_verdict = recorded.get(story) if gate_source else None
    # An open escalation is where the run stopped, after logging the verdict it
    # escalated from, so it outranks that verdict, with or without a gate
    # artifact (module docstring). An `evidence-commit-rejected` one owes a
    # commit, not a verdict, so it changes no cell and is only named below.
    kind = (escalated or {}).get(story)
    stopped = bool(kind) and kind != EVIDENCE_COMMIT_REJECTED
    verdict = "escalate" if stopped else verdict_for(gate_status, recorded_verdict)
    start = baseline_sha(impl_artifacts, story)
    commits = commit_cell(repo, start, range_end)

    sidecar = f"`escalation-{story}.json` (kind `{kind}`)"
    if stopped:
        source = f"the open escalation {sidecar}"
        if not gate_source:
            source += ", and no gate artifact resolved for this story"
    elif recorded_verdict:
        source = "recorded in the decision log"
    elif recorded.get(story):
        source = (
            "n/a (the decision log records a verdict, but no gate artifact resolved "
            "for this story, so it is not rendered as gated evidence)"
        )
    else:
        source = "the gate artifact's status, mapped by the gate's own table"
    if kind == EVIDENCE_COMMIT_REJECTED:
        source += (
            f"; the escalation {sidecar} is still open, and owes the evidence "
            "commit, not a verdict"
        )

    lines = [f"## Story {story}", ""]
    lines.append(f"- Criteria and planned tests: {criteria_source or NA}")
    if gave_none:
        lines.append(
            f"- Criteria: none read. The trace report {gave_none} was read, and gives no criterion this trail "
            "can read, in a table keyed by acceptance criterion or under a heading of its own with a `Coverage` entry"
        )
    if claimed is not None:
        if left_out is None:
            tail = "none of the listed criteria matched the claimed ids, so none is shown"
        else:
            tail = f"{left_out} other listed {'criterion is' if left_out == 1 else 'criteria are'} left out"
        lines.append(
            f"- Claimed criteria: {', '.join(claimed_ids)}, from the split record `{split_file}`; {tail}"
        )
    if unread_test_column:
        lines.append(
            f"- Planned tests: {NA} in every row, because the first table keyed by acceptance "
            f"criterion in {criteria_source} has no test column under a header this trail "
            f"reads, such as `{CHECKLIST_TEST_HEADER}`"
        )
    lines.append(f"- Gate artifact: {gate_source or NA} (gate status `{gate_status or NA}`)")
    lines.append(f"- Verdict source: {source}")
    lines.append(f"- Baseline: `{start}`" if start else f"- Baseline: {NA}")
    lines.append("")
    lines.append(_row(list(COLUMNS)))
    lines.append(_row(["---"] * len(COLUMNS)))
    if not rows:
        lines.append(_row([NA, NA, NA, _escape(verdict), commits]))
    else:
        for criterion, planned, result in rows:
            lines.append(
                _row(
                    [
                        _escape(criterion),
                        _escape(planned),
                        _escape(result),
                        _escape(verdict),
                        commits,
                    ]
                )
            )
    lines.append("")
    return "\n".join(lines)


def render(
    stories: list[str],
    *,
    epic: str,
    profile: str,
    impl_artifacts: Path | None,
    test_artifacts: Path | None,
    trace_output: Path | None,
    decision_log: Path | None,
    repo: Path,
) -> str:
    # Resolved against the story list, so `recorded` below is keyed by the SAME
    # full story ids the sections are rendered for and every lookup is exact.
    # The sprint-status keys and the story list tell a heading that names a
    # letter-prefixed key from a prose one.
    keys = set(sprint_rows(impl_artifacts, repo)) | set(stories)
    recorded = resolve_recorded_verdicts(recorded_verdicts(decision_log, keys), stories)
    baselines = {story: baseline_sha(impl_artifacts, story) for story in stories}
    escalated = open_escalations(impl_artifacts, stories, repo)
    claims = split_claims(impl_artifacts, stories, repo)

    header = [
        f"# Gate trail: Epic {epic}",
        "",
        "Synthesized at finalize from the artifacts this run already wrote: the per-story "
        "acceptance checklist (production runs), the trace report, the gate decision file, "
        "the decision log, the open escalations and the recorded baseline and end commits.",
        "",
        "It renders the gate's verdicts; it never forms one. A cell whose source artifact "
        f"was absent or unreadable reads `{NA}`, and so can one whose source was read, when the "
        "cell is empty or its table has no such column.",
        "",
        f"- Profile: {profile}",
        f"- Stories: {len(stories)}",
        "",
    ]

    sections = []
    for index, story in enumerate(stories):
        # The range end is the story's OWN recorded end sha when the run wrote
        # one, and only otherwise the next story's baseline (whose start is this
        # story's end), and HEAD for the last story in sprint order.
        #
        # The `.commit-<story>` marker is the signal this comment used to say the
        # trail was waiting for. Inferring the end from a NEIGHBOUR's marker
        # could not be made correct: a later story anchored at THIS story's own
        # sha collapses the range to `X..X`, so a story that did commit rendered
        # `(no commits in range)` - and skipping such a candidate was not the fix
        # either, because two stories share a sha both when the later marker is
        # residue AND when this story legitimately committed nothing (step 0
        # anchors before any implementation and never overwrites, so an escalated
        # story leaves exactly that). Those two are indistinguishable from
        # baselines alone, and skipping would have traded a false negative the
        # docstring calls "an observation, never a denial" for a false positive
        # in an evidence artifact - one story credited with the next story's
        # commit, the same sha rendered under both.
        #
        # The own-marker read has neither problem, because it is not an inference:
        # step 4 writes it after the commit it made and step 5 refreshes it, so a
        # story that committed nothing has no marker and still renders from the
        # old path. The fallback is kept for exactly that case, and for stories
        # driven by a run that predates the marker.
        range_end = commit_sha(impl_artifacts, story)
        if range_end is None:
            for later in stories[index + 1 :]:
                if baselines.get(later):
                    range_end = baselines[later]
                    break
        sections.append(
            story_section(
                story,
                profile=profile,
                impl_artifacts=impl_artifacts,
                test_artifacts=test_artifacts,
                trace_output=trace_output,
                repo=repo,
                recorded=recorded,
                range_end=range_end,
                escalated=escalated,
                claims=claims,
            )
        )
    return "\n".join(header + sections).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Synthesize the per-story evidence trail into the run folder."
    )
    parser.add_argument("--run-dir", required=True, help="The run folder; the trail is written here.")
    parser.add_argument("--profile", required=True, choices=["light", "production"])
    parser.add_argument(
        "--story",
        action="append",
        default=[],
        dest="stories",
        required=True,
        help="A story id, repeatable, in sprint order. At least one is required.",
    )
    parser.add_argument("--impl-artifacts", help="Directory holding the recorded baselines.")
    parser.add_argument("--trace-output", help="Directory holding the trace and gate artifacts.")
    parser.add_argument(
        "--test-artifacts",
        help="Test-artifacts root holding the acceptance checklists. "
        "Defaults to the parent of --trace-output.",
    )
    parser.add_argument(
        "--decision-log",
        help="Path to this run's decision log. Defaults to .decision-log.md in the run folder.",
    )
    parser.add_argument("--epic", help="Epic id for the heading. Defaults to the run folder name.")
    parser.add_argument("--repo", default=".", help="Repository root for the commit range.")
    args = parser.parse_args(argv)

    # The same invocation-error lane, for the same error wearing a value.
    # `required=True` catches "no ids at all"; a blank id otherwise renders an
    # anonymous `## Story ` section of nothing but `n/a` - a story that reads as
    # gated and empty rather than as never named.
    if any(not story.strip() for story in args.stories):
        parser.error("--story values must be non-empty story ids")

    run_dir = Path(args.run_dir)
    trace_output = Path(args.trace_output) if args.trace_output else None
    if args.test_artifacts:
        test_artifacts: Path | None = Path(args.test_artifacts)
    else:
        test_artifacts = trace_output.parent if trace_output else None
    decision_log = Path(args.decision_log) if args.decision_log else run_dir / ".decision-log.md"
    epic = args.epic or re.sub(r"^epic-", "", run_dir.name) or run_dir.name

    text = render(
        list(args.stories),
        epic=epic,
        profile=args.profile,
        impl_artifacts=Path(args.impl_artifacts) if args.impl_artifacts else None,
        test_artifacts=test_artifacts,
        trace_output=trace_output,
        decision_log=decision_log,
        repo=Path(args.repo),
    )

    out = run_dir / OUTPUT_NAME
    try:
        run_dir.mkdir(parents=True, exist_ok=True)
        _write_trail(out, text)
    except (OSError, UnicodeError) as error:
        print(
            f"gate_trail.py could not write the gate trail at {out} ({error}); an earlier trail there is where it "
            "was. Free the run folder (its space, its permissions) and run gate_trail.py again.",
            file=sys.stderr,
        )
        return 1
    print(str(out))
    return 0


def _write_trail(out: Path, text: str) -> None:
    """Write the trail `text` at `out`: first to a temporary file beside it, under a name no other invocation holds,
    given the mode the umask gives a new file; then, under the run folder's lock, the earlier trail renamed aside and
    the temporary file renamed to `out`, each move to a name no file holds. A write that fails leaves the earlier
    trail where it was, and a move into place that fails puts it back; whatever stops it, an error of any kind or an
    interrupt, raises again once the temporary file is gone."""
    descriptor, name = tempfile.mkstemp(prefix=f".{out.name}.", suffix=".tmp", dir=out.parent)
    temporary = Path(name)
    try:
        try:
            handle = open(descriptor, "w", encoding="utf-8")
        except BaseException:
            os.close(descriptor)
            raise
        with handle:
            handle.write(text)
        # mkstemp makes the file for its owner alone; the trail takes the mode a file `open` creates.
        os.chmod(temporary, _new_file_mode())
        # Invocations on one run folder take turns here: no other one moves a name while this one holds the lock.
        with record_io.held_lock(out.with_name(_LOCK_NAME)):
            kept = _keep_earlier_trail(out)
            try:
                if os.path.lexists(out):
                    raise FileExistsError(f"{out} holds something that is no trail, so the trail does not go there")
                os.rename(temporary, out)
            except BaseException:
                if kept is not None and not os.path.lexists(out):
                    os.rename(kept, out)
                raise
    except BaseException:
        if os.path.lexists(temporary):
            temporary.unlink()
        raise


def _new_file_mode() -> int:
    """The mode the umask gives a file `open` creates: `0o666` less the umask."""
    mask = os.umask(0o022)
    os.umask(mask)
    return 0o666 & ~mask


def _keep_earlier_trail(out: Path) -> Path | None:
    """Rename the trail an earlier invocation wrote at `out` to `gate-trail-<n>.md` beside it, `<n>` one past the
    highest number such a file there carries, from 1, so a name no file holds; return where it went, or None when
    `out` holds no trail. Its caller holds the run folder's lock, so no other invocation moves a name meanwhile."""
    if not out.is_file():
        return None
    numbers = [int(kept.group(1)) for kept in map(_KEPT_TRAIL.fullmatch, os.listdir(out.parent)) if kept]
    target = out.with_name(f"gate-trail-{max(numbers, default=0) + 1}.md")
    os.rename(out, target)
    return target


if __name__ == "__main__":
    sys.exit(main())
