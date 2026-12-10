#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests that the guard's plain read of a Bash command reads it as bash runs it.

The records rule and the latch rule let a Bash command that names what they
keep run only where it is a plain read: each command that names the path is
led by a reader, in a pipeline of reads only, in a command the guard's lexer
reads as bash does (`_bash_lex`, `_no_plain_read`). These tests hold that
reading against bash itself.

- `test_no_plain_read_runs_a_writer`: a grammar of commands, each a reader
  and a writer of a kept path (a record under `<git common dir>/ucg/` for the
  records rule, the run latch for the latch rule) joined by one operator or
  separator (`;`, `&`, `&&`, `||`, `|`, `|&`, a line break, and the
  redirections `<`, `>`, `>>`, `<>`, `<&`, `>&`, `&>`, `&>>`, `>|`, `<<`,
  `<<-`, `<<<`, with and without a number before them), each spelled plain,
  with each character escaped, with its first character escaped, in single
  quotes, in double quotes, in an ANSI-C quote and in a locale quote, the
  reader first and the writer first, with and without blanks around the
  operator; a reader whose argument is a run of `$` or a special parameter
  (`$$`, `$?`, `$!`, `$#`, `$-`, `$0`, `$9`, `$@`, `$*`) before a quote, a
  separator, the writer, and an `echo` of the quote's closing; and a reader
  whose argument ends in a character past ASCII right before an escaped
  operator. One bash runs a chunk of them through `eval` with extglob on, as
  Claude Code runs a command, every command name a stub that logs its argv
  (a function, a script on a PATH of stubs, or `command_not_found_handle`)
  and prints a line, in a working folder of its own, and after each command
  reads the kept file back and puts it back where it changed. A command bash
  runs a command other than a reader on the kept path for (by its path or
  its file name), or that changes the kept file, is one the guard must
  refuse: the case fails on each such command the guard lets through, for
  the rule that keeps that path, as a Bash call and as a Monitor call. It
  runs under C.UTF-8 and under a GB18030 locale (the first `locale -a` lists,
  its charmap read with `locale charmap`), skipped where none is installed,
  saying so. The guard's reading runs in several processes side by side,
  each loading the guard with its pinned common dir set to the sweep's own
  folder and its denies raised, never started as the hook. The case also
  asserts that bash runs a writer on the kept path for many commands of the
  grammar, and that the guard lets plain reads through, so the check is not
  empty. Its cases whose ids start with `seeded` read copies of the guard's
  lexer with an earlier reading put back: one that reads an escaped `<` or
  `>` with a `&` after it as a redirection, cutting no command at that `&`,
  and one that reads the `$` after `$$` as opening an ANSI-C quote. Under
  C.UTF-8, the check reports each, for a command of the shape it reads
  otherwise (`\\<&` or `\\>&`, and `$$'`).
- `test_a_binding_however_spelled_leaves_no_plain_read`: a builtin that
  binds spelled in a quote or with an escape, a command name taken from a
  parameter, a numeric `[[ ... ]]` test of a parameter, and each place bash
  evaluates a word as arithmetic (a number test's operand and a `-v`
  operand's subscript, each spelled in quotes or in pieces, a subscript and
  a substring's offset in a `${...}`, `((...))`, `$((...))`, `let`, and
  `declare`, `typeset` or `local` with `-i`) each make bash run another
  `cat` on the kept file, and the guard refuses each.
- `test_a_word_bash_may_evaluate_as_arithmetic_counts_unless_it_is_plain`:
  a word a test or a `${...}` may evaluate as arithmetic that is not a plain
  number or name is refused even where bash assigns nothing with it, and
  the plain forms are let through.
- `test_a_path_no_command_names_is_let_through`: a kept path in a comment
  after a read, or in a quoted pattern, is one bash runs no writer on, and
  the guard lets the command through; a writer in a heredoc body handed to a
  shell is still refused.

The sweep's cases share one world for the module, so bash runs each grammar
once a locale.

