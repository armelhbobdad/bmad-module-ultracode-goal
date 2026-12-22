#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""A story's typed escalation sidecar, as a resume reads it: the one reader of `escalation-<story>.json`.

A shared kernel module, not a command: scripts import it as
``from lib import escalations``.

- ``escalation_of`` says whether the sidecar of a story asks for a decision
  nobody has closed, is closed, or hands work to the next invocation;
- ``sidecar_ids`` is the ids a close of it may stand under, and
  ``closed_ids`` the ids `.decisions.json` holds closed.

`preflight_check.py` routes a story start by it, and `resolve_write.py` takes a
close only of a sidecar that is open. Stdlib only.
"""

from __future__ import annotations

import json
from pathlib import Path

from lib import ids

# Typed escalation sidecar kinds that hand work to the next invocation rather
# than ask a human for a decision (references/execute.md, "durable work and
# advanced no row"). A subset of drive_epic.HANDOFF_KINDS, pinned by a test:
# `operator-evidence-owed` is a handoff to the driver but not to a resume,
# which stops on it until /ucg-resolve closes it, since re-driving the story
# cannot record the evidence an operator owes.
HANDOFF_KINDS = frozenset({"story-decomposed", "defined-not-driven"})
# A legitimate sidecar is four short strings (drive_epic reads it the same way).
_SIDECAR_MAX_BYTES = 64 * 1024


def closed_ids(decisions_path: Path) -> set[str]:
    """Ids an operator closed. Unreadable or malformed suppresses nothing."""
    try:
        data = json.loads(decisions_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    if not isinstance(data, dict) or not isinstance(data.get("decisions"), list):
        return set()
    return {
        d["id"]
        for d in data["decisions"]
        if isinstance(d, dict) and d.get("action") == "close" and isinstance(d.get("id"), str)
    }


def sidecar_ids(data: dict, path: Path, project_root: Path) -> list[str]:
    """The ids a /ucg-resolve close of this sidecar may be recorded under.

    First the documented one, minted from the sidecar's own `source` field.
    Then the same kind and decision minted from the sidecar file's own path,
    project-root-relative and absolute, since real closes were keyed that way.
    The digest still binds the decision's wording, so none of these can close
    another decision. Raises UnicodeError when a field cannot be encoded.
    """
    for field in ("source", "kind", "decision_needed"):
        data[field].encode("utf-8")
    try:
        resolved = path.parent.resolve() / path.name
    except (OSError, RuntimeError):  # RuntimeError: a symlink loop
        resolved = path
    spellings = [str(path), path.as_posix(), str(resolved), resolved.as_posix()]
    for candidate in (path, resolved):
        try:
            relative = candidate.relative_to(project_root)
        except ValueError:
            continue
        spellings += [relative.as_posix(), str(relative)]
    minted = [ids.mint_id(data["kind"], data["source"], data["decision_needed"])]
    for spelling in spellings:
        of_the_path = ids.mint_id(data["kind"], spelling, data["decision_needed"])
        if of_the_path not in minted:
            minted.append(of_the_path)
    return minted


def escalation_of(impl_artifacts: Path, story: str, project_root: Path) -> dict | None:
    """The re-entry story's typed escalation sidecar, read as /ucg-resolve reads it.

    None when `escalation-<story>.json` is absent. Otherwise `state` is:
      - `open`: a decision nobody has closed. /ucg-resolve deletes the sidecar
        when it closes one and leaves it on disk on a `defer`, so presence is
        pending, unless the id /ucg-resolve keys the answer by (ids.mint_id's,
        from the sidecar's own kind, source and decision_needed, or the same
        minted from the sidecar's own path; see sidecar_ids) is closed in
        `.decisions.json`: /ucg-resolve never re-asks a closed id, so routing on
        that residue would stop the resume on a question no surface offers.
        A sidecar that cannot be read is `open` too (fail closed): something
        escalated, and nothing here can say it was answered. So is one whose
        fields no id can be minted from (a lone surrogate, which parses from a
        JSON `\\ud800` escape but encodes to no UTF-8).
      - `closed`: present, but one of its ids is closed in `.decisions.json`.
      - `handoff`: a `story-decomposed` or `defined-not-driven` sidecar, work
        handed to this invocation rather than a decision.
    An `open` sidecar also carries `blocker`, the one {source, decision_needed}
    pair a headless stop hands the adapter so its `reason` names the sidecar.
    """
    from lib import mem_common  # noqa: PLC0415  (loaded for this read alone)

    path = impl_artifacts / f"escalation-{story}.json"
    try:
        # A FIFO under the sidecar's name is never opened (that blocks with no
        # writer): read_regular_file returns None for anything but a file.
        raw = mem_common.read_regular_file(path, limit=_SIDECAR_MAX_BYTES + 1)
    except FileNotFoundError:
        if not path.is_symlink():
            return None
        raw = None  # a dangling link under the sidecar's name
    except OSError:
        raw = None
    out: dict = {"path": str(path), "state": "open", "readable": False, "kind": None}
    data = None
    if raw is not None and len(raw) <= _SIDECAR_MAX_BYTES:
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, RecursionError):  # RecursionError: nested too deep
            data = None
    fields = ("source", "kind", "decision_needed")
    minted: list[str] | None = None
    if isinstance(data, dict) and all(isinstance(data.get(f), str) for f in fields):
        try:
            minted = sidecar_ids(data, path, project_root)
        except UnicodeError:
            minted = None
    if minted is not None:
        out["readable"] = True
        out["kind"] = data["kind"]
        if data["kind"] in HANDOFF_KINDS:
            out["state"] = "handoff"
        else:
            out["id"] = minted[0]
            decisions = impl_artifacts / ".decisions.json"
            try:
                closed = closed_ids(decisions) if decisions.is_file() else set()
            except Exception:  # noqa: BLE001 - an unreadable record closes nothing
                closed = set()
            if any(rid in closed for rid in minted):
                out["state"] = "closed"
    if out["state"] == "open":
        what = (
            "still carries an open escalation (kind %s)" % out["kind"]
            if out["readable"]
            else "carries an escalation sidecar that cannot be read"
        )
        out["blocker"] = {
            "source": str(path),
            "decision_needed": "decision-pending: the re-entry story %s %s; "
            "answer it with /ucg-resolve, then resume" % (story, what),
        }
    return out
