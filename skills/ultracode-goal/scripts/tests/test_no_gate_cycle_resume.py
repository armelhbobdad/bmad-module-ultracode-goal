#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Two resumes in a row on a story whose gate loop stopped with no gate cycle on record.

A story start that names the gate loop (`--fix-round gate`) stops where the story's gate-start record holds no gate
cycle after its latest counted fix round. The operator closes that stop, and the next resume makes a plain start: the
same call made again would find the same record and stop again, at every resume. `references/execute.md` says which of
the two the next resume makes, on a re-loop that ended its cycle before trace.

- `test_the_resume_after_the_close`: on a repository a launch pinned, a story with a counted review round and no
  gate-start entry; the first resume stops, its sidecar is closed, and the second resume makes the start the stage text
  gives it. The case whose id starts with `seeded` reads a copy of the text that orders the call at every resume: that
  second resume stops as the first did.

Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import importlib
import json
import re
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
_EXECUTE = _TESTS.parents[1] / "references" / "execute.md"
_STORY = "61-1-sample-story"
_GATE_ROUND = ("--fix-round", "gate")
# The case of the resume list the sentence stands in, up to the next one.
_CASE = re.compile(r"- \*\*A re-loop that ended its cycle before trace\.\*\*.*?(?=- \*\*An automate pass with no verdict after it\.\*\*)", re.S)
_CALL = "This resume makes that route's `--fix-round gate` call before the generalize step: a repeat of a counted call counts nothing."
_NO_CALL = re.compile(
    r"Two starts make no such call, each a plain start that goes on at the generalize step: [^.]*, and the next resume once "
    r"the operator has closed a stop that found no gate cycle on record \(`no-gate-cycle`\)"
)


def _next_resume(text: str) -> tuple[str, ...]:
    """The options the text gives the resume that follows the close: none, or those of the call it makes otherwise."""
    [case] = _CASE.findall(text)
    assert _CALL in case
    return () if _NO_CALL.search(case) else _GATE_ROUND


def _driven(fixture, tmp_path: Path):
    if str(_TESTS) not in sys.path:
        sys.path.insert(0, str(_TESTS))
    return importlib.import_module("launched_run")._Driven(fixture, tmp_path)


def _start(repository, *options: str) -> tuple[int, dict, str]:
    """The exit code of one story start with `options`, made in a session of its own, the manifest it printed and its
    standard error."""
    named = ("--project-root", str(repository.repo), "--impl-artifacts", str(repository.impl), "--assert-armed", "--story", _STORY)
    call = repository.call([str(repository.script.with_name("preflight_check.py")), *named, *options])
    done = repository.session(call).done
    return done.returncode, json.loads(done.stdout), done.stderr


def _entries(repository) -> list[dict]:
    """The story's story-start entries, the latest last."""
    lines = (repository.state_root / "tip" / f"{repository.segment}.jsonl").read_text(encoding="utf-8").splitlines()
    return [entry for entry in map(json.loads, lines) if entry["entry"] == "story-start" and entry["story"] == _STORY]


def _stops(repository, start: tuple[int, dict, str]) -> None:
    code, manifest, _ = start
    assert code == 1 and manifest["checks"]["story"]["route"] == "failed-round-limit", manifest
    assert "or close the stop in /ucg-resolve, then make a plain start to resume." in manifest["reasons"][-1]
    assert _entries(repository)[-1]["failed_round_stop"]["reason"] == "no-gate-cycle"


@pytest.mark.parametrize("case", ["the-stage-text", "seeded-the-call-at-every-resume"])
def test_the_resume_after_the_close(case, launch_repository, tmp_path):
    text = _EXECUTE.read_text(encoding="utf-8")
    if case.startswith("seeded"):
        text = _NO_CALL.sub("Sample words", text)
    repository = _driven(launch_repository, tmp_path)
    # A fix round the review step opened, then its fix on the Epic branch: a counted round, and no gate cycle on record.
    code, _, said = _start(repository, "--fix-round", "review")
    assert code == 0, said
    (repository.repo / "sample-fix.txt").write_text("sample fix\n", encoding="utf-8")
    git = importlib.import_module("ucg_git").git
    git(repository.repo, "add", "sample-fix.txt")
    git(repository.repo, "commit", "-q", "-m", "Sample fix")
    assert not (repository.state_root / "tip" / "gate-worktrees.jsonl").exists()

    _stops(repository, _start(repository, *_GATE_ROUND))
    sidecar = repository.impl / f"escalation-{_STORY}.json"
    sidecar.write_text(json.dumps({"kind": "failed-round-limit", "status": "open"}), encoding="utf-8")
    assert _start(repository)[1]["checks"]["story"]["route"] == "decision-pending"
    sidecar.unlink()

    second = _start(repository, *_next_resume(text))
    if case.startswith("seeded"):
        _stops(repository, second)
        return
    code, manifest, said = second
    assert code == 0 and manifest["checks"]["story"]["route"] != "failed-round-limit", said
    entry = _entries(repository)[-1]
    # The plain start stops for nothing and counts nothing: the review round alone stands.
    assert entry.get("failed_round_stop") is None
    assert (entry["failed_rounds"]["fix_round"], entry["failed_rounds"]["count"], entry["failed_rounds"]["counted"]) == (None, 1, False)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))
