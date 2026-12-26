#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for `rearm.py`, the one recovery command for UCG's armed hooks, typed
by the operator in a terminal as `uv run --no-config <skill-root>/scripts/rearm.py`.

- `test_listing_line_with_no_integer_end`: a step-log listing line of the
  current segment with no `to`, or one written as text, is passed over:
  `rearm.py` lists the entries since the latest line that names an integer
  end and re-arms, with no traceback.
- `test_missing_interpreter_hook_fails_naming_file`: with the recorded start
  path removed, the guard command a launch armed, started through the shell
  as Claude Code starts a hook command, exits non-zero with stderr naming the
  missing file, and its entry keeps the all-tools matcher and
  `"onFailure": "block"`, so Claude Code refuses the call. Its seeded cases,
  a start path left in place, an entry without `"onFailure": "block"` and one
  on a narrower matcher, are each reported. The plain case needs nothing
  `rearm.py` brings: a launch and the guard alone.
- `test_refuses_when_sound`: while the armed hooks start and pass their own
  check, `rearm.py` refuses with exit 1 and leaves the local settings file as
  it was, with hooks armed on plain paths (beside an operator's own
  `PreToolUse` hook) and with hooks armed on quoted paths under folders that
  hold a space; on a repository with no pin witness whose hooks are in
  8.0.0's `uv run` form, it refuses with exit 1 and writes nothing. In the
  two sound cases the armed guard command, started through the shell on a
  sample Read call, exits 0.
- `test_refuses_when_sound_twin`: a copy of the scripts whose `rearm.py` has
  its soundness test taken out rewrites a sound arming, and one whose
  `rearm.py` has its test for a pin witness taken out rewrites the hook
  entries of the repository with no pin witness; the check above fails for
  each, where it holds for the copy as it was, and the guard and Stop entries
  it writes are the ones `launch_steps.hook_command` renders on the start
  path they name (the recorded one, on the sound arming).
- `test_other_skill_copy`: an install holds two copies of the skill. With
  the hooks armed, and sound, from the `.claude/skills/` copy, the
  `_bmad/ucg/` copy's `rearm.py` refuses before the word, the word typed,
  naming the other copy's command as the operator types it, and writes
  nothing; with the copy that armed them gone, the other copy re-arms on
  its own hook scripts and writes no pin, naming both copies.
- `test_both_copies_choose_the_same_root`: armed from the `.claude/skills/`
  copy, which goes away, the `_bmad/ucg/` copy re-arms on itself; once the
  first copy is back, its `rearm.py` names the second copy's command, which
  the armed hooks name, and the second copy's re-arms: neither sends the
  operator back to the other.
- `test_record_names_the_copy_where_the_hooks_name_none`: with UCG's hook
  entries removed by hand and another key of the local settings file
  changed, the `_bmad/ucg/` copy's `rearm.py` reads the copy the segment
  record names and refuses, naming the `.claude/skills/` copy's command, and
  writes nothing.
- `test_refusal_on_a_broken_pin_pair`: where the pin library reads the pin
  as broken (pin copy 2 edited, pin copy 1 no JSON or holding no manifest,
  the pin-history copies disagreeing), it refuses before the word, the word
  typed, says what differs and names the broken-state ruling as the way
  out, and writes nothing.
- `test_checkout_the_records_name`: typed in a linked worktree nested in
  the main checkout a launch armed (the gate's), it re-arms the main
  checkout's local settings file, whose hooks run there, and writes none in
  the worktree; typed in the main checkout or in another linked worktree
  where only a launch in a linked worktree armed anything, it refuses, since
  no folder from there up to its checkout's top is one a segment record names
  as armed or one whose settings hold UCG's hooks, names the checkout the
  records name as armed, and writes nothing; typed in a linked worktree a
  launch armed itself, it re-arms that worktree's local settings file and
  writes none in the main checkout. Its seeded case takes any folder for an
  armed one, and arms the other worktree.
- `test_main_checkout_after_a_later_launch_in_a_worktree`: a first launch
  armed the main checkout and a later one, made in a linked worktree whose
  own file held the same hooks, both; typed in the
  main checkout, `rearm.py` re-arms the main checkout's local settings file,
  which an earlier segment's record names as armed, and leaves the
  worktree's as it is, also with the worktree removed; typed then in a
  linked worktree no launch armed, once the main checkout's file holds no
  hook of UCG's, it refuses, naming the main checkout and
  never the removed worktree.
- `test_project_root_below_the_checkout_top`: a launch armed a project root
  below the top of its checkout; typed in that project root or in a folder
  below it, `rearm.py` re-arms the project root's local settings file;
  typed at the checkout's top, where no settings file holds UCG's hooks, it
  refuses, naming the project root, and writes nothing.
- `test_copy_with_hook_scripts_and_no_rearm`: UCG's hook commands name a
  skill copy holding its hook scripts and no `rearm.py`; typed from another
  copy, `rearm.py` re-arms on the copy the hooks name, so they still name it.
- `test_a_hooks_folder_this_account_cannot_search`: the hooks folder of the
  only skill copy is one this account cannot search; `rearm.py` names the
  folder, not missing files, and the folder's permissions given back before
  the skill installed again, and writes nothing; it re-arms once they are.
- `test_probe_that_never_ends`: with the probe's timeout lowered and a
  recorded start path whose stand-in interpreter sleeps past it, the probe
  is stopped and read as one that does not pass: it shows that, and the word
  typed, re-arms on the interpreter the chooser finds.
- `test_sound_refusal_says_sound`: the refusal says the hooks are sound; on a
  repository with no pin witness it says that no 9.0.0 launch has pinned the
  repository, and names the way out: run the launch, and where hook entries
  an 8.x release armed cannot start, remove them by hand outside the session.
- `test_trigger_cases`: with the start path gone, with a start path that
  fails the self-check (a wrapper that starts another interpreter), with a
  guard command not in the kernel start form (8.0.0's), with the hook script
  file a command names gone (the hooks armed from a skill root that is no
  more), and with a start path that cannot be started, a guard command on
  another spelling of the start path, one on another common dir, a second
  guard entry, a record holding no start path, and the start path gone with
  the git the record holds removed too (its git calls then take PATH's, with
  no traceback), `rearm.py` runs and re-arms both hooks and the allow rule in the kernel start form, on the
  recorded start path where that one passes the self-check and on the one
  the chooser finds otherwise, the installed copy's hook scripts named; the
  earlier allow rule of the kernel start form is replaced, but kept where no
  segment record holds its start path.
- `test_word_read_only_from_a_terminal`: with the Stop hook alone broken, the
  word handed on a pipe (as a here-string a session writes hands it), and the
  word typed in a terminal or handed on a pipe with `CLAUDECODE` set (inside
  a Claude Code session), each makes `rearm.py` refuse before it shows the
  word, naming why and its own command typed in a terminal outside the
  session, with nothing written; typed in a terminal outside a session, it
  re-arms.
- `test_entry_past_a_later_folder_with_no_record`: past a later segment
  folder that holds no record, `rearm.py` appends its entry to the record of
  the latest folder that holds one, the launched segment's, and writes
  nothing in the later folder.
- `test_no_config_ignores_python_version`: started as
  `uv run --no-config`, the real uv, `rearm.py` runs on the interpreter PATH
  gives, a `.python-version` beside it or at the top of the checkout, and a
  `uv.toml` there, left unread; without `--no-config` the same file steers
  uv, which never reaches `rearm.py`. The uv version is recorded as
  the junit property `uv_version`.
- `test_refusal_where_it_cannot_read`: typed in a folder in no repository,
  with a state root's base that is no absolute path, or on a pinned repository
  whose local settings file is no JSON or holds a guard item whose command is
  a JSON list, `rearm.py` refuses with exit 1 and its own words, in one line
  for the list, no traceback.
- `test_prints_differences_and_answers`: before it writes, `rearm.py` prints
  the pin check's differences, each input with its pinned hash and its hash
  now (the local settings file noted where it differs only in UCG's hook
  commands), or that no input differs, and every step-log entry since the last
  pin: after the launch that last pinned, and after a re-arm that pinned, the
  entries since and none before.
- `test_needs_typed_word`: it shows the word it waits for, `rearm`; on no
  input, an empty line, another word, the word in capitals, after a blank,
  with another word after it or on the second line, it writes nothing and
  says so, with exit 1. It runs from an installed copy of the skill inside
  the fixture's checkout, the one that pinned and armed it, started with no
  `-B`, and writes no compiled module (`__pycache__`) into that copy.
- `test_new_pin_same_segment`: with differences only in UCG's hook commands
  (and in the allow list, which the pin leaves out), the word typed, it writes
  a new pin and one pin-history entry of class `ruling`, its reason
  `interpreter-gone` where the start path is gone and `hooks-rearmed`
  otherwise, with both pin hashes, carried by an entry appended to the current
  segment's record, under the same segment.
- `test_other_difference_no_pin`: with another manifest input differing, one
  case per kind of input, or the local settings file differing outside UCG's
  hook commands and the allow list, it re-arms the hooks and appends its
  segment-record entry, writes no pin and no pin-history entry, and says so,
  naming each input that differs, that the next story start shows them, and
  the re-pin that takes them as pinned.
- `test_readers_take_latest_entry`: after a re-arm on another interpreter, the
  guard's kernel-form rule, the kernel scripts' self-check, `lib/git_call.py`
  and the guard's copy of it each take their value from the re-arm's entry,
  the latest that holds one, past a later entry that holds neither.
- `test_assert_armed_takes_latest_start_path`: after that re-arm,
  `--assert-armed` reads the hooks re-armed on the new start path as armed,
  and hooks naming the old one as not armed.
- `test_rearm_writes_kernel_form`: on plain paths, and on a start path and a
  skill root that hold a space, the hook commands a re-arm writes are in the
  kernel start form, start and pass their own check on the next tool call,
  and the allow rule is rewritten for the new start path.
- `test_no_pin_where_the_pin_or_segment_cannot_be_read`: with no segment's
  folder left, and with both pin copies holding the same pin record with no
  manifest (a pair the pin library reads as agreeing, whose inputs none can
  compare), it re-arms and writes no pin, naming why, and that the next story
  start shows it where a segment record is there to start one.
- `test_refusal_where_a_pinned_input_cannot_be_read`: where an input the pin
  hashes cannot be read, it refuses before it shows the word, naming the file.
- `test_a_gone_start_path_and_a_broken_pin_end_in_a_launch`: the recorded
  start path removed and pin copy 2 edited, it names the broken-state
  ruling; the operator appends that line, and preflight, started from the
  project root in the kernel start form on another interpreter, launches,
  records that start path and arms UCG's hooks on it.
- `test_a_relaunch_stopped_after_arming_needs_no_ruling`: with no segment
  record left and a relaunch stopped once it armed the hooks on another
  interpreter (sound, or gone since), it names preflight's segment launch
  as the next step, never a pin-break ruling, since the local settings file
  differs from the pinned one only in UCG's hook commands, as the launch
  reads it; preflight, started as the guard lets it through, launches with
  no ruling.
- `test_a_pair_a_stopped_launch_half_wrote_names_the_due_launch`: after a
  first launch stopped before pin copy 2, its interpreter removed, it
  refuses naming the segment launch that is due, never a broken-state
  ruling, and writes nothing; that launch, from the project root with no
  step-log entry, completes the pin.
- `test_an_unreadable_segments_folder_refuses_in_one_line`: typed in a
  linked worktree nested in the armed checkout, or in the armed checkout,
  while the segments folder cannot be read, it refuses in one line naming
  that folder, with no traceback.
- `test_a_launch_while_it_waits_for_the_word`: on faulty hooks with a
  boundary declaration pending, a segment launch that completes while it
  waits for the word makes it refuse once the word is typed, naming itself
  again, with nothing written after the launch: no segment-record entry,
  pin or pin-history line, and the local settings file as the launch left
  it; with no launch meanwhile, the word re-arms the hooks.
- `test_a_log_it_reads_that_does_not_read_ends_it`: on faulty hooks, the
  current segment's record holding an entry a newer release wrote, one this
  account cannot read or a damaged line in it, the step log holding a newer
  line or one this account cannot read, and that segment's step-log listing
  one this account cannot read, each done before it starts or while it waits
  for the word, ends it in one line naming the log and its cause or that
  release, with nothing written; with none of them, it re-arms.

`rearm.py` reads the word from its stdin, and only from a terminal, so every
test that takes it past the word starts it with a pseudo-terminal as its
stdin and types the word there, and every other test types nothing.

Every launch runs on the shared launch fixture, `launch_repository` in
`conftest.py`. `rearm.py` is started in a process of its own, from the top of
the checkout, and the kernel's modules are never loaded in this process.
Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import stat
import select
import subprocess
import sys
import time
import types
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_ROOT = _SCRIPTS.parents[2]
_PREFLIGHT = _SCRIPTS / "preflight_check.py"
_REARM = _SCRIPTS / "rearm.py"
_INSTALL_8X = _ROOT / "test" / "fixtures" / "native-windows" / "install-8x.json"
_GUARD = "guard_pretooluse.py"
_STOP_HOOK = "budget_stop.py"
_FLAGS = ("-I", "-S", "-B")
_TIMEOUT = 180
_SETTINGS = Path(".claude") / "settings.local.json"
# An operator's own hook beside UCG's, which every arming keeps.
_OWN_HOOK = {"matcher": "Write", "hooks": [{"type": "command", "command": "sample-formatter --check"}]}
# The two tests a twin takes out of a copy of rearm.py, each replaced so the code past it runs.
_SOUNDNESS_TEST = "if not faults:"
_NO_WITNESS_TEST = "if not pin_common.has_pin(common_dir):"
_TAKEN_OUT = "if False:"
_FOLDER_CHOICE = "    folder = _chosen_folder(here, top, armed, common_dir)\n"
_SEGMENT_FOLDER = re.compile(r"seg-\d{8}T\d{6}Z")
# The word rearm.py shows and waits for before it writes, typed on its stdin as in a terminal, and how it shows it.
_WORD = "rearm"
_TYPED = _WORD + "\n"
_PROMPT = f"type the word {_WORD} and press Enter"
# The fixtures of the sound-hooks tests.
_PLAIN = "plain-paths"
_SPACE = "quoted-paths-under-a-folder-with-a-space"
_NO_WITNESS = "no-pin-witness-hooks-in-the-uv-run-form"


def _quoted(path: str) -> str:
    """A path as a kernel call writes it, and so the hook command the launch arms: as `shlex.quote` writes it, with an
    empty quote pair between a character past ASCII and an ASCII digit right after it."""
    return re.sub("([^\\x00-\\x7f])(?=[0-9])", "\\1''", shlex.quote(path))


def _kernel_form(start: str, hook: str, common: str, scripts: Path = _SCRIPTS) -> str:
    """The hook command of the kernel start form, as the launch arms it."""
    return " ".join([_quoted(start), *_FLAGS, _quoted(str(scripts / "hooks" / hook)), _quoted(common)])


def _rule(start: str) -> str:
    """The allow rule of the kernel start form on the start path `start`."""
    return f"Bash({shlex.quote(start)} -I -S -B:*)"


def _eight_x_command(script: str) -> str:
    """8.0.0's command form, as the 8.x install fixture holds it, for the hook `script`."""
    install = json.loads(_INSTALL_8X.read_text(encoding="utf-8"))
    settings = json.loads(install["files"][".claude/settings.local.json"])
    command = settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    assert command.endswith(_GUARD), command
    return command[: -len(_GUARD)] + script


def _armed_by_eight_x() -> dict:
    """A local settings file 8.0.0 armed."""
    return {
        "hooks": {
            "PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": _eight_x_command(_GUARD)}]}],
            "Stop": [{"hooks": [{"type": "command", "command": _eight_x_command(_STOP_HOOK)}]}],
        },
        "permissions": {"allow": ["Bash(uv run:*)"]},
    }


def _without_run_values(env: dict) -> dict:
    """`env` without the values a run injects into the hooks, so each hook reads its defaults."""
    return {name: value for name, value in env.items() if not name.startswith("ULTRACODE_") or name == "ULTRACODE_STATE_ROOT"}


def _copy_of_scripts(root: Path) -> Path:
    """A copy of the scripts folder under `root`, a skill root, its tests and caches left out; the copy's folder."""
    copy = root / "scripts"
    shutil.copytree(_SCRIPTS, copy, ignore=shutil.ignore_patterns("__pycache__", "tests"))
    return copy


def _edited(path: Path, old: str, new: str) -> None:
    """The file at `path` with `old`, found there once, replaced by `new`."""
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, f"{path.name} holds {old!r} {text.count(old)} times, not once"
    path.write_text(text.replace(old, new), encoding="utf-8")


def _link(path: Path, target) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    os.symlink(target, path)
    return path


def _script(path: Path, body: str, mode: int = 0o755) -> Path:
    """A shell script at `path`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n" + body, encoding="utf-8")
    path.chmod(mode)
    return path


def _settings_file(fixture) -> Path:
    return fixture.repo / _SETTINGS


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, settings: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")


def _ucg_commands(settings: dict, event: str, hook: str) -> list[str]:
    """The command of each item under `event` that names the hook `hook`, in file order."""
    return [
        item["command"]
        for group in settings.get("hooks", {}).get(event, [])
        for item in group.get("hooks", [])
        if hook in str(item.get("command"))
    ]


def _pin(fixture, script: Path = _PREFLIGHT, env: dict | None = None) -> tuple[str, str]:
    """Launch on the fixture repository: the start path the launch recorded and the repository's common dir."""
    done = fixture.run(script=script, env=env)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)["launch"]["interpreter"]["start_path"], os.path.realpath(fixture.repo / ".git")


