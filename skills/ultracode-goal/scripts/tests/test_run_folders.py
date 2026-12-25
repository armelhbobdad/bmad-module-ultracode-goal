#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the folders of a run: which of those the segment record holds are read at their place in the run's own
checkout, and which as the record holds them.

- `test_read_as_recorded`: a commit of each of those is judged by the folder on
  record: a session of no run, one whose run record is lost, one whose latest
  run's record is lost and an earlier one's is not, a run in the main checkout,
  whose folders the record holds, and both runs where the folder lies outside
  the checkout, given as it is or through a link. Each case is asked both ways:
  the story ready there alone, then ready everywhere but there. The
  implementation-artifacts folder is asked by the story's marker and TEA's
  test-artifacts folder by its checklist. Its seeded cases are a guard that
  moves every folder it reads.
- `test_the_trace_folder_as_recorded`: the same of the trace output folder,
  which no commit is judged by: the outcome of a story, as the run's next story
  start and its end record it, in the cases of a run whose record reads.
- `test_a_launch_records_each_folder_as_an_absolute_path`: a folder given from
  the project root's token, or relative, is resolved before a segment launch or
  a pin break records it, and when a launch carries it forward; any other value
  is recorded as given. `test_a_folder_given_from_the_project_root`: both runs
  are then judged by it, each at its place in its own checkout.
- `test_the_values_of_a_run`: what the one function gives for the entries of a
  segment record and a checkout, the library and both hooks alike: each folder
  told from the checkout armed when it was recorded, links, checkouts inside one
  another, a checkout that is gone, and every value that stays as it is.
- `test_the_top_of_an_armed_checkout`: the place of the project on record, the
  places that count as none, and what is taken without one.
- `test_the_project_of_a_run`: the project root a run's `{project-root}` and its
  relative folders are read against, by the same rule.
- `test_what_an_arming_records_of_the_project`: its real path and its place, of a
  project at the top of a checkout or below it, in a linked worktree and through
  a link. That a segment launch, a pin break and both forms of a re-arm record
  the two is in `test_pin_break.py`, `test_rearm.py` and `test_moved_folder.py`,
  beside what else each writes.
- `test_a_launch_with_no_values_carries_the_folders_to_its_checkout`: what the
  segment launch records of them, and the line that names their source.

The repository, its linked worktree and the calls of the sessions are those of
`test_run_beside_run.py`. Every name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
from pathlib import Path
from typing import NamedTuple

import pytest
from launched_run import _append, _Driven
from test_run_beside_run import _MOVED, _STORY, _TAKEN, _Beside, _files_of, _kernel, _refused_for, _start, _starts

_NO_RUN = "sample-session-of-no-run"
_IMPL, _TEST, _TRACE = "implementation_artifacts", "test_artifacts", "trace_output_dir"
# Each folder a commit is judged by: the name the checkouts of `_Beside` hold it under, and the file in it that decides.
_JUDGES = {_IMPL: ("impl", "marker"), _TEST: ("assessments", "checklist")}


class _Asked(NamedTuple):
    """Whose commit is judged, the checkout it is made in, and the folder that must judge it."""

    session: str
    checkout: Path
    folder: Path


def _put(world: _Beside, folder: Path, not_ready: str | None, place: str = "impl") -> None:
    """The files that judge a commit in `folder`, a folder of the kind `place`."""
    folder.mkdir(parents=True, exist_ok=True)
    for (kind, name), text in _files_of(world, not_ready).items():
        if kind == place:
            (folder / name).write_text(text, encoding="utf-8") if text is not None else (folder / name).unlink(missing_ok=True)


def _on_record(world: _Beside, key: str) -> Path:
    """The folder the segment record holds under `key`, the main checkout's."""
    return Path(world.main.folders[key])


def _no_run(world: _Beside, key: str) -> list[_Asked]:
    return [_Asked(_NO_RUN, side.checkout, _on_record(world, key)) for side in (world.worktree, world.main)]


def _lost(change):
    """The worktree's run with the record `change` leaves of it, which reads as lost; judged by the recorded folder."""

    def ask(world: _Beside, key: str) -> list[_Asked]:
        [*_older, (name, record)] = [(name, record) for name, record in world.records().items() if record["session_id"] == world.worktree.session]
        held = change(dict(record))
        (world.runs / name).write_text(held if isinstance(held, str) else json.dumps(held), encoding="utf-8")
        return [_Asked(world.worktree.session, world.worktree.checkout, _on_record(world, key))]

    return ask


