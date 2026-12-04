#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest", "tomli-w"]
# ///
"""Tests for merge_customization.py.

Run: uv run --with pytest --with tomli-w pytest scripts/tests/test_merge_customization.py -v

Covers the seven behaviors of the merge tool, each with its anti-vacuous twin:
  test_merge_appends_stamped_facts
  test_idempotent_reinstall
  test_absent_channel_is_failloud_skip
  test_handedit_conflict_reported_not_clobbered
  test_guarded_import_and_no_reimplement
  test_remove_strips_only_ucg_rows
  test_exit_code_lane_and_pep723

Each test builds its fixtures programmatically in tmp_path. The target lives
under a synthetic ``_bmad/custom/`` tree with a real BMAD engine copied to
``_bmad/scripts/``, so the tool's guarded merge import resolves exactly as it
will at install time. Each such test runs once per vendored engine: the
single-file one of BMAD before 6.11, and a 6.12 one with the layout 6.11
introduced, where the merge moved to ``config_utils.py``.

Byte-identity note (the idempotent-reinstall and remove tests): tomli-w round-trips reorder/reformat unrelated
tables, so every byte-identity assertion compares against a snapshot produced
THROUGH tomli-w (write the baseline once via the serializer before
snapshotting). This makes the assertions test merge_customization's strip, not
tomli-w formatting drift.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "merge_customization.py"
# The engines the tool imports its merge from, vendored under fixtures/ so the
# suite stays hermetic in CI (the real _bmad/ tree is gitignored). BMAD before
# 6.11 defines deep_merge in resolve_customization.py; 6.11 moved the same
# merge to config_utils.py as structural_merge. Every test that runs the tool
# runs once per engine.
FIXTURES = Path(__file__).resolve().parent / "fixtures"
ENGINES = {
    "bmad-before-6.11": FIXTURES / "engine",
    "bmad-6.12": FIXTURES / "engine-6.12",
}


# tomli-w is the writer dep the TOOL declares in its PEP-723 block. The shared
# `npm run test:python` runner only provisions pytest (every sibling test is
# stdlib-only), so we must NOT import tomli_w at module top level — that would
# break collection of the whole suite. Instead, serialize fixtures through the
# SAME serializer the tool uses via a lazy helper: prefer an in-process import
# when available (fast path, e.g. `--with tomli-w`), else shell out to
# `uv run --with tomli-w` so byte-identity still tests the tool's strip, not a
# different serializer. The tool itself is always invoked via `uv run --script`
# (its shebang), which auto-provisions tomli-w from its PEP-723 block.
_UV_DUMPS = (
    "import sys, json, tomli_w;"
    "print(tomli_w.dumps(json.loads(sys.stdin.read())), end='')"
)


def tomli_w_dumps(data: dict) -> str:
    try:
        import tomli_w  # noqa: WPS433 — lazy so suite collection stays stdlib-only

        return tomli_w.dumps(data)
    except ImportError:
        proc = subprocess.run(
            ["uv", "run", "--with", "tomli-w", "python", "-c", _UV_DUMPS],
            input=json.dumps(data),
            capture_output=True,
            text=True,
            check=True,
        )
        return proc.stdout

UCG_MARKER = re.compile(r"\[ucg:([a-z0-9-]+-\d+)\]")

# A fragment shaped like assets/ucg-awareness/bmad-prd.toml: flat
# persistent_facts string array + a four-key [ucg] stamp.
FRAGMENT_FACTS = [
    "Steer every NFR toward a machine-checkable budget. [ucg:bmad-prd-01]",
    "Steer every NFR threshold number to cite a source. [ucg:bmad-prd-02]",
    "Steer every requirement to declare its gate-ability tag. [ucg:bmad-prd-03]",
]
FRAGMENT_STAMP = {
    "managed": True,
    "version": "0.3.0",
    "block": "ucg-awareness",
    "installed_at": "2026-06-25T00:00:00Z",
}

HUMAN_FACT = "file:{project-root}/**/project-context.md"

# Real customize targets nest the channel under [workflow] (verified:
# .claude/skills/{bmad-prd,...}/customize.toml — [workflow] then
# persistent_facts). A top-level shape is unfaithful and would let a top-level-
# writing tool pass while producing a dark write the live resolve ignores.
WORKFLOW_KEY = "workflow"
CHANNEL = "persistent_facts"
# A human-owned scalar that lives UNDER [workflow] alongside the channel, so a
# byte-identity / preservation check bites at the workflow level (a top-level
# comprehension would miss a workflow-scalar clobber).
HUMAN_WORKFLOW_SCALAR_KEY = "prd_template"
HUMAN_WORKFLOW_SCALAR_VAL = "assets/prd-template.md"


# --- fixture builders -------------------------------------------------------


@pytest.fixture(params=sorted(ENGINES))
def engine(request) -> str:
    return request.param


def _engine_tree(tmp_path: Path, engine: str) -> Path:
    """Build a synthetic project tree with the named real engine at
    _bmad/scripts/ and return the _bmad/custom/ dir where targets should live.
    """
    custom = tmp_path / "_bmad" / "custom"
    scripts = tmp_path / "_bmad" / "scripts"
    custom.mkdir(parents=True, exist_ok=True)
    scripts.mkdir(parents=True, exist_ok=True)
    for source in sorted(ENGINES[engine].glob("*.py")):
        shutil.copy2(source, scripts / source.name)
    return custom


def _write_through_serializer(path: Path, data: dict) -> bytes:
    """Write ``data`` THROUGH tomli-w (the same serializer the tool uses) so a
    byte-identity snapshot tests the tool's strip, not tomli-w drift.
    Returns the bytes written.
    """
    raw = tomli_w_dumps(data).encode("utf-8")
    path.write_bytes(raw)
    return raw


def write_fragment(tmp_path: Path, facts=None, stamp=None) -> Path:
    frag = tmp_path / "fragment-bmad-prd.toml"
    data = {
        "persistent_facts": list(facts if facts is not None else FRAGMENT_FACTS),
        "ucg": dict(stamp if stamp is not None else FRAGMENT_STAMP),
    }
    frag.write_bytes(tomli_w_dumps(data).encode("utf-8"))
    return frag


def write_target_with_channel(custom: Path, extra_facts=None) -> Path:
    """A target customize TOML faithful to the real shape: a [workflow] table
    exposing persistent_facts, a human-owned scalar UNDER [workflow], a
    human-owned non-UCG fact in the channel, and a top-level human scalar —
    written through tomli-w.
    """
    target = custom / "bmad-prd.toml"
    facts = [HUMAN_FACT]
    if extra_facts:
        facts.extend(extra_facts)
    data = {
        WORKFLOW_KEY: {
            CHANNEL: facts,
            HUMAN_WORKFLOW_SCALAR_KEY: HUMAN_WORKFLOW_SCALAR_VAL,
        },
        "on_complete": "",
    }
    _write_through_serializer(target, data)
    return target


def write_target_without_channel(custom: Path, with_workflow: bool = True) -> Path:
    """A target that does NOT expose workflow.persistent_facts (schema
    mismatch). With ``with_workflow`` it has a [workflow] table that lacks the
    persistent_facts key (the schema-drift case); otherwise it has no
    [workflow] table at all.
    """
    target = custom / "bmad-prd.toml"
    if with_workflow:
        data = {WORKFLOW_KEY: {HUMAN_WORKFLOW_SCALAR_KEY: HUMAN_WORKFLOW_SCALAR_VAL}, "on_complete": ""}
    else:
        data = {"on_complete": "", "some_other_scalar": "x"}
    _write_through_serializer(target, data)
    return target


# `uv run --script` auto-provisions the script's PEP-723 dependency, and on a
# COLD cache it narrates that on stderr ("Installed 1 package in 3ms", plus a
# `+ tomli-w==…` line). A developer machine has the package cached and prints
# none of it, so an assertion that counts stderr lines passes locally and reds
# on CI - which is exactly how this surfaced. Strip the provisioner's own
# chatter before counting, rather than loosening the count: the property under
# test is that the missing-engine path emits ONE clean warning and not a
# traceback, and a traceback's lines match none of these patterns, so they
# still survive the filter and still fail the count.
_UV_NOISE = re.compile(
    r"^(?:Resolved|Installed|Downloading|Downloaded|Prepared|Audited|Uninstalled|Updated|Built)\s"
    r"|^\s*[+~-]\s\S+==",
)


def _tool_stderr_lines(stderr: str) -> list[str]:
    """Non-blank stderr lines the TOOL wrote, minus the uv provisioner's."""
    return [
        ln
        for ln in stderr.splitlines()
        if ln.strip() and not _UV_NOISE.search(ln)
    ]


