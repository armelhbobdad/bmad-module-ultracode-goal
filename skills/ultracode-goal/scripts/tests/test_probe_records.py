#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""The probe records an attended round writes, read as the stories they decide need them.

A probe story records what a real Claude Code session did in a JSON file under
`fixtures/probes/`, and builds its other fixtures beside it, with invented
values only. The record names the Claude Code version the round ran on, the
platform, the setup, the steps, the observations, an outcome a test reads, and
the listing of what the round left under the Claude folder, which is empty.

The allow-rule probe: the first launch writes one `Bash(<entry>:*)` allow rule
per `allowlist_commands` entry into the local settings file, and 9.0.0 starts
every kernel script by the recorded interpreter's absolute path, then
`-I -S -B`. The record says, per permission mode (default, acceptEdits) and per
cell, whether the next kernel-form call in the same session ran without
asking. The bare cell's rule starts with an absolute path that needs no
quoting; the quoted cell's with a single-quoted absolute path that holds a
space, the form `shlex.quote` writes. Its outcome values:

  - matches-without-prompt: the call ran with no dialog in the running
    session, with no restart;
  - prompts: the call asked in the running session, and ran with no dialog in a
    new session of the same mode;
  - no-match: the call asked in the running session and in a new session of
    the same mode.

The forms fixture holds each rule form the record shows matching, with its
mode, cell and call.

The capture rule's check by value, read for a probe record and its fixtures:
every key is one of the record's own keys declared below; a mode, a tool name
and the Claude Code version are on the Claude Code list; each shell word of a
rule's entry or of a call is a path on the invented list, a kernel flag, the
probe script's `--cell` option or an invented cell label; the record's free
text (observed, setup, steps, observations and what each outcome value means)
holds no absolute path, no address, and no id- or time-shaped value that no
pattern of the invented list matches. The suite's invented-data scan of
`test_test_discipline.py` runs over both files as well, so the two read the
lists the same way.

Each case whose id starts with `seeded` reads a copy of the record or the
fixture with one thing wrong, and must be refused with the problem it names.

Stdlib + pytest only.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import re
import shlex
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
_REPO_ROOT = _TESTS.parents[3]
_PROBES = _TESTS / "fixtures" / "probes"
_ALLOW_RECORD = _PROBES / "allowlist-absolute-path-rule.json"
_ALLOW_FORMS = _PROBES / "allowlist-absolute-path-rule-forms.json"

_MODES = ("default", "acceptEdits")
_CELLS = ("bare", "quoted")
_MATCHES = "matches-without-prompt"
_OUTCOMES = (_MATCHES, "prompts", "no-match")
_PLATFORM = "linux"
_KERNEL_FLAGS = ["-I", "-S", "-B"]
_RULE = re.compile(r"^Bash\((?P<entry>.+):\*\)$")
_INTERPRETER = re.compile(r"^python3(?:\.\d+)?$")
_VERSION = re.compile(r"^\d+\.\d+\.\d+$")

