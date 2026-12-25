#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Exercise the budget Stop hook via the real stdin/stdout contract.

Invariant under test: a count past the ceiling NEVER blocks the stop (no
decision:"block") and is a record: the hook writes its counter, surfaces a
systemMessage and exits 0, with no escalation and no marker.

Also pins the hook to turns only: the token path is gone from the source and
inert at runtime, the stage references no longer interpolate a token ceiling,
and the config key that named it is deprecated in place rather than removed.

Armed in the kernel start form, the hook counts the turns of a run's session
alone: `test_books_only_in_open_run`, `test_notification_only_turn`,
`test_no_exclusion_rule`. Where it takes its folder and its ceiling in each
form: `test_scalar_sources`. What it leaves alone: `test_past_ceiling_no_escalation`,
`test_writes_no_metrics`. The ceiling's key stays in `customize.toml`:
`test_key_still_accepted`. A case whose id starts with `seeded` runs the same
check on a copy of the hook, the settings or the shipped file with one thing
changed, made at test time, and passes when the check reports it."""

import ast
import contextlib
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

try:
    import resource
except ImportError:
    resource = None

HOOK =Path(__file__).resolve().parents[1] / "hooks" / "budget_stop.py"
_SKILL_ROOT = Path(__file__).resolve().parents[2]
_REPO_ROOT = Path(__file__).resolve().parents[4]
_CUSTOMIZE = _SKILL_ROOT / "customize.toml"
_STABILITY = _REPO_ROOT / "docs" / "_internal" / "STABILITY.md"
_CHANGELOG = _REPO_ROOT / "CHANGELOG.md"

_STAGES = ("preflight", "execute", "finalize", "gate")


def _stage_text(stage: str) -> str:
    return (_SKILL_ROOT / "references" / f"{stage}.md").read_text(encoding="utf-8")


def _preflight_step5(text: str) -> str:
    start = text.index("## 5. Arm the environment")
    try:
        end = text.index("### Launch briefing", start)
    except ValueError:
        end = len(text)
    return text[start:end]


def _unreleased_block(changelog: str) -> str:
    start = changelog.index("## [Unreleased]")
    nxt = changelog.find("\n## [", start + 1)
    return changelog[start:] if nxt == -1 else changelog[start:nxt]


def _run(event: dict, cwd: Path, env_extra: dict) -> tuple[int, dict | None]:
    env = {**os.environ, **env_extra}
    proc = subprocess.run(
        [sys.executable, str(HOOK)],
        input=json.dumps(event),
        cwd=cwd,
        capture_output=True,
        text=True,
        env=env,
    )
    out = json.loads(proc.stdout) if proc.stdout.strip() else None
    return proc.returncode, out


def test_under_budget_proceeds_silently(tmp_path: Path) -> None:
    impl = tmp_path / "impl"
    impl.mkdir()
    code, out = _run(
        {"hook_event_name": "Stop", "cwd": str(tmp_path)},
        tmp_path,
        {
            "ULTRACODE_IMPL_ARTIFACTS": str(impl),
            "ULTRACODE_STORY_ID": "S1",
            "ULTRACODE_MAX_TURNS": "3",
        },
    )
    assert code == 0
    assert out is None
    state = json.loads((impl / ".budget-S1.json").read_text())
    assert state["turns"] == 1


def test_a_stop_past_the_ceiling_proceeds_with_a_message(tmp_path: Path) -> None:
    impl = tmp_path / "impl"
    impl.mkdir()
    env = {
        "ULTRACODE_IMPL_ARTIFACTS": str(impl),
        "ULTRACODE_STORY_ID": "S1",
        "ULTRACODE_MAX_TURNS": "2",
    }
    _run({"hook_event_name": "Stop", "cwd": str(tmp_path)}, tmp_path, env)
    code, out = _run({"hook_event_name": "Stop", "cwd": str(tmp_path)}, tmp_path, env)

    assert code == 0  # the stop proceeds; the hook never blocks
    assert out is not None
    assert "block" not in out  # critical: not a Stop-block decision
    # the line above tests dict KEYS, so it cannot see a {"decision": "block"}
    # value; the advisory guarantee needs the emitted payload checked too
    assert out.get("decision") != "block"
    assert "block" not in json.dumps(out)
    assert out["systemMessage"] == (
        "UltraCode-Goal: the turns recorded for story S1 have reached max_turns_per_story (turns 2/2). "
        "The count is a record: nothing stops, splits or escalates the story on it."
    )


def _no_story_env(impl: Path, max_turns: str = "1") -> dict:
    # ULTRACODE_STORY_ID is set empty rather than left out, because _run merges
    # the host environment and a host value must not satisfy the case.
    return {"ULTRACODE_IMPL_ARTIFACTS": str(impl), "ULTRACODE_STORY_ID": "", "ULTRACODE_MAX_TURNS": max_turns}


def test_a_whitespace_story_id_falls_through_to_the_marker(tmp_path: Path) -> None:
    """A blank-but-set ULTRACODE_STORY_ID is no story id: with no marker nothing
    is counted, and with a marker the marker's story is."""
    impl = tmp_path / "impl"
    impl.mkdir()
    env = {**_no_story_env(impl, "25"), "ULTRACODE_STORY_ID": "   "}
    _run({"hook_event_name": "Stop", "cwd": str(tmp_path)}, tmp_path, env)
    assert list(impl.iterdir()) == []
    (impl / ".current-story").write_text("S1\n", encoding="utf-8")
    _run({"hook_event_name": "Stop", "cwd": str(tmp_path)}, tmp_path, env)
    assert json.loads((impl / ".budget-S1.json").read_text())["turns"] == 1


def test_a_stop_with_no_story_writes_nothing(tmp_path: Path) -> None:
    """Before the first story's step 0 (hooks armed, no story set yet) a Stop is
    no story's turn.
    It used to book the turn to a made-up story and write `.budget-unknown.json`,
    which nothing reads and which kept preflight's clean-tree check red."""
    impl = tmp_path / "impl"
    impl.mkdir()
    code, out = _run({"hook_event_name": "Stop", "cwd": str(tmp_path)}, tmp_path, _no_story_env(impl))
    assert code == 0
    assert out is None, "a ceiling of 1 would have printed the overrun for a counted turn"
    assert list(impl.iterdir()) == []


def test_a_current_story_marker_is_still_counted(tmp_path: Path) -> None:
    impl = tmp_path / "impl"
    impl.mkdir()
    (impl / ".current-story").write_text("S1\n", encoding="utf-8")
    code, _ = _run({"hook_event_name": "Stop", "cwd": str(tmp_path)}, tmp_path, _no_story_env(impl, "5"))
    assert code == 0
    assert json.loads((impl / ".budget-S1.json").read_text())["turns"] == 1


def test_a_stop_with_no_story_leaves_a_story_counter_alone(tmp_path: Path) -> None:
    """A resume inherits each story's counter; a Stop with no story set must not
    touch one, or a story could evade or exhaust its ceiling by accident."""
    impl = tmp_path / "impl"
    impl.mkdir()
    (impl / ".budget-S1.json").write_text(json.dumps({"turns": 5}), encoding="utf-8")
    _run({"hook_event_name": "Stop", "cwd": str(tmp_path)}, tmp_path, _no_story_env(impl, "25"))
    assert json.loads((impl / ".budget-S1.json").read_text()) == {"turns": 5}
    assert not (impl / ".budget-unknown.json").exists()


def test_an_empty_story_marker_still_counts_against_unknown(tmp_path: Path) -> None:
    """An empty marker may hide a story in flight, so its turns still count."""
    impl = tmp_path / "impl"
    impl.mkdir()
    (impl / ".current-story").write_text("", encoding="utf-8")
    _run({"hook_event_name": "Stop", "cwd": str(tmp_path)}, tmp_path, _no_story_env(impl, "25"))
    assert json.loads((impl / ".budget-unknown.json").read_text())["turns"] == 1


def test_a_story_marker_that_is_not_utf8_still_counts_against_unknown(tmp_path: Path) -> None:
    """A marker holding bytes that are not UTF-8 raised out of the hook, which
    exited 1 before it counted the turn, so the ceiling could not see it. It
    counts as an unreadable marker does now."""
    impl = tmp_path / "impl"
    impl.mkdir()
    (impl / ".current-story").write_bytes(b"\xff\xfeS1\n")
    code, out = _run({"hook_event_name": "Stop", "cwd": str(tmp_path)}, tmp_path, _no_story_env(impl, "25"))
    assert code == 0
    assert out is None
    assert json.loads((impl / ".budget-unknown.json").read_text())["turns"] == 1


# --- #186: bad input never ends the hook on an error --------------------------
# Claude Code ignores `onFailure` on Stop, so a budget hook that exits 1 is a
# hook error and nothing more: the stop proceeds, and the turn it should have
# counted is lost. These inputs each raised out of the hook before it counted.


# Where Python stops reading nested JSON depends on the stack from 3.14 on:
# 3.11 to 3.13 raise RecursionError at the recursion limit whatever the stack,
# while the C decoder of 3.14 and later reads on until the C stack nears its
# end, so under `ulimit -s unlimited` it reads an input 100,000 levels deep.
# The hook is started with its stack capped at 8 MB, the usual Linux default,
# so such an input is past what Python reads on every version and machine.
_STACK_CAP = 8 * 1024 * 1024


def _cap_the_stack() -> None:
    """Run in the child before exec: lower its soft stack limit to the cap."""
    soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
    if soft == resource.RLIM_INFINITY or soft > _STACK_CAP:
        resource.setrlimit(resource.RLIMIT_STACK, (_STACK_CAP, hard))


# Windows has no resource module, and its stack size is set in the executable.
_STACK_CAPPED: dict = {"preexec_fn": _cap_the_stack} if resource is not None else {}


def _run_raw(
    stdin: str | bytes, cwd: Path, env_extra: dict, timeout: float | None = None
) -> subprocess.CompletedProcess:
    env = {**os.environ, **env_extra}
    data = stdin.encode("utf-8") if isinstance(stdin, str) else stdin
    return subprocess.run(
        [sys.executable, str(HOOK)],
        input=data,
        cwd=cwd,
        capture_output=True,
        env=env,
        timeout=timeout,
        **_STACK_CAPPED,
    )


def _turns(impl: Path, story: str) -> int:
    return json.loads((impl / f".budget-{story}.json").read_text(encoding="utf-8"))["turns"]


