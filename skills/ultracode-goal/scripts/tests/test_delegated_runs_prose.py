#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Prose contract for a delegated sub-skill's long runs (issue #327).

A sub-skill a run delegates works in a subagent. A command that subagent starts
in the background ends with its reply, so a suite or a mutation run left there
is cut off part-way, and what it changed in the tree for the time of its run
stays changed. The reply reads as finished all the same.

- `test_a_delegated_run_ends_inside_its_reply`: the last bullet of "Waiting
  spends turns" in `references/execute.md` has every delegated sub-skill briefed
  to finish its long runs within its own reply, says how and why, and has the
  run look for a source file left changed before it resumes a subagent whose
  reply ended with a run unfinished. Each seeded case is the live text with the
  briefing or the check taken out, or the bullet moved from its place, which the
  same reading must report.

Stated limit: this is a presence proof over prose. It shows that the
instruction is in the file, not that a conductor obeys it.

Stdlib + pytest only.
"""

from __future__ import annotations

from pathlib import Path

import pytest

_EXECUTE = Path(__file__).resolve().parents[2] / "references" / "execute.md"
_WAITING = "**Waiting spends turns.**"
_AFTER = "\n\n### The per-invocation work bound (`--max-stories N`)"
_HEAD = "- **Have a delegated run end inside its reply.** "
_BRIEFING = (
    "Brief every sub-skill the run delegates to finish its long runs within its own reply, as foreground pieces each "
    "under the tool's time limit or with a blocking wait, since a background command a subagent starts ends with its "
    "reply."
)
_CHECK = (
    "When a delegated reply ends with a run unfinished, check that no source file is left changed (a mutation run cut "
    "off leaves its mutant in place) before you resume that subagent."
)


def _last_bullet(text: str) -> str:
    """The last bullet of the section on waits."""
    section = text[text.index(_WAITING) : text.index(_AFTER)]
    return section[section.rindex("\n- ") + 1 :]


def _problems(text: str) -> list[str]:
    """What the last bullet of the section on waits in `text` fails to say."""
    bullet = _last_bullet(text)
    if not bullet.startswith(_HEAD):
        return ["the section's last bullet is another one"]
    said = {"the briefing": _BRIEFING, "the check before a resume": _CHECK}
    return [f"not said: {name}" for name, words in said.items() if words not in bullet]


def _moved_up(text: str) -> str:
    """The bullet put first in its list."""
    bullet = _last_bullet(text)
    without = text.replace("\n" + bullet, "", 1)
    start = without.index("\n- ", without.index(_WAITING)) + 1
    return f"{without[:start]}{bullet}\n{without[start:]}"


_SEEDED = {
    "seeded-briefing-removed": (lambda text: text.replace(_BRIEFING + " ", "", 1), "the briefing"),
    "seeded-check-removed": (lambda text: text.replace(" " + _CHECK, "", 1), "the check before a resume"),
    "seeded-bullet-moved-up-the-list": (_moved_up, "another one"),
}


@pytest.mark.parametrize("case", ["the-last-bullet", *_SEEDED])
def test_a_delegated_run_ends_inside_its_reply(case):
    live = _EXECUTE.read_text(encoding="utf-8")
    assert _problems(live) == []
    if case in _SEEDED:
        change, problem = _SEEDED[case]
        seeded = change(live)
        assert seeded != live
        assert any(problem in found for found in _problems(seeded)), _problems(seeded)
