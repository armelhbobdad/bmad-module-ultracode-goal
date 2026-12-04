#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for tests/baseline_record.py and the changed-tests list beside the record.

The record holds what every check against the baseline compares with, written
from a release tag alone: the tag, the names of its change fragments, every
file of the two test folders with its sha256 (and, for a Python file that holds
test functions, the sha256 of each one and of the text outside them), and the
public surfaces later checks compare (flags, printed keys, subcommands,
configuration keys, the headless envelope, the escalation and hand-off kinds),
the bytes of stage prose each phase must read, the lines of the tests that pin
stage wording, and the exception sets of the suite's three lints.

The changed-tests list holds one entry per change made to a file the record
holds. The comparison reads the record through the script's reader and passes
only when every such file and test function is as the record holds it, or as
the latest entry naming it records, and every entry records the hash its kind
of change calls for: the text outside the test functions for one that says
`helpers changed`, `extended` or `reviewed list extended`, the file's own for
one on a file with no test function that does not say `removed`.

Every repository here is a real one the shared helper `tests/ucg_git.py` makes
in a temporary folder, with no global or system git configuration; the release,
its files and every value in them are invented. The script is loaded or started
inside each test's body.

Stdlib + pytest only.
"""

from __future__ import annotations

import hashlib
import importlib.util
import itertools
import json
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_REPO_ROOT = _SCRIPTS.parents[2]
_RECORD_SCRIPT = _SCRIPTS / "tests" / "baseline_record.py"
_BASELINE = Path("skills/ultracode-goal/scripts/tests/fixtures/baseline")
_TESTS = Path("skills/ultracode-goal/scripts/tests")

# The throwaway repository's own release: created by these tests, in it alone.
_TAG = "v0.0.1"

_COUNTER = itertools.count()


def _module():
    spec = importlib.util.spec_from_file_location(f"ucg_baseline_record_{next(_COUNTER)}", _RECORD_SCRIPT)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


def _sha(data: str | bytes) -> str:
    return hashlib.sha256(data.encode("utf-8") if isinstance(data, str) else data).hexdigest()


# ---------------------------------------------------------------------------
# Real repositories with no global or system configuration
# ---------------------------------------------------------------------------


def _ucg_git():
    """The shared helper tests/ucg_git.py, loaded inside a test's body."""
    if str(_SCRIPTS / "tests") not in sys.path:
        sys.path.insert(0, str(_SCRIPTS / "tests"))
    import ucg_git

    return ucg_git


def _git(cwd: Path, *args: str) -> str:
    return _ucg_git().git(cwd, *args)


def _commit(repo: Path, message: str) -> None:
    _ucg_git().commit(repo, message)


def _write(root: Path, relative: str | Path, text: str | bytes) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(text, bytes):
        path.write_bytes(text)
    else:
        path.write_bytes(text.encode("utf-8"))
    return path


def _run(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(_RECORD_SCRIPT), *args],
        cwd=repo,
        env=_ucg_git().env(),
        capture_output=True,
        text=True,
        timeout=120,
    )


# ---------------------------------------------------------------------------
# A sample tree whose every recorded value is known here
# ---------------------------------------------------------------------------

# The pieces of a sample test module. Each test function's sha256 is the sha256 of
# its piece; the text outside the test functions is the other pieces, in order,
# without what stands between two statements.
_HEADER = '"""A sample test module."""\n'
_IMPORTS = "import pytest\n"
_TABLE = '_TABLE = (\n    "alpha",  # a comment inside a statement\n    "beta",\n)\n'
_FIXTURE = "@pytest.fixture\ndef sample():\n    return _TABLE\n"
_HELPER = "def _helper():\n    return _TABLE\n"
_TEST_ONE = '@pytest.mark.parametrize(\n    "value",\n    # a comment between the decorator and the function\n    ["alpha", "beta"],\n)\ndef test_one(value):\n    assert value in _helper()\n'
_TEST_TWO = "def test_two(sample):\n    # a comment inside a test\n    assert sample\n"
_TRAILER = "_AFTER = 1\n"
_BETWEEN = "\n\n# a comment between two statements\n\n"


def _sample_module(table: str = _TABLE, one: str = _TEST_ONE, two: str | None = _TEST_TWO, inserted: str = "") -> str:
    parts = [_HEADER + "\n" + _IMPORTS, table, _FIXTURE, _HELPER, one]
    if inserted:
        parts.append(inserted)
    if two is not None:
        parts.append(two)
    parts.append(_TRAILER)
    return _BETWEEN.join(parts)


_SAMPLE_OUTSIDE = _HEADER + _IMPORTS + _TABLE + _FIXTURE + _HELPER + _TRAILER

_NODE_TEST = "const assert = require('node:assert');\nassert.ok(true);\n"
_NODE_PY_TEST = "def test_node_side():\n    assert True\n"

_GATE_EVAL = '''import argparse


def evaluate(args):
    other = {"decoy": 1}
    result = {
        "verdict": "advance",
        "gate_status": "PASS",
    }
    if args.flag:
        result["sweep_scope"] = "full"
    other["decoy_two"] = 2
    result["reasons"] = []
    return result


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--trace-output", required=True)
    parser.add_argument("--profile", choices=["light"])
    parser.add_argument("--epic-level", action="store_true")
    return 0
'''

