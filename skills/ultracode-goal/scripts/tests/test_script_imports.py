#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""How the kernel's files import: from their own folder, and from nothing
outside the kernel copy and the standard library.

The kernel copy is a skill's `scripts/` folder: its top-level scripts, `lib/`
and `hooks/`. A sibling import is an import of a top-level script by a file of
the copy (`import gate_eval`, `from preflight_check import ...`), at any depth
of the file; an import of `lib/` is not one.

- `test_sibling_imports_adopted_list`: the sibling imports the shipped files
  hold are listed here, in ADOPTED, `gate_trail.py`'s import of `story_sizing`
  among them. A sibling import a top-level script, a `lib/` module or a hook
  gains that the list does not hold is reported: code two scripts share goes
  to `lib/`.
- `test_isolated_start_finds_siblings`: each top-level script that imports a
  sibling or `lib/`, read from its source, starts as
  `<interpreter> -I -S -B <script> --help`, where Python puts no script folder
  on `sys.path`, and prints its usage with no import error: the script puts
  its own folder on `sys.path` itself, before that import. A script that is a
  module and no command (`headless_envelope.py`, which has no usage) exits 0
  with nothing on stdout or stderr instead. The interpreter is
  the one that runs the tests; a start is reported by the error line its
  traceback ends with, or as one that prints no usage.
- `test_documented_start_beside_a_project_lib_package`: each top-level
  script but the install-time ones starts the way the stage text starts it,
  `uv run <script> --help`, from a project folder holding a plain `lib`
  package of its own that is on `PYTHONPATH`, and prints its usage (a module
  that is no command exits 0 with nothing on stdout); no file of the
  project's `lib` runs. The kernel's `lib/` is a regular package, so the
  scripts' own folder, first on `sys.path`, wins over any `lib` after it.
- `test_headless_envelope_loads_in_a_project_with_a_lib_package`: a process
  started in such a project folder loads `headless_envelope.py` by file path,
  and imports it with the scripts folder put first or last on `sys.path`,
  and no file of the project's `lib` runs.
- `test_no_project_tree_code`: no top-level script, `lib/` module or hook
  imports a module that is neither the kernel's nor the standard library's,
  puts anything but its own folder (`Path(__file__).resolve().parent`, as is,
  through `str()` or through a name bound to it, or the part of `__file__`
  before its last separator, the form a script writes from `sys` and
  `__file__` alone) on `sys.path` or assigns to
  `sys.path`, imports `runpy` or `importlib`, calls `exec`, `eval`, `compile`
  or `__import__`, or starts a Python file that is not in its own folder. A
  process start is a call of a function of `subprocess`, of `os`'s `system`,
  `popen`, `exec*` and `posix_spawn*`, of `asyncio`'s `create_subprocess_*` or
  of `pty.spawn`, through the module under any name or a function imported by
  name, or a call of a function of the same file that hands one of its
  parameters to one as the command. Its command is its first argument (or the
  `args` keyword), through the names the file binds, and its words are a
  list's items, a string's shell words or an f-string's parts. It starts a
  Python file when its first word is `sys.executable` or a `python` executable
  and the first Python file among the other words is not one of the file's own
  folder, when its first word is a Python file of another folder, or when it
  starts `uv run`. A relative import stays inside the package it is in, a
  folder of the copy. The three
  install-time scripts (`merge_config.py`, `merge_customization.py`,
  `merge_help_csv.py`), which import BMAD's merge engine from the project by
  design, are outside this scan.

Each case whose id starts with `seeded` writes one violation into a copy of
the scripts folder under a temporary folder, and the same check must report it
on the copy; the other cases of a copy must pass. Every value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import ast
import functools
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]

# The scripts the installer runs, which import BMAD's merge engine from the
# project by design: outside the scan of project-tree code.
_INSTALL_TIME = frozenset({"merge_config.py", "merge_customization.py", "merge_help_csv.py"})

