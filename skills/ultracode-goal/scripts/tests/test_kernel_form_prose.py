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
  either, so a site no run reaches prints none of its own text. The roll-up's
  hint prints the whole call that records the split, a placeholder for each
  list of criterion ids: after the launch that call, its placeholders filled,
  runs as printed and writes the split record beside the sprint status, and
  the roll-up then reads the parent through its children; before the launch
  it printed the same arguments after `uv run`. Its seeded cases, a command
  in each other form it can take, a site that prints no command, a literal
  command in a script's source, a call to record a split that lacks the
  values it needs and one holding a placeholder no reader fills, are
  reported.
- `test_no_uv_run_kernel_calls`: the stage prose (`SKILL.md` and every file
  under `references/`, `ingest-and-scope.md` among them) and the `SKILL.md` of
  `ucg-formalize`, `ucg-resolve` and `ucg-status`, one parameter each, start
  every kernel script they start in the kernel start form, `<start path>`
  written as a placeholder, and start none through `uv run` but the first
  launch, said to be that and never in a fenced block beside text that gives
  the call's `<start path>`, and `rearm.py`, as `uv run --no-config` typed in a
  terminal. So do seven pages, one parameter each: `references/preflight.md`,
  `docs/troubleshooting.md`, `docs/getting-started.md`, `SECURITY.md`,
  `docs/operating-tips.md`, `docs/cross-session-recall.md` and
  `docs/health-check.md`; on those, a hook command is in the form the launch
  arms, or in 8.0.0's form said to be for a repository no 9.0.0 launch has
  pinned, or whose UCG hooks start through `uv run`; so is a sentence that
  says the hooks run through `uv`, or that names scripts beside a `uv run`
  that starts none; and a page that shows the kernel start form says that its
  start path is the one preflight prints. Its seeded cases, one violation of
  each rule, are reported.
- `test_start_path_read_from_hook_command`: the stage prose and the three
  skills, one parameter each, tell a session, before its first kernel call,
  to read the start path from the first word of UCG's guard hook command in
  the local settings file, its single quotes removed as a shell splits words,
  to write it in every kernel call exactly as preflight prints the quoted
  form, and to use the first-launch form when that command is absent or in
  8.0.0's form; where a script refuses that form because a launch pinned the
  repository, to take the start path from the command its refusal prints and
  use the kernel start form, the hooks being then not armed, and that
  `uv run --no-config <skill-root>/scripts/rearm.py`, typed by the operator
  in a terminal outside the session, puts them back. Its seeded cases, a copy
  of the stage prose with one clause left out each, one with the instruction
  after the first kernel call, and a copy of one skill's own text with the
  clause on a pinned repository's refusal taken out, are reported.
- `test_kernel_form_named_beside_uv_run`: the sentences that say how a
  kernel script or a hook starts, where the stage prose and `SECURITY.md`
  once named `uv run` or the environment alone, name the kernel start form
  beside 8.0.0's form: the gate's dependency-link script under the allow
  rule of the kernel start form, the re-assertion sweep's hook commands in
  the kernel start form a launch armed, and invariant 5's opening, the guard
  knowing TEA's test-artifacts root from the segment record on a pinned
  repository and from `ULTRACODE_TEST_ARTIFACTS` where the hooks start
  through `uv run`. So do the sentences of preflight's step 5, of the
  heartbeat and of the troubleshooting and architecture pages that say where
  the Stop hook takes its folder and its turn ceiling. Its seeded cases, each
  sentence put back as it was, are reported.
- `test_operating_tips_snippet`: the bullet of `docs/operating-tips.md` that
  checks a sequencing change holds no `python3 -` snippet and shows the
  driver's dry run as a kernel-form command. Its seeded cases, the snippet put
  back, the command in another form and no command, are reported.
- `test_skills_state_native_windows_refusal`: the four skills that start a
  kernel script hold, in a section of their own above `## On Activation`, the
  text that a session on native Windows calls no tool, prints the refusal and
  stops, with the refusal's words as `lib/native_windows.py` holds them (the
  tracker's address compared without its Markdown link or angle brackets),
  `ultracode-goal`'s with the launch's added sentence; the way out of a
  repository where every tool call is refused; and that the kernel scripts
  hold the stop. One parameter per skill. Its seeded cases, a copy of
  `ultracode-goal`'s `SKILL.md` with one clause changed or left out each, the
  section moved below the first step and the text placed in another section,
  are reported.
- `test_public_text_names_the_quote_pair_beside_shlex_quote`: every sentence of
  the change fragments, the pages under `docs/`, `SECURITY.md`, the stage
  prose and the skills' `SKILL.md` that says a path is written as
  `shlex.quote` writes it names the empty quote pair a kernel call puts
  between a character past ASCII and an ASCII digit right after it. Its
  seeded cases, the two clauses of a fragment as they once read, are
  reported.

The launches run on the shared launch fixture, `launch_repository` in
`conftest.py`. The kernel's modules are never loaded in this process: the list
of top-level kernel scripts is read from `lib/vocab.py`'s source, and the
refusal's words from `lib/native_windows.py`'s, inside each test's body. Every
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
_FLAGS = ("-I", "-S", "-B")
_REARM = "rearm.py"
_SIZING = "story_sizing.py"
# The roll-up's input: a parent row whose two children carry a passing gate each, and no split record.
_EPIC = "61"
_PARENT = "61-1"
_CHILDREN = ("61-1a", "61-1b")
# The placeholders of the roll-up's call that records a split, and the words that end that call in its reason line.
_SPLIT_PARENT_IDS = "<parent criterion ids>"
_SPLIT_CHILD_IDS = "<criterion ids it claims>"
_SPLIT_CALL_END = ", each `<...>` filled in"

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


def _split_call(reasons: str, head: str) -> list[str] | None:
    """The words of the call to record a split that the roll-up's `reasons` print, from `head`, the command as
    printed, to the end of its arguments; None where no reason prints it."""
    start = reasons.find(head)
    end = reasons.find(_SPLIT_CALL_END, start)
    if start < 0 or end < 0:
        return None
    return shlex.split(reasons[start:end])


