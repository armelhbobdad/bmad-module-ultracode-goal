#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the `git` and `gh` paths the segment launch records, and for
where its step runs at all.

- The launch records the absolute path and the real path of the `git` and
  the `gh` PATH gives, and the real path of git's `--exec-path` folder. Like
  every kernel git call, it skips a PATH folder that is the working folder or
  a relative one, and a name there that is a folder or a file the account
  cannot start, so a `git` or a `gh` planted that way is never recorded.
- With no `gh` on PATH, the launch records `gh` as absent and goes on; with no
  `git`, preflight's own git checks report a blocker the launch waits on, and
  the step, run on its own, records `git` and its `--exec-path` folder as
  absent.
- The step runs only where a launch is due: on a repository whose latest
  segment holds a completed launch and whose step log holds nothing to
  consume, no key of its own stands in the report; on a project root inside
  no repository, no launch step runs, no key stands in the report and no
  state root is made. On a repository holding a pin witness and no segment,
  a launch is due, and a pin pair that reads broken refuses it in one line
  naming the broken-pin way out, with no segment and no pin written. Its
  seeded case shows that check reporting a report that carries the key and a
  state root that was made.
- A later launch, one that opens a new segment or a pin break, keeps each
  path the record holds while it still exists, from the latest entry that
  holds it (a null value held by none): the interpreter, which the chooser
  keeps while it runs inside the range, and the `git` and `gh` paths, even
  where PATH gives another first. It looks on PATH for a tool whose recorded
  path is gone, a link to nothing among them, or can no longer start there (a
  folder or a file that cannot run, which kernel git calls pass over too), or
  that was recorded as absent;
  started from the repository, where preflight's own git calls start the
  recorded git first, a launch whose recorded git is gone still runs them on
  PATH's git and launches. It prints, under `changes`, each change of the
  interpreter's start path, real path or version, and of a `git` or `gh` path
  or real path, with the old and the new value, told against the latest entry
  that names the field, a null included: a `gh` gone is printed once, not
  again at each later launch, and a `gh` back after an entry recording it
  absent is printed; a first launch prints none. On an interpreter whose start
  path and real path stay, a changed version is printed alone.
- `test_allow_rule_replaced_where_a_record_holds_its_start_path`: a later
  launch on another interpreter replaces the allow rule of the start path the
  first launch recorded, and keeps an operator's own kernel-form rule for an
  interpreter no record holds.

Every launch runs on the shared launch fixture, `launch_repository` in
`conftest.py`; `git` is the one the shared helper `tests/ucg_git.py` finds,
reached through a link, and `gh` a stand-in shell script, reached through a
link too. A later launch's interpreter is the one the tests run on, reached
through a link, or a stand-in shell script that answers the chooser's probe,
which a stand-in `uv` names; a launch is made due by a step-log entry written
as the operator's surface writes one. Every name a stand-in uses is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import json
import os
import platform
import shlex
import sys
import types
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
# An invented story key, for a pin-break ruling.
_STORY = "61-1-sample-story"
# What a stand-in gh prints.
_GH = "printf 'gh version 0.0.0 (sample)\\n'\n"


def _records():
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from lib import ucg_records

    return ucg_records


def _git_helper():
    if str(_SCRIPTS / "tests") not in sys.path:
        sys.path.insert(0, str(_SCRIPTS / "tests"))
    import ucg_git

    return ucg_git


