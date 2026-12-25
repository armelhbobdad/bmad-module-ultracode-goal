#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for lib/pin_common.py, the pin library: the witnesses of a pin, the
opt-in state read from them, and the pin and pin-history writer.

- `has_pin` is true when any one witness exists: pin copy 1 or its pin-history
  copy in the common dir's `ucg/` folder, pin copy 2 or the pin history under
  the state root, or an entry carrying a pin digest in the run-history chain or
  in a segment record. The dated old pin-history copies are no witness. A
  pin file in a folder that cannot be searched counts as one.
- `opt_in_state` reads `never` only when no witness exists; `broken` when
  either pair (the two pin copies, the two pin-history copies) is not both
  present, readable and agreeing, when pin copy 1 cannot be read, and when pin
  copy 1 records another common dir than the current one (a moved or a copied
  repository folder); and otherwise the entries folded by name, in pin-history
  order, from the entries of class `opt-in` alone.
- Two pin-history copies agree when they are byte-equal, or when one is the
  other plus one final complete line whose hash the current segment's record
  holds, the carrier written before the append. The current segment is the
  latest segment folder that holds a readable record: past a later folder
  that holds none, the earlier record's hash still makes the copies agree.
- Every pin-history append writes the common-dir copy first, then the
  state-root copy. From no history copies, it makes the state-root copy exist
  empty before the first entry, so an append stopped after each write leaves
  copies that read as they did before it began or that agree. An append that
  stopped between its two writes is mended by the next one in the same
  segment, or by the leveling a launch runs before it opens a later one,
  which leaves the copies byte-equal; an absent copy beside one holding
  entries is left absent and reads broken.
- The mend takes only the line the current segment's record carries, as the
  reader does: a line only an earlier segment's record carries, added to one
  copy, is never appended to the other, and the pair stays broken
  (`test_mend_takes_only_the_current_segment_line`).

The module is loaded inside each test's body, never at import time. Every
repository here is a real one the shared helper `tests/ucg_git.py` makes in a
temporary folder, with no global or system git configuration; the state root's
base is moved into the test's own folder, and every key, entry and name is
invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]

# Invented segment ids, in the order they started.
_SEGMENT = "seg-20260101T000000Z"
_LATER_SEGMENT = "seg-20260101T000100Z"
# An invented pin digest and an invented manifest.
_DIGEST = "ab" * 32
_MANIFEST = {"digest": _DIGEST, "inputs": {"sample-input": {"sha256": "cd" * 32, "entries": []}}}


def _on_path() -> None:
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))


def _pin():
    """The pin library, loaded inside a test's body."""
    _on_path()
    from lib import pin_common

    return pin_common


def _records():
    _on_path()
    from lib import ucg_records

    return ucg_records


def _record_io():
    _on_path()
    from lib import record_io

    return record_io


def _git_helper():
    if str(_SCRIPTS / "tests") not in sys.path:
        sys.path.insert(0, str(_SCRIPTS / "tests"))
    import ucg_git

    return ucg_git


@pytest.fixture(autouse=True)
def _base_moved_off_the_account_home(tmp_path, monkeypatch):
    """No test here resolves under the account home."""
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "moved-base"))


def _repository(path: Path) -> Path:
    """A real repository with no global or system configuration: its git common dir."""
    _git_helper().init(path)
    return _records().find_common_dir(path)


# ---------------------------------------------------------------------------
# Pin-history entries and a sound pin
# ---------------------------------------------------------------------------


def _launch(reason: str = "first-launch", **extra) -> dict:
    return {"schema": 1, "class": "launch", "reason": reason, "pin_digest": _DIGEST, **extra}


def _opt_in(entries, **extra) -> dict:
    return {"schema": 1, "class": "opt-in", "reason": "broken-state-ruling", "entries": entries, **extra}


def _ruling(**extra) -> dict:
    return {"schema": 1, "class": "ruling", "reason": "pin-break", "pin_digest": _DIGEST, **extra}


def _line(entry: dict) -> bytes:
    """An entry as a pin-history copy holds it: one line, its line break included."""
    return _record_io().encode_line(entry)


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _segment_record(common_dir: Path, segment: str) -> Path:
    return _records().record_path("segment-record", common_dir, segment_id=segment, name=_pin().SEGMENT_RECORD)


def _carry(common_dir: Path, segment: str, hashes: list[str], **extra) -> None:
    """An entry of the segment record of `segment` carrying `hashes`, as the launch writes it before its appends."""
    record = _segment_record(common_dir, segment)
    record.parent.mkdir(parents=True, exist_ok=True)
    _record_io().append(
        record,
        {"schema": 1, "entry": "launch", "segment": segment, "pin_digest": _DIGEST, "pin_history_hashes": hashes, **extra},
    )


def _sound_pin(common_dir: Path, history: list[dict], *, carried: tuple[str, ...] = ()) -> None:
    """Both pin copies, the segment record carrying each entry's hash (and `carried`), then each entry appended."""
    pin = _pin()
    pin.write_pin(common_dir, _MANIFEST, segment_id=_SEGMENT, ucg_version="9.0.0")
    _carry(common_dir, _SEGMENT, [pin.entry_hash(entry) for entry in history] + list(carried))
    for entry in history:
        pin.append_history(common_dir, entry)


