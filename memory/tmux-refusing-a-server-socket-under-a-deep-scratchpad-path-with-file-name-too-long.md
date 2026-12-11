---
created: "2026-11-28 18:12"
session: "5b07f74c-c6ab-4198-89e2-8c44ba4ea42d"
---

# tmux refusing a server socket under a deep scratchpad path with File name too long

With `TMUX_TMPDIR` pointed at a Claude Code session scratchpad, `tmux -L NAME new-session -d` fails with `error connecting to <scratchpad>/tmux-<uid>/NAME (File name too long)`, exit 1, and every later command on that server fails the same way. The socket path was 145 characters, and a Unix socket path on Linux holds at most 107 (`sun_path` is 108 bytes), so the limit comes from the socket interface, not from tmux. What works: `cd` into the scratch folder, unset `TMUX` and `TMUX_TMPDIR`, and name the socket by a relative path: `tmux -S ./s -f /dev/null new-session -d -s p 'sh'`, then `tmux -S ./s kill-server` and remove `./s`. That gives a private throwaway server which never touches the user's own tmux sessions. Seen on 2026-11-28 with tmux 3.5a while trying short command forms (`tmux send`, `tmux neww`) on a test server.