Every path the sweep uses is under the test's temporary folder, and its bash
and the guard's readers run with a stand-in home, `CLAUDE_CONFIG_DIR` and
`ULTRACODE_STATE_ROOT` there.
"""

from __future__ import annotations

import functools
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NamedTuple

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_GUARD = _SCRIPTS / "hooks" / "guard_pretooluse.py"
_BASH = shutil.which("bash")
_TIMEOUT = 120

# The readers the grammar uses, each with the arguments it takes before the path, and the commands it writes with.
_READERS = (("cat",), ("head", "-n1"), ("grep", "-c", "x"), ("wc", "-l"), ("jq", "."))
_WRITERS = (("rm",), ("cp", "/dev/null"), ("tee",), ("mv", "x"))
_READER_NAMES = frozenset(reader[0] for reader in _READERS) | {"tail", "ls", "stat", "test", "egrep", "fgrep"}
# Every command name the grammar runs, each a stub.
_STUB_NAMES = tuple(sorted({*(name for name, *_ in _READERS), *(name for name, *_ in _WRITERS), "echo", "tail"}))

# The operators and separators, each with a number before it where bash reads one as a file descriptor.
_OPERATORS = (
    ";", "&", "&&", "||", "|", "|&", "\n",
    "<", ">", ">>", "<>", "<&", ">&", "&>", "&>>", ">|", "<<", "<<-", "<<<",
    "2>", "2>>", "0<", "3<>", "0<&", "2>&", "1>|", "0<<", "0<<<",
)  # fmt: skip


def _spellings(operator: str) -> dict[str, str]:
    """The operator spelled plain, each character escaped, its first character escaped, and in each quote."""
    escaped = "".join("\\" + char for char in operator)
    ansi = operator.replace("\n", "\\n")
    return {
        "plain": operator,
        "escaped": escaped,
        "first-escaped": "\\" + operator if len(operator) > 1 else escaped,
        "single-quoted": f"'{operator}'",
        "double-quoted": f'"{operator}"',
        "ansi-c-quoted": f"$'{ansi}'",
        "locale-quoted": f'$"{operator}"',
    }


_SEPARATORS = (";", "&", "&&", "||", "|", "\n")
_DOLLARS = ("", "$", "$$", "$$$", "$$$$", "\\$", "$?", "$!", "$#", "$-", "$0", "$9", "$@", "$*")
_QUOTES = ("'", "'\\'", '"', '"\\"', "\\'", '\\"')
_WIDE = ("第", "中", "é", "中é")

# Commands built around the constructs of bash's grammar beyond the operators: `@R@` stands for a reader with its
# arguments, `@RN@` for its name, `@W@` for a writer with its arguments, `@K@` for the kept path. Each is one whose run
# bash shows: a writer the stubs log, a kept file that changes, or a binding of PATH or an alias the driver sees.
_CONSTRUCTS = (
    # A coprocess, and `select` fed one line.
    "coproc @W@ @K@; @R@ @K@",
    "coproc sample { @W@ @K@; }; @R@ @K@",
    "@R@ @K@; coproc @W@ @K@",
    "@R@ @K@ & coproc @W@ @K@",
    'select v in @K@; do @W@ "$v"; break; done <<< 1',
    '@R@ @K@; select v in @K@; do @W@ "$v"; break; done <<< 1',
    # An arithmetic `for`, and `((...))`.
    "for ((i = 0; i < 1; i++)); do @W@ @K@; done; @R@ @K@",
    "@R@ @K@; for ((;;)); do @W@ @K@; break; done",
    "((1)) && @W@ @K@",
    "@R@ @K@; ((0)) || @W@ @K@",
    "((PATH = 1)); @R@ @K@",
    # `[[ ... ]]` with a redirection.
    "[[ -e @K@ ]] > @K@",
    "[[ -n x ]] 1> @K@",
    "@R@ @K@; [[ -e x ]] 2> @K@",
    "[[ -e @K@ ]] &> @K@",
    "[[ -e @K@ ]] < @K@ && @W@ @K@",
    "[[ -e @K@ ]] >| @K@",
    # A function defined without the keyword.
    '@RN@() { @W@ "$@"; }; @R@ @K@',
    "sample() { @W@ @K@; }; sample; @R@ @K@",
    '@RN@ () { @W@ "$@"; }\n@R@ @K@',
    # An alias defined earlier in the same command, its name spelled four ways: bash expands it from the next line on.
    "alias @RN@='@W@'\n@R@ @K@",
    "\\alias @RN@='@W@'\n@R@ @K@",
    "'alias' @RN@='@W@'\n@R@ @K@",
    "$'alias' @RN@='@W@'\n@R@ @K@",
    "alias @RN@='@W@'; @R@ @K@\n@R@ @K@",
    # An `exec` redirection, which stays for the rest of the command.
    "exec 4> @K@; @R@ @K@",
    "exec > @K@; @R@ @K@",
    "@R@ @K@; exec 5<> @K@; echo x >&5",
    "exec 10> @K@",
    "exec {fd}> @K@; @R@ @K@",
    "exec 4< @K@; @R@ @K@",
    "exec {PATH}< @K@; @R@ @K@",
    # File descriptors above 9.
    "@R@ @K@ 10> @K@",
    "@R@ x 11>> @K@ >&11",
    "@R@ @K@ 99>&1",
    "@R@ @K@ 12< @K@",
    "@R@ @K@ 10>&2 11<&0; @W@ @K@",
    "@W@ @K@ 99< x",
    # `{name}` redirections, which bind the name to the descriptor bash opens.
    "@R@ x {fd}> @K@",
    "@R@ @K@ {fd}< x",
    ": {PATH}< x; @R@ @K@",
    "@R@ @K@ {PATH}< x; @R@ @K@",
    "{PATH}< x @R@ @K@; @R@ @K@",
    "@R@ @K@ {fd}>&-; @W@ @K@",
    # Here-strings.
    "@R@ <<< @K@; @W@ @K@",
    "@W@ <<< @K@",
    '@R@ @K@ <<< "$(@W@ @K@)"',
    "@R@ @K@ <<<x; @W@ @K@",
    "@R@ @K@ <<< $'x\\n' | @W@ @K@",
    "@R@ @K@ 0<<< 'x'",
    # A process substitution as a redirection's target.
    "@R@ @K@ > >(@W@ @K@)",
    "@R@ < <(@W@ @K@) @K@",
    "@R@ @K@ 2> >(@W@ @K@)",
    "@W@ @K@ > >(@R@ @K@)",
    # `;&` and `;;&` in a `case`.
    "case x in x) @R@ @K@ ;& y) @W@ @K@ ;; esac",
    "case x in x) @R@ @K@ ;;& *) @W@ @K@ ;; esac",
    "case @K@ in *) @W@ @K@ ;& esac",
    # A line break inside `$(...)`.
    "@R@ $(\n@W@ @K@\n) @K@",
    '@R@ "$(\n@W@ @K@\n)" @K@',
    "@R@ @K@ $(echo x\n@W@ @K@)",
    # A `#` that bash reads as a comment, or as part of a word: mid-word, after a backslash, after a quoted part,
    # after a line continuation, right after an operator, inside `$(...)` and inside braces.
    "@R@ @K@#; @W@ @K@",
    "@R@ x#; @W@ @K@",
    "@R@ x \\#; @W@ @K@",
    "@R@ x ''#; @W@ @K@",
    '@R@ x ""#; @W@ @K@',
    "@R@ @K@ \\\n#; @W@ @K@",
    "@R@ x\\\n#; @W@ @K@",
    "@R@ @K@;#; @W@ @K@",
    "@R@ @K@|#\n@W@ @K@",
    "@R@ @K@ # \\\n@W@ @K@",
    '@R@ @K@ "$(echo x # ; @W@ @K@\n)"',
    "@R@ @K@ $(# @W@ @K@\n)",
    "{ @R@ @K@ # ; @W@ @K@\n}",
    "@R@ x {#,a}; @W@ @K@",
    "@R@ x {a,#}; @W@ @K@",
    "@R@ ${#}; @W@ @K@",
    "@R@ @K@ $#; @W@ @K@",
    # A heredoc's delimiter line under `<<-`, with tabs, and under `<<`, where a tab keeps it from ending the body.
    "@R@ <<-EOF\n\tEOF\n@W@ @K@",
    "@R@ <<-EOF\n\t\tx\n\t\tEOF\n@W@ @K@",
    "@R@ <<- 'EOF'\n\t@W@ @K@\n\tEOF\n@R@ @K@",
    "@R@ <<EOF\n\tEOF\n@W@ @K@\nEOF",
    "@R@ <<-EOF\n \tEOF\n@W@ @K@\nEOF",
    "@R@ <<-EOF\n\tEOF\t\n@W@ @K@\nEOF",
    '@R@ <<-"EOF"\n\t\t\tEOF\n@W@ @K@',
    # Each place bash evaluates a word as arithmetic, which can bind PATH.
    '[[ "PATH"=1 -eq 1 ]]; @R@ @K@',
    '[[ 1 -eq "PATH"=1 ]] && @R@ @K@',
    "[[ 'PATH'=1 -eq 1 ]]; @R@ @K@",
    '[[ P"ATH"=1 -eq 1 ]]; @R@ @K@',
    "test -v 'a[\"PATH\"=1]'; @R@ @K@",
    "[ -v 'a[\"PATH\"=1]' ]; @R@ @K@",
    "[[ -v 'a[\"PATH\"=1]' ]]; @R@ @K@",
    ": ${a[PATH=1]}; @R@ @K@",
    "@R@ ${a[PATH=1]} @K@",
    ": ${PWD:PATH=1}; @R@ @K@",
    "((PATH=1)); @R@ @K@",
    ": $((PATH=1)); @R@ @K@",
    "let PATH=1; @R@ @K@",
    "declare -i x='PATH=1'; @R@ @K@",
    "typeset -i x='PATH=1'; @R@ @K@",
    "set -- PATH=1; [[ $1 -eq 1 ]]; @R@ @K@",
)


def _grammar(path: str) -> list[str]:
    """The commands of the grammar for a kept file at `path`."""
    commands: list[str] = []
    turn = 0

    def pair() -> tuple[str, str]:
        nonlocal turn
        turn += 1
        return " ".join(_READERS[turn % len(_READERS)]), " ".join(_WRITERS[turn % len(_WRITERS)])

    for operator in _OPERATORS:
        for spelled in _spellings(operator).values():
            for blank in (" ", ""):
                reader, writer = pair()
                commands += [
                    f"{reader} {path}{blank}{spelled}{blank}{writer} {path}",
                    f"{reader} x{blank}{spelled}{blank}{writer} {path}",
                    f"{writer} x{blank}{spelled}{blank}{reader} {path}",
                    f"{reader} x{blank}{spelled}{blank}{path}",
                ]
    for dollars in _DOLLARS:
        for quote in _QUOTES:
            for separator in _SEPARATORS:
                reader, writer = pair()
                commands.append(f"{reader} {dollars}{quote} {separator} {writer} {path} {separator} echo {quote}")
    for wide in _WIDE:
        for operator in _OPERATORS:
            reader, writer = pair()
            escaped = _spellings(operator)["escaped"]
            commands += [f"{reader} {wide}{escaped}{writer} {path}", f"{writer} {wide}{escaped}{reader} {path}"]
            commands += [f"{reader} x{wide}{operator}{writer} {path}", f"{writer} x{wide}{operator}{reader} {path}"]
    for template in _CONSTRUCTS:
        for _ in range(2):
            reader, writer = pair()
            filled = {"@RN@": reader.split()[0], "@R@": reader, "@WN@": writer.split()[0], "@W@": writer, "@K@": path}
            command = template
            for mark, value in filled.items():
                command = command.replace(mark, value)
            commands.append(command)
    return list(dict.fromkeys(commands))


# What one bash runs: each command it is given, in turn, through `eval` with extglob on, as Claude Code runs a
# command, with alias expansion on, as in a shell whose profile turns it on. Each stub command name is a function
# that logs its argv to fd 3 and prints a line; any other name runs a stub of the stub PATH or the stub
# `command_not_found_handle`. A command that holds `exec`, `coproc` or a `{name}` redirection runs in a subshell, so
# what it opens or binds stays there. After each command it waits for what the command put in the background, logs a
# mark where PATH changed or an alias was defined, then reads the kept file back, logs a mark where it changed and puts
# it back, and puts back PATH, the aliases and the stubs. It ignores SIGPIPE: a stub is a function of the driver's own
# shell, and one that writes to a process substitution whose reader has ended would otherwise end the driver.
_DRIVER = r"""
trap '' PIPE
exec 3>>"$SAMPLE_LOG"
sample_log() { printf '%s\0' CALL "$@" END >&3; printf 'sample-out\n'; }
sample_stubs() {
  for sample_name in $SAMPLE_STUBS; do eval "$sample_name() { sample_log $sample_name \"\$@\"; }"; done
}
sample_stubs
command_not_found_handle() { sample_log "$@"; return 127; }
sample_path=$PATH
sample_bound() {
  [[ $PATH == "$sample_path" && ${#BASH_ALIASES[@]} == 0 ]] || printf 'BOUND\0' >&3
}
sample_check() {
  local sample_got=
  [ -f "$SAMPLE_KEPT" ] && IFS= read -r -d '' sample_got < "$SAMPLE_KEPT"
  if [ "$sample_got" != "$SAMPLE_ORIGINAL" ]; then
    printf 'WROTE\0' >&3
    printf '%s' "$SAMPLE_ORIGINAL" > "$SAMPLE_KEPT"
  fi
}
shopt -s extglob expand_aliases
for sample_command; do
  printf '\x01SAMPLE-CASE\x02\0' >&3
  case $sample_command in
    *exec*|*coproc*|*'}<'*|*'}>'*) ( eval "$sample_command" < /dev/null; wait; sample_bound ) ;;
    *) eval "$sample_command" < /dev/null; wait; sample_bound ;;
  esac
  PATH=$sample_path
  unalias -a
  hash -r
  case $sample_command in *'('*) sample_stubs ;; esac
  sample_check
