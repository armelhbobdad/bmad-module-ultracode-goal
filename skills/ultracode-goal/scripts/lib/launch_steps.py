#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""The steps of the segment launch that `rearm.py` is to run too, as functions.

A shared kernel module, not a command: scripts import it as
``from lib import launch_steps``. `preflight_check.py` runs the launch from its
default mode; the code a launch step and `rearm.py` are to share lives here.

Step 3, ``interpreter_and_tool_paths(project_root, common_dir)``, makes the
state root when it is absent, chooses the interpreter, and looks for ``git``
and ``gh`` on PATH, at every launch. It returns the chosen interpreter's start
path, real path and version (``interpreter``), whether the account can write
the start path and the real path (``account_can_write``), and the ``git`` and
``gh`` paths and real paths with the real path of git's ``--exec-path`` folder
(``tool_paths``), a tool PATH does not give recorded as absent (None). When
no candidate is inside the range it removes each folder it made on the way to
the state root, deepest first, while it is empty, one non-recursive ``rmdir``
each and never a tree delete, so the refusal writes nothing, and raises
``NoInterpreter``.

The chooser, ``choose_interpreter(repository, state_root, recorded=None)``:

- keeps ``recorded`` while its start path runs and reports a version inside
  the range, on the terms a search's answer is taken on;
- otherwise runs ``uv python find --system --no-project --no-config
  --python-preference only-system '>=3.11,<3.16'``, then the same with uv's
  default preference, each from the state root as its working folder, so no
  project file (``.venv``, ``.python-version``, ``uv.toml``, ``pyvenv.cfg``)
  steers the search, and takes the first answer that reports a version inside
  the range when it runs, is no virtual environment (one whose ``sys.prefix``
  differs from its ``sys.base_prefix``), and whose real path, and the folder
  uv found it in, lie outside the repository; an answer inside the repository
  is never started;
- when the account can write the executable that answer's start path leads
  to, or the folder that holds the start path, runs the same search once more
  with PATH cut to the folders of PATH the account cannot write, and takes
  that answer when there is one;
- raises ``NoInterpreter`` when no answer is taken, a uv that cannot start or
  never answers among the causes: its words name the range and the command
  that installs a Python inside it, typed in a terminal.

The start path is absolute and named for the minor version: the path uv
returned when it is named ``python3.<minor>``, else its sibling of that name
with the same real path, else the real path. A version is inside the range by
its minor, so a pre-release of a minor inside it is inside it. The chooser runs
each candidate isolated (``-I -B``) to read its version and prefixes; uv is
found on PATH as ``git`` is, and neither is pinned.

``on_path(name)`` reads PATH as every kernel git call does on a repository
with no pin copy 1 (``lib/git_call.py``): only an absolute folder counts,
other than the current folder.

Step 7, ``write_segment_record(common_dir, segment_id, entries)``, is the one
function that writes the segment record, ``segments/<segment id>/segment.jsonl``
under the state root: it appends each entry in order, each carrying the schema
and the segment. A launch writes the result of step 3 there as the entries
``interpreter`` and ``tool-paths``, and a pin break one entry of its own; every
reader of a field takes it from the latest entry that holds it, a field whose
value is null held by none.

``read_log(path, schema)`` reads a log the launch reads: every entry in order,
none where the log is absent, and none, with a line on stderr, where it cannot
be read. The step log, ``resolve/step-log.jsonl`` under the state root, is
read so by ``step_log_entries(common_dir)``. Its entries
of the kinds ``boundary-declaration``, ``pin-break-ruling`` and
``broken-state-ruling`` (``TRIGGER_KINDS``, by the key ``entry``) are the ones
a launch consumes, by writing the sha256 of each entry's line, as the record
writer writes it, under ``consumed_step_log_entries`` (``CONSUMED_KEY``) in its
carrier.

Step 10, ``list_step_log(common_dir, segment_id, since=...)``, lists every
step-log entry since the last pin: from where the latest listing of the
segment ``since`` names (the previous segment's at a new segment's launch, the
current one's at a pin break; the first entry when there is none, or when the
log is now shorter) to the log's end. It appends that listing, its positions
``from`` and ``to`` and its entries, to ``segments/<segment id>/step-log-listing.jsonl``
and returns it with its digest, the sha256 of its line.

Stdlib only; POSIX only.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from lib import pin_common, record_io
from lib.git_call import git_call
from lib.ucg_records import record_path, state_root

# The tested range: its lowest minor, and the first minor not tested.
LOWEST = (3, 11)
FIRST_UNTESTED = (3, 16)
RANGE = f">={LOWEST[0]}.{LOWEST[1]},<{FIRST_UNTESTED[0]}.{FIRST_UNTESTED[1]}"
# The command that installs the newest minor inside the range.
INSTALL = f"uv python install {FIRST_UNTESTED[0]}.{FIRST_UNTESTED[1] - 1}"