def _paths(common_dir: Path) -> dict[str, Path]:
    records = _records()
    return {
        kind: records.record_path(kind, common_dir)
        for kind in ("pin-copy-1", "pin-copy-2", "pin-history-copy", "pin-history", "run-history")
    }


def _state(common_dir: Path) -> tuple:
    """What opt_in_state reads, as (state, entries)."""
    found = _pin().opt_in_state(common_dir)
    return found.state, tuple(found.entries)


# ---------------------------------------------------------------------------
# The witnesses, one at a time
# ---------------------------------------------------------------------------


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _seed_witness(common_dir: Path, case: str) -> None:
    """Make the repository hold the one witness (or the near miss) `case` names, and nothing else."""
    records, paths = _records(), _paths(common_dir)
    pin_record = json.dumps({"schema": 1, "common_dir": str(common_dir), "pin_digest": _DIGEST}).encode() + b"\n"
    if case == "pin-copy-1":
        _write(paths["pin-copy-1"], pin_record)
    elif case == "pin-copy-2":
        _write(paths["pin-copy-2"], pin_record)
    elif case == "pin-history-copy-in-the-common-dir":
        _write(paths["pin-history-copy"], _line(_launch()))
    elif case == "pin-history-under-the-state-root":
        _write(paths["pin-history"], _line(_launch()))
    elif case == "run-history-entry-carrying-a-pin-digest":
        _write(paths["run-history"], _line({"schema": 1, "entry": "run-launch"}) + _line({"schema": 1, "pin_digest": _DIGEST}))
    elif case == "segment-record-entry-carrying-a-pin-digest":
        _write(_segment_record(common_dir, _SEGMENT), _line({"schema": 1, "entry": "launch", "pin_digest": _DIGEST}))
    elif case == "run-history-that-cannot-be-read":
        paths["run-history"].mkdir(parents=True)
    elif case == "segment-record-that-cannot-be-read":
        _segment_record(common_dir, _SEGMENT).mkdir(parents=True)
    elif case == "segments-folder-that-cannot-be-listed":
        _write(_segment_record(common_dir, _SEGMENT).parent.parent, b"not a folder\n")
    elif case == "pin-folder-that-cannot-be-searched":
        # The state root's pin folder, holding pin copy 2, with no search permission: its files cannot be looked up.
        _write(paths["pin-copy-2"], pin_record)
        paths["pin-copy-2"].parent.chmod(0o600)
    elif case == "nothing":
        pass
    elif case == "run-history-entries-carrying-no-pin-digest":
        _write(paths["run-history"], _line({"schema": 1, "entry": "run-launch"}) + _line({"schema": 1, "pin_digest": ""}) + b"[1]\n")
    elif case == "segment-record-entries-carrying-no-pin-digest":
        _write(_segment_record(common_dir, _SEGMENT), _line({"schema": 1, "entry": "interpreter"}) + b"not json\n")
    elif case == "dated-old-pin-history-copies-only":
        _write(records.record_path("old-pin-history-copy", common_dir, date="20260101"), _line(_launch()))
        _write(records.record_path("old-pin-history", common_dir, date="20260101"), _line(_launch()))
    elif case == "another-record-of-a-segment-carrying-a-pin-digest":
        other = records.record_path("segment-record", common_dir, segment_id=_SEGMENT, name="sample-other-record")
        _write(other, _line({"schema": 1, "pin_digest": _DIGEST}))
    elif case == "a-folder-under-segments-no-segment-takes":
        hidden = _segment_record(common_dir, _SEGMENT).parent.parent / ".sample-hidden"
        _write(hidden / f"{_pin().SEGMENT_RECORD}.jsonl", _line({"schema": 1, "pin_digest": _DIGEST}))
    else:  # pragma: no cover - a table typo
        raise AssertionError(case)


# Each case alone, and whether it is a witness.
_WITNESSES = {
    "pin-copy-1": True,
    "pin-copy-2": True,
    "pin-history-copy-in-the-common-dir": True,
    "pin-history-under-the-state-root": True,
    "run-history-entry-carrying-a-pin-digest": True,
    "segment-record-entry-carrying-a-pin-digest": True,
    "run-history-that-cannot-be-read": True,
    "segment-record-that-cannot-be-read": True,
    "segments-folder-that-cannot-be-listed": True,
    "pin-folder-that-cannot-be-searched": True,
    "nothing": False,
    "run-history-entries-carrying-no-pin-digest": False,
    "segment-record-entries-carrying-no-pin-digest": False,
    "dated-old-pin-history-copies-only": False,
    "another-record-of-a-segment-carrying-a-pin-digest": False,
    "a-folder-under-segments-no-segment-takes": False,
}


# The cases that take a folder's search permission away: an account that bypasses permissions cannot hold them.
_PERMISSION_CASES = ("pin-folder-that-cannot-be-searched",)


@pytest.fixture
def _searchable_again(tmp_path):
    """Give every folder below the test's folder its search permission back once the test ends."""
    yield
    for current, dirs, _files in os.walk(tmp_path):
        for name in dirs:
            os.chmod(os.path.join(current, name), 0o700)


def _skip_without_permissions(case: str) -> None:
    if case in _PERMISSION_CASES and os.geteuid() == 0:
        pytest.skip("an account that bypasses permissions searches every folder")


