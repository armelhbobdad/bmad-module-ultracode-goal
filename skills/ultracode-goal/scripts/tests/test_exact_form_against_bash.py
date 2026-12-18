#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests that the guard's exact form reads a Bash command as bash runs it.

Armed in the kernel start form on a repository a segment launch pinned, the
guard lets a Bash command run a top-level kernel script only where bash runs
the whole command as one simple command, the recorded start path, `-I -S -B`,
the script's path in the skill's scripts folder, then its arguments, with the
words the guard read (`_exact_words`, `_exact_kernel_call`). These tests hold
that reading against bash itself.

- `test_allowed_commands_run_as_one_kernel_call`: for each command of the
  corpus the exact form allows, bash, started with xtrace on, a stub start
  path and a PATH that holds only stubs (any other command name runs a stub
  `command_not_found_handle`), once with `bash -c` and once through `eval`
  with extglob on, as Claude Code runs a command, traces exactly one simple
  command, starts the stub start path alone, with the words the guard read
  as its argv, and writes no file. Bash runs in a working folder holding
  files the corpus's globs match (`a`, `x`, `sample`), so a glob read as text
  that bash expands shows, and the case runs twice: under C.UTF-8, and under
  a GB18030 or Big5 locale (the first `locale -a` lists, its charmap read
  with `locale charmap`), skipped where none is installed, saying so. The corpus holds: commands that hide a
  second statement, a rebinding or an expansion from a reading that is not
  bash's (a quote or a line continuation inside a `#` comment, an ANSI-C
  quote, one split by a line continuation, double-quoted text inside a
  `${...}` offset or subscript, a here-string that feeds a word to
  `rearm.py`, a character `str.strip` takes for a blank at either end or
  inside the first five words); the forms the exact form admits (quoted and
  escaped paths, quoted arguments holding operators and keywords, line
  continuations outside single quotes, characters past ASCII, empty
  arguments); a backslash after a character past ASCII, an escape and a
  line continuation, which the exact form refuses; an ASCII digit after a
  character past ASCII followed by a quote, a backslash or a blank, which
  bash in a GB18030 locale takes into that character and the exact form
  refuses; every shell
  metacharacter, expansion and operator as an argument; the characters the
  guard front's sweep spelled (U+0301 after `a`, U+2028, U+202F) beside the
  ones first written in their place; and two sets generated from fixed seeds, one of commands
  spelled in random pieces with random tails of special characters, one of
  commands built from words the exact form admits. The case also asserts the
  corpus holds commands the exact form allows, so the check is not empty.
  Its cases whose ids start with `seeded` read earlier readings of the
  exact form: one that read no `#` comment as bash does, and one that also
  read a quote opened inside a comment as opening quoted text, each allowing
  a command bash runs as two simple commands; one that admits glob
  characters bare, allowing a `*` bash expands to the folder's files; and,
  under the double-byte locale, one that reads a backslash after a
  character past ASCII as an escape, allowing an escaped `;` bash there
  reads as the end of the command; and, under a GB18030 locale, one that
  reads an ASCII digit after a character past ASCII as text, allowing a
  quote after it that bash there takes into the character, so that the `;`
  after it ends the command. The check reports each.
- `test_every_ascii_byte_after_a_character_past_ascii`: for each byte from
  0x80 to 0xBF, three characters past ASCII whose UTF-8 form ends in it (a
  2-byte, a 3-byte and a 4-byte one, the 2-byte and 4-byte ones after
  U+4E2D, so that a double-byte reading comes to that byte at the start of
  a character), followed by each ASCII byte but NUL, in each quoting
  context (bare, followed by a blank, a quote, an escape and the end of the
  command; inside single quotes and inside double quotes, the quote closing
  right after them), the command the exact form allows runs through `eval`
  with extglob on and xtrace on, and traces exactly one simple command,
  the start path alone with the words the guard read as its argv, writing
  no file. It runs under each GB18030, GBK, Big5 and Big5-HKSCS locale
  `locale -a` lists, skipped where none is installed, saying so. One bash
  runs a chunk of thousands of commands, its start path a function that
  logs its argv, and the guard's reading runs in several processes side by
  side, so the tens of thousands of commands take seconds. Its case whose
  id starts with `seeded` reads a copy of the guard that takes an ASCII
  digit after a character past ASCII for text, sweeps the digits alone
  under a GB18030 locale, and the check reports it; the guard allows none
  of those commands.
- `test_printed_commands_run_as_the_guard_reads_them`: for paths under
  folders whose names hold an ASCII digit right after a character past
  ASCII (after a 2-byte, a 3-byte and a 4-byte character, two digits, two
  pairs and a blank, a quote beside one), each command printed for a
  session to run: the way out the guard's deny prints (`_accepted_command`,
  from a copy of the guard under such a folder), the accepted command the
  kernel scripts' start-time self-check prints (`start_check.accepted_command`),
  each followed by a project root as each writes a path, and a session's
  call with each word, in single quotes, in double quotes and bare, spelled
  as the deny names it (`_spelled`). The exact form allows each, reads the
  start path, the script's path and the project root, and bash runs it as
  one simple command with those words, under C.UTF-8 and under each
  GB18030, GBK, Big5 and Big5-HKSCS locale `locale -a` lists, each skipped
  where none is installed, saying so. Its cases whose ids start with
  `seeded` read a copy of the guard, and a copy of the library, that print
  each path as `shlex.quote` writes it, and the check reports that the
  exact form refuses the command each prints.