_PREFLIGHT = '''import argparse


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", required=True)
    parser.add_argument("--assert-armed", action="store_true")
    return 0
'''

_ENVELOPE = '''CANONICAL_KEYS = ("status", "skill", "report")


def blocked():
    return {"status": "blocked", "skill": "sample"}


def done(envelope):
    envelope["status"] = "complete"
    other = {"state": "ignored"}
    return envelope, other
'''

_CUSTOMIZE = """[workflow]
alpha_key = 1
beta_key = "sample"

[other]
gamma_key = 2
"""

_CLI = """const { program } = require('commander');
const sampleInstall = require('./commands/install');
const sampleStatus = require('./commands/status');

for (const command of [sampleInstall, sampleStatus]) {
  program.command(command.command);
}
"""

_STAGE_TEXT = (
    "Write the sidecar with `kind` `sample-overrun`. Map `kind` to `sample-overrun`.\n\n"
    'A split\'s `kind` is `"sample-split"` for a split or `"sample-undriven"` for a row nobody drove.\n\n'
    "A RED of kind `sample-red-kind` is no escalation.\n"
)

_SKILL = "# A sample skill\n"
_GATE_STAGE = "# A sample gate stage\n\nRead the gate files.\n"

_DRIVER = """HANDOFF_KINDS = frozenset({"sample-split", "sample-handed-off"})
BLOCKERS = [{"kind": "sample_dict_kind"}]
"""


def _sample_tree(repo: Path) -> None:
    files: dict[str, str | bytes] = {
        "changes/README.md": "Fragments.\n",
        "changes/alpha-change.yaml": "type: changed\n",
        "changes/beta-change.yaml": "type: fixed\n",
        f"{_TESTS}/test_sample.py": _sample_module(),
        f"{_TESTS}/test_crlf.py": _sample_module().replace("\n", "\r\n").encode("utf-8"),
        f"{_TESTS}/helper_sample.py": "def build():\n    return 1\n",
        f"{_TESTS}/fixtures/sample.md": "A sample fixture.\n",
        f"{_TESTS}/fixtures/stage-kind.md": "Write it with `kind` `fixture-kind`.\n",
        f"{_BASELINE}/record.json": '{"tag": "v0.0.0"}\n',
        f"{_BASELINE}/changed-tests.json": '{"entries": []}\n',
        "test/test-sample.js": _NODE_TEST,
        "test/test-sample.py": _NODE_PY_TEST,
        "test/fixtures/data.json": '{"sample": true}\n',
        "skills/ultracode-goal/scripts/gate_eval.py": _GATE_EVAL,
        "skills/ultracode-goal/scripts/preflight_check.py": _PREFLIGHT,
        "skills/ultracode-goal/scripts/headless_envelope.py": _ENVELOPE,
        "skills/ultracode-goal/scripts/drive_epic.py": _DRIVER,
        "skills/ultracode-goal/customize.toml": _CUSTOMIZE,
        "skills/ultracode-goal/references/execute.md": _STAGE_TEXT,
        "skills/ultracode-goal/SKILL.md": _SKILL,
        "skills/ultracode-goal/references/gate.md": _GATE_STAGE,
        "tools/cli/ucg-cli.js": _CLI,
        "tools/cli/commands/install.js": "module.exports = {\n  command: 'install',\n};\n",
        "tools/cli/commands/status.js": "module.exports = {\n  command: 'status',\n};\n",
        "tools/cli/commands/hidden.js": "module.exports = {\n  command: 'hidden',\n};\n",
    }
    for relative, text in files.items():
        _write(repo, relative, text)


def _tagged_repo(tmp_path: Path) -> Path:
    """A repository whose tag holds the sample tree, with a later commit and a dirty work tree on top."""
    repo = _ucg_git().init(tmp_path / "repo")
    _sample_tree(repo)
    _commit(repo, "sample tree")
    _git(repo, "tag", _TAG)
    # A later commit and an uncommitted edit: neither is the tag's.
    _write(repo, "changes/later-change.yaml", "type: changed\n")
    _write(repo, f"{_TESTS}/test_sample.py", _sample_module(two="def test_two(sample):\n    assert not sample\n"))
    _write(repo, "skills/ultracode-goal/scripts/gate_eval.py", _GATE_EVAL.replace('"verdict"', '"later_key"'))
    _commit(repo, "a later change")
    _write(repo, f"{_TESTS}/test_untracked.py", "def test_untracked():\n    assert True\n")
    _write(repo, "changes/beta-change.yaml", "type: removed\n")
    return repo


# ---------------------------------------------------------------------------
# The record is written from the tag alone
# ---------------------------------------------------------------------------

_EXPECTED_FILES = {
    f"{_TESTS}/test_sample.py",
    f"{_TESTS}/test_crlf.py",
    f"{_TESTS}/helper_sample.py",
    f"{_TESTS}/fixtures/sample.md",
    f"{_TESTS}/fixtures/stage-kind.md",
    "test/test-sample.js",
    "test/test-sample.py",
    "test/fixtures/data.json",
}

_KEYS = sorted(
    [
        "direct_git_test_files",
        "files",
        "fragments",
        "gate_replacing_tests",
        "prose_pin_lines",
        "real_time_bound_tests",
        "stage_prose_bytes",
        "surfaces",
        "tag",
    ]
)

