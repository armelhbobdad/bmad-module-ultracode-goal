#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the process identity lib/ucg_records.py reads: the walk from a
kernel script to the `claude` process it runs under, a process's start time,
and whether a recorded process still runs.

Linux gives the process table as files under /proc, any other system through
`/bin/ps`. Both readers run here on real processes: on Linux a case whose id
starts with `through-ps` makes the library take the system for macOS, and the
`ps` of this machine answers. On macOS `ps` is the only reader, so those cases
repeat the others there.

- `test_stand_in_chain_finds_ancestor`: a real process named `claude` (a link
  of that name to a shell, as Claude Code's own install is a link to a file of
  another name) starts a shell that starts a script, and the walk the script
  makes ends at it; with one such process inside another, at the nearest one.
- `test_a_version_of_claude_code_is_claude`: a process started by the path of
  the file an install keeps a version in, `claude/versions/<version>`, whose
  name is then the version, is a `claude` process to the walk: a real one, and
  one `ps` shows by its path. Another program named by a version is none, and
  the walk goes on to the `claude` process above it.
- `test_start_time_reading_stable`: two readings of one real process are
  equal, also when two other processes make them in other time zones and
  locales, and through a `ps` that answers in its caller's.
- `test_start_time_forms_a_record_path_part`: the start time is an integer the
  resolver takes as part of a record's file name.
- `test_recorded_claude_chain_replayed`: each chain the probe recorded in a
  real session (`fixtures/probes/process-walk-linux.json`), written as a
  process table in a temporary folder, resolves to the ancestor it recorded.
- `test_walk_without_an_ancestor_gives_its_chain`: a walk that finds none
  returns the pids and names it walked: to the top, to a parent that is gone,
  round a loop, to an entry it cannot read, and none at all with no table.
- `test_process_names_are_read_whole`: a name with spaces and parentheses, and
  the base name of the path `ps` gives.
- `test_pid_reuse_reads_gone`: a live pid with another start time reads gone,
  as do a process that ended, one that ended and is not yet reaped, and one
  reaped between the opening of its entry and the read.
- `test_undecidable_reads_live`: a table or an entry that cannot be read or
  understood, and a recorded identity that is none, read live.

Every test loads the library inside its own body, never at import time, and
stops each process it starts.

Stdlib + pytest only.
"""

from __future__ import annotations

import builtins
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_PROBE = Path(__file__).resolve().parent / "fixtures" / "probes" / "process-walk-linux.json"

_LINUX = sys.platform == "linux"
_DEADLINE = 60  # seconds a chain, or the end of a process, is waited for
_TARGET = 4242  # the pid of a process only a table in a temporary folder holds


def _library():
    """The library, loaded inside a test's body."""
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from lib import ucg_records

    return ucg_records


def _through_ps(monkeypatch) -> None:
    """Make the library read the table as it does on any system but Linux."""
    monkeypatch.setattr(sys, "platform", "darwin")


# ---------------------------------------------------------------------------
# Real processes
# ---------------------------------------------------------------------------


@pytest.fixture
def started():
    """Start a process that sleeps; each one is ended and reaped when the test ends."""
    processes = []

    def start() -> subprocess.Popen:
        process = subprocess.Popen(["/bin/sleep", str(2 * _DEADLINE)], stdin=subprocess.DEVNULL)
        processes.append(process)
        return process

    yield start
    for process in processes:
        process.kill()
        process.wait()


_SHELL_STEP = 'echo "$0 $$"; "$@"; exit $?'

# What the script at the end of a chain does: walk, and print what it found.
_WALKER = """\
import json, os, sys

sys.path.insert(0, sys.argv[1])
from lib import ucg_records

if sys.argv[2] == "ps":
    sys.platform = "darwin"
walk = ucg_records.walk_to_claude()
found = walk.ancestor
print(json.dumps({
    "script": os.getpid(),
    "chain": [entry.pid for entry in walk.chain],
    "names": [entry.name for entry in walk.chain],
    "ancestor": found and list(found),
    "read_by_pid": found and list(ucg_records.process_entry(found.pid)),
}))
"""


def _program(tmp_path: Path, path: str) -> Path:
    """A shell that lies at `path` below `tmp_path`: a link of the name `claude`, as an install puts on PATH, and for
    any other name a file of its own, since Linux shows the file a link leads to."""
    program = tmp_path / path
    program.parent.mkdir(parents=True, exist_ok=True)
    if program.name != "claude":
        shutil.copy("/bin/bash", program)
    elif not program.is_symlink():
        program.symlink_to("/bin/bash")
    return program


