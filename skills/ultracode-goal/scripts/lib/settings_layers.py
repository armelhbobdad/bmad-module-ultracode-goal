#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""Claude Code's settings layers, the options a session was started with, and the session's own mods folder: what can keep
UCG's hooks from running, and what Claude Code saves in a settings file.

A shared kernel module, not a command: scripts import it as
``from lib import settings_layers``. It reads files and the process table alone,
writes nothing and starts nothing but ``ps``. Every reading of a settings file, of
an option or of a mods folder is here, but for that of UCG's own hook entries and
allow rule in the local settings file, which lie with the code that writes them,
and for the bytes the pin hashes.

``silencers(project_root, claude)`` is what can switch every hook off, or every
one but a managed one, in the session whose `claude` process is ``claude``: the
settings ``disableAllHooks`` and ``allowManagedHooksOnly``, and the options
``--setting-sources``, ``--bare`` and ``--safe-mode``. It gives two lists: what it
found, and a line for what it could not read. What it could not read is no
finding.

A setting is found where a layer holds it as the JSON value ``true``, whatever
another layer holds and whatever Claude Code makes of it there. The layers, in
the order they are told:

- managed: ``managed-settings.json`` in the system's folder of managed settings,
  each file beside it in ``managed-settings.d`` whose name ends with ``.json`` and
  starts with no dot, in alphabetical order, and the copy Claude Code keeps of
  what a server gives, ``remote-settings.json`` in its own folder. The managed
  settings a macOS profile or the Windows registry holds are in no file, and are
  not read;
- user: ``settings.json`` in Claude Code's own folder, the one
  ``$CLAUDE_CONFIG_DIR`` names, else ``~/.claude``;
- project and local: ``.claude/settings.json`` and
  ``.claude/settings.local.json`` of ``project_root``;
- each file and each JSON text a ``--settings`` option of the process gives.

A file that is absent holds nothing. One that is there and is no regular file,
cannot be read, is no JSON or holds no object gives a line that names it and says
why. A file that starts with a byte order mark is read.

The options are those of the process alone, not of one above it. ``--settings``
and ``--setting-sources`` take the word after them, or what follows ``=``;
``--bare`` and ``--safe-mode`` are whole words; nothing after a lone ``--`` is an
option. ``--setting-sources`` is found where one of its lists leaves out
``local``, the settings UCG's hooks stand in. A mode is found by its option, and by
the variable of this call's own environment that Claude Code sets for it, unless
its value is empty, ``0``, ``false``, ``no`` or ``off``.

On Linux the words are those ``/proc`` holds, each as it was given. Elsewhere they
come from ``ps``, which prints them with a blank between and no mark of where one
ends: they are split at white space, and only a JSON text after ``--settings`` is
taken whole, by a JSON reader that stops at its end. So a word of a prompt that
reads ``--bare`` is taken for the option there, and a file named by a path from
the folder the session started in is not read, since ``ps`` does not tell that
folder.

A command line can hold a secret, in the JSON text of ``--settings`` above all.
Nothing here gives a word of it back, but the names of the four options and the
path of a settings file, and that path only where it holds no brace, no quotation
mark and no line break: a finding holds None in its place, and a line says that it
is not shown. The words of a JSON reader's error are given back nowhere.

``session_mods(session_ids)`` is the mods folder of each of those sessions that
holds anything, and a line for each that cannot be listed: the folder a session's
own mods lie in is ``dev-mods/<session id>`` in Claude Code's folder.

``hooks_disabled(folder)`` is whether the settings files of a checkout switch
every hook off, the local file's value before the project's: what
``launch_steps.slot_writer`` asks of a checkout whose guard is to write a handoff
slot. A checkout's own two files alone are asked there.

``allow_list(settings_file)`` is the list Claude Code saves an approval in.

