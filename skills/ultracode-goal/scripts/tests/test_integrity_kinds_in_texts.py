#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the texts that list the integrity REDs, the kinds of RED no close drops.

`lib/vocab.py`'s `RED_KINDS` says which kinds those are, and
`lib/launch_steps.py`'s `INTEGRITY_EXITS` what ends each of them.

- `test_every_integrity_kind_has_its_exits`: the two tables hold the same kinds,
  in the same order, and the guard's copy of the first one too.
- `test_a_dropped_kind_leaves_the_order_as_it_was`: a kind that a test takes out
  of the table for a while comes back in its place, also where an error ends the
  block; the undo of `monkeypatch.delitem` puts it last.
- `test_the_texts_hold_the_list`: each text that speaks of an integrity RED holds
  the whole list, each kind with what ends it, and no other text does; a table
  with a kind more, or with other exits for one, is a list no text holds.
- `test_a_refused_close_names_what_ends_its_kind`: the step that writes a close
  names the exits of the kind it refuses, and of no other.
- `test_what_refuses_the_close_of_an_epic`: Finalize names each thing that does.

Every id is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import contextlib
import re
import types
from pathlib import Path

import pytest

from launched_run import _SCRIPTS, _key_dropped, _records

_REPO = _SCRIPTS.parents[2]
_FINALIZE = _REPO / "skills" / "ultracode-goal" / "references" / "finalize.md"
# The texts that list the kinds. A release consumes the last one, a pending change fragment.
_TEXTS = ("skills/ultracode-goal/references/preflight.md", "skills/ucg-resolve/SKILL.md", "changes/red-close-from-step-log.yaml")
_KINDS = ("pin-mismatch", "damaged-pin", "hook-silencer", "unexplained-tip-move", "changed-run-record", "lost-tip-record")


def _steps():
    _records()
    from lib import launch_steps

    return launch_steps


def _words(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def test_every_integrity_kind_has_its_exits():
    exits = _steps().INTEGRITY_EXITS
    from lib import vocab

    kept = [kind for kind, row in vocab.RED_KINDS.items() if not row["overridable"]]
    assert sorted(kept) == sorted(exits) == sorted(_KINDS) and tuple(exits) == _KINDS and all(exits.values())
    guard = (_SCRIPTS / "hooks" / "guard_pretooluse.py").read_text(encoding="utf-8")
    table = re.search(r"^RED_KINDS.*?^}", guard, re.MULTILINE | re.DOTALL).group(0)
    assert re.findall(r'"([a-z-]+)": {"overridable": False}', table) == kept


@pytest.mark.parametrize("case", ["the-block-ends", "an-error-ends-it", "seeded-the-undo-of-delitem"])
def test_a_dropped_kind_leaves_the_order_as_it_was(case, monkeypatch):
    _records()
    from lib import vocab

    # A copy, so that nothing this test does reaches another.
    table, before = dict(vocab.RED_KINDS), list(vocab.RED_KINDS.items())
    kind = _KINDS[0]
    if case.startswith("seeded"):
        with monkeypatch.context() as patched:
            patched.delitem(table, kind)
        assert table == dict(before) and list(table) == [*(name for name, _row in before if name != kind), kind]
        return
    with pytest.raises(RuntimeError) if case == "an-error-ends-it" else contextlib.nullcontext():
        with _key_dropped(table, kind):
            assert list(table.items()) == [(name, row) for name, row in before if name != kind]
            if case == "an-error-ends-it":
                raise RuntimeError("Sample error.")
    assert list(table.items()) == before


@pytest.mark.parametrize("case", ["the-table", "seeded-a-kind-more", "seeded-other-exits-for-one"])
def test_the_texts_hold_the_list(case, monkeypatch):
    steps = _steps()
    if case == "seeded-a-kind-more":
        monkeypatch.setitem(steps.INTEGRITY_EXITS, "sample-kind", "a sample put back")
    elif case == "seeded-other-exits-for-one":
        monkeypatch.setitem(steps.INTEGRITY_EXITS, "damaged-pin", "a sample put back")
    listed = steps.integrity_exits()
    assert all(f"`{kind}` ({exits})" in listed for kind, exits in steps.INTEGRITY_EXITS.items())
    shipped = [path for path in (_REPO / "skills").rglob("*.md") if "tests" not in path.relative_to(_REPO).parts]
    texts = [*(_REPO / "changes").glob("*.yaml"), *(_REPO / "docs").rglob("*.md"), *shipped]
    speaking = {path.relative_to(_REPO).as_posix(): _words(path) for path in texts if "integrity RED" in path.read_text(encoding="utf-8")}
    assert set(speaking) == {name for name in _TEXTS if (_REPO / name).is_file()}
    missing = [name for name, words in speaking.items() if listed not in words]
    assert missing == ([] if case == "the-table" else list(speaking)), missing


@pytest.mark.parametrize("kind", _KINDS)
def test_a_refused_close_names_what_ends_its_kind(kind):
    exits = _steps().INTEGRITY_EXITS
    import resolve_write

    red = f"{kind}:docs/sample.md:0123456789ab"
    with pytest.raises(resolve_write.AnswerRefused) as refused:
        resolve_write._red_close(types.SimpleNamespace(answer=f"red: {red}\nSample words.\n"))
    said = str(refused.value)
    assert f"the RED {red} is an integrity RED" in said and f"what ends it is {exits[kind]}, so record no close for it" in said, said
    assert [other for other, words in exits.items() if other != kind and words in said] == [], said


def test_what_refuses_the_close_of_an_epic():
    [said] = [sentence for sentence in re.split(r"(?<=\.) ", _words(_FINALIZE)) if "it refuses the close where" in sentence]
    named = ("where that does not pass", "latest remediation commit has no story start after it", "where the pin is damaged")
    assert [words for words in named if words not in said] == [], said
