"""Prose contract for the permission mode at preflight's hard gate, and for the resume that keeps the mode a launch runs in.

Step 4's session clause asks for **ultracode** effort and Auto Mode. Where it
fails on the permission mode alone:

- `test_attended_launch_puts_the_mode_to_the_operator`: an attended launch puts
  the mode to the operator, with what it means, logs the answer in
  `.decision-log.md`, goes on for this launch only on a yes and takes step 4's
  stop on a no; the effort half is not put to them.
- `test_headless_launch_stops_naming_the_mode`: a launch nobody watches asks
  nothing and stops through the blocked exit, a blocker that names the mode
  after the reds; the skill's launch bullet, the how-it-works page and the
  getting-started page say the same.
- `test_step5_resumes_in_the_accepted_mode`: step 5's resume after hooks that
  did not load keeps the mode the launch runs in, its re-check takes an
  accepted mode as met and asks nothing about it again, and the
  troubleshooting page says so.

Each function runs one check over a table: one parameter per item the check
reads, each of which must hold on the shipped text, and the cases whose id
starts with `seeded`, each a copy of a shipped file with one violation written
into it in a temporary folder, on which the same check must report the item it
breaks. Every value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_SKILL_ROOT = Path(__file__).resolve().parents[2]
_REPO = _SKILL_ROOT.parents[1]
_FILES = {
    "preflight": _SKILL_ROOT / "references" / "preflight.md",
    "skill": _SKILL_ROOT / "SKILL.md",
    "how-it-works": _REPO / "docs" / "how-it-works.md",
    "getting-started": _REPO / "docs" / "getting-started.md",
    "troubleshooting": _REPO / "docs" / "troubleshooting.md",
}
_MODE_LEAD = "**A permission mode other than Auto Mode.**"


def _flat(text: str) -> str:
    return " ".join(text.split())


def _texts() -> dict[str, str]:
    return {name: path.read_text(encoding="utf-8") for name, path in _FILES.items()}


def _step(text: str, number: str) -> str:
    """Step `number` of preflight.md, its heading to the next one."""
    start = text.find(f"\n## {number}. ")
    if start < 0:
        return ""
    end = text.find("\n## ", start + 1)
    return text[start : end if end >= 0 else len(text)]


def _mode_paragraph(preflight: str) -> str:
    """The paragraph of step 4 that stands after its four clauses and before its stop, and opens with the mode's lead."""
    step4 = _step(preflight, "4")
    start, stop = step4.find("Launch only when ALL hold"), re.search(r"^If any fails:", step4, re.M)
    if start < 0 or stop is None or stop.start() < start:
        return ""
    blocks = step4[start:stop.start()].split("\n\n")
    return next((block for block in blocks if block.startswith(_MODE_LEAD)), "")


def _attended_resume(preflight: str) -> str:
    """Step 5's attended route for hooks the session does not run."""
    found = re.search(r"^\s*- \*\*Attended:\*\* tell the operator the hooks are in the file.*$", _step(preflight, "5"), re.M)
    return found.group(0) if found else ""


def _seeded_copy(tmp_path: Path, name: str, old: str, new: str) -> dict[str, str]:
    """The shipped texts, the file `name` replaced by a copy written in `tmp_path` with its one `old` made `new`."""
    texts = _texts()
    assert texts[name].count(old) == 1, f"the seeded violation's anchor must stand once in {name}"
    copy = tmp_path / _FILES[name].name
    copy.write_text(texts[name].replace(old, new), encoding="utf-8")
    texts[name] = copy.read_text(encoding="utf-8")
    assert texts[name] != _texts()[name]
    return texts


# ---------------------------------------------------------------------------
# An attended launch puts the mode to the operator
# ---------------------------------------------------------------------------

_SCOPE = (
    "When the session clause fails on the permission mode alone, with **ultracode** effort on and the session in "
    "another permission mode, an attended launch puts that mode to the operator by its name, with what it means, and "
    "goes on only on their answer:"
)
_EFFORT_KEPT = "Put the mode alone to them: an effort that is off fails the clause, as before, and is not put to them."
# A sentence that puts the effort half to the operator, in either order of its words.
_PUTS = r"\b(?:put(?:s|ting)?|ask(?:s|ing)?|offer(?:s|ing)?|rais(?:e|es|ing))\b"
_OPERATOR = r"\b(?:the operator|them)\b"
_PUTS_EFFORT = re.compile(
    rf"{_PUTS}[^.:;]*\beffort\b[^.:;]*{_OPERATOR}|{_PUTS} {_OPERATOR}[^.:;]*\beffort\b|\beffort\b[^.:;]*\b(?:is|are) (?:put|offered) to\b",
    re.IGNORECASE,
)
_LOGGED = "Log the operator's answer in `.decision-log.md`, beside the mode it answers."
_ATTENDED_ITEMS = {
    "bypass-permissions": "under `bypassPermissions` no safety classifier reviews the run's calls;",
    "accept-edits": "under `acceptEdits` a command outside the allow rules is refused;",
    "the-answer-logged": _LOGGED,
    "a-yes-for-this-launch-only": (
        "An answer to go on meets the clause for this launch only: no record keeps it and no script reads it, so the "
        "next launch asks again."
    ),
    "a-no-takes-the-stop": "An answer not to go on fails the clause, and the launch takes the stop below.",
}


