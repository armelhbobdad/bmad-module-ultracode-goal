#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for mutate_check.py - the tracked mutation runner.

Driven as a subprocess (the surface a run uses), against a tiny fake project:
one source file and a checker script whose failure output carries pytest-shaped
counts, so attribution and the exactly-one claim are both exercised for real.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "mutate_check.py"

CODE = 'LIMIT = 5\nFLAG = "on"\n'

# Two named observers; prints "<n> failed: <names>" on red, pytest-count shaped.
CHECKER = """\
import sys
text = open("code.py", encoding="utf-8").read()
failures = []
if "LIMIT = 5" not in text:
    failures.append("test_limit_pinned")
if 'FLAG = "on"' not in text:
    failures.append("test_flag_on")
if failures:
    print(f"{len(failures)} failed:", ", ".join(failures))
    sys.exit(1)
print("all green")
"""

COMMAND = f'"{sys.executable}" check.py'


def _project(tmp_path: Path, code: str = CODE) -> Path:
    # newline="\n" is load-bearing: without it Windows translates \n to \r\n
    # on write while mutate_check reads BYTES, so every multi-line anchor
    # misses and the whole suite reds on the windows-latest CI matrix.
    (tmp_path / "code.py").write_text(code, encoding="utf-8", newline="\n")
    (tmp_path / "check.py").write_text(CHECKER, encoding="utf-8", newline="\n")
    return tmp_path


def _row(**overrides) -> dict:
    row = {
        "file": "code.py",
        "anchor": "LIMIT = 5",
        "replacement": "LIMIT = 6",
        "command": COMMAND,
        "expect_red": "test_limit_pinned",
    }
    row.update(overrides)
    return row


def _run_table(project: Path, rows: list[dict], env: dict | None = None, script: Path = SCRIPT):
    table = project / "table.json"
    table.write_text(json.dumps(rows), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(script), "--table", str(table), "--project-root", str(project)],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    return proc


def _ci_env(ci: bool) -> dict:
    """The environment with pytest's CI switch set or cleared. pytest prints
    each short summary entry's whole message when `CI` or `BUILD_NUMBER` is set,
    as GitHub Actions sets it, so a test that reads pytest's output runs both
    ways and reads the same on a laptop and in CI."""
    env = {key: value for key, value in os.environ.items() if key not in ("CI", "BUILD_NUMBER")}
    if ci:
        env["CI"] = "true"
    return env


def test_killed_attributable_row_exits_zero(tmp_path):
    project = _project(tmp_path)
    proc = _run_table(project, [_row()])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "| KILLED |" in proc.stdout
    assert "exactly 'test_limit_pinned' went red" in proc.stdout


def test_restore_verified_byte_identical(tmp_path):
    project = _project(tmp_path)
    before = (project / "code.py").read_bytes()
    proc = _run_table(project, [_row()])
    assert proc.returncode == 0
    assert (project / "code.py").read_bytes() == before
    assert "| verified |" in proc.stdout


def test_green_survivor_is_a_finding_and_leads_the_ledger(tmp_path):
    project = _project(tmp_path)
    survivor = _row(replacement="LIMIT = 5  # tweaked", expect_red="test_limit_pinned")
    proc = _run_table(project, [_row(), survivor])
    assert proc.returncode == 1
    assert "1 GREEN (survived)" in proc.stdout
    # Greens lead: the GREEN row renders before the KILLED row.
    assert proc.stdout.index("| GREEN |") < proc.stdout.index("| KILLED |")
    assert "SURVIVED" in proc.stdout


def test_misattributed_red_is_a_finding(tmp_path):
    """Something failed, but not the observer the row claims to test."""
    project = _project(tmp_path)
    proc = _run_table(project, [_row(expect_red="test_flag_on")])
    assert proc.returncode == 1
    assert "| MISATTRIBUTED |" in proc.stdout


def test_multi_case_red_is_killed_with_others_surfaced(tmp_path):
    """A mutation that reds several cases still kills, and the extra reds are
    surfaced rather than silently absorbed (the measured run had a mutation red
    four cases with only one intended observer)."""
    project = _project(tmp_path)
    row = _row(
        anchor='LIMIT = 5\nFLAG = "on"',
        replacement='LIMIT = 6\nFLAG = "off"',
        expect_red="test_limit_pinned",
    )
    proc = _run_table(project, [row])
    assert proc.returncode == 0
    assert "| KILLED+others |" in proc.stdout
    assert "among 2 failures" in proc.stdout


def test_stale_anchor_reported_distinctly(tmp_path):
    """0 occurrences is the formatter-reflow signature, named as such."""
    project = _project(tmp_path)
    proc = _run_table(project, [_row(anchor="LIMIT = 5  # long gone")])
    assert proc.returncode == 1
    assert "| STALE |" in proc.stdout
    assert "formatter-reflow" in proc.stdout


def test_duplicate_anchor_refused_per_row(tmp_path):
    project = _project(tmp_path, code='LIMIT = 5\nLIMIT = 5\nFLAG = "on"\n')
    proc = _run_table(project, [_row()])
    assert proc.returncode == 1
    assert "| NOT UNIQUE |" in proc.stdout
    # Nothing was mutated for that row, so nothing needed restoring.
    assert (project / "code.py").read_text(encoding="utf-8") == 'LIMIT = 5\nLIMIT = 5\nFLAG = "on"\n' 


def test_red_baseline_refuses_the_whole_table(tmp_path):
    project = _project(tmp_path, code="LIMIT = 4\n")
    before = (project / "code.py").read_bytes()
    proc = _run_table(project, [_row()])
    assert proc.returncode == 2
    assert "baseline is not green" in proc.stderr
    # Refused BEFORE mutating: the file is untouched and no ledger was printed.
    assert (project / "code.py").read_bytes() == before
    assert "Mutation ledger" not in proc.stdout


def test_invalid_table_refused(tmp_path):
    project = _project(tmp_path)
    proc = _run_table(project, [{"file": "code.py", "anchor": "LIMIT = 5"}])
    assert proc.returncode == 2
    assert "missing required string key" in proc.stderr


def test_identical_anchor_and_replacement_refused(tmp_path):
    project = _project(tmp_path)
    proc = _run_table(project, [_row(replacement="LIMIT = 5")])
    assert proc.returncode == 2
    assert "mutates nothing" in proc.stderr


def test_empty_replacement_deletes_the_anchor(tmp_path):
    """A deletion row (#212): the plainest mutation of a guard clause runs like
    any other row, and the file comes back byte for byte."""
    project = _project(tmp_path)
    before = (project / "code.py").read_bytes()
    proc = _run_table(project, [_row(anchor="LIMIT = 5\n", replacement="")])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "| KILLED |" in proc.stdout
    assert "exactly 'test_limit_pinned' went red" in proc.stdout
    assert "| verified |" in proc.stdout
    assert (project / "code.py").read_bytes() == before


@pytest.mark.parametrize("replacement", [" ", "\t\n"], ids=["space", "tab-newline"])
def test_blank_replacement_is_an_ordinary_mutation(tmp_path, replacement):
    """Only the other four keys must be non-blank: a replacement of whitespace
    alone mutates the anchor like any other, and the file comes back byte for
    byte."""
    project = _project(tmp_path)
    before = (project / "code.py").read_bytes()
    proc = _run_table(project, [_row(replacement=replacement)])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "| KILLED |" in proc.stdout
    assert "exactly 'test_limit_pinned' went red" in proc.stdout
    assert "| verified |" in proc.stdout
    assert (project / "code.py").read_bytes() == before


_BLANK_KEYS = ["file", "anchor", "command", "expect_red"]


@pytest.mark.parametrize("value", ["", " ", "\t\n"], ids=["empty", "space", "tab-newline"])
@pytest.mark.parametrize("key", _BLANK_KEYS)
def test_empty_or_blank_key_other_than_replacement_refused(tmp_path, key, value):
    """Every other key left empty or only whitespace runs a row that proves
    nothing (a blank command exits 0, a blank expect_red names no test), so
    the table is refused before any command runs, with a message that names
    the key as empty or blank rather than missing."""
    project = _project(tmp_path)
    before = {name: (project / name).read_bytes() for name in ("code.py", "check.py")}
    proc = _run_table(project, [_row(**{key: value})])
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert f"row 0 has an empty or blank {key!r}" in proc.stderr
    assert "missing" not in proc.stderr
    assert "Mutation ledger" not in proc.stdout
    assert {name: (project / name).read_bytes() for name in before} == before


# The key check, and the check #212 first shipped, which refused only the
# empty string.
_BLANK_CHECK = 'if not row[key].strip() and key != "replacement":'
_PRE_BLANK_CHECK = 'if not row[key] and key != "replacement":'


def _pre_blank_script(tmp_path: Path) -> Path:
    """mutate_check.py with the key check as #212 first shipped it."""
    source = SCRIPT.read_text(encoding="utf-8")
    assert source.count(_BLANK_CHECK) == 1
    mutant = tmp_path / "mutate_check_pre_blank.py"
    mutant.write_text(source.replace(_BLANK_CHECK, _PRE_BLANK_CHECK), encoding="utf-8", newline="\n")
    # The script imports lib/ from its own folder, so the copy gets the folder beside it.
    shutil.copytree(SCRIPT.parent / "lib", tmp_path / "lib", ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True)
    return mutant


def _load_table_with(script: Path, table: Path) -> list[dict]:
    spec = importlib.util.spec_from_file_location(f"mutate_check_load_{script.stem}", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module._load_table(table)


@pytest.mark.parametrize("key", _BLANK_KEYS)
def test_the_pre_blank_check_let_a_key_of_one_space_load(tmp_path, key):
    """The twin of the blank refusal: `not row[key]` refused only the empty
    string, so a key of one space loaded and its row went on to run."""
    table = tmp_path / "table.json"
    table.write_text(json.dumps([_row(**{key: " "})]), encoding="utf-8")
    with pytest.raises(SystemExit) as refused:
        _load_table_with(SCRIPT, table)
    assert refused.value.code == 2
    assert [row[key] for row in _load_table_with(_pre_blank_script(tmp_path), table)] == [" "]


@pytest.mark.parametrize(
    ("key", "status", "code"),
    [
        ("expect_red", "| KILLED |", 0),
        pytest.param(
            "command",
            "| GREEN |",
            1,
            marks=pytest.mark.skipif(sys.platform == "win32", reason="cmd.exe, not sh, reads a blank command line"),
        ),
    ],
)
def test_the_pre_blank_check_ran_a_blank_row_to_a_false_verdict(tmp_path, key, status, code):
    """What the twin let through: attribution is a substring match, so an
    expect_red of one space found itself in the checker's failure line and read
    KILLED with exit 0, and a command of one space exited 0 and read as a GREEN
    survivor."""
    project = _project(tmp_path)
    proc = _run_table(project, [_row(**{key: " "})], script=_pre_blank_script(tmp_path))
    assert proc.returncode == code, proc.stdout + proc.stderr
    assert status in proc.stdout


@pytest.mark.parametrize("value", [None, 5], ids=["null", "number"])
def test_non_string_replacement_is_still_missing(tmp_path, value):
    """Only the empty string is a deletion: a replacement that is not a string
    keeps the missing-key refusal rather than reaching `str.replace`."""
    project = _project(tmp_path)
    proc = _run_table(project, [_row(replacement=value)])
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "row 0 is missing required string key 'replacement'" in proc.stderr


# The first sentence of the paragraph #212 added to the docstring, flattened,
# and that sentence as #212 first wrote it, which named only the empty string.
_BLANK_KEY_RULE = (
    "Every key but ``replacement`` must be non-blank: neither empty nor only whitespace, since a blank "
    "``command`` exits 0 and a blank ``expect_red`` names no test."
)
_PRE_BLANK_KEY_RULE = "Every key but ``replacement`` must be non-empty."

# The paragraph #212 added to the docstring, flattened.
_DELETION_RULE = (
    _BLANK_KEY_RULE + " An empty ``replacement`` deletes the anchor, the plainest "
    "mutation of a guard clause. Delete whole statements: a deletion that leaves a block with no body breaks the "
    "module, and reads as any mutant that breaks a module does (see the collection errors below)."
)


def _flat_docstring() -> str:
    return " ".join(ast.get_docstring(ast.parse(SCRIPT.read_text(encoding="utf-8"))).split())


def _says_an_empty_replacement_deletes_the_anchor(doc: str) -> bool:
    """Right after the table example, the place a table author reads, and
    before the per-row steps."""
    return bool(
        re.search(
            r'"note": "AC-3 twin"\}\] Every key but ``replacement`` must be [^.]+\. '
            r"An empty ``replacement`` deletes the anchor\b.*? Per row, in order:",
            doc,
        )
    )


def _says_a_blank_key_is_refused(doc: str) -> bool:
    """Whitespace alone is as empty as nothing, said where the empty rule is."""
    return bool(
        re.search(
            r'"note": "AC-3 twin"\}\] Every key but ``replacement`` must be non-blank: '
            r"neither empty nor only whitespace\b",
            doc,
        )
    )


def test_the_docstring_says_an_empty_replacement_deletes_the_anchor():
    doc = _flat_docstring()
    assert _says_an_empty_replacement_deletes_the_anchor(doc)
    # Twin: the docstring as it stood before #212.
    assert _DELETION_RULE + " " in doc
    assert not _says_an_empty_replacement_deletes_the_anchor(doc.replace(_DELETION_RULE + " ", ""))


def test_the_docstring_says_a_blank_key_is_refused():
    doc = _flat_docstring()
    assert _says_a_blank_key_is_refused(doc)
    # Twin: the sentence as #212 first wrote it, which still says an empty
    # replacement deletes the anchor but lets whitespace through.
    assert _BLANK_KEY_RULE in doc
    first = doc.replace(_BLANK_KEY_RULE, _PRE_BLANK_KEY_RULE)
    assert not _says_a_blank_key_is_refused(first)
    assert _says_an_empty_replacement_deletes_the_anchor(first)


def test_restore_wins_even_when_the_command_edits_the_target(tmp_path):
    """A checker that rewrites the file under test must not defeat the backup."""
    project = _project(tmp_path)
    (project / "check.py").write_text(
        CHECKER.replace(
            'print("all green")',
            # Binary append: a text-mode "a" would translate \n to \r\n on
            # Windows and break the byte-exact expectation below.
            'open("code.py", "ab").write(b"# scribble\\n")\n'
            'print("all green")',
        ),
        encoding="utf-8",
        newline="\n",
    )
    before = (project / "code.py").read_bytes()
    proc = _run_table(
        project, [_row(replacement="LIMIT = 5  # survive", expect_red="test_limit_pinned")]
    )
    # The survivor exit (1) is incidental; the property is the restore. The
    # BASELINE run scribbles once before the row's backup is taken, so the
    # restored state is before-plus-one-scribble: the row's own scribble (made
    # against the mutated file) was rolled back, the baseline's was not.
    assert proc.returncode == 1
    assert (project / "code.py").read_bytes() == before + b"# scribble\n"


def test_ledger_written_to_output_path_too(tmp_path):
    project = _project(tmp_path)
    table = project / "table.json"
    table.write_text(json.dumps([_row()]), encoding="utf-8")
    out = project / "ledger.md"
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--table", str(table),
         "--project-root", str(project), "--output", str(out)],
        capture_output=True, text=True, check=False,
    )
    assert proc.returncode == 0
    content = out.read_text(encoding="utf-8")
    # print() adds one newline to the ledger string; the file carries it bare.
    assert content.rstrip("\n") == proc.stdout.rstrip("\n")
    assert "| KILLED |" in content


def _custom_checker(project: Path, body: str) -> None:
    (project / "check.py").write_text(body, encoding="utf-8", newline="\n")


VERBOSE_CHECKER = """\
import sys
text = open("code.py", encoding="utf-8").read()
limit_ok = "LIMIT = 5" in text
flag_ok = 'FLAG = "on"' in text
print("test_limit_pinned PASSED" if limit_ok else "test_limit_pinned FAILED")
print("test_flag_on PASSED" if flag_ok else "test_flag_on FAILED")
if not (limit_ok and flag_ok):
    failed = int(not limit_ok) + int(not flag_ok)
    print(f"{failed} failed, {2 - failed} passed")
    sys.exit(1)
print("all green")
"""


def test_verbose_reporter_cannot_launder_attribution(tmp_path):
    """A reporter that echoes PASSING names (the pytest -v shape) must not turn
    a wrong-observer kill into a clean one: the mutation breaks only the FLAG
    observer while the row claims the LIMIT one, and the LIMIT name appears in
    the output - on a PASSED line."""
    project = _project(tmp_path)
    _custom_checker(project, VERBOSE_CHECKER)
    row = _row(
        anchor='FLAG = "on"',
        replacement='FLAG = "off"',
        expect_red="test_limit_pinned",
    )
    proc = _run_table(project, [row])
    assert proc.returncode == 1
    assert "| MISATTRIBUTED |" in proc.stdout
    assert "beside a failure token" in proc.stdout


def test_zero_count_red_is_not_a_kill(tmp_path):
    """A red exit whose own summary counts zero failures (a collection error
    wearing a red exit code) must not satisfy the twin contract."""
    project = _project(tmp_path)
    _custom_checker(
        project,
        "import sys\n"
        'text = open("code.py", encoding="utf-8").read()\n'
        'if "LIMIT = 5" not in text:\n'
        '    print("ERROR collecting test_limit_pinned (import error)")\n'
        '    print("0 failed, 1 error")\n'
        "    sys.exit(2)\n"
        'print("all green")\n',
    )
    proc = _run_table(project, [_row()])
    assert proc.returncode == 1
    assert "| MISATTRIBUTED |" in proc.stdout
    assert "0 failed" in proc.stdout


# --- A mutant that breaks a module: pytest's collection error ------------------

_CLAMP = "def clamp(x, hi):\n    if x > hi:\n        return hi\n    return x\n"


def _pytest_project(tmp_path: Path, tests: dict[str, str]) -> Path:
    (tmp_path / "tests").mkdir()
    (tmp_path / "calc.py").write_text(_CLAMP, encoding="utf-8", newline="\n")
    for name, body in tests.items():
        (tmp_path / "tests" / name).write_text(body, encoding="utf-8", newline="\n")
    return tmp_path


def _pytest_row(flags: str, replacement: str, expect_red: str = "test_clamp_at_the_bound") -> dict:
    return {
        "file": "calc.py",
        "anchor": "if x > hi:",
        "replacement": replacement,
        "command": f'"{sys.executable}" -m pytest {flags} -p no:cacheprovider tests',
        "expect_red": expect_red,
    }


def _kept(command: str, runs: Path) -> str:
    """`command`, which prints and exits as it does, with what each run of it printed added to the file `runs`."""
    out, err = f'"{runs}.out"', f'"{runs}.err"'
    return f'{{ {command} ; }} > {out} 2> {err}; code=$?; cat {out}; cat {err} >&2; cat {out} {err} >> "{runs}"; exit $code'


_AT_THE_BOUND = "from calc import clamp\n\n\ndef test_clamp_at_the_bound():\n    assert clamp(9, 5) == 5\n"
_OTHER = "def test_other():\n    assert True\n"


# Each shape leans on one sign of the error: `-q --tb=no -rN` prints only the
# `Interrupted:` line, `-q -rN -n 2` only the `ERROR collecting` header, and
# `-q --tb=no -n 2` only the short summary line.
@pytest.mark.parametrize("ci", [False, True], ids=["no-ci", "ci"])
@pytest.mark.parametrize(
    "flags", ["-q", "-qq", "-q --tb=no -rN", "-q -n 2", "-q -rN -n 2", "-q --tb=no -n 2", "-qq -n 2"]
)
def test_a_mutant_that_breaks_collection_is_no_kill(tmp_path, flags, ci):
    """A replacement that drops the colon breaks `calc.py`, so pytest stops at
    collecting the module that imports it and no test runs. The output never
    names the row's test, and pytest counts the collection error in its
    `error` total, so the row read `MISATTRIBUTED` as a missing name, which
    the gate reads as another test's kill: the gap closed with no test run.
    It now reads 0 failed, a collection error. Under xdist pytest does not
    stop, and a module that collects still runs beside the error. Where this
    fails, it prints what the row's own runs of pytest printed too."""
    if "-n" in flags:
        pytest.importorskip("xdist")
    project = _pytest_project(tmp_path, {"test_clamp.py": _AT_THE_BOUND, "test_other.py": _OTHER})
    runs, row = tmp_path / "sample-runs.txt", _pytest_row(flags, "if x > hi")
    proc = _run_table(project, [{**row, "command": _kept(row["command"], runs)}], _ci_env(ci))
    said = f"{proc.stdout}{proc.stderr}\nwhat the runs of the row's command printed:\n{runs.read_text(encoding='utf-8', errors='replace')}"
    assert _ledger_rows(proc.stdout) == {
        0: ("MISATTRIBUTED", "red, but the output's own count says 0 failed - a collection or harness error, not the observer"),
    }, said
    assert proc.returncode == 1, said


