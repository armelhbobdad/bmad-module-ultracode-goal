#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the guard's armed scalar and the fenced copies it reads records through.

Armed in the kernel start form, the guard is started as
`'<start path>' -I -S -B '<skill-root>/scripts/hooks/guard_pretooluse.py'
'<common dir>'`: the git common dir of the repository the segment launch
pinned is its one argument, the armed scalar.

- `test_scalar_not_hook_cwd`: with a hook input whose working folder is
  another repository (a new repository, `x`, with the session working in it),
  the guard still judges by the pinned repository its armed scalar names: a
  kernel script started with `uv run` there is refused with a rule id of the
  kernel-form class; and the git calls it makes start the `git` path the
  pinned repository's segment record holds in its latest entry that has one,
  not the `git` PATH holds first.
- `test_recorded_git_that_cannot_start`: a recorded `git` path that cannot
  start as recorded (a relative path, a folder, a file with no permission to
  run) is passed over for the `git` PATH holds.
- `test_records_unread_without_a_pin_witness`: on a repository whose pin
  witnesses are all taken away, its segment record still holding a start
  path, the guard reads no record and keeps its earlier rules.
- `test_path_git_where_the_record_holds_none`: where the current segment's
  record holds no `git` path, the git calls start the `git` PATH holds.
- `test_guard_loaded_as_a_module_reads_no_scalar`: the guard loaded as a
  module, not started as the hook, reads no armed scalar, whatever argument
  its process holds, and its git calls start the `git` PATH holds.
- `test_resolver_and_has_pin_parity`: the fenced copies of the record
  resolver in the guard and in the Stop hook hold lib/ucg_records.py's lines,
  in its order, each top-level statement as the library writes it, and the
  guard's fenced copies of `has_pin` and of the pin-state block (the pin
  pair's soundness and the broken-pin way out) hold lib/pin_common.py's
  fenced blocks line for line; one case per copy, and the cases whose ids start with `seeded`
  read a copy of a hook, written to a temporary folder, whose fenced copy
  differs from the library in one line, which the check reports.
- `test_value_sources_per_form`: where the guard takes the protected
  branches, the implementation-artifacts folder, TEA's test-artifacts root
  and the Epic branch prefix. Armed in the kernel form on a fixture a launch
  pinned with `--workflow-values` holding a value other than the default for
  each, its environment holding 8.0.0's values set to others, one case per
  value: a commit on the recorded protected branch is denied by the
  protected-branch rule, and that deny names the recorded Epic branch prefix;
  a commit whose tests-ran marker lies in the recorded implementation-
  artifacts folder is let through; a staged `test.skip(` in an
  acceptance-test file the checklist under the recorded test-artifacts root
  lists is denied. With the default folder recorded and the hook input's
  working folder a subfolder of the repository, a commit whose marker lies in
  the recorded folder is let through; with a later entry, appended through
  the segment record's writing function, holding another protected branch, a
  commit on that branch is denied and one on the earlier branch is not denied
  for it. With the hook input's working folder a repository of its own
  outside the armed one, the armed repository's recorded values still decide
  each of the four, read through the armed scalar, not through the working
  folder's common dir; a seeded copy of the guard that reads them through the
  working folder's `.git` takes them inside the armed repository and not from
  outside it. In 8.0.0's command form on a pinned fixture whose record holds
  other values, and in the kernel form on a repository with no pin witness,
  the guard takes all four from its environment (controls). Its case whose id
  starts with `seeded` runs both controls on a copy of the guard that removes
  8.0.0's values from its environment before it reads them, and each reports
  it.
- `test_values_the_record_lacks`: armed in the kernel form, where the segment
  record holds none of the values, or one in another shape, the protected
  branches and the Epic branch prefix take their defaults, a claude-mem call
  is refused by the recall gate with a reason that names the segment record
  and advises no environment assignment on the hook command, and a commit
  finds no tests-ran marker; where it holds no test-artifacts root, the
  un-skip proof's note says the same and the commit is let through. The
  environment's values are never read. On a pinned repository the guard
  never falls back to 8.0.0's rules: past a later segment folder that holds
  no record, as a session can make one, it reads the latest folder that
  holds a readable record, takes all four values from it and refuses a
  kernel call outside the kernel start form; where the record holds no start
  path it still takes the record's values, and where no folder holds a
  readable record it takes none of the environment's, and in both it
  refuses every kernel call, the kernel start form included, naming the
  segments folder and the one call it lets through, preflight in the kernel
  start form on the start path its own hook command names. A seeded copy of
  the guard that reads the latest folder whatever it holds, one that takes
  the environment's values with no start path recorded, and one that lets
  kernel calls through there, are each reported.

Every launch runs on the shared launch fixture, `launch_repository` in
`conftest.py`; the kernel's modules are never loaded in this process: an entry
the segment record's writing function appends is written by a process of its
own. Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import ast
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_HOOKS = _SCRIPTS / "hooks"
_GUARD = _HOOKS / "guard_pretooluse.py"
_STOP_HOOK = _HOOKS / "budget_stop.py"
_RECORDS = _SCRIPTS / "lib" / "ucg_records.py"
_PIN_COMMON = _SCRIPTS / "lib" / "pin_common.py"
_KERNEL_FLAGS = ("-I", "-S", "-B")
_TIMEOUT = 180
# A rule id as the guard writes one in a deny reason.
_RULE_ID = re.compile(r"(?<![\w-])G-[a-z]+(?:-[a-z]+)*-[0-9]{2}(?![\w-])")
_SEGMENT_FOLDER = re.compile(r"seg-\d{8}T\d{6}Z")
# The fence lines of each copy a hook holds.
_RESOLVER_FENCE = ("# --- ucg_records copy begin", "# --- ucg_records copy end")
_HAS_PIN_FENCE = ("# --- has_pin copy begin", "# --- has_pin copy end")
_PIN_STATE_FENCE = ("# --- pin_state copy begin", "# --- pin_state copy end")


def _git_helper():
    if str(_SCRIPTS / "tests") not in sys.path:
        sys.path.insert(0, str(_SCRIPTS / "tests"))
    import ucg_git

    return ucg_git


def _without_run_values(env: dict) -> dict:
    """`env` without the values a run injects into the hooks, so each hook reads its defaults."""
    return {name: value for name, value in env.items() if not name.startswith("ULTRACODE_") or name == "ULTRACODE_STATE_ROOT"}


