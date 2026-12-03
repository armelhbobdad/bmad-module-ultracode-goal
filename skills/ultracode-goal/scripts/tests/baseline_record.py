#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""The baseline record: written from a release tag, read by every check that compares with it.

Usage (from the repository's root):

    uv run skills/ultracode-goal/scripts/tests/baseline_record.py --tag <tag> [--repo <path>] [--out <path>]

writes `skills/ultracode-goal/scripts/tests/fixtures/baseline/record.json` (or
`--out`) from the tag alone: every value is read with git at the tag, never from
the work tree, so the checkout's state changes nothing. It refuses a revision
that is not a tag (a branch, a commit id, `HEAD`): exit 1, the reason on stderr,
nothing written. On success it prints one JSON object on stdout and exits 0;
exit 2 is a usage error.

The record is one JSON object with sorted keys, indented, with these top-level
keys:

- `tag`: the tag it was written from.
- `fragments`: the names of the tag's change fragments, the `.yaml` files under
  `changes/`, below that folder.
- `files`: every file under `skills/ultracode-goal/scripts/tests/` and `test/`,
  fixtures and helper scripts included, but none under the folder that holds
  the record (`tests/fixtures/baseline/`). Each maps to `sha256`, the sha256 of
  the file; a Python file that holds test functions (module-level functions
  whose name starts with `test`) also maps to `test_functions`, the sha256 of
  each one, and to `outside`, the sha256 of its text outside them.
- `surfaces`: what later checks compare: `gate_eval.py`'s flags and the keys of
  the `result` dict its `evaluate` returns (from the literal and from each
  assignment to it by subscript), `preflight_check.py`'s flags, the installer
  CLI's subcommands (the commands `tools/cli/ucg-cli.js` registers), the keys of
  the `[workflow]` table of `skills/ultracode-goal/customize.toml`, the headless
  envelope's canonical key list and its `status` values (the string literals
  `headless_envelope.py` gives the `status` key), and the escalation and
  hand-off kinds: each value the stage text gives a `kind` (`kind` `<value>`,
  `kind` to `<value>`, `kind` is `"<value>"` and the quoted values after it in
  the same sentence) and each value of a script's `HANDOFF_KINDS` table.
- `stage_prose_bytes`: for each phase `stage-prose-sets.json` declares (the
  builder and the gate), the bytes of stage prose it must read, the sum of the
  sizes of its files at the tag. The sets are read from the data file beside
  this script, not from the tag: they say what is measured, as the detectors
  below do; a declared file the tag does not hold is refused.
- `prose_pin_lines`: the number of lines of the `*_prose.py` tests at the tag
  (fixtures aside), the tests that pin stage wording; each line counts, a CR LF
  or a lone CR ending one, a last line with no line end among them.
- `direct_git_test_files`: each Python test file at the tag that starts git
  directly, not through the shared helper `tests/ucg_git.py` or
  `lib/git_call.py`.
- `real_time_bound_tests`: each test at the tag, as `<file>::<function>`, that
  compares the difference of two readings of a real-time clock with a constant
  upper bound.
- `gate_replacing_tests`: each test at the tag, as `<file>::<function>`, that
  patches, stubs or replaces a function `gate_eval.py` holds or
  `operator_owed.py`'s `read_matrix`, on the module under whatever name the
  file holds it: each name is followed to every value the file binds it to,
  and each name in that, back to the module's name or the path it is loaded
  from.

The last three are the exception sets of the suite's lints, which run the same
detectors on the current tree (`direct_git_problems`, `real_time_problems`,
`gate_replacement_problems`) and report every finding the record does not
list; `stage_prose_problems` reports a figure more than 10% above its baseline
value by more bytes than the stage-prose allowances give its phase.

The stage-prose allowances, `stage-prose-allowances.json` beside this script,
are one object whose `allowances` list holds one entry per growth a change
allows: `phase`, a phase the sets declare; `bytes`, the growth it allows that
phase, a positive whole number; and `fragment`, the file name of the pending
change fragment under `changes/` (one the record does not hold) that states
that growth in words with "stage prose". The allowances of a phase add up. An
entry whose fragment is not pending, is not under `changes/` or does not hold
the words "stage prose" is refused, and the fragment's wording is read no
further. A fragment with no entry allows nothing.

