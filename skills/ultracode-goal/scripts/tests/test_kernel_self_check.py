#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the start-time checks of the kernel scripts and of both hooks.

On a repository a segment launch pinned, the repository of the working
folder, a top-level kernel script runs only in the kernel start form: isolated
with no site (`-I -S -B`) on the recorded interpreter, the one the start path
of the current segment's record leads to. Every top-level kernel script also
refuses on a Python outside the tested range, with no exception.

- `test_wrong_start_refused`: each top-level kernel script but `rearm.py`, as
  `lib/vocab.py` lists them, started on a pinned repository by plain `uv run`,
  by another interpreter, without `-I` or without `-S` (from the top of the
  checkout, from a subfolder and from a linked worktree), exits with its
  lane's status, 1 for an authority script and 0 for a reporter, prints
  nothing on stdout and names the failed comparison on stderr.
- `test_self_check_twin`: a copy of the scripts whose one script has its
  self-check taken out runs under a plain start, and the check above fails
  for it, where it holds for the copy as it was.
- `test_refusal_names_command`: the refusal prints the accepted command, the
  recorded start path as `shlex.quote` writes it, then `-I -S -B` and the
  script, with a plain start path and with one that holds a space; that
  command, run through a shell, starts the script.
- `test_version_outside_range_refused`: each kernel script started on a
  Python seeded below and above the range refuses with its lane's status,
  nothing on stdout and the version on stderr; the first launch on a fixture
  repository writes nothing. `rearm.py` is held in the table by name, once,
  and its case also reads the Python inside the range it names.
- `test_version_check_twin`: a copy of the scripts whose one script has its
  version check taken out runs on an out-of-range Python, and the check above
  fails for it.
- `test_version_refusal_names_range`: the version refusal names the range
  each script's header declares and a Python inside it, with the command
  that installs it.
- `test_version_refused_on_a_real_interpreter_below_the_range`: each
  top-level kernel script started in the kernel start form on a real
  interpreter below the range, the one `uv python find` answers for `<3.11`
  and for `<3.10`, refuses with its lane's exit status, the version
  refusal on stderr, nothing on stdout and no traceback; a parameter is
  skipped where uv finds no such interpreter.
- `test_start_time_modules_evaluate_no_annotation`: `lib/native_windows.py`
  and `lib/start_check.py`, which every kernel script loads before its
  version check, evaluate no annotation at import, so an interpreter below
  the range that cannot evaluate one still reaches the refusal. Its seeded
  case, `lib/start_check.py` without its `from __future__ import
  annotations`, is reported.
- `test_hooks_refuse_below_the_range`: each hook started on a Python below
  the range, seeded through the launcher and, where `uv python find` answers
  for `<3.11` and for `<3.10`, a real one in the kernel start form, refuses
  cleanly, with no traceback: the guard denies the call, exit 2, naming the
  version, the range and `rearm.py`; the Stop hook exits 0 with nothing on
  stdout and nothing booked, one line on stderr naming the version and the
  range. Its seeded cases, copies of the hooks whose version check is turned
  off, are reported.
- `test_hook_range_copies_parity`: both hooks hold `lib/start_check.py`'s
  tested range between their fence lines line for line, a range their
  headers declare. Its seeded cases, a hook copy or the library changed alone
  and a hook with no fenced copy, are reported.
- `test_hooks_check_the_version_before_any_annotation`: in each hook, no
  statement before the version check evaluates an annotation or imports
  anything but `json` and `sys`, so a Python that cannot evaluate one reaches
  the check. Its seeded case, an annotated name set above the check, is
  reported.
- `test_hooks_wrong_start`: on a pinned repository the guard, started in the
  kernel form by another interpreter or without `-I` or `-S`, exits 2, and
  the Stop hook started that way exits 0 and books nothing, each with the
  failed comparison on stderr.
- `test_hooks_self_check_twin`: copies of both hooks with the self-check
  taken out, started by another interpreter, run, and the check above fails
  for each.
- `test_self_check_past_a_folder_with_no_readable_record`: past a later
  segment folder that holds no record, as a session can make one under the
  state root, or one whose record is a folder, the current segment is still
  the latest folder that holds a readable record: `gate_eval.py` and both
  hooks started by another interpreter refuse as above.
- `test_guard_refusal_names_rearm`: the guard's refusal names
  `uv run --no-config <skill-root>/scripts/rearm.py`, typed in a terminal,
  the skill root as `shlex.quote` writes it, plain and with a space.
- `test_version_refusal_names_its_script`: the version refusal names the
  script started, never a kernel script it imports.
- `test_self_check_where_it_skips`: on a repository with no pin witness (a
  record naming a start path, which no launch wrote), on a pinned one whose
  records hold no start path, and on one whose segments folder holds only
  folders of other names, a kernel script started without `-I` or `-S` runs,
  and so do the hooks started by another interpreter. The Stop hook then books
  no turn, since no segment record reads, and names that record, not its start;
  it tells a repository with no pin witness by the same record alone, so it is
  left out of the first.
- `test_self_check_reads_the_recorded_start`: the comparison is with the
  latest entry that holds a start path, in the current segment's record, by
  real path: a start on the interpreter a later entry names, a start by the
  real path of the start path, a folder of another name in the segments
  folder and a line that is no object in the record each leave a start in
  the kernel form running, for the script and both hooks. The Stop hook books no
  turn on the last, whose record does not read.
- `test_stop_hook_where_the_state_root_cannot_be_placed`: the Stop hook in the
  kernel form, on a repository with no pin copy 1 and a relative
  ULTRACODE_STATE_ROOT, lets the stop go ahead, books no turn and says why.
- `test_no_pin_first_launch_form_runs`: on a repository with no pin witness,
  each top-level kernel script, as `lib/vocab.py` lists them, started with
  `uv run` from the top of the checkout, passes its start-time self-check: its
  own code runs (given `--help`, it prints its usage), and `rearm.py`, given
  nothing, then refuses for want of a pin witness; one case per script. Its
  case whose id starts with `seeded` reads a copy of the scripts whose
  `gate_eval.py` has a self-check with no exception for a repository with no
  pin witness, and the check reports it.