_EXPECTED_SURFACES = {
    "escalation_kinds": ["sample-handed-off", "sample-overrun", "sample-split", "sample-undriven"],
    "gate_eval_flags": ["--epic-level", "--profile", "--trace-output"],
    "gate_eval_keys": ["gate_status", "reasons", "sweep_scope", "verdict"],
    "headless_envelope_keys": ["report", "skill", "status"],
    "headless_envelope_status_values": ["blocked", "complete"],
    "installer_commands": ["install", "status"],
    "preflight_check_flags": ["--assert-armed", "--project-root"],
    "workflow_keys": ["alpha_key", "beta_key"],
}


def _check_values(repo: Path, out: Path) -> None:
    raw = out.read_text(encoding="utf-8")
    data = json.loads(raw)
    assert raw == json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n", "not sorted and indented"
    assert sorted(data) == _KEYS
    record = _module().read_record(out)
    assert sorted(record) == _KEYS
    assert record["tag"] == _TAG
    assert record["fragments"] == ["alpha-change.yaml", "beta-change.yaml"]
    assert set(record["files"]) == _EXPECTED_FILES
    for path in _EXPECTED_FILES:
        tagged = _git(repo, "show", f"{_TAG}:{path}").encode("utf-8") if not path.endswith("test_crlf.py") else None
        if tagged is not None:
            assert record["files"][path]["sha256"] == _sha(tagged), path
    functions = {"test_one": _sha(_TEST_ONE), "test_two": _sha(_TEST_TWO)}
    for name in ("test_sample.py", "test_crlf.py"):
        entry = record["files"][f"{_TESTS}/{name}"]
        assert entry["test_functions"] == functions, name
        assert entry["outside"] == _sha(_SAMPLE_OUTSIDE), name
    crlf = record["files"][f"{_TESTS}/test_crlf.py"]
    assert crlf["sha256"] == _sha(_sample_module().replace("\n", "\r\n"))
    assert record["files"]["test/test-sample.py"]["test_functions"] == {"test_node_side": _sha(_NODE_PY_TEST)}
    for whole in (f"{_TESTS}/helper_sample.py", f"{_TESTS}/fixtures/sample.md", "test/test-sample.js"):
        assert sorted(record["files"][whole]) == ["sha256"], whole
    assert record["surfaces"] == _EXPECTED_SURFACES
    stage = len(_SKILL.encode("utf-8"))
    assert record["stage_prose_bytes"] == {
        "builder": stage + len(_STAGE_TEXT.encode("utf-8")),
        "gate": stage + len(_GATE_STAGE.encode("utf-8")),
    }
    assert record["prose_pin_lines"] == 0
    assert record["direct_git_test_files"] == record["real_time_bound_tests"] == record["gate_replacing_tests"] == []


def _same_bytes_twice(repo: Path, out: Path) -> None:
    first = out.read_bytes()
    _write(repo, f"{_TESTS}/test_sample.py", "def test_rewritten():\n    assert True\n")
    again = repo / "second.json"
    done = _run(repo, "--tag", _TAG, "--out", str(again))
    assert done.returncode == 0, done.stderr
    assert again.read_bytes() == first


def _record_folder_left_out(repo: Path, out: Path) -> None:
    files = _module().read_record(out)["files"]
    assert _git(repo, "ls-tree", "-r", "--name-only", _TAG, "--", str(_BASELINE)).split() == [
        f"{_BASELINE}/changed-tests.json",
        f"{_BASELINE}/record.json",
    ]
    assert [path for path in files if path.startswith(f"{_BASELINE}/")] == []


def _non_tag_refused(repo: Path, out: Path) -> None:
    commit = _git(repo, "rev-parse", "HEAD").strip()
    _git(repo, "branch", "sample-branch")
    for revision in ("main", "sample-branch", commit, "HEAD", "sample-missing-tag"):
        refused = repo / f"refused-{len(revision)}.json"
        done = _run(repo, "--tag", revision, "--out", str(refused))
        assert done.returncode == 1, (revision, done.stdout, done.stderr)
        assert "not a tag" in done.stderr, done.stderr
        assert not refused.exists(), revision


def _unknown_key_ignored(repo: Path, out: Path) -> None:
    module = _module()
    data = json.loads(out.read_text(encoding="utf-8"))
    data["later_figures"] = {"sample": 1}
    extended = repo / "extended.json"
    extended.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    assert module.read_record(extended) == module.read_record(out)
    assert sorted(module.read_record(extended)) == _KEYS


# A second release of the throwaway repository: the sample tree with a few files written over it.
_VARIANT_TAG = "v0.0.2"


def _variant_record(repo: Path, files: dict[str, str | bytes]) -> dict:
    """The record written at the second tag, whose tree is the first tag's with `files` written over it."""
    _git(repo, "checkout", "-q", "-f", _TAG)
    _git(repo, "clean", "-q", "-f", "-d")
    for relative, text in files.items():
        _write(repo, relative, text)
    _commit(repo, "a variant of the sample tree")
    _git(repo, "tag", _VARIANT_TAG)
    out = repo.parent / "variant-record.json"
    done = _run(repo, "--tag", _VARIANT_TAG, "--out", str(out))
    assert done.returncode == 0, done.stderr
    return _module().read_record(out)


