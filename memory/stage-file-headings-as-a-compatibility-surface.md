---
created: "2026-12-01 00:50"
session: "cf5ae06c-4330-40ea-8729-a3dcdcfd4f51"
---

# Stage-file headings as a compatibility surface

Changing a heading in a stage file under `skills/ultracode-goal/references/`, even only its punctuation, changes what a run writes and breaks older entries. `SKILL.md` tells a run to quote the section heading exactly as the file writes it in a friction decision-log entry, `health_check_fp.py` refuses a `section_heading` that is not a heading line of the installed file, and the health check drops a logged entry whose heading the file no longer carries. Fixture-copy tests also pin some headings. So treat a heading edit in a stage file as a change users can notice, not as a wording fix.
