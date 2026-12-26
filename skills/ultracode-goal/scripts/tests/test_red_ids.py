"""Unit tests for red_ids.py, the deterministic RED identity layer.

The id is a join key between two surfaces that never share a session: preflight
mints it during the semantic scan, and `/ucg-resolve` records an operator's answer
against it days later. Two rounds of specifying that key in prose each shipped a
deadlock, and a first code version then shipped a fail-open, so the behaviours
pinned here are the ones that actually went wrong:

  - two findings of the same `kind` in one artifact never share an id (one answer
    must not clear a decision nobody made);
  - an answered decision restated unchanged stays suppressed, even if it moved
    within the file;
  - a reworded decision gets a NEW id and is asked again -- recognition is exact
    and never guesses, because every proxy for "is this the same decision" can
    swallow a brand-new one;
  - a tombstone never adopts a different decision, and a blank `decision_needed`
    is refused rather than digested to a constant (the two fail-open regressions);
  - the failure posture is asymmetric: an unreadable override suppresses nothing,
    while any malformed registry writes nothing;
  - a RED is closed only by a RED close in the step log, an entry of the kind
    `resolve_write.py` writes, and never by a `close` in `.decisions.json`,
    which keeps the escalation closes the resume reads; an integrity RED is
    closed by nothing; and the id is built by `lib/ids.py`.

The cases that read a RED close run in a repository of their own, whose state
root lies below the test's folder, with the working folder at its top, where
`red_ids.py` finds the step log. Every name, key and value is invented.

Stdlib + pytest only.
"""

import ast
import inspect
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import red_ids  # noqa: E402

_SCRIPTS = Path(__file__).resolve().parents[1]


def _red(kind, source, decision, evidence="quoted line"):
    return {"source": source, "kind": kind, "decision_needed": decision, "evidence": evidence}


def _write(path, obj):
    path.write_text(json.dumps(obj), encoding="utf-8")


def _git_helper():
    """The tests' git helper, loaded inside a test's body."""
    tests = str(Path(__file__).resolve().parent)
    if tests not in sys.path:
        sys.path.insert(0, tests)
    import ucg_git

    return ucg_git


def _repository(tmp_path, monkeypatch):
    """A repository no launch pinned, its state root below `tmp_path` and the working folder at its top: its git
    common dir."""
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path / "state"))
    repo = _git_helper().init(tmp_path / "repository")
    monkeypatch.chdir(repo)
    return Path(os.path.realpath(repo / ".git"))


def _step_log(common_dir):
    """The step log of the repository whose git common dir is `common_dir`."""
    from lib import ucg_records

    return ucg_records.record_path("step-log", common_dir)


def _close(common_dir, closed, **changed):
    """Append to the step log a RED close of the RED `closed` as `resolve_write.py` writes one, `changed` set over its
    fields, a field set to None left out. The entry."""
    from lib import record_io

    entry = {
        "schema": 1,
        "entry": "red-close",
        "written_at": "2026-01-02T03:04:05Z",
        "session_id": "sample-session",
        "records": [],
        "answer": f"red: {closed}\nSample ruling on the invented finding.\n",
        "red_id": closed,
    }
    entry = {key: value for key, value in {**entry, **changed}.items() if value is not None}
    log = _step_log(common_dir)
    log.parent.mkdir(parents=True, exist_ok=True)
    record_io.append(log, entry, operator=True)
    return entry


@pytest.fixture(autouse=True)
def _outside_any_repository(tmp_path_factory, monkeypatch):
    """Each case starts in a folder of its own outside any repository, its state root's base in a folder of its own,
    so that no case reads the RED closes of the checkout the suite runs in."""
    monkeypatch.chdir(tmp_path_factory.mktemp("outside"))
    monkeypatch.setenv("ULTRACODE_STATE_ROOT", str(tmp_path_factory.mktemp("state")))


# --- minting ------------------------------------------------------------------
def test_id_excludes_the_line_number():
    a = red_ids.mint_id("undecided-product", "docs/prd.md:42", "Pick a session length")
    b = red_ids.mint_id("undecided-product", "docs/prd.md:1180", "Pick a session length")
    assert a == b, "an edit above the finding must not change its id"
    assert ":42" not in a and ":1180" not in a


def test_a_colon_bearing_path_keeps_everything_but_the_line():
    assert red_ids.bare_path("C:/repo/prd.md:42") == "C:/repo/prd.md"
    assert red_ids.bare_path("docs/prd.md") == "docs/prd.md"


def test_same_kind_and_path_but_different_decisions_do_not_collide():
    # The fail-open the digest component exists to prevent.
    a = red_ids.mint_id("undecided-product", "docs/prd.md:10", "Do sessions expire at 30 days?")
    b = red_ids.mint_id("undecided-product", "docs/prd.md:90", "Which payment provider ships first?")
    assert a != b


def test_rewrapping_or_renormalizing_the_same_decision_is_the_same_id():
    a = red_ids.mint_id("contradiction", "prd.md:1", "Pick  one\n  storage  backend")
    b = red_ids.mint_id("contradiction", "prd.md:1", "Pick one storage backend")
    assert a == b, "whitespace must not be identity"