@pytest.mark.parametrize(
    "stdin,shown",
    [
        pytest.param("[1, 2]", "not an object", id="array"),
        pytest.param('"Stop"', "not an object", id="string"),
        pytest.param("7", "not an object", id="number"),
        pytest.param("null", "not an object", id="null"),
        pytest.param("[" * 100_000, "RecursionError", id="nested-past-what-python-reads"),
        pytest.param("{not json", "not JSON", id="not-json"),
        pytest.param(b"\xff\xfe{}", "not UTF-8", id="not-utf8"),
    ],
)
def test_an_event_it_cannot_read_still_counts_the_turn(tmp_path: Path, stdin: str | bytes, shown: str) -> None:
    """The env names the state dir and the story, so the turn is counted
    without the event, and stderr says what was read past."""
    impl = tmp_path / "impl"
    impl.mkdir()
    env = {"ULTRACODE_IMPL_ARTIFACTS": str(impl), "ULTRACODE_STORY_ID": "S1", "ULTRACODE_MAX_TURNS": "25"}
    proc = _run_raw(stdin, tmp_path, env)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == b""
    assert _turns(impl, "S1") == 1
    stderr = proc.stderr.decode("utf-8", "replace")
    assert stderr.startswith("budget_stop: ") and shown in stderr, stderr
    assert "Traceback" not in stderr


def test_an_event_it_cannot_read_with_no_state_dir_exits_zero(tmp_path: Path) -> None:
    """With no event cwd and no ULTRACODE_IMPL_ARTIFACTS there is nowhere to
    count: exit 0, as for any Stop with no state dir."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("ULTRACODE_")}
    proc = subprocess.run([sys.executable, str(HOOK)], input=b"[]", cwd=tmp_path, capture_output=True, env=env)
    assert proc.returncode == 0, proc.stderr
    assert list(tmp_path.iterdir()) == []


def test_a_cwd_that_is_not_a_string_reads_as_no_cwd(tmp_path: Path) -> None:
    impl = tmp_path / "impl"
    impl.mkdir()
    env = {"ULTRACODE_IMPL_ARTIFACTS": str(impl), "ULTRACODE_STORY_ID": "S1"}
    proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": 7}), tmp_path, env)
    assert proc.returncode == 0, proc.stderr
    assert _turns(impl, "S1") == 1


def test_a_story_pointer_holding_a_nul_counts_against_unknown(tmp_path: Path) -> None:
    """No file name holds a NUL byte, so the counter could not be written and
    the hook raised. Such a pointer names no story it can count, so the turn
    counts against `unknown`, as an unreadable pointer's does."""
    impl = tmp_path / "impl"
    impl.mkdir()
    (impl / ".current-story").write_bytes(b"S1\x00x\n")
    proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path)}), tmp_path, _no_story_env(impl, "25"))
    assert proc.returncode == 0, proc.stderr
    assert _turns(impl, "unknown") == 1
    assert "NUL" in proc.stderr.decode("utf-8", "replace")


def test_a_nul_story_at_its_ceiling_still_exits_zero(tmp_path: Path) -> None:
    """The message at the ceiling names the story too."""
    impl = tmp_path / "impl"
    impl.mkdir()
    (impl / ".current-story").write_bytes(b"S1\x00x\n")
    proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path)}), tmp_path, _no_story_env(impl, "1"))
    assert proc.returncode == 0, proc.stderr
    assert sorted(path.name for path in impl.iterdir()) == [".budget-unknown.json", ".current-story"]
    assert "story unknown" in json.loads(proc.stdout)["systemMessage"]


@pytest.mark.parametrize("source", ["pointer", "env"])
@pytest.mark.parametrize(
    "story",
    [
        pytest.param("x/../../../escaped", id="dotdot"),
        pytest.param("/../../escaped-abs", id="leading-slash"),
        pytest.param("1/2", id="slash"),
        pytest.param("x\\..\\..\\..\\escaped", id="backslash"),
    ],
)
def test_a_story_id_holding_a_path_separator_counts_against_unknown(tmp_path: Path, story: str, source: str) -> None:
    """The counter is named after the story id inside the state dir, so an id
    holding a separator named it in another folder: `x/../../../escaped` wrote
    `<project>/escaped.json` (a backslash does so on Windows). Such an id names
    no story it can count, so the turn counts against `unknown`, as a NUL's
    does, and nothing is written anywhere else."""
    project = tmp_path / "proj"
    impl = project / "_bmad-output" / "implementation-artifacts"
    impl.mkdir(parents=True)
    env = _no_story_env(impl, "1")
    if source == "pointer":
        (impl / ".current-story").write_text(story + "\n", encoding="utf-8")
    else:
        env["ULTRACODE_STORY_ID"] = story
    before = set(tmp_path.rglob("*"))
    proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(project)}), project, env)
    assert proc.returncode == 0, proc.stderr
    assert set(tmp_path.rglob("*")) - before == {impl / ".budget-unknown.json"}
    assert _turns(impl, "unknown") == 1
    assert "separator" in proc.stderr.decode("utf-8", "replace")


# A file name holds at most 255 bytes (NAME_MAX on Linux and macOS), and the
# name the hook writes is the counter's, 13 bytes more than the story id:
# `.budget-<id>.json`.
_LONGEST_ID_BYTES = 255 - len(".budget-.json")


@pytest.mark.parametrize("source", ["pointer", "env"])
@pytest.mark.parametrize(
    "story",
    [
        pytest.param("1-1-" + "a" * 246, id="250-bytes"),
        pytest.param("1-1-" + "a" * (_LONGEST_ID_BYTES - 3), id="one-byte-past-the-counter"),
        pytest.param("1-1-" + "é" * 120, id="124-characters-244-bytes"),
    ],
)
def test_a_story_id_too_long_for_a_file_name_counts_against_unknown(tmp_path: Path, story: str, source: str) -> None:
    """The counter is named after the story id, and an id too long for that
    name was never counted: the counter could not be read or written
    (ENAMETOOLONG), and every turn was lost with a note on stderr. Such an id
    names no story it can count, as a NUL's or a separator's does, so the turn
    counts against `unknown`. The length is the file system's, in bytes, not
    in characters."""
    assert len(os.fsencode(f".budget-{story}.json")) > 255
    impl = tmp_path / "impl"
    impl.mkdir()
    env = _no_story_env(impl, "1")
    if source == "pointer":
        (impl / ".current-story").write_text(story + "\n", encoding="utf-8")
    else:
        env["ULTRACODE_STORY_ID"] = story
    proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path)}), tmp_path, env)
    assert proc.returncode == 0, proc.stderr
    assert _turns(impl, "unknown") == 1
    assert "systemMessage" in json.loads(proc.stdout)
    assert "too long for a file name" in proc.stderr.decode("utf-8", "replace")


@pytest.mark.skipif(
    sys.platform == "win32", reason="a 255-character name passes the 260-character path limit Windows may keep"
)
def test_the_longest_story_id_a_counter_name_holds_counts_as_itself(tmp_path: Path) -> None:
    """The twin at the bound: an id whose counter's name is 255 bytes long is
    counted against itself."""
    story = "1-1-" + "a" * (_LONGEST_ID_BYTES - 4)
    assert len(os.fsencode(f".budget-{story}.json")) == 255
    impl = tmp_path / "impl"
    impl.mkdir()
    env = {**_no_story_env(impl, "1"), "ULTRACODE_STORY_ID": story}
    proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path)}), tmp_path, env)
    assert proc.returncode == 0, proc.stderr
    assert _turns(impl, story) == 1
    assert not (impl / ".budget-unknown.json").exists()


# The whole path has a limit too: PATH_MAX bytes on Linux and macOS, NUL
# included, so the longest path the system takes is one byte shorter.


def _longest_path(base: Path) -> int:
    """The longest path, in bytes, the system takes under base, or a skip."""
    if sys.platform == "win32" or not hasattr(os, "pathconf"):
        pytest.skip("builds a path at PATH_MAX, which this check reads on Linux and macOS")
    try:
        path_max = os.pathconf(base, "PC_PATH_MAX")
    except (OSError, ValueError) as exc:
        pytest.skip(f"this system does not say its PATH_MAX: {exc}")
    if not 512 <= path_max <= 65536 or len(os.fsencode(str(base))) > path_max // 2:
        pytest.skip(f"PATH_MAX {path_max} leaves no room to build a path at it under {base}")
    return path_max - 1


def _folder_of_length(base: Path, length: int) -> Path:
    """A new folder under base whose path is `length` bytes long, made of
    ASCII names of at most 200 bytes each."""
    folder, need = base, length - len(os.fsencode(str(base)))
    assert need >= 2
    while need:
        size = min(200, need - 1)
        if need - (size + 1) == 1:  # leave no single byte that no name can fill
            size -= 1
        folder, need = folder / ("d" * size), need - size - 1
    folder.mkdir(parents=True)
    assert len(os.fsencode(str(folder))) == length
    return folder


_ID_100_BYTES = "1-1-" + "a" * 96


def test_a_story_whose_counter_path_is_too_long_counts_against_unknown(tmp_path: Path) -> None:
    """The counter's path would pass the system's longest path by one byte, so
    it could not be read or written. The turn counts against `unknown`, whose
    counter fits, and stderr says why."""
    longest = _longest_path(tmp_path)
    impl = _folder_of_length(tmp_path, longest + 1 - len(f"/.budget-{_ID_100_BYTES}.json"))
    assert len(os.fsencode(str(impl / f".budget-{_ID_100_BYTES}.json"))) == longest + 1
    env = {**_no_story_env(impl, "1"), "ULTRACODE_STORY_ID": _ID_100_BYTES}
    proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path)}), tmp_path, env)
    assert proc.returncode == 0, proc.stderr
    assert sorted(path.name for path in impl.iterdir()) == [".budget-unknown.json"]
    assert _turns(impl, "unknown") == 1
    assert "story unknown" in json.loads(proc.stdout)["systemMessage"]
    assert "longest path" in proc.stderr.decode("utf-8", "replace")


def test_a_story_whose_counter_path_is_the_longest_counts_as_itself(tmp_path: Path) -> None:
    """The twin at the bound: a counter path of exactly the longest length the
    system takes is counted against its story."""
    longest = _longest_path(tmp_path)
    impl = _folder_of_length(tmp_path, longest - len(f"/.budget-{_ID_100_BYTES}.json"))
    env = {**_no_story_env(impl, "1"), "ULTRACODE_STORY_ID": _ID_100_BYTES}
    proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path)}), tmp_path, env)
    assert proc.returncode == 0, proc.stderr
    assert sorted(path.name for path in impl.iterdir()) == [f".budget-{_ID_100_BYTES}.json"]
    assert _turns(impl, _ID_100_BYTES) == 1
    assert proc.stderr == b""


