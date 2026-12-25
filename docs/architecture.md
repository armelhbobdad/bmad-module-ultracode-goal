---
title: Architecture
description: "How UltraCode Goal works as a conductor over BMAD, TEA, and Claude Code primitives: the three enforcement layers, file layout, and customization resolution."
---

UltraCode Goal is a conductor. It orchestrates the installed BMAD epic toolbox and the TEA gates, composing Claude Code primitives (Auto Mode, Auto Memory, hooks, git branch isolation) and replaces none of them. This page covers the conductor model, the three enforcement layers in depth, the file layout, customization resolution, and why the hooks live where they do.

## The conductor model

The skill owns no implementation logic of its own for building features or running tests. What it owns is the *order*, the *gates*, and the *enforcement*. It delegates:

- **Epic toolbox**: `bmad-sprint-planning`, `bmad-code-review`, `bmad-retrospective`, and UCG's own story skills, `ucg-create-story` and `ucg-dev-story`. Those two are adapted from BMAD Method's `bmad-create-story` and `bmad-dev-story`, which 6.12 made opt-in shims and v7 removes, so a run needs no BMAD shim; preflight refuses to launch without them.
- **TEA gates**: `bmad-testarch-framework`, `-ci`, `-test-design`, `-atdd`, `-automate`, `-test-review`, `-nfr`, `-trace`.
- **Claude Code primitives**: each story is driven against a written `/goal`-style condition (only an operator can start a live `/goal`); Auto Mode and ultracode session effort make the unattended run possible; Auto Memory carries learnings forward; hooks enforce invariants; git branches provide isolation and rollback.

Because it is a conductor, the truth of "is this done" lives in the artifacts its delegates produce, not in the conductor's own reasoning. That is the whole design: the model arranges the work, but a script reads the verdict.

## The three enforcement layers

These are the module's non-negotiables. Each exists because the documented mechanics make the intuitive shortcut wrong (see [why](./why-ultracode-goal.md)).

### 1. Deterministic gate truth

`scripts/gate_eval.py` reads TEA's `gate-decision.json` and maps its gate status to a routing verdict (`PASS`/`WAIVED` → advance, `CONCERNS` → defer, `FAIL` → reloop, `NOT_EVALUATED` → escalate). It never re-derives TEA's thresholds and never reads the transcript. A `/goal` evaluator, when an operator runs one, can only see what the run surfaces, it cannot open the gate file, so it is structurally incapable of being the completion authority. The script is. In production, two extra signals can only downgrade an `advance`, never lift a lower verdict; in both profiles a `scope=scoped` tests-ran marker caps a story-moving verdict at `reloop`, so a scoped re-loop sweep can never advance a story. See the [gate model](./gate-model.md) for the full mapping diagram, thresholds, and the fail-closed contract.

### 2. Hooks as invariants

A set of invariants must hold before the runtime lets a tool call through, and none of them can live in memory, which is context the model may or may not weigh:

