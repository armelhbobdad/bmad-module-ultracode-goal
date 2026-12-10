---
created: "2026-11-30 23:46"
session: "cf5ae06c-4330-40ea-8729-a3dcdcfd4f51"
---

# Safeguards stopping em-dash proposer subagents in a Workflow

Workflow subagents asked to choose a comma, colon, parentheses or full stop for each em dash in batches of the skills' Markdown were stopped by safeguards at the proposer call with "Details: `[reasoning_extraction]`", 11 times across Opus 5.5 and Fable 5.2; rerunning on another model did not help. The reader and resolver calls of the same workflow were never stopped. What worked was the main session choosing the forms itself and using agents only as the two readers and the resolver.
