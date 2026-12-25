#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Every place where the stage text ends a run makes the run-end call, `run_launch.py --end`.

- `test_every_end_site_calls_end`: one case for each place a run ends. Finalize,
  attended and headless, makes the call before the headless envelope is written
  and before the health check, which halts an attended run. The Preflight
  stage, which makes the launch, makes it at step 4's STOP, before the headless
  emit, and at each attended stop of steps 2 and 5. Each headless emit of the
  first stage makes it too. Beside each case stands a seeded one, which takes
  the call out of that place, and the check of the place reports it.
- `test_no_other_stop_or_emit`: the places are read from the text, not only
  listed: each sentence that stops the run or writes the headless envelope, in
  every stage file and in `SKILL.md`, stands in a paragraph that holds the
  call, goes through a place that does, or is one of the reviewed sentences
  below, each with the reason it ends no run. Each seeded case adds a stop or an
  emit that does none of these, in other words than the text has, one to each
  file or group of files whose text is read its own way, and the check reports
  it.
- `test_the_call_is_made_inside_the_checkout`: Finalize, and the paragraph of the
  Preflight stage that defines the call, say where it is made from.
- `test_a_restart_keeps_the_run`: where the operator is asked to restart Claude
  Code and resume the conversation, the run goes on and no call is made before.
- `test_the_way_out_reaches_the_operator`: Finalize passes on the line that
  names the way out of the run rules, attended and headless, and keeps it out
  of the JSON; preflight's attended stops show it too.
- `test_a_failed_end_stops_nothing`.
- `test_epic_close_called_after_a_passed_rollup`: Finalize makes the call with
  `--epic-close` where the Epic's roll-up has passed, attended and headless, and
  without it on every other route, a `blocked` run's among them; a refused close
  is reported with its ways out and changes no status. One case each, and beside
  it a seeded one that changes the words.
- `test_the_script_closes_the_epic_on_the_verdicts_the_text_names`.

Every value here is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_REFERENCES = Path(__file__).resolve().parents[2] / "references"
_INGEST, _PREFLIGHT, _FINALIZE, _SKILL = "ingest-and-scope.md", "preflight.md", "finalize.md", "SKILL.md"

_CALL = "<start path> -I -S -B {skill-root}/scripts/run_launch.py --end"
_SECTION, _EMIT, _HEALTH = "### End the run", "## Headless output", "## Workflow health check (terminal)"
_STEP_4 = "**End the run before the STOP**, attended or headless, after the unlatch and before the headless emit"
_STEP_4_CALL = "The **run-end call** is step 2's launch call with `--end` as its only argument, in place of every other option."
_STEP_4_REACH = "Every stop of this stage makes it, whichever step stops"
_STAGE_1 = "**Each headless emit of this stage makes the run-end call first**"


def _texts() -> dict[str, str]:
    """Every stage file, and `SKILL.md`, by its name."""
    return {path.name: path.read_text(encoding="utf-8") for path in [*sorted(_REFERENCES.glob("*.md")), _REFERENCES.parent / _SKILL]}


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _section(text: str, head: str) -> str:
    """The section whose heading line is `head`; empty where the file has none."""
    found = re.search(rf"^{re.escape(head)}\n(.*?)(?=^##+ |\Z)", text, re.M | re.S)
    return found[1] if found else ""


def _paragraph(text: str, *words: str) -> str:
    """The one line of `text` that holds every one of `words`; empty where none does."""
    lines = [line for line in text.splitlines() if all(word in line for word in words)]
    assert len(lines) < 2, f"several lines hold {words}"
    return lines[0] if lines else ""


# ---------------------------------------------------------------------------
# The places a run ends
# ---------------------------------------------------------------------------


def _finalize_calls(texts: dict[str, str]) -> bool:
    """Finalize makes the call as one line of its own, for every route, attended and headless, before what follows it."""
    text = texts[_FINALIZE]
    section = _section(text, _SECTION)
    order = [text.find(f"\n{head}\n") for head in ("## Surface the deferred-work ledger", _SECTION, "## Epic-complete hook", "## Escalation hook", _EMIT, _HEALTH)]
    return (
        -1 not in order
        and order == sorted(order)
        and section.splitlines().count(_CALL) == 1
        and "Every route that reaches this stage ends the run here, attended and headless, whatever its outcome." in section
        and "Before the hooks, the headless emit and the health check below, make this call:" in section
    )