def _lost_beside_an_earlier_one(world: _Beside, key: str) -> list[_Asked]:
    """A second run of the worktree's session there, its record lost and the first one's not."""
    world.launched(world.launch_of(world.worktree))
    held = [name for name, record in world.records().items() if record["session_id"] == world.worktree.session]
    asked = _lost(lambda record: "sample")(world, key)
    assert len(held) == 2 and json.loads((world.runs / held[0]).read_text(encoding="utf-8"))["checkout"] == str(world.worktree.checkout)
    return asked


def _recorded_checkout(world: _Beside, key: str) -> list[_Asked]:
    return [_Asked(world.main.session, world.main.checkout, _on_record(world, key))]


def _outside(name: str, link: str | None = None):
    """A folder on record that lies outside the checkout, `name` beside it; given through the link `link` where that names
    one. Both runs read it."""

    def ask(world: _Beside, key: str) -> list[_Asked]:
        folder = given = world.main.checkout.with_name(name) / "sample-artifacts"
        folder.mkdir(parents=True)
        if link is not None:
            given = folder.parent.with_name(link) / folder.name
            given.parent.symlink_to(folder.parent, target_is_directory=True)
        _append(world.record(), {"entry": "workflow-values", "workflow_values": {key: str(given)}})
        return [_Asked(side.session, side.checkout, given) for side in (world.main, world.worktree)]

    return ask


# Each case: what it asks of a repository whose two runs are launched. The folder outside is one whose path starts with
# the text of the checkout's own.
_AS_RECORDED = {
    "a-session-of-no-run": _no_run,
    "a-run-in-the-checkout-the-folders-were-recorded-for": _recorded_checkout,
    "a-run-record-that-does-not-read": _lost(lambda record: "sample"),
    "a-run-record-that-names-another-epic": _lost(lambda record: {**record, "epic": "60"}),
    "a-run-record-that-names-another-checkout": _lost(lambda record: {**record, "checkout": "/sample/checkout"}),
    "a-run-record-that-names-another-gate-profile": _lost(lambda record: {**record, "gate_profile": "production"}),
    "a-later-run-record-that-does-not-read": _lost_beside_an_earlier_one,
    "a-folder-outside-that-checkout": _outside("repository-and-more"),
    "a-folder-outside-that-checkout-through-a-link": _outside("sample-outside", "sample-link"),
}
# One of each kind, in an order in which none changes what the next one asks.
_IN_TURN = (
    "a-session-of-no-run",
    "a-run-in-the-checkout-the-folders-were-recorded-for",
    "a-run-record-that-does-not-read",
    "a-folder-outside-that-checkout",
)


def _problems(world: _Beside, asked: _Asked, key: str) -> list[str]:
    """What the guard does on a commit otherwise than the folder that must judge it, the one under `key`, says: with the
    story ready there and in no other folder, then ready in every other folder and not there."""
    place, thing = _JUDGES[key]
    problems, others = [], {getattr(side, place) for side in (world.main, world.worktree)} - {asked.folder}
    if place != "impl":
        for side in (world.main, world.worktree):
            _put(world, side.impl, None)
    for there, elsewhere, outcome in ((None, thing, "committed"), (thing, None, "refused")):
        for folder in others:
            _put(world, folder, elsewhere, place)
        _put(world, asked.folder, there, place)
        seen = world.commit(asked.session, asked.checkout)
        if seen.outcome != outcome:
            problems.append(f"with the story {'ready' if there is None else 'not ready'} in {asked.folder}, a commit in {asked.checkout} is {seen.outcome}")
        elif outcome == "refused" and thing != "marker":
            _refused_for(seen, thing, world.main)
        elif outcome == "refused" and str(asked.folder / f".tests-ran-{_STORY}") not in seen.reason:
            problems.append(f"the refusal names no marker in {asked.folder}: {seen.reason}")
    return problems


@pytest.mark.parametrize("key", list(_JUDGES))
@pytest.mark.parametrize("case", [*_AS_RECORDED, "seeded-every-folder-moved"])
def test_read_as_recorded(case, key, launch_repository, tmp_path):
    if case.startswith("seeded"):
        world = _Beside(launch_repository, tmp_path, _kernel(tmp_path, (_TAKEN, _MOVED)))
        world.both_launched()
        for side in (world.main, world.worktree):
            _put(world, side.impl / "sample-moved", None)
        for state in _IN_TURN:
            for asked in _AS_RECORDED[state](world, key):
                assert _problems(world, asked, key) != [], (state, asked)
        return
    world = _Beside(launch_repository, tmp_path)
    world.both_launched()
    for asked in _AS_RECORDED[case](world, key):
        assert _problems(world, asked, key) == []