A Python test file is a `.py` file under the two test folders, outside a
`fixtures` folder, named `test_*` or `test-*`, or `conftest.py`. It starts git
directly when it hands a process starter of the standard library
(`subprocess`, `os.exec*`, `os.spawn*`, `os.system`, `os.popen`,
`os.posix_spawn*`, `asyncio`'s, `pty.spawn`) an argv whose first word is git, a
path to git or a shell command that runs git, by a literal, a name bound to
one, an argv added to one or a runner of the file that hands one of its
parameters on as the command, or when it looks git up with `shutil.which`. The
value of a call of `git_path`, the lookup the shared helper and
`lib/git_call.py` offer, under whatever name the file imports it, is git.

Hashes are lowercase sha256 hex. A test function's sha256 is taken over its
source lines as text, from its first decorator line to its last line, each line
ending with LF (a CR LF or a lone CR is read as LF), never over a parsed form.
The text outside a file's test functions is its other top-level statements, each
taken as its source lines from its first line (a decorator line included) to
its last, in order; what stands between two top-level statements (blank lines
and comment lines) is left out, and a comment inside a statement stays. So a
test function added to a file changes nothing outside.

`read_record` reads a record and returns its known top-level keys only: a key
it does not know, one a later version adds, leaves the record reading as before.

The changed-tests list, `changed-tests.json` beside the record, is one object
whose `entries` list holds one entry per change made to a file the record holds,
in order, the last one the latest. An entry holds `file`; `done`, one or more of
`changed`, `extended`, `helpers changed`, `removed`, `regenerated` and
`reviewed list extended`; `words`, a few words on what changed in the module's
own terms; `test_functions`, each test function changed or removed (one whose
pin moved in a helper it calls among them) with its sha256 after the change,
null when removed; `outside`, the sha256 of the text outside the test functions
after the change, which an entry for a Python test file records whenever it
says `helpers changed`, `extended` or `reviewed list extended`; and `sha256`,
the sha256 of a file that holds no Python test function (a Node test file, a
fixture) after the change, which every entry for such a file records unless it
says `removed`.

`compare_with_record` compares a tree with the record and the list, per test
function, and returns one line per problem: a test function of the record gone
while no entry names it, or whose sha256 equals neither the record's nor the
one the latest entry naming it records; a Python file whose text outside its
test functions equals neither the record's nor the latest one an entry records;
any other file of the record gone, or whose sha256 equals neither the record's
nor the one its latest entry records (a file whose latest entry says `removed`
may be gone); an entry naming a file or a test function the record does not
hold; an entry whose words hold the shape of a story key; an entry for a
Python test file that says `helpers changed`, `extended` or `reviewed list
extended` and records no `outside`; and an entry for any other file that does
not say `removed` and records no `sha256`. It reads only the files the record
lists, under the root it is given.

Stdlib only.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

RECORD_FOLDER = "skills/ultracode-goal/scripts/tests/fixtures/baseline"
RECORD_PATH = f"{RECORD_FOLDER}/record.json"
CHANGED_TESTS_PATH = f"{RECORD_FOLDER}/changed-tests.json"
TEST_FOLDERS = ("skills/ultracode-goal/scripts/tests", "test")
FRAGMENTS = "changes"
GATE_EVAL = "skills/ultracode-goal/scripts/gate_eval.py"
PREFLIGHT = "skills/ultracode-goal/scripts/preflight_check.py"
ENVELOPE = "skills/ultracode-goal/scripts/headless_envelope.py"
CUSTOMIZE = "skills/ultracode-goal/customize.toml"
INSTALLER_CLI = "tools/cli/ucg-cli.js"
INSTALLER_COMMANDS = "tools/cli/commands"
SKILLS = "skills"

# The data files of the stage-prose budget, beside this script, which tests alone read: the files each
# phase's stage prose holds, and the growth each pending change fragment allows a phase.
PROSE_SETS = Path(__file__).resolve().parent / "stage-prose-sets.json"
PROSE_ALLOWANCES = Path(__file__).resolve().parent / "stage-prose-allowances.json"
PROSE_PIN_SUFFIX = "_prose.py"

STAGE_PROSE_KEY = "stage_prose_bytes"
PROSE_PINS_KEY = "prose_pin_lines"
DIRECT_GIT_KEY = "direct_git_test_files"
REAL_TIME_KEY = "real_time_bound_tests"
GATE_REPLACING_KEY = "gate_replacing_tests"

TOP_LEVEL_KEYS = (
    DIRECT_GIT_KEY,
    "files",
    "fragments",
    GATE_REPLACING_KEY,
    PROSE_PINS_KEY,
    REAL_TIME_KEY,
    STAGE_PROSE_KEY,
    "surfaces",
    "tag",
)
DONE_VALUES = ("changed", "extended", "helpers changed", "removed", "regenerated", "reviewed list extended")
# What an entry for a Python test file says when the text outside its test functions changed: it then records `outside`.
OUTSIDE_DONE = frozenset({"extended", "helpers changed", "reviewed list extended"})
ENTRY_KEYS = frozenset({"file", "done", "words", "test_functions", "outside", "sha256"})

_KEBAB = r"[a-z][a-z0-9]*(?:-[a-z0-9]+)+"
_KIND_LEAD = re.compile(r"`kind` (?:(is) |to )?`\"?(" + _KEBAB + r")\"?`")
_KIND_QUOTED = re.compile(r"`\"(" + _KEBAB + r")\"`")
_SENTENCE_END = re.compile(r"\.(?:\s|$)")
_REQUIRE = re.compile(r"""\b(?:const|let|var)\s+(\w+)\s*=\s*require\(\s*['"]\./commands/([\w.-]+?)(?:\.js)?['"]\s*\)""")
_LOOP = re.compile(r"""for\s*\(\s*(?:const|let|var)\s+\w+\s+of\s+\[([^\]]*)\]\s*\)""")
_DIRECT_COMMAND = re.compile(r"""\.command\(\s*['"]([^'"]+)['"]""")
_COMMAND_FIELD = re.compile(r"""\bcommand\s*:\s*['"]([^'"]+)['"]""")
# The shape of a story key: two numbers joined by a hyphen, the second with up to
# two letters, alone or before a slug; not part of a longer number or a date.
_STORY_KEY = re.compile(r"(?<![\w.-])\d{1,3}-\d{1,3}[a-z]{0,2}(?![\d.])")


class RecordError(ValueError):
    """A refusal: the reason is the message."""


def sha256(data: bytes | str) -> str:
    return hashlib.sha256(data.encode("utf-8") if isinstance(data, str) else data).hexdigest()


# ---------------------------------------------------------------------------
# Test functions and the text outside them
# ---------------------------------------------------------------------------


def _source(data: bytes) -> str | None:
    """The text of a Python file with LF line endings, or None when it is not UTF-8."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None
    if text.startswith("﻿"):
        text = text[1:]
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _is_test_function(node: ast.stmt) -> bool:
    return isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test")


def _lines_text(lines: list[str]) -> str:
    return "".join(line + "\n" for line in lines)


def python_parts(data: bytes) -> tuple[dict[str, str], str] | None:
    """The sha256 of each module-level test function and of the text outside them; None when not Python."""
    text = _source(data)
    if text is None:
        return None
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return None
    lines = text.split("\n")
    functions: dict[str, str] = {}
    outside: list[str] = []
    last = 0
    for node in tree.body:
        decorators = getattr(node, "decorator_list", [])
        first = min([node.lineno, *(decorator.lineno for decorator in decorators)])
        end = node.end_lineno or node.lineno
        if _is_test_function(node):
            functions[node.name] = sha256(_lines_text(lines[first - 1 : end]))
        else:
            # A statement that shares a line with the one before it adds only its own lines.
            start = max(first, last + 1)
            outside.extend(lines[start - 1 : end])
        last = max(last, end)
    return functions, sha256(_lines_text(outside))


def file_entry(data: bytes, path: str) -> dict:
    entry: dict = {"sha256": sha256(data)}
    if path.endswith(".py"):
        parts = python_parts(data)
        if parts is not None and parts[0]:
            entry["test_functions"], entry["outside"] = parts
    return entry


# ---------------------------------------------------------------------------
# Surfaces
# ---------------------------------------------------------------------------


def _parse(source: str, path: str) -> ast.Module:
    try:
        return ast.parse(source)
    except (SyntaxError, ValueError) as error:
        raise RecordError(f"{path} does not parse at the tag: {error}") from None


def argparse_flags(source: str, path: str) -> list[str]:
    """Every option string an `add_argument` call of the file declares."""
    flags = set()
    for node in ast.walk(_parse(source, path)):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "add_argument":
            flags.update(
                arg.value for arg in node.args if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and arg.value.startswith("-")
            )
    if not flags:
        raise RecordError(f"{path} declares no flag at the tag")
    return sorted(flags)


def _subscript_key(target: ast.AST) -> str | None:
    """The string key of a subscript such as `result["key"]`, or None."""
    if not isinstance(target, ast.Subscript):
        return None
    keys = [child.value for child in ast.iter_child_nodes(target) if isinstance(child, ast.Constant) and isinstance(child.value, str)]
    return keys[0] if len(keys) == 1 else None


def evaluate_keys(source: str, path: str) -> list[str]:
    """The keys of the dict `evaluate` returns: from its literal and from each assignment to it by subscript."""
    tree = _parse(source, path)
    functions = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "evaluate"]
    if not functions:
        raise RecordError(f"{path} holds no evaluate function at the tag")
    function = functions[-1]
    returned = {node.value.id for node in ast.walk(function) if isinstance(node, ast.Return) and isinstance(node.value, ast.Name)}
    keys = set()
    for node in ast.walk(function):
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign):
            targets, value = [node.target], node.value
        else:
            continue
        for target in targets:
            if isinstance(target, ast.Name) and target.id in returned and isinstance(value, ast.Dict):
                keys.update(key.value for key in value.keys if isinstance(key, ast.Constant) and isinstance(key.value, str))
            elif (
                isinstance(target, ast.Subscript)
                and isinstance(target.value, ast.Name)
                and target.value.id in returned
                and _subscript_key(target) is not None
            ):
                keys.add(_subscript_key(target))
    if not keys:
        raise RecordError(f"{path}'s evaluate returns no dict with keys at the tag")
    return sorted(keys)


def canonical_keys(source: str, path: str) -> list[str]:
    """The strings of the module-level `CANONICAL_KEYS` list."""
    for node in _parse(source, path).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "CANONICAL_KEYS" for t in node.targets):
            keys = [item.value for item in ast.walk(node.value) if isinstance(item, ast.Constant) and isinstance(item.value, str)]
            if keys:
                return sorted(set(keys))
    raise RecordError(f"{path} holds no CANONICAL_KEYS list at the tag")


def status_values(source: str, path: str) -> list[str]:
    """Each string literal the file gives the `status` key."""
    values = set()
    for node in ast.walk(_parse(source, path)):
        if isinstance(node, ast.Dict):
            values.update(
                value.value
                for key, value in zip(node.keys, node.values)
                if isinstance(key, ast.Constant) and key.value == "status" and isinstance(value, ast.Constant) and isinstance(value.value, str)
            )
        elif isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(_subscript_key(t) == "status" for t in targets):
                values.add(node.value.value)
        elif isinstance(node, ast.keyword) and node.arg == "status" and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            values.add(node.value.value)
    if not values:
        raise RecordError(f"{path} gives the status key no value at the tag")
    return sorted(values)


def workflow_keys(text: str, path: str) -> list[str]:
    try:
        table = tomllib.loads(text).get("workflow")
    except tomllib.TOMLDecodeError as error:
        raise RecordError(f"{path} does not parse at the tag: {error}") from None
    if not isinstance(table, dict) or not table:
        raise RecordError(f"{path} holds no [workflow] table at the tag")
    return sorted(table)


def installer_commands(cli: str, read) -> list[str]:
    """The commands the installer CLI registers: each command module it loops over, and each literal command."""
    modules = dict(_REQUIRE.findall(cli))
    registered = {modules[name] for group in _LOOP.findall(cli) for name in re.findall(r"\w+", group) if name in modules}
    commands = {literal.split()[0] for literal in _DIRECT_COMMAND.findall(cli)}
    for module in sorted(registered):
        path = f"{INSTALLER_COMMANDS}/{module}.js"
        text = read(path)
        if text is None:
            raise RecordError(f"{path}, a command module {INSTALLER_CLI} registers, is not in the tag's tree")
        field = _COMMAND_FIELD.search(text)
        if field is None:
            raise RecordError(f"{path} names no command at the tag")
        commands.add(field.group(1).split()[0])
    if not commands:
        raise RecordError(f"{INSTALLER_CLI} registers no command at the tag")
    return sorted(commands)


def stage_text_kinds(text: str) -> set[str]:
    kinds = set()
    for match in _KIND_LEAD.finditer(text):
        kinds.add(match.group(2))
        if match.group(1):
            rest = text[match.end() :]
            end = _SENTENCE_END.search(rest)
            kinds.update(_KIND_QUOTED.findall(rest[: end.start() if end else len(rest)]))
    return kinds


def handoff_kinds(source: str, path: str) -> set[str]:
    kinds = set()
    for node in ast.walk(_parse(source, path)):
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(t, ast.Name) and t.id.endswith("HANDOFF_KINDS") for t in targets):
                kinds.update(item.value for item in ast.walk(node.value) if isinstance(item, ast.Constant) and isinstance(item.value, str))
    return kinds


# ---------------------------------------------------------------------------
# The test files, the stage prose and the lines that pin it
# ---------------------------------------------------------------------------


def _parts(path: str) -> list[str]:
    return path.split("/")


def is_python_test_file(path: str) -> bool:
    """A `.py` file under the two test folders, outside a fixtures folder, named `test_*`, `test-*` or `conftest.py`."""
    parts = _parts(path)
    name = parts[-1]
    if not _under(path, TEST_FOLDERS) or "fixtures" in parts or "__pycache__" in parts or not name.endswith(".py"):
        return False
    return name.startswith(("test_", "test-")) or name == "conftest.py"


def is_prose_pin_file(path: str) -> bool:
    """A `*_prose.py` test, outside a fixtures folder: a test that pins stage wording."""
    parts = _parts(path)
    return _under(path, TEST_FOLDERS) and "fixtures" not in parts and "__pycache__" not in parts and parts[-1].endswith(PROSE_PIN_SUFFIX)


def count_lines(data: bytes) -> int:
    """The lines of a file: a LF, a CR LF or a lone CR ends one, and a last line with no line end counts."""
    text = data.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
    return text.count("\n") + (1 if text and not text.endswith("\n") else 0)


def prose_pin_lines(files: dict[str, bytes]) -> int:
    """The lines of the prose tests among `files` (each path mapped to its bytes)."""
    return sum(count_lines(data) for path, data in files.items() if is_prose_pin_file(path))


def read_prose_sets(path: Path | str = PROSE_SETS) -> dict[str, list[str]]:
    """Each phase the data file declares, mapped to the files, by their path from the root, its stage prose holds."""
    try:
        phases = json.loads(Path(path).read_text(encoding="utf-8"))["phases"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise RecordError(f"the stage-prose sets {path} cannot be read: {error}") from None
    if not isinstance(phases, dict) or not phases or any(
        not isinstance(files, list) or not files or not all(isinstance(file, str) and file for file in files) for files in phases.values()
    ):
        raise RecordError(f"the stage-prose sets {path} declare no phase with its files")
    return phases


def read_prose_allowances(path: Path | str = PROSE_ALLOWANCES) -> list:
    """The entries of the stage-prose allowances, as the data file holds them: `stage_prose_problems` checks each."""
    try:
        allowances = json.loads(Path(path).read_text(encoding="utf-8"))["allowances"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise RecordError(f"the stage-prose allowances {path} cannot be read: {error}") from None
    if not isinstance(allowances, list):
        raise RecordError(f"the stage-prose allowances {path} hold no allowances list")
    return allowances


def stage_prose_figures(sets: dict[str, list[str]], read) -> dict[str, int]:
    """Each phase's bytes of stage prose; `read(path)` gives a file's bytes, or None when there is none."""
    figures = {}
    for phase, files in sorted(sets.items()):
        total = 0
        for path in files:
            data = read(path)
            if data is None:
                raise RecordError(f"{path}, a file the {phase} phase's stage prose holds, is not in the tree")
            total += len(data)
        figures[phase] = total
    return figures


def _tree_files(root: Path, wanted) -> dict[str, Path]:
    """Each file under the two test folders of a work tree that `wanted` takes, by its path from the root."""
    found = {}
    for folder in TEST_FOLDERS:
        base = root / folder
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            relative = path.relative_to(root).as_posix()
            if wanted(relative) and path.is_file():
                found[relative] = path
    return dict(sorted(found.items()))


def tree_python_test_files(root: Path | str) -> dict[str, str]:
    """The text of each Python test file of a work tree, by its path from the root."""
    return {path: file.read_text(encoding="utf-8", errors="replace") for path, file in _tree_files(Path(root), is_python_test_file).items()}


def tree_stage_prose_figures(root: Path | str) -> dict[str, int]:
    """Each phase's bytes of stage prose in a work tree."""
    root = Path(root)

    def read(path: str) -> bytes | None:
        file = root / path
        return file.read_bytes() if file.is_file() else None

    return stage_prose_figures(read_prose_sets(), read)


def tree_prose_pin_lines(root: Path | str) -> int:
    """The lines of the prose tests of a work tree."""
    return prose_pin_lines({path: file.read_bytes() for path, file in _tree_files(Path(root), is_prose_pin_file).items()})


# ---------------------------------------------------------------------------
# Detectors: git started directly, a real-time bound, a gate stand-in
# ---------------------------------------------------------------------------

_PROCESS_STARTERS = frozenset(
    {
        "subprocess.run",
        "subprocess.Popen",
        "subprocess.call",
        "subprocess.check_call",
        "subprocess.check_output",
        "subprocess.getoutput",
        "subprocess.getstatusoutput",
        "os.system",
        "os.popen",
        "os.posix_spawn",
        "os.posix_spawnp",
        "asyncio.create_subprocess_exec",
        "asyncio.create_subprocess_shell",
        "pty.spawn",
    }
    | {f"os.{verb}{suffix}" for verb in ("exec", "spawn") for suffix in ("l", "le", "lp", "lpe", "v", "ve", "vp", "vpe")}
)
_SHELLS = frozenset({"sh", "bash", "zsh", "dash", "/bin/sh", "/bin/bash", "/usr/bin/env"})
# The function of `tests/ucg_git.py` and of `lib/git_call.py` that returns the absolute path of git.
_GIT_LOOKUP = "git_path"
# A shell command that runs git: at its start, after a separator, or in a command substitution.
_SHELL_GIT = re.compile(r"(?:^|[;&|(]|\$\()\s*(?:\w+=\S*\s+)*git(?:\s|$)")
_REAL_TIME = frozenset(f"time.{name}{suffix}" for name in ("time", "monotonic", "perf_counter") for suffix in ("", "_ns"))
_MATRIX_MODULE, _MATRIX_READER = "operator_owed", "read_matrix"
_GATE_MODULE = "gate_eval"


def _parsed(text: str) -> ast.Module | None:
    try:
        return ast.parse(text)
    except (SyntaxError, ValueError):
        return None


def _imports(tree: ast.Module) -> dict[str, str]:
    """Each name a file binds by an import, mapped to the dotted name it stands for."""
    names = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names[alias.asname or alias.name.split(".")[0]] = alias.name if alias.asname else alias.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom) and node.module:
            for alias in node.names:
                names[alias.asname or alias.name] = f"{node.module}.{alias.name}"
    return names