@pytest.mark.parametrize("case", list(_WITNESSES))
def test_has_pin_any_witness(case, tmp_path, _searchable_again):
    _skip_without_permissions(case)
    common_dir = _repository(tmp_path / "repository")
    _seed_witness(common_dir, case)
    assert _pin().has_pin(common_dir) is _WITNESSES[case], case


@pytest.mark.parametrize("case", [*_WITNESSES, "sound-pin"])
def test_never_only_without_witness(case, tmp_path, _searchable_again):
    _skip_without_permissions(case)
    common_dir = _repository(tmp_path / "repository")
    if case == "sound-pin":
        _sound_pin(common_dir, [_launch()])
        assert _state(common_dir) == ("entries", ())
        return
    _seed_witness(common_dir, case)
    state, entries = _state(common_dir)
    if _WITNESSES[case]:
        # A witness with no sound pin beside it: never `never`.
        assert (state, entries) == ("broken", ()), case
    else:
        assert (state, entries) == ("never", ()), case


# ---------------------------------------------------------------------------
# The broken state
# ---------------------------------------------------------------------------


def _moved_or_copied(common_dir: Path, tmp_path: Path, how: str) -> Path:
    """The repository folder moved or copied, its state root copied along: the new folder's common dir."""
    records = _records()
    old_root = records.state_root(common_dir)
    folder = common_dir.parent
    other = tmp_path / f"{how}-repository"
    if how == "moved":
        folder.rename(other)
    else:
        shutil.copytree(folder, other, symlinks=True)
    current = records.find_common_dir(other)
    new_root = records.state_root(current)
    assert new_root != old_root and new_root.parent == old_root.parent
    shutil.copytree(old_root, new_root, symlinks=True)
    return current


_BROKEN = [
    "pin-copy-1-missing",
    "pin-copy-2-missing",
    "pin-copies-differ",
    "pin-copy-1-unreadable",
    "pin-copy-1-a-folder",
    "pin-copy-2-a-folder",
    "pin-history-copy-a-folder",
    "pin-history-a-folder",
    "pin-copy-1-no-json-object",
    "pin-copy-1-without-a-state-root",
    "pin-copy-1-naming-a-state-root-that-is-not-absolute",
    "pin-copy-1-without-the-common-dir-it-serves",
    "pin-copy-1-records-another-common-dir-moved-repository",
    "pin-copy-1-records-another-common-dir-copied-repository",
    "pin-history-copy-in-the-common-dir-missing",
    "pin-history-under-the-state-root-missing",
    "pin-history-copies-disagree",
    "pin-history-copies-equal-but-no-entries",
]


# Pin copy 1 in a form no state root can be read from, both copies holding it, so the pair agrees.
_PIN_COPY_1_FORMS = {
    "pin-copy-1-no-json-object": lambda record: list(record.items()),
    "pin-copy-1-without-a-state-root": lambda record: {key: value for key, value in record.items() if key != "state_root"},
    "pin-copy-1-naming-a-state-root-that-is-not-absolute": lambda record: {**record, "state_root": "repos/sample-key"},
    "pin-copy-1-without-the-common-dir-it-serves": lambda record: {
        key: value for key, value in record.items() if key != "common_dir"
    },
}


@pytest.mark.parametrize("case", ["sound-pin", *_BROKEN])
def test_broken_cases(case, tmp_path):
    common_dir = _repository(tmp_path / "repository")
    _sound_pin(common_dir, [_launch(), _opt_in(["sample-entry-on"])])
    paths = _paths(common_dir)
    if case == "pin-copy-1-missing":
        paths["pin-copy-1"].unlink()
    elif case == "pin-copy-2-missing":
        paths["pin-copy-2"].unlink()
    elif case == "pin-copies-differ":
        record = json.loads(paths["pin-copy-2"].read_text(encoding="utf-8"))
        record["pin_digest"] = "ef" * 32
        paths["pin-copy-2"].write_text(json.dumps(record) + "\n", encoding="utf-8")
    elif case == "pin-copy-1-unreadable":
        # Both copies hold the same bytes, so the pair agrees: pin copy 1 alone cannot be read.
        for kind in ("pin-copy-1", "pin-copy-2"):
            paths[kind].write_bytes(b"{this is no record\n")
    elif case in ("pin-copy-1-a-folder", "pin-copy-2-a-folder", "pin-history-copy-a-folder", "pin-history-a-folder"):
        # A folder in the file's place: reading it fails whatever the account's permissions.
        kind = case[: -len("-a-folder")]
        paths[kind].unlink()
        paths[kind].mkdir()
    elif case in _PIN_COPY_1_FORMS:
        form = _PIN_COPY_1_FORMS[case](json.loads(paths["pin-copy-1"].read_text(encoding="utf-8")))
        for kind in ("pin-copy-1", "pin-copy-2"):
            paths[kind].write_text(json.dumps(form) + "\n", encoding="utf-8")
        assert _paths(common_dir) == paths, "the pin copies stand where they stood"
    elif case.endswith("moved-repository") or case.endswith("copied-repository"):
        how = "moved" if case.endswith("moved-repository") else "copied"
        original = common_dir
        common_dir = _moved_or_copied(common_dir, tmp_path, how)
        moved_paths = _paths(common_dir)
        # Everything agrees but the common dir pin copy 1 records.
        assert moved_paths["pin-copy-1"].read_bytes() == moved_paths["pin-copy-2"].read_bytes()
        assert moved_paths["pin-history-copy"].read_bytes() == moved_paths["pin-history"].read_bytes()
        if how == "copied":
            assert _state(original) == ("entries", ("sample-entry-on",)), "the original folder keeps its pin"
    elif case == "pin-history-copy-in-the-common-dir-missing":
        paths["pin-history-copy"].unlink()
    elif case == "pin-history-under-the-state-root-missing":
        paths["pin-history"].unlink()
    elif case == "pin-history-copies-disagree":
        data = paths["pin-history"].read_bytes()
        paths["pin-history"].write_bytes(data.replace(b"sample-entry-on", b"sample-entry-no"))
    elif case == "pin-history-copies-equal-but-no-entries":
        for kind in ("pin-history-copy", "pin-history"):
            paths[kind].write_bytes(b"this is no entry\n" + _line(_launch()))
    assert _pin().has_pin(common_dir), "the damaged pin still has a witness"
    if case == "sound-pin":
        assert _state(common_dir) == ("entries", ("sample-entry-on",))
    else:
        assert _state(common_dir) == ("broken", ()), case