def _in_a_terminal(argv: list[str], answer: str, cwd: Path, env: dict) -> subprocess.CompletedProcess:
    """`argv` started with a pseudo-terminal as its standard input, as typed in a terminal: `answer` typed there,
    then the end of input (Ctrl-D, twice to end a line no line break ends) where it ends no line; its stdout and
    stderr captured."""
    master, slave = os.openpty()
    try:
        process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=slave, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    finally:
        os.close(slave)
    try:
        os.write(master, (answer if answer.endswith("\n") else answer + "\x04\x04").encode())
        stdout, stderr = process.communicate(timeout=_TIMEOUT)
    except BaseException:
        process.kill()
        process.wait()
        raise
    finally:
        os.close(master)
    return subprocess.CompletedProcess(argv, process.returncode, stdout, stderr)


def _rearm(
    fixture, script: Path = _REARM, env: dict | None = None, cwd: Path | None = None, answer: str = "", terminal: bool = True
) -> subprocess.CompletedProcess:
    """`rearm.py` started from the top of the fixture's checkout (or from `cwd`), as typed in a terminal, `answer`
    typed there; with `terminal` false, `answer` handed on a pipe instead."""
    argv = [sys.executable, str(script)]
    where = fixture.repo if cwd is None else cwd
    env = _without_run_values(fixture.env) if env is None else env
    if terminal:
        return _in_a_terminal(argv, answer, where, env)
    return subprocess.run(argv, cwd=where, env=env, input=answer, capture_output=True, text=True, timeout=_TIMEOUT)


def _words(text: str) -> str:
    """`text` with every run of white space one space, so a line break inside a sentence reads as a space."""
    return " ".join(text.split())


def _snapshot(fixture) -> dict[str, tuple]:
    """Every file and folder of the fixture's work tree, of its common dir's own folder for UCG's copies and under
    the state root's base: its inode, its mode and its content's hash, so a file written anew reads as changed even
    where its bytes are the same."""
    entries: dict[str, tuple] = {}
    for root in (fixture.repo, fixture.repo / ".git" / "ucg", fixture.state_base):
        if not os.path.lexists(root):
            continue
        for current, folders, files in os.walk(root):
            if Path(current) == fixture.repo:
                folders[:] = [name for name in folders if name != ".git"]
            for name in [*folders, *files]:
                path = Path(current) / name
                info = os.lstat(path)
                digest = hashlib.sha256(path.read_bytes()).hexdigest() if stat.S_ISREG(info.st_mode) else None
                entries[str(path)] = (info.st_ino, info.st_mode, digest)
    return entries


# ---------------------------------------------------------------------------
# Unchanged: a hook whose interpreter is gone fails, and Claude Code refuses the call
# ---------------------------------------------------------------------------


def _probe_call(fixture) -> dict:
    """A Read call, which the guard lets through when it starts and passes its own check."""
    return {
        "hook_event_name": "PreToolUse",
        "session_id": "sample-session",
        "tool_name": "Read",
        "tool_input": {"file_path": str(fixture.repo / "pytest.ini")},
        "cwd": str(fixture.repo),
    }


def _hook_failure_problems(fixture, start: str) -> list[str]:
    """What the guard's armed entry does other than fail on its missing interpreter in a way Claude Code refuses:
    its entry on the all-tools matcher with `"onFailure": "block"`, its command, started through the shell as
    Claude Code starts a hook command, exiting non-zero with stderr naming the start path."""
    settings = _read(_settings_file(fixture))
    entries = [
        (group, item)
        for group in settings["hooks"].get("PreToolUse", [])
        for item in group.get("hooks", [])
        if _GUARD in str(item.get("command"))
    ]
    if len(entries) != 1:
        return [f"the settings file holds {len(entries)} guard entries, not one"]
    group, item = entries[0]
    problems = []
    if group.get("matcher") != "*":
        problems.append(f"the guard's entry is on the matcher {group.get('matcher')!r}, not the all-tools matcher '*'")
    if item.get("onFailure") != "block":
        problems.append(f"the guard's entry carries onFailure {item.get('onFailure')!r}, not 'block'")
    done = subprocess.run(
        ["/bin/sh", "-c", item["command"]],
        cwd=fixture.repo,
        env=_without_run_values(fixture.env),
        input=json.dumps(_probe_call(fixture)),
        capture_output=True,
        text=True,
        timeout=_TIMEOUT,
    )
    if done.returncode == 0:
        problems.append(f"the guard command exits 0: {done.stdout[:300]!r}")
    if start not in done.stderr:
        problems.append(f"the guard command's stderr does not name the missing file {start}: {done.stderr[-600:]!r}")
    return problems


@pytest.mark.parametrize(
    ("seed", "expect"),
    [
        pytest.param(None, None, id="start-path-removed"),
        pytest.param("start-path-left", "exits 0", id="seeded-start-path-left-in-place"),
        pytest.param("no-on-failure", "onFailure", id="seeded-guard-entry-without-on-failure-block"),
        pytest.param("narrower-matcher", "all-tools matcher", id="seeded-guard-entry-on-a-narrower-matcher"),
    ],
)
def test_missing_interpreter_hook_fails_naming_file(seed, expect, launch_repository):
    fixture = launch_repository
    start, _common = _pin(fixture, env=_without_run_values(fixture.env))
    settings_file = _settings_file(fixture)
    if seed != "start-path-left":
        os.unlink(start)
    if seed in ("no-on-failure", "narrower-matcher"):
        settings = _read(settings_file)
        for group in settings["hooks"]["PreToolUse"]:
            for item in group["hooks"]:
                if _GUARD in item["command"]:
                    if seed == "no-on-failure":
                        del item["onFailure"]
                    else:
                        group["matcher"] = "Bash"
        _write(settings_file, settings)

    problems = _hook_failure_problems(fixture, start)

    if expect is None:
        assert problems == []
    else:
        assert any(expect in problem for problem in problems), problems


# ---------------------------------------------------------------------------
# rearm.py refuses while the hooks are sound, and on a repository with no pin witness
# ---------------------------------------------------------------------------


def _arrange(fixture, tmp_path: Path, case: str, scripts: Path = _SCRIPTS) -> tuple[Path, dict]:
    """The fixture of a refusal case, and the `rearm.py` and environment it is started with: hooks a launch from
    `scripts` armed on plain paths (beside an operator's own hook), on a start path and a skill root under folders
    that hold a space, or 8.0.0's hooks on a repository no launch pinned."""
    env = _without_run_values(fixture.env)
    settings_file = _settings_file(fixture)
    if case == _PLAIN:
        _write(settings_file, {"hooks": {"PreToolUse": [_OWN_HOOK]}})
        _pin(fixture, scripts / "preflight_check.py", env)
        return scripts / "rearm.py", env
    if case == _SPACE:
        python = tmp_path / "sample python folder"
        _link(python / fixture.minor, fixture.interpreter)
        scripts = _copy_of_scripts(tmp_path / "sample skill root")
        env = dict(env, PATH=os.pathsep.join([str(fixture.bin), str(python)]))
        start, common = _pin(fixture, scripts / "preflight_check.py", env)
        # The armed commands hold the space in two paths, quoted, and read as the kernel start form after shell word
        # splitting.
        guard = _ucg_commands(_read(settings_file), "PreToolUse", _GUARD)
        assert " " in start and guard == [_kernel_form(start, _GUARD, common, scripts)], guard
        assert shlex.split(guard[0]) == [start, *_FLAGS, str(scripts / "hooks" / _GUARD), common]
        return scripts / "rearm.py", env
    _write(settings_file, _armed_by_eight_x())
    return scripts / "rearm.py", env


def _refusal_problems(fixture, script: Path, env: dict, answer: str = "") -> list[str]:
    """What `script`, started on the fixture with `answer` typed, does other than refuse: exit 1, nothing on stdout,
    no traceback, and nothing written in the work tree, the common dir's own folder or the state root's base."""
    before = _snapshot(fixture)
    done = _rearm(fixture, script, env, answer=answer)
    after = _snapshot(fixture)
    problems = []
    if done.returncode != 1:
        problems.append(f"exit {done.returncode}, not 1: {done.stderr[-600:]!r}")
    if done.stdout:
        problems.append(f"printed on stdout {done.stdout[:300]!r}")
    if "Traceback" in done.stderr:
        problems.append(f"an error escaped: {done.stderr[-600:]!r}")
    problems += [f"wrote {path}" for path in sorted(before.keys() | after.keys()) if before.get(path) != after.get(path)]
    return problems


@pytest.mark.parametrize("case", [_PLAIN, _SPACE, _NO_WITNESS])
def test_refuses_when_sound(case, launch_repository, tmp_path):
    fixture = launch_repository
    script, env = _arrange(fixture, tmp_path, case)

    assert _refusal_problems(fixture, script, env) == []
    if case != _NO_WITNESS:
        # The hooks are sound indeed: the armed guard command, started through the shell, lets a Read through.
        guard = _ucg_commands(_read(_settings_file(fixture)), "PreToolUse", _GUARD)
        read = {"hook_event_name": "PreToolUse", "session_id": "sample-session", "tool_name": "Read", "tool_input": {"file_path": str(fixture.repo / "pytest.ini")}, "cwd": str(fixture.repo)}
        ran = _hook(guard[0], read, fixture, env)
        assert len(guard) == 1 and ran.returncode == 0 and not ran.stdout.strip(), (guard, ran.returncode, ran.stdout, ran.stderr)


@pytest.mark.parametrize("case", ["soundness-test-removed", "no-witness-test-removed"])
def test_refuses_when_sound_twin(case, launch_repository, tmp_path):
    fixture = launch_repository
    scripts = _copy_of_scripts(tmp_path / "sample-skill-root")
    script, env = _arrange(fixture, tmp_path, _PLAIN if case == "soundness-test-removed" else _NO_WITNESS, scripts)
    assert _refusal_problems(fixture, script, env) == []

    _edited(script, _SOUNDNESS_TEST if case == "soundness-test-removed" else _NO_WITNESS_TEST, _TAKEN_OUT)
    if case == "no-witness-test-removed":
        # With no witness no record names an armed checkout, and 8.0.0's commands name no common dir: the folder a
        # re-arm works on is taken as the top of the checkout, so the copy goes on as far as the witness test alone
        # stops it.
        _edited(script, _FOLDER_CHOICE, "    folder = top\n")

    problems = _refusal_problems(fixture, script, env, _TYPED)
    # Past the test it took out, the copy re-arms: it exits 0 and writes the local settings file anew.
    assert any(problem.startswith("exit 0, not 1") for problem in problems), problems
    assert f"wrote {_settings_file(fixture)}" in problems, problems
    # What it wrote is what the launch's own rendering gives on the start path the entries name: on the sound arming,
    # the recorded one.
    settings = _read(_settings_file(fixture))
    guard, stop = _ucg_commands(settings, "PreToolUse", _GUARD), _ucg_commands(settings, "Stop", _STOP_HOOK)
    start = shlex.split(guard[0])[0]
    if case == "soundness-test-removed":
        assert start == _recorded_start_path(fixture), (start, _recorded_start_path(fixture))
    rendered = _kernel_values(scripts, start, os.path.realpath(fixture.repo / ".git"), env)
    assert (guard, stop) == ([rendered["guard"]], [rendered["stop"]]), (guard, stop, rendered)


@pytest.mark.parametrize("case", ["sound-hooks", "no-pin-witness"])
def test_sound_refusal_says_sound(case, launch_repository, tmp_path):
    fixture = launch_repository
    script, env = _arrange(fixture, tmp_path, _PLAIN if case == "sound-hooks" else _NO_WITNESS)

    done = _rearm(fixture, script, env)

    assert done.returncode == 1 and not done.stdout, (done.returncode, done.stdout, done.stderr)
    said = _words(done.stderr)
    assert "UltraCode-Goal: rearm.py refuses" in said, said
    if case == "sound-hooks":
        assert "the hooks are sound" in said, said
        assert "no 9.0.0 launch" not in said, said
    else:
        assert "no 9.0.0 launch has pinned this repository" in said, said
        assert "run the launch" in said, said
        assert "where hook entries an 8.x release armed cannot start" in said, said
        assert "remove them by hand" in said and "outside the session" in said, said
        assert "the hooks are sound" not in said, said


# ---------------------------------------------------------------------------
# rearm.py runs, and re-arms the hooks, where the armed guard cannot start or refuses its start
# ---------------------------------------------------------------------------

# Each case, and the interpreter the re-armed hooks name: the recorded one, which passes the self-check, or the one
# the chooser finds on PATH.
_TRIGGERS = {
    "start-path-gone": "found",
    "self-check-fails-on-the-start-path": "found",
    "hook-command-not-in-the-kernel-start-form": "recorded",
    "hook-script-file-missing": "recorded",
    "start-path-not-executable": "found",
    "start-path-spelled-another-way": "recorded",
    "common-dir-of-another-repository": "recorded",
    "second-guard-entry-beside-it": "recorded",
    "no-recorded-start-path-and-the-armed-one-gone": "found",
    "start-path-gone-and-the-recorded-git-removed": "found",
    "stop-hook-alone-in-the-uv-run-form": "recorded",
    "stop-hook-alone-naming-a-script-where-no-file-is": "recorded",
    "second-stop-entry-beside-it": "recorded",
}


def _state_root(fixture) -> Path:
    """The state root pin copy 1 names."""
    return Path(_read(fixture.repo / ".git" / "ucg" / "pin.json")["state_root"])


def _drop_start_paths(fixture) -> None:
    """The current segment's record with every start path taken out of its entries."""
    segments = _state_root(fixture) / "segments"
    record = segments / max(name for name in os.listdir(segments) if _SEGMENT_FOLDER.fullmatch(name)) / "segment.jsonl"
    entries = [json.loads(line) for line in record.read_text(encoding="utf-8").splitlines() if line.strip()]
    record.write_text("".join(json.dumps({k: v for k, v in entry.items() if k != "start_path"}) + "\n" for entry in entries), encoding="utf-8")


def _break(fixture, tmp_path: Path, case: str, start: str, common: str) -> None:
    """Break the pinned fixture's hooks as `case` says."""
    settings_file = _settings_file(fixture)
    settings = _read(settings_file)
    guard = next(item for group in settings["hooks"]["PreToolUse"] for item in group["hooks"] if _GUARD in item["command"])
    stop = next(item for group in settings["hooks"]["Stop"] for item in group["hooks"] if _STOP_HOOK in item["command"])
    if case == "start-path-gone":
        os.unlink(start)
    elif case == "start-path-gone-and-the-recorded-git-removed":
        # The git the record holds removed too, another one further on PATH: the git calls take PATH's.
        os.unlink(start)
        real_git = os.path.realpath(fixture.bin / "git")
        (fixture.bin / "git").unlink()
        _link(tmp_path / "sample-found-python" / "git", real_git)
    elif case == "self-check-fails-on-the-start-path":
        # A wrapper that starts the same interpreter by its own path: the real path of sys.executable is then not the
        # start path's.
        os.unlink(start)
        _script(Path(start), f'exec {shlex.quote(fixture.interpreter)} "$@"\n')
    elif case == "start-path-not-executable":
        os.unlink(start)
        _script(Path(start), f'exec {shlex.quote(fixture.interpreter)} "$@"\n', mode=0o644)
    elif case == "hook-command-not-in-the-kernel-start-form":
        guard["command"], stop["command"] = _eight_x_command(_GUARD), _eight_x_command(_STOP_HOOK)
    elif case == "stop-hook-alone-in-the-uv-run-form":
        stop["command"] = _eight_x_command(_STOP_HOOK)
    elif case == "stop-hook-alone-naming-a-script-where-no-file-is":
        stop["command"] = _kernel_form(start, _STOP_HOOK, common, tmp_path / "sample-gone-skill-root" / "scripts")
    elif case == "second-stop-entry-beside-it":
        settings["hooks"]["Stop"].append({"hooks": [{"type": "command", "command": _eight_x_command(_STOP_HOOK)}]})
    elif case == "hook-script-file-missing":
        # Armed from a skill root that is no more, while the installed copy holds the scripts.
        gone = tmp_path / "sample-old-skill-root" / "scripts"
        assert not os.path.lexists(gone)
        guard["command"], stop["command"] = (_kernel_form(start, hook, common, gone) for hook in (_GUARD, _STOP_HOOK))
    elif case == "start-path-spelled-another-way":
        real = os.path.realpath(start)
        assert real != start
        guard["command"] = _kernel_form(real, _GUARD, common)
    elif case == "common-dir-of-another-repository":
        guard["command"] = _kernel_form(start, _GUARD, str(tmp_path / "sample-other-repository" / ".git"))
    elif case == "second-guard-entry-beside-it":
        settings["hooks"]["PreToolUse"].append({"matcher": "Bash", "hooks": [{"type": "command", "command": _eight_x_command(_GUARD)}]})
    else:
        # No entry of the record holds a start path, and the one the armed guard command names is gone.
        _drop_start_paths(fixture)
        os.unlink(start)
    _write(settings_file, settings)


