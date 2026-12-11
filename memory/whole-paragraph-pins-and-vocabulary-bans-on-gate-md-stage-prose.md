---
created: "2026-11-27 18:46"
session: "6553e6c7-3456-45f2-9494-f83339a8a660"
---

# Whole-paragraph pins and vocabulary bans on gate.md stage prose

Some paragraphs of `skills/ultracode-goal/references/gate.md` are pinned whole (`test_rule_holds_nothing_else` in `test_gate_own_context_prose.py`, `test_gate_nfr_inputs_prose.py` and `test_gate_test_review_inputs_prose.py`), so a sentence added to one fails until the test's sentence constants are extended. Other prose tests ban words outside their own paragraph: "fork" and "own context" elsewhere in `gate.md`, and the frozen `test_gate_ac_prescribed_downgrade_prose.py` bans `ac-amendment-needed` outside its paragraph. Still others count-pin a phrasing (a "surfac... into ... context" pattern on Execute step 3). So run the prose tests on each draft, and reword the new text ("once an AC amendment is closed") rather than edit a frozen test.
