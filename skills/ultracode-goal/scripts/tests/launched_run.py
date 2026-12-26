"""A pinned repository and the calls a session makes of `run_launch.py` there, for the tests of a run's launch, of its
end and of the close of its Epic.

A process named `claude` that the test starts stands in for Claude Code
(`stand_in_claude.py`), and each call goes through the guard the segment launch
armed. Every launch runs on the shared launch fixture, `launch_repository` in
`conftest.py`; a mutated copy of the kernel is built in a temporary folder.

- `_Pinned` is the repository, the words of a call, and what the calls leave:
  the run records, the run-history chain, the tip record, the branches and
  every file there is.
- `_Driven` adds the folders a gate leaves its files in, each story gated
  there, and the calls that start a story and end a run.
- `_OUTCOMES` is each outcome a run's last story can have, for the two callers
  that record it: the end of a run and a launch that finds its process gone.
- `_LOST_RECORDS` is each record of a run that names a checkout or a gate
  profile its launch entry does not, or none, which reads as a lost one.
- `_key_dropped` takes a key out of a module's table for the length of a block,
  and leaves the table in its own order for the tests that come after.

Every name, key and value is invented.

Stdlib only.
"""

from __future__ import annotations

import contextlib
import json
import re
import shlex
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[1]
_TESTS = _SCRIPTS / "tests"
_SCRIPT = "run_launch.py"
_KERNEL_FLAGS = ("-I", "-S", "-B")
_EPIC = "61"
_UTC = "%Y-%m-%dT%H:%M:%SZ"
_STAMP = "%Y%m%dT%H%M%SZ"
# The version the shared fixture's stand-in `claude` prints.
_CLAUDE_CODE = "2.1.295"


def _stand_in():
    if str(_TESTS) not in sys.path:
        sys.path.insert(0, str(_TESTS))
    import stand_in_claude

    return stand_in_claude


def _git_helper():
    if str(_TESTS) not in sys.path:
        sys.path.insert(0, str(_TESTS))
    import ucg_git

    return ucg_git


def _with_managed_settings(scripts: Path, folder: Path) -> None:
    """Has the kernel copy `scripts` look for the managed settings in `folder`, not in this machine's own folder of them."""
    source = scripts / "lib" / "settings_layers.py"
    if source.is_file():
        text, changed = re.subn(r"(?m)^_MANAGED = .*$", lambda _line: f"_MANAGED = Path({str(folder)!r})", source.read_text(encoding="utf-8"))
        assert changed == 1, f"{source} names the folder of managed settings {changed} times, not once"
        source.write_text(text, encoding="utf-8")


def _copy_of_scripts(root: Path) -> Path:
    """The scripts folder of a copy of the kernel below `root`, whose managed settings would lie there too."""
    copy = root / "scripts"
    shutil.copytree(_SCRIPTS, copy, ignore=shutil.ignore_patterns("__pycache__", "tests"))
    _with_managed_settings(copy, root / "sample-managed")
    return copy


# Starts another stand-in session from inside a call, so the session around it stays alive meanwhile.
_ELSEWHERE = """\
import os
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
import stand_in_claude

done = stand_in_claude.session(Path(sys.argv[2]), Path(sys.argv[3]), dict(os.environ), sys.argv[4]).done
sys.stderr.write(done.stderr)
sys.exit(done.returncode)
"""


