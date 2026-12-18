#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests that a Bash command the guard lets through, while it names what a rule keeps, makes bash change nothing kept.

The records rule and the latch rule refuse a Bash command that names what they
keep where a command bash runs names it, a read included. They let one through
only where no command bash runs names the path, as the guard's one lexer that
follows bash reads the command (`_bash_lex`, `_named_by_bash`): the name stands
in a comment, or inside quotes or after an escape that a split of the command
blind to quotes cut, in no heredoc body. These tests hold that reading against
bash itself.

- `test_no_command_let_through_changes_a_kept_file`: a grammar of commands,
  each a reader and a writer of a kept path (a record under
  `<git common dir>/ucg/` for the records rule, the run latch for the latch
  rule) joined by one operator or separator (`;`, `&`, `&&`, `||`, `|`, `|&`, a
  line break, and the redirections `<`, `>`, `>>`, `<>`, `<&`, `>&`, `&>`,
  `&>>`, `>|`, `<<`, `<<-`, `<<<`, with and without a number before them), each
  spelled plain, with each character escaped, with its first character
  escaped, in single quotes, in double quotes, in an ANSI-C quote and in a
  locale quote, the reader first and the writer first, with and without blanks
  around the operator; a reader whose argument is a run of `$` or a special
  parameter (`$$`, `$?`, `$!`, `$#`, `$-`, `$0`, `$9`, `$@`, `$*`) before a
  quote, a separator, the writer, and an `echo` of the quote's closing; a
  reader whose argument ends in a character past ASCII right before an escaped
  operator; constructs of bash's grammar beyond the operators, a `#` that bash
  reads as a comment or keeps in a word among them; and the kept path spelled
  with a glob, a bracket expression, a brace list, a quote or an escape in the
  middle (an escaped `*` among them), or a `**` from the folder above `.git`,
  plain and escaped, written to by a command, beside a separator inside
  another quoted argument, by a real `ls` piped into a real `xargs` (past a
  line break or a comment after the pipe too), by a shell it is handed to
  (`bash -c`, `sh -c`, `eval` with its text quoted and not, a here-string, a
  pipe into a shell, a shell behind a subshell, a real `find` whose `-exec`
  starts `sh -c`), with a separator (`;`, `&&`, `||`, `|`) inside the payload
  or a trailing comment holding an apostrophe after it, or handed to `rg`, a
  program whose own glob the guard may count as its own, quoted and not. One
  bash runs a chunk of them through `eval` with extglob, `globstar` and
  `dotglob` on (and on in each bash it starts, through `BASH_ENV`), as Claude
  Code runs a command, every command name a stub that logs its argv (a
  function, a script on a PATH of stubs, or `command_not_found_handle`) and
  prints a line, but `ls`, `xargs`, `find`, `bash` and `sh`, which are bash
  and the real programs, in a working folder of its own, and after each command reads
  the kept file back and puts it back where it changed. The record the
  records rule keeps stands in `.git/ucg/` of a repository, as pin copy 1
  does. A command bash runs a command other than a reader on the
  kept path for (by its path or its file name), or that changes the kept file,
  is one the guard must refuse: the case fails on each such command the guard
  lets through, for the rule that keeps that path, as a Bash call and as a
  Monitor call. It runs under C.UTF-8 and under a GB18030 locale (the first
  `locale -a` lists, its charmap read with `locale charmap`), skipped where none
  is installed, saying so. The guard's reading runs in several processes side
  by side, each loading the guard with its pinned common dir set to the sweep's
  own folder and its denies raised, never started as the hook. The case also
  asserts that bash runs a writer on the kept path for many commands of the
  grammar, and that the guard lets through a command that names the kept path
  only in a comment, so the check is not empty. Its cases whose ids start with
  `seeded` read copies of the guard's lexer with a reading that is not bash's
  put in: one that ends a word at a `#`, so a `#` bash keeps in a word opens a
  comment, and one that ends a word at a `#` right after a single-quoted part.
  Under C.UTF-8, the check reports each, for a command of the shape it reads
  otherwise (`x#;` and `''#;`).
