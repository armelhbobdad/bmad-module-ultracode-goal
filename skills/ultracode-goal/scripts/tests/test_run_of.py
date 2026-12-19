#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the one rule that says which session belongs to which run: `run_of`, in `lib/ucg_records.py` and in the
copies of it the guard and the Stop hook hold.

A run's record names the session that launched it and that session's `claude`
process, by its pid and its start time. A session belongs to the run when its
id is the one recorded, or its process is.

- `test_membership_by_id_or_process`: with two runs on record, each session
  that shares its id or its process with one of them belongs to that one, and
  no other does: not by a pid or a start time alone, and not by an id that is
  missing, empty or no text.
- `test_clear_keeps_membership`: both hook inputs the record of the `/clear`
  probe holds, before and after `/clear`, belong to the run launched before it.
- `test_resume_keeps_membership`: the run's session, resumed under another
  process, belongs to it, and another session under that process does not.
- `test_a_clear_after_a_resume_leaves_the_run`: `/clear` in the process that
  resumed the session gives it another id, and the run rules leave it.
- `test_run_of_after_the_end_and_the_close`: the run's end and the close of its
  Epic change nothing of that, by the id and by the process alike.
- `test_one_of_several_runs`: of several runs that name one session, the latest
  launched counts, one that holds its id before one that holds its process.
- `test_a_lost_record_names_no_session`: a record that is missing or differs
  from its launch entry names nobody, and an earlier run of the session counts.
- `test_run_of_where_the_chain_is_lost`: with the run-history chain gone,
  unreadable or begun again by a later launch the run records still name their
  sessions, the latest launch by their times, and a record kept under another
  run's name names nobody.
- `test_a_record_the_chain_does_not_know_comes_first`: of two runs of one
  session, the one whose launch the chain holds is the later.
- `test_guard_copy_parity`: the guard's copies of `run_of`, of
  `run_rules_apply` and of every name of the library the two use are the
  library's, statement for statement, and the guard binds none of them again.
  Its cases whose ids start with `seeded` change one copy, and the check
  reports it.
- `test_stop_hook_copy_parity`: the same of the Stop hook's copies of `run_of`,
  of `run_ended`, which says whether that run ended for the session, and of
  `_run_log`, which reads the chain, with its own `seeded` cases. `test_budget_stop.py` asks the
  Stop hook itself which session it books a turn in.

Every case asks the library and the guard's copy, which must answer alike
(`run_history.py`). Every id, pid and time is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
_SCRIPTS = _TESTS.parent
_LIBRARY = _SCRIPTS / "lib" / "ucg_records.py"
_GUARD = _SCRIPTS / "hooks" / "guard_pretooluse.py"
_STOP_HOOK = _SCRIPTS / "hooks" / "budget_stop.py"
_CLEAR_RECORD = _TESTS / "fixtures" / "probes" / "claude-pid-across-clear.json"


def _runs(tmp_path: Path, monkeypatch):
    """A repository with no run yet, its state root under `tmp_path`."""
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "sample-state"))
    if str(_TESTS) not in sys.path:
        sys.path.insert(0, str(_TESTS))
    import run_history

    return run_history.Runs(tmp_path)


# ---------------------------------------------------------------------------
# The rule
# ---------------------------------------------------------------------------

# The session and the process of the two runs on record.
_FIRST = ("sample-session", (4242, 7001))
_SECOND = ("second-sample-session", (4343, 7002))
_ELSEWHERE = (5151, 9001)
# Each session that asks, its process (None where it cannot be told), and which of the two runs is its own.
_SESSIONS = {
    "the-first-runs-session": (*_FIRST, "first"),
    "the-second-runs-session": (*_SECOND, "second"),
    "the-first-runs-id-in-another-process": (_FIRST[0], _ELSEWHERE, "first"),
    "the-second-runs-id-in-another-process": (_SECOND[0], _ELSEWHERE, "second"),
    "the-first-runs-process-under-another-id": ("another-sample-session", _FIRST[1], "first"),
    "the-second-runs-process-under-another-id": ("another-sample-session", _SECOND[1], "second"),
    "the-first-runs-id-with-no-process-told": (_FIRST[0], None, "first"),
    "the-second-runs-process-with-no-id": (None, _SECOND[1], "second"),
    "another-session-in-another-process": ("another-sample-session", _ELSEWHERE, None),
    "another-session-under-the-pid-used-again": ("another-sample-session", (_FIRST[1][0], 9001), None),
    "another-session-of-the-same-start-time": ("another-sample-session", (5151, _FIRST[1][1]), None),
    "another-session-with-no-process-told": ("another-sample-session", None, None),
    "no-session-id": (None, _ELSEWHERE, None),
    "an-empty-session-id": ("", _ELSEWHERE, None),
    "a-session-id-that-is-no-text": ([_FIRST[0]], _ELSEWHERE, None),
}


