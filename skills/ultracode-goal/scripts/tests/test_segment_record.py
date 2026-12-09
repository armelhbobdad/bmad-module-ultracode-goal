#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest"]
# ///
"""Tests for the segment record a launch writes.

- It holds the launch time, the pin digest, the remote address and the value
  `git ls-remote --get-url` gives for it, the interpreter's start path, real
  path and version, the `git` and `gh` paths, the values `--workflow-values`
  carries (the values hooks read and the trace output folder among them), the
  resolved BMAD release, the step-log listing digest, the `permissions.allow`
  list of the local settings file, as the launch's arming leaves it, and the
  minimum length in gated stories.
  The remote is `origin` where there are others, and the BMAD release the
  version under `installation:`, not a module's.
- `--workflow-values` that is no JSON object is refused, and nothing written.
- A remote whose address holds a user name and a token is recorded without
  either, in the URL form, in the scp-like form and through an `insteadOf`
  rewrite; a local path stays as it is, and with no remote, or a remote with
  no address, the record holds none. Its seeded case shows the check reporting
  a record that keeps them.
- Each entry the launch writes, a pin break's included, has the keys of the
  latest seeded line of its kind under `assets/seeded/records/`, and the
  seeded lines parse with the record reader. A settings file with no
  `permissions.allow` list is recorded with the one rule the arming writes.

Every launch runs on the shared launch fixture, `launch_repository` in
`conftest.py`, started in the kernel start form once a launch has pinned the
repository. The kernel's modules are loaded inside each test's body. Every
name, key and value is invented.

Stdlib + pytest only.
"""

from __future__ import annotations

import functools
import hashlib
import json
import os
import platform
import re
import shlex
import sys
import types
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1]
_SEEDED = _SCRIPTS.parent / "assets" / "seeded" / "records"
_ADDRESS = "https://example.invalid/sample-owner/sample-repository.git"
_STORY = "61-1-sample-story"
# The values a stage passes as it resolves them: the values hooks read, the trace output folder and TEA's
# test-artifacts root.
_VALUES = {
    "protected_branches": ["main", "master"],
    "implementation_artifacts": "/opt/sample/_bmad-output/implementation-artifacts",
    "max_turns_per_story": 40,
    "epic_branch_prefix": "ultracode/epic-",
    "test_artifacts": "/opt/sample/_bmad-output/test-artifacts",
    "trace_output_dir": "/opt/sample/_bmad-output/test-artifacts/traces",
}
_UTC = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")


def _lib():
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from lib import record_io, ucg_records

    return types.SimpleNamespace(record_io=record_io, ucg_records=ucg_records)


def _git_helper():
    if str(_SCRIPTS / "tests") not in sys.path:
        sys.path.insert(0, str(_SCRIPTS / "tests"))
    import ucg_git

    return ucg_git


@pytest.fixture
def repository(launch_repository, monkeypatch):
    """The shared launch fixture, with this process's state-root base set to the fixture's, starting preflight in the
    kernel start form once a launch has pinned the repository, as the start-time self-check accepts there."""
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(launch_repository.state_base))
    launch_repository.run = functools.partial(launch_repository.run, kernel_form=True)
    return launch_repository


def _report(done) -> dict:
    assert done.returncode == 0, f"exit {done.returncode}\n{done.stdout}{done.stderr}"
    return json.loads(done.stdout)


def _path(fixture, kind: str, **parts) -> Path:
    records = _lib().ucg_records
    return records.record_path(kind, records.find_common_dir(fixture.repo), **parts)


def _segment_record(fixture, segment: str) -> list[dict]:
    return _lib().record_io.read_lines(_path(fixture, "segment-record", segment_id=segment, name="segment"), schema=1)


def _kernel_rule(start: str) -> str:
    """The allow rule the arming writes for the kernel start form of the start path `start`."""
    return f"Bash({shlex.quote(start)} -I -S -B:*)"


def _launch(fixture, *args: str) -> str:
    """Run a launch, and return the segment it opened."""
    return _report(fixture.run(args=args))["launch"]["segment"]


# ---------------------------------------------------------------------------
# What the record holds
# ---------------------------------------------------------------------------