def _attended_question(texts: dict[str, str]) -> dict[str, bool]:
    """Each item of the attended launch's question, and whether step 4 holds it, inside the question's scope."""
    paragraph = _flat(_mode_paragraph(texts["preflight"]))
    scoped = _SCOPE in paragraph and _EFFORT_KEPT in paragraph and not _PUTS_EFFORT.search(paragraph)
    return {item: scoped and words in paragraph for item, words in _ATTENDED_ITEMS.items()}


# Each seeded copy of preflight.md: the anchor, what stands in its place, and the items the check must report.
_ATTENDED_SEEDS = {
    "seeded-a-stop-with-no-question": ("paragraph", "", set(_ATTENDED_ITEMS)),
    "seeded-no-answer-logged": (_LOGGED + " ", "", {"the-answer-logged"}),
    "seeded-the-effort-put-to-the-operator-too": (_EFFORT_KEPT, "Put the effort to them the same way.", set(_ATTENDED_ITEMS)),
    "seeded-the-effort-put-to-them-beside-the-sentence": (
        _EFFORT_KEPT, f"{_EFFORT_KEPT} Put an effort that is off to them too.", set(_ATTENDED_ITEMS)
    ),
    "seeded-the-operator-asked-about-the-effort": (
        _EFFORT_KEPT, f"{_EFFORT_KEPT} Ask them whether the effort may stay off.", set(_ATTENDED_ITEMS)
    ),
}


@pytest.mark.parametrize("case", [*_ATTENDED_ITEMS, *_ATTENDED_SEEDS])
def test_attended_launch_puts_the_mode_to_the_operator(case, tmp_path):
    if case in _ATTENDED_ITEMS:
        assert _attended_question(_texts())[case]
        return
    old, new, reported = _ATTENDED_SEEDS[case]
    if old == "paragraph":
        # Step 4 as it read before the question: the clause fails, and the launch stops.
        old = _mode_paragraph(_texts()["preflight"]) + "\n\n"
    found = _attended_question(_seeded_copy(tmp_path, "preflight", old, new))
    assert {item for item, held in found.items() if not held} == reported


# ---------------------------------------------------------------------------
# A launch nobody watches stops, naming the mode
# ---------------------------------------------------------------------------

_ASKS_NOTHING = (
    "A launch nobody watches, a headless first invocation of an Epic, asks nothing: in another permission mode the "
    "clause fails and the launch stops through step 4's blocked exit"
)
_JOINS_THE_LIST = (
    "a blocker that names the mode joining the ordered blocker list after the reds, so that a stop on the mode alone "
    "has a `reason` that names it"
)
_ADAPTER_LIST = re.compile(
    r"Hand the adapter the ordered blocker list: the reds `red_ids\.py` returned first \([^)]*\), then, in a session "
    r"whose permission mode is not Auto Mode, the blocker that names that mode, then the mechanical blockers"
)
_HEADLESS_ASKS = re.compile(
    rf"(?:nobody watches|headless)[^.]*{_PUTS}[^.]*(?:\bmode\b[^.]*{_OPERATOR}|{_OPERATOR}[^.]*\bmode\b)", re.IGNORECASE
)
_SKILL_SWAP = "and step 4's session clause holds.**"
_SKILL_OLD = "and ultracode + Auto Mode are on.**"
_LAUNCH_SENTENCE = (
    "and ultracode session effort is on, in Auto Mode or, at an attended launch, in another permission mode that "
    "preflight puts to the operator, with what it means, and that they accept for that launch; a launch nobody watches "
    "in another mode stops instead."
)
_EDGE = re.compile(r'^\s*S2 -->\|"([^"]*)"\| S3\s*$', re.M)
_STARTED_UNWATCHED = "under Auto Mode, which a launch nobody watches requires,"