@pytest.mark.parametrize("case", list(_TRIGGERS))
def test_trigger_cases(case, launch_repository, tmp_path):
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    start, common = _pin(fixture, env=env)
    # A folder ahead of the recorded one on PATH, so the interpreter the chooser finds is not the recorded one.
    found = _link(tmp_path / "sample-found-python" / fixture.minor, fixture.interpreter)
    env = dict(env, PATH=os.pathsep.join([str(fixture.bin), str(found.parent), str(fixture.python)]))
    _break(fixture, tmp_path, case, start, common)

    done = _rearm(fixture, env=env, answer=_TYPED)

    assert done.returncode == 0, done.stderr
    assert "Traceback" not in done.stderr, done.stderr
    armed = start if _TRIGGERS[case] == "recorded" else str(found)
    settings = _read(_settings_file(fixture))
    # Both hooks, once each, in the kernel start form on that interpreter, the installed copy's scripts named.
    assert _ucg_commands(settings, "PreToolUse", _GUARD) == [_kernel_form(armed, _GUARD, common)]
    assert _ucg_commands(settings, "Stop", _STOP_HOOK) == [_kernel_form(armed, _STOP_HOOK, common)]
    assert [item for group in settings["hooks"]["PreToolUse"] for item in group["hooks"] if _GUARD in item["command"]][0]["onFailure"] == "block"
    # The allow rule of the kernel start form on that interpreter, and an earlier one only where no segment record
    # holds its start path: there the rule is no longer one an arming of this repository is known to have written.
    kept = [_rule(start)] if case == "no-recorded-start-path-and-the-armed-one-gone" else []
    assert [rule for rule in settings["permissions"]["allow"] if rule.endswith(" -I -S -B:*)")] == [*kept, _rule(armed)]
    assert json.loads(done.stdout)["rearmed"]["guard"] == _kernel_form(armed, _GUARD, common)


# The word read only from a terminal, outside a Claude Code session: each case, and how rearm.py is started.
_WORD_SOURCES = {
    "typed-in-a-terminal": (True, {}),
    "handed-on-a-pipe": (False, {}),
    "typed-in-a-terminal-inside-a-claude-code-session": (True, {"CLAUDECODE": "1"}),
    "handed-on-a-pipe-inside-a-claude-code-session": (False, {"CLAUDECODE": "1"}),
}


@pytest.mark.parametrize("case", list(_WORD_SOURCES))
def test_word_read_only_from_a_terminal(case, launch_repository, tmp_path):
    """The word typed on a pipe, as a here-string a session writes hands it, or from inside a Claude Code session,
    re-arms nothing and writes nothing: rearm.py refuses, naming the terminal outside the session. Typed in a
    terminal outside a session, it re-arms."""
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    start, common = _pin(fixture, env=env)
    _break(fixture, tmp_path, "stop-hook-alone-in-the-uv-run-form", start, common)
    terminal, extra = _WORD_SOURCES[case]
    assert "CLAUDECODE" not in env
    before = _snapshot(fixture)

    done = _rearm(fixture, env=dict(env, **extra), answer=_TYPED, terminal=terminal)

    assert "Traceback" not in done.stderr, done.stderr
    if case == "typed-in-a-terminal":
        assert done.returncode == 0, done.stderr
        assert _ucg_commands(_read(_settings_file(fixture)), "Stop", _STOP_HOOK) == [_kernel_form(start, _STOP_HOOK, common)]
        return
    said = _words(done.stderr)
    assert done.returncode == 1 and done.stdout == "", done.stderr
    why = "inside a Claude Code session (CLAUDECODE is set" if extra else "its standard input is not a terminal"
    assert said.startswith("UltraCode-Goal: rearm.py refuses: it reads the word rearm only from a terminal"), said
    assert why in said and f"type `uv run --no-config {shlex.quote(str(_SCRIPTS.parent))}/scripts/rearm.py` in a terminal outside the session" in said, said
    assert _PROMPT not in said, said
    assert _snapshot(fixture) == before


def test_entry_past_a_later_folder_with_no_record(launch_repository, tmp_path):
    """Past a later segment folder that holds no record, as a session can make one under the state root, the current
    segment is the latest folder that holds a readable record: rearm.py appends its entry to that record and writes
    nothing in the later folder."""
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    start, common = _pin(fixture, env=env)
    segments = _state_root(fixture) / "segments"
    launched = max(name for name in os.listdir(segments) if _SEGMENT_FOLDER.fullmatch(name))
    later = segments / "seg-99991231T235959Z"
    later.mkdir()
    _break(fixture, tmp_path, "stop-hook-alone-in-the-uv-run-form", start, common)

    done = _rearm(fixture, env=env, answer=_TYPED)

    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["rearmed"]["segment"] == launched
    assert _entries(segments / launched / "segment.jsonl")[-1]["entry"] == "rearm"
    assert os.listdir(later) == []


@pytest.mark.parametrize("line", ["no-end", "an-end-written-as-text"])
def test_listing_line_with_no_integer_end(line, launch_repository, tmp_path):
    """A step-log listing line of the current segment that says no integer end (`to`): rearm.py lists the step-log
    entries since the latest listing line that does, and re-arms, with no traceback."""
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    start, common = _pin(fixture, env=env)
    segments = _state_root(fixture) / "segments"
    launched = max(name for name in os.listdir(segments) if _SEGMENT_FOLDER.fullmatch(name))
    listing = segments / launched / "step-log-listing.jsonl"
    bad = {"schema": 1, "segment": launched, "listed_at": "2026-12-09T00:00:00Z", "from": 0, "entries": []}
    if line == "an-end-written-as-text":
        bad["to"] = "1"
    _append_line(listing, bad)
    _append_line(_step_log(fixture), {"schema": 1, "entry": "decision", "story": "61-1-sample-story", "answer": "accept"})
    _break(fixture, tmp_path, "stop-hook-alone-in-the-uv-run-form", start, common)

    done = _rearm(fixture, env=env, answer=_TYPED)

    assert done.returncode == 0 and "Traceback" not in done.stderr, done.stderr
    assert "61-1-sample-story" in done.stderr, done.stderr


# ---------------------------------------------------------------------------
# Started as `uv run --no-config`, rearm.py reads no .python-version or uv.toml
# ---------------------------------------------------------------------------


def _uv_env(fixture, tmp_path: Path) -> dict:
    """An environment for the real uv: no uv variable of the caller's and no active environment (the one these
    tests run in would answer every search), PATH and the folder of uv-managed Pythons folders the fixture and the
    test made, no download and no network, the cache in the test's folder."""
    env = {
        name: value
        for name, value in _without_run_values(fixture.env).items()
        if not name.startswith("UV_") and name not in ("VIRTUAL_ENV", "CONDA_PREFIX")
    }
    env.update(
        PATH=os.pathsep.join([str(fixture.bin), str(fixture.python)]),
        UV_PYTHON_INSTALL_DIR=str(tmp_path / "uv-pythons"),
        UV_PYTHON_DOWNLOADS="never",
        UV_OFFLINE="1",
        UV_CACHE_DIR=str(tmp_path / "uv-cache"),
    )
    return env


@pytest.mark.parametrize("case", ["python-version-beside-it", "python-version-at-the-top-of-the-checkout", "uv-toml-at-the-top-of-the-checkout"])
def test_no_config_ignores_python_version(case, launch_repository, tmp_path, record_property):
    fixture = launch_repository
    uv = str(fixture.bin / "uv")
    record_property("uv_version", subprocess.run([uv, "--version"], capture_output=True, text=True, timeout=60).stdout.strip())
    # The installed copy, inside the checkout, as an install lays it out; a repository no launch pinned.
    scripts = _copy_of_scripts(fixture.repo / ".claude" / "skills" / "ultracode-goal")
    log = tmp_path / "steered-python.log"
    steered = _script(tmp_path / "steered-python" / "python3", f"printf 'started\\n' >> {shlex.quote(str(log))}\nexit 1\n")
    if case == "python-version-beside-it":
        (scripts / ".python-version").write_text(f"{steered}\n", encoding="utf-8")
    elif case == "python-version-at-the-top-of-the-checkout":
        (fixture.repo / ".python-version").write_text(f"{steered}\n", encoding="utf-8")
    else:
        (fixture.repo / "uv.toml").write_text('python-preference = "only-managed"\n', encoding="utf-8")
    env = _uv_env(fixture, tmp_path)

    done = subprocess.run([uv, "run", "--no-config", str(scripts / "rearm.py")], cwd=fixture.repo, env=env, input="", capture_output=True, text=True, timeout=_TIMEOUT)

    # rearm.py ran, on the interpreter PATH gives: its own refusal on a repository no launch pinned.
    assert done.returncode == 1, done.stderr
    assert "no 9.0.0 launch has pinned this repository" in _words(done.stderr), done.stderr
    assert not log.exists(), "uv started the interpreter the file names"
    # Without --no-config the same file steers uv, which never reaches rearm.py. Its own cache, so no environment the
    # first run left answers for it.
    env = dict(env, UV_CACHE_DIR=str(tmp_path / "uv-cache-steered"))
    steered_run = subprocess.run([uv, "run", str(scripts / "rearm.py")], cwd=fixture.repo, env=env, input="", capture_output=True, text=True, timeout=_TIMEOUT)
    assert steered_run.returncode not in (0, 1) and "rearm.py refuses" not in steered_run.stderr, steered_run.stderr
    assert log.exists() == (case != "uv-toml-at-the-top-of-the-checkout"), steered_run.stderr


# ---------------------------------------------------------------------------
# Where rearm.py cannot read what it needs, it refuses in its own words
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "case",
    ["a-folder-in-no-repository", "a-state-root-base-that-is-no-absolute-path", "a-settings-file-that-is-no-json", "a-guard-command-that-is-a-list"],
)
def test_refusal_where_it_cannot_read(case, launch_repository, tmp_path):
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    cwd = fixture.repo
    if case == "a-folder-in-no-repository":
        cwd = tmp_path / "sample-plain-folder"
        cwd.mkdir()
        expect = f"no .git at or above {os.path.realpath(cwd)}"
    elif case == "a-state-root-base-that-is-no-absolute-path":
        env["ULTRACODE_STATE_ROOT"] = "sample-state-root"
        expect = "ULTRACODE_STATE_ROOT is 'sample-state-root', not an absolute path"
    elif case == "a-settings-file-that-is-no-json":
        _pin(fixture, env=env)
        _settings_file(fixture).write_text("{", encoding="utf-8")
        expect = f"UCG cannot arm its hooks in {_settings_file(fixture)}: it is no JSON"
    else:
        _pin(fixture, env=env)
        settings = _read(_settings_file(fixture))
        settings["hooks"]["PreToolUse"].append({"matcher": "Bash", "hooks": [{"type": "command", "command": ["sample-runner", _GUARD]}]})
        _write(_settings_file(fixture), settings)
        expect = f"a PreToolUse hook item in {_settings_file(fixture)} names {_GUARD} in a command that is no string but a JSON list"
    before = _snapshot(fixture) if case == "a-guard-command-that-is-a-list" else None

    done = _rearm(fixture, env=env, cwd=cwd)

    assert done.returncode == 1 and not done.stdout, (done.returncode, done.stdout)
    assert "Traceback" not in done.stderr, done.stderr
    said = _words(done.stderr)
    assert f"UltraCode-Goal: rearm.py refuses: {expect}" in said, said
    if case in ("a-settings-file-that-is-no-json", "a-guard-command-that-is-a-list"):
        # The way out names this command, never preflight.
        assert "type rearm.py again" in said and "preflight" not in said, said
    if before is not None:
        assert len(done.stderr.strip().splitlines()) == 1 and _snapshot(fixture) == before, done.stderr


# ---------------------------------------------------------------------------
# What rearm.py shows before it writes, the word it waits for, and what it writes
# ---------------------------------------------------------------------------

_LOCAL = ".claude/settings.local.json"
_PROJECT_SETTINGS = ".claude/settings.json"
# A line of the pin check's differences as rearm.py prints it: the input, its pinned hash and its hash now, and the
# note on a local settings file that differs only in UCG's hook commands.
_DIFFERENCE = re.compile(r"^  (\S+): pinned (\S+), now (\S+?)(, only in UCG's hook commands)?$", re.MULTILINE)
_HASH = re.compile(r"[0-9a-f]{64}")
# The first words of the line rearm.py ends on once it wrote.
_CLOSING = "UltraCode-Goal: rearm.py re-armed"
# What that line adds where it wrote no new pin and a story start can come next, and the ways out it ends on. Where another
# input differs too, the steps that put back what differs come first.
_SHOWN_NEXT = " The next story start shows this as a failed check, pin-mismatch, until "
_NEXT_START = _SHOWN_NEXT + "what differs from the pin is put back as it was or you "
_STEPS_FIRST, _OR_UNTIL = _SHOWN_NEXT + "you take these steps, in this order: ", "; or until you "
_WAYS_OUT = "re-pin at a story boundary, through the pin break or the boundary declaration in `/ucg-resolve` (a segment takes one pin break)."
# The kernel script a kernel call in the tests starts, and the rule id of the guard's kernel-form rule.
_KERNEL_SCRIPT = _SCRIPTS / "gate_eval.py"
_KERNEL_FORM_RULE = "G-kernel-form-02"


def _pin_file(fixture) -> Path:
    return fixture.repo / ".git" / "ucg" / "pin.json"


def _current_record(fixture) -> Path:
    """The current segment's record of the pinned fixture repository."""
    segments = _state_root(fixture) / "segments"
    return segments / max(name for name in os.listdir(segments) if _SEGMENT_FOLDER.fullmatch(name)) / "segment.jsonl"