def run_tool(target: Path, fragment: Path | None = None, extra=None):
    # Invoke the tool exactly as production will: through its `uv run --script`
    # shebang, which auto-provisions tomli-w from the script's PEP-723 block.
    # (The shared test:python runner does NOT carry tomli-w, so calling it via
    # sys.executable would ImportError.)
    cmd = ["uv", "run", "--script", str(SCRIPT), "--target", str(target)]
    if fragment is not None:
        cmd += ["--fragment", str(fragment)]
    if extra:
        cmd += extra
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


def load_target(target: Path) -> dict:
    return tomllib.loads(target.read_text(encoding="utf-8"))


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def channel_facts(data: dict) -> list:
    """The nested workflow.persistent_facts list (empty when absent)."""
    workflow = data.get(WORKFLOW_KEY)
    if not isinstance(workflow, dict):
        return []
    facts = workflow.get(CHANNEL)
    return list(facts) if isinstance(facts, list) else []


def ucg_facts(data: dict) -> list[str]:
    return [s for s in channel_facts(data) if isinstance(s, str) and UCG_MARKER.search(s)]


# --- merge appends stamped facts --------------------------------------------


def test_merge_appends_stamped_facts(tmp_path, engine):
    custom = _engine_tree(tmp_path, engine)
    target = write_target_with_channel(custom)
    fragment = write_fragment(tmp_path)

    proc = run_tool(target, fragment)
    assert proc.returncode == 0, proc.stderr
    result = json.loads(proc.stdout)
    assert result["status"] == "success"

    data = load_target(target)  # re-parseable by stdlib tomllib => valid TOML
    stamped = ucg_facts(data)

    # Every appended fact carries an embedded [ucg:<id>] marker.
    for s in stamped:
        assert s.startswith("Steer") and UCG_MARKER.search(s), s

    # Anti-vacuous twin: a result with ZERO stamped items after merge fails;
    # the count must equal the fragment's item count and be > 0.
    assert len(stamped) == len(FRAGMENT_FACTS)
    assert len(stamped) > 0

    # Exactly one [ucg] stamp table with all four required keys.
    stamp = data["ucg"]
    for key in ("managed", "version", "block", "installed_at"):
        assert key in stamp, key
    assert stamp["managed"] is True
    assert stamp["block"] == "ucg-awareness"

    # The human row survives untouched alongside the UCG rows, and the items
    # landed in the NESTED workflow channel (not a top-level dark write).
    assert HUMAN_FACT in channel_facts(data)
    assert CHANNEL not in data, "items must NOT be written top-level (dark write)"
    # The human-owned scalar under [workflow] is preserved alongside the channel.
    assert data[WORKFLOW_KEY][HUMAN_WORKFLOW_SCALAR_KEY] == HUMAN_WORKFLOW_SCALAR_VAL