def test_a_setup_error_still_counts_as_a_failure(tmp_path):
    """The twin: a fixture that raises under the mutant is an error AT SETUP of
    a test that pytest collected, named with its `::` id, and it still kills."""
    fixture = (
        "import pytest\nfrom calc import clamp\n\n\n@pytest.fixture\ndef bound():\n"
        "    assert clamp(9, 5) == 5\n    return 5\n\n\n"
        "def test_clamp_at_the_bound(bound):\n    assert bound == 5\n"
    )
    project = _pytest_project(tmp_path, {"test_clamp.py": fixture, "test_other.py": _OTHER})
    proc = _run_table(project, [_pytest_row("-q", "if False:")])
    assert _ledger_rows(proc.stdout) == {0: ("KILLED", "exactly 'test_clamp_at_the_bound' went red")}, (
        proc.stdout + proc.stderr
    )
    assert proc.returncode == 0


@pytest.mark.parametrize("ci", [False, True], ids=["no-ci", "ci"])
@pytest.mark.parametrize("flags", ["-q", "-q -n 2"])
def test_a_setup_error_kill_whose_fixture_prints_an_error_line_still_kills(tmp_path, flags, ci):
    """pytest prints a failing fixture's captured output above the short
    summary, so a line such as `ERROR bound-not-enforced` reaches the output
    beside the setup error's own line. Read as a short summary line, it took
    the row's one kill off the count, and the kill read 0 failed, a row that
    cannot run. Only a line under the short summary's header is read."""
    if "-n" in flags:
        pytest.importorskip("xdist")
    fixture = (
        "import pytest\nfrom calc import clamp\n\n\n@pytest.fixture\ndef bound():\n"
        "    if clamp(9, 5) != 5:\n        print('ERROR bound-not-enforced')\n"
        "        raise RuntimeError('bound')\n    return 5\n\n\n"
        "def test_clamp_at_the_bound(bound):\n    assert bound == 5\n"
    )
    project = _pytest_project(tmp_path, {"test_clamp.py": fixture, "test_other.py": _OTHER})
    proc = _run_table(project, [_pytest_row(flags, "if False:")], _ci_env(ci))
    assert _ledger_rows(proc.stdout) == {0: ("KILLED", "exactly 'test_clamp_at_the_bound' went red")}, (
        proc.stdout + proc.stderr
    )
    assert proc.returncode == 0


@pytest.mark.parametrize("ci", [False, True], ids=["no-ci", "ci"])
@pytest.mark.parametrize("flags", ["-q --tb=no -n 2", "-vv --tb=no -n 2", "-q -n 2"])
def test_every_collection_error_counts_when_entries_span_lines(tmp_path, flags, ci):
    """Under `-vv`, or when `CI` is set, pytest prints each short summary
    entry's whole message, and under xdist a collection error's message is its
    traceback, so one `ERROR <path>` entry spans many lines. A scan that ended
    the short summary at the first line opening no entry read only the first of
    two collection errors, so `2 errors` left one standing as a failure and the
    row read as another test's kill."""
    pytest.importorskip("xdist")
    project = _pytest_project(
        tmp_path, {"test_clamp.py": _AT_THE_BOUND, "test_below.py": _AT_THE_BOUND, "test_other.py": _OTHER}
    )
    proc = _run_table(project, [_pytest_row(flags, "if x > hi")], _ci_env(ci))
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


_SUBTESTS = (
    "import sys\n\nimport pytest\n\n\ndef test_cases(subtests):\n    for n in (1, 2):\n"
    "        with subtests.test(n=n):\n            assert n > 0\n\n\n"
    "def test_platforms(subtests):\n    with subtests.test(msg='nt'):\n"
    "        if sys.platform != 'nt':\n            pytest.skip('windows only')\n"
)


@pytest.mark.parametrize("flags", ["-q -n 2", "-q -ra --tb=no -n 2"])
def test_a_collection_error_beside_subtests_is_no_kill(tmp_path, flags):
    """pytest 9 counts passed subtests apart on the stats line (`2 passed, 1
    error, 2 subtests passed`), which the stats pattern did not read, and lists a
    skipped subtest as `SUBSKIPPED(...)` in the short summary. Either way the
    collection error beside them stood as a failure, so a mutant that only broke
    collection read as another test's kill."""
    pytest.importorskip("xdist")
    if int(pytest.__version__.split(".")[0]) < 9:
        pytest.skip("pytest 9 ships the subtests fixture")
    project = _pytest_project(tmp_path, {"test_clamp.py": _AT_THE_BOUND, "test_subtests.py": _SUBTESTS})
    proc = _run_table(project, [_pytest_row(flags, "if x > hi")], _ci_env(False))
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


_SKIP_WITH_A_LOG = (
    "import pytest\n\n\ndef test_database():\n"
    "    pytest.skip('database unreachable, server log:\\n  connecting to db:5432\\nERROR connection-refused')\n"
)
_FAIL_WITH_A_LOG = (
    "import pytest\nfrom calc import clamp\n\n\n@pytest.fixture\ndef bound():\n"
    "    if clamp(9, 5) != 5:\n"
    "        pytest.fail('checking bounds\\n  hi=5 x=9\\nERROR bound-not-enforced')\n    return 5\n\n\n"
    "def test_clamp_at_the_bound(bound):\n    assert bound == 5\n"
)


@pytest.mark.parametrize(
    ("tests", "flags", "ci"),
    [
        ({"test_clamp.py": None, "test_env.py": _SKIP_WITH_A_LOG}, "-q -rs", False),
        ({"test_clamp.py": None, "test_env.py": _SKIP_WITH_A_LOG}, "-q -rs -n 2", False),
        ({"test_clamp.py": _FAIL_WITH_A_LOG}, "-vv", False),
        ({"test_clamp.py": _FAIL_WITH_A_LOG}, "-q", True),
        ({"test_clamp.py": _FAIL_WITH_A_LOG}, "-q -n 2", True),
    ],
    ids=["skip-reason", "skip-reason-xdist", "kill-message-vv", "kill-message-ci", "kill-message-ci-xdist"],
)
def test_an_error_line_inside_a_summary_entry_is_no_collection_error(tmp_path, tests, flags, ci):
    """A short summary entry runs over lines when its reason or message does: a
    skip or xfail reason always, a kill's message under `-vv` or when `CI` is
    set. A line of it such as `ERROR connection-refused` is no collected path,
    so it is not a collection error, and the row's setup-error kill is still the
    one failure. Counted as one, it took that kill off the count and the row
    read 0 failed, a row that cannot run."""
    if "-n" in flags:
        pytest.importorskip("xdist")
    fixture = (
        "import pytest\nfrom calc import clamp\n\n\n@pytest.fixture\ndef bound():\n"
        "    if clamp(9, 5) != 5:\n        raise RuntimeError('bound')\n    return 5\n\n\n"
        "def test_clamp_at_the_bound(bound):\n    assert bound == 5\n"
    )
    project = _pytest_project(tmp_path, {name: body or fixture for name, body in tests.items()})
    proc = _run_table(project, [_pytest_row(flags, "if False:")], _ci_env(ci))
    assert _ledger_rows(proc.stdout) == {0: ("KILLED", "exactly 'test_clamp_at_the_bound' went red")}, (
        proc.stdout + proc.stderr
    )
    assert proc.returncode == 0


@pytest.mark.parametrize("flags", ["-q", "-qq", "-q -n 2"])
def test_a_mutant_that_breaks_a_startup_plugin_is_no_kill(tmp_path, flags):
    """A module the root conftest names in `pytest_plugins` is imported while
    pytest sets itself up, and one that fails to import is not reported as a
    conftest error: pytest dies with a bare traceback through `_prepareconfig`,
    exit 1, no summary. No test ran, so the row reads 0 failed, not a kill by a
    test of another name."""
    if "-n" in flags:
        pytest.importorskip("xdist")
    project = _pytest_project(tmp_path, {"test_clamp.py": _THROUGH_A_FIXTURE, "test_other.py": _OTHER})
    (project / "conftest.py").write_text('pytest_plugins = ["fixtures.calc_fixtures"]\n', encoding="utf-8", newline="\n")
    (project / "fixtures").mkdir()
    (project / "fixtures" / "__init__.py").write_text("", encoding="utf-8")
    (project / "fixtures" / "calc_fixtures.py").write_text(_CONFTEST, encoding="utf-8", newline="\n")
    proc = _run_table(project, [_pytest_row(flags, "if x > hi")], _ci_env(False))
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1
    # The twin: a mutant the plugin still imports under fails the test, a kill.
    proc = _run_table(project, [_pytest_row(flags, "if False:")], _ci_env(False))
    status, detail = _ledger_rows(proc.stdout)[0]
    assert status.startswith("KILLED") or detail.startswith("red, but 'test_clamp_at_the_bound' never appears"), (
        proc.stdout + proc.stderr
    )


@pytest.mark.parametrize("flags", ["-q --tb=no -n 2", "-qq -n 2"])
def test_a_top_level_directory_whose_conftest_fails_is_a_collection_error(tmp_path, flags):
    """A conftest.py in a top-level directory that fails to import is listed as
    `ERROR sub` when pytest collects from the project root, a bare name with no
    `.py` and no separator: it counts because that name is a directory under the
    project root. (Named on the command line, the directory's conftest.py loads
    at startup instead, as `ImportError while loading conftest`.)"""
    pytest.importorskip("xdist")
    project = _pytest_project(tmp_path, {"test_other.py": _OTHER})
    (project / "sub").mkdir()
    (project / "sub" / "conftest.py").write_text(_CONFTEST, encoding="utf-8", newline="\n")
    (project / "sub" / "test_clamp.py").write_text(_THROUGH_A_FIXTURE, encoding="utf-8", newline="\n")
    row = _pytest_row(flags, "if x > hi")
    row["command"] = row["command"][: -len(" tests")]
    proc = _run_table(project, [row], _ci_env(False))
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


def test_a_collection_error_beside_a_kill_is_not_counted(tmp_path):
    """Under xdist a module that fails to collect sits beside the modules that
    ran. Here the mutant makes one module fail at import and the row's test
    fail: the one test that went red is the kill, and the collection error is
    not a second failure (it read `KILLED+others` among 2)."""
    pytest.importorskip("xdist")
    import_time = "from calc import clamp\n\nassert clamp(9, 5) == 5\n\n\ndef test_import_time():\n    assert True\n"
    project = _pytest_project(tmp_path, {"test_clamp.py": _AT_THE_BOUND, "test_import_time.py": import_time})
    proc = _run_table(project, [_pytest_row("-q -n 2", "if False:")])
    assert _ledger_rows(proc.stdout) == {0: ("KILLED", "exactly 'test_clamp_at_the_bound' went red")}, (
        proc.stdout + proc.stderr
    )
    # Without xdist pytest stops at that module, so no test ran at all.
    proc = _run_table(project, [_pytest_row("-q", "if False:")])
    assert _ledger_rows(proc.stdout)[0][0] == "MISATTRIBUTED", proc.stdout
    assert "0 failed" in proc.stdout


def test_a_collection_error_beside_a_setup_error_kill_is_one_kill(tmp_path):
    """Under xdist, a mutant that breaks `calc.py` stops one module at import,
    which pytest prints once as an `ERROR collecting` header and once as a
    short summary line, and the row's own test errors at setup, since its
    fixture imports the module only then: `2 errors`, one of them the kill.
    The collection error is taken off that count once, so the row reads
    `KILLED`. Taken off once for each sign of it, the kill read 0 failed, a
    row that cannot run."""
    pytest.importorskip("xdist")
    eager = "from calc import clamp\n\n\ndef test_a_uses_clamp():\n    assert clamp(1, 5) == 1\n"
    lazy = (
        "import pytest\n\n\n@pytest.fixture\ndef clamp():\n    import calc\n    return calc.clamp\n\n\n"
        "def test_clamp_at_the_bound(clamp):\n    assert clamp(9, 5) == 5\n"
    )
    project = _pytest_project(tmp_path, {"test_a.py": eager, "test_b.py": lazy})
    proc = _run_table(project, [_pytest_row("-q -n 2", "if x > hi")])
    assert _ledger_rows(proc.stdout) == {0: ("KILLED", "exactly 'test_clamp_at_the_bound' went red")}, (
        proc.stdout + proc.stderr
    )
    assert proc.returncode == 0


_ZERO_FAILED = "red, but the output's own count says 0 failed - a collection or harness error, not the observer"
_CONFTEST = "import pytest\nimport calc\n\n\n@pytest.fixture\ndef clamp():\n    return calc.clamp\n"
_THROUGH_A_FIXTURE = "def test_clamp_at_the_bound(clamp):\n    assert clamp(9, 5) == 5\n"


@pytest.mark.parametrize("flags", ["-q", "-qq", "-q --tb=no -rN", "-q -n 2", "-q -rN -n 2", "-q --tb=no -n 2"])
def test_a_mutant_that_breaks_what_the_root_conftest_imports_is_no_kill(tmp_path, flags):
    """In a Flask, Django or FastAPI project, conftest.py imports the app. A
    replacement that breaks the module it imports stops pytest before it
    collects anything: it writes `ImportError while loading conftest` and the
    error, and exits 4 with no summary and no `ERROR collecting` line, under
    xdist too, so no test runs. The row read `MISATTRIBUTED` as a missing
    name, which the gate reads as another test's kill; it now reads 0
    failed."""
    if "-n" in flags:
        pytest.importorskip("xdist")
    project = _pytest_project(tmp_path, {"test_clamp.py": _THROUGH_A_FIXTURE, "test_other.py": _OTHER})
    (project / "conftest.py").write_text(_CONFTEST, encoding="utf-8", newline="\n")
    proc = _run_table(project, [_pytest_row(flags, "if x > hi")])
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1
    # The twin: a mutant the conftest still loads under fails the test through
    # the fixture, a kill, never 0 failed (a shape that prints no failed test's
    # name reads it as a kill by another name, and one with no summary line as
    # a kill with an unparseable count, as for any kill).
    proc = _run_table(project, [_pytest_row(flags, "if False:")])
    status, detail = _ledger_rows(proc.stdout)[0]
    assert status.startswith("KILLED") or detail.startswith("red, but 'test_clamp_at_the_bound' never appears"), (
        proc.stdout + proc.stderr
    )


@pytest.mark.parametrize("ci", [False, True], ids=["no-ci", "ci"])
@pytest.mark.parametrize(
    "flags", ["-q", "-qq", "-q --tb=no -rN", "-q -n 2", "-q -rN -n 2", "-q --tb=no -n 2", "-qq -n 2"]
)
def test_a_mutant_that_breaks_what_a_nested_conftest_imports_is_no_kill(tmp_path, flags, ci):
    """A conftest.py below the path the command names is loaded while pytest
    collects, and one that fails to import is a collection error of its
    directory: the short summary line reads `ERROR tests/sub`, a path that is
    no module's. Under `--tb=no -n 2` that line is the only sign of it, so the
    row read `MISATTRIBUTED` as a missing name; it now reads 0 failed."""
    if "-n" in flags:
        pytest.importorskip("xdist")
    project = _pytest_project(tmp_path, {"test_other.py": _OTHER})
    (project / "tests" / "sub").mkdir()
    (project / "tests" / "sub" / "conftest.py").write_text(_CONFTEST, encoding="utf-8", newline="\n")
    (project / "tests" / "sub" / "test_clamp.py").write_text(_THROUGH_A_FIXTURE, encoding="utf-8", newline="\n")
    proc = _run_table(project, [_pytest_row(flags, "if x > hi")], _ci_env(ci))
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


# --- A test file jest or vitest cannot load ------------------------------------
#
# Real output, captured on Linux with Node 24.21.0 outside Claude Code, of a
# mutant that breaks the module a test file imports at its top (`if (x > hi {`
# in calc.js), beside a second test file that does not import it:
#   jest-one-of-two     jest 30.2.0, `jest` over both files
#   jest-alone          `jest tests/clamp.test.js`
#   vitest-one-of-two   vitest 3.2.4, `vitest run` over both files
#   vitest-alone        `vitest run tests/clamp.test.js`
# The file that fails to load runs no test. Its test, `clamp at the bound`,
# appears only in jest's code frame. Local paths are replaced with
# /home/dev/work/load-failure.

LOAD_FAILURES = Path(__file__).resolve().parent / "fixtures" / "mutate_check_load_failure"

LOAD_FAILURE_CHECKER = """\
import sys
from pathlib import Path
if "LIMIT = 5" in open("code.py", encoding="utf-8").read():
    print("all green")
    sys.exit(0)
sys.stdout.buffer.write(Path("capture.txt").read_bytes())
sys.exit(1)
"""


@pytest.mark.parametrize("capture", ["jest-one-of-two", "jest-alone", "vitest-one-of-two", "vitest-alone"])
def test_a_test_file_jest_or_vitest_cannot_load_is_no_kill(tmp_path, capture):
    """jest's `Test Suites:` line and vitest's `Test Files` line count the file
    that failed to load as a failed one. When the `Tests` line counted no
    failure (`1 passed`, `0 total`, `no tests`), the fallback count shapes
    took `1 failed` from the files line, no failure line named the row's test,
    and the row read `MISATTRIBUTED` as a missing name, which the gate reads
    as another test's kill. The `Tests` line now gives the count: 0 failed."""
    project = _project(tmp_path)
    _custom_checker(project, LOAD_FAILURE_CHECKER)
    (project / "capture.txt").write_bytes((LOAD_FAILURES / f"{capture}.txt").read_bytes())
    proc = _run_table(project, [_row(expect_red="clamp at the bound")])
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


# --- A runner that could not start its web server ------------------------------
#
# Real output of Playwright 1.58.2 (Node 24.21.0, Linux) under a config whose
# `webServer` entry has `reuseExistingServer: false`, captured outside CI:
#   playwright-port-already-used             another server held the port
#   playwright-start-command-failed          the start command exited 1
#   playwright-start-command-exited-early    the start command exited 0
#   playwright-start-timed-out               the start command never answered
# Playwright stops before any test and prints no count (#182: a server that a
# launcher such as turbo starts outlives the run that started it, so with reuse
# off each later run of a mutation table found the port taken).

WEB_SERVER_FAILURES = Path(__file__).resolve().parent / "fixtures" / "mutate_check_web_server"
_NO_TEST_RAN = "red, but no test ran - the runner could not start its web server, a harness error, not the observer"
_WEB_SERVER_CAPTURES = [
    "playwright-port-already-used",
    "playwright-start-command-failed",
    "playwright-start-command-exited-early",
    "playwright-start-timed-out",
]


@pytest.mark.parametrize("capture", _WEB_SERVER_CAPTURES)
def test_a_runner_that_could_not_start_its_web_server_ran_no_test(tmp_path, capture):
    """No test ran, so no test killed the mutant. With no count and no test
    named, the row read `MISATTRIBUTED` as a missing name, which the gate reads
    as another test's kill: a mutant no test can tell read killed."""
    project = _project(tmp_path)
    _custom_checker(project, LOAD_FAILURE_CHECKER)
    (project / "capture.txt").write_bytes((WEB_SERVER_FAILURES / f"{capture}.txt").read_bytes())
    proc = _run_table(project, [_row(expect_red="page is served")])
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _NO_TEST_RAN)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


@pytest.mark.parametrize(
    ("printed", "expected"),
    [
        # A test the run names beside the error went red: the kill stands, uncounted.
        ("  1) page is served FAILED\n", ("KILLED+others", "'page is served' went red; failure count unparseable")),
        # A count read beside it: some test ran and failed, and it was not this row's.
        ("  1 failed\n", ("MISATTRIBUTED", "red, but 'page is served' never appears beside a failure token - "
                                           "whatever failed, it was not the observer this row claims")),
    ],
    ids=["named", "counted"],
)
def test_a_web_server_error_beside_a_test_that_ran_is_read_by_that_test(tmp_path, printed, expected):
    """The twin: the error says no test ran only when the run counted none
    and named none."""
    project = _project(tmp_path)
    _custom_checker(project, LOAD_FAILURE_CHECKER)
    capture = (WEB_SERVER_FAILURES / "playwright-port-already-used.txt").read_text(encoding="utf-8")
    (project / "capture.txt").write_text(capture + printed, encoding="utf-8", newline="\n")
    proc = _run_table(project, [_row(expect_red="page is served")])
    assert _ledger_rows(proc.stdout) == {0: expected}, proc.stdout + proc.stderr


