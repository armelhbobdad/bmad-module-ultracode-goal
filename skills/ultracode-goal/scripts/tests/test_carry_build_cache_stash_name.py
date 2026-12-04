#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""carry_build_cache.py: every mode checks the stash's name, `out` and `back` before any folder moves.

#309: `drop` refused a stash not named `gate-build`, while `out` and `back`
accepted a stash folder of any name. A wrong `--stash` (the story's scratch
folder with the `/gate-build` tail left off, say) went through a whole gate
cycle: `out` moved the worktree's build folders into it and wrote its
`.gitignore` holding `*` there, and `back` moved them home. `drop` runs only
when a story escalates with a build folder left in the stash, so the wrong
path came to light only then, when `drop` refused it after the folders had
moved; a story that advanced or deferred never ran `drop`, and its wrong path
went unnoticed.

`out` and `back` now refuse such a stash with exit 2, the code the script
gives every wrong call, and with the message `drop` gives when it refuses a
stash of another name, before any folder moves: one that exists, one that
does not exist yet, one given with a trailing separator, one whose name only
ends in `gate-build`, one whose name differs from `gate-build` in case alone
(`Gate-Build`), and one given as a path relative to the folder the call runs
from, whose message names the same absolute path `drop`'s does when `drop` is
given the same relative path from the same folder, with and without `--dir`.
The name check is one function that `_is_a_stash` calls too, so the two
messages cannot drift; `drop`'s other checks (the
`.gitignore` reading `*`, no `.git`) stay its own, since `out` writes that
`.gitignore` when it first makes the stash. A stash named `gate-build`, a
trailing separator included, still carries out and back.

Each predicate runs the real script through its command line and is checked
on the live script and, as its anti-vacuous twins, on mutated copies it must
reject. The refusal's twins are the copy with the `out` and `back` check
taken out (the pre-edit behaviour) and one-clause mutants: the check for
`out` alone, the check only on a stash that exists, a check of the path's
ending instead of its name, a check of the name that ignores case (which
fails the `Gate-Build` case for `out` and `back`, with and without `--dir`),
the check on the argument as typed instead of its absolute path (which fails
the relative case the same four ways, its message naming the relative path),
a message of its own, the refusal placed after the carry, and another exit
code. The carry's twins, since the pre-edit
script carried too: the name read off the argument as typed, the check
inverted, and all of `drop`'s check in place of the name check. The
docstring's exit-2 list and the `STASH_NAME` comment are checked to say the
same, against their pre-edit words and one-clause mutants, and the stash
path `references/gate.md` gives (unchanged by this fix) is checked to end in
the name the script requires, so the gate's own call is never the one
refused. Stated limit: this proves what the script does with a wrong path,
not that a conductor passes the right one.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
SCRIPT = _SCRIPTS / "carry_build_cache.py"
_GATE = _SCRIPTS.parent / "references" / "gate.md"
_TAG = "Signature: 8a477f597d28d172789f06886806bc55\n"
_SCRATCH = ".scratch-61-1-sample-story"

# The statement in `main` that refuses a misnamed stash for `out` and `back`,
# as the script spells it, and its first line.
_CHECK = "    reason = _misnamed(stash)\n    if reason is not None:\n        return _error(reason)\n"
_CALL = "    reason = _misnamed(stash)\n"
_CARRY = "    result = carry(args.mode, worktree, stash, _outermost(rel_dirs))\n"

# One-clause mutants, each of which weakens the refusal one way, and the cases
# it lets through: (mode, --dir given, stash form).
_NAME_TEST = "    if stash.name != STASH_NAME:"
_MUTANTS = {
    "pre-edit": ((_CHECK, ""),),
    "out-alone": ((_CALL, _CALL.replace("(stash)", '(stash) if args.mode == "out" else None')),),
    "only-a-stash-that-exists": ((_CALL, _CALL.replace("(stash)", "(stash) if os.path.lexists(stash) else None")),),
    "path-ending": ((_NAME_TEST, "    if not str(stash).endswith(STASH_NAME):"),),
    "case-insensitive": ((_NAME_TEST, "    if stash.name.casefold() != STASH_NAME.casefold():"),),
    "argument-as-typed": ((_CALL, _CALL.replace("_misnamed(stash)", "_misnamed(Path(args.stash))")),),
    "own-message": (
        (_CHECK, _CHECK.replace("_error(reason)", '_error(f"the stash must be named {STASH_NAME}: {stash}")')),
    ),
    "exit-1": ((_CHECK, _CHECK.replace("return _error(reason)", "return _error(reason) - 1")),),
    "after-the-carry": ((_CHECK, ""), (_CARRY, _CARRY + _CHECK)),
}