def test_fields_present(repository):
    fixture = repository
    ucg_git = _git_helper()
    # A mirror listed before origin: the record holds origin.
    ucg_git.git(fixture.repo, "remote", "add", "a-sample-mirror", "https://example.invalid/sample-owner/sample-mirror.git")
    ucg_git.git(fixture.repo, "remote", "add", "origin", _ADDRESS)
    settings = fixture.repo / ".claude" / "settings.local.json"
    settings.write_text(json.dumps({"permissions": {"allow": ["Bash(sample-tool:*)"], "deny": []}}), encoding="utf-8")
    manifest = fixture.repo / "_bmad" / "_config" / "manifest.yaml"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(
        "modules:\n  - name: core\n    version: 6.9.9\ninstallation:\n  installDate: 2026-01-01T00:00:00.000Z\n  version: 6.12.0\n",
        encoding="utf-8",
    )

    segment = _launch(fixture, "--workflow-values", json.dumps(_VALUES))

    entries = _segment_record(fixture, segment)
    assert [entry["entry"] for entry in entries] == ["interpreter", "tool-paths", "workflow-values", "pin-write", "launch"]
    assert all(entry["schema"] == 1 and entry["segment"] == segment for entry in entries)
    interpreter, tools, values, written, launch = entries
    pin = json.loads(_path(fixture, "pin-copy-1").read_bytes())
    # The pin the launch wrote, its digest and carried hashes, before the launch entry that ends it.
    assert (written["pin_digest"], written["pin_history_hashes"]) == (pin["pin_digest"], launch["pin_history_hashes"])
    assert _UTC.fullmatch(launch["launched_at"]), launch["launched_at"]
    assert launch["pin_digest"] == pin["pin_digest"]
    assert (launch["remote_name"], launch["remote_address"], launch["remote_get_url"]) == ("origin", _ADDRESS, _ADDRESS)
    assert (interpreter["start_path"], interpreter["real_path"]) == (str(fixture.python / fixture.minor), fixture.interpreter)
    assert interpreter["version"] == platform.python_version()
    assert tools["git"] == str(fixture.bin / "git")
    assert tools["git_real_path"] == os.path.realpath(ucg_git.git_path())
    assert tools["gh"] is None and tools["gh_real_path"] is None
    assert values["workflow_values"] == _VALUES
    assert launch["bmad_release"] == "6.12.0"
    listing = _path(fixture, "segment-record", segment_id=segment, name="step-log-listing")
    assert launch["step_log_listing_digest"] == hashlib.sha256(listing.read_bytes()).hexdigest()
    # The operator's rule, and beside it the rule the arming writes for the kernel start form.
    assert launch["permissions_allow"] == ["Bash(sample-tool:*)", _kernel_rule(interpreter["start_path"])]
    assert launch["minimum_gated_stories"] == 3


@pytest.mark.parametrize("values", ["not-json", "not-an-object"])
def test_workflow_values_refused(values, repository):
    fixture = repository
    text = "{sample" if values == "not-json" else json.dumps(["sample-value"])
    records = _lib().ucg_records
    common = records.find_common_dir(fixture.repo)

    done = fixture.run(args=("--workflow-values", text))

    # Refused as a value the option does not take, not as an option the script does not know.
    assert done.returncode == 2, done.stdout + done.stderr
    assert "argument --workflow-values: invalid" in done.stderr, done.stderr
    assert not os.path.lexists(fixture.state_base) and not os.path.lexists(common / "ucg")


# ---------------------------------------------------------------------------
# No user name and no token
# ---------------------------------------------------------------------------

_USER = "sample-user-name"
_TOKEN = "sample-token-value"


def _leaks(*texts: str) -> list[str]:
    """The user name and the token, each where a text holds it."""
    return [secret for secret in (_USER, _TOKEN) if any(secret in text for text in texts)]


def _written_texts(fixture) -> list[str]:
    """Every file the launch wrote, in the state root and in the common dir's own folder."""
    records = _lib().ucg_records
    common = records.find_common_dir(fixture.repo)
    texts = []
    for folder in (records.state_root(common), common / "ucg"):
        for current, _dirs, files in os.walk(folder):
            texts += [(Path(current) / name).read_text(encoding="utf-8", errors="replace") for name in files]
    return texts


