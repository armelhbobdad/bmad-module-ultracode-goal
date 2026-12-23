#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""Two tables by release: when the source of each line of the boundary summary first ships, and how many gated stories
a segment is asked for.

A shared kernel module, not a command: scripts import it as
``from lib import metrics_sources``.

``FIRST_SHIPPED`` is plain data: each line of the summary
(``lib/segment_summary.py``), by its name, and the release whose scripts first
write the record that line is read from. A repository stays pinned to the
release its last launch ran from, whose scripts do not write what a later
release added: such a line reads ``n/a``. One whose source has shipped is read,
and reads ``unreadable`` where that source is missing or does not read, but for
the step log, which is absent until the first decision: the summary tells its
line from the records that would show it held an entry.

``shipped(line, version)`` tells the two apart for a pin of UCG ``version``. It
compares the three numbers of ``major.minor.patch`` and nothing after them, so
a pre-release or a build of a release ships what that release ships. Nothing
can be called later than a version that is no release (``release`` reads none),
so every line has shipped for it.

``MINIMUM_GATED_STORIES`` is the second table: a release, and how many gated
stories it asks of a segment pinned to it. A segment that ends with fewer is
marked ``short`` (``lib/boundary.py``). A release has a row where it changes the
number.
``minimum_gated_stories(version)`` is the one reader: the row of the latest
release not later than UCG ``version``, compared as above. A version earlier
than the first row, or one that is no release, takes the first row. The segment
launch records what it reads there, and holds no number of its own.

Stdlib only.
"""

from __future__ import annotations

import re

FIRST_SHIPPED = {
    "pin": "9.0.0",
    "segment": "9.0.0",
    "pin-history": "9.0.0",
    "step-log": "9.0.0",
    "breaks-and-re-arms": "9.0.0",
    "recorded-paths": "9.0.0",
    "remediation-commits": "9.0.0",
    "boundary-pass": "9.0.0",
}

MINIMUM_GATED_STORIES = {
    "9.0.0": 3,
}

_RELEASE = re.compile(r"(\d{1,9})\.(\d{1,9})\.(\d{1,9})(?:[-+][0-9A-Za-z.+-]+)?", re.ASCII)


def release(version: object) -> tuple[int, ...] | None:
    """The three numbers of the version `version`, a pre-release or build suffix left out; None where it is no text of
    that form."""
    match = _RELEASE.fullmatch(version) if isinstance(version, str) else None
    return tuple(int(number) for number in match.groups()) if match else None


def shipped(line: str, version: object) -> bool:
    """Whether the source of the summary's line `line` ships in UCG `version` or in an earlier release; true for a
    `version` that is no release."""
    pinned = release(version)
    return pinned is None or release(FIRST_SHIPPED[line]) <= pinned


def minimum_gated_stories(version: object) -> int:
    """How many gated stories UCG `version` asks of a segment pinned to it."""
    rows, pinned = sorted(MINIMUM_GATED_STORIES, key=release), release(version)
    reached = [row for row in rows if pinned is not None and release(row) <= pinned]
    return MINIMUM_GATED_STORIES[reached[-1] if reached else rows[0]]
