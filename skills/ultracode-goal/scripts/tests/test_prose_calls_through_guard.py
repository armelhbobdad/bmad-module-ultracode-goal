#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests that every kernel call the stage prose and the helper skills prescribe runs on a pinned repository.

On a repository a segment launch pinned, the guard, armed in the kernel start
form, lets a kernel script run only as one simple command: no redirection,
pipe or heredoc. A call the text prescribes therefore names a file for any
input it takes, never stdin.

- `test_prose_kernel_calls_pass_the_armed_guard`: every kernel call of the
  stage prose (`SKILL.md` and `references/*.md` of `ultracode-goal`) and of
  the `SKILL.md` of `ucg-formalize`, `ucg-resolve` and `ucg-status`, each
  fenced line (a line ending in a backslash kept with the next, as written)
  and each inline code span that starts with `<start path> -I -S -B` and names
  a script under `{skill-root}/scripts/` or `{ucg-root}/scripts/`, has its
  placeholders filled with sample values and is started through the guard
  command the launch armed, on a Bash call from the top of the pinned
  checkout: each is let through. A call that reads stdin (a `-` argument or
  `--stdin`) is fed the way a session would feed it, through a heredoc, and so
  is refused. `{ucg-root}` is taken, for each helper skill, by applying its
  Conventions as written (`_conventions_root`). `<decision_needed>` takes a
  text across lines, written as `ucg-resolve` says to pass it: each run of
  whitespace as one space where it says so, else verbatim. Its seeded cases
  put back one stdin-fed call each (the health check's fingerprint call
  through a redirection, `ucg-formalize`'s scan through `-`), and the decision
  passed verbatim, and the check reports it.
- The same, in an installed project's layout: both copies of the skill, under
  `.claude/skills/` and `_bmad/ucg/`, the launch run from the first, which
  arms the hooks. `{skill-root}` is that copy, and `{ucg-root}` is again what
  each helper skill's Conventions give in that layout: every call is let
  through. Its seeded case rewrites the Conventions to send an installed
  project to the `_bmad/ucg/` copy first, and the check reports every helper
  call. Each helper skill names the copy `rearm.py` chooses as the way back,
  and says that typed from another copy it refuses and names the right one.
- `test_one_space_for_each_whitespace_run_keeps_the_minted_id`: the id layer
  mints the same id from a decision across lines and from the same text with
  each run of whitespace written as one space.
- `test_stdin_free_call_lines`: the calls the health check, `ucg-formalize`,
  preflight's id layer and the headless blocked emits prescribe name a file
  written first, as written here, and no call of those files, as written with
  its placeholders, reads stdin through a `-` argument, one given as an
  option's value (`--scan=-`), a `--stdin` argument or an abbreviation of it
  argparse takes (`--std`, a prefix longer than `--` no other option of a
  parser of the named script that defines `--stdin` starts with), the path
  `/dev/stdin`, `/dev/fd/0` or `/proc/self/fd/0` as an argument or an
  option's value, or a redirection: any word holding `<`, standing apart,
  glued to its target or glued after the word before it, a here-string and a
  heredoc among them. Its seeded cases add one call of each shape to a file
  and see the check report it; an abbreviation two options of the parser
  share (`--st`) is not reported, since argparse refuses it.

The launch runs on the shared launch fixture, `launch_repository` in
`conftest.py`, with `--workflow-values` holding the implementation-artifacts
and test-artifacts folders. No module of the kernel is loaded in this
process. Every name, key and value is invented.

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
_SKILL_ROOT = _SCRIPTS.parent
_REPO = _SKILL_ROOT.parents[1]
_HELPER_SKILLS = ("ucg-formalize", "ucg-resolve", "ucg-status")
_SETTINGS = ".claude/settings.local.json"
_GUARD = "guard_pretooluse.py"
_TIMEOUT = 180
_HEAD = "<start path> -I -S -B "
# A kernel call: the head, then a script under the skill's scripts folder.
_CALL = re.compile(re.escape(_HEAD) + r"\{(?:skill|ucg)-root\}/scripts/([A-Za-z0-9_]+\.py)(?=[\s`'\"]|$)")
_FENCE_MARK = re.compile(r"^\s*(`{3,}|~{3,})")
# The invented values the placeholders take, by the text inside their brackets.
_RUN_ID = "epic-61-20260101T000000Z"
_STORY = "61-1-sample-story"
# A decision a sidecar or a ledger row may hold, across lines, and the words that tell the session to write each
# run of whitespace in it as one space.
_DECISION = "Pick one of:\n- keep the sample check's scope\n-   move it to the next story\n"
_ONE_SPACE = "with each run of whitespace in it, line breaks included, written as one space"


def _texts() -> dict[str, str]:
    """The stage prose and the three helper skills, by path from the repository root."""
    files = [_SKILL_ROOT / "SKILL.md", *sorted((_SKILL_ROOT / "references").glob("*.md"))]
    files += [_REPO / "skills" / name / "SKILL.md" for name in _HELPER_SKILLS]
    return {str(path.relative_to(_REPO)): path.read_text(encoding="utf-8") for path in files}


def _code_spans(text: str) -> list[str]:
    """The inline code spans of a text, by CommonMark's rule, each line end inside one read as a space."""
    runs = [(match.start(), match.end()) for match in re.finditer(r"`+", text)]
    spans: list[str] = []
    index = 0
    while index < len(runs):
        start, end = runs[index]
        close = next((at for at in range(index + 1, len(runs)) if runs[at][1] - runs[at][0] == end - start), None)
        if close is None:
            index += 1
            continue
        spans.append(" ".join(text[end : runs[close][0]].split()))
        index = close + 1
    return spans


def _commands(text: str) -> list[str]:
    """Each command the text shows: each line of a fenced block, a line ending in a backslash kept with the next
    as written, and each inline code span outside the fenced blocks."""
    commands: list[str] = []
    prose: list[str] = []
    fence = None
    lines: list[str] = []
    for line in text.splitlines():
        mark = _FENCE_MARK.match(line)
        if fence is None:
            if mark:
                fence = mark.group(1)
                commands += _code_spans("\n".join(prose))
                prose = []
            else:
                prose.append(line)
            continue
        if mark and mark.group(1)[0] == fence[0] and len(mark.group(1)) >= len(fence):
            joined = "\n".join(lines).replace("\\\n", "\\\0")
            commands += [command for command in joined.split("\n") if command.strip()]
            fence, lines = None, []
            continue
        lines.append(line)
    commands += _code_spans("\n".join(prose))
    return [command.replace("\0", "\n").strip() for command in commands]


def _calls(text: str) -> list[str]:
    """The kernel calls among the text's commands, from their head on."""
    found = []
    for command in _commands(text):
        match = _CALL.search(command)
        if match:
            found.append(command[match.start() :])
    return found


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _filled(call: str, values: dict[str, str]) -> str:
    """The call with each placeholder given a sample value: the start path, the roots and the folders the launch
    recorded, the first of a set of choices, an invented value for any other, and each optional part left out."""
    named = {
        "run folder": values["run_folder"],
        "run-id": _RUN_ID,
        "this run's id": _RUN_ID,
        "id": "61",
        "epic_id": "61",
        "story_id": _STORY,
        "the story about to be driven": _STORY,
        "n": "1",
    }

    def angle(match: re.Match) -> str:
        inner = match.group(1)
        if inner == "start path":
            return values["start"]
        if inner == "decision_needed":
            return values["decision_needed"]
        if "|" in inner:
            return inner.split("|")[0]
        return named.get(inner, "sample-" + _slug(inner))

    def brace(match: re.Match) -> str:
        inner = match.group(1)
        if inner == "skill-root":
            return values["skill_root"]
        if inner == "ucg-root":
            return values["ucg_root"]
        if inner == "project-root":
            return values["project"]
        if inner == "workflow.implementation_artifacts":
            return values["impl"]
        if inner.startswith("workflow."):
            return f"{values['project']}/_bmad-output/sample-{_slug(inner[len('workflow.'):])}"
        return named.get(inner, "sample-" + _slug(inner))

    text = re.sub(r"<([^<>\n]*)>", angle, call)
    text = re.sub(r"[ \t]*\[[^\[\]\n]*\]", "", text)
    text = re.sub(r"\{([^{}\n]*)\}", brace, text)
    text = text.replace("…", "")
    return re.sub(r"(?<=\s)([A-Za-z][\w-]*)(?:\|[A-Za-z][\w-]*)+", r"\1", text)


# A placeholder as the prose writes one, `<start path>` or `<run folder>`: angle brackets around text, never a redirection.
_PLACEHOLDER = re.compile(r"<[^<>\s][^<>\n]*>")


def _redirected(words: list[str]) -> bool:
    """Whether a word of `words` holds `<`, a redirection that feeds stdin: standing apart, glued to its target
    (`<scan.json`) or glued after the word before it (`-<scan.json`)."""
    return any("<" in word for word in words)


# The paths that name the process's own stdin, read as a file.
_STDIN_PATHS = ("/dev/stdin", "/dev/fd/0", "/proc/self/fd/0")


def _parser_options(script: Path) -> list[set[str]]:
    """The long options of each argparse parser `script` builds, read from its source: each name bound to
    `ArgumentParser(...)` or `add_parser(...)` is a parser, and one bound to `add_argument_group(...)` or
    `add_mutually_exclusive_group(...)` adds its options to the parser it was called on."""
    tree = ast.parse(script.read_text(encoding="utf-8"))
    owner: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) and len(node.targets) == 1:
            target, made = node.targets[0], node.value.func
            if not isinstance(target, ast.Name):
                continue
            name = made.attr if isinstance(made, ast.Attribute) else getattr(made, "id", "")
            if name in ("ArgumentParser", "add_parser"):
                owner[target.id] = target.id
            elif name in ("add_argument_group", "add_mutually_exclusive_group") and isinstance(made.value, ast.Name):
                owner[target.id] = made.value.id
    options: dict[str, set[str]] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "add_argument":
            receiver = node.func.value
            if isinstance(receiver, ast.Name):
                parser = receiver.id
                while owner.get(parser, parser) != parser:
                    parser = owner[parser]
                options.setdefault(parser, set()).update(
                    arg.value for arg in node.args if isinstance(arg, ast.Constant) and str(arg.value).startswith("--")
                )
    return list(options.values())


