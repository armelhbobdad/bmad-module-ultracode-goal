"""Repositories with the records the boundary summary reads, for the tests of the summary and of its view in
`/ucg-status`.

- `Records` is a repository whose records the test writes itself, in this process, each through the kernel's own writer
  and in the order the launch, the pin break and `rearm.py` write them, so that a test sets every value: the UCG
  version of the pin, the interpreter and tool paths, the times, the approvals of the local settings file, and where a
  launch stops. No git runs: its `.git` is the folder git lays out.
- `filled` is a repository whose records the kernel's own scripts wrote, started as processes: two segment launches
  from a copy UCG's installer would leave, a remediation commit, a pin break asked for through its step, a re-arm, and
  two decisions and an approval after them. Every section of the summary lists something there.
- `told` runs a kernel script below an audit hook and returns what the process did: each file it opened and how, and
  each other event the hook saw.
- `within` ends a block that still runs after a number of seconds, a read that waits on a pipe in it among them.
- `on_a_stack_of` makes a call on a stack of a size of its own, for what depends on how deep Python's JSON reader goes.

The kernel's modules are loaded inside the functions, never at file level. Every name, key and value is invented.

Stdlib only.
"""

from __future__ import annotations

import concurrent.futures
import contextlib
import json
import os
import signal
import subprocess
import sys
import threading
import types
from pathlib import Path

_TESTS = Path(__file__).resolve().parent
_SCRIPTS = _TESTS.parent
KERNEL_FLAGS = ("-I", "-S", "-B")
# The interpreter the tests run on, by its real path: what a script started in the kernel start form runs on.
INTERPRETER = os.path.realpath(getattr(sys, "_base_executable", sys.executable))
# The segments a test writes, in order.
FIRST, SECOND, THIRD = "seg-20260101T000000Z", "seg-20260102T000000Z", "seg-20260103T000000Z"
# What step 3 of a launch records: a `gh` that is not on PATH is recorded as null.
FIELDS = {
    "start_path": INTERPRETER,
    "real_path": INTERPRETER,
    "version": "3.11.9",
    "git": "/opt/sample-tools/bin/git",
    "git_real_path": "/opt/sample-tools/libexec/git",
    "gh": None,
    "gh_real_path": None,
}
_INTERPRETER_FIELDS = ("start_path", "real_path", "version")
# The approval the local settings file of a repository holds before its first launch.
APPROVED = "Bash(sample-tool:*)"
# The approval saved in the segment `filled` leaves.
SAVED = "Bash(sample-new:*)"


def library() -> types.SimpleNamespace:
    """The kernel's modules the tests write and read records with."""
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from lib import launch_steps, pin_common, record_io, ucg_records

    return types.SimpleNamespace(launch_steps=launch_steps, pin_common=pin_common, record_io=record_io, ucg_records=ucg_records)


def digest(number: int) -> str:
    """An invented sha256, a different one for each number."""
    return f"{number:064x}"


class TimeLimit(BaseException):
    """A block that ran past its time: no `except Exception` of the code it runs holds it back."""


@contextlib.contextmanager
def within(seconds: float):
    """Raise TimeLimit inside the block once it has run for `seconds`, and each second after while it still runs: a read
    that waits on a pipe ends there."""

    def fired(_number, _frame):
        raise TimeLimit(f"still running after {seconds} s")

    held = signal.signal(signal.SIGALRM, fired)
    signal.setitimer(signal.ITIMER_REAL, seconds, 1)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, held)


def on_a_stack_of(mebibytes: int, call):
    """What `call` gives, or raises, in a thread with a stack of that size. From Python 3.14 on, the JSON reader goes as deep
    as the stack it runs on lets it before it raises RecursionError, and a process has the stack `ulimit -s` gives it, which
    is another on another machine."""
    held = threading.stack_size(mebibytes << 20)
    try:
        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            return pool.submit(call).result()
    finally:
        threading.stack_size(held)


def at(second: int) -> str:
    """An invented time, a later one for each later second."""
    return f"2026-01-01T00:{second // 60:02d}:{second % 60:02d}Z"


