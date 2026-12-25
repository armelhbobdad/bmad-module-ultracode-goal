#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""The start-time checks of every top-level kernel script: the version check and the self-check.

A shared kernel module, not a command. Every top-level kernel script calls
both right after the native-Windows refusal (``lib/native_windows.py``), and
before any other import or statement, ``status`` being the script's lane, 1
for an authority script and 0 for a reporter::

    from lib import start_check

    start_check.version(1, __file__)
    start_check.self_check(1, __file__)

- ``version(status, script)``: on a Python outside the tested range
  ``>=3.11,<3.16`` (``RANGE``), read by its minor, so a pre-release of a minor
  inside the range is inside it, the script prints on stderr the version it
  runs on, the range and a Python inside it with the command that installs it
  (``INSTALL``), typed in a terminal, and exits with ``status``. There is no
  exception: a first launch and ``rearm.py`` refuse there too.
- ``encoding(status, script)``: ``rearm.py``'s check, which it runs right
  after the version check in place of the self-check: on a filesystem
  encoding other than UTF-8 (``encoding_problem``), the script prints on
  stderr one line naming the codec and its own fix, the operator typing it
  again under a UTF-8 locale, and exits with ``status``, before it reads or
  writes anything. The fix names the script by its path from the folder it
  was typed in where that path is ASCII (``LC_ALL=C.UTF-8 uv run --no-config
  .claude/skills/ultracode-goal/scripts/rearm.py``), which a terminal of any
  codec shows as written; otherwise it says to type the same command with
  ``LC_ALL=C.UTF-8`` in front, the absolute path only as a fallback, in the
  bytes the script was started with.
- ``self_check(status, script)``: first, on a filesystem encoding other
  than UTF-8 (``encoding_problem``), the script prints on stderr one line
  naming the codec and the fix, and exits with ``status``, on any repository
  and before anything is written. Then, on the repository of the working
  folder, found as every kernel script finds its common dir
  (``lib/ucg_records.py``), never one an option such as ``--project-root``
  names, when that repository holds a pin witness (``lib/pin_common.py``),
  the script runs only isolated
  with no site (``sys.flags.isolated`` and ``sys.flags.no_site``) on the
  recorded interpreter: the real path of ``sys.executable`` is the current
  real path of the start path the current segment's record holds in its
  latest entry that has one (``recorded_start_path``). Otherwise it prints on
  stderr each comparison that failed and the accepted command, the recorded
  start path and the script's path each as ``quoted`` writes it, then
  ``-I -S -B``, and exits with ``status``. Where the working folder lies in no
  repository, or in one with no pin witness, and where no record of the
  repository holds a start path (so there is nothing to compare with, and the
  launch that records one must still run), it returns and changes nothing.
  Where it cannot be told whether the repository holds a pin witness (a
  working folder that is gone, a ``.git`` UCG does not know, a state root it
  cannot place), it refuses in one line that says why, but for the
  scripts that answer that themselves (``ANSWER_UNTOLD``).
  Where no file stands at the recorded start path any more, nothing can
  start on it: preflight alone (``PREFLIGHT``) then starts in the kernel
  form, isolated with no site, on the interpreter it runs on, and its
  launch, where one is due, records a new start path, while preflight
  refuses where none is due (``gone_start_path``); started in another form
  it is refused with the kernel form on the interpreter it ran on as the
  accepted command. Any other kernel script is refused there in one line that
  says the start path is gone and names the step that records a new one,
  never a command on it: preflight's segment launch, in the kernel form on the
  interpreter the script runs on, where one is due that a re-arm does not
  stand in for (the latest segment holds no completed launch, or the pin pair
  reads as broken), which keeps the run values the current segment's record
  holds where it is given none; else ``rearm.py``
  (``REARM``), typed by the operator in a terminal outside the session as
  ``uv run --no-config <skill-root>/scripts/rearm.py``.
  ``rearm.py`` never calls it: it calls ``encoding`` instead.
