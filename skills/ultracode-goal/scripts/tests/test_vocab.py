#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for lib/vocab.py, the kernel's one vocabulary, and the guard's copy of it.

The module is the only home of the kinds, classes and reasons the kernel writes,
of the table that gives each guard rule id its class, and of the list of
top-level kernel scripts. The guard imports nothing of UCG's, so it holds the
same tables between two fence lines, and a parity test keeps the copy equal to
the module, value for value and type for type at every depth, over every name
the module binds (dunders, imports and `__future__` features aside), private
and lowercase names among them. A rule id the guard names outside its copy
must be a key of the module's rule-id table.

Every check below runs on the real module and on mutants of it, built at test
time in a temporary folder: each case whose id starts with `seeded` holds one
violation, and the check must report it. The module and the baseline record's
reader are loaded inside each test's body, never at import time.

Stdlib + pytest only.
"""

from __future__ import annotations

import __future__
import importlib.util
import itertools
import json
import re
import types
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_VOCAB_FILE = _SCRIPTS / "lib" / "vocab.py"
_GUARD_FILE = _SCRIPTS / "hooks" / "guard_pretooluse.py"
_RECORD_FILE = _SCRIPTS / "tests" / "fixtures" / "baseline" / "record.json"
_RECORD_SCRIPT = _SCRIPTS / "tests" / "baseline_record.py"

# The two lines that fence the guard's copy of the module.
_FENCE_BEGIN = "# --- vocabulary copy begin"
_FENCE_END = "# --- vocabulary copy end"

# Each matched whole (`fullmatch`): no line break after the value, and only the ASCII digits.
_KEBAB = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_RULE_ID = re.compile(r"G-(?P<cls>[a-z]+(?:-[a-z]+)*)-(?P<nn>[0-9]{2})")
# A rule id anywhere in the guard's text.
_RULE_ID_IN_TEXT = re.compile(r"(?<![\w-])G-[a-z]+(?:-[a-z]+)*-[0-9]{2}(?![\w-])")

_RULE_CLASSES = (
    "ref-move",
    "push",
    "cross-checkout",
    "protected-record",
    "judge-input",
    "settings",
    "attended-step",
    "session",
    "commit-gate",
    "recall",
    "kernel-form",
)
_INTEGRITY_REDS = ("pin-mismatch", "damaged-pin", "hook-silencer", "unexplained-tip-move", "lost-tip-record", "changed-run-record")
# Each keyed default of a per-story gate: the opt-in state it applies under and the gate status it gives there.
_KEYED_DEFAULTS = {"broken-pin": ("broken", "NOT_EVALUATED")}
_PIN_HISTORY = {
    "launch": ("first-launch", "boundary-re-pin"),
    "opt-in": ("broken-state-ruling",),
    "ruling": ("pin-break", "interpreter-gone", "hooks-rearmed"),
}
# Each deny kind and the class it belongs to; None for a refusal a kernel script
# makes itself, which is no guard rule.
_DENY_CLASSES = {
    "settings-file-write": "settings",
    "kernel-start-form": "kernel-form",
    "hook-script-call": "kernel-form",
    "kernel-form-expansion": "kernel-form",
    "unconsumed-handoff-slot": "kernel-form",
    "health-check-file-call": "attended-step",
    "missing-handoff": None,
    "start-self-check": None,
}
_INSTALL_TIME = ("merge_config.py", "merge_customization.py", "merge_help_csv.py")

_COUNTER = itertools.count()


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(f"{name}_{next(_COUNTER)}", path)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


def _edited(text: str, edits) -> str:
    """`text` with each (old, new) edit made once; an edit that does not apply fails the test."""
    for old, new in edits:
        assert text.count(old) == 1, f"the mutant's edit does not apply once: {old!r}"
        text = text.replace(old, new)
    return text


def _vocab(tmp_path: Path, edits=()):
    """The module, or a mutant of it written under `tmp_path`."""
    if not edits:
        return _load(_VOCAB_FILE, "ucg_vocab_under_test")
    mutant = tmp_path / "vocab_mutant.py"
    mutant.write_text(_edited(_VOCAB_FILE.read_text(encoding="utf-8"), edits), encoding="utf-8")
    return _load(mutant, "ucg_vocab_mutant")


def _public(namespace: dict) -> dict:
    """Every name a namespace binds, private and lowercase ones among them; dunders, modules and `__future__` features aside."""
    return {
        name: value
        for name, value in namespace.items()
        if not (name.startswith("__") and name.endswith("__"))
        and not isinstance(value, (types.ModuleType, __future__._Feature))
    }


def _shape(value):
    """A value with the type of every part beside it, at every depth, so 0 and False differ inside a table."""
    if isinstance(value, dict):
        return ("dict", tuple(sorted(((_shape(key), _shape(inner)) for key, inner in value.items()), key=repr)))
    if isinstance(value, (list, tuple)):
        return (type(value).__name__, tuple(_shape(inner) for inner in value))
    if isinstance(value, (set, frozenset)):
        return (type(value).__name__, tuple(sorted((_shape(inner) for inner in value), key=repr)))
    return (type(value).__name__, value)


def _expect(problems: list[str], expect: str | None) -> None:
    if expect is None:
        assert problems == []
    else:
        assert problems, "the check reported nothing on a seeded violation"
        assert any(expect in problem for problem in problems), problems


# ---------------------------------------------------------------------------
# Kebab-case values
# ---------------------------------------------------------------------------


def _kebab_problems(vocab) -> list[str]:
    """Each class, kind or reason of the module that is not lowercase kebab-case."""
    values = [
        *vocab.RULE_CLASSES,
        *vocab.RED_KINDS,
        *vocab.KEYED_DEFAULTS,
        *vocab.ESCALATION_KINDS,
        *vocab.COUNT_RESTART_STEP_KINDS,
        *vocab.PIN_HISTORY_CLASSES,
        *(reason for reasons in vocab.PIN_HISTORY_CLASSES.values() for reason in reasons),
        *vocab.DENY_KINDS,
        *(cls for cls in vocab.DENY_KINDS.values() if cls is not None),
    ]
    assert values, "the module holds no class, kind or reason"
    return [f"{value!r} is not lowercase kebab-case" for value in values if not _KEBAB.fullmatch(str(value))]


@pytest.mark.parametrize(
    ("edits", "expect"),
    [
        pytest.param((), None, id="real-tree"),
        pytest.param((('"pin-mismatch": {', '"pin_mismatch": {'),), "pin_mismatch", id="seeded-red-kind-with-an-underscore"),
        pytest.param((('"broken-pin": {', '"broken_pin": {'),), "broken_pin", id="seeded-keyed-default-with-an-underscore"),
        pytest.param((('"first-launch"', '"First-Launch"'),), "First-Launch", id="seeded-reason-in-capitals"),
        pytest.param((('"coupled-stories"', '"coupled stories"'),), "coupled stories", id="seeded-escalation-kind-with-a-space"),
        pytest.param((('"start-self-check": None', '"startSelfCheck": None'),), "startSelfCheck", id="seeded-deny-kind-in-camel-case"),
        pytest.param((('"coupled-stories"', '"coupled-stories\\n"'),), "coupled-stories", id="seeded-escalation-kind-ending-in-a-line-break"),
        pytest.param((('"ac-amendment-close"', '"ac_amendment_close"'),), "ac_amendment_close", id="seeded-count-restart-step-kind-with-an-underscore"),
    ],
)
def test_values_kebab_case(tmp_path, edits, expect):
    _expect(_kebab_problems(_vocab(tmp_path, edits)), expect)


# ---------------------------------------------------------------------------
# The rule-id table
# ---------------------------------------------------------------------------


def _rule_problems(vocab) -> list[str]:
    """The eleven classes as listed, and each rule id mapped to exactly one of them, its own."""
    problems = []
    classes = tuple(vocab.RULE_CLASSES)
    if sorted(classes) != sorted(_RULE_CLASSES) or len(set(classes)) != len(classes):
        problems.append(f"the rule classes are {classes!r}, not the eleven")
    for rule, cls in vocab.RULE_IDS.items():
        shape = _RULE_ID.fullmatch(rule)
        if shape is None:
            problems.append(f"{rule!r} is not a rule id of the form G-<class>-<nn>")
        elif not isinstance(cls, str):
            problems.append(f"{rule!r} maps to {cls!r}, not to exactly one class")
        elif cls not in _RULE_CLASSES:
            problems.append(f"{rule!r} maps to {cls!r}, which is none of the eleven classes")
        elif shape.group("cls") != cls:
            problems.append(f"{rule!r} maps to {cls!r}, not to the class its id names")
    return problems


# The opening of the rule-id table: an entry goes in right after it, whatever the table holds already.
_RULES_OPEN = "RULE_IDS: dict[str, str] = {"


def _rule_entered(entry: str) -> tuple[tuple[str, str], ...]:
    """The edit that puts `entry` first in the module's rule-id table."""
    return ((_RULES_OPEN, f"{_RULES_OPEN}{entry}, "),)