@pytest.mark.parametrize("case", list(_SESSIONS))
def test_membership_by_id_or_process(case, tmp_path, monkeypatch):
    runs = _runs(tmp_path, monkeypatch)
    launched = {
        "first": runs.launch("2026-01-02T00:00:00Z", session=_FIRST[0], process=_FIRST[1], epic="61"),
        "second": runs.launch("2026-01-03T00:00:00Z", session=_SECOND[0], process=_SECOND[1], epic="71"),
    }
    session, process, own = _SESSIONS[case]
    assert runs.run_of(session, process) == (launched[own]["run_id"] if own else None)


@pytest.mark.parametrize("asked", ["before_clear", "after_clear"])
def test_clear_keeps_membership(asked, tmp_path, monkeypatch):
    probe = json.loads(_CLEAR_RECORD.read_text(encoding="utf-8"))
    # The clear gave the session another id, and nothing of the rule's first half holds for it any more.
    assert probe["before_clear"]["session_id"] != probe["after_clear"]["session_id"]

    def asking(side: dict) -> tuple[str, tuple[int, int]]:
        return side["session_id"], (int(side["claude_pid"]), side["claude_start_time"])

    runs = _runs(tmp_path, monkeypatch)
    session, process = asking(probe["before_clear"])
    run = runs.launch("2026-01-02T00:00:00Z", session=session, process=process)
    runs.launch("2026-01-03T00:00:00Z", session=_SECOND[0], process=_SECOND[1], epic="71")
    assert runs.run_of(*asking(probe[asked])) == run["run_id"]


@pytest.mark.parametrize("ended", [False, True], ids=["an-open-run", "a-run-closed-as-gone"])
def test_resume_keeps_membership(ended, tmp_path, monkeypatch):
    runs = _runs(tmp_path, monkeypatch)
    run = runs.launch("2026-01-02T00:00:00Z")
    runs.launch("2026-01-03T00:00:00Z", session=_SECOND[0], process=_SECOND[1], epic="71")
    if ended:
        runs.end(run, "session-gone")
    # The recorded id, under the process that resumed the session.
    assert runs.run_of(run["session_id"], _ELSEWHERE) == run["run_id"]
    assert runs.run_of("another-sample-session", _ELSEWHERE) is None


def test_a_clear_after_a_resume_leaves_the_run(tmp_path, monkeypatch):
    runs = _runs(tmp_path, monkeypatch)
    run = runs.launch("2026-01-02T00:00:00Z")
    resumed, cleared = (run["session_id"], _ELSEWHERE), ("cleared-sample-session", _ELSEWHERE)
    assert (runs.run_of(*resumed), runs.rules(*resumed)) == (run["run_id"], True)
    assert (runs.run_of(*cleared), runs.rules(*cleared)) == (None, False)


@pytest.mark.parametrize("named", ["by-its-id", "by-its-process"])
def test_run_of_after_the_end_and_the_close(named, tmp_path, monkeypatch):
    runs = _runs(tmp_path, monkeypatch)
    asking = (_FIRST[0], _ELSEWHERE) if named == "by-its-id" else ("another-sample-session", _FIRST[1])
    run = runs.launch("2026-01-02T00:00:00Z", epic="61")
    runs.launch("2026-01-03T00:00:00Z", session=_SECOND[0], process=_SECOND[1], epic="71")
    assert runs.run_of(*asking) == run["run_id"]
    runs.end(run)
    assert runs.run_of(*asking) == run["run_id"]
    runs.close("61", "2026-01-04T00:00:00Z")
    assert runs.run_of(*asking) == run["run_id"]


# ---------------------------------------------------------------------------
# Several runs, and records that do not read
# ---------------------------------------------------------------------------

# The session that asks, when one launched a run and, in the same process under another id, a later one; and its run.
_TWO_IDS = {
    "the-first-id-which-the-earlier-run-holds": (_FIRST[0], "earlier"),
    "the-second-id-which-the-later-run-holds": (_SECOND[0], "later"),
    "a-third-id-which-no-run-holds": ("third-sample-session", "later"),
}


@pytest.mark.parametrize("case", ["launched-twice", "launched-twice-in-one-second", *_TWO_IDS])
def test_one_of_several_runs(case, tmp_path, monkeypatch):
    runs = _runs(tmp_path, monkeypatch)
    if case in _TWO_IDS:
        launched = {
            "earlier": runs.launch("2026-01-02T00:00:00Z", epic="71"),
            "later": runs.launch("2026-01-03T00:00:00Z", session=_SECOND[0], epic="61"),
        }
        session, own = _TWO_IDS[case]
        assert runs.run_of(session, _FIRST[1]) == launched[own]["run_id"]
        return
    # The Epics' ids put the later run's name first, so no order of names gives it.
    runs.launch("2026-01-02T00:00:00Z", epic="71")
    later = "2026-01-02T00:00:00Z" if case.endswith("second") else "2026-01-03T00:00:00Z"
    latest = runs.launch(later, epic="61")
    assert runs.run_of(*_FIRST) == latest["run_id"]


