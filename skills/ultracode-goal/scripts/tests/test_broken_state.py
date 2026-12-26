#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the broken-state ruling: the step of `resolve_write.py` that records the operator's ruling on a pin the
pin library reads as broken, the launch that consumes it, and the refusals that name it.

The operator names the pin-history copy whose opt-in set stands, once the step
has shown what each of the four files of the pin holds. The next segment launch
writes a new pin, keeps each old history copy it would write over under a dated
name and starts both afresh from that set.

- `test_ruling_shows_witnesses`: a call that names no copy is refused with the
  four files, and the recorded entry holds them.
- `test_ruling_names_standing_copy` and `test_a_copy_that_cannot_stand`: which
  copy can be named, and what its set is.
- `test_ruling_prints_old_root` and `test_ruling_writes_only_step_log_entry`: the
  state root a moved or a copied folder left behind, and the one line the step
  writes.
- `test_launch_consumes_ruling`, `test_old_copies_kept_dated`,
  `test_copies_started_afresh`, `test_entry_names_its_ruling` and
  `test_state_after_launch`: what the launch that consumes the entry writes.
- `test_ruling_admitted_without_start_path` and `test_ruling_admitted_twin`: the
  calls the guard lets through where no segment record holds a start path.
- `test_dated_copies_not_witnesses`: a dated history copy is no pin witness.
- `test_exits_name_resolve_step`: each refusal names the step of `/ucg-resolve`,
  with the line the operator appends only where no armed guard can write the
  step's handoff slot, and each way out ends in a sound pin;
  `test_the_line_only_where_no_guard_writes_the_slot` and
  `test_a_guard_with_no_session_process_gives_the_line`: each thing that keeps an
  armed guard from writing that slot.
- Beside those: each state the step refuses, with the one a step away it records
  in; a ruling added by hand, and two that wait together; the attended-step rules
  where no segment record holds a start path; and a file at a record's place that
  is no regular file.

Every ruling, but where a case says that the operator added it by hand, is
written through the step, by a call that goes through the guard a segment launch
armed, below a process named `claude` the test starts (`launched_run.py`). The
cases of `test_dated_copies_not_witnesses` use nothing but the pin library and
files they place themselves; those whose ids start with `seeded` read a copy of
that library with a fault put in, and the same check reports the fault. Every
name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

from launched_run import (
    _FIRST,
    _KERNEL_FLAGS,
    _Pinned,
    _SCRIPTS,
    _changed_files,
    _copy_of_scripts,
    _git_helper,
    _printed,
    _records,
    _stand_in,
    _time_in,
)
from test_pin_break import _ASKED, _add_to_histories, _change_a_pinned_input, _digest, _has_a_bad_line, _histories
from test_rearm import _TYPED, _break, _leave_no_start_path, _other_interpreter, _rearm, _ucg_commands, _with_found, _without_run_values
from test_resolve_write import _answer_file, _by_hand, _entries, _log, _write
from test_segment_launch import _append_the_named_line

_WRITER = "resolve_write.py"
_GUARD = "guard_pretooluse.py"
_KIND = "broken-state-ruling"
_COPY, _HISTORY = "pin-history-copy", "pin-history"
_KINDS = ("pin-copy-1", "pin-copy-2", _COPY, _HISTORY)
_SHARED = "sample-shared"
# The set each pin-history copy folds once `_sets_that_differ` wrote into both.
_SETS = {_COPY: [_SHARED, "sample-one"], _HISTORY: [_SHARED, "sample-two"]}
_WORDS = "Sample words of the operator.\n"
_OPENING = "UltraCode-Goal: resolve_write.py recorded no decision: "
# The step of `/ucg-resolve` that writes each kind of entry, as each refusal names it.
_STEPS = {
    _KIND: "the broken-state ruling in `/ucg-resolve`",
    "pin-break-ruling": "the pin-break ruling in `/ucg-resolve`",
    "boundary-declaration": "the boundary declaration in `/ucg-resolve`",
}
_WAY_OUT = "a broken-state ruling in the step log, which the next segment launch consumes"


# ---------------------------------------------------------------------------
# A pinned repository, in its place, moved or copied
# ---------------------------------------------------------------------------


def _hook_of(repo: Path) -> str:
    """The guard's command in the local settings file of the checkout `repo`."""
    [command] = _ucg_commands(json.loads((repo / ".claude" / "settings.local.json").read_text(encoding="utf-8")), "PreToolUse", _GUARD)
    return command


def _common(pinned: _Pinned) -> Path:
    return Path(os.path.realpath(pinned.repo / ".git"))


def _key_root(pinned: _Pinned) -> Path:
    """The state root the current git common dir gets, under the base the repository was pinned with."""
    return pinned.fixture.state_base / "repos" / hashlib.sha256(str(_common(pinned)).encode("utf-8")).hexdigest()[:16]


def _elsewhere(pinned: _Pinned, how: str) -> _Pinned:
    """The checkout of `pinned` in another folder: `moved` there, or `copied` there beside its original. A skill copy that
    lay in a folder that moved is called where it lies now; a copied folder's hook commands name the original's, and so
    does each call. `old_root` is the state root pin copy 1 still names, and `state_root` the one of the folder it is in."""
    there = pinned.tmp_path / "sample-elsewhere" / "repository"
    there.parent.mkdir()
    if how == "moved":
        pinned.repo.rename(there)
    else:
        shutil.copytree(pinned.repo, there, symlinks=True)
    found = copy.copy(pinned)
    found.repo, found.old_root = there, pinned.state_root
    if how == "moved" and pinned.repo in pinned.script.parents:
        found.script = there / pinned.script.relative_to(pinned.repo)
    found.copies = there / ".git" / "ucg"
    found.chain_file = found.copies / "run-history.jsonl"
    found.state_root = _key_root(found)
    return found


@pytest.fixture
def pin(launch_repository, tmp_path, monkeypatch):
    """A function that pins the fixture repository, from the scripts folder it is given (the shipped one when None), and
    returns it. With `inside`, the skill copy lies in the repository itself, as an install puts it."""
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(launch_repository.state_base))

    def pinned(scripts: Path | None = None, *, inside: bool = False) -> _Pinned:
        if inside:
            scripts = _copy_of_scripts(launch_repository.repo / ".claude" / "skills" / "ultracode-goal")
        found = _Pinned(launch_repository, tmp_path, scripts or _SCRIPTS)
        # A pin copy 1 a case damages names no folder of slots: they lie where the launch put them.
        monkeypatch.setattr(_stand_in(), "slots_folder", lambda repo: found.slots)
        return found

    return pinned


def _places(pinned: _Pinned) -> dict[str, Path]:
    """The four files of the pin: the common dir's two, then the two under the state root pin copy 1 names."""
    root = getattr(pinned, "old_root", pinned.state_root)
    return dict(zip(_KINDS, (pinned.copies / "pin.json", root / "pin" / "pin.json", pinned.copies / "pin-history.jsonl", root / "pin" / "history.jsonl")))


# ---------------------------------------------------------------------------
# The ways a pin is damaged
# ---------------------------------------------------------------------------


def _opts_in(path: Path, names) -> None:
    """An entry of class `opt-in` at the end of the pin-history copy at `path` alone."""
    with open(path, "a", encoding="utf-8") as history:
        history.write(json.dumps({"schema": 1, "class": "opt-in", "reason": "sample-reason", "entries": names}) + "\n")


def _same_set(pinned: _Pinned) -> None:
    _add_to_histories(pinned, {"schema": 1, "class": "opt-in", "reason": "sample-reason", "entries": [_SHARED]})


def _sets_that_differ(pinned: _Pinned) -> None:
    _same_set(pinned)
    for path, names in zip(_histories(pinned), (["sample-one", _SHARED], ["sample-two"])):
        _opts_in(path, names)


def _edit_pin(path: Path, **fields) -> None:
    """The pin copy at `path` with `fields` in place, each that is None taken out."""
    held = {**json.loads(path.read_bytes()), **fields}
    path.write_text(json.dumps({key: value for key, value in held.items() if value is not None}), encoding="utf-8")


def _is_a_pipe(path: Path) -> None:
    path.unlink()
    os.mkfifo(path)


def _leads_nowhere(path: Path) -> None:
    path.unlink()
    path.symlink_to(path.with_name("sample-absent.jsonl"))


def _neither_history(pinned: _Pinned) -> None:
    _places(pinned)[_COPY].unlink()
    _has_a_bad_line(_places(pinned)[_HISTORY])


