#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""The suite's lints: how its tests start git, read the clock, stand in for the
gate, and which values its seeded data holds.

- A Python test file starts git only through the shared helper
  `tests/ucg_git.py` or `lib/git_call.py`; a process started with the path
  either one's `git_path()` gives starts git directly. The files that started git directly
  at the baseline are the exception set the baseline record lists, and
  `test/test-native-windows.py`, which imports nothing under `skills/`, is the
  one file outside that set that may.
- No test replaces a function `gate_eval.py` holds, or `operator_owed.py`'s
  `read_matrix`, outside the two tests the record lists, whatever name it
  holds the module under (a module loaded from a path constant among them). A mutated copy of
  `gate_eval.py` run as its own process is no replacement, and a test that
  needs a verdict runs `gate_eval.py` on gate files written to disk.
- No test compares the difference of two readings of a real-time clock with a
  constant upper bound, outside the three tests the record lists. CPU time is
  not such a clock.
- Every story key, Epic id, run id, absolute path and address under
  `assets/seeded/` and in the test fixtures the record does not hold is a value
  of `assets/seeded/invented-values.json`, or, in the two capture folders, of
  `assets/seeded/claude-code-values.json` too; every id-shaped and time-shaped
  value matches a pattern the invented list declares, or, outside the two
  capture folders, is one of its outcome words, which a record's outcome gives
  in the place of an id.

The three detectors and their exception sets live in `baseline_record.py`,
which writes the sets into the record at the tag; the lints read them through
its reader. Each case whose id starts with `seeded` writes one violation into
a copy of the folder layout under a temporary folder, and the lint must report
it; the other cases there must pass. `baseline_record.py` is loaded inside each
test's body. Every value written here is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import importlib.util
import itertools
import json
import re
import shutil
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_REPO_ROOT = _SCRIPTS.parents[2]
_RECORD_SCRIPT = _SCRIPTS / "tests" / "baseline_record.py"
_RECORD = _SCRIPTS / "tests" / "fixtures" / "baseline" / "record.json"
_TESTS = "skills/ultracode-goal/scripts/tests"
_GATE_EVAL = "skills/ultracode-goal/scripts/gate_eval.py"

_COUNTER = itertools.count()


def _module():
    spec = importlib.util.spec_from_file_location(f"ucg_baseline_record_{next(_COUNTER)}", _RECORD_SCRIPT)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


def _tree(tmp_path: Path, files: dict[str, str]) -> Path:
    """A copy of the folder layout holding these files, and the real `gate_eval.py`."""
    root = tmp_path / "tree"
    for relative, text in {**files}.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    gate = root / _GATE_EVAL
    gate.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(_REPO_ROOT / _GATE_EVAL, gate)
    return root


def _check_tree(tmp_path, files, expect, problems_of):
    """Run one lint on a copy of the layout: no problem when `expect` is None, else one naming `expect`."""
    module = _module()
    record = module.read_record(_RECORD)
    problems = problems_of(module)(record, _REPO_ROOT if files is None else _tree(tmp_path, files))
    if expect is None:
        assert problems == []
    else:
        assert problems, "the lint reported nothing on a seeded violation"
        assert all(expect in problem for problem in problems), problems


# ---------------------------------------------------------------------------
# Git starts only through the shared helper or the kernel entry point
# ---------------------------------------------------------------------------

# Test files that start git directly at the baseline: the scan must see them on the real tree.
_KNOWN_DIRECT_GIT = (
    f"{_TESTS}/test_claim_check.py",
    f"{_TESTS}/test_gate_trail.py",
    f"{_TESTS}/test_guard_pretooluse.py",
    f"{_TESTS}/test_link_worktree_deps.py",
    f"{_TESTS}/test_mem_common.py",
    f"{_TESTS}/test_preflight_check.py",
)

_NEW = f"{_TESTS}/test_sample_new.py"

# The one test file outside the record's set that may start git directly: it
# runs on native Windows too, so it imports nothing under skills/, and it makes
# its fixture repository with git under the null configuration.
_NATIVE_WINDOWS_MODULE = "test/test-native-windows.py"


def _direct_git_problems(module):
    """The lint, with the module that runs on native Windows added to the record's set."""

    def problems(record: dict, root: Path) -> list[str]:
        listed = [*record[module.DIRECT_GIT_KEY], _NATIVE_WINDOWS_MODULE]
        return module.direct_git_problems({**record, module.DIRECT_GIT_KEY: listed}, root)

    return problems