def _dotted(node: ast.AST, imports: dict[str, str]) -> str | None:
    """The dotted name an expression such as `subprocess.run` stands for, through the file's imports."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return None
    parts.append(imports.get(node.id, node.id))
    return ".".join(reversed(parts))


def _bound(tree: ast.Module) -> dict[str, list[ast.AST]]:
    """Each name the file binds, anywhere, mapped to every value it binds it to; a loop's
    name is bound to each item of what it loops over."""
    bound: dict[str, list[ast.AST]] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.NamedExpr)) and node.value is not None:
            for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                if isinstance(target, ast.Name):
                    bound.setdefault(target.id, []).append(node.value)
        elif isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)) and isinstance(node.target, ast.Name):
            items = node.iter.elts if isinstance(node.iter, (ast.List, ast.Tuple, ast.Set)) else [node.iter]
            bound.setdefault(node.target.id, []).extend(items)
    return bound


def _head_name(node: ast.AST) -> str | None:
    """The name at the head of a command: the command itself, its first word, or what it is added to."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Starred):
        return _head_name(node.value)
    if isinstance(node, (ast.List, ast.Tuple)) and node.elts:
        return _head_name(node.elts[0])
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _head_name(node.left)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("list", "tuple") and node.args:
        return _head_name(node.args[0])
    return None