def _launch(fixture, values: dict | None = None) -> dict:
    """Launch on the fixture repository, recording `values` as its workflow values when given: what the launch
    printed under `launch`, once its pin witness is there."""
    done = fixture.run(args=("--workflow-values", json.dumps(values)) if values is not None else ())
    assert done.returncode == 0, done.stderr
    launch = json.loads(done.stdout)["launch"]
    assert os.path.lexists(fixture.repo / ".git" / "ucg" / "pin.json"), "the launch wrote no pin witness"
    return launch


def _pin(fixture, values: dict | None = None) -> tuple[str, str]:
    """Launch on the fixture repository: the start path the launch recorded and the repository's common dir."""
    launch = _launch(fixture, values)
    return launch["interpreter"]["start_path"], os.path.realpath(fixture.repo / ".git")


def _state_root(fixture) -> Path:
    """The state root pin copy 1 of the fixture repository names."""
    return Path(json.loads((fixture.repo / ".git" / "ucg" / "pin.json").read_text(encoding="utf-8"))["state_root"])


def _append_to_current_record(fixture, *entries: dict) -> None:
    """Append `entries` to the current segment's record of the pinned fixture repository."""
    segments = _state_root(fixture) / "segments"
    current = max(name for name in os.listdir(segments) if _SEGMENT_FOLDER.fullmatch(name))
    with open(segments / current / "segment.jsonl", "a", encoding="utf-8") as stream:
        stream.write("".join(json.dumps(entry) + "\n" for entry in entries))


def _guard(start: str, common: str, command: str, cwd: Path, env: dict) -> subprocess.CompletedProcess:
    """The guard, started in the kernel start form with the armed scalar `common`, on a Bash call of `command`
    whose hook input names `cwd` as its working folder."""
    event = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)}
    return subprocess.run(
        [start, *_KERNEL_FLAGS, str(_GUARD), common],
        cwd=cwd,
        env=env,
        input=json.dumps(event),
        capture_output=True,
        text=True,
        timeout=_TIMEOUT,
    )


