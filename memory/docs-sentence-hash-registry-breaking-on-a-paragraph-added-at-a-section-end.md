---
created: "2026-11-27 17:00"
session: "6553e6c7-3456-45f2-9494-f83339a8a660"
---

# Docs sentence-hash registry breaking on a paragraph added at a section end

`test_gate_worktree_delta_prose.py::test_every_sentence_that_puts_a_gap_beside_a_route_is_one_reviewed_against_the_ruling` hashes every docs sentence that pairs a gap word with a route word and compares it with a registry of reviewed sentences. Its sentence splitter breaks only before a character of `[A-Z`*("-]`, so a section's last sentence runs on into the next `##`heading and is hashed together with what follows it. A paragraph inserted right after such a sentence (here after the Fail-closed section of`docs/gate-model.md`) changes a registered hash and fails the test, though no reviewed sentence changed. Place the new paragraph elsewhere (it passed at the end of "What the gate reads") rather than edit the registry.