def test_a_short_story_near_the_longest_path_is_still_counted(tmp_path: Path) -> None:
    """A short story id leaves its counter's name shorter than the new file a
    write goes through (`.budget-<pid>-<hex>.tmp`), so near the longest path
    that new file cannot be made while the name fits. The hook then writes the
    counter in place, and the turn still lands."""
    longest = _longest_path(tmp_path)
    impl = _folder_of_length(tmp_path, longest - len("/.budget-S1.json"))
    env = {**_no_story_env(impl, "1"), "ULTRACODE_STORY_ID": "S1"}
    proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path)}), tmp_path, env)
    assert proc.returncode == 0, proc.stderr
    assert sorted(path.name for path in impl.iterdir()) == [".budget-S1.json"]
    assert _turns(impl, "S1") == 1
    assert "systemMessage" in json.loads(proc.stdout)
    assert proc.stderr == b""


@pytest.mark.skipif(sys.platform == "win32", reason="passes bytes that are not UTF-8 through the environment, as POSIX can")
def test_a_story_id_holding_bytes_that_are_not_utf8_counts_against_unknown(tmp_path: Path) -> None:
    """An ULTRACODE_STORY_ID holding a byte that is not UTF-8 names no story.
    It counts against `unknown`, as a `.current-story` that is not UTF-8
    does."""
    impl = tmp_path / "impl"
    impl.mkdir()
    env = {**_no_story_env(impl, "1"), "ULTRACODE_STORY_ID": os.fsdecode(b"story-\xff")}
    proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path)}), tmp_path, env)
    assert proc.returncode == 0, proc.stderr
    assert sorted(os.listdir(impl)) == [".budget-unknown.json"]
    assert _turns(impl, "unknown") == 1
    assert "story unknown" in json.loads(proc.stdout)["systemMessage"]
    assert "not UTF-8" in proc.stderr.decode("utf-8", "replace")


# --- A link or a special file at the counter's name ---------------------------
# The hook read and wrote its counter by name, following a symlink there, so
# one to a file outside the state dir had that file's contents replaced (by
# `{"turns": 1}`), and a FIFO there kept it waiting until Claude Code's hook
# timeout, with the turn uncounted. It reads and writes neither through such a
# name now.


def _make_special(kind: str, at: Path, target: Path) -> None:
    """Put a symlink to target, a FIFO or a folder at `at`, or skip where the
    system cannot make one."""
    if kind == "symlink":
        try:
            os.symlink(target, at)
        except (OSError, NotImplementedError) as exc:
            pytest.skip(f"cannot create a symlink here: {exc}")
    elif kind == "fifo":
        if not hasattr(os, "mkfifo"):
            pytest.skip("this system has no FIFOs")
        os.mkfifo(at)
    else:
        at.mkdir()


def _is_kind(kind: str, path: Path) -> bool:
    if kind == "symlink":
        return path.is_symlink()
    if kind == "fifo":
        return path.is_fifo()
    return path.is_dir() and not path.is_symlink()


_SPECIAL_KINDS = pytest.mark.parametrize("kind", ["symlink", "fifo", "folder"])


@pytest.fixture
def victim(tmp_path: Path) -> Path:
    """A file outside the state dir that a link at a name in it points to: its
    contents must survive the hook."""
    path = tmp_path / "outside" / "victim.txt"
    path.parent.mkdir()
    path.write_text("keep me\nline 2\n", encoding="utf-8")
    return path


def _leftovers(impl: Path) -> list[str]:
    """Temporary files the hook left in the state dir."""
    return sorted(path.name for path in impl.iterdir() if path.name.endswith(".tmp"))


@_SPECIAL_KINDS
def test_a_counter_name_holding_a_link_or_a_special_file_counts_against_unknown(
    tmp_path: Path, victim: Path, kind: str
) -> None:
    """The counter's name holds a symlink, a FIFO or a folder: the hook reads
    nothing through it and writes nothing through it, leaves it as it is, and
    counts the turn against `unknown`, as for a story id that names no counter
    it can use. stderr says why. It never waits on the FIFO."""
    project = tmp_path / "proj"
    impl = project / "_bmad-output" / "implementation-artifacts"
    impl.mkdir(parents=True)
    (impl / ".current-story").write_text("1-1-login\n", encoding="utf-8")
    counter = impl / ".budget-1-1-login.json"
    _make_special(kind, counter, victim)
    event = json.dumps({"hook_event_name": "Stop", "cwd": str(project)})
    proc = _run_raw(event, project, _no_story_env(impl, "1"), timeout=60)
    assert proc.returncode == 0, proc.stderr
    assert victim.read_text(encoding="utf-8") == "keep me\nline 2\n"
    assert _is_kind(kind, counter)
    assert _turns(impl, "unknown") == 1
    assert "story unknown" in json.loads(proc.stdout)["systemMessage"]
    stderr = proc.stderr.decode("utf-8", "replace")
    assert ".budget-1-1-login.json is a symlink or not a regular file" in stderr, stderr
    assert "against unknown" in stderr
    assert _leftovers(impl) == []


@pytest.mark.parametrize("kind", ["file", "symlink", "fifo", "folder"])
def test_a_marker_an_earlier_release_left_is_not_touched(tmp_path: Path, victim: Path, kind: str) -> None:
    """Releases before 9.0.0 wrote `.escalation-<story>.md` at the ceiling. The
    hook writes no such file, and leaves one it finds, or whatever else holds
    that name, as it is, and says nothing of it."""
    impl = tmp_path / "impl"
    impl.mkdir()
    marker = impl / ".escalation-S1.md"
    if kind == "file":
        marker.write_text("an older marker\n", encoding="utf-8")
    else:
        _make_special(kind, marker, victim)
    before = os.lstat(marker)
    env = {"ULTRACODE_IMPL_ARTIFACTS": str(impl), "ULTRACODE_STORY_ID": "S1", "ULTRACODE_MAX_TURNS": "1"}
    proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path)}), tmp_path, env, timeout=60)
    assert proc.returncode == 0 and proc.stderr == b"", proc.stderr
    after = os.lstat(marker)
    assert (after.st_ino, after.st_mode, after.st_mtime_ns) == (before.st_ino, before.st_mode, before.st_mtime_ns)
    assert victim.read_text(encoding="utf-8") == "keep me\nline 2\n"
    assert _turns(impl, "S1") == 1
    assert "systemMessage" in json.loads(proc.stdout)
    assert _leftovers(impl) == []


def test_a_link_at_unknowns_counter_too_leaves_the_turn_uncounted(tmp_path: Path, victim: Path) -> None:
    """When `unknown`'s counter name holds a link as well, there is no counter
    left to count against: the hook writes nothing, says so, and exits 0."""
    impl = tmp_path / "impl"
    impl.mkdir()
    _make_special("symlink", impl / ".budget-S1.json", victim)
    _make_special("symlink", impl / ".budget-unknown.json", victim)
    env = {"ULTRACODE_IMPL_ARTIFACTS": str(impl), "ULTRACODE_STORY_ID": "S1", "ULTRACODE_MAX_TURNS": "1"}
    proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path)}), tmp_path, env, timeout=60)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == b""
    assert victim.read_text(encoding="utf-8") == "keep me\nline 2\n"
    assert sorted(path.name for path in impl.iterdir()) == [".budget-S1.json", ".budget-unknown.json"]
    assert "this turn is not counted" in proc.stderr.decode("utf-8", "replace")


