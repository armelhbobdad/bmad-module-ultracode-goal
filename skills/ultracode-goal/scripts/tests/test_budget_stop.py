#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Exercise the budget Stop hook via the real stdin/stdout contract.

Invariant under test: an overrun NEVER blocks the stop (no decision:"block");
it writes an escalation marker and surfaces a systemMessage, exit 0.

Also pins the hook to turns only: the token path is gone from the source and
inert at runtime, the stage references no longer interpolate a token ceiling,
and the config key that named it is deprecated in place rather than removed."""

import ast
import contextlib
import json
import os
import re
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


def test_turn_overrun_escalates_but_proceeds(tmp_path: Path) -> None:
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
    assert "systemMessage" in out
    assert (impl / ".escalation-S1.md").is_file()


def test_overrun_marker_and_message_defer_to_the_gate(tmp_path: Path) -> None:
    # The hook cannot know the gate's verdict, so neither its marker nor its
    # message may declare the story escalated: a story that then advances at
    # its gate gets a sizing note instead.
    impl = tmp_path / "impl"
    impl.mkdir()
    env = {"ULTRACODE_IMPL_ARTIFACTS": str(impl), "ULTRACODE_STORY_ID": "S1", "ULTRACODE_MAX_TURNS": "1"}
    code, out = _run({"hook_event_name": "Stop", "cwd": str(tmp_path)}, tmp_path, env)

    assert code == 0 and out is not None
    message = out["systemMessage"]
    assert "It escalates if its gate does not advance it" in message
    assert "sizing note" in message
    assert "Stop and escalate this story" not in message
    marker = (impl / ".escalation-S1.md").read_text(encoding="utf-8")
    assert "Unless this story advances at its gate" in marker
    assert "this is a sizing note, not an escalation" in marker
    assert "stops this story and escalates" not in marker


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
    """The overrun path writes a marker named after the story too."""
    impl = tmp_path / "impl"
    impl.mkdir()
    (impl / ".current-story").write_bytes(b"S1\x00x\n")
    proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path)}), tmp_path, _no_story_env(impl, "1"))
    assert proc.returncode == 0, proc.stderr
    assert (impl / ".escalation-unknown.md").is_file()
    assert "systemMessage" in json.loads(proc.stdout)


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
    """The counter and the turn-ceiling marker are named after the story id
    inside the state dir, so an id holding a separator named them in another
    folder: `x/../../../escaped` wrote `<project>/escaped.json`, and
    `<project>/escaped.md` at the ceiling (a backslash does so on Windows).
    Such an id names no story it can count, so the turn counts against
    `unknown`, as a NUL's does, and nothing is written anywhere else."""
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
    assert set(tmp_path.rglob("*")) - before == {impl / ".budget-unknown.json", impl / ".escalation-unknown.md"}
    assert _turns(impl, "unknown") == 1
    assert "separator" in proc.stderr.decode("utf-8", "replace")


# A file name holds at most 255 bytes (NAME_MAX on Linux and macOS), and the
# longest name the hook writes is the turn-ceiling marker's, 15 bytes more
# than the story id: `.escalation-<id>.md`.
_LONGEST_ID_BYTES = 255 - len(".escalation-.md")


@pytest.mark.parametrize("source", ["pointer", "env"])
@pytest.mark.parametrize(
    "story",
    [
        pytest.param("1-1-" + "a" * 246, id="250-bytes"),
        pytest.param("1-1-" + "a" * (_LONGEST_ID_BYTES - 3), id="one-byte-past-the-marker"),
        pytest.param("1-1-" + "é" * 119, id="121-characters-242-bytes"),
    ],
)
def test_a_story_id_too_long_for_a_file_name_counts_against_unknown(tmp_path: Path, story: str, source: str) -> None:
    """The counter and the marker are named after the story id, and an id
    too long for both names was never counted: the counter could not be read
    or written (ENAMETOOLONG), every turn was lost with a note on stderr, and
    the ceiling never fired. One too long for the marker's name alone, two
    bytes longer than the counter's (241 or 242 bytes), was counted but never
    got its marker. Such an id names no story it can count, as a NUL's or a
    separator's does, so the turn counts against `unknown`. The length is the
    file system's, in bytes, not in characters."""
    assert len(os.fsencode(f".escalation-{story}.md")) > 255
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
    assert (impl / ".escalation-unknown.md").is_file()
    assert "systemMessage" in json.loads(proc.stdout)
    assert "too long for a file name" in proc.stderr.decode("utf-8", "replace")


