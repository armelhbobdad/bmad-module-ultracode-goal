#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Prose contract for a story's deleted files before the step-2 sweep (issue #324).

Execute's step 2 marks a story's new files before each sweep, and said nothing
of the files the story deletes. Git goes on listing a deleted file until its
deletion is staged, so a check that walks `git ls-files` opened a path that was
gone and failed on it at every sweep before the commit.

- `test_step2_stages_the_storys_deletions`: the paragraph on the marks has each
  deletion staged before each sweep, in one call of its own beside the marks,
  from a status read with renames off. `in-a-repository` runs the read and the
  call the text gives on a real repository, where a new file repeats what a
  deleted one held.
- `test_step4_leaves_out_a_staged_deletion`: step 4 leaves such a path out of
  the story's add, and says why. `in-a-repository` runs the add the text gives
  on a real repository, and the one it forbids.

Each seeded case is the live text with a sentence taken out, moved or turned
round: the reading of the text must report it and, where the sentence steers a
command, so must the repository.

Stated limit: the text half is a presence proof over prose. It shows that the
instruction is in the file, not that a conductor obeys it.

Stdlib + pytest only.
"""

from __future__ import annotations

import re
import shlex
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
_EXECUTE = _TESTS.parents[1] / "references" / "execute.md"
_HEAD = "**Mark this story's new files intent-to-add before every sweep this step runs.**"
_MARKED = "Mark them in one call of its own, `git add -N -- <those paths>`, naming each file by its path."
_READ = "read `git status --porcelain --untracked-files=all`"
_RENAMES_OFF = "listed ` D` by that read with `--no-renames` added"
_STAGED = (
    f"Beside the marks, before each sweep, stage the deletion of each tracked file this story deletes, {_RENAMES_OFF} "
    "(with renames on, a deleted file whose content a marked new file repeats is listed as a rename), in one call of "
    "its own, `git add -- <those paths>`, naming each path, so a check that walks `git ls-files` meets no missing path."
)
_STEP_4_BEFORE = "or, for a mark on a path `HEAD` holds, delete `HEAD`'s file."
_LEFT_OUT = (
    "A path whose deletion step 2 staged, which status lists `D ` or no longer lists, is left out of the story's add, "
    "since git refuses a path that matches no file and then stages nothing of the call."
)


def _git_helper():
    if str(_TESTS) not in sys.path:
        sys.path.insert(0, str(_TESTS))
    import ucg_git

    return ucg_git


def _paragraph(text: str) -> str:
    """Step 2's paragraph on the marks."""
    start = text.index(_HEAD)
    return text[start : text.index("\n\n", start)]


def _step_4(text: str) -> str:
    start = text.index("\n4. **Commit at green**")
    return text[start : text.index("\n\n", start)]


def _repository(tmp_path: Path) -> Path:
    """A repository with a kept file, an edited one and a deleted one whose content a new file repeats."""
    helper = _git_helper()
    repo = helper.init(tmp_path / "sample-repository")
    for name in ("kept.txt", "edited.txt", "deleted.txt"):
        (repo / name).write_text(f"what {name} holds\n" * 8, encoding="utf-8")
    helper.commit(repo, "Sample baseline")
    (repo / "deleted.txt").rename(repo / "new.txt")
    (repo / "edited.txt").write_text("edited\n", encoding="utf-8")
    return repo


def _missing(repo: Path) -> list[str]:
    """What a check that walks git's list of files finds missing."""
    return [name for name in _git_helper().git(repo, "ls-files").splitlines() if not (repo / name).exists()]


# ---------------------------------------------------------------------------
# Step 2
# ---------------------------------------------------------------------------


def _step_2_problems(text: str) -> list[str]:
    paragraph = _paragraph(text)
    problems = [] if f"{_MARKED} {_STAGED} " in paragraph else ["the paragraph does not stage the story's deletions beside the marks"]
    if paragraph.count(_READ) != 1 or _RENAMES_OFF not in paragraph:
        problems.append("the read of the deletions keeps renames on")
    return problems