def _finalize_emit_after_it(texts: dict[str, str]) -> bool:
    """The headless envelope of Finalize, `complete` or `blocked`, is written after the call."""
    return _finalize_calls(texts) and "The run-end call above comes before the adapter call" in _section(texts[_FINALIZE], _EMIT)


def _step_4_calls(texts: dict[str, str]) -> bool:
    """Step 4 makes the call for every stop of the stage, after the unlatch and before the headless emit."""
    text = texts[_PREFLIGHT]
    rule = _paragraph(text, _STEP_4)
    step_4 = text[text.index("## 4. ") : text.index("\n## 5. ")]
    return bool(rule) and rule in step_4 and _STEP_4_CALL in rule and _STEP_4_REACH in rule


def _step_4_stops_after_it(texts: dict[str, str]) -> bool:
    stop = _paragraph(texts[_PREFLIGHT], "If any fails: write the blockers")
    return _step_4_calls(texts) and "make the run-end call (both at the end of this step), and **STOP**" in stop


def _attended_stop(*words: str):
    """The check of one attended stop of the Preflight stage, the line that holds `words`."""

    def calls(texts: dict[str, str]) -> bool:
        line = _paragraph(texts[_PREFLIGHT], *words)
        unlatch = line.find("the unlatch command")
        return _step_4_calls(texts) and -1 < unlatch < line.find("the run-end call")

    return calls


def _stage_1_calls(reason: str):
    """The check of one headless emit of the first stage, the one whose `reason` this is."""

    def calls(texts: dict[str, str]) -> bool:
        text = texts[_INGEST]
        rule = _paragraph(text, _STAGE_1)
        return text.count(f'`reason` "{reason}') == 1 and f'"{reason}"' in rule and f"`{_CALL}`" in rule

    return calls


# Each place, its check, and what its seeded case takes out: the file, the words and what stands there then.
_SITES = {
    "finalize-attended": (_finalize_calls, (_FINALIZE, f"\n{_CALL}\n", "\n")),
    "finalize-headless-envelope": (_finalize_emit_after_it, (_FINALIZE, "The run-end call above comes before the adapter call", "Go on")),
    "preflight-step-4-stop": (_step_4_stops_after_it, (_PREFLIGHT, " and make the run-end call (both at the end of this step)", "")),
    "preflight-headless-envelope": (_step_4_calls, (_PREFLIGHT, _STEP_4, "**End the run**, attended")),
    "preflight-a-launch-that-fails-twice": (
        _attended_stop("**When it exits non-zero,** the run is not launched"),
        (_PREFLIGHT, "make the run-end call there, and show the operator the message", "and show the operator the message"),
    ),
    "preflight-a-remediation-commit-after-a-story-start": (
        _attended_stop("Where a story was started in a run of this session already, stop"),
        (_PREFLIGHT, "attended with the unlatch command and the run-end call at the end of step 4 first, headless through step 4's blocked exit: both", "both"),
    ),
    "preflight-a-refused-settings-write": (
        _attended_stop("If the operator neither approves nor makes the write, the run stops here"),
        (_PREFLIGHT, ", and make the run-end call there.", "."),
    ),
    "preflight-hooks-not-in-the-launch-form": (
        _attended_stop("names a hooks reason, the run stops"),
        (_PREFLIGHT, "(attended with the unlatch command and the run-end call at the end of step 4 first, headless through", "(headless through"),
    ),
    "preflight-another-reason-from-the-guard": (
        _attended_stop("**Another reason from the guard**"),
        (_PREFLIGHT, "make the run-end call there, and point the operator at", "and point the operator at"),
    ),
    "preflight-a-session-that-runs-no-hooks": (
        _attended_stop("or the resumed session still does not refuse the call, stop"),
        (_PREFLIGHT, " Make the run-end call there too.", ""),
    ),
    "preflight-a-declined-briefing": (
        _attended_stop("If the operator declines, the run stops here"),
        (_PREFLIGHT, "make the run-end call there, then stop.", "then stop."),
    ),
    "ingest-no-bmad-project": (_stage_1_calls("not a BMAD project"), (_INGEST, '"not a BMAD project", "epic', '"epic')),
    "ingest-an-epic-already-complete": (_stage_1_calls("epic already complete"), (_INGEST, '"epic already complete" and', "and")),
    "ingest-an-epic-it-cannot-resolve": (_stage_1_calls("epic unresolved"), (_INGEST, _CALL, "the call")),
}