@pytest.mark.parametrize(
    ("edits", "expect"),
    [
        pytest.param((), None, id="real-tree"),
        pytest.param(_rule_entered('"G-ref-move-01": "ref-move"'), None, id="rule-with-its-class"),
        pytest.param(
            _rule_entered('"G-ref-move-01": "ref-move", "G-kernel-form-01": "kernel-form"'), None, id="two-rules-with-their-classes"
        ),
        pytest.param(_rule_entered('"G-push-01": None'), "G-push-01", id="seeded-rule-with-no-class"),
        pytest.param(_rule_entered('"G-push-01": ("push", "ref-move")'), "G-push-01", id="seeded-rule-with-two-classes"),
        pytest.param(_rule_entered('"G-deploy-01": "deploy"'), "G-deploy-01", id="seeded-rule-with-an-unlisted-class"),
        pytest.param(_rule_entered('"G-push-01": "ref-move"'), "G-push-01", id="seeded-rule-id-names-another-class"),
        pytest.param(_rule_entered('"G-push-01\\n": "push"'), "G-push-01", id="seeded-rule-id-ending-in-a-line-break"),
        pytest.param(_rule_entered('"G-push-\\u0661\\u0662": "push"'), "G-push-", id="seeded-rule-id-with-digits-other-than-ascii"),
        pytest.param((('    "recall",\n', ""),), "not the eleven", id="seeded-class-dropped"),
    ],
)
def test_every_rule_has_one_class(tmp_path, edits, expect):
    _expect(_rule_problems(_vocab(tmp_path, edits)), expect)