class Records:
    """A repository at `folder`, pinned by the launches the test writes. The base of the state roots lies beside it."""

    def __init__(self, folder: Path, monkeypatch):
        self.repo, self.state_base = folder / "repository", folder / "state-base"
        for name in ("objects", "refs"):
            (self.repo / ".git" / name).mkdir(parents=True)
        (self.repo / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
        monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(self.state_base))
        self.common = os.path.realpath(self.repo / ".git")
        self.segment = ""
        self.fields = dict(FIELDS)
        self._pins = 0
        self.approve(APPROVED)

    def settings(self, checkout: Path | None = None) -> Path:
        """The local settings file of `checkout`, the repository's own when None."""
        return Path(os.path.realpath(checkout or self.repo)) / ".claude" / "settings.local.json"

    def approve(self, *rules: object, checkout: Path | None = None) -> Path:
        """Make `rules` the whole `permissions.allow` list of the local settings file of `checkout`; that file."""
        path = self.settings(checkout)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"permissions": {"allow": list(rules)}}), encoding="utf-8")
        return path

    def armed(self) -> dict:
        """The two fields of what armed the hooks here, which the entry of a launch, a pin break and a re-arm holds."""
        return library().launch_steps.armed_fields(self.repo)

    def path(self, kind: str, **parts) -> Path:
        return library().ucg_records.record_path(kind, self.common, **parts)

    @property
    def pins(self) -> list[Path]:
        """The two pin copies, the common dir's first."""
        return [self.path("pin-copy-1"), self.path("pin-copy-2")]

    @property
    def histories(self) -> list[Path]:
        """The two pin-history copies, the common dir's first."""
        return [self.path("pin-history-copy"), self.path("pin-history")]

    def kept(self, segment: str) -> list[Path]:
        """The two pin-history copies the launch of `segment` kept under its dated name, the common dir's first."""
        date = segment.removeprefix("seg-")
        return [self.path("old-pin-history-copy", date=date), self.path("old-pin-history", date=date)]

    @property
    def log(self) -> Path:
        return self.path("step-log")

    def record(self, segment: str | None = None) -> Path:
        return self.path("segment-record", segment_id=segment or self.segment, name="segment")

    def listing(self, segment: str | None = None) -> Path:
        return self.path("segment-record", segment_id=segment or self.segment, name="step-log-listing")

    def tip(self, segment: str | None = None) -> Path:
        return self.path("tip-record", segment_id=segment or self.segment)

    @property
    def segments(self) -> Path:
        """The folder every segment's folder lies in."""
        return self.path("segment-record", segment_id="any", name="any").parent.parent

    def append(self, path: Path, *entries: dict) -> None:
        """Each of `entries` at the end of the log at `path`, as UCG writes a line."""
        path.parent.mkdir(parents=True, exist_ok=True)
        for entry in entries:
            library().record_io.append(path, {"schema": 1, **entry})

    def by_hand(self, path: Path, *lines: str) -> None:
        """Each of `lines` at the end of the file at `path`, as a person adds one."""
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as log:
            log.writelines(f"{line}\n" for line in lines)

    def decision(self, second: int, answer: str = "Sample answer.\n", **fields) -> dict:
        """A step-log entry as `resolve_write.py` leaves one, `fields` over its own."""
        written = {"entry": "sample-decision", "written_at": at(second), "session_id": "sample-session", "records": [], "answer": answer}
        entry = {"schema": 1, **written, **fields}
        self.append(self.log, entry)
        return entry

    def _entry_of(self, names, changed: dict) -> dict:
        self.fields.update({"version" if name == "interpreter_version" else name: value for name, value in changed.items()})
        return {name: self.fields[name] for name in self.fields if name in names}

    def _next_pin(self) -> str:
        self._pins += 1
        return digest(self._pins)

    def _history(self, entry: dict) -> tuple[dict, str]:
        return entry, library().pin_common.entry_hash(entry)

    def _pin(self, pinned: str, version: str, entries: list[dict], keeps: bool = False) -> None:
        pin_common = library().pin_common
        inputs = {"digest": pinned, "inputs": {"sample-input": {"sha256": digest(99)}}}
        pin_common.write_pin(self.common, inputs, segment_id=self.segment, ucg_version=version)
        # As a launch that reads a broken-state ruling does, each copy there is kept under its segment's dated name.
        for path, dated in zip(self.histories, self.kept(self.segment)) if keeps else ():
            if os.path.lexists(path):
                os.link(path, dated)
                os.unlink(path)
        for entry in entries:
            pin_common.append_history(self.common, entry)

    def launch(
        self,
        segment: str,
        second: int,
        *,
        version: str = "9.0.0",
        reason: str = "boundary-re-pin",
        opt_in: list | None = None,
        keeps: bool = False,
        consumed: tuple = (),
        stops: str = "",
        **changed,
    ) -> str:
        """The records of a launch that opens `segment`, with `changed` over the fields recorded before it (the
        interpreter's version as `interpreter_version`); the digest it pins. With `opt_in` it reads a broken-state
        ruling, and where it `keeps` the pin-history copies it moves them to their dated names first, as such a launch
        does. It `stops` before its `pin` or before its `launch` entry."""
        lib = library()
        since, self.segment = lib.pin_common.last_launch_segment(self.common), segment
        interpreter = {"entry": "interpreter", **self._entry_of(_INTERPRETER_FIELDS, changed), **self.armed()}
        tools = {"entry": "tool-paths", **self._entry_of(set(FIELDS) - set(_INTERPRETER_FIELDS), changed)}
        if since is not None:
            lib.pin_common.level_histories(self.common)
        lib.launch_steps.write_segment_record(self.common, segment, [interpreter, tools])
        _, listed = lib.launch_steps.list_step_log(self.common, segment, since=since)
        pinned, entries = self._next_pin(), []
        if opt_in is not None:
            hashes = {"pin-history": digest(90)}
            if keeps:
                kinds = ("pin-history-copy", "pin-history")
                hashes = {kind: lib.record_io.file_hash(path) if os.path.lexists(path) else None for kind, path in zip(kinds, self.histories)}
            names = {"class": "opt-in", "reason": "broken-state-ruling", "entries": opt_in, "old_copy_hashes": hashes}
            entries.append({"schema": 1, **names, "segment": segment, "written_at": at(second)})
        told = {"class": "launch", "reason": reason, "segment": segment, "ucg_version": version}
        entries.append({"schema": 1, **told, "pin_digest": pinned, "written_at": at(second)})
        carried = [lib.pin_common.entry_hash(entry) for entry in entries]
        writes = {"entry": "pin-write", "reason": reason, "written_at": at(second), "pin_digest": pinned, "pin_history_hashes": carried}
        lib.launch_steps.write_segment_record(self.common, segment, [writes])
        if stops == "pin":
            return pinned
        self.append(self.tip(segment), self.opening(second))
        self._pin(pinned, version, entries, keeps=keeps)
        if stops == "launch":
            return pinned
        done = {"entry": "launch", "reason": reason, "launched_at": at(second), "pin_digest": pinned, "pin_history_hashes": carried}
        done.update(step_log_listing_digest=listed, consumed_step_log_entries=list(consumed))
        done.update(permissions_allow=json.loads(self.settings().read_bytes())["permissions"]["allow"])
        lib.launch_steps.write_segment_record(self.common, segment, [done])
        return pinned

    def opening(self, second: int) -> dict:
        """The tip-record entry a launch opens the current segment with: a commit for its Epic branch and for one of the two
        protected branches, and none for the remote's copies, of which there are none here."""
        tips = {"epic_branch": {"name": "ultracode/epic-61", "tip": digest(80)[:40]}, "protected_branches": {"main": digest(81)[:40], "master": None}}
        return {"entry": "segment-open", "segment": self.segment, "opened_at": at(second), **tips, "remote_tracking": {}}

    def story_start(self, second: int, keys, story: str = "61-1-sample-story") -> None:
        """The tip-record entry of a start of `story` in the current segment that found the program-valued git keys `keys`,
        None where it could not read them, with what the summary reads of such an entry and no more."""
        self.append(self.tip(), {"entry": "story-start", "segment": self.segment, "story": story, "written_at": at(second), "program_valued_git_keys": keys})

    def tip_ruling(self, second: int) -> dict:
        """The tip record of the current segment as a tip ruling writes it anew, in place of the one that stood there, and the
        step-log entry that names it; that entry."""
        lost = {"record": str(self.tip()), "why": "it is gone", "kept": None, "story_starts": "sample words"}
        entry = {"schema": 1, **self.opening(second), "further_epic_branches": {}, "tip_ruling": lost}
        self.tip().unlink(missing_ok=True)
        self.append(self.tip(), entry)
        named, tips = library().launch_steps.named_record(self.common, self.tip(), entry), library().launch_steps.opened_tips(entry)
        return self.decision(second, entry="tip-ruling", segment=self.segment, tips=tips, lost_record=lost, records=[named])

    def pin_break(self, second: int, *, stops: str = "", version: str = "9.0.0", ruling: dict | None = None, **changed) -> tuple[str, str]:
        """The records of a pin break of the current segment; the digests it pins over and pins. It `stops` before its
        pin-`history` entry, or before the entry that closes it, `consumed`."""
        lib = library()
        _, listed = lib.launch_steps.list_step_log(self.common, self.segment, since=self.segment)
        old = json.loads(self.pins[0].read_bytes())["pin_digest"]
        pinned = self._next_pin()
        entry = {"schema": 1, "class": "ruling", "reason": "pin-break", "segment": self.segment, "ucg_version": version}
        entry.update(old_pin_digest=old, new_pin_digest=pinned, written_at=at(second), **(ruling or {}))
        carried = [lib.pin_common.entry_hash(entry)]
        opened = {"entry": "pin-break", "written_at": at(second), "pin_digest": pinned, **self._entry_of(FIELDS, changed), **self.armed()}
        opened.update(step_log_listing_digest=listed, pin_history_hashes=carried)
        writes = {"entry": "pin-write", "reason": "pin-break", "written_at": at(second), "pin_digest": pinned, "pin_history_hashes": carried}
        lib.launch_steps.write_segment_record(self.common, self.segment, [opened, writes])
        self._pin(pinned, version, [] if stops == "history" else [entry])
        if not stops:
            closed = {"entry": "pin-break-consumed", "written_at": at(second), "consumed_step_log_entries": [], "pin_history_hashes": carried}
            lib.launch_steps.write_segment_record(self.common, self.segment, [closed])
        return old, pinned

    def rearm(self, second: int, *, reason: str = "hooks-rearmed", pins: bool = True, version: str = "9.0.0", **changed) -> tuple[str, str]:
        """The records of a re-arm of the current segment, which writes a pin only where it `pins`; the digest it pins
        over, and the one it pins, the same one where it pins nothing."""
        lib = library()
        old = json.loads(self.pins[0].read_bytes())["pin_digest"]
        entry = {"entry": "rearm", "written_at": at(second), **self._entry_of(FIELDS, changed), **self.armed()}
        if not pins:
            lib.launch_steps.write_segment_record(self.common, self.segment, [entry])
            return old, old
        _, listed = lib.launch_steps.list_step_log(self.common, self.segment, since=self.segment)
        pinned = self._next_pin()
        ruling = {"schema": 1, "class": "ruling", "reason": reason, "segment": self.segment, "ucg_version": version}
        ruling.update(old_pin_digest=old, new_pin_digest=pinned, written_at=at(second))
        entry.update(pin_digest=pinned, step_log_listing_digest=listed, pin_history_hashes=[lib.pin_common.entry_hash(ruling)])
        lib.launch_steps.write_segment_record(self.common, self.segment, [entry])
        self._pin(pinned, version, [ruling])
        return old, pinned

    def declaration(self, second: int, *, by_hand: bool = False, **changed) -> str:
        """The records of a boundary declaration of the current segment that the summary reads, as `resolve_write.py`
        writes them: the `boundary` entry of its record, with `changed` over its fields, and the step-log entry that names
        it. `by_hand`, the step-log line alone, as the operator adds one. The hash of that entry, for the launch that
        consumes it."""
        lib, named = library(), []
        if not by_hand:
            entry = {"schema": 1, "entry": "boundary", "segment": self.segment, "declared_at": at(second), "gated_stories": 3}
            entry.update(minimum_gated_stories=3, **changed)
            self.append(self.record(), entry)
            named.append(lib.launch_steps.named_record(self.common, self.record(), entry))
        return lib.pin_common.entry_hash(self.decision(second, entry="boundary-declaration", records=named))

    def remediation(self, second: int, paths: list, **fields) -> dict:
        """The tip-record entry of a remediation commit of the current segment."""
        entry = {"entry": "remediation", "branch": "ultracode/epic-61", "old_tip": digest(second)[:40], "new_tip": digest(second + 1)[:40]}
        entry.update(paths=paths, written_at=at(second), **fields)
        self.append(self.tip(), entry)
        return entry