# The cases of a run whose record reads, whose stories' outcomes are read from the trace output folder.
_OF_A_RUN = ("a-run-in-the-checkout-the-folders-were-recorded-for", "a-folder-outside-that-checkout", "a-folder-outside-that-checkout-through-a-link")
# The line of the outcome of a story that takes the trace output folder, and one that moves it.
_TRACE_TAKEN = '    trace = _resolve(values["trace_output_dir"], project_root)\n'
_TRACE_MOVED = '    trace = _resolve(values["trace_output_dir"], project_root) / "sample-moved"\n'


@pytest.mark.parametrize("case", [*_OF_A_RUN, "seeded-the-folder-moved"])
def test_the_trace_folder_as_recorded(case, launch_repository, tmp_path):
    seeded = case.startswith("seeded")
    scripts = [_kernel(tmp_path, (_TRACE_TAKEN, _TRACE_MOVED), script="preflight_check.py")] if seeded else []
    world = _Beside(launch_repository, tmp_path, *scripts)
    world.both_launched()
    for asked in _AS_RECORDED[_OF_A_RUN[0] if seeded else case](world, _TRACE):
        side = world.main if asked.session == world.main.session else world.worktree
        first, second, _third = side.stories
        for story, there, elsewhere in ((first, "PASS", "FAIL"), (second, "FAIL", "PASS")):
            side.swept(story)
            for folder in {world.main.trace, world.worktree.trace} - {asked.folder}:
                _Driven.gate(side, story, elsewhere, folder)
            _Driven.gate(side, story, there, asked.folder)
        world.launched(_start(world, side, first), _start(world, side, second))
        told = [_starts(world)[-1]["story_outcome"], world.made(world.end(side.checkout, session_id=side.session))[0]["story_outcome"]]
        assert [held["story"] for held in told] == [first, second]
        assert [held["outcome"] for held in told] == (["unreadable"] * 2 if seeded else ["advance", "reloop"])


# ---------------------------------------------------------------------------
# What a launch records of a folder
# ---------------------------------------------------------------------------

# Each shape a folder may be given in, by its place below the project root.
_SHAPES = {"from-the-project-roots-token": "{{project-root}}/{}".format, "relative": "{}".format, "absolute": None}


def _given(world: _Beside, shape: str) -> dict:
    """The folders of the main checkout, each given in the shape `shape`."""
    write = _SHAPES[shape]
    return {key: folder if write is None else write(Path(folder).relative_to(world.main.checkout)) for key, folder in world.main.folders.items()}


def _held_values(world: _Beside) -> list[dict]:
    entries = [json.loads(line) for line in world.record().read_text(encoding="utf-8").splitlines()]
    return [entry["workflow_values"] for entry in entries if "workflow_values" in entry]


def _by_a_segment_launch(world: _Beside, values: dict) -> None:
    world.segment_launch(world.main, "--workflow-values", json.dumps(values))


def _by_a_launch_that_carries_them(world: _Beside, values: dict) -> None:
    """From a record whose values an earlier launch wrote as it was given them."""
    _append(world.record(), {"entry": "workflow-values", "workflow_values": values})
    world.segment_launch(world.main)


def _by_a_pin_break(world: _Beside, values: dict) -> None:
    ruling = {"entry": "pin-break-ruling", "written_at": "2026-01-01T00:00:01Z", "segment": world.segment, "ruling": "Sample ruling."}
    _append(world.state_root / "resolve" / "step-log.jsonl", ruling)
    args = ("--workflow-values", json.dumps(values))
    done = world.fixture.run(script=world.script.with_name("preflight_check.py"), project_root=world.main.root, args=args)
    assert done.returncode == 0 and json.loads(done.stdout)["launch"]["reason"] == "pin-break", (done.stdout, done.stderr)


_RECORDED_BY = {
    "a-segment-launch": _by_a_segment_launch,
    "a-launch-that-carries-them-forward": _by_a_launch_that_carries_them,
    "a-pin-break": _by_a_pin_break,
}