def _split_call_problems(reasons: str, head: str, folder: Path, cwd: Path, env: dict) -> list[str]:
    """What keeps the call to record a split that `reasons` print from writing the split record into `folder`, the
    one beside the sprint status, once each placeholder is filled: each child row a criterion id of its own, the
    parent all of them."""
    words = _split_call(reasons, head)
    if words is None:
        return ["the roll-up prints no call to record the split"]
    claims = {child: f"crit-{number}" for number, child in enumerate(_CHILDREN, 1)}
    filled = []
    for word in words:
        row, _, ids = word.partition("=")
        if word == _SPLIT_PARENT_IDS:
            filled.append(",".join(claims.values()))
        elif ids == _SPLIT_CHILD_IDS and row in claims:
            filled.append(f"{row}={claims[row]}")
        else:
            filled.append(word)
    left = [word for word in filled if "<" in word and ">" in word]
    if left:
        return [f"a placeholder the call's reader cannot fill: {left}"]
    done = _run(filled, cwd, env)
    if done.returncode != 0:
        return [f"the call, its placeholders filled, exits {done.returncode}: {done.stderr.strip()[:300]}"]
    if not (folder / f".split-{_PARENT}.json").is_file():
        return [f"the call wrote no split record into {folder}"]
    return []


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
        wanted = {"roll-up": f"{expected[_SIZING]} --parent {_PARENT} --parent-acs "}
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


# Each seeded case of the call to record a split: its reason line, the real story_sizing.py started in the kernel
# start form on this interpreter, written to run in the case's folder.
_SPLIT_SEEDS = {
    "seeded-a-roll-up-call-missing-its-values": lambda head, folder: (
        f"record the split with {head} --parent {_PARENT} --record{_SPLIT_CALL_END}"
    ),
    "seeded-a-roll-up-call-with-a-placeholder-no-one-fills": lambda head, folder: (
        f"record the split with {head} --parent {_PARENT} --parent-acs '<ids>' "
        f"--child {shlex.quote(_CHILDREN[0] + '=' + _SPLIT_CHILD_IDS)} --record {shlex.quote(str(folder))}{_SPLIT_CALL_END}"
    ),
}


@pytest.mark.parametrize("case", [*_CASES, *_PRINT_SEEDS, *_SPLIT_SEEDS])
def test_printed_commands_kernel_form(case, request, tmp_path):
    if case in _PRINT_SEEDS:
        assert _seeded_problems(case), case
        return
    if case in _SPLIT_SEEDS:
        head = shlex.join([sys.executable, *_FLAGS, str(_SCRIPTS / _SIZING)])
        folder = tmp_path / "roll-up"
        folder.mkdir()
        home = tmp_path / "home"
        env = dict(os.environ, HOME=str(home), CLAUDE_CONFIG_DIR=str(home / ".claude"), ULTRACODE_STATE_ROOT=str(tmp_path / "state"))
        problems = _split_call_problems(_SPLIT_SEEDS[case](head, folder), head, folder, tmp_path, env)
        assert problems, case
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
    # The call to record the split runs as printed, its placeholders filled, and the roll-up then reads the parent
    # through its children; before the launch it printed the same arguments after `uv run`.
    split = _split_call_problems(after["roll-up"], pinned[_SIZING], inputs[1].parent, fixture.repo, env)
    unpinned_call, pinned_call = _split_call(before["roll-up"], unpinned[_SIZING]), _split_call(after["roll-up"], pinned[_SIZING])
    if unpinned_call is None or pinned_call is None or unpinned_call[3:] != pinned_call[5:]:
        split.append(f"the call's arguments differ before and after the launch: {unpinned_call} {pinned_call}")
    if not split and "a decomposed parent, split into" not in _rollup_hint(head, scripts, inputs, fixture.repo, env):
        split.append("the roll-up does not read the parent through the split record the call wrote")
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
    problems += [f"after the launch, roll-up: {problem}" for problem in split]
    # Each site prints its own command.
    problems += _missing(
        before,
        {
            f"help of {_SIZING}": f"{unpinned[_SIZING]} --parent-acs ",
            f"help of {_REARM}": unpinned[_REARM],
            "roll-up": f"{unpinned[_SIZING]} --parent {_PARENT} --parent-acs ",
        },
    )
    problems += _missing(
        after,
        {
            f"help of {_SIZING}": f"{pinned[_SIZING]} --parent-acs ",
            f"help of {_REARM}": pinned[_REARM],
            "roll-up": f"{pinned[_SIZING]} --parent {_PARENT} --parent-acs ",
            **{site: f"\n{pinned[site.removeprefix('refusal of ')]}\n" for site in refused},
        },
    )
    # No literal in a script's source names a command, so no site a run does not reach prints one either.
    for path in [*(_SCRIPTS / name for name in names), *sorted((_SCRIPTS / "lib").glob("*.py"))]:
        problems += [f"{path.name} {found}" for found in _literal_commands(path.read_text(encoding="utf-8"), names)]
    assert problems == []


# ---------------------------------------------------------------------------
# The kernel calls the stage prose, the three skills and the pages show
# ---------------------------------------------------------------------------

_SKILL_ROOT = _SCRIPTS.parent
_REPO = _SKILL_ROOT.parents[1]
_SKILL_MD = _SKILL_ROOT / "SKILL.md"
_THREE_SKILLS = ("ucg-formalize", "ucg-resolve", "ucg-status")
_PAGES = (
    "skills/ultracode-goal/references/preflight.md",
    "docs/troubleshooting.md",
    "docs/getting-started.md",
    "SECURITY.md",
    "docs/operating-tips.md",
    "docs/cross-session-recall.md",
    "docs/health-check.md",
)
# The kernel start form's words before the script, `<start path>` read as one word; the launch's hook command
# writes the start path as a kernel call writes it, so its words are the same.
_HEAD = ["<start_path>", "-I", "-S", "-B"]
_HOOK_HEAD = _HEAD
_OPTION_ARGS = ("--with", "--python", "-p", "--from", "--project", "--directory")
_SEPARATORS = ("&&", "||", ";", "|")

# What says that a call is the first launch's, that a command is typed in a terminal, that 8.0.0's form is for a
# repository no 9.0.0 launch has pinned or whose UCG hooks start through `uv run`, and where the start path comes from.
_FIRST_LAUNCH = re.compile(r"first[- ]launch", re.IGNORECASE)
_TERMINAL = re.compile(r"\bterminal\b", re.IGNORECASE)
_UNPINNED = re.compile(r"no 9\.0\.0 launch has (?:yet )?pinned|\bstart(?:s|ed)? through `uv run`", re.IGNORECASE)
_START_SAID = re.compile(r"start path (?:that )?preflight print", re.IGNORECASE)
_KERNEL_FORM = re.compile(r"<start path> -I -S -B ")
# A sentence that says the hooks run through uv: the hooks or the guard run, start, launch, invoke, execute or spawn
# as, via, through, under, with, by, using, from or on uv, or uv (or `uv run`) runs, starts or launches them.
_START_VERB = r"(?:run|runs|ran|running|start|starts|started|starting|launch|launches|launched|invoke|invokes|invoked" \
    r"|execute|executes|executed|spawn|spawns|spawned)"