# --- recognition is exact, and never guesses ----------------------------------
def test_the_same_decision_restated_identically_keeps_its_id():
    was = red_ids.mint_id("undecided-product", "prd.md:5", "Decide session expiry")
    out = red_ids.reconcile([_red("undecided-product", "prd.md:900", "Decide session expiry")])
    assert out[0]["id"] == was, "a finding that only moved must keep its id"


def test_a_reworded_decision_gets_a_new_id_and_is_asked_again():
    # The deliberate trade: recognition is exact, so a reword fails CLOSED.
    was = red_ids.mint_id("undecided-product", "prd.md:5", "Decide session expiry")
    out = red_ids.reconcile([_red("undecided-product", "prd.md:5", "Session expiry: 30 vs 90 days")])
    assert out[0]["id"] != was


def test_only_a_textually_identical_decision_shares_an_id():
    out = red_ids.reconcile([
        _red("contradiction", "adr.md:3", "Pick one storage backend"),
        _red("contradiction", "adr.md:9", "Pick one storage backend"),
        _red("contradiction", "adr.md:40", "Pick one queue backend"),
    ])
    assert out[0]["id"] == out[1]["id"], "the same decision reported twice is one decision"
    assert out[2]["id"] != out[0]["id"], "a different decision must never share the id"


def test_a_blank_decision_is_refused_rather_than_digested_to_a_constant(tmp_path):
    # FAIL-OPEN REGRESSION: an absent or blank `decision_needed` digests to the
    # CONSTANT sha256(""), collapsing every distinct decision in one artifact onto
    # a single id, so one close would suppress all of them.
    for bad in ({}, {"decision_needed": ""}, {"decision_needed": "   "}, {"decision_needed": None}):
        red = {**_red("undecided-product", "prd.md:5", "x"), **bad}
        if "decision_needed" not in bad:
            red.pop("decision_needed")
        with pytest.raises(red_ids.RedIdError):
            red_ids.apply([red], tmp_path)


def test_a_kind_or_source_that_is_not_a_string_is_refused(tmp_path):
    # A truthy non-string passed the old check and then crashed `mint_id` on
    # `.strip()`, an exit 1 with a traceback instead of the clean refusal.
    for field, bad in (("kind", 1), ("kind", True), ("source", ["prd.md:5"]), ("source", {"p": 5}), ("kind", "  ")):
        red = {**_red("undecided-product", "prd.md:5", "Undecided"), field: bad}
        with pytest.raises(red_ids.RedIdError):
            red_ids.apply([red], tmp_path)


def test_a_red_utf8_cannot_encode_is_refused(tmp_path):
    for field in ("decision_needed", "evidence", "source"):
        red = {**_red("undecided-product", "prd.md:5", "Undecided"), field: "pick \ud800 one"}
        with pytest.raises(red_ids.RedIdError):
            red_ids.apply([red], tmp_path)


def test_the_blank_decision_guard_covers_the_from_sidecar_path(tmp_path):
    # ANTI-VACUOUS TWIN: --from-sidecar never passes through the scan reader, so
    # validating only there would leave this path open.
    _write(tmp_path / ".preflight-reds.json",
           {"reds": [{"id": "undecided-product:prd.md:e3b0c44298fc", "source": "prd.md:5",
                      "kind": "undecided-product", "decision_needed": "", "evidence": "e"}],
            "resolved": []})
    assert red_ids.main(["--from-sidecar", "--impl-artifacts", str(tmp_path)]) == 2


def test_a_malformed_sidecar_field_fails_closed_rather_than_reading_empty(tmp_path):
    # FAIL-OPEN REGRESSION: coercing a wrong-typed `reds` to [] reads as "nothing
    # pending" and the next write would replace the registry with that emptiness,
    # discarding REDs nobody answered.
    sidecar = tmp_path / ".preflight-reds.json"
    for bad in ({"reds": {}}, {"reds": "none"}, {"reds": [1, 2]}, {"reds": [], "resolved": "x"}):
        _write(sidecar, bad)
        with pytest.raises(red_ids.RedIdError):
            red_ids.apply([_red("undecided-product", "prd.md:5", "Undecided")], tmp_path)
        assert json.loads(sidecar.read_text(encoding="utf-8")) == bad, "must not be rewritten"


# --- the override -------------------------------------------------------------
def test_close_then_rescan_stays_suppressed(tmp_path, monkeypatch):
    impl = tmp_path
    common_dir = _repository(tmp_path, monkeypatch)
    first = red_ids.apply([_red("undecided-product", "prd.md:5", "Decide session expiry")], impl)
    _write(impl / ".preflight-reds.json", first)
    the_id = first["reds"][0]["id"]

    _close(common_dir, the_id)

    # Re-detected at a different line, restated unchanged.
    second = red_ids.apply([_red("undecided-product", "prd.md:11", "Decide session expiry")], impl)
    assert second["reds"] == [], "an answered decision must not be asked again"
    assert any(t["id"] == the_id for t in second["resolved"]), "the close must leave a tombstone"


