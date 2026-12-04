#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""The stage-prose budget: the bytes of stage prose a builder phase and a gate
phase must read, and the test lines that pin stage wording.

`stage-prose-sets.json`, beside this module, declares the files each phase
reads. The suite
computes each phase's figure, the sum of the bytes of its files, and records it
as a property of the test run (a property of the test case in the junit
report), beside the baseline value the baseline record holds; it does the same
for the number of lines of the `*_prose.py` tests, the tests that pin stage
wording. No figure is written into a file under the repository: the figures are
computed again in a process of their own, under an audit hook that lists every
file it opens for writing, and that list holds nothing under the repository.

Each phase may grow by 10% of its baseline value, plus the bytes the
stage-prose allowances give it; a figure that grew by more fails the test.
`stage-prose-allowances.json`, beside this module, holds them in this shape:

    {
      "description": "<what the file is>",
      "allowances": [
        {"phase": "<a phase of stage-prose-sets.json>", "bytes": <growth allowed, a positive whole number>,
         "fragment": "<file name of a pending change fragment under changes/>"}
      ]
    }

A pending change fragment is a `.yaml` file under `changes/` whose name the
baseline record does not hold. The allowances of one phase add up. An entry
is refused, and the test fails, when its fragment is not pending (the record
holds it, or it is not under `changes/`) or does not hold the words "stage
prose"; the fragment's wording is read no further, and a fragment no entry
names allows nothing. A change that grows stage prose adds an entry naming
the fragment that states the growth in words; the figure itself stays out of
the fragment, which becomes a release note.

The line count is recorded only. Each case whose id starts with `seeded`
holds one figure that grew past what its allowances give it, or one refused
allowance, and the check must report it.

`baseline_record.py` and the shared git helper are loaded inside each test's
body. Every repository here is a real one made in a temporary folder with no
global or system git configuration, and every value in it is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import importlib
import importlib.util
import io
import itertools
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_REPO_ROOT = _SCRIPTS.parents[2]
_TESTS = _SCRIPTS / "tests"
_RECORD_SCRIPT = _TESTS / "baseline_record.py"
_RECORD = _TESTS / "fixtures" / "baseline" / "record.json"
_SETS = _TESTS / "stage-prose-sets.json"
_ALLOWANCES = _TESTS / "stage-prose-allowances.json"

_COUNTER = itertools.count()

# The throwaway repository's own release: created by these tests, in it alone.
_TAG = "v0.0.1"


def _module():
    spec = importlib.util.spec_from_file_location(f"ucg_baseline_record_{next(_COUNTER)}", _RECORD_SCRIPT)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


def _ucg_git():
    if str(_TESTS) not in sys.path:
        sys.path.insert(0, str(_TESTS))
    return importlib.import_module("ucg_git")


def _write(root: Path, relative: str, data: str | bytes) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
    return path


def _sets() -> dict[str, list[str]]:
    """The declared file sets, read here apart from the script."""
    return json.loads(_SETS.read_text(encoding="utf-8"))["phases"]


def _figures_here(root: Path) -> dict[str, int]:
    """Each phase's figure computed here, two ways that must agree."""
    figures = {}
    for phase, paths in _sets().items():
        by_read = sum(len((root / path).read_bytes()) for path in paths)
        by_size = sum(os.path.getsize(root / path) for path in paths)
        assert by_read == by_size, phase
        figures[phase] = by_read
    return figures


def _lines_here(data: bytes) -> int:
    """The lines of a file, a CR LF and a lone CR each ending one, counted two ways that must agree."""
    text = data.decode("utf-8")
    by_reader = len(io.StringIO(text, newline=None).readlines())
    normal = text.replace("\r\n", "\n").replace("\r", "\n")
    by_count = normal.count("\n") + (1 if normal and not normal.endswith("\n") else 0)
    assert by_reader == by_count
    return by_count


def _prose_pin_lines_here(root: Path) -> int:
    total = 0
    for folder in ("skills/ultracode-goal/scripts/tests", "test"):
        for path in sorted((root / folder).rglob("*_prose.py")):
            if "fixtures" in path.relative_to(root).parts or "__pycache__" in path.parts:
                continue
            total += _lines_here(path.read_bytes())
    return total


