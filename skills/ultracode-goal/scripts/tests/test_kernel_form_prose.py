#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests that the kernel's own text names a kernel script in the kernel start form.

The kernel start form is `<start path> -I -S -B <skill-root>/scripts/<name>.py`:
the interpreter start path the segment launch recorded, Python's isolated mode
with no site and no bytecode written, then the script's path. A text names a
script as a command where it holds the script's path, the script's name
followed by an option, or the name right after `uv run` (with its options),
`python`, `python3`, `python3.<minor>` or the kernel flags.

- `test_docstring_usage`: the usage lines of the module docstrings of
  `drive_epic.py`, `gate_eval.py`, `gate_trail.py`, `status_render.py`,
  `claim_check.py` and `link_worktree_deps.py` name the script in the kernel
  start form, `<start path>` and `<skill-root>` written as placeholders: every
  line that names the script as a command starts with that form and names it
  in no other, and each docstring holds one such line at least. Its seeded
  cases, a line that names the script each other way, one that names it a
  second time after the form, and a docstring with no usage line, are
  reported.
- `test_printed_commands_kernel_form`: every command a top-level kernel script
  prints for the operator names the script in the kernel start form on the
  recorded start path, each path as `shlex.quote` writes it, but two:
  `rearm.py`, typed as `uv run --no-config <path>`, and any command printed on
  a repository no launch has pinned, which has no recorded start path and
  names `uv run <path>`, the first launch's form. One parameter each: plain
  paths, and a start path and a skill root that hold a space. Each copies the
  scripts under a skill root of the case's name and reads, before and after a
  launch from that copy, the help of every top-level kernel script (the list
  `lib/vocab.py` holds), the roll-up's hint to record a split and, after it,
  the refusal each script but `rearm.py` prints when it starts outside the
  kernel start form and preflight's own output: no command takes another form,
  and each of those sites prints its own. The string literals of the
  top-level kernel scripts and of `lib/`, docstrings aside, hold no command
  either, so a site no run reaches prints none of its own text. Its seeded
  cases, a command in each other form it can take, a site that prints no
  command and a literal command in a script's source, are reported.

The launches run on the shared launch fixture, `launch_repository` in
`conftest.py`. The kernel's modules are never loaded in this process: the list
of top-level kernel scripts is read from `lib/vocab.py`'s source. Every name,
key and value is invented.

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
_FLAGS = ("-I", "-S", "-B")
_REARM = "rearm.py"
_SIZING = "story_sizing.py"
# The roll-up's input: a parent row whose two children carry a passing gate each, and no split record.
_EPIC = "61"
_PARENT = "61-1"
_CHILDREN = ("61-1a", "61-1b")

# The scripts whose module docstrings carry usage lines, and the form those lines take.
_DOCUMENTED = (
    "drive_epic.py",
    "gate_eval.py",
    "gate_trail.py",
    "status_render.py",
    "claim_check.py",
    "link_worktree_deps.py",
)
_DOC_FORM = "<start path> -I -S -B <skill-root>/scripts/{name}"

# The words that start a Python file right before a script's name: `uv run` with its options, a `python`
# executable, and the last of the kernel flags.
_STARTER = r"(?:\buv[ \t]+run(?:[ \t]+--?[\w-]+)*|(?<![\w.-])python(?:3(?:\.\d+)?)?|(?<!\S)-B)"


def _command_at(text: str, name: str) -> list[int]:
    """Each offset at which `text` names the script `name` as a command: its path, its name followed by an
    option, or its name right after a word that starts a Python file."""
    n = re.escape(name)
    pattern = rf"/{n}(?![\w.-])|(?<![\w/.-]){n}['\"]?\s+--?[A-Za-z]|{_STARTER}\s+['\"]?{n}(?![\w.-])"
    return [match.start() for match in re.finditer(pattern, text)]


def _docstring_problems(doc: str, name: str) -> list[str]:
    """Each line of the docstring `doc` of the script `name` that names it as a command other than in the kernel
    start form, and a note when no line names it."""
    form = _DOC_FORM.format(name=name)
    problems = []
    usage = 0
    for line in doc.splitlines():
        if not _command_at(line, name):
            continue
        usage += 1
        text = line.strip()
        if not text.startswith(form) or _command_at(text[len(form):], name):
            problems.append(line)
    if not usage:
        problems.append(f"no usage line names {name}")
    return problems