def _launch_bullet(skill: str) -> str:
    found = re.search(r"^- \*\*Launch the unattended run only when .*$", skill, re.M)
    return found.group(0) if found else ""


def _edges_into_stage3(page: str) -> list[str]:
    return _EDGE.findall(page)


def _unwatched_launch(texts: dict[str, str]) -> dict[str, bool]:
    """Each item of a launch nobody watches, and whether the text it stands in holds it."""
    paragraph = _flat(_mode_paragraph(texts["preflight"]))
    step4 = _flat(_step(texts["preflight"], "4"))
    bullet = _launch_bullet(texts["skill"])
    page = _flat(texts["how-it-works"])
    launches = page[page.find("The run launches **only** when all hold") :]
    sentence = launches[: launches.find(" Then the skill arms the environment")]
    edges = _edges_into_stage3(texts["how-it-works"])
    started = _flat(texts["getting-started"])
    return {
        "a-headless-launch-asks-nothing": _ASKS_NOTHING in paragraph and not _HEADLESS_ASKS.search(paragraph),
        "the-mode-blocker-after-the-reds": _JOINS_THE_LIST in paragraph and bool(_ADAPTER_LIST.search(step4)),
        "the-skill-launch-bullet": _SKILL_SWAP in bullet and "Auto Mode" not in bullet,
        "the-sentence-on-when-the-run-launches": bool(sentence) and _LAUNCH_SENTENCE in sentence,
        "the-edge-into-stage-3": bool(edges)
        and all("Auto Mode or a mode the operator accepted" in edge and "plus Auto Mode on" not in edge for edge in edges),
        "getting-started": _STARTED_UNWATCHED in started and "which the run requires" not in started,
    }


_UNWATCHED_SEEDS = {
    "seeded-a-headless-launch-that-puts-the-mode": (
        "preflight",
        "A launch nobody watches, a headless first invocation of an Epic, asks nothing:",
        "A launch nobody watches, a headless first invocation of an Epic, puts the mode to the operator as well:",
        {"a-headless-launch-asks-nothing"},
    ),
    "seeded-a-headless-launch-that-asks-about-the-mode": (
        "preflight",
        "so that a stop on the mode alone has a `reason` that names it.",
        "so that a stop on the mode alone has a `reason` that names it. A Headless launch first asks the operator to accept the mode.",
        {"a-headless-launch-asks-nothing"},
    ),
    "seeded-a-blocker-list-that-names-no-mode": (
        "preflight",
        ", then, in a session whose permission mode is not Auto Mode, the blocker that names that mode, then the "
        "mechanical blockers",
        ", then the mechanical blockers",
        {"the-mode-blocker-after-the-reds"},
    ),
    "seeded-a-launch-bullet-that-requires-auto-mode": ("skill", _SKILL_SWAP, _SKILL_OLD, {"the-skill-launch-bullet"}),
}


@pytest.mark.parametrize(
    "case",
    [
        "a-headless-launch-asks-nothing",
        "the-mode-blocker-after-the-reds",
        "the-skill-launch-bullet",
        "the-sentence-on-when-the-run-launches",
        "the-edge-into-stage-3",
        "getting-started",
        *_UNWATCHED_SEEDS,
    ],
)
def test_headless_launch_stops_naming_the_mode(case, tmp_path):
    if case not in _UNWATCHED_SEEDS:
        assert _unwatched_launch(_texts())[case]
        return
    name, old, new, reported = _UNWATCHED_SEEDS[case]
    found = _unwatched_launch(_seeded_copy(tmp_path, name, old, new))
    assert {item for item, held in found.items() if not held} == reported


# ---------------------------------------------------------------------------
# Step 5's resume keeps the mode the launch runs in
# ---------------------------------------------------------------------------