_RECORD_KEYS = {
    "observed",
    "claude_code_version",
    "platform",
    "setup",
    "steps",
    "observations",
    "outcome_values",
    "cells",
    "outcome",
    "left_under_claude_folder",
}
_CELL_KEYS = {"mode", "cell", "rule", "call", "control_asked", "asked", "outcome"}
_FIXTURE_KEYS = {"forms"}
_FORM_KEYS = {"mode", "cell", "rule", "call"}
_PROBE_WORDS = {*_KERNEL_FLAGS, "--cell"}
_LABEL = re.compile(r"^sample-(?:default|acceptedits)-(?:bare|quoted)$")
_FREE_TEXT = ("observed", "setup", "steps", "observations")


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _load_discipline():
    """The invented-data scan of `test_test_discipline.py`, loaded once under a name of its own."""
    spec = importlib.util.spec_from_file_location("ucg_probe_records_discipline", _TESTS / "test_test_discipline.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_DISCIPLINE = _load_discipline()


def _entry(rule) -> str | None:
    match = _RULE.match(rule) if isinstance(rule, str) else None
    return match.group("entry") if match else None


def _shape_problems(where: str, name, rule, call) -> list[str]:
    """What keeps a rule and its call from the form the story names for the cell."""
    entry = _entry(rule)
    if entry is None:
        return [f"{where}: the rule is not a Bash(<entry>:*) rule"]
    try:
        words = shlex.split(entry)
    except ValueError:
        return [f"{where}: the rule's entry does not split into shell words"]
    if len(words) != 4 or words[1:] != _KERNEL_FLAGS:
        return [f"{where}: the rule's entry is not an interpreter followed by -I -S -B"]
    first = words[0]
    problems = []
    if not first.startswith("/") or not _INTERPRETER.match(first.rsplit("/", 1)[-1]):
        problems.append(f"{where}: the rule's first word is not an absolute interpreter path")
    if name == "bare":
        if shlex.quote(first) != first or entry != f"{first} -I -S -B":
            problems.append(f"{where}: the bare rule's first word is quoted or needs quoting")
    elif name == "quoted":
        if " " not in first or entry != f"{shlex.quote(first)} -I -S -B":
            problems.append(f"{where}: the quoted rule's first word is not a single-quoted path that holds a space")
    else:
        problems.append(f"{where}: the cell {name!r} is neither bare nor quoted")
    call = call if isinstance(call, str) else ""
    try:
        call_words = shlex.split(call)
    except ValueError:
        call_words = []
    if not call.startswith(entry + " ") or call_words[:4] != words or len(call_words) < 5 or not call_words[4].startswith("/"):
        problems.append(f"{where}: the call is not the kernel-form call its rule names, with a script after the flags")
    return problems


# ---------------------------------------------------------------------------
# The record is complete
# ---------------------------------------------------------------------------


def _record_problems(record: dict) -> list[str]:
    """What the record lacks that the allow-rule story needs from it."""
    problems = []
    version = record.get("claude_code_version")
    if not isinstance(version, str) or not _VERSION.match(version):
        problems.append("the record names no Claude Code version")
    if record.get("platform") != _PLATFORM:
        problems.append(f"the record's platform is not this machine's, {_PLATFORM}")
    for key in ("observed", "setup"):
        if not isinstance(record.get(key), str) or not record[key].strip():
            problems.append(f"the record has no {key}")
    for key in ("steps", "observations"):
        value = record.get(key)
        if not isinstance(value, list) or not value or not all(isinstance(item, str) and item.strip() for item in value):
            problems.append(f"the record has no {key}")
    if sorted(record.get("outcome_values") or {}) != sorted(_OUTCOMES):
        problems.append("the record does not say what each outcome value means")
    cells = record.get("cells")
    if not isinstance(cells, list):
        problems.append("the record has no cells")
        cells = []
    seen = {}
    for cell in cells:
        key = (cell.get("mode"), cell.get("cell"))
        where = f"the cell {key[1]} in {key[0]} mode"
        if key in seen:
            problems.append(f"{where} is recorded twice")
        seen[key] = cell
        for field in ("control_asked", "asked"):
            if not isinstance(cell.get(field), bool):
                problems.append(f"{where} does not say whether Claude Code asked ({field})")
        if cell.get("control_asked") is False:
            problems.append(f"{where}: the control ran without asking, so something else approved the call")
        problems.extend(_shape_problems(where, key[1], cell.get("rule"), cell.get("call")))
    for mode in _MODES:
        for name in _CELLS:
            if (mode, name) not in seen:
                problems.append(f"the record has no cell for {name} in {mode} mode")
    listing = record.get("left_under_claude_folder")
    if not isinstance(listing, list):
        problems.append("the record has no listing of what the round left under the Claude folder")
    elif listing:
        problems.append(f"the round left {len(listing)} item(s) under the Claude folder")
    return problems


def _cell(record: dict, mode: str, name: str) -> dict:
    return next(cell for cell in record["cells"] if (cell["mode"], cell["cell"]) == (mode, name))


def _without(key: str):
    def change(record: dict) -> None:
        del record[key]

    return change


def _drop_cell(record: dict) -> None:
    record["cells"].remove(_cell(record, "acceptEdits", "quoted"))


def _left_behind(record: dict) -> None:
    record["left_under_claude_folder"] = ["projects/sample-project/00000000-0000-4000-8000-000000000001.jsonl"]


def _control_ran(record: dict) -> None:
    _cell(record, "default", "bare")["control_asked"] = False


def _other_platform(record: dict) -> None:
    record["platform"] = "darwin"


_QUOTED_START = "'/opt/sample python/bin/python3'"


def _double_quoted(text: str) -> str:
    return text.replace(_QUOTED_START, '"/opt/sample python/bin/python3"')


def _no_space(text: str) -> str:
    return text.replace(_QUOTED_START, "/opt/sample-python/lib/python3.11/bin/python3.11")


def _requote(change):
    def seeded(record: dict) -> None:
        for mode in _MODES:
            cell = _cell(record, mode, "quoted")
            cell["rule"], cell["call"] = change(cell["rule"]), change(cell["call"])

    return seeded


def _bare_relative(record: dict) -> None:
    for mode in _MODES:
        cell = _cell(record, mode, "bare")
        cell["rule"] = cell["rule"].replace("/opt/sample-python/bin/python3.11", "python3.11")
        cell["call"] = cell["call"].replace("/opt/sample-python/bin/python3.11", "python3.11")


_RECORD_SEEDS = {
    "seeded-version-missing": (_without("claude_code_version"), "names no Claude Code version"),
    "seeded-platform-not-this-machine": (_other_platform, "platform is not this machine's"),
    "seeded-steps-missing": (_without("steps"), "the record has no steps"),
    "seeded-cell-missing": (_drop_cell, "no cell for quoted in acceptEdits mode"),
    "seeded-claude-folder-listing-not-empty": (_left_behind, "left 1 item(s) under the Claude folder"),
    "seeded-control-ran-without-asking": (_control_ran, "the control ran without asking"),
    "seeded-quoted-cell-double-quoted": (_requote(_double_quoted), "not a single-quoted path that holds a space"),
    "seeded-quoted-cell-holds-no-space": (_requote(_no_space), "not a single-quoted path that holds a space"),
    "seeded-bare-cell-first-word-relative": (_bare_relative, "first word is not an absolute interpreter path"),
}


@pytest.mark.parametrize("case", [None, *_RECORD_SEEDS], ids=lambda case: case or "real-record")
def test_allowlist_rule_record_complete(case):
    record = _load(_ALLOW_RECORD)
    if case is None:
        assert _record_problems(record) == []
        return
    change, expect = _RECORD_SEEDS[case]
    seeded = copy.deepcopy(record)
    change(seeded)
    problems = _record_problems(seeded)
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# Each matching rule form is a fixture in the kernel start form, with invented values
# ---------------------------------------------------------------------------


def _form_problems(fixture: dict, record: dict) -> list[str]:
    """What keeps the fixture from holding each matching form, in the form the launch writes for the kernel start."""
    forms = fixture.get("forms")
    if not isinstance(forms, list) or not forms:
        return ["the fixture holds no rule form"]
    problems = []
    for form in forms:
        where = f"the {form.get('cell')} form in {form.get('mode')} mode"
        problems.extend(_shape_problems(where, form.get("cell"), form.get("rule"), form.get("call")))
    fields = ("mode", "cell", "rule", "call")
    held = {tuple(form.get(key) for key in fields) for form in forms}
    matching = {tuple(cell.get(key) for key in fields) for cell in record.get("cells", []) if cell.get("outcome") == _MATCHES}
    problems.extend(f"a form the record shows matching is not in the fixture: {item[1]} in {item[0]} mode" for item in sorted(matching - held))
    problems.extend(f"a form in the fixture is not one the record shows matching: {item[1]} in {item[0]} mode" for item in sorted(held - matching))
    return problems


def _command_problems(where: str, command, lists) -> list[str]:
    """Each shell word of a rule's entry or of a call is on a list, or is one of the probe's own words."""
    if not isinstance(command, str):
        return []
    try:
        words = shlex.split(_entry(command) or command)
    except ValueError:
        return [f"{where}: does not split into shell words"]
    problems = []
    for word in words:
        if word.startswith(("/", "~", "\\")) or re.match(r"^[A-Za-z]:[\\/]", word):
            if word not in lists.listed["path"]:
                problems.append(f"{where}: the path {word!r} is in neither list")
        elif word not in _PROBE_WORDS and not _LABEL.match(word):
            problems.append(f"{where}: the word {word!r} is in neither list")
    return problems


def _free_text_problems(where: str, text, lists) -> list[str]:
    """Free text holds no absolute path, no address, and no id- or time-shaped value that no pattern matches."""
    if not isinstance(text, str):
        return []
    d = _DISCIPLINE
    problems = [f"{where}: holds the absolute path {token!r}" for token in d._PATH.findall(text) if re.search(r"[A-Za-z0-9]", token)]
    problems.extend(f"{where}: holds the address {token!r}" for pattern in (d._URL, d._MAIL) for token in pattern.findall(text))
    shaped = [*d._TIME.findall(text), *d._UUID.findall(text), *d._HEX.findall(text)]
    problems.extend(f"{where}: holds the id- or time-shaped value {token!r}" for token in shaped if not lists.matches(token))
    return problems


def _by_value_problems(record: dict, fixture: dict) -> list[str]:
    """The capture rule's check by value over the fixture and the record, its free text included."""
    d = _DISCIPLINE
    lists = d._Lists(_REPO_ROOT)
    problems = [f"record: the key {key!r} is in no list" for key in record if key not in _RECORD_KEYS]
    problems.extend(f"fixture: the key {key!r} is in no list" for key in fixture if key not in _FIXTURE_KEYS)
    if "Bash" not in lists.claude_code:
        problems.append("the tool name Bash is not on the Claude Code list")
    items = [("record cell", cell, _CELL_KEYS) for cell in record.get("cells", [])]
    items += [("fixture form", form, _FORM_KEYS) for form in fixture.get("forms", [])]
    for where, item, keys in items:
        problems.extend(f"{where}: the key {key!r} is in no list" for key in item if key not in keys)
        if item.get("mode") not in lists.claude_code:
            problems.append(f"{where}: the mode {item.get('mode')!r} is not on the Claude Code list")
        if item.get("cell") not in _CELLS:
            problems.append(f"{where}: the cell {item.get('cell')!r} is in no list")
        for field in ("rule", "call"):
            problems.extend(_command_problems(f"{where} {field}", item.get(field), lists))
    if record.get("claude_code_version") not in lists.claude_code:
        problems.append(f"record: the version {record.get('claude_code_version')!r} is not on the Claude Code list")
    for key in _FREE_TEXT:
        for _, value in d._pairs(record.get(key), key):
            problems.extend(_free_text_problems(f"record {key}", value, lists))
    for value in (record.get("outcome_values") or {}).values():
        problems.extend(_free_text_problems("record outcome_values", value, lists))
    for name, document in (("fixture", fixture), ("record", record)):
        for key, value in d._pairs(document):
            problems.extend(f"{name}: {problem}" for problem in d._value_problems(key, value, lists, capture=False))
    return problems


def _first_form(fixture: dict) -> dict:
    return fixture["forms"][0]


def _real_path_in_fixture(fixture: dict) -> None:
    form = _first_form(fixture)
    form["call"] = form["call"].replace("/opt/sample-skill/", "/home/sample-user/.claude/skills/")


def _first_word_relative(fixture: dict) -> None:
    form = _first_form(fixture)
    form["rule"] = form["rule"].replace("/opt/sample-python/bin/python3.11", "python3.11")
    form["call"] = form["call"].replace("/opt/sample-python/bin/python3.11", "python3.11")


def _flags_out_of_order(fixture: dict) -> None:
    form = _first_form(fixture)
    form["rule"] = form["rule"].replace(" -I -S -B", " -S -I -B")
    form["call"] = form["call"].replace(" -I -S -B", " -S -I -B")


def _quoted_form_double_quoted(fixture: dict) -> None:
    form = next(form for form in fixture["forms"] if form["cell"] == "quoted")
    form["rule"], form["call"] = _double_quoted(form["rule"]), _double_quoted(form["call"])


def _matching_form_dropped(fixture: dict) -> None:
    fixture["forms"].pop()


def _unlisted_word(fixture: dict) -> None:
    _first_form(fixture)["call"] += " --verbose"


def _undeclared_key(fixture: dict) -> None:
    _first_form(fixture)["note"] = "sample"


def _listed_path_in_free_text(record: dict) -> None:
    record["setup"] += " The interpreter was /opt/sample-python/bin/python3.11."


_FORM_SEEDS = {
    "seeded-fixture-holds-a-real-looking-path": ("fixture", _real_path_in_fixture, "'/home/sample-user/.claude/skills/"),
    "seeded-first-word-not-absolute": ("fixture", _first_word_relative, "first word is not an absolute interpreter path"),
    "seeded-kernel-flags-out-of-order": ("fixture", _flags_out_of_order, "not an interpreter followed by -I -S -B"),
    "seeded-quoted-form-double-quoted": ("fixture", _quoted_form_double_quoted, "not a single-quoted path that holds a space"),
    "seeded-fixture-lacks-a-matching-form": ("fixture", _matching_form_dropped, "a form the record shows matching is not in the fixture"),
    "seeded-call-word-in-neither-list": ("fixture", _unlisted_word, "the word '--verbose' is in neither list"),
    "seeded-fixture-key-in-no-list": ("fixture", _undeclared_key, "the key 'note' is in no list"),
    "seeded-record-free-text-holds-a-path": ("record", _listed_path_in_free_text, "record setup: holds the absolute path"),
}


@pytest.mark.parametrize("case", [None, *_FORM_SEEDS], ids=lambda case: case or "real-fixture")
def test_allowlist_rule_matching_fixture(case):
    record = _load(_ALLOW_RECORD)
    fixture = _load(_ALLOW_FORMS)
    if case is None:
        assert _form_problems(fixture, record) == []
        assert _by_value_problems(record, fixture) == []
        return
    target, change, expect = _FORM_SEEDS[case]
    if target == "fixture":
        fixture = copy.deepcopy(fixture)
        change(fixture)
    else:
        record = copy.deepcopy(record)
        change(record)
    problems = _form_problems(fixture, record) + _by_value_problems(record, fixture)
    assert any(expect in problem for problem in problems), (case, problems)


# ---------------------------------------------------------------------------
# The outcome is stated per mode and per cell, equal to what the fixture shows
# ---------------------------------------------------------------------------


def _outcome_problems(record: dict, fixture: dict) -> list[str]:
    outcome = record.get("outcome")
    if not isinstance(outcome, dict):
        return ["the record has no outcome"]
    problems = []
    shown = {(form.get("mode"), form.get("cell"), form.get("rule")) for form in fixture.get("forms", [])}
    cells = {(cell.get("mode"), cell.get("cell")): cell for cell in record.get("cells", [])}
    for mode in _MODES:
        for name in _CELLS:
            where = f"the outcome for {name} in {mode} mode"
            stated = (outcome.get(mode) or {}).get(name)
            if stated not in _OUTCOMES:
                problems.append(f"{where} is not one of {_OUTCOMES}: {stated!r}")
                continue
            cell = cells.get((mode, name))
            if cell is None:
                problems.append(f"the record has no cell for {name} in {mode} mode")
                continue
            if cell.get("outcome") != stated:
                problems.append(f"{where} differs from its cell's")
            if (stated == _MATCHES) == cell.get("asked"):
                problems.append(f"{where} disagrees with whether Claude Code asked")
            if (stated == _MATCHES) != ((mode, name, cell.get("rule")) in shown):
                problems.append(f"{where} disagrees with the fixture")
    return problems


def _prompts_in_record(record: dict) -> None:
    """The quoted cell asked in acceptEdits mode, recorded consistently, while the fixture still shows it matching."""
    record["outcome"]["acceptEdits"]["quoted"] = "prompts"
    cell = _cell(record, "acceptEdits", "quoted")
    cell["outcome"], cell["asked"] = "prompts", True


def _outcome_off_its_cell(record: dict) -> None:
    record["outcome"]["acceptEdits"]["quoted"] = "prompts"


def _outcome_not_a_value(record: dict) -> None:
    record["outcome"]["default"]["bare"] = "matched"


_OUTCOME_SEEDS = {
    "seeded-outcome-disagrees-with-fixture": (_prompts_in_record, "the outcome for quoted in acceptEdits mode disagrees with the fixture"),
    "seeded-outcome-differs-from-its-cell": (_outcome_off_its_cell, "the outcome for quoted in acceptEdits mode differs from its cell's"),
    "seeded-outcome-not-a-value": (_outcome_not_a_value, "the outcome for bare in default mode is not one of"),
}


@pytest.mark.parametrize("case", [None, *_OUTCOME_SEEDS], ids=lambda case: case or "real-record")
def test_allowlist_rule_outcome_stated(case):
    record = _load(_ALLOW_RECORD)
    fixture = _load(_ALLOW_FORMS)
    if case is None:
        assert _outcome_problems(record, fixture) == []
        return
    change, expect = _OUTCOME_SEEDS[case]
    seeded = copy.deepcopy(record)
    change(seeded)
    problems = _outcome_problems(seeded, fixture)
    assert any(expect in problem for problem in problems), (case, problems)