# Each seeded docstring, of a script named gate_trail.py: a usage line in the kernel start form, then one that names
# the script another way (so no seed but the last reads as a docstring with no usage line).
_DOC_USAGE = "Sample.\n\n    <start path> -I -S -B <skill-root>/scripts/gate_trail.py --run-dir DIR\n"
_DOC_SEEDS = {
    "seeded-a-bare-name-followed-by-options": _DOC_USAGE + "    gate_trail.py --run-dir DIR --profile light\n",
    "seeded-a-name-after-uv-run": _DOC_USAGE + "    uv run gate_trail.py\n",
    "seeded-a-path-with-no-start-path": _DOC_USAGE + "    <skill-root>/scripts/gate_trail.py\n",
    "seeded-a-second-form-after-the-kernel-start-form": (
        "Sample.\n\n    <start path> -I -S -B <skill-root>/scripts/gate_trail.py --run-dir DIR; "
        "python3 gate_trail.py --run-dir DIR\n"
    ),
    "seeded-no-usage-line": "Sample: gate_trail.py renders the trail.\n",
}


@pytest.mark.parametrize("case", [*_DOCUMENTED, *_DOC_SEEDS])
def test_docstring_usage(case):
    if case in _DOC_SEEDS:
        assert _docstring_problems(_DOC_SEEDS[case], "gate_trail.py"), case
        return
    doc = ast.get_docstring(ast.parse((_SCRIPTS / case).read_text(encoding="utf-8")), clean=False)
    assert doc, f"{case} has no module docstring"
    assert _docstring_problems(doc, case) == []


# ---------------------------------------------------------------------------
# The commands the scripts print
# ---------------------------------------------------------------------------