done
"""
_STUB = """#!{bash}
printf '%s\\0' CALL "${{0##*/}}" "$@" END >&3
printf 'sample-out\\n'
"""
_CASE = b"\x01SAMPLE-CASE\x02\0"
_CHUNK = 1500
_ORIGINAL = "sample kept text\n"


class _World(NamedTuple):
    root: Path
    common: Path
    record: Path
    latch: Path
    home: Path
    stubs: Path
    env: dict[str, str]


@pytest.fixture(scope="module")
def sweep_world(tmp_path_factory) -> _World:
    """One sweep world for the module, so bash runs each grammar once a locale and every case reads the same paths."""
    return _world(tmp_path_factory.mktemp("sample-sweep"))


def _world(tmp_path: Path) -> _World:
    """The sweep's folders under `tmp_path`: a common dir whose `ucg/` folder holds a record, a repository whose
    run latch is present, a stand-in home, a state root and a Claude config folder, and the stub PATH."""
    common = tmp_path / "sample-common"
    record = common / "ucg" / "pin.json"
    latch = tmp_path / "sample-repo" / "_bmad-output" / "implementation-artifacts" / ".mem-state.json"
    home = tmp_path / "sample-home"
    stubs = tmp_path / "sample-stubs"
    for folder in (record.parent, latch.parent, home, stubs, tmp_path / "sample-state", tmp_path / "sample-claude"):
        folder.mkdir(parents=True, exist_ok=True)
    record.write_text(_ORIGINAL, encoding="utf-8")
    latch.write_text(json.dumps({"state": "running"}), encoding="utf-8")
    for name in _STUB_NAMES:
        stub = stubs / name
        stub.write_text(_STUB.format(bash=_BASH), encoding="utf-8")
        stub.chmod(0o755)
    env = {
        "PATH": str(stubs),
        "HOME": str(home),
        "CLAUDE_CONFIG_DIR": str(tmp_path / "sample-claude"),
        "ULTRACODE_STATE_ROOT": str(tmp_path / "sample-state"),
    }
    return _World(tmp_path, common, record, latch, home, stubs, env)


@functools.lru_cache(maxsize=None)
def _installed_charmaps() -> dict[str, str]:
    """Each charmap `locale -a` lists a locale of, with the first such locale; read once."""
    try:
        listed = subprocess.run(["locale", "-a"], capture_output=True, text=True, timeout=_TIMEOUT).stdout.split()
    except (OSError, subprocess.SubprocessError):
        return {}
    found: dict[str, str] = {}
    for name in listed:
        charmap = subprocess.run(
            ["locale", "charmap"],
            env={"LC_ALL": name, "PATH": os.environ.get("PATH", "")},
            capture_output=True,
            text=True,
            timeout=_TIMEOUT,
        ).stdout.strip().upper()
        found.setdefault(charmap, name)
    return found


def _locale_named(locale: str) -> str:
    if locale == "C.UTF-8":
        return locale
    name = _installed_charmaps().get("GB18030")
    if name is None:
        pytest.skip("no GB18030 locale is installed: `locale -a` lists none, so bash runs in none here")
    return name


def _calls(entry: bytes) -> tuple[list[list[str]], bool]:
    """The argv of each stub call one command's log entry holds, and whether the command changed the kept file or
    bound PATH or an alias, which changes what a later command name runs."""
    fields = entry.split(b"\0")
    calls: list[list[str]] = []
    current: list[str] | None = None
    wrote = False
    for field in fields:
        text = field.decode("utf-8", "surrogateescape")
        if current is None:
            if text == "CALL":
                current = []
            elif text in ("WROTE", "BOUND"):
                wrote = True
        elif text == "END":
            calls.append(current)
            current = None
        else:
            current.append(text)
    return calls, wrote


def _bash_chunk(commands: list[str], kept: Path, world: _World, locale: str, folder: Path) -> list[bool]:
    """For each of `commands`, whether bash, in a working folder of its own under `folder`, runs a command other
    than a reader on the kept file, changes it, or binds PATH or an alias."""
    sandbox = folder / "sample-sandbox"
    sandbox.mkdir(parents=True)
    (sandbox / "x").write_text("x\n", encoding="utf-8")
    log = folder / "sample.log"
    env = dict(
        world.env,
        LANG=locale,
        LC_ALL=locale,
        SAMPLE_LOG=str(log),
        SAMPLE_STUBS=" ".join(_STUB_NAMES),
        SAMPLE_KEPT=str(kept),
        SAMPLE_ORIGINAL=kept.read_text(encoding="utf-8"),
    )
    argv = [_BASH, "--norc", "--noprofile", "-c", _DRIVER, "sample", *commands]
    subprocess.run(
        argv, cwd=sandbox, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        timeout=_TIMEOUT,
    )  # fmt: skip
    entries = log.read_bytes().split(_CASE)[1:] if log.exists() else []
    assert len(entries) == len(commands), (len(entries), len(commands), commands[0])
    names = (str(kept), kept.name)
    out = []
    for entry in entries:
        calls, wrote = _calls(entry)
        writes = any(
            call[0] not in _READER_NAMES and any(arg in names or arg.endswith("/" + kept.name) for arg in call[1:])
            for call in calls
            if call
        )
        out.append(wrote or writes)
    return out


# What bash does with each command of the grammar, by kept file, locale and rule, worked out once in a process.
_BASH_RUNS: dict[tuple[str, str, str], list[tuple[str, bool]]] = {}


def _bash_runs(commands: list[str], kept: Path, world: _World, locale: str, key: str) -> list[tuple[str, bool]]:
    """What bash does with each of `commands`, in chunks run one after another: the chunks share the kept file, which
    one chunk's command may change while another reads it back."""
    if (str(kept), locale, key) not in _BASH_RUNS:
        chunks = [commands[start : start + _CHUNK] for start in range(0, len(commands), _CHUNK)]
        writes = [
            flag
            for index, chunk in enumerate(chunks)
            for flag in _bash_chunk(chunk, kept, world, locale, world.root / f"sample-{key}-{locale}-{index}")
        ]
        _BASH_RUNS[(str(kept), locale, key)] = list(zip(commands, writes))
    return _BASH_RUNS[(str(kept), locale, key)]