# The end of what makes the values a launch records, and one that leaves them all out.
_VALUES_KEPT, _VALUES_LEFT_OUT = "        workflow_values=workflow_values,\n    )\n", "        workflow_values=workflow_values and {},\n    )\n"


@pytest.mark.parametrize("how", list(_RECORDED_BY))
@pytest.mark.parametrize("shape", [*_SHAPES, "of-no-folder", "seeded-no-value-recorded"])
def test_a_launch_records_each_folder_as_an_absolute_path(shape, how, launch_repository, tmp_path):
    others = {"max_turns_per_story": 7, "epic_branch_prefix": "ultracode/epic-", "sample_value": "{project-root}/sample"}
    if shape.startswith("seeded"):
        world = _Beside(launch_repository, tmp_path, _kernel(tmp_path, (_VALUES_KEPT, _VALUES_LEFT_OUT), script="preflight_check.py"))
        _RECORDED_BY[how](world, {**world.main.folders, **others})
        assert _held_values(world)[-1] == {}
        return
    world = _Beside(launch_repository, tmp_path)
    if shape == "of-no-folder":
        values = {_IMPL: "", _TEST: 61, _TRACE: None, **others}
        _RECORDED_BY[how](world, values)
        assert _held_values(world)[-1] == values
        return
    _RECORDED_BY[how](world, {**_given(world, shape), **others})
    assert _held_values(world)[-1] == {**world.main.folders, **others}


@pytest.mark.parametrize("shape", [shape for shape in _SHAPES if shape != "absolute"])
def test_a_folder_given_from_the_project_root(shape, launch_repository, tmp_path):
    world = _Beside(launch_repository, tmp_path)
    _by_a_segment_launch(world, _given(world, shape))
    world.both_launched()
    for side in (world.main, world.worktree):
        assert _problems(world, _Asked(side.session, side.checkout, side.impl), _IMPL) == []


# ---------------------------------------------------------------------------
# The one function
# ---------------------------------------------------------------------------

_HOOK = Path(__file__).resolve().parents[1] / "hooks" / "budget_stop.py"


def _values(entries: list[dict], checkout: object) -> dict[str, dict]:
    """What workflow_values gives, the library's and each hook's copy."""
    import run_history

    spec = importlib.util.spec_from_file_location("ucg_budget_stop_of_the_run_folders", _HOOK)
    stop_hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(stop_hook)
    holders = {"the library": run_history.library(), "the guard": run_history.guard(), "the Stop hook": stop_hook}
    return {name: holder.workflow_values(entries, checkout) for name, holder in holders.items()}


def _alike(values: dict) -> dict[str, dict]:
    """`values` as the library and each hook must give them."""
    return dict.fromkeys(("the library", "the guard", "the Stop hook"), values)


class _Paths:
    """Checkouts under one folder: `main`, a worktree beside it, `beside`, and one inside it, `inside`, each there with the
    `.git` git leaves in it until `gone` takes it away; and `third`, which was never there."""

    def __init__(self, folder: Path):
        self.folder = Path(os.path.realpath(folder)) / "sample-folder"
        self.main, self.beside, self.third = (self.folder / name for name in ("sample", "beside/sample-worktree", "third"))
        self.inside = self.main / "sample-trees" / "inside"
        (self.main / ".git").mkdir(parents=True)
        for worktree in (self.beside, self.inside):
            worktree.mkdir(parents=True)
            (worktree / ".git").write_text("gitdir: /sample\n", encoding="utf-8")

    def gone(self, checkout: Path) -> Path:
        shutil.rmtree(checkout)
        return checkout

    def link(self, name: str, target: Path) -> Path:
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.symlink_to(target, target_is_directory=True)
        return path


def _armed(root: Path | str | None, place: object = None, **values: object) -> dict:
    """An entry that arms the project root `root`, or arms none for None, with the place `place` where one is given, and
    holds the run values `values` where there are any; each folder named by the text it holds."""
    entry: dict = {"schema": 1, "entry": "sample-entry"}
    if root is not None:
        entry.update(armed_checkout=str(root), **({} if place is None else {"armed_place": place}))
    return {**entry, "workflow_values": {name: str(value) if isinstance(value, Path) else value for name, value in values.items()}} if values else entry