def test_a_close_survives_repeated_rescans(tmp_path, monkeypatch):
    impl = tmp_path
    common_dir = _repository(tmp_path, monkeypatch)
    first = red_ids.apply([_red("contradiction", "prd.md:5", "Pick one storage backend")], impl)
    _write(impl / ".preflight-reds.json", first)
    the_id = first["reds"][0]["id"]
    _close(common_dir, the_id)

    for _ in range(3):
        out = red_ids.apply([_red("contradiction", "prd.md:5", "Pick one storage backend")], impl)
        _write(impl / ".preflight-reds.json", out)
        assert out["reds"] == [], "an unchanged decision stays suppressed across rescans"
        assert [t["id"] for t in out["resolved"]] == [the_id], "and its tombstone is not duplicated"


def test_a_tombstone_never_adopts_a_different_decision(tmp_path, monkeypatch):
    # THE FAIL-OPEN REGRESSION TEST. A cardinality-based pairing let a closed
    # decision's tombstone swallow a brand-new one at the same (kind, path): the
    # operator was never shown it and the hard gate opened on a question nobody
    # decided. Worse, the tombstone was re-added every run, so one close poisoned
    # that (kind, path) permanently.
    impl = tmp_path
    common_dir = _repository(tmp_path, monkeypatch)
    first = red_ids.apply([_red("undecided-product", "prd.md:5", "Decide session expiry")], impl)
    _write(impl / ".preflight-reds.json", first)
    _close(common_dir, first["reds"][0]["id"])
    closed = red_ids.apply([_red("undecided-product", "prd.md:5", "Decide session expiry")], impl)
    _write(impl / ".preflight-reds.json", closed)
    assert closed["reds"] == [] and len(closed["resolved"]) == 1

    # A genuinely new decision arrives at the SAME (kind, path), as the only
    # candidate -- the exact shape that used to be silently suppressed.
    fresh = red_ids.apply([_red("undecided-product", "prd.md:400", "Which payment provider ships first")], impl)
    assert len(fresh["reds"]) == 1, (
        "a never-answered decision must never inherit a closed decision's id: "
        "suppressing it opens the hard gate on a question nobody decided"
    )
    assert "payment" in fresh["reds"][0]["decision_needed"]


def test_two_findings_at_one_key_keep_distinct_ids_across_scans(tmp_path, monkeypatch):
    impl = tmp_path
    common_dir = _repository(tmp_path, monkeypatch)
    reds = [
        _red("undecided-product", "prd.md:5", "Decide session expiry"),
        _red("undecided-product", "prd.md:80", "Decide which payment provider ships first"),
    ]
    first = red_ids.apply(reds, impl)
    _write(impl / ".preflight-reds.json", first)
    ids = [r["id"] for r in first["reds"]]
    assert len(set(ids)) == 2, "two decisions must never share an id"

    _close(common_dir, ids[0])
    second = red_ids.apply(reds, impl)
    assert [r["id"] for r in second["reds"]] == [ids[1]], (
        "closing one must clear exactly one, and the other keeps its id"
    )


def test_a_defer_does_not_suppress(tmp_path):
    impl = tmp_path
    first = red_ids.apply([_red("undecided-product", "prd.md:5", "Undecided thing")], impl)
    _write(impl / ".preflight-reds.json", first)
    _write(impl / ".decisions.json",
           {"decisions": [{"id": first["reds"][0]["id"], "action": "defer", "answer": "later"}]})
    second = red_ids.apply([_red("undecided-product", "prd.md:5", "Undecided thing")], impl)
    assert len(second["reds"]) == 1, "a parked decision still blocks"


def test_a_stale_answer_cannot_pre_authorize_a_finding_not_yet_made(tmp_path, monkeypatch):
    impl = tmp_path
    _close(_repository(tmp_path, monkeypatch), "undecided-product:other.md:ffffffffffff")
    out = red_ids.apply([_red("undecided-product", "prd.md:5", "Undecided")], impl)
    assert len(out["reds"]) == 1, "an override naming no present RED must be ignored"


# --- failure posture ----------------------------------------------------------
def test_unreadable_decisions_file_suppresses_nothing(tmp_path):
    impl = tmp_path
    (impl / ".decisions.json").write_text("{ this is not json", encoding="utf-8")
    out = red_ids.apply([_red("undecided-product", "prd.md:5", "Undecided")], impl)
    assert len(out["reds"]) == 1, "a suppression file that cannot be read is not a suppression"


def test_unreadable_sidecar_is_a_hard_error_and_writes_nothing(tmp_path):
    impl = tmp_path
    sidecar = impl / ".preflight-reds.json"
    sidecar.write_text("{ corrupt", encoding="utf-8")
    with pytest.raises(red_ids.RedIdError):
        red_ids.apply([_red("undecided-product", "prd.md:5", "Undecided")], impl)
    assert sidecar.read_text(encoding="utf-8") == "{ corrupt", "the registry must not be clobbered"