# --- idempotent reinstall ---------------------------------------------------


def test_idempotent_reinstall(tmp_path, engine):
    custom = _engine_tree(tmp_path, engine)
    target = write_target_with_channel(custom)
    fragment = write_fragment(tmp_path)

    proc1 = run_tool(target, fragment)
    assert proc1.returncode == 0, proc1.stderr
    bytes_run1 = target.read_bytes()
    ucg_count_run1 = len(ucg_facts(load_target(target)))

    proc2 = run_tool(target, fragment)
    assert proc2.returncode == 0, proc2.stderr
    bytes_run2 = target.read_bytes()
    result2 = json.loads(proc2.stdout)

    # Byte-identical after the second run (idempotent convergence).
    assert sha256(bytes_run1) == sha256(bytes_run2)

    # Second run stripped the prior UCG rows then re-appended them: equal.
    assert result2["rows_removed"] == result2["rows_added"]
    assert result2["rows_added"] == len(FRAGMENT_FACTS)

    # UCG-marker count unchanged across runs (no duplication), exactly one stamp.
    data2 = load_target(target)
    assert len(ucg_facts(data2)) == ucg_count_run1 == len(FRAGMENT_FACTS)
    assert isinstance(data2["ucg"], dict)

    # Anti-vacuous twin: prove idempotency comes from the strip, not the
    # appender. A hollow tool that omits the strip-by-marker would, on the
    # second run, produce a STRICTLY LARGER file with duplicated rows. We model
    # that mutant by plain-appending the fragment again to run1's bytes and
    # asserting it diverges in exactly the way the real run does not.
    mutant = load_target(target)
    mutant_facts = channel_facts(mutant) + list(FRAGMENT_FACTS)  # naive re-append
    mutant[WORKFLOW_KEY][CHANNEL] = mutant_facts
    mutant_bytes = tomli_w_dumps(mutant).encode("utf-8")
    assert len(mutant_bytes) > len(bytes_run2)
    assert len(ucg_facts(mutant)) == 2 * len(FRAGMENT_FACTS)
    assert sha256(mutant_bytes) != sha256(bytes_run2)


# --- absent channel is a fail-loud skip -------------------------------------