def _every_folder(p: _Paths):
    given = {_IMPL: p.main / "out" / "impl", _TEST: p.main / "out" / "tests", _TRACE: p.main / "out" / "tests" / "trace"}
    others = {"sample_folder": str(p.main / "sample"), "max_turns_per_story": 25, "protected_branches": ["main"]}
    moved = {name: str(p.beside / path.relative_to(p.main)) for name, path in given.items()}
    return [_armed(p.main, ".", **given, **others)], p.beside, {**moved, **others}


def _each_of_another_checkout(p: _Paths):
    """Each of the three recorded with another checkout armed, and read by a run in a fourth."""
    entries = [_armed(root, ".", **{name: root / "out"}) for root, name in ((p.main, _IMPL), (p.beside, _TEST), (p.third, _TRACE))]
    fourth = p.folder / "fourth"
    return entries, fourth, {name: str(fourth / "out") for name in (_IMPL, _TEST, _TRACE)}


def _one_impl(entries, checkout, expected):
    return entries, checkout, {_IMPL: str(expected) if isinstance(expected, Path) else expected}


def _through_the_middle_of_a_link(p: _Paths):
    given = p.link("sample-link", p.main / "out") / "impl"
    return _one_impl([_armed(p.main, ".", **{_IMPL: given})], p.beside, given)