def test_missing_sidecar_is_a_clean_first_run(tmp_path):
    out = red_ids.apply([_red("undecided-product", "prd.md:5", "Undecided")], tmp_path)
    assert len(out["reds"]) == 1 and out["resolved"] == []


def test_written_reds_carry_the_four_scan_fields_plus_the_id(tmp_path):
    out = red_ids.apply([_red("undecided-product", "prd.md:5", "Undecided")], tmp_path)
    assert set(out["reds"][0]) == {"id", *red_ids.RED_FIELDS}


# --- cli ----------------------------------------------------------------------
def test_cli_writes_the_sidecar_and_echoes_it(tmp_path, capsys):
    scan = tmp_path / "scan.json"
    _write(scan, {"reds": [_red("undecided-product", "prd.md:5", "Undecided")], "concerns": []})
    rc = red_ids.main(["--scan", str(scan), "--impl-artifacts", str(tmp_path)])
    assert rc == 0
    written = json.loads((tmp_path / ".preflight-reds.json").read_text(encoding="utf-8"))
    assert written == json.loads(capsys.readouterr().out)


def test_cli_dry_run_writes_nothing(tmp_path):
    scan = tmp_path / "scan.json"
    _write(scan, {"reds": [_red("undecided-product", "prd.md:5", "Undecided")]})
    assert red_ids.main(["--scan", str(scan), "--impl-artifacts", str(tmp_path), "--dry-run"]) == 0
    assert not (tmp_path / ".preflight-reds.json").exists()


def test_cli_from_sidecar_applies_a_close_without_a_new_scan(tmp_path, monkeypatch):
    common_dir = _repository(tmp_path, monkeypatch)
    scan = tmp_path / "scan.json"
    _write(scan, {"reds": [_red("undecided-product", "prd.md:5", "Undecided")]})
    red_ids.main(["--scan", str(scan), "--impl-artifacts", str(tmp_path)])
    the_id = json.loads((tmp_path / ".preflight-reds.json").read_text(encoding="utf-8"))["reds"][0]["id"]
    _close(common_dir, the_id)

    assert red_ids.main(["--from-sidecar", "--impl-artifacts", str(tmp_path)]) == 0
    after = json.loads((tmp_path / ".preflight-reds.json").read_text(encoding="utf-8"))
    assert after["reds"] == [], "the closed red is cleared"
    assert [t["id"] for t in after["resolved"]] == [the_id], "and leaves its tombstone"


def test_cli_mint_one_is_stable_and_touches_nothing(tmp_path, capsys):
    args = ["--mint-one", "budget-overrun", "impl/.escalation-3-1.md:4", "Re-scope, split, or hand off story 3-1"]
    assert red_ids.main(args) == 0
    first = capsys.readouterr().out.strip()
    assert red_ids.main(args) == 0
    assert capsys.readouterr().out.strip() == first, "the same item must mint the same id"
    assert first == red_ids.mint_id(
        "budget-overrun", "impl/.escalation-3-1.md:4", "Re-scope, split, or hand off story 3-1"
    )
    assert list(tmp_path.iterdir()) == [], "--mint-one must write nothing"


def test_cli_requires_exactly_one_input_mode(tmp_path):
    with pytest.raises(SystemExit):
        red_ids.main(["--impl-artifacts", str(tmp_path)])


def test_cli_rejects_a_malformed_scan(tmp_path, capsys):
    scan = tmp_path / "scan.json"
    _write(scan, {"reds": [{"kind": "undecided-product"}]})  # no source
    assert red_ids.main(["--scan", str(scan), "--impl-artifacts", str(tmp_path)]) == 2
    assert "error" in capsys.readouterr().err


# --- a RED close, read from the step log ----------------------------------------
_DECISION = "Decide the sample session length"
_DECISIONS_CLOSES = ("a-close-in-decisions-alone", "a-close-in-decisions-alone-at-the-command-line")


