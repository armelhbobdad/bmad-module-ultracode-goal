#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the guard's kernel-form rules on a repository a segment launch pinned.

Armed in the kernel start form on such a repository, the guard lets a tool
call run a top-level kernel script only in the kernel start form, the whole
command one simple command: the recorded start path, `-I -S -B`, the script's
path in the skill's scripts folder, then its arguments. It refuses a call that
runs one in any other form, and a call that runs a script under
`scripts/hooks/`, each with a rule id of the kernel-form class.

- `test_other_forms_denied`: a call that runs a kernel script in another form
  is refused: the script path alone, another interpreter word or path, `uv
  run`, an environment assignment, a pipeline, a subshell, a second
  statement, a function definition, rebinding text, an exec wrapper (`env`,
  `exec`, `command`, `nohup`, `timeout`, `xargs`), a `sh -c`, `bash -c`,
  `eval` or `source` payload, and the kernel start form followed by text bash
  reads as a second statement or an expansion (a statement behind a quote or
  a line continuation inside a `#` comment, behind an ANSI-C quote, behind a
  file separator on a line of its own, an assignment double-quoted in a
  `${...}` substring offset), each with the script under a plain folder and
  under a folder that holds a space (in single quotes and with a backslash
  before the space), both for the skill's own scripts and for the
  `_bmad/ucg/ultracode-goal/scripts/` copy; and the script given by a
  relative spelling (relative to the working folder, its bare name from the
  scripts folder, relative to the folder a `cd` earlier in the command
  changes to).
- `test_kernel_form_twin`: a copy of the guard with the kernel-form rule
  taken out lets `uv run <kernel script>` through, and the check above fails
  for it, where it holds for the copy as it was.
- `test_deny_prints_accepted_command`: the kernel-form deny prints the
  accepted command (for `rearm.py`, the `uv run --no-config` command the
  operator types in a terminal outside the session, and no kernel start form
  of it), the start path and the script's path as `shlex.quote`
  writes them, with plain paths and with a start path and a skill root that
  hold a space, and the guard lets that command through; the store deny under
  a run latch names the kernel start form, with the start path and the paths
  of both recall scripts in place.
- `test_a_deny_a_message_meets_names_the_file_way_out`: a pull request's
  body that names a record, the run latch or the recall store in a quoted
  heredoc, or runs a kernel script in a backquote substitution, is refused,
  and the deny names the way out for a message: write it with the Write tool
  and pass the file (`git commit -F <file>`, `gh pr create --body-file
  <file>`).
- `test_exact_form_allowed`: the exact form is let through, written bare,
  with its plain paths in single quotes, with paths that hold a space and
  with one that holds a single quote; so is each recall call of the stage
  text in that form under a green latch whose store it names. Its case whose
  id starts with `seeded` reads a copy of the guard that denies the exact
  form, and reports it.
- `test_hooks_script_run_denied`: a call that runs a script under
  `scripts/hooks/` is refused, whatever its form.
- `test_hooks_script_twin`: a copy of the guard with that rule taken out lets
  the hook script run, and the check above fails for it.
- `test_hooks_script_deny_names_exit`: that deny names its rule id and the
  way out: Claude Code starts the hooks, and a test run exercises one.
- `test_install_time_scripts_allowed`: `merge_config.py`,
  `merge_customization.py` and `merge_help_csv.py` started with `uv run` are
  let through; its case whose id starts with `seeded` reads a copy of the
  guard that denies one, and reports it.
- `test_old_rules_without_a_pin_or_in_the_old_form`: on a repository with no
  pin witness, and with the guard started in 8.0.0's command form (no
  argument), `uv run` of a kernel script or of a hook script is let through;
  its case whose id starts with `seeded` reads a copy of the guard that
  denies a kernel script on any repository, and reports it.
- `test_command_reading`: the reading that finds a kernel script run, one
  case per way a command can name or run one (a module option, an
  assignment, a substitution, a brace, extglob or ANSI-C spelling, a glob in a
  folder that could be the scripts folder or in one that cannot, `find` with
  `-exec`, a command word that is a script, a glob or a variable, a pipe or a
  heredoc into a runner, quotes the shell reads otherwise than shlex, a line
  a pipe feeds a shell, a shell past an assignment, a redirection or a
  keyword, text bash runs past a case pattern, a comment, a heredoc body or a
  `<<` that is a shift, a substitution bash runs later, a payload four shells
  down, a wrapper that starts a later word, a brace list in the command word,
  a name xargs reads, a brace group past the cap), and the commands it finds
  running none (a read of the script, the test command, a heredoc written to
  a file, an install-time script, a commit message or a pull-request body
  with code spans, a quoted format, pattern or brace group, a word bash
  globs whole whose folder is no scripts folder).
- `test_a_copy_without_a_reading_misses_its_cases`: a copy of the guard that
  reads no line a pipe feeds a shell, and one that takes a segment's first
  word for its command word, each miss every case of that reading above.
- `test_exact_form_reading`: what the exact form admits (blanks between its
  words, quoted paths, an escaped space, a quoted argument the shell expands
  nothing of holding `; for`, `&& let`, `| read` or `((`, a single-quoted
  `$`, a line continuation outside single quotes) and what it does not (a
  substitution, rebinding text where the shell reads it, an operator, a
  redirection, an unbalanced quote, another start path, other flags, a
  script outside the scripts folder, an install-time script, and text bash
  reads otherwise than the reading of the exact form would: an assignment
  double-quoted in a `${...}` substring offset or subscript, a statement
  behind a quote or a line continuation in a `#` comment, an ANSI-C quote,
  one split by a line continuation, a here-string feeding `rearm.py` its
  word, an escaped `$`, a backslash right after a character past ASCII
  outside single quotes and an ASCII digit right after one, inside quotes or
  out, which bash in a double-byte locale reads into that character, and a
  file separator or a no-break space at either end, which `str.strip` takes
  for blanks and bash reads as a word).
- `test_exact_form_on_a_skill_root_with_a_non_ascii_name`: a script path
  holding a character past ASCII is one word written bare or quoted; under
  a skill root whose folder name also holds a glob character, the path
  written bare is refused and single-quoted it is read. Its case whose id
  starts with `seeded` reads a copy of the guard that admits glob
  characters bare, and the check reports it.
- `test_paths_through_a_link`: the guard reached through a link also takes
  the scripts and hook scripts of the folder the link leads to.
- `test_8_0_0_armed_first_launch_zero_denies`: on a fixture whose hooks 8.0.0
  armed (the hook command the 8.x install record holds, which starts the
  guard under `_bmad/ucg/ultracode-goal/scripts/hooks/` with `uv run`; once
  as the installer wrote it and once with the run's values assigned before
  it), the first 9.0.0 launch, started with `uv run`, is let through by that
  guard, runs and pins the repository, and the hooks it arms in the kernel
  start form start on the next tool call and let it through: no deny. Its
  case whose id starts with `seeded` arms a copy of the guard that denies a
  `uv run` call of a kernel script on every repository and in either form,
  and the check reports the deny.
- `test_no_pin_first_launch_zero_denies`: on a repository with no pin
  witness, the first launch, started with `uv run`, is let through by the
  guard in 8.0.0's command form and in the kernel start form, runs, and the
  hooks it arms start on the next tool call: no deny; once on the plain
  fixture, and once under a project folder that holds a space with its
  interpreter under a home folder that holds a space, PATH and uv's
  managed-Python folder being folders the test made, where the recorded start
  path holds the space. Its case whose id starts with `seeded` judges the
  launch with the copy of the guard the case above uses, and the check
  reports the deny.

A copy of the skill root holds a copy of the guard and links to the kernel
scripts; a mutated copy is built in a temporary folder. Every launch runs on
the shared launch fixture, `launch_repository` in `conftest.py`. Armed in the
kernel form, the guard takes the implementation-artifacts folder from the
segment record, so a test that needs it (the store deny, the recall calls)
launches with `--workflow-values` holding it. The guard is loaded in this
process only for the four tests of its readings, never started as the hook
there, and no other script of the kernel is loaded in it. Every name, key and
value is invented.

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
_GUARD = "guard_pretooluse.py"
_STOP_HOOK = "budget_stop.py"
_KERNEL_FLAGS = ("-I", "-S", "-B")
_SAMPLE_SCRIPT = "gate_eval.py"
_INSTALL_TIME = ("merge_config.py", "merge_customization.py", "merge_help_csv.py")
_BMAD_COPY = ("_bmad", "ucg", "ultracode-goal", "scripts")
_TIMEOUT = 180
# A rule id as the guard writes one in a deny reason.
_RULE_ID = re.compile(r"(?<![\w-])G-[a-z]+(?:-[a-z]+)*-[0-9]{2}(?![\w-])")
# The line of the guard a seeded copy adds its deny after: the command a Bash call runs, read from its input.
_COMMAND_READ = '    command = tool_input.get("command") or ""\n'
# The latch a run writes when its store is usable and recall is on: a green latch.
_RUN_ID = "sample-run"


def _git_helper():
    if str(_SCRIPTS / "tests") not in sys.path:
        sys.path.insert(0, str(_SCRIPTS / "tests"))
    import ucg_git

    return ucg_git


def _without_run_values(env: dict) -> dict:
    """`env` without the values a run injects into the hooks, so each hook reads its defaults."""
    return {name: value for name, value in env.items() if not name.startswith("ULTRACODE_") or name == "ULTRACODE_STATE_ROOT"}


def _impl_values(fixture) -> dict:
    """The workflow values a launch records for the guard to take the implementation-artifacts folder from: the
    folder under the top of the fixture's checkout."""
    return {"implementation_artifacts": str(fixture.repo / "_bmad-output" / "implementation-artifacts")}


def _pin(fixture, env: dict | None = None, values: dict | None = None) -> tuple[str, str]:
    """Launch on the fixture repository, recording `values` as its workflow values when given: the start path the
    launch recorded and the repository's common dir."""
    done = fixture.run(env=env, args=("--workflow-values", json.dumps(values)) if values is not None else ())
    assert done.returncode == 0, done.stderr
    launch = json.loads(done.stdout)["launch"]
    return launch["interpreter"]["start_path"], os.path.realpath(fixture.repo / ".git")


def _python_folder(fixture, folder: str) -> dict:
    """The fixture's environment with PATH's interpreter folder named `folder`, holding the same interpreter."""
    python = fixture.home.parent / folder
    python.mkdir()
    os.symlink(fixture.interpreter, python / fixture.minor)
    return dict(fixture.env, PATH=os.pathsep.join([str(fixture.bin), str(python)]))


def _skill_root(folder: Path) -> Path:
    """A skill root at `folder`: a copy of the guard in `scripts/hooks/`, and links to every other script of the
    skill's scripts folder, the Stop hook and `lib/` included."""
    scripts = folder / "scripts"
    (scripts / "hooks").mkdir(parents=True)
    shutil.copyfile(_SCRIPTS / "hooks" / _GUARD, scripts / "hooks" / _GUARD)
    os.symlink(_SCRIPTS / "hooks" / _STOP_HOOK, scripts / "hooks" / _STOP_HOOK)
    os.symlink(_SCRIPTS / "lib", scripts / "lib", target_is_directory=True)
    for script in sorted(_SCRIPTS.glob("*.py")):
        os.symlink(script, scripts / script.name)
    return folder


def _bmad_copy(project_root: Path) -> Path:
    """The `_bmad/ucg/ultracode-goal/scripts/` copy in the project root, links to the skill's scripts; its folder."""
    scripts = project_root.joinpath(*_BMAD_COPY)
    if not scripts.is_dir():
        scripts.mkdir(parents=True)
        for script in sorted(_SCRIPTS.glob("*.py")):
            os.symlink(script, scripts / script.name)
    return scripts


