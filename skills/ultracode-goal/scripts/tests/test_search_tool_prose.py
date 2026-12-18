#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests that each search the stage prose makes with the Grep tool also runs where a session has none.

A native build of Claude Code on Linux or macOS has no Grep tool, so each place
the stage prose searches with it says to use the Grep tool where the session has
one and otherwise a shell grep that makes the same search, in one form per
place:

- `execute.md`'s claim pass: `grep -riF --exclude-dir=.git`, case-insensitive
  and literal, leaving out the `.git` folder, whose index names every staged
  path;
- `gate.md`'s test-file check of the scoped backfill sweep:
  `grep -rF --exclude-dir=.git`, literal, the `.git` folder left out;
- the friction searches of `finalize.md` and `health-check.md`: `grep -nE`,
  since a plain `grep -n` reads their extended regex as a basic one and
  matches nothing, with no error.

`test_each_search_falls_back_to_a_shell_grep` checks each place, one parameter
each; that `health-check.md` no longer says to use the Grep tool rather than a
shell grep, nor that a shell grep is outside the headless allowlist; and that
the allowlist `customize.toml` ships still holds no `grep` or `rg` entry. Its
seeded cases, each a copy of a stage file or of `customize.toml` with one
violation, written to the test's temporary folder, are reported: the claim
pass naming the Grep tool alone, a friction search whose fallback has no
extended-regex mode, a second paragraph holding the claim pass's words with
the Grep tool alone, the health check's old ban put back in other words than
its own (the Grep tool used instead of `grep`, a shell grep never to be run,
`grep` off the allowlist, the allowlist holding no grep), and one case for
each other clause. Stdlib + pytest only.
"""

import re
import tomllib
from pathlib import Path

import pytest

_SKILL_ROOT = Path(__file__).resolve().parents[2]
_REFERENCES = _SKILL_ROOT / "references"
_CUSTOMIZE = _SKILL_ROOT / "customize.toml"

# The words each place says its search runs with.
_EITHER = "the Grep tool where the session has one and otherwise a shell grep that makes the same search"

# Each place: its stage file, words that find the paragraph or list item holding its search, and its shell grep.
_PLACES = {
    "execute-claim-pass": ("execute.md", '"owed by"', "grep -riF --exclude-dir=.git"),
    "gate-test-file-check": ("gate.md", "mentions its name", "grep -rF --exclude-dir=.git"),
    "finalize-friction-search": ("finalize.md", "`friction:` entries after the last marker", "grep -nE"),
    "health-check-friction-search": ("health-check.md", "First read the `friction:` entries", "grep -nE"),
}

# The sentence the health check no longer holds, and each of its two halves.
_BAN = "Use the Grep tool, not a shell grep: it reads a log too large to Read, and a shell grep is outside the headless allowlist."
_BAN_WORDS = ("not a shell grep", "a shell grep is outside the headless allowlist")
# The same two halves in other words: the Grep tool said to be used rather than a shell grep, or a shell grep said not
# to be run; and a shell grep said to be off the allowlist, or the allowlist said to hold none.
_SHELL_GREP = r"(?:shell grep|`(?:grep|rg)\b[^`]*`|\b(?:grep|rg)\b(?! tool))"
_BAN_FORMS = (
    re.compile(
        r"\bGrep tool\b[^.]{0,80}?\b(?:not|rather than|instead of|never|over|in place of)\s+(?:an?\s+|the\s+)?"
        + _SHELL_GREP
    ),
    re.compile(r"\b(?:[Nn]ever|[Dd]o not|[Dd]on't|[Aa]void)\s+(?:using\s+|use\s+|run(?:ning)?\s+)?(?:an?\s+|the\s+)?" + _SHELL_GREP),
    re.compile(
        _SHELL_GREP + r"[^.]{0,40}?(?:\b(?:outside|not (?:on|in)|off|missing from|absent from|left out of)\b[^.]{0,30}?"
        r"\ballow ?list|\bnot allow ?listed\b)"
    ),
    re.compile(r"\ballow ?list\b[^.]{0,40}?\b(?:holds|has|lists|includes|allows)\s+no\s+(?:an?\s+)?" + _SHELL_GREP),
)

_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s")


def _units(text: str) -> list[str]:
    """Each paragraph of a Markdown text, and each item of a list on its own, on one line."""
    units = []
    for block in re.split(r"\n\s*\n", text):
        current: list[str] = []
        for line in block.split("\n"):
            if _ITEM.match(line) and current:
                units.append(" ".join(" ".join(current).split()))
                current = []
            current.append(line)
        if current:
            units.append(" ".join(" ".join(current).split()))
    return units


def _greps(unit: str) -> list[str]:
    """The inline code spans of a unit that run a shell grep."""
    return [span.strip() for span in re.findall(r"`([^`]+)`", unit) if span.split()[:1] == ["grep"]]


def _search_problems(text: str, anchor: str, form: str) -> list[str]:
    """What the search of the place `anchor` finds lacks: the Grep tool with a shell grep beside it, in `form`."""
    units = [unit for unit in _units(text) if anchor in unit]
    if len(units) != 1:
        return [f"{len(units)} paragraphs hold {anchor!r}"]
    unit = units[0]
    problems = []
    if _EITHER not in unit:
        problems.append("the search names no shell grep beside the Grep tool")
    greps = _greps(unit)
    if not greps:
        problems.append("the search shows no shell grep")
    problems += [f"a shell grep in another form than `{form}`: `{grep}`" for grep in greps
                 if grep != form and not grep.startswith(form + " ")]
    return problems


def _ban_problems(text: str) -> list[str]:
    flat = " ".join(text.split())
    problems = [f"the health check still says {words!r}" for words in _BAN_WORDS if words in flat]
    for sentence in re.split(r"(?<=[.!?:])\s+", flat):
        if any(form.search(sentence) for form in _BAN_FORMS):
            problems.append(f"the health check bans a shell grep in other words: {sentence[:200]!r}")
    return problems


def _allowlist_problems(text: str) -> list[str]:
    commands = tomllib.loads(text)["workflow"]["allowlist_commands"]
    assert "git status" in commands, commands
    return [f"the allowlist holds {command!r}" for command in commands if command.split()[:1] in (["grep"], ["rg"])]


def _stage_copy(tmp_path: Path, name: str, old: str, new: str) -> Path:
    """A copy of the stage file `name` in the test's temporary folder, with its one `old` replaced by `new`."""
    text = (_REFERENCES / name).read_text(encoding="utf-8")
    assert text.count(old) == 1, old
    path = tmp_path / name
    path.write_text(text.replace(old, new), encoding="utf-8")
    return path