@pytest.mark.skipif(
    not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "mkfifo"), reason="needs O_NOFOLLOW and FIFOs (POSIX)"
)
def test_a_link_or_a_fifo_put_at_the_name_after_the_look_is_not_read_through(tmp_path: Path, victim: Path) -> None:
    """The hook looks at what a name holds before it opens it, and a link or
    a FIFO could be put there in between. The open itself follows no link at
    the name and does not wait on a FIFO, the type check after it refuses
    anything but a regular file, and a write goes through a new file renamed
    onto the name, which replaces a link there rather than writing through
    it."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("ucg_budget_stop_under_test", HOOK)
    hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hook)
    link = tmp_path / "link.json"
    os.symlink(victim, link)
    with pytest.raises(OSError):
        hook._read_text(link)
    fifo = tmp_path / "fifo.json"
    os.mkfifo(fifo)
    with pytest.raises(hook._NotRegular):
        hook._read_text(fifo)
    assert hook._load_state(link) == {"turns": 0}
    hook._write_text(link, '{"turns": 1}')
    assert not link.is_symlink()
    assert link.read_text(encoding="utf-8") == '{"turns": 1}'
    assert victim.read_text(encoding="utf-8") == "keep me\nline 2\n"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["fifo.json", "link.json", "outside"]


def test_a_counter_is_replaced_whole_and_leaves_no_temporary_file(tmp_path: Path) -> None:
    """The positive twin: a regular counter is read and rewritten through a
    temporary file renamed onto its name, which leaves nothing behind."""
    impl = tmp_path / "impl"
    impl.mkdir()
    (impl / ".budget-S1.json").write_text(json.dumps({"turns": 4}), encoding="utf-8")
    env = {"ULTRACODE_IMPL_ARTIFACTS": str(impl), "ULTRACODE_STORY_ID": "S1", "ULTRACODE_MAX_TURNS": "5"}
    proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path)}), tmp_path, env, timeout=60)
    assert proc.returncode == 0, proc.stderr
    assert _turns(impl, "S1") == 5
    assert sorted(path.name for path in impl.iterdir()) == [".budget-S1.json"]


# A state dir the hook may change files in but not add names to (mode 555)
# leaves no room for the new file a write goes through. Root and Windows
# ignore that mode, so these run elsewhere.
_NO_NEW_NAMES = pytest.mark.skipif(
    sys.platform == "win32" or not hasattr(os, "geteuid") or os.geteuid() == 0,
    reason="needs a folder whose mode refuses new names, which root and Windows do not honour",
)


@contextlib.contextmanager
def _refusing_new_names(folder: Path):
    folder.chmod(0o555)
    try:
        yield
    finally:
        folder.chmod(0o755)


@_NO_NEW_NAMES
def test_a_counter_in_a_folder_that_refuses_new_names_is_written_in_place(tmp_path: Path) -> None:
    """No new file can be made in the state dir to rename onto the counter's
    name, so the hook writes into the regular counter already there, as
    v4.0.0 did. The turn is counted."""
    impl = tmp_path / "impl"
    impl.mkdir()
    (impl / ".budget-S1.json").write_text(json.dumps({"turns": 3}), encoding="utf-8")
    env = {"ULTRACODE_IMPL_ARTIFACTS": str(impl), "ULTRACODE_STORY_ID": "S1", "ULTRACODE_MAX_TURNS": "4"}
    with _refusing_new_names(impl):
        proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path)}), tmp_path, env, timeout=60)
    assert proc.returncode == 0, proc.stderr
    assert proc.stderr == b""
    assert _turns(impl, "S1") == 4
    assert "systemMessage" in json.loads(proc.stdout)
    assert sorted(path.name for path in impl.iterdir()) == [".budget-S1.json"]


@_NO_NEW_NAMES
def test_a_hard_link_at_the_counter_in_such_a_folder_is_not_written_through(tmp_path: Path, victim: Path) -> None:
    """The safety twin: written in place, a counter that another name links
    to (a hard link to a file outside the state dir) is refused, so the file
    outside keeps its contents and the turn goes uncounted, said on stderr."""
    impl = tmp_path / "impl"
    impl.mkdir()
    os.link(victim, impl / ".budget-S1.json")
    env = {"ULTRACODE_IMPL_ARTIFACTS": str(impl), "ULTRACODE_STORY_ID": "S1", "ULTRACODE_MAX_TURNS": "25"}
    with _refusing_new_names(impl):
        proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path)}), tmp_path, env, timeout=60)
    assert proc.returncode == 0, proc.stderr
    assert victim.read_text(encoding="utf-8") == "keep me\nline 2\n"
    assert "could not write .budget-S1.json" in proc.stderr.decode("utf-8", "replace")


def _load_hook():
    import importlib.util

    spec = importlib.util.spec_from_file_location("ucg_budget_stop_in_place", HOOK)
    hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hook)
    return hook


@pytest.mark.skipif(
    not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "mkfifo"), reason="needs O_NOFOLLOW and FIFOs (POSIX)"
)
def test_a_write_in_place_follows_no_link_and_waits_on_no_fifo(tmp_path: Path, victim: Path) -> None:
    """The in-place write opens the name as the counter's read does: it
    follows no symlink there and does not wait on a FIFO, and it writes only
    into a regular file no other name links to, truncating it first. A name
    with nothing at it gets a new file."""
    hook = _load_hook()
    link = tmp_path / "link.json"
    os.symlink(victim, link)
    with pytest.raises(OSError):
        hook._write_in_place(link, b'{"turns": 1}')
    fifo = tmp_path / "fifo.json"
    os.mkfifo(fifo)
    with pytest.raises((OSError, hook._NotRegular)):
        hook._write_in_place(fifo, b'{"turns": 1}')
    hard = tmp_path / "hard.json"
    os.link(victim, hard)
    with pytest.raises(hook._NotRegular):
        hook._write_in_place(hard, b'{"turns": 1}')
    assert victim.read_text(encoding="utf-8") == "keep me\nline 2\n"
    assert link.is_symlink() and fifo.is_fifo()

    regular = tmp_path / "regular.json"
    regular.write_text('{"turns": 12}', encoding="utf-8")
    hook._write_in_place(regular, b'{"turns": 3}')
    assert regular.read_text(encoding="utf-8") == '{"turns": 3}'
    new = tmp_path / "new.json"
    hook._write_in_place(new, b'{"turns": 1}')
    assert new.read_text(encoding="utf-8") == '{"turns": 1}'


@pytest.mark.parametrize(
    "state",
    [
        pytest.param("[3]", id="array"),
        pytest.param("[" * 100_000, id="nested-past-what-python-reads"),
        pytest.param('{"turns": 1e999}', id="infinite"),
        pytest.param('{"turns": null}', id="null"),
    ],
)
def test_a_counter_it_cannot_read_restarts_as_an_unparseable_one_does(tmp_path: Path, state: str) -> None:
    impl = tmp_path / "impl"
    impl.mkdir()
    (impl / ".budget-S1.json").write_text(state, encoding="utf-8")
    env = {"ULTRACODE_IMPL_ARTIFACTS": str(impl), "ULTRACODE_STORY_ID": "S1"}
    proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path)}), tmp_path, env)
    assert proc.returncode == 0, proc.stderr
    assert _turns(impl, "S1") == 1


def test_the_docstring_says_bad_input_never_ends_the_hook() -> None:
    doc = " ".join(ast.get_docstring(ast.parse(HOOK.read_text(encoding="utf-8"))).split())
    assert "Claude Code ignores `onFailure` on Stop" in doc
    assert "exits 0 whatever it is given" in doc


def test_token_env_vars_are_inert(tmp_path: Path) -> None:
    """A conductor that still injects the old token vars changes nothing.

    Same drive as the pre-deprecation token-overrun case: a budget of 100 with
    150 spent this turn, well under the turn ceiling. The hook must ignore both
    vars, stay silent, and write its counter alone."""
    impl = tmp_path / "impl"
    impl.mkdir()
    code, out = _run(
        {"hook_event_name": "Stop", "cwd": str(tmp_path)},
        tmp_path,
        {
            "ULTRACODE_IMPL_ARTIFACTS": str(impl),
            "ULTRACODE_STORY_ID": "S2",
            "ULTRACODE_MAX_TURNS": "999",
            "ULTRACODE_TOKEN_BUDGET": "100",
            "ULTRACODE_TURN_TOKENS": "150",
        },
    )
    assert code == 0
    assert out is None
    assert sorted(path.name for path in impl.iterdir()) == [".budget-S2.json"]
    # positive control: the hook did run and did count the turn
    assert json.loads((impl / ".budget-S2.json").read_text())["turns"] == 1


def test_token_accumulation_removed_from_hook_source() -> None:
    """No token path remains in the hook, live or dormant."""
    src = HOOK.read_text(encoding="utf-8")
    assert "ULTRACODE_TURN_TOKENS" not in src
    assert "ULTRACODE_TOKEN_BUDGET" not in src
    assert "DEFAULT_TOKEN_BUDGET" not in src
    assert re.search(r"""\[\s*["']tokens["']\s*\]\s*\+=""", src) is None
    # positive control: this really is the hook source, not an empty read
    assert "ULTRACODE_MAX_TURNS" in src and 'state["turns"] += 1' in src


def test_hook_docstring_documents_turns_only_bound() -> None:
    """The module docstring says the count is a record and claims no bound."""
    doc = " ".join((ast.get_docstring(ast.parse(HOOK.read_text(encoding="utf-8"))) or "").split())
    assert doc, "the hook must keep its module docstring"

    assert "The count is a record: the heartbeat and the run report show it, and no story stops, splits or escalates on it." in doc
    assert "It writes the counter and no other file: no marker, no escalation and no metrics." in doc
    assert "max_turns_per_story" in doc
    assert "advisory" in doc and "never blocks" in doc
    # the one clause that ends a session on a count is an operator's own
    assert "…or stop after N turns\" clause ends a session on a count only inside a /goal condition an operator started" in doc

    # and it must not re-advertise a ceiling this layer cannot enforce
    assert "token" not in doc.lower()
    assert "re-loop budget" not in doc and "bounded by" not in doc


def test_stage_references_drop_token_budget_ceiling() -> None:
    """No stage file interpolates the deprecated key as an enforceable ceiling."""
    for stage in _STAGES:
        text = _stage_text(stage)
        assert "story_token_budget" not in text, (
            f"{stage}.md still interpolates a token ceiling that cannot fire"
        )
        # positive control: a real read of a real stage file, not empty text
        assert "{workflow.max_turns_per_story}" in text, (
            f"{stage}.md must still name the turn budget that replaced it"
        )

    step5 = _preflight_step5(_stage_text("preflight"))
    assert "ULTRACODE_TOKEN_BUDGET" not in step5, (
        "preflight must not inject a token budget into the hook env"
    )
    assert "1_500_000" not in step5, (
        "and must not re-advertise the ceiling via the fallback literal"
    )
    # positive control on the slice itself
    assert "ULTRACODE_MAX_TURNS='{workflow.max_turns_per_story}'" in step5

    # no route turns a re-loop into an escalation on the count: turns are a record
    gate = _stage_text("gate")
    assert "treat it as `escalate` instead" not in gate
    assert "If the re-loop would exceed" not in gate


def test_story_token_budget_deprecated_in_place() -> None:
    """The key stays accepted and no-op, and the contract surfaces say so."""
    customize = _CUSTOMIZE.read_text(encoding="utf-8")
    assert re.search(r"^story_token_budget\s*=\s*1500000\s*$", customize, re.M), (
        "removing or renaming the key is a contract break; it stays assigned"
    )
    lines = customize.splitlines()
    idx = next(i for i, l in enumerate(lines) if l.startswith("story_token_budget"))
    preceding = []
    while idx > 0 and lines[idx - 1].lstrip().startswith("#"):
        idx -= 1
        preceding.insert(0, lines[idx])
    comment = "\n".join(preceding)
    assert "DEPRECATED" in comment and "max_turns_per_story" in comment, (
        "the shipped key must carry a deprecation comment pointing at its replacement"
    )

    stability = _STABILITY.read_text(encoding="utf-8")
    workflow_section = stability[stability.index("### The `[workflow]` customize.toml keys"):]
    workflow_section = workflow_section[: workflow_section.index("\n### ")]
    assert "`story_token_budget`" in workflow_section, (
        "the key stays enumerated in the supported override surface"
    )
    assert "deprecated" in workflow_section.lower()
    assert "no-op" in workflow_section.lower()

    # The note must be IN the changelog, not necessarily under [Unreleased].
    # It shipped in 1.0.0 and now sits under that release, which is where a
    # reader looks for what 1.0.0 deprecated. Asserting [Unreleased] only held
    # while that block was never drained between releases - the entry had simply
    # never been filed to the version it went out in.
    changelog = _CHANGELOG.read_text(encoding="utf-8")
    assert "### Deprecated" in changelog, (
        "a [workflow] key gets a deprecation note in the changelog before changing"
    )
    # More than one release can carry a "### Deprecated" section (the --parallel
    # retirement added one), so scan them all for THE story_token_budget note,
    # which names its replacement.
    sections = []
    idx = 0
    while (idx := changelog.find("### Deprecated", idx)) != -1:
        nxt = changelog.find("\n### ", idx + 1)
        sections.append(changelog[idx:] if nxt == -1 else changelog[idx:nxt])
        idx += 1
    assert any(
        "story_token_budget" in s and "max_turns_per_story" in s for s in sections
    ), "no Deprecated section names story_token_budget with its replacement"


def test_a_stop_waiting_on_background_work_still_counts(tmp_path: Path) -> None:
    """The count is responses: a Stop that ends a wait counts like any other.

    The hook cannot tell an acknowledgement from work (its input has no tool
    calls), so it must not skip a Stop because work is still in flight or the
    final text is short: that would let a story that keeps a task running spend
    responses the ceiling never sees."""
    env = {"ULTRACODE_IMPL_ARTIFACTS": str(tmp_path), "ULTRACODE_STORY_ID": "s1", "ULTRACODE_MAX_TURNS": "25"}
    waiting = {
        "hook_event_name": "Stop",
        "cwd": str(tmp_path),
        "stop_hook_active": False,
        "last_assistant_message": "The sweep is still running.",
        "background_tasks": [{"id": "t1", "type": "shell", "status": "running", "description": "full sweep"}],
        "session_crons": [],
    }
    for n, event in enumerate(
        (waiting, {**waiting, "last_assistant_message": ""}, {**waiting, "background_tasks": []}), start=1
    ):
        code, out = _run(event, tmp_path, env)
        assert code == 0 and out is None
        assert json.loads((tmp_path / ".budget-s1.json").read_text())["turns"] == n


def test_hook_docstring_says_why_a_waiting_stop_counts() -> None:
    doc = ast.get_docstring(ast.parse(HOOK.read_text(encoding="utf-8"))) or ""
    lower = " ".join(doc.lower().split())
    assert "only acknowledged a background task's notification" in lower
    assert "cannot tell waiting from work" in lower


# --- Stop event read as UTF-8 whatever the locale -------------------------------
# Claude Code writes a hook's input as UTF-8, every character past ASCII left
# raw. Below Python 3.15 the hook read stdin as text in the locale's codec (on
# Windows, the ANSI code page): an event that codec could not decode read as
# no event, with no cwd, and an event it did decode read garbled, so a folder
# named past ASCII in its cwd named another folder. Where no state dir is
# injected, either lost the turn. The hook reads stdin as bytes and decodes
# them as UTF-8 now, and reads input that is not UTF-8 as no event, saying so.

_PAST_ASCII = [
    pytest.param("\u201d", id="right-double-quote"),
    pytest.param("\u2019", id="right-single-quote"),
    pytest.param("\u2014", id="em-dash"),
    pytest.param("\u4fee\u590d", id="cjk-word"),
    pytest.param("\U0001f600", id="emoji"),
]

# The UTF-8 locale every case starts from, and the two stdin codecs that are
# not UTF-8: cp1252 (a Western Windows' ANSI code page) set for stdio alone,
# so the filesystem encoding stays UTF-8, and GB18030 set through the locale.
_UTF8_LOCALE = {"LC_ALL": "C.UTF-8", "LANG": "C.UTF-8"}
# A stdin codec that is not UTF-8 while file names stay UTF-8: under a locale
# whose codec is not UTF-8, below Python 3.15, the hook counts no turn and
# reads nothing (test_hook_input_and_locale.py).
_NOT_UTF8_STDIN = [
    pytest.param({"PYTHONIOENCODING": "cp1252"}, "cp1252", id="cp1252-stdin"),
]


def _locale_env(tmp_path: Path, extra: dict[str, str]) -> dict[str, str]:
    """The host environment with no locale, stdio codec or ULTRACODE_* value
    of its own, a stand-in home, Claude config folder and state root under
    tmp_path, the UTF-8 locale, then extra."""
    env = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith(("LC_", "LANG", "PYTHONIOENCODING", "PYTHONUTF8", "ULTRACODE_"))
    }
    for name in ("home", "claude", "state"):
        (tmp_path / f"stand-in-{name}").mkdir(exist_ok=True)
    env.update(
        HOME=str(tmp_path / "stand-in-home"),
        CLAUDE_CONFIG_DIR=str(tmp_path / "stand-in-claude"),
        ULTRACODE_STATE_ROOT=str(tmp_path / "stand-in-state"),
    )
    return {**env, **_UTF8_LOCALE, **extra}


def _skip_unless_stdin_codec(env: dict[str, str], codec: str) -> str:
    """Skip where this Python does not read a piped stdin with codec under env
    (a locale that is not installed, or Python 3.15's UTF-8 mode); return the
    filesystem encoding it runs with, as the codecs module names it."""
    probe = subprocess.run(
        [
            sys.executable,
            "-c",
            "import codecs, sys; print(codecs.lookup(sys.stdin.encoding).name, "
            "codecs.lookup(sys.getfilesystemencoding()).name)",
        ],
        input="",
        env=env,
        capture_output=True,
        text=True,
    )
    words = probe.stdout.split()
    if len(words) != 2 or words[0] != codec:
        pytest.skip(f"stdin reads as {words[0] if words else 'nothing'} here, not {codec}")
    return words[1]


def _story_project(folder: Path) -> Path:
    """A project at folder whose story pointer names S1; its state dir."""
    impl = folder / "_bmad-output" / "implementation-artifacts"
    impl.mkdir(parents=True)
    (impl / ".current-story").write_text("S1\n", encoding="utf-8")
    return impl


def _stop_proc(event: dict, cwd: Path, env: dict[str, str]) -> subprocess.CompletedProcess:
    """Run the hook on event, written as Claude Code writes it: UTF-8, every
    character past ASCII left raw."""
    data = json.dumps(event, ensure_ascii=False).encode("utf-8")
    return subprocess.run([sys.executable, str(HOOK)], input=data, cwd=cwd, capture_output=True, env=env)


@pytest.mark.parametrize("codec_env,codec", _NOT_UTF8_STDIN)
@pytest.mark.parametrize("text", _PAST_ASCII)
def test_a_stop_event_holding_text_past_ascii_counts_the_turn_whatever_the_stdin_codec(
    tmp_path: Path, text: str, codec_env: dict[str, str], codec: str
) -> None:
    """With no state dir injected, the hook finds the story through the
    event's cwd. An event holding the text in its last message counts the
    turn under a stdin codec that is not UTF-8, as under UTF-8, and nothing
    is said on stderr."""
    env = _locale_env(tmp_path, codec_env)
    _skip_unless_stdin_codec(env, codec)
    project = tmp_path / "project"
    impl = _story_project(project)
    event = {"hook_event_name": "Stop", "cwd": str(project), "last_assistant_message": f"Fixed the {text} case."}
    for turns, run_env in enumerate((_locale_env(tmp_path, {}), env), start=1):
        proc = _stop_proc(event, tmp_path, run_env)
        assert proc.returncode == 0 and proc.stdout == b""
        assert proc.stderr == b"", proc.stderr.decode("utf-8", "replace")
        assert _turns(impl, "S1") == turns


@pytest.mark.parametrize("text", _PAST_ASCII)
def test_a_stop_event_cwd_holding_text_past_ascii_is_read_as_written(tmp_path: Path, text: str) -> None:
    """A project whose folder name holds the text has its turn counted with
    stdin read as cp1252. Read in that codec, the name either did not decode,
    and the event read as none, or decoded as other text, naming a folder
    with no story pointer: the turn went uncounted either way. cp1252 is set
    for stdio alone, so the filesystem encoding stays UTF-8 and the folder's
    name is spelled as written."""
    env = _locale_env(tmp_path, {"PYTHONIOENCODING": "cp1252"})
    if _skip_unless_stdin_codec(env, "cp1252") != "utf-8":
        pytest.skip("the filesystem encoding is not UTF-8 here")
    project = tmp_path / f"project-{text}"
    impl = _story_project(project)
    proc = _stop_proc({"hook_event_name": "Stop", "cwd": str(project)}, tmp_path, env)
    assert proc.returncode == 0, proc.stderr
    assert _turns(impl, "S1") == 1


@pytest.mark.parametrize("codec_env,codec", [pytest.param({}, "utf-8", id="utf8-locale"), *_NOT_UTF8_STDIN])
def test_a_stop_event_that_is_not_utf8_reads_as_no_event_and_says_so(
    tmp_path: Path, codec_env: dict[str, str], codec: str
) -> None:
    """Input that is not UTF-8 reads as no event, whatever codec stdin would
    have read it with, and stderr names the first byte that is not; the
    injected values still name the state dir and the story, so the turn
    counts."""
    env = _locale_env(tmp_path, codec_env)
    _skip_unless_stdin_codec(env, codec)
    impl = tmp_path / "impl"
    impl.mkdir()
    env.update(ULTRACODE_IMPL_ARTIFACTS=str(impl), ULTRACODE_STORY_ID="S1", ULTRACODE_MAX_TURNS="25")
    data = b'{"hook_event_name": "Stop", "cwd": "\xff"}'
    proc = subprocess.run([sys.executable, str(HOOK)], input=data, cwd=tmp_path, capture_output=True, env=env)
    assert proc.returncode == 0 and proc.stdout == b""
    assert _turns(impl, "S1") == 1
    assert proc.stderr.decode("utf-8", "replace").splitlines() == [
        "budget_stop: the Stop event is not UTF-8, which Claude Code always writes (byte 0xff at offset 36); "
        "reading it as no event"
    ]


@pytest.mark.parametrize("codec", ["cp1252", "gb18030", "gbk", "big5", "euc_jp"])
def test_the_stop_event_reader_decodes_utf8_whatever_the_stream_codec(monkeypatch, tmp_path: Path, codec: str) -> None:
    """In-process, so it runs where no such locale is installed: the event
    reader, given a stdin whose text codec is not UTF-8, reads the event
    Claude Code wrote, each text past ASCII included, as the event it is."""
    import importlib.util
    import io

    spec = importlib.util.spec_from_file_location("ucg_budget_stop_utf8_input", HOOK)
    hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hook)
    event = {
        "hook_event_name": "Stop",
        "cwd": str(tmp_path / "\u4fee\u590d"),
        "last_assistant_message": "".join(param.values[0] for param in _PAST_ASCII),
    }
    data = json.dumps(event, ensure_ascii=False).encode("utf-8")
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(data), encoding=codec))
    assert hook._read_event() == event