def _guard_rule_problems(vocab, guard_text: str) -> list[str]:
    """Each rule id the guard names outside its fenced copy that the module's rule-id table does not hold."""
    copy = _fenced(guard_text)
    outside = guard_text.replace(copy, "") if copy is not None else guard_text
    return [
        f"the guard names the rule id {rule!r}, which the rule-id table of lib/vocab.py does not hold"
        for rule in sorted(set(_RULE_ID_IN_TEXT.findall(outside)))
        if rule not in vocab.RULE_IDS
    ]


def _after_the_fence(guard_text: str, code: str) -> str:
    """The guard's text with `code` on the lines right after its fence end line."""
    lines = guard_text.splitlines(keepends=True)
    ends = [index for index, line in enumerate(lines) if line.startswith(_FENCE_END)]
    assert len(ends) == 1, "the guard holds no single fence end line"
    return "".join([*lines[: ends[0] + 1], code, *lines[ends[0] + 1 :]])


_KERNEL_FORM_DENY = '_SAMPLE_DENY = "G-kernel-form-01: run the kernel script in its start form"\n'


@pytest.mark.parametrize(
    ("edits", "code", "expect"),
    [
        pytest.param((), "", None, id="real-tree"),
        pytest.param(_rule_entered('"G-kernel-form-01": "kernel-form"'), _KERNEL_FORM_DENY, None, id="guard-rule-id-the-table-holds"),
        pytest.param((), _KERNEL_FORM_DENY, "G-kernel-form-01", id="seeded-guard-rule-id-the-table-lacks"),
        pytest.param((), "# A deny of the push class, G-push-03, refuses a push.\n", "G-push-03", id="seeded-guard-rule-id-in-a-comment"),
    ],
)
def test_guard_rule_ids_in_the_table(tmp_path, edits, code, expect):
    guard_text = _GUARD_FILE.read_text(encoding="utf-8")
    _expect(_guard_rule_problems(_vocab(tmp_path, edits), _after_the_fence(guard_text, code) if code else guard_text), expect)