_LOCAL = "../sample@local-repository:x.git"
_FORMS = {
    # The remote URL as configured, the URL-form rewrite, and the three values the record holds.
    "url-form": (f"https://{_USER}:{_TOKEN}@host.invalid/x.git", None, ("origin", "https://host.invalid/x.git", "https://host.invalid/x.git")),
    "scp-like-form": (f"{_USER}@host.invalid:x.git", None, ("origin", "host.invalid:x.git", "host.invalid:x.git")),
    "insteadof-rewrite": ("sample-host:x.git", f"https://{_USER}:{_TOKEN}@host.invalid/", ("origin", "sample-host:x.git", "https://host.invalid/x.git")),
    "local-path": (_LOCAL, None, ("origin", _LOCAL, _LOCAL)),
    "no-remote": (None, None, (None, None, None)),
    # A remote with a fetch refspec and no URL: `git ls-remote --get-url` gives its name back.
    "remote-with-no-address": (None, None, ("sample-no-address", None, "sample-no-address")),
}


@pytest.mark.parametrize("form", [*_FORMS, "seeded-userinfo-kept"])
def test_userinfo_stripped(form, repository):
    fixture = repository
    if form == "seeded-userinfo-kept":
        kept = json.dumps({"entry": "launch", "remote_address": f"https://{_USER}:{_TOKEN}@host.invalid/x.git"})
        assert _leaks(kept) == [_USER, _TOKEN]
        return
    ucg_git = _git_helper()
    configured, rewrite, recorded = _FORMS[form]
    if configured is not None:
        ucg_git.git(fixture.repo, "remote", "add", "origin", configured)
    if form == "remote-with-no-address":
        ucg_git.git(fixture.repo, "config", "remote.sample-no-address.fetch", "+refs/heads/*:refs/remotes/sample-no-address/*")
    if rewrite is not None:
        ucg_git.git(fixture.repo, "config", f"url.{rewrite}.insteadOf", "sample-host:")

    done = fixture.run()

    segment = _report(done)["launch"]["segment"]
    launch = _segment_record(fixture, segment)[-1]
    assert (launch["remote_name"], launch["remote_address"], launch["remote_get_url"]) == recorded
    assert _leaks(done.stdout, done.stderr, *_written_texts(fixture)) == []


# ---------------------------------------------------------------------------
# The seeded shape
# ---------------------------------------------------------------------------


def _latest_keys(lines: list[dict]) -> dict[str, set[str]]:
    """The keys of the latest line of each kind."""
    return {line["entry"]: set(line) for line in lines}


def test_matches_seeded_shape(repository):
    fixture = repository
    record_io = _lib().record_io
    seeded = record_io.read_lines(_SEEDED / "segment-record.jsonl", schema=1)
    steps = record_io.read_lines(_SEEDED / "step-log.jsonl", schema=1)
    assert {"boundary-declaration", "pin-break-ruling", "broken-state-ruling"} <= {line["entry"] for line in steps}
    args = ("--workflow-values", json.dumps(_VALUES))
    # A local settings file holding no permissions.allow list.
    (fixture.repo / ".claude" / "settings.local.json").write_text(json.dumps({"env": {"SAMPLE_SETTING": "on"}}), encoding="utf-8")
    segment = _launch(fixture, *args)
    # A pin break, consuming the seeded pin-break ruling.
    layer = fixture.repo / "_bmad" / "custom" / "ultracode-goal.toml"
    layer.parent.mkdir(parents=True, exist_ok=True)
    layer.write_text("[workflow]\nmax_turns_per_story = 61\n", encoding="utf-8")
    ruling = [line for line in steps if line["entry"] == "pin-break-ruling"][-1]
    log = _path(fixture, "step-log")
    log.parent.mkdir(parents=True, exist_ok=True)
    record_io.append(log, ruling)

    assert _launch(fixture, *args) == segment

    written = _segment_record(fixture, segment)
    assert [entry["entry"] for entry in written] == [
        "interpreter",
        "tool-paths",
        "workflow-values",
        "pin-write",
        "launch",
        "pin-break",
        "pin-write",
        "pin-break-consumed",
    ]
    assert written[4]["permissions_allow"] == [_kernel_rule(written[0]["start_path"])]
    shapes = _latest_keys(seeded)
    for entry in written:
        assert set(entry) == shapes.get(entry["entry"]), entry["entry"]
    assert written[-1]["consumed_step_log_entries"] == [hashlib.sha256(record_io.encode_line(ruling)).hexdigest()]
