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
  line continuation, which the exact form refuses; every shell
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
  reads as the end of the command. The check reports each.

Linux with bash only: skipped elsewhere. The guard is loaded in this process
for its reading, never started as the hook; a seeded copy is written to a
temporary folder. Every name and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import importlib.util
import os
import random
import shutil
import subprocess
import sys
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


class _World(NamedTuple):
    start: str
    stubs: Path
    sandbox: Path
    log: Path
    locale: str


def _double_byte_locale() -> str | None:
    """The first locale `locale -a` lists whose charmap is GB18030 or Big5 (Big5-HKSCS after them); None where there
    is none."""
    try:
        listed = subprocess.run(["locale", "-a"], capture_output=True, text=True, timeout=_TIMEOUT).stdout.split()
    except (OSError, subprocess.SubprocessError):
        return None
    found = {}
    for name in listed:
        charmap = subprocess.run(
            ["locale", "charmap"], env={"LC_ALL": name, "PATH": os.environ.get("PATH", "")}, capture_output=True, text=True, timeout=_TIMEOUT
        ).stdout.strip().upper()
        if charmap in _DOUBLE_BYTE_CHARMAPS and charmap not in found:
            found[charmap] = name
    return next((found[charmap] for charmap in _DOUBLE_BYTE_CHARMAPS if charmap in found), None)


def _world(tmp_path: Path, locale: str = "c-utf-8") -> _World:
    """A stub start path, a folder of stub commands and a working folder holding the files the corpus's globs match,
    each under `tmp_path`, and the locale bash runs in; the case is skipped, saying so, where the double-byte locale
    it asks for is not installed."""
    name = "C.UTF-8"
    if locale == "a-double-byte-locale":
        name = _double_byte_locale()
        if name is None:
            pytest.skip("no GB18030 or Big5 locale is installed: `locale -a` lists none, so bash runs in none here")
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