_GIT_CASES = {
    # Not reported.
    "through-the-helper": (
        _NEW,
        "import ucg_git\n\n\ndef test_sample(tmp_path):\n    repo = ucg_git.init(tmp_path / 'repo')\n"
        "    ucg_git.git(repo, 'status')\n",
    ),
    "through-the-entry-point": (
        _NEW,
        "from lib.git_call import git_call\n\n\ndef test_sample(tmp_path):\n"
        "    git_call(['git', 'status'], cwd=tmp_path, write=False)\n",
    ),
    "through-the-entry-point-under-another-name": (
        _NEW,
        "from lib.git_call import git_call as run_git\n\n\ndef test_sample(tmp_path):\n"
        "    run_git(['git', 'status'], cwd=tmp_path, write=False)\n",
    ),
    "folder-of-the-helpers-git-on-a-path": (
        _NEW,
        "import os\nimport subprocess\nimport sys\n\nimport ucg_git\n\n\ndef test_sample():\n"
        "    folder = os.path.dirname(ucg_git.git_path())\n"
        "    subprocess.run([sys.executable, '-c', 'print(1)'], env={'PATH': folder}, check=True)\n",
    ),
    "argv-held-as-data": (
        _NEW,
        "import subprocess\nimport sys\n\nEXPECTED = ['git', 'status']\n\n\ndef test_sample():\n"
        "    assert decide(['git', 'status']) == EXPECTED\n"
        "    subprocess.run([sys.executable, '-c', 'print(1)'], check=True)\n",
    ),
    "git-code-in-a-string": (
        _NEW,
        "SOURCE = 'import subprocess\\nsubprocess.run([\"git\", \"init\"])\\n'\n\n\ndef test_sample(tmp_path):\n"
        "    (tmp_path / 'tool.py').write_text(SOURCE)\n",
    ),
    "file-in-the-exception-set": (
        f"{_TESTS}/test_mem_common.py",
        "import subprocess\n\n\ndef test_sample(tmp_path):\n    subprocess.run(['git', 'init'], cwd=tmp_path)\n",
    ),
    "the-module-that-runs-on-native-windows": (
        _NATIVE_WINDOWS_MODULE,
        "import subprocess\n\n\ndef test_sample(tmp_path):\n    subprocess.run(['git', 'init'], cwd=tmp_path)\n",
    ),
    "fixture-that-is-no-test-file": (
        f"{_TESTS}/fixtures/sample/test_sample_fixture.py",
        "import subprocess\n\nsubprocess.run(['git', 'init'])\n",
    ),
    "the-shared-helper-itself": (
        f"{_TESTS}/ucg_git.py",
        "import subprocess\n\n\ndef git(cwd, *args):\n    return subprocess.run(['git', *args], cwd=cwd)\n",
    ),
    "a-runner-given-another-program": (
        _NEW,
        "import subprocess\nimport sys\n\n\ndef _run(cmd):\n    return subprocess.run(cmd, check=True)\n\n\n"
        "def test_sample():\n    _run([sys.executable, '-c', 'print(1)'])\n",
    ),
    # Reported.
    "argv-literal": (_NEW, "import subprocess\n\n\ndef test_sample(tmp_path):\n    subprocess.run(['git', 'init'], cwd=tmp_path)\n"),
    "argv-in-a-variable": (
        _NEW,
        "import subprocess\n\n\ndef test_sample(tmp_path):\n    argv = ['git', '-C', str(tmp_path), 'init']\n"
        "    subprocess.run(argv, check=True)\n",
    ),
    "generic-runner": (
        _NEW,
        "import subprocess\n\n\ndef _run(cmd):\n    return subprocess.run(cmd, capture_output=True)\n\n\n"
        "def _git(*args):\n    return _run(['git', *args])\n\n\ndef test_sample():\n    _git('status')\n",
    ),
    "runner-of-a-runner": (
        _NEW,
        "import subprocess\n\n\ndef _start(cmd, cwd):\n    return subprocess.Popen(cmd, cwd=cwd)\n\n\n"
        "def _run(cmd, cwd=None):\n    return _start(cmd, cwd)\n\n\ndef test_sample(tmp_path):\n"
        "    _run(['git', 'init'], cwd=tmp_path)\n",
    ),
    "git-looked-up-on-path": (
        _NEW,
        "import shutil\n\nGIT = shutil.which('git')\n\n\ndef test_sample():\n    assert GIT\n",
    ),
    "exec-of-git": (_NEW, "import os\n\n\ndef test_sample():\n    os.execvp('git', ['git', 'status'])\n"),
    "shell-command": (
        _NEW,
        "import subprocess\n\n\ndef test_sample(tmp_path):\n    subprocess.run('git init -q', shell=True, cwd=tmp_path)\n",
    ),
    "shell-command-built-by-an-f-string": (
        _NEW,
        "import subprocess\n\n\ndef test_sample(tmp_path):\n    subprocess.run(f'git -C {tmp_path} init -q', shell=True)\n",
    ),
    "shell-argv": (
        _NEW,
        "import subprocess\n\n\ndef test_sample(tmp_path):\n    subprocess.run(['bash', '-c', 'cd x && git init'], cwd=tmp_path)\n",
    ),
    "imported-runner-name": (
        _NEW,
        "from subprocess import check_output as run_it\n\n\ndef test_sample():\n    run_it(['git', 'rev-parse', 'HEAD'])\n",
    ),
    "argv-added-together": (
        _NEW,
        "import subprocess\n\nBASE = ['git', '-c', 'user.name=Sample']\n\n\ndef test_sample():\n"
        "    subprocess.check_call(BASE + ['status'])\n",
    ),
    "path-of-git-joined": (
        _NEW,
        "import os\nimport subprocess\n\n\ndef test_sample(folder):\n"
        "    subprocess.run([os.path.join(folder, 'git'), 'status'])\n",
    ),
    "argv-chosen-by-a-condition": (
        _NEW,
        "import subprocess\n\n\ndef test_sample(loud):\n    subprocess.run(['true'] if not loud else ['git', 'status'])\n",
    ),
    "argv-split-from-a-command-line": (
        _NEW,
        "import subprocess\n\n\ndef test_sample(tmp_path):\n    subprocess.run('git remote -v'.split(), cwd=tmp_path)\n",
    ),
    "argv-taken-from-a-loop": (
        _NEW,
        "import subprocess\n\n\ndef test_sample(tmp_path):\n    for argv in (['ls'], ['git', 'status']):\n"
        "        subprocess.run(argv, cwd=tmp_path)\n",
    ),
    "argv-taken-from-a-table": (
        _NEW,
        "import subprocess\n\nARGVS = [['git', 'init']]\n\n\ndef test_sample(tmp_path):\n    subprocess.run(ARGVS[0], cwd=tmp_path)\n",
    ),
    "argv-bound-by-an-assignment-expression": (
        _NEW,
        "import subprocess\n\n\ndef test_sample(tmp_path):\n    if (argv := ['git', 'status']):\n"
        "        subprocess.run(argv, cwd=tmp_path)\n",
    ),
    "argv-named-by-keyword": (
        _NEW,
        "import subprocess\n\n\ndef test_sample(tmp_path):\n    subprocess.run(args=['git', 'init'], cwd=tmp_path)\n",
    ),
    "argv-copied-into-a-list": (
        _NEW,
        "import subprocess\n\nBASE = ('git', '-C', 'repo')\n\n\ndef test_sample():\n    subprocess.run(list(BASE) + ['status'])\n",
    ),
    "argv-split-by-shlex": (
        _NEW,
        "import shlex\nimport subprocess\n\n\ndef test_sample(tmp_path):\n    subprocess.run(shlex.split('git status'), cwd=tmp_path)\n",
    ),
    "program-found-by-the-helpers-lookup": (
        _NEW,
        "import subprocess\n\nimport ucg_git\n\n\ndef test_sample(tmp_path):\n"
        "    subprocess.run([ucg_git.git_path(), 'init'], cwd=tmp_path)\n",
    ),
    "program-found-by-the-entry-points-lookup-under-another-name": (
        _NEW,
        "import subprocess\n\nfrom lib.git_call import git_path as find_program\n\n\ndef test_sample(tmp_path):\n"
        "    subprocess.run([find_program(), 'init'], cwd=tmp_path)\n",
    ),
    "program-found-by-a-lookup-held-in-a-name": (
        _NEW,
        "import subprocess\n\nimport ucg_git as helper\n\nGIT = helper.git_path()\n\n\ndef test_sample(tmp_path):\n"
        "    subprocess.run([GIT, 'init'], cwd=tmp_path)\n",
    ),
    "program-named-by-a-keyword": (
        _NEW,
        "import subprocess\n\n\ndef test_sample(tmp_path):\n    subprocess.run(['status'], executable='/usr/bin/git', cwd=tmp_path)\n",
    ),
    "test-file-under-the-node-test-folder": (
        "test/test-sample-new.py",
        "import subprocess\n\n\ndef test_sample(tmp_path):\n    subprocess.run(['git', 'init'], cwd=tmp_path)\n",
    ),
    "a-name-beside-the-module-that-runs-on-native-windows": (
        "test/test-native-windows-sample.py",
        "import subprocess\n\n\ndef test_sample(tmp_path):\n    subprocess.run(['git', 'init'], cwd=tmp_path)\n",
    ),
    "test-file-in-a-subfolder": (
        f"{_TESTS}/nested/test_sample_nested.py",
        "import subprocess\n\n\ndef test_sample(tmp_path):\n    subprocess.run(['git', 'init'], cwd=tmp_path)\n",
    ),
    "shared-fixture-file": (
        f"{_TESTS}/conftest.py",
        "import subprocess\n\nimport pytest\n\n\n@pytest.fixture\ndef repo(tmp_path):\n"
        "    subprocess.run(['git', 'init'], cwd=tmp_path)\n    return tmp_path\n",
    ),
}


