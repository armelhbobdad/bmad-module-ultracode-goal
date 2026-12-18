#!/usr/bin/env python3
"""The refusal on native Windows: every kernel script refuses there, and UCG's
hooks let every tool call through with a warning.

UCG 9.0.0 does not run on native Windows yet. Python's `sys.platform` is
`win32`, `cygwin` or `msys` there; under WSL it is `linux`, and on macOS
`darwin`, and neither is refused.

This is the one Python test module that the Windows leg of CI runs, so it
imports only the standard library (no pytest: it parametrizes through
`pytest_generate_tests` and skips a case by raising `unittest.SkipTest`),
imports nothing under `skills/`, and starts every script it tests as a
process of its own. Away from native Windows it seeds the platform through
its launcher, `fixtures/native-windows/launch_as.py`, which sets
`sys.platform` and then runs the script it is given. A case that starts a
script for real, with no launcher, runs on native Windows only; a case that
needs Linux or macOS behaviour is skipped there, each by its platform
condition.

- `test_kernel_scripts_refuse`: each top-level kernel script, read from the
  tree, started with the platform seeded to `win32`, `cygwin` and `msys`,
  exits with its lane's status (1 for an authority script, 0 for a reporter),
  prints the refusal on stderr and nothing on stdout, and leaves a fixture
  repository and the state root's base byte-identical.
- `test_kernel_refusal_twin`: a copy of a script with its refusal call taken
  out runs on past it with the platform seeded to `win32`, and the check of
  `test_kernel_scripts_refuse` fails for it.
- `test_refusal_names_ways_out`: each sentence of the refusal, in every
  kernel script's refusal, and the sentence `preflight_check.py` adds.
- `test_refusal_comes_first`: read from the source, the refusal call comes
  first in every top-level kernel script (after its imports of `sys`, the
  line that sets its folder on sys.path and, alone of statements,
  `sys.dont_write_bytecode = True`, which reads nothing and keeps a script
  started with no `-B` from writing the library's compiled modules), the
  pass-through first in both hooks, `lib/native_windows.py` imports only
  `sys`, and none of them reads the platform from a flag, an environment
  variable or a file.
- `test_hooks_let_calls_through_with_warning`: with the platform seeded to
  `win32`, the guard answers a `git commit` and a `Read` with its warning
  alone, and the Stop hook prints and books nothing; on Linux and macOS the
  guard still denies the commit and the Stop hook still books the turn.
- `test_hook_copies_parity`: each hook's fenced copy of the platform values
  and the warning is the library's, line for line.
- `test_linux_and_macos_run_past_the_refusal`: with the platform seeded to
  `linux` and to `darwin`, every kernel script given `--help` exits and
  prints as it does without the launcher, and neither start prints the
  refusal.
- `test_module_portable`: this module and its launcher import only the
  standard library and nothing under `skills/`, load no script in their own
  process, and no `conftest.py` sits where pytest would load one for them.

Each case whose id starts with `seeded` builds a copy or a mutant in a
temporary folder at test time, and the check must report it. The fixture
repository is a real git repository made with no global or system git
configuration, and every key and value in it is invented.

Standard library only.
"""

from __future__ import annotations

import ast
import functools
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_SCRIPTS = _ROOT / "skills" / "ultracode-goal" / "scripts"
_PACKAGE = _ROOT / "package.json"
_TESTS = Path(__file__).resolve().parent
_LAUNCHER = _TESTS / "fixtures" / "native-windows" / "launch_as.py"
_MODULE = Path(__file__).resolve()

_LIBRARY = "lib/native_windows.py"
_GUARD = "hooks/guard_pretooluse.py"
_STOP_HOOK = "hooks/budget_stop.py"

# Python's platform values on native Windows, one parameter each.
_NATIVE_WINDOWS = ("win32", "cygwin", "msys")
_ON_NATIVE_WINDOWS = sys.platform in _NATIVE_WINDOWS
# The scripts the installer runs, which carry no refusal.
_INSTALL_TIME = frozenset({"merge_config.py", "merge_customization.py", "merge_help_csv.py"})
# The reporters exit 0 where an authority script exits 1.
_REPORTERS = frozenset({"boundary_summary.py", "status_render.py", "metrics_row.py", "cost_detectors.py"})

_RUN_TIMEOUT = 120
_STORY = "61-1-sample-story"
_NULL_GIT = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}

# The first sentence of the refusal: a script that prints it on stderr refused.
_REFUSAL_MARK = "UCG 9.0.0 does not run on native Windows yet"

# The fence lines around the block the hooks copy from the library.
_FENCE_BEGIN = "# --- native_windows copy begin"
_FENCE_END = "# --- native_windows copy end"
_FENCED_NAMES = frozenset({"NATIVE_WINDOWS_PLATFORMS", "HOOK_WARNING"})
# The library's platform set as it is written, the anchor of every mutant that adds a platform.
_PLATFORM_SET = 'NATIVE_WINDOWS_PLATFORMS = frozenset({"win32", "cygwin", "msys"})'

_SKIP_AWAY_FROM_WINDOWS = "starts it for real, with no launcher: run on native Windows only, by the Windows leg of CI"
_SKIP_ON_WINDOWS = "needs Linux or macOS behaviour, which native Windows does not have"

# Each test's parameter table: (id, value).
_CASES: dict[str, list[tuple[str, object]]] = {}


def pytest_generate_tests(metafunc):
    cases = _CASES.get(metafunc.function.__name__)
    if cases is not None:
        metafunc.parametrize("case", [value for _, value in cases], ids=[name for name, _ in cases])


def _kernel_scripts(root: Path = _SCRIPTS) -> list[str]:
    """The top-level kernel scripts of a scripts folder, read from it: every script directly in it but the install-time ones."""
    return sorted(path.name for path in root.glob("*.py") if path.name not in _INSTALL_TIME)


_SCRIPT_NAMES = _kernel_scripts()