@pytest.mark.parametrize("lost", ["missing", "naming-another-segment"])
def test_a_lost_record_names_no_session(lost, tmp_path, monkeypatch):
    runs = _runs(tmp_path, monkeypatch)
    earlier = runs.launch("2026-01-02T00:00:00Z", epic="71")
    latest = runs.launch("2026-01-03T00:00:00Z")
    assert runs.run_of(*_FIRST) == latest["run_id"]
    changed = None if lost == "missing" else dict(latest, segment="seg-20260202T000000Z")
    runs.rewrite(latest, changed)
    assert runs.run_of(*_FIRST) == earlier["run_id"]
    runs.rewrite(earlier, changed and dict(earlier, segment="seg-20260202T000000Z"))
    assert runs.run_of(*_FIRST) is None


@pytest.mark.parametrize("chain", ["missing", "unreadable", "begun-again-by-a-later-launch"])
def test_run_of_where_the_chain_is_lost(chain, tmp_path, monkeypatch):
    runs = _runs(tmp_path, monkeypatch)
    earlier = runs.launch("2026-01-02T00:00:00Z", epic="71")
    latest = runs.launch("2026-01-03T00:00:00Z", epic="61")
    other = runs.launch("2026-01-04T00:00:00Z", session=_SECOND[0], process=_SECOND[1], epic="51")
    if chain == "unreadable":
        runs.chain_file.write_text('sample\n{"schema": 1}\n', encoding="utf-8")
    else:
        runs.chain_file.unlink()
    if chain == "begun-again-by-a-later-launch":
        # The one launch the chain holds, of a session of its own.
        runs.launch("2026-01-05T00:00:00Z", session="third-sample-session", process=(4444, 7003), epic="41")
    assert runs.run_of(*_FIRST) == latest["run_id"]
    assert runs.run_of(*_SECOND) == other["run_id"]
    assert runs.run_of("another-sample-session", _ELSEWHERE) is None
    # The earlier run's record in the latest one's place is no record of that run.
    runs.rewrite(latest, earlier)
    runs.record_file(earlier).unlink()
    assert runs.run_of(*_FIRST) is None


def test_a_record_the_chain_does_not_know_comes_first(tmp_path, monkeypatch):
    runs = _runs(tmp_path, monkeypatch)
    runs.launch("2026-01-02T00:00:00Z", epic="71")
    runs.chain_file.unlink()
    latest = runs.launch("2026-01-03T00:00:00Z", epic="61")
    assert runs.run_of(*_FIRST) == latest["run_id"]


# ---------------------------------------------------------------------------
# The hooks' copies
# ---------------------------------------------------------------------------

# What each hook takes from the library for the rule, by the name a problem gives the hook.
_PREDICATES = {"the guard": ("run_of", "run_rules_apply"), "the Stop hook": ("run_of", "run_ended", "_run_log")}
# The one name they use whose text differs: the library hands its call on to lib/record_io.py's reader, and each hook
# holds that reader itself, line for line, between fences of its own.
_READER = "log_entries"


def _bindings(source: str) -> dict[str, list[ast.stmt]]:
    """Every top-level statement of `source` that binds a name, by that name."""
    bound: dict[str, list[ast.stmt]] = {}
    for node in ast.parse(source).body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            names = [node.name]
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names = [target.id for target in targets if isinstance(target, ast.Name)]
        else:
            names = []
        for name in names:
            bound.setdefault(name, []).append(node)
    return bound


def _used(names: tuple[str, ...], bound: dict[str, list[ast.stmt]]) -> list[str]:
    """`names`, and every name of `bound` the statements that bind them use, at any depth."""
    found: list[str] = []
    pending = list(names)
    while pending:
        name = pending.pop()
        if name in found or name not in bound:
            continue
        found.append(name)
        pending += [node.id for statement in bound[name] for node in ast.walk(statement) if isinstance(node, ast.Name)]
    return sorted(found)


def _text(source_lines: list[str], node: ast.stmt) -> str:
    """The lines a top-level statement stands on."""
    return "\n".join(source_lines[node.lineno - 1 : node.end_lineno])