def test_a_red_that_names_no_test_and_no_web_server_still_reads_as_a_missing_name(tmp_path):
    """The other twin: a red that counts and names no test is no web server
    error unless the runner says it is (a type check that fails, say)."""
    project = _project(tmp_path)
    _custom_checker(project, LOAD_FAILURE_CHECKER)
    (project / "capture.txt").write_text(
        "src/calc.ts(2,9): error TS1005: ')' expected.\nError: the build failed\n", encoding="utf-8", newline="\n"
    )
    proc = _run_table(project, [_row(expect_red="page is served")])
    assert _ledger_rows(proc.stdout)[0][1].startswith("red, but 'page is served' never appears"), proc.stdout


def test_unparseable_count_still_kills_without_the_exactly_one_claim(tmp_path):
    project = _project(tmp_path)
    _custom_checker(
        project,
        "import sys\n"
        'text = open("code.py", encoding="utf-8").read()\n'
        'if "LIMIT = 5" not in text:\n'
        '    print("ERROR test_limit_pinned exploded")\n'
        "    sys.exit(1)\n"
        'print("all green")\n',
    )
    proc = _run_table(project, [_row()])
    assert proc.returncode == 0
    assert "| KILLED+others |" in proc.stdout
    assert "failure count unparseable" in proc.stdout


def test_alternate_count_shapes_parse(tmp_path):
    """The mocha/cargo count shapes are load-bearing, not decorative: each
    yields the exactly-one KILLED claim."""
    shapes = ('print("FAILED test_limit_pinned"); print("failures: 1")',
              'print("x test_limit_pinned FAILED"); print("1 failing")')
    for index, shape in enumerate(shapes):
        subdir = tmp_path / f"shape-{index}"
        subdir.mkdir()
        project = _project(subdir)
        _custom_checker(
            project,
            "import sys\n"
            'text = open("code.py", encoding="utf-8").read()\n'
            'if "LIMIT = 5" not in text:\n'
            f"    {shape}\n"
            "    sys.exit(1)\n"
            'print("all green")\n',
        )
        proc = _run_table(project, [_row()])
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert "| KILLED |" in proc.stdout, shape
        assert "exactly 'test_limit_pinned' went red" in proc.stdout, shape


def test_note_reaches_the_ledger(tmp_path):
    """The note is the field that links a row to its story AC; a note that
    never reaches the artifact the reviewers read is decoration."""
    project = _project(tmp_path)
    proc = _run_table(project, [_row(note="AC-3 twin")])
    assert proc.returncode == 0
    assert "AC-3 twin" in proc.stdout


def test_undecodable_target_is_a_classified_row_not_a_traceback(tmp_path):
    project = _project(tmp_path)
    (project / "blob.bin").write_bytes(b"LIMIT = 5\xff\xfe\n")
    proc = _run_table(project, [_row(file="blob.bin")])
    assert proc.returncode == 1
    assert "| UNDECODABLE |" in proc.stdout
    assert "Traceback" not in proc.stderr


