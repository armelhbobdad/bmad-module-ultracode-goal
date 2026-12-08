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
  guard's fenced copy of `has_pin` holds lib/pin_common.py's fenced block line
  for line; one case per copy, and the cases whose ids start with `seeded`
  read a copy of a hook, written to a temporary folder, whose fenced copy
  differs from the library in one line, which the check reports.

Every launch runs on the shared launch fixture, `launch_repository` in
`conftest.py`; the kernel's modules are never loaded in this process. Every
name, key and value is invented.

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


def _git_helper():
    if str(_SCRIPTS / "tests") not in sys.path:
        sys.path.insert(0, str(_SCRIPTS / "tests"))
    import ucg_git

    return ucg_git


def _without_run_values(env: dict) -> dict:
    """`env` without the values a run injects into the hooks, so each hook reads its defaults."""
    return {name: value for name, value in env.items() if not name.startswith("ULTRACODE_") or name == "ULTRACODE_STATE_ROOT"}


def _pin(fixture) -> tuple[str, str]:
    """Launch on the fixture repository: the start path the launch recorded and the repository's common dir."""
    done = fixture.run()
    assert done.returncode == 0, done.stderr
    launch = json.loads(done.stdout)["launch"]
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


def _has_pin_problems(where: str, copy: list[str] | None, library: list[str] | None) -> list[str]:
    """How the guard's fenced copy of `has_pin` differs from the fenced block of lib/pin_common.py, line for line."""
    if copy is None or library is None:
        return [f"{where}: no fenced copy of has_pin" if copy is None else "lib/pin_common.py holds no fenced block"]
    problems = [
        f"{where}: line {number} reads {mine!r}, lib/pin_common.py {theirs!r}"
        for number, (mine, theirs) in enumerate(zip(copy, library), start=1)
        if mine != theirs
    ]
    if len(copy) != len(library):
        problems.append(f"{where}: {len(copy)} lines, lib/pin_common.py's block {len(library)}")
    return problems


# Each seeded case: the hook, the line of its fenced copy it changes and what that line becomes.
_SEEDED_COPIES = {
    "seeded-guard-resolver-copy-with-one-line-changed": (_GUARD, _RESOLVER_FENCE, "_KEY_LENGTH = 16", "_KEY_LENGTH = 15"),
    "seeded-stop-hook-resolver-copy-with-one-line-changed": (_STOP_HOOK, _RESOLVER_FENCE, "_KEY_LENGTH = 16", "_KEY_LENGTH = 15"),
    "seeded-guard-has-pin-copy-with-one-line-changed": (
        _GUARD,
        _HAS_PIN_FENCE,
        '_HAS_PIN_ANY_SEGMENT = "any"',
        '_HAS_PIN_ANY_SEGMENT = "all"',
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
    return _has_pin_problems(
        guard.name,
        _fenced(guard.read_text(encoding="utf-8"), _HAS_PIN_FENCE),
        _fenced(_PIN_COMMON.read_text(encoding="utf-8"), _HAS_PIN_FENCE),
    )


@pytest.mark.parametrize(
    "case",
    ["guard-resolver-copy", "stop-hook-resolver-copy", "guard-has-pin-copy", *_SEEDED_COPIES],
)
def test_resolver_and_has_pin_parity(case, tmp_path):
    if case not in _SEEDED_COPIES:
        assert _parity_problems(_GUARD, _STOP_HOOK, case) == []
        return
    hook, fence, old, new = _SEEDED_COPIES[case]
    changed = _with_line_changed(hook, fence, old, new, tmp_path)
    which = ("guard-has-pin-copy" if fence == _HAS_PIN_FENCE else "guard-resolver-copy") if hook == _GUARD else "stop-hook-resolver-copy"
    guard, stop_hook = (changed, _STOP_HOOK) if hook == _GUARD else (_GUARD, changed)
    problems = _parity_problems(guard, stop_hook, which)
    assert any(new in problem or "otherwise" in problem for problem in problems), problems