def _run_chain(tmp_path: Path, reader: str, *programs: str) -> tuple[list[tuple[str, int]], dict]:
    """Run `sh` > script below each of `programs`, the outermost first, with a `sh` after each: the name and the pid
    each shell printed, outermost first, and what the script printed. Every process of the chain is ended."""
    walker = tmp_path / "walker.py"
    walker.write_text(_WALKER, encoding="utf-8")
    command = [sys.executable, "-I", "-S", "-B", str(walker), str(_SCRIPTS), reader]
    for program in (_program(tmp_path, path) for path in reversed(programs)):
        command = [str(program), "-c", _SHELL_STEP, program.name, "/bin/sh", "-c", _SHELL_STEP, "sh", *command]
    chain = subprocess.Popen(
        command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True
    )
    try:
        out, err = chain.communicate(timeout=_DEADLINE)
    finally:
        try:
            os.killpg(chain.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):  # the group ended with the chain
            pass
        chain.wait()
    assert chain.returncode == 0, err
    *shells, answer = out.splitlines()
    printed = [(name, int(pid)) for name, pid in (line.split() for line in shells)]
    assert printed[0] == (Path(programs[0]).name, chain.pid)
    return printed, json.loads(answer)


@pytest.mark.parametrize(
    ("reader", "nested"),
    [
        pytest.param("own", False, id="one-claude-process"),
        pytest.param("own", True, id="one-claude-process-inside-another"),
        pytest.param("ps", False, id="through-ps-one-claude-process"),
        pytest.param("ps", True, id="through-ps-one-claude-process-inside-another"),
    ],
)
def test_stand_in_chain_finds_ancestor(reader, nested, tmp_path):
    shells, seen = _run_chain(tmp_path, reader, *["claude"] * (2 if nested else 1))
    assert [name for name, _ in shells] == ["claude", "sh"] * (2 if nested else 1)
    nearest, shell = (pid for _, pid in shells[-2:])
    assert seen["chain"] == [seen["script"], shell, nearest]
    assert seen["names"][1:] == ["sh", "claude"]
    pid, parent, name, start_time = seen["ancestor"]
    assert (pid, name) == (nearest, "claude")
    assert parent == (shells[1][1] if nested else os.getpid())
    assert isinstance(start_time, int)
    # The hook reads the same process by its pid: both must name one identity.
    assert seen["read_by_pid"] == seen["ancestor"]


# The path of the file an install keeps a version of Claude Code in, and another program's named by a version.
_VERSIONED, _OTHER_VERSIONED = "share/claude/versions/2.1.352", "share/sample-tool/versions/2.1.352"


@pytest.mark.parametrize("reader", ["a-real-process", "through-ps"])
@pytest.mark.parametrize("program", ["claude-code-by-its-versioned-path", "another-program-named-by-a-version"])
def test_a_version_of_claude_code_is_claude(program, reader, tmp_path, monkeypatch):
    path = _VERSIONED if program.startswith("claude-code") else _OTHER_VERSIONED
    if reader == "a-real-process":
        shells, seen = _run_chain(tmp_path, "own", "claude", path)
        (_, above), (_, _), (name, versioned), (_, shell) = shells
        assert name == "2.1.352"
        walked, ancestor = seen["chain"], seen["ancestor"][0]
        expected = [seen["script"], shell, versioned]
    else:
        library = _library()
        rows = [(os.getpid(), 33, "python3"), (33, 32, f"/opt/sample dir/{path}"), (32, 31, "-zsh"), (31, 1, "/opt/sample/claude")]
        lines = [f"{pid} {parent} S+ Fri Dec 18 14:02:03 2026     {printed}" for pid, parent, printed in rows]
        _ps_table(library, monkeypatch, tmp_path, lines, own=False)
        walk = library.walk_to_claude()
        walked, ancestor = [entry.pid for entry in walk.chain], walk.ancestor.pid
        versioned, above, expected = 33, 31, [os.getpid(), 33]
    taken = versioned if program.startswith("claude-code") else above
    assert ancestor == taken
    assert walked[: len(expected)] == expected and walked[-1] == taken