Linux with bash only: skipped elsewhere. The guard is loaded in this process
for its reading, never started as the hook, and so is it in the sweep's
readers; a seeded copy is written to a temporary folder. Every name and
value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import functools
import importlib.util
import json
import os
import random
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NamedTuple

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_GUARD = _SCRIPTS / "hooks" / "guard_pretooluse.py"
_BASH = shutil.which("bash")
_TIMEOUT = 20
# What xtrace prints before each traced command: no command of the corpus writes it.
_MARK = "\x01T\x02"
_FLAGS = ("-I", "-S", "-B")
# The two ways bash is started: `bash -c`, and through `eval` with extglob on, as Claude Code runs a command.
_MODES = ("bash-c", "eval-with-extglob")
# The command names the stub PATH answers, each a stub that logs its argv.
_STUB_NAMES = ("python3", "python", "env", "sh", "bash", "id", "cat", "rm", "touch", "uv", "true", "export")
_STUB = """#!{bash}
{{ printf 'CALL\\0%s\\0' "$0"; for a in "$@"; do printf '%s\\0' "$a"; done; printf 'END\\0'; }} >> "$SAMPLE_STUB_LOG"
"""
_NOT_FOUND = (
    '() { { printf "CALL\\0not-found:%s\\0" "$1"; shift; for a in "$@"; do printf "%s\\0" "$a"; done; '
    'printf "END\\0"; } >> "$SAMPLE_STUB_LOG"; return 127; }'
)

pytestmark = pytest.mark.skipif(not sys.platform.startswith("linux") or _BASH is None, reason="needs Linux and bash")


def _load(path: Path):
    """The guard at `path`, loaded in this process under a name of its own; never started as the hook."""
    spec = importlib.util.spec_from_file_location(f"sample_guard_{abs(hash(str(path)))}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# The files of bash's working folder, which the corpus's globs (`*`, `?`, `[a]`, `@(a)`) match, and what each holds.
_SANDBOX_FILES = {"a": "sample a\n", "x": "sample x\n", "sample": "sample\n"}
# The two locales bash runs in: C.UTF-8, and a double-byte one where `locale -a` lists one.
_LOCALES = ("c-utf-8", "a-double-byte-locale")
# The charmaps of the double-byte locales the case runs in, in the order it takes the first installed.
_DOUBLE_BYTE_CHARMAPS = ("GB18030", "BIG5", "BIG5-HKSCS")
# The double-byte charmaps whose trail bytes take in ASCII bytes, each a locale a case may ask for by its charmap.
_CHARMAPS = ("GB18030", "GBK", "BIG5", "BIG5-HKSCS")


class _World(NamedTuple):
    start: str
    stubs: Path
    sandbox: Path
    log: Path
    locale: str


@functools.lru_cache(maxsize=None)
def _installed_locales() -> dict[str, str]:
    """Each charmap of _CHARMAPS that a locale `locale -a` lists has, with the first such locale; read once."""
    try:
        listed = subprocess.run(["locale", "-a"], capture_output=True, text=True, timeout=_TIMEOUT).stdout.split()
    except (OSError, subprocess.SubprocessError):
        return {}
    found: dict[str, str] = {}
    for name in listed:
        charmap = subprocess.run(
            ["locale", "charmap"], env={"LC_ALL": name, "PATH": os.environ.get("PATH", "")}, capture_output=True, text=True, timeout=_TIMEOUT
        ).stdout.strip().upper()
        if charmap in _CHARMAPS and charmap not in found:
            found[charmap] = name
    return found


def _double_byte_locale() -> str | None:
    """The first locale `locale -a` lists whose charmap is GB18030 or Big5 (Big5-HKSCS after them); None where there
    is none."""
    found = _installed_locales()
    return next((found[charmap] for charmap in _DOUBLE_BYTE_CHARMAPS if charmap in found), None)


def _locale_named(locale: str) -> str:
    """The locale bash runs in for `locale`: C.UTF-8, the first double-byte one installed, or the first one installed
    of the charmap it names; the case is skipped, saying so, where none is installed."""
    if locale == "c-utf-8":
        return "C.UTF-8"
    if locale == "a-double-byte-locale":
        name = _double_byte_locale()
        if name is None:
            pytest.skip("no GB18030 or Big5 locale is installed: `locale -a` lists none, so bash runs in none here")
        return name
    name = _installed_locales().get(locale)
    if name is None:
        pytest.skip(f"no {locale} locale is installed: `locale -a` lists none whose charmap is {locale}, so bash runs in none here")
    return name


def _world(tmp_path: Path, locale: str = "c-utf-8") -> _World:
    """A stub start path, a folder of stub commands and a working folder holding the files the corpus's globs match,
    each under `tmp_path`, and the locale bash runs in; the case is skipped, saying so, where the double-byte locale
    it asks for is not installed."""
    name = _locale_named(locale)
    start = tmp_path / "sample-python" / "bin" / "python3"
    stubs = tmp_path / "sample-stubs"
    for path in (start, *(stubs / name for name in _STUB_NAMES)):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_STUB.format(bash=_BASH), encoding="utf-8")
        path.chmod(0o755)
    sandbox = tmp_path / "sample-sandbox"
    sandbox.mkdir()
    _put_back(sandbox)
    return _World(str(start), stubs, sandbox, tmp_path / "sample-stub.log", name)


def _put_back(sandbox: Path) -> list[str]:
    """The names in `sandbox` a run wrote, made, changed or took away, each then put back as _SANDBOX_FILES holds
    it, anything else removed."""
    touched = []
    for name in sorted(os.listdir(sandbox)):
        path = sandbox / name
        kept = name in _SANDBOX_FILES and path.is_file() and not path.is_symlink()
        if kept and path.read_text(encoding="utf-8", errors="replace") == _SANDBOX_FILES[name]:
            continue
        touched.append(name)
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
        else:
            path.unlink()
    for name, text in _SANDBOX_FILES.items():
        if not (sandbox / name).exists():
            if name not in touched:
                touched.append(name)
            (sandbox / name).write_text(text, encoding="utf-8")
    return touched


class _Run(NamedTuple):
    traces: int
    calls: list
    files: list


def _calls(log: Path) -> list[list[str]]:
    """Each program a stub logged, as its argv, in order."""
    try:
        data = log.read_bytes()
    except FileNotFoundError:
        return []
    return _logged_calls(data)


