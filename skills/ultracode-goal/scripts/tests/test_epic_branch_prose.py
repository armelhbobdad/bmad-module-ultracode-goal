#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""The Preflight stage makes the Epic branch, and switches to it, through `run_launch.py` alone.

- `test_branch_made_by_run_launch`: `references/preflight.md` makes the launch
  call once, in its remediation pass; the bullet on a protected branch, the
  branch step and step 5's Epic-branch bullet name the launch as what makes the
  branch and switches to it; and no command of the file makes, moves or checks
  out a branch through git. Each seeded case puts one git command back, or takes
  the launch out of one of those places, and the check reports it.
- `test_launch_waits_for_the_segment_launch`: the branch step makes the call only
  after a check that exited 0 and launched the segment, or that ran on a pinned
  repository and waits on no blocker; never after a check that exited 1; after
  the scaffold and one more check, which the count of re-runs allows, where a
  missing test framework held the launch; and not at all where a blocker this
  pass cannot clear holds it. Each seeded case drops or turns round one of
  these, and the check reports it.
- `test_launch_comes_before_the_commit`: the remediation commit refuses on a
  protected branch, so the call that makes the Epic branch comes first.
- `test_a_held_back_repeat_is_no_second_failure`: a call that failed is made
  once more, and UCG's guard may hold that repeat back while the slot of the
  first is fresh. The branch step says to wait the seconds the guard names and
  then make the call, and the remediation commit, both run-end calls and the
  call of a story start point there. Each seeded case takes one of them out, and
  the check reports it.

Every value here is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_PREFLIGHT = Path(__file__).resolve().parents[2] / "references" / "preflight.md"
_FINALIZE = _PREFLIGHT.with_name("finalize.md")
_EXECUTE = _PREFLIGHT.with_name("execute.md")

_CALL = (
    "<start path> -I -S -B {skill-root}/scripts/run_launch.py --epic <id> --profile <production|light> "
    "--mode <attended|headless>"
)
_STEP_HEAD = "**The branch step: launch the run.**"
_BULLET_HEAD = "- **On a protected branch** (`git_branch`):"
_ARMED_HEAD = "- **Epic branch.**"

# A git command that makes, moves or checks out a branch: `git`, any options of its own, then the subcommand, or a new
# worktree on a new branch.
_BY_HAND = re.compile(
    r"\bgit(?:\s+-{1,2}\S+(?:\s+[^\s`-]\S*)?)*\s+(?:(?:checkout|switch|branch|update-ref|symbolic-ref)\b|worktree\s+add\s+(?:[^`]*\s)?-[bB]\b)"
)


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _section(text: str, start: str, end: str) -> str:
    at = text.index(start)
    return text[at : text.index(end, at)]


def _remediation(text: str) -> str:
    return _section(text, "## 2. Auto-remediation pass", "\n## 3. ")


def _line(text: str, head: str) -> str:
    """The one line of `text` that starts with `head`; empty where there is none."""
    found = [line for line in text.splitlines() if line.startswith(head)]
    return found[0] if len(found) == 1 else ""


def _branch_step(text: str) -> str:
    """The branch step: from its head to the next bold head of the remediation pass."""
    pass_ = _remediation(text)
    if pass_.count(_STEP_HEAD) != 1:
        return ""
    at = pass_.index(_STEP_HEAD)
    after = pass_.index("\n**", at)
    return _flat(pass_[at:after])


def _branch_problems(text: str) -> list[str]:
    """Each place of the Preflight stage `text` that does not make or reach the Epic branch through the launch."""
    problems = [f"a git command: {found}" for found in _BY_HAND.findall(_flat(text))]
    if text.count(_CALL) != 1 or _remediation(text).count(_CALL) != 1:
        problems.append("the launch call does not stand once, in the remediation pass")
    step = _branch_step(text)
    if "It creates `{workflow.epic_branch_prefix}<epic-id>` where that branch is absent and switches to it" not in step:
        problems.append("the branch step does not say that the launch makes the branch")
    if "never where HEAD happens to sit" not in step:
        problems.append("the branch step does not say where the branch starts")
    bullet = _line(_remediation(text), _BULLET_HEAD)
    if "with the launch call of the branch step below, never with a git command of your own" not in bullet:
        problems.append("the bullet on a protected branch does not go through the launch")
    armed = _line(text, _ARMED_HEAD)
    if "Step 2's launch created it, where it was absent, and switched to it" not in armed:
        problems.append("step 5 does not name the launch")
    return problems