def _every_call(form: str) -> tuple[tuple[str, bool, str], ...]:
    """The form given to `out` and to `back`, with and without `--dir`."""
    return tuple((mode, with_dir, form) for mode in ("out", "back") for with_dir in (False, True))


_LETS_THROUGH = {
    "pre-edit": (("out", False, "scratch-folder"),),
    "out-alone": (("back", False, "scratch-folder"),),
    "only-a-stash-that-exists": (("out", True, "not-yet-made"),),
    "path-ending": (("back", True, "lookalike"),),
    "case-insensitive": _every_call("case-variant"),
    "argument-as-typed": _every_call("relative"),
    "own-message": (("out", False, "trailing-separator"),),
    "exit-1": (("back", True, "trailing-separator"),),
    "after-the-carry": (("out", True, "scratch-folder"),),
}
_MUTANT_CASES = [(name, *case) for name in sorted(_LETS_THROUGH) for case in _LETS_THROUGH[name]]
# Mutants a stash named `gate-build` must reject: the name read off the
# argument as typed, which a trailing separator empties, the check inverted,
# and all of `drop`'s check, which refuses the stash `out` has not made yet.
_CARRY_MUTANTS = {
    "name-as-typed": ((_CALL, _CALL.replace("(stash)", "(Path(os.path.basename(args.stash)))")),),
    "inverted": ((_NAME_TEST, "    if stash.name == STASH_NAME:"),),
    "drops-whole-check": ((_CALL, _CALL.replace("_misnamed(", "_is_a_stash(")),),
}
_BREAKS_CARRY_WITH = {"name-as-typed": True, "inverted": False, "drops-whole-check": False}  # trailing separator?

_FORMS = ("scratch-folder", "not-yet-made", "trailing-separator", "lookalike", "case-variant", "relative")
_CASES = [(mode, with_dir, form) for mode in ("out", "back") for with_dir in (False, True) for form in _FORMS]


def _mutant(tmp_path: Path, name: str, pairs: tuple[tuple[str, str], ...]) -> Path:
    source = SCRIPT.read_text(encoding="utf-8")
    for old, new in pairs:
        assert source.count(old) == 1, f"{name}: {old!r} must occur once"
        source = source.replace(old, new, 1)
    path = tmp_path / "mutants" / name / "carry_build_cache.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")
    # The script imports lib/ from its own folder, so the copy gets the folder beside it.
    shutil.copytree(SCRIPT.parent / "lib", path.parent / "lib", ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True)
    return path


def _call(script: Path, *args: str, cwd: Path | None = None) -> tuple[int, str, str]:
    proc = subprocess.run(
        [sys.executable, str(script), *args], capture_output=True, text=True, encoding="utf-8", cwd=cwd
    )
    return proc.returncode, proc.stdout, proc.stderr


def _error_of(stderr: str) -> str | None:
    try:
        return json.loads(stderr)["error"]
    except (ValueError, KeyError, TypeError):
        return None


def _cargo_target(folder: Path) -> None:
    """A Cargo build folder: its two markers and one build artifact."""
    (folder / "debug" / "deps").mkdir(parents=True)
    (folder / "CACHEDIR.TAG").write_text(_TAG, encoding="utf-8")
    (folder / ".rustc_info.json").write_text('{"rustc_fingerprint": 1}\n', encoding="utf-8")
    (folder / "debug" / "deps" / "libdemo.rlib").write_text("built\n", encoding="utf-8")


def _worktree(root: Path) -> Path:
    """A gate worktree as `git worktree add` leaves it: tracked files and a `.git` file."""
    (root / "src").mkdir(parents=True)
    (root / ".git").write_text("gitdir: elsewhere\n", encoding="utf-8")
    (root / "src" / "main.rs").write_text("fn main() {}\n", encoding="utf-8")
    return root


def _stash_arg(impl: Path, form: str) -> tuple[Path, str, bool]:
    """The stash folder, the `--stash` argument that names it and whether it
    exists before the call, for each wrong path the gate could pass. Every
    call runs from `impl`, which a relative argument is read against."""
    scratch = impl / _SCRATCH
    if form == "scratch-folder":  # the `/gate-build` tail left off
        return scratch, str(scratch), True
    if form == "not-yet-made":
        return scratch / "build-cache", str(scratch / "build-cache"), False
    if form == "trailing-separator":
        return scratch / "build-cache", str(scratch / "build-cache") + os.sep, True
    if form == "case-variant":
        return scratch / "Gate-Build", str(scratch / "Gate-Build"), True
    if form == "relative":
        return scratch / "build-cache", os.path.join(_SCRATCH, "build-cache"), True
    return scratch / "old-gate-build", str(scratch / "old-gate-build"), True  # lookalike