@pytest.mark.parametrize("site", [name for site in _SITES for name in (site, f"seeded-{site}")])
def test_every_end_site_calls_end(site):
    holds, (file, old, new) = _SITES[site.removeprefix("seeded-")]
    texts = _texts()
    if site.startswith("seeded-"):
        assert texts[file].count(old) == 1, old
        texts[file] = texts[file].replace(old, new)
        assert not holds(texts), "the check holds with the call taken out"
    else:
        assert holds(texts)


# ---------------------------------------------------------------------------
# No other place
# ---------------------------------------------------------------------------

# A sentence that stops the run, or the session that conducts it. `Stop` with a capital is Claude Code's hook event.
_STOPS = re.compile(r"\b(?:stop|stops|stopped|STOP|STOPs|halt|halts|abort|aborts|ends? the (?:run|session|invocation)|exit the run)\b")
_HOOK = re.compile(r"\bStop (?:hook|budget|group)\b")
# The same in every file but the Preflight stage's, whose sentences say so often what else stops (a sweep, a server, a
# gate cycle): one that tells the run to stop, or that says the run, its session or the operator does.
_ENDS = re.compile(
    r"(?i)\b(?:ends?|(?:stop|halt|abort|leave|exit)s?) the (?:run|session|invocation)\b"
    r"|\b(?:run|session|invocation|operator) (?:stop|halt|abort)s\b"
    r"|\b(?:and|then) \**(?:stop|halt|abort)\b|^\W*(?:stop|halt|abort)\b(?!-)"
)
# A sentence that writes the headless envelope.
_EMITS = re.compile(r"headless_envelope\.py (?:complete|blocked)|\bemit (?:the|that|this|its|a|an) (?:same )?(?:five-key |final |canonical )*(?:blocked |complete )?(?:JSON|envelope)\b")
# What a stop says where it goes through a place that makes the call.
_THROUGH = (
    "through step 4's blocked exit",
    "through step 4 ",
    "step 4 stops the run",
    "let the hard gate (step 4) stop the run",
    "stop as the branch step's last bullet says",
    "run-end call",
)
# What an escalation says, which the gate's `escalate` route leads to Finalize by whatever route it comes.
_ESCALATES = ("escalation sidecar", "escalation-<story_id>.json", "escalation route", "`escalate`", "in Stage 6")
# Each other sentence that holds such a word, and why it ends no launched run.
_REVIEWED = {
    "this stage reaches no launch, and an attended stop of it has nothing open": (
        "and `bmad-sprint-planning` (to generate the sprint plan), and **stop**.",
        "This is the only absence that hard-stops at Stage 1;",
        "that is not a hard stop at this stage:",
        "stop and ask (headless:",
    ),
    "the rule of the recall latch, whose stops each make the call at their own place": (
        "**Any stop after this step that does not reach Finalize runs it first**",
        "a refused settings write that stops preflight, a declined launch confirm, an operator who aborts at a checkpoint",
    ),
    "no kernel script starts there, this call's among them": ("Surface the line and stop: no session can change the locale",),
    "a check that refuses, whose stop step 4's rule takes in": (
        "(surface the line and stop:",
        "it ended in the segment launch's one-line refusal, so show that line and stop.",
    ),
    "a launch that stopped part-way, not the run": ("as a launch stopped part-way leaves it",),
    "a sub-skill that halts, which step 4 turns into a stop": (
        "ATDD in Stage 3 hard-halts without a configured framework",
        "`bmad-testarch-ci` halts if the framework is absent",
        "`bmad-generate-project-context` stops at interactive menus",
        "never reaches the remediation halt catch-all below",
        "are interactive and will halt an unattended run",
        "the CI scaffold halts without a framework",
        "**Remediation halt catch-all.**",
        "This mirrors Execute's sub-skill halt catch-all;",
    ),
    "a sentence about step 4's STOP": (
        "a run that STOPs at step 4 now leaves the operator checked out",
        "When the run then stops at step 4, name the commit",
        "the reds clause fails and the run stops.",
        "the run its reason for stopping",
        'FAILS the gate under the "If any fails',
        "**Remove the recall latch before the STOP**",
        "when that fails too, stop all the same",
        "this is not step 4's stop",
        "the run has stopped here (interactive)",
        "Step 4 stops the run, and its `detail` names the ways on.",
    ),
    "the limit on failed rounds, a stop of the story and not of the run": (
        "At the limit the story stops before its next fix round is planned, and asks",
    ),
    "a refused write, whose attended and headless stops are the two bullets below it": (
        "until the assertion that write serves has passed, as a stop.",
    ),
    "a guard that cannot start refuses this call too": ("stop, and say in your reply what the refusal showed",),
    "the hook event of one response, or a call that waits for approval": (
        "Nothing stops at that number, and it caps neither time nor cost.",
        "the budget hook never blocks a stop by design",
        "lets each stop through;",
        "sends each stop back",
        "each stop goes through too;",
        "the stage's own calls would stop for approval",
    ),
    "the end of a run whose call Finalize has made": ("**Attended, it presents every finding and halts**",),
    "which open run stops the launch": ("A live run of another Epic in this checkout stops it, and no other open run does.",),
    "the emit of step 4's exit, which its run-end rule comes before": (
        "instead emit the blocked JSON in the canonical five-key shape",
        "--blockers <a JSON file of the ordered blocker list> --impl-artifacts {workflow.implementation_artifacts}`",
    ),
    "an emit of the first stage, whose rule makes the call before each": (
        "In headless (`-H`), emit the five-key blocked JSON",
        "emit the same five-key blocked JSON (`report`/`deferred_work` `null`) with `reason`",
        'emit the same five-key blocked JSON with `reason` "epic unresolved"',
        "whatever it prints or exits with, emit the JSON all the same.",
    ),
    "Finalize's own end of the run, and what comes after its call": (
        "### End the run",
        "Every route that reaches this stage ends the run here",
        "run the Workflow health check (below), then emit the JSON and stop.",
        "headless_envelope.py complete --decision-log",
        "headless_envelope.py blocked --decision-log",
        "**HALT and wait for input.**",
    ),
    "a bounded invocation, which goes on to Finalize": ("so the invocation stops early and the resume routing below picks the rest up next time.",),
    "a refused adapter call, at an exit whose call comes before it": ("build nothing by hand, record the block and the refusal",),
    "a recall call that failed, after which the run goes on": (
        "Recall is advisory, so a failed call never stops the run.",
        "Recall is advisory, so a failed read never stops the run.",
    ),
    "the light gate, whose verdict is routed as any other": ("run `gate_eval.py --profile light` (below) and stop.",),
    "a re-plan proposed, which parks the criterion and no run": ("propose the re-plan and stop there, re-gating nothing.",),
    "why an escalation writes no settings file": ("the run stops on the operator's reason either way",),
    "a loop of the driver's, not a run": ("an unattended loop would read a healthy advance as no progress and halt.",),
    "a stop of the resume rule, whose rule for each of its stops makes the run-end call before the stop and the emit": (
        "make no launch through `run_launch.py` and stop the run, with nothing of the launch written.",
        "holds the launch and fails nothing in the sweep), the run stops all the same.",
        "as the branch step's last bullet says, stop the run before any story start.",
        "stop the run as where it exits 1, the refusal or the check's message in the place of a blocker, with no escalation written;",
    ),
    "that rule itself": (
        "and then make the run-end call, `run_launch.py --end`, attended and headless, as \"End the run before the STOP\" in",
    ),
    "a held launch, which the hooks route leaves to the resume rule's stop": (
        "(where the check holds that launch, the resume rule stops the run and this paragraph re-merges nothing)",
    ),
}