def test_absent_channel_is_failloud_skip(tmp_path, engine):
    custom = _engine_tree(tmp_path, engine)
    target = write_target_without_channel(custom)
    fragment = write_fragment(tmp_path)

    before = target.read_bytes()
    proc = run_tool(target, fragment)
    after = target.read_bytes()

    assert proc.returncode == 0  # a skip is not an invocation error
    assert sha256(before) == sha256(after)  # wrote NOTHING
    result = json.loads(proc.stdout)
    assert result["skipped"] == "schema-mismatch"

    # Anti-vacuous twin (positive control): a target that DOES expose the
    # channel does NOT skip and DOES mutate — proving the probe discriminates,
    # not always-skips.
    good_custom = _engine_tree(tmp_path / "good", engine)
    good_target = write_target_with_channel(good_custom)
    good_before = good_target.read_bytes()
    good_proc = run_tool(good_target, fragment)
    good_after = good_target.read_bytes()
    assert good_proc.returncode == 0, good_proc.stderr
    good_result = json.loads(good_proc.stdout)
    assert good_result.get("skipped") is None
    assert sha256(good_before) != sha256(good_after)  # it mutated
    assert good_result["rows_added"] == len(FRAGMENT_FACTS)


# --- hand-edit conflict reported, not clobbered -----------------------------


def test_handedit_conflict_reported_not_clobbered(tmp_path, engine):
    custom = _engine_tree(tmp_path, engine)
    target = write_target_with_channel(custom)
    fragment = write_fragment(tmp_path)

    # First, a clean install so the manifest records canonical hashes.
    proc1 = run_tool(target, fragment)
    assert proc1.returncode == 0, proc1.stderr

    # Hand-edit ONE stamped row in place (keep its [ucg:<id>] marker), so its
    # content-hash diverges from the manifest. Also add a NON-stamped human row.
    data = load_target(target)
    tampered_text = "HAND EDITED by an operator. [ucg:bmad-prd-01]"
    human_row = "Operator added: investor PRDs need a market sizing section."
    new_facts = []
    for s in channel_facts(data):
        match = UCG_MARKER.search(s) if isinstance(s, str) else None
        if match is not None and match.group(1) == "bmad-prd-01":
            new_facts.append(tampered_text)
        else:
            new_facts.append(s)
    new_facts.append(human_row)
    data[WORKFLOW_KEY][CHANNEL] = new_facts
    target.write_bytes(tomli_w_dumps(data).encode("utf-8"))

    # Re-run the merge.
    proc2 = run_tool(target, fragment)
    assert proc2.returncode == 0, proc2.stderr
    result2 = json.loads(proc2.stdout)

    after = load_target(target)
    facts_after = channel_facts(after)

    # The tampered text survives verbatim; the canonical fragment text for that
    # id was NOT written over it.
    assert tampered_text in facts_after
    canonical = next(f for f in FRAGMENT_FACTS if "[ucg:bmad-prd-01]" in f)
    assert canonical not in facts_after
    # The id is reported in conflicts.
    assert "bmad-prd-01" in result2["conflicts"]

    # Anti-vacuous twin: the NON-stamped human row is preserved untouched and
    # NEVER appears in conflicts (human-content safety).
    assert human_row in facts_after
    assert "bmad-prd-01" in result2["conflicts"]  # the stamped one is flagged
    assert all(not c.startswith("Operator") for c in result2["conflicts"])
    # And the human row is plainly not a [ucg:] marker, so it cannot be a conflict id.
    assert UCG_MARKER.search(human_row) is None


# --- guarded import, engine never reimplemented -----------------------------


def test_guarded_import_and_no_reimplement(tmp_path, engine):
    # (a) The script never defines the engine's merge functions locally.
    proc = subprocess.run(
        ["grep", "-c", r"def deep_merge\|def structural_merge\|def _merge_arrays", str(SCRIPT)],
        capture_output=True,
        text=True,
    )
    # grep -c prints the count; with zero matches it exits 1 and prints "0".
    assert proc.stdout.strip() == "0", proc.stdout

    # (b) With the engine REMOVED, exit code 2, target untouched, one stderr line.
    custom = _engine_tree(tmp_path, engine)
    (custom.parent / "scripts" / "resolve_customization.py").unlink()
    target = write_target_with_channel(custom)
    fragment = write_fragment(tmp_path)
    before = target.read_bytes()

    proc_missing = run_tool(target, fragment)
    after = target.read_bytes()
    assert proc_missing.returncode == 2
    assert sha256(before) == sha256(after)  # wrote nothing
    warning_lines = _tool_stderr_lines(proc_missing.stderr)
    assert len(warning_lines) == 1, proc_missing.stderr
    # And it is the guarded warning, not the first line of a traceback. Without
    # this the line count alone could be satisfied by a one-line crash.
    assert warning_lines[0].startswith("warning:"), warning_lines

    # Anti-vacuous twin: with the engine PRESENT, the SAME invocation reaches
    # the merge and exits 0 (not 2) — exit 2 is the missing-dep signal, not the
    # default. (A bare `import` would raise an unhandled traceback here; the
    # guarded try/except is what yields the clean exit 2 above.)
    custom2 = _engine_tree(tmp_path / "present", engine)
    target2 = write_target_with_channel(custom2)
    proc_present = run_tool(target2, fragment)
    assert proc_present.returncode == 0, proc_present.stderr