Stdlib only.
"""

from __future__ import annotations

import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

from lib import pin_common, record_io, ucg_records

# The folder the managed settings lie in. No option and no variable names another.
_MANAGED = Path("/Library/Application Support/ClaudeCode" if sys.platform == "darwin" else "/etc/claude-code")
_MANAGED_FILE, _DROP_INS = "managed-settings.json", "managed-settings.d"
# In Claude Code's own folder: the copy of a server's managed settings, the user's settings and the sessions' mods.
_SERVER_COPY, _USER_FILE, _MODS = "remote-settings.json", "settings.json", "dev-mods"

# The layer a setting is found in, as a finding holds it.
MANAGED_LAYER, USER_LAYER, PROJECT_LAYER, LOCAL_LAYER = "managed", "user", "project", "local"
OPTION_FILE, OPTION_TEXT = "--settings file", "--settings text"

_EVERY_HOOK_OFF = "disableAllHooks"
_SILENCING_SETTINGS = (_EVERY_HOOK_OFF, "allowManagedHooksOnly")

_SETTINGS_OPTION, SOURCES_OPTION = "--settings", "--setting-sources"
# Each option that starts a mode in which no hook of UCG's runs, and the variable Claude Code sets for it.
_MODES = {"--bare": "CLAUDE_CODE_SIMPLE", "--safe-mode": "CLAUDE_CODE_SAFE_MODE"}
_OFF = ("", "0", "false", "no", "off")

# The list Claude Code saves an approval in, by its place in a settings file.
ALLOW = "permissions.allow"


# ---------------------------------------------------------------------------
# A settings file
# ---------------------------------------------------------------------------


def _object(text: str) -> dict:
    """The JSON object `text` holds. Raises record_io.RecordError, with no word of `text` or of the JSON reader in it."""
    try:
        held = json.loads(text)
    except ValueError:
        raise record_io.RecordError("it holds no JSON UCG reads") from None
    except RecursionError:
        raise record_io.RecordError("its JSON is nested too deep to read") from None
    if not isinstance(held, dict):
        raise record_io.RecordError("it holds no JSON object")
    return held


def _settings(path: Path) -> dict:
    """The JSON object the settings file at `path` holds, a byte order mark before it left out. Raises the OSError of a file
    that is absent or cannot be read, and record_io.RecordError where what stands there is no regular file, which is told
    before it is opened, since a pipe would hold the reader for ever, or holds no JSON object."""
    if not stat.S_ISREG(os.stat(path).st_mode):
        raise record_io.RecordError("it is no regular file")
    try:
        text = Path(path).read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError:
        raise record_io.RecordError("it is no UTF-8 text") from None
    return _object(text)


def _absent(error: Exception, path: Path) -> bool:
    """Whether `error`, met on `path`, says that nothing stands there: a link that leads nowhere is something."""
    return isinstance(error, FileNotFoundError) and not os.path.islink(path)


def _why(error: Exception, path: Path) -> str:
    """Why the file or the folder at `path`, on which `error` was met, was not read."""
    if isinstance(error, record_io.RecordError):
        return str(error)
    if isinstance(error, FileNotFoundError):
        return "it is absent" if _absent(error, path) else "it is a link that leads nowhere"
    return f"it cannot be read ({type(error).__name__})"


def _claude_folder() -> Path | None:
    """Claude Code's own folder, as the pin library finds it; None where no home folder can be told."""
    skills = pin_common.personal_skills_folder()
    return None if skills is None else skills.parent


