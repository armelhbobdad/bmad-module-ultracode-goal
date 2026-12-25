#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""The steps of the segment launch, some of which `rearm.py` runs too, as functions.

A shared kernel module, not a command: scripts import it as
``from lib import launch_steps``. `preflight_check.py` runs the launch from its
default mode; the code a launch step and `rearm.py` share lives here (step 3,
the chooser, step 4 and the checkout's top, ``top_level(project_root)``).
The tested range and the command that installs a Python inside it are
``lib/start_check.py``'s, which every kernel script's version check reads.

Step 3, ``interpreter_and_tool_paths(project_root, common_dir, recorded=None)``,
makes the state root when it is absent, chooses the interpreter, and takes the
``git`` and ``gh`` paths. ``recorded`` is what a later launch keeps: the
fields of step 3 (``RECORDED_FIELDS``) the record of the previous segment, or
at a pin break of the current one, holds (``recorded_fields``), or the start
path alone, which ``rearm.py`` hands it. The chooser gets its interpreter when
it holds a start path; each of ``git`` and ``gh`` is the path it holds while
a program can still start there (an absolute path to an executable file, the
rule every kernel git call and the guard read the recorded ``git`` by), and
otherwise the one PATH gives, so a tool with no recorded path, one recorded
as absent and one whose recorded path is gone or cannot start (a link to
nothing, a folder or a file that cannot run among them) are looked for on
PATH again, and the path recorded is the one that runs. It returns the
chosen interpreter's start path, real path and version (``interpreter``),
whether the account can write the start path and the real path
(``account_can_write``), and the ``git`` and ``gh`` paths and real paths with
the real path of git's ``--exec-path`` folder (``tool_paths``), a tool neither
gives recorded as absent (None). When no candidate is inside the range it
removes each folder it made on the way to the state root, deepest first, while
it is empty, one non-recursive ``rmdir`` each and never a tree delete, so the
refusal writes nothing, and raises ``NoInterpreter``.

``recorded_fields(common_dir, segment_id)`` reads the fields of step 3 the
segment record of ``segment_id`` holds, each from the latest entry that holds
it, a field whose value is null held by none; none where that segment has no
record (a first launch); with ``nulls=True``, each from the latest entry that
names it, a null value included, which is what the last launch recorded.
``changed_fields(recorded, found)`` is what a later launch prints of step 3's
result ``found``, told against that reading: each of those fields whose value
differs from the one ``recorded`` holds, so a tool recorded as absent is
printed once as gone and once as found again, the interpreter's start path, real
path and version and the ``git`` and ``gh`` paths and real paths, with the old
and the new value; none where ``recorded`` holds no field.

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

Step 4, ``arm(project_root, common_dir, start_path)``, is the one function
that writes UCG's hook wiring and its allow rules into the local settings files,
``.claude/settings.local.json`` of the checkout at ``project_root`` and, in a
linked worktree, that of the main checkout, whose hooks and allow rules Claude Code
applies there too: into the one that holds UCG's hooks; into both, the worktree's own
first, where both hold the same commands; into the main checkout's alone where the
two hold different ones; and into the worktree's own where neither holds any
(``settings_layers.local_files``). In each it
removes every hook item whose command names ``guard_pretooluse.py`` or
``budget_stop.py``, under any event, 8.0.0's command form included, with each
group that held only those, and arms both hooks in the kernel start
form, the common dir as the one argument each hook command passes
(``hook_command``)::

    <start path> -I -S -B <skill-root>/scripts/hooks/<name>.py <common dir>

each path as a kernel call writes it (``start_check.quoted``): as
``shlex.quote`` writes it, bare where that function leaves it bare and else in
single quotes, a single quote inside one written ``'"'"'``, with an empty quote
pair between a character past ASCII and an ASCII digit right after it, which a
shell under a GB18030 locale would otherwise read, with the quote after the
digit, as one character. A session that takes the start path from the guard's
hook command so writes it as the allow rule and the guard's kernel-form rule
read it. With
no environment assignment, so the guard reads its values from the segment
record: the guard in a group of its own on the all-tools matcher ``*`` with
``"onFailure": "block"``, the Stop hook in a group of its own with no
``onFailure``, which Claude Code ignores there. The skill root is the one this
module lies in. In ``permissions.allow`` it keeps every rule but those of an
earlier arming of this repository, the kernel-form rule of each start path an
entry of any of its segment records holds (``recorded_start_paths``), and
the rule it writes, so a rule of that form for another interpreter, which no
record holds, is the operator's own and stays; it appends the rule of the
kernel start form (``allow_rule``), in the form the allow-rule probe recorded
as matching: ``Bash(<start path> -I -S -B:*)``, the start path as
``shlex.quote`` writes it, bare where that function leaves it bare and else in
single quotes, with an empty quote pair between a character past ASCII and an
ASCII digit right after it (``start_check.quoted``), as a kernel call writes
it; the ``uv run`` rule the first launch is started under stays
beside it. Before that rule it writes one for each of the ``entries`` it is given, the
commands the run values hold under ``allowlist_commands`` (``allowlist_entries``):
``Bash(<entry>:*)``, the entry exactly as it stands (``entry_rule``), in the entries'
order, one that comes twice once, and one the file holds already left where it is. The
rule of an entry it is not given stays, so a command dropped from the configuration
keeps its rule, and a rule taken out by hand stands again after the next arming that is
given its entry. A segment launch gives the entries of the run values it records, a pin
break those its segment's record holds once its own option is in it, and ``rearm.py``
those of the record it takes the start path from; where the values hold no such key, or
no list of texts under it, no entry is given, and ``no_allowlist(values, source)`` is the
one line that says so. No person approved these rules, so ``arming_rules(common_dir)``,
which tells them by the start paths and the entries the segment records hold, is what the
listings of saved approvals leave out. Every other key stays as it was. It writes a
file whole, hooks and rules in one write, through a new file in its folder renamed onto
it, with the mode of the file it replaces (a new file is readable by its owner alone).
A file that is no JSON object, or whose ``hooks``, an event's list, a group, a hook item,
``permissions.allow`` or a rule in it has another type than the one Claude
Code reads, is refused with ``ArmingError``, which names the file and the way out:
``read_settings(project_root)`` reads every file to write so before a launch writes
anything, refuses there too on the other file of a linked worktree where that one is
there and holds no JSON object, since which files to write is not known then, and
``arm`` takes what it read. ``armed_settings(settings, start_path,
common_dir, skill_root)`` is what ``arm`` writes in one, computed and not written, so
``rearm.py`` can hash the file as a re-arm on the recorded start path would
leave it, naming this copy's hook scripts or another copy's.

Step 7, ``write_segment_record(common_dir, segment_id, entries)``, is the function
a launch, a pin break and a re-arm write the segment record through,
``segments/<segment id>/segment.jsonl`` under the state root: it appends each
entry in order, each carrying the schema and the segment. One entry of that record
is appended by other means: the ``boundary`` entry of a declaration
(``BOUNDARY_ENTRY``), which ``resolve_write.py`` appends as it does every record
of its steps. A launch writes the result of step 3 there as the entries
``interpreter`` and ``tool-paths``, and a pin break one entry of its own; the
``interpreter`` entry, a pin break's and a re-arm's hold what was armed too
(``armed_fields``): the checkout, the project's place below its top and the skill
root; every
reader of a field takes it from the latest entry that holds it, a field whose
value is null held by none.

``read_log(path, schema)`` reads a log the launch reads: every entry in order,
and none where the log is absent. Where it cannot be read, or an entry of it
carries a schema a newer UCG release wrote, it raises, naming the file and the
reason or that release: it never reads such a log as holding no entry, which
would set what a launch consumed pending again. ``refuse_unreadable_logs(common_dir, since)``
reads, so, every log the launch and ``rearm.py`` read: the step log, the record
of each segment, and the step-log listings of the segment they list the step
log from; both call it under the launch lock before they write anything.
The step log, ``resolve/step-log.jsonl`` under the state root, is
read so by ``step_log_entries(common_dir)``. Its entries
of the kinds ``boundary-declaration``, ``pin-break-ruling`` and
``broken-state-ruling`` (``TRIGGER_KINDS``, by the key ``entry``) are the ones
a launch consumes, by writing the sha256 of each entry's line, as the record
writer writes it, under ``consumed_step_log_entries`` (``CONSUMED_KEY``) in its
carrier. Two hands write the step log: ``resolve_write.py``, the one kernel
script that does, through a step of `/ucg-resolve`, and the operator, who
appends an entry of those kinds in a terminal outside the session, as the line a
refusal names where no armed guard of UCG's can write the handoff slot of that
step (``way_to_entry``, ``slot_writer``, ``pin_common.resolve_step``). So a line there that holds only white
space (a file made with ``echo >``, a blank line an editor leaves) is no
entry, a last line an editor saved with no line feed is read as a whole line,
and a line that does not read, after the last whole entry too, or that UCG
cannot write back as a line (a NaN, a lone surrogate), refuses naming the line
by its place in the file and the way out of mending or removing it outside the
session (``STEP_LOG_WAY_OUT``), where a log UCG alone writes names its lines
put back as UCG wrote them (``LOG_WAY_OUT``). A piece an append of
``resolve_write.py`` cut off refuses the log in the same words, until the next
write of that script names it, since the piece can be a line the operator typed;
the refusal names that write too, as the second way out (``PIECE_WAY_OUT``).
``attested(common_dir, path, entries)`` is the one rule for a record only an
attended step writes: it counts where a step-log entry names its log and its
sha256 under ``records``, whatever that entry's kind, and for nothing where none
does. For a tip ruling that entry must give the record's segment and commits too.
``start_lock(common_dir)`` has the story starts of one segment take turns.
``tip_record(common_dir, segment)`` reads the tip record of a segment and is the
one place that says whether it is lost, and why: gone, not readable, opening
with no entry a segment launch writes (``opening_entry``) or with that of another
segment, or written anew by a tip ruling that no
step-log entry names. The check of a story start, the start itself, the tip ruling
and the boundary summary each ask it, so none of them takes a lost record for one
that holds no entry.
An entry of the kind ``red-close`` (``RED_CLOSE``) is the close of a preflight
RED, which no launch consumes. ``red_closes(common_dir)`` gives those that
close a RED, by the id each names under ``red_id`` (``RED_ID_KEY``): only an
entry that holds that id whole and the ``session_id`` and ``written_at``
strings ``resolve_write.py`` writes, neither of them blank, and never one of a RED whose kind
``lib/vocab.py`` marks not overridable (``red_overridable(red_id)``).
``red_ids.py`` drops the REDs those entries close, and the RED-close step of
``resolve_write.py`` refuses a close of a RED one closes already.
``pending_entries(common_dir)`` gives the
entries no carrier holds the hash of, and refuses a carrier that holds no list of
hashes, ``unfinished(common_dir, current)``
whether the latest segment holds no completed launch, and
``launch_due(common_dir)`` whether preflight's segment launch is due, as
preflight and ``rearm.py`` both tell it.

Over a pin the pin library reads as broken (``pin_common.opt_in_state``), a
launch that is due writes a new pin in two cases alone
(``due_launch_over(common_dir)``): the step log holds a broken-state ruling no
launch has consumed (``clearing_entry``), or a launch or a pin break stopped
while it wrote the pin left the pair so (``half_written``), which that launch
completes. ``damaged_pin(common_dir, faults, folders)`` is the one sentence that
says a pin reads as broken: a story start, a per-story ``gate_eval.py`` call, the
close of an Epic and that launch's refusal each give it, with which files are at
fault, that a moved or a copied folder reads so too, and the ways out that work
as things stand (``broken_pin_ways``).

Step 10, ``list_step_log(common_dir, segment_id, since=...)``, lists every
step-log entry since the last pin: from where the latest listing of the
segment ``since`` that says where it ended, by an integer ``to``, and whose
pin completed, names (the previous segment's at a new segment's launch, the
current one's at a pin break; the first entry when there is none, or when the
log is now shorter) to the log's end. A listing's pin completed where the
segment's record holds its digest in the ``launch`` entry, in a ``pin-break``
entry the ``pin-break-consumed`` entry that closes it follows, or in another
entry (a ``rearm.py`` one) whose pin-history lines both copies hold
(``completed_listings``): a pin break or a re-arm stopped after its listing
leaves the entries it listed to the next one. It appends that listing, its positions
``from`` and ``to`` and its entries, to ``segments/<segment id>/step-log-listing.jsonl``
and returns it with its digest, the sha256 of its line.
``step_log_since(common_dir, since)`` reads where that listing would start,
and every entry, and writes nothing: ``rearm.py`` prints the entries since
the last pin before it writes.

Stdlib only; POSIX only.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import shlex
import stat
import subprocess
import tempfile
from pathlib import Path
from typing import NamedTuple

from lib import pin_common, record_io, settings_layers, ucg_records, vocab
from lib.ids import RED_ID, SEGMENT_ID
from lib.git_call import can_start, git_call
from lib.start_check import FIRST_UNTESTED, INSTALL, KERNEL_FLAGS, LOWEST, RANGE, quoted, recorded_start_path
from lib.ucg_records import (
    ARMED_CHECKOUT_KEY,
    ARMED_PLACE_KEY,
    STATE_ROOT_VARIABLE,
    old_root,
    path_below,
    record_path,
    state_root,
)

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


class StateRootUnmade(Exception):
    """The state root cannot be made: the refusal, its words naming the folder and the way out."""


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


def _kept(path: str | None) -> str | None:
    """`path`, a recorded path, while a program can still start there (can_start); None otherwise."""
    return path if can_start(path) else None


def tool_paths(recorded: dict | None = None) -> dict:
    """The `git` and `gh` paths and their real paths, and the real path of git's `--exec-path` folder: each tool at
    the path `recorded` holds while a program can still start there, else the one PATH gives; a tool neither gives,
    None."""
    recorded = recorded or {}
    git, gh = (_kept(recorded.get(name)) or on_path(name) for name in ("git", "gh"))
    exec_path = None
    if git is not None:
        exec_path = _real(git_call(["git", "--exec-path"], cwd=None, write=False, text=True, timeout=_TIMEOUT).stdout.strip())
    return {"git": git, "git_real_path": _real(git), "gh": gh, "gh_real_path": _real(gh), "git_exec_path": exec_path}


# ---------------------------------------------------------------------------
# Step 3
# ---------------------------------------------------------------------------


def top_level(project_root) -> str:
    """The checkout that holds `project_root`: the first folder at or above its real path that holds a `.git`."""
    folder = Path(os.path.realpath(project_root))
    return str(next(candidate for candidate in (folder, *folder.parents) if os.path.lexists(candidate / ".git")))


def _make(folder: Path) -> list[Path]:
    """Make `folder` and each missing folder above it; the folders made, the topmost first. One that another process
    made between finding it absent and making it (two first launches started together, say), a folder and no link
    where `mkdir` finds it there, counts as made, by that process, not this one."""
    missing = []
    while not os.path.lexists(folder):
        missing.append(folder)
        folder = folder.parent
    made = []
    for path in reversed(missing):
        try:
            path.mkdir()
        except FileExistsError:
            if path.is_symlink() or not path.is_dir():
                raise
            continue
        made.append(path)
    return made


def make_folders(folder) -> list:
    """Make `folder` and each folder above it that is absent; the folders made, the topmost first."""
    return _make(Path(folder))


# The file a launch holds a lock on under the state root, from its first reading of the segment folders to its last
# write: two preflights started together on one repository launch one after the other, the second reading what the
# first wrote, and a re-arm takes it after the operator's word, before it reads the records again and writes.
LAUNCH_LOCK = "launch.lock"


@contextlib.contextmanager
def launch_lock(common_dir):
    """Hold the launch lock of the repository whose git common dir is `common_dir`: an exclusive lock on LAUNCH_LOCK
    under its state root (record_io.held_lock), the state root made where it is absent. Where this made the state
    root and the work under the lock then ends in an error, the lock file and each folder this made that is left
    empty are removed again, as a first launch refused before it writes leaves no state root; a process that waited
    on that file then takes the lock on the one at its name. Raises StateRootUnmade where the state root cannot be
    made."""
    root = state_root(common_dir)
    lock = root / LAUNCH_LOCK
    while True:
        try:
            made = make_folders(root)
        except OSError as error:
            raise StateRootUnmade(unmade(root, error)) from None
        with record_io.held_lock(lock) as held:
            try:
                taken = os.path.samestat(os.fstat(held), os.stat(lock))
            except FileNotFoundError:
                taken = False
            if not taken:
                continue
            try:
                yield
            except BaseException:
                if made:
                    with contextlib.suppress(OSError):
                        lock.unlink()
                    for folder in reversed(made):
                        with contextlib.suppress(OSError):
                            os.rmdir(folder)
                raise
            return


def unmade(root, error: OSError) -> str:
    """The words of StateRootUnmade for the state root `root`, which `error` kept from being made."""
    return (
        f"UCG could not make its state root {root}: {error.strerror or error} on {error.filename or root}. Make "
        f"the folder above it one this account can write, or set {STATE_ROOT_VARIABLE} to the absolute path of "
        "such a folder, then run preflight again."
    )


def interpreter_and_tool_paths(project_root, common_dir, recorded: dict | None = None) -> dict:
    """Launch step 3 on the repository at `project_root`, whose git common dir is `common_dir`, keeping what
    `recorded` holds: the chooser keeps its interpreter on its terms when it holds a start path, and each `git` and
    `gh` path it holds is kept while a program can still start there. Raises NoInterpreter, having removed each folder it
    made, and StateRootUnmade where the state root cannot be made."""
    recorded = recorded or {}
    root = state_root(common_dir)
    try:
        made = _make(root)
    except OSError as error:
        raise StateRootUnmade(unmade(root, error)) from None
    try:
        chosen = choose_interpreter(top_level(project_root), root, recorded if recorded.get("start_path") else None)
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
        "tool_paths": tool_paths(recorded),
    }


