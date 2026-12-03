#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Every script in scripts/ carries a PEP 723 `# /// script` header, and every
header UCG ships declares one Python range.

The stage references run each script as `uv run {skill-root}/scripts/<name>.py`
from inside the user's project. Without the header, uv treats the script as
part of whatever project encloses the installed skill and sets that project up
first, which fails when the project's own dependencies do not resolve. With the
header, uv builds the script's environment from the header alone.
mutate_check.py was the one script without it (issue #158), and runs fell back
to `uv run --no-project`. test_mutate_check.py drives that case for real.

Scanned for the header: the top-level scripts and the two hooks, which the
hook commands in .claude/settings.local.json also start with `uv run`.

Scanned for the range: every Python file under skills/ that carries a header.
A shipped script, hook or lib/ module, and a helper script under tests/ that
is not a test file, declares `requires-python = ">=3.11,<3.16"`: 3.11 is the
Python minimum, which tools/tool-requirements.js also checks, and the upper
bound is the constant X, 3.16, the first minor the Python legs of
.github/workflows/quality.yaml do not run, each minor below it running on a
Linux leg of its own. The test files and the fixtures keep `">=3.11"`.

Stdlib + pytest only.
"""

from __future__ import annotations

import re
import shutil
import tomllib
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_REPO = _SCRIPTS.parents[2]
_QUALITY = _REPO / ".github" / "workflows" / "quality.yaml"

# The first Python minor the scripts are not tested on: the upper bound of
# their range.
X = "3.16"
_MINIMUM = "3.11"
_RANGE = f">={_MINIMUM},<{X}"
# What a test file or a fixture declares, as it did before the range had an
# upper bound.
_KEPT = f">={_MINIMUM}"
# Files that carried a header before the range had an upper bound: the
# top-level scripts, the two hooks and lib/mem_common.py.
_BASELINE_HEADERS = 25

# The reference regular expression of PEP 723 (Inline script metadata).
_BLOCK = re.compile(r"(?m)^# /// (?P<type>[a-zA-Z0-9-]+)$\s(?P<content>(^#(| .*)$\s)+)^# ///$")
_REQUIRES = re.compile(r'(?m)^# requires-python = "[^"]*"$')

SCRIPT_FILES = sorted([*_SCRIPTS.glob("*.py"), *(_SCRIPTS / "hooks").glob("*.py")])


def _script_metadata(text: str) -> dict | None:
    """The parsed `script` block, the way PEP 723's reference reader does it.

    None when there is no block. More than one is an error under the PEP, so
    that is None too.
    """
    blocks = [match for match in _BLOCK.finditer(text) if match.group("type") == "script"]
    if len(blocks) != 1:
        return None
    content = "".join(
        line[2:] if line.startswith("# ") else line[1:]
        for line in blocks[0].group("content").splitlines(keepends=True)
    )
    return tomllib.loads(content)


def _range_problems(root: Path) -> list[str]:
    """One line per file under root/skills whose header declares the wrong range.

    A test file (test_*.py) or a file under a fixtures folder keeps `>=3.11`;
    every other file with a header declares the range. Fewer shipped files
    with a header than at the baseline is a problem too: the scan missed them.
    """
    problems = []
    shipped = 0
    for path in sorted((root / "skills").rglob("*.py")):
        relative = path.relative_to(root)
        metadata = _script_metadata(path.read_text(encoding="utf-8"))
        if metadata is None:
            continue
        kept = path.name.startswith("test_") or "fixtures" in relative.parts
        want = _KEPT if kept else _RANGE
        spec = metadata.get("requires-python")
        if spec != want:
            problems.append(f"{relative.as_posix()}: requires-python is {spec!r}, not {want!r}")
        if "tests" not in relative.parts:
            shipped += 1
    if shipped < _BASELINE_HEADERS:
        problems.append(f"the scan found {shipped} shipped files with a header, fewer than {_BASELINE_HEADERS}")
    return problems


def _copy_skills(tmp_path: Path) -> Path:
    """A copy of every Python file under skills/, in a folder of its own."""
    root = tmp_path / "copy"
    for path in (_REPO / "skills").rglob("*.py"):
        target = root / path.relative_to(_REPO)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    return root


def _set_range(root: Path, relative: str, spec: str) -> None:
    path = root / relative
    text = path.read_text(encoding="utf-8")
    assert _REQUIRES.search(text), relative
    path.write_text(_REQUIRES.sub(f'# requires-python = "{spec}"', text, count=1), encoding="utf-8")


def _keep_three_shipped(root: Path) -> None:
    shipped = sorted(
        path for path in (root / "skills").rglob("*.py") if "tests" not in path.relative_to(root).parts
    )
    for path in shipped[3:]:
        path.unlink()


_RANGE_SEEDS = {
    "seeded-a-script-on-the-old-range": (
        lambda root: _set_range(root, "skills/ultracode-goal/scripts/status_render.py", _KEPT),
        "skills/ultracode-goal/scripts/status_render.py: requires-python",
    ),
    "seeded-a-hook-on-another-range": (
        lambda root: _set_range(root, "skills/ultracode-goal/scripts/hooks/budget_stop.py", ">=3.11,<3.15"),
        "skills/ultracode-goal/scripts/hooks/budget_stop.py: requires-python",
    ),
    "seeded-a-library-file-on-another-range": (
        lambda root: _set_range(root, "skills/ultracode-goal/scripts/lib/mem_common.py", ">=3.12,<3.16"),
        "skills/ultracode-goal/scripts/lib/mem_common.py: requires-python",
    ),
    "seeded-a-test-helper-on-the-old-range": (
        lambda root: _set_range(root, "skills/ultracode-goal/scripts/tests/baseline_record.py", _KEPT),
        "skills/ultracode-goal/scripts/tests/baseline_record.py: requires-python",
    ),
    "seeded-a-test-file-on-the-new-range": (
        lambda root: _set_range(root, "skills/ultracode-goal/scripts/tests/test_mem_common.py", _RANGE),
        "skills/ultracode-goal/scripts/tests/test_mem_common.py: requires-python",
    ),
    "seeded-a-fixture-on-the-new-range": (
        lambda root: _set_range(
            root, "skills/ultracode-goal/scripts/tests/fixtures/engine-6.12/resolve_customization.py", _RANGE
        ),
        "fixtures/engine-6.12/resolve_customization.py: requires-python",
    ),
    "seeded-a-scan-that-finds-three-shipped-files": (
        _keep_three_shipped,
        "the scan found 3 shipped files with a header",
    ),
}


def _job_blocks(text: str) -> dict[str, list[str]]:
    """The lines of each job of a workflow, by its key, read as text.

    A job is the block under a key indented two spaces below `jobs:`.
    """
    lines = text.splitlines()
    blocks: dict[str, list[str]] = {}
    current = None
    for line in lines[lines.index("jobs:") + 1 :]:
        key = re.match(r"^  ([A-Za-z0-9_-]+):\s*$", line)
        if key:
            current = blocks.setdefault(key.group(1), [])
        elif current is not None:
            current.append(line)
    return blocks


def _python_legs(text: str) -> list[tuple[str, tuple[str, ...]]]:
    """(runner, python-versions) of each leg of each job that runs the Python tests.

    A job runs them when one of its steps runs `npm run test:python`. Its legs
    are its `os` matrix values, one each, or else its one `runs-on`; each leg
    runs every literal `python-version` the job's steps give.
    """
    legs = []
    for block in _job_blocks(text).values():
        if not any(line.strip() == "run: npm run test:python" for line in block):
            continue
        versions = tuple(
            match.group(1)
            for match in (re.match(r'^\s+python-version:\s*"?([^"\s#]+)"?\s*$', line) for line in block)
            if match
        )
        matrix = next((re.match(r"^\s+os:\s*\[([^\]]*)\]\s*$", line) for line in block if " os: [" in line), None)
        runs_on = next((line.split("runs-on:", 1)[1].strip() for line in block if "runs-on:" in line), "")
        runners = [value.strip().strip("\"'") for value in matrix.group(1).split(",")] if matrix else [runs_on]
        legs.extend((runner, versions) for runner in runners)
    return legs


def _tested_minor_problems(text: str) -> list[str]:
    """One line for X when it is not the first minor no Python leg runs, and one
    for each minor below X that has not exactly one Linux leg of its own."""
    legs = _python_legs(text)
    listed = {version for _, versions in legs for version in versions}
    minor = int(_MINIMUM.split(".")[1])
    while f"3.{minor}" in listed:
        minor += 1
    problems = []
    if f"3.{minor}" != X:
        problems.append(f"the first minor the Python legs do not run is 3.{minor}, not X ({X})")
    for below in range(int(_MINIMUM.split(".")[1]), int(X.split(".")[1])):
        own = [runner for runner, versions in legs if runner.startswith("ubuntu") and versions == (f"3.{below}",)]
        if len(own) != 1:
            problems.append(f"3.{below} has {len(own)} Linux legs of its own, not one")
    return problems


def _seed_job(text: str, job: str, old: str, new: str) -> str:
    """The workflow text with `old` replaced by `new` once, inside the job `job`."""
    lines = text.splitlines(keepends=True)
    start = lines.index(f"  {job}:\n")
    end = next(
        (index for index in range(start + 1, len(lines)) if re.match(r"^  [A-Za-z0-9_-]+:\s*$", lines[index])),
        len(lines),
    )
    block = "".join(lines[start:end])
    assert old in block, (job, old)
    return "".join(lines[:start]) + block.replace(old, new, 1) + "".join(lines[end:])


_MINOR_SEEDS = {
    "seeded-a-leg-past-the-range": (
        lambda text: _seed_job(text, "python315", 'python-version: "3.15"', 'python-version: "3.16"'),
        "the first minor the Python legs do not run is 3.15",
    ),
    "seeded-a-minor-whose-leg-runs-on-windows": (
        lambda text: _seed_job(text, "python313", "os: [ubuntu-latest]", "os: [windows-latest]"),
        "3.13 has 0 Linux legs of its own",
    ),
    "seeded-a-minor-with-two-linux-legs": (
        lambda text: _seed_job(text, "python314", 'python-version: "3.14"', 'python-version: "3.12"'),
        "3.12 has 2 Linux legs of its own",
    ),
}


def test_the_scan_sees_the_scripts():
    names = {path.name for path in SCRIPT_FILES}
    assert {"mutate_check.py", "gate_eval.py", "preflight_check.py", "guard_pretooluse.py"} <= names


@pytest.mark.parametrize("script", SCRIPT_FILES, ids=lambda path: path.name)
def test_every_script_has_a_pep_723_header(script):
    metadata = _script_metadata(script.read_text(encoding="utf-8"))
    assert metadata is not None, (
        f"{script.name} has no `# /// script` block, so `uv run` sets up the "
        "enclosing project before it runs the script"
    )
    assert isinstance(metadata.get("requires-python"), str), script.name
    assert isinstance(metadata.get("dependencies", []), list), script.name


def test_the_reader_refuses_a_file_without_a_block():
    assert _script_metadata('#!/usr/bin/env python3\n"""No header."""\n') is None
    assert _script_metadata(
        '"""A docstring that quotes one:\n# /// script\n# requires-python = ">=3.11"\n"""\n'
    ) is None


@pytest.mark.parametrize("seed", [None, *_RANGE_SEEDS], ids=["skills", *_RANGE_SEEDS])
def test_one_range_everywhere(seed, tmp_path):
    assert _RANGE == '>=3.11,<3.16' and X == "3.16"
    if seed is None:
        assert _range_problems(_REPO) == []
        return
    change, expected = _RANGE_SEEDS[seed]
    root = _copy_skills(tmp_path)
    change(root)
    problems = _range_problems(root)
    assert any(expected in problem for problem in problems), problems


@pytest.mark.parametrize("seed", [None, *_MINOR_SEEDS], ids=["quality-workflow", *_MINOR_SEEDS])
def test_range_is_tested_minors(seed, tmp_path):
    assert X == "3.16"
    text = _QUALITY.read_text(encoding="utf-8")
    if seed is None:
        assert _tested_minor_problems(text) == []
        return
    change, expected = _MINOR_SEEDS[seed]
    copy = tmp_path / "quality.yaml"
    copy.write_text(change(text), encoding="utf-8")
    problems = _tested_minor_problems(copy.read_text(encoding="utf-8"))
    assert any(expected in problem for problem in problems), problems