@pytest.mark.parametrize("case", ["a-newer-pin", "a-newer-pin-history-entry"])
def test_newer_pin_refused(case, tmp_path):
    """A pin or a pin-history entry a newer release wrote is refused, naming the way out, never read as damaged."""
    record_io = _record_io()
    common_dir = _repository(tmp_path / "repository")
    _sound_pin(common_dir, [_launch()])
    paths = _paths(common_dir)
    if case == "a-newer-pin":
        record = json.loads(paths["pin-copy-1"].read_text(encoding="utf-8"))
        record["schema"] = 2
        for kind in ("pin-copy-1", "pin-copy-2"):
            paths[kind].write_text(json.dumps(record) + "\n", encoding="utf-8")
    else:
        newer = json.dumps({**_opt_in(["sample-entry-on"]), "schema": 2}) + "\n"
        for kind in ("pin-history-copy", "pin-history"):
            with paths[kind].open("a", encoding="utf-8") as log:
                log.write(newer)
    with pytest.raises(record_io.NewerSchemaError) as refusal:
        _pin().opt_in_state(common_dir)
    assert "install that release or a later one" in str(refusal.value)


# ---------------------------------------------------------------------------
# When two pin-history copies agree
# ---------------------------------------------------------------------------

_EXTRA = _opt_in(["sample-entry-on"])
_SECOND_EXTRA = _opt_in(["sample-second-entry-on"])

# Each case: (the state read, the entries folded). Each copy is read by the log rule first: a piece an append cut off
# part-way at its end, and a run a cut-line entry right after it names, are left out.
_AGREEMENT = {
    "byte-equal": ("entries", ()),
    "common-dir-copy-one-held-line-longer": ("entries", ("sample-entry-on",)),
    "state-root-copy-one-held-line-longer": ("entries", ("sample-entry-on",)),
    "one-line-longer-no-carrier-holds-its-hash": ("broken", ()),
    "one-line-longer-its-hash-held-by-an-earlier-segment-only": ("broken", ()),
    "two-lines-longer-each-hash-held": ("broken", ()),
    "two-lines-longer-their-joint-hash-held": ("broken", ()),
    "one-final-piece-without-its-line-break": ("entries", ()),
    "one-whole-line-then-part-of-another-their-joint-hash-held": ("broken", ()),
    "one-held-line-then-part-of-another": ("entries", ("sample-entry-on",)),
    "shorter-copy-ending-inside-a-line": ("broken", ()),
    "shorter-copy-ending-inside-a-held-line": ("entries", ("sample-entry-on",)),
    "a-piece-cut-off-in-one-copy-then-a-line-appended-to-both": ("entries", ("sample-entry-on",)),
    "a-cut-line-entry-naming-other-bytes-than-the-run-before-it": ("broken", ()),
    "same-length-copies-differing-then-one-held-line": ("broken", ()),
    "one-held-line-longer-a-later-folder-no-segment-takes": ("entries", ("sample-entry-on",)),
    "one-held-line-longer-beside-entries-carrying-no-list-of-hashes": ("entries", ("sample-entry-on",)),
    "one-line-longer-no-segment-folder": ("broken", ()),
    "one-line-longer-held-only-in-a-folder-no-segment-takes": ("broken", ()),
    "one-held-line-longer-past-a-later-folder-holding-no-record": ("entries", ("sample-entry-on",)),
    "one-line-longer-the-current-segment-record-damaged": ("broken", ()),
}


