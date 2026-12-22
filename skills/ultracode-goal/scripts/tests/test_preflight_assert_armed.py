#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""The resume manifest: `preflight_check.py --assert-armed`.

One deterministic read replaces the tool-action-per-fact environment sweep the
resume rule costs on every `--max-stories` spawn. These tests pin the six
properties that make it trustworthy rather than merely convenient:

1. FAIL-CLOSED ARMING. Exit 0 requires the epic branch, both hooks with the
   all-tools PreToolUse matcher, all five injected env vars, and the two UCG
   story skills the run delegates to. A missing or unreadable settings file, a
   `Bash`-only matcher (the observed inert-control state), an uninjected var,
   or a story skill removed between spawns each fail the exit,
   with a reason naming it.
2. LEGITIMATE ARMINGS PASS. preflight step 5 permits the env vars either in the
   hook command strings or in the process env the hooks inherit; fail-closing
   on the inherited form would teach operators to skip the check.
3. THE LATCH IS REPORTED, NEVER CERTIFIED. `certifies` is a literal null and
   the latch never moves the exit code: exit 0 must not become an
   inherited-latch claim by proxy, because re-latching from this run's own
   measurement is a model-owned Stage 1 step on every resume. A present latch
   also reports its `latch_version` and the derived `store_ok` colour, red for
   a v1 latch and anything short of a green latch v2, and neither moves the
   exit either.
4. THE STORY ROUTE IS ARTIFACT-DERIVED AND CONSERVATIVE. `gate-owed` (skip to
   step 5) fires only when the full discriminator holds AND --trace-output
   supplied the artifact evidence; absence of evidence routes to the ordinary
   loop, never past it.
5. AN OPEN ESCALATION OUTRANKS EVERY ROUTE, AND CLOSED MEANS WHAT /ucg-resolve
   MEANS. A story whose `escalation-<story>.json` is on disk routes
   `decision-pending` ahead of the other three, unless /ucg-resolve closed the
   id it keys that sidecar by (red_ids.py's, from its `source` or from the
   sidecar's own path) or the sidecar is a handoff. A sidecar that cannot be
   read, or whose fields no id can be minted from, fails closed, and none of
   it moves the exit.
6. A CLOSED OPERATOR-EVIDENCE-OWED STORY IS RE-GATED, NOT RE-DRIVEN. The
   `.regate-<story>` marker /ucg-resolve writes on that close routes a
   baselined story `gate-owed` while its `sha=` resolves to HEAD, and is
   `stale` otherwise (a later commit, or no commit id), which routes as if it
   were absent.

Run: uv run --with pytest pytest scripts/tests/test_preflight_assert_armed.py
"""

from __future__ import annotations

import functools
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
SCRIPT = SCRIPTS / "preflight_check.py"

_ENV_VARS = (
    "ULTRACODE_PROTECTED_BRANCHES",
    "ULTRACODE_IMPL_ARTIFACTS",
    "ULTRACODE_MAX_TURNS",
    "ULTRACODE_EPIC_BRANCH_PREFIX",
    "ULTRACODE_TEST_ARTIFACTS",
)


# Hermeticity WITHOUT stripping the environment: a hardcoded POSIX PATH breaks
# windows-latest CI (git/python live elsewhere and Windows needs SystemRoot),
# so the inherited env is kept and git is isolated from user/system config the
# way test_drive_epic.py does it.
_GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@t",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@t",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_SYSTEM": os.devnull,
}


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        env={**os.environ, **_GIT_ENV},
    )


def _repo(tmp_path: Path, branch: str = "ultracode/epic-7") -> Path:
    root = tmp_path / "proj"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    (root / "seed.txt").write_text("seed\n", encoding="utf-8")
    _git(root, "add", "seed.txt")
    _git(root, "commit", "-q", "-m", "seed")
    _git(root, "checkout", "-q", "-b", branch)
    # The story skills the run delegates to, where UCG's installer copies
    # them for Claude Code.
    for skill_id in ("ucg-create-story", "ucg-dev-story"):
        skill_dir = root / ".claude" / "skills" / skill_id
        skill_dir.mkdir(parents=True)
        (skill_dir / "SKILL.md").write_text(f"---\nname: {skill_id}\n---\n", encoding="utf-8")
    return root


def _head(root: Path) -> str:
    proc = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    )
    return proc.stdout.strip()


def _arm(
    root: Path,
    *,
    matcher: str | None = "*",
    guard: bool = True,
    budget: bool = True,
    env_in_command: bool = True,
    on_failure: str | None = "block",
    stop_on_failure: str | None = None,
    guard_command: str | None = None,
    budget_command: str | None = None,
) -> None:
    """Write a settings.local.json in the real nested shape preflight documents.

    `on_failure` is the guard item's `onFailure` (None leaves the key out, as
    every arming UCG 3.x or earlier made); `stop_on_failure` puts one on the
    Stop budget item, where preflight writes none. `guard_command` and
    `budget_command` replace an item's whole command string."""
    env_prefix = (
        " ".join(f"{v}=x" for v in _ENV_VARS) + " " if env_in_command else ""
    )
    guard_item: dict = {
        "type": "command",
        "command": guard_command or f"{env_prefix}uv run scripts/hooks/guard_pretooluse.py",
    }
    if on_failure is not None:
        guard_item["onFailure"] = on_failure
    pre_group: dict = {"hooks": [guard_item]}
    if matcher is not None:
        pre_group["matcher"] = matcher
    stop_item: dict = {"type": "command", "command": budget_command or "uv run scripts/hooks/budget_stop.py"}
    if stop_on_failure is not None:
        stop_item["onFailure"] = stop_on_failure
    settings = {
        "hooks": {
            "PreToolUse": [pre_group] if guard else [],
            "Stop": [{"hooks": [stop_item]}] if budget else [],
        }
    }
    claude_dir = root / ".claude"
    claude_dir.mkdir(exist_ok=True)
    (claude_dir / "settings.local.json").write_text(
        json.dumps(settings), encoding="utf-8"
    )


# The manifest reads the Claude Code version with `claude --version`. A test
# must not depend on whichever `claude` the machine has, or on none, so `_run`
# loads the script as a module and replaces its version reader with one that
# returns `claude_version`, the way test_preflight_check.py monkeypatches it,
# then calls its main() in the child process. The real reader is exercised
# by its own test below, with a stub `claude` on PATH.
_SUPPORTED_CLAUDE = "2.1.306 (Claude Code)"
_BOOT = (
    "import importlib.util, json, sys\n"
    "spec = importlib.util.spec_from_file_location('preflight_check', sys.argv[1])\n"
    "module = importlib.util.module_from_spec(spec)\n"
    "spec.loader.exec_module(module)\n"
    "raw = json.loads(sys.argv[2])\n"
    "module._cc_version = lambda: (raw, module._parse_semver(raw) if raw else None)\n"
    "sys.exit(module.main(sys.argv[3:]))\n"
)


def _run(
    root: Path,
    *extra: str,
    impl: Path | None = None,
    env: dict | None = None,
    timeout: float | None = None,
    claude_version: str | None = _SUPPORTED_CLAUDE,
    real_version_reader: bool = False,
) -> tuple[int, dict]:
    """Run --assert-armed as a resume does. `claude_version` is what the
    version reader returns (None for a `claude` it cannot run), unless
    `real_version_reader` keeps the script's own reader."""
    impl_dir = impl if impl is not None else root / "impl"
    impl_dir.mkdir(exist_ok=True)
    # Start from the real environment (Windows needs SystemRoot et al.), then
    # strip the five hook vars so a dev machine's own injection cannot leak a
    # green "process" source into a case that never set them.
    base_env = {
        k: v
        for k, v in os.environ.items()
        if k not in _ENV_VARS and k != "CLAUDE_CONFIG_DIR"
    }
    # An empty home, so a skill the host keeps under ~/.claude/skills (or a
    # relocated CLAUDE_CONFIG_DIR) cannot satisfy a case (HOME on POSIX,
    # USERPROFILE on Windows).
    home = root.parent / "home"
    home.mkdir(exist_ok=True)
    base_env.update({"HOME": str(home), "USERPROFILE": str(home)})
    if env:
        base_env.update(env)
    launch = [sys.executable, str(SCRIPT)]
    if not real_version_reader:
        launch = [sys.executable, "-c", _BOOT, str(SCRIPT), json.dumps(claude_version)]
    proc = subprocess.run(
        [
            *launch,
            "--assert-armed",
            "--project-root",
            str(root),
            "--impl-artifacts",
            str(impl_dir),
            *extra,
        ],
        capture_output=True,
        text=True,
        env=base_env,
        timeout=timeout,
    )
    assert proc.stdout, proc.stderr
    return proc.returncode, json.loads(proc.stdout)


# --- arming: fail-closed exit ------------------------------------------------


def test_fully_armed_environment_exits_zero(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root)
    code, out = _run(root)
    assert out["reasons"] == []
    assert out["armed"] is True
    assert code == 0
    assert out["checks"]["hooks"]["matcher_all_tools"] is True


def test_the_manifest_reports_whether_git_tracks_the_artifact_tree(tmp_path: Path) -> None:
    # A resumed session has no step-1 report, and execute.md's ignored-tree rule
    # keys on this fact; it never moves the exit code.
    root = _repo(tmp_path)
    _arm(root)
    code, out = _run(root)
    assert out["checks"]["impl_artifacts_tracked"] is True
    assert code == 0
    (root / ".gitignore").write_text("impl/\n", encoding="utf-8")
    code, out = _run(root)
    assert out["checks"]["impl_artifacts_tracked"] is False
    assert out["reasons"] == [] and code == 0, out


def test_an_omitted_matcher_key_counts_as_all_tools(tmp_path: Path) -> None:
    """preflight step 5: omitting the matcher selects every tool, like `*`."""
    root = _repo(tmp_path)
    _arm(root, matcher=None)
    code, out = _run(root)
    assert code == 0 and out["armed"] is True


def test_bash_only_matcher_fails_with_the_inert_control_reason(tmp_path: Path) -> None:
    """The observed real-world state: hooks present, recall invariant inert."""
    root = _repo(tmp_path)
    _arm(root, matcher="Bash")
    code, out = _run(root)
    assert code == 1 and out["armed"] is False
    assert out["checks"]["hooks"]["guard_present"] is True
    assert out["checks"]["hooks"]["matcher_all_tools"] is False
    assert any("all-tools" in r for r in out["reasons"])


# --- arming: the guard's onFailure -------------------------------------------
# Claude Code 2.1.295+ refuses the tool call when a hook item with
# `"onFailure": "block"` cannot start, exits with a code other than 0 or 2, or
# times out. Without the key (every arming UCG 3.x or earlier made) each of
# those lets the call run unchecked, and a value Claude Code does not accept
# drops the whole item, so the guard does not run at all.

_ON_FAILURE_REASON = 'PreToolUse guard is not armed with "onFailure": "block" on every item'


def _on_failure_reason(out: dict) -> str:
    matches = [r for r in out["reasons"] if r.startswith(_ON_FAILURE_REASON)]
    assert len(matches) == 1, out["reasons"]
    return matches[0]


def test_the_armed_guard_reports_its_on_failure_value(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root)
    code, out = _run(root)
    assert code == 0 and out["reasons"] == []
    hooks = out["checks"]["hooks"]
    assert hooks["guard_on_failure_block"] is True
    assert hooks["guard_on_failure"] == ["block"]


@pytest.mark.parametrize(
    "value,shown",
    [
        pytest.param(None, "missing", id="missing"),
        pytest.param("Block", '"Block"', id="wrong-case"),
        pytest.param("continue", '"continue"', id="continue"),
        pytest.param("BLOCK", '"BLOCK"', id="upper-case"),
        pytest.param(True, "true", id="not-a-string"),
    ],
)
def test_a_guard_item_without_on_failure_block_is_not_armed(tmp_path: Path, value, shown: str) -> None:
    """A 3.x arming (no key), a value Claude Code drops the item for, and the
    one it accepts but that lets a crash through each fail closed, with a
    reason that names what it found and the re-merge that fixes it."""
    root = _repo(tmp_path)
    _arm(root, on_failure=value)
    code, out = _run(root)
    assert code == 1 and out["armed"] is False
    hooks = out["checks"]["hooks"]
    assert hooks["guard_present"] is True and hooks["matcher_all_tools"] is True
    assert hooks["guard_on_failure_block"] is False
    assert hooks["guard_on_failure"] == [value]
    reason = _on_failure_reason(out)
    assert f"(found: {shown})" in reason
    assert "Re-merge the hooks as preflight.md step 5's Hooks bullet says" in reason
    assert "replace, never append; on a resume purge nothing" in reason
    # The only reason: nothing else about this arming is wrong.
    assert len(out["reasons"]) == 1, out["reasons"]


def test_on_failure_on_the_stop_hook_alone_does_not_arm_the_guard(tmp_path: Path) -> None:
    """The key sits on the guard's own item: Claude Code ignores it on Stop,
    and a copy there says nothing about the PreToolUse guard."""
    root = _repo(tmp_path)
    _arm(root, on_failure=None, stop_on_failure="block")
    code, out = _run(root)
    assert code == 1
    assert out["checks"]["hooks"]["guard_on_failure"] == [None]
    assert "(found: missing)" in _on_failure_reason(out)


def test_on_failure_on_the_stop_hook_beside_the_guards_is_no_reason(tmp_path: Path) -> None:
    """Control: preflight writes none on Stop, but one there is inert, and the
    assertion reads the guard's items only."""
    root = _repo(tmp_path)
    _arm(root, stop_on_failure="continue")
    code, out = _run(root)
    assert code == 0 and out["reasons"] == []


def test_two_guard_items_one_without_on_failure_is_not_armed(tmp_path: Path) -> None:
    """A merge that appended instead of replacing leaves a 3.x item beside the
    fresh one: Claude Code runs both, and the one without the key still lets a
    crash through. Every guard item must carry it."""
    root = _repo(tmp_path)
    _arm(root)
    path = root / ".claude" / "settings.local.json"
    settings = json.loads(path.read_text(encoding="utf-8"))
    fresh = settings["hooks"]["PreToolUse"][0]["hooks"][0]
    stale = {key: value for key, value in fresh.items() if key != "onFailure"}
    settings["hooks"]["PreToolUse"].append({"matcher": "*", "hooks": [stale]})
    path.write_text(json.dumps(settings), encoding="utf-8")
    code, out = _run(root)
    assert code == 1 and out["armed"] is False
    assert out["checks"]["hooks"]["guard_on_failure"] == ["block", None]
    assert '(found: "block", missing)' in _on_failure_reason(out)

    # Control: the same two items, both carrying it, pass.
    stale["onFailure"] = "block"
    path.write_text(json.dumps(settings), encoding="utf-8")
    code, out = _run(root)
    assert code == 0 and out["reasons"] == []


def test_a_guard_under_stop_with_on_failure_is_still_not_armed(tmp_path: Path) -> None:
    """The event stays part of the identity: an item that names the guard
    under hooks.Stop is never run before a tool call, whatever it carries."""
    root = _repo(tmp_path)
    _arm(root, guard=False)
    path = root / ".claude" / "settings.local.json"
    settings = json.loads(path.read_text(encoding="utf-8"))
    settings["hooks"]["Stop"][0]["hooks"].append(
        {"type": "command", "command": "uv run scripts/hooks/guard_pretooluse.py", "onFailure": "block"}
    )
    path.write_text(json.dumps(settings), encoding="utf-8")
    code, out = _run(root)
    assert code == 1
    assert out["checks"]["hooks"]["guard_present"] is False
    assert out["checks"]["hooks"]["guard_on_failure"] == []
    assert not any(r.startswith(_ON_FAILURE_REASON) for r in out["reasons"])


# --- arming: each hook command starts its script ------------------------------
# Claude Code hands a hook's command to a shell, which splits it at every
# unquoted space. Preflight writes `<env> uv run '<script>'` with each injected
# value and the script path in single quotes, so a path with a space stays one
# word. Unquoted, the rest of that path becomes the command the shell runs (it
# exits 127) or the file `uv run` is given (uv exits 2), so the hook never
# starts: under the guard's "onFailure": "block" every tool call is refused. On
# Stop, exit 127 is a non-blocking error, so the budget hook lets each stop
# through uncounted, and uv's exit 2 sends each stop back, up to eight times in
# a row. The manifest reads each command the way the shell splits it, and never
# runs it.

_SPLIT_REASON = "UCG hook command would not run its script as preflight writes it"


def _split_reason(out: dict) -> str:
    matches = [r for r in out["reasons"] if r.startswith(_SPLIT_REASON)]
    assert len(matches) == 1, out["reasons"]
    return matches[0]


def _spaced_command(root: Path, script: str, *, quote_env: bool = True, quote_script: bool = True) -> str:
    """The template filled in under a folder whose name holds a space, the way
    preflight.md step 5 writes it (quoted) or the way 4.0.0's draft did."""
    spaced = root / "sp ace"

    def word(value: str, quoted: bool) -> str:
        return f"'{value}'" if quoted else value

    values = {
        "ULTRACODE_PROTECTED_BRANCHES": "main,master",
        "ULTRACODE_IMPL_ARTIFACTS": (spaced / "impl").as_posix(),
        "ULTRACODE_MAX_TURNS": "25",
        "ULTRACODE_EPIC_BRANCH_PREFIX": "ultracode/epic-",
        "ULTRACODE_TEST_ARTIFACTS": (spaced / "ta").as_posix(),
    }
    env = " ".join(f"{key}={word(value, quote_env)}" for key, value in values.items())
    path = (spaced / "skill" / "scripts" / "hooks" / script).as_posix()
    return f"{env} uv run {word(path, quote_script)}"