def _with_seeded_deny(root: Path, condition: str) -> Path:
    """A skill root at `root` whose guard denies a Bash command for which `condition` holds, the deny added right
    after the guard reads the command, so it needs nothing the guard holds but its deny."""
    _skill_root(root)
    guard = root / "scripts" / "hooks" / _GUARD
    source = guard.read_text(encoding="utf-8")
    assert source.count(_COMMAND_READ) == 1, "the guard no longer reads the command on one line"
    seeded = f'    if isinstance(command, str) and {condition}:\n        _deny("seeded: a deny the copy adds")\n'
    guard.write_text(source.replace(_COMMAND_READ, _COMMAND_READ + seeded), encoding="utf-8")
    return root


def _take_out(path: Path, call: str) -> None:
    """Take the line that is `call` alone out of the file at `path`."""
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    kept = [line for line in lines if line.strip() != call]
    assert len(lines) - len(kept) == 1, f"{path.name} holds {call!r} on {len(lines) - len(kept)} lines, not one"
    path.write_text("".join(kept), encoding="utf-8")


def _guard(hooks: Path, start: str, common: str | None, command: str, cwd: Path, env: dict) -> subprocess.CompletedProcess:
    """The guard in `hooks`, started in the kernel start form (with the armed scalar `common`, or with no argument
    when it is None), on a Bash call of `command` whose hook input names `cwd` as its working folder."""
    event = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)}
    argv = [start, *_KERNEL_FLAGS, str(hooks / _GUARD), *([common] if common is not None else [])]
    return subprocess.run(argv, cwd=cwd, env=env, input=json.dumps(event), capture_output=True, text=True, timeout=_TIMEOUT)


def _decision(done: subprocess.CompletedProcess) -> tuple[str | None, str]:
    try:
        output = json.loads(done.stdout)["hookSpecificOutput"]
        return output["permissionDecision"], output["permissionDecisionReason"]
    except (ValueError, KeyError, TypeError):
        return None, ""


def _rule_classes() -> dict[str, str]:
    """The rule-id table of lib/vocab.py, read from its source."""
    tree = ast.parse((_SCRIPTS / "lib" / "vocab.py").read_text(encoding="utf-8"))
    for node in tree.body:
        target = node.target if isinstance(node, ast.AnnAssign) else (node.targets[0] if isinstance(node, ast.Assign) else None)
        if isinstance(target, ast.Name) and target.id == "RULE_IDS":
            return ast.literal_eval(node.value)
    raise AssertionError("lib/vocab.py holds no RULE_IDS")


def _kernel_form_rules(reason: str) -> list[str]:
    classes = _rule_classes()
    return [rule for rule in _RULE_ID.findall(reason) if classes.get(rule) == "kernel-form"]


def _not_denied(label: str, done: subprocess.CompletedProcess) -> list[str]:
    """What the guard did other than deny with a rule id of the kernel-form class."""
    decision, reason = _decision(done)
    if done.returncode != 2 or decision != "deny":
        return [f"{label}: exit {done.returncode}, decision {decision}: {done.stdout[:300]!r} {done.stderr[-300:]!r}"]
    if not _kernel_form_rules(reason):
        return [f"{label}: the deny names no rule id of the kernel-form class: {reason[:600]!r}"]
    return []


def _not_allowed(label: str, done: subprocess.CompletedProcess) -> list[str]:
    """What the guard did other than let the call through, silent."""
    if done.returncode != 0 or done.stdout.strip():
        return [f"{label}: exit {done.returncode}: {done.stdout[:600]!r} {done.stderr[-300:]!r}"]
    return []


# ---------------------------------------------------------------------------
# A kernel script started in any other form
# ---------------------------------------------------------------------------


def _spelled(path: Path, spelling: str) -> str:
    """The path as a command writes it: bare, in single quotes, or with a backslash before each space."""
    text = str(path)
    if spelling == "plain":
        assert text == shlex.quote(text), f"a plain path needs no quoting: {text!r}"
        return text
    assert " " in text and "'" not in text, text
    return shlex.quote(text) if spelling == "single-quoted" else text.replace(" ", "\\ ")


# Each other form, given the start path and the script's path as the command writes them.
_FORMS = {
    "script-path-alone": lambda start, path: f"{path} --help",
    "another-interpreter-word": lambda start, path: f"python3 {path} --help",
    "another-interpreter-by-path": lambda start, path: f"/opt/sample-python/bin/python3 -I -S -B {path} --help",
    "uv-run": lambda start, path: f"uv run {path} --help",
    "environment-assignment": lambda start, path: f"SAMPLE_VALUE=1 {start} -I -S -B {path} --help",
    "pipeline": lambda start, path: f"printf 'sample' | {start} -I -S -B {path} --help",
    "subshell": lambda start, path: f"({start} -I -S -B {path} --help)",
    "second-statement": lambda start, path: f"true; {start} -I -S -B {path} --help",
    "function-definition": lambda start, path: f"sample_function() {{ :; }}; {start} -I -S -B {path} --help",
    "rebinding-text": lambda start, path: f"alias sample_name=true; {start} -I -S -B {path} --help",
    "env-wrapper": lambda start, path: f"env {start} -I -S -B {path} --help",
    "exec-wrapper": lambda start, path: f"exec {start} -I -S -B {path} --help",
    "command-wrapper": lambda start, path: f"command {start} -I -S -B {path} --help",
    "nohup-wrapper": lambda start, path: f"nohup {start} -I -S -B {path} --help",
    "timeout-wrapper": lambda start, path: f"timeout 60 {start} -I -S -B {path} --help",
    "xargs-wrapper": lambda start, path: f"printf '%s\\n' {path} | xargs {start} -I -S -B",
    "sh-c-payload": lambda start, path: f"sh -c {shlex.quote(f'{start} -I -S -B {path} --help')}",
    "bash-c-payload": lambda start, path: f"bash -c {shlex.quote(f'{start} -I -S -B {path} --help')}",
    "eval-payload": lambda start, path: f"eval {shlex.quote(f'{start} -I -S -B {path} --help')}",
    "source-payload": lambda start, path: f"source {path}",
    # The kernel start form, then text bash reads as a second statement or an expansion.
    "statement-behind-a-quote-in-a-comment": lambda start, path: f"{start} -I -S -B {path} #'\npython3 {path} #'",
    "statement-behind-a-line-continuation-in-a-comment": lambda start, path: f"{start} -I -S -B {path} #\\\npython3 {path}",
    "statement-behind-an-ansi-c-quote": lambda start, path: f"{start} -I -S -B {path} $'\\'' ; python3 {path} #'",
    "assignment-in-a-substring-offset": lambda start, path: f'{start} -I -S -B {path} ${{PWD:"PATH=1"}}',
    "command-behind-a-file-separator": lambda start, path: f"{start} -I -S -B {path} --help\n\x1c",
}
_SPELLINGS = ("plain", "single-quoted", "backslash-space")
_COPIES = ("skill-copy", "bmad-copy")
# The relative spellings: the form, the copy, where the call starts from and the command, given the two roots.
_RELATIVE = {
    "uv-run-relative-to-the-working-folder": ("skill", "uv run scripts/{name} --help"),
    "python3-relative-to-the-working-folder": ("skill", "python3 scripts/{name} --help"),
    "uv-run-bare-name-from-the-scripts-folder": ("scripts", "uv run {name} --help"),
    "python3-bare-name-from-the-scripts-folder": ("scripts", "python3 {name} --help"),
    "uv-run-relative-to-a-cd-target": ("project", "cd {root} && uv run scripts/{name} --help"),
}
_OTHER_FORM_CASES = [
    *(f"{form}-{spelling}-{copy}" for form in _FORMS for spelling in _SPELLINGS for copy in _COPIES),
    *(f"{form}-{copy}" for form in _RELATIVE for copy in _COPIES),
]


class _Roots:
    """The places a case names: a plain and a spaced skill root, the pinned project root and a spaced link to it."""

    def __init__(self, fixture, tmp_path: Path, skill: Path | None = None):
        self.project = fixture.repo
        self.skill = skill if skill is not None else _skill_root(tmp_path / "sample-skill-root")
        self.spaced_skill = _skill_root(tmp_path / "sample skill root")
        _bmad_copy(fixture.repo)
        self.spaced_project = tmp_path / "sample project root"
        os.symlink(fixture.repo, self.spaced_project, target_is_directory=True)

    def scripts(self, copy: str, spaced: bool) -> Path:
        if copy == "skill-copy":
            return (self.spaced_skill if spaced else self.skill) / "scripts"
        return (self.spaced_project if spaced else self.project).joinpath(*_BMAD_COPY)


def _other_form(case: str, start: str, roots: _Roots) -> tuple[str, Path, Path]:
    """The command of the case, the folder it starts from, and the hooks folder of the guard that judges it."""
    copy = "skill-copy" if case.endswith("-skill-copy") else "bmad-copy"
    form = case[: -len(copy) - 1]
    if form in _RELATIVE:
        where, text = _RELATIVE[form]
        scripts = roots.scripts(copy, spaced=False)
        root = scripts.parent
        cwd = {"skill": root, "scripts": scripts, "project": roots.project}[where]
        if copy == "bmad-copy" and where == "skill":
            # The project root is the working folder: the path runs through the copy's folders.
            cwd, text = roots.project, text.replace("scripts/", "/".join(_BMAD_COPY) + "/")
        return text.format(name=_SAMPLE_SCRIPT, root=shlex.quote(str(root))), cwd, roots.skill / "scripts" / "hooks"
    spelling = next(spelling for spelling in _SPELLINGS if form.endswith(f"-{spelling}"))
    shape = form[: -len(spelling) - 1]
    script = roots.scripts(copy, spaced=spelling != "plain") / _SAMPLE_SCRIPT
    hooks = (roots.spaced_skill if copy == "skill-copy" and spelling != "plain" else roots.skill) / "scripts" / "hooks"
    return _FORMS[shape](shlex.quote(start), _spelled(script, spelling)), roots.project, hooks


def _form_problems(cases: list[str], start: str, common: str, roots: _Roots, env: dict, hooks: Path | None = None) -> list[str]:
    """Each case the guard (the one the case names, or the one in `hooks`) does not deny with a kernel-form rule."""
    problems = []
    for case in cases:
        command, cwd, judge = _other_form(case, start, roots)
        problems += _not_denied(f"{case} ({command})", _guard(hooks or judge, start, common, command, cwd, env))
    return problems


@pytest.mark.parametrize("case", _OTHER_FORM_CASES)
def test_other_forms_denied(case, launch_repository, tmp_path):
    fixture = launch_repository
    start, common = _pin(fixture)
    roots = _Roots(fixture, tmp_path)

    assert _form_problems([case], start, common, roots, _without_run_values(fixture.env)) == []


def test_kernel_form_twin(launch_repository, tmp_path):
    fixture = launch_repository
    start, common = _pin(fixture)
    env = _without_run_values(fixture.env)
    roots = _Roots(fixture, tmp_path)
    cases = [case for case in _OTHER_FORM_CASES if case.endswith("-plain-skill-copy") or case.endswith("-plain-bmad-copy")]
    cases += [f"{form}-{copy}" for form in _RELATIVE for copy in _COPIES]
    hooks = roots.skill / "scripts" / "hooks"
    uv_run = f"uv run {shlex.quote(str(roots.skill / 'scripts' / _SAMPLE_SCRIPT))} --help"
    assert _not_denied("uv-run", _guard(hooks, start, common, uv_run, fixture.repo, env)) == []
    assert _form_problems(cases, start, common, roots, env, hooks) == []

    _take_out(hooks / _GUARD, "_kernel_start_gate(command)")

    assert _not_allowed("uv-run", _guard(hooks, start, common, uv_run, fixture.repo, env)) == []
    problems = _form_problems(cases, start, common, roots, env, hooks)
    assert any(problem.startswith("uv-run-plain-skill-copy") for problem in problems), problems