# ---------------------------------------------------------------------------
# Integrity REDs carry the flag not overridable
# ---------------------------------------------------------------------------


def _integrity_problems(vocab) -> list[str]:
    problems = []
    for kind in _INTEGRITY_REDS:
        entry = vocab.RED_KINDS.get(kind)
        if not isinstance(entry, dict):
            problems.append(f"{kind!r} is not a RED kind of the module")
        elif entry.get("overridable") is not False:
            problems.append(f"{kind!r} does not carry the flag not overridable: {entry!r}")
    return problems


@pytest.mark.parametrize(
    ("edits", "expect"),
    [
        pytest.param((), None, id="real-tree"),
        pytest.param(
            (('"hook-silencer": {"overridable": False}', '"hook-silencer": {"overridable": True}'),),
            "hook-silencer",
            id="seeded-silencer-made-overridable",
        ),
        pytest.param(
            (('    "unexplained-tip-move": {"overridable": False},\n', ""),),
            "unexplained-tip-move",
            id="seeded-tip-red-dropped",
        ),
        pytest.param((('"pin-mismatch": {"overridable": False}', '"pin-mismatch": {}'),), "pin-mismatch", id="seeded-flag-missing"),
        pytest.param((('    "damaged-pin": {"overridable": False},\n', ""),), "damaged-pin", id="seeded-damaged-pin-dropped"),
        pytest.param(
            (('    "changed-run-record": {"overridable": False},\n', ""),),
            "changed-run-record",
            id="seeded-run-record-red-dropped",
        ),
    ],
)
def test_integrity_reds_not_overridable(tmp_path, edits, expect):
    _expect(_integrity_problems(_vocab(tmp_path, edits)), expect)


# ---------------------------------------------------------------------------
# The keyed defaults of a per-story gate
# ---------------------------------------------------------------------------


def _keyed_default_problems(vocab, states, statuses) -> list[str]:
    """Each keyed default that is not as listed, and each whose opt-in state is none of `states`, those the pin library
    reads, or whose gate status is none of `statuses`, those gate_eval.py maps to a verdict: neither would ever apply."""
    table = vocab.KEYED_DEFAULTS
    held = {name: (row.get("state"), row.get("gate_status")) for name, row in table.items()}
    problems = [f"the keyed default {name!r} is {held.get(name)!r}, not {row!r}" for name, row in _KEYED_DEFAULTS.items() if held.get(name) != row]
    problems += [f"{name!r} applies under {state!r}, no state the pin library reads" for name, (state, _status) in held.items() if state not in states]
    problems += [f"{name!r} gives {status!r}, no gate status" for name, (_state, status) in held.items() if status not in statuses]
    return problems


@pytest.mark.parametrize(
    ("edits", "expect"),
    [
        pytest.param((), None, id="real-tree"),
        pytest.param((('    "broken-pin": {"state": "broken", "gate_status": "NOT_EVALUATED"},\n', ""),), "None, not", id="seeded-row-dropped"),
        pytest.param((('"state": "broken"', '"state": "damaged"'),), "no state the pin library reads", id="seeded-state-no-reader-gives"),
        pytest.param((('"gate_status": "NOT_EVALUATED"', '"gate_status": "NONE"'),), "no gate status", id="seeded-status-with-no-verdict"),
        pytest.param((('"gate_status": "NOT_EVALUATED"', '"gate_status": "PASS"'),), "'PASS')", id="seeded-another-status"),
    ],
)
def test_keyed_defaults_name_a_state_and_a_status(tmp_path, monkeypatch, edits, expect):
    monkeypatch.syspath_prepend(str(_SCRIPTS))
    from lib import pin_common

    states = (pin_common.NEVER, pin_common.BROKEN, pin_common.ENTRIES)
    statuses = _load(_SCRIPTS / "gate_eval.py", "ucg_gate_eval_under_test").GATE_VERDICT
    _expect(_keyed_default_problems(_vocab(tmp_path, edits), states, statuses), expect)