The guard armed in the kernel form takes its run values from the segment
record, so it is given none through its environment here. The Stop hook armed
so takes its folder from that record too and books a turn in a run's session
alone, so each case that starts it where a segment record reads names its
folder there and has an open run of its session on record; the folder in its
environment is what it reads where no segment record reads. Another interpreter is a copy of the one the tests
run on, in a folder of its own: the same version, so only the comparison of
the real paths fails. A version is seeded through a launcher that sets
`sys.version_info` before it runs the script. Every launch runs on the shared
launch fixture, `launch_repository` in `conftest.py`; the kernel's modules are
never loaded in this process. Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import ast
import hashlib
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
_GUARD = "guard_pretooluse.py"
_STOP_HOOK = "budget_stop.py"
# The reporters, which exit 0 on a refusal; every other top-level kernel script is an authority script.
_REPORTERS = frozenset({"boundary_summary.py", "status_render.py", "metrics_row.py", "cost_detectors.py"})
# The one kernel script the wrong-start table leaves out.
_LEFT_OUT = "rearm.py"
_STORY = "61-1-sample-story"
_TIMEOUT = 180
# What the self-check's refusal names for each comparison that fails.
_NOT_ISOLATED = "sys.flags.isolated is 0"
_WITH_SITE = "sys.flags.no_site is 0"
_START_FORM = "kernel start form"
_OUT_OF_RANGE = "outside the tested range"
# The header line that declares a script's range.
_HEADER_RANGE = re.compile(r'^# requires-python = "(>=(\d+)\.(\d+),<(\d+)\.(\d+))"$', re.MULTILINE)
# Starts the script it is given on a Python whose version it seeds first.
_VERSION_LAUNCHER = """\
import collections
import runpy
import sys

major, minor, script = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
info = collections.namedtuple("version_info", "major minor micro releaselevel serial")
sys.version_info = info(major, minor, 0, "final", 0)
sys.argv = [script, *sys.argv[4:]]
runpy.run_path(script, run_name="__main__")
"""


