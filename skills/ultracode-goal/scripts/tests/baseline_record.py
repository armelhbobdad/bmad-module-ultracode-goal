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
after the change, when the helpers changed; and `sha256`, the sha256 of a file
that holds no Python test function (a Node test file, a fixture) after the
change.

`compare_with_record` compares a tree with the record and the list, per test
function, and returns one line per problem: a test function of the record gone
while no entry names it, or whose sha256 equals neither the record's nor the
one the latest entry naming it records; a Python file whose text outside its
test functions equals neither the record's nor the latest one an entry records;
any other file of the record gone, or whose sha256 equals neither the record's
nor the one its latest entry records (a file whose latest entry says `removed`
may be gone); an entry naming a file or a test function the record does not
hold; and an entry whose words hold the shape of a story key. It reads only the
files the record lists, under the root it is given.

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

TOP_LEVEL_KEYS = ("files", "fragments", "surfaces", "tag")
DONE_VALUES = ("changed", "extended", "helpers changed", "removed", "regenerated", "reviewed list extended")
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
    contents = _contents(repo, [tree[path] for path in {*test_files, *stage_text, *scripts, *surface_files, *commands}])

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
    return {
        "tag": tag,
        "fragments": fragments,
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