def _entries(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _append_line(path: Path, entry: dict) -> None:
    """`entry` appended to the log at `path` as one JSON line."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as stream:
        stream.write(json.dumps(entry) + "\n")


def _step_log(fixture) -> Path:
    return _state_root(fixture) / "resolve" / "step-log.jsonl"


def _answers(fixture, *texts: str) -> list[dict]:
    """A step-log entry for each text, appended as the operator's surface records an answer."""
    entries = [
        {"schema": 1, "entry": "decision", "written_at": "2026-01-01T00:00:00Z", "story": "61-1-sample-story", "answer": text}
        for text in texts
    ]
    for entry in entries:
        _append_line(_step_log(fixture), entry)
    return entries


def _pins(fixture, root: Path | None = None) -> dict[str, tuple]:
    """Both pin copies and both pin-history copies, each with its inode and its bytes (None where absent), the state
    root's under `root`, else under the one pin copy 1 names."""
    root = _state_root(fixture) if root is None else root
    paths = (_pin_file(fixture), root / "pin" / "pin.json", fixture.repo / ".git" / "ucg" / "pin-history.jsonl", root / "pin" / "history.jsonl")
    return {str(path): (os.stat(path).st_ino, path.read_bytes()) if os.path.lexists(path) else None for path in paths}


def _with_found(fixture, tmp_path: Path, env: dict) -> tuple[dict, Path]:
    """`env` with a folder ahead of the recorded one on PATH, and the interpreter there, which the chooser finds."""
    found = _link(tmp_path / "sample-found-python" / fixture.minor, fixture.interpreter)
    return dict(env, PATH=os.pathsep.join([str(fixture.bin), str(found.parent), str(fixture.python)])), found


def _closing(said: str) -> str:
    """The line rearm.py ends on once it wrote."""
    return next(line for line in said.splitlines() if line.startswith(_CLOSING))


# ---------------------------------------------------------------------------
# Before it writes, rearm.py prints the pin check's differences and the step-log entries since the last pin
# ---------------------------------------------------------------------------

_SHOWN = (
    "hook-commands-and-the-project-settings-differ",
    "no-input-differs",
    "answers-since-a-launch",
    "answers-since-a-re-arm-that-pinned",
)


@pytest.mark.parametrize("case", _SHOWN)
def test_prints_differences_and_answers(case, launch_repository, tmp_path):
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    start, common = _pin(fixture, env=env)
    env, found = _with_found(fixture, tmp_path, env)
    listed, since = [], []
    if case == "answers-since-a-launch":
        # Answers a launch re-pinning at a boundary lists; the answers after it are the ones since the last pin.
        segment = _current_record(fixture).parent.name
        listed = _answers(fixture, "sample answer the boundary launch lists")
        listed.append({"schema": 1, "entry": "boundary-declaration", "written_at": "2026-01-01T00:00:01Z", "segment": segment})
        _append_line(_step_log(fixture), listed[-1])
        start, common = _pin(fixture, env=_without_run_values(fixture.env))
        assert _current_record(fixture).parent.name != segment, "the boundary launch opened no new segment"
        since = _answers(fixture, "sample answer after the launch", "sample second answer after the launch")
    elif case == "answers-since-a-re-arm-that-pinned":
        # Answers a re-arm that pinned lists; the answers after it are the ones since the last pin.
        listed = _answers(fixture, "sample answer the re-arm lists")
        os.unlink(start)
        first = _rearm(fixture, env=env, answer=_TYPED)
        assert first.returncode == 0, first.stderr
        start = str(found)
        since = _answers(fixture, "sample answer after the re-arm")
    if case == "hook-commands-and-the-project-settings-differ":
        _break(fixture, tmp_path, "hook-command-not-in-the-kernel-start-form", start, common)
        _write(fixture.repo / _PROJECT_SETTINGS, {"env": {"SAMPLE_SETTING": "sample"}})
    else:
        os.unlink(start)
    pinned = _read(_pin_file(fixture))["manifest"]
    before = _snapshot(fixture)

    # No word typed: what it shows comes before anything is written.
    done = _rearm(fixture, env=env)

    assert _snapshot(fixture) == before, "rearm.py wrote before the word was typed"
    said = done.stderr
    assert _PROMPT in _words(said), said
    # The pin check's differences, input by input, each with its pinned hash and its hash now.
    shown = {match[1]: match for match in _DIFFERENCE.finditer(said)}
    if case == "hook-commands-and-the-project-settings-differ":
        assert sorted(shown) == sorted([_PROJECT_SETTINGS, _LOCAL]), said
        # Each hash now is the one the manifest gives that input now.
        now = _kernel_values(_SCRIPTS, start, common, env, fixture.repo, _current_record(fixture).parent.name)["manifest"]["inputs"]
        for name, match in shown.items():
            assert match[2] == pinned[name] and match[3] == now[name]["sha256"] != pinned[name], (name, match[0], now.get(name))
        # The local settings file differs only in UCG's hook commands; the project settings file does not.
        assert shown[_LOCAL][4] and not shown[_PROJECT_SETTINGS][4], said
    else:
        assert shown == {} and "none: every input is as the pin holds it" in said, said
    # Every step-log entry since the last pin, and none before it.
    assert f"Every step-log entry since the last pin ({len(since)}):" in said, said
    for entry in since:
        assert f"  {json.dumps(entry)}\n" in said, (entry, said)
    for entry in listed:
        assert json.dumps(entry) not in said and entry.get("answer", entry["entry"]) not in said, (entry, said)
    # What it will write once the word is typed: the interpreter, the segment-record entry, and the pin or why none.
    words = _words(said)
    assert f"an entry appended to the record of the segment {_current_record(fixture).parent.name}" in words, said
    if case == "hook-commands-and-the-project-settings-differ":
        assert f"on the recorded start path {start}, whose interpreter passes the self-check" in words, said
        assert f"no new pin, since these inputs differ from the pinned ones other than in UCG's hook commands: `{_PROJECT_SETTINGS}`." in words, said
    else:
        assert "on the interpreter inside the tested range that launch step 3 chooses" in words, said
        assert "a new pin under that segment, with one pin-history entry of class ruling, reason interpreter-gone." in words, said


# ---------------------------------------------------------------------------
# Given any input but the word it shows, rearm.py writes nothing
# ---------------------------------------------------------------------------

_NOT_THE_WORD = {
    "no-input-at-all": "",
    "an-empty-line": "\n",
    "yes": "yes\n",
    "the-word-in-capitals": _WORD.upper() + "\n",
    "the-word-after-a-blank": " " + _TYPED,
    "the-word-and-another-word": _WORD + " now\n",
    "the-word-on-the-second-line": "\n" + _TYPED,
}


@pytest.mark.parametrize("case", list(_NOT_THE_WORD))
def test_needs_typed_word(case, launch_repository, tmp_path):
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    # An installed copy of the skill inside the fixture's checkout, which pins and arms the repository, so the snapshot
    # covers the copy rearm.py runs from; the launch writes no compiled module into it.
    installed = _copy_of_scripts(fixture.repo / ".claude" / "skills" / "ultracode-goal")
    start, _common = _pin(fixture, script=installed / "preflight_check.py", env=dict(env, PYTHONDONTWRITEBYTECODE="1"))
    env, _found = _with_found(fixture, tmp_path, env)
    os.unlink(start)
    assert not list(installed.rglob("__pycache__"))
    before = _snapshot(fixture)

    done = _rearm(fixture, script=installed / "rearm.py", env=env, answer=_NOT_THE_WORD[case])

    # Started with no -B and no PYTHONDONTWRITEBYTECODE, as `uv run --no-config` starts it, it writes no compiled module.
    assert "PYTHONDONTWRITEBYTECODE" not in env
    assert not list(installed.rglob("__pycache__")), "rearm.py wrote compiled modules into the skill copy"
    assert _snapshot(fixture) == before, f"rearm.py wrote on {_NOT_THE_WORD[case]!r}"
    said = _words(done.stderr)
    # It showed the word it waits for, then refused in its own words.
    assert _PROMPT in said, said
    assert done.returncode == 1 and not done.stdout and "Traceback" not in done.stderr, (done.returncode, done.stdout, done.stderr)
    assert f"waits for the word {_WORD}, so it wrote nothing" in said, said


# ---------------------------------------------------------------------------
# Differences only in the hook commands: a new pin and one pin-history entry, under the same segment
# ---------------------------------------------------------------------------

# Each case of a re-arm that pins, and the reason its pin-history entry gives.
_PINNING = {
    "start-path-gone": "interpreter-gone",
    "self-check-fails-on-the-start-path": "hooks-rearmed",
    "hook-command-not-in-the-kernel-start-form": "hooks-rearmed",
    "hook-script-file-missing": "hooks-rearmed",
    "a-rule-saved-in-the-allow-list-since-the-pin": "hooks-rearmed",
}


@pytest.mark.parametrize("case", list(_PINNING))
def test_new_pin_same_segment(case, launch_repository, tmp_path):
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    start, common = _pin(fixture, env=env)
    env, found = _with_found(fixture, tmp_path, env)
    trigger = "hook-command-not-in-the-kernel-start-form" if case.startswith("a-rule") else case
    _break(fixture, tmp_path, trigger, start, common)
    if case.startswith("a-rule"):
        # A rule Claude Code saved since the pin: the allow list, which the pin leaves out.
        settings = _read(_settings_file(fixture))
        settings["permissions"]["allow"].append("Bash(sample-tool:*)")
        _write(_settings_file(fixture), settings)
    old_pin, record = _read(_pin_file(fixture)), _current_record(fixture)
    old_entries, old_pins = _entries(record), _pins(fixture)
    segments = sorted(os.listdir(record.parent.parent))

    done = _rearm(fixture, env=env, answer=_TYPED)

    assert done.returncode == 0, done.stderr
    new_pin, pins = _read(_pin_file(fixture)), _pins(fixture)
    pin_1, pin_2, history_1, history_2 = old_pins
    # A new pin, both copies written anew and alike, under the same segment.
    assert pins[pin_1][0] != old_pins[pin_1][0] and pins[pin_2][0] != old_pins[pin_2][0], "the pin copies were not written"
    assert pins[pin_1][1] == pins[pin_2][1]
    assert new_pin["segment"] == old_pin["segment"] == record.parent.name
    assert sorted(os.listdir(record.parent.parent)) == segments
    # It holds nothing new but UCG's hook commands.
    assert set(new_pin["manifest"]) == set(old_pin["manifest"])
    assert {name for name, value in new_pin["manifest"].items() if value != old_pin["manifest"][name]} <= {_LOCAL}
    # One pin-history entry, the same line in each copy, of class ruling, with its reason and both pin hashes.
    added = []
    for path in (history_1, history_2):
        old, now = old_pins[path][1], pins[path][1]
        assert now.startswith(old), path
        added.append(now[len(old) :])
    assert added[0] == added[1] and added[0].count(b"\n") == 1 and added[0].endswith(b"\n"), added
    ruling = json.loads(added[0])
    assert (ruling["class"], ruling["reason"], ruling["segment"]) == ("ruling", _PINNING[case], old_pin["segment"]), ruling
    assert (ruling["old_pin_digest"], ruling["new_pin_digest"]) == (old_pin["pin_digest"], new_pin["pin_digest"]), ruling
    assert (ruling["old_pin_digest"] != ruling["new_pin_digest"]) == (_TRIGGERS[trigger] == "found"), ruling
    # Carried by an entry appended to the current segment's record, which names the interpreter it re-armed on.
    entries = _entries(record)
    assert entries[:-1] == old_entries and len(entries) == len(old_entries) + 1, entries[len(old_entries) - 1 :]
    carrier = entries[-1]
    assert carrier["segment"] == old_pin["segment"] and carrier["pin_digest"] == new_pin["pin_digest"], carrier
    assert carrier["pin_history_hashes"] == [hashlib.sha256(added[0]).hexdigest()], carrier
    assert carrier["start_path"] == (start if _TRIGGERS[trigger] == "recorded" else str(found)), carrier
    assert "wrote a new pin" in _closing(done.stderr) and _SHOWN_NEXT.strip() not in _closing(done.stderr), done.stderr


# ---------------------------------------------------------------------------
# Another input differing: re-armed, its segment-record entry appended, no pin and no pin-history entry
# ---------------------------------------------------------------------------


def _append_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as stream:
        stream.write(text)


def _local_settings_with(fixture, change) -> None:
    """The fixture's local settings file, with `change` made to what it holds."""
    settings = _read(_settings_file(fixture))
    change(settings)
    _write(_settings_file(fixture), settings)


def _plan_row_added(fixture) -> None:
    """One more line in the current segment's launch plan-row record."""
    record = _current_record(fixture).parent / "plan-rows-launch.jsonl"
    assert record.is_file(), record
    _append_line(record, {"schema": 1, "entry": "plan-rows", "point": "launch", "epic": "61", "segment": record.parent.name, "rows": []})


# Each input kind of the manifest, changed after the pin: the inputs rearm.py names, and the change.
_OTHER_INPUTS = {
    "an-installed-ucg-skill-folder": (
        (".claude/skills/ucg-dev-story",),
        lambda fixture: _append_text(fixture.repo / ".claude" / "skills" / "ucg-dev-story" / "SKILL.md", "\nA sample line.\n"),
    ),
    "the-ucg-copy-under-bmad": (("_bmad/ucg",), lambda fixture: _append_text(fixture.repo / "_bmad" / "ucg" / "VERSION", "0.0.1\n")),
    "a-tea-skill-folder": (
        (".claude/skills/bmad-testarch-atdd",),
        lambda fixture: _append_text(fixture.repo / ".claude" / "skills" / "bmad-testarch-atdd" / "SKILL.md", "\nA sample line.\n"),
    ),
    "tea-configuration": (("_bmad/tea/config.yaml",), lambda fixture: _append_text(fixture.repo / "_bmad" / "tea" / "config.yaml", "sample_key: true\n")),
    "a-ucg-configuration-layer": (
        ("_bmad/custom/ultracode-goal.toml",),
        lambda fixture: _append_text(fixture.repo / "_bmad" / "custom" / "ultracode-goal.toml", "[workflow]\n"),
    ),
    "a-customization-layer-of-a-tea-skill": (
        ("_bmad/custom/bmad-testarch-trace.user.toml",),
        lambda fixture: _append_text(fixture.repo / "_bmad" / "custom" / "bmad-testarch-trace.user.toml", "[workflow]\n"),
    ),
    "a-bmad-configuration-file": (("_bmad/config.toml",), lambda fixture: _append_text(fixture.repo / "_bmad" / "config.toml", "[core]\n")),
    "the-project-settings-file": ((_PROJECT_SETTINGS,), lambda fixture: _write(fixture.repo / _PROJECT_SETTINGS, {"env": {"SAMPLE_SETTING": "sample"}})),
    "the-plan-row-record": (("plan-row-record",), _plan_row_added),
    "a-key-of-the-local-settings-file": ((_LOCAL,), lambda fixture: _local_settings_with(fixture, lambda s: s.update(env={"SAMPLE_SETTING": "sample"}))),
    "an-operator-hook-in-the-local-settings-file": (
        (_LOCAL,),
        lambda fixture: _local_settings_with(fixture, lambda s: s["hooks"].setdefault("PostToolUse", []).append(_OWN_HOOK)),
    ),
    "a-rule-beside-the-allow-list": (
        (_LOCAL,),
        lambda fixture: _local_settings_with(fixture, lambda s: s["permissions"].update(deny=["Bash(sample-tool:*)"])),
    ),
    "two-inputs": (
        (_PROJECT_SETTINGS, "_bmad/tea/config.yaml"),
        lambda fixture: (
            _write(fixture.repo / _PROJECT_SETTINGS, {"env": {"SAMPLE_SETTING": "sample"}}),
            _append_text(fixture.repo / "_bmad" / "tea" / "config.yaml", "sample_key: true\n"),
        ),
    ),
}


@pytest.mark.parametrize("case", list(_OTHER_INPUTS))
def test_other_difference_no_pin(case, launch_repository, tmp_path):
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    start, common = _pin(fixture, env=env)
    env, found = _with_found(fixture, tmp_path, env)
    # UCG's hook commands in 8.0.0's form and the start path gone: the local settings file differs in UCG's hook
    # commands, and the chooser finds another interpreter.
    _break(fixture, tmp_path, "hook-command-not-in-the-kernel-start-form", start, common)
    os.unlink(start)
    inputs, change = _OTHER_INPUTS[case]
    change(fixture)
    record = _current_record(fixture)
    old_entries, old_pins = _entries(record), _pins(fixture)

    done = _rearm(fixture, env=env, answer=_TYPED)

    assert done.returncode == 0, done.stderr
    # The hooks re-armed, on the interpreter the chooser found.
    settings = _read(_settings_file(fixture))
    assert _ucg_commands(settings, "PreToolUse", _GUARD) == [_kernel_form(str(found), _GUARD, common)]
    assert _ucg_commands(settings, "Stop", _STOP_HOOK) == [_kernel_form(str(found), _STOP_HOOK, common)]
    # Its segment-record entry appended, with the new interpreter and no pin.
    entries = _entries(record)
    assert entries[:-1] == old_entries and len(entries) == len(old_entries) + 1, entries[len(old_entries) - 1 :]
    assert entries[-1]["start_path"] == str(found) and entries[-1]["segment"] == record.parent.name, entries[-1]
    assert "pin_digest" not in entries[-1] and "pin_history_hashes" not in entries[-1], entries[-1]
    # No pin and no pin-history entry written.
    assert _pins(fixture) == old_pins, "rearm.py wrote a pin or a pin-history entry"
    # Before it wrote, it listed each of those inputs as differing, and the local settings file as differing only in
    # UCG's hook commands where it is not one of them.
    shown = {match[1]: match for match in _DIFFERENCE.finditer(done.stderr)}
    assert set(inputs) <= set(shown) and not any(shown[name][4] for name in inputs), sorted(shown)
    assert _LOCAL in inputs or shown[_LOCAL][4], shown.get(_LOCAL)
    # It says it wrote no new pin, naming each input that differs other than in UCG's hook commands.
    closing = _closing(done.stderr)
    assert "wrote no new pin" in closing, closing
    # Then that the next story start shows them, with the re-pin that takes them as pinned.
    before, after = closing.split(_STEPS_FIRST)
    assert sorted(re.findall(r"`([^`]+)`", before)) == sorted(inputs), closing
    steps, re_pin = after.split(_OR_UNTIL)
    # The steps name each of the inputs, the local settings file by its path, since the re-arm wrote it.
    assert sorted(re.findall(r"`([^`]+)`", steps)) == sorted(set(inputs) - {_LOCAL}), closing
    assert f"put {_settings_file(fixture)} back as it was before this re-arm" in steps, closing
    assert ("every other change made in it since the pin undone" in steps) is (_LOCAL in inputs), closing
    assert re_pin == _WAYS_OUT, closing


# ---------------------------------------------------------------------------
# After a re-arm that picked a new interpreter: the readers take the latest entry that holds each value
# ---------------------------------------------------------------------------

# A process that makes one kernel git call through lib/git_call.py from its working folder, and prints the git path
# the call starts and what it printed.
_GIT_CALL_DRIVER = """\
import json
import os
import sys

sys.path.insert(0, sys.argv[1])
from lib import git_call

done = git_call.git_call(["git", "rev-parse", "--is-inside-work-tree"], cwd=os.getcwd(), write=False, text=True)
print(json.dumps({"path": git_call.git_path(), "out": done.stdout.strip()}))
"""


def _other_interpreter(folder: Path) -> Path:
    """A copy of the interpreter the tests run on, in `folder`'s `bin`, beside a link to its standard library: the same
    version, at another real path."""
    base = Path(fixture_interpreter := os.path.realpath(getattr(sys, "_base_executable", sys.executable)))
    (folder / "bin").mkdir(parents=True)
    copy = folder / "bin" / base.name
    try:
        os.link(fixture_interpreter, copy)
    except OSError:
        shutil.copy2(fixture_interpreter, copy)
    os.symlink(base.parent.parent / "lib", folder / "lib")
    assert os.path.realpath(copy) != fixture_interpreter
    return copy


def _logging_git(path: Path, log: Path, real_git: str) -> Path:
    """A `git` at `path` that notes each start in `log`, then runs the real git with the same arguments."""
    return _script(path, f"printf '%s\\n' \"$*\" >> {shlex.quote(str(log))}\nexec {shlex.quote(real_git)} \"$@\"\n")


def _rearmed_on_another_interpreter(fixture, tmp_path: Path) -> types.SimpleNamespace:
    """A pinned fixture whose start path went, re-armed by rearm.py, the word typed, on another interpreter (a copy of
    the one the tests run on, at another real path) and with the `git` PATH held first, one that notes each start.
    Then the old start path put back, the `git` the launch recorded replaced by one that notes each start too, and an
    entry appended to the current segment's record that holds neither a start path nor a `git` path. The environment
    it returns holds a third such `git` first on PATH."""
    env = _without_run_values(fixture.env)
    old_start, common = _pin(fixture, env=env)
    record = _current_record(fixture)
    old_git = [entry["git"] for entry in _entries(record) if isinstance(entry.get("git"), str)][-1]
    real_git = os.path.realpath(old_git)
    logs = types.SimpleNamespace(recorded=tmp_path / "recorded-git.log", rearmed=tmp_path / "re-armed-git.log", first=tmp_path / "first-on-path-git.log")
    other = _other_interpreter(tmp_path / "sample-other-python")
    new_git = _logging_git(tmp_path / "sample-re-armed-git" / "git", logs.rearmed, real_git)
    os.unlink(old_start)
    done = _rearm(fixture, env=dict(env, PATH=os.pathsep.join([str(new_git.parent), str(fixture.bin), str(other.parent)])), answer=_TYPED)
    assert done.returncode == 0, done.stderr
    new_start = json.loads(done.stdout)["rearmed"]["interpreter"]["start_path"]
    assert new_start == str(other), new_start
    _link(Path(old_start), fixture.interpreter)
    os.unlink(old_git)
    _logging_git(Path(old_git), logs.recorded, real_git)
    _append_line(record, {"schema": 1, "entry": "sample-later-entry", "segment": record.parent.name})
    first = _logging_git(tmp_path / "sample-first-on-path-git" / "git", logs.first, real_git)
    for log in vars(logs).values():
        log.unlink(missing_ok=True)
    return types.SimpleNamespace(
        old_start=old_start,
        new_start=new_start,
        common=common,
        new_git=str(new_git),
        logs=logs,
        guard=_ucg_commands(_read(_settings_file(fixture)), "PreToolUse", _GUARD)[0],
        env=dict(env, PATH=os.pathsep.join([str(first.parent), env["PATH"]])),
    )


# What the kernel's own functions render, in a process of their own: the hook commands and the allow rule on a start
# path, and, given a checkout and a segment, the manifest now.
_KERNEL_VALUES = (
    "import json, sys\n"
    "sys.path.insert(0, sys.argv[1])\n"
    "from lib import launch_steps, pin_common\n"
    "start, common, top, segment = sys.argv[2:6]\n"
    "values = {\n"
    "    'guard': launch_steps.hook_command(start, launch_steps.GUARD_HOOK, common),\n"
    "    'stop': launch_steps.hook_command(start, launch_steps.STOP_HOOK, common),\n"
    "    'allow_rule': launch_steps.allow_rule(start),\n"
    "}\n"
    "if segment:\n"
    "    values['manifest'] = pin_common.manifest(top, segment)\n"
    "print(json.dumps(values))\n"
)


def _kernel_values(scripts: Path, start: str, common: str, env: dict, top: Path | None = None, segment: str = "") -> dict:
    """What the kernel functions of the scripts folder `scripts` render on the start path `start` (see _KERNEL_VALUES)."""
    done = subprocess.run(
        [sys.executable, "-B", "-c", _KERNEL_VALUES, str(scripts), start, common, str(top or ""), segment],
        cwd=scripts,
        env=env,
        capture_output=True,
        text=True,
        timeout=_TIMEOUT,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _recorded_start_path(fixture) -> str | None:
    """The start path of the latest entry of the current segment's record that holds one."""
    held = [entry["start_path"] for entry in _entries(_current_record(fixture)) if isinstance(entry.get("start_path"), str)]
    return held[-1] if held else None


def _hook(command: str, event: dict, fixture, env: dict) -> subprocess.CompletedProcess:
    """The hook command `command` started through the shell, as Claude Code starts one, on the hook input `event`."""
    return subprocess.run(["/bin/sh", "-c", command], cwd=fixture.repo, env=env, input=json.dumps(event), capture_output=True, text=True, timeout=_TIMEOUT)


def _bash_call(command: str, fixture) -> dict:
    return {"hook_event_name": "PreToolUse", "session_id": "sample-session", "tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(fixture.repo)}


def _kernel_call(start: str, script: Path = _KERNEL_SCRIPT) -> str:
    """A call of `script` in the kernel start form on the start path `start`, each path as `shlex.quote` writes it."""
    return f"{shlex.quote(start)} -I -S -B {shlex.quote(str(script))} --help"


def _logged(log: Path) -> str:
    return log.read_text(encoding="utf-8") if log.exists() else ""


@pytest.mark.parametrize("reader", ["guard-kernel-form-rule", "kernel-script-self-check", "git-call", "guard-copy-of-git-call"])
def test_readers_take_latest_entry(reader, launch_repository, tmp_path):
    fixture = launch_repository
    after = _rearmed_on_another_interpreter(fixture, tmp_path)

    if reader == "guard-kernel-form-rule":
        allowed = _hook(after.guard, _bash_call(_kernel_call(after.new_start), fixture), fixture, after.env)
        denied = _hook(after.guard, _bash_call(_kernel_call(after.old_start), fixture), fixture, after.env)
        assert allowed.returncode == 0 and not allowed.stdout.strip(), (allowed.returncode, allowed.stdout, allowed.stderr)
        assert denied.returncode == 2, (denied.returncode, denied.stdout, denied.stderr)
        decided = json.loads(denied.stdout)["hookSpecificOutput"]
        assert decided["permissionDecision"] == "deny" and _KERNEL_FORM_RULE in decided["permissionDecisionReason"], decided
        # The command the deny prints starts on the start path the latest entry that holds one gives.
        assert f"`{shlex.quote(after.new_start)} -I -S -B " in decided["permissionDecisionReason"], decided
        return
    if reader == "kernel-script-self-check":
        runs = {
            start: subprocess.run(
                [start, *_FLAGS, str(_KERNEL_SCRIPT), "--help"], cwd=fixture.repo, env=after.env, capture_output=True, text=True, timeout=_TIMEOUT
            )
            for start in (after.new_start, after.old_start)
        }
        passed, refused = runs[after.new_start], runs[after.old_start]
        assert passed.returncode == 0 and "refuses to start" not in passed.stderr and "usage" in passed.stdout.lower(), passed.stderr
        # Started on the old start path, it refuses, naming the start path the latest entry that holds one gives.
        assert refused.returncode == 1 and "refuses to start" in refused.stderr, refused.stderr
        assert f"{shlex.quote(after.new_start)} -I -S -B {shlex.quote(str(_KERNEL_SCRIPT))}" in refused.stderr, refused.stderr
        return
    if reader == "git-call":
        done = subprocess.run(
            [sys.executable, "-I", "-c", _GIT_CALL_DRIVER, str(_SCRIPTS)], cwd=fixture.repo, env=after.env, capture_output=True, text=True, timeout=_TIMEOUT
        )
        assert done.returncode == 0, done.stderr
        called = json.loads(done.stdout)
        assert called == {"path": after.new_git, "out": "true"}, called
    else:
        done = _hook(after.guard, _bash_call("git push", fixture), fixture, after.env)
        assert done.returncode in (0, 2) and "raised an error" not in done.stdout, (done.returncode, done.stdout, done.stderr)
    # The git the re-arm's entry holds ran; neither the git the launch recorded nor the one first on PATH did.
    assert _logged(after.logs.rearmed), "the git the latest entry that holds one gives did not run"
    assert _logged(after.logs.recorded) == "" and _logged(after.logs.first) == "", (_logged(after.logs.recorded), _logged(after.logs.first))


# ---------------------------------------------------------------------------
# --assert-armed, and the hook commands a re-arm writes
# ---------------------------------------------------------------------------

_EPIC_BRANCH = "ultracode/epic-61"


def _git_helper():
    if str(_SCRIPTS / "tests") not in sys.path:
        sys.path.insert(0, str(_SCRIPTS / "tests"))
    import ucg_git

    return ucg_git


@pytest.mark.parametrize("hooks", ["re-armed-on-the-new-start-path", "naming-the-old-start-path"])
def test_assert_armed_takes_latest_start_path(hooks, launch_repository, tmp_path):
    fixture = launch_repository
    after = _rearmed_on_another_interpreter(fixture, tmp_path)
    if hooks == "naming-the-old-start-path":
        settings = _read(_settings_file(fixture))
        for event, hook in (("PreToolUse", _GUARD), ("Stop", _STOP_HOOK)):
            for group in settings["hooks"][event]:
                for item in group["hooks"]:
                    if hook in item["command"]:
                        item["command"] = _kernel_form(after.old_start, hook, after.common)
        _write(_settings_file(fixture), settings)
    _git_helper().git(fixture.repo, "checkout", "-q", "-b", _EPIC_BRANCH)

    done = fixture.run(env=after.env, args=("--assert-armed",), kernel_form=True)

    assert done.returncode in (0, 1), done.stderr
    checked = json.loads(done.stdout)["checks"]["hooks"]
    if hooks == "re-armed-on-the-new-start-path":
        assert checked["ok"] and checked["kernel_form"] and checked["command_problems"] == [], checked
    else:
        assert not checked["ok"] and len(checked["command_problems"]) == 2, checked
        assert all("not the recorded start path" in problem and after.new_start in problem for problem in checked["command_problems"]), checked


# Each case: the folder that holds the interpreter a re-arm picks, and the skill root.
_FORM_CASES = {
    "plain-paths": ("sample-home", "sample-skill-root"),
    "start-path-and-skill-root-with-a-space": ("sample home folder", "sample skill root"),
}


@pytest.mark.parametrize("case", list(_FORM_CASES))
def test_rearm_writes_kernel_form(case, launch_repository, tmp_path):
    fixture = launch_repository
    home_name, root_name = _FORM_CASES[case]
    scripts = _copy_of_scripts(tmp_path / root_name)
    old_start, common = _pin(fixture, scripts / "preflight_check.py", _without_run_values(fixture.env))
    assert _rule(old_start) in _read(_settings_file(fixture))["permissions"]["allow"]
    os.unlink(old_start)
    # The interpreter set up as a host gives it: under a home folder, PATH and uv's managed-Python folder being folders
    # the test made.
    home = tmp_path / home_name
    python = home / "sample-python"
    python.mkdir(parents=True)
    interpreter = python / fixture.minor
    os.symlink(fixture.interpreter, interpreter)
    pythons = home / "sample-uv-pythons"
    pythons.mkdir()
    made = {"PATH": os.pathsep.join([str(fixture.bin), str(python)]), "UV_PYTHON_INSTALL_DIR": str(pythons)}
    env = _without_run_values(dict(_git_helper().kernel_env(home, made), ULTRACODE_STATE_ROOT=str(fixture.state_base)))

    done = _rearm(fixture, scripts / "rearm.py", env, answer=_TYPED)

    assert done.returncode == 0, done.stderr
    rearmed = json.loads(done.stdout)["rearmed"]
    start = rearmed["interpreter"]["start_path"]
    assert start == str(interpreter), start
    rendered = _kernel_values(scripts, start, common, env)
    assert rearmed["allow_rule"] == rendered["allow_rule"] == _rule(start), (rearmed, rendered)
    if " " in home_name:
        assert " " in start and " " in str(scripts), (start, scripts)
    settings = _read(_settings_file(fixture))
    hooks = {name: str(scripts / "hooks" / name) for name in (_GUARD, _STOP_HOOK)}
    expected = {name: _kernel_form(start, name, common, scripts) for name in hooks}
    # The guard: one item, on the all-tools matcher, with "onFailure": "block"; the Stop hook: one item, no onFailure.
    guard = [(group, item) for group in settings["hooks"]["PreToolUse"] for item in group["hooks"] if _GUARD in item["command"]]
    assert len(guard) == 1 and guard[0][0].get("matcher") == "*", guard
    assert guard[0][1] == {"type": "command", "command": expected[_GUARD], "onFailure": "block"}, guard
    stop = [item for group in settings["hooks"]["Stop"] for item in group["hooks"] if _STOP_HOOK in item["command"]]
    assert stop == [{"type": "command", "command": expected[_STOP_HOOK]}], stop
    # Each command, read as the shell reads it: the kernel start form's six words, no assignment before them.
    for name, command in expected.items():
        assert shlex.split(command) == [start, *_FLAGS, hooks[name], common], command
    # The allow rule rewritten for the new start path, by the launch's rule, the old one gone.
    assert [rule for rule in settings["permissions"]["allow"] if rule.endswith(" -I -S -B:*)")] == [rendered["allow_rule"]], settings["permissions"]
    # On the next tool call each hook starts and passes its own check.
    read = {"hook_event_name": "PreToolUse", "session_id": "sample-session", "tool_name": "Read", "tool_input": {"file_path": str(fixture.repo / "pytest.ini")}, "cwd": str(fixture.repo)}
    for event in (read, _bash_call(_kernel_call(start, scripts / _KERNEL_SCRIPT.name), fixture)):
        ran = _hook(expected[_GUARD], event, fixture, env)
        assert ran.returncode == 0 and not ran.stdout.strip() and "kernel start form" not in ran.stderr, (event["tool_name"], ran.returncode, ran.stdout, ran.stderr)
    stopped = _hook(expected[_STOP_HOOK], {"hook_event_name": "Stop", "session_id": "sample-session", "cwd": str(fixture.repo)}, fixture, env)
    assert stopped.returncode == 0 and "kernel start form" not in stopped.stderr, (stopped.returncode, stopped.stderr)


# ---------------------------------------------------------------------------
# Where no pin or no segment can be read, and where a pinned input cannot be read
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("case", ["no-segment-folder-left", "both-pin-copies-holding-no-manifest"])
def test_no_pin_where_the_pin_or_segment_cannot_be_read(case, launch_repository, tmp_path):
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    start, common = _pin(fixture, env=env)
    env, found = _with_found(fixture, tmp_path, env)
    root = _state_root(fixture)
    if case == "both-pin-copies-holding-no-manifest":
        # The same bytes in both copies, a pin record with no manifest: the pair agrees, and no input can be compared.
        os.unlink(start)
        pin = _read(_pin_file(fixture))
        del pin["manifest"]
        data = json.dumps(pin, indent=2, sort_keys=True) + "\n"
        for path in (_pin_file(fixture), root / "pin" / "pin.json"):
            path.write_text(data, encoding="utf-8")
    else:
        # The interpreter the hooks start on gone too, so the hooks cannot start.
        os.unlink(start)
        shutil.rmtree(root / "segments")
    old_pins = _pins(fixture)

    done = _rearm(fixture, env=env, answer=_TYPED)

    assert done.returncode == 0 and "Traceback" not in done.stderr, done.stderr
    assert _ucg_commands(_read(_settings_file(fixture)), "PreToolUse", _GUARD) == [_kernel_form(str(found), _GUARD, common)]
    assert _pins(fixture, root) == old_pins, "rearm.py wrote a pin or a pin-history entry"
    closing = _closing(done.stderr)
    assert "wrote no new pin" in closing, closing
    if case == "both-pin-copies-holding-no-manifest":
        assert "\n  none compared: pin copy 1 cannot be read or holds no manifest\n" in done.stderr, done.stderr
        assert f"pin copy 1, {_pin_file(fixture)}, cannot be read or holds no manifest" in _words(closing), closing
        assert closing.endswith(_NEXT_START + _WAYS_OUT), closing
        return
    # No story starts before a launch writes a segment record: the line says nothing of the next one.
    assert _SHOWN_NEXT.strip() not in closing, closing
    # No segment's folder to append to: none is made, and it says so before and after it writes. The plan-row record the
    # pin hashed went with its segment's folder, so it names the step that works: a pin-break ruling, then preflight's
    # segment launch.
    assert not os.path.lexists(root / "segments"), sorted(os.listdir(root / "segments"))
    assert "\n  no segment-record entry, since no segment folder under the state root holds a record that reads;\n" in done.stderr, done.stderr
    assert "the segment None" not in done.stderr, done.stderr
    words = _words(closing)
    assert "appended no segment-record entry" in words and "no segment record is there to carry one" in words, closing
    assert "These inputs differ from the pinned ones other than in UCG's hook commands: `plan-row-record`" in words, closing
    # The hooks it just armed can write that step's slot, so it gives no line to append.
    assert "the pin-break ruling in `/ucg-resolve` writes that entry" in words and "then preflight's segment launch" in words, closing
    assert '"entry": ' not in words, closing


# ---------------------------------------------------------------------------
# Where no segment record that reads holds a start path, the step it names launches
# ---------------------------------------------------------------------------

# Each case: what is left of the current segment's record, and whether the interpreter the hooks start on is gone or
# the hooks are sound. A record that does not read ends rearm.py instead (test_a_log_it_reads_that_does_not_read_ends_it).
_NO_START = [
    ("record-deleted", "start-path-gone"),
    ("record-deleted", "sound"),
    ("record-with-no-start-path", "sound"),
]


def _leave_no_start_path(fixture, state: str) -> None:
    """Leave the current segment's record holding no start path a reader takes, as `state` says, its folder and its
    plan-row record kept."""
    record = _current_record(fixture)
    if state == "record-deleted":
        record.unlink()
    else:
        _drop_start_paths(fixture)


def _preflight_the_guard_lets_through(fixture) -> list[str]:
    """Preflight in the kernel start form on the start path the armed guard command names: the one kernel call the
    guard lets through where no segment record holds a start path."""
    own = shlex.split(_ucg_commands(_read(_settings_file(fixture)), "PreToolUse", _GUARD)[0])[0]
    return [
        own,
        *_FLAGS,
        str(_PREFLIGHT),
        "--project-root",
        str(fixture.repo),
        "--epic",
        "61",
        "--tea-config",
        "{project-root}/_bmad/tea/config.yaml",
        "--impl-artifacts",
        "{project-root}/_bmad-output/implementation-artifacts",
    ]


@pytest.mark.parametrize(("state", "hooks"), _NO_START, ids=[f"{state}-{hooks}" for state, hooks in _NO_START])
def test_no_recorded_start_path_ends_in_a_launch(state, hooks, launch_repository, tmp_path):
    """Where no segment record that reads holds a start path, rearm.py probes the start path the armed guard command
    names: it refuses hooks sound there, and re-arms hooks that cannot start without writing a pin; either way it
    names preflight's segment launch as the next step, and that launch, started as the guard lets it through, runs."""
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    start, common = _pin(fixture, env=env)
    first = _current_record(fixture).parent.name
    env, found = _with_found(fixture, tmp_path, env)
    _leave_no_start_path(fixture, state)
    if hooks == "start-path-gone":
        os.unlink(start)
    old_pins = _pins(fixture)

    done = _rearm(fixture, env=env, answer=_TYPED)

    assert "Traceback" not in done.stderr, done.stderr
    if hooks == "sound":
        assert done.returncode == 1 and not done.stdout, (done.returncode, done.stderr)
        said = _words(done.stderr)
        assert f"the hooks are sound" in said and f"on the start path the guard command names {start}," in said, said
        assert "The next step is preflight's segment launch" in said, said
        armed = start
    else:
        assert done.returncode == 0, done.stderr
        closing = _words(_closing(done.stderr))
        # The plan-row record of the segment pin copy 1 names is as pinned, and the closing says so by naming none.
        assert "wrote no new pin" in closing and "`plan-row-record`" not in closing, closing
        assert "The next step is preflight's segment launch" in closing, closing
        armed = str(found)
    assert _pins(fixture) == old_pins, "rearm.py wrote a pin or a pin-history entry"
    guard = _ucg_commands(_read(_settings_file(fixture)), "PreToolUse", _GUARD)
    assert guard == [_kernel_form(armed, _GUARD, common)], guard

    argv = _preflight_the_guard_lets_through(fixture)
    allowed = _hook(guard[0], _bash_call(shlex.join(argv), fixture), fixture, env)
    assert allowed.returncode == 0 and '"deny"' not in allowed.stdout, (allowed.returncode, allowed.stdout, allowed.stderr)
    launched = subprocess.run(argv, cwd=fixture.repo, env=env, capture_output=True, text=True, timeout=_TIMEOUT)

    assert launched.returncode == 0, launched.stderr
    printed = json.loads(launched.stdout)["launch"]
    assert printed["segment"] != first, printed["segment"]
    # The launch completed: the guard it armed lets a kernel call through on the start path its record holds.
    guard = _ucg_commands(_read(_settings_file(fixture)), "PreToolUse", _GUARD)
    ran = _hook(guard[0], _bash_call(_kernel_call(printed["interpreter"]["start_path"]), fixture), fixture, env)
    assert ran.returncode == 0 and '"deny"' not in ran.stdout, (ran.returncode, ran.stdout, ran.stderr)


# ---------------------------------------------------------------------------
# A NUL character in a hook command, and the file the refusal on a repository no launch pinned names
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("where", ["a-folder-on-the-way-up", "the-armed-folder"])
def test_nul_in_a_hook_command_refused_in_one_line(where, launch_repository):
    """A hook command of UCG's holding a NUL character: in a local settings file on the way up it is read as naming
    no common dir, and the folder is passed over; in the armed folder's own file it is refused, naming that file.
    Either way rearm.py ends on one line of refusal and writes nothing."""
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    _start, common = _pin(fixture, env=env)
    command = "'/sample-tools\x00x/python3' -I -S -B /sample-skill/scripts/hooks/guard_pretooluse.py"
    if where == "a-folder-on-the-way-up":
        typed_in = fixture.repo / "sample-docs" / "sample-sub"
        _write(typed_in / _SETTINGS, {"hooks": {"PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": command}]}]}})
    else:
        typed_in = fixture.repo
        settings = _read(_settings_file(fixture))
        settings["hooks"]["PreToolUse"].append({"matcher": "Bash", "hooks": [{"type": "command", "command": f"{command} {shlex.quote(common)}"}]})
        _write(_settings_file(fixture), settings)
    before = _snapshot(fixture)

    done = _rearm(fixture, env=env, cwd=typed_in, answer=_TYPED)

    assert done.returncode == 1 and not done.stdout and "Traceback" not in done.stderr, (done.returncode, done.stderr)
    lines = done.stderr.strip().splitlines()
    assert len(lines) == 1 and lines[0].startswith("UltraCode-Goal: rearm.py refuses: "), lines
    if where == "a-folder-on-the-way-up":
        assert "the hooks are sound" in lines[0], lines[0]
    else:
        assert f"a PreToolUse hook item in {_settings_file(fixture)} names {_GUARD} in a command that holds a NUL character" in lines[0], lines[0]
    assert _snapshot(fixture) == before