def test_sigterm_mid_command_still_restores(tmp_path):
    """The kill a harness timeout delivers must not strand the mutation on
    disk: SIGTERM is converted to SystemExit so the finally-restore runs."""
    import os
    import signal as signal_module
    import time

    if not hasattr(signal_module, "SIGTERM") or os.name == "nt":
        import pytest

        pytest.skip("POSIX-only: SIGTERM delivery semantics")

    project = _project(tmp_path)
    before = (project / "code.py").read_bytes()
    # Green on the baseline; on the mutated run, signal readiness then hang.
    _custom_checker(
        project,
        "import sys, time, pathlib\n"
        'text = open("code.py", encoding="utf-8").read()\n'
        'if "LIMIT = 5" not in text:\n'
        '    pathlib.Path("mutated-and-hanging").touch()\n'
        "    time.sleep(60)\n"
        '    print("1 failed: test_limit_pinned")\n'
        "    sys.exit(1)\n"
        'print("all green")\n',
    )
    table = project / "table.json"
    table.write_text(json.dumps([_row()]), encoding="utf-8", newline="\n")
    proc = subprocess.Popen(
        [sys.executable, str(SCRIPT), "--table", str(table), "--project-root", str(project)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    ready = project / "mutated-and-hanging"
    deadline = time.monotonic() + 30
    while not ready.exists() and time.monotonic() < deadline:
        time.sleep(0.1)
    assert ready.exists(), "the mutated command never started"
    proc.send_signal(signal_module.SIGTERM)
    proc.wait(timeout=30)

    assert proc.returncode == 128 + signal_module.SIGTERM
    assert (project / "code.py").read_bytes() == before


# Imports the module under test, so CPython caches its bytecode in __pycache__.
IMPORT_CHECKER = """\
import sys
import guard
failures = []
if guard.LIMIT != 5:
    failures.append("test_limit_pinned")
if guard.FLAG != "on":
    failures.append("test_flag_on")
if failures:
    print(f"{len(failures)} failed:", ", ".join(failures))
    sys.exit(1)
print("all green")
"""


def test_same_size_mutations_never_run_stale_bytecode(tmp_path, monkeypatch):
    """CPython reuses cached bytecode whose recorded source mtime, in whole
    seconds, and size match the file. Two same-size mutations of one module
    and their restores, all written within one second, used to run each
    other's bytecode: the second row read MISATTRIBUTED (the first mutation
    failed again), and the next run refused a red baseline, the restored
    source still running the mutated bytecode. Every write now lands in a
    later second than the file's mtime before it; the file starts an hour
    ahead here so that holds whatever the clock does during the run."""
    monkeypatch.delenv("PYTHONDONTWRITEBYTECODE", raising=False)
    project = tmp_path
    guard = project / "guard.py"
    guard.write_text('LIMIT = 5\nFLAG = "on"\n', encoding="utf-8", newline="\n")
    (project / "check.py").write_text(IMPORT_CHECKER, encoding="utf-8", newline="\n")
    ahead = (int(time.time()) + 3600) * 1_000_000_000
    os.utime(guard, ns=(ahead, ahead))
    before = guard.read_bytes()
    rows = [
        _row(file="guard.py", expect_red="test_limit_pinned"),
        _row(
            file="guard.py",
            anchor='FLAG = "on"',
            replacement='FLAG = "no"',
            expect_red="test_flag_on",
        ),
    ]
    killed = {
        0: ("KILLED", "exactly 'test_limit_pinned' went red"),
        1: ("KILLED", "exactly 'test_flag_on' went red"),
    }

    first = _run_table(project, rows)
    assert _ledger_rows(first.stdout) == killed, first.stdout + first.stderr
    assert first.returncode == 0
    assert guard.read_bytes() == before
    assert guard.stat().st_mtime_ns // 1_000_000_000 > ahead // 1_000_000_000

    again = _run_table(project, rows)
    assert _ledger_rows(again.stdout) == killed, again.stdout + again.stderr
    assert again.returncode == 0


# --- Node's test runner (issue #158) -----------------------------------------
#
# Since Node 23 the spec reporter is Node's default even when the output is
# captured, as it is here. It marks a failed test with U+2716, a passed one
# with U+2714, and ends with "fail N" behind U+2139. The runner used to know
# none of that: every kill read MISATTRIBUTED until a run switched Node to TAP.
# The checker below prints that output from fixed lines (taken from a real
# `node --test` run on Node 24), so these cases run without Node; the last
# case drives the real runner when Node is on PATH.

NODE_CHECKER = """\
import sys
SHAPE = __SHAPE__
FAIL, PASS, INFO = chr(0x2716), chr(0x2714), chr(0x2139)
COLOUR = SHAPE == "spec-colour"
RED, GREEN, BLUE, OFF = (
    ("\\x1b[31m", "\\x1b[32m", "\\x1b[34m", "\\x1b[39m") if COLOUR else ("", "", "", "")
)
text = open("code.py", encoding="utf-8").read()
cases = [
    ("limit rejects error input", "LIMIT = 5" in text),
    ("flag is on", 'FLAG = "on"' in text),
]
failed = [name for name, ok in cases if not ok]
if SHAPE == "tap":
    lines = ["TAP version 13"]
    for number, (name, ok) in enumerate(cases, 1):
        lines += ["# Subtest: " + name, ("ok " if ok else "not ok ") + str(number) + " - " + name]
    lines += ["1..2", "# tests 2", "# pass " + str(2 - len(failed)), "# fail " + str(len(failed))]
else:
    lines = [
        (GREEN + PASS if ok else RED + FAIL) + " " + name + " (0.4ms)" + OFF
        for name, ok in cases
    ]
    for key in ("tests 2", "pass " + str(2 - len(failed)), "fail " + str(len(failed))):
        lines.append(BLUE + INFO + " " + key + OFF)
    if failed:
        lines += ["", RED + FAIL + " failing tests:" + OFF, ""]
        for name in failed:
            lines += [
                "test at check.test.mjs:3:1",
                RED + FAIL + " " + name + " (0.4ms)" + OFF,
                "  AssertionError [ERR_ASSERTION]: Expected values to be strictly equal:",
            ]
# Bytes, so a Windows console code page cannot refuse the marks.
sys.stdout.buffer.write(("\\n".join(lines) + "\\n").encode("utf-8"))
sys.exit(1 if failed else 0)
"""


def _node_project(tmp_path: Path, shape: str) -> Path:
    project = _project(tmp_path)
    _custom_checker(project, NODE_CHECKER.replace("__SHAPE__", repr(shape)))
    return project


_FLAG_ROW = {"anchor": 'FLAG = "on"', "replacement": 'FLAG = "off"'}


def test_node_spec_reporter_kill_is_attributed_and_counted(tmp_path):
    """The rehearsal's failure: a real kill, named on a line marked U+2716 and
    nothing else, used to read MISATTRIBUTED. It now reads KILLED, and the
    summary's "fail 1" gives the exactly-one claim."""
    project = _node_project(tmp_path, "spec")
    proc = _run_table(project, [_row(**_FLAG_ROW, expect_red="flag is on")])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "| KILLED |" in proc.stdout
    assert "exactly 'flag is on' went red" in proc.stdout


def test_node_spec_reporter_pass_mark_never_attributes(tmp_path):
    """A test named with a failure word ("error") that PASSED, on a line marked
    U+2714, is not the observer that fired. Before the pass mark was read,
    this row claimed a kill for a test that stayed green."""
    project = _node_project(tmp_path, "spec")
    proc = _run_table(project, [_row(**_FLAG_ROW, expect_red="limit rejects error input")])
    assert proc.returncode == 1
    assert "| MISATTRIBUTED |" in proc.stdout


def test_node_spec_reporter_extra_reds_are_counted(tmp_path):
    project = _node_project(tmp_path, "spec")
    row = _row(
        anchor='LIMIT = 5\nFLAG = "on"',
        replacement='LIMIT = 6\nFLAG = "off"',
        expect_red="flag is on",
    )
    proc = _run_table(project, [row])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "| KILLED+others |" in proc.stdout
    assert "among 2 failures" in proc.stdout


def test_node_spec_reporter_with_colour_codes(tmp_path):
    """FORCE_COLOR puts escape codes before each mark; they must not hide it."""
    project = _node_project(tmp_path, "spec-colour")
    proc = _run_table(project, [_row(**_FLAG_ROW, expect_red="flag is on")])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "| KILLED |" in proc.stdout
    assert "exactly 'flag is on' went red" in proc.stdout
    passed = _run_table(project, [_row(**_FLAG_ROW, expect_red="limit rejects error input")])
    assert "| MISATTRIBUTED |" in passed.stdout


def test_node_tap_reporter_count_and_pass_lines(tmp_path):
    """Node's TAP shape (its default before Node 23 when captured): `# fail 1`
    now gives the exactly-one claim, and an `ok N` line is a pass."""
    project = _node_project(tmp_path, "tap")
    proc = _run_table(project, [_row(**_FLAG_ROW, expect_red="flag is on")])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "exactly 'flag is on' went red" in proc.stdout
    passed = _run_table(project, [_row(**_FLAG_ROW, expect_red="limit rejects error input")])
    assert "| MISATTRIBUTED |" in passed.stdout


NODE_TEST_FILE = """\
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { LIMIT, FLAG } from './code.mjs';
test('limit is pinned', () => { assert.equal(LIMIT, 5); });
test('flag is on', () => { assert.equal(FLAG, 'on'); });
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node not on PATH")
def test_real_node_test_runner_kill(tmp_path):
    """The real `node --test`, with whatever reporter this Node defaults to."""
    (tmp_path / "code.mjs").write_text(
        "export const LIMIT = 5;\nexport const FLAG = 'on';\n", encoding="utf-8", newline="\n"
    )
    (tmp_path / "check.test.mjs").write_text(NODE_TEST_FILE, encoding="utf-8", newline="\n")
    row = {
        "file": "code.mjs",
        "anchor": "LIMIT = 5",
        "replacement": "LIMIT = 6",
        "command": "node --test check.test.mjs",
        "expect_red": "limit is pinned",
    }
    proc = _run_table(tmp_path, [row])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "| KILLED |" in proc.stdout
    assert "exactly 'limit is pinned' went red" in proc.stdout


@pytest.mark.skipif(shutil.which("node") is None, reason="node not on PATH")
def test_real_node_test_runner_two_runs_add_their_counts(tmp_path):
    """A command that runs a passing suite before the failing one prints two
    summaries, `fail 0` first. Reading only the first called a real kill
    MISATTRIBUTED, with "0 failed"."""
    (tmp_path / "code.mjs").write_text(
        "export const LIMIT = 5;\nexport const FLAG = 'on';\n", encoding="utf-8", newline="\n"
    )
    (tmp_path / "check.test.mjs").write_text(NODE_TEST_FILE, encoding="utf-8", newline="\n")
    (tmp_path / "other.test.mjs").write_text(
        "import { test } from 'node:test';\ntest('other passes', () => {});\n",
        encoding="utf-8",
        newline="\n",
    )
    row = {
        "file": "code.mjs",
        "anchor": "LIMIT = 5",
        "replacement": "LIMIT = 6",
        "command": "node --test other.test.mjs && node --test check.test.mjs",
        "expect_red": "limit is pinned",
    }
    proc = _run_table(tmp_path, [row])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "| KILLED |" in proc.stdout
    assert "exactly 'limit is pinned' went red" in proc.stdout


# --- Real runners' output ------------------------------------------------------
#
# Each folder under fixtures/mutate_check/ holds what a real runner printed for
# one test file of three cases after three mutations: flag.txt with FLAG turned
# off (one red), mode.txt with MODE turned off (one red, a case whose own name
# holds "fails"), and both.txt with both (two reds in one file). Every passing
# neighbour is named with a failure word ("rejects error input", "fails when
# mode is loose"). In the JavaScript file the first case's body calls
# assertLimit, which jest and vitest quote in the code frame of the failing
# case beside it, and in the pytest file the first case prints, so -rA lists
# it in its PASSES section. Local paths are replaced with /home/dev/work.
#
# Captured on Linux with Node 24.21.0 and Python 3.14:
#   jest-default          jest 30.2.0, `jest` over two test files
#   jest-verbose          jest 30.2.0, `jest --verbose`
#   jest-agent            jest 30.5.2, `jest` under Claude Code, which makes
#                         jest pick its agent reporter (no per-test lines)
#   vitest-default        vitest 3.2.4, `vitest run`
#   vitest5-agent         vitest 5.0.5, `vitest run` under Claude Code
#   vitest5-colour        vitest 5.0.5, `vitest run` with COLORTERM set
#   pytest-default        pytest 9.1.1, `pytest`
#   pytest-v              `pytest -v`
#   pytest-sv             `pytest -sv`: the passing case's print lands on the
#                         line that names it, before its PASSED
#   pytest-rA             `pytest -rA`
#   pytest-xdist-v        pytest-xdist 3.8.0, `pytest -v -n 2`
#   pytest-class-rA       `pytest -rA`, the cases in a class TestErrorCases
#   pytest-class-xdist-v  `pytest -v -n 2`, the same class
#   pytest-setup-error    `pytest`, the FLAG case reading FLAG through a fixture
#                         that raises, so pytest counts it as an error
#   node-spec             `node --test`, the spec reporter
#   node-tap              `node --test --test-reporter=tap`
#   node-spec-two-runs    a passing `node --test` run, then the failing one
#   node-tap-two-runs     the same under TAP
#   turbo-node-spec       turbo 2.5.8, `turbo run test --force --filter=guard`,
#                         each line behind turbo's `guard:test: ` prefix
#   pnpm-node-spec        pnpm 9.15.9, `pnpm -r test` over two packages, each
#                         line behind pnpm's `packages/guard test: ` prefix
#   pnpm-root-node-spec   the same, the packages' folders directly in the
#                         workspace's, so the prefix is `guard test: `, with
#                         no `/` (#186's review)
#   mixed-node-pytest-q   a passing `node --test` run, then `pytest -q`
#   mixed-node-jest       a passing `node --test` run, then `jest`
#
# jest-windows is not a capture: it is jest-verbose with the marks jest prints
# on Windows (U+221A for a pass, U+00D7 for a failure, from jest-util's ICONS).

CAPTURES = Path(__file__).resolve().parent / "fixtures" / "mutate_check"
REAL_RUNS = sorted(p.name for p in CAPTURES.iterdir() if p.is_dir()) + ["jest-windows"]

REPLAY_CHECKER = """\
import sys
from pathlib import Path
text = open("code.py", encoding="utf-8").read()
flag_off = 'FLAG = "on"' not in text
mode_off = 'MODE = "strict"' not in text
state = "both" if flag_off and mode_off else "flag" if flag_off else "mode" if mode_off else ""
if not state:
    print("all green")
    sys.exit(0)
sys.stdout.buffer.write(Path("captures", state + ".txt").read_bytes())
sys.exit(1)
"""

_MODE_ROW = {"anchor": 'MODE = "strict"', "replacement": 'MODE = "loose"'}
_BOTH_ROW = {
    "anchor": 'FLAG = "on"\nMODE = "strict"',
    "replacement": 'FLAG = "off"\nMODE = "loose"',
}


def _names(run: str) -> dict[str, str]:
    if "pytest" in run:
        return {
            "error": "test_rejects_error_input",
            "flag": "test_flag_on",
            "mode": "test_fails_when_mode_is_loose",
        }
    return {
        "error": "rejects error input",
        "flag": "flag is on",
        "mode": "fails when mode is loose",
    }


def _replay_project(tmp_path: Path, run: str) -> Path:
    project = _project(tmp_path, code='LIMIT = 5\nFLAG = "on"\nMODE = "strict"\n')
    _custom_checker(project, REPLAY_CHECKER)
    (project / "captures").mkdir()
    for state in ("flag", "mode", "both"):
        captured = "jest-verbose" if run == "jest-windows" else run
        text = (CAPTURES / captured / f"{state}.txt").read_bytes()
        if run == "jest-windows":
            text = text.replace("✓".encode(), "√".encode()).replace("✕".encode(), "×".encode())
        (project / "captures" / f"{state}.txt").write_bytes(text)
    return project


def _ledger_rows(stdout: str) -> dict[int, tuple[str, str]]:
    """{row index: (status, detail)} from the printed ledger."""
    rows = {}
    for line in stdout.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) == 7 and cells[0].isdigit():
            rows[int(cells[0])] = (cells[1], cells[4])
    return rows


@pytest.mark.parametrize("run", REAL_RUNS)
def test_real_runner_output_attributes_and_counts_a_kill(tmp_path, run):
    """A real kill reads KILLED with the exactly-one claim, also when the
    case's own name holds a failure word, and two reds in one file read
    KILLED+others with both counted. Before, jest's default and agent
    reporters read MISATTRIBUTED, jest counted failing files instead of
    failing tests, turbo's or pnpm's prefix hid every count, and a passing
    Node run before pytest or jest read 0 failed. A pnpm prefix with no `/`
    hid every count until #186's review."""
    names = _names(run)
    project = _replay_project(tmp_path, run)
    proc = _run_table(
        project,
        [
            _row(**_FLAG_ROW, expect_red=names["flag"]),
            _row(**_MODE_ROW, expect_red=names["mode"]),
            _row(**_BOTH_ROW, expect_red=names["flag"]),
        ],
    )
    assert _ledger_rows(proc.stdout) == {
        0: ("KILLED", f"exactly {names['flag']!r} went red"),
        1: ("KILLED", f"exactly {names['mode']!r} went red"),
        2: ("KILLED+others", f"{names['flag']!r} went red among 2 failures"),
    }, proc.stdout + proc.stderr
    assert proc.returncode == 0


@pytest.mark.parametrize("run", REAL_RUNS)
def test_real_runner_output_never_credits_a_passing_test_named_with_a_failure_word(
    tmp_path, run
):
    """Each row names a case that stayed green while a neighbour went red.
    Before, the failure word in its own name credited it from a jest or
    vitest code frame, a pytest -rA PASSES header, an xdist start line, the
    line `pytest -sv` prints its output on, or a line behind turbo's or
    pnpm's prefix."""
    names = _names(run)
    project = _replay_project(tmp_path, run)
    proc = _run_table(
        project,
        [
            _row(**_FLAG_ROW, expect_red=names["error"]),
            _row(**_FLAG_ROW, expect_red=names["mode"]),
            _row(**_MODE_ROW, expect_red=names["error"]),
        ],
    )
    rows = _ledger_rows(proc.stdout)
    assert [rows[index][0] for index in range(3)] == ["MISATTRIBUTED"] * 3, proc.stdout
    assert proc.returncode == 1


def test_a_count_never_reads_a_digit_from_the_line_above(tmp_path):
    """`2` ending one line and `FAILED` opening the next are not "2 failed"."""
    project = _project(tmp_path)
    _custom_checker(
        project,
        "import sys\n"
        'text = open("code.py", encoding="utf-8").read()\n'
        'if "LIMIT = 5" not in text:\n'
        '    print("collected on shard 2")\n'
        '    print("FAILED test_limit_pinned")\n'
        '    print("failures: 1")\n'
        "    sys.exit(1)\n"
        'print("all green")\n',
    )
    proc = _run_table(project, [_row()])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "exactly 'test_limit_pinned' went red" in proc.stdout


# --- The PEP 723 header (issue #158) -------------------------------------------


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv not on PATH")
def test_plain_uv_run_works_inside_a_project_with_its_own_pyproject(tmp_path):
    """Installed under a project with its own pyproject.toml, the script once
    had no `# /// script` header, so a plain `uv run .../mutate_check.py` set
    up THAT project first and failed with it, and runs fell back to
    `uv run --no-project`. With the header, uv runs the script on its own.

    The host project depends on a package that does not exist, and uv runs
    offline, so any attempt to set up the project fails at once.
    """
    host = tmp_path / "host"
    scripts = host / ".claude" / "skills" / "ultracode-goal" / "scripts"
    scripts.mkdir(parents=True)
    installed = scripts / SCRIPT.name
    shutil.copy2(SCRIPT, installed)
    # An install holds lib/ beside the script, which imports it from its own folder.
    shutil.copytree(SCRIPT.parent / "lib", scripts / "lib", ignore=shutil.ignore_patterns("__pycache__"))
    (host / "pyproject.toml").write_text(
        '[project]\nname = "host"\nversion = "0"\nrequires-python = ">=3.11"\n'
        'dependencies = ["ucg-issue-158-no-such-package==9.9.9"]\n',
        encoding="utf-8",
    )
    env = {
        **os.environ,
        "UV_OFFLINE": "1",
        "UV_PYTHON": sys.executable,
        "UV_PYTHON_DOWNLOADS": "never",
    }
    proc = subprocess.run(
        ["uv", "run", str(installed), "--help"],
        cwd=host,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=300,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "--table" in proc.stdout
    assert not (host / ".venv").exists(), "uv set up the host project"


# --- Four more misreads of a count (issue #179) --------------------------------
#
# pytest's report (its ERRORS, FAILURES and PASSES sections, its warnings and its
# short summary) quotes each test's traceback, message and captured output, so a
# count there is no run's count. Under xdist pytest does not stop at a collection
# error, so its short summary can be the only sign of one, at a path that holds a
# space or at a class. One command can run pytest twice. Node's test runner
# reports a test file whose process failed as a failed test named after the file.
#
# The Node captures, each of a mutant to calc.mjs, captured as the jest and
# vitest ones above (Node 24.21.0, or Node 20.19.5 for the node20 ones):
#   node-spec-one-of-two, node20-spec-one-of-two, node-tap-one-of-two
#                       `node --test` over clamp.test.mjs, which the mutant
#                       (`if (x > hi {`) stops loading, and a passing file
#   node-spec-alone, node20-tap-alone
#                       `node --test clamp.test.mjs`
#   node-spec-kill-beside-load-failure, node-tap-kill-beside-load-failure
#                       the row's test fails in test/clamp.test.mjs, and
#                       test/loader.test.mjs fails an assert as it loads
#   node-spec-test-named-after-a-file
#                       the row's test, named `calc.mjs`, fails
#   node-spec-exits-after-its-tests-pass, node-tap-exits-after-its-tests-pass
#                       clamp.test.mjs's test passes, then a timer the mutant
#                       adds calls `process.exit(1)`, beside a passing file

_QUOTES_A_COUNT = (
    "from calc import clamp\n\n\ndef test_clamp_at_the_bound():\n"
    "    print('summary of the batch: 0 failed')\n    assert clamp(9, 5) == 5\n"
)
_IMPORT_TIME = "from calc import clamp\n\nassert clamp(9, 5) == 5\n\n\ndef test_import_time():\n    assert True\n"
_SETUP_ERROR_KILL = (
    "import pytest\nfrom calc import clamp\n\n\n@pytest.fixture\ndef bound():\n"
    "    if clamp(9, 5) != 5:\n        raise RuntimeError('bound')\n    return 5\n\n\n"
    "def test_clamp_at_the_bound(bound):\n    assert bound == 5\n"
)
_UNPARSEABLE = ("KILLED+others", "'test_clamp_at_the_bound' went red; failure count unparseable")
_EXACTLY = ("KILLED", "exactly 'test_clamp_at_the_bound' went red")


@pytest.mark.parametrize("ci", [False, True], ids=["no-ci", "ci"])
@pytest.mark.parametrize("flags", ["-qq", "-qq -n 2"])
def test_a_count_a_kill_quotes_is_not_its_count(tmp_path, flags, ci):
    """`-qq` prints no stats line, so the shapes other runners' counts are read
    by were tried on every other line, and took `0 failed` from what the
    killing test printed, which pytest quotes in its report: the kill read 0
    failed, a row that cannot run. No line of pytest's report is read for such
    a count now, so the kill stands, with its count unknown."""
    if "-n" in flags:
        pytest.importorskip("xdist")
    project = _pytest_project(tmp_path, {"test_clamp.py": _QUOTES_A_COUNT, "test_other.py": _OTHER})
    proc = _run_table(project, [_pytest_row(flags, "if False:")], _ci_env(ci))
    assert _ledger_rows(proc.stdout) == {0: _UNPARSEABLE}, proc.stdout + proc.stderr
    assert proc.returncode == 0


@pytest.mark.parametrize("ci", [False, True], ids=["no-ci", "ci"])
@pytest.mark.parametrize("flags", ["-q", "-qq", "-vv", "-q -n 2", "-qq -n 2"])
def test_a_count_a_collection_error_quotes_is_no_kill(tmp_path, flags, ci):
    """A module that prints `1 failed lookup` as it is imported, then raises,
    fails to collect, and pytest quotes the print in its ERRORS section. The
    stats line counts no failure, since a collection error is none, so the
    fallback shapes were tried and took `1 failed` from the quote, under plain
    `-q` too: a kill by a test of another name. It now reads 0 failed."""
    if "-n" in flags:
        pytest.importorskip("xdist")
    project = _pytest_project(tmp_path, {"test_clamp.py": _AT_THE_BOUND, "test_other.py": _OTHER})
    (project / "calc.py").write_text(
        "print('cache warm-up: 1 failed lookup')\n" + _CLAMP, encoding="utf-8", newline="\n"
    )
    row = _pytest_row(flags, "if x > hi:")
    row.update(anchor="def clamp(x, hi):", replacement="raise RuntimeError('warm-up')\n\n\ndef clamp(x, hi):")
    proc = _run_table(project, [row], _ci_env(ci))
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


def _spaced_project(tmp_path: Path, tests: dict[str, str]) -> Path:
    project = _pytest_project(tmp_path, {"test_other.py": _OTHER})
    (project / "tests" / "my dir").mkdir()
    for name, body in tests.items():
        (project / "tests" / "my dir" / name).write_text(body, encoding="utf-8", newline="\n")
    return project


@pytest.mark.parametrize("ci", [False, True], ids=["no-ci", "ci"])
@pytest.mark.parametrize(
    "flags", ["-q --tb=no -n 2", "-vv --tb=no -n 2", "-qq --tb=no -n 2", "-q -n 2", "-qq -n 2"]
)
def test_a_collection_error_at_a_path_with_a_space_is_no_kill(tmp_path, flags, ci):
    """Under xdist pytest does not stop at a collection error, and both its
    `ERROR collecting` header and its short summary entry were read as one
    word, so neither counted a module under `tests/my dir`: the error stood as
    a failure, a kill by a test of another name."""
    pytest.importorskip("xdist")
    project = _spaced_project(tmp_path, {"test_clamp.py": _AT_THE_BOUND})
    proc = _run_table(project, [_pytest_row(flags, "if x > hi")], _ci_env(ci))
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


@pytest.mark.parametrize("ci", [False, True], ids=["no-ci", "ci"])
@pytest.mark.parametrize("flags", ["-q -n 2", "-q --tb=no -n 2"])
def test_a_kill_at_a_path_with_a_space_beside_a_collection_error_still_kills(tmp_path, flags, ci):
    """Beside the row's kill, a module under `tests/my dir` that fails to
    collect counted as more failures, so the kill read `KILLED+others`."""
    pytest.importorskip("xdist")
    project = _spaced_project(tmp_path, {"test_clamp.py": _AT_THE_BOUND, "test_import_time.py": _IMPORT_TIME})
    proc = _run_table(project, [_pytest_row(flags, "if False:")], _ci_env(ci))
    assert _ledger_rows(proc.stdout) == {0: _EXACTLY}, proc.stdout + proc.stderr
    assert proc.returncode == 0


_IN_A_CLASS_WITH_IDS = (
    "import pytest\n\nfrom calc import clamp, label\n\n\nclass TestClamp:\n"
    "    @pytest.mark.parametrize('x', [9], ids=label)\n"
    "    def test_clamp_at_the_bound(self, x):\n        assert clamp(x, 5) == 5\n"
)


@pytest.mark.parametrize("ci", [False, True], ids=["no-ci", "ci"])
@pytest.mark.parametrize("flags", ["-q --tb=no -n 2", "-vv --tb=no -n 2", "-qq --tb=no -n 2", "-qq -n 2"])
def test_a_class_pytest_cannot_collect_is_no_kill(tmp_path, flags, ci):
    """A parametrize `ids` function that raises stops pytest collecting the
    class, which its short summary lists as `ERROR <path>::TestClamp`. Read as
    a test's setup error for its `::` id, it counted as a failure, and under
    `-qq` it kept the short summary from reading as one that lists collection
    errors only: a kill, by a test of another name or with others."""
    pytest.importorskip("xdist")
    project = _pytest_project(tmp_path, {"test_clamp.py": _IN_A_CLASS_WITH_IDS, "test_other.py": _OTHER})
    (project / "calc.py").write_text(
        _CLAMP + "\n\ndef label(x):\n    return f'x{x}'\n", encoding="utf-8", newline="\n"
    )
    row = _pytest_row(flags, "if x > hi:")
    row.update(anchor="return f'x{x}'", replacement="return x.name")
    proc = _run_table(project, [row], _ci_env(ci))
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


_SETUP_ERROR_IN_A_CLASS = (
    "import pytest\nfrom calc import clamp\n\n\n@pytest.fixture\ndef bound():\n"
    "    if clamp(9, 5) != 5:\n        raise RuntimeError('bound')\n    return 5\n\n\n"
    "class TestClamp:\n    def test_clamp_at_the_bound(self, bound):\n        assert bound == 5\n"
)


@pytest.mark.parametrize("flags", ["-q --tb=no -n 2", "-qq --tb=no -n 2"])
def test_a_setup_error_of_a_test_in_a_class_still_kills(tmp_path, flags):
    """The twin: a test in a class whose fixture raises is listed as `ERROR
    <path>::TestClamp::test_clamp_at_the_bound`, an id that ends at the test,
    and it still kills. Read as a class for the capital letter inside its id,
    it read 0 failed."""
    pytest.importorskip("xdist")
    project = _pytest_project(tmp_path, {"test_clamp.py": _SETUP_ERROR_IN_A_CLASS, "test_other.py": _OTHER})
    proc = _run_table(project, [_pytest_row(flags, "if False:")], _ci_env(False))
    assert _ledger_rows(proc.stdout)[0][0].startswith("KILLED"), proc.stdout + proc.stderr
    assert proc.returncode == 0


def _two_runs_project(tmp_path: Path) -> Path:
    """tests_a and tests_c each hold a module that fails to collect under the
    mutant, and tests_b the row's test, whose fixture raises under it."""
    project = _pytest_project(tmp_path, {})
    for folder, body in (("tests_a", _IMPORT_TIME), ("tests_b", _SETUP_ERROR_KILL), ("tests_c", _IMPORT_TIME)):
        (project / folder).mkdir()
        (project / folder / "test_mod.py").write_text(body, encoding="utf-8", newline="\n")
        (project / folder / "test_other.py").write_text(
            _OTHER.replace("test_other", f"test_other_{folder}"), encoding="utf-8", newline="\n"
        )
    return project


@pytest.mark.parametrize("ci", [False, True], ids=["no-ci", "ci"])
@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        ("-q -rN -n 2 tests_a", "-q --tb=no -n 2 tests_c", ("MISATTRIBUTED", _ZERO_FAILED)),
        ("-q --tb=no -rN tests_a", "-q --tb=no -n 2 tests_c", ("MISATTRIBUTED", _ZERO_FAILED)),
        ("-qq tests_a", "-q tests_b", _EXACTLY),
        ("-q tests_a", "-qq tests_b", _UNPARSEABLE),
        ("-qq tests_a", "-qq tests_b", _UNPARSEABLE),
        ("-q -n 2 tests_a", "-q -n 2 tests_b", _EXACTLY),
        ("-q -rN -n 2 tests_a", "-q -rN -n 2 tests_b", _EXACTLY),
    ],
    ids=[
        "disjoint-signs",
        "disjoint-signs-no-xdist",
        "qq-then-q",
        "q-then-qq",
        "qq-then-qq",
        "same-signs",
        "same-signs-no-summary",
    ],
)
def test_two_pytest_runs_count_their_own_collection_errors(tmp_path, first, second, expected, ci):
    """A command that runs pytest twice had its collection errors counted once
    across both runs, by the sign of them that showed the most. When the two
    runs' flags print different signs (only the `ERROR collecting` header, only
    `Interrupted:`, only the short summary entry), one error stood as a
    failure, a kill by a test of another name. A `-qq` run, which prints no
    stats line, had its collection error taken off the other run's kill, or its
    stop read as the whole command's, so the kill read 0 failed. Each run's
    collection errors now come off its own stats line, and a `-qq` run that
    lists a test leaves the count unknown. The last two cases are the twins:
    two runs that print the same signs were already read right, the second run
    included when it collects every module, so none of the first run's errors
    is taken off its kill."""
    if "-n" in first + second:
        pytest.importorskip("xdist")
    project = _two_runs_project(tmp_path)
    run = f'"{sys.executable}" -m pytest -p no:cacheprovider'
    row = _pytest_row("-q", "if False:")
    # `||`, which cmd.exe reads as bash does: the second run starts only when the first fails.
    row["command"] = f"{run} {first} || {run} {second}"
    proc = _run_table(project, [row], _ci_env(ci))
    assert _ledger_rows(proc.stdout) == {0: expected}, proc.stdout + proc.stderr


@pytest.mark.parametrize(
    "capture",
    ["node-spec-one-of-two", "node-spec-alone", "node-tap-one-of-two", "node20-tap-alone", "node20-spec-one-of-two"],
)
def test_a_test_file_node_cannot_load_is_no_kill(tmp_path, capture):
    """Node's test runner reports a test file it cannot load as a failed test
    named after the file, counted in its `fail N`, so the row read
    `MISATTRIBUTED` as a missing name, which the gate reads as another test's
    kill. That test, located at the file's line 1, column 1, no longer counts:
    the row reads 0 failed."""
    project = _project(tmp_path)
    _custom_checker(project, LOAD_FAILURE_CHECKER)
    (project / "capture.txt").write_bytes((LOAD_FAILURES / f"{capture}.txt").read_bytes())
    proc = _run_table(project, [_row(expect_red="clamp at the bound")])
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


@pytest.mark.parametrize(
    ("capture", "expect_red"),
    [
        ("node-spec-kill-beside-load-failure", "clamp at the bound"),
        ("node-tap-kill-beside-load-failure", "clamp at the bound"),
        ("node-spec-test-named-after-a-file", "calc.mjs"),
    ],
)
def test_a_node_kill_beside_a_load_failure_is_one_kill(tmp_path, capture, expect_red):
    """A kill beside a test file Node could not load read `KILLED+others`
    among 2 failures. The last capture is the twin: a failing test the file
    declares under a file's name, `calc.mjs`, is located where it is declared,
    so it still counts as the kill."""
    project = _project(tmp_path)
    _custom_checker(project, LOAD_FAILURE_CHECKER)
    (project / "capture.txt").write_bytes((LOAD_FAILURES / f"{capture}.txt").read_bytes())
    proc = _run_table(project, [_row(expect_red=expect_red)])
    assert _ledger_rows(proc.stdout) == {0: ("KILLED", f"exactly {expect_red!r} went red")}, (
        proc.stdout + proc.stderr
    )
    assert proc.returncode == 0


@pytest.mark.parametrize(
    "capture",
    [
        "node-spec-exits-after-its-tests-pass",
        "node-tap-exits-after-its-tests-pass",
        "node-spec-exits-after-a-skipped-test",
    ],
)
def test_a_node_test_file_that_exits_non_zero_after_its_tests_pass_reads_0_failed(tmp_path, capture):
    """Node reports a test file whose tests pass and whose process then exits
    non-zero the same way, a failed test named after the file at its line 1,
    column 1. No test went red, so the row reads 0 failed, a harness error,
    where it read as a kill by a test of another name. The last capture is
    the twin of a pass: the row's test is skipped, and no test went red
    either (a second review of #179's fix, below)."""
    project = _project(tmp_path)
    _custom_checker(project, LOAD_FAILURE_CHECKER)
    (project / "capture.txt").write_bytes((LOAD_FAILURES / f"{capture}.txt").read_bytes())
    proc = _run_table(project, [_row(expect_red="clamp at the bound")])
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


@pytest.mark.skipif(shutil.which("node") is None, reason="node not on PATH")
@pytest.mark.parametrize(
    ("anchor", "replacement"),
    [
        ("LIMIT = 5;", "LIMIT = = 5;"),
        ("export const FLAG = 'on';", "export const FLAG = 'on';\nprocess.exitCode = 1;"),
    ],
    ids=["cannot-load", "exits-non-zero"],
)
def test_real_node_test_runner_file_failure_is_no_kill(tmp_path, anchor, replacement):
    """The real `node --test`, with whatever reporter this Node defaults to,
    over a test file that cannot load under the mutant, or whose process exits
    non-zero after its tests pass, beside a passing one."""
    (tmp_path / "code.mjs").write_text(
        "export const LIMIT = 5;\nexport const FLAG = 'on';\n", encoding="utf-8", newline="\n"
    )
    (tmp_path / "check.test.mjs").write_text(NODE_TEST_FILE, encoding="utf-8", newline="\n")
    (tmp_path / "other.test.mjs").write_text(
        "import { test } from 'node:test';\ntest('other passes', () => {});\n", encoding="utf-8", newline="\n"
    )
    row = {
        "file": "code.mjs",
        "anchor": anchor,
        "replacement": replacement,
        "command": "node --test check.test.mjs other.test.mjs",
        "expect_red": "limit is pinned",
    }
    proc = _run_table(tmp_path, [row])
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


_FAKE_CARGO = (
    "import sys\nsys.path.insert(0, '.')\nfrom calc import clamp\n"
    "if clamp(9, 5) == 5:\n    raise SystemExit(0)\n"
    "print('test tests::clamp_at_the_bound ... FAILED')\n"
    "print('test result: FAILED. 1 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out')\n"
    "raise SystemExit(101)\n"
)


def test_a_count_another_runner_prints_after_pytest_is_still_read(tmp_path):
    """The twin: pytest passes, then a runner whose count only the fallback
    shapes read fails. Its count lies outside pytest's report, so it is still
    read: a rule that read no fallback shape once pytest ran read this kill 0
    failed."""
    project = _pytest_project(tmp_path, {"test_other.py": _OTHER})
    (project / "fake_cargo.py").write_text(_FAKE_CARGO, encoding="utf-8", newline="\n")
    row = _pytest_row("-q", "if False:", expect_red="clamp_at_the_bound")
    row["command"] += f' && "{sys.executable}" fake_cargo.py'
    proc = _run_table(project, [row])
    assert _ledger_rows(proc.stdout) == {0: ("KILLED", "exactly 'clamp_at_the_bound' went red")}, (
        proc.stdout + proc.stderr
    )
    assert proc.returncode == 0


# --- What a review of #179's fix found -----------------------------------------
#
# A parametrized test's id can hold `::` and a capital letter. A Node test file
# the command's own `timeout` interrupts is counted as cancelled, not failed. A
# Node test file's process can die during a test, which Node reports the way it
# reports a file that cannot load. An `=` rule that is not pytest's opened what
# was read as pytest's report. A `-qq` run's listing sat beside a `0 failed`
# that a later run or another runner printed.
#
# The Node captures (Node 24.21.0, local paths replaced with /home/dev/work):
#   node-spec-exits-during-a-test, node-tap-exits-during-a-test
#                       `node --test cli.test.mjs other.test.mjs`: the mutant
#                       (`args.length === 0` to `!== 0` in cli.mjs) makes the
#                       test `run reads its file` call `process.exit(2)`
#   node-spec-heap-runs-out-during-a-test, node-tap-heap-runs-out-during-a-test
#                       `node --max-old-space-size=64 --test walk.test.mjs`:
#                       the mutant (`if (depth > MAX_DEPTH) break;` to
#                       `if (false) break;` in walk.mjs) makes the test
#                       `depth guard fires` fill the heap
#   node-spec-load-failure-beside-an-exit
#                       `node --test cli.test.mjs loader.test.mjs`: the mutant
#                       (`MODE = 'strict'` to `'loose'` in mode.mjs) makes the
#                       test `run reads its file` call `process.exit(2)`, and
#                       loader.test.mjs fail an assert as it loads
#   node-spec-interrupted-beside-a-kill
#                       `timeout 5 node --test a.test.mjs b.test.mjs`: the
#                       mutant (`LIMIT = 5` to `6` in code.mjs) fails the test
#                       `limit is pinned` in a.test.mjs, and makes b.test.mjs
#                       loop until the timeout stops node

_NEVER_APPEARS = (
    "red, but {!r} never appears beside a failure token - whatever failed, it was not the observer this row claims"
)
_NAMED_PARAMETER = (
    "import pytest\nfrom calc import clamp\n\n\n@pytest.fixture\ndef bound():\n"
    "    if clamp(9, 5) != 5:\n        raise RuntimeError('bound')\n    return 5\n\n\n"
    "@pytest.mark.parametrize('name', ['App::Models::User'])\n"
    "def test_clamp_at_the_bound(bound, name):\n    assert bound == 5\n"
)


@pytest.mark.parametrize("ci", [False, True], ids=["no-ci", "ci"])
@pytest.mark.parametrize("flags", ["-q", "-q --tb=no -n 2", "-qq -n 2"])
def test_a_setup_error_of_a_test_whose_parameter_holds_a_class_path_still_kills(tmp_path, flags, ci):
    """The twin of the class rule at a parametrized id: pytest lists the kill
    as `ERROR <path>::test_clamp_at_the_bound[App::Models::User]`, and the part
    after its last `::`, `User]`, starts with a capital letter. Read as a class
    pytest could not collect, the kill came off the stats line's `1 error` and
    read 0 failed, a row that cannot run."""
    if "-n" in flags:
        pytest.importorskip("xdist")
    project = _pytest_project(tmp_path, {"test_names.py": _NAMED_PARAMETER, "test_other.py": _OTHER})
    proc = _run_table(project, [_pytest_row(flags, "if False:")], _ci_env(ci))
    assert _ledger_rows(proc.stdout)[0][0].startswith("KILLED"), proc.stdout + proc.stderr
    assert proc.returncode == 0


def test_a_node_kill_beside_a_file_the_command_interrupts_is_one_kill(tmp_path):
    """A `timeout` around `node --test` stops a file the mutant makes loop.
    Node counts that file as cancelled, not in `fail N`, though it reports the
    file's own test failed at its line 1, column 1. Taken off `fail 1`, which
    counted only the row's kill, it made the kill read 0 failed, a row that
    cannot run."""
    project = _project(tmp_path)
    _custom_checker(project, LOAD_FAILURE_CHECKER)
    (project / "capture.txt").write_bytes((LOAD_FAILURES / "node-spec-interrupted-beside-a-kill.txt").read_bytes())
    proc = _run_table(project, [_row(expect_red="limit is pinned")])
    assert _ledger_rows(proc.stdout) == {0: ("KILLED", "exactly 'limit is pinned' went red")}, (
        proc.stdout + proc.stderr
    )
    assert proc.returncode == 0


@pytest.mark.parametrize(
    ("capture", "expect_red"),
    [
        ("node-spec-exits-during-a-test", "run reads its file"),
        ("node-tap-exits-during-a-test", "run reads its file"),
        ("node-spec-heap-runs-out-during-a-test", "depth guard fires"),
        ("node-tap-heap-runs-out-during-a-test", "depth guard fires"),
        ("node-spec-load-failure-beside-an-exit", "run reads its file"),
    ],
)
def test_a_node_test_file_whose_process_dies_during_a_test_reads_as_a_kill(tmp_path, capture, expect_red):
    """A process that dies during a test (an exit the mutant makes the test
    reach, a heap the test fills) never reports that test, and Node reports
    its file as it reports one that cannot load. Taken off the count, it read
    0 failed, a row that cannot run, though the row's own test went red. Node
    printed no load error for it, so it counts: the row reads as a kill whose
    name never appears. In the last capture another file fails to load, and
    only that file's test comes off the count."""
    project = _project(tmp_path)
    _custom_checker(project, LOAD_FAILURE_CHECKER)
    (project / "capture.txt").write_bytes((LOAD_FAILURES / f"{capture}.txt").read_bytes())
    proc = _run_table(project, [_row(expect_red=expect_red)])
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _NEVER_APPEARS.format(expect_red))}, (
        proc.stdout + proc.stderr
    )
    assert proc.returncode == 1


