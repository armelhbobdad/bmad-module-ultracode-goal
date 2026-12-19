---
created: "2026-12-19 22:37"
session: "5b07f74c-c6ab-4198-89e2-8c44ba4ea42d"
---

# SIGTERM blocked in the shells of a Claude Code session

In one long Claude Code session (2.1.353, Linux, inside a tty7 pane) every shell of the Bash tool, foreground and background, had SIGTERM blocked: `grep SigBlk /proc/self/status` read `0000000000004000`, while the `claude` process itself had no signal blocked. A child inherits the mask through `systemd-run --user --scope`, `uv run` and pytest, so six tests that send a real SIGTERM failed there on Python 3.11 and 3.15 alike: `test_drive_epic.py::test_a_real_signal_sets_the_flag_and_kills_the_session` ("_forward must record the signal"), `test_mutate_check.py::test_sigterm_mid_command_still_restores` (TimeoutExpired) and four of `test_probe_servers.py` about a server stopped only in part. With the mask cleared first, `python3 -c 'import os, signal, sys; signal.pthread_sigmask(signal.SIG_SETMASK, []); os.execvp(sys.argv[1], sys.argv[1:])' <command>`, the same three files pass. So read the mask before taking a signal test's failure in a session's shell for a fault of the code, and start a whole-suite run or a `git push`, whose hook runs the suite, through that line.