# Each damage: what is done to a sound pin whose two history copies hold one set, the files that do not read as a
# witness, each with its state and words of its reason, and whether the pin copies and the history copies differ (None
# where that cannot be told).
_DAMAGES = {
    "pin-copies-that-differ": (lambda p: _edit_pin(_places(p)["pin-copy-2"], written_at="2026-01-01T00:00:09Z"), {}, (True, False)),
    "pin-copy-1-that-is-no-json": (
        lambda p: _places(p)["pin-copy-1"].write_text("{a damaged sample\n", encoding="utf-8"),
        {"pin-copy-1": ("unreadable", "it holds no pin UCG reads")},
        (True, False),
    ),
    "pin-copy-1-that-names-no-state-root": (
        lambda p: _edit_pin(_places(p)["pin-copy-1"], state_root=None),
        {"pin-copy-1": ("unreadable", "it holds no pin UCG reads")},
        (True, False),
    ),
    "pin-copy-1-absent": (lambda p: _places(p)["pin-copy-1"].unlink(), {"pin-copy-1": ("absent", "")}, (True, False)),
    "pin-copy-2-absent": (lambda p: _places(p)["pin-copy-2"].unlink(), {"pin-copy-2": ("absent", "")}, (True, False)),
    "neither-pin-copy": (
        lambda p: [_places(p)[kind].unlink() for kind in ("pin-copy-1", "pin-copy-2")],
        {"pin-copy-1": ("absent", ""), "pin-copy-2": ("absent", "")},
        (False, False),
    ),
    "histories-that-differ": (_sets_that_differ, {}, (False, True)),
    "pin-history-absent": (lambda p: _places(p)[_HISTORY].unlink(), {_HISTORY: ("absent", "")}, (False, True)),
    "pin-history-copy-absent": (lambda p: _places(p)[_COPY].unlink(), {_COPY: ("absent", "")}, (False, True)),
    "pin-history-copy-with-a-bad-line": (
        lambda p: _has_a_bad_line(_places(p)[_COPY]),
        {_COPY: ("unreadable", "is not a whole entry")},
        (False, True),
    ),
    "pin-history-with-a-set-of-no-names": (
        lambda p: _opts_in(_places(p)[_HISTORY], "sample-word"),
        {_HISTORY: ("unreadable", "records its entries as a list of names")},
        (False, True),
    ),
    "neither-history-copy-read": (
        _neither_history,
        {_COPY: ("absent", ""), _HISTORY: ("unreadable", "is not a whole entry")},
        (False, True),
    ),
    "a-pipe-at-the-pin-history": (
        lambda p: _is_a_pipe(_places(p)[_HISTORY]),
        {_HISTORY: ("unreadable", "it is no regular file")},
        (False, None),
    ),
    "a-pipe-at-pin-copy-2": (
        lambda p: _is_a_pipe(_places(p)["pin-copy-2"]),
        {"pin-copy-2": ("unreadable", "it is no regular file")},
        (None, False),
    ),
    "a-pipe-at-pin-copy-1": (
        lambda p: _is_a_pipe(_places(p)["pin-copy-1"]),
        {"pin-copy-1": ("unreadable", "it is no regular file")},
        (None, False),
    ),
    "a-link-that-leads-nowhere-at-the-pin-history": (
        lambda p: _leads_nowhere(_places(p)[_HISTORY]),
        {_HISTORY: ("unreadable", "it is a link that leads nowhere")},
        (False, None),
    ),
}


def _damaged(pinned: _Pinned, damage: str) -> _Pinned:
    """`pinned` with the damage `damage`, its two history copies holding one set before it."""
    if damage != "histories-that-differ":
        _same_set(pinned)
    _DAMAGES[damage][0](pinned)
    return pinned


def _fold(data: bytes) -> list[str]:
    """The names the opt-in entries of a history copy holding `data` record, each once, in order."""
    held = [json.loads(line) for line in data.splitlines()]
    return list(dict.fromkeys(name for entry in held if entry["class"] == "opt-in" for name in entry["entries"]))