def _git_param(case: str, seeded: bool):
    relative = _GIT_CASES[case][0]
    return pytest.param(case, relative if seeded else None, id=f"seeded-new-test-file-{case}" if seeded else case)


@pytest.mark.parametrize(
    ("case", "expect"),
    [
        pytest.param(None, None, id="real-tree"),
        pytest.param("known", None, id="real-tree-scan-sees-the-known-direct-git-files"),
        *(
            _git_param(case, seeded=False)
            for case in (
                "through-the-helper",
                "through-the-entry-point",
                "through-the-entry-point-under-another-name",
                "folder-of-the-helpers-git-on-a-path",
                "argv-held-as-data",
                "git-code-in-a-string",
                "file-in-the-exception-set",
                "the-module-that-runs-on-native-windows",
                "fixture-that-is-no-test-file",
                "the-shared-helper-itself",
                "a-runner-given-another-program",
            )
        ),
        *(
            _git_param(case, seeded=True)
            for case in (
                "argv-literal",
                "argv-in-a-variable",
                "generic-runner",
                "runner-of-a-runner",
                "git-looked-up-on-path",
                "exec-of-git",
                "shell-command",
                "shell-command-built-by-an-f-string",
                "shell-argv",
                "imported-runner-name",
                "argv-added-together",
                "path-of-git-joined",
                "argv-chosen-by-a-condition",
                "argv-split-from-a-command-line",
                "argv-taken-from-a-loop",
                "argv-taken-from-a-table",
                "argv-bound-by-an-assignment-expression",
                "argv-named-by-keyword",
                "argv-copied-into-a-list",
                "argv-split-by-shlex",
                "program-found-by-the-helpers-lookup",
                "program-found-by-the-entry-points-lookup-under-another-name",
                "program-found-by-a-lookup-held-in-a-name",
                "program-named-by-a-keyword",
                "test-file-under-the-node-test-folder",
                "a-name-beside-the-module-that-runs-on-native-windows",
                "test-file-in-a-subfolder",
                "shared-fixture-file",
            )
        ),
    ],
)
def test_no_new_raw_git_in_tests(tmp_path, case, expect):
    if case == "known":
        module = _module()
        record = module.read_record(_RECORD)
        found = module.direct_git_files(module.tree_python_test_files(_REPO_ROOT))
        assert set(_KNOWN_DIRECT_GIT) <= set(found), found
        assert set(_KNOWN_DIRECT_GIT) <= set(record[module.DIRECT_GIT_KEY])
        return
    files = None if case is None else dict([_GIT_CASES[case]])
    _check_tree(tmp_path, files, expect, _direct_git_problems)


# ---------------------------------------------------------------------------
# No test stands in for the gate or the matrix reader
# ---------------------------------------------------------------------------

_GATE_EXCEPTIONS = [
    f"{_TESTS}/test_gate_trail.py::test_trail_never_reapplies_production_and",
    f"{_TESTS}/test_operator_owed.py::test_a_story_with_no_operator_evidence_ac_is_answered_without_the_matrix",
]

_LOAD = (
    "import importlib.util\nfrom pathlib import Path\n\nSCRIPTS = Path(__file__).resolve().parents[1]\n\n\n"
    "def _load(name):\n    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f'{name}.py')\n"
    "    module = importlib.util.module_from_spec(spec)\n    spec.loader.exec_module(module)\n    return module\n\n\n"
)

# A loader that takes a script's path, as the suite's own tests load a script from a path constant.
_LOAD_FROM_PATH = (
    "import importlib.util\nfrom pathlib import Path\n\nSCRIPTS = Path(__file__).resolve().parents[1]\n\n\n"
    "def _load(path, name):\n    spec = importlib.util.spec_from_file_location(name, path)\n"
    "    module = importlib.util.module_from_spec(spec)\n    spec.loader.exec_module(module)\n    return module\n\n\n"
)