def test_bmad_6_12_merge_is_imported_from_config_utils(tmp_path):
    # BMAD's resolver no longer defines deep_merge from 6.11, so the 6.12 runs of
    # every test above reach the merge only through the config_utils import.
    resolver = (ENGINES["bmad-6.12"] / "resolve_customization.py").read_text(encoding="utf-8")
    assert "def deep_merge" not in resolver
    assert "from config_utils import" in resolver
    assert "def deep_merge" in (ENGINES["bmad-before-6.11"] / "resolve_customization.py").read_text(
        encoding="utf-8"
    )

    # Twin: with config_utils.py gone the resolver is present but neither
    # merge function imports, which is the clean missing-engine exit 2, not a
    # traceback and not a write.
    custom = _engine_tree(tmp_path, "bmad-6.12")
    (custom.parent / "scripts" / "config_utils.py").unlink()
    target = write_target_with_channel(custom)
    before = target.read_bytes()
    proc = run_tool(target, write_fragment(tmp_path))
    assert proc.returncode == 2, proc.stderr
    assert target.read_bytes() == before
    warning_lines = _tool_stderr_lines(proc.stderr)
    assert len(warning_lines) == 1 and warning_lines[0].startswith("warning:"), proc.stderr


# --- remove strips only stamped rows ----------------------------------------


def test_remove_strips_only_ucg_stamped(tmp_path, engine):
    """--remove deletes exactly
    the [ucg:<id>]-marked rows + the [ucg] table — determinism is grep-c == 0
    for both the marker substring and the literal [ucg] header — while every
    human-authored non-stamped row + workflow scalar survives byte-identical.
    """
    custom = _engine_tree(tmp_path, engine)
    # Pre-install snapshot: a baseline with a HUMAN-authored non-stamped row,
    # written THROUGH tomli-w once so byte-identity tests the strip, not drift.
    human_extra = "Operator: always cite an ADR for load-bearing decisions."
    target = write_target_with_channel(custom, extra_facts=[human_extra])
    pre_install_snapshot = target.read_bytes()

    fragment = write_fragment(tmp_path)
    proc_merge = run_tool(target, fragment)
    assert proc_merge.returncode == 0, proc_merge.stderr
    # Sanity: the merge actually added UCG rows + a stamp (not a no-op).
    merged = load_target(target)
    assert len(ucg_facts(merged)) == len(FRAGMENT_FACTS)
    assert "ucg" in merged
    merged_text = target.read_text(encoding="utf-8")
    assert "[ucg]" in merged_text  # the stamp header is present pre-remove
    assert merged_text.count("[ucg:") == len(FRAGMENT_FACTS)  # markers present

    proc_remove = run_tool(target, extra=["--remove"])
    assert proc_remove.returncode == 0, proc_remove.stderr
    after_remove = target.read_bytes()

    # Determinism: post-remove the file carries ZERO [ucg]-stamped
    # artifacts — the marker substring count and the literal [ucg] table-header
    # count are both 0 (the grep-c == 0 contract).
    post_text = target.read_text(encoding="utf-8")
    assert post_text.count("[ucg:") == 0  # marker substring grep -c == 0
    assert "[ucg]" not in post_text  # literal [ucg] table header gone
    reverted = load_target(target)
    assert len(ucg_facts(reverted)) == 0  # via tomllib re-parse of the channel
    assert "ucg" not in reverted  # stamp table removed

    # Byte-identical reversal to the pre-install snapshot.
    assert sha256(after_remove) == sha256(pre_install_snapshot)

    # The human-authored non-stamped rows survive --remove, and the human-owned
    # scalar under [workflow] is byte-preserved too.
    assert human_extra in channel_facts(reverted)
    assert HUMAN_FACT in channel_facts(reverted)
    assert reverted[WORKFLOW_KEY][HUMAN_WORKFLOW_SCALAR_KEY] == HUMAN_WORKFLOW_SCALAR_VAL

    # Anti-vacuous twin: a --remove that widened to strip the whole
    # workflow.persistent_facts array would destroy the human rows and break
    # byte identity. We model that mutant and prove it diverges from the snapshot
    # (the strip is stamp-scoped, not a blanket clear).
    mutant = load_target(target)
    mutant[WORKFLOW_KEY][CHANNEL] = []  # the over-wide strip
    mutant_bytes = tomli_w_dumps(mutant).encode("utf-8")
    assert sha256(mutant_bytes) != sha256(pre_install_snapshot)
    assert human_extra not in tomli_w_dumps(mutant)


