#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for what the Preflight stage says of the allow rules of `allowlist_commands`: the segment launch writes them,
from the values it is given, so the session writes them only on a repository no launch has pinned, and elsewhere checks
that they stand there.

- `test_step_5_checks_the_rules_the_launch_wrote`: a case for each place that says it, in the words of the stage text:
  the key among those of `--workflow-values`, the refused write that is a write on an unpinned repository alone, and in
  step 5's **Allowlist** bullet the write that is not made, the check in its place, the missing rule that is logged, and
  the way out. And a case for the whole of step 5: each of its sentences that speaks of these rules, so that no other one
  has the session write them on a pinned repository. For each place there are two cases whose id starts with `seeded`:
  the text with that sentence left out, and with one that says something else in its place.

Stdlib + pytest only.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_PREFLIGHT = Path(__file__).resolve().parents[2] / "references" / "preflight.md"

# The words that find the paragraph or list item of each place.
_OF_THE_VALUES, _OF_A_REFUSED_WRITE, _OF_THE_ALLOWLIST = "Pass `--workflow-values` on this call", "**A refused settings write.**", "- **Allowlist.**"
_LAST_BEFORE = "The entries land in the same `settings.local.json`, so a refused write here follows the same rule."
_NOT_WRITTEN = "On a repository a 9.0.0 launch has pinned, write nothing here: the launch wrote these rules with the hooks."
_CHECKED = "Check that the rule of each entry stands in the file, in a linked worktree in either of the two;"
_LOGGED = "log each one that is missing and go on, since a missing rule leaves the call to Claude Code, which asks."
_REFUSED_UNATTENDED = "In an unattended run nobody answers, so the call is refused there."
_WAY_OUT = "The way out is the operator's: to add it under `/permissions`, or in the file by hand."
_ON_NO_PIN = "On a repository no 9.0.0 launch has pinned, step 5 writes the allowlist and the hooks to `{project-root}/.claude/settings.local.json`,"
# Each place: its paragraph, the words that stand right before the sentence, the sentence, and one that says another thing.
_PLACES = {
    "the-key-of-the-values": (
        _OF_THE_VALUES,
        "the limit on failed rounds (`max_failed_rounds`),",
        "the commands the launch writes an allow rule for (`allowlist_commands`),",
        "the commands the launch writes an allow rule for (`allowed_commands`),",
    ),
    "the-refused-write-on-an-unpinned-repository": (
        _OF_A_REFUSED_WRITE,
        "**A refused settings write.**",
        _ON_NO_PIN,
        _ON_NO_PIN.replace("On a repository no 9.0.0 launch has pinned", "On every repository"),
    ),
    "no-write-on-a-pinned-repository": (_OF_THE_ALLOWLIST, _LAST_BEFORE, _NOT_WRITTEN, _NOT_WRITTEN.replace("write nothing here", "write them here too")),
    "the-check-in-its-place": (_OF_THE_ALLOWLIST, _NOT_WRITTEN, _CHECKED, _CHECKED.replace("in either of the two", "in the worktree's own")),
    "a-missing-rule-logged": (_OF_THE_ALLOWLIST, _CHECKED, _LOGGED, _LOGGED.replace("go on", "stop")),
    "nobody-to-answer-in-an-unattended-run": (_OF_THE_ALLOWLIST, _LOGGED, _REFUSED_UNATTENDED, _REFUSED_UNATTENDED.replace("refused", "allowed")),
    "the-way-out": (
        _OF_THE_ALLOWLIST,
        _REFUSED_UNATTENDED,
        _WAY_OUT,
        _WAY_OUT.replace("add it under `/permissions`, or in the file by hand", "write it yourself"),
    ),
}
# What each sentence of step 5 that speaks of these rules starts with, in the order they stand.
_SPEAKS = re.compile(r"allowlist|allow rule|rule of each entry|these rules")
_IN_STEP_5 = (
    "A merge that would change nothing makes no write: ",
    "- **Allowlist.** Pre-populate the tool allowlist with `{workflow.allowlist_commands}` ",
    "Write one `Bash(<entry>:*)` allow rule per entry, ",
    _NOT_WRITTEN,
    f"{_CHECKED} {_LOGGED}",
    "This holds for any call a guard refuses this way, ",
)
_WHOLE, _ONE_MORE = "every-sentence-of-step-5", "seeded-one-more-sentence-of-step-5"
# The whole bullet, word for word.
_THE_BULLET = (
    "- **Allowlist.** Pre-populate the tool allowlist with `{workflow.allowlist_commands}` so the unattended run can run "
    "tests/lint/build/commit without a permission prompt that no one is there to approve. Write one `Bash(<entry>:*)` allow rule "
    "per entry, with the entry exactly as it stands (`Bash(git check-ignore:*)` for `git check-ignore`). That rule matches the "
    "entry alone, or the entry, a space and anything after it, which is how `git check-ignore` covers `git check-ignore <path>`. A "
    "rule without `:*` matches one exact command, so the stage's own calls would stop for approval. "
    f"{_LAST_BEFORE} {_NOT_WRITTEN} {_CHECKED} {_LOGGED} {_REFUSED_UNATTENDED} {_WAY_OUT}"
)
_SEEDED = {f"seeded-{name}-{how}": (name, how) for name in _PLACES for how in ("left-out", "changed")}