def _process_env(root: Path) -> dict[str, str]:
    """The five vars in the process env, for a command that spells none of
    them, with a real epic-branch prefix: the branch check reads it."""
    return {
        "ULTRACODE_PROTECTED_BRANCHES": "main,master",
        "ULTRACODE_IMPL_ARTIFACTS": str(root / "impl"),
        "ULTRACODE_MAX_TURNS": "25",
        "ULTRACODE_EPIC_BRANCH_PREFIX": "ultracode/epic-",
        "ULTRACODE_TEST_ARTIFACTS": str(root / "ta"),
    }


def test_a_quoted_arming_under_a_path_with_a_space_is_armed(tmp_path: Path) -> None:
    """Control: the shape preflight.md step 5 writes passes, spaces and all."""
    root = _repo(tmp_path)
    _arm(
        root,
        guard_command=_spaced_command(root, "guard_pretooluse.py"),
        budget_command=_spaced_command(root, "budget_stop.py"),
    )
    code, out = _run(root)
    assert out["reasons"] == [] and code == 0, out["reasons"]
    hooks = out["checks"]["hooks"]
    assert hooks["commands_start_scripts"] is True
    assert hooks["command_problems"] == []


@pytest.mark.parametrize(
    "quote_env,quote_script,shown",
    [
        # The reviewed failure: the template filled in literally. The shell
        # runs the rest of the first spaced value as the command (exit 127).
        pytest.param(False, False, "the shell would run", id="nothing-quoted"),
        pytest.param(False, True, "the shell would run", id="values-unquoted"),
        pytest.param(True, False, "uv run would be given", id="script-path-unquoted"),
    ],
)
def test_an_unquoted_guard_under_a_path_with_a_space_is_not_armed(
    tmp_path: Path, quote_env: bool, quote_script: bool, shown: str
) -> None:
    root = _repo(tmp_path)
    _arm(
        root,
        guard_command=_spaced_command(root, "guard_pretooluse.py", quote_env=quote_env, quote_script=quote_script),
        budget_command=_spaced_command(root, "budget_stop.py"),
    )
    code, out = _run(root)
    assert code == 1 and out["armed"] is False
    hooks = out["checks"]["hooks"]
    # Every other fact about this arming holds: the env vars are spelled in
    # the command, the matcher covers every tool, the key is there.
    assert hooks["guard_present"] and hooks["matcher_all_tools"] and hooks["guard_on_failure_block"]
    assert out["checks"]["hook_env"]["ok"] is True
    assert hooks["commands_start_scripts"] is False
    assert len(hooks["command_problems"]) == 1
    problem = hooks["command_problems"][0]
    assert problem.startswith("guard_pretooluse.py under PreToolUse: ") and shown in problem
    reason = _split_reason(out)
    assert "in single quotes" in reason
    assert "Re-merge the hooks as preflight.md step 5's Hooks bullet says" in reason
    assert "replace, never append; on a resume purge nothing" in reason
    assert len(out["reasons"]) == 1, out["reasons"]


def test_an_unquoted_budget_hook_is_not_armed_either(tmp_path: Path) -> None:
    """A Stop hook that cannot start counts no turn: the budget layer is then
    gone while the arming reads as complete."""
    root = _repo(tmp_path)
    _arm(
        root,
        guard_command=_spaced_command(root, "guard_pretooluse.py"),
        budget_command=_spaced_command(root, "budget_stop.py", quote_env=False, quote_script=False),
    )
    code, out = _run(root)
    assert code == 1
    problems = out["checks"]["hooks"]["command_problems"]
    assert len(problems) == 1 and problems[0].startswith("budget_stop.py under Stop: ")
    assert "budget_stop.py under Stop" in _split_reason(out)


def test_the_reason_says_what_each_kind_of_command_costs(tmp_path: Path) -> None:
    """Review of #186's fix (4.1.0): the reason said every such hook never
    starts, and that Claude Code skips a budget hook that cannot start without
    a word. A command handed to a Python does start it, and a budget command
    uv refuses exits 2, which on Stop sends the stop back (uv 0.12.15, an
    unquoted script path: "Failed to spawn", exit 2), up to the eight blocks in
    a row after which Claude Code lets it through."""
    root = _repo(tmp_path)
    _arm(
        root,
        guard_command="uv run python 'scripts/hooks/guard_pretooluse.py'",
        budget_command="uv -p 3.12 run 'scripts/hooks/budget_stop.py'",
    )
    code, out = _run(root, env=_process_env(root))
    assert code == 1
    reason = _split_reason(out)
    assert "and the hook never starts" not in reason
    assert "without a word" not in reason
    assert "A guard command that does not start the guard refuses every tool call" in reason
    assert "one that prints and exits 0 lets every call through unchecked" in reason
    assert "A budget command the shell cannot start lets each stop through uncounted" in reason
    assert "one uv refuses sends each stop back with uv's error, up to eight times in a row" in reason
    # Final pass: uv syncs the project in the hook's folder before it looks for
    # the script, and exits 1 where that project fails to build or its
    # requirements cannot be satisfied. Its review: a network failure in that
    # sync exits 2, so that stop is sent back.
    assert "fails to build or resolve" not in reason
    assert (
        "up to eight times in a row, unless the project uv syncs first fails to build, or its requirements cannot "
        "be satisfied, when uv exits 1 and each stop goes through uncounted too; a network failure in that sync "
        "exits 2, and sends each stop back." in reason
    )


@pytest.mark.parametrize(
    "command,shown",
    [
        pytest.param(
            "ULTRACODE_MAX_TURNS='25 uv run 'scripts/hooks/guard_pretooluse.py'",
            "its quoting does not parse",
            id="unbalanced-quote",
        ),
        pytest.param("python3 'scripts/hooks/guard_pretooluse.py'", 'the shell would run "python3"', id="not-uv"),
        pytest.param("uv 'scripts/hooks/guard_pretooluse.py'", "uv is given", id="no-run"),
        pytest.param(
            "'scripts/hooks/guard_pretooluse.py'",
            'the shell would run "scripts/hooks/guard_pretooluse.py"',
            id="script-as-the-command",
        ),
        pytest.param("ULTRACODE_MAX_TURNS=guard_pretooluse.py", "the shell would run nothing", id="assignments-only"),
        pytest.param(
            "uv run 'scripts/hooks/guard_pretooluse.py.bak'", "uv run would be given", id="another-file"
        ),
        # Twins of the option forms below: the same words with the script
        # missing, or put where an option's value goes, or run as a module,
        # start nothing.
        pytest.param(
            "uv run --python 3.12 --with 'scripts/hooks/guard_pretooluse.py'",
            "uv run would be given nothing",
            id="option-value-then-nothing",
        ),
        pytest.param(
            "uv run --python 'scripts/hooks/guard_pretooluse.py'",
            "uv run would be given nothing",
            id="script-as-an-option-value",
        ),
        pytest.param(
            "uv run -qp 'scripts/hooks/guard_pretooluse.py'",
            "uv run would be given nothing",
            id="script-as-a-clustered-option-value",
        ),
        pytest.param("uv --directory run 'scripts/hooks/guard_pretooluse.py'", "uv is given", id="run-as-a-value"),
        pytest.param(
            "uv run -m 'scripts/hooks/guard_pretooluse.py'", "uv run would run a module", id="uv-run-module"
        ),
        # A guard command that prints and exits 0 never starts the guard, and
        # Claude Code reads its exit 0 as no objection to every call.
        pytest.param(
            "uv run --help 'scripts/hooks/guard_pretooluse.py'", "uv run would print its help and exit", id="uv-run-help"
        ),
        # Review of #186's fix: uv takes only its global options before `run`,
        # and `--` there leaves it no command, so uv 0.12.15 exits 2 on each.
        pytest.param(
            "uv -- run 'scripts/hooks/guard_pretooluse.py'",
            'uv would take no command after "--"',
            id="end-of-options-before-run",
        ),
        pytest.param(
            "uv --python 3.12 run 'scripts/hooks/guard_pretooluse.py'",
            'uv would refuse "--python", an option it takes only after run',
            id="run-option-before-run",
        ),
        # `uv run --script` runs the word after it as the script.
        pytest.param(
            "uv run --script python 'scripts/hooks/guard_pretooluse.py'",
            'uv run would be given "python" as the script',
            id="script-flag-then-python",
        ),
        # A value outside the set uv's parser takes (uv 0.12.15 exits 2).
        pytest.param(
            "uv --color bogus run 'scripts/hooks/guard_pretooluse.py'",
            'uv would not take "bogus" as the value of "--color"',
            id="enum-value-uv-refuses",
        ),
        pytest.param(
            "uv run --max-recursion-depth x 'scripts/hooks/guard_pretooluse.py'",
            'uv run would not take "x" as the value of "--max-recursion-depth"',
            id="number-value-uv-refuses",
        ),
        # A script handed to a Python runs without its inline metadata: no
        # Python minimum, and the project's environment, not an isolated one.
        # `python3.12` also starts only where uv finds that program: uv
        # 0.12.15 fails to spawn it, with a 3.12 it manages installed, when it
        # selects another Python.
        pytest.param(
            "uv run python 'scripts/hooks/guard_pretooluse.py'",
            'uv run would hand the script to "python" without reading its inline metadata',
            id="uv-run-python",
        ),
        pytest.param(
            "ULTRACODE_HOOK=guard_pretooluse.py uv run python",
            'uv run would hand the script to "python" without reading its inline metadata',
            id="python-alone",
        ),
        pytest.param(
            "uv run python3.12 'scripts/hooks/guard_pretooluse.py'",
            'uv run would hand the script to "python3.12" without reading its inline metadata',
            id="uv-run-python3-12",
        ),
        pytest.param(
            "uv run /usr/bin/python3 'scripts/hooks/guard_pretooluse.py'",
            'uv run would hand the script to "/usr/bin/python3" without reading its inline metadata',
            id="python-by-path",
        ),
    ],
)
def test_a_guard_command_that_would_not_start_the_guard_is_not_armed(
    tmp_path: Path, command: str, shown: str
) -> None:
    root = _repo(tmp_path)
    _arm(root, guard_command=command)
    code, out = _run(root, env=_process_env(root))
    assert code == 1
    problems = out["checks"]["hooks"]["command_problems"]
    assert len(problems) == 1 and shown in problems[0], problems
    assert len(out["reasons"]) == 1, out["reasons"]


@pytest.mark.parametrize(
    "command",
    [
        pytest.param("uv run scripts/hooks/guard_pretooluse.py", id="relative-unquoted-no-space"),
        pytest.param("/opt/tools/bin/uv run '/srv/my proj/skill/scripts/hooks/guard_pretooluse.py'", id="uv-by-path"),
        pytest.param("uv run --quiet '/srv/p/scripts/hooks/guard_pretooluse.py'", id="uv-run-option"),
        pytest.param(
            "ULTRACODE_IMPL_ARTIFACTS='/srv/it'\\''s here/impl' uv run \"/srv/it's here/guard_pretooluse.py\"",
            id="a-quote-inside-a-value",
        ),
        # Issue #186: an option of uv's that takes a value, in its own word or
        # glued, starts the script. It read as a command that would not, so a
        # resume rewrote it.
        pytest.param("uv run --python 3.12 '/srv/p/scripts/hooks/guard_pretooluse.py'", id="python-option-value"),
        pytest.param("uv run -p 3.12 '/srv/p/scripts/hooks/guard_pretooluse.py'", id="short-python-option"),
        pytest.param("uv run --python=3.12 '/srv/p/scripts/hooks/guard_pretooluse.py'", id="glued-long-value"),
        pytest.param("uv run -p3.12 '/srv/p/scripts/hooks/guard_pretooluse.py'", id="glued-short-value"),
        pytest.param("uv run -qp 3.12 '/srv/p/scripts/hooks/guard_pretooluse.py'", id="clustered-short-value"),
        pytest.param(
            "uv run --with pyyaml --no-project --python 3.12 '/srv/p/scripts/hooks/guard_pretooluse.py'",
            id="several-options",
        ),
        pytest.param("uv --directory /srv/p run '/srv/p/scripts/hooks/guard_pretooluse.py'", id="option-before-run"),
        pytest.param("uv run -- '/srv/p/scripts/hooks/guard_pretooluse.py'", id="end-of-options"),
        pytest.param("uv --color=never run '/srv/p/scripts/hooks/guard_pretooluse.py'", id="enum-value-uv-takes"),
        # An option `uv run --help` does not list still takes its value.
        pytest.param(
            "uv run --python-preference only-system '/srv/p/scripts/hooks/guard_pretooluse.py'",
            id="hidden-option-value",
        ),
    ],
)
def test_a_guard_command_the_shell_splits_as_written_is_armed(tmp_path: Path, command: str) -> None:
    """Controls: what counts is how the shell splits the command, not one
    spelling of it, and the script path is never opened."""
    root = _repo(tmp_path)
    _arm(root, guard_command=command)
    code, out = _run(root, env=_process_env(root))
    assert out["reasons"] == [] and code == 0, out["reasons"]


# The read is in-process, so the many forms below cost no subprocess.
_GUARD = "'/srv/p/scripts/hooks/guard_pretooluse.py'"


@functools.cache
def _preflight_module():
    return _load("preflight_check")


# Review of #186's fix (4.1.0), final pass. The check read each leading word
# as an assignment after shlex had taken its quotes off, and read `<`, `>`,
# `||`, `;` and `&` as words. The shell does neither: a word whose name or "="
# is quoted is no assignment, so the shell runs it as the command (dash and
# bash both exit 127, "KEY=v w: not found"), and an operator runs more than
# the script or redirects it. Through dash and bash, with a stub uv that
# prints a verdict and exits 2: `< /dev/null` and `&` handed the script an
# empty stdin in place of the hook event, `|| true`, `; true` and a second
# line exited 0, `> /dev/null` dropped the verdict, `2>&1` moved the reason
# into it, and `KEY=v; uv run` ran uv without KEY. A comment that starts a
# word ends the command there and changes nothing. 4.0.0 passed each of these.
_QUOTED_ASSIGNMENT = "the shell would run %s as the command, not uv, since a word whose name or \"=\" is quoted is no assignment"


@pytest.mark.parametrize(
    "command,shown",
    [
        (f"'ULTRACODE_IMPL_ARTIFACTS=/My Projects/x' uv run {_GUARD}", '"ULTRACODE_IMPL_ARTIFACTS=/My Projects/x"'),
        (f'"ULTRACODE_IMPL_ARTIFACTS=/My Projects/x" uv run {_GUARD}', '"ULTRACODE_IMPL_ARTIFACTS=/My Projects/x"'),
        (f'ULTRACODE_IMPL_ARTIFACTS"=/x" uv run {_GUARD}', '"ULTRACODE_IMPL_ARTIFACTS=/x"'),
        (f"\\ULTRACODE_MAX_TURNS=25 uv run {_GUARD}", '"ULTRACODE_MAX_TURNS=25"'),
        (f"ULTRACODE_MAX_TURN'S'=25 uv run {_GUARD}", '"ULTRACODE_MAX_TURNS=25"'),
        # After an assignment the shell does take, a quoted one still runs.
        (f"ULTRACODE_MAX_TURNS='25' 'ULTRACODE_IMPL_ARTIFACTS=/x' uv run {_GUARD}", '"ULTRACODE_IMPL_ARTIFACTS=/x"'),
    ],
)
def test_a_quoted_assignment_is_the_command_the_shell_runs(command: str, shown: str) -> None:
    problem = _preflight_module()._command_problem(command, "guard_pretooluse.py")
    assert problem == _QUOTED_ASSIGNMENT % shown, problem


@pytest.mark.parametrize(
    "command,shown",
    [
        # Input from elsewhere than the hook event.
        (f"uv run {_GUARD} < /dev/null", '"< /dev/null"'),
        (f"uv run {_GUARD} <<EOF\n{{}}\nEOF", '"<<EOF"'),
        # Output, or the reason, sent elsewhere than where Claude Code reads it.
        (f"uv run {_GUARD} > /dev/null", '"> /dev/null"'),
        (f"uv run {_GUARD} >>/tmp/log", '">>/tmp/log"'),
        (f"uv run {_GUARD} 2>&1", '"2>&1"'),
        (f"uv run {_GUARD} 2>/dev/null", '"2>/dev/null"'),
        (f"uv run {_GUARD} &>/dev/null", '"&>/dev/null"'),
        (f"uv run {_GUARD} >| x", '">| x"'),
        (f"< /dev/null uv run {_GUARD}", '"< /dev/null"'),
    ],
)
def test_a_redirection_is_refused(command: str, shown: str) -> None:
    problem = _preflight_module()._command_problem(command, "guard_pretooluse.py")
    assert problem is not None and problem.startswith("the shell would read %s as a redirection" % shown), problem