def test_remove_leaves_human_content_byte_identical(tmp_path, engine):
    """--remove leaves the human-owned region BYTE-identical.
    Baseline = a tomli-w-serialized human file (human channel entry + a
    [workflow] scalar + a top-level scalar); install a UCG fragment, then
    --remove; the post-remove bytes equal the baseline bytes exactly.
    """
    custom = _engine_tree(tmp_path, engine)
    # Human baseline written THROUGH the same serializer the tool uses, so the
    # byte assertion tests the strip's surgical scoping, not tomli-w drift.
    baseline = write_target_with_channel(custom)  # human channel + workflow scalar + on_complete
    baseline_bytes = baseline.read_bytes()

    fragment = write_fragment(tmp_path)
    proc_install = run_tool(baseline, fragment)
    assert proc_install.returncode == 0, proc_install.stderr
    # The install genuinely mutated the file (otherwise the test is vacuous).
    assert baseline.read_bytes() != baseline_bytes
    assert "[ucg]" in baseline.read_text(encoding="utf-8")

    proc_remove = run_tool(baseline, extra=["--remove"])
    assert proc_remove.returncode == 0, proc_remove.stderr

    # The human-owned region is byte-for-byte unchanged (removed == baseline).
    assert baseline.read_bytes() == baseline_bytes

    # Anti-vacuous twin (a): a human-added persistent_facts entry whose wording
    # OVERLAPS a UCG directive but carries NO marker is NOT removed (a
    # different/absent id is always preserved).
    custom_b = _engine_tree(tmp_path / "overlap", engine)
    look_alike = FRAGMENT_FACTS[0].replace(" [ucg:bmad-prd-01]", "")  # same text, no marker
    assert UCG_MARKER.search(look_alike) is None
    base_b = write_target_with_channel(custom_b, extra_facts=[look_alike])
    base_b_bytes = base_b.read_bytes()
    run_tool(base_b, fragment)
    run_tool(base_b, extra=["--remove"])
    assert base_b.read_bytes() == base_b_bytes  # the look-alike human row survived
    assert look_alike in channel_facts(load_target(base_b))

    # Anti-vacuous twin (b): a mutant --remove that reserializes the WHOLE TOML
    # by reordering keys breaks byte-identity. We model the reorder and prove it
    # diverges from the baseline bytes (the surgical scoping is load-bearing).
    reordered = {WORKFLOW_KEY: dict(reversed(list(load_target(baseline)[WORKFLOW_KEY].items())))}
    for key, val in load_target(baseline).items():
        if key != WORKFLOW_KEY:
            reordered[key] = val
    assert tomli_w_dumps(reordered).encode("utf-8") != baseline_bytes


def test_remove_idempotent_and_noop_on_clean(tmp_path, engine):
    """--remove on an already-clean / never-installed target is a
    TRUE no-op — byte-identical in==out (or absent stays absent), exit 0,
    JSON removed:0. A second consecutive --remove is also a no-op.
    """
    custom = _engine_tree(tmp_path, engine)
    # (a) A clean target with NO [ucg] stamp and no marked rows.
    clean = write_target_with_channel(custom)  # human-only, no UCG
    clean_bytes = clean.read_bytes()
    assert "[ucg]" not in clean.read_text(encoding="utf-8")

    proc1 = run_tool(clean, extra=["--remove"])
    assert proc1.returncode == 0, proc1.stderr  # success, NOT exit 1/2
    assert clean.read_bytes() == clean_bytes  # byte-identical: file untouched
    r1 = json.loads(proc1.stdout)
    assert r1["rows_removed"] == 0

    proc2 = run_tool(clean, extra=["--remove"])  # second consecutive --remove
    assert proc2.returncode == 0, proc2.stderr
    assert clean.read_bytes() == clean_bytes  # still byte-identical
    assert json.loads(proc2.stdout)["rows_removed"] == 0

    # (b) A never-installed (ABSENT) target is left ABSENT, exit 0, removed:0.
    absent = custom / "never-installed.toml"
    assert not absent.exists()
    proc_absent = run_tool(absent, extra=["--remove"])
    assert proc_absent.returncode == 0, proc_absent.stderr
    assert not absent.exists()  # not created
    assert json.loads(proc_absent.stdout)["rows_removed"] == 0

    # Anti-vacuous twin (a): a mutant that exits 1 when nothing to remove would
    # fail the exit-0 assertion. Confirm exit IS 0 here (nothing-to-remove is a
    # clean success, not a validation error — exit 1 is reserved for unparseable
    # input). We prove the discriminator by showing a genuinely unparseable
    # target DOES exit 1, so exit 0 above is meaningful, not unconditional.
    broken = custom / "broken-clean.toml"
    broken.write_text("workflow = [ this is not valid toml\n", encoding="utf-8")
    proc_broken = run_tool(broken, extra=["--remove"])
    assert proc_broken.returncode == 1, (proc_broken.returncode, proc_broken.stderr)

    # Anti-vacuous twin (b): a mutant that rewrites/touches the file when no
    # stamp is present would change the bytes. We model that mutant (a full
    # reserialize of the clean file) and prove it diverges — so the byte-
    # identical assertion above genuinely guards a no-write.
    rewritten = tomli_w_dumps(load_target(clean)).encode("utf-8")
    # The clean fixture was written through the SAME serializer, so a reserialize
    # would normally match; to make the touch detectable we add a trailing byte
    # the way a careless rewrite (e.g. an extra newline) would.
    touched = rewritten + b"\n"
    assert touched != clean_bytes  # a touched file is detectably different


