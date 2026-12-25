#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the gh allow rules of release 8.0.0 that `preflight_check.py` lists in its default mode.

8.0.0 asked for an allow rule for each of four gh commands. The report lists each
one the local settings file still holds, as it stands there, and blocks nothing
for it. It holds one list for each local settings file Claude Code reads: one here,
where no folder is a linked worktree; `test_worktree_settings_file.py` holds the two
of one.

- `test_lists_leftover_rules`: each of the four commands in each spelling of a
  rule that lets it run, in the report the script prints before a segment
  launch; the rules that let something else run, beside one of the four.
- `test_leaves_out_the_rules_of_the_allowlist`: a rule UCG's arming wrote for an
  entry of `allowlist_commands` is no leftover.
- `test_leftover_rules_block_nothing`: the report is the same with them, but for
  the list.
- `test_only_the_allow_list_is_read`: a rule under another key is none of them.
- `test_a_settings_file_that_holds_no_list`: an absent file and one with no list
  hold none; `test_a_settings_file_that_does_not_read`: each other state is
  named, never read as a file that holds none.

What the listing adds to the kernel is read inside the tests alone. Every name
and value is invented, but for the four commands.

Stdlib + pytest only.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

import summary_records

_SCRIPTS = Path(__file__).resolve().parents[1]
_SETTINGS = ".claude/settings.local.json"
_CHECK = "leftover_gh_rules"
_COMMANDS = ("gh auth status", "gh issue list", "gh label create", "gh issue create")
# Each spelling of a rule that lets the command run: what follows it in the brackets.
_SPELLINGS = {
    "with-any-words-after-a-colon": ":*",
    "word-for-word": "",
    "with-any-words-after-a-space": " *",
    "with-an-option-first": " --repo OWNER/REPO:*",
    "with-any-text-after-it": "*",
    "after-a-tab": "\t--limit 61",
    "after-a-line-break": "\n--limit 61",
    "with-a-line-break-further-on": " --limit 61\n--json title",
}
# Rules that let another command run, or run nothing of a shell.
_OTHERS = (
    "Bash(gh:*)",
    "Bash(gh issue:*)",
    "Bash(gh issue view:*)",
    "Bash(gh auth statusx:*)",
    "Bash(gh issue list-sample:*)",
    "Bash(gh  issue list:*)",
    "Bash( gh issue list:*)",
    "Bash(GH issue list:*)",
    "Bash(sample gh label create:*)",
    "Bash(gh label create:*",
    "Bash(gh label create:*) ",
    "Read(gh issue create:*)",
    "SampleBash(gh issue create:*)",
    "Bash",
    "gh issue create",
)