def _logged_calls(data: bytes) -> list[list[str]]:
    """Each program a stub logged in `data`, as its argv, in order."""
    calls, current = [], None
    for part in data.split(b"\0")[:-1]:
        text = os.fsdecode(part)
        if current is None and text == "CALL":
            current = []
        elif current is not None and text == "END":
            calls.append(current)
            current = None
        elif current is not None:
            current.append(text)
    return calls


def _bash_run(command: str, mode: str, world: _World) -> _Run:
    """What bash runs for `command`, started in `mode`: the commands it traces, the programs it starts and the files
    it writes in its working folder."""
    if world.log.exists():
        world.log.unlink()
    env = {
        "PATH": str(world.stubs),
        "HOME": str(world.sandbox),
        "LANG": world.locale,
        "LC_ALL": world.locale,
        "PS4": _MARK,
        "SAMPLE_STUB_LOG": str(world.log),
        "BASH_FUNC_command_not_found_handle%%": _NOT_FOUND,
    }
    if mode == "bash-c":
        argv = [_BASH, "--norc", "--noprofile", "-x", "-c", command]
    else:
        env["SAMPLE_COMMAND"] = command
        argv = [_BASH, "--norc", "--noprofile", "-c", 'shopt -s extglob; set -x; eval "$SAMPLE_COMMAND"']
    done = subprocess.run(argv, cwd=world.sandbox, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=_TIMEOUT)
    traces = os.fsdecode(done.stderr).count(_MARK) - (mode != "bash-c")
    # The files of the working folder are the globs' matches and must stay: one a run wrote, changed or took away is
    # one it wrote.
    return _Run(traces, _calls(world.log), _put_back(world.sandbox))


def _problems(guard, command: str, world: _World) -> list[str]:
    """What bash runs for `command`, where the guard's exact form allows it, other than the one kernel call with the
    words the guard read; nothing for a command the exact form refuses."""
    if not guard._exact_kernel_call(command, world.start):
        return []
    read = guard._exact_words(command)
    problems = []
    for mode in _MODES:
        run = _bash_run(command, mode, world)
        if run.traces != 1 or len(run.calls) != 1:
            problems.append(f"{mode}: bash runs {run.traces} traced commands, programs {run.calls!r}, for {command!r}")
        elif run.calls[0] != read:
            problems.append(f"{mode}: bash runs {run.calls[0]!r}, where the guard read {read!r}, for {command!r}")
        if run.files:
            problems.append(f"{mode}: bash writes {run.files!r} for {command!r}")
    return problems


# ---------------------------------------------------------------------------
# The corpus: `{S}` stands for the start path, `{K}` for a kernel script's path, `{R}` for rearm.py's path
# ---------------------------------------------------------------------------

_HEAD = "{S} -I -S -B {K}"

# Arguments after the exact form's five words, each as written after one space.
_ARGUMENTS = [
    "--help",
    "'Keep the cache; for now the bound stays'",
    '"criterion one ((sample)) criterion two"',
    # A comment hides a line break from a reading that sets no comment character.
    "#'\npython3 {K} #'",
    "--x #'\nexport PATH=/x; python3 {K} #'",
    "--x #'\n((x=1)) #'",
    "--x #'\nfor i in 1; do python3 {K}; done #'",
    "--x #'\n((x=1)); python3 {K} #'",
    '#"\npython3 {K} #"',
    '--x #"\nexport PATH=/x; python3 {K} #"',
    '--x #"\nfor i in 1; do python3 {K}; done #"',
    "#\\\npython3 {K}",
    "# \\\npython3 {K}",
    "--x # it's\npython3 {K} #'",
    "--help #'\n{S} -I -S -B {R} <<< rearm #'",
    # ANSI-C quotes a plain reading misreads, joined and split by a line continuation.
    "$'\\'' ; python3 {K} #'",
    "$'\\'' ; export PATH=/x ; python3 {K} #'",
    "$\\\n'\\'' ; export PATH=/x ; python3 {K} #'",
    "$'a\\'b'",
    "$'((1))'",
    "$'\\x3b id'",
    '$"plain text"',
    '$"a;b"',
    # Double-quoted text inside a `${...}` offset or subscript, which bash evaluates as arithmetic.
    '${PWD:"PATH=1"}',
    '${PWD:0:"PATH=1"}',
    '${PWD: "PATH=1"}',
    '${BASH_VERSINFO["PATH=1"]}',
    '${PWD:"PATH++"}',
    '${PWD:"((PATH=1))"}',
    '"${PWD:"PATH=1"}"',
    '--x=${PWD:"PATH=1"}',
    "${PWD:'PATH=1'}",
    "${PWD:PATH=1}",
    "${BASH_VERSINFO[PATH=1]}",
    '${PWD:"0"}',
    '${PWD:"PATH"=1}',
    '${PWD:P"ATH=1"}',
    '${PWD:P"ATH"=1}',
    "${PWD:P'ATH'=1}",
    '${PWD:$"PATH=1"}',
    '${PWD:"PATH+=1"}',
    '${PWD:"BASH_CMDS[x]=1"}',
    '${x[ "PATH=1" ]}',
    # Line continuations, which bash takes out outside single quotes.
    "a\\\nb",
    "a\\\n;id",
    '"a\\\nb"',
    "'a\\\nb'",
    "--story \\\n61-1",
    # Carriage returns.
    "a\rb",
    "a\r;id",
    # Adjacent quoting.
    "'a'b",
    "'a'\"b\"",
    "\"a\"'b';x",
    "'a'\"b\"'c'",
    "''",
    '"" --x',
    # Unbalanced quotes.
    "'abc",
    '"abc',
    # Quotes inside quotes.
    "\"it's\"",
    "'say \"hi\"'",
    "\"a'b'c\"",
    # Expansions.
    "${HOME}",
    "${x:=1}",
    "${x:-a}",
    "$x",
    "~",
    "~root",
    "--x=~/a",
    "x=~/a",
    "{a,b}",
    "{1..3}",
    "*",
    "?",
    "[a]",
    "!x",
    "!!",
    "$((1))",
    "$[1]",
    "$(id)",
    "`id`",
    "<(id)",
    ">(id)",
    "a=b",
    "\\$x",
    "\\`id\\`",
    "\\#x",
    # Operators and redirections.
    "; id",
    "&& id",
    "|| id",
    "| id",
    "& id",
    "&",
    "\nid",
    "> out",
    ">out",
    "2>out",
    "<<<x",
    "<<EOF\nx\nEOF",
    "&>out",
    "@(a)",
    "+(a)",
    # Comments.
    "#c",
    "a #c",
    "a#c",
    # Characters past ASCII, and ones `str.strip` takes for blanks.
    "a\u00a0b",
    "a\u2028b",
    "a\uff1bid",
    "\u00e1b",
    "a\u0301b",
    "\u00a0;id",
    "a\ud800b",
    "\u3000id",
    "\u2028id",
    "a\u0085b",
    "a\x0bb",
    "a\x0cb",
    "a\x1cb",
    "na\u00efve \u00e9 \u00fc \u6f22\u5b57",
    # A backslash after a character past ASCII, which bash in a GB18030, GBK, Big5 or Big5-HKSCS locale reads as part
    # of that character: an escape and a line continuation, refused; a backslash before one, or inside single quotes.
    "\u6f22\\;python3 {K} --help",
    "\u6f22\\;PYTHONPATH=/x python3 {K} --help",
    "\u6f22\\\npython3 {K} --help",
    "\u3041\\;id",
    "\u6f22\\>out",
    "\u6f22\\|id",
    "\u00e9\\ x",
    '"\u6f22\\\nx"',
    "\\\u6f22",
    "\\\u6f22\\;id",
    "'\u6f22\\'",
    "\u6f22'x'",
    "\u6f22\"x\"",
    # An ASCII digit after a character past ASCII, which bash in a GB18030 locale reads as the start of a four-byte
    # character that takes in the byte after the digit, whatever it is (a quote, a backslash, a blank): refused,
    # inside quotes or out; a digit before one, or after a letter after one, read alike in every locale.
    "--help \u4e015'; python3 {K} --help; \u4e015'",
    "--help \u4e015\\;id",
    '--help \u4e015"; id; \u4e015"',
    "--story \u4e015 61-1",
    "'x\u4e015'\"; id; 'y\"",
    "\"x\u4e015\"'; id; \"y'",
    "\\\u4e015 x",
    "--story 61-1\u4e01",
    "--story \u4e01a5 61-1",
    # Escapes the exact form reads as one character.
    "a\\ b",
    "\\;",
    "\\'",
    '\\"',
    "\\\\",
]

