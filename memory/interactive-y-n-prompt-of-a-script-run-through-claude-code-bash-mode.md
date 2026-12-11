---
created: "2026-12-04 10:42"
session: "5b07f74c-c6ab-4198-89e2-8c44ba4ea42d"
---

# Interactive y/N prompt of a script run through Claude Code bash mode

A script the user runs with Claude Code's `!` prefix gets no typed input. The script that adds required checks to the `next` ruleset printed its diff, stopped at "PUT this to ruleset <id>? [y/N]" with nothing to read, and sent nothing. Giving the answer up front, `! echo y | bash <script>`, applied the change. So a confirming script handed to the user for `!` needs the answer piped in, or a flag that skips the question.