@pytest.mark.skipif(shutil.which("node") is None, reason="node not on PATH")
def test_real_node_test_file_that_exits_during_a_test_reads_as_a_kill(tmp_path):
    """The real `node --test`, with whatever reporter this Node defaults to,
    over a test file whose test reaches `process.exit(2)` under the mutant,
    beside a passing one."""
    (tmp_path / "cli.mjs").write_text(
        "export function run(args) {\n  if (args.length === 0) {\n    process.exit(2);\n  }\n"
        "  return `read ${args[0]}`;\n}\n",
        encoding="utf-8",
        newline="\n",
    )
    (tmp_path / "cli.test.mjs").write_text(
        "import { test } from 'node:test';\nimport assert from 'node:assert/strict';\n"
        "import { run } from './cli.mjs';\n"
        "test('run reads its file', () => { assert.equal(run(['a.txt']), 'read a.txt'); });\n",
        encoding="utf-8",
        newline="\n",
    )
    (tmp_path / "other.test.mjs").write_text(
        "import { test } from 'node:test';\ntest('other passes', () => {});\n", encoding="utf-8", newline="\n"
    )
    row = {
        "file": "cli.mjs",
        "anchor": "if (args.length === 0) {",
        "replacement": "if (args.length !== 0) {",
        "command": "node --test cli.test.mjs other.test.mjs",
        "expect_red": "run reads its file",
    }
    proc = _run_table(tmp_path, [row])
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _NEVER_APPEARS.format("run reads its file"))}, (
        proc.stdout + proc.stderr
    )
    assert proc.returncode == 1


# A Node run whose one test passes and prints a banner, as `console.log` writes it.
_FAKE_NODE = (
    "import sys\n"
    "sys.stdout.buffer.write('\\u2714 other passes (0.4ms)\\n=== fixtures seeded ===\\n"
    "\\u2139 tests 1\\n\\u2139 pass 1\\n\\u2139 fail 0\\n'.encode('utf-8'))\n"
)


@pytest.mark.parametrize("before", ["a-banner", "node-prints-a-banner", "pytest-then-a-banner"])
def test_a_rule_pytest_did_not_print_hides_no_count(tmp_path, before):
    """Any `=` rule with text in it opened what was read as pytest's report,
    with no pytest run at all, so no count after it was read: a script's
    `===== rust =====` before cargo's count, or `=== fixtures seeded ===` that
    a passing Node test prints, made cargo's kill read 0 failed or lose its
    count. Only the rules of pytest's own sections open its report now."""
    project = _pytest_project(tmp_path, {"test_other.py": _OTHER})
    (project / "fake_cargo.py").write_text(_FAKE_CARGO, encoding="utf-8", newline="\n")
    (project / "banner.py").write_text("print('===== rust =====')\n", encoding="utf-8", newline="\n")
    (project / "fake_node.py").write_text(_FAKE_NODE, encoding="utf-8", newline="\n")
    run = f'"{sys.executable}"'
    first = {
        "a-banner": f"{run} banner.py",
        "node-prints-a-banner": f"{run} fake_node.py",
        "pytest-then-a-banner": f"{run} -m pytest -q -p no:cacheprovider tests && {run} banner.py",
    }[before]
    row = _pytest_row("-q", "if False:", expect_red="clamp_at_the_bound")
    row["command"] = f"{first} && {run} fake_cargo.py"
    proc = _run_table(project, [row])
    assert _ledger_rows(proc.stdout) == {0: ("KILLED", "exactly 'clamp_at_the_bound' went red")}, (
        proc.stdout + proc.stderr
    )
    assert proc.returncode == 0


@pytest.mark.parametrize(
    "body",
    [
        "def test_other():\n    print('batch: 2 failed')\n",
        "import warnings\n\n\ndef test_other():\n    warnings.warn('retry 3 failed')\n",
    ],
    ids=["passes-section", "warnings-section"],
)
def test_a_count_pytest_quotes_before_another_runner_is_not_read(tmp_path, body):
    """The twin: a passing test's output, which `-rA` quotes in pytest's
    PASSES section, and its warning, which the warnings summary quotes, open
    pytest's report when no failure section comes first, so neither count is
    read before cargo's."""
    project = _pytest_project(tmp_path, {"test_other.py": body})
    (project / "fake_cargo.py").write_text(_FAKE_CARGO, encoding="utf-8", newline="\n")
    row = _pytest_row("-q -rA", "if False:", expect_red="clamp_at_the_bound")
    row["command"] += f' && "{sys.executable}" fake_cargo.py'
    proc = _run_table(project, [row])
    assert _ledger_rows(proc.stdout) == {0: ("KILLED", "exactly 'clamp_at_the_bound' went red")}, (
        proc.stdout + proc.stderr
    )
    assert proc.returncode == 0


# Runs pytest once for each argument, in turn, and exits with the worst code,
# as `;` and `exit $((a|b))` would in bash, but under cmd.exe too.
_RUN_EACH = (
    "import subprocess\nimport sys\n\n"
    "codes = [\n"
    "    subprocess.call([sys.executable, '-m', 'pytest', '-p', 'no:cacheprovider', *flags.split()])\n"
    "    for flags in sys.argv[1:]\n"
    "]\n"
    "sys.exit(max(codes))\n"
)
_PASSING_CARGO = (
    "print('running 3 tests')\n"
    "print('test result: ok. 3 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s')\n"
)


@pytest.mark.parametrize("ci", [False, True], ids=["no-ci", "ci"])
@pytest.mark.parametrize("kill", [_AT_THE_BOUND, _SETUP_ERROR_KILL], ids=["assert", "setup-error"])
@pytest.mark.parametrize(
    "command",
    [
        'run_each.py "-qq tests_b" "-q tests_c"',
        'run_each.py "-qq -n 2 tests_b" "-q -n 2 tests_c"',
        "passing_cargo.py && {pytest} -qq tests_b",
    ],
    ids=["qq-then-passing-q", "qq-then-passing-q-xdist", "passing-cargo-then-qq"],
)
def test_a_qq_run_that_lists_a_kill_leaves_the_count_unknown(tmp_path, command, kill, ci):
    """A `-qq` run prints no stats line, so no count holds the kill it lists.
    A passing `-q` run after it prints no `test session starts` and no report
    rule, so the `-qq` run's listing was read as the `-q` run's and dropped at
    its `1 passed`, and a `0 failed` another runner printed was taken for the
    count: both read the kill 0 failed, a row that cannot run. A `-q` run's
    progress line now opens a run of its own, and a `-qq` run that lists a
    test leaves the count unknown whatever else the command printed."""
    if "-n" in command:
        pytest.importorskip("xdist")
    project = _pytest_project(tmp_path, {})
    for folder, body in (("tests_b", kill), ("tests_c", _OTHER)):
        (project / folder).mkdir()
        (project / folder / f"test_{folder}.py").write_text(body, encoding="utf-8", newline="\n")
    (project / "run_each.py").write_text(_RUN_EACH, encoding="utf-8", newline="\n")
    (project / "passing_cargo.py").write_text(_PASSING_CARGO, encoding="utf-8", newline="\n")
    run = f'"{sys.executable}"'
    row = _pytest_row("-q", "if False:")
    row["command"] = f"{run} " + command.format(pytest=f"{run} -m pytest -p no:cacheprovider")
    proc = _run_table(project, [row], _ci_env(ci))
    assert _ledger_rows(proc.stdout) == {0: _UNPARSEABLE}, proc.stdout + proc.stderr
    assert proc.returncode == 0


# --- What a second review of #179's fix found ----------------------------------
#
# A Node test file's own failed test came off `fail N` on evidence from other
# files: a test of another file whose name held the row's or matched it, a pass
# mark a test printed, a pass in an earlier run of the command, or the
# `Node.js v` line of an uncaught error a test's child process printed. Node
# prints all of one file's lines together, the files in the order of their
# paths and the file's own test last, so that test is now read only from the
# lines after the previous file test or run summary, with a load error only as
# the last of them. A top-level await that never settles stops a file loading
# too, and an interrupted file whose path holds ` (` was not seen as
# interrupted.
#
# The Node captures (Node 24.21.0, local paths replaced with /home/dev/work),
# each from the spec reporter (node-spec-*) and with `--test-reporter=tap`
# (node-tap-*). Unless it says otherwise, the mutant (`args.length === 0` to
# `!== 0` in cli.mjs) makes the test `run reads its file` in cli.test.mjs call
# `process.exit(2)`:
#   *-exits-beside-a-pass-of-the-same-name
#                       `node --test cli.test.mjs config.test.mjs`: a test of
#                       config.test.mjs, also named `run reads its file`, passes
#   *-exits-after-a-pass-of-a-longer-name
#                       `node --test api.test.mjs cli.test.mjs`: a test of
#                       api.test.mjs, `run reads its file twice`, passes
#   node-spec-exits-after-a-printed-pass-mark
#                       `node --test checklist.test.mjs cli.test.mjs`: a test of
#                       checklist.test.mjs prints `✔ run reads its file`
#   *-runs-twice-after-a-pass-of-the-same-name
#                       `node --test config.test.mjs && node --test cli.test.mjs`
#   *-exits-after-a-child-process-crash
#                       `node --test bin.test.mjs cli.test.mjs`: a test of
#                       bin.test.mjs runs `node bin.mjs --strict` and passes
#                       when it throws, and that child prints its uncaught error
#   *-exits-after-its-child-process-crash
#                       `node --test cli.test.mjs`, with both tests in it
#   *-exits-during-a-test-beside-a-kill
#                       `node --test a.test.mjs b.test.mjs`: the mutant
#                       (`LIMIT = 5` to `6` in limit.mjs) fails `limit is
#                       pinned` in a.test.mjs and makes a test of b.test.mjs
#                       call `process.exit(2)`
#   *-top-level-await-never-settles
#                       `node --test store.test.mjs other.test.mjs`: the mutant
#                       (`READY = true` to `false` in db.mjs) leaves pending the
#                       promise store.test.mjs awaits at its top level
#   *-imported-top-level-await-never-settles
#                       the same, with the await at the top level of db.mjs,
#                       which store.test.mjs imports, for an event the mutant
#                       renames
#   node-spec-interrupted-in-a-folder-with-parens
#                       node-spec-interrupted-beside-a-kill, with both test
#                       files in a folder `t (1)`
#   node-spec-interrupted-after-a-pass-in-a-folder-with-parens
#   node-spec-interrupted-after-a-pass-under-a-root-with-parens
#   node-spec-interrupted-after-a-pass
#                       `timeout 5 node --test <a.test.mjs> <b.test.mjs>`: the
#                       mutant (`CAP = 10` to `11` in code.mjs) fails `cap
#                       holds`, passes `limit is pinned` in a.test.mjs and makes
#                       b.test.mjs loop until the timeout stops node, the files
#                       in `t (1)/`, named by their absolute paths under
#                       `/home/dev/work/Their Work (3)/app` (as Node 20 names
#                       them), and in `t1/`
#   node-spec-exits-after-a-skipped-test
#                       `node --test skip.test.mjs`: the file skips its one
#                       test, `clamp at the bound`, and sets
#                       `process.exitCode = 1`


@pytest.mark.parametrize(
    "capture",
    [
        "node-spec-exits-beside-a-pass-of-the-same-name",
        "node-tap-exits-beside-a-pass-of-the-same-name",
        "node-spec-exits-after-a-printed-pass-mark",
        "node-spec-runs-twice-after-a-pass-of-the-same-name",
        "node-tap-runs-twice-after-a-pass-of-the-same-name",
    ],
)
def test_a_node_test_file_that_dies_beside_a_pass_from_elsewhere_reads_as_a_kill(tmp_path, capture):
    """The row's test counted as reported, and the dying file's own test came
    off the count, when any test anywhere in the output passed under a name
    that held the row's: another file's test of the same name or of a longer
    one, a pass mark a test printed, or a pass in an earlier run of the
    command. The kill read 0 failed, a row that cannot run. Only a pass with
    the duration Node adds, after the previous file test or run summary, takes
    that test off now: the row reads as a kill whose name never appears. That
    pass named the row's test exactly then; it names a test whose name holds
    the row's since #186, so the captures of a longer name's pass read 0
    failed again (`test_a_pass_of_a_test_whose_name_holds_the_row_s_takes_the_
    file_s_test_off`)."""
    project = _project(tmp_path)
    _custom_checker(project, LOAD_FAILURE_CHECKER)
    (project / "capture.txt").write_bytes((LOAD_FAILURES / f"{capture}.txt").read_bytes())
    proc = _run_table(project, [_row(expect_red="run reads its file")])
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _NEVER_APPEARS.format("run reads its file"))}, (
        proc.stdout + proc.stderr
    )
    assert proc.returncode == 1


@pytest.mark.parametrize(
    "capture",
    [
        "node-spec-exits-after-a-child-process-crash",
        "node-tap-exits-after-a-child-process-crash",
        "node-spec-exits-after-its-child-process-crash",
        "node-tap-exits-after-its-child-process-crash",
    ],
)
def test_a_node_test_file_that_dies_after_a_child_process_crash_reads_as_a_kill(tmp_path, capture):
    """A test that checks a CLI crashes runs it as a child process, whose
    uncaught error, its `Node.js v24.21.0` line included, Node prints among the
    lines of the test's file. Counted as a load error wherever it stood, it
    took the dying file's test off the count, and the kill read 0 failed. Such
    an error counts as the file's own now only as the last thing Node prints
    for the file, directly above its test, as each capture of a file that
    cannot load has it."""
    project = _project(tmp_path)
    _custom_checker(project, LOAD_FAILURE_CHECKER)
    (project / "capture.txt").write_bytes((LOAD_FAILURES / f"{capture}.txt").read_bytes())
    proc = _run_table(project, [_row(expect_red="run reads its file")])
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _NEVER_APPEARS.format("run reads its file"))}, (
        proc.stdout + proc.stderr
    )
    assert proc.returncode == 1


@pytest.mark.parametrize(
    "capture",
    [
        "node-spec-top-level-await-never-settles",
        "node-tap-top-level-await-never-settles",
        "node-spec-imported-top-level-await-never-settles",
        "node-tap-imported-top-level-await-never-settles",
    ],
)
def test_a_node_test_file_whose_top_level_await_never_settles_is_no_kill(tmp_path, capture):
    """A top-level await the mutant leaves pending, in the test file or in a
    module it imports, stops the file loading: no test in it runs, and Node
    prints a warning in place of an error, exits the file with code 13 and
    reports it failed. With no `Node.js v` line, it read as a kill whose name
    never appears; it now reads 0 failed, as a file Node cannot load does."""
    project = _project(tmp_path)
    _custom_checker(project, LOAD_FAILURE_CHECKER)
    (project / "capture.txt").write_bytes((LOAD_FAILURES / f"{capture}.txt").read_bytes())
    proc = _run_table(project, [_row(expect_red="store opens")])
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