# The fields of step 3 a later launch keeps and compares, as the segment record holds them: the interpreter's, then
# the git and gh paths and real paths.
RECORDED_FIELDS = ("start_path", "real_path", "version", "git", "git_real_path", "gh", "gh_real_path")


def recorded_fields(common_dir, segment_id: str | None, *, nulls: bool = False, root: Path | None = None) -> dict:
    """The fields of step 3 the segment record of `segment_id` holds, each from the latest entry that holds it, a
    field whose value is null held by none; none where that segment has no record. With `nulls`, each from the latest
    entry that names it, a null value included: what the last launch recorded, which its changes are told against. With
    `root`, that record is the one below that state root (ucg_records.old_root)."""
    # With no segment there is no record to read: its path names none, and it is absent.
    path = path_below(root, "segment-record", common_dir, segment_id=str(segment_id), name=pin_common.SEGMENT_RECORD)
    found = {}
    for entry in read_log(path, pin_common.SEGMENT_SCHEMA):
        for name in RECORDED_FIELDS:
            if isinstance(entry.get(name), str) or (nulls and name in entry and entry[name] is None):
                found[name] = entry[name]
    return found


# The prefix of an Epic branch's name where the segment's record holds none.
DEFAULT_EPIC_BRANCH_PREFIX = "ultracode/epic-"


def recorded_workflow_values(common_dir, segment_id: str | None, checkout: object = None) -> dict:
    """The run values the segment record of `segment_id` holds, as a run launched in `checkout` reads them and as the guard
    reads them for it: the folders of the project at their place there (ucg_records.workflow_values), or as recorded with
    no `checkout`, for a caller that reads no folder of them; empty where that segment has no record or holds no
    `workflow_values` object. A segment launch given no `--workflow-values` carries them into the new segment's record, as
    the checkout it is made in reads them."""
    if segment_id is None:
        return {}
    path = record_path("segment-record", common_dir, segment_id=str(segment_id), name=pin_common.SEGMENT_RECORD)
    return ucg_records.workflow_values(read_log(path, pin_common.SEGMENT_SCHEMA), checkout)


def epic_branch(values: dict, epic: str) -> str:
    """The name of the branch of the Epic `epic`, under the prefix the run values `values` (recorded_workflow_values) hold,
    else the default one."""
    prefix = values.get("epic_branch_prefix")
    return (prefix if isinstance(prefix, str) else DEFAULT_EPIC_BRANCH_PREFIX) + epic


def resolved_path(path_arg: str, project_root: Path) -> Path:
    """The folder or file a run value names: its {project-root} token expanded, a relative path taken from `project_root`."""
    resolved = path_arg.replace("{project-root}", str(project_root))
    path = Path(resolved)
    return path if path.is_absolute() else (project_root / path)