# --- Armed in the kernel start form: a run's turns alone -------------------------
# The segment launch arms the hook as `<start path> -I -S -B <hook> <common dir>`.
# There it takes its folder and its ceiling from the segment record, and books a
# turn only in a session that belongs to an open run. Each case below launches a
# segment on the shared launch fixture, records runs as the kernel writes them
# (run_history.py) and starts the hook by the very command the launch armed.

_STORY = "61-1-sample-story"
_RUN_SESSION = "sample-run-session"
_OTHER_SESSION = "sample-other-session"
_HOOK_INPUTS = _SKILL_ROOT / "assets" / "seeded" / "hook-inputs"
_PROBES = Path(__file__).resolve().parent / "fixtures" / "probes"
# The two Stop-input records, and the folder of each one's hook inputs.
_STOP_INPUTS = {"interactive": "stop-input-interactive", "floor": "stop-input-floor-version"}


def _run_records():
    if str(Path(__file__).resolve().parent) not in sys.path:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
    import run_history

    return run_history


def _state_folder(folder: Path, story: str | None = _STORY) -> Path:
    """An artifacts folder whose story pointer names `story`; with no pointer for None."""
    folder.mkdir(parents=True, exist_ok=True)
    if story is not None:
        (folder / ".current-story").write_text(story + "\n", encoding="utf-8")
    return folder


def _booked(folder: Path) -> dict[str, int]:
    """The turns each counter in `folder` holds, by its file's name."""
    return {path.name: json.loads(path.read_text(encoding="utf-8"))["turns"] for path in sorted(folder.glob(".budget-*"))}


