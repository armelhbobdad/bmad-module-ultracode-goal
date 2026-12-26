#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for what the stage prose and the documentation say of a second Epic beside a live run.

- `test_blocker_and_launch_sentences`: `references/preflight.md` says what the
  pass does while the blocker `live_run` stands, and which open run stops the
  launch, each clause a case of its own.
- `test_docs_section_on_a_second_epic`: the section of
  `docs/troubleshooting.md` gives the two ways on, what to copy and what not to,
  the clone and its `origin`, the copy back before a worktree is removed, and
  each limit with what the reader does about it.

Beside each clause stands a seeded case: the same text with that clause taken
out, or turned round, on which the same check fails.

Stdlib + pytest only.
"""

from __future__ import annotations

from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_STAGE = _SCRIPTS.parent / "references" / "preflight.md"
_DOCS = _SCRIPTS.parents[2] / "docs" / "troubleshooting.md"
_SECTION = "## A second Epic beside a live run"
_BULLET = "- **Another Epic is being run in this checkout** (`live_run`, `remediable: false`): another Claude Code session that is still open runs it."
_NO_REMEDIATION = (
    "While this blocker stands, make **no** branch and **no** commit in this pass, and run **no** other remediation that writes to "
    "the tree: the tree holds that run's work."
)
_HEADS_THE_ACCOUNT = "It heads the blockers of the blocked account, the others after it."
_STOPS = "Step 4 stops the run, and its `detail` names the ways on."
_LIST = "Remediate:\n\n"
_BRANCH_STEP = "**The branch step: launch the run.**"
_LAUNCH_STOPS = "A live run of another Epic in this checkout stops it, and no other open run does."
_EARLIER = "No other open run stops it."


def _bullet(text: str) -> str:
    """The bullet of step 2 on the blocker; empty where there is none."""
    return next((line for line in text.splitlines() if line.startswith("- ") and "`live_run`" in line), "")


def _branch_step(text: str) -> str:
    """The paragraph of the branch step on what its launch does."""
    [paragraph] = [line for line in text.split(_BRANCH_STEP)[1].splitlines() if line.startswith("It creates ")]
    return paragraph


# Each clause: the check, and the words it is about.
_CLAUSES = {
    "the-blocker-and-who-runs-the-epic": (lambda text: _bullet(text).startswith(_BULLET), _BULLET),
    "no-branch-no-commit-and-no-other-remediation": (lambda text: _NO_REMEDIATION in _bullet(text), _NO_REMEDIATION),
    "it-heads-the-blocked-account": (lambda text: _HEADS_THE_ACCOUNT in _bullet(text), _HEADS_THE_ACCOUNT),
    "step-4-stops-the-run": (lambda text: _bullet(text).endswith(_STOPS), _STOPS),
    "it-comes-first-in-the-list": (lambda text: _LIST + _BULLET in text, _BULLET),
    "which-open-run-stops-the-launch": (lambda text: _LAUNCH_STOPS in _branch_step(text), _LAUNCH_STOPS),
    "no-sentence-that-no-run-stops-it": (lambda text: _EARLIER not in text, _LAUNCH_STOPS),
}
# Each seeded text: the clause that fails on it, the words changed, and what stands in their place.
_SEEDED = {
    "seeded-a-bullet-that-names-no-session": ("the-blocker-and-who-runs-the-epic", "another Claude Code session that is still open runs it.", ""),
    "seeded-no-word-on-the-remediation": ("no-branch-no-commit-and-no-other-remediation", _NO_REMEDIATION, ""),
    "seeded-a-commit-in-the-pass": ("no-branch-no-commit-and-no-other-remediation", "make **no** branch and **no** commit", "make a branch and a commit"),
    "seeded-another-remediation-that-writes": ("no-branch-no-commit-and-no-other-remediation", "run **no** other remediation", "run every other remediation"),
    "seeded-no-word-on-its-place-in-the-account": ("it-heads-the-blocked-account", _HEADS_THE_ACCOUNT, ""),
    "seeded-last-in-the-account": ("it-heads-the-blocked-account", "It heads the blockers", "It ends the blockers"),
    "seeded-a-pass-that-goes-on": ("step-4-stops-the-run", _STOPS, "Then go on with step 3."),
    "seeded-a-bullet-before-it": ("it-comes-first-in-the-list", _BULLET, f"- **A sample bullet.**\n{_BULLET}"),
    "seeded-the-earlier-sentence": ("which-open-run-stops-the-launch", _LAUNCH_STOPS, _EARLIER),
    "seeded-both-sentences": ("no-sentence-that-no-run-stops-it", _LAUNCH_STOPS, f"{_LAUNCH_STOPS} {_EARLIER}"),
}


@pytest.mark.parametrize("case", [*_CLAUSES, *_SEEDED])
def test_blocker_and_launch_sentences(case):
    text = _STAGE.read_text(encoding="utf-8")
    if case in _SEEDED:
        clause, words, instead = _SEEDED[case]
        assert not _CLAUSES[clause][0](text.replace(words, instead))
        return
    holds, words = _CLAUSES[case]
    assert text.count(words) == 1 and holds(text)


def _section_lines(text: str) -> list[str]:
    """Each paragraph, list item and command of the section; none where the page has none."""
    return text.split(f"\n{_SECTION}\n")[1].split("\n## ")[0].splitlines() if f"\n{_SECTION}\n" in text else []


# What one line of the section says, by the words it must hold.
_SAYS = {
    "the-refusal": ("`live_run`", "`run_launch.py`", "is being run in this checkout"),
    "why-it-refuses": ("switches the checkout", "nobody committed", "No branch, file or commit"),
    "a-folder-of-its-own": ("`git worktree add --detach`", "in a terminal", "start Claude Code in that folder", "start the Epic there"),
    "this-folder-later": ("has ended", "closed its session", "commit or stash", "`git status`"),
    "what-to-copy": ("keeps out of git", "`_bmad/`", "`.claude/skills/`", "planning files"),
    "the-dependencies": ("install the project's dependencies",),
    "what-not-to-copy-into-a-worktree": ("Leave `.claude/settings.local.json` out", "main checkout's"),
    "copy-back-before-the-worktree-goes": ("`git worktree remove", "copy the artifacts git ignores back", "without a word"),
    "when-a-clone": ("a separate clone", "below the top", "not the `.git`", "own settings file alone"),
    "the-clone": ("git clone -b <protected branch> <this folder> <clone>",),
    "a-base-the-clone-does-not-hold": ("starts from another branch", "`git -C <clone> branch <branch> origin/<branch>`"),
    "the-address-of-the-remote": ("git -C <this folder> remote get-url origin",),
    "the-clones-origin": ("git -C <clone> remote set-url origin <address>",),
    "why-the-origin-is-pointed-elsewhere": ("`origin`", "the folder it was cloned from", "push"),
    "what-not-to-copy-into-a-clone": ("Never copy `.claude/settings.local.json` into the clone", "the first repository's guard"),
    "limit-a-resumed-session": ("**A resumed session reads as gone until it starts a story.**", "new process", "let the resumed run start its next story"),
    "limit-the-latch-before-the-refusal": (
        "**The refusal comes after the second Epic's first stage.**",
        "replaces the recall latch of the live run",
        "`NOTE recall-latch-missing`",
        "resume",
    ),
    "limit-the-latch-in-the-worktree": (
        "**A session in the new folder is held to the first run's latch until its own launch.**",
        "claude-mem",
        "go on to the launch",
    ),
    "limit-the-driver-between-two-stories": (
        "**`drive_epic.py` has no live process between two stories.**",
        "take the folder in that gap",
        "refused",
        "start the driver again",
    ),
    "limit-an-artifacts-folder-outside": (
        "**An artifacts folder outside the checkout is shared by every run.**",
        "`implementation_artifacts`",
        "`{project-root}`",
    ),
}


def _is_said(text: str, words: tuple[str, ...]) -> bool:
    return any(all(word in line for word in words) for line in _section_lines(text))


@pytest.mark.parametrize("case", [*_SAYS, *(f"seeded-{said}" for said in _SAYS)])
def test_docs_section_on_a_second_epic(case):
    text, words = _DOCS.read_text(encoding="utf-8"), _SAYS[case.removeprefix("seeded-")]
    if case.startswith("seeded-"):
        # Each of the words in turn taken out of the section, one after the other.
        for word in words:
            head, *rest = text.split(f"\n{_SECTION}\n")
            assert not _is_said(f"\n{_SECTION}\n".join([head, *(part.replace(word, "") for part in rest)]), words), word
        return
    assert _is_said(text, words)