# The sibling imports the shipped files hold: (the importing file, below the
# scripts folder; the top-level script it imports).
ADOPTED = frozenset(
    {
        ("claim_check.py", "preflight_check"),
        ("drive_epic.py", "headless_envelope"),
        ("drive_epic.py", "preflight_check"),
        ("formalize_check.py", "gate_eval"),
        ("formalize_check.py", "preflight_check"),
        ("gate_eval.py", "formalize_check"),
        ("gate_eval.py", "preflight_check"),
        ("gate_trail.py", "gate_eval"),
        ("gate_trail.py", "preflight_check"),
        ("gate_trail.py", "story_sizing"),
        ("mem_observation.py", "gate_trail"),
        ("moved_ac_check.py", "operator_owed"),
        ("operator_owed.py", "gate_eval"),
        ("preflight_check.py", "gate_eval"),
        ("preflight_check.py", "red_ids"),
        ("status_render.py", "gate_trail"),
        ("status_render.py", "preflight_check"),
    }
)


# ---------------------------------------------------------------------------
# The files of a scripts folder, and a copy of them
# ---------------------------------------------------------------------------


def _files(root: Path) -> list[Path]:
    """The top-level scripts, the lib/ modules and the hooks of a scripts folder."""
    return sorted([*root.glob("*.py"), *(root / "lib").glob("*.py"), *(root / "hooks").glob("*.py")])


def _copy_scripts(tmp_path: Path) -> Path:
    """A copy of the scripts folder but its tests, in a folder of its own."""
    root = tmp_path / "scripts"
    shutil.copytree(_SCRIPTS, root, ignore=shutil.ignore_patterns("tests", "__pycache__"))
    return root


def _seed(root: Path, relative: str, text: str) -> None:
    """Add text at the end of one file of a copy."""
    path = root / relative
    path.write_text(path.read_text(encoding="utf-8").rstrip("\n") + "\n\n\n" + text, encoding="utf-8")


@functools.lru_cache(maxsize=None)
def _parse(text: str) -> ast.Module:
    return ast.parse(text)


def _tree(path: Path) -> ast.Module:
    return _parse(path.read_text(encoding="utf-8"))


def _siblings(root: Path) -> set[str]:
    """The module names of the top-level scripts."""
    return {path.stem for path in root.glob("*.py")}