@pytest.mark.skipif(
    sys.platform == "win32", reason="a 255-character name passes the 260-character path limit Windows may keep"
)
def test_the_longest_story_id_a_marker_name_holds_counts_as_itself(tmp_path: Path) -> None:
    """The twin at the bound: an id whose marker name is 255 bytes long is
    counted against itself, and its marker is written at the ceiling."""
    story = "1-1-" + "a" * (_LONGEST_ID_BYTES - 4)
    assert len(os.fsencode(f".escalation-{story}.md")) == 255
    impl = tmp_path / "impl"
    impl.mkdir()
    env = {**_no_story_env(impl, "1"), "ULTRACODE_STORY_ID": story}
    proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path)}), tmp_path, env)
    assert proc.returncode == 0, proc.stderr
    assert _turns(impl, story) == 1
    assert (impl / f".escalation-{story}.md").is_file()
    assert not (impl / ".budget-unknown.json").exists()


# The whole path has a limit too: PATH_MAX bytes on Linux and macOS, NUL
# included, so the longest path the system takes is one byte shorter. The
# marker's path is the longer of the two the hook names after the story.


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


def test_a_story_whose_marker_path_is_too_long_counts_against_unknown(tmp_path: Path) -> None:
    """The counter's path fits the system's longest path and the marker's,
    two bytes longer, does not: the story was counted but its turn ceiling
    never wrote a marker. The turn counts against `unknown`, whose marker
    fits, and stderr says why."""
    longest = _longest_path(tmp_path)
    impl = _folder_of_length(tmp_path, longest - len(f"/.budget-{_ID_100_BYTES}.json"))
    assert len(os.fsencode(str(impl / f".escalation-{_ID_100_BYTES}.md"))) == longest + 2
    env = {**_no_story_env(impl, "1"), "ULTRACODE_STORY_ID": _ID_100_BYTES}
    proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path)}), tmp_path, env)
    assert proc.returncode == 0, proc.stderr
    assert sorted(path.name for path in impl.iterdir()) == [".budget-unknown.json", ".escalation-unknown.md"]
    assert _turns(impl, "unknown") == 1
    assert "Marker written" in json.loads(proc.stdout)["systemMessage"]
    assert "longest path" in proc.stderr.decode("utf-8", "replace")


def test_a_story_whose_marker_path_is_the_longest_counts_as_itself(tmp_path: Path) -> None:
    """The twin at the bound: a marker path of exactly the longest length the
    system takes is counted against its story and written at the ceiling."""
    longest = _longest_path(tmp_path)
    impl = _folder_of_length(tmp_path, longest - len(f"/.escalation-{_ID_100_BYTES}.md"))
    env = {**_no_story_env(impl, "1"), "ULTRACODE_STORY_ID": _ID_100_BYTES}
    proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path)}), tmp_path, env)
    assert proc.returncode == 0, proc.stderr
    assert _turns(impl, _ID_100_BYTES) == 1
    assert (impl / f".escalation-{_ID_100_BYTES}.md").is_file()
    assert not (impl / ".budget-unknown.json").exists()
    assert proc.stderr == b""