def _sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.:;?])\s+|\n+", text)


def _is_reviewed(sentence: str) -> bool:
    words = [_flat(held) for group in _REVIEWED.values() for held in group]
    return any(held in _flat(sentence) or _flat(sentence) in held for held in words)


def _unled(text: str) -> list[str]:
    """Each sentence of a stage text that writes the headless envelope, or that stops the run in a paragraph that
    neither makes the run-end call nor goes through a place that does, the reviewed ones apart."""
    found = []
    for line in text.splitlines():
        led = any(words in line for words in _THROUGH)
        for sentence in filter(None, _sentences(line)):
            stops = not led and _STOPS.search(_HOOK.sub("", sentence))
            if (stops or _EMITS.search(sentence)) and not _is_reviewed(sentence):
                found.append(sentence)
    return found


def _unled_elsewhere(texts: dict[str, str]) -> list[str]:
    """Each sentence of every file but the Preflight stage's that stops the run or writes the envelope and is no
    escalation, the reviewed ones apart."""
    found = []
    for sentence in (sentence for name, text in texts.items() if name != _PREFLIGHT for sentence in _sentences(text)):
        ends = _ENDS.search(_HOOK.sub("", sentence)) or _EMITS.search(sentence)
        if ends and not any(words in sentence for words in _ESCALATES) and not _is_reviewed(sentence):
            found.append(sentence)
    return found


