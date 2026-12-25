#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Prose contract for what the stage text says of a repository a segment launch has pinned.

There the launch writes the hooks and the allow rules, so no sentence may have a
session write either, and the story start's check covers more than the hooks.

- `test_each_sentence_stands_in_its_paragraph`: each sentence that says so, once,
  in the paragraph or list item it belongs to: what the session shows the operator,
  what exit 0 of the re-assertion sweep asserts, that the allowlist is checked and
  not written, which file of a linked worktree a merge goes to on a repository no
  launch pinned, what an edit of the hook entries by hand leaves red, and what the
  two blockers on a live run of another Epic stop. For each there is a case whose id
  starts with `seeded`: the text without that sentence.
- `test_every_sentence_on_the_allowlist_is_reviewed`: the opening of each sentence of
  the parent skill and the two stages that names the allowlist, so that a new one is
  read against the rule before it joins the list; the seeded case holds one more.
- `test_the_operators_reasons_have_one_list`: each text that speaks of a reason that
  is the operator's to fix beside a hooks reason points to the re-assertion sweep's
  list, or names each kind; none counts the story skills and the Claude Code version
  as the only two. The seeded cases do.

Stated limit: this is a presence proof over prose. It shows that the instruction is
in the file, not that a conductor obeys it.

Stdlib + pytest only.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_SKILL_ROOT = Path(__file__).resolve().parents[2]
_FILES = {
    "SKILL.md": _SKILL_ROOT / "SKILL.md",
    "execute.md": _SKILL_ROOT / "references" / "execute.md",
    "preflight.md": _SKILL_ROOT / "references" / "preflight.md",
    "troubleshooting.md": _SKILL_ROOT.parents[1] / "docs" / "troubleshooting.md",
    "preflight_check.py": _SKILL_ROOT / "scripts" / "preflight_check.py",
}
_SWEEP = "**The re-assertion sweep is one script call, not a tool action per fact.**"
_HOOKS_REASON = "**A hooks reason is fixed in place, not by a return to Stage 2.**"
# Each case: the file, words of the paragraph or list item, and the sentence that stands in it.
_SENTENCES = {
    "preflight-shows-what-blocks-nothing": (
        "preflight.md",
        "Show the operator what the checks list",
        "Show the operator what the checks list without a blocker or a reason: here each rule of `checks.leftover_gh_rules` with its "
        "file (a rule release 8.0.0 asked for, which a person takes out by hand), and, where a launch was made, each rule of "
        "`launch.entry_rules`, which it wrote for the allowlist; and from step 5's `--assert-armed` call `checks.saved_approvals` "
        "and each line of `checks.run_record.others`. Headless, log them to `.decision-log.md`.",
    ),
    "a-resume-shows-what-fails-nothing": (
        "execute.md",
        _SWEEP,
        "Show the operator what the manifest lists and fails nothing for, `checks.saved_approvals` and each line of "
        "`checks.run_record.others`, and from the resume's own check `checks.leftover_gh_rules`; headless, log them.",
    ),
    "exit-0-asserts-the-pin-and-the-records": (
        "execute.md",
        _SWEEP,
        "On a repository a 9.0.0 launch pinned it asserts too that each input the launch pinned is as the pin holds it, that the pin "
        "library does not read the pin as broken, that the record of this session's run is as its launch wrote it, that nothing "
        "found there keeps UCG's hooks from running (a setting, a variable, a mod of this session's), and that the tip record reads "
        "and holds no protected or Epic branch's move with nothing to explain it.",
    ),
    "the-allowlist-is-checked-by-the-session": (
        "execute.md",
        _SWEEP,
        "the **allowlist** is not asserted: of the permission settings the script reads `permissions.allow` alone, and only to list "
        "what changed there, so check that each entry's rule stands as step 5's **Allowlist** bullet in `references/preflight.md` "
        "says, and log each one that is missing.",
    ),
    "a-missing-rule-sends-nothing-back": (
        "execute.md",
        "Preconditions (asserted, not assumed)",
        "and the allowlist too on a repository no 9.0.0 launch has pinned, while on a pinned one a missing rule is logged and sends "
        "nothing back;",
    ),
    "the-allowlist-in-place-once-checked": (
        "preflight.md",
        "Proceed to `references/define-done.md` only after the gate passed",
        "On a repository a 9.0.0 launch has pinned, the allowlist counts as in place once step 5 has checked it: a missing rule is "
        "logged there and holds nothing up.",
    ),
    "the-two-writes-of-an-unpinned-repository": (
        "preflight.md",
        "**A guard that cannot start**",
        "Only a repository no 9.0.0 launch has pinned has those two writes.",
    ),
    "a-resumes-own-write": (
        "preflight.md",
        "- **Headless:** record a **RED** blocker naming the refused write",
        "When a write of its own after that, which it makes only on a repository no 9.0.0 launch has pinned, is refused in a headless "
        "session, it escalates the story it was about to drive instead",
    ),
    "an-edit-by-hand-in-preflight": (
        "preflight.md",
        "**On a repository a 9.0.0 launch has pinned,** this bullet writes no hook entry",
        "otherwise it is an edit of the file by hand, after which the start stays red unless the edit gives back what the pin holds "
        "or a re-pin follows.",
    ),
    "an-edit-by-hand-in-the-docs": (
        "troubleshooting.md",
        "Any other difference in the hook entries is yours to edit by hand.",
        "The story start stays red after such an edit unless it gives back what the launch pinned, or you have the file pinned again "
        "as it is now (`/ucg-resolve` records that ruling).",
    ),
    "the-file-a-merge-goes-to": (
        "preflight.md",
        "**On a repository no 9.0.0 launch has pinned** (one with no pin witness)",
        "In a linked worktree Claude Code runs the hooks of two files of that name, the main checkout's and the worktree's own, so "
        "merge into the one that holds UCG's hooks already, and into the worktree's own where neither does: a merge into the other "
        "one would make a second guard.",
    ),
    "the-file-a-resumes-merge-goes-to": (
        "execute.md",
        _HOOKS_REASON,
        "re-merge both hooks into the `.claude/settings.local.json` that bullet names, in a linked worktree the one that holds them,",
    ),
    "a-run-history-that-does-not-read": (
        "preflight.md",
        "(`run_history`, `remediable: false`)",
        "the run-history chain does not read, so nothing says whose work the tree holds. The bullet above holds for this blocker "
        "too, and its `detail` names the chain and the way out.",
    ),
    "no-launch-beside-either-blocker": (
        "preflight.md",
        "- **When to make it.**",
        "Nor while the check names `live_run` or `run_history`, whether a segment launch is due or not: the launch refuses there, and "
        "step 4 stops the run.",
    ),
    "which-blocker-comes-first": (
        "preflight.md",
        "Hand the adapter the ordered blocker list",
        "A `live_run` or `run_history` blocker alone stands before the reds.",
    ),
}
# The opening of each sentence that names the allowlist, in the order they stand.
_ON_THE_ALLOWLIST = {
    "SKILL.md": (
        "If the log carries gate verdicts, re-enter Execute at the first story",
        "| 2 | Preflight | Auto-remediate ambers, then hard-gate on red;",
    ),
    "execute.md": (
        "Preconditions (asserted, not assumed): you are on the Epic branch",
        "Routing such a run back to an earlier stage cannot produce the artifact",
        "**On resume, re-enter Execute at the first story whose last logged",
        "Three things the manifest deliberately does **not** cover:",
        "**A hooks reason is fixed in place, not by a return to Stage 2.**",
        "The allowlist ships plain `git add`",
        "One compound shell command that starts them together",
    ),
    "preflight.md": (
        "Pass `--workflow-values` on this call and on every re-run of it",
        "Show the operator what the checks list without a blocker",
        "**A refused settings write.** On a repository no 9.0.0 launch has pinned,",
        "**A permission mode other than Auto Mode.**",
        "A merge that would change nothing makes no write:",
        "- **Allowlist.** Pre-populate the tool allowlist",
        "Write one `Bash(<entry>:*)` allow rule per entry,",
        "This holds for any call a guard refuses this way,",
        "Proceed to `references/define-done.md` only after the gate passed",
        "On a repository a 9.0.0 launch has pinned, the allowlist counts as in place",
    ),
}
_ONE_MORE = "Where a rule of the allowlist is missing, write it into the file."
# Where a text names the operator's reasons beside a hooks reason: words of the paragraph, and how it names them.
_BESIDE = {
    "execute.md-hooks-reason": ("execute.md", _HOOKS_REASON, "a reason that is the operator's to fix (the paragraph above lists them) stands beside it"),
    "execute.md-failed-rounds": (
        "execute.md",
        "**A story at the limit on failed rounds stops.**",
        "a reason that is the operator's to fix (the sweep paragraph above lists them) stands beside it",
    ),
    "preflight.md-hooks-bullet": (
        "preflight.md",
        "With the key, Claude Code refuses the tool call when the guard cannot start",
        "a reason that is the operator's to fix (that sweep lists them) stands beside it",
    ),
    "preflight_check.py-re-merge": (
        "preflight_check.py",
        "_RE_MERGE_WAITS = (",
        "a reason that is the operator's to fix (execute.md's re-assertion sweep lists them) stands beside this one",
    ),
    "troubleshooting.md-resume": (
        "troubleshooting.md",
        "4. Then resume the run.",
        "a reason that is yours to fix: a missing story skill, a Claude Code older than 2.1.295, or, on a repository a 9.0.0 launch "
        "pinned, one about the pin, a setting or a mod that can silence the hooks, a branch that moved with nothing to explain it, "
        "the record of those moves, the run's record, or the code host.",
    ),
}