class _GitStarts:
    """The places a file starts git: a process starter or a runner of the file given git, and a lookup of git."""

    def __init__(self, tree: ast.Module):
        self.tree = tree
        self.imports = _imports(tree)
        self.bound = _bound(tree)
        self.functions: dict[str, ast.AST] = {}
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self.functions.setdefault(node.name, node)
        # Each runner of the file: a function that hands one of these parameters on as a command.
        self.runners: dict[str, set[str]] = {}

    def gitish(self, node: ast.AST, seen: frozenset = frozenset()) -> bool:
        """Whether an expression is git, a path to git, an argv that starts git or a shell command that runs it."""
        if isinstance(node, ast.Constant):
            value = node.value
            return isinstance(value, str) and (value == "git" or value.endswith("/git") or bool(_SHELL_GIT.match(value)))
        if isinstance(node, ast.JoinedStr):
            first = node.values[0] if node.values else None
            return isinstance(first, ast.Constant) and isinstance(first.value, str) and bool(_SHELL_GIT.match(first.value))
        if isinstance(node, (ast.List, ast.Tuple)):
            if not node.elts:
                return False
            if self.gitish(node.elts[0], seen):
                return True
            words = [item.value for item in node.elts if isinstance(item, ast.Constant) and isinstance(item.value, str)]
            return bool(words) and words[0] in _SHELLS and any(_SHELL_GIT.search(word) for word in words[1:])
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return self.gitish(node.left, seen)
        if isinstance(node, (ast.Starred, ast.Subscript)):
            return self.gitish(node.value, seen)
        if isinstance(node, ast.IfExp):
            return self.gitish(node.body, seen) or self.gitish(node.orelse, seen)
        if isinstance(node, ast.Call):
            name = _dotted(node.func, self.imports)
            # The lookup of git that the shared helper and lib/git_call.py offer, under any name a file imports it.
            if name is not None and name.rsplit(".", 1)[-1] == _GIT_LOOKUP:
                return True
            # A lookup of git with shutil.which is a finding of its own (see `lines`).
            if name in ("shlex.split", "list", "tuple"):
                return bool(node.args) and self.gitish(node.args[0], seen)
            if name in ("os.path.join", "posixpath.join") and node.args:
                return self.gitish(node.args[-1], seen)
            # `"git status".split()`: the words of a command line.
            return isinstance(node.func, ast.Attribute) and node.func.attr == "split" and self.gitish(node.func.value, seen)
        if isinstance(node, ast.Name) and node.id not in seen:
            return any(self.gitish(value, seen | {node.id}) for value in self.bound.get(node.id, []))
        return False

    def _starter(self, call: ast.Call) -> bool:
        return _dotted(call.func, self.imports) in _PROCESS_STARTERS

    def _runner(self, call: ast.Call) -> bool:
        return isinstance(call.func, ast.Name) and bool(self.runners.get(call.func.id))

    def _commands(self, call: ast.Call):
        """The arguments that can name what a process starter, or a runner of the file, starts."""
        if self._starter(call):
            yield from call.args
            yield from (keyword.value for keyword in call.keywords if keyword.arg in ("args", "executable", "file", "path"))
            return
        function = self.functions[call.func.id]
        names = [arg.arg for arg in [*function.args.posonlyargs, *function.args.args]]
        vararg = function.args.vararg.arg if function.args.vararg else None
        heads = self.runners[call.func.id]
        for index, arg in enumerate(call.args):
            if isinstance(arg, ast.Starred):
                break
            if (index < len(names) and names[index] in heads) or (index == len(names) and vararg in heads):
                yield arg
        yield from (keyword.value for keyword in call.keywords if keyword.arg in heads)

    def lines(self) -> list[int]:
        """The line of each place the file starts git directly."""
        changed = True
        while changed:
            changed = False
            for name, function in self.functions.items():
                params = {arg.arg for arg in [*function.args.posonlyargs, *function.args.args, *function.args.kwonlyargs]}
                if function.args.vararg:
                    params.add(function.args.vararg.arg)
                for call in (node for node in ast.walk(function) if isinstance(node, ast.Call)):
                    if not (self._starter(call) or self._runner(call)):
                        continue
                    for argument in self._commands(call):
                        head = _head_name(argument)
                        if head in params and head not in self.runners.setdefault(name, set()):
                            self.runners[name].add(head)
                            changed = True
        found = set()
        for call in (node for node in ast.walk(self.tree) if isinstance(node, ast.Call)):
            if _dotted(call.func, self.imports) == "shutil.which" and call.args and self.gitish(call.args[0]):
                found.add(call.lineno)
            elif (self._starter(call) or self._runner(call)) and any(self.gitish(arg) for arg in self._commands(call)):
                found.add(call.lineno)
        return sorted(found)


