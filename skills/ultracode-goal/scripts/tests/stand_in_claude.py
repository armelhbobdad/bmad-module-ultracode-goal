"""A stand-in Claude Code session, for the tests of the guard's handoff slots.

A kernel script finds its `claude` process by walking up its own parent chain,
and takes the handoff slot UCG's guard wrote for its call under that process's
pid and start time. A test that starts one must not depend on what runs above
pytest: a real `claude` on a developer's machine, none in CI. So each call here
runs below a process of the test's own named `claude`, a link of that name to
`bash`, the nearest one above the script wherever the suite runs.

- `session(...)` does what a session does with one tool call: it starts the
  armed guard's hook command on the hook input, with CLAUDE_PID naming the
  stand-in, then, as its next child, a shell that runs the command. It returns
  the stand-in's pid and start time, what the guard answered, the slots that
  stood there before the command ran, and the finished command. With no guard
  the command runs as one the guard never saw. `edit` is a Python program run
  between the two in a process of its own, on the folder that holds the slots.
  `options` are words added at the end of the stand-in's own command line, where
  a script reads the options the session was started with: the shell takes them
  as words it never looks at. `start` is the folder the stand-in starts in.
- `handed(...)` is the argv that starts a call below a stand-in which first
  writes the call's slot itself, as the guard does for a call it lets through:
  what `conftest.py`'s `run` starts a story start with on a pinned repository,
  where the test is about something else than the slot.
- `slot_name` and `words_hash` state the slot's key on their own, not through
  the kernel's code: the pid, the start time and the sha256 of the command's
  words, from the script path onward, as a JSON list.

The processes it starts load the kernel's record modules themselves, and only
what they held before the slots existed. Every value is invented.

Stdlib only.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

_SCRIPTS = Path(__file__).resolve().parents[1]
_TIMEOUT = 180  # seconds
# The session id, the tool call's id and the agent id of every hook input a test makes.
SESSION_ID = "sample-session"
TOOL_USE_ID = "sample-tool-use"
AGENT_ID = "sample-agent"
# How long a slot counts, as the release states it.
FRESH_SECONDS = 120

# Prints the pid and the start time of the process whose pid it is given.
_IDENTITY = """\
import json
import sys

sys.path.insert(0, sys.argv[1])
from lib import ucg_records

claude = ucg_records.process_entry(int(sys.argv[2]))
print(json.dumps([claude.pid, claude.start_time]))
"""
# One tool call of a session: the hook command on its input, then the command, each a child of this shell.
_ONE_CALL = """\
python=$1 identity=$2 scripts=$3 seen=$4 slots=$5 guard=$6 edit=$7 command=$8
"$python" -I -S -B -c "$identity" "$scripts" "$$" > "$seen/claude" || exit 97
if [ -n "$guard" ]; then
  CLAUDE_PID=$$ /bin/sh -c "$guard" < "$seen/event" > "$seen/guard-output" 2> "$seen/guard-errors"
  echo "$?" > "$seen/guard-exit"
fi
if [ -n "$edit" ]; then
  "$python" -I -S -B -c "$edit" "$slots" "$scripts" "$$" || exit 98
fi
if [ -d "$slots" ]; then
  /bin/cp -R "$slots" "$seen/slots" || exit 99
fi
/bin/bash --norc --noprofile -c "$command"
exit $?
"""
# Writes the slot of the call it is given, for the process whose pid it is given, on the repository of a folder.
_WRITE_SLOT = """\
import hashlib
import json
import sys

sys.path.insert(0, sys.argv[1])
from lib import record_io, ucg_records

