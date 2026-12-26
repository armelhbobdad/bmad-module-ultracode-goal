#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""The kernel's one vocabulary: every kind, class and reason UCG writes, in one place.

A shared kernel module, not a command: scripts import it as
``from lib import vocab``. Hooks import nothing of UCG's, so the guard keeps a
copy of every table below between two fence lines, and a test keeps that copy
equal to this module, value for value. A change here is made there too.

- ``RULE_CLASSES``: the classes of the guard's rules.
- ``RULE_IDS``: every guard rule id, of the form ``G-<class>-<nn>``, with its one
  class. A rule is entered here, with its class, by the change that adds it.
- ``DENY_KINDS``: each kind of refusal and the rule class it belongs to; a
  refusal a kernel script makes itself (a missing handoff, the start-time
  self-check) is no guard rule, and has no class.
- ``RED_KINDS``: RED kinds with their overridable flag. The integrity REDs (a
  pin mismatch, a damaged pin, a hook silencer, an unexplained tip move, a
  changed run record, a lost tip record) cannot be overridden: their exits are
  restoring the input, a re-pin, a tip ruling or a readable code host; those of a
  damaged pin, a pin the pin library reads as broken, are the damaged file put
  back as it was, or a broken-state ruling and the new segment its launch opens;
  that of a changed run record, one that is not what its launch wrote, is the
  Claude Code session closed and a run launched from a new one; that of a lost tip
  record, one that is gone, does not read or holds no opening entry, is the tip
  ruling that writes it anew, or, where the launch of its segment did not
  complete, the segment launch that is due; and those of a hook silencer are the
  setting removed, the session started again without the option, and, for a mod of
  the session's own, its mods folder emptied by hand.
- ``KEYED_DEFAULTS``: what a per-story call of ``gate_eval.py``, one with neither
  ``--rollup`` nor ``--epic-level``, answers in place of the verdict its gate
  files give, a row for each state it answers so in. A row is keyed by a name of
  that state, and holds the opt-in state it applies under (``state``, a state
  ``lib/pin_common.py`` reads) and the gate status the call gives there
  (``gate_status``, whose verdict ``gate_eval.py`` maps). With no row, each call
  gives the verdict its gate files give.
- ``ESCALATION_KINDS``: the kinds of an escalation or a hand-off the stage text
  has a run write, and ``budget-overrun``, which only a sidecar an 8.x release left
  open still holds.
- ``COUNT_RESTART_STEP_KINDS``: the step-log entry kinds that restart a story's
  count of failed rounds, the grant's kind first: ``failed-round-grant``,
  ``ac-amendment-close`` and ``planning-change-close``. The step log's other
  kinds are ``lib/launch_steps.py``'s.
- ``PIN_HISTORY_CLASSES``: the classes of a pin-history entry, each with the
  reasons an entry of that class gives.
- ``RUN_END_REASONS``: the reasons of a run-end entry of the run-history chain a
  later launch writes for a run whose ``claude`` process is gone, or, where that
  launch consumes a boundary declaration, cannot be told live from gone: its
  record stood as it was written, or was missing or unreadable, or reads and
  holds another value than the launch wrote.
- ``HANDOFF_FRESH_SECONDS``: how long a handoff slot counts after the guard wrote
  it: past that it stops no call, and no kernel script takes it.
- ``GIT_PROGRAM_KEYS``: the keys of a git configuration whose value is a program, as
  patterns: the ones a story start lists from the repository's own configuration.
- ``KERNEL_SCRIPTS``: the top-level kernel scripts, every script directly under
  ``scripts/`` but the three install-time ones (``merge_config.py``,
  ``merge_customization.py`` and ``merge_help_csv.py``), which run through uv.

Every class, kind and reason is lowercase kebab-case. Each table here is plain
data, tuples and dicts of strings, and the bound is a number, so the guard's copy
reads as the same values.

