#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""The Gate stage makes and removes its worktree through `gate_worktree.py` alone.

- `test_gate_uses_script`: `references/gate.md` holds the script's `add` call
  once, where the worktree is set up, and its `remove` call once, where it goes
  after the verdict; the rebuild after automate, the build folders' carry and a
  resume name the same two; and no command of the file makes, moves or removes a
  worktree through git, or deletes a folder. Each seeded case puts one such
  command back, or takes one of the script's calls out, and the check reports it.
- `test_calls_as_written_run`: the two calls, their placeholders filled in, run
  on a real repository: the worktree stands where the stage says it does, on the
  commit the call named, and is gone after the second.

Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_TESTS = _SCRIPTS / "tests"
_GATE = _SCRIPTS.parent / "references" / "gate.md"
_STORY = "61-1-sample-story"

_WHERE = "--project-root {project-root} --story <story_id>"
_IMPL = "--impl-artifacts {workflow.implementation_artifacts}"
_CALL = "`<start path> -I -S -B {skill-root}/scripts/gate_worktree.py "
_ADD = f"{_CALL}add {_WHERE} --commit <commit> {_IMPL}`"
_REMOVE = f"{_CALL}remove {_WHERE} {_IMPL}`"

# What each place of the stage says, by a name of the place.
_PLACES = {
    "the setup": f"create a worktree of the commit under assessment with {_ADD}",
    "the removal": f"Once the story's verdict is recorded, remove the worktree with {_REMOVE}",
    "a resume": (
        "a resume that finds a dead session's stale `.gate-worktree-<story_id>` makes no removal of its own, since `add` "
        "takes away one left there first"
    ),
    "the rebuild": (
        "remove it with the `gate_worktree.py remove` call, add it again with the `gate_worktree.py add` call at the "
        "commit under assessment"
    ),
    "the build folders' way out": "right before the rebuild's `gate_worktree.py remove`",
    "the build folders' way back": "right after every `gate_worktree.py add`",
}
# A git command that makes, moves or takes away a worktree: `git`, any options of its own, each with its value, one in
# quotes among them, then the subcommand. And a command that deletes a folder with all it holds.
_OPTIONS = r"""(?:\s+-{1,2}\S+(?:\s+(?:"[^"`]*"|'[^'`]*'|[^\s`"'-]\S*))?)*"""
_BY_HAND = re.compile(
    rf"\bgit{_OPTIONS}\s+worktree\s+(?:add|remove|prune|move|repair|lock|unlock)\b|\brm\s+(?:-\S+\s+)*-(?:\w*[rR]|-recursive)"
)


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _problems(text: str) -> list[str]:
    """Each place of the Gate stage `text` that does not go through the script, and each git command that does its
    work."""
    flat = _flat(text)
    problems = [f"{place} does not go through the script" for place, words in _PLACES.items() if flat.count(words) != 1]
    for name, call in (("add", _ADD), ("remove", _REMOVE)):
        if flat.count(call) != 1:
            problems.append(f"the {name} call stands {flat.count(call)} times")
    return problems + [f"a command by hand: {found}" for found in _BY_HAND.findall(flat)]


_SEEDED = {
    "seeded-setup-by-git": (_ADD, "`git worktree add <tmp-path> <commit>`"),
    "seeded-removal-by-git": (_REMOVE, "`git worktree remove --force <tmp-path>`"),
    "seeded-prune-beside-the-removal": (_REMOVE, _REMOVE + ", then `git worktree prune`"),
    "seeded-git-in-another-folder": (_REMOVE, _REMOVE + ", or `git -C {project-root} worktree remove <tmp-path>`"),
    "seeded-git-in-a-folder-whose-path-holds-a-space": (_REMOVE, _REMOVE + ', or `git -C "/sample folder" worktree remove <tmp-path>`'),
    "seeded-folder-deleted": (_REMOVE, _REMOVE + ", or `rm -rf <tmp-path>`"),
    "seeded-git-with-a-setting": (_ADD, _ADD + " (or `git -c core.hooksPath=/dev/null worktree add <tmp-path>`)"),
    "seeded-rebuild-by-git": ("add it again with the `gate_worktree.py add` call", "add it again with `git worktree add`"),
    "seeded-resume-by-hand": ("makes no removal of its own, since `add` takes away one left there first", "removes it by hand"),
    "seeded-second-setup": (_ADD, f"{_ADD}, then {_ADD}"),
}


@pytest.mark.parametrize("case", ["the-stage-as-it-is", *_SEEDED])
def test_gate_uses_script(case):
    text = _flat(_GATE.read_text(encoding="utf-8"))
    if case in _SEEDED:
        old, new = _SEEDED[case]
        assert text.count(old) == 1, f"gate.md no longer holds {old!r} once"
        assert _problems(text.replace(old, new)) != []
        return
    assert _problems(text) == []


def _ran(call: str, values: dict[str, str], repo: Path, env: dict) -> subprocess.CompletedProcess:
    """The call as the stage writes it, its placeholders filled from `values`, run in the repository."""
    for name, value in values.items():
        call = call.replace(name, value)
    assert not re.search(r"[<>{}]", call), call
    return subprocess.run(shlex.split(call.strip("`")), cwd=repo, env=env, capture_output=True, text=True, timeout=120)


def test_calls_as_written_run(tmp_path):
    if str(_TESTS) not in sys.path:
        sys.path.insert(0, str(_TESTS))
    import ucg_git

    text = _flat(_GATE.read_text(encoding="utf-8"))
    assert _ADD in text and _REMOVE in text
    repo = ucg_git.init(tmp_path / "sample-repository")
    (repo / "sample.txt").write_text("first\n", encoding="utf-8")
    commit = ucg_git.commit(repo, "First sample")
    (repo / "sample.txt").write_text("second\n", encoding="utf-8")
    ucg_git.commit(repo, "Second sample")
    impl = repo / "_bmad-output" / "implementation-artifacts"
    values = {
        "<start path>": sys.executable,
        "{skill-root}": str(_SCRIPTS.parent),
        "{project-root}": str(repo),
        "{workflow.implementation_artifacts}": str(impl),
        "<story_id>": _STORY,
        "<commit>": commit,
    }
    env = ucg_git.kernel_env(tmp_path / "home")
    worktree = impl / f".gate-worktree-{_STORY}"
    done = _ran(_ADD, values, repo, env)
    assert done.returncode == 0, done.stderr
    assert ucg_git.git(worktree, "rev-parse", "HEAD").strip() == commit
    done = _ran(_REMOVE, values, repo, env)
    assert done.returncode == 0, done.stderr
    assert not worktree.exists()