_BY_LAUNCH = "with the launch call of the branch step below, never with a git command of your own"
_SEEDED_BRANCH = {
    "seeded-checkout-b": (_BY_LAUNCH, "with `git checkout -b`"),
    "seeded-checkout-b-beside-the-launch": (_BY_LAUNCH, f"{_BY_LAUNCH}; `git checkout -b` carries the tree across"),
    "seeded-switch-c": ("never where HEAD happens to sit", "never where HEAD happens to sit, or run `git switch -c`"),
    "seeded-git-branch": ("never where HEAD happens to sit", "never where HEAD happens to sit (`git branch <name>` first)"),
    "seeded-switch-in-another-folder": (
        "never where HEAD happens to sit",
        "never where HEAD happens to sit (`git -C {project-root} switch main` first)",
    ),
    "seeded-worktree-on-a-new-branch": (
        "never where HEAD happens to sit",
        "never where HEAD happens to sit (or `git worktree add -b <name> <path>`)",
    ),
    "seeded-second-call": ("## Progression\n", f"```\n{_CALL}\n```\n\n## Progression\n"),
    "seeded-call-left-out": (_CALL, "the launch"),
    "seeded-step-5-by-hand": ("Step 2's launch created it, where it was absent, and switched to it", "Create it here"),
    "seeded-branch-step-left-out": (_STEP_HEAD, "**Launch the run.**"),
}


@pytest.mark.parametrize("case", ["the-stage-as-it-is", *_SEEDED_BRANCH])
def test_branch_made_by_run_launch(case):
    text = _PREFLIGHT.read_text(encoding="utf-8")
    if case in _SEEDED_BRANCH:
        old, new = _SEEDED_BRANCH[case]
        assert text.count(old) == 1, f"preflight.md no longer holds {old!r} once"
        assert _branch_problems(text.replace(old, new)) != []
        return
    assert _branch_problems(text) == []


# What the branch step, and the pass's count of re-runs, say of when the call is made.
_AFTER_A_LAUNCH = (
    "Make it only after a check that exited 0 and either launched the segment (its `launch` holds a `segment`) or ran on "
    "a pinned repository and names no blocker the launch waits on (no `launch`, or one with no `waits_on`)"
)
_NEVER_AFTER_EXIT_1 = (
    "Never make it after a check that exited 1, whatever else that check printed: it ended in the segment launch's one-line "
    "refusal, so show that line and stop"
)
_SCAFFOLD_FIRST = (
    "Where `waits_on` names a blocker this pass clears (a missing test framework), clear it first, run the check again, "
    "which launches the segment, then make the call"
)
_NOT_AT_ALL = (
    "Where it names one this pass cannot clear, do not make the call: step 4 stops the run, with nothing of the launch written"
)
_COUNTED = (
    "The check that launches a held segment, before the branch step, is a run of its own that this count allows beside them."
)
_RULES = (_AFTER_A_LAUNCH, _NEVER_AFTER_EXIT_1, _SCAFFOLD_FIRST, _NOT_AT_ALL)


def _launch_problems(text: str) -> list[str]:
    """Each rule on when the branch step makes the launch call that the Preflight stage `text` does not give."""
    step = _branch_step(text)
    problems = [rule for rule in _RULES if rule not in step]
    closing = _flat(_line(_remediation(text), "Log each remediation to `.decision-log.md`"))
    return problems + [rule for rule in (_COUNTED,) if rule not in closing]


_SEEDED_LAUNCH = {
    "seeded-after-any-check": (" that exited 0 and either launched the segment (its `launch` holds a `segment`)", " that launched the segment"),
    "seeded-waiting-launch": (" (no `launch`, or one with no `waits_on`)", ""),
    "seeded-after-exit-1": ("Never make it after a check that exited 1", "Make it too after a check that exited 1"),
    "seeded-scaffold-after": ("clear it first, run the check again, which launches the segment, then make the call", "make the call, then clear it"),
    "seeded-held-launch": ("do not make the call: step 4 stops the run", "make the call: step 4 stops the run"),
    "seeded-uncounted-check": (_COUNTED, ""),
}