@pytest.mark.parametrize(
    "command,shown",
    [
        (f"uv run {_GUARD} || true", '"||"'),
        (f"uv run {_GUARD} ; true", '";"'),
        (f"uv run {_GUARD}; exit 0", '";"'),
        (f"uv run {_GUARD} && true", '"&&"'),
        (f"uv run {_GUARD} &", '"&"'),
        (f"uv run {_GUARD} | cat", '"|"'),
        (f"uv run {_GUARD} |& cat", '"|&"'),
        (f"uv run {_GUARD}\ntrue", '"\\n"'),
        (f"uv run {_GUARD} > /dev/null || true", '"> /dev/null"'),  # the first operator is named
        # Before the script too: `KEY=v;` sets a variable uv never sees.
        (f"ULTRACODE_MAX_TURNS=25; uv run {_GUARD}", '";"'),
        (f"cd /srv && uv run {_GUARD}", '"&&"'),
        (f"(uv run {_GUARD})", '"("'),
    ],
)
def test_a_control_operator_is_refused(command: str, shown: str) -> None:
    problem = _preflight_module()._command_problem(command, "guard_pretooluse.py")
    assert problem is not None and problem.startswith("the shell would read %s as" % shown), problem
    if not shown.startswith('">'):
        assert problem.startswith("the shell would read %s as a control operator" % shown), problem


# Its review: the shell expands a `$` or a backtick outside single quotes
# before it runs uv, in double quotes too, and the check read each as the
# characters written. Through dash and bash, `uv run '<script>' "$(cat)"`,
# `KEY="$(cat)" uv run '<script>'` and `uv run '<script>' \`cat\`` handed
# the script an empty stdin in place of the hook event, and the real guard
# then allowed a `git commit` it denies otherwise (exit 0). `KEY=${A:- uv run
# '<script>' }` and `KEY="$(echo " uv run '<script>' ")"` are one
# assignment, so the shell ran nothing and exited 0. With X unset, `uv run -p
# $X '<script>'` handed `-p` the script, and `$'25'` reads as `25` in bash and
# `$25` in dash. Preflight writes no `$` and no backtick outside single
# quotes, and no pattern outside quotes, so any one is refused.
@pytest.mark.parametrize(
    "command,shown",
    [
        (f'uv run {_GUARD} "$(cat)"', '"$(cat)"'),
        (f'ULTRACODE_MAX_TURNS="$(cat)" uv run {_GUARD}', '"$(cat)"'),
        (f"uv run {_GUARD} `cat`", '"`cat`"'),
        (f'uv run {_GUARD} "`cat`"', '"`cat`"'),
        (f"uv run {_GUARD} $(cat)", '"$(cat)"'),
        (f"ULTRACODE_MAX_TURNS=${{A:- uv run {_GUARD} }}", json.dumps(f"${{A:- uv run {_GUARD} }}")),
        (f'ULTRACODE_MAX_TURNS="$(echo " uv run {_GUARD} ")"', json.dumps(f'$(echo " uv run {_GUARD} ")')),
        (f"uv run -p $X {_GUARD}", '"$X"'),
        (f'ULTRACODE_IMPL_ARTIFACTS="$HOME/x" uv run {_GUARD}', '"$HOME"'),
        (f"ULTRACODE_IMPL_ARTIFACTS=${{HOME}}/x uv run {_GUARD}", '"${HOME}"'),
        (f"ULTRACODE_MAX_TURNS=$((20+5)) uv run {_GUARD}", '"$((20+5))"'),
        (f'ULTRACODE_MAX_TURNS="$[20+5]" uv run {_GUARD}', '"$[20+5]"'),
        (f"ULTRACODE_MAX_TURNS=$'25' uv run {_GUARD}", json.dumps("$'25'")),
        (f'ULTRACODE_MAX_TURNS=$"25" uv run {_GUARD}', json.dumps('$"25"')),
        ('uv run "$CLAUDE_PROJECT_DIR"/scripts/hooks/guard_pretooluse.py', '"$CLAUDE_PROJECT_DIR"'),
        (f"uv run {_GUARD} $1", '"$1"'),
        (f"uv run {_GUARD} $@", '"$@"'),
        # A pattern the shell matches against file names, or bash's brace
        # expansion. In a folder holding `a` and `b.py`, through dash and
        # bash, `uv run --no-project --with * '<script>'` ran b.py as the
        # script (exit 0), and so did `--with {a,b.py}` through bash.
        (f"uv run --no-project --with * {_GUARD}", '"*"'),
        (f"uv run --no-project --with {{a,b.py}} {_GUARD}", '"{a,b.py}"'),
        (f"uv run -p 3.1? {_GUARD}", '"?"'),
        (f"uv run --with [ab].py {_GUARD}", '"[ab]"'),
        ("uv run /srv/p/scripts/hooks/guard_*.py", '"*"'),
        # Even where the shell leaves it as written: no pattern is matched in
        # an assignment, but preflight writes none outside quotes.
        (f"ULTRACODE_IMPL_ARTIFACTS=/srv/a* uv run {_GUARD}", '"*"'),
    ],
)
def test_an_expansion_is_refused(command: str, shown: str) -> None:
    problem = _preflight_module()._command_problem(command, "guard_pretooluse.py")
    assert problem is not None and problem.startswith("the shell would expand %s before uv starts" % shown), problem


@pytest.mark.parametrize(
    "command",
    [
        # The template preflight writes, and the twins of the refusals above:
        # each starts the script with the hook event, under dash and bash.
        pytest.param(f"ULTRACODE_IMPL_ARTIFACTS='/My Projects/x' uv run {_GUARD}", id="quoted-value"),
        pytest.param(f'ULTRACODE_IMPL_ARTIFACTS="/My Projects/x" uv run {_GUARD}', id="double-quoted-value"),
        pytest.param(f"ULTRACODE_IMPL_ARTIFACTS=/My\\ Projects/x uv run {_GUARD}", id="escaped-space"),
        pytest.param(f"ULTRACODE_MAX_TURNS= uv run {_GUARD}", id="empty-value"),
        # The form 4.0.0 armed: unquoted, with no space to split.
        pytest.param(
            "ULTRACODE_PROTECTED_BRANCHES=main,master ULTRACODE_MAX_TURNS=25 "
            "uv run /srv/skill/scripts/hooks/guard_pretooluse.py",
            id="4-0-0-form",
        ),
        # Operator characters inside quotes, or escaped, are part of a word.
        pytest.param("ULTRACODE_IMPL_ARTIFACTS='a|b>c;d&e' uv run " + _GUARD, id="operators-quoted"),
        pytest.param('ULTRACODE_IMPL_ARTIFACTS="(a) <b>" uv run ' + _GUARD, id="operators-double-quoted"),
        pytest.param("uv run /srv/a\\;b/scripts/hooks/guard_pretooluse.py", id="operator-escaped"),
        pytest.param("uv run '/srv/a#b/guard_pretooluse.py'", id="hash-in-a-word"),
        # A comment that starts a word ends the command and changes nothing.
        pytest.param(f"uv run {_GUARD} # armed by hand", id="trailing-comment"),
        # A line continuation joins its two lines into one word.
        pytest.param("uv run /srv/p/scripts/hooks/guard_pre\\\ntooluse.py", id="line-continuation"),
        # A `$` or a backtick the shell leaves as it is: in single quotes,
        # escaped, or a `$` that starts no expansion.
        pytest.param("ULTRACODE_IMPL_ARTIFACTS='$(cat) `cat` ${A} $HOME' uv run " + _GUARD, id="expansions-quoted"),
        pytest.param('ULTRACODE_IMPL_ARTIFACTS="\\$(cat) \\`cat\\`" uv run ' + _GUARD, id="expansions-escaped-in-dq"),
        pytest.param("ULTRACODE_IMPL_ARTIFACTS=\\$HOME uv run " + _GUARD, id="expansion-escaped"),
        pytest.param("ULTRACODE_IMPL_ARTIFACTS=a$ uv run " + _GUARD, id="dollar-ending-a-word"),
        pytest.param('ULTRACODE_IMPL_ARTIFACTS="a$" uv run ' + _GUARD, id="dollar-ending-dq"),
        pytest.param('ULTRACODE_IMPL_ARTIFACTS="a $ b" uv run ' + _GUARD, id="dollar-before-a-space"),
        pytest.param(f"uv run {_GUARD} # $(cat) in a comment", id="expansion-in-a-comment"),
        pytest.param("ULTRACODE_IMPL_ARTIFACTS='/srv/a*{b,c}[d]?' uv run " + _GUARD, id="patterns-quoted"),
        pytest.param('ULTRACODE_IMPL_ARTIFACTS="/srv/a*{b,c}[d]?" uv run ' + _GUARD, id="patterns-double-quoted"),
        pytest.param("ULTRACODE_IMPL_ARTIFACTS=/srv/a\\*\\{b\\} uv run " + _GUARD, id="patterns-escaped"),
        # A leading `~` becomes the home folder, which moves no word.
        pytest.param("uv run ~/skill/scripts/hooks/guard_pretooluse.py", id="tilde"),
    ],
)
def test_a_command_with_its_operators_quoted_starts_the_guard(command: str) -> None:
    assert _preflight_module()._command_problem(command, "guard_pretooluse.py") is None


def test_a_wholly_quoted_arming_is_not_armed(tmp_path: Path) -> None:
    """End to end, the finding's arming: every value quoted with its name.
    Each hook var reads as set in the command, and the command starts no
    hook."""
    root = _repo(tmp_path)
    env = " ".join(f"'{var}=x'" for var in _ENV_VARS)
    _arm(
        root,
        guard_command=f"{env} uv run 'scripts/hooks/guard_pretooluse.py'",
        budget_command=f"{env} uv run 'scripts/hooks/budget_stop.py'",
    )
    code, out = _run(root)
    assert code == 1 and out["armed"] is False
    problems = out["checks"]["hooks"]["command_problems"]
    assert [p.split(": ", 1)[0] for p in problems] == ["guard_pretooluse.py under PreToolUse", "budget_stop.py under Stop"]
    assert all('the shell would run "ULTRACODE_PROTECTED_BRANCHES=x" as the command, not uv' in p for p in problems)


