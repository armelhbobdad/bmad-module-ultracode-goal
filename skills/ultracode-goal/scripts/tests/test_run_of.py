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
- `test_a_lost_record_leaves_the_session_with_no_run`: where the record of the
  session's latest run is missing or differs from its launch entry, the session
  has no run, and an earlier one whose record reads is not taken in its place;
  the lost record of an earlier run changes nothing.
- `test_run_of_where_the_chain_is_lost`: with the run-history chain gone,
  unreadable or begun again by a later launch the run records still name their
  sessions, the latest launch by their times, and a record kept under another
  run's name names nobody.
- `test_a_record_the_chain_does_not_know_comes_first`: of two runs of one
  session, the one whose launch the chain holds is the later.
- `test_guard_copy_parity`: the guard's copies of `run_of`, of
  `run_rules_apply` and of every name of the library the two use are the
  library's, statement for statement, and the guard binds none of them again
  but `_run_log`, once, to read each log once in a call.
  Its cases whose ids start with `seeded` change one copy, and the check
  reports it.
- `test_stop_hook_copy_parity`: the same of the Stop hook's copies of `run_of`,
  of `run_ended`, which says whether that run ended for the session, and of
  `_run_log`, which reads the chain, with its own `seeded` cases. `test_budget_stop.py` asks the
  Stop hook itself which session it books a turn in.
- `test_one_membership_rule`: every comparison of a run's session or process,
  and every use of the rule, in the sources UCG ships stands at a known place
  (`source_names.py` reads them); and each script or hook that acts on whose run
  a session is does as the rule says, since it answers for the run's own session
  as for one in no run once the rule names nobody. Its cases whose ids start
  with `seeded` add a comparison of its own to a copy, or have one decide.

Every case of the first ones asks the library and the guard's copy, which must
answer alike (`run_history.py`). Every id, pid and time is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest

from launched_run import _copy_of_scripts, _Pinned, _printed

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


# How the session that asks is known to its two runs: the id each was launched under, in one process, and the id it asks by.
_KNOWN_BY = {
    "by-its-id": (_FIRST[0], _FIRST[0], _FIRST[0]),
    "by-its-process": (_FIRST[0], _FIRST[0], "cleared-sample-session"),
    "by-an-id-the-later-run-alone-holds": (_FIRST[0], _SECOND[0], _SECOND[0]),
}