# What a second process does: read one process's start time, and print it.
_READER = """\
import sys

sys.path.insert(0, sys.argv[1])
from lib import ucg_records

if sys.argv[2] == "ps":
    sys.platform = "darwin"
print(ucg_records.process_entry(int(sys.argv[3])).start_time)
"""

# Two callers whose clocks and languages differ from each other's and from UTC.
_CALLERS = ({"TZ": "AAA-9", "LC_ALL": "C"}, {"TZ": "BBB8", "LC_ALL": "en_US.UTF-8"})


def _read_elsewhere(tmp_path: Path, reader: str, pid: int, variables: dict[str, str]) -> int:
    script = tmp_path / "reader.py"
    script.write_text(_READER, encoding="utf-8")
    done = subprocess.run(
        [sys.executable, "-I", "-S", "-B", str(script), str(_SCRIPTS), reader, str(pid)],
        env={**os.environ, **variables},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=_DEADLINE,
    )
    assert done.returncode == 0, done.stderr
    return int(done.stdout)


# A `ps` that prints its dates in its caller's time zone and language, as the one of macOS does, and refuses any
# other command line: a BSD `ps` reads `-o pid=,ppid=` as one column headed `,ppid=`, and cuts a name without `-ww`.
_CALLERS_PS = """\
#!/bin/sh
[ "$*" = "-A -ww -o pid= -o ppid= -o stat= -o lstart= -o comm=" ] || exit 1
hour=23
[ "$TZ" = UTC0 ] && hour=14
date="Fr. 18 Dez. $hour:02:03 2026"
[ "$LC_ALL" = C ] && date="Fri Dec 18 $hour:02:03 2026"
echo "{own} 1 S+ $date     /bin/sample"
echo "{target} 1 Ss $date     /opt/sample/bin/claude"
"""


@pytest.mark.parametrize(
    "case",
    [
        "read-twice",
        "read-by-two-other-processes",
        "through-ps-read-by-two-other-processes",
        "ps-answering-as-its-caller-reads",
    ],
)
def test_start_time_reading_stable(case, tmp_path, monkeypatch, started):
    library = _library()
    if case == "ps-answering-as-its-caller-reads":
        _through_ps(monkeypatch)
        _ps_stand_in(library, monkeypatch, tmp_path, _CALLERS_PS.format(own=os.getpid(), target=_TARGET))
        expected = int(datetime(2026, 12, 18, 14, 2, 3, tzinfo=timezone.utc).timestamp())
        for variables in _CALLERS:
            for name, value in variables.items():
                monkeypatch.setenv(name, value)
            assert library.process_entry(_TARGET).start_time == expected
        return
    process = started()
    if case == "read-twice":
        first = library.process_entry(process.pid)
        assert first.pid == process.pid
        assert first.parent == os.getpid()
        assert library.process_entry(process.pid).start_time == first.start_time
        return
    reader = "ps" if case.startswith("through-ps") else "own"
    if reader == "ps":
        _through_ps(monkeypatch)
    here = library.process_entry(process.pid).start_time
    readings = [_read_elsewhere(tmp_path, reader, process.pid, variables) for variables in _CALLERS]
    # Linux's ps adds the time since boot to the time of the boot, which the kernel corrects with the clock, so two
    # readings can stand a second apart there; a system whose own reader is ps keeps the time itself.
    slack = 1 if reader == "ps" and _LINUX else 0
    assert all(abs(reading - here) <= slack for reading in readings), (here, readings)
    if reader == "ps":
        assert abs(here - time.time()) < 2 * _DEADLINE


@pytest.mark.parametrize("case", ["own-reader", "through-ps"])
def test_start_time_forms_a_record_path_part(case, tmp_path, monkeypatch, started):
    library = _library()
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "base"))
    if case == "through-ps":
        _through_ps(monkeypatch)
    entry = library.process_entry(started().pid)
    path = library.record_path(
        "handoff-slot", tmp_path / "common", pid=entry.pid, start_time=entry.start_time, command_hash="sample"
    )
    assert path.name == f"{entry.pid}-{entry.start_time}-sample.json"
    assert str(entry.start_time).isdigit()


# ---------------------------------------------------------------------------
# Process tables written in a temporary folder
# ---------------------------------------------------------------------------