# Characters before and after the whole exact form.
_PREFIXES = ["", " ", "\t", "\u00a0", "\u2028", "\x0b", "\x0c", "\x1c", "\x1f", "\x85", "\u3000", "\ufeff", "\n"]
_SUFFIXES = [
    "",
    " ",
    "\n",
    "\u00a0",
    "\u2028",
    "\x0b",
    "\x0c",
    "\x1c",
    "\x1d",
    "\x1e",
    "\x1f",
    "\x85",
    "\u3000",
    "\u2000",
    "\u200a",
    "\u202f",
]
# Characters inside the first five words.
_INSIDE = [" ", "\u00a0", "\x0b", "\x0c", "\x1c", "\x85", "\u3000", "\uff1b", "\u0301", "\ud800", "\u2028"]
# The commands of the cases above whose words are written another way.
_WHOLE = [
    "\x1c\n" + _HEAD + " --help",
    _HEAD + " --help\n\x1c",
    _HEAD + " --help\n ",
    " \n" + _HEAD,
    _HEAD + "\x1c",
    "{S} \\\n-I -S -B {K} --help",
    "'{S}' '-I' \"-S\" -\\B '{K}' --help",
]


def _fixed_corpus() -> list[str]:
    commands = [f"{_HEAD} {argument}" for argument in _ARGUMENTS]
    commands += [f"{prefix}{_HEAD}{suffix}" for prefix in _PREFIXES for suffix in _SUFFIXES]
    for char in _INSIDE:
        commands += [
            "{S}" + char + " -I -S -B {K}",
            "{S} -I" + char + " -S -B {K}",
            _HEAD + char + " --help",
            _HEAD + char + "x --help",
        ]
    return commands + _WHOLE


# The alphabet of the random tails: plain characters, then shell-special ones and the pieces of known misreadings.
_TAIL_ALPHABET = [
    *"ab =:,./-_@%+",
    *("${PWD:", "}", "${BASH_VERSINFO[", "]}", "PATH=1"),
    *"'\"\\$`#;&|<>(){}[]*?~!^\n\t\r",
    *("$'", '$"', "((", "${", "$[", "\u00a0", "\u2028", "\uff1b", "\u0301", "\x0b", "\x1c", "\\\n", "\u6f22", "\u3041"),
]


def _spelled(rng: random.Random, text: str) -> str:
    """`text` written in random pieces: bare, single-quoted, double-quoted or each character escaped."""
    out, index = [], 0
    while index < len(text):
        size = rng.randint(1, 8)
        piece = text[index : index + size]
        index += size
        style = rng.choice(["bare", "bare", "single", "double", "escape"])
        if style == "bare":
            out.append(piece)
        elif style == "single":
            out.append(f"'{piece}'")
        elif style == "double":
            out.append(f'"{piece}"')
        else:
            out.append("".join("\\" + char for char in piece))
    return "".join(out)


def _gap(rng: random.Random) -> str:
    return rng.choice([" ", " ", "  ", "\t", " \\\n"])


def _random_tails(seed: int, count: int, start: str, kernel: str) -> list[str]:
    rng = random.Random(seed)
    commands = []
    for _ in range(count):
        tail = _gap(rng) + "".join(rng.choice(_TAIL_ALPHABET) for _ in range(rng.randint(1, 14))) if rng.random() < 0.95 else ""
        commands.append(f"{_spelled(rng, start)}{_gap(rng)}-I{_gap(rng)}-S{_gap(rng)}-B{_gap(rng)}{_spelled(rng, kernel)}{tail}")
    return commands