def git_start_lines(text: str) -> list[int]:
    """The line of each place a Python file starts git directly."""
    tree = _parsed(text)
    return [] if tree is None else _GitStarts(tree).lines()


def direct_git_files(files: dict[str, str]) -> list[str]:
    """Each Python test file among `files` (each path mapped to its text) that starts git directly."""
    return sorted(path for path, text in files.items() if is_python_test_file(path) and git_start_lines(text))


def _functions(tree: ast.Module):
    """Each module-level function and each method of a module-level class, by the name a finding gives
    it, and the statements outside them as `<module>`."""
    outside = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield node.name, node
        elif isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    yield f"{node.name}.{item.name}", item
                else:
                    outside.append(item)
            outside.extend(ast.Expr(value=decorator) for decorator in node.decorator_list)
        else:
            outside.append(node)
    yield "<module>", ast.Module(body=outside, type_ignores=[])


class _Clock:
    """The real-time readings of one function, and the differences of two of them."""

    def __init__(self, function: ast.AST, imports: dict[str, str]):
        self.imports = imports
        self.readings: set[str] = set()
        self.differences: set[str] = set()
        assigns = [node for node in ast.walk(function) if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None]
        changed = True
        while changed:
            changed = False
            for node in assigns:
                for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                    if not isinstance(target, ast.Name):
                        continue
                    for names, test in ((self.readings, self.reading), (self.differences, self.difference)):
                        if target.id not in names and test(node.value):
                            names.add(target.id)
                            changed = True

    def reading(self, node: ast.AST) -> bool:
        if isinstance(node, ast.Call):
            return _dotted(node.func, self.imports) in _REAL_TIME
        return isinstance(node, ast.Name) and node.id in self.readings

    def difference(self, node: ast.AST) -> bool:
        """A difference of two real-time readings, or one scaled by a constant."""
        if isinstance(node, ast.BinOp):
            if isinstance(node.op, ast.Sub):
                return self.reading(node.left) and self.reading(node.right)
            if isinstance(node.op, (ast.Mult, ast.Div, ast.FloorDiv)):
                if self.difference(node.left) and self.constant(node.right):
                    return True
                return isinstance(node.op, ast.Mult) and self.constant(node.left) and self.difference(node.right)
            return False
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("abs", "float", "int", "round"):
            return bool(node.args) and self.difference(node.args[0])
        return isinstance(node, ast.Name) and node.id in self.differences

    def constant(self, node: ast.AST) -> bool:
        """An expression that reads no real-time clock: numbers, names, a script's constants."""
        for item in ast.walk(node):
            if isinstance(item, ast.Call) and _dotted(item.func, self.imports) in _REAL_TIME:
                return False
            if isinstance(item, ast.Name) and (item.id in self.readings or item.id in self.differences):
                return False
        return True

    def bounded(self, compare: ast.Compare) -> bool:
        """Whether a comparison holds a real-time interval under a constant upper bound."""
        operands = [compare.left, *compare.comparators]
        for left, operator, right in zip(operands, compare.ops, operands[1:]):
            if isinstance(operator, (ast.Lt, ast.LtE)) and self.difference(left) and self.constant(right):
                return True
            if isinstance(operator, (ast.Gt, ast.GtE)) and self.constant(left) and self.difference(right):
                return True
        return False


def real_time_bounds(files: dict[str, str]) -> list[str]:
    """Each test among the Python test files of `files`, as `<file>::<function>`, that bounds a real-time interval."""
    found = []
    for path, text in sorted(files.items()):
        tree = _parsed(text) if is_python_test_file(path) else None
        if tree is None:
            continue
        imports = _imports(tree)
        for name, function in _functions(tree):
            clock = _Clock(function, imports)
            if any(isinstance(node, ast.Compare) and clock.bounded(node) for node in ast.walk(function)):
                found.append(f"{path}::{name}")
    return sorted(set(found))


def gate_functions(source: str) -> set[str]:
    """The names of the module-level functions of `gate_eval.py`'s source."""
    tree = _parsed(source)
    return set() if tree is None else {node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}


def _mentions(text: str, module: str) -> bool:
    return re.search(rf"(?<!\w){module}(?!\w)", text) is not None