def everything(records: Records) -> None:
    """The records of two completed launches, with something to list in every section of the second segment's summary."""
    records.decision(1, "Before the first launch.\n")
    records.launch(FIRST, 2, reason="first-launch")
    records.decision(3, "Before the second launch.\n")
    records.launch(SECOND, 4, gh="/opt/sample-tools/bin/gh", gh_real_path="/opt/sample-tools/libexec/gh")
    records.remediation(5, ["sample.txt"])
    records.pin_break(6)
    records.rearm(7)
    records.decision(8, "After the re-arm.\n")
    records.story_start(9, [])
    records.story_start(10, ["core.pager"], story="61-2-sample-later")


# ---------------------------------------------------------------------------
# The records the kernel's own scripts write
# ---------------------------------------------------------------------------

# What the two decisions added after the last pin hold: one as a step records it, one that has nothing but its kind.
LATER_DECISIONS = (
    {"schema": 1, "entry": "sample-decision", "written_at": "2026-01-02T03:04:05Z", "session_id": "sample-session", "answer": "Keep it.\n"},
    {"schema": 1, "entry": "sample-bare-decision"},
)


def installed(fixture, version: str, edit=None) -> Path:
    """The scripts folder of a copy of UCG in the fixture's repository, as the installer of the release `version` leaves
    one, after `edit` changed it."""
    from test_segment_launch import _installed_copy

    scripts = _installed_copy(fixture).parent
    (fixture.repo / "_bmad" / "ucg" / "VERSION").write_text(version + "\n", encoding="utf-8")
    if edit is not None:
        edit(scripts)
    return scripts