@pytest.mark.parametrize("case", list(_AGREEMENT))
def test_history_agreement_rule(case, tmp_path):
    common_dir = _repository(tmp_path / "repository")
    extra, second = _line(_EXTRA), _line(_SECOND_EXTRA)
    held = {
        "common-dir-copy-one-held-line-longer": [_hash(extra)],
        "state-root-copy-one-held-line-longer": [_hash(extra)],
        "two-lines-longer-each-hash-held": [_hash(extra), _hash(second)],
        "two-lines-longer-their-joint-hash-held": [_hash(extra + second)],
        "one-final-piece-without-its-line-break": [_hash(extra[:-1])],
        "one-whole-line-then-part-of-another-their-joint-hash-held": [_hash(extra + second[:-1])],
        "one-held-line-then-part-of-another": [_hash(extra)],
        "shorter-copy-ending-inside-a-line": [_hash(extra[10:])],
        "shorter-copy-ending-inside-a-held-line": [_hash(extra)],
        "same-length-copies-differing-then-one-held-line": [_hash(extra)],
        "one-held-line-longer-a-later-folder-no-segment-takes": [_hash(extra)],
        "one-held-line-longer-beside-entries-carrying-no-list-of-hashes": [_hash(extra)],
        "one-line-longer-no-segment-folder": [_hash(extra)],
        "one-line-longer-held-only-in-a-folder-no-segment-takes": [_hash(extra)],
        "one-held-line-longer-past-a-later-folder-holding-no-record": [_hash(extra)],
        "one-line-longer-the-current-segment-record-damaged": [_hash(extra)],
    }.get(case, [])
    _sound_pin(common_dir, [_launch()], carried=tuple(held))
    paths = _paths(common_dir)
    common, state = paths["pin-history-copy"], paths["pin-history"]

    def add(path: Path, data: bytes) -> None:
        with path.open("ab") as log:
            log.write(data)

    if case == "state-root-copy-one-held-line-longer":
        add(state, extra)
    elif case in ("common-dir-copy-one-held-line-longer", "one-line-longer-no-carrier-holds-its-hash"):
        add(common, extra)
    elif case == "one-held-line-longer-a-later-folder-no-segment-takes":
        # A folder whose name sorts after every segment id: the current segment is still the latest segment id.
        (_segment_record(common_dir, _SEGMENT).parent.parent / "z-sample-folder").mkdir()
        add(common, extra)
    elif case == "one-held-line-longer-beside-entries-carrying-no-list-of-hashes":
        _record_io().append(_segment_record(common_dir, _SEGMENT), {"schema": 1, "entry": "interpreter"})
        _carry(common_dir, _SEGMENT, "sample-no-list")
        _carry(common_dir, _SEGMENT, [{"sample": 1}, 7])
        add(common, extra)
    elif case == "one-line-longer-no-segment-folder":
        shutil.rmtree(_segment_record(common_dir, _SEGMENT).parent.parent)
        add(common, extra)
    elif case == "one-line-longer-held-only-in-a-folder-no-segment-takes":
        # The only record carrying the hash stands in a folder whose name is no segment id.
        segments = _segment_record(common_dir, _SEGMENT).parent.parent
        (segments / _SEGMENT).rename(segments / "None")
        add(common, extra)
    elif case == "one-held-line-longer-past-a-later-folder-holding-no-record":
        # A later segment folder that holds no record is no segment's yet: the current segment is the one that holds
        # a readable record, whose record carries the hash.
        _segment_record(common_dir, _LATER_SEGMENT).parent.mkdir()
        add(common, extra)
    elif case == "one-line-longer-the-current-segment-record-damaged":
        # A line that is no entry, then a whole one no append wrote: no cut-line entry names the damage.
        add(_segment_record(common_dir, _SEGMENT), b"this is no entry\n" + _line({"schema": 1, "entry": "interpreter"}))
        add(common, extra)
    elif case == "one-line-longer-its-hash-held-by-an-earlier-segment-only":
        # The earlier segment's record holds the hash; the current segment's record does not.
        _carry(common_dir, _SEGMENT, [_hash(extra)])
        _carry(common_dir, _LATER_SEGMENT, [])
        add(common, extra)
    elif case in ("two-lines-longer-each-hash-held", "two-lines-longer-their-joint-hash-held"):
        add(common, extra + second)
    elif case == "one-final-piece-without-its-line-break":
        add(common, extra[:-1])
    elif case in ("one-whole-line-then-part-of-another-their-joint-hash-held", "one-held-line-then-part-of-another"):
        add(common, extra + second[:-1])
    elif case in ("shorter-copy-ending-inside-a-line", "shorter-copy-ending-inside-a-held-line"):
        # The rest of the cut line is held, and is no whole line on its own; the whole line is held in the second case.
        add(common, extra)
        add(state, extra[:10])
    elif case == "a-piece-cut-off-in-one-copy-then-a-line-appended-to-both":
        # The next append names the piece before its own line, in the copy that holds it alone.
        add(common, second[:15])
        for path in (common, state):
            _record_io().append(path, _EXTRA)
        assert b'"cut_line"' in common.read_bytes()
    elif case == "a-cut-line-entry-naming-other-bytes-than-the-run-before-it":
        add(common, second[:15])
        _record_io().append(common, _EXTRA)
        _record_io().append(state, _EXTRA)
        data = common.read_bytes()
        named = json.loads(data.splitlines()[-2])["cut_line"]["sha256"]
        common.write_bytes(data.replace(named.encode(), b"0" * len(named)))
    elif case == "same-length-copies-differing-then-one-held-line":
        first, other = _line(_opt_in(["sample-a-on"])), _line(_opt_in(["sample-b-on"]))
        assert len(first) == len(other) and first != other
        _carry(common_dir, _SEGMENT, [_hash(first), _hash(other), _hash(extra)])
        add(common, first + extra)
        add(state, other)
    if case == "byte-equal":
        assert common.read_bytes() == state.read_bytes()
    else:
        assert common.read_bytes() != state.read_bytes()
    assert _state(common_dir) == _AGREEMENT[case], case