def project_root_of(common_dir, segment: str, checkout: str) -> Path:
    """The project root of a run launched in `checkout`: the folder that lies there where the project the latest arming
    entry of the segment `segment` names lies in its own checkout, the top in most projects. It is told from that entry,
    by the rule the folders of the run are read by (ucg_records.checkout_top), so it is known once the armed checkout is
    gone. The top where no entry arms one."""
    entries = pin_common.segment_entries(common_dir, segment) or ()
    armed = [entry for entry in entries if isinstance(entry.get(ARMED_CHECKOUT_KEY), str)]
    if not armed:
        return Path(checkout)
    return Path(checkout, _place(armed[-1][ARMED_CHECKOUT_KEY], armed[-1].get(ARMED_PLACE_KEY)))


def kept_fields(common_dir, previous: str | None) -> dict:
    """The fields of step 3 a launch that opens a new segment keeps (recorded_fields): those the record of the current
    segment `previous` holds. In a moved or a copied folder, those the current segment of the state root pin copy 1 still
    names holds, where that record holds any: the ones its hooks were armed on."""
    root = old_root(common_dir)
    left = {} if root is None else recorded_fields(common_dir, pin_common.current_segment(common_dir, root), root=root)
    return left or recorded_fields(common_dir, previous)


def changed_fields(recorded: dict, found: dict) -> list[dict]:
    """Each field of step 3 whose value in `found`, step 3's result, differs from the one `recorded` holds, with its
    old and its new value, in the order of RECORDED_FIELDS; none where `recorded` holds no field, as at a first
    launch."""
    if not recorded:
        return []
    now = {**found["interpreter"], **found["tool_paths"]}
    return [
        {"field": name, "old": recorded.get(name), "new": now.get(name)}
        for name in RECORDED_FIELDS
        if recorded.get(name) != now.get(name)
    ]


# ---------------------------------------------------------------------------
# Step 4: UCG's hooks and the allow rules
# ---------------------------------------------------------------------------

GUARD_HOOK, STOP_HOOK = settings_layers.GUARD_HOOK, settings_layers.STOP_HOOK
# The skill root this module lies in: <skill-root>/scripts/lib/launch_steps.py.
SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# The end of an allow rule of the kernel start form: an earlier arming's is replaced.
_RULE_END = " " + " ".join(KERNEL_FLAGS) + ":*)"
# The run value that holds the commands the arming writes an allow rule for, and the key of the line a launch's report and
# rearm.py print beside it where it gives none.
ALLOWLIST_KEY = "allowlist_commands"
ALLOWLIST_FALLBACK = f"{ALLOWLIST_KEY}_fallback"
_WAY_OUT = "Mend the file by hand, or move it aside, outside the session, then run preflight again."


class ArmingError(Exception):
    """A local settings file the arming cannot rewrite: the message names it, what was found and the way out."""


def hook_command(start_path: str, hook: str, common_dir, skill_root: str = SKILL_ROOT) -> str:
    """The command that starts the hook `hook` in the kernel start form, with `common_dir` as its one argument, each
    path as a kernel call writes it (`quoted`)."""
    script = os.path.join(skill_root, "scripts", "hooks", hook)
    return " ".join([quoted(start_path), *KERNEL_FLAGS, quoted(script), quoted(str(common_dir))])


def allow_rule(start_path: str) -> str:
    """The allow rule for every call in the kernel start form on the start path `start_path`, written as a kernel call
    writes it (`quoted`)."""
    return f"Bash({quoted(start_path)}{_RULE_END}"


def _texts(value) -> bool:
    return isinstance(value, list) and all(isinstance(entry, str) for entry in value)


def allowlist_entries(values) -> tuple[str, ...]:
    """The commands the run values `values` have the arming write an allow rule for: the list they hold under ALLOWLIST_KEY,
    each entry as it stands, where its every member is a text. None where one member is of another kind, for a value that
    is no list, where `values` hold no such key, and where they are no object."""
    held = values.get(ALLOWLIST_KEY) if isinstance(values, dict) else None
    return tuple(held) if _texts(held) else ()


def lone_surrogate_in(value) -> bool:
    """Whether a text anywhere in the JSON value `value`, a key of an object among them, holds a lone surrogate, which no
    record can hold: UTF-8 encodes none."""
    try:
        json.dumps(value, ensure_ascii=False).encode("utf-8")
    except UnicodeEncodeError:
        return True
    return False


LONE_SURROGATE = "a lone surrogate (an escape such as \\ud800 with no pair)"


def refused_value(values: dict, source: str) -> str | None:
    """What is wrong with the run values `values`, read from `source`, in one line with the way on, where one of them may not
    be recorded or armed with; None where each may. A value that holds a lone surrogate may not, since no record can hold
    it; and neither may an entry of ALLOWLIST_KEY, where that is a list of texts, that is empty or blank or holds a `*`: its
    rule (entry_rule) could allow far more than the one command a slip in the configuration meant. What is named of a value
    is written as JSON, so that no character of it breaks the line."""
    for key, value in values.items():
        if lone_surrogate_in([key, value]):
            return f"the run value {json.dumps(key)} in {source} holds {LONE_SURROGATE}, which no record can hold. The way on: give it without one"
    for number, entry in enumerate(allowlist_entries(values), 1):
        found = "is empty" if entry == "" else "is blank" if not entry.strip() else "holds a `*`" if "*" in entry else None
        if found is not None:
            return (
                f"entry {number} of {ALLOWLIST_KEY} in {source}, {json.dumps(entry)}, {found}, so its allow rule, "
                f"{json.dumps(entry_rule(entry))}, could allow far more than one command. The way on: give each command as "
                "its own words, with no `*`, since its rule allows whatever follows them"
            )
    return None


def no_allowlist(values: dict, source: str) -> str | None:
    """The one line that says why the arming writes no rule for the project's own commands, where the run values `values`,
    read from `source`, hold no ALLOWLIST_KEY, or no list of texts under it, and what follows; None where they hold one, an
    empty list too."""
    held = values.get(ALLOWLIST_KEY)
    if _texts(held):
        return None
    kinds = {type(None): "null", bool: "true or false", str: "a text", dict: "an object", list: "a list with a member that is no text"}
    if ALLOWLIST_KEY not in values:
        found = f"no {ALLOWLIST_KEY} in {source}"
    else:
        found = f"{ALLOWLIST_KEY} in {source} is {kinds.get(type(held), 'a number')}, not a list of texts"
    return (
        f"UltraCode-Goal: {found}, so the arming writes only the allow rule of UCG's own kernel calls, and Claude Code asks "
        "before the project's other commands where no other rule allows them."
    )


def entry_rule(entry: str) -> str:
    """The allow rule for the command `entry` of ALLOWLIST_KEY, alone or with a space and anything after it: the entry
    exactly as it stands, nothing trimmed, quoted or escaped."""
    return f"Bash({entry}:*)"


def entry_rules(entries) -> list[str]:
    """The allow rule of each of `entries` (entry_rule), in their order, the rule of one that comes twice once."""
    return list(dict.fromkeys(map(entry_rule, entries)))


def allowed_start_paths(settings: dict) -> list[str]:
    """The start path each allow rule of the kernel start form in `settings`, as `read_settings` read it, names (the
    rule `allow_rule` writes for it), in file order."""
    found = []
    for rule in settings.get("permissions", {}).get("allow", []):
        if not (rule.startswith("Bash(") and rule.endswith(_RULE_END)):
            continue
        try:
            words = shlex.split(rule[len("Bash(") : -len(_RULE_END)])
        except ValueError:
            continue
        if len(words) == 1 and os.path.isabs(words[0]) and allow_rule(words[0]) == rule:
            found.append(words[0])
    return found


def hook_roots(settings: dict) -> list[str]:
    """The skill root each of UCG's hook commands in `settings` names by an absolute path to its hook script
    (`<root>/scripts/hooks/<hook>`), in file order, the guard's first. A relative path, 8.0.0's form, names none."""
    roots: list[str] = []
    for event, hook in (("PreToolUse", GUARD_HOOK), ("Stop", STOP_HOOK)):
        tail = "/scripts/hooks/" + hook
        for group in settings.get("hooks", {}).get(event, []):
            for item in group.get("hooks", []):
                command = item.get("command")
                if not isinstance(command, str) or hook not in command:
                    continue
                try:
                    words = shlex.split(command)
                except ValueError:
                    continue
                roots += [word[: -len(tail)] for word in words if os.path.isabs(word) and word.endswith(tail)]
    return roots


def every_tool(matcher) -> bool:
    """Whether the matcher `matcher` of the group UCG's guard stands in selects every tool call, as the guard's has to: `*`,
    or none given. Anything narrower lets the calls of the other tools through unchecked."""
    return matcher is None or matcher == "*"


def refuses_when_it_fails(item: dict) -> bool:
    """Whether Claude Code refuses a tool call where the guard of the hook item `item` crashes, cannot start or times out."""
    return item.get("onFailure") == "block"


def rearmed_hashes(settings: dict, common_dir, scalar=None) -> frozenset[str]:
    """The hashes the manifest gives the local settings file that holds `settings`, as `read_settings` read it, armed
    again (armed_settings) on each start path and from each skill copy an arming of the repository whose git common
    dir is `common_dir` may have pinned it with: every start path a segment record holds or a kernel-form allow rule
    in `settings` names, since an arming keeps the rule of a start path no record holds, so a record lost since
    leaves it there; and this skill copy, every one a segment record names and every one UCG's hook commands in
    `settings` name. A file that differs from one an arming wrote only in UCG's hook commands, which every arming
    rewrites, hashes as that one did under one of them; the manifest leaves the allow list out, so which rules an arming
    writes there for the entries it is given changes no hash. `scalar` is the common dir those commands pass, `common_dir`
    where it is None."""
    starts = sorted(recorded_start_paths(common_dir) | set(allowed_start_paths(settings)))
    roots = sorted({SKILL_ROOT, *_recorded(common_dir, SKILL_ROOT_KEY), *_left_recorded(common_dir, SKILL_ROOT_KEY), *hook_roots(settings)})
    return frozenset(
        pin_common.local_settings_hash(json.dumps(armed_settings(settings, start, common_dir, root, scalar)).encode())
        for start in starts
        for root in roots
    )


def recorded_start_paths(common_dir) -> frozenset[str]:
    """Every start path an entry of a segment record of the repository whose git common dir is `common_dir` holds,
    in any segment: those an arming of this repository wrote a kernel-form allow rule for. In a moved or a copied folder,
    those the records below the state root pin copy 1 still names hold too. A record that cannot be read adds none."""
    return _recorded(common_dir, "start_path") | _left_recorded(common_dir, "start_path")