def _refuses_before_moving(script: Path, tmp_path: Path, mode: str, with_dir: bool, form: str) -> bool:
    """Whether `mode` refuses a misnamed stash with exit 2 and the message
    `drop` gives when it refuses the same argument from the same folder,
    printing no result and moving no folder."""
    impl = tmp_path / "impl"
    worktree = _worktree(impl / ".gate-worktree-61-1-sample-story")
    stash, arg, exists = _stash_arg(impl, form)
    (impl / _SCRATCH).mkdir(parents=True, exist_ok=True)
    (impl / _SCRATCH / "sweep.sh").write_text("true\n", encoding="utf-8")
    if mode == "out":
        _cargo_target(worktree / "target")
        if exists:
            stash.mkdir(parents=True, exist_ok=True)
    elif exists:
        stash.mkdir(parents=True, exist_ok=True)
        (stash / ".gitignore").write_text("*\n", encoding="utf-8")
        _cargo_target(stash / "target")  # as a run under the old script left it
    before = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*"))
    code, stdout, stderr = _call(
        script, mode, "--worktree", str(worktree), "--stash", arg, *(("--dir", "target") if with_dir else ()), cwd=impl
    )
    after = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*"))
    if code != 2 or stdout.strip() or after != before:
        return False
    # The message `drop` gives for the same argument from the same folder,
    # once a folder is there for it to refuse.
    stash.mkdir(parents=True, exist_ok=True)
    drop_code, _, drop_err = _call(script, "drop", "--stash", arg, cwd=impl)
    return drop_code == 2 and _error_of(drop_err) is not None and _error_of(stderr) == _error_of(drop_err)


def _carries(script: Path, tmp_path: Path, with_dir: bool, trailing: bool) -> bool:
    """Whether a stash named `gate-build` still carries the build folder out
    and back, and `drop` still takes it."""
    impl = tmp_path / "impl"
    worktree = _worktree(impl / ".gate-worktree-61-1-sample-story")
    _cargo_target(worktree / "target")
    stash = impl / _SCRATCH / "gate-build"
    arg = str(stash) + (os.sep if trailing else "")
    extra = ("--dir", "target") if with_dir else ()
    code, stdout, _ = _call(script, "out", "--worktree", str(worktree), "--stash", arg, *extra)
    if code != 0 or json.loads(stdout)["carried"] != ["target"] or (worktree / "target").exists():
        return False
    shutil.rmtree(worktree)  # `git worktree remove --force`, then `git worktree add`
    _worktree(worktree)
    code, stdout, _ = _call(script, "back", "--worktree", str(worktree), "--stash", arg, *extra)
    if code != 0 or json.loads(stdout)["carried"] != ["target"]:
        return False
    if not (worktree / "target" / "debug" / "deps" / "libdemo.rlib").is_file():
        return False
    _cargo_target(stash / "left")
    code, stdout, _ = _call(script, "drop", "--stash", arg)
    return code == 0 and json.loads(stdout)["cleared"] == ["left"]


# --- the refusal ---------------------------------------------------------------------


@pytest.mark.parametrize(("mode", "with_dir", "form"), _CASES)
def test_out_and_back_refuse_a_misnamed_stash_before_any_folder_moves(tmp_path, mode, with_dir, form):
    assert _refuses_before_moving(SCRIPT, tmp_path, mode, with_dir, form)


def test_the_message_is_drops_own(tmp_path):
    """Spelled out once: the error `out` gives is the one `drop` gives."""
    stash = tmp_path / _SCRATCH
    stash.mkdir()
    worktree = _worktree(tmp_path / "wt")
    _, _, out_err = _call(SCRIPT, "out", "--worktree", str(worktree), "--stash", str(stash))
    _, _, drop_err = _call(SCRIPT, "drop", "--stash", str(stash))
    assert _error_of(out_err) == _error_of(drop_err) == f"the stash must be a folder named gate-build: {stash}"


