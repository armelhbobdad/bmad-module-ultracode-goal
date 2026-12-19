#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""A flat `gate-decision.json` whose `target` names another story is no decision for the story asked about.

TEA writes its gate decision under one fixed name, and the gate reads a trace
folder that names no file for a story as one story's own. A decision left there
by the story before was taken for whatever story was asked about, so a story
that never reached its gate read `advance`. The file's `target` says whose it
is.

- `test_another_storys_flat_decision`: a target that names another story, or a
  story where an Epic is asked about, gives
  NOT_EVALUATED, with a reason that names that story, whether the file is found
  by its name or through the story's own trace report, and whatever a flat
  summary beside it holds; the gate trail shows no status for that story.
- `test_a_flat_decision_read_as_before`: the story's own id, with another
  separator or with a title on one side only; an Epic's own number before a title
  that opens with a number; a target of another type, with no
  id, or with an id that is no story id; no target; and no story asked about.
- `test_a_decision_named_for_the_story`: in a file named for the story the name
  decides, as it did.

Every id and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_STORY = "61-2-sample-story"


def _script(name: str):
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    return importlib.import_module(name)


def _decision(target: object = None, status: str = "PASS") -> str:
    held = {"schema_version": "0.1.0", "gate_status": status, "p0_status": "MET", "p1_status": "MET", "overall_status": "MET"}
    return json.dumps(held if target is None else dict(held, target=target))


def _target(story: object, kind: str = "story") -> dict:
    return {"type": kind, "id": story, "label": "sample"}


def _gated(trace: Path, story: str | None = _STORY) -> dict:
    return _script("gate_eval").evaluate(argparse.Namespace(trace_output=trace, story=story, profile="light"))


# The story asked about, and the one the target names.
_ANOTHERS = {
    "the-story-before": (_STORY, "61-1-sample-story"),
    "its-number-alone": (_STORY, "61-1"),
    "with-other-separators": (_STORY, "61.1"),
    "of-another-epic": (_STORY, "62-2-sample-story"),
    "a-child-story-of-a-letter": (_STORY, "61-2a"),
    "a-story-of-the-epic-asked-about": ("61", "61-2-sample-story"),
}


@pytest.mark.parametrize("found", ["by-its-name", "by-the-hint-of-the-storys-report", "beside-a-flat-summary"])
@pytest.mark.parametrize("named", list(_ANOTHERS))
def test_another_storys_flat_decision(named, found, tmp_path):
    asked, another = _ANOTHERS[named]
    (tmp_path / "gate-decision.json").write_text(_decision(_target(another)), encoding="utf-8")
    if found == "by-the-hint-of-the-storys-report":
        report = "---\nworkflowType: testarch-trace\ngateDecisionFile: gate-decision.json\n---\n"
        (tmp_path / f"trace-{asked}.md").write_text(report, encoding="utf-8")
    elif found == "beside-a-flat-summary":
        (tmp_path / "e2e-trace-summary.json").write_text(json.dumps({"gate_status": "PASS"}), encoding="utf-8")
    told = _gated(tmp_path, asked)
    assert (told["gate_status"], told["verdict"]) == ("NOT_EVALUATED", "escalate"), told
    assert any("gate-decision.json" in reason and repr(another) in reason for reason in told["reasons"]), told
    assert not any("gate read from" in reason for reason in told["reasons"]), told
    assert _script("gate_trail").gate_status_for(tmp_path, asked) == (None, None)


_AS_BEFORE = {
    "its-own-id": (_STORY, _target(_STORY)),
    "its-own-id-with-other-separators": (_STORY, _target("61.2_sample.story")),
    "its-own-number-alone": (_STORY, _target("61-2")),
    "its-own-title-in-the-target-alone": ("61-2", _target(_STORY)),
    "its-own-number-with-another-title": (_STORY, _target("61-2-sample-title")),
    "an-epic-of-another-number": (_STORY, _target("62", "epic")),
    "an-epic-that-is-the-one-asked-about": ("61", _target("61", "epic")),
    "a-title-that-opens-with-a-number": ("61", _target("61-2fa-sample-login")),
    "no-id": (_STORY, _target(None)),
    "an-id-that-is-no-text": (_STORY, _target(61.1)),
    "an-id-that-is-a-sentence": (_STORY, _target("61-1 and 61-2")),
    "an-id-that-starts-with-no-digit": (_STORY, _target("sample-61-1")),
    "a-target-that-is-no-object": (_STORY, "61-1"),
    "no-target": (_STORY, None),
    "no-story-asked-about": (None, _target("61-1")),
}


@pytest.mark.parametrize("case", list(_AS_BEFORE))
def test_a_flat_decision_read_as_before(case, tmp_path):
    story, target = _AS_BEFORE[case]
    (tmp_path / "gate-decision.json").write_text(_decision(target), encoding="utf-8")
    told = _gated(tmp_path, story)
    assert (told["gate_status"], told["verdict"]) == ("PASS", "advance"), told
    if story is not None:
        assert _script("gate_trail").gate_status_for(tmp_path, story) == ("PASS", "gate-decision.json")


def test_a_decision_named_for_the_story(tmp_path):
    (tmp_path / f"gate-decision-{_STORY}.json").write_text(_decision(_target("61-1")), encoding="utf-8")
    told = _gated(tmp_path)
    assert (told["gate_status"], told["verdict"]) == ("PASS", "advance"), told
    assert _script("gate_trail").gate_status_for(tmp_path, _STORY) == ("PASS", f"gate-decision-{_STORY}.json")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, *sys.argv[1:]]))
