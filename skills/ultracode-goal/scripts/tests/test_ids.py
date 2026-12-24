#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for lib/ids.py, the one home of the id formats UCG mints.

`lib/ids.py` holds the run id (`epic-<epic id>-<UTC>`), the segment id
(`seg-<UTC>`) and the RED id (`<kind>:<bare artifact path>:<digest>`), with
`<UTC>` in the basic form `YYYYMMDDTHHMMSSZ`. A source scan finds no other code
under `skills/` that builds a run or a segment id string, by an f-string (its
format spec included), a `%` or `.format` template (with positional, numbered
or keyword fields), `strftime` with the id's prefix, a join or a
concatenation, a module constant or a name bound to a part of the id among
them. A pattern that only checks an id is outside the scan, and so are an id prefix
inside a longer word and the RED ids, whose form no prefix marks: that
`red_ids.py` mints each through `lib/ids.py` is `test_red_ids.py`'s to show,
and that `formalize_check.py` mints its candidates' ids there is shown here.
The scan's patterns stand in this file.

Each case whose id starts with `seeded` writes a copy of a script that builds
an id itself beside a copy of `lib/ids.py` under a temporary folder, and the
scan must report the copy's added lines; the other cases must pass. The module
is loaded inside each test's body, never at import time. Every value is
invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import ast
import importlib.util
import itertools
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_SKILLS = _SCRIPTS.parents[1]
_IDS_FILE = _SCRIPTS / "lib" / "ids.py"

_COUNTER = itertools.count()


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(f"{name}_{next(_COUNTER)}", path)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


# ---------------------------------------------------------------------------
# The scan: a run or a segment id string built outside lib/ids.py
# ---------------------------------------------------------------------------

_UNKNOWN = "\0"

# A segment id: `seg-` at the start of a word, with a part the source does not
# know after it. A run id: `epic-` at the start of a word, an id, `-`, and a
# part the source does not know. An Epic's own key (`epic-<id>`), its
# retrospective key and a file named after an Epic (`test-design-epic-<id>.md`)
# are no run id.
_SEGMENT_BUILT = re.compile(r"(?<![A-Za-z0-9_.-])seg-[A-Za-z0-9._-]*\x00")
_RUN_BUILT = re.compile(r"(?<![A-Za-z0-9_.-])epic-[A-Za-z0-9._\x00-]*-[A-Za-z0-9]*\x00")
# A strftime directive, and a `%` template's field.
_DIRECTIVE = re.compile(r"%[-#0 +_^]*\d*[A-Za-z%]")
_PERCENT_FIELD = re.compile(r"%(?:\([^)]*\))?[-#0 +]*(?:\*|\d+)?(?:\.(?:\*|\d+))?[a-zA-Z%]")
_FORMAT_FIELD = re.compile(r"\{([^{}]*)\}")
# Calls whose arguments are patterns that check a string, never build one.
_PATTERN_CALLS = {"compile", "match", "fullmatch", "search", "findall", "finditer", "sub", "subn", "split"}


def _dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return f"{_dotted(node.value)}.{node.attr}"
    return ""


def _bindings(tree: ast.AST) -> dict[str, list[ast.AST]]:
    found: dict[str, list[ast.AST]] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        else:
            continue
        for target in targets:
            if isinstance(target, ast.Name):
                found.setdefault(target.id, []).append(value)
    return found


def _names(tree: ast.AST, attributes: dict[str, str]) -> dict[str, str]:
    """What each name bound once in the file stands for, with `_UNKNOWN` for a part the source does not know."""
    single = {name: values[0] for name, values in _bindings(tree).items() if len(values) == 1}
    known: dict[str, str] = {}
    for _ in range(6):
        grown = {name: _text(value, known, attributes) for name, value in single.items()}
        if grown == known:
            break
        known = grown
    return known


def _substitute(template: str, fields: re.Pattern, values: list[str], keywords: dict[str, str]) -> str:
    """`template` with each field replaced by the value it takes, `_UNKNOWN` where the source does not know it."""
    position = iter(values)

    def one(match: re.Match) -> str:
        field = match.group(1) if match.groups() else ""
        name = re.split(r"[.!:\[]", field, maxsplit=1)[0]
        if name.isdigit():
            return values[int(name)] if int(name) < len(values) else _UNKNOWN
        if name:
            return keywords.get(name, _UNKNOWN)
        return next(position, _UNKNOWN)

    return fields.sub(one, template)