def _script(path: Path, body: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n" + body, encoding="utf-8")
    path.chmod(0o755)
    return path


def _launch(done) -> dict:
    """What a launch that ran printed under its key."""
    assert done.returncode == 0, f"exit {done.returncode}\n{done.stdout}{done.stderr}"
    return json.loads(done.stdout)["launch"]


def test_records_git_gh_paths(launch_repository, tmp_path):
    fixture = launch_repository
    ucg_git = _git_helper()
    gh = _script(tmp_path / "gh-install" / "gh-sample", "printf 'gh version 0.0.0 (sample)\\n'\n")
    os.symlink(gh, fixture.bin / "gh")
    # A git and a gh in the working folder, an absolute folder first on PATH, and in a folder PATH names
    # relative to it; then, in an absolute folder, a folder named gh and a git the account cannot start.
    working = tmp_path / "working-folder"
    for name in ("git", "gh"):
        _script(working / name, "exit 0\n")
        _script(working / "relative-tools" / name, "exit 0\n")
    decoys = tmp_path / "decoys"
    (decoys / "gh").mkdir(parents=True)
    (decoys / "git").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    (decoys / "git").chmod(0o644)
    host = dict(fixture.env, PATH=os.pathsep.join([str(working), "relative-tools", str(decoys), fixture.env["PATH"]]))

    paths = _launch(fixture.run(env=host, cwd=working))["tool_paths"]

    exec_path = ucg_git.git(fixture.repo, "--exec-path").strip()
    assert paths == {
        "git": str(fixture.bin / "git"),
        "git_real_path": os.path.realpath(ucg_git.git_path()),
        "gh": str(fixture.bin / "gh"),
        "gh_real_path": str(gh),
        "git_exec_path": os.path.realpath(exec_path),
    }
    assert paths["git"] != paths["git_real_path"] and paths["gh"] != paths["gh_real_path"]


def test_gh_absent_continues(launch_repository):
    fixture = launch_repository
    assert not [folder for folder in fixture.env["PATH"].split(os.pathsep) if os.path.lexists(Path(folder) / "gh")]

    done = fixture.run()

    launch = _launch(done)
    assert launch["tool_paths"]["gh"] is None
    assert launch["tool_paths"]["gh_real_path"] is None
    # The launch went on: it recorded git and chose an interpreter, beside the report's checks.
    assert launch["tool_paths"]["git"] == str(fixture.bin / "git")
    assert launch["interpreter"]["start_path"] == str(fixture.python / fixture.minor)
    assert "checks" in json.loads(done.stdout)


def test_git_absent_recorded_absent(launch_repository, monkeypatch):
    fixture = launch_repository
    (fixture.bin / "git").unlink()
    monkeypatch.setenv("PATH", fixture.env["PATH"])
    monkeypatch.chdir(fixture.home)
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from lib import launch_steps

    paths = launch_steps.tool_paths()

    assert paths["git"] is None and paths["git_real_path"] is None and paths["git_exec_path"] is None


# ---------------------------------------------------------------------------
# A first launch only
# ---------------------------------------------------------------------------


def _launch_step_ran(done, state_base: Path) -> list[str]:
    """What shows that a launch step ran: a key of its own in preflight's report, or a state root made."""
    shown = []
    if "launch" in json.loads(done.stdout):
        shown.append("the report holds the launch's key")
    if os.path.lexists(state_base):
        shown.append(f"{state_base} was made")
    return shown


@pytest.mark.parametrize(
    "where",
    [
        "repository-holding-a-completed-launch",
        "repository-holding-a-pin-witness-and-no-segment",
        "project-root-in-no-repository",
        "seeded-launch-step-ran",
    ],
)
def test_launch_step_runs_where_a_launch_is_due(where, launch_repository, tmp_path):
    fixture = launch_repository
    if where == "seeded-launch-step-ran":
        # A report carrying the key, and a state root made: the check reports both.
        fixture.state_base.mkdir(parents=True)
        report = types.SimpleNamespace(returncode=0, stdout=json.dumps({"checks": {}, "launch": {}}))
        assert len(_launch_step_ran(report, fixture.state_base)) == 2
        return
    if where == "repository-holding-a-completed-launch":
        assert "launch" in json.loads(fixture.run().stdout)
        done = fixture.run()
        assert done.returncode == 0 and "launch" not in json.loads(done.stdout), (done.stdout, done.stderr)
        return
    if where == "repository-holding-a-pin-witness-and-no-segment":
        witness = _records().find_common_dir(fixture.repo) / "ucg" / "pin.json"
        witness.parent.mkdir()
        witness.write_text("{}\n", encoding="utf-8")
        done = fixture.run()
        assert done.returncode == 1 and done.stdout == "", (done.returncode, done.stdout, done.stderr)
        assert len(done.stderr.strip().splitlines()) == 1, done.stderr
        assert "a broken-state ruling in the step log, which the next segment launch consumes" in done.stderr, done.stderr
        assert witness.read_text(encoding="utf-8") == "{}\n"
        made = sorted(str(path.relative_to(fixture.state_base)) for path in fixture.state_base.rglob("*")) if fixture.state_base.exists() else []
        assert not [path for path in made if "segments/" in path or path.endswith("pin.json")], made
        return
    else:
        plain = tmp_path / "plain-folder"
        plain.mkdir()
        done = fixture.run(project_root=plain)

    assert done.returncode == 0, done.stderr
    assert _launch_step_ran(done, fixture.state_base) == []


# ---------------------------------------------------------------------------
# A later launch: what it keeps, and the changes it prints
# ---------------------------------------------------------------------------

# The step-log entries that make a later launch due: a boundary declaration opens a new segment, a pin-break ruling
# keeps the segment.
_BOUNDARY = "boundary-declaration"
_PIN_BREAK = "pin-break-ruling"
# The keys of the interpreter and of the git and gh paths, as the launch prints and records them.
_STEP_KEYS = ("start_path", "real_path", "version", "git", "git_real_path", "gh", "gh_real_path", "git_exec_path")
# What a stand-in interpreter answers beside its version: a prefix that is its base prefix.
_PREFIXES = '"prefix": "/opt/sample-python", "base_prefix": "/opt/sample-python"'


def _declare(fixture, kind: str, **fields) -> None:
    """Append a step-log entry of `kind` to the fixture repository's step log, as the operator's surface writes one."""
    records = _records()
    from lib import record_io

    log = records.record_path("step-log", records.find_common_dir(fixture.repo))
    log.parent.mkdir(parents=True, exist_ok=True)
    record_io.append(log, {"schema": 1, "entry": kind, "written_at": record_io.utc_time(), **fields})


def _recorded(fixture) -> dict:
    """The interpreter's fields and the git and gh paths in the current segment's record, each from the latest entry
    that holds its key."""
    records = _records()
    from lib import pin_common, record_io

    common = records.find_common_dir(fixture.repo)
    path = records.record_path("segment-record", common, segment_id=pin_common.current_segment(common), name="segment")
    found = {}
    for entry in record_io.read_lines(path, schema=1):
        found.update({key: entry[key] for key in _STEP_KEYS if key in entry})
    return found


def _change(field: str, old, new) -> dict:
    """One change as a later launch prints it."""
    return {"field": field, "old": old, "new": new}


class _Host:
    """The shared launch fixture with what a case arranges beside it: two stand-in gh scripts, a folder that can go
    ahead of the fixture's PATH and one that can go behind it, and the launches it runs there."""

    def __init__(self, fixture, tmp_path: Path):
        self.fixture = fixture
        self.tmp = tmp_path
        self.real_git = _git_helper().git_path()
        self.gh_sample = _script(tmp_path / "gh-install" / "gh-sample", _GH)
        self.gh_other = _script(tmp_path / "gh-install" / "gh-other", _GH)
        self.ahead = tmp_path / "ahead-on-path"
        self.behind = tmp_path / "behind-on-path"
        self.ahead.mkdir()
        self.behind.mkdir()
        self.segment = None

    def link(self, path: Path, target) -> Path:
        """`path` made a link to `target`, in place of whatever stood there."""
        path.parent.mkdir(parents=True, exist_ok=True)
        if os.path.lexists(path):
            path.unlink()
        os.symlink(target, path)
        return path

    def gh_on_path(self) -> Path:
        """The fixture's first PATH folder holding `gh`, a link to the sample stand-in."""
        return self.link(self.fixture.bin / "gh", self.gh_sample)

    def stand_in_uv(self, answer: Path) -> None:
        """A stand-in uv in the folder ahead on PATH, answering every search with `answer`."""
        _script(self.ahead / "uv", f"printf '%s\\n' '{answer}'\n")

    def launch(self, due: str | None = None, *, ahead: bool = False, behind: bool = False, kernel: bool = False) -> dict:
        """A launch, made due by a step-log entry of the kind `due` on the segment the last launch printed (none for
        the first), with the folder ahead and the one behind on PATH as asked, started from the repository in the
        kernel start form where `kernel` asks it (from the fixture's home folder otherwise); what it printed under
        its key."""
        if due is not None:
            fields = {"segment": self.segment}
            if due == _PIN_BREAK:
                fields["story"] = _STORY
            _declare(self.fixture, due, **fields)
        folders = self.fixture.env["PATH"].split(os.pathsep)
        if ahead:
            folders.insert(0, str(self.ahead))
        if behind:
            folders.append(str(self.behind))
        launch = _launch(self.fixture.run(env=dict(self.fixture.env, PATH=os.pathsep.join(folders)), kernel_form=kernel))
        self.segment = launch["segment"]
        return launch


# Each case arranges its launches and returns the last one's printed key, with the interpreter, the git and gh paths
# and the changes it must print.


def _first_launch(host):
    host.gh_on_path()
    first = host.launch()
    return first, first["interpreter"], first["tool_paths"], []


def _kept_while_each_exists(due):
    def case(host):
        host.gh_on_path()
        first = host.launch()
        # Another interpreter, git and gh, each first where the launch looks: every recorded one still exists.
        other = host.link(host.tmp / "other-python" / host.fixture.minor, host.fixture.interpreter)
        host.stand_in_uv(other)
        host.link(host.ahead / "git", host.real_git)
        host.link(host.ahead / "gh", host.gh_other)
        later = host.launch(due, ahead=True)
        return later, first["interpreter"], first["tool_paths"], []

    return case


def _interpreter_start_path_gone(host):
    host.gh_on_path()
    first = host.launch()
    (host.fixture.python / host.fixture.minor).unlink()
    other = host.link(host.tmp / "other-python" / host.fixture.minor, host.fixture.interpreter)
    host.stand_in_uv(other)
    later = host.launch(_BOUNDARY, ahead=True)
    old = first["interpreter"]
    return later, {**old, "start_path": str(other)}, first["tool_paths"], [_change("start_path", old["start_path"], str(other))]


def _interpreter_real_path_changed(host):
    host.gh_on_path()
    first = host.launch()
    # The start path stays and now leads to another file, which answers the same version.
    answer = '{"version": "%s", %s}' % (platform.python_version(), _PREFIXES)
    sample = os.path.realpath(_script(host.tmp / "python-install" / "python-sample", f"printf '%s\\n' '{answer}'\n"))
    host.link(host.fixture.python / host.fixture.minor, sample)
    later = host.launch(_BOUNDARY)
    old = first["interpreter"]
    return later, {**old, "real_path": sample}, first["tool_paths"], [_change("real_path", old["real_path"], sample)]


def _git_path_gone(host):
    host.gh_on_path()
    first = host.launch()
    (host.fixture.bin / "git").unlink()
    moved = str(host.link(host.ahead / "git", host.real_git))
    later = host.launch(_BOUNDARY, ahead=True)
    old = first["tool_paths"]
    return later, first["interpreter"], {**old, "git": moved}, [_change("git", old["git"], moved)]


def _git_path_gone_launched_from_the_repository(host):
    """As above, the later launch started from the repository, where every git call of preflight's checks reads the
    recorded git first."""
    host.gh_on_path()
    first = host.launch()
    (host.fixture.bin / "git").unlink()
    moved = str(host.link(host.ahead / "git", host.real_git))
    later = host.launch(_BOUNDARY, ahead=True, kernel=True)
    old = first["tool_paths"]
    return later, first["interpreter"], {**old, "git": moved}, [_change("git", old["git"], moved)]


def _git_path_that_cannot_start(kind: str, due: str):
    """The recorded git's path now a folder or a file that cannot run, another git behind on PATH: every kernel git
    call runs PATH's git, so the launch records that one and prints the change."""

    def case(host):
        host.gh_on_path()
        first = host.launch()
        recorded = host.fixture.bin / "git"
        recorded.unlink()
        if kind == "folder":
            recorded.mkdir()
        else:
            recorded.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            recorded.chmod(0o644)
        moved = str(host.link(host.behind / "git", host.real_git))
        later = host.launch(due, behind=True)
        old = first["tool_paths"]
        return later, first["interpreter"], {**old, "git": moved}, [_change("git", old["git"], moved)]

    return case


def _git_real_path_changed(host):
    host.gh_on_path()
    first = host.launch()
    sample = os.path.realpath(_script(host.tmp / "git-install" / "git-sample", f"exec '{host.real_git}' \"$@\"\n"))
    host.link(host.fixture.bin / "git", sample)
    later = host.launch(_BOUNDARY)
    old = first["tool_paths"]
    return later, first["interpreter"], {**old, "git_real_path": sample}, [_change("git_real_path", old["git_real_path"], sample)]


def _gh_path_gone(due):
    def case(host):
        host.gh_on_path()
        first = host.launch()
        (host.fixture.bin / "gh").unlink()
        moved = str(host.link(host.ahead / "gh", host.gh_sample))
        later = host.launch(due, ahead=True)
        old = first["tool_paths"]
        return later, first["interpreter"], {**old, "gh": moved}, [_change("gh", old["gh"], moved)]

    return case


def _gh_path_a_link_to_nothing(host):
    host.gh_on_path()
    first = host.launch()
    # The recorded gh is a link whose file is gone; another gh stands further on PATH.
    host.gh_sample.unlink()
    found = str(host.link(host.behind / "gh", host.gh_other))
    real = os.path.realpath(host.gh_other)
    later = host.launch(_BOUNDARY, behind=True)
    old = first["tool_paths"]
    changes = [_change("gh", old["gh"], found), _change("gh_real_path", old["gh_real_path"], real)]
    return later, first["interpreter"], {**old, "gh": found, "gh_real_path": real}, changes


def _gh_real_path_changed(host):
    host.gh_on_path()
    first = host.launch()
    host.link(host.fixture.bin / "gh", host.gh_other)
    real = os.path.realpath(host.gh_other)
    later = host.launch(_BOUNDARY)
    old = first["tool_paths"]
    return later, first["interpreter"], {**old, "gh_real_path": real}, [_change("gh_real_path", old["gh_real_path"], real)]


def _gh_gone_from_path(host):
    host.gh_on_path()
    first = host.launch()
    (host.fixture.bin / "gh").unlink()
    later = host.launch(_BOUNDARY)
    old = first["tool_paths"]
    changes = [_change("gh", old["gh"], None), _change("gh_real_path", old["gh_real_path"], None)]
    return later, first["interpreter"], {**old, "gh": None, "gh_real_path": None}, changes


def _gh_found_where_it_was_absent(host):
    first = host.launch()
    found = str(host.gh_on_path())
    real = os.path.realpath(host.gh_sample)
    later = host.launch(_BOUNDARY)
    changes = [_change("gh", None, found), _change("gh_real_path", None, real)]
    return later, first["interpreter"], {**first["tool_paths"], "gh": found, "gh_real_path": real}, changes


def _gh_kept_from_the_latest_entry(host):
    host.gh_on_path()
    host.launch()
    (host.fixture.bin / "gh").unlink()
    host.link(host.ahead / "gh", host.gh_other)
    broke = host.launch(_PIN_BREAK, ahead=True)
    # The first gh back, first on PATH: the path the pin break's entry, the latest, recorded still exists.
    host.gh_on_path()
    later = host.launch(_BOUNDARY)
    return later, broke["interpreter"], broke["tool_paths"], []


def _gh_kept_past_an_entry_holding_it_absent(host):
    host.gh_on_path()
    first = host.launch()
    (host.fixture.bin / "gh").unlink()
    broke = host.launch(_PIN_BREAK)
    assert broke["tool_paths"]["gh"] is None
    # The gh back: the latest entry that holds a gh path is the first launch's, the pin break's null holding none,
    # so that path is kept; the change is told against the pin break's null, the latest entry naming gh.
    host.gh_on_path()
    later = host.launch(_BOUNDARY)
    paths = first["tool_paths"]
    changes = [_change("gh", None, paths["gh"]), _change("gh_real_path", None, paths["gh_real_path"])]
    return later, first["interpreter"], paths, changes


def _gh_gone_printed_once(due):
    def case(host):
        host.gh_on_path()
        first = host.launch()
        (host.fixture.bin / "gh").unlink()
        gone = host.launch(_PIN_BREAK)
        old = first["tool_paths"]
        assert gone["changes"] == [_change("gh", old["gh"], None), _change("gh_real_path", old["gh_real_path"], None)]
        # A later launch with gh still gone: the last entry naming gh holds it absent, so no change. A second pin-break
        # ruling names another story, so that it is no copy of the first, which the pin break consumed.
        if due == _PIN_BREAK:
            _declare(host.fixture, _PIN_BREAK, segment=host.segment, story="61-2-sample-story")
            later = host.launch()
        else:
            later = host.launch(due)
        return later, first["interpreter"], {**old, "gh": None, "gh_real_path": None}, []

    return case


_CHANGE_CASES = {
    "first-launch-prints-no-change": _first_launch,
    "each-recorded-path-kept-while-it-exists": _kept_while_each_exists(_BOUNDARY),
    "each-recorded-path-kept-at-a-pin-break": _kept_while_each_exists(_PIN_BREAK),
    "interpreter-start-path-gone": _interpreter_start_path_gone,
    "interpreter-real-path-changed": _interpreter_real_path_changed,
    "git-path-gone": _git_path_gone,
    "git-path-gone-launched-from-the-repository": _git_path_gone_launched_from_the_repository,
    "git-path-now-a-folder": _git_path_that_cannot_start("folder", _BOUNDARY),
    "git-path-now-a-folder-at-a-pin-break": _git_path_that_cannot_start("folder", _PIN_BREAK),
    "git-path-now-a-file-that-cannot-run": _git_path_that_cannot_start("file", _BOUNDARY),
    "git-path-now-a-file-that-cannot-run-at-a-pin-break": _git_path_that_cannot_start("file", _PIN_BREAK),
    "git-real-path-changed": _git_real_path_changed,
    "gh-path-gone": _gh_path_gone(_BOUNDARY),
    "gh-path-gone-at-a-pin-break": _gh_path_gone(_PIN_BREAK),
    "gh-path-a-link-to-nothing": _gh_path_a_link_to_nothing,
    "gh-real-path-changed": _gh_real_path_changed,
    "gh-gone-from-path": _gh_gone_from_path,
    "gh-found-where-it-was-absent": _gh_found_where_it_was_absent,
    "gh-kept-from-the-latest-entry-that-holds-it": _gh_kept_from_the_latest_entry,
    "gh-kept-past-a-later-entry-holding-it-absent": _gh_kept_past_an_entry_holding_it_absent,
    "gh-gone-printed-once-then-a-pin-break": _gh_gone_printed_once(_PIN_BREAK),
    "gh-gone-printed-once-then-a-boundary-launch": _gh_gone_printed_once(_BOUNDARY),
}


@pytest.mark.parametrize("case", list(_CHANGE_CASES))
def test_change_printed(case, launch_repository, tmp_path, monkeypatch):
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(launch_repository.state_base))
    host = _Host(launch_repository, tmp_path)

    launch, interpreter, paths, changes = _CHANGE_CASES[case](host)

    printed = {"interpreter": launch["interpreter"], "tool_paths": launch["tool_paths"], "changes": launch.get("changes")}
    assert printed == {"interpreter": interpreter, "tool_paths": paths, "changes": changes}
    # What it printed is what the current segment's record holds now.
    assert _recorded(launch_repository) == {**launch["interpreter"], **launch["tool_paths"]}