def _stat(pid: object, parent: object, name: str, start_time: object, state: str = "S") -> str:
    """A `stat` entry as Linux writes it: 52 fields, each one this check does not give holding its own number."""
    fields = [str(number) for number in range(1, 53)]
    fields[0], fields[1], fields[2], fields[3], fields[21] = str(pid), f"({name})", state, str(parent), str(start_time)
    return " ".join(fields) + "\n"


def _proc_table(library, monkeypatch, root: Path, entries: dict[int, str], own: str | None = None) -> None:
    """Make the library read `entries`, one `stat` text per pid, as the table; `self` names this process, or `own`."""
    monkeypatch.setattr(sys, "platform", "linux")
    for pid, text in {"self": own or _stat(os.getpid(), 1, "sample", 7), **entries}.items():
        (root / str(pid)).mkdir(parents=True)
        (root / str(pid) / "stat").write_text(text, encoding="utf-8")
    monkeypatch.setattr(library, "_PROC", str(root))


def _ps_stand_in(library, monkeypatch, folder: Path, script: str) -> None:
    """Make the library start a `ps` that runs `script`."""
    stand_in = folder / "sample-ps"
    stand_in.write_text(script, encoding="utf-8")
    stand_in.chmod(0o755)
    monkeypatch.setattr(library, "_PS", str(stand_in))


_PRINT_LATE = "import sys, time; time.sleep(5); sys.stdout.write(open(sys.argv[1]).read())"


def _ps_table(
    library, monkeypatch, folder: Path, lines: list[str], own: bool = True, status: int = 0, late: bool = False
) -> None:
    """Make the library read `lines` as what `ps` prints, with a line for this process unless `own` is False; a
    `late` one prints them after five seconds."""
    _through_ps(monkeypatch)
    printed = folder / "sample-ps-lines"
    mine = [f"{os.getpid()} 1 S+ Fri Dec 18 14:02:03 2026     /opt/sample/bin/python3"] if own else []
    printed.write_text("\n".join([*mine, *lines]) + "\n", encoding="utf-8")
    script = f"/bin/cat '{printed}'\nexit {status}\n"
    if late:  # in the one process the library starts, so ending it leaves none behind
        script = f"exec '{sys.executable}' -I -S -c '{_PRINT_LATE}' '{printed}'\n"
    _ps_stand_in(library, monkeypatch, folder, f"#!/bin/sh\n{script}")


_RECORDED_CELLS = {
    "current-version-default-mode": ("2.1.337", "default"),
    "current-version-accept-edits-mode": ("2.1.337", "acceptEdits"),
    "floor-version-default-mode": ("2.1.295", "default"),
    "floor-version-accept-edits-mode": ("2.1.295", "acceptEdits"),
}


@pytest.mark.parametrize("cell", list(_RECORDED_CELLS))
def test_recorded_claude_chain_replayed(cell, tmp_path, monkeypatch):
    library = _library()
    cells = json.loads(_PROBE.read_text(encoding="utf-8"))["cells"]
    assert sorted((row["claude_code_version"], row["mode"]) for row in cells) == sorted(_RECORDED_CELLS.values())
    row = next(row for row in cells if (row["claude_code_version"], row["mode"]) == _RECORDED_CELLS[cell])
    recorded = row["chain"]
    entries = {
        entry["pid"]: _stat(entry["pid"], above["pid"], entry["name"], entry["start_time"])
        for entry, above in zip(recorded, [*recorded[1:], {"pid": 0}])
    }
    script = recorded[0]["pid"]
    _proc_table(library, monkeypatch, tmp_path / "proc", entries, own=entries[script])
    monkeypatch.setattr(os, "getpid", lambda: script)
    walk = library.walk_to_claude()
    found = walk.ancestor
    assert {"pid": found.pid, "name": found.name, "start_time": found.start_time} == row["ancestor"]
    assert str(found.pid) == row["claude_pid"]
    walked = [{"pid": entry.pid, "name": entry.name, "start_time": entry.start_time} for entry in walk.chain]
    assert walked == recorded[: recorded.index(row["ancestor"]) + 1]


