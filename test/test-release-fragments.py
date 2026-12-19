"""What single change fragments of a release must tell the people who upgrade.

tools/changes.js checks that a fragment is well formed. It cannot know that a
migration paragraph leaves out the one fact its reader needs, so a fragment
whose words are a promise has its words checked here, beside the validator's
own verdict on the same text.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
CHANGES = REPO_ROOT / "changes"


def validator_errors(name: str, text: str) -> list[str]:
    """What tools/changes.js finds wrong with this text under this file name."""
    if shutil.which("node") is None or not (REPO_ROOT / "node_modules" / "yaml").is_dir():
        pytest.skip("tools/changes.js runs under node with the yaml devDependency (npm ci)")
    script = (
        "const { parseFragment } = require('./tools/changes.js');"
        "const [file, text] = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));"
        "process.stdout.write(JSON.stringify(parseFragment(file, text).errors));"
    )
    done = subprocess.run(
        ["node", "-e", script],
        cwd=REPO_ROOT,
        input=json.dumps([f"changes/{name}", text]),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(done.stdout)


# --- turns are recorded, not enforced -----------------------------------------

TURNS = "max-turns-record-only.yaml"
# The first sentence names every kind of fix attempt and the two bounds that
# come later, the second the two limits that stay from 8.x, and the third the
# one repair the first leaves out.
NO_LIMIT = (
    "Apart from two limits 8.x already had, fix attempts inside a story before its gate gives a verdict have no limit in 9.0.0: the sweep before the commit, "
    "a commit a git hook rejects and its retry, the claim check run again until it is clean, the re-verification after "
    "the commit, and the story skill's own fix of a red check open no fix round and stop nothing; 9.3.0 brings the "
    "bounds that measure work: in drive mode a spawn with no liveness signal for 45 minutes ends as a stall, and a "
    "story that reaches 16 cumulative session-hours is parked as story-overrun."
)
TWO_LIMITS = (
    "The two limits that stay: a commit message a `commit-msg` hook rejects is reworded at most twice, and then the "
    "story escalates; a backfill of tests at the gate gets at most two fixes, and then the cycle ends at a re-loop."
)
ONE_REPAIR = (
    "The one repair a test review under 80 gets before the commit, with one more review when the repair changed a "
    "file, opens no fix round either and is not counted; it happens at most once each time the story passes its review "
    "step, its tests over what it changed run until they pass as the sweep does, and when the score stays under 80 the "
    "gate's send-back is the failed round."
)
# The record-only meaning, one claim each.
RECORD_ONLY = {
    "the key is named": r"`max_turns_per_story`",
    "turns are recorded beside it": r"records each story's turns beside `max_turns_per_story`",
    "nothing stops at it": r"no story stops, escalates or is split at that number",
    "the key still resolves": r"keep the key or drop it",
    "what to do with an open escalation": r"`budget-overrun`[^.]*`/ucg-resolve`",
}
# A clause that has turns, or the number set for them, act on a story, and the
# words that deny it or tell of an earlier release. A clause is judged alone, so
# a denial in the next one does not cover it. The Stop hook's name and "the end"
# of something are no act.
OF_TURNS = re.compile(r"\bturns?\b|\bturn count\b|\bceiling\b|`max_turns_per_story`|\b(?:that|the) number\b", re.I)
ACTS = re.compile(r"\b(?:bound|limit|cap|stop(?! hook)|halt|(?<!the )end|split|decompose|escalate|park)(?:s|ed|ped|ting|ping|ing)?\b", re.I)
DENIED = re.compile(r"\b(?:no|not|never|nothing|neither|used to|relied on)\b", re.I)


def still_bound(*texts: str) -> list[str]:
    """Each clause that says turns still bound, stop or split a story."""
    return [
        clause.strip()
        for text in texts
        for clause in re.split(r"(?<=[.;:])\s+", text)
        if OF_TURNS.search(clause) and ACTS.search(clause) and not DENIED.search(clause)
    ]


def turns_fragment_gaps(text: str) -> list[str]:
    """What the fragment fails to say, one line each."""
    data = yaml.safe_load(text)
    summary, migration = (" ".join(str(data.get(key, "")).split()) for key in ("summary", "migration"))
    sentences = re.split(r"(?<=\.)\s+(?=[A-Z`])", migration)
    gaps = [f"the migration does not say it: {claim}" for claim, said in RECORD_ONLY.items() if not re.search(said, migration)]
    if data.get("type") != "breaking":
        gaps.append("the fragment is not breaking")
    if not re.search(r"\bturns?\b[^.]*\brecord", summary, re.I):
        gaps.append("the summary does not say that turns are recorded")
    if NO_LIMIT not in sentences:
        gaps.append("no sentence of its own says that fix attempts before the verdict have no limit")
    if TWO_LIMITS not in sentences:
        gaps.append("no sentence of its own names the two limits that stay from 8.x")
    if ONE_REPAIR not in sentences:
        gaps.append("no sentence of its own says what the one repair of a low test review counts as")
    if re.search(r"\bturns?\b", "".join(s for s in sentences if "9.3.0" in s), re.I):
        gaps.append("the bounds 9.3.0 brings are told in turns")
    return gaps + [f"turns still act on a story: {clause}" for clause in still_bound(summary, migration)]


def test_max_turns_record_only_fragment():
    text = (CHANGES / TURNS).read_text(encoding="utf-8")
    assert turns_fragment_gaps(text) == []
    assert validator_errors(TURNS, text) == []


# Each thing the migration has to name, with the words that lose it.
LOST = {
    "the-sweep": ("the sweep before the commit, ", ""),
    "a-rejected-commit": ("a commit a git hook rejects and its retry, ", ""),
    "the-claim-check": ("the claim check run again until it is clean, ", ""),
    "the-re-verification": ("the re-verification after the commit, and ", "and "),
    "the-story-skills-fix": (", and the story skill's own fix of a red check open", " open"),
    "the-stall-rule": ("in drive mode a spawn with no liveness signal for 45 minutes ends as a stall, and ", ""),
    "the-overrun-park": (", and a story that reaches 16 cumulative session-hours is parked as story-overrun", ""),
    "a-bound-in-turns": ("a story that reaches 16 cumulative session-hours", "a story that reaches 600 turns"),
    "the-repair-opens-no-round": ("opens no fix round either and is not counted", "is one more fix round"),
    "the-repair-happens-once": ("it happens at most once each time the story passes its review step, ", ""),
    "the-send-back-is-the-failed-round": (", and when the score stays under 80 the gate's send-back is the failed round", ""),
    "two-sentences-in-one": ("at a re-loop. The one repair", "at a re-loop; the one repair"),
    "the-two-limits-that-stay": (f" {TWO_LIMITS}", ""),
    "the-rewordings-limit": ("is reworded at most twice, and then the story escalates", "is reworded until it passes"),
    "the-backfills-limit": ("gets at most two fixes, and then the cycle ends at a re-loop", "is fixed until it passes"),
    "fix-attempts-with-no-exception": ("Apart from two limits 8.x already had, fix attempts", "Fix attempts"),
    "the-key": ("`max_turns_per_story`", "the turn setting"),
    "the-record": ("records each story's turns beside", "limits each story's turns to"),
    "the-type": ("type: breaking", "type: changed"),
}


@pytest.mark.parametrize(("old", "new"), [pytest.param(*pair, id=f"seeded-{name}") for name, pair in LOST.items()])
def test_the_turns_fragment_check_rejects_a_lost_fact(old, new):
    data = (CHANGES / TURNS).read_text(encoding="utf-8")
    assert old in data, "the mutant must change the text"
    assert turns_fragment_gaps(data.replace(old, new))


# A sentence that has turns still act on a story, put in beside the rest.
STILL_BOUND = {
    "bound": "Turns still bound a story in drive mode.",
    "stop": "A story whose turns reach `max_turns_per_story` stops there.",
    "split": "A story past the turn ceiling is split before its next start.",
    "escalates-at-the-number": "At that number the story escalates, as before.",
    "beside-a-clause-that-denies": "The count is no escalation: a resume still stops at the ceiling.",
}


@pytest.mark.parametrize("key", ["summary", "migration"])
@pytest.mark.parametrize("sentence", [pytest.param(said, id=f"seeded-{name}") for name, said in STILL_BOUND.items()])
def test_the_turns_fragment_check_reports_turns_that_still_bound(sentence, key):
    data = yaml.safe_load((CHANGES / TURNS).read_text(encoding="utf-8"))
    data[key] = f"{data[key].strip()} {sentence}"
    gaps = turns_fragment_gaps(yaml.safe_dump(data, allow_unicode=True, width=10**6))
    assert gaps == [f"turns still act on a story: {re.split(r'(?<=:) ', sentence)[-1]}"]


# A sentence that names the Stop hook, or the end of something, and has no turn act on a story.
NOT_BOUND = {
    "the-stop-hook": "The Stop hook records each story's turns beside `max_turns_per_story`.",
    "the-end": "The heartbeat shows the turns at the end of each story.",
}


@pytest.mark.parametrize("key", ["summary", "migration"])
@pytest.mark.parametrize("sentence", [pytest.param(said, id=name) for name, said in NOT_BOUND.items()])
def test_the_turns_fragment_check_passes_a_harmless_sentence(sentence, key):
    data = yaml.safe_load((CHANGES / TURNS).read_text(encoding="utf-8"))
    data[key] = f"{data[key].strip()} {sentence}"
    assert turns_fragment_gaps(yaml.safe_dump(data, allow_unicode=True, width=10**6)) == []


@pytest.mark.parametrize(
    ("old", "new", "error"),
    [
        pytest.param("migration: |", "notes: |", "a breaking change needs a migration", id="seeded-no-migration"),
        pytest.param("story-overrun. ", "story-overrun.\n\n  ", "must be one paragraph", id="seeded-two-paragraphs"),
        pytest.param("type: breaking", "type: broken", "type must be one of", id="seeded-an-unknown-type"),
    ],
)
def test_the_validator_rejects_a_malformed_turns_fragment(old, new, error):
    text = (CHANGES / TURNS).read_text(encoding="utf-8")
    assert old in text, "the mutant must change the text"
    assert any(error in found for found in validator_errors(TURNS, text.replace(old, new)))
