---
created: "2026-11-21 13:46"
session: "6e4eb92c-2435-4068-9ebb-52eaa0e9057d"
---

# Remote branch delete push running the full pre-push quality run

`git push origin --delete <branch>` is a push, so it fires `.husky/pre-push`, which runs the private-token check and then `npm test` with no exception for a delete. Deleting a merged branch that way takes minutes and overran the 120 s Bash timeout. Run it in the background, or delete the ref with `gh api -X DELETE repos/<owner>/<repo>/git/refs/heads/<branch>`, which runs no hook.
