#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""Print the boundary summary of the repository the working folder lies in: what UCG's records hold of its current
segment, and the allow rules changed since its launch.

``lib/segment_summary.py`` computes it and says what each line means; `/ucg-status`
shows the same lines. Each one names the records, files or folders it was read
from, and none is taken from text a model wrote. All but one kind come from UCG's
records: the approvals saved since the launch are told against the local settings
files, which Claude Code writes. It writes nothing.

It exits 0, also where there is nothing to read or it cannot be told: a folder
in no git repository, a working folder that is gone, and a repository no segment
launch pinned, where the one line goes to stderr and nothing to stdout. It takes
no argument but ``--help``, and exits 2 on any other.

    <start path> -I -S -B <skill-root>/scripts/boundary_summary.py

Stdlib only.
"""

from __future__ import annotations

import sys

# On native Windows the script refuses before anything else runs. Its own
# folder goes first on sys.path, from __file__ alone (left where it is when it
# is first already), so that `lib` is the kernel's own package wherever the
# script is started or loaded from.
if sys.path[:1] != [__file__.rpartition("\\" if __file__.rfind("\\") > __file__.rfind("/") else "/")[0]]:
    sys.path.insert(0, __file__.rpartition("\\" if __file__.rfind("\\") > __file__.rfind("/") else "/")[0])
from lib import native_windows

native_windows.refuse(0)

# Then it refuses on a Python outside the tested range and, on a repository
# a launch pinned, any start but the kernel start form (lib/start_check.py).
from lib import start_check

start_check.version(0, __file__)
start_check.self_check(0, __file__)

import argparse

from lib import segment_summary


def main(argv: list[str] | None = None) -> int:
    argparse.ArgumentParser(
        prog="boundary_summary.py",
        description="Print what UCG's records hold of the current segment of the working folder's repository, and the allow rules "
        "changed since its launch. Reads only.",
    ).parse_args(argv)
    summary = segment_summary.of_folder()
    if summary["pinned"]:
        print("\n".join(segment_summary.rendered(summary)).rstrip())
    else:
        print("\n".join(segment_summary.rendered_lines(summary["lines"])), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