@pytest.mark.parametrize(
    ("capture", "expected"),
    [
        ("node-spec-interrupted-in-a-folder-with-parens", ("KILLED", "exactly 'limit is pinned' went red")),
        (
            "node-spec-interrupted-after-a-pass-in-a-folder-with-parens",
            ("MISATTRIBUTED", _NEVER_APPEARS.format("limit is pinned")),
        ),
        (
            "node-spec-interrupted-after-a-pass-under-a-root-with-parens",
            ("MISATTRIBUTED", _NEVER_APPEARS.format("limit is pinned")),
        ),
        ("node-spec-interrupted-after-a-pass", ("MISATTRIBUTED", _NEVER_APPEARS.format("limit is pinned"))),
    ],
)
def test_a_node_file_interrupted_under_a_path_that_holds_a_paren_is_never_taken_off(tmp_path, capture, expected):
    """Node lists a file it interrupts as `⚠ <path> (<path>:1:1)`. A path that
    holds ` (` was split at its own ` (`, so the file was not seen as
    interrupted, and its test, which `fail N` does not count, came off the
    count: each capture read 0 failed. The last capture is the twin, with no
    ` (` in its paths, which read right already."""
    project = _project(tmp_path)
    _custom_checker(project, LOAD_FAILURE_CHECKER)
    (project / "capture.txt").write_bytes((LOAD_FAILURES / f"{capture}.txt").read_bytes())
    proc = _run_table(project, [_row(expect_red="limit is pinned")])
    assert _ledger_rows(proc.stdout) == {0: expected}, proc.stdout + proc.stderr


@pytest.mark.parametrize(
    "capture", ["node-spec-exits-during-a-test-beside-a-kill", "node-tap-exits-during-a-test-beside-a-kill"]
)
def test_a_node_test_file_that_dies_beside_another_file_s_kill_is_one_more_red(tmp_path, capture):
    """Node reports no failed test of a file's own when one of the file's tests
    failed, so a failure listed above a file's test is another file's. The
    row's kill in a.test.mjs took b.test.mjs's test, whose process died during
    a test, off the count, and the row read exactly one red. It reads as the
    kill among 2 failures now."""
    project = _project(tmp_path)
    _custom_checker(project, LOAD_FAILURE_CHECKER)
    (project / "capture.txt").write_bytes((LOAD_FAILURES / f"{capture}.txt").read_bytes())
    proc = _run_table(project, [_row(expect_red="limit is pinned")])
    assert _ledger_rows(proc.stdout) == {0: ("KILLED+others", "'limit is pinned' went red among 2 failures")}, (
        proc.stdout + proc.stderr
    )
    assert proc.returncode == 0


_CLI = (
    "export function run(args) {\n  if (args.length === 0) {\n    console.error('usage: cli <file>');\n"
    "    process.exit(2);\n  }\n  return `read ${args[0]}`;\n}\n"
)
_RUN_READS_ITS_FILE = "test('run reads its file', () => { assert.equal(run(['a.txt']), 'read a.txt'); });\n"
_CLI_TEST = (
    "import { test } from 'node:test';\nimport assert from 'node:assert/strict';\nimport { run } from './cli.mjs';\n"
    + _RUN_READS_ITS_FILE
)
_BIN = (
    "import { run } from './cli.mjs';\n"
    "if (process.argv[2] === '--strict') throw new Error('strict mode needs a file');\n"
    "console.log(run(process.argv.slice(2)));\n"
)
_BIN_TEST = (
    "import { test } from 'node:test';\nimport assert from 'node:assert/strict';\n"
    "import { execFileSync } from 'node:child_process';\nimport { run } from './cli.mjs';\n"
    "test('the bin refuses --strict', () => {\n"
    "  assert.throws(() => execFileSync(process.execPath, ['bin.mjs', '--strict']));\n});\n"
)
_CLI_ROW = {
    "file": "cli.mjs",
    "anchor": "if (args.length === 0) {",
    "replacement": "if (args.length !== 0) {",
    "expect_red": "run reads its file",
}
_STORE_ROW = {"file": "db.mjs", "anchor": "READY = true;", "replacement": "READY = false;", "expect_red": "store opens"}
_REAL_NODE_FILES = {
    "a-pass-of-the-same-name": (
        {
            "cli.mjs": _CLI,
            "cli.test.mjs": _CLI_TEST,
            "config.test.mjs": "import { test } from 'node:test';\ntest('run reads its file', () => {});\n",
        },
        "cli.test.mjs config.test.mjs",
        _CLI_ROW,
    ),
    "a-child-process-crash": (
        {"cli.mjs": _CLI, "cli.test.mjs": _CLI_TEST, "bin.mjs": _BIN, "bin.test.mjs": _BIN_TEST},
        "bin.test.mjs cli.test.mjs",
        _CLI_ROW,
    ),
    "its-child-process-crash": (
        {"cli.mjs": _CLI, "cli.test.mjs": _BIN_TEST + _RUN_READS_ITS_FILE, "bin.mjs": _BIN},
        "cli.test.mjs",
        _CLI_ROW,
    ),
    "a-top-level-await": (
        {
            "db.mjs": "export const READY = true;\nexport function connect() {\n"
            "  return new Promise((resolve) => { if (READY) resolve('db'); });\n}\n",
            "store.test.mjs": "import { test } from 'node:test';\nimport assert from 'node:assert/strict';\n"
            "import { connect } from './db.mjs';\nconst db = await connect();\n"
            "test('store opens', () => { assert.equal(db, 'db'); });\n",
            "other.test.mjs": "import { test } from 'node:test';\ntest('other passes', () => {});\n",
        },
        "store.test.mjs other.test.mjs",
        _STORE_ROW,
    ),
}


@pytest.mark.skipif(shutil.which("node") is None, reason="node not on PATH")
@pytest.mark.parametrize("reporter", ["spec", "tap"])
@pytest.mark.parametrize("case", list(_REAL_NODE_FILES))
def test_real_node_test_file_is_read_by_its_own_lines(tmp_path, case, reporter):
    """The real `node --test`, with each reporter: a file whose test reaches
    `process.exit(2)` under the mutant, beside a pass of the same name in
    another file or after a crash of a test's child process, reads as a kill,
    and a file whose top-level await the mutant leaves pending reads 0
    failed."""
    files, paths, row = _REAL_NODE_FILES[case]
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8", newline="\n")
    row = dict(row, command=f"node --test --test-reporter={reporter} {paths}")
    proc = _run_table(tmp_path, [row])
    detail = _ZERO_FAILED if case == "a-top-level-await" else _NEVER_APPEARS.format(row["expect_red"])
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", detail)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


# --- What a review of #185 found (issue #186) ----------------------------------
#
# A Node test file's own failed test is read from the lines Node printed for
# the file, and five shapes of output misread those lines. A task runner that
# runs `node --test` in several packages at once interleaves their lines, so
# another package's lines or run summary landed among the file's. The row's
# test was matched by its exact name, where the kill path matches the name the
# row gives anywhere in a line. Only the first file test of a name was read.
# The TAP reporter escapes `#` and `\` in a name, and names a file outside the
# folder node runs in by a relative path while it locates it absolutely.
#
# The captures (Node 24.21.0, local paths replaced with /home/dev/work), each
# from the spec reporter (node-spec-*) and with `--test-reporter=tap`
# (node-tap-*):
#   pnpm-node-*-exits-after-a-pass-interleaved
#                       pnpm 9.15.9, `pnpm -r test` over two packages: the
#                       test `clamp at the bound` passes in the guard package,
#                       then a timer the mutant adds calls `process.exit(1)`,
#                       and the other package's tests and run summary land
#                       between that pass and the guard file's test
#   pnpm-node-*-load-failure-interleaved
#                       the same command: the mutant (`LIMIT <= 5` to
#                       `LIMIT < 5`) makes clamp.mjs throw as it loads, and
#                       the other package's lines land between the error's
#                       `Node.js v24.21.0` line and the guard file's test (in
#                       15 of 40 runs under the spec reporter, 7 of 40 under
#                       TAP; in the others they land elsewhere)
#   pnpm-node-*-exits-during-a-test-interleaved
#                       the twin: the mutant makes `clamp at the bound` call
#                       `process.exit(1)` during the test
#   node-*-exits-after-a-tagged-pass
#                       `node --test clamp.test.mjs other.test.mjs`: the test
#                       `[P0] clamp at the bound` passes, then a timer the
#                       mutant adds calls `process.exit(1)`
#   node-*-exits-after-an-escaped-pass
#                       `node --test parse.test.mjs other.test.mjs`: the tests
#                       `strip drops a # comment` and `split cuts a path at
#                       each \` pass, then a timer calls `process.exit(1)`
#   node-*-load-failure-in-a-file-named-with-a-hash
#                       `node --test issue#12.test.mjs other.test.mjs`: the
#                       mutant (`if (x > hi) {` to `if (x > hi {`) stops
#                       issue#12.test.mjs loading
#   node-*-load-failure-outside-the-folder
#                       `node --test ../shared/clamp.test.mjs app.test.mjs`,
#                       run in app/: the same mutant stops the file outside
#                       app/ loading
#   npm-node-*-load-failure-in-two-workspaces
#                       `npm run test --workspaces` over two packages, each
#                       running `node --test test/index.test.mjs`: the same
#                       mutant, in a module both files import, stops both
#                       loading
#   node-*-async-activity-after-the-test-ends
#                       `node --test cache.test.mjs other.test.mjs`: the test
#                       `remember returns the value` passes, and a timer it
#                       started throws after it ends
#   node-*-exits-as-it-loads
#                       `node --test mode.test.mjs other.test.mjs`: the mutant
#                       (`MODE = 'strict'` to `'loose'`) makes mode.mjs call
#                       `process.exit(1)` at its top level
#
# And from the review of that fix:
#   pnpm-root-node-*-load-failure-interleaved
#                       `pnpm -r test` over two packages whose folders sit
#                       directly in the workspace's, so each line is behind
#                       `guard test: `, a prefix with no `/`: the mutant makes
#                       clamp.mjs throw as it loads, after a top-level await,
#                       and the other package's lines land between the error's
#                       `Node.js v24.21.0` line and the guard file's test
#   pnpm-root-node-*-exits-during-a-test-interleaved
#                       the twin: the mutant makes `clamp at the bound` call
#                       `process.exit(1)` during the test
#   node-*-load-failure-in-a-file-named-with-an-apostrophe
#                       `node --test "it's.test.mjs" other.test.mjs`: the
#                       mutant (`if (x > hi) {` to `if (x > hi {`) stops
#                       it's.test.mjs loading, and TAP writes its location in
#                       `"`
#   node-tap-load-failure-in-a-file-named-with-two-quote-marks
#                       the same for `say "it's".test.mjs`, located in
#                       backticks
#   node-tap-load-failure-in-a-file-named-with-three-quote-marks
#                       the same for a"b'c`d.test.mjs, located in `'` with its
#                       `'` written `\'`
#
# And from the review of the branch that holds both fixes:
#   node-*-async-activity-after-a-test-named-with-a-hash
#                       `node --test cache.test.mjs other.test.mjs`: the test
#                       `remember returns #1` passes, and a timer it started
#                       throws after it ends, which TAP reports as an error of
#                       `remember returns \#1`
#
# And from the review of the fix that named, in the gate's reference, a module
# that calls `process.exit` as its test file loads:
#   node-*-heap-runs-out-as-it-loads
#                       `node --max-old-space-size=64 --test walk.test.mjs
#                       other.test.mjs`: the mutant (`depth < 10` to
#                       `depth >= 0` in walk.mjs) makes the module's top-level
#                       loop fill the heap as the file loads
#   node-*-aborts-as-it-loads
#                       `node --test mode.test.mjs other.test.mjs`: the mutant
#                       (`MODE = 'strict'` to `'loose'`) makes mode.mjs call
#                       `process.abort()` at its top level


def _read_capture(tmp_path: Path, capture: str, expect_red: str):
    project = _project(tmp_path)
    _custom_checker(project, LOAD_FAILURE_CHECKER)
    (project / "capture.txt").write_bytes((LOAD_FAILURES / f"{capture}.txt").read_bytes())
    return _run_table(project, [_row(expect_red=expect_red)])


@pytest.mark.parametrize(
    ("capture", "zero_failed"),
    [
        ("pnpm-node-spec-exits-after-a-pass-interleaved", True),
        ("pnpm-node-tap-exits-after-a-pass-interleaved", True),
        ("pnpm-node-spec-load-failure-interleaved", True),
        ("pnpm-node-tap-load-failure-interleaved", True),
        ("pnpm-node-spec-exits-during-a-test-interleaved", False),
        ("pnpm-node-tap-exits-during-a-test-interleaved", False),
    ],
)
def test_a_node_file_test_is_read_from_its_own_package_s_lines_when_they_interleave(tmp_path, capture, zero_failed):
    """pnpm and turbo print each package's lines behind a prefix of its own as
    they come, so another package's lines landed among a file's: its run
    summary cut the lines the file's test is read from, and its lines stood
    between the file's load error and its test. A file that cannot load, or
    whose process exits after the row's test passes, read as a kill, in the
    runs where the lines landed there. The lines are now read per prefix. The
    twins: a process that exits during the row's test still reads as a kill."""
    proc = _read_capture(tmp_path, capture, "clamp at the bound")
    expected = _ZERO_FAILED if zero_failed else _NEVER_APPEARS.format("clamp at the bound")
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", expected)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


@pytest.mark.parametrize(
    ("capture", "zero_failed"),
    [
        ("pnpm-root-node-spec-load-failure-interleaved", True),
        ("pnpm-root-node-tap-load-failure-interleaved", True),
        ("pnpm-root-node-spec-exits-during-a-test-interleaved", False),
        ("pnpm-root-node-tap-exits-during-a-test-interleaved", False),
    ],
)
def test_a_pnpm_prefix_with_no_slash_is_read_as_one(tmp_path, capture, zero_failed):
    """pnpm's prefix is the package's folder relative to the folder pnpm runs
    in, and a package whose folder sits directly in it has a prefix with no
    `/`: `guard test: `. That prefix was never removed, so no line behind it
    was read as Node prints it, and a file that cannot load read as a kill in
    every run, its lines interleaved or not. A prefix pnpm announces with
    its `guard test$ node --test ...` line is now removed and read apart. The
    twins: a process that exits during the row's test still reads as a kill."""
    proc = _read_capture(tmp_path, capture, "clamp at the bound")
    expected = _ZERO_FAILED if zero_failed else _NEVER_APPEARS.format("clamp at the bound")
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", expected)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


@pytest.mark.parametrize(
    ("printed", "read"),
    [
        (
            ["Uncaught Error: boom", "guard test: ✖ guard.test.mjs"],
            ["Uncaught Error: boom", "guard test: ✖ guard.test.mjs"],
        ),
        (
            ["guard test$ node --test", "Uncaught Error: boom", "guard test: ✖ guard.test.mjs"],
            ["guard test$ node --test", "Uncaught Error: boom", "✖ guard.test.mjs"],
        ),
        ([". test$ node --test", ". test: ✖ guard.test.mjs"], [". test$ node --test", "✖ guard.test.mjs"]),
    ],
    ids=["never-announced", "announced", "the-folder-pnpm-runs-in"],
)
def test_a_prefix_with_no_slash_is_removed_only_when_pnpm_announced_it(printed, read):
    """A line of a test's own output can read `<word> <word>: `, as
    `Uncaught Error: boom` does, so a prefix with no `/` is removed only when
    pnpm announced it with `<package dir> <script>$ <command>`, `.` (the
    folder pnpm runs in) included."""
    spec = importlib.util.spec_from_file_location("mutate_check_prefix", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    lines, _ = module._output_tasks("\n".join(printed) + "\n")
    assert lines == read


@pytest.mark.parametrize(
    ("capture", "expect_red"),
    [
        ("node-spec-exits-after-a-tagged-pass", "clamp at the bound"),
        ("node-tap-exits-after-a-tagged-pass", "clamp at the bound"),
        ("node-spec-exits-after-a-pass-of-a-longer-name", "run reads its file"),
        ("node-tap-exits-after-a-pass-of-a-longer-name", "run reads its file"),
    ],
)
def test_a_pass_of_a_test_whose_name_holds_the_row_s_takes_the_file_s_test_off(tmp_path, capture, expect_red):
    """A row's `expect_red` names its test anywhere in a failure line, so a
    row may leave out the `[P0]` tag TEA puts in front of a name. The pass
    that takes a file's test off the count had to name the test exactly, so
    such a row read as a kill when its file exited after the test passed. It
    now takes any name that holds the row's `expect_red`. The last two
    captures are #179's: a pass of `run reads its file twice`, listed before a
    file that dies, now reads 0 failed as well, since the row's name names
    that test too, and a row that cannot run is measured again where a false
    kill would close its gap."""
    proc = _read_capture(tmp_path, capture, expect_red)
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


@pytest.mark.parametrize(
    "capture", ["npm-node-spec-load-failure-in-two-workspaces", "npm-node-tap-load-failure-in-two-workspaces"]
)
def test_each_node_file_test_of_one_name_is_read(tmp_path, capture):
    """Two workspaces each run `node --test test/index.test.mjs`, and a mutant
    in a module both import stops both files loading. File tests were tracked
    by name, so only the first run's was read, and the second's counted: the
    row read as a kill. Each file test is read now."""
    proc = _read_capture(tmp_path, capture, "api clamps at the bound")
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


@pytest.mark.parametrize(
    ("capture", "expect_red"),
    [
        ("node-tap-exits-after-an-escaped-pass", "strip drops a # comment"),
        ("node-tap-exits-after-an-escaped-pass", "split cuts a path at each \\"),
        ("node-tap-load-failure-in-a-file-named-with-a-hash", "clamp at the bound"),
        ("node-spec-exits-after-an-escaped-pass", "strip drops a # comment"),
        ("node-spec-exits-after-an-escaped-pass", "split cuts a path at each \\"),
        ("node-spec-load-failure-in-a-file-named-with-a-hash", "clamp at the bound"),
        # Each name as TAP writes it, the form a TAP kill is read by.
        ("node-tap-exits-after-an-escaped-pass", "strip drops a \\# comment"),
        ("node-tap-exits-after-an-escaped-pass", "split cuts a path at each \\\\"),
        ("node-tap-async-activity-after-a-test-named-with-a-hash", "remember returns \\#1"),
        ("node-tap-async-activity-after-a-test-named-with-a-hash", "remember returns #1"),
        ("node-spec-exits-after-an-escaped-pass", "strip drops a \\# comment"),
        ("node-spec-exits-after-an-escaped-pass", "split cuts a path at each \\\\"),
        ("node-spec-async-activity-after-a-test-named-with-a-hash", "remember returns \\#1"),
        ("node-spec-async-activity-after-a-test-named-with-a-hash", "remember returns #1"),
    ],
)
def test_a_name_the_tap_reporter_escapes_is_read_in_either_form(tmp_path, capture, expect_red):
    """The TAP reporter writes `#` as `\\#` and `\\` as `\\\\` in a test's
    name, a file's included, but not in the file's location. A row whose test
    name holds either read as a kill when its file exited after the test
    passed, and a file whose name holds `#` that could not load read as a kill
    too. The spec reporter's twins read right already. That fix read a TAP
    pass only with its escapes read back, so a row that names the test as TAP
    writes it, the form a kill under TAP is read by, read as a kill instead
    when its file exited after the test passed, and when a timer the test
    started threw after it ended (Node then reports an error of the test,
    which names it as the row does). A pass is now read in either form, under
    either reporter, since a row written against one reporter can be run
    under the other."""
    proc = _read_capture(tmp_path, capture, expect_red)
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


@pytest.mark.parametrize(
    "capture", ["node-tap-load-failure-outside-the-folder", "node-spec-load-failure-outside-the-folder"]
)
def test_a_test_file_outside_the_folder_node_runs_in_is_read(tmp_path, capture):
    """Node names a file outside the folder it runs in by a relative path,
    `../shared/clamp.test.mjs`, and TAP locates it by an absolute one, so a
    file there that could not load was not seen as a file's own test, and
    read as a kill under TAP. The spec reporter's twin locates it by the
    relative path and read right already."""
    proc = _read_capture(tmp_path, capture, "clamp at the bound")
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


@pytest.mark.parametrize(
    "capture",
    [
        "node-tap-load-failure-in-a-file-named-with-an-apostrophe",
        "node-tap-load-failure-in-a-file-named-with-two-quote-marks",
        "node-tap-load-failure-in-a-file-named-with-three-quote-marks",
        "node-spec-load-failure-in-a-file-named-with-an-apostrophe",
    ],
)
def test_a_tap_location_in_any_quotes_is_read(tmp_path, capture):
    """TAP quotes a file test's location as JavaScript quotes a string: in
    `"` when the path holds a `'`, in backticks when it holds both, and in
    `'` with `\\'` for each `'` when it holds all three. Only `'...'` was
    read, so a file whose name holds a quote mark that could not load read as
    a kill under TAP. The spec reporter's twin read right already."""
    proc = _read_capture(tmp_path, capture, "clamp at the bound")
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


@pytest.mark.parametrize(
    "capture", ["node-spec-async-activity-after-the-test-ends", "node-tap-async-activity-after-the-test-ends"]
)
def test_an_error_thrown_after_the_row_s_test_ends_reads_0_failed(tmp_path, capture):
    """Pinned as it stands (#186 leaves it): Node reports an error a test's
    timer throws after the test ended ("generated asynchronous activity after
    the test ended"), lists the test as passed, and fails the file. No test
    went red, so the row reads 0 failed, a row that cannot run, as any file
    whose process exits non-zero after the row's test passes does."""
    proc = _read_capture(tmp_path, capture, "remember returns the value")
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


@pytest.mark.parametrize(
    ("capture", "expect_red"),
    [
        ("node-spec-exits-as-it-loads", "mode is strict"),
        ("node-tap-exits-as-it-loads", "mode is strict"),
        ("node-spec-heap-runs-out-as-it-loads", "walk keeps ten levels"),
        ("node-tap-heap-runs-out-as-it-loads", "walk keeps ten levels"),
        ("node-spec-aborts-as-it-loads", "mode is strict"),
        ("node-tap-aborts-as-it-loads", "mode is strict"),
        ("node-spec-exits-during-a-test", "run reads its file"),
        ("node-tap-exits-during-a-test", "run reads its file"),
        ("node-spec-heap-runs-out-during-a-test", "depth guard fires"),
        ("node-tap-heap-runs-out-during-a-test", "depth guard fires"),
    ],
)
def test_a_node_test_file_that_dies_as_it_loads_reads_as_one_that_dies_during_a_test(tmp_path, capture, expect_red):
    """Pinned as it stands (#186 leaves it): a module that calls `process.exit`
    at its top level stops the file loading, and Node prints for it what it
    prints for a process that exits during the file's first test: the file's
    own output, then the file's test, with no `Node.js v` line. A module that
    fills the heap or calls `process.abort` as it loads (found by the review
    of the fix that named the exit in the gate's reference) stops it loading
    too, and Node prints for it what it prints for a process that crashes
    during a test. Each reads as a kill, since no reading can tell them apart
    and the last four are kills."""
    proc = _read_capture(tmp_path, capture, expect_red)
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _NEVER_APPEARS.format(expect_red))}, (
        proc.stdout + proc.stderr
    )
    assert proc.returncode == 1