# ---------------------------------------------------------------------------
# The fold
# ---------------------------------------------------------------------------

_FOLDS = {
    "opt-in-entries-in-pin-history-order": (
        [_launch(), _opt_in(["sample-b-on", "sample-a-on"]), _opt_in(["sample-c-on"])],
        ("entries", ("sample-b-on", "sample-a-on", "sample-c-on")),
    ),
    "a-name-again-folds-at-its-first-place": (
        [_launch(), _opt_in(["sample-a-on"]), _opt_in(["sample-b-on", "sample-a-on"])],
        ("entries", ("sample-a-on", "sample-b-on")),
    ),
    "entries-of-other-classes-left-out": (
        [_launch(entries=["sample-x-on"]), _opt_in(["sample-a-on"]), _ruling(entries=["sample-y-on"])],
        ("entries", ("sample-a-on",)),
    ),
    "no-opt-in-entry": ([_launch(), _ruling()], ("entries", ())),
    "an-opt-in-entry-whose-entries-are-no-list": ([_launch(), _opt_in("sample-a-on")], ("broken", ())),
    "an-opt-in-entry-with-a-name-that-is-no-string": ([_launch(), _opt_in(["sample-a-on", 7])], ("broken", ())),
}


@pytest.mark.parametrize("case", list(_FOLDS))
def test_fold_order(case, tmp_path):
    history, expected = _FOLDS[case]
    common_dir = _repository(tmp_path / "repository")
    _sound_pin(common_dir, history)
    assert _state(common_dir) == expected, case


# What each sample feature uses live, and where it stands.
_LIVE_FILES = {
    "release-gate-row-file": ("sample-release-gate-rows-on", "project", "docs/sample-release-gate-rows.md"),
    "criteria-of-record-folder": ("sample-criteria-of-record-on", "state-root", "records"),
    "check-profile": ("sample-profile-required", "state-root", "profile/sample-profile.json"),
}


@pytest.mark.parametrize("case", list(_LIVE_FILES))
def test_fold_reads_pin_not_live_file(case, tmp_path):
    name, home, relative = _LIVE_FILES[case]
    common_dir = _repository(tmp_path / "repository")
    _sound_pin(common_dir, [_launch(), _opt_in([name])])
    base = common_dir.parent if home == "project" else _records().state_root(common_dir)
    live = base / relative
    if live.suffix:
        live.parent.mkdir(parents=True, exist_ok=True)
        live.write_text("sample row\n", encoding="utf-8")
    else:
        live.mkdir(parents=True)
        (live / "sample-record.json").write_text('{"schema":1}\n', encoding="utf-8")
    before = _state(common_dir)
    assert before == ("entries", (name,))
    if live.is_dir():
        shutil.rmtree(live)
    else:
        live.unlink()
    assert not live.exists()
    assert _state(common_dir) == before, "deleting the live file turned the entry off"


# ---------------------------------------------------------------------------
# The order of a pin-history append
# ---------------------------------------------------------------------------

_APPENDS = {
    "both-copies-written": None,
    "failure-between-the-two-writes-the-carrier-written": 2,
    "failure-between-the-two-writes-no-carrier": 2,
    "failure-at-the-first-write": 1,
}


@pytest.mark.parametrize("case", list(_APPENDS))
def test_append_order(case, tmp_path, monkeypatch):
    pin, record_io = _pin(), _record_io()
    common_dir = _repository(tmp_path / "repository")
    _sound_pin(common_dir, [_launch()])
    paths = _paths(common_dir)
    entry = _opt_in(["sample-entry-on"])
    if case != "failure-between-the-two-writes-no-carrier":
        # The carrier is written before the append, as the launch writes it.
        _carry(common_dir, _SEGMENT, [pin.entry_hash(entry)])
    written: list[Path] = []
    failing = _APPENDS[case]
    real_append = record_io.append

    def append(path, record):
        written.append(Path(path))
        if len(written) == failing:
            raise OSError(28, "No space left on device (a stand-in failure)")
        return real_append(path, record)

    monkeypatch.setattr(record_io, "append", append)
    if failing is None:
        assert pin.append_history(common_dir, entry) == _hash(_line(entry))
    else:
        with pytest.raises(OSError):
            pin.append_history(common_dir, entry)
    monkeypatch.setattr(record_io, "append", real_append)
    common, state = paths["pin-history-copy"].read_bytes(), paths["pin-history"].read_bytes()
    if case == "failure-at-the-first-write":
        assert written == [paths["pin-history-copy"]], "the common-dir copy is written first"
        assert common == state
        assert _state(common_dir) == ("entries", ())
        return
    assert written == [paths["pin-history-copy"], paths["pin-history"]], "the common-dir copy first, then the state root's"
    if case == "both-copies-written":
        assert common == state
        assert _state(common_dir) == ("entries", ("sample-entry-on",))
        return
    # The failure left the common-dir copy one line longer: the copies agree only by the carrier.
    assert common == state + _line(entry)
    expected = ("entries", ("sample-entry-on",)) if case.endswith("the-carrier-written") else ("broken", ())
    assert _state(common_dir) == expected


class _Stopped(Exception):
    """The process stopped right after a write."""


# Each write an append from no history copies makes, in order: the empty state-root copy, then the entry's line in
# the common-dir copy, then in the state-root copy.
_FIRST_WRITES = ("empty-state-root-copy", "common-dir-copy", "state-root-copy")