# An operator's own allow rule of the kernel start form, for an interpreter no launch of the repository recorded.
_OPERATOR_KERNEL_RULE = "Bash('/sample/operator python/python3' -I -S -B:*)"


def test_allow_rule_replaced_where_a_record_holds_its_start_path(launch_repository, tmp_path, monkeypatch):
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(launch_repository.state_base))
    host = _Host(launch_repository, tmp_path)
    settings_file = launch_repository.repo / ".claude" / "settings.local.json"
    settings_file.parent.mkdir(exist_ok=True)
    settings_file.write_text(json.dumps({"permissions": {"allow": [_OPERATOR_KERNEL_RULE]}}), encoding="utf-8")
    host.gh_on_path()
    first = host.launch()
    # The recorded start path gone: a later launch chooses another interpreter and arms on it.
    (host.fixture.python / host.fixture.minor).unlink()
    other = host.link(host.tmp / "other-python" / host.fixture.minor, host.fixture.interpreter)
    host.stand_in_uv(other)
    later = host.launch(_BOUNDARY, ahead=True)

    old, new = first["interpreter"]["start_path"], later["interpreter"]["start_path"]
    assert new == str(other) != old
    rules = [rule for rule in json.loads(settings_file.read_text(encoding="utf-8"))["permissions"]["allow"] if rule.endswith(" -I -S -B:*)")]
    # The first launch's rule, whose start path its record holds, is replaced; the operator's own stays.
    assert rules == [_OPERATOR_KERNEL_RULE, f"Bash({shlex.quote(new)} -I -S -B:*)"], rules


@pytest.mark.parametrize("due", [_BOUNDARY, _PIN_BREAK])
def test_version_change_printed(due, launch_repository, tmp_path, monkeypatch):
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(launch_repository.state_base))
    host = _Host(launch_repository, tmp_path)
    # A stand-in interpreter named for its minor, which answers the version a file holds, and a uv that names it.
    version = tmp_path / "sample-python-version"
    version.write_text("3.11.9\n", encoding="utf-8")
    answer = '{"version": "%s", ' + _PREFIXES + "}"
    python = _script(tmp_path / "sample-python" / "python3.11", f"read -r version < '{version}'\nprintf '{answer}\\n' \"$version\"\n")
    host.stand_in_uv(python)
    first = host.launch(ahead=True)
    recorded = {"start_path": str(python), "real_path": os.path.realpath(python), "version": "3.11.9"}
    assert first["interpreter"] == recorded

    # A patch update: the same start path and real path, another version.
    version.write_text("3.11.10\n", encoding="utf-8")
    later = host.launch(due, ahead=True)

    printed = {"interpreter": later["interpreter"], "changes": later.get("changes")}
    assert printed == {"interpreter": {**recorded, "version": "3.11.10"}, "changes": [_change("version", "3.11.9", "3.11.10")]}
