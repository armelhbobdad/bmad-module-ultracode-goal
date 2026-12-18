#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests that UCG's hooks read their input as UTF-8 whatever the locale, that the guard starts itself again in
Python's UTF-8 mode where file names are spelled in another codec, and that a filesystem encoding other than UTF-8 is
refused below Python 3.15 where that start cannot run, and by the Stop hook and the kernel scripts.

Claude Code writes a hook's input as UTF-8, with characters past ASCII left raw. Below Python 3.15, a start under
`-I` takes the codec of the stream's text and the filesystem encoding from the locale, so under a double-byte
locale (GB18030, GBK, Big5, Big5-HKSCS, EUC-JP) the input read as the stream's text does not decode, and a path UCG
records in UTF-8 does not read as written.

- `test_the_hooks_decode_their_input_as_utf8`: the guard's and the Stop hook's `_read_event`, loaded in this process,
  read an event holding an em dash and one holding CJK text, written as Claude Code writes them, from a stdin whose
  text codec is each double-byte codec, as the event they are.
- `test_the_guard_refuses_input_it_cannot_read`: input that is not UTF-8, empty input and input that is not JSON
  are each refused in one line naming the cause: Claude Code always sends a JSON object, so nothing relies on the
  empty input the guard let through before.
- `test_the_stop_hook_counts_a_turn_on_input_that_is_not_utf8`: with the state dir injected, as 8.0.0's hook form
  injects it, the story read from the `.current-story` marker there, the Stop hook counts the turn on input that is not
  UTF-8 and says on stderr why it read no event; with none injected, as the kernel start form arms it, it counts no
  turn and says the same.
- `test_the_hooks_under_an_ascii_filesystem_encoding`: under the C locale with UTF-8 mode and locale coercion off, the
  guard starts itself again in UTF-8 mode and decides as under a UTF-8 locale: a harmless call let through, a call
  whose `tool_input` is no object refused by that rule and a push on `main` refused by its own. It runs outside the
  kernel start form, whose `-I` ignores both variables, so that the C locale runs in UTF-8 mode there. The Stop hook
  counts no turn and says why.
- `test_the_hooks_under_a_double_byte_locale`: under each double-byte locale `locale -a` lists, on Python 3.11, 3.14
  and 3.15 (each the one `uv python find` answers, skipped where it answers none, saying so), the guard and the Stop
  hook are started on a call holding an em dash and on one holding CJK text. The guard decides as under a UTF-8
  locale on each: it lets the harmless call through and refuses the one whose `tool_input` is no object by that
  rule. On the Python the tests run on, the launch fixture's own hook command, in the kernel start form, does the
  same, and refuses a Write to the pin record and a push on `main` by their rules: below 3.15 it has started itself
  again in UTF-8 mode and passed its start-time self-check. Below 3.15 the Stop hook counts no turn and says why on
  stderr; on 3.15, which runs in UTF-8 mode, it counts the turn.
- `test_the_guard_refuses_every_call_where_it_cannot_start_again_in_utf8_mode`: copies of the guard that cannot start
  again, one reading its arguments from a file that does not exist and one whose new start fails, refuse a harmless
  call under a GB18030 locale below Python 3.15, in one line naming the codec and the fix.
- `test_the_kernel_scripts_under_a_double_byte_locale`: each kernel script, `rearm.py` among them, started in the
  kernel start form with `--help` under a GB18030 locale, refuses in one line naming the codec and the fix on Python
  3.11 and 3.14, and is not refused on 3.15; preflight, started with its arguments there, writes nothing first.
- `test_rearm_under_a_double_byte_locale`: on a repository whose folder and skill copy lie under a folder named with
  CJK text and a digit after it, its hooks needing a re-arm, `rearm.py` typed in a GB18030 or a Big5 terminal on
  Python 3.11 and 3.14 refuses in one line naming the codec and its fix, with exit 1, no traceback and nothing
  written. Typed from the project root, the fix names the script by its path from there, ASCII, which that terminal
  shows as written, under a UTF-8 locale; the command, typed as printed in that terminal, re-arms the hooks. A copy of
  `rearm.py` whose path from there holds CJK text says instead to type the same command with `LC_ALL=C.UTF-8` in
  front, the command on its absolute path as a fallback, which, typed as printed, starts that copy past its locale
  check. On 3.15 it re-arms them under that locale, on the recorded start path: its probe of the guard runs under a
  UTF-8 locale, so a guard below 3.15 refusing the terminal's codec does not read as faulty.
- `test_a_git_dir_ending_in_a_digit_after_a_wide_character_under_bash_and_gb18030`: on a repository whose git dir is a
  separate folder named `第3`, the launch arms both hook commands with that path spelled as a kernel call spells it,
  the quote pair before the digit; under a GB18030 locale bash parses each and starts the hook. The guard decides as
  under a UTF-8 locale (a harmless call let through, a call whose `tool_input` is no object, a Write to the pin record
  and a push on `main` each refused by its rule), and the Stop hook counts nothing it should not, refusing naming the
  filesystem encoding below 3.15. Seeded: the same command without its quote pairs, as the launch armed it before,
  does not parse there.