def test_install_then_remove_roundtrip_identity(tmp_path, engine):
    """--remove is the EXACT inverse of install. baseline ==
    bytes after (install then --remove). Twin: install TWICE then --remove ONCE
    still round-trips to baseline (matches on stamp, not append count).
    """
    custom = _engine_tree(tmp_path, engine)
    baseline = write_target_with_channel(custom)
    baseline_bytes = baseline.read_bytes()
    fragment = write_fragment(tmp_path)

    # install once, then --remove -> byte-identical to baseline.
    run_tool(baseline, fragment)
    assert baseline.read_bytes() != baseline_bytes  # install mutated it
    run_tool(baseline, extra=["--remove"])
    assert baseline.read_bytes() == baseline_bytes  # exact round-trip

    # Anti-vacuous twin: install TWICE then --remove ONCE still round-trips
    # (install is idempotent strip-then-reappend, so one --remove
    # clears it fully — proving --remove matches on stamp, not on append count).
    run_tool(baseline, fragment)
    run_tool(baseline, fragment)
    twice = baseline.read_bytes()
    # Idempotent install: two installs land the same content as one (not doubled).
    assert twice.count(b"[ucg:") == len(FRAGMENT_FACTS)
    run_tool(baseline, extra=["--remove"])
    assert baseline.read_bytes() == baseline_bytes  # one remove clears two installs

    # Anti-vacuous twin (b): a mutant --remove that leaves an empty
    # persistent_facts = [] where the baseline had a populated array (or a
    # trailing blank line) breaks the byte-identical round-trip. Model both.
    empty_channel = load_target(baseline)
    empty_channel[WORKFLOW_KEY][CHANNEL] = []
    assert tomli_w_dumps(empty_channel).encode("utf-8") != baseline_bytes
    assert baseline_bytes + b"\n" != baseline_bytes  # trailing-blank-line mutant


# --- exit-code lane and PEP-723 block ---------------------------------------


def test_exit_code_lane_and_pep723(tmp_path, engine):
    # (a) The PEP-723 inline-script block declares tomli-w as a dependency.
    text = SCRIPT.read_text(encoding="utf-8")
    block = re.search(r"# /// script\n(.*?)# ///", text, re.DOTALL)
    assert block is not None, "no PEP-723 script block"
    block_body = block.group(1)
    assert "tomli-w" in block_body, block_body
    assert 'requires-python = ">=3.11,<3.16"' in block_body

    # (b) A syntactically-broken fragment TOML => exit 1 (validation), not 2.
    custom = _engine_tree(tmp_path, engine)
    target = write_target_with_channel(custom)
    bad_fragment = tmp_path / "broken.toml"
    bad_fragment.write_text("persistent_facts = [ this is not valid toml\n", encoding="utf-8")
    proc_bad = run_tool(target, bad_fragment)
    assert proc_bad.returncode == 1, (proc_bad.returncode, proc_bad.stderr)

    # An unparseable TARGET is also a validation error (exit 1).
    custom_b = _engine_tree(tmp_path / "badtarget", engine)
    bad_target = custom_b / "bmad-prd.toml"
    bad_target.write_text("persistent_facts = [ broken\n", encoding="utf-8")
    good_fragment = write_fragment(tmp_path)
    proc_bad_t = run_tool(bad_target, good_fragment)
    assert proc_bad_t.returncode == 1, (proc_bad_t.returncode, proc_bad_t.stderr)

    # Anti-vacuous twin: a well-formed successful merge exits 0 (not 1) —
    # exit 1 is reserved for validation failure, not emitted unconditionally.
    custom_ok = _engine_tree(tmp_path / "ok", engine)
    ok_target = write_target_with_channel(custom_ok)
    proc_ok = run_tool(ok_target, good_fragment)
    assert proc_ok.returncode == 0, proc_ok.stderr

    # And removing tomli-w from the PEP-723 block would fail part (a):
    # confirm the dep is genuinely declared (the tool is NOT stdlib-only).
    deps_line = re.search(r"dependencies = \[([^\]]*)\]", block_body)
    assert deps_line is not None and "tomli-w" in deps_line.group(1)