class _Replacements:
    """The places a file patches, stubs or replaces a gate function or the matrix reader."""

    def __init__(self, tree: ast.Module, functions: set[str]):
        self.functions = functions
        self.bound = _bound(tree)
        self.imported = _imports(tree)

    def _texts(self, node: ast.AST) -> list[str]:
        """The text of a target, and of what each name in it is bound to, and each name in that, and so on:
        a module loaded from a path constant and held under any name is followed back to its path."""
        texts = [ast.unparse(node)]
        seen: set[str] = set()
        pending = [node]
        while pending:
            for item in ast.walk(pending.pop()):
                if not isinstance(item, ast.Name) or item.id in seen:
                    continue
                seen.add(item.id)
                if item.id in self.imported:
                    texts.append(self.imported[item.id])
                for value in self.bound.get(item.id, []):
                    texts.append(ast.unparse(value))
                    pending.append(value)
        return texts

    def _target(self, texts: list[str], attribute: str) -> bool:
        if attribute in self.functions and any(_mentions(text, _GATE_MODULE) for text in texts):
            return True
        return attribute == _MATRIX_READER and any(_mentions(text, _MATRIX_MODULE) for text in texts)

    def _module(self, key: ast.AST) -> bool:
        value = key.value if isinstance(key, ast.Constant) else None
        return isinstance(value, str) and (_mentions(value, _GATE_MODULE) or _mentions(value, _MATRIX_MODULE))

    def site(self, node: ast.AST) -> bool:
        if isinstance(node, ast.Call):
            func = ast.unparse(node.func)
            last = func.rsplit(".", 1)[-1]
            args = node.args
            strings = [isinstance(arg, ast.Constant) and isinstance(arg.value, str) for arg in args]
            if last in ("setattr", "delattr") or func.endswith("patch.object"):
                if len(args) >= 2 and strings[1]:
                    return self._target(self._texts(args[0]), args[1].value)
                if args and strings[0] and "." in args[0].value:
                    module, _, attribute = args[0].value.rpartition(".")
                    return self._target([module], attribute)
                return False
            if last == "patch" and args and strings[0]:
                module, _, attribute = args[0].value.rpartition(".")
                return self._target([module], attribute)
            if last == "setitem" and len(args) >= 2 and "modules" in ast.unparse(args[0]):
                return self._module(args[1])
            return False
        if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign, ast.Delete)):
            targets = node.targets if isinstance(node, (ast.Assign, ast.Delete)) else [node.target]
            for target in targets:
                if isinstance(target, ast.Attribute) and self._target(self._texts(target.value), target.attr):
                    return True
                if isinstance(target, ast.Subscript) and "modules" in ast.unparse(target.value) and self._module(target.slice):
                    return True
        return False


def gate_replacements(files: dict[str, str], functions: set[str]) -> list[str]:
    """Each test among the Python test files of `files`, as `<file>::<function>`, that stands in for a gate
    function (`functions`, the names `gate_eval.py` holds) or the matrix reader."""
    found = []
    for path, text in sorted(files.items()):
        tree = _parsed(text) if is_python_test_file(path) else None
        if tree is None:
            continue
        finder = _Replacements(tree, functions)
        for name, function in _functions(tree):
            if any(finder.site(node) for node in ast.walk(function)):
                found.append(f"{path}::{name}")
    return sorted(set(found))


# ---------------------------------------------------------------------------
# The lints and the budget, on a work tree against the record
# ---------------------------------------------------------------------------


def direct_git_problems(record: dict, root: Path | str) -> list[str]:
    """Each Python test file of the tree that starts git directly and is not in the record's set."""
    listed = set(record[DIRECT_GIT_KEY])
    files = tree_python_test_files(root)
    return [
        f"{path} starts git directly (line {', '.join(map(str, git_start_lines(files[path])))}), and the baseline record "
        "does not list it: start git through tests/ucg_git.py or lib/git_call.py"
        for path in direct_git_files(files)
        if path not in listed
    ]


def real_time_problems(record: dict, root: Path | str) -> list[str]:
    """Each test of the tree that bounds a real-time interval and is not in the record's set."""
    listed = set(record[REAL_TIME_KEY])
    return [
        f"{test} compares the difference of two real-time clock readings with a constant upper bound, "
        "and the baseline record does not list it: bound CPU time, or wait on an event"
        for test in real_time_bounds(tree_python_test_files(root))
        if test not in listed
    ]


def gate_replacement_problems(record: dict, root: Path | str) -> list[str]:
    """Each test of the tree that stands in for a gate function or the matrix reader and is not in the record's set."""
    listed = set(record[GATE_REPLACING_KEY])
    gate = Path(root) / GATE_EVAL
    try:
        functions = gate_functions(gate.read_text(encoding="utf-8"))
    except OSError as error:
        raise RecordError(f"{GATE_EVAL} cannot be read: {error}") from None
    if not functions:
        raise RecordError(f"{GATE_EVAL} holds no function")
    return [
        f"{test} replaces a function {GATE_EVAL} holds or {_MATRIX_MODULE}.py's {_MATRIX_READER}, and the baseline "
        "record does not list it: run gate_eval.py on gate files written to disk"
        for test in gate_replacements(tree_python_test_files(root), functions)
        if test not in listed
    ]


_STAGE_PROSE_WORDS = re.compile(r"\bstage\s+prose\b", re.IGNORECASE)
_ALLOWANCE_KEYS = frozenset({"phase", "bytes", "fragment"})


def _allowance_problem(entry, phases, held: set[str], root: Path) -> str | None:
    """Why one entry of the stage-prose allowances is refused, or None when it stands."""
    if not isinstance(entry, dict) or set(entry) != _ALLOWANCE_KEYS:
        return f"is not an object of {', '.join(sorted(_ALLOWANCE_KEYS))}"
    phase, allowed, fragment = entry["phase"], entry["bytes"], entry["fragment"]
    if phase not in phases:
        return f"names {phase!r}, not a phase the stage-prose sets declare"
    head = f"for the {phase} phase"
    if not isinstance(allowed, int) or isinstance(allowed, bool) or allowed <= 0:
        return f"{head} allows {allowed!r}, not a positive number of bytes"
    if not isinstance(fragment, str) or not fragment.endswith(".yaml") or "/" in fragment or "\\" in fragment or fragment.startswith("."):
        return f"{head} names {fragment!r}, not the file name of a change fragment"
    if fragment in held:
        return f"{head} names {fragment}, a fragment the baseline record holds, not a pending one"
    path = root / FRAGMENTS / fragment
    if not path.is_file():
        return f"{head} names {fragment}, which is not under {FRAGMENTS}/"
    if not _STAGE_PROSE_WORDS.search(path.read_text(encoding="utf-8", errors="replace")):
        return f'{head} names {fragment}, which does not hold the words "stage prose"'
    return None