@pytest.mark.parametrize("mode", ["out", "back"])
def test_a_relative_stash_is_named_as_drop_names_it(tmp_path, mode):
    """Spelled out once: given the same relative `--stash` from the same
    folder, `out` and `back` give the error `drop` gives, naming the absolute
    path, never the argument as typed."""
    (tmp_path / _SCRATCH).mkdir()
    worktree = _worktree(tmp_path / "wt")
    _, _, err = _call(SCRIPT, mode, "--worktree", str(worktree), "--stash", _SCRATCH, cwd=tmp_path)
    _, _, drop_err = _call(SCRIPT, "drop", "--stash", _SCRATCH, cwd=tmp_path)
    prefix = "the stash must be a folder named gate-build: "
    message = _error_of(err)
    assert message is not None and message == _error_of(drop_err) and message.startswith(prefix)
    named = message[len(prefix) :]
    assert os.path.isabs(named) and os.path.samefile(named, tmp_path / _SCRATCH)


@pytest.mark.parametrize(("mode", "with_dir", "form"), _CASES)
def test_the_pre_edit_script_takes_every_misnamed_stash(tmp_path, mode, with_dir, form):
    """The anti-vacuous twin: without the check, no case is refused."""
    script = _mutant(tmp_path, "pre-edit", _MUTANTS["pre-edit"])
    assert not _refuses_before_moving(script, tmp_path / "run", mode, with_dir, form)


def test_every_refusal_mutant_names_the_cases_it_lets_through():
    assert sorted(_LETS_THROUGH) == sorted(_MUTANTS) and all(_LETS_THROUGH.values())
    assert all(case[2] in _FORMS for cases in _LETS_THROUGH.values() for case in cases)


@pytest.mark.parametrize(("name", "mode", "with_dir", "form"), _MUTANT_CASES)
def test_the_refusal_predicate_rejects_a_one_clause_mutant(tmp_path, name, mode, with_dir, form):
    script = _mutant(tmp_path, name, _MUTANTS[name])
    assert not _refuses_before_moving(script, tmp_path / "run", mode, with_dir, form)


def test_the_pre_edit_script_moved_the_folders_into_a_misnamed_stash(tmp_path):
    """The field failure: `out` carried into the scratch folder, wrote its
    `.gitignore` there, and `drop`, when an escalation ran it, refused the
    same path."""
    script = _mutant(tmp_path, "pre-edit", _MUTANTS["pre-edit"])
    worktree = _worktree(tmp_path / "wt")
    _cargo_target(worktree / "target")
    scratch = tmp_path / "impl" / _SCRATCH
    scratch.mkdir(parents=True)
    code, stdout, _ = _call(script, "out", "--worktree", str(worktree), "--stash", str(scratch))
    assert code == 0 and json.loads(stdout)["carried"] == ["target"]
    assert (scratch / ".gitignore").read_text(encoding="utf-8") == "*\n"
    code, _, err = _call(script, "drop", "--stash", str(scratch))
    assert code == 2 and "gate-build" in (_error_of(err) or "")


# --- a stash named gate-build ----------------------------------------------------------


@pytest.mark.parametrize("trailing", [False, True], ids=["plain", "trailing-separator"])
@pytest.mark.parametrize("with_dir", [False, True], ids=["discovered", "dir"])
def test_a_stash_named_gate_build_still_carries(tmp_path, with_dir, trailing):
    assert _carries(SCRIPT, tmp_path, with_dir, trailing)


@pytest.mark.parametrize("name", sorted(_CARRY_MUTANTS))
def test_the_carry_predicate_rejects_a_one_clause_mutant(tmp_path, name):
    script = _mutant(tmp_path, name, _CARRY_MUTANTS[name])
    assert not _carries(script, tmp_path / "run", True, _BREAKS_CARRY_WITH[name])


# --- the script's own words ------------------------------------------------------------

# The docstring's exit-2 list and the STASH_NAME comment as the fix writes
# them, and as the pre-edit script had them.
_EXIT_2_LINES = (
    "`back`, a stash that is a link included), `out` or `back` was given a stash\n"
    "not named `gate-build`, one that does not exist yet included (refused before\n"
    "any folder moves), the stash and the worktree overlap,\n"
)
_PRE_EDIT_EXIT_2_LINE = "`back`, a stash that is a link included), the stash and the worktree overlap,\n"
_EXIT_2 = (
    "`out` or `back` was given a stash not named `{name}`, one that does not exist yet included "
    "(refused before any folder moves)"
)
_COMMENT = (
    "# The folder name the gate gives its stash; `drop` refuses any other, and so\n"
    "# do `out` and `back`, before any folder moves.\n"
)
_PRE_EDIT_COMMENT = "# The folder name the gate gives its stash; `drop` refuses any other.\n"


