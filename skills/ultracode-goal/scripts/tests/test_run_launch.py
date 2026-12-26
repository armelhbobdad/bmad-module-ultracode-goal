#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the launch of a UCG run, `run_launch.py`: what it records.

On a repository a segment launch pinned, the launch takes the handoff slot
UCG's guard wrote for its own call and records which session and which `claude`
process the run is: one run record, `runs/<run id>.json` under the state root,
and one launch entry in the run-history chain of the git common dir. The Epic
branch it puts the checkout on is `test_run_launch_branch.py`'s subject, its
refusal with no slot `test_run_launch_refusal.py`'s, and the other runs it finds
`test_gone_runs.py`'s.

- `test_writes_run_record_and_chain`: every field of the record and of the
  launch entry, for each profile and each mode, and the JSON it prints.
- `test_entry_repeats_epic_checkout_and_profile`: the launch entry repeats the
  Epic, the checkout and the gate profile of the run record, and a record that
  differs from it in one of the three, or lacks it, reads as lost.
- `test_checkout_is_the_top_of_the_one_it_ran_in`: launched from a subfolder of
  a linked worktree, the record names that worktree's top.
- `test_no_argument_names_a_session`: a launch given a session id exits 2,
  writes nothing and leaves its slot.
- `test_arguments_it_does_not_take`: so does one with no Epic id, profile or
  mode, or with one of another name.
- `test_headless_sticky`: a session a run record of the segment names as
  headless, by its session id or by its process, is recorded headless by a
  later launch that claims attended, whatever another session launched before
  its first launch or between the two.
- `test_headless_named_once_is_enough`: so it is where the run record alone, or
  the launch entry alone, still names it.
- `test_attended_where_no_record_of_the_segment_says_headless`: the session's
  own attended run, another session's headless run, a process that had the same
  pid or the same start time alone, and a headless run of another segment
  change nothing.
- `test_record_outside_tree_and_pin`: the record lies outside the work tree,
  and no manifest input reads otherwise after the launch.
- `test_record_that_cannot_be_written_ends_its_run`: a launch that cannot write
  its record exits 1, its launch entry written and closed again, so the same
  call made again leaves one open run; where the end cannot be written either,
  the refusal names the entry left open.
- `test_launch_cut_off_before_its_record_is_closed`: a launch killed between its
  two writes, whose session makes the call again, leaves one open run too.
- `test_state_root_gone_under_the_lock`: a launch, and an end, whose state root
  goes while they wait for the lock and cannot be made again refuse in words.
- `test_refused_where_the_records_cannot_be_read`: no segment, no pin or no
  run-history chain that reads exits 1 and writes no record and no entry.
- `test_refused_where_no_record_can_lie`: so does a launch outside a repository,
  and one whose state root cannot be placed.
- `test_two_launches_in_one_second_get_two_ids` and
  `test_waits_for_another_launch`: two launches mix nothing up.
- `test_preflight_stage_makes_the_launch_call`: the Preflight stage makes the
  call once, with the arguments the script takes, in its remediation pass.

Each call is made as `launched_run.py` says. Every name, key and value is
invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from launched_run import (
    _CLAUDE_CODE,
    _EPIC,
    _HELD,
    _KERNEL_FLAGS,
    _Pinned,
    _SCRIPTS,
    _STAMP,
    _git_helper,
    _plain_start,
    _printed,
    _records,
    _stand_in,
    _time_in,
)

_RUN_ID = re.compile(r"epic-61-\d{8}T\d{6}Z")