def _imports(tree: ast.Module) -> list[tuple[int, str]]:
    """(line, top-level module) of each absolute import statement of a file, at any depth."""
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend((node.lineno, alias.name.split(".")[0]) for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and not node.level:
            found.append((node.lineno, node.module.split(".")[0]))
    return found


# ---------------------------------------------------------------------------
# Sibling imports, against the adopted list
# ---------------------------------------------------------------------------


def _sibling_imports(root: Path) -> set[tuple[str, str]]:
    siblings = _siblings(root)
    return {
        (path.relative_to(root).as_posix(), name)
        for path in _files(root)
        for _, name in _imports(_tree(path))
        if name in siblings
    }


def _unadopted(root: Path) -> list[str]:
    return [
        f"{file} imports the sibling script {name}, which the adopted list does not hold"
        for file, name in sorted(_sibling_imports(root) - ADOPTED)
    ]


_SIBLING_SEEDS = {
    "seeded-a-script-imports-one-more-sibling": (
        "story_sizing.py",
        "import red_ids\n",
        "story_sizing.py imports the sibling script red_ids",
    ),
    "seeded-a-sibling-imported-inside-a-function": (
        "status_render.py",
        "def _later_ids():\n    from red_ids import main\n\n    return main\n",
        "status_render.py imports the sibling script red_ids",
    ),
    "seeded-a-lib-module-imports-a-script": (
        "lib/ids.py",
        "import gate_eval\n",
        "lib/ids.py imports the sibling script gate_eval",
    ),
    "seeded-a-hook-imports-a-script": (
        "hooks/budget_stop.py",
        "import gate_eval\n",
        "hooks/budget_stop.py imports the sibling script gate_eval",
    ),
}


@pytest.mark.parametrize("case", ["the-scripts-folder", *_SIBLING_SEEDS])
def test_sibling_imports_adopted_list(case, tmp_path):
    if case == "the-scripts-folder":
        assert ("gate_trail.py", "story_sizing") in _sibling_imports(_SCRIPTS)
        assert _unadopted(_SCRIPTS) == []
        return
    relative, text, expected = _SIBLING_SEEDS[case]
    root = _copy_scripts(tmp_path)
    _seed(root, relative, text)
    problems = _unadopted(root)
    assert any(expected in problem for problem in problems), problems


# ---------------------------------------------------------------------------
# An isolated start finds the siblings
# ---------------------------------------------------------------------------


def _importing_scripts(root: Path) -> list[str]:
    """The top-level scripts that import a sibling or lib/, by file name."""
    kernel = _siblings(root) | {"lib"}
    return [path.name for path in sorted(root.glob("*.py")) if any(name in kernel for _, name in _imports(_tree(path)))]


# A line that puts a folder on sys.path, or the test of an `if` that does.
_PATH_LINE = re.compile(r"^\s*(?:sys\.path\.(?:insert|append)\(|if sys\.path\[:1\] != )")
# The line a traceback ends with: the error that stopped the start.
_ERROR_LINE = re.compile(r"^\w+Error: .*$", re.MULTILINE)


# The top-level scripts that are modules and no commands: a start prints nothing.
_NO_USAGE = frozenset({"headless_envelope.py"})


def _isolated_start_problem(script: Path, cwd: Path, usage: bool = True) -> str | None:
    """What stops a start of the script under -I -S -B before its usage output (the error it raised first), or None.

    Without `usage`, the script is a module: a clean start exits 0 with nothing on stdout or stderr."""
    proc = subprocess.run(
        [sys.executable, "-I", "-S", "-B", str(script), "--help"],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    error = _ERROR_LINE.search(proc.stderr)
    if error:
        return error.group(0)
    if not usage:
        clean = proc.returncode == 0 and not proc.stdout and not proc.stderr
        return None if clean else f"exit {proc.returncode} from a module start: {proc.stdout[-500:]}{proc.stderr[-2000:]}"
    if not proc.stdout.startswith("usage: "):
        return f"exit {proc.returncode} with no usage output: {proc.stderr[-2000:]}"
    return None


def _without_path_line(text: str) -> str:
    lines = text.splitlines(keepends=True)
    kept = [line for line in lines if not _PATH_LINE.match(line)]
    assert len(kept) < len(lines), "the copy must lose its line"
    return "".join(kept)


def _never_main(text: str) -> str:
    assert text.count('if __name__ == "__main__":') == 1
    return text.replace('if __name__ == "__main__":', 'if __name__ == "__never__":')


_START_SEEDS = {
    # The first import that needs the script's own folder on the path is lib/'s, before any sibling's.
    "seeded-gate-trail-without-its-own-folder-on-the-path": (_without_path_line, "ModuleNotFoundError: No module named 'lib'"),
    "seeded-gate-trail-stopping-before-its-usage": (_never_main, "exit 0 with no usage output"),
}


@pytest.mark.parametrize("script", [*_importing_scripts(_SCRIPTS), *_START_SEEDS])
def test_isolated_start_finds_siblings(script, tmp_path):
    if script not in _START_SEEDS:
        assert _isolated_start_problem(_SCRIPTS / script, tmp_path, usage=script not in _NO_USAGE) is None
        return
    root = _copy_scripts(tmp_path)
    # The scripts the parameters come from hold those the module names.
    assert {"gate_trail.py", "mem_observation.py", "mem_recall.py"} <= set(_importing_scripts(root))
    change, expected = _START_SEEDS[script]
    path = root / "gate_trail.py"
    path.write_text(change(path.read_text(encoding="utf-8")), encoding="utf-8")
    problem = _isolated_start_problem(path, tmp_path)
    assert problem is not None and problem.startswith(expected), problem


# ---------------------------------------------------------------------------
# A `lib` package of the project's never stands in for the kernel's
# ---------------------------------------------------------------------------

# What the project's own `lib` package prints when any of it runs.
_PROJECT_MARK = "the project's lib package ran"


def _project_with_lib(folder: Path) -> Path:
    """A working folder holding a plain `lib` package of its own, which says so on stderr when it runs."""
    package = folder / "lib"
    package.mkdir(parents=True)
    say = f"import sys\n\nprint({_PROJECT_MARK!r}, file=sys.stderr)\n"
    (package / "__init__.py").write_text(say, encoding="utf-8")
    (package / "native_windows.py").write_text(say + "\n\ndef refuse(code):\n    return None\n", encoding="utf-8")
    return folder


def _kernel_scripts() -> list[str]:
    """The top-level scripts but the install-time ones, by file name."""
    return [path.name for path in sorted(_SCRIPTS.glob("*.py")) if path.name not in _INSTALL_TIME]


def _documented_start_problem(script: Path, project: Path) -> str | None:
    """What goes wrong when the script starts as the stage text starts it, `uv run <script> --help`, from a project
    whose `lib` package is on PYTHONPATH, or None. The interpreter is the one that runs the tests."""
    environment = {**os.environ, "PYTHONPATH": str(project)}
    environment.pop("VIRTUAL_ENV", None)
    proc = subprocess.run(
        ["uv", "run", "--python", sys.executable, str(script), "--help"],
        cwd=project,
        env=environment,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if _PROJECT_MARK in proc.stdout + proc.stderr:
        return "the project's lib package ran inside the kernel"
    error = _ERROR_LINE.search(proc.stderr)
    if error:
        return error.group(0)
    if script.name in _NO_USAGE:
        return None if proc.returncode == 0 and not proc.stdout else f"exit {proc.returncode} from a module start: {proc.stdout[-500:]}"
    if not proc.stdout.startswith("usage: "):
        return f"exit {proc.returncode} with no usage output: {proc.stderr[-2000:]}"
    return None


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv not on PATH")
@pytest.mark.parametrize("script", _kernel_scripts())
def test_documented_start_beside_a_project_lib_package(script, tmp_path):
    assert _documented_start_problem(_SCRIPTS / script, _project_with_lib(tmp_path / "project")) is None


def test_seeded_documented_start_with_a_namespace_lib(tmp_path):
    """A copy of the scripts whose `lib` folder has no `__init__.py` must fail the same check."""
    if shutil.which("uv") is None:
        pytest.skip("uv not on PATH")
    root = _copy_scripts(tmp_path)
    (root / "lib" / "__init__.py").unlink()
    problem = _documented_start_problem(root / "gate_eval.py", _project_with_lib(tmp_path / "project"))
    assert problem is not None, "a namespace lib went unnoticed"


# How a working folder loads headless_envelope.py in its own process: by file path,
# or by import with the scripts folder put first or last on sys.path.
_IN_PROCESS_LOADS = {
    "by-file-path": (
        "import importlib.util\n"
        "spec = importlib.util.spec_from_file_location('headless_envelope', {script!r})\n"
        "module = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(module)\n"
    ),
    "by-import-with-the-scripts-folder-first": "import sys\nsys.path.insert(0, {folder!r})\nimport headless_envelope as module\n",
    "by-import-with-the-scripts-folder-last": "import sys\nsys.path.append({folder!r})\nimport headless_envelope as module\n",
}


def _in_process_load_problem(scripts: Path, project: Path, load: str) -> str | None:
    """What goes wrong when a process started in the project folder loads headless_envelope.py, or None."""
    code = _IN_PROCESS_LOADS[load].format(script=str(scripts / "headless_envelope.py"), folder=str(scripts))
    code += "print('loaded', callable(module.build_headless_envelope))\n"
    proc = subprocess.run(
        [sys.executable, "-B", "-c", code],
        cwd=project,
        env={key: value for key, value in os.environ.items() if key != "PYTHONPATH"},
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if _PROJECT_MARK in proc.stdout + proc.stderr:
        return "the project's lib package ran inside the kernel"
    error = _ERROR_LINE.search(proc.stderr)
    if error:
        return error.group(0)
    return None if proc.stdout.strip() == "loaded True" else f"exit {proc.returncode}: {proc.stdout[-500:]}{proc.stderr[-2000:]}"


@pytest.mark.parametrize("load", [*_IN_PROCESS_LOADS, "seeded-a-namespace-lib-loaded-by-file-path"])
def test_headless_envelope_loads_in_a_project_with_a_lib_package(load, tmp_path):
    project = _project_with_lib(tmp_path / "project")
    if load in _IN_PROCESS_LOADS:
        assert _in_process_load_problem(_SCRIPTS, project, load) is None
        return
    root = _copy_scripts(tmp_path)
    (root / "lib" / "__init__.py").unlink()
    assert _in_process_load_problem(root, project, "by-file-path") is not None, "a namespace lib went unnoticed"


# ---------------------------------------------------------------------------
# No code from the project tree
# ---------------------------------------------------------------------------

# Modules whose work is to load code from a path or a name given as text.
_LOADER_MODULES = frozenset({"runpy", "importlib"})
# Builtins that run code they are handed.
_LOADER_CALLS = frozenset({"exec", "eval", "compile", "__import__"})
# Calls that start a process, the command first.
_STARTER = re.compile(r"subprocess\.\w+|os\.(?:system|popen|exec\w*|posix_spawn\w*)|asyncio\.create_subprocess_\w+|pty\.spawn")
# The file's own folder, in the two forms the scripts write: through pathlib,
# and from sys and __file__ alone, before any other import.
_OWN_FOLDERS = frozenset(
    ast.dump(ast.parse(form, mode="eval").body)
    for form in (
        "Path(__file__).resolve().parent",
        r'__file__.rpartition("\\" if __file__.rfind("\\") > __file__.rfind("/") else "/")[0]',
    )
)
_INTERPRETER = re.compile(r"(?:^|/)python[0-9.]*$")


class _Scan:
    """What one file imports, puts on sys.path, loads and starts."""

    def __init__(self, tree: ast.Module, kernel: frozenset[str]):
        self.tree = tree
        self.kernel = kernel
        self.aliases: dict[str, str] = {}
        self.bound: dict[str, list[ast.expr]] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                # `import a.b` binds `a`, which reads as itself; `import a as b` binds `b`.
                self.aliases.update((alias.asname or alias.name, alias.name) for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                self.aliases.update((alias.asname or alias.name, f"{node.module}.{alias.name}") for alias in node.names)
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        self.bound.setdefault(target.id, []).append(node.value)

    def dotted(self, node: ast.AST) -> str | None:
        """A name or an attribute chain as the module it comes from spells it (`run` imported from subprocess: `subprocess.run`)."""
        if isinstance(node, ast.Name):
            return self.aliases.get(node.id, node.id)
        if isinstance(node, ast.Attribute):
            return f"{self.dotted(node.value)}.{node.attr}"
        return None

    def starter(self, func: ast.AST) -> bool:
        return _STARTER.fullmatch(str(self.dotted(func))) is not None

    def values(self, node: ast.expr, seen: frozenset = frozenset()) -> list[ast.expr]:
        """What an expression stands for: through the names the file binds, else the expression itself."""
        if isinstance(node, ast.Name) and node.id in self.bound and node.id not in seen:
            return [value for bound in self.bound[node.id] for value in self.values(bound, seen | {node.id})]
        return [node]

    def own_folder(self, node: ast.expr) -> bool:
        """Whether an expression is the file's own folder, as is, through str() or through a name."""
        for value in self.values(node):
            if isinstance(value, ast.Call) and self.dotted(value.func) == "str":
                if not all(map(self.own_folder, value.args[:1])):
                    return False
            elif ast.dump(value) not in _OWN_FOLDERS:
                return False
        return True

    def kind(self, word) -> str | None:
        """`python` for an interpreter, `own` for a Python file of the file's own folder, `file` for another one."""
        if isinstance(word, str):
            return "python" if _INTERPRETER.search(word) else "file" if word.endswith(".py") else None
        for value in self.values(word):
            if isinstance(value, ast.Constant):
                return self.kind(str(value.value))
            if self.dotted(value) == "sys.executable":
                return "python"
            if isinstance(value, ast.Call) and self.dotted(value.func) == "str":
                return next(map(self.kind, value.args[:1]), None)
            if isinstance(value, ast.BinOp) and self.kind(value.right) == "file":
                return "own" if self.own_folder(value.left) else "file"
        return None

    def words(self, node: ast.expr) -> list:
        """The words of a command: a list's items, a string's shell words, an f-string's parts."""
        if isinstance(node, (ast.List, ast.Tuple)):
            return list(node.elts)
        if isinstance(node, ast.Constant):
            return shlex.split(str(node.value))
        if isinstance(node, ast.JoinedStr):
            found = []
            for part in node.values:
                found.extend(part.value.split() if isinstance(part, ast.Constant) else [part.value])
            return found
        return [node]

    def commands(self, arguments: list[ast.expr]) -> list[list]:
        """The commands a process start is handed: one for each value its first argument can stand for."""
        return [self.words(value) for argument in arguments[:1] for value in self.values(argument)]

    def starts_python(self, words: list) -> bool:
        program = next(map(self.kind, words[:1]), None)
        if program == "python":
            ran = next((kind for kind in map(self.kind, words[1:]) if kind in ("own", "file")), None)
            return ran != "own"
        if program == "file":
            return True
        # A literal word reads as its text; any other word is never equal to one.
        return [getattr(word, "value", word) for word in words[:2]] == ["uv", "run"]

    def starters(self) -> dict[str, int]:
        """The file's functions that start a process with what one of their parameters holds: name, then that parameter's position."""
        found = {}
        for function in ast.walk(self.tree):
            if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
                parameters = [argument.arg for argument in function.args.args]
                for node in ast.walk(function):
                    for first in node.args[:1] if isinstance(node, ast.Call) and self.starter(node.func) else []:
                        if isinstance(first, ast.Name) and first.id in parameters:
                            found[function.name] = parameters.index(first.id)
        return found

    def started(self, call: ast.Call, starters: dict[str, int]) -> list[ast.expr]:
        """The arguments a call that starts a process takes its command from, the command first; none for another call."""
        if self.starter(call.func):
            return [*call.args, *(keyword.value for keyword in call.keywords if keyword.arg == "args")]
        if isinstance(call.func, ast.Name) and call.func.id in starters:
            return call.args[starters[call.func.id] :]
        return []

    def problems(self) -> list[str]:
        found = []
        for line, name in _imports(self.tree):
            if name in _LOADER_MODULES:
                found.append(f"{line}: imports {name}, which loads code from a path or a name")
            elif name not in sys.stdlib_module_names and name not in self.kernel:
                found.append(f"{line}: imports {name}, which is neither the kernel's nor the standard library's")
        starters = self.starters()
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Call):
                commands = self.commands(self.started(node, starters))
                if self.dotted(node.func) in _LOADER_CALLS:
                    found.append(f"{node.lineno}: calls {self.dotted(node.func)}, which runs the code it is handed")
                elif (
                    isinstance(node.func, ast.Attribute)
                    and node.func.attr in ("insert", "append", "extend")
                    and self.dotted(node.func.value) == "sys.path"
                    and not all(map(self.own_folder, node.args[-1:]))
                ):
                    found.append(f"{node.lineno}: puts {ast.unparse(node.args[-1])} on sys.path, not its own folder")
                elif any(map(self.starts_python, commands)):
                    found.append(f"{node.lineno}: starts a Python file from outside its own folder")
            elif isinstance(node, (ast.Assign, ast.AugAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                if any(self.dotted(target.value if isinstance(target, ast.Subscript) else target) == "sys.path" for target in targets):
                    found.append(f"{node.lineno}: assigns to sys.path")
        return found


@functools.lru_cache(maxsize=None)
def _file_problems(text: str, kernel: frozenset[str]) -> tuple[str, ...]:
    return tuple(_Scan(_parse(text), kernel).problems())


def _project_tree_problems(root: Path) -> list[str]:
    kernel = frozenset(_siblings(root) | {"lib"})
    found = []
    for path in _files(root):
        relative = path.relative_to(root).as_posix()
        if relative in _INSTALL_TIME:
            continue
        found.extend(f"{relative}:{problem}" for problem in _file_problems(path.read_text(encoding="utf-8"), kernel))
    return found


_RESOLVER_PATH = 'Path.cwd() / "_bmad" / "scripts" / "resolve_customization.py"'

_PROJECT_SEEDS = {
    "seeded-bmads-resolver-imported-inside-a-function": (
        "story_sizing.py",
        "def _merge(base, override):\n    from resolve_customization import deep_merge\n\n    return deep_merge(base, override)\n",
        "imports resolve_customization",
    ),
    "seeded-a-module-from-outside-imported": ("story_sizing.py", "import yaml\n", "imports yaml"),
    "seeded-a-lib-module-imports-a-module-from-outside": ("lib/vocab.py", "import yaml\n", "imports yaml"),
    "seeded-a-hook-imports-bmads-resolver": (
        "hooks/guard_pretooluse.py",
        "import resolve_customization\n",
        "imports resolve_customization",
    ),
    "seeded-the-project-scripts-folder-put-on-the-path": (
        "story_sizing.py",
        'sys.path.insert(0, str(Path.cwd() / "_bmad" / "scripts"))\n',
        "on sys.path, not its own folder",
    ),
    "seeded-a-name-for-the-project-folder-put-on-the-path": (
        "story_sizing.py",
        '_PROJECT_SCRIPTS = str(Path(__file__).resolve().parents[4] / "_bmad" / "scripts")\nsys.path.append(_PROJECT_SCRIPTS)\n',
        "on sys.path, not its own folder",
    ),
    "seeded-the-folder-above-the-file-put-on-the-path": (
        "story_sizing.py",
        'sys.path.append(__file__.rpartition("/")[0].rpartition("/")[0])\n',
        "on sys.path, not its own folder",
    ),
    "seeded-the-path-list-assigned": (
        "story_sizing.py",
        'sys.path[:0] = [str(Path.cwd() / "_bmad" / "scripts")]\n',
        "assigns to sys.path",
    ),
    "seeded-the-path-list-added-to": (
        "story_sizing.py",
        'sys.path += [str(Path.cwd() / "_bmad" / "scripts")]\n',
        "assigns to sys.path",
    ),
    "seeded-the-path-list-extended": (
        "story_sizing.py",
        'sys.path.extend([str(Path.cwd() / "_bmad" / "scripts")])\n',
        "on sys.path, not its own folder",
    ),
    "seeded-runpy-runs-a-project-file": (
        "story_sizing.py",
        f"import runpy\n\nrunpy.run_path(str({_RESOLVER_PATH}))\n",
        "imports runpy",
    ),
    "seeded-importlib-loads-a-project-file": (
        "story_sizing.py",
        f'import importlib.util\n\n_SPEC = importlib.util.spec_from_file_location("resolver", {_RESOLVER_PATH})\n',
        "imports importlib",
    ),
    "seeded-exec-of-a-file-read": (
        "story_sizing.py",
        f"exec(({_RESOLVER_PATH}).read_text())\n",
        "calls exec",
    ),
    "seeded-a-module-imported-by-its-name-as-text": (
        "story_sizing.py",
        '_RESOLVER = __import__("resolve_customization")\n',
        "calls __import__",
    ),
    "seeded-eval-of-a-file-read": (
        "story_sizing.py",
        f"_SETTINGS = eval(({_RESOLVER_PATH}).read_text())\n",
        "calls eval",
    ),
    "seeded-a-file-read-compiled": (
        "story_sizing.py",
        f'_CODE = compile(({_RESOLVER_PATH}).read_text(), "resolver", "exec")\n',
        "calls compile",
    ),
    "seeded-a-built-argv-started-through-subprocess": (
        "story_sizing.py",
        f"import subprocess\n\n_ARGV = [sys.executable, str({_RESOLVER_PATH})]\n\n\n"
        "def _resolve():\n    return subprocess.run(_ARGV, check=False)\n",
        "starts a Python file",
    ),
    "seeded-a-project-file-started-through-a-helper": (
        "story_sizing.py",
        "import subprocess\n\n\ndef _launch(argv):\n    return subprocess.Popen(argv)\n\n\n"
        'def _build():\n    return _launch(("python3", "tools/build.py"))\n',
        "starts a Python file",
    ),
    "seeded-uv-run-of-a-project-script": (
        "story_sizing.py",
        'import subprocess\n\nsubprocess.run(["uv", "run", "_bmad/scripts/resolve_customization.py"], check=False)\n',
        "starts a Python file",
    ),
    "seeded-a-shell-command-running-python": (
        "story_sizing.py",
        'os.system("/usr/bin/python3 _bmad/scripts/resolve_customization.py --help")\n',
        "starts a Python file",
    ),
    "seeded-an-f-string-command-running-python": (
        "story_sizing.py",
        'import subprocess\n\nsubprocess.run(f"{sys.executable} -m pytest", shell=True, check=False)\n',
        "starts a Python file",
    ),
    "seeded-an-f-string-command-naming-the-file": (
        "story_sizing.py",
        'import subprocess\n\n_TOOL = "tools/build.py"\nsubprocess.run(f"python3 {_TOOL}", shell=True, check=False)\n',
        "starts a Python file",
    ),
    "seeded-a-project-file-executed-directly": (
        "story_sizing.py",
        f"import subprocess\n\nsubprocess.call([str({_RESOLVER_PATH})])\n",
        "starts a Python file",
    ),
    "seeded-a-starter-imported-by-name": (
        "story_sizing.py",
        'from subprocess import run as _start\n\n_start([sys.executable, "-m", "pytest"], check=False)\n',
        "starts a Python file",
    ),
    "seeded-a-module-imported-under-another-name": (
        "story_sizing.py",
        'import subprocess as _processes\n\n_processes.run([sys.executable, "tools/build.py"], check=False)\n',
        "starts a Python file",
    ),
    "seeded-a-command-handed-by-keyword": (
        "story_sizing.py",
        'import subprocess\n\nsubprocess.run(args=[sys.executable, "tools/build.py"], check=False)\n',
        "starts a Python file",
    ),
    "seeded-a-project-file-handed-a-sibling-path": (
        "story_sizing.py",
        "import subprocess\n\n_HERE = Path(__file__).resolve().parent\n"
        'subprocess.run([sys.executable, "tools/build.py", str(_HERE / "red_ids.py")], check=False)\n',
        "starts a Python file",
    ),
    "seeded-a-shell-pipe-opened-on-python": (
        "story_sizing.py",
        '_OUT = os.popen("python3 tools/build.py").read()\n',
        "starts a Python file",
    ),
    "seeded-the-interpreter-replacing-the-process": (
        "story_sizing.py",
        'os.execv(sys.executable, [sys.executable, "tools/build.py"])\n',
        "starts a Python file",
    ),
    "seeded-the-interpreter-spawned": (
        "story_sizing.py",
        'os.posix_spawn(sys.executable, [sys.executable, "tools/build.py"], os.environ)\n',
        "starts a Python file",
    ),
    "seeded-the-interpreter-started-by-asyncio": (
        "story_sizing.py",
        'import asyncio\n\n_STARTING = asyncio.create_subprocess_exec(sys.executable, "tools/build.py")\n',
        "starts a Python file",
    ),
    "seeded-the-interpreter-started-on-a-terminal": (
        "story_sizing.py",
        'import pty\n\npty.spawn([sys.executable, "tools/build.py"])\n',
        "starts a Python file",
    ),
}

# Copies on which the scan must report nothing.
_PROJECT_CONTROLS = {
    "a-sibling-started-from-its-own-folder": (
        "story_sizing.py",
        "import subprocess\n\n_HERE = Path(__file__).resolve().parent\n\n\n"
        "def _ids():\n"
        '    return subprocess.run([sys.executable, "-I", "-S", "-B", str(_HERE / "red_ids.py"), "--help"], check=False)\n',
    ),
    "uv-finding-an-interpreter": (
        "story_sizing.py",
        'import subprocess\n\nsubprocess.run(["uv", "python", "find", "3.11"], check=False)\n',
    ),
    "npm-running-a-script": (
        "story_sizing.py",
        'import subprocess\n\nsubprocess.run(["npm", "run", "build"], check=False)\n',
    ),
    "names-bound-to-each-other": (
        "story_sizing.py",
        "import subprocess\n\n_FIRST = _SECOND\n_SECOND = _FIRST\nsubprocess.run(_FIRST, check=False)\n",
    ),
    "a-relative-import-inside-lib": ("lib/vocab.py", "from . import ids\n"),
}


@pytest.mark.parametrize("case", ["the-scripts-folder", *_PROJECT_CONTROLS, *_PROJECT_SEEDS])
def test_no_project_tree_code(case, tmp_path):
    if case == "the-scripts-folder":
        assert _project_tree_problems(_SCRIPTS) == []
        return
    root = _copy_scripts(tmp_path)
    if case in _PROJECT_CONTROLS:
        relative, text = _PROJECT_CONTROLS[case]
        _seed(root, relative, text)
        assert _project_tree_problems(root) == []
        return
    relative, text, expected = _PROJECT_SEEDS[case]
    _seed(root, relative, text)
    problems = _project_tree_problems(root)
    assert any(problem.startswith(f"{relative}:") and expected in problem for problem in problems), problems