def _says_out_and_back_check_the_name(source: str) -> bool:
    """Whether the docstring's exit-2 list and the comment on STASH_NAME both
    say `out` and `back` refuse a stash of another name before any folder
    moves, the docstring naming the name the constant holds."""
    name = re.search(r'^STASH_NAME = "([^"]+)"$', source, re.M)
    docstring = re.search(r'^"""(.*?)"""', source, re.S | re.M)
    comment = re.search(r"((?:^#[^\n]*\n)+)STASH_NAME = ", source, re.M)
    if name is None or docstring is None or comment is None:
        return False
    doc = re.sub(r"\s+", " ", docstring.group(1))
    exit_2 = doc[doc.find("and 2 when the call is wrong:") :] if "and 2 when the call is wrong:" in doc else ""
    said = re.sub(r"\s+", " ", comment.group(1).replace("#", ""))
    return (
        _EXIT_2.format(name=name.group(1)) in exit_2
        and "refuses any other, and so do `out` and `back`, before any folder moves." in said
    )


def test_the_docstring_and_the_comment_say_out_and_back_check_the_name():
    assert _says_out_and_back_check_the_name(SCRIPT.read_text(encoding="utf-8"))


def test_the_words_predicate_rejects_the_pre_edit_words():
    source = SCRIPT.read_text(encoding="utf-8")
    assert source.count(_EXIT_2_LINES) == 1 and source.count(_COMMENT) == 1
    pre_edit = source.replace(_EXIT_2_LINES, _PRE_EDIT_EXIT_2_LINE, 1).replace(_COMMENT, _PRE_EDIT_COMMENT, 1)
    assert not _says_out_and_back_check_the_name(pre_edit)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (_COMMENT, _PRE_EDIT_COMMENT),
        (_EXIT_2_LINES, _PRE_EDIT_EXIT_2_LINE),
        ("included), `out` or `back` was given", "included), `out` was given"),
        ("one that does not exist yet included", "one that exists"),
        ("(refused before\nany folder moves)", "(refused at\ncleanup)"),
        ('STASH_NAME = "gate-build"', 'STASH_NAME = "build-cache"'),
        ("# do `out` and `back`, before any folder moves.", "# does `out`, before any folder moves."),
    ],
    ids=[
        "pre-edit-comment",
        "pre-edit-exit-2-list",
        "out-alone",
        "existing-stash-alone",
        "refused-at-cleanup",
        "renamed-constant",
        "comment-out-alone",
    ],
)
def test_the_words_predicate_rejects_a_one_clause_mutant(old, new):
    source = SCRIPT.read_text(encoding="utf-8")
    assert source.count(old) == 1, old
    assert not _says_out_and_back_check_the_name(source.replace(old, new, 1))


# --- the path the gate passes ------------------------------------------------------------


def _gate_stash_has_the_name(gate: str, source: str) -> bool:
    """Whether the `<stash>` path `references/gate.md` gives ends in the
    folder name the script requires, so the gate's own call passes."""
    stash = re.search(r"`<stash>` is `([^`]+)`", gate)
    name = re.search(r'^STASH_NAME = "([^"]+)"$', source, re.M)
    return stash is not None and name is not None and stash.group(1).rstrip("/").rsplit("/", 1)[-1] == name.group(1)


def test_the_stash_gate_md_gives_has_the_name_the_script_requires():
    assert _gate_stash_has_the_name(_GATE.read_text(encoding="utf-8"), SCRIPT.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    ("in_gate", "old", "new"),
    [
        (True, "/.scratch-<story_id>/gate-build`", "/.gate-build-<story_id>`"),
        (True, "/.scratch-<story_id>/gate-build`", "/.scratch-<story_id>`"),
        (False, 'STASH_NAME = "gate-build"', 'STASH_NAME = "build-cache"'),
    ],
    ids=["stash-beside-scratch", "scratch-folder-itself", "renamed-constant"],
)
def test_the_gate_path_predicate_rejects_a_one_clause_mutant(in_gate, old, new):
    gate, source = _GATE.read_text(encoding="utf-8"), SCRIPT.read_text(encoding="utf-8")
    text = gate if in_gate else source
    assert text.count(old) == 1, old
    text = text.replace(old, new, 1)
    assert not _gate_stash_has_the_name(text if in_gate else gate, source if in_gate else text)