def _paragraph(name: str, held: str) -> str:
    """The one paragraph or list item of the file `name` that holds `held`, its white space single blanks; of a script, its
    joined text."""
    text = _FILES[name].read_text(encoding="utf-8")
    if name.endswith(".py"):
        return re.sub(r'"\s+"', "", text[text.index(held) :].partition("\n)\n")[0])
    blocks = [" ".join(block.split()) for part in text.split("\n\n") for block in re.split(r"\n(?= *(?:- |\d+\. ))", part)]
    [found] = [block for block in blocks if held in block]
    return found


@pytest.mark.parametrize("case", [*_SENTENCES, *(f"seeded-without-{case}" for case in _SENTENCES)])
def test_each_sentence_stands_in_its_paragraph(case):
    name, held, sentence = _SENTENCES[case.removeprefix("seeded-without-")]
    paragraph = _paragraph(name, held)
    if case.startswith("seeded-"):
        paragraph = paragraph.replace(sentence, "")
    assert paragraph.count(sentence) == (0 if case.startswith("seeded-") else 1)


def _on_the_allowlist(text: str) -> list[str]:
    """Each sentence of `text` that names the allowlist or its rules, in order."""
    lines = [" ".join(line.split()) for line in text.splitlines()]
    sentences = [sentence for line in lines for sentence in re.split(r"(?<=[.!?:]) (?=[A-Z`*])", line)]
    return [sentence for sentence in sentences if re.search(r"allow-?list|allow rule", sentence, re.IGNORECASE)]