def _witnesses(pinned: _Pinned, unread: dict, differ: tuple) -> list[dict]:
    """The four files as the step must show them: what this test reads there itself, those of `unread` in their state."""
    found = []
    for at, (kind, path) in enumerate(_places(pinned).items()):
        state = unread.get(kind, ("read", ""))[0]
        data = path.read_bytes() if path.is_file() else None
        names = None
        if state == "read" and kind.startswith("pin-copy"):
            names = {name: json.loads(data)[name] for name in ("common_dir", "segment", "pin_digest")}
        elif state == "read":
            names = {"count": len(data.splitlines()), "entries": _fold(data)}
        digest = None if data is None else hashlib.sha256(data).hexdigest()
        item = {"witness": kind, "path": str(path), "state": state, "sha256": digest, "names": names}
        found.append({**item, "differs_from_pair": differ[at // 2]})
    return found


def _unlike(held: list[dict], expected: list[dict], unread: dict) -> list[str]:
    """What the witnesses `held` say other than `expected`, the reasons of those that do not read by their words."""
    problems = []
    for item, wanted in zip(held, expected, strict=True):
        said = dict(item)
        reason = said.pop("reason", None)
        if said != wanted:
            problems.append(f"{wanted['witness']}: {said}, not {wanted}")
        if (reason is not None) != (wanted["state"] == "unreadable") or unread.get(wanted["witness"], ("", ""))[1] not in (reason or ""):
            problems.append(f"{wanted['witness']}: the reason {reason!r}")
    return problems


def _not_shown(said: str, witnesses: list[dict]) -> list[str]:
    """What the refusal `said` leaves out of `witnesses`, one line each."""
    problems = []
    for item in witnesses:
        lines = [line for line in said.splitlines() if line.startswith(f"- {item['witness']}, {item['path']}: {item['state']}")]
        if len(lines) != 1:
            problems.append(f"{item['witness']} has {len(lines)} lines")
            continue
        named = item["names"] or {}
        values = [item["sha256"] or "", *(named[key] for key in ("common_dir", "segment", "pin_digest") if key in named), *named.get("entries", [])]
        values += [f"{named['count']} entries"] if "count" in named else []
        pair = {True: "it differs from its pair", False: "it agrees with its pair", None: "whether it differs from its pair cannot be told"}
        problems += [f"{item['witness']} without {value}" for value in [*values, pair[item["differs_from_pair"]]] if value not in lines[0]]
    return problems


# ---------------------------------------------------------------------------
# The calls
# ---------------------------------------------------------------------------


def _refused(pinned: _Pinned, answer: str, code: int = 2, kind: str = _KIND) -> str:
    """What the step says on stderr of `answer`, which it must refuse with `code`, writing nothing: every file of the
    repository and under the state roots' base as it was, the lock of a state root it had to look for aside."""
    call = _write(pinned, answer, kind=kind)
    files = pinned.files()
    done = pinned.session(call).done
    assert (done.returncode, done.stdout) == (code, ""), (done.returncode, done.stdout, done.stderr)
    assert done.stderr.startswith(_OPENING), done.stderr
    changed = set(_changed_files(files, pinned.files(), pinned)) - {str(pinned.state_root), str(pinned.state_root / "launch.lock")}
    assert changed == set(), changed
    return done.stderr


def _ruled(pinned: _Pinned, standing: str, words: str = _WORDS) -> dict:
    """The entry of a broken-state ruling made through the step, that the opt-in set of `standing` stands."""
    done = pinned.launched(_write(pinned, f"stands: {standing}\n{words}", kind=_KIND)).done
    entry = _entries(_log(pinned))[-1]
    assert json.loads(done.stdout) == {"entry": entry, "step_log": str(_log(pinned))} and done.stderr == ""
    return entry


def _preflight_words(pinned: _Pinned, *more: str) -> list[str]:
    """The words of preflight's default mode on the checkout, from the script path onward."""
    named = ("--project-root", str(pinned.repo), "--epic", "61", "--tea-config", "{project-root}/_bmad/tea/config.yaml")
    script = str(pinned.script.with_name("preflight_check.py"))
    return [script, *named, "--impl-artifacts", "{project-root}/_bmad-output/implementation-artifacts", *more]


def _launched(pinned: _Pinned) -> dict:
    """What the next segment launch prints, made through the armed guard; `pinned` then names the new segment, its start
    path, its state root, its guard and the scripts beside that guard, the ones it lets through."""
    done = pinned.launched(pinned.call(_preflight_words(pinned))).done
    launch = _printed(done.stdout)[-1]["launch"]
    pin = json.loads((pinned.copies / "pin.json").read_bytes())
    pinned.segment, pinned.start, pinned.hook = launch["segment"], launch["interpreter"]["start_path"], _hook_of(pinned.repo)
    pinned.script = Path(shlex.split(pinned.hook)[4]).parents[1] / pinned.script.name
    pinned.state_root = Path(pin["state_root"])
    pinned.runs, pinned.slots = pinned.state_root / "runs", pinned.state_root / "runs" / "handoff"
    pinned.__dict__.pop("old_root", None)
    return launch


def _state(pinned: _Pinned) -> tuple[str, list[str]]:
    """The opt-in state the pin library reads, and its entries."""
    _records()
    from lib import pin_common

    state, entries = pin_common.opt_in_state(_common(pinned))
    return state, list(entries)


# ---------------------------------------------------------------------------
# What the step shows, takes and writes
# ---------------------------------------------------------------------------


def _stands_there(damage: str) -> str:
    """A copy whose set the operator can name after `damage`: the state root's where it reads, else the common dir's,
    else none."""
    unread = _DAMAGES[damage][1]
    return next((kind for kind in (_HISTORY, _COPY) if kind not in unread), "none")


@pytest.mark.parametrize("damage", [*_DAMAGES, "a-moved-folder"])
def test_ruling_shows_witnesses(damage, pin):
    if damage == "a-moved-folder":
        pinned, unread, differ = pin(), {}, (False, False)
        _same_set(pinned)
        pinned, standing = _elsewhere(pinned, "moved"), _COPY
    else:
        pinned, (_, unread, differ), standing = _damaged(pin(), damage), _DAMAGES[damage], _stands_there(damage)
    expected = _witnesses(pinned, unread, differ)
    # The call that names no copy shows the four files, the names it takes and what was left elsewhere, and records nothing.
    said = _refused(pinned, "stands:\n")
    assert _not_shown(said, expected) == []
    takes = [kind for kind in (_COPY, _HISTORY) if kind not in unread] or ["none"]
    assert f"the names it takes here: {', '.join(f'`{name}`' for name in takes)}" in said, said
    # The call that names one holds them in its entry, and changes none of them.
    entry = _ruled(pinned, standing)
    assert _unlike(entry["witnesses"], expected, unread) == []
    assert _witnesses(pinned, unread, differ) == expected


# Each name the step takes, after which damage, and the set the entry then holds.
_NAMED = {
    "the-common-dirs-copy-of-two-that-differ": ("histories-that-differ", _COPY, _SETS[_COPY]),
    "the-state-roots-copy-of-two-that-differ": ("histories-that-differ", _HISTORY, _SETS[_HISTORY]),
    "the-common-dirs-copy-of-two-that-agree": ("pin-copies-that-differ", _COPY, [_SHARED]),
    "the-state-roots-copy-of-two-that-agree": ("pin-copies-that-differ", _HISTORY, [_SHARED]),
    "the-common-dirs-copy-beside-an-absent-one": ("pin-history-absent", _COPY, [_SHARED]),
    "the-state-roots-copy-beside-one-that-does-not-read": ("pin-history-copy-with-a-bad-line", _HISTORY, [_SHARED]),
    "none-where-neither-reads": ("neither-history-copy-read", "none", []),
}


@pytest.mark.parametrize("words", ["with-words", "with-no-words"])
@pytest.mark.parametrize("case", list(_NAMED))
def test_ruling_names_standing_copy(case, words, pin):
    damage, name, entries = _NAMED[case]
    pinned = _damaged(pin(), damage)
    answer = f"stands: \t{name} \r\n\n  Sample words,\n on three lines. " if words == "with-words" else f"stands:{name}"
    before = datetime.now(timezone.utc)
    pinned.launched(_write(pinned, answer, kind=_KIND))
    [entry] = _entries(_log(pinned))
    assert entry == {
        "schema": 1,
        "entry": _KIND,
        "written_at": _time_in(entry, before),
        "session_id": _stand_in().SESSION_ID,
        "records": [],
        "answer": answer,
        "entries": entries,
        "standing": name,
        "witnesses": entry["witnesses"],
        "old_state_root": None,
        "left_there": {},
    }
    assert [item["witness"] for item in entry["witnesses"]] == list(_KINDS)


# Each answer the step refuses after a damage, and a name it takes there: the same call with that name records.
_CANNOT_STAND = {
    **{
        f"{case}-with-a-copy-that-reads": ("pin-history-absent", answer, _COPY)
        for case, answer in {
            "the-absent-copy": f"stands: {_HISTORY}\n",
            "none": "stands: none\n",
            "a-pin-copy": "stands: pin-copy-1\n",
            "a-word": "stands: sample\n",
            "a-capital-letter": "stands: Pin-history-copy\n",
            "both-copies": f"stands: {_COPY}, {_HISTORY}\n",
            "no-stands-line": f"{_COPY}\n",
            "another-line-first": f"\nstands: {_COPY}\n",
            "a-space-before-the-line": f" stands: {_COPY}\n",
            "another-key": f"copy: {_COPY}\n",
        }.items()
    },
    "the-copy-with-a-bad-line": ("pin-history-copy-with-a-bad-line", f"stands: {_COPY}\n", _HISTORY),
    "the-absent-copy-with-none-that-reads": ("neither-history-copy-read", f"stands: {_COPY}\n", "none"),
    "the-damaged-copy-with-none-that-reads": ("neither-history-copy-read", f"stands: {_HISTORY}\n", "none"),
    "the-copy-whose-set-holds-no-names": ("pin-history-with-a-set-of-no-names", f"stands: {_HISTORY}\n", _COPY),
}


@pytest.mark.parametrize("case", list(_CANNOT_STAND))
def test_a_copy_that_cannot_stand(case, pin):
    damage, answer, name = _CANNOT_STAND[case]
    pinned = _damaged(pin(), damage)
    said = _refused(pinned, answer)
    assert "whose first line is `stands: <copy>`" in said and f"the names it takes here: `{name}`" in said, said
    assert _not_shown(said, _witnesses(pinned, *_DAMAGES[damage][1:])) == []
    assert _ruled(pinned, name)["standing"] == name


# One file of each kind of record a state root holds, two of each kind that has a file for each run, segment or call, and
# files that are none: a lock, a hidden file and a file of no kind.
_LEFT_FILES = {
    "run-record": ["runs/epic-61-20260101T000000Z.json", "runs/epic-61-20260102T000000Z.json"],
    "handoff-slot": ["runs/handoff/1-1-sample.json"],
    "tip-rulings": ["tip/rulings.jsonl"],
    "gate-worktrees": ["tip/gate-worktrees.jsonl"],
    "epic-close": ["logs/epic-close.jsonl"],
    "guard-log": ["logs/guard.jsonl"],
    "step-log": ["resolve/step-log.jsonl"],
    "queue": ["queue/items.jsonl"],
    "metrics": ["metrics/rows.jsonl"],
    "folder-register": ["privacy/folders.jsonl"],
    "key-source-cache": ["privacy/key-sources.jsonl"],
    "privacy-terms": ["privacy-terms.txt"],
    "old-pin-history": ["pin/history-20260101T000000Z.jsonl", "pin/history-20260102T000000Z.jsonl"],
}
_NO_RECORDS = ["runs/.sample.json", "runs/sample.txt", "tip/rulings.jsonl.lock", "sample/words.jsonl", "segments/sample.jsonl"]
# What the launch of the fixture itself leaves there.
_LAUNCHED = {"pin-copy-2": 1, "pin-history": 1, "segment-record": 3, "tip-record": 1}


def _leave_records(root: Path) -> dict[str, int]:
    """Put a file of every kind of record into the state root `root` of a repository one launch pinned; the count by kind."""
    for name in [name for names in (*_LEFT_FILES.values(), _NO_RECORDS) for name in names]:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        # The stand-in for a session reads every slot there as JSON.
        (root / name).write_text("{}" if "handoff" in name else "", encoding="utf-8")
    return {**_LAUNCHED, **{kind: len(names) for kind, names in _LEFT_FILES.items()}}


@pytest.mark.parametrize("folder", ["in-its-place", "moved", "copied"])
def test_ruling_prints_old_root(folder, pin):
    pinned = pin()
    if folder == "in-its-place":
        _damaged(pinned, "pin-copies-that-differ")
        assert "the old state root: none" in _refused(pinned, "stands:\n")
        entry = _ruled(pinned, _COPY)
        assert (entry["old_state_root"], entry["left_there"]) == (None, {})
        return
    left, old = _leave_records(pinned.state_root), pinned.state_root
    pinned = _elsewhere(pinned, folder)
    said = _refused(pinned, "stands:\n")
    assert f"the old state root: {old}" in said and "still open there" not in said, said
    assert [kind for kind, count in left.items() if f"{count} {kind}" not in said] == []
    entry = _ruled(pinned, _COPY)
    assert (entry["old_state_root"], entry["left_there"]) == (str(old), left)


@pytest.mark.parametrize("folder", ["moved", "copied"])
def test_ruling_names_the_runs_left_open(folder, pin):
    """The refusal that shows the state names each run the chain holds open whose record lies below the old state root:
    no launch ends it, and nothing under the new root names it."""
    pinned = pin()
    open_run, ended, lost = (f"epic-61-2026010{day}T000000Z" for day in (1, 2, 3))
    runs = [_run_of(pinned, "another-sample-session", run_id=run) for run in (open_run, ended, lost)]
    _chained(pinned, *({"entry": "run-launch", **run} for run in runs), {"entry": "run-end", "run_id": ended, "reason": "ended"})
    (pinned.runs / f"{lost}.json").unlink()
    pinned = _elsewhere(pinned, folder)
    said = _refused(pinned, "stands:\n")
    assert said.rstrip().endswith(f"; the runs still open there, which no record under the new one names: {open_run}."), said
    assert _ruled(pinned, _COPY)["left_there"]["run-record"] == 2


@pytest.mark.parametrize("folder", ["in-its-place", "moved", "copied"])
def test_ruling_writes_only_step_log_entry(folder, pin):
    pinned = pin()
    if folder == "in-its-place":
        _damaged(pinned, "histories-that-differ")
    else:
        pinned = _elsewhere(pinned, folder)
    call = _write(pinned, f"stands: {_COPY}\n", kind=_KIND)
    original = {path: path.read_bytes() for path in pinned.fixture.repo.rglob("*") if path.is_file()}
    files = pinned.files()
    pinned.launched(call)
    log = _log(pinned)
    [entry] = _entries(log)
    assert entry["entry"] == _KIND and entry["records"] == []
    made = [str(log), f"{log}.lock", str(log.parent)]
    if folder != "in-its-place":
        made += [str(pinned.state_root), str(pinned.state_root / "launch.lock")]
    after = pinned.files()
    assert _changed_files(files, after, pinned) == sorted(made)
    assert [name for name in made if name.endswith(".lock") and after[name]] == []
    assert original == {path: path.read_bytes() for path in pinned.fixture.repo.rglob("*") if path.is_file()}


# ---------------------------------------------------------------------------
# What the launch that consumes it writes
# ---------------------------------------------------------------------------

# Each damage and the copy the operator names after it, and the set that then stands.
_CONSUMED = {
    "two-histories-that-differ-and-the-common-dirs-stands": ("histories-that-differ", _COPY, _SETS[_COPY]),
    "two-histories-that-differ-and-the-state-roots-stands": ("histories-that-differ", _HISTORY, _SETS[_HISTORY]),
    "two-pin-copies-that-differ": ("pin-copies-that-differ", _HISTORY, [_SHARED]),
    "a-pin-copy-1-that-is-no-json": ("pin-copy-1-that-is-no-json", _COPY, [_SHARED]),
    "a-pin-history-absent": ("pin-history-absent", _COPY, [_SHARED]),
    "a-history-that-does-not-read": ("pin-history-copy-with-a-bad-line", _HISTORY, [_SHARED]),
    "neither-history-read": ("neither-history-copy-read", "none", []),
}


def _consumed(pinned: _Pinned, case: str) -> tuple[dict, dict, dict[str, bytes | None]]:
    """The ruling of `case`, what the launch that consumes it printed, and the bytes of each history copy before it."""
    damage, name, _entries_named = _CONSUMED[case]
    _damaged(pinned, damage)
    ruling = _ruled(pinned, name)
    old = {kind: _places(pinned)[kind].read_bytes() if _places(pinned)[kind].exists() else None for kind in (_COPY, _HISTORY)}
    return ruling, _launched(pinned), old


@pytest.mark.parametrize("case", list(_CONSUMED))
def test_launch_consumes_ruling(case, pin):
    pinned = pin()
    first, root = pinned.segment, pinned.state_root
    ruling, launch, _old = _consumed(pinned, case)
    assert launch["consumed"] == [_digest(ruling)] and launch["segment"] > first
    copies = [path.read_bytes() for path in list(_places(pinned).values())[:2]]
    held = json.loads(copies[0])
    assert copies[0] == copies[1]
    assert (held["common_dir"], held["state_root"], held["segment"]) == (str(_common(pinned)), str(root), launch["segment"])
    assert root == _key_root(pinned) and held["pin_digest"] == launch["pin_digest"]
    # It is consumed: no launch is due after it.
    assert "launch" not in _printed(pinned.launched(pinned.call(_preflight_words(pinned))).done.stdout)[-1]


@pytest.mark.parametrize("case", list(_CONSUMED))
def test_old_copies_kept_dated(case, pin):
    pinned = pin()
    _ruling, launch, old = _consumed(pinned, case)
    stamp = launch["segment"].removeprefix("seg-")
    dated = {_COPY: pinned.copies / f"pin-history-{stamp}.jsonl", _HISTORY: pinned.state_root / "pin" / f"history-{stamp}.jsonl"}
    assert {kind: path.read_bytes() if path.exists() else None for kind, path in dated.items()} == old
    folders = (pinned.copies.glob("pin-history-*"), (pinned.state_root / "pin").glob("history-*"))
    assert sorted(path for folder in folders for path in folder) == sorted(dated[kind] for kind in old if old[kind] is not None)


@pytest.mark.parametrize("case", list(_CONSUMED))
def test_copies_started_afresh(case, pin):
    pinned = pin()
    _ruling, launch, old = _consumed(pinned, case)
    first, second = [_places(pinned)[kind].read_bytes() for kind in (_COPY, _HISTORY)]
    assert first == second
    opted, launched = [json.loads(line) for line in first.splitlines()]
    assert (opted["class"], opted["reason"], opted["entries"]) == ("opt-in", _KIND, _CONSUMED[case][2])
    assert opted["old_copy_hashes"] == {kind: None if data is None else hashlib.sha256(data).hexdigest() for kind, data in old.items()}
    assert (launched["class"], launched["segment"]) == ("launch", launch["segment"]) == (launched["class"], opted["segment"])


@pytest.mark.parametrize("case", list(_CONSUMED))
def test_entry_names_its_ruling(case, pin):
    pinned = pin()
    before = datetime.now(timezone.utc)
    ruling, launch, old = _consumed(pinned, case)
    opted = _entries(_places(pinned)[_COPY])[0]
    assert opted == {
        "schema": 1,
        "class": "opt-in",
        "reason": _KIND,
        "entries": _CONSUMED[case][2],
        "old_copy_hashes": opted["old_copy_hashes"],
        "step_log_entry": {
            "sha256": _digest(ruling),
            "written_at": ruling["written_at"],
            "session_id": _stand_in().SESSION_ID,
            "standing": _CONSUMED[case][1],
        },
        "segment": launch["segment"],
        "written_at": _time_in(opted, before),
    }


@pytest.mark.parametrize("case", list(_CONSUMED))
def test_state_after_launch(case, pin):
    pinned = pin()
    assert _state(pinned) == ("entries", [])
    damage, name, entries = _CONSUMED[case]
    _damaged(pinned, damage)
    assert _state(pinned) == ("broken", [])
    _ruled(pinned, name)
    assert _state(pinned) == ("broken", [])
    _launched(pinned)
    assert _state(pinned) == ("entries", entries)


# ---------------------------------------------------------------------------
# The calls the guard lets through where no segment record holds a start path
# ---------------------------------------------------------------------------

_NO_RECORD = ("record-deleted", "record-with-no-start-path")


def _decision(pinned: _Pinned, command: str, hook: str | None = None, **changed) -> tuple[str | None, bool]:
    """The reason of the armed guard's deny of the Bash call `command`, None where it lets it through, and whether it
    left a handoff slot, which is then taken away. `hook` runs the guard in the place of its armed command."""
    asked = copy.copy(pinned)
    asked.hook = hook or pinned.hook
    done = asked.session(asked.guard([], tool_input={"command": command}, **changed)).done
    assert "Traceback" not in done.stderr, done.stderr
    given = json.loads(done.stdout or "{}").get("hookSpecificOutput", {})
    left = _stand_in().slots(pinned.slots)
    for name in left:
        (pinned.slots / name).unlink()
    return given.get("permissionDecisionReason") if given.get("permissionDecision") == "deny" else None, bool(left)


def _writer_words(pinned: _Pinned, kind: str = _KIND) -> list[str]:
    """The words of a call of the writer, from its start path onward, its answer file made first."""
    answer = _answer_file(pinned, f"stands: {_COPY}\n")
    return [pinned.start, *_KERNEL_FLAGS, str(pinned.script.with_name(_WRITER)), "--kind", kind, "--answer-file", str(answer)]


def _admission_problems(pinned: _Pinned) -> list[str]:
    """What the guard does other than let the two scripts through where no segment record holds a start path, each in the
    kernel start form on the start path its own hook command names, and write the slot of the call."""
    problems = []
    for name, words in ((_WRITER, _writer_words(pinned)), ("preflight", [pinned.start, *_KERNEL_FLAGS, *_preflight_words(pinned)])):
        reason, slot = _decision(pinned, shlex.join(words))
        if reason is not None:
            problems.append(f"the call of {name} is denied")
        elif not slot:
            problems.append(f"the call of {name} left no slot")
    return problems


def _other_start(pinned: _Pinned, words: list[str]) -> str:
    link = pinned.tmp_path / "sample-other-start" / Path(pinned.start).name
    link.parent.mkdir()
    link.symlink_to(os.path.realpath(pinned.start))
    return shlex.join([str(link), *words[1:]])


def _other_copy(pinned: _Pinned, words: list[str]) -> str:
    scripts = _copy_of_scripts(pinned.tmp_path / "sample-other-skill-root")
    return shlex.join([*words[:4], str(scripts / _WRITER), *words[5:]])


# Each form of the call that is not the one the guard lets through, from its words.
_FORMS = {
    "another-start-path": _other_start,
    "no-flags": lambda p, words: shlex.join([words[0], *words[4:]]),
    **{f"no{flag}": lambda p, words, flag=flag: shlex.join([word for word in words if word != flag]) for flag in _KERNEL_FLAGS},
    "a-relative-script-path": lambda p, words: shlex.join([*words[:4], os.path.relpath(words[4], p.repo), *words[5:]]),
    "another-skill-copys-script": _other_copy,
    "a-wrapper": lambda p, words: f"env {shlex.join(words)}",
    "an-assignment": lambda p, words: f"SAMPLE=1 {shlex.join(words)}",
    "a-pipe": lambda p, words: f"{shlex.join(words)} | cat",
    "a-redirection": lambda p, words: f"{shlex.join(words)} > /dev/null",
    "a-second-statement": lambda p, words: f"{shlex.join(words)}; true",
    "a-substitution": lambda p, words: f"{shlex.join(words)} $(true)",
    "a-line-break": lambda p, words: f"{shlex.join(words)}\ntrue",
}
# Every other kernel script: the three an install runs are none.
_OTHER_SCRIPTS = sorted(
    path.name
    for path in _SCRIPTS.glob("*.py")
    if path.name not in (_WRITER, "preflight_check.py", "merge_config.py", "merge_customization.py", "merge_help_csv.py")
)


@pytest.mark.parametrize("case", [*(f"the-accepted-form-{state}" for state in _NO_RECORD), *_FORMS, *(f"script-{name}" for name in _OTHER_SCRIPTS)])
def test_ruling_admitted_without_start_path(case, pin):
    pinned = pin()
    _damaged(pinned, "histories-that-differ")
    accepted = case.startswith("the-accepted-form")
    _leave_no_start_path(pinned.fixture, case.removeprefix("the-accepted-form-") if accepted else _NO_RECORD[0])
    assert _admission_problems(pinned) == []
    if accepted:
        # The script takes the slot the guard wrote, and records the ruling under the session it names.
        assert _ruled(pinned, _COPY)["session_id"] == _stand_in().SESSION_ID
        assert _stand_in().slots(pinned.slots) == {}
        return
    words = _writer_words(pinned)
    if case in _FORMS:
        command = _FORMS[case](pinned, words)
        names = _WRITER
    else:
        names = case.removeprefix("script-")
        command = shlex.join([*words[:4], str(pinned.script.with_name(names)), "--help"])
    reason, slot = _decision(pinned, command)
    assert reason is not None and "rule G-kernel-form-02" in reason and names in reason, reason
    assert not slot


# The line of the guard that names the scripts it lets through there, and the one of a guard that lets preflight alone
# through.
_ADMITTED = '_NO_START_SCRIPTS = (_PREFLIGHT, "resolve_write.py")\n'


def test_ruling_admitted_twin(pin, tmp_path):
    scripts = _copy_of_scripts(tmp_path / "sample-twin")
    guard = scripts / "hooks" / _GUARD
    source = guard.read_text(encoding="utf-8")
    assert source.count(_ADMITTED) == 1
    guard.write_text(source.replace(_ADMITTED, "_NO_START_SCRIPTS = (_PREFLIGHT,)\n"), encoding="utf-8")
    pinned = pin(scripts)
    _damaged(pinned, "histories-that-differ")
    # With a start path on record the same call goes through: only the admission is gone.
    assert _decision(pinned, shlex.join(_writer_words(pinned)))[0] is None
    _leave_no_start_path(pinned.fixture, _NO_RECORD[0])
    assert _admission_problems(pinned) == [f"the call of {_WRITER} is denied"]


# ---------------------------------------------------------------------------
# The dated copies
# ---------------------------------------------------------------------------

_HAS_PIN = "import sys; sys.path.insert(0, sys.argv[1]); from lib import pin_common; print(pin_common.has_pin(sys.argv[2]))"
_DATED = {"common": "ucg/pin-history-20260101T000000Z.jsonl", "root": "pin/history-20260101T000000Z.jsonl"}
# Where each case places dated copies, and what a copy of the pin library is made to read as a witness, None for the
# library as it stands.
_DATED_CASES = {
    "in-the-common-dir": (("common",), None),
    "under-the-state-root": (("root",), None),
    "in-both-places": (("common", "root"), None),
    "seeded-the-common-dirs-read-as-one": (("common",), 'record_path("pin-history-copy", common_dir).parent.glob("pin-history-*.jsonl")'),
    "seeded-the-state-roots-read-as-one": (("root",), 'record_path("pin-history", common_dir).parent.glob("history-*.jsonl")'),
}
_HAS_PIN_DOC = '    """Whether any witness of a pin exists for the repository whose git common dir is `common_dir`."""\n'


@pytest.mark.parametrize("case", list(_DATED_CASES))
def test_dated_copies_not_witnesses(case, tmp_path):
    placed, read = _DATED_CASES[case]
    common = Path(os.path.realpath(_git_helper().init(tmp_path / "repository") / ".git"))
    base = tmp_path / "state"
    root = base / "repos" / hashlib.sha256(str(common).encode("utf-8")).hexdigest()[:16]
    scripts = _SCRIPTS
    if read is not None:
        scripts = _copy_of_scripts(tmp_path / "sample-seeded")
        library = scripts / "lib" / "pin_common.py"
        source = library.read_text(encoding="utf-8")
        assert source.count(_HAS_PIN_DOC) == 1
        library.write_text(source.replace(_HAS_PIN_DOC, f"{_HAS_PIN_DOC}    if any({read}):\n        return True\n"), encoding="utf-8")

    def witnessed() -> str:
        asked = [sys.executable, "-B", "-c", _HAS_PIN, str(scripts), str(common)]
        env = {"PATH": os.environ["PATH"], "ULTRACODE_STATE_ROOT": str(base)}
        return subprocess.run(asked, cwd=tmp_path, env=env, capture_output=True, text=True, check=True, timeout=60).stdout.strip()

    assert witnessed() == "False"
    # A line that would count as a witness anywhere the library looks for one.
    line = json.dumps({"schema": 1, "class": "opt-in", "entries": ["sample-one"], "pin_digest": "0" * 64}) + "\n"
    for where in placed:
        path = (common if where == "common" else root) / _DATED[where]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(line, encoding="utf-8")
    assert witnessed() == ("False" if read is None else "True")
    # The same line in a history copy that is not dated is one.
    (common / "ucg").mkdir(exist_ok=True)
    (common / "ucg" / "pin-history.jsonl").write_text(line, encoding="utf-8")
    assert witnessed() == "True"


# ---------------------------------------------------------------------------
# What each refusal names, and that each way out ends in a sound pin
# ---------------------------------------------------------------------------

_HOOKS_OFF = "disableAllHooks"


def _hooks_off(pinned: _Pinned) -> None:
    """Every hook of the checkout switched off in its local settings file, so no guard of its runs."""
    settings = pinned.repo / ".claude" / "settings.local.json"
    settings.write_text(json.dumps({**json.loads(settings.read_text(encoding="utf-8")), _HOOKS_OFF: True}), encoding="utf-8")


def _by_a_relative_start(pinned: _Pinned) -> str:
    """The guard's command with its interpreter found by a name that is no absolute path, which it cannot tell."""
    start, *rest = shlex.split(pinned.hook)
    return f"cd {shlex.quote(os.path.dirname(start))} && ./{shlex.quote(os.path.basename(start))} {shlex.join(rest)}"


def _preflight_refuses(pinned: _Pinned) -> str:
    """What preflight says on stderr, typed on the armed start path, of the launch it refuses."""
    done = subprocess.run(
        [pinned.start, *_KERNEL_FLAGS, *_preflight_words(pinned)],
        cwd=pinned.repo,
        env=pinned.fixture.env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert (done.returncode, done.stdout) == (1, ""), (done.returncode, done.stdout, done.stderr)
    return done.stderr


def _rearm_refuses(pinned: _Pinned, env: dict | None = None, cwd: Path | None = None) -> str:
    """What `rearm.py` says on stderr of the call it refuses."""
    done = _rearm(pinned.fixture, script=pinned.script.with_name("rearm.py"), env=env, cwd=cwd or pinned.repo, answer=_TYPED)
    assert (done.returncode, done.stdout) == (1, ""), (done.returncode, done.stdout, done.stderr)
    return done.stderr


def _launched_by_hand(pinned: _Pinned, start: str | None = None, env: dict | None = None) -> dict:
    """What the next segment launch prints, typed in a terminal, with no guard before it."""
    argv = [start or pinned.start, *_KERNEL_FLAGS, *_preflight_words(pinned)]
    done = subprocess.run(argv, cwd=pinned.repo, env=env or pinned.fixture.env, capture_output=True, text=True, timeout=180)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)["launch"]


def _names_the_step(said: str, kind: str, armed: bool) -> None:
    """The check that `said` names the step that writes an entry of `kind`, and gives the operator's line exactly where
    no armed guard can write that step's slot (`armed` false)."""
    said = " ".join(said.split())
    assert _STEPS[kind] in said, said
    assert [other for other in _STEPS if other != kind and _STEPS[other] in said] == []
    assert ("the operator appends, in a terminal outside the session, the line {" in said) is (not armed), said
    assert (f'"entry": "{kind}"' in said) is (not armed) and said.count('"entry": "') == (0 if armed else 1), said


def _followed(pinned: _Pinned, said: str, kind: str, armed: bool, launch=_launched_by_hand) -> dict:
    """Take the way out `said` names: the step where a guard can write its slot, else the line it gives; then the launch.
    What the launch printed, which consumed that entry and left a sound pin."""
    if armed:
        answer = {_KIND: f"stands: {_COPY}\n", "pin-break-ruling": _ASKED, "boundary-declaration": "Sample words.\n"}[kind]
        pinned.launched(_write(pinned, answer, kind=kind))
        entry = _entries(_log(pinned))[-1]
        printed = _launched(pinned)
    else:
        entry = _append_the_named_line(said)
        printed = launch(pinned)
    assert entry["entry"] == kind and printed["consumed"] == [_digest(entry)], (entry, printed)
    assert _state(pinned)[0] == "entries"
    return printed


# Each refusal, the state it is given in, the entry it names, and whether a guard armed there can write the slot of the
# step that writes it.
_EXITS = [
    (refusal, kind, armed)
    for refusal, kind in (
        ("guard-on-a-broken-pair", _KIND),
        ("preflight-on-a-broken-pair", _KIND),
        ("rearm-on-a-broken-pair", _KIND),
        ("preflight-on-a-sound-pair-with-a-pinned-file-changed", "pin-break-ruling"),
        ("rearm-on-a-sound-pair-with-a-pinned-file-changed", "pin-break-ruling"),
        ("rearm-with-no-launch-due", "boundary-declaration"),
    )
    for armed in (True, False)
]


@pytest.mark.parametrize(("refusal", "kind", "armed"), _EXITS, ids=[f"{name}-{'step-alone' if armed else 'step-and-line'}" for name, _, armed in _EXITS])
def test_exits_name_resolve_step(refusal, kind, armed, pin, tmp_path):
    pinned = pin()
    launch = _launched_by_hand
    if refusal == "rearm-with-no-launch-due":
        _no_launch_due(pinned, armed, tmp_path)
        return
    if refusal == "rearm-on-a-broken-pair":
        _damaged(pinned, "pin-copies-that-differ")
        if armed:
            # The Stop hook alone is broken: the guard still runs.
            _break(pinned.fixture, tmp_path, "stop-hook-alone-in-the-uv-run-form", pinned.start, str(_common(pinned)))
            said = _rearm_refuses(pinned)
        else:
            env, found = _with_found(pinned.fixture, tmp_path, _without_run_values(pinned.fixture.env))
            os.unlink(pinned.start)
            said = _rearm_refuses(pinned, env)
            launch = lambda p: _launched_by_hand(p, str(found), env)  # noqa: E731
    else:
        _leave_no_start_path(pinned.fixture, _NO_RECORD[0])
        if kind == _KIND:
            _damaged(pinned, "pin-copies-that-differ")
        else:
            _change_a_pinned_input(pinned, 61)
        if not armed and not refusal.startswith("guard"):
            _hooks_off(pinned)
        if refusal.startswith("guard"):
            asked = shlex.join([pinned.start, *_KERNEL_FLAGS, str(pinned.script.with_name("gate_eval.py")), "--help"])
            said, _slot = _decision(pinned, asked, None if armed else _by_a_relative_start(pinned))
            assert said is not None
        else:
            said = _preflight_refuses(pinned) if refusal.startswith("preflight") else _rearm_refuses(pinned)
    _names_the_step(said, kind, armed)
    if refusal.startswith("guard") and armed:
        # The deny gives the step's call, on the start path the guard's own hook command names.
        call = shlex.join([pinned.start, *_KERNEL_FLAGS, str(pinned.script.with_name("resolve_write.py"))])
        assert f"Here that step's call is `{call}`, followed by its arguments" in said, said
    if kind == _KIND:
        assert _WAY_OUT in " ".join(said.split()), said
    else:
        assert "`_bmad/custom/ultracode-goal.toml`" in said, said
    _followed(pinned, said, kind, armed, launch)


def _settings(pinned: _Pinned) -> tuple[Path, dict]:
    path = pinned.repo / ".claude" / "settings.local.json"
    return path, json.loads(path.read_text(encoding="utf-8"))


def _guard_group(settings: dict) -> dict:
    return next(group for group in settings["hooks"]["PreToolUse"] if any(_GUARD in item["command"] for item in group["hooks"]))


def _guard_words(pinned: _Pinned, change) -> None:
    """The guard command of the checkout with its words changed by `change`."""
    path, settings = _settings(pinned)
    [item] = [item for item in _guard_group(settings)["hooks"] if _GUARD in item["command"]]
    item["command"] = shlex.join(change(shlex.split(item["command"])))
    path.write_text(json.dumps(settings), encoding="utf-8")


def _settings_changed(pinned: _Pinned, local: dict | None = None, project: dict | None = None, matcher: str | None = None, more=None) -> None:
    path, settings = _settings(pinned)
    settings.update(local or {})
    if matcher is not None:
        _guard_group(settings)["matcher"] = matcher
    if more is not None:
        settings["hooks"]["PreToolUse"].append({"matcher": "*", "hooks": [{"type": "command", "command": more}]})
    path.write_text(json.dumps(settings), encoding="utf-8")
    if project is not None:
        path.with_name("settings.json").write_text(json.dumps(project), encoding="utf-8")


def _other_skill_copy(pinned: _Pinned, leave_out: str) -> None:
    """The guard command naming another skill copy, which lacks rearm.py, so the re-arm keeps to this one, and `leave_out`,
    removed or, for the guard, left with no permission."""
    scripts = _copy_of_scripts(pinned.tmp_path / "sample-other-skill-copy")
    (scripts / "rearm.py").unlink()
    if leave_out == _GUARD:
        (scripts / "hooks" / _GUARD).chmod(0)
    else:
        (scripts / leave_out).unlink()
    _guard_words(pinned, lambda words: [*words[:4], str(scripts / "hooks" / _GUARD), *words[5:]])


# Each state of the checkout's guard, what puts it there, and whether the guard can write the handoff slot of a step there.
_SLOT_WRITERS = {
    "a-guard-that-writes-the-slot": (lambda p: None, True),
    "hooks-off-in-the-local-settings": (lambda p: _settings_changed(p, local={_HOOKS_OFF: True}), False),
    "hooks-off-in-the-project-settings": (lambda p: _settings_changed(p, project={_HOOKS_OFF: True}), False),
    "hooks-on-in-the-local-settings-over-the-projects": (
        lambda p: _settings_changed(p, local={_HOOKS_OFF: False}, project={_HOOKS_OFF: True}),
        True,
    ),
    "a-guard-on-some-tools-only": (lambda p: _settings_changed(p, matcher="Bash"), False),
    "a-second-guard-command-that-cannot": (lambda p: _settings_changed(p, more=f"{p.hook} sample-word"), False),
    "a-guard-command-with-a-word-more": (lambda p: _guard_words(p, lambda words: [*words, "sample-word"]), False),
    "a-guard-command-with-no-flags": (lambda p: _guard_words(p, lambda words: [words[0], *words[4:]]), False),
    "a-guard-command-with-another-flag": (lambda p: _guard_words(p, lambda words: [*words[:3], "-E", *words[4:]]), False),
    "a-guard-at-a-relative-path": (lambda p: _guard_words(p, lambda words: [*words[:4], os.path.relpath(words[4], p.repo), *words[5:]]), False),
    "a-guard-script-this-account-cannot-read": (lambda p: _other_skill_copy(p, _GUARD), False),
    "no-step-script-beside-the-guard": (lambda p: _other_skill_copy(p, _WRITER), False),
    "a-start-path-that-cannot-start": (lambda p: _guard_words(p, lambda words: [str(p.tmp_path / "sample-absent" / "python3"), *words[1:]]), False),
    "another-start-path-than-the-recorded-one": (
        lambda p: _guard_words(p, lambda words: [str(_other_interpreter(p.tmp_path / "sample-other-python")), *words[1:]]),
        False,
    ),
    "a-relative-common-dir": (lambda p: _guard_words(p, lambda words: [*words[:5], os.path.relpath(words[5], p.repo)]), False),
    "the-common-dir-of-another-repository": (lambda p: _guard_words(p, lambda words: [*words[:5], str(_another_pinned(p))]), False),
}


def _another_pinned(pinned: _Pinned) -> Path:
    """The common dir of another repository, which holds a pin witness of its own: its pin copy 1."""
    common = pinned.tmp_path / "sample-other-repository" / ".git"
    (common / "ucg").mkdir(parents=True, exist_ok=True)
    (common / "ucg" / "pin.json").write_text("{}", encoding="utf-8")
    return common


@pytest.mark.parametrize("case", list(_SLOT_WRITERS))
def test_the_line_only_where_no_guard_writes_the_slot(case, pin, tmp_path):
    """`rearm.py`, on a broken pin pair and with the Stop hook alone broken, names the step alone where the guard the
    checkout's settings arm can write the slot of that step, and gives the line where it cannot, by each thing that
    keeps it from doing so."""
    if case == "a-guard-script-this-account-cannot-read" and os.geteuid() == 0:
        pytest.skip("an account that bypasses permissions reads every file")
    pinned = pin()
    _damaged(pinned, "pin-copies-that-differ")
    _break(pinned.fixture, tmp_path, "stop-hook-alone-in-the-uv-run-form", pinned.start, str(_common(pinned)))
    change, armed = _SLOT_WRITERS[case]
    change(pinned)
    _names_the_step(_rearm_refuses(pinned), _KIND, armed)


def test_a_guard_with_no_session_process_gives_the_line(pin):
    """A guard that cannot tell the `claude` process of its session writes no handoff slot: its deny gives the line, and
    that line, appended as given, ends in a sound pin."""
    pinned = pin()
    _leave_no_start_path(pinned.fixture, _NO_RECORD[0])
    _damaged(pinned, "pin-copies-that-differ")
    asked = shlex.join([pinned.start, *_KERNEL_FLAGS, str(pinned.script.with_name("gate_eval.py")), "--help"])
    said, _slot = _decision(pinned, asked, f"unset CLAUDE_PID; {pinned.hook}")
    _names_the_step(said, _KIND, False)
    _names_the_step(_decision(pinned, asked)[0], _KIND, True)
    _followed(pinned, said, _KIND, False)


def _no_launch_due(pinned: _Pinned, armed: bool, tmp_path: Path) -> None:
    """Only a linked worktree is armed, by a later launch, and it is not where that launch found it: moved, its guard
    armed as before, or removed. `rearm.py`, typed in the main checkout, finds no armed folder there."""
    git = _git_helper().git
    settings = pinned.repo / ".claude" / "settings.local.json"
    worktree = tmp_path / "sample-linked-worktree"
    git(pinned.repo, "worktree", "add", "-q", "--detach", str(worktree), "HEAD")
    _by_hand(pinned, json.dumps({"schema": 1, "entry": "boundary-declaration", "written_at": "2026-01-02T03:04:05Z"}) + "\n")
    # With the main checkout's hooks gone, that launch arms the worktree's own file.
    settings.unlink()
    there = copy.copy(pinned)
    there.repo = worktree
    _launched_by_hand(there)
    # The main checkout's own arming is of an earlier segment, and its record names it: take that segment away.
    shutil.rmtree(pinned.state_root / "segments" / pinned.segment)
    if armed:
        moved = tmp_path / "sample-moved-worktree"
        git(pinned.repo, "worktree", "move", str(worktree), str(moved))
        there.repo, there.hook = moved, _hook_of(moved)
    else:
        git(pinned.repo, "worktree", "remove", "--force", str(worktree))
    said = " ".join(_rearm_refuses(pinned).split())
    assert "No checkout the segment records name as armed still exists" in said, said
    _names_the_step(said, "boundary-declaration", armed)
    if not armed:
        _followed(pinned, said, "boundary-declaration", armed)
        return
    assert f"in a Claude Code session opened in {os.path.realpath(there.repo)}" in said, said
    there.launched(_write(there, "Sample words.\n", kind="boundary-declaration", cwd=there.repo))
    entry = _entries(_log(pinned))[-1]
    printed = _launched_by_hand(pinned)
    assert entry["entry"] == "boundary-declaration" and printed["consumed"] == [_digest(entry)]
    assert _state(pinned)[0] == "entries" and settings.is_file()


# ---------------------------------------------------------------------------
# The states the step refuses, each beside the one a step away it records in
# ---------------------------------------------------------------------------


def test_nothing_to_clear_on_a_sound_pin(pin):
    pinned = pin()
    said = _refused(pinned, f"stands: {_COPY}\n", code=1)
    assert "the pin library reads this repository's pin as sound, so there is nothing to clear" in said, said
    assert "Do not make the same call again" in said, said
    _damaged(pinned, "pin-copies-that-differ")
    _ruled(pinned, _COPY)


def test_a_ruling_that_waits_is_the_only_one(pin):
    pinned = pin()
    _damaged(pinned, "pin-copies-that-differ")
    ruling = _ruled(pinned, _COPY)
    said = _refused(pinned, f"stands: {_HISTORY}\n", code=1)
    assert f"holds a broken-state ruling no launch has consumed, written at {ruling['written_at']}" in said, said
    assert "run preflight, whose segment launch consumes it" in said and "Do not make the same call again" in said, said
    _launched(pinned)
    # Consumed, it stands in the way of no later one.
    _edit_pin(_places(pinned)["pin-copy-2"], written_at="2026-01-01T00:00:09Z")
    assert _ruled(pinned, _HISTORY)["standing"] == _HISTORY


@pytest.mark.parametrize("other", ["pin-break-ruling", "boundary-declaration"])
def test_another_entry_that_waits_refuses_no_ruling(other, pin):
    """A pin-break ruling or a declaration that waits beside a broken pair stands in the way of no broken-state ruling,
    and the launch consumes both."""
    pinned = pin()
    _damaged(pinned, "histories-that-differ")
    waiting = {"schema": 1, "entry": other, "written_at": "2026-01-02T03:04:05Z"}
    _by_hand(pinned, json.dumps(waiting) + "\n")
    ruling = _ruled(pinned, _HISTORY)
    assert _launched(pinned)["consumed"] == [_digest(waiting), _digest(ruling)]
    assert _state(pinned) == ("entries", _SETS[_HISTORY])


@pytest.mark.parametrize("time", [{}, {"written_at": None}, {"written_at": " "}, {"written_at": 7}], ids=["none", "null", "blank", "no-text"])
def test_a_ruling_that_waits_and_gives_no_time(time, pin):
    pinned = pin()
    _damaged(pinned, "histories-that-differ")
    _by_hand(pinned, json.dumps({"schema": 1, "entry": _KIND, "entries": [], **time}) + "\n")
    assert "no launch has consumed, written at a time its entry does not give. " in _refused(pinned, f"stands: {_COPY}\n", code=1)


# A copy of preflight whose launch stops once pin copy 1 is written.
_STOPS = """
_sample_replace = record_io.replace


def _sample_replace_or_fail(path, record):
    if Path(path).name == "pin.json" and Path(path).parent.name == "pin":
        raise OSError(13, "Permission denied (seeded)", str(path))
    _sample_replace(path, record)


record_io.replace = _sample_replace_or_fail

"""


def test_a_pair_a_stopped_launch_left_is_the_launchs_to_complete(pin, tmp_path):
    pinned = pin()
    _by_hand(pinned, json.dumps({"schema": 1, "entry": "boundary-declaration", "written_at": "2026-01-02T03:04:05Z"}) + "\n")
    stops = _copy_of_scripts(tmp_path / "sample-stops") / "preflight_check.py"
    source, main = stops.read_text(encoding="utf-8"), 'if __name__ == "__main__":\n'
    assert source.count(main) == 1
    stops.write_text(source.replace(main, _STOPS + main), encoding="utf-8")
    stopped = pinned.fixture.run(script=stops, kernel_form=True)
    assert stopped.returncode == 1 and "Permission denied (seeded)" in stopped.stderr, stopped.stderr
    assert _state(pinned)[0] == "broken"
    pinned.hook = _hook_of(pinned.repo)
    pinned.script = stops.with_name("run_launch.py")
    said = _refused(pinned, f"stands: {_COPY}\n", code=1)
    assert "a segment launch that stopped while it wrote the pin left it so" in said, said
    assert "the launch that is due completes the pin" in said and "Do not make the same call again" in said, said
    # The same pair with the launch's own copy damaged is no stopped launch's any more: the ruling is recorded.
    _edit_pin(_places(pinned)["pin-copy-1"], written_at="2026-01-01T00:00:09Z", pin_digest="0" * 64)
    _ruled(pinned, _COPY)


@pytest.mark.parametrize("kind", _KINDS)
def test_a_newer_releases_record_ends_the_step(kind, pin):
    pinned = pin()
    _damaged(pinned, "histories-that-differ")
    path = _places(pinned)[kind]
    held = path.read_bytes()
    if kind.startswith("pin-copy"):
        _edit_pin(path, schema=2)
    else:
        path.write_bytes(held + b'{"schema":2}\n')
    said = _refused(pinned, f"stands: {_COPY}\n", code=1)
    assert str(path) in said and "a newer UCG release wrote this record" in said, said
    path.write_bytes(held)
    _ruled(pinned, _COPY)


# ---------------------------------------------------------------------------
# A ruling added by hand, and two that wait together
# ---------------------------------------------------------------------------

_HAND = {"schema": 1, "entry": _KIND, "written_at": "2026-01-02T03:04:05Z", "entries": ["sample-hand"]}


def test_a_ruling_added_by_hand_holds_no_made_up_value(pin):
    pinned = pin()
    _damaged(pinned, "histories-that-differ")
    _by_hand(pinned, json.dumps(_HAND) + "\n")
    _launched(pinned)
    opted = _entries(_places(pinned)[_COPY])[0]
    assert opted["step_log_entry"] == {"sha256": _digest(_HAND), "written_at": _HAND["written_at"]}
    assert _state(pinned) == ("entries", ["sample-hand"])


@pytest.mark.parametrize("last", ["the-steps", "the-operators-own"])
def test_the_last_of_two_rulings_stands(last, pin):
    pinned = pin()
    _damaged(pinned, "histories-that-differ")
    if last == "the-steps":
        # The step refuses beside a ruling that waits, so its own is moved below the operator's.
        ruling = _ruled(pinned, _COPY)
        _log(pinned).write_text(json.dumps(_HAND) + "\n" + _log(pinned).read_text(encoding="utf-8"), encoding="utf-8")
        expected, entries = [_digest(_HAND), _digest(ruling)], _SETS[_COPY]
    else:
        ruling = _ruled(pinned, _COPY)
        _by_hand(pinned, json.dumps(_HAND) + "\n")
        expected, entries = [_digest(ruling), _digest(_HAND)], ["sample-hand"]
    assert _launched(pinned)["consumed"] == expected
    opted = _entries(_places(pinned)[_COPY])[0]
    assert opted["step_log_entry"]["sha256"] == expected[-1] and _state(pinned) == ("entries", entries)


# ---------------------------------------------------------------------------
# The attended-step rules where no segment record holds a start path
# ---------------------------------------------------------------------------

_HEADLESS = {"session_id": "sample-headless-session"}
_NEW = {"session_id": "new-sample-session"}
_RUN = re.compile(r"`([^`]+)`")


def _run_of(pinned: _Pinned, session: str, **fields) -> dict:
    """The record of a run of the session `session`, in a segment that is no more, as a launch writes one."""
    run = {
        "schema": 1,
        "run_id": "epic-61-20260101T000000Z",
        "epic": "61",
        "segment": "seg-20260101T000000Z",
        "session_id": session,
        "pid": 2**31 - 1,
        "start_time": 1,
        "mode": "attended",
        "checkout": str(pinned.repo),
        "gate_profile": "light",
        "written_at": "2026-01-01T00:00:00Z",
        **fields,
    }
    pinned.runs.mkdir(exist_ok=True)
    (pinned.runs / f"{run['run_id']}.json").write_text(json.dumps(run), encoding="utf-8")
    return run


def _chained(pinned: _Pinned, *entries: dict) -> None:
    with open(pinned.chain_file, "a", encoding="utf-8") as chain:
        chain.writelines(json.dumps({"schema": 1, **entry}) + "\n" for entry in entries)


def _in_mid_story(pinned: _Pinned) -> None:
    run = _run_of(pinned, _stand_in().SESSION_ID)
    _chained(pinned, {"entry": "run-launch", **run})
    tip = pinned.state_root / "tip" / "seg-20260101T000000Z.jsonl"
    tip.write_text(json.dumps({"schema": 1, "entry": "story-start", "run_id": run["run_id"], "story": _FIRST}) + "\n", encoding="utf-8")


def _headless_by_its_record(pinned: _Pinned) -> None:
    _run_of(pinned, _HEADLESS["session_id"], mode="headless")


def _headless_by_the_chain(pinned: _Pinned) -> None:
    run = _run_of(pinned, _HEADLESS["session_id"], mode="headless")
    _chained(pinned, {"entry": "run-launch", **run})
    (pinned.runs / f"{run['run_id']}.json").unlink()


def _a_run_record_that_does_not_read(pinned: _Pinned) -> None:
    _run_of(pinned, "another-sample-session")
    (pinned.runs / "epic-61-20260101T000000Z.json").write_text("{a damaged sample\n", encoding="utf-8")


def _a_chain_that_does_not_read(pinned: _Pinned) -> None:
    pinned.chain_file.write_text('{"a damaged sample\n{"schema": 1, "entry": "run-end", "run_id": "sample"}\n', encoding="utf-8")


# Each state a session asks in, its hook input, the rule that refuses it, words of the deny, and whether a new session
# may answer while the state stands.
_ATTENDED = {
    "a-subagent": (lambda p: None, {"agent_id": "sample-agent"}, "G-attended-step-01", "a subagent or a workflow agent", True),
    "a-headless-run-of-an-earlier-segment-by-its-record": (_headless_by_its_record, _HEADLESS, "G-attended-step-02", "with mode headless", True),
    "a-headless-run-of-an-earlier-segment-by-the-chain": (_headless_by_the_chain, _HEADLESS, "G-attended-step-02", "with mode headless", True),
    "a-run-record-that-does-not-read": (_a_run_record_that_does_not_read, {}, "G-attended-step-02", "epic-61-20260101T000000Z", False),
    "a-chain-that-does-not-read": (_a_chain_that_does_not_read, {}, "G-attended-step-02", "run-history.jsonl", False),
    "a-session-in-mid-story": (_in_mid_story, {}, "G-attended-step-03", _FIRST, True),
}


@pytest.mark.parametrize("case", list(_ATTENDED))
def test_attended_step_rules_without_a_start_path(case, pin):
    pinned = pin()
    _damaged(pinned, "histories-that-differ")
    _leave_no_start_path(pinned.fixture, _NO_RECORD[0])
    before, changed, rule, words, another = _ATTENDED[case]
    command = shlex.join(_writer_words(pinned))
    assert _decision(pinned, command, **changed)[0] is None or case == "a-subagent"
    before(pinned)
    reason, slot = _decision(pinned, command, **changed)
    assert reason is not None and f"rule {rule}: " in reason and words in reason and not slot, reason
    # The way out is another session, and no call the guard refuses here: the end of a run is one.
    assert "a new Claude Code session" in reason and "--end" not in reason and "None" not in reason, reason
    [named] = [found for found in _RUN.findall(reason) if found.startswith(pinned.start)]
    assert named == shlex.join([pinned.start, *_KERNEL_FLAGS, str(pinned.script.with_name(_WRITER))]), reason
    answered = _decision(pinned, command, **_NEW)[0]
    assert (answered is None) is another, answered


# ---------------------------------------------------------------------------
# What a launch does with a history copy it cannot keep, and with a pair one entry cannot clear
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("what", ["a-pipe", "a-folder", "a-link-that-leads-nowhere"])
def test_a_history_copy_that_is_no_file_is_named_and_left(what, pin):
    pinned = pin()
    _damaged(pinned, "histories-that-differ")
    path = _places(pinned)[_HISTORY]
    path.unlink()
    {"a-pipe": os.mkfifo, "a-folder": Path.mkdir, "a-link-that-leads-nowhere": lambda at: at.symlink_to(at.with_name("sample-absent"))}[what](path)
    _ruled(pinned, _COPY)
    files = {name: data for name, data in pinned.files().items() if name != str(path)}
    said = _preflight_refuses(pinned)
    assert str(path) in said and "is no regular file" in said and "move it" in said, said
    assert {name: data for name, data in pinned.files().items() if name != str(path)} == files
    path.rmdir() if what == "a-folder" else os.unlink(path)
    _launched(pinned)
    assert _state(pinned) == ("entries", _SETS[_COPY])


# A copy of the scripts whose launch leaves a second pin copy that is there as it stands.
_WRITES_ONE_PIN_COPY = """

_write_both_pin_copies = write_pin


def write_pin(common_dir, manifest, **named):
    \"\"\"An invented fault.\"\"\"
    second = record_path("pin-copy-2", common_dir)
    held = second.read_bytes() if second.exists() else None
    pin = _write_both_pin_copies(common_dir, manifest, **named)
    if held is not None:
        second.write_bytes(held)
    return pin
"""


@pytest.mark.parametrize("damage", ["histories-that-differ", "pin-copies-that-differ", "seeded-pin-copies-that-differ"])
def test_a_waiting_pin_break_clears_no_broken_pair(damage, pin, tmp_path):
    """A launch is refused over a broken pair a pin-break ruling alone waits beside, whether or not the histories agree,
    and writes nothing; the launch a broken-state ruling lets through consumes both and clears it, where it writes both
    pin copies."""
    if damage.startswith("seeded-"):
        scripts = _copy_of_scripts(tmp_path / "sample-seeded")
        with open(scripts / "lib" / "pin_common.py", "a", encoding="utf-8") as module:
            module.write(_WRITES_ONE_PIN_COPY)
        pinned = pin(scripts)
        _damaged(pinned, damage.removeprefix("seeded-"))
        _by_hand(pinned, json.dumps({"schema": 1, "entry": "pin-break-ruling", "written_at": "2026-01-02T03:04:05Z"}) + "\n")
        _ruled(pinned, _HISTORY)
        _launched(pinned)
        assert _state(pinned) == ("broken", [])
        return
    pinned = pin()
    _damaged(pinned, damage)
    _by_hand(pinned, json.dumps({"schema": 1, "entry": "pin-break-ruling", "written_at": "2026-01-02T03:04:05Z"}) + "\n")
    files = pinned.files()
    _names_the_step(_preflight_refuses(pinned), _KIND, True)
    assert pinned.files() == files and _state(pinned) == ("broken", [])
    _ruled(pinned, _HISTORY)
    _launched(pinned)
    assert _state(pinned) == ("entries", _SETS[_HISTORY] if damage == "histories-that-differ" else [_SHARED])


# ---------------------------------------------------------------------------
# A refusal where an entry that waits already lets the launch clear the pair
# ---------------------------------------------------------------------------

_WAITS = {
    "a-broken-state-ruling": (_HAND, "histories-that-differ", True),
    "a-pin-break-ruling-over-pin-copies-that-differ": ({**_HAND, "entry": "pin-break-ruling"}, "pin-copies-that-differ", False),
    "a-pin-break-ruling-over-histories-that-differ": ({**_HAND, "entry": "pin-break-ruling"}, "histories-that-differ", False),
    "a-declaration-over-histories-that-differ": ({**_HAND, "entry": "boundary-declaration"}, "histories-that-differ", False),
}


@pytest.mark.parametrize("case", list(_WAITS))
def test_a_refusal_names_the_launch_alone_where_an_entry_waits(case, pin, tmp_path):
    waiting, damage, clears = _WAITS[case]
    pinned = pin()
    _damaged(pinned, damage)
    _break(pinned.fixture, tmp_path, "stop-hook-alone-in-the-uv-run-form", pinned.start, str(_common(pinned)))
    _names_the_step(_rearm_refuses(pinned), _KIND, True)
    _by_hand(pinned, json.dumps(waiting) + "\n")
    said = " ".join(_rearm_refuses(pinned).split())
    if not clears:
        _names_the_step(said, _KIND, True)
        return
    assert "/ucg-resolve" not in said and "the operator appends" not in said, said
    assert f"the step log already holds a {waiting['entry'].replace('-ruling', ' ruling')}" in said, said
    assert "preflight's segment launch" in said, said
    _launched(pinned)
    assert _state(pinned)[0] == "entries"


def test_another_interpreter_is_told_from_the_armed_one(pin, tmp_path):
    """The guard lets the writer through on the start path its own command names, and on no other, even one that is the
    same version of Python at another place."""
    pinned = pin()
    _damaged(pinned, "histories-that-differ")
    _leave_no_start_path(pinned.fixture, _NO_RECORD[0])
    words = _writer_words(pinned)
    other = _other_interpreter(tmp_path / "sample-other-python")
    assert _decision(pinned, shlex.join(words)) == (None, True)
    reason, slot = _decision(pinned, shlex.join([str(other), *words[1:]]))
    assert reason is not None and not slot