_GATE_CASES = {
    # Not reported.
    "mutated-copy-run-as-its-own-process": (
        "test_sample_mutant.py",
        "import subprocess\nimport sys\nfrom pathlib import Path\n\nSCRIPT = Path(__file__).resolve().parents[1] / 'gate_eval.py'\n\n\n"
        "def test_sample(tmp_path):\n    mutant = tmp_path / 'gate_eval.py'\n"
        "    mutant.write_text(SCRIPT.read_text().replace('PASS', 'FAIL'))\n"
        "    subprocess.run([sys.executable, str(mutant), '--trace-output', str(tmp_path)])\n",
    ),
    "verdict-from-gate-files-on-disk": (
        "test_sample_verdict.py",
        "import json\nimport subprocess\nimport sys\nfrom pathlib import Path\n\n"
        "SCRIPT = Path(__file__).resolve().parents[1] / 'gate_eval.py'\n\n\n"
        "def test_sample(tmp_path):\n    (tmp_path / 'gate-decision.json').write_text(json.dumps({'gate_status': 'PASS'}))\n"
        "    subprocess.run([sys.executable, str(SCRIPT), '--trace-output', str(tmp_path)], check=False)\n",
    ),
    "same-name-on-another-module": (
        "test_sample_other.py",
        _LOAD + "drive_epic = _load('drive_epic')\n\n\ndef test_sample(monkeypatch):\n"
        "    monkeypatch.setattr(drive_epic, 'main', lambda *a: 0)\n",
    ),
    "module-whose-name-holds-the-gate-name": (
        "test_sample_lookalike.py",
        "import gate_eval_sample as lookalike\n\n\ndef test_sample(monkeypatch):\n"
        "    monkeypatch.setattr(lookalike, 'load_gate', lambda *a: {})\n",
    ),
    "matrix-reader-read-not-replaced": (
        "test_sample_reader.py",
        _LOAD + "owed = _load('operator_owed')\n\n\ndef test_sample(tmp_path):\n"
        "    assert owed.read_matrix(tmp_path, '61-1-sample-story', []) is None\n",
    ),
    "another-script-loaded-from-a-path-constant-under-another-name": (
        "test_sample_other.py",
        _LOAD_FROM_PATH + "SCRIPT = SCRIPTS / 'drive_epic.py'\nunder_test = _load(SCRIPT, 'under_test')\n\n\n"
        "def test_sample(monkeypatch):\n    monkeypatch.setattr(under_test, 'evaluate', lambda *a: {})\n",
    ),
    "a-test-the-record-lists": (
        "test_operator_owed.py",
        _LOAD + "owed_mod = _load('operator_owed')\n\n\n"
        "def test_a_story_with_no_operator_evidence_ac_is_answered_without_the_matrix(monkeypatch):\n"
        "    monkeypatch.setattr(owed_mod, 'read_matrix', lambda *a: None)\n",
    ),
    # Reported.
    "matrix-reader-replaced": (
        "test_sample_new.py",
        _LOAD + "owed = _load('operator_owed')\n\n\ndef test_sample_new(monkeypatch):\n"
        "    monkeypatch.setattr(owed, 'read_matrix', lambda *a, **k: None)\n",
    ),
    "matrix-reader-patched-by-name": (
        "test_sample_new.py",
        "from unittest import mock\n\n\ndef test_sample_new():\n"
        "    with mock.patch('operator_owed.read_matrix', return_value=None):\n        pass\n",
    ),
    "gate-function-patched-as-a-decorator": (
        "test_sample_new.py",
        "from unittest import mock\n\n\n@mock.patch('gate_eval.load_gate')\ndef test_sample_new(fake):\n    assert fake\n",
    ),
    "gate-function-patched-as-a-class-decorator": (
        "test_sample_new.py",
        "from unittest import mock\n\n\n@mock.patch('gate_eval.load_gate')\nclass TestSample:\n"
        "    def test_sample_new(self, fake):\n        assert fake\n",
    ),
    "gate-function-patched-on-the-object": (
        "test_sample_new.py",
        "from unittest import mock\n\nimport gate_eval\n\n\ndef test_sample_new():\n"
        "    with mock.patch.object(gate_eval, 'load_gate', return_value={}):\n        pass\n",
    ),
    "gate-function-assigned": (
        "test_sample_new.py",
        _LOAD + "gate = _load('gate_eval')\n\n\ndef test_sample_new():\n    gate.load_gate = lambda *a: {}\n",
    ),
    "gate-function-set-by-setattr": (
        "test_sample_new.py",
        "import gate_eval as ge\n\n\ndef test_sample_new():\n    setattr(ge, 'evaluate', lambda *a: {})\n",
    ),
    "gate-reached-through-another-module": (
        "test_sample_new.py",
        _LOAD + "trail = _load('gate_trail')\n\n\ndef test_sample_new(monkeypatch):\n"
        "    monkeypatch.setattr(trail.gate_eval, 'evaluate', lambda *a: {})\n",
    ),
    "gate-module-replaced-in-the-module-table": (
        "test_sample_new.py",
        "import sys\nimport types\n\n\ndef test_sample_new(monkeypatch):\n"
        "    monkeypatch.setitem(sys.modules, 'gate_eval', types.ModuleType('gate_eval'))\n",
    ),
    "gate-function-deleted": (
        "test_sample_new.py",
        "import gate_eval\n\n\ndef test_sample_new(monkeypatch):\n    monkeypatch.delattr(gate_eval, 'load_gate')\n",
    ),
    "matrix-reader-replaced-at-module-level": (
        "test_sample_new.py",
        _LOAD + "owed = _load('operator_owed')\nowed.read_matrix = lambda *a: None\n\n\ndef test_sample_new():\n    assert owed\n",
    ),
    "matrix-reader-replaced-in-a-test-class": (
        "test_sample_new.py",
        _LOAD + "owed = _load('operator_owed')\n\n\nclass TestSample:\n    def test_sample_new(self, monkeypatch):\n"
        "        monkeypatch.setattr(owed, 'read_matrix', lambda *a: None)\n",
    ),
    "gate-loaded-from-a-path-constant-under-another-name": (
        "test_sample_new.py",
        _LOAD_FROM_PATH + "SCRIPT = SCRIPTS / 'gate_eval.py'\nge = _load(SCRIPT, 'under_test')\n\n\n"
        "def test_sample_new(monkeypatch):\n    monkeypatch.setattr(ge, 'evaluate', lambda *a: {})\n",
    ),
    "gate-function-assigned-on-a-module-loaded-from-a-path-constant": (
        "test_sample_new.py",
        _LOAD_FROM_PATH + "SCRIPT = SCRIPTS / 'gate_eval.py'\nge = _load(SCRIPT, 'under_test')\n\n\n"
        "def test_sample_new():\n    ge.evaluate = lambda *a: {}\n",
    ),
    "matrix-reader-loaded-from-a-path-constant-two-names-away": (
        "test_sample_new.py",
        _LOAD_FROM_PATH + "OWED = 'operator_owed.py'\nSCRIPT = SCRIPTS / OWED\nloaded = _load(SCRIPT, 'under_test')\n\n\n"
        "def test_sample_new(monkeypatch):\n    module = loaded\n    monkeypatch.setattr(module, 'read_matrix', lambda *a: None)\n",
    ),
    "listed-test-name-in-another-file": (
        "test_sample_new.py",
        _LOAD + "owed_mod = _load('operator_owed')\n\n\n"
        "def test_a_story_with_no_operator_evidence_ac_is_answered_without_the_matrix(monkeypatch):\n"
        "    monkeypatch.setattr(owed_mod, 'read_matrix', lambda *a: None)\n",
    ),
}