def _layers(project_root: Path, unread: list[str]) -> list[tuple[str, Path]]:
    """Each settings file outside an option, there or not, with its layer, in the order they are told; a line in `unread`
    for the ones that cannot be named."""
    drop_ins, names = _MANAGED / _DROP_INS, []
    try:
        names = sorted(name for name in os.listdir(drop_ins) if name.endswith(".json") and not name.startswith("."))
    except OSError as error:
        if not _absent(error, drop_ins):
            unread.append(f"the {MANAGED_LAYER} settings were not read: {drop_ins}: {_why(error, drop_ins)}")
    files = [(MANAGED_LAYER, _MANAGED / _MANAGED_FILE), *((MANAGED_LAYER, drop_ins / name) for name in names)]
    folder = _claude_folder()
    if folder is None:
        told = "no home folder can be told, so neither can Claude Code's own"
        unread.append(f"the {USER_LAYER} settings, and the {MANAGED_LAYER} ones a server gives, were not read: {told}")
    else:
        files += [(MANAGED_LAYER, folder / _SERVER_COPY), (USER_LAYER, folder / _USER_FILE)]
    root = Path(project_root)
    return [*files, (PROJECT_LAYER, root / pin_common.PROJECT_SETTINGS), (LOCAL_LAYER, root / pin_common.LOCAL_SETTINGS)]


def is_server_copy(path) -> bool:
    """Whether `path` is the copy Claude Code keeps of the managed settings a server gives."""
    folder = _claude_folder()
    return folder is not None and Path(path) == folder / _SERVER_COPY


def _held_silencers(settings: dict, layer: str, path: Path | None) -> list[dict]:
    """A finding for each setting of `settings` that silences hooks, held in `layer` by the file at `path`."""
    shown = None if path is None else str(path)
    return [{"setting": name, "layer": layer, "path": shown} for name in _SILENCING_SETTINGS if settings.get(name) is True]


def hooks_disabled(folder) -> bool:
    """Whether the settings files of the checkout at `folder` switch every hook off: `disableAllHooks` in the local one,
    which comes before the project's, else in the project's. One that does not read says nothing."""
    for name in (pin_common.LOCAL_SETTINGS, pin_common.PROJECT_SETTINGS):
        try:
            held = _settings(Path(folder) / name)
        except (OSError, record_io.RecordError):
            continue
        if _EVERY_HOOK_OFF in held:
            return held[_EVERY_HOOK_OFF] is True
    return False


def allow_list(settings_file) -> list[str]:
    """The entries of `permissions.allow` in `settings_file`, in its order; none where it holds no `permissions` or no
    `allow`. Raises the OSError of a file that is absent or cannot be read, and record_io.RecordError where what stands
    there is no regular file, or holds no list of texts under that key."""
    permissions = _settings(Path(settings_file)).get("permissions", {})
    if not isinstance(permissions, dict):
        raise record_io.RecordError("its permissions is no JSON object")
    allow = permissions.get("allow", [])
    if not isinstance(allow, list):
        raise record_io.RecordError(f"its {ALLOW} is no list")
    if not all(isinstance(entry, str) for entry in allow):
        raise record_io.RecordError(f"its {ALLOW} holds an entry that is no text")
    return allow


# ---------------------------------------------------------------------------
# The options of the session's process
# ---------------------------------------------------------------------------


class _NoCommandLine(Exception):
    """A command line that tells no option: the message says why, and holds no word of it."""


_THE_LINE = "the command line of its `claude` process"
# A `--settings` whose value starts with a brace, in a line `ps` printed.
_TEXT_AHEAD = re.compile(rf"(?:^|(?<=\s)){_SETTINGS_OPTION}[=\s]\s*(?=\{{)")


def _split(line: str) -> list[str]:
    """The words of `line`, as `ps` printed it: split at white space, and the JSON text a `--settings` gives taken whole.
    Where such a text does not parse, no word after it can be told from its own: that option with a value that does not
    parse either is the last of the words, and none of the text is among them."""
    words: list[str] = []
    at = 0
    while (option := _TEXT_AHEAD.search(line, at)) is not None:
        words += line[at : option.start()].split()
        try:
            _, end = json.JSONDecoder().raw_decode(line, option.end())
        except (ValueError, RecursionError):
            return [*words, _SETTINGS_OPTION, "{"]
        words += [_SETTINGS_OPTION, line[option.end() : end]]
        at = end
    return words + line[at:].split()