def _append_stopped(monkeypatch, common_dir: Path, entry: dict, stop: int | None) -> list[str]:
    """Append `entry`, counting each write the append makes and stopping the process right after write number `stop`
    (None: never); the writes made. Only the two writers are wrapped, and only for this one append."""
    pin, record_io = _pin(), _record_io()
    made: list[str] = []
    real_empty, real_append = pin._make_empty, record_io.append

    def counted(name: str, write, *args):
        write(*args)
        made.append(name)
        if len(made) == stop:
            raise _Stopped(name)

    with monkeypatch.context() as patch:
        patch.setattr(pin, "_make_empty", lambda path: counted("empty", real_empty, path))
        patch.setattr(record_io, "append", lambda path, record: counted(Path(path).parent.name, real_append, path, record))
        if stop is None:
            pin.append_history(common_dir, entry)
        else:
            with pytest.raises(_Stopped):
                pin.append_history(common_dir, entry)
    return made


@pytest.mark.parametrize("launch", ["first", "over-a-broken-pin"])
@pytest.mark.parametrize("stop", [*_FIRST_WRITES, "never"])
def test_first_append_stopped_after_each_write(stop, launch, tmp_path, monkeypatch):
    """From no history copies, as a first launch and a broken-state launch append: the carrier, the pin, then the
    first entry, stopped right after each write, before the `launch` entry that completes the launch. Stopped before the
    entry's first line, the copies read as before the append began (a pin with no pin history: broken); after it, they
    agree. Where an earlier launch completed, as before every broken-state launch, a copy with no entry is no state its
    write left: the pin reads as broken until the entry stands in both."""
    pin = _pin()
    common_dir = _repository(tmp_path / "repository")
    paths = _paths(common_dir)
    entry = _opt_in(["sample-entry-on"])
    segment = _SEGMENT
    if launch == "over-a-broken-pin":
        _carry(common_dir, _SEGMENT, [])
        segment = _LATER_SEGMENT
    _carry(common_dir, segment, [pin.entry_hash(entry)], entry=pin.PIN_WRITE_ENTRY)
    pin.write_pin(common_dir, _MANIFEST, segment_id=segment, ucg_version="9.0.0")
    before = _state(common_dir)
    assert before == ("broken", ())
    number = None if stop == "never" else _FIRST_WRITES.index(stop) + 1
    made = _append_stopped(monkeypatch, common_dir, entry, number)
    assert len(made) == (number or len(_FIRST_WRITES)), made
    held = {kind: paths[kind].read_bytes() if paths[kind].exists() else None for kind in ("pin-history-copy", "pin-history")}
    if stop == "empty-state-root-copy":
        assert held == {"pin-history-copy": None, "pin-history": b""}
        assert _state(common_dir) == before
        return
    assert held["pin-history-copy"] == _line(entry)
    assert held["pin-history"] == (b"" if stop == "common-dir-copy" else _line(entry))
    cut = stop == "common-dir-copy" and launch == "over-a-broken-pin"
    assert _state(common_dir) == (before if cut else ("entries", ("sample-entry-on",)))


# What runs after an append stopped between its two writes, and the entries the copies then fold.
_AFTER_A_STOP = {
    "pin-break-in-the-same-segment": ("sample-entry-on",),
    "boundary-launch-in-a-later-segment": ("sample-entry-on",),
    "a-history-copy-gone": None,
}


@pytest.mark.parametrize("after", list(_AFTER_A_STOP))
def test_stopped_append_mended_by_next(after, tmp_path, monkeypatch):
    """An append stopped between its two writes, then the next append, as a pin break (same segment) or a boundary
    launch (a later segment's record carrying the next entry) runs it: the copies end byte-equal and read sound.
    An absent copy beside one holding entries is not made again, and reads broken."""
    pin = _pin()
    common_dir = _repository(tmp_path / "repository")
    _sound_pin(common_dir, [_launch()])
    paths = _paths(common_dir)
    stopped = _opt_in(["sample-entry-on"])
    _carry(common_dir, _SEGMENT, [pin.entry_hash(stopped)])
    # Stopped between its two writes: the common-dir copy one line longer.
    assert _append_stopped(monkeypatch, common_dir, stopped, 1) == ["ucg"]
    assert paths["pin-history-copy"].read_bytes() == paths["pin-history"].read_bytes() + _line(stopped)
    if after == "pin-break-in-the-same-segment":
        following = _ruling(segment=_SEGMENT)
        _carry(common_dir, _SEGMENT, [pin.entry_hash(following)])
    elif after == "boundary-launch-in-a-later-segment":
        # The launch levels the pair while the stopped line's segment is still the current one, then opens its own.
        pin.level_histories(common_dir)
        assert paths["pin-history-copy"].read_bytes() == paths["pin-history"].read_bytes()
        following = _launch("boundary-re-pin", segment=_LATER_SEGMENT)
        _carry(common_dir, _LATER_SEGMENT, [pin.entry_hash(following)])
        pin.write_pin(common_dir, _MANIFEST, segment_id=_LATER_SEGMENT, ucg_version="9.0.0")
    else:
        paths["pin-history"].unlink()
        following = _ruling(segment=_SEGMENT)
        _carry(common_dir, _SEGMENT, [pin.entry_hash(following)])

    pin.append_history(common_dir, following)

    if _AFTER_A_STOP[after] is None:
        assert paths["pin-history"].read_bytes() == _line(following), "the absent copy holds only the new entry"
        assert _state(common_dir) == ("broken", ())
        return
    history = paths["pin-history-copy"].read_bytes()
    assert history == paths["pin-history"].read_bytes()
    assert history == _line(_launch()) + _line(stopped) + _line(following)
    assert _state(common_dir) == ("entries", _AFTER_A_STOP[after])