def _commands_registered_only(repo: Path, out: Path) -> None:
    # The CLI requires a third command module and never registers it.
    cli = _CLI.replace("const sampleStatus", "const sampleHidden = require('./commands/hidden');\nconst sampleStatus")
    record = _variant_record(repo, {"tools/cli/ucg-cli.js": cli})
    assert record["surfaces"]["installer_commands"] == ["install", "status"]


def _command_by_literal_call(repo: Path, out: Path) -> None:
    cli = _CLI + "program.command('sample-direct <path>').action(() => {});\n"
    record = _variant_record(repo, {"tools/cli/ucg-cli.js": cli})
    assert record["surfaces"]["installer_commands"] == ["install", "sample-direct", "status"]


def _command_name_not_usage(repo: Path, out: Path) -> None:
    status = "module.exports = {\n  command: 'status [directory]',\n};\n"
    record = _variant_record(repo, {"tools/cli/commands/status.js": status})
    assert record["surfaces"]["installer_commands"] == ["install", "status"]


def _test_functions_of_python_files_only(repo: Path, out: Path) -> None:
    # A fixture whose text is a Python test function, in a file that is not a Python file.
    fixture = f"{_TESTS}/fixtures/sample-module.txt"
    record = _variant_record(repo, {fixture: _NODE_PY_TEST})
    assert record["files"][fixture] == {"sha256": _sha(_NODE_PY_TEST)}


def _tests_folder_table_no_kind(repo: Path, out: Path) -> None:
    table = 'HANDOFF_KINDS = frozenset({"sample-test-only"})\n'
    record = _variant_record(repo, {f"{_TESTS}/helper_kinds.py": table})
    assert record["surfaces"]["escalation_kinds"] == _EXPECTED_SURFACES["escalation_kinds"]


def _status_given_by_keyword(repo: Path, out: Path) -> None:
    envelope = _ENVELOPE + '\n\ndef failed():\n    return dict(status="failed", skill="sample")\n'
    record = _variant_record(repo, {"skills/ultracode-goal/scripts/headless_envelope.py": envelope})
    assert record["surfaces"]["headless_envelope_status_values"] == ["blocked", "complete", "failed"]


def _lone_cr_read_as_lf(repo: Path, out: Path) -> None:
    path = f"{_TESTS}/test_cr.py"
    data = _sample_module().replace("\n", "\r").encode("utf-8")
    record = _variant_record(repo, {path: data})
    assert record["files"][path] == {
        "sha256": _sha(data),
        "test_functions": {"test_one": _sha(_TEST_ONE), "test_two": _sha(_TEST_TWO)},
        "outside": _sha(_SAMPLE_OUTSIDE),
    }


def _flags_not_positionals(repo: Path, out: Path) -> None:
    positional = '    parser.add_argument("sample_story")\n    return 0\n'
    record = _variant_record(
        repo,
        {
            "skills/ultracode-goal/scripts/gate_eval.py": _GATE_EVAL.replace("    return 0\n", positional),
            "skills/ultracode-goal/scripts/preflight_check.py": _PREFLIGHT.replace("    return 0\n", positional),
        },
    )
    assert record["surfaces"]["gate_eval_flags"] == _EXPECTED_SURFACES["gate_eval_flags"]
    assert record["surfaces"]["preflight_check_flags"] == _EXPECTED_SURFACES["preflight_check_flags"]


_DIRECT_GIT = 'import subprocess\n\n\ndef test_starts(tmp_path):\n    subprocess.run(["git", "init"], cwd=tmp_path)\n'
_BOUNDED = "import time\n\n\ndef test_bounded():\n    start = time.monotonic()\n    assert time.monotonic() - start < 5\n"
_MATRIX = (
    "import operator_owed\n\n\ndef test_stands_in(monkeypatch):\n"
    '    monkeypatch.setattr(operator_owed, "read_matrix", lambda *a: None)\n'
)
_PROSE = '"""A sample prose test."""\n\n\ndef test_wording():\n    assert "word"\n'


def _sets_and_figures_at_the_tag(repo: Path, out: Path) -> None:
    # The tag's own files, never the later commit's or the work tree's.
    record = _variant_record(
        repo,
        {
            f"{_TESTS}/test_starts_git.py": _DIRECT_GIT,
            f"{_TESTS}/test_bounded_clock.py": _BOUNDED,
            "test/test-stands-in.py": _MATRIX,
            f"{_TESTS}/test_sample_prose.py": _PROSE,
            f"{_TESTS}/fixtures/test_fixture_prose.py": _PROSE,
            "skills/ultracode-goal/SKILL.md": _SKILL * 3,
        },
    )
    assert record["direct_git_test_files"] == [f"{_TESTS}/test_starts_git.py"]
    assert record["real_time_bound_tests"] == [f"{_TESTS}/test_bounded_clock.py::test_bounded"]
    assert record["gate_replacing_tests"] == ["test/test-stands-in.py::test_stands_in"]
    assert record["prose_pin_lines"] == 5
    stage = 3 * len(_SKILL.encode("utf-8"))
    assert record["stage_prose_bytes"] == {
        "builder": stage + len(_STAGE_TEXT.encode("utf-8")),
        "gate": stage + len(_GATE_STAGE.encode("utf-8")),
    }