def _kernel_scripts() -> tuple[str, ...]:
    """The top-level kernel scripts as `lib/vocab.py` lists them, read from its source."""
    tree = ast.parse((_SCRIPTS / "lib" / "vocab.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "KERNEL_SCRIPTS" for target in node.targets):
            return tuple(ast.literal_eval(node.value))
    raise AssertionError("lib/vocab.py lists no KERNEL_SCRIPTS")


_KERNEL_SCRIPTS = _kernel_scripts()
_WRONG_START_SCRIPTS = [name for name in _KERNEL_SCRIPTS if name != _LEFT_OUT]


def _lane(name: str) -> int:
    return 0 if name in _REPORTERS else 1


def _without_run_values(env: dict) -> dict:
    """`env` without the values a run injects into the hooks, so each hook reads its defaults."""
    return {name: value for name, value in env.items() if not name.startswith("ULTRACODE_") or name == "ULTRACODE_STATE_ROOT"}


def _git_helper():
    if str(_SCRIPTS / "tests") not in sys.path:
        sys.path.insert(0, str(_SCRIPTS / "tests"))
    import ucg_git

    return ucg_git


def _start(argv: list[str], cwd: Path, env: dict, event: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(part) for part in argv],
        cwd=cwd,
        env=env,
        input=json.dumps(event) if event is not None else "",
        capture_output=True,
        text=True,
        timeout=_TIMEOUT,
    )


def _copy_of_scripts(root: Path) -> Path:
    """A copy of the scripts folder under `root`, a skill root, its tests and caches left out; the copy's folder."""
    copy = root / "scripts"
    shutil.copytree(_SCRIPTS, copy, ignore=shutil.ignore_patterns("__pycache__", "tests"))
    return copy


def _take_out(path: Path, call: str) -> None:
    """Take the line that is `call` alone out of the file at `path`."""
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    kept = [line for line in lines if line.strip() != call]
    assert len(lines) - len(kept) == 1, f"{path.name} holds {call!r} on {len(lines) - len(kept)} lines, not one"
    path.write_text("".join(kept), encoding="utf-8")


@pytest.fixture(scope="session")
def other_interpreter(tmp_path_factory) -> Path:
    """Another interpreter: a copy of the base interpreter the tests run on, in a folder of its own, beside a link to
    its standard library; the same version, at another real path."""
    base = Path(os.path.realpath(getattr(sys, "_base_executable", sys.executable)))
    folder = tmp_path_factory.mktemp("other-python")
    (folder / "bin").mkdir()
    copy = folder / "bin" / base.name
    try:
        os.link(base, copy)
    except OSError:
        shutil.copy2(base, copy)
    os.symlink(base.parent.parent / "lib", folder / "lib")
    ran = subprocess.run([str(copy), "-I", "-S", "-B", "-c", "import os, sys; print(sys.version_info[:2])"], capture_output=True, text=True, timeout=_TIMEOUT)
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.strip() == str(sys.version_info[:2]), ran.stdout
    assert os.path.realpath(copy) != str(base)
    return copy


def _pin(fixture) -> tuple[str, str]:
    """Launch on the fixture repository: the start path the launch recorded and the repository's common dir."""
    done = fixture.run()
    assert done.returncode == 0, done.stderr
    launch = json.loads(done.stdout)["launch"]
    return launch["interpreter"]["start_path"], os.path.realpath(fixture.repo / ".git")


# ---------------------------------------------------------------------------
# A kernel script started any other way on a pinned repository
# ---------------------------------------------------------------------------


def _wrong_starts(fixture, start: str, other: Path, places: dict) -> list[tuple[str, list, Path, list[str]]]:
    """Each wrong start: its name, the words before the script, the working folder and what stderr must name."""
    another = [os.path.realpath(other), start]
    return [
        ("plain-uv-run", [fixture.bin / "uv", "run"], fixture.repo, [_NOT_ISOLATED, _WITH_SITE]),
        ("another-interpreter", [other, "-I", "-S", "-B"], fixture.repo, another),
        ("without-dash-I", [start, "-S", "-B"], fixture.repo, [_NOT_ISOLATED]),
        ("without-dash-S", [start, "-I", "-B"], fixture.repo, [_WITH_SITE]),
        ("without-dash-I-from-a-subfolder", [start, "-S", "-B"], places["subfolder"], [_NOT_ISOLATED]),
        ("another-interpreter-from-a-linked-worktree", [other, "-I", "-S", "-B"], places["worktree"], another),
    ]


def _places(fixture, tmp_path: Path) -> dict:
    """A subfolder of the pinned checkout and a linked worktree of its repository."""
    subfolder = fixture.repo / "sample-subfolder"
    subfolder.mkdir()
    worktree = tmp_path / "sample-linked-worktree"
    _git_helper().git(fixture.repo, "worktree", "add", "-q", "-b", "sample-linked-branch", str(worktree))
    return {"subfolder": subfolder, "worktree": worktree}


def _wrong_start_problems(fixture, scripts: Path, name: str, start: str, other: Path, places: dict) -> list[str]:
    """Each wrong start of the script `name` in `scripts` that does not refuse as its lane says."""
    lane, problems = _lane(name), []
    for form, head, cwd, words in _wrong_starts(fixture, start, other, places):
        done = _start([*head, scripts / name, "--help"], cwd, fixture.env)
        if done.returncode != lane:
            problems.append(f"{name} {form}: exit {done.returncode}, not {lane}")
        if done.stdout:
            problems.append(f"{name} {form}: printed on stdout {done.stdout[:200]!r}")
        missing = [word for word in [_START_FORM, *words] if word not in done.stderr]
        if missing:
            problems.append(f"{name} {form}: stderr names none of {missing}: {done.stderr[-600:]!r}")
    return problems


@pytest.mark.parametrize("name", _WRONG_START_SCRIPTS)
def test_wrong_start_refused(name, launch_repository, other_interpreter, tmp_path):
    fixture = launch_repository
    start, _common = _pin(fixture)
    places = _places(fixture, tmp_path)

    assert _wrong_start_problems(fixture, _SCRIPTS, name, start, other_interpreter, places) == []


@pytest.mark.parametrize("name", ["gate_eval.py"])
def test_self_check_twin(name, launch_repository, other_interpreter, tmp_path):
    fixture = launch_repository
    start, _common = _pin(fixture)
    places = _places(fixture, tmp_path)
    scripts = _copy_of_scripts(tmp_path / "sample-skill-root")
    assert _wrong_start_problems(fixture, scripts, name, start, other_interpreter, places) == []

    _take_out(scripts / name, f"start_check.self_check({_lane(name)}, __file__)")

    problems = _wrong_start_problems(fixture, scripts, name, start, other_interpreter, places)
    # Past the self-check the script's own code runs: given --help, it prints its usage.
    assert any(problem.startswith(f"{name} plain-uv-run: printed on stdout") for problem in problems), problems


def _python_folder(fixture, folder: str) -> dict:
    """The fixture's environment with PATH's interpreter folder named `folder`, holding the same interpreter."""
    python = fixture.home.parent / folder
    python.mkdir()
    os.symlink(fixture.interpreter, python / fixture.minor)
    return dict(fixture.env, PATH=os.pathsep.join([str(fixture.bin), str(python)]))


@pytest.mark.parametrize("folder", ["plain-start-path", "start-path-with-a-space"])
def test_refusal_names_command(folder, launch_repository):
    fixture = launch_repository
    env = _python_folder(fixture, "sample-python" if folder == "plain-start-path" else "sample python folder")
    done = fixture.run(env=env)
    assert done.returncode == 0, done.stderr
    start = json.loads(done.stdout)["launch"]["interpreter"]["start_path"]
    assert (" " in start) == (folder == "start-path-with-a-space"), start

    for name in _WRONG_START_SCRIPTS:
        script = _SCRIPTS / name
        refused = _start([start, "-S", "-B", script, "--help"], fixture.repo, env)
        accepted = f"{shlex.quote(start)} -I -S -B {shlex.quote(str(script))}"
        assert refused.returncode == _lane(name) and _START_FORM in refused.stderr, (name, refused.stderr)
        assert accepted in refused.stderr, (name, refused.stderr)
        # The command it names is one the self-check accepts.
        ran = subprocess.run(["/bin/sh", "-c", f"{accepted} --help"], cwd=fixture.repo, env=env, capture_output=True, text=True, timeout=_TIMEOUT)
        assert _START_FORM not in ran.stderr, (name, ran.stderr)


# ---------------------------------------------------------------------------
# A Python outside the tested range
# ---------------------------------------------------------------------------


def _header_range(script: Path) -> tuple[str, tuple[int, int], tuple[int, int]]:
    """The range the script's header declares, its lowest minor and its first minor not tested."""
    match = _HEADER_RANGE.search(script.read_text(encoding="utf-8"))
    assert match, f"{script.name} declares no range in its header"
    return match[1], (int(match[2]), int(match[3])), (int(match[4]), int(match[5]))


def _out_of_range(script: Path, where: str) -> tuple[int, int]:
    """A version just below or just above the range the script's header declares."""
    _range, lowest, untested = _header_range(script)
    return (lowest[0], lowest[1] - 1) if where == "below-the-range" else untested


def _seeded_start(script: Path, version: tuple[int, int], cwd: Path, env: dict, *args: str) -> subprocess.CompletedProcess:
    return _start([sys.executable, "-c", _VERSION_LAUNCHER, version[0], version[1], script, *args], cwd, env)


def _version_problems(script: Path, version: tuple[int, int], cwd: Path, env: dict, *args: str) -> list[str]:
    """What the script, started on `version`, does other than refuse as its lane says."""
    name, lane = script.name, _lane(script.name)
    done = _seeded_start(script, version, cwd, env, *(args or ("--help",)))
    problems = []
    if done.returncode != lane:
        problems.append(f"{name}: exit {done.returncode}, not {lane}")
    if done.stdout:
        problems.append(f"{name}: printed on stdout {done.stdout[:200]!r}")
    shown = "%d.%d.0" % version
    if _OUT_OF_RANGE not in done.stderr or shown not in done.stderr:
        problems.append(f"{name}: stderr does not name {shown} {_OUT_OF_RANGE}: {done.stderr[-600:]!r}")
    return problems


def _plain_folder(tmp_path: Path) -> tuple[Path, dict]:
    """A working folder in no repository, and an environment whose state root lies below it."""
    folder = tmp_path / "sample-plain-folder"
    folder.mkdir()
    return folder, _git_helper().kernel_env(tmp_path / "sample-home")


# Each script the vocabulary lists, below and above the range, and `rearm.py` by name, once, whatever the list holds.
_VERSION_CASES = [
    *(f"{name}-{where}" for name in _KERNEL_SCRIPTS if name != _LEFT_OUT for where in ("below-the-range", "above-the-range")),
    _LEFT_OUT,
]


@pytest.mark.parametrize("case", _VERSION_CASES)
def test_version_outside_range_refused(case, tmp_path, request):
    if case == _LEFT_OUT:
        # Below and above the range it refuses with exit 1, and names a Python inside the range and the command that
        # installs it.
        script = _SCRIPTS / _LEFT_OUT
        folder, env = _plain_folder(tmp_path)
        _declared, _lowest, untested = _header_range(script)
        inside = f"{untested[0]}.{untested[1] - 1}"
        for where in ("below-the-range", "above-the-range"):
            version = _out_of_range(script, where)
            assert _version_problems(script, version, folder, env) == []
            said = _seeded_start(script, version, folder, env, "--help").stderr
            assert f"Python {inside}" in said and f"`uv python install {inside}`" in said, said
        return
    name, where = next((name, case[len(name) + 1 :]) for name in _KERNEL_SCRIPTS if case.startswith(f"{name}-"))
    script = _SCRIPTS / name
    version = _out_of_range(script, where)
    if name != "preflight_check.py":
        folder, env = _plain_folder(tmp_path)
        assert _version_problems(script, version, folder, env) == []
        return
    # The first launch: preflight on a repository with no pin witness, which it would pin, writes nothing.
    fixture = request.getfixturevalue("launch_repository")
    args = (
        "--project-root",
        str(fixture.repo),
        "--epic",
        "61",
        "--tea-config",
        "{project-root}/_bmad/tea/config.yaml",
        "--impl-artifacts",
        "{project-root}/_bmad-output/implementation-artifacts",
    )
    assert _version_problems(script, version, fixture.home, fixture.env, *args) == []
    assert not os.path.lexists(fixture.state_base)
    assert not os.path.lexists(fixture.repo / ".git" / "ucg")
    assert not os.path.lexists(fixture.repo / ".claude" / "settings.local.json")


@pytest.mark.parametrize("name", ["red_ids.py"])
def test_version_check_twin(name, tmp_path):
    scripts = _copy_of_scripts(tmp_path / "sample-skill-root")
    folder, env = _plain_folder(tmp_path)
    version = _out_of_range(scripts / name, "above-the-range")
    assert _version_problems(scripts / name, version, folder, env) == []

    _take_out(scripts / name, f"start_check.version({_lane(name)}, __file__)")

    problems = _version_problems(scripts / name, version, folder, env)
    # Past the version check the script's own code runs: given --help, it prints its usage.
    assert any(problem.startswith(f"{name}: printed on stdout") for problem in problems), problems


@pytest.mark.parametrize("where", ["below-the-range", "above-the-range"])
def test_version_refusal_names_range(where, tmp_path):
    folder, env = _plain_folder(tmp_path)
    for name in _KERNEL_SCRIPTS:
        script = _SCRIPTS / name
        declared, _lowest, untested = _header_range(script)
        inside = f"{untested[0]}.{untested[1] - 1}"
        done = _seeded_start(script, _out_of_range(script, where), folder, env, "--help")
        assert done.returncode == _lane(name) and not done.stdout, (name, done.stdout[:200])
        assert declared in done.stderr, (name, done.stderr)
        assert f"Python {inside}" in done.stderr, (name, done.stderr)
        assert f"`uv python install {inside}`" in done.stderr, (name, done.stderr)


def _below_the_range(spec: str) -> str | None:
    """The interpreter `uv python find` answers for `spec`, a range below the tested one; None where uv finds none,
    or where there is no uv."""
    uv = shutil.which("uv")
    if uv is None:
        return None
    found = subprocess.run(
        [uv, "python", "find", "--no-config", "--no-project", spec], capture_output=True, text=True, timeout=_TIMEOUT
    )
    return found.stdout.strip() if found.returncode == 0 and found.stdout.strip() else None


@pytest.mark.parametrize("spec", ["<3.11", "<3.10"])
def test_version_refused_on_a_real_interpreter_below_the_range(spec, tmp_path):
    interpreter = _below_the_range(spec)
    if interpreter is None:
        pytest.skip(f"uv finds no interpreter for {spec} on this host")
    folder, env = _plain_folder(tmp_path)
    problems = []
    for name in _KERNEL_SCRIPTS:
        done = _start([interpreter, "-I", "-S", "-B", _SCRIPTS / name, "--help"], folder, env)
        if done.returncode != _lane(name):
            problems.append(f"{name}: exit {done.returncode}, not {_lane(name)}")
        if done.stdout or "Traceback" in done.stderr or f"{name} refuses to start on Python" not in done.stderr:
            problems.append(f"{name}: no version refusal: {done.stdout[:200]!r} {done.stderr[-400:]!r}")
        if _OUT_OF_RANGE not in done.stderr:
            problems.append(f"{name}: stderr does not say {_OUT_OF_RANGE!r}")
    assert problems == [], interpreter


def _annotation_problems(source: str, name: str) -> list[str]:
    """Each annotation `source` evaluates when it is imported: none under `from __future__ import annotations`."""
    tree = ast.parse(source)
    if any(
        isinstance(node, ast.ImportFrom) and node.module == "__future__" and any(alias.name == "annotations" for alias in node.names)
        for node in tree.body
    ):
        return []
    problems = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            arguments = [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs, node.args.vararg, node.args.kwarg]
            if node.returns is not None or any(argument is not None and argument.annotation is not None for argument in arguments):
                problems.append(f"{name}: the signature of {node.name} is annotated, and evaluated at import")
        elif isinstance(node, ast.AnnAssign):
            problems.append(f"{name}: line {node.lineno} holds an annotation evaluated at import")
    return problems


@pytest.mark.parametrize("case", ["native_windows.py", "start_check.py", "seeded-start-check-without-its-future-import"])
def test_start_time_modules_evaluate_no_annotation(case, tmp_path):
    if case.startswith("seeded-"):
        source = (_SCRIPTS / "lib" / "start_check.py").read_text(encoding="utf-8")
        line = "from __future__ import annotations\n"
        assert source.count(line) == 1
        seeded = tmp_path / "start_check.py"
        seeded.write_text(source.replace(line, ""), encoding="utf-8")
        assert _annotation_problems(seeded.read_text(encoding="utf-8"), seeded.name), case
        return
    assert _annotation_problems((_SCRIPTS / "lib" / case).read_text(encoding="utf-8"), case) == []


# ---------------------------------------------------------------------------
# The hooks on a Python below the range
# ---------------------------------------------------------------------------

# The line of each hook that tests the version, which a seeded copy turns off.
_HOOK_VERSION_TEST = "if tuple(sys.version_info[:2]) < LOWEST:\n"
_HOOK_LABELS = {"guard": _GUARD, "stop-hook": _STOP_HOOK}


def _real_version(interpreter: str) -> str:
    done = subprocess.run(
        [interpreter, "-I", "-S", "-c", "import sys; print('%d.%d.%d' % tuple(sys.version_info[:3]))"],
        capture_output=True,
        text=True,
        timeout=_TIMEOUT,
    )
    return done.stdout.strip()


def _below_range_problems(hooks: Path, hook: str, head: list, folder: Path, env: dict, shown: str) -> list[str]:
    """What the hook in `hooks`, started with `head` on a Python below the range, does other than refuse cleanly: the
    guard denies the call, exit 2; the Stop hook lets the stop go ahead, exit 0, with nothing on stdout and nothing
    booked; each names the version and the range on stderr, with no traceback."""
    impl = folder / "sample-impl-artifacts"
    impl.mkdir(exist_ok=True)
    if hook == _GUARD:
        event = {"hook_event_name": "PreToolUse", "tool_name": "Read", "tool_input": {"file_path": str(folder / "sample.txt")}, "cwd": str(folder)}
    else:
        event = {"hook_event_name": "Stop", "session_id": "sample-session", "cwd": str(folder)}
    env = dict(env, ULTRACODE_IMPL_ARTIFACTS=str(impl), ULTRACODE_STORY_ID=_STORY)
    done = _start([*head, hooks / hook, folder / "sample-common-dir"], folder, env, event)
    problems = []
    if "Traceback" in done.stderr:
        problems.append(f"{hook}: a traceback: {done.stderr[-400:]!r}")
    for word in (_OUT_OF_RANGE, f"Python {shown}", ">=3.11,<3.16"):
        if word not in done.stderr:
            problems.append(f"{hook}: stderr does not name {word!r}: {done.stderr[-400:]!r}")
    if hook == _GUARD:
        if done.returncode != 2:
            problems.append(f"{hook}: exit {done.returncode}, not 2")
        try:
            output = json.loads(done.stdout)["hookSpecificOutput"]
            decision, reason = output["permissionDecision"], output["permissionDecisionReason"]
        except (ValueError, KeyError, TypeError):
            decision, reason = None, ""
        if decision != "deny" or _OUT_OF_RANGE not in reason or "/scripts/rearm.py" not in reason:
            problems.append(f"{hook}: no deny naming the range and rearm.py on stdout: {done.stdout[:300]!r}")
    else:
        if done.returncode != 0:
            problems.append(f"{hook}: exit {done.returncode}, not 0")
        if done.stdout:
            problems.append(f"{hook}: printed on stdout {done.stdout[:200]!r}")
        if len(done.stderr.strip().splitlines()) != 1:
            problems.append(f"{hook}: not one line on stderr: {done.stderr[-400:]!r}")
        booked = sorted(path.name for path in impl.iterdir())
        if booked:
            problems.append(f"{hook}: booked {booked}")
    return problems


_BELOW_RANGE_CASES = [
    *(f"{label}-on-a-seeded-python-below-the-range" for label in _HOOK_LABELS),
    *(f"{label}-on-a-real-python-{spec}" for label in _HOOK_LABELS for spec in ("below-3.11", "below-3.10")),
    *(f"seeded-a-{label}-with-its-version-check-turned-off" for label in _HOOK_LABELS),
]


@pytest.mark.parametrize("case", _BELOW_RANGE_CASES)
def test_hooks_refuse_below_the_range(case, tmp_path):
    hook = next(name for label, name in _HOOK_LABELS.items() if label in case)
    folder, env = _plain_folder(tmp_path)
    hooks = _HOOKS
    if case.startswith("seeded-"):
        hooks = tmp_path / "sample-skill-root" / "scripts" / "hooks"
        hooks.mkdir(parents=True)
        text = (_HOOKS / hook).read_text(encoding="utf-8")
        assert text.count(_HOOK_VERSION_TEST) == 1, hook
        (hooks / hook).write_text(text.replace(_HOOK_VERSION_TEST, "if False:\n"), encoding="utf-8")
    if "-on-a-real-python-" in case:
        spec = "<" + case.rpartition("-below-")[2]
        interpreter = _below_the_range(spec)
        if interpreter is None:
            pytest.skip(f"uv finds no interpreter for {spec} on this host")
        head, shown = [interpreter, "-I", "-S", "-B"], _real_version(interpreter)
    else:
        lowest = _header_range(_HOOKS / hook)[1]
        head = [sys.executable, "-c", _VERSION_LAUNCHER, lowest[0], lowest[1] - 1]
        shown = f"{lowest[0]}.{lowest[1] - 1}.0"
    problems = _below_range_problems(hooks, hook, head, folder, env, shown)
    if case.startswith("seeded-"):
        assert problems, case
    else:
        assert problems == []


_RANGE_LIBRARY = "lib/start_check.py"
_RANGE_FENCE_BEGIN = "# --- start_check copy begin"
_RANGE_FENCE_END = "# --- start_check copy end"
_RANGE_NAMES = frozenset({"LOWEST", "FIRST_UNTESTED", "RANGE", "INSIDE", "INSTALL"})


def _range_block(text: str) -> str | None:
    """The lines between the one pair of range fence lines, or None when there is not one of each, in order."""
    lines = text.splitlines()
    begins = [number for number, line in enumerate(lines) if line.startswith(_RANGE_FENCE_BEGIN)]
    ends = [number for number, line in enumerate(lines) if line.startswith(_RANGE_FENCE_END)]
    if len(begins) != 1 or len(ends) != 1 or begins[0] > ends[0]:
        return None
    return "\n".join(lines[begins[0] + 1 : ends[0]])


def _range_parity_problems(library: str, hooks: dict[str, str]) -> list[str]:
    """Each hook whose fenced range is not the library's or not the range its header declares, and a library block
    that does not set the range's names."""
    block = _range_block(library)
    if block is None:
        return [f"{_RANGE_LIBRARY} holds no single fenced block"]
    values: dict = {}
    exec(compile(block, _RANGE_LIBRARY, "exec"), values)
    problems = [f"{_RANGE_LIBRARY}'s fenced block does not set {name}" for name in sorted(_RANGE_NAMES - values.keys())]
    for name, text in sorted(hooks.items()):
        copy = _range_block(text)
        if copy is None:
            problems.append(f"{name} holds no single fenced copy of the range")
        elif copy != block:
            problems.append(f"{name}: its copy of the range differs from {_RANGE_LIBRARY}")
        match = _HEADER_RANGE.search(text)
        if match is None or match[1] != values.get("RANGE"):
            problems.append(f"{name}: its header declares {match and match[1]!r}, not {values.get('RANGE')!r}")
    return problems


# One change to the library or a hook, and what the comparison must report.
_RANGE_SEEDS = {
    "seeded-a-guard-copy-with-another-lowest-minor": (_GUARD, "LOWEST = (3, 11)", "LOWEST = (3, 10)", "guard_pretooluse.py: its copy"),
    "seeded-a-library-range-changed-alone": (_RANGE_LIBRARY, "FIRST_UNTESTED = (3, 16)", "FIRST_UNTESTED = (3, 17)", "its copy"),
    "seeded-a-stop-hook-with-no-fenced-copy": (_STOP_HOOK, _RANGE_FENCE_END, "# --- a copy once ended", "budget_stop.py holds no"),
    "seeded-a-library-block-without-the-install-command": (_RANGE_LIBRARY, "INSTALL = f", "_INSTALL = f", "does not set INSTALL"),
}


@pytest.mark.parametrize("case", ["guard", "stop-hook", *_RANGE_SEEDS])
def test_hook_range_copies_parity(case):
    texts = {name: (_HOOKS / name).read_text(encoding="utf-8") for name in (_GUARD, _STOP_HOOK)}
    library = (_SCRIPTS / _RANGE_LIBRARY).read_text(encoding="utf-8")
    if case in _RANGE_SEEDS:
        where, old, new, expected = _RANGE_SEEDS[case]
        if where == _RANGE_LIBRARY:
            assert library.count(old) == 1, case
            library = library.replace(old, new)
        else:
            assert texts[where].count(old) == 1, case
            texts[where] = texts[where].replace(old, new)
        problems = _range_parity_problems(library, texts)
        assert any(expected in problem for problem in problems), problems
        return
    hook = _HOOK_LABELS[case]
    assert _range_parity_problems(library, {hook: texts[hook]}) == []


def _before_the_version_check(source: str) -> tuple[list[ast.stmt], bool]:
    """The hook's top-level statements up to its version check, the `if` that reads `LOWEST`, and whether it has one."""
    body = ast.parse(source).body
    for index, statement in enumerate(body):
        if isinstance(statement, ast.If) and any(isinstance(node, ast.Name) and node.id == "LOWEST" for node in ast.walk(statement.test)):
            return body[:index], True
    return body, False


@pytest.mark.parametrize("case", ["guard", "stop-hook", "seeded-a-guard-setting-an-annotated-name-above-its-check"])
def test_hooks_check_the_version_before_any_annotation(case):
    hook = _GUARD if case != "stop-hook" else _STOP_HOOK
    source = (_HOOKS / hook).read_text(encoding="utf-8")
    if case.startswith("seeded-"):
        assert source.count(_HOOK_VERSION_TEST) == 1
        source = source.replace(_HOOK_VERSION_TEST, "_SAMPLE_KINDS: dict[str, str | None] = {}\n" + _HOOK_VERSION_TEST)
    statements, found = _before_the_version_check(source)
    problems = [] if found else [f"{hook}: no version check at its top level"]
    problems += _annotation_problems(ast.unparse(ast.Module(body=statements, type_ignores=[])), hook)
    for statement in statements:
        if isinstance(statement, ast.ImportFrom) and statement.module != "__future__":
            problems.append(f"{hook}: line {statement.lineno} imports from {statement.module}")
        elif isinstance(statement, ast.Import) and {alias.name for alias in statement.names} - {"json", "sys"}:
            problems.append(f"{hook}: line {statement.lineno} imports {[alias.name for alias in statement.names]}")
    if case.startswith("seeded-"):
        assert problems, case
    else:
        assert problems == []


# ---------------------------------------------------------------------------
# The hooks started any other way on a pinned repository
# ---------------------------------------------------------------------------


def _hook_heads(start: str, other: Path) -> dict[str, tuple[list, list[str]]]:
    """Each wrong start of a hook: the words before the hook's path, and what stderr must name."""
    return {
        "started-by-another-interpreter": ([other, "-I", "-S", "-B"], [os.path.realpath(other), start]),
        "started-without-dash-I": ([start, "-S", "-B"], [_NOT_ISOLATED]),
        "started-without-dash-S": ([start, "-I", "-B"], [_WITH_SITE]),
    }


_SESSION = "sample-session"


def _hook_env(fixture, hook: str, impl: Path) -> dict:
    """The environment a hook starts with: the Stop hook's carries the implementation-artifacts folder and the story;
    the guard's carries no run value, since armed in the kernel form it takes its own from the segment record. Where a
    segment record reads, the Stop hook takes its folder from it and books in a run's session alone, so `impl` goes
    into that record and an open run of the event's session on record."""
    env = _without_run_values(fixture.env)
    if hook == _GUARD:
        return env
    root = _state_root(fixture)
    records = [path for path in (root / "segments").glob("seg-*/segment.jsonl") if path.is_file()]
    if records:
        _record_at(root, max(path.parent.name for path in records), json.dumps({"schema": 1, "workflow_values": {"implementation_artifacts": str(impl)}}))
        fixture.open_run(_SESSION)
    return dict(env, ULTRACODE_IMPL_ARTIFACTS=str(impl), ULTRACODE_STORY_ID=_STORY)


def _hook_problems(fixture, hooks: Path, hook: str, head: list, common: str, words: list[str], impl: Path) -> list[str]:
    """What the hook in `hooks`, started with `head` on the pinned fixture repository, does other than refuse."""
    env = _hook_env(fixture, hook, impl)
    if hook == _GUARD:
        event = {"hook_event_name": "PreToolUse", "tool_name": "Read", "tool_input": {"file_path": str(fixture.repo / "pytest.ini")}, "cwd": str(fixture.repo)}
    else:
        event = {"hook_event_name": "Stop", "session_id": _SESSION, "cwd": str(fixture.repo)}
    impl.mkdir(exist_ok=True)
    done = _start([*head, hooks / hook, common], fixture.repo, env, event)
    problems = []
    if hook == _GUARD:
        if done.returncode != 2:
            problems.append(f"{hook}: exit {done.returncode}, not 2")
        try:
            decision = json.loads(done.stdout)["hookSpecificOutput"]["permissionDecision"]
        except (ValueError, KeyError, TypeError):
            decision = None
        if decision != "deny":
            problems.append(f"{hook}: no deny on stdout: {done.stdout[:200]!r}")
    else:
        if done.returncode != 0:
            problems.append(f"{hook}: exit {done.returncode}, not 0")
        if done.stdout:
            problems.append(f"{hook}: printed on stdout {done.stdout[:200]!r}")
        booked = sorted(path.name for path in impl.iterdir())
        if booked:
            problems.append(f"{hook}: booked {booked}")
    missing = [word for word in [_START_FORM, *words] if word not in done.stderr]
    if missing:
        problems.append(f"{hook}: stderr names none of {missing}: {done.stderr[-600:]!r}")
    return problems


_HOOK_CASES = [f"{label}-{form}" for label in ("guard", "stop-hook") for form in ("started-by-another-interpreter", "started-without-dash-I", "started-without-dash-S")]


def _hook_of(label: str) -> str:
    return _GUARD if label == "guard" else _STOP_HOOK


@pytest.mark.parametrize("case", _HOOK_CASES)
def test_hooks_wrong_start(case, launch_repository, other_interpreter, tmp_path):
    fixture = launch_repository
    label, form = case.split("-started-")[0], "started-" + case.split("-started-")[1]
    start, common = _pin(fixture)
    head, words = _hook_heads(start, other_interpreter)[form]

    assert _hook_problems(fixture, _HOOKS, _hook_of(label), head, common, words, tmp_path / "impl") == []


@pytest.mark.parametrize("label", ["guard", "stop-hook"])
def test_hooks_self_check_twin(label, launch_repository, other_interpreter, tmp_path):
    fixture = launch_repository
    hook = _hook_of(label)
    start, common = _pin(fixture)
    head, words = _hook_heads(start, other_interpreter)["started-by-another-interpreter"]
    hooks = _copy_of_scripts(tmp_path / "sample-skill-root") / "hooks"
    assert _hook_problems(fixture, hooks, hook, head, common, words, tmp_path / "impl-as-it-was") == []

    _take_out(hooks / hook, "_start_check()")

    problems = _hook_problems(fixture, hooks, hook, head, common, words, tmp_path / "impl-without-the-check")
    # Past the self-check the hook decides as it would: the guard lets the Read through, the Stop hook books the turn.
    ran = f"{hook}: exit 0, not 2" if hook == _GUARD else f"{hook}: booked ['.budget-{_STORY}.json']"
    assert ran in problems, problems


# Each later segment folder that holds no readable record, and how it is made under the segments folder.
_NO_READABLE_RECORD = {
    "a-later-folder-with-no-record": lambda folder: folder.mkdir(),
    "a-later-folder-whose-record-is-a-folder": lambda folder: (folder / "segment.jsonl").mkdir(parents=True),
}


@pytest.mark.parametrize("case", list(_NO_READABLE_RECORD))
def test_self_check_past_a_folder_with_no_readable_record(case, launch_repository, other_interpreter, tmp_path):
    fixture = launch_repository
    start, common = _pin(fixture)
    _NO_READABLE_RECORD[case](_state_root(fixture) / "segments" / "seg-99991231T235959Z")
    head, words = _hook_heads(start, other_interpreter)["started-by-another-interpreter"]

    done = _start([*head, _SCRIPTS / "gate_eval.py", "--help"], fixture.repo, fixture.env)
    assert done.returncode == _lane("gate_eval.py") and not done.stdout and _START_FORM in done.stderr, done.stderr
    for hook in (_GUARD, _STOP_HOOK):
        assert _hook_problems(fixture, _HOOKS, hook, head, common, words, tmp_path / f"impl-{hook}") == []


@pytest.mark.parametrize("root", ["plain-skill-root", "skill-root-with-a-space"])
def test_guard_refusal_names_rearm(root, launch_repository, other_interpreter, tmp_path):
    fixture = launch_repository
    start, common = _pin(fixture)
    skill_root = tmp_path / ("sample-skill-root" if root == "plain-skill-root" else "sample skill root")
    hooks = _copy_of_scripts(skill_root) / "hooks"
    event = {"hook_event_name": "PreToolUse", "tool_name": "Read", "tool_input": {"file_path": str(fixture.repo / "pytest.ini")}, "cwd": str(fixture.repo)}

    done = _start([other_interpreter, "-I", "-S", "-B", hooks / _GUARD, common], fixture.repo, _without_run_values(fixture.env), event)

    rearm = f"uv run --no-config {shlex.quote(str(skill_root))}/scripts/rearm.py"
    assert (" " in str(skill_root)) == (root == "skill-root-with-a-space")
    assert done.returncode == 2, done.stderr
    reason = json.loads(done.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
    for said in (reason, done.stderr):
        assert rearm in said, said
        assert "typed in a terminal" in said, said


# ---------------------------------------------------------------------------
# Where the checks have nothing to compare with, and what they compare with
# ---------------------------------------------------------------------------


def test_version_refusal_names_its_script(tmp_path):
    folder, env = _plain_folder(tmp_path)
    for name in _KERNEL_SCRIPTS:
        script = _SCRIPTS / name
        done = _seeded_start(script, _out_of_range(script, "above-the-range"), folder, env, "--help")
        # The script started names itself, never a kernel script it imports.
        assert f"UltraCode-Goal: {name} refuses to start on Python" in done.stderr, (name, done.stderr)


_SEGMENT = "seg-20260101T000000Z"


def _entry(start: str) -> str:
    return json.dumps({"schema": 1, "start_path": start})


def _record_at(root: Path, folder: str, *lines: str) -> None:
    """A segment record under the state root `root`, in the segments folder's subfolder `folder`."""
    record = root / "segments" / folder / "segment.jsonl"
    record.parent.mkdir(parents=True, exist_ok=True)
    with open(record, "a", encoding="utf-8") as stream:
        stream.write("".join(line + "\n" for line in lines))


def _state_root(fixture) -> Path:
    """The state root of the fixture repository: the one pin copy 1 names, else the one its key gives."""
    try:
        return Path(json.loads((fixture.repo / ".git" / "ucg" / "pin.json").read_text(encoding="utf-8"))["state_root"])
    except (OSError, ValueError, KeyError, TypeError):
        common = os.path.normcase(os.path.realpath(fixture.repo / ".git"))
        return fixture.state_base / "repos" / hashlib.sha256(os.fsencode(common)).hexdigest()[:16]


def _current_segment(root: Path) -> str:
    return max(name for name in os.listdir(root / "segments") if re.fullmatch(r"seg-\d{8}T\d{6}Z", name))


def _runs(fixture, head: list, common: str, tmp_path: Path, label: str, hooks: tuple[str, ...], *, unread: bool = False) -> list[str]:
    """What gate_eval.py and the hooks `hooks`, each started with `head` on the fixture repository, do other than run
    as they would with no self-check: the script prints its usage, the guard lets a Read through, the Stop hook books
    the turn, or where the segment record is `unread` books none and names that record."""
    problems = []
    done = _start([*head, _SCRIPTS / "gate_eval.py", "--help"], fixture.repo, fixture.env)
    if done.returncode != 0 or not done.stdout or _START_FORM in done.stderr:
        problems.append(f"gate_eval.py: exit {done.returncode}: {done.stderr[-600:]!r}")
    for hook in hooks:
        impl = tmp_path / f"impl-{label}-{hook}"
        impl.mkdir()
        env = _hook_env(fixture, hook, impl)
        if hook == _GUARD:
            event = {"hook_event_name": "PreToolUse", "tool_name": "Read", "tool_input": {"file_path": str(fixture.repo / "pytest.ini")}, "cwd": str(fixture.repo)}
        else:
            event = {"hook_event_name": "Stop", "session_id": _SESSION, "cwd": str(fixture.repo)}
        ran = _start([*head, _HOOKS / hook, common], fixture.repo, env, event)
        booked = sorted(path.name for path in impl.iterdir())
        expected = [] if unread else [f".budget-{_STORY}.json"]
        told = hook == _GUARD or ("no segment record" in ran.stderr) is unread
        if ran.returncode != 0 or _START_FORM in ran.stderr or (hook == _STOP_HOOK and booked != expected) or not told:
            problems.append(f"{hook}: exit {ran.returncode}, booked {booked}: {ran.stdout[:300]!r} {ran.stderr[-600:]!r}")
    return problems


# A start path a record names where no interpreter is: any start compared with it fails.
_NO_INTERPRETER = "/sample/recorded/python3"

_SKIPS = [
    "a-repository-with-no-pin-witness",
    "a-pinned-repository-with-no-recorded-start-path",
    "a-pinned-repository-whose-segments-folder-holds-no-segment",
]


@pytest.mark.parametrize("case", _SKIPS)
def test_self_check_where_it_skips(case, launch_repository, other_interpreter, tmp_path):
    fixture = launch_repository
    common = os.path.realpath(fixture.repo / ".git")
    other = os.path.realpath(other_interpreter)
    root = _state_root(fixture)
    hooks: tuple[str, ...] = (_GUARD, _STOP_HOOK)
    if case == "a-repository-with-no-pin-witness":
        # A record that names a start path, and no witness of a pin (no launch wrote it): nothing is compared. The
        # Stop hook tells such a repository by its segment record alone, which a launch never writes without one.
        _record_at(root, _SEGMENT, _entry(_NO_INTERPRETER))
        hooks = (_GUARD,)
    else:
        (fixture.repo / ".git" / "ucg").mkdir()
        (fixture.repo / ".git" / "ucg" / "pin.json").write_text("{}\n", encoding="utf-8")
    if case == "a-pinned-repository-whose-segments-folder-holds-no-segment":
        for folder in ("None", "zz-sample-stray"):
            _record_at(root, folder, _entry(_NO_INTERPRETER))

    # Started without -I or -S, the script runs; started by another interpreter, so do both hooks.
    assert _runs(fixture, [sys.executable], common, tmp_path, "plain", ()) == []
    assert _runs(fixture, [other, "-I", "-S", "-B"], common, tmp_path, "other", hooks, unread=True) == []


_READS = [
    "an-entry-naming-another-interpreter-after-the-launch-entry",
    "the-real-path-of-the-start-path",
    "a-folder-of-another-name-after-the-segment",
    "a-line-that-is-no-object-before-the-latest-entry",
]


@pytest.mark.parametrize("case", _READS)
def test_self_check_reads_the_recorded_start(case, launch_repository, other_interpreter, tmp_path):
    fixture = launch_repository
    start, common = _pin(fixture)
    other = os.path.realpath(other_interpreter)
    root = _state_root(fixture)
    segment = _current_segment(root)
    head = [start, "-I", "-S", "-B"]
    if case == "an-entry-naming-another-interpreter-after-the-launch-entry":
        # The latest entry that holds a start path is the one compared with.
        _record_at(root, segment, _entry(other))
        head = [other, "-I", "-S", "-B"]
    elif case == "the-real-path-of-the-start-path":
        head = [os.path.realpath(start), "-I", "-S", "-B"]
    elif case == "a-folder-of-another-name-after-the-segment":
        _record_at(root, "zz-sample-stray", _entry(other))
    else:
        _record_at(root, segment, "[]", _entry(start))

    unread = case == "a-line-that-is-no-object-before-the-latest-entry"
    assert _runs(fixture, head, common, tmp_path, "kernel-form", (_GUARD, _STOP_HOOK), unread=unread) == []


def test_stop_hook_where_the_state_root_cannot_be_placed(launch_repository, other_interpreter, tmp_path):
    fixture = launch_repository
    common = os.path.realpath(fixture.repo / ".git")
    impl = tmp_path / "sample-impl-artifacts"
    impl.mkdir()
    # A relative base on a repository with no pin copy 1: no state root, so no record to compare with.
    env = dict(_without_run_values(fixture.env), ULTRACODE_STATE_ROOT="sample-relative-root", ULTRACODE_IMPL_ARTIFACTS=str(impl), ULTRACODE_STORY_ID=_STORY)
    event = {"hook_event_name": "Stop", "session_id": _SESSION, "cwd": str(fixture.repo)}

    done = _start([os.path.realpath(other_interpreter), "-I", "-S", "-B", _HOOKS / _STOP_HOOK, common], fixture.repo, env, event)

    # It refuses nothing on its start, and books nothing: no record says whose turn this is or where it goes.
    assert done.returncode == 0 and _START_FORM not in done.stderr and "Traceback" not in done.stderr, done.stderr
    assert "ULTRACODE_STATE_ROOT" in done.stderr and "this turn is not counted" in done.stderr
    assert list(impl.iterdir()) == []


# ---------------------------------------------------------------------------
# The first-launch form on a repository with no pin witness
# ---------------------------------------------------------------------------

# What rearm.py says where no launch has pinned the repository.
_NO_WITNESS = "no 9.0.0 launch has pinned this repository"
# What a self-check says when it refuses a start.
_REFUSES_TO_START = "refuses to start"
# The self-check line of an authority script, and the one the seeded copy writes in its place: the same comparisons
# with no exception for a repository with no pin witness, compared with the interpreter the script runs on.
_SELF_CHECK_CALL = "start_check.self_check(1, __file__)"
_SEEDED_SELF_CHECK = (
    "_sample_failed = start_check.comparisons(sys.executable)\n"
    "if _sample_failed:\n"
    "    print('UltraCode-Goal: gate_eval.py refuses to start: a kernel script runs only in the kernel start form, and '"
    " + '; '.join(_sample_failed), file=sys.stderr)\n"
    "    sys.exit(1)\n"
)
_SEEDED_SCRIPT = "gate_eval.py"


def _first_launch_form_problems(fixture, scripts: Path, name: str) -> list[str]:
    """What the script `name` in `scripts`, started with `uv run` from the top of the fixture's checkout, a repository
    with no pin witness, does other than pass its start-time self-check: past it the script's own code runs, printing
    its usage for `--help`, and `rearm.py`, given nothing, refuses for want of a pin witness."""
    args = [] if name == _LEFT_OUT else ["--help"]
    done = _start([fixture.bin / "uv", "run", scripts / name, *args], fixture.repo, fixture.env)
    problems = []
    if _REFUSES_TO_START in done.stderr or _START_FORM in done.stderr:
        problems.append(f"{name}: its start-time check refused it: {done.stderr[-600:]!r}")
    if name == _LEFT_OUT:
        if done.returncode != 1 or _NO_WITNESS not in done.stderr:
            problems.append(f"{name}: exit {done.returncode}, no refusal for want of a pin witness: {done.stderr[-600:]!r}")
    elif done.returncode != 0 or not done.stdout.strip():
        problems.append(f"{name}: exit {done.returncode}, stdout {done.stdout[:200]!r}: {done.stderr[-600:]!r}")
    return problems


@pytest.mark.parametrize("case", [*_KERNEL_SCRIPTS, "seeded-script-copy-whose-self-check-has-no-exception-without-a-pin-witness"])
def test_no_pin_first_launch_form_runs(case, launch_repository, tmp_path):
    fixture = launch_repository
    # No launch has run: the repository holds no pin witness and no state root exists.
    assert not os.path.lexists(fixture.repo / ".git" / "ucg")
    assert not os.path.lexists(fixture.state_base)
    if not case.startswith("seeded"):
        assert _first_launch_form_problems(fixture, _SCRIPTS, case) == []
        return
    scripts = _copy_of_scripts(tmp_path / "sample-skill-root")
    script = scripts / _SEEDED_SCRIPT
    source = script.read_text(encoding="utf-8")
    assert source.count(_SELF_CHECK_CALL + "\n") == 1, f"{_SEEDED_SCRIPT} holds its self-check on one line no more"
    script.write_text(source.replace(_SELF_CHECK_CALL + "\n", _SEEDED_SELF_CHECK), encoding="utf-8")
    problems = _first_launch_form_problems(fixture, scripts, _SEEDED_SCRIPT)
    assert any(problem.startswith(f"{_SEEDED_SCRIPT}: its start-time check refused it") for problem in problems), problems