def _armed_items(settings: dict) -> list[tuple[str, dict]]:
    """Each hook item of `settings` that names the Stop hook, with the event it stands under."""
    return [
        (event, item)
        for event, groups in (settings.get("hooks") or {}).items()
        for group in groups
        for item in group.get("hooks") or ()
        if "budget_stop.py" in str(item.get("command"))
    ]


class _Launched:
    """The launch fixture's repository after a segment launch that recorded `values`, and the Stop hook it armed."""

    def __init__(self, fixture, monkeypatch, values: dict | None):
        done = fixture.run(args=("--workflow-values", json.dumps(values)) if values is not None else ())
        assert done.returncode == 0, done.stderr
        self.fixture, self.repo = fixture, fixture.repo
        self.segment = json.loads(done.stdout)["launch"]["segment"]
        self.settings = json.loads((fixture.repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
        self.command = _armed_items(self.settings)[0][1]["command"]
        monkeypatch.setenv("ULTRACODE_STATE_ROOT", fixture.env["ULTRACODE_STATE_ROOT"])
        self.runs = _run_records().Runs(fixture.home, fixture.repo)
        self.segment_record = _run_records().library().record_path(
            "segment-record", self.runs.common_dir, segment_id=self.segment, name="segment"
        )
        self.state_root = self.segment_record.parents[2]

    def record_values(self, values: object) -> None:
        """A later entry of the segment record that holds `values`."""
        self.record_entry({"entry": "workflow-values", "workflow_values": values})

    def record_entry(self, entry: dict) -> None:
        """`entry` as a later entry of the segment record."""
        self.runs._append(self.segment_record, entry)

    def stop(self, event: dict | bytes, pid: object = None, hook: Path = HOOK, **env: str) -> subprocess.CompletedProcess:
        """Start the armed command as Claude Code does, through a shell, on `event`, CLAUDE_PID naming `pid`: with the
        shipped hook, or with `hook` at its place in the command."""
        own = {name: value for name, value in self.fixture.env.items() if not name.startswith("ULTRACODE_")}
        own["ULTRACODE_STATE_ROOT"] = self.fixture.env["ULTRACODE_STATE_ROOT"]
        own.pop("CLAUDE_PID", None)
        if pid is not None:
            own["CLAUDE_PID"] = str(pid)
        command = self.command.replace(shlex.quote(str(HOOK)), shlex.quote(str(hook)))
        assert shlex.split(command)[4] == str(hook), command
        return subprocess.run(
            ["/bin/sh", "-c", command],
            input=event if isinstance(event, bytes) else json.dumps(event).encode("utf-8"),
            cwd=self.repo,
            env={**own, **env},
            capture_output=True,
            timeout=180,
        )

    def stop_of(self, session: str, pid: object = None, hook: Path = HOOK) -> subprocess.CompletedProcess:
        return self.stop({"hook_event_name": "Stop", "session_id": session, "cwd": str(self.repo)}, pid, hook)


@pytest.fixture
def launched(launch_repository, monkeypatch):
    """What launches the fixture repository with the workflow values it is given, once."""
    return lambda values: _Launched(launch_repository, monkeypatch, values)


@pytest.fixture
def processes():
    """Two live processes, each as its pid and its start time: the one the tests run in, and another."""
    records = _run_records().library()
    other = subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()"], stdin=subprocess.PIPE)
    try:
        entries = [records.process_entry(pid) for pid in (os.getpid(), other.pid)]
        yield tuple((entry.pid, entry.start_time) for entry in entries)
    finally:
        other.stdin.close()
        other.wait()


def _mutant(folder: Path, added: str, name: str = "budget_stop.py") -> Path:
    """A copy of the hook with the statements `added` put before it starts, after everything it defines."""
    source = HOOK.read_text(encoding="utf-8")
    start = 'if __name__ == "__main__":\n'
    assert source.count("\n" + start) == 1
    folder.mkdir(parents=True, exist_ok=True)
    copy = folder / name
    copy.write_text(source.replace("\n" + start, f"\n{added}\n\n{start}"), encoding="utf-8")
    return copy


# A hook that books every Stop with a current story, whosever session it ends.
_BOOKS_EVERY_STOP = "_in_open_run = lambda *given: {'run_id': 'sample-run', 'checkout': os.getcwd()}"
_AT = tuple(f"2026-01-0{day}T00:00:00Z" for day in range(1, 5))


def _open_run(runs, own, other) -> None:
    runs.launch(_AT[0], session=_RUN_SESSION, process=own)


def _ended_run(runs, own, other) -> None:
    runs.end(runs.launch(_AT[0], session=_RUN_SESSION, process=own))


def _ended_then_open(runs, own, other) -> None:
    _ended_run(runs, own, other)
    runs.launch(_AT[1], session=_RUN_SESSION, process=own)


def _open_then_ended(runs, own, other) -> None:
    _open_run(runs, own, other)
    runs.end(runs.launch(_AT[1], session=_RUN_SESSION, process=own))


def _open_beside_anothers_ended(runs, own, other) -> None:
    _open_run(runs, own, other)
    runs.end(runs.launch(_AT[1], session=_OTHER_SESSION, process=other))


def _ended_beside_anothers_open(runs, own, other) -> None:
    runs.launch(_AT[0], session=_OTHER_SESSION, process=other)
    runs.end(runs.launch(_AT[1], session=_RUN_SESSION, process=own))
    runs.launch(_AT[2], session=_OTHER_SESSION, process=other)


def _open_with_another_entry(runs, own, other) -> None:
    run = runs.launch(_AT[0], session=_RUN_SESSION, process=own)
    runs.add_to_chain({"entry": "story-start", "run_id": run["run_id"], "story_id": _STORY, "written_at": _AT[1]})


def _open_with_no_chain_to_read(runs, own, other) -> None:
    _open_run(runs, own, other)
    runs.chain_file.write_text("no entry\n" + runs.chain_file.read_text(encoding="utf-8"), encoding="utf-8")


_NO_PROCESS = None
# Each case: the runs on record, the session that stops, the process CLAUDE_PID names (the run's own, another, none
# where it is unset, or what no process id is), and the turns booked.
_RUN_CASES = {
    "the-runs-session-by-its-id": (_open_run, _RUN_SESSION, "other", 1),
    "the-runs-session-by-its-process-after-clear": (_open_run, _OTHER_SESSION, "own", 1),
    "a-session-of-another-id": (_open_run, _OTHER_SESSION, "other", 0),
    "the-runs-session-after-its-run-end": (_ended_run, _RUN_SESSION, "own", 0),
    "the-runs-session-with-no-process-told": (_open_run, _RUN_SESSION, _NO_PROCESS, 1),
    "a-session-of-another-id-with-no-process-told": (_open_run, _OTHER_SESSION, _NO_PROCESS, 0),
    "the-runs-session-with-no-process-id-told": (_open_run, _RUN_SESSION, "0", 1),
    "a-session-of-another-id-with-no-process-id-told": (_open_run, _OTHER_SESSION, "0", 0),
    "the-runs-process-after-its-run-end": (_ended_run, _OTHER_SESSION, "own", 0),
    "a-run-launched-after-the-sessions-ended-one": (_ended_then_open, _RUN_SESSION, "own", 1),
    "a-run-ended-after-the-sessions-open-one": (_open_then_ended, _RUN_SESSION, "own", 0),
    "a-run-open-while-another-sessions-ended": (_open_beside_anothers_ended, _RUN_SESSION, "own", 1),
    "a-run-ended-while-another-sessions-is-open": (_ended_beside_anothers_open, _RUN_SESSION, "own", 0),
    "a-run-an-entry-of-another-kind-names": (_open_with_another_entry, _RUN_SESSION, "own", 1),
    "a-run-whose-chain-cannot-be-read": (_open_with_no_chain_to_read, _RUN_SESSION, "own", 1),
    "a-repository-with-no-run": (lambda runs, own, other: None, _RUN_SESSION, "own", 0),
}
# The cases a hook that books every Stop with a current story gets wrong: it books 1 there.
_SEEDED_RUN_CASES = {f"seeded-{name}": name for name in ("a-session-of-another-id", "the-runs-session-after-its-run-end")}
# A child `claude -p` session's Stop, as each probe recorded it, beside the open run of the session that started it:
# with no run of its own, and with one.
_CHILD_CASES = {
    f"a-child-session-{where}-of-the-{name}-round": (name, where == "in-its-own-run")
    for name in _STOP_INPUTS
    for where in ("in-no-run", "in-its-own-run")
}


def _replayed(name: str, fixture: str) -> tuple[dict, tuple[int, int]]:
    """A hook input the Stop-input probe `name` recorded, and its session's process, as a pid and a start time."""
    folder = _HOOK_INPUTS / _STOP_INPUTS[name]
    event = json.loads((folder / fixture).read_text(encoding="utf-8"))
    env = json.loads((folder / fixture.replace(".json", ".env.json")).read_text(encoding="utf-8"))
    return event, (int(env["CLAUDE_PID"]), int(env["claude_start_time"]))


def _probe_stops(name: str, **wanted: str) -> list[str]:
    """The hook inputs of the Stop events of the probe `name` whose rows hold `wanted`."""
    record = json.loads((_PROBES / f"{_STOP_INPUTS[name]}.json").read_text(encoding="utf-8"))
    rows = [row for row in record["events"] if row["hook_event_name"] == "Stop"]
    return [row["fixture"] for row in rows if all(row[key] == value for key, value in wanted.items())]


@pytest.mark.parametrize("case", [*_RUN_CASES, *_SEEDED_RUN_CASES, *_CHILD_CASES])
def test_books_only_in_open_run(case, launched, processes, tmp_path):
    """A Stop books 1 turn in a session that belongs to an open run, by its
    session id or by its process, and none in any other session. A session
    that only shares the repository is not the run's, and neither is the run's
    own session once its run ended."""
    impl = _state_folder(tmp_path / "impl")
    repository = launched({"implementation_artifacts": str(impl), "max_turns_per_story": 25})
    own, other = processes
    if case in _CHILD_CASES:
        name, has_run = _CHILD_CASES[case]
        (child_stop,) = _probe_stops(name, session="child")
        main_stop = _probe_stops(name, session="main", scenario="child-session")[0]
        (event, child), (main_event, main) = _replayed(name, child_stop), _replayed(name, main_stop)
        repository.runs.launch(_AT[0], session=main_event["session_id"], process=main)
        if has_run:
            repository.runs.launch(_AT[1], session=event["session_id"], process=child)
        done = repository.stop(event, child[0])
        assert done.returncode == 0 and done.stdout == b"" and done.stderr == b"", done.stderr
        assert _booked(impl) == ({f".budget-{_STORY}.json": 1} if has_run else {})
        # The control: the Stop of the session that started it books its turn there.
        assert repository.stop(main_event, main[0]).returncode == 0
        assert _booked(impl) == {f".budget-{_STORY}.json": 2 if has_run else 1}
        return
    runs, session, process, turns = _RUN_CASES[_SEEDED_RUN_CASES.get(case, case)]
    runs(repository.runs, own, other)
    hook = _mutant(tmp_path / "mutant", _BOOKS_EVERY_STOP) if case in _SEEDED_RUN_CASES else HOOK
    if case in _SEEDED_RUN_CASES:
        assert HOOK.read_text(encoding="utf-8").count("def _in_open_run(") == 1 and turns == 0
        turns = 1
    pid = {"own": own[0], "other": other[0]}.get(process, process)
    done = repository.stop_of(session, pid, hook)
    assert done.returncode == 0 and done.stdout == b"" and done.stderr == b"", done.stderr
    assert _booked(impl) == ({f".budget-{_STORY}.json": turns} if turns else {})


@pytest.mark.parametrize("name", list(_STOP_INPUTS))
def test_notification_only_turn(name, launched, tmp_path):
    """A Stop whose turn a background job's notification alone started books 1
    turn like any other Stop of the run: each one a Stop-input probe recorded,
    replayed, then one a typed prompt started."""
    impl = _state_folder(tmp_path / "impl")
    repository = launched({"implementation_artifacts": str(impl), "max_turns_per_story": 25})
    notified = _probe_stops(name, turn="notification")
    assert len(notified) == {"interactive": 7, "floor": 5}[name]
    typed = _probe_stops(name, turn="typed", session="main")[0]
    event, process = _replayed(name, notified[0])
    repository.runs.launch(_AT[0], session=event["session_id"], process=process)
    for turns, fixture in enumerate([*notified, typed], start=1):
        event, process = _replayed(name, fixture)
        done = repository.stop(event, process[0])
        assert done.returncode == 0 and done.stderr == b"", (fixture, done.stderr)
        assert _booked(impl) == {f".budget-{_STORY}.json": turns}, fixture


def _files(*folders: Path) -> dict[str, bytes]:
    """Every file under `folders`, with what it holds."""
    return {str(path): path.read_bytes() for folder in folders for path in sorted(folder.rglob("*")) if path.is_file()}


def _changed_files(before: dict[str, bytes], after: dict[str, bytes]) -> list[str]:
    return sorted(Path(path).name for path in before.keys() | after.keys() if before.get(path) != after.get(path))


_FORMS = ("kernel-form", "8.0.0-form")


@pytest.mark.parametrize("form", _FORMS)
def test_past_ceiling_no_escalation(form, launched, processes, tmp_path):
    """A story that passes its ceiling is recorded and nothing more: its
    counter goes on, and no marker, no sidecar and no other file is written,
    in the artifacts folder, the checkout or the state root. The message says
    the count is a record, and names no escalation but to say there is none."""
    impl = _state_folder(tmp_path / "impl")
    repository = launched({"implementation_artifacts": str(impl), "max_turns_per_story": 2})
    own, _other = processes
    repository.runs.launch(_AT[0], session=_RUN_SESSION, process=own)
    before = _files(impl, repository.repo, repository.state_root)
    messages = []
    for _turn in range(4):
        if form == "kernel-form":
            done = repository.stop_of(_RUN_SESSION, own[0])
        else:
            env = {"ULTRACODE_IMPL_ARTIFACTS": str(impl), "ULTRACODE_STORY_ID": "", "ULTRACODE_MAX_TURNS": "2"}
            done = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(repository.repo)}), tmp_path, env)
        assert done.returncode == 0 and done.stderr == b"", done.stderr
        messages.append(json.loads(done.stdout)["systemMessage"] if done.stdout.strip() else None)
    assert _booked(impl) == {f".budget-{_STORY}.json": 4}
    assert _changed_files(before, _files(impl, repository.repo, repository.state_root)) == [f".budget-{_STORY}.json"]
    assert messages[0] is None
    for turns, message in enumerate(messages[1:], start=2):
        assert f"turns {turns}/2" in message and _STORY in message
        assert "budget-overrun" not in message and "Marker" not in message and "marker" not in message
        assert "escalates" not in message.replace("nothing stops, splits or escalates the story on it", "")