# ---------------------------------------------------------------------------
# Processes, folders and the fixture repository
# ---------------------------------------------------------------------------


def _argv(platform: str | None, script: Path, *arguments: str) -> list[str]:
    """Start a script in the kernel's start form: through the launcher with the platform seeded, or for real with None."""
    interpreter = [sys.executable, "-I", "-S", "-B"]
    if platform is None:
        return [*interpreter, str(script), *arguments]
    return [*interpreter, str(_LAUNCHER), platform, str(script), *arguments]


def _start(argv: list[str], cwd: Path | str, env: dict[str, str], event: str = "") -> subprocess.CompletedProcess:
    return subprocess.run(
        argv,
        cwd=cwd,
        env=env,
        input=event,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=_RUN_TIMEOUT,
        check=False,
    )


def _environment(folder: Path) -> dict[str, str]:
    """A script's environment: no inherited git, UCG or Claude Code variable, a home folder of its own and the state root's base under `folder`."""
    home = folder / "home"
    home.mkdir(exist_ok=True)
    env = {
        name: value
        for name, value in os.environ.items()
        if not name.upper().startswith(("GIT_", "ULTRACODE_", "CLAUDE"))
    }
    env.update(_NULL_GIT)
    env.update(
        {
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(home / ".config"),
            "ULTRACODE_STATE_ROOT": str(folder / "state-base"),
        }
    )
    return env


def _git(cwd: Path, *args: str) -> None:
    """Run git with no global or system configuration."""
    env = {name: value for name, value in os.environ.items() if not name.upper().startswith("GIT_")}
    env.update(_NULL_GIT)
    subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, text=True, check=True, timeout=_RUN_TIMEOUT)