@pytest.mark.parametrize("case", ["the-stage-as-it-is", *_SEEDED_LAUNCH])
def test_launch_waits_for_the_segment_launch(case):
    text = _PREFLIGHT.read_text(encoding="utf-8")
    if case in _SEEDED_LAUNCH:
        old, new = _SEEDED_LAUNCH[case]
        assert text.count(old) == 1, f"preflight.md no longer holds {old!r} once"
        assert len(_launch_problems(text.replace(old, new))) == 1
        return
    assert _launch_problems(text) == []


def test_launch_comes_before_the_commit():
    pass_ = _remediation(_PREFLIGHT.read_text(encoding="utf-8"))
    assert pass_.index(_CALL) < pass_.index("**The remediation commit.**")
    ordering = _flat(_line(pass_, "**Ordering.**"))
    assert (
        "the launch call comes before the remediation commit, which is the `git_clean` clear and refuses on a protected "
        "branch" in ordering
    )


# The repeat a failed call gets, held back by the guard while the slot of the first call is fresh.
_WAIT = (
    "A refusal by UCG's guard under `G-kernel-form-04`, which holds a call back while the slot of an earlier one is "
    "still fresh, is not that second failure: wait the seconds it names, then make the call."
)
_WAITED_OUT = "once more, a refusal under `G-kernel-form-04` waited out first, as the branch step's last bullet says"
_WAITED_OUT_AT_THE_END = (
    "once more, a refusal under `G-kernel-form-04` waited out first, as the last bullet of the branch step in "
    "`references/preflight.md` says"
)


def _wait_problems(preflight: str, finalize: str, execute: str) -> list[str]:
    """Each place that has a failed call made once more and does not tell a call held back from a second failure."""
    step = _branch_step(preflight)
    said = {
        "the branch step": f"when it fails again, log the whole message and stop. {_WAIT}" in step[step.rindex(" - **") :],
        "the remediation commit": _WAITED_OUT in _line(preflight, "- **When it exits non-zero,** it committed nothing"),
        "the run-end call of a stop": _WAITED_OUT in _line(preflight, "**End the run before the STOP**"),
        "the run-end call of the last stage": _WAITED_OUT_AT_THE_END
        in _line(finalize, "**This never gates.** When the call is refused or exits non-zero,"),
        "the call of a story start": _WAITED_OUT_AT_THE_END in _line(execute, "**The re-assertion sweep is one script call"),
    }
    return [place for place, found in said.items() if not found]


_POINTER = ", a refusal under `G-kernel-form-04` waited out first, as the branch step's last bullet says"
_SEEDED_WAIT = {
    "seeded-the-branch-step-without-the-sentence": ("preflight", f" {_WAIT}", "", "the branch step"),
    "seeded-the-wait-counted-as-a-failure": ("preflight", "is not that second failure", "is that second failure", "the branch step"),
    "seeded-no-seconds-to-wait": ("preflight", "wait the seconds it names, then make the call", "stop", "the branch step"),
    "seeded-the-remediation-commit-without-it": ("preflight", f"{_POINTER}. When", ". When", "the remediation commit"),
    "seeded-a-stop-without-it": ("preflight", f"{_POINTER}; when", "; when", "the run-end call of a stop"),
    "seeded-the-last-stage-without-it": (
        "finalize",
        _WAITED_OUT_AT_THE_END.removeprefix("once more"),
        "",
        "the run-end call of the last stage",
    ),
    "seeded-a-story-start-without-it": ("execute", _WAITED_OUT_AT_THE_END.removeprefix("once more"), "", "the call of a story start"),
}


@pytest.mark.parametrize("case", ["the-stages-as-they-are", *_SEEDED_WAIT])
def test_a_held_back_repeat_is_no_second_failure(case):
    stages = {"preflight": _PREFLIGHT, "finalize": _FINALIZE, "execute": _EXECUTE}
    texts = {name: path.read_text(encoding="utf-8") for name, path in stages.items()}
    if case in _SEEDED_WAIT:
        file, old, new, place = _SEEDED_WAIT[case]
        assert texts[file].count(old) == 1, f"{file}.md no longer holds {old!r} once"
        texts[file] = texts[file].replace(old, new)
        assert _wait_problems(**texts) == [place]
        return
    assert _wait_problems(**texts) == []