def _staged_as_the_text_says(text: str, repo: Path) -> list[str]:
    """Mark the new file, then read the deletions and stage them as step 2 of `text` says; what is wrong then."""
    helper, paragraph = _git_helper(), _paragraph(text)
    read = shlex.split(re.search(r"read `git (status [^`]+)`", paragraph)[1])
    if "with `--no-renames` added" in paragraph:
        read.append("--no-renames")
    helper.git(repo, "add", "-N", "--", "new.txt")
    listed = helper.git(repo, *read).splitlines()
    deletions = [line[3:] for line in listed if line.startswith(" D")]
    if re.search(r"stage the deletion of each tracked file.*`git add -- <those paths>`", paragraph) and deletions:
        helper.git(repo, "add", "--", *deletions)
    return [f"a check that walks git's files meets no {name}" for name in _missing(repo)]


def _moved_out(text: str) -> str:
    """The sentence in a paragraph of its own after the one on the marks."""
    without = text.replace(_STAGED + " ", "", 1)
    return without.replace(_paragraph(without), f"{_paragraph(without)}\n\n{_STAGED}", 1)


_STEP_2_SEEDED = {
    "seeded-sentence-removed": (lambda text: text.replace(_STAGED + " ", "", 1), "does not stage"),
    "seeded-sentence-moved-out-of-the-paragraph": (_moved_out, "does not stage"),
    "seeded-read-keeps-renames-on": (lambda text: text.replace(_RENAMES_OFF, "listed ` D` by that read", 1), "keeps renames on"),
}


@pytest.mark.parametrize("case", ["in-the-text", "in-a-repository", *_STEP_2_SEEDED])
def test_step2_stages_the_storys_deletions(case, tmp_path):
    live = _EXECUTE.read_text(encoding="utf-8")
    repo = _repository(tmp_path)
    if case == "in-the-text":
        assert _step_2_problems(live) == []
    elif case == "in-a-repository":
        assert _missing(repo) == ["deleted.txt"]
        assert _staged_as_the_text_says(live, repo) == []
        # Nothing of it is there to stage again before the next sweep, and the mark stands.
        assert _git_helper().git(repo, "status", "--porcelain", "--no-renames").splitlines() == ["D  deleted.txt", " M edited.txt", " A new.txt"]
    else:
        change, problem = _STEP_2_SEEDED[case]
        assert live.count(_STAGED) == 1
        seeded = change(live)
        assert seeded != live
        assert any(problem in found for found in _step_2_problems(seeded)), _step_2_problems(seeded)
        assert _staged_as_the_text_says(seeded, repo) == ["a check that walks git's files meets no deleted.txt"]


# ---------------------------------------------------------------------------
# Step 4
# ---------------------------------------------------------------------------


def _step_4_problems(text: str) -> list[str]:
    return [] if f"{_STEP_4_BEFORE} {_LEFT_OUT} " in _step_4(text) else ["step 4 does not leave a staged deletion out of the add"]


def _added_as_the_text_says(text: str, repo: Path) -> list[str]:
    """Stage the story's paths as step 4 of `text` says, the deletion staged before; what is wrong then."""
    helper, paths = _git_helper(), ["deleted.txt", "edited.txt", "new.txt"]
    helper.git(repo, "add", "--", "deleted.txt")
    if "whose deletion step 2 staged" in _step_4(text) and "is left out of the story's add" in _step_4(text):
        paths.remove("deleted.txt")
    done = helper.run(repo, "add", "--", *paths)
    staged = helper.git(repo, "diff", "--cached", "--name-only", "--no-renames").splitlines()
    problems = [] if done.returncode == 0 else [f"git refused the add: {done.stderr.strip()}"]
    return problems + [f"{name} is not staged" for name in ("deleted.txt", "edited.txt", "new.txt") if name not in staged]


_STEP_4_SEEDED = {"seeded-sentence-removed": lambda text: text.replace(" " + _LEFT_OUT, "", 1)}


@pytest.mark.parametrize("case", ["in-the-text", "in-a-repository", *_STEP_4_SEEDED])
def test_step4_leaves_out_a_staged_deletion(case, tmp_path):
    live = _EXECUTE.read_text(encoding="utf-8")
    repo = _repository(tmp_path)
    if case == "in-the-text":
        assert _step_4_problems(live) == []
    elif case == "in-a-repository":
        assert _added_as_the_text_says(live, repo) == []
    else:
        seeded = _STEP_4_SEEDED[case](live)
        assert seeded != live and _step_4_problems(live) == []
        assert _step_4_problems(seeded) != []
        refused, *unstaged = _added_as_the_text_says(seeded, repo)
        # A path that matches no file: git refuses the call and stages none of its other paths.
        assert "did not match any files" in refused and unstaged == ["edited.txt is not staged", "new.txt is not staged"]