def _gate_param(case: str, seeded: bool):
    relative = f"{_TESTS}/{_GATE_CASES[case][0]}"
    return pytest.param(case, relative if seeded else None, id=f"seeded-{case}" if seeded else case)


@pytest.mark.parametrize(
    ("case", "expect"),
    [
        pytest.param(None, None, id="real-tree"),
        pytest.param("known", None, id="real-tree-lint-sees-the-two-listed-tests"),
        *(
            _gate_param(case, seeded=False)
            for case in (
                "mutated-copy-run-as-its-own-process",
                "verdict-from-gate-files-on-disk",
                "same-name-on-another-module",
                "module-whose-name-holds-the-gate-name",
                "matrix-reader-read-not-replaced",
                "another-script-loaded-from-a-path-constant-under-another-name",
                "a-test-the-record-lists",
            )
        ),
        *(
            _gate_param(case, seeded=True)
            for case in (
                "matrix-reader-replaced",
                "matrix-reader-patched-by-name",
                "gate-function-patched-as-a-decorator",
                "gate-function-patched-as-a-class-decorator",
                "gate-function-patched-on-the-object",
                "gate-function-assigned",
                "gate-function-set-by-setattr",
                "gate-reached-through-another-module",
                "gate-module-replaced-in-the-module-table",
                "gate-function-deleted",
                "matrix-reader-replaced-at-module-level",
                "matrix-reader-replaced-in-a-test-class",
                "gate-loaded-from-a-path-constant-under-another-name",
                "gate-function-assigned-on-a-module-loaded-from-a-path-constant",
                "matrix-reader-loaded-from-a-path-constant-two-names-away",
                "listed-test-name-in-another-file",
            )
        ),
    ],
)
def test_no_gate_or_tea_mock(tmp_path, case, expect):
    if case == "known":
        module = _module()
        record = module.read_record(_RECORD)
        assert record[module.GATE_REPLACING_KEY] == _GATE_EXCEPTIONS
        gate = (_REPO_ROOT / _GATE_EVAL).read_text(encoding="utf-8")
        found = module.gate_replacements(module.tree_python_test_files(_REPO_ROOT), module.gate_functions(gate))
        assert set(_GATE_EXCEPTIONS) <= set(found), found
        return
    files = None if case is None else {f"{_TESTS}/{_GATE_CASES[case][0]}": _GATE_CASES[case][1]}
    _check_tree(tmp_path, files, expect, lambda module: module.gate_replacement_problems)


# ---------------------------------------------------------------------------
# No new bound on a real-time interval
# ---------------------------------------------------------------------------

_CLOCK_EXCEPTIONS = [
    f"{_TESTS}/test_guard_pretooluse.py::test_one_long_path_word_under_a_latch_is_decided_in_time",
    f"{_TESTS}/test_health_check_fp.py::test_a_hanging_gh_is_stopped_with_everything_it_started",
    f"{_TESTS}/test_health_check_fp.py::test_run_stops_a_call_and_everything_it_started_at_the_limit",
]

_CLOCK_CASES = {
    # Not reported.
    "cpu-time-bounded": (
        "test_sample_new.py",
        "import time\n\n\ndef test_sample_new():\n    start = time.process_time()\n    work()\n"
        "    assert time.process_time() - start < 1.0\n",
    ),
    "lower-bound": (
        "test_sample_new.py",
        "import time\n\n\ndef test_sample_new():\n    start = time.monotonic()\n    work()\n"
        "    waited = time.monotonic() - start\n    assert waited >= 0.4\n",
    ),
    "deadline-polling": (
        "test_sample_new.py",
        "import time\n\n\ndef test_sample_new():\n    deadline = time.monotonic() + 5\n"
        "    while not ready() and time.monotonic() < deadline:\n        time.sleep(0.05)\n",
    ),
    "one-reading-against-a-script-clock": (
        "test_sample_new.py",
        "import time\n\n\ndef test_sample_new():\n    now = clock.now_ms()\n    assert abs(now - time.time() * 1000) < 60_000\n",
    ),
    "interval-against-another-interval": (
        "test_sample_new.py",
        "import time\n\n\ndef test_sample_new():\n    a = time.perf_counter()\n    work()\n    b = time.perf_counter()\n"
        "    work()\n    c = time.perf_counter()\n    assert b - a < c - b\n",
    ),
    "interval-against-an-inline-interval": (
        "test_sample_new.py",
        "import time\n\nSTARTED = time.perf_counter()\n\n\ndef test_sample_new():\n    a = time.perf_counter()\n    work()\n"
        "    assert time.perf_counter() - a < time.perf_counter() - STARTED\n",
    ),
    "a-test-the-record-lists": (
        "test_guard_pretooluse.py",
        "import time\n\n\ndef test_one_long_path_word_under_a_latch_is_decided_in_time():\n"
        "    start = time.perf_counter()\n    work()\n    assert time.perf_counter() - start < 300.0\n",
    ),
    # Reported.
    "perf-counter-difference-under-one-second": (
        "test_sample_new.py",
        "import time\n\n\ndef test_sample_new():\n    start = time.perf_counter()\n    work()\n"
        "    elapsed = time.perf_counter() - start\n    assert elapsed < 1.0\n",
    ),
    "wall-clock-difference-inline": (
        "test_sample_new.py",
        "import time\n\n\ndef test_sample_new():\n    start = time.time()\n    work()\n    assert time.time() - start <= 2\n",
    ),
    "bound-from-a-script-constant": (
        "test_sample_new.py",
        "import time\n\n\ndef test_sample_new(mod):\n    start = time.monotonic()\n    work()\n"
        "    assert time.monotonic() - start < 1.0 + 3 * mod.KILL_WAIT_SEC + 5\n",
    ),
    "bound-on-the-left": (
        "test_sample_new.py",
        "import time\n\n\ndef test_sample_new():\n    start = time.monotonic()\n    work()\n"
        "    assert 5 > time.monotonic() - start\n",
    ),
    "imported-clock-name": (
        "test_sample_new.py",
        "from time import perf_counter\n\n\ndef test_sample_new():\n    start = perf_counter()\n    work()\n"
        "    assert perf_counter() - start < 1\n",
    ),
    "aliased-clock-module": (
        "test_sample_new.py",
        "import time as clock\n\n\ndef test_sample_new():\n    start = clock.monotonic_ns()\n    work()\n"
        "    end = clock.monotonic_ns()\n    took = end - start\n    assert took < 10**9\n",
    ),
    "scaled-difference": (
        "test_sample_new.py",
        "import time\n\n\ndef test_sample_new():\n    start = time.perf_counter()\n    work()\n"
        "    assert (time.perf_counter() - start) * 1000 < 500\n",
    ),
    "scaled-difference-constant-first": (
        "test_sample_new.py",
        "import time\n\n\ndef test_sample_new():\n    start = time.perf_counter()\n    work()\n"
        "    assert 1000 * (time.perf_counter() - start) < 500\n",
    ),
    "difference-in-a-call": (
        "test_sample_new.py",
        "import time\n\n\ndef test_sample_new():\n    start = time.monotonic()\n    work()\n"
        "    assert abs(time.monotonic() - start) < 2\n",
    ),
    "chained-comparison": (
        "test_sample_new.py",
        "import time\n\n\ndef test_sample_new():\n    start = time.time()\n    work()\n"
        "    assert 0 <= time.time() - start < 3\n",
    ),
    "method-of-a-test-class": (
        "test_sample_new.py",
        "import time\n\n\nclass TestSample:\n    def test_sample_new(self):\n        start = time.perf_counter()\n"
        "        work()\n        assert time.perf_counter() - start < 1\n",
    ),
    "listed-test-name-in-another-file": (
        "test_sample_new.py",
        "import time\n\n\ndef test_one_long_path_word_under_a_latch_is_decided_in_time():\n"
        "    start = time.perf_counter()\n    work()\n    assert time.perf_counter() - start < 300.0\n",
    ),
}