def _declared_file_missing_refused(repo: Path, out: Path) -> None:
    _git(repo, "checkout", "-q", "-f", _TAG)
    _git(repo, "rm", "-q", "skills/ultracode-goal/references/gate.md")
    _commit(repo, "no gate stage")
    _git(repo, "tag", _VARIANT_TAG)
    refused = repo.parent / "refused-record.json"
    done = _run(repo, "--tag", _VARIANT_TAG, "--out", str(refused))
    assert done.returncode == 1, done.stdout
    assert "references/gate.md" in done.stderr and "gate phase" in done.stderr, done.stderr
    assert not refused.exists()


@pytest.mark.parametrize(
    "check",
    [
        pytest.param(_check_values, id="values-read-at-the-tag"),
        pytest.param(_same_bytes_twice, id="same-bytes-twice"),
        pytest.param(_record_folder_left_out, id="record-folder-left-out"),
        pytest.param(_non_tag_refused, id="non-tag-refused"),
        pytest.param(_unknown_key_ignored, id="reader-reads-an-unknown-key-as-the-same-record"),
        pytest.param(_commands_registered_only, id="installer-commands-only-those-the-cli-registers"),
        pytest.param(_command_by_literal_call, id="installer-command-registered-by-a-literal-call"),
        pytest.param(_command_name_not_usage, id="installer-command-name-not-its-usage-string"),
        pytest.param(_test_functions_of_python_files_only, id="test-functions-read-in-a-python-file-only"),
        pytest.param(_tests_folder_table_no_kind, id="handoff-table-under-a-tests-folder-gives-no-kind"),
        pytest.param(_status_given_by_keyword, id="status-value-given-as-a-keyword"),
        pytest.param(_lone_cr_read_as_lf, id="lone-cr-read-as-lf"),
        pytest.param(_flags_not_positionals, id="flags-hold-no-positional-argument"),
        pytest.param(_sets_and_figures_at_the_tag, id="lint-sets-and-prose-figures-written-at-the-tag"),
        pytest.param(_declared_file_missing_refused, id="stage-prose-file-missing-at-the-tag-refused"),
    ],
)
def test_record_written_from_tag(tmp_path, check):
    repo = _tagged_repo(tmp_path)
    out = tmp_path / "record.json"
    done = _run(repo, "--tag", _TAG, "--out", str(out))
    assert done.returncode == 0, done.stderr
    check(repo, out)


# ---------------------------------------------------------------------------
# Baseline tests unchanged, or listed in the changed-tests list
# ---------------------------------------------------------------------------

_TWO_AGAIN = "def test_two(sample):\n    # a comment inside a test\n    assert sample is not None\n"
_TWO_THIRD = "def test_two(sample):\n    # a comment inside a test\n    assert sample == _TABLE\n"
_TABLE_CHANGED = '_TABLE = (\n    "alpha",  # a comment inside a statement\n    "gamma",\n)\n'
_INSERTED = "def test_inserted():\n    assert True\n"


def _entry(path: str, done: list[str], words: str = "a sample change in the module's own terms", **values) -> dict:
    return {"file": path, "done": done, "words": words, **values}


def _sample_path(name: str) -> str:
    return f"{_TESTS}/{name}"


def _case_function_added(repo: Path) -> list[dict]:
    _write(repo, _sample_path("test_sample.py"), _sample_module(inserted=_INSERTED))
    return []


def _case_function_changed_no_entry(repo: Path) -> list[dict]:
    _write(repo, _sample_path("test_sample.py"), _sample_module(two=_TWO_AGAIN))
    return []


def _case_function_at_its_entry(repo: Path) -> list[dict]:
    _write(repo, _sample_path("test_sample.py"), _sample_module(two=_TWO_AGAIN))
    return [_entry(_sample_path("test_sample.py"), ["changed"], test_functions={"test_two": _sha(_TWO_AGAIN)})]


def _case_function_changed_again(repo: Path) -> list[dict]:
    _write(repo, _sample_path("test_sample.py"), _sample_module(two=_TWO_THIRD))
    return [_entry(_sample_path("test_sample.py"), ["changed"], test_functions={"test_two": _sha(_TWO_AGAIN)})]


def _case_table_changed_no_helpers_entry(repo: Path) -> list[dict]:
    _write(repo, _sample_path("test_sample.py"), _sample_module(table=_TABLE_CHANGED))
    return [_entry(_sample_path("test_sample.py"), ["changed"], test_functions={"test_one": _sha(_TEST_ONE)})]


def _case_table_changed_with_helpers_entry(repo: Path) -> list[dict]:
    _write(repo, _sample_path("test_sample.py"), _sample_module(table=_TABLE_CHANGED))
    outside = _HEADER + _IMPORTS + _TABLE_CHANGED + _FIXTURE + _HELPER + _TRAILER
    return [
        _entry(
            _sample_path("test_sample.py"),
            ["helpers changed"],
            test_functions={"test_one": _sha(_TEST_ONE)},
            outside=_sha(outside),
        )
    ]


def _case_fixture_changed_no_entry(repo: Path) -> list[dict]:
    _write(repo, _sample_path("fixtures/sample.md"), "A sample fixture, changed.\n")
    return []


def _case_fixture_changed_with_entry(repo: Path) -> list[dict]:
    changed = "A sample fixture, changed.\n"
    _write(repo, _sample_path("fixtures/sample.md"), changed)
    return [_entry(_sample_path("fixtures/sample.md"), ["regenerated"], sha256=_sha(changed))]