def _through_sh(command: str, tmp_path: Path) -> tuple[int, dict | None]:
    """(exit code, what a stub uv recorded) for the command run as Claude
    Code runs a hook, through `sh -c` with the event on stdin. The stub
    records its argv and stdin, prints a verdict and exits 2, as the guard
    does on a refusal."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    record = tmp_path / "uv-call.json"
    dump = tmp_path / "dump.py"
    dump.write_text(
        "import json, os, sys\n"
        "data = {'argv': sys.argv[1:], 'stdin': sys.stdin.read()}\n"
        "with open(os.environ['UCG_STUB_OUT'], 'w', encoding='utf-8') as fh:\n"
        "    json.dump(data, fh)\n"
        "print('{\"decision\": \"deny\"}')\n"
        "sys.exit(2)\n",
        encoding="utf-8",
    )
    stub = bin_dir / "uv"
    stub.write_text(f"#!/bin/sh\nexec '{sys.executable}' '{dump}' \"$@\"\n", encoding="utf-8")
    stub.chmod(0o755)
    if record.exists():
        record.unlink()
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}", "UCG_STUB_OUT": str(record)}
    proc = subprocess.run(["sh", "-c", command], input='{"event": 1}', capture_output=True, text=True, env=env, timeout=60)
    return proc.returncode, json.loads(record.read_text(encoding="utf-8")) if record.exists() else None


@pytest.mark.skipif(os.name == "nt" or shutil.which("sh") is None, reason="runs the hook command through a POSIX sh")
@pytest.mark.parametrize(
    "command,starts",
    [
        # Each refusal above, as the shell runs it: the script never starts,
        # never reads the event, or its exit code is not what Claude Code reads.
        (f"'ULTRACODE_MAX_TURNS=25' uv run {_GUARD}", False),
        (f"uv run {_GUARD} < /dev/null", False),
        (f"uv run {_GUARD} || true", False),
        (f"uv run {_GUARD} ; true", False),
        (f'uv run {_GUARD} "$(cat)"', False),
        (f"uv run {_GUARD} `cat`", False),
        (f"ULTRACODE_MAX_TURNS=${{A:- uv run {_GUARD} }}", False),
        # Their twins start it with the event and keep its exit code.
        (f"ULTRACODE_MAX_TURNS='25' uv run {_GUARD}", True),
        (f"uv run {_GUARD} # armed by hand", True),
        (f"ULTRACODE_IMPL_ARTIFACTS='$(cat)' uv run {_GUARD}", True),
    ],
)
def test_the_shell_runs_each_form_as_the_check_reads_it(command: str, starts: bool, tmp_path: Path) -> None:
    code, call = _through_sh(command, tmp_path)
    ran = code == 2 and call is not None and call["argv"][-1].endswith("guard_pretooluse.py") and call["stdin"]
    assert bool(ran) is starts, (code, call)
    assert (_preflight_module()._command_problem(command, "guard_pretooluse.py") is None) is starts


# Review of #186's fix: once uv's options were read, a command that hands the
# script to an option which prints and exits read as one that starts it,
# though 12e0a9d refused `uv --version run`. Each form below was run against
# uv 0.12.15: it exits without running the script (0, or 2 for `uv run -V`,
# which uv run does not take).
@pytest.mark.parametrize(
    "words,shown",
    [
        ("uv --version run", "uv would print its version and exit"),
        ("uv -V run", "uv would print its version and exit"),
        ("uv -qV run", "uv would print its version and exit"),
        ("uv --help run", "uv would print its help and exit"),
        ("uv -h run", "uv would print its help and exit"),
        ("uv --show-settings run", "uv would print its settings and exit"),
        ("uv run --help", "uv run would print its help and exit"),
        ("uv run -h", "uv run would print its help and exit"),
        ("uv run -qh", "uv run would print its help and exit"),
        ("uv run --show-settings", "uv run would print its settings and exit"),
        ("uv run -V", 'uv run would refuse "-V", an option it does not take'),
        ("uv run --version", 'uv run would refuse "--version", an option it does not take'),
    ],
)
def test_a_command_that_prints_and_exits_starts_no_guard(words: str, shown: str) -> None:
    problem = _preflight_module()._command_problem(f"{words} {_GUARD}", "guard_pretooluse.py")
    assert problem is not None and problem.startswith(shown), problem


@pytest.mark.parametrize(
    "words",
    [
        # Twins: the same letters as a value, or flags that run on. Each was
        # run, and ran the script.
        "uv run -qCh=1",  # -C takes the rest, its "h" too
        "uv run -qCV=1",
        "uv run -qCm=1",
        "uv -q run",
        "uv run -q",
        # The value options `uv run --help` hides (uv 0.12.15).
        "uv run --python-preference only-system",
        "uv run --python-fetch automatic",
        "uv run --preview-features python-upgrade",
        "uv run --preview-feature python-upgrade",
        "uv run --trusted-host example.org",
        "uv run --max-recursion-depth 10",
        "uv --python-preference only-system run",
    ],
)
def test_a_command_whose_options_run_on_starts_the_guard(words: str) -> None:
    assert _preflight_module()._command_problem(f"{words} {_GUARD}", "guard_pretooluse.py") is None


# Review of #186's fix (4.1.0): the options were read with one table on both
# sides of `run`, `--` ended them before it, any option was read as one uv
# takes with any value, and any word that looked like a Python as the
# interpreter the script is handed to. Each form below was run as Claude Code
# runs a hook (`sh -c`) against uv 0.12.15. All but the interpreter forms
# started no script: uv refused the command and exited 2, found no
# `python3.12` to spawn, or (`uv run --script`) handed Python the word
# "python" as the script. A form that hands the script to a Python is refused
# even where it starts (`uv run python`, `python3` where it is on PATH): uv
# then runs the script without its inline metadata, so the Python minimum
# does not hold (uv ran 3.10 where a `.python-version` named it) and the
# script runs in the project's environment, which uv syncs first (a project
# that fails to build stops it, exit 1). The re-merge rewrites it to
# `uv run '<script>'`.
@pytest.mark.parametrize(
    "words,shown",
    [
        # Before `run`, uv takes its global options alone.
        ("uv -- run", 'uv would take no command after "--"'),
        ("uv -q -- run", 'uv would take no command after "--"'),
        ("uv --python 3.12 run", 'uv would refuse "--python", an option it takes only after run'),
        ("uv -p 3.12 run", 'uv would refuse "-p", an option it takes only after run'),
        ("uv -qp 3.12 run", 'uv would refuse "-p", an option it takes only after run'),
        ("uv --with x run", 'uv would refuse "--with", an option it takes only after run'),
        ("uv -w x run", 'uv would refuse "-w", an option it takes only after run'),
        ("uv --bogus run", 'uv would refuse "--bogus", an option it does not take'),
        ("uv --offline=true run", 'uv would refuse "--offline=true", a value for an option that takes none'),
        ("uv --directory -x run", 'uv would not take "-x" as the value of "--directory"'),
        ("uv --offline --offline run", 'uv would refuse "--offline" twice'),
        ("uv -n --no-cache-dir run", 'uv would refuse "--no-cache" twice'),
        ("uv -q -v run", 'uv would refuse "--quiet" beside "--verbose"'),
        ("uv --color never --no-color run", 'uv would refuse "--color" beside "--no-color"'),
        # After it, `uv run`'s own options join them, and no other.
        ("uv run --bogus", 'uv run would refuse "--bogus", an option it does not take'),
        ("uv run -Z", 'uv run would refuse "-Z", an option it does not take'),
        ("uv run --no-project=1", 'uv run would refuse "--no-project=1", a value for an option that takes none'),
        ("uv run --python -q", 'uv run would not take "-q" as the value of "--python"'),
        ("uv run -p --", 'uv run would not take "--" as the value of "-p"'),
        ("uv run --with --", 'uv run would not take "--" as the value of "--with"'),
        ("uv run --python 3.12 -p 3.13", 'uv run would refuse "--python" twice'),
        ("uv run --script --script", 'uv run would refuse "--script" twice'),
        ("uv run -ss", 'uv run would refuse "--script" twice'),
        ("uv run --locked --frozen", 'uv run would refuse "--locked" beside "--frozen"'),
        ("uv run -s --gui-script", 'uv run would refuse "--script" beside "--gui-script"'),
        ("uv run -q -v", 'uv run would refuse "--quiet" beside "--verbose"'),
        ("uv run --no-project --package x", 'uv run would refuse "--no-project" beside "--package"'),
        # Review of #186's fix (4.1.0), final pass: the pairs uv 0.12.15
        # refuses in one place that the table missed, each found by running
        # every pair of its options, on each side of `run`, through `sh -c`.
        ("uv run --managed-python --python-preference managed", 'uv run would refuse "--managed-python" beside'),
        ("uv run --python-preference managed --no-managed-python", 'uv run would refuse "--python-preference" beside'),
        ("uv --managed-python --python-preference managed run", 'uv would refuse "--managed-python" beside'),
        ("uv run --offline --refresh", 'uv run would refuse "--offline" beside "--refresh"'),
        ("uv run --refresh-package x --offline", 'uv run would refuse "--refresh-package" beside "--offline"'),
        ("uv run --allow-python-downloads --no-python-downloads", 'uv run would refuse "--allow-python-downloads" beside'),
        ("uv --no-python-downloads --allow-python-downloads run", 'uv would refuse "--no-python-downloads" beside'),
        # And those it refuses across `run`, one before it and one after.
        ("uv --offline run --no-offline", 'uv would refuse "--offline" before run beside "--no-offline" after it'),
        ("uv --no-offline run --offline", 'uv would refuse "--no-offline" before run beside "--offline" after it'),
        ("uv --preview run --no-preview", 'uv would refuse "--preview" before run beside "--no-preview" after it'),
        ("uv --no-preview run --preview", 'uv would refuse "--no-preview" before run beside "--preview" after it'),
        ("uv --native-tls run --no-native-tls", 'uv would refuse "--native-tls" before run beside "--no-native-tls"'),
        ("uv --no-native-tls run --native-tls", 'uv would refuse "--no-native-tls" before run beside "--native-tls"'),
        ("uv --system-certs run --no-system-certs", 'uv would refuse "--system-certs" before run beside'),
        ("uv --no-system-certs run --system-certs", 'uv would refuse "--no-system-certs" before run beside'),
        ("uv --allow-python-downloads run --no-python-downloads", 'uv would refuse "--allow-python-downloads" before'),
        ("uv --offline run --refresh", 'uv would refuse "--offline" before run beside "--refresh" after it'),
        ("uv --offline run --refresh-package x", 'uv would refuse "--offline" before run beside "--refresh-package"'),
        ("uv --python-preference managed run --managed-python", 'uv would refuse "--python-preference" before run'),
        ("uv --managed-python run --python-preference managed", 'uv would refuse "--managed-python" before run'),
        ("uv --no-managed-python run --python-preference managed", 'uv would refuse "--no-managed-python" before'),
        ("uv -q --offline run -v --no-offline", 'uv would refuse "--offline" before run beside "--no-offline" after it'),
        # A value outside the set uv's parser takes, or no whole number in
        # range: a usage error, exit 2. Case counts, and a name uv's config
        # files take (`auto` for `--python-fetch`) is not one its parser does.
        ("uv --color bogus run", 'uv would not take "bogus" as the value of "--color"'),
        ("uv run --color bogus", 'uv run would not take "bogus" as the value of "--color"'),
        ("uv run --color=AUTO", 'uv run would not take "AUTO" as the value of "--color"'),
        ("uv --python-fetch auto run", 'uv would not take "auto" as the value of "--python-fetch"'),
        ("uv run --python-preference bogus", 'uv run would not take "bogus" as the value of "--python-preference"'),
        ("uv run --link-mode bogus", 'uv run would not take "bogus" as the value of "--link-mode"'),
        ("uv run --resolution bogus", 'uv run would not take "bogus" as the value of "--resolution"'),
        ("uv run --prerelease bogus", 'uv run would not take "bogus" as the value of "--prerelease"'),
        ("uv run --index-strategy bogus", 'uv run would not take "bogus" as the value of "--index-strategy"'),
        ("uv run --keyring-provider auto", 'uv run would not take "auto" as the value of "--keyring-provider"'),
        ("uv run --fork-strategy fewer-forks", 'uv run would not take "fewer-forks" as the value of "--fork-strategy"'),
        ("uv run --python-platform bogus", 'uv run would not take "bogus" as the value of "--python-platform"'),
        (
            "uv run --python-platform x8664-manylinux2014",
            'uv run would not take "x8664-manylinux2014" as the value of "--python-platform"',
        ),
        ("uv run --max-recursion-depth x", 'uv run would not take "x" as the value of "--max-recursion-depth"'),
        ("uv run --max-recursion-depth 5.0", 'uv run would not take "5.0" as the value of "--max-recursion-depth"'),
        ("uv run --max-recursion-depth=-1", 'uv run would not take "-1" as the value of "--max-recursion-depth"'),
        (
            "uv run --max-recursion-depth 4294967296",
            'uv run would not take "4294967296" as the value of "--max-recursion-depth"',
        ),
        ("uv run --max-recursion-depth=", 'uv run would not take "" as the value of "--max-recursion-depth"'),
        # `--script`, `-s` or `--gui-script` makes the next word the script.
        ("uv run --script python", 'uv run would be given "python" as the script'),
        ("uv run -s python", 'uv run would be given "python" as the script'),
        ("uv run -qs python", 'uv run would be given "python" as the script'),
        ("uv run --gui-script python", 'uv run would be given "python" as the script'),
        # A Python handed the script, by any name, in any case, or by path,
        # with or without its own options: those that start it included.
        ("uv run python", 'uv run would hand the script to "python" without reading its inline metadata'),
        ("uv run PYTHON", 'uv run would hand the script to "PYTHON" without reading its inline metadata'),
        ("uv run -- python", 'uv run would hand the script to "python" without reading its inline metadata'),
        ("uv run --python 3.12 python", 'uv run would hand the script to "python" without reading'),
        ("uv run python -u", 'uv run would hand the script to "python" without reading its inline metadata'),
        ("uv run python -V", 'uv run would hand the script to "python" without reading its inline metadata'),
        ("uv run python -m", 'uv run would hand the script to "python" without reading its inline metadata'),
        ("uv run python3", 'uv run would hand the script to "python3" without reading its inline metadata'),
        ("uv run python3.12", 'uv run would hand the script to "python3.12" without reading its inline metadata'),
        ("uv run pythonw", 'uv run would hand the script to "pythonw" without reading its inline metadata'),
        ("uv run python.exe", 'uv run would hand the script to "python.exe" without reading its inline metadata'),
        ("uv run /usr/bin/python", 'uv run would hand the script to "/usr/bin/python" without reading'),
        (r"uv run 'C:\Python311\python.exe'", r'uv run would hand the script to "C:\\Python311\\python.exe"'),
    ],
)
def test_a_command_uv_would_refuse_or_run_without_the_scripts_metadata_starts_no_guard(
    words: str, shown: str
) -> None:
    problem = _preflight_module()._command_problem(f"{words} {_GUARD}", "guard_pretooluse.py")
    assert problem is not None and problem.startswith(shown), problem


def test_a_python_handed_the_script_is_refused_for_the_metadata_it_skips() -> None:
    """The problem names both losses, so the operator reading the reason knows
    why a command that starts the guard is rewritten."""
    problem = _preflight_module()._command_problem(f"uv run python {_GUARD}", "guard_pretooluse.py")
    assert problem is not None
    assert "the Python minimum its header sets would not hold" in problem
    assert "the project's environment, where there is one, not an isolated one" in problem


def test_the_pairs_are_the_ones_uv_0_12_15_refuses() -> None:
    """Pinned as measured: every pair of uv's options (by the name uv gives
    each), given on one side of `run` and across it, run through `sh -c`
    against uv 0.12.15 with a value each takes alone. These pairs, and only
    these, exited 2 with "cannot be used with" or "cannot be used together".
    In one place uv refuses `--quiet --verbose` and `--color --no-color`, not
    across `run`; across it, each flag and its negation that uv reads as one
    setting, which in one place it reads last-wins (`--offline --no-offline`),
    but for `--allow-python-downloads`. A change here is a change of uv's, to
    measure again."""
    module = _preflight_module()
    assert module._UV_CONFLICTS == {
        frozenset(pair)
        for pair in (
            ("--all-extras", "--extra"), ("--all-extras", "--only-group"), ("--all-groups", "--only-dev"),
            ("--all-groups", "--only-group"), ("--all-packages", "--package"),
            ("--allow-python-downloads", "--no-python-downloads"), ("--color", "--no-color"),
            ("--dev", "--only-group"), ("--extra", "--only-group"), ("--frozen", "--locked"),
            ("--frozen", "--no-sources"), ("--frozen", "--upgrade"), ("--group", "--only-dev"),
            ("--group", "--only-group"), ("--gui-script", "--script"), ("--locked", "--upgrade"),
            ("--managed-python", "--python-preference"), ("--no-dev", "--only-dev"),
            ("--no-managed-python", "--python-preference"), ("--no-project", "--package"),
            ("--offline", "--refresh"), ("--offline", "--refresh-package"), ("--quiet", "--verbose"),
        )
    }
    assert module._UV_ACROSS_CONFLICTS == {
        frozenset(pair)
        for pair in (
            ("--allow-python-downloads", "--no-python-downloads"), ("--managed-python", "--python-preference"),
            ("--native-tls", "--no-native-tls"), ("--no-managed-python", "--python-preference"),
            ("--offline", "--no-offline"), ("--offline", "--refresh"), ("--offline", "--refresh-package"),
            ("--preview", "--no-preview"), ("--system-certs", "--no-system-certs"),
        )
    }


def test_the_value_sets_are_the_ones_uv_0_12_15_takes() -> None:
    """Pinned as measured: clap's names and aliases, hidden ones included,
    each of which started the script, while every other value tried exited 2.
    A change here is a change of uv's, to measure again."""
    choices = _preflight_module()._UV_CHOICES
    assert {name: len(values) for name, values in choices.items()} == {
        "--color": 3, "--fork-strategy": 2, "--index-strategy": 5, "--keyring-provider": 2, "--link-mode": 5,
        "--prerelease": 5, "--python-fetch": 3, "--python-preference": 4, "--resolution": 3, "--python-platform": 137,
    }
    assert choices["--index-strategy"] >= {"first-match", "unsafe-any-match"}  # hidden aliases
    assert choices["--link-mode"] >= {"reflink"}
    platforms = choices["--python-platform"]
    assert {"linux", "manylinux_2_28_x86_64", "s390x-manylinux_2_17", "manylinux_2_40_loongarch64"} <= platforms
    assert not {"x8664-manylinux2014", "Linux", "loongarch64-manylinux_2_35"} & platforms
    assert _preflight_module()._UV_NUMBERS == {"--max-recursion-depth": 4294967295}


@pytest.mark.parametrize(
    "words",
    [
        # Twins of the refusals above, each run against uv 0.12.15, each
        # starting the script.
        "uv -qq run",
        "uv run -qq",
        "uv --offline run --offline",  # twice, but once in each place
        "uv -q run -v",  # together, but in two places
        "uv --color never run",
        "uv --color=never run",
        "uv --no-cache run -n",
        "uv --isolated run --isolated",
        "uv --directory /srv/p --project /srv/p run",
        "uv run --with a --with b",
        "uv run -w a -w b",
        "uv run --script",
        "uv run -s",
        "uv run --gui-script",
        "uv run --color=always",
        "uv --python-fetch manual run",
        "uv --python-preference=only-managed run --python-preference system",
        # Twins of the final pass's refusals: uv 0.12.15 took each.
        "uv run --offline --no-offline",  # the last one wins, in one place
        "uv run --no-preview --preview",
        "uv --native-tls --no-native-tls run",
        "uv --offline run --offline",
        "uv --color never run --no-color",  # refused in one place only
        "uv --managed-python run --no-managed-python",
        "uv --python-preference managed run --python-preference system",
        "uv run --offline --no-refresh",
        "uv run --link-mode reflink",  # a hidden alias
        "uv run --index-strategy unsafe-any-match",  # another
        "uv run --keyring-provider subprocess",
        "uv run --fork-strategy fewest",
        "uv run --resolution lowest-direct",
        "uv run --prerelease if-necessary-or-explicit",
        "uv run --python-platform manylinux_2_28_x86_64",
        "uv run --python-platform s390x-manylinux_2_17",  # hidden from help
        "uv run --max-recursion-depth 4294967295",
        "uv run --max-recursion-depth=+5",
        "uv run --max-recursion-depth=-0",
        "uv run --max-recursion-depth 007",
        # Past the digits Python's int() reads from one string by default.
        pytest.param("uv run --max-recursion-depth=" + "0" * 5000 + "7", id="number-with-5000-leading-zeros"),
    ],
)
def test_a_command_uv_takes_as_written_starts_the_guard(words: str) -> None:
    assert _preflight_module()._command_problem(f"{words} {_GUARD}", "guard_pretooluse.py") is None