def _named_script(words: list[str]) -> Path | None:
    """The script of the repository's skills the call's first word ending in `.py` names, by its file name."""
    named = next((word for word in words if word.endswith(".py")), None)
    if named is None:
        return None
    found = sorted((_REPO / "skills").glob(f"*/scripts/{Path(named).name}"))
    return found[0] if found else None


def _abbreviates_stdin(word: str, words: list[str]) -> bool:
    """Whether argparse reads `word` as `--stdin`: the option itself, or a prefix of it longer than `--` that no other
    option of a parser of the named script defining `--stdin` starts with. Where the call names no script found in
    the repository, any such prefix counts."""
    if word == "--stdin":
        return True
    if len(word) <= 2 or not "--stdin".startswith(word):
        return False
    script = _named_script(words)
    if script is None:
        return True
    return any(
        "--stdin" in options and not any(option.startswith(word) for option in options - {"--stdin"})
        for options in _parser_options(script)
    )


def _reads_stdin(call: str) -> bool:
    """Whether the call takes input on stdin: a `-` argument, one given as an option's value (`--scan=-`, which
    argparse reads as the value `-`), `--stdin` or an abbreviation of it argparse takes (_abbreviates_stdin), or a
    path naming stdin (`/dev/stdin`, `/dev/fd/0`, `/proc/self/fd/0`) as an argument or an option's value
    (`--scan=/dev/stdin`), with no redirection that feeds it. The call may be filled or as the prose writes it: each
    placeholder is read as one word, not as a redirection."""
    try:
        words = shlex.split(_PLACEHOLDER.sub("placeholder", call).replace("\\\n", " "))
    except ValueError:
        return False
    reads = (
        "-" in words
        or any(word.endswith("=-") for word in words)
        or any(_abbreviates_stdin(word, words) for word in words)
        or any(word == path or word.endswith("=" + path) for word in words for path in _STDIN_PATHS)
    )
    return reads and not _redirected(words)