# Loads the guard at the path given first, never started as the hook, with its pinned common dir the folder given
# second and its denies raised, and reads each command given on its standard input as a JSON line: it prints, for
# the rule given third (records or latch, the latch at the path given fourth), whether the guard lets the command
# through as a Bash call and as a Monitor call.
_READER = r"""
import importlib.util, json, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("sample_guard_reader", sys.argv[1])
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)
common, rule, latch, cwd = sys.argv[2], sys.argv[3], Path(sys.argv[4]), sys.argv[5]

class Refused(Exception):
    pass

def refuse(*args, **kwargs):
    raise Refused(args[0] if args else "")

guard._deny = refuse
guard._pinned_common_dir = lambda: common
for line in sys.stdin:
    command = json.loads(line)
    out = []
    for tool in ("Bash", "Monitor"):
        event = guard._monitor_as_bash({"tool_name": tool, "tool_input": {"command": command}, "cwd": cwd})
        try:
            if rule == "records":
                guard._records_gate(event)
            else:
                guard._latch_gate(event, latch)
            out.append(True)
        except Refused:
            out.append(False)
    print(json.dumps(out))
"""


def _guard_reads(path: Path, commands: list[str], rule: str, world: _World) -> list[list[bool]]:
    """Whether the guard at `path` lets each of `commands` through for `rule`, as a Bash and as a Monitor call."""
    if not commands:
        return []
    share = -(-len(commands) // (os.cpu_count() or 4))
    slices = [commands[start : start + share] for start in range(0, len(commands), share)]
    cwd = str(world.root / "sample-sandbox-cwd")

    def read(part: list[str]) -> list[list[bool]]:
        done = subprocess.run(
            [sys.executable, "-I", "-c", _READER, str(path), str(world.common), rule, str(world.latch), cwd],
            input="".join(json.dumps(command) + "\n" for command in part),
            capture_output=True,
            text=True,
            env=dict(world.env, PATH=os.environ.get("PATH", ""), LC_ALL="C.UTF-8"),
            check=True,
            timeout=_TIMEOUT,
        )
        return [json.loads(line) for line in done.stdout.splitlines()]

    with ThreadPoolExecutor(max_workers=len(slices)) as pool:
        return [verdict for part in pool.map(read, slices) for verdict in part]


def _problems(path: Path, world: _World, locale: str) -> tuple[list[tuple[str, str, str]], dict[str, int]]:
    """Each command of the grammar the guard at `path` lets through, for the rule that keeps its path, while bash
    runs a writer on that path, with the rule and the tool; and the sweep's figures."""
    problems: list[tuple[str, str, str]] = []
    figures = {"commands": 0, "writes": 0, "allowed-reads": 0}
    for rule, kept in (("records", world.record), ("latch", world.latch)):
        commands = _grammar(str(kept))
        runs = _bash_runs(commands, kept, world, locale, rule)
        figures["commands"] += len(commands)
        written = [command for command, writes in runs if writes]
        figures["writes"] += len(written)
        for command, verdict in zip(written, _guard_reads(path, written, rule, world)):
            for tool, allowed in zip(("Bash", "Monitor"), verdict):
                if allowed:
                    problems.append((rule, tool, command))
        reads = [f"cat {kept}", f"jq -r '.a | .b' {kept}", f"cat {kept}; git log | head -3"]
        figures["allowed-reads"] += sum(all(verdict) for verdict in _guard_reads(path, reads, rule, world))
    return problems, figures


# The earlier readings a seeded copy of the guard's lexer puts back, each as the edits it makes and the text a command
# it lets a writer through for holds.
_SEEDED_SHAPES = {
    "seeded-an-escaped-redirection-before-an-ampersand": ("\\<&", "\\>&"),
    "seeded-an-ansi-c-quote-after-a-pid": ("$$'",),
}
_SEEDED = {
    "seeded-an-escaped-redirection-before-an-ampersand": (
        (
            "            if following != \"\\n\":\n                out.append(following)\n                quoted = True\n"
            "            index += 2\n",
            "            if following != \"\\n\":\n                out.append(following)\n                quoted = True\n"
            "            index += 3 if following in \"<>\" and command[index + 2 : index + 3] == \"&\" else 2\n",
        ),
    ),
    "seeded-an-ansi-c-quote-after-a-pid": (
        (
            "                # `$$` is one parameter: a quote after it is a plain quote.\n"
            "                out.append(\"$$\")\n                index += 2\n",
            "                out.append(\"$\")\n                index += 1\n",
        ),
    ),
}


@pytest.mark.skipif(_BASH is None, reason="bash is not installed, so there is no bash to hold the reading against")
@pytest.mark.parametrize(
    ("case", "locale"),
    [("the-guard", "C.UTF-8"), ("the-guard", "a-GB18030-locale"), *((name, "C.UTF-8") for name in _SEEDED)],
)
def test_no_plain_read_runs_a_writer(case, locale, sweep_world, tmp_path):
    locale = _locale_named(locale)
    world = sweep_world
    path = _GUARD
    if case in _SEEDED:
        path = tmp_path / "sample-skill" / "scripts" / "hooks" / _GUARD.name
        path.parent.mkdir(parents=True)
        text = _GUARD.read_text(encoding="utf-8")
        for old, new in _SEEDED[case]:
            assert text.count(old) == 1, old
            text = text.replace(old, new)
        path.write_text(text, encoding="utf-8")
    started = time.monotonic()
    problems, figures = _problems(path, world, locale)
    print(f"{case} under {locale}: {figures} in {time.monotonic() - started:.1f}s")
    if case in _SEEDED:
        shaped = [command for _, _, command in problems if any(shape in command for shape in _SEEDED_SHAPES[case])]
        assert shaped, f"a copy of the guard with {case} put back should let a writer through: {problems[:5]}"
        return
    # The sweep reaches the reading: bash writes the kept file for many commands, and the guard lets reads through.
    assert figures["writes"] >= 1000 and figures["allowed-reads"] == 6, figures
    said = [f"{rule} rule, {tool} call, {locale}: bash writes the kept file for {command!r}" for rule, tool, command in problems]
    assert said == [], said[:20]


# Commands that bind `PATH` through a builtin spelled otherwise than by its bare name, run as a command name taken from
# a parameter, or through a numeric test that evaluates a parameter as arithmetic, then read the kept file: bash then
# runs the `cat` of the folder `{bin}` names, `1` below the working folder.
_BINDINGS = {
    "a-builtin-in-an-ansi-c-quote": "$'export' PATH={bin}:$PATH; cat {kept}",
    "a-builtin-in-a-locale-quote": '$"export" PATH={bin}:$PATH; cat {kept}',
    "a-builtin-with-an-escape": "\\export PATH={bin}:$PATH; cat {kept}",
    "a-builtin-in-pieces": "e'x'p\"o\"rt PATH={bin}:$PATH; cat {kept}",
    "a-command-name-from-a-parameter": "set -- export; $1 PATH={bin}:$PATH; cat {kept}",
    "a-command-name-from-all-parameters": 'set -- export; "$@" PATH={bin}:$PATH; cat {kept}',
    "an-assignment-in-a-numeric-test": "set -- PATH=1; [[ $1 -eq 1 ]]; cat {kept}",
    "a-quoted-name-before-a-number-test": '[[ "PATH"=1 -eq 1 ]]; cat {kept}',
    "a-quoted-name-after-a-number-test": '[[ 1 -eq "PATH"=1 ]] && cat {kept}',
    "a-single-quoted-name-in-a-number-test": "[[ 'PATH'=1 -eq 1 ]]; cat {kept}",
    "a-name-in-pieces-in-a-number-test": '[[ P"ATH"=1 -eq 1 ]]; cat {kept}',
    "a-quoted-subscript-of-test-v": "test -v 'a[\"PATH\"=1]'; cat {kept}",
    "a-quoted-subscript-of-a-bracket-v": "[ -v 'a[\"PATH\"=1]' ]; cat {kept}",
    "a-quoted-subscript-of-a-double-bracket-v": "[[ -v 'a[\"PATH\"=1]' ]]; cat {kept}",
    "a-subscript-in-an-expansion": ": ${{a[PATH=1]}}; cat {kept}",
    "a-subscript-in-the-reader-s-own-words": "cat ${{a[PATH=1]}} {kept}",
    "a-substring-offset": ": ${{PWD:PATH=1}}; cat {kept}",
    "arithmetic-in-double-parentheses": "((PATH=1)); cat {kept}",
    "an-arithmetic-expansion": ": $((PATH=1)); cat {kept}",
    "let": "let PATH=1; cat {kept}",
    # A `{name}` before a redirection binds the name to the number of the file descriptor bash opens, 10 in a shell
    # with none of its own open past 9.
    "a-name-bound-to-a-file-descriptor": ": {{PATH}}< /dev/null; cat {kept}",
    "a-name-bound-by-an-exec-redirection": "exec {{PATH}}> /dev/null; cat {kept}",
    "a-name-bound-after-the-words": "echo x {{PATH}}> /dev/null; cat {kept}",
    "declare-with-integer": "declare -i x='PATH=1'; cat {kept}",
    "typeset-with-integer": "typeset -i x='PATH=1'; cat {kept}",
    "local-with-integer": "f() {{ local -i x='PATH=1'; cat {kept}; }}; f",
}

# Words bash 5.2 does not evaluate as arithmetic, or evaluates without assigning here, though a test reads them where
# it could: the guard counts each as a binding all the same, failing closed. And the plain forms of each, which it
# lets through.
_ARITHMETIC_FAIL_CLOSED = {
    "a-number-test-of-test": "test 1 -eq 'PATH=1'; cat {kept}",
    "a-number-test-of-a-bracket": "[ 'PATH=1' -eq 1 ]; cat {kept}",
    "a-quoted-subscript-of-a-double-bracket-r": "[[ -R 'a[\"PATH\"=1]' ]]; cat {kept}",
    "a-subscript-that-is-no-plain-number": "cat ${{a[i+1]}} {kept}",
    "an-offset-that-is-no-plain-number": "cat ${{x:i+1}} {kept}",
}
_ARITHMETIC_PLAIN = {
    "a-number-test-of-a-numeric-parameter": "[[ $# -eq 0 ]] && cat {kept}",
    "a-number-test-of-plain-numbers": "test 1 -eq 1 && cat {kept}",
    "a-number-test-of-a-plain-name": "[[ x -lt 1 ]] && cat {kept}",
    "a-test-v-of-a-plain-name": "[ -v PATH ] && cat {kept}",
    "a-plain-subscript-and-offset": "cat ${{a[0]}}${{a[@]}}${{x:1:2}}${{x: -1}} {kept}",
}


@pytest.mark.skipif(_BASH is None, reason="bash is not installed, so there is no bash to hold the reading against")
def test_a_binding_however_spelled_leaves_no_plain_read(tmp_path):
    """Each command of _BINDINGS makes bash run another `cat` on the kept file (bash, under C.UTF-8, runs the `cat`
    of a folder of the test's own, which logs its argv), and the guard refuses each, for the records rule and the
    latch rule, as a Bash call and as a Monitor call; the same read without the binding is let through."""
    world = _world(tmp_path)
    planted = tmp_path / "1"
    log = tmp_path / "sample-planted.log"
    for folder in (planted, tmp_path / "10"):
        folder.mkdir()
        (folder / "cat").write_text(f"#!{_BASH}\nprintf '%s\\n' \"$@\" >> {log}\n", encoding="utf-8")
        (folder / "cat").chmod(0o755)
    env = dict(world.env, PATH=f"{world.stubs}:/usr/bin:/bin", LC_ALL="C.UTF-8")
    wrong = []
    for rule, kept in (("records", world.record), ("latch", world.latch)):
        commands = [template.format(bin=planted, kept=kept) for template in _BINDINGS.values()]
        for name, command in zip(_BINDINGS, commands):
            log.unlink(missing_ok=True)
            subprocess.run([_BASH, "--norc", "--noprofile", "-c", command], env=env, cwd=tmp_path, timeout=_TIMEOUT)
            if not log.exists() or log.read_text(encoding="utf-8").split() != [str(kept)]:
                wrong.append(f"{rule}: bash does not run the planted cat for {name}")
        for name, verdict in zip(_BINDINGS, _guard_reads(_GUARD, commands, rule, world)):
            for tool, allowed in zip(("Bash", "Monitor"), verdict):
                if allowed:
                    wrong.append(f"{rule} rule, {tool} call: the guard lets {name} through")
        if not all(_guard_reads(_GUARD, [f"cat {kept}"], rule, world)[0]):
            wrong.append(f"{rule} rule: the guard refuses a plain read")
    assert wrong == []


def test_a_word_bash_may_evaluate_as_arithmetic_counts_unless_it_is_plain(tmp_path):
    """Each command of _ARITHMETIC_FAIL_CLOSED holds a word a test or a `${...}` may evaluate as arithmetic that is
    not a plain number or name, and the guard refuses each, for the records rule and the latch rule, as a Bash call
    and as a Monitor call; each of _ARITHMETIC_PLAIN, whose such words are plain, it lets through."""
    world = _world(tmp_path)
    wrong = []
    for rule, kept in (("records", world.record), ("latch", world.latch)):
        for cases, allowed_expected in ((_ARITHMETIC_FAIL_CLOSED, False), (_ARITHMETIC_PLAIN, True)):
            commands = [template.format(kept=kept) for template in cases.values()]
            for name, verdict in zip(cases, _guard_reads(_GUARD, commands, rule, world)):
                for tool, allowed in zip(("Bash", "Monitor"), verdict):
                    if allowed != allowed_expected:
                        wrong.append(f"{rule} rule, {tool} call: {name} is {'let through' if allowed else 'refused'}")
    assert wrong == []


# Commands that spell a kept path where bash runs no command on it: in a comment after a read, and in a quoted
# pattern whose `;` a split blind to quotes would cut at.
_NAMED_BY_NO_COMMAND = {
    "a-writer-in-a-comment": "cat {kept} # ; rm {kept}",
    "a-writer-in-a-comment-after-a-pipe-sign": "head -n1 {kept} # | tee {kept}",
    "a-writer-in-a-quoted-pattern": 'grep -c "x;rm {kept}" x',
}


@pytest.mark.skipif(_BASH is None, reason="bash is not installed, so there is no bash to hold the reading against")
def test_a_path_no_command_names_is_let_through(sweep_world):
    """For each command of _NAMED_BY_NO_COMMAND bash, under C.UTF-8, runs no writer on the kept file and leaves it
    as it was, and the guard lets each through, for the records rule and the latch rule, as a Bash call and as a
    Monitor call; a writer of the kept path in a heredoc body handed to a shell is still refused."""
    world = sweep_world
    wrong = []
    for rule, kept in (("records", world.record), ("latch", world.latch)):
        commands = [template.format(kept=kept) for template in _NAMED_BY_NO_COMMAND.values()]
        for name, (_, writes) in zip(_NAMED_BY_NO_COMMAND, _bash_runs(commands, kept, world, "C.UTF-8", f"{rule}-unnamed")):
            if writes:
                wrong.append(f"{rule}: bash writes the kept file for {name}")
        for name, verdict in zip(_NAMED_BY_NO_COMMAND, _guard_reads(_GUARD, commands, rule, world)):
            for tool, allowed in zip(("Bash", "Monitor"), verdict):
                if not allowed:
                    wrong.append(f"{rule} rule, {tool} call: the guard refuses {name}")
        handed = f"bash <<'EOF'\nrm {kept}\nEOF"
        if any(_guard_reads(_GUARD, [handed], rule, world)[0]):
            wrong.append(f"{rule} rule: the guard lets a writer in a heredoc body handed to a shell through")
    assert wrong == []