@pytest.mark.parametrize("known", list(_KNOWN_BY))
@pytest.mark.parametrize("lost", ["missing", "naming-another-segment"])
def test_a_lost_record_leaves_the_session_with_no_run(lost, known, tmp_path, monkeypatch):
    runs, (first, second, asking) = _runs(tmp_path, monkeypatch), _KNOWN_BY[known]
    earlier = runs.launch("2026-01-02T00:00:00Z", session=first, epic="71")
    latest = runs.launch("2026-01-03T00:00:00Z", session=second, epic="61")

    def lose(run: dict) -> None:
        runs.rewrite(run, None if lost == "missing" else dict(run, segment="seg-20260202T000000Z"))

    lose(earlier)
    assert runs.run_of(asking, _FIRST[1]) == latest["run_id"]
    runs.record_file(earlier).write_text(json.dumps(earlier), encoding="utf-8")
    lose(latest)
    assert runs.run_of(asking, _FIRST[1]) is None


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
# The name a hook binds a second time, below its copies: the guard's reading of a log once in a call, which the copies
# call and which calls the copied one (test_run_beside_run.py holds what the guard reads and how often).
_BOUND_AGAIN = {"the guard": ("_run_log",), "the Stop hook": ()}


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
        found, times = copied.get(name, []), 2 if name in _BOUND_AGAIN[hook] else 1
        if len(found) != times:
            problems.append(f"{hook} binds {name} {len(found)} times, not {'twice' if times == 2 else 'once'}")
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
        "    for told in (None, process):\n        launched = ",
        "    for told in (process,):\n        launched = ",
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
    "seeded-a-changed-reading-of-the-chain": (
        "def _run_log(kind: str, common_dir: str | os.PathLike) -> list[dict] | None:\n",
        "def _run_log(kind: str, common_dir: str | os.PathLike) -> list[dict] | None:\n    return None\n",
        ["the guard writes _run_log otherwise than the library"],
    ),
    "seeded-the-reading-of-the-chain-bound-a-third-time": (
        "",
        "\n\ndef _run_log(kind, common_dir):\n    return None\n",
        ["the guard binds _run_log 3 times, not twice"],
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
        "    for told in (None, process):\n        launched = ",
        "    for told in (process,):\n        launched = ",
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


# ---------------------------------------------------------------------------
# One rule
# ---------------------------------------------------------------------------

# What a run record and a launch entry say whose run it is by.
_WHOSE = {"session_id", "pid", "start_time"}
# What gives the pid and the start time of a run's latest process, from its story starts or its launch entry.
_LATEST = {"latest_process", "process_of_another"}
# The rule, and what gives the runs it names: each use of one is told by its name.
_RULE = {"_names_session", "_runs_of", "run_of", "session_run"}
_LIB, _GUARD_FILE, _STOP_FILE = "lib/ucg_records.py", "hooks/guard_pretooluse.py", "hooks/budget_stop.py"

_ITSELF = "the rule itself"
_GOES_ON = "whether a run the rule named goes on for a session that resumed it"
_THE_ENTRYS = "whether a record is the one its launch entry says, which asks nothing of a caller"
_LAUNCHING = "whether an open run's process is the one that launches or declares now, which asks for no session's run"
# Each place that compares what a run says whose it is, with what it does there.
_COMPARED = {
    **{(file, "_names_session"): _ITSELF for file in (_LIB, _GUARD_FILE, _STOP_FILE)},
    **{(file, "launched_record"): _THE_ENTRYS for file in (_LIB, _GUARD_FILE, _STOP_FILE)},
    **{(file, "run_ended"): _GOES_ON for file in (_LIB, _STOP_FILE)},
    (_GUARD_FILE, "_open_run"): _GOES_ON,
    (_LIB, "_differences"): _THE_ENTRYS,
    ("run_launch.py", "_gone_runs"): _LAUNCHING,
    (_LIB, "process_of_another"): _LAUNCHING,
}
# Each place that uses the rule, and what it uses.
_USED = {
    *((file, "run_of", name) for file in (_LIB, _GUARD_FILE, _STOP_FILE) for name in ("_names_session", "_runs_of")),
    *((file, "_runs_of", "_names_session") for file in (_LIB, _GUARD_FILE, _STOP_FILE)),
    (_LIB, "run_rules_apply", "_runs_of"),
    (_LIB, "current_story", "run_of"),
    (_LIB, "session_run", "_names_session"),
    (_LIB, "session_run", "run_of"),
    (_LIB, "started_run", "_names_session"),
    (_GUARD_FILE, "run_rules_apply", "_runs_of"),
    (_GUARD_FILE, "_headless_run", "_names_session"),
    (_GUARD_FILE, "_open_run", "run_of"),
    (_GUARD_FILE, "_calling_run", "run_of"),
    (_STOP_FILE, "_in_open_run", "_names_session"),
    (_STOP_FILE, "_in_open_run", "run_of"),
    ("lib/boundary.py", "_refuse_another_run_in_mid_story", "_names_session"),
    ("preflight_check.py", "_assert_run_record", "session_run"),
    ("preflight_check.py", "_closed_run_line", "run_of"),
    ("preflight_check.py", "_open_run_of", "run_of"),
    ("preflight_check.py", "_run_to_record", "run_of"),
    ("preflight_check.py", "_run_to_record", "session_run"),
    ("remediation_commit.py", "_story_started", "_names_session"),
    ("run_launch.py", "_end", "run_of"),
    ("run_launch.py", "_named_headless", "_names_session"),
}


def _takes_out(sources, node: ast.AST, place) -> bool:
    """Whether `node` takes what a run says whose it is out of it: a subscript, a call given one of the three keys, or the
    call that gives the run's latest process. A key taken from another function, or written another way than as a text, is
    not seen."""
    if isinstance(node, ast.Subscript):
        return bool(sources.texts(node.slice, place) & _WHOSE)
    if not isinstance(node, ast.Call):
        return False
    called = getattr(node.func, "attr", getattr(node.func, "id", None))
    return called in _LATEST or any(sources.texts(argument, place) & _WHOSE for argument in node.args)


def _of_a_run(sources, side: ast.AST, place) -> bool:
    """Whether a side of a comparison holds such a value, or a name bound to one."""
    for part in ast.walk(side):
        if _takes_out(sources, part, place):
            return True
        if isinstance(part, ast.Name):
            for value, _element, where in sources._held(part.id, place):
                held = value.elts if isinstance(value, (ast.Tuple, ast.List)) else [value]
                if any(_takes_out(sources, one, where) for one in held):
                    return True
    return False


def _membership_problems(scripts: Path) -> list[str]:
    """Each place of the sources under `scripts` that compares a run's session or process, or uses the rule, and is on
    neither list, and each one on a list that does so no more.

    It sees a comparison written with an operator, `==`, `!=`, `in` or `not in`, of a value taken as `_takes_out` says. It
    does not see one made another way: by a function such as `operator.eq`, a look-up in a dict or a set keyed by the
    session, a set operation, or a `match` statement."""
    import source_names

    sources, compared, used = source_names.Sources(scripts), set(), set()
    for node, place in sources.expressions():
        name = getattr(node, "attr", getattr(node, "id", None))
        if name in _RULE:
            used.add((place.file, place.name, name))
        if isinstance(node, ast.Compare) and any(isinstance(one, (ast.Eq, ast.NotEq, ast.In, ast.NotIn)) for one in node.ops):
            if any(_of_a_run(sources, side, place) for side in (node.left, *node.comparators)):
                compared.add((place.file, place.name))
    told = [f"{file}: {function} compares by itself" for file, function in compared - _COMPARED.keys()]
    told += [f"{file}: {function} compares no more" for file, function in _COMPARED.keys() - compared]
    told += [f"{file}: {function} uses {name}" for file, function, name in used - _USED]
    return sorted([*told, *(f"{file}: {function} uses {name} no more" for file, function, name in _USED - used)])


_PLAIN_FUNCTION = "def _sample(run, session_id, claude):\n    return {}\n"
# Each comparison a copy of the kernel is given: the file, its text, and what the scan says of the place.
_SEEDED_SITES = {
    "a-comparison-spelled-out": ("run_launch.py", _PLAIN_FUNCTION.format('run.get("session_id") == session_id'), "compares by itself"),
    "the-pid-and-the-start-time-alone": (
        "remediation_commit.py",
        _PLAIN_FUNCTION.format('(run["pid"], run["start_time"]) == (claude.pid, claude.start_time)'),
        "compares by itself",
    ),
    "the-latest-process-of-a-run": (
        "status_render.py",
        _PLAIN_FUNCTION.format("ucg_records.latest_process(session_id, run) == (claude.pid, claude.start_time)"),
        "compares by itself",
    ),
    "keys-that-come-from-variables": (
        "preflight_check.py",
        '_SAMPLE_KEYS = ("pid", "start_" + "time")\n\n\n' + _PLAIN_FUNCTION.format("all(run[key] == getattr(claude, key) for key in _SAMPLE_KEYS)"),
        "compares by itself",
    ),
    "a-value-taken-out-first": (
        "lib/boundary.py",
        "def _sample(run, session_id):\n    held = run.get('session_id')\n    return held != session_id\n",
        "compares by itself",
    ),
    "a-set-of-ids": ("gate_eval.py", _PLAIN_FUNCTION.format('session_id in {one["session_id"] for one in run}'), "compares by itself"),
    "a-comparison-in-a-hook": (_GUARD_FILE, _PLAIN_FUNCTION.format('hash(run["session_id"]) == hash(session_id)'), "compares by itself"),
    "the-rule-at-another-place": ("status_render.py", _PLAIN_FUNCTION.format("ucg_records.run_of(run, session_id, claude)"), "uses run_of"),
    "the-rule-under-another-name": (
        "status_render.py",
        "def _sample(run, session_id, claude):\n    asked = ucg_records._names_session\n    return asked(run, session_id, claude)\n",
        "uses _names_session",
    ),
}

_IN_THE_RUN, _IN_NO_RUN = "sample-session", "a-session-in-no-run"
_IMPL = Path("_bmad-output") / "implementation-artifacts"
# What the run rules answer in the library and in the guard's copy, for a session in a process no run names.
_ASKS_THE_RUN_RULES = """\
import importlib.util
import sys

scripts, common_dir, session = sys.argv[1:4]
sys.path.insert(0, scripts)
from lib import ucg_records

spec = importlib.util.spec_from_file_location("sample_guard", f"{scripts}/hooks/guard_pretooluse.py")
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)
process = ucg_records.Process(4242, 1, "claude", 7001)
print([held.run_rules_apply(common_dir, {"session_id": session}, process) for held in (ucg_records, guard)])
"""


def _run_rules(pinned: _Pinned, session: str) -> object:
    given = [sys.executable, "-c", _ASKS_THE_RUN_RULES, str(pinned.script.parent), str(pinned.repo / ".git"), session]
    done = subprocess.run(given, env=pinned.env, capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def _turn_count(pinned: _Pinned, session: str) -> object:
    """Whether the armed Stop hook counts a turn of the current story at a Stop of `session`."""
    folder, counter = pinned.repo / _IMPL, pinned.repo / _IMPL / ".budget-61-1-sample-story.json"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ".current-story").write_text("61-1-sample-story\n", encoding="utf-8")
    settings = json.loads((pinned.repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
    [command] = [item["command"] for group in settings["hooks"]["Stop"] for item in group["hooks"]]
    event = {"hook_event_name": "Stop", "session_id": session, "cwd": str(pinned.repo)}
    given = ["/bin/sh", "-c", command]
    done = subprocess.run(given, input=json.dumps(event), cwd=pinned.repo, env=pinned.env, capture_output=True, text=True, timeout=120)
    assert "Traceback" not in done.stderr, done.stderr
    counted = counter.exists()
    counter.unlink(missing_ok=True)
    return counted


def _refusal(pinned: _Pinned, session: str) -> object:
    """Whether the armed guard refuses `session` the script that records an operator's decision."""
    words = [str(pinned.script.with_name("resolve_write.py")), "--kind", "red-close", "--answer-file", "/sample/answer.txt"]
    done = pinned.session(pinned.guard(words, session_id=session)).done
    assert (done.returncode, "refusing this Bash command" in done.stderr) in ((0, False), (2, True)), (done.returncode, done.stderr)
    return done.returncode


def _story_start(pinned: _Pinned, session: str) -> dict:
    named = ["--project-root", str(pinned.repo), "--impl-artifacts", str(pinned.repo / _IMPL)]
    words = [str(pinned.script.with_name("preflight_check.py")), *named, "--assert-armed", "--story", "61-1-sample-story"]
    done = pinned.session(pinned.call(words, session_id=session)).done
    return json.loads(done.stdout)


def _mods_red(pinned: _Pinned, session: str) -> object:
    """Whether a story start of `session` finds the mod in that session's own mods folder."""
    folder = Path(pinned.env["CLAUDE_CONFIG_DIR"]) / "dev-mods" / session
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "sample-mod").touch()
    checks = _story_start(pinned, session)["checks"]
    assert "session_mods" in checks, "the manifest holds no session_mods"
    return checks["session_mods"]["ok"], checks["session_mods"]["found"] != []


def _run_end(pinned: _Pinned, session: str) -> object:
    """Whether `--end` ends a run for `session`."""
    done = pinned.launched(pinned.call([str(pinned.script), "--end"], session_id=session)).done
    [printed] = _printed(done.stdout)
    return printed["ended"] is not None


# The first of each hook's and script's own lines that asks the rule, and what compares by itself in its place.
_ONE_OF = 'next((run for run in ({runs}) if run and run["session_id"] == {given}.get("session_id")), None)'
_READ_THEM = "read_run_record(common_dir, run_id) for run_id in _run_ids(common_dir)"
# What acts on whose run a session is: how it is asked, whether its run is a headless one and has a story started, and
# the change to a copy that has it compare by itself.
_DECIDERS = {
    "the-run-rules": (
        _run_rules,
        "attended",
        False,
        (
            _LIB,
            '    session_id = hook_input.get("session_id")\n    if process is None or not isinstance(session_id, str) or not session_id:\n',
            '    session_id = hook_input.get("session_id")\n    runs += [run for run in still_open if run["session_id"] == session_id]\n'
            "    if process is None or not isinstance(session_id, str) or not session_id:\n",
        ),
    ),
    "the-turn-count-of-the-stop-hook": (
        _turn_count,
        "attended",
        False,
        (_STOP_FILE, "    run = run_of(common_dir, event, process)\n", f"    run = {_ONE_OF.format(runs=_READ_THEM, given='event')}\n"),
    ),
    "the-refusal-of-an-attended-step-in-a-headless-run": (
        _refusal,
        "headless",
        False,
        (
            _GUARD_FILE,
            "        if _names_session(run, hook_input, process):\n            return run\n",
            '        if run["session_id"] == hook_input.get("session_id"):\n            return run\n',
        ),
    ),
    "the-refusal-of-an-attended-step-in-mid-story": (
        _refusal,
        "attended",
        True,
        (
            _GUARD_FILE,
            '    run, chain = run_of(common_dir, hook_input, process), _run_log("run-history", common_dir)\n',
            f'    run, chain = {_ONE_OF.format(runs=_READ_THEM, given="hook_input")}, _run_log("run-history", common_dir)\n',
        ),
    ),
    "the-red-of-a-session-mod": (
        _mods_red,
        "attended",
        False,
        (
            "preflight_check.py",
            "    run = ucg_records.run_of(call.common_dir, session, call.claude)\n",
            f"    run = {_ONE_OF.format(runs='ucg_records.run_records(call.common_dir)', given='session')}\n",
        ),
    ),
    "the-end-of-a-run": (
        _run_end,
        "attended",
        False,
        (
            "run_launch.py",
            "        run = ucg_records.run_of(common_dir, session, walk.ancestor)\n",
            f"        run = {_ONE_OF.format(runs='ucg_records.run_records(common_dir)', given='session')}\n",
        ),
    ),
}


def _with_no_rule(root: Path, change: tuple[str, str, str] | None = None) -> Path:
    """A copy of the scripts under `root` whose rule names no session, in the library and in each hook's copy, with
    `change`, a file, a text of it and what stands in its place, made too."""
    scripts = _copy_of_scripts(root)
    for file in (_LIB, _GUARD_FILE, _STOP_FILE):
        source = scripts / file
        text = source.read_text(encoding="utf-8")
        [function] = [node for node in ast.parse(text).body if getattr(node, "name", None) == "_names_session"]
        lines = text.splitlines(keepends=True)
        # After the docstring, its first statement.
        lines.insert(function.body[0].end_lineno, "    return False\n")
        source.write_text("".join(lines), encoding="utf-8")
    if change is not None:
        file, old, new = change
        text = (scripts / file).read_text(encoding="utf-8")
        assert text.count(old) == 1, f"{file} holds {old!r} {text.count(old)} times, not once"
        (scripts / file).write_text(text.replace(old, new), encoding="utf-8")
    return scripts


def _asked(name: str, fixture, tmp_path: Path, scripts: Path, *sessions: str) -> list[object]:
    """What the decider `name` of the kernel `scripts` answers for each of `sessions`, one run of `_IN_THE_RUN` open."""
    ask, mode, started, _change = _DECIDERS[name]
    pinned = _Pinned(fixture, tmp_path, scripts, values={"implementation_artifacts": str(fixture.repo / _IMPL)})
    pinned.launched(pinned.call(pinned.words(mode=mode)))
    if started:
        # On the record under the run's id, whatever the rule of `scripts` says of the session.
        _story_start(pinned, _IN_THE_RUN)
        tip = pinned.state_root / "tip" / f"{pinned.segment}.jsonl"
        [run] = pinned.records().values()
        entries = [json.loads(line) for line in tip.read_text(encoding="utf-8").splitlines()]
        named = [{**entry, "run_id": run["run_id"]} if "run_id" in entry else entry for entry in entries]
        tip.write_text("".join(json.dumps(entry) + "\n" for entry in named), encoding="utf-8")
    return [ask(pinned, session) for session in sessions]


def _decider_problems(name: str, launch_repository_under, tmp_path: Path, change: tuple[str, str, str] | None = None) -> list[str]:
    """How the decider `name` answers otherwise than by the rule: the same in a run and in none, or, once the rule names
    nobody, otherwise for the run's own session than for one in no run."""
    outside, inside = _asked(name, launch_repository_under("sample-shipped"), tmp_path, _SCRIPTS, _IN_NO_RUN, _IN_THE_RUN)
    [unruled] = _asked(name, launch_repository_under("sample-copy"), tmp_path, _with_no_rule(tmp_path / "sample-kernel", change), _IN_THE_RUN)
    problems = [f"{name}: it answers {inside!r} in a run and in none"] if inside == outside else []
    return [*problems, *([f"{name}: with no rule it still answers {unruled!r}, not {outside!r}"] if unruled != outside else [])]


_SCAN = "the-comparisons-and-the-uses-of-the-shipped-sources"


@pytest.mark.parametrize(
    "case",
    [_SCAN, *_DECIDERS, *(f"seeded-{name}" for name in _SEEDED_SITES), *(f"seeded-{name}-by-a-comparison-of-its-own" for name in _DECIDERS)],
)
def test_one_membership_rule(case, tmp_path, launch_repository_under):
    if case == _SCAN:
        assert _membership_problems(_SCRIPTS) == []
        return
    if case in _DECIDERS:
        assert _decider_problems(case, launch_repository_under, tmp_path) == []
        return
    name = case.removeprefix("seeded-")
    if name in _SEEDED_SITES:
        file, added, said = _SEEDED_SITES[name]
        scripts = _copy_of_scripts(tmp_path)
        with open(scripts / file, "a", encoding="utf-8") as source:
            source.write(f"\n\n{added}")
        # What the scan says of the copy beside what it says of the shipped sources.
        assert set(_membership_problems(scripts)) - set(_membership_problems(_SCRIPTS)) == {f"{file}: _sample {said}"}
        return
    name = name.removesuffix("-by-a-comparison-of-its-own")
    [problem] = _decider_problems(name, launch_repository_under, tmp_path, _DECIDERS[name][3])
    assert problem.startswith(f"{name}: with no rule it still answers "), problem
