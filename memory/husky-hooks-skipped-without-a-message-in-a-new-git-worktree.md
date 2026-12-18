---
created: "2026-12-18 14:28"
session: "5b07f74c-c6ab-4198-89e2-8c44ba4ea42d"
---

# Husky hooks skipped without a message in a new git worktree

`core.hooksPath` is `.husky/_`, a generated folder that git ignores, so a worktree made with `git worktree add` has no hooks until husky runs there. Git skips a missing hook in silence: on 2026-12-18 a push from a new worktree finished in under a minute with exit 0, and neither the private-token check nor `npm test` had run. A symlinked `node_modules` does not help, because only the `prepare` step of `npm install` writes the folder. After `git worktree add`, run `node_modules/.bin/husky` in the worktree and check that `.husky/_/pre-push` exists. A push that takes seconds, with no test output, is the sign that no hook ran.
