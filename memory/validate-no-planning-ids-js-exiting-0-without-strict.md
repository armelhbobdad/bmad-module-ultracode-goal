---
created: "2026-11-30 20:18"
session: "3815a77e-97ee-46f4-9e74-66d91ed6fd02"
---

# validate-no-planning-ids.js exiting 0 without --strict

`node tools/validate-no-planning-ids.js --message-file <file>` reports a planning id but still exits 0 unless `--strict` is passed. On a test message holding an Epic number and a requirement id, it printed the line it refused and `The commit message carries a planning id: reword it and commit again`, and exited 0; the same call with `--strict` exited 1. `.husky/commit-msg` runs it as `node tools/validate-no-planning-ids.js --strict --message-file "$1"`, so commits are guarded, but a hand check of a pull request title and body (written to a file before `gh pr create`, since the first text of a pull request is final) must pass `--strict` and read the exit code, or an id slips through on a green exit. It is the same kind of silent pass as `node tools/check-private-tokens.js --text` given a file name instead of standard input. The tool arrived with PR #307 (merge 0a88949), so a checkout older than that lacks it: run it from a worktree on `origin/main` or `origin/next`. Seen on 2026-11-30 while checking the bodies of pull requests into `next`.
