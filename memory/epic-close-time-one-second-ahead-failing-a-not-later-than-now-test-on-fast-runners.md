---
created: "2026-12-19 23:12"
session: "5b07f74c-c6ab-4198-89e2-8c44ba4ea42d"
---

# Epic-close time one second ahead failing a not-later-than-now test on fast runners

`test_epic_close.py::test_epic_close_record_on_pass` failed on four of the five Linux legs of #366, each time for other cases, with a bare AssertionError from `_time_in`, the helper that wants a record's `written_at` between the start of the call and now. Records carry whole seconds, and an Epic-close record counts only when it is later than the run's launch, so `_append_close` in `run_launch.py` stamps it with the launch's second plus one where both fall in the same second: on a machine fast enough to launch and close within a second, that time lies ahead of the clock. The kernel is right and the test was too strict; commit 3c25904 gives `_time_in` a `latest` argument for that step. Repeating the test 48 times on a slower machine never showed it, while moving the launch's recorded time two seconds ahead before the close fails all four cases that close the Epic.