class _Pinned:
    """A repository a segment launch pinned from the scripts folder `scripts`, on its Epic branch (on `main`, with no
    Epic branch, where `branch` is false), and the calls a session makes there. `values` are the run values the segment
    launch recorded, none where it is None."""

    def __init__(self, fixture, tmp_path: Path, scripts: Path = _SCRIPTS, *, branch: bool = True, values: dict | None = None):
        args = () if values is None else ("--workflow-values", json.dumps(values))
        done = fixture.run(script=scripts / "preflight_check.py", args=args)
        assert done.returncode == 0, done.stderr
        launch = json.loads(done.stdout)["launch"]
        if branch:
            _git_helper().git(fixture.repo, "checkout", "-q", "-b", f"ultracode/epic-{_EPIC}")
        self.fixture, self.repo, self.tmp_path = fixture, fixture.repo, tmp_path
        self.script = scripts / _SCRIPT
        self.start, self.segment = launch["interpreter"]["start_path"], launch["segment"]
        self.slots = _stand_in().slots_folder(fixture.repo)
        self.runs, self.state_root = self.slots.parent, self.slots.parents[1]
        self.copies = fixture.repo / ".git" / "ucg"
        self.chain_file = self.copies / "run-history.jsonl"
        # The variable a kernel script never reads, naming another session.
        self.env = dict(fixture.env, CLAUDE_CODE_SESSION_ID="another-session")
        settings = json.loads((fixture.repo / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
        self.hook = settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"]

    def words(self, *more: str, mode: str = "attended", profile: str = "light") -> list[str]:
        """The words of a launch from the script path onward, `more` last."""
        return [str(self.script), "--epic", _EPIC, "--profile", profile, "--mode", mode, *more]

    def command(self, words: list[str]) -> str:
        return shlex.join([self.start, *_KERNEL_FLAGS, *words])

    def guard(self, words: list[str], cwd: Path | None = None, **changed) -> str:
        """The shell text that runs the armed guard on a Bash call of the launch `words`, as Claude Code does before
        the call: CLAUDE_PID names the process the shell that runs this text was started by. The session makes the call
        itself, so the hook input names no agent unless `changed` does."""
        event = self.tmp_path / f"sample-event-{len(list(self.tmp_path.glob('sample-event-*')))}"
        given = _stand_in().hook_input(self.command(words), cwd or self.repo, **{"agent_id": None, "agent_type": None, **changed})
        event.write_text(json.dumps(given), encoding="utf-8")
        return f"CLAUDE_PID=$PPID /bin/sh -c {shlex.quote(self.hook)} < {shlex.quote(str(event))}"

    def call(self, words: list[str] | None = None, cwd: Path | None = None, **changed) -> str:
        """The shell text of one tool call of a session: the guard on the launch `words`, its hook input changed by
        `changed`, then the launch, from `cwd` (the repository's top when None)."""
        words = self.words() if words is None else words
        where = shlex.quote(str(cwd or self.repo))
        return f"{self.guard(words, cwd, **changed)} && (cd {where} && {self.command(words)})"

    def elsewhere(self, text: str) -> str:
        """The shell text that runs `text` in another session, while the session this runs in waits for it."""
        return shlex.join([sys.executable, "-c", _ELSEWHERE, str(_TESTS), str(self.tmp_path), str(self.repo), text])

    def session(self, *texts: str, **options):
        """One session that makes the calls `texts` one after the other, and ends; `options` as
        `stand_in_claude.session` takes them."""
        return _stand_in().session(self.tmp_path, self.repo, self.env, " && ".join(texts), **options)

    def launched(self, *texts: str, **options):
        """`session`, every call of which must succeed."""
        seen = self.session(*texts, **options)
        assert seen.done.returncode == 0, (seen.done.stdout, seen.done.stderr)
        return seen

    def records(self) -> dict[str, dict]:
        """Every run record by its file's name."""
        if not self.runs.is_dir():
            return {}
        return {path.name: json.loads(path.read_text(encoding="utf-8")) for path in sorted(self.runs.glob("*.json"))}

    def chain(self) -> list[dict]:
        """Every entry of the run-history chain, in order."""
        if not self.chain_file.exists():
            return []
        return [json.loads(line) for line in self.chain_file.read_text(encoding="utf-8").splitlines()]

    def created(self) -> list[dict]:
        """Every entry of the segment's tip record after the one the segment launch wrote."""
        lines = (self.state_root / "tip" / f"{self.segment}.jsonl").read_text(encoding="utf-8").splitlines()
        opened, *rest = [json.loads(line) for line in lines]
        assert opened["entry"] == "segment-open"
        return rest

    def on(self) -> tuple[str, str]:
        """The branch the checkout is on, `HEAD` where it is on none, and the commit."""
        git = _git_helper().git
        return git(self.repo, "rev-parse", "--abbrev-ref", "HEAD").strip(), git(self.repo, "rev-parse", "HEAD").strip()

    def tips(self) -> dict[str, str]:
        """The commit each branch of the repository points at."""
        lines = _git_helper().git(self.repo, "for-each-ref", "--format=%(refname:lstrip=2) %(objectname)", "refs/heads").splitlines()
        return dict(line.split(" ") for line in lines)

    def branch_of_its_own(self, name: str) -> str:
        """Make the branch `name` off the commit the checkout is on, with one commit of its own that holds `sample.txt`
        alone, and stay on it; that commit."""
        git = _git_helper().git
        git(self.repo, "switch", "-q", "-c", name)
        (self.repo / "sample.txt").write_text(f"on {name}\n", encoding="utf-8")
        git(self.repo, "add", "sample.txt")
        git(self.repo, "commit", "-q", "-m", f"Sample work on {name}")
        return self.on()[1]

    def checkout_hook(self, log: Path, exit_code: int) -> None:
        """A `post-checkout` hook that appends a line to `log`, then exits `exit_code`."""
        hook = self.repo / ".git" / "hooks" / "post-checkout"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text(f"#!/bin/sh\necho ran >> '{log}'\necho sample hook words >&2\nexit {exit_code}\n", encoding="utf-8")
        hook.chmod(0o755)

    def change(self, *, record: bool = True, **fields) -> None:
        """Set `fields` in every entry of the chain that has them and, with `record`, in every run record."""
        if record:
            for name, held in self.records().items():
                (self.runs / name).write_text(json.dumps(dict(held, **fields)), encoding="utf-8")
        entries = [{key: fields.get(key, value) for key, value in entry.items()} for entry in self.chain()]
        self.chain_file.write_text("".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8")

    def files(self) -> dict[str, bytes]:
        """Every file and folder of the repository, its common dir among them, and under the state root's base, with
        what each file holds."""
        paths = [path for root in (self.repo, self.fixture.state_base) for path in [root, *sorted(root.rglob("*"))]]
        return {str(path): path.read_bytes() if path.is_file() else b"" for path in paths}


def _time_in(record: dict, before: datetime, latest: datetime | None = None) -> str:
    """The time `record` carries, which must lie between `before` and now, or `latest` where that is later."""
    written = datetime.strptime(record["written_at"], _UTC).replace(tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    assert before.replace(microsecond=0) <= written <= max(now, latest or now)
    return record["written_at"]


def _run_ends(chain: list[dict]) -> list[tuple[str, str]]:
    """The run and the reason of each run-end entry of `chain`."""
    return [(entry["run_id"], entry["reason"]) for entry in chain if entry["entry"] == "run-end"]


def _plain_start(words: list[str], folder: Path, **variables) -> subprocess.CompletedProcess:
    """A launch started in `folder`, on a repository no segment launch pinned or on none."""
    env = dict(_git_helper().kernel_env(folder / "home"), **variables)
    given = [sys.executable, *_KERNEL_FLAGS, str(_SCRIPTS / _SCRIPT), *words]
    return subprocess.run(given, cwd=folder, env=env, capture_output=True, text=True, timeout=120)


# Holds the launch lock while the command it is given starts and waits for it, then says what the chain held.
_HELD = """\
import fcntl
import os
import subprocess
import sys
import time

lock, chain, argv = sys.argv[1], sys.argv[2], sys.argv[3:]
with open(lock, "r+") as held:
    fcntl.flock(held, fcntl.LOCK_EX)
    waiting = subprocess.Popen(argv)
    deadline = time.monotonic() + (60 if sys.platform == "linux" else 3)
    while waiting.poll() is None and time.monotonic() < deadline:
        try:
            opened = [os.readlink(f"/proc/{waiting.pid}/fd/{entry}") for entry in os.listdir(f"/proc/{waiting.pid}/fd")]
        except OSError:
            opened = []
        if os.path.realpath(lock) in opened:
            break
        time.sleep(0.01)
    print("the chain is there" if os.path.exists(chain) else "no chain yet", file=sys.stderr)
sys.exit(waiting.wait())
"""
_FIRST, _SECOND, _THIRD = "61-1-sample-story", "61-2-sample-story", "61-3-sample-story"
_OTHER_SESSION = "another-sample-session"
# The gate status of each story before a case changes one, and the outcome it makes: no two of them the same.
_GATES = {_FIRST: "FAIL", _SECOND: "PASS", _THIRD: "CONCERNS"}
# Two segments a re-pin opens after any a test launches, the later one last.
_LATER, _LATEST = "seg-29980101T000000Z", "seg-29990101T000000Z"


def _records():
    """The record library, loaded inside a test's body."""
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from lib import ucg_records

    return ucg_records


@contextlib.contextmanager
def _key_dropped(table: dict, key: str):
    """Inside the block, `table` holds no `key`; after it, all it held before, in the same order.

    The dict itself is changed, since other modules hold it too. The undo of `monkeypatch.delitem` would put the key
    back as the last one, and every later test of the process would read the table in that order."""
    held = list(table.items())
    del table[key]
    try:
        yield
    finally:
        table.clear()
        table.update(held)


def _append(path: Path, entry: dict) -> None:
    """An entry written as the kernel writes one."""
    _records()
    from lib import record_io

    path.parent.mkdir(parents=True, exist_ok=True)
    record_io.append(path, {"schema": 1, **entry})


class _Driven(_Pinned):
    """A pinned repository whose segment record names the folders a gate reads its files in (`values` over the one the
    sweep markers are in, the three below the repository when None), each story swept in full and gated there, and the
    calls that start a story and end a run."""

    def __init__(self, fixture, tmp_path: Path, values: dict | None = None):
        self.assessments = fixture.repo / "_bmad-output" / "test-artifacts"
        self.trace, self.impl = self.assessments / "traceability", fixture.repo / "_bmad-output" / "implementation-artifacts"
        folders = {"trace_output_dir": str(self.trace), "test_artifacts": str(self.assessments)} if values is None else values
        super().__init__(fixture, tmp_path, values={"implementation_artifacts": str(self.impl), **folders})
        for story, status in _GATES.items():
            self.gate(story, status)
            self.assess(story)
            self.swept(story)

    def start_of(self, story: str, cwd: Path | None = None, **changed) -> str:
        """A start of `story` from the checkout `cwd`. Its entry stands whether the checkout is armed or not."""
        project = cwd or self.repo
        named = ("--project-root", str(project), "--impl-artifacts", str(project / "_bmad-output" / "implementation-artifacts"))
        words = [str(self.script.with_name("preflight_check.py")), *named, "--assert-armed", "--story", story]
        return f"{{ {self.call(words, cwd, **changed)} || test $? = 1; }}"

    def end(self, cwd: Path | None = None, **changed) -> str:
        """The end of the run of the session that makes the call."""
        return self.call([str(self.script), "--end"], cwd, **changed)

    def of_epic(self, epic: str, *more: str, **options) -> list[str]:
        """The words of a launch of the Epic `epic`."""
        return [epic if word == _EPIC else word for word in self.words(*more, **options)]

    def made(self, *texts: str, **options) -> list[dict]:
        """What each call of one session printed, each of which must succeed."""
        return _printed(self.launched(*texts, **options).done.stdout)

    def closings(self, segment: str | None = None) -> list[dict]:
        """Every closing entry of the tip record of `segment`, the one launched when None."""
        path = self.state_root / "tip" / f"{segment or self.segment}.jsonl"
        lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
        return [entry for entry in map(json.loads, lines) if entry["entry"] == "closing"]

    def re_pin(self, segment: str, **values) -> None:
        """The records of a later segment, with `values` in place of the run values the one launched holds, and its tip record
        opened with the commits the branches stand at now, as a launch opens one."""
        segments, tips = self.state_root / "segments", self.tips()
        shutil.copytree(segments / self.segment, segments / segment)
        _append(segments / segment / "segment.jsonl", {"entry": "workflow-values", "workflow_values": values})
        opened = json.loads((self.state_root / "tip" / f"{self.segment}.jsonl").read_text(encoding="utf-8").splitlines()[0])
        name, protected = opened["epic_branch"]["name"], opened["protected_branches"]
        now = {"epic_branch": {"name": name, "tip": tips.get(name)}, "protected_branches": {branch: tips.get(branch) for branch in protected}}
        _append(self.state_root / "tip" / f"{segment}.jsonl", {**opened, "segment": segment, **now})

    def record_values(self, **values) -> None:
        """`values` in place of the run values the record of the segment launched holds."""
        path = self.state_root / "segments" / self.segment / "segment.jsonl"
        _append(path, {"entry": "workflow-values", "workflow_values": values})

    def gate(self, story: str, status: str, folder: Path | None = None) -> None:
        folder = folder or self.trace
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"gate-decision-{story}.json").write_text(json.dumps({"gate_status": status}), encoding="utf-8")

    def assess(self, story: str, nfr: str = "PASS") -> None:
        self.assessments.mkdir(parents=True, exist_ok=True)
        (self.assessments / f"nfr-assessment-{story}.md").write_text(f"# NFR\n\n**Overall Status:** {nfr}\n", encoding="utf-8")
        review = "# Review\n\n**Quality Score**: 92/100\n\n**Recommendation**: Approve\n"
        (self.assessments / f"test-review-{story}.md").write_text(review, encoding="utf-8")

    def swept(self, story: str, scope: str = "scope=full", checkout: Path | None = None) -> None:
        """The marker the story's sweep leaves, with the line `scope` of what it covered, in the artifacts folder or, given
        a `checkout`, at that folder's place there."""
        folder = self.impl if checkout is None else checkout / self.impl.relative_to(self.repo)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f".tests-ran-{story}").write_text(f"baseline=sample\n{scope}\n", encoding="utf-8")


def _printed(text: str) -> list[dict]:
    """Every JSON object `text` holds, one after the other."""
    decoder, found, rest = json.JSONDecoder(), [], text.strip()
    while rest:
        value, end = decoder.raw_decode(rest)
        found.append(value)
        rest = rest[end:].strip()
    return found


def _told(closing: dict) -> tuple[str, str, str]:
    """The run, the story and the outcome a closing entry names."""
    return closing["run_id"], closing["story_outcome"]["story"], closing["story_outcome"]["outcome"]


def _changed_files(before: dict[str, bytes], after: dict[str, bytes], pinned: _Pinned) -> list[str]:
    """The files that differ, what the guard makes for its slots aside."""
    changed = {path for path in before.keys() | after.keys() if before.get(path) != after.get(path)}
    return sorted(changed - {str(pinned.runs), str(pinned.slots), f"{pinned.slots}.lock"})


def _rewritten(runs: Path, chain_file: Path, run: dict, *left_out: str, alike: bool, **fields) -> None:
    """Rewrite the record of `run`, kept in `runs`: `fields` in the place of its own, those of `left_out` gone. With
    `alike` its launch entry in `chain_file` changes the same way, so the two do not differ and the record is not lost."""

    def changed(held: dict) -> dict:
        return {name: fields.get(name, value) for name, value in held.items() if name not in left_out}

    (runs / f"{run['run_id']}.json").write_text(json.dumps(changed(run)), encoding="utf-8")
    if alike:
        entries = [json.loads(line) for line in chain_file.read_text(encoding="utf-8").splitlines()]
        kept = [changed(entry) if (entry["entry"], entry["run_id"]) == ("run-launch", run["run_id"]) else entry for entry in entries]
        assert kept != entries, "the launch entry holds none of the fields that change"
        chain_file.write_text("".join(json.dumps(entry) + "\n" for entry in kept), encoding="utf-8")


def _bad_profile(pinned: _Pinned, run: dict, alike: bool = True) -> None:
    _rewritten(pinned.runs, pinned.chain_file, run, alike=alike, gate_profile="sample-profile")


def _no_checkout(pinned: _Pinned, run: dict, alike: bool = True) -> None:
    _rewritten(pinned.runs, pinned.chain_file, run, "checkout", alike=alike)


# Each change of a run's record alone, whose launch entry holds what the launch wrote: the record reads as lost.
_LOST_RECORDS = {
    "a-run-record-of-no-profile-ucg-knows": lambda pinned, run: _bad_profile(pinned, run, alike=False),
    "a-run-record-that-names-no-checkout": lambda pinned, run: _no_checkout(pinned, run, alike=False),
}
# Each case of the outcome a run leaves of its last story, the second one, at its end and where a later launch finds its
# process gone: the run's profile, what happens after the story's start, the outcome, and what its reasons must name.
_OUTCOMES = {
    "light-passed": ("light", None, "advance", ""),
    "light-with-concerns": ("light", lambda p, run: p.gate(_SECOND, "CONCERNS"), "defer", ""),
    "light-failed": ("light", lambda p, run: p.gate(_SECOND, "FAIL"), "reloop", ""),
    "light-beside-a-failed-assessment": ("light", lambda p, run: p.assess(_SECOND, "FAIL"), "advance", ""),
    "light-after-a-scoped-sweep": ("light", lambda p, run: p.swept(_SECOND, "scope=scoped"), "reloop", "sweep scope is scoped"),
    "production-passed": ("production", None, "advance", ""),
    "production-with-a-failed-assessment": ("production", lambda p, run: p.assess(_SECOND, "FAIL"), "reloop", ""),
    "production-with-no-assessment": (
        "production",
        lambda p, run: (p.assessments / f"nfr-assessment-{_SECOND}.md").unlink(),
        "unreadable",
        f"nfr-assessment-{_SECOND}.md",
    ),
    "production-with-no-test-review": (
        "production",
        lambda p, run: (p.assessments / f"test-review-{_SECOND}.md").unlink(),
        "unreadable",
        f"test-review-{_SECOND}.md",
    ),
    "no-gate-decision": ("light", lambda p, run: (p.trace / f"gate-decision-{_SECOND}.json").unlink(), "unreadable", "NOT_EVALUATED"),
    "no-trace-folder-in-the-segment-record": ("light", lambda p, run: p.record_values(trace_output_dir=""), "unreadable", "trace_output_dir"),
    "no-implementation-artifacts-folder-in-the-segment-record": (
        "light",
        lambda p, run: p.record_values(implementation_artifacts=""),
        "unreadable",
        "implementation_artifacts",
    ),
    "production-with-no-test-artifacts-folder-in-the-segment-record": (
        "production",
        lambda p, run: p.record_values(test_artifacts=""),
        "unreadable",
        "test_artifacts",
    ),
    "a-run-of-no-profile-ucg-knows": ("light", _bad_profile, "unreadable", "'sample-profile'"),
    "a-run-that-names-no-checkout": ("light", _no_checkout, "unreadable", "checkout"),
}


def _is_the_outcome(held: dict, story: str, outcome: str, named: str = "") -> None:
    """The check that `held` is what a closing entry holds of `story`."""
    assert (held["story"], held["outcome"]) == (story, outcome), held
    # A story that passed its gate holds the number of its gate-start entries too, 0 where no test opened a gate cycle.
    assert set(held) == {"story", "outcome", "reasons", *(("gate_starts",) if outcome in ("advance", "defer") else ())}
    assert held.get("gate_starts", 0) == 0, held
    assert held["reasons"] and all(isinstance(reason, str) for reason in held["reasons"])
    assert named in " ".join(held["reasons"]), held


def _entry_of_the_end(pinned: _Pinned, run: dict, before: datetime) -> None:
    """The check that the latest entry of the chain is the end `--end` writes of `run`."""
    end = pinned.chain()[-1]
    assert end == {"schema": 1, "entry": "run-end", "run_id": run["run_id"], "written_at": _time_in(end, before)}