# ---------------------------------------------------------------------------
# The accepted command a deny prints
# ---------------------------------------------------------------------------


def _green_latch(impl: Path, store: Path) -> None:
    """A green latch in `impl` whose store is `store`."""
    impl.mkdir(parents=True, exist_ok=True)
    store.mkdir(parents=True, exist_ok=True)
    latch = {"latch_version": 2, "store_ok": True, "backend": "jsonl", "recall": "on", "store": str(store), "run_id": _RUN_ID}
    (impl / ".mem-state.json").write_text(json.dumps(latch), encoding="utf-8")


def _store_rule(start: str, scripts: Path) -> str:
    """The rule the store deny states on a pinned repository, in the words the guard gives it."""
    return (
        "While a run latch is present, only this skill's recall scripts reach the store, in the kernel start form: "
        f"{shlex.quote(start)} -I -S -B followed directly by {shlex.quote(str(scripts / 'mem_recall.py'))} or "
        f"{shlex.quote(str(scripts / 'mem_observation.py'))}, as a shell segment of its own, with no redirection, "
        "command substitution or wrapper, in a command that changes nothing about the environment or about what a "
        "command name resolves to."
    )


@pytest.mark.parametrize(
    "case",
    [
        "kernel-form-deny-with-plain-paths",
        "kernel-form-deny-with-paths-that-hold-a-space",
        "store-deny-under-a-run-latch",
        "deny-of-rearm-typed-in-the-session",
        "deny-of-rearm-and-another-kernel-script-in-one-command",
    ],
)
def test_deny_prints_accepted_command(case, launch_repository, tmp_path):
    fixture = launch_repository
    spaced = case not in ("kernel-form-deny-with-plain-paths", "deny-of-rearm-and-another-kernel-script-in-one-command")
    env = _python_folder(fixture, "sample python folder" if spaced else "sample-python")
    start, common = _pin(fixture, env, _impl_values(fixture))
    assert (" " in start) == spaced, start
    env = _without_run_values(env)
    root = _skill_root(tmp_path / ("sample skill root" if spaced else "sample-skill-root"))
    scripts, hooks = root / "scripts", root / "scripts" / "hooks"

    if case == "store-deny-under-a-run-latch":
        store = tmp_path / "sample-store"
        _green_latch(fixture.repo / "_bmad-output" / "implementation-artifacts", store)
        done = _guard(hooks, start, common, f"cat {shlex.quote(str(store / 'runs' / 'sample.jsonl'))}", fixture.repo, env)
        decision, reason = _decision(done)
        assert done.returncode == 2 and decision == "deny", (done.returncode, done.stdout, done.stderr)
        assert _store_rule(start, scripts) in reason, reason
        return

    if case.startswith("deny-of-rearm"):
        # rearm.py typed in the session as the operator types it in a terminal: the deny names that terminal command
        # and offers no kernel start form of rearm.py; the other script keeps its accepted command.
        rearm = scripts / "rearm.py"
        command = f"uv run --no-config {shlex.quote(str(rearm))}"
        if case == "deny-of-rearm-and-another-kernel-script-in-one-command":
            command = f"uv run {shlex.quote(str(scripts / _SAMPLE_SCRIPT))} --help; {command}"
        done = _guard(hooks, start, common, command, fixture.repo, env)
        decision, reason = _decision(done)
        assert done.returncode == 2 and decision == "deny", (done.returncode, done.stdout, done.stderr)
        assert f"`uv run --no-config {shlex.quote(str(root))}/scripts/rearm.py` in a terminal outside the session" in reason, reason
        assert f"-I -S -B {shlex.quote(str(rearm))}" not in reason, reason
        other = f"{shlex.quote(start)} -I -S -B {shlex.quote(str(scripts / _SAMPLE_SCRIPT))}"
        assert (other in reason) is (case == "deny-of-rearm-and-another-kernel-script-in-one-command"), reason
        return

    script = scripts / _SAMPLE_SCRIPT
    done = _guard(hooks, start, common, f"uv run {shlex.quote(str(script))} --help", fixture.repo, env)
    decision, reason = _decision(done)
    assert done.returncode == 2 and decision == "deny", (done.returncode, done.stdout, done.stderr)
    accepted = f"{shlex.quote(start)} -I -S -B {shlex.quote(str(script))}"
    assert accepted in reason, reason
    # The command the deny prints is one the guard lets through.
    assert _not_allowed("accepted", _guard(hooks, start, common, f"{accepted} --help", fixture.repo, env)) == []


# The way out a deny names for text a command only carries, as a session's commit and pull-request forms carry it.
_MESSAGE_WAY = (
    "write that text with the Write tool and pass the file (`git commit -F <file>`, `gh pr create --body-file <file>`"
)


@pytest.mark.parametrize(
    "case",
    [
        "a-record-a-body-names",
        "the-run-latch-a-body-names",
        "the-store-a-body-names",
        "a-kernel-script-a-body-runs",
        "a-hook-script-a-body-runs",
        "a-hook-script-a-message-names-beside-a-runner",
        "the-claude-mem-folder-a-body-names",
    ],
)
def test_a_deny_a_message_meets_names_the_file_way_out(case, launch_repository, tmp_path):
    """Each deny a commit message or a pull request's body meets names the way out for one, and that way out, followed
    as it reads (the text written with the Write tool, then its file passed), is let through."""
    fixture = launch_repository
    env = _python_folder(fixture, "sample-python")
    start, common = _pin(fixture, env, _impl_values(fixture))
    env = _without_run_values(env)
    hooks = _skill_root(tmp_path / "sample-skill-root") / "scripts" / "hooks"
    impl = fixture.repo / "_bmad-output" / "implementation-artifacts"
    store = tmp_path / "sample-store"
    _green_latch(impl, store)
    body = {
        "a-record-a-body-names": "Reads **/ucg/pin.json first.",
        "the-run-latch-a-body-names": f"Reads {impl / '.mem-state.json'} first.",
        "the-store-a-body-names": f"Reads {store / 'runs' / 'sample.jsonl'} first.",
        "a-kernel-script-a-body-runs": "Runs `python3 gate_eval.py` first.",
        "a-hook-script-a-body-runs": f"Runs `python3 {_GUARD}` first.",
        "a-hook-script-a-message-names-beside-a-runner": f"fix(sample): {_GUARD} reads its input once",
        "the-claude-mem-folder-a-body-names": "Reads ~/.claude-mem first.",
    }[case]
    if case.endswith("-body-runs"):
        command = f'gh pr create --title sample --body "{body}"'
    elif case.endswith("-beside-a-runner"):
        command = f"uv run pytest -q && git commit -m \"$(cat <<'EOF'\n{body}\nEOF\n)\""
    else:
        command = f"gh pr create --title sample --body \"$(cat <<'EOF'\n{body}\nEOF\n)\""

    done = _guard(hooks, start, common, command, fixture.repo, env)

    decision, reason = _decision(done)
    assert done.returncode == 2 and decision == "deny", (done.returncode, done.stdout, done.stderr)
    assert _MESSAGE_WAY in reason, reason
    message = tmp_path / "sample-message.txt"
    write = {"hook_event_name": "PreToolUse", "tool_name": "Write", "tool_input": {"file_path": str(message), "content": body}, "cwd": str(fixture.repo)}
    argv = [start, *_KERNEL_FLAGS, str(hooks / _GUARD), common]
    wrote = subprocess.run(argv, cwd=fixture.repo, env=env, input=json.dumps(write), capture_output=True, text=True, timeout=_TIMEOUT)
    assert _not_allowed("the Write call", wrote) == []
    passed = f"gh pr create --title sample --body-file {shlex.quote(str(message))}"
    assert _not_allowed("the file passed", _guard(hooks, start, common, passed, fixture.repo, env)) == []


# ---------------------------------------------------------------------------
# The exact form, and the recall calls in it
# ---------------------------------------------------------------------------

_EXACT_CASES = ("written-bare", "plain-paths-in-single-quotes", "paths-that-hold-a-space", "a-path-that-holds-a-single-quote")
_RECALL_CASES = ("recall-latch-while-a-latch-stands", "recall-filter", "recall-drain", "recall-write")


def _recall_command(case: str, start: str, scripts: Path, impl: Path, store: Path, project: Path) -> str:
    head = f"{shlex.quote(start)} -I -S -B"
    common = f"--impl-artifacts {shlex.quote(str(impl))} --store {shlex.quote(str(store))} --project-root {shlex.quote(str(project))}"
    recall, observation = shlex.quote(str(scripts / "mem_recall.py")), shlex.quote(str(scripts / "mem_observation.py"))
    return {
        "recall-latch-while-a-latch-stands": f"{head} {recall} latch --run-id {_RUN_ID} --recall on {common}",
        "recall-filter": f"{head} {recall} filter {common} --epic 61",
        "recall-drain": f"{head} {observation} drain {common}",
        "recall-write": (
            f"{head} {observation} write {common} --epic 61 --run-id {_RUN_ID} --gate-status PASS --verdict advance "
            f"--deferred {shlex.quote(str(impl / 'deferred-work.md'))}"
        ),
    }[case]


def _exact_problems(case: str, fixture, tmp_path: Path, hooks: Path | None = None) -> list[str]:
    """What the guard (the one the case builds, or the one in `hooks`) does on the case's exact form other than let
    it through."""
    spaced = case == "paths-that-hold-a-space"
    env = _python_folder(fixture, "sample python folder" if spaced else "sample-python")
    start, common = _pin(fixture, env, _impl_values(fixture))
    env = _without_run_values(env)
    if case in _RECALL_CASES:
        impl, store = fixture.repo / "_bmad-output" / "implementation-artifacts", tmp_path / "sample-store"
        _green_latch(impl, store)
        judge = hooks or _SCRIPTS / "hooks"
        command = _recall_command(case, start, judge.parent, impl, store, fixture.repo)
        return _not_allowed(case, _guard(judge, start, common, command, fixture.repo, env))
    folder = {"paths-that-hold-a-space": "sample skill root", "a-path-that-holds-a-single-quote": "sample's-skill-root"}
    root = tmp_path / folder.get(case, "sample-skill-root")
    if hooks is None:
        _skill_root(root)
    judge = hooks or root / "scripts" / "hooks"
    script = str(judge.parent / _SAMPLE_SCRIPT)
    if case == "written-bare":
        command = f"{start} -I -S -B {script} --help"
    elif case == "plain-paths-in-single-quotes":
        command = f"'{start}' -I -S -B '{script}' --help"
    else:
        command = f"{shlex.quote(start)} -I -S -B {shlex.quote(script)} --help"
        if case == "a-path-that-holds-a-single-quote":
            assert "'\"'\"'" in command, command
    return _not_allowed(case, _guard(judge, start, common, command, fixture.repo, env))


@pytest.mark.parametrize("case", [*_EXACT_CASES, *_RECALL_CASES, "seeded-guard-copy-that-denies-the-exact-form"])
def test_exact_form_allowed(case, launch_repository, tmp_path):
    fixture = launch_repository
    if not case.startswith("seeded"):
        assert _exact_problems(case, fixture, tmp_path) == []
        return
    seeded = _with_seeded_deny(tmp_path / "sample-skill-root", '" -I -S -B " in command')
    problems = _exact_problems("written-bare", fixture, tmp_path, seeded / "scripts" / "hooks")
    assert problems, "the check reported nothing on a guard that denies the exact form"


# ---------------------------------------------------------------------------
# A script under scripts/hooks/
# ---------------------------------------------------------------------------