@pytest.mark.parametrize("typed_in", ["the-project-root", "a-folder-below-it", "the-top-of-its-checkout"])
def test_no_witness_names_the_file_holding_the_hooks(typed_in, launch_repository):
    """On a repository no launch pinned, with the hooks an 8.x release armed in the local settings file of a project
    root below the top of its checkout, the refusal names that file where it was typed in that project root or below
    it, and names no file that holds none where it was typed above it."""
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    project = fixture.repo / "sample-project"
    _write(project / _SETTINGS, _armed_by_eight_x())
    where = {"the-project-root": project, "a-folder-below-it": project / "sample-docs", "the-top-of-its-checkout": fixture.repo}[typed_in]
    where.mkdir(parents=True, exist_ok=True)

    done = _rearm(fixture, env=env, cwd=where)

    assert done.returncode == 1 and not done.stdout and "Traceback" not in done.stderr, (done.returncode, done.stderr)
    said = _words(done.stderr)
    assert "no 9.0.0 launch has pinned this repository" in said, said
    assert os.path.realpath(fixture.repo / _SETTINGS) not in said, said
    if typed_in == "the-top-of-its-checkout":
        assert f"none from {os.path.realpath(fixture.repo)} up to the top of its checkout" in said, said
    else:
        assert f"remove them by hand from {os.path.realpath(project / _SETTINGS)}, outside the session" in said, said