# ---------------------------------------------------------------------------
# Pin-history entry classes and their reasons
# ---------------------------------------------------------------------------


def _pin_history_problems(vocab) -> list[str]:
    problems = []
    table = vocab.PIN_HISTORY_CLASSES
    if sorted(table) != sorted(_PIN_HISTORY):
        problems.append(f"the pin-history entry classes are {sorted(table)!r}, not launch, opt-in and ruling")
    for cls, reasons in _PIN_HISTORY.items():
        for reason in reasons:
            if reason not in table.get(cls, ()):
                problems.append(f"{reason!r} is not a reason of the class {cls!r}")
        held = tuple(table.get(cls, ()))
        problems += [f"{reason!r} is a reason of the class {cls!r} the vocabulary does not list" for reason in held if reason not in reasons]
        problems += [f"{reason!r} is listed twice under the class {cls!r}" for reason in sorted(set(held)) if held.count(reason) > 1]
    seen: dict[str, str] = {}
    for cls, reasons in table.items():
        for reason in reasons:
            if reason in seen and seen[reason] != cls:
                problems.append(f"{reason!r} is a reason of both {seen[reason]!r} and {cls!r}")
            seen.setdefault(reason, cls)
    return problems


@pytest.mark.parametrize(
    ("edits", "expect"),
    [
        pytest.param((), None, id="real-tree"),
        pytest.param(
            (
                ('"opt-in": ("broken-state-ruling",)', '"opt-in": ()'),
                ('"hooks-rearmed")', '"hooks-rearmed", "broken-state-ruling")'),
            ),
            "broken-state-ruling",
            id="seeded-reason-under-another-class",
        ),
        pytest.param((('"interpreter-gone", ', ""),), "interpreter-gone", id="seeded-reason-dropped"),
        pytest.param((('"opt-in": (', '"optin": ('),), "opt-in", id="seeded-class-renamed"),
        pytest.param(
            (('"boundary-re-pin")', '"boundary-re-pin", "boundary-repin")'),),
            "boundary-repin",
            id="seeded-extra-reason-in-a-class",
        ),
        pytest.param((('"boundary-re-pin")', '"boundary-re-pin", "first-launch")'),), "listed twice", id="seeded-reason-listed-twice"),
    ],
)
def test_pin_history_classes(tmp_path, edits, expect):
    _expect(_pin_history_problems(_vocab(tmp_path, edits)), expect)


# ---------------------------------------------------------------------------
# The list of top-level kernel scripts against the tree
# ---------------------------------------------------------------------------


def _script_list_problems(scripts: Path, listed) -> list[str]:
    """The scripts directly under `scripts` less the install-time three, against the list."""
    in_tree = {path.name for path in scripts.glob("*.py") if path.is_file()} - set(_INSTALL_TIME)
    listed = list(listed)
    problems = [f"{name} is listed twice" for name in sorted({n for n in listed if listed.count(n) > 1})]
    problems += [f"{name} is in the tree and not on the list" for name in sorted(in_tree - set(listed))]
    problems += [f"{name} is on the list and not a top-level kernel script of the tree" for name in sorted(set(listed) - in_tree)]
    return problems


def _tree_copy(tmp_path: Path, add=(), drop=()) -> Path:
    """The names of the real scripts folder, as empty files, with `add` and without `drop`."""
    folder = tmp_path / "scripts"
    for sub in ("lib", "hooks", "tests"):
        (folder / sub).mkdir(parents=True)
        (folder / sub / "sample_module.py").write_text("", encoding="utf-8")
    names = {path.name for path in _SCRIPTS.glob("*.py") if path.is_file()}
    for name in (names | set(add)) - set(drop):
        (folder / name).write_text("", encoding="utf-8")
    return folder


_LAST_LISTED = '    "story_sizing.py",\n'