def stage_prose_problems(record: dict, root: Path | str, allowances: list | None = None) -> list[str]:
    """Each phase whose figure in the tree is more than 10% above its baseline value and grew by more bytes than
    the stage-prose allowances give it (`allowances`, or the data file's when None), and each allowance refused."""
    root = Path(root)
    baseline = record[STAGE_PROSE_KEY]
    figures = tree_stage_prose_figures(root)
    held = set(record["fragments"])
    allowed = dict.fromkeys(figures, 0)
    problems = []
    for number, entry in enumerate(read_prose_allowances() if allowances is None else allowances, start=1):
        problem = _allowance_problem(entry, figures, held, root)
        if problem is None:
            allowed[entry["phase"]] += entry["bytes"]
        else:
            problems.append(f"stage prose allowance {number} {problem}")
    for phase, now in sorted(figures.items()):
        before = baseline.get(phase)
        if not isinstance(before, int):
            problems.append(f"the baseline record holds no stage prose figure for the {phase} phase")
        elif now * 10 > before * 11 and now - before > allowed[phase]:
            problems.append(
                f"the {phase} phase's stage prose grew from {before} to {now} bytes, more than 10% over its baseline "
                f"value and {now - before - allowed[phase]} bytes past the {allowed[phase]} the stage prose allowances give "
                f"it: add an entry to {PROSE_ALLOWANCES.name} naming the pending change fragment that states the growth"
            )
    return problems


# ---------------------------------------------------------------------------
# Reading the tag with git
# ---------------------------------------------------------------------------


def _git_env() -> dict[str, str]:
    """The environment without the variables that point git at another repository or index."""
    keep = {"GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM"}
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_") or key in keep}
    env.update(GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0")
    return env


def _run_git(repo: Path, *args: str, stdin: bytes | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], input=stdin, capture_output=True, env=_git_env(), check=False)


def _git(repo: Path, *args: str, stdin: bytes | None = None) -> bytes:
    done = _run_git(repo, *args, stdin=stdin)
    if done.returncode != 0:
        raise RecordError(f"git {args[0]} failed: {done.stderr.decode('utf-8', 'replace').strip()}")
    return done.stdout


def toplevel(path: Path) -> Path:
    return Path(_git(path, "rev-parse", "--show-toplevel").decode("utf-8").strip())


def resolve_tag(repo: Path, tag: str) -> str:
    """The commit the tag points at; a revision that is not a tag of the repository is refused."""
    refusal = f"{tag!r} is not a tag of the repository: the record is written from a release tag alone"
    ref = f"refs/tags/{tag}"
    if not tag or tag.startswith("-") or _run_git(repo, "check-ref-format", ref).returncode != 0:
        raise RecordError(refusal)
    done = _run_git(repo, "rev-parse", "--verify", "--quiet", "--end-of-options", f"{ref}^{{commit}}")
    commit = done.stdout.decode("utf-8").strip()
    if done.returncode != 0 or not commit:
        raise RecordError(refusal)
    return commit


def _under(path: str, folders) -> bool:
    return any(path == folder or path.startswith(folder + "/") for folder in folders)


def _tree(repo: Path, commit: str, folders) -> dict[str, str]:
    """Each blob under `folders` at the commit, by its path from the root, mapped to its object id."""
    listing = _git(repo, "ls-tree", "-r", "-z", "--full-tree", commit, "--", *folders)
    blobs = {}
    for item in listing.split(b"\0"):
        if not item:
            continue
        meta, _, path = item.partition(b"\t")
        _mode, kind, oid = meta.split()
        if kind == b"blob":
            blobs[path.decode("utf-8")] = oid.decode("ascii")
    return blobs


def _contents(repo: Path, oids) -> dict[str, bytes]:
    """The bytes of each object, read in one `git cat-file --batch`."""
    wanted = sorted(set(oids))
    if not wanted:
        return {}
    out = _git(repo, "cat-file", "--batch", stdin="".join(oid + "\n" for oid in wanted).encode("ascii"))
    contents, position = {}, 0
    for oid in wanted:
        newline = out.index(b"\n", position)
        header = out[position:newline].split()
        if len(header) != 3 or header[1] != b"blob":
            raise RecordError(f"git cat-file could not read {oid}")
        start = newline + 1
        size = int(header[2])
        contents[oid] = out[start : start + size]
        position = start + size + 1
    return contents


def build_record(repo: Path, tag: str) -> dict:
    commit = resolve_tag(repo, tag)
    tree = _tree(repo, commit, [*TEST_FOLDERS, FRAGMENTS, SKILLS, os.path.dirname(INSTALLER_CLI)])
    test_files = [path for path in tree if _under(path, TEST_FOLDERS) and not _under(path, (RECORD_FOLDER,))]
    stage_text = [path for path in tree if _under(path, (SKILLS,)) and path.endswith(".md") and "tests" not in path.split("/")]
    scripts = [
        path
        for path in tree
        if _under(path, (SKILLS,)) and path.endswith(".py") and "scripts" in path.split("/") and "tests" not in path.split("/")
    ]
    surface_files = [GATE_EVAL, PREFLIGHT, ENVELOPE, CUSTOMIZE, INSTALLER_CLI]
    for path in surface_files:
        if path not in tree:
            raise RecordError(f"{path} is not in the tree of the tag {tag!r}")
    commands = [path for path in tree if _under(path, (INSTALLER_COMMANDS,))]
    prose_sets = read_prose_sets()
    prose_files = sorted({path for files in prose_sets.values() for path in files if path in tree})
    contents = _contents(repo, [tree[path] for path in {*test_files, *stage_text, *scripts, *surface_files, *commands, *prose_files}])

    def text(path: str) -> str | None:
        if path not in tree:
            return None
        try:
            return contents[tree[path]].decode("utf-8")
        except UnicodeDecodeError:
            raise RecordError(f"{path} is not UTF-8 at the tag") from None

    kinds = set()
    for path in stage_text:
        kinds |= stage_text_kinds(text(path) or "")
    for path in scripts:
        kinds |= handoff_kinds(text(path) or "", path)
    if not kinds:
        raise RecordError(f"no escalation or hand-off kind is given at the tag {tag!r}")

    fragments = sorted(path[len(FRAGMENTS) + 1 :] for path in tree if _under(path, (FRAGMENTS,)) and path.endswith(".yaml"))
    envelope = text(ENVELOPE) or ""
    gate_eval = text(GATE_EVAL) or ""
    tests = {path: contents[tree[path]] for path in test_files}
    test_texts = {path: data.decode("utf-8", errors="replace") for path, data in tests.items() if is_python_test_file(path)}
    return {
        "tag": tag,
        "fragments": fragments,
        STAGE_PROSE_KEY: stage_prose_figures(prose_sets, lambda path: contents[tree[path]] if path in tree else None),
        PROSE_PINS_KEY: prose_pin_lines(tests),
        DIRECT_GIT_KEY: direct_git_files(test_texts),
        REAL_TIME_KEY: real_time_bounds(test_texts),
        GATE_REPLACING_KEY: gate_replacements(test_texts, gate_functions(gate_eval)),
        "files": {path: file_entry(contents[tree[path]], path) for path in sorted(test_files)},
        "surfaces": {
            "escalation_kinds": sorted(kinds),
            "gate_eval_flags": argparse_flags(gate_eval, GATE_EVAL),
            "gate_eval_keys": evaluate_keys(gate_eval, GATE_EVAL),
            "headless_envelope_keys": canonical_keys(envelope, ENVELOPE),
            "headless_envelope_status_values": status_values(envelope, ENVELOPE),
            "installer_commands": installer_commands(text(INSTALLER_CLI) or "", text),
            "preflight_check_flags": argparse_flags(text(PREFLIGHT) or "", PREFLIGHT),
            "workflow_keys": workflow_keys(text(CUSTOMIZE) or "", CUSTOMIZE),
        },
    }