def _case_entry_names_absent_file(repo: Path) -> list[dict]:
    return [_entry(_sample_path("test_absent.py"), ["changed"], test_functions={"test_absent": _sha("x")})]


def _case_entry_names_absent_function(repo: Path) -> list[dict]:
    return [_entry(_sample_path("test_sample.py"), ["changed"], test_functions={"test_absent": _sha("x")})]


def _case_function_gone_no_entry(repo: Path) -> list[dict]:
    _write(repo, _sample_path("test_sample.py"), _sample_module(two=None))
    return []


def _case_function_removed_with_entry(repo: Path) -> list[dict]:
    _write(repo, _sample_path("test_sample.py"), _sample_module(two=None))
    return [_entry(_sample_path("test_sample.py"), ["removed"], test_functions={"test_two": None})]


def _case_node_test_changed_no_entry(repo: Path) -> list[dict]:
    _write(repo, "test/test-sample.js", _NODE_TEST + "assert.ok(1);\n")
    return []


def _case_words_hold_a_story_key(repo: Path) -> list[dict]:
    _write(repo, _sample_path("test_sample.py"), _sample_module(two=_TWO_AGAIN))
    key = "-".join(["41", "3"])
    return [
        _entry(
            _sample_path("test_sample.py"),
            ["changed"],
            words=f"follows {key} of a plan",
            test_functions={"test_two": _sha(_TWO_AGAIN)},
        )
    ]


_FIXTURE_ONCE = "A sample fixture, changed.\n"
_FIXTURE_TWICE = "A sample fixture, changed twice.\n"
_TABLE_AGAIN = '_TABLE = (\n    "alpha",  # a comment inside a statement\n    "delta",\n)\n'


def _outside_with(table: str) -> str:
    return _HEADER + _IMPORTS + table + _FIXTURE + _HELPER + _TRAILER


def _helpers_entry(table: str) -> dict:
    return _entry(
        _sample_path("test_sample.py"),
        ["helpers changed"],
        test_functions={"test_one": _sha(_TEST_ONE)},
        outside=_sha(_outside_with(table)),
    )


def _fixture_entry(done: list[str], text: str | None = None) -> dict:
    values = {} if text is None else {"sha256": _sha(text)}
    return _entry(_sample_path("fixtures/sample.md"), done, **values)


def _remove(repo: Path, relative: str) -> None:
    (repo / relative).unlink()


def _record_also_holds(repo: Path, relative: str, text: str) -> None:
    """The throwaway record holds one more file, as the tag would have held it."""
    record_path = repo / _BASELINE / "record.json"
    record = json.loads(record_path.read_text(encoding="utf-8"))
    record["files"][relative] = {"sha256": _sha(text)}
    record_path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _case_fixture_removed_with_entry(repo: Path) -> list[dict]:
    _remove(repo, _sample_path("fixtures/sample.md"))
    return [_fixture_entry(["removed"])]


def _case_test_file_removed_with_entry(repo: Path) -> list[dict]:
    _remove(repo, _sample_path("test_sample.py"))
    return [_entry(_sample_path("test_sample.py"), ["removed"], test_functions={"test_one": None, "test_two": None})]


def _case_back_at_the_record_after_entries(repo: Path) -> list[dict]:
    # Each value below was changed by an entry and stands again as the record holds it.
    return [
        _entry(
            _sample_path("test_sample.py"),
            ["changed", "helpers changed"],
            test_functions={"test_two": _sha(_TWO_AGAIN)},
            outside=_sha(_outside_with(_TABLE_CHANGED)),
        ),
        _fixture_entry(["regenerated"], _FIXTURE_ONCE),
    ]


def _case_entry_path_holds_a_key_shape(repo: Path) -> list[dict]:
    # The words are read for the shape of a story key, never the path the entry names.
    key = "-".join(["41", "3"])
    relative = _sample_path(f"fixtures/impl-artifacts/{key}-sample-story.md")
    _record_also_holds(repo, relative, "A sample story file.\n")
    _write(repo, relative, _FIXTURE_ONCE)
    return [_entry(relative, ["regenerated"], sha256=_sha(_FIXTURE_ONCE))]


def _case_fixture_gone_no_entry(repo: Path) -> list[dict]:
    _remove(repo, _sample_path("fixtures/sample.md"))
    return []


def _case_fixture_changed_again(repo: Path) -> list[dict]:
    _write(repo, _sample_path("fixtures/sample.md"), _FIXTURE_TWICE)
    return [_fixture_entry(["regenerated"], _FIXTURE_ONCE)]


def _case_fixture_at_an_earlier_entry(repo: Path) -> list[dict]:
    _write(repo, _sample_path("fixtures/sample.md"), _FIXTURE_ONCE)
    return [_fixture_entry(["regenerated"], _FIXTURE_ONCE), _fixture_entry(["regenerated"], _FIXTURE_TWICE)]


def _case_fixture_gone_after_an_entry_restored_it(repo: Path) -> list[dict]:
    _remove(repo, _sample_path("fixtures/sample.md"))
    return [_fixture_entry(["removed"]), _fixture_entry(["regenerated"], _FIXTURE_ONCE)]