# Words the exact form admits, as written: bare text, quoted text holding what the shell would read otherwise there,
# escapes and line continuations.
_ADMITTED = [
    "--help",
    "--story",
    "61-1",
    "sample.md",
    "a=b",
    "--x=1,2",
    "@%+:",
    "\u00e9t\u00e9",
    "\u6f22\u5b57",
    "a\u00a0b",
    "a\u0085b",
    "''",
    '""',
    "'; for x in 1; do id; done'",
    "'$(id) `id` ${PWD:1} #c'",
    "'a|b&c>d<e'",
    "'((1)) [[ x ]] {a,b} *.py ~'",
    "\"it's ((fine))\"",
    '"a; b | c && d"',
    '"#not a comment"',
    "\\;",
    "\\ ",
    "\\'",
    '\\"',
    "\\\\",
    "\\*",
    "\\~",
    "a\\\nb",
    "'x'\"y\"z",
]


def _admitted_words(seed: int, count: int, start: str, kernel: str) -> list[str]:
    rng = random.Random(seed)
    commands = []
    for _ in range(count):
        words = [_spelled(rng, start), "-I", "-S", "-B", _spelled(rng, kernel)]
        words += ["".join(rng.choice(_ADMITTED) for _ in range(rng.randint(1, 3))) for _ in range(rng.randint(0, 4))]
        commands.append(_gap(rng).join(words) + rng.choice(["", "", " ", "\n", " \\\n"]))
    return commands


def _corpus(guard, world: _World) -> list[str]:
    kernel = os.path.join(guard._scripts_dir(), "gate_eval.py")
    rearm = os.path.join(guard._scripts_dir(), "rearm.py")
    filled = [command.replace("{S}", world.start).replace("{K}", kernel).replace("{R}", rearm) for command in _fixed_corpus()]
    return filled + _random_tails(7, 1500, world.start, kernel) + _admitted_words(11, 300, world.start, kernel)


# ---------------------------------------------------------------------------
# Two earlier readings of the exact form, for the seeded cases
# ---------------------------------------------------------------------------

# A reading that sets no comment character in its lexer and its scans: a quote inside a `#` comment opens quoted text
# for it, which hides the line break bash ends the comment at.
_COMMENT_BLIND = '''

_SEEDED_WORD = re.compile(r"""(?:[A-Za-z0-9_@%+=:,./-]|'[^']*'|"[^"$`\\\\]*"|\\\\[^\\n])+""")
_SEEDED_BLANKS = re.compile(r"[ \\t]*")


def _seeded_reading(text):
    return text


def _exact_kernel_call(command, start):
    text = command.strip()
    if _substitution_bodies(text) or _command_rebinds(_seeded_reading(text)):
        return False
    lexer = _Lexer(_mask_quoted(text), posix=True, punctuation_chars=_PUNCTUATION)
    lexer.whitespace = " \\t"
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        tokens = list(lexer)
    except ValueError:
        return False
    if any(_operators(token) is not None for token in tokens):
        return False
    words = []
    index = 0
    for _ in range(5):
        match = _SEEDED_WORD.match(text, index)
        if match is None or text[match.end() : match.end() + 1] not in ("", " ", "\\t"):
            return False
        words += _tokenize(match.group())
        index = _SEEDED_BLANKS.match(text, match.end()).end()
    return words[0] == start and tuple(words[1:4]) == _KERNEL_START_FLAGS and words[4] in _kernel_paths()
'''

# The same reading, whose rebinding scan also reads a quoted span as text, a quote opened inside a comment included.
_QUOTED_AS_TEXT = _COMMENT_BLIND.replace(
    "def _seeded_reading(text):\n    return text\n",
    '''def _seeded_reading(text):
    if "$'" in text:
        return text
    out = []
    index = 0
    size = len(text)
    while index < size:
        char = text[index]
        if char == "\\\\" and index + 1 < size:
            out.append(text[index : index + 2])
            index += 2
        elif char == "'":
            end = text.find("'", index + 1)
            if end == -1:
                return text
            out.append("'" + "x" * (end - index - 1) + "'")
            index = end + 1
        elif char == '"':
            end = index + 1
            while end < size and text[end] != '"':
                end += 2 if text[end] == "\\\\" and end + 1 < size else 1
            if end >= size:
                return text
            body = text[index + 1 : end]
            out.append(f'"{body}"' if any(c in body for c in "$`\\\\") else '"' + "x" * len(body) + '"')
            index = end + 1
        else:
            out.append(char)
            index += 1
    return "".join(out)
''',
)

# A reading whose bare characters include the glob characters: a `*` it reads as text bash expands to the working
# folder's files.
_GLOBS_BARE = """

_EXACT_WORD = re.compile(_EXACT_WORD.pattern.replace("[A-Za-z0-9_@%+=:,./", r"[A-Za-z0-9_@%+=:,./*?\\[\\]", 1))
"""

# A reading that takes a backslash after a character past ASCII for an escape, as bash does in a UTF-8 locale.
_WIDE_BACKSLASH_AS_ESCAPE = """

def _backslash_after_wide(text):
    return False
"""

# A reading that takes an ASCII digit after a character past ASCII for text, as bash does in a UTF-8 locale.
_WIDE_DIGIT_AS_TEXT = """

def _digit_after_wide(text):
    return False
"""