def _text(node: ast.AST, names: dict[str, str], attributes: dict[str, str]) -> str:
    """The string an expression builds, with `_UNKNOWN` for each part the source does not know."""
    if isinstance(node, ast.Constant):
        return node.value if isinstance(node.value, str) else _UNKNOWN
    if isinstance(node, ast.Name):
        return names.get(node.id, _UNKNOWN)
    if isinstance(node, ast.Attribute):
        return attributes.get(node.attr, _UNKNOWN)
    if isinstance(node, ast.JoinedStr):
        return "".join(_text(part, names, attributes) for part in node.values)
    if isinstance(node, ast.FormattedValue):
        if node.format_spec is not None:
            spec = _text(node.format_spec, names, attributes)
            if "%" in spec:
                return _DIRECTIVE.sub(_UNKNOWN, spec)
        return _text(node.value, names, attributes)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _text(node.left, names, attributes) + _text(node.right, names, attributes)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
        template = _text(node.left, names, attributes)
        items = node.right.elts if isinstance(node.right, ast.Tuple) else [node.right]
        values = [_text(item, names, attributes) for item in items]
        return _substitute(template, _PERCENT_FIELD, values, {})
    if isinstance(node, ast.Call):
        name = _dotted(node.func)
        method = node.func.attr if isinstance(node.func, ast.Attribute) else name
        if method == "strftime":
            for argument in node.args:
                text = _text(argument, names, attributes)
                if "%" in text:
                    return _DIRECTIVE.sub(_UNKNOWN, text)
            return _UNKNOWN
        if method == "format" and isinstance(node.func, ast.Attribute):
            template = _text(node.func.value, names, attributes)
            values = [_text(argument, names, attributes) for argument in node.args]
            keywords = {k.arg: _text(k.value, names, attributes) for k in node.keywords if k.arg}
            return _substitute(template, _FORMAT_FIELD, values, keywords)
        if method == "join" and isinstance(node.func, ast.Attribute) and node.args:
            separator = _text(node.func.value, names, attributes)
            parts = node.args[0]
            if isinstance(parts, (ast.List, ast.Tuple)):
                return separator.join(_text(item, names, attributes) for item in parts.elts)
    return _UNKNOWN


def _patterns(tree: ast.AST) -> set[int]:
    """Every node inside the arguments of a call that compiles or applies a pattern."""
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and _dotted(node.func).startswith("re.") and node.func.attr in _PATTERN_CALLS:
            for argument in [*node.args, *(k.value for k in node.keywords)]:
                found |= {id(inner) for inner in ast.walk(argument)}
    return found


def _string_constants(source: str) -> dict[str, str]:
    """The module-level names a file binds to one string: how another file's `module.NAME` reads."""
    tree = ast.parse(source)
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            out.update({target.id: node.value.value for target in node.targets if isinstance(target, ast.Name)})
    return out


def _id_build_findings_in_text(source: str, name: str, attributes: dict[str, str]) -> list[str]:
    tree = ast.parse(source, filename=name)
    names = _names(tree, attributes)
    skip = _patterns(tree)
    findings = set()
    for node in ast.walk(tree):
        if id(node) in skip or not isinstance(node, (ast.JoinedStr, ast.BinOp, ast.Call)):
            continue
        # Each pattern asks for a part the source does not know: a string spelled out whole is no id built.
        text = _text(node, names, attributes)
        if _SEGMENT_BUILT.search(text):
            findings.add(f"{name}:{node.lineno}: builds a segment id")
        if _RUN_BUILT.search(text):
            findings.add(f"{name}:{node.lineno}: builds a run id")
    return sorted(findings)


def _id_build_findings(root: Path, home: Path) -> list[str]:
    """Every run or segment id string a Python file under `root` builds, the home's own file and tests left out."""
    attributes = _string_constants(home.read_text(encoding="utf-8"))
    findings = []
    for path in sorted(root.rglob("*.py")):
        relative = path.relative_to(root)
        if "tests" in relative.parts[:-1] or path == home:
            continue
        findings += _id_build_findings_in_text(path.read_text(encoding="utf-8"), relative.as_posix(), attributes)
    return findings


