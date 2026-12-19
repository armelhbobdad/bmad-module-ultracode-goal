---
created: "2026-12-19 23:12"
session: "5b07f74c-c6ab-4198-89e2-8c44ba4ea42d"
---

# Git making up a commit author from the machine's full name in tests

Six tests of `test_run_launch_submodule.py` failed on every Linux leg of #366 with "git commit -q -m Sample new files failed (128): Author identity unknown" and passed on the developer's machine, although the helper `ucg_git.py` already gives git no global and no system configuration. They commit in a submodule's checkout, which is a clone with no author of its own, and git then makes an author up from the account and the machine's full name: a machine whose `hostname -f` holds a dot has one to offer, a GitHub runner does not. Commit 3c25904 sets `user.useConfigOnly` to true in `ucg_git.NULL_SETTINGS`, so a missing author fails on every machine, and adds `ucg_git.set_author(repo)`, which a test calls on every repository it makes by a clone and not by `init`. Neither an empty HOME nor `GIT_CONFIG_GLOBAL=/dev/null` reproduces such a failure locally; `user.useConfigOnly` does.