_HOOKS_THROUGH_UV = re.compile(
    r"\b(?:hooks?|guard)\b(?:(?![.;]\s).){0,60}?\b" + _START_VERB + r"\b,?\s+"
    r"(?:as|via|through|under|with|by|using|from|on)\s+(?:the\s+)?`?uv\b"
    r"|`?\buv(?:\s+run)?`?\s+" + _START_VERB + r"\b(?:(?![.;]\s).){0,40}?\b(?:hooks?|guard)\b",
    re.IGNORECASE,
)
_PYTHON_WORD = re.compile(r"python(?:3(?:\.\d+)?)?")
_ASSIGNMENT = re.compile(r"[A-Z_][A-Z0-9_]*=")

_FENCE_MARK = re.compile(r"^\s*(`{3,}|~{3,})")
_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s")


def _blocks(text: str) -> list[tuple[str, str]]:
    """The blocks of a Markdown text, in order: each fenced block, and each run of lines between blank lines."""
    blocks: list[tuple[str, str]] = []
    lines: list[str] = []
    fence = None
    for line in text.splitlines():
        mark = _FENCE_MARK.match(line)
        if fence is not None:
            lines.append(line)
            if mark and mark.group(1)[0] == fence[0] and len(mark.group(1)) >= len(fence) \
                    and not line.strip()[len(mark.group(1)):].strip():
                blocks.append(("fence", "\n".join(lines)))
                lines, fence = [], None
            continue
        if mark or not line.strip():
            if lines:
                blocks.append(("text", "\n".join(lines)))
            lines = [line] if mark else []
            fence = mark.group(1) if mark else None
            continue
        lines.append(line)
    if lines:
        blocks.append(("fence" if fence else "text", "\n".join(lines)))
    return blocks


def _units(text: str) -> list[tuple[str, str]]:
    """Each unit of a Markdown text, with the text that says what it shows: a paragraph with itself, a list item
    with the paragraph that leads its list, a fenced block with the blocks right before and after it, and a table
    with the first paragraph after it that is no HTML comment."""
    blocks = _blocks(text)
    units: list[tuple[str, str]] = []
    lead = ""
    for index, (kind, body) in enumerate(blocks):
        if kind == "fence":
            near = [blocks[at][1] for at in (index - 1, index + 1) if 0 <= at < len(blocks)]
            units.append((body, "\n".join([*near, body])))
            continue
        if body.lstrip().startswith("|"):
            after = next((later for _, later in blocks[index + 1:] if not later.lstrip().startswith("<!--")), "")
            units.append((body, body + "\n" + after))
            continue
        head: list[str] = []
        items: list[list[str]] = []
        for line in body.split("\n"):
            if _ITEM.match(line):
                items.append([line])
            elif items:
                items[-1].append(line)
            else:
                head.append(line)
        if head:
            lead = "\n".join(head)
            units.append((lead, lead))
        units += [("\n".join(item), lead + "\n" + "\n".join(item)) for item in items]
    return units


def _code_spans(text: str) -> list[str]:
    """The inline code spans of a text, by CommonMark's rule: a run of backticks opens a span that the next run of
    the same length closes."""
    runs = [(match.start(), match.end()) for match in re.finditer(r"`+", text)]
    spans: list[str] = []
    index = 0
    while index < len(runs):
        start, end = runs[index]
        close = next((at for at in range(index + 1, len(runs)) if runs[at][1] - runs[at][0] == end - start), None)
        if close is None:
            index += 1
            continue
        spans.append(" ".join(text[end:runs[close][0]].split()))
        index = close + 1
    return spans


def _commands(unit: str) -> list[str]:
    """The commands a unit shows: each line of a fenced block, a line that ends in a backslash joined to the next,
    or each inline code span of a paragraph."""
    if _FENCE_MARK.match(unit):
        lines = re.sub(r"\\\n[ \t]*", " ", unit).split("\n")[1:-1]
        return [line.strip() for line in lines if line.strip()]
    return _code_spans(unit)


def _segments(command: str) -> list[list[str]]:
    """The words of each simple command of a command, a placeholder in angle brackets kept as one word."""
    words = re.sub(r"<[^<>\n]*>", lambda match: match.group(0).replace(" ", "_"), command).split()
    segments: list[list[str]] = [[]]
    for word in words:
        if word in _SEPARATORS:
            segments.append([])
        else:
            segments[-1].append(word)
    return segments


def _uv_options(bare: list[str], at: int) -> list[str] | None:
    """The options between `uv run` and the word at `at`, when a `uv run` in `bare` starts it; else None."""
    for start in range(at - 2, -1, -1):
        if bare[start] == "uv" and bare[start + 1] == "run":
            options = bare[start + 2:at]
            takes = False
            for option in options:
                if takes:
                    takes = False
                    continue
                if not option.startswith("-"):
                    return None
                takes = option in _OPTION_ARGS
            return options
    return None


def _segment_problems(words: list[str], context: str, names, page: bool, fenced: bool = False) -> list[str]:
    """What is wrong with how one simple command starts a kernel script or a hook, read with the text around it;
    `fenced` when the command is a line of a fenced block."""
    raw = [word.strip("\"(),;:`{}") for word in words]
    bare = [word.strip("'") for word in raw]
    shown = " ".join(words)
    problems = []
    started = False
    for at, path in enumerate(bare):
        name = path.rpartition("/")[2]
        if not name.endswith(".py"):
            continue
        options = _uv_options(bare, at)
        if "/hooks/" in path or path.startswith("hooks/"):
            started = started or options is not None
            if not page or not raw[:at] or raw[:at] == _HOOK_HEAD:
                continue
            if options is None:
                problems.append(f"hook-command: neither the form the launch arms nor 8.0.0's: {shown}")
            elif not _UNPINNED.search(context):
                problems.append(f"hook-command: 8.0.0's form not said to be for an unpinned repository: {shown}")
            continue
        if name not in names:
            started = started or options is not None
            continue
        started = started or options is not None
        head = bare[:at]
        if options is not None:
            if not path.endswith("/scripts/" + name):
                problems.append(f"uv-run-call: the script without its folder: {shown}")
            if name == _REARM:
                if options != ["--no-config"]:
                    problems.append(f"uv-run-call: the recovery command not as `uv run --no-config`: {shown}")
                elif not _TERMINAL.search(context):
                    problems.append(f"uv-run-call: the recovery command not typed in a terminal: {shown}")
            elif options:
                problems.append(f"uv-run-call: with options: {shown}")
            elif fenced and "<start path>" in context:
                problems.append(f"uv-run-call: a fenced call beside text that gives its start path: {shown}")
            elif not _FIRST_LAUNCH.search(context):
                problems.append(f"uv-run-call: not said to be the first launch: {shown}")
        elif head == _HEAD:
            if not path.endswith("/scripts/" + name):
                problems.append(f"kernel-form: the script without its folder: {shown}")
        elif "<start_path>" in head or (head and head[-1] in _FLAGS):
            problems.append(f"kernel-form: not the kernel start form: {shown}")
        elif any(_PYTHON_WORD.fullmatch(word) for word in head):
            problems.append(f"python-call: {shown}")
        elif not head and "/" in path and at + 1 < len(bare):
            problems.append(f"no-start-path: a call that names the script's path first: {shown}")
    # A hook command in 8.0.0's form that names its script by a placeholder: assignments, then `uv run`.
    if page and not started and "run" in bare:
        start = bare.index("run") - 1
        before = bare[:start]
        if start > 0 and bare[start] == "uv" and all(word == "<env>" or _ASSIGNMENT.match(word) for word in before):
            if not _UNPINNED.search(context):
                problems.append(f"hook-command: 8.0.0's form not said to be for an unpinned repository: {shown}")
    return problems