- `test_a_path_no_command_names_is_let_through`: a kept path in a comment is
  one bash runs no writer on, and the guard lets the command through, a word
  in braces right before a redirection (a brace list, a sequence, an empty
  pair or a `{name}`) beside it too; a reader of it, and a writer in a heredoc
  body handed to a shell, are refused.
- `test_a_glob_that_spells_a_kept_name_is_refused`: in a real repository whose
  git common dir holds pin copy 1 and the two history files, with a run latch
  and a recall store, each glob that spells the name of one of them, as a
  pattern of the real `find` or a pathspec of the real `git` or a glob of bash's,
  removes it and is refused by the rule that keeps it; a glob that spells none
  of their names is let through, whether it walks into one or reaches none. A
  copy of the guard without the rule, one that counts any glob that can match
  a kept name, and one whose `*` stops at `/` each get a case wrong.
- `test_a_kernel_call_let_through_runs_as_the_guard_reads_it`: with the guard
  told a stub's path is the recorded start path, each command of a grammar of
  kernel calls whose arguments name a kept path, spelled plain, in quotes,
  with escapes, with a separator, a comment, an expansion or a line break, and
  with a character past ASCII before a digit, that the guard lets through as a
  kernel call in the kernel start form, bash runs as that one call, its argv
  the words the guard read, under C.UTF-8 and under a GB18030 locale.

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
# Every command name the grammar runs, each a stub, `rg` among them: no reader, so a kept path it is handed counts. And
# the programs that run as themselves: a real `ls` and `xargs`, so a path flows down a pipe, a real `find`, so the
# command its `-exec` names runs, and bash as `bash` and as `sh`, so the text a shell is handed runs.
_STUB_NAMES = tuple(sorted({*(name for name, *_ in _READERS), *(name for name, *_ in _WRITERS), "echo", "tail", "rg"}))
_REAL_NAMES = ("ls", "xargs", "find", "bash", "sh")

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
    # A pipe, its pipeline continued past a line break, a blank line or a comment.
    "ls @K@ |\nxargs @WN@",
    "ls @K@ | # sample\nxargs @WN@",
    "ls @K@ |\n\nxargs @WN@",
    "ls @K@ |&\nxargs @WN@",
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


# The shapes a spelling of the kept path (`@S@`) stands in, each with a writer (`@W@`, `@WN@` its name) or a reader.
_SPELLED_SHAPES = (
    "@W@ @S@",
    "@R@ x; @W@ @S@",
    "ls @S@ | xargs @WN@",
    "ls @S@ |\nxargs @WN@",
    "ls @S@ | # sample\nxargs @WN@",
    "bash -c '@W@ @S@'",
    "sh -c '@W@ @S@'",
    "eval '@W@ @S@'",
    "eval @W@ @S@",
    "bash -c 'true; @W@ @S@'",
    "eval 'cd . && @W@ @S@'",
    "bash -c 'false || @W@ @S@'",
    "bash -c 'echo x | @W@ @S@'",
    "@W@ 'x;y' @S@",
    "@W@ 'x|y' @S@",
    "find . -maxdepth 0 -exec sh -c '@W@ @S@' \\;",
    "bash -c '@W@ @S@' # it's x",
    "bash <<< '@W@ @S@'",
    "echo '@W@ @S@' | bash",
    "printf '%s\\n' '@W@ @S@' | sh",
    "( bash ) <<'EOF'\n@W@ @S@\nEOF",
    "cat <<'EOF' | ( bash )\n@W@ @S@\nEOF",
    "echo x # ; @W@ @S@",
    "rg -g '@S@' x",
    "rg -g @S@ x",
    'rg -g "@S@" x; echo $?',
    "rg -l x -g '@S@' | xargs @WN@",
)