# A program that computes the figures in a process of its own and lists every
# file it opens for writing, a file it renames or removes, and a folder it makes.
_WATCHED = r"""
import importlib.util, json, os, sys

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("figures_under_watch", sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
writes = []
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC


def watch(event, args):
    if event == "open" and args:
        mode, flags = (args[1] if len(args) > 1 else None), (args[2] if len(args) > 2 else 0)
        if (isinstance(mode, str) and any(c in mode for c in "wxa+")) or (isinstance(flags, int) and flags & WRITE_FLAGS):
            writes.append(os.fsdecode(args[0]) if isinstance(args[0], (str, bytes)) else str(args[0]))
    elif event in ("os.rename", "os.replace", "os.remove", "os.unlink", "os.mkdir", "os.rmdir", "shutil.copyfile"):
        writes.extend(os.fsdecode(arg) for arg in args if isinstance(arg, (str, bytes)))


sys.addaudithook(watch)
value = getattr(module, sys.argv[2])(sys.argv[3])
print(json.dumps({"value": value, "writes": writes}))
"""


def _watched(name: str, root: Path):
    """The value `baseline_record.<name>(root)` returns in a process of its own, and the files it wrote under the repository."""
    done = subprocess.run(
        [sys.executable, "-B", "-I", "-c", _WATCHED, str(_RECORD_SCRIPT), name, str(root)],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert done.returncode == 0, done.stderr
    result = json.loads(done.stdout)
    repository = Path(root).resolve()
    under = [path for path in result["writes"] if Path(os.path.abspath(path)).resolve().is_relative_to(repository)]
    return result["value"], under


# ---------------------------------------------------------------------------
# The two figures, recorded as properties of the test run
# ---------------------------------------------------------------------------


def test_records_figures(record_property, request):
    module = _module()
    record = module.read_record(_RECORD)
    figures = module.tree_stage_prose_figures(_REPO_ROOT)
    assert figures == _figures_here(_REPO_ROOT)
    assert sorted(figures) == ["builder", "gate"]
    assert _sets()["builder"] == ["skills/ultracode-goal/SKILL.md", "skills/ultracode-goal/references/execute.md"]
    assert _sets()["gate"] == ["skills/ultracode-goal/SKILL.md", "skills/ultracode-goal/references/gate.md"]
    baseline = record[module.STAGE_PROSE_KEY]
    for phase in ("builder", "gate"):
        record_property(f"stage_prose_{phase}_bytes", figures[phase])
        record_property(f"stage_prose_{phase}_bytes_baseline", baseline[phase])
    properties = dict(request.node.user_properties)
    assert properties["stage_prose_builder_bytes"] == figures["builder"]
    assert properties["stage_prose_gate_bytes"] == figures["gate"]
    assert properties["stage_prose_builder_bytes_baseline"] == baseline["builder"] > 0
    assert properties["stage_prose_gate_bytes_baseline"] == baseline["gate"] > 0
    # Computed again in a process of its own: the same figures, and no file written under the repository.
    again, written = _watched("tree_stage_prose_figures", _REPO_ROOT)
    assert again == figures
    assert written == []


# ---------------------------------------------------------------------------
# A figure more than 10% over its baseline value needs an allowance
# ---------------------------------------------------------------------------

# The sample record: each phase's baseline value, and the one fragment it holds.
_BASELINE_FIGURES = {"builder": 1000, "gate": 1000}
_HELD_FRAGMENT = "held-sample-change.yaml"
_PENDING = "pending-sample-change.yaml"
_OTHER_PENDING = "other-sample-change.yaml"
_REASON = "type: changed\ndescription: The execute stage gains a rule, so its stage prose grows.\n"
_NO_REASON = "type: changed\ndescription: The execute stage gains a rule.\n"


def _allow(phase: str, allowed: int, fragment: str = _PENDING) -> dict:
    return {"phase": phase, "bytes": allowed, "fragment": fragment}


def _sample_tree(root: Path, builder: int, gate: int, fragments: dict[str, str]) -> None:
    """A tree whose builder and gate figures are the two numbers, with these fragments under `changes/`."""
    sets = _sets()
    shared = sorted(set(sets["builder"]) & set(sets["gate"]))
    assert shared == ["skills/ultracode-goal/SKILL.md"]
    _write(root, shared[0], "s" * 100)
    (builder_only,) = sorted(set(sets["builder"]) - set(shared))
    (gate_only,) = sorted(set(sets["gate"]) - set(shared))
    _write(root, builder_only, "b" * (builder - 100))
    _write(root, gate_only, "g" * (gate - 100))
    _write(root, "changes/README.md", "Fragments.\n")
    for name, text in fragments.items():
        _write(root, f"changes/{name}", text)


# Each case: the builder and gate figures, the fragments under changes/, and the allowances.
_GROWTH_CASES = {
    "growth-with-an-allowance-naming-a-pending-fragment": (1110, 1000, {_PENDING: _REASON}, [_allow("builder", 110)]),
    "growth-of-exactly-ten-percent": (1100, 1100, {}, []),
    "allowance-adds-to-the-ten-percent": (1300, 1000, {_PENDING: _REASON}, [_allow("builder", 200)]),
    "figures-no-larger": (900, 1000, {}, []),
    "gate-growth-with-an-allowance": (1000, 1110, {_PENDING: _REASON}, [_allow("gate", 200)]),
    "reason-in-capitals": (1110, 1000, {_PENDING: _REASON.replace("stage prose", "Stage Prose")}, [_allow("builder", 110)]),
    "two-allowances-for-one-phase-add-up": (
        1300,
        1000,
        {_PENDING: _REASON, _OTHER_PENDING: _REASON},
        [_allow("builder", 100), _allow("builder", 100, _OTHER_PENDING)],
    ),
    "builder-figure-eleven-percent-over": (1110, 1000, {}, []),
    "gate-figure-eleven-percent-over": (1000, 1110, {}, []),
    "pending-fragment-with-the-words-and-no-allowance": (1110, 1000, {_PENDING: _REASON}, []),
    "allowance-too-small": (1300, 1000, {_PENDING: _REASON}, [_allow("builder", 199)]),
    "one-of-two-allowances-left-out": (1300, 1000, {_PENDING: _REASON, _OTHER_PENDING: _REASON}, [_allow("builder", 100)]),
    "allowance-for-the-other-phase": (1110, 1000, {_PENDING: _REASON}, [_allow("gate", 500)]),
    "allowance-naming-a-missing-fragment": (1000, 1000, {}, [_allow("builder", 110)]),
    "allowance-naming-a-held-fragment": (1000, 1000, {_HELD_FRAGMENT: _REASON}, [_allow("builder", 110, _HELD_FRAGMENT)]),
    "allowance-naming-a-fragment-without-the-words": (1000, 1000, {_PENDING: _NO_REASON}, [_allow("builder", 110)]),
    "allowance-naming-a-file-that-is-no-fragment": (1000, 1000, {"notes.md": _REASON}, [_allow("builder", 110, "notes.md")]),
    "allowance-naming-a-fragment-with-the-two-words-apart": (
        1000,
        1000,
        {_PENDING: _REASON.replace("stage prose", "stage and prose")},
        [_allow("builder", 110)],
    ),
    "allowance-of-no-bytes": (1000, 1000, {_PENDING: _REASON}, [_allow("builder", 0)]),
    "allowance-for-a-phase-the-sets-do-not-declare": (1000, 1000, {_PENDING: _REASON}, [_allow("planner", 110)]),
}


@pytest.mark.parametrize(
    ("case", "expect"),
    [
        pytest.param(None, None, id="real-tree"),
        pytest.param("growth-with-an-allowance-naming-a-pending-fragment", None, id="growth-with-an-allowance-naming-a-pending-fragment"),
        pytest.param("growth-of-exactly-ten-percent", None, id="growth-of-exactly-ten-percent"),
        pytest.param("allowance-adds-to-the-ten-percent", None, id="an-allowance-adds-to-the-ten-percent"),
        pytest.param("figures-no-larger", None, id="figures-no-larger"),
        pytest.param("gate-growth-with-an-allowance", None, id="gate-growth-with-an-allowance"),
        pytest.param("reason-in-capitals", None, id="reason-words-in-capitals"),
        pytest.param("two-allowances-for-one-phase-add-up", None, id="two-allowances-for-one-phase-add-up"),
        pytest.param("builder-figure-eleven-percent-over", "builder", id="seeded-builder-figure-eleven-percent-over-with-no-allowance"),
        pytest.param("gate-figure-eleven-percent-over", "gate", id="seeded-gate-figure-eleven-percent-over-with-no-allowance"),
        pytest.param(
            "pending-fragment-with-the-words-and-no-allowance",
            "builder",
            id="seeded-a-pending-fragment-with-the-words-and-no-allowance-allows-nothing",
        ),
        pytest.param("allowance-too-small", "builder", id="seeded-an-allowance-too-small-for-the-growth"),
        pytest.param("one-of-two-allowances-left-out", "builder", id="seeded-one-allowance-of-two-left-out"),
        pytest.param("allowance-for-the-other-phase", "builder", id="seeded-an-allowance-for-the-other-phase"),
        pytest.param("allowance-naming-a-missing-fragment", "not under changes/", id="seeded-an-allowance-naming-a-missing-fragment"),
        pytest.param("allowance-naming-a-held-fragment", "baseline record holds", id="seeded-an-allowance-naming-a-fragment-the-record-holds"),
        pytest.param(
            "allowance-naming-a-fragment-without-the-words",
            "does not hold the words",
            id="seeded-an-allowance-naming-a-fragment-without-the-words",
        ),
        pytest.param(
            "allowance-naming-a-file-that-is-no-fragment",
            "not the file name of a change fragment",
            id="seeded-an-allowance-naming-a-file-under-changes-that-is-no-fragment",
        ),
        pytest.param(
            "allowance-naming-a-fragment-with-the-two-words-apart",
            "does not hold the words",
            id="seeded-an-allowance-naming-a-fragment-with-the-two-words-apart",
        ),
        pytest.param("allowance-of-no-bytes", "not a positive number of bytes", id="seeded-an-allowance-of-no-bytes"),
        pytest.param("allowance-for-a-phase-the-sets-do-not-declare", "not a phase", id="seeded-an-allowance-for-a-phase-the-sets-do-not-declare"),
    ],
)
def test_growth_needs_an_allowance(tmp_path, case, expect):
    module = _module()
    if case is None:
        root = _REPO_ROOT
        record = module.read_record(_RECORD)
        allowances = module.read_prose_allowances()
        assert allowances == json.loads(_ALLOWANCES.read_text(encoding="utf-8"))["allowances"]
    else:
        builder, gate, fragments, allowances = _GROWTH_CASES[case]
        root = tmp_path / "tree"
        _sample_tree(root, builder, gate, fragments)
        record = {module.STAGE_PROSE_KEY: dict(_BASELINE_FIGURES), "fragments": [_HELD_FRAGMENT]}
        assert module.tree_stage_prose_figures(root) == {"builder": builder, "gate": gate}
    problems = module.stage_prose_problems(record, root, allowances)
    if expect is None:
        assert problems == []
    else:
        assert problems, "the check reported nothing on a figure that grew past its allowances or on a refused allowance"
        assert all(expect in problem for problem in problems), problems
        assert all("stage prose" in problem for problem in problems), problems


# ---------------------------------------------------------------------------
# The test lines that pin stage wording, written at a tag and recorded now
# ---------------------------------------------------------------------------

_PROSE_TEST = '"""A sample prose test."""\n\n\ndef test_sample_wording():\n    assert "sample" in "a sample stage"\n'
_PROSE_CRLF = _PROSE_TEST.replace("\n", "\r\n")
_PROSE_UNENDED = _PROSE_TEST + "\n# a last line with no line end"
_PROSE_LONE_CR = _PROSE_TEST.replace("\n", "\r")

_GATE_EVAL = """import argparse


def evaluate(args):
    result = {"verdict": "advance"}
    return result


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--trace-output")
    return 0
"""

_SAMPLE_TREE: dict[str, str | bytes] = {
    "changes/sample-change.yaml": "type: changed\n",
    "skills/ultracode-goal/SKILL.md": "# Sample skill\n",
    "skills/ultracode-goal/references/execute.md": "Write the sidecar with `kind` `sample-overrun`.\n",
    "skills/ultracode-goal/references/gate.md": "# Sample gate\n",
    "skills/ultracode-goal/customize.toml": "[workflow]\nsample_key = 1\n",
    "skills/ultracode-goal/scripts/gate_eval.py": _GATE_EVAL,
    "skills/ultracode-goal/scripts/preflight_check.py": 'import argparse\n\nparser = argparse.ArgumentParser()\nparser.add_argument("--project-root")\n',
    "skills/ultracode-goal/scripts/headless_envelope.py": 'CANONICAL_KEYS = ("status",)\n\n\ndef done():\n    return {"status": "complete"}\n',
    "tools/cli/ucg-cli.js": "program.command('sample-install');\n",
    "skills/ultracode-goal/scripts/tests/test_sample_prose.py": _PROSE_TEST,
    "skills/ultracode-goal/scripts/tests/test_crlf_sample_prose.py": _PROSE_CRLF.encode("utf-8"),
    "skills/ultracode-goal/scripts/tests/test_unended_sample_prose.py": _PROSE_UNENDED,
    "skills/ultracode-goal/scripts/tests/nested/test_lone_cr_sample_prose.py": _PROSE_LONE_CR.encode("utf-8"),
    "skills/ultracode-goal/scripts/tests/test_sample.py": _PROSE_TEST,
    "skills/ultracode-goal/scripts/tests/fixtures/fixture_sample_prose.py": _PROSE_TEST,
    "skills/ultracode-goal/scripts/tests/sample_prose.md": _PROSE_TEST,
    "test/test-node-sample_prose.py": _PROSE_TEST,
}

# The prose tests of the sample tree: the ones its count reads.
_SAMPLE_PROSE = (
    "skills/ultracode-goal/scripts/tests/test_sample_prose.py",
    "skills/ultracode-goal/scripts/tests/test_crlf_sample_prose.py",
    "skills/ultracode-goal/scripts/tests/test_unended_sample_prose.py",
    "skills/ultracode-goal/scripts/tests/nested/test_lone_cr_sample_prose.py",
    "test/test-node-sample_prose.py",
)


def _tagged_repo(tmp_path: Path) -> Path:
    """A repository whose tag holds the sample tree, with a later commit and a dirty work tree on top."""
    ucg_git = _ucg_git()
    repo = ucg_git.init(tmp_path / "repo")
    for relative, data in _SAMPLE_TREE.items():
        _write(repo, relative, data)
    ucg_git.commit(repo, "sample tree")
    ucg_git.git(repo, "tag", _TAG)
    # A later commit and an uncommitted edit: neither is the tag's.
    _write(repo, "skills/ultracode-goal/scripts/tests/test_later_sample_prose.py", _PROSE_TEST * 3)
    ucg_git.commit(repo, "a later prose test")
    _write(repo, "skills/ultracode-goal/scripts/tests/test_sample_prose.py", _PROSE_TEST * 5)
    return repo


def _written_at_a_tag(tmp_path, record_property, request) -> None:
    ucg_git = _ucg_git()
    repo = _tagged_repo(tmp_path)
    out = tmp_path / "record.json"
    done = subprocess.run(
        [sys.executable, str(_RECORD_SCRIPT), "--tag", _TAG, "--out", str(out)],
        cwd=repo,
        env=ucg_git.env(),
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert done.returncode == 0, done.stderr
    record = _module().read_record(out)
    tagged = {path: _SAMPLE_TREE[path] for path in _SAMPLE_PROSE}
    expected = sum(_lines_here(data if isinstance(data, bytes) else data.encode("utf-8")) for data in tagged.values())
    assert expected == 5 + 5 + 7 + 5 + 5
    assert record[_module().PROSE_PINS_KEY] == expected


def _recorded_now(tmp_path, record_property, request) -> None:
    module = _module()
    record = module.read_record(_RECORD)
    current = module.tree_prose_pin_lines(_REPO_ROOT)
    assert current == _prose_pin_lines_here(_REPO_ROOT) > 0
    baseline = record[module.PROSE_PINS_KEY]
    assert isinstance(baseline, int) and baseline > 0
    record_property("prose_pin_lines", current)
    record_property("prose_pin_lines_baseline", baseline)
    properties = dict(request.node.user_properties)
    assert properties["prose_pin_lines"] == current
    assert properties["prose_pin_lines_baseline"] == baseline
    again, written = _watched("tree_prose_pin_lines", _REPO_ROOT)
    assert again == current
    assert written == []


@pytest.mark.parametrize(
    "check",
    [
        pytest.param(_written_at_a_tag, id="written-into-the-record-at-a-throwaway-tag"),
        pytest.param(_recorded_now, id="current-number-recorded-beside-the-baseline"),
    ],
)
def test_records_prose_pin_lines(tmp_path, record_property, request, check):
    check(tmp_path, record_property, request)