def encode_record(record: dict) -> str:
    return json.dumps(record, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def write_record(record: dict, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    temporary = out.with_name(f".{out.name}.tmp")
    temporary.write_text(encode_record(record), encoding="utf-8", newline="\n")
    os.replace(temporary, out)


# ---------------------------------------------------------------------------
# Reading the record and the changed-tests list
# ---------------------------------------------------------------------------


def read_record(path: Path | str) -> dict:
    """The record's known top-level keys; a key this reader does not know is left unread."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise RecordError(f"the baseline record {path} cannot be read: {error}") from None
    if not isinstance(data, dict):
        raise RecordError(f"the baseline record {path} is not one JSON object")
    missing = [key for key in TOP_LEVEL_KEYS if key not in data]
    if missing:
        raise RecordError(f"the baseline record {path} lacks {', '.join(missing)}")
    return {key: data[key] for key in TOP_LEVEL_KEYS}


def _entry_problem(entry) -> str | None:
    if not isinstance(entry, dict):
        return "is not an object"
    unknown = sorted(set(entry) - ENTRY_KEYS)
    if unknown:
        return f"holds keys an entry does not have: {', '.join(unknown)}"
    if not isinstance(entry.get("file"), str) or not entry["file"]:
        return "names no file"
    done = entry.get("done")
    if not isinstance(done, list) or not done or any(value not in DONE_VALUES for value in done):
        return f"says what was done as {done!r}, not one or more of {', '.join(DONE_VALUES)}"
    if not isinstance(entry.get("words"), str) or not entry["words"].strip():
        return "holds no words on what changed"
    functions = entry.get("test_functions", {})
    if not isinstance(functions, dict) or any(not isinstance(name, str) or not (value is None or isinstance(value, str)) for name, value in functions.items()):
        return "holds test functions that are not names mapped to a sha256 or null"
    for key in ("outside", "sha256"):
        if key in entry and not isinstance(entry[key], str):
            return f"holds a {key} that is not a sha256"
    return None


def read_changed_tests(path: Path | str) -> list[dict]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise RecordError(f"the changed-tests list {path} cannot be read: {error}") from None
    entries = data.get("entries") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        raise RecordError(f"the changed-tests list {path} holds no entries list")
    for number, entry in enumerate(entries, start=1):
        problem = _entry_problem(entry)
        if problem is not None:
            raise RecordError(f"entry {number} of the changed-tests list {path} {problem}")
    return entries


# ---------------------------------------------------------------------------
# Comparing a tree with the record and the list
# ---------------------------------------------------------------------------


def _says_removed(entries: list[dict]) -> bool:
    return bool(entries) and "removed" in entries[-1]["done"]


def compare_with_record(record: dict, entries: list[dict], root: Path | str) -> list[str]:
    root = Path(root)
    files = record["files"]
    problems: list[str] = []
    by_file: dict[str, list[dict]] = {}
    for number, entry in enumerate(entries, start=1):
        path = entry["file"]
        if _STORY_KEY.search(entry["words"]):
            problems.append(f"entry {number} ({path}): its words hold the shape of a story key: {entry['words']!r}")
        recorded = files.get(path)
        if recorded is None:
            problems.append(f"entry {number} names {path}, a file the record does not hold")
            continue
        for name in entry.get("test_functions", {}):
            if name not in recorded.get("test_functions", {}):
                problems.append(f"entry {number} names {path}::{name}, a test function the record does not hold")
        if "test_functions" in recorded:
            said = sorted(OUTSIDE_DONE & set(entry["done"]))
            if said and "outside" not in entry:
                problems.append(
                    f"entry {number} ({path}) says {', '.join(said)} and records no sha256 of the text outside its test functions"
                )
        elif "removed" not in entry["done"] and "sha256" not in entry:
            problems.append(f"entry {number} ({path}) records no sha256 of the file after the change")
        by_file.setdefault(path, []).append(entry)

    for path, recorded in sorted(files.items()):
        listed = by_file.get(path, [])
        current = root / path
        data = current.read_bytes() if current.is_file() else None
        if data is None and not _says_removed(listed):
            problems.append(f"{path} is gone, and its latest entry does not say it was removed")
        if "test_functions" not in recorded:
            if data is None:
                continue
            # The latest entry for the file, never an earlier one: a latest entry that says removed records none.
            latest = listed[-1].get("sha256") if listed else None
            now = sha256(data)
            if now != recorded["sha256"] and now != latest:
                if latest is not None:
                    problems.append(f"{path} differs from the record and from the sha256 its latest entry records")
                elif listed:
                    problems.append(f"{path} differs from the record, and its latest entry records no sha256")
                else:
                    problems.append(f"{path} differs from the record, and no entry records its sha256")
            continue
        parts = python_parts(data) if data is not None else None
        now_functions, now_outside = parts if parts is not None else ({}, None)
        for name, recorded_sha in sorted(recorded["test_functions"].items()):
            naming = [entry for entry in listed if name in entry.get("test_functions", {})]
            if name not in now_functions:
                if not naming:
                    problems.append(f"{path}::{name} is gone, and no entry names it")
                continue
            now = now_functions[name]
            if now != recorded_sha and (not naming or now != naming[-1]["test_functions"][name]):
                problems.append(
                    f"{path}::{name} differs from the record and from the sha256 the latest entry naming it records"
                    if naming
                    else f"{path}::{name} differs from the record, and no entry names it"
                )
        if data is None:
            continue
        outsides = [entry["outside"] for entry in listed if "outside" in entry]
        if now_outside != recorded["outside"] and (not outsides or now_outside != outsides[-1]):
            problems.append(
                f"{path}: its text outside its test functions differs from the record and from the latest entry that records it"
                if outsides
                else f"{path}: its text outside its test functions differs from the record, and no entry records it"
            )
    return problems


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write the baseline record from a release tag alone.")
    parser.add_argument("--tag", required=True, help="the release tag to read every value at")
    parser.add_argument("--repo", default=".", help="a folder of the repository (default: the working folder)")
    parser.add_argument("--out", help=f"where to write the record (default: <repository>/{RECORD_PATH})")
    args = parser.parse_args(argv)
    try:
        repo = toplevel(Path(args.repo))
        record = build_record(repo, args.tag)
        out = Path(args.out) if args.out else repo / RECORD_PATH
        write_record(record, out)
    except (RecordError, OSError) as error:
        print(f"baseline_record.py: {error}", file=sys.stderr)
        return 1
    print(json.dumps({"record": str(out), "tag": args.tag, "files": len(record["files"])}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