def _prose_problems(text: str, names, page: bool) -> list[str]:
    """What is wrong with the kernel calls a text shows: on every text, a kernel script started other than in the
    kernel start form, but the first launch said to be that and `rearm.py` typed in a terminal; on a page, also a
    hook command, or a sentence on how the hooks or the scripts run, in 8.0.0's form and not said to be for a
    repository no 9.0.0 launch has pinned, and a kernel start form whose start path the page does not place."""
    problems = []
    for unit, context in _units(text):
        fenced = bool(_FENCE_MARK.match(unit))
        for command in _commands(unit):
            for words in _segments(command):
                problems += _segment_problems(words, context, names, page, fenced)
        if not page:
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", " ".join(unit.split())):
            if _HOOKS_THROUGH_UV.search(sentence) and not _UNPINNED.search(context):
                problems.append(f"hooks-run-through-uv: {sentence[:240]}")
            names_scripts = re.search(r"\bscripts\b", sentence) or any(name in sentence for name in names)
            if "uv run" in _code_spans(sentence) and names_scripts \
                    and not (_UNPINNED.search(context) or _FIRST_LAUNCH.search(context)):
                problems.append(f"scripts-beside-uv-run: {sentence[:240]}")
    if page and _KERNEL_FORM.search(text) and not _START_SAID.search(text):
        problems.append("start-path-unsaid: the page shows the kernel start form and not where its start path comes from")
    return problems


# Each seeded case: whether it is read as a page, its text, and the problem the check must report.
_PROSE_SEEDS = {
    "seeded-a-uv-run-call-outside-the-first-launch": (
        False,
        "Run it:\n\n```\nuv run {skill-root}/scripts/gate_eval.py --story 61-1-sample-story\n```\n",
        "uv-run-call: not said to be the first launch",
    ),
    "seeded-a-fenced-uv-run-call-beside-its-start-path": (
        False,
        "Run it, `<start path>` being the start path preflight prints, or `uv run` before the first launch:\n\n"
        "```\nuv run {skill-root}/scripts/gate_eval.py --story 61-1-sample-story\n```\n",
        "uv-run-call: a fenced call beside text that gives its start path",
    ),
    "seeded-a-first-launch-call-with-an-option": (
        False,
        "At the first launch, run `uv run --no-project {skill-root}/scripts/preflight_check.py --project-root .`.\n",
        "uv-run-call: with options",
    ),
    "seeded-a-first-launch-call-naming-the-script-alone": (
        False,
        "At the first launch, run `uv run preflight_check.py --project-root .`.\n",
        "uv-run-call: the script without its folder",
    ),
    "seeded-a-first-launch-call-from-another-folder": (
        False,
        "At the first launch, run `uv run {skill-root}/lib/preflight_check.py --project-root .`.\n",
        "uv-run-call: the script without its folder",
    ),
    "seeded-the-recovery-command-naming-the-script-alone": (
        False,
        "Type `uv run --no-config rearm.py` in a terminal.\n",
        "uv-run-call: the script without its folder",
    ),
    "seeded-the-recovery-command-without-no-config": (
        False,
        "Type `uv run {skill-root}/scripts/rearm.py` in a terminal.\n",
        "uv-run-call: the recovery command not as",
    ),
    "seeded-the-recovery-command-not-typed-in-a-terminal": (
        False,
        "Run `uv run --no-config {skill-root}/scripts/rearm.py` from the session.\n",
        "uv-run-call: the recovery command not typed in a terminal",
    ),
    "seeded-a-python-call": (
        False,
        "Run `python3 {skill-root}/scripts/gate_eval.py --story 61-1-sample-story`.\n",
        "python-call",
    ),
    "seeded-another-interpreter-before-the-kernel-flags": (
        False,
        "Run `python3.11 -I -S -B {skill-root}/scripts/gate_eval.py --story 61-1-sample-story`.\n",
        "kernel-form: not the kernel start form",
    ),
    "seeded-a-kernel-flag-left-out": (
        False,
        "Run `<start path> -I -B {skill-root}/scripts/gate_eval.py --story 61-1-sample-story`.\n",
        "kernel-form: not the kernel start form",
    ),
    "seeded-an-assignment-before-the-start-path": (
        False,
        "Run `ULTRACODE_STORY_ID=61-1 <start path> -I -S -B {skill-root}/scripts/gate_eval.py`.\n",
        "kernel-form: not the kernel start form",
    ),
    "seeded-a-kernel-call-naming-the-script-alone": (
        False,
        "Run `<start path> -I -S -B gate_eval.py --story 61-1-sample-story`.\n",
        "kernel-form: the script without its folder",
    ),
    "seeded-a-call-with-no-start-path": (
        False,
        "Run `{skill-root}/scripts/gate_eval.py --story 61-1-sample-story`.\n",
        "no-start-path",
    ),
    "seeded-an-8-0-0-hook-command-not-said-to-be-that": (
        True,
        "The guard's item: `{\"type\": \"command\", \"command\": \"<env> uv run '{skill-root}/scripts/hooks/"
        "guard_pretooluse.py'\"}`.\n",
        "hook-command: 8.0.0's form",
    ),
    "seeded-an-env-prefixed-hook-command-not-said-to-be-that": (
        True,
        "Quote each value: `KEY='value' uv run '<path>'`.\n",
        "hook-command: 8.0.0's form",
    ),
    "seeded-a-hook-command-in-neither-form": (
        True,
        "The guard's command: `'<start path>' -I -B '<skill-root>/scripts/hooks/guard_pretooluse.py' "
        "'<common dir>'`.\n",
        "hook-command: neither",
    ),
    "seeded-a-qualifier-two-paragraphs-away": (
        True,
        "On a repository no 9.0.0 launch has pinned, the hooks are 8.0.0's.\n\nA sample paragraph.\n\n"
        "The guard's item: `<env> uv run '{skill-root}/scripts/hooks/guard_pretooluse.py'`.\n",
        "hook-command: 8.0.0's form",
    ),
    "seeded-hooks-said-to-run-through-uv": (
        True,
        "The hooks run, via `uv run`, two programs shipped inside the skill.\n",
        "hooks-run-through-uv",
    ),
    "seeded-hooks-said-to-be-started-by-uv": (
        True,
        "The hooks are started by `uv`, which reads each script's inline metadata.\n",
        "hooks-run-through-uv",
    ),
    "seeded-the-guard-said-to-be-launched-using-uv": (
        True,
        "The guard is launched using uv on every tool call.\n",
        "hooks-run-through-uv",
    ),
    "seeded-uv-run-said-to-start-the-hooks": (
        True,
        "`uv run` starts both hooks from the skill's folder.\n",
        "hooks-run-through-uv",
    ),
    "seeded-scripts-named-beside-a-uv-run-that-starts-none": (
        True,
        "Let the recall scripts' `uv run` calls through your permission mode.\n",
        "scripts-beside-uv-run",
    ),
    "seeded-a-kernel-call-with-no-word-on-its-start-path": (
        True,
        "Run `<start path> -I -S -B {skill-root}/scripts/gate_eval.py --story 61-1-sample-story`.\n",
        "start-path-unsaid",
    ),
}