Stdlib only.
"""

from __future__ import annotations

RULE_CLASSES = (
    "ref-move",
    "push",
    "cross-checkout",
    "protected-record",
    "judge-input",
    "settings",
    "attended-step",
    "session",
    "commit-gate",
    "recall",
    "kernel-form",
)

RULE_IDS: dict[str, str] = {
    "G-kernel-form-02": "kernel-form",
    "G-kernel-form-03": "kernel-form",
    "G-kernel-form-04": "kernel-form",
    "G-protected-record-01": "protected-record",
    "G-attended-step-01": "attended-step",
    "G-attended-step-02": "attended-step",
    "G-attended-step-03": "attended-step",
}

DENY_KINDS: dict[str, str | None] = {
    "settings-file-write": "settings",
    "kernel-start-form": "kernel-form",
    "hook-script-call": "kernel-form",
    "kernel-form-expansion": "kernel-form",
    "unconsumed-handoff-slot": "kernel-form",
    "health-check-file-call": "attended-step",
    "agent-decision-write": "attended-step",
    "headless-decision-write": "attended-step",
    "mid-story-decision-write": "attended-step",
    "ucg-record-write": "protected-record",
    "missing-handoff": None,
    "start-self-check": None,
}

RED_KINDS: dict[str, dict[str, bool]] = {
    "pin-mismatch": {"overridable": False},
    "damaged-pin": {"overridable": False},
    "hook-silencer": {"overridable": False},
    "unexplained-tip-move": {"overridable": False},
    "changed-run-record": {"overridable": False},
    "lost-tip-record": {"overridable": False},
}

KEYED_DEFAULTS: dict[str, dict[str, str]] = {
    "broken-pin": {"state": "broken", "gate_status": "NOT_EVALUATED"},
}

ESCALATION_KINDS = (
    "ac-amendment-needed",
    "budget-overrun",
    "coupled-stories",
    "defined-not-driven",
    "evidence-commit-rejected",
    "failed-round-limit",
    "operator-evidence-owed",
    "planning-change-needed",
    "story-decomposed",
)

# The step-log entry kinds that restart a story's count of failed rounds, the grant's kind first.
COUNT_RESTART_STEP_KINDS = (
    "failed-round-grant",
    "ac-amendment-close",
    "planning-change-close",
)

PIN_HISTORY_CLASSES: dict[str, tuple[str, ...]] = {
    "launch": ("first-launch", "boundary-re-pin"),
    "opt-in": ("broken-state-ruling",),
    "ruling": ("pin-break", "interpreter-gone", "hooks-rearmed"),
}

RUN_END_REASONS = ("session-gone", "record-lost", "record-changed")

# How long a handoff slot counts after the guard wrote it, in seconds.
HANDOFF_FRESH_SECONDS = 120

# The keys of a git configuration whose value is a program git runs, the name of a tool git starts, or a file git reads
# further keys from. Each is lowercase, `*` standing for any text, so a key matches once it is lowered.
GIT_PROGRAM_KEYS = (
    "alias.*",
    "browser.*.cmd",
    "browser.*.path",
    "core.alternaterefscommand",
    "core.askpass",
    "core.editor",
    "core.fsmonitor",
    "core.gitproxy",
    "core.hookspath",
    "core.pager",
    "core.sshcommand",
    "credential.helper",
    "credential.*.helper",
    "diff.external",
    "diff.guitool",
    "diff.tool",
    "diff.*.command",
    "diff.*.textconv",
    "difftool.*.cmd",
    "difftool.*.path",
    "filter.*.clean",
    "filter.*.process",
    "filter.*.smudge",
    "gc.recentobjectshook",
    "gpg.program",
    "gpg.*.program",
    "gpg.ssh.defaultkeycommand",
    "guitool.*.cmd",
    "help.browser",
    "hook.*.command",
    "imap.tunnel",
    "include.path",
    "includeif.*.path",
    "instaweb.browser",
    "instaweb.httpd",
    "interactive.difffilter",
    "man.viewer",
    "man.*.cmd",
    "man.*.path",
    "merge.guitool",
    "merge.tool",
    "merge.*.driver",
    "mergetool.*.cmd",
    "mergetool.*.path",
    "pager.*",
    "remote.*.receivepack",
    "remote.*.uploadpack",
    "remote.*.vcs",
    "sendemail.cccmd",
    "sendemail.headercmd",
    "sendemail.sendmailcmd",
    "sendemail.smtpserver",
    "sendemail.tocmd",
    "sendemail.*.cccmd",
    "sendemail.*.headercmd",
    "sendemail.*.sendmailcmd",
    "sendemail.*.smtpserver",
    "sendemail.*.tocmd",
    "sequence.editor",
    "submodule.*.update",
    "svn.authorsprog",
    "tar.*.command",
    "trailer.*.cmd",
    "trailer.*.command",
    "uploadpack.packobjectshook",
    "web.browser",
)

KERNEL_SCRIPTS = (
    "boundary_summary.py",
    "carry_build_cache.py",
    "claim_check.py",
    "drive_epic.py",
    "formalize_check.py",
    "gate_eval.py",
    "gate_trail.py",
    "gate_worktree.py",
    "headless_envelope.py",
    "health_check_fp.py",
    "link_worktree_deps.py",
    "mem_observation.py",
    "mem_recall.py",
    "moved_ac_check.py",
    "mutate_check.py",
    "operator_owed.py",
    "preflight_check.py",
    "probe_servers.py",
    "rearm.py",
    "red_ids.py",
    "remediation_commit.py",
    "resolve_write.py",
    "run_launch.py",
    "status_render.py",
    "story_sizing.py",
)
