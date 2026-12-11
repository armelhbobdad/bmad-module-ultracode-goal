---
created: "2026-11-27 01:58"
session: "8f69ff28-2a93-466b-89f9-eaad7d976c20"
---

# Wall-clock bounds in the Python tests failing under machine load

`test_formalize_check.py::test_timing_block_present_all_verdicts` (a bound under 50 ms) failed in a full `-n auto` run at a load average of 15 to 28, yet passed alone; the long-name defect-key test did the same before it moved to CPU seconds. So re-run a timing test that fails alone before treating it as a regression, and time a new bound in CPU seconds rather than wall-clock time.