_EXITS_AFTER_ITS_TESTS = "process.exitCode = 0;"
_TWO_RUNS = (
    "import shutil\nimport subprocess\nimport sys\n\nnode = shutil.which('node')\ncodes = [\n"
    "    subprocess.run([node, '--test', f'--test-reporter={sys.argv[1]}', 'test/index.test.mjs'], cwd=package)"
    ".returncode\n    for package in ('api', 'web')\n]\nsys.exit(1 if any(codes) else 0)\n"
)
_INDEX_TEST = (
    "import {{ test }} from 'node:test';\nimport assert from 'node:assert/strict';\n"
    "import {{ clamp }} from '../../shared/clamp.mjs';\n"
    "test('{name} clamps at the bound', () => {{ assert.equal(clamp(9, 5), 5); }});\n"
)
_SHARED_CLAMP = "export function clamp(x, hi) {\n  if (x > hi) {\n    return hi;\n  }\n  return x;\n}\n"
_CLAMP_TEST = (
    "import { test } from 'node:test';\nimport assert from 'node:assert/strict';\n"
    "import { clamp } from './clamp.mjs';\n"
    "test('clamp at the bound', () => { assert.equal(clamp(9, 5), 5); });\n"
)
_REAL_NODE_186 = {
    "a-tagged-pass": (
        {
            "clamp.mjs": "export function clamp(x, hi) {\n  return x > hi ? hi : x;\n}\n" + _EXITS_AFTER_ITS_TESTS + "\n",
            "clamp.test.mjs": _CLAMP_TEST.replace("'clamp at the bound'", "'[P0] clamp at the bound'"),
            "other.test.mjs": "import { test } from 'node:test';\ntest('other passes', () => {});\n",
        },
        "node --test --test-reporter={reporter} clamp.test.mjs other.test.mjs",
        {"file": "clamp.mjs", "anchor": _EXITS_AFTER_ITS_TESTS, "replacement": "process.exitCode = 1;"},
        ["clamp at the bound"],
    ),
    "an-escaped-pass": (
        {
            "parse.mjs": "export const strip = (line) => line.split('#')[0].trimEnd();\n"
            "export const split = (path) => path.split('\\\\');\n" + _EXITS_AFTER_ITS_TESTS + "\n",
            "parse.test.mjs": "import { test } from 'node:test';\nimport assert from 'node:assert/strict';\n"
            "import { split, strip } from './parse.mjs';\n"
            "test('strip drops a # comment', () => { assert.equal(strip('a = 1 # one'), 'a = 1'); });\n"
            "test('split cuts a path at each \\\\', () => { assert.deepEqual(split('a\\\\b'), ['a', 'b']); });\n",
        },
        "node --test --test-reporter={reporter} parse.test.mjs",
        {"file": "parse.mjs", "anchor": _EXITS_AFTER_ITS_TESTS, "replacement": "process.exitCode = 1;"},
        # Each name as the spec reporter prints it, then as TAP writes it.
        ["strip drops a # comment", "split cuts a path at each \\", "strip drops a \\# comment",
         "split cuts a path at each \\\\"],
    ),
    # From the review of the branch that holds both fixes: a timer the test starts throws after it ends.
    "an-error-after-a-test-named-with-a-hash": (
        {
            "cache.mjs": "const FLUSH = false;\nexport function remember(key, value) {\n"
            "  if (FLUSH) setTimeout(() => { throw new Error(`cache flush failed for ${key}`); }, 5);\n"
            "  return value;\n}\n",
            "cache.test.mjs": "import { test } from 'node:test';\nimport assert from 'node:assert/strict';\n"
            "import { remember } from './cache.mjs';\n"
            "test('remember returns #1', () => { assert.equal(remember('a', 1), 1); });\n",
            "other.test.mjs": "import { test } from 'node:test';\ntest('other passes', () => {});\n",
        },
        "node --test --test-reporter={reporter} cache.test.mjs other.test.mjs",
        {"file": "cache.mjs", "anchor": "const FLUSH = false;", "replacement": "const FLUSH = true;"},
        ["remember returns #1", "remember returns \\#1"],
    ),
    "a-file-outside-the-folder": (
        {
            "shared/clamp.mjs": _SHARED_CLAMP,
            "shared/clamp.test.mjs": _CLAMP_TEST,
            "app/app.test.mjs": "import { test } from 'node:test';\ntest('app starts', () => {});\n",
        },
        "cd app && node --test --test-reporter={reporter} ../shared/clamp.test.mjs app.test.mjs",
        {"file": "shared/clamp.mjs", "anchor": "if (x > hi) {", "replacement": "if (x > hi {"},
        ["clamp at the bound"],
    ),
    "one-name-in-two-runs": (
        {
            "shared/clamp.mjs": _SHARED_CLAMP,
            "api/test/index.test.mjs": _INDEX_TEST.format(name="api"),
            "web/test/index.test.mjs": _INDEX_TEST.format(name="web"),
            "two_runs.py": _TWO_RUNS,
        },
        f'"{sys.executable}" two_runs.py {{reporter}}',
        {"file": "shared/clamp.mjs", "anchor": "if (x > hi) {", "replacement": "if (x > hi {"},
        ["api clamps at the bound"],
    ),
    # From the review of #186's fix: TAP locates this file in `"`.
    "a-file-named-with-an-apostrophe": (
        {
            "clamp.mjs": _SHARED_CLAMP,
            "it's.test.mjs": _CLAMP_TEST,
            "other.test.mjs": "import { test } from 'node:test';\ntest('other passes', () => {});\n",
        },
        'node --test --test-reporter={reporter} "it\'s.test.mjs" other.test.mjs',
        {"file": "clamp.mjs", "anchor": "if (x > hi) {", "replacement": "if (x > hi {"},
        ["clamp at the bound"],
    ),
}


@pytest.mark.skipif(shutil.which("node") is None, reason="node not on PATH")
@pytest.mark.parametrize("reporter", ["spec", "tap"])
@pytest.mark.parametrize("case", list(_REAL_NODE_186))
def test_real_node_test_file_that_cannot_run_reads_0_failed(tmp_path, case, reporter):
    """The real `node --test`, with each reporter: a file whose process exits
    non-zero after a test whose name holds the row's passes (behind a TEA tag,
    or with a `#` or `\\` the TAP reporter escapes in it, the row naming it in
    either form), or fails because a timer such a test started threw after it
    ended, a file outside the folder node runs in, or named with an
    apostrophe, that cannot load, and two runs that each cannot load a file of
    one name, each read 0 failed."""
    files, command, mutation, names = _REAL_NODE_186[case]
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8", newline="\n")
    rows = [dict(mutation, command=command.format(reporter=reporter), expect_red=name) for name in names]
    proc = _run_table(tmp_path, rows)
    expected = {index: ("MISATTRIBUTED", _ZERO_FAILED) for index in range(len(rows))}
    assert _ledger_rows(proc.stdout) == expected, proc.stdout + proc.stderr
    assert proc.returncode == 1


@pytest.mark.skipif(shutil.which("node") is None, reason="node not on PATH")
@pytest.mark.parametrize("reporter", ["spec", "tap"])
def test_real_node_test_file_that_exits_during_a_test_named_with_a_hash_is_a_kill(tmp_path, reporter):
    """The twin of the case above: when the mutant makes the test `strip
    drops a # comment` reach `process.exit(1)`, Node reports no pass of it, so
    a row that names it in either form, as the spec reporter prints it or as
    TAP writes it, still reads as a kill."""
    files, command, _, names = _REAL_NODE_186["an-escaped-pass"]
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8", newline="\n")
    mutation = {"file": "parse.mjs", "anchor": "line.split('#')[0]", "replacement": "(process.exit(1), line)"}
    rows = [dict(mutation, command=command.format(reporter=reporter), expect_red=name) for name in names[::2]]
    proc = _run_table(tmp_path, rows)
    expected = {index: ("MISATTRIBUTED", _NEVER_APPEARS.format(row["expect_red"])) for index, row in enumerate(rows)}
    assert _ledger_rows(proc.stdout) == expected, proc.stdout + proc.stderr
    assert proc.returncode == 1


# --- What the final review of the branch that holds #186's fixes found ---------
#
# Runs in which no test went red read as a kill. Node reports a test's
# asynchronous activity after it ended (a timer the test started that throws)
# on a line that names the test and holds `Error` and `fail`, lists the test
# passed and fails only the file's process. A file's test came off the count
# only beside a pass of the row's test, so a second such file read as a kill,
# and the line itself as the row's failure: a clean `KILLED`. Under
# `--test-isolation=none` Node imports every test file in its own process and
# reports one that cannot load as a test whose error is the one the file
# threw, with no `Node.js v` line, and a global setup that throws stops the
# runner before any test, with no summary: each read as a kill too.
#
# The captures (Node 24.21.0, local paths replaced with /home/dev/work), each
# from the spec reporter (node-spec-*) and with `--test-reporter=tap`
# (node-tap-*):
#   node-*-async-activity-after-tests-in-two-files
#                       `node --test` over a.test.mjs and b.test.mjs: the
#                       mutant (`pending.size > 100` to `> 0` in cache.mjs)
#                       makes the timer `remember` starts throw after each
#                       file's one test (`remember returns the value`,
#                       `remember keeps a second key`) passes
#   node-*-async-rejection-after-the-test-ends
#                       `node --test rej.test.mjs`: the test `rejects later`
#                       starts a timer that rejects a promise after it ends
#   node-*-async-activity-of-a-module-timer
#                       `node --test res.test.mjs`: a timer the file starts at
#                       its top level, which no test owns, throws after its one
#                       test, `quick one`, passes
#   node-*-exits-after-tests-pass-in-two-files
#                       `node --test` over a.test.mjs and z.test.mjs: the
#                       mutant (`process.exitCode = 0;` to `1;` in flush.mjs,
#                       which both import) makes each file's process exit 1
#                       after its one test (`flush keeps its value`, `flush
#                       keeps another value`) passes
#   node-*-isolation-none-load-failure
#                       `node --test --test-isolation=none config.test.mjs
#                       other.test.mjs`: the mutant (`mode = 'strict'` to
#                       `'loose'` in config.mjs) makes config.mjs throw as
#                       config.test.mjs imports it
#   node-*-isolation-none-syntax-error
#                       the same over syntax.test.mjs, whose clamp.mjs holds
#                       `if (x > hi {`: Node reports the file after the other
#                       file's pass
#   node-*-isolation-none-throws-a-string
#                       the same over str.test.mjs, which throws a string as
#                       it loads (`null: 'a plain string'` in TAP)
#   node-*-isolation-none-kill-beside-a-load-failure
#                       `node --test --test-isolation=none a.test.mjs
#                       b.test.mjs`: `cap is pinned` fails in a.test.mjs, and
#                       limit.mjs throws as b.test.mjs imports it
#   node-global-setup-throws
#                       `node --test --test-global-setup=setup.mjs
#                       db.test.mjs`, either reporter: the mutant (`rows = []`
#                       in seed.mjs) makes the `seed()` setup.mjs calls throw


def _mutate_check_module():
    spec = importlib.util.spec_from_file_location("mutate_check_final_review", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "capture", ["node-spec-async-activity-after-tests-in-two-files", "node-tap-async-activity-after-tests-in-two-files"]
)
@pytest.mark.parametrize("expect_red", ["remember returns the value", "remember keeps a second key", "remember forgets"])
def test_node_files_that_report_asynchronous_activity_after_a_test_read_0_failed(tmp_path, capture, expect_red):
    """Each file's test passes, a timer it started throws after it ends, and
    each file's process fails. Only the file whose lines reported a pass of
    the row's test came off the count, so the other read as a kill, and the
    line that reports the activity, which names the row's test beside
    `Error` and `fail`, read as its failure: `KILLED`, "exactly ... went red".
    Each file whose lines report such activity comes off now, whatever test
    the row names, and the run reads 0 failed."""
    proc = _read_capture(tmp_path, capture, expect_red)
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


@pytest.mark.parametrize(
    "capture",
    [
        "node-spec-async-rejection-after-the-test-ends",
        "node-tap-async-rejection-after-the-test-ends",
        "node-spec-async-activity-of-a-module-timer",
        "node-tap-async-activity-of-a-module-timer",
    ],
)
def test_each_form_of_node_s_report_of_asynchronous_activity_takes_its_file_off(tmp_path, capture):
    """Node reports a promise rejected after its test ended as it reports a
    timer that throws then, naming the `unhandledRejection` event, and an
    error no test owns, such as one a timer the file started at its top level
    threw, as `A resource generated asynchronous activity after the test
    ended`. Each fails only the file's process, whatever test the row names:
    a row that names a test in another file reads 0 failed, where it read as
    a kill."""
    proc = _read_capture(tmp_path, capture, "a test in another file")
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


@pytest.mark.parametrize("reporter", ["spec", "tap"])
@pytest.mark.parametrize("expect_red", ["remember returns the value", "remember keeps a second key"])
def test_a_report_of_asynchronous_activity_names_no_failed_test(reporter, expect_red):
    """The report names a test Node lists as passed, so it is no line that
    names the row's test beside a failure, whatever count is read."""
    module = _mutate_check_module()
    output = (LOAD_FAILURES / f"node-{reporter}-async-activity-after-tests-in-two-files.txt").read_text(encoding="utf-8")
    lines, _ = module._output_tasks(output)
    assert any(module._NODE_ASYNC_AFTER_END_RE.match(line) and expect_red in line for line in lines)
    assert not module._named_in_failure_context(lines, expect_red)


@pytest.mark.parametrize(
    "capture", ["node-spec-exits-after-tests-pass-in-two-files", "node-tap-exits-after-tests-pass-in-two-files"]
)
@pytest.mark.parametrize("expect_red", ["flush keeps its value", "flush keeps another value"])
def test_two_node_files_that_exit_after_their_tests_pass_still_read_as_a_kill(tmp_path, capture, expect_red):
    """Pinned as it stands, a limit the module docstring and the gate's
    reference state: Node prints a file whose tests all pass and whose process
    then exits non-zero just as it prints one whose process dies during a
    test, so only the file whose lines report a pass of the row's test comes
    off the count. The other counts, and the row reads as a kill though no
    test went red. A command that runs only the row's test file reads 0 failed
    (the real run below)."""
    proc = _read_capture(tmp_path, capture, expect_red)
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _NEVER_APPEARS.format(expect_red))}, (
        proc.stdout + proc.stderr
    )
    assert proc.returncode == 1


@pytest.mark.parametrize(
    ("capture", "expect_red"),
    [
        ("node-spec-isolation-none-load-failure", "mode is strict"),
        ("node-tap-isolation-none-load-failure", "mode is strict"),
        ("node-spec-isolation-none-syntax-error", "clamp at the bound"),
        ("node-tap-isolation-none-syntax-error", "clamp at the bound"),
        ("node-spec-isolation-none-throws-a-string", "str runs"),
        ("node-tap-isolation-none-throws-a-string", "str runs"),
        ("node-global-setup-throws", "rows are seeded"),
    ],
)
def test_a_node_test_file_that_cannot_load_in_the_runner_s_own_process_reads_0_failed(tmp_path, capture, expect_red):
    """Under `--test-isolation=none` Node reports a file that threw as it
    loaded as a test of that file's name, located at its line 1, column 1,
    with the error the file threw in place of Node's own `test failed` and no
    `Node.js v` line, and a global setup that throws stops the runner before
    any test, with only the error and no summary. No test ran in either, and
    each read as a kill; each reads 0 failed now."""
    proc = _read_capture(tmp_path, capture, expect_red)
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


@pytest.mark.parametrize(
    "capture",
    ["node-spec-isolation-none-kill-beside-a-load-failure", "node-tap-isolation-none-kill-beside-a-load-failure"],
)
def test_a_node_kill_beside_a_file_that_cannot_load_in_the_runner_s_own_process_is_one_kill(tmp_path, capture):
    """The twin: the file that cannot load comes off `fail 2`, and the test
    that failed beside it is the one kill."""
    proc = _read_capture(tmp_path, capture, "cap is pinned")
    assert _ledger_rows(proc.stdout) == {0: ("KILLED", "exactly 'cap is pinned' went red")}, proc.stdout + proc.stderr
    assert proc.returncode == 0


def test_a_kill_another_run_counted_stands_beside_a_global_setup_that_throws(tmp_path):
    """The twin: a command that runs a suite with a kill, then Node's runner
    whose global setup throws, reads that suite's kill."""
    kill = (LOAD_FAILURES / "node-spec-isolation-none-kill-beside-a-load-failure.txt").read_text(encoding="utf-8")
    setup = (LOAD_FAILURES / "node-global-setup-throws.txt").read_text(encoding="utf-8")
    project = _project(tmp_path)
    _custom_checker(project, LOAD_FAILURE_CHECKER)
    (project / "capture.txt").write_text(kill + setup, encoding="utf-8", newline="\n")
    proc = _run_table(project, [_row(expect_red="cap is pinned")])
    assert _ledger_rows(proc.stdout) == {0: ("KILLED", "exactly 'cap is pinned' went red")}, proc.stdout + proc.stderr
    assert proc.returncode == 0


@pytest.mark.parametrize(
    ("capture", "cut_after"),
    [
        ("node-tap-isolation-none-load-failure", "  location: '/home/dev/work/isolation-none/config.test.mjs:1:1'"),
        ("node22-tap-isolation-none-load-failure", "  error: 'config: unknown mode loose'"),
    ],
)
def test_a_node_file_test_whose_error_is_cut_off_is_read_as_node_s_own(capture, cut_after):
    """The sign that a file threw as Node imported it is read only from what
    Node printed of the file test's error: TAP's whole block, up to the `...`
    that ends it. Output that ends first says nothing of the error, so the
    test reads as Node's own `test failed`, as it did before (the Node 22
    test, which has no location, is not read at all); the whole output reads
    as a file that threw."""
    module = _mutate_check_module()
    output = (LOAD_FAILURES / f"{capture}.txt").read_text(encoding="utf-8")
    lines, _ = module._output_tasks(output)
    assert list(module._node_file_tests(lines).values()) == [True]
    last = len(lines) - lines[::-1].index(cut_after)
    assert not any(module._node_file_tests(lines[:last]).values())