def _copy_problems(hook: str, source: str, library: str) -> list[str]:
    """How `source`, the text of `hook`, differs from the library in what it takes from it, and in every name that uses."""
    own, copied = _bindings(library), _bindings(source)
    library_lines, hook_lines = library.split("\n"), source.split("\n")
    problems = [f"the library binds no {name}" for name in _PREDICATES[hook] if name not in own]
    for name in _used(_PREDICATES[hook], own):
        found = copied.get(name, [])
        if len(found) != 1:
            problems.append(f"{hook} binds {name} {len(found)} times, not once")
        elif name != _READER and _text(hook_lines, found[0]) != _text(library_lines, own[name][0]):
            problems.append(f"{hook} writes {name} otherwise than the library")
    return problems


def _seeded_problems(hook: str, file: Path, change: tuple[str, str], library: str, tmp_path: Path) -> list[str]:
    """The problems of a copy of `file` in `tmp_path` with `change` made in it; an empty text stands for the file's end."""
    source, (old, new) = file.read_text(encoding="utf-8"), change
    assert old == "" or source.count(old) == 1, f"{hook} holds {old!r} {source.count(old)} times, not once"
    copy = tmp_path / file.name
    copy.write_text(source.replace(old, new) if old else source + new, encoding="utf-8")
    return _copy_problems(hook, copy.read_text(encoding="utf-8"), library)


# Each change to the guard: a text of it, what it becomes, and what the check says.
_SEEDED_COPIES = {
    "seeded-a-changed-membership-rule": (
        "    return (by_id or runs or [None])[-1]\n",
        "    return (runs or [None])[-1]\n",
        ["the guard writes run_of otherwise than the library"],
    ),
    "seeded-a-changed-window": (
        "    if None in still_open:\n        return True\n",
        "",
        ["the guard writes run_rules_apply otherwise than the library"],
    ),
    "seeded-a-changed-constant": (
        'RUN_END_ENTRY = "run-end"\n',
        'RUN_END_ENTRY = "run-launch"\n',
        ["the guard writes RUN_END_ENTRY otherwise than the library"],
    ),
    "seeded-a-function-left-out": (
        "def run_rules_apply(",
        "def _sample_rules_apply(",
        ["the guard binds run_rules_apply 0 times, not once"],
    ),
    "seeded-a-name-bound-again": (
        "",
        "\n\ndef _written_at(record):\n    return None\n",
        ["the guard binds _written_at 2 times, not once"],
    ),
}


@pytest.mark.parametrize("case", ["the-guard", *_SEEDED_COPIES])
def test_guard_copy_parity(case, tmp_path):
    library = _LIBRARY.read_text(encoding="utf-8")
    if case == "the-guard":
        assert _copy_problems("the guard", _GUARD.read_text(encoding="utf-8"), library) == []
        # The check follows the names the two use: it is not passing on the two alone.
        used = _used(_PREDICATES["the guard"], _bindings(library))
        assert {"read_run_record", "record_path", "state_root", _READER} <= set(used)
        return
    old, new, expected = _SEEDED_COPIES[case]
    assert _seeded_problems("the guard", _GUARD, (old, new), library, tmp_path) == expected


# The same of the Stop hook.
_SEEDED_STOP_HOOKS = {
    "seeded-a-changed-membership-rule": (
        "    return (by_id or runs or [None])[-1]\n",
        "    return (runs or [None])[-1]\n",
        ["the Stop hook writes run_of otherwise than the library"],
    ),
    "seeded-a-changed-reading-of-the-chain": (
        "def _run_log(kind: str, common_dir: str | os.PathLike) -> list[dict] | None:\n",
        "def _run_log(kind: str, common_dir: str | os.PathLike) -> list[dict] | None:\n    return None\n",
        ["the Stop hook writes _run_log otherwise than the library"],
    ),
    "seeded-a-changed-constant": (
        'RUN_END_ENTRY = "run-end"\n',
        'RUN_END_ENTRY = "run-launch"\n',
        ["the Stop hook writes RUN_END_ENTRY otherwise than the library"],
    ),
    "seeded-a-function-left-out": (
        "def _launches(",
        "def _sample_launches(",
        ["the Stop hook binds _launches 0 times, not once"],
    ),
    "seeded-a-name-bound-again": (
        "",
        "\n\ndef _written_at(record):\n    return None\n",
        ["the Stop hook binds _written_at 2 times, not once"],
    ),
}


@pytest.mark.parametrize("case", ["the-stop-hook", *_SEEDED_STOP_HOOKS])
def test_stop_hook_copy_parity(case, tmp_path):
    library = _LIBRARY.read_text(encoding="utf-8")
    if case == "the-stop-hook":
        assert _copy_problems("the Stop hook", _STOP_HOOK.read_text(encoding="utf-8"), library) == []
        used = _used(_PREDICATES["the Stop hook"], _bindings(library))
        assert {"read_run_record", "record_path", "state_root", _READER} <= set(used)
        return
    old, new, expected = _SEEDED_STOP_HOOKS[case]
    assert _seeded_problems("the Stop hook", _STOP_HOOK, (old, new), library, tmp_path) == expected