def _words_by_ps(pid: int) -> list[str]:
    """The words of the command line of the process `pid`, its program first, from `ps`, asked with the time limit and in
    the environment the process table is read with."""
    ps = ucg_records._PS
    asked = [ps, "-ww", "-o", "args=", "-p", str(pid)]
    try:
        done = subprocess.run(
            asked, env=ucg_records._PS_VARIABLES, stdin=subprocess.DEVNULL, capture_output=True, timeout=ucg_records._PS_TIMEOUT
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise _NoCommandLine(f"{ps} gave no command line ({type(error).__name__})") from None
    if done.returncode != 0:
        raise _NoCommandLine(f"{ps} gave no command line (exit {done.returncode})")
    line = os.fsdecode(done.stdout).strip()
    if line.startswith(("(", "[")):  # how `ps` shows a process whose arguments it cannot read
        raise _NoCommandLine(f"{_THE_LINE} cannot be read (ps gives its name alone)")
    return _split(line)


def _command_line(claude: ucg_records.Process | None) -> list[str]:
    """The words the process `claude` was started with, its program left out. Raises _NoCommandLine."""
    if claude is None:
        raise _NoCommandLine("no `claude` process runs above this call")
    if sys.platform == "linux":
        try:
            data = Path(f"{ucg_records._PROC}/{claude.pid}/cmdline").read_bytes()
        except OSError as error:
            raise _NoCommandLine(f"{_THE_LINE} cannot be read ({type(error).__name__})") from None
        words = [os.fsdecode(word) for word in data.removesuffix(b"\0").split(b"\0")] if data.strip(b"\0") else []
    else:
        words = _words_by_ps(claude.pid)
    if not words:
        raise _NoCommandLine(f"{_THE_LINE} is empty")
    return words[1:]


def _options(words: list[str]) -> tuple[dict[str, list[str]], set[str]]:
    """Of `words`, the values of each option that takes one, an empty one where nothing stands after it, and the options
    that start a mode. A word taken as a value is no option, and none after a lone `--` is."""
    values: dict[str, list[str]] = {_SETTINGS_OPTION: [], SOURCES_OPTION: []}
    modes = set()
    left = iter(words)
    for word in left:
        if word == "--":
            break
        name, equals, value = word.partition("=")
        if name in values:
            values[name].append(value if equals else next(left, ""))
        elif word in _MODES:
            modes.add(word)
    return values, modes


def _shown(path: Path) -> str | None:
    """`path` as a finding and a line show it; None where it holds what may be a part of a JSON text, a line break, or what
    no record can hold."""
    name = str(path)
    try:
        name.encode("utf-8")
    except UnicodeEncodeError:
        return None
    return None if any(character in name for character in '{}"') or name.splitlines() != [name] else name


def _started_in(claude: ucg_records.Process) -> Path | None:
    """The folder the process `claude` runs in, where it can be told."""
    try:
        return Path(os.readlink(f"{ucg_records._PROC}/{claude.pid}/cwd")) if sys.platform == "linux" else None
    except OSError:
        return None


def _given_settings(value: str, claude: ucg_records.Process) -> tuple[list[dict], str | None]:
    """The silencing settings in what one `--settings` of `claude` gives, the file or the JSON text `value`; and why it was
    not read, None where it was. Neither holds a part of a JSON text."""
    text = value.strip()
    if not text:
        return [], f"its `{_SETTINGS_OPTION}` names no file and gives no JSON text"
    if text.startswith("{"):
        try:
            return _held_silencers(_object(text), OPTION_TEXT, None), None
        except record_io.RecordError as error:
            return [], f"the JSON text its `{_SETTINGS_OPTION}` gives: {error}"
    path, why = Path(value), None
    if not path.is_absolute():
        folder = _started_in(claude)
        path, why = (path, "the folder the session started in cannot be told") if folder is None else (folder / path, None)
    shown = _shown(path)
    if why is None:
        try:
            return _held_silencers(_settings(path), OPTION_FILE, None if shown is None else path), None
        except (OSError, record_io.RecordError) as error:
            why = _why(error, path)
    named = "which is not shown" if shown is None else shown
    return [], f"the file its `{_SETTINGS_OPTION}` names, {named}: {why}"


def _without_local(sources: str) -> bool:
    """Whether the list `sources`, as `--setting-sources` takes it, leaves out the local settings."""
    return LOCAL_LAYER not in [name.strip() for name in sources.split(",")]


def _session_options(claude: ucg_records.Process | None) -> tuple[list[dict], str | None]:
    """What the options of the process `claude`, and the variables of this call's environment that stand for two of them,
    can keep hooks from running with; and the one line on what of the options was not read, None where all of it was."""
    found: list[dict] = []
    unread: list[str] = []
    line = None
    try:
        values, modes = _options(_command_line(claude))
    except _NoCommandLine as error:
        values, modes, line = {}, set(), f"this session's options were not read: {error}"
    for value in values.get(_SETTINGS_OPTION, []):
        held, why = _given_settings(value, claude)
        found += held
        unread += [] if why is None else [why]
    if any(_without_local(sources) for sources in values.get(SOURCES_OPTION, [])):
        found.append({"option": SOURCES_OPTION, "seen": [SOURCES_OPTION]})
    for option, variable in _MODES.items():
        on = os.environ.get(variable, "").strip().lower() not in _OFF
        seen = [*([option] if option in modes else []), *([variable] if on else [])]
        found += [{"option": option, "seen": seen}] if seen else []
    if unread:
        line = f"this session's options were not read in full: {'; '.join(dict.fromkeys(unread))}"
    return found, line


def silencers(project_root, claude: ucg_records.Process | None) -> tuple[list[dict], list[str]]:
    """What can keep UCG's hooks from running in the session whose `claude` process is `claude`, None where there is none,
    with its checkout at `project_root`; and a line for each settings file that was not read, and one for the options.

    A finding of a setting holds the `setting`, its `layer`, and the `path` of the file, None for a JSON text and for a
    path that is not shown. A finding of an option holds the `option`, and under `seen` each way it was seen, the option
    itself and the variable that stands for it. Each finding is told once."""
    unread: list[str] = []
    found: list[dict] = []
    for layer, path in _layers(project_root, unread):
        try:
            found += _held_silencers(_settings(path), layer, path)
        except (OSError, record_io.RecordError) as error:
            if not _absent(error, path):
                unread.append(f"the {layer} settings were not read: {path}: {_why(error, path)}")
    by_options, line = _session_options(claude)
    found += by_options
    return [finding for at, finding in enumerate(found) if finding not in found[:at]], unread + ([] if line is None else [line])


# ---------------------------------------------------------------------------
# The mods of a session
# ---------------------------------------------------------------------------


def _names_a_folder(session_id: str) -> bool:
    """Whether `session_id` is the name of one folder: a part of a path, that a record can hold."""
    try:
        session_id.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return session_id not in ("", ".", "..") and "/" not in session_id and "\0" not in session_id


def session_mods(session_ids) -> tuple[list[str], list[str]]:
    """The mods folder of each session of `session_ids` that holds anything, a hidden file and an empty folder included; and
    a line for each that is there and cannot be listed, so that it is not taken for an empty one. An absent one holds
    nothing."""
    folder = _claude_folder()
    if folder is None:
        return [], ["no home folder can be told, so neither can the folder the session's mods lie in"]
    found, unread = [], []
    for session_id in session_ids:
        if not _names_a_folder(session_id):
            unread.append(f"the session id {json.dumps(session_id)} names no folder of its own")
            continue
        mods = folder / _MODS / session_id
        try:
            if os.listdir(mods):
                found.append(str(mods))
        except OSError as error:
            if not _absent(error, mods):
                unread.append(f"{mods}: {_why(error, mods)}")
    return found, unread