# --- The key of the ceiling stays ------------------------------------------------

_RESOLVER = Path(__file__).resolve().parent / "fixtures" / "engine" / "resolve_customization.py"
_KEY = "max_turns_per_story"


def _key_problems(customize: str, project: Path) -> list[str]:
    """What is wrong with the ceiling's key in the skill whose shipped `customize.toml` reads `customize`: not shipped
    as a whole number under `[workflow]`, or an override of it, the team's or the user's, that does not resolve."""
    skill = project / "skills" / "ultracode-goal"
    skill.mkdir(parents=True)
    (skill / "customize.toml").write_text(customize, encoding="utf-8")
    custom = project / "_bmad" / "custom"
    custom.mkdir(parents=True)
    problems = []

    def resolve() -> object:
        done = subprocess.run(
            [sys.executable, str(_RESOLVER), "--skill", str(skill), "--key", "workflow"], cwd=project, capture_output=True, text=True
        )
        if done.returncode != 0 or done.stderr:
            problems.append(f"the resolver ends with {done.returncode}: {done.stderr.strip()[:200]}")
            return None
        return json.loads(done.stdout)["workflow"].get(_KEY)

    shipped = resolve()
    if type(shipped) is not int:
        problems.append(f"customize.toml ships {_KEY} as {shipped!r}")
    for file, value in (("ultracode-goal.toml", 40), ("ultracode-goal.user.toml", 41)):
        (custom / file).write_text(f"[workflow]\n{_KEY} = {value}\n", encoding="utf-8")
        resolved = resolve()
        if resolved != value:
            problems.append(f"an override to {value} in {file} resolves to {resolved!r}")
    return problems


def _without_the_key(text: str) -> str:
    return re.sub(rf"^{_KEY} = .*\n", "", text, flags=re.M)


# Each change to the shipped file, and the first thing the check says of it.
_KEY_SEEDS = {
    "seeded-the-key-gone": (_without_the_key, f"customize.toml ships {_KEY} as None"),
    "seeded-the-key-renamed": (lambda text: text.replace(f"\n{_KEY} =", "\nsample_turns ="), f"customize.toml ships {_KEY} as None"),
    "seeded-the-key-in-another-table": (
        lambda text: _without_the_key(text) + f"\n[sample]\n{_KEY} = 25\n",
        f"customize.toml ships {_KEY} as None",
    ),
    "seeded-the-key-as-a-table-an-override-cannot-replace": (
        lambda text: _without_the_key(text).replace("[workflow]\n", f"[workflow]\n{_KEY} = ", 1),
        "the resolver ends with",
    ),
}


@pytest.mark.parametrize("case", ["the-shipped-file", *_KEY_SEEDS])
def test_key_still_accepted(case, tmp_path):
    shipped = _CUSTOMIZE.read_text(encoding="utf-8")
    if case == "the-shipped-file":
        assert _key_problems(shipped, tmp_path) == []
        return
    change, expected = _KEY_SEEDS[case]
    assert change(shipped) != shipped
    problems = _key_problems(change(shipped), tmp_path)
    assert problems and problems[0].startswith(expected), problems


# --- What the hook leaves alone ----------------------------------------------------


def _two_forms(repository: _Launched, hook: Path, event: dict, pid: int) -> dict[str, subprocess.CompletedProcess]:
    """The hook `hook` on `event`, by the armed command and in 8.0.0's form, its values given in the environment too."""
    env = {"ULTRACODE_IMPL_ARTIFACTS": str(repository.impl), "ULTRACODE_STORY_ID": "", "ULTRACODE_MAX_TURNS": "25"}
    own = {**os.environ, **env, "ULTRACODE_STATE_ROOT": repository.fixture.env["ULTRACODE_STATE_ROOT"]}
    data = json.dumps(event).encode("utf-8")
    bare = [sys.executable, str(hook)]
    return {
        "kernel-form": repository.stop(event, pid, hook, **env),
        "8.0.0-form": subprocess.run(bare, input=data, cwd=repository.repo, env=own, capture_output=True, timeout=180),
    }


@pytest.fixture
def in_a_run(launched, processes, tmp_path):
    """A launched repository whose story pointer names a story, an open run of the session _RUN_SESSION on it; every
    value is recorded, and a test gives each in the environment as well."""
    impl = _state_folder(tmp_path / "impl")
    repository = launched({"implementation_artifacts": str(impl), "max_turns_per_story": 25})
    repository.impl, repository.pid = impl, processes[0][0]
    repository.runs.launch(_AT[0], session=_RUN_SESSION, process=processes[0])
    return repository


def _metrics_problems(repository: _Launched, hook: Path) -> list[str]:
    """What a turn the hook books writes beside its counter, in each form."""
    problems, event = [], {"hook_event_name": "Stop", "session_id": _RUN_SESSION, "cwd": str(repository.repo)}
    folders = (repository.impl, repository.repo, repository.state_root)
    before, counter = _files(*folders), f".budget-{_STORY}.json"
    for form, done in _two_forms(repository, hook, event, repository.pid).items():
        if done.returncode != 0 or done.stderr:
            problems.append(f"{form}: exit {done.returncode}: {done.stderr[-300:]!r}")
    if _booked(repository.impl) != {counter: 2}:
        problems.append(f"booked {_booked(repository.impl)}, not a turn in each form")
    problems += [f"wrote {name}" for name in _changed_files(before, _files(*folders)) if name != counter]
    return problems


# Each mutant: the statements that make the hook write a row of metrics, and the file it lands in.
_METRICS_SEEDS = {
    "seeded-a-row-in-the-state-roots-metrics": (
        "_sample_save = _save_state\n"
        "def _save_state(path, state):\n"
        "    _sample_save(path, state)\n"
        "    if len(sys.argv) > 1:\n"
        "        rows = record_path('metrics', sys.argv[1])\n"
        "        rows.parent.mkdir(parents=True, exist_ok=True)\n"
        "        rows.write_text(json.dumps(state) + '\\n', encoding='utf-8')\n",
        "wrote rows.jsonl",
    ),
    "seeded-a-metrics-file-beside-the-counter": (
        "_sample_save = _save_state\n"
        "def _save_state(path, state):\n"
        "    _sample_save(path, state)\n"
        "    (path.parent / 'sample-metrics.json').write_text(json.dumps(state), encoding='utf-8')\n",
        "wrote sample-metrics.json",
    ),
}


@pytest.mark.parametrize("case", ["the-hook", *_METRICS_SEEDS])
def test_writes_no_metrics(case, in_a_run, tmp_path):
    """A turn it books changes its counter and no other file: no row of the
    state root's metrics, and none beside the counter."""
    if case == "the-hook":
        assert _metrics_problems(in_a_run, HOOK) == []
        return
    added, expected = _METRICS_SEEDS[case]
    assert _metrics_problems(in_a_run, _mutant(tmp_path / "mutant", added)) == [expected]