def _reason(done: subprocess.CompletedProcess) -> str:
    try:
        return json.loads(done.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
    except (ValueError, KeyError, TypeError):
        return ""


def _rule_classes() -> dict[str, str]:
    """The rule-id table of lib/vocab.py, read from its source."""
    tree = ast.parse((_SCRIPTS / "lib" / "vocab.py").read_text(encoding="utf-8"))
    for node in tree.body:
        target = node.target if isinstance(node, ast.AnnAssign) else (node.targets[0] if isinstance(node, ast.Assign) else None)
        if isinstance(target, ast.Name) and target.id == "RULE_IDS":
            return ast.literal_eval(node.value)
    raise AssertionError("lib/vocab.py holds no RULE_IDS")


def _logging_git(folder: Path, log: Path) -> Path:
    """A `git` in `folder` that notes each start in `log`, then runs the real git with the same arguments."""
    folder.mkdir(parents=True)
    stand_in = folder / "git"
    stand_in.write_text(
        "#!/bin/sh\n"
        f"printf '%s\\n' \"$*\" >> {shlex.quote(str(log))}\n"
        f"exec {shlex.quote(_git_helper().git_path())} \"$@\"\n",
        encoding="utf-8",
    )
    stand_in.chmod(0o755)
    return stand_in


# ---------------------------------------------------------------------------
# The armed scalar, not the hook input's working folder
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("case", ["kernel-call-from-another-repository", "git-calls-start-the-recorded-git"])
def test_scalar_not_hook_cwd(case, launch_repository, tmp_path):
    fixture = launch_repository
    start, common = _pin(fixture)
    other = _git_helper().init(tmp_path / "x")
    env = _without_run_values(fixture.env)

    if case == "kernel-call-from-another-repository":
        done = _guard(start, common, f"uv run {shlex.quote(str(_SCRIPTS / 'gate_eval.py'))} --help", other, env)
        assert done.returncode == 2, (done.returncode, done.stdout, done.stderr)
        rules = _RULE_ID.findall(_reason(done))
        classes = _rule_classes()
        assert any(classes.get(rule) == "kernel-form" for rule in rules), (rules, _reason(done))
        return

    recorded_log, path_log = tmp_path / "recorded-git.log", tmp_path / "first-on-path-git.log"
    recorded = _logging_git(tmp_path / "recorded-git", recorded_log)
    first_on_path = _logging_git(tmp_path / "first-on-path-git", path_log)
    # The latest entry that holds a `git` path names the recorded stand-in; a later entry holds none.
    _append_to_current_record(fixture, {"schema": 1, "git": str(recorded)}, {"schema": 1, "start_path": start})
    env = dict(env, PATH=os.pathsep.join([str(first_on_path.parent), env["PATH"]]))

    done = _guard(start, common, "git push", other, env)

    assert done.returncode in (0, 2), (done.returncode, done.stderr)
    assert recorded_log.is_file() and recorded_log.read_text(encoding="utf-8").strip(), (
        "the guard's git calls did not start the git the segment record holds",
        done.stdout,
        done.stderr,
    )
    assert not path_log.exists(), f"the guard started the git PATH holds first: {path_log.read_text(encoding='utf-8')!r}"


# ---------------------------------------------------------------------------
# A recorded git that cannot start, and the guard loaded as a module
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("case", ["a-relative-path", "a-folder", "a-file-that-cannot-run"])
def test_recorded_git_that_cannot_start(case, launch_repository, tmp_path):
    fixture = launch_repository
    start, common = _pin(fixture)
    env = _without_run_values(fixture.env)
    recorded_log, path_log = tmp_path / "recorded-git.log", tmp_path / "first-on-path-git.log"
    first_on_path = _logging_git(tmp_path / "first-on-path-git", path_log)
    if case == "a-relative-path":
        # The relative path leads to a stand-in from the folder the guard starts in.
        _logging_git(fixture.repo / "sample-recorded-git", recorded_log)
        recorded = "sample-recorded-git/git"
    elif case == "a-folder":
        (tmp_path / "sample-folder").mkdir()
        recorded = str(tmp_path / "sample-folder")
    else:
        stand_in = _logging_git(tmp_path / "sample-recorded-git", recorded_log)
        stand_in.chmod(0o644)
        recorded = str(stand_in)
    _append_to_current_record(fixture, {"schema": 1, "git": recorded})
    env = dict(env, PATH=os.pathsep.join([str(first_on_path.parent), env["PATH"]]))

    done = _guard(start, common, "git push", fixture.repo, env)

    assert done.returncode in (0, 2), (done.returncode, done.stderr)
    assert path_log.is_file() and path_log.read_text(encoding="utf-8").strip(), (
        "the guard's git calls did not fall back on the git PATH holds",
        done.stdout,
        done.stderr,
    )
    assert not recorded_log.exists(), "the guard started the recorded git, which cannot start as recorded"


def test_records_unread_without_a_pin_witness(launch_repository, tmp_path):
    fixture = launch_repository
    start, common = _pin(fixture)
    env = _without_run_values(fixture.env)
    command = f"uv run {shlex.quote(str(_SCRIPTS / 'gate_eval.py'))} --help"
    assert _guard(start, common, command, fixture.repo, env).returncode == 2, "the pinned repository refuses the call"
    root = _state_root(fixture)
    # Every witness of the pin taken away, the segment records kept with a start path: the copies in the git
    # folder, everything in the state root but its segments, and each segment record's entries that carry a digest.
    shutil.rmtree(fixture.repo / ".git" / "ucg")
    for entry in root.iterdir():
        if entry.name != "segments":
            shutil.rmtree(entry) if entry.is_dir() else entry.unlink()
    for record in root.glob("segments/*/segment.jsonl"):
        entries = [json.loads(line) for line in record.read_text(encoding="utf-8").splitlines() if line.strip()]
        kept = [entry for entry in entries if "pin_digest" not in entry] + [{"schema": 1, "start_path": start}]
        record.write_text("".join(json.dumps(entry) + "\n" for entry in kept), encoding="utf-8")

    done = _guard(start, common, command, fixture.repo, env)

    assert done.returncode == 0 and not done.stdout.strip(), (done.returncode, done.stdout, done.stderr)


def test_path_git_where_the_record_holds_none(launch_repository, tmp_path):
    fixture = launch_repository
    start, common = _pin(fixture)
    env = _without_run_values(fixture.env)
    path_log = tmp_path / "first-on-path-git.log"
    first_on_path = _logging_git(tmp_path / "first-on-path-git", path_log)
    # A later segment, the current one, whose record holds a start path and no `git` path.
    later = _state_root(fixture) / "segments" / "seg-99991231T235959Z"
    later.mkdir()
    (later / "segment.jsonl").write_text(json.dumps({"schema": 1, "start_path": start}) + "\n", encoding="utf-8")
    env = dict(env, PATH=os.pathsep.join([str(first_on_path.parent), env["PATH"]]))

    done = _guard(start, common, "git push", fixture.repo, env)

    assert done.returncode in (0, 2), (done.returncode, done.stderr)
    assert path_log.is_file() and path_log.read_text(encoding="utf-8").strip(), (done.stdout, done.stderr)


# Loads the guard as a module, the argument after it being the armed scalar, and prints the git its calls start.
_LOAD_AND_RESOLVE = (
    "import importlib.util, sys\n"
    "spec = importlib.util.spec_from_file_location('sample_loaded_guard', sys.argv[2])\n"
    "module = importlib.util.module_from_spec(spec)\n"
    "spec.loader.exec_module(module)\n"
    "print(module.git_path())\n"
)


def test_guard_loaded_as_a_module_reads_no_scalar(launch_repository, tmp_path):
    fixture = launch_repository
    start, common = _pin(fixture)
    env = _without_run_values(fixture.env)
    recorded = _logging_git(tmp_path / "recorded-git", tmp_path / "recorded-git.log")
    _append_to_current_record(fixture, {"schema": 1, "git": str(recorded)})
    first_on_path = _logging_git(tmp_path / "first-on-path-git", tmp_path / "first-on-path-git.log")
    env = dict(env, PATH=os.pathsep.join([str(first_on_path.parent), env["PATH"]]))

    done = subprocess.run(
        [start, "-c", _LOAD_AND_RESOLVE, common, str(_GUARD)],
        cwd=fixture.repo,
        env=env,
        capture_output=True,
        text=True,
        timeout=_TIMEOUT,
    )

    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == str(first_on_path), (done.stdout, "a loaded guard read its first argument as a scalar")


# ---------------------------------------------------------------------------
# The fenced copies equal the library
# ---------------------------------------------------------------------------


def _fenced(text: str, fence: tuple[str, str]) -> list[str] | None:
    """The lines strictly between the first fence begin line and the end line after it, or None."""
    lines = text.split("\n")
    begins = [index for index, line in enumerate(lines) if line.startswith(fence[0])]
    if not begins:
        return None
    ends = [index for index, line in enumerate(lines) if index > begins[0] and line.startswith(fence[1])]
    return lines[begins[0] + 1 : ends[0]] if ends else None


def _bound_names(node: ast.stmt) -> tuple[str, ...] | None:
    """The names a top-level statement binds, or None for one that binds none."""
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return (node.name,)
    if isinstance(node, ast.Assign):
        return tuple(target.id for target in node.targets if isinstance(target, ast.Name)) or None
    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
        return (node.target.id,)
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return tuple(alias.asname or alias.name for alias in node.names)
    return None


def _resolver_problems(where: str, copy: list[str] | None, library: str) -> list[str]:
    """How a hook's fenced copy of the resolver differs from lib/ucg_records.py: a line that is not the library's,
    in its order, or a top-level statement the library writes otherwise or does not hold."""
    if copy is None:
        return [f"{where}: no fenced copy of the resolver"]
    problems = []
    library_lines = library.split("\n")
    at = 0
    for number, line in enumerate(copy, start=1):
        try:
            at = library_lines.index(line, at) + 1
        except ValueError:
            problems.append(f"{where}: line {number} of the copy, {line!r}, is no line of lib/ucg_records.py in its order")
    copy_text = "\n".join(copy)
    try:
        copy_tree = ast.parse(copy_text)
    except SyntaxError as error:
        return [*problems, f"{where}: the copy does not parse ({error})"]
    library_tree = ast.parse(library)
    written = {}
    for node in library_tree.body:
        names = _bound_names(node)
        if names is not None:
            written[names] = ast.get_source_segment(library, node)
    for node in copy_tree.body:
        names = _bound_names(node)
        if names is None:
            continue
        if names not in written:
            problems.append(f"{where}: the copy binds {names}, which lib/ucg_records.py does not bind so")
        elif ast.get_source_segment(copy_text, node) != written[names]:
            problems.append(f"{where}: the copy writes {names} otherwise than lib/ucg_records.py")
    return problems


def _has_pin_problems(where: str, copy: list[str] | None, library: list[str] | None, block: str = "has_pin") -> list[str]:
    """How the guard's fenced copy of `block` (has_pin, or pin_state) differs from the fenced block of
    lib/pin_common.py, line for line."""
    if copy is None or library is None:
        return [f"{where}: no fenced copy of {block}" if copy is None else f"lib/pin_common.py holds no fenced {block} block"]
    problems = [
        f"{where}: line {number} reads {mine!r}, lib/pin_common.py {theirs!r}"
        for number, (mine, theirs) in enumerate(zip(copy, library), start=1)
        if mine != theirs
    ]
    if len(copy) != len(library):
        problems.append(f"{where}: {len(copy)} lines, lib/pin_common.py's block {len(library)}")
    return problems


# The line that gives a run its folders at their place in its own checkout, and one that gives them as recorded.
_FOLDERS_AS_HELD = (
    "            values.update({key: _in_checkout(value, top, here) if key in FOLDER_VALUES else value for key, value in held.items()})",
    "            values.update(held)",
)
# Each seeded case: the hook, the line of its fenced copy it changes and what that line becomes.
_SEEDED_COPIES = {
    "seeded-guard-resolver-copy-with-one-line-changed": (_GUARD, _RESOLVER_FENCE, "_KEY_LENGTH = 16", "_KEY_LENGTH = 15"),
    "seeded-stop-hook-resolver-copy-with-one-line-changed": (_STOP_HOOK, _RESOLVER_FENCE, "_KEY_LENGTH = 16", "_KEY_LENGTH = 15"),
    "seeded-guard-copy-with-the-folders-of-a-run-as-held": (_GUARD, _RESOLVER_FENCE, *_FOLDERS_AS_HELD),
    "seeded-stop-hook-copy-with-the-folders-of-a-run-as-held": (_STOP_HOOK, _RESOLVER_FENCE, *_FOLDERS_AS_HELD),
    "seeded-guard-has-pin-copy-with-one-line-changed": (
        _GUARD,
        _HAS_PIN_FENCE,
        '_HAS_PIN_ANY_SEGMENT = "any"',
        '_HAS_PIN_ANY_SEGMENT = "all"',
    ),
    "seeded-guard-pin-state-copy-with-one-line-changed": (
        _GUARD,
        _PIN_STATE_FENCE,
        "    if pins[0] != pins[1] or pin_held(pins[0], common_dir) is None:",
        "    if pin_held(pins[0], common_dir) is None:",
    ),
}


def _with_line_changed(path: Path, fence: tuple[str, str], old: str, new: str, folder: Path) -> Path:
    """A copy of the hook at `path`, in `folder`, whose fenced copy has its one line `old` written `new`."""
    lines = path.read_text(encoding="utf-8").split("\n")
    begin = next(index for index, line in enumerate(lines) if line.startswith(fence[0]))
    end = next(index for index, line in enumerate(lines) if index > begin and line.startswith(fence[1]))
    hits = [index for index in range(begin + 1, end) if lines[index].split("  #")[0].rstrip() == old]
    assert len(hits) == 1, f"the fenced copy of {path.name} holds {old!r} on {len(hits)} lines, not one"
    lines[hits[0]] = lines[hits[0]].replace(old, new, 1)
    copy = folder / path.name
    copy.write_text("\n".join(lines), encoding="utf-8")
    return copy


def _parity_problems(guard: Path, stop_hook: Path, which: str) -> list[str]:
    library = _RECORDS.read_text(encoding="utf-8")
    if which == "guard-resolver-copy":
        return _resolver_problems(guard.name, _fenced(guard.read_text(encoding="utf-8"), _RESOLVER_FENCE), library)
    if which == "stop-hook-resolver-copy":
        return _resolver_problems(stop_hook.name, _fenced(stop_hook.read_text(encoding="utf-8"), _RESOLVER_FENCE), library)
    if which == "guard-pin-state-copy":
        return _has_pin_problems(
            guard.name,
            _fenced(guard.read_text(encoding="utf-8"), _PIN_STATE_FENCE),
            _fenced(_PIN_COMMON.read_text(encoding="utf-8"), _PIN_STATE_FENCE),
            "pin_state",
        )
    return _has_pin_problems(
        guard.name,
        _fenced(guard.read_text(encoding="utf-8"), _HAS_PIN_FENCE),
        _fenced(_PIN_COMMON.read_text(encoding="utf-8"), _HAS_PIN_FENCE),
    )


@pytest.mark.parametrize(
    "case",
    ["guard-resolver-copy", "stop-hook-resolver-copy", "guard-has-pin-copy", "guard-pin-state-copy", *_SEEDED_COPIES],
)
def test_resolver_and_has_pin_parity(case, tmp_path):
    if case not in _SEEDED_COPIES:
        assert _parity_problems(_GUARD, _STOP_HOOK, case) == []
        return
    hook, fence, old, new = _SEEDED_COPIES[case]
    changed = _with_line_changed(hook, fence, old, new, tmp_path)
    fenced = {_HAS_PIN_FENCE: "guard-has-pin-copy", _PIN_STATE_FENCE: "guard-pin-state-copy"}
    which = fenced.get(fence, "guard-resolver-copy") if hook == _GUARD else "stop-hook-resolver-copy"
    guard, stop_hook = (changed, _STOP_HOOK) if hook == _GUARD else (_GUARD, changed)
    problems = _parity_problems(guard, stop_hook, which)
    assert any(new in problem or "otherwise" in problem for problem in problems), problems


# ---------------------------------------------------------------------------
# Where the guard takes its values
# ---------------------------------------------------------------------------

_STORY = "61-1-sample-story"
_FEATURE = "sample-feature"
_ACCEPTANCE = "tests/acceptance/sample.spec.ts"
_COMMIT = "git commit -m 'Sample change'"
_CLAUDE_MEM_TOOL = "mcp__plugin_claude-mem_mcp-search__search"
# How each deny the checks read starts.
_PROTECTED_DENY = "Protected-branch guard"
_TESTS_RAN_DENY = "Tests-ran guard"
_UNSKIP = "Un-skip proof"
_RECALL_DENY = "Cross-Session Recall guard"
# What the guard says, armed in the kernel form, where the segment record holds no folder it needs.
_HOLDS_NONE = "holds none"
_NO_ASSIGNMENT = "Add no environment assignment to the guard's hook command"
# The default protected branches and Epic branch prefix.
_DEFAULT_PROTECTED = ["main", "master"]
_DEFAULT_PREFIX = "ultracode/epic-"
# 8.0.0's names for the four values, which the seeded copy removes from its environment before it reads them.
_EIGHT_X_NAMES = ("ULTRACODE_PROTECTED_BRANCHES", "ULTRACODE_IMPL_ARTIFACTS", "ULTRACODE_TEST_ARTIFACTS", "ULTRACODE_EPIC_BRANCH_PREFIX")
_DECIDE = "def _decide() -> None:\n"
_REMOVE_EIGHT_X_VALUES = f"    for _sample_name in {_EIGHT_X_NAMES!r}:\n        os.environ.pop(_sample_name, None)\n"
# Appends one entry, given as JSON, to a segment's record through the segment record's writing function.
_WRITE_ENTRY = (
    "import json, sys\n"
    "sys.path.insert(0, sys.argv[1])\n"
    "from lib import launch_steps\n"
    "launch_steps.write_segment_record(sys.argv[2], sys.argv[3], [json.loads(sys.argv[4])])\n"
)


class _Values(NamedTuple):
    """The four values the guard reads: one protected branch, the Epic branch prefix and the two folders."""

    protected: str
    prefix: str
    impl: Path
    tests_root: Path

    def workflow_values(self) -> dict:
        return {
            "protected_branches": [self.protected],
            "epic_branch_prefix": self.prefix,
            "implementation_artifacts": str(self.impl),
            "test_artifacts": str(self.tests_root),
        }

    def environment(self, env: dict) -> dict:
        """`env` with these values where 8.0.0's hook command puts them, and no other value a run injects."""
        return dict(
            _without_run_values(env),
            ULTRACODE_PROTECTED_BRANCHES=self.protected,
            ULTRACODE_EPIC_BRANCH_PREFIX=self.prefix,
            ULTRACODE_IMPL_ARTIFACTS=str(self.impl),
            ULTRACODE_TEST_ARTIFACTS=str(self.tests_root),
        )


def _recorded_values(tmp_path: Path) -> _Values:
    """Values other than the defaults, which a launch records."""
    return _Values("sample-recorded-protected", "sample-recorded/epic-", tmp_path / "sample-recorded-impl", tmp_path / "sample-recorded-tests")


def _environment_values(tmp_path: Path) -> _Values:
    """Other values again, which the guard's environment holds where 8.0.0's hook command puts them."""
    return _Values("sample-environment-protected", "sample-environment/epic-", tmp_path / "sample-environment-impl", tmp_path / "sample-environment-tests")


def _judge(head: list, guard: Path, scalar: str | None, env: dict):
    """The guard at `guard`, started with the words `head` before its path, then the armed scalar `scalar` (none in
    8.0.0's command form), on a call whose hook input names the folder it starts in as its working folder."""

    def judge(command: str, cwd: Path, tool: str = "Bash") -> subprocess.CompletedProcess:
        event = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": {"command": command} if tool == "Bash" else {}, "cwd": str(cwd)}
        argv = [str(word) for word in head] + [str(guard), *([scalar] if scalar is not None else [])]
        return subprocess.run(argv, cwd=cwd, env=env, input=json.dumps(event), capture_output=True, text=True, timeout=_TIMEOUT)

    return judge


def _ready_commit(repo: Path, branch: str, impl: Path, tests_root: Path | None = None) -> None:
    """The checkout `repo` on `branch` with a change staged, and the story current in the folder `impl`, its tests-ran
    marker carrying the baseline the story recorded; with `tests_root`, an acceptance-test file staged that still
    holds `test.skip(`, which the story's acceptance checklist under `tests_root` lists."""
    ucg_git = _git_helper()
    ucg_git.git(repo, "checkout", "-q", "-B", branch)
    (repo / "sample-change.txt").write_text(f"A sample change on {branch}\n", encoding="utf-8")
    ucg_git.git(repo, "add", "--", "sample-change.txt")
    base = ucg_git.git(repo, "rev-parse", "HEAD").strip()
    impl.mkdir(parents=True, exist_ok=True)
    (impl / ".current-story").write_text(f"{_STORY}\n", encoding="utf-8")
    (impl / f".tests-ran-{_STORY}").write_text(f"baseline={base}\n", encoding="utf-8")
    (impl / f".baseline-{_STORY}").write_text(f"{base}\n", encoding="utf-8")
    if tests_root is None:
        return
    acceptance = repo / _ACCEPTANCE
    acceptance.parent.mkdir(parents=True, exist_ok=True)
    acceptance.write_text('test.skip("signs the sample user in", () => {});\n', encoding="utf-8")
    ucg_git.git(repo, "add", "--", _ACCEPTANCE)
    tests_root.mkdir(parents=True, exist_ok=True)
    checklist = f"# Acceptance checklist for {_STORY}\n\n- criterion 1 -> `{_ACCEPTANCE}` (red-phase, must be green)\n"
    (tests_root / f"atdd-checklist-{_STORY}.md").write_text(checklist, encoding="utf-8")


def _decision(done: subprocess.CompletedProcess) -> tuple[str | None, str]:
    try:
        output = json.loads(done.stdout)["hookSpecificOutput"]
        return output["permissionDecision"], output["permissionDecisionReason"]
    except (ValueError, KeyError, TypeError):
        return None, ""


def _said(done: subprocess.CompletedProcess) -> str:
    return f"exit {done.returncode}: {done.stdout[:500]!r} {done.stderr[-400:]!r}"


def _protected_deny(done: subprocess.CompletedProcess) -> str | None:
    """The reason of a deny by the protected-branch rule, or None."""
    decision, reason = _decision(done)
    return reason if done.returncode == 2 and decision == "deny" and reason.startswith(_PROTECTED_DENY) else None


_VALUES = ("protected-branches", "epic-branch-prefix", "implementation-artifacts", "test-artifacts-root")


def _value_problems(value: str, judge, repo: Path, values: _Values, cwd: Path | None = None) -> list[str]:
    """What the guard `judge` does on a commit in the checkout `repo` (the hook input naming `cwd`, else the top of
    the checkout, as its working folder) other than take the value `value` from `values`."""
    where = repo if cwd is None else cwd
    if value in ("protected-branches", "epic-branch-prefix"):
        _ready_commit(repo, values.protected, values.impl)
        done = judge(_COMMIT, where)
        reason = _protected_deny(done)
        if reason is None:
            return [f"{value}: a commit on {values.protected} is not denied by the protected-branch rule: {_said(done)}"]
        if value == "epic-branch-prefix" and f"('{values.prefix}<id>')" not in reason:
            return [f"{value}: the deny names no Epic branch {values.prefix}<id>: {reason!r}"]
        return []
    if value == "implementation-artifacts":
        _ready_commit(repo, _FEATURE, values.impl)
        done = judge(_COMMIT, where)
        if done.returncode != 0 or done.stdout.strip():
            return [f"{value}: a commit whose tests-ran marker lies in {values.impl} is not let through: {_said(done)}"]
        return []
    _ready_commit(repo, _FEATURE, values.impl, values.tests_root)
    done = judge(_COMMIT, where)
    decision, reason = _decision(done)
    if done.returncode != 2 or decision != "deny" or not reason.startswith(_UNSKIP):
        return [f"{value}: a staged skip the checklist under {values.tests_root} lists is not denied: {_said(done)}"]
    return []


def _write_entry(fixture, common: str, segment: str, entry: dict) -> None:
    """Append `entry` to the record of the segment `segment` through the segment record's writing function, in a
    process of its own."""
    done = subprocess.run(
        [sys.executable, "-c", _WRITE_ENTRY, str(_SCRIPTS), common, segment, json.dumps(entry)],
        cwd=fixture.home,
        env=fixture.env,
        capture_output=True,
        text=True,
        timeout=_TIMEOUT,
    )
    assert done.returncode == 0, done.stderr


_KERNEL_FORM_CASES = {f"kernel-form-{value}-from-the-segment-record": value for value in _VALUES}
_SUBFOLDER = "kernel-form-default-folder-recorded-from-a-subfolder-after-a-cd"
_OUTSIDE = "kernel-form-values-of-the-armed-repository-from-a-repository-outside-it"
_SEEDED_WORKING_FOLDER = "seeded-guard-copy-that-reads-the-values-through-the-working-folder"
# The line of the guard that reads the values from the armed repository's record, and what the seeded copy reads in
# its place: the record of the repository whose top is the working folder.
_VALUES_READ = "    return workflow_values(_record_entries(_pinned_common_dir()), _run_checkout())\n"
_VALUES_READ_HERE = '    return workflow_values(_record_entries(os.path.join(os.getcwd(), ".git")), _run_checkout())\n'
_LATER_ENTRY = "kernel-form-later-entry-holding-another-protected-branch"
_EIGHT_X_FORM = "eight-x-form-on-a-pinned-repository-whose-record-holds-other-values"
_NO_WITNESS = "a-repository-with-no-pin-witness"
_SEEDED_REMOVER = "seeded-guard-copy-that-removes-the-eight-x-values-from-its-environment"


def _control_problems(case: str, fixture, tmp_path: Path, guard: Path) -> list[str]:
    """What the guard at `guard` does, in the control `case`, other than take all four values from its environment:
    started in 8.0.0's command form on the fixture a launch pinned with other values, or in the kernel form on the
    fixture with no pin witness."""
    environment = _environment_values(tmp_path)
    env = environment.environment(fixture.env)
    if case == _EIGHT_X_FORM:
        _launch(fixture, _recorded_values(tmp_path).workflow_values())
        judge = _judge([sys.executable], guard, None, env)
    else:
        assert not os.path.lexists(fixture.repo / ".git" / "ucg") and not os.path.lexists(fixture.state_base), "a pin witness"
        judge = _judge([fixture.interpreter, *_KERNEL_FLAGS], guard, os.path.realpath(fixture.repo / ".git"), env)
    return [problem for value in _VALUES for problem in _value_problems(value, judge, fixture.repo, environment)]


def _outside_problems(guard: Path, start: str, common: str, env: dict, recorded, tmp_path: Path) -> list[str]:
    """What the guard at `guard`, armed in the kernel form on the pinned repository `common`, does on a commit in a
    repository of its own outside it, other than take each value from the armed repository's record."""
    ucg_git = _git_helper()
    outside = ucg_git.init(tmp_path / "sample-outside-repository")
    (outside / "README.md").write_text("Sample outside project\n", encoding="utf-8")
    ucg_git.commit(outside, "Sample outside baseline")
    judge = _judge([start, *_KERNEL_FLAGS], guard, common, env)
    return [problem for value in _VALUES for problem in _value_problems(value, judge, outside, recorded)]


@pytest.mark.parametrize(
    "case", [*_KERNEL_FORM_CASES, _SUBFOLDER, _OUTSIDE, _SEEDED_WORKING_FOLDER, _LATER_ENTRY, _EIGHT_X_FORM, _NO_WITNESS, _SEEDED_REMOVER]
)
def test_value_sources_per_form(case, launch_repository, tmp_path):
    fixture = launch_repository
    recorded = _recorded_values(tmp_path)
    env = _environment_values(tmp_path).environment(fixture.env)
    if case in _KERNEL_FORM_CASES:
        start, common = _pin(fixture, recorded.workflow_values())
        judge = _judge([start, *_KERNEL_FLAGS], _GUARD, common, env)
        assert _value_problems(_KERNEL_FORM_CASES[case], judge, fixture.repo, recorded) == []
        return
    if case == _SUBFOLDER:
        output = fixture.repo / "_bmad-output"
        default = _Values("main", _DEFAULT_PREFIX, output / "implementation-artifacts", output / "test-artifacts")
        start, common = _pin(fixture, {**default.workflow_values(), "protected_branches": _DEFAULT_PROTECTED})
        subfolder = fixture.repo / "sample-subfolder"
        subfolder.mkdir()
        judge = _judge([start, *_KERNEL_FLAGS], _GUARD, common, env)
        assert _value_problems("implementation-artifacts", judge, fixture.repo, default, cwd=subfolder) == []
        return
    if case == _OUTSIDE:
        # A repository of its own, with no pin, outside the armed one: the hook input names it as the working folder.
        start, common = _pin(fixture, recorded.workflow_values())
        assert _outside_problems(_GUARD, start, common, env, recorded, tmp_path) == []
        return
    if case == _SEEDED_WORKING_FOLDER:
        start, common = _pin(fixture, recorded.workflow_values())
        source = _GUARD.read_text(encoding="utf-8")
        assert source.count(_VALUES_READ) == 1, "the guard no longer reads its values in one line"
        seeded = tmp_path / "sample-seeded-guard" / _GUARD.name
        seeded.parent.mkdir()
        seeded.write_text(source.replace(_VALUES_READ, _VALUES_READ_HERE), encoding="utf-8")
        # Inside the armed repository the copy takes the recorded values; from a repository outside it, it does not.
        inside = _value_problems("protected-branches", _judge([start, *_KERNEL_FLAGS], seeded, common, env), fixture.repo, recorded)
        assert inside == [], inside
        assert _outside_problems(seeded, start, common, env, recorded, tmp_path), "the check reported nothing"
        return
    if case == _LATER_ENTRY:
        launch = _launch(fixture, recorded.workflow_values())
        start, common = launch["interpreter"]["start_path"], os.path.realpath(fixture.repo / ".git")
        later = recorded._replace(protected="sample-later-protected")
        _write_entry(fixture, common, launch["segment"], {"entry": "workflow-values", "workflow_values": {"protected_branches": [later.protected]}})
        judge = _judge([start, *_KERNEL_FLAGS], _GUARD, common, env)
        assert _value_problems("protected-branches", judge, fixture.repo, later) == []
        # The earlier entry's branch is protected no more: a commit on it is not denied by that rule.
        _ready_commit(fixture.repo, recorded.protected, recorded.impl)
        done = judge(_COMMIT, fixture.repo)
        assert _protected_deny(done) is None, _said(done)
        return
    if not case.startswith("seeded"):
        assert _control_problems(case, fixture, tmp_path, _GUARD) == []
        return
    source = _GUARD.read_text(encoding="utf-8")
    assert source.count(_DECIDE) == 1, "the guard no longer decides in one _decide"
    seeded = tmp_path / "sample-seeded-guard" / _GUARD.name
    seeded.parent.mkdir()
    seeded.write_text(source.replace(_DECIDE, _DECIDE + _REMOVE_EIGHT_X_VALUES), encoding="utf-8")
    # The control with no pin witness first, then the one a launch pins.
    without_witness = _control_problems(_NO_WITNESS, fixture, tmp_path, seeded)
    eight_x_form = _control_problems(_EIGHT_X_FORM, fixture, tmp_path, seeded)
    assert without_witness and eight_x_form, (without_witness, eight_x_form)


def _current_record(fixture) -> Path:
    """The current segment's record of the pinned fixture repository."""
    segments = _state_root(fixture) / "segments"
    return segments / max(name for name in os.listdir(segments) if _SEGMENT_FOLDER.fullmatch(name)) / "segment.jsonl"


def _names_the_record(text: str, record: Path) -> bool:
    return str(record) in text and _HOLDS_NONE in text and _NO_ASSIGNMENT in text


_NO_START_PATH = "a-record-with-no-start-path"
_NO_RECORD = "a-later-segment-folder-with-no-record"
_NO_READABLE = "no-segment-folder-with-a-readable-record"
# Beside the first two of those controls, a copy of the guard seeded with a reading that falls back to 8.0.0's rules
# there, failing open: the lines it changes, and what it writes in their place.
_SEEDED_LACKING = {
    "seeded-guard-copy-that-reads-the-latest-folder-whatever-it-holds": (
        _NO_RECORD,
        "            return record, tuple(log_entries(read_regular(record), lambda entry: None, lambda text: None))\n",
        "            return record, ()\n",
    ),
    "seeded-guard-copy-that-keeps-eight-x-values-with-no-start-path": (
        _NO_START_PATH,
        f"    if _pinned_common_dir() is None:\n        return None\n{_VALUES_READ}",
        f"    if _kernel_start() is None:\n        return None\n{_VALUES_READ}",
    ),
    "seeded-guard-copy-that-lets-kernel-calls-through-with-no-start-path": (
        _NO_START_PATH,
        "    if start is None:\n        _no_start_gate(command)\n        return\n",
        "    if start is None:\n        return\n",
    ),
}
# What the kernel-form rule says where no segment folder holds a readable record with a start path.
_NO_START_SAID = "holds a readable segment record with a start path"


def _lacking_problems(case: str, judge, guard: Path, start: str, segments: Path, fixture, recorded: _Values, environment: _Values) -> list[str]:
    """What the guard at `guard` does, on the pinned fixture repository left as `case` says, other than fail closed:
    take the record's values, never the environment's, refuse a kernel call outside the kernel start form, and,
    where no record holds a start path, refuse every kernel call but preflight in the kernel start form on the start
    path its own hook command names, naming the segments folder and that call."""
    repo = fixture.repo
    problems = []
    if case == _NO_READABLE:
        # No record to read values from: none is the environment's.
        for value in _VALUES:
            if not _value_problems(value, judge, repo, environment):
                problems.append(f"{value}: the guard took the environment's value")
    else:
        problems += [problem for value in _VALUES for problem in _value_problems(value, judge, repo, recorded)]
    scripts = guard.parent.parent
    done = judge(f"python3 {shlex.quote(str(scripts / 'gate_eval.py'))} --help", repo)
    reason = _decision(done)[1]
    if done.returncode != 2 or not reason.startswith("UltraCode-Goal guard, rule G-kernel-form-02"):
        problems.append(f"a kernel call outside the kernel start form is not refused by the kernel-form rule: {_said(done)}")
    if case == _NO_RECORD:
        return problems
    said = " ".join(reason.split())
    preflight = f"{shlex.quote(start)} -I -S -B {shlex.quote(str(scripts / 'preflight_check.py'))}"
    if _NO_START_SAID not in said or str(segments) not in said or f"`{preflight}`" not in said:
        problems.append(f"the refusal names neither the segments folder nor the preflight call: {said!r}")
    done = judge(f"{shlex.quote(start)} -I -S -B {shlex.quote(str(scripts / 'gate_eval.py'))} --help", repo)
    if done.returncode != 2 or _NO_START_SAID not in " ".join(_decision(done)[1].split()):
        problems.append(f"a kernel call in the kernel start form is not refused with no start path recorded: {_said(done)}")
    done = judge(f"{preflight} --help", repo)
    if done.returncode != 0 or done.stdout.strip():
        problems.append(f"preflight in the kernel start form on the guard's own start path is not let through: {_said(done)}")
    return problems


@pytest.mark.parametrize(
    "case",
    [
        "a-launch-with-no-workflow-values",
        "a-record-with-no-test-artifacts-root",
        "values-of-another-shape",
        _NO_START_PATH,
        _NO_RECORD,
        _NO_READABLE,
        *_SEEDED_LACKING,
    ],
)
def test_values_the_record_lacks(case, launch_repository, tmp_path):
    fixture = launch_repository
    recorded, environment = _recorded_values(tmp_path), _environment_values(tmp_path)
    env = environment.environment(fixture.env)
    repo = fixture.repo
    guard = _GUARD
    if case in _SEEDED_LACKING:
        case, line, seeded_line = _SEEDED_LACKING[case]
        source = _GUARD.read_text(encoding="utf-8")
        assert source.count(line) == 1, f"the guard no longer holds {line!r} once"
        guard = tmp_path / "sample-seeded-guard" / _GUARD.name
        guard.parent.mkdir()
        guard.write_text(source.replace(line, seeded_line), encoding="utf-8")
    if case in (_NO_START_PATH, _NO_RECORD, _NO_READABLE):
        start, common = _pin(fixture, recorded.workflow_values())
        record = _current_record(fixture)
        entries = [json.loads(line) for line in record.read_text(encoding="utf-8").splitlines() if line.strip()]
        assert any("start_path" in entry for entry in entries) and any("workflow_values" in entry for entry in entries)
        if case == _NO_START_PATH:
            # The record keeps the values the launch recorded, and holds no start path.
            kept = [{key: value for key, value in entry.items() if key != "start_path"} for entry in entries]
            record.write_text("".join(json.dumps(entry) + "\n" for entry in kept), encoding="utf-8")
        elif case == _NO_RECORD:
            # A later segment folder, as a session can make one under the state root, which holds no record.
            (record.parent.parent / "seg-99991231T235959Z").mkdir()
        else:
            # The one record moved aside, a folder in its place: no segment folder holds a readable record.
            record.rename(record.with_name("sample-moved-aside.jsonl"))
            record.mkdir()
        judge = _judge([start, *_KERNEL_FLAGS], guard, common, env)
        problems = _lacking_problems(case, judge, guard, start, record.parent.parent, fixture, recorded, environment)
        # The guard fails closed; each seeded copy, which falls back to 8.0.0's rules, is reported.
        assert bool(problems) is (guard != _GUARD), problems
        return
    if case == "a-launch-with-no-workflow-values":
        start, common = _pin(fixture)
        judge = _judge([start, *_KERNEL_FLAGS], _GUARD, common, env)
        # The protected branches and the prefix take their defaults, never the environment's.
        _ready_commit(repo, "main", environment.impl)
        done = judge(_COMMIT, repo)
        reason = _protected_deny(done)
        assert reason is not None and f"('{_DEFAULT_PREFIX}<id>')" in reason, _said(done)
        _ready_commit(repo, environment.protected, environment.impl)
        done = judge(_COMMIT, repo)
        # No folder holds the story's marker: the environment's, which does, is not read.
        assert _decision(done)[1].startswith(_TESTS_RAN_DENY), _said(done)
        done = judge("", repo, tool=_CLAUDE_MEM_TOOL)
        decision, reason = _decision(done)
        assert done.returncode == 2 and decision == "deny" and reason.startswith(_RECALL_DENY), _said(done)
        assert _names_the_record(reason, _current_record(fixture)), reason
        return
    if case == "a-record-with-no-test-artifacts-root":
        start, common = _pin(fixture, {"implementation_artifacts": str(recorded.impl)})
        judge = _judge([start, *_KERNEL_FLAGS], _GUARD, common, env)
        # The environment's test-artifacts root holds a checklist that lists a staged skip: it is not read.
        _ready_commit(repo, _FEATURE, recorded.impl, environment.tests_root)
        done = judge(_COMMIT, repo)
        assert done.returncode == 0 and not done.stdout.strip(), _said(done)
        assert _UNSKIP in done.stderr and _names_the_record(" ".join(done.stderr.split()), _current_record(fixture)), done.stderr
        return
    # Values of another shape read as none: a protected branch that is no list, a prefix that is no text, a folder
    # that is no text and one that is no absolute path.
    launch = _launch(fixture, {"protected_branches": recorded.protected, "epic_branch_prefix": 5, "implementation_artifacts": 5, "test_artifacts": 5})
    start, common, segment = launch["interpreter"]["start_path"], os.path.realpath(repo / ".git"), launch["segment"]
    judge = _judge([start, *_KERNEL_FLAGS], _GUARD, common, env)
    _write_entry(fixture, common, segment, {"entry": "sample-entry", "workflow_values": "sample-no-object"})
    read = judge("", repo, tool="Read")
    assert read.returncode == 0 and not read.stdout.strip(), _said(read)
    _ready_commit(repo, "main", recorded.impl)
    done = judge(_COMMIT, repo)
    reason = _protected_deny(done)
    assert reason is not None and f"('{_DEFAULT_PREFIX}<id>')" in reason, _said(done)
    _ready_commit(repo, recorded.protected, recorded.impl)
    assert _protected_deny(judge(_COMMIT, repo)) is None
    relative = Path("sample-relative") / "implementation-artifacts"
    _write_entry(fixture, common, segment, {"entry": "workflow-values", "workflow_values": {"implementation_artifacts": str(relative)}})
    _ready_commit(repo, _FEATURE, repo / relative)
    done = judge(_COMMIT, repo)
    assert _decision(done)[1].startswith(_TESTS_RAN_DENY), _said(done)
    # In a list, an entry that is no text or holds only blanks names no branch, and the rest are read stripped.
    _write_entry(fixture, common, segment, {"entry": "workflow-values", "workflow_values": {"protected_branches": [5, " ", f" {recorded.protected} "]}})
    _ready_commit(repo, recorded.protected, recorded.impl)
    assert _protected_deny(judge(_COMMIT, repo)) is not None
    # A list that names no branch takes the default.
    _write_entry(fixture, common, segment, {"entry": "workflow-values", "workflow_values": {"protected_branches": [" "]}})
    _ready_commit(repo, "main", recorded.impl)
    assert _protected_deny(judge(_COMMIT, repo)) is not None