def arming_rules(common_dir) -> frozenset[str]:
    """Every allow rule UCG's arming wrote for the repository whose git common dir is `common_dir`, told by its segment
    records: the kernel-form rule of each start path (recorded_start_paths), and the rule of each entry of ALLOWLIST_KEY
    that the run values of any entry of a record hold, in any segment, those a later value took the place of among them. In
    a moved or a copied folder, those the records below the state root pin copy 1 still names hold too. A value that is no
    list of texts adds none, since no rule was written for it, and neither does a record that cannot be read."""
    root = old_root(common_dir)
    records = [_every_entry(common_dir), *([] if root is None else [_every_entry(common_dir, root)])]
    commands = {command for entries in records for entry in entries for command in allowlist_entries(entry.get(ucg_records.WORKFLOW_VALUES))}
    return frozenset({entry_rule(command) for command in commands} | {allow_rule(path) for path in recorded_start_paths(common_dir)})


def _left_recorded(common_dir, key: str) -> frozenset[str]:
    """_recorded of the state root a moved or a copied folder left behind (ucg_records.old_root); none anywhere else."""
    root = old_root(common_dir)
    return frozenset() if root is None else _recorded(common_dir, key, root)


def _recorded(common_dir, key: str, root: Path | None = None) -> frozenset[str]:
    """Every text an entry of a segment record of the repository whose git common dir is `common_dir` holds under
    `key`, in any segment. A record that cannot be read adds none. With `root`, the records below that state root."""
    return frozenset(entry[key] for entry in _every_entry(common_dir, root) if isinstance(entry.get(key), str))


def _every_entry(common_dir, root: Path | None = None) -> list[dict]:
    """Every entry of every segment record of the repository whose git common dir is `common_dir` that can be read. With
    `root`, of the records below that state root."""
    segments = path_below(root, "segment-record", common_dir, segment_id="any", name=pin_common.SEGMENT_RECORD).parent.parent
    try:
        names = os.listdir(segments)
    except OSError:
        return []
    found: list[dict] = []
    for name in names:
        if not pin_common.SEGMENT_ID.fullmatch(name):
            continue
        path = path_below(root, "segment-record", common_dir, segment_id=name, name=pin_common.SEGMENT_RECORD)
        with contextlib.suppress(OSError, record_io.RecordError):
            found += record_io.read_lines(path, schema=pin_common.SEGMENT_SCHEMA)
    return found


class ArmedFrom(NamedTuple):
    """What an arming in one checkout starts from, as read_settings read it: the local settings files of the checkout
    (settings_layers.LocalFiles), what each file it writes holds, by its path, and what the file the pin reads holds."""

    files: settings_layers.LocalFiles
    held: dict[Path, dict]
    settings: dict


def _refused(settings_file: Path, found: str) -> ArmingError:
    return ArmingError(f"UCG cannot arm its hooks in {settings_file}: {found}. {_WAY_OUT}")


def _rewritable(settings_file: Path) -> dict:
    """What the local settings file at `settings_file` holds, an empty object where there is none. Raises ArmingError for a
    file the arming cannot rewrite."""
    try:
        text = pin_common.file_bytes(settings_file).decode("utf-8")
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeDecodeError) as error:
        raise _refused(settings_file, f"it cannot be read ({type(error).__name__})") from None
    try:
        settings = json.loads(text)
    except (ValueError, RecursionError):  # RecursionError: JSON nested too deep
        raise _refused(settings_file, "it is no JSON") from None
    if not isinstance(settings, dict):
        raise _refused(settings_file, "it holds no JSON object")
    hooks = settings.get("hooks", {})
    if not isinstance(hooks, dict):
        raise _refused(settings_file, "its hooks are no object")
    for event, groups in hooks.items():
        if not isinstance(groups, list) or not all(isinstance(group, dict) for group in groups):
            raise _refused(settings_file, f"its {event} hooks are no list of objects")
        for group in groups:
            items = group.get("hooks", [])
            if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
                raise _refused(settings_file, f"a group of its {event} hooks holds no list of objects")
    permissions = settings.get("permissions", {})
    allow = permissions.get("allow", []) if isinstance(permissions, dict) else None
    if not isinstance(allow, list) or not all(isinstance(rule, str) for rule in allow):
        raise _refused(settings_file, "its permissions.allow is no list of strings")
    return settings


def read_settings(project_root) -> ArmedFrom:
    """What an arming in the checkout at `project_root` starts from, every file it writes read before it writes one. Raises
    ArmingError for a file to write that the arming cannot rewrite, and for one of the checkout's local settings files that
    is there and holds no settings object, whether it would be written or not: what it holds is not known, and so neither
    are the files to write."""
    files = settings_layers.local_files(project_root)
    for path, why in files.unread:
        # The words of a file to write; the ones it was found with where it has come to read since.
        _rewritable(path)
        raise _refused(path, why)
    held = {path: _rewritable(path) for path in files.written}
    # The file the pin reads is one of those written, by its own path or, behind a link, by the path the link leads to.
    return ArmedFrom(files, held, held[files.written[-1]])