- **`scripts/hooks/guard_pretooluse.py`** (PreToolUse): inspects each `git commit`/`git push` and enforces seven invariants. It denies the command on a protected branch; denies a `git commit` when no tests-ran marker (`<impl-artifacts>/.tests-ran-<story_id>`) exists for the current story; denies it when that marker's `baseline=<sha>` does not match the SHA the story recorded at start; denies it when the staged index is empty or unreadable, or while it holds an intent-to-add entry (`git add -N`, which Execute makes for a story's new files before its sweep), naming each one, since the commit would leave that file out, or, for a mark over a path HEAD holds, delete HEAD's file; and denies it, when it knows TEA's test-artifacts root (from the segment record on a repository a 9.0.0 launch pinned, whose hooks start in the kernel start form; from `ULTRACODE_TEST_ARTIFACTS` in 8.0.0's form), while the staged content of a checklist-enumerated acceptance test still contains `test.skip(`. The last two are not about git at all: they run for every tool call while a Cross-Session Recall latch is present. The sixth denies every claude-mem MCP call and any reach into `.claude-mem`, whatever the latch records. The seventh denies tool calls that name the recall store or would change the latch itself, and Bash commands that name the latch, reads included, except the skill's own two recall scripts; reading the latch with the Read, Grep or Glob tool stays allowed. It returns a `deny` decision in the hook JSON and also exits 2 with the reason on stderr so older clients that ignore the JSON still block. The marker, freshness, staged-index, intent-to-add, and recall-latch checks fail **closed**, denying on an input they cannot read. Two do not: the protected-branch check fails **open** when `git rev-parse` cannot report a branch, and the un-skip proof is out of scope entirely when the guard knows no test-artifacts root (none in the segment record on a pinned repository; `ULTRACODE_TEST_ARTIFACTS` unset in 8.0.0's form). The protected-branch check is also scoped to the **session's** working directory rather than the repository the command names, so it denies a `git commit`/`git push` aimed at another checkout whenever the session's own repo is on a protected branch. On a repository a 9.0.0 launch pinned, the guard holds rules beside the seven: a kernel script runs in the kernel start form alone, a hook script not at all, and a kernel call is not repeated while its handoff slot waits (`G-kernel-form-02` to `-04`); a call that names the folders of UCG's own records is refused (`G-protected-record-01`); and `resolve_write.py`, which records an operator's decision, is refused from an agent, from a headless run's session and from a session in the middle of a story (`G-attended-step-01` to `-03`).
- **`scripts/hooks/budget_stop.py`** (Stop): counts turns for the current story beside `max_turns_per_story`. At and past that number it surfaces a message, then **lets the stop proceed**; it writes no escalation marker. Its documented limitation: a Stop hook fires only when Claude is already trying to stop, so it cannot interrupt a `/goal` condition mid-turn. Its count advances once per Stop, so it cannot see re-loops spent inside a single response. The count is a record: the heartbeat and the run report show it, and no story start, resume, re-loop or gate reads it to decide anything. The in-condition "stop after N turns" clause binds only an operator's own `/goal`, since the conductor cannot start one. This hook itself is the recorder. A `budget-overrun` escalation is one an earlier release left open: no run writes that kind any more.

On a repository a 9.0.0 launch pinned and whose hooks start in the kernel start form, the hook command holds no environment assignment: the launch records the resolved values in the segment record, and the guard takes the protected branches, the implementation-artifacts folder, TEA's test-artifacts root and the Epic branch prefix from there, and the Stop hook the implementation-artifacts folder and its turn ceiling, `max_turns_per_story`. The record holds the folders of the one checkout that launch armed, and both hooks read each of them at its place in the checkout the session's run was launched in: a run in a linked worktree is judged by its own story pointer, markers, checklist and recall latch, and its turns are counted there. A folder outside the armed checkout is read as recorded, and so is every folder for a session of no run, or of one whose latest run's record is lost. The place is told from the paths alone, which has two limits: a folder recorded in a third checkout that lies inside the armed one is moved by its path, and one given through a link outside the armed checkout that leads below its top stays as recorded. Hooks an 8.x release armed, which start through `uv run`, read their config from env first (so the conductor injects per-run values) and fall back to hardcoded defaults (`main`/`master`, `25`, `ultracode/epic-`); because of that fallback, a `customize.toml` override **silently no-ops at the enforcement layer** unless the conductor passes it through the hook env, so an 8.x preflight injects `ULTRACODE_PROTECTED_BRANCHES`, `ULTRACODE_IMPL_ARTIFACTS`, `ULTRACODE_MAX_TURNS`, `ULTRACODE_EPIC_BRANCH_PREFIX`, and `ULTRACODE_TEST_ARTIFACTS`.

### 3. Budget enforcement

What bounds a runaway story is the **limit on failed rounds**, which reads no turn count: at `max_failed_rounds` failed checks in a row (3 by default), from the gate or from the review step, `preflight_check.py` stops the story before its next fix round is planned, and the run asks the operator. Turns bound nothing: the **Stop hook** is the recorder described above, and its count cannot see re-loops inside one response. Two bounds end a session, not a story: the **in-condition** "…or stop after N turns" clause inside a `/goal` condition (only an operator's own `/goal` condition; the conductor cannot start one itself) and, for `drive_epic.py` spawns, the `--session-timeout` wall clock, their backstop. In a single attended or `-H` session with no operator `/goal`, neither stands, and the limit on failed rounds alone bounds re-loops spent inside one response. Rollback is git, not `/rewind` (an Epic branch off a protected branch, one implementation commit per green story plus its gate's commits: a test backfill when automate makes one, then the evidence) because `/rewind` checkpoints miss the Bash-driven changes that make up the run.

## Where a story start compares the branches

At every story start on a repository a 9.0.0 launch pinned, `preflight_check.py --assert-armed` compares where each branch stands with where the segment's tip record, one file under the state root, says it stood: each Epic branch that record names, each protected branch, and the copy the last fetch left of each on the remote the launch recorded (`origin`, or the first remote git lists where there is no `origin`). An Epic branch may gain plain commits, and the script that makes a remediation commit records its own. A protected branch may go forward to what the code host has on that branch: the start reads that one remote with `git ls-remote`, and only where a protected branch went forward. After the close of its Epic, an Epic branch may move or go. Any other move is a RED (`unexplained-tip-move`) and one integrity incident of the segment, and it stays until the operator accepts where the branch stands with the tip ruling of `/ucg-resolve`. A tip record that is lost is a RED of its own (`lost-tip-record`), with the same way out. What git or the code host cannot settle stops the start too and counts no incident. [Troubleshooting](./troubleshooting.md#a-story-start-stops-on-a-branch-that-moved) has what you do for each.

The check compares commits at two moments, so it has limits, and it does not check git's objects.

Moves it does not see:

- a branch moved and put back between two story starts;
- an Epic branch deleted and made again by hand between two starts, at the commit it stood at or on plain commits on top of it;
- an Epic branch deleted after the last start and before the close of its Epic, where the close is recorded before the next start;
- a rewrite of the remote that was fetched to other refs than the remote's copies;
- a merge commit whose loose object file was overwritten by hand to show one parent;
- an incident whose RED was taken out of its entry in the record by hand, in the shape UCG writes, and whole lines taken out behind the record's first entry;
- after a remote was renamed, what its copies under the new name do, until the next launch records them;
- after the launch of a new segment, the Epic branches of other Epics than the one it was launched for, until a launch creates one, or a remediation commit or a story start of its Epic names it.

Moves it stops on though nothing is wrong:

- the first fetch of a remote that had no copies here at the launch, since each copy of a protected branch then appears with nothing to compare it with: an incident;
- a merge commit made on the Epic branch, or recorded as a remediation commit, before a launch and pushed after it: an incident on the remote's copy, since the record of the segment before holds what explained it;
- plain commits in a shallow clone whose cut lies between the two commits: no incident, and `git fetch --unshallow` brings what is missing;
- a pull from another remote than the recorded one, such as the canonical repository's in a fork whose `origin` is the fork: an incident, where the recorded remote does not have those commits.

## File layout

The skill routes from a thin entry point down to just-in-time stage files, deterministic scripts, and an experimental asset:

```
skills/ultracode-goal/
├── SKILL.md                       # Entry point: overview, conventions, run modes,
│                                  #   non-negotiables, the 6-stage table, headless contract
├── customize.toml                 # Config base layer (the [workflow] block)
├── references/                    # Loaded just-in-time
│   ├── ingest-and-scope.md        #   Stage 1
│   ├── preflight.md               #   Stage 2 (the autonomy gate)
│   ├── define-done.md             #   Stage 3
│   ├── execute.md                 #   Stage 4
│   ├── gate.md                    #   Stage 5
│   ├── finalize.md                #   Stage 6
│   └── health-check.md            #   Finalize self-improvement reflection
├── scripts/                       # Deterministic truth (kernel start form once pinned; `uv run` in 8.0.0's form)
│   ├── preflight_check.py         #   mechanical preflight facts + blocker budget
│   ├── rearm.py                   #   the one recovery command, typed in a terminal when UCG's armed hooks cannot start or refuse their own start: re-arms them in the kernel start form, else refuses
│   ├── run_launch.py              #   launches a run: creates the Epic branch where it is absent, records the run's session and its `claude` process from the guard's handoff slot, and closes each run whose process is gone; it refuses, before it changes anything, where a live session of another Epic's run holds the checkout; with `--end`, ends the session's run and records its last story's outcome, and with `--end --epic-close` also closes its Epic once the roll-up passes, unless the pin is damaged, a close that lifts the run rules from the Epic's sessions and lets its branch move or go without a RED from then on
│   ├── remediation_commit.py      #   commits the tracked changes there are before a run's first story, on the Epic branch, and records the branch's move
│   ├── resolve_write.py           #   the one writer of an operator's decisions: a step's records, then the step-log entry that names them, its answer read from a file; the guard refuses its call from an agent, a headless run's session and a session in the middle of a story
│   ├── gate_eval.py               #   gate status -> verdict (the completion authority)
│   ├── operator_owed.py           #   is a gate FAIL owed only operator-evidence ACs' records? (fail-closed)
│   ├── moved_ac_check.py          #   does trace's matrix still score an AC the operator moved out? (fail-closed)
│   ├── mutate_check.py            #   mutation harness: attributable-red proof for the story's guards
│   ├── probe_servers.py           #   which URLs a test runner may reuse already answer, from which folder; stops a server the run left up
│   ├── gate_worktree.py           #   adds and removes the worktree the gate measures a story in, and records each
│   ├── link_worktree_deps.py      #   links the main tree's dependency folders into the gate worktree
│   ├── carry_build_cache.py       #   carries the gate worktree's build folders aside across its rebuild
│   ├── gate_trail.py              #   per-story evidence trail (gate-trail.md) at finalize
│   ├── formalize_check.py         #   readiness kernel behind the /ucg-formalize gate
│   ├── status_render.py           #   read-side render behind /ucg-status
│   ├── boundary_summary.py        #   prints the boundary summary: what UCG's records hold of the repository's current segment, and the allow rules changed since its launch, read from the local settings files
│   ├── red_ids.py                 #   preflight-RED identity (the resolve join key)
│   ├── story_sizing.py            #   decomposition sizing + parent-AC claim reconciliation + split record
│   ├── claim_check.py             #   pre-commit: paths a message names that the staged diff skips
│   ├── drive_epic.py              #   one `claude -p` per story (--max-stories work bound)
│   ├── headless_envelope.py       #   the one five-key headless-envelope adapter
│   ├── health_check_fp.py         #   health-check fingerprint, seen-cache, repository split and queue plumbing
│   ├── mem_observation.py         #   Cross-Session Recall write path (write/drain)
│   ├── mem_recall.py              #   Cross-Session Recall latch and read path (latch/filter/unlatch)
│   ├── merge_config.py            #   install-time config merge into shared _bmad
│   ├── merge_customization.py     #   install-time UCG-awareness fragment merge
│   ├── merge_help_csv.py          #   install-time help-CSV merge
│   ├── lib/__init__.py            #   empty: makes lib/ a regular package, so the scripts' own lib/ wins over a lib of the project's
│   ├── lib/boundary.py            #   the boundary declaration, which resolve_write.py calls: what it refuses, the four records it writes, the count of a segment's gated stories, and the mark of a short segment that no declaration counted
│   ├── lib/branch_tips.py         #   where a segment's tip record says each branch stood, with the operator's tip rulings, and where git has it: what a story start judges the branches from
│   ├── lib/escalations.py         #   a story's escalation sidecar as a resume reads it: open, closed or a handoff, and the ids a close of it stands under
│   ├── lib/git_call.py            #   the one entry point of every kernel git call: absolute git, no GIT_* variable; a read runs no hook, file-system monitor, external diff, textconv or gpg program and reads no replace ref, no grafts file and no commit-graph file
│   ├── lib/ids.py                 #   the one home of the id formats: run, segment and RED ids
│   ├── lib/launch_steps.py        #   the segment launch steps, some of which rearm.py runs too: the interpreter chooser, the git and gh paths, the arming of UCG's hooks in the kernel start form, with the allow rule of its own calls and those of `allowlist_commands`, the segment record's writer and the step-log listing
│   ├── lib/mem_common.py          #   shared Cross-Session Recall primitives and the run store
│   ├── lib/metrics_sources.py     #   the release that first ships the source of each line of the boundary summary, and how many gated stories a release asks of a segment
│   ├── lib/native_windows.py      #   the refusal on native Windows every kernel script calls first, and the hooks' warning
│   ├── lib/pin_common.py          #   the pin library: has_pin, opt_in_state, which files of a damaged pin are at fault and why (read_state, witnesses), the manifest and what differs from the pinned one (read_pin, differences), the pin and pin-history writer
│   ├── lib/record_io.py           #   atomic record writes, locked log appends, canonical hashes, schema-aware reads
│   ├── lib/segment_summary.py     #   computes the boundary summary from UCG's records and, for the approvals saved since the launch, the local settings files, read-only, and renders it, for boundary_summary.py, /ucg-status and the boundary declaration, which stores it; also lists the pin breaks and re-arms a segment launch and the close of an Epic print
│   ├── lib/settings_layers.py     #   reads Claude Code's settings layers, the options of a session's claude process and its mods folder: what can keep UCG's hooks from running
│   ├── lib/start_check.py         #   the start-time checks every kernel script runs after the native-Windows refusal: the tested range, and the kernel start form on a pinned repository
│   ├── lib/ucg_records.py         #   the one record resolver: the state root, the common dir's copies, every record's path; also the walk to the Claude Code process a script runs under, the handoff slots, the run records a session's run and current story are read from, and a story's count of failed rounds
│   ├── lib/vocab.py               #   the one vocabulary: kinds, classes, reasons, rule ids, the kernel script list
│   └── hooks/
│       ├── guard_pretooluse.py    #   commit invariants (PreToolUse); on a pinned repository also its start-time self-check, and the kernel-form, protected-record and attended-step rules
│       └── budget_stop.py         #   turn budget (Stop); its start-time self-check on a pinned repository
└── assets/
    ├── module.yaml · module-setup.md · module-help.csv   # install metadata
    └── ucg-awareness/             # shift-left planning customization fragments

skills/ucg-formalize/              # Standalone readiness gate
skills/ucg-resolve/                # Decide-surface for a blocked or escalated run
skills/ucg-status/                 # Read-only status view over a run, with the boundary summary of the repository
                                   #   Top-level siblings of `ultracode-goal`, not children:
                                   #   the IDE's skill loader enumerates one level, so a
                                   #   nested command never resolves. Each stays thin and
                                   #   reaches back into the parent via `{ucg-root}`.
skills/ucg-create-story/           # Story creation the run delegates to (adapted from BMAD)
skills/ucg-dev-story/              # Story implementation the run delegates to (adapted from BMAD)
                                   #   Self-contained, each with its own customize.toml and
                                   #   LICENSE.md; no help-catalog row, since the run, not
                                   #   the operator, invokes them.
```

`SKILL.md` carries the routing and the contract; the `references/*.md` files carry each stage's procedure and testable routing conditions; the `scripts/*.py` files carry the deterministic facts the model cannot fudge (the gate, preflight, readiness kernel, hooks, and the install-time/recall plumbing); three of the top-level sibling skills are the operator-facing surfaces (`ucg-formalize` the standalone readiness gate, `ucg-resolve` the decide-surface for a stopped run, `ucg-status` the read-only run view), and the other two, `ucg-create-story` and `ucg-dev-story`, are the story skills the run delegates to; and the `assets/` hold install metadata and the planning-customization fragments. See [how it works](./how-it-works.md) for the stages.

## Customization resolution

Configuration resolves in three layers, base → team → user, via `resolve_customization.py`:

1. **Base**: `customize.toml` in the skill root (the shipped `[workflow]` block). In an installed project that file is `{project-root}/_bmad/ucg/ultracode-goal/customize.toml`, a verbatim copy of the shipped one; it is the layer to read (every knob is there with its comment), not the layer to edit.
2. **Team**: `{project-root}/_bmad/custom/ultracode-goal.toml`, committed.
3. **User**: `{project-root}/_bmad/custom/ultracode-goal.user.toml`, gitignored by the `*.user.toml` rule that ships in `_bmad/custom/.gitignore`.

   Neither override file is created by any installer, and a missing one is not an error: the resolver loads it non-required and treats absence as an empty table, so a fresh project resolves the base layer alone. You create them when you first need to override something. Do not mistake them for the `config.toml` and `config.user.toml` already sitting in that directory: those are BMAD's own configuration, and a UCG knob written there resolves to nothing.

Merge semantics: **scalars override**, **tables deep-merge**, **arrays append**. At activation the skill runs `resolve_customization.py --skill {skill-root} --key workflow`; if that fails, it resolves the three files itself in the same order. The shipped base layer defines the run's knobs: the TEA/artifact paths (`tea_config_path`, `trace_output_dir`, `implementation_artifacts`, `deferred_work_path`), the git guardrails (`epic_branch_prefix`, `protected_branches`), the turn budget (`max_turns_per_story`; `story_token_budget` remains as a deprecated no-op key), the limit on failed checks in a row (`max_failed_rounds`), `parallel_max_concurrency` (deprecated no-op since the `--parallel` retirement), the `allowlist_commands`, the opt-in `backfill_sweep` (the gate's sweep before it commits a backfilled test, `full` by default), the two lifecycle hooks (`on_epic_complete`, `on_escalation`), the [health check](./health-check.md) family (`health_check_repo`, `health_check_seen_cache`, `health_check_queue_path`, `health_check_autosubmit`), and the two optional integrations, both off by default: [`cross_session_recall`](./cross-session-recall.md) with its store folder `cross_session_recall_store`, and the third-party [`graphify_integration`](./knowledge-graph-refresh.md). Teams and users override without editing the shipped file. Remember that a branch or budget override reaches hooks an 8.x release armed only because preflight threads it into the hook env, and that on a repository a 9.0.0 launch pinned a branch override reaches the guard, and a budget override the Stop hook, through the segment record the launch writes (see layer 2 above).

The three TOML layers merge once, but a branch or budget value then travels three ways: the conductor reads it directly; the launch records it in the segment record, where on a repository a 9.0.0 launch pinned the guard reads the branch value and the Stop hook the budget value; and preflight's injection into the hook env reaches only hooks an 8.x release armed:

```mermaid
flowchart LR
    BASE["Base - customize.toml"]
    TEAM["Team - ultracode-goal.toml"]
    USER["User - ultracode-goal.user.toml"]
    BASE --> RES["resolve_customization.py merges base then team then user"]
    TEAM --> RES
    USER --> RES
    RES --> WF["resolved workflow block"]
    WF -->|"conductor reads scalars directly"| COND["conductor stages"]
    WF -->|"the launch records it"| SEG["segment record"]
    SEG -->|"read on a pinned repository"| GUARD["PreToolUse guard and Stop hook in the kernel start form"]
    WF -->|"preflight injects ULTRACODE_* env"| HOOKS["PreToolUse + Stop hooks an 8.x release armed"]
    HOOKS -. "no env injected, falls back to defaults" .-> DROP["override no-ops at enforcement"]
    classDef accent fill:#6366F1,stroke:#4F46E5,color:#fff
    class WF accent
```

## Why the hooks live in settings.local.json

The PreToolUse and Stop hooks are auto-merged into `{project-root}/.claude/settings.local.json` (machine-local, gitignored, honored after the workspace trust dialog), not into a committed settings file or memory. The reasoning: these hooks are **enforcement, not context**. A committed hook would impose this module's commit guard on every contributor and every unrelated session in the repo; a hook in memory would not block a commit at all. The machine-local file scopes enforcement to the machine actually running the unattended Epic, and the gitignore keeps it out of shared history. On a repository no 9.0.0 launch has pinned, the skill re-merges them every run (idempotently); on a pinned one the segment launch arms them, and a run that owes no launch writes no hook entry. The allow rules of `allowlist_commands` go the same way: on a pinned repository a segment launch, a pin break and `rearm.py` write them, so a new entry takes effect at the next segment launch or pin break. Either way the skill checks the file, and then proves that the running session runs the guard before the run goes unattended, since Claude Code's file watcher can miss an edit made while a session runs; it does not assume a prior run left them in place. The guard's entry carries `"onFailure": "block"` (Claude Code 2.1.295 and later), so a guard that cannot start, crashes or times out refuses the tool call instead of letting it through: an enforcement layer that fails open when it breaks is no enforcement layer, and the price is that a broken guard stops the session until someone fixes it. Because the file is machine-local and executes on your machine, review what is merged; see [SECURITY.md](https://github.com/armelhbobdad/bmad-module-ultracode-goal/blob/main/SECURITY.md).

In a linked worktree there are two files of that name, the main checkout's and the worktree's own. Claude Code runs the hooks of both there, an identical command once, and applies the allow rules of both, so a worktree with no such file of its own runs the main checkout's guard. UCG goes by the same two files, and one function names them for every script (`local_files` in `scripts/lib/settings_layers.py`). A story start checks UCG's hooks in the file that holds them, the main checkout's where both do, and the pin hashes that one. The approvals saved in a segment and the settings that switch hooks off are read in both. A story start in the main checkout reads the main checkout's file alone, which has a limit: an approval saved in a worktree's own file is not listed there, and where a launch made in the worktree took the list to compare with, a rule of the worktree's own file reads there as removed. The boundary summary has the same limit after a re-arm that wrote both files, since that re-arm's entry names the main checkout. A segment launch, a pin break and `rearm.py` made in the worktree arm the file that holds UCG's hooks, and both files where both hold the same commands; where neither holds any, a launch arms the worktree's own. A launch or a pin break made from a skill copy inside the worktree refuses to arm the main checkout's file, since that guard could not start once the worktree is removed, and names the main checkout's copy as the way on. Where the worktree's own holds other UCG hook commands than the main checkout's, two guards run and refuse each other's calls, so a story start stops there, at one of the guards or with a reason that names the way out: see [Two guards in a linked worktree](./troubleshooting.md#two-guards-in-a-linked-worktree). Since a guard lets through only the scripts of its own copy of the skill, the calls made in a worktree that holds a copy of its own name the copy the guard's command names, not that one. The pin holds both copies there, so a change of either stops the next story start: the main checkout's, whose scripts run, and the worktree's own, whose `SKILL.md` Claude Code loads.