# What a walk that finds no `claude` above it returns: the entries of the table above this process (whose parent is
# 31), and the pids and names walked, this process first.
_MINE = (None, "sample")
_NO_ANCESTOR = {
    "to-the-top": (
        {31: _stat(31, 30, "sh", 5), 30: _stat(30, 0, "sample-init", 1)},
        [_MINE, (31, "sh"), (30, "sample-init")],
    ),
    "to-a-parent-that-is-gone": ({31: _stat(31, 30, "sh", 5)}, [_MINE, (31, "sh")]),
    "round-a-loop": (
        {31: _stat(31, 30, "sh", 5), 30: _stat(30, 31, "sample-shell", 4)},
        [_MINE, (31, "sh"), (30, "sample-shell")],
    ),
    "to-an-entry-that-cannot-be-read": (
        {31: _stat(31, 30, "sh", 5), 30: "30 (claude", 29: _stat(29, 0, "claude", 1)},
        [_MINE, (31, "sh")],
    ),
    "to-a-claude-process-that-ended": (
        {31: _stat(31, 30, "sh", 5), 30: _stat(30, 1, "claude", 1, state="Z")},
        [_MINE, (31, "sh")],
    ),
    "past-a-name-that-only-starts-with-claude": (
        {31: _stat(31, 30, "claude-helper", 5), 30: _stat(30, 0, "sample-init", 1)},
        [_MINE, (31, "claude-helper"), (30, "sample-init")],
    ),
}


@pytest.mark.parametrize("case", [*_NO_ANCESTOR, "from-a-process-named-claude", "with-no-process-table", "through-ps-to-the-top"])
def test_walk_without_an_ancestor_gives_its_chain(case, tmp_path, monkeypatch):
    library = _library()
    if case == "through-ps-to-the-top":
        _ps_table(
            library,
            monkeypatch,
            tmp_path,
            [
                f"{os.getpid()} 31 S+ Fri Dec 18 14:02:03 2026     python3",
                "   31    30 Ss   Fri Dec 18 14:02:01 2026     -zsh",
                "   30     0 Ss   Fri Dec  4 04:05:06 2026     /sbin/launchd",
            ],
            own=False,
        )
        expected = [(os.getpid(), "python3"), (31, "-zsh"), (30, "launchd")]
    elif case == "with-no-process-table":
        monkeypatch.setattr(sys, "platform", "linux")
        monkeypatch.setattr(library, "_PROC", str(tmp_path / "absent"))
        expected = []
    else:
        # A process is not its own ancestor, whatever its name.
        name = "claude" if case == "from-a-process-named-claude" else "sample"
        above, walked = _NO_ANCESTOR.get(case) or _NO_ANCESTOR["to-the-top"]
        mine = _stat(os.getpid(), 31, name, 7)
        _proc_table(library, monkeypatch, tmp_path / "proc", {os.getpid(): mine, **above}, own=mine)
        expected = [(os.getpid(), name), *walked[1:]]
    walk = library.walk_to_claude()
    assert walk.ancestor is None
    assert [(entry.pid, entry.name) for entry in walk.chain] == expected


_PROC_NAMES = {
    "with-a-space": "tmux: server",
    "with-parentheses": "(sd-pam)",
    "with-the-shape-of-an-entry": "a) S 1 (b",
    "with-claude-inside-it": "b (claude",
}
_PS_NAMES = {
    "through-ps-the-link-a-program-was-started-by": ("/home/sample/.local/bin/claude", "claude"),
    "through-ps-a-bare-name": ("claude", "claude"),
    "through-ps-a-path-with-spaces": ("/Applications/Sample App.app/Contents/MacOS/Sample App", "Sample App"),
    "through-ps-a-name-with-a-control-character": ("/opt/sample/bin/claude\x0bhelper", "claude\x0bhelper"),
}