def _stage_with_paragraph(tmp_path: Path, name: str, paragraph: str) -> Path:
    """A copy of the stage file `name` in the test's temporary folder, with `paragraph` added at its end."""
    text = (_REFERENCES / name).read_text(encoding="utf-8")
    path = tmp_path / name
    path.write_text(text.rstrip("\n") + "\n\n" + paragraph + "\n", encoding="utf-8")
    return path


def _allowlist_copy(tmp_path: Path, entry: str) -> Path:
    """A copy of `customize.toml` in the test's temporary folder whose allowlist also holds `entry`."""
    text = _CUSTOMIZE.read_text(encoding="utf-8")
    old = 'allowlist_commands = ["git status", '
    assert text.count(old) == 1
    path = tmp_path / "customize.toml"
    path.write_text(text.replace(old, f'allowlist_commands = ["{entry}", "git status", '), encoding="utf-8")
    return path


# Each seeded case: the check it runs, and how it builds its copy in the temporary folder.
_SEEDS = {
    "seeded-the-claim-pass-names-the-grep-tool-alone": (
        "execute-claim-pass",
        lambda tmp: _stage_copy(tmp, "execute.md", _EITHER + " (`grep -riF --exclude-dir=.git`)", "the Grep tool"),
    ),
    "seeded-a-second-claim-pass-search-with-the-grep-tool-alone": (
        "execute-claim-pass",
        lambda tmp: _stage_with_paragraph(tmp, "execute.md", 'Search the run folder for "owed by" with the Grep tool.'),
    ),
    "seeded-a-health-check-fallback-with-no-extended-regex": (
        "health-check-friction-search",
        lambda tmp: _stage_copy(tmp, "health-check.md", "`grep -nE`", "`grep -n`"),
    ),
    "seeded-a-finalize-fallback-with-no-extended-regex": (
        "finalize-friction-search",
        lambda tmp: _stage_copy(tmp, "finalize.md", "`grep -nE`", "`grep -n`"),
    ),
    "seeded-a-case-sensitive-claim-pass-search": (
        "execute-claim-pass",
        lambda tmp: _stage_copy(tmp, "execute.md", "`grep -riF --exclude-dir=.git`", "`grep -rF --exclude-dir=.git`"),
    ),
    "seeded-a-claim-pass-search-that-reads-a-pattern": (
        "execute-claim-pass",
        lambda tmp: _stage_copy(tmp, "execute.md", "`grep -riF --exclude-dir=.git`", "`grep -ri --exclude-dir=.git`"),
    ),
    "seeded-a-test-file-check-that-reads-the-git-folder": (
        "gate-test-file-check",
        lambda tmp: _stage_copy(tmp, "gate.md", "`grep -rF --exclude-dir=.git`", "`grep -rF`"),
    ),
    "seeded-a-test-file-check-with-no-shell-grep-shown": (
        "gate-test-file-check",
        lambda tmp: _stage_copy(tmp, "gate.md", " (`grep -rF --exclude-dir=.git`)", ""),
    ),
    "seeded-a-search-with-no-word-on-a-session-without-the-tool": (
        "health-check-friction-search",
        lambda tmp: _stage_copy(tmp, "health-check.md", _EITHER, "the Grep tool or a shell grep"),
    ),
    "seeded-the-ban-on-a-shell-grep-put-back": (
        "health-check-ban",
        lambda tmp: _stage_copy(tmp, "health-check.md", "## 3. Fingerprint", _BAN + "\n\n## 3. Fingerprint"),
    ),
    "seeded-the-grep-tool-said-to-be-used-rather-than-a-shell-grep": (
        "health-check-ban",
        lambda tmp: _stage_copy(
            tmp, "health-check.md", "## 3. Fingerprint", "Use the Grep tool, not a shell grep.\n\n## 3. Fingerprint"
        ),
    ),
    "seeded-a-shell-grep-said-to-be-outside-the-allowlist": (
        "health-check-ban",
        lambda tmp: _stage_copy(
            tmp, "health-check.md", "## 3. Fingerprint",
            "Note that a shell grep is outside the headless allowlist.\n\n## 3. Fingerprint",
        ),
    ),
    "seeded-the-grep-tool-said-to-be-used-instead-of-grep": (
        "health-check-ban",
        lambda tmp: _stage_copy(
            tmp, "health-check.md", "## 3. Fingerprint", "Search with the Grep tool instead of `grep`.\n\n## 3. Fingerprint"
        ),
    ),
    "seeded-a-shell-grep-said-never-to-be-run": (
        "health-check-ban",
        lambda tmp: _stage_copy(
            tmp, "health-check.md", "## 3. Fingerprint", "Never run a shell grep on the log.\n\n## 3. Fingerprint"
        ),
    ),
    "seeded-grep-said-to-be-off-the-allowlist-in-other-words": (
        "health-check-ban",
        lambda tmp: _stage_copy(
            tmp, "health-check.md", "## 3. Fingerprint", "`grep` is not on the headless allowlist.\n\n## 3. Fingerprint"
        ),
    ),
    "seeded-the-allowlist-said-to-hold-no-grep": (
        "health-check-ban",
        lambda tmp: _stage_copy(
            tmp, "health-check.md", "## 3. Fingerprint", "The headless allowlist holds no grep.\n\n## 3. Fingerprint"
        ),
    ),
    "seeded-an-allowlist-with-a-grep-entry": ("allowlist", lambda tmp: _allowlist_copy(tmp, "grep -n")),
    "seeded-an-allowlist-with-an-rg-entry": ("allowlist", lambda tmp: _allowlist_copy(tmp, "rg")),
}


def _problems(check: str, path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    if check == "health-check-ban":
        return _ban_problems(text)
    if check == "allowlist":
        return _allowlist_problems(text)
    _, anchor, form = _PLACES[check]
    return _search_problems(text, anchor, form)


@pytest.mark.parametrize("case", [*_PLACES, "health-check-ban", "allowlist", *_SEEDS])
def test_each_search_falls_back_to_a_shell_grep(case, tmp_path):
    if case in _SEEDS:
        check, build = _SEEDS[case]
        assert _problems(check, build(tmp_path)), case
        return
    if case == "health-check-ban":
        path = _REFERENCES / "health-check.md"
    elif case == "allowlist":
        path = _CUSTOMIZE
    else:
        path = _REFERENCES / _PLACES[case][0]
    assert _problems(case, path) == []