claude, common_dir = ucg_records.process_entry(int(sys.argv[2])), ucg_records.find_common_dir(sys.argv[3])
digest = hashlib.sha256(json.dumps(sys.argv[5 + int(sys.argv[4]) :]).encode("ascii")).hexdigest()
identity = {"pid": claude.pid, "start_time": claude.start_time, "command_hash": digest}
path = ucg_records.record_path("handoff-slot", common_dir, **identity)
path.parent.mkdir(parents=True, exist_ok=True)
names = {"session_id": "sample-session", "tool_use_id": "sample-tool-use", "agent_id": None}
record_io.replace(path, {"schema": 1, **names, **identity, "written_at": record_io.utc_time()})
"""
# The slot first, then the call, each a child of this shell.
_SLOT_THEN_CALL = """\
python=$1 write=$2 scripts=$3 folder=$4 head=$5
shift 5
"$python" -I -S -B -c "$write" "$scripts" "$$" "$folder" "$head" "$@" </dev/null || exit 97
"$@"
exit $?
"""


class Seen(NamedTuple):
    """One tool call of a stand-in session: the stand-in's pid and start time, the guard's exit code and output (None
    with no guard), the slots that stood there before the command ran, and the finished command."""

    pid: int
    start_time: int
    guard_exit: int | None
    guard_output: str | None
    slots: dict[str, dict]
    done: subprocess.CompletedProcess


def words_hash(words: list[str]) -> str:
    """The command hash of a call whose words from the script path onward are `words`."""
    return hashlib.sha256(json.dumps(words).encode("ascii")).hexdigest()


def slot_name(pid: int, start_time: int, words: list[str]) -> str:
    return f"{pid}-{start_time}-{words_hash(words)}.json"


def slots_folder(repo: Path) -> Path:
    """The folder the slots of the pinned repository at `repo`, a main checkout, lie in."""
    pin = json.loads((repo / ".git" / "ucg" / "pin.json").read_text(encoding="utf-8"))
    return Path(pin["state_root"]) / "runs" / "handoff"


def slots(folder: Path) -> dict[str, dict]:
    """Every file of a slots folder by its name, with the record it holds; none where the folder is absent."""
    if not folder.is_dir():
        return {}
    return {path.name: json.loads(path.read_text(encoding="utf-8")) for path in sorted(folder.iterdir())}


def hook_input(command: str, cwd: Path, **changed) -> dict:
    """The input of a PreToolUse hook on a Bash call of `command` by a subagent, with `changed` in place; a key
    changed to None is left out."""
    event = {
        "session_id": SESSION_ID,
        "transcript_path": "/sample/transcript.jsonl",
        "cwd": str(cwd),
        "permission_mode": "default",
        "agent_id": AGENT_ID,
        "agent_type": "general-purpose",
        "hook_event_name": "PreToolUse",
        "tool_name": "Bash",
        "tool_input": {"command": command},
        "tool_use_id": TOOL_USE_ID,
        **changed,
    }
    return {name: value for name, value in event.items() if value is not None}


def _claude(folder: Path) -> str:
    """A program named `claude` in a folder of its own below `folder`: a link to bash, which runs what it is given."""
    link = folder / "sample-claude" / "claude"
    if not link.is_symlink():
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to("/bin/bash")
    return str(link)


def handed(folder: Path, project_root: Path, argv: list[str], head: int) -> list[str]:
    """The argv that starts the call `argv`, whose script path stands after its first `head` words, below a stand-in
    which first writes the call's slot on the repository of `project_root`."""
    given = [sys.executable, _WRITE_SLOT, str(_SCRIPTS), str(project_root), str(head)]
    return [_claude(folder), "--norc", "--noprofile", "-c", _SLOT_THEN_CALL, "claude", *given, *argv]


def session(
    folder: Path,
    repo: Path,
    env: dict,
    command: str,
    *,
    guard: str = "",
    event: dict | None = None,
    edit: str = "",
    options: tuple[str, ...] = (),
    start: Path | None = None,
) -> Seen:
    """One tool call of a stand-in session in the pinned repository `repo`: `guard`, the armed hook command, on the
    input `event` (a Bash call of `command` when it is None), then `command`. The stand-in's command line ends with
    `options`, and it starts in the folder `start`, `repo` when None."""
    seen = folder / f"sample-call-{len(list(folder.glob('sample-call-*')))}"
    seen.mkdir(parents=True)
    (seen / "event").write_text(json.dumps(event or hook_input(command, repo)), encoding="utf-8")
    given = [sys.executable, _IDENTITY, str(_SCRIPTS), str(seen), str(slots_folder(repo)), guard, edit, command]
    done = subprocess.run(
        [_claude(folder), "--norc", "--noprofile", "-c", _ONE_CALL, "claude", *given, *options],
        cwd=start or repo,
        env={name: value for name, value in env.items() if name != "CLAUDE_PID"},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=_TIMEOUT,
    )
    assert done.returncode not in (97, 98, 99), (done.returncode, done.stderr)
    pid, start_time = json.loads((seen / "claude").read_text(encoding="utf-8"))
    answered = (int((seen / "guard-exit").read_text()), (seen / "guard-output").read_text()) if guard else (None, None)
    return Seen(pid, start_time, *answered, slots(seen / "slots"), done)
