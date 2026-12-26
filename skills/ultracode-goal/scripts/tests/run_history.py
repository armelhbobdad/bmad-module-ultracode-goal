"""The records of a repository's runs, written as the kernel writes them, for the tests that ask whose run a session is.

`Runs(folder)` makes a git repository under `folder` and writes there, through
the kernel's own writers, what a launch and the end of a run leave: the launch
entry and the run record (`launch`), the run-end entry (`end`) and the
Epic-close record (`close`); given a `repository`, it writes them there
instead, each run launched in that checkout unless the test names another. A test moves the state root's base with ULTRACODE_STATE_ROOT before
it makes one. `test_run_rules_window.py` asks the same questions on what a real
launch wrote, so the two forms cannot part.

`run_of` and `rules` ask the library and the guard's copy the same question and
fail the test when the two answer otherwise, so every case of every test holds
for both. `Process` there is a pid and a start time; None stands for a process
that cannot be told.

`after_the_close` waits until a launch made now comes after the latest
Epic-close record. That record is stamped at least one second after its run's
launch, so a launch made in the same second as the first would read as one the
close ended. No real run is that short.

Loaded inside a test's body. Every value is invented.

Stdlib only.
"""

from __future__ import annotations

import functools
import importlib.util
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[1]
_GUARD = _SCRIPTS / "hooks" / "guard_pretooluse.py"
_SEGMENT = "seg-20260101T000000Z"
# The session and the process a run has unless a test names others.
SESSION = "sample-session"
PROCESS = (4242, 7001)


def library():
    """The record library, `lib/ucg_records.py`."""
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from lib import ucg_records

    return ucg_records


@functools.lru_cache(maxsize=1)
def guard():
    """The shipped guard, loaded as a module: it reads no armed scalar then, and decides on no call."""
    spec = importlib.util.spec_from_file_location("ucg_guard_run_rules_under_test", _GUARD)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ask(question: str, common_dir: Path, hook_input: dict, process: tuple[int, int] | None):
    """What the library's predicate `question` answers on a hook input, the guard's copy answering the same."""
    records = library()
    identity = None if process is None else records.Process(process[0], 1, "claude", process[1])
    answer = getattr(records, question)(common_dir, hook_input, identity)
    copied = getattr(guard(), question)(str(common_dir), hook_input, identity)
    assert copied == answer, f"the guard's copy of {question} answers {copied!r}, the library's {answer!r}"
    return answer


class Runs:
    """A repository and the runs a test records on it: one it makes under `folder`, or the one at `repository`."""

    def __init__(self, folder: Path, repository: Path | None = None):
        tests = str(_SCRIPTS / "tests")
        if tests not in sys.path:
            sys.path.insert(0, tests)
        import ucg_git

        self.checkout = "/sample/checkout" if repository is None else str(Path(repository).resolve())
        self.common_dir = (ucg_git.init(folder / "sample-repository") if repository is None else repository) / ".git"
        self.chain_file = library().record_path("run-history", self.common_dir)
        self.close_file = library().record_path("epic-close", self.common_dir)

    def _append(self, path: Path, entry: dict) -> None:
        from lib import record_io

        path.parent.mkdir(parents=True, exist_ok=True)
        record_io.append(path, {"schema": 1, **entry})

    def add_to_chain(self, entry: dict) -> None:
        """An entry of the run-history chain."""
        self._append(self.chain_file, entry)

    def record_file(self, run: dict) -> Path:
        return library().record_path("run-record", self.common_dir, run_id=run["run_id"])

    def launch(
        self,
        at: str,
        *,
        session: object = SESSION,
        process: tuple = PROCESS,
        epic: str = "61",
        record: bool = True,
        checkout: object = None,
        **changed,
    ) -> dict:
        """What a launch at the time `at` writes, its launch entry, which repeats the fields of the record a launch repeats
        there (the library's LAUNCH_FIELDS), and, with `record`, its run record, `changed` in both alike; the record."""
        stamp = at.replace("-", "").replace(":", "")
        run = {
            "schema": 1,
            "run_id": f"epic-{epic}-{stamp}",
            "segment": _SEGMENT,
            "epic": epic,
            "session_id": session,
            "pid": process[0],
            "start_time": process[1],
            "checkout": str(checkout or self.checkout),
            "mode": "attended",
            "claude_code_version": "2.1.295",
            "gate_profile": "light",
            "written_at": at,
            **changed,
        }
        repeated = {name: run[name] for name in (*library().LAUNCH_FIELDS, *changed)}
        self.add_to_chain({"entry": "run-launch", **repeated, "pin_digest": "0" * 64})
        if record:
            library().write_run_record(self.common_dir, run)
        return run

    def rewrite(self, run: dict, content: object) -> None:
        """Put `content` in the place of the record of `run`: an object as JSON, text and bytes as they are, a folder
        for `Path`, nothing for None."""
        path = self.record_file(run)
        path.unlink()
        if content is Path:
            path.mkdir()
        elif isinstance(content, bytes):
            path.write_bytes(content)
        elif content is not None:
            path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")

    def end(self, run: dict, reason: str | None = None) -> None:
        """The run-end entry of `run`: the one the run itself leaves, which has no reason, or a launch's with `reason`."""
        given = {} if reason is None else {"reason": reason}
        self.add_to_chain({"entry": "run-end", "run_id": run["run_id"], **given, "written_at": "2026-01-09T00:00:00Z"})

    def close(self, epic: object, at: object, **changed) -> None:
        """An Epic-close record of the Epic `epic` written at the time `at`, or with no time for None."""
        time = {} if at is None else {"written_at": at}
        self._append(self.close_file, {"epic": epic, **time, **changed})

    def run_of(self, session: object, process: tuple[int, int] | None) -> str | None:
        """The id of the run the session belongs to."""
        run = ask("run_of", self.common_dir, hook_input(session), process)
        return None if run is None else run["run_id"]

    def rules(self, session: object, process: tuple[int, int] | None) -> bool:
        """Whether the run rules apply to the session."""
        answer = ask("run_rules_apply", self.common_dir, hook_input(session), process)
        assert answer in (True, False)
        return answer


def after_the_close(common_dir: Path) -> None:
    """Wait, by the clock, until the current second is the one of the latest Epic-close record, or a later one."""
    lines = library().record_path("epic-close", common_dir).read_text(encoding="utf-8").splitlines()
    closed = datetime.fromisoformat(json.loads(lines[-1])["written_at"])
    while datetime.now(timezone.utc) < closed:
        time.sleep(0.01)


def hook_input(session: object) -> dict:
    """A hook input that names the session `session`; with no session id for None."""
    event = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "true"}}
    return event if session is None else {"session_id": session, **event}