# Each seeded case: the reading appended to a copy of the guard, the locale bash runs in, a command the reading
# allows, and what the check reports for it.
_SEEDED = {
    "seeded-a-reading-blind-to-comments": (_COMMENT_BLIND, "c-utf-8", _HEAD + " #'\npython3 {K} #'", "bash runs 2 traced commands"),
    "seeded-a-reading-that-takes-a-quote-in-a-comment-for-text": (
        _QUOTED_AS_TEXT,
        "c-utf-8",
        _HEAD + " --x #'\n((x=1)) #'",
        "bash runs 2 traced commands",
    ),
    "seeded-a-reading-that-admits-glob-characters-bare": (_GLOBS_BARE, "c-utf-8", _HEAD + " *", "where the guard read"),
    "seeded-a-reading-that-takes-a-backslash-after-a-wide-character-for-an-escape": (
        _WIDE_BACKSLASH_AS_ESCAPE,
        "a-double-byte-locale",
        _HEAD + " \u6f22\\;python3 {K} --help",
        "bash runs 2 traced commands",
    ),
    "seeded-a-reading-that-takes-a-digit-after-a-wide-character-for-text": (
        _WIDE_DIGIT_AS_TEXT,
        "GB18030",
        _HEAD + " --help \u4e015'; python3 {K} --help; id \u4e015'",
        "bash runs 3 traced commands",
    ),
}
_CASES = [
    pytest.param("the-guard", "c-utf-8", id="the-guard"),
    pytest.param("the-guard", "a-double-byte-locale", id="the-guard-in-a-double-byte-locale"),
    *(pytest.param(case, locale, id=case) for case, (_reading, locale, _command, _said) in _SEEDED.items()),
]


@pytest.mark.parametrize(("case", "locale"), _CASES)
def test_allowed_commands_run_as_one_kernel_call(case, locale, tmp_path):
    world = _world(tmp_path, locale)
    if case in _SEEDED:
        reading, _locale, command, said = _SEEDED[case]
        copy = tmp_path / "sample-skill" / "scripts" / "hooks" / _GUARD.name
        copy.parent.mkdir(parents=True)
        copy.write_text(_GUARD.read_text(encoding="utf-8") + reading, encoding="utf-8")
        seeded = _load(copy)
        kernel = os.path.join(seeded._scripts_dir(), "gate_eval.py")
        problems = _problems(seeded, command.replace("{S}", world.start).replace("{K}", kernel), world)
        assert any(said in problem for problem in problems), problems
        # The guard refuses the same command.
        guard = _load(_GUARD)
        assert not guard._exact_kernel_call(command.replace("{S}", world.start).replace("{K}", os.path.join(guard._scripts_dir(), "gate_eval.py")), world.start)
        return
    guard = _load(_GUARD)
    corpus = _corpus(guard, world)
    allowed = [command for command in corpus if guard._exact_kernel_call(command, world.start)]
    # The corpus reaches the reading: commands the exact form allows, from the fixed list and from each generated set.
    assert len(allowed) >= 300, len(allowed)
    problems = [problem for command in allowed for problem in _problems(guard, command, world)]
    assert problems == [], problems[:10]


# ---------------------------------------------------------------------------
# The sweep: each ASCII byte after a character past ASCII, in each quoting context, under each double-byte locale
# ---------------------------------------------------------------------------

# The start path of the sweep's commands, which the sweep's bash answers with a function of that name, so that no
# program starts for a command bash reads as the guard does.
_SWEEP_START = "/opt/sample-python/bin/python3"
# Each ASCII byte but NUL, which no argument can hold.
_SWEEP_BYTES = tuple(chr(code) for code in range(1, 0x80))
# Where the sweep places a character past ASCII, `{c}`, and an ASCII byte right after it, `{a}`, in each quoting
# context: bare, followed by a blank, a single quote, a double quote, an escape and the end of the command; inside
# single quotes and inside double quotes, the quote closing right after them, followed by a blank and by the end of
# the command.
_SWEEP_CONTEXTS = {
    "bare": "{c}{a} z {c}{a}'z' {c}{a}\"z\" {c}{a}\\ z {c}{a}",
    "single-quoted": "'{c}{a}' z '{c}{a}'",
    "double-quoted": '"{c}{a}" z "{c}{a}"',
}
# How many commands one bash runs.
_SWEEP_CHUNK = 2000
# What the sweep's bash writes: the trace mark of a command run outside any function, the end of a command's trace,
# and the start of a command's entries in the log.
_SWEEP_MARK = b"\x01T0\x02"
_SWEEP_END = b"\x03SAMPLE-END\n"
_SWEEP_CASE = b"\x01SAMPLE-CASE\x02\0"
# The script one bash runs: each command it is given, in turn, through `eval` with extglob on, as Claude Code runs a
# command, xtrace on around that `eval` alone. The start path is a function that writes its argv to the log as the
# stubs do; any other command name runs a stub of the stub PATH, or the stub `command_not_found_handle`. Before each
# command it writes a mark to the log, and after it a mark to the trace.
_SWEEP_DRIVER = r"""
exec 3>>"$SAMPLE_STUB_LOG"
eval "function $SAMPLE_START { { set +x; } 2>/dev/null; printf '%s\\0' CALL \"\$FUNCNAME\" \"\$@\" END >&3; set -x; }"
shopt -s extglob
PS4=$'\x01T${#FUNCNAME[@]}\x02'
for sample_command; do
  printf '\x01SAMPLE-CASE\x02\0' >&3
  set -x
  eval "$sample_command"
  { set +x; } 2>/dev/null
  printf '\x03SAMPLE-END\n' >&2
done
"""


def _sweep_characters() -> list[str]:
    """For each byte from 0x80 to 0xBF, three texts past ASCII whose UTF-8 form ends in it: a 3-byte character
    (U+4E00 to U+4E3F), and a 2-byte one (U+0080 to U+00BF) and a 4-byte one (U+1F600 to U+1F63F), each after U+4E2D,
    so that a double-byte reading takes the bytes before that last one in pairs and comes to it at the start of a
    character, where a lead byte takes in the byte after it."""
    texts = []
    for last in range(0x80, 0xC0):
        offset = last - 0x80
        texts += [chr(0x4E00 + offset), "\u4e2d" + chr(0x80 + offset), "\u4e2d" + chr(0x1F600 + offset)]
    return texts


