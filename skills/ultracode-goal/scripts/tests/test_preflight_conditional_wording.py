#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Preflight states its conditional rules as conditional.

Three rules in references/preflight.md read as unconditional and were not:

- the TEA-mode step read as a config write (`tea_execution_mode: create`),
  where `tea_execution_mode` is TEA's parallelism setting and Create is the
  choice made at each TEA invocation;
- "the branch is the real undo" holds only when git tracks the artifact tree.
  On a gitignored one the branch undoes the code alone, `git_clean` says
  nothing about what the pass wrote there, and an acceptance criterion that
  reads a file there at test time fails in CI;
- the remediation commit runs with whatever hooks are armed, so no pass takes
  them out, whether it has something to commit or not, and the refusal of a
  settings write stops the run whichever write it is.

Run: uv run --with pytest pytest skills/ultracode-goal/scripts/tests/test_preflight_conditional_wording.py -v
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent
PREFLIGHT = SCRIPTS.parent / "references" / "preflight.md"
PREFLIGHT_CHECK = SCRIPTS / "preflight_check.py"
GUARD = SCRIPTS / "hooks" / "guard_pretooluse.py"


def _text() -> str:
    return PREFLIGHT.read_text(encoding="utf-8")


def _section(heading: str, stop: str = "\n## ") -> str:
    text = _text()
    start = text.index(heading)
    end = text.find(stop, start + len(heading))
    return text[start : end if end != -1 else len(text)]


def _bullet(section: str, prefix: str) -> str:
    hits = [line for line in section.splitlines() if line.startswith(prefix)]
    assert len(hits) == 1, (prefix, len(hits))
    return hits[0]


# --- TEA mode -----------------------------------------------------------------


def test_tea_mode_is_chosen_at_each_invocation_not_written_to_config():
    bullet = _bullet(_section("## 2. Auto-remediation pass"), "- **TEA mode**")
    assert "invoke every TEA workflow this run in **Create** mode" in bullet
    assert "**not** a config value" in bullet
    assert "`auto`, `subagent`, `agent-team` or `sequential`" in bullet
    assert "never write `create` or any other mode word into it" in bullet
    # TEA normalizes a stray value to `auto`, so the step logs it and writes nothing.
    assert "TEA reads a value outside those four as `auto`" in bullet
    assert "log it, and leave the file alone" in bullet
    # The old wording that read as a write of `create` into the key is gone.
    assert "Set/confirm whatever the TEA config exposes" not in bullet


def test_the_script_no_longer_records_a_forced_create_check():
    text = PREFLIGHT_CHECK.read_text(encoding="utf-8")
    assert "forced-Create" not in text
    assert "create  # forced" not in text


# --- a gitignored artifact tree -----------------------------------------------


def test_step1_reports_impl_artifacts_tracked_as_a_fact_not_a_blocker():
    step1 = _section("## 1. Run the mechanical check", "\n## 1b.")
    assert "story_skills,\n          impl_artifacts_tracked}}" in step1
    assert "`impl_artifacts_tracked` is a reported fact, never a blocker" in step1
    assert "`null` only when there is no repository to ask" in step1


def test_step2_forbids_a_test_reading_an_ignored_path():
    step2 = _section("## 2. Auto-remediation pass")
    assert "**A gitignored artifact tree** (`impl_artifacts_tracked: false`)." in step2
    assert "`git_clean: true` says nothing about the story files this pass writes there" in step2
    assert "as a file a test reads at run time: the test would pass here and fail in CI" in step2
    # The blocked account a step-2 branch leads to carries the caveat inline.
    branch = _bullet(step2, "- **On a protected branch**")
    assert "say that it is the undo for the code only, and name what survives it" in branch
    assert "or the run folder or the test-artifacts tree is ignored" in branch
    # The rule binds the whole run, and Define-Done, where most ACs are written, points to it.
    assert "No acceptance criterion or test this run writes (this pass, Define-Done's story creation and ATDD, or Execute)" in step2
    define_done = (SCRIPTS.parent / "references" / "define-done.md").read_text(encoding="utf-8")
    assert "preflight's `impl_artifacts_tracked: false`), no acceptance criterion may have a test read a file" in define_done


def test_step5_and_the_briefing_say_what_the_branch_does_not_undo():
    step5 = _section("## 5. Arm the environment", "\n### Launch briefing")
    arm = _bullet(step5, "- **What the branch does not undo.**")
    assert "When step 1 reported `impl_artifacts_tracked: false`" in arm
    assert "so it undoes the code only" in arm
    # What survives is more than the files the run creates there, and the run
    # folder and test-artifacts check holds whatever the impl tree's value.
    assert "every edit to a file there that git does not track" in arm
    assert "Whatever that value, the run folder (`.decision-log.md`, a ruling file) and the test-artifacts tree survive too" in arm
    assert "check a file path inside each with `git check-ignore`" in arm
    briefing = _section("### Launch briefing", "\n## ")
    line = _bullet(briefing, "- **What the branch does not undo**")
    assert "(only when step 5's bullet of that name found something git ignores)" in line
    assert "omit this line when git tracks all of it" in line
    # It sits right after the kill switch, the line the operator reads for the undo.
    bullets = [b for b in briefing.splitlines() if b.startswith("- ")]
    kill = next(i for i, b in enumerate(bullets) if b.startswith("- **Kill switch:**"))
    assert bullets[kill + 1] == line


# --- the remediation commit ---------------------------------------------------


def test_the_remediation_commit_needs_no_condition():
    step2 = _section("## 2. Auto-remediation pass")
    step = step2[step2.index("**The remediation commit.**") : step2.index("**A refused settings write.**")]
    # With nothing to commit the call is made all the same, and says so.
    assert "With no tracked change there is nothing to commit: it exits 0 with `committed` false." in step
    assert "UCG's hooks stay armed for it" in step
    assert "When the disarm applies" not in step2
    # An earlier run's entries stand until step 5 replaces them, where it writes hooks at all.
    step5 = _section("## 5. Arm the environment", "\n### Launch briefing")
    assert "**Replace, never append.** When the merge writes, it first removes every inner item" in step5
    # No refusal of a settings write is passed over as one the run did not need.
    refused = next(p for p in step2.split("\n\n") if p.startswith("**A refused settings write.**"))
    assert "is no stop" not in refused
    assert "Treat any other refusal of the write" in refused and "as a stop" in refused


def test_the_guard_acts_on_commit_and_push_alone():
    # The stage's one commit goes through a script for this alone: if the guard ever
    # gated another git verb, the `git add` before that call could be refused too.
    spec = importlib.util.spec_from_file_location("guard_pretooluse", GUARD)
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    assert guard._WRITE_VERBS == frozenset({"commit", "push"})
    assert guard._git_writes("git checkout -b epic-4") == set()
    assert guard._git_writes("git commit -m x") == {"commit"}