@pytest.mark.parametrize(
    ("tree", "edits", "expect"),
    [
        pytest.param(None, (), None, id="real-tree"),
        pytest.param({"add": ("extra_tool.py",)}, (), "extra_tool.py", id="seeded-script-not-listed"),
        pytest.param(None, (('    "rearm.py",\n', ""),), "rearm.py", id="seeded-rearm-not-listed"),
        pytest.param({}, ((_LAST_LISTED, _LAST_LISTED + '    "merge_config.py",\n'),), "merge_config.py", id="seeded-install-time-script-listed"),
        pytest.param({"drop": ("gate_eval.py",)}, (), "gate_eval.py", id="seeded-listed-script-gone"),
    ],
)
def test_kernel_script_list_matches_tree(tmp_path, tree, edits, expect):
    vocab = _vocab(tmp_path, edits)
    scripts = _SCRIPTS if tree is None else _tree_copy(tmp_path, **tree)
    _expect(_script_list_problems(scripts, vocab.KERNEL_SCRIPTS), expect)


# ---------------------------------------------------------------------------
# The guard's fenced copy
# ---------------------------------------------------------------------------


def _fenced(text: str) -> str | None:
    """The text between the guard's two fence lines, or None when they are not there once each, in order."""
    lines = text.splitlines(keepends=True)
    begins = [i for i, line in enumerate(lines) if line.startswith(_FENCE_BEGIN)]
    ends = [i for i, line in enumerate(lines) if line.startswith(_FENCE_END)]
    if len(begins) != 1 or len(ends) != 1 or ends[0] < begins[0]:
        return None
    return "".join(lines[begins[0] + 1 : ends[0]])


def _parity_problems(vocab, guard_text: str) -> list[str]:
    copy = _fenced(guard_text)
    if copy is None:
        return ["the guard holds no fenced copy of the module"]
    namespace: dict = {}
    exec(compile(copy, "<guard's fenced copy>", "exec"), namespace)  # noqa: S102 - the guard's own source
    ours, theirs = _public(vars(vocab)), _public(namespace)
    problems = [f"{name} is in the module and not in the guard's copy" for name in sorted(ours.keys() - theirs.keys())]
    problems += [f"{name} is in the guard's copy and not in the module" for name in sorted(theirs.keys() - ours.keys())]
    problems += [
        f"{name} differs: the module holds {ours[name]!r}, the guard's copy {theirs[name]!r}"
        for name in sorted(ours.keys() & theirs.keys())
        if _shape(ours[name]) != _shape(theirs[name])
    ]
    return problems


@pytest.mark.parametrize(
    ("vocab_edits", "guard_edits", "expect"),
    [
        pytest.param((), (), None, id="real-tree"),
        pytest.param((), (('"hooks-rearmed"', '"hooks-re-armed"'),), "PIN_HISTORY_CLASSES", id="seeded-guard-copy-value-differs"),
        pytest.param(
            (("\nRULE_IDS:", '\nEXTRA_KINDS = ("sample-kind",)\n\nRULE_IDS:'),),
            (),
            "EXTRA_KINDS",
            id="seeded-table-missing-from-the-copy",
        ),
        pytest.param((), ((_FENCE_BEGIN, "# --- a fence line no longer"),), "no fenced copy", id="seeded-fence-gone"),
        pytest.param(
            (),
            (('"pin-mismatch": {"overridable": False}', '"pin-mismatch": {"overridable": 0}'),),
            "RED_KINDS",
            id="seeded-guard-copy-flag-of-another-type",
        ),
        pytest.param(
            (("\nRULE_IDS:", "\n_SLOT_FRESHNESS_SECONDS = 120\n\nRULE_IDS:"),),
            (),
            "_SLOT_FRESHNESS_SECONDS",
            id="seeded-private-name-missing-from-the-copy",
        ),
        pytest.param(
            (("\nRULE_IDS:", "\nfreshness_seconds = 120\n\nRULE_IDS:"),),
            (),
            "freshness_seconds",
            id="seeded-lowercase-name-missing-from-the-copy",
        ),
    ],
)
def test_guard_copy_parity(tmp_path, vocab_edits, guard_edits, expect):
    vocab = _vocab(tmp_path, vocab_edits)
    guard_text = _edited(_GUARD_FILE.read_text(encoding="utf-8"), guard_edits)
    _expect(_parity_problems(vocab, guard_text), expect)
    if not vocab_edits and not guard_edits:
        # The fenced text is the guard's live code, not a comment or a string: the
        # guard, loaded as a module, holds each table with the module's value.
        guard = _load(_GUARD_FILE, "ucg_guard_under_test")
        for name, value in _public(vars(vocab)).items():
            assert getattr(guard, name) == value, name


