#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Prose contract for a criterion the Epic's test design gave no priority, met at a resume.

An amendment or a planning change can add a criterion after test design ran, and trace then picks its priority on its
own reading. `execute.md` now has a resume look for one, in every story it may drive, once the re-assertion sweep has
let the run go on, and run the Epic's test design again, once for them all, before it drives or gates a story.

The cases whose ids start with `seeded` are copies of `execute.md`, each with one thing wrong, which the same check
reports for that thing alone.

Stdlib + pytest only.
"""

from __future__ import annotations

from pathlib import Path

import pytest

_REFERENCES = Path(__file__).resolve().parents[2] / "references"
_HEAD = "**A resume gives each criterion the test design left out a priority.**"
_RESUME_RULE = "**On resume, re-enter Execute at the first story whose last logged gate verdict is not advance;"
_NEXT = "**The cursor passes over a decomposed parent.**"


def _in_order(passage: str, *words: str) -> bool:
    """Each of `words` stands in the passage, one after the other."""
    at = 0
    for word in words:
        found = passage.find(word, at)
        if found == -1:
            return False
        at = found + len(word)
    return True


_POINT = "once the sweep exits 0 with a route that goes on"
_SCOPE = "every story the invocation may drive"
_RERUN = "test design again, once for them all"
_LOG = "logs that it ran and for which criteria"
_BEFORE = "before the re-entry story is driven or gated"
_CHECKS = {
    _POINT: lambda s: _in_order(
        s,
        "Once the re-assertion sweep for the re-entry story (below) exits 0 with a route other than `decision-pending`,",
        "so also after a RED is fixed and the sweep run again, and after a close in `/ucg-resolve`,",
        "check that",
        "The route alone does not mark that point: the sweep reports one whatever its exit code.",
    ),
    _SCOPE: lambda s: _in_order(
        s,
        "check that each acceptance criterion of every story of the Epic not yet `done` that this invocation may drive",
        "the re-entry story's included",
        "has a priority in the Epic's test design",
    ),
    _RERUN: lambda s: _in_order(
        s,
        "When a criterion has none (an amendment or a planning change added it after test design ran, say)",
        "run the Epic's test design again, once for them all",
        "`bmad-testarch-test-design` in Epic-Level Mode as `references/define-done.md` runs it, in either profile",
    ),
    _LOG: lambda s: "log to `.decision-log.md` that it ran and for which criteria" in s,
    _BEFORE: lambda s: s.endswith("before the re-entry story is driven or gated."),
}


def _paragraph(execute: str) -> str:
    """The check's paragraph, right after the resume rule's first one, or '' where none stands there."""
    blocks = execute.split("\n\n")
    [rule] = [number for number, block in enumerate(blocks) if block.startswith(_RESUME_RULE)]
    return blocks[rule + 1] if blocks[rule + 1].startswith(_HEAD) else ""


def _unmet(execute: str) -> list[str]:
    paragraph = _paragraph(execute)
    return [name for name, check in _CHECKS.items() if not check(paragraph)]


def _without(execute: str) -> str:
    held = _paragraph(execute)
    return execute.replace(f"{held}\n\n", "") if held else execute


def _states_the_check(execute: str) -> None:
    assert _unmet(execute) == []
    # Test design runs in Epic-Level Mode, under `--light` too, where it points.
    define_done = (_REFERENCES / "define-done.md").read_text(encoding="utf-8")
    assert "Run `bmad-testarch-test-design` in **Epic-Level Mode** for the Epic." in define_done
    assert "The per-Epic test-design above still runs in `--light`" in define_done


# The paragraph in full, for a copy that changes one thing of it, whatever the file holds.
_WHOLE = (
    f"{_HEAD} Once the re-assertion sweep for the re-entry story (below) exits 0 with a route other than "
    "`decision-pending`, so also after a RED is fixed and the sweep run again, and after a close in `/ucg-resolve`, "
    "check that each acceptance criterion of every story of the Epic not yet `done` that this invocation may drive, the "
    "re-entry story's included, has a priority in the Epic's test design. The route alone does not mark that point: the "
    "sweep reports one whatever its exit code. When a criterion has none (an amendment or a planning change added it "
    "after test design ran, say), run the Epic's test design again, once for them all, `bmad-testarch-test-design` in "
    "Epic-Level Mode as `references/define-done.md` runs it, in either profile, and log to `.decision-log.md` that it "
    "ran and for which criteria, before the re-entry story is driven or gated."
)


def _seeded(old: str, new: str, lost: str):
    """A copy of `execute.md` whose paragraph has `old` changed into `new` is reported for `lost` alone."""

    def check(execute: str) -> None:
        bare = _without(execute)
        assert bare.count(_NEXT) == _WHOLE.count(old) == 1
        assert _unmet(bare.replace(_NEXT, f"{_WHOLE}\n\n{_NEXT}")) == []
        assert _unmet(bare.replace(_NEXT, f"{_WHOLE.replace(old, new)}\n\n{_NEXT}")) == [lost]

    return check


def _no_check(execute: str) -> None:
    assert _unmet(_without(execute)) == list(_CHECKS)


@pytest.mark.parametrize(
    "check",
    [
        pytest.param(_states_the_check, id="the-check"),
        pytest.param(_no_check, id="seeded-without-the-check"),
        pytest.param(
            _seeded(
                "every story of the Epic not yet `done` that this invocation may drive, the re-entry story's included,",
                "the re-entry story",
                _SCOPE,
            ),
            id="seeded-only-the-re-entry-story-s-criteria",
        ),
        pytest.param(
            _seeded(
                "exits 0 with a route other than `decision-pending`, so also after a RED is fixed and the sweep run "
                "again, and after a close in `/ucg-resolve`, check",
                "reports a route other than `decision-pending`, check",
                _POINT,
            ),
            id="seeded-on-the-sweep-s-route-alone",
        ),
        pytest.param(
            _seeded("before the re-entry story is driven or gated.", "once the re-entry story is driven.", _BEFORE),
            id="seeded-after-the-story-is-driven",
        ),
        pytest.param(
            _seeded(", and log to `.decision-log.md` that it ran and for which criteria, before", ", before", _LOG),
            id="seeded-nothing-logged",
        ),
    ],
)
def test_a_criterion_with_no_priority_reruns_test_design(check):
    check((_REFERENCES / "execute.md").read_text(encoding="utf-8"))