@pytest.mark.parametrize(
    ("capture", "entry"),
    [
        ("node-spec-isolation-none-load-failure", "✖ config.test.mjs (1.587863ms)"),
        ("node22-spec-isolation-none-load-failure", "✖ config.test.mjs (0.681573ms)"),
    ],
)
def test_a_spec_entry_that_ends_node_s_list_of_failing_tests_carries_no_error(capture, entry):
    """The spec reporter writes its whole list of failing tests at once, below
    its summary, so an entry that ends the output, under the list's header,
    is the whole entry: Node printed no error below it, as for a file that
    threw `undefined` as Node imported it (the real captures in the review
    below). Node's own `test failed` is always printed. It read as Node's own
    when it ended the output, and the run as a kill. Without the list's
    header above it, the output was cut, and the entry still reads as Node's
    own."""
    module = _mutate_check_module()
    output = (LOAD_FAILURES / f"{capture}.txt").read_text(encoding="utf-8")
    lines, _ = module._output_tasks(output)
    last = len(lines) - lines[::-1].index(entry)
    assert list(module._node_file_tests(lines[:last]).values()) == [True]
    headless = [line for line in lines[:last] if line != "✖ failing tests:"]
    assert not any(module._node_file_tests(headless).values())


def _node_takes(flag: str) -> bool:
    """Whether the `node` on PATH lists a command-line flag in its help."""
    node = shutil.which("node")
    if node is None:
        return False
    return flag in subprocess.run([node, "--help"], capture_output=True, text=True, check=False).stdout


_CACHE = (
    "const pending = new Set();\nexport function remember(key, value) {\n  pending.add(key);\n"
    "  setTimeout(() => { if (pending.size > 100) throw new Error(`cache overflow at ${key}`); }, 5);\n"
    "  return value;\n}\n"
)
_REMEMBER_TEST = (
    "import {{ test }} from 'node:test';\nimport assert from 'node:assert/strict';\n"
    "import {{ remember }} from './cache.mjs';\n"
    "test('{name}', () => {{ assert.equal(remember('{key}', 1), 1); }});\n"
)
_FLUSH = "export function flush(value) {\n  return value;\n}\nprocess.exitCode = 0;\n"
_FLUSH_TEST = (
    "import {{ test }} from 'node:test';\nimport assert from 'node:assert/strict';\n"
    "import {{ flush }} from './flush.mjs';\n"
    "test('{name}', () => {{ assert.equal(flush({value}), {value}); }});\n"
)
_CONFIG = (
    "export const mode = 'strict';\nif (mode !== 'strict') throw new Error('config: unknown mode ' + mode);\n"
    "export function describeMode() { return mode; }\n"
)
_CONFIG_TEST = (
    "import { test } from 'node:test';\nimport assert from 'node:assert/strict';\n"
    "import { describeMode } from './config.mjs';\n"
    "test('mode is strict', () => { assert.equal(describeMode(), 'strict'); });\n"
)
_SEED = (
    "const rows = ['a'];\nexport function seed() {\n  if (rows.length === 0) throw new Error('seed: no rows');\n"
    "  return rows;\n}\n"
)
_SEED_TEST = (
    "import { test } from 'node:test';\nimport assert from 'node:assert/strict';\nimport { seed } from './seed.mjs';\n"
    "test('rows are seeded', () => { assert.deepEqual(seed(), ['a']); });\n"
)
_OTHER_TEST = "import { test } from 'node:test';\ntest('other passes', () => {});\n"
_REAL_NODE_FINAL = {
    "async-activity-in-two-files": (
        None,
        {
            "cache.mjs": _CACHE,
            "a.test.mjs": _REMEMBER_TEST.format(name="remember returns the value", key="a"),
            "b.test.mjs": _REMEMBER_TEST.format(name="remember keeps a second key", key="b"),
        },
        [
            ("node --test --test-reporter={reporter} a.test.mjs b.test.mjs", "pending.size > 100", "pending.size > 0",
             "remember returns the value", None),
            ("node --test --test-reporter={reporter} a.test.mjs b.test.mjs", "pending.size > 100", "pending.size > 0",
             "remember keeps a second key", None),
        ],
    ),
    "exits-in-two-files": (
        None,
        {
            "flush.mjs": _FLUSH,
            "a.test.mjs": _FLUSH_TEST.format(name="flush keeps its value", value=3),
            "z.test.mjs": _FLUSH_TEST.format(name="flush keeps another value", value=4),
        },
        [
            # The limit: each file but the one with the row's test counts.
            ("node --test --test-reporter={reporter} a.test.mjs z.test.mjs", "process.exitCode = 0;",
             "process.exitCode = 1;", "flush keeps its value", "kill"),
            # The command the gate's reference tells automate to write.
            ("node --test --test-reporter={reporter} a.test.mjs", "process.exitCode = 0;", "process.exitCode = 1;",
             "flush keeps its value", None),
        ],
    ),
    "isolation-none": (
        "--test-isolation",
        {"config.mjs": _CONFIG, "config.test.mjs": _CONFIG_TEST, "other.test.mjs": _OTHER_TEST},
        [
            ("node --test --test-isolation=none --test-reporter={reporter} config.test.mjs other.test.mjs",
             "export const mode = 'strict';", "export const mode = 'loose';", "mode is strict", None),
            # The twin: a mutant the test kills.
            ("node --test --test-isolation=none --test-reporter={reporter} config.test.mjs other.test.mjs",
             "{ return mode; }", "{ return 'lax'; }", "mode is strict", "KILLED"),
        ],
    ),
    "global-setup": (
        "--test-global-setup",
        {
            "seed.mjs": _SEED,
            "setup.mjs": "import { seed } from './seed.mjs';\nexport async function globalSetup() { seed(); }\n",
            "db.test.mjs": _SEED_TEST,
        },
        [
            ("node --test --test-global-setup=setup.mjs --test-reporter={reporter} db.test.mjs",
             "const rows = ['a'];", "const rows = [];", "rows are seeded", None),
            # The twin: a mutant the test kills, the setup passing.
            ("node --test --test-global-setup=setup.mjs --test-reporter={reporter} db.test.mjs",
             "const rows = ['a'];", "const rows = ['b'];", "rows are seeded", "KILLED"),
        ],
    ),
}


@pytest.mark.skipif(shutil.which("node") is None, reason="node not on PATH")
@pytest.mark.parametrize("reporter", ["spec", "tap"])
@pytest.mark.parametrize("case", list(_REAL_NODE_FINAL))
def test_real_node_run_in_which_no_test_went_red_reads_0_failed(tmp_path, case, reporter):
    """The real `node --test`, with each reporter: two files whose tests pass
    and then report asynchronous activity after they ended, a file that cannot
    load under `--test-isolation=none` and a global setup that throws each
    read 0 failed, and the twins that a test kills read `KILLED`. Two files
    whose processes exit non-zero after their tests pass read as a kill (the
    limit), and the same mutant reads 0 failed under a command that runs only
    the row's test file."""
    flag, files, rows = _REAL_NODE_FINAL[case]
    if flag is not None and not _node_takes(flag):
        pytest.skip(f"this node does not take {flag}")
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8", newline="\n")
    module = next(name for name in files if not name.endswith(".test.mjs") and name != "setup.mjs")
    table = [
        {"file": module, "anchor": anchor, "replacement": replacement, "command": command.format(reporter=reporter),
         "expect_red": expect_red}
        for command, anchor, replacement, expect_red, _ in rows
    ]
    readings = {
        None: lambda name: ("MISATTRIBUTED", _ZERO_FAILED),
        "kill": lambda name: ("MISATTRIBUTED", _NEVER_APPEARS.format(name)),
        "KILLED": lambda name: ("KILLED", f"exactly {name!r} went red"),
    }
    expected = {index: readings[row[4]](row[3]) for index, row in enumerate(rows)}
    proc = _run_table(tmp_path, table)
    assert _ledger_rows(proc.stdout) == expected, proc.stdout + proc.stderr
    assert proc.returncode == 1


# --- What the review of the fixes for that final review found -----------------
#
# Three more runs in which no test went red read as a kill. Node 22, where the
# runner's own process is `--experimental-test-isolation=none` (Node 22 has no
# `--test-isolation`), reports a test file that cannot load there as a test
# with no location at all: no `test at` line above it in the spec reporter's
# list of failing tests, no `location:` in its TAP block. A file that throws
# `undefined` (any value that is not truthy) as Node imports it gets no error
# line below its entry in that list, so when that entry ended the output it
# read as Node's own `test failed`. And under isolation none a module that
# calls `process.exit` after the row's test passed ends the runner's own
# process, before Node prints a file's test or a summary.
#
# The captures (local paths replaced with /home/dev/work/isolation-none), each
# from the spec reporter (node*-spec-*) and with `--test-reporter=tap`
# (node*-tap-*):
#   node22-*-isolation-none-load-failure
#                       Node 22.22.0, `node --test
#                       --experimental-test-isolation=none config.test.mjs
#                       other.test.mjs`: the mutant (`mode = 'strict'` to
#                       `'loose'` in config.mjs) makes config.mjs throw as
#                       config.test.mjs imports it
#   node22-*-isolation-none-kill-beside-a-load-failure
#                       Node 22.22.0, the same over a.test.mjs and b.test.mjs:
#                       `cap is pinned` fails in a.test.mjs, and limit.mjs
#                       throws as b.test.mjs imports it
#   node22-*-isolation-none-throws-undefined
#   node-*-isolation-none-throws-undefined
#                       Node 22.22.0 and 24.21.0, isolation none over
#                       z.test.mjs and zz.test.mjs: the mutant (`v = 1` to `2`
#                       in mod.mjs) makes mod.mjs `throw undefined` as
#                       z.test.mjs imports it; zz.test.mjs's `row passes`
#                       passes
#   node-*-isolation-none-exits-after-the-test-passes
#                       Node 24.21.0, `node --test --test-isolation=none
#                       a.test.mjs`: the mutant (`code = 0` to `1` in
#                       flush.mjs) makes a timer `flush` starts call
#                       `process.exit(1)` after `flush keeps its value` passes
#   node-*-isolation-none-exits-after-a-kill
#                       the same, with a test before it, `flush drops
#                       nothing`, that fails


@pytest.mark.parametrize(
    ("capture", "expect_red"),
    [
        ("node22-spec-isolation-none-load-failure", "mode is strict"),
        ("node22-tap-isolation-none-load-failure", "mode is strict"),
        ("node22-spec-isolation-none-throws-undefined", "row passes"),
        ("node22-tap-isolation-none-throws-undefined", "row passes"),
        ("node-spec-isolation-none-throws-undefined", "row passes"),
        ("node-tap-isolation-none-throws-undefined", "row passes"),
    ],
)
def test_a_node_22_or_falsy_load_failure_in_the_runner_s_own_process_reads_0_failed(tmp_path, capture, expect_red):
    """Node 22 gives the test of a file that cannot load in the runner's own
    process no location, so it was never found, and the row read as a kill.
    It is found now as a failed test with no location whose error is not
    Node's own: no other test lacks one. A file that throws `undefined` gets
    no error line, and the spec reporter's run read as a kill when its entry
    ended the output (TAP's already read 0 failed); it reads 0 failed now."""
    proc = _read_capture(tmp_path, capture, expect_red)
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


@pytest.mark.parametrize(
    "capture",
    ["node22-spec-isolation-none-kill-beside-a-load-failure", "node22-tap-isolation-none-kill-beside-a-load-failure"],
)
def test_a_node_22_kill_beside_a_file_that_cannot_load_in_the_runner_s_own_process_is_one_kill(tmp_path, capture):
    """The twin: the failing test beside it is located where it is declared,
    so it is never read as a file's test, and stands as the one kill."""
    proc = _read_capture(tmp_path, capture, "cap is pinned")
    assert _ledger_rows(proc.stdout) == {0: ("KILLED", "exactly 'cap is pinned' went red")}, proc.stdout + proc.stderr
    assert proc.returncode == 0


@pytest.mark.parametrize(
    ("capture", "old", "new"),
    [
        ("node22-spec-isolation-none-load-failure", "  Error: config: unknown mode loose", "  'test failed'"),
        ("node22-tap-isolation-none-load-failure", "  type: 'test'",
         "  type: 'test'\n  failureType: 'testCodeFailure'"),
        ("node22-tap-isolation-none-load-failure", "  type: 'test'", "  extra: 'not node'"),
    ],
)
def test_a_failed_node_test_with_no_location_is_read_only_beside_an_error_of_its_own(capture, old, new):
    """A failed test with no location is the file's own only when its error
    is not Node's `test failed` (in TAP, a block that a `failureType` does not
    name, of the shape Node writes, its `type:` included): one that is, or a
    block of another shape, is not read, and counts as before."""
    module = _mutate_check_module()
    output = (LOAD_FAILURES / f"{capture}.txt").read_text(encoding="utf-8")
    lines, _ = module._output_tasks(output)
    assert list(module._node_file_tests(lines).values()) == [True]
    changed, _ = module._output_tasks(output.replace(old, new))
    assert module._node_file_tests(changed) == {}


@pytest.mark.parametrize("reporter", ["spec", "tap"])
@pytest.mark.parametrize(
    ("capture", "expect_red", "reading"),
    [
        ("exits-after-the-test-passes", "flush keeps its value", ("MISATTRIBUTED", _ZERO_FAILED)),
        # The twins: a test Node never reported (the process ended first), and a test that went red.
        ("exits-after-the-test-passes", "flush keeps another value",
         ("MISATTRIBUTED", _NEVER_APPEARS.format("flush keeps another value"))),
        ("exits-after-a-kill", "flush keeps its value",
         ("MISATTRIBUTED", _NEVER_APPEARS.format("flush keeps its value"))),
        ("exits-after-a-kill", "flush drops nothing",
         ("KILLED+others", "'flush drops nothing' went red; failure count unparseable")),
    ],
)
def test_a_runner_s_own_process_that_exits_after_the_row_s_test_passes_reads_0_failed(
    tmp_path, reporter, capture, expect_red, reading
):
    """Under `--test-isolation=none` a module that calls `process.exit` ends
    the runner itself, so Node prints neither a file's test nor a summary.
    When it ends after the row's test passed it read as a kill, though no
    test went red. Output that reports a pass of the row's test, no failed
    test and no summary reads 0 failed now, as a test file whose process
    exits after that pass does. An exit before Node reports the row's test is
    a death during a test, and a test that failed before the exit is a kill,
    so both still read as one."""
    proc = _read_capture(tmp_path, f"node-{reporter}-isolation-none-{capture}", expect_red)
    assert _ledger_rows(proc.stdout) == {0: reading}, proc.stdout + proc.stderr


STDERR_AFTER_STDOUT_CHECKER = """\
import sys
from pathlib import Path
if "LIMIT = 5" in open("code.py", encoding="utf-8").read():
    print("all green")
    sys.exit(0)
sys.stdout.buffer.write(Path("capture.txt").read_bytes().rstrip(b"\\n"))
sys.stdout.flush()
sys.stderr.write("(node:4242) Warning: a module wrote this to stderr\\n")
sys.exit(1)
"""


def test_the_last_line_of_stdout_is_read_apart_from_the_first_line_of_stderr(tmp_path):
    """The spec reporter ends its output with no line break, so the first line
    a module wrote to stderr was read on one line with the last entry of its
    list of failing tests, and the file's test was never found: the row read
    as a kill. The two streams' lines are read apart now."""
    project = _project(tmp_path)
    _custom_checker(project, STDERR_AFTER_STDOUT_CHECKER)
    capture = (LOAD_FAILURES / "node-spec-isolation-none-throws-undefined.txt").read_bytes()
    (project / "capture.txt").write_bytes(capture)
    proc = _run_table(project, [_row(expect_red="row passes")])
    assert _ledger_rows(proc.stdout) == {0: ("MISATTRIBUTED", _ZERO_FAILED)}, proc.stdout + proc.stderr
    assert proc.returncode == 1


# The timer leaves the reporter time to write the pass before the exit; Node
# prints no summary before it fires, since the runner ends only once nothing
# else is pending.
_FLUSH_EXITS = (
    "export const code = 0;\n"
    "export function flush(v) { setTimeout(() => { if (code) process.exit(code); }, 100); return v; }\n"
)
_FLUSH_EXITS_TEST = (
    "import { test } from 'node:test';\nimport assert from 'node:assert/strict';\n"
    "import { flush } from './flush.mjs';\n"
    "test('flush keeps its value', () => { assert.equal(flush(3), 3); });\n"
)
_UNDEFINED = "export const v = 1;\nif (v !== 1) throw undefined;\nexport function twice(x) { return x * 2; }\n"
_TWICE_TEST = (
    "import { test } from 'node:test';\nimport assert from 'node:assert/strict';\n"
    "import { twice } from './mod.mjs';\ntest('twice doubles', () => { assert.equal(twice(2), 4); });\n"
)
_ISOLATION_NONE = "node --test --experimental-test-isolation=none --test-reporter={reporter}"
# `--experimental-test-isolation` is the option's only name on Node 22 and an
# alias of `--test-isolation` on Node 24, so each case runs on both.
_REAL_NODE_REVIEW = {
    "load-failure": (
        {"config.mjs": _CONFIG, "config.test.mjs": _CONFIG_TEST, "other.test.mjs": _OTHER_TEST},
        [
            (f"{_ISOLATION_NONE} config.test.mjs other.test.mjs", "export const mode = 'strict';",
             "export const mode = 'loose';", "mode is strict", None),
            (f"{_ISOLATION_NONE} config.test.mjs other.test.mjs", "{ return mode; }", "{ return 'lax'; }",
             "mode is strict", "KILLED"),
        ],
    ),
    "throws-undefined": (
        {"mod.mjs": _UNDEFINED, "z.test.mjs": _TWICE_TEST, "zz.test.mjs": "import { test } from 'node:test';\n"
         "test('row passes', () => {});\n"},
        [
            (f"{_ISOLATION_NONE} z.test.mjs zz.test.mjs", "export const v = 1;", "export const v = 2;", "row passes",
             None),
            (f"{_ISOLATION_NONE} z.test.mjs zz.test.mjs", "return x * 2;", "return x * 3;", "twice doubles", "KILLED"),
        ],
    ),
    "exits-after-the-test-passes": (
        {"flush.mjs": _FLUSH_EXITS, "a.test.mjs": _FLUSH_EXITS_TEST},
        [
            (f"{_ISOLATION_NONE} a.test.mjs", "export const code = 0;", "export const code = 1;",
             "flush keeps its value", None),
            # The twin: the process exits during the row's test, a death that reads as a kill.
            (f"{_ISOLATION_NONE} a.test.mjs", "return v; }", "process.exit(1); }", "flush keeps its value", "kill"),
        ],
    ),
}


@pytest.mark.skipif(shutil.which("node") is None, reason="node not on PATH")
@pytest.mark.parametrize("reporter", ["spec", "tap"])
@pytest.mark.parametrize("case", list(_REAL_NODE_REVIEW))
def test_real_node_runner_s_own_process_in_which_no_test_went_red_reads_0_failed(tmp_path, case, reporter):
    """The real `node --test --experimental-test-isolation=none`, with each
    reporter, on whichever Node runs the suite (22 locates no file's test, 24
    does): a file that cannot load, one that throws `undefined` as it loads,
    and a module that ends the runner's process after the row's test passed
    each read 0 failed, and each twin reads as a kill."""
    if not _node_takes("--experimental-test-isolation"):
        pytest.skip("this node does not take --experimental-test-isolation")
    files, rows = _REAL_NODE_REVIEW[case]
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8", newline="\n")
    module = next(name for name in files if not name.endswith(".test.mjs"))
    table = [
        {"file": module, "anchor": anchor, "replacement": replacement, "command": command.format(reporter=reporter),
         "expect_red": expect_red}
        for command, anchor, replacement, expect_red, _ in rows
    ]
    readings = {
        None: lambda name: ("MISATTRIBUTED", _ZERO_FAILED),
        "kill": lambda name: ("MISATTRIBUTED", _NEVER_APPEARS.format(name)),
        "KILLED": lambda name: ("KILLED", f"exactly {name!r} went red"),
    }
    expected = {index: readings[row[4]](row[3]) for index, row in enumerate(rows)}
    proc = _run_table(tmp_path, table)
    assert _ledger_rows(proc.stdout) == expected, proc.stdout + proc.stderr
    assert proc.returncode == 1
