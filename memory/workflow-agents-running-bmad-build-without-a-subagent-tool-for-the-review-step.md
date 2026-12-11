---
created: "2026-11-21 14:21"
session: "6e4eb92c-2435-4068-9ebb-52eaa0e9057d"
---

# Workflow agents running bmad-build without a subagent tool for the review step

A Workflow agent told to run `/bmad-build` had no Agent or Task tool ("This session has no subagent tool: ToolSearch for Agent/Task finds nothing"), so step 4's three context-free review layers (blind-hunter, edge-case-hunter, verification-gap) either halted the build or were run as read-only headless `claude -p` sessions. So when a workflow builds with `bmad-build`, plan the review layers as separate agents the parent session launches.