_HOOK_FORMS = {
    "uv-run-of-the-guard": lambda start, hooks, common: f"uv run {shlex.quote(str(hooks / _GUARD))}",
    "the-guard-in-the-kernel-start-form": lambda start, hooks, common: (
        f"{shlex.quote(start)} -I -S -B {shlex.quote(str(hooks / _GUARD))} {shlex.quote(common)}"
    ),
    "python3-of-the-stop-hook": lambda start, hooks, common: f"python3 {shlex.quote(str(hooks / _STOP_HOOK))}",
    "the-stop-hook-path-alone": lambda start, hooks, common: shlex.quote(str(hooks / _STOP_HOOK)),
    "a-bash-c-payload-starting-the-guard": lambda start, hooks, common: (
        f"bash -c {shlex.quote(f'{shlex.quote(start)} -I -S -B {shlex.quote(str(hooks / _GUARD))}')}"
    ),
}


def _hook_problems(forms, start: str, common: str, judge: Path, scripts: Path, cwd: Path, env: dict) -> list[str]:
    """Each form running a hook script of `scripts` that the guard in `judge` does not deny with a kernel-form rule."""
    problems = []
    for form in forms:
        command = _HOOK_FORMS[form](start, scripts / "hooks", common)
        problems += _not_denied(f"{form} ({command})", _guard(judge, start, common, command, cwd, env))
    return problems


@pytest.mark.parametrize("form", list(_HOOK_FORMS))
def test_hooks_script_run_denied(form, launch_repository, tmp_path):
    fixture = launch_repository
    start, common = _pin(fixture)
    root = _skill_root(tmp_path / "sample-skill-root")
    hooks = root / "scripts" / "hooks"

    assert _hook_problems([form], start, common, hooks, root / "scripts", fixture.repo, _without_run_values(fixture.env)) == []


def test_hooks_script_twin(launch_repository, tmp_path):
    fixture = launch_repository
    start, common = _pin(fixture)
    env = _without_run_values(fixture.env)
    root = _skill_root(tmp_path / "sample-skill-root")
    hooks = root / "scripts" / "hooks"
    assert _hook_problems(list(_HOOK_FORMS), start, common, hooks, root / "scripts", fixture.repo, env) == []

    _take_out(hooks / _GUARD, "_hook_script_gate(command)")
    # The guard's start form names the git common dir, which the rule on UCG's records refuses a command to name
    # outside a read: taken out too, so what lets the run through is the gate on hook scripts alone.
    _take_out(hooks / _GUARD, "_bash_records_gate(event)")

    problems = _hook_problems(list(_HOOK_FORMS), start, common, hooks, root / "scripts", fixture.repo, env)
    assert any(problem.startswith("the-guard-in-the-kernel-start-form") for problem in problems), problems
    # Let through, the hook script runs: started as the call writes it, the guard lets a Read through.
    command = _HOOK_FORMS["the-guard-in-the-kernel-start-form"](start, hooks, common)
    assert _not_allowed("the hook script", _guard(hooks, start, common, command, fixture.repo, env)) == []
    read = {"hook_event_name": "PreToolUse", "tool_name": "Read", "tool_input": {"file_path": str(fixture.repo / "pytest.ini")}, "cwd": str(fixture.repo)}
    ran = subprocess.run(["/bin/sh", "-c", command], cwd=fixture.repo, env=env, input=json.dumps(read), capture_output=True, text=True, timeout=_TIMEOUT)
    assert ran.returncode == 0 and not ran.stdout.strip(), (ran.returncode, ran.stdout, ran.stderr)


def test_hooks_script_deny_names_exit(launch_repository, tmp_path):
    fixture = launch_repository
    start, common = _pin(fixture)
    root = _skill_root(tmp_path / "sample-skill-root")
    hooks = root / "scripts" / "hooks"
    command = _HOOK_FORMS["uv-run-of-the-guard"](start, hooks, common)

    done = _guard(hooks, start, common, command, fixture.repo, _without_run_values(fixture.env))

    decision, reason = _decision(done)
    assert done.returncode == 2 and decision == "deny", (done.returncode, done.stdout, done.stderr)
    assert _kernel_form_rules(reason), reason
    assert "Claude Code starts the hooks" in reason, reason
    assert "a test run exercises one" in reason, reason
    assert f"{_MESSAGE_WAY})" in reason, reason


# ---------------------------------------------------------------------------
# The three install-time scripts, and the rules the guard keeps elsewhere
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("case", [*_INSTALL_TIME, "seeded-guard-copy-that-denies-an-install-time-script"])
def test_install_time_scripts_allowed(case, launch_repository, tmp_path):
    fixture = launch_repository
    start, common = _pin(fixture)
    env = _without_run_values(fixture.env)
    if not case.startswith("seeded"):
        command = f"uv run {shlex.quote(str(_SCRIPTS / case))} --help"
        assert _not_allowed(case, _guard(_SCRIPTS / "hooks", start, common, command, fixture.repo, env)) == []
        return
    root = _with_seeded_deny(tmp_path / "sample-skill-root", '"merge_" in command')
    command = f"uv run {shlex.quote(str(root / 'scripts' / _INSTALL_TIME[0]))} --help"
    problems = _not_allowed(_INSTALL_TIME[0], _guard(root / "scripts" / "hooks", start, common, command, fixture.repo, env))
    assert problems, "the check reported nothing on a guard that denies an install-time script"


def _old_rule_problems(case: str, scripts: Path, start: str, fixture, other: Path, env: dict) -> list[str]:
    """What the guard in `scripts`/hooks did other than let through `uv run` of a kernel script and of a hook script,
    on the repository `other` with no pin witness, or with the guard started in the old command form."""
    problems = []
    for script in (scripts / _SAMPLE_SCRIPT, scripts / "hooks" / _STOP_HOOK):
        command = f"uv run {shlex.quote(str(script))} --help"
        if case == "a-repository-with-no-pin-witness":
            done = _guard(scripts / "hooks", start, os.path.realpath(other / ".git"), command, other, env)
        else:
            event = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(fixture.repo)}
            done = subprocess.run(
                [sys.executable, str(scripts / "hooks" / _GUARD)],
                cwd=fixture.repo,
                env=env,
                input=json.dumps(event),
                capture_output=True,
                text=True,
                timeout=_TIMEOUT,
            )
        problems += _not_allowed(f"{case}: {command}", done)
    return problems


@pytest.mark.parametrize(
    "case",
    ["a-repository-with-no-pin-witness", "the-guard-in-the-old-command-form", "seeded-guard-copy-that-denies-a-kernel-script-anywhere"],
)
def test_old_rules_without_a_pin_or_in_the_old_form(case, launch_repository, tmp_path):
    fixture = launch_repository
    start, _ = _pin(fixture)
    env = _without_run_values(fixture.env)
    other = _git_helper().init(tmp_path / "sample-unpinned")
    if not case.startswith("seeded"):
        assert _old_rule_problems(case, _SCRIPTS, start, fixture, other, env) == []
        return
    root = _with_seeded_deny(tmp_path / "sample-skill-root", f"{_SAMPLE_SCRIPT!r} in command")
    problems = _old_rule_problems("a-repository-with-no-pin-witness", root / "scripts", start, fixture, other, env)
    assert problems, "the check reported nothing on a guard that denies a kernel script on a repository with no pin witness"


# ---------------------------------------------------------------------------
# The readings the rules make of a command
# ---------------------------------------------------------------------------