- `test_python_cannot_open_a_hook_under_a_double_byte_locale`: under a GB18030, GBK, Big5, Big5-HKSCS or EUC-JP
  locale, below Python 3.15, a hook under a folder named with text past ASCII that Python cannot open ends with
  Python's own `can't open file` error and exit 2, no refusal of UCG's printed: under GB18030 `[Errno 2] No such file
  or directory`, the file being there, and `[Errno 84]` or `[Errno 0]` under the others; on 3.15 it starts.
- `test_the_docs_name_python_that_cannot_open_the_script`: SECURITY.md, the locale fragment and the troubleshooting
  page each name that error, `[Errno 84]`, `[Errno 0]` and `[Errno 2]`.

Every path the tests use is under the test's temporary folder, with a stand-in home, `CLAUDE_CONFIG_DIR` and
`ULTRACODE_STATE_ROOT` there.
"""

from __future__ import annotations

import codecs
import functools
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_GUARD = _SCRIPTS / "hooks" / "guard_pretooluse.py"
_STOP = _SCRIPTS / "hooks" / "budget_stop.py"
_TIMEOUT = 120

# The double-byte charmaps, as `locale charmap` writes them, and the Pythons the cases run on.
_CHARMAPS = ("GB18030", "GBK", "BIG5", "BIG5-HKSCS", "EUC-JP")
_PYTHONS = ("3.11", "3.14", "3.15")
# An em dash in a call, written as its escape.
_EM_DASH = "fix \u2014 sample"
_CJK = "修复 第3"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _stdin(data: bytes, codec: str) -> io.TextIOWrapper:
    """A stdin whose bytes are `data` and whose text codec is `codec`, as Python gives one under that locale."""
    return io.TextIOWrapper(io.BytesIO(data), encoding=codec)


def _written(event: dict) -> bytes:
    """The event as Claude Code writes it: UTF-8, non-ASCII left raw."""
    return json.dumps(event, ensure_ascii=False).encode("utf-8")


def _events(cwd: str) -> dict[str, dict]:
    return {
        "an-em-dash": {"tool_name": "Bash", "tool_input": {"command": f"echo '{_EM_DASH}'"}, "cwd": cwd},
        "cjk-text": {"tool_name": "Bash", "tool_input": {"command": f"echo '{_CJK}'"}, "cwd": f"{cwd}/第3"},
    }


@pytest.mark.parametrize("codec", ["gb18030", "gbk", "big5", "big5hkscs", "euc_jp"])
def test_the_hooks_decode_their_input_as_utf8(codec, monkeypatch, tmp_path):
    guard = _load(_GUARD, "ucg_guard_input_under_test")
    stop = _load(_STOP, "ucg_stop_input_under_test")
    wrong = []
    for name, event in _events(str(tmp_path)).items():
        data = _written(event)
        with pytest.raises(UnicodeDecodeError):
            data.decode(codec)
        for hook_name, hook in (("guard", guard), ("Stop hook", stop)):
            monkeypatch.setattr(sys, "stdin", _stdin(data, codec))
            read = hook._read_event()
            if read != event:
                wrong.append(f"{hook_name}, {name}, a {codec} stdin: read {read!r}")
    assert wrong == []


@pytest.mark.parametrize(
    ("data", "cause"),
    [
        pytest.param(b'{"tool_name": "Bash", "cwd": "\xff"}', "is not UTF-8, which Claude Code always writes (byte 0xff", id="not-utf8"),
        pytest.param(b"", "is empty", id="empty"),
        pytest.param(b"  \n", "is empty", id="blank"),
        pytest.param(b"{not json", "is not JSON (", id="not-json"),
    ],
)
def test_the_guard_refuses_input_it_cannot_read(data, cause, tmp_path):
    done = subprocess.run(
        [sys.executable, "-I", "-S", "-B", str(_GUARD)],
        input=data,
        cwd=tmp_path,
        env=_environment(tmp_path, "C.UTF-8"),
        capture_output=True,
        timeout=_TIMEOUT,
    )
    assert done.returncode == 2, done.stderr
    reason = json.loads(done.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
    assert reason.startswith(f"UltraCode-Goal guard: refusing this tool call, because its hook input on stdin {cause}")
    assert "failing closed" in reason and "\n" not in reason


def _environment(tmp_path: Path, locale: str) -> dict[str, str]:
    env = {name: value for name, value in os.environ.items() if not name.startswith(("ULTRACODE_", "LC_", "LANG"))}
    for name in ("home", "claude", "state"):
        (tmp_path / f"sample-{name}").mkdir(exist_ok=True)
    env.update(
        HOME=str(tmp_path / "sample-home"),
        CLAUDE_CONFIG_DIR=str(tmp_path / "sample-claude"),
        ULTRACODE_STATE_ROOT=str(tmp_path / "sample-state"),
        LANG=locale,
        LC_ALL=locale,
    )
    return env


def _story_folder(project: Path, story: str = "1-1") -> Path:
    impl = project / "_bmad-output" / "implementation-artifacts"
    impl.mkdir(parents=True)
    (impl / ".current-story").write_text(story + "\n", encoding="utf-8")
    return impl


def test_the_stop_hook_counts_a_turn_on_input_that_is_not_utf8(tmp_path):
    impl = _story_folder(tmp_path / "sample-project")
    # 8.0.0's hook form injects the state dir alone: the story is read from the `.current-story` marker there.
    env = dict(_environment(tmp_path, "C.UTF-8"), ULTRACODE_IMPL_ARTIFACTS=str(impl))
    done = subprocess.run(
        [sys.executable, "-I", "-S", "-B", str(_STOP)],
        input=b'{"hook_event_name": "Stop", "cwd": "\xff"}',
        cwd=tmp_path,
        env=env,
        capture_output=True,
        timeout=_TIMEOUT,
    )
    assert done.returncode == 0, done.stderr
    assert json.loads((impl / ".budget-1-1.json").read_text(encoding="utf-8"))["turns"] == 1
    assert "the Stop event is not UTF-8, which Claude Code always writes (byte 0xff" in done.stderr.decode("utf-8")
    # No value injected: the event names no working folder, so no state dir is found and no turn counted.
    (impl / ".budget-1-1.json").unlink()
    done = subprocess.run(
        [sys.executable, "-I", "-S", "-B", str(_STOP)],
        input=b'{"hook_event_name": "Stop", "cwd": "\xff"}',
        cwd=impl.parent.parent,
        env=_environment(tmp_path, "C.UTF-8"),
        capture_output=True,
        timeout=_TIMEOUT,
    )
    assert done.returncode == 0 and not (impl / ".budget-1-1.json").exists(), done.stderr
    assert "the Stop event is not UTF-8, which Claude Code always writes (byte 0xff" in done.stderr.decode("utf-8")


def _decision(done: subprocess.CompletedProcess) -> tuple[int, str]:
    """The guard's exit status and its refusal's reason, "" where it printed none."""
    out = done.stdout.decode("utf-8", "replace")
    reason = json.loads(out)["hookSpecificOutput"]["permissionDecisionReason"] if out.strip() else ""
    return done.returncode, reason


# The calls the guard decides on as under a UTF-8 locale, each with what it decides: let through (None), or refused
# with a reason holding the words given.
def _calls(cwd: Path, record: Path | None) -> list[tuple[str, dict, str | None]]:
    harmless = {"hook_event_name": "PreToolUse", "session_id": "sample", "tool_name": "Bash", "cwd": str(cwd)}
    calls = [
        ("harmless", dict(harmless, tool_input={"command": f"echo '{_CJK}'"}), None),
        ("no-object", dict(harmless, tool_input=f"echo '{_EM_DASH}'"), "tool_input is a JSON string"),
        ("push-on-main", dict(harmless, tool_input={"command": "git push origin main"}), "Protected-branch guard:"),
    ]
    if record is not None:
        write = dict(harmless, tool_name="Write", tool_input={"file_path": str(record), "content": "{}\n"})
        calls.append(("records-write", write, "G-protected-record-01"))
    return calls


def _decides_as_under_utf8(argv: list[str], cwd: Path, env: dict[str, str], record: Path | None = None) -> list[str]:
    """Each call of _calls that the guard started by `argv` under `env` does not decide as under a UTF-8 locale."""
    wrong = []
    for kind, call, refused in _calls(cwd, record):
        code, reason = _decision(subprocess.run(argv, input=_written(call), cwd=cwd, env=env, capture_output=True, timeout=_TIMEOUT))
        if refused is None and (code, reason) != (0, ""):
            wrong.append(f"guard, {kind}: exit {code}, not let through: {reason[:300]!r}")
        elif refused is not None and (code != 2 or refused not in reason or "filesystem encoding" in reason):
            wrong.append(f"guard, {kind}: exit {code}, not refused by its rule: {reason[:300]!r}")
    return wrong


# A start with UTF-8 mode and locale coercion off, under the C locale: the filesystem encoding is ASCII.
_ASCII_FILE_NAMES = {"LC_ALL": "C", "LANG": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}


def test_the_hooks_under_an_ascii_filesystem_encoding(tmp_path):
    """Not only a double-byte codec: under an ASCII filesystem encoding (outside the kernel start form, whose `-I`
    ignores PYTHONUTF8), the guard starts itself again in UTF-8 mode and decides as under a UTF-8 locale, and the Stop
    hook counts no turn and says why."""
    env = {**_environment(tmp_path, "C"), **_ASCII_FILE_NAMES}
    probe = subprocess.run(
        [sys.executable, "-c", "import sys; print(sys.getfilesystemencoding())"], env=env, capture_output=True, text=True, timeout=_TIMEOUT
    )
    if probe.stdout.strip() != "ascii":
        pytest.skip(f"the filesystem encoding stays {probe.stdout.strip()!r} under the C locale here")
    repo = _git_helper().init(tmp_path / "sample-repository")
    assert _decides_as_under_utf8([sys.executable, str(_GUARD)], repo, env) == []
    impl = _story_folder(tmp_path / "sample-project")
    stop = {"hook_event_name": "Stop", "cwd": str(tmp_path / "sample-project")}
    done = subprocess.run([sys.executable, str(_STOP)], input=_written(stop), cwd=tmp_path, env=env, capture_output=True, timeout=_TIMEOUT)
    said = done.stderr.decode("utf-8", "replace")
    assert done.returncode == 0 and not (impl / ".budget-1-1.json").exists(), said
    assert "filesystem encoding ascii" in said and "this turn is not counted" in said, said


@functools.lru_cache(maxsize=None)
def _locales() -> dict[str, str]:
    """Each charmap of _CHARMAPS that a locale `locale -a` lists has, with the first such locale."""
    try:
        listed = subprocess.run(["locale", "-a"], capture_output=True, text=True, timeout=_TIMEOUT).stdout.split()
    except (OSError, subprocess.SubprocessError):
        return {}
    found: dict[str, str] = {}
    for name in listed:
        charmap = subprocess.run(
            ["locale", "charmap"],
            env={"LC_ALL": name, "PATH": os.environ.get("PATH", "")},
            capture_output=True,
            text=True,
            timeout=_TIMEOUT,
        ).stdout.strip().upper()
        if charmap in _CHARMAPS:
            found.setdefault(charmap, name)
    return found


@functools.lru_cache(maxsize=None)
def _python(version: str) -> str | None:
    """The interpreter `uv python find` answers for `version`; None where it answers none, or there is no uv."""
    uv = shutil.which("uv")
    if uv is None:
        return None
    found = subprocess.run(
        [uv, "python", "find", "--no-config", "--no-project", version], capture_output=True, text=True, timeout=_TIMEOUT
    )
    return found.stdout.strip() if found.returncode == 0 and found.stdout.strip() else None


def _wanted(version: str, charmap: str) -> tuple[str, str]:
    python = _python(version)
    if python is None:
        pytest.skip(f"uv finds no Python {version} on this host")
    locale = _locales().get(charmap)
    if locale is None:
        pytest.skip(f"no {charmap} locale is installed: `locale -a` lists none whose charmap is {charmap}")
    return python, locale


# The fix a refusal names: Claude Code started again under a UTF-8 locale.
_CLAUDE_FIX = "`LC_ALL=C.UTF-8 claude`"


def _refused_for_the_codec(text: str, version: str, charmap: str, fix: str = _CLAUDE_FIX) -> bool:
    """Whether `text` names the codec of `charmap` as Python's filesystem encoding, and the fix `fix`."""
    match = re.search(rf"Python {re.escape(version)} runs with the filesystem encoding (\S+), the locale's codec", text)
    return (
        match is not None
        and codecs.lookup(match[1]).name == codecs.lookup(charmap).name
        and fix in text
        and "3.15 start path" not in text
    )


@pytest.mark.parametrize("version", _PYTHONS)
@pytest.mark.parametrize("charmap", _CHARMAPS)
def test_the_hooks_under_a_double_byte_locale(charmap, version, tmp_path, request):
    python, locale = _wanted(version, charmap)
    env = _environment(tmp_path, locale)
    utf8_mode = version == "3.15"
    wrong = []
    for name, event in _events(str(tmp_path)).items():
        Path(event["cwd"]).mkdir(parents=True, exist_ok=True)
        # A harmless call, and the same call with a tool_input that is no object, which the guard refuses by that rule.
        not_an_object = dict(event, tool_input=event["tool_input"]["command"])
        for kind, call in (("harmless", event), ("no-object", not_an_object)):
            done = subprocess.run(
                [python, "-I", "-S", "-B", str(_GUARD)], input=_written(call), cwd=tmp_path, env=env, capture_output=True, timeout=_TIMEOUT
            )
            code, reason = _decision(done)
            if kind == "harmless" and (code, reason) != (0, ""):
                wrong.append(f"guard, {name}, {kind}: exit {code}, {reason[:200]!r}")
            elif kind == "no-object" and (code != 2 or "tool_input is a JSON string" not in reason):
                wrong.append(f"guard, {name}, {kind}: exit {code}, {reason[:200]!r}")
        project = Path(event["cwd"]) / "sample-project"
        impl = _story_folder(project)
        stop = {"hook_event_name": "Stop", "cwd": str(project), "last_assistant_message": f"{_EM_DASH} {_CJK}"}
        done = subprocess.run(
            [python, "-I", "-S", "-B", str(_STOP)], input=_written(stop), cwd=tmp_path, env=env, capture_output=True, timeout=_TIMEOUT
        )
        counter = impl / ".budget-1-1.json"
        turns = json.loads(counter.read_text(encoding="utf-8"))["turns"] if counter.exists() else 0
        said = done.stderr.decode("utf-8", "replace")
        if done.returncode != 0:
            wrong.append(f"Stop hook, {name}: exit {done.returncode}: {said[-300:]!r}")
        if utf8_mode and turns != 1:
            wrong.append(f"Stop hook, {name}: {turns} turns counted, not 1: {said[-300:]!r}")
        if not utf8_mode and (turns != 0 or not _refused_for_the_codec(said, version, charmap) or "this turn is not counted" not in said):
            wrong.append(f"Stop hook, {name}: {turns} turns counted, or no reason on stderr: {said[-300:]!r}")
    if os.path.realpath(python) == os.path.realpath(getattr(sys, "_base_executable", sys.executable)):
        # The launch fixture's own hook command, on the start path the launch recorded: the Python the tests run on.
        fixture = request.getfixturevalue("launch_repository")
        done = fixture.run()
        assert done.returncode == 0, done.stderr
        (command,) = _guard_commands(fixture.repo)
        armed = {name: value for name, value in fixture.env.items() if not name.startswith(("LC_", "LANG"))}
        armed.update(LANG=locale, LC_ALL=locale)
        bash = shutil.which("bash") or "/bin/bash"
        wrong += _decides_as_under_utf8([bash, "-c", command], fixture.repo, armed, fixture.repo / ".git" / "ucg" / "pin.json")
    assert wrong == []


# A copy of the guard that cannot start itself again in UTF-8 mode, by the text replaced: its arguments read from a file
# that does not exist, or its new start on an interpreter that does not exist.
_NO_RESTART = {
    "no-command-line": ('open("/proc/self/cmdline", "rb")', 'open("/proc/self/sample-absent", "rb")'),
    "start-fails": ("os.execv(executable, ", 'os.execv(b"/sample-absent/python", '),
}


@pytest.mark.parametrize("version", ("3.11", "3.14"))
@pytest.mark.parametrize("mutant", list(_NO_RESTART))
def test_the_guard_refuses_every_call_where_it_cannot_start_again_in_utf8_mode(mutant, version, tmp_path):
    python, locale = _wanted(version, "GB18030")
    old, new = _NO_RESTART[mutant]
    source = _GUARD.read_text(encoding="utf-8")
    assert source.count(old) == 1, old
    copy = tmp_path / "hooks" / _GUARD.name
    copy.parent.mkdir()
    copy.write_text(source.replace(old, new), encoding="utf-8")
    env = _environment(tmp_path, locale)
    call = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": f"echo '{_CJK}'"}, "cwd": str(tmp_path)}
    for guard, refused in ((_GUARD, False), (copy, True)):
        code, reason = _decision(
            subprocess.run([python, "-I", "-S", "-B", str(guard)], input=_written(call), cwd=tmp_path, env=env, capture_output=True, timeout=_TIMEOUT)
        )
        if not refused:
            assert (code, reason) == (0, ""), reason
            continue
        assert code == 2 and "\n" not in reason, reason
        assert reason.startswith("UltraCode-Goal guard: refusing this tool call, because it could not start itself again in Python's UTF-8 mode, and "), reason
        assert _refused_for_the_codec(reason, version, "GB18030"), reason


def _kernel_scripts() -> dict[str, int]:
    """Each top-level kernel script, with the status its self-check exits with, or, for `rearm.py`, which runs no
    self-check, its encoding check."""
    found = {}
    for script in sorted(_SCRIPTS.glob("*.py")):
        match = re.search(
            r"^start_check\.(?:self_check|encoding)\((\d), __file__\)$", script.read_text(encoding="utf-8"), re.MULTILINE
        )
        if match is not None:
            found[script.name] = int(match[1])
    return found


def _tree(folder: Path) -> dict[str, bytes]:
    return {str(path.relative_to(folder)): path.read_bytes() if path.is_file() else b"" for path in sorted(folder.rglob("*"))}


@pytest.mark.parametrize("version", _PYTHONS)
def test_the_kernel_scripts_under_a_double_byte_locale(version, tmp_path):
    python, locale = _wanted(version, "GB18030")
    env = _environment(tmp_path, locale)
    folder = tmp_path / "sample-project"
    folder.mkdir()
    scripts = _kernel_scripts()
    assert "preflight_check.py" in scripts and "rearm.py" in scripts and len(scripts) >= 11, scripts
    wrong = []
    for name, status in scripts.items():
        fix = _rearm_fix(_SCRIPTS.parent, folder) if name == "rearm.py" else _CLAUDE_FIX
        done = subprocess.run(
            [python, "-I", "-S", "-B", str(_SCRIPTS / name), "--help"], cwd=folder, env=env, capture_output=True, timeout=_TIMEOUT
        )
        said = done.stderr.decode("utf-8", "replace")
        refused = f"{name} refuses to start: Python {version} runs with the filesystem encoding" in said
        if version == "3.15":
            if refused or "filesystem encoding" in said:
                wrong.append(f"{name}: refused on 3.15: {said[-300:]!r}")
        elif not refused or done.returncode != status or done.stdout or said.strip().count("\n") or not _refused_for_the_codec(said, version, "GB18030", fix):
            wrong.append(f"{name}: exit {done.returncode}, not the one-line refusal: {said[-300:]!r}")
    if version != "3.15":
        before = _tree(tmp_path)
        impl = folder / "_bmad-output" / "implementation-artifacts"
        argv = [python, "-I", "-S", "-B", str(_SCRIPTS / "preflight_check.py"), "--project-root", str(folder), "--impl-artifacts", str(impl)]
        done = subprocess.run(argv, cwd=folder, env=env, capture_output=True, timeout=_TIMEOUT)
        if done.returncode != scripts["preflight_check.py"] or _tree(tmp_path) != before:
            wrong.append(f"preflight with its arguments: exit {done.returncode}, or it wrote: {done.stderr[-300:]!r}")
    assert wrong == []


def _rearm_fix(skill_root: Path, typed_in: Path) -> str:
    """The fix rearm.py's encoding refusal names, typed in the folder `typed_in`: the script by its path from there,
    under a UTF-8 locale, where that path is ASCII; else the command typed with `LC_ALL=C.UTF-8` in front, the command on
    the absolute path as a fallback."""
    relative = os.path.relpath(skill_root / "scripts" / "rearm.py", typed_in)
    if relative.isascii():
        return f"from this folder, in a terminal outside the session: `LC_ALL=C.UTF-8 uv run --no-config {_spelled(relative)}`."
    return (
        "type the command you typed again, with `LC_ALL=C.UTF-8` in front, in a terminal outside the session, in the same "
        f"folder (the script's path in full: `LC_ALL=C.UTF-8 uv run --no-config {_spelled(str(skill_root))}/scripts/rearm.py`)."
    )


def _in_a_terminal(argv: list, cwd: Path, env: dict) -> subprocess.CompletedProcess:
    """`argv` started with a pseudo-terminal as its standard input, the word rearm.py waits for typed there; its
    stdout and stderr captured as bytes."""
    master, slave = os.openpty()
    try:
        process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=slave, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    finally:
        os.close(slave)
    try:
        os.write(master, b"rearm\n")
        stdout, stderr = process.communicate(timeout=_TIMEOUT)
    except BaseException:
        process.kill()
        process.wait()
        raise
    finally:
        os.close(master)
    return subprocess.CompletedProcess(argv, process.returncode, stdout, stderr)


def _files(*roots: Path) -> dict[str, tuple]:
    """Every file and folder under `roots`, a work tree's `.git` left out: its inode and its bytes."""
    found = {}
    for root in roots:
        for current, folders, names in os.walk(root):
            folders[:] = [name for name in folders if name != ".git" or Path(current) != root]
            for name in [*folders, *names]:
                path = Path(current) / name
                found[str(path)] = (os.lstat(path).st_ino, path.read_bytes() if path.is_file() and not path.is_symlink() else None)
    return found


def _guard_commands(repo: Path) -> list[str]:
    settings = json.loads((repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
    return [item["command"] for group in settings["hooks"]["PreToolUse"] for item in group["hooks"] if _GUARD.name in item["command"]]


@pytest.mark.parametrize("version", _PYTHONS)
@pytest.mark.parametrize("charmap", ["GB18030", "BIG5"])
def test_rearm_under_a_double_byte_locale(charmap, version, launch_repository_under, tmp_path):
    python, locale = _wanted(version, charmap)
    fixture = launch_repository_under("样本项目 第3")
    skill_root = fixture.repo / ".claude" / "skills" / "ultracode-goal"
    shutil.copytree(_SCRIPTS, skill_root / "scripts", ignore=shutil.ignore_patterns("__pycache__", "tests"))
    env = {name: value for name, value in fixture.env.items() if not name.startswith("ULTRACODE_") or name == "ULTRACODE_STATE_ROOT"}
    done = fixture.run(script=skill_root / "scripts" / "preflight_check.py", env=env)
    assert done.returncode == 0, done.stderr
    # The hooks need a re-arm: the guard command is not in the kernel start form.
    settings_file = fixture.repo / ".claude" / "settings.local.json"
    (armed,) = _guard_commands(fixture.repo)
    assert " -I -S -B " in armed, armed
    settings_file.write_text(settings_file.read_text(encoding="utf-8").replace(" -I -S -B ", " -I -S ", 1), encoding="utf-8")
    terminal = {name: value for name, value in env.items() if not name.startswith(("LC_", "LANG", "PYTHONUTF8", "PYTHONIOENCODING"))}
    terminal.update(LANG=locale, LC_ALL=locale)
    roots = (fixture.repo, fixture.repo / ".git" / "ucg", fixture.state_base)
    before = _files(*roots)
    rearm = skill_root / "scripts" / "rearm.py"

    done = _in_a_terminal([python, str(rearm)], fixture.repo, terminal)
    if version == "3.15":
        # It reads the records under that locale, and its probe of the guard runs under a UTF-8 one: a guard on the
        # recorded start path that refuses the terminal's codec is no fault, so it re-arms there.
        said = done.stderr.decode("utf-8", "replace")
        assert "filesystem encoding" not in said and "does not start and pass its own check" not in said, said
        assert done.returncode == 0 and _guard_commands(fixture.repo) == [armed], said
        return
    # The line holds the skill root in the bytes it was started with, UTF-8 here, so the fix decodes as written.
    said = done.stderr.decode("utf-8", "replace")
    assert done.returncode == 1 and done.stdout == b"", said
    assert said.startswith("UltraCode-Goal: rearm.py refuses to start: ") and said.count("\n") == 1, said
    assert _refused_for_the_codec(said, version, charmap, _rearm_fix(skill_root, fixture.repo)) and "Traceback" not in said, said
    assert _files(*roots) == before

    # The command it names, typed as printed in the same terminal, `uv run --no-config` taken as this Python: its path
    # is ASCII, which that terminal shows and takes back as written.
    uv = tmp_path / "sample-uv" / "uv"
    uv.parent.mkdir()
    uv.write_text(f'#!/bin/sh\n[ "$1" = run ] && [ "$2" = --no-config ] || exit 99\nshift 2\nexec {python} "$@"\n', encoding="utf-8")
    uv.chmod(0o755)
    typed = dict(terminal, PATH=f"{uv.parent}:{terminal['PATH']}")
    command = done.stderr[done.stderr.index(b"`LC_ALL=") + 1 : done.stderr.rindex(b"`")]
    assert command.isascii(), command
    again = _in_a_terminal([shutil.which("bash") or "/bin/bash", "-c", command], fixture.repo, typed)
    assert again.returncode == 0, again.stderr.decode("utf-8", "replace")
    assert _guard_commands(fixture.repo) == [armed]

    # A copy of the skill whose path from the project root holds CJK text: the fix says to type the command again with
    # the locale in front, and gives the absolute path as a fallback, which, typed as printed, starts that copy past
    # its locale check (it then sends the operator to the copy the hooks name).
    # Its folder holds only characters the fixture's own folder holds, which Python opens a script under in both locales.
    elsewhere = tmp_path / "第3 样本项目" / "ultracode-goal"
    shutil.copytree(_SCRIPTS, elsewhere / "scripts", ignore=shutil.ignore_patterns("__pycache__", "tests"))
    before = _files(*roots)
    done = _in_a_terminal([python, str(elsewhere / "scripts" / "rearm.py")], fixture.repo, terminal)
    said = done.stderr.decode("utf-8", "replace")
    assert done.returncode == 1 and done.stdout == b"" and said.count("\n") == 1, said
    assert _refused_for_the_codec(said, version, charmap, _rearm_fix(elsewhere, fixture.repo)) and "Traceback" not in said, said
    assert _files(*roots) == before
    command = done.stderr[done.stderr.rindex(b"`LC_ALL=") + 1 : done.stderr.rindex(b"`")]
    again = _in_a_terminal([shutil.which("bash") or "/bin/bash", "-c", command], fixture.repo, typed)
    followed = again.stderr.decode("utf-8", "replace")
    assert again.returncode == 1 and "filesystem encoding" not in followed, followed
    assert f"not this one at {elsewhere}" in " ".join(followed.split()), followed


# A folder name holding text past ASCII that Python below 3.15 cannot open a script under, in each locale: glibc reads
# its bytes into characters Python's own codec for that locale cannot write back, or, under GB18030, which can write
# every character, writes back as other bytes, naming a file that is not there.
_UNOPENABLE = {"GB18030": "갦응 x", "GBK": "第一 x", "BIG5": "第一 x", "BIG5-HKSCS": "第一 x", "EUC-JP": "样本项目 第3"}
# What Python prints there, by charmap: a path written back as other bytes under GB18030, a write that fails elsewhere.
_NOT_THERE = "[Errno 2] No such file or directory"
# What the docs say Python prints then, before any line of UCG runs.
_CANNOT_OPEN = ("can't open file", "[Errno 84]", "[Errno 0]", "[Errno 2]")


@pytest.mark.parametrize("version", _PYTHONS)
@pytest.mark.parametrize("charmap", list(_UNOPENABLE))
def test_python_cannot_open_a_hook_under_a_double_byte_locale(charmap, version, tmp_path):
    """Under these locales, below Python 3.15, Python cannot open a hook whose path holds such text: no line of UCG
    runs, so no refusal naming the codec is printed, and each hook ends with Python's own `can't open file` error and
    exit 2, as SECURITY.md, the locale fragment and the troubleshooting page say, with the same fix: under GB18030
    `[Errno 2] No such file or directory`, though the file is there, and `[Errno 84]` or `[Errno 0]` under the others.
    On 3.15 the hooks start."""
    python, locale = _wanted(version, charmap)
    hooks = tmp_path / _UNOPENABLE[charmap] / "scripts" / "hooks"
    hooks.mkdir(parents=True)
    for hook in (_GUARD, _STOP):
        shutil.copyfile(hook, hooks / hook.name)
    env = _environment(tmp_path, locale)
    stop = _written({"hook_event_name": "Stop", "cwd": str(tmp_path)})
    for hook in (hooks / _GUARD.name, hooks / _STOP.name):
        done = subprocess.run([python, "-I", "-S", "-B", str(hook)], input=stop, cwd=tmp_path, env=env, capture_output=True, timeout=_TIMEOUT)
        said = done.stderr.decode("utf-8", "replace")
        if version == "3.15":
            assert "can't open file" not in said and done.returncode in (0, 2), said
            continue
        assert done.returncode == 2 and "can't open file" in said and "filesystem encoding" not in said, said
        if charmap == "GB18030":
            # The file is there: the path Python opens is another.
            assert hook.is_file() and _NOT_THERE in said, said
        else:
            assert "[Errno 84]" in said or "[Errno 0]" in said, said


def test_the_docs_name_python_that_cannot_open_the_script():
    """SECURITY.md, the locale fragment and the troubleshooting page each name the error Python prints where it cannot
    open a script under such a locale, and the UTF-8 locale as its fix, so an operator who meets it finds the way out."""
    root = _SCRIPTS.parents[2]
    for name in ("SECURITY.md", "changes/kernel-needs-utf8-locale.yaml", "docs/troubleshooting.md"):
        text = " ".join((root / name).read_text(encoding="utf-8").split())
        missing = [words for words in _CANNOT_OPEN if words not in text]
        assert not missing, f"{name} does not name {missing}"


def _git_helper():
    if str(_SCRIPTS / "tests") not in sys.path:
        sys.path.insert(0, str(_SCRIPTS / "tests"))
    import ucg_git

    return ucg_git


def _spelled(path: str) -> str:
    """`path` as a kernel call writes it: as `shlex.quote` writes it, with an empty quote pair between a character past
    ASCII and an ASCII digit right after it."""
    import shlex

    return re.sub("([^\\x00-\\x7f])(?=[0-9])", "\\1''", shlex.quote(path))


# How bash's refusal of a command it cannot parse begins, whatever language the locale prints its message in.
_NO_PARSE = ": -c: "


def test_a_git_dir_ending_in_a_digit_after_a_wide_character_under_bash_and_gb18030(launch_repository, tmp_path):
    """A repository whose git dir is a separate folder named `第3`: the launch arms both hook commands with that path,
    their last word, spelled as a kernel call spells it, the quote pair before the digit. Under a GB18030 locale, with
    bash as the hook shell, bash parses each command and starts the hook: the guard, started again in UTF-8 mode below
    Python 3.15, decides as under a UTF-8 locale, and the Stop hook counts nothing it should not, refusing naming the
    filesystem encoding below 3.15. The same command without its quote pairs does not parse there: bash reads the `3`
    after the lead byte as part of one character, with the closing quote after it."""
    bash = shutil.which("bash")
    if bash is None:
        pytest.skip("no bash on PATH")
    locale = _locales().get("GB18030")
    if locale is None:
        pytest.skip("no GB18030 locale is installed: `locale -a` lists none whose charmap is GB18030")
    fixture = launch_repository
    gitdir = tmp_path / "sample-gitdirs" / "第3"
    gitdir.parent.mkdir()
    _git_helper().git(fixture.repo, "init", "-q", f"--separate-git-dir={gitdir}")
    done = fixture.run()
    assert done.returncode == 0, done.stderr
    assert "segment" in json.loads(done.stdout)["launch"], done.stdout

    settings = json.loads((fixture.repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
    commands = {
        event: [item["command"] for group in settings["hooks"][event] for item in group["hooks"] if hook.name in item["command"]]
        for event, hook in (("PreToolUse", _GUARD), ("Stop", _STOP))
    }
    assert all(len(found) == 1 for found in commands.values()), commands
    events = {
        "PreToolUse": {"hook_event_name": "PreToolUse", "session_id": "sample", "tool_name": "Bash", "tool_input": {"command": "ls"}},
        "Stop": {"hook_event_name": "Stop", "session_id": "sample", "stop_hook_active": False},
    }
    env = {name: value for name, value in fixture.env.items() if not name.startswith(("LC_", "LANG"))}
    env.update(LANG=locale, LC_ALL=locale)
    version = f"{sys.version_info[0]}.{sys.version_info[1]}"
    utf8_mode = sys.version_info >= (3, 15)
    wrong = []
    for event, (command,) in commands.items():
        if not command.endswith(" " + _spelled(os.path.realpath(gitdir))) or "第''3" not in command:
            wrong.append(f"{event}: the git dir is not spelled as a kernel call spells it: {command}")
        call = dict(events[event], cwd=str(fixture.repo))
        ran = subprocess.run([bash, "-c", command], input=_written(call), cwd=fixture.repo, env=env, capture_output=True, timeout=_TIMEOUT)
        said = ran.stderr.decode("utf-8", "replace")
        out = ran.stdout.decode("utf-8", "replace")
        if _NO_PARSE in said:
            wrong.append(f"{event}: bash did not parse the command: {said[-300:]!r}")
        elif event == "PreToolUse" and (ran.returncode != 0 or out.strip()):
            wrong.append(f"guard: exit {ran.returncode}, {out[:300]!r}, {said[-300:]!r}")
        elif event == "PreToolUse":
            wrong += _decides_as_under_utf8([bash, "-c", command], fixture.repo, env, gitdir / "ucg" / "pin.json")
        elif event == "Stop" and (ran.returncode != 0 or (not utf8_mode and not _refused_for_the_codec(said, version, "GB18030"))):
            wrong.append(f"Stop hook: exit {ran.returncode}: {said[-300:]!r}")
        # Seeded: the command with its quote pairs taken out, as the launch armed it before.
        unspelled = subprocess.run(
            [bash, "-c", command.replace("''", "")], input=_written(call), cwd=fixture.repo, env=env, capture_output=True, timeout=_TIMEOUT
        )
        if unspelled.returncode != 2 or _NO_PARSE not in unspelled.stderr.decode("utf-8", "replace"):
            wrong.append(f"{event}: bash parsed the command without its quote pairs: exit {unspelled.returncode}")
    assert wrong == []