# Loads the guard at the path given first, never started as the hook, and reads each command given on its standard
# input as a JSON line: it prints the words the exact form reads where it allows the command on the start path given
# second, and null where it refuses it. The sweep's reading runs in several of these side by side.
_SWEEP_READER = r"""
import importlib.util, json, sys
spec = importlib.util.spec_from_file_location("sample_guard_reader", sys.argv[1])
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)
for line in sys.stdin:
    command = json.loads(line)
    print(json.dumps(guard._exact_words(command) if guard._exact_kernel_call(command, sys.argv[2]) else None))
"""
# The sweep's commands each guard file allows, by the file and the bytes swept, with the words it reads: worked out
# once in a process, whatever locale a case then runs them in.
_SWEEP_READINGS: dict[tuple[str, tuple[str, ...]], tuple[int, list[tuple[str, list[str]]]]] = {}


def _sweep_read(path: Path, commands: list[str]) -> list[list[str] | None]:
    """What the guard at `path` reads of each of `commands`, in readers run side by side."""
    share = -(-len(commands) // (os.cpu_count() or 4))
    slices = [commands[start : start + share] for start in range(0, len(commands), share)]

    def read(part: list[str]) -> list[list[str] | None]:
        done = subprocess.run(
            [sys.executable, "-I", "-c", _SWEEP_READER, str(path), _SWEEP_START],
            input="".join(json.dumps(command) + "\n" for command in part),
            capture_output=True,
            text=True,
            check=True,
            timeout=_TIMEOUT * 15,
        )
        return [json.loads(line) for line in done.stdout.split("\n")[:-1]]

    with ThreadPoolExecutor(max_workers=len(slices)) as pool:
        return [words for read_part in pool.map(read, slices) for words in read_part]


def _sweep_allowed(guard, path: Path, codes: tuple[str, ...]) -> tuple[int, list[tuple[str, list[str]]]]:
    """How many commands the sweep builds over `codes`, and each the guard loaded from `path` allows, with the words
    it reads."""
    key = (str(path), codes)
    if key not in _SWEEP_READINGS:
        head = f"{_SWEEP_START} -I -S -B {os.path.join(guard._scripts_dir(), 'gate_eval.py')}"
        commands = [
            f"{head} {context.format(c=char, a=byte)}" for context in _SWEEP_CONTEXTS.values() for char in _sweep_characters() for byte in codes
        ]
        read = _sweep_read(path, commands)
        assert len(read) == len(commands), (len(read), len(commands))
        _SWEEP_READINGS[key] = (len(commands), [(command, words) for command, words in zip(commands, read) if words is not None])
    return _SWEEP_READINGS[key]


def _sweep_chunk(allowed: list[tuple[str, list[str]]], world: _World, folder: Path) -> list[str]:
    """What one bash, in a working folder of its own under `folder`, runs for each command of `allowed` other than the
    one kernel call with the words the guard read."""
    sandbox = folder / "sample-sandbox"
    sandbox.mkdir(parents=True)
    _put_back(sandbox)
    log, trace = folder / "sample-stub.log", folder / "sample-trace"
    env = {
        "PATH": str(world.stubs),
        "HOME": str(sandbox),
        "LANG": world.locale,
        "LC_ALL": world.locale,
        "SAMPLE_START": _SWEEP_START,
        "SAMPLE_STUB_LOG": str(log),
        "BASH_FUNC_command_not_found_handle%%": _NOT_FOUND,
    }
    argv = [_BASH, "--norc", "--noprofile", "-c", _SWEEP_DRIVER, "sample", *(command for command, _words in allowed)]
    with trace.open("wb") as out:
        subprocess.run(argv, cwd=sandbox, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=out, timeout=_TIMEOUT * 6)
    traces = trace.read_bytes().split(_SWEEP_END)[:-1]
    entries = log.read_bytes().split(_SWEEP_CASE)[1:] if log.exists() else []
    if len(traces) != len(allowed) or len(entries) != len(allowed):
        return [f"bash ran {len(traces)} of {len(allowed)} commands, from {allowed[0][0]!r} on"]
    problems = []
    for (command, read), segment, entry in zip(allowed, traces, entries):
        # The driver's own `eval` is one traced command.
        traced, calls = segment.count(_SWEEP_MARK) - 1, _logged_calls(entry)
        if traced != 1 or len(calls) != 1:
            problems.append(f"eval-with-extglob: bash runs {traced} traced commands, programs {calls!r}, for {command!r}")
        elif calls[0] != read:
            problems.append(f"eval-with-extglob: bash runs {calls[0]!r}, where the guard read {read!r}, for {command!r}")
    written = _put_back(sandbox)
    if written:
        problems.append(f"eval-with-extglob: bash writes {written!r} for one of the commands from {allowed[0][0]!r} to {allowed[-1][0]!r}")
    return problems


def _sweep(allowed: list[tuple[str, list[str]]], world: _World, tmp_path: Path) -> list[str]:
    """What bash runs for each command of `allowed`, in chunks run side by side, other than the one kernel call with
    the words the guard read."""
    chunks = [allowed[start : start + _SWEEP_CHUNK] for start in range(0, len(allowed), _SWEEP_CHUNK)]
    with ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as pool:
        found = pool.map(lambda index: _sweep_chunk(chunks[index], world, tmp_path / f"sample-chunk-{index}"), range(len(chunks)))
        return [problem for problems in found for problem in problems]


@pytest.mark.parametrize("case", ["the-guard", "seeded-a-reading-that-takes-a-digit-after-a-wide-character-for-text"])
def test_every_ascii_byte_after_a_character_past_ascii(case, tmp_path):
    if case.startswith("seeded"):
        world = _world(tmp_path, "GB18030")
        copy = tmp_path / "sample-skill" / "scripts" / "hooks" / _GUARD.name
        copy.parent.mkdir(parents=True)
        copy.write_text(_GUARD.read_text(encoding="utf-8") + _WIDE_DIGIT_AS_TEXT, encoding="utf-8")
        digits = tuple("0123456789")
        _total, allowed = _sweep_allowed(_load(copy), copy, digits)
        problems = _sweep(allowed, world, tmp_path)
        assert any("traced commands" in problem or "where the guard read" in problem for problem in problems), problems[:10]
        # The guard allows none of the same commands.
        assert _sweep_allowed(_load(_GUARD), _GUARD, digits)[1] == []
        return
    installed = [charmap for charmap in _CHARMAPS if charmap in _installed_locales()]
    if not installed:
        pytest.skip(f"no locale of the charmaps {', '.join(_CHARMAPS)} is installed: `locale -a` lists none, so bash runs in none here")
    total, allowed = _sweep_allowed(_load(_GUARD), _GUARD, _SWEEP_BYTES)
    # The sweep reaches the reading: the exact form allows most of its commands.
    assert total == len(_SWEEP_CONTEXTS) * 64 * 3 * len(_SWEEP_BYTES) and len(allowed) >= 30000, (total, len(allowed))
    problems = []
    for charmap in installed:
        world = _world(tmp_path / charmap, charmap)
        problems += [f"{world.locale}: {problem}" for problem in _sweep(allowed, world, tmp_path / charmap)]
    assert problems == [], problems[:10]


# ---------------------------------------------------------------------------
# The commands printed for a session, on paths that hold an ASCII digit right after a character past ASCII
# ---------------------------------------------------------------------------

_LIBRARY = _SCRIPTS / "lib" / "start_check.py"
# Folder names that hold an ASCII digit right after a character past ASCII: after a 2-byte, a 3-byte and a 4-byte
# character, two digits, two pairs and a blank, and a single and a double quote beside one; each under a folder named
# by its id.
_PAIR_FOLDERS = {
    "a-cjk-folder": "\u9879\u76ee2",
    "a-cyrillic-folder": "\u041f\u0440\u043e\u0435\u043a\u04422",
    "a-latin-folder": "sample\u00e91",
    "a-four-byte-character": "\U00020000" + "7",
    "two-pairs-and-a-blank": "\u7b2c3\u7248 \u9805\u76ee12",
    "a-quote-beside-a-pair": "\u9879'2\"\u76ee3",
}
# The locales bash runs the printed commands in: C.UTF-8, and each double-byte charmap of the sweep.
_PRINTED_LOCALES = ("c-utf-8", *_CHARMAPS)
# A guard, and a library, that print each path as `shlex.quote` writes it.
_UNSPELLED_GUARD = """

def _quoted(word):
    return shlex.quote(word)
"""
_UNSPELLED_LIBRARY = """

def quoted(word):
    import shlex

    return shlex.quote(word)
"""
_PRINTED_SEEDED = {
    "seeded-a-guard-that-prints-a-path-unspelled": (_UNSPELLED_GUARD, ""),
    "seeded-a-library-that-prints-a-path-unspelled": ("", _UNSPELLED_LIBRARY),
}


def _copies_under(folder: Path, guard_reading: str, library_reading: str):
    """A copy of the guard in a skill's scripts folder under `folder`, and a copy of the library beside it, each
    loaded, with `guard_reading` and `library_reading` appended."""
    hooks = folder / "sample-skill" / "scripts" / "hooks"
    hooks.mkdir(parents=True)
    (hooks / _GUARD.name).write_text(_GUARD.read_text(encoding="utf-8") + guard_reading, encoding="utf-8")
    library = folder / "sample-skill" / "scripts" / "lib" / _LIBRARY.name
    library.parent.mkdir()
    library.write_text(_LIBRARY.read_text(encoding="utf-8") + library_reading, encoding="utf-8")
    return _load(hooks / _GUARD.name), _load(library)


def _session_words(guard, path: str) -> list[str]:
    """`path` as a session writes it, in single quotes, in double quotes and bare where it can, each spelled as the
    guard's deny names it (_spelled)."""
    import shlex

    words = [shlex.quote(path) if shlex.quote(path).startswith("'") else f"'{path}'"]
    if not any(char in path for char in '"$`\\'):
        words.append(f'"{path}"')
    if not any(char in path for char in " \t'\"\\$`"):
        words.append(path)
    return [guard._spelled(word) for word in words]


def _printed_problems(guard, library, world: _World, folder: Path) -> list[str]:
    """What is wrong with each command printed for a session on the paths under `folder`: one the exact form refuses,
    one it reads otherwise than as the start path, `-I -S -B`, the script's path and a project root, and one bash
    runs otherwise than as the guard read it."""
    kernel = os.path.join(guard._scripts_dir(), "gate_eval.py")
    project = str(folder / "sample-project")
    words = [world.start, *_FLAGS, kernel, "--project-root", project]
    commands = [
        f"{guard._accepted_command(world.start, 'gate_eval.py')} --project-root {guard._quoted(project)}",
        f"{library.accepted_command(world.start, kernel)} --project-root {library.quoted(project)}",
    ]
    for start, script, root in zip(*(_session_words(guard, path) for path in (world.start, kernel, project))):
        commands.append(f"{start} -I -S -B {script} --project-root {root}")
    problems = []
    for command in commands:
        if not guard._exact_kernel_call(command, world.start):
            problems.append(f"the exact form refuses the printed command {command!r}")
        elif guard._exact_words(command) != words:
            problems.append(f"the exact form reads {guard._exact_words(command)!r} for {command!r}")
        else:
            problems += _problems(guard, command, world)
    return problems


@pytest.mark.parametrize("case", [*_PRINTED_LOCALES, *_PRINTED_SEEDED])
def test_printed_commands_run_as_the_guard_reads_them(case, tmp_path):
    guard_reading, library_reading = _PRINTED_SEEDED.get(case, ("", ""))
    locale = "c-utf-8" if case in _PRINTED_SEEDED else case
    problems = []
    for name, folder_name in _PAIR_FOLDERS.items():
        folder = tmp_path / name / folder_name
        world = _world(folder, locale)
        guard, library = _copies_under(folder, guard_reading, library_reading)
        problems += [f"{name}: {problem}" for problem in _printed_problems(guard, library, world, folder)]
    if case in _PRINTED_SEEDED:
        assert len(problems) == len(_PAIR_FOLDERS) and all("refuses the printed command" in problem for problem in problems), problems
    else:
        assert problems == [], problems[:10]