@pytest.fixture
def preflight(monkeypatch):
    """`preflight_check.py`, loaded as a module, with a Claude Code version of its own."""
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    spec = importlib.util.spec_from_file_location("ucg_preflight_of_the_gh_rules", _SCRIPTS / "preflight_check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "_cc_version", lambda: ("2.1.327", (2, 1, 327)))
    return module


def _report(preflight, project: Path) -> dict:
    """The default mode's report on the folder `project`."""
    return preflight.build_report(
        project_root=project,
        epic="61",
        tea_config=project / "_bmad" / "tea" / "config.yaml",
        impl_artifacts=project / "_bmad-output" / "implementation-artifacts",
        protected_branches=("main",),
    )


def _holds(project: Path, settings: object) -> Path:
    """The local settings file of `project`, holding `settings` as JSON, or as it is where it is text or bytes."""
    path = project / _SETTINGS
    path.parent.mkdir(parents=True, exist_ok=True)
    data = settings if isinstance(settings, bytes) else (settings if isinstance(settings, str) else json.dumps(settings)).encode("utf-8")
    path.write_bytes(data)
    return path


def _of_its_one_file(report: dict) -> dict:
    """What the report lists of the one local settings file a checkout that is no linked worktree has."""
    [listed] = report["checks"][_CHECK]
    return listed


def _allow(*rules: object) -> dict:
    return {"permissions": {"allow": list(rules)}}


# What the report lists of the four rules the file held before each launch and one a person saved, by what the allowlist of
# the run values names: the launch's arming writes, and the next one would write again, each rule of an entry.
_LISTED_BESIDE = {
    "no-entry": ([], [f"Bash({command}:*)" for command in _COMMANDS]),
    "one-entry": (["gh issue list"], [f"Bash({command}:*)" for command in _COMMANDS if command != "gh issue list"]),
    "each-command": (list(_COMMANDS), []),
    "an-entry-with-more-words": (["gh issue list --repo OWNER/REPO"], [f"Bash({command}:*)" for command in _COMMANDS]),
}


@pytest.mark.parametrize("case", list(_LISTED_BESIDE))
def test_leaves_out_the_rules_of_the_allowlist(case, launch_repository):
    """At the launch that is given the entries, and at the preflights after it, which read them on record."""
    fixture = launch_repository
    entries, listed = _LISTED_BESIDE[case]
    persons = "Bash(gh issue create --title sample:*)"
    path = _holds(fixture.repo, _allow(*(f"Bash({command}:*)" for command in _COMMANDS), persons))
    for args in (("--workflow-values", json.dumps({"allowlist_commands": entries})), ()):
        done = fixture.run(args=args)
        assert (done.returncode, done.stderr) == (0, "")
        assert _of_its_one_file(json.loads(done.stdout)) == {"path": str(path), "rules": [*listed, persons], "unread": None}


@pytest.mark.parametrize("command", _COMMANDS, ids=[command.replace(" ", "-") for command in _COMMANDS])
def test_lists_leftover_rules(command, launch_repository):
    fixture = launch_repository
    held = [f"Bash({command}{more})" for more in _SPELLINGS.values()]
    # Among rules that let something else run, and in the order the file holds them.
    path = _holds(fixture.repo, _allow(_OTHERS[0], *held, *_OTHERS[1:]))
    done = fixture.run()
    assert (done.returncode, done.stderr) == (0, "")
    report = json.loads(done.stdout)
    assert _CHECK in report["checks"], "the report lists no gh rule"
    assert _of_its_one_file(report) == {"path": str(path), "rules": held, "unread": None}
    # Listed and left there: the launch arms its hooks beside them, and takes none away.
    allow = json.loads(path.read_text(encoding="utf-8"))["permissions"]["allow"]
    assert allow[: len(held) + len(_OTHERS)] == [_OTHERS[0], *held, *_OTHERS[1:]]


def test_each_of_the_four_is_listed_beside_the_others(preflight, tmp_path):
    rules = [f"Bash({command}:*)" for command in reversed(_COMMANDS)]
    path = _holds(tmp_path, _allow(*rules, *_OTHERS))
    assert _of_its_one_file(_report(preflight, tmp_path)) == {"path": str(path), "rules": rules, "unread": None}


@pytest.mark.parametrize("rule", _OTHERS)
def test_a_rule_for_something_else_is_not_listed(rule, preflight, tmp_path):
    real = "Bash(gh issue create:*)"
    _holds(tmp_path, _allow(rule, real))
    assert _of_its_one_file(_report(preflight, tmp_path))["rules"] == [real]


def test_leftover_rules_block_nothing(preflight, tmp_path):
    _holds(tmp_path, _allow())
    without = _report(preflight, tmp_path)
    assert _of_its_one_file(without)["rules"] == [] and without["checks"].pop(_CHECK)
    _holds(tmp_path, _allow(*(f"Bash({command}:*)" for command in _COMMANDS)))
    beside = _report(preflight, tmp_path)
    assert len(_of_its_one_file(beside)["rules"]) == 4 and beside["checks"].pop(_CHECK)
    # No blocker, no question of the budget, and the same verdict.
    assert beside == without


def test_only_the_allow_list_is_read(preflight, tmp_path):
    rules = [f"Bash({command}:*)" for command in _COMMANDS]
    _holds(tmp_path, {"permissions": {"deny": rules, "ask": rules, "allow": ["Bash(sample-tool:*)"]}, "allow": rules})
    assert _of_its_one_file(_report(preflight, tmp_path))["rules"] == []


@pytest.mark.parametrize("content", [None, {}, {"permissions": {}}, _allow()], ids=["absent", "no-permissions", "no-allow", "an-empty-list"])
def test_a_settings_file_that_holds_no_list(content, preflight, tmp_path):
    if content is not None:
        _holds(tmp_path, content)
    assert _of_its_one_file(_report(preflight, tmp_path)) == {"path": str(tmp_path / _SETTINGS), "rules": [], "unread": None}


# Each state that is not known, with the words that say it.
_UNREAD = {
    "a-pipe": (None, "it is no regular file"),
    "no-json": ("{", "it holds no JSON UCG reads"),
    "no-json-object": ([], "it holds no JSON object"),
    "an-allow-that-is-no-list": ({"permissions": {"allow": "Bash(gh auth status:*)"}}, "its permissions.allow is no list"),
    "an-entry-that-is-no-text": (_allow("Bash(gh auth status:*)", 61), "its permissions.allow holds an entry that is no text"),
}


@pytest.mark.parametrize("case", list(_UNREAD))
def test_a_settings_file_that_does_not_read(case, preflight, tmp_path):
    content, words = _UNREAD[case]
    path = _holds(tmp_path, "" if content is None else content)
    if content is None:
        path.unlink()
        os.mkfifo(path)
    with summary_records.within(60):
        report = _report(preflight, tmp_path)
    assert _of_its_one_file(report) == {"path": str(path), "rules": None, "unread": f"{path}: {words}"}
    # No blocker comes of it either: those are the ones of a folder with no settings file at all.
    path.unlink()
    assert report["blockers"] == _report(preflight, tmp_path)["blockers"]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
