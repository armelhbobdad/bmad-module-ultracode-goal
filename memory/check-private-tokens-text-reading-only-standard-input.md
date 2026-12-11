---
created: "2026-11-23 11:55"
session: "11a52f34-6d6f-452e-bda5-389ef98eb736"
---

# check-private-tokens.js --text reading only standard input

`node tools/check-private-tokens.js --text` checks only the text on standard input; a file path given as an argument is not read. Run as `node tools/check-private-tokens.js --text <file>` from the Bash tool, whose standard input is empty, it printed `Private token check: no token from .private-tokens in 0 line(s) of standard input.` and exited 0, so the check passed without reading the file. The count of lines is the tell: a real check names the file's line count. Redirect the file instead, `node tools/check-private-tokens.js --text < <file>`, as the script's own usage line shows (`--text < body.md`). Seen on 2026-11-23 while checking gitignored planning files before reporting them clean.