# Review of #186's fix (4.1.0), second pass. Each form below was run as Claude
# Code runs a hook (`sh -c`, hook JSON on stdin) against uv 0.12.15, beside a
# script whose header sets `requires-python = ">=3.11"`:
# - `--frozen` or `--locked` makes uv look for the script's lockfile, which
#   preflight never writes and the skill does not ship: "Unable to find
#   lockfile for Python script", exit 2, in a project folder and out of one.
# - A Python request uv takes runs the script on the Python it selects, the
#   newest installed one the request admits, with only a warning when the
#   header does not allow it: `--python 3.10` ran 3.10.21, `-p 3.9` ran 3.9.25
#   (where the real guard crashes at import, exit 1), `--python '<=3.11'` ran
#   3.10.21 with no 3.11.0 installed. A request passes only when every Python
#   it admits meets the minimum, so that it holds on any machine.
# - uv's parser refuses an empty value for most options, in its own word or
#   glued (`--package ''`, `--extra=`), exit 2, and takes one for the others.
@pytest.mark.parametrize(
    "words,shown",
    [
        ("uv run --frozen", 'uv run would find no lockfile for the script, which "--frozen" needs'),
        ("uv run --locked", 'uv run would find no lockfile for the script, which "--locked" needs'),
        ("uv run -q --frozen", 'uv run would find no lockfile for the script, which "--frozen" needs'),
        ("uv run --no-sync --locked", 'uv run would find no lockfile for the script, which "--locked" needs'),
        ("uv run --frozen --script", 'uv run would find no lockfile for the script, which "--frozen" needs'),
        # Below the minimum, in each spelling uv reads as a version.
        ("uv run --python 3.10", 'uv run would let "--python 3.10" select a Python below the 3.11'),
        ("uv run -p 3.9", 'uv run would let "-p 3.9" select a Python below the 3.11'),
        ("uv run -p3.10", 'uv run would let "-p 3.10" select a Python below the 3.11'),
        ("uv run -qp 3.10", 'uv run would let "-p 3.10" select a Python below the 3.11'),
        ("uv run --python=3.10.21", 'uv run would let "--python 3.10.21" select a Python below the 3.11'),
        ("uv run --python ' 3.10 '", 'uv run would let "--python 3.10" select a Python below the 3.11'),
        ("uv run --python 03.10", 'uv run would let "--python 03.10" select a Python below'),
        ("uv run --python v3.10", 'uv run would let "--python v3.10" select a Python below'),
        ("uv run --python 310", 'uv run would let "--python 310" select a Python below'),
        ("uv run --python 39", 'uv run would let "--python 39" select a Python below'),
        ("uv run --python 3.1", 'uv run would let "--python 3.1" select a Python below'),
        ("uv run --python 2", 'uv run would let "--python 2" select a Python below'),
        ("uv run --python cpython@3.10", 'uv run would let "--python cpython@3.10" select a Python below'),
        ("uv run --python CPython@3.9", 'uv run would let "--python CPython@3.9" select a Python below'),
        ("uv run --python cpython3.10", 'uv run would let "--python cpython3.10" select a Python below'),
        ("uv run --python cpython-3.10", 'uv run would let "--python cpython-3.10" select a Python below'),
        ("uv run --python cp310", 'uv run would let "--python cp310" select a Python below'),
        ("uv run --python cp-3.10", 'uv run would let "--python cp-3.10" select a Python below'),
        ("uv run --python python3.10", 'uv run would let "--python python3.10" select a Python below'),
        ("uv run --python python@3.10", 'uv run would let "--python python@3.10" select a Python below'),
        ("uv run --python python39", 'uv run would let "--python python39" select a Python below'),
        ("uv run --python 3.10+gil", 'uv run would let "--python 3.10+gil" select a Python below'),
        ("uv run --python 3.10t", 'uv run would let "--python 3.10t" select a Python below'),
        ("uv run --python 3.10rc1", 'uv run would let "--python 3.10rc1" select a Python below'),
        ("uv run --python pypy3.10", 'uv run would let "--python pypy3.10" select a Python below'),
        (
            "uv run --python cpython-3.10-linux-x86_64-gnu",
            'uv run would let "--python cpython-3.10-linux-x86_64-gnu" select a Python below',
        ),
        ("uv run --python '<3.11'", 'uv run would let "--python <3.11" select a Python below'),
        ("uv run --python '<=3.11'", 'uv run would let "--python <=3.11" select a Python below'),
        ("uv run --python '==3.10.*'", 'uv run would let "--python ==3.10.*" select a Python below'),
        ("uv run --python '~=3.10.0'", 'uv run would let "--python ~=3.10.0" select a Python below'),
        ("uv run --python '>=3.9,<3.11'", 'uv run would let "--python >=3.9,<3.11" select a Python below'),
        ("uv run --python 'cpython@<3.11'", 'uv run would let "--python cpython@<3.11" select a Python below'),
        # Admitting one below the minimum is enough: uv picks among what the
        # machine has installed, not what the header allows.
        ("uv run --python 3", 'uv run would let "--python 3" select a Python below'),
        ("uv run --python python3", 'uv run would let "--python python3" select a Python below'),
        ("uv run --python cpython", 'uv run would let "--python cpython" select a Python below'),
        ("uv run --python python", 'uv run would let "--python python" select a Python below'),
        ("uv run --python any", 'uv run would let "--python any" select a Python below'),
        ("uv run --python '>=3.9'", 'uv run would let "--python >=3.9" select a Python below'),
        ("uv run --python '>3.10'", 'uv run would let "--python >3.10" select a Python below'),
        ("uv run --python '~=3.10'", 'uv run would let "--python ~=3.10" select a Python below'),
        ("uv run --python '<3.12'", 'uv run would let "--python <3.12" select a Python below'),
        ("uv run --python '!=3.12'", 'uv run would let "--python !=3.12" select a Python below'),
        # An empty value uv's parser refuses.
        ("uv run --package ''", 'uv run would not take "" as the value of "--package"'),
        ("uv run --extra ''", 'uv run would not take "" as the value of "--extra"'),
        ("uv run --extra=", 'uv run would not take "" as the value of "--extra"'),
        ("uv run -C ''", 'uv run would not take "" as the value of "-C"'),
        ("uv run -P ''", 'uv run would not take "" as the value of "-P"'),
        ("uv run --upgrade-package=", 'uv run would not take "" as the value of "--upgrade-package"'),
        ("uv --directory '' run", 'uv would not take "" as the value of "--directory"'),
        ("uv --cache-dir= run", 'uv would not take "" as the value of "--cache-dir"'),
        ("uv --preview-feature '' run", 'uv would not take "" as the value of "--preview-feature"'),
        ("uv run --directory ''", 'uv run would not take "" as the value of "--directory"'),
        # Review of #186's fix (4.1.0), final pass: clap takes `-p=3.9` as the
        # value 3.9, the "=" stripped, in a cluster too, and uv reads a
        # request with whitespace after the implementation name (`cpython
        # 3.10`, `cpython@ 3.10`, `cpython- 3.10`, `cpython >=3.9`). uv 0.12.15
        # ran each on 3.9 or 3.10 with only a warning, and refused `-C=` and
        # `-P=` ("invalid value ''"), exit 2. The check passed all of them.
        ("uv run -p=3.9", 'uv run would let "-p 3.9" select a Python below the 3.11'),
        ("uv run -p=3.10", 'uv run would let "-p 3.10" select a Python below the 3.11'),
        ("uv run -qp=3.9", 'uv run would let "-p 3.9" select a Python below the 3.11'),
        ("uv run --python 'cpython 3.10'", 'uv run would let "--python cpython 3.10" select a Python below'),
        ("uv run --python 'python 3.10'", 'uv run would let "--python python 3.10" select a Python below'),
        ("uv run --python 'cp 3.9'", 'uv run would let "--python cp 3.9" select a Python below'),
        ("uv run --python 'CPython 3.10'", 'uv run would let "--python CPython 3.10" select a Python below'),
        ("uv run --python 'cpython  3.10'", 'uv run would let "--python cpython  3.10" select a Python below'),
        ("uv run --python 'cpython\t3.10'", 'uv run would let "--python cpython\t3.10" select a Python below'),
        ("uv run --python 'cpython@ 3.10'", 'uv run would let "--python cpython@ 3.10" select a Python below'),
        ("uv run --python 'python@ 3.9'", 'uv run would let "--python python@ 3.9" select a Python below'),
        ("uv run --python 'cpython- 3.10'", 'uv run would let "--python cpython- 3.10" select a Python below'),
        ("uv run --python 'cpython v3.10'", 'uv run would let "--python cpython v3.10" select a Python below'),
        ("uv run --python 'python 39'", 'uv run would let "--python python 39" select a Python below'),
        ("uv run --python 'cpython 3.10 '", 'uv run would let "--python cpython 3.10" select a Python below'),
        ("uv run --python 'cpython >=3.9'", 'uv run would let "--python cpython >=3.9" select a Python below'),
        ("uv run --python 'python <3.12'", 'uv run would let "--python python <3.12" select a Python below'),
        ("uv run --python 'cpython@ <3.11'", 'uv run would let "--python cpython@ <3.11" select a Python below'),
        # Its review: a "-" joins a name to a set of specifiers as it joins one
        # to a version. uv 0.12.15 ran `cpython-<3.11`, `cp-<3.11`,
        # `cpython- <3.11`, `CPython-<3.11`, `cpython-<v3.11`,
        # `cpython-<3.11,>=3.10`, `cpython-==3.10` and `cp-==3.10` on
        # 3.10.21, `cpython-<=3.10` on 3.9.25 and `pypy-<3.11` on PyPy 3.10,
        # each with only a warning. `cpython->=3.9`, `-~=3.10` and `-!=3.12`
        # admit one below the minimum too, though uv picked a newer one on the
        # machine it was measured on. The check passed them all.
        ("uv run --python 'cpython-<3.11'", 'uv run would let "--python cpython-<3.11" select a Python below'),
        ("uv run --python 'cpython-<=3.10'", 'uv run would let "--python cpython-<=3.10" select a Python below'),
        ("uv run -p 'cp-==3.10'", 'uv run would let "-p cp-==3.10" select a Python below'),
        ("uv run --python 'cp-<3.11'", 'uv run would let "--python cp-<3.11" select a Python below'),
        ("uv run --python 'cpython- <3.11'", 'uv run would let "--python cpython- <3.11" select a Python below'),
        ("uv run --python 'CPython-<3.11'", 'uv run would let "--python CPython-<3.11" select a Python below'),
        ("uv run --python 'cpython-<v3.11'", 'uv run would let "--python cpython-<v3.11" select a Python below'),
        (
            "uv run --python 'cpython-<3.11,>=3.10'",
            'uv run would let "--python cpython-<3.11,>=3.10" select a Python below',
        ),
        ("uv run --python 'cpython->=3.9'", 'uv run would let "--python cpython->=3.9" select a Python below'),
        ("uv run --python 'cpython-~=3.10'", 'uv run would let "--python cpython-~=3.10" select a Python below'),
        ("uv run --python 'cpython-!=3.12'", 'uv run would let "--python cpython-!=3.12" select a Python below'),
        ("uv run --python 'pypy-<3.11'", 'uv run would let "--python pypy-<3.11" select a Python below'),
        ("uv run -C=", 'uv run would not take "" as the value of "-C"'),
        ("uv run -P=", 'uv run would not take "" as the value of "-P"'),
        ("uv run -qC=", 'uv run would not take "" as the value of "-C"'),
    ],
)
def test_a_command_with_no_lockfile_an_older_python_or_an_empty_value_starts_no_guard(words: str, shown: str) -> None:
    problem = _preflight_module()._command_problem(f"{words} {_GUARD}", "guard_pretooluse.py")
    assert problem is not None and problem.startswith(shown), problem


def test_an_older_python_is_refused_for_the_minimum_it_skips() -> None:
    """The problem says why a command that may start the guard is rewritten."""
    problem = _preflight_module()._command_problem(f"uv run --python 3.10 {_GUARD}", "guard_pretooluse.py")
    assert problem is not None
    assert "below the 3.11 minimum the script's header sets" in problem
    assert "uv runs the script on one with only a warning, so that minimum would not hold" in problem


@pytest.mark.parametrize(
    "words",
    [
        # Twins of the refusals above, each run against uv 0.12.15, each
        # starting the script on a Python the header allows.
        "uv run --no-frozen",
        "uv run --no-locked",
        "uv run --python 3.11",
        "uv run --python 3.12",
        "uv run -p 3.12",
        "uv run -p3.12",
        "uv run --python=3.12.14",
        "uv run --python 0312",
        "uv run --python 3.012",
        "uv run --python V3.12",
        "uv run --python 311",
        "uv run --python 312",
        "uv run --python cp311",
        "uv run --python CPython@3.12",
        "uv run --python cpythonv3.12",
        "uv run --python cpython-3.12.14-linux-x86_64-gnu",
        "uv run --python python3.12",
        "uv run --python python@3.12",
        "uv run --python 3.12+gil",
        "uv run --python 3.12-linux",
        "uv run --python '>=3.11'",
        "uv run --python '>3.11'",
        "uv run --python '~=3.11'",
        "uv run --python '==3.12.*'",
        "uv run --python '>=3.11,<3.13'",
        "uv run --python '>= 3.11 , < 3.13'",
        "uv run --python 'cpython>=3.11'",
        # No request at all: the header chooses the Python.
        "uv run --python ''",
        "uv run --python=",
        "uv run -p ''",
        # A path or a program name names no version; not judged.
        "uv run --python /usr/bin/python3.12",
        r"uv run --python 'C:\Python312\python.exe'",
        # An empty value uv takes.
        "uv run --with ''",
        "uv run -w ''",
        "uv run --with-requirements=",
        "uv run --index-url ''",
        "uv run -i ''",
        "uv run -f ''",
        "uv run --env-file=",
        "uv --trusted-host '' run",
        "uv --allow-insecure-host= run",
        # Twins of the final pass's refusals, each run against uv 0.12.15:
        # each started the script on a Python the header allows.
        "uv run -p=3.12",
        "uv run -qp=3.12",
        "uv run -p=",  # no request: the header chooses
        "uv run -w=",  # an empty value uv takes
        "uv run --python 'cpython 3.12'",
        "uv run --python 'python 3.12'",
        "uv run --python 'cpython@ 3.12'",
        "uv run -p 'cp 3.12'",
        "uv run --python 'cpython >= 3.11'",
        # Twins of its review's: each ran the script on 3.11 or later.
        "uv run --python 'cpython->=3.11'",
        "uv run -p 'cp->=3.12'",
        "uv run --python 'cpython- >=3.11'",
        "uv run --python 'cpython->=3.11,<3.14'",
        "uv run --python 'cpython-==3.12.*'",
        "uv run --python 'pypy->=3.11'",
    ],
)
def test_a_command_with_a_python_the_header_allows_starts_the_guard(words: str) -> None:
    assert _preflight_module()._command_problem(f"{words} {_GUARD}", "guard_pretooluse.py") is None


def test_the_python_minimum_is_the_one_each_hook_s_header_sets() -> None:
    """The minimum a `--python` request is read against is the hooks' own: a
    header that moves it makes this a value to move with it."""
    module = _preflight_module()
    assert module._SCRIPT_PYTHON_MINIMUM == (3, 11)
    for script in ("guard_pretooluse.py", "budget_stop.py"):
        text = (SCRIPTS / "hooks" / script).read_text(encoding="utf-8")
        header = text.split("# /// script\n", 1)[1].split("# ///\n", 1)[0]
        assert '# requires-python = ">=3.11,<3.16"\n' in header, script


def test_the_options_that_take_an_empty_value_are_the_ones_uv_0_12_15_takes() -> None:
    """Pinned as measured: every value option of uv's, given an empty value in
    its own word and glued, on the side of `run` it is taken on. These started
    the script; every other one exited 2 ("a value is required" or "invalid
    value ''"). A change here is a change of uv's, to measure again."""
    module = _preflight_module()
    assert module._UV_EMPTY_OK == {
        "--allow-insecure-host", "--default-index", "--env-file", "--extra-index-url", "--find-links", "--index",
        "--index-url", "--python", "--with", "--with-editable", "--with-requirements",
    }
    for option in sorted(module._UV_GLOBAL_VALUES | module._UV_RUN_VALUES):
        words = f"uv run {option} '' {_GUARD}" if option in module._UV_RUN_VALUES else f"uv {option} '' run {_GUARD}"
        takes_it = module._UV_ALIASES.get(option, option) in module._UV_EMPTY_OK
        assert (module._command_problem(words, "guard_pretooluse.py") is None) == takes_it, option


def test_a_lockfile_option_or_an_older_python_fails_the_arming(tmp_path: Path) -> None:
    """End to end: each names its command, under its event."""
    root = _repo(tmp_path)
    _arm(
        root,
        guard_command="uv run --frozen 'scripts/hooks/guard_pretooluse.py'",
        budget_command="uv run --python 3.9 'scripts/hooks/budget_stop.py'",
    )
    code, out = _run(root, env=_process_env(root))
    assert code == 1 and out["armed"] is False
    problems = out["checks"]["hooks"]["command_problems"]
    assert len(problems) == 2, problems
    assert problems[0].startswith('guard_pretooluse.py under PreToolUse: uv run would find no lockfile')
    assert problems[1].startswith('budget_stop.py under Stop: uv run would let "--python 3.9" select a Python below')
    assert len(out["reasons"]) == 1, out["reasons"]


# --- arming: the Claude Code version -----------------------------------------
# Issue #186: the guard's `"onFailure": "block"` does nothing before Claude
# Code 2.1.295, which ignores the key, and a fresh preflight refuses to launch
# below it. A resume never ran `claude --version`, so a run in flight on an
# older Claude Code re-armed with the key and the assertion passed.

_VERSION_REASON = "Claude Code "


def _version_reason(out: dict) -> str:
    matches = [r for r in out["reasons"] if r.startswith(_VERSION_REASON)]
    assert len(matches) == 1, out["reasons"]
    return matches[0]


def test_a_claude_code_below_the_floor_is_not_armed(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root)
    code, out = _run(root, claude_version="2.1.294 (Claude Code)")
    assert code == 1 and out["armed"] is False
    version = out["checks"]["cc_version"]
    assert version == {
        "version": "2.1.294 (Claude Code)",
        "read": True,
        "minimum": "2.1.295",
        "below": ["hook-onFailure>=2.1.295"],
        "ok": False,
    }
    reason = _version_reason(out)
    # The same words the fresh preflight's cc_version blocker uses, then why
    # a resume stops on it rather than fixing it.
    assert reason.startswith("Claude Code 2.1.294 (Claude Code) is below the minimum for: hook-onFailure>=2.1.295")
    assert '"onFailure": "block"' in reason
    assert "claude update" in reason
    assert "A resume does not fix this" in reason
    assert "Escalate the story about to be driven" in reason
    # Every other fact about this arming holds.
    assert len(out["reasons"]) == 1, out["reasons"]
    assert out["checks"]["hooks"]["ok"] is True


def test_a_claude_code_below_every_floor_names_each(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root)
    code, out = _run(root, claude_version="2.1.50")
    assert code == 1
    assert out["checks"]["cc_version"]["below"] == [
        "/goal>=2.1.139",
        "workflows>=2.1.154",
        "auto-memory>=2.1.59",
        "hook-onFailure>=2.1.295",
    ]


@pytest.mark.parametrize("version", ["2.1.295 (Claude Code)", "2.1.316 (Claude Code)", "2.2.0", "3.0.0"])
def test_a_claude_code_at_or_past_the_floor_is_armed(tmp_path: Path, version: str) -> None:
    root = _repo(tmp_path)
    _arm(root)
    code, out = _run(root, claude_version=version)
    assert out["reasons"] == [] and code == 0, out["reasons"]
    assert out["checks"]["cc_version"]["ok"] is True
    assert out["checks"]["cc_version"]["below"] == []


@pytest.mark.parametrize("version", [None, "Claude Code (dev build)"])
def test_a_version_it_cannot_read_is_reported_and_fails_nothing(tmp_path: Path, version: str | None) -> None:
    """A spawn `drive_epic.py --claude-bin` started may have no `claude` on its
    PATH, and its fresh preflight read the version at launch: an unreadable
    version is reported, and the resume goes on."""
    root = _repo(tmp_path)
    _arm(root)
    code, out = _run(root, claude_version=version)
    assert out["reasons"] == [] and code == 0, out["reasons"]
    assert out["checks"]["cc_version"] == {
        "version": version,
        "read": False,
        "minimum": "2.1.295",
        "below": [],
        "ok": True,
    }


def test_a_version_below_the_floor_never_flips_a_failed_arming_green(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root, on_failure=None)
    code, out = _run(root, claude_version="2.1.200")
    assert code == 1
    assert len(out["reasons"]) == 2, out["reasons"]
    _version_reason(out)
    _on_failure_reason(out)


# Review of #186's fix (4.1.0), final pass: execute.md's sweep escalates an
# operator's reason first and fixes none of the others, but the reasons the
# conductor reads listed the hooks ones first, each ending "Re-merge the
# hooks ... then assert again", and the version reason said only to escalate.
# A conductor taking the first reason made the protected settings write that
# the sweep says must wait.
_ESCALATE_FIRST = (
    "Escalate the story about to be driven before fixing any other reason this assertion names, as execute.md's "
    "re-assertion sweep says: a hooks re-merge waits for the resume after the operator's fix"
)
_RE_MERGE_WAITS = (
    "unless a reason that is the operator's to fix (story skills not installed, or a Claude Code below the minimum) "
    "stands beside this one: that one is escalated first, and the resume after the operator's fix re-arms the hooks through "
    "the launch it owes"
)


