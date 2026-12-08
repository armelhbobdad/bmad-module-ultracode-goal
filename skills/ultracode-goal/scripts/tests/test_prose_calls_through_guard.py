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
  is refused. Its seeded cases put back one stdin-fed call each (the health
  check's fingerprint call through a redirection, `ucg-formalize`'s scan
  through `-`), and the check reports it.
- The same, in an installed project's layout: both copies of the skill, under
  `.claude/skills/` and `_bmad/ucg/`, the launch run from the first, which
  arms the hooks. `{skill-root}` is that copy, and `{ucg-root}` is the folder
  whose `scripts/hooks/guard_pretooluse.py` the armed guard command names, as
  each helper skill's Conventions read it: every call is let through. Its
  seeded case takes `{ucg-root}` as the `_bmad/ucg/` copy, the helper skills'
  order where no hook is armed, and the check reports every helper call.
  Each helper skill states that rule and names the `.claude/skills/` copy's
  `rearm.py` as the way back in an installed project.
- `test_stdin_free_call_lines`: the calls the health check, `ucg-formalize`,
  preflight's id layer and the headless blocked emits prescribe name a file
  written first, as written here, and no call of those files, as written with
  its placeholders, reads stdin through a `-` or `--stdin` argument or a
  redirection. Its seeded cases add one call of each shape to a file and see
  the check report it.

The launch runs on the shared launch fixture, `launch_repository` in
`conftest.py`, with `--workflow-values` holding the implementation-artifacts
and test-artifacts folders. No module of the kernel is loaded in this
process. Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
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


def _reads_stdin(call: str) -> bool:
    """Whether the call takes input on stdin: a `-` argument or `--stdin`, with no redirection that feeds it. The
    call may be filled or as the prose writes it: each placeholder is read as one word, not as a redirection."""
    try:
        words = shlex.split(_PLACEHOLDER.sub("placeholder", call).replace("\\\n", " "))
    except ValueError:
        return False
    return ("-" in words or "--stdin" in words) and not any(word.startswith("<") for word in words)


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
    one; `{ucg-root}` is read from the armed guard command, or, for `installed-bmad-copy`, taken as the `_bmad/ucg/`
    copy."""
    repo = fixture.repo
    impl = repo / "_bmad-output" / "implementation-artifacts"
    values = {"implementation_artifacts": str(impl), "test_artifacts": str(repo / "_bmad-output" / "test-artifacts")}
    run = {"args": ("--workflow-values", json.dumps(values))}
    skill_root = ucg_root = str(_SKILL_ROOT)
    if layout != "source-checkout":
        armed, other = _installed_copies(repo)
        run.update(script=armed / "scripts" / "preflight_check.py", env=dict(fixture.env, PYTHONDONTWRITEBYTECODE="1"))
        skill_root = str(armed)
    done = fixture.run(**run)
    assert done.returncode == 0, done.stderr
    start = json.loads(done.stdout)["launch"]["interpreter"]["start_path"]
    guard = _guard_command(repo)
    if layout == "installed":
        ucg_root = _armed_root(guard)
        assert os.path.realpath(ucg_root) == os.path.realpath(skill_root), (ucg_root, skill_root)
    elif layout == "installed-bmad-copy":
        ucg_root = str(other)
    filling = {
        "skill_root": skill_root,
        "ucg_root": ucg_root,
        "start": shlex.quote(start),
        "project": str(repo),
        "impl": str(impl),
        "run_folder": str(repo / "_bmad-output" / "ultracode-goal" / _RUN_ID),
    }
    problems = []
    count = 0
    for name, text in texts.items():
        for call in _calls(text):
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
}


# The words each helper skill's Conventions take `{ucg-root}` by, and name the way back in an installed project by.
_ROOT_RULE = "`{ucg-root}` is the folder whose `scripts/hooks/guard_pretooluse.py` that command names"
_WAY_BACK = "`uv run --no-config {project-root}/.claude/skills/ultracode-goal/scripts/rearm.py` in an installed project"


@pytest.mark.parametrize(
    "case",
    [
        "stage-prose-and-helper-skills",
        "stage-prose-and-helper-skills-in-an-installed-project",
        "seeded-helper-skills-on-the-bmad-copy-in-an-installed-project",
        *_SEEDS,
    ],
)
def test_prose_kernel_calls_pass_the_armed_guard(case, launch_repository, tmp_path):
    texts = _texts()
    if case.endswith("in-an-installed-project"):
        helpers = {name: text for name, text in texts.items() if name.split("/")[1] in _HELPER_SKILLS}
        assert len(helpers) == len(_HELPER_SKILLS)
        for name, text in helpers.items():
            words = " ".join(text.split())
            assert _ROOT_RULE in words and _WAY_BACK in words, name
        if case.startswith("seeded-"):
            problems = _guard_problems(launch_repository, helpers, "installed-bmad-copy")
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
    return [call for call in _calls(text) if _reads_stdin(call) or re.search(r"\s<\s", call)]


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
    "seeded-a-scan-fed-by-a-redirection": (
        "skills/ultracode-goal/references/preflight.md",
        '<start path> -I -S -B {skill-root}/scripts/red_ids.py --scan - < "<run folder>/scan.json"',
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