def _clock_param(case: str, seeded: bool):
    relative = f"{_TESTS}/{_CLOCK_CASES[case][0]}"
    return pytest.param(case, relative if seeded else None, id=f"seeded-{case}" if seeded else case)


@pytest.mark.parametrize(
    ("case", "expect"),
    [
        pytest.param(None, None, id="real-tree"),
        pytest.param("known", None, id="real-tree-lint-sees-the-three-listed-tests"),
        *(
            _clock_param(case, seeded=False)
            for case in (
                "cpu-time-bounded",
                "lower-bound",
                "deadline-polling",
                "one-reading-against-a-script-clock",
                "interval-against-another-interval",
                "interval-against-an-inline-interval",
                "a-test-the-record-lists",
            )
        ),
        *(
            _clock_param(case, seeded=True)
            for case in (
                "perf-counter-difference-under-one-second",
                "wall-clock-difference-inline",
                "bound-from-a-script-constant",
                "bound-on-the-left",
                "imported-clock-name",
                "aliased-clock-module",
                "scaled-difference",
                "scaled-difference-constant-first",
                "difference-in-a-call",
                "chained-comparison",
                "method-of-a-test-class",
                "listed-test-name-in-another-file",
            )
        ),
    ],
)
def test_no_new_wall_clock_bound(tmp_path, case, expect):
    if case == "known":
        module = _module()
        record = module.read_record(_RECORD)
        assert record[module.REAL_TIME_KEY] == _CLOCK_EXCEPTIONS
        found = module.real_time_bounds(module.tree_python_test_files(_REPO_ROOT))
        assert set(_CLOCK_EXCEPTIONS) <= set(found), found
        return
    files = None if case is None else {f"{_TESTS}/{_CLOCK_CASES[case][0]}": _CLOCK_CASES[case][1]}
    _check_tree(tmp_path, files, expect, lambda module: module.real_time_problems)


# ---------------------------------------------------------------------------
# The seeded data and the new fixtures hold invented values only
# ---------------------------------------------------------------------------

_SEEDED = "skills/ultracode-goal/assets/seeded"
_INVENTED = f"{_SEEDED}/invented-values.json"
_CLAUDE_CODE = f"{_SEEDED}/claude-code-values.json"
_CAPTURES = (f"{_SEEDED}/hook-inputs/", f"{_SEEDED}/transcript-shapes/")
_SCANNED = (f"{_SEEDED}/", f"{_TESTS}/fixtures/", "test/fixtures/")
_RECORD_FOLDER = f"{_TESTS}/fixtures/baseline/"

_URL = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://[^\s\"'<>()\[\]{}`|\\]+")
_MAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
_PATH = re.compile(r"(?:(?<=^)|(?<=[\s\"'=(\[{<>`,]))(?:~|[A-Za-z]:)?[/\\][^\s\"'<>()\[\]{}`,;|&*?]*")
_TIME = re.compile(
    r"(?<![\w.:-])\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?)?(?![\w:])"
    r"|(?<![A-Za-z0-9])\d{8}T\d{6}Z?(?![A-Za-z0-9])"
)
_UUID = re.compile(r"(?<![\w-])[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}(?![\w-])")
_HEX = re.compile(r"(?<![\w-])(?=[0-9a-f]*[a-f])(?=[0-9a-f]*[0-9])[0-9a-f]{7,64}(?![\w-])")
_TRIM = ".,:;!?"


def _epoch(number) -> bool:
    """A number in the range of a time in seconds or in milliseconds since 1970."""
    return 1e9 <= abs(number) < 1e10 or 1e12 <= abs(number) < 1e13


class _Lists:
    """The invented list and the Claude Code list, as the scan reads them."""

    def __init__(self, root: Path):
        invented = json.loads((root / _INVENTED).read_text(encoding="utf-8"))
        claude_code = json.loads((root / _CLAUDE_CODE).read_text(encoding="utf-8"))
        self.listed = {
            "story key": set(invented["story keys"]),
            "epic id": set(invented["epic ids"]),
            "run id": set(invented["run ids"]),
            "path": set(invented["paths"]),
            "address": set(invented["addresses"]),
        }
        keys = invented["keys"]
        self.kind_keys = {kind: set(keys[kind]) for kind in ("story key", "epic id", "run id")}
        self.id_keys = set(keys["id"])
        self.time_keys = set(keys["time"])
        self.patterns = {kind: re.compile(pattern) for kind, pattern in invented["patterns"].items()}
        self.outcome_words = set(invented["outcome words"])
        self.claude_code = set(claude_code["values"]) | set(claude_code["keys"])

    def matches(self, token: str) -> bool:
        return any(pattern.fullmatch(token) for pattern in self.patterns.values())