def _feeds_stdin(call: str) -> bool:
    """Whether the call, as written, feeds stdin through a redirection: a word holding `<` (_redirected), quoted or
    not, a here-string and a heredoc among them. Each placeholder is read as one word."""
    text = _PLACEHOLDER.sub("placeholder", call).replace("\\\n", " ")
    try:
        words = shlex.split(text)
    except ValueError:
        words = text.split()
    return "<<<" in text or _redirected(words)


def _guard_command(repo: Path) -> str:
    """The PreToolUse command the launch armed that starts the guard."""
    settings = json.loads((repo / _SETTINGS).read_text(encoding="utf-8"))
    commands = [item["command"] for group in settings["hooks"]["PreToolUse"] for item in group["hooks"]]
    [command] = [command for command in commands if _GUARD in command]
    return command


def _armed_root(guard: str) -> str:
    """The skill root the armed guard command names: the folder whose `scripts/hooks/guard_pretooluse.py` it names,
    its words split as a shell splits them, as each helper skill's Conventions read `{ucg-root}`."""
    tail = "/scripts/hooks/" + _GUARD
    [named] = [word for word in shlex.split(guard) if word.endswith(tail)]
    return named[: -len(tail)]


# The clause of a helper skill's Conventions that gives `{ucg-root}` as the folder the guard hook command names, and
# one that gives a folder under `{project-root}` for one layout.
_ARMED_CLAUSE = "`{ucg-root}` is the folder whose `scripts/hooks/guard_pretooluse.py` that command names"
_FOLDER_CLAUSE = re.compile(r"`\{project-root\}/([^`]+)` in (an installed project|a source checkout)")
_LAYOUT_WORDS = {"installed": "in an installed project", "source-checkout": "in a source checkout"}