@pytest.mark.parametrize("case", [*_ON_THE_ALLOWLIST, *(f"seeded-{name}" for name in _ON_THE_ALLOWLIST)])
def test_every_sentence_on_the_allowlist_is_reviewed(case):
    name = case.removeprefix("seeded-")
    text = _FILES[name].read_text(encoding="utf-8")
    found = _on_the_allowlist(f"{text}\n{_ONE_MORE}\n" if case.startswith("seeded-") else text)
    reviewed = _ON_THE_ALLOWLIST[name]
    alike = len(found) == len(reviewed) and all(map(str.startswith, found, reviewed))
    assert alike is not case.startswith("seeded-"), found


@pytest.mark.parametrize("case", [*_BESIDE, *(f"seeded-{case}" for case in _BESIDE)])
def test_the_operators_reasons_have_one_list(case):
    name, held, words = _BESIDE[case.removeprefix("seeded-")]
    paragraph = _paragraph(name, held)
    if case.startswith("seeded-"):
        paragraph = paragraph.replace(words, "a reason that is the operator's to fix (a skills failure, or a Claude Code below the minimum) stands beside it")
    two_alone = re.search(r"\((?:a skills failure|story skills not installed), or a Claude Code below the minimum\)", paragraph)
    assert (words in paragraph and two_alone is None) is not case.startswith("seeded-")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