def test_an_operator_s_reason_is_listed_first_and_says_it_goes_first(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root, on_failure=None, guard_command="uv run python 'scripts/hooks/guard_pretooluse.py'")
    shutil.rmtree(root / ".claude" / "skills" / "ucg-dev-story")
    code, out = _run(root, env=_process_env(root), claude_version="2.1.290 (Claude Code)")
    assert code == 1
    reasons = out["reasons"]
    assert len(reasons) == 4, reasons
    assert reasons[0].startswith("UCG story skill(s) not installed: ucg-dev-story.")
    assert reasons[1].startswith("Claude Code 2.1.290 (Claude Code) is below the minimum")
    assert reasons[2].startswith(_ON_FAILURE_REASON) and reasons[3].startswith(_SPLIT_REASON)
    for reason in reasons[:2]:
        assert _ESCALATE_FIRST in reason, reason
    for reason in reasons[2:]:
        assert _RE_MERGE_WAITS in reason, reason


def test_the_module_docstring_says_an_operator_s_reason_goes_first() -> None:
    doc = " ".join((_preflight_module().__doc__ or "").split())
    assert (
        "an arming made by UCG 3.x or earlier has none, and its resume re-arms the hooks through the launch it owes, before "
        "this call" in doc
    )
    assert (
        "unless a reason that is the operator's to fix holds that launch and stands beside that one here (the story skills, "
        "or the Claude Code version): the resume escalates it first, and those reasons come first in `reasons`" in doc
    )


@pytest.mark.skipif(os.name == "nt", reason="the stub `claude` is a POSIX shell script")
@pytest.mark.parametrize(
    "printed,armed", [("2.1.294 (Claude Code)", False), ("2.1.295 (Claude Code)", True)]
)
def test_the_manifest_runs_claude_version_itself(tmp_path: Path, printed: str, armed: bool) -> None:
    """End to end with the script's own reader: it runs the `claude` on PATH."""
    root = _repo(tmp_path)
    _arm(root)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stub = bin_dir / "claude"
    stub.write_text(f"#!/bin/sh\necho '{printed}'\n", encoding="utf-8")
    stub.chmod(0o755)
    path = f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"
    code, out = _run(root, env={"PATH": path}, real_version_reader=True)
    assert out["checks"]["cc_version"]["version"] == printed
    assert out["armed"] is armed and (code == 0) is armed, out["reasons"]


# Review of #186's fix: a run armed by UCG 3.x on a Claude Code below the
# floor fails both the version and the guard's onFailure. The sweep did not
# say which goes first, so a conductor could make the protected hooks
# re-merge (refused headless, and useless on a version that ignores the key)
# and then write one sidecar quoting one of two reasons. The decision-pending
# paragraph's list of routes that write a sidecar also left the version out.


def _operator_reason_goes_first(execute: str) -> bool:
    flat = " ".join(execute.split())
    return (
        "For either, or both, take the sub-skill halt catch-all's route (below) for the story about to be driven: "
        "write `escalation-<story_id>.json` with `decision_needed` quoting each such reason the `reasons` name, "
        "then stop." in flat
        and "When one stands beside other reasons, a hooks reason included, take this route first and fix none of "
        "the others" in flat
        and "the skills, Claude Code version, refused-write and `failed-round-limit` routes in this file each write" in flat
    )


def test_an_operator_s_reason_is_escalated_before_any_other_is_fixed() -> None:
    assert _operator_reason_goes_first((SCRIPTS.parent / "references" / "execute.md").read_text(encoding="utf-8"))


def test_the_operator_first_predicate_rejects_the_pre_review_sweep() -> None:
    execute = (SCRIPTS.parent / "references" / "execute.md").read_text(encoding="utf-8")
    flat = " ".join(execute.split())
    start = flat.index("For either, or both,")
    end = flat.index("The resume after the operator's fix meets the others again and fixes them then.")
    pre_review = (
        flat[:start]
        + "For either, take the sub-skill halt catch-all's route (below) for the story about to be driven: write "
        "`escalation-<story_id>.json` with `decision_needed` quoting that reason, then stop."
        + flat[end + len("The resume after the operator's fix meets the others again and fixes them then.") :]
    ).replace("the skills, Claude Code version, refused-write", "the skills, refused-write")
    assert not _operator_reason_goes_first(pre_review)
    # One clause back at a time: each is load-bearing.
    assert not _operator_reason_goes_first(flat.replace("the skills, Claude Code version, refused-write", "the skills, refused-write"))
    assert not _operator_reason_goes_first(flat.replace("take this route first and fix none of the others", "x"))


def test_troubleshooting_says_which_claude_the_version_check_reads() -> None:
    """The check runs the `claude` first on PATH, as the fresh preflight does,
    and an update takes effect only when Claude Code next starts."""
    text = " ".join((SCRIPTS.parents[2] / "docs" / "troubleshooting.md").read_text(encoding="utf-8").split())
    assert (
        "Update Claude Code, then resume in a new session, since an update takes effect only when Claude Code "
        "next starts" in text
    )
    assert "Both checks run the `claude` first on `PATH`, not the binary the session runs on." in text


# Review of #186's fix: the script's command runner caught only a missing
# program and a timeout. A `claude` it finds but cannot start (no execute
# bit, a script with no `#!` line, or on Windows a file that is no program)
# raised, so the manifest ended in a traceback and printed no JSON. The fresh
# preflight shared that path.


def test_a_program_it_cannot_start_reads_as_not_found(tmp_path: Path) -> None:
    stub = tmp_path / ("claude.exe" if os.name == "nt" else "claude")
    stub.write_text("echo '2.1.306 (Claude Code)'\n", encoding="utf-8")  # no `#!`, no execute bit
    code, out, err = _preflight_module()._run([str(stub), "--version"])
    assert code == 127 and out == "" and err


@pytest.mark.skipif(os.name == "nt", reason="the execute bit is a POSIX permission")
def test_a_claude_on_path_it_cannot_start_is_a_version_it_cannot_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stub = bin_dir / "claude"
    stub.write_text("#!/bin/sh\necho '2.1.306 (Claude Code)'\n", encoding="utf-8")
    stub.chmod(0o644)
    monkeypatch.setenv("PATH", str(bin_dir))
    module = _preflight_module()
    assert module._cc_version() == (None, None)
    assert module._assert_cc_version()["read"] is False


def test_missing_settings_file_is_not_armed(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    code, out = _run(root)
    assert code == 1
    assert out["checks"]["hooks"]["settings_readable"] is False
    assert any("missing or unreadable" in r for r in out["reasons"])


def test_a_story_skill_removed_since_launch_fails_the_resume(tmp_path: Path) -> None:
    """ucg-dev-story goes missing from an armed run between spawns (a manual
    deletion, or an install interrupted between removing and re-copying the
    UCG skills)."""
    root = _repo(tmp_path)
    _arm(root)
    shutil.rmtree(root / ".claude" / "skills" / "ucg-dev-story")
    code, out = _run(root)
    assert code == 1 and out["armed"] is False
    skills = out["checks"]["skills"]
    assert skills["installed"] == {"ucg-create-story": True, "ucg-dev-story": False}
    assert skills["missing"] == ["ucg-dev-story"]
    assert skills["ok"] is False
    assert any(r.startswith("UCG story skill(s) not installed: ucg-dev-story.") for r in out["reasons"])


def test_the_help_and_the_docs_name_the_ucg_story_skills() -> None:
    """The manifest probes UCG's story skills, never BMAD's deprecated shims,
    so text that says "the BMAD story skills" sends an operator to install
    shims that cannot pass it."""
    # A width wide enough that argparse wraps no help line: it breaks a line
    # after a hyphen, which would split `ucg-create-story` at whatever column
    # the wording happens to reach.
    env = {**os.environ, "COLUMNS": "1000"}
    proc = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True, timeout=60, env=env)
    assert proc.returncode == 0, proc.stderr
    help_text = " ".join(proc.stdout.split())
    assert "the UCG story skills (ucg-create-story, ucg-dev-story)" in help_text
    preflight_md = SCRIPTS.parent / "references" / "preflight.md"
    for path in (SCRIPT, preflight_md):
        text = " ".join(path.read_text(encoding="utf-8").split())
        assert "BMAD story skill" not in text, path.name
    doc = " ".join(SCRIPT.read_text(encoding="utf-8").split())
    assert "the UCG story skills (a manual deletion between spawns" in doc
    step5 = " ".join(preflight_md.read_text(encoding="utf-8").split())
    assert (
        "injected env, the UCG story skills `ucg-create-story` and `ucg-dev-story`, and the Claude Code version "
        "against step 1's minimums) in one read" in step5
    )


def test_an_unexpandable_config_dir_still_emits_the_manifest(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root)
    code, out = _run(root, env={"CLAUDE_CONFIG_DIR": "~nosuchuser_zz/claude"})
    assert code == 0 and out["armed"] is True
    assert out["checks"]["skills"]["ok"] is True


def test_missing_guard_or_budget_each_fail(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root, guard=False)
    code, out = _run(root)
    assert code == 1 and any("guard" in r for r in out["reasons"])
    _arm(root, budget=False)
    code, out = _run(root)
    assert code == 1 and any("budget_stop" in r for r in out["reasons"])


def test_an_unborn_epic_branch_is_not_armed(tmp_path: Path) -> None:
    """The epic branch name alone is not enough: with nothing committed under it,
    the branch has no base and its deletion would take the pre-run tree with it.
    The branch read stays the commit-resolving one, so this fails closed."""
    root = tmp_path / "proj"
    root.mkdir()
    _git(root, "init", "-q", "-b", "ultracode/epic-7")
    for skill_id in ("ucg-create-story", "ucg-dev-story"):
        skill_dir = root / ".claude" / "skills" / skill_id
        skill_dir.mkdir(parents=True)
        (skill_dir / "SKILL.md").write_text(f"---\nname: {skill_id}\n---\n", encoding="utf-8")
    _arm(root)
    code, out = _run(root)
    assert code == 1
    assert out["checks"]["branch"]["ok"] is False


def test_wrong_branch_fails_and_names_the_prefix(tmp_path: Path) -> None:
    root = _repo(tmp_path, branch="feature/unrelated")
    _arm(root)
    code, out = _run(root)
    assert code == 1
    assert out["checks"]["branch"]["ok"] is False
    assert any("epic branch" in r for r in out["reasons"])


# --- hook env: both legitimate sources ---------------------------------------


def test_env_in_hook_command_strings_passes(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root, env_in_command=True)
    _, out = _run(root)
    assert out["checks"]["hook_env"]["ok"] is True
    assert set(out["checks"]["hook_env"]["sources"].values()) == {"settings"}


def test_env_inherited_from_process_passes(tmp_path: Path) -> None:
    """preflight.md permits the process-env form; fail-closing on it would
    fail a legitimate arming.

    The values are realistic on purpose: ULTRACODE_EPIC_BRANCH_PREFIX feeds the
    branch check's expected prefix (env wins, the hooks' own semantic), so a
    nonsense value here would fail the branch assertion and hide what this test
    is about.
    """
    root = _repo(tmp_path)
    _arm(root, env_in_command=False)
    env = {
        "ULTRACODE_PROTECTED_BRANCHES": "main,master",
        "ULTRACODE_IMPL_ARTIFACTS": str(root / "impl"),
        "ULTRACODE_MAX_TURNS": "25",
        "ULTRACODE_EPIC_BRANCH_PREFIX": "ultracode/epic-",
        "ULTRACODE_TEST_ARTIFACTS": str(root / "ta"),
    }
    code, out = _run(root, env=env)
    assert code == 0
    assert set(out["checks"]["hook_env"]["sources"].values()) == {"process"}


def test_uninjected_env_fails_and_lists_the_missing_vars(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root, env_in_command=False)
    code, out = _run(root)
    assert code == 1
    assert set(out["checks"]["hook_env"]["missing"]) == set(_ENV_VARS)
    assert any("hardcoded fallbacks" in r for r in out["reasons"])


# --- the latch: reported, never certified ------------------------------------


