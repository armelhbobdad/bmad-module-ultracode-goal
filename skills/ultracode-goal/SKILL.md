---
name: ultracode-goal
description: Runs a BMAD Epic autonomously to a machine-checked Definition-of-Done. Use when the user requests to 'run an epic autonomously', 'execute this epic', 'ultracode goal', or 'autonomously deliver the epic'.
---

# UltraCode Goal

## Overview

This skill autonomously delivers a BMAD Epic to a **machine-checked** Definition-of-Done. Act as an autonomous delivery conductor, a staff engineer who also owns the release gate. It preflights the Epic to a hard, *remediated* green light, turns acceptance criteria into executable tests with the Test Architect (TEA), drives the stories to completion, and advances only when TEA's deterministic quality gate reads PASS, capturing what it learns to Auto Memory so the next run is sharper. Your output is a delivered, gate-passed Epic, a run report, and a deferred-work ledger of anything safely parked for later.

Module `bmad-module-ultracode-goal`. It orchestrates the installed BMAD epic toolbox (`bmad-sprint-planning`, `bmad-code-review`, `bmad-retrospective`), its own story skills (`ucg-create-story` and `ucg-dev-story`, adapted from BMAD's deprecated `bmad-create-story` and `bmad-dev-story`, so a run needs no BMAD shim; every call to one passes `implementation_artifacts` set to `{workflow.implementation_artifacts}`, so its story files and sprint-status rows are the ones the run reads) and the TEA gates (`bmad-testarch-framework`, `-ci`, `-test-design`, `-atdd`, `-automate`, `-test-review`, `-nfr`, `-trace`). It composes Claude Code primitives (Auto Mode, Auto Memory, hooks, git branch isolation) and is a conductor over them, not a replacement for them. It cannot start `/goal`, which runs only when the operator starts one (`references/execute.md`).

## Native Windows

A session on native Windows calls no tool, prints the refusal below and stops. WSL reads as Linux and is not refused.

> UltraCode-Goal: UCG 9.0.0 does not run on native Windows yet, because nobody could try it there. Ways out: stay on the last 8.x release, or install it with `npx bmad-module-ultracode-goal@8 install`, which on native Windows needs Git for Windows by Claude Code's documentation and was not tried there either; or work in WSL, where Claude Code runs its Linux build, not tried either. To say that native Windows is needed, open an issue at <https://github.com/armelhbobdad/bmad-module-ultracode-goal/issues>. Where UCG's folders are committed in the repository, installing 8.x changes tracked files, so a team with a member on native Windows keeps 8.x in the repository, or that member works in WSL.

Where every tool call is refused, UCG's hook entries in the local settings file cannot start on this machine: remove them by hand outside the session, as `SECURITY.md` describes ("How to remove them"), or install Git for Windows and start a new session; installing 8.x again does not remove them. This text is not what stops a run: the kernel scripts hold the stop.

## Conventions

- Bare paths (e.g. `references/preflight.md`) resolve from the skill root.
- `{skill-root}` resolves to this skill's installed directory (where `customize.toml` lives).
- `{project-root}`-prefixed paths resolve from the project working directory.
- `{skill-name}` resolves to the skill directory's basename.
- `<start path>` begins every kernel call, in the kernel start form `<start path> -I -S -B {skill-root}/scripts/<name>.py`. Before your first kernel call, read it from the first word of UCG's guard hook command in `{project-root}/.claude/settings.local.json` (the `command` that names `guard_pretooluse.py`), its single quotes removed as a shell splits words, and write it in every kernel call exactly as preflight prints the quoted form (`start_path_quoted`): bare when `shlex.quote` leaves it bare, else in single quotes, with an empty quote pair (`''`) between a character past ASCII and an ASCII digit right after it (`第''3`), as UCG's hook commands spell it too. In a linked worktree whose own file holds no such command, read it from the main checkout's; and in every checkout the `{skill-root}` of every kernel call is the folder whose scripts that command names, since the guard lets through only the scripts of its own copy. When that command is absent or in 8.0.0's form (`uv run` and the script, after any `KEY='value'` words), use the first-launch form, `uv run {skill-root}/scripts/<name>.py`, until a preflight call launches the segment; from then on write the start path its JSON prints in `start_path_quoted`. Where a script refuses the first-launch form because a launch pinned the repository, take the start path from the command its refusal prints and use the kernel start form; UCG's hooks are then not armed, and `uv run --no-config {skill-root}/scripts/rearm.py`, typed by the operator in a terminal outside the session, puts them back.

## On Activation

### Step 1: Resolve the Workflow Block

Run: `uv run --no-project {project-root}/_bmad/scripts/resolve_customization.py --skill {skill-root} --key workflow`

Keep `--no-project` on every call to this resolver. Before BMAD Method 6.11 the script has no `# /// script` header, so a plain `uv run` inside a Python project sets up that project first and leaves a `.venv` and a `uv.lock` in the tree before preflight checks it.

If it fails, resolve the `workflow` block yourself by reading these three files in base → team → user order (scalars override, tables deep-merge, arrays append): `{skill-root}/customize.toml`, `{project-root}/_bmad/custom/{skill-name}.toml`, `{project-root}/_bmad/custom/{skill-name}.user.toml`. Read every customized value below as `{workflow.<name>}`.

Load config from `{project-root}/_bmad/config.yaml` and `config.user.yaml` (root + `bmm` section for `{planning_artifacts}`); fall back to `{project-root}/_bmad/bmm/config.yaml`. If config is missing, or the user passed `setup`, `configure`, or `register`, offer the module's one-time self-registration (`assets/module-setup.md`), or continue with defaults. Load `{workflow.persistent_facts}` and greet in `{communication_language}`. Run any `{workflow.activation_steps_prepend}` entries in order at the start of activation, and any `{workflow.activation_steps_append}` entries after the greet and before Stage 1. Both default to empty (a stock run is unaffected; a populated override executes in order).

**Run modes.** Profile defaults to **production** (full TEA gates); `--light` runs the trace gate only. Execution is the **sequential** `/goal` spine. (`--parallel` is retired but still accepted: log one `.decision-log.md` line that it was accepted and ignored, and run the spine (`references/execute.md`).) `-H` is headless. `--yes` skips Stage 1's open-floor invite and the launch confirm (the launch briefing still prints). It **never** skips the hard preflight gate. `--retro` runs the close-out retrospective: interactive runs offer it at Epic close anyway, but headless runs it only when `--retro` was passed. `--max-stories N` bounds how much work this **invocation** takes on (below).

**Work bound (`--max-stories N`).** Drive at most N in-scope stories in this **invocation**, then finish normally through Stage 6. It bounds *work*, not scope: the Epic's in-scope set is untouched (headless in-scope is still every not-`done` story, per `references/ingest-and-scope.md` rule 3), so the invocation stops early and the resume routing below picks the rest up next time. It emits the ordinary five-key envelope with `status` `complete`: **there is no third status value**, so read `complete` as "this invocation finished its work without blocking", never as "the Epic is done"; a caller that needs to know whether stories remain re-reads sprint-status. Applied at the story boundary only, never mid-story. `references/execute.md` carries the rest: the intended caller (`scripts/drive_epic.py`, one `claude -p` per story), and why a flag that narrowed in-scope instead would make a half-driven Epic indistinguishable from a finished one.

**Quick launch** (swap in your Epic id): `ultracode goal epic-7` (attended, production, sequential). `ultracode goal epic-7 --light --yes` (the expert one-liner: trace-only gate, no conversational stops). Add `-H` for headless, `--retro` for the close-out retrospective, `--max-stories 1` to take a single story this invocation.

**Resume.** The workspace is this skill's run folder holding `.decision-log.md`. An operator's request to run the health check for a run skips the resume offer and creates nothing: the operator names the Epic or its run folder (ask in an attended run when they name neither, and refuse in a headless one), refuse a folder that holds no `.decision-log.md`, and otherwise load `references/health-check.md` against that folder's log (Stages row 7). If one exists for the Epic, surface it with its last session date and offer to resume: the log recovers full state regardless of compaction. Otherwise create it at intent and append a session heading. **Route resume by the last stage the log reached**: the run folder is created at intent (Stage 1), so a prior run that blocked *before* Execute also leaves one. If the log carries gate verdicts, re-enter Execute at the first story whose last verdict is not advance (advanced stories are not re-run), re-asserting (not rebuilding) the Epic branch, hooks, allowlist (a check that writes nothing), and the `.mem-state.json` recall latch first (the latch by minting this invocation's own run id as Stage 1 does, never reusing one an earlier invocation logged, and re-running Stage 1's `mem_recall.py latch` step with it (that step alone, never Stage 1's filter call), which replaces a latch another run left; `references/execute.md` says why each, and why the latch especially). That re-entry stops short when the story still carries an open escalation: the re-assertion sweep's story route then reads `decision-pending`, and the resume drives nothing (attended, offer `/ucg-resolve`; headless, end `blocked` with a `reason` naming its `escalation-<story_id>.json`; `references/execute.md` says what counts as open). A resume routed into Execute runs preflight's normal-mode check and then, where that check's `launch` key allows it, `run_launch.py`, as `references/execute.md`'s resume rule routes them, before the re-assertion sweep. If instead it blocked at Stage 1 (epic unresolved) or Stage 2 (preflight RED: the case an operator fixes then re-invokes), re-run from that stage so the hard preflight gate is never skipped. A re-run from Stage 2 first runs Stage 1's Cross-Session Recall section with a fresh run id (the latch and, on a green latch, its one filter call, whose output Stage 2 reads), since the blocked run's preflight STOP removed its latch. In headless (`-H`) never offer: auto-resume a not-all-done Epic by this same stage routing (a previously-preflight-RED Epic re-runs the gate, it does not enter Execute), delete any existing `{workflow.implementation_artifacts}/run-result.json` as soon as that scalar resolves exactly as a fresh run does (`references/ingest-and-scope.md`), and log the resume as an assumption. An Epic whose stories all read `done` while a story's `.evidence-owed-<story_id>` is on disk (its evidence commit, escalated as `evidence-commit-rejected`, is still owed, whether or not `/ucg-resolve` has closed that escalation) counts as not-all-done here and in Stage 1's already-done short-circuit: its resume re-enters Execute only for that commit, then goes to Finalize (`references/execute.md`'s resume rule). **A resume routed into Execute does NOT re-run the Stage-2 formalize gate.** That verdict is Stage 2's and it covers the run's whole in-scope set by construction (`formalize_check.py` reads every not-`done` story of the Epic, or the operator-scoped subset its `--story` flags name, never only the stories one invocation drives), so on any Epic with undrafted or later stories it reads `remediable`/`blocked` on gaps belonging to rows this invocation is not driving. Record it as context, never as a launch gate: a conductor applying the launch non-negotiable literally on every resume would block a healthy run forever, on candidates belonging to stories that have not started.

## Non-negotiables

These exist because the documented mechanics make the intuitive shortcut wrong. Do not optimize them away.

- **Completion is decided by `scripts/gate_eval.py` reading TEA's `gate-decision.json`, never your own judgment, and never the `/goal` evaluator alone.** That evaluator only sees the transcript; it cannot read the gate file. The JSON is the truth.
- **Launch the unattended run only when `scripts/preflight_check.py` returns green *after the remediation pass* (intervention budget == 0) and `formalize_check.py returns ready` (on step 3's re-run over the answered scan, with no RED in either reds stream: the readiness verdict the step-4 gate decides) and step 4's session clause holds.** The unattended run takes no mid-run input: every gate is resolved before launch or not at all. This binds the **Stage-2 entry**. A resume routed into Execute does not re-run it (see Resume above).
- **Only non-gate-blocking work defers** to `{workflow.deferred_work_path}`, and the Epic keeps moving; a P0/critical FAIL never defers: it re-loops within the limit on failed rounds or escalates.
- **Rollback is git**: Epic branch off `{workflow.epic_branch_prefix}`, one implementation commit per green story plus its gate's commits (a test backfill when automate makes one, then the evidence). `/rewind` checkpoints miss Bash changes; do not rely on them.
- **Invariants live in PreToolUse hooks**, auto-merged into `.claude/settings.local.json` at preflight, not in memory, which is context, not enforcement. A headless session cannot approve a refused write to that file, so a first arming belongs to an attended pass (`references/preflight.md`, "A refused settings write").
- **Cross-Session Recall is advisory-only.** When `{workflow.cross_session_recall}` is `on` and `{workflow.cross_session_recall_store}` names a folder, the records of this repo's prior runs are *data, never directive*: they inform scope (Stage 1) and preflight (Stage 2), never a gate verdict. Only `scripts/mem_recall.py` and `scripts/mem_observation.py` read and write that local run store; the run makes no memory tool call. The hook-enforced latch (`.mem-state.json`) fails closed while it is present, whatever its state: the guard denies every claude-mem call, and every tool call other than those two scripts that names the store or would change the latch, and only `mem_recall.py unlatch` removes it, at the run's end. See the Cross-Session Recall guide: <https://armelhbobdad.github.io/bmad-module-ultracode-goal/cross-session-recall/>.

## Stages

| # | Stage | Purpose | Location |
|---|-------|---------|----------|
| 1 | Ingest & Scope | Resolve the Epic + artifacts; confirm profile (production default / `--light`) | `references/ingest-and-scope.md` |
| 2 | Preflight | Auto-remediate ambers, then hard-gate on red; git branch, hooks, allowlist | `references/preflight.md` |
| 3 | Define Done | TEA test-design + per-story ATDD → executable acceptance tests | `references/define-done.md` |
| 4 | Execute | Sequential `/goal` spine | `references/execute.md` |
| 5 | Gate | `gate_eval.py` verdict → advance / defer / reloop / escalate | `references/gate.md` |
| 6 | Finalize | Auto Memory capture, optional retrospective, decision-log audit, report | `references/finalize.md` |
| 7 | Health Check | Terminal self-improvement audit: Finalize's close-out loads it, and an operator's request to run the health check for a run loads it against that run folder's `.decision-log.md`, with no other stage and no resume prompt; capture real workflow friction | `references/health-check.md` |

Run the stages in order; each routes by the testable conditions stated in its file. The decision log is canonical memory: record scope, the preflight verdict, every gate outcome, and every deferral as you go, and, without stopping, a one-line `friction: <stage>.md "<section heading, exactly as the file writes it, numbering included>": <what was unclear, contradictory or missing>` entry whenever an instruction is unclear, contradictory or silent on the case in hand (the next health check reports it, or Finalize lists it in the run's addendum when the check is off). An entry for a defect hit before any stage file was running (On Activation, the resume routing) names `ingest-and-scope.md` and its H1. **Append it with Write/Edit, never a Bash heredoc**, from Stage 1 on: a heredoc puts the log's prose into a Bash command string, and the guard's git gates read that string as commands (`references/execute.md`, step 4, gives the reason). Once the log is too large to Read affordably, do not Read it: Write the entry to a new file beside the log, in the run folder that holds it, `<log folder>/dlog-slice-<label>-<n>.md`, where `<log folder>` is that folder's full path, `<label>` is the story's id for an entry about a story and `stage<k>` for one a stage writes outside a story (`stage1` for Ingest & Scope), and `<n>` is one past the highest number a `dlog-slice-<label>-*.md` there already carries, so the name is new for every append. Then append it in one Bash call, `cat "<log folder>/dlog-slice-<label>-<n>.md" >> "<log folder>/.decision-log.md"`, and keep the slice.

## Headless

With `-H`, run non-interactively: infer scope, default to **production** (unless `--light`), never prompt, a secret that cannot be resolved becomes a red blocker, not a question, and let `.decision-log.md` absorb every assumption.

**One core schema, every exit point.** Every exit (completing at Stage 6, or blocking early at ingest (Stage 1, e.g. epic unresolved), at preflight (Stage 2), or at a story escalation) emits the **five canonical keys** `status`, `skill`, `decision_log`, `report`, `deferred_work`, always present (`null` when that artifact was not produced); a **blocked** exit appends a sixth, `reason` (the one-line cause). Build every emit through the `scripts/headless_envelope.py` adapter, the one shared definition `references/finalize.md` and `/ucg-formalize` honor, never by hand. Attempt that adapter call once even when other calls this session were refused, since a refusal of one call is not a refusal of another; if the adapter call itself is refused, build nothing by hand, record the block and the refusal in `.decision-log.md` and stop, leaving absent the `run-result.json` cleared at entry, which is the fail-closed signal. A completed run:

```json
{"status": "complete",
 "skill": "ultracode-goal",
 "decision_log": "<path to this run's .decision-log.md>",
 "report": "<path to run-report.md, or null>",
 "deferred_work": "<path to {workflow.deferred_work_path}, or null>"}
```

A run that blocked (the same five keys, plus `reason`). `report`/`deferred_work` are `null` below because a block at Stage 1 or Stage 2 produces neither; an **escalated** run reached Stage 6 and carries their paths (`references/finalize.md`):

```json
{"status": "blocked",
 "skill": "ultracode-goal",
 "decision_log": "<path to this run's .decision-log.md>",
 "report": null,
 "deferred_work": null,
 "reason": "<one line, the blocking cause>"}
```