_CLOSE_CASES = [
    "a-close-the-step-log-holds",
    "a-close-at-the-command-line",
    "a-close-in-decisions-alone",
    "a-close-in-decisions-alone-at-the-command-line",
    "a-close-in-decisions-and-the-step-log",
    "no-step-log",
    "a-close-of-another-red",
    "an-entry-of-another-kind",
    "an-entry-with-no-kind",
    "an-entry-with-no-session",
    "an-entry-whose-session-is-no-text",
    "an-entry-whose-session-is-empty",
    "an-entry-with-no-time",
    "an-entry-whose-time-is-no-text",
    "an-entry-whose-time-is-empty",
    "an-entry-with-no-id",
    "an-id-that-is-no-text",
    "an-id-with-white-space-around-it",
    "an-id-of-no-red-form",
    "two-closes-among-other-entries",
    "a-step-log-that-does-not-read",
    "a-step-log-a-newer-release-wrote",
    "a-scan-with-no-red-and-a-step-log-that-does-not-read",
    "a-step-log-that-is-a-folder",
    "no-repository",
    "a-state-root-base-that-is-not-absolute",
    "the-common-dir-given",
]
# A fault put into the reader of the closes (launch_steps.red_closes) or into the override (red_ids.apply): the text of the
# shipped function and what stands in its place.
_EACH_KEY = 'isinstance(entry.get(key), str) and entry[key].strip() for key in ("session_id", "written_at")'
_NAMED = "        red = entry.get(RED_ID_KEY)\n"
_DROPPED = "step_log_closes(common_dir) if reconciled else set()"
# For each case that a script reading no step log at all would pass, a fault that fails it.
_CLOSE_FAULTS = {
    "a-close-in-decisions-and-the-step-log": ("apply", _DROPPED, 'step_log_closes(common_dir) - closed_ids(impl / ".decisions.json")'),
    "no-step-log": ("red_closes", "    closes: dict[str, dict] = {}\n", '    record_path("step-log", common_dir).stat()\n    closes = {}\n'),
    "a-close-of-another-red": ("apply", 'if r["id"] not in closed', "if not closed"),
    "an-entry-of-another-kind": ("red_closes", 'entry.get("entry") == RED_CLOSE', '"entry" in entry'),
    "an-entry-with-no-kind": ("red_closes", 'entry.get("entry") == RED_CLOSE', 'entry.get("entry") in (RED_CLOSE, None)'),
    "an-entry-with-no-session": ("red_closes", _EACH_KEY, _EACH_KEY.replace('"session_id", "written_at"', '"written_at",')),
    "an-entry-whose-session-is-no-text": ("red_closes", _EACH_KEY, 'entry.get(key) for key in ("session_id", "written_at")'),
    "an-entry-with-no-time": ("red_closes", _EACH_KEY, _EACH_KEY.replace('"session_id", "written_at"', '"session_id",')),
    "an-entry-whose-time-is-no-text": ("red_closes", _EACH_KEY, 'entry.get(key) for key in ("session_id", "written_at")'),
    "an-entry-with-no-id": ("red_closes", _NAMED, '        red = entry.get(RED_ID_KEY) or entry["answer"].split("\\n")[0][5:]\n'),
    "an-id-that-is-no-text": ("red_closes", _NAMED, _NAMED + "        red = red[0] if isinstance(red, list) else red\n"),
    "an-id-with-white-space-around-it": ("red_closes", _NAMED, _NAMED + "        red = red.strip()\n"),
    "an-id-of-no-red-form": ("red_closes", "RED_ID.fullmatch(red)", "red"),
    "a-scan-with-no-red-and-a-step-log-that-does-not-read": ("apply", _DROPPED, "step_log_closes(common_dir)"),
}


def _put_a_fault(monkeypatch, module, name, old, new):
    """The function `name` of `module` in the place of the shipped one, its one `old` made `new`."""
    source = inspect.getsource(getattr(module, name))
    assert source.count(old) == 1, f"the fault's anchor is gone from {name}"
    space = dict(vars(module))
    exec(compile(source.replace(old, new), f"a copy of {name}", "exec"), space)  # noqa: S102
    monkeypatch.setattr(module, name, space[name])


@pytest.mark.parametrize("case", [*_CLOSE_CASES, *(f"seeded-{case}" for case in _CLOSE_FAULTS)])
def test_close_only_from_step_log(case, tmp_path, monkeypatch, capsys):
    if not case.startswith("seeded-"):
        _closes_only_from_step_log(case, tmp_path, monkeypatch, capsys)
        return
    from lib import launch_steps

    name, old, new = _CLOSE_FAULTS[case.removeprefix("seeded-")]
    _put_a_fault(monkeypatch, red_ids if name == "apply" else launch_steps, name, old, new)
    with pytest.raises(AssertionError):
        _closes_only_from_step_log(case.removeprefix("seeded-"), tmp_path, monkeypatch, capsys)