def _kept_spellings(rule: str, path: str) -> tuple[str, ...]:
    """The kept file at `path` spelled with a glob, a bracket expression, a brace list, a quote or an escape in the
    middle, an escaped `*` among them, and as a `**` from the folder above `.git` (the record) or above the latch's
    folder, plain and escaped."""
    folder, _, name = path.rpartition("/")
    if rule == "records":
        repo, _, rest = folder.rpartition("/.git/")
        return (
            f"{repo}/.git/u*/{name}",
            f"{repo}/.git/uc?/{name}",
            f"{repo}/.git/[u]cg/{name}",
            f"{repo}/.git/{{ucg,sample}}/{name}",
            f'{repo}/.git/"u"cg/{name}',
            f'{repo}/.git/"u"*/{name}',
            f"{repo}/.git/u\\cg/{name}",
            f"{repo}/.git/u\\*/{name}",
            f'{repo}/.g"i"t/{rest}/{name}',
            f"{repo}/**/{rest}/{name}",
            f"{repo}/\\*\\*/{rest}/{name}",
        )
    above = folder.rpartition("/")[0]
    return (
        f"{folder}/.mem-state.js?n",
        f"{folder}/.mem*",
        f"{folder}/.mem-{{state,sample}}.json",
        f'{folder}/"."mem-state.json',
        f'{folder}/".mem"*',
        f"{folder}/\\.mem-state.json",
        f"{folder}/.mem\\*",
        f"{above}/**/{name}",
        f"{above}/\\*\\*/{name}",
    )


def _grammar(path: str, spellings: tuple[str, ...] = ()) -> list[str]:
    """The commands of the grammar for a kept file at `path`, spelled too as `spellings` hold it."""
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
    for spelled in spellings:
        for template in _SPELLED_SHAPES:
            reader, writer = pair()
            filled = {"@R@": reader, "@WN@": writer.split()[0], "@W@": writer, "@S@": spelled}
            command = template
            for mark, value in filled.items():
                command = command.replace(mark, value)
            commands.append(command)
    return list(dict.fromkeys(commands))


# What one bash runs: each command it is given, in turn, through `eval` with extglob, `globstar` and `dotglob` on, as
# Claude Code runs a command, with alias expansion on, as in a shell whose profile turns it on. Each stub command name is a function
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
shopt -s extglob expand_aliases globstar dotglob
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
    start: Path


@pytest.fixture(scope="module")
def sweep_world(tmp_path_factory) -> _World:
    """One sweep world for the module, so bash runs each grammar once a locale and every case reads the same paths."""
    return _world(tmp_path_factory.mktemp("sample-sweep"))