def _conventions_root(text: str, guard: str, layout: str, project: Path) -> str:
    """`{ucg-root}` as a helper skill's Conventions give it, applied as written: the clauses of the first bullet that
    names `{ucg-root}`, in their order, the first that holds in this layout giving the folder. The clause naming the
    folder whose `scripts/hooks/guard_pretooluse.py` the guard command names holds where the guard command is in the
    kernel start form, when its sentence names that form, and in the layouts its sentence names, when it names any; a
    folder under `{project-root}` holds in the layout named beside it and, where its sentence takes the first that
    exists, only if it exists."""
    section = text.split("\n## Conventions\n", 1)[1].split("\n## ", 1)[0]
    rule = " ".join(next(item for item in re.split(r"\n(?=- )", section) if "`{ucg-root}`" in item).split())
    kernel_form = shlex.split(guard)[1:4] == ["-I", "-S", "-B"]
    for sentence in re.split(r"(?<=\.) (?=[A-Z`])", rule):
        folders = list(_FOLDER_CLAUSE.finditer(sentence))
        bare = _FOLDER_CLAUSE.sub("", sentence)
        clauses = [(match.start(), match) for match in folders]
        if _ARMED_CLAUSE in sentence:
            clauses.append((sentence.index(_ARMED_CLAUSE), None))
        for _at, match in sorted(clauses, key=lambda clause: clause[0]):
            if match is None:
                named = [place for place, words in _LAYOUT_WORDS.items() if words in bare]
                if ("kernel start form" not in sentence or kernel_form) and (not named or layout in named):
                    return _armed_root(guard)
                continue
            folder = project / match.group(1)
            if _LAYOUT_WORDS[layout] == "in " + match.group(2) and ("that exists" not in sentence or folder.exists()):
                return str(folder)
    raise AssertionError(f"the Conventions give `{{ucg-root}}` no folder in the {layout} layout: {rule}")


# The two copies of the skill an install lays out, each a skill root below the checkout.
_INSTALLED = (".claude/skills/ultracode-goal", "_bmad/ucg/ultracode-goal")