# Each broken pin pair, and what the refusal says differs.
_BROKEN_PAIRS = {
    "pin-copy-2-edited": "the two pin copies differ",
    "pin-copy-1-that-is-no-json": "the two pin copies differ",
    "pin-copy-1-holding-no-manifest": "the two pin copies differ",
    "pin-history-copies-disagreeing": "the two pin-history copies",
}


@pytest.mark.parametrize("case", list(_BROKEN_PAIRS))
def test_refusal_on_a_broken_pin_pair(case, launch_repository, tmp_path):
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    start, _common = _pin(fixture, env=env)
    env, _found = _with_found(fixture, tmp_path, env)
    os.unlink(start)
    root = _state_root(fixture)
    if case == "pin-copy-2-edited":
        pin = _read(root / "pin" / "pin.json")
        pin["written_at"] = "2026-01-01T00:00:09Z"
        _write(root / "pin" / "pin.json", pin)
    elif case == "pin-copy-1-that-is-no-json":
        _pin_file(fixture).write_text("{a damaged sample pin\n", encoding="utf-8")
    elif case == "pin-copy-1-holding-no-manifest":
        pin = _read(_pin_file(fixture))
        del pin["manifest"]
        _write(_pin_file(fixture), pin)
    else:
        # A line in the state root's history copy alone, which no segment record carries.
        _append_line(root / "pin" / "history.jsonl", {"schema": 1, "class": "ruling", "reason": "pin-break", "written_at": "2026-01-01T00:00:09Z"})
    before = _snapshot(fixture)

    done = _rearm(fixture, env=env, answer=_TYPED)

    assert _snapshot(fixture) == before, "rearm.py wrote on a broken pin pair"
    said = _words(done.stderr)
    assert done.returncode == 1 and not done.stdout and "Traceback" not in done.stderr, (done.returncode, done.stdout, done.stderr)
    assert said.startswith("UltraCode-Goal: rearm.py refuses: the pin library reads this repository's pin as broken"), said
    assert _BROKEN_PAIRS[case] in said, said
    assert "The way out: a broken-state ruling in the step log, which the next segment launch consumes" in said, said
    assert "the operator appends, in a terminal outside the session" in said, said
    assert _PROMPT not in said, said


def _two_copies(fixture) -> tuple[Path, Path]:
    """The two copies of the skill an install lays out in the checkout: the `.claude/skills/` copy and the `_bmad/ucg/`
    one, each a skill root."""
    first, second = fixture.repo / ".claude" / "skills" / "ultracode-goal", fixture.repo / "_bmad" / "ucg" / "ultracode-goal"
    _copy_of_scripts(first)
    _copy_of_scripts(second)
    return first, second


def _copy_problems(done: subprocess.CompletedProcess, root: Path, where: str) -> list[str]:
    """What a refusal that sends the operator to the skill copy at `root`, which `where` names, does other than that."""
    said = _words(done.stderr)
    problems = []
    if done.returncode != 1 or done.stdout or "Traceback" in done.stderr:
        problems.append(f"no refusal: exit {done.returncode}: {said[-600:]!r}")
    if f"{where} the skill copy at {root}, not this one" not in said:
        problems.append(f"the refusal names neither {where!r} nor the copy at {root}: {said[-600:]!r}")
    if f"The way out: type `uv run --no-config {shlex.quote(str(root))}/scripts/rearm.py` in a terminal outside the session." not in said:
        problems.append(f"the refusal names no command of the copy at {root}: {said[-600:]!r}")
    return problems


def test_both_copies_choose_the_same_root(launch_repository, tmp_path):
    """Armed from the `.claude/skills/` copy, which then goes away: the `_bmad/ucg/` copy re-arms on itself, with no
    pin. Once the first copy is back, both choose the root the armed hooks name: the first copy's rearm.py sends the
    operator to the second, whose rearm.py re-arms; neither sends the operator back."""
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    first, second = _two_copies(fixture)
    start, common = _pin(fixture, script=first / "scripts" / "preflight_check.py", env=dict(env, PYTHONDONTWRITEBYTECODE="1"))
    shutil.rmtree(first)
    done = _rearm(fixture, script=second / "scripts" / "rearm.py", env=env, answer=_TYPED)
    assert done.returncode == 0, done.stderr
    assert _ucg_commands(_read(_settings_file(fixture)), "PreToolUse", _GUARD) == [_kernel_form(start, _GUARD, common, second / "scripts")]
    _copy_of_scripts(first)
    env, found = _with_found(fixture, tmp_path, env)
    os.unlink(start)

    refused = _rearm(fixture, script=first / "scripts" / "rearm.py", env=env, answer=_TYPED)
    rearmed = _rearm(fixture, script=second / "scripts" / "rearm.py", env=env, answer=_TYPED)

    assert _copy_problems(refused, second, f"UCG's hook commands armed in {_settings_file(fixture)} name") == []
    assert rearmed.returncode == 0 and "Traceback" not in rearmed.stderr, rearmed.stderr
    assert _ucg_commands(_read(_settings_file(fixture)), "PreToolUse", _GUARD) == [_kernel_form(str(found), _GUARD, common, second / "scripts")]


def test_record_names_the_copy_where_the_hooks_name_none(launch_repository, tmp_path):
    """Armed from the `.claude/skills/` copy, UCG's hook entries then removed by hand and another key of the local
    settings file changed: no copy is named by the hooks, and none by a whole-file hash either. The `_bmad/ucg/`
    copy's rearm.py reads the copy from the segment record and refuses, naming the first copy's command."""
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    first, second = _two_copies(fixture)
    _pin(fixture, script=first / "scripts" / "preflight_check.py", env=dict(env, PYTHONDONTWRITEBYTECODE="1"))
    settings = _read(_settings_file(fixture))
    settings["hooks"] = {event: [group for group in groups if not any(_GUARD in str(item.get("command")) or _STOP_HOOK in str(item.get("command")) for item in group["hooks"])] for event, groups in settings["hooks"].items()}
    settings["enabledMcpjsonServers"] = ["sample-server"]
    _write(_settings_file(fixture), settings)
    before = _snapshot(fixture)

    done = _rearm(fixture, script=second / "scripts" / "rearm.py", env=env, answer=_TYPED)

    segment = max(name for name in os.listdir(_state_root(fixture) / "segments") if _SEGMENT_FOLDER.fullmatch(name))
    assert _copy_problems(done, first, f"the record of the segment {segment}, which the last arming wrote, names") == []
    assert _snapshot(fixture) == before, "rearm.py wrote from the other copy"


@pytest.mark.parametrize("case", ["two-installed-copies-with-sound-hooks", "the-copy-that-armed-them-gone"])
def test_other_skill_copy(case, launch_repository, tmp_path):
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    if case == "two-installed-copies-with-sound-hooks":
        armed_from, other = _two_copies(fixture)
    else:
        # Both copies outside the checkout, so taking the first away changes no input of the pin but the hook commands.
        armed_from, other = tmp_path / "sample-first-skill-copy", tmp_path / "sample-second-skill-copy"
        _copy_of_scripts(armed_from)
        _copy_of_scripts(other)
    start, common = _pin(fixture, script=armed_from / "scripts" / "preflight_check.py", env=dict(env, PYTHONDONTWRITEBYTECODE="1"))
    assert _ucg_commands(_read(_settings_file(fixture)), "PreToolUse", _GUARD) == [_kernel_form(start, _GUARD, common, armed_from / "scripts")]
    if case == "the-copy-that-armed-them-gone":
        shutil.rmtree(armed_from)
    old_pins = _pins(fixture)
    before = _snapshot(fixture)

    done = _rearm(fixture, script=other / "scripts" / "rearm.py", env=env, answer=_TYPED)

    said = _words(done.stderr)
    if case == "two-installed-copies-with-sound-hooks":
        assert _snapshot(fixture) == before, "rearm.py wrote from the other copy"
        assert done.returncode == 1 and not done.stdout and "Traceback" not in done.stderr, (done.returncode, done.stdout, done.stderr)
        assert f"name the skill copy at {armed_from}, not this one at {other}" in said, said
        assert f"The way out: type `uv run --no-config {shlex.quote(str(armed_from))}/scripts/rearm.py` in a terminal outside the session." in said, said
        assert _PROMPT not in said, said
        return
    # Re-armed on this copy's hook scripts, on the recorded start path, and no pin written: the pinned hook commands
    # name the copy that is gone.
    assert done.returncode == 0 and "Traceback" not in done.stderr, done.stderr
    settings = _read(_settings_file(fixture))
    assert _ucg_commands(settings, "PreToolUse", _GUARD) == [_kernel_form(start, _GUARD, common, other / "scripts")]
    assert _ucg_commands(settings, "Stop", _STOP_HOOK) == [_kernel_form(start, _STOP_HOOK, common, other / "scripts")]
    assert _pins(fixture) == old_pins, "rearm.py wrote a pin or a pin-history entry"
    named = f"the pinned hook commands name the skill copy at {armed_from}, not this one at {other}, and no pin is written over a changed skill copy"
    assert f"no new pin, since {named}." in said and f"wrote no new pin, since {named}.{_NEXT_START}{_WAYS_OUT}" in said, said
    assert "other than in UCG's hook commands" not in said, said


_CHECKOUTS = [
    "a-worktree-nested-in-the-armed-checkout",
    "the-main-checkout-where-a-launch-armed-a-linked-worktree",
    "another-linked-worktree-where-a-launch-armed-one",
    "a-linked-worktree-a-launch-armed",
    "seeded-another-linked-worktree-taken-for-the-armed-one",
]
# Whether a folder is one the records name as armed, and a script that takes any for one once there is one.
_NAMED_AS_ARMED = ("if str(candidate) in armed or ", "if armed or ")


@pytest.mark.parametrize("case", _CHECKOUTS)
def test_checkout_the_records_name(case, launch_repository, tmp_path):
    fixture, scripts = launch_repository, _SCRIPTS
    env = _without_run_values(fixture.env)
    if case == "a-worktree-nested-in-the-armed-checkout":
        # The gate's worktree, inside the checkout a launch armed.
        start, common = _pin(fixture, env=env)
        worktree = fixture.repo / "_bmad-output" / "implementation-artifacts" / ".gate-worktree-61-1"
        _git_helper().git(fixture.repo, "worktree", "add", "-q", "--detach", str(worktree), "HEAD")
        typed_in, armed = worktree, fixture.repo
    else:
        worktree = tmp_path / "sample-linked-worktree"
        _git_helper().git(fixture.repo, "worktree", "add", "-q", "--detach", str(worktree), "HEAD")
        if case.startswith("seeded"):
            scripts = _copy_of_scripts(tmp_path / "sample-seeded")
            source = (scripts / "rearm.py").read_text(encoding="utf-8")
            assert source.count(_NAMED_AS_ARMED[0]) == 1
            (scripts / "rearm.py").write_text(source.replace(*_NAMED_AS_ARMED), encoding="utf-8")
        done = fixture.run(script=scripts / "preflight_check.py", env=env, project_root=worktree)
        assert done.returncode == 0, done.stderr
        start, common = json.loads(done.stdout)["launch"]["interpreter"]["start_path"], os.path.realpath(fixture.repo / ".git")
        typed_in = fixture.repo if case.startswith("the-main-checkout") else worktree
        if "another-linked-worktree" in case:
            typed_in = tmp_path / "sample-unarmed-worktree"
            _git_helper().git(fixture.repo, "worktree", "add", "-q", "--detach", str(typed_in), "HEAD")
        armed = worktree
    env, found = _with_found(fixture, tmp_path, env)
    os.unlink(start)
    before = _snapshot(fixture)
    worktree_settings = worktree / _SETTINGS
    worktree_before = worktree_settings.read_bytes() if worktree_settings.exists() else None

    done = _rearm(fixture, script=scripts / "rearm.py", env=env, cwd=typed_in, answer=_TYPED)

    said = _words(done.stderr)
    if case.startswith("seeded"):
        assert _rearmed_problems(done, typed_in / _SETTINGS, str(found), common, scripts) == []
        return
    if case == "a-linked-worktree-a-launch-armed":
        # It re-arms the worktree's own local settings file, and writes none in the main checkout.
        assert done.returncode == 0 and "Traceback" not in done.stderr, done.stderr
        assert _ucg_commands(_read(worktree_settings), "PreToolUse", _GUARD) == [_kernel_form(str(found), _GUARD, common)]
        assert not (fixture.repo / _SETTINGS).exists(), "rearm.py wrote a local settings file in the main checkout"
        return
    if case == "a-worktree-nested-in-the-armed-checkout":
        # Claude Code runs the main checkout's hooks there: that file is re-armed, and the worktree gets none.
        assert _rearmed_problems(done, _settings_file(fixture), str(found), common) == []
        assert not worktree_settings.exists(), "rearm.py wrote a local settings file in the worktree"
        entry = _entries(_current_record(fixture))[-1]
        assert (entry["entry"], entry["armed_checkout"], entry["armed_place"]) == ("rearm", os.path.realpath(armed), ".")
        return
    assert done.returncode == 1 and not done.stdout and "Traceback" not in done.stderr, (done.returncode, done.stdout, done.stderr)
    assert _snapshot(fixture) == before and (worktree_settings.read_bytes() if worktree_settings.exists() else None) == worktree_before
    assert typed_in == worktree or not (typed_in / _SETTINGS).exists()
    assert f"it was typed in {os.path.realpath(typed_in)}, and no folder from there up to the top of its checkout" in said, said
    assert f"UCG's hooks run in {os.path.realpath(armed)}, the checkout a segment launch armed" in said, said


