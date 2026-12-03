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

Scanned for a name: every file the package ships from `skills/`, `tools/cli/`
and `docs/`, the folders npm keeps out of it left out (a skill's
`scripts/tests/` and `__pycache__`). No shipped file's name starts with
`test_`.

Scanned for the environment: the top-level scripts, `lib/` and the two hooks.
No read of an environment variable whose name starts with `CLAUDE_CODE_`: a
`get`, `pop` or `setdefault` on `os.environ`, a subscript of it, `os.getenv`,
an `in` test, or a loop or a comprehension over it (`items()` and `keys()`
too) that names such a variable. `os.environ` and `os.getenv` are read through
the names a file imports them under, and through a name bound to the
environment, to `dict()` of it or to its `copy()`. A variable's name is read
through f-strings, concatenation, `%` and `.format` templates (up to their
first field), the names the file binds, a loop over a list of names and the
arguments of the calls of a helper the name is handed to; a name whose known
start is only part of the prefix (`"CLAUDE_" + rest`) counts as one that can
start with it, and a name whose start is unknown is not read as one.

Each case whose id starts with `seeded` writes one violation into a copy under
a temporary folder, and the same check must report it on the copy; the other
cases of a copy must pass.

Stdlib + pytest only.
"""

from __future__ import annotations

import ast
import functools
import os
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


# The folders below the repository's root the package's files come from.
_SHIPPED_ROOTS = ("skills", "tools/cli", "docs")


def _test_prefix_problems(root: Path) -> list[str]:
    """One line per shipped file under root whose name starts with `test_`.

    A skill's `scripts/tests/` and every `__pycache__` are left out, as npm
    leaves them out of the package.
    """
    problems = []
    for base in _SHIPPED_ROOTS:
        for current, folders, names in os.walk(root / base):
            here = Path(current)
            folders[:] = [name for name in folders if name != "__pycache__" and (here.name, name) != ("scripts", "tests")]
            problems.extend(
                f"{(here / name).relative_to(root).as_posix()} is shipped with a name that starts with test_"
                for name in names
                if name.startswith("test_")
            )
    return sorted(problems)


_PREFIX_SEEDS = {
    "seeded-a-script-named-like-a-test": "skills/ultracode-goal/scripts/test_gate_eval.py",
    "seeded-a-test-file-in-a-skill-folder-of-its-own": "skills/ucg-status/tests/test_view.py",
    "seeded-an-installer-file-named-like-a-test": "tools/cli/lib/test_paths.js",
    "seeded-a-docs-page-named-like-a-test": "docs/test_matrix.md",
}
# Copies on which the scan must report nothing: npm leaves these out.
_PREFIX_CONTROLS = {
    "a-bytecode-cache-is-left-out": "skills/ultracode-goal/scripts/__pycache__/test_cache.cpython-311.pyc",
    "the-kernel-tests-folder-is-left-out": "skills/ultracode-goal/scripts/tests/test_kept_out.py",
}

# The prefix of the environment variables no kernel file reads.
_CLAUDE_CODE = "CLAUDE_CODE_"


class _EnvironmentReads:
    """The environment reads of one file, and the names a read's variable can have."""

    def __init__(self, tree: ast.Module):
        self.tree = tree
        self.aliases: dict[str, str] = {}
        self.bound: dict[str, list[tuple]] = {}
        self.calls: dict[str, list[ast.Call]] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                # `import a.b` binds `a`, which reads as itself; `import a as b` binds `b`.
                self.aliases.update((alias.asname or alias.name, alias.name) for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                self.aliases.update((alias.asname or alias.name, f"{node.module}.{alias.name}") for alias in node.names)
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        self.bound.setdefault(target.id, []).append(("value", node.value))
            elif isinstance(node, (ast.For, ast.comprehension)) and isinstance(node.target, ast.Name):
                self.bound.setdefault(node.target.id, []).append(("each", node.iter))
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for index, argument in enumerate(node.args.args):
                    self.bound.setdefault(argument.arg, []).append(("argument", node.name, index))
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                self.calls.setdefault(node.func.id, []).append(node)

    def dotted(self, node: ast.AST) -> str | None:
        if isinstance(node, ast.Name):
            return self.aliases.get(node.id, node.id)
        if isinstance(node, ast.Attribute):
            return f"{self.dotted(node.value)}.{node.attr}"
        return None

    def names(self, node: ast.AST, seen: frozenset = frozenset()) -> list[tuple[str, bool]]:
        """(text, whole) for each value a name can have: whole when the text is all of it, else its known start."""
        if isinstance(node, ast.Constant):
            return [(str(node.value), True)]
        if isinstance(node, ast.JoinedStr):
            head = ""
            for part in node.values:
                if not isinstance(part, ast.Constant):
                    return [(head + text, False) for text, _ in self.names(part.value, seen)] or [(head, False)]
                head += part.value
            return [(head, True)]
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
            return [(text.split("%")[0], False) for text, _ in self.names(node.left, seen)]
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
            return [(text.split("{")[0], False) for text, _ in self.names(node.func.value, seen)]
        if isinstance(node, ast.BinOp):
            found = []
            for left, whole in self.names(node.left, seen):
                if not whole:
                    found.append((left, False))
                    continue
                found.extend([(left + right, done) for right, done in self.names(node.right, seen)] or [(left, False)])
            return found
        if isinstance(node, ast.Name) and node.id not in seen:
            inner = seen | {node.id}
            return [found for binding in self.bound.get(node.id, []) for found in self._bound_names(binding, inner)]
        return []

    def _bound_names(self, binding: tuple, seen: frozenset) -> list[tuple[str, bool]]:
        if binding[0] == "value":
            return self.names(binding[1], seen)
        if binding[0] == "each":
            return [found for item in self._items(binding[1], seen) for found in self.names(item, seen)]
        _, function, index = binding
        handed = [argument for call in self.calls.get(function, []) for argument in call.args[index : index + 1]]
        return [found for argument in handed for found in self.names(argument, seen)]

    def _items(self, node: ast.AST, seen: frozenset) -> list[ast.expr]:
        """The items of a list, a tuple or a set, as is or through a name."""
        if isinstance(node, ast.Name) and node.id not in seen:
            values = [binding[1] for binding in self.bound.get(node.id, []) if binding[0] == "value"]
            return [item for value in values for item in self._items(value, seen | {node.id})]
        return list(getattr(node, "elts", []))

    def environment(self, node: ast.AST, seen: frozenset = frozenset()) -> bool:
        """Whether an expression is the process environment, a copy of it or a name bound to either."""
        if self.dotted(node) == "os.environ":
            return True
        if isinstance(node, ast.Call):
            if self.dotted(node.func) == "dict":
                return any(self.environment(argument, seen) for argument in node.args[:1])
            return isinstance(node.func, ast.Attribute) and node.func.attr == "copy" and self.environment(node.func.value, seen)
        if isinstance(node, ast.Name) and node.id not in seen:
            return any(
                binding[0] == "value" and self.environment(binding[1], seen | {node.id})
                for binding in self.bound.get(node.id, [])
            )
        return False

    def _over_environment(self, iterated: ast.AST) -> bool:
        if isinstance(iterated, ast.Call) and isinstance(iterated.func, ast.Attribute) and iterated.func.attr in ("items", "keys"):
            return self.environment(iterated.func.value)
        return self.environment(iterated)

    def keys(self):
        """(line, expression) of each name the file reads the environment with."""
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Call):
                reads = self.dotted(node.func) == "os.getenv" or (
                    isinstance(node.func, ast.Attribute)
                    and node.func.attr in ("get", "pop", "setdefault")
                    and self.environment(node.func.value)
                )
                yield from ((node.lineno, key) for key in node.args[:1] if reads)
            elif isinstance(node, ast.Subscript) and self.environment(node.value):
                yield node.lineno, node.slice
            elif isinstance(node, ast.Compare) and self.environment(node.comparators[0]):
                yield node.lineno, node.left
            elif (isinstance(node, ast.For) and self._over_environment(node.iter)) or any(
                self._over_environment(generator.iter) for generator in getattr(node, "generators", [])
            ):
                yield from ((inner.lineno, inner) for inner in ast.walk(node) if isinstance(inner, ast.expr))