# The search, its preferences in the order they run, and what a candidate reports when it runs.
_SEARCH = ("python", "find", "--system", "--no-project", "--no-config")
_PREFERENCES = (("--python-preference", "only-system"), ())
_PROBE = (
    "import json, platform, sys; "
    'print(json.dumps({"version": platform.python_version(), "prefix": sys.prefix, "base_prefix": sys.base_prefix}))'
)
_TIMEOUT = 120
_MINOR = re.compile(r"(\d+)\.(\d+)")


class NoInterpreter(Exception):
    """No candidate inside the range: the refusal, its words naming the range and the way out."""


def _refusal() -> NoInterpreter:
    return NoInterpreter(
        f"UCG found no Python inside the tested range {RANGE} to record: uv's search, run from the state root "
        "with no project and no configuration, found none inside it that is no virtual environment and lies "
        f"outside the repository. Install a Python inside the range, typed in a terminal (for example `{INSTALL}`), "
        "then run preflight again."
    )


def in_range(version: str) -> bool:
    """Whether `version`, as `platform.python_version()` writes it, is inside the tested range, by its minor."""
    match = _MINOR.match(version)
    return match is not None and LOWEST <= (int(match[1]), int(match[2])) < FIRST_UNTESTED


def on_path(name: str) -> str | None:
    """The executable `name` in the first absolute folder of PATH that holds one, the current folder left out."""
    here = os.path.realpath(os.getcwd())
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        if not os.path.isabs(folder) or os.path.realpath(folder) == here:
            continue
        candidate = os.path.join(folder, name)
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def account_can_write(path: str) -> bool:
    """Whether the account can write the file `path` names or the folder that holds it."""
    return os.access(path, os.W_OK) or os.access(os.path.dirname(path), os.W_OK)


def start_path(found: str, version: str) -> str:
    """The start path of the interpreter uv found at `found`, whose version is `version`: `found`'s sibling
    named for the minor, `found` itself when it is so named, while it has `found`'s real path; else that real
    path."""
    match = _MINOR.match(version)
    sibling = os.path.join(os.path.dirname(found), f"python{match[1]}.{match[2]}")
    real = os.path.realpath(found)
    return sibling if os.path.realpath(sibling) == real else real


# ---------------------------------------------------------------------------
# The chooser
# ---------------------------------------------------------------------------


def _probe(path: str, cwd) -> dict:
    """What the interpreter at `path` reports when it runs isolated; empty when it does not answer."""
    try:
        done = subprocess.run(
            [path, "-I", "-B", "-c", _PROBE],
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=_TIMEOUT,
        )
        answer = json.loads(done.stdout)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return {}
    return answer if done.returncode == 0 and isinstance(answer, dict) else {}


def _inside(path: str, folder: str) -> bool:
    return os.path.commonpath([path, folder]) == folder


def _taken(found: str, repository: str, cwd) -> dict | None:
    """The interpreter at `found`, when the chooser can take it; None when it refuses it. One inside the
    repository is refused before it is started."""
    real = os.path.realpath(found)
    if _inside(real, repository) or _inside(os.path.realpath(os.path.dirname(found)), repository):
        return None
    answer = _probe(found, cwd)
    if not in_range(str(answer.get("version"))) or answer.get("prefix") != answer.get("base_prefix"):
        return None
    return {"start_path": start_path(found, answer["version"]), "real_path": real, "version": answer["version"]}


