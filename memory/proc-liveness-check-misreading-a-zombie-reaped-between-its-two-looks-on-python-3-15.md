---
created: "2026-12-04 17:42"
session: "5b07f74c-c6ab-4198-89e2-8c44ba4ea42d"
---

# /proc liveness check misreading a zombie reaped between its two looks on Python 3.15

`test_health_check_fp.py::test_a_hanging_gh_is_stopped_with_everything_it_started` failed once on the `python 3.15 (ubuntu-latest)` leg (Python 3.15.2, push run 47305694106 on 3295d19) with "AssertionError: the process gh started outlived the time limit", `where False = _gone(15190)`, although the `sleep` the fake gh started had ended. Its helper `_gone(pid)` called `os.kill(pid, 0)` and then read `/proc/<pid>/stat` for state `Z`, answering "running" when that read failed, so a zombie that its new parent (init or a subreaper) reaped between the two looks read as alive; the case also called `_gone` again in its assert after the wait loop had already seen the end. CPython 3.15's `Popen.wait(timeout)` waits through `pidfd_open` and `poll` and returns microseconds after the child ends, where 3.14 polls with a 1 to 50 ms backoff, so the check now runs while the orphan's zombie waits to be reaped: 2 failures in 640 local runs on 3.15.0rc2, none on 3.14.7. Merge 4a28a4e (#341) makes `_gone` read `/proc` first (`Z` or `X` count as ended) and signal only when the entry is missing, and the case asserts the loop's last answer; `test_probe_servers.py`'s own `_gone` already read a missing entry and `X` as ended. The kernel's `_stop` in `health_check_fp.py` was not at fault: a liveness check that looks twice must read a vanished process as ended, never as running.