@functools.lru_cache(maxsize=None)
def _claude_code_lines(source: str) -> tuple[int, ...]:
    """The lines of a file's source that read a variable whose name can start with CLAUDE_CODE_."""
    reads = _EnvironmentReads(ast.parse(source))
    return tuple(
        line
        for line, key in reads.keys()
        if any(
            text.startswith(_CLAUDE_CODE) or (not whole and text and _CLAUDE_CODE.startswith(text))
            for text, whole in reads.names(key)
        )
    )


def _claude_code_problems(scripts: Path) -> list[str]:
    """One line per read, in a top-level script, a lib/ module or a hook, of a variable whose name can start with CLAUDE_CODE_."""
    return [
        f"{path.relative_to(scripts).as_posix()}:{line}: reads a variable whose name can start with {_CLAUDE_CODE}"
        for path in sorted([*scripts.glob("*.py"), *(scripts / "lib").glob("*.py"), *(scripts / "hooks").glob("*.py")])
        for line in _claude_code_lines(path.read_text(encoding="utf-8"))
    ]


_ENVIRONMENT_SEEDS = {
    "seeded-a-get-from-the-environment": ("story_sizing.py", 'os.environ.get("CLAUDE_CODE_ENTRYPOINT")\n'),
    "seeded-a-pop-from-the-environment": ("story_sizing.py", 'os.environ.pop("CLAUDE_CODE_ENTRYPOINT", None)\n'),
    "seeded-a-setdefault-on-the-environment": ("story_sizing.py", 'os.environ.setdefault("CLAUDE_CODE_ENTRYPOINT", "")\n'),
    "seeded-os-imported-under-another-name": (
        "story_sizing.py",
        'import os as _entry_os\n\n_entry_os.environ.get("CLAUDE_CODE_ENTRYPOINT")\n',
    ),
    "seeded-a-getenv": ("story_sizing.py", 'os.getenv("CLAUDE_CODE_SSE_PORT")\n'),
    "seeded-a-subscript-of-the-environment": ("story_sizing.py", '_ENTRY = os.environ["CLAUDE_CODE_ENTRYPOINT"]\n'),
    "seeded-environ-imported-by-name": (
        "story_sizing.py",
        'from os import environ as _environ\n\n_environ.get("CLAUDE_CODE_ENTRYPOINT")\n',
    ),
    "seeded-getenv-imported-by-name": (
        "story_sizing.py",
        'from os import getenv as _getenv\n\n_getenv("CLAUDE_CODE_ENTRYPOINT")\n',
    ),
    "seeded-a-module-constant-name": (
        "story_sizing.py",
        '_ENTRY_NAME = "CLAUDE_CODE_ENTRYPOINT"\n\nos.environ.get(_ENTRY_NAME)\n',
    ),
    "seeded-a-name-built-from-the-prefix": (
        "story_sizing.py",
        '_ENTRY_PREFIX = "CLAUDE_CODE_"\n\nos.environ.get(_ENTRY_PREFIX + "ENTRYPOINT")\n',
    ),
    "seeded-a-name-built-from-part-of-the-prefix": (
        "story_sizing.py",
        'def _entry_read(_entry_rest):\n    return os.environ.get("CLAUDE_" + _entry_rest)\n',
    ),
    "seeded-an-f-string-name": (
        "story_sizing.py",
        'def _entry_read(_entry_rest):\n    return os.environ.get(f"CLAUDE_CODE_{_entry_rest}")\n',
    ),
    "seeded-an-f-string-with-the-prefix-as-its-field": (
        "story_sizing.py",
        '_ENTRY_PREFIX = "CLAUDE_CODE_"\n\nos.environ.get(f"{_ENTRY_PREFIX}ENTRYPOINT")\n',
    ),
    "seeded-an-f-string-with-no-field": ("story_sizing.py", 'os.environ.get(f"CLAUDE_CODE_ENTRYPOINT")\n'),
    "seeded-a-percent-template-name": (
        "story_sizing.py",
        'def _entry_read(_entry_rest):\n    return os.environ.get("CLAUDE_%s_ENTRYPOINT" % _entry_rest)\n',
    ),
    "seeded-a-format-template-name": (
        "story_sizing.py",
        'def _entry_read(_entry_rest):\n    return os.environ.get("CLAUDE_{}_ENTRYPOINT".format(_entry_rest))\n',
    ),
    "seeded-part-of-the-prefix-and-a-suffix": (
        "story_sizing.py",
        'def _entry_read(_entry_rest):\n    return os.environ.get(f"CLAUDE_{_entry_rest}" + "_ENTRYPOINT")\n',
    ),
    "seeded-a-membership-test": ("story_sizing.py", '_ENTRY_SET = "CLAUDE_CODE_ENTRYPOINT" in os.environ\n'),
    "seeded-a-helper-handed-the-name": (
        "story_sizing.py",
        'def _entry_env(_entry_name, _entry_default):\n    return os.environ.get(_entry_name, _entry_default)\n\n\n'
        '_entry_env("CLAUDE_CODE_ENTRYPOINT", "")\n',
    ),
    "seeded-a-dict-copy-of-the-environment": (
        "story_sizing.py",
        '_ENTRY_ENV = dict(os.environ)\n_ENTRY_ENV.get("CLAUDE_CODE_ENTRYPOINT")\n',
    ),
    "seeded-a-copy-of-the-environment": (
        "story_sizing.py",
        '_ENTRY_ENV = os.environ.copy()\n_ENTRY = _ENTRY_ENV["CLAUDE_CODE_ENTRYPOINT"]\n',
    ),
    "seeded-a-filter-over-the-environment": (
        "story_sizing.py",
        '_ENTRY_MINE = {k: v for k, v in os.environ.items() if k.startswith("CLAUDE_CODE_")}\n',
    ),
    "seeded-a-comprehension-over-the-environment": (
        "story_sizing.py",
        '_ENTRY_KEYS = [k for k in os.environ if k.startswith("CLAUDE_CODE_")]\n',
    ),
    "seeded-a-loop-over-the-environment": (
        "story_sizing.py",
        'for _entry_key in os.environ.keys():\n    if _entry_key.startswith("CLAUDE_CODE_"):\n        break\n',
    ),
    "seeded-a-loop-over-a-list-of-names": (
        "story_sizing.py",
        '_ENTRY_NAMES = ("CLAUDE_CODE_ENTRYPOINT",)\nfor _entry_var in _ENTRY_NAMES:\n'
        "    if _entry_var in os.environ:\n        break\n",
    ),
    "seeded-a-hook-reads-one": ("hooks/budget_stop.py", 'os.environ.get("CLAUDE_CODE_ENTRYPOINT")\n'),
    "seeded-a-lib-module-reads-one": ("lib/vocab.py", 'import os\n\nos.environ.get("CLAUDE_CODE_ENTRYPOINT")\n'),
}
# Copies on which the scan must report nothing.
_ENVIRONMENT_CONTROLS = {
    "a-variable-named-for-the-prefix-without-its-underscore": ("story_sizing.py", 'os.environ.get("CLAUDE_CODE")\n'),
    "a-name-whose-start-is-unknown": (
        "story_sizing.py",
        'def _entry_read(_entry_rest):\n    return os.environ.get(f"{_entry_rest}_ENTRYPOINT")\n',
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


@pytest.mark.parametrize("case", ["shipped-files", *_PREFIX_CONTROLS, *_PREFIX_SEEDS])
def test_no_shipped_test_prefix(case, tmp_path):
    if case == "shipped-files":
        assert _test_prefix_problems(_REPO) == []
        return
    relative = {**_PREFIX_CONTROLS, **_PREFIX_SEEDS}[case]
    path = tmp_path / relative
    path.parent.mkdir(parents=True)
    shutil.copyfile(_SCRIPTS / "gate_eval.py", path)
    problems = _test_prefix_problems(tmp_path)
    if case in _PREFIX_CONTROLS:
        assert problems == []
        return
    assert problems == [f"{relative} is shipped with a name that starts with test_"]


@pytest.mark.parametrize("case", ["kernel-scripts", *_ENVIRONMENT_CONTROLS, *_ENVIRONMENT_SEEDS])
def test_no_claude_code_env_read(case, tmp_path):
    if case == "kernel-scripts":
        assert _claude_code_problems(_SCRIPTS) == []
        return
    relative, text = {**_ENVIRONMENT_CONTROLS, **_ENVIRONMENT_SEEDS}[case]
    scripts = _copy_skills(tmp_path) / "skills" / "ultracode-goal" / "scripts"
    path = scripts / relative
    path.write_text(path.read_text(encoding="utf-8").rstrip("\n") + "\n\n\n" + text, encoding="utf-8")
    problems = _claude_code_problems(scripts)
    if case in _ENVIRONMENT_CONTROLS:
        assert problems == []
        return
    assert any(problem.startswith(f"{relative}:") for problem in problems), problems
