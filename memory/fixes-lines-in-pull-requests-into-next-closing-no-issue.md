---
created: "2026-11-30 20:09"
session: "3815a77e-97ee-46f4-9e74-66d91ed6fd02"
---

# Fixes lines in pull requests into next closing no issue

A "Fixes #n" line in the body of a pull request into `next` closes nothing: GitHub acts on it only for a pull request into the default branch, `main`. The line does not reach `main` later either, because this repository's merge commits carry only the pull request's title (`merge_commit_message` is `PR_TITLE`), so no commit holds it when `next` merges into `main`. So pull requests and fix commits into `next` say "Refs #n", and the release pull request from `next` into `main` lists every "Fixes #n" of the work it carries, or those issues are closed by hand.