# Code a copy of a script gains, each building a run or a segment id itself.
_SEEDED_BUILDS = {
    "seeded-run-id-in-an-f-string": (
        "def _sample_run_id(epic, now):\n"
        "    return f'epic-{epic}-{now:%Y%m%dT%H%M%SZ}'\n"
    ),
    "seeded-segment-id-by-strftime-with-the-prefix": (
        "def _sample_segment_id(now):\n"
        "    return now.strftime('seg-%Y%m%dT%H%M%SZ')\n"
    ),
    "seeded-run-id-by-a-percent-template": (
        "def _sample_run_id(epic, stamp):\n"
        "    return 'epic-%s-%s' % (epic, stamp)\n"
    ),
    "seeded-segment-id-in-an-f-string-format-spec": (
        "def _sample_segment_id(now):\n"
        "    return f'{now:seg-%Y%m%dT%H%M%SZ}'\n"
    ),
    "seeded-segment-id-by-format": (
        "def _sample_segment_id(stamp):\n"
        "    return 'seg-{}'.format(stamp)\n"
    ),
    "seeded-segment-id-by-format-with-the-prefix-as-an-argument": (
        "def _sample_segment_id(stamp):\n"
        "    return '{}{}'.format('seg-', stamp)\n"
    ),
    "seeded-segment-id-by-format-with-numbered-fields": (
        "def _sample_segment_id(stamp):\n"
        "    return '{0}{1}'.format('seg-', stamp)\n"
    ),
    "seeded-segment-id-by-format-with-keyword-fields": (
        "def _sample_segment_id(stamp):\n"
        "    return '{prefix}{stamp}'.format(prefix='seg-', stamp=stamp)\n"
    ),
    "seeded-run-id-by-concatenation": (
        "def _sample_run_id(epic, stamp):\n"
        "    return 'epic-' + epic + '-' + stamp\n"
    ),
    "seeded-segment-id-joined": (
        "def _sample_segment_id(stamp):\n"
        "    return '-'.join(('seg', stamp))\n"
    ),
    "seeded-run-id-through-a-module-constant": (
        "_SAMPLE_RUN_PREFIX = 'epic-'\n"
        "def _sample_run_id(epic, stamp):\n"
        "    return f'{_SAMPLE_RUN_PREFIX}{epic}-{stamp}'\n"
    ),
    "seeded-run-id-from-a-name-bound-to-its-first-part": (
        "def _sample_run_id(epic, stamp):\n"
        "    prefix = 'epic-'\n"
        "    head = prefix + epic\n"
        "    return head + '-' + stamp\n"
    ),
    "seeded-segment-id-from-an-annotated-name": (
        "def _sample_segment_id(stamp):\n"
        "    prefix: str = 'seg-'\n"
        "    return prefix + stamp\n"
    ),
    "seeded-segment-id-from-the-prefix-the-ids-module-holds": (
        "def _sample_segment_id(ids, stamp):\n"
        "    return ids.SEGMENT_PREFIX + stamp\n"
    ),
}

# Code the scan must not report, each added at the end of a copy of a script.
_UNREPORTED = {
    "a-pattern-that-only-checks-an-id": (
        "_SAMPLE_RUN = re.compile(r'^epic-[A-Za-z0-9._-]+-\\d{8}T\\d{6}Z$')\n"
        "def _sample_is_segment(value, stamp):\n"
        "    return re.fullmatch('seg-' + re.escape(stamp), value) is not None\n"
    ),
    "a-red-id": (
        "def _sample_red_id(kind, path, digest):\n"
        "    return f'{kind}:{path}:{digest}'\n"
    ),
    "a-stamp-with-no-id-prefix": (
        "def _sample_stamp(now):\n"
        "    return now.strftime('%Y%m%dT%H%M%SZ')\n"
    ),
    "an-id-spelled-out-whole": (
        "def _sample_examples():\n"
        "    return ('for example ' + 'seg-20260101T000005Z', 'epic-61-' + '20260101T000005Z')\n"
    ),
    "an-id-prefix-inside-a-longer-word": (
        "def _sample_names(epic, part):\n"
        "    return (f'test-design-epic-{epic}-{part}.md', f'subseg-{part}')\n"
    ),
    "an-epic-key-a-retrospective-key-a-branch-and-a-test-design-file": (
        "def _sample_names(epic):\n"
        "    return (f'epic-{epic}', f'epic-{epic}-retrospective', f'ultracode/epic-{epic}',\n"
        "            'test-design-epic-%s.md' % epic)\n"
    ),
}

_MOMENT = datetime(2026, 1, 1, 1, 0, 5, tzinfo=timezone(timedelta(hours=1)))