def _pairs(data, key=None):
    """Each scalar of a JSON value, with the key it stands under."""
    if isinstance(data, dict):
        for name, value in data.items():
            yield from _pairs(value, name)
    elif isinstance(data, list):
        for value in data:
            yield from _pairs(value, key)
    else:
        yield key, data


def _value_problems(key, value, lists: _Lists, capture: bool) -> list[str]:
    """What one value holds that neither list has, nor any pattern matches."""
    if value is None or isinstance(value, bool):
        return []
    if isinstance(value, (int, float)):
        text = str(value)
        found = [f"the {kind} {text} is in neither list" for kind, keys in lists.kind_keys.items() if key in keys and text not in lists.listed[kind]]
        if (key in lists.id_keys or key in lists.time_keys or _epoch(value)) and not lists.matches(text):
            found.append(f"the id- or time-shaped number {text} matches no pattern of the invented list")
        return found
    if not isinstance(value, str) or (capture and value in lists.claude_code):
        return []

    def known(kind: str, token: str) -> bool:
        return token in lists.listed[kind]

    found = [f"the {kind} {value!r} is in neither list" for kind, keys in lists.kind_keys.items() if key in keys and not known(kind, value)]
    rest = value
    for pattern in (_URL, _MAIL):
        for token in (match.rstrip(_TRIM) for match in pattern.findall(rest)):
            if not known("address", token):
                found.append(f"the address {token!r} is in neither list")
        rest = pattern.sub(" ", rest)
    for token in (match.rstrip(_TRIM) for match in _PATH.findall(rest)):
        if re.search(r"[A-Za-z0-9]", token) and not known("path", token):
            found.append(f"the path {token!r} is in neither list")
    shaped = [*_TIME.findall(value), *_UUID.findall(value), *_HEX.findall(value)]
    if key in lists.id_keys or key in lists.time_keys:
        shaped.append(value)
    for token in shaped:
        if not lists.matches(token) and (capture or token not in lists.outcome_words):
            found.append(f"the id- or time-shaped value {token!r} matches no pattern of the invented list")
    return found


def _scanned_files(root: Path, record: dict) -> list[str]:
    """The seeded data and the test fixtures the record does not hold, the record's own folder and the two lists aside."""
    found = []
    for top in _SCANNED:
        base = root / top
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            relative = path.relative_to(root).as_posix()
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            if relative in (_INVENTED, _CLAUDE_CODE) or relative.startswith(_RECORD_FOLDER) or relative in record["files"]:
                continue
            found.append(relative)
    return found


def _seeded_scan(root: Path, record: dict, lists: _Lists) -> list[str]:
    problems = []
    for relative in _scanned_files(root, record):
        capture = relative.startswith(_CAPTURES)
        data = (root / relative).read_bytes()
        if b"\0" in data:
            continue
        text = data.decode("utf-8", errors="replace")
        if relative.endswith((".json", ".jsonl")):
            try:
                documents = [json.loads(text)] if relative.endswith(".json") else [json.loads(line) for line in text.splitlines() if line.strip()]
            except ValueError as error:
                problems.append(f"{relative}: does not parse as JSON: {error}")
                continue
            pairs = [pair for document in documents for pair in _pairs(document)]
        else:
            pairs = [(None, text)]
        for key, value in pairs:
            problems.extend(f"{relative}: {problem}" for problem in _value_problems(key, value, lists, capture))
    return problems


_COPIED = f"{_SEEDED}/records/segment-record.jsonl"
_UNLISTED_PATH = "/srv/unlisted-sample/bin/python3"


def _copy_with(line: dict) -> str:
    """The seeded segment record, with one more line."""
    return (_REPO_ROOT / _COPIED).read_text(encoding="utf-8") + json.dumps(line, sort_keys=True) + "\n"


_LISTED = {
    "story": "61-1-sample-story",
    "run": "epic-61-20260101T000000Z",
    "segment": "seg-20260101T000000Z",
    "real_path": "/opt/sample-tools/bin/git",
    "remote": "https://example.invalid/sample-owner/sample-repository.git",
}