def _kernel_scripts() -> tuple[str, ...]:
    """The top-level kernel scripts: `KERNEL_SCRIPTS`, read from `lib/vocab.py`'s source."""
    tree = ast.parse((_SCRIPTS / "lib" / "vocab.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "KERNEL_SCRIPTS" for t in node.targets):
            return tuple(ast.literal_eval(node.value))
    raise AssertionError("lib/vocab.py binds no KERNEL_SCRIPTS")


def _expected(scripts: Path, names, start: str | None) -> dict[str, str]:
    """The command each script `names` under `scripts` is printed as: the kernel start form on the start path
    `start`, or `uv run` with its path where no start path is recorded; `rearm.py` as `uv run --no-config`."""
    commands = {}
    for name in names:
        path = shlex.quote(str(scripts / name))
        if name == _REARM:
            commands[name] = f"uv run --no-config {path}"
        elif start is None:
            commands[name] = f"uv run {path}"
        else:
            commands[name] = " ".join([shlex.quote(start), *_FLAGS, path])
    return commands


def _form_problems(text: str, expected: dict[str, str]) -> list[str]:
    """Each place `text` names a script as a command in a form other than `expected[name]`."""
    problems = []
    for name, command in expected.items():
        rest = text.replace(command, "\0")
        problems += [f"{name}: {rest[max(0, at - 160):at + 160]!r}" for at in _command_at(rest, name)]
    return problems


def _missing(outputs: dict[str, str], wanted: dict[str, str]) -> list[str]:
    """Each site of `wanted` whose output does not hold the command it should print."""
    return [f"{site} prints no {command!r}" for site, command in wanted.items() if command not in outputs.get(site, "")]


def _docstring_nodes(tree: ast.AST) -> set[int]:
    return {
        id(node.body[0].value)
        for node in ast.walk(tree)
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
        and node.body
        and isinstance(node.body[0], ast.Expr)
        and isinstance(node.body[0].value, ast.Constant)
        and isinstance(node.body[0].value.value, str)
    }


def _literal_commands(source: str, names) -> list[str]:
    """Each string literal of `source`, docstrings aside, that names one of the scripts `names` as a command."""
    tree = ast.parse(source)
    docstrings = _docstring_nodes(tree)
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings:
            found += [f"line {node.lineno}: {node.value!r}" for name in names if _command_at(node.value, name)]
    return found


def _rollup_inputs(folder: Path) -> tuple[Path, Path]:
    """A trace folder holding a passing gate for each child, and a sprint status naming the parent below them."""
    trace = folder / "trace"
    trace.mkdir(parents=True)
    for child in _CHILDREN:
        (trace / f"trace-{child}.md").write_text(
            f"---\nworkflowType: testarch-trace\ngateDecisionFile: gate-decision-{child}.json\n---\n", encoding="utf-8"
        )
        gate = {"gate_status": "PASS", "p0_status": "MET", "p1_status": "MET", "overall_status": "MET"}
        (trace / f"gate-decision-{child}.json").write_text(json.dumps(gate), encoding="utf-8")
    sprint = folder / "sprint-status.yaml"
    rows = "".join(f"  {key}: done\n" for key in (*_CHILDREN, _PARENT))
    sprint.write_text("development_status:\n" + rows, encoding="utf-8")
    return trace, sprint


def _run(argv: list[str], cwd: Path, env: dict) -> subprocess.CompletedProcess:
    return subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True, timeout=180, check=False)


def _rollup_hint(head: list[str], scripts: Path, inputs: tuple[Path, Path], cwd: Path, env: dict) -> str:
    """The roll-up's reasons, one per line, from `gate_eval.py` under `scripts` started by `head`."""
    trace, sprint = inputs
    argv = [*head, str(scripts / "gate_eval.py"), "--trace-output", str(trace), "--profile", "production"]
    argv += ["--story", _EPIC, "--epic-level", "--rollup", "--sprint-status", str(sprint)]
    done = _run(argv, cwd, env)
    assert done.returncode == 0, done.stderr
    return "\n".join(json.loads(done.stdout)["reasons"])


def _helps(head: list[str], scripts: Path, names, cwd: Path, env: dict) -> dict[str, str]:
    """The help each script prints, started by `head` with `--help`."""
    outputs = {}
    for name in names:
        done = _run([*head, str(scripts / name), "--help"], cwd, env)
        assert done.returncode == 0, f"{name}: {done.stderr}"
        outputs[f"help of {name}"] = done.stdout + done.stderr
    return outputs


def _without_run_values(env: dict) -> dict:
    """`env` without the values a run injects, so each script reads its defaults."""
    return {name: value for name, value in env.items() if not name.startswith("ULTRACODE_") or name == "ULTRACODE_STATE_ROOT"}


# Each case: the name of the folder that holds the start path, and of the skill root.
_CASES = {
    "plain-paths": ("sample-python", "sample-skill-root"),
    "start-path-and-skill-root-with-a-space": ("sample python folder", "sample skill root"),
}

# The seeded cases' invented start path and scripts folder, and the commands printed from them.
_SEED_START = "/sample/python folder/python3.11"
_SEED_SCRIPTS = Path("/sample/skill root/scripts")
_SEED_SIZING = str(_SEED_SCRIPTS / _SIZING)


def _seeded_problems(case: str) -> list[str]:
    """What the check reports of the seeded case `case`."""
    expected = _expected(_SEED_SCRIPTS, (_SIZING, _REARM), _SEED_START)
    texts = {
        "seeded-a-bare-name-followed-by-options": f"record the split with {_SIZING} --parent {_PARENT} --record",
        "seeded-a-bare-name-after-python": f"python3 {_SIZING}",
        "seeded-a-bare-name-after-the-kernel-flags": f"{shlex.quote(_SEED_START)} -I -S -B {_SIZING}",
        "seeded-uv-run-on-a-pinned-repository": f"uv run {shlex.quote(_SEED_SIZING)} --parent {_PARENT} --record",
        "seeded-a-start-path-in-double-quotes": f'"{_SEED_START}" -I -S -B {shlex.quote(_SEED_SIZING)} --parent {_PARENT}',
        "seeded-a-script-path-in-double-quotes": f'{shlex.quote(_SEED_START)} -I -S -B "{_SEED_SIZING}" --parent {_PARENT}',
        "seeded-the-recovery-command-without-no-config": f"uv run {shlex.quote(str(_SEED_SCRIPTS / _REARM))}",
    }
    if case in texts:
        return _form_problems(texts[case], expected)
    if case == "seeded-a-site-that-prints-no-command":
        wanted = {"roll-up": f"{expected[_SIZING]} --parent {_PARENT} --record"}
        return _missing({"roll-up": "record the split and re-run the roll-up"}, wanted)
    assert case == "seeded-a-literal-command-in-a-script-source", case
    return _literal_commands(f'HINT = "record the split with {_SIZING} --parent " + key\n', (_SIZING,))


_PRINT_SEEDS = (
    "seeded-a-bare-name-followed-by-options",
    "seeded-a-bare-name-after-python",
    "seeded-a-bare-name-after-the-kernel-flags",
    "seeded-uv-run-on-a-pinned-repository",
    "seeded-a-start-path-in-double-quotes",
    "seeded-a-script-path-in-double-quotes",
    "seeded-the-recovery-command-without-no-config",
    "seeded-a-site-that-prints-no-command",
    "seeded-a-literal-command-in-a-script-source",
)


@pytest.mark.parametrize("case", [*_CASES, *_PRINT_SEEDS])
def test_printed_commands_kernel_form(case, request, tmp_path):
    if case in _PRINT_SEEDS:
        assert _seeded_problems(case), case
        return
    fixture = request.getfixturevalue("launch_repository")
    names = _kernel_scripts()
    assert _REARM in names and _SIZING in names and "gate_eval.py" in names, names
    folder, root_name = _CASES[case]
    python = fixture.home.parent / folder
    python.mkdir()
    os.symlink(fixture.interpreter, python / fixture.minor)
    scripts = tmp_path / root_name / "scripts"
    shutil.copytree(_SCRIPTS, scripts, ignore=shutil.ignore_patterns("__pycache__", "tests"))
    env = _without_run_values(dict(fixture.env, PATH=os.pathsep.join([str(fixture.bin), str(python)])))
    inputs = _rollup_inputs(tmp_path / "roll-up")

    # Before the launch: no start path is recorded, so the commands name `uv run`.
    unpinned = _expected(scripts, names, None)
    before = _helps([sys.executable], scripts, names, fixture.repo, env)
    before["roll-up"] = _rollup_hint([sys.executable], scripts, inputs, fixture.repo, env)

    launched = fixture.run(script=scripts / "preflight_check.py", env=env)
    assert launched.returncode == 0, launched.stderr
    start = json.loads(launched.stdout)["launch"]["interpreter"]["start_path"]
    assert start == str(python / fixture.minor)

    # After it: every script started in the kernel start form, and once outside it.
    pinned = _expected(scripts, names, start)
    head = [start, *_FLAGS]
    after = _helps(head, scripts, names, fixture.repo, env)
    after["roll-up"] = _rollup_hint(head, scripts, inputs, fixture.repo, env)
    after["preflight's launch"] = launched.stdout + launched.stderr
    later = fixture.run(script=scripts / "preflight_check.py", env=env, kernel_form=True)
    assert later.returncode == 0, later.stderr
    after["preflight after the launch"] = later.stdout + later.stderr
    refused = {}
    for name in names:
        if name == _REARM:
            continue
        done = _run([sys.executable, str(scripts / name), "--help"], fixture.repo, env)
        refused[f"refusal of {name}"] = done.stdout + done.stderr
    after.update(refused)

    problems = [f"before the launch, {site}: {problem}" for site, text in before.items() for problem in _form_problems(text, unpinned)]
    problems += [f"after the launch, {site}: {problem}" for site, text in after.items() for problem in _form_problems(text, pinned)]
    # Each site prints its own command.
    problems += _missing(
        before,
        {
            f"help of {_SIZING}": f"{unpinned[_SIZING]} --parent-acs ",
            f"help of {_REARM}": unpinned[_REARM],
            "roll-up": f"{unpinned[_SIZING]} --parent {_PARENT} --record",
        },
    )
    problems += _missing(
        after,
        {
            f"help of {_SIZING}": f"{pinned[_SIZING]} --parent-acs ",
            f"help of {_REARM}": pinned[_REARM],
            "roll-up": f"{pinned[_SIZING]} --parent {_PARENT} --record",
            **{site: f"\n{pinned[site.removeprefix('refusal of ')]}\n" for site in refused},
        },
    )
    # No literal in a script's source names a command, so no site a run does not reach prints one either.
    for path in [*(_SCRIPTS / name for name in names), *sorted((_SCRIPTS / "lib").glob("*.py"))]:
        problems += [f"{path.name} {found}" for found in _literal_commands(path.read_text(encoding="utf-8"), names)]
    assert problems == []