def filled(fixture, tmp_path: Path, version: str = "9.0.0", edit=None):
    """The repository the module's docstring describes, pinned from a copy of UCG at the release `version`."""
    from launched_run import _Pinned
    from test_pin_break import _broken, _in_a_new_segment
    from test_rearm import _TYPED, _break, _rearm, _without_run_values
    from test_resolve_write import _by_hand, _declaration

    pinned = _Pinned(fixture, tmp_path, installed(fixture, version, edit))
    pinned.first = pinned.segment
    # `gh` was on no folder of PATH at the first launch, and is at the second.
    gh = fixture.bin / "gh"
    gh.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    gh.chmod(0o755)
    _in_a_new_segment(pinned, _declaration(5))
    (fixture.repo / "pytest.ini").write_text("[pytest]\naddopts =\n", encoding="utf-8")
    pinned.launched(pinned.call([str(pinned.script.with_name("remediation_commit.py"))]))
    _broken(pinned)
    _break(fixture, tmp_path, "hook-command-not-in-the-kernel-start-form", pinned.start, os.path.realpath(fixture.repo / ".git"))
    done = _rearm(fixture, script=pinned.script.with_name("rearm.py"), env=_without_run_values(fixture.env), answer=_TYPED)
    assert done.returncode == 0, done.stderr
    _by_hand(pinned, "".join(json.dumps(entry) + "\n" for entry in LATER_DECISIONS))
    settings_file = fixture.repo / ".claude" / "settings.local.json"
    settings = json.loads(settings_file.read_text(encoding="utf-8"))
    settings["permissions"]["allow"].append(SAVED)
    settings_file.write_text(json.dumps(settings), encoding="utf-8")
    return pinned


# ---------------------------------------------------------------------------
# What a script does while it runs
# ---------------------------------------------------------------------------

_WATCHED = """\
import json
import os
import runpy
import sys

told, sys.argv = os.open(sys.argv[1], os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), sys.argv[2:]


def tell(event, args):
    named = args[0] if args and isinstance(args[0], (str, bytes, os.PathLike)) else None
    path = None if named is None else os.fsdecode(named)
    flags = args[2] if event == "open" and isinstance(args[2], int) else 0
    writes = bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
    os.write(told, (json.dumps([event, path, writes]) + "\\n").encode("utf-8"))


sys.addaudithook(tell)
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def told(script: Path, *words: str, cwd: Path, log: Path, start: str = INTERPRETER, env: dict | None = None):
    """The finished process of `script`, started in the kernel start form in `cwd` below an audit hook, and what the hook
    saw, in order: each event, the path it names and whether it opens that path to write."""
    argv = [start, *KERNEL_FLAGS, "-c", _WATCHED, str(log), str(script), *words]
    done = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True, timeout=120)
    return done, [tuple(json.loads(line)) for line in log.read_text(encoding="utf-8").splitlines()]