def _copied(tmp_path: Path, text: str, name: str = "seeded.md") -> str:
    """`text` written to a file in the test's temporary folder and read back, as a seeded copy is."""
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path.read_text(encoding="utf-8")


@pytest.mark.parametrize("case", ["stage-prose", *_THREE_SKILLS, *_PAGES, *_PROSE_SEEDS])
def test_no_uv_run_kernel_calls(case, tmp_path):
    names = _kernel_scripts()
    assert _REARM in names and "preflight_check.py" in names, names
    if case in _PROSE_SEEDS:
        page, text, expect = _PROSE_SEEDS[case]
        problems = _prose_problems(_copied(tmp_path, text), names, page)
        assert any(problem.startswith(expect) for problem in problems), problems
        return
    if case == "stage-prose":
        files = [_SKILL_MD, *sorted((_SKILL_ROOT / "references").glob("*.md"))]
        assert _SKILL_ROOT / "references" / "ingest-and-scope.md" in files
        page = False
    elif case in _THREE_SKILLS:
        files, page = [_REPO / "skills" / case / "SKILL.md"], False
    else:
        files, page = [_REPO / case], True
    problems = [
        f"{path.relative_to(_REPO)}: {problem}"
        for path in files
        for problem in _prose_problems(path.read_text(encoding="utf-8"), names, page)
    ]
    assert problems == []


# ---------------------------------------------------------------------------
# Where a session reads the start path
# ---------------------------------------------------------------------------

# The clauses of the instruction, each in the one paragraph or list item that holds them all.
_READ_CLAUSES = (
    "Before your first kernel call",
    "the first word of UCG's guard hook command",
    ".claude/settings.local.json`",
    "its single quotes removed as a shell splits words",
    "write it in every kernel call exactly as preflight prints the quoted form",
    "When that command is absent or in 8.0.0's form",
    "use the first-launch form",
    "refuses the first-launch form because a launch pinned the repository",
    "take the start path from the command its refusal prints and use the kernel start form",
    "UCG's hooks are then not armed",
    "typed by the operator in a terminal outside the session, puts them back",
)


def _first_launch_span(unit: str) -> bool:
    """Whether the unit shows the first-launch form: `uv run`, then a script's path under `scripts/`."""
    return any(re.fullmatch(r"uv run \S+/scripts/\S+\.py", span) for span in _code_spans(unit))


def _read_problems(text: str, names) -> list[str]:
    """What the instruction on reading the start path lacks in `text`, or where it stands too late."""
    units = [unit for unit, _ in _units(text) if "the first word of UCG's guard hook command" in unit]
    if not units:
        return ["no paragraph says where the start path is read"]
    unit = units[0]
    flat = " ".join(unit.split())
    problems = [f"missing: {clause}" for clause in _READ_CLAUSES if clause not in flat]
    if not _first_launch_span(unit):
        problems.append("missing: the first-launch form's command")
    if not any(re.fullmatch(r"uv run --no-config \S+/scripts/rearm\.py", span) for span in _code_spans(unit)):
        problems.append("missing: the command that puts the hooks back, rearm.py under `uv run --no-config`")
    calls = re.compile(r"(?:<start path> -I -S -B |uv run )\S*/scripts/(?:%s)" % "|".join(map(re.escape, names)))
    first = calls.search(text)
    if first is None or text.index(unit) > first.start():
        problems.append("the instruction stands after the first kernel call")
    return problems


def _stage_prose_text() -> str:
    """The stage prose, in the order a run reads it: `SKILL.md`, then the stage files by stage."""
    order = ("ingest-and-scope", "preflight", "define-done", "execute", "gate", "finalize", "health-check")
    files = [_SKILL_MD, *(_SKILL_ROOT / "references" / f"{stage}.md" for stage in order)]
    assert sorted(files[1:]) == sorted((_SKILL_ROOT / "references").glob("*.md"))
    return "\n\n".join(path.read_text(encoding="utf-8") for path in files)


def _instruction_unit(text: str) -> str:
    units = [unit for unit, _ in _units(text) if "the first word of UCG's guard hook command" in unit]
    assert units, "the stage prose says nowhere where the start path is read"
    return units[0]


def _without(text: str, old: str, new: str = "") -> str:
    """`text` with the one occurrence of `old` inside the instruction replaced by `new`."""
    unit = _instruction_unit(text)
    assert unit.count(old) == 1, old
    return text.replace(unit, unit.replace(old, new), 1)


def _moved_after_the_first_call(text: str) -> str:
    unit = _instruction_unit(text)
    return text.replace(unit, "", 1) + "\n\n" + unit + "\n"


_READ_SEEDS = {
    "seeded-no-word-on-reading-it-before-the-first-kernel-call": lambda t: _without(
        t, "Before your first kernel call", "At some point"
    ),
    "seeded-the-start-path-read-from-another-word": lambda t: _without(
        t, "the first word of UCG's guard hook command", "the last word of UCG's guard hook command"
    ),
    "seeded-another-settings-file": lambda t: _without(t, ".claude/settings.local.json`", ".claude/settings.json`"),
    "seeded-the-single-quotes-kept": lambda t: _without(t, "its single quotes removed as a shell splits words", "as it stands"),
    "seeded-the-quoted-form-not-written": lambda t: _without(
        t, "write it in every kernel call exactly as preflight prints the quoted form", "write it in every kernel call"
    ),
    "seeded-no-first-launch-form-for-an-absent-command": lambda t: _without(
        t, "When that command is absent or in 8.0.0's form", "When that command is in 8.0.0's form"
    ),
    "seeded-no-first-launch-form": lambda t: _without(t, "use the first-launch form", "stop"),
    "seeded-the-first-launch-form-with-no-command": lambda t: _without(t, "`uv run {skill-root}/", "`{skill-root}/"),
    "seeded-the-instruction-after-the-first-kernel-call": _moved_after_the_first_call,
    "seeded-no-start-path-from-a-refusal-on-a-pinned-repository": lambda t: _without(
        t, "take the start path from the command its refusal prints", "stop at the refusal"
    ),
    "seeded-no-command-that-puts-the-hooks-back": lambda t: _without(t, "/scripts/rearm.py`", "/scripts/preflight_check.py`"),
    "seeded-the-hooks-put-back-from-inside-the-session": lambda t: _without(
        t, "typed by the operator in a terminal outside the session, puts them back", "run in the session, puts them back"
    ),
}
# A seeded case on a skill's own text: the clause on a pinned repository's refusal taken out of that skill alone.
_SKILL_SEED = "seeded-a-skill-whose-own-text-lacks-the-pinned-refusal-clause"


