---
created: "2026-11-23 16:09"
session: "1aa926a3-5a4e-490f-b4fa-c1cf66f317c0"
---

# ugrep behind grep refusing -o patterns with .{0,N} context

In Claude Code's Bash tool, `grep` is a shell function from the session's shell snapshot that runs the ugrep bundled in the Claude Code binary (`ARGV0=ugrep ... -G --encoding=UTF-8`, ugrep 7.8.4 under 2.1.330), not GNU grep. A context pattern such as `grep -n -o '.\{0,120\}\(a\|b\|c\).\{0,120\}' FILE` fails with `ugrep: error: error at position 194` and `exceeds complexity limits`, exit 2, because the UTF-8 mode expands each `.` to `(?:[^\n\x80-\xbf][\x80-\xbf]*)`; even `-E '.{0,40}rearm.{0,40}'` fails the same way. `command grep` bypasses the function and runs GNU grep, which takes the same pattern; a short `python3` script with `re.finditer` that slices the line around each match also works. Seen on 2026-11-23 while sweeping a planning document for wording.