# Each case: the entries of the segment record, the checkout of the run, and the values the run reads.
_AT_THEIR_PLACE = {
    "every-folder-of-the-project-and-no-other-value": _every_folder,
    "each-folder-from-the-checkout-armed-when-it-was-recorded": _each_of_another_checkout,
    "the-checkout-itself": lambda p: _one_impl([_armed(p.main, ".", **{_IMPL: p.main})], p.beside, p.beside),
    "with-the-armed-checkout-gone": lambda p: _one_impl([_armed(p.gone(p.main), ".", **{_IMPL: p.main / "out"})], p.beside, p.beside / "out"),
    "with-the-runs-checkout-gone": lambda p: _one_impl([_armed(p.main, ".", **{_IMPL: p.main / "out"})], p.gone(p.beside), p.beside / "out"),
    # The checkout armed later is not the one the folder was recorded for.
    "after-the-runs-own-checkout-was-armed": lambda p: _one_impl(
        [_armed(p.main, ".", **{_IMPL: p.main / "out"}), _armed(p.beside, ".")], p.beside, p.beside / "out"
    ),
    "in-the-entry-that-arms-another-checkout": lambda p: _one_impl(
        [_armed(p.main, "."), _armed(p.beside, ".", **{_IMPL: p.beside / "out"})], p.main, p.main / "out"
    ),
    "recorded-twice": lambda p: _one_impl(
        [_armed(p.main, ".", **{_IMPL: p.main / "older"}), _armed(p.beside, ".", **{_IMPL: p.beside / "later"})], p.third, p.third / "later"
    ),
    "in-an-entry-that-arms-none": lambda p: _one_impl([_armed(p.main, "."), _armed(None, **{_IMPL: p.main / "out"})], p.beside, p.beside / "out"),
    # Beside an entry whose armed checkout is no text.
    "after-an-entry-whose-armed-checkout-is-a-number": lambda p: _one_impl(
        [_armed(p.main, "."), {"entry": "sample-entry", "armed_checkout": 61}, _armed(None, **{_IMPL: p.main / "out"})], p.beside, p.beside / "out"
    ),
    "through-a-link-to-the-checkout": lambda p: _one_impl(
        [_armed(p.main, ".", **{_IMPL: p.link("sample-link", p.main) / "out" / "impl"})], p.beside, p.beside / "out" / "impl"
    ),
    "through-a-link-to-a-checkout-that-is-gone": lambda p: _one_impl(
        [_armed(p.main, ".", **{_IMPL: p.link("sample-link", p.gone(p.main)) / "out"})], p.beside, p.beside / "out"
    ),
    # A link below the top leads where it leads, and has its own like in the run's checkout.
    "through-a-link-below-the-top": lambda p: _one_impl(
        [_armed(p.main, ".", **{_IMPL: p.link("sample/linked", p.third) / "impl"})], p.beside, p.beside / "linked" / "impl"
    ),
    "a-checkout-armed-through-a-link": lambda p: _one_impl([_armed(p.link("sample-link", p.main), **{_IMPL: p.main / "out"})], p.beside, p.beside / "out"),
    "for-a-run-whose-checkout-is-given-through-a-link": lambda p: _one_impl(
        [_armed(p.main, ".", **{_IMPL: p.main / "out"})], p.link("sample-link", p.beside), p.beside / "out"
    ),
    "with-a-step-up-inside-the-path": lambda p: _one_impl([_armed(p.main, ".", **{_IMPL: f"{p.main}/out/../impl"})], p.beside, p.beside / "impl"),
    # One checkout inside the other: the run in the outer one, and the run in the inner one.
    "recorded-in-a-checkout-inside-the-runs-own": lambda p: _one_impl([_armed(p.inside, ".", **{_IMPL: p.inside / "out"})], p.main, p.main / "out"),
    "recorded-in-the-checkout-around-the-runs-own": lambda p: _one_impl([_armed(p.main, ".", **{_IMPL: p.main / "out"})], p.inside, p.inside / "out"),
}
_AS_HELD = {
    "recorded-in-the-checkout-around-and-lying-in-the-runs-own": lambda p: _one_impl(
        [_armed(p.main, ".", **{_IMPL: p.inside / "out"})], p.inside, p.inside / "out"
    ),
    "recorded-in-a-checkout-inside-and-lying-around-it": lambda p: _one_impl([_armed(p.inside, ".", **{_IMPL: p.main / "out"})], p.main, p.main / "out"),
    "of-the-checkout-they-were-recorded-for": lambda p: _one_impl([_armed(p.main, ".", **{_IMPL: p.main / "out"})], p.main, p.main / "out"),
    # As it is written, link and all.
    "of-that-checkout-through-a-link": lambda p: _one_impl(
        [_armed(p.main, ".", **{_IMPL: p.link("sample-link", p.main) / "out"})], p.main, p.folder / "sample-link" / "out"
    ),
    "recorded-before-any-checkout-was-armed": lambda p: _one_impl([_armed(None, **{_IMPL: p.main / "out"}), _armed(p.main, ".")], p.beside, p.main / "out"),
    "of-a-segment-that-armed-none": lambda p: _one_impl([_armed(None, **{_IMPL: p.main / "out"})], p.beside, p.main / "out"),
    "outside-the-checkout": lambda p: _one_impl([_armed(p.main, ".", **{_IMPL: p.third / "out"})], p.beside, p.third / "out"),
    "whose-name-starts-with-the-checkouts": lambda p: _one_impl(
        [_armed(p.main, ".", **{_IMPL: p.folder / "sample-and-more" / "out"})], p.beside, p.folder / "sample-and-more" / "out"
    ),
    "that-leaves-the-checkout-by-a-step-up": lambda p: _one_impl([_armed(p.main, ".", **{_IMPL: f"{p.main}/../third"})], p.beside, f"{p.main}/../third"),
    "through-a-link-that-leads-below-the-top": _through_the_middle_of_a_link,
    "relative": lambda p: _one_impl([_armed(p.main, ".", **{_IMPL: "out/impl"})], p.beside, "out/impl"),
    "named-from-the-project-root": lambda p: _one_impl([_armed(p.main, ".", **{_IMPL: "{project-root}/out"})], p.beside, "{project-root}/out"),
    "that-holds-the-token-below-the-checkout": lambda p: _one_impl(
        [_armed(p.main, ".", **{_IMPL: f"{p.main}/{{project-root}}/out"})], p.beside, f"{p.main}/{{project-root}}/out"
    ),
    "empty": lambda p: _one_impl([_armed(p.main, ".", **{_IMPL: ""})], p.beside, ""),
    "a-number": lambda p: _one_impl([_armed(p.main, ".", **{_IMPL: 61})], p.beside, 61),
    "null": lambda p: _one_impl([_armed(p.main, ".", **{_IMPL: None})], p.beside, None),
    "a-list": lambda p: _one_impl([_armed(p.main, ".", **{_IMPL: [str(p.main)]})], p.beside, [str(p.main)]),
    "that-no-path-can-hold": lambda p: _one_impl([_armed(p.main, ".", **{_IMPL: f"{p.main}/a\0b"})], p.beside, f"{p.main}/a\0b"),
    **{
        f"for-{name}": lambda p, checkout=checkout: _one_impl([_armed(p.main, ".", **{_IMPL: p.main / "out"})], checkout, p.main / "out")
        for name, checkout in {
            "no-checkout": None,
            "an-empty-checkout": "",
            "a-checkout-that-is-a-number": 61,
            "a-relative-checkout": "beside/sample-worktree",
            "a-checkout-no-path-can-hold": "/sample/a\0b",
        }.items()
    },
    "of-an-entry-whose-values-are-no-object": lambda p: ([{**_armed(p.main, "."), "workflow_values": [str(p.main)]}], p.beside, {}),
    "of-a-record-with-no-entry": lambda p: ([], p.beside, {}),
}


