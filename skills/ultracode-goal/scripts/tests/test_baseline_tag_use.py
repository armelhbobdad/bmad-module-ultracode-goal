#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""No test and no kernel script compares with a release tag of this repository.

Every check that compares with the baseline reads the baseline record, which
`tests/baseline_record.py` writes from the tag, so no check needs the tag in its
checkout (a shallow clone has none). This scan reads every Python file under
`scripts/tests/` (fixtures aside) and every kernel script (the top-level
scripts, `hooks/` and `lib/`) and reports each one that hands git a release tag
as a revision: a string that is a tag of the form `v<major>.<minor>.<patch>`,
or one followed by `:` (with no space after it), `..`, `^`, `~` or `@`, or
after `..`, an f-string among them, each value it formats read as a version; a
`refs/tags/` reference; and a git call that looks a tag up (`describe`,
`--tags`, or `tag` with `--list`, `-l` or `--sort`).

Not reported: `tests/baseline_record.py`, the one script that reads the tag (a
file of that name in another folder is read); a tag a test creates in its own
throwaway repository (a `tag` argument names it, as a string or as a
module-level name bound to one); a tag-shaped string in the argument list of a
program other than git (a version `uv run --python` takes); a `refs/tags/`
prefix a name is tested against (`startswith`, `endswith`, `removeprefix`,
`in`); docstrings. The covered-surface tool's Node tests under `test/`, which
compare the repository's own stable tags by design, are not read.

The scan reads text, not what a test runs: a tag a test creates in a throwaway
repository and then hands git in this one passes it, as a tag held in a name
bound inside a function does.

Each case whose id starts with `seeded` writes a file with one violation into a
copy of the folder layout under a temporary folder, and the scan must report
it. The tags in those files are put together at run time, so the scan does not
match its own seeded text. This file imports nothing but the standard library
and pytest.

Stdlib + pytest only.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_EXCEPTED = Path("tests") / "baseline_record.py"

_TAG = r"v\d+\.\d+\.\d+(?:-[0-9A-Za-z]+(?:\.[0-9A-Za-z]+)*)?"
_WHOLE_TAG = re.compile(rf"^{_TAG}$")
_TAG_AS_REVISION = re.compile(rf"(?<![\w.]){_TAG}(?=:(?!\s)|\.\.|\^|~|@)|\.\.{_TAG}(?![\w.])")
_TAG_REF = "refs/" + "tags/"
_TAG_LOOKUPS = frozenset({"describe", "--tags"})
# The options that make `git tag` list tags rather than create one.
_TAG_LISTING = ("--list", "-l", "--sort")
# The calls that test a name against a prefix or a suffix.
_PREFIX_TESTS = frozenset({"startswith", "endswith", "removeprefix", "removesuffix"})
# What a value an f-string formats is read as: a version.
_FORMATTED = "0.0.0"


def _scanned(scripts: Path) -> list[Path]:
    """The kernel scripts and the test folder's Python files, fixtures and the record script aside."""
    files = [*scripts.glob("*.py"), *(scripts / "hooks").glob("*.py"), *(scripts / "lib").glob("*.py")]
    tests = scripts / "tests"
    for path in tests.rglob("*.py"):
        relative = path.relative_to(scripts)
        if "fixtures" in relative.parts or relative == _EXCEPTED:
            continue
        files.append(path)
    return sorted(path for path in files if path.is_file())


def _docstrings(tree: ast.AST) -> set[int]:
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                found.add(id(first.value))
    return found


def _module_strings(tree: ast.Module) -> dict[str, str]:
    """Module-level names bound to a string."""
    bound = {}
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    bound[target.id] = node.value.value
    return bound