# A stop or an emit put into one of the files, in the words of none there is.
_SEEDS = {
    "seeded-a-stop-after-the-launch": (_PREFLIGHT, "\n## 3. ", "\nWhere the sample check fails, log it and halt.\n"),
    "seeded-an-attended-stop-in-step-5": (_PREFLIGHT, "\n### Launch briefing", "\nAttended, tell the operator and end the run.\n"),
    "seeded-an-aborted-run": (_PREFLIGHT, "\n## 4. ", "\nOn a sample finding the operator aborts.\n"),
    "seeded-an-emit-in-another-stage": ("execute.md", "\n### Escalation sidecar", "\nThen emit the blocked JSON and leave.\n"),
    "seeded-an-emit-by-its-command-line": ("gate.md", "\n## ", "\nRun `headless_envelope.py blocked` here.\n"),
    "seeded-a-stop-in-the-first-stage": (_INGEST, "\n## ", "\nWhere the sample file does not read, tell the operator and end the session.\n"),
    "seeded-an-emit-in-the-first-stage": (_INGEST, "\n## ", "\nThen emit that blocked JSON with a sample reason.\n"),
    "seeded-a-stop-in-a-middle-stage": ("execute.md", "\n### Escalation sidecar", "\nWhere the sample sweep cannot start, log it and halt.\n"),
    "seeded-an-operator-who-aborts-a-story": ("define-done.md", "\n## ", "\nOn a sample finding the operator aborts.\n"),
    "seeded-a-stop-in-finalize": (_FINALIZE, "\n### End the run", "\n**Stop** where the sample ledger does not read.\n"),
    "seeded-an-emit-in-finalize": (_FINALIZE, "\n### End the run", "\nThen emit the JSON and go on.\n"),
    "seeded-a-stop-in-the-skill-file": (_SKILL, "\n## ", "\nWhere the sample stage is missing, abort the run.\n"),
    "seeded-an-emit-in-the-skill-file": (_SKILL, "\n## ", "\nThen emit a blocked envelope of your own.\n"),
}


@pytest.mark.parametrize("case", ["the-stage-text", *_SEEDS])
def test_no_other_stop_or_emit(case):
    texts = _texts()
    if case != "the-stage-text":
        file, before, added = _SEEDS[case]
        at = texts[file].index(before)
        texts[file] = texts[file][:at] + added + texts[file][at:]
    found = [*_unled(texts[_PREFLIGHT]), *_unled_elsewhere(texts)]
    if case == "the-stage-text":
        assert found == []
        text = _flat(" ".join(texts.values()))
        assert [words for group in _REVIEWED.values() for words in group if _flat(words) not in text] == [], "a reviewed sentence is gone"
    else:
        assert len(found) == 1 and found[0] in added, found


# ---------------------------------------------------------------------------
# What the call says, and what it stops
# ---------------------------------------------------------------------------


def test_a_restart_keeps_the_run():
    line = _paragraph(_texts()[_PREFLIGHT], "ask them to quit Claude Code, resume this conversation")
    kept = "The run goes on across that restart, so make no run-end call before it: a resumed session keeps its session id"
    assert kept in line
    # The stop that follows a declined restart comes after it, and makes the call.
    assert line.index(kept) < line.index("If the operator declines, or the resumed session still does not refuse the call, stop")
    rule = _paragraph(_texts()[_PREFLIGHT], _STEP_4)
    assert "Two places in step 5 leave the run open: a guard that cannot start" in rule and "after which the run goes on" in rule