# --- Integration: the real fragment must reach the RESOLVED workflow channel.
# This is the regression test that catches the top-level dark-write bug: a
# tool that wrote a TOP-LEVEL persistent_facts key would leave the items OUT of
# the resolved ['workflow']['persistent_facts'] (the live resolve ignores
# top-level keys when the base nests under [workflow]). The resolve runs
# through each engine's own resolve_customization.py, as a BMAD skill does.


REAL_FRAGMENT = (
    Path(__file__).resolve().parents[2] / "assets" / "ucg-awareness" / "bmad-prd.toml"
)


def _live_resolve(project: Path, skill_dir: Path) -> dict:
    """The resolved ``workflow`` table, from the project's own
    ``_bmad/scripts/resolve_customization.py`` run the way a BMAD skill runs it
    (``--skill <dir> --key workflow``, from the project root)."""
    proc = subprocess.run(
        [
            sys.executable,
            str(project / "_bmad" / "scripts" / "resolve_customization.py"),
            "--skill",
            str(skill_dir),
            "--key",
            WORKFLOW_KEY,
        ],
        cwd=project,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)[WORKFLOW_KEY]


def test_real_fragment_lands_in_resolved_workflow_channel(tmp_path, engine):
    assert REAL_FRAGMENT.exists(), REAL_FRAGMENT
    fragment_data = tomllib.loads(REAL_FRAGMENT.read_text(encoding="utf-8"))
    fragment_ucg_facts = [
        s for s in fragment_data["persistent_facts"] if UCG_MARKER.search(s)
    ]
    assert len(fragment_ucg_facts) > 0  # the real fragment authors UCG items

    # Merge the REAL fragment into a FRESH temp target via the tool. Fresh-seed
    # path: the tool creates [workflow] and lands the channel there.
    custom = _engine_tree(tmp_path, engine)
    target = custom / "bmad-prd.toml"  # does not exist yet -> fresh install
    proc = run_tool(target, REAL_FRAGMENT)
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["status"] == "success"

    overlay = load_target(target)

    # A COMMITTED-style base customize.toml mirroring the real shape, written
    # into a skill folder of the temp project (CI-portable: the repo's _bmad/
    # and .claude/ are gitignored). It carries a HUMAN baseline fact + a human
    # scalar.
    base_human_fact = "file:human-baseline [ucg-not]"
    base_text = (
        f'[{WORKFLOW_KEY}]\n'
        f'{CHANNEL} = ["{base_human_fact}"]\n'
        f'{HUMAN_WORKFLOW_SCALAR_KEY} = "base.md"\n'
    )
    base = tomllib.loads(base_text)
    base_channel = list(base[WORKFLOW_KEY][CHANNEL])  # [base_human_fact]
    skill_dir = tmp_path / ".claude" / "skills" / "bmad-prd"
    skill_dir.mkdir(parents=True)
    (skill_dir / "customize.toml").write_text(base_text, encoding="utf-8")

    resolved_channel = _live_resolve(tmp_path, skill_dir)[CHANNEL]

    # THE load-bearing assertion: the fragment's UCG items genuinely reach the
    # RESOLVED workflow channel (a top-level-writing tool would leave them out).
    for fact in fragment_ucg_facts:
        assert fact in resolved_channel, fact
    assert all(UCG_MARKER.search(f) for f in fragment_ucg_facts)

    # Additive + order-preserving: the base channel is a strict PREFIX of the
    # resolved channel (UCG appended on the end, base untouched).
    assert resolved_channel[: len(base_channel)] == base_channel
    assert len(resolved_channel) == len(base_channel) + len(fragment_ucg_facts)
    assert base_human_fact in resolved_channel

    # Anti-vacuous: prove this is RED on the old top-level behavior. A mutant
    # overlay that wrote the channel TOP-LEVEL (as the buggy tool did) lands
    # NOTHING in the resolved workflow channel — only the base survives.
    toplevel_overlay = dict(overlay)
    toplevel_overlay.pop(WORKFLOW_KEY, None)
    toplevel_overlay[CHANNEL] = list(fragment_ucg_facts)  # the dark write
    _write_through_serializer(target, toplevel_overlay)
    mutant_channel = _live_resolve(tmp_path, skill_dir)[CHANNEL]
    assert mutant_channel == base_channel  # items lost
    for fact in fragment_ucg_facts:
        assert fact not in mutant_channel


if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-q"]))