- ``encoding_problem()``: where ``sys.getfilesystemencoding()`` is not
  UTF-8, the cause and the fix in one clause: the codec, and starting Claude
  Code again under a UTF-8 locale (``LC_ALL=C.UTF-8``, or a ``.UTF-8``
  locale of the user's language), typed in a terminal outside the session,
  or the fix its caller gives (``fix``); None where it is UTF-8. Below
  Python 3.15, a start under ``-I`` takes the filesystem encoding from the
  locale's codec, so a GB18030, GBK, Big5, Big5-HKSCS or EUC-JP locale
  gives one UCG cannot read its UTF-8 paths in; Python 3.15 runs in UTF-8
  mode by default, and is never refused.
  In a moved or a copied repository folder the records lie below the state
  root pin copy 1 still names. The two scripts that clear such a folder
  (``OLD_ROOT_SCRIPTS``, preflight and ``resolve_write.py``) read the
  recorded start path there, and run on it; one a launch stopped before pin
  copy 1 recorded under the current state root is one they run on too
  (``compared_starts``). Every other kernel script reads the current
  state root alone, where such a folder has no record yet.
- ``gone_start_path(where)``: the start path ``pinned_start_path`` gives,
  where no file stands there any more (a link that leads nowhere
  included); None otherwise.
- ``pinned_start_path(where)``: the start path the self-check compares with,
  on the repository of ``where`` (the working folder when it is None), or None
  where the self-check returns before comparing. Preflight prints it. Given
  ``old``, both read it as the self-check of ``OLD_ROOT_SCRIPTS`` does.
- ``printed_command(script, name)``: the command a kernel script prints for
  the operator to start the kernel script ``name`` beside ``script``: the
  accepted command where the working folder's repository has a pinned start
  path, else ``uv run`` and the script's path, the form of a first launch,
  each path as ``quoted`` writes it.
- ``quoted(word)``: ``word`` as ``shlex.quote`` writes it, with an empty
  quote pair (``''``) between each character past ASCII and an ASCII digit
  right after it: the guard refuses a kernel call holding such a pair
  written together (bash in a GB18030 locale may read the two as the start
  of one character), and bash reads the spelled word as the same text in
  every locale (``项目2`` is written ``'项目''2'``). Every command a kernel
  script prints for a session to run, and the start path preflight prints,
  is written so.

The check catches a wrong start made by mistake (plain ``uv run``, another
interpreter, a version file); it proves nothing about the interpreter, which
code loaded before the script's first line can make answer anything.

Imports only ``sys`` at its top, so the version check runs before anything a
script imports; the self-check imports the resolver and the pin library when
it runs. Its annotations are never evaluated (``from __future__ import
annotations``), so a Python below the range that cannot evaluate them still
reaches the version check and refuses.

The tested range, the command that installs a Python inside it and
``encoding_problem``, between the two fence lines below, are held line for
line by both hooks, which import nothing of UCG's and refuse on a Python
below the range before they evaluate an annotation; a parity test in
``tests/test_kernel_self_check.py`` keeps the copies equal.
"""

from __future__ import annotations

import sys

# --- start_check copy begin: hooks/guard_pretooluse.py and hooks/budget_stop.py hold this block line for line ---
# The tested range: its lowest minor, and the first minor not tested.
LOWEST = (3, 11)
FIRST_UNTESTED = (3, 16)
RANGE = f">={LOWEST[0]}.{LOWEST[1]},<{FIRST_UNTESTED[0]}.{FIRST_UNTESTED[1]}"
# The newest minor inside the range, and the command that installs it.
INSIDE = f"{FIRST_UNTESTED[0]}.{FIRST_UNTESTED[1] - 1}"
INSTALL = f"uv python install {INSIDE}"


# UCG reads and writes its paths in UTF-8. Below Python 3.15, a start under -I takes the filesystem encoding from the
# locale's codec, which may be another (GB18030, Big5, EUC-JP, Latin-9); Python 3.15 runs in UTF-8 mode by default.
def encoding_problem(fix=None):
    """The cause and the fix, in one clause, where this Python's filesystem encoding is not UTF-8; None where it is.
    Python gives the encoding's normalized name (`utf-8`, `gb18030`, `big5hkscs`, `euc_jp`, `iso8859-15`). The fix is
    starting Claude Code again under a UTF-8 locale, or `fix` where one is given."""
    name = sys.getfilesystemencoding()
    if name.lower().replace("_", "-") in ("utf-8", "utf8"):
        return None
    if fix is None:
        fix = (
            "start Claude Code again under a UTF-8 locale, typed in a terminal outside the session (`LC_ALL=C.UTF-8 "
            "claude`, or a `.UTF-8` locale of your language)"
        )
    return (
        f"Python {sys.version_info[0]}.{sys.version_info[1]} runs with the filesystem encoding {name}, the locale's "
        f"codec, not UTF-8, so it cannot read the paths UCG records in UTF-8 as they are; {fix}"
    )


# --- start_check copy end ---
# The options of the kernel start form.
KERNEL_FLAGS = ("-I", "-S", "-B")
# The kernel script whose segment launch records a start path: the one the self-check lets start on the interpreter it
# runs on where the recorded start path is gone.
PREFLIGHT = "preflight_check.py"
# The two kernel scripts that clear a moved or a copied repository folder, and so read the start path, the `git` path and
# their handoff slot below the state root pin copy 1 still names there (ucg_records.old_root).
OLD_ROOT_SCRIPTS = (PREFLIGHT, "resolve_write.py")
# The kernel scripts that answer where it cannot be told whether the repository is pinned, and so are not refused there:
# gate_eval.py gives NOT_EVALUATED, preflight_check.py fails its checks, or refuses its launch, red_ids.py honours no RED
# close, and the boundary summary of the last two holds one line, each with the reason.
ANSWER_UNTOLD = (PREFLIGHT, "gate_eval.py", "red_ids.py", "boundary_summary.py", "status_render.py")
# The recovery command, which the operator types under `uv run --no-config` and which records a new start path where
# no segment launch is due.
REARM = "rearm.py"


def _name(script: str) -> str:
    return script.replace("\\", "/").rpartition("/")[2]


def version(status: int, script: str) -> None:
    """On a Python outside the tested range, print the refusal on stderr and exit with ``status``; else return."""
    if LOWEST <= tuple(sys.version_info[:2]) < FIRST_UNTESTED:
        return
    running = "%d.%d.%d" % tuple(sys.version_info[:3])
    print(
        f"UltraCode-Goal: {_name(script)} refuses to start on Python {running}, outside the tested range {RANGE}. "
        f"Start it on a Python inside the range, such as Python {INSIDE}, which `{INSTALL}` installs, typed in a "
        "terminal.",
        file=sys.stderr,
    )
    sys.exit(status)


def encoding(status: int, script: str) -> None:
    """rearm.py's start-time encoding check, in place of the self-check it does not run: where the filesystem encoding
    is not UTF-8 (encoding_problem), print on stderr one line naming the codec and the fix, the script typed again under
    a UTF-8 locale in a terminal outside the session, and exit with ``status``; else return. The fix names the script by
    its path from the folder it was typed in where that path is ASCII, which any terminal shows and takes back as
    written; otherwise it says to type the same command with ``LC_ALL=C.UTF-8`` in front, and gives the command on the
    absolute path as a fallback. The line is written in the bytes the paths were given in (os.fsencode), so that command
    starts the same script whatever the codec."""
    import os

    if encoding_problem() is None:
        return
    path = os.path.abspath(script)
    try:
        relative = os.path.relpath(path)
    except (OSError, ValueError):
        relative = ""
    if relative and relative.isascii():
        problem = encoding_problem(
            "type it again under a UTF-8 locale, from this folder, in a terminal outside the session: "
            f"`LC_ALL=C.UTF-8 uv run --no-config {quoted(relative)}`"
        )
    else:
        root = os.path.dirname(os.path.dirname(path))
        command = f"LC_ALL=C.UTF-8 uv run --no-config {quoted(root)}/scripts/{_name(script)}"
        problem = encoding_problem(
            "type the command you typed again, with `LC_ALL=C.UTF-8` in front, in a terminal outside the session, in the "
            f"same folder (the script's path in full: `{command}`)"
        )
    line = f"UltraCode-Goal: {_name(script)} refuses to start: {problem}.\n"
    stream = getattr(sys.stderr, "buffer", None)
    if stream is None:
        sys.stderr.write(line)
    else:
        sys.stderr.flush()
        stream.write(os.fsencode(line))
        stream.flush()
    sys.exit(status)


def recorded_start_path(common_dir, root=None) -> str | None:
    """The start path the current segment's record holds in its latest entry that has one, on the repository whose
    git common dir is `common_dir`; None where no segment, no record or no such entry can be read. With `root`, the
    records read are those below that state root (ucg_records.old_root)."""
    from lib import pin_common, record_io, ucg_records

    segment = pin_common.current_segment(common_dir, root)
    if segment is None:
        return None
    path = ucg_records.path_below(root, "segment-record", common_dir, segment_id=segment, name=pin_common.SEGMENT_RECORD)
    try:
        entries = record_io.read_lines(path, schema=pin_common.SEGMENT_SCHEMA)
    except (OSError, ValueError):
        return None
    return next((entry["start_path"] for entry in reversed(entries) if isinstance(entry.get("start_path"), str)), None)


def comparisons(start: str) -> list[str]:
    """Each comparison of the self-check that fails for this process, against the recorded start path `start`."""
    import os

    failed = []
    if not sys.flags.isolated:
        failed.append("it runs without -I (sys.flags.isolated is 0)")
    if not sys.flags.no_site:
        failed.append("it runs without -S (sys.flags.no_site is 0)")
    running, recorded = os.path.realpath(sys.executable), os.path.realpath(start)
    if running != recorded:
        failed.append(f"it runs on the interpreter {running}, and the recorded start path {start} leads to {recorded}")
    return failed


def quoted(word: str) -> str:
    """`word` as `shlex.quote` writes it, an empty quote pair between each character past ASCII and an ASCII digit
    right after it. `shlex.quote` puts any word holding a character past ASCII in single quotes, so the pair closes
    and opens them there."""
    import re
    import shlex

    return re.sub("([^\\x00-\\x7f])(?=[0-9])", "\\1''", shlex.quote(word))


def accepted_command(start: str, script: str) -> str:
    """The kernel start form of `script` on the recorded start path `start`, as typed in a shell, each path as
    `quoted` writes it."""
    import os

    return " ".join([quoted(start), *KERNEL_FLAGS, quoted(os.path.abspath(script))])


def compared_starts(common_dir, old: bool = False) -> list[str]:
    """The start paths a kernel script may run on, on the repository whose git common dir is `common_dir`: the recorded
    one alone. With `old`, which the scripts of OLD_ROOT_SCRIPTS give, in a moved or a copied folder the one recorded
    below the state root pin copy 1 names comes first, the one the guard armed there lets a call through on, and the one
    under the current state root after it, where a launch stopped before it wrote pin copy 1 left one."""
    from lib import ucg_records

    root = ucg_records.old_root(common_dir) if old else None
    roots = [None] if root is None else [root, None]
    return [start for start in (recorded_start_path(common_dir, each) for each in roots) if start is not None]


def _one_of(starts: list[str]) -> str | None:
    """The first of `starts` a file still stands at, else the first; None where there is none."""
    import os

    return next(filter(os.path.exists, starts), starts[0] if starts else None)


def start_in_use(common_dir, old: bool = False) -> str | None:
    """The one start path of compared_starts a message or a check names (_one_of)."""
    return _one_of(compared_starts(common_dir, old))


def _told_starts(where=None, old: bool = False) -> tuple[list[str], str | None]:
    """compared_starts on the repository of `where`, the working folder when it is None, found as every kernel script
    finds its common dir, none where that folder lies in no repository, one with no `.git` at or above it, or in one with
    no pin witness; and why it cannot be told which of them it is, None where it can."""
    import os

    from lib import pin_common, ucg_records

    try:
        here = os.path.realpath(os.getcwd() if where is None else where)
    except OSError as error:
        return [], f"the folder this call was started in is gone or cannot be read ({error.strerror})"
    folder = here
    while not os.path.lexists(os.path.join(folder, ".git")):
        if folder == os.path.dirname(folder):
            return [], None
        folder = os.path.dirname(folder)
    try:
        common_dir = ucg_records.find_common_dir(here)
        return (compared_starts(common_dir, old) if pin_common.has_pin(common_dir) else []), None
    except (ucg_records.GitLayoutError, ucg_records.StateRootError, ValueError) as error:
        return [], str(error).rstrip(".")
    except OSError as error:
        return [], f"{error.filename or here} cannot be read ({error.strerror}); make it readable for this account again"


def _starts(where=None, old: bool = False) -> list[str]:
    """The start paths of _told_starts alone, none where they cannot be told."""
    return _told_starts(where, old)[0]


def pinned_start_path(where=None, old: bool = False) -> str | None:
    """The recorded start path of the repository of `where`, the working folder when it is None; None where that folder
    lies in no repository, in one with no pin witness, or where no record holds a start path. With `old`, the first of
    compared_starts a file still stands at, else the first."""
    return _one_of(_starts(where, old))


def gone_start_path(where=None, old: bool = False) -> str | None:
    """The recorded start path of the repository of `where`, the working folder when it is None (pinned_start_path),
    where no file stands there any more, a link that leads nowhere included; None otherwise."""
    import os

    start = pinned_start_path(where, old)
    return start if start is not None and not os.path.exists(start) else None


def printed_command(script: str, name: str) -> str:
    """The command that starts the kernel script `name`, in the folder of the script `script`, as a kernel script
    prints it for the operator: its kernel start form on the pinned start path of the working folder's repository,
    else `uv run` and its path, the form of a first launch. Each path as `quoted` writes it."""
    import os

    path = os.path.join(os.path.dirname(os.path.abspath(script)), name)
    start = pinned_start_path()
    if start is None:
        return f"uv run {quoted(path)}"
    return accepted_command(start, path)


def _launch_named() -> bool:
    """Whether the step that records a new start path on the working folder's repository is preflight's segment
    launch rather than rearm.py: a launch is due (launch_steps.launch_due) that a re-arm does not stand in for, since
    the latest segment holds no completed launch, or the pin pair reads as broken and that launch may write a new pin
    over it (launch_steps.due_launch_over). Where it may not, it would be refused, and rearm.py names the ruling it
    waits for. Where a launch is due only for a step-log entry no launch has consumed, over a sound pin pair and a
    completed launch, rearm.py records the start path in the current segment's record, which keeps the run values, and
    the session's own preflight then launches with them. True where the records cannot be read, so the launch reads them
    and names what it cannot."""
    from lib import launch_steps, pin_common, record_io, ucg_records

    try:
        common_dir = ucg_records.find_common_dir()
        if not launch_steps.launch_due(common_dir):
            return False
        if pin_common.opt_in_state(common_dir).state == pin_common.BROKEN:
            return launch_steps.due_launch_over(common_dir) is not None
        return not pin_common.has_pin(common_dir) or launch_steps.unfinished(common_dir, pin_common.current_segment(common_dir))
    except (ucg_records.GitLayoutError, ucg_records.StateRootError, record_io.RecordError, OSError):
        return True


def _gone(gone: str, script: str) -> str:
    """The refusal of a kernel script other than preflight where no file stands at the recorded start path `gone`: that
    it is gone, and the step that records a new one, never a command on it. Preflight's segment launch where one is
    due that a re-arm does not stand in for (_launch_named), started in the kernel form on the interpreter this script
    runs on, which preflight lets start there, and which carries forward the run values the current segment's record
    holds; else rearm.py, typed by the operator in a terminal outside the session, from the skill copy of `script`."""
    import os

    scripts = os.path.dirname(os.path.abspath(script))
    said = (
        f"the recorded start path {gone}, the interpreter this repository's kernel scripts start on, is gone, so no "
        "kernel script starts in the kernel start form until a new one is recorded. The next step: "
    )
    if _launch_named():
        preflight = accepted_command(os.path.realpath(sys.executable), os.path.join(scripts, PREFLIGHT))
        return (
            f"{said}preflight's segment launch, which is due and records a new start path: `{preflight}`, followed by "
            "its arguments; given no run values of its own, it keeps the ones the current segment's record holds."
        )
    rearm = f"uv run --no-config {quoted(os.path.dirname(scripts))}/scripts/{REARM}"
    return (
        f"{said}rearm.py, typed in a terminal outside the session, `{rearm}`, which arms UCG's hooks again on an "
        "interpreter it finds and records its start path."
    )


def _answers_untold(script: str) -> bool:
    """Whether a start where it cannot be told whether the repository is pinned is left to the script to answer: `script`
    is one of ANSWER_UNTOLD, or a kernel script one of them loads as a module, which runs its own start-time checks then."""
    started = getattr(sys.modules.get("__main__"), "__file__", None) or ""
    return _name(script) in ANSWER_UNTOLD or _name(started) in ANSWER_UNTOLD


def self_check(status: int, script: str) -> None:
    """On a pinned repository, refuse a start other than the kernel start form: print the failed comparisons and the
    accepted command on stderr, and exit with ``status``. Where it cannot be told whether the repository is pinned, refuse
    in one line that says why, but for the scripts that answer that themselves (ANSWER_UNTOLD). Anywhere else, return and
    change nothing. Before that, on any repository, refuse a filesystem encoding other than UTF-8 (encoding_problem) in
    one line."""
    import os

    problem = encoding_problem()
    if problem is not None:
        print(f"UltraCode-Goal: {_name(script)} refuses to start: {problem}.", file=sys.stderr)
        sys.exit(status)
    starts, untold = _told_starts(old=_name(script) in OLD_ROOT_SCRIPTS)
    if untold is not None and not _answers_untold(script):
        print(
            f"UltraCode-Goal: {_name(script)} refuses to start: it cannot be told whether a segment launch pinned this "
            f"repository, and so in which form its kernel scripts start: {untold}.",
            file=sys.stderr,
        )
        sys.exit(status)
    start = _one_of(starts)
    if start is None or not all(map(comparisons, starts)):
        return
    failed = comparisons(start)
    if _name(script) != PREFLIGHT and not os.path.exists(start):
        # No command on a start path that is gone can start: the refusal names the step that records a new one.
        print(f"UltraCode-Goal: {_name(script)} refuses to start: {_gone(start, script)}", file=sys.stderr)
        sys.exit(status)
    accepted = accepted_command(start, script)
    if _name(script) == PREFLIGHT and not os.path.exists(start):
        # Nothing can start on a start path that is gone: preflight starts in the kernel form on the interpreter it
        # runs on, and refuses unless a launch is due, which records a new start path.
        if sys.flags.isolated and sys.flags.no_site:
            return
        failed.append(
            "no file stands at the recorded start path any more, so preflight starts in the kernel form on the "
            "interpreter it runs on, inside the tested range, and its segment launch, where one is due, records a new "
            "start path"
        )
        accepted = accepted_command(os.path.realpath(sys.executable), script)
    print(
        f"UltraCode-Goal: {_name(script)} refuses to start: on this repository, which a segment launch pinned, a "
        "kernel script runs only in the kernel start form, isolated with no site on the recorded interpreter, and "
        f"{'; '.join(failed)}. Start it in the kernel start form, followed by its arguments:\n"
        f"{accepted}",
        file=sys.stderr,
    )
    sys.exit(status)