def _search(uv: str, repository: str, cwd, env) -> dict | None:
    """The first answer of the search, system interpreters only, then uv's default preference, that the chooser
    takes; None when it takes none."""
    for preference in _PREFERENCES:
        try:
            done = subprocess.run(
                [uv, *_SEARCH, *preference, RANGE],
                cwd=cwd,
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=_TIMEOUT,
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        for found in done.stdout.splitlines():
            taken = _taken(found, repository, cwd)
            if taken is not None:
                return taken
    return None


def _unwritable_path() -> str:
    """PATH cut to its folders the account cannot write."""
    folders = os.environ.get("PATH", "").split(os.pathsep)
    return os.pathsep.join(folder for folder in folders if not os.access(folder, os.W_OK))


def choose_interpreter(repository, state_root, recorded: dict | None = None) -> dict:
    """The interpreter to record: its start path, real path and version. Raises NoInterpreter."""
    repository = os.path.realpath(repository)
    if recorded is not None:
        kept = _taken(recorded["start_path"], repository, state_root)
        if kept is not None:
            return kept
    uv = on_path("uv")
    if uv is None:
        raise _refusal()
    chosen = _search(uv, repository, state_root, None)
    if chosen is not None and account_can_write(chosen["start_path"]):
        again = _search(uv, repository, state_root, dict(os.environ, PATH=_unwritable_path()))
        if again is not None:
            chosen = again
    if chosen is None:
        raise _refusal()
    return chosen


# ---------------------------------------------------------------------------
# The git and gh paths
# ---------------------------------------------------------------------------


def _real(path: str | None) -> str | None:
    return os.path.realpath(path) if path is not None else None


def tool_paths() -> dict:
    """The `git` and `gh` PATH gives and their real paths, and the real path of git's `--exec-path` folder; a tool
    PATH does not give, None."""
    git, gh = on_path("git"), on_path("gh")
    exec_path = None
    if git is not None:
        exec_path = _real(git_call(["git", "--exec-path"], cwd=None, write=False, text=True, timeout=_TIMEOUT).stdout.strip())
    return {"git": git, "git_real_path": _real(git), "gh": gh, "gh_real_path": _real(gh), "git_exec_path": exec_path}


# ---------------------------------------------------------------------------
# Step 3
# ---------------------------------------------------------------------------


def _top_level(project_root) -> str:
    """The checkout that holds `project_root`: the first folder at or above its real path that holds a `.git`."""
    folder = Path(os.path.realpath(project_root))
    return str(next(candidate for candidate in (folder, *folder.parents) if os.path.lexists(candidate / ".git")))


def _make(folder: Path) -> list[Path]:
    """Make `folder` and each missing folder above it; the folders made, the topmost first."""
    missing = []
    while not os.path.lexists(folder):
        missing.append(folder)
        folder = folder.parent
    for made in reversed(missing):
        made.mkdir()
    return missing[::-1]


def interpreter_and_tool_paths(project_root, common_dir) -> dict:
    """Launch step 3 on the repository at `project_root`, whose git common dir is `common_dir`. Raises
    NoInterpreter, having removed each folder it made."""
    root = state_root(common_dir)
    made = _make(root)
    try:
        chosen = choose_interpreter(_top_level(project_root), root)
    except NoInterpreter:
        for folder in reversed(made):
            with contextlib.suppress(OSError):
                os.rmdir(folder)
        raise
    return {
        "interpreter": chosen,
        "account_can_write": {
            "start_path": account_can_write(chosen["start_path"]),
            "real_path": account_can_write(chosen["real_path"]),
        },
        "tool_paths": tool_paths(),
    }


# ---------------------------------------------------------------------------
# Step 7: the segment record
# ---------------------------------------------------------------------------


def write_segment_record(common_dir, segment_id: str, entries: list[dict]) -> None:
    """Launch step 7: append `entries`, in order, to the segment record of `segment_id`, each carrying the schema and
    the segment; the one function that writes the segment record."""
    path = record_path("segment-record", common_dir, segment_id=segment_id, name=pin_common.SEGMENT_RECORD)
    path.parent.mkdir(parents=True, exist_ok=True)
    for entry in entries:
        record_io.append(path, {**entry, "schema": pin_common.SEGMENT_SCHEMA, "segment": segment_id})


# ---------------------------------------------------------------------------
# The step log, and step 10: its listing since the last pin
# ---------------------------------------------------------------------------

# The step-log entry kinds a launch consumes, by the key `entry`.
BOUNDARY_DECLARATION = "boundary-declaration"
PIN_BREAK_RULING = "pin-break-ruling"
BROKEN_STATE_RULING = "broken-state-ruling"
TRIGGER_KINDS = (BOUNDARY_DECLARATION, PIN_BREAK_RULING, BROKEN_STATE_RULING)
# The key a carrier holds the hashes of the step-log entries it consumes under.
CONSUMED_KEY = "consumed_step_log_entries"
# The listing's name in its segment's folder, and the key its digest stands under in the segment record.
STEP_LOG_LISTING = "step-log-listing"
LISTING_DIGEST_KEY = "step_log_listing_digest"
STEP_LOG_SCHEMA = 1
LISTING_SCHEMA = 1


def read_log(path, schema: int) -> list[dict]:
    """Every entry of the log at `path`; none when it is absent, and none, with a line on stderr, when it cannot be
    read."""
    try:
        return record_io.read_lines(path, schema=schema)
    except FileNotFoundError:
        return []
    except (OSError, record_io.RecordError) as error:
        print(f"UCG could not read {path} ({error}); the launch reads it as holding no entry", file=sys.stderr)
        return []


def step_log_entries(common_dir) -> list[dict]:
    """Every entry of the step log, in order."""
    return read_log(record_path("step-log", common_dir), STEP_LOG_SCHEMA)


def list_step_log(common_dir, segment_id: str, *, since: str | None) -> tuple[dict, str]:
    """Launch step 10: store the listing of every step-log entry since the last pin in the folder of `segment_id`,
    the last pin being the latest listing of the segment `since`; the listing, and its digest."""
    entries = step_log_entries(common_dir)
    start = 0
    # With no segment `since` there is no listing to read: its path names none, and it is absent.
    listed = read_log(record_path("segment-record", common_dir, segment_id=str(since), name=STEP_LOG_LISTING), LISTING_SCHEMA)
    # A log now shorter than the last listing names no place to start from: every entry is listed.
    if listed and listed[-1]["to"] <= len(entries):
        start = listed[-1]["to"]
    listing = {
        "schema": LISTING_SCHEMA,
        "segment": segment_id,
        "listed_at": record_io.utc_time(),
        "from": start,
        "to": len(entries),
        "entries": entries[start:],
    }
    path = record_path("segment-record", common_dir, segment_id=segment_id, name=STEP_LOG_LISTING)
    path.parent.mkdir(parents=True, exist_ok=True)
    record_io.append(path, listing)
    return listing, pin_common.entry_hash(listing)
