#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests that an edit the claim pass makes is tested again before the commit.

The claim pass of `execute.md` step 4 checks the record's claims between the
staging call and the commit call, and may correct a file of the commit as it
goes. Step 2's sweep ran before that edit, so the tests-ran marker it wrote
describes a tree the commit no longer holds. Before the sentence that
re-stages every file the pass edited, the pass says that when it edits a file
of the commit other than the story record, the tests that read that file, or
step 2's sweep, run again before the commit call, and the tests-ran marker is
written fresh from that run: its `baseline=` line copied as step 5 copies it,
its `scope=` and `packages=` lines as step 2's marker had them, the re-run of
the edited file's readers adding to that sweep.

`test_an_edit_the_claim_pass_makes_is_tested_before_the_commit` reads the
claim pass for that sentence and each of its clauses, before the re-staging
sentence. Its seeded cases, each a copy of `execute.md` written to the test's
temporary folder, are reported: the pass without that sentence, a sentence that
writes no fresh marker, a fresh marker that does not keep step 2's `scope=`
line, one case for each other clause, the sentence after the re-staging one,
and a second sentence on such an edit. Stdlib + pytest only.
"""

import re
from pathlib import Path

import pytest

_EXECUTE = Path(__file__).resolve().parents[2] / "references" / "execute.md"

# The claim pass's sentence that re-stages what it edited, which the new sentence comes before.
_RESTAGE = "Re-stage every file this pass edited, in its own `git add` call"
# The words that find the new sentence, and each of its clauses.
_FINDS = "a file of the commit other than the story record"
_CLAUSES = (
    _FINDS,
    "the tests that read that file, or step 2's sweep, run again before the commit call",
    "the tests-ran marker is written fresh from that run",
    "its `baseline=` line copied as step 5 copies it",
    "its `scope=` and `packages=` lines as step 2's marker had them",
    "the re-run of the edited file's readers adding to that sweep",
)


def _claim_pass(text: str) -> str:
    """The paragraph of `execute.md` that holds the claim pass, on one line."""
    paragraphs = [" ".join(block.split()) for block in re.split(r"\n\s*\n", text) if _RESTAGE in " ".join(block.split())]
    assert len(paragraphs) == 1, len(paragraphs)
    return paragraphs[0]


def _problems(text: str) -> list[str]:
    """What the claim pass lacks of the sentence that has its edits tested again before the commit."""
    claim_pass = _claim_pass(text)
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z`\"(])", claim_pass)
    found = [sentence for sentence in sentences if _FINDS in sentence]
    if len(found) != 1:
        return [f"{len(found)} sentences say what the pass does when it edits a file of the commit"]
    sentence = found[0]
    problems = [f"missing: {clause}" for clause in _CLAUSES if clause not in sentence]
    if claim_pass.index(sentence) > claim_pass.index(_RESTAGE):
        problems.append("the sentence comes after the one that re-stages the edited files")
    return problems


def _sentence(text: str) -> str:
    """The sentence of the claim pass that holds `_FINDS`, as `execute.md` writes it."""
    line = next(line for line in text.splitlines() if _RESTAGE in line)
    start = line.rindex(". ", 0, line.index(_FINDS)) + 2
    end = line.index(". ", line.index(_FINDS)) + 1
    return line[start:end]


def _with(text: str, old: str, new: str) -> str:
    """`text` with the one `old` of the claim pass's new sentence replaced by `new`."""
    sentence = _sentence(text)
    assert sentence.count(old) == 1, old
    return text.replace(sentence, sentence.replace(old, new), 1)


def _without_the_sentence(text: str) -> str:
    sentence = _sentence(text)
    assert text.count(sentence + " ") == 1
    return text.replace(sentence + " ", "", 1)


def _after_the_restaging(text: str) -> str:
    sentence = _sentence(text)
    rest = _without_the_sentence(text)
    restage = rest.index(_RESTAGE)
    end = rest.index(". ", restage) + 2
    return rest[:end] + sentence + " " + rest[end:]


_SEEDS = {
    "seeded-the-pass-without-the-sentence": _without_the_sentence,
    "seeded-a-sentence-that-writes-no-fresh-marker": lambda t: _with(
        t, "the tests-ran marker is written fresh from that run", "step 2's tests-ran marker is kept"
    ),
    "seeded-a-fresh-marker-that-drops-step-2s-scope-line": lambda t: _with(
        t, "its `scope=` and `packages=` lines as step 2's marker had them", "its `packages=` line as that run had it"
    ),
    "seeded-an-edit-of-the-story-record-retested-too": lambda t: _with(
        t, "a file of the commit other than the story record", "a file of the commit"
    ),
    "seeded-no-re-run-before-the-commit-call": lambda t: _with(
        t, "run again before the commit call", "run again after the commit"
    ),
    "seeded-a-baseline-line-derived-anew": lambda t: _with(
        t, "its `baseline=` line copied as step 5 copies it", "its `baseline=` line from `git rev-parse HEAD`"
    ),
    "seeded-the-readers-re-run-in-place-of-the-sweep": lambda t: _with(
        t, "adding to that sweep", "standing in for that sweep"
    ),
    "seeded-the-sentence-after-the-re-staging": _after_the_restaging,
    "seeded-a-second-sentence-on-an-edit-of-the-commit": lambda t: t.replace(
        _sentence(t), _sentence(t) + " When this pass edits " + _FINDS + ", the commit goes ahead.", 1
    ),
}


@pytest.mark.parametrize("case", ["execute-claim-pass", *_SEEDS])
def test_an_edit_the_claim_pass_makes_is_tested_before_the_commit(case, tmp_path):
    text = _EXECUTE.read_text(encoding="utf-8")
    if case in _SEEDS:
        copy = tmp_path / "execute.md"
        copy.write_text(_SEEDS[case](text), encoding="utf-8")
        assert _problems(copy.read_text(encoding="utf-8")), case
        return
    assert _problems(text) == []