@pytest.mark.parametrize("case", ["stage-prose", *_THREE_SKILLS, *_READ_SEEDS, _SKILL_SEED])
def test_start_path_read_from_hook_command(case, tmp_path):
    names = _kernel_scripts()
    if case in _READ_SEEDS:
        seeded = _copied(tmp_path, _READ_SEEDS[case](_stage_prose_text()))
        assert _read_problems(seeded, names), case
        return
    if case == _SKILL_SEED:
        own = (_REPO / "skills" / "ucg-resolve" / "SKILL.md").read_text(encoding="utf-8")
        unit = _instruction_unit(own)
        clause = next(line for line in unit.splitlines() if "take the start path from the" in line)
        seeded = _copied(tmp_path, own.replace(unit, unit.replace(clause, "  stop at the refusal;"), 1))
        assert _read_problems(seeded, names), case
        return
    if case == "stage-prose":
        text = _stage_prose_text()
    else:
        text = (_REPO / "skills" / case / "SKILL.md").read_text(encoding="utf-8")
    assert _read_problems(text, names) == []


# ---------------------------------------------------------------------------
# The kernel start form named beside `uv run`, where a sentence named `uv run` or the environment alone
# ---------------------------------------------------------------------------

# Each sentence: its file, a phrase that finds the sentence's unit, the clauses it holds, and the words it held before
# it named the kernel start form, which its seeded case puts back.
_BESIDE = {
    "gate-dependency-link-script": (
        "skills/ultracode-goal/references/gate.md",
        "Never a bare `ln -s`",
        (
            "where the script runs under the allow rule of the kernel start form for its start path",
            "`Bash(<start path> -I -S -B:*)`",
            "before a launch pins the repository, under the allowlisted `uv run`",
        ),
        (
            "where the script runs under the allow rule of the kernel start form for its start path, "
            "`Bash(<start path> -I -S -B:*)`, or, before a launch pins the repository, under the allowlisted `uv run`.",
            "where the script runs under the allowlisted `uv run`.",
        ),
    ),
    "execute-re-assertion-sweep": (
        "skills/ultracode-goal/references/execute.md",
        "The re-assertion sweep is one script call",
        (
            "`uv run` and its script, with the five injected hook env vars",
            "on a repository a 9.0.0 launch pinned, into the kernel start form that launch armed",
            "the recorded start path, `-I -S -B`, the hook and the repository's common dir, no env var asked",
        ),
        (
            "`uv run` and its script, with the five injected hook env vars, or, on a repository a 9.0.0 launch pinned, "
            "into the kernel start form that launch armed (the recorded start path, `-I -S -B`, the hook and the "
            "repository's common dir, no env var asked),",
            "`uv run` and its script, the five injected hook env vars,",
        ),
    ),
    "security-invariant-5-opening": (
        "SECURITY.md",
        "5. when the guard is armed",
        (
            "5. when the guard is armed and knows TEA's test-artifacts root",
            "on a repository a 9.0.0 launch pinned and whose UCG hooks start in the kernel start form, from the segment "
            "record that launch wrote",
            "where they start through `uv run`, from `ULTRACODE_TEST_ARTIFACTS` in its environment",
        ),
        (
            "5. when the guard is armed and knows TEA's test-artifacts root (on a repository a 9.0.0 launch pinned and "
            "whose UCG hooks start in the kernel start form, from the segment record that launch wrote; where they start "
            "through `uv run`, from `ULTRACODE_TEST_ARTIFACTS` in its environment),",
            "5. when the guard is armed with `ULTRACODE_TEST_ARTIFACTS`,",
        ),
    ),
    "preflight-stop-hook-values": (
        "skills/ultracode-goal/references/preflight.md",
        "**Inject the hook env from the resolved scalars.**",
        (
            "the Epic branch prefix there, and the Stop hook the implementation-artifacts folder and its turn ceiling, "
            "`max_turns_per_story`.",
        ),
        (
            "the Epic branch prefix there, and the Stop hook the implementation-artifacts folder and its turn ceiling, "
            "`max_turns_per_story`.",
            "the Epic branch prefix there.",
        ),
    ),
    "execute-heartbeat-ceiling": (
        "skills/ultracode-goal/references/execute.md",
        "`budget_used` has exactly two sub-keys and no third",
        (
            "the same value preflight already injects into the hook environment where UCG's hooks start through `uv run`",
            "the one the segment record holds that a 9.0.0 launch wrote from that resolved value",
            "from which the Stop hook takes its ceiling on a repository that launch pinned and whose UCG hooks start in "
            "the kernel start form",
        ),
        (
            "the same value preflight already injects into the hook environment where UCG's hooks start through `uv run`, "
            "and the one the segment record holds that a 9.0.0 launch wrote from that resolved value, from which the "
            "Stop hook takes its ceiling on a repository that launch pinned and whose UCG hooks start in the kernel "
            "start form",
            "the same value preflight already injects into the hook environment",
        ),
    ),
    "execute-heartbeat-ceiling-changed-since": (
        "skills/ultracode-goal/references/execute.md",
        "`budget_used` has exactly two sub-keys and no third",
        (
            "There the hook keeps the ceiling the last segment launch recorded, so a value changed since reaches it at "
            "the next launch, and until then the two numbers can differ.",
        ),
        (
            ". There the hook keeps the ceiling the last segment launch recorded, so a value changed since reaches it at "
            "the next launch, and until then the two numbers can differ.",
            ", so the number reported here and the number the hook records its turns beside cannot drift apart.",
        ),
    ),
    "troubleshooting-stop-hook-values": (
        "docs/troubleshooting.md",
        "**A `customize.toml` override that silently no-ops.**",
        (
            "and the Stop hook takes the implementation-artifacts folder and its turn ceiling, `max_turns_per_story`, "
            "from the same record.",
        ),
        (
            ", and the Stop hook takes the implementation-artifacts folder and its turn ceiling, `max_turns_per_story`, "
            "from the same record.",
            ".",
        ),
    ),
    "architecture-stop-hook-values": (
        "docs/architecture.md",
        "the hook command holds no environment assignment",
        (
            "the Epic branch prefix from there, and the Stop hook the implementation-artifacts folder and its turn "
            "ceiling, `max_turns_per_story`.",
        ),
        (
            "from there, and the Stop hook the implementation-artifacts folder and its turn ceiling, "
            "`max_turns_per_story`.",
            "from there.",
        ),
    ),
    "architecture-budget-override": (
        "docs/architecture.md",
        "Merge semantics: **scalars override**",
        (
            "on a repository a 9.0.0 launch pinned a branch override reaches the guard, and a budget override the Stop "
            "hook, through the segment record the launch writes",
        ),
        ("a branch override reaches the guard, and a budget override the Stop hook,", "a branch override reaches the guard"),
    ),
    "architecture-three-ways": (
        "docs/architecture.md",
        "The three TOML layers merge once",
        ("on a repository a 9.0.0 launch pinned the guard reads the branch value and the Stop hook the budget value",),
        ("the guard reads the branch value and the Stop hook the budget value", "the guard reads it"),
    ),
    "architecture-diagram": (
        "docs/architecture.md",
        "flowchart LR BASE",
        ('SEG -->|"read on a pinned repository"| GUARD["PreToolUse guard and Stop hook in the kernel start form"]',),
        ("PreToolUse guard and Stop hook in the kernel start form", "PreToolUse guard in the kernel start form"),
    ),
}