# Three segments, a minute apart.
_THIRD_SEGMENT = "seg-20260101T000200Z"


def _launch_in(common_dir: Path, segment: str, history: list[dict], *, ruling: bool = False) -> None:
    """A launch in `segment`: its record carrying each entry's hash, the pin, the old copies moved away on a
    broken-state ruling launch, then each entry appended."""
    pin, records = _pin(), _records()
    _carry(common_dir, segment, [pin.entry_hash(entry) for entry in history])
    pin.write_pin(common_dir, _MANIFEST, segment_id=segment, ucg_version="9.0.0")
    if ruling:
        date = segment[len("seg-") :]
        for kind, dated in (("pin-history-copy", "old-pin-history-copy"), ("pin-history", "old-pin-history")):
            old = records.record_path(kind, common_dir)
            os.link(old, records.record_path(dated, common_dir, date=date))
            os.unlink(old)
    for entry in history:
        pin.append_history(common_dir, entry)


@pytest.mark.parametrize("case", ["a-line-an-earlier-segment-carries", "seeded-mend-that-takes-any-segment-line"])
def test_mend_takes_only_the_current_segment_line(case, tmp_path, monkeypatch):
    """A ruling launch turns on two names; a later one keeps only the first. The earlier opt-in line, which only
    the earlier segment's record carries, is then added to the common-dir copy alone, and the reader reads broken.
    The next pin break's append leaves the pair broken: it never brings the second name back."""
    pin = _pin()
    common_dir = _repository(tmp_path / "repository")
    _launch_in(common_dir, _SEGMENT, [_launch(segment=_SEGMENT)])
    both = _opt_in(["sample-entry-on", "sample-other-entry"], segment=_LATER_SEGMENT)
    _launch_in(common_dir, _LATER_SEGMENT, [both, _launch("boundary-re-pin", segment=_LATER_SEGMENT)], ruling=True)
    one = _opt_in(["sample-entry-on"], segment=_THIRD_SEGMENT)
    _launch_in(common_dir, _THIRD_SEGMENT, [one, _launch("boundary-re-pin", segment=_THIRD_SEGMENT)], ruling=True)
    assert _state(common_dir) == ("entries", ("sample-entry-on",))
    paths = _paths(common_dir)
    with open(paths["pin-history-copy"], "ab") as handle:
        handle.write(_line(both))
    assert _state(common_dir) == ("broken", ())
    if case.startswith("seeded-"):
        # The mend as it read before: any segment's record carries the line.
        every = frozenset().union(*(pin._carried_by(common_dir, segment) for segment in (_SEGMENT, _LATER_SEGMENT, _THIRD_SEGMENT)))
        monkeypatch.setattr(pin, "carried_hashes", lambda _common_dir: every)
    following = _ruling(segment=_THIRD_SEGMENT)
    _carry(common_dir, _THIRD_SEGMENT, [pin.entry_hash(following)])
    pin.level_histories(common_dir)

    pin.append_history(common_dir, following)

    monkeypatch.undo()
    found = _state(common_dir)
    if case.startswith("seeded-"):
        assert found == ("entries", ("sample-entry-on", "sample-other-entry")), "the seeded mend no longer brings the name back"
        return
    assert found == ("broken", ())
    assert paths["pin-history-copy"].read_bytes() != paths["pin-history"].read_bytes()


# ---------------------------------------------------------------------------
# The two pin copies
# ---------------------------------------------------------------------------


def test_pin_copies_written(tmp_path, monkeypatch):
    """Both copies hold the same bytes: the common dir served, the state root's path, the digest and each input's hash."""
    pin, records, record_io = _pin(), _records(), _record_io()
    common_dir = _repository(tmp_path / "repository")
    root = records.state_root(common_dir)
    written = pin.write_pin(common_dir, _MANIFEST, segment_id=_SEGMENT, ucg_version="9.0.0")
    paths = _paths(common_dir)
    assert paths["pin-copy-1"] == common_dir / "ucg" / "pin.json"
    assert paths["pin-copy-1"].read_bytes() == paths["pin-copy-2"].read_bytes()
    assert paths["pin-copy-2"] == root / "pin" / "pin.json"
    record = record_io.read(paths["pin-copy-1"], schema=1)
    assert record == written
    assert record["common_dir"] == str(common_dir)
    assert record["state_root"] == str(root)
    assert record["segment"] == _SEGMENT
    assert record["ucg_version"] == "9.0.0"
    assert record["pin_digest"] == _DIGEST
    assert record["manifest"] == {"sample-input": "cd" * 32}
    # The resolver reads the state root from pin copy 1 from now on, wherever the base moves.
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "another-base"))
    assert records.state_root(common_dir) == root
    assert _state(common_dir) == ("broken", ()), "a pin with no pin history yet is damaged"