def _installed_copies(repo: Path) -> tuple[Path, Path]:
    """Both copies of the skill an install lays out in the checkout, its tests and caches left out."""
    copies = tuple(repo / place for place in _INSTALLED)
    for copy in copies:
        shutil.copytree(_SKILL_ROOT, copy, ignore=shutil.ignore_patterns("__pycache__", "tests"))
    return copies


def _guard_problems(fixture, texts: dict[str, str], layout: str = "source-checkout") -> list[str]:
    """Each kernel call of `texts` the armed guard does not let through, filled and started on the fixture. In the
    `installed` layout both copies of the skill stand in the checkout and the launch runs from the `.claude/skills/`
    one. `{ucg-root}` is what each text's Conventions give in that layout, and `<decision_needed>` a text across
    lines, each run of whitespace written as one space where the text says so."""
    repo = fixture.repo
    impl = repo / "_bmad-output" / "implementation-artifacts"
    values = {"implementation_artifacts": str(impl), "test_artifacts": str(repo / "_bmad-output" / "test-artifacts")}
    run = {"args": ("--workflow-values", json.dumps(values))}
    skill_root = str(_SKILL_ROOT)
    if layout != "source-checkout":
        armed, _other = _installed_copies(repo)
        run.update(script=armed / "scripts" / "preflight_check.py", env=dict(fixture.env, PYTHONDONTWRITEBYTECODE="1"))
        skill_root = str(armed)
    done = fixture.run(**run)
    assert done.returncode == 0, done.stderr
    start = json.loads(done.stdout)["launch"]["interpreter"]["start_path"]
    guard = _guard_command(repo)
    problems = []
    count = 0
    for name, text in texts.items():
        calls = _calls(text)
        flat = " ".join(text.split())
        filling = {
            "skill_root": skill_root,
            "ucg_root": _conventions_root(text, guard, layout, repo) if "{ucg-root}" in "".join(calls) else skill_root,
            "start": shlex.quote(start),
            "project": str(repo),
            "impl": str(impl),
            "run_folder": str(repo / "_bmad-output" / "ultracode-goal" / _RUN_ID),
            "decision_needed": shlex.quote(" ".join(_DECISION.split()) if _ONE_SPACE in flat else _DECISION),
        }
        for call in calls:
            count += 1
            command = _filled(call, filling)
            if _reads_stdin(command):
                command += " <<'JSON'\n{}\nJSON"
            event = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo)}
            ran = subprocess.run(
                ["/bin/sh", "-c", guard],
                cwd=repo,
                env=fixture.env,
                input=json.dumps(event),
                capture_output=True,
                text=True,
                timeout=_TIMEOUT,
            )
            if ran.returncode != 0 or ran.stdout.strip():
                problems.append(f"{name}: {call!r} as {command!r}: exit {ran.returncode}: {ran.stdout[:500]} {ran.stderr[-300:]}")
    assert count, "no kernel call found"
    return problems


# Each seeded case: the file it changes, the text the file holds and what the case puts in its place, and the script
# whose call the check must report.
_SEEDS = {
    "seeded-the-health-check-call-fed-by-a-redirection": (
        "skills/ultracode-goal/references/health-check.md",
        '--names-file "<run folder>/hc-name-{n}.json"',
        '--stdin < "<run folder>/hc-name-{n}.json"',
        "health_check_fp.py",
    ),
    "seeded-the-formalize-scan-read-from-stdin": (
        "skills/ucg-formalize/SKILL.md",
        '--scan "<run folder>/formalize-scan-<n>.json" --impl-artifacts',
        "--scan - --impl-artifacts",
        "red_ids.py",
    ),
    "seeded-the-decision-passed-across-lines": (
        "skills/ucg-resolve/SKILL.md",
        "Pass `<decision_needed>` as one shell word, with each run of whitespace in it,\nline breaks included, written as one space:",
        "Pass `<decision_needed>` as one shell word:",
        "red_ids.py",
    ),
}


