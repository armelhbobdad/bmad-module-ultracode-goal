---
created: "2026-12-07 21:47"
session: "5b07f74c-c6ab-4198-89e2-8c44ba4ea42d"
---

# Build runs started and attended by the assistant, not handed to the user

Starting a UCG build run of this module's own Epics, attending its first session and driving the remaining stories are the assistant's job, done from tty7 panes the assistant opens itself. When the assistant handed the user the `cd`, `claude` and `/ultracode-goal` lines to start a run's first session, the user corrected it: "You are supposed to work autonomously. Do you need me for such actions?" The user had already asked for the work to resume autonomously and to be called only for critical paths. So never hand the user the commands that start or drive a run: start and attend it yourself, and call the user only for a critical path.