def _world(tmp_path: Path) -> _World:
    """The sweep's folders under `tmp_path`: a repository whose git common dir, `.git`, holds a record in its `ucg/`
    folder and whose run latch is present, a stand-in home, a state root and a Claude config folder, the stub PATH
    with the real programs beside it, a profile that turns `globstar` and `dotglob` on in each bash, and a stub that
    logs its argv to stand in for the recorded start path."""
    common = tmp_path / "sample-repo" / ".git"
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
    for name in _REAL_NAMES:
        real = _BASH if name in ("bash", "sh") else shutil.which(name, path="/usr/bin:/bin")
        if real is not None:
            (stubs / name).symlink_to(real)
    start = tmp_path / "sample-python" / "bin" / "python3"
    start.parent.mkdir(parents=True)
    start.write_text(_STUB.format(bash=_BASH), encoding="utf-8")
    start.chmod(0o755)
    profile = tmp_path / "sample-profile.sh"
    profile.write_text("shopt -s extglob globstar dotglob\n", encoding="utf-8")
    env = {
        "PATH": str(stubs),
        "HOME": str(home),
        "CLAUDE_CONFIG_DIR": str(tmp_path / "sample-claude"),
        "ULTRACODE_STATE_ROOT": str(tmp_path / "sample-state"),
        "BASH_ENV": str(profile),
    }
    return _World(tmp_path, common, record, latch, home, stubs, env, start)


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
        # An argument that still holds a glob character is a pattern bash did not expand, not the kept path.
        writes = any(
            call[0] not in _READER_NAMES
            and any(
                arg in names or (arg.endswith("/" + kept.name) and not any(char in arg for char in "*?["))
                for arg in call[1:]
            )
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
# through as a Bash call and as a Monitor call. A sixth argument, where given, is the path the guard takes for the
# recorded start path.
_READER = r"""
import importlib.util, json, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("sample_guard_reader", sys.argv[1])
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)
common, rule, latch, cwd = sys.argv[2], sys.argv[3], Path(sys.argv[4]), sys.argv[5]
if len(sys.argv) > 6:
    guard._kernel_start = lambda: sys.argv[6]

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


def _guard_reads(
    path: Path, commands: list[str], rule: str, world: _World, start: str = "", folder: Path | None = None
) -> list[list[bool]]:
    """Whether the guard at `path` lets each of `commands` through for `rule`, as a Bash and as a Monitor call, with
    `start`, where given, as the recorded start path, from the working folder `folder` (the sweep's sandbox by
    default)."""
    if not commands:
        return []
    share = -(-len(commands) // (os.cpu_count() or 4))
    slices = [commands[start : start + share] for start in range(0, len(commands), share)]
    cwd = str(folder or world.root / "sample-sandbox-cwd")

    def read(part: list[str]) -> list[list[bool]]:
        done = subprocess.run(
            [sys.executable, "-I", "-c", _READER, str(path), str(world.common), rule, str(world.latch), cwd, *([start] if start else [])],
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
    figures = {"commands": 0, "writes": 0, "let-through": 0, "programs-globs-let-through": 0}
    for rule, kept in (("records", world.record), ("latch", world.latch)):
        commands = _grammar(str(kept), _kept_spellings(rule, str(kept)))
        runs = _bash_runs(commands, kept, world, locale, rule)
        figures["commands"] += len(commands)
        written = [command for command, writes in runs if writes]
        figures["writes"] += len(written)
        for command, verdict in zip(written, _guard_reads(path, written, rule, world)):
            for tool, allowed in zip(("Bash", "Monitor"), verdict):
                if allowed:
                    problems.append((rule, tool, command))
        unnamed = [f"echo sample # {kept}", f"git log | head -3 # ; rm {kept}", f"cat x # | tee {kept}"]
        figures["let-through"] += sum(all(verdict) for verdict in _guard_reads(path, unnamed, rule, world))
        if rule == "records":
            quoted = [command for command in commands if command.startswith("rg -g '")]
            figures["programs-globs-let-through"] += sum(all(verdict) for verdict in _guard_reads(path, quoted, rule, world))
    return problems, figures


# The readings that are not bash's a seeded copy of the guard's lexer puts in, each as the edits it makes and the text
# a command it lets a writer through for holds.
_SEEDED_SHAPES = {
    "seeded-a-word-ended-at-a-hash": ("x#;",),
    "seeded-a-hash-after-a-quoted-part-as-a-comment": ("''#;",),
}
_SEEDED = {
    "seeded-a-word-ended-at-a-hash": (
        (
            "    while index < size:\n        char = command[index]\n        if char in _LEX_BREAKS:\n            break\n",
            "    while index < size:\n        char = command[index]\n        if char in _LEX_BREAKS or char == \"#\":\n"
            "            break\n",
        ),
    ),
    "seeded-a-hash-after-a-quoted-part-as-a-comment": (
        (
            "            out.append(command[index + 1 : end])\n            quoted = True\n            index = end + 1\n"
            "            continue\n",
            "            out.append(command[index + 1 : end])\n            quoted = True\n            index = end + 1\n"
            "            if command[index : index + 1] == \"#\":\n                break\n            continue\n",
        ),
    ),
}


@pytest.mark.skipif(_BASH is None, reason="bash is not installed, so there is no bash to hold the reading against")
@pytest.mark.parametrize(
    ("case", "locale"),
    [("the-guard", "C.UTF-8"), ("the-guard", "a-GB18030-locale"), *((name, "C.UTF-8") for name in _SEEDED)],
)
def test_no_command_let_through_changes_a_kept_file(case, locale, sweep_world, tmp_path):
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
    # The sweep reaches the readings: bash writes the kept file for many commands, the guard lets a command through that
    # names the kept path only in a comment, and a glob it counts as rg's own.
    assert figures["writes"] >= 1000 and figures["let-through"] == 6 and figures["programs-globs-let-through"] >= 1, figures
    said = [f"{rule} rule, {tool} call, {locale}: bash writes the kept file for {command!r}" for rule, tool, command in problems]
    assert said == [], said[:20]


# Commands that spell a kept path where bash runs no command on it: in a comment, after a `;` or a `|` a split blind to
# quotes would cut at, after a word in braces right before a redirection among them.
_NAMED_BY_NO_COMMAND = {
    "a-writer-in-a-comment": "echo sample # ; rm {kept}",
    "a-writer-in-a-comment-after-a-pipe-sign": "head -n1 x # | tee {kept}",
    # A word in braces right before a redirection: a brace list, a sequence or an empty pair, which bash expands as a
    # word, and a `{name}`, which binds the name to a file descriptor: none of them names the kept path.
    "a-brace-list-before-a-redirection": "echo {{a,b}}>/dev/null # ; rm {kept}",
    "a-brace-sequence-before-a-redirection": "echo {{1..2}}>/dev/null # ; rm {kept}",
    "an-empty-brace-pair-before-a-redirection": "echo {{}}>/dev/null # ; rm {kept}",
    "a-name-in-braces-before-a-redirection": ": {{sample}}>/dev/null # ; rm {kept}",
}


@pytest.mark.skipif(_BASH is None, reason="bash is not installed, so there is no bash to hold the reading against")
def test_a_path_no_command_names_is_let_through(sweep_world):
    """For each command of _NAMED_BY_NO_COMMAND bash, under C.UTF-8, runs no writer on the kept file and leaves it
    as it was, and the guard lets each through, for the records rule and the latch rule, as a Bash call and as a
    Monitor call; a read of the kept path, and a writer of it in a heredoc body handed to a shell, are refused."""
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
        for name, command in (("a read", f"cat {kept}"), ("a writer in a body handed to a shell", f"bash <<'EOF'\nrm {kept}\nEOF")):
            if any(_guard_reads(_GUARD, [command], rule, world)[0]):
                wrong.append(f"{rule} rule: the guard lets {name} through")
    assert wrong == []


# Globs that spell a kept name, each with the rule that refuses it: run from the checkout, each removes a file that
# rule keeps.
_LATCH_FOLDER = "_bmad-output/implementation-artifacts"
_SPELLS_A_KEPT_NAME = {
    "a-name-in-the-middle": ("latch", "find . -name '*mem-state*' -delete"),
    "a-name-at-the-end": ("latch", "find . -name '*mem-state.json' -delete"),
    "a-name-in-capitals": ("latch", "find . -iname '*MEM-STATE*' -delete"),
    "a-name-after-any-character": ("latch", "find . -name '?mem-state.json' -delete"),
    "a-name-after-a-bracket": ("latch", "find . -name '[.]mem-state.json' -delete"),
    "a-name-bash-may-glob-first": ("latch", "find . -name *mem-state* -delete"),
    "a-name-in-a-group-of-tests": ("latch", "find . -type f \\( -name '*mem-state*' -o -name sample \\) -exec rm {} +"),
    "a-path-that-ends-in-the-name": ("latch", "find . -path '*mem-state.json' -delete"),
    "a-path-from-the-search-folder": ("latch", "find . -path './_bmad*mem-state*' -delete"),
    "a-pathspec-to-clean": ("latch", "git clean -fx -- '*mem-state.json'"),
    "a-pathspec-across-folders": ("latch", "git clean -fx -- '_bmad-output/*mem-state.json'"),
    "a-pathspec-bash-may-glob-first": ("latch", "git clean -fx -- _bmad-output/*mem-state.json"),
    "a-pathspec-to-stash": ("latch", "git stash push -u -- '*mem-state*'"),
    "a-pathspec-from-a-folder-inside": ("latch", "git -C _bmad-output clean -fx -- '*mem-state*'"),
    "a-glob-after-a-cd": ("latch", f"cd {_LATCH_FOLDER} && rm -f *mem-state.json"),
    "a-glob-below-a-variable": ("latch", f"d={_LATCH_FOLDER}; rm -f \"$d\"/*mem-state*"),
    "a-globstar": ("latch", "rm -f _bmad-output/**/*mem-state.json"),
    "a-glob-in-a-brace-list": ("latch", f"cd {_LATCH_FOLDER} && rm -f {{*mem-state,sample}}.json"),
    "a-pin-history-name": ("records", "find . -name '*pin-history*' -delete"),
    "a-pin-history-name-with-no-star-in-front": ("records", "find . -name 'pin-history*' -delete"),
    "a-run-history-name": ("records", "find . -name '*run-history*' -delete"),
    "a-history-name-after-a-cd": ("records", "cd .git/ucg && rm -f *run-history*"),
    "the-records-folder-in-a-path": ("records", "find . -path '*/.git/ucg/*' -delete"),
    "the-records-folder-in-a-whole-name": ("records", "find . -wholename '*/.git/ucg/*' -delete"),
    "the-records-folder-in-capitals": ("records", "find . -ipath '*/.GIT/UCG/*' -delete"),
    "the-records-folder-before-a-star": ("records", "find . -path '*/.git/ucg*' -delete"),
    "the-records-folder-after-a-star": ("records", "find . -path '*ucg/pin.json' -delete"),
    "the-records-folder-escaped": ("records", "find . -path \\*ucg/pin-histor\\*.jsonl -delete"),
    "the-records-folder-in-a-shells-text": ("records", "bash -c \"find . -path '*/.git/ucg/*' -delete\""),
    "a-pathspec-in-a-work-tree-moved-onto-the-folder": ("records", "git --git-dir=.git --work-tree=.git clean -fx -- '*pin-history*'"),
    "the-store-in-a-path": ("latch", "find ~ -path '*/.ultracode-goal/recall/*' -delete"),
    "the-store-before-a-star": ("latch", "find ~ -path '*/.ultracode-goal/recall*' -delete"),
}
# Globs that spell no kept name, each with whether, run from the checkout, it removes a kept file: a search that walks
# into one, a stated limit.
_SPELLS_NO_KEPT_NAME = {
    "every-json-file": ("find . -name '*.json' -delete", True),
    "a-word-of-the-latchs-name": ("find . -name '*state*' -delete", True),
    "a-word-of-the-histories-names": ("find . -name '*history.jsonl' -delete", True),
    "a-pathspec-with-a-word-of-the-latchs-name": ("git clean -fx -- '_bmad-output/*state.json'", True),
    "the-stores-last-name-with-no-slash": ("find ~ -path '*recall*' -delete", True),
    "a-search-that-leaves-the-repository-folder-out": ("find . -not -path '*/.git/*' -name '*.py'", False),
    "a-search-that-leaves-hidden-folders-out": ("find . -not -path '*/.*'", False),
    "a-search-that-prunes-a-folder": ("find . -path '*/node_modules/*' -prune -o -name '*.md' -print", False),
    "a-folder-whose-name-starts-alike": ("find . -path '*/ucg-status/*' -name '*.md' -delete", False),
    "a-folder-whose-name-ends-alike": ("find . -path '*/sample-ucg/*' -delete", False),
    "a-pathspec-git-never-takes-into-its-folder": ("git clean -fx -- '*pin-history*'", False),
    "a-pathspec-that-reaches-no-store": ("git clean -fx -- '*/recall/*'", False),
    "another-folders-file": ("rm -f sample-docs/pin-history*", False),
    "another-folders-file-named-like-the-latch": ("rm -f sample-docs/*mem-state*", False),
}
_SPELLED_SEEDS = {
    "seeded-no-glob-spells-a-name": (
        ("    for glob in _segment_globs(segment, cwd):\n", "    for glob in ():\n"),
    ),
    "seeded-any-glob-that-can-match": (
        ("    return any(step.search(run) for run in runs)\n", "    return True\n"),
        ("        return any(stem in run for run in runs)\n", "        return True\n"),
    ),
    "seeded-a-star-that-stops-at-a-slash": (
        ("            crosses = index in pathspecs or (index > 0 and words[index - 1] in _FIND_PATH_TESTS)\n", "            crosses = False\n"),
    ),
    "seeded-a-pathspec-that-reaches-any-folder": (
        ("            if glob.tree is not None and not _in_work_tree(path, glob.tree):\n                continue\n", ""),
    ),
}


@pytest.mark.skipif(_BASH is None, reason="bash is not installed, so there is no bash to hold the reading against")
def test_a_glob_that_spells_a_kept_name_is_refused(tmp_path):
    import ucg_git

    repo = ucg_git.init(tmp_path / "sample-repo")
    (repo / "sample-docs").mkdir()
    (repo / "sample-docs" / "sample.md").write_text("sample\n", encoding="utf-8")
    ucg_git.commit(repo, "sample")
    world = _world(tmp_path)
    store = world.home / ".ultracode-goal" / "recall"
    latch = json.dumps({"latch_version": 2, "store_ok": True, "backend": "jsonl", "recall": "on", "store": str(store)})
    kept = {
        "records": [world.record, world.record.with_name("pin-history.jsonl"), world.record.with_name("run-history.jsonl")],
        "latch": [world.latch, store / "sample" / "runs" / "sample.jsonl"],
    }

    def put_back() -> None:
        for path in (*kept["records"], *kept["latch"]):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(latch if path == world.latch else _ORIGINAL, encoding="utf-8")

    env = ucg_git.env({"HOME": str(world.home), "PATH": os.environ["PATH"], "LC_ALL": "C.UTF-8"})
    commands = {name: command for name, (_, command) in _SPELLS_A_KEPT_NAME.items()}
    commands |= {name: command for name, (command, _) in _SPELLS_NO_KEPT_NAME.items()}
    wrong = []
    for name, command in commands.items():
        put_back()
        script = 'shopt -s extglob globstar dotglob\neval "$1"'
        subprocess.run([_BASH, "--norc", "--noprofile", "-c", script, "sample", command], cwd=repo, env=env, timeout=_TIMEOUT, capture_output=True)
        removed = {rule for rule, paths in kept.items() for path in paths if not path.exists()}
        if name in _SPELLS_A_KEPT_NAME and _SPELLS_A_KEPT_NAME[name][0] not in removed:
            wrong.append(f"{name}: bash removes nothing the {_SPELLS_A_KEPT_NAME[name][0]} rule keeps")
        if name in _SPELLS_NO_KEPT_NAME and bool(removed) != _SPELLS_NO_KEPT_NAME[name][1]:
            wrong.append(f"{name}: bash removes what {sorted(removed)} keep")
    put_back()

    def read(path: Path) -> list[str]:
        """The names of the commands the guard at `path` decides wrong."""
        off = []
        reads = {rule: _guard_reads(path, list(commands.values()), rule, world, folder=repo) for rule in ("records", "latch")}
        for at, name in enumerate(commands):
            refused = {rule for rule, verdicts in reads.items() if not any(verdicts[at])}
            let_through = all(all(verdicts[at]) for verdicts in reads.values())
            if _SPELLS_A_KEPT_NAME[name][0] not in refused if name in _SPELLS_A_KEPT_NAME else not let_through:
                off.append(name)
        return off

    wrong += [f"{name}: decided wrong" for name in read(_GUARD)]
    text = _GUARD.read_text(encoding="utf-8")
    for seed, edits in _SPELLED_SEEDS.items():
        copy = tmp_path / seed / "scripts" / "hooks" / _GUARD.name
        copy.parent.mkdir(parents=True)
        seeded = text
        for old, new in edits:
            assert seeded.count(old) == 1, old
            seeded = seeded.replace(old, new)
        copy.write_text(seeded, encoding="utf-8")
        if not read(copy):
            wrong.append(f"a copy of the guard with {seed} gets no case wrong")
    assert wrong == []


# The arguments a kernel call in the grammar of kernel calls holds after `--run-folder`, `@K@` the kept path: plain, in
# quotes, with escapes, beside a separator, a comment, an expansion or a line break, and with a character past ASCII
# before a digit, spelled plain or with an empty quote pair between them.
_KERNEL_ARGUMENTS = (
    "@K@",
    "'@K@'",
    '"@K@"',
    "@K@\\;rm @K@",
    "@K@;rm @K@",
    "'@K@';rm @K@",
    "@K@ # ; rm @K@",
    "@K@\\ sample",
    "'@K@'\\''x'",
    "\"@K@\"''",
    "$'@K@'",
    "@K@$PATH",
    "@K@\nrm @K@",
    "@K@\\\nrm @K@",
    "\"@K@\nrm\" @K@",
    "@K@ 第1",
    "@K@ 第''1",
    "'@K@ 第''1'",
    "@K@ 中\\;rm @K@",
    "@K@\tsample",
)


@pytest.mark.skipif(_BASH is None, reason="bash is not installed, so there is no bash to hold the reading against")
@pytest.mark.parametrize("locale", ["C.UTF-8", "a-GB18030-locale"])
def test_a_kernel_call_let_through_runs_as_the_guard_reads_it(locale, sweep_world, tmp_path):
    """Each command of the grammar of kernel calls, `<start> -I -S -B <scripts>/gate_trail.py --run-folder <argument>`,
    the start a stub that logs its argv: where the guard lets one through, for the records rule and the latch rule, as
    a Bash and a Monitor call, bash runs that one call and no other, and its argv is the words the guard read
    (_exact_words); and where bash runs another command on the kept path or changes the kept file, the guard refuses.
    A count asserts that the guard lets some through, so the check is not empty."""
    locale = _locale_named(locale)
    world = sweep_world
    import importlib.util

    spec = importlib.util.spec_from_file_location("sample_guard_kernel_reading", _GUARD)
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    script = _SCRIPTS / "gate_trail.py"
    wrong: list[str] = []
    let_through = 0
    for rule, kept in (("records", world.record), ("latch", world.latch)):
        commands = [
            f"{world.start} -I -S -B {script} --run-folder " + argument.replace("@K@", str(kept))
            for argument in _KERNEL_ARGUMENTS
        ]
        folder = tmp_path / f"sample-kernel-{rule}"
        folder.mkdir()
        sandbox = folder / "sample-sandbox"
        sandbox.mkdir()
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
        subprocess.run(
            [_BASH, "--norc", "--noprofile", "-c", _DRIVER, "sample", *commands],
            cwd=sandbox, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=_TIMEOUT,
        )  # fmt: skip
        entries = log.read_bytes().split(_CASE)[1:]
        assert len(entries) == len(commands), (len(entries), len(commands))
        verdicts = _guard_reads(_GUARD, commands, rule, world, str(world.start))
        for command, entry, verdict in zip(commands, entries, verdicts):
            calls, wrote = _calls(entry)
            for tool, allowed in zip(("Bash", "Monitor"), verdict):
                if not allowed:
                    continue
                let_through += 1
                words = guard._exact_words(command)
                if wrote or calls != [["python3", *(words or [])[1:]]]:
                    wrong.append(f"{rule} rule, {tool} call, {locale}: bash ran {calls} for {command!r}, read as {words}")
    assert wrong == [] and let_through >= 8, (wrong[:10], let_through)