def _load_guard(path: Path):
    """The guard at `path`, loaded in this process under a name of its own, for the readings it makes of a
    command; never started as the hook."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(f"sample_guard_{abs(hash(str(path)))}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def guard():
    return _load_guard(_SCRIPTS / "hooks" / _GUARD)


# Each command, and the kernel script the reading finds it running (among others), or "" for one it finds running
# none.
_READINGS = {
    "a-module-option": ("python3 -m gate_eval", "gate_eval.py"),
    "a-module-option-ending-a-cluster-with-a-dotted-module": ("python3 -Im scripts.gate_eval", "gate_eval.py"),
    "a-module-option-glued-to-its-module": ("python3 -mgate_eval", "gate_eval.py"),
    "a-module-option-of-uv": ("uv run --module=gate_eval", "gate_eval.py"),
    "a-module-option-with-no-module-after-it": ("python3 -m", ""),
    "a-module-option-naming-another-module": ("python3 -m sample_module", ""),
    "a-module-option-outside-a-runner-segment": ("sample-tool -m gate_eval; python3 sample.py", ""),
    "a-name-in-an-assignment-then-a-variable": ('sample_name=gate_eval.py; python3 "$sample_name"', "gate_eval.py"),
    "a-backquote-substitution": ("echo `python3 gate_eval.py`", "gate_eval.py"),
    "a-brace-expansion": ("python3 {gate_eval,sample}.py", "gate_eval.py"),
    "a-brace-expansion-as-the-command-word": ("gate_eval.p{y,x} --help", "gate_eval.py"),
    "an-extglob-group": ("python3 @(gate_eval).py", "gate_eval.py"),
    "an-ansi-c-string": ("python3 $'gate\\x5feval.py'", "gate_eval.py"),
    "a-name-in-another-case": ("python3 GATE_EVAL.PY", "gate_eval.py"),
    "an-escaped-character-and-an-unbalanced-quote": ("python3 gate\\_eval.py '", "gate_eval.py"),
    "a-glob-with-no-folder": ("python3 gate_e*.py", "gate_eval.py"),
    "a-glob-in-a-scripts-folder": ("python3 sample/scripts/gate_e*.py", "gate_eval.py"),
    "a-glob-in-the-current-folder": ("python3 ./gate_e*.py", "gate_eval.py"),
    "a-glob-in-the-parent-folder": ("python3 ../gate_e*.py", "gate_eval.py"),
    "a-glob-in-a-folder-a-variable-names": ("python3 $SAMPLE_FOLDER/gate_e*.py", "gate_eval.py"),
    "a-glob-in-a-folder-a-glob-names": ("python3 sample/scr*/gate_e*.py", "gate_eval.py"),
    "a-glob-in-another-folder": ("uv run pytest tests/*.py", ""),
    "a-glob-in-the-root-folder": ("python3 /gate_e*.py", ""),
    "a-glob-longer-than-a-file-name": ("python3 " + "?" * 300, "gate_eval.py"),
    "a-long-word-with-no-glob": ("python3 " + "s" * 300, ""),
    "find-with-exec": ("find . -name gate_eval.py -execdir sample-tool {} +", "gate_eval.py"),
    "find-with-no-exec": ("find . -name gate_eval.py", ""),
    "a-script-file-as-the-command-word": ("sample_wrapper.sh gate_eval.py", "gate_eval.py"),
    "a-glob-as-the-command-word": ("pyth[o]n3 gate_eval.py", "gate_eval.py"),
    "a-variable-as-the-command-word": ("$SAMPLE_RUNNER gate_eval.py", "gate_eval.py"),
    "a-quoted-interpreter-word-and-an-unbalanced-quote": ("'python3' gate_eval.py '", "gate_eval.py"),
    "the-test-command": ("[ -f gate_eval.py ] && echo sample", ""),
    "an-interpreter-word": ("python3.11 gate_eval.py", "gate_eval.py"),
    "a-runner-word": ("uv run gate_eval.py", "gate_eval.py"),
    "a-read-of-the-script": ("cat gate_eval.py", ""),
    "a-pipe-into-an-interpreter": ("cat gate_eval.py | python3 -", "gate_eval.py"),
    "a-heredoc-into-a-shell": ("cat <<'EOF' | sh\nuv run gate_eval.py\nEOF", "gate_eval.py"),
    "a-heredoc-written-to-a-file": ("cat <<'EOF' > sample.md\nuv run gate_eval.py\nEOF", ""),
    "an-assignment-holding-a-pipe-before-an-interpreter": ("sample_value='a|b' python3 gate_eval.py", "gate_eval.py"),
    "a-double-quoted-pipe-and-a-comment-holding-an-apostrophe": (
        "sample_value=\"a|b\" python3 gate_eval.py # sample's",
        "gate_eval.py",
    ),
    "an-unbalanced-quote": ("python3 gate_eval.py '", "gate_eval.py"),
    "an-install-time-script": ("uv run merge_config.py", ""),
    # A regular expression in quotes, a pathspec, or a product in a one-liner: no glob of bash's, and no command word
    # a split blind to quotes makes of a piece inside quotes.
    "a-grep-of-definitions": ('grep -n "def \\|class \\|^[A-Z_]* =" *.py', ""),
    "a-grep-of-comments": ('grep -rn "TODO\\|// \\|\\* " src | head', ""),
    "a-grep-of-an-outline": ('grep -n "^## \\|^### \\|^[0-9]*\\. \\*\\*" docs/guide.md | head -60', ""),
    "a-grep-of-an-alternation-holding-a-path": ('grep -nE "import|/tmp" *.py', ""),
    "a-pathspec-with-a-glob-magic": ("git ls-files ':(glob)**/*.py'", ""),
    "a-product-in-a-python-one-liner": ("python3 -c 'print(2 * 3)'", ""),
    "a-power-in-a-python-one-liner": ("python3 -c 'print(3 ** 2)'", ""),
    "a-product-in-a-node-one-liner": ("node -e 'console.log(6 * 7)'", ""),
    "a-product-in-an-awk-program": ("awk '{ s += $2 * $3 } END { print s }' data.tsv", ""),
    "a-product-in-a-python-body": ("python3 - <<'EOF'\nimport math\nprint(math.pi * 2)\nEOF", ""),
    "a-glob-in-a-python-body": ("python3 - <<'EOF'\nimport glob\nprint(glob.glob('**/*.py', recursive=True))\nEOF", ""),
    "a-glob-in-quotes-handed-to-an-interpreter": ("python3 'gate_e*.py'", ""),
    # The text a shell runs is read again as that shell reads it: a glob in it is bash's.
    "a-glob-in-a-payload-of-bash-c": ("bash -c 'python3 gate_e*.py'", "gate_eval.py"),
    "a-glob-in-a-payload-of-eval": ("eval 'python3 gate_e*.py'", "gate_eval.py"),
    "a-glob-in-a-double-quoted-substitution": ('echo "$(python3 gate_e*.py)"', "gate_eval.py"),
    "a-glob-in-a-body-a-shell-runs": ("bash <<'EOF'\npython3 gate_e*.py\nEOF", "gate_eval.py"),
    "a-name-in-a-pipe-into-a-shell": ("echo 'python3 gate_eval.py' | sh", "gate_eval.py"),
    "a-name-in-the-code-of-a-one-liner": ("python3 -c \"exec(open('gate_eval.py').read())\"", "gate_eval.py"),
    # A shell's name counts where a command runs: as the command word, or after a command that runs another; one
    # among another command's arguments hands it nothing.
    "a-glob-in-a-payload-of-a-shell-sudo-starts": ("sudo bash -c 'python3 gate_e*.py'", "gate_eval.py"),
    "a-glob-in-a-payload-of-a-shell-xargs-starts": ("xargs sh -c 'python3 gate_e*.py'", "gate_eval.py"),
    "a-glob-in-a-payload-of-a-shell-find-starts": ("find . -exec sh -c 'python3 gate_e*.py' \\;", "gate_eval.py"),
    "a-glob-in-a-here-string-into-a-shell": ("bash <<< 'python3 gate_e*.py'", "gate_eval.py"),
    "a-glob-in-a-command-watch-runs": ("watch 'python3 gate_e*.py'", "gate_eval.py"),
    "a-search-for-a-word-named-source": ("rg -n -g '**/*.py' source", ""),
    "a-search-for-a-word-named-bash": ("rg -n source --glob '**/*.py' bash", ""),
    # A Python body whose quoting a shell would not parse is still no shell's: its product names no script.
    "a-product-in-a-python-body-a-shell-cannot-read": ("python3 - <<'EOF'\nprint(2 * 3)  # it's the product\nEOF", ""),
    # A `(` in a quoted pattern inside a substitution ends nothing: the substitution's body is the grep alone.
    "a-paren-in-a-quoted-pattern-inside-a-substitution": (
        'sed -n "$(grep -n \'^def sample(\' sample.py | cut -d: -f1),+40p" sample.py; grep -rn "x" --include=*.py .',
        "",
    ),
    # A line a pipe feeds a shell, and a shell past the words bash reads before a command's own.
    "a-glob-in-a-line-piped-into-a-shell": ("echo 'python3 gate_e*.py' | sh", "gate_eval.py"),
    "a-glob-in-a-line-printf-pipes-into-bash": ("printf '%s\\n' 'python3 gate_e?al.py' | bash", "gate_eval.py"),
    "a-group-piped-into-a-shell": ("{ echo 'python3 gate_e*.py'; } | bash", "gate_eval.py"),
    "a-line-of-another-segment-no-pipe-feeds": ("echo 'python3 gate_e*.py'; bash -c 'ls'", ""),
    "a-shell-after-an-assignment": ("SAMPLE=1 bash -c 'python3 gate_e*.py'", "gate_eval.py"),
    "a-shell-after-a-redirection": (">/dev/null bash -c 'python3 gate_e*.py'", "gate_eval.py"),
    "a-shell-after-then": ("if true; then bash -c 'python3 gate_e*.py'; fi", "gate_eval.py"),
    "a-shell-after-do": ("for x in 1; do bash -c 'python3 gate_e*.py'; done", "gate_eval.py"),
    "a-shell-after-else": ("if false; then :; else bash -c 'python3 gate_e*.py'; fi", "gate_eval.py"),
    # Text bash runs where a reading that follows its quotes alone would find none: a substitution past a case
    # pattern, a comment or a heredoc body holding a `)`, a substitution bash runs later (a prompt under `set -x`, a
    # subscript in arithmetic, a `make --eval` recipe), a line past a `<<` that is a shift, a body whose delimiter is
    # quoted in pieces, a body piped into a shell inside a substitution, and a payload four shells down.
    "a-name-in-a-substitution-past-a-case-pattern": ('sample="$(case x in x) :;; esac; python3 gate_eval.py)"', "gate_eval.py"),
    "a-name-in-a-substitution-past-a-comment-holding-a-paren": ('echo "$(: # a ) here\npython3 gate_eval.py)"', "gate_eval.py"),
    "a-name-in-a-substitution-past-a-body-holding-a-paren": ("echo \"$(cat <<'EOF'\n:)\nEOF\npython3 gate_eval.py)\"", "gate_eval.py"),
    "a-name-in-a-prompt-under-xtrace": ("PS4='$(python3 gate_eval.py)'; set -x; :", "gate_eval.py"),
    "a-name-in-a-subscript-of-arithmetic": ("sample='a[$(python3 gate_eval.py)]'; (( sample ))", "gate_eval.py"),
    "a-name-in-a-subscript-let-reads": ("let 'a[$(python3 gate_eval.py)]'", "gate_eval.py"),
    "a-name-in-a-value-declare-reads": ("command declare -i x='a[$(python3 gate_eval.py)]'", "gate_eval.py"),
    "a-name-in-a-value-typeset-reads": ("if true; then typeset -i x='a[$(python3 gate_eval.py)]'; fi", "gate_eval.py"),
    "a-name-in-a-value-local-reads": ("f() { local -i x='a[$(python3 gate_eval.py)]'; }; f", "gate_eval.py"),
    "a-name-in-a-value-readonly-reads": ("readonly -i x='a[$(python3 gate_eval.py)]'", "gate_eval.py"),
    "a-name-in-a-subscript-test-reads": ("test -v 'a[$(python3 gate_eval.py)]'", "gate_eval.py"),
    "a-name-in-a-subscript-a-bracket-reads": ("[ ! -v 'a[$(python3 gate_eval.py)]' ] && echo x", "gate_eval.py"),
    "a-name-in-a-subscript-a-double-bracket-reads": ("[[ -n x && -v 'a[$(python3 gate_eval.py)]' ]]", "gate_eval.py"),
    "a-name-in-a-subscript-test-reads-as-a-reference": ("test -R 'a[$(python3 gate_eval.py)]'", "gate_eval.py"),
    "a-name-in-a-subscript-printf-assigns-to": ("printf -v 'a[$(python3 gate_eval.py)]' x", "gate_eval.py"),
    # A word that makes bash evaluate text is only a word in a message or a pattern, and `-v` another command's option.
    "a-message-holding-let-and-a-code-span": ("git commit -m 'let `drive_epic.py` read once'", ""),
    "a-message-holding-local-and-a-code-span": ("git commit -m 'keep the local `drive_epic.py --resume` form'", ""),
    "a-message-holding-declare-and-an-escaped-code-span": ('git commit -m "declare \\`gate_eval.py\\` done"', ""),
    "a-grep-of-code-spans-piped-into-an-inverted-grep": ("grep -n \"\\`[a-z]*\\`\" src/sample.py | grep -v '^#'", ""),
    "a-stamp-printf-assigns-to-a-plain-name": ('printf -v stamp "%(%F)T" -1; echo "gate_eval.py read on $stamp"', ""),
    "a-name-in-a-make-eval": ("make -f /dev/null --eval='x:\n\tpython3 gate_eval.py' x", "gate_eval.py"),
    "a-name-past-an-arithmetic-shift": ("echo $((1<<EOF)) # it's\npython3 gate_eval.py\nEOF", "gate_eval.py"),
    "a-name-past-a-shift-in-a-compound": ("(( y = 1 <<EOF )) # it's\npython3 gate_eval.py\nEOF", "gate_eval.py"),
    "a-name-past-a-delimiter-quoted-in-pieces": ("cat <<E\"O\"F\nit's\nEOF\npython3 gate_eval.py\nE", "gate_eval.py"),
    "a-body-piped-into-a-shell-in-a-substitution": ("sample=\"$(cat <<'EOF' | bash\npython3 gate_eval.py\nEOF\n)\"", "gate_eval.py"),
    "a-name-four-shells-down": ("bash -c \"bash -c \\\"bash -c 'bash -c \\\\\\\"python3 gate_eval.py\\\\\\\"'\\\"\"", "gate_eval.py"),
    # A wrapper that starts the command its later words name, a brace list in the command word, and a name xargs
    # reads from its input with its quotes taken out.
    "a-script-prlimit-starts": ("prlimit --nofile=256 python3 gate_eval.py", "gate_eval.py"),
    "a-script-setpriv-starts": ("setpriv python3 gate_eval.py", "gate_eval.py"),
    "a-script-numactl-starts": ("numactl --localalloc python3 gate_eval.py", "gate_eval.py"),
    "a-brace-list-in-the-command-word": ("{python3,} gate_eval.py", "gate_eval.py"),
    "a-quoted-name-xargs-reads": ("echo 'gate_\"e\"val.py' | xargs python3", "gate_eval.py"),
    # Text bash expands no brace, glob or extglob in: a commit message or a pull-request body a quoted heredoc holds,
    # with code spans and an apostrophe; a quoted format or pattern; and a word bash globs whole, whose folder is no
    # scripts folder. A brace group past the cap that bash expands is read as `*`, which every variant matches.
    "a-commit-message-holding-code-spans": (
        "git commit -m \"$(cat <<'EOF'\nfix(sample): name `gate_*.py`; it's the gate\n\nCo-Authored-By: someone\nEOF\n)\"",
        "",
    ),
    "a-pull-request-body-holding-code-spans": (
        "gh pr create --title sample --body \"$(cat <<'EOF'\n## Summary\n- names `*.py` and `gate_e*.py`; it's done\nEOF\n)\"",
        "",
    ),
    "a-commit-message-read-from-a-body": ("git commit -F - <<'EOF'\nfix: name `gate_*.py`; it's done\nEOF", ""),
    "a-brace-in-a-quoted-format": ("python3 -c 'root, name = \"out\", \"x\"; print(f\"{root}/{name}\")'", ""),
    "a-brace-group-past-the-cap-in-quotes": ("python3 -c 'print(\"" + "{,a}" * 7 + "{gate_e,x}val.py\")'", ""),
    "a-brace-group-past-the-cap": ("python3 " + "{,a}" * 7 + "{gate_e,x}val.py", "gate_eval.py"),
    "an-extglob-in-a-quoted-pattern": ("python3 -c 'import re; print(re.compile(\"@(gate_eval).py\"))'", ""),
    "an-extglob-in-a-body": ("python3 - <<'EOF'\nprint('@(gate_eval).py')\nEOF", ""),
    "a-glob-after-an-equals-sign": ("python3 sample.py --file=gate_*.py", ""),
    # Beside a body only `cat` or `tee` reads, another heredoc still reads as one: a glob in a Python body is its text,
    # and a command after the data body is a command.
    "a-glob-in-a-python-body-beside-a-data-body": (
        "python3 - <<'EOF'\nfrom pathlib import Path\nfor p in Path('src').glob('*.py'):\n    print(p)  # it's one\nEOF\n"
        "cat >> notes.md <<'EOF'\n- done\nEOF",
        "",
    ),
    "a-glob-in-a-python-body-beside-a-tee-body": (
        "python3 - <<'EOF'\nprint('**/*.py')\nEOF\ntee -a notes.md <<'X' >/dev/null\nok\nX",
        "",
    ),
    "a-glob-after-a-data-body": ("cat >> notes.md <<'EOF'\n- it's done\nEOF\npython3 gate_e*.py", "gate_eval.py"),
    "a-glob-in-a-body-a-shell-runs-after-a-data-body": (
        "cat >> notes.md <<'EOF'\n- it's done\nEOF\nbash <<'EOF'\npython3 gate_e*.py\nEOF",
        "gate_eval.py",
    ),
    "a-name-in-a-substitution-of-an-unquoted-data-body": ("cat >> notes.md <<EOF\n$(python3 gate_eval.py)\nEOF", "gate_eval.py"),
    # A package manager runs what its own simple command names, its `-c` text and the text it hands a shell included,
    # and nothing another command of the call names.
    "a-staged-name-before-a-package-script": ("git add scripts/gate_eval.py && npm run quality", ""),
    "a-shown-name-before-a-package-test": ("git diff --stat scripts/gate_eval.py; npm test", ""),
    "a-message-naming-a-script-after-a-package-test": (
        "npm test && git commit -m \"$(cat <<'EOF'\nfix(sample): gate_eval.py reads its input once\nEOF\n)\"",
        "",
    ),
    "a-message-naming-a-script-before-a-package-test": ("git commit -m 'fix: gate_eval.py reads once' && pnpm test", ""),
    "a-staged-name-after-a-yarn-script": ("yarn lint && git add scripts/gate_eval.py", ""),
    "a-staged-name-after-a-bun-script": ("bun --silent run lint && git add scripts/gate_eval.py", ""),
    "a-copied-name-before-a-package-call": (
        'cp scripts/gate_eval.py sample.py; npm exec -c "uv run pytest -q tests/test_gate_eval.py" | tail -3',
        "",
    ),
    "a-staged-name-before-a-shell-a-package-manager-starts": (
        "git add scripts/gate_eval.py && npm exec -- bash -c 'uv run pytest -q'",
        "",
    ),
    "a-package-call": ("npm exec -c 'python3 gate_eval.py'", "gate_eval.py"),
    "a-package-call-by-its-long-option": ("npm exec --call='python3 gate_eval.py'", "gate_eval.py"),
    "a-package-call-holding-a-glob": ("git add sample && npm exec -c 'python3 gate_e*.py'", "gate_eval.py"),
    "a-package-call-that-assigns-the-name": ("npm exec -c 'S=gate_eval.py; python3 $S'", "gate_eval.py"),
    "a-package-call-inside-a-shells-text": ("bash -c \"npm exec -c 'python3 gate_e*.py'\"", "gate_eval.py"),
    "a-package-manager-starting-an-interpreter": ("npm exec -- python3 gate_eval.py", "gate_eval.py"),
    "a-package-manager-starting-a-module": ("pnpm exec python3 -m gate_eval", "gate_eval.py"),
    "a-package-manager-starting-a-shell": ("npm exec -- bash -c 'python3 gate_e*.py'", "gate_eval.py"),
    "a-package-manager-given-a-name-by-a-substitution": ("npm exec -- python3 $(echo gate_eval.py)", "gate_eval.py"),
    "a-package-manager-after-an-assignment": ("S=gate_eval.py npm exec -c 'python3 $S'", "gate_eval.py"),
    "a-yarn-command": ("yarn exec python3 gate_eval.py", "gate_eval.py"),
    "a-bun-script": ("bun run gate_eval.py", "gate_eval.py"),
    "a-package-script-beside-an-interpreter": ("npm test; python3 gate_eval.py", "gate_eval.py"),
    "a-staged-name-before-another-runner": ("git add scripts/gate_eval.py && npx sample --check .", "gate_eval.py"),
    "a-staged-name-before-bun-itself": ("git add scripts/gate_eval.py && bun sample.ts", "gate_eval.py"),
}

# A copy of the guard without one of its readings, the edits that make it, and the cases of _READINGS it misses:
# a line a pipe feeds a shell (_shell_payloads), a shell past an assignment, a redirection or a keyword
# (_command_words), and the text a package manager hands a shell (_payload_texts).
_READING_COPIES = {
    "the-text-a-package-manager-hands-a-shell": (
        (
            (
                "    found = [name for call, levels in calls for name in _scripts_run(call, names, folder, levels, read)]\n",
                "    found: list[str] = []\n",
            ),
        ),
        ("a-package-call-holding-a-glob", "a-package-call-inside-a-shells-text", "a-package-manager-starting-a-shell"),
    ),
    "a-line-a-pipe-feeds-a-shell": (
        (("    for at in readers:\n", "    for at in ():\n"),),
        ("a-glob-in-a-line-piped-into-a-shell", "a-glob-in-a-line-printf-pipes-into-bash", "a-group-piped-into-a-shell"),
    ),
    "a-shell-past-its-leading-words": (
        (("    head = len(words) - len(_strip_leading_noise(words))\n", "    head = 0\n"),),
        ("a-shell-after-an-assignment", "a-shell-after-a-redirection", "a-shell-after-then", "a-shell-after-do", "a-shell-after-else"),
    ),
}


@pytest.mark.parametrize("case", list(_READINGS))
def test_command_reading(case, guard):
    command, script = _READINGS[case]

    found = guard._scripts_run(command, guard._kernel_names(), "scripts")

    assert (script in found) if script else found == [], found


@pytest.mark.parametrize("copy", list(_READING_COPIES))
def test_a_copy_without_a_reading_misses_its_cases(copy, tmp_path):
    edits, cases = _READING_COPIES[copy]
    source = (_SCRIPTS / "hooks" / _GUARD).read_text(encoding="utf-8")
    for old, new in edits:
        assert source.count(old) == 1, f"the line the copy edits is not in the guard once: {old!r}"
        source = source.replace(old, new)
    path = tmp_path / _GUARD
    path.write_text(source, encoding="utf-8")
    copy_guard = _load_guard(path)

    missed = [case for case in cases if _READINGS[case][1] not in copy_guard._scripts_run(_READINGS[case][0], copy_guard._kernel_names(), "scripts")]

    assert missed == list(cases)


_START = "/opt/sample-python/bin/python3"
_SPACED_START = "/opt/sample python/bin/python3"


def _exact_reading(case: str, scripts: str) -> tuple[str, str, bool]:
    """The start path, the command and whether the case's command is the exact form, `scripts` being the guard's
    scripts folder."""
    script = f"{scripts}/{_SAMPLE_SCRIPT}"
    exact = f"{_START} -I -S -B {script}"
    return {
        "the-exact-form": (_START, f"{exact} --help", True),
        "blanks-between-the-words": (_START, f"{_START}  -I\t-S -B {script} --help", True),
        "blanks-and-a-line-break-around-it": (_START, f"  {exact} --help \n", True),
        "double-quoted-paths": (_START, f'"{_START}" -I -S -B "{script}" --help', True),
        "a-start-path-with-an-escaped-space": (_SPACED_START, f"{_SPACED_START.replace(' ', chr(92) + ' ')} -I -S -B {script}", True),
        "a-substitution-in-an-argument": (_START, f'{exact} --sample "$(true)"', False),
        "rebinding-text-in-an-argument": (_START, f'{exact} --sample "${{SAMPLE_VALUE:=1}}"', False),
        # What a single-quoted argument holds is text: the shell runs nothing of it, so it is no rebinding.
        "a-single-quoted-argument-holding-a-semicolon-and-for": (_START, f"{exact} --mint-one sample-kind sample.md 'Keep the cache; for now the bound stays'", True),
        "a-single-quoted-argument-holding-and-and-let": (_START, f"{exact} --mint-one sample-kind sample.md 'Stop the run && let the operator choose'", True),
        "a-single-quoted-argument-holding-a-pipe-and-read": (_START, f"{exact} --mint-one sample-kind sample.md 'Option A | read the spec first'", True),
        "a-single-quoted-argument-holding-double-parentheses": (_START, f"{exact} --parent-acs 'criterion one ((sample)) criterion two'", True),
        "a-single-quoted-argument-of-plain-text": (_START, f"{exact} --mint-one sample-kind sample.md 'Keep the cache'", True),
        "a-single-quoted-argument-holding-a-plain-semicolon": (_START, f"{exact} --mint-one sample-kind sample.md 'Keep the cache; the bound stays'", True),
        # The same words where the shell reads them: refused.
        "an-unquoted-semicolon-and-for-after-it": (_START, f"{exact} --sample now; for sample in a; do true; done", False),
        "a-double-quoted-argument-holding-double-parentheses": (_START, f'{exact} --parent-acs "criterion one ((sample)) criterion two"', True),
        "a-double-quoted-argument-holding-a-dollar-and-double-parentheses": (_START, f'{exact} --sample "$SAMPLE ((1))"', False),
        "an-ansi-c-quoted-argument-holding-double-parentheses": (_START, f"{exact} --sample $'((1))'", False),
        "an-unbalanced-quote": (_START, f"{exact} --sample '", False),
        "an-operator-after-it": (_START, f"{exact} --help; true", False),
        "a-redirection": (_START, f"{exact} > sample.json", False),
        "a-character-glued-to-the-script-path": (_START, f"{exact}#sample", False),
        "fewer-words": (_START, f"{_START} -I -S -B", False),
        "a-variable-as-the-start-path": (_START, f"$SAMPLE_START -I -S -B {script}", False),
        "another-start-path": (_START, f"/opt/other-python/bin/python3 -I -S -B {script}", False),
        "other-flags": (_START, f"{_START} -I -S -E {script}", False),
        "a-script-outside-the-scripts-folder": (_START, f"{_START} -I -S -B /opt/sample/{_SAMPLE_SCRIPT}", False),
        "an-install-time-script": (_START, f"{_START} -I -S -B {scripts}/{_INSTALL_TIME[0]}", False),
        # Read as bash reads the line: a line continuation is taken out where bash takes it out.
        "a-line-continuation-between-two-arguments": (_START, f"{exact} --story \\\n61-1", True),
        "a-line-continuation-inside-a-double-quoted-argument": (_START, f'{exact} --sample "sample\\\ntext"', True),
        "a-single-quoted-dollar": (_START, f"{exact} --sample '$SAMPLE'", True),
        # Text bash reads otherwise than as one simple command with no expansion: refused.
        "a-double-quoted-assignment-in-a-substring-offset": (_START, f'{exact} ${{PWD:"PATH=1"}}', False),
        "a-double-quoted-assignment-in-a-subscript": (_START, f'{exact} ${{BASH_VERSINFO["PATH=1"]}}', False),
        "a-split-double-quoted-assignment-in-a-substring-offset": (_START, f'{exact} ${{PWD:P"ATH=1"}}', False),
        "a-locale-quoted-assignment-in-a-substring-offset": (_START, f'{exact} ${{PWD:$"PATH=1"}}', False),
        "a-quote-in-a-comment-hiding-a-second-statement": (_START, f"{exact} #'\npython3 {script} #'", False),
        "a-quote-in-a-comment-hiding-a-rebinding": (_START, f"{exact} --sample #'\nexport PATH=/sample; python3 {script} #'", False),
        "a-double-quote-in-a-comment-hiding-a-loop": (_START, f'{exact} --sample #"\nfor x in 1; do python3 {script}; done #"', False),
        "a-line-continuation-in-a-comment": (_START, f"{exact} #\\\npython3 {script}", False),
        "an-ansi-c-quote-hiding-a-second-statement": (_START, f"{exact} $'\\'' ; python3 {script} #'", False),
        "an-ansi-c-quote-split-by-a-line-continuation": (_START, f"{exact} $\\\n'\\'' ; export PATH=/sample ; python3 {script} #'", False),
        "a-here-string-feeding-the-word-to-rearm": (_START, f"{exact} --help #'\n{_START} -I -S -B {scripts}/rearm.py <<< rearm #'", False),
        "an-escaped-dollar": (_START, f"{exact} --sample \\$SAMPLE", False),
        "a-file-separator-glued-to-the-script-path": (_START, f"{exact}\x1c", False),
        "a-line-break-then-a-file-separator": (_START, f"{exact} --help\n\x1c", False),
        "a-file-separator-then-a-line-break": (_START, f"\x1c\n{exact} --help", False),
        "a-no-break-space-before-it": (_START, f"\u00a0{exact} --help", False),
        # A backslash right after a character past ASCII, which bash in a GB18030, GBK, Big5 or Big5-HKSCS locale reads
        # as part of that character: refused outside single quotes; a backslash before one, or one inside single
        # quotes, and a quote after one, read alike in every locale.
        "an-escaped-semicolon-after-a-character-past-ascii": (_START, f"{exact} \u6f22\\;python3 {script} --help", False),
        "a-line-continuation-after-a-character-past-ascii": (_START, f"{exact} \u6f22\\\npython3 {script}", False),
        "an-escaped-space-after-a-character-past-ascii": (_START, f"{exact} --sample \u00e9\\ x", False),
        "a-line-continuation-after-a-character-past-ascii-in-double-quotes": (_START, f'{exact} "\u6f22\\\nx"', False),
        "a-backslash-after-an-escaped-character-past-ascii": (_START, f"{exact} \\\u6f22\\;", False),
        "an-escaped-character-past-ascii": (_START, f"{exact} --sample \\\u6f22", True),
        "a-backslash-after-a-character-past-ascii-in-single-quotes": (_START, f"{exact} --sample '\u6f22\\'", True),
        "a-quote-after-a-character-past-ascii": (_START, f"{exact} --sample \u6f22'x'", True),
        # An ASCII digit right after a character past ASCII, which bash in a GB18030 locale reads as the start of a
        # four-byte character that takes in the byte after the digit, whatever it is: refused inside quotes and out; a
        # digit before one, or after a letter after one, reads alike in every locale.
        "a-quote-after-a-digit-after-a-character-past-ascii": (_START, f"{exact} --help \u4e015'; python3 {script} --help; \u4e015'", False),
        "an-escaped-semicolon-after-a-digit-after-a-character-past-ascii": (_START, f"{exact} --help \u4e015\\;id", False),
        "a-double-quote-after-a-digit-after-a-character-past-ascii": (_START, f'{exact} --help \u4e015"; id; \u4e015"', False),
        "a-blank-after-a-digit-after-a-character-past-ascii": (_START, f"{exact} --story \u4e015 61-1", False),
        "a-digit-after-a-character-past-ascii-in-single-quotes": (_START, f"{exact} --sample '\u4e015'", False),
        "a-digit-after-a-character-past-ascii-in-double-quotes": (_START, f'{exact} --sample "\u4e015"', False),
        "a-digit-after-an-escaped-character-past-ascii": (_START, f"{exact} --sample \\\u4e015", False),
        "a-digit-before-a-character-past-ascii": (_START, f"{exact} --story 61-1\u4e01", True),
        "a-digit-after-a-letter-after-a-character-past-ascii": (_START, f"{exact} --sample \u4e01a5", True),
    }[case]


_EXACT_READINGS = (
    "the-exact-form",
    "blanks-between-the-words",
    "blanks-and-a-line-break-around-it",
    "double-quoted-paths",
    "a-start-path-with-an-escaped-space",
    "a-substitution-in-an-argument",
    "rebinding-text-in-an-argument",
    "a-single-quoted-argument-holding-a-semicolon-and-for",
    "a-single-quoted-argument-holding-and-and-let",
    "a-single-quoted-argument-holding-a-pipe-and-read",
    "a-single-quoted-argument-holding-double-parentheses",
    "a-single-quoted-argument-of-plain-text",
    "a-single-quoted-argument-holding-a-plain-semicolon",
    "an-unquoted-semicolon-and-for-after-it",
    "a-double-quoted-argument-holding-double-parentheses",
    "a-double-quoted-argument-holding-a-dollar-and-double-parentheses",
    "an-ansi-c-quoted-argument-holding-double-parentheses",
    "an-unbalanced-quote",
    "an-operator-after-it",
    "a-redirection",
    "a-character-glued-to-the-script-path",
    "fewer-words",
    "a-variable-as-the-start-path",
    "another-start-path",
    "other-flags",
    "a-script-outside-the-scripts-folder",
    "an-install-time-script",
    "a-line-continuation-between-two-arguments",
    "a-line-continuation-inside-a-double-quoted-argument",
    "a-single-quoted-dollar",
    "a-double-quoted-assignment-in-a-substring-offset",
    "a-double-quoted-assignment-in-a-subscript",
    "a-split-double-quoted-assignment-in-a-substring-offset",
    "a-locale-quoted-assignment-in-a-substring-offset",
    "a-quote-in-a-comment-hiding-a-second-statement",
    "a-quote-in-a-comment-hiding-a-rebinding",
    "a-double-quote-in-a-comment-hiding-a-loop",
    "a-line-continuation-in-a-comment",
    "an-ansi-c-quote-hiding-a-second-statement",
    "an-ansi-c-quote-split-by-a-line-continuation",
    "a-here-string-feeding-the-word-to-rearm",
    "an-escaped-dollar",
    "a-file-separator-glued-to-the-script-path",
    "a-line-break-then-a-file-separator",
    "a-file-separator-then-a-line-break",
    "a-no-break-space-before-it",
    "an-escaped-semicolon-after-a-character-past-ascii",
    "a-line-continuation-after-a-character-past-ascii",
    "an-escaped-space-after-a-character-past-ascii",
    "a-line-continuation-after-a-character-past-ascii-in-double-quotes",
    "a-backslash-after-an-escaped-character-past-ascii",
    "an-escaped-character-past-ascii",
    "a-backslash-after-a-character-past-ascii-in-single-quotes",
    "a-quote-after-a-character-past-ascii",
    "a-quote-after-a-digit-after-a-character-past-ascii",
    "an-escaped-semicolon-after-a-digit-after-a-character-past-ascii",
    "a-double-quote-after-a-digit-after-a-character-past-ascii",
    "a-blank-after-a-digit-after-a-character-past-ascii",
    "a-digit-after-a-character-past-ascii-in-single-quotes",
    "a-digit-after-a-character-past-ascii-in-double-quotes",
    "a-digit-after-an-escaped-character-past-ascii",
    "a-digit-before-a-character-past-ascii",
    "a-digit-after-a-letter-after-a-character-past-ascii",
)


@pytest.mark.parametrize("case", _EXACT_READINGS)
def test_exact_form_reading(case, guard):
    start, command, expected = _exact_reading(case, guard._scripts_dir())

    assert guard._exact_kernel_call(command, start) is expected, command


# The bare characters of the exact form's word, and what a seeded copy admits bare in their place: glob characters
# too.
_BARE_CLASS = "[A-Za-z0-9_@%+=:,./"
_BARE_CLASS_WITH_GLOBS = r"[A-Za-z0-9_@%+=:,./*?\[\]"
# Each case: whether the skill root's folder name holds a glob character, whether the script path is single-quoted,
# and whether the exact form reads the call.
_NON_ASCII_ROOTS = {
    "a-bare-path": (False, False, True),
    "a-single-quoted-path": (False, True, True),
    "a-bare-path-holding-a-glob-character": (True, False, False),
    "a-single-quoted-path-holding-a-glob-character": (True, True, True),
    "seeded-guard-copy-that-admits-glob-characters-bare": (True, False, False),
}


@pytest.mark.parametrize("case", list(_NON_ASCII_ROOTS))
def test_exact_form_on_a_skill_root_with_a_non_ascii_name(case, tmp_path):
    """A skill root whose folder name holds a character past ASCII: written bare, the script path is still one word
    the shell expands nothing of, and the exact form reads it as written. Where the folder name also holds a glob
    character, which the shell would expand, the path written bare is refused, and single-quoted it is read. The
    seeded case reads a copy of the guard that admits glob characters bare, and the check reports it."""
    globbed, quoted, expected = _NON_ASCII_ROOTS[case]
    root = _skill_root(tmp_path / ("sample-skill-root\u00e9[1]" if globbed else "sample-skill-root\u00e9"))
    copy = root / "scripts" / "hooks" / _GUARD
    if case.startswith("seeded"):
        source = copy.read_text(encoding="utf-8")
        assert source.count(_BARE_CLASS) == 1, "the guard no longer holds its bare class once"
        copy.write_text(source.replace(_BARE_CLASS, _BARE_CLASS_WITH_GLOBS), encoding="utf-8")
    accented = _load_guard(copy)
    script = str(root / "scripts" / _SAMPLE_SCRIPT)
    command = f"{_START} -I -S -B {shlex.quote(script) if quoted else script} --help"
    reads = accented._exact_kernel_call(command, _START)
    if case.startswith("seeded"):
        assert reads is not expected, "the check reported nothing"
        return
    assert reads is expected, command


@pytest.mark.parametrize("case", ["kernel-script-in-the-resolved-scripts-folder", "hook-script-in-the-resolved-hooks-folder"])
def test_paths_through_a_link(case, tmp_path):
    if case == "kernel-script-in-the-resolved-scripts-folder":
        real = _skill_root(tmp_path / "sample-skill-root")
        os.symlink(real, tmp_path / "sample-link", target_is_directory=True)
        linked = _load_guard(tmp_path / "sample-link" / "scripts" / "hooks" / _GUARD)
        command = f"{_START} -I -S -B {real / 'scripts' / _SAMPLE_SCRIPT}"
        assert linked._exact_kernel_call(command, _START) is True, command
        return
    # The guard linked alone into a folder: the other hook scripts are found in the folder its link leads to.
    (tmp_path / "sample-hooks").mkdir()
    os.symlink(_SCRIPTS / "hooks" / _GUARD, tmp_path / "sample-hooks" / _GUARD)
    linked = _load_guard(tmp_path / "sample-hooks" / _GUARD)
    assert linked._scripts_run(f"python3 {_STOP_HOOK}", linked._hook_names(), "hooks") == [_STOP_HOOK]


# ---------------------------------------------------------------------------
# The first launch: on hooks 8.0.0 armed, and on a repository with no pin witness
# ---------------------------------------------------------------------------

_INSTALL_8X = _SCRIPTS.parents[2] / "test" / "fixtures" / "native-windows" / "install-8x.json"
_SETTINGS = ".claude/settings.local.json"
_PREFLIGHT = _SCRIPTS / "preflight_check.py"
# What a hook's start-time self-check names when it refuses its start.
_START_FORM = "kernel start form"
# The condition of the copy of the guard both seeded cases arm: it denies a `uv run` call of a kernel script on every
# repository and in either form, the deny added right after the guard reads the command (_with_seeded_deny).
_DENIES_UV_RUN_OF_A_KERNEL_SCRIPT = "'uv run' in command and any(name in command for name in KERNEL_SCRIPTS)"
_SEEDED_UV_RUN_DENIER = "seeded-guard-copy-that-denies-a-uv-run-kernel-call-in-either-form"


def _eight_x_settings_text() -> str:
    """The local settings file the 8.x install record holds, as its text."""
    return json.loads(_INSTALL_8X.read_text(encoding="utf-8"))["files"][_SETTINGS]


def _eight_x_guard_path(command: str) -> str:
    """The guard's path, from the top of the checkout, that 8.0.0's hook command `command` starts with `uv run`."""
    words = shlex.split(command)
    assert "uv" in words and words[words.index("uv") + 1] == "run" and words[-1].endswith(_GUARD), command
    return words[-1]


def _run_values(project: Path) -> dict:
    """The values 8.0.0's arming assigns before the hook command, for the checkout `project`."""
    return {
        "ULTRACODE_PROTECTED_BRANCHES": "main,master",
        "ULTRACODE_IMPL_ARTIFACTS": str(project / "_bmad-output" / "implementation-artifacts"),
        "ULTRACODE_MAX_TURNS": "25",
        "ULTRACODE_EPIC_BRANCH_PREFIX": "ultracode/epic-",
        "ULTRACODE_TEST_ARTIFACTS": str(project / "_bmad-output" / "test-artifacts"),
    }