def _case_fixture_present_after_an_entry_removed_it(repo: Path) -> list[dict]:
    _write(repo, _sample_path("fixtures/sample.md"), _FIXTURE_ONCE)
    return [_fixture_entry(["regenerated"], _FIXTURE_ONCE), _fixture_entry(["removed"])]


def _case_helper_script_changed_no_entry(repo: Path) -> list[dict]:
    _write(repo, _sample_path("helper_sample.py"), "def build():\n    return 2\n")
    return []


def _case_function_at_an_earlier_entry(repo: Path) -> list[dict]:
    _write(repo, _sample_path("test_sample.py"), _sample_module(two=_TWO_AGAIN))
    return [
        _entry(_sample_path("test_sample.py"), ["changed"], test_functions={"test_two": _sha(_TWO_AGAIN)}),
        _entry(_sample_path("test_sample.py"), ["changed"], test_functions={"test_two": _sha(_TWO_THIRD)}),
    ]


def _case_table_changed_again(repo: Path) -> list[dict]:
    _write(repo, _sample_path("test_sample.py"), _sample_module(table=_TABLE_AGAIN))
    return [_helpers_entry(_TABLE_CHANGED)]


def _case_table_at_an_earlier_helpers_entry(repo: Path) -> list[dict]:
    _write(repo, _sample_path("test_sample.py"), _sample_module(table=_TABLE_CHANGED))
    return [_helpers_entry(_TABLE_CHANGED), _helpers_entry(_TABLE_AGAIN)]


def _case_test_file_no_longer_parses(repo: Path) -> list[dict]:
    _write(repo, _sample_path("test_sample.py"), _sample_module() + "\ndef test_broken(:\n")
    return []


_ONE_AGAIN = _TEST_ONE.replace("assert value in _helper()", "assert value in _helper() and value")


def _case_two_entries_naming_two_functions(repo: Path) -> list[dict]:
    # Each function stands at the value of the latest entry naming it, not of the file's latest entry.
    _write(repo, _sample_path("test_sample.py"), _sample_module(one=_ONE_AGAIN, two=_TWO_AGAIN))
    return [
        _entry(_sample_path("test_sample.py"), ["changed"], test_functions={"test_two": _sha(_TWO_AGAIN)}),
        _entry(_sample_path("test_sample.py"), ["changed"], test_functions={"test_one": _sha(_ONE_AGAIN)}),
    ]


def _case_helpers_entry_then_a_function_only_entry(repo: Path) -> list[dict]:
    # The outside text stands at the latest entry that records one, though a later entry records none.
    _write(repo, _sample_path("test_sample.py"), _sample_module(table=_TABLE_CHANGED, two=_TWO_AGAIN))
    return [
        _helpers_entry(_TABLE_CHANGED),
        _entry(_sample_path("test_sample.py"), ["changed"], test_functions={"test_two": _sha(_TWO_AGAIN)}),
    ]


def _case_table_changed_no_entry_at_all(repo: Path) -> list[dict]:
    _write(repo, _sample_path("test_sample.py"), _sample_module(table=_TABLE_CHANGED))
    return []


def _outside_entry_without_it(done: list[str]):
    def case(repo: Path) -> list[dict]:
        _write(repo, _sample_path("test_sample.py"), _sample_module(table=_TABLE_CHANGED))
        # The outside text is the record's again by the entry after it, so only the missing value is wrong.
        return [_entry(_sample_path("test_sample.py"), done), _helpers_entry(_TABLE_CHANGED)]

    return case


def _case_fixture_entry_with_no_sha256(repo: Path) -> list[dict]:
    _write(repo, _sample_path("fixtures/sample.md"), _FIXTURE_ONCE)
    return [_fixture_entry(["regenerated"]), _fixture_entry(["regenerated"], _FIXTURE_ONCE)]


def _case_entry_says_nothing_done(repo: Path) -> list[dict]:
    _write(repo, _sample_path("test_sample.py"), _sample_module(two=_TWO_AGAIN))
    return [_entry(_sample_path("test_sample.py"), [], test_functions={"test_two": _sha(_TWO_AGAIN)})]


def _case_entry_done_value_outside_the_list(repo: Path) -> list[dict]:
    _write(repo, _sample_path("test_sample.py"), _sample_module(two=_TWO_AGAIN))
    return [_entry(_sample_path("test_sample.py"), ["changed", "rewritten"], test_functions={"test_two": _sha(_TWO_AGAIN)})]