# ---------------------------------------------------------------------------
# The run record and the launch entry
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(("profile", "mode"), [("light", "attended"), ("production", "headless")])
def test_writes_run_record_and_chain(profile, mode, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    before = datetime.now(timezone.utc)
    seen = pinned.launched(pinned.call(pinned.words(mode=mode, profile=profile)))
    [(name, record)] = pinned.records().items()
    run_id = record["run_id"]
    assert _RUN_ID.fullmatch(run_id) and name == f"{run_id}.json"
    assert before.strftime(_STAMP) <= run_id.rpartition("-")[2] <= datetime.now(timezone.utc).strftime(_STAMP)
    written_at = _time_in(record, before)
    assert record == {
        "schema": 1,
        "run_id": run_id,
        "segment": pinned.segment,
        "epic": _EPIC,
        "session_id": _stand_in().SESSION_ID,
        "pid": seen.pid,
        "start_time": seen.start_time,
        "checkout": os.path.realpath(pinned.repo),
        "mode": mode,
        "claude_code_version": _CLAUDE_CODE,
        "gate_profile": profile,
        "written_at": written_at,
    }
    assert pinned.chain() == [
        {
            "schema": 1,
            "entry": "run-launch",
            "run_id": run_id,
            "segment": pinned.segment,
            "session_id": _stand_in().SESSION_ID,
            "pid": seen.pid,
            "start_time": seen.start_time,
            "mode": mode,
            "epic": _EPIC,
            "checkout": os.path.realpath(pinned.repo),
            "gate_profile": profile,
            "pin_digest": json.loads((pinned.copies / "pin.json").read_text(encoding="utf-8"))["pin_digest"],
            "written_at": written_at,
        }
    ]
    name, tip = pinned.on()
    branch = {"name": name, "tip": tip, "created": False}
    assert json.loads(seen.done.stdout) == {"run": record, "closed": [], "epic_branch": branch}
    assert _stand_in().slots(pinned.slots) == {}


# Each field of the run record that says whose folders and whose gate the run has, and another value a record could hold.
_REPEATED = {"epic": "62", "checkout": "/sample/checkout", "gate_profile": "production"}


@pytest.mark.parametrize("case", ["in-the-entry", *(f"{field}-{how}" for field in _REPEATED for how in ("changed", "left-out"))])
def test_entry_repeats_epic_checkout_and_profile(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    records, session = _records(), {"session_id": _stand_in().SESSION_ID}
    pinned.launched(pinned.call())
    [(name, record)], [entry] = pinned.records().items(), pinned.chain()
    assert {field: entry.get(field) for field in _REPEATED} == {"epic": _EPIC, "checkout": os.path.realpath(pinned.repo), "gate_profile": "light"}
    assert {field: record[field] for field in _REPEATED} == {field: entry[field] for field in _REPEATED}
    common_dir = pinned.repo / ".git"
    # The record as the launch wrote it is the run's, by what it holds and by what the run's own end finds.
    assert records.run_of(common_dir, session, None) == record and records.record_fault(common_dir, entry) is None
    if case == "in-the-entry":
        assert _printed(pinned.launched(pinned.call([str(pinned.script), "--end"])).done.stdout)[0]["ended"] == record["run_id"]
        return
    field, _dash, how = case.partition("-")
    changed = {**record, field: _REPEATED[field]}
    held = changed if how == "changed" else {key: value for key, value in record.items() if key != field}
    (pinned.runs / name).write_text(json.dumps(held), encoding="utf-8")
    # The record of no other field differs, so the one that was changed is what makes it lost, and it is the one told.
    fault = records.record_fault(common_dir, entry)
    recorded = json.dumps(held[field]) if field in held else None
    assert fault.differences == [{"field": field, "launched": json.dumps(entry[field]), "recorded": recorded}] and fault.unread is None
    assert records.launched_record(common_dir, entry) is None and records.run_of(common_dir, session, None) is None
    [told] = _printed(pinned.launched(pinned.call([str(pinned.script), "--end"])).done.stdout)
    assert (told["ended"], told["story_outcome"], pinned.chain()) == (None, None, [entry])


def test_checkout_is_the_top_of_the_one_it_ran_in(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    # One checkout at a time can be on the Epic branch, and this run's is the worktree.
    _git_helper().git(pinned.repo, "switch", "-q", "main")
    worktree = tmp_path / "sample-worktree"
    _git_helper().git(pinned.repo, "worktree", "add", "-q", "--detach", str(worktree))
    subfolder = worktree / "sample-folder"
    subfolder.mkdir()
    pinned.launched(pinned.call(cwd=subfolder))
    [record] = pinned.records().values()
    assert record["checkout"] == os.path.realpath(worktree)


# ---------------------------------------------------------------------------
# The arguments of a launch
# ---------------------------------------------------------------------------


def test_no_argument_names_a_session(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    before = pinned.files()
    done = pinned.session(pinned.call([*pinned.words(), "--session-id", "another-session"])).done
    assert (done.returncode, done.stdout) == (2, "")
    assert "--session-id" in done.stderr
    # The slot the guard wrote, its folders and its lock: nothing of the script's.
    assert len(_stand_in().slots(pinned.slots)) == 1
    added = [Path(path) for path in pinned.files().keys() - before.keys()]
    assert [path for path in added if not path.is_relative_to(pinned.runs)] == []
    assert pinned.records() == {}


# Each option a launch takes, and the value another name gives it: None where the option is left out.
_ARGUMENTS = [
    (option, value)
    for option, name in (("--epic", "../sample"), ("--profile", "sample-profile"), ("--mode", "sample-mode"))
    for value in (None, name)
]


@pytest.mark.parametrize(
    ("option", "value"), _ARGUMENTS, ids=[f"{option[2:]}-{'left-out' if value is None else 'of-another-name'}" for option, value in _ARGUMENTS]
)
def test_arguments_it_does_not_take(option, value, tmp_path):
    given = {"--epic": _EPIC, "--profile": "light", "--mode": "attended", option: value}
    done = _plain_start([word for name, held in given.items() if held is not None for word in (name, held)], tmp_path)
    assert (done.returncode, done.stdout) == (2, ""), done.stderr
    assert option in done.stderr.splitlines()[-1] and "Traceback" not in done.stderr


# ---------------------------------------------------------------------------
# Headless stays headless
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("named", "other"),
    [
        ("by-session-id", None),
        ("by-process", None),
        ("by-session-id", "between-the-two"),
        ("by-process", "between-the-two"),
        ("by-process", "before-the-first"),
    ],
    ids=[
        "by-session-id",
        "by-process",
        "by-session-id-another-session-between",
        "by-process-another-session-between",
        "by-process-another-session-first",
    ],
)
def test_headless_sticky(named, other, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    headless, attended = pinned.words(mode="headless"), pinned.words(mode="attended")
    # Another session, which launches its own run attended while the first one's is open.
    others = [f"{pinned.elsewhere(pinned.call(attended, session_id='third-sample-session'))} >&2"]
    first = [*(others if other == "before-the-first" else []), pinned.call(headless), *(others if other == "between-the-two" else [])]
    if named == "by-session-id":  # the session resumed: its id in another process
        pinned.launched(*first)
        seen = pinned.launched(pinned.call(attended))
    else:  # one process whose session id is another one by the second call
        seen = pinned.launched(*first, pinned.call(attended, session_id="another-sample-session"))
    records = [record for record in pinned.records().values() if record["session_id"] != "third-sample-session"]
    assert (len(records), len(pinned.records())) == (2, 2 if other is None else 3)
    assert (records[0]["session_id"] == records[1]["session_id"]) == (named == "by-session-id")
    assert (records[0]["pid"] == records[1]["pid"]) == (named == "by-process")
    assert [record["mode"] for record in records] == ["headless", "headless"]
    launches = [entry for entry in pinned.chain() if entry["entry"] == "run-launch"]
    modes = ["attended" if entry["session_id"] == "third-sample-session" else "headless" for entry in launches]
    assert [entry["mode"] for entry in launches] == modes
    assert json.loads(seen.done.stdout.partition("\n}\n")[2] or seen.done.stdout)["run"]["mode"] == "headless"


@pytest.mark.parametrize("named_by", ["the-launch-entry-alone", "the-run-record-alone"])
def test_headless_named_once_is_enough(named_by, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.launched(pinned.call(pinned.words(mode="headless")))
    [name] = pinned.records()
    (pinned.runs / name if named_by == "the-launch-entry-alone" else pinned.chain_file).unlink()
    seen = pinned.launched(pinned.call(pinned.words(mode="attended")))
    assert json.loads(seen.done.stdout)["run"]["mode"] == "headless"


# An earlier run that is no reason to record the next launch headless, and the mode it had.
_EARLIER = {
    "this-session-attended": "attended",
    "another-session": "headless",
    "another-process-of-the-same-pid": "headless",
    "another-process-of-the-same-start-time": "headless",
    "another-segment": "headless",
}
# Gives the one run on record one field of the `claude` process of the session about to launch.
_SHARED_FIELD = """\
import json
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[2])
from lib import ucg_records

claude = ucg_records.process_entry(int(sys.argv[3]))
for path in [Path({chain!r}), *Path(sys.argv[1]).parent.glob("*.json")]:
    held = json.loads(path.read_text())
    assert held[{field!r}] != getattr(claude, {field!r})
    path.write_text(json.dumps(dict(held, {field}=getattr(claude, {field!r}))) + "\\n")
"""


@pytest.mark.parametrize("earlier", list(_EARLIER))
def test_attended_where_no_record_of_the_segment_says_headless(earlier, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    changed = {} if earlier in ("this-session-attended", "another-segment") else {"session_id": "another-sample-session"}
    pinned.launched(pinned.call(pinned.words(mode=_EARLIER[earlier]), **changed))
    edit = ""
    if earlier == "another-segment":
        pinned.change(segment="seg-20260101T000000Z")
    elif earlier.startswith("another-process-of"):
        field = "pid" if earlier.endswith("pid") else "start_time"
        edit = _SHARED_FIELD.format(chain=str(pinned.chain_file), field=field)
    seen = pinned.launched(pinned.call(pinned.words(mode="attended")), edit=edit)
    assert json.loads(seen.done.stdout)["run"]["mode"] == "attended"
    assert sorted(record["mode"] for record in pinned.records().values()) == sorted([_EARLIER[earlier], "attended"])


# ---------------------------------------------------------------------------
# Where the record lies
# ---------------------------------------------------------------------------

# Prints the hash of each manifest input of the project and the segment it is given.
_MANIFEST = """\
import json
import sys

sys.path.insert(0, sys.argv[1])
from lib import pin_common

print(json.dumps({name: held["sha256"] for name, held in pin_common.manifest(sys.argv[2], sys.argv[3])["inputs"].items()}))
"""


def test_record_outside_tree_and_pin(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)

    def inputs() -> dict:
        given = [sys.executable, "-c", _MANIFEST, str(_SCRIPTS), str(pinned.repo), pinned.segment]
        done = subprocess.run(given, env=pinned.env, capture_output=True, text=True, timeout=120)
        assert done.returncode == 0, done.stderr
        return json.loads(done.stdout)

    before = inputs()
    seen = pinned.launched(pinned.call())
    run_id = json.loads(seen.done.stdout)["run"]["run_id"]
    # The temporary folder holds the repository, the home folder and the state root.
    [written] = {os.path.realpath(path) for path in tmp_path.rglob(f"{run_id}.json")}
    assert not Path(written).is_relative_to(os.path.realpath(pinned.repo))
    # Every file of a folder the manifest hashes counts in that input's hash, so one written there would change it.
    after = inputs()
    assert before and [name for name in before.keys() | after.keys() if before.get(name) != after.get(name)] == []


# ---------------------------------------------------------------------------
# A launch cut off, refused, or beside another one
# ---------------------------------------------------------------------------


def _entries(pinned: _Pinned) -> list[tuple[str, str | None]]:
    """The kind and the reason of each entry of the chain."""
    return [(entry["entry"], entry.get("reason")) for entry in pinned.chain()]


# Ends a run id stands in the chain as: a launch entry, then its end as a run whose record is lost.
_LOST_AND_CLOSED = [("run-launch", None), ("run-end", "record-lost")]


def test_record_that_cannot_be_written_ends_its_run(launch_repository, tmp_path):
    if os.geteuid() == 0:
        pytest.skip("root writes in a folder that refuses writes")
    pinned = _Pinned(launch_repository, tmp_path)
    words = pinned.words()
    # The folder of the run records takes no new file once the guard has written the slot below it.
    closed, opened = (f"/bin/chmod {mode} {shlex.quote(str(pinned.runs))}" for mode in ("555", "755"))
    refused = f"{{ {pinned.command(words)} || test $? = 1; }}"
    seen = pinned.launched(pinned.guard(words), closed, refused, opened, pinned.call())
    said = " ".join(seen.done.stderr.split())
    assert "Traceback" not in said and "run the launch again" in said
    [launched] = _printed(seen.done.stdout)
    first, end, second = pinned.chain()
    assert _entries(pinned) == [*_LOST_AND_CLOSED, ("run-launch", None)]
    assert end["run_id"] == first["run_id"] and first["run_id"] in said and str(pinned.runs) in said
    # One run is open, the second, and the launch that began it found nothing to close.
    assert (launched["run"]["run_id"], launched["closed"]) == (second["run_id"], [])
    assert list(pinned.records()) == [f"{second['run_id']}.json"]


def test_entry_left_open_is_named(launch_repository, tmp_path, monkeypatch):
    pinned = _Pinned(launch_repository, tmp_path)
    library = _records()
    import run_launch
    from lib import record_io

    monkeypatch.setattr(os, "environ", pinned.env)
    monkeypatch.chdir(pinned.repo)
    append = record_io.append

    def full(path, record):
        """The disk that holds the launch entry and no more."""
        if record["entry"] == "run-end":
            raise OSError(28, "No space left on device", str(path))
        append(path, record)

    def no_record(common_dir, record):
        raise OSError(28, "No space left on device", "sample-record")

    monkeypatch.setattr(record_io, "append", full)
    monkeypatch.setattr(library, "write_run_record", no_record)
    args = argparse.Namespace(epic=_EPIC, profile="light", mode="attended", base=None)
    with pytest.raises(run_launch.LaunchRefused) as refused:
        run_launch._launch(args, library.find_common_dir(), "sample-session", library.process_entry(os.getpid()))
    [entry] = pinned.chain()
    said = str(refused.value)
    assert entry["run_id"] in said and str(pinned.chain_file) in said and "stays open" in said
    assert said.count("No space left on device") == 2


def test_launch_cut_off_before_its_record_is_closed(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    # What a launch killed after its first write leaves: its entry, and no record.
    cut_off = f"/bin/rm {shlex.quote(str(pinned.runs))}/*.json"
    seen = pinned.launched(pinned.call(), cut_off, pinned.call())
    first, _, second = pinned.chain()
    assert _entries(pinned) == [*_LOST_AND_CLOSED, ("run-launch", None)]
    assert first["pid"] == second["pid"]
    assert _printed(seen.done.stdout)[1]["closed"] == [{"run_id": first["run_id"], "reason": "record-lost"}]


# Holds the launch lock while the call it is given starts and waits for it, and takes the state root away meanwhile,
# in a folder that then takes no other.
_ROOT_GONE = _HELD.replace(
    "    print(",
    "    import shutil\n"
    "    shutil.rmtree(os.path.dirname(lock))\n"
    "    os.chmod(os.path.dirname(os.path.dirname(lock)), 0o555)\n"
    "    print(",
)


@pytest.mark.parametrize("call", ["a-launch", "an-end"])
def test_state_root_gone_under_the_lock(call, launch_repository, tmp_path):
    if os.geteuid() == 0:
        pytest.skip("root writes in a folder that refuses writes")
    assert _ROOT_GONE != _HELD
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.launched(pinned.call())
    words = pinned.words() if call == "a-launch" else [str(pinned.script), "--end"]
    files = [str(pinned.state_root / "launch.lock"), str(pinned.chain_file)]
    holding = shlex.join([sys.executable, "-c", _ROOT_GONE, *files, pinned.start, *_KERNEL_FLAGS, *words])
    done = pinned.session(pinned.guard(words), holding).done
    pinned.state_root.parent.chmod(0o755)
    assert (done.returncode, done.stdout) == (1, "")
    assert "Traceback" not in done.stderr and f"could not make its state root {pinned.state_root}" in done.stderr
    assert not pinned.state_root.exists() and _entries(pinned) == [("run-launch", None)]


# What cannot be read when the launch starts: the program run before it, on the slots folder.
_UNREADABLE = {
    "no-segment": ("shutil.rmtree(state / 'segments')", "preflight_check.py"),
    "no-pin": ("(copies / 'pin.json').write_text('{')", "preflight_check.py"),
    "no-chain": ("(copies / 'run-history.jsonl').write_text('sample\\n{\"schema\": 1}\\n')", "run-history.jsonl"),
}


@pytest.mark.parametrize("case", list(_UNREADABLE))
def test_refused_where_the_records_cannot_be_read(case, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    words = pinned.words()
    damage, named = _UNREADABLE[case]
    program = (
        f"import shutil; from pathlib import Path; state, copies = Path({str(pinned.state_root)!r}), Path({str(pinned.copies)!r}); {damage}"
    )
    done = pinned.session(pinned.guard(words), shlex.join([sys.executable, "-c", program]), pinned.command(words)).done
    assert (done.returncode, done.stdout) == (1, ""), done.stderr
    assert named in done.stderr and "Traceback" not in done.stderr
    assert "run the launch again" in done.stderr
    assert pinned.records() == {}
    if case == "no-chain":
        assert pinned.chain_file.read_text(encoding="utf-8") == 'sample\n{"schema": 1}\n'
    else:
        assert not pinned.chain_file.exists()


@pytest.mark.parametrize("case", ["outside-a-repository", "a-state-root-that-cannot-be-placed"])
def test_refused_where_no_record_can_lie(case, tmp_path):
    folder, variables, said = tmp_path, {}, "no .git at or above"
    if case == "a-state-root-that-cannot-be-placed":
        folder = _git_helper().init(tmp_path / "sample-repository")
        variables, said = {"ULTRACODE_STATE_ROOT": "sample-folder"}, "not an absolute path"
    done = _plain_start(["--epic", _EPIC, "--profile", "light", "--mode", "attended"], folder, **variables)
    assert (done.returncode, done.stdout) == (1, "")
    assert said in done.stderr and "Traceback" not in done.stderr


@pytest.mark.parametrize("held_by", ["the-run-records", "the-chain"])
def test_two_launches_in_one_second_get_two_ids(held_by, launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    pinned.launched(pinned.call())
    [record] = pinned.records().values()
    now = datetime.now(timezone.utc)
    taken = [f"epic-{_EPIC}-{(now + timedelta(seconds=more)).strftime(_STAMP)}" for more in range(120)]
    if held_by == "the-run-records":
        for run_id in taken:
            (pinned.runs / f"{run_id}.json").write_text(json.dumps(dict(record, run_id=run_id)), encoding="utf-8")
    else:
        with open(pinned.chain_file, "a", encoding="utf-8") as chain:
            chain.writelines(json.dumps({"schema": 1, "entry": "run-end", "run_id": run_id}) + "\n" for run_id in taken)
    seen = pinned.launched(pinned.call())
    last = now + timedelta(seconds=120)
    assert json.loads(seen.done.stdout)["run"]["run_id"] == f"epic-{_EPIC}-{last.strftime(_STAMP)}"


def test_waits_for_another_launch(launch_repository, tmp_path):
    pinned = _Pinned(launch_repository, tmp_path)
    words = pinned.words()
    files = [str(pinned.state_root / "launch.lock"), str(pinned.chain_file)]
    holding = shlex.join([sys.executable, "-c", _HELD, *files, pinned.start, *_KERNEL_FLAGS, *words])
    seen = pinned.launched(pinned.guard(words), holding)
    assert "no chain yet" in seen.done.stderr
    assert len(pinned.chain()) == 1


# ---------------------------------------------------------------------------
# The stage that launches a run
# ---------------------------------------------------------------------------


def test_preflight_stage_makes_the_launch_call():
    text = (_SCRIPTS.parent / "references" / "preflight.md").read_text(encoding="utf-8")
    call = (
        "<start path> -I -S -B {skill-root}/scripts/run_launch.py --epic <id> --profile <production|light> "
        "--mode <attended|headless>"
    )
    assert text.count("/scripts/run_launch.py") == 1
    assert text.index("## 2. Auto-remediation pass") < text.index(f"\n{call}") < text.index("## 3. ")