def test_the_way_out_reaches_the_operator():
    texts = _texts()
    section = _flat(_section(texts[_FINALIZE], _SECTION))
    assert "**Pass its `way_out` line on, as printed.**" in section and "a new Claude Code session" in section
    assert "Attended, show it to the operator now. Headless, add it as the last line of `run-report.md`, and never to the JSON" in section
    assert "attended, show the operator its `way_out` line as printed" in _paragraph(texts[_PREFLIGHT], _STEP_4)


def test_the_call_is_made_inside_the_checkout():
    texts = _texts()
    where = "from inside the project's checkout: from any other folder it ends nothing, and can still exit 0"
    section = _section(texts[_FINALIZE], _SECTION)
    assert f"Make either call {where}" in _paragraph(section, "Either call closes the run this session belongs to")
    assert f"Make it {where}" in _paragraph(texts[_PREFLIGHT], _STEP_4)


def test_a_failed_end_stops_nothing():
    texts = _texts()
    section = _flat(_section(texts[_FINALIZE], _SECTION))
    assert "**This never gates.** When the call is refused or exits non-zero, log what it printed and make it once more" in section
    assert "a later launch closes the run once this session's process is gone" in section
    rule = _paragraph(texts[_PREFLIGHT], _STEP_4)
    assert "when that fails too, stop all the same, the headless emit included: a later launch closes the run" in rule
    assert "whatever it prints or exits with, emit the JSON all the same" in _paragraph(texts[_INGEST], _STAGE_1)


# ---------------------------------------------------------------------------
# The close of the Epic
# ---------------------------------------------------------------------------

_CLOSE_CALL = f"{_CALL} --epic-close"
_PASSED = "**Where the Epic's roll-up has passed, make it with `--epic-close`**, attended and headless alike, in place of the call above:"
_PASSES = 'The roll-up has passed when the Epic-level gate (`references/gate.md`, "Route on the verdict") returned `advance` or `defer`.'
_WITHOUT = "Make the call without `--epic-close` on every other route:"
# Every route the list under that sentence holds, and no other.
_OTHER_ROUTES = {
    "stories-that-remain": "- stories of the Epic are not `done` yet, as where `--max-stories` ended the invocation;",
    "a-roll-up-that-did-not-pass": "- the Epic-level gate did not run, or returned `reloop` or `escalate`;",
    "a-blocked-run": "- the run ends `blocked`, also where the Epic-level gate had passed and a hook then rejected the last story's evidence commit.",
}
_REFUSED = "**A refused Epic close is no failure of the Epic.**"


def _closes_where_it_passed(texts: dict[str, str]) -> bool:
    """The call with the option stands once, as a line of its own in a block right below the sentence that says where it
    is made, and the sentence below it says when a roll-up has passed."""
    section = _section(texts[_FINALIZE], _SECTION)
    block = f"{_PASSED}\n\n```\n{_CLOSE_CALL}\n```\n\n{_PASSES} {_WITHOUT}\n"
    return _finalize_calls(texts) and section.count(block) == 1 and section.count(_CLOSE_CALL) == 1


def _routes_without(texts: dict[str, str]) -> list[str]:
    """The items of the list of the routes whose call has no option."""
    after = _section(texts[_FINALIZE], _SECTION).partition(f"{_WITHOUT}\n\n")[2]
    return after.partition("\n\n")[0].splitlines()


def _ends_alone_on(route: str):
    """The check that the call is made without the option on `route`, one of the routes the list holds and no other."""

    def holds(texts: dict[str, str]) -> bool:
        routes = _routes_without(texts)
        return _closes_where_it_passed(texts) and _OTHER_ROUTES[route] in routes and set(routes) <= set(_OTHER_ROUTES.values())

    return holds


def _refusal_reported(*words: str):
    def holds(texts: dict[str, str]) -> bool:
        line = _paragraph(texts[_FINALIZE], _REFUSED)
        return line in _section(texts[_FINALIZE], _SECTION) and bool(line) and all(word in line for word in words)

    return holds