# A step-log entry a refusal names as its way out: the line, and the step log it goes to, as the operator reads them.
_NAMED_LINE = re.compile(r"the line (\{.*?\}) to the step log, (\S+) \(its folder made where it is absent\)")


def _append_the_named_line(text: str) -> dict:
    """Append the step-log line `text` names, as given, to the file it names, as the operator does in a terminal outside
    the session; the entry."""
    found = _NAMED_LINE.search(" ".join(text.split()))
    assert found is not None, f"no step-log line named in: {text}"
    log = Path(found.group(2))
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "a", encoding="utf-8") as handle:
        handle.write(found.group(1) + "\n")
    return json.loads(found.group(1))


def _boundary(fixture) -> None:
    """A boundary declaration in the step log, naming the current segment, so the next launch opens a new one."""
    segment = _current_record(fixture).parent.name
    _append_line(_step_log(fixture), {"schema": 1, "entry": "boundary-declaration", "written_at": "2026-01-01T00:00:01Z", "segment": segment})


def _rearmed_problems(done: subprocess.CompletedProcess, settings_file: Path, start: str, common: str, scripts: Path = _SCRIPTS) -> list[str]:
    """What a re-arm that should have rewritten `settings_file` on `start`, naming the hook scripts of `scripts`, did
    otherwise."""
    if done.returncode != 0 or "Traceback" in done.stderr:
        return [f"exit {done.returncode}: {_words(done.stderr)[-800:]!r}"]
    settings = _read(settings_file)
    problems = []
    if _ucg_commands(settings, "PreToolUse", _GUARD) != [_kernel_form(start, _GUARD, common, scripts)]:
        problems.append(f"guard commands in {settings_file}: {_ucg_commands(settings, 'PreToolUse', _GUARD)}")
    if _ucg_commands(settings, "Stop", _STOP_HOOK) != [_kernel_form(start, _STOP_HOOK, common, scripts)]:
        problems.append(f"Stop hook commands in {settings_file}: {_ucg_commands(settings, 'Stop', _STOP_HOOK)}")
    return problems


def _later_launch_in_a_worktree(fixture, tmp_path: Path, env: dict) -> tuple[str, str, Path]:
    """A launch in the main checkout, then a later one, after a boundary declaration, in a linked worktree whose own local
    settings file is a copy of the main checkout's, so that it arms both: the start path, the common dir and the
    worktree."""
    start, common = _pin(fixture, env=env)
    worktree = tmp_path / "sample-linked-worktree"
    _git_helper().git(fixture.repo, "worktree", "add", "-q", "--detach", str(worktree), "HEAD")
    (worktree / _SETTINGS).write_bytes(_settings_file(fixture).read_bytes())
    _boundary(fixture)
    done = fixture.run(env=env, project_root=worktree)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["launch"]["reason"] == "boundary-re-pin"
    assert _entries(_current_record(fixture))[0]["armed_checkout"] == os.path.realpath(worktree)
    return start, common, worktree


@pytest.mark.parametrize("case", ["worktree-kept", "worktree-removed"])
def test_main_checkout_after_a_later_launch_in_a_worktree(case, launch_repository, tmp_path):
    """The main checkout a first launch armed, then a later launch armed a linked worktree's own file too: typed in the
    main checkout, it re-arms the main checkout's local settings file, whose path an arming entry of an earlier segment's
    record names, and leaves the worktree's hooks as they are; the same with the worktree removed. Typed in another linked
    worktree no launch armed, where no file holds UCG's hooks any more, it refuses, naming the main checkout and never the
    worktree that is gone."""
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    start, common, worktree = _later_launch_in_a_worktree(fixture, tmp_path, env)
    worktree_settings = worktree / _SETTINGS
    worktree_before = worktree_settings.read_bytes()
    if case == "worktree-removed":
        _git_helper().git(fixture.repo, "worktree", "remove", "--force", str(worktree))
        assert not worktree.exists()
    env, found = _with_found(fixture, tmp_path, env)
    os.unlink(start)

    done = _rearm(fixture, env=env, cwd=fixture.repo, answer=_TYPED)

    assert _rearmed_problems(done, _settings_file(fixture), str(found), common) == []
    entry = _entries(_current_record(fixture))[-1]
    assert (entry["entry"], entry["armed_checkout"], entry["armed_place"]) == ("rearm", os.path.realpath(fixture.repo), ".")
    if case == "worktree-kept":
        assert worktree_settings.read_bytes() == worktree_before, "rearm.py wrote the worktree's local settings file"
        return
    assert not worktree.exists(), "rearm.py made the removed worktree again"
    other = tmp_path / "sample-unarmed-worktree"
    _git_helper().git(fixture.repo, "worktree", "add", "-q", "--detach", str(other), "HEAD")
    _write(_settings_file(fixture), {key: value for key, value in _read(_settings_file(fixture)).items() if key != "hooks"})
    refused = _rearm(fixture, env=env, cwd=other, answer=_TYPED)
    said = _words(refused.stderr)
    assert refused.returncode == 1 and "Traceback" not in refused.stderr, refused.stderr
    assert f"A segment launch armed UCG's hooks in {os.path.realpath(fixture.repo)}, as the segment records name it" in said, said
    assert str(worktree) not in said and os.path.realpath(worktree) not in said, said
    assert not (other / _SETTINGS).exists()


@pytest.mark.parametrize("case", ["only-a-removed-worktree-was-armed", "the-main-checkout-moved"])
def test_no_armed_checkout_left(case, launch_repository, tmp_path):
    """Where no checkout the segment records name as armed still exists, `rearm.py` refuses, writes nothing and names
    the way out that works: with only a removed linked worktree armed and no launch due, a boundary declaration's
    line, which the operator appends outside the session, then preflight from the project root; with the main checkout
    moved, and its skill copy not, the pin pair reads broken and it names the broken-state ruling of `/ucg-resolve`, with
    no line, since the guard armed there can write that step's slot. The line, appended as given, and such an entry each
    let the next preflight launch and arm UCG's hooks in the checkout it was typed in."""
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    if case == "only-a-removed-worktree-was-armed":
        worktree = tmp_path / "sample-linked-worktree"
        _git_helper().git(fixture.repo, "worktree", "add", "-q", "--detach", str(worktree), "HEAD")
        done = fixture.run(env=env, project_root=worktree)
        assert done.returncode == 0, done.stderr
        _git_helper().git(fixture.repo, "worktree", "remove", "--force", str(worktree))
        typed_in, kind = fixture.repo, "boundary-declaration"
        # No launch is due: preflight alone arms nothing.
        assert "launch" not in json.loads(fixture.run(env=env).stdout)
    else:
        _pin(fixture, env=env)
        typed_in = tmp_path / "sample-moved-checkout"
        fixture.repo.rename(typed_in)

    done = _rearm(fixture, env=env, cwd=typed_in, answer=_TYPED)

    said = _words(done.stderr)
    assert done.returncode == 1 and not done.stdout and "Traceback" not in done.stderr, (done.returncode, done.stdout, done.stderr)
    assert "No checkout the segment records name as armed still exists" in said, said
    if case == "the-main-checkout-moved":
        assert "the broken-state ruling in `/ucg-resolve` writes that entry" in said and "the operator appends" not in said, said
        root = hashlib.sha256(os.path.realpath(typed_in / ".git").encode("utf-8")).hexdigest()[:16]
        log = fixture.state_base / "repos" / root / "resolve" / "step-log.jsonl"
        _append_line(log, {"schema": 1, "entry": "broken-state-ruling", "written_at": "2026-01-01T00:00:01Z", "entries": ["sample-entry"]})
        argv = _preflight_the_guard_lets_through(types.SimpleNamespace(repo=typed_in))
        launched = subprocess.run(argv, cwd=typed_in, env=env, capture_output=True, text=True, timeout=180)
    else:
        assert "the operator appends, in a terminal outside the session" in said, said
        assert not (typed_in / _SETTINGS).exists()
        entry = _append_the_named_line(said)
        assert entry["entry"] == kind, entry
        # In the kernel start form, since a segment record still names a start path.
        launched = fixture.run(env=env, project_root=typed_in, cwd=typed_in, kernel_form=True)

    assert launched.returncode == 0, launched.stderr
    printed = json.loads(launched.stdout)["launch"]
    assert printed["reason"] == "boundary-re-pin", printed
    common = os.path.realpath(typed_in / ".git")
    assert _ucg_commands(_read(typed_in / _SETTINGS), "PreToolUse", _GUARD) == [_kernel_form(printed["interpreter"]["start_path"], _GUARD, common)]