_INVENTED_CASES = {
    # Not reported.
    "fixture-the-record-holds-by-its-path": (
        f"{_TESTS}/fixtures/ucg_status/status_render_writes.py.txt",
        f"PATH = {_UNLISTED_PATH!r}\n",
    ),
    "the-record-folder": (f"{_RECORD_FOLDER}sample.json", json.dumps({"real_path": _UNLISTED_PATH})),
    "listed-values-in-a-new-fixture": (f"{_TESTS}/fixtures/sample-new/values.json", json.dumps(_LISTED)),
    # The value the seeded case below reports outside the two capture folders.
    "claude-code-values-in-a-capture-folder": (
        f"{_SEEDED}/hook-inputs/sample-pre-tool-use.json",
        json.dumps(
            {"hook_event_name": "PreToolUse", "tool_name": "Bash", "session_id": "00000000-0000-4000-8000-000000000001", "story": "PreToolUse"}
        ),
    ),
    "invented-times-and-ids": (
        f"{_SEEDED}/records/sample-times.jsonl",
        json.dumps({"timestamp": "2026-01-01T00:00:05Z", "pid": 424201, "at": 1767225605, "note": "commit 0123456789abcdef"}) + "\n",
    ),
    # The words the seeded case below reports inside a capture folder.
    "outcome-words-outside-the-capture-folders": (
        f"{_TESTS}/fixtures/sample-new/outcome.json",
        json.dumps({"outcome": {"fork": {"agent_id": "present", "session_id": "parent"}, "subagent": {"agent_id": "absent", "session_id": "other"}}}),
    ),
    # Reported.
    "fixture-copy-holds-a-path-in-neither-list": (
        f"{_TESTS}/fixtures/sample-copy/segment-record.jsonl",
        "copy:" + json.dumps({"entry": "interpreter", "real_path": _UNLISTED_PATH, "schema": 1, "segment": "seg-20260101T000000Z"}),
    ),
    "seeded-record-holds-a-path-in-neither-list": (
        _COPIED,
        "copy:" + json.dumps({"entry": "tool-paths", "gh": "/srv/unlisted-sample/bin/gh", "schema": 1}),
    ),
    "path-in-free-text": (f"{_TESTS}/fixtures/sample-new/notes.md", f"The tool ran from {_UNLISTED_PATH} today.\n"),
    "windows-path": (f"{_TESTS}/fixtures/sample-new/notes.json", json.dumps({"cwd": "C:\\Users\\sample-unlisted\\work"})),
    "story-key-in-neither-list": (f"{_TESTS}/fixtures/sample-new/story.json", json.dumps({"story": "61-7-unlisted-story"})),
    "epic-id-in-neither-list": (f"{_TESTS}/fixtures/sample-new/epic.json", json.dumps({"epic": "77"})),
    "epic-id-number-in-neither-list": (f"{_TESTS}/fixtures/sample-new/epic-number.json", json.dumps({"epic_id": 77})),
    "path-inside-a-list": (f"{_TESTS}/fixtures/sample-new/paths.json", json.dumps({"paths": ["/opt/sample-tools/bin/gh", _UNLISTED_PATH]})),
    "run-id-in-neither-list": (f"{_TESTS}/fixtures/sample-new/run.json", json.dumps({"run": "epic-61-20260101T000009Z-unlisted"})),
    "url-in-neither-list": (f"{_TESTS}/fixtures/sample-new/url.json", json.dumps({"remote": "https://unlisted.example.invalid/x.git"})),
    "mail-address-in-neither-list": (f"{_TESTS}/fixtures/sample-new/mail.md", "Write to unlisted-sample@example.invalid.\n"),
    "id-shaped-value-matches-no-pattern": (
        f"{_TESTS}/fixtures/sample-new/session.json",
        json.dumps({"session_id": "unlisted-session-sample"}),
    ),
    "uuid-matches-no-pattern": (f"{_TESTS}/fixtures/sample-new/uuid.md", "session 12345678-90ab-4cde-8f01-23456789abcd\n"),
    "hex-id-inside-a-value-matches-no-pattern": (f"{_TESTS}/fixtures/sample-new/red.json", json.dumps({"red": "pin-mismatch:a.md:fedcba9876543210"})),
    "time-shaped-value-matches-no-pattern": (f"{_TESTS}/fixtures/sample-new/time.json", json.dumps({"note": "seen at 2025-03-04T05:06:07Z"})),
    "number-id-matches-no-pattern": (f"{_TESTS}/fixtures/sample-new/pid.json", json.dumps({"pid": 31337})),
    "epoch-number-matches-no-pattern": (f"{_TESTS}/fixtures/sample-new/epoch.json", json.dumps({"count": 1700000000})),
    "time-keyed-number-matches-no-pattern": (f"{_TESTS}/fixtures/sample-new/started.json", json.dumps({"timestamp": 42})),
    "claude-code-value-outside-the-capture-folders": (f"{_TESTS}/fixtures/sample-new/story-cc.json", json.dumps({"story": "PreToolUse"})),
    "outcome-word-in-a-capture-folder": (f"{_SEEDED}/hook-inputs/sample-agent-call.json", json.dumps({"agent_id": "absent"})),
    "fixture-under-the-node-test-folder": ("test/fixtures/sample-new/data.json", json.dumps({"real_path": _UNLISTED_PATH})),
    "value-that-does-not-parse": (f"{_SEEDED}/records/sample-broken.jsonl", '{"story": \n'),
}


def _invented_param(case: str, seeded: bool):
    relative = _INVENTED_CASES[case][0]
    return pytest.param(case, relative if seeded else None, id=f"seeded-{case}" if seeded else case)


def _shapes_of_the_lists(lists: _Lists, root: Path) -> None:
    claude_code = json.loads((root / _CLAUDE_CODE).read_text(encoding="utf-8"))
    for section in ("keys", "values"):
        assert claude_code[section] and all(isinstance(item, str) and item for item in claude_code[section]), section
    invented = json.loads((root / _INVENTED).read_text(encoding="utf-8"))
    kinds = set(invented["patterns"])
    assert {"time", "compact time", "epoch seconds", "run id", "segment id", "session id", "process id"} <= kinds, kinds
    for kind, pattern in invented["patterns"].items():
        assert pattern.startswith("^") and pattern.endswith("$"), kind
        re.compile(pattern)
    # Every listed value is one the patterns let through where it is id- or time-shaped.
    for kind in ("story key", "run id", "path", "address"):
        for value in lists.listed[kind]:
            assert _value_problems(None, value, lists, capture=False) == [], value


@pytest.mark.parametrize(
    ("case", "expect"),
    [
        pytest.param(None, None, id="real-tree"),
        pytest.param("shapes", None, id="lists-declare-patterns-and-claude-code-key-names"),
        *(
            _invented_param(case, seeded=False)
            for case in (
                "fixture-the-record-holds-by-its-path",
                "the-record-folder",
                "listed-values-in-a-new-fixture",
                "claude-code-values-in-a-capture-folder",
                "invented-times-and-ids",
                "outcome-words-outside-the-capture-folders",
            )
        ),
        *(
            _invented_param(case, seeded=True)
            for case in (
                "fixture-copy-holds-a-path-in-neither-list",
                "seeded-record-holds-a-path-in-neither-list",
                "path-in-free-text",
                "windows-path",
                "story-key-in-neither-list",
                "epic-id-in-neither-list",
                "epic-id-number-in-neither-list",
                "run-id-in-neither-list",
                "url-in-neither-list",
                "mail-address-in-neither-list",
                "id-shaped-value-matches-no-pattern",
                "uuid-matches-no-pattern",
                "hex-id-inside-a-value-matches-no-pattern",
                "time-shaped-value-matches-no-pattern",
                "number-id-matches-no-pattern",
                "epoch-number-matches-no-pattern",
                "time-keyed-number-matches-no-pattern",
                "claude-code-value-outside-the-capture-folders",
                "outcome-word-in-a-capture-folder",
                "fixture-under-the-node-test-folder",
                "path-inside-a-list",
                "value-that-does-not-parse",
            )
        ),
    ],
)
def test_seeded_data_invented_only(tmp_path, case, expect):
    module = _module()
    record = module.read_record(_RECORD)
    lists = _Lists(_REPO_ROOT)
    if case == "shapes":
        _shapes_of_the_lists(lists, _REPO_ROOT)
        return
    if case is None:
        root = _REPO_ROOT
    else:
        relative, text = _INVENTED_CASES[case]
        if text.startswith("copy:"):
            text = _copy_with(json.loads(text[len("copy:") :]))
        root = _tree(tmp_path, {relative: text})
    problems = _seeded_scan(root, record, lists)
    if expect is None:
        assert problems == []
    else:
        assert problems, "the scan reported nothing on a seeded value"
        assert all(problem.startswith(expect) for problem in problems), problems