def test_a_short_story_near_the_longest_path_is_still_counted(tmp_path: Path) -> None:
    """A short story id leaves its counter's and its marker's names shorter
    than the new file a write goes through (`.budget-<pid>-<hex>.tmp`), so
    near the longest path that new file cannot be made while the names fit.
    The hook then writes the counter and the marker in place, and the turn
    and the marker still land."""
    longest = _longest_path(tmp_path)
    impl = _folder_of_length(tmp_path, longest - len("/.escalation-S1.md"))
    env = {**_no_story_env(impl, "1"), "ULTRACODE_STORY_ID": "S1"}
    proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path)}), tmp_path, env)
    assert proc.returncode == 0, proc.stderr
    assert sorted(path.name for path in impl.iterdir()) == [".budget-S1.json", ".escalation-S1.md"]
    assert _turns(impl, "S1") == 1
    assert (impl / ".escalation-S1.md").read_text(encoding="utf-8").startswith("# Turn ceiling reached: story S1")
    assert "Marker written" in json.loads(proc.stdout)["systemMessage"]
    assert proc.stderr == b""


@pytest.mark.skipif(sys.platform == "win32", reason="passes bytes that are not UTF-8 through the environment, as POSIX can")
def test_a_story_id_holding_bytes_that_are_not_utf8_counts_against_unknown(tmp_path: Path) -> None:
    """An ULTRACODE_STORY_ID holding a byte that is not UTF-8 named a counter
    the hook could write, but the marker's UTF-8 text could not hold the id,
    so its turn ceiling never wrote one. It counts against `unknown`, as a
    `.current-story` that is not UTF-8 does."""
    impl = tmp_path / "impl"
    impl.mkdir()
    env = {**_no_story_env(impl, "1"), "ULTRACODE_STORY_ID": os.fsdecode(b"story-\xff")}
    proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path)}), tmp_path, env)
    assert proc.returncode == 0, proc.stderr
    assert sorted(os.listdir(impl)) == [".budget-unknown.json", ".escalation-unknown.md"]
    assert _turns(impl, "unknown") == 1
    assert "Marker written" in json.loads(proc.stdout)["systemMessage"]
    assert "not UTF-8" in proc.stderr.decode("utf-8", "replace")


_ASCII_FILE_NAMES = {"LC_ALL": "C", "LANG": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}


def test_a_story_id_the_file_system_cannot_spell_counts_against_unknown(tmp_path: Path) -> None:
    """Under a file system encoding that has no bytes for a character of the
    id (ASCII, with Python's UTF-8 mode and locale coercion off), no counter
    can be named after it. The turn counts against `unknown`, and stderr says
    the id cannot be spelled rather than that it is too long."""
    probe = subprocess.run(
        [sys.executable, "-c", "import sys; print(sys.getfilesystemencoding())"],
        env={**os.environ, **_ASCII_FILE_NAMES},
        capture_output=True,
        text=True,
    )
    if probe.stdout.strip() != "ascii":
        pytest.skip(f"the file system encoding stays {probe.stdout.strip()!r} under the C locale here")
    impl = tmp_path / "impl"
    impl.mkdir()
    (impl / ".current-story").write_text("story-é\n", encoding="utf-8")
    env = {**_no_story_env(impl, "25"), **_ASCII_FILE_NAMES}
    proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path)}), tmp_path, env)
    assert proc.returncode == 0, proc.stderr
    assert _turns(impl, "unknown") == 1
    stderr = proc.stderr.decode("utf-8", "replace")
    assert "cannot spell" in stderr and "too long" not in stderr, stderr


# --- A link or a special file at the counter's or the marker's name ----------
# The hook read and wrote its counter and its marker by name, following a
# symlink there, so one to a file outside the state dir had that file's
# contents replaced (by `{"turns": 1}`, or by the marker text at the ceiling),
# and a FIFO there kept it waiting until Claude Code's hook timeout, with the
# turn uncounted. It reads and writes neither through such a name now.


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
    """A file outside the state dir that a link at a counter's or a marker's
    name points to: its contents must survive the hook."""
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
    assert (impl / ".escalation-unknown.md").is_file()
    assert not (impl / ".escalation-1-1-login.md").exists()
    assert "systemMessage" in json.loads(proc.stdout)
    stderr = proc.stderr.decode("utf-8", "replace")
    assert ".budget-1-1-login.json is a symlink or not a regular file" in stderr, stderr
    assert "against unknown" in stderr
    assert _leftovers(impl) == []


