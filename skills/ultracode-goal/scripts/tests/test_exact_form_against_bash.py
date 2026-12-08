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
  as its argv, and writes no file. The corpus holds: commands that hide a
  second statement, a rebinding or an expansion from a reading that is not
  bash's (a quote or a line continuation inside a `#` comment, an ANSI-C
  quote, one split by a line continuation, double-quoted text inside a
  `${...}` offset or subscript, a here-string that feeds a word to
  `rearm.py`, a character `str.strip` takes for a blank at either end or
  inside the first five words); the forms the exact form admits (quoted and
  escaped paths, quoted arguments holding operators and keywords, line
  continuations outside single quotes, characters past ASCII, empty
  arguments); every shell metacharacter, expansion and operator as an
  argument; and two sets generated from fixed seeds, one of commands
  spelled in random pieces with random tails of special characters, one of
  commands built from words the exact form admits. The case also asserts the
  corpus holds commands the exact form allows, so the check is not empty.
  Its cases whose ids start with `seeded` read two earlier readings of the
  exact form, one that read no `#` comment as bash does, and one that also
  read a quote opened inside a comment as opening quoted text; the check
  reports a command each allows that bash runs as two simple commands.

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


class _World(NamedTuple):
    start: str
    stubs: Path
    sandbox: Path
    log: Path


def _world(tmp_path: Path) -> _World:
    """A stub start path, a folder of stub commands and an empty working folder, each under `tmp_path`."""
    start = tmp_path / "sample-python" / "bin" / "python3"
    stubs = tmp_path / "sample-stubs"
    for path in (start, *(stubs / name for name in _STUB_NAMES)):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_STUB.format(bash=_BASH), encoding="utf-8")
        path.chmod(0o755)
    sandbox = tmp_path / "sample-sandbox"
    sandbox.mkdir()
    return _World(str(start), stubs, sandbox, tmp_path / "sample-stub.log")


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
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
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
    files = sorted(os.listdir(world.sandbox))
    for name in files:
        path = world.sandbox / name
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
        else:
            path.unlink()
    return _Run(traces, _calls(world.log), files)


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
    "\u00a0;id",
    "a\ud800b",
    "\u3000id",
    "a\u0085b",
    "a\x0bb",
    "a\x0cb",
    "a\x1cb",
    "na\u00efve \u00e9 \u00fc \u6f22\u5b57",
    # Escapes the exact form reads as one character.
    "a\\ b",
    "\\;",
    "\\'",
    '\\"',
    "\\\\",
]

# Characters before and after the whole exact form.
_PREFIXES = ["", " ", "\t", "\u00a0", "\u2028", "\x0b", "\x0c", "\x1c", "\x1f", "\x85", "\u3000", "\ufeff", "\n"]
_SUFFIXES = ["", " ", "\n", "\u00a0", "\u2028", "\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\x1f", "\x85", "\u3000", "\u2000", "\u200a"]
# Characters inside the first five words.
_INSIDE = [" ", "\u00a0", "\x0b", "\x0c", "\x1c", "\x85", "\u3000", "\uff1b", "\u0301", "\ud800"]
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
    *("$'", '$"', "((", "${", "$[", "\u00a0", "\u2028", "\uff1b", "\u0301", "\x0b", "\x1c", "\\\n"),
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

# Each seeded case: the reading appended to a copy of the guard, and a command it allows that bash runs as two.
_SEEDED = {
    "seeded-a-reading-blind-to-comments": (_COMMENT_BLIND, _HEAD + " #'\npython3 {K} #'"),
    "seeded-a-reading-that-takes-a-quote-in-a-comment-for-text": (_QUOTED_AS_TEXT, _HEAD + " --x #'\n((x=1)) #'"),
}


@pytest.mark.parametrize("case", ["the-guard", *_SEEDED])
def test_allowed_commands_run_as_one_kernel_call(case, tmp_path):
    world = _world(tmp_path)
    if case in _SEEDED:
        reading, command = _SEEDED[case]
        copy = tmp_path / "sample-skill" / "scripts" / "hooks" / _GUARD.name
        copy.parent.mkdir(parents=True)
        copy.write_text(_GUARD.read_text(encoding="utf-8") + reading, encoding="utf-8")
        seeded = _load(copy)
        kernel = os.path.join(seeded._scripts_dir(), "gate_eval.py")
        problems = _problems(seeded, command.replace("{S}", world.start).replace("{K}", kernel), world)
        assert any("bash runs 2 traced commands" in problem for problem in problems), problems
        return
    guard = _load(_GUARD)
    corpus = _corpus(guard, world)
    allowed = [command for command in corpus if guard._exact_kernel_call(command, world.start)]
    # The corpus reaches the reading: commands the exact form allows, from the fixed list and from each generated set.
    assert len(allowed) >= 300, len(allowed)
    problems = [problem for command in allowed for problem in _problems(guard, command, world)]
    assert problems == [], problems[:10]
