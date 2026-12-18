#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""The refusal on native Windows, where UCG 9.0.0 does not run yet.

A shared kernel module, not a command. Every top-level kernel script calls
``refuse(status)`` as the first thing it does: after its docstring, its
``from __future__`` line, ``import sys`` and the line that puts its own folder
on ``sys.path`` (from ``sys`` and ``__file__`` alone), and before any other
import or statement, so nothing is read or written first. ``status`` is the
script's lane: 1 for an authority script, 0 for a reporter. ``preflight_check.py``,
a launch's first kernel call, passes ``launch=True`` and adds the sentence for
a team whose repository holds UCG's folders.

- ``NATIVE_WINDOWS_PLATFORMS``: the values Python's ``sys.platform`` takes on
  native Windows, compared whole, by membership: a substring test such as
  ``"win" in sys.platform`` holds for ``darwin`` too, where UCG runs. WSL
  reads as ``linux`` and is not refused.
- ``REFUSAL``: what a script prints on stderr there, naming the ways out and
  the issue tracker ``package.json`` names under ``bugs``.
- ``LAUNCH_SENTENCE``: the sentence ``preflight_check.py`` adds.
- ``HOOK_WARNING``: what the guard says there, where the hooks let every tool
  call through. The hooks import nothing of UCG's, so each holds the block
  between the two fence lines below, line for line, and a parity test keeps
  the copies equal.

The platform is Python's own: no script, hook or test helper the module ships
reads it from a flag, an environment variable or a file. A test seeds it in a
process of its own, through a launcher that sets ``sys.platform`` before it
runs a script.

Imports only ``sys``, so it loads before anything a script imports, and
holds no annotation, so a Python below the range that cannot evaluate one
loads it too.
"""

import sys

# --- native_windows copy begin: hooks/guard_pretooluse.py and hooks/budget_stop.py hold this block line for line ---
# The values of sys.platform on native Windows, compared whole: a substring
# test would also match darwin, where UCG runs.
NATIVE_WINDOWS_PLATFORMS = frozenset({"win32", "cygwin", "msys"})
# What the guard says on native Windows, where the hooks let every call through.
HOOK_WARNING = (
    "UltraCode-Goal: UCG's guard is off on native Windows, where UCG 9.0.0 does not run yet, "
    "so this tool call goes ahead unchecked. Ways out: install the last 8.x release "
    "(`npx bmad-module-ultracode-goal@8 install`), remove UCG's hook entries from "
    "`.claude/settings.local.json`, or work in WSL."
)
# --- native_windows copy end ---

# Where to say that native Windows is needed: the issue tracker package.json names under bugs.
ISSUE_TRACKER = "https://github.com/armelhbobdad/bmad-module-ultracode-goal/issues"

REFUSAL = (
    "UltraCode-Goal: UCG 9.0.0 does not run on native Windows yet, because nobody could try it there. "
    "Ways out: stay on the last 8.x release, or install it with `npx bmad-module-ultracode-goal@8 install`, "
    "which on native Windows needs Git for Windows by Claude Code's documentation and was not tried there "
    "either; or work in WSL, where Claude Code runs its Linux build, not tried either. "
    f"To say that native Windows is needed, open an issue at {ISSUE_TRACKER}."
)

LAUNCH_SENTENCE = (
    "Where UCG's folders are committed in the repository, installing 8.x changes tracked files, so a team "
    "with a member on native Windows keeps 8.x in the repository, or that member works in WSL."
)


def refuse(status, *, launch=False):
    """On native Windows, print the refusal on stderr and exit with ``status``,
    the calling script's lane; ``launch`` adds the launch's sentence. Anywhere
    else, return and change nothing."""
    if sys.platform not in NATIVE_WINDOWS_PLATFORMS:
        return
    print(f"{REFUSAL} {LAUNCH_SENTENCE}" if launch else REFUSAL, file=sys.stderr)
    sys.exit(status)