def _project_below_the_top(fixture) -> Path:
    """A project root one folder below the top of the fixture's checkout, holding what the launch reads."""
    project = fixture.repo / "sample-project"
    for name in (".claude/skills", "_bmad"):
        shutil.copytree(fixture.repo / name, project / name)
    (project / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    _git_helper().commit(fixture.repo, "Sample project below the top")
    return project


@pytest.mark.parametrize("typed_in", ["the-project-root", "a-folder-below-it", "the-checkout-top"])
def test_project_root_below_the_checkout_top(typed_in, launch_repository, tmp_path):
    """A launch on a project root below the top of its checkout armed that root's local settings file. Typed in the
    project root or a folder below it, `rearm.py` re-arms that file; typed at the checkout's top, where no local
    settings file holds UCG's hooks, it refuses, naming the project root, and writes nothing."""
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    project = _project_below_the_top(fixture)
    done = fixture.run(env=env, project_root=project)
    assert done.returncode == 0, done.stderr
    start, common = json.loads(done.stdout)["launch"]["interpreter"]["start_path"], os.path.realpath(fixture.repo / ".git")
    env, found = _with_found(fixture, tmp_path, env)
    os.unlink(start)
    below = project / "_bmad" / "tea"
    where = {"the-project-root": project, "a-folder-below-it": below, "the-checkout-top": fixture.repo}[typed_in]
    before = _snapshot(fixture)

    done = _rearm(fixture, env=env, cwd=where, answer=_TYPED)

    if typed_in != "the-checkout-top":
        assert _rearmed_problems(done, project / _SETTINGS, str(found), common) == []
        assert not (fixture.repo / _SETTINGS).exists() and not (below / _SETTINGS).exists()
        return
    said = _words(done.stderr)
    assert done.returncode == 1 and not done.stdout and "Traceback" not in done.stderr, (done.returncode, done.stderr)
    assert f"UCG's hooks run in {os.path.realpath(project)}, the checkout" in said, said
    assert _snapshot(fixture) == before


def test_copy_with_hook_scripts_and_no_rearm(launch_repository, tmp_path):
    """UCG's hook commands name a skill copy that holds its hook scripts and no `rearm.py`: typed from another copy,
    `rearm.py` re-arms on the copy the hooks name, so they still name it, as the segment-record entry records."""
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    start, common = _pin(fixture, env=env)
    copy = tmp_path / "sample-hooks-only-copy"
    shutil.copytree(_SCRIPTS / "hooks", copy / "scripts" / "hooks", ignore=shutil.ignore_patterns("__pycache__"))
    settings = _read(_settings_file(fixture))
    for groups in settings["hooks"].values():
        for group in groups:
            for item in group["hooks"]:
                item["command"] = item["command"].replace(f"{_SCRIPTS}/hooks/", f"{copy}/scripts/hooks/")
    _write(_settings_file(fixture), settings)
    assert _ucg_commands(settings, "PreToolUse", _GUARD) == [_kernel_form(start, _GUARD, common, copy / "scripts")]
    env, found = _with_found(fixture, tmp_path, env)
    os.unlink(start)

    done = _rearm(fixture, env=env, answer=_TYPED)

    assert _rearmed_problems(done, _settings_file(fixture), str(found), common, copy / "scripts") == []
    assert _entries(_current_record(fixture))[-1]["skill_root"] == str(copy)


# The hook script the only skill copy lacks, what is wrong with it, and the folder below the project root `rearm.py` is
# typed in (None: the project root).
_NO_HOOK_SCRIPT = {
    "guard-missing": (_GUARD, "missing", None),
    "stop-hook-missing": (_STOP_HOOK, "missing", None),
    "guard-unreadable": (_GUARD, "unreadable", None),
    "stop-hook-unreadable": (_STOP_HOOK, "unreadable", None),
    "guard-missing-typed-below-the-project-root": (_GUARD, "missing", Path("_bmad") / "tea"),
}


@pytest.mark.parametrize("case", list(_NO_HOOK_SCRIPT))
def test_no_copy_holds_the_hook_scripts(case, launch_repository, tmp_path):
    """The only skill copy, the one the hooks and the record name and `rearm.py` is typed from, has lost a hook
    script, or holds one this account cannot read: `rearm.py` refuses before the word and before its probe, naming the
    file and what is wrong with it, and as the way out the skill installed again in the project root, the folder whose
    local settings file it works on, wherever below it it was typed, or the file's read permission given back; it
    writes nothing, the recorded start path kept; typed again, it refuses alike."""
    gone, fault, below = _NO_HOOK_SCRIPT[case]
    if fault == "unreadable" and os.geteuid() == 0:  # pragma: no cover - the account reads every file
        pytest.skip("the superuser reads a file whatever its mode")
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    copy = tmp_path / "sample-only-skill-copy"
    _copy_of_scripts(copy)
    start, common = _pin(fixture, script=copy / "scripts" / "preflight_check.py", env=dict(env, PYTHONDONTWRITEBYTECODE="1"))
    hook = copy / "scripts" / "hooks" / gone
    if fault == "missing":
        hook.unlink()
        found = f"no file stands at {hook}"
    else:
        hook.chmod(0)
        found = f"this account cannot read {hook}"
    before = _snapshot(fixture)
    try:
        for _ in range(2):
            done = _rearm(
                fixture, script=copy / "scripts" / "rearm.py", env=env, cwd=None if below is None else fixture.repo / below, answer=_TYPED
            )
            said = _words(done.stderr)
            assert done.returncode == 1 and not done.stdout and "Traceback" not in done.stderr, (done.returncode, done.stdout, said)
            assert said.startswith(f"UltraCode-Goal: rearm.py refuses: {found}:"), said
            assert f"this skill copy at {copy} lacks UCG's hook scripts" in said, said
            assert (
                "install the skill again (`npx bmad-module-ultracode-goal update`, typed in a terminal outside the "
                f"session, in the project root {os.path.realpath(fixture.repo)})"
            ) in said, said
            assert ("give it back the read permission it had" in said) == (fault == "unreadable"), said
            assert f"`uv run --no-config {shlex.quote(str(copy))}/scripts/rearm.py`" in said, said
            assert _PROMPT not in said and "does not start and pass its own check" not in said, said
            assert _snapshot(fixture) == before, "rearm.py wrote where no copy holds the hook scripts"
    finally:
        if fault == "unreadable":
            hook.chmod(0o644)
    assert _recorded_start_path(fixture) == start
    assert _ucg_commands(_read(_settings_file(fixture)), "PreToolUse", _GUARD) == [_kernel_form(start, _GUARD, common, copy / "scripts")]


def test_a_hooks_folder_this_account_cannot_search(launch_repository, tmp_path):
    """The hooks folder of the only skill copy is one this account cannot search, so whether a hook script stands in it
    cannot be told: `rearm.py` names the folder and no missing file, and as the way out, before the skill installed
    again, which could not write there, the folder's permissions given back; it writes nothing. With the permissions
    given back, typed again as it says, it re-arms."""
    if os.geteuid() == 0:  # pragma: no cover - the account searches every folder
        pytest.skip("the superuser searches a folder whatever its mode")
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    copy = tmp_path / "sample-only-skill-copy"
    _copy_of_scripts(copy)
    start, common = _pin(fixture, script=copy / "scripts" / "preflight_check.py", env=dict(env, PYTHONDONTWRITEBYTECODE="1"))
    env, found = _with_found(fixture, tmp_path, env)
    os.unlink(start)
    hooks = copy / "scripts" / "hooks"
    mode = stat.S_IMODE(os.stat(hooks).st_mode)
    before = _snapshot(fixture)
    hooks.chmod(0o600)
    try:
        done = _rearm(fixture, script=copy / "scripts" / "rearm.py", env=env, answer=_TYPED)
    finally:
        hooks.chmod(mode)

    said = _words(done.stderr)
    assert done.returncode == 1 and not done.stdout and "Traceback" not in done.stderr, (done.returncode, done.stdout, said)
    assert said.startswith(
        f"UltraCode-Goal: rearm.py refuses: this account cannot search {hooks}, so it cannot tell whether "
        f"{hooks / _GUARD} and {hooks / _STOP_HOOK} are there:"
    ), said
    assert "no file stands at" not in said and "lacks UCG's hook scripts" not in said, said
    given_back = said.index(f"give {hooks} back the permissions it had")
    assert given_back < said.index("install the skill again (`npx bmad-module-ultracode-goal update`"), said
    assert _PROMPT not in said and _snapshot(fixture) == before, said

    done = _rearm(fixture, script=copy / "scripts" / "rearm.py", env=env, answer=_TYPED)
    assert _rearmed_problems(done, _settings_file(fixture), str(found), common, copy / "scripts") == []


# Loads rearm.py with the probe's timeout lowered, then runs it as typed.
_LOWERED_TIMEOUT = (
    "import importlib.util, sys\n"
    "path, seconds = sys.argv[1], int(sys.argv[2])\n"
    "spec = importlib.util.spec_from_file_location('sample_rearm', path)\n"
    "module = importlib.util.module_from_spec(spec)\n"
    "spec.loader.exec_module(module)\n"
    "module._TIMEOUT = seconds\n"
    "sys.exit(module.main([]))\n"
)
_PROBE_SECONDS = 2


def test_probe_that_never_ends(launch_repository, tmp_path):
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    start, common = _pin(fixture, env=env)
    env, found = _with_found(fixture, tmp_path, env)
    # The recorded start path now a stand-in interpreter that sleeps far past the lowered timeout.
    os.unlink(start)
    _script(Path(start), f"exec {shlex.quote(shutil.which('sleep'))} 20\n")

    done = _in_a_terminal([sys.executable, "-c", _LOWERED_TIMEOUT, str(_REARM), str(_PROBE_SECONDS)], _TYPED, fixture.repo, env)

    assert done.returncode == 0 and "Traceback" not in done.stderr, done.stderr
    said = _words(done.stderr)
    assert f"started on a probe call, did not end within {_PROBE_SECONDS} s" in said, said
    rearmed = json.loads(done.stdout)["rearmed"]
    assert rearmed["found"]["probe_exit"] is None, rearmed["found"]
    assert rearmed["interpreter"]["start_path"] == str(found), rearmed["interpreter"]
    assert _ucg_commands(_read(_settings_file(fixture)), "PreToolUse", _GUARD) == [_kernel_form(str(found), _GUARD, common)]


def test_refusal_where_a_pinned_input_cannot_be_read(launch_repository, tmp_path):
    if os.geteuid() == 0:  # pragma: no cover - the account reads every file
        pytest.skip("the superuser reads a file whatever its mode")
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    start, _common = _pin(fixture, env=env)
    env, _found = _with_found(fixture, tmp_path, env)
    os.unlink(start)
    locked = fixture.repo / ".claude" / "skills" / "ucg-dev-story" / "SKILL.md"
    mode = stat.S_IMODE(os.stat(locked).st_mode)
    before = _snapshot(fixture)
    locked.chmod(0)
    try:
        done = _rearm(fixture, env=env, answer=_TYPED)
    finally:
        locked.chmod(mode)

    assert _snapshot(fixture) == before, "rearm.py wrote though an input the pin hashes cannot be read"
    assert done.returncode == 1 and not done.stdout and "Traceback" not in done.stderr, (done.returncode, done.stdout, done.stderr)
    said = _words(done.stderr)
    assert f"UltraCode-Goal: rearm.py refuses: {locked} cannot be read" in said and "make it readable again" in said, said


# ---------------------------------------------------------------------------
# The ways out of a gone start path, a stopped launch and an unreadable folder
# ---------------------------------------------------------------------------

_PREFLIGHT_ARGUMENTS = (
    "--epic",
    "61",
    "--tea-config",
    "{project-root}/_bmad/tea/config.yaml",
    "--impl-artifacts",
    "{project-root}/_bmad-output/implementation-artifacts",
)


def _operator_appends(said: str) -> None:
    """The step-log line a refusal names, appended to the step log it names, as the operator appends it."""
    match = re.search(r"the line (\{[^{}]*\}) to the step log, (\S+) \(its folder made where it is absent\)", said)
    assert match is not None, said
    _append_line(Path(match.group(2)), json.loads(match.group(1)))


def _preflight_in_the_root(fixture, interpreter: str, env: dict) -> subprocess.CompletedProcess:
    """Preflight started from the project root in the kernel start form on `interpreter`."""
    argv = [interpreter, *_FLAGS, str(_PREFLIGHT), "--project-root", str(fixture.repo), *_PREFLIGHT_ARGUMENTS]
    return subprocess.run(argv, cwd=fixture.repo, env=env, capture_output=True, text=True, timeout=_TIMEOUT)


def _launched_on(fixture, done: subprocess.CompletedProcess) -> str:
    """The start path a launch preflight completed recorded and armed UCG's guard on."""
    assert done.returncode == 0, done.stderr
    report = json.loads(done.stdout)
    assert "segment" in report["launch"], report["launch"]
    armed = shlex.split(_ucg_commands(_read(_settings_file(fixture)), "PreToolUse", _GUARD)[0])[0]
    assert armed == report["start_path"] and os.path.exists(armed), (armed, report["start_path"])
    return armed


def test_a_gone_start_path_and_a_broken_pin_end_in_a_launch(launch_repository, tmp_path):
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    start, _common = _pin(fixture, env=env)
    env, found = _with_found(fixture, tmp_path, env)
    os.unlink(start)
    copy_2 = _state_root(fixture) / "pin" / "pin.json"
    pin = _read(copy_2)
    pin["written_at"] = "2026-01-01T00:00:09Z"
    _write(copy_2, pin)
    done = _rearm(fixture, env=env, answer=_TYPED)
    said = _words(done.stderr)
    assert done.returncode == 1 and "broken-state-ruling" in said, said
    _operator_appends(said)
    assert _launched_on(fixture, _preflight_in_the_root(fixture, str(found), env)) != start


@pytest.mark.parametrize("hooks", ["sound-on-the-other-interpreter", "the-other-interpreter-gone-since"])
def test_a_relaunch_stopped_after_arming_needs_no_ruling(hooks, launch_repository, tmp_path):
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    _pin(fixture, env=env)
    _current_record(fixture).unlink()
    env, found = _with_found(fixture, tmp_path, env)
    segments = _state_root(fixture) / "segments"
    segments.chmod(0o555)
    try:
        stopped = fixture.run(env=env)
    finally:
        segments.chmod(0o755)
    assert stopped.returncode == 1, stopped.stderr
    assert shlex.split(_ucg_commands(_read(_settings_file(fixture)), "PreToolUse", _GUARD)[0])[0] == str(found)
    if hooks == "the-other-interpreter-gone-since":
        os.unlink(found)
        env, found = _with_found(fixture, tmp_path / "again", _without_run_values(fixture.env))
    done = _rearm(fixture, env=env, answer=_TYPED)
    said = _words(done.stderr)
    assert done.returncode == (1 if hooks.startswith("sound") else 0), said
    assert "pin-break ruling" not in said and "differ from the pinned ones" not in said, said
    assert "The next step is preflight's segment launch" in said, said
    launched = subprocess.run(_preflight_the_guard_lets_through(fixture), cwd=fixture.repo, env=env, capture_output=True, text=True, timeout=_TIMEOUT)
    _launched_on(fixture, launched)


# A failure seeded at the end of a copy of preflight_check.py: the write of pin copy 2 fails before it lands, so the
# launch stops with pin copy 1 written.
_STOPPED_BEFORE_PIN_COPY_2 = """

import errno as _sample_errno

_sample_replace = record_io.replace


def _sample_replace_or_fail(path, record):
    if Path(path).name == "pin.json" and Path(path).parent.name == "pin":
        raise OSError(_sample_errno.EACCES, "Permission denied (seeded)", str(path))
    _sample_replace(path, record)


record_io.replace = _sample_replace_or_fail
"""


def test_a_pair_a_stopped_launch_half_wrote_names_the_due_launch(launch_repository, tmp_path):
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    copy = _copy_of_scripts(tmp_path / "sample-seeded-skill")
    _edited(copy / "preflight_check.py", '\nif __name__ == "__main__":\n', _STOPPED_BEFORE_PIN_COPY_2 + '\nif __name__ == "__main__":\n')
    chosen_env, chosen = _with_found(fixture, tmp_path, env)
    stopped = fixture.run(script=copy / "preflight_check.py", env=chosen_env)
    assert stopped.returncode == 1 and "Permission denied (seeded)" in stopped.stderr, stopped.stderr
    assert _pin_file(fixture).exists() and not (_state_root(fixture) / "pin" / "pin.json").exists()
    os.unlink(chosen)
    before = _pins(fixture)

    done = _rearm(fixture, script=copy / "rearm.py", env=env, answer=_TYPED)
    said = _words(done.stderr)
    assert done.returncode == 1, said
    assert "broken-state-ruling" not in said and "which is due, completes the pin" in said, said
    assert _pins(fixture) == before
    _launched_on(fixture, _preflight_in_the_root(fixture, str(fixture.python / fixture.minor), env))


@pytest.mark.parametrize("typed_in", ["a-worktree-nested-in-the-armed-checkout", "the-armed-checkout"])
def test_an_unreadable_segments_folder_refuses_in_one_line(typed_in, launch_repository, tmp_path):
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    _pin(fixture, env=env)
    where = fixture.repo
    if typed_in.startswith("a-worktree"):
        where = fixture.repo / "sample-gate"
        _git_helper().git(fixture.repo, "worktree", "add", "-q", "--detach", str(where), "HEAD")
    segments = _state_root(fixture) / "segments"
    segments.chmod(0)
    try:
        done = _rearm(fixture, env=env, cwd=where, answer=_TYPED)
    finally:
        segments.chmod(0o755)
    lines = done.stderr.strip().splitlines()
    assert done.returncode == 1 and "Traceback" not in done.stderr, done.stderr
    assert len(lines) == 1 and lines[0].startswith("UltraCode-Goal: rearm.py refuses: "), done.stderr
    assert str(segments) in lines[0], lines[0]


def _waiting_for_the_word(fixture, env: dict, script: Path = _REARM, cwd: Path | None = None) -> tuple[subprocess.Popen, int]:
    """`rearm.py`, or the copy of it at `script`, started from the top of the checkout, or from `cwd`, with a pseudo-terminal
    as its stdin, once it has shown what it will write and waits for the word; the process and the terminal's other end."""
    master, slave = os.openpty()
    argv, where = [sys.executable, str(script)], fixture.repo if cwd is None else cwd
    try:
        process = subprocess.Popen(argv, cwd=where, env=env, stdin=slave, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    finally:
        os.close(slave)
    shown = b""
    deadline = time.monotonic() + _TIMEOUT
    while _PROMPT not in _words(shown.decode(errors="replace")):
        ready, _, _ = select.select([process.stderr], [], [], max(0.0, deadline - time.monotonic()))
        chunk = os.read(process.stderr.fileno(), 65536) if ready else b""
        if not chunk:
            process.kill()
            os.close(master)
            raise AssertionError(f"rearm.py never waited for the word: {shown.decode(errors='replace')}")
        shown += chunk
    return process, master


@pytest.mark.parametrize("meanwhile", ["a-launch-while-it-waits", "nothing-while-it-waits"])
def test_a_launch_while_it_waits_for_the_word(meanwhile, launch_repository, tmp_path):
    fixture = launch_repository
    env = _without_run_values(fixture.env)
    start, common = _pin(fixture, env=env)
    _break(fixture, tmp_path, "hook-command-not-in-the-kernel-start-form", start, common)
    segment = _current_record(fixture).parent.name
    _append_line(_step_log(fixture), {"schema": 1, "entry": "boundary-declaration", "written_at": "2026-01-01T00:00:01Z", "segment": segment})
    process, master = _waiting_for_the_word(fixture, env)
    try:
        if meanwhile == "a-launch-while-it-waits":
            launched = fixture.run(env=env, kernel_form=True)
            assert launched.returncode == 0 and "segment" in json.loads(launched.stdout)["launch"], launched.stderr
        written = (_pins(fixture), _snapshot(fixture), _settings_file(fixture).read_bytes())
        os.write(master, _TYPED.encode())
        _out, err = process.communicate(timeout=_TIMEOUT)
    finally:
        os.close(master)
    said = _words(err.decode(errors="replace"))
    if meanwhile == "nothing-while-it-waits":
        assert process.returncode == 0, said
        return
    assert process.returncode == 1, said
    assert "a segment launch changed this repository's segment or pin pair while it waited for the word" in said, said
    assert "/scripts/rearm.py" in said.rpartition("The next step:")[2], said
    assert (_pins(fixture), _snapshot(fixture), _settings_file(fixture).read_bytes()) == written


# ---------------------------------------------------------------------------
# A log it reads that does not read, or holds an entry a newer release wrote, ends it before it writes
# ---------------------------------------------------------------------------

# What is done to a log rearm.py reads: the current segment's record, the step log, or that segment's step-log
# listing, which it lists the step log from. The control does nothing.
_LOG_FAULTS = [
    "control-nothing-done",
    "segment-record-holding-a-newer-entry",
    "segment-record-this-account-cannot-read",
    "segment-record-with-a-damaged-line",
    "step-log-holding-a-newer-line",
    "step-log-this-account-cannot-read",
    "step-log-listing-this-account-cannot-read",
]
# Done before it starts, or while it waits for the word, which it reads the logs again for under the launch lock.
_LOG_WHEN = ["before-it-starts", "while-it-waits-for-the-word"]
# The control runs once.
_LOG_CASES = [(fault, when) for fault in _LOG_FAULTS for when in _LOG_WHEN if not (fault.startswith("control") and when != _LOG_WHEN[0])]


def _log_fault(fixture, fault: str) -> tuple[Path | None, str | None]:
    """`fault`, one of _LOG_FAULTS, done to its log, save the mode a fault ending in `cannot-read` takes away, which
    the caller takes; the log, and the words of rearm.py's refusal after `rearm.py refuses: `."""
    if fault.startswith("control"):
        return None, None
    record = _current_record(fixture)
    if fault.startswith("segment-record"):
        log = record
    elif fault.startswith("step-log-listing"):
        log = record.with_name("step-log-listing.jsonl")
    else:
        log = _step_log(fixture)
    if "newer" in fault:
        _append_line(log, {"schema": 2, "entry": "sample-later-kind", "written_at": "2026-12-01T00:00:00Z"})
        return log, f"{log}: a newer UCG release wrote this record (schema 2; this release reads schema 1 and lower): install that release or a later one"
    if fault.endswith("cannot-read"):
        log.parent.mkdir(parents=True, exist_ok=True)
        log.touch()
        return log, f"{log} cannot be read or written (Permission denied); make it readable and writable for this account again, then type rearm.py again"
    # A line that is no JSON before the last whole entry.
    lines = log.read_bytes().splitlines(keepends=True)
    log.write_bytes(b"".join([*lines[:-1], b"sample damaged line\n", lines[-1]]))
    return log, (
        f"{log}: line {len(lines)} is not a whole entry, and no cut-line entry right after it names it; put its lines "
        "back as UCG wrote them, outside the session, then type rearm.py again"
    )


@pytest.mark.parametrize(("fault", "when"), _LOG_CASES, ids=[f"{fault}-{when}" for fault, when in _LOG_CASES])
def test_a_log_it_reads_that_does_not_read_ends_it(fault, when, launch_repository, tmp_path):
    """On faulty hooks, where the current segment's record, the step log or that segment's step-log listing does not
    read, or holds an entry a newer release wrote, before it starts or once it waits for the word, rearm.py refuses in
    one line naming the log and its cause, or that release, and writes nothing: no entry after one a newer release
    wrote, and no step log listed from its first entry. The control re-arms."""
    fixture = launch_repository
    if fault.endswith("cannot-read") and os.geteuid() == 0:
        pytest.skip("an account that bypasses permissions reads every file")
    env = _without_run_values(fixture.env)
    start, common = _pin(fixture, env=env)
    _break(fixture, tmp_path, "hook-command-not-in-the-kernel-start-form", start, common)
    mode = None
    if when == "before-it-starts":
        log, words = _log_fault(fixture, fault)
        written = (_pins(fixture), _snapshot(fixture), _settings_file(fixture).read_bytes())
        if log is not None and fault.endswith("cannot-read"):
            mode = stat.S_IMODE(log.stat().st_mode)
            log.chmod(0)
        try:
            done = _rearm(fixture, env=env, answer=_TYPED)
        finally:
            if mode is not None:
                log.chmod(mode)
        returncode, said = done.returncode, done.stderr
    else:
        process, master = _waiting_for_the_word(fixture, env)
        try:
            log, words = _log_fault(fixture, fault)
            written = (_pins(fixture), _snapshot(fixture), _settings_file(fixture).read_bytes())
            if fault.endswith("cannot-read"):
                mode = stat.S_IMODE(log.stat().st_mode)
                log.chmod(0)
            os.write(master, _TYPED.encode())
            _out, err = process.communicate(timeout=_TIMEOUT)
        finally:
            os.close(master)
            if mode is not None:
                log.chmod(mode)
        returncode, said = process.returncode, err.decode(errors="replace")

    if words is None:
        assert returncode == 0, said
        return
    assert returncode == 1, said
    refusal = f"UltraCode-Goal: rearm.py refuses: {words}"
    lines = said.splitlines()
    if when == "before-it-starts":
        # Before it shows anything.
        assert lines == [refusal], said
    else:
        # What it showed before the word, then the refusal alone.
        assert lines[-1] == refusal and sum(line.startswith("UltraCode-Goal: rearm.py refuses") for line in lines) == 1, said
    assert (_pins(fixture), _snapshot(fixture), _settings_file(fixture).read_bytes()) == written