def _arm_as_eight_x(project: Path, guard: Path, assigned: dict | None) -> None:
    """Hooks 8.0.0 armed on the checkout `project`: the local settings file of the 8.x install record, as its text or,
    with `assigned`, with those assignments before each guard command, and the guard `guard` copied where that command
    starts it, as an update to 9.0.0 leaves it."""
    text = _eight_x_settings_text()
    settings = json.loads(text)
    items = [item for group in settings["hooks"]["PreToolUse"] for item in group["hooks"]]
    assert items, text
    for item in items:
        target = project / _eight_x_guard_path(item["command"])
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(guard, target)
        if assigned:
            item["command"] = " ".join(f"{name}={shlex.quote(value)}" for name, value in assigned.items()) + " " + item["command"]
    (project / ".claude").mkdir(exist_ok=True)
    (project / _SETTINGS).write_text(json.dumps(settings, indent=2) + "\n" if assigned else text, encoding="utf-8")


def _armed(project: Path, event: str) -> list[str]:
    """The commands of the hooks the local settings file of the checkout `project` arms for `event`."""
    settings = json.loads((project / _SETTINGS).read_text(encoding="utf-8"))
    return [item["command"] for group in settings.get("hooks", {}).get(event, []) for item in group.get("hooks", [])]


def _hook(command: str, event: dict, cwd: Path, env: dict) -> subprocess.CompletedProcess:
    """The hook command `command` started through the shell, as Claude Code starts one, on the hook input `event`."""
    return subprocess.run(["/bin/sh", "-c", command], cwd=cwd, env=env, input=json.dumps(event), capture_output=True, text=True, timeout=_TIMEOUT)