def _text() -> str:
    return _PREFLIGHT.read_text(encoding="utf-8")


def _blocks(text: str) -> list[str]:
    """The paragraphs and list items of `text`, each run of white space one space."""
    return [" ".join(block.split()) for part in text.split("\n\n") for block in re.split(r"\n(?= *- )", part) if block.strip()]


def _paragraph(text: str, held: str) -> str:
    [found] = [block for block in _blocks(text) if held in block]
    return found


def _problems(paragraph: str, after: str, sentence: str) -> list[str]:
    """What `paragraph` fails to say: `sentence`, once, right after the words `after`."""
    if paragraph.count(sentence) != 1:
        return ["it does not say so"]
    return [] if f"{after} {sentence}" in paragraph else ["it says so in another place"]


def _spoken(text: str) -> list[str]:
    """Each sentence of step 5 of `text` that speaks of the allow rules, in order."""
    step = text[text.index("\n## 5. ") : text.index("\n## Progression")]
    # The stop that ends a list item's name in bold is followed by its two stars, so the name stays with its sentence.
    sentences = [sentence for block in _blocks(step) for sentence in re.split(r"(?<=[.!?]) (?=[A-Z`*])", block)]
    return [sentence for sentence in sentences if _SPEAKS.search(sentence)]


@pytest.mark.parametrize("case", ["as-it-stands", "seeded-a-word-more"])
def test_the_whole_bullet_of_step_5(case):
    text = _text()
    if case == "seeded-a-word-more":
        text = text.replace("Write one `Bash(<entry>:*)` allow rule per entry", "Write one wide `Bash(<entry>:*)` allow rule per entry")
    assert (_paragraph(text, _OF_THE_ALLOWLIST) == _THE_BULLET) is (case == "as-it-stands")


@pytest.mark.parametrize("case", [*_PLACES, _WHOLE, _ONE_MORE, *_SEEDED])
def test_step_5_checks_the_rules_the_launch_wrote(case):
    text = _text()
    if case in (_WHOLE, _ONE_MORE):
        if case == _ONE_MORE:
            text = text.replace(_LAST_BEFORE, f"{_LAST_BEFORE} On every repository, write each of these rules again where it is missing.")
        spoken = _spoken(text)
        alike = len(spoken) == len(_IN_STEP_5) and all(map(str.startswith, spoken, _IN_STEP_5))
        assert alike is (case == _WHOLE), spoken
        return
    if case in _PLACES:
        held, after, sentence, _changed = _PLACES[case]
        assert _problems(_paragraph(text, held), after, sentence) == []
        return
    name, how = _SEEDED[case]
    held, after, sentence, changed = _PLACES[name]
    # The paragraph with no such sentence, whether it held one or not, and with one that says something else in its place.
    paragraph = _paragraph(text, held)
    without = paragraph.replace(f" {sentence}", "")
    seeded = without.replace(after, f"{after} {changed}", 1) if how == "changed" else without
    assert changed != sentence and _problems(seeded, after, sentence) == ["it does not say so"]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
