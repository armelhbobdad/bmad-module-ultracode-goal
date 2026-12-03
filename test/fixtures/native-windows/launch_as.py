#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""Start a Python script as if Python ran on the platform a test names.

Usage: launch_as.py <platform> <script> [argument ...]

Sets `sys.platform` to <platform> (`win32`, `cygwin`, `msys`, `linux`,
`darwin`), then runs <script> as `__main__` in this process, with
`sys.argv` set to the script and its arguments, as Python runs a script it
is given. A test starts this launcher as a process of its own, so the value
it seeds lives and dies with that process: nothing a script ships reads the
platform from a flag, an environment variable or a file.

Only the modules this file imports are loaded before the platform is set.
Standard library only, and no import of anything the module ships.
"""

import runpy
import sys


def main() -> None:
    if len(sys.argv) < 3:
        print("usage: launch_as.py <platform> <script> [argument ...]", file=sys.stderr)
        sys.exit(2)
    platform, script, *arguments = sys.argv[1:]
    sys.argv = [script, *arguments]
    sys.platform = platform
    runpy.run_path(script, run_name="__main__")


if __name__ == "__main__":
    main()