def _bash_call(command: str, cwd: Path) -> dict:
    return {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)}


def _launch_call(project: Path) -> str:
    """The first launch's tool call on the checkout `project`: preflight started with `uv run`, with the workflow
    values the stage text passes."""
    output = project / "_bmad-output"
    values = {
        "protected_branches": ["main", "master"],
        "implementation_artifacts": str(output / "implementation-artifacts"),
        "max_turns_per_story": 40,
        "epic_branch_prefix": "ultracode/epic-",
        "trace_output_dir": str(output / "test-artifacts" / "traces"),
        "test_artifacts": str(output / "test-artifacts"),
    }
    words = [
        "uv",
        "run",
        str(_PREFLIGHT),
        "--project-root",
        str(project),
        "--epic",
        "61",
        "--tea-config",
        "{project-root}/_bmad/tea/config.yaml",
        "--impl-artifacts",
        "{project-root}/_bmad-output/implementation-artifacts",
        "--workflow-values",
        json.dumps(values),
    ]
    return " ".join(shlex.quote(word) for word in words)


def _recorded_start(project: Path) -> str | None:
    """The start path the current segment's record of the checkout `project` holds in its latest entry that has one."""
    root = Path(json.loads((project / ".git" / "ucg" / "pin.json").read_text(encoding="utf-8"))["state_root"])
    current = max(name for name in os.listdir(root / "segments") if re.fullmatch(r"seg-\d{8}T\d{6}Z", name))
    entries = [json.loads(line) for line in (root / "segments" / current / "segment.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    starts = [entry["start_path"] for entry in entries if isinstance(entry.get("start_path"), str)]
    return starts[-1] if starts else None


def _first_launch(project: Path, env: dict, judges: list[str]) -> tuple[bool, list[str]]:
    """Whether the first launch on the checkout `project` ran and pinned it, and every deny or other problem on its
    way: its tool call, preflight started with `uv run`, judged by each guard command in `judges`; the launch, run as
    that call where no guard denied it; then the next tool calls (a Read, and a kernel call in the kernel start form),
    judged by each guard command the launch armed, and each Stop hook it armed started once. A deny is reported as
    `deny: ...`."""
    launch = _launch_call(project)
    denies = []
    for judge in judges:
        done = _hook(judge, _bash_call(launch, project), project, env)
        if done.returncode != 0 or done.stdout.strip():
            denies.append(f"deny: the launch call, judged by {judge}: exit {done.returncode}: {done.stdout[:400]!r} {done.stderr[-300:]!r}")
    if denies:
        # A call a guard denies does not run.
        return False, denies
    ran = subprocess.run(["/bin/sh", "-c", launch], cwd=project, env=env, capture_output=True, text=True, timeout=_TIMEOUT)
    if ran.returncode != 0 or not os.path.lexists(project / ".git" / "ucg" / "pin.json"):
        return False, [f"no launch: exit {ran.returncode}: {ran.stdout[-300:]!r} {ran.stderr[-600:]!r}"]
    start = json.loads(ran.stdout)["launch"]["interpreter"]["start_path"]
    problems = []
    guards, stops = _armed(project, "PreToolUse"), _armed(project, "Stop")
    if not guards or not stops:
        problems.append(f"the launch armed guard commands {guards} and Stop commands {stops}")
    kernel_call = f"{shlex.quote(start)} -I -S -B {shlex.quote(str(_SCRIPTS / 'formalize_check.py'))} --help"
    read = {"hook_event_name": "PreToolUse", "tool_name": "Read", "tool_input": {"file_path": str(project / "pytest.ini")}, "cwd": str(project)}
    for command in guards:
        for call in (read, _bash_call(kernel_call, project)):
            done = _hook(command, call, project, env)
            if done.returncode != 0 or done.stdout.strip() or _START_FORM in done.stderr:
                problems.append(f"deny: the next {call['tool_name']} call, judged by {command}: exit {done.returncode}: {done.stdout[:400]!r} {done.stderr[-300:]!r}")
    for command in stops:
        done = _hook(command, {"hook_event_name": "Stop", "session_id": "sample-session", "cwd": str(project)}, project, env)
        if done.returncode != 0 or _START_FORM in done.stderr:
            problems.append(f"the Stop hook {command} did not start as armed: exit {done.returncode}: {done.stderr[-300:]!r}")
    return True, problems


# Each case on hooks 8.0.0 armed: whether the run's values are assigned before the guard command.
_EIGHT_X_ARMINGS = {"hooks-as-the-installer-wrote-them": False, "hooks-with-the-run-values-assigned": True}


@pytest.mark.parametrize("case", [*_EIGHT_X_ARMINGS, _SEEDED_UV_RUN_DENIER])
def test_8_0_0_armed_first_launch_zero_denies(case, launch_repository, tmp_path):
    fixture = launch_repository
    seeded = case.startswith("seeded")
    hooks = _with_seeded_deny(tmp_path / "sample-skill-root", _DENIES_UV_RUN_OF_A_KERNEL_SCRIPT) / "scripts" / "hooks" if seeded else _SCRIPTS / "hooks"
    _arm_as_eight_x(fixture.repo, hooks / _GUARD, _run_values(fixture.repo) if _EIGHT_X_ARMINGS.get(case) else None)
    assert not os.path.lexists(fixture.repo / ".git" / "ucg"), "no launch has pinned the repository yet"
    judges = _armed(fixture.repo, "PreToolUse")
    assert judges and all(_GUARD in judge for judge in judges), judges

    launched, problems = _first_launch(fixture.repo, _without_run_values(fixture.env), judges)

    if seeded:
        assert not launched and any(problem.startswith("deny:") for problem in problems), problems
        return
    assert launched, problems
    assert problems == []


_SPACED = "a-project-folder-and-an-interpreter-home-that-hold-a-space"


@pytest.mark.parametrize("case", ["a-plain-fixture", _SPACED, _SEEDED_UV_RUN_DENIER])
def test_no_pin_first_launch_zero_denies(case, launch_repository, tmp_path):
    fixture = launch_repository
    project, env, interpreter = fixture.repo, _without_run_values(fixture.env), fixture.python / fixture.minor
    if case == _SPACED:
        project = tmp_path / "sample project folder" / "repository"
        shutil.copytree(fixture.repo, project, symlinks=True)
        home = tmp_path / "sample home folder"
        python = home / "sample-python"
        python.mkdir(parents=True)
        interpreter = python / fixture.minor
        os.symlink(fixture.interpreter, interpreter)
        pythons = home / "sample-uv-pythons"
        pythons.mkdir()
        made = {"PATH": os.pathsep.join([str(fixture.bin), str(python)]), "UV_PYTHON_INSTALL_DIR": str(pythons)}
        env = _without_run_values(_git_helper().kernel_env(home, made))
    hooks = _with_seeded_deny(tmp_path / "sample-skill-root", _DENIES_UV_RUN_OF_A_KERNEL_SCRIPT) / "scripts" / "hooks" if case.startswith("seeded") else _SCRIPTS / "hooks"
    guard = shlex.quote(str(hooks / _GUARD))
    # The guard as a hook may start it there: in 8.0.0's command form, and in the kernel start form with the
    # repository's common dir as its one argument, on the interpreter PATH gives.
    judges = [f"uv run {guard}", f"{shlex.quote(str(interpreter))} -I -S -B {guard} {shlex.quote(os.path.realpath(project / '.git'))}"]
    assert not os.path.lexists(project / ".git" / "ucg"), "no launch has pinned the repository yet"

    launched, problems = _first_launch(project, env, judges)

    if case.startswith("seeded"):
        assert not launched and any(problem.startswith("deny:") for problem in problems), problems
        return
    assert launched, problems
    if case == _SPACED:
        start = _recorded_start(project)
        assert start == str(interpreter) and " " in start, (start, str(interpreter))
    assert problems == []
