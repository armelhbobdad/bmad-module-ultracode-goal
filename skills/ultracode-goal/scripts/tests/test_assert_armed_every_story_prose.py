#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Prose contract for the check every story start runs.

`preflight_check.py --assert-armed --story <id>` records each story start on a
repository a launch pinned, and only where the call is made. The call stood in
the resume rule alone, so a story the loop reached in the same session started
with no check and left no entry.

- `test_every_story_start`: the story loop of `references/execute.md` runs the
  resume sweep's call before step 0 of every story, a re-entered one included,
  names the story, gives a non-zero exit the routes a resume gives it, keeps
  the route it reports for a resume alone save the two that stop any start,
  and makes no launch call. Each seeded case is the live text with one of those
  taken out or turned round, which the same reading must report.
- `test_a_resume_that_starts_nothing`: the resume rule reads an advanced
  story's escalation with `--no-start`, so the check records no start, and the
  sweep says what to do on a first reason that names no handoff slot. Each
  seeded case takes one of the two out.

Stated limit: this is a presence proof over prose. It shows that the
instruction is in the file, not that a conductor obeys it.

Stdlib + pytest only.
"""

from __future__ import annotations

from pathlib import Path

import pytest

_EXECUTE = Path(__file__).resolve().parents[2] / "references" / "execute.md"
_LOOP = "### The story loop"
_AFTER_LOOP = "### The per-invocation work bound (`--max-stories N`)"
_STEP_0 = "\n0. **Set the current story and record its baseline commit**"
_HEAD = "**Every story start runs `--assert-armed`, not only a resume's.**"
_EVERY = "Each time this loop starts a story, a re-entered one included (a re-loop's or a resume's), "
_RUNS = (
    "run the re-assertion sweep's `--assert-armed` call (\"The re-assertion sweep is one script call\", above) right "
    "before step 0, with `--story` naming that story"
)
_ONCE = "A resume's sweep that named the story it re-enters has made that story's call: do not make it twice."
_ROUTES = "A non-zero exit takes the routes a resume gives it, and one that prints no manifest names its way out on stderr."
_ROUTE = "The `route` it reports steers a resume alone, except `decision-pending` and `failed-round-limit`, each of which stops any start."
_SWEEP = "**The re-assertion sweep is one script call, not a tool action per fact.**"


def _rule(text: str) -> str:
    """The rule's paragraph, where it stands in the story loop and before step 0; empty elsewhere."""
    loop = text[text.index(_LOOP) : text.index(_AFTER_LOOP)]
    before = loop[: loop.index(_STEP_0)]
    if _HEAD not in before:
        return ""
    start = before.index(_HEAD)
    end = before.find("\n\n", start)
    return before[start:] if end == -1 else before[start:end]


def _problems(text: str) -> list[str]:
    """What the story loop of `text` fails to say of the check at a story's start."""
    rule = _rule(text)
    if not rule or text.count(_HEAD) != 1:
        return ["the story loop holds no such rule before step 0"]
    said = {
        "every start, a re-entered story's included": _EVERY,
        "the sweep's call, before step 0, naming the story": _RUNS,
        "once for a resume": _ONCE,
        "a non-zero exit's routes": _ROUTES,
        "the route is a resume's": _ROUTE,
    }
    problems = [f"not said: {name}" for name, words in said.items() if words not in rule]
    if text.index(_SWEEP) > text.index(_HEAD) or "--assert-armed" not in text[text.index(_SWEEP) : text.index(_LOOP)]:
        problems.append("no call above it to run")
    if "run_launch.py" in text[text.index(_LOOP) : text.index(_AFTER_LOOP)]:
        problems.append("the story loop launches a run")
    return problems


def _without_the_rule(text: str) -> str:
    return text.replace(_rule(text) + "\n\n", "", 1)


# Each seeded text: what it changes of the live one, and the problem it must raise.
_SEEDED = {
    "seeded-rule-removed": (_without_the_rule, "no such rule"),
    "seeded-rule-moved-after-the-loop": (
        lambda text: _without_the_rule(text).replace(_AFTER_LOOP, f"{_AFTER_LOOP}\n\n{_rule(text)}", 1),
        "no such rule",
    ),
    "seeded-a-re-entered-story-left-out": (
        lambda text: text.replace(_EVERY, "Each time this loop starts a story it has not started before, ", 1),
        "every start",
    ),
    "seeded-no-story-named": (lambda text: text.replace(_RUNS, _RUNS.partition(", with `--story`")[0], 1), "naming the story"),
    "seeded-after-step-0": (lambda text: text.replace(_RUNS, _RUNS.replace("right before", "after"), 1), "before step 0"),
    "seeded-no-route-for-a-refusal": (lambda text: text.replace(_ROUTES, "", 1), "a non-zero exit's routes"),
    "seeded-route-read-at-every-start": (lambda text: text.replace(_ROUTE, "Follow the `route` it reports.", 1), "the route is a resume's"),
    "seeded-call-made-twice-on-resume": (lambda text: text.replace(_ONCE, "", 1), "once for a resume"),
    "seeded-launch-call-in-the-loop": (
        lambda text: text.replace(_STEP_0, f"\nRun `run_launch.py` first.\n{_STEP_0}", 1),
        "launches a run",
    ),
}


# The check of an advanced story's escalation, and the option right after it.
_OWED = "run the `--assert-armed` call below with `--story` naming that story first: while its `escalation` reads `open`, make no commit"
_READS = "Give that call `--no-start` too, since it reads a story and starts none."
_NO_SLOT = (
    "A first reason that says the call found no fresh handoff slot, which only a repository a 9.0.0 launch pinned "
    "gives, is nothing to edit: make the same call once more, a refusal under `G-kernel-form-04` waited out first, as the "
    "last bullet of the branch step in `references/preflight.md` says, and where the reason comes back, take the route of "
    "the other reasons beside it, or where none stands there, stop with the way out it names, headless through the "
    "escalation route below for the story about to be driven."
)


def _resume_problems(text: str) -> list[str]:
    """What the resume rule of `text`, above the story loop, fails to say of a call that starts no story."""
    above = text[: text.index(_LOOP)]
    sweep = above[above.index(_SWEEP) :].partition("\n\n")[0]
    check = above.partition(_OWED)[2].partition("Check every `.evidence-owed-")[0]
    said = {"an advanced story is read, not started": _READS in check, "no slot to take": _NO_SLOT in sweep}
    return [name for name, holds in said.items() if not holds]


@pytest.mark.parametrize("case", ["the-resume-rule", "seeded-a-check-that-starts-the-story", "seeded-no-word-on-the-slot"])
def test_a_resume_that_starts_nothing(case):
    live = _EXECUTE.read_text(encoding="utf-8")
    assert _resume_problems(live) == []
    if case == "seeded-a-check-that-starts-the-story":
        assert _resume_problems(live.replace(_READS, "", 1)) == ["an advanced story is read, not started"]
    elif case == "seeded-no-word-on-the-slot":
        assert _resume_problems(live.replace(_NO_SLOT, "", 1)) == ["no slot to take"]


@pytest.mark.parametrize("case", ["the-story-loop", *_SEEDED])
def test_every_story_start(case):
    live = _EXECUTE.read_text(encoding="utf-8")
    assert _problems(live) == []
    if case in _SEEDED:
        change, problem = _SEEDED[case]
        seeded = change(live)
        assert seeded != live
        assert any(problem in found for found in _problems(seeded)), _problems(seeded)