@_SPECIAL_KINDS
def test_a_marker_name_holding_a_link_or_a_special_file_is_not_written_through(
    tmp_path: Path, victim: Path, kind: str
) -> None:
    """At the ceiling, the marker's name holds a symlink, a FIFO or a folder:
    the turn is counted, the overrun message still goes out, and the hook
    writes no marker through that name and leaves it as it is. The message
    then says no marker was written, rather than that one was."""
    impl = tmp_path / "impl"
    impl.mkdir()
    marker = impl / ".escalation-S1.md"
    _make_special(kind, marker, victim)
    env = {"ULTRACODE_IMPL_ARTIFACTS": str(impl), "ULTRACODE_STORY_ID": "S1", "ULTRACODE_MAX_TURNS": "1"}
    proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path)}), tmp_path, env, timeout=60)
    assert proc.returncode == 0, proc.stderr
    assert victim.read_text(encoding="utf-8") == "keep me\nline 2\n"
    assert _is_kind(kind, marker)
    assert _turns(impl, "S1") == 1
    message = json.loads(proc.stdout)["systemMessage"]
    assert "reached its turn ceiling" in message
    assert "Marker written" not in message
    assert f"No marker was written at {marker}" in message
    assert ".escalation-S1.md is a symlink or not a regular file" in proc.stderr.decode("utf-8", "replace")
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
    assert (impl / ".escalation-S1.md").is_file()
    assert sorted(path.name for path in impl.iterdir()) == [".budget-S1.json", ".escalation-S1.md"]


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
    v4.0.0 did, and refreshes the marker already there the same way. The
    turn is counted and the marker is current."""
    impl = tmp_path / "impl"
    impl.mkdir()
    (impl / ".budget-S1.json").write_text(json.dumps({"turns": 3}), encoding="utf-8")
    (impl / ".escalation-S1.md").write_text("an older marker\n", encoding="utf-8")
    env = {"ULTRACODE_IMPL_ARTIFACTS": str(impl), "ULTRACODE_STORY_ID": "S1", "ULTRACODE_MAX_TURNS": "4"}
    with _refusing_new_names(impl):
        proc = _run_raw(json.dumps({"hook_event_name": "Stop", "cwd": str(tmp_path)}), tmp_path, env, timeout=60)
    assert proc.returncode == 0, proc.stderr
    assert proc.stderr == b""
    assert _turns(impl, "S1") == 4
    assert (impl / ".escalation-S1.md").read_text(encoding="utf-8").startswith("# Turn ceiling reached: story S1")
    assert "Marker written" in json.loads(proc.stdout)["systemMessage"]
    assert sorted(path.name for path in impl.iterdir()) == [".budget-S1.json", ".escalation-S1.md"]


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
    vars, stay silent, and write no escalation marker."""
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
    assert not (impl / ".escalation-S2.md").exists()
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
    """The module docstring states the three real layers and claims no other."""
    doc = ast.get_docstring(ast.parse(HOOK.read_text(encoding="utf-8"))) or ""
    assert doc, "the hook must keep its module docstring"

    lower = doc.lower()
    goal_clause = lower.index("/goal")
    reloop = lower.index("re-loop budget")
    recorder = lower.index("recorder")
    assert goal_clause < reloop < recorder, (
        "the docstring must state the bound in order of authority: the /goal "
        "turn clause, then the gate re-loop budget, then this hook as recorder"
    )
    assert "stop after n turns" in lower
    assert "max_turns_per_story" in doc
    assert "advisory" in lower and "never blocks" in lower

    # and it must not re-advertise a ceiling this layer cannot enforce
    assert "token" not in lower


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

    # the re-loop-becomes-escalate rule is what the conductor checks the count against; it stays
    gate = _stage_text("gate")
    assert "treat it as `escalate` instead" in gate
    assert "If the re-loop would exceed `{workflow.max_turns_per_story}`" in gate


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
_NOT_UTF8_STDIN = [
    pytest.param({"PYTHONIOENCODING": "cp1252"}, "cp1252", id="cp1252-stdin"),
    pytest.param({"LC_ALL": "zh_CN.gb18030", "LANG": "zh_CN.gb18030"}, "gb18030", id="gb18030-locale"),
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


# Below Python 3.15, on Linux under a locale whose codec is not UTF-8, Python
# spells file names in that codec, while the event, read as UTF-8, spells its
# cwd as Claude Code wrote it. The hook spells the cwd back from its UTF-8
# bytes there, so a project under a folder named past ASCII still has its turn
# counted when no state dir is injected. The C locale with UTF-8 mode and
# locale coercion off spells file names in ASCII on Linux, so that case runs
# there; the others run where they are installed.
_FILE_NAME_CODECS = [
    pytest.param(
        {"LC_ALL": "C", "LANG": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}, "ascii", id="c-locale"
    ),
    pytest.param({"LC_ALL": "zh_CN.gb18030", "LANG": "zh_CN.gb18030"}, "gb18030", id="gb18030-locale"),
    pytest.param({"LC_ALL": "zh_TW.BIG5", "LANG": "zh_TW.BIG5"}, "big5", id="big5-locale"),
    pytest.param({"LC_ALL": "ja_JP.eucjp", "LANG": "ja_JP.eucjp"}, "euc_jp", id="euc-jp-locale"),
]


def _file_name_codec(env: dict[str, str]) -> str:
    probe = subprocess.run(
        [sys.executable, "-c", "import codecs, sys; print(codecs.lookup(sys.getfilesystemencoding()).name)"],
        env=env,
        capture_output=True,
        text=True,
    )
    return probe.stdout.strip()


def _run_on_a_folder_named_past_ascii(hook: Path, tmp_path: Path, codec_env: dict[str, str], codec: str) -> Path:
    """Run hook on a Stop event whose cwd is a project under a folder named
    past ASCII, with no state dir injected; return that project's state dir."""
    if os.name != "posix":
        pytest.skip("Windows keeps file names as UTF-16")
    env = _locale_env(tmp_path, codec_env)
    found = _file_name_codec(env)
    if found != codec:
        pytest.skip(f"file names are spelled in {found or 'nothing'} here, not {codec}")
    project = tmp_path / "\u9879\u76ee" / "project"
    impl = _story_project(project)
    data = json.dumps({"hook_event_name": "Stop", "cwd": str(project)}, ensure_ascii=False).encode("utf-8")
    proc = subprocess.run([sys.executable, str(hook)], input=data, cwd=tmp_path, capture_output=True, env=env)
    assert proc.returncode == 0 and proc.stdout == b"", proc.stderr
    return impl


@pytest.mark.parametrize("codec_env,codec", _FILE_NAME_CODECS)
def test_a_stop_event_cwd_named_past_ascii_counts_the_turn_whatever_the_file_name_codec(
    tmp_path: Path, codec_env: dict[str, str], codec: str
) -> None:
    """The turn is counted for a project under a folder named past ASCII, as
    under a UTF-8 locale."""
    impl = _run_on_a_folder_named_past_ascii(HOOK, tmp_path, codec_env, codec)
    assert _turns(impl, "S1") == 1


@pytest.mark.parametrize("codec_env,codec", _FILE_NAME_CODECS)
def test_mutant_that_reads_the_cwd_as_text_loses_the_turn(
    tmp_path: Path, codec_env: dict[str, str], codec: str
) -> None:
    """Twin: with the cwd used as the event spells it, the folder is not found
    and the turn goes uncounted, so the spelling back is what counts it."""
    src = HOOK.read_text(encoding="utf-8")
    anchor = "impl = _impl_artifacts(_as_file_name(cwd) if cwd else cwd)"
    assert anchor in src
    mutant = tmp_path / "mutant_budget_stop.py"
    mutant.write_text(src.replace(anchor, "impl = _impl_artifacts(cwd)", 1), encoding="utf-8")
    impl = _run_on_a_folder_named_past_ascii(mutant, tmp_path, codec_env, codec)
    assert not (impl / ".budget-S1.json").exists()