@pytest.mark.parametrize("case", [*(f"moved-{case}" for case in _AT_THEIR_PLACE), *(f"kept-{case}" for case in _AS_HELD)])
def test_the_values_of_a_run(case, tmp_path):
    how, _dash, name = case.partition("-")
    entries, checkout, expected = {"moved": _AT_THEIR_PLACE, "kept": _AS_HELD}[how][name](_Paths(tmp_path))
    given = str(checkout) if isinstance(checkout, Path) else checkout
    before = json.dumps(entries)
    assert _values(entries, given) == _alike(expected)
    assert json.dumps(entries) == before, "the entries were changed"
    # With no checkout every value is as recorded, the latest of each.
    held = {}
    for entry in entries:
        held.update(entry["workflow_values"] if isinstance(entry.get("workflow_values"), dict) else {})
    assert _values(entries, None) == _alike(held)
    assert (held != expected) is (how == "moved")


# Each entry that arms a project below the top of `main`: the project root as the entry names it, the place it holds
# (None for none), whether `main` is gone, and the top that is taken.
_PLACES = {
    "a-place-of-one-folder": lambda p: (p.main / "project", "project", True, p.main),
    "a-place-of-two-folders": lambda p: (p.main / "sample" / "project", "sample/project", True, p.main),
    "a-place-at-the-top": lambda p: (p.main, ".", True, p.main),
    # What is on record goes before what the folders show.
    "a-place-at-the-top-of-a-folder-below-another": lambda p: (p.main / "project", ".", False, p.main / "project"),
    "a-place-that-is-not-the-last-part": lambda p: (p.main / "project", "sample", True, p.main / "project"),
    "a-place-that-is-part-of-a-name": lambda p: (p.main / "project", "ject", True, p.main / "project"),
    "a-place-longer-than-the-path": lambda p: (Path("/project"), "sample/project", True, Path("/project")),
    "a-place-with-a-step-up": lambda p: (f"{p.main}/project/..", "..", True, p.main),
    "an-absolute-place": lambda p: (p.main / "project", str(p.main / "project"), True, p.main / "project"),
    "an-empty-place": lambda p: (p.main / "project", "", False, p.main),
    "a-place-that-is-a-number": lambda p: (p.main / "project", 61, True, p.main / "project"),
    "a-place-that-is-a-list": lambda p: (p.main / "project", ["project"], True, p.main / "project"),
    "no-place-and-the-checkout-there": lambda p: (p.main / "sample" / "project", None, False, p.main),
    "no-place-in-a-linked-worktree": lambda p: (p.inside / "project", None, False, p.inside),
    "no-place-at-the-top-of-a-linked-worktree": lambda p: (p.inside, None, False, p.inside),
    "no-place-and-the-checkout-gone": lambda p: (p.main / "project", None, True, p.main / "project"),
    # The checkout is there and the project in it is not: which folder above it was the top then is not looked for.
    "no-place-and-the-project-gone": lambda p: (p.main / "project", None, "project", p.main / "project"),
}


@pytest.mark.parametrize("case", list(_PLACES))
def test_the_top_of_an_armed_checkout(case, tmp_path):
    p = _Paths(tmp_path)
    armed, place, gone, top = _PLACES[case](p)
    for project in (p.main / "sample" / "project", p.main / "project", p.inside / "project"):
        project.mkdir(parents=True)
    if gone:
        p.gone(p.main if gone is True else p.main / gone)
    # A folder beside the project tells which folder was the top: it is moved where it lies below it.
    beside, inside = Path(os.path.realpath(armed)).parent / "out", Path(os.path.realpath(armed)) / "out"
    entries = [_armed(armed, place, **{_IMPL: inside, _TEST: beside})]
    expected = {name: str(p.beside / path.relative_to(top) if top in path.parents else path) for name, path in ((_IMPL, inside), (_TEST, beside))}
    assert _values(entries, str(p.beside)) == _alike(expected)
    import run_history

    assert Path(os.path.realpath(run_history.library().checkout_top(str(armed), place))) == top


# ---------------------------------------------------------------------------
# The project root, and what an entry records of it
# ---------------------------------------------------------------------------


