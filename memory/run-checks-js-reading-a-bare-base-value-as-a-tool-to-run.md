---
created: "2026-12-01 16:03"
session: "cf5ae06c-4330-40ea-8729-a3dcdcfd4f51"
---

# run-checks.js reading a bare --base value as a tool to run

`tools/run-checks.js` passes on only the arguments that start with `--` and runs every other argument as a tool script (`argv.filter((arg) => !arg.startsWith('--'))`). So `--base origin/next` handed through `npm run` to the em-dash and planning-id checks makes `origin/next` a tool to run, and the run crashes. On a branch that targets `next`, give the base as `EM_DASH_BASE=origin/next` in the environment instead: `tools/validate-no-em-dash.js` reads it when no `--base` is given.