def _write(settings_file: Path, settings: dict) -> None:
    """Write `settings` whole at `settings_file`, through a new file beside it renamed onto it, with the mode of the
    file it replaces (a new file is readable by its owner alone)."""
    try:
        mode = stat.S_IMODE(os.stat(settings_file).st_mode)
    except FileNotFoundError:
        mode = None
    settings_file.parent.mkdir(parents=True, exist_ok=True)
    handle, new_file = tempfile.mkstemp(prefix=f".{settings_file.name}.", suffix=".new", dir=settings_file.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(json.dumps(settings, indent=2) + "\n")
        if mode is not None:
            os.chmod(new_file, mode)
        os.replace(new_file, settings_file)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(new_file)
        raise


def armed_settings(settings: dict, start_path: str, common_dir, skill_root: str = SKILL_ROOT, scalar=None, entries=()) -> dict:
    """What step 4 writes in a local settings file that holds `settings`, as `read_settings` read it: UCG's hooks
    armed in the kernel start form on `start_path`, naming the hook scripts of `skill_root`, its allow rule, and the rule
    of each of `entries` (entry_rule). The common dir those commands pass is `scalar`, `common_dir` where it is None."""
    hooks = {}
    for event, groups in settings.get("hooks", {}).items():
        kept = []
        for group in groups:
            items = group.get("hooks", [])
            left = [item for item in items if not settings_layers.is_ucg_command(item.get("command"))]
            if len(left) == len(items):
                kept.append(group)
            elif left:
                kept.append({**group, "hooks": left})
        hooks[event] = kept
    guard, stop = (hook_command(start_path, hook, scalar or common_dir, skill_root) for hook in (GUARD_HOOK, STOP_HOOK))
    hooks.setdefault("PreToolUse", []).append({"matcher": "*", "hooks": [{"type": "command", "command": guard, "onFailure": "block"}]})
    hooks.setdefault("Stop", []).append({"hooks": [{"type": "command", "command": stop}]})
    permissions = dict(settings.get("permissions", {}))
    rule = allow_rule(start_path)
    commands = entry_rules(entries)
    # An earlier arming's kernel rule is replaced: the rule of a start path a segment record of this repository holds. One
    # of the same form for another interpreter, which no record holds, is the operator's own and stays, and so does one an
    # entry has written now. Every other rule stays where it is, the one of an entry given no more among them, so an arming
    # made again leaves the list as it was.
    earlier = ({allow_rule(path) for path in recorded_start_paths(common_dir)} - set(commands)) | {rule}
    kept = [each for each in permissions.get("allow", []) if each not in earlier]
    permissions["allow"] = [*kept, *(each for each in commands if each not in kept and each != rule), rule]
    return {**settings, "hooks": hooks, "permissions": permissions}


# The key of a segment-record entry that arms UCG's hooks (a launch's first entry, a pin break's, a re-arm's) for the
# skill root its hook commands name, beside the checkout it armed and the project's place there, whose keys the record
# library names.
SKILL_ROOT_KEY = "skill_root"


def own_skill_root(project_root, common_dir) -> str:
    """The skill copy a launch arms from in the checkout at `project_root` where it consumes a broken-state ruling. In a
    copied repository folder this copy may be the original's, which the hook commands the folder was copied with name:
    where this copy lies in a checkout of the repository pin copy 1 still names (ucg_records.old_place), and the same
    place in this checkout holds one with both hook scripts, it is that one. This copy in any other state."""
    place = ucg_records.old_place(common_dir)
    # As its path is spelled: a skill folder linked into a checkout lies in that checkout.
    there = next((folder for folder in Path(SKILL_ROOT).parents if os.path.lexists(folder / ".git")), None)
    if place is None or there is None:
        return SKILL_ROOT
    try:
        if not ucg_records.same_common_dir(ucg_records.find_common_dir(there), place.common_dir):
            return SKILL_ROOT
    except (ucg_records.GitLayoutError, OSError):
        return SKILL_ROOT
    own = os.path.join(top_level(project_root), Path(SKILL_ROOT).relative_to(there))
    return own if all(_readable_file(os.path.join(own, "scripts", "hooks", hook)) for hook in (GUARD_HOOK, STOP_HOOK)) else SKILL_ROOT


def _place(armed: str, recorded: object = None) -> str:
    """The place of the project root `armed` below the top of its checkout, `.` at the top, as the entry that armed it
    holds it under `recorded`, or as the folders there show it."""
    return os.path.relpath(armed, ucg_records.checkout_top(armed, recorded))


def armed_fields(project_root, skill_root: str = SKILL_ROOT) -> dict:
    """What a segment-record entry records of an arming at `project_root` from the skill copy at `skill_root`: the real path
    of that folder, its place below the top of its checkout, which the entry alone tells once that checkout is gone, and
    the skill root the hook commands name. A launch and a pin break give the folder they were made in, and a re-arm the
    one whose local settings file it wrote, which in a linked worktree can be the main checkout's."""
    armed = os.path.realpath(project_root)
    return {ARMED_CHECKOUT_KEY: armed, ARMED_PLACE_KEY: _place(armed), SKILL_ROOT_KEY: skill_root}


def arm(
    project_root, common_dir, start_path: str, settings: ArmedFrom | None = None, skill_root: str = SKILL_ROOT, scalar=None, entries=()
) -> dict:
    """Launch step 4: arm UCG's hooks in the kernel start form, the allow rule of `start_path` and the rule of each of
    `entries`, the commands of the run values (allowlist_entries), in the local settings files an arming in the checkout at
    `project_root` writes, each in one write, in their order (settings_layers.local_files), starting from `settings` as
    `read_settings` read them (read now when None), the hook commands naming the hook scripts of the skill copy at
    `skill_root` (this copy unless given) and passing `scalar`, `common_dir` where it is None. It gives the file the pin
    reads, each file written, the hook commands, the kernel's rule and those of the entries. Raises ArmingError."""
    settings = read_settings(project_root) if settings is None else settings
    guard, stop = (hook_command(start_path, hook, scalar or common_dir, skill_root) for hook in (GUARD_HOOK, STOP_HOOK))
    for settings_file, held in settings.held.items():
        try:
            _write(settings_file, armed_settings(held, start_path, common_dir, skill_root, scalar, entries))
        except OSError as error:
            raise _refused(settings_file, f"writing it failed ({type(error).__name__}: {error})") from None
    written = [str(path) for path in settings.held]
    return {
        "settings": str(settings.files.read),
        "written": written,
        "guard": guard,
        "stop": stop,
        "allow_rule": allow_rule(start_path),
        "entry_rules": entry_rules(entries),
    }


# ---------------------------------------------------------------------------
# The armed guard that can write the handoff slot of a step of /ucg-resolve
# ---------------------------------------------------------------------------

# The script a step of /ucg-resolve records its answer through.
_STEP_SCRIPT = "resolve_write.py"


def _readable_file(path: str) -> bool:
    return os.path.isfile(path) and os.access(path, os.R_OK)


def _writes_slots(command: str, common_dir) -> bool:
    """Whether the guard the hook command `command` starts can write the handoff slot of a step on the repository whose
    git common dir is `common_dir`: the command is the kernel start form; its start path can start, and is the
    interpreter the record that guard reads names, where it names one; its guard and the script of the step beside it are
    files this account can read; and the common dir it passes leads, over a pin witness, to a state root that script
    looks for its slot under (ucg_records.take_handoff)."""
    try:
        words = shlex.split(command)
    except ValueError:
        return False
    if len(words) != 6 or tuple(words[1:4]) != KERNEL_FLAGS or not can_start(words[0]):
        return False
    start, guard, scalar = words[0], words[4], words[5]
    hooks, name = os.path.split(guard)
    if name != GUARD_HOOK or not os.path.isabs(guard) or not os.path.isabs(scalar):
        return False
    if not _readable_file(guard) or not _readable_file(os.path.join(os.path.dirname(hooks), _STEP_SCRIPT)):
        return False
    try:
        if state_root(scalar) not in (state_root(common_dir), old_root(common_dir)) or not pin_common.has_pin(scalar):
            return False
        recorded = recorded_start_path(scalar)
    except (ucg_records.StateRootError, OSError):
        return False
    return recorded is None or os.path.realpath(recorded) == os.path.realpath(start)


def _armed_guard_writes_slots(folder: Path, common_dir) -> bool:
    """Whether a session opened at `folder` runs a guard that can write the handoff slot of a step (_writes_slots): its
    local settings files (settings_layers.local_files) hold UCG's guard command, each one there such a guard's and on every
    tool, the two files of a linked worktree hold no different ones, since each of two guards refuses what the other lets
    through, and no settings file of the checkout switches the hooks off (settings_layers.hooks_disabled)."""
    files = settings_layers.local_files(folder)
    if files.state == settings_layers.DIFFERENT:
        return False
    try:
        held = [_rewritable(path) for path in files.files]
    except ArmingError:
        return False
    armed = [
        (group.get("matcher", "*"), item.get("command"))
        for settings in held
        for group in settings.get("hooks", {}).get("PreToolUse", [])
        for item in group.get("hooks", [])
        if isinstance(item.get("command"), str) and GUARD_HOOK in item["command"]
    ]
    if not armed or settings_layers.hooks_disabled(folder):
        return False
    return all(matcher in ("", "*") and _writes_slots(command, common_dir) for matcher, command in armed)


def _checkouts(common_dir) -> list[str]:
    """The main checkout of the repository whose git common dir is `common_dir`, where that folder is its `.git`, and each
    linked worktree the common dir names; a folder that is gone among them."""
    common = Path(common_dir)
    found = [str(common.parent)] if common.name == ".git" else []
    for pointer in sorted(common.glob("worktrees/*/gitdir")):
        with contextlib.suppress(OSError, ValueError):
            named = pointer.read_text(encoding="utf-8").strip()
            if os.path.isabs(named):
                found.append(os.path.dirname(named))
    return found


def slot_writer(common_dir, folders) -> str | None:
    """The folder of a checkout a session can answer a step of /ucg-resolve in, on the repository whose git common dir is
    `common_dir`: the first of `folders`, those a refusal is given in, then of the checkouts a segment record names as
    armed, then of the repository's other checkouts, that is there and whose armed guard can write the handoff slot the
    step takes (_armed_guard_writes_slots). None where none can. It reads files alone, and starts nothing."""
    for folder in [*map(str, folders), *sorted(_recorded(common_dir, ARMED_CHECKOUT_KEY)), *_checkouts(common_dir)]:
        if os.path.isdir(folder) and _armed_guard_writes_slots(Path(folder), common_dir):
            return os.path.realpath(folder)
    return None


def way_to_entry(kind: str, common_dir, folders) -> str:
    """How an entry of `kind` comes into the step log, as a refusal given in one of `folders` says it
    (pin_common.resolve_step): the step of /ucg-resolve that writes it, in the checkout whose guard can write its slot
    (slot_writer), named where that is another one; with the line the operator appends only where there is none."""
    folder = slot_writer(common_dir, folders)
    elsewhere = folder is not None and folder not in {os.path.realpath(each) for each in folders}
    return pin_common.resolve_step(kind, common_dir, folder is not None, f", in a Claude Code session opened in {folder}" if elsewhere else "")


# ---------------------------------------------------------------------------
# What stands in the way of the launch lock
# ---------------------------------------------------------------------------


def in_the_way(error: OSError, where) -> str | None:
    """What stands where the launch lock or the state root of the repository of the folder `where` belongs, and that it has
    to be moved away, where `error`, met on a file there, came of that: a folder, or a link that leads nowhere, at the
    lock's place, or anything but a folder at the state root's. None where nothing of the kind stands there, so the file
    `error` names is one this account cannot use."""
    try:
        root = state_root(ucg_records.find_common_dir(where))
    except (ucg_records.GitLayoutError, ucg_records.StateRootError, OSError):
        return None
    named = Path(str(error.filename))
    if root not in (named, *named.parents):
        return None
    if os.path.lexists(root) and not os.path.isdir(root):
        place, belongs = root, "UCG's state root, a folder,"
    elif named == root / LAUNCH_LOCK and (os.path.isdir(named) or not os.path.exists(named) and os.path.islink(named)):
        place, belongs = named, "the lock of a segment launch, a file,"
    else:
        return None
    if os.path.isdir(place):
        what = "a folder"
    else:
        what = "a file" if os.path.exists(place) else "a link that leads nowhere"
    return f"{what} stands at {place}, where {belongs} belongs; move it away, outside the session"


# ---------------------------------------------------------------------------
# Step 7: the segment record
# ---------------------------------------------------------------------------


def lost_tip_record(common_dir, segment: str, record: TipRecord) -> str:
    """What every refusal says of the tip record `record` of `segment`, which is lost (tip_record), with the way out, the tip
    ruling first; empty where it is not lost."""
    if record.lost is None:
        return ""
    return f"the tip record of the segment, {record.path}, is lost: {record.lost}. Way out: {way_out_of_a_lost_record(common_dir, segment, record.lost)}"


def way_out_of_a_lost_record(common_dir, segment: str, lost: str) -> str:
    """The way out of a tip record of `segment` that is lost for the reason `lost`, which leads back to the call: the tip
    ruling that writes it anew, and beside it the file's own rights where this account may not read it; or, where the launch
    of the segment did not complete, the launch that is due."""
    again = "then make the same call again"
    if unfinished(common_dir, segment):
        return f"the launch of that segment did not complete, so there is nothing to rule on: {DUE_LAUNCH}, and opens a tip record of its own, {again}"
    ruling = (
        "a tip ruling in `/ucg-resolve`, by which the operator accepts the commits the branches stand at now and which writes that "
        f"record anew, {again}. Where UCG's guard refuses that step in this session, answer it from a new Claude Code session"
    )
    # A start appends to that record, so its rights are to be put back for writes as well.
    return f"{ruling}. Or {ucg_records.WRITABLE_WAY_OUT}, {again}" if lost.startswith(_CANNOT_BE_READ) else ruling


def tip_record_takes_no_entry(common_dir, segment: str, whose: str) -> str:
    """Why the tip record of `segment`, which its launch made, takes no entry, with the way out: it is lost (tip_record), a
    newer UCG release wrote in it, or it is closed to writes; empty where it takes one. A script that has git move a branch
    asks first, so that no move is left without the entry that says so; `whose` names what the entry is of."""
    try:
        record = tip_record(common_dir, segment)
    except ucg_records.UnreadRecord as newer:
        return str(newer)
    if record.lost is not None or os.access(record.path, os.W_OK):
        return lost_tip_record(common_dir, segment, record)
    return f"the record {whose} entry goes into cannot be written: {record.path}. Way out: {ucg_records.WRITABLE_WAY_OUT}, then make the same call again"


def write_segment_record(common_dir, segment_id: str, entries: list[dict]) -> None:
    """Launch step 7: append `entries`, in order, to the segment record of `segment_id`, each carrying the schema and
    the segment. Every entry of that record is written here but the `boundary` entry of a declaration, which
    resolve_write.py appends with the declaration's other records (lib/boundary.py)."""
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
# The key a step-log entry names the records its step wrote under.
RECORDS_KEY = "records"
# The step-log entry kind of a preflight RED's close, which no launch consumes, and the key it names the RED's id under.
RED_CLOSE = "red-close"
RED_ID_KEY = "red_id"
# The step-log entry kind of a tip ruling, which no launch consumes, and the kind of the record it names.
TIP_RULING = "tip-ruling"


# What a refusal on a log that does not read as one names as the way out: for a log UCG alone writes, its lines put
# back; for the step log, which the operator writes by hand as well, the line it names mended or removed.
LOG_WAY_OUT = "put its lines back as UCG wrote them, outside the session"
STEP_LOG_WAY_OUT = "mend or remove that line, outside the session"
PIECE_WAY_OUT = f"{STEP_LOG_WAY_OUT}, or make the decision it was to hold again in `/ucg-resolve`, whose write names the piece"


def time_of(entry: dict) -> str:
    """The time `entry` gives, or words that say it gives none, as an entry the operator added by hand may."""
    written = entry.get("written_at")
    return written if isinstance(written, str) and written.strip() else "a time its entry does not give"


def refuse_special_file(path) -> None:
    """Raise record_io.RecordError, with the way out, where what stands at `path` is no regular file: a pipe or a device
    would hold the caller that reads it next for ever. Nothing at `path`, or a link to nothing, raises nothing."""
    try:
        regular = stat.S_ISREG(os.stat(path).st_mode)
    except FileNotFoundError:
        return
    if not regular:
        raise record_io.RecordError(
            f"{path}: it is no regular file; move it aside and put the file UCG wrote back in its place, outside the session"
        )


def read_log(path, schema: int, *, operator: bool = False) -> list[dict]:
    """Every entry of the log at `path`; none when it is absent. Raises record_io.NewerSchemaError, naming the file and
    that release, where an entry carries a schema a newer UCG release wrote; record_io.RecordError, naming the file,
    the line and the way out, where it does not read as a log, and naming the file and the way out where a pipe or a device
    stands there, neither of which is read; and the OSError of a read that fails otherwise, a folder's among them, which
    names the file. A log a launch reads as holding no entry sets what it consumed pending again. With `operator`, the
    log is one the operator writes by hand as well, the step log (record_io.read_lines): a line that holds only white
    space is no entry, a last line with no line feed is read as a whole line, a line after the last whole entry and an
    entry UCG cannot write back refuse it, each refusal naming the line by its place in the file, and the way out is
    the line mended or removed (STEP_LOG_WAY_OUT), not put back as UCG wrote it (LOG_WAY_OUT); where the log ends in a
    piece the next append names (record_io.cut_piece), that write is named beside it (PIECE_WAY_OUT)."""
    try:
        return record_io.read_lines(path, schema=schema, operator=operator)
    except FileNotFoundError:
        return []
    except OSError:
        if not os.path.isdir(path):
            refuse_special_file(path)
        raise
    except record_io.NewerSchemaError:
        raise
    except record_io.RecordError as error:
        way_out = LOG_WAY_OUT
        if operator:
            way_out = STEP_LOG_WAY_OUT
            with contextlib.suppress(record_io.RecordError, OSError):
                way_out = PIECE_WAY_OUT if record_io.cut_piece(path, schema=schema) else way_out
        raise record_io.RecordError(f"{error}; {way_out}") from None


def _segment_names(common_dir) -> list[str]:
    """The names in the state root's segments folder that name a segment, in order; none where that folder is absent.
    A stray name there (a dot-file a file manager leaves, say) names none."""
    # The folder every segment's folder lies in, found through a segment id that stands for any.
    segments = record_path("segment-record", common_dir, segment_id="any", name="any").parent.parent
    return sorted(name for name in os.listdir(segments) if SEGMENT_ID.fullmatch(name)) if segments.is_dir() else []


def refuse_unreadable_logs(common_dir, since: str | None) -> None:
    """Read, by read_log, every log a launch or a re-arm reads to tell what is pending, what each segment consumed and
    where the step log was last listed: the step log, the record of each segment, and the step-log listings of the
    segment `since`, which it lists the step log from (step_log_since; none where `since` is None). Raises as read_log
    does, so a launch and a re-arm that call it before they write anything refuse in one line naming the file, never
    reading it as holding no entry."""
    step_log_entries(common_dir)
    for name in _segment_names(common_dir):
        read_log(record_path("segment-record", common_dir, segment_id=name, name=pin_common.SEGMENT_RECORD), pin_common.SEGMENT_SCHEMA)
    if since is not None:
        read_log(record_path("segment-record", common_dir, segment_id=since, name=STEP_LOG_LISTING), LISTING_SCHEMA)


def step_log_entries(common_dir) -> list[dict]:
    """Every entry of the step log, in order, read as a log the operator writes by hand as well (read_log's `operator`):
    a line that holds only white space is no entry, and a line that does not read is named with the way out of mending
    or removing it."""
    return read_log(record_path("step-log", common_dir), STEP_LOG_SCHEMA, operator=True)


# What ends each integrity RED, one row for each kind lib/vocab.py's RED_KINDS marks not overridable. The refusal of a close
# names the row of its own kind, and every text that lists those kinds holds each of them with its row (integrity_exits).
INTEGRITY_EXITS = {
    "pin-mismatch": "the input restored as it was, or a re-pin",
    "damaged-pin": "the pin's files restored as they were, or a broken-state ruling and the launch after it",
    "hook-silencer": "what keeps UCG's hooks from running taken away",
    "unexplained-tip-move": "a tip ruling, or a readable code host",
    "changed-run-record": "a run launched from a new Claude Code session",
    "lost-tip-record": "a tip ruling, or the segment launch that is due",
}


def integrity_exits() -> str:
    """The rows of INTEGRITY_EXITS in one line, as a text lists them."""
    rows = [f"`{kind}` ({exits})" for kind, exits in INTEGRITY_EXITS.items()]
    return f"{', '.join(rows[:-1])} and {rows[-1]}"


def red_overridable(red_id: str) -> bool:
    """Whether a close can drop the RED whose id is `red_id`: not where lib/vocab.py's RED_KINDS marks its kind, the part
    of the id before its first colon, not overridable. INTEGRITY_EXITS says what ends such an integrity RED."""
    return vocab.RED_KINDS.get(red_id.partition(":")[0], {"overridable": True})["overridable"]


def red_closes(common_dir) -> dict[str, dict]:
    """The RED closes the step log holds, by the id of the RED each closes, the first entry that closes it standing for
    it: its entries of the kind RED_CLOSE that hold what resolve_write.py writes for one, a RED_ID_KEY string that is a
    whole RED id (lib/ids.py's RED_ID) and `session_id` and `written_at` strings that are not blank, each of a RED a close
    can drop (red_overridable). An entry of another kind, one that lacks one of those fields and one of an integrity RED
    close nothing. Raises as step_log_entries does where the step log does not read, so that a caller can say so: no close
    it could not read stands."""
    closes: dict[str, dict] = {}
    for entry in step_log_entries(common_dir):
        red = entry.get(RED_ID_KEY)
        if (
            entry.get("entry") == RED_CLOSE
            and isinstance(red, str)
            and RED_ID.fullmatch(red)
            and all(isinstance(entry.get(key), str) and entry[key].strip() for key in ("session_id", "written_at"))
            and red_overridable(red)
        ):
            closes.setdefault(red, entry)
    return closes


def named_record(common_dir, path, entry: dict) -> dict:
    """What a step-log entry holds under RECORDS_KEY of `entry`, a record in the log at `path`: the log, from the state
    root, and the sha256 of the record's line."""
    return {"record": Path(path).relative_to(state_root(common_dir)).as_posix(), "sha256": pin_common.entry_hash(entry)}


def attested(common_dir, path, entries: list[dict], says=None) -> list[dict]:
    """Those of `entries`, records the log at `path` holds that only an attended step writes, that count: each one a
    step-log entry names by its log and its sha256 (named_record). The entry's kind is not read: an entry of any kind that
    names the record counts. Where the step writes what a record says into its entry as well, `says` gives those fields of a
    record, and an entry that holds another value under one of them names nothing. A record that no entry names counts for
    nothing: it was written by other means than a step, or by a step stopped before its entry. Every reader of such a record
    asks here, and raises as read_log does where the step log does not read."""
    steps = [entry for entry in step_log_entries(common_dir) if isinstance(entry.get(RECORDS_KEY), list)]
    # A key a named record carries beyond these two is one a later release added: it is not read.
    named = [(step, {(record.get("record"), record.get("sha256")) for record in step[RECORDS_KEY] if isinstance(record, dict)}) for step in steps]

    def counts(entry: dict) -> bool:
        pair = tuple(named_record(common_dir, path, entry).values())
        fields = {} if says is None else says(entry)
        return any(pair in pairs and all(step.get(key) == value for key, value in fields.items()) for step, pairs in named)

    return list(filter(counts, entries))


# ---------------------------------------------------------------------------
# The tip record of a segment, and whether it is lost
# ---------------------------------------------------------------------------

# The keys of the opening entry a tip ruling writes that a segment launch's does not hold: what was lost, whose presence says
# that a ruling wrote the entry, and the commit of each Epic branch beside the one the segment was launched for. And the key
# the ruling's step-log entry holds what was lost under.
TIP_RULING_KEY = "tip_ruling"
FURTHER_BRANCHES_KEY = "further_epic_branches"
LOST_RECORD_KEY = "lost_record"
# Where git keeps a local branch, whose name comes after it, and what the last fetch of a remote left of a branch: the
# remote's name and the branch's come after it.
LOCAL_BRANCH, REMOTE_TRACKING = "refs/heads/", "refs/remotes/"
# How the reason of a record starts that the system refuses this account.
_CANNOT_BE_READ = "it cannot be read"
# Why a record that a ruling wrote anew is lost all the same.
_NOT_NAMED = "a tip ruling wrote it anew, and no entry of the step log names it, as after a call that was stopped"


class TipRecord(NamedTuple):
    """What tip_record finds of the tip record at `path`: its entries, in order, and under `opened` the one it opens with.
    `lost` is why the record is lost, None where it is not; a lost one gives no entry. `untold` is why the step log does not
    tell whether the tip ruling that wrote the record counts, None where it does or where no ruling wrote it."""

    path: Path
    entries: list[dict]
    opened: dict | None
    lost: str | None = None
    untold: str | None = None


def _lost_record(path: Path, why: str) -> TipRecord:
    return TipRecord(path, [], None, why)


def opening_entry(entries: list[dict]) -> dict | None:
    """The first of `entries` where it is a segment-open entry that holds a segment, an Epic branch and protected branches as
    a segment launch writes them, which a tip ruling writes too; None where it is not, whatever stands after it."""
    for entry in entries[:1]:
        if entry.get("entry") == ucg_records.SEGMENT_OPEN_ENTRY and isinstance(entry.get("segment"), str):
            if all(isinstance(entry.get(key), dict) for key in ("epic_branch", "protected_branches")):
                return entry
    return None


def ref_of(key: str) -> str:
    """The full name of the ref whose commit an entry of a tip record holds under `key`."""
    return key if key.startswith(REMOTE_TRACKING) else f"{LOCAL_BRANCH}{key}"


def opened_tips(opened: dict) -> dict:
    """The commits the entry `opened` (opening_entry) holds, by the full name of the ref, those of the further Epic branches
    a tip ruling wrote among them. One an earlier release wrote holds none of a remote's copies."""
    epic = opened["epic_branch"]
    further, copies = opened.get(FURTHER_BRANCHES_KEY), opened.get("remote_tracking")
    held = {
        **({epic["name"]: epic.get("tip")} if isinstance(epic.get("name"), str) else {}),
        **(further if isinstance(further, dict) else {}),
        **opened["protected_branches"],
        **(copies if isinstance(copies, dict) else {}),
    }
    return {ref_of(key): tip for key, tip in held.items()}


def written_anew(entries: list[dict]) -> str:
    """What a listing of the remediation commits says where a tip ruling wrote the tip record of `entries` anew; empty where
    none did."""
    opened = opening_entry(entries)
    if opened is None or TIP_RULING_KEY not in opened:
        return ""
    return (
        f"a tip ruling wrote the tip record of {opened['segment']} anew at {opened.get('opened_at')}: which remediation commits the "
        "lost record held is not known"
    )


def _refuse_a_newer_line(path: Path) -> None:
    """Raise ucg_records.UnreadRecord where a whole line of the tip record at `path` carries a schema a newer UCG release
    wrote, whatever else is wrong with that record."""
    try:
        data = ucg_records.read_regular(path)
    except OSError:
        return
    for entry in filter(None, record_io._lines(data)[1]):
        try:
            record_io.check(entry, schema=ucg_records.TIP_SCHEMA)
        except record_io.NewerSchemaError as newer:
            raise ucg_records.UnreadRecord(path, f"{path}: {newer}") from None


def tip_record(common_dir, segment: str, path=None) -> TipRecord:
    """The tip record of `segment` as a story start, its check and the tip ruling take it, and the one place that says
    whether it is lost and why. With `path`, the file there is read in its place: one a ruling moved aside.

    It is lost where nothing stands at its path, where it does not read (a pipe, a device, a folder, a link to nothing, a
    file this account cannot read, a line that is no whole entry before its last whole one), where it holds no entry, where
    its first one is no opening entry (opening_entry) or that of another segment, as in a record copied from there, and
    where a tip ruling wrote it anew and no step-log entry of that segment and those commits names it (attested), as after a
    call that was stopped. A last
    line an append cut off is no entry and loses nothing, and whole lines taken out by hand behind the opening entry leave
    nothing to see. A record with a line a newer UCG release wrote is not lost:
    ucg_records.UnreadRecord is raised, in the words that name that release. Where the step log does not read, whether a
    record a ruling wrote counts is not told (`untold`), and it is not lost."""
    own = record_path("tip-record", common_dir, segment_id=segment)
    path = own if path is None else Path(path)
    try:
        entries = ucg_records._whole_log(path, ucg_records.TIP_SCHEMA)
    except record_io.RecordError as refusal:
        _refuse_a_newer_line(path)
        # The first of its words: the rest are the way out of a log that is put back by hand.
        return _lost_record(path, str(refusal).removeprefix(f"{path}: ").partition("; ")[0])
    except OSError as error:
        return _lost_record(path, f"{_CANNOT_BE_READ} ({error.strerror or error})")
    if not entries:
        return _lost_record(path, "it holds no entry" if os.path.lexists(path) else "it is gone")
    opened = opening_entry(entries)
    if opened is None:
        return _lost_record(path, f"it does not open with a `{ucg_records.SEGMENT_OPEN_ENTRY}` entry as a segment launch writes one")
    if opened["segment"] != segment:
        return _lost_record(path, f"it opens with the `{ucg_records.SEGMENT_OPEN_ENTRY}` entry of another segment, {opened['segment']}")
    if TIP_RULING_KEY not in opened:
        return TipRecord(path, entries, opened)
    try:
        pin_common.entry_hash(opened)
    except ValueError:  # no line of a log can hold it, so no entry can name it
        return _lost_record(path, _NOT_NAMED)
    log = record_path("step-log", common_dir)
    try:
        refuse_special_file(log)
        counts = attested(common_dir, own, [opened], lambda held: {"segment": held["segment"], "tips": opened_tips(held)})
    except record_io.RecordError as refusal:
        return TipRecord(path, entries, opened, untold=str(refusal).removeprefix(f"{log}: "))
    except OSError as error:
        return TipRecord(path, entries, opened, untold=f"{_CANNOT_BE_READ} ({error.strerror or error}); {ucg_records.READABLE_WAY_OUT}")
    return TipRecord(path, entries, opened) if counts else _lost_record(path, _NOT_NAMED)


@contextlib.contextmanager
def start_lock(common_dir):
    """Hold the start lock of the current segment for the body of a `with`: an exclusive lock on its tip record itself
    (record_io.held_lock), so that a story start reads that record, judges the branches and appends its entry before
    another start of the segment does any of it. A start that waits for the code host keeps the next one waiting as long.
    An append in the body locks the file beside the record, another one. The lock is taken anew where the wait ends on a
    record a tip ruling wrote over, or past the launch of another segment.
    Nothing is held, and no file is made, where no file this account can write stands there: no start appends an entry
    then."""
    with contextlib.ExitStack() as held:
        while segment := pin_common.current_segment(common_dir):
            record = record_path("tip-record", common_dir, segment_id=segment)
            try:
                lock = held.enter_context(record_io.held_lock(record, create=False))
                taken = os.path.samestat(os.fstat(lock), os.stat(record))
            except OSError:
                break
            if taken and segment == pin_common.current_segment(common_dir):
                break
            held.close()
        yield


# The segment-record entries of a pin break: the first, which records its listing's digest, and the closing one, which
# it writes last once its pin is written.
PIN_BREAK_ENTRY = pin_common.PIN_BREAK_ENTRY
PIN_BREAK_CLOSING = pin_common.PIN_BREAK_CLOSING
# The segment-record entry of a boundary declaration: it counts where a step-log entry names it (attested).
BOUNDARY_ENTRY = "boundary"


def completed_listings(common_dir, segment: str) -> set[str]:
    """The digests of the step-log listings of the segment `segment` whose pin completed, as its record holds them:
    the one its `launch` entry records; each one a `pin-break` entry records once the `pin-break-consumed` entry that
    closes it follows; and each one another entry records (a rearm.py entry, which it writes before its pin) once both
    pin-history copies hold every line that entry carries, each named by its hash, a string. A listing a launch, a pin break or a re-arm stopped after
    left is none of them."""
    done: set[str] = set()
    opened = None
    pinned = None
    for entry in pin_common.segment_entries(common_dir, segment) or ():
        kind, digest = entry.get("entry"), entry.get(LISTING_DIGEST_KEY)
        if kind == PIN_BREAK_ENTRY:
            opened = digest
        elif kind == PIN_BREAK_CLOSING:
            if isinstance(opened, str):
                done.add(opened)
            opened = None
        elif not isinstance(digest, str):
            continue
        elif kind == pin_common.LAUNCH_ENTRY:
            done.add(digest)
        else:
            carried = entry.get(pin_common.CARRIED_KEY)
            pinned = pin_common.history_hashes(common_dir) if pinned is None else pinned
            if isinstance(carried, list) and carried and all(isinstance(one, str) for one in carried) and set(carried) <= pinned:
                done.add(digest)
    return done


def step_log_since(common_dir, since: str | None) -> tuple[int, list[dict]]:
    """Where the step-log entries since the last pin start, the last pin being the latest listing of the segment
    `since` that says where it ended (an integer `to`) and whose pin completed (completed_listings), and every entry
    of the step log; it writes nothing. With no such listing, every entry is listed."""
    entries = step_log_entries(common_dir)
    start = 0
    # With no segment `since` there is no listing to read: its path names none, and it is absent.
    listed = read_log(record_path("segment-record", common_dir, segment_id=str(since), name=STEP_LOG_LISTING), LISTING_SCHEMA)
    completed = completed_listings(common_dir, since) if since is not None else set()
    ends = [
        entry["to"]
        for entry in listed
        if isinstance(entry.get("to"), int) and not isinstance(entry["to"], bool) and pin_common.entry_hash(entry) in completed
    ]
    # A log now shorter than the last listing names no place to start from: every entry is listed.
    if ends and 0 <= ends[-1] <= len(entries):
        start = ends[-1]
    return start, entries


def pending_entries(common_dir) -> list[tuple[dict, str]]:
    """The step-log entries a launch consumes that no carrier holds the hash of, each with its hash. Raises as read_log
    does, and record_io.RecordError, naming the record and the way out, where a carrier holds anything but a list of
    hashes, each a string: passed over, what it consumed would be pending again."""
    consumed: set[str] = set()
    for name in _segment_names(common_dir):
        record = record_path("segment-record", common_dir, segment_id=name, name=pin_common.SEGMENT_RECORD)
        for carrier in read_log(record, pin_common.SEGMENT_SCHEMA):
            hashes = carrier.get(CONSUMED_KEY, [])
            if not isinstance(hashes, list) or not all(isinstance(one, str) for one in hashes):
                raise record_io.RecordError(
                    f"{record}: its {carrier.get('entry')} entry holds no list of hashes under {CONSUMED_KEY}, so what it "
                    f"consumed is not known; {LOG_WAY_OUT}"
                )
            consumed.update(hashes)
    pending = []
    for entry in step_log_entries(common_dir):
        if entry.get("entry") in TRIGGER_KINDS:
            digest = pin_common.entry_hash(entry)
            if digest not in consumed:
                pending.append((entry, digest))
    return pending


def unfinished(common_dir, current: str | None) -> bool:
    """Whether the latest segment holds no completed launch: no segment folder holds a record that reads, the current
    segment's record holds no start path (the guard then refuses every kernel call but preflight and resolve_write.py), or it holds no
    `launch` entry (a launch stopped or refused past its first write)."""
    if current is None:
        return True
    entries = pin_common.segment_entries(common_dir, current) or []
    if not any(isinstance(entry.get("start_path"), str) for entry in entries):
        return True
    return not any(entry.get("entry") == pin_common.LAUNCH_ENTRY for entry in entries)


def launch_due(common_dir) -> bool:
    """Whether preflight's segment launch is due on the repository whose git common dir is `common_dir`, as preflight
    tells it: the repository holds no pin witness, its step log holds an entry a launch consumes that no launch has
    consumed, or its latest segment holds no completed launch."""
    if not pin_common.has_pin(common_dir):
        return True
    return bool(pending_entries(common_dir)) or unfinished(common_dir, pin_common.current_segment(common_dir))


def clearing_entry(common_dir) -> dict | None:
    """The step-log entry no launch has consumed that lets the launch that is due write a new pin over a pin pair the pin
    library reads as broken: the last broken-state ruling, and no other entry. None where no such ruling waits."""
    rulings = [entry for entry, _digest in pending_entries(common_dir) if entry["entry"] == BROKEN_STATE_RULING]
    return rulings[-1] if rulings else None


def half_written(common_dir) -> tuple[str, str] | None:
    """What was stopped while it wrote the pin and left the pin pair so, "segment launch" or "pin break", and its segment,
    where the segment launch that is due completes the pin with no broken-state ruling: the latest launch since the last
    completed one that left it (pin_common.half_made_since_launch, pin_common.half_written_by), else the pin break that
    did (pin_common.half_written_by_pin_break), while a launch is due (launch_due), as the ruling that break did not
    consume makes one. None where neither did."""
    for segment in pin_common.half_made_since_launch(common_dir):
        if pin_common.half_written_by(common_dir, segment):
            return "segment launch", segment
    segment = pin_common.half_written_by_pin_break(common_dir)
    return ("pin break", segment) if segment is not None and launch_due(common_dir) else None


def due_launch_over(common_dir) -> str | None:
    """Why the segment launch that is due may write a new pin over a pin pair the pin library reads as broken, in words: a
    stopped write it completes (half_written), or the ruling that waits (clearing_entry). None where it may not."""
    stopped = half_written(common_dir)
    if stopped is not None:
        what, segment = stopped
        return f"the {what} of the segment {segment}, stopped while it wrote the pin, left the pin so"
    if clearing_entry(common_dir) is not None:
        return "the step log already holds a broken-state ruling no launch has consumed"
    return None


# The reasons of the `ruling` entries a re-arm writes in the pin history (rearm.py). An entry of any other reason, or of
# none, is a pin break.
_REARMED = ("interpreter-gone", "hooks-rearmed")


def pin_breaks(common_dir, segment: str | None) -> tuple[list[dict], list[str]]:
    """The pin breaks the pin history holds of `segment`: its entries of class `ruling`, a re-arm's left out, each taken
    from either copy, since a launch that stopped between its two appends leaves one copy a line short; and why a copy was
    not read, one line for each. Where either is absent or does not read, an earlier break may be missing from what is
    left, and they cannot be counted. Raises record_io.NewerSchemaError where a newer release wrote one."""
    entries: list[dict] = []
    unread: list[str] = []
    for kind in ("pin-history-copy", "pin-history"):
        history = record_path(kind, common_dir)
        try:
            if not history.is_dir():  # a folder's own read says so; a pipe's may never end
                refuse_special_file(history)
            held = record_io.read_lines(history, schema=pin_common.HISTORY_SCHEMA)
        except record_io.NewerSchemaError:
            raise
        except record_io.RecordError as error:
            unread.append(str(error))
        except OSError as error:
            unread.append(f"{history}: {error.strerror}")
        else:
            entries += [entry for entry in held if entry not in entries]
    return [
        entry
        for entry in entries
        if entry.get("segment") == segment and entry.get("class") == "ruling" and entry.get("reason") not in _REARMED
    ], unread


def re_pin(common_dir) -> str:
    """The re-pin that takes changed inputs as the pinned ones, as a way out names it, over a pin that reads as sound: the
    segment launch that is due alone where an entry it consumes waits in the step log (pending_entries), whatever its kind,
    since it writes a new pin and `/ucg-resolve` may refuse a second entry; else the boundary declaration alone where the
    current segment has had its one pin break, which that step refuses then; else either of the two. Where that cannot be
    told, both, with the refusal that can meet one of them."""
    try:
        waiting = [entry["entry"] for entry, _digest in pending_entries(common_dir)]
        segment = pin_common.current_segment(common_dir)
        breaks, unread = pin_breaks(common_dir, segment)
    except (OSError, record_io.RecordError):
        return pin_common.UNTOLD_RE_PIN
    if waiting:
        kind = {PIN_BREAK_RULING: "pin-break ruling", BROKEN_STATE_RULING: "broken-state ruling"}.get(waiting[-1], "boundary declaration")
        return f"{DUE_LAUNCH}, since the step log already holds a {kind} no launch has consumed"
    if breaks:
        return pin_common.boundary_re_pin(segment)
    return pin_common.UNTOLD_RE_PIN if unread else pin_common.RE_PIN


# The next step where the segment launch that is due writes a sound pin, with nothing more to decide.
DUE_LAUNCH = "run preflight_check.py with the run's own options: the segment launch that is due writes a new pin"


def log_no_launch_reads(common_dir) -> str | None:
    """That no segment launch writes another pin, in words, naming the log, where the step log or a segment record does not
    read as a launch reads it (read_log), or a record does not say what a launch consumed (pending_entries); None where
    each one does. A pipe or a device in the place of one is told before anything reads it."""
    records = [
        record_path("segment-record", common_dir, segment_id=segment, name=pin_common.SEGMENT_RECORD)
        for segment in pin_common.segments_latest_first(common_dir)
    ]
    try:
        for path in (record_path("step-log", common_dir), *records):
            refuse_special_file(path)
        refuse_unreadable_logs(common_dir, None)
        pending_entries(common_dir)
    except (OSError, record_io.RecordError) as unread:
        return f"no segment launch writes another pin while a log it reads does not read ({unread})"
    return None


def put_back(files: int) -> str:
    """The way out of a fault in `files` files of the pin that the operator takes alone: the guard refuses a session's
    write there."""
    return f"put the file{'' if files == 1 else 's'} back as {'it was' if files == 1 else 'they were'}, outside the session"


def pin_places(common_dir) -> list[tuple[Path, bool]]:
    """Each path of a pin file that a launch which consumes a broken-state ruling writes, with whether it keeps the file
    that stands there: the two pin-history copies, which it keeps, in a moved or a copied folder the one below the state
    root pin copy 1 still names too (ucg_records.old_root), and the two pin copies, which it writes over."""
    old = ucg_records.path_below(ucg_records.old_root(common_dir), "pin-history", common_dir)
    kept = dict.fromkeys([record_path("pin-history-copy", common_dir), old, record_path("pin-history", common_dir)])
    return [*((path, True) for path in kept), *((record_path(kind, common_dir), False) for kind in ("pin-copy-1", "pin-copy-2"))]


def in_a_launchs_place(path: Path, kept: bool) -> bool:
    """Whether what stands at the path `path` of a pin file keeps a launch from writing there (pin_places): a folder, and,
    where the launch keeps the file, anything that is no regular file."""
    return os.path.isdir(path) or kept and os.path.lexists(path) and not os.path.isfile(path)


def _before_the_launch(common_dir) -> str:
    """The step before a launch can write a new pin over a broken one, in words that lead into it, where a pin file cannot
    be kept or written over as it stands (pin_places); empty where each one can."""
    steps = []
    for path, kept in pin_places(common_dir):
        if in_a_launchs_place(path, kept):
            steps.append(f"move {path} away")
        elif kept and os.path.isfile(path) and not os.access(path, os.R_OK):
            steps.append(f"make {path} readable")
    if not steps:
        return ""
    return f"first {' and '.join(steps)}, in a terminal outside the session, since the launch refuses until then; then "


def broken_pin_ways(common_dir, folders, files: int) -> str:
    """The ways out of a pin the pin library reads as broken, each one that works as things stand, for a call given in one
    of `folders` (way_to_entry): `files` files at fault put back, or the broken-state ruling and the launch that consumes
    it; the launch that is due alone where it writes a new pin over the pair (due_launch_over). Before either launch comes
    what it asks for where a pin file cannot be kept or written over (_before_the_launch). In a moved or a copied
    folder the files are as UCG wrote them, and with `files` 0 none is named, so there is nothing to put back. While a log
    a launch reads does not read, none launches, and the step of the ruling refuses."""
    first = _before_the_launch(common_dir)
    ruling = f"{first}make {pin_common.BROKEN_PIN_WAY_OUT}: {way_to_entry(BROKEN_STATE_RULING, common_dir, folders)}"
    ruling = f"{ruling}; then run preflight_check.py with the run's own options"
    alone = files == 0 or old_root(common_dir) is not None
    closed = log_no_launch_reads(common_dir)
    if closed is not None:
        return f"{closed}; once it reads, {ruling}" if alone else f"{put_back(files)}; {closed}"
    due = due_launch_over(common_dir)
    if due is not None:
        return f"{first}{DUE_LAUNCH}, since {due}"
    return ruling if alone else f"{put_back(files)}, or {ruling}"


def damaged_pin(common_dir, faults: list[dict], folders, so: str = "") -> str:
    """What is said, by whatever meets it, of a pin the pin library reads as broken, `faults` being which files are at
    fault (pin_common.read_state): those files, each by its path with its fault; `so`, what follows from it for the caller,
    where it says so; that a moved or a copied folder reads so too; and the ways out (broken_pin_ways). One sentence after
    another, with no period after the last, so that a caller can add to it."""
    listed = "; ".join(f"{fault['witness']}, {fault['path']}: {fault['fault']}" for fault in faults)
    return (
        f"the pin library reads this repository's pin as broken{f' ({listed})' if listed else ''}{so}. A moved or a copied "
        f"repository folder reads as a damaged pin too. The way out: {broken_pin_ways(common_dir, folders, len(faults))}"
    )


def folders_up(here, top) -> list[str]:
    """Each folder from `here` up to the top of its checkout, `top`, the nearest first."""
    folder = Path(os.path.realpath(here))
    return [str(each) for each in (folder, *folder.parents) if each == Path(top) or Path(top) in each.parents]


def list_step_log(common_dir, segment_id: str, *, since: str | None) -> tuple[dict, str]:
    """Launch step 10: store the listing of every step-log entry since the last pin in the folder of `segment_id`,
    the last pin being the latest listing of the segment `since` whose pin completed; the listing, and its digest."""
    start, entries = step_log_since(common_dir, since)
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
