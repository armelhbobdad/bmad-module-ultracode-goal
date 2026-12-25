#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""What the docs pages, the stage files and the scripts' own texts say of the limit on failed rounds, of the turns, which
bound no story, of the runs a launch ends, of the guard's rules, of a boundary and of its summary, of who writes the allow
rules, of the login a story start uses and of a second Epic beside a live run, held against the code.

- The list of escalation kinds in references/execute.md names each kind of lib/vocab.py that a story stops with, but for
  the two hand-offs the same file sets out elsewhere.
- docs/_internal/STABILITY.md names the turn and round guards of customize.toml.
- Each sentence of `_SAID` stands once in its file. Its seeded twin, the same file with the words the sentence replaced,
  must be reported.

Stdlib + pytest only.
"""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_ROOT = _SCRIPTS.parents[2]
_SKILL = "skills/ultracode-goal/"
sys.path.insert(0, str(_SCRIPTS))

from lib import vocab  # noqa: E402

# The hand-offs, which references/execute.md sets out where it says how a run splits a story.
_HAND_OFFS = {"story-decomposed", "defined-not-driven"}

# Where a text says it, what it says, and what it said before.
_SAID = {
    "the-toolbox-the-skill-orchestrates": (
        _SKILL + "SKILL.md",
        "(`bmad-sprint-planning`, `bmad-code-review`, `bmad-retrospective`)",
        "(`bmad-sprint-planning`, `bmad-code-review`, `bmad-correct-course`, `bmad-retrospective`)",
    ),
    "the-toolbox-the-architecture-page-names": (
        "docs/architecture.md",
        "`bmad-sprint-planning`, `bmad-code-review`, `bmad-retrospective`, and UCG's own story skills",
        "`bmad-sprint-planning`, `bmad-code-review`, `bmad-correct-course`, `bmad-retrospective`, and UCG's own story skills",
    ),
    "the-escalated-reloops-of-the-gate-trail": (
        _SKILL + "references/finalize.md",
        "an amendment of its own AC or a change of the planning documents, or of one the gate loop's limit on failed rounds stopped;",
        "or an amendment of its own AC;",
    ),
    "what-the-close-of-an-epic-prints": (
        _SKILL + "references/finalize.md",
        "and each pin break and re-arm of the Epic's segments (`breaks_and_rearms`).",
        "and every step-log entry since the last pin.",
    ),
    "what-the-ledger-takes": (
        _SKILL + "references/gate.md",
        "parked decisions, the part of a criterion only CI can judge, and the rows open `gate-gap:` lines become)",
        "parked decisions, and the rows open `gate-gap:` lines become)",
    ),
    "what-the-ledger-takes-on-the-gate-model-page": (
        "docs/gate-model.md",
        "parked decisions, the part of a criterion only CI can judge, and the coverage gaps automate logged",
        "parked decisions, and the coverage gaps automate logged",
    ),
    "what-the-ledger-takes-on-the-stages-page": (
        "docs/how-it-works.md",
        "parked decisions, the part of a criterion only CI can judge, and the coverage gaps the gate's automate pass logged",
        "parked decisions, and the coverage gaps the gate's automate pass logged",
    ),
    "the-limit-in-the-preflight-report": (
        _SKILL + "references/preflight.md",
        "max_failed_rounds: int, max_failed_rounds_fallback: str,",
        "",
    ),
    "the-way-back-after-a-stop-on-the-mode": (
        _SKILL + "references/preflight.md",
        "After a stop on the permission mode alone, the way back in is a session in Auto Mode, or an attended launch whose operator "
        "accepts the mode; after any other, name `/ucg-resolve` as the way back in:",
        "Name `/ucg-resolve` as the way back in:",
    ),
    "the-runs-a-launch-leaves-open": (
        _SKILL + "references/preflight.md",
        "one whose process cannot be told live from gone stays open here, until a segment launch consumes a boundary declaration.",
        "",
    ),
    "who-closes-a-run-left-open": (
        _SKILL + "references/preflight.md",
        "or, where that cannot be told, a segment launch that consumes a boundary declaration does.",
        "",
    ),
    "the-line-of-a-run-end-that-failed": (
        _SKILL + "scripts/run_launch.py",
        'Where that cannot be " "told, the segment launch that consumes a boundary declaration closes it."',
        "",
    ),
    "the-reasons-of-a-run-end": (
        _SKILL + "scripts/lib/vocab.py",
        "is gone, or, where that launch consumes a boundary declaration, cannot be told live from gone:",
        "is gone:",
    ),
    "the-exit-code-of-the-sweep": (
        _SKILL + "scripts/preflight_check.py",
        "the latch, the tracked fact and the rest of the story block never move the exit code",
        "the latch, the tracked fact and the story block never move the exit code",
    ),
    "what-bounds-a-story-on-the-architecture-page": (
        "docs/architecture.md",
        "What bounds a runaway story is the **limit on failed rounds**, which reads no turn count: at `max_failed_rounds` failed checks "
        "in a row (3 by default), from the gate or from the review step, `preflight_check.py` stops the story before its next fix round "
        "is planned, and the run asks the operator. Turns bound nothing:",
        "Three layers can bound a runaway story, in order of authority:",
    ),
    "what-the-stop-hook-does-on-the-architecture-page": (
        "docs/architecture.md",
        "The count is a record: the heartbeat and the run report show it, and no story start, resume, re-loop or gate reads it to decide "
        "anything.",
        "The conductor reads it before a story starts and before each re-loop, where the gate's re-loop budget turns a re-loop that would "
        "exceed the ceiling into `escalate`.",
    ),
    "the-limit-among-the-knobs": (
        "docs/architecture.md",
        "the limit on failed checks in a row (`max_failed_rounds`),",
        "",
    ),
    "the-limit-in-troubleshooting": (
        "docs/troubleshooting.md",
        "What bounds a runaway story is the limit on failed rounds: at `max_failed_rounds` failed checks in a row (3 by default) the "
        "story stops before its next fix round and asks, whatever its turn count, and `/ucg-resolve` grants it more. Turns bound "
        "nothing.",
        "Three layers can bound a runaway story.",
    ),
    "what-can-stop-a-story-in-troubleshooting": (
        "docs/troubleshooting.md",
        "So the count is advisory; what can stop the story is the limit on failed rounds,",
        "So at this layer the ceiling is advisory; what can stop the story is the conductor's re-loop budget checked against this count,",
    ),
    "the-turn-counter-after-a-close": (
        "docs/troubleshooting.md",
        "Closing it leaves that story's turn counter alone:",
        "Closing it resets that story's turn counter,",
    ),
    "the-limit-in-the-comparison": (
        "docs/comparison.md",
        "UCG by `max_failed_rounds` (default 3), where a story that failed that many checks in a row, at the gate or in code review, "
        "stops and asks before its next fix round. Turns bound no pass:",
        "UCG by `max_turns_per_story`, where a re-loop that would exceed the budget escalates instead",
    ),
    "the-bound-of-a-story-in-the-comparison": (
        "docs/comparison.md",
        "UCG's is that limit on failed rounds, checked before each fix round, while the turns the Stop hook counts stop no story",
        "UCG's is a turn ceiling the Stop hook counts and the gate's re-loop budget checks before each re-loop",
    ),
    "the-pieces-that-bound-the-loop-in-the-comparison": (
        "docs/comparison.md",
        "the preflight scripts with their limit on failed rounds, and the commit guard) bound the loop rather than run it,",
        "and a budget hook that records turns but never blocks) bound the loop rather than run it, and only as far as those turn counts "
        "can see.",
    ),
    "the-bounds-of-the-stable-keys": (
        "docs/_internal/STABILITY.md",
        "The runaway bound is failed checks in a row, via `max_failed_rounds`, never tokens, and turns are only recorded, beside "
        "`max_turns_per_story`.",
        "The runaway bounds are turns, via `max_turns_per_story`, and failed checks in a row, via `max_failed_rounds`, never tokens.",
    ),
    "the-bound-in-the-comment-of-a-retired-key": (
        _SKILL + "customize.toml",
        "the runaway # bound is failed checks in a row, via max_failed_rounds, and turns are only # recorded, beside max_turns_per_story.",
        "the runaway # bound is turns only, via max_turns_per_story.",
    ),
    "what-a-gate-fail-does": (
        "docs/gate-model.md",
        "| `FAIL` | `reloop` | hand the findings to `ucg-dev-story` as a fix round, re-run the story within the limit on failed rounds |",
        "| `FAIL` | `reloop` | run `bmad-correct-course`, re-run the story within budget |",
    ),
    "the-reloop-in-the-stage-chart": (
        "docs/how-it-works.md",
        'Correct["Fix round via ucg-dev-story"]',
        'Correct["bmad-correct-course"]',
    ),
    "the-rules-beside-the-seven-invariants": (
        "SECURITY.md",
        "On a repository a 9.0.0 launch pinned, six rules judge calls of UCG's own scripts.",
        "",
    ),
    "the-rules-on-calls-of-ucg-s-own-scripts": (
        "SECURITY.md",
        "Three are on the session that calls `resolve_write.py`, the script that records an operator's decision: the guard refuses "
        "that call from an agent (`G-attended-step-01`), from the session of a headless run of the current segment, open or ended "
        "(`G-attended-step-02`), and from a session whose own run is in the middle of a story (`G-attended-step-03`)",
        "",
    ),
    "the-rules-on-the-architecture-page": (
        "docs/architecture.md",
        "On a repository a 9.0.0 launch pinned, the guard holds rules beside the seven:",
        "",
    ),
    "the-writer-s-callers": (
        "docs/architecture.md",
        "the guard refuses its call from an agent, a headless run's session and a session in the middle of a story",
        "",
    ),
    "the-summary-in-the-comparison": (
        "docs/comparison.md",
        "to assemble all of it on demand, beside a summary of what UCG's own records hold of the current segment and, from the local "
        "settings file, of the approvals saved since its launch |",
        "to assemble all of it on demand |",
    ),
    "the-summary-among-the-files-of-the-view": (
        "docs/comparison.md",
        "assembled from those same files and, for the boundary summary, from UCG's own records and, for the approvals saved since the "
        "segment's launch, from the local settings file:",
        "assembled from those same files:",
    ),
    "the-summary-in-the-file-layout": (
        "docs/architecture.md",
        "# Read-only status view over a run, with the boundary summary of the repository",
        "# Read-only status view over a run",
    ),
    "the-summary-in-the-help-catalog": (
        _SKILL + "assets/module-help.csv",
        "an index of known run folders, and the boundary summary of what UCG's own records hold of the current segment and, from the local "
        "settings file, of the approvals saved since its launch.",
        "and an index of known run folders.",
    ),
    "the-summary-in-the-briefing": (
        _SKILL + "references/preflight.md",
        "beside the boundary summary of what UCG's own records hold of the current segment and, from the local settings file, of the "
        "approvals saved since its launch, and shows the run without touching it.",
        "and shows the run without touching it.",
    ),
    "what-the-summary-shows-last": (
        "skills/ucg-status/SKILL.md",
        "the remediation commits, and how long the pass over the boundary before the segment took (see below)",
        "and the remediation commits (see below)",
    ),
    "the-losses-the-summary-cannot-show": (
        "skills/ucg-status/SKILL.md",
        "Some losses leave no trace, so the summary cannot show them:",
        "",
    ),
    "the-limit-stops-in-the-help-catalog": (
        _SKILL + "assets/module-help.csv",
        "the deferred-work ledger and the pending stops at the limit on failed rounds, walk them",
        "and the deferred-work ledger, walk them",
    ),
    "the-limit-stops-of-a-blocked-drive": (
        "docs/operating-tips.md",
        "every pending decision, from the sidecars and from the stops at the limit on failed rounds, and walks them.",
        "every pending decision from the sidecars and walks them.",
    ),
    "the-limit-on-the-reloop-edge": (
        "docs/how-it-works.md",
        "The limit on failed rounds bounds the reloop edge: at `max_failed_rounds` failed checks in a row (3 by default) the story "
        "escalates with kind `failed-round-limit` before its next fix round is planned, until the operator grants it more. Turns do not "
        "bound it:",
        "The reloop edge re-runs the story only while turn budget remains (`max_turns_per_story`); once exhausted, a FAIL becomes an "
        "escalate.",
    ),
    "how-a-story-leaves-execute": (
        "docs/how-it-works.md",
        "| every story committed at green, or a story stopped at the limit on failed rounds escalates |",
        "| every story committed at green, or a resume already at the turn ceiling escalates |",
    ),
    "the-condition-names-no-turns": (
        "docs/how-it-works.md",
        "that encodes the Definition-of-Done and names no number of turns,",
        "that encodes the Definition-of-Done and carries the literal \"…or stop after N turns\" escape clause,",
    ),
    "what-reads-the-turn-count": (
        "docs/how-it-works.md",
        "The Stop hook records a turn count, once per response, which the heartbeat and the run report show and which decides nothing.",
        "The Stop hook records a turn count, once per response, which the conductor reads before each story and each re-loop.",
    ),
    "what-bounds-a-story-on-the-reasons-page": (
        "docs/why-ultracode-goal.md",
        "at `max_failed_rounds` failed checks in a row (3 by default) that call, a script, stops the story before the fix round is "
        "planned, and the run asks you. Turns bound nothing:",
        "A **Stop** hook tracks turns against `max_turns_per_story` and writes an escalation marker when it is breached,",
    ),
    "what-the-stop-hook-does-on-the-security-page": (
        "SECURITY.md",
        "The count is a record: this hook lets the stop proceed and never blocks. What stops a runaway story is the limit on failed rounds",
        "This hook records the overrun and lets the stop proceed; it never blocks.",
    ),
    "a-state-root-inside-the-repository": (
        _SKILL + "scripts/lib/ucg_records.py",
        "A folder inside the repository is taken, and is the operator's own choice:",
        "",
    ),
    "the-reloop-in-the-gate-stage": (
        "docs/how-it-works.md",
        "then hand the items to `ucg-dev-story` to fix and re-run the story within the limit on failed rounds)",
        "then hand the items to `ucg-dev-story` to fix and re-run the story within the remaining budget and the limit on failed rounds)",
    ),
    "what-a-gate-fail-does-in-the-skills-rules": (
        _SKILL + "SKILL.md",
        "a P0/critical FAIL never defers: it re-loops within the limit on failed rounds or escalates.",
        "a P0/critical FAIL never defers: it re-loops within budget or escalates.",
    ),
    "what-a-gate-fail-does-beside-the-ledger": (
        "docs/gate-model.md",
        "a FAIL or a P0/critical finding re-loops within the limit on failed rounds or escalates.",
        "a FAIL or a P0/critical finding re-loops within budget or escalates.",
    ),
    "what-the-launch-briefing-says-of-turns": (
        "docs/getting-started.md",
        "the turns the Stop hook records per story (no story stops at `max_turns_per_story`, and it caps neither time nor cost), the "
        "limit on failed rounds, where a story stops and asks,",
        "the per-story turn ceiling (it sizes stories; it does not cap time or cost),",
    ),
    "what-bounds-the-reloops-inside-one-response": (
        _SKILL + "references/execute.md",
        "In a single attended or `-H` session with no operator `/goal`, only the limit on failed rounds bounds re-loops spent inside "
        "one response;",
        "In a single attended or `-H` session with no operator `/goal`, nothing bounds re-loops spent inside one response;",
    ),
    "whose-stops-the-hook-counts": (
        "docs/troubleshooting.md",
        "On a repository a 9.0.0 launch pinned, whose hooks start in the kernel start form, the hook counts only the stops of the run's "
        "own session, and books them to the story `.current-story` names. A hook an 8.x release armed books the stops of every session "
        "that runs it, not only the conductor's, until a 9.0.0 launch arms the hooks again.",
        "The hook books the stops of every session that runs it to the story `.current-story` names, not only the conductor's, so the "
        "count holds more than the story's own work:",
    ),
    "when-to-keep-other-sessions-closed": (
        "docs/troubleshooting.md",
        "Where an 8.x release armed the hooks, keep other Claude Code sessions on the project closed while a story is current.",
        "Keep other Claude Code sessions on the project closed while a story is current.",
    ),
    "what-reports-a-child-row-below-its-parent": (
        _SKILL + "references/execute.md",
        "so Stage 2 of the next run reports it uncovered (a resume that goes straight to Execute does not run that check).",
        "so preflight's next check, a resume's included, reports it uncovered.",
    ),
    # Who writes the allow rules on a repository a launch has pinned, and when a new entry takes effect.
    "who-writes-the-rules-in-security": (
        "SECURITY.md",
        "UCG's own scripts make that write and no session does: a segment launch, a pin break and `rearm.py` write the hooks and the "
        "rules together, so an entry you add to `allowlist_commands` gets its rule at the next segment launch or pin break, and a rule "
        "you take out by hand is back after the next of the three.",
        "",
    ),
    "which-approvals-no-start-lists-in-security": (
        "SECURITY.md",
        "a rule you approved yourself is not listed where it reads `Bash(<entry>:*)` for an entry of `allowlist_commands` any segment on "
        "record held, one you have dropped since included, or `Bash(<start path> -I -S -B:*)` for a start path on record.",
        "a rule you approved yourself is not listed where its text equals that of an entry of `allowlist_commands` any segment on record "
        "held, one you have dropped since included.",
    ),
    "which-files-to-take-the-hooks-out-of": (
        "SECURITY.md",
        "the `permissions.allow` entries UCG added, from `.claude/settings.local.json`. In a linked worktree Claude Code reads two files of "
        "that name, the main checkout's and the worktree's own: delete them from each one that holds them.",
        "the `permissions.allow` entries preflight added, from `.claude/settings.local.json`.",
    ),
    "how-to-be-rid-of-a-rule-for-good": (
        "SECURITY.md",
        "To be rid of one for good, take its entry out of `allowlist_commands` as well",
        "",
    ),
    "whose-login-a-story-start-uses": (
        "SECURITY.md",
        "may reach your code host, once, with `git ls-remote <remote>`. Git logs in there with your own ssh keys and credential helpers",
        "",
    ),
    "the-programs-git-starts-for-that-read": (
        "SECURITY.md",
        "(`core.sshCommand`, `credential.helper`, `core.askPass`), and UCG overrides none of the three",
        "",
    ),
    "the-one-override-of-that-read": (
        "SECURITY.md",
        "The read's one override of its own is `--upload-pack=git-upload-pack`: git's own program answers at the host's end, whatever "
        "`remote.<name>.uploadpack` names",
        "",
    ),
    "the-list-of-program-valued-keys": (
        "SECURITY.md",
        "each story start records which keys of the repository's own configuration name a program, and `/ucg-status` shows each key that is "
        "new since the start before, by its name.",
        "",
    ),
    "a-new-entry-in-getting-started": (
        "docs/getting-started.md",
        "a segment launch, a pin break and `rearm.py` write those rules, and no session does: an entry you add gets its rule at the next "
        "segment launch or pin break.",
        "",
    ),
    "a-new-entry-at-the-launch": (
        "docs/how-it-works.md",
        "the segment launch has written the hooks and the allow rules by then, and the skill checks them; an entry added to "
        "`allowlist_commands` gets its rule at the next segment launch or pin break.",
        "",
    ),
    "a-new-entry-at-a-resume": (
        "docs/how-it-works.md",
        "that writes no allow rule: a segment launch, a pin break and `rearm.py` write them, so a new entry of `allowlist_commands` takes "
        "effect at the next segment launch or pin break.",
        "",
    ),
    "a-new-entry-beside-a-refused-write": (
        "docs/troubleshooting.md",
        "UCG's own scripts write them there: the segment launch, a pin break and `rearm.py`, so a new entry of `allowlist_commands` gets its "
        "rule at the next segment launch or pin break.",
        "",
    ),
    "a-new-entry-after-an-interruption": (
        "docs/troubleshooting.md",
        "that writes no allow rule: a segment launch, a pin break and `rearm.py` do, so a new entry of `allowlist_commands` takes effect at "
        "the next segment launch or pin break.",
        "",
    ),
    "the-gh-rules-on-a-pinned-repository": (
        "docs/health-check.md",
        "UCG's own script writes it there, at the next segment launch or pin break.",
        "",
    ),
    "the-graph-rule-on-a-pinned-repository": (
        "docs/knowledge-graph-refresh.md",
        "UCG's own script writes it there, at the next segment launch or pin break.",
        "",
    ),
    "a-new-entry-on-the-architecture-page": (
        "docs/architecture.md",
        "on a pinned repository a segment launch, a pin break and `rearm.py` write them, so a new entry takes effect at the next segment "
        "launch or pin break.",
        "",
    ),
    # What a story start in the main checkout does not read.
    "the-approvals-of-a-worktrees-own-file": (
        "docs/architecture.md",
        "an approval saved in a worktree's own file is not listed there, and where a launch made in the worktree took the list to compare "
        "with, a rule of the worktree's own file reads there as removed.",
        "",
    ),
    # A second Epic beside a live run.
    "what-stays-red-beside-a-live-run": (
        "docs/troubleshooting.md",
        "The `live_run` blocker is non-remediable: a launch would take along what that run has written and nobody committed. So is "
        "`run_history`, which stands where the run history is there and does not read",
        "",
    ),
    "the-hooks-message-names-a-clone-too": (
        "docs/troubleshooting.md",
        "The message that UCG's hooks are not armed names a clone too, where each checkout a segment launch armed has a live run of another "
        "Epic; it names no checkout",
        "",
    ),
    "a-clone-of-a-repository-with-no-origin": (
        "docs/troubleshooting.md",
        "once it has the branches you need, run `git -C <clone> remote remove origin` in place of the third command.",
        "",
    ),
    "the-folders-two-runs-share": (
        "docs/troubleshooting.md",
        "Three keys name such a folder: `implementation_artifacts`, TEA's `test_artifacts` and `trace_output_dir`.",
        "",
    ),
    # Where the lines of the boundary summary come from.
    "the-approval-lines-of-the-status-skill": (
        "skills/ucg-status/SKILL.md",
        "Those on the approvals saved since the launch name the local settings file beside it, which Claude Code writes.",
        "",
    ),
    "the-approval-lines-of-the-summary-script": (
        _SKILL + "scripts/boundary_summary.py",
        "the approvals saved since the launch are told against the local settings files, which Claude Code writes.",
        "",
    ),
    "the-approval-lines-of-the-renderer": (
        _SKILL + "scripts/status_render.py",
        "for the approvals saved since the launch, the local settings files Claude Code writes.",
        "",
    ),
    "the-approval-lines-on-the-architecture-page": (
        "docs/architecture.md",
        "computes the boundary summary from UCG's records and, for the approvals saved since the launch, the local settings files, read-only",
        "computes the boundary summary from UCG's records, read-only",
    ),
}


def _text(path: str) -> str:
    return " ".join((_ROOT / path).read_text(encoding="utf-8").split())


@pytest.mark.parametrize("copy", ["shipped", "seeded"])
@pytest.mark.parametrize("case", list(_SAID))
def test_a_text_says_what_the_code_does(case, copy):
    path, said, before = _SAID[case]
    text = _text(path)
    if copy == "seeded":
        assert text.count(said) == 1, said
        text = text.replace(said, before)
    assert (text.count(said) == 1) is (copy == "shipped")


def _kinds_left_out(stage_text: str) -> list[str]:
    """The kinds of lib/vocab.py the list of kinds under "Escalation sidecar" names nowhere."""
    listed = stage_text.split("### Escalation sidecar", 1)[1].split("**An escalated story keeps no gate build.**", 1)[0]
    return [kind for kind in vocab.ESCALATION_KINDS if kind not in _HAND_OFFS and f"`{kind}`" not in listed]


@pytest.mark.parametrize("copy", ["shipped", "seeded"])
def test_the_stage_text_lists_every_kind_a_story_stops_with(copy):
    stage_text = _text(_SKILL + "references/execute.md")
    if copy == "seeded":
        head, listed = stage_text.split("### Escalation sidecar", 1)
        stage_text = head + "### Escalation sidecar" + listed.replace("`failed-round-limit`", "a stop")
    assert _kinds_left_out(stage_text) == ([] if copy == "shipped" else ["failed-round-limit"])


@pytest.mark.parametrize("copy", ["shipped", "seeded"])
def test_the_stable_keys_name_the_guards_of_a_run(copy):
    """The bounds customize.toml ships for a run, each named among the keys STABILITY.md covers."""
    shipped = tomllib.loads((_ROOT / _SKILL / "customize.toml").read_text(encoding="utf-8"))["workflow"]
    guards = [key for key in shipped if key.startswith("max_")]
    assert {"max_turns_per_story", "max_failed_rounds"} <= set(guards)
    page = (_ROOT / "docs/_internal/STABILITY.md").read_text(encoding="utf-8")
    [keys] = [line for line in page.splitlines() if line.startswith("The keys in the shipped `[workflow]` block")]
    if copy == "seeded":
        keys = keys.replace(" `max_failed_rounds`,", "")
    assert [key for key in guards if f"`{key}`" not in keys] == ([] if copy == "shipped" else ["max_failed_rounds"])


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