# The inputs that differ from a plain Stop in what an exclusion rule would go by.
_INPUTS = {
    "a plain Stop": {},
    "an agent_id": {"agent_id": "sample-agent", "agent_type": "general-purpose"},
    "the name SubagentStop": {"hook_event_name": "SubagentStop", "agent_id": "sample-agent"},
    "another event name": {"hook_event_name": "SampleEvent"},
    "no event name": {"hook_event_name": None},
    "work still running": {"background_tasks": [{"id": "sample-task", "type": "shell", "status": "running"}], "stop_hook_active": True},
}


def _exclusion_problems(settings: dict, repository: _Launched, hook: Path) -> list[str]:
    """Each event but Stop the hook is armed on in `settings`, and each input of the run's session it books no turn
    for, in each form."""
    events = [event for event, _item in _armed_items(settings)]
    problems = [] if events == ["Stop"] else [f"armed on {events}"]
    turns = 0
    for label, changed in _INPUTS.items():
        event = {"hook_event_name": "Stop", "session_id": _RUN_SESSION, "cwd": str(repository.repo), **changed}
        event = {name: value for name, value in event.items() if value is not None}
        forms = _two_forms(repository, hook, event, repository.pid)
        booked = sum(_booked(repository.impl).values()) - turns
        turns += booked
        if booked != len(forms):
            problems.append(f"{label}: {booked} of {len(forms)} turns booked")
    return problems


def _armed_on(event: str):
    """The settings with the Stop hook's group under the event `event` as well."""
    return lambda settings: settings["hooks"].setdefault(event, []).extend(settings["hooks"]["Stop"])


def _leaving_out(condition: str) -> str:
    """The statements that make the hook let a stop go uncounted where `condition` holds of its `event`."""
    return (
        "_sample_read = _read_event\n"
        "def _read_event():\n"
        "    event = _sample_read()\n"
        f"    if {condition}:\n"
        "        sys.exit(0)\n"
        "    return event\n"
    )


_EXCLUSION_SEEDS = {
    "seeded-armed-on-subagentstop-too": (_armed_on("SubagentStop"), "", ["armed on ['Stop', 'SubagentStop']"]),
    "seeded-armed-on-sessionend-too": (_armed_on("SessionEnd"), "", ["armed on ['Stop', 'SessionEnd']"]),
    "seeded-a-hook-leaving-out-an-agent-id": (
        None,
        _leaving_out("event.get('agent_id')"),
        ["an agent_id: 0 of 2 turns booked", "the name SubagentStop: 0 of 2 turns booked"],
    ),
    "seeded-a-hook-leaving-out-subagentstop": (
        None,
        _leaving_out("event.get('hook_event_name') == 'SubagentStop'"),
        ["the name SubagentStop: 0 of 2 turns booked"],
    ),
    "seeded-a-hook-counting-stop-by-its-name-alone": (
        None,
        _leaving_out("event.get('hook_event_name') != 'Stop'"),
        [f"{label}: 0 of 2 turns booked" for label in ("the name SubagentStop", "another event name", "no event name")],
    ),
}


@pytest.mark.parametrize("case", ["the-hook", *_EXCLUSION_SEEDS])
def test_no_exclusion_rule(case, in_a_run, tmp_path):
    """The launch arms the hook on `Stop` alone, and the hook leaves out no
    input by its `agent_id`, by its event name or for work still running."""
    settings = json.loads(json.dumps(in_a_run.settings))
    if case == "the-hook":
        assert _exclusion_problems(settings, in_a_run, HOOK) == []
        return
    change, added, expected = _EXCLUSION_SEEDS[case]
    if change is not None:
        change(settings)
    assert _exclusion_problems(settings, in_a_run, _mutant(tmp_path / "mutant", added)) == expected


# --- Where it takes its folder and its ceiling -----------------------------------


def _messages(done: subprocess.CompletedProcess) -> str | None:
    assert done.returncode == 0 and done.stderr == b"", done.stderr
    return json.loads(done.stdout)["systemMessage"] if done.stdout.strip() else None


@pytest.mark.parametrize(
    "form",
    [
        "kernel-form",
        "8.0.0-form",
        "8.0.0-form-beside-a-segment-record",
    ],
)
def test_scalar_sources(form, launch_repository, launched, processes, tmp_path):
    """Armed in the kernel form, the hook takes its artifacts folder and its
    ceiling from the segment record its argument leads to, the latest entry
    that holds each, and none from its environment or from the event's working
    folder; an entry that holds no values, or no object of them, changes
    neither. In 8.0.0's form it takes both from its environment and needs no
    segment record; where there is one it reads nothing of it. The kernel form
    where no such record reads is `test_budget_stop_runs.py`'s."""
    recorded, injected = _state_folder(tmp_path / "recorded"), _state_folder(tmp_path / "injected")
    under_cwd = _state_folder(tmp_path / "checkout" / "_bmad-output" / "implementation-artifacts")
    earlier = _state_folder(tmp_path / "earlier")
    folders = {"recorded": recorded, "injected": injected, "under-cwd": under_cwd, "earlier": earlier}
    env = {"ULTRACODE_IMPL_ARTIFACTS": str(injected), "ULTRACODE_MAX_TURNS": "3"}
    event = {"hook_event_name": "Stop", "session_id": _RUN_SESSION, "cwd": str(tmp_path / "checkout")}
    own, _other = processes
    if form in ("kernel-form", "8.0.0-form-beside-a-segment-record"):
        repository = launched({"implementation_artifacts": str(earlier), "max_turns_per_story": 9})
        repository.record_values({"implementation_artifacts": str(recorded)})
        repository.record_values({"max_turns_per_story": 2, "trace_output_dir": str(earlier)})
        repository.record_values([str(earlier)])
        repository.record_entry({"entry": "sample-entry"})
        repository.runs.launch(_AT[0], session=_RUN_SESSION, process=own)
    uninjected = {name: value for name, value in launch_repository.env.items() if name != "CLAUDE_PID"}

    def stop() -> subprocess.CompletedProcess:
        if form == "kernel-form":
            return repository.stop(event, own[0], **env)
        return subprocess.run(
            [sys.executable, str(HOOK)],
            input=json.dumps(event).encode("utf-8"),
            cwd=launch_repository.repo,
            env={**uninjected, **env},
            capture_output=True,
            timeout=180,
        )

    read, ceiling = ("recorded", 2) if form == "kernel-form" else ("injected", 3)
    messages = [_messages(stop()) for _turn in range(ceiling)]
    assert {name: _booked(folder) for name, folder in folders.items() if _booked(folder)} == {
        read: {f".budget-{_STORY}.json": ceiling}
    }
    assert messages[:-1] == [None] * (ceiling - 1)
    assert f"turns {ceiling}/{ceiling}" in messages[-1]


# Each value a segment record may hold for the folder that names none, and what the hook says.
_NO_FOLDER = {
    "no-value": None,
    "a-relative-path": "sample/impl",
    "a-path-that-holds-a-nul": "/sample\0/impl",
    "no-text": 7,
}


@pytest.mark.parametrize("case", list(_NO_FOLDER))
def test_a_record_with_no_folder_books_nothing_and_says_so(case, launched, processes, tmp_path):
    """In the kernel form the folder comes from the record or from nowhere: a
    folder in the environment or under the event's working folder is not read
    in its place, and stderr names the record."""
    injected = _state_folder(tmp_path / "injected")
    value = _NO_FOLDER[case]
    repository = launched({"max_turns_per_story": 2})
    if value is not None:
        # On the record as no launch leaves a relative one, which it resolves against the project root.
        repository.record_values({"implementation_artifacts": value})
    under_cwd = _state_folder(repository.repo / "_bmad-output" / "implementation-artifacts")
    relative = _state_folder(repository.repo / "sample" / "impl")
    own, _other = processes
    repository.runs.launch(_AT[0], session=_RUN_SESSION, process=own)
    event = {"hook_event_name": "Stop", "session_id": _RUN_SESSION, "cwd": str(repository.repo)}
    done = repository.stop(event, own[0], ULTRACODE_IMPL_ARTIFACTS=str(injected))
    assert done.returncode == 0 and done.stdout == b""
    assert [_booked(folder) for folder in (injected, under_cwd, relative)] == [{}, {}, {}]
    said = done.stderr.decode("utf-8")
    assert "implementation_artifacts" in said and "this turn is not counted" in said and "Traceback" not in said
    # The control: the same Stop books its turn once the record holds the folder.
    repository.record_values({"implementation_artifacts": str(injected)})
    assert repository.stop(event, own[0]).returncode == 0
    assert _booked(injected) == {f".budget-{_STORY}.json": 1}


# Each value a segment record may hold for the ceiling, and the ceiling the hook then counts against: what 8.0.0's form
# makes of the same value given in its environment.
_CEILINGS = {
    "a-whole-number-as-text": ("3", 3),
    "no-value": (None, 25),
    "no-number": ("many", 25),
    "true": (True, 25),
}


@pytest.mark.parametrize("case", list(_CEILINGS))
def test_the_recorded_ceiling_reads_as_an_injected_one_does(case, launched, processes, tmp_path):
    # Where the record holds none, a ceiling in the environment stays out of it too.
    impl = _state_folder(tmp_path / "impl")
    value, ceiling = _CEILINGS[case]
    repository = launched({"implementation_artifacts": str(impl), **({} if value is None else {"max_turns_per_story": value})})
    own, _other = processes
    repository.runs.launch(_AT[0], session=_RUN_SESSION, process=own)
    (impl / f".budget-{_STORY}.json").write_text(json.dumps({"turns": ceiling - 2}), encoding="utf-8")
    event = {"hook_event_name": "Stop", "session_id": _RUN_SESSION, "cwd": str(repository.repo)}
    env = {"ULTRACODE_MAX_TURNS": "3"} if value is None else {}
    assert _messages(repository.stop(event, own[0], **env)) is None
    assert f"turns {ceiling}/{ceiling}" in _messages(repository.stop(event, own[0], **env))


def test_an_event_it_cannot_read_books_by_its_process_in_the_kernel_form(in_a_run, processes):
    """An event that names no session leaves the process to say whose turn it
    is: the run's own books it, another's does not, and stderr says the event
    was read past."""
    for (pid, _start), turns in ((processes[1], {}), (processes[0], {f".budget-{_STORY}.json": 1})):
        done = in_a_run.stop(b"{not json", pid)
        assert done.returncode == 0 and done.stdout == b""
        assert b"not JSON" in done.stderr and b"Traceback" not in done.stderr
        assert _booked(in_a_run.impl) == turns
