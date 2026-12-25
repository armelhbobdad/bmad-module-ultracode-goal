#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""The formats of the ids UCG mints: the one place each is written down.

A shared kernel module, not a command: scripts import it as
``from lib import ids``. Only a script mints an id, and no code but this module
builds a run or a segment id string; a pattern that only checks an id may stand
elsewhere.

- A run id is ``epic-<Epic id>-<UTC>``: one run of one Epic, named by the
  Epic's id and the time the run started. The Epic id is letters, digits, dots,
  underscores and hyphens, with no two dots in a row, so the id names a file.
- ``epic_id_of`` reads the id of its Epic from a story's key.
- A segment id is ``seg-<UTC>``: one segment of a run, named by the time it
  started.
- ``<UTC>`` is ISO 8601's basic form in UTC to the second,
  ``YYYYMMDDTHHMMSSZ``: no colon, since the ids name folders and files.
- A RED id is ``<kind>:<bare artifact path>:<digest>``, the digest being the
  first 12 hex of the sha256 of the decision the RED asks for. ``red_ids.py``
  mints each through ``red_id``, its digest as long as ``RED_DIGEST_LENGTH``.
  ``RED_ID`` is the pattern of one a close can name: its kind is lowercase words
  joined by hyphens, as preflight's scan gives one. ``red_ids.py`` mints an id
  for a kind of another form too, and no close drops that RED.
- A judgment candidate's id has the same form, its kind one ``formalize_check.py``
  gives (words joined by underscores), its digest that of the flagged line and of
  the reason. ``formalize_check.py`` mints each through ``red_id`` too.

Stdlib only.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from datetime import datetime, timezone

RUN_PREFIX = "epic-"
SEGMENT_PREFIX = "seg-"
STAMP_FORMAT = "%Y%m%dT%H%M%SZ"
RED_DIGEST_LENGTH = 12

_STAMP = r"\d{8}T\d{6}Z"

# Each format, as a pattern a whole id matches.
RUN_ID = re.compile(r"epic-(?!.*\.\.)[A-Za-z0-9._-]+-" + _STAMP, re.ASCII)
SEGMENT_ID = re.compile(r"seg-" + _STAMP, re.ASCII)
RED_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*:.+:[0-9a-f]{%d}" % RED_DIGEST_LENGTH, re.ASCII)


def utc_stamp(moment: datetime | None = None) -> str:
    """`moment` as an id carries it, UTC in the basic form; now when `moment` is None."""
    if moment is None:
        moment = datetime.now(timezone.utc)
    elif moment.utcoffset() is None:
        raise ValueError("a time with no zone cannot be read as UTC")
    return moment.astimezone(timezone.utc).strftime(STAMP_FORMAT)


def run_id(epic: str, moment: datetime | None = None) -> str:
    """The id of a run of the Epic `epic` that starts at `moment` (now when None)."""
    minted = f"{RUN_PREFIX}{epic}-{utc_stamp(moment)}"
    if not RUN_ID.fullmatch(minted):
        raise ValueError(f"{epic!r} is not an Epic id a run id takes")
    return minted


def epic_id_of(story_key: str) -> str | None:
    """Epic id = the number prefix before the first separator (`-` or `.`).

    `1-1-user-authentication` -> "1", `2.3` -> "2". Non-story rows that carry no
    leading number (none in practice) map to None and are skipped by the caller.
    """
    match = re.match(r"^(\d+)", story_key)
    return match.group(1) if match else None


def segment_id(moment: datetime | None = None) -> str:
    """The id of a segment that starts at `moment` (now when None)."""
    return SEGMENT_PREFIX + utc_stamp(moment)


def normalize(text: str) -> str:
    """Collapse a decision statement to its comparable form.

    NFC so visually identical text digests identically, and whitespace collapsed
    so a re-wrap of the same sentence is the same sentence.
    """
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text or "")).strip()


def digest_of(decision_needed: str) -> str:
    """The digest of a RED id, of the decision the RED asks for in its comparable form (normalize)."""
    return hashlib.sha256(normalize(decision_needed).encode("utf-8")).hexdigest()[:RED_DIGEST_LENGTH]


def bare_path(source: str) -> str:
    """`<path>:<line>` -> `<path>`.

    Only a trailing all-digit segment is stripped: a path may legitimately contain
    a colon, and a line number is the only suffix the scan contract appends.
    """
    return re.sub(r":\d+$", "", (source or "").strip())


def mint_id(kind: str, source: str, decision_needed: str) -> str:
    """The RED id of a decision, from the three fields of the RED, or of the escalation sidecar, that asks for it."""
    return red_id((kind or "").strip(), bare_path(source), digest_of(decision_needed))


def red_id(kind: str, bare_path: str, digest: str) -> str:
    """The id of a RED, or of a judgment candidate, of `kind` on the artifact at `bare_path`, what it asks digested to
    `digest`."""
    return f"{kind}:{bare_path}:{digest}"