def _fixture_repository(folder: Path, *, current_story: bool = False) -> Path:
    """A git repository on a branch of its own, with a sprint status and, when asked, a current story."""
    repo = folder / "sample-project"
    impl = repo / "_bmad-output" / "implementation-artifacts"
    impl.mkdir(parents=True)
    _git(repo, "init", "-q", "-b", "main")
    for key, value in (("user.name", "Sample Author"), ("user.email", "author@example.invalid"), ("commit.gpgsign", "false")):
        _git(repo, "config", key, value)
    (repo / "README.md").write_text("A sample project.\n", encoding="utf-8")
    (impl / "sprint-status.yaml").write_text(f"development_status:\n  {_STORY}: in-progress\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "Add the sample project")
    _git(repo, "checkout", "-q", "-b", "sample-feature")
    if current_story:
        (impl / ".current-story").write_text(f"{_STORY}\n", encoding="utf-8")
    return repo


def _state_base(folder: Path) -> Path:
    """The state root's base, holding one record."""
    base = folder / "state-base"
    record = base / "repos" / "0123456789abcdef" / "runs" / "sample-run.json"
    record.parent.mkdir(parents=True)
    record.write_text('{"schema": 1}\n', encoding="utf-8")
    return base


def _snapshot(folder: Path) -> dict[str, tuple[str, int, bytes]]:
    """Every entry below a folder: its kind, its mode and its bytes."""
    entries = {}
    for current, dirs, files in os.walk(folder):
        for name in [*dirs, *files]:
            path = Path(current) / name
            info = os.lstat(path)
            relative = path.relative_to(folder).as_posix()
            if stat.S_ISREG(info.st_mode):
                entries[relative] = ("file", stat.S_IMODE(info.st_mode), path.read_bytes())
            elif stat.S_ISLNK(info.st_mode):
                entries[relative] = ("link", 0, os.readlink(path).encode("utf-8", "surrogateescape"))
            else:
                entries[relative] = ("folder" if stat.S_ISDIR(info.st_mode) else "other", stat.S_IMODE(info.st_mode), b"")
    return entries


def _changed(before: dict, after: dict) -> list[str]:
    return sorted(name for name in before.keys() | after.keys() if before.get(name) != after.get(name))


def _copy_of_scripts(folder: Path) -> Path:
    """A copy of the scripts folder but its tests: the scripts, `lib/` and the hooks."""
    root = folder / "scripts"
    shutil.copytree(_SCRIPTS, root, ignore=shutil.ignore_patterns("tests", "__pycache__"))
    return root


def _mutate(root: Path, relative: str, old: str, new: str) -> None:
    """Replace the one place `old` stands in a file of a copy with `new`."""
    path = root / relative
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, f"{relative} must hold {old!r} once to build the mutant"
    path.write_text(text.replace(old, new), encoding="utf-8")


def _words(text: str) -> str:
    """Text with every run of white space read as one space."""
    return " ".join(text.split())


# ---------------------------------------------------------------------------
# Every kernel script refuses before it writes anything
# ---------------------------------------------------------------------------


def _lane(name: str) -> int:
    return 0 if name in _REPORTERS else 1


def _refusal_problems(folder: Path, scripts: Path, name: str, platform: str | None) -> list[str]:
    """What a start of a script with the platform seeded (or for real) shows that is not its refusal."""
    repo = _fixture_repository(folder)
    base = _state_base(folder)
    before = {"the fixture repository": _snapshot(repo), "the state root's base": _snapshot(base)}
    result = _start(_argv(platform, scripts / name), repo, _environment(folder))
    problems = []
    if result.returncode != _lane(name):
        problems.append(f"{name} exits {result.returncode}, not its lane's status {_lane(name)}")
    if _REFUSAL_MARK not in _words(result.stderr):
        problems.append(f"{name} prints no refusal on stderr: {result.stderr[-400:]!r}")
    if result.stdout:
        problems.append(f"{name} prints on stdout: {result.stdout[:400]!r}")
    for label, place in (("the fixture repository", repo), ("the state root's base", base)):
        changed = _changed(before[label], _snapshot(place))
        if changed:
            problems.append(f"{name} changed {label}: {changed[:5]}")
    return problems


_REFUSE_AUTHORITY = "native_windows.refuse(1)\n"

# A copy of the scripts folder with one change in it, the script that runs, and what the check must report.
_REFUSAL_SEEDS = {
    "seeded-a-copy-writing-into-the-repository-before-its-refusal": (
        ("gate_eval.py", _REFUSE_AUTHORITY, 'open("written-before-the-refusal.txt", "w").close()\n' + _REFUSE_AUTHORITY),
        "gate_eval.py",
        "changed the fixture repository",
    ),
    "seeded-a-copy-writing-into-the-state-root-before-its-refusal": (
        (
            "gate_eval.py",
            _REFUSE_AUTHORITY,
            "import os\n"
            'open(os.path.join(os.environ["ULTRACODE_STATE_ROOT"], "written-before-the-refusal.txt"), "w").close()\n'
            + _REFUSE_AUTHORITY,
        ),
        "gate_eval.py",
        "changed the state root's base",
    ),
    "seeded-a-reporter-refusing-with-an-authority-status": (
        ("status_render.py", "native_windows.refuse(0)\n", _REFUSE_AUTHORITY),
        "status_render.py",
        "not its lane's status 0",
    ),
    "seeded-a-library-printing-the-refusal-on-stdout": (
        (_LIBRARY, "file=sys.stderr", "file=sys.stdout"),
        "gate_eval.py",
        "prints no refusal on stderr",
    ),
}

_CASES["test_kernel_scripts_refuse"] = [
    *((f"{name}-{platform}", (name, platform, None)) for name in _SCRIPT_NAMES for platform in _NATIVE_WINDOWS),
    *((f"{name}-for-real", (name, None, None)) for name in _SCRIPT_NAMES),
    *((seed, (_REFUSAL_SEEDS[seed][1], "win32", seed)) for seed in _REFUSAL_SEEDS),
]


def test_kernel_scripts_refuse(case, tmp_path):
    name, platform, seed = case
    if platform is None and not _ON_NATIVE_WINDOWS:
        raise unittest.SkipTest(_SKIP_AWAY_FROM_WINDOWS)
    scripts = _SCRIPTS
    if seed is not None:
        scripts = _copy_of_scripts(tmp_path)
        _mutate(scripts, *_REFUSAL_SEEDS[seed][0])
    problems = _refusal_problems(tmp_path, scripts, name, platform)
    if seed is None:
        assert problems == []
    else:
        expected = _REFUSAL_SEEDS[seed][2]
        assert any(expected in problem for problem in problems), problems


# ---------------------------------------------------------------------------
# Twin: without its refusal call, a script runs on past it
# ---------------------------------------------------------------------------

# A script that imports no sibling script: one that does would meet the
# sibling's own refusal further on.
_CASES["test_kernel_refusal_twin"] = [("carry_build_cache.py", "carry_build_cache.py")]


def test_kernel_refusal_twin(case, tmp_path):
    if _ON_NATIVE_WINDOWS:
        raise unittest.SkipTest(_SKIP_ON_WINDOWS)
    name = case
    scripts = _copy_of_scripts(tmp_path)
    _mutate(scripts, name, _REFUSE_AUTHORITY, "")
    script = scripts / name
    ran = _start(_argv("win32", script), tmp_path, _environment(tmp_path))
    # Past the call the script's own code runs: with no arguments given, its
    # parser prints its usage, or, on a Python whose standard library reads the
    # seeded platform, a module it imports for Windows alone stops it inside a
    # frame of the script.
    assert "usage: " in ran.stderr or f'File "{script}"' in ran.stderr, ran.stderr[-600:]
    assert _REFUSAL_MARK not in _words(ran.stderr)
    problems = _refusal_problems(tmp_path / "check", scripts, name, "win32")
    assert any("prints no refusal on stderr" in problem for problem in problems), problems


# ---------------------------------------------------------------------------
# The refusal's words
# ---------------------------------------------------------------------------


def _package() -> dict:
    return json.loads(_PACKAGE.read_text(encoding="utf-8"))


def _issue_tracker(package: dict) -> str | None:
    bugs = package.get("bugs")
    return bugs.get("url") if isinstance(bugs, dict) else bugs if isinstance(bugs, str) else None


def _ways_out(case: str) -> tuple[list[str], list[str]]:
    """The scripts a sentence of the refusal is read in, and the words it must hold."""
    package = _package()
    tracker = _issue_tracker(package)
    assert tracker, "package.json names no issue tracker under bugs"
    words = {
        "does-not-run-on-native-windows-yet": [_REFUSAL_MARK],
        "because-nobody-could-try-it-there": [f"{_REFUSAL_MARK}, because nobody could try it there."],
        "stay-on-the-last-8x-release": ["stay on the last 8.x release"],
        "install-it-with-npx": [f"or install it with `npx {package['name']}@8 install`"],
        "which-needs-git-for-windows": [
            "which on native Windows needs Git for Windows by Claude Code's documentation and was not tried there either"
        ],
        "or-work-in-wsl": ["or work in WSL, where Claude Code runs its Linux build, not tried either"],
        "the-issue-tracker-package-json-names": [f"To say that native Windows is needed, open an issue at {tracker}"],
        "preflight-adds-the-team-sentence": [
            "Where UCG's folders are committed in the repository, installing 8.x changes tracked files, so a team "
            "with a member on native Windows keeps 8.x in the repository, or that member works in WSL."
        ],
    }[case]
    scripts = ["preflight_check.py"] if case == "preflight-adds-the-team-sentence" else _SCRIPT_NAMES
    return scripts, words


@functools.lru_cache(maxsize=None)
def _refusals() -> dict[str, str]:
    """What every kernel script prints on stderr with the platform seeded to win32, started in an empty folder."""
    with tempfile.TemporaryDirectory() as folder:
        env = _environment(Path(folder))
        return {name: _words(_start(_argv("win32", _SCRIPTS / name), folder, env).stderr) for name in _SCRIPT_NAMES}


_CASES["test_refusal_names_ways_out"] = [
    (name, name)
    for name in (
        "does-not-run-on-native-windows-yet",
        "because-nobody-could-try-it-there",
        "stay-on-the-last-8x-release",
        "install-it-with-npx",
        "which-needs-git-for-windows",
        "or-work-in-wsl",
        "the-issue-tracker-package-json-names",
        "preflight-adds-the-team-sentence",
    )
]


def test_refusal_names_ways_out(case):
    scripts, words = _ways_out(case)
    refusals = _refusals()
    missing = [f"{name}: {phrase!r}" for name in scripts for phrase in words if phrase not in refusals[name]]
    assert missing == [], missing


# ---------------------------------------------------------------------------
# The refusal comes first, and reads the platform from Python alone
# ---------------------------------------------------------------------------

# Attributes no refusal or pass-through reads, whatever they are read from.
_OUTSIDE_READS = frozenset({"environ", "environb", "getenv", "argv", "orig_argv", "stdin", "read_text", "read_bytes"})


def _dotted(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _dotted(node.value)
        return None if base is None else f"{base}.{node.attr}"
    return None


def _reads(nodes: list[ast.AST], names: frozenset[str], sys_attributes: frozenset[str]) -> list[str]:
    """Each name the code reads outside `names`, each `sys` attribute outside `sys_attributes`,
    and each read of a flag, an environment variable or a file the attribute names show."""
    found = []
    for top in nodes:
        for node in ast.walk(top):
            if isinstance(node, ast.Name) and node.id not in names:
                found.append(f"line {node.lineno}: reads {node.id}")
            elif isinstance(node, ast.Attribute):
                if isinstance(node.value, ast.Name) and node.value.id == "sys" and node.attr not in sys_attributes:
                    found.append(f"line {node.lineno}: reads sys.{node.attr}")
                elif node.attr in _OUTSIDE_READS:
                    found.append(f"line {node.lineno}: reads {node.attr}")
    return found


def _is_docstring(statement: ast.stmt) -> bool:
    return isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Constant) and isinstance(statement.value.value, str)


def _is_future(statement: ast.stmt) -> bool:
    return isinstance(statement, ast.ImportFrom) and statement.module == "__future__"


def _imports_only(statement: ast.stmt, modules: frozenset[str]) -> bool:
    return isinstance(statement, ast.Import) and all(alias.name in modules and alias.asname is None for alias in statement.names)


def _is_library_import(statement: ast.stmt) -> bool:
    return (
        isinstance(statement, ast.ImportFrom)
        and statement.module == "lib"
        and not statement.level
        and [(alias.name, alias.asname) for alias in statement.names] == [("native_windows", None)]
    )


def _is_path_line(statement: ast.stmt) -> bool:
    """A call that puts a folder on sys.path, or an `if` with no `else` whose one statement is one."""
    if isinstance(statement, ast.If):
        return not statement.orelse and len(statement.body) == 1 and _is_path_line(statement.body[0])
    return (
        isinstance(statement, ast.Expr)
        and isinstance(statement.value, ast.Call)
        and isinstance(statement.value.func, ast.Attribute)
        and statement.value.func.attr in ("append", "insert")
        and _dotted(statement.value.func.value) == "sys.path"
    )


def _is_bytecode_switch(statement: ast.stmt) -> bool:
    """`sys.dont_write_bytecode = True`, whole: it reads nothing, and a script started with no `-B` then writes no
    compiled module of the library it imports next."""
    return (
        isinstance(statement, ast.Assign)
        and len(statement.targets) == 1
        and _dotted(statement.targets[0]) == "sys.dont_write_bytecode"
        and isinstance(statement.value, ast.Constant)
        and statement.value.value is True
    )


def _is_refusal_call(statement: ast.stmt) -> bool:
    return (
        isinstance(statement, ast.Expr)
        and isinstance(statement.value, ast.Call)
        and _dotted(statement.value.func) == "native_windows.refuse"
    )


def _what(statement: ast.stmt, text: str) -> str:
    return f"line {statement.lineno}: {text.splitlines()[statement.lineno - 1].strip()!r}"


def _script_problems(text: str) -> list[str]:
    """Each statement that comes before a script's refusal call and may not, and each platform read in what may."""
    body = ast.parse(text).body
    problems = []
    for index, statement in enumerate(body):
        if (index == 0 and _is_docstring(statement)) or _is_future(statement) or _imports_only(statement, frozenset({"sys"})):
            continue
        if _is_library_import(statement) or _is_bytecode_switch(statement):
            continue
        if _is_path_line(statement):
            # The line that sets the script's own folder on sys.path, from sys and __file__ alone.
            problems += _reads([statement], frozenset({"sys", "__file__"}), frozenset({"path"}))
            continue
        if _is_refusal_call(statement):
            call = statement.value
            arguments = [*call.args, *(keyword.value for keyword in call.keywords)]
            if not all(isinstance(argument, ast.Constant) for argument in arguments):
                problems.append(f"{_what(statement, text)} hands the refusal a value it reads")
            problems += _reads(arguments, frozenset(), frozenset())
            return problems
        problems.append(f"{_what(statement, text)} comes before the refusal call")
    return [*problems, "no refusal call at the script's top level"]


def _fence_span(text: str) -> tuple[int, int] | None:
    """The line numbers of the two fence lines, or None when there is not one of each, in order."""
    lines = text.splitlines()
    begins = [number for number, line in enumerate(lines, start=1) if line.startswith(_FENCE_BEGIN)]
    ends = [number for number, line in enumerate(lines, start=1) if line.startswith(_FENCE_END)]
    if len(begins) != 1 or len(ends) != 1 or begins[0] > ends[0]:
        return None
    return begins[0], ends[0]


def _is_pass_through(statement: ast.stmt) -> bool:
    """A top-level `if` whose test holds `sys.platform in NATIVE_WINDOWS_PLATFORMS`."""
    return isinstance(statement, ast.If) and any(
        isinstance(node, ast.Compare)
        and _dotted(node.left) == "sys.platform"
        and [type(operator) for operator in node.ops] == [ast.In]
        and _dotted(node.comparators[0]) == "NATIVE_WINDOWS_PLATFORMS"
        for node in ast.walk(statement.test)
    )


def _hook_problems(text: str) -> list[str]:
    """Each statement that comes before a hook's pass-through and may not, and each platform read in the pass-through."""
    body = ast.parse(text).body
    span = _fence_span(text)
    problems = [] if span else ["no fenced copy of the platform values and the warning"]
    for index, statement in enumerate(body):
        if (index == 0 and _is_docstring(statement)) or _is_future(statement):
            continue
        if _imports_only(statement, frozenset({"sys", "json"})):
            continue
        if span and span[0] < statement.lineno and statement.end_lineno < span[1]:
            continue
        if _is_pass_through(statement):
            return problems + _reads(
                [statement],
                frozenset({"sys", "json", "print"}) | _FENCED_NAMES,
                frozenset({"platform", "exit", "stdout"}),
            )
        problems.append(f"{_what(statement, text)} comes before the pass-through")
    return [*problems, "no pass-through at the hook's top level"]


def _library_problems(text: str) -> list[str]:
    """Each import of the library but `sys`, and each read of anything but `sys.platform` that could hold the platform."""
    tree = ast.parse(text)
    problems = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)) and not _imports_only(node, frozenset({"sys"})):
            names = ", ".join(alias.name for alias in node.names)
            problems.append(f"line {node.lineno}: imports {getattr(node, 'module', None) or names}")
    bound = {"sys", "print", "frozenset", "int", "bool", "str"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            bound.add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            bound.add(node.name)
        elif isinstance(node, ast.arg):
            bound.add(node.arg)
    return problems + _reads(tree.body, frozenset(bound), frozenset({"platform", "stderr", "exit"}))


def _source_problems(relative: str, text: str) -> list[str]:
    if relative == _LIBRARY:
        return _library_problems(text)
    if relative.startswith("hooks/"):
        return _hook_problems(text)
    return _script_problems(text)


_PASS_THROUGH = "if sys.platform in NATIVE_WINDOWS_PLATFORMS:\n"

# One change to one file of the tree, and what the scan must report on it.
_ORDER_SEEDS = {
    "seeded-a-script-importing-fcntl-before-its-call": (
        "gate_eval.py",
        _REFUSE_AUTHORITY,
        "import fcntl\n" + _REFUSE_AUTHORITY,
        "'import fcntl' comes before the refusal call",
    ),
    "seeded-the-guard-importing-fcntl-above-its-pass-through": (
        _GUARD,
        _PASS_THROUGH,
        "import fcntl\n" + _PASS_THROUGH,
        "'import fcntl' comes before the pass-through",
    ),
    "seeded-the-guard-pass-through-also-reading-an-environment-variable": (
        _GUARD,
        _PASS_THROUGH,
        'if sys.platform in NATIVE_WINDOWS_PLATFORMS or sys.modules["os"].environ.get("UCG_PLATFORM"):\n',
        "reads sys.modules",
    ),
    "seeded-the-stop-hook-pass-through-reading-the-environment-through-getattr": (
        _STOP_HOOK,
        _PASS_THROUGH,
        'if sys.platform in NATIVE_WINDOWS_PLATFORMS or "UCG_PLATFORM" in getattr(sys.modules["os"], "environ"):\n',
        "reads getattr",
    ),
    "seeded-a-script-handing-its-refusal-an-environment-variable": (
        "gate_eval.py",
        _REFUSE_AUTHORITY,
        'native_windows.refuse(int(sys.modules["os"].environ.get("UCG_REFUSAL", "1")))\n',
        "hands the refusal a value it reads",
    ),
    "seeded-a-script-with-a-statement-before-its-call": (
        "gate_eval.py",
        _REFUSE_AUTHORITY,
        "_STARTED = True\n" + _REFUSE_AUTHORITY,
        "'_STARTED = True' comes before the refusal call",
    ),
    "seeded-a-script-switching-bytecode-on-a-platform-read": (
        "rearm.py",
        "sys.dont_write_bytecode = True\n",
        'sys.dont_write_bytecode = sys.platform != "win32"\n',
        "comes before the refusal call",
    ),
    "seeded-a-script-path-line-reaching-os": (
        "gate_eval.py",
        "sys.path.insert(0, __file__",
        'sys.path.insert(0, sys.modules["os"].path.dirname(__file__) or __file__',
        "reads sys.modules",
    ),
    "seeded-a-script-path-test-reaching-os": (
        "gate_eval.py",
        "if sys.path[:1] != [__file__",
        'if sys.path[:1] != [sys.modules["os"].getcwd()] and [__file__',
        "reads sys.modules",
    ),
    "seeded-a-script-with-its-call-removed": (
        "gate_eval.py",
        _REFUSE_AUTHORITY,
        "",
        "no refusal call at the script's top level",
    ),
    "seeded-the-guard-with-a-statement-above-its-pass-through": (
        _GUARD,
        _PASS_THROUGH,
        'DEFAULT_PROTECTED = ["main", "master"]\n' + _PASS_THROUGH,
        "comes before the pass-through",
    ),
    "seeded-the-library-importing-os": (_LIBRARY, "import sys\n", "import os\nimport sys\n", "imports os"),
    "seeded-the-library-reading-the-platform-through-os-getenv": (
        _LIBRARY,
        "    if sys.platform not in NATIVE_WINDOWS_PLATFORMS:\n",
        '    if __import__("os").getenv("UCG_PLATFORM", sys.platform) not in NATIVE_WINDOWS_PLATFORMS:\n',
        "reads getenv",
    ),
    "seeded-the-library-reading-the-environment-through-getattr": (
        _LIBRARY,
        "    if sys.platform not in NATIVE_WINDOWS_PLATFORMS:\n",
        '    if getattr(sys.modules["os"], "environ").get("UCG_PLATFORM", sys.platform) not in NATIVE_WINDOWS_PLATFORMS:\n',
        "reads getattr",
    ),
    "seeded-the-library-importing-platform": (
        _LIBRARY,
        "    if sys.platform not in NATIVE_WINDOWS_PLATFORMS:\n",
        "    import platform\n\n    if platform.system().lower() not in NATIVE_WINDOWS_PLATFORMS:\n",
        "imports platform",
    ),
    "seeded-the-library-reading-the-platform-from-a-file": (
        _LIBRARY,
        "    if sys.platform not in NATIVE_WINDOWS_PLATFORMS:\n",
        '    if open(".ucg-platform").read().strip() not in NATIVE_WINDOWS_PLATFORMS:\n',
        "reads open",
    ),
    "seeded-the-library-reading-the-platform-from-a-flag": (
        _LIBRARY,
        "    if sys.platform not in NATIVE_WINDOWS_PLATFORMS:\n",
        "    if sys.argv[-1] not in NATIVE_WINDOWS_PLATFORMS:\n",
        "reads sys.argv",
    ),
}


def _source_files() -> list[str]:
    hooks = sorted(path.relative_to(_SCRIPTS).as_posix() for path in (_SCRIPTS / "hooks").glob("*.py"))
    return [*_SCRIPT_NAMES, *hooks, _LIBRARY]


_CASES["test_refusal_comes_first"] = [
    *((relative, (relative, None)) for relative in _source_files()),
    *((seed, (_ORDER_SEEDS[seed][0], seed)) for seed in _ORDER_SEEDS),
]


def test_refusal_comes_first(case, tmp_path):
    relative, seed = case
    path = _SCRIPTS / relative
    if seed is not None:
        copy = tmp_path / "scripts" / relative
        copy.parent.mkdir(parents=True)
        shutil.copyfile(path, copy)
        _mutate(tmp_path / "scripts", relative, *_ORDER_SEEDS[seed][1:3])
        path = copy
    problems = _source_problems(relative, path.read_text(encoding="utf-8"))
    if seed is None:
        assert problems == []
    else:
        expected = _ORDER_SEEDS[seed][3]
        assert any(expected in problem for problem in problems), problems


# ---------------------------------------------------------------------------
# The hooks let every call through with a warning
# ---------------------------------------------------------------------------

_WARNING = [
    "UCG's guard is off on native Windows",
    "install the last 8.x release",
    "remove UCG's hook entries from `.claude/settings.local.json`",
    "or work in WSL",
]


def _hook_event(kind: str, repo: Path) -> dict:
    session = {"session_id": "sample-session", "cwd": str(repo)}
    if kind == "commit":
        return {
            **session,
            "hook_event_name": "PreToolUse",
            "tool_name": "Bash",
            "tool_input": {"command": "git commit -m 'Add a sample change'"},
        }
    if kind == "read":
        return {**session, "hook_event_name": "PreToolUse", "tool_name": "Read", "tool_input": {"file_path": str(repo / "README.md")}}
    return {**session, "hook_event_name": "Stop", "stop_hook_active": False}


def _json_object(text: str) -> dict | None:
    """The one JSON object a hook printed, or None for anything else."""
    try:
        answer = json.loads(text)
    except ValueError:
        return None
    return answer if isinstance(answer, dict) else None


def _hook_problems_on(folder: Path, hooks: Path, kind: str, platform: str | None) -> list[str]:
    """What a hook does that it must not, given one event in a fixture repository: on native
    Windows it lets the call through with its warning alone (the Stop hook with nothing at all),
    elsewhere the guard denies the commit and keeps silent on the read, and the Stop hook books a turn."""
    repo = _fixture_repository(folder, current_story=kind == "stop")
    hook = hooks / ("budget_stop.py" if kind == "stop" else "guard_pretooluse.py")
    before = _snapshot(repo)
    result = _start(_argv(platform, hook), repo, _environment(folder), json.dumps(_hook_event(kind, repo)))
    changed = _changed(before, _snapshot(repo))
    native = (platform or sys.platform) in _NATIVE_WINDOWS
    problems = []
    if result.returncode != (2 if kind == "commit" and not native else 0):
        problems.append(f"exits {result.returncode}: {result.stderr[-400:]!r}")
    if native and kind == "stop":
        if result.stdout:
            problems.append(f"prints {result.stdout[:400]!r}")
        if changed:
            problems.append(f"books the turn: {changed}")
    elif native:
        answer = _json_object(result.stdout)
        if answer is None or list(answer) != ["systemMessage"]:
            problems.append(f"prints no JSON object whose one key is systemMessage: {result.stdout[:400]!r}")
        else:
            message = _words(str(answer["systemMessage"]))
            problems += [f"its warning does not say {phrase!r}" for phrase in _WARNING if phrase not in message]
    elif kind == "commit":
        answer = _json_object(result.stdout) or {}
        decision = (answer.get("hookSpecificOutput") or {}).get("permissionDecision")
        if decision != "deny":
            problems.append(f"does not deny the commit: {result.stdout[:400]!r}")
    elif kind == "read":
        if result.stdout:
            problems.append(f"answers the read with {result.stdout[:400]!r}")
    elif f"_bmad-output/implementation-artifacts/.budget-{_STORY}.json" not in changed:
        problems.append(f"books no turn: {changed}")
    return problems


def _with_platform(platform: str) -> tuple[str, str]:
    return _PLATFORM_SET, _PLATFORM_SET.replace('"msys"}', f'"msys", "{platform}"}}')


# A copy of a hook with one more platform in its fenced set, and what the check must report.
_HOOK_SEEDS = {
    "seeded-a-guard-letting-a-commit-through-on-linux": (("guard_pretooluse.py", "linux"), "commit", "linux", "exits 0"),
    "seeded-a-guard-warning-on-a-read-on-macos": (("guard_pretooluse.py", "darwin"), "read", "darwin", "answers the read"),
    "seeded-a-stop-hook-booking-nothing-on-linux": (("budget_stop.py", "linux"), "stop", "linux", "books no turn"),
}

_CASES["test_hooks_let_calls_through_with_warning"] = [
    ("guard-commit-on-native-windows", ("commit", "win32", None)),
    ("guard-read-on-native-windows", ("read", "win32", None)),
    ("stop-hook-on-native-windows", ("stop", "win32", None)),
    ("guard-commit-for-real", ("commit", None, None)),
    ("guard-read-for-real", ("read", None, None)),
    ("stop-hook-for-real", ("stop", None, None)),
    ("guard-commit-on-linux", ("commit", "linux", None)),
    ("guard-commit-on-macos", ("commit", "darwin", None)),
    ("guard-read-on-linux", ("read", "linux", None)),
    ("guard-read-on-macos", ("read", "darwin", None)),
    ("stop-hook-on-linux", ("stop", "linux", None)),
    ("stop-hook-on-macos", ("stop", "darwin", None)),
    *((seed, (_HOOK_SEEDS[seed][1], _HOOK_SEEDS[seed][2], seed)) for seed in _HOOK_SEEDS),
]


def test_hooks_let_calls_through_with_warning(case, tmp_path):
    kind, platform, seed = case
    if platform is None and not _ON_NATIVE_WINDOWS:
        raise unittest.SkipTest(_SKIP_AWAY_FROM_WINDOWS)
    if platform in ("linux", "darwin") and _ON_NATIVE_WINDOWS:
        raise unittest.SkipTest(_SKIP_ON_WINDOWS)
    hooks = _SCRIPTS / "hooks"
    if seed is not None:
        (name, added), *_ = _HOOK_SEEDS[seed]
        hooks = tmp_path / "hooks"
        hooks.mkdir()
        shutil.copyfile(_SCRIPTS / "hooks" / name, hooks / name)
        _mutate(hooks, name, *_with_platform(added))
    problems = _hook_problems_on(tmp_path, hooks, kind, platform)
    if seed is None:
        assert problems == []
    else:
        expected = _HOOK_SEEDS[seed][3]
        assert any(expected in problem for problem in problems), problems


# ---------------------------------------------------------------------------
# The hooks' copies of the platform values and the warning
# ---------------------------------------------------------------------------


def _fenced(text: str) -> str | None:
    span = _fence_span(text)
    return None if span is None else "\n".join(text.splitlines()[span[0] : span[1] - 1])


def _parity_problems(library: str, hooks: dict[str, str]) -> list[str]:
    """Each hook whose fenced block is not the library's, and a library block that is not the platform values and the warning."""
    block = _fenced(library)
    if block is None:
        return [f"{_LIBRARY} holds no single fenced block"]
    bound = {target.id for node in ast.walk(ast.parse(block)) if isinstance(node, ast.Assign) for target in node.targets if isinstance(target, ast.Name)}
    problems = [f"{_LIBRARY}'s fenced block does not set {name}" for name in sorted(_FENCED_NAMES - bound)]
    for name, text in sorted(hooks.items()):
        copy = _fenced(text)
        if copy is None:
            problems.append(f"{name} holds no single fenced copy")
        elif copy != block:
            ours, theirs = block.splitlines(), copy.splitlines()
            line = next((n for n, (a, b) in enumerate(zip(ours, theirs), start=1) if a != b), min(len(ours), len(theirs)) + 1)
            problems.append(f"{name}: its copy differs from {_LIBRARY} at line {line} of the block")
    return problems


# One change to a copy of the library or a hook, and what the comparison must report.
_PARITY_SEEDS = {
    "seeded-a-guard-copy-with-another-platform": (_GUARD, '"msys"', '"msys2"', "guard_pretooluse.py: its copy differs"),
    "seeded-a-stop-hook-copy-with-another-warning": (_STOP_HOOK, "or work in WSL", "or use WSL", "budget_stop.py: its copy differs"),
    "seeded-a-library-value-changed-alone": (_LIBRARY, '"cygwin", ', "", "its copy differs"),
    "seeded-a-stop-hook-with-no-fenced-copy": (_STOP_HOOK, _FENCE_BEGIN, "# --- a copy once began", "budget_stop.py holds no single fenced copy"),
    "seeded-a-library-block-without-the-warning": (_LIBRARY, "HOOK_WARNING = (", "_HOOK_TEXT = (", "does not set HOOK_WARNING"),
}

_CASES["test_hook_copies_parity"] = [
    (_GUARD, (_GUARD, None)),
    (_STOP_HOOK, (_STOP_HOOK, None)),
    *((seed, (_PARITY_SEEDS[seed][0] if _PARITY_SEEDS[seed][0] != _LIBRARY else _STOP_HOOK, seed)) for seed in _PARITY_SEEDS),
]


def test_hook_copies_parity(case, tmp_path):
    hook, seed = case
    root = _SCRIPTS
    if seed is not None:
        relative, old, new, _ = _PARITY_SEEDS[seed]
        root = tmp_path / "scripts"
        for name in {_LIBRARY, hook, relative}:
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(_SCRIPTS / name, root / name)
        _mutate(root, relative, old, new)
    library = (root / _LIBRARY).read_text(encoding="utf-8")
    problems = _parity_problems(library, {Path(hook).name: (root / hook).read_text(encoding="utf-8")})
    if seed is None:
        assert problems == []
    else:
        expected = _PARITY_SEEDS[seed][3]
        assert any(expected in problem for problem in problems), problems


# ---------------------------------------------------------------------------
# Unchanged: Linux, as under WSL, and macOS run past the refusal
# ---------------------------------------------------------------------------


def _run_past_problems(folder: Path, scripts: Path, platform: str) -> list[str]:
    """Each kernel script that, given --help with the platform seeded, does not exit and print
    as the tree's script does without the launcher, or that refuses in either start: a start
    with no launcher runs on this machine's own platform, which is never native Windows here."""
    env = _environment(folder)
    problems = []
    for name in _kernel_scripts(scripts):
        plain = _start(_argv(None, _SCRIPTS / name, "--help"), folder, env)
        seeded = _start(_argv(platform, scripts / name, "--help"), folder, env)
        for part in ("returncode", "stdout", "stderr"):
            if getattr(plain, part) != getattr(seeded, part):
                problems.append(f"{name} on {platform}: its {part} differs from a start with no launcher: {str(getattr(seeded, part))[:300]!r}")
        for ran, how in ((plain, f"with no launcher on {sys.platform}"), (seeded, f"with the platform seeded to {platform}")):
            if _REFUSAL_MARK in _words(ran.stderr):
                problems.append(f"{name} on {platform}: it refuses when started {how}")
    return problems


_CASES["test_linux_and_macos_run_past_the_refusal"] = [
    ("linux", ("linux", False)),
    ("darwin", ("darwin", False)),
    ("seeded-a-library-refusing-on-linux-too", ("linux", True)),
    ("seeded-a-library-refusing-on-darwin-too", ("darwin", True)),
]


def test_linux_and_macos_run_past_the_refusal(case, tmp_path):
    if _ON_NATIVE_WINDOWS:
        raise unittest.SkipTest(_SKIP_ON_WINDOWS)
    platform, seeded = case
    scripts = _SCRIPTS
    if seeded:
        scripts = _copy_of_scripts(tmp_path)
        _mutate(scripts, _LIBRARY, *_with_platform(platform))
    problems = _run_past_problems(tmp_path, scripts, platform)
    if not seeded:
        assert problems == []
    else:
        assert any(f"on {platform}: its returncode differs" in problem for problem in problems), problems


# ---------------------------------------------------------------------------
# Unchanged: this module and its launcher run where the kernel does not
# ---------------------------------------------------------------------------

# Modules native Windows does not have.
_POSIX_ONLY = frozenset({"fcntl", "pwd", "grp", "termios", "resource"})
# Modules and calls that load a script into the process that runs them.
_IN_PROCESS_LOADERS = frozenset({"runpy", "importlib"})
_IN_PROCESS_CALLS = frozenset({"exec", "eval", "compile", "__import__"})


def _portability_problems(tests: Path, root: Path) -> list[str]:
    """What keeps the module or its launcher from running alone on native Windows."""
    module = tests / "test-native-windows.py"
    launcher = tests / "fixtures" / "native-windows" / "launch_as.py"
    problems = []
    for path in (module, launcher):
        label = path.relative_to(tests).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                modules = [(node.module or "").split(".")[0]] if not node.level else ["(a relative import)"]
            else:
                modules = []
                if path == module and isinstance(node, ast.Call) and _dotted(node.func) in _IN_PROCESS_CALLS:
                    problems.append(f"{label}: line {node.lineno} calls {_dotted(node.func)}")
                if path == module and isinstance(node, ast.Attribute) and _dotted(node) == "sys.path":
                    problems.append(f"{label}: line {node.lineno} reads or changes sys.path")
            for name in modules:
                if name in _POSIX_ONLY:
                    problems.append(f"{label}: line {node.lineno} imports {name}, which native Windows does not have")
                elif name not in sys.stdlib_module_names:
                    problems.append(f"{label}: line {node.lineno} imports {name}, which is not the standard library's")
                elif path == module and name in _IN_PROCESS_LOADERS:
                    problems.append(f"{label}: line {node.lineno} imports {name}, which loads a script into this process")
    for folder in (tests, root):
        pattern = "**/conftest.py" if folder == tests else "conftest.py"
        problems += [f"{found.relative_to(root).as_posix()}: a conftest.py pytest would load" for found in folder.glob(pattern)]
    return problems


# A copy of the test folder with one change in it, and what the scan must report.
_PORTABLE_SEEDS = {
    "seeded-a-copy-of-the-module-importing-fcntl": (
        "test-native-windows.py",
        "import ast\n",
        "import ast\nimport fcntl\n",
        "imports fcntl, which native Windows does not have",
    ),
    "seeded-a-copy-of-the-launcher-importing-pwd": (
        "fixtures/native-windows/launch_as.py",
        "import runpy\n",
        "import pwd\nimport runpy\n",
        "imports pwd, which native Windows does not have",
    ),
    "seeded-a-copy-of-the-module-importing-a-kernel-module": (
        "test-native-windows.py",
        "import ast\n",
        "import ast\nfrom lib import native_windows\n",
        "imports lib, which is not the standard library's",
    ),
    "seeded-a-copy-of-the-module-loading-a-script-in-process": (
        "test-native-windows.py",
        "import ast\n",
        "import ast\nimport runpy\n",
        "imports runpy, which loads a script into this process",
    ),
    "seeded-a-copy-of-the-test-folder-holding-a-conftest": (
        "conftest.py",
        None,
        "import os\n",
        "a conftest.py pytest would load",
    ),
}

_CASES["test_module_portable"] = [
    ("the-module-and-its-launcher", None),
    *((seed, seed) for seed in _PORTABLE_SEEDS),
]


def test_module_portable(case, tmp_path):
    tests, root = _TESTS, _ROOT
    if case is not None:
        relative, old, new, _ = _PORTABLE_SEEDS[case]
        root = tmp_path / "repository"
        tests = root / "test"
        (tests / "fixtures" / "native-windows").mkdir(parents=True)
        shutil.copyfile(_MODULE, tests / "test-native-windows.py")
        shutil.copyfile(_LAUNCHER, tests / "fixtures" / "native-windows" / "launch_as.py")
        if old is None:
            (tests / relative).write_text(new, encoding="utf-8")
        else:
            _mutate(tests, relative, old, new)
    problems = _portability_problems(tests, root)
    if case is None:
        assert problems == []
    else:
        expected = _PORTABLE_SEEDS[case][3]
        assert any(expected in problem for problem in problems), problems