def _beside_problems(text: str, anchor: str, clauses: tuple[str, ...]) -> list[str]:
    """Each clause the unit that holds `anchor` in `text` lacks, its line breaks read as spaces."""
    units = [" ".join(unit.split()) for unit, _ in _units(text) if anchor in " ".join(unit.split())]
    if not units:
        return [f"no unit holds {anchor!r}"]
    return [f"missing: {clause}" for clause in clauses if clause not in units[0]]


_BESIDE_SEEDS = {f"seeded-{name}-as-it-was": name for name in _BESIDE}


@pytest.mark.parametrize("case", [*_BESIDE, *_BESIDE_SEEDS])
def test_kernel_form_named_beside_uv_run(case, tmp_path):
    name = _BESIDE_SEEDS.get(case, case)
    path, anchor, clauses, (now, before) = _BESIDE[name]
    text = (_REPO / path).read_text(encoding="utf-8")
    if case in _BESIDE_SEEDS:
        flat = " ".join(text.split())
        assert flat.count(now) == 1, now
        seeded = _copied(tmp_path, flat.replace(now, before))
        assert _beside_problems(seeded, anchor, clauses), case
        return
    assert _beside_problems(text, anchor, clauses) == []


# ---------------------------------------------------------------------------
# The operating tips' check of a sequencing change
# ---------------------------------------------------------------------------

_TIPS = _REPO / "docs" / "operating-tips.md"
_TIPS_BULLET = "- **Verify a sequencing change by asking the driver, not by reading the file.**"
# The snippet the page showed before, which imports the driver's own functions.
_OLD_SNIPPET = (
    "\n  ```bash\n  python3 - <<'PY'\n  import sys, pathlib\n"
    "  sys.path.insert(0, \".claude/skills/ultracode-goal/scripts\")\n  import preflight_check, drive_epic\n"
    "  print(drive_epic.pending_ids([])[:3])\n  PY\n  ```\n"
)


def _tips_bullet(text: str) -> str:
    """The bullet that checks a sequencing change, up to the next bullet of its list."""
    start = text.index(_TIPS_BULLET)
    end = text.find("\n- **", start + 1)
    return text[start:] if end < 0 else text[start:end]


def _snippet_problems(bullet: str) -> list[str]:
    problems = []
    if re.search(r"\bpython3?\s+-(?:\s|$)", bullet) or "import drive_epic" in bullet or "sys.path.insert" in bullet:
        problems.append("the bullet holds a python3 - snippet")
    kernel = [
        words
        for unit, _ in _units(bullet)
        for command in _commands(unit)
        for words in _segments(command)
        if words[:4] == _HEAD and len(words) > 4 and words[4].strip("'").endswith("/scripts/drive_epic.py")
    ]
    if not kernel:
        problems.append("the bullet shows no kernel-form command of the driver")
    return problems


def _tips_with(old: str, new: str) -> str:
    bullet = _tips_bullet(_TIPS.read_text(encoding="utf-8"))
    assert old in bullet, old
    return bullet.replace(old, new)


_TIPS_SEEDS = {
    "seeded-the-python3-snippet-put-back": lambda: _tips_bullet(_TIPS.read_text(encoding="utf-8")) + _OLD_SNIPPET,
    "seeded-the-command-in-the-first-launch-form": lambda: _tips_with("<start path> -I -S -B ", "uv run "),
    "seeded-no-command": lambda: _tips_with("<start path> -I -S -B ", "the driver at "),
}


@pytest.mark.parametrize("case", ["operating-tips", *_TIPS_SEEDS])
def test_operating_tips_snippet(case, tmp_path):
    if case in _TIPS_SEEDS:
        assert _snippet_problems(_copied(tmp_path, _TIPS_SEEDS[case]())), case
        return
    text = _TIPS.read_text(encoding="utf-8")
    assert "python3 -" not in text
    assert _snippet_problems(_tips_bullet(text)) == []


# ---------------------------------------------------------------------------
# The skills' section on native Windows
# ---------------------------------------------------------------------------

_FOUR_SKILLS = ("ultracode-goal", "ucg-formalize", "ucg-resolve", "ucg-status")
_STOPS = ("calls no tool", "prints the refusal", "and stops")
_WAY_OUT = (
    "UCG's hook entries in the local settings file cannot start on this machine",
    "remove them by hand outside the session",
    "install Git for Windows and start a new session",
    "installing 8.x again does not remove them",
)
_SCRIPTS_HOLD = "the kernel scripts hold the stop"