def _closes_only_from_step_log(case, tmp_path, monkeypatch, capsys):
    """Check that `case` closes what the step log's RED closes name and nothing else, and what it says on stderr."""
    impl = tmp_path / "impl"
    impl.mkdir()
    common_dir = _repository(tmp_path, monkeypatch)
    kind = "undecided_product" if case == "an-id-of-no-red-form" else "undecided-product"
    reds = [_red(kind, "prd.md:5", _DECISION)]
    if case == "two-closes-among-other-entries":
        reds += [_red("contradiction", "adr.md:3", "Pick one sample store"),
                 _red("undecided-product", "prd.md:9", "Pick the sample payment provider")]
    first = red_ids.apply(reds, impl)
    _write(impl / ".preflight-reds.json", first)
    ids = [red["id"] for red in first["reds"]]
    the_id = ids[0]
    closed, named = [], None  # the ids the step log closes; what the one line on stderr names
    if case in ("a-close-the-step-log-holds", "a-close-at-the-command-line", "an-id-of-no-red-form"):
        _close(common_dir, the_id)
        closed = [] if case == "an-id-of-no-red-form" else [the_id]
    elif case in _DECISIONS_CLOSES or case == "a-close-in-decisions-and-the-step-log":
        _write(impl / ".decisions.json", {"decisions": [{"id": the_id, "answer": "Sample ruling.", "action": "close"}]})
        if case == "a-close-in-decisions-and-the-step-log":
            _close(common_dir, the_id)
            closed = [the_id]
    elif case == "a-close-of-another-red":
        _close(common_dir, "undecided-product:prd.md:0123456789ab")
    elif case.startswith(("an-entry-", "an-id-")):
        field, value = {
            "an-entry-of-another-kind": ("entry", "boundary-declaration"),
            "an-entry-with-no-kind": ("entry", None),
            "an-entry-with-no-session": ("session_id", None),
            "an-entry-whose-session-is-no-text": ("session_id", 7),
            "an-entry-whose-session-is-empty": ("session_id", ""),
            "an-entry-with-no-time": ("written_at", None),
            "an-entry-whose-time-is-no-text": ("written_at", 20260102),
            "an-entry-whose-time-is-empty": ("written_at", " "),
            "an-entry-with-no-id": ("red_id", None),
            "an-id-that-is-no-text": ("red_id", [the_id]),
            "an-id-with-white-space-around-it": ("red_id", f" {the_id} "),
        }[case]
        _close(common_dir, the_id, **{field: value})
    elif case == "two-closes-among-other-entries":
        _close(common_dir, the_id, entry="boundary-declaration", red_id=None)
        _close(common_dir, ids[1])
        _close(common_dir, ids[2], entry="pin-break")
        _close(common_dir, the_id)
        closed = [the_id, ids[1]]
    elif case in ("a-step-log-that-does-not-read", "a-step-log-a-newer-release-wrote"):
        _close(common_dir, the_id)
        line = b"no entry\n" if case == "a-step-log-that-does-not-read" else json.dumps(
            {"schema": 2, "entry": "red-close", "written_at": "2026-01-02T03:04:05Z", "session_id": "sample-session",
             "records": [], "answer": "red: sample\nSample ruling.\n", "red_id": the_id}).encode() + b"\n"
        with open(_step_log(common_dir), "ab") as handle:
            handle.write(line)
        named = "line 2" if case == "a-step-log-that-does-not-read" else "newer"
    elif case == "a-step-log-that-is-a-folder":
        _step_log(common_dir).mkdir(parents=True)
        named = "Is a directory"
    elif case == "a-scan-with-no-red-and-a-step-log-that-does-not-read":
        # With no red to drop, the step log is not read, and nothing is said of it.
        _close(common_dir, the_id)
        with open(_step_log(common_dir), "ab") as handle:
            handle.write(b"no entry\n")
        reds, ids = [], []
    elif case in ("no-repository", "the-common-dir-given"):
        _close(common_dir, the_id)
        elsewhere = tmp_path / "elsewhere"
        elsewhere.mkdir()
        monkeypatch.chdir(elsewhere)
        if case == "no-repository":
            named = "no .git at or above"
        else:
            closed = [the_id]
    elif case == "a-state-root-base-that-is-not-absolute":
        _close(common_dir, the_id)
        monkeypatch.setenv("ULTRACODE_STATE_ROOT", "sample-state")
        named = "not an absolute path"
    capsys.readouterr()

    if case.endswith("at-the-command-line"):
        assert red_ids.main(["--from-sidecar", "--impl-artifacts", str(impl)]) == 0
        out = json.loads((impl / ".preflight-reds.json").read_text(encoding="utf-8"))
    elif case == "the-common-dir-given":
        out = red_ids.apply(reds, impl, common_dir=common_dir)
    else:
        out = red_ids.apply(reds, impl)
    printed, err = capsys.readouterr()
    assert (json.loads(printed) == out) if case.endswith("at-the-command-line") else (printed == ""), printed
    assert [red["id"] for red in out["reds"]] == [red_id for red_id in ids if red_id not in closed], case
    assert [tombstone["id"] for tombstone in out["resolved"]] == sorted(closed), case
    if named is None:
        assert err == "", err
    else:
        lines = err.splitlines()
        assert len(lines) == 1 and lines[0].startswith("UltraCode-Goal: red_ids.py "), err
        assert "every pending RED stands" in lines[0] and named in lines[0], err


_INTEGRITY_KINDS = ("pin-mismatch", "damaged-pin", "hook-silencer", "unexplained-tip-move", "lost-tip-record", "changed-run-record")


@pytest.mark.parametrize("kind", _INTEGRITY_KINDS)
def test_integrity_reds_not_closable(kind, tmp_path, monkeypatch):
    from lib import vocab

    assert {name for name, rules in vocab.RED_KINDS.items() if not rules["overridable"]} == set(_INTEGRITY_KINDS)
    impl = tmp_path / "impl"
    impl.mkdir()
    common_dir = _repository(tmp_path, monkeypatch)
    decision = "Sample finding the invented input raised"
    reds = [_red(kind, "docs/sample.md:3", decision), _red("undecided-product", "docs/sample.md:3", decision)]
    first = red_ids.apply(reds, impl)
    _write(impl / ".preflight-reds.json", first)
    integrity, other = (red["id"] for red in first["reds"])
    assert integrity.startswith(kind + ":") and other.startswith("undecided-product:")
    for red_id in (integrity, other):
        _close(common_dir, red_id)
    out = red_ids.apply(reds, impl)
    assert [red["id"] for red in out["reds"]] == [integrity], "no close drops an integrity RED"
    assert [tombstone["id"] for tombstone in out["resolved"]] == [other], "the same close of another kind does"