_RESUME = (
    "resume this conversation with **ultracode** effort and the permission mode this launch runs in, Auto Mode or the "
    "mode they accepted at step 4, as at launch, since a resumed session takes the effort and the mode its launch sets"
)
_COMMANDS = (
    "`claude --continue --effort ultracode --permission-mode <mode>` in the project, `<mode>` being `auto` for Auto "
    "Mode and otherwise the value of the mode they accepted (`bypassPermissions`, say), resumes the most recent "
    "conversation; when another one in the project is more recent, `claude --resume` with the same two flags lets "
    "them pick this one"
)
_RECHECK = (
    "Then re-check step 4's session clause, **ultracode** effort on and the session in the permission mode this launch "
    "runs in, taking the mode the operator accepted at step 4 as met, as this launch's answer in `.decision-log.md` "
    "records, and neither asking for Auto Mode nor putting that mode to the operator again."
)
_NOT_AGAIN = "neither asking for Auto Mode nor putting that mode to the operator again"
_PUTS_AGAIN = re.compile(rf"{_PUTS}[^.;]*\bmode\b[^.;]*\b(?:again|once more|a second time)\b", re.IGNORECASE)
_OFF_ASKED = "When it fails, tell the operator which of the two is off, ask them to turn it on and say continue"
_TS_RESUME = (
    "resume the conversation with ultracode effort and the permission mode the run was launched in, Auto Mode or the "
    "mode you accepted at launch, since a resumed session takes the effort and the mode its launch sets"
)
_TS_COMMANDS = (
    "`claude --continue --effort ultracode --permission-mode <mode>` in the project, with `auto` for Auto Mode or the "
    "value of the mode you accepted (`bypassPermissions`, say), resumes the most recent conversation, `claude --resume` "
    "with the same two flags lets you pick this one"
)
_TS_NOT_AGAIN = "it does not ask about the mode you accepted at launch again."


def _troubleshooting_resume(page: str) -> str:
    found = re.search(r"^- \*\*Hooks written while the session ran, and not loaded\.\*\*.*$", page, re.M)
    return _flat(found.group(0)) if found else ""


def _kept_mode(texts: dict[str, str]) -> dict[str, bool]:
    """Each item of the resume that keeps the launch's mode, and whether the text it stands in holds it."""
    attended = _flat(_attended_resume(texts["preflight"]))
    bullet = _troubleshooting_resume(texts["troubleshooting"])
    return {
        "a-yes-resumes-in-the-accepted-mode": _RESUME in attended and _COMMANDS in attended
        and "--permission-mode auto`" not in attended,
        "the-recheck-takes-the-mode-as-met": _RECHECK in attended
        and "(**ultracode** effort and **Auto Mode** on)" not in attended
        and not _PUTS_AGAIN.search(attended.replace(_NOT_AGAIN, "")),
        "an-effort-that-is-off-is-still-asked": _OFF_ASKED in attended,
        "an-auto-mode-launch-resumes-with-auto": "`<mode>` being `auto` for Auto Mode" in attended and _COMMANDS in attended,
        "the-troubleshooting-bullet": _TS_RESUME in bullet and _TS_COMMANDS in bullet and _TS_NOT_AGAIN in bullet
        and "--permission-mode auto`" not in bullet,
    }


_KEPT_SEEDS = {
    "seeded-only-permission-mode-auto-after-a-yes": (
        "`claude --continue --effort ultracode --permission-mode <mode>` in the project, `<mode>` being `auto` for Auto "
        "Mode and otherwise the value of the mode they accepted (`bypassPermissions`, say), resumes",
        "`claude --continue --effort ultracode --permission-mode auto` in the project resumes",
        {"a-yes-resumes-in-the-accepted-mode", "an-auto-mode-launch-resumes-with-auto"},
    ),
    "seeded-a-recheck-that-asks-for-auto-mode": (
        _RECHECK,
        "Then re-check step 4's session clause (**ultracode** effort and **Auto Mode** on).",
        {"the-recheck-takes-the-mode-as-met"},
    ),
    "seeded-a-recheck-that-puts-the-mode-again": (
        "and " + _NOT_AGAIN,
        "putting that mode to the operator again, as step 4 does",
        {"the-recheck-takes-the-mode-as-met"},
    ),
    "seeded-a-recheck-that-asks-about-the-mode-once-more": (
        _OFF_ASKED,
        f"Ask them about the accepted mode once more. {_OFF_ASKED}",
        {"the-recheck-takes-the-mode-as-met"},
    ),
    "seeded-an-effort-that-is-off-and-not-asked": (
        _OFF_ASKED,
        "When it fails, go on with the effort and the mode the session has",
        {"an-effort-that-is-off-is-still-asked"},
    ),
}


@pytest.mark.parametrize(
    "case",
    [
        "a-yes-resumes-in-the-accepted-mode",
        "the-recheck-takes-the-mode-as-met",
        "an-effort-that-is-off-is-still-asked",
        "an-auto-mode-launch-resumes-with-auto",
        "the-troubleshooting-bullet",
        *_KEPT_SEEDS,
    ],
)
def test_step5_resumes_in_the_accepted_mode(case, tmp_path):
    if case not in _KEPT_SEEDS:
        assert _kept_mode(_texts())[case]
        return
    old, new, reported = _KEPT_SEEDS[case]
    found = _kept_mode(_seeded_copy(tmp_path, "preflight", old, new))
    assert {item for item, held in found.items() if not held} == reported