def _refusal_words() -> tuple[str, str]:
    """The refusal and the launch's added sentence, as `lib/native_windows.py` holds them."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("ucg_native_windows_words", _SCRIPTS / "lib" / "native_windows.py")
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module.REFUSAL, module.LAUNCH_SENTENCE


def _section(text: str, title: str) -> tuple[int, str] | None:
    """The offset and text of the `## ` section whose heading holds `title`, up to the next `## ` heading."""
    match = re.search(r"^## [^\n]*" + re.escape(title) + r"[^\n]*$", text, re.MULTILINE)
    if match is None:
        return None
    end = re.compile(r"^## ", re.MULTILINE).search(text, match.end())
    return match.start(), text[match.start():end.start() if end else len(text)]


def _unmarked(text: str) -> str:
    """`text` on one line, with a quote's markers, and the markup of a link or of an address in angle brackets,
    taken off."""
    text = re.sub(r"^\s*>\s?", "", text, flags=re.MULTILINE)
    text = re.sub(r"\[[^\]]*\]\((https?://[^)\s]+)\)", r"\1", text)
    text = re.sub(r"<(https?://[^>\s]+)>", r"\1", text)
    return " ".join(text.split())


def _windows_problems(text: str, launch: bool) -> list[str]:
    refusal, sentence = _refusal_words()
    found = _section(text, "Native Windows")
    activation = re.search(r"^## On Activation\s*$", text, re.MULTILINE)
    if found is None:
        return ["no section of its own on native Windows"]
    at, section = found
    problems = []
    if activation is None or at > activation.start():
        problems.append("the section stands below the first step")
    flat = _unmarked(section)
    problems += [f"missing: {clause}" for clause in (*_STOPS, *_WAY_OUT, _SCRIPTS_HOLD) if clause not in flat]
    words = f"{refusal} {sentence}" if launch else refusal
    if words not in flat:
        problems.append("the refusal's words differ from lib/native_windows.py's")
    return problems


def _goal_skill_with(old: str, new: str) -> str:
    text = (_REPO / "skills" / "ultracode-goal" / "SKILL.md").read_text(encoding="utf-8")
    found = _section(text, "Native Windows")
    assert found is not None
    section = found[1]
    assert section.count(old) == 1, old
    return text.replace(section, section.replace(old, new), 1)


def _goal_section_moved_below_activation() -> str:
    text = (_REPO / "skills" / "ultracode-goal" / "SKILL.md").read_text(encoding="utf-8")
    found = _section(text, "Native Windows")
    assert found is not None
    rest = text.replace(found[1], "", 1)
    return rest.rstrip("\n") + "\n\n" + found[1]


_TRACKER = "https://github.com/armelhbobdad/bmad-module-ultracode-goal/issues"

_WINDOWS_SEEDS = {
    "seeded-a-word-of-the-refusal-changed": lambda: _goal_skill_with(
        "because nobody could try it there", "because nobody tried it there"
    ),
    "seeded-the-tracker-address-left-out": lambda: _goal_skill_with(f"<{_TRACKER}>", "the tracker"),
    "seeded-the-launch-sentence-left-out": lambda: _goal_skill_with(" Where UCG's folders are committed", " Where folders are"),
    "seeded-no-word-that-it-calls-no-tool": lambda: _goal_skill_with("calls no tool", "calls few tools"),
    "seeded-no-word-that-it-prints-the-refusal": lambda: _goal_skill_with("prints the refusal", "prints a note"),
    "seeded-no-word-that-it-stops": lambda: _goal_skill_with("and stops", "and goes on"),
    "seeded-no-word-that-the-hook-entries-cannot-start": lambda: _goal_skill_with(
        "cannot start on this machine", "may start"
    ),
    "seeded-no-word-on-removing-them-by-hand": lambda: _goal_skill_with(
        "remove them by hand outside the session", "leave them"
    ),
    "seeded-no-word-on-git-for-windows": lambda: _goal_skill_with(
        "install Git for Windows and start a new session", "wait"
    ),
    "seeded-no-word-that-8-x-again-removes-nothing": lambda: _goal_skill_with(
        "installing 8.x again does not remove them", "installing 8.x again removes them"
    ),
    "seeded-no-word-that-the-scripts-hold-the-stop": lambda: _goal_skill_with(_SCRIPTS_HOLD, "the text holds the stop"),
    "seeded-the-section-below-the-first-step": _goal_section_moved_below_activation,
    "seeded-the-text-in-another-section": lambda: _goal_skill_with("## Native Windows", "### On native Windows"),
}


@pytest.mark.parametrize("case", [*_FOUR_SKILLS, "tracker-address-as-a-markdown-link", *_WINDOWS_SEEDS])
def test_skills_state_native_windows_refusal(case, tmp_path):
    if case in _WINDOWS_SEEDS:
        assert _windows_problems(_copied(tmp_path, _WINDOWS_SEEDS[case]()), launch=True), case
        return
    if case == "tracker-address-as-a-markdown-link":
        text = _copied(tmp_path, _goal_skill_with(f"<{_TRACKER}>", f"[{_TRACKER}]({_TRACKER})"))
        assert _windows_problems(text, launch=True) == []
        return
    text = (_REPO / "skills" / case / "SKILL.md").read_text(encoding="utf-8")
    assert _windows_problems(text, launch=case == "ultracode-goal") == []


# ---------------------------------------------------------------------------
# The spelling of a path in the public text
# ---------------------------------------------------------------------------

# Two clauses as a change fragment once read them, each saying `shlex.quote` alone.
_SHLEX_ALONE = (
    "The commands UCG's kernel scripts print for the operator now use the kernel start form, each path written as "
    "`shlex.quote` writes it: bare when it holds only characters a shell reads as they are, else in single quotes.",
    "Preflight's JSON now holds `start_path_quoted`, the same path as `shlex.quote` writes it: the path a "
    "kernel-script call names.",
)


def _public_texts() -> dict[str, str]:
    """The change fragments, the pages under `docs/`, `SECURITY.md`, the stage prose and the skills' `SKILL.md`, by
    their path from the repository's root."""
    paths = [
        *sorted((_REPO / "changes").glob("*.yaml")),
        *sorted((_REPO / "docs").glob("*.md")),
        _REPO / "SECURITY.md",
        *sorted((_SKILL_ROOT / "references").glob("*.md")),
        *sorted((_REPO / "skills").glob("*/SKILL.md")),
    ]
    return {str(path.relative_to(_REPO)): path.read_text(encoding="utf-8") for path in paths}


def _shlex_alone(text: str) -> list[str]:
    """Each sentence of `text` that names `shlex.quote` and not the empty quote pair beside it."""
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z`])", text)
    return [sentence for sentence in sentences if "shlex.quote" in sentence and "quote pair" not in sentence]


@pytest.mark.parametrize("case", ["the-public-text", *(f"seeded-clause-{index}" for index in range(len(_SHLEX_ALONE)))])
def test_public_text_names_the_quote_pair_beside_shlex_quote(case):
    if case.startswith("seeded"):
        clause = _SHLEX_ALONE[int(case.rpartition("-")[2])]
        assert _shlex_alone(clause) == [clause]
        return
    texts = _public_texts()
    assert any("shlex.quote" in text for text in texts.values()), "no public text names shlex.quote: the check reads nothing"
    found = {name: _shlex_alone(text) for name, text in texts.items()}
    assert {name: sentences for name, sentences in found.items() if sentences} == {}