def _kinds_of_the_checks(text):
    """The kind each check of a story start gives its RED, as the source `text` of preflight_check.py writes it: the value
    of each `kind` key that is a name of the module's. A text written in place, a finding's, is no RED's kind."""
    import functools

    import preflight_check

    named = [
        value
        for node in ast.walk(ast.parse(text))
        if isinstance(node, ast.Dict)
        for key, value in zip(node.keys, node.values)
        if isinstance(key, ast.Constant) and key.value == "kind" and isinstance(value, (ast.Name, ast.Attribute))
    ]
    return {functools.reduce(getattr, ast.unparse(value).split("."), preflight_check) for value in named}


@pytest.mark.parametrize("case", ["the-shipped-script", "seeded-a-check-of-a-kind-outside-the-list"])
def test_the_integrity_kinds_are_those_a_start_prints(case):
    text = (Path(red_ids.__file__).parent / "preflight_check.py").read_text(encoding="utf-8")
    if case.startswith("seeded"):
        # A check whose kind is another name of the module's: the one its hooks check looks for.
        text += '\n\ndef _sample_check() -> dict:\n    return {"kind": _GUARD_SCRIPT, "ok": False}\n'
    assert (_kinds_of_the_checks(text) == set(_INTEGRITY_KINDS)) is not case.startswith("seeded")


def _ids_built_in(text):
    """The lines of the Python source `text` that build a string of three parts joined by colons, the form of a RED
    id: an f-string, a `%` or `.format` template, a join on a colon or a concatenation."""
    hole = "\0"

    def shape(node):
        if isinstance(node, ast.JoinedStr):
            return "".join(hole if isinstance(part, ast.FormattedValue) else str(part.value) for part in node.values)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return shape(node.left) + shape(node.right)
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        return hole

    three = re.compile("\0:\0:\0")
    found = set()
    for node in ast.walk(ast.parse(text)):
        built = None
        if isinstance(node, (ast.JoinedStr, ast.BinOp)) and not (
            isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod)
        ):
            built = shape(node)
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod) and isinstance(node.left, ast.Constant):
            built = re.sub(r"%[-#0 +]*\d*(?:\.\d+)?[a-z]", hole, str(node.left.value))
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(
            node.func.value, ast.Constant
        ) and isinstance(node.func.value.value, str):
            if node.func.attr == "format":
                built = re.sub(r"\{[^{}]*\}", hole, node.func.value.value)
            elif node.func.attr == "join" and node.func.value.value == ":":
                built = three.pattern
        if built is not None and three.fullmatch(built):
            found.add(node.lineno)
    return sorted(found)


_BUILT_IN_THE_SCRIPT = {
    "seeded-an-f-string": 'def _sample_id(kind, path, digest):\n    return f"{kind}:{path}:{digest}"\n',
    "seeded-a-join": 'def _sample_id(kind, path, digest):\n    return ":".join((kind, path, digest))\n',
}


# The call that prints the one id of `--mint-one`, and the same id built by hand, in a form `_ids_built_in` does not read.
_MINT_ONE = "print(mint_id(args.mint_one[0], args.mint_one[1], args.mint_one[2]))"
_MINT_ONE_BY_HAND = 'print(str.join(":", (args.mint_one[0], bare_path(args.mint_one[1]), digest_of(args.mint_one[2]))))'


@pytest.mark.parametrize("case", ["the-command-line", "seeded-an-id-printed-by-another-path"])
def test_each_id_printed_is_the_minted_one(case, tmp_path, monkeypatch, capsys):
    """Whatever path prints an id, the id is the one the minting call gave, however another would be built."""
    from lib import ids

    if case.startswith("seeded"):
        _put_a_fault(monkeypatch, red_ids, "main", _MINT_ONE, _MINT_ONE_BY_HAND)
    monkeypatch.setattr(ids, "red_id", lambda kind, path, digest: f"sample-built-of-{kind}")
    _write(tmp_path / "scan.json", {"reds": [_red("contradiction", "adr.md:3", _DECISION)]})
    printed = []
    for words in (["--mint-one", "contradiction", "adr.md:3", _DECISION], ["--scan", str(tmp_path / "scan.json"), "--impl-artifacts", str(tmp_path)]):
        assert red_ids.main(words) == 0
        printed.append("sample-built-of-contradiction" in capsys.readouterr().out)
    assert printed == ([False, True] if case.startswith("seeded") else [True, True])