def _formats(ids) -> None:
    """The run, segment and RED id formats lib/ids.py holds."""
    assert ids.utc_stamp(_MOMENT) == "20260101T000005Z"
    assert re.fullmatch(r"\d{8}T\d{6}Z", ids.utc_stamp())
    with pytest.raises(ValueError):
        ids.utc_stamp(datetime(2026, 1, 1))
    run = ids.run_id("61", _MOMENT)
    assert run == "epic-61-20260101T000005Z"
    assert ids.RUN_ID.fullmatch(run)
    segment = ids.segment_id(_MOMENT)
    assert segment == "seg-20260101T000005Z"
    assert ids.SEGMENT_ID.fullmatch(segment)
    assert not ids.SEGMENT_ID.fullmatch(run) and not ids.RUN_ID.fullmatch(segment)
    for epic in ("6/7", "a..b", ""):
        with pytest.raises(ValueError):
            ids.run_id(epic, _MOMENT)
    # A run id passes the check the run store applies before it writes.
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from lib import mem_common

    assert mem_common.valid_run_id(run)
    # The RED id red_ids.py mints has the format lib/ids.py holds.
    red_ids = _load(_SCRIPTS / "red_ids.py", "red_ids_under_test")
    decision = "Pick the sample answer for the invented finding."
    minted = red_ids.mint_id("pin-mismatch", "docs/sample.md:12", decision)
    assert ids.red_id("pin-mismatch", "docs/sample.md", red_ids.digest_of(decision)) == minted
    assert ids.RED_ID.fullmatch(minted)
    assert len(red_ids.digest_of(decision)) == ids.RED_DIGEST_LENGTH


def test_a_candidate_id_is_minted_here(monkeypatch):
    """A judgment candidate's id is built by the one function that builds a RED's, its digest as long."""
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from lib import ids

    formalize_check = _load(_SCRIPTS / "formalize_check.py", "formalize_check_under_test")
    candidate = {"kind": "sample_kind", "source": "docs/sample.md:2", "why_machine_cannot_decide": "sample reason"}
    texts, built = {"docs/sample.md": "one\ntwo\n"}, []
    whole = formalize_check._candidate_id(candidate, texts)
    assert re.fullmatch(r"sample_kind:docs/sample\.md:[0-9a-f]{12}", whole)
    monkeypatch.setattr(ids, "RED_DIGEST_LENGTH", 9)
    monkeypatch.setattr(ids, "red_id", lambda *parts: built.append(parts) or "sample-built")
    assert formalize_check._candidate_id(candidate, texts) == "sample-built"
    assert built == [("sample_kind", "docs/sample.md", whole.rpartition(":")[2][:9])]


def _copy_tree(tmp_path: Path, added: str) -> tuple[Path, Path, int]:
    """A copy of lib/ids.py and of red_ids.py with `added` at its end; the root, the home and the first added line."""
    root = tmp_path / "skills"
    home = root / "ultracode-goal" / "scripts" / "lib" / "ids.py"
    home.parent.mkdir(parents=True)
    home.write_text(_IDS_FILE.read_text(encoding="utf-8"), encoding="utf-8")
    original = (_SCRIPTS / "red_ids.py").read_text(encoding="utf-8")
    copy = root / "ultracode-goal" / "scripts" / "red_ids.py"
    copy.write_text(original + "\n\n" + added, encoding="utf-8")
    return root, home, original.count("\n") + 3


@pytest.mark.parametrize(
    "case", ["the-formats-lib-ids-holds", "the-real-tree", *_UNREPORTED, *_SEEDED_BUILDS]
)
def test_formats_have_one_home(case, tmp_path):
    if case == "the-formats-lib-ids-holds":
        _formats(_load(_IDS_FILE, "ids_under_test"))
        return
    if case == "the-real-tree":
        findings = _id_build_findings(_SKILLS, _IDS_FILE)
        assert findings == [], "a run or segment id built outside lib/ids.py:\n" + "\n".join(findings)
        # The scan is not passing on an empty folder: it reads the forms the home itself builds.
        home = _id_build_findings_in_text(
            _IDS_FILE.read_text(encoding="utf-8"), "lib/ids.py", _string_constants(_IDS_FILE.read_text(encoding="utf-8"))
        )
        assert any("builds a run id" in finding for finding in home), home
        assert any("builds a segment id" in finding for finding in home), home
        assert (_SKILLS / "ultracode-goal" / "scripts" / "red_ids.py").is_file()
        return
    added = _SEEDED_BUILDS.get(case) or _UNREPORTED[case]
    root, home, added_from = _copy_tree(tmp_path, added)
    findings = _id_build_findings(root, home)
    if case in _UNREPORTED:
        assert findings == [], findings
        return
    assert findings, f"the scan misses {case}"
    assert all(finding.startswith("ultracode-goal/scripts/red_ids.py:") for finding in findings), findings
    assert all(int(finding.split(":")[1]) >= added_from for finding in findings), findings
