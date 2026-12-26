#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for what the skills' text says of the local settings files of a linked worktree.

- `test_says_which_files_and_which_copy`: in `SKILL.md` and in each of the three
  companion skills, the paragraph on the start path says that a linked worktree
  whose own file holds no guard command reads it from the main checkout's, and
  that the skill copy of every kernel call is the one whose scripts that command
  names, before it says what an absent command means. The convention of each
  companion skill that says what `{ucg-root}` is reads the main checkout's command
  there too, before it names the copy of a project with no such command.
  `references/preflight.md`
  says in its step on the hooks, and `references/execute.md` in its
  preconditions and in its rule on a resume, which files hold a run's hooks.
  Each seeded case is the same text with that sentence taken out, or changed so
  that it names another file or another copy.

Stdlib + pytest only.
"""

from __future__ import annotations

from pathlib import Path

import pytest

_SKILLS = Path(__file__).resolve().parents[3]

# How a text says where the start path and the skill copy are read, `%s` being its name for UCG's skill root.
_COPY = (
    "In a linked worktree whose own file holds no such command, read it from the main checkout's; and in every checkout the "
    "`{%s}` of every kernel call is the folder whose scripts that command names, since the guard lets through only the "
    "scripts of its own copy."
)
# Each text: the words its paragraph holds, the words the sentence comes after, those it comes before, the sentence, and a
# changed one that says something else.
_START_PATH = ("begins every kernel call", "as UCG's hook commands spell it too.", "When that command is absent or in 8.0.0's form")


def _on_the_copy(root: str) -> tuple:
    said = _COPY % root
    return (*_START_PATH, said, said.replace("the folder whose scripts that command names", "the folder this skill was loaded from"))


# The convention that says which folder `{ucg-root}` is.
_ON_THE_ROOT = (
    "`{ucg-root}` names that module directory.",
    "and an installed project holds two.",
    "`{project-root}/_bmad/ucg/ultracode-goal` in an installed project",
    "In a linked worktree whose own file holds no such command, that is the command in the main checkout's file.",
    "In a linked worktree whose own file holds no such command, there is none.",
)
_IN_PREFLIGHT = (
    "In a linked worktree Claude Code runs the hooks of both files of that name, the main checkout's and the worktree's own, "
    "and the assertion reads both."
)
_IN_THE_PRECONDITIONS = (
    "In a linked worktree there are two files of that name, the main checkout's and the worktree's own, and Claude Code runs "
    "the hooks of both."
)
_ON_A_RESUME = "In a linked worktree it reads two files, the main checkout's `.claude/settings.local.json` and the worktree's own."
_TEXTS = {
    "the-skill": ("ultracode-goal/SKILL.md", [_on_the_copy("skill-root")]),
    "the-preflight-stage": (
        "ultracode-goal/references/preflight.md",
        [
            (
                "Then **assert the file arms them**",
                "It reads `.claude/settings.local.json`, the file this bullet's arming writes",
                "Invariants that live only in memory",
                _IN_PREFLIGHT,
                _IN_PREFLIGHT.replace("reads both", "reads the worktree's own"),
            )
        ],
    ),
    "the-execute-stage": (
        "ultracode-goal/references/execute.md",
        [
            (
                "Preconditions (asserted, not assumed)",
                "hooks are armed in `.claude/settings.local.json`",
                "If any is false, return to the stage that produces the missing piece",
                _IN_THE_PRECONDITIONS,
                _IN_THE_PRECONDITIONS.replace("the main checkout's and the worktree's own", "the user's and the worktree's own"),
            ),
            (
                "**On resume, re-enter Execute",
                "And \"re-assert the hooks\" means preflight step 5's assertion",
                "A presence-only read passes on a prior run's",
                _ON_A_RESUME,
                _ON_A_RESUME.replace("the main checkout's `.claude/settings.local.json`", "the main checkout's `.claude/settings.json`"),
            ),
        ],
    ),
    "the-resolve-skill": ("ucg-resolve/SKILL.md", [_ON_THE_ROOT, _on_the_copy("ucg-root")]),
    "the-status-skill": ("ucg-status/SKILL.md", [_ON_THE_ROOT, _on_the_copy("ucg-root")]),
    "the-formalize-skill": ("ucg-formalize/SKILL.md", [_ON_THE_ROOT, _on_the_copy("ucg-root")]),
}


def _paragraph(text: str, held: str) -> str:
    """The one paragraph or list item of `text` that holds the words `held`, each run of white space one space."""
    blocks = [" ".join(block.split()) for part in text.split("\n\n") for block in part.replace("\n- ", "\n\n- ").split("\n\n")]
    [found] = [block for block in blocks if held in block]
    return found


def _problems(paragraph: str, after: str, before: str, sentence: str) -> list[str]:
    """What `paragraph` fails to say: `sentence`, once, past the words `after` and ahead of the words `before`."""
    assert after in paragraph and before in paragraph, "the paragraph is another one"
    if paragraph.count(sentence) != 1:
        return ["it does not say which files hold the hooks"]
    return [] if paragraph.index(after) < paragraph.index(sentence) < paragraph.index(before) else ["it says so in another place"]


_SEEDS = {"seeded-the-sentence-left-out": False, "seeded-the-sentence-names-another": True}


@pytest.mark.parametrize("name", _TEXTS)
@pytest.mark.parametrize("case", ["as-it-stands", *_SEEDS])
def test_says_which_files_and_which_copy(case, name):
    file, told = _TEXTS[name]
    text = (_SKILLS / file).read_text(encoding="utf-8")
    for held, after, before, sentence, changed in told:
        paragraph = _paragraph(text, held)
        if case == "as-it-stands":
            assert _problems(paragraph, after, before, sentence) == [], file
            continue
        # The paragraph with no such sentence, whether it held one or not, and with one that says something else in its place.
        without = paragraph.replace(f" {sentence}", "")
        seeded = without.replace(before, f"{changed} {before}", 1) if _SEEDS[case] else without
        assert (changed in seeded) is _SEEDS[case]
        assert _problems(seeded, after, before, sentence) == ["it does not say which files hold the hooks"]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