# ---------------------------------------------------------------------------
# The escalation kinds cover the baseline's
# ---------------------------------------------------------------------------


def _reader():
    return _load(_RECORD_SCRIPT, "ucg_baseline_record_under_test")


def _escalation_problems(vocab, kinds) -> list[str]:
    return [f"{kind!r} is an escalation or hand-off kind of the baseline and not in the module" for kind in kinds if kind not in vocab.ESCALATION_KINDS]


@pytest.mark.parametrize(
    ("edits", "extra_kind", "expect"),
    [
        pytest.param((), None, None, id="real-tree"),
        pytest.param((('    "coupled-stories",\n', ""),), None, "coupled-stories", id="seeded-kind-missing-from-the-vocabulary"),
        pytest.param((), "sample-handed-back", "sample-handed-back", id="seeded-record-holds-a-kind-the-vocabulary-lacks"),
    ],
)
def test_escalation_kinds_cover_baseline(tmp_path, edits, extra_kind, expect):
    reader = _reader()
    record_path = _RECORD_FILE
    if extra_kind is not None:
        data = json.loads(_RECORD_FILE.read_text(encoding="utf-8"))
        data["surfaces"]["escalation_kinds"] = sorted([*data["surfaces"]["escalation_kinds"], extra_kind])
        record_path = tmp_path / "record.json"
        record_path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    kinds = reader.read_record(record_path)["surfaces"]["escalation_kinds"]
    if extra_kind is None:
        assert len(kinds) == len(set(kinds)) == 7, kinds
        assert "ac-amendment-needed" in kinds
    _expect(_escalation_problems(_vocab(tmp_path, edits), kinds), expect)


# ---------------------------------------------------------------------------
# Deny kinds and their classes
# ---------------------------------------------------------------------------


def _deny_problems(vocab) -> list[str]:
    problems = []
    table = vocab.DENY_KINDS
    for kind, cls in _DENY_CLASSES.items():
        if kind not in table:
            problems.append(f"{kind!r} is not a deny kind of the module")
        elif cls is None and table[kind] is not None:
            problems.append(f"{kind!r} is a refusal a kernel script makes itself, yet has the class {table[kind]!r}")
        elif cls is not None and table[kind] != cls:
            problems.append(f"{kind!r} has the class {table[kind]!r}, not {cls!r}")
    for kind, cls in table.items():
        if cls is not None and cls not in vocab.RULE_CLASSES:
            problems.append(f"{kind!r} has the class {cls!r}, which is no rule class")
    return problems


@pytest.mark.parametrize(
    ("edits", "expect"),
    [
        pytest.param((), None, id="real-tree"),
        pytest.param(
            (('"settings-file-write": "settings"', '"settings-file-write": "session"'),),
            "settings-file-write",
            id="seeded-settings-deny-in-another-class",
        ),
        pytest.param(
            (('"missing-handoff": None', '"missing-handoff": "kernel-form"'),),
            "missing-handoff",
            id="seeded-self-refusal-given-a-class",
        ),
        pytest.param((('    "hook-script-call": "kernel-form",\n', ""),), "hook-script-call", id="seeded-deny-kind-dropped"),
        pytest.param(
            (('"health-check-file-call": "attended-step"', '"health-check-file-call": "attended"'),),
            "health-check-file-call",
            id="seeded-class-not-a-rule-class",
        ),
    ],
)
def test_deny_kind_classes(tmp_path, edits, expect):
    _expect(_deny_problems(_vocab(tmp_path, edits)), expect)