@pytest.mark.parametrize(
    "case", ["the-format", "the-digest-length", "no-id-built-in-the-script", *_BUILT_IN_THE_SCRIPT]
)
def test_ids_through_lib(case, monkeypatch):
    from lib import ids

    decision = "Pick the sample session length"
    if case == "the-format":
        calls = []

        def built(kind, bare_path, digest):
            calls.append((kind, bare_path, digest))
            return "sample-built-%d" % len(calls)

        monkeypatch.setattr(ids, "red_id", built)
        assert red_ids.mint_id(" undecided-product ", "docs/prd.md:42", decision) == "sample-built-1"
        assert calls == [("undecided-product", "docs/prd.md", red_ids.digest_of(decision))]
        assert [red["id"] for red in red_ids.reconcile([_red("contradiction", "adr.md:3", decision)])] == [
            "sample-built-2"
        ]
        return
    if case == "the-digest-length":
        monkeypatch.setattr(ids, "RED_DIGEST_LENGTH", 9)
        digest = red_ids.digest_of(decision)
        assert len(digest) == 9
        assert red_ids.mint_id("undecided-product", "docs/prd.md:42", decision) == "undecided-product:docs/prd.md:" + digest
        return
    text = Path(red_ids.__file__).read_text(encoding="utf-8")
    if case == "no-id-built-in-the-script":
        assert _ids_built_in(text) == [], "red_ids.py builds a RED id itself"
        # The scan reads the form lib/ids.py builds.
        assert _ids_built_in(Path(ids.__file__).read_text(encoding="utf-8")) != []
        return
    added_from = text.count("\n") + 3
    found = _ids_built_in(text + "\n\n" + _BUILT_IN_THE_SCRIPT[case])
    assert found and all(line >= added_from for line in found), found


_ESCALATION_READ = """\
import json
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
import preflight_check
import red_ids

impl, root = Path(sys.argv[2]), Path(sys.argv[3])
escalation = preflight_check._escalation_of(impl, "57-1-sample-story", root)
print(json.dumps({"closed": sorted(red_ids.closed_ids(impl / ".decisions.json")), "state": escalation["state"]}))
"""

_ESCALATION_MUTANTS = {
    "seeded-closes-read-from-another-file": (
        '        data = json.loads(decisions_path.read_text(encoding="utf-8"))\n',
        '        data = json.loads(decisions_path.with_name(".decisions-elsewhere.json").read_text(encoding="utf-8"))\n',
    ),
    "seeded-closes-read-from-nothing": (
        '    """Ids an operator closed. Unreadable or malformed suppresses nothing."""\n',
        '    """Ids an operator closed. Unreadable or malformed suppresses nothing."""\n    return set()\n',
    ),
}


def _escalation_close_problems(scripts, root):
    """What goes wrong when an escalation of the project at `root` is closed in `.decisions.json`, read through the
    scripts in `scripts` as the resume reads it: none when it reads open before the close and closed after."""
    impl = root / "_bmad-output" / "implementation-artifacts"
    impl.mkdir(parents=True)
    body = {
        "source": "_bmad-output/implementation-artifacts/57-1-sample-story.md:12",
        "kind": "gate-fail-needs-operator",
        "decision_needed": "Pick the sample remedy (a) or (b).",
        "evidence": "one invented line",
    }
    (impl / "escalation-57-1-sample-story.json").write_text(json.dumps(body), encoding="utf-8")
    env = _git_helper().kernel_env(root.parent / "home")

    def read():
        done = subprocess.run(
            [sys.executable, "-I", "-S", "-B", "-c", _ESCALATION_READ, str(scripts), str(impl), str(root)],
            cwd=root, env=env, capture_output=True, text=True, timeout=120, check=False,
        )
        assert done.returncode == 0, done.stderr
        return json.loads(done.stdout)

    problems = []
    before = read()
    if before != {"closed": [], "state": "open"}:
        problems.append(f"with no answer recorded the escalation reads {before}")
    the_id = red_ids.mint_id(body["kind"], body["source"], body["decision_needed"])
    _write(impl / ".decisions.json", {"decisions": [{"id": the_id, "answer": "Take (a).", "action": "close"}]})
    after = read()
    if after != {"closed": [the_id], "state": "closed"}:
        problems.append(f"closed in .decisions.json the escalation reads {after}")
    return problems


@pytest.mark.parametrize("case", ["an-escalation-closed-in-decisions", *_ESCALATION_MUTANTS])
def test_escalation_closes_stay_in_decisions(case, tmp_path):
    scripts = _SCRIPTS
    if case in _ESCALATION_MUTANTS:
        scripts = tmp_path / "scripts"
        shutil.copytree(_SCRIPTS, scripts, ignore=shutil.ignore_patterns("tests", "__pycache__"))
        old, new = _ESCALATION_MUTANTS[case]
        reader = scripts / "lib" / "escalations.py"
        text = reader.read_text(encoding="utf-8")
        assert text.count(old) == 1, "the mutant's anchor is gone from lib/escalations.py"
        reader.write_text(text.replace(old, new), encoding="utf-8")
    problems = _escalation_close_problems(scripts, tmp_path / "project")
    if case in _ESCALATION_MUTANTS:
        assert problems and all("closed in .decisions.json" in problem for problem in problems), problems
    else:
        assert problems == [], problems