# The words each helper skill names the way back by: the copy `rearm.py` chooses, its refusal from another, and the copy
# it re-arms from in a moved folder.
_WAY_BACK = (
    "puts them back from the copy it chooses: the copy UCG's hook commands name, where any left names one, else the "
    "copy the last arming recorded",
    "Typed from another copy, `rearm.py` refuses and names the command of the copy it chose",
    "In a moved folder whose hook commands name a skill folder that is gone, it re-arms from the copy it is typed from "
    "instead.",
)
# The seeded Conventions: an installed project sent to the `_bmad/ucg/` copy before the clause on the armed guard.
_BMAD_FIRST = (
    "`{ucg-root}` names that module directory.",
    "`{ucg-root}` names that module directory: `{project-root}/_bmad/ucg/ultracode-goal` in an installed project.",
)


@pytest.mark.parametrize(
    "case",
    [
        "stage-prose-and-helper-skills",
        "stage-prose-and-helper-skills-in-an-installed-project",
        "seeded-helper-conventions-that-send-an-installed-project-to-the-bmad-copy",
        *_SEEDS,
    ],
)
def test_prose_kernel_calls_pass_the_armed_guard(case, launch_repository, tmp_path):
    texts = _texts()
    if case.endswith("in-an-installed-project") or case.endswith("to-the-bmad-copy"):
        helpers = {name: text for name, text in texts.items() if name.split("/")[1] in _HELPER_SKILLS}
        assert len(helpers) == len(_HELPER_SKILLS)
        for name, text in helpers.items():
            words = " ".join(text.split())
            assert all(part in words for part in _WAY_BACK), name
        if case.startswith("seeded-"):
            old, new = _BMAD_FIRST
            assert all(text.count(old) == 1 for text in helpers.values()), old
            seeded = {name: text.replace(old, new) for name, text in helpers.items()}
            problems = _guard_problems(launch_repository, seeded, "installed")
            refused = {name for name in helpers if any(problem.startswith(f"{name}:") and "G-kernel-form-02" in problem for problem in problems)}
            assert refused == set(helpers), problems
            return
        assert _guard_problems(launch_repository, texts, "installed") == []
        return
    if case in _SEEDS:
        name, old, new, script = _SEEDS[case]
        assert texts[name].count(old) == 1, old
        seeded = tmp_path / "seeded.md"
        seeded.write_text(texts[name].replace(old, new), encoding="utf-8")
        problems = _guard_problems(launch_repository, {name: seeded.read_text(encoding="utf-8")})
        assert any(script in problem and "G-kernel-form-02" in problem for problem in problems), problems
        return
    assert _guard_problems(launch_repository, texts) == []