def _made_nowhere_else(texts: dict[str, str]) -> bool:
    """No other stage file, and no other section of Finalize, names the option."""
    section = _section(texts[_FINALIZE], _SECTION)
    others = [text for name, text in texts.items() if name != _FINALIZE]
    return bool(section) and "--epic-close" in section and not any("--epic-close" in text for text in [*others, texts[_FINALIZE].replace(section, "")])


# Each route and each thing a refusal asks for, its check, and what its seeded case changes: the file, the words, and what
# stands there then.
_CLOSE_SITES = {
    "attended-where-the-roll-up-passed": (_closes_where_it_passed, (_FINALIZE, "attended and headless alike, in place", "headless alone, in place")),
    "headless-where-the-roll-up-passed": (_closes_where_it_passed, (_FINALIZE, "attended and headless alike, in place", "attended alone, in place")),
    "where-the-roll-up-says-defer": (_closes_where_it_passed, (_FINALIZE, "returned `advance` or `defer`. Make", "returned `advance`. Make")),
    "stories-that-remain": (_ends_alone_on("stories-that-remain"), (_FINALIZE, _OTHER_ROUTES["stories-that-remain"] + "\n", "")),
    "a-roll-up-that-did-not-pass": (_ends_alone_on("a-roll-up-that-did-not-pass"), (_FINALIZE, "did not run, or returned `reloop`", "returned `reloop`")),
    "a-blocked-run": (_ends_alone_on("a-blocked-run"), (_FINALIZE, _OTHER_ROUTES["a-blocked-run"] + "\n", "")),
    "a-rejected-evidence-commit": (
        _ends_alone_on("a-blocked-run"),
        (_FINALIZE, "also where the Epic-level gate had passed and a hook", "unless the Epic-level gate had passed and a hook"),
    ),
    "a-route-the-list-does-not-hold": (
        _ends_alone_on("a-blocked-run"),
        (_FINALIZE, _OTHER_ROUTES["a-blocked-run"], _OTHER_ROUTES["a-blocked-run"] + "\n- the Epic-level gate returned `defer`."),
    ),
    "a-refusal-reported-with-its-ways-out": (
        _refusal_reported("Copy each `refused` reason, with the ways out it prints, into `run-report.md`", "attended, show it to the operator now"),
        (_FINALIZE, "reason, with the ways out it prints, into", "reason into"),
    ),
    "a-refusal-that-fails-no-epic": (
        _refusal_reported("The run stays `complete`", "every verdict stays what it was"),
        (_FINALIZE, "The run stays `complete`", "The run ends `blocked`"),
    ),
    "a-refusal-after-which-the-run-has-ended": (
        _refusal_reported("exits 1", "the run has ended all the same, so do not make it again for that"),
        (_FINALIZE, "so do not make it again for that", "so make it again"),
    ),
    "a-refusal-that-ended-no-run": (
        _refusal_reported("Only where the `epic` of `epic_close` is null has the call ended no run", "one it could not find stays open"),
        (_FINALIZE, "Only where the `epic` of `epic_close` is null has the call ended no run", "The call has then ended the run"),
    ),
    "no-other-stage-closes-the-epic": (_made_nowhere_else, (_PREFLIGHT, "with `--end` as its only argument", "with `--end --epic-close`")),
}


@pytest.mark.parametrize("site", [name for site in _CLOSE_SITES for name in (site, f"seeded-{site}")])
def test_epic_close_called_after_a_passed_rollup(site):
    holds, (file, old, new) = _CLOSE_SITES[site.removeprefix("seeded-")]
    texts = _texts()
    if not site.startswith("seeded-"):
        assert holds(texts)
        return
    # The seeded case changes a text the check holds for, which it has to be first.
    assert holds(texts) and texts[file].count(old) == 1, old
    texts[file] = texts[file].replace(old, new)
    assert not holds(texts), "the check holds with the words changed"


def test_the_script_closes_the_epic_on_the_verdicts_the_text_names():
    source = (_REFERENCES.parent / "scripts" / "run_launch.py").read_text(encoding="utf-8")
    [held] = re.findall(r"^_ROLLUP_PASSES = \((.*)\)$", source, re.M)
    assert re.findall(r'"(\w+)"', held) == re.findall(r"`(\w+)`", _PASSES.partition("returned")[2])