def _sequences(tree: ast.AST):
    """The argument lists of calls and the elements of list and tuple literals."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            yield node, node.args
        elif isinstance(node, (ast.List, ast.Tuple)):
            yield node, node.elts


def _created_tags(tree: ast.Module) -> set[str]:
    """The tags the file creates: each tag-shaped value after a `tag` argument."""
    bound = _module_strings(tree)
    created = set()
    for _node, items in _sequences(tree):
        seen_tag = False
        for item in items:
            value = item.value if isinstance(item, ast.Constant) else bound.get(item.id) if isinstance(item, ast.Name) else None
            if not isinstance(value, str):
                continue
            if value == "tag":
                seen_tag = True
            elif seen_tag and _WHOLE_TAG.match(value):
                created.add(value)
    return created


def _git_context(node: ast.AST, items) -> bool:
    if isinstance(node, ast.Call) and "git" in ast.unparse(node.func).lower():
        return True
    return any(isinstance(item, ast.Constant) and item.value == "git" for item in items)


def _other_program(node: ast.AST, items) -> bool:
    """An argument list whose first word names a program other than git."""
    first = items[0] if items else None
    return (
        not _git_context(node, items)
        and isinstance(first, ast.Constant)
        and isinstance(first.value, str)
        and bool(re.fullmatch(r"[\w./-]+", first.value))
        and first.value.rsplit("/", 1)[-1] != "git"
    )


def _not_handed_to_git(tree: ast.AST) -> set[int]:
    """The strings that are no revision: an item of another program's argument list, a prefix a name is tested against."""
    found = set()
    for node, items in _sequences(tree):
        if _other_program(node, items):
            found |= {id(item) for item in items[1:] if isinstance(item, ast.Constant)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in _PREFIX_TESTS:
            found |= {id(arg) for arg in node.args if isinstance(arg, ast.Constant)}
        elif isinstance(node, ast.Compare) and any(isinstance(op, (ast.In, ast.NotIn)) for op in node.ops):
            found |= {id(node.left)} if isinstance(node.left, ast.Constant) else set()
    return found


def _text_of(node: ast.AST) -> str | None:
    """A string's text; an f-string's, each value it formats read as a version."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(part.value if isinstance(part, ast.Constant) else _FORMATTED for part in node.values)
    return None


def _findings(path: Path, scripts: Path) -> list[str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    where = path.relative_to(scripts).as_posix()
    try:
        tree = ast.parse(text)
    except SyntaxError:
        hits = [m.group(0) for m in _TAG_AS_REVISION.finditer(text)] + ([_TAG_REF] if _TAG_REF in text else [])
        return [f"{where}: {hit!r}" for hit in hits]
    skip, created = _docstrings(tree) | _not_handed_to_git(tree), _created_tags(tree)
    # The constant parts of an f-string are read with the f-string, not alone.
    skip |= {id(part) for node in ast.walk(tree) if isinstance(node, ast.JoinedStr) for part in node.values}
    found = []
    for node in ast.walk(tree):
        value = _text_of(node)
        if value is None or id(node) in skip:
            continue
        tags = [m.group(0).lstrip(".") for m in _TAG_AS_REVISION.finditer(value)]
        if _WHOLE_TAG.match(value.strip()):
            tags.append(value.strip())
        if any(tag not in created for tag in tags) or _TAG_REF in value:
            found.append(f"{where}:{node.lineno}: {value!r} hands git a release tag")
    for node, items in _sequences(tree):
        if _git_context(node, items):
            words = [item.value for item in items if isinstance(item, ast.Constant) and isinstance(item.value, str)]
            for item in items:
                if isinstance(item, ast.Constant) and item.value in _TAG_LOOKUPS:
                    found.append(f"{where}:{item.lineno}: a git call looks a tag up with {item.value!r}")
            if "tag" in words and any(word.startswith(_TAG_LISTING) for word in words):
                found.append(f"{where}:{node.lineno}: a git call lists the tags with `tag`")
    return found


def _scan(scripts: Path) -> list[str]:
    return [finding for path in _scanned(scripts) for finding in _findings(path, scripts)]


# ---------------------------------------------------------------------------
# Seeded files: each tag is put together here, at run time
# ---------------------------------------------------------------------------

_RELEASE = "v" + ".".join(["8", "1", "2"])
_PYTHON_REQUEST = "v" + ".".join(["3", "12", "1"])
_EARLIER = "v" + ".".join(["8", "0", "0"])
_THROWAWAY = "v" + ".".join(["4", "5", "6"])
_CANDIDATE = "v" + ".".join(["9", "0", "0"]) + "-rc.1"
_ALPHA = _EARLIER + "-alpha.0"

_GIT_HELPER = (
    "import subprocess\n\n\n"
    "def _git(cwd, *args):\n"
    '    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout\n\n\n'
)

_SEEDED = {
    "diff-in-a-test": ("tests/test_sample.py", _GIT_HELPER + f'def test_sample(tmp_path):\n    _git(tmp_path, "diff", "{_RELEASE}", "--", "a.txt")\n'),
    "show-in-a-kernel-script": (
        "sample_tool.py",
        f'import subprocess\n\nsubprocess.run(["git", "show", "{_RELEASE}:README.md"], check=False)\n',
    ),
    "tag-held-in-a-name": (
        "tests/test_sample.py",
        _GIT_HELPER + f'_BASELINE = "{_RELEASE}"\n\n\ndef test_sample(tmp_path):\n    _git(tmp_path, "diff", _BASELINE)\n',
    ),
    "range-in-a-library": ("lib/sample_lib.py", f'RANGE = ["git", "log", "{_EARLIER}..HEAD"]\n'),
    "tag-ref-in-a-hook": ("hooks/sample_hook.py", 'def ref(name):\n    return "refs/' + 'tags/" + name\n'),
    "latest-tag-looked-up": (
        "tests/test_sample.py",
        _GIT_HELPER + 'def test_sample(tmp_path):\n    _git(tmp_path, "describe", "--' + 'tags", "--abbrev=0")\n',
    ),
    "helper-beside-the-record-script": ("tests/other_record.py", f'TAG = "{_RELEASE}"\n'),
    "throwaway-tag": (
        "tests/test_sample.py",
        _GIT_HELPER
        + f'_TAG = "{_THROWAWAY}"\n\n\ndef test_sample(tmp_path):\n    _git(tmp_path, "tag", _TAG)\n'
        + '    _git(tmp_path, "diff", _TAG, "--", "a.txt")\n'
        + f'    _git(tmp_path, "tag", "{_EARLIER}")\n    _git(tmp_path, "log", "{_EARLIER}..HEAD")\n',
    ),
    "record-script": ("tests/baseline_record.py", f'TAG = "{_RELEASE}"\n'),
    "test-in-a-subfolder": (
        "tests/nested/test_sample.py",
        _GIT_HELPER + f'def test_sample(tmp_path):\n    _git(tmp_path, "diff", "{_RELEASE}", "--", "a.txt")\n',
    ),
    "range-ending-at-a-tag": ("lib/sample_lib.py", f'RANGE = ["git", "log", "HEAD..{_RELEASE}"]\n'),
    "symmetric-range-ending-at-a-tag": ("lib/sample_lib.py", f'RANGE = ["git", "diff", "main...{_RELEASE}"]\n'),
    "parent-of-a-tag": ("sample_tool.py", f'import subprocess\n\nsubprocess.run(["git", "diff", "{_RELEASE}^"], check=False)\n'),
    "ancestor-of-a-tag": ("sample_tool.py", f'import subprocess\n\nsubprocess.run(["git", "diff", "{_RELEASE}~2"], check=False)\n'),
    "reflog-of-a-tag": ("sample_tool.py", f'import subprocess\n\nsubprocess.run(["git", "show", "{_RELEASE}@{{1}}"], check=False)\n'),
    "latest-tagged-commit-listed": (
        "tests/test_sample.py",
        _GIT_HELPER + 'def test_sample(tmp_path):\n    _git(tmp_path, "rev-list", "--' + 'tags", "--max-count=1")\n',
    ),
    "release-candidate-tag": (
        "tests/test_sample.py",
        _GIT_HELPER + f'def test_sample(tmp_path):\n    _git(tmp_path, "diff", "{_CANDIDATE}", "--", "a.txt")\n',
    ),
    "range-from-an-alpha-tag": ("lib/sample_lib.py", f'RANGE = ["git", "log", "{_ALPHA}..HEAD"]\n'),
    "latest-tag-looked-up-by-describe-alone": (
        "tests/test_sample.py",
        _GIT_HELPER + 'def test_sample(tmp_path):\n    _git(tmp_path, "describe", "--abbrev=0")\n',
    ),
    "record-script-in-a-subfolder": ("tests/nested/baseline_record.py", f'TAG = "{_RELEASE}"\n'),
    "tags-listed-by-tag-list": (
        "tests/test_sample.py",
        _GIT_HELPER + 'def test_sample(tmp_path):\n    _git(tmp_path, "tag", "--list", "v*", "--sort=-v:refname")\n',
    ),
    "range-from-a-tag-in-an-f-string": (
        "tests/test_sample.py",
        _GIT_HELPER + 'VERSION = "8.1.2"\n\n\ndef test_sample(tmp_path):\n    _git(tmp_path, "log", f"v{VERSION}..HEAD")\n',
    ),
    "python-version-request-for-uv": (
        "tests/test_sample.py",
        "import subprocess\n\n\ndef test_sample(tmp_path):\n"
        f'    subprocess.run(["uv", "run", "--python", "{_PYTHON_REQUEST}", "sample.py"], cwd=tmp_path)\n',
    ),
    "release-named-in-a-message": ("sample_tool.py", f'MESSAGE = "UCG {_RELEASE}: the hooks are armed"\n'),
    "tag-ref-prefix-tested": (
        "hooks/sample_hook.py",
        'def is_tag(ref):\n    return ref.startswith("refs/' + 'tags/") or "refs/' + 'tags/" in ref\n',
    ),
    "release-tag-beside-a-throwaway-tag": (
        "tests/test_sample.py",
        _GIT_HELPER
        + f'_TAG = "{_THROWAWAY}"\n\n\ndef test_sample(tmp_path):\n    _git(tmp_path, "tag", _TAG)\n'
        + f'    _git(tmp_path, "diff", "{_RELEASE}", "--", "a.txt")\n',
    ),
}


def _layout(tmp_path: Path, seeded: str) -> Path:
    scripts = tmp_path / "scripts"
    for folder in ("hooks", "lib", "tests/fixtures"):
        (scripts / folder).mkdir(parents=True)
    (scripts / "kernel_sample.py").write_text('"""A kernel script that names no tag."""\n', encoding="utf-8")
    (scripts / "tests" / "fixtures" / "sample_fixture.py").write_text(f'TAG = "{_RELEASE}"\n', encoding="utf-8")
    relative, text = _SEEDED[seeded]
    (scripts / relative).parent.mkdir(parents=True, exist_ok=True)
    (scripts / relative).write_text(text, encoding="utf-8")
    return scripts


@pytest.mark.parametrize(
    ("seeded", "expect"),
    [
        pytest.param(None, None, id="real-tree"),
        pytest.param("throwaway-tag", None, id="throwaway-tag-made-by-the-test"),
        pytest.param("record-script", None, id="the-record-script-itself"),
        pytest.param("python-version-request-for-uv", None, id="version-request-in-another-programs-argument-list"),
        pytest.param("release-named-in-a-message", None, id="release-named-in-a-message"),
        pytest.param("tag-ref-prefix-tested", None, id="name-tested-against-the-tag-ref-prefix"),
        pytest.param("diff-in-a-test", "tests/test_sample.py", id="seeded-test-diffs-against-a-release-tag"),
        pytest.param("show-in-a-kernel-script", "sample_tool.py", id="seeded-kernel-script-shows-a-file-at-a-release-tag"),
        pytest.param("tag-held-in-a-name", "tests/test_sample.py", id="seeded-release-tag-held-in-a-name"),
        pytest.param("range-in-a-library", "lib/sample_lib.py", id="seeded-library-logs-a-range-from-a-release-tag"),
        pytest.param("tag-ref-in-a-hook", "hooks/sample_hook.py", id="seeded-hook-builds-a-tag-ref"),
        pytest.param("latest-tag-looked-up", "tests/test_sample.py", id="seeded-test-looks-up-the-latest-tag"),
        pytest.param(
            "latest-tag-looked-up-by-describe-alone", "tests/test_sample.py", id="seeded-test-looks-up-the-latest-tag-by-describe-alone"
        ),
        pytest.param("record-script-in-a-subfolder", "tests/nested/baseline_record.py", id="seeded-file-named-like-the-record-script-in-a-subfolder"),
        pytest.param("tags-listed-by-tag-list", "tests/test_sample.py", id="seeded-test-lists-the-tags"),
        pytest.param("range-from-a-tag-in-an-f-string", "tests/test_sample.py", id="seeded-test-logs-a-range-from-a-tag-in-an-f-string"),
        pytest.param("helper-beside-the-record-script", "tests/other_record.py", id="seeded-another-helper-beside-the-record-script"),
        pytest.param("test-in-a-subfolder", "tests/nested/test_sample.py", id="seeded-test-in-a-subfolder-diffs-against-a-release-tag"),
        pytest.param("range-ending-at-a-tag", "lib/sample_lib.py", id="seeded-library-logs-a-range-ending-at-a-release-tag"),
        pytest.param("symmetric-range-ending-at-a-tag", "lib/sample_lib.py", id="seeded-library-diffs-a-symmetric-range-ending-at-a-release-tag"),
        pytest.param("parent-of-a-tag", "sample_tool.py", id="seeded-kernel-script-diffs-against-the-parent-of-a-release-tag"),
        pytest.param("ancestor-of-a-tag", "sample_tool.py", id="seeded-kernel-script-diffs-against-an-ancestor-of-a-release-tag"),
        pytest.param("reflog-of-a-tag", "sample_tool.py", id="seeded-kernel-script-shows-a-reflog-entry-of-a-release-tag"),
        pytest.param("latest-tagged-commit-listed", "tests/test_sample.py", id="seeded-test-lists-the-latest-tagged-commit-without-describe"),
        pytest.param("release-candidate-tag", "tests/test_sample.py", id="seeded-test-diffs-against-a-release-candidate-tag"),
        pytest.param("range-from-an-alpha-tag", "lib/sample_lib.py", id="seeded-library-logs-a-range-from-an-alpha-tag"),
        pytest.param(
            "release-tag-beside-a-throwaway-tag",
            "tests/test_sample.py",
            id="seeded-test-diffs-against-a-release-tag-beside-its-throwaway-tag",
        ),
    ],
)
def test_no_other_file_names_a_tag(tmp_path, seeded, expect):
    scripts = _SCRIPTS if seeded is None else _layout(tmp_path, seeded)
    findings = _scan(scripts)
    if expect is None:
        assert findings == []
    else:
        assert findings, "the scan reported nothing on a seeded file"
        assert all(finding.startswith(expect) for finding in findings), findings
