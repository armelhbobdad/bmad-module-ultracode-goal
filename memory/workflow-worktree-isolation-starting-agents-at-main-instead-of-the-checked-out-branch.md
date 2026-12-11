---
created: "2026-11-02 19:41"
session: "3db662c1-d326-4c49-93fb-f5b18179d765"
---

# Workflow worktree isolation starting agents at main instead of the checked-out branch

Workflow agents run with worktree isolation get a `.claude/worktrees/wf_*` worktree on a `worktree-wf_*` branch created at `main`, not at the branch the main checkout has checked out. On 2026-11-02 the main checkout was on `fix/v410-open-issues` (24f9340), yet the guard-budget fixer's worktree (`worktree-wf_2684b4cf-e04-1`) started at main and the agent had to move it to 24f9340. On 2026-12-01 it recurred in a checkout with no local `main` branch: every `agent()` call with `isolation: 'worktree'` came up at 67775c6, the head of `origin/main` (`remotes/origin/HEAD -> origin/main`), while the checkout was on a feature branch at 6b1ae84, so the files under test did not exist there; the read-only mutant verifiers then ran on a `git archive` export of 6b1ae84 in a fresh scratchpad folder and changed nothing in the repository. A workflow prompt that builds on or measures an integration branch must name the exact commit: an editing agent resets onto it and verifies it before editing (as the v3.3.0 rounds did with d5a1e56), and a read-only agent exports that commit with `git archive <sha>` or skips isolation and works on scratch copies.