@pytest.mark.parametrize("case", [*_PROC_NAMES, *_PS_NAMES, "of-a-real-process"])
def test_process_names_are_read_whole(case, tmp_path, monkeypatch):
    library = _library()
    if case == "of-a-real-process":
        odd = _PROC_NAMES["with-the-shape-of-an-entry"]
        (tmp_path / odd).symlink_to("/bin/bash")
        # The shell waits in `read`, so it is there while its entry is read.
        process = subprocess.Popen(
            [str(tmp_path / odd), "-c", "echo up; read line; exit 0"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
        )
        try:
            assert process.stdout.readline() == b"up\n"
            entry = library.process_entry(process.pid)
        finally:
            process.kill()
            process.communicate()
        assert (entry.pid, entry.parent, entry.name) == (process.pid, os.getpid(), odd)
        return
    if case in _PROC_NAMES:
        name = _PROC_NAMES[case]
        _proc_table(library, monkeypatch, tmp_path / "proc", {_TARGET: _stat(_TARGET, 31, name, 99)})
        assert library.process_entry(_TARGET) == (_TARGET, 31, name, 99)
        return
    printed, name = _PS_NAMES[case]
    _ps_table(library, monkeypatch, tmp_path, [f" {_TARGET}    31 Ss   Fri Dec  4 04:05:06 2026     {printed}"])
    start_time = int(datetime(2026, 12, 4, 4, 5, 6, tzinfo=timezone.utc).timestamp())
    assert library.process_entry(_TARGET) == (_TARGET, 31, name, start_time)


# ---------------------------------------------------------------------------
# Gone, or live
# ---------------------------------------------------------------------------


def _ends_by_the_deadline(library, pid: int, start_time: int) -> bool:
    """Whether the process reads gone before the deadline: a killed process ends a moment after the signal."""
    deadline = time.monotonic() + _DEADLINE / 4
    while library.process_is_live(pid, start_time):
        if time.monotonic() > deadline:
            return False
        time.sleep(0.01)
    return True


_REAL_ENDS = ("live-pid-with-another-start-time", "process-that-ended", "process-that-ended-and-is-not-reaped")


@pytest.mark.parametrize(
    "case",
    [
        *_REAL_ENDS,
        *(f"through-ps-{case}" for case in _REAL_ENDS),
        pytest.param(
            "process-reaped-while-its-entry-is-read",
            marks=pytest.mark.skipif(not _LINUX, reason="only Linux gives each process an entry of its own"),
        ),
        "entry-of-a-dead-process",
        "through-ps-ended-process-with-no-start-time",
    ],
)
def test_pid_reuse_reads_gone(case, tmp_path, monkeypatch, started):
    library = _library()
    if case == "entry-of-a-dead-process":
        _proc_table(library, monkeypatch, tmp_path / "proc", {_TARGET: _stat(_TARGET, 1, "claude", 99, state="X")})
        assert library.process_is_live(_TARGET, 99) is False
        return
    if case == "through-ps-ended-process-with-no-start-time":
        _ps_table(library, monkeypatch, tmp_path, [f"{_TARGET} 1 Z+ -     (claude)"])
        assert library.process_is_live(_TARGET, 99) is False
        return
    if case.startswith("through-ps-"):
        _through_ps(monkeypatch)
    process = started()
    start_time = library.process_entry(process.pid).start_time
    assert library.process_is_live(process.pid, start_time) is True
    if case.endswith("live-pid-with-another-start-time"):
        # Far enough that no correction of the clock brings one to the other (see the slack above).
        for other in (start_time - 3600, start_time + 3600):
            assert library.process_is_live(process.pid, other) is False
        assert process.poll() is None
    elif case.endswith("process-that-ended"):
        process.kill()
        process.wait()
        assert library.process_is_live(process.pid, start_time) is False
    elif case.endswith("process-that-ended-and-is-not-reaped"):
        process.kill()
        assert _ends_by_the_deadline(library, process.pid, start_time)
        os.kill(process.pid, 0)  # raises when the pid is free: the entry is still there, not reaped
    else:
        entry = f"/proc/{process.pid}/stat"

        def open_then_reap(path, *args, **kwargs):
            handle = builtins.open(path, *args, **kwargs)
            if path == entry:
                process.kill()
                process.wait()
            return handle

        monkeypatch.setattr(library, "open", open_then_reap, raising=False)
        assert library.process_is_live(process.pid, start_time) is False


# The line `ps` prints for a process that is there, as macOS prints it.
_PS_LINE = f"{_TARGET} 1 Ss Fri Dec 18 14:02:03 2026     /opt/sample/bin/claude"
# Each entry of a table that cannot be understood.
_PROC_ENTRIES = {
    "empty-entry": "",
    "entry-with-no-name": f"{_TARGET} S 1 4 5",
    "entry-cut-short": f"{_TARGET} (claude) S 1 1",
    "entry-whose-start-time-is-no-number": _stat(_TARGET, 1, "claude", "soon"),
}
_PS_LINES = {
    "ps-line-with-a-pid-alone": f"{_TARGET}",
    "ps-line-cut-short": f"{_TARGET} 1 Ss Fri Dec",
    "ps-line-with-no-name": f"{_TARGET} 1 Ss Fri Dec 18 14:02:03 2026",
    "ps-line-with-a-month-of-another-language": _PS_LINE.replace("Dec", "Dez"),
    "ps-line-with-no-such-day": _PS_LINE.replace("18", "32"),
    "ps-line-with-a-time-cut-short": _PS_LINE.replace("14:02:03", "14:02"),
}
# A recorded identity that is none, where the table holds no such process.
_RECORDED = {
    "recorded-pid-missing": None,
    "recorded-pid-that-is-text": str(_TARGET),
    "recorded-pid-that-is-true": True,
    "recorded-pid-of-no-process": 0,
    "recorded-pid-below-zero": -1,
}


@pytest.mark.parametrize(
    "case",
    [
        "no-process-table",
        "table-of-other-process-ids",
        "entry-that-cannot-be-read",
        *_PROC_ENTRIES,
        "no-ps",
        "ps-that-fails",
        "ps-that-answers-too-late",
        "ps-without-this-process",
        *_PS_LINES,
        *_RECORDED,
    ],
)
def test_undecidable_reads_live(case, tmp_path, monkeypatch):
    library = _library()
    target, root = _TARGET, tmp_path / "proc"
    if case == "no-process-table":
        monkeypatch.setattr(sys, "platform", "linux")
        monkeypatch.setattr(library, "_PROC", str(root))
    elif case == "table-of-other-process-ids":
        # The table of another process namespace: it names this process by another pid.
        _proc_table(library, monkeypatch, root, {}, own=_stat(os.getpid() + 1, 1, "sample", 7))
    elif case == "entry-that-cannot-be-read":
        _proc_table(library, monkeypatch, root, {})
        (root / str(_TARGET) / "stat").mkdir(parents=True)  # no file, so not even root reads it
    elif case in _PROC_ENTRIES:
        _proc_table(library, monkeypatch, root, {_TARGET: _PROC_ENTRIES[case]})
    elif case == "no-ps":
        _through_ps(monkeypatch)
        monkeypatch.setattr(library, "_PS", str(tmp_path / "absent"))
    elif case == "ps-that-fails":
        _ps_table(library, monkeypatch, tmp_path, [], status=1)
    elif case == "ps-that-answers-too-late":
        # Waited for, it would show a table the process is gone from.
        _ps_table(library, monkeypatch, tmp_path, [], late=True)
        monkeypatch.setattr(library, "_PS_TIMEOUT", 0.2)
    elif case == "ps-without-this-process":
        _ps_table(library, monkeypatch, tmp_path, ["1 0 Ss Fri Dec 18 14:02:03 2026     /sbin/launchd"], own=False)
    elif case in _PS_LINES:
        _ps_table(library, monkeypatch, tmp_path, [_PS_LINES[case]])
    else:
        _proc_table(library, monkeypatch, root, {})
        target = _RECORDED[case]
    assert library.process_is_live(target, 99) is True
    # The caller that must tell "cannot be decided" from "runs" reads the entry itself.
    with pytest.raises(library.ProcessTableError):
        library.process_entry(target)


@pytest.mark.parametrize("recorded", [None, "99", True], ids=["missing", "as-text", "that-is-true"])
def test_a_recorded_start_time_that_is_none_reads_live_while_its_pid_runs(recorded, tmp_path, monkeypatch):
    library = _library()
    _proc_table(library, monkeypatch, tmp_path / "proc", {_TARGET: _stat(_TARGET, 1, "claude", 7)})
    assert library.process_is_live(_TARGET, 7) is True
    assert library.process_is_live(_TARGET, 8) is False
    assert library.process_is_live(_TARGET, recorded) is True
    # With no process of that pid, no start time is needed to tell.
    assert library.process_is_live(_TARGET + 1, recorded) is False


def test_one_entry_that_cannot_be_read_leaves_the_others_decided(tmp_path, monkeypatch):
    library = _library()
    _ps_table(library, monkeypatch, tmp_path, [_PS_LINE, f"{_TARGET + 1} 1 Ss soon", "a line of no process", ""])
    start_time = int(datetime(2026, 12, 18, 14, 2, 3, tzinfo=timezone.utc).timestamp())
    assert library.process_is_live(_TARGET, start_time) is True
    assert library.process_is_live(_TARGET, start_time + 1) is False
    assert library.process_is_live(_TARGET + 2, start_time) is False