@pytest.mark.parametrize(
    "decision",
    [
        pytest.param(_DECISION, id="line-breaks"),
        pytest.param("Pick one of:\r\n- keep it\r\n- move it", id="carriage-returns"),
        pytest.param("  Pick one of:\t keep it  or move it  ", id="tabs-and-runs-of-spaces"),
    ],
)
def test_one_space_for_each_whitespace_run_keeps_the_minted_id(decision, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    env = dict(os.environ, HOME=str(home), CLAUDE_CONFIG_DIR=str(home / ".claude"), ULTRACODE_STATE_ROOT=str(home / "state"))
    minted = []
    for text in (decision, " ".join(decision.split())):
        done = subprocess.run(
            [sys.executable, "-I", "-S", "-B", str(_SCRIPTS / "red_ids.py"), "--mint-one", "escalation", "docs/sample.md:7", text],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            text=True,
            timeout=_TIMEOUT,
        )
        assert done.returncode == 0, done.stderr
        minted.append(done.stdout.strip())
    assert minted[0] == minted[1] and minted[0].startswith("escalation:docs/sample.md:"), minted


# The call lines each file prescribes, as written.
_CALL_LINES = {
    "skills/ultracode-goal/references/health-check.md": (
        "<start path> -I -S -B {skill-root}/scripts/health_check_fp.py fingerprint --severity {severity} --stage {stage} \\\n"
        '  --names-file "<run folder>/hc-name-{n}.json"',
    ),
    "skills/ucg-formalize/SKILL.md": (
        '<start path> -I -S -B {ucg-root}/scripts/red_ids.py --scan "<run folder>/formalize-scan-<n>.json" '
        "--impl-artifacts {workflow.implementation_artifacts} --dry-run",
        "<start path> -I -S -B {ucg-root}/scripts/formalize_check.py <the step-1 arguments> "
        '--scan "<run folder>/formalize-scan-<n>.json"',
        "<start path> -I -S -B {ucg-root}/scripts/headless_envelope.py blocked --decision-log <decision-log path> "
        '--blockers "<run folder>/formalize-blockers-<n>.json"',
    ),
    "skills/ultracode-goal/references/preflight.md": (
        "<start path> -I -S -B {skill-root}/scripts/red_ids.py --scan "
        "{workflow.implementation_artifacts}/.preflight-scan-<run-id>.json --impl-artifacts {workflow.implementation_artifacts}",
        "--blockers <a JSON file of the ordered blocker list> --impl-artifacts {workflow.implementation_artifacts}`, the "
        "file written with the Write tool first",
    ),
    "skills/ultracode-goal/references/finalize.md": (
        "<start path> -I -S -B {skill-root}/scripts/headless_envelope.py blocked --decision-log <path to this run's "
        ".decision-log.md> --blockers <a JSON file of the blocker list> --report",
        "Write the blocker list with the Write tool to a file in this run's folder first and name it",
    ),
}


def _stdin_calls(text: str) -> list[str]:
    """The kernel calls of `text`, as written, that read stdin: a `-` or `--stdin` argument, or a redirection."""
    return [call for call in _calls(text) if _reads_stdin(call) or _feeds_stdin(call)]


# Each seeded case: the file it adds a call to, and that call, as the prose would write it.
_STDIN_SEEDS = {
    "seeded-a-fingerprint-call-reading-stdin": (
        "skills/ultracode-goal/references/health-check.md",
        "<start path> -I -S -B {skill-root}/scripts/health_check_fp.py fingerprint --severity bug --stage gate --stdin",
    ),
    "seeded-a-scan-read-from-a-dash": (
        "skills/ucg-formalize/SKILL.md",
        "<start path> -I -S -B {ucg-root}/scripts/red_ids.py --scan - --impl-artifacts {workflow.implementation_artifacts}",
    ),
    "seeded-a-blocker-list-read-from-a-dash": (
        "skills/ultracode-goal/references/finalize.md",
        "<start path> -I -S -B {skill-root}/scripts/headless_envelope.py blocked --decision-log <path> --blockers -",
    ),
    "seeded-a-scan-read-from-a-dash-given-as-the-options-value": (
        "skills/ucg-formalize/SKILL.md",
        "<start path> -I -S -B {ucg-root}/scripts/red_ids.py --scan=- --impl-artifacts {workflow.implementation_artifacts}",
    ),
    "seeded-a-blocker-list-read-from-a-quoted-dash-given-as-the-options-value": (
        "skills/ultracode-goal/references/finalize.md",
        "<start path> -I -S -B {skill-root}/scripts/headless_envelope.py blocked --decision-log <path> --blockers='-'",
    ),
    "seeded-a-scan-fed-by-a-redirection": (
        "skills/ultracode-goal/references/preflight.md",
        '<start path> -I -S -B {skill-root}/scripts/red_ids.py --scan - < "<run folder>/scan.json"',
    ),
    "seeded-a-scan-fed-by-a-glued-redirection": (
        "skills/ultracode-goal/references/preflight.md",
        "<start path> -I -S -B {skill-root}/scripts/red_ids.py --scan - <scan.json",
    ),
    "seeded-a-scan-fed-by-a-redirection-glued-after-the-dash": (
        "skills/ultracode-goal/references/preflight.md",
        "<start path> -I -S -B {skill-root}/scripts/red_ids.py --scan -<scan.json",
    ),
    "seeded-a-scan-fed-by-a-glued-quoted-target": (
        "skills/ultracode-goal/references/preflight.md",
        '<start path> -I -S -B {skill-root}/scripts/red_ids.py --scan - <"<run folder>/scan.json"',
    ),
    "seeded-a-scan-fed-by-a-here-string": (
        "skills/ucg-formalize/SKILL.md",
        "<start path> -I -S -B {ucg-root}/scripts/red_ids.py --scan - <<< '{}'",
    ),
    "seeded-a-scan-fed-by-a-glued-here-string": (
        "skills/ucg-formalize/SKILL.md",
        "<start path> -I -S -B {ucg-root}/scripts/red_ids.py --scan - <<<'{}'",
    ),
    "seeded-a-fingerprint-call-reading-stdin-through-an-abbreviation": (
        "skills/ultracode-goal/references/health-check.md",
        "<start path> -I -S -B {skill-root}/scripts/health_check_fp.py fingerprint --severity bug --stage gate --std",
    ),
    "seeded-a-fingerprint-call-reading-stdin-through-a-longer-abbreviation": (
        "skills/ultracode-goal/references/health-check.md",
        "<start path> -I -S -B {skill-root}/scripts/health_check_fp.py fingerprint --severity bug --stage gate --stdi",
    ),
    "seeded-a-scan-read-from-dev-stdin": (
        "skills/ucg-formalize/SKILL.md",
        "<start path> -I -S -B {ucg-root}/scripts/red_ids.py --scan /dev/stdin --impl-artifacts {workflow.implementation_artifacts}",
    ),
    "seeded-a-scan-read-from-dev-stdin-given-as-the-options-value": (
        "skills/ucg-formalize/SKILL.md",
        "<start path> -I -S -B {ucg-root}/scripts/red_ids.py --scan=/dev/stdin --impl-artifacts {workflow.implementation_artifacts}",
    ),
    "seeded-a-scan-read-from-dev-fd-0": (
        "skills/ultracode-goal/references/preflight.md",
        "<start path> -I -S -B {skill-root}/scripts/red_ids.py --scan /dev/fd/0",
    ),
    "seeded-a-scan-read-from-dev-fd-0-given-as-the-options-value": (
        "skills/ultracode-goal/references/preflight.md",
        "<start path> -I -S -B {skill-root}/scripts/red_ids.py --scan=/dev/fd/0",
    ),
    "seeded-a-blocker-list-read-from-proc-self-fd-0": (
        "skills/ultracode-goal/references/finalize.md",
        "<start path> -I -S -B {skill-root}/scripts/headless_envelope.py blocked --decision-log <path> --blockers /proc/self/fd/0",
    ),
    "seeded-a-blocker-list-read-from-proc-self-fd-0-given-as-the-options-value": (
        "skills/ultracode-goal/references/finalize.md",
        "<start path> -I -S -B {skill-root}/scripts/headless_envelope.py blocked --decision-log <path> --blockers=/proc/self/fd/0",
    ),
    "seeded-a-blocker-list-fed-by-a-heredoc": (
        "skills/ultracode-goal/references/finalize.md",
        "<start path> -I -S -B {skill-root}/scripts/headless_envelope.py blocked --decision-log <path> --blockers - <<'JSON'",
    ),
}


@pytest.mark.parametrize("name", [*sorted(_CALL_LINES), *_STDIN_SEEDS])
def test_stdin_free_call_lines(name):
    if name in _STDIN_SEEDS:
        path, call = _STDIN_SEEDS[name]
        text = (_REPO / path).read_text(encoding="utf-8") + f"\n`{call}`\n"
        assert _stdin_calls(text) == [call], name
        return
    text = (_REPO / name).read_text(encoding="utf-8")
    missing = [line for line in _CALL_LINES[name] if line not in text]
    assert missing == []
    assert _stdin_calls(text) == []


# Abbreviations of `--stdin` argparse refuses on the fingerprint parser, which also defines `--severity`, `--stage`
# and `--section-slug`: no stdin read.
@pytest.mark.parametrize("word", ["--s", "--st"])
def test_an_abbreviation_two_options_share_reads_no_stdin(word):
    call = f"<start path> -I -S -B {{skill-root}}/scripts/health_check_fp.py fingerprint --severity bug --stage gate {word}"
    text = (_REPO / "skills/ultracode-goal/references/health-check.md").read_text(encoding="utf-8") + f"\n`{call}`\n"
    assert _stdin_calls(text) == []