def _launch_steps():
    import run_history

    run_history.library()
    from lib import launch_steps

    return launch_steps


# Each case: the entries of the segment record, and the project root of a run in `beside`.
_PROJECTS = {
    "a-place-on-record-and-the-checkout-gone": lambda p: ([_armed(p.gone(p.main) / "project", "project")], p.beside / "project"),
    "no-place-and-the-checkout-there": lambda p: ([_armed(p.main / "project")], p.beside / "project"),
    "no-place-and-the-checkout-gone": lambda p: ([_armed(p.gone(p.main) / "project")], p.beside),
    # Both from the entry that armed a checkout last.
    "a-later-entry-at-the-top": lambda p: ([_armed(p.main / "project", "project"), _armed(p.third, "."), _armed(None)], p.beside),
    "a-later-entry-below-the-top": lambda p: ([_armed(p.third, "."), _armed(p.main / "project", "project")], p.beside / "project"),
    "no-arming-on-record": lambda p: ([_armed(None)], p.beside),
    "no-segment-record": lambda p: (None, p.beside),
}


@pytest.mark.parametrize("case", list(_PROJECTS))
def test_the_project_of_a_run(case, tmp_path, monkeypatch):
    p, launch_steps = _Paths(tmp_path), _launch_steps()
    (p.main / "project").mkdir()
    entries, expected = _PROJECTS[case](p)
    monkeypatch.setattr(launch_steps.pin_common, "segment_entries", lambda common_dir, segment: entries)
    assert launch_steps.project_root_of("/sample/common", "seg-20260101T000000Z", str(p.beside)) == expected


# Each project armed: the folder the call names, its real path and its place below the top of its checkout.
_PROJECT_PLACES = {
    "at-the-top": lambda p: (p.main, p.main, "."),
    "below-the-top": lambda p: (p.main / "sample" / "project", p.main / "sample" / "project", "sample/project"),
    "in-a-worktree-inside-the-checkout": lambda p: (p.inside / "project", p.inside / "project", "project"),
    "through-a-link": lambda p: (p.link("sample-link", p.main) / "project", p.main / "project", "project"),
    "in-no-checkout": lambda p: (p.folder / "project", p.folder / "project", "."),
}


@pytest.mark.parametrize("case", list(_PROJECT_PLACES))
def test_what_an_arming_records_of_the_project(case, tmp_path):
    p = _Paths(tmp_path)
    named, real, place = _PROJECT_PLACES[case](p)
    named.mkdir(parents=True, exist_ok=True)
    assert _launch_steps().armed_fields(named, "/sample/skill") == {"armed_checkout": str(real), "armed_place": place, "skill_root": "/sample/skill"}


@pytest.mark.parametrize("place", ["", "sample-project"], ids=["at-the-top", "below-the-top"])
def test_a_launch_with_no_values_carries_the_folders_to_its_checkout(place, launch_repository, tmp_path):
    world = _Beside(launch_repository, tmp_path, below=place != "")
    for side in (world.main, world.worktree):
        side.in_project(place)
    # A folder outside the checkout, and a limit on failed rounds that is none, whose line names where it was read.
    others = {"trace_output_dir": str(tmp_path / "sample-outside"), "max_turns_per_story": 7, "max_failed_rounds": "sample"}
    world.segment_launch(world.main, "--workflow-values", json.dumps({**world.main.folders, **others}))
    earlier = world.record().parent.name
    launch = world.segment_launch(world.worktree)
    entries = [json.loads(line) for line in world.record().read_text(encoding="utf-8").splitlines()]
    [held] = [entry["workflow_values"] for entry in entries if "workflow_values" in entry]
    assert held == {**world.worktree.folders, **others}
    assert (entries[0]["armed_checkout"], entries[0]["armed_place"]) == (str(world.worktree.root), place or ".")
    assert f"in the run values this segment launch carries forward from the record of {earlier}" in json.dumps(launch), launch
    # Read by a run of either checkout, they are that checkout's own; so they are after a launch that carries them back.
    for side in (world.main, world.worktree):
        assert _values(entries, str(side.checkout)) == _alike({**side.folders, **others})
    world.segment_launch(world.main)
    entries = [json.loads(line) for line in world.record().read_text(encoding="utf-8").splitlines()]
    assert [entry["workflow_values"] for entry in entries if "workflow_values" in entry] == [{**world.main.folders, **others}]