def test_latch_never_moves_the_exit_and_never_certifies(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    impl.mkdir()
    (impl / ".mem-state.json").write_text(
        json.dumps(
            {"claude_mem": "present", "recall": "on", "run_id": "epic-7-20260101T000000Z"}
        ),
        encoding="utf-8",
    )
    code, out = _run(root, "--run-id", "epic-7-20260804T120000Z", impl=impl)
    latch = out["checks"]["latch"]
    assert code == 0, "a foreign latch is reported, not a failure"
    assert latch["state"] == "present"
    assert latch["owned_by_this_run"] is False
    assert latch["certifies"] is None, (
        "exit 0 must never become an inherited-latch claim by proxy"
    )


def test_absent_latch_is_a_reported_state_not_a_failure(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root)
    code, out = _run(root)
    assert code == 0
    assert out["checks"]["latch"] == {"state": "absent", "certifies": None}


# --- the story route: artifact-derived, conservative --------------------------


def _story_files(
    impl: Path, story: str, *, baseline: str | None, marker_baseline: str | None
) -> None:
    if baseline is not None:
        (impl / f".baseline-{story}").write_text(baseline + "\n", encoding="utf-8")
    if marker_baseline is not None:
        (impl / f".tests-ran-{story}").write_text(
            f"baseline={marker_baseline}\nresult=green\n", encoding="utf-8"
        )


def test_a_marker_with_a_sweep_line_reads_fresh(tmp_path: Path) -> None:
    """#241: a marker the gate wrote after a scoped backfill sweep carries
    `scope=full` and a `sweep=` line beside its copied `baseline=`; preflight
    reads only the baseline, so the marker is still fresh."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    impl.mkdir()
    base = _head(root)
    (impl / ".baseline-7-2").write_text(base + "\n", encoding="utf-8")
    (impl / ".tests-ran-7-2").write_text(
        f"baseline={base}\nscope=full\nsweep=sweep-step5-1a2b3c4.log+sweep-backfill-1a2b3c4.log\n",
        encoding="utf-8",
    )
    (root / "work.txt").write_text("done\n", encoding="utf-8")
    _git(root, "add", "work.txt")
    _git(root, "commit", "-q", "-m", "story 7-2")
    trace = root / "trace"
    trace.mkdir()
    _, out = _run(root, "--story", "7-2", "--trace-output", str(trace), impl=impl)
    story = out["checks"]["story"]
    assert story["tests_ran_fresh"] is True
    assert story["route"] == "gate-owed"


def test_no_baseline_routes_to_story_boundary(tmp_path: Path) -> None:
    """The normal `--max-stories` case: nothing to re-read, write it fresh."""
    root = _repo(tmp_path)
    _arm(root)
    code, out = _run(root, "--story", "7-2")
    assert code == 0
    story = out["checks"]["story"]
    assert story["baseline"] == "absent"
    assert story["route"] == "story-boundary"


def test_committed_green_ungated_routes_to_gate_owed(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    impl.mkdir()
    base = _head(root)
    _story_files(impl, "7-2", baseline=base, marker_baseline=base)
    (root / "work.txt").write_text("done\n", encoding="utf-8")
    _git(root, "add", "work.txt")
    _git(root, "commit", "-q", "-m", "story 7-2")
    trace = root / "trace"
    trace.mkdir()
    _, out = _run(root, "--story", "7-2", "--trace-output", str(trace), impl=impl)
    story = out["checks"]["story"]
    assert story["commits_past_baseline"] == 1
    assert story["tests_ran_fresh"] is True
    assert story["gate_artifacts"] == "absent"
    assert story["route"] == "gate-owed"


def test_no_commits_past_baseline_blocks_gate_owed(tmp_path: Path) -> None:
    """Marker fresh, dir present, but nothing committed: the discriminator's
    commits leg must hold, or a story that died before its commit skips its
    own implementation."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    impl.mkdir()
    base = _head(root)
    _story_files(impl, "7-2", baseline=base, marker_baseline=base)
    trace = root / "trace"
    trace.mkdir()
    _, out = _run(root, "--story", "7-2", "--trace-output", str(trace), impl=impl)
    story = out["checks"]["story"]
    assert story["commits_past_baseline"] == 0
    assert story["route"] == "mid-story"


def test_gate_owed_requires_trace_output_evidence(tmp_path: Path) -> None:
    """Without --trace-output the discriminator cannot hold in full: absence of
    evidence must route to the ordinary loop, never past steps 1-4."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    impl.mkdir()
    base = _head(root)
    _story_files(impl, "7-2", baseline=base, marker_baseline=base)
    (root / "work.txt").write_text("done\n", encoding="utf-8")
    _git(root, "add", "work.txt")
    _git(root, "commit", "-q", "-m", "story 7-2")
    _, out = _run(root, "--story", "7-2", impl=impl)
    story = out["checks"]["story"]
    assert story["gate_artifacts"] == "unknown"
    assert story["route"] == "mid-story"


def test_a_nonexistent_trace_dir_is_unknown_not_absent(tmp_path: Path) -> None:
    """An unverifiable location is never verified absence: gate-owed must not
    fire on a --trace-output that does not exist or is not a directory."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    impl.mkdir()
    base = _head(root)
    _story_files(impl, "7-2", baseline=base, marker_baseline=base)
    (root / "work.txt").write_text("done\n", encoding="utf-8")
    _git(root, "add", "work.txt")
    _git(root, "commit", "-q", "-m", "story 7-2")
    _, out = _run(root, "--story", "7-2", "--trace-output", str(root / "no-such"), impl=impl)
    assert out["checks"]["story"]["gate_artifacts"] == "unknown"
    assert out["checks"]["story"]["route"] == "mid-story"


def test_generic_artifacts_in_an_isolated_dir_read_present(tmp_path: Path) -> None:
    """TEA's untouched generic output (gate-decision.json with no story id) is
    the one-story-directory shape gate_eval's unscoped fallback reads; the
    manifest must agree, or it routes gate-owed past a real gate decision."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    impl.mkdir()
    base = _head(root)
    _story_files(impl, "7-2", baseline=base, marker_baseline=base)
    (root / "work.txt").write_text("done\n", encoding="utf-8")
    _git(root, "add", "work.txt")
    _git(root, "commit", "-q", "-m", "story 7-2")
    trace = root / "trace"
    trace.mkdir()
    (trace / "gate-decision.json").write_text(
        json.dumps({"gate_status": "PASS"}), encoding="utf-8"
    )
    _, out = _run(root, "--story", "7-2", "--trace-output", str(trace), impl=impl)
    assert out["checks"]["story"]["gate_artifacts"] == "present"
    assert out["checks"]["story"]["route"] == "mid-story"


def test_guard_under_the_wrong_event_is_not_armed(tmp_path: Path) -> None:
    """A guard command sitting under hooks.Stop is never invoked before a tool
    call; an event-blind read certified exactly that arming."""
    root = _repo(tmp_path)
    settings = {
        "hooks": {
            "Stop": [
                {
                    "hooks": [
                        {"type": "command", "command": "uv run scripts/hooks/guard_pretooluse.py"},
                        {"type": "command", "command": "uv run scripts/hooks/budget_stop.py"},
                    ]
                }
            ]
        }
    }
    claude_dir = root / ".claude"
    claude_dir.mkdir(exist_ok=True)
    (claude_dir / "settings.local.json").write_text(json.dumps(settings), encoding="utf-8")
    code, out = _run(root)
    assert code == 1
    assert out["checks"]["hooks"]["guard_present"] is False


def test_a_non_object_latch_is_unreadable_not_a_crash(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    impl.mkdir()
    (impl / ".mem-state.json").write_text("[1, 2, 3]", encoding="utf-8")
    code, out = _run(root, impl=impl)
    assert code == 0
    assert out["checks"]["latch"] == {"state": "unreadable", "certifies": None}


def test_a_latch_nested_too_deep_to_parse_is_unreadable_not_a_crash(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    impl.mkdir()
    (impl / ".mem-state.json").write_text("[" * 200_000 + "]" * 200_000, encoding="utf-8")
    code, out = _run(root, impl=impl)
    assert code == 0
    assert out["checks"]["latch"] == {"state": "unreadable", "certifies": None}


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="needs a FIFO (POSIX)")
def test_a_fifo_under_the_latch_name_is_unreadable_not_a_hang(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    impl.mkdir()
    os.mkfifo(impl / ".mem-state.json")
    code, out = _run(root, impl=impl, timeout=60)
    assert code == 0
    assert out["checks"]["latch"] == {"state": "unreadable", "certifies": None}


def test_a_gated_story_is_mid_story_not_gate_owed(tmp_path: Path) -> None:
    """Its gate artifact resolved, so nothing routes past the ordinary loop."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    impl.mkdir()
    base = _head(root)
    _story_files(impl, "7-2", baseline=base, marker_baseline=base)
    (root / "work.txt").write_text("done\n", encoding="utf-8")
    _git(root, "add", "work.txt")
    _git(root, "commit", "-q", "-m", "story 7-2")
    trace = root / "trace"
    trace.mkdir()
    (trace / "gate-decision-7-2.json").write_text(
        json.dumps({"gate_status": "PASS"}), encoding="utf-8"
    )
    _, out = _run(root, "--story", "7-2", "--trace-output", str(trace), impl=impl)
    assert out["checks"]["story"]["gate_artifacts"] == "present"
    assert out["checks"]["story"]["route"] == "mid-story"


def test_a_stale_tests_ran_marker_blocks_gate_owed(tmp_path: Path) -> None:
    """A marker whose baseline= differs is a replay; the discriminator must
    hold IN FULL (execute.md's third-class rule)."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    impl.mkdir()
    base = _head(root)
    _story_files(impl, "7-2", baseline=base, marker_baseline="0" * 40)
    (root / "work.txt").write_text("done\n", encoding="utf-8")
    _git(root, "add", "work.txt")
    _git(root, "commit", "-q", "-m", "story 7-2")
    trace = root / "trace"
    trace.mkdir()
    _, out = _run(root, "--story", "7-2", "--trace-output", str(trace), impl=impl)
    story = out["checks"]["story"]
    assert story["tests_ran_fresh"] is False
    assert story["route"] == "mid-story"


def test_story_and_latch_blocks_never_flip_a_failed_arming_green(tmp_path: Path) -> None:
    """The exit is the arming verdict alone, in both directions."""
    root = _repo(tmp_path, branch="feature/unrelated")
    _arm(root, matcher="Bash")
    code, out = _run(root, "--story", "7-2")
    assert code == 1 and out["armed"] is False
    assert out["checks"]["story"]["route"] == "story-boundary"


def test_an_owned_latch_reports_true_and_still_never_certifies(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    impl.mkdir()
    (impl / ".mem-state.json").write_text(
        json.dumps({"claude_mem": "present", "recall": "on", "run_id": "epic-7-X"}),
        encoding="utf-8",
    )
    code, out = _run(root, "--run-id", "epic-7-X", impl=impl)
    latch = out["checks"]["latch"]
    assert code == 0
    assert latch["owned_by_this_run"] is True
    assert latch["certifies"] is None


# --- the latch: version and store_ok colour (latch v2) -------------------------
# A present latch also reports its latch_version and the derived store_ok
# colour, read through lib/mem_common.py's latch_view. Reporting only: neither
# moves the exit code, adds a reason, or certifies anything.

_LATCH_RUN = "epic-7-20260804T120000Z"

_V1_GREEN_BY_OLD_RULES = {
    "latch_version": 1,
    "run_id": _LATCH_RUN,
    "claude_mem": "present",
    "schema_ok": True,
    "recall": "on",
    "tool_form": "plugin",
    "fingerprint": "0123456789abcdef",
    "created_at": "2026-08-04T12:00:00Z",
}


def _v2_latch(store_root: Path, overrides: dict | None = None) -> dict:
    state = {
        "latch_version": 2,
        "run_id": _LATCH_RUN,
        "backend": "jsonl",
        "store_ok": True,
        "recall": "on",
        "store": str(store_root),
        "fingerprint": "0123456789abcdef",
        "created_at": "2026-08-04T12:00:00Z",
    }
    state.update(overrides or {})
    return state


def _write_latch(impl: Path, state: dict) -> None:
    impl.mkdir(exist_ok=True)
    (impl / ".mem-state.json").write_text(json.dumps(state), encoding="utf-8")


def test_a_v1_latch_reports_version_1_and_reads_red(tmp_path: Path) -> None:
    """CSR-INT-030 (AC-16): even a v1 latch that was green by the claude-mem
    rules reads red; its own fields keep reporting as before."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    _write_latch(impl, _V1_GREEN_BY_OLD_RULES)
    code, out = _run(root, "--run-id", _LATCH_RUN, impl=impl)
    latch = out["checks"]["latch"]
    assert code == 0 and out["armed"] is True and out["reasons"] == []
    assert latch["latch_version"] == 1
    assert latch["store_ok"] is False
    assert latch["certifies"] is None
    assert latch["state"] == "present"
    assert latch["claude_mem"] == "present"
    assert latch["recall"] == "on"
    assert latch["run_id"] == _LATCH_RUN
    assert latch["owned_by_this_run"] is True


def test_a_green_v2_latch_reports_green_and_still_never_certifies(tmp_path: Path) -> None:
    """CSR-INT-034 (AC-16): the colour is reported, never certified."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    _write_latch(impl, _v2_latch(tmp_path / "store"))
    code, out = _run(root, "--run-id", _LATCH_RUN, impl=impl)
    latch = out["checks"]["latch"]
    assert code == 0 and out["armed"] is True and out["reasons"] == []
    assert latch["latch_version"] == 2
    assert latch["store_ok"] is True
    assert latch["owned_by_this_run"] is True
    assert latch["certifies"] is None


def test_latch_report_refuses_a_latch_nested_past_the_depth_bound(tmp_path: Path) -> None:
    """A green latch whose one extra field takes it to 32 levels of lists and
    objects reports green; the same latch one level deeper, which every Python
    parses, reports as unreadable, as the guard and lib/mem_common.py read it."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"

    def latch(levels: int) -> dict:
        field: list = []
        for _ in range(levels - 2):
            field = [field]
        return _v2_latch(tmp_path / "store", {"nested": field})

    _write_latch(impl, latch(32))
    code, out = _run(root, "--run-id", _LATCH_RUN, impl=impl)
    assert code == 0 and out["armed"] is True
    assert out["checks"]["latch"]["state"] == "present"
    assert out["checks"]["latch"]["store_ok"] is True

    _write_latch(impl, latch(33))
    assert json.loads((impl / ".mem-state.json").read_text(encoding="utf-8")) == latch(33)
    code, out = _run(root, "--run-id", _LATCH_RUN, impl=impl)
    assert code == 0 and out["armed"] is True
    assert out["checks"]["latch"] == {"state": "unreadable", "certifies": None}


@pytest.mark.parametrize(
    "overrides, version",
    [
        ({"store_ok": False}, 2),
        ({"store_ok": "true"}, 2),
        ({"recall": "off"}, 2),
        ({"backend": "claude-mem"}, 2),
        ({"store": ""}, 2),
        ({"store": "{workflow.cross_session_recall_store}"}, 2),
        ({"store": None}, 2),
        ({"store": "relative/store"}, 2),
        ({"store": "/abs/st\0ore"}, 2),
        ({"latch_version": 3}, 3),
        ({"latch_version": True}, None),
        ({"latch_version": "2"}, None),
    ],
    ids=[
        "store-not-ok", "store-ok-a-string", "recall-off", "other-backend", "store-empty",
        "store-unresolved", "store-null", "store-relative", "store-nul", "version-3",
        "version-bool", "version-string",
    ],
)
def test_a_latch_short_of_green_v2_reads_red(
    overrides: dict, version: int | None, tmp_path: Path
) -> None:
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    _write_latch(impl, _v2_latch(tmp_path / "store", overrides))
    code, out = _run(root, "--run-id", _LATCH_RUN, impl=impl)
    latch = out["checks"]["latch"]
    assert code == 0 and out["reasons"] == []
    assert latch["latch_version"] == version
    assert latch["store_ok"] is False
    assert latch["certifies"] is None


@pytest.mark.parametrize("name", ["my$proj", "{x}", "50%"])
def test_a_green_v2_latch_under_an_odd_folder_name_reads_green(name: str, tmp_path: Path) -> None:
    """The latch holds the resolved store, taken as written: a "$", braces or
    "%" in a folder name never turn a green latch red."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    _write_latch(impl, _v2_latch(tmp_path / name / ".recall"))
    code, out = _run(root, "--run-id", _LATCH_RUN, impl=impl)
    latch = out["checks"]["latch"]
    assert code == 0 and out["reasons"] == []
    assert latch["latch_version"] == 2
    assert latch["store_ok"] is True


def test_a_versionless_latch_reads_red(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    _write_latch(impl, {"claude_mem": "present", "recall": "on", "run_id": _LATCH_RUN})
    code, out = _run(root, impl=impl)
    latch = out["checks"]["latch"]
    assert code == 0
    assert latch["latch_version"] is None
    assert latch["store_ok"] is False
    assert "owned_by_this_run" not in latch


def test_a_green_v2_latch_never_flips_a_failed_arming(tmp_path: Path) -> None:
    """The exit stays the arming verdict alone, and the latch adds no reason."""
    root = _repo(tmp_path, branch="feature/unrelated")
    _arm(root, matcher="Bash")
    impl = root / "impl"
    impl.mkdir()
    _, without_latch = _run(root, impl=impl)
    _write_latch(impl, _v2_latch(tmp_path / "store"))
    code, out = _run(root, impl=impl)
    assert code == 1 and out["armed"] is False
    assert out["checks"]["latch"]["store_ok"] is True
    assert out["reasons"] == without_latch["reasons"]


def test_the_latch_mem_recall_writes_reads_green_here(tmp_path: Path) -> None:
    """End to end: the latch `mem_recall.py latch --store` writes is the one
    this report reads green."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    home = tmp_path / "home"
    home.mkdir()
    store = tmp_path / "store"
    proc = subprocess.run(
        [
            sys.executable, str(SCRIPTS / "mem_recall.py"), "latch",
            "--impl-artifacts", str(impl), "--run-id", _LATCH_RUN, "--recall", "on",
            "--store", str(store), "--cwd", str(root),
        ],
        capture_output=True,
        text=True,
        env={**os.environ, **_GIT_ENV, "HOME": str(home), "USERPROFILE": str(home)},
    )
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["latch"]["store_ok"] is True
    code, out = _run(root, "--run-id", _LATCH_RUN, impl=impl)
    latch = out["checks"]["latch"]
    assert code == 0
    assert latch["latch_version"] == 2
    assert latch["store_ok"] is True
    assert latch["owned_by_this_run"] is True
    assert latch["certifies"] is None


def test_an_epic_branch_that_is_also_protected_fails(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root)
    code, out = _run(root, "--protected-branch", "ultracode/epic-7")
    assert code == 1
    assert out["checks"]["branch"]["ok"] is False


# --- an open escalation outranks every route ----------------------------------

_ESC_STORY = "7-2-the-story"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def _sidecar(
    impl: Path,
    *,
    kind: str = "gate-fail-needs-operator",
    decision: str = "Pick (a) or (b).",
    source: str = "impl/7-2-the-story.md:12",
) -> dict:
    """A typed sidecar in the shape execute.md fixes: four string fields."""
    body = {"source": source, "kind": kind, "decision_needed": decision, "evidence": "one line"}
    impl.mkdir(exist_ok=True)
    (impl / f"escalation-{_ESC_STORY}.json").write_text(json.dumps(body), encoding="utf-8")
    return body


def _record(impl: Path, body: dict, *, action: str, decision: str | None = None) -> None:
    """A .decisions.json entry keyed the way /ucg-resolve keys a typed sidecar."""
    rid = _load("red_ids").mint_id(
        body["kind"], body["source"], body["decision_needed"] if decision is None else decision
    )
    (impl / ".decisions.json").write_text(
        json.dumps({"decisions": [{"id": rid, "answer": "a", "action": action}]}),
        encoding="utf-8",
    )


def _committed_green(root: Path, impl: Path) -> Path:
    """Committed past a fresh baseline, a matching tests-ran marker, and a
    per-story-named trace dir holding nothing for this story: gate-owed."""
    impl.mkdir(exist_ok=True)
    base = _head(root)
    _story_files(impl, _ESC_STORY, baseline=base, marker_baseline=base)
    (root / "work.txt").write_text("done\n", encoding="utf-8")
    _git(root, "add", "work.txt")
    _git(root, "commit", "-q", "-m", "story 7-2")
    trace = root / "trace"
    trace.mkdir()
    (trace / "trace-7-1.md").write_text("x\n", encoding="utf-8")
    return trace


def test_an_open_escalation_routes_decision_pending_at_a_story_boundary(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    _sidecar(impl)
    code, out = _run(root, "--story", _ESC_STORY, impl=impl)
    story = out["checks"]["story"]
    # The exit stays the arming verdict: the route is what the resume reads.
    assert code == 0 and out["armed"] is True and out["reasons"] == []
    assert story["baseline"] == "absent"
    assert story["route"] == "decision-pending"
    assert story["escalation"]["state"] == "open"
    assert story["escalation"]["readable"] is True
    assert story["escalation"]["kind"] == "gate-fail-needs-operator"


def test_an_open_escalation_outranks_gate_owed(tmp_path: Path) -> None:
    """The reproduced shape: committed, green, un-gated, and a decision nobody
    closed. Gating it would act on that decision."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    trace = _committed_green(root, impl)
    _, out = _run(root, "--story", _ESC_STORY, "--trace-output", str(trace), impl=impl)
    assert out["checks"]["story"]["route"] == "gate-owed"  # the twin: no sidecar
    _sidecar(impl)
    _, out = _run(root, "--story", _ESC_STORY, "--trace-output", str(trace), impl=impl)
    assert out["checks"]["story"]["gate_artifacts"] == "absent"
    assert out["checks"]["story"]["route"] == "decision-pending"


def test_an_open_escalation_outranks_mid_story(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    impl.mkdir()
    _story_files(impl, _ESC_STORY, baseline=_head(root), marker_baseline=None)
    _, out = _run(root, "--story", _ESC_STORY, impl=impl)
    assert out["checks"]["story"]["route"] == "mid-story"  # the twin: no sidecar
    _sidecar(impl)
    _, out = _run(root, "--story", _ESC_STORY, impl=impl)
    assert out["checks"]["story"]["route"] == "decision-pending"


def test_no_sidecar_reports_null_escalation(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root)
    _, out = _run(root, "--story", _ESC_STORY)
    assert out["checks"]["story"]["escalation"] is None
    assert out["checks"]["story"]["route"] == "story-boundary"


def test_a_closed_id_is_residue_not_a_pending_decision(tmp_path: Path) -> None:
    """/ucg-resolve never re-asks a closed id, so routing on it would stop the
    resume on a question no surface offers."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    body = _sidecar(impl)
    _record(impl, body, action="close")
    _, out = _run(root, "--story", _ESC_STORY, impl=impl)
    escalation = out["checks"]["story"]["escalation"]
    assert escalation["state"] == "closed"
    assert escalation["id"] == _load("red_ids").mint_id(
        body["kind"], body["source"], body["decision_needed"]
    )
    assert "blocker" not in escalation
    assert out["checks"]["story"]["route"] == "story-boundary"


def test_a_deferred_id_stays_pending(tmp_path: Path) -> None:
    """A `defer` leaves the sidecar on disk and the decision open."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    body = _sidecar(impl)
    _record(impl, body, action="defer")
    _, out = _run(root, "--story", _ESC_STORY, impl=impl)
    assert out["checks"]["story"]["escalation"]["state"] == "open"
    assert out["checks"]["story"]["route"] == "decision-pending"


def test_a_close_for_a_reworded_decision_does_not_close_this_one(tmp_path: Path) -> None:
    """Recognition is exact, as red_ids.py's is: a reword is another decision."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    body = _sidecar(impl)
    _record(impl, body, action="close", decision="Pick (a), (b) or (c).")
    _, out = _run(root, "--story", _ESC_STORY, impl=impl)
    assert out["checks"]["story"]["route"] == "decision-pending"


@pytest.mark.parametrize(
    "decisions",
    ["{not json", "[" * 100_000 + "]" * 100_000, json.dumps({"decisions": "x"})],
    # Short ids: a long one lengthens tmp_path past what git accepts.
    ids=["bad-json", "too-deep", "not-a-list"],
)
def test_an_unreadable_decisions_file_closes_nothing(tmp_path: Path, decisions: str) -> None:
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    _sidecar(impl)
    (impl / ".decisions.json").write_text(decisions, encoding="utf-8")
    code, out = _run(root, "--story", _ESC_STORY, impl=impl)
    assert code == 0
    assert out["checks"]["story"]["route"] == "decision-pending"


@pytest.mark.parametrize(
    "raw",
    [
        "{not json",
        "[]",
        json.dumps({"source": "s", "kind": 3, "decision_needed": "d"}),
        # Under the size cap, so it is the nesting that fails the parse.
        "[" * 20_000 + "]" * 20_000,
        json.dumps({"source": "s", "kind": "k", "decision_needed": "d", "pad": "x" * 70_000}),
        # A lone surrogate parses from its JSON escape but encodes to no UTF-8,
        # so no id can be minted from the field that holds it.
        '{"source": "s", "kind": "k", "decision_needed": "Pick (a) or (b) \\ud800.", "evidence": "e"}',
        '{"source": "s\\udc80", "kind": "story-decomposed", "decision_needed": "d", "evidence": "e"}',
    ],
    ids=["bad-json", "array", "kind-not-str", "too-deep", "oversize", "surrogate", "surrogate-handoff"],
)
def test_an_unreadable_sidecar_fails_closed(tmp_path: Path, raw: str) -> None:
    """Something escalated, and nothing here can say it was answered."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    impl.mkdir()
    (impl / f"escalation-{_ESC_STORY}.json").write_text(raw, encoding="utf-8")
    code, out = _run(root, "--story", _ESC_STORY, impl=impl)
    escalation = out["checks"]["story"]["escalation"]
    assert code == 0
    assert escalation["state"] == "open" and escalation["readable"] is False
    assert "cannot be read" in escalation["blocker"]["decision_needed"]
    assert out["checks"]["story"]["route"] == "decision-pending"


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="needs symlinks")
def test_a_dangling_link_under_the_sidecar_name_fails_closed(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    impl.mkdir()
    try:
        os.symlink(impl / "gone.json", impl / f"escalation-{_ESC_STORY}.json")
    except OSError:
        pytest.skip("symlinks are not permitted here")
    _, out = _run(root, "--story", _ESC_STORY, impl=impl)
    assert out["checks"]["story"]["escalation"]["readable"] is False
    assert out["checks"]["story"]["route"] == "decision-pending"


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="needs a FIFO (POSIX)")
def test_a_fifo_under_the_sidecar_name_is_unreadable_not_a_hang(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    impl.mkdir()
    os.mkfifo(impl / f"escalation-{_ESC_STORY}.json")
    code, out = _run(root, "--story", _ESC_STORY, impl=impl, timeout=60)
    assert code == 0
    assert out["checks"]["story"]["escalation"]["readable"] is False
    assert out["checks"]["story"]["route"] == "decision-pending"


@pytest.mark.parametrize("kind", ["story-decomposed", "defined-not-driven"])
def test_a_handoff_kind_does_not_set_the_route(tmp_path: Path, kind: str) -> None:
    """Work handed to this invocation, not a decision (execute.md's handoff)."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    _sidecar(impl, kind=kind)
    _, out = _run(root, "--story", _ESC_STORY, impl=impl)
    escalation = out["checks"]["story"]["escalation"]
    assert escalation["state"] == "handoff"
    assert "blocker" not in escalation
    assert out["checks"]["story"]["route"] == "story-boundary"


def test_a_sidecar_for_another_story_does_not_touch_this_one(tmp_path: Path) -> None:
    """The sidecar is matched by its exact name only, never by a prefix."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    impl.mkdir()
    body = {"source": "s", "kind": "k", "decision_needed": "d", "evidence": "e"}
    for other in ("7-1", "7-2"):
        (impl / f"escalation-{other}.json").write_text(json.dumps(body), encoding="utf-8")
    _, out = _run(root, "--story", _ESC_STORY, impl=impl)
    assert out["checks"]["story"]["escalation"] is None
    assert out["checks"]["story"]["route"] == "story-boundary"


def test_the_blocker_renders_a_one_line_reason_naming_the_sidecar(tmp_path: Path) -> None:
    """execute.md hands `escalation.blocker` to the headless adapter as the one
    blocker; the envelope's `reason` must then name the sidecar."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    _sidecar(impl)
    _, out = _run(root, "--story", _ESC_STORY, impl=impl)
    blocker = out["checks"]["story"]["escalation"]["blocker"]
    log = tmp_path / "decision-log.md"
    log.write_text("", encoding="utf-8")
    envelope = _load("headless_envelope").build_headless_envelope([blocker], str(log))
    assert envelope["status"] == "blocked"
    assert f"escalation-{_ESC_STORY}.json" in envelope["reason"]
    assert "decision-pending" in envelope["reason"]
    assert "/ucg-resolve" in envelope["reason"]
    assert "\n" not in envelope["reason"]


def _close(impl: Path, rid: str) -> None:
    (impl / ".decisions.json").write_text(
        json.dumps({"decisions": [{"id": rid, "answer": "a", "action": "close"}]}),
        encoding="utf-8",
    )


@pytest.mark.parametrize("spelling", ["relative", "absolute"])
def test_a_close_keyed_by_the_sidecar_path_is_residue_too(tmp_path: Path, spelling: str) -> None:
    """The field case: real /ucg-resolve closes keyed the id by the sidecar's
    own path, not its `source`, and left the sidecar on disk. Reading that as
    open stopped the resume on a decision the operator had closed."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    body = _sidecar(impl)
    name = f"escalation-{_ESC_STORY}.json"
    path = f"impl/{name}" if spelling == "relative" else str(impl / name)
    _close(impl, _load("red_ids").mint_id(body["kind"], path, body["decision_needed"]))
    _, out = _run(root, "--story", _ESC_STORY, impl=impl)
    escalation = out["checks"]["story"]["escalation"]
    assert escalation["state"] == "closed"
    # The id reported stays the documented one, minted from `source`.
    assert escalation["id"] == _load("red_ids").mint_id(body["kind"], body["source"], body["decision_needed"])
    assert "blocker" not in escalation
    assert out["checks"]["story"]["route"] == "story-boundary"


def test_a_path_keyed_close_of_another_sidecar_does_not_close_this_one(tmp_path: Path) -> None:
    """Twin: the path id binds the path and the decision's wording, so a
    close keyed by a sibling story's sidecar path leaves this one open."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    body = _sidecar(impl)
    _close(impl, _load("red_ids").mint_id(body["kind"], "impl/escalation-7-1.json", body["decision_needed"]))
    _, out = _run(root, "--story", _ESC_STORY, impl=impl)
    assert out["checks"]["story"]["escalation"]["state"] == "open"
    assert out["checks"]["story"]["route"] == "decision-pending"


# --- a closed operator-evidence-owed story owes a re-gate ---------------------


def _failed_gate(root: Path, impl: Path) -> tuple[Path, str]:
    """The story an operator-evidence-owed escalation leaves: committed past a
    fresh baseline, green, and its FAIL gate's artifacts in the trace dir."""
    trace = _committed_green(root, impl)
    (trace / f"trace-{_ESC_STORY}.md").write_text("---\nworkflowType: testarch-trace\n---\n", encoding="utf-8")
    (trace / f"gate-decision-{_ESC_STORY}.json").write_text(
        json.dumps({"gate_status": "FAIL"}), encoding="utf-8"
    )
    return trace, _head(root)


def _regate(impl: Path, sha: str) -> None:
    """The marker /ucg-resolve writes when it closes the escalation."""
    (impl / f".regate-{_ESC_STORY}").write_text(
        f"sha={sha}\ndecision=operator-evidence-owed:trace/trace-{_ESC_STORY}.md:0123456789ab\n",
        encoding="utf-8",
    )


def test_a_closed_operator_evidence_owed_story_is_re_gated_not_re_driven(tmp_path: Path) -> None:
    """The reproduced shape: after the close the sidecar is gone and the FAIL
    gate's artifacts block gate-owed, so the resume re-drove the story from
    step 0, where the ceiling read could escalate it and steps 1-4 could commit
    past the commit the operator's records were made at."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    trace, head = _failed_gate(root, impl)
    _, out = _run(root, "--story", _ESC_STORY, "--trace-output", str(trace), impl=impl)
    story = out["checks"]["story"]
    assert story["gate_artifacts"] == "present" and story["escalation"] is None
    assert story["regate"] is None
    assert story["route"] == "mid-story"  # the twin: no marker
    _regate(impl, head)
    for extra in (("--trace-output", str(trace)), ()):
        code, out = _run(root, "--story", _ESC_STORY, *extra, impl=impl)
        story = out["checks"]["story"]
        assert code == 0
        assert story["regate"]["state"] == "fresh"
        assert story["regate"]["sha"] == head
        assert story["regate"]["decision"].startswith("operator-evidence-owed:")
        assert story["route"] == "gate-owed"


def test_a_regate_marker_with_extra_lines_still_routes_the_re_gate(tmp_path: Path) -> None:
    """The reader keys on `sha=` and `decision=` alone, so a marker that holds
    other lines too (one an operator or an earlier release wrote) still reads
    `fresh` and routes the re-gate."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    trace, head = _failed_gate(root, impl)
    (impl / f".regate-{_ESC_STORY}").write_text(
        f"sha={head}\ndecision=operator-evidence-owed:trace/trace-{_ESC_STORY}.md:0123456789ab\n"
        "note=written by /ucg-resolve\nnote=a second line\n",
        encoding="utf-8",
    )
    code, out = _run(root, "--story", _ESC_STORY, "--trace-output", str(trace), impl=impl)
    story = out["checks"]["story"]
    assert code == 0
    assert story["regate"]["state"] == "fresh"
    assert story["regate"]["sha"] == head
    assert story["route"] == "gate-owed"


def test_a_regate_marker_short_sha_naming_head_is_fresh(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    trace, head = _failed_gate(root, impl)
    _regate(impl, head[:12].upper())
    _, out = _run(root, "--story", _ESC_STORY, "--trace-output", str(trace), impl=impl)
    assert out["checks"]["story"]["regate"]["state"] == "fresh"
    assert out["checks"]["story"]["route"] == "gate-owed"


def test_a_regate_marker_behind_head_is_stale(tmp_path: Path) -> None:
    """A later commit makes the operator's records stale: route as without it."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    trace, head = _failed_gate(root, impl)
    _regate(impl, head)
    (root / "later.txt").write_text("later\n", encoding="utf-8")
    _git(root, "add", "later.txt")
    _git(root, "commit", "-q", "-m", "after the assessed commit")
    _, out = _run(root, "--story", _ESC_STORY, "--trace-output", str(trace), impl=impl)
    story = out["checks"]["story"]
    assert story["regate"]["state"] == "stale"
    assert story["regate"]["sha"] == head
    assert story["route"] == "mid-story"


@pytest.mark.parametrize(
    "raw",
    ["sha=HEAD\n", "sha=\n", "decision=x\n", "sha=" + "0" * 40 + "\n", "sha=zz\n", b"sha=\xff\n", "x" * 5000],
    ids=["ref-name", "empty", "no-sha", "no-such-commit", "not-hex", "not-utf8", "oversize"],
)
def test_a_regate_marker_that_names_no_head_commit_is_stale(tmp_path: Path, raw: str | bytes) -> None:
    """Fail closed: only a commit id that resolves to HEAD skips steps 0-4."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    trace, _ = _failed_gate(root, impl)
    marker = impl / f".regate-{_ESC_STORY}"
    if isinstance(raw, bytes):
        marker.write_bytes(raw)
    else:
        marker.write_text(raw, encoding="utf-8")
    code, out = _run(root, "--story", _ESC_STORY, "--trace-output", str(trace), impl=impl)
    assert code == 0
    assert out["checks"]["story"]["regate"]["state"] == "stale"
    assert out["checks"]["story"]["route"] == "mid-story"


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="needs a FIFO (POSIX)")
def test_a_fifo_under_the_regate_name_is_stale_not_a_hang(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    trace, _ = _failed_gate(root, impl)
    os.mkfifo(impl / f".regate-{_ESC_STORY}")
    _, out = _run(root, "--story", _ESC_STORY, "--trace-output", str(trace), impl=impl, timeout=60)
    assert out["checks"]["story"]["regate"]["state"] == "stale"
    assert out["checks"]["story"]["route"] == "mid-story"


def test_an_open_escalation_outranks_a_fresh_regate(tmp_path: Path) -> None:
    """The re-gate escalated again: the new sidecar is the pending decision."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    trace, head = _failed_gate(root, impl)
    _regate(impl, head)
    _sidecar(impl, kind="operator-evidence-owed")
    _, out = _run(root, "--story", _ESC_STORY, "--trace-output", str(trace), impl=impl)
    assert out["checks"]["story"]["regate"]["state"] == "fresh"
    assert out["checks"]["story"]["route"] == "decision-pending"


def test_a_fresh_regate_without_a_baseline_is_not_gate_owed(tmp_path: Path) -> None:
    """Step 5 re-reads the baseline; with none, nothing routes past step 0."""
    root = _repo(tmp_path)
    _arm(root)
    impl = root / "impl"
    impl.mkdir()
    _regate(impl, _head(root))
    _, out = _run(root, "--story", _ESC_STORY, impl=impl)
    assert out["checks"]["story"]["regate"]["state"] == "fresh"
    assert out["checks"]["story"]["route"] == "story-boundary"


# --- the doc contract ---------------------------------------------------------


def test_execute_resume_rule_names_the_manifest_invocation() -> None:
    """The mechanization must live where the sweep it replaces is mandated —
    and as a runnable command, not a flag mention."""
    import re

    execute = (SCRIPTS.parent / "references" / "execute.md").read_text(encoding="utf-8")
    spans = re.findall(r"`([^`]*--assert-armed[^`]*)`", execute)
    assert spans, "no backticked --assert-armed invocation in execute.md"
    cmd = max(spans, key=len)
    for token in (
        "preflight_check.py",
        "--project-root",
        "--impl-artifacts",
        "--epic-branch-prefix",
        "--story",
        "--run-id",
        "--trace-output",
    ):
        assert token in cmd, f"invocation is missing {token}: {cmd}"
    assert "reported, never certified" in execute.lower()


def test_preflight_step5_names_the_assert_mode() -> None:
    preflight = (SCRIPTS.parent / "references" / "preflight.md").read_text(encoding="utf-8")
    assert "--assert-armed" in preflight


def test_resume_rule_stops_on_an_open_escalation() -> None:
    """The route only helps if the resume rule says what to do on it: drive
    nothing, overwrite nothing, and hand the blocker to the adapter."""
    execute = (SCRIPTS.parent / "references" / "execute.md").read_text(encoding="utf-8")
    for token in ("`decision-pending`", "`/ucg-resolve`", "`escalation.blocker`", "write no sidecar"):
        assert token in execute, f"execute.md's resume rule is missing {token}"
    skill = (SCRIPTS.parent / "SKILL.md").read_text(encoding="utf-8")
    resume = next(line for line in skill.splitlines() if line.startswith("**Resume.**"))
    for token in ("`decision-pending`", "`/ucg-resolve`"):
        assert token in resume, f"SKILL.md's Resume paragraph is missing {token}"


def test_ucg_resolve_names_the_value_a_sidecar_id_is_minted_from() -> None:
    """The reader accepts a close keyed by `source` or by the sidecar's path,
    but /ucg-resolve must mint with one value, said plainly: `source`."""
    resolve = " ".join((SCRIPTS.parents[1] / "ucg-resolve" / "SKILL.md").read_text(encoding="utf-8").split())
    assert "`<artifact path>` is the sidecar's `source` field" in resolve
    assert "never the path of the sidecar file itself" in resolve
    execute = " ".join((SCRIPTS.parent / "references" / "execute.md").read_text(encoding="utf-8").split())
    assert "a close keyed by the sidecar file's own path, as earlier passes keyed some, counts too" in execute