@pytest.mark.parametrize(
    ("case", "expect"),
    [
        pytest.param(None, None, id="real-tree"),
        pytest.param(_case_function_added, None, id="function-added-with-its-blank-lines"),
        pytest.param(_case_function_at_its_entry, None, id="listed-function-at-its-entry"),
        pytest.param(_case_table_changed_with_helpers_entry, None, id="module-table-changed-with-a-helpers-entry"),
        pytest.param(_case_fixture_changed_with_entry, None, id="fixture-changed-with-its-entry"),
        pytest.param(_case_function_removed_with_entry, None, id="function-removed-with-its-entry"),
        pytest.param(_case_fixture_removed_with_entry, None, id="fixture-removed-with-its-entry"),
        pytest.param(_case_test_file_removed_with_entry, None, id="test-file-removed-with-its-entry"),
        pytest.param(_case_back_at_the_record_after_entries, None, id="values-back-at-the-record-after-their-entries"),
        pytest.param(_case_entry_path_holds_a_key_shape, None, id="entry-path-holds-a-story-key-shape"),
        pytest.param(_case_two_entries_naming_two_functions, None, id="two-entries-for-one-file-naming-two-functions"),
        pytest.param(_case_helpers_entry_then_a_function_only_entry, None, id="helpers-entry-then-an-entry-naming-a-function-only"),
        pytest.param(_case_function_changed_no_entry, "test_two", id="seeded-function-changed-with-no-entry"),
        pytest.param(_case_function_changed_again, "test_two", id="seeded-listed-function-changed-again"),
        pytest.param(_case_table_changed_no_helpers_entry, "outside its test functions", id="seeded-module-table-changed-with-no-helpers-entry"),
        pytest.param(_case_table_changed_no_entry_at_all, "outside its test functions", id="seeded-module-table-changed-with-no-entry-at-all"),
        *(
            pytest.param(
                _outside_entry_without_it([done]),
                f"says {done} and records no sha256 of the text outside",
                id=f"seeded-entry-saying-{done.replace(' ', '-')}-with-no-outside",
            )
            for done in ("helpers changed", "extended", "reviewed list extended")
        ),
        pytest.param(_case_fixture_entry_with_no_sha256, "records no sha256 of the file", id="seeded-fixture-entry-with-no-sha256"),
        pytest.param(_case_fixture_changed_no_entry, "fixtures/sample.md", id="seeded-fixture-changed-with-no-entry"),
        pytest.param(_case_entry_names_absent_file, "test_absent.py", id="seeded-entry-names-a-file-the-record-lacks"),
        pytest.param(_case_entry_names_absent_function, "test_absent", id="seeded-entry-names-a-function-the-record-lacks"),
        pytest.param(_case_function_gone_no_entry, "test_two", id="seeded-function-gone-with-no-entry"),
        pytest.param(_case_node_test_changed_no_entry, "test-sample.js", id="seeded-node-test-changed-with-no-entry"),
        pytest.param(_case_words_hold_a_story_key, "story key", id="seeded-entry-words-hold-a-story-key"),
        pytest.param(_case_fixture_gone_no_entry, "fixtures/sample.md is gone", id="seeded-fixture-gone-with-no-entry"),
        pytest.param(_case_fixture_changed_again, "fixtures/sample.md", id="seeded-fixture-changed-again-after-its-entry"),
        pytest.param(_case_fixture_at_an_earlier_entry, "fixtures/sample.md", id="seeded-fixture-at-an-earlier-entry-not-the-latest"),
        pytest.param(
            _case_fixture_gone_after_an_entry_restored_it,
            "fixtures/sample.md is gone",
            id="seeded-fixture-gone-after-its-latest-entry-restored-it",
        ),
        pytest.param(
            _case_fixture_present_after_an_entry_removed_it,
            "fixtures/sample.md",
            id="seeded-fixture-present-after-its-latest-entry-removed-it",
        ),
        pytest.param(_case_helper_script_changed_no_entry, "helper_sample.py", id="seeded-helper-script-changed-with-no-entry"),
        pytest.param(_case_function_at_an_earlier_entry, "test_two", id="seeded-listed-function-at-an-earlier-entry-not-the-latest"),
        pytest.param(_case_table_changed_again, "outside its test functions", id="seeded-module-table-changed-again-after-its-helpers-entry"),
        pytest.param(
            _case_table_at_an_earlier_helpers_entry,
            "outside its test functions",
            id="seeded-module-table-at-an-earlier-helpers-entry-not-the-latest",
        ),
        pytest.param(_case_test_file_no_longer_parses, "test_one", id="seeded-test-file-that-no-longer-parses"),
        pytest.param(_case_entry_says_nothing_done, "says what was done", id="seeded-entry-says-nothing-was-done"),
        pytest.param(
            _case_entry_done_value_outside_the_list,
            "says what was done",
            id="seeded-entry-says-a-done-value-outside-the-list",
        ),
    ],
)
def test_baseline_tests_unchanged_or_listed(tmp_path, case, expect):
    module = _module()
    refusal = None
    if case is None:
        root = _REPO_ROOT
        record = module.read_record(root / _BASELINE / "record.json")
        entries = module.read_changed_tests(root / _BASELINE / "changed-tests.json")
    else:
        root = _tagged_repo(tmp_path)
        # Put the work tree back at the tag, then make the case's change.
        _git(root, "checkout", "-q", "-f", _TAG)
        _git(root, "clean", "-q", "-f", "-d")
        out = root / _BASELINE / "record.json"
        done = _run(root, "--tag", _TAG, "--out", str(out))
        assert done.returncode == 0, done.stderr
        listing = root / _BASELINE / "changed-tests.json"
        listing.write_text(json.dumps({"entries": case(root)}, indent=2) + "\n", encoding="utf-8")
        record = module.read_record(out)
        try:
            entries = module.read_changed_tests(listing)
        except module.RecordError as error:
            # A list whose entry the reader refuses fails the comparison: the refusal is its problem.
            entries, refusal = [], str(error)
    problems = [refusal] if refusal is not None else module.compare_with_record(record, entries, root)
    if expect is None:
        assert problems == []
    else:
        assert problems, "the comparison reported nothing on a seeded change"
        assert any(expect in problem for problem in problems), problems
