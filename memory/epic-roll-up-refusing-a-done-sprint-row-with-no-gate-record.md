---
created: "2026-11-27 18:20"
session: "5b07f74c-c6ab-4198-89e2-8c44ba4ea42d"
---

# Epic roll-up refusing a done sprint row with no gate record

`gate_eval.py --rollup` takes an Epic's stories from `sprint-status.yaml` and refuses any `done` row that has no gate record of its own in the trace folder: the verdict is `escalate` with `gate_status NOT_EVALUATED` and the reason `story 61-1-sample-story: gate_status NOT_EVALUATED - a done row with no resolvable gate artifact of its own`. So a row written `done` by hand, to make a run skip a story that was built outside it, ends that Epic's run in an escalation after its last story. Leave such a story out of the sprint rows: with the row absent the same roll-up gave `advance` (`roll-up over 1 stories: worst gate_status PASS`). Do not hand-write a gate file for it either, since the script's docstring names that case as what the refusal is for ("a `done` row nothing ever gated is exactly what this aggregate must surface, not paper over"). Tested on 2026-11-27 with the 8.1.1 script on invented keys: `gate_eval.py --rollup --epic-level --story 61 --sprint-status <file> --trace-output <dir> --profile light`. `--story` takes the bare Epic number: `epic-61` is refused with `no stories for epic epic-61 in sprint-status.yaml; roll-up refused`.
